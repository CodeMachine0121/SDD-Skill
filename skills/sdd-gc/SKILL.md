---
name: sdd-gc
description: >
  On-demand cleanup of a project's .sdd/ folder; not a workflow stage. Finds feature specs
  that a later feature replaced, carries everything still valid into the newer spec, then
  deletes the old folder so only the current spec remains. Specs of features removed from
  the product are deleted outright. Also prunes .sdd/REVIEW.md rules
  that a tool already enforces or whose code is gone. Changes nothing before the developer
  confirms. Never edits source code.
  Triggered by: "sdd-gc", "/sdd-gc", "/sdd-gc specs", "/sdd-gc review", "clean up old specs",
  "prune review rules".
---

## Purpose

Every feature leaves a folder under `.sdd/`. When a later feature changes an earlier rule,
both specs remain and the next reader cannot tell which one holds. This skill keeps one
current spec per behavior: **the newer spec takes over what is still valid, and the older one
is deleted.** The spec of a feature that no longer exists is simply deleted. Git keeps the
history.

Run it when the developer asks, never as part of another stage.

| Command | Scope |
|---|---|
| `/sdd-gc` | specs and review rules; search the review reports for rule hits **before** deleting any folder |
| `/sdd-gc specs [topic or folder]` | specs only, optionally one area |
| `/sdd-gc review` | `.sdd/REVIEW.md` only |

---

## Core rules

- **Carry over before deleting.** A folder is deleted only when every rule in it is either in
  the newer spec or listed as replaced or gone, with evidence. A retired feature has nothing
  to carry over.
- **Nothing before "Confirm" or "Go".** Show the full plan first.
- **Only what git can bring back.** Every file in a folder to delete must be committed and
  unmodified. `.sdd/` ignored by git, or files untracked → stop and say so.
- **Only finished features.** Skip a folder that is still being built: changed on the current
  branch but not merged, changed on another branch or worktree, or never implemented.
  Its spec may still change. Unsure whether a feature was never built or was removed → check
  the git history of its code.
- **`UL-MAP.md` is the domain dictionary, not a spec.** Never delete it or any of its rows.
  Only update entries this cleanup made outdated.
- **Never edit source code.** Source comments that mention a deleted folder are reported.

---

## Specs

### Step 1 — Find candidates

Do not read every document; a long-lived project has megabytes of them.

1. List the feature folders with each `PRD.md` title (or `BRIEF.md`).
2. Search for explicit statements first: a **Changes to Earlier Behavior** section, and words
   such as "replaces", "supersedes", "no longer", in the language the documents use.
3. Then look for silent overlap: folders whose titles or user stories share the same main term
   from `.sdd/UL-MAP.md`. Read only those pairs.
4. Sharing a topic is not replacement. A candidate needs a rule in the newer spec that
   contradicts or restates one in the older spec. Two specs that merely build on each other
   both stay.
5. Look for **retired** features: the entry points and components named in the folder's
   `ARCH.md` (or its scenarios) are gone from the code, and git history shows they existed.
   Code that was only renamed or moved is not retired. A feature that is switched off but
   still in the code is not retired either.

Take at most **5** old folders per run, explicit statements first. Report how many remain.

### Step 2 — Compare rule by rule

Skip this step for retired features: their whole folder is deleted. If part of the behavior is
still in the code, the feature is not retired; list what remains and leave the folder.

For each pair, list every scenario, business rule, edge case, interaction rule, non-functional
requirement, dependency, risk and out-of-scope item of the old `PRD.md` (or every requirement and example of its `BRIEF.md`), and every decision in its `ARCH.md` that still explains existing code:

| Verdict | Evidence needed | What happens |
|---|---|---|
| **replaced** | the rule in the newer spec that takes its place | recorded in the newer spec as previous → now |
| **still valid** | the code still does this (`file:line`), and no later spec changed it | carried into the newer spec |
| **already covered** | the same rule in the newer spec | nothing |
| **gone** | the code no longer does this, and no spec says why | ask the developer |

The code decides what is true today; dates decide only between two documents. When the
verdict is unclear, ask. When several newer specs each replaced a part, carry each remaining
rule into the one closest in topic; if a chain exists (A → B → C), the target is the latest.

If most of an old spec is still valid and unrelated to the newer feature, say so: the
developer may prefer to keep the old folder and only remove the replaced rule from it.

### Step 3 — Present the plan

```
**[SDD GC — Specs]** — awaiting confirmation

1. Delete  .sdd/<old folder>
   Into    .sdd/<new folder>
   Replaced (1):      <old rule> → <new rule>
   Carried over (2):  <rule> — <file:line> · <rule> — <file:line>
   Already covered:   <n>
   Needs your answer: <rule> — <question>
   References to update: <n> documents · in source comments: <n>
   Terms to update:   <term>: <old wording> → <new wording>

Retired, delete outright:
  .sdd/<folder> — removed in <commit>; nothing of it is left in the code
  Terms no longer used: <term, term, or none>

Kept although related: <folder> — <why>
Skipped (unfinished):  <folder> — <why>
Remaining candidates:  <n>

Type "Confirm" or "Go", or name the numbers to apply.
```

### Step 4 — Apply, one old folder at a time

For a **retired** feature, do only 4 and 6–8; in 4, remove the reference instead of
redirecting it. For a replaced spec, do all of them:

1. **Newer `PRD.md`:**
   - **Changes to Earlier Behavior** — one row per replaced rule: previous, now, why.
   - **Section 3** — add each scenario carried over, word for word, under its user story, with
     `Carried over, unchanged` below the story heading. Business rules and edge cases go to
     Section 4, interaction rules to Section 5, non-functional requirements to Section 6,
     dependencies and risks to Section 7, out-of-scope items to Section 1. Never
     reword a rule while moving it.
   No `PRD.md` in the newer folder → do the same in `BRIEF.md`.
2. **Newer `ARCH.md`:** add the decisions that still explain existing code, and map the
   carried scenarios to their components in Traceability.
3. **`AC-PLAN.md`:** move the rows whose tests still exist. Never delete the tests.
4. **References:** search the repository for the old folder's name. In documents, point to the
   newer folder. List source comments for the developer.
5. **Check:** go through the Step 2 table once more against the files as written. Any
   `still valid` rule missing from the newer spec → do not delete.
6. **`UL-MAP.md`:** search it for the terms of the replaced rules or the retired feature, and
   update them with the UPDATE mode of
   [`ubiquitous-language-mapping`](../ubiquitous-language-mapping/SKILL.md): correct a definition,
   code name or label that changed, and point references at the newer folder. A term nothing
   uses any more gets the status `To Be Deleted`; its row stays.
7. Delete the old folder with `git rm -r`.
8. Commit this one replacement per [`commit`](../commit/SKILL.md), as `docs`, so it can be
   reverted alone.

A newer spec that gained scenarios has an outdated `CONTRACT.md`. Say so in the report;
`/contract` refreshes it.

---

## Review rules

Read `.sdd/REVIEW.md` and judge each **Fail condition** and **Do not report** item:

| Finding | Evidence needed | Proposal |
|---|---|---|
| **Enforced by a tool** | the linter or scanner rule, enabled, in a check that blocks the merge | move to *Do not report* |
| **Code is gone** | no path, module or concept it names exists any more | remove |
| **Duplicate** | another item says the same | merge |
| **Outdated wording** | a renamed path or module | correct |
| **Never triggered** | no finding in any `REVIEW-REPORT.md` matches it | information only |

- **Never triggered is not a reason to remove.** A rule everyone follows looks the same as a
  useless one. Show it, with how many reports were searched (deleted folders
  took theirs along), and let the developer decide.
- A tool that covers only part of a rule does not enforce it: keep the uncovered part.
- Security, personal data and money rules are proposed for removal only when their code is gone.
- Also list *Sensitive paths* and *Ignore paths* that no longer match any file.

Present the list and wait for **"Confirm"** or **"Go"**. Then edit `REVIEW.md`, add one line per
change to its **Lessons** table with the reason, update **Last updated**, and commit it
separately from specs.

---

## Done — Report

```
SDD GC complete.
  Specs: <n> folders deleted, <n> rules carried over, <n> replaced, <n> retired · <before> → <after> folders
  UL-MAP: <n> terms updated, <n> marked To Be Deleted
  Review rules: <n> moved to tools, <n> removed, <n> merged, <n> corrected
  Source comments still naming a deleted folder: <file:line or none>
  Refresh with /contract: <features whose spec gained scenarios>
  Remaining candidates: <n>
  Undo one: git revert <commit>
```
