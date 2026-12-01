# Review Rules

Project policy for `/review` and `/pr-prep`. Every reviewer reads this file, whichever
model or AI provider runs the review. Keep it short and concrete; add a rule when a
human finds a class of bug the review missed, or when the review keeps raising the same
false alarm.

**Last updated:** [yyyy-MM-dd]

---

## Fail conditions

A hit on any of these is always `Important`, even if the code otherwise works.

- [e.g. Reading or writing a resource owned by a member, tenant or role without an ownership check]
- [e.g. Money or quantities computed with floating point]
- [e.g. Secrets, tokens or personal data written to logs, errors or responses]
- [e.g. A write that changes a balance without a lock or transaction that prevents double application]

## Do not report

Never raised, at any grade. Usually what linters and formatters already enforce.

- [e.g. Formatting, import order, naming taste]
- [e.g. Missing comments or docstrings]

## Ignore paths

Excluded from the reviewed diff and from the size count in `/pr-prep`.

- [e.g. **/generated/**]
- [e.g. **/*.snap]
- [e.g. lockfiles]

## Evidence

- Every finding cites `file:line` and one concrete failing scenario (given this input or state → this wrong result).
- [Project-specific evidence rules, if any]

## Sensitive paths

Any change under these paths makes the pull request `High` risk in `/pr-prep` and should
be covered by CODEOWNERS (or the platform's equivalent).

- [e.g. src/auth/**]
- [e.g. src/billing/**]
- [e.g. .github/workflows/**]

## Security scanners

Scanners are configured in `.sdd/security-scanners.json` (see the review skill's
`references/security-scanners.example.json`). Without it, `/review` uses the common
scanners it finds installed. Note here anything reviewers should know, for example:

- [e.g. Dependency scanning is required: install the scanner listed in security-scanners.json before running /review]
- [e.g. Rule set p/owasp-top-ten is pinned; update it quarterly]

## Risk thresholds

Used by `/pr-prep`. Counted on changed lines outside Ignore paths.

| Level | Rule |
|---|---|
| High | Touches a Sensitive path, **or** more than [800] changed lines |
| Medium | Changes a data schema, a public interface, a dependency manifest or configuration, **or** more than [300] changed lines |
| Low | Everything else |

---

## Lessons

One line per rule added after an escaped bug or a recurring false alarm, so the reason
survives.

| Date | Rule added or changed | Why |
|---|---|---|
| [yyyy-MM-dd] | [rule] | [incident, PR or false alarm that prompted it] |
