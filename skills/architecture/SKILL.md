---
name: architecture
description: >
  Phase between PRD and implement. Reads a feature's PRD.md, compares the lowest-cost
  approach with the best-practice one and their trade-offs, then designs the chosen
  approach — the change scope and the new classes/modules with their
  responsibilities — from the perspective of the next engineer who has to extend
  it, so future requirements land with minimal load. Outputs ARCH.md.
  Never edits source code.
  Triggered by: "architecture", "arch", "design architecture", "/architecture", "/arch".
---

## Core Rule

**Never edit source files.** This is a design stage, not an implementation stage. The only output is a design document written to `.sdd/`. The only accepted confirmation phrases are **"Confirm"** or **"Go"**.

**This is where "how" lives.** `clarify` and `prd` are deliberately business-only (*what*). This skill is the opposite: it is the technical design, so it **may and should** name concrete modules, services, classes, methods, and patterns. Its job is to translate the PRD's business acceptance criteria into a build plan.

**Design for the next engineer.** Assume someone else picks this up next sprint and has to add the *next* requirement. Optimize the design so that addition costs as little as possible: prefer **deep modules** (simple interface, complex internals hidden), isolate the axis of change behind a stable abstraction, and avoid decisions that callers would later have to unwind. This guides the design *within* the approach the user chooses in Step 2; it never decides that choice silently. See [../improve-codebase/references/deep-module.md](../improve-codebase/references/deep-module.md).

---

## Design Loop

### Step 1 — Pre-flight (read the contract & the ground)

Do **not** open any editor tool — this step is read-only.

1. **Locate the PRD.** Read `.sdd/{yyyy-MM-dd}-{feature-slug}/PRD.md`.
   **If not found** → stop and tell the user: *"No PRD found. Run `/prd` first — architecture designs against the PRD's acceptance criteria."*
2. **Read the PRD's acceptance criteria** (the Gherkin scenarios) as the design contract. Every scenario must be answerable by some component in your design; note them as the traceability targets.
3. **Read project context** if present: `.sdd/PROJECT.md` (tech stack, architecture principles, conventions) and `.sdd/UL-MAP.md` (domain vocabulary — search it for this feature's terms and reuse those names for classes and modules).
4. **Scan the codebase.** Map the existing structure the feature will touch: current layers/modules, entities, services, and the patterns already in use. The design must fit the grain of what exists, not invent a parallel style. If a `BRIEF.md` exists, start from its **Current State** and locate the code behind it.
5. **Search past `ARCH.md` files; do not read them all.** Search the other feature folders for the components this feature touches and read only the matching sections of the few most relevant ones (about 3), newest first. Reuse decisions that still hold instead of re-deciding. When two disagree, the newer one holds; when a document and the code disagree, the code shows today's structure.

---

### Step 2 — Choose the Approach

Before designing in detail, compare the two ends of the range:

- **Lowest cost** — the smallest change that satisfies the PRD, built on what already exists.
- **Best practice** — the clean structure you would choose if cost were not the constraint.

Rules for the comparison:

1. **Both satisfy every PRD scenario.** The cheap option may save on structure, never on behavior, security, or tests.
2. **Cost is evidence, not a guess.** Name the places touched and what is reused; do not estimate days or hours.
3. **Trade-offs are concrete.** For lowest cost: the debt it leaves and the signal that the debt has come due. For best practice: the extra change it needs and the risk to existing behavior.
4. **Recommend one, with the reason.** The user decides.
5. **Do not invent a choice.** If both ends lead to the same design, say so in one line and continue to Step 3.

**When a small behavior change would save a lot**, list it separately as a **requirement alternative**: what changes for the user, what it saves, and a question in business language that can be sent to the product owner as is. It is not selectable until the product owner agrees. Once they do, stop and have the PRD updated first (`/prd`), then restart from Step 1. Purely technical choices never need the product owner.

Present using [references/options-format.md](references/options-format.md) and wait for the user's choice before continuing.

---

### Step 3 — Analyze & Design

Design the chosen approach. Work out, in this order:

1. **Change scope.** Which existing components are touched, which are added, and — just as important — which are explicitly *not* touched. Keep the blast radius small and justified.
2. **New components.** For each new class/module, state its single responsibility (its *purpose*), its collaborators, and the PRD scenario(s) it exists to satisfy. Every new class must earn its place; if two proposed classes share one reason to change, merge them.
3. **Depth check.** For every new or modified boundary, run the diagnostic questions in [../improve-codebase/references/deep-module.md](../improve-codebase/references/deep-module.md). Reject shallow interfaces (caller sequences steps, names with "And/Then", growing parameter lists).
4. **The axis of change.** Ask: *what is the most likely next requirement, and where would it hit?* Put a seam there — a strategy point, a stable interface, a config surface — so that requirement becomes an addition, not a rewrite. This is the heart of "minimal load for the next engineer" and gets its own section in the output. If the user chose lowest cost, do not build the seam now: record where it would go and the signal that it is time to add it.
5. **External interface.** State what a user or client sees from outside for every scenario: entry point, input, and the exact visible outcome, including rejections. `/ac-prep` writes black-box tests from this before any code exists, so a route, label or response left out here becomes a guess there.
6. **Traceability.** Map each PRD acceptance-criteria scenario to the component(s) that fulfill it, so `/implement` and `/contract` can verify coverage.

---

### Step 4 — Present for Confirmation

Present a concise draft using the format in [references/arch-summary-format.md](references/arch-summary-format.md): the design goal, the change-scope summary, the new-components table, the external interface, and the key extensibility decisions.

If the user's feedback changes the approach → return to **Step 2**; if it changes only the design → revise and re-present. Wait for **"Confirm"** or **"Go"**.

---

### Step 5 — Output

Only after receiving **"Confirm"** or **"Go"**:

1. Write `.sdd/{yyyy-MM-dd}-{feature-slug}/ARCH.md` using [references/arch-template.md](references/arch-template.md). Use the same feature folder as the PRD.
2. Fill every section; use domain vocabulary from UL-MAP.md for names. Mark anything undecided `TBD` rather than leaving it blank.
   - When a Jev key is set, a hook has Jev check on every save that each PRD scenario is mapped in the **Traceability** section. If it flags scenarios, map them and save again; if you judge Jev wrong on an item, keep the text and tell the user which item and why — the user decides.
3. Report: "Architecture written to `.sdd/{yyyy-MM-dd}-{feature-slug}/ARCH.md`. Run `/ac-prep` to wrap it in acceptance tests, then `/implement` (code-first by default)."

---

## Hard Constraints

| Constraint | Rule |
|---|---|
| No source edits | `Edit`, `Write`, `Bash` on source files are permanently blocked — the only file written is `ARCH.md` |
| PRD required | Refuse to design without a `PRD.md`; the acceptance criteria are the contract |
| Compare before designing | Lowest cost and best practice are compared and the user chooses, unless both lead to the same design |
| Behavior is not negotiable here | No option drops or alters a PRD scenario; a behavior change goes back through the PRD |
| Cover every scenario | Every PRD acceptance-criteria scenario maps to at least one component in the design |
| Justify the scope | Every touched or added component states why it exists; list what is deliberately *not* changed |
| Deep modules | New boundaries pass the deep-module diagnostics; reject shallow interfaces |
| Design for extension | The design names the likely axis of change and the seam that absorbs it — built now, or deferred with a trigger under lowest cost |
| Confirm before writing | `ARCH.md` is written only after "Confirm" or "Go" |
