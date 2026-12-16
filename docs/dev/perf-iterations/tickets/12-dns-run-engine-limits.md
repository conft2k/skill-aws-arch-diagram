# 12: Engine limits the from-scratch DNS runs hit

**Status:** needs-triage (2026-12-17)

DNS runs 3 and 4 (ticket 09) drew `../heldout-dns-request.md` from the 1.2.0 skill snapshot `77c50fc`. Each limit below cost a run, or left a defect the guidance cannot fix. Specs and engine output are under `/tmp/dns-ho2/r3` and `/tmp/dns-ho2/r4` (tmpfs, not kept). Rebuild a repro spec from the description when a ticket is taken.

- **A line out of an overlay box contradicts its subnet.** One endpoint drawn as a `generic` overlay across two AZs (the guidance's second option for "one endpoint, an ENI per AZ") with an edge from the overlay to a node outside (`inbox ..> res`). The spec fails to load: `line out of inbox clear of snd1`, a cycle of constraints. Run 3 dropped the overlay because of it. Either draw such a line or say in `layout_spec.md` (overlays) that an overlay takes no lines of its own.
- **An overlay's border crosses the AZ title** (`LINE OVER TEXT`, run 4). Its `try:` is `min_gap_before: 673`, which no one can use. The overlay should clear the titles of the boxes it spans, or `try:` should name a change of the overlay itself.
- **`bend_y: row.<gap row>`** loads as a gutter contradiction in run 3, also without `bend_y`. `layout_spec.md` (expressions) reads as if it were allowed, and does not say when it is not.
- **R-rt RT1 with lines on every side of the TGW** (run 3, `dns-2`): with flow lines entering the TGW from above, the side and below, no place of its one route table passed RT1. `quick_reference.md` puts it beside the TGW, above or below.
- **`step:` on a trunk** (`oen.* ..> tgw`, two AZs merged): the badge goes on one AZ's line only, so the flow reads as passing one AZ. `layout_spec.md` (`step: n` is on the first instance) does not cover trunks.
- **Opposite-flow lines double a long shared chain.** DNS server → DX → DX gateway → TGW is crossed one way by each flow, so it is drawn twice (SKILL.md step 1). This reads well (run 4: 2/12, 3/11 side by side) but adds width. No engine change is asked; note it if a later run shows the pair setting the width.
- **Icons for a Resolver endpoint and a forwarding rule.** There is no official resource icon for either. Runs used the Route 53 Resolver icon for rules and the ENI or VPC endpoints icon for endpoints. The TGW route table icon carries `172.16.x.x` sample text, which reads as CIDRs the request does not have. Settle one choice in `diagram_guide.md` (hybrid DNS) so runs do not differ.

**Left from the floor-exception review (2026-12-17, one round):**
- `_pane_costs_text` (`scripts/layout_note.py`) assumes the canvas's right edge moves with the Cloud. When a node with fixed `xy:` outside the Cloud sets the right edge, moving the Cloud does not widen the canvas, but the check still counts the pane's width and gives up a pane that would have cost nothing. Fix: compare the right edge after the move, or solve both places and compare widths.
- Corpus probe `rt/sgw-ret` drawn as a document: with the bottom panel the return line runs along the panel border (LINE HUGS BORDER, LINE OVER TEXT, SERVICE AS TEXT). The text came up from 8.7 to 10.0px. Routing beside the panel is the old behaviour; the new note place only exposed it.
