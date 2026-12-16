# Text fit: R-fit, the tuning budget, slide text and `next:` lines

Read this when a `next:` or `rule:` line names R-fit, when a slide comes out under 10pt,
or when one diagram is wanted in two media. How the engine measures text at the reader's
size (target 10pt on a fitted 16:9 slide or 10px in a 1200px document column, floor 8pt /
8px, `text_scale: auto | off | <number>`) is defined in `layout_spec.md`, "Running it and
reading the output". This file says what to do about the result.

Text size is level 3 of SKILL.md's order ("What the diagram is for, and when it is
done"): it never buys content. Whatever is tried here keeps every item of the request
list drawn, and keeps the medium the user asked for.

## Document R-fit

In a document the drawing is shrunk to a 1200px column (a wiki or doc page at full
width), so unscaled 10px text stays ≥ 10px on a canvas ≤ 1200px wide (it passes at native size) and ≥ 8px (the floor) up to ~1500px; a typical slide-size draft (1000–1100px) passes as it is. A slide is judged by its fit to the 16:9 slide, so the same draft can
pass as a slide and fail as a document. Fix a document in this order: drop a column (a layout track, never an item of the
request list) or shorten the labels and note rows that set the widest columns (`--explain` names them);
then set a fixed `text_scale` (about 1.2–1.5; the value `auto` reports): text grows faster than the canvas, since icons
keep their size. `text_scale` is one key for both modes, so when a slide is wanted too, check it again with
`--mode slide` (and `--no-title`); the `multi-account-egress` template (`text_scale: 1.6`) passes both
this way. When no scale passes both, keep two specs — the document one with `text_scale`
and a slide one (`docs/examples/specs/slides/` style) — and tell the user; `dx-vpn-tgw`
ships that way. Never drop a subnet box (or any container the request names) to win
R-fit: it reads as a VPC without subnets — one case of SKILL.md's stop condition that no
item of the request list is dropped for a level-3 problem. Keep the boxes and narrow the document layout
(a route table between the two VPCs it serves instead of in its own column), or split it. `auto` stops after two enlargements (each grows the smallest text by at least 1px), which is not enough on a canvas
over ~1000px wide.

A copied spec does not guarantee the text size either: only a starter template passes
R-fit as copied, and any label, column or note row you add widens the canvas.

## The tuning budget

SKILL.md's stop conditions give R-fit a budget of two tuning re-runs after the first
draft. The engine does not count them; you do.

- **What counts.** A re-run whose spec change only tunes size or width: a `text_scale`
  value, shorter labels, rearranged tracks, pads or gaps. A re-run that adds a missing
  item or applies `try:` lines for other problems does not count; when one edit does
  both, count it. A run whose spec fails to load does not count. Moving boxes (accounts,
  AZs, the note) is the one layout change below, not a tuning run, whenever you make it;
  when you have made it already, skip that step and go on to the decision after it.
- **Widest columns first.** Before the first tuning run, run `--explain` once and read
  which columns set the width. A larger `text_scale` makes the text bigger and the
  canvas wider, so it helps only while the text grows faster. When a larger value gave
  smaller effective text, stop scaling: the width is set by the layout, not the text.
- **When it ends early.** At once, with no tuning run, when the `next:` line says the
  text is under the floor (N4 in the table below). Go straight to the layout change in
  the next item.
- **What comes next.** Change the diagram itself, in the medium the user asked for.
  First change the layout, once, along the axis that limits the text: in a document the
  width, so move the boxes that set it (from `--explain`) and make the picture narrower
  and taller; on a slide whichever side fills the slide first (wider than 16:9 → the
  width, taller → the height). For example, stack accounts as rows rather
  than side by side, or put a box under the one it hangs from. A left legend pane adds
  its width to a document: put the note under the drawing (`note: {place: panel}`).
  This run is outside the budget, and it is where the one-page goal is usually won: a
  hybrid DNS request with three accounts, twelve steps and the note as a left pane came
  to 1542px and 10.1px with the note in the bottom panel; another drawing of the same
  request that kept the pane stayed at 1596px and 7.5px. If it still
  misses, deliver it when it meets every condition of "The document floor exception"
  below; otherwise split or ask. Split by Region, or by flow when the flows use different parts
  of the topology. A split that keeps every box in each drawing keeps the width too.
  A document stays documents; a slide becomes more slides. Each split drawing starts
  its own budget. Write a `mode: slide` spec for a document spec only when the user asked for a
  slide; a slide the user asked for that meets the 8pt exception is delivered under it.
- **When no split fits the request.** Do not deliver the diagram as it is and do not keep
  tuning: tell the user which diagram misses the target, its smallest text and the
  target, and what was tried, and ask how to go on.

## The document floor exception

A document is delivered with R-fit open when all of these hold:
- it is a document, and the drawing draws two or more of the request's flows that every
  split the request allows (by Region or by flow) would put on separate pages;
- its smallest text is at or above the floor (8px in a 1200px column);
- the tuning budget and the one layout change are spent;
- nothing else is open: R-fit is the only `rule:` line, and there are no problems and no
  `REQUEST` lines. When another defect is left that only a split would clear, split or
  ask instead.

Tell the user the smallest text and the target ("one page at 9.2px, under the 10px
target; split by flow, each page would reach about N px"), so they can ask for the split.
The reason: two pictures make the reader set the flows side by side (level 2), while
text a little under the target is still readable (level 3). A split that reaches the
target on neither page is never better than the one page.

## `next:` lines

`layout.py` prints exactly one `next:` line before its last line: the one action to
take now. It is chosen in the order content, story, looks, so a `next:` about the
request list or a step comes before any about R-fit. The lines above it (`REQUEST`,
`story:`, `spec:`, `try:`, `rule:`) are the material for that action. The wording is
the engine's; this table says what each one asks for.

| ID | Printed when | What to do |
|---|---|---|
| N10 | the spec has `request:` and one or more `REQUEST` lines | By the kind each line names. MISSING: draw the item. FLOW: put each badge on its own flow's line; a line two flows cross the same way carries both badges (`step: [a, b]`); flows going opposite ways get a line each (SKILL.md step 1). MEDIUM: draw in the requested medium. Never deliver with a `REQUEST` line, and never edit `request:` to clear one |
| N11 | a `story:` line: a step does not continue the step before it | Check on the `steps:` lines that the step's badge is on a line of the path its legend row names, and move the badge; when the step starts another flow or a setup action, say so in its legend row |
| N8 | the rule checker itself failed | Resolve the checker error before anything else |
| N1 | the spec did not load | Fix every spec line reported, in one edit, then re-run |
| N2 | a problem, or a rule other than R-fit, is left | Apply every `try:` line in one batch, then re-run; for a rule without one, `layout_spec.md`, "What to try for a rule" |
| N4 | R-fit, and the smallest text is under the floor | Stop tuning: change the layout once (a document narrower and taller, a slide along the side that fills it first), then split the diagram in the medium asked for, or ask the user ("The tuning budget") |
| N7 | R-fit on a document spec drawn with `--mode slide` | Write a slide spec only if the user asked for a slide ("One diagram as a document and a slide"); otherwise judge it as a document |
| N6 | a slide at 8–10pt whose only open items are `SLIDE TOO SMALL` and R-fit | On the numbers it meets the 8pt exception; use it only when "The 8pt exception" holds in full |
| N5 | any other R-fit | Tune size or width within the budget ("Document R-fit", "The tuning budget"), then change the layout once. Still N5: when the line names the document floor exception (a document with two or more flows, text at or above the floor), deliver under "The document floor exception" if it holds in full; otherwise split or ask |
| N9 | nothing is left for the engine | Export, then check the request list, the steps and the PNG (SKILL.md step 7) |

## Slide text

Every label on the slide — the 10px connector and
secondary labels included — must land at **≥ 10pt**. The pt size `layout.py` and
the export report is what decides; as a planning figure, 10px text reaches 10pt on a
titled canvas of at most **924 × 450** (924 × 504 without a title), and a draft
whose smallest text is F px fits F/10 times that. On a slide `text_scale: auto`
usually enlarges the text about 1.2× to reach 10pt, so slide text ends near the old
size. Aim close to 16:8 (16:9 without a
title) so it fills the slide — but the canvas still hugs its contents; never pad
toward the ratio. Get there by tightening the layout, shortening labels or
splitting the diagram over two slides.

The export prints a note for each slide under 10pt (deliverable only under the 8pt
exception) and a WARNING under 8pt — a slide with that warning is not deliverable. A
slide ready to deliver has no note: all its text is ≥ 10pt; 8–10pt only under the
exception; never under 8pt. Splitting means more slides, one architecture on each;
never several architectures on one slide.

## The 8pt exception

A slide is delivered at 8–10pt only when all of these hold:
the user asked for a slide (a document request never becomes a slide to use it);
tightening, shortening and splitting would each lose something the diagram must
show; its smallest text is ≥ 8pt (10px text: a canvas up to about 1150 × 562 with a
title, 1150 × 629 without); and nothing else is open — in the `layout.py` output the
only problem is `SLIDE TOO SMALL` and the only rule left is R-fit (draft path:
`check_layout.py` prints "Layout OK" and the export prints only its under-10pt
note). Tell the user which slide is under 10pt, its smallest size and why it
couldn't be avoided. For a document the one such delivery is "The document floor
exception" above; there is no other delivery without "Layout OK" and a clean rule list.

## One diagram as a document and a slide

When the same diagram is wanted as a document image *and* a slide, use one spec only
if it passes R-fit in both modes (`--mode document` and `--mode slide`): fitting the
slide limits is not enough, since a slide-size draft is usually too wide for 10px in a
document column ("Document R-fit" above). Otherwise draw a compact slide draft next
to the document one (same grammar and icons, fewer rows or a split) and tell the user.

A document spec run with `--mode slide` shortens nothing and usually misses R-fit. When
the user asked for a slide, write a slide spec (`docs/examples/specs/slides/`; see
`starting_points.md`, "Slide versions") and check it again; when they did not, the
slide run is not the one to clear.
