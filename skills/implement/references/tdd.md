# TDD Playbook

Red-green-refactor, one case at a time. Use it for a feature (or a single case bailed
out of code-first) where the expected outcome has to be worked out step by step. The
pre-flight in [SKILL.md](../SKILL.md) has already loaded `PRD.md`, `ARCH.md`,
`UL-MAP.md` and the [`commit`](../../commit/SKILL.md) skill.

Cases are tracked in the feature's `TEST-PLAN.md` ([format](test-plan.md)). Check for an
existing one first → if found, ask to resume (skip to the Cycle) or reset.

---

## Phase 1 — Test Plan

1. Parse the PRD Section 3 acceptance-criteria scenarios (Gherkin) into atomic test
   cases — one behavior per scenario, preserving the happy / boundary / exception
   coverage. Skip empty/TBD rows. Also propose derived cases from Sections 4 & 6 edge
   cases/business rules. Map each case to the component in `ARCH.md` that owns it, so
   each test lands at the right boundary.
2. Write the cases to `TEST-PLAN.md` per [test-plan.md](test-plan.md), all `pending`.
   The case ID is for internal tracking only and **never** appears in a commit message.
3. Present the plan to the user for confirmation (add/remove/reword). Apply edits to
   `TEST-PLAN.md`, then start the Cycle.

---

## Cycle — RED 🔴 → GREEN 🟢 → REFACTOR 🔵 → COMMIT ✅

For each `pending` test case:

**RED** — Write one failing test per [test-design.md](test-design.md).
- Run **this test only**. It must fail because the behavior doesn't exist yet (not
  because of setup errors).

**GREEN** — Write the minimum code to pass.
- Run **this test only**. It must pass before proceeding.

**REFACTOR** — Apply moves from [refactor.md](refactor.md) without changing behavior.
- Run **all module tests** after each change. All must stay green.
- Mark the case `done` in `TEST-PLAN.md`.

**COMMIT** — Commit this cycle before starting the next test case, per the
[`commit`](../../commit/SKILL.md) skill.
- **One commit per completed TDD cycle** — the test and its implementation together.
  An **app integration** (wiring a component into the composition root / DI / an
  endpoint / config) gets its own commit, separate from behavior cycles.
- Stage only the files for this cycle, not unrelated changes.
- English Conventional Commits, describing the behavior — never a test-case id or
  document number.
- Every commit must be green and self-contained.

Repeat until no `pending` rows remain. Mark unresolvable cases `blocked` with a reason.
