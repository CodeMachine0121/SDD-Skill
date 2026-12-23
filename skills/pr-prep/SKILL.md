---
name: pr-prep
description: >
  Last local stage before opening a pull request. Checks that the feature's review is
  PASS for the current HEAD, classifies the branch's risk (Low / Medium / High) from the
  changed paths and size using .sdd/REVIEW.md, and drafts the pull-request description —
  summary, testing, risk, how to revert, and where a human reviewer should look first —
  from PRD.md, CONTRACT.md and REVIEW-REPORT.md. Outputs PR.md. Does not push or open the
  pull request unless asked. Never edits source code.
  Triggered by: "pr-prep", "/pr-prep", "prepare the PR", "write the PR description",
  "PR risk".
---

## Why this stage exists

`/commit` leaves clean commits on a local branch. The people who approve the pull request
need something else: how risky it is, how it was tested, how to undo it, and which few
lines deserve their attention. This skill assembles that from documents the workflow has
already produced, so the description reflects what was verified rather than what the
author remembers.

It uses only git and files. The output is plain Markdown that pastes into any hosting
platform's pull-request or merge-request form.

---

## Step 1 — Pre-flight

1. **Feature folder.** Find `.sdd/{yyyy-MM-dd}-{feature}/`. Several candidates → ask.
2. **Branch.** Determine the base branch (`git symbolic-ref refs/remotes/origin/HEAD`,
   else `main`, else `master`; ask if unknown). Refuse to run on the base branch itself.
   No commits ahead of base → stop: nothing to prepare.
3. **Clean tree.** Uncommitted changes → stop and point to `/commit`. A description must
   describe exactly what will be pushed.
4. **Review gate.** Read `REVIEW-REPORT.md`.
   | State | Action |
   |---|---|
   | Missing | Stop: "Run `/review` in a fresh session first." |
   | Last round `BLOCKED` or `ESCALATED` | Stop and list the open `Important` findings |
   | Last round `PASS`, but commits exist after its `Reviewed head` | Stop: the newest commits were never reviewed. List them; run `/review` again |
   | Last round `PASS` and `Reviewed head` = `HEAD` (or only commits that touch Ignore paths or `.sdd/` follow it) | Continue |
5. **Contract.** Read `CONTRACT.md`. Missing → warn and continue; the Testing section will
   say conformance was not audited. Any 🔴 violation, ❌ gap or 🟠 mis-asserted clause →
   stop and list them; a pull request should not ship a known spec failure.
6. **Acceptance tests.** Read `AC-PLAN.md`. Missing → warn and continue; Testing says no
   end-to-end tests were run. `Last verify` is not `PASS`, or commits other than `.sdd/`
   changes follow the verified one (review fixes, for example) → stop: "Run
   `/ac-prep verify`."
7. Read `.sdd/REVIEW.md` (Sensitive paths, Ignore paths, Risk thresholds), `PRD.md`, and
   `.sdd/PROJECT.md` (test and build commands, conventions).

The user may override any stop in steps 4–6 explicitly. Record the override in the
description's Risk section so reviewers see it.

---

## Step 2 — Classify risk

Collect the facts first, from git only:

```
git diff --stat <merge-base>..HEAD
git diff --name-status <merge-base>..HEAD
git log --oneline <merge-base>..HEAD
```

Exclude Ignore paths. Then apply `REVIEW.md`'s **Risk thresholds** table. When
`REVIEW.md` has no thresholds, use these defaults:

| Level | Rule |
|---|---|
| **High** | Any changed file under a Sensitive path, **or** more than 800 changed lines |
| **Medium** | A data schema or migration, a public interface (API, event, exported module), a dependency manifest, or deployment/runtime configuration changes, **or** more than 300 changed lines |
| **Low** | Everything else |

Take the highest level any rule reaches. Record **every** rule that fired and the files
that triggered it; the reviewer needs the reasons, not just the label. Also raise to at
least Medium when the review report has any human dismissal of an `Important` finding.

**Ownership check.** If the repository has a code-owners file (for example `CODEOWNERS`,
`.github/CODEOWNERS`, `docs/CODEOWNERS`, or the platform's equivalent), list the owners
whose approval the changed paths will require. If a changed file under a Sensitive path
has no owner rule, flag it: the platform will not force a human to look at it.

---

## Step 3 — Pick where a human should look first

Choose the **2–3** places in the diff where a human's attention buys the most. Rank by:

1. Lines that fixed an `Important` or security finding in `REVIEW-REPORT.md` — confirm the
   fix is right.
2. Changes under Sensitive paths.
3. The core decision of the feature as `ARCH.md` describes it (the new module's main
   entry point).
4. Lines a dismissal in the review report refers to.

For each, give `file:start-end`, roughly how many lines, and one sentence on *what to
check* there. Do not list more than 3; a long list is a list nobody reads.

---

## Step 4 — Draft the description

Write `.sdd/{feature}/PR.md` from [references/pr-template.md](references/pr-template.md).
Fill each section from its source; never from memory:

| Section | Source |
|---|---|
| Title | One Conventional-Commit-style line in English, the behavior of the whole branch |
| Risk | Step 2: level, every rule that fired, owners required, any override |
| Summary | `PRD.md` goal and scenarios, in business language — what users can now do |
| Changes | `git diff --stat`, grouped by module in `UL-MAP.md` vocabulary |
| Testing | Commands from `PROJECT.md` (or the project's instruction files) and their result **run now** on `HEAD`; acceptance results from `AC-PLAN.md`; conformance totals from `CONTRACT.md`; review rounds and findings from `REVIEW-REPORT.md` |
| How to revert | See below |
| Where to look first | Step 3 |
| Known issues | `Pre-existing` findings and `Nit`s left open, so nobody rediscovers them |

**Testing must be real.** Run the project's test command on `HEAD` now and report what it
printed (pass/fail counts). If it cannot run locally, say so; never write "all tests
pass" without having seen it.

**How to revert** — inspect the diff and state the cheapest safe undo:
- A feature flag or configuration switch guards the behavior → name it and its off value.
- No schema or data change → "revert the merge commit".
- A schema or data migration is included → say whether it is backward compatible, and the
  order of steps (roll back code first, or migration first). If a revert would lose data,
  say so plainly in Risk.

**Language.** The description is written in English, like commits, unless `PROJECT.md`
names another language for pull requests. Follow `/commit`'s rule: no SDD identifiers
(AC numbers, test-case ids, document filenames, feature-folder dates) in the title. The
body may link to `.sdd/` documents if the project commits them.

---

## Step 5 — Hand off

Show the user the draft and the risk reasons. Then:

- Do **not** push, open the pull request, request reviewers or set labels unless the
  user asks.
- If asked, use the platform tool the user has (for example a hosting provider's CLI)
  with `PR.md` as the body. If none is available, give the user the branch name and the
  file to paste.

---

## Done — Report

```
PR prepared for "<feature>" — risk: <High | Medium | Low>
  Fired: <rule> (<files>) · <rule> (<files>)
  Owners required: <owners or "none found">  <warning if a sensitive path has no owner>
Testing (run now on <short sha>): <passed>/<total> · acceptance <P>/<E> · contract <X>/<N> conform · review PASS in round <k>
Look first: <file:range> — <why> · <file:range> — <why>
Revert: <one line>
Draft: .sdd/<feature>/PR.md
```

---

## Rules

- **Gate on review, contract and acceptance tests.** No `PASS` review for the current `HEAD`,
  a known spec failure in `CONTRACT.md`, or an `AC-PLAN.md` not verified as `PASS`, means no description — unless the user overrides, and the
  override is printed in Risk.
- **Facts from sources.** Every statement in the description traces to git, a test run
  done now, or an `.sdd/` document. Nothing from recollection.
- **Risk shows its reasons.** Always list every rule that fired and the files behind it.
- **Three places, not ten.** "Where to look first" names at most 3.
- **Non-mutating.** Never edit source code. The only file this skill writes is
  `.sdd/{feature}/PR.md`.
- **No outward action without asking.** Pushing and opening the pull request are the
  user's call.
- **Language- and platform-agnostic.** Use the project's own commands and hosting
  platform; never assume a language, test framework or provider.
