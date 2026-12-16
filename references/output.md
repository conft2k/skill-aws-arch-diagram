# Output: export options, formats, where to save, the files of the skill

SKILL.md step 6 has the export command. Read this when the export refuses a draft, when
a format question comes up, or when the icon bundle is missing or out of date.

## Export options

- `--svg` writes `<out-dir>/<name>.svg` per draft with every icon inlined as base64, so
  it renders standalone anywhere; `--png` renders it to `<name>.png` (`--png-width`,
  default 2000). `<name>` only drops `.draft` and `.svg`, so drafts sharing a name
  (`docs/arch.draft.svg` and `slides/arch.draft.svg`, or `arch.draft.svg` and `arch.svg`)
  would write the same file; the export refuses that — and any output that would
  overwrite a draft or a `--preview` PNG — before writing anything (status 1). Names that
  differ only in case (`Arch.svg`, `arch.svg`) count as the same file, as they are on
  macOS and Windows. Rename a draft or the deck, or use a separate `--out-dir`.
- `--pptx DECK` writes one 16:9 deck, one slide per draft in order, `--title` once per
  slide; `--font` / `--ea-font` change the Latin / Korean typeface (default Arial /
  Malgun Gothic). `--preview` renders each slide back to `DECK-1.png`, `DECK-2.png`, ...
  from what the .pptx actually contains (not PowerPoint: text uses the installed Korean
  font, so widths differ a little; if PowerPoint or LibreOffice is available, also open
  the deck there).
- Every draft is checked before anything is written: unknown `bundle:` refs, an
  `<image>` pointing at an external file, an AWS Cloud badge without the logo, a rounded
  group container, or anything outside the draft subset (`<path>`, scale/rotate
  transforms, `style=`, text halos). The export exits with status 1, writes nothing and
  lists the offending elements; fix them and re-run until it exits 0.
- For each slide under 10pt it prints a note, and under 8pt a WARNING: what each means
  for delivery is in `text_fit.md`, "Slide text".

The single-format scripts behind it also run on their own: `embed.py draft.svg out.svg`,
`svg2pptx.py drafts... -o deck.pptx [--title ...]`, `render_pptx.py deck.pptx preview`.

## Output format

- **SVG**: one self-contained file per diagram, every icon inlined as base64.
- **PNG**: rendered from that SVG, 2000px wide by default.
- **PPTX**: 16:9, one architecture per slide. The diagram on each slide is one group
  named "Architecture diagram" — it moves and scales as a unit, and ungrouping it gives
  the individual shapes. Containers, connectors and labels are PowerPoint shapes; icons
  are pictures carrying the official SVG (PowerPoint 2016+/Microsoft 365 draw the vector
  and can "Convert to Shape"; older viewers show the embedded PNG fallback), each named
  after its icon (`Amazon-EC2`, ...). Tell the user which fonts the deck uses (default
  Arial + Malgun Gothic).
  One architecture per slide: don't cram several onto one — more slides if needed
  (`text_fit.md`, "Slide text").
- Bilingual (Korean/English) labels are expected and fine for FSI/customer diagrams.
- Always deliver the exported files. An SVG that references external icon files or
  `bundle:` refs (a draft) won't render for the user.
- Don't build a slide with python-pptx by hand or with the generic pptx skill — lay it
  out as a draft and export it, so the layout check and the exact group styles apply.

## Where to save

Save the outputs where the user asked (in a repo, usually next to the docs that
reference them, e.g. `docs/architecture.svg`, `docs/architecture.pptx`). When a diagram
is a sample or reference for a repo, save the PNG next to the SVG and the slide renders
next to the deck (`--preview`), since a PNG previews everywhere. Keep specs and drafts in
the scratchpad unless the user wants the layout source too, and tell the user the paths.
If the user asked for an editable web page, wrap the exported SVG in a minimal HTML
file.

## Icon bundle

The AWS icons are not shipped with the skill. The first script that needs them
downloads the pinned official package from AWS (~14 MB, SHA-256 checked) and builds
`assets/icons.json`; this takes a few seconds once. If the download fails (no network),
tell the user to download the zip from the URL in the error and run
`python3 ${CLAUDE_SKILL_DIR}/scripts/fetch_icons.py --zip <zip>`. If it fails only
inside the session (sandboxed network or writes), ask the user to run
`python3 ${CLAUDE_SKILL_DIR}/scripts/fetch_icons.py` once in their own shell.

All icons live inside a single bundle, `assets/icons.json` (not a folder of files; built from
the official package on first use).

## Files

All 857 icons are packed into one JSON bundle (keeps the skill's file count low):

- `assets/icons.json` — the icon bundle, not in the repository: `scripts/fetch_icons.py`
  downloads the AWS Architecture Icons package released 2026-07-31
  (`Icon-package_07312026`, pinned by URL and SHA-256) and builds it on first use.
  SVGs stored as text.
  Sets: `service` (303), `resource` (513), `group` (15), `category` (26).
- `references/layout_spec.md` — the layout spec format on one page: keys, CLI output, common patterns, what the engine cannot do yet and the way out.
- `references/quick_reference.md` — every number and rule for drawing on one page (read this first).
- `references/diagram_guide.md` — conventions, colors, VPC resources, the draft subset and skeleton, with the reasoning and edge cases (read the sections your diagram touches).
- `references/starting_points.md` — the starter templates and example specs to copy, with what each draws.
- `references/text_fit.md` — R-fit in a document and on a slide, the tuning budget, the 8pt exception, and what each `next:` line means.
- `references/draft_path.md` — writing or editing the SVG draft by hand (an existing diagram, a conversion, what the engine cannot express).
- `references/output.md` — this file.
- `scripts/layout.py` — Trellis, the layout engine: spec (`<name>.layout.yaml`) → checked draft SVG, with `spec:` / `try:` lines under each remaining problem and a last line that names any remaining rule violations after "Layout OK" or the problem count (`--explain` prints what set each track). Its modules: `layout_spec.py` (load and validate a spec; `python3 scripts/layout_spec.py x.layout.yaml` checks one alone), `layout_solve.py` (track and container geometry), `layout_route.py` (edges, labels, badges), `layout_note.py` (the note), `layout_model.py` (data model and module contract), `layout_const.py` (numbers and group styles).
- `scripts/find_icon.py` — fuzzy lookup → `set/name` reference (with AWS abbreviation aliases).
- `scripts/check_layout.py` — flag lines over labels/icons, overlapping or too-close labels, text under 12px, short arrowheads, trunks hugging a border, connectors off the canvas or detouring out of the box both their ends are in, titles off their header row, CIDRs off their line, circled-digit legends, services written as connector labels. A problem with a computed correction carries a `fix:` line under it; `--fix` applies the deterministic ones to the draft in place; the last line is `N problems (M auto-fixable with --fix)` or "Layout OK".
- `scripts/export.py` — check drafts and write any of SVG, PNG and PPTX in one step.
- `scripts/embed.py` — inline `bundle:set/name` hrefs as base64 for a portable SVG; `--unembed` turns an exported SVG (an example) back into a draft.
- `scripts/svg2pptx.py` — convert drafts into a deck of native PowerPoint shapes.
- `scripts/render_pptx.py` — render each slide of a deck to PNG for the visual check.
- `scripts/fetch_icons.py` — download the pinned official package and build `icons.json`
  (`--force` rebuilds, `--zip` builds from a zip downloaded by hand).
- `scripts/build_bundle.py` — pack an extracted package into `icons.json` (called by
  `fetch_icons.py`).
- `scripts/macos_cairo.py` — imported before cairosvg so it finds Homebrew's cairo on
  Apple Silicon without shell setup.
- `scripts/outfile.py` — how the export scripts (export, embed, svg2pptx, render_pptx)
  write: every result is built in memory and every output path checked first, so a failed
  run writes nothing and keeps the files already there; an output that is the input
  itself, or one a plain `open()` could not write (a read-only file, a new file in a
  read-only folder), is refused. The files are then written with a plain `open()`, so
  umask, mode, links and names behave as for any other write.
- `templates/` — starter specs (multi-account egress, DX + VPN + TGW with two route tables as a document spec and a `-slide` twin, CloudFront VPC origin → internal ALB → ECS) that pass every rule as a document and as a slide, except the `-slide` twin, which is slide-only; lines to change are marked `# EDIT`
- `docs/examples/` — checked NLB, ALB, GWLB, TGW, Network Firewall, centralized egress, NLB mTLS and Bedrock-over-DX reference layouts and the serverless order pipeline in lanes
  (exported SVGs with inlined icons + PNG; copy them as drafts on the draft path); `specs/`
  has the layout spec that regenerates each of them and the skeleton (copy one in SKILL.md step 2);
  `slides/` has slide-size versions of five of them, the deck made from those and a
  render of each slide.

## Updating the icon set

AWS publishes a new package a few times a year at
https://aws.amazon.com/architecture/icons/. To pick it up:

1. Copy the new "Icon package" zip link from the page, download it, and take its
   `sha256sum`.
2. Set `PACKAGE`, `URL` and `SHA256` in `scripts/fetch_icons.py`, then run
   `python3 ${CLAUDE_SKILL_DIR}/scripts/fetch_icons.py`.
3. Check the printed set counts, re-check the group colors in the guide against the
   new group SVGs and the "Groups" slide of the PPTx toolkit (download it from the same
   page; unzip the .pptx and grep `srgbClr`/`prstDash` in `ppt/slides/slide*.xml` —
   it is the only source for groups without an icon, e.g. Availability Zone), and
   update the package date and counts in this file (the counts live only here).

Services dropped from a new package disappear from the bundle; drafts that use them stop
resolving, so redraw those nodes with the successor service's icon.
