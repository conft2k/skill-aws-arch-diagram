# 07: Two flows over one line keep only one step badge

**Status:** ready-for-agent (2026-12-16)

`layout_spec.py` `steps()` accepts one integer per edge `step:`. When two flows share a line (Cloud WAN: eu edge ↔ Inspection VPC, and the Dev attachment), the second flow loses its badge there. Its legend then has to say "over lines 5 and 4". The worked spec `cloudwan-service-insertion` showed this in steps 6–8 until 2026-12-16; the guidance now splits shared-line flows into one diagram per flow (SKILL.md step 1), and the spec is `-1` and `-2`. This ticket stays for the case where one page must hold both.

- **Needs:** `step: [5, 6]`, or a list of badges per line, placed apart along the line. This touches the router badge placement and rule L2.
- **Until then:** SKILL.md step 1 plans one diagram per flow when flows share a line. The `request:` FLOW check reports "line carries step k of another flow".
