# Contract Traceability Matrix — {feature}

Contract: {PRD.md | BRIEF.md}
Design map: {ARCH.md | none}
Implementation: {path}
Oracle: Acceptance Criteria ({N} clauses)

## Clauses

The `Spec-expected` column holds the business-observable oracle from Phase 2; the
concrete artifact it bridges to (via UL-MAP/ARCH) is what the audit columns check.

`Test audit` / `Code audit` are Claude's shadow verdict. `Jev test` / `Jev code` are
Jev's pick with its confidence (`not run` when skipped). `Status` and `Route` come
from `jev_audit.py` when Jev ran, else from the shadow verdict.

| ID | Clause | Spec-expected (oracle) | Impl | Test | Test audit | Code audit | Jev test | Jev code | Status | Route |
|----|--------|------------------------|------|------|------------|------------|----------|----------|--------|-------|
| AC-1 | <verbatim> | Checkout is rejected, showing "Invalid amount" | svc.ts:42 | order.test.ts:t_neg | asserts-oracle | produces-oracle | asserts-oracle 0.94 | produces-oracle 0.96 | ✅ conforms | accept |
| AC-2 | <verbatim> | ... | — | — | no-test | not-implemented | no-test 1.00 | not-implemented 1.00 | ❌ gap | accept |
| AC-3 | <verbatim> | "Invalid amount" is shown | svc.ts:50 | order.test.ts:t_neg2 | asserts-oracle | produces-oracle | shallow 0.63 | produces-oracle 0.91 | 🟠 mis-asserted | escalate (disagree) |
| BR-1 | <verbatim> | Order total = subtotal − discount | order.ts:80 | order.test.ts:t_total | asserts-oracle | diverges | asserts-oracle 0.90 | diverges 0.81 | 🔴 violation | escalate (violation) |

## Orphans (code with no clause)

| Code | Description | Verdict |
|------|-------------|---------|
| util.ts:90 | <what it does> | undocumented / **violation (out-of-scope)** |

## Summary

- Conforms: X/N clauses ✅ (P%)
- Violations: list of 🔴 IDs  (code produces the wrong outcome)
- Mis-asserted: list of 🟠 IDs  (green test asserts the wrong/weaker thing)
- Partial: list of 🟡 IDs  (no test asserts the oracle)
- Gaps: list of ❌ IDs
- Unclear: list of ❔ IDs
- Orphans: count
- Jev: ran on N clauses | not run (<reason>)
- Needs James: list of IDs routed `escalate`, each with its reason
