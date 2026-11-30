# Refactor Step

This workflow owns **when** to refactor and **what must stay true** while you do. It
does not own **how** to refactor: refactoring rules are language- and team-specific and
belong to the project. Never bring in rules of your own for a particular language.

## Where the rules come from

Use the project's own conventions, in this order:

1. Project instructions — `CLAUDE.md` (root and nested), `.claude/rules/`, `AGENTS.md`,
   or whatever rules file the project uses.
2. Linters, formatters and analyzers configured in the repo.
3. The style of the surrounding code.

None of these says anything about a point? Leave the code as it is rather than
inventing a rule.

## What must stay true

- **Behavior does not change.** Refactoring moves structure, never outcomes.
- **Run all module tests after each move.** Stop and undo the move if any go red.
- **Structure follows `ARCH.md`.** A refactor that changes the component boundaries or
  responsibilities in `ARCH.md` is a design change: raise it with the user.
- **Names follow `UL-MAP.md`.** A rename that drifts from the map's vocabulary is a
  regression, not a cleanup.
- **Stay inside the change scope.** Refactor what this feature touched; unrelated
  clean-up belongs to `/improve-codebase` or its own change.
