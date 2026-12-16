# 08: Nested overlays and overlay border clearance

**Status:** needs-triage (2026-12-16)

The E6 probe tried a `generic` overlay per segment across both Regions. That draws segment membership best, but three gaps in the engine break it:

- **G1. Nested header room.** An overlay inside another, sharing members, gets no header room. Its title overlaps "Core network" (TEXT OVERLAP). Without a title, HEADER CLEARANCE stays, and `pad`, `pad_top` and `header: below` on the outer overlay do not help.
- **G2. Border clearance.** An overlay border is not kept off text and boxes that are not members. `_overlay_x` constrains only members, stack siblings and subnets. Probes a2, a4 and b6 show the border crossing a VPC or a label.
- **G3. Vertical lines past labels.** `_port_reqs` (`layout_route.py:1130-1157`) keeps vertical lines off same-row siblings only, not off a middle-row node's label. A segment column next to the edge column then refuses V and widens.

Once 06 and G1–G2 are fixed, the overlay-per-segment pattern (probe `a9`/`a6`) should be checked again. It shows "the same segment in every Region" in the drawing itself, not only in a legend line.
