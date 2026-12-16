# 10: Limits left in the request flow check

**Status:** needs-triage (2026-12-16)

The second Codex review of the v1.2 engine change (round 2, the last) found five P2s; all five were fixed in `c72004b` with a test each that fails before the fix. What the check still does not handle:

- **A path that crosses one line twice.** `_flow` takes, for a number on several lines, the latest place it chose for them (`pos = max(later)`). When a path goes over the same line again later (not straight back, which is one hop), that latest place can sit after the next number's line and report a false `comes before`. No spec in the corpus or the check runs does this.
- **Containment only at the ends.** A node and the box that holds it count as joined only as a path's first or last pair. A middle hop through a box needs its line, so a flow that really passes a box with no line drawn to it (the box stands for its members) has to name a member.
- **What the engine cannot see.** Whether a line is the attachment its `what` names, and whether the ends of each flow on the `request:` line match the user's request, stay with SKILL.md step 7.
