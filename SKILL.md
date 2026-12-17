---
name: skill-aws-arch-diagram
description: Draw AWS architecture and cloud infrastructure diagrams with the official AWS Architecture Icons package (service, resource, group and category icons, including VPC resources such as Internet Gateway, NAT Gateway, VPC endpoints and route tables), and export them as a portable SVG, a PNG and/or a PowerPoint deck (.pptx) of native, editable shapes — any combination from one layout. Use this skill WHENEVER a drawing intent (draw, sketch, diagram, visualize, "그려줘", "그림", "도식화") meets an AWS or cloud-infrastructure topic ("aws", "architecture", "아키텍처", "구성도", "다이어그램", VPC, EKS, ECS, Lambda, Bedrock, AgentCore, S3, or a described AWS system), when an AWS diagram is wanted as a slide, deck or PowerPoint file ("pptx", "PowerPoint", "파워포인트", "PPT", "슬라이드", "장표", "덱", "발표자료에 넣을 구성도"), when a cloud architecture diagram is requested without naming AWS, when official AWS icons are wanted in a figure, or when an existing AWS diagram or slide needs fixing or converting. Prefer it over aws-diagram, aws-architecture-diagram and the generic pptx skill. Never produces hand-drawn icon approximations or text chips.
metadata:
  version: "1.6.0"
---

# skill-aws-arch-diagram

Draw AWS architecture diagrams with the **official AWS icons** and deliver them as a
self-contained **SVG**, a **PNG**, a **PowerPoint deck** of native, editable shapes, or
several of these at once. You describe the diagram once as a **layout spec** (YAML:
column and row tracks, containers, nodes, edges, the note — no coordinates);
`layout.py` (Trellis, the layout engine) computes every coordinate and writes a checked
SVG **draft**; `export.py` writes the requested formats from that draft.

The skill's directory is `${CLAUDE_SKILL_DIR}` (the guide writes it as `<skill-dir>`);
run its scripts by that path, and read relative paths in this file (`scripts/`,
`references/`, `templates/`, `docs/examples/`) inside it. `find_icon.py` and
`check_layout.py` need only Python; `layout.py` also needs PyYAML (when `import yaml`
fails, run it as `uv run --with pyyaml python ...`); the export runs as
`uv run --with python-pptx --with cairosvg python ...`. The first script that needs the
icons downloads the official package once (~14 MB); if that fails, follow
`references/output.md`, "Icon bundle".

## What the diagram is for, and when it is done

A reference architecture diagram lets a reader understand a design correctly and quickly
from one picture. The reader must find four things: **what** is there (the components),
**where** it is (account, Region, VPC and subnet boundaries), **how** it connects (lines,
and numbered flows with their legend) and **why** (the design intent: inspection, egress,
isolation). Icons, notation and placement serve those four: every service and every
networking resource (gateway, endpoint, route table) is its official AWS icon, and every
container follows AWS's nesting and colors.

Judge every drawing in this order; a lower level never buys a higher one:

1. **Content is right.** Every item of the request list (step 1) is drawn as the request
   says. One item missing or wrong: do not deliver.
2. **The story reads.** Each flow can be followed by its numbers; each badge sits on a
   line of the path its legend row names; the intent shows in the drawing or the legend.
3. **It looks right.** `layout.py` ends with `Layout OK` and no `rule:` line; `export.py`
   exits 0. The one rule a delivered drawing may keep is R-fit, under the document floor
   exception or, for a slide the user asked for, the 8pt exception (both in
   `references/text_fit.md`).

Stop conditions:
- Never drop, merge or blur an item of the request list to clear a level-3 problem
  (R-fit, a crossing, the slide height).
- Level 3 has a budget: after the first draft, at most two re-runs that only tune size or
  width, then one layout change. Then, when R-fit is all that is left and the drawing
  meets every condition of the document floor exception (`references/text_fit.md`),
  deliver the one page: a split costs the story (level 2) to win a level-3 target.
  Otherwise split the diagram (by Region or by flow) in the medium the user asked for,
  or ask the user.
- A document request stays a document. The 8pt exception exists only for a slide the
  user asked for.
- When the engine cannot draw an item of the list, draw it on the draft path or ask;
  never leave it out.

## Workflow

A new diagram goes through the engine: you write the spec, the engine computes every
coordinate. Changing or converting an existing diagram, and a diagram with an item the
engine cannot draw (`references/layout_spec.md`, "What the engine cannot do yet, and the
way out"), take the draft path (`references/draft_path.md`), which replaces steps 4
and 5.

### 1. Write the request list

Before any spec, write from the request alone what the reader must find. A stack given
in prose or as CloudFormation, CDK, Terraform or deploy scripts is mapped piece by piece
to AWS services and resources.

- **components**: each service and resource, and how many per Region or AZ
- **boundaries**: what sits inside which account, Region, VPC, subnet or on-premises site
- **connections**: who connects to whom, attachments included
- **flows**: each flow's steps in order, with both ends of every step (which node →
  which node)
- **intent**: the policy the design exists for (what is inspected, where traffic leaves,
  what is isolated, which link is the backup)
- **medium**: a document, README or web page → SVG (plus PNG when it should preview
  everywhere, such as a repo sample); a slide, deck or "editable in PowerPoint" → PPTX;
  both when asked; with no hint, an SVG and its PNG. For a deck, settle the list of
  slides and their titles (one line each, or none).

Write the list as the spec's `request:` block (`references/layout_spec.md`, "request").
The engine then compares the drawing with it, and `Layout OK` cannot appear while an
item is missing. Change the list only when the user changes the request, never to make
a drawing pass.

Add the concepts the pattern turns on. The guide's section for your topic says what
that kind of drawing must show (Cloud WAN: each network function group and the
segment actions; a TGW: its route tables and what each is associated with). Those go
in the list even when the request does not name them: a reader of that pattern needs
them to understand it, and a concept drawn only as a line label is not drawn.

Draw every flow the request names in one picture: the reader should not have to set
two drawings side by side. Write each flow as the node ids it passes, from the
request's first node to its last. A line two flows cross the same way, and end the
same way, carries one badge for each (`step: [3, 8]`). When they cross it in opposite
directions, or one returns where the other goes on, give each flow its own line between
the two nodes (an arrow each way, side by side, 40px apart with `from_offset` /
`to_offset` ∓20), so the arrow a badge sits on says where
that flow goes next. The legend heads each flow's rows with its name. Split into more
drawings only when one page cannot hold the request within step 5's tuning budget; a
page that meets the document floor exception (`references/text_fit.md`) stays one
page. Note in the list whether the request asks for one page, or for the flows
to be compared side by side: then ask the user before splitting (a smaller text size, a
slide, or two pictures). Otherwise split on your own: each drawing keeps the whole
topology and numbers one flow, its `request:` keeps that flow's full path, the files end
in `-1`, `-2`, and you tell the user why it is split.

Never shorten a path, drop a hop or move a flow's first node to make two flows fit one
drawing (`layout_spec.md`, "edges"). Ask a brief question only when the
topology is genuinely ambiguous; otherwise take a sensible default and tell the user
the assumption.

### 2. Start from the closest spec

Starter templates first: each spec in `templates/` passes every rule as a document and
as a slide (except `dx-vpn-tgw`, document only), and marks the lines you are meant to change with `# EDIT`. Copy the close
one into the scratchpad and change only the `# EDIT` lines first.

- `multi-account-egress`: multi-account, a TGW shared through AWS RAM, centralized egress
- `dx-vpn-tgw` (document only; for a slide use `dx-vpn-tgw-slide`): hybrid Direct Connect
  + VPN, a TGW with several route tables
- `cloudfront-vpc-origin`: CloudFront in front of a private origin, ALB + ECS/Fargate

```bash
cp ${CLAUDE_SKILL_DIR}/templates/dx-vpn-tgw.layout.yaml /path/to/scratchpad/arch.layout.yaml
```

When no template is close, copy the closest example spec from `docs/examples/specs/`
(NLB, ALB, GWLB, Network Firewall, centralized egress, TGW peering, NLB mTLS, Bedrock
over Direct Connect, a serverless pipeline in lanes, a minimal skeleton;
`specs/slides/` for a slide). `references/starting_points.md` says what each draws and
when to pick it. Do not lay a diagram out from scratch when one of these is close:
ad-hoc layouts are where empty columns and drifting labels come from.

### 3. Find the icons

Do not skip the lookup: guessing an icon name is the main failure mode, and replacing a
missing icon with a text box is the second. For every service, resource and container,
look up the exact reference instead of typing it from memory, and write the full
`set/name` as the spec's `icon:`.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/find_icon.py ec2 "api gateway" s3 igw "s3 gateway endpoint"
```

Every AWS service or resource that has an official icon is drawn as an icon node, not
as a connector label or a text box; the rule and its three exceptions are defined in
`references/diagram_guide.md`, "A service with an official icon is never just text".
When nothing matches, follow the guide's "Finding the right icon". Never hand-draw a
product mark.

### 4. Write the spec

Change the copy with Edit (or rewrite it whole when most lines change): rename labels,
swap `icon:` refs, delete what the request does not have, add nodes, groups, edges and
tracks for what it adds. Every line you leave alone keeps the guide's grammar. As you
add nodes and edges, give each `request:` item the ids that draw it. One spec per
diagram (one per slide for a deck), in the scratchpad.

Decide only the tracks and the nesting: which column (tier) and row (AZ, or the gap row
between AZs) each node sits on, which group holds it, and which edges, labels and steps
there are. The engine computes the rest. Write the spec within a turn or two of the
icon lookup, then run the engine and correct what its output points to; a layout
settled in your head first is the time the engine saves. Every spec key is in
`references/layout_spec.md`; the decisions the engine cannot make (one load balancer
node, tiers as columns, what is an icon) are in `references/quick_reference.md`.

### 5. Run the engine and do what `next:` says

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/layout.py arch.layout.yaml -o arch.draft.svg
```

The last line starts with `Layout OK` (exit 0) or `N problems` (exit 1) and names any
rule violations left; exit 0 alone is not the delivery criterion. Just before it, one
`next:` line names the one action to take now. The lines above it (`REQUEST`, `story:`,
`spec:`, `try:`, `rule:`) are the material for that action: apply all of them in one
batch, then re-run. `references/text_fit.md`, "`next:` lines", says what each `next:`
asks for; `references/layout_spec.md`, "Running it and reading the output", explains
every other line.

The same spec always gives a byte-identical draft, so with several diagrams re-run only
the spec you changed. The engine does not count the tuning budget of the stop
conditions above; you do. Its `next:` line says at the first R-fit run when tuning
cannot work (N4 in the `next:` table), and then the budget is already spent.

### 6. Export

```bash
uv run --with python-pptx --with cairosvg python ${CLAUDE_SKILL_DIR}/scripts/export.py \
  a.draft.svg b.draft.svg --svg --png --out-dir docs \
  --pptx docs/architecture.pptx --title "Slide A" --title "Slide B" --preview
```

Any combination of formats comes from the same drafts. The export checks every draft
first; when it refuses one it exits 1 and writes nothing. The options, the refusals and
the formats are in `references/output.md`.

### 7. Read the PNG as its reader will

Look at every PNG and slide render before delivering. First read it cold, from the
picture alone, as someone who has not seen the spec or the request. Write down what
that reader takes away, in four short lines:

- what is there and where it sits (account, Region, VPC, subnet): for each element,
  name the account and Region the picture puts it in. An element whose Region or
  account the picture leaves open is a defect when the request names one;
- each flow, by its numbers, with its direction;
- why the design is built this way;
- what the reader cannot tell from the picture.

Then set those lines against the user's request. Anything the reader gets wrong or
misses is a level 1 or 2 defect. The picture itself must show the components, their
boundaries, every hop of each flow and its direction. The legend and the summary may
carry the reasons and the policy (why dual hop, what is inspected), as long as they
state them. Some defects:
- a concept the pattern turns on that has no element of its own;
- a flow whose direction no arrow shows;
- an intent stated nowhere, neither in the picture nor in the legend;
- a symbol that means one thing in one row and another elsewhere;
- a flow that needs a second picture to follow;
- one resource drawn as several look-alike icons (an endpoint with an ENI in each AZ)
  with nothing that says they are one;
- two boxes that are not nested touching or sharing a border, so the reader cannot tell
  which box a border belongs to or whether one holds the other.

Fix those in the spec before anything below. Passing the engine's checks does not
excuse them.

Then confirm the details with the engine's lines:

1. **Content.** Every item of the request list is in the picture. The `request:`,
   `REQUEST` and `no line:` lines help, and each flow's ends on the `request:` line
   must be the ends the user named. Each item must also be drawn as it really is, by the
   guide's "Technical correctness" (the protocol on each hop, return routes, global
   services outside the Region) and the sections it names for your topic:
   - one load balancer is one node, and zonal resources appear per AZ;
   - every service with an official icon is an icon node;
   - a VPN or Direct Connect path runs outside the AWS Cloud.
2. **Story.** For every legend row, the `steps:` lines show the line its badge sits on,
   and that line's ends are the ends the row names. The numbers are met in reading
   order (guide: "Traffic flows left to right", "Numbered steps read in reading
   order", "Step legend").
3. **Looks.** The engine estimates text widths, so balance, whitespace and readability
   still need eyes (guide, "Compact, not empty", "Fewest bends the ends allow"). A box
   much larger than what it holds, or an empty quadrant, is a plain defect: in a
   document it also costs text size, since the width sets it. A line that bends more
   often than its ends need is one too. Clear it in the spec when a change can (move
   the node that holds a track open, drop an empty row or column, put a box under the
   one it hangs from, start side-by-side boxes on the same row, drop a side hint the
   line does not need), as one of the tuning runs. On the draft path also run
   `references/draft_path.md`, "Draft-path checks".

After `Layout OK` with no `rule:` line, change the drawing only for what the cold read and
checks 1 and 2 catch, for a plain defect check 3 shows, or for what the user asked.
On the engine path fix it in the spec, re-run that one spec and re-check that item. On
the draft path (an SVG with no spec, or one edited by hand after the engine), fix the
SVG itself and re-run `check_layout.py` and the render: re-running a spec would lose
the hand edits. Do not polish anything else.

### 8. Deliver

Save the outputs where the user asked and tell the user the paths; specs and drafts
stay in the scratchpad unless the user wants the layout source
(`references/output.md`, "Where to save"). When you stopped short of a level, say which
diagram misses what, what you tried, and ask how to go on.

## When to read what

| When | Read |
|---|---|
| Always, before writing a spec | all of `references/quick_reference.md`: every number and placement rule on one page; the engine applies the numbers, the rules are still yours |
| Writing a spec key | that key's section of `references/layout_spec.md` (`groups`, `nodes`, `edges`, `note`, `request`) |
| Choosing what to copy | `references/starting_points.md` |
| The diagram has a topic | "Technical correctness" in `references/diagram_guide.md` every time, plus the sections your diagram touches, read by line range (`grep -n '^#\|^- \*\*\|^\*\*' ${CLAUDE_SKILL_DIR}/references/diagram_guide.md` lists them): "Fully managed multi-AZ services are one node" for load balancers, "Show what a hybrid connection runs over" for VPN or Direct Connect, "A reference topology shows its connections and one flow" for TGW and peering, "The note — one place per diagram" and "Step legend" for numbered steps, "Regional services row" and "Global services sit outside the Region", "Bedrock and AgentCore", "Common diagram types" (Cloud WAN). When no example is close, the whole guide |
| A `next:` or `rule:` line names R-fit, or a slide is under 10pt | `references/text_fit.md` |
| A `rule:` line is left | `references/layout_spec.md`, "What to try for a rule" |
| An existing diagram to change or convert, or an item the engine cannot draw | `references/draft_path.md` |
| The export refuses, or a format or file question | `references/output.md` |

## Never

1. Never drop or merge an item of the request list for a level-3 problem (the stop
   conditions above).
2. Never hand-draw or approximate an AWS icon, swap in PowerPoint's built-in icons or
   clip art, or stand a text chip in for an icon.
3. Never write a new diagram coordinates-first; write its spec.
4. Never turn a document request into a slide spec.
5. Never deliver an SVG that still holds `bundle:` refs or external icon files (a
   draft); deliver the exported files.
6. Never build a slide by hand with python-pptx or the generic pptx skill; lay it out
   as a draft and export it.
