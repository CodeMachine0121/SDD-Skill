# sdd-skills

> Skills that take a feature from domain language to a reviewed, merge-ready pull request.

Inspired by Matt Pocock's talk [*It Ain't Broke: Why Software Fundamentals Matter More Than Ever*](https://www.youtube.com/watch?v=v4F1gFy-hqg&t=24s): AI writes spaghetti faster than any human, so Ubiquitous Language, specification by example, deep modules and real tests matter *more*, not less. Each skill turns one of those fundamentals into a stage of the [SDD](https://coding-afternoon.com/gsi-protocol/) workflow.

📊 Visual guide: [`docs/workflow.html`](docs/workflow.html)

---

## Workflow

```
ubiquitous-language-mapping · prd project · review init      ← once per project
sdd-gc                                                       ← whenever you want to clean up .sdd/

clarify → prd → architecture → ac-prep → implement → improve-codebase
                               tests red   code-first │ tdd
        → ac-prep verify → contract → review → commit → pr-prep
          tests green      spec gate   diff + security gate
```

Every stage reads and writes plain files under `.sdd/`. After `pr-prep`, your existing CI, code owners and branch protection decide the merge. When a bug escapes to production, add a rule to `.sdd/REVIEW.md` so every future review checks for it.

| Skill | Trigger | What it does | Output |
|---|---|---|---|
| `ubiquitous-language-mapping` | `/ul-init`, `/ul-update` | Domain glossary bridging business terms, code names and UI labels; every other skill speaks its vocabulary | `.sdd/UL-MAP.md` |
| `clarify` | `/clarify` | Checks what the system already does, reaches intent consensus on the gap, then pins behavior with examples (happy path, boundaries, exceptions) in business language only | `BRIEF.md` |
| `prd` | `/prd`, `/prd project` | Feature: business-language PRD with Gherkin acceptance criteria. Project: vision, tech stack, conventions | `PRD.md`, `.sdd/PROJECT.md` |
| `architecture` | `/architecture`, `/arch` | Compares lowest-cost and best-practice approaches for you to choose; then change scope, new modules and responsibilities, extension seams; maps every scenario to a component | `ARCH.md` |
| `ac-prep` | `/ac-prep`, `/ac-prep verify` | Before the build: end-to-end tests from the PRD, test data and a throw-away database, proven red for the right reason. After it: runs them again and reports whether they are green | acceptance tests, `AC-PLAN.md`, `.sdd/ac.json` |
| `implement` | `/implement [code-first\|tdd]` | Builds the feature. Code-first (default) or TDD; both pin expected outcomes from the PRD first and end green at 100% coverage of changed code | code, tests, commits |
| `improve-codebase` | `/improve-codebase` | Consolidates scattered logic into deep modules with interface tests | refactored modules |
| `contract` | `/contract` | Spec gate: derives each clause's expected outcome from the PRD, then judges test and code against it independently | `CONTRACT.md` |
| `review` | `/review`, `/review init` | Diff and security gate in a fresh context, ideally another model; graded findings, max 3 rounds | `REVIEW-REPORT.md`, `.sdd/REVIEW.md` |
| `commit` | `/commit` | English Conventional Commits, one per unit of work, no SDD ids in messages | commits |
| `pr-prep` | `/pr-prep` | Grades risk (Low/Medium/High) and drafts the PR from verified sources | `PR.md` |
| `sdd-gc` | `/sdd-gc [specs\|review]` | On demand, outside the workflow: carries what is still valid from replaced specs into the newer one, deletes the old folder, deletes specs of features that no longer exist, and prunes review rules. Confirms first | updated `.sdd/` |

Only `implement` and `improve-codebase` edit production code; `ac-prep` writes tests and test data, and may point the project at its throw-away database with a temporary, uncommitted change the developer agrees to. All skills are language- and tool-agnostic: the language, test framework and commands come from your project.

---

## Key ideas

**Code-first earns back what TDD gives for free.** TDD's small steps fit *human* working memory; a model can hold the whole feature. Code-first is allowed only with three guarantees: expected outcomes pinned from the PRD before coding (**oracle**), every test proven able to fail (**falsify**), and 100% of changed lines and branches covered (**coverage gate**). Use TDD for algorithms, money and legacy code.

**Acceptance tests wrap the build.** `ac-prep` writes black-box tests before the code exists: expected outcomes from the PRD, routes and screens from `ARCH.md`. They stay out of the default test run until they are green, and `implement` may neither run nor change them, so they cannot be bent to fit the code. Projects without a test database can use `skills/ac-prep/scripts/ac_db.py`: a disposable PostgreSQL, MySQL or SQL Server in Docker that returns to its seeded baseline before every test ([guide](skills/ac-prep/references/ac-db.md)).

**Two gates, two questions.** `contract` asks *does the code do what the PRD says?* `review` asks *what did the PRD never say?* It refuses to review code written in its own conversation, reads only the diff, `ARCH.md` and `.sdd/REVIEW.md`, and reports only findings with `file:line` and a concrete failing scenario:

| Grade | Blocks? |
|---|---|
| Important (bugs, security, `REVIEW.md` fail conditions) | Yes; only a human can dismiss, with a reason |
| Nit | No |
| Pre-existing | No; recorded |

**Security scanning wraps the tools you already use.** `skills/review/scripts/sec_scan.py` runs your SARIF scanners (Semgrep, OSV-Scanner, Trivy, Gitleaks, CodeQL…, set in `.sdd/security-scanners.json`), adds built-in secret checks, and flags CVEs on the CISA Known Exploited Vulnerabilities list. Scanners update their own rules online; the script falls back to cache offline. Hits are candidates the reviewer verifies, never verdicts. Run it daily on main with `--all --fail-on high` to catch vulnerabilities published after merge ([guide](skills/review/references/scheduled-security-scan.md)).

---

## Installation

The repo is a Claude Code plugin marketplace (`SDD-Skill`) listing the plugin `sdd-skills`:

```text
/plugin marketplace add CodeMachine0121/SDD-Skill
/plugin install sdd-skills@SDD-Skill
```

Update later with `/plugin marketplace update SDD-Skill` and `/plugin update sdd-skills@SDD-Skill`.

**Any other AI tool.** Skills are plain `SKILL.md` files; nothing requires a vendor-specific command, plugin or hook. In any agent that can read files and run `git`:

```text
Read skills/<stage>/SKILL.md and follow it for feature "<yyyy-MM-dd-feature>".
```

Keep project facts in `.sdd/PROJECT.md` and let each tool's instruction file (`AGENTS.md`, `CLAUDE.md`, …) point to it. Writing with one model and reviewing with another is exactly what `/review` wants.

---

## Jev (optional)

[Jev](https://docs.typesafe.ai/api) is TypeSafe's decision model: it picks from fixed answers with probabilities, so checks no longer rest on one model grading its own work.

| Where | Checks |
|---|---|
| `clarify` | Change size → which stages to run; examples cover happy path, boundary, exception |
| `prd` | Business language, concrete `Then`, canonical UL terms |
| `architecture` | Every scenario mapped to a component |
| `implement` (code-first) | Pinned outcomes match each scenario's `Then` |
| `contract` | Per clause: test asserts the oracle, code produces it |

Document checks run as a Claude Code hook on save; the rest are script steps. Without a key, everything is skipped and the workflow runs unchanged. Set the key as `JEV_API_KEY`, or on macOS in the Keychain (`security add-generic-password -s jev -a "$USER" -w`). Never commit it. Cost is about $0.003 per feature.

---

## `.sdd/` layout

```
.sdd/
├── UL-MAP.md  PROJECT.md  REVIEW.md  ac.json  security-scanners.json
└── {yyyy-MM-dd}-{feature}/
    ├── BRIEF.md  PRD.md  ARCH.md  AC-PLAN.md  TEST-PLAN.md
    └── CONTRACT.md  REVIEW-REPORT.md  SECURITY-SCAN.json  PR.md
```
