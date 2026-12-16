# 01: An end to each re-run loop

**Status:** ready-for-human (2026-12-16): committed in bd817f9 on `perf-iterations`; checking it against the baseline before release

## Change

SKILL.md step 6 ends with "When to stop re-running", the one place these rules are defined. Every other place points to it.

- **R-fit that stays.** At most two re-runs that only tune size or width. Then split the diagram or write a slide spec. When neither fits, do not deliver: report what misses the target and ask the user. The 8pt slide exception stays the only way to deliver with a warning.
- **Several diagrams.** Re-run only the spec that changed.
- **After "Layout OK" with no rule violations.** Change only what a step 7 checklist item fails or the user asked for.

Full pytest: 1019 passed, 1 xfailed.

## Check against the Cloud WAN baseline

The same request goes to the same model on a `bd817f9` snapshot. These criteria are fixed before the result:

- **Same quality, and time and `layout.py` calls 20% or more lower.** Keep the change and release it as MINOR.
- **Within 20% either way.** One run each is noise. Run each version once more before deciding.
- **Slower, or more runs.**
  - If the extra work comes from the R-fit rule (an early split or slide rewrite): check that rule's "at once when the summary warns that the text is under the floor" on its own. Re-run with that clause removed.
  - If it comes from batch or polish rules: those cannot apply to a single-diagram request. Look for another cause.
- **A route or step number that reads worse.**
  - "Change only what a checklist item fails" may hold back a needed fix. Check whether the step 7 checklist covers it. A step number on a line of the wrong path is not covered in v1.1.1 either (ticket 05).
  - Add the item, or narrow the bullet, and re-run once.

## Comments

### 2026-12-16: result against the baseline

Two runs each, same request, same model (sonnet):

| run | total | `layout.py` calls | two-run R-fit cap | content |
|---|---|---|---|---|
| v1.1.1 #1 | 555 s | 18 | (no rule) | flow 1 step 5 on the us-east-1 line |
| v1.1.1 #2 | 444 s | 21 (27 by the agent's count) | (no rule) | us-east-1 IGW → Internet dropped, no NFG, labels cut for R-fit |
| bd817f9 #1 | 492 s | 13 | broken | two VPC attachments missing |
| bd817f9 #2 | 398 s | 18 | broken | eu segments dropped; a document request turned into a slide spec; delivered under the 8pt exception at 9.88pt |

- **Averages.** About 500 s and 19.5 calls before, 445 s and 15.5 calls after (-11%, -21%). That is within run-to-run spread.
- **The cap.** Both runs broke it.
- **Decision.** Do not release this sentence on its own. It moves into the guidance redesign, where the decisions move into engine output and a request check, under the priority order "content > story > visual rules".
- **Pattern in all four runs.** Content (priority 1) was cut to satisfy text size (priority 3).
