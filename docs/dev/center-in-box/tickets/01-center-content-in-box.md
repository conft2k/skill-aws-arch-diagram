# 01: Center a box's content in its spare width and height

**What to build:** The rules in [the spec](../spec.md). `layout_solve._center_content` moves each box's content by half the difference of its two slacks, as one unit (`_center_unit`) and within every constraint, when `Decisions.center` is set. `layout.center_in_box` redraws the drawing `draw_final` chose with it and keeps the redraw unless it scores worse. `Geometry.centered` lets feedback measure solved distances.

**Blocked by:** None

**Status:** resolved (2026-12-16: Codex review round 2 done; the slide limit moves to [02](02-slide-feedback-widening.md). Shipped in v1.1.0)

- [x] Repro (`tests/corpus/twin/center-stacked-vpcs.layout.yaml`, document): each EC2's center is within 1 px of its VPC's center, and the run prints `Layout OK`.
- [x] Shared tracks: a unit takes the smallest move its boxes ask for. A node of an ancestor box on the track stops the move. A box spanning a moved track joins the unit. A nested box brought in moves whole with its ancestor, so the unit does not depend on declaration order. Twins and template instances move alike.
- [x] `pad_left` / `pad_right` (x) and `pad_top` / `pad_bottom` (y) keep the content where it was. `xy`, `dx` / `dy`, `on:` border nodes, overlays and flow rows / columns hold.
- [x] The canvas never grows: the move stays within the solve's slack and at or above coordinate 0, and the guard refuses a larger canvas, also under `--no-check`.
- [x] The guard refuses a new tier-0 violation identity even when the total count drops.
- [x] Corpus against the main baseline: 0 worse runs.
- [x] Unit tests (`tests/test_center_in_box.py`) fail on main and pass on the branch.

## Results

Repro, document mode (x of the VPC box and the EC2 icon, px):

| | PROD VPC box | EC2 icon | EC2 center − box center |
|---|---|---|---|
| main | 48–182 (center 115) | 64–112 (center 88) | −27 |
| branch | 48–182 (center 115) | 91–139 (center 115) | 0 |

DEV VPC is the same (the two share column `wl` and move as one unit by 23 px). The canvas stays 866 × 815.

Corpus (`tests/run_corpus.py -j 8 --rule-checker scripts/rules.py:corpus`) against a baseline drawn from main e41acb4:

- 821 compared runs: 8 better, 813 same, 0 worse. The new case is uncompared.
- Check problem delta +0, violation deltas R-rt −2 and all other rules +0. Summed runtime 1.06×.
- 238 drafts changed bytes, in 87 cases. Cases by topic: rt 30, docs/examples and templates 10, ports 9, qa 8, sides 7, bench 6, slide-fit 5, trunk 4, twin 4, flowcol 2, xy 2.
- Better: `rt/nfw-noatt` slide and slide-no-title (tier-0 cost 7.95 → 2, one R-rt violation fewer), and `ports/svc2`, `trunk/fp`, `trunk/fp1` slide and slide-no-title (smaller area: a node centered out from under a badge no longer pushes its row down).

Outcome of `center_in_box` per corpus run (805 drawn):

| mode | centered | not applied (scores worse) | nothing to center |
|---|---|---|---|
| document | 72 | 4 | 185 |
| slide | 83 | 8 | 181 |
| slide-no-title | 83 | 8 | 181 |

PNGs checked before / after: `twin/ce-ab` document (TGW ENI centered in each TGW subnet), `rt/nfw-noatt` slide (EC2, TGW ENI and NAT gateway centered in their subnets), `templates/multi-account-egress` document (EC2 in App subnet, TGW ENI and NAT in their subnets), and the repro.

## Approaches tried

1. **Centering in every solve (search included), feedback measured on the drawing.** 43 worse runs. Feedback widenings measured on centered drawings held the move as a minimum. The next solve then grew around it (`ports/gm5` canvas +1 px, `col:c2 → col:c3 ≥ 85` instead of 84).
2. **Same, with `Geometry.centered` and `layout.solved` so that feedback measures solved distances.** 63 worse runs. The search took other paths: R-rt distances grew (bench egress RT4), slide text got smaller, and flow-column cases gained shape misses.
3. **Search without centering, then a guarded centered redraw of the chosen drawing (kept).** 0 worse runs. The `solved` measuring from approach 2 stays, so hints on a centered drawing (`min_gap_before` values, `room`) give solved distances.

## Remaining limits

- A tight feedback widening between a box's content track and the next track stops the move. On slides the repro's feedback rounds add `col:wl → col:cwan ≥ 214`, so its EC2s stay at the left there. Measuring that widening between the VPC edge and the next node instead of between tracks would free it. That is feedback-side work in `layout.feedback`.
- 20 runs keep the uncentered drawing because the centered redraw scores worse. In `qa/ex-gwlb-slide-arrowhead-on-border` slide, centering GWLB lets its row rise, and the IGW on the App VPC's left border then comes within 8 px of that VPC's badge (BADGE NEAR ICON). `y_after_x`'s badge clearance covers a box's own nodes but not its `on:` border nodes. That gap predates this change.
- The guard compares check problems by count (the verdict's checks term), not by kind. In `sides/two-document-l` document, centering turns `TEXT NEAR ICON` on 'replication' into `TEXT OVERLAP` (the icon moves 24 px under the text); the count stays 2 and the run is `same`. Refusing a redraw that adds a check problem kind would keep the uncentered drawing there.
- The guard costs one more build when the chosen drawing has something to center (`Geometry.center_possible`, from a dry run in every solve).

## Review round 1 (Codex, 5 × P2)

Each fix has a test in `tests/test_center_in_box.py` that fails at f6b17ba and passes after it. The fixes change no corpus draft against f6b17ba (806 drafts, byte for byte).

1. **Declaration order on a shared track with a nested box.** VPC A's node, VPC B's own node and subnet C's (in B) node on one column. A first gave the unit {A, B, C} with C's edges fixed and its content moved; B first gave {A, B}. `_center_unit` now drops a box of the unit that another box of the unit holds (its edges move with its ancestor's content), and stops when that box is a twin or the box being centered. Both orders now give the same unit, {A, B} with C's box inside B's content (in the test shape that unit has no move: B's content fills B).
2. **A box spanning a moved track.** An empty VPC with `span` and `pad_left: 40` on the column of a VPC with a node: the column moved when the VPC with the node came first. A box outside the unit whose `span` names a moved track now joins the unit, so its `pad_left` stops the move in either order. An overlay is not in the box tree, so it cannot join: one that spans a moved track, stays, and sets a pad on that axis stops the move (`corpus` had no such case; the first version of this fix raised a KeyError on `test_layout_solve` `test_an_overlay_span_on_an_empty_track`, which an overlay without pads now passes).
3. **Coordinate floor.** `_back_slack` sees only the constraint list, not the solver's `coordinate ≥ 0`. A `min_w: 160` VPC with a `dx: 148` node and an outside node at `xy: [V.x0, …]` moved the column from 0 to −28. The backward move is now also bounded by the smallest moved coordinate.
4. **`--no-check` and the canvas.** `center_in_box` now compares canvas and text size before the `--no-check` branch, which skips only the check and the rule verdict. The reviewer's repro (slide, `min_w: 92`, `dx: 75`, canvas 156 → 160) was a backward move into negative coordinates, so after fix 3 it no longer centers past the floor; a sweep of `min_w` 80–140 × `dx` −60–95 (top level, in a cloud, in a cloud and region) found no centered redraw with a larger canvas. The test forces a taller centered build with a mock.
5. **A new tier-0 identity among fewer violations.** `RuleGuard.admits` lets a new identity through when the total count drops. `center_in_box` now compares the before / after tier-0 identity sets itself and refuses any new one. The test uses a guard whose check returns two violations uncentered and one other one centered.

## Comments
