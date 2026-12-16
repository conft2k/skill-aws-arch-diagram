# 14: What the compact change (v1.4.0) leaves

**Status:** needs-triage (2026-12-17)

v1.4.0 makes containers compact. Each box's imposed width shows in `--explain`. A column holding unrelated node groups is split into columns of their own, as a judged candidate (`compact_tracks`). Room the feedback rounds added is taken back when the chosen drawing holds without it (`shrink_feedback`). User feedback that led to it: whitespace took too much of the page, and the containers should be compact without hurting legibility. Left:

- **The take-back search does not try middle values.** When giving all the label distance back loses the width gain, no value in between is tried (`layout.py` around line 3236).
- **`tests/whitespace.py` ignores `pad_top`.** `_pads` reads `pad_left`, `pad_right` and `pad_bottom`, but always uses the base pad for the top. So a box with its own `pad_top` is measured against the wrong inner edge (`tests/whitespace.py:_pads`).
- **DNS (ticket 12 spec, run 4) stays below the 10px target.** With the compact engine it draws at 7.95px. Rearranging the columns by the guidance (an endpoint's columns side by side, the Resolver outside the subnet span, no `min_gap_before: 170`) gives 1398×1582 at 8.6px, above the floor. Three rules still fail there:
  - R-border B5: the inbound and outbound endpoint overlays lie 7px apart. This is ticket 13's overlay pair. `min_gap_before: 24` on the outbound column does not move them; the hint asks for 147.
  - R-flow F3, near a bend of the outbound line.
  - R-fit.
  Without the hard shape hints on the two TGW–endpoint lines, F3 becomes F5 and the page grows to 1482px wide (8.1px).
- **Runtime is about 2× v1.3.0 over the corpus** (judged split candidates and take-back rebuilds). Per spec it stays small: Cloud WAN 5.8s, DNS 16s. Accepted while one spec stays under about 30s. If that is exceeded, limit `shrink_feedback` to document mode, or lower `SHRINK_BUILDS`.
- **`--no-check` skips the compact steps.** Both steps judge their candidates with the checker.
- **Label room is handled after the fact.** The column split does not reserve room for line labels. It is gated by `labels_on_line` and judged afterwards, so a split that leaves a label no room is rejected rather than avoided.

**Check (2026-12-17):** two Codex rounds on `compact`. Round 1 found 4 P1s, fixed in `8fcacc7`. Round 2 found 1 P1, 6 P2s and 1 P3; everything above was fixed in `0452978`, except the middle-value search and `pad_top`. The round-2 P1 repro (a split that moves a line end off a hand-placed node is refused) fails on `bfe34cb` and passes on `0452978`. The new gates reject none of the 813 corpus drafts. One cold reader run on the compact Cloud WAN example found no critical or major.

**Diff check of `bfe34cb..0452978` against round 2 (2026-12-17):**
- P1 `layout.py:3208` (an end without an arrowhead moved off its node) → `attached_ends` / `placement_lost`, applied in both `compact_tracks` and `shrink_feedback`. An unreadable draft rejects the candidate.
- P2 `layout.py:3196` → `badge_warnings`: a badge warning the chosen drawing did not have rejects the candidate.
- P2 `layout_split.py:126` → `_range` reads `xy: [col.X, …]` as column X, as `layout_route._end` does.
- P2 `layout_solve.py:3154` → the subtree's lines are re-planned with `layout_route.plan(sub)`.
- P2 `layout_solve.py:3158` → the subtree is solved with the whole `solve()`, `_separate_containers` included. It catches `LayoutError`, the parent of `SolveError`.
- P2 `layout_solve.py:3108` → `span_cols` of kept boxes are added to `used`.
- Left: P2 `layout.py:3236` (middle values) and P3 `whitespace.py:69` (`pad_top`), both listed above.

Each of the 6 fixes has a regression test that fails on `bfe34cb` and passes on `0452978`. The P1 test was run on both trees by the lead.
