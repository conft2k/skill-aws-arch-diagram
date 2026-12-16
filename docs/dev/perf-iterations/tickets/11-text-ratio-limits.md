# 11: Limits left after the 0.86× text sizes

**Status:** needs-triage (2026-12-17)

The text sizes went to 0.86× of v1.1 in `73ad30c`: node labels and titles 12px, the Cloud title 13px, every other text 10px. Fixes to the first Codex review are in `fdce704`. The confirmation review (round 2, the last) found four P2s. They are left here, with two corpus regressions that could not be fixed in a bounded try.

**Vertical line labels (`_vlabel_req`, `scripts/layout_route.py` `plan()`):**
- The request reserves the label's width beside a straight vertical line whenever a node in the next column sits in a row between the line's ends. It doesn't check that the label and that node actually meet. Example: a 3-row slide where the last row has `min_gap_before: 175`. The middle node's label sits at baseline 145 and the line label at 168, so they don't collide. The slide still widens from 868 to 974, and its text falls under 10pt. Fix: widen only when the label's preferred box overlaps the neighbour's footprint.
- A line between two nodes of one column with `from_offset: 10` / `to_offset: -10` plans as `V` but draws as three pieces. The request still fires and pushes the next column 106px. Fix: require equal port x at both ends, or apply the request only after routing shows a straight line.

**Structure comparison (`tests/compare_structure.py`, test tooling only):**
- It tells v1.1 SVGs from current ones by counting `label_size()` at the default S. A current SVG with `S: 56` and `text_scale: 1.5` can score as v1.1, so its sub-captions are read as connector text. Fix: mark the typography version in the generated SVG, or measure from icon width and baseline pitch.
- It now imports `legacy_type`, which loads `check_layout`, then `find_icon`, then the icon bundle. Comparing two local SVGs offline fails at the download. Fix: move the v1.1 reading sizes into a module that loads neither the engine nor the bundle.

**Corpus regressions kept (MANIFEST tags updated):**
- `qa/ov-trunk-to-group`, both slide modes, R-border pass → fail: the trunk into Aurora crosses AZ 2's `DB subnet` title. It passed before by 0.2px. The piece from trunk to group was 20.2px, over HUG_OVERLAP (20), and the "hugs border" feedback widened the AZ gap. Now it is exactly 20px. Reserving the AZ corridor in `plan()` doesn't line up: the merge point sits 14.5px off the gap's middle, and it added F4. The gap it needs is `2 × clear + |difference of the box heights above and below|`, which only the solved geometry knows.
- `trunk/merge-v3az` and `-top`, titled slide, F3 is back. Cause: a `skip` chosen in feedback round 1 (the AZ 3 line drawn alone as the next candidate) stays for later rounds. That line leaves the fan's lane assignment and crosses the inner line 12px from its bend, and the checker doesn't report this crossing.
  - Tried: ranking crossing same-shape candidates of a skipped line later. It removed F3, but text fell from 9.5pt to 6.6pt, because the enlarged retry's 2-round feedback budget brought F3 back and was rejected. It also made `rt/three-b` 9.6pt → 6.4pt and `qa/t3-dns-trunk` R-fit fail, so it was reverted.

**Two document examples below the 10px target (2026-12-17, examples redrawn in `dd1b431`).** Both are above the 8px floor, so a reader can still read them, but the engine prints an R-fit FIT line.
- `bedrock-dx-reference-architecture`: 1509 × 1110, 9.5px with `auto`. A fixed `text_scale: 1.1` gives 9.1px.
- `centralized-egress`: 1780 × 1224, 8.1px with `text_scale: 1.2`.
They come close only if each is split in two or its layout made narrower. Both have slide versions that pass at ≥ 10pt.
