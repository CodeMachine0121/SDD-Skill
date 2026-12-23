# Product Requirements Document (PRD)

**Status:** [Draft / In Review / Finalized]
**Version:** v1.0
**Owner:** [Your Name]
**Stakeholders:** [Engineering, QA, Design, Business]

---

## 1. Background & Goal (Why & Goal)

- **Problem Statement:** What pain point does the user face, or what gap exists in the system?
- **Expected Outcome:** What measurable change (KPI or concrete result) do we expect after delivery?
- **Out of Scope:** What does this release explicitly NOT include? (Prevents scope creep.)

### Changes to Earlier Behavior

Omit when this feature changes nothing agreed earlier.

| Earlier feature | Previously | Now | Why |
| :--- | :--- | :--- | :--- |
| [feature folder, user story] | [the earlier rule] | [the new rule] | [reason] |

---

## 2. User Personas

- **Primary Role(s):** e.g., End User, Admin, Back-office
- **Usage Context:** When, where, and on what device do they use this feature?

---

## 3. User Stories & Acceptance Criteria

Each user story lists its acceptance criteria as **Gherkin scenarios**. Every scenario is the formalized form of a requirement example in the feature's `BRIEF.md` — keep the happy-path / boundary / exception coverage. Write scenarios in **business language only** (no service / class / method names); each step mentions only the data that drives the outcome.

> **Every `Then` states a concrete, observable outcome** — a specific state, message, or value (e.g. `Then checkout is rejected, showing "Invalid amount"`), never a vague one (`Then the order is processed correctly`). Keep it business language: concrete ≠ technical — no error codes, return shapes, or field names (those are decided later in `architecture`).

### US-01 — [priority: P0]
**As a** [role], **I want** [capability], **so that** [value].

```gherkin
Scenario: [happy path — from BRIEF example]
  Given [business precondition — only relevant data]
  When [the user action]
  Then [the expected outcome]

Scenario: [boundary — from BRIEF example]
  Given [business precondition]
  When [the user action]
  Then [the expected outcome]

Scenario: [exception — from BRIEF example]
  Given [business precondition]
  And [another relevant condition]
  When [the user action]
  Then [the expected outcome]
  And [any follow-on outcome]
```

### US-02 — [priority]
**As a** [role], **I want** [capability], **so that** [value].

```gherkin
Scenario: [...]
  Given [...]
  When [...]
  Then [...]
```

---

## 4. Business Flow & Logic

- **Flow Diagram:** [Link to Mermaid / Draw.io / Figma]
- **Core Business Rules:**
  - [Rule 1]: Calculation formula, permission logic, or state transition.
  - [Rule 2]: Data freshness or sync logic.
- **Edge Cases:**
  - What if the user interrupts mid-flow?
  - What if the database returns an error?
  - What if the network is unavailable?

---

## 5. UI/UX Design & Interaction

- **Prototype Link:** [Figma / Adobe XD link]
- **Key Interactions:**
  - Behavior of [Button B] on [Page A] (animation, navigation).
  - Empty state display.
  - Loading state display.

---

## 6. Non-Functional Requirements

- **Performance:** e.g., page load ≤ 2s; supports 1,000 concurrent users.
- **Security:** e.g., PII must be encrypted; API requires token auth.
- **Compatibility:** e.g., iOS 15+, Chrome 100+.
- **Analytics / Tracking:** Which events need to be instrumented?

---

## 7. Dependencies & Risks

- **External Dependencies:** Third-party APIs? Other team modules?
- **Known Risks:** Unconfirmed technical feasibility? Legal / compliance concerns?

---

## 8. Appendix

- [Related spec documents]
- [Legacy system logic notes]
- [Meeting records]
