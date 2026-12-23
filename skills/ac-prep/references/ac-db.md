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

## Point the project at the AC-DB

Use the first way that works, and tell the developer which one:

| | Way | When | Rules |
|---|---|---|---|
| 1 | **Environment variables** — map them in `env` | the project reads its address from the environment | nothing in the project changes |
| 2 | **Local settings file** — such as `.env.local` or `.env` | it reads the address from a file | prefer an override file of its own that git ignores |
| 3 | **Temporary code or tracked-settings change** | the address is fixed there | smallest possible edit; **never committed** |

For ways 2 and 3:

1. **Tell the developer before changing anything**: which file, what changes, and that it is
   temporary. For way 3, wait for their agreement.
2. **Undo leftovers first.** If any `AC-PLAN.md` under `.sdd/` still notes a *Temporary connection
   change*, or a backup from step 3 exists, an earlier run was interrupted: the file now holds
   the throw-away address and the backup holds the developer's values. Restore it with the
   developer before going on. **Never overwrite an existing backup.**
3. Keep a way back:

   | The file is | Before the change | To undo |
   |---|---|---|
   | new | nothing | delete it |
   | tracked by git | it must have no uncommitted changes; otherwise stop and ask | `git restore <file>` |
   | anything else, such as `.env` | copy it to a folder **outside the repository** that is not cleared automatically, readable only by the developer; it may hold secrets | copy the backup over it, compare the two, then delete the backup |

4. Note the file, the change and how to undo it (with the backup's location) in `AC-PLAN.md`
   under *Temporary connection change*, before editing the file.
5. Set `"connect_by": "file"`. Port and password are new for every container, so the address is
   written *between* starting the database and migrating.

   Start the database and print its address:

   ```sh
   ac_db down && ac_db up && ac_db env
   ```

   Write that address into the file. Read the file back and check that host, port and database
   match. Only then:

   ```sh
   ac_db migrate && ac_db seed && ac_db snapshot
   ```

   Keep the `&&`: after a failed `migrate`, `seed` would write to the same wrong database.
6. **Undo it as soon as the tests have run, also after a failure, and always before a commit.**
   Stop the application first: one that reloads its settings would connect to the developer's
   database while tests still write. Check that `git status` is as it was before, remove the note, and tell the developer it is
   undone.

If way 3 is needed every time, suggest making the address configurable as a separate change
through `/implement`.

## Before the first migration

A `run` step is the project's own command. It connects wherever its settings say, and a wrong
variable name can send a migration to a real database. The script cannot prevent that, so:

1. Read the project's migration code and settings files. Name the exact variable (or option)
   that decides the database, and whether a settings file overrides it.
2. Choose the way above. If the command takes the address as an option, map a
   variable of your own and pass it through a shell:
   `["sh", "-c", "<command> --url \"$MIGRATE_URL\""]`.
3. Show the developer the command, the variable or file, and where you found it. Wait for their
   agreement. Repeat this whenever `migrate`, `seed`, `env`, `connect_by` or the file changes.

If `migrate` succeeds but the script reports no tables, assume another database was changed. Stop and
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
- Migrations, seed or image changed → run `prepare` again (or the steps above with
  `connect_by: file`). It creates a new container, normally
  on another port, so restart the application afterwards.

## Confirm the application uses it

A wrong setting could leave the application on a real database. Before any test writes:

1. Start the application with `run`, and send one read-only request that reaches the database.
2. `ac_db sessions` must report at least 1. At 0, stop: the application is connected elsewhere.
   Applications that close connections at once can show 0; then check their logged
   database address instead. Do not continue on a guess.

## Known limits

- The no-tables check after `migrate` is a safety net, not proof. It misses a wrong target when the
  image puts tables of its own in every new database (TimescaleDB, for example), and `seed` is not
  checked at all.
- Hiding inherited addresses covers common URLs and connection strings only, not separate
  variables such as `PGHOST` or driver-specific formats.
- SQL Server: `restore` turns Service Broker off. An application that uses query notifications
  needs it enabled again after each restore.

Exit codes: 0 ok, 1 the step failed, 2 configuration, 3 Docker or database unavailable.
Code 3 is an environment problem (`broken`), never a red test.
