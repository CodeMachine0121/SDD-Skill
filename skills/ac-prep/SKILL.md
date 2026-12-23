---
name: ac-prep
description: >
  Wrap a feature in end-to-end acceptance tests before it is built. Two modes:
  (1) PREPARE, between architecture and implement — turn the PRD's acceptance scenarios
  into black-box tests, prepare a throw-away database and test data, and prove the tests
  fail because the feature is missing; (2) VERIFY, between improve-codebase and contract —
  run the same tests and report whether they are green. Never commits changes to production code.
  Triggered by: "ac-prep", "/ac-prep", "/ac-prep verify", "acceptance tests",
  "prepare AC tests", "verify AC".
---

## Why this stage exists

`/implement` proves each unit; `/contract` reads code against the spec. Neither runs the
whole feature from the outside. This stage does: tests written from the spec before the
code exists go red, and must be green once the feature is built.

| Mode | When | Outcome |
|---|---|---|
| **PREPARE** — `/ac-prep` | after `/architecture`, before `/implement` | tests are red *for the right reason* |
| **VERIFY** — `/ac-prep verify` | after `/improve-codebase`, before `/contract`; again after later fixes | tests are green, or a list of what is not |

`/implement` does not run these tests and never changes them.

---

## Core rules

- **Expected outcomes come from the PRD; how to reach the system comes from ARCH.** Never
  derive an expected outcome from `ARCH.md`, existing code, or a test run.
- **Black box.** Tests use only what a user or client can reach: pages, API calls,
  messages, files. They never import production code. Read the database only when a
  scenario's outcome cannot be observed any other way.
- **Never commit a change to production code.** This skill writes tests, test data,
  `.sdd/ac.json` and `AC-PLAN.md`. The one exception is a temporary change that points the
  project at the throw-away database, when environment variables and local settings files
  cannot: the developer knows and agrees first, and it is undone before the run ends
  ([ac-db.md](references/ac-db.md)).
- **The project's tools first.** Language, test framework, database and commands come
  from the project (`CLAUDE.md`, `.claude/rules/`, `AGENTS.md`, `PROJECT.md`, existing
  tests, CI). Anything named here is a suggestion for when neither the project nor the
  user has a preference.
- **Only a throw-away database.** Never migrate, seed, reset or test against a database
  that this stage, or the project's own test setup, did not create.

---

## PREPARE

### Step 1 — Read

1. The feature folder's `PRD.md`. Missing → stop: "Run `/prd` first."
2. `BRIEF.md`, for the original examples and their data. Search `.sdd/UL-MAP.md` for
   this feature's terms.
3. `ARCH.md`, section **External Interface**: routes, inputs, visible responses, screens.
   Missing (a small change that skipped `/architecture`) → use the interface that exists
   today; ask the user about anything new. Never guess a route or a label.
4. `.sdd/ac.json` and existing `AC-PLAN.md` files. Any of them still notes a *Temporary
   connection change* → an earlier run was interrupted; undo it with the developer first
   ([ac-db.md](references/ac-db.md)). Then, an `AC-PLAN.md` for this feature → ask whether to
   continue or start over.

### Step 2 — Agree where the tests live

Look for existing integration or end-to-end tests: test folders, dependencies, CI jobs,
container setups. Then ask the user (≥3 options, recommended first, last one
"Other — type your own answer"):

- **Found** → name them and ask: extend them, or keep acceptance tests in a folder of
  their own? If they replace most collaborators with mocks, say so: they are not
  end-to-end, and a separate folder is the better recommendation.
- **Not found** → ask whether to add an integration-test setup to the project, in which
  folder, and with which framework. With no preference from project or user, suggest a
  browser test framework such as Playwright when the feature has a user interface, or a
  script that calls the API (for example in Python) when it is backend only.

A previous answer in `.sdd/ac.json` stands; mention it instead of asking again.

### Step 3 — Plan the scenarios

List every PRD scenario in `AC-PLAN.md` ([format](references/ac-plan-template.md)) with:

- **Level** — `e2e`, or `unit` when an outside test adds cost and no confidence (for
  example the tenth variation of one calculation). Each user story keeps at least its
  happy path, plus every rejection a user can see, as `e2e`. Give a reason for each `unit`.
- **Expected outcome** — from `Then`, translated to what the interface shows. When `ARCH.md`
  does not say how the outcome appears, ask; do not choose.
- **Data** — only what `Given` needs.

Present the table. Wait for **"Confirm"** or **"Go"**. The expected outcomes are then frozen.

### Step 4 — Prepare the environment

1. **Database.** The project already has a throw-away one (compose file, Testcontainers,
   a CI service) → use it. Otherwise, if the feature stores data, use the AC-DB script:
   see [references/ac-db.md](references/ac-db.md). It needs Docker; ask before adding it. Before
   the first migration, tell the developer how the project will be pointed at it and confirm
   which database the migration command targets.
2. **Data, in two layers.** *Shared seed*: reference data every scenario needs, part of the
   baseline. *Scenario data*: created by each test from its own `Given`, through the public
   interface when possible. Restore the baseline before each test, so order never matters, and run
   tests that share a database one at a time.
   Use invented data, never copies of real records.
3. **Settings.** Record paths and commands in `.sdd/ac.json`
   ([example](references/ac-config.example.json)). Tests read addresses and credentials from
   environment variables only, so the same tests run locally and in CI. No secrets in the file.
4. **Outside services** the feature calls → a local stand-in at the network boundary.
   Never call a real payment, mail or partner service.

### Step 5 — Write the tests

Per the project's test conventions, one test per `e2e` row:

- Name it after the scenario, in domain vocabulary. No scenario numbers.
- Assert the row's expected outcome exactly: visible text, value, response status and body.
- Find screen elements the way a user does (role, label, text), not by styling or structure.
- Wait for conditions, never for fixed times.
- **"Nothing happens" needs a companion.** A test that something is *not* sent or shown also
  passes when the feature does not exist. In the same test, first show the positive case
  working.
- Keep them **out of the default test run** with the framework's own marker, or a separate
  folder and command. The default run and CI must stay green while the feature is unbuilt.

### Step 6 — Prove the red

Start the application against the throw-away database, and confirm it really uses it (see
[ac-db.md](references/ac-db.md)) before any test writes data. Run only the acceptance tests
and classify every result:

| Result | Meaning | Action |
|---|---|---|
| `red` | the asserted outcome is absent because the feature is missing | correct |
| `broken` | application did not start, no connection, bad data, error in the test | fix it and run again |
| `already green` | passes before anything is built | see below |

A missing route or screen counts as `red` only if the test's own setup succeeded.

**Already green** has two causes. The behavior exists today (check it against the BRIEF's
Current State) → keep the test as a regression guard and mark it. Or the test is too weak →
strengthen it until it is red.

PREPARE is finished only when nothing is `broken` and every `already green` is explained.

### Step 7 — Record and commit

1. Before any commit: fill in the first-run results in `AC-PLAN.md`. Stop the application, remove the
   database this stage created, and undo any temporary connection change.
2. Run the project's default tests: still green, acceptance tests not included.
3. Show the user the result, then commit tests, data and settings per
   [`commit`](../commit/SKILL.md), as one `test` commit. Record its hash in `AC-PLAN.md` as
   **Prepared at**, and commit that update too if the project tracks `.sdd/`.

---

## VERIFY

1. Read `AC-PLAN.md` and `.sdd/ac.json`. No plan → stop: "Run `/ac-prep` first."
   A *Temporary connection change* noted in any `AC-PLAN.md` → undo it first, with the developer.
   Uncommitted changes outside `.sdd/` → stop: "Run `/commit` first"; the result must describe a commit.
2. **Check the tests were not bent.** `git diff <Prepared at>..HEAD -- <test and data paths>`.
   Skip changes the plan already lists as approved. Any other changed expected outcome, removed
   or skipped test → report it and stop until the user decides. Mechanical changes (a moved file, a renamed label) → list them and continue.
3. Prepare the database from scratch, start the application against it, confirm it uses it,
   and run **all** acceptance tests of this feature. Then stop the application and undo
   any temporary connection change, also when tests failed, before anything is edited or
   committed. A later re-run repeats this whole step.
4. For each failure, find out why it is red before changing anything, then say where it belongs.
   Never fix production code here:

   | Cause | Go to |
   |---|---|
   | The feature produces another outcome | `/implement`, with the scenario, expected and actual |
   | The application or database did not start | fix the environment here and run again |
   | The test or its data is wrong and the production code is right | propose the change; edit only after the developer agrees |
   | The scenario itself is wrong | `/prd` with the user, then update the plan and the test |

   **When the test is wrong**, show the developer, per test: what `PRD.md` or `ARCH.md` says,
   what the test does instead, what the application returned, and the proposed change. Wait for
   their answer. Agreed → edit the test, record it in `AC-PLAN.md` under *Changes since
   prepared*, run again, and commit it separately from production code. Not agreed → the test
   stays as it is.

   A test that fails and then passes on a re-run is `flaky`, not green: find the cause.
5. **All green** → ask the user whether to include the tests in the default run and CI. CI has
   no AC-DB script: there the project supplies its own database and sets the same environment
   variables. If yes, remove the marker, run the default tests connected to the throw-away
   database as in step 3, and commit.
6. Record the result and the verified commit in `AC-PLAN.md`. Remove the database this
   stage created, also when tests failed. No temporary connection change may be left.

---

## Done — Report

```
PREPARE: Acceptance tests ready for "<feature>".
  N scenarios · E e2e · U left to unit tests
  First run: R red · G already green (existing behavior) · 0 broken
  Tests: <folder>   Run: <command>
  Connected by: <environment | file> — <temporary changes: none | undone: file>
  Next: /implement

VERIFY: <PASS | FAIL> for "<feature>" at <short sha> — P/E green
  Failing: <scenario> — expected <x>, got <y> → <stage>
  Tests changed since prepared: <none | list>
  Connected by: <environment | file> — <temporary changes: none | undone: file>
  Next: /contract   (or the stages listed above)
```

Report only what was run. If the environment could not start, say so and say why; that is
`broken`, never `red` and never PASS.
