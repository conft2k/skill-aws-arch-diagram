# 13: What the box-gap change (v1.2.1) leaves

**Status:** needs-triage (2026-12-17)

v1.2.1 keeps an overlay (a dashed box across others: Cloud WAN core network, ASG, SG) at the sibling gap from the boxes beside it, and R-border B5 reports two non-nested boxes whose parallel borders lie closer than 8px along a stretch. User feedback that led to it: on the Cloud WAN example the containers touched, so the structure could not be read at a glance. Left:

- **Two independent overlays side by side**: done on branch `overlay-pair` (not released). `layout_solve._overlay_beside_overlays` gives each overlay the overlays declared before it as neighbours, next to the boxes `_overlay_beside_boxes` finds, so the same x and y constraints (sibling gap, one axis for a diagonal pair) part them. Only pairs whose members are all plain grid nodes; a side is set on an axis only when every member of one lies on tracks before every member of the other. Tracks can still share one place on the page (columns that gateways pin to one border), so the gap is safe by construction rather than by case: when the solve fails with pair gaps in it, `layout_solve.solve` solves again without them (`spec.overlay_pair_gap`), warns once, and raises that second solve's error if it fails too. A spec that solved before still solves. Two review rounds (P1 cycles on border-pinned columns in both) led to this; no third round. Tests: `tests/test_box_gap.py`. Left, all "no gap, B5 reports the pair when its borders come within 8px":
  - a pair with a member placed by `xy`, moved by `dx` / `dy`, or `on:` a border — including the cases where the order is in fact known (both members moved by the same `dy`; an `xy` on an otherwise empty track: the second review's two P2s);
  - pairs whose members interleave on both axes (a row overlay crossed by a column overlay);
  - a member on a flow track: that axis is left out;
  - after the fallback, every overlay pair of that spec (the gap is dropped for the whole spec, not for the one pair in the cycle).
- **Overlays with the same members** (`qa/t4-overlay-headers`: ASG, target group and SG around the same two nodes) lie on each other; their titles overlap too. The engine has no nesting of same-member overlays. Tagged bad in the corpus; B5 reports it.
- **An overlay 8px inside the subnet it crosses** runs along that subnet's border (`OVERLAY_HEADER_GAP`, 611 pairs between 8 and 12px in the corpus). B5's 8px limit leaves it. Widening it to 16 / 12px would move most ASG examples.
- **Region and VPC peers** keep peer_gap (32 / 24) as ordinary boxes; an overlay beside them keeps only the sibling gap (16 / 12).
- **A node beside an overlay** (not a box) has no gap rule of its own.

**Check (2026-12-17):** one cold reader run (`docs/agents/reader-test-prompt.md`, with the box rules) on the redrawn Cloud WAN example at `6caee75`: one picture, no critical or major. Minors: `send-via · send-to` share one arrow label; 4 and 7 side by side between the ENI and the firewall; the note panel's right half is empty (a compact item for the next version). Review: one Codex round on `box-gap` (1 P1, 7 P2, 1 P3), fixed in `831df02` except the overlay pair above; the P1 repro fails on `6caee75` and passes on `831df02`.
