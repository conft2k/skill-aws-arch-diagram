# 07: Two flows over one line keep only one step badge

**Status:** resolved (2026-12-17, `a9f30ea`)

`layout_spec.py` `steps()` accepts one integer per edge `step:`. When two flows share a line (Cloud WAN: eu edge ↔ Inspection VPC, and the Dev attachment), the second flow loses its badge there. Its legend then has to say "over lines 5 and 4". The worked spec `cloudwan-service-insertion` showed this in steps 6–8 until 2026-12-16; the guidance now splits shared-line flows into one diagram per flow (SKILL.md step 1), and the spec is `-1` and `-2`. This ticket stays for the case where one page must hold both.

- **Needs:** `step: [5, 6]`, or a list of badges per line, placed apart along the line. This touches the router badge placement and rule L2.
- **Until then:** SKILL.md step 1 plans one diagram per flow when flows share a line. The `request:` FLOW check reports "line carries step k of another flow".

**Resolved (2026-12-17).** `a9f30ea`: `step:` and per-instance `steps:` take lists (`step: [4, 7]`), one badge per number placed in number order along the line. The `request:` FLOW check passes a line on two flows' paths when it carries a badge of each. `note:` takes `summary` with `steps`, and `{flow: "name"}` heading rows. SKILL.md step 1 draws every requested flow in one picture again, and `docs/examples/specs/cloudwan-service-insertion.layout.yaml` replaces `-1` / `-2`. Left: on a two-way line the reader cannot tell which badge goes which way (Cloud WAN 5·6 and 4·7, a minor in the cold reader test). A badge placed by its arrowhead would answer it.

**Left after the last code review (2026-12-17, round 2 of `a9f30ea..40d890f`).** The round's P1 (a vertical badge row ignored the source node's sub-captions) is fixed with a reproduction test. Left as found:
- **A shared hop's lines are checked together** (`layout_story.py`, `all(...)` over a hop's lines). One good line hides a bad one: `a -> b` with `[1, 2]` and `a <-> b` with `2` pass for two flows that need 1 and 2. Checking line by line breaks a supported design, a line per flow between one pair (`tests/fixtures/story/cwan-si-after.layout.yaml`), so it stays until the two can be told apart.
- **A horizontal line split by a group border.** The row's reserve counts the whole distance between the node centres, not the piece the row lands on. With `step: [1, 2]`, `step_at: end` and a label, the badges and the label end up on opposite sides of the line, with no warning.
- **A centred fallback row is not checked.** When a row fits no piece it is centred with a warning. `check_layout` checks the digits for overlap but not the badge circles' 4px clearance. A row 2px from an icon still prints `Layout OK`.
- **Hard-wrapped headings measure Latin at 0.55em.** Wide glyphs (a run of `W`) overflow the panel.
- **Overlapping flow ranges.** With `a-b: 1`, `b-c: 2`, `a-d: 3`, the range `[1, 3]` reports the break at 2 → 3. Adding a second range `[2, 3]` hides it, because the start is taken as `max(...)`. Either check from each flow's own start, or reject overlapping ranges at load.
