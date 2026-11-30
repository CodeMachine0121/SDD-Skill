# sdd-skills

> A Claude Code plugin whose skills guide software development from domain language all the way to production-ready code.

---

## Inspiration

This project was sparked by Matt Pocock's talk **["It Ain't Broke: Why Software Fundamentals Matter More Than Ever"](https://www.youtube.com/watch?v=v4F1gFy-hqg&t=24s)**.

The core argument: AI coding tools are powerful, but the developers who succeed with them are the ones who double down on engineering fundamentals — not the ones who try to skip them. Ubiquitous Language, vertical slices, TDD, and deep modules don't become less important when AI is in the loop. They become *more* important, because AI can produce spaghetti faster than any human ever could.

> "The devs who succeed aren't the ones who delegate everything or nothing to AI. They're the ones who fall back on engineering fundamentals... the principles that make it work didn't break. They got more important."
> — Matt Pocock

Forge turns those fundamentals into a concrete, skill-by-skill workflow for the [SDD ecosystem](https://coding-afternoon.com/gsi-protocol/).

---

## Overview

Forge provides a structured, repeatable development workflow powered by Claude Code skills. Each skill owns one phase of the process, keeping responsibilities sharp and handoffs clean.

```
ubiquitous-language-mapping                       ← foundation, run once per project (then keep it updated)

clarify → prd → architecture → implement → improve-codebase → contract
                                └ code-first (default) │ tdd      └ final gate
```

Every feature runs the same line, ending at `/contract`, which audits the finished, refactored code against the PRD. Optionally, **[Jev](#jev--optional-independent-checks)** — a separate decision model — checks each stage's output, so no stage rests only on Claude grading its own work.

**The `.sdd/` folder** (Software Design Documents) is the shared workspace — skills read from and write to it, giving you a living record of domain knowledge, requirements, and decisions.

> 📊 **Visual guide:** open [`docs/workflow.html`](docs/workflow.html) for a single-file, self-contained page explaining each stage's purpose, inputs, and outputs.

---

## Installation

This repo is both a Claude Code **plugin marketplace** (`SDD-Skill`) and the **plugin** it lists (`sdd-skills`). Inside Claude Code, add the marketplace, then install the plugin from it:

```text
/plugin marketplace add CodeMachine0121/SDD-Skill
/plugin install sdd-skills@SDD-Skill
```

Or from your shell, without opening a session:

```bash
claude plugin marketplace add CodeMachine0121/SDD-Skill
claude plugin install sdd-skills@SDD-Skill
```

Restart Claude Code and the skills are available — as `/clarify`, `/prd`, … or by their namespaced form, e.g. `/sdd-skills:clarify`. Run `/plugin` to see what is installed.

To pick up a new release later:

```text
/plugin marketplace update SDD-Skill
/plugin update sdd-skills@SDD-Skill
```

---

## Skills

### `ubiquitous-language-mapping` — Ubiquitous Language Map
**Run this first.** Scans the codebase and creates `.sdd/UL-MAP.md` — a domain glossary that bridges business terms, code names, and UI labels.

- `INIT`: generate a fresh map from existing source files
- `UPDATE`: add, refine, or deprecate terms as the domain evolves

All downstream skills depend on this map to phrase questions and generate artifacts in the project's own language.

---

### `clarify` — Requirements Brief
Reaches full intent consensus with you before a single line is written. Once the intent is captured, it pins the behavior down with **concrete examples** — covering the happy path plus every boundary and exception — and folds them into a structured `BRIEF.md` written **purely in business language**, ready to hand to PRD.

- Runs a structured consensus loop (Investigate → Questions → Examples → Proposal)
- **Specification by Example:** every behavior rule is agreed via real examples; each example carries only the data that affects the behavior (data minimality)
- **Business language only:** no technical terms in the brief — domain vocabulary only, so the spec stays about *what* not *how*
- Never edits source files
- Outputs `.sdd/{date}-{feature}/BRIEF.md`

---

### `prd` — Product Requirements Document
Conducts a requirements interview grounded in the UL Map, then generates a formal PRD. Two modes:

- **Feature mode** (`/prd`): interview → PRD for a specific feature; also updates UL-MAP with any new terms. The PRD stays a **business specification** (no service/class/method names) and turns the brief's requirement examples into **Gherkin acceptance criteria** inline — no separate `.feature` file
- **Project mode** (`/prd project`): analyze architecture + UL-MAP → produce/update `.sdd/PROJECT.md` (vision, tech stack, conventions)

> **Standalone use:** run `/prd project` anytime to keep the project overview in sync with reality — no feature needed.

---

### `architecture` — Technical Design
The **"how"** stage that PRD deliberately leaves out. Reads the feature's `PRD.md` and designs the build plan: the change scope, the new classes/modules and their responsibilities (as a table), and the seams that keep future requirements cheap to add.

- Reads `PRD.md` (its Gherkin acceptance criteria are the design contract), plus `PROJECT.md` / `UL-MAP.md` and the existing codebase
- Designs from the perspective of **the next engineer** — deep modules, stable interfaces, an explicit axis-of-change seam so the next requirement is add-only
- Maps every PRD scenario to the component that fulfills it (traceability for `/contract` and `/implement`)
- Never edits source code; outputs `.sdd/{date}-{feature}/ARCH.md`

---

### `implement` — Implementation Entry Point (pick your discipline)
The stage where the feature actually gets built. Reads exactly two documents — `PRD.md` (acceptance criteria) and `ARCH.md` (the technical design) — and lets you choose **how** to get there:

- **TDD mode** — red-green-refactor, one case at a time: a test plan from the PRD scenarios, then failing test → minimum code → refactor → commit, per case. Progress is tracked so a session can resume mid-cycle
- **Code-first mode** — build the slice whole, then cover it (Ousterhout's "write the unit, then test it")

Why the choice exists: TDD's small steps are a **human** discipline — they shrink the problem until it fits in *our* working memory. Uncle Bob, TDD's loudest advocate, has [said so himself](https://www.youtube.com/watch?v=zcLPGC-tvgk): that constraint is about human short-term memory, and imposing it on a model that holds the entire feature at once is not obviously wise — provided you still land at 100% coverage.

What code-first mode refuses to give up is the three guarantees TDD hands you for free:

| TDD gives free | Code-first earns it back |
|---|---|
| Test derived from the requirement (no code exists to copy from) | **Oracle phase** — expected outcomes pinned from the PRD *before* any implementation, then frozen |
| RED proves the test can fail | **Falsify phase** — break the behavior, watch that test go red, restore (or run mutation testing) |
| Every line exists because a test demanded it | **Coverage gate** — 100% of new/changed lines and branches, or the code gets deleted |

Without those, "test-after" degrades into tests that describe whatever the code already does — green, worthless, and worse than nothing because they license the next change. Per-feature choice, with a recommendation (algorithmic / money / legacy → TDD; settled design, broad mechanical slice → code-first), and a bail-out back to red-green for any case whose expected outcome you can't state up front.

The skill is **language-agnostic**. It owns what a test must prove and what must stay true during a refactor; the language, test framework, refactoring rules, and tooling come from your project (`CLAUDE.md`, `.claude/rules/`, linters, existing code). Cases are tracked in a plain `.sdd/{date}-{feature}/TEST-PLAN.md`, so no database is needed.

---

### `commit` — Commit Convention
The commit rules, extracted once and shared by both `implement` modes so the log looks the same no matter which discipline built the feature. Also runnable standalone as `/commit` on a dirty tree.

- **Conventional Commits** — `type(scope): summary`, imperative, scope in UL-Map vocabulary
- **One commit per unit of work** — a completed TDD cycle (test + implementation together), or one app integration (composition root / DI / route / config) on its own
- **No SDD identifiers** — no test-case id, AC/scenario number, document filename, or feature-folder date; the log is read by people who never open `.sdd/`
- **English, always** — regardless of the language of the conversation, the spec, or the existing history, so `git log --grep` and changelog tooling keep working

Standalone `/commit` reads the diff, groups it into units of work (proposing a split when there is more than one), verifies green, stages by path, and commits — no push, no PR, unless asked.

---

### `contract` — Contract Traceability Matrix
Verifies that an implementation conforms to the contract — the feature's **PRD** (or **BRIEF**) — using the **Acceptance Criteria as the oracle**, not the test suite's pass/fail. For every clause it first derives the expected outcome from the spec alone, then judges **independently** whether the test asserts that outcome and whether the production code produces it. A clause conforms only when both hold.

- Reads the contract from `.sdd/{feature}/` — `PRD.md` preferred, else `BRIEF.md`
- **Oracle first:** derives each clause's expected result from the Gherkin before opening any code, so the answer can't be rationalized backward from the implementation
- Audits the test (asserts-oracle / mis-asserted / shallow) and the code (produces-oracle / diverges / unclear) separately against that oracle
- Flags **violations** (code produces the wrong outcome), **mis-asserted** clauses (green test asserts the wrong/weaker thing), **gaps**, **partial**, and **orphans** (code answering to no clause — including out-of-scope violations)
- Uses `ARCH.md`'s scenario→component map (when present) to locate code faster
- Never edits source code; outputs `.sdd/{feature}/CONTRACT.md`
- **The final gate of a feature:** it runs after `improve-codebase`, so it audits the refactored code, not an intermediate version
- **Optional Jev audit:** with a Jev key, Jev makes the same two audits per clause after Claude records its own, and a fixed rule table sets each clause's Status and Route (`accept` / `recheck` / `escalate` to you) — see [Jev](#jev--optional-independent-checks)

> A **static conformance audit** — it judges test assertions and code paths against the spec, not by running the full suite. For dynamic proof of an `unclear` clause, drive it via `/implement`.

---

### `visionize` — Plan Visualization
Turns a feature's `BRIEF.md` and/or `PRD.md` into a single self-contained HTML page so the team can *see* the plan instead of reading it — goal, scope, personas, user stories, business flow, and risks rendered as diagrams and cards.

- Reads the spec from `.sdd/{date}-{feature}/` — `PRD.md` and/or `BRIEF.md`
- Renders a Mermaid flow diagram, scope split, priority-grouped story cards with their **Gherkin scenarios** (Given/When/Then, tagged happy/boundary/exception), and a risk list
- Never edits source code; produces a single double-click-to-open file
- Outputs `.sdd/{date}-{feature}/VISION.html`

> A projection, not authoring — it visualizes only what the spec already states and marks anything missing as `TBD`.

---

### `improve-codebase` — Deep Module Refactoring
Improves design quality by finding scattered logic and consolidating it into deep modules — stable interfaces that absorb complexity so callers stay simple.

1. Explore: map interfaces and flag shallow spots
2. Identify consolidation candidates
3. Wrap into deep modules with clean, verb-phrase interfaces
4. Add interface tests validating inputs and outputs

> **In a feature,** it runs after `implement` and before `/contract`, so the final audit covers the refactored code. **Standalone use:** run anytime to keep code quality high, independent of any active feature.

---

## Recommended Workflow

### Starting a new project

```
1. /ubiquitous-language-mapping   ← initialize the Ubiquitous Language Map
2. /prd project       ← document vision, tech stack, and conventions
```

### Building a new feature

Assumes `UL-MAP.md` already exists (run `/ubiquitous-language-mapping` first otherwise).

```
3. /clarify               ← reach consensus on what to build      → BRIEF.md
4. /prd                   ← conduct requirements interview        → PRD.md
   /visionize             ← visualize the plan as HTML            → VISION.html  (optional)
5. /architecture          ← design the technical approach         → ARCH.md
6. /implement code-first  ← build the slice, then cover it        → green suite, 100% of changed code
7. /improve-codebase      ← consolidate into deep modules         → refactored code, still green
8. /contract              ← final gate: audit code against PRD    → CONTRACT.md
```

> Code-first is the default for step 6. `/implement tdd` switches to red-green-refactor for a feature that needs it (algorithmic, money, legacy), and `/implement` with no argument asks and recommends one. With a Jev key, `/clarify` also recommends which of these stages a change actually needs — a small change can skip `architecture` and `improve-codebase`.

### Ongoing maintenance (anytime, not feature-bound)

```
/prd project          ← refresh PROJECT.md when architecture evolves
/improve-codebase     ← consolidate fragile or scattered code
/commit               ← group, verify and commit whatever is in the tree
/ubiquitous-language-mapping update  ← extend the domain glossary as language shifts
```

---

## Jev — optional independent checks

[Jev](https://docs.typesafe.ai/api) is TypeSafe's decision model: it doesn't write text, it picks from a fixed set of answers and returns a probability for each. In this workflow **Claude writes, Jev decides, and plain code acts**: Claude produces every document and line of code, Jev independently judges it, and fixed rules in the scripts turn Jev's answer into what happens next. Jev is a different model, so a check no longer rests on Claude grading its own work.

| Stage | What Jev checks | How it runs | What happens |
|---|---|---|---|
| `clarify` (Step 1) | How large the change is → which stages to run | Script `skills/clarify/scripts/jev_size.py` | A recommendation; you decide |
| `clarify` (on save) | Each rule's examples cover happy path, a boundary and an exception; business language only | Hook on `BRIEF.md` | Flagged items go back to Claude to fix |
| `prd` (on save) | Each scenario uses business language, states a concrete `Then`, and uses UL-MAP's canonical terms | Hook on `PRD.md` | Flagged items go back to Claude to fix |
| `architecture` (on save) | Every PRD scenario is mapped in the Traceability table | Hook on `ARCH.md` | Flagged scenarios go back to Claude to fix |
| `implement` code-first (Phase 1) | Each pinned expected outcome matches its scenario's `Then` | Script `skills/implement/scripts/jev_oracle_check.py` | Rows marked `review` are re-derived or raised with you |
| `improve-codebase` | — | — | Not needed: `/contract` comes right after |
| `contract` (Phase 3) | Per clause: does the test assert the oracle, does the code produce it | Script `skills/contract/scripts/jev_audit.py` | Status + Route; disagreements and violations escalate to you |

**Hooks vs scripts.** The document checks are a `PostToolUse` hook (`hooks/hooks.json` → `scripts/jev_check_doc.py`) so they can't be skipped, and they cost Claude no tokens unless they flag something. Flagged items go back to Claude after the file is saved; if Claude judges Jev wrong on an item, it keeps the text and tells you why, and you decide. Checks that need Claude's judgment as input (sizing, oracles, audits) are script steps in the skill. All Jev calls go through one client, `scripts/jev_client.py`.

**Optional everywhere.** With no key, every check is skipped and the workflow runs exactly as without Jev. If Jev is unreachable mid-run, that check is skipped too; Jev never blocks the workflow. `JEV_DOC_CHECKS=off` turns off just the document hooks.

**Setting the key.** The scripts check these in order:

```bash
# 1. Environment variable (CI, Linux, other users)
export JEV_API_KEY=...

# 2. macOS Keychain (recommended on a Mac: the key never sits in a plain-text file,
#    and only the script process ever holds it). Prompts for the key.
security add-generic-password -s jev -a "$USER" -w
```

Never put the key in this repo, a `SKILL.md`, `.sdd/`, or a project's committed `.claude/settings.json`.

**Cost.** Jev is priced at about $0.042 per million input tokens with free output — roughly $0.003 for a whole feature. The larger cost is Claude's side, kept small by design: scripts take `file:line` references instead of copied code, print one compact JSON line, and `/contract` checks Jev's availability once per run.

**Tuning.** `JEV_MODEL` (default `jev-latest`), `JEV_API_URL`, `JEV_DOC_BLOCK_THRESHOLD` (default `0.75`), and each script's `--*-threshold` flags. Calibrate the thresholds on a feature you have already shipped before relying on them. Python 3.9+, standard library only.

---

## Folder Structure

```
.sdd/
├── UL-MAP.md                          # Ubiquitous Language Map (ubiquitous-language-mapping)
├── PROJECT.md                         # Project overview (prd project)
└── {yyyy-MM-dd}-{feature}/
    ├── BRIEF.md                       # Requirements brief, business language + examples (clarify)
    ├── PRD.md                         # Product requirements, business spec + Gherkin AC (prd)
    ├── ARCH.md                        # Technical design (architecture)
    ├── VISION.html                    # Visual plan (visionize)
    └── CONTRACT.md                    # Traceability matrix, the final gate (contract)
```

---

## Skills Index

| Skill | Trigger | Output |
|---|---|---|
| `ubiquitous-language-mapping` | `/ul-init`, `/ul-update` | `.sdd/UL-MAP.md` |
| `clarify` | `/clarify` | `.sdd/{date}-{feature}/BRIEF.md` |
| `prd` | `/prd`, `/prd project` | `.sdd/{date}-{feature}/PRD.md` or `.sdd/PROJECT.md` |
| `visionize` | `/visionize` | `.sdd/{date}-{feature}/VISION.html` |
| `architecture` | `/architecture`, `/arch` | `.sdd/{date}-{feature}/ARCH.md` |
| `implement` | `/implement`, `/implement code-first`, `/implement tdd` | implementation + tests (mode of your choice) |
| `commit` | `/commit` | commits, English Conventional Commits, one per unit of work |
| `contract` | `/contract` | `.sdd/{feature}/CONTRACT.md` |
| `improve-codebase` | `/improve-codebase` | refactored modules + interface tests |
