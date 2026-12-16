# 05: A numbered step on a line of another path

**Status:** needs-triage (2026-12-16)

The Cloud WAN baseline renders flow 1's step 5, "eu edge → Dev EC2", on the us-east-1 development attachment. It passes `Layout OK`, the rules and the step 7 checklist. The checklist asks for steps in reading order, not for a step to sit on a line of the path its legend names.

Candidate fix:
- a checklist item: each step badge sits on a line between the two ends its legend entry names
- or a rule check, when the spec ties a badge to an edge
