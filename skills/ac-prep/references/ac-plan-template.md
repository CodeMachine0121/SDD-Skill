# AC-PLAN.md Template

Write `.sdd/{yyyy-MM-dd}-{feature-slug}/AC-PLAN.md`:

```markdown
# Acceptance Plan — <Feature Name>

- **Tests:** <folder>
- **Run:** `<command that runs only these tests>`
- **Prepared at:** <commit hash>
- **Last verify:** <PASS | FAIL | not run> at <commit hash>
- **In default test run:** <no | yes, since commit hash>

| Scenario (from PRD) | Level | Expected outcome | Data (from Given) | Test | First run | Verify |
|---|---|---|---|---|---|---|
| <title> | e2e | <what a user or client sees> | <only what matters> | `<file>` › <test name> | red | green |
| <title> | e2e | <...> | <...> | `<file>` › <test name> | already green — existing behavior | green |
| <title> | unit — <reason> | <...> | — | — | — | — |

## Shared seed
- <reference data every scenario needs>

## Stand-ins
- <outside service> → <local stand-in>

## Temporary connection change
- <none, or: file, what was changed, how to undo it; removed once undone>

## Changes since prepared
- <test> — <what was wrong, what changed, approved by the developer on yyyy-MM-dd>
```

- **Expected outcome** is frozen once the user confirms the plan. Only a PRD change, or
  a correction the developer approved because the test did not match the PRD, may change it.
- Every PRD scenario has a row, including those left to unit tests.
