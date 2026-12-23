<!-- Title (one line, Conventional Commit style, English):
feat(checkout): let members redeem one coupon per order
-->

## Risk: {High | Medium | Low}

- {Rule that fired} — {files}
- {Rule that fired} — {files}
- Owners required: {owners from the code-owners file | none found}
- {Warning: sensitive path without an owner rule, if any}
- {Override: user proceeded despite <reason>, if any}

## Summary

{2–4 sentences in business language: what users can now do, and the rules that apply.}

## Changes

| Area | What changed | Lines |
|---|---|---|
| {module} | {one line} | +{a} / −{d} |

## Testing

- `{test command from PROJECT.md}` on `{short sha}`: {passed}/{total} passed
- End-to-end acceptance tests: {P}/{E} green at `{short sha}` {or: none for this feature}
- Spec conformance: {X}/{N} acceptance scenarios conform
- Independent review: {k} round(s), reviewer {model/provider}; {i} Important found, {f} fixed, {d} dismissed by a human
- {Manual checks, if any}

## How to revert

{e.g. Turn off `coupon_redemption`; no schema change, so reverting the merge commit is also safe.}

## Where to look first

1. `{file:start-end}` (~{n} lines) — {what to check}
2. `{file:start-end}` (~{n} lines) — {what to check}
3. `{file:start-end}` (~{n} lines) — {what to check}

## Known issues (not introduced here)

- {Pre-existing finding, file:line}
- {Open Nit, file:line}
