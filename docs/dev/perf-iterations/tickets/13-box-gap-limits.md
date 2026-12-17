# 13: What the box-gap change (v1.2.1) leaves

**Status:** needs-triage (2026-12-17)

v1.2.1 keeps an overlay (a dashed box across others: Cloud WAN core network, ASG, SG) at the sibling gap from the boxes beside it, and R-border B5 reports two non-nested boxes whose parallel borders lie closer than 8px along a stretch. User feedback that led to it: on the Cloud WAN example the containers touched, so the structure could not be read at a glance. Left:

- **Two independent overlays side by side**: done on branch `overlay-pair` (not released). `layout_solve._overlay_beside_overlays` gives each overlay the overlays declared before it as neighbours, next to the boxes `_overlay_beside_boxes` finds, so the same x and y constraints (sibling gap, one axis for a diagonal pair) part them. A side is set only when every member of one lies on tracks before every member of the other on that axis; the gap then follows the order the tracks already have, so it adds no cycle. Left to B5's report: pairs whose members interleave on both axes (a row overlay crossed by a column overlay), and pairs with a member whose track is not known (`xy` on a shared track, a flow row). Tests: `tests/test_box_gap.py` (the review repro, the hybrid DNS shape, a diagonal pair, the cross).
- **Overlays with the same members** (`qa/t4-overlay-headers`: ASG, target group and SG around the same two nodes) lie on each other; their titles overlap too. The engine has no nesting of same-member overlays. Tagged bad in the corpus; B5 reports it.
- **An overlay 8px inside the subnet it crosses** runs along that subnet's border (`OVERLAY_HEADER_GAP`, 611 pairs between 8 and 12px in the corpus). B5's 8px limit leaves it. Widening it to 16 / 12px would move most ASG examples.
- **Region and VPC peers** keep peer_gap (32 / 24) as ordinary boxes; an overlay beside them keeps only the sibling gap (16 / 12).
- **A node beside an overlay** (not a box) has no gap rule of its own.

**Check (2026-12-17):** one cold reader run (`docs/agents/reader-test-prompt.md`, with the box rules) on the redrawn Cloud WAN example at `6caee75`: one picture, no critical or major. Minors: `send-via · send-to` share one arrow label; 4 and 7 side by side between the ENI and the firewall; the note panel's right half is empty (a compact item for the next version). Review: one Codex round on `box-gap` (1 P1, 7 P2, 1 P3), fixed in `831df02` except the overlay pair above; the P1 repro fails on `6caee75` and passes on `831df02`.
