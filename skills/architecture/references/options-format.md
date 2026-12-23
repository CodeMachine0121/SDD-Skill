# Approach Options Format (Step 2)

Present the comparison using this structure:

```
**[Approach Options]** — awaiting your choice

Existing foundation: <what can be reused, with file:line, or "none">

| | A. Lowest cost | B. Best practice |
|---|---|---|
| Approach | <how it builds on what exists> | <the clean structure> |
| Touches | <places modified / added> | <places modified / added> |
| Gains | <what this buys> | <what this buys> |
| Costs | <debt left behind, and the signal it has come due> | <extra change, and risk to existing behavior> |

Recommendation: <A or B> — <reason>

Reply "A" or "B", or describe another approach.
```

Add this block only when a small behavior change would save a lot:

```
**[Requirement Alternative]** — needs the product owner's agreement

- Behavior change: <what the user would see differently>
- Saves: <which work is no longer needed>
- Question for the product owner: "<business language, ready to send>"
```

Reminders:

- Both options satisfy **every** PRD scenario.
- Describe cost by the places touched and reused, never by estimated time.
- If both options are the same design, skip the table: *"Lowest cost and best practice coincide here: <approach and why>."*
