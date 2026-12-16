# 02: Center content on slides that feedback widened

**Status:** needs-triage (2026-12-16)

**Source:** limits left by [01](01-center-content-in-box.md), shipped in v1.1.0.

## 1. Feedback widening blocks the centering

- **Repro:** `tests/corpus/sides/hub-cross.layout.yaml` with `--mode slide`.
- **Result:** in the document mode the EC2 in PROD / DEV VPC sits at its box's center. On the slide it stays against the left border.
- **Cause:** feedback adds `col:wl → col:cwan ≥ 214`, measured between track centers. That leaves no room to move the column. Measuring the widening from the VPC border to the next node would free it (`layout.feedback`).

## 2. Redraws kept out by an unrelated check

- 20 corpus runs keep the uncentered drawing because the redraw scores worse. Example: `qa/ex-gwlb-slide-arrowhead-on-border` (slide). Centering the GWLB raises its row, and the IGW comes within 8px of the App VPC badge (BADGE NEAR ICON).
- **Cause:** the badge clearance in `y_after_x` does not cover `on:` border nodes. This problem existed before center-in-box.

## 3. Check problems compared by count, not kind

- `sides/two-document-l` (document): after centering, the `replication` label's TEXT NEAR ICON becomes TEXT OVERLAP. The count stays 2, so the redraw is judged the same.
- **Fix direction:** refuse a redraw that brings a check problem code it did not have before.

## 4. Codex confirmation review (round 2) P2, left for this ticket

Source: the Codex confirmation review of commit 264c0a8 (2026-12-16), three P2 findings. Reviews stop at two rounds, so v1.1.0 keeps them open.

- **Declaration order still decides one case.** VPC A and D share the first column. VPC B uses the next column on another row, and both columns start at x = 88. With A and D declared first, the track order holds the first column at 88. With B declared first, the next column moves first and the first column follows to 158. Settle moves by the track constraints, or evaluate a blocked unit again after a neighbour unit has made room.
- **An overlay without `span` loses its `pad_left`.** The overlay wraps the nodes of two VPCs side by side on one row and sets `pad_left: 40`. Centering the left VPC widens the gap from the overlay's left border to the first icon from 40 to 118. The pad guard checks only `span` end tracks. Refuse a move of any member that sets the overlay's padded side.
- **The overlay decision comes before the unit is complete.** The overlay spans one column, holds the nodes of two stacked VPCs and sets `pad_left: 40`. The unit stops when the overlay is outside it, before the second VPC joins. Without `span` the whole unit moves 49px and keeps the pad. Block only when the overlay is still outside once every box linked by shared tracks has joined.

## Done when

- [ ] `sides/hub-cross` centers in all three modes, and the MANIFEST entry covers the slide modes.
- [ ] A redraw that brings a new check problem kind is refused.
- [ ] The three section 4 repros are corpus cases. Each one gives the same result in either declaration order and keeps every author pad.
- [ ] Corpus worse 0.
