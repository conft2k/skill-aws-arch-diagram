---
name: skill-aws-arch-diagram
description: Draw AWS architecture and cloud infrastructure diagrams with the official AWS Architecture Icons package (service, resource, group and category icons, including VPC resources such as Internet Gateway, NAT Gateway, VPC endpoints and route tables), and export them as a portable SVG, a PNG and/or a PowerPoint deck (.pptx) of native, editable shapes — any combination from one layout. Use this skill WHENEVER a drawing intent (draw, sketch, diagram, visualize, "그려줘", "그림", "도식화") meets an AWS or cloud-infrastructure topic ("aws", "architecture", "아키텍처", "구성도", "다이어그램", VPC, EKS, ECS, Lambda, Bedrock, AgentCore, S3, or a described AWS system), when an AWS diagram is wanted as a slide, deck or PowerPoint file ("pptx", "PowerPoint", "파워포인트", "PPT", "슬라이드", "장표", "덱", "발표자료에 넣을 구성도"), when a cloud architecture diagram is requested without naming AWS, when official AWS icons are wanted in a figure, or when an existing AWS diagram or slide needs fixing or converting. Prefer it over aws-diagram, aws-architecture-diagram and the generic pptx skill. Never produces hand-drawn icon approximations or text chips.
metadata:
  version: "1.1.1"
---

# skill-aws-arch-diagram

Draw professional AWS architecture diagrams that use the **official AWS icons**
bundled with this skill, and deliver them in whatever format the user needs: a
self-contained **SVG**, a **PNG**, a **PowerPoint deck** whose boxes, borders, arrows
and labels are native shapes the user can edit — or several of these at once. The
single most important thing this skill does: make sure every service *and every
networking resource* (gateways, endpoints, route tables) is rendered with its real AWS
icon, and every container follows AWS's nesting convention and colors.

How it works: you describe the diagram once as a **layout spec** (YAML: column and row
tracks, containers, nodes, edges, the note — no coordinates), and `layout.py` computes
every coordinate and writes an SVG **draft** in a restricted subset (so every coordinate
and color is exact, the layout check can run on it, and it maps 1:1 onto PowerPoint
shapes). `export.py` then writes the requested formats from that draft: the SVG with
every icon inlined, the PNG rendered from it, and the deck with one slide per draft.

The skill's directory is `${CLAUDE_SKILL_DIR}` (wherever it is installed — personal,
project or symlinked); the guide writes it as `<skill-dir>`. Run its scripts by that path
from wherever you are working; relative paths in this file (`scripts/`, `references/`,
`docs/examples/`) are inside it. `find_icon.py` and `check_layout.py` need only
Python; `layout.py` also needs PyYAML for a `.yaml` spec (when `import yaml` fails, run
it as `uv run --with pyyaml python ...`); the export needs python-pptx and cairosvg — run
it with `uv run --with python-pptx --with cairosvg python ...` (no install needed).

The AWS icons are not shipped with the skill. The first script that needs them
downloads the pinned official package from AWS (~14 MB, SHA-256 checked) and builds
`assets/icons.json`; this takes a few seconds once. If the download fails (no network),
tell the user to download the zip from the URL in the error and run
`python3 ${CLAUDE_SKILL_DIR}/scripts/fetch_icons.py --zip <zip>`. If it fails only
inside the session (sandboxed network or writes), ask the user to run
`python3 ${CLAUDE_SKILL_DIR}/scripts/fetch_icons.py` once in their own shell.

## When to use

Any request that pairs a **drawing intent** with an **AWS / cloud-infra topic**. Examples:
- "AWS 아키텍처 그려줘" / "draw the architecture for this system on AWS"
- "이 구성을 다이어그램으로 만들어줘" (about an AWS stack)
- "diagram the VPC / EKS / serverless / AgentCore setup"
- "AWS 아키텍처를 PPT 장표로 만들어줘" / "이 구성도를 파워포인트에서 편집할 수 있게"
- "README에 넣을 SVG랑 발표용 pptx 둘 다"
- Fixing, restyling or converting an existing AWS diagram or slide.
- Any figure or slide that should contain official AWS icons.

If the request is purely conceptual (no drawing) or not AWS-related, this skill
doesn't apply.

**Pick the formats** from the request: a document, README or web page → SVG (plus PNG
when it should preview everywhere, e.g. a repo sample); a slide, deck or "editable in
PowerPoint" → PPTX; both when asked. With no hint, deliver an SVG and its PNG.

## Workflow

Follow these steps in order. Don't skip the icon lookup — guessing names is the
main failure mode, and replacing a missing icon with a text box is the second.

A new diagram goes through Trellis, the layout engine: you write the spec, the engine computes
every coordinate. Changing or converting an existing diagram, and a layout the engine
cannot express (`references/layout_spec.md`, "What the engine cannot do yet"), take
[the draft path](#the-draft-path) instead from step 2 on.

### 1. Understand the architecture
Extract the components, their AWS services, and the flow (who calls what, what's
public vs private, what's on-prem). If the user gave a stack in prose or an existing
system (CloudFormation, CDK, Terraform, deploy scripts), map each piece to an AWS
service or resource. Ask a brief clarifying question only if the topology is genuinely
ambiguous; otherwise proceed with a sensible default and note assumptions. For a deck,
settle the slide titles (one line each, or none) and the list of slides.

### 2. Copy the closest starter template or example spec
**Starter templates first.** `templates/` holds small specs that pass every rule
(`Layout OK`, no `rule:` line) as a document *and* as a slide, titled or not — from the
same file; `dx-vpn-tgw` also ships a slide-only `-slide` twin, which draws a cleaner slide than
the document spec does (each route table on its own column, larger text); each line you are meant to change is marked `# EDIT`, and the comments say
which keys keep it passing. When one is close to the request, copy it and change only
the `EDIT` lines first:

```bash
cp ${CLAUDE_SKILL_DIR}/templates/dx-vpn-tgw.layout.yaml /path/to/scratchpad/arch.layout.yaml
```

| Template (`templates/`) | What it draws | Pick it for |
|---|---|---|
| `multi-account-egress.layout.yaml` | AWS Cloud > Organization > accounts > a Region box in each: two workload accounts' App VPCs attached to a TGW shared from the Network account, egress through its Egress VPC (TGW ENI → NAT → IGW → Internet), 4 steps | multi-account, shared TGW (AWS RAM), centralized egress per account |
| `dx-vpn-tgw.layout.yaml` (document) + `dx-vpn-tgw-slide.layout.yaml` (slide) | on-premises → Direct Connect (transit VIF) → DX gateway, and CGW → Internet → Site-to-Site VPN (outside the Cloud, in the Direct Connect column) as the backup, into one TGW with two route tables (sub-captions say which attachments each is associated with and which propagate) and two VPCs with private subnets | hybrid DX + VPN, a TGW with several route tables |
| `cloudfront-vpc-origin.layout.yaml` | Users → CloudFront (VPC origin) → internal ALB in private subnets → an ECS service of one task per AZ; the IGW a VPC origin requires on the VPC border with no line, 3 steps | CloudFront in front of a private origin, ALB + ECS/Fargate |

Otherwise copy the closest example spec.
`docs/examples/` holds finished, checked document-size layouts (`*.svg`, each with its
`*.png`), and `docs/examples/specs/` the spec that regenerates each one; for a slide,
`docs/examples/specs/slides/` holds the `mode: slide` specs of `docs/examples/slides/`
(each fits 1108 × 540 at 10pt). Pick the one whose topology is closest to the request
and **copy its spec into the scratchpad now**:

```bash
cp ${CLAUDE_SKILL_DIR}/docs/examples/specs/nfw-reference-architecture.layout.yaml /path/to/scratchpad/arch.layout.yaml
```

| Example (`docs/examples/`) | Spec (`specs/`) | What it draws | Pick it for |
|---|---|---|---|
| `nlb-reference-architecture.svg` | `nlb-reference-architecture.layout.yaml` | Users → IGW → one internet-facing NLB (TLS) → ASG of EC2 across 2 AZs, NAT gateway per AZ, Route 53 in the global strip, ACM · CloudWatch · S3 row, one-line note panel | one internet-facing load balancer in one VPC; the plainest VPC layout |
| `alb-reference-architecture.svg` | `alb-reference-architecture.layout.yaml` | 3-tier: ALB → ASG of EC2 → RDS primary/standby (Multi-AZ), AWS WAF, ACM, CloudWatch, S3 logs row, Route 53 | web app with a DB tier, WAF, regional services |
| `gwlb-reference-architecture.svg` | `gwlb-reference-architecture.layout.yaml` | distributed inspection: Application VPC (GWLBe per AZ, app subnets) beside a Security VPC (one GWLB, appliance ASG), steps 1–4 in a bottom panel | GWLB or appliances, ingress routing, a path that detours off the main line |
| `nfw-reference-architecture.svg` | `nfw-reference-architecture.layout.yaml` | centralized inspection: spoke VPCs A · B → TGW (Spoke RT, Firewall RT) → Inspection VPC (TGW ENI, firewall endpoint, NAT per AZ, IGW), routes as sub-captions, 5 steps | Network Firewall, centralized egress, any route-heavy TGW diagram |
| `centralized-egress.svg` | `centralized-egress.layout.yaml` | centralized egress: two identical App VPCs (App subnet EC2 → TGW ENI per AZ, no IGW) → TGW with Spoke RT beside the spoke attachments and Firewall RT beside the Security VPC attachment (appliance mode) → Security VPC (TGW ENI → firewall endpoint → NAT per AZ, one AWS Network Firewall, IGW) → Internet, 6 steps | centralized egress or inspection with the spoke VPCs drawn to the subnet, identical VPCs drawn identically, TGW route tables tied to the attachments they are associated with |
| `tgw-reference-architecture.svg` | `tgw-reference-architecture.layout.yaml` | on-premises CGW → Internet → Site-to-Site VPN → TGW A with four VPCs as single icons, TGW peering (the peering connection icon in the gap between the Regions) to TGW B, attachment types labeled once, a route-table node per TGW, one 4-step flow on the attachment lines | TGW hub and spoke, TGW peering, multi-Region, Site-to-Site VPN |
| `nlb-mtls-reference-architecture.svg` | `nlb-mtls-reference-architecture.layout.yaml` | client → IGW → NLB forking to one EC2 per AZ, security groups, ELB trust store fed from S3, ACM, subnet CIDRs, steps in a left legend pane | mTLS or trust stores, security groups, landscape figure, fork instead of a target-group box |
| `bedrock-dx-reference-architecture.svg` | `bedrock-dx-reference-architecture.layout.yaml` | on-premises Claude Code → Direct Connect (private VIF) → DX gateway → VGW → interface endpoints (bedrock-runtime, bedrock, sts) and Resolver inbound in a 2-AZ VPC, a second-Region VPC, Bedrock global cross-Region inference, 8 steps in a wide left pane | Direct Connect, hybrid DNS, interface endpoints / PrivateLink, private Bedrock access |
| `serverless-order-pipeline.svg` | `serverless-order-pipeline.layout.yaml` | a serverless event pipeline of 29 nodes (32 icons) folded into lanes: request lane (Users → CloudFront + WAF → API Gateway + Cognito → Lambda → DynamoDB → Streams → Pipes → event bus, CloudFront's default behavior to an S3 static web origin with OAC), the bus wrapping back left to a rule that feeds an analytics lane (SQS → Lambda → Firehose → S3) and a fulfillment lane (Step Functions → Lambda · SNS → Lambda → SES) above a 2-AZ VPC (Lambda per AZ → RDS Proxy with IAM auth → Aurora writer/readers, Secrets Manager endpoints), Cognito · CloudWatch · X-Ray · Secrets Manager on the top row, 9 steps in a bottom panel | serverless, event-driven or any pipeline of more than ~8 nodes in one row (fold it into lanes instead of one long row), VPC-attached Lambda, RDS Proxy |
| `../example.svg` | `example.layout.yaml` | the minimal skeleton: one VPC, 2 AZs, ALB, ASG of two EC2, IGW (slide spacing) | a topology none of the above resembles |

The examples are reference figures, not starters: most document examples miss R-fit in a
760px column as they are (alb 9.2px, nfw 8.3px, centralized-egress 5.1px) and need
`text_scale` or a narrower layout first (step 6, "Document R-fit").

`slides/` holds slide-size versions of the NLB, ALB, GWLB, NFW and TGW examples
(`slides/*.svg`, ≤ 1107 × 540, text ≥ 10pt on a titled slide), the deck made from them (`reference-architectures.pptx`) and a render of each
slide (`slides/*.png`). For a deck start from the `slides/` version: copy its spec from
`docs/examples/specs/slides/` (the `mode: slide` specs above), or take the draft path from
the `slides/` SVG.

### 3. Read the spec reference, the quick reference, then your topic in the guide
Read `references/layout_spec.md`: every spec key, the CLI output, the common patterns and
what the engine cannot do yet, on one page. Then read `references/quick_reference.md`:
every number and rule needed to draw (group colors, dashes and badge refs, header offsets,
spacing, IGW/VGW placement and masks, text sizes, connectors, step badges, where the note
goes, canvas limits) on one page; the engine applies the numbers, the rules are still
yours. Then read from `references/diagram_guide.md` only the sections your diagram
touches, plus "Technical correctness" every time. List the sections with
`grep -n '^#\|^- \*\*\|^\*\*' ${CLAUDE_SKILL_DIR}/references/diagram_guide.md`
and read them by line range — e.g. "Fully managed multi-AZ services are one node" for
load balancers, "Show what a hybrid connection runs over" for VPN or Direct Connect,
"A reference topology shows its connections and one flow" for TGW and peering, "The
note — one place per diagram" and "Step legend" for numbered steps, "Regional services
row" and "Global services sit outside the Region" for services outside the VPC,
"Bedrock and AgentCore", "Common diagram types". When no example is close to the
request, read the whole guide.

### 4. Find the exact icons
All icons live inside a single bundle, `assets/icons.json` (not a folder of files; built from
the official package on first use).
For every service, resource and container, look up its exact reference — do not type
it from memory:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/find_icon.py ec2 "api gateway" s3 igw "s3 gateway endpoint"
```

It prints ranked `set/name` references (e.g. `service/AWS-Lambda`, `group/AWS-Cloud-logo_32`,
`resource/Amazon-VPC_Internet-Gateway`). Common
abbreviations and names are aliased (alb, ecs, s3, vpc, igw, nat, vpce, eice, rtb, tgw attachment,
dx, dxgw, vpn/s2s, ram, sso, ecs task, aurora writer, on-prem, users, and Korean words such as
사용자, 온프레미스, 데이터센터, 전용선), each word of a longer query too (`"s3 bucket"`); a query
with no match prints the closest names, and one with no icon of its own (`az`, `sg`,
`vpc origin`) says what to draw instead. List a whole
set with `--list resource`. Sets available: `service` (303), `resource` (513),
`group` (15), `category` (26). Write the full `set/name` ref as the spec's `icon:` (an
abbreviation there works only when it scores 95 alone; container badges come from the
group `type`).

Bedrock is `service/Amazon-Bedrock` and AgentCore is `service/Amazon-Bedrock-AgentCore`.
AgentCore *components* (Runtime, Gateway, Memory, Identity, ...) have no official icon
yet — see the guide's "Bedrock and AgentCore" for how to draw them.

**Every AWS service or resource in the diagram that has an official icon is drawn as
that icon** — including the ones that are easy to leave as a connector label or a text
box: Site-to-Site VPN, Direct Connect, PrivateLink, VPC peering, TGW peering, Transit Gateway, Global
Accelerator, CloudFront, WAF, NAT gateway, endpoints, route tables. Run `find_icon.py`
on every service or resource you are about to write as text; if it returns a score-95
`service/` or `resource/` hit, it becomes a node with its icon. Connector labels carry
only protocols, ports and verbs ("IPsec", "HTTPS :443", "GENEVE :6081", "read/write").
Three exceptions: a service already shown by another node (the GWLBe *is* the
PrivateLink endpoint — drop "PrivateLink" from the label rather than adding a second
icon); a connection type with no icon in the bundle stays a label; and a subnet route
table shown only by its routes (the sub-caption of that subnet's node) needs no node —
the icon is required when the table itself is drawn. A TGW peering
is the peering connection icon (`resource/Amazon-VPC_Peering-Connection`) on the
TGW–TGW line, as in the AWS docs — across Regions, in the gap between the Region boxes.
`check_layout.py` flags connector labels that name a service with an icon (and the spec
loader rejects them).

If nothing in `service` matches, search `resource` before concluding there is no
icon — gateways, endpoints, instances, tables and buckets are resources. An icon filed
under another service still counts when it is the package's only icon for the thing
(route tables are `resource/Amazon-Route-53_Route-Table`). Only if neither set has it,
use the closest **category** icon or a plain labeled rounded rect, and say so to the
user. Never hand-draw a fake product mark.

### 5. Write the spec
Change the copied spec with Edit (or rewrite it whole when most lines change): rename labels, swap `icon:` refs, delete what the
request doesn't have, add nodes, groups and edges for what it adds, add or drop
tracks. The copy already follows the guide's grammar, so every line you leave alone stays
correct in what it shows; it does not guarantee the text size: only a template passes
R-fit as copied, and any label, column or note row you add widens the canvas (see
"Document R-fit" in step 6). One spec per diagram (one per slide for a deck) in the scratchpad.

**Decide only the tracks and the nesting**: which column (tier) and row (AZ, or the gap
row between AZs) each node sits on, which group holds it, and which edges, labels and
steps there are. The engine computes every coordinate — clearances, label and mask
positions, line routes, container sizes, the note's place. Write the spec straight away,
within a turn or two of reading the references and the icon lookup, then run the engine
and correct what its output points to; a layout settled in your head first is the time
the engine saves. Follow the [Diagram rules](#diagram-rules): the engine draws them,
the decisions behind them (one LB node, tiers as columns, what is an icon) are yours.

### 6. Run the engine until "Layout OK" with no rule violations

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/layout.py arch.layout.yaml -o arch.draft.svg
```

It validates the spec (every problem at once, each with its spec location), solves the
layout, routes the edges, places the note, and runs `check_layout.py` in process with up
to five feedback rounds of its own. Then it prints a summary (canvas, the pt size 12px
text gets on a slide, the note's place, the icons, warnings) and each remaining problem
with a `spec:` line (the spec items behind it) and a `try:` line (the spec change to
make). It also prints `rule:` lines for the written draft. The last line starts with
`Layout OK` (exit 0) or `N problems` (exit 1), and names any rule violations still left;
exit 0 alone is not the delivery criterion.
`references/layout_spec.md`, "Running it and reading the output", explains every line.
Change the spec as the `try:` lines say, all problems in one batch, and re-run until
"Layout OK" **and no rule violations remain** — the delivery criterion, with one
exception: the 8pt exception for a slide (Diagram rules, "Slide text is 10pt or larger"). For R-fit, resolve the text-size issue:
adjust `text_scale`, shorten labels, rearrange tracks or split the diagram. If a document
spec was run with `--mode slide`, write a slide spec (see `docs/examples/specs/slides/`)
and check it again. Resolve a `rule: checker error` before delivering.
The loop has an end: see "When to stop re-running" at the end of this step.
Read the `warning:` lines too. On the spec path ignore `fix:` lines — they
are draft coordinates. When no spec key clears a problem, use the escape hatches in that
reference ("the way out"); its last one is editing the generated draft by hand, and from
that first edit on the draft is the source — finish it with `check_layout.py --fix`
(see [the draft path](#the-draft-path)) and do not regenerate it from the spec.

For a remaining rule, use its named owners to find the spec items and try these existing
keys ([syntax and constraints](references/layout_spec.md#edges)). Check the PNG after
the rules pass; moving a label must keep it visibly attached to its own flow.

| Rule left | What to try in the spec |
|---|---|
| R-flow F1: flows overlap | Separate ports with `from_offset` / `to_offset`; change `shape` or `bend_x` / `bend_y`. Use `trunk: true` only for instances of one flow meant to merge. |
| R-flow F2: flows align across a short gap | Change the end sides or offsets, or separate tracks with `min_gap_before`. |
| R-flow F3: crossing reads as a junction | Move a bend with `bend_x` / `bend_y`, change `shape`, or move the nodes to other tracks so the crossing clears bends and end icons. |
| R-flow F4: arrowhead target is ambiguous | Check `e:` names the intended node/group; adjust `from_side` / `to_side`, offsets or tracks. If using `points`, correct the endpoint too. |
| R-flow F5: label/badge belongs to another line | Try `label_at: above` / `right` and `step_at: start` / `end` / `stem` / `branch`; separate nearby routes or tracks. A point placement must still read beside its own line. |
| R-label L1: label is on the wrong side | Use `label_at: above` for a horizontal piece or `right` for a vertical one; make room with `min_gap_before` or container padding. |
| R-label L2: badges and legend disagree | Match `step` / `steps` / `step_each` to `note.steps`, with one note row per step number. |
| R-twin TWR: twins' rows in another order | Reorder `rows:` as the `try:` says, so each box lists the same subnets top to bottom; when the boxes share rows, change the `at` row of the nodes it names instead. |
| R-rt RT1–RT5: table association is unclear | Check `for:` / `via:`; move the table's `at` tracks or `dx` / `dy` beside its associated lines/subnets, within their bracket and clear of other flows. |
| R-border B2: line crosses a header | Change `shape`, end sides or bends to avoid the badge/title/CIDR band; make room with `pad_top` or `min_gap_before`. |

The engine measures the smallest text at the reader's size: target 10pt on a fitted
16:9 slide, or 11px in a 760px document/web column (narrower images keep their size).
By default it enlarges every font together and lays out again, at most twice, keeping
the earlier result if text shrinks or check/other rule counts grow. Use `text_scale: off`
to retain the original layout, or a number such as `text_scale: 1.4` for a fixed multiplier.
Text still under the target is an R-fit violation to clear (below); under the 8pt/9px
floor the only ways out are to split the diagram or, for a document spec, to make it a
`mode: slide` spec.

**Document R-fit.** In a document the drawing is shrunk to a 760px column, so unscaled 12px text
reaches 11px only on a canvas ≤ ~830px wide; a typical slide-size draft (1000–1100px)
comes out at 8–9px. A slide is judged by its fit to the 16:9 slide, so the same draft can
pass as a slide and fail as a document. Fix a document in this order: drop a column or
shorten the labels and note rows that set the widest columns (`--explain` names them);
then set a fixed `text_scale` (1.5–1.8): text grows faster than the canvas, since icons
keep their size. `text_scale` is one key for both modes, so check the slide again with
`--mode slide` (and `--no-title`); the `multi-account-egress` template (1.8) passes both
this way. When no scale passes both, keep two specs — the document one with `text_scale`
and a slide one (`docs/examples/specs/slides/` style) — and tell the user; `dx-vpn-tgw`
ships that way. Never drop a subnet box (or any container the request names) to win
R-fit: it reads as a VPC without subnets. Keep the boxes and narrow the document layout
(a route table between the two VPCs it serves instead of in its own column), or split it. `auto` stops after two enlargements, which is not enough on a canvas
over ~1000px wide.

**When to stop re-running.** Most of a session's time goes into re-runs after the first
draft, so each of these ends one kind of loop:

- **R-fit that stays.** For one diagram, make at most two re-runs whose spec changes only
  tune size or width (a `text_scale` value, shorter labels, rearranged tracks, pads or
  gaps). If R-fit is still left after the second — or at once when the summary warns that
  the text is under the floor — stop tuning and change the diagram itself: split it, or
  write a `mode: slide` spec for a document spec. A slide that meets the 8pt exception
  is delivered under it. When neither a split nor a slide spec fits the request, do not
  deliver the diagram as it is and do not keep tuning: tell the user which diagram
  misses the target, its smallest text and the target, and what was tried, and ask how
  to go on.
- **Several diagrams.** Re-run `layout.py` only for the spec you changed. The same spec
  always gives a byte-identical draft, so the other drafts stay as they are.
- **After "Layout OK" with no rule violations.** Change the spec again only for an item
  of the step 7 checklist that the PNG fails, or for something the user asked. Do not
  polish what no checklist item names; re-run that one spec and re-check that item.

### 7. Export and verify
Export the formats you need — any combination, from the same drafts:

```bash
uv run --with python-pptx --with cairosvg python ${CLAUDE_SKILL_DIR}/scripts/export.py \
  a.draft.svg b.draft.svg --svg --png --out-dir docs \
  --pptx docs/architecture.pptx --title "Slide A" --title "Slide B" --preview
```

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
- For each slide under 10pt it prints a note (deliverable only under the 8pt
  exception), and under 8pt a WARNING — a slide with that warning is not deliverable.

The single-format scripts behind it also run on their own: `embed.py draft.svg out.svg`,
`svg2pptx.py drafts... -o deck.pptx [--title ...]`, `render_pptx.py deck.pptx preview`.

Look at every PNG / slide render before delivering — the check estimates text widths,
and balance, whitespace and readability still need eyes. When the render shows a
problem, fix it in the spec and regenerate (or in the draft, once you have edited it).
Fix only what this checklist catches (step 6, "When to stop re-running"):

- [ ] The main traffic path follows "Traffic flows left → right" (Diagram rules; its
      solid exceptions and a requested direction included); every other arrow that goes
      another way is dashed.
- [ ] Badges that number one flow follow "Numbered steps read like text" (Diagram
      rules, with the rules that come before it).
- [ ] Tiers are columns, AZs are rows; Users, an IGW on the inbound path and the load
      balancer share one line in the AZ gap (guide, "Fully managed multi-AZ services
      are one node").
- [ ] Every arrowhead sits on a segment ≥ 20px long (~48px in a document), and a trunk
      that joins or forks per-AZ lines keeps ≥ 12px (~28px in a document) from the
      boxes it passes (widen the corridor, not the canvas on a slide).
- [ ] Each ALB/NLB/GWLB is one node in the AZ gap; zonal resources (NAT gateway,
      GWLBe, instances, RDS primary/standby) appear once per AZ, unless a slide folds
      identical AZs (Diagram rules, "Folding AZs on a slide").
- [ ] A path that leaves the main line and comes back has numbered step badges, and
      the note's legend repeats those same badges (not ①), left-aligned — in a
      document one step per row with a bold hop and a sentence on the route and what
      happens there; on a slide short items flowed in one row (a second row only when
      the first runs past the canvas). The legend holds only the steps — no
      unnumbered rows mixed in.
- [ ] Every CIDR that is shown is its own #232F3E line in the secondary text size right
      under its container title — not on the title line and not a caption inside the
      box — and nested boxes start below it (12px and 46px below the container's top
      at `text_scale` 1).
- [ ] Group containers are square-cornered, in the official colors and dash styles.
- [ ] Containers hug their contents; no empty areas; text is 14px (nodes, containers) /
      12px (connectors, notes) at `text_scale` 1 and scaled together above it; a slide is
      filled without crowding the title.
- [ ] Slides: the export printed no note — all slide text is ≥ 10pt; 8–10pt only under
      the 8pt exception; never under 8pt.
- [ ] Every AWS service/resource with an official icon is an icon node, not a label or
      text box (step 4, "drawn as that icon", with its three exceptions).
- [ ] A TGW / peering topology labels each attachment type once, draws each TGW route
      table as a node with its routes, and — when it explains how traffic is routed —
      numbers one representative flow on the attachment lines, with no separate flow
      lines. A connectivity-only topology (which links exist, which is the backup:
      `templates/dx-vpn-tgw.layout.yaml`) has no steps.
- [ ] Every route table sits beside what it is associated with, so its owner is plain
      without the legend: a subnet's by that subnet (or as its node's sub-caption); a
      TGW's between the TGW and the VPCs whose attachments use it, inside the bracket
      their lines draw (Spoke RT between the spoke VPCs and the TGW, Firewall RT between
      the TGW and the inspection VPC) — next to the TGW only when it is the TGW's only
      table.
- [ ] A Site-to-Site VPN path is CGW → Internet → Site-to-Site VPN → TGW/VGW, with the
      Internet and VPN icons outside the AWS Cloud; a Direct Connect path is customer
      router → Direct Connect (the DX location, outside the AWS Cloud) → DX gateway
      (inside the Cloud, outside the Regions) and does not pass the Internet icon.
      Site-to-Site VPN follows the same placement as Direct Connect: both are AWS services
      built for the external connection, so both sit outside the Cloud (an exception to
      "regional resources go in the Region"), in one column when both exist.
- [ ] Technically sound (guide, "Technical correctness"): each hop carries the protocol
      really on it (no "TCP :443" after TLS termination; GENEVE only GWLB ⇄ appliances);
      route captions include return routes; global services (Route 53, CloudFront)
      are outside the Region; captions don't credit a service with another's job;
      identical per-AZ hops are drawn identically.
- [ ] The note is outside the AWS Cloud box, in exactly one place: a left legend pane,
      a document's full-width bottom panel, or a slide's plain lines left-aligned with
      the Cloud, ≤ 3 lines. Never a panel on a slide. On the spec path the engine
      chooses (the `note:` summary line) — set `note.place` only for a reason
      layout_spec.md → note gives; on the draft path choose by the guide's "The note —
      one place per diagram".
- [ ] `layout.py` prints "Layout OK" with no remaining `rule:` violations (resolve R-fit
      as in step 6, within its "When to stop re-running" limit; the 8pt exception is
      the only other way to deliver). On the draft
      path, `check_layout.py` prints "Layout OK" and a document image passes the 760px
      column check of [the draft path](#the-draft-path). `export.py` exits 0.

Save the outputs where the user asked (in a repo, usually next to the docs that
reference them, e.g. `docs/architecture.svg`, `docs/architecture.pptx`). When a diagram
is a sample or reference for a repo, save the PNG next to the SVG and the slide renders
next to the deck (`--preview`), since a PNG previews everywhere. Keep specs and drafts in
the scratchpad unless the user wants the layout source too, and tell the user the paths.
If the user asked for an editable web page, wrap the exported SVG in a minimal HTML
file.

## The draft path

For changing or converting an existing diagram, and for a layout the engine cannot
express: write the SVG draft yourself, made exact by `check_layout.py`. It replaces steps
5 and 6; steps 1–4 and 7 stay. A draft `layout.py` generated and you then edited is on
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
overlapping each other or an icon, text under 12px, an arrowhead on a stub under
20px, a trunk squeezed against a container border, a container CIDR not on its own line under the title, and circled-digit step legends — the defects that otherwise
only show up in a render. Masked crossings (IGW/VGW on the VPC border) are allowed.

It checks the draft's own px sizes, not the size a reader gets. For a draft delivered as
a document image, compute `smallest font-size × min(1, 760 / canvas width)`: it must be
≥ 11 (the R-fit target `layout.py` applies on the spec path). Below that, narrow the
draft or enlarge its text, and run the check again. A slide's size is reported by the
export.

## Diagram rules

The engine draws containers, icons, masks and connectors this way from the spec; on the
draft path you draw them yourself. The decisions behind them are yours on both paths.

- Draw group containers first (AWS Cloud, Region, VPC, subnets) as **square-cornered**
  rects (no `rx` — the official style; a rounded border makes the square corner badge
  stick out, and the export rejects it) whose border color matches the group icon (VPC
  is purple `#8C4FFF`) + a corner group-icon badge + a label. The AWS Cloud badge is
  **always** `group/AWS-Cloud-logo_32` (with the AWS logo; `_Dark` on dark
  backgrounds), never the logo-less `group/AWS-Cloud_32` — the export rejects it.
- Place each service and resource as an `<image href="bundle:...">` with a centered
  label directly below. **Every node icon is the same size** — services, resources
  (IGW, NAT, endpoints, route tables, ALB) and users/servers alike, 48px by default.
  Availability Zones and security groups have no badge icon — label-only rects in the
  guide's group colors.
  Only container corner badges (22–32px) and legend icons differ. If space is tight,
  change the size for the whole diagram, never for a few icons — and only after
  enlarging the canvas or shortening labels hasn't made room. **Exception:** when
  specific services are meant to be highlighted, enlarge just those to one emphasis
  size (~1.33×, 64px) on the same grid centers — see the guide's "Emphasis is the one
  exception".
- Draw a **fully managed multi-AZ service (ALB, NLB, GWLB) as one node**, not one per
  AZ: a single icon in the gap between the AZ rows, in its tier's column, with one arrow to a
  target group / Auto Scaling group box that spans the AZs (or, when that box would
  leave an empty column, a trunk forking into each AZ's target — guide: "One connector
  from the load balancer to its targets"). The load balancer's subnets are shown by
  its column (public for internet-facing, private for internal); the icon itself sits
  in the gap, in no subnet box. Zonal resources (NAT gateways, instances,
  subnets) stay per AZ. Per-AZ LB nodes only when the user asks
  about per-AZ behavior — see the guide's "Fully managed multi-AZ services are one node".
  **Folding AZs on a slide:** when every AZ's path is identical, a slide may draw one
  representative path if the drawing says so (a container header or the note names the
  AZs it stands for) and no service, connection, direction or route is dropped
  (`docs/examples/specs/slides/centralized-egress.layout.yaml`). AZs that differ, or AZ
  boxes the request names, stay drawn — split the slide instead.
- Put every Internet gateway and VGW (virtual private gateway) **on the VPC border**:
  icon centered on the border line (e.g. `x = vpcX + vpcW - S/2` for the right edge),
  on the edge facing the Internet / on-prem side, label centered directly below it —
  **"IGW"** / **"VGW"** by default (the full "Internet gateway" only if the user asks). Draw
  one white rect behind the icon and its label first so the border (and any other line)
  never crosses the text. See the guide's "Internet gateway and VGW sit on the VPC
  border" for the mask sizing.
- Connect with consistent 1.5px squid-ink (`#232F3E`) arrows using one shared
  arrowhead marker. Label non-obvious connectors (protocol / verb).
- **Traffic flows left → right**: users and entry points on the left, data stores on the
  right, every main-path arrow along a row pointing right. In a VPC that means tiers as
  columns (public → private → data) and AZs as rows. Top-to-bottom only for non-traffic
  diagrams or on request; the main path then runs in that direction and is checked
  along it. Three kinds of solid main-path hop go another way: the wrap
  from the end of one lane to the start of the next, a hop into or out of a central hub
  (TGW, Cloud WAN edge), and a branch that leaves the main line and rejoins it (IGW →
  per-AZ GWLBe → GWLB) — see the guide's "Traffic flows left to right". Align on a grid.
- **Numbered steps read like text**: when the badges number one flow (the hops of one
  packet or request), place the nodes so the badges 1, 2, 3… are met left → right, then
  row by row downward (a Z). The rule orders where the badges sit, not which way each
  arrow points: through a central hub the spokes take the quadrants in the order the
  flow first reaches them (source top-left, first stop top-right, next bottom-left,
  exit bottom-right) while the hops back into the hub point left or up. A node's slot
  follows its step, not its name (DEV before PROD when DEV's traffic is step 1). Three
  rules come first, and the badges and the legend then carry the order: an on-premises
  group stays left (or bottom) even as the last hop; a detour branch keeps the
  main-line alignment; badges that number separate flows or a setup action stay on
  their own flow — see the guide's "Numbered steps read in reading order".
- **Compact layout, readable text**: containers hug their contents with no empty areas (padding and node
  spacing by mode: quick_reference.md, "Spacing"), and text is 14px for node and
  container labels, 12px for connector/secondary labels, never smaller — see the
  guide's "Compact, not empty" and "Text size". Every px value in this skill is at
  `text_scale` 1; with a scale the engine multiplies the text sizes and the header
  geometry together, and the scaled values are the ones to keep.
- **Size the canvas for the format.** A document SVG/PNG can be as large as its content
  needs (the reference layouts are up to 1514 × 1072, the lane-folded pipeline 1328 × 1501), but keep it under ~1800 px wide: a
  long pipeline folds into lanes (the async consumers or a later stage on their own row
  below the main line, each lane still left → right) rather than one row of more than ~8 nodes. A slide is scaled to fit 16:9
  (below the title band if there is one), so the canvas decides the slide's text size:
  - **Slide text is 10pt or larger.** Every label on the slide — the 12px connector and
    secondary labels included — must land at **≥ 10pt**. The pt size `layout.py` and
    the export report is what decides; as a planning figure, 12px text reaches 10pt on a
    titled canvas of at most **1108 × 540** (1108 × 600 without a title), and a draft
    whose smallest text is F px fits F/12 times that. Aim close to 16:8 (16:9 without a
    title) so it fills the slide — but the canvas still hugs its contents; never pad
    toward the ratio. Get there by tightening the layout, shortening labels or
    splitting the diagram over two slides.
  - **The 8pt exception.** A slide is delivered at 8–10pt only when all of these hold:
    tightening, shortening and splitting would each lose something the diagram must
    show; its smallest text is ≥ 8pt (12px text: a canvas up to about 1380 × 675 with a
    title, 1380 × 755 without); and nothing else is open — in the `layout.py` output the
    only problem is `SLIDE TOO SMALL` and the only rule left is R-fit (draft path:
    `check_layout.py` prints "Layout OK" and the export prints only its under-10pt
    note). Tell the user which slide is under 10pt, its smallest size and why it
    couldn't be avoided. This is the only delivery without "Layout OK" and a clean rule
    list; a document image has no such exception.
  - When the same diagram is wanted as a document image *and* a slide, use one spec only
    if it passes R-fit in both modes (`--mode document` and `--mode slide`): fitting the
    slide limits is not enough, since a slide-size draft is usually too wide for 11px in a
    document column (step 6, "Document R-fit"). Otherwise draw a compact slide draft next
    to the document one (same grammar and icons, fewer rows or a split) and tell the user.
  - The document-size reference layouts come out under 10pt on a titled slide; for
    a slide start from their `docs/examples/slides/` versions instead.
- Root `font-family` starts with a Korean font that is **installed on this machine** —
  check with `fc-list | grep -iE 'CJK KR|Pretendard'` (see the guide's "Font"). cairosvg
  uses only the first family and drops every Hangul label from the PNG if that one is
  Arial or isn't installed. The deck's fonts are set separately (`--font`/`--ea-font`).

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
- Preserve official icon colors; keep containers/text/arrows in AWS neutrals and the
  group colors from the guide.
- Bilingual (Korean/English) labels are expected and fine for FSI/customer diagrams.
- Label the Internet gateway **"IGW"** (and the virtual private gateway "VGW") unless
  the user asks for the full name; long labels on the VPC border hurt readability.

## What NOT to do

- Don't lay a diagram out from scratch when a reference example is close — copy its spec
  and edit the copy (step 2); ad-hoc layouts are where empty columns and drifting labels
  come from.
- Don't write a new diagram coordinates-first by hand: write its spec and let `layout.py`
  place it (step 5). Hand-written coordinates are for the draft path — an existing
  diagram, a conversion, or what the engine cannot express.
- Don't fill an empty container with filler captions; narrow it. Keep the figure
  compact — no empty columns or rows — while the text keeps its size (14px/12px at
  `text_scale` 1).
- Don't hand-draw or approximate AWS icons — use the bundled ones, and don't swap in
  PowerPoint's built-in icons or clip art.
- Don't build a slide with python-pptx by hand or with the generic pptx skill — lay it
  out as a draft and export it, so the layout check and the exact group styles apply.
- Don't write an AWS service that has an official icon (Site-to-Site VPN, Direct
  Connect, PrivateLink, ...) as a connector label — draw it as an icon node.
- Don't draw an Internet Gateway, NAT Gateway, VPC endpoint, EICE or route table as a
  text chip or pill — they all have official resource icons (see the guide's VPC table;
  route tables use `resource/Amazon-Route-53_Route-Table`, the package's only route
  table icon, even though it is filed under Route 53).
- Don't put an Internet gateway or VGW inside a subnet, fully inside the VPC, or
  floating outside it — center it on the VPC border.
- Don't put anything else on the VPC border. Gateway endpoints (S3, DynamoDB) go
  inside the VPC box, outside the subnets; interface endpoints go inside their subnet.
- Don't color the VPC border green; it's purple `#8C4FFF`.
- Don't put a zonal private resource (RDS, an instance, an interface endpoint) outside
  its subnet container. A load balancer, internal ones included, is one node in the AZ
  gap instead.
- Don't draw an ALB, NLB or GWLB once per AZ in a standard reference diagram — one
  load balancer is one node.
- Don't route the main traffic path up/down or right-to-left along a row in a traffic
  diagram; rearrange the containers (tiers as columns) until it flows left → right.
  "Traffic flows left → right" names the only exceptions.
- Don't mix icon sizes (e.g. 56px services next to 36px gateways) — one size for every
  node icon, unless you are deliberately emphasizing specific services.
- Don't use rainbow connectors or inconsistent arrow styles.
- Don't cram several architectures onto one slide — one diagram per slide, more slides
  if needed.
- Don't deliver an SVG that references external icon files or `bundle:` refs (won't
  render for the user) — always deliver the exported version.

## Asset inventory

All 857 icons are packed into one JSON bundle (keeps the skill's file count low):

- `assets/icons.json` — the icon bundle, not in the repository: `scripts/fetch_icons.py`
  downloads the AWS Architecture Icons package released 2026-07-31
  (`Icon-package_07312026`, pinned by URL and SHA-256) and builds it on first use.
  Sets: `service`, `resource`, `group`, `category`. SVGs stored as text.
- `references/layout_spec.md` — the layout spec format on one page: keys, CLI output, common patterns, what the engine cannot do yet and the way out.
- `references/quick_reference.md` — every number and rule for drawing on one page (read this first).
- `references/diagram_guide.md` — conventions, colors, VPC resources, the draft subset and skeleton, with the reasoning and edge cases (read the sections your diagram touches).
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
  has the layout spec that regenerates each of them and the skeleton (copy one in step 2);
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
