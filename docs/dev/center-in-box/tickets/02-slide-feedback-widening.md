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

## Done when

- [ ] `sides/hub-cross` centers in all three modes, and the MANIFEST entry covers the slide modes.
- [ ] A redraw that brings a new check problem kind is refused.
- [ ] Corpus worse 0.
