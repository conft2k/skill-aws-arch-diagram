# Center in box: a box's spare width and height go evenly on both sides of its content

Status: ready-for-agent (2026-12-16; implemented by ticket 01, awaiting review)

## Problem Statement

A box whose title, CIDR line, `min_w` or a twin's size makes it wider than its content draws that content against its left border, with all the spare width on the right. A user report (2026-12-16, `option-separated`) shows a PROD VPC 134 px wide (center x 115) holding one EC2 drawn at x 64–112 (center 88), and the DEV VPC below it the same. The reader takes the empty right half for missing content or a layout slip. `min_h` does the same on y: all the spare height goes below the content.

The cause is the solve itself. `layout_solve` solves each axis by longest path, which gives the minimal solution: every node sits its pad from the box's left (top) border, and the box's far edge is set by the largest of its requirements (content + pad, title width, CIDR width, badge, `min_w` / `min_h`). Whatever the content does not use ends up past it. `_hug` only pulls left / top edges toward the content.

## Solution

After the solve and `_hug` (and, on y, after the flow-column alignment), each box with spare room moves its content by half the difference between its two slacks, so that the room is split evenly. A slack is the room on one side beyond what the constraints require there: the pad, the top inset, the label bottom. The move is a rounded-toward-zero whole px, so content ends up within 1 px of the middle. Inner boxes go first, so a nested box is centered in its own parent, which is then centered in its parent.

The content moves as one piece (a unit), and nothing outside the unit moves. Every constraint still holds (the move is bounded by `_shift_slack` / `_back_slack` of the unit), so no box grows and the canvas stays as it was. The solve also holds every coordinate at or above 0 (`_bellman_ford` adds `coordinate ≥ 0` outside the constraint list), so a move toward smaller coordinates stops at 0 as well.

The engine searches (feedback rounds, text scale, selection) without centering, exactly as before. `layout.draw_final` then redraws the chosen drawing with `Decisions(center=True)`, from the same requirements, skips, note place and decisions. It keeps the centered redraw unless its canvas is larger, its text is smaller, its complete verdict is worse (every rule, the checks, text size, shape misses, area), or it adds a tier-0 violation identity (rule, code, owners). A new identity is refused even when the redraw has fewer tier-0 violations in all. `--no-check` skips the check and the rule verdict only: the canvas and text size are still compared. The summary prints `center-in-box: N box(es) centered` or `center-in-box: not applied, <why>`.

## Rules

1. **Unit.** A box's content is everything inside it: its subtree's box edges (not its own), the tracks and center variables of the nodes inside it or on a border inside it (`on:`), and the tracks its subtree spans (`span`). Carried along with it: a variable held equal to a moved one (an `xy` that names a moved track), an overlay whose members all move, and a bare track (no node on it) that a moved track holds at its own position.
2. **Shared tracks.** A track is one coordinate for every node on it. A node outside the unit on a moved track brings its own box into the unit (PROD VPC and DEV VPC stacked on one column form one unit), and so does a box outside the unit that spans a moved track (`span`), so its pads count as well (rule 5). An overlay that spans a moved track and does not move with the unit stops the move when it sets `pad_left` / `pad_right` (`pad_top` / `pad_bottom` on y). A box brought in that holds another box of the unit takes that box in its content: the inner box moves whole, edges and all. The unit is then the same whichever box the search starts from, whatever the declaration order. If the node or spanning box sits directly in an ancestor of the box being centered, or the node is at the top level, the unit would move it out of place. Then nothing moves.
3. **One move for a unit.** Every box in the unit asks for its own move (half the difference of its slacks). The unit takes the smallest one when all point the same way, and makes no move otherwise. Content on a shared track is therefore never pushed past the box that wants the least, and no box is decentered in the opposite direction.
4. **Twins and template instances.** They join one unit, so they get the same move and their inner offsets stay alike (R-twin). A twin that lies inside or around another box of the unit stops the move.
5. **Author placements.** A box with `pad_left` or `pad_right` is not centered on x, and a box with `pad_top` or `pad_bottom` is not centered on y. The author set that side, and the content stays where the minimal solve puts it. An `xy` number is a constraint against the origin, which the unit never includes, so it holds. An `xy` relative to a moved track or node moves with it and still holds. `dx` / `dy` are offsets from the moved track and hold. An `on:` border node is tied to its box's edge, which the unit never includes, so a box with a border node on its x edges keeps its x as it was.
6. **Own alignment.** A box that holds a flow row (x) or a flow column (y) itself, or a box of stacks only (y), keeps that row's centering or that column's `align`.
7. **y.** The top inset (header) stays above the content. The spare room past it and past the bottom pad is split evenly.
8. **Feedback.** A requirement built from a distance measured on a drawing (`room`, `header_room`, the `bracket` / `stack_bracket` widenings, the `min_gap_before` hints) measures the solved distance. `Geometry.centered` records each moved variable's px, and `layout.solved` subtracts it. Without this, the next solve holds the centering move as a minimum and grows around it: a 1 px move grew `ports/gm5`'s canvas by 1 px in an early version.

## Testing Decisions

- Unit seam: `layout_solve.solve(spec, reqs, decisions=Decisions(center=…))` on specs loaded from dicts. Each test compares the minimal solve with the centered one: the repro shape, the shared column, the smaller move, a node of the parent on the track, `pad_left` / `pad_right`, twins, `min_h`, a border node, an `xy` number, a nested box on a shared track in both declaration orders, a spanning box with `pad_left` in both orders, and the coordinate floor. Plus `layout.bracket` on a centered geometry, `layout.main` end to end on the corpus repro and on a case whose centered redraw scores worse, and `layout.center_in_box` with a larger canvas under `--no-check` and with a new tier-0 identity among fewer violations (`tests/test_center_in_box.py`).
- Corpus: `twin/center-stacked-vpcs` (document) is the user's repro, `good` for every rule.
- Done criteria: the repro's EC2 centers are within 1 px of their VPCs' and it prints `Layout OK`; the corpus against a main baseline shows 0 worse runs; the new tests fail on main and pass on the branch.

## Out of Scope

- Centering a box whose content is held by a feedback widening measured before centering. On slides the repro gets a `col:wl → col:cwan` widening in its feedback rounds. That widening is tight, so nothing moves there (see ticket 01, remaining limits).
- Searching with centering on. One version did (approach 2 in ticket 01): its feedback rounds then ran on centered drawings, and the corpus had 63 worse runs (R-rt distances, smaller text on slides, shape misses on flow columns).
- A border node near another box's badge after centering lets a row rise: `qa/ex-gwlb-slide-arrowhead-on-border` slide. The guard keeps the uncentered drawing there. The badge clearance in `y_after_x` does not cover `on:` border nodes, a gap that predates this change.
