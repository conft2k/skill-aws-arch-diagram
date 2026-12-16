# 06: An overlay title blocks a vertical line, and feedback widens in vain

**Status:** ready-for-agent (2026-12-16)

- **Cause, found by the E4 probe.** An overlay's title is an obstacle to routing: `layout_route.py` `_Ctx.__init__` 1314-1318 adds it, and `_segment_problems` 1446-1449 reports a line through it as LINE OVER TEXT. plan() leaves it no room in two ways:
  - `_header_reqs` 1160-1175 skips overlays (`if grp.overlay: continue`);
  - the caller (920-924) takes its group list from `Spec.node_chain`, which follows only tree ancestors.
- **What you see.** A straight V into a first-row member under the title is refused and drawn as UHVH. The "drew another shape" feedback (`layout.py:960-984`) then widens every gap between the two ends. That cannot help, because the overlay's left edge follows its members (`_overlay_x`). So five rounds still end in UHVH, with a wider canvas.
- **Repro (document).** One VPC and two edges in a `cloudwan` overlay:
  - with the title: UHVH
  - without the title: V
  - line into the far member: V
- **Fix directions.**
  - F1 (plan): when a line comes from above into a first-row member under the title, require `group:{ov}.L → node ≥ title_dx + tw + clear`. Static count: 2 corpus specs (`twin/three`, `twin/sub`). Check the twin signature.
  - F3 (feedback guard): when the only refusal is an overlay title, do not widen. Print a `next:` that says to shorten the title, choose another top-left member, or set `from_side`.
- **Workaround, in the guide.** Keep the overlay title short and give it a top-left member with no line from above.
