# Review Report — {feature}

Rules: .sdd/REVIEW.md (last updated {yyyy-MM-dd})
Design: {ARCH.md | none}
Base branch: {main}

Rounds are appended in order. Never edit a past round; record fixes and dismissals in
later rounds and in the Dismissals table.

---

## Round {N} — {PASS | BLOCKED | ESCALATED}

- Date: {yyyy-MM-dd}
- Reviewer: {model / provider, as known} — fresh context: {yes}
- Reviewed: `{base sha}..{head sha}` · working tree {clean | dirty}
- Files reviewed: {n} (ignored: {m})
- Scanners: {name ran (n) · name missing · …} · KEV data: {yyyy-MM-dd | unavailable}
- Ceiling: {e.g. no dependency scanner installed; 12 outside-diff candidates not reviewed}
- Actively exploited (KEV), anywhere in the repo: {CVE ids with package and location, or none}

### Findings

| ID | Grade | Tags | Location | Failing scenario | Status |
|----|-------|------|----------|------------------|--------|
| R{N}-1 | Important | security | src/checkout/coupon_controller:42 | Member A applies member B's coupon code → coupon is accepted | open |
| R{N}-2 | Nit | | src/checkout/coupon_redemption:88 | Rejection reason is a free string; a typo in one caller silently breaks matching | open |
| R{N}-3 | Pre-existing | | src/orders/legacy_order:130 | Unused variable; no behavioral effect | recorded |

Status values: `open` · `fixed in round {k}` · `dismissed (see Dismissals)` · `recorded` (Pre-existing).

### Earlier findings re-checked this round

| ID | Was | Now | Evidence |
|----|-----|-----|----------|
| R{N-1}-1 | open | fixed | ownership check at src/checkout/coupon_redemption:31, rejects foreign coupon |

### Spec gaps

Business rules a finding revealed that the PRD does not state. Add them to `PRD.md` as
scenarios.

- {e.g. A member may only redeem coupons issued to them.}

---

## Dismissals

Human-only. A dismissed `Important` finding no longer blocks.

| ID | Dismissed by | Date | Reason |
|----|--------------|------|--------|
| | | | |

---

## Summary

- Current verdict: {PASS | BLOCKED | ESCALATED} (round {N} of max 3)
- Open Important: {list of IDs or none}
- Security findings, all rounds: {count found} found · {count fixed} fixed · {count dismissed} dismissed
- Pre-existing recorded: {count}
