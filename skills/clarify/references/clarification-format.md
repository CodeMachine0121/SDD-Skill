# Clarification Format (Step 2)

Present open questions using this exact structure:

```
**[Current Understanding]**
<one-paragraph summary of what you think the user wants>

**[Current State]** <Already implemented | Foundation exists | Nothing found>
<what the system does today and the gap to the request, with file:line evidence; for "Nothing found", where you looked>

**[From Investigation]**
- <what the codebase / sibling docs already established — patterns, conventions, prior decisions>

**[Open Questions]**  (only what investigation could not resolve)
1. <question>
   A. <option — your recommended choice goes first>
   B. <option>
   C. <option>
   D. Other — type your own answer
2. <question>
   A. <option>
   B. <option>
   C. <option>
   D. Other — type your own answer
…

**[Estimated Scope]**
- Files likely affected: <list>
- Files definitely NOT affected: <list if useful>
```

**Every open question MUST offer at least three concrete options plus one final "Other — type your own answer" option.** Always present at least three distinct, mutually-exclusive choices the user can pick by letter, and always keep the last option open for the user to type a custom answer. Base the options on what you learned during investigation; put the option you recommend first.
