# Text size is judged at the size the reader sees

Font sizes in the draft say little about readability: a 1780px document diagram shown in a 760px page column, or a wide slide fitted to 16:9, shrinks every font. On 2026-11-07 the user decided that the smallest text is judged at its effective size, slides at 16:9 points (target 10pt, floor 8pt) and documents in a 760px column (target 11px, floor 9px), and that the engine enlarges all fonts together, at most twice and 1.8× each, when the drawing falls short, keeping the earlier drawing if enlarging makes it worse. `text_scale: off` or a fixed factor turns this off for a spec.

**Amended 2026-12-16:** the document column is 1200px (a wiki or doc page at full width), target and floor unchanged. In a 760px column three accounts with their Regions, VPCs and subnets could not reach the floor at any scale, so every such request ended in a question instead of a diagram (`docs/dev/perf-iterations/tickets/09-v1.2.0-validation.md`).

**Amended 2026-12-17:** the base text is 0.86× smaller (node labels and container titles 12px, the AWS Cloud title 13px, every other text 10px, MIN_FONT 10; was 14 / 15 / 12 / 12) so labels sit smaller next to the 48px icons; the document target and floor move with it to 10px and 8px in the 1200px column, so the same canvases pass as before; slide targets stay 10pt / 8pt for projection, where `auto` enlarges the text back.

## Considered Options

- Judge raw font px in the draft: rejected, a large diagram passes at 12px and is unreadable on the page.
- Shrink-to-fit only, never enlarge: rejected, it cannot reach the target on wide diagrams.
- Split a diagram automatically: out of scope for the engine; the warning tells the author to split it or write a slide spec.
