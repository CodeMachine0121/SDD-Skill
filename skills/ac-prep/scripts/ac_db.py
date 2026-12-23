#!/usr/bin/env python3
"""AC-DB: a throw-away database in Docker for a feature's acceptance tests.

It starts a database, builds the tables with the project's own migration, loads shared
seed data, saves that state as a baseline, and puts the baseline back before each test.

This is the fallback for projects without their own test database. A project that already
has a compose file, Testcontainers or a similar setup should keep using it.

Configuration
  .sdd/ac.json, key "db" (see ../references/ac-config.example.json):
    name      required; identifies the project in the container name
    engine    required; postgres | mysql | sqlserver
    image     optional; pin the version the project runs in production
    port      optional; host port, default: a free one chosen by Docker
    database  optional; default: name with other characters turned into "_"
    migrate   optional; {"run": ["cmd", "arg"]} or {"sql": "folder"}
    seed      optional; same shape as migrate
    env       optional; variables the project's app reads, e.g.
              {"DATABASE_URL": "{url}", "ConnectionStrings__Default": "{adonet}"}
              placeholders: {host} {port} {database} {user} {password} {url} {adonet}

Usage
  ac_db.py prepare            up + migrate + seed + snapshot, from an empty database
  ac_db.py restore            put the baseline back (cuts off open sessions)
  ac_db.py run -- CMD ...     run CMD with the AC-DB variables set (app, tests, migration)
  ac_db.py sessions           count clients connected to the AC-DB; proves the app uses it
  ac_db.py up | migrate | seed | snapshot | status | env | down

Commands started by this script get AC_DB_HOST, AC_DB_PORT, AC_DB_DATABASE, AC_DB_USER,
AC_DB_PASSWORD, AC_DB_URL, plus the variables in "env".

Safety
  Only containers carrying this script's label are ever touched. The port is bound to
  127.0.0.1. Database statements run inside the container, so no address outside it can
  be reached by a wrong setting.

Exit codes: 0 ok, 1 the step failed, 2 usage or configuration error,
3 Docker or the database is unavailable. `run` returns the exit code of CMD.
Python 3.9+, standard library only.
"""

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

LABEL = "sdd-skills.ac-db"
READY_TIMEOUT_SECONDS = 180
BASELINE = "ac_baseline"


class AcDbError(Exception):
    exit_code = 1


class ConfigError(AcDbError):
    exit_code = 2


class Unavailable(AcDbError):
    exit_code = 3


def execute(command, stdin=None, env=None):
    try:
        return subprocess.run(command, input=stdin, env=env, text=True, encoding="utf-8",
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        raise Unavailable(f"{command[0]} is not installed or not on PATH")


def docker(*args, stdin=None, env=None):
    result = execute(["docker", *args], stdin, env)
    if result.returncode != 0:
        message = (result.stderr.strip() or result.stdout.strip())
        lowered = message.lower()
        if "docker daemon" in lowered or "docker api" in lowered:
            raise Unavailable(f"cannot reach Docker; start it and try again ({message})")
        if "already allocated" in lowered or "address already in use" in lowered:
            raise Unavailable(f"the host port is taken; free it or drop db.port to get a free one ({message})")
        raise AcDbError(f"docker {args[0]}: {message}")
    return result.stdout


class Postgres:
    image, port, user, platform = "postgres:17", 5432, "postgres", None
    password_variable, extra_environment = "POSTGRES_PASSWORD", {}

    def __init__(self, shell, database):
        self.shell, self.database = shell, database

    def query(self, sql, database="postgres"):
        # TCP, not the socket: the image's temporary start-up server answers only on the socket.
        return self.shell('exec psql -h 127.0.0.1 -U postgres -X -q -At -v ON_ERROR_STOP=1 -d "$1"', database, stdin=sql)

    def ping(self):
        self.query("SELECT 1;")

    def exists(self, database):
        return self.query(f"SELECT 1 FROM pg_database WHERE datname = '{database}';").strip() == "1"

    def recreate(self):
        self.query(f'DROP DATABASE IF EXISTS "{self.database}" WITH (FORCE);\nCREATE DATABASE "{self.database}";')

    def ensure(self):
        if not self.exists(self.database):
            self.query(f'CREATE DATABASE "{self.database}";')

    def script(self, text):
        self.query(text, self.database)

    def snapshot(self):
        # Copying a database needs it idle, so clients are held off meanwhile.
        self.query(f'ALTER DATABASE "{self.database}" WITH ALLOW_CONNECTIONS false;')
        try:
            self.query(f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{self.database}';\n"
                       f'DROP DATABASE IF EXISTS {BASELINE};\nCREATE DATABASE {BASELINE} TEMPLATE "{self.database}";')
        finally:
            self.query(f'ALTER DATABASE "{self.database}" WITH ALLOW_CONNECTIONS true;')

    def has_snapshot(self):
        return self.exists(BASELINE)

    def restore(self):
        self.query(f'DROP DATABASE IF EXISTS "{self.database}" WITH (FORCE);\n'
                   f'CREATE DATABASE "{self.database}" TEMPLATE {BASELINE};')

    def sessions(self):
        return int(self.query(f"SELECT count(*) FROM pg_stat_activity WHERE datname = '{self.database}';"))

    def url(self, a):
        return f"postgresql://{a['user']}:{quote(a['password'])}@{a['host']}:{a['port']}/{a['database']}"

    def adonet(self, a):
        return (f"Host={a['host']};Port={a['port']};Database={a['database']};"
                f"Username={a['user']};Password={a['password']}")


class MySql:
    image, port, user, platform = "mysql:8.4", 3306, "root", None
    password_variable, extra_environment = "MYSQL_ROOT_PASSWORD", {}
    folder = "/var/lib/mysql-files"
    client = 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; '

    def __init__(self, shell, database):
        self.shell, self.database = shell, database

    def query(self, sql, database=""):
        # TCP, not the socket: the image's temporary start-up server answers only on the socket.
        return self.shell(self.client + 'exec mysql -h127.0.0.1 --protocol=TCP -uroot --default-character-set=utf8mb4 -N -B ${1:+"$1"}',
                          database, stdin=sql)

    def ping(self):
        self.query("SELECT 1;")

    def cut_sessions(self):
        for session in self.query(f"SELECT id FROM information_schema.processlist WHERE db = '{self.database}';").split():
            try:
                self.query(f"KILL {int(session)};")
            except AcDbError as error:
                if "1094" not in str(error):  # 1094: that session has already ended
                    raise

    def recreate(self):
        self.cut_sessions()
        self.query(f"DROP DATABASE IF EXISTS `{self.database}`; CREATE DATABASE `{self.database}`;")

    def ensure(self):
        self.query(f"CREATE DATABASE IF NOT EXISTS `{self.database}`;")

    def script(self, text):
        self.query(text, self.database)

    def snapshot(self):
        # --databases records CREATE DATABASE, so the character set comes back as well.
        self.shell(f'set -e; {self.client} f="{self.folder}/{BASELINE}.sql"; '
                   'mysqldump -h127.0.0.1 --protocol=TCP -uroot --default-character-set=utf8mb4 --single-transaction '
                   '--routines --triggers --events --no-tablespaces --set-gtid-purged=OFF '
                   '--add-drop-database --databases "$1" > "$f.tmp"; mv "$f.tmp" "$f"', self.database)

    def has_snapshot(self):
        return self.shell(f'test -f "{self.folder}/{BASELINE}.sql" && echo yes || true').strip() == "yes"

    def restore(self):
        self.cut_sessions()
        self.shell(self.client + "exec mysql -h127.0.0.1 --protocol=TCP -uroot --default-character-set=utf8mb4 "
                   f'< "{self.folder}/{BASELINE}.sql"')

    def sessions(self):
        return int(self.query(f"SELECT count(*) FROM information_schema.processlist WHERE db = '{self.database}';"))

    def url(self, a):
        return f"mysql://{a['user']}:{quote(a['password'])}@{a['host']}:{a['port']}/{a['database']}"

    def adonet(self, a):
        return (f"Server={a['host']};Port={a['port']};Database={a['database']};"
                f"User ID={a['user']};Password={a['password']}")


class SqlServer:
    # The image exists for amd64 only; on Apple silicon it runs emulated and starts slower.
    image, port, user, platform = "mcr.microsoft.com/mssql/server:2022-latest", 1433, "sa", "linux/amd64"
    password_variable, extra_environment = "MSSQL_SA_PASSWORD", {"ACCEPT_EULA": "Y", "MSSQL_PID": "Developer"}
    folder = "/var/opt/mssql/ac-db"

    def __init__(self, shell, database):
        self.shell, self.database = shell, database

    def query(self, sql, database="master"):
        # -b fails on errors, -I matches the SET options applications use, -x leaves $(...) alone.
        return self.shell('export SQLCMDPASSWORD="$MSSQL_SA_PASSWORD"; '
                          'tool=/opt/mssql-tools18/bin/sqlcmd; [ -x "$tool" ] || tool=/opt/mssql-tools/bin/sqlcmd; '
                          'exec "$tool" -S 127.0.0.1 -U sa -C -b -I -x -h -1 -W -d "$1" -i /dev/stdin',
                          database, stdin="SET NOCOUNT ON;\nGO\n" + sql + "\n")

    def ping(self):
        self.query("SELECT 1;")

    def recreate(self):
        self.query(f"IF DB_ID('{self.database}') IS NOT NULL BEGIN "
                   f"ALTER DATABASE [{self.database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                   f"DROP DATABASE [{self.database}]; END;\nGO\nCREATE DATABASE [{self.database}];")

    def ensure(self):
        self.query(f"IF DB_ID('{self.database}') IS NULL CREATE DATABASE [{self.database}];")

    def script(self, text):
        self.query(text, self.database)

    def snapshot(self):
        self.shell(f'mkdir -p "{self.folder}"')
        self.query(f"BACKUP DATABASE [{self.database}] TO DISK = '{self.folder}/{BASELINE}.bak' WITH INIT, FORMAT, COPY_ONLY;")

    def has_snapshot(self):
        return self.shell(f'test -f "{self.folder}/{BASELINE}.bak" && echo yes || true').strip() == "yes"

    def restore(self):
        # Offline rather than single-user, so no client can slip in before the restore.
        self.query(f"IF DB_ID('{self.database}') IS NOT NULL ALTER DATABASE [{self.database}] SET OFFLINE WITH ROLLBACK IMMEDIATE;\nGO\n"
                   f"RESTORE DATABASE [{self.database}] FROM DISK = '{self.folder}/{BASELINE}.bak' WITH REPLACE;")

    def sessions(self):
        return int(self.query(f"SELECT COUNT(*) FROM sys.dm_exec_sessions WHERE database_id = DB_ID('{self.database}') "
                              "AND is_user_process = 1;").split()[0])

    def url(self, a):
        return f"sqlserver://{a['user']}:{quote(a['password'])}@{a['host']}:{a['port']}?database={a['database']}"

    def adonet(self, a):
        return (f"Server={a['host']},{a['port']};Database={a['database']};User Id={a['user']};"
                f"Password={a['password']};TrustServerCertificate=True;Encrypt=False")


ENGINES = {"postgres": Postgres, "mysql": MySql, "sqlserver": SqlServer}


class AcDb:
    def __init__(self, root, config):
        self.root = root
        name = config.get("name", "")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", name):
            raise ConfigError(f"db.name must be lowercase letters, digits or '-' (got {name!r})")
        self.engine_name = config.get("engine")
        if self.engine_name not in ENGINES:
            raise ConfigError(f"db.engine must be one of {', '.join(ENGINES)} (got {self.engine_name!r}); "
                              "for another database use the project's own container setup")
        database = config.get("database") or re.sub(r"\W", "_", name)
        if not re.fullmatch(r"[A-Za-z0-9_]{1,60}", database) or database.lower() in (
                BASELINE, "postgres", "template0", "template1", "mysql", "sys", "master", "model", "msdb", "tempdb"):
            raise ConfigError(f"db.database must be letters, digits or '_' and not a system name (got {database!r})")
        self.host_port = config.get("port")
        if self.host_port is not None and not (type(self.host_port) is int and 0 < self.host_port < 65536):
            raise ConfigError(f"db.port must be 1-65535 (got {self.host_port!r})")
        self.steps = {what: self.read_step(what, config.get(what)) for what in ("migrate", "seed")}
        self.app_environment = config.get("env") or {}
        if not isinstance(self.app_environment, dict) or not all(isinstance(v, str) for v in self.app_environment.values()):
            raise ConfigError("db.env must map variable names to text")
        self.database = database
        # Two checkouts of one project (git worktrees) must not share a database.
        self.container = f"ac-db-{name}-{hashlib.sha256(str(root).encode()).hexdigest()[:6]}"
        self.engine = ENGINES[self.engine_name](self.shell, database)
        self.image = config.get("image") or self.engine.image

    @staticmethod
    def read_step(what, step):
        if step is None:
            return None
        if isinstance(step, dict) and len(step) == 1:
            run, folder = step.get("run"), step.get("sql")
            if isinstance(run, list) and run and all(isinstance(part, str) for part in run):
                return step
            if isinstance(folder, str) and folder:
                return step
        raise ConfigError(f'db.{what} must be {{"run": ["cmd", "arg"]}} or {{"sql": "folder"}}')

    def shell(self, script, *args, stdin=None):
        """Run a shell script inside the container; values arrive as $1, $2, never spliced in."""
        return docker("exec", "--interactive", self.container, "sh", "-c", script, "sh", *args, stdin=stdin or "")

    def inspect(self, check_engine=True):
        """The container's details, or None when there is none. Refuses a container that is not ours."""
        try:
            found = json.loads(docker("container", "inspect", self.container))[0]
        except AcDbError as error:
            if "no such container" in str(error).lower():
                return None
            raise
        engine = (found["Config"]["Labels"] or {}).get(LABEL)
        if engine is None:
            raise AcDbError(f"container {self.container} was not created by this script; refusing to touch it")
        if check_engine and engine != self.engine_name:
            raise AcDbError(f"the AC-DB runs {engine} but the settings name {self.engine_name}; run `down` first")
        return found

    def require_running(self):
        found = self.inspect()
        if not found or not found["State"]["Running"]:
            raise Unavailable("the AC-DB is not running; run `prepare` first")
        return found

    def address(self):
        found = self.require_running()
        environment = dict(entry.split("=", 1) for entry in found["Config"]["Env"] if "=" in entry)
        binding = found["NetworkSettings"]["Ports"][f"{self.engine.port}/tcp"][0]
        address = {"host": "127.0.0.1", "port": binding["HostPort"], "database": self.database,
                   "user": self.engine.user, "password": environment[self.engine.password_variable]}
        return {**address, "url": self.engine.url(address), "adonet": self.engine.adonet(address)}

    def variables(self):
        address = self.address()
        variables = {f"AC_DB_{key.upper()}": address[key] for key in ("host", "port", "database", "user", "password", "url")}
        for name, template in self.app_environment.items():
            variables[name] = re.sub(r"\{(host|port|database|user|password|url|adonet)\}",
                                     lambda match: address[match.group(1)], template)
        return variables

    def up(self):
        found = self.inspect()
        if found is None:
            password = "Ac1-" + secrets.token_hex(16)
            environment = {**self.engine.extra_environment, self.engine.password_variable: password}
            args = ["run", "--detach", "--name", self.container, "--label", f"{LABEL}={self.engine_name}",
                    "--publish", f"127.0.0.1:{self.host_port or ''}:{self.engine.port}"]
            if self.engine.platform:
                args += ["--platform", self.engine.platform]
            for key in environment:
                args += ["--env", key]  # the value comes from our environment, not the argument list
            try:
                docker(*args, self.image, env={**os.environ, **environment})
            except AcDbError:
                # A failed start can leave an empty container behind.
                execute(["docker", "rm", "--force", "--volumes", self.container])
                raise
        elif not found["State"]["Running"]:
            docker("start", self.container)
        self.wait_until_ready()
        self.engine.ensure()

    def wait_until_ready(self):
        deadline = time.monotonic() + READY_TIMEOUT_SECONDS
        while True:
            try:
                self.engine.ping()
                return
            except Unavailable:
                raise
            except AcDbError as error:
                found = self.inspect()
                if not found or not found["State"]["Running"]:
                    logs = execute(["docker", "logs", "--tail", "20", self.container])
                    raise Unavailable(f"the database stopped while starting:\n{logs.stdout}{logs.stderr}")
                if time.monotonic() > deadline:
                    raise Unavailable(f"the database did not answer within {READY_TIMEOUT_SECONDS}s: {error}")
                time.sleep(1)

    def step(self, what):
        self.require_running()
        step = self.steps[what]
        if step is None:
            return
        if "run" in step:
            code = self.run(step["run"], stdout=sys.stderr)
            if code != 0:
                raise AcDbError(f"{what} failed with exit code {code}: {' '.join(step['run'])}")
            return
        folder = self.root / step["sql"]
        files = sorted(folder.glob("*.sql"))
        if not files:
            raise ConfigError(f"db.{what}: no .sql files in {folder}")
        for file in files:
            try:
                self.engine.script(file.read_text(encoding="utf-8-sig"))
            except AcDbError as error:
                raise AcDbError(f"{what}: {file.name}: {error}")

    def snapshot(self):
        self.require_running()
        self.engine.snapshot()

    def restore(self):
        self.require_running()
        if not self.engine.has_snapshot():
            raise AcDbError("there is no baseline to restore; run `prepare` first")
        self.engine.restore()

    def prepare(self):
        self.up()
        self.engine.recreate()
        self.step("migrate")
        self.step("seed")
        self.snapshot()

    def run(self, command, stdout=None):
        try:
            return subprocess.run(command, cwd=self.root, env={**os.environ, **self.variables()}, stdout=stdout).returncode
        except (FileNotFoundError, PermissionError) as error:
            raise ConfigError(f"cannot run {command[0]}: {error}")

    def sessions(self):
        self.require_running()
        return self.engine.sessions()

    def status(self):
        found = self.inspect()
        if not found:
            return {"state": "absent", "container": self.container}
        if not found["State"]["Running"]:
            return {"state": "stopped", "container": self.container}
        address = self.address()
        return {"state": "running", "container": self.container, "engine": self.engine_name, "image": found["Config"]["Image"],
                "host": address["host"], "port": int(address["port"]), "database": self.database,
                "baseline": self.engine.has_snapshot()}

    def down(self):
        if self.inspect(check_engine=False):
            docker("rm", "--force", "--volumes", self.container)


def find_root(given):
    if given:
        return Path(given).resolve()
    result = execute(["git", "rev-parse", "--show-toplevel"])
    return Path(result.stdout.strip() if result.returncode == 0 else ".").resolve()


def load_config(root, path):
    file = Path(path) if path else root / ".sdd" / "ac.json"
    try:
        config = json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"{file} not found; /ac-prep writes it")
    except json.JSONDecodeError as error:
        raise ConfigError(f"{file} is not valid JSON: {error}")
    if not isinstance(config, dict) or not isinstance(config.get("db"), dict):
        raise ConfigError(f'{file} has no "db" section')
    return config["db"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", help="project root (default: the git top level)")
    parser.add_argument("--config", help="settings file (default: <root>/.sdd/ac.json)")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "restore", "sessions", "up", "migrate", "seed", "snapshot", "status", "env", "down"):
        commands.add_parser(name)
    commands.add_parser("run").add_argument("argv", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        root = find_root(args.root)
        db = AcDb(root, load_config(root, args.config))
        if args.command == "run":
            argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
            if not argv:
                raise ConfigError("run needs a command: ac_db.py run -- CMD ...")
            return db.run(argv)
        if args.command == "sessions":
            print(json.dumps({"sessions": db.sessions()}))
        elif args.command == "env":
            print(json.dumps(db.variables(), indent=2))
        else:
            if args.command in ("migrate", "seed"):
                db.step(args.command)
            elif args.command != "status":
                getattr(db, args.command)()
            print(json.dumps(db.status()))
        return 0
    except AcDbError as error:
        print(f"ac-db: {error}", file=sys.stderr)
        return error.exit_code


if __name__ == "__main__":
    sys.exit(main())
