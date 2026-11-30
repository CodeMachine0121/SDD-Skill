# Test Design

This workflow owns what a test must **prove**: that the code meets an acceptance
criterion. It does not own how tests are **written** in a given language. The test
framework, naming, file layout, fixtures, helpers and mocking library belong to the
project. Never bring in a framework or style of your own.

## Where the conventions come from

Use the project's own conventions, in this order:

1. Project instructions — `CLAUDE.md` (root and nested), `.claude/rules/`, `AGENTS.md`,
   or whatever rules file the project uses.
2. The existing tests in the repo: their framework, naming, structure and helpers.

No tests and no rules yet? Ask the user which framework to use before writing the first
test.

## What every test must do

These rules come from the workflow's contract, not from any language:

- **Trace to a case.** Every test covers one case from the test plan, and through it one
  acceptance-criteria scenario in `PRD.md`.
- **Expected values come from the spec.** The asserted value is the case's expected
  outcome, derived from the PRD, never copied from running the implementation.
- **One observable outcome per test.** Several assertions are fine only when they check
  the same outcome.
- **Test through the public API.** Assert on return values, raised errors, and calls
  that reach a boundary. Never assert on private or internal state, and never reach
  internals through reflection or test-only hooks.
- **Fake only boundaries.** Replace what the code does not own (storage, network,
  message bus, clock, randomness, file system). Keep the domain logic under test real.
