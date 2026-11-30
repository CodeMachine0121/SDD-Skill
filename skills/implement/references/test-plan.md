# Test Plan File

Both modes track their cases in one plain Markdown file in the feature folder:
`.sdd/{yyyy-MM-dd}-{feature-slug}/TEST-PLAN.md`. It needs no database or tool, a person
can read it, and it lets a later session pick up where this one stopped.

## Format

```markdown
# Test Plan — <Feature Name>

**Mode:** tdd | code-first

| ID | Story | Case | Expected outcome | Status |
|----|-------|------|------------------|--------|
| C1 | US-01 | Order over the threshold gets the discount | returns 315 | done |
| C2 | US-01 | Order exactly at the threshold | returns 300 | pending |
| C3 | US-02 | Unknown coupon code | raises InvalidCoupon | blocked — PRD does not say which error |
```

- **ID** — internal tracking only. It **never** appears in a commit message.
- **Story** — the user story the scenario belongs to in `PRD.md`.
- **Expected outcome** — concrete: the value, the error, the call that must reach the
  boundary. Required in code-first (it is the frozen oracle). Recommended in TDD.
- **Status** — `pending`, `done`, or `blocked — <reason>`.

## Rules

- **Before writing the plan, look for an existing `TEST-PLAN.md`.** Found → ask the user
  whether to resume from the first `pending` row or to start over.
- Update the file as each case changes status, not only at the end.
- In code-first mode the **Expected outcome** column is frozen once BUILD starts. Only
  the PRD changing (agreed with the user) may change it.
