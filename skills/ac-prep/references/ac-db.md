# AC-DB

`scripts/ac_db.py` runs a throw-away database in Docker. It is the fallback when the
project has no test database of its own. It supports PostgreSQL, MySQL and SQL Server;
for anything else, use a container setup in the project's own tooling.

Settings are in `.sdd/ac.json`, key `db` ([example](ac-config.example.json)). Take `engine`
and `image` from what the project runs in production; ask if that is unknown. `migrate` should
be the project's own migration command, so the tables match the real ones.

## Flow

```sh
ac_db() { python3 "<this skill's base directory>/scripts/ac_db.py" "$@"; }

ac_db prepare                    # new container → migrate → seed → baseline
ac_db run -- <app command>       # start the application on it (in the background)
ac_db run -- <test command>      # run the tests with the same variables
ac_db down                       # remove it with all its data
```

## Before the first `prepare`

A `run` step is the project's own command. It connects wherever its settings say, and a wrong
variable name can send a migration to a real database. The script cannot prevent that, so:

1. Read the project's migration code and settings files. Name the exact variable (or option)
   that decides the database, and whether a settings file overrides it.
2. Map that variable in `env`. If the command takes the address as an option, map a
   variable of your own and pass it through a shell:
   `["sh", "-c", "<command> --url \"$MIGRATE_URL\""]`. If it reads the address only from a
   file, use `{"sql": "folder"}` instead.
3. Show the developer the command, the variable and where you found it. Wait for their
   agreement. Repeat this whenever `migrate`, `seed` or `env` changes.

If `prepare` reports no tables after `migrate`, assume another database was changed. Stop and
tell the developer; do not run it again.

## Settings and behavior

- `migrate` and `seed` take `{"run": ["cmd", "arg"]}` or `{"sql": "folder"}` (every `*.sql`,
  in name order). Commands are argument arrays, not shell strings.
- `env` maps the variables the application reads to `{url}`, `{adonet}`, `{host}`, `{port}`,
  `{database}`, `{user}`, `{password}`. This is what points the application at the AC-DB.
- Tests call `restore` before each test. It takes under a second on a small database and cuts
  off open sessions, so the application's first query may need to reconnect. If its connection
  pool does not retry, send one harmless request after each restore.
- Test code must not contain the script's path, which differs per machine. Pass the restore
  command in as an environment variable; when it is not set (CI), the project's own setup resets
  the data.
- **Run the tests one at a time.** They share one database, and a `restore` for one test cuts
  off every other. Many test runners work in parallel by default: turn that off for these tests.
- Migrations, seed or image changed → run `prepare` again. It creates a new container, normally
  on another port, so restart the application afterwards.

## Confirm the application uses it

A wrong setting could leave the application on a real database. Before any test writes:

1. Start the application with `run`, and send one read-only request that reaches the database.
2. `ac_db sessions` must report at least 1. At 0, stop: the application is connected elsewhere.
   Applications that close connections at once can show 0; then check their logged
   database address instead. Do not continue on a guess.

Exit codes: 0 ok, 1 the step failed, 2 configuration, 3 Docker or database unavailable.
Code 3 is an environment problem (`broken`), never a red test.
