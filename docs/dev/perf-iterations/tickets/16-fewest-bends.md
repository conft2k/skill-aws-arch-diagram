# 16. Fewest bends

Status: ready-for-agent

**Request (2026-12-17):** "꺾임 선을 최소화하는 지침을 넣으면 어떨까? 예를 들면 Inspection VPC와 코어 네트워크 엣지간 연결선은 배치상 한번만 꺾어도 될텐데 두번 꺾여 있다."

**Cause:** `layout_route._forced`. A one-sided `from_side` / `to_side` gave the free end the same orientation, so a vertical hint alone forced VHV (two bends) where VH was clean.

**Measured on the Cloud WAN target (lab copy, scratchpad `bend/target.layout.yaml`):** v1.6.0 has 17 corners over 10 polylines. With the far side given by hand (t2) it has 14: the lines s_edge–s_insp, o_edge–o_egr and o_edge–o_insp each drop from 2 to 1. s_edge–s_egr keeps its U-turn, because a VH would cross the overlay header.

**Kept two-bend lines (by design):** HVH side entries into the next tier's node (rule 3), which keep the left-to-right reading, and a hub's mirrored spokes (rule 5 fan, rule 7 hub pairs).

**Guidance (branch `bends-guide`, 55d01ff + df2f141):**
- The rule is in `diagram_guide.md`, "Fewest bends the ends allow", and `SKILL.md` check 3 lists an extra bend as a defect.
- Codex guidance review: 3 findings, all applied in df2f141.
  - P2: every segment must be clear, not just the corner.
  - P2: a hub's mirrored lines are judged as a set.
  - P3: a side hint on both ends can still be refused, so check the render.
- The guidance-reading tests pass: 61, plus 1 skip, which is the tag test with no tag on HEAD.

**Acceptance for the engine change:**
1. On the Cloud WAN copy, the three lines bend once and s_edge–s_egr is unchanged. Layout OK, no new warning, no wider canvas.
2. Corpus vs v1.6.0 (`--rule-checker scripts/rules.py:corpus`): 0 worse, no wider canvas, no smaller text, and the corner total does not rise.
3. Examples and templates: list the ones that change. A changed one gets the cold reader.
4. Full pytest passes, examples 22/22, wall ≤ 1.3×.

**Exceptions decided before the result:**
- Hub-symmetry and fan lines keep their shared shape.
- A one-bend candidate that crosses an icon, a title or a label, or that needs more room, is not taken.
- If a worse draft has no structural exclusion, the engine change is dropped and only the guidance ships. Then the guide asks for both sides when an L is wanted.

**Engine (branch `bends`):**
- e9f8434: a one-sided line records its one-bend shape, and a final pass swaps it.
- 5b6f5c7, after Codex round 1 (2 P1 and 6 P2, all about local checks missing damage elsewhere): the swap is decided on the whole drawing. The one-bend drawing is built through the same pipeline and kept only if it is no worse on every count, by the take-back's test. That costs at most 4 extra drawings, and only when an eligible line exists.
- Round 2 found 2 P1s, both from items placed by coordinates (a `points` branch joined to a third line, a `step_at` point). Instead of a third round, the scope was narrowed: a spec that places anything by coordinates gets no swap. A group free end is not eligible.
- **Numbers:** on the Cloud WAN copy, corners 17 → 14 and 1143×808 → 1143×801. Corpus vs v1.6.0: 829 same, 0 changed, 0.991× wall, because only one corpus line is eligible and its HV runs over a node. All 26 examples and templates are byte-identical. On Fable's stress set (344 one-sided variants), round 1 drew 19 better / 325 same / 0 worse, and bends went 3070 → 2911.

**Left:**
- A side vacated by an earlier swap stays reserved, so a second line can miss its one bend.
- `plan()` reserves the two-bend room.
- A hub's headless fan keeps VHV.
- A spec that places anything by coordinates gets no swap.
- In the stress set, `bench/engine3-pipeline` (vertical from_side) lost a column split under the first version; under the whole-drawing judge it is refused.
- LINE IN HEADER has no repro test: the router's text clearance refused every leg near a header.
- The corpus has almost no one-sided diagonal lines, so a corpus family of them would make this change measurable.
