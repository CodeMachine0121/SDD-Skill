---
name: review
description: >
  Independent diff review between /contract and /pr-prep. In a fresh context (a new
  session, ideally a different model or AI provider than the one that wrote the code),
  read only the branch diff, the feature's ARCH.md and the project's .sdd/REVIEW.md,
  then run two passes — integration/bug and security — and report findings graded
  Important / Nit / Pre-existing, each backed by file:line and a concrete failing
  scenario. Unresolved Important or security findings block the feature. Fix-and-review
  converges in at most 3 rounds. Outputs REVIEW-REPORT.md; creates .sdd/REVIEW.md on
  first use. Never edits source code.
  Triggered by: "review", "/review", "review the diff", "independent review",
  "security review of this feature", "/review init".
---

## Why this stage exists

`/contract` proves the code does what the PRD says. It cannot see what the PRD never
said: a missing ownership check, a side effect on a neighbouring module, a race, a
secret in a log. This stage looks for those, with three properties that make the look
worth having:

- **Fresh context.** The reviewer never saw the conversation that produced the code, so
  it cannot inherit that conversation's assumptions. A different model or provider is
  better still.
- **Project-defined failure.** `.sdd/REVIEW.md` says what counts as a failure in *this*
  project and what is noise. Every reviewer, from every provider, reads the same file.
- **Evidence or silence.** A finding without a `file:line` and a concrete failing
  scenario is not reported.

This skill is plain instructions plus git. It needs no vendor-specific command, plugin,
bot or hook, so any agent that can read files and run `git` can execute it.

---

## Modes

| Invocation | Does |
|---|---|
| `/review` | Run the next review round for the current feature |
| `/review init` | Create `.sdd/REVIEW.md` from the template (also runs automatically when the file is missing) |

---

## Step 0 — Fresh-context gate

Before reading anything else, decide whether *this* context may review.

**Refuse to review** when this conversation wrote or edited any file that will appear in
the diff (it ran `/implement`, `/improve-codebase`, or edited code by hand). Do not read
the diff. Print the hand-off below and stop:

```
This session wrote the code under review, so it cannot review it independently.
Open a new session — preferably with a different model or AI provider — at the
repository root and paste:

  Read skills/review/SKILL.md and follow it for feature "<feature folder>".
  Inputs: the branch diff, .sdd/<feature folder>/ARCH.md, .sdd/REVIEW.md.
  Do not use any earlier conversation as context.
```

Replace `skills/review/SKILL.md` with the path where this skill actually lives in the
project (for an installed plugin, its install path). In the new session, read only the
inputs listed in Step 2. Do not read `BRIEF.md`, `PRD.md`, `AC-PLAN.md`, `TEST-PLAN.md`,
`CONTRACT.md` or any chat export: they carry the author's framing, and `/contract` has already judged
the code against them.

> Exception: `/review init` (Step 1 only) may run in any session.

---

## Step 1 — Review rules (`.sdd/REVIEW.md`)

1. Look for `.sdd/REVIEW.md`. Present → read it in full and go to Step 2.
2. Missing (or `/review init`) → create it from
   [references/review-rules-template.md](references/review-rules-template.md):
   - Read `.sdd/PROJECT.md` (Non-Negotiables, Security Requirements, conventions) and the
     project's own agent instruction files if present (`AGENTS.md`, `CLAUDE.md`, rules
     folders, linter configs). Derive the **Fail conditions** from what they declare;
     do not invent policy the project never stated.
   - Fill **Sensitive paths** by scanning the repository layout for authentication,
     authorization, payment/billing, secrets/config, data migration and CI/CD
     definitions. List only paths that exist.
   - Fill **Do not report** with whatever the project's linters and formatters already
     enforce.
   - Show the draft to the user, apply their edits, then write the file. It is
     project policy, so the user owns it: never change an existing `REVIEW.md` without
     the user's consent.
3. `/review init` stops here.

---

## Step 2 — Gather inputs (and nothing else)

1. **Feature folder.** Find `.sdd/{yyyy-MM-dd}-{feature}/`. Several candidates → ask.
   Read `ARCH.md` in it (change scope, module boundaries, what was declared *not
   touched*). No ARCH.md → continue, and note in the report that scope could not be
   checked against a design.
2. **Base branch.** Use the project's default branch: `git symbolic-ref
   refs/remotes/origin/HEAD`, else `main`, else `master`; if still unknown, ask.
3. **Round and range.** Read `.sdd/{feature}/REVIEW-REPORT.md` if it exists.
   | State | Round | Diff to review |
   |---|---|---|
   | No report yet | 1 | `git diff $(git merge-base <base> HEAD)` — the whole feature, including uncommitted work |
   | Report exists, last round `BLOCKED` | last + 1 | `git diff <last round's Reviewed head>` — only what changed since the last round |
   | Report exists, last round `PASS` and `HEAD` unchanged | — | Nothing to do; report the existing verdict |
   | Report exists, last round `PASS`, new commits since | last + 1 | `git diff <last round's Reviewed head>` |
   | Next round would be **4** | — | **Stop.** See Step 6 |

   Record `Reviewed head` = `git rev-parse HEAD` and whether the working tree was dirty.
4. Drop files matching **Ignore paths** from the diff. If what remains is empty, write a
   `PASS` round with "no reviewable changes" and stop.
5. You may open any file in the repository to understand the code around a hunk — that
   is the code, not the author's framing. Stay inside the repository.

---

## Step 3 — Pass A: integration and bugs

Read the diff hunk by hunk, then the surrounding code each hunk depends on. Look for:

- **Contract breaks across modules** — a changed signature, return shape, error or
  default that existing callers outside the diff still rely on.
- **Scope drift** — changes to areas `ARCH.md` declared out of scope, or new modules it
  never designed.
- **Edge cases** — empty, zero, negative, maximum, absent, duplicate, out-of-order,
  timezone and rounding boundaries in the changed logic.
- **State and concurrency** — read-modify-write without a guard, double submission,
  partial writes without a transaction, retries that are not idempotent.
- **Error paths** — swallowed failures, errors turned into success, resources not
  released, cleanup that never runs.
- **Every Fail condition in `REVIEW.md`** — check each one explicitly against the diff.

## Step 4 — Pass B: security

### 4a. Scanner candidates

Run the scan script once per round, with the same base as this round's diff:

```
python3 <this skill's base directory>/scripts/sec_scan.py \
  --base <round base> --out .sdd/<feature>/SECURITY-SCAN.json
```

It runs whatever SARIF-producing scanners the project configured in
`.sdd/security-scanners.json` (template:
[references/security-scanners.example.json](references/security-scanners.example.json)),
or, without that file, the common ones it finds installed. Each scanner pulls its own
up-to-date rules and advisory data; the script adds built-in secret checks on added
lines and marks CVEs listed in the CISA Known Exploited Vulnerabilities catalog. It
prints one JSON line: which scanners ran, were missing or failed, KEV data freshness,
and candidate counts by scope. Full candidates are in the `--out` file.

- Network is allowed by default. Use `--offline` only when the user asks or the machine
  has no network; the script then falls back to cached data and says how old it is.
- No scanner installed, or all failed → continue with 4b alone and state it in the
  report's ceiling line. Never install tools on the user's machine without asking.
- Exit code 2 is a setup error (not a git repo, bad config): fix it or tell the user;
  it is never a verdict.

Treat every candidate as **input to Step 5, not a finding**. Scanners are noisy;
each candidate is verified like any other:

| Candidate | How to verify | If it holds |
|---|---|---|
| `scope: added-line` / `changed-file` | Read the lines; is the input really external, and is there no guard upstream? | Grade as usual (security ⇒ Important) |
| `category: secret` | Is it a real credential, not a test fixture or placeholder? Never copy the value into the report | Important; tell the user to rotate it, since removing it from the diff does not remove it from history |
| `category: dependency` | Is the vulnerable package actually used at that version, and does the diff add or upgrade it? | Added/changed by the diff ⇒ Important. Already there ⇒ Pre-existing |
| `kev: true` | Same as above | Important if this diff touches it; otherwise Pre-existing **and** listed first in the report as "actively exploited, upgrade now" |
| `scope: outside-diff` (not KEV) | Not reviewed this round | Count only, in the report's ceiling line |

### 4b. Manual pass

A separate pass with a separate mindset: assume an attacker controls every input that
crosses a trust boundary. Scanners match known patterns; this pass is what catches the
unknown instances of known classes. Check, in the language and framework the project
actually uses:

- **Authorization** — every read or write of a resource owned by a user, tenant or role
  checks that ownership; no lookup by a guessable identifier alone (IDOR).
- **Authentication** — new entry points are behind the same authentication as their
  neighbours; no debug or bypass route left reachable.
- **Injection** — queries, shell commands, templates, file paths, redirects and
  deserialization built from external input.
- **Secrets and data exposure** — credentials, tokens or personal data in code, config,
  logs, error messages or responses.
- **Outbound requests** — server-side fetches to user-supplied destinations (SSRF).
- **Supply chain and pipeline** — new dependencies, changed CI/CD definitions, scripts
  that run on install or deploy.
- **Crypto and randomness** — hand-rolled crypto, weak hashing for passwords, predictable
  tokens.

Every security finding is graded at least `Important`, unless `REVIEW.md` explicitly
lowers that category.

---

## Step 5 — Verify, then grade

Collect candidate findings from both passes. **Verify each one before reporting it**:
re-read the exact lines, follow the call path, and try to refute it — is there a guard
upstream, a middleware, a constraint, a caller that never passes that input? Keep a
finding only if it survives. A finding you cannot tie to a `file:line` and a concrete
failing scenario (*given this input or state → this wrong result*) is dropped, not
softened.

Then grade:

| Grade | Meaning | Blocks? |
|---|---|---|
| `Important` | A bug or security issue introduced or made reachable by this diff, or any hit on a `REVIEW.md` Fail condition | **Yes** |
| `Nit` | Real but minor: clarity, a cheaper construct, a missing log | No |
| `Pre-existing` | A real problem in code this diff did not introduce or make worse | No — recorded so it is not lost |

Rules:
- Nothing from **Do not report** is reported, at any grade.
- Tag security findings `[security]` in addition to their grade.
- No duplicates: one finding per root cause, listing every site it affects.
- Do not report "consider adding tests" as a finding; untested behavior is `/contract`'s
  domain. Report the *bug* the missing test would have caught, if there is one.

---

## Step 6 — Gate and convergence

Round verdict:

| Verdict | When |
|---|---|
| `PASS` | No open `Important` finding (every one is fixed in a later round or dismissed by a human) |
| `BLOCKED` | At least one open `Important` finding |
| `ESCALATED` | A 4th round would be needed |

- **Round limit: 3.** If round 3 ends `BLOCKED`, do not offer a round 4. Write
  `ESCALATED`, list the findings that keep recurring, and tell the user the problem is
  likely in the design, not the patch: revisit `ARCH.md` (or the PRD) with a human
  before more fixes.
- **Dismissal is human-only.** A human may mark an `Important` finding as a false
  positive by writing a reason in the report's *Dismissals* table. The reviewer never
  dismisses its own findings. A dismissed finding does not block.
- **Fixing is not this skill's job.** This skill never edits source code. Fixes are made
  in the author's session (`/implement`), committed with `/commit`, then a new
  round of `/review` runs in a fresh context again.
- **Feed the spec.** When a finding reveals a business rule the PRD never stated (for
  example, "a member may only use their own coupons"), say so in the report so the
  author can add it to `PRD.md` as a scenario before fixing.

---

## Step 7 — Write the report

Write or append to `.sdd/{feature}/REVIEW-REPORT.md` using
[references/review-report-template.md](references/review-report-template.md). Each round
is appended, never overwritten, so the history of what was found and fixed survives.
Record who reviewed (model/provider name, as far as the agent knows it) so the team can
see whether review really ran outside the author's context.

State the review's **ceiling** in the report: which scanners ran (and which were
missing), the KEV data date, and how many outside-diff candidates were not reviewed.
For continuous scanning of the main branch, see
[references/scheduled-security-scan.md](references/scheduled-security-scan.md).

Besides the scan output (`SECURITY-SCAN.json`), the report is the only file this skill
writes (plus `.sdd/REVIEW.md` in Step 1).

---

## Done — Report to the user

```
Review round <N> for "<feature>": <PASS | BLOCKED | ESCALATED>
Reviewed: <base>..<head> (<files> files, working tree <clean|dirty>), reviewer: <model>

Important: <n>  (<k> security)
  - [security] src/checkout/coupon_controller:42 — coupon looked up by code only; member A can redeem member B's coupon
Nit: <n> · Pre-existing: <n>
Spec gaps to add to PRD: <list or none>

Next: <fix in the author's session, commit, then /review in a fresh session  |  /commit then /pr-prep  |  stop and revisit the design with a human>
Report: .sdd/<feature>/REVIEW-REPORT.md
```

---

## Rules

- **Fresh context or no review.** Never review a diff this conversation helped write.
- **Inputs are the diff, ARCH.md, REVIEW.md, the scan output and the code itself.** Never the PRD, the
  brief, the acceptance or test plan, the contract matrix or the authoring conversation.
- **Evidence or silence.** Every finding has `file:line` and a concrete failing scenario,
  and survived an attempt to refute it.
- **`REVIEW.md` is the policy.** Apply its Fail conditions, skip its Do-not-report items,
  ignore its Ignore paths. Never edit it without the user's consent.
- **Grade honestly.** Security and Fail-condition hits are `Important`. Old problems are
  `Pre-existing`, never `Important`.
- **At most 3 rounds.** Round 2 onward reviews only the new diff. Past round 3, escalate
  to a human.
- **Humans dismiss, reviewers don't.** Only a human-written reason clears an `Important`.
- **Scanners propose, the reviewer decides.** A scanner hit is a candidate until it is
  verified; a scanner's silence is not proof of safety.
- **Never repeat a secret.** Cite the location and type of a leaked credential, never its
  value.
- **Non-mutating.** Never edit, stage, commit or revert source code.
- **Language- and tool-agnostic.** Use whatever language, framework and tooling the
  project uses; never assume one.
