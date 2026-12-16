# The draft path

For changing or converting an existing diagram, and for a layout the engine cannot
express: write the SVG draft yourself, made exact by `check_layout.py`. It replaces steps
4 and 5 of SKILL.md's workflow; steps 1–3 and 6–8 stay. A draft `layout.py` generated and you then edited is on
this path too.

1. **Copy the example into the scratchpad now**, as `<name>.draft.svg`, with its
   inlined icons turned back into `bundle:` refs. The examples are exported files: each
   `<image>` carries a base64 icon of several KB before its `x`/`y`, which the Read tool
   cuts off, so read only the copy (about 10 KB):

   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/embed.py --unembed \
     ${CLAUDE_SKILL_DIR}/docs/examples/nfw-reference-architecture.svg /path/to/scratchpad/arch.draft.svg
   ```

   Never Read the exported example itself; read the copy. (For an existing diagram, the
   user's draft or its `--unembed` copy is the starting point.)
2. **Change the copy with Edit**: rename labels, swap `bundle:` refs, delete what the
   request doesn't have, duplicate a node or a container block for what it adds, move
   columns and rows. The copy already satisfies the guide, so every line you leave alone
   stays correct. Write a new file only for a topology none of the examples resembles,
   and then copy the skeleton the same way.
3. **Rough grid, then write.** Decide only the columns (x) and rows (y), reusing the
   example's, and put the nodes on them. Each turn decides one batch of edits and a
   handful of coordinates; clearances, label and mask positions, line endpoints and
   container sizes come from `check_layout.py`'s `fix:` lines and the render. The first
   edit batch follows within one or two turns of reading the copy, the quick reference
   and the icon lookup.
4. **Fix in batches.** Run `check_layout.py --fix`, apply every `fix:` line it prints in
   one batch of Edit calls, and run it again, until "Layout OK"; then look at the PNG.

Reference each icon with the **`bundle:` scheme** in the `href` — this is how the
export finds it:

```xml
<image href="bundle:service/AWS-Lambda"   x="200" y="200" width="48" height="48"/>
<image href="bundle:group/AWS-Cloud-logo_32" x="20" y="20" width="32" height="32"/>
<image href="bundle:resource/Amazon-VPC_Endpoints" x="482" y="331" width="48" height="48"/>
```

Use only the elements of the draft subset (guide: "Composing the layout SVG"), whatever
formats are wanted: `rect`, `image`, one-line `text`, `line`, `polyline fill="none"`,
`circle`, `g transform="translate(...)"`, and arrow markers in `defs`. Presentation
attributes only (no `style=`/`class=`), `#RRGGBB` colors, no `<path>` outside markers,
and no text halos — mask a label with a white rect instead.

Run the layout check on each draft with `--fix`:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/check_layout.py --fix name.draft.svg
```

`--fix` corrects the deterministic problems in the draft in place (font sizes, title and
CIDR line positions, mask sizes and the like) and prints what is left. Under each
remaining problem a `  fix: ...` line gives the computed correction — the coordinate to
move to, the width to grow to. Apply it exactly as given: it is already measured
against everything around it, so take the number rather than working it out again. A
problem without a `fix:` line is a layout decision; make it on the rough grid. The last
line is `N problems (M auto-fixable with --fix)` or "Layout OK". Apply all the fixes of
one run as one batch of Edit calls, re-run, and repeat until "Layout OK".

It flags a connector or container border crossing a label, icon or badge, labels
overlapping each other or an icon, text under 10px, an arrowhead on a stub under
20px, a trunk squeezed against a container border, a container CIDR not on its own line under the title, and circled-digit step legends — the defects that otherwise
only show up in a render. Masked crossings (IGW/VGW on the VPC border) are allowed.

It checks the draft's own px sizes, not the size a reader gets. For a draft delivered as
a document image, compute `smallest font-size × min(1, 1200 / canvas width)`: it must be
≥ 10 (the R-fit target `layout.py` applies on the spec path). Below that, narrow the
draft or enlarge its text, and run the check again. A slide's size is reported by the
export.

## What you draw yourself

The engine draws containers, icons, masks and connectors from the spec; on the draft
path you draw them yourself, with the numbers of `quick_reference.md` and the rules of
`diagram_guide.md`. The decisions behind them are yours on both paths.

A draft that `layout.py` generated and you then edited by hand is the source from that
first edit on (`layout_spec.md`, "the way out"): finish it with `check_layout.py --fix`
and do not regenerate it from the spec.

## Draft-path checks

On the spec path the engine draws these and `check_layout.py` enforces them. On the
draft path, check them on the PNG as well, after SKILL.md step 7's three checks:

- [ ] Every arrowhead sits on a segment ≥ 20px long (~48px in a document), and a trunk
      that joins or forks per-AZ lines keeps ≥ 12px (~28px in a document) from the
      boxes it passes (widen the corridor, not the canvas on a slide).
- [ ] Every CIDR that is shown is its own #232F3E line in the secondary text size right
      under its container title — not on the title line and not a caption inside the
      box — and nested boxes start below it (12px and 46px below the container's top
      at `text_scale` 1).
- [ ] Group containers are square-cornered, in the official colors and dash styles.
- [ ] `check_layout.py` prints "Layout OK" and a document image passes the 1200px
      column check above. `export.py` exits 0.
