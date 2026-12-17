# Layout spec reference

A spec (`<name>.layout.yaml`) declares *what* the diagram holds and *which track* each
thing sits on; Trellis, the layout engine (`scripts/layout.py`), computes every coordinate and writes a draft that
already passes `check_layout.py`. You write tracks, nesting and edges — never a pixel.
Start from a starter template in `templates/` when one is close (each passes every rule as
a document and as a slide, except the slide-only `dx-vpn-tgw-slide` twin; the lines to change are marked `# EDIT`), else from the closest
`docs/examples/specs/*.layout.yaml` (every one regenerates its example;
`docs/examples/specs/slides/` for a slide), and change it. The guide's rules still decide the content (which icons, which
groups, left → right tiers, technical correctness); this file covers only how to say it.

The smallest complete spec is the skeleton, `docs/examples/specs/example.layout.yaml`:

```yaml
# full: example.layout.yaml
name: example
mode: document
cols: [igw, pub, app]
rows: [az1, main, az2]

groups:
  - {id: cloud,  type: cloud}
  - {id: region, type: region, label: Region ap-northeast-2, in: cloud}
  - {id: vpc,    type: vpc, label: VPC, cidr: 10.0.0.0/16, in: region}
  - {id: az,     type: az, in: vpc, per: [az1, az2]}
  - {id: pubsn,  type: public, label: Public subnet, in: az, span: {cols: [pub, pub]}}
  - {id: appsn,  type: private, label: App subnet, in: az}
  - {id: asg,    type: asg, label: ASG · target group, over: [ec2.*], header: right}

nodes:
  - {id: ec2, icon: service/Amazon-EC2, label: EC2, in: appsn, col: app}
  - {id: alb, icon: resource/Elastic-Load-Balancing_Application-Load-Balancer, label: ALB, in: vpc, at: [pub, main]}
  - {id: igw, icon: resource/Amazon-VPC_Internet-Gateway, label: IGW, on: vpc, at: [igw, main]}

edges:
  - {e: "igw -> alb"}
  - {e: "alb -> asg"}
```

## Top level

| Key | Meaning |
|---|---|
| `name` | output stem (`<name>.draft.svg`); defaults to the file stem |
| `mode` | `document` (default) or `slide` (slide spacing; reports the slide pt size) |
| `title` | slide only: `true` (default) = a title band, canvas limit 924 × 450 for 10px text; `false` = 924 × 504 |
| `S` | node icon size, default 48 — leave it |
| `font` | root font-family; leave it out when `fc-list` shows Noto Sans CJK KR or Pretendard (the default puts the installed one first). With neither installed the default still names them and the PNG drops Hangul: set `font` to a Korean family that is installed, or keep the labels in English and tell the user (guide, "Font") |
| `text_scale` | `auto` (default), `off`, or a positive numeric font multiplier (e.g. `1.4`); see below |
| `cols` / `rows` | the tracks, left → right / top → bottom |
| `groups`, `nodes`, `edges`, `note`, `raw` | below |
| `request` | optional: what the reader must find, checked against the drawing ("request" below) |

Ids match `[A-Za-z0-9_-]+`; node and group ids share one namespace; track ids are unique
across cols and rows (a node may share its track's name, `igw` above).

**Tracks.** A track is a grid line: a node's icon center sits on one column and one row,
and the engine spaces the tracks by what lies between them. Name columns after tiers
(`users, igw, pub, app, db`) and, for two AZs, use rows `[az1, main, az2]`: `main` is the
gap row between the AZs where Users, the IGW and the load balancer sit. Stacked AZ boxes
get the full AZ gap (110px in a document, 86px on a slide) only when a node of their VPC
(or one on its border) sits on a row between them; with nothing between, they are just
siblings (16px apart). The gap is room for a node standing in it: a load balancer between
its targets, on a column the AZ boxes cover (or with its icon drawn between them). There it stays. In a document, with the
node beside the boxes (a Resolver on a column of its own), the full gap is only a
starting value: once the drawing is chosen, the engine draws it again with the sibling
gap, or the smallest value a 16px bisection finds no worse, and keeps that (see `az gap:`
under "Running it and reading the output"). A line that runs between the AZs with its label or step
badge keeps the room they need. A node placed by `xy` in that VPC outside the AZ boxes
keeps the full gap, and so does a spec that places anything by coordinates (`raw`,
`points`, a `step_at` / `label_at` point, `xy`). "A column the AZ boxes cover" runs from
the leftmost to the rightmost column of the two boxes, so a node on an empty column
between two AZ boxes that share no column also keeps the full gap (a conservative limit).
A box and a node
(or two boxes) of one parent on different columns *and* different rows — diagonal, like a
route table at `[tgw, a1]` above-left of a VPC that starts on `a2` — sit beside each other
when the solved columns already keep them apart, when below each other the node would
be stacked between two boxes of one column outside the lines they draw past it (a box
above its row and one below, both on one side of its column, each drawing a line to
something on the node's other side: a Spoke RT in the spoke column between VPC A and
VPC B, on the far side of their lines to the TGW, instead of beside them — always beside,
not weighed, wherever its center, label or `dx` falls and on whichever side the spokes
are; this can widen the drawing, and a slide with a long table label may then come out
under 10pt — shorten the label or move its route into `note.steps`), or when keeping
them apart below each other would push the drawing down a sibling gap or more and beside
each other widens it no more than that + a sibling gap: their columns already order
them, so the node never pushes the box's rows (and every other box on those rows) down,
and the box only stays no higher than the node; a box on one side only (a route table
above a lone VPC) or boxes drawing no line past the node are weighed so. A pair below
each other for less (an IGW on the AZ gap row beside the AZ boxes, a GWLB on its VPC's AZ
gap row: the AZs' lines end at it), and two diagonal nodes, separate on the axis whose
tracks are farther apart (equal: on y). The weighing counts a px of width and a px of
height alike; when that leaves a slide under 10pt with a pair below each other, the
engine lays it out again with every such pair beside each other and keeps whichever gives
the larger text (a 924 × 450 slide has half as much room down as across). No empty
column is needed to keep a route table beside the spoke VPCs or a VPC beside the TGW, on
a document or a slide, titled or not (slides/nfw, centralized-egress). An item is a name
or `{id, min_gap_before: px, min_w: px, flow: px, align: top|center|bottom, shared: true}`.
`min_gap_before` is the least distance from the previous track's center to this one's.
Use it last: it widens every box on that column, in every row the column is not split
for (below). Draw without it first and add one only for a `try:` line or a defect the
PNG shows; remove the ones a later draft no longer needs. Two columns whose nodes share no row may
land on the same x (only their order is kept) — a column outside the AZ boxes next to
one inside them (an endpoint on the gap row beside a cache column): give the later one
`min_gap_before`. A column is one x for every row, so a box on columns that another row
needs wider apart would be drawn wider than its content. The engine therefore draws the
spec a second time with such columns *split*: nodes of one column that have no reason to
line up (not in the same box, not joined by a line, not in boxes drawn alike or in the same
place of two Regions) each get their own x, in the column's place. It keeps that drawing
only when it is at least 16px narrower and no worse (the summary then says
`compact: columns sD, dc split, …`, or `compact: columns … not split, <why>`; `--explain`
names a split column `sD (Inspection VPC)`).
`shared: true` on a column keeps all its nodes on one x. `flow: 160` makes a *flow row*: its nodes give `row:` only and are laid
out in list order at that pitch, centered in their parent (the regional services row).
On a column, `flow: 110` makes a *flow column*: its nodes give `col:` only and are stacked
top → bottom in list order, each icon center that pitch below the one above it (or the
label stack above it + the stack gap, whichever is larger), one stack per parent,
centered in the parent's height (`align: top` / `bottom` pins it there; a top-level stack
aligns in the height of the rest of the drawing; `--explain` prints a `y flow` line per
node). As far as every constraint allows: an `xy` node tied to a stack node's y and an
overlay over stack members only move with it; anything else below it stops it.
A flow column makes no rows, so the nodes beside a VPC stay off its AZ rows and never push
it down (alb slide: the services beside the VPC; Route 53 at the top of the Cloud).
What else shares the column in the same parent — a node pinned with `at: [flowcol, row]`,
a box whose columns cover it (a template node on that column inside the VPC), a box of
stack nodes — is kept off the stack on y: above it when the middle of its rows lies in
the upper part of the parent's rows (above the middle; an odd middle row counts below),
else below; with `align: top` everything goes below the stack, with `bottom` above it.
A flow row in the same parent has no column, so once x is solved each of its nodes that
comes within the sibling gap of the stack's x is kept off it on y, as a node pinned on that
row — except at the parent's edge: a flow row on the parent's first row stays above a
top-aligned stack and one on its last row below a bottom-aligned stack, so the stack stops
at the row (the parent grows by at most the overlap) instead of pushing the row a stack
height inward (a services row on the region's last row stays under the VPC, a
bottom-aligned stack beside the VPC ends above it). Such a row node keeps twice the column's
own spacing from the stack (at least that spacing + the sibling gap), so it never reads as
the column's next node.
A box holding only flow-column nodes (a `Monitoring` group of them) takes its height from
them and is aligned in its parent like its first column.
`flow: true` takes the mode's pitch (160). A flow-column node takes no `dy` (the stack
sets its y). An edge into one picks its shape as if the node sat between rows, never on
one: above the parent's first row (`align: top`), below its last (`bottom`), at the
parent's middle (center) — so EC2 → a centered CloudWatch beside the VPC bends (HVH)
instead of a planned H (alb slide `users ..> r53`: VH, up out of Users); give `shape:`
for another. Two nodes of one column join with a straight V.

## groups

`{id, type, label?, cidr?, in?, per?, only?, over?, span?, pad?, pad_top?, pad_left?, pad_right?, pad_bottom?, min_w?, min_h?, dash?, header?}`

| `type` | Default title | | `type` | Default title |
|---|---|---|---|---|
| `cloud` | AWS Cloud | | `asg` | Auto Scaling group (overlay, `over:`) |
| `account` | AWS Account | | `ec2contents`, `spotfleet`, `beanstalk` | none |
| `region` | Region | | `onprem` | On-premises |
| `az` | Availability Zone {n} | | `server` | none |
| `vpc` | VPC | | `generic` | none (`dash` allowed, e.g. `"6,4"`) |
| `public` / `private` | Public subnet / Private subnet | | `sfn` | none |
| `sg` | Security group | | `cloudwan` | none (phase 2: dash is a guess) |

The type fixes border color, width, dash, badge and header insets (quick reference
"Groups"); you never write them. An `account` is an ordinary box nested like any other.
Accounts and the Organization are global, so they go outside every Region: AWS Cloud >
Organization (or OU, a `generic` box) > Account > Region > VPC, with a Region box in each
account around the regional resources it owns there (never the accounts inside one Region
box, which reads as regional accounts); `templates/multi-account-egress.layout.yaml` draws
two workload accounts and a Network account this way.

- `in`: parent group. Omitted = top level, outside the AWS Cloud (on-premises boxes).
- `label`: the title; `cidr`: drawn as its own 10px line under the title.
- `per: [az1, az2]`: a template — the group and everything inside it is copied once per
  row, ids get `.1`, `.2`, `{n}` in text becomes the instance number. Any field but `id,
  type, in, per, only, over, span, header, on` may differ per instance: `cidr: {1: 10.0.0.0/24,
  2: 10.0.1.0/24}`. Nodes inside give `col:` only (the row is the instance's). One
  template level only. In a document the instances come out alike (same top and bottom
  insets); on a slide each hugs its own content (an ASG header deepens only AZ 1's top).
- **Twins**: containers of one structure anywhere in the drawing are drawn the same shape —
  two App VPCs, the TGW subnet of each, the AZ boxes of two VPCs, two subnets in different
  AZs. One structure = the same group type tree, the same titles (a VPC's, Account's or
  Region's own title may differ; an AZ's own title may differ by its identifier only, the
  first number or letter after AZ / Zone (`AZ 1`, `AZ: 1`, `AZ-1`) or a region name's zone
  letter when that comes first: AZ 1 / AZ 2, Availability Zone A / C (Seoul),
  ap-northeast-2a / 2c, but not (IPv4) / (IPv6) or (DR: us-east-1a) / (DR: us-east-1b)), CIDR line or not, the same node icons with the same
  number of caption lines, the same overlays (`over:`, an Auto Scaling group) with the
  same title and `header` over the same nodes, on the same pattern of rows and columns
  (counted within each twin, so twins on other tracks qualify). An overlay that reaches
  into a box from outside (an ASG across a VPC's AZs) counts by the part inside it: the
  nodes it covers there, which of its edges lie inside, and whether the box holds its
  first member row (its header) or its last, its leftmost member subnets or its rightmost
  — so AZ 1 of two VPCs, each with its own ASG across its AZs, twin, while AZ 1 and AZ 2
  of one VPC under one ASG do not, whether the AZs are hand-written or template instances.
  Twins get the same width and height, and every box, overlay, track and node inside them
  the same offset from their top-left corner (in a VPC: the same AZ spacing), each at the largest any twin needs (an ASG the
  wider one) — sizes and offsets, never positions, so they stay on their own tracks.
  Template instances keep their own rule above: an instance twins only with boxes of its
  own instance number. When other constraints keep twins apart (a requirement, tracks
  they share with each other's content), the solve keeps the closest it found and warns
  `same structure as … but drawn N px unlike it`. Same title with other nodes, a node with
  a sub-caption where the other has none, or an ASG over one VPC's EC2s (or reaching into
  one VPC's AZ) but not the other's: not twins.
  Rows are drawn in the order `rows:` lists them; the engine never reorders them. Boxes of
  one structure whose rows come in another order (AZ 1 Public above Appliance subnet, AZ 2
  Appliance above Public) read as two structures: the checker reports `rule: R-twin TWR`
  with the row order to write in its `try:` (AZ 2's rows `b2, b1`, like AZ 1's `a1, a2`);
  an overlay wholly inside the boxes (a security group over one AZ's firewall) moves with
  its rows. When the boxes share rows (AZs side by side), it says which rows' content to
  move instead: change those nodes' `at` rows, not the order of `rows:`.
- `only: [1]` (or `only: 2`) on a group or node inside a template draws it in those
  instances only: the Aurora writer in AZ 1, a reader in AZ 2, a subnet one AZ lacks. A
  group's `only` leaves out everything inside it. `a.* -> b.*` then pairs the shared
  numbers; with none shared, name the instances (`writer.1 ..> reader.2`). Per-instance
  maps need values only for the kept instances.
- `over: [ec2a.*, ec2b.*]`: an overlay drawn around its member nodes, outside the
  containment tree (no `in`) — `asg` for an Auto Scaling group / target group, any other
  type (`generic` with a `dash`) for a box with no group icon, such as an ECS service. `header: right` (default) or `below`
  says where its title goes relative to the subnet titles it crosses. A title no wider than
  an icon (`ASG`) puts the first member row right of the badge and title, at the subnet's
  own icon inset (gwlb); a longer one (`ASG · target group`) sits above the members and
  pushes their row down (alb, nlb). The short title goes beside only when the first member
  row is its subnet's first; over a member lower in its subnet (another node above it) or in
  no box, it sits above the member like a long one. Over subnets stacked on rows (AZs on
  rows) it stays 8 inside each; over subnets side by side (an ASG across AZ columns `aza |
  azb`) its left edge stays in the leftmost ones and its right edge in the rightmost,
  crossing the AZ borders between, and its title goes below the subnet titles whatever
  `header` says (level with them its top would cross the next AZ's subnet title; a given
  `header: right` then warns). Side by side is judged by the AZs: a subnet on a lower row
  of AZ a with nothing beside it in AZ b still keeps only the left edge (an L-shaped ASG
  over AZ a's App and Worker subnets and AZ b's App subnet). Its box
  covers every row and column its members are on, so a node on those tracks that is not a
  member is rejected (an ASG over EC2s at `[c1, r1]` and `[c2, r2]` would also hold ones
  at `[c1, r2]` / `[c2, r1]`; a colspan node counts when its span meets those columns):
  list it in `over:`, move it, or split the overlay.
  Gap to what sits beside it: an overlay keeps the sibling gap (16 document, 12 slide) from
  each box it neither lies in nor crosses, and from each other overlay beside it (an
  inbound and an outbound endpoint box in adjacent columns of one subnet; two boxes around
  the EC2s of two consecutive rows). No `min_gap_before` is needed for either. Between two
  overlays the gap is decided per axis: on x when all members of one lie on columns left
  of all the other's, on y when all lie on rows above; an axis where the members
  interleave, or where a member is on a flow track, is left out. A pair with a side on
  both axes (diagonal) is kept apart on one only, and gets nothing when the drawn boxes
  are already apart on x. Two overlays get no gap from each other when a member of either
  is placed by `xy`, moved by `dx` / `dy` or sits `on:` a border (its place on the page is
  not its track's), or when no axis is left (a row overlay crossed by a column overlay,
  the same members, one box around the other's members). When the gap contradicts the
  rest of the drawing (two columns that gateways pin to one border), the engine draws the
  spec without any overlay-pair gap and warns `overlays: the gap between overlays beside
  each other … was dropped`. R-border B5 reports a pair without a gap only when it meets
  B5's own condition: borders of two boxes that are not nested, closer than 8px along a
  stretch. A cross whose parallel borders are 8px or more apart is not reported.
  Members in nested containers (one member's group holds another's: an EC2 in a subnet
  of the VPC and CloudWatch in the Region outside it) stay one box when that box can be
  drawn, stretching across the borders between (an EC2 in a subnet, one beside the subnet
  in its VPC and one in the next VPC, stacked on rows). When it cannot — the solve finds it
  contradictory, or the box would hold a node that is not a member — the overlay is drawn
  as several boxes with the same title and style, none crossing a group border: the members
  in the innermost containers (none holding another member's), then the next ones out; a
  level whose box would hold a member of another level, by container; one box per member
  where that still would. The box with the first member listed keeps the id, the others
  are `<id>.2`, `<id>.3`, and a warning names two members and the border between them.
  An edge to the overlay's id goes to the box on the other end's side: the one sharing its
  innermost container, then the one fewer borders away (`acm ..> og` goes to the box
  around CloudWatch beside ACM, `alb -> og` to the one in the VPC); between two split
  overlays the pair of boxes is chosen together the same way (the EC2's and the NAT's in
  one AZ). When pairs are as near, it takes the one whose members sort first and warns;
  point the edge at a member node to pick another. For one box, list in `over:` only
  members on one side of the border, or move them into one group.
- A group covers the tracks of what it contains. `span: {cols: [pub, pub], rows: [a, b]}`
  stretches it over tracks with no node of its own (an empty public subnet); the spanned
  track centers keep `pad` (or the node padding) from the border, `pad_left` / `pad_right` /
  `pad_bottom` on those sides. Span only tracks the box needs: a column of another box's
  node between two of this box's columns (a Route 53 Resolver between the inbound and
  outbound endpoint columns of one subnet) leaves that whole column empty inside the box.
  Put such a node in a column outside the box, or on a row between its rows.
- `pad`, `pad_top`, `pad_left`, `pad_right`, `pad_bottom`, `min_w`, `min_h` (px): extra room — `pad_top`
  sets the box top → first icon distance (bedrock-dx 88: a bus above the endpoints);
  `pad_left` / `pad_right` replace `pad` on one side only (room for a label right of a
  vertical line near the border, without widening the other side); `pad_bottom` replaces `pad` at the bottom only
  (child box → border; a node keeps at least 12 from its last baseline, so it only grows
  the room below a label) — gwlb slide `pad_bottom: 6` on the outer boxes saves height
  without narrowing their sides; `min_h` grows the box down.
- **Center in box**: a box wider than its content needs (its title or CIDR line, `min_w`,
  a twin's size) or taller (`min_h`) draws its content in the middle, the spare room split
  evenly between the two sides (on y below the header: the top inset stays, the room past
  it and past the bottom pad is split), to the px. Content on a shared track moves with
  it: two VPCs stacked on one column move that column once, by the smaller move of the
  two, and only when both ask for a move the same way — when they ask opposite ways, or
  one is centered already, the column stays; the placement's other constraints can
  shorten a move further. A column that also holds a node of the parent box (or of no
  box) keeps the box as it was. A box that spans a moved column (`span`) moves with it, so its pads hold too.
  Twins and template instances move alike. A box keeps its content where it is on x when
  it gives `pad_left` or `pad_right`, on y when it gives `pad_top` or `pad_bottom`; a box
  that holds a flow row (x) or a flow column (y) itself keeps that row's centering or that
  column's `align`. An `xy` number keeps its coordinates. An `on:` border node, an `xy`
  that names a track and every other placement keep their constraint, not their
  coordinates: they move with a shared track or with what they refer to (in a VPC with a
  large `min_h`, an `on:` node stays on the left border while its y follows its row). No
  box grows. The engine centers the drawing it chose and keeps it unless its canvas is
  larger, its text is smaller, the check and the rules find it worse, or it adds a tier-0
  violation; then the summary says `center-in-box: not applied, …` with the reason.
  `--no-check` skips the check and the rule verdict, the tier-0 comparison included, and
  compares the canvas and the text size only. With no content to move, or when the
  redraw moves nothing, the summary has no `center-in-box` line at all.

## nodes

`{id, icon, label, sub?, in? | on?, at? | col? | row? | xy?, dx?, dy?, for?, via?}`

- `icon`: the full `set/name` ref that `find_icon.py` printed. A bare alias is accepted
  only when it has exactly one score-95 hit (`ec2`, `dx`, `ram`, `ecs task` work; `alb`, `igw`
  score 85 and fail, and the error lists the candidates, or the closest names when nothing
  matches; a name with no icon of its own, `sg` or `vpc origin`, says what to draw instead) —
  write full refs.
- `label` (required, 12px); `sub`: a string or a list of 10px grey lines under it.
  In a template, `label: {1: RDS Primary, 2: RDS Standby}`.
- Position: `at: [col, row]`; `at: [b1..b2, main]` centers between two columns (a colspan
  node, tgw `tgwb`; its labels take room from that center, so a wide route table under two
  spokes needs no column of its own); `col:` alone inside a `per` template or on a flow column;
  `row:` alone on a flow row (`at: [col, flowrow]` pins one node of that row to a grid column:
  alb Route 53; `at: [flowcol, row]` pins one to a grid row).
- `in: <group>` for containment; leave it out for things outside AWS (Users, Internet,
  Client) — the loader rejects Internet, Direct Connect and Site-to-Site VPN in the Cloud.
  Site-to-Site VPN follows the same placement as Direct Connect (outside the AWS Cloud): both
  are AWS services built for the external connection, an exception to "regional resources go
  in the Region"; with both, put the two icons in one column between on-premises and the
  Cloud (`templates/dx-vpn-tgw.layout.yaml`).
- `on: <vpc>` puts an IGW or VGW on that VPC's border: its column left of the VPC's
  columns → left border, right of them → right border. Only left/right borders, and not
  inside a template.
- A load balancer or Network Firewall goes in the VPC on the gap row, `in: vpc, at: [pub,
  main]`, never inside the AZ template (the loader warns: it would be drawn once per AZ).
- `for: [ids]` (+ `via: <node>`): what a route table is associated with — give it on every
  route-table node (`resource/Amazon-Route-53_Route-Table`; the loader warns without it).
  For a TGW table list the far ends of its associated attachments' lines, node or group ids,
  `<id>.*` for a template's instances: nfw `rtsp` `for: [vpca, vpcb]`, `rtfw` `for:
  [eni.*]`. The loader takes as the hub the one node with a line (either direction, any
  operator) to every listed id — the TGW. For a subnet table list the subnet boxes
  (`public` / `private` groups): when every id is one, there is no hub, even if lines reach
  the subnets (bedrock-dx's VGW bus to `sn.*`); a VPC or other box still gets one. No such
  node, or several, is a spec error; `via: <node>` then names the hub, which must have a
  line to each id, and `via: none` declares that the table has none (`none` is never read
  as a node id there). Several is common for a table of one attachment: every node with a
  line to that end is a candidate (tgw `for: [vpn]` finds TGW A and the Internet), so such
  a table usually needs `via:`; the error lists the candidates, Transit Gateways first.
  It is the association, not propagation: a TGW's only table lists every attachment of
  that TGW (tgw `rta` `for: [vpn, svcs, prod, dev, test, peer]`). In a template, a bare id
  of an item of the same template in `for` or `via` means the node's own instance, and
  either takes a per-instance map (`for: {1: [eni.1], 2: [eni.2]}`); an error is reported
  for the first failing instance only. The key sets no
  coordinate; it records the association so the rule checker can verify the table sits
  beside it (R-rt). When R-rt flags the table, the engine tries other placements of that
  table, so adding or changing `for` can change the draft: run and check it again. `for` on a node that is no route table (a
  per-attachment table with another icon) is accepted, without a warning.
- Two nodes on one row are spaced by what sits level: icon by icon and label line by label
  line, so a route table's long last route line under a VPC's two-line label takes no room
  between them (tgw `rta` beside `dev`). Don't push such a pair apart with `xy` or
  `min_gap_before`.
- `dx` / `dy`: offset from the track position (the engine still keeps clearances
  around it). `xy: [cx, cy]`: the icon center — last resort. Each value is a number
  (absolute px) or an expression the solve keeps: `xy: ["col.a2", "row.bot+10"]` follows the
  tracks wherever they land; `<node>.(x0|cx|x1)` / `.(y0|cy|y1)` (icon edges / center) and
  `<group>.(x0|x1)` / `.(y0|y1)` (box edges) work too, each `±n` — not a group's `cx`, a
  `.label.` or `gap()`, nor a chain of `xy` references that comes back to the node on
  the same axis (`q` on `s.cx`, `s` on `q.cy` is fine). An `xy` node never pushes its row
  neighbours apart (they don't see it), except on a `col.` / `row.` track no grid node sits
  on: that track gets the room of a node on it instead of folding onto the next one
  (`xy: [col.c, …]` with nothing else on c). An `xy` center its boxes, its label room or the
  canvas margin cannot hold is not refused: the solve moves it, on that axis, to the
  nearest center they allow (rounded up to a whole px) and warns with the old and new
  value and what it keeps — `nodes[8] kms kms: xy y 30 moved 10 px down to 40 to keep
  canvas margin 16; …` (template instances moved unalike: each, and the farthest to
  write). A box edge with `in:` that box means its inner edge: `in: cloud, xy:
  [cloud.x0, row.r]` lands the pad + half the node's footprint (icon or label, the wider)
  right of the border (a node across a border is `on: <vpc>`, IGW / VGW only). A sibling
  the moved node — or an xy following it (`t: [q.cx, …]`) — then lands on (closer than the
  grid's gap on both axes) is kept apart from it on the axis it moved along, in the order
  their centers have there — a box counted with its border nodes, so a node moved off the
  Cloud's right edge goes right of a VPC and its IGW alike (a tie: the sibling gives way —
  `p` goes right of `q`, the Cloud below KMS); if that order contradicts the drawing the
  other order, then the other axis is tried. That is warned too; writing the moved value yourself then also
  needs that sibling moved, as the warning says. Only a cycle no `xy` is part of is still
  refused. In a `per` template,
  another item of the template named by its own id means the same instance's
  (`xy: [col.b, e1.cy]` puts each `e2.n` level with `e1.n`) and `row.<a per row>` means the
  instance's own row; an explicit instance (`e1.1.cx`) stays as written, on x only — another
  instance's y sits a row away. For the same reason a template node drawn in two or more
  instances can't take one y for all of them on `xy[1]`: a number, a node or box outside
  the template, or a row not in its `per` is rejected; follow an item of the template or
  `row.<per row>`, or keep the node in one instance (`only: [n]`).

## edges

`{e: "a OP b", label?, verb?, step? | steps?, step_each?, step_at?, label_at?, trunk?, shape?, bend_x?, bend_y?, from_side?, to_side?, from_offset?, to_offset?, points?}`

| OP | Line | OP | Line |
|---|---|---|---|
| `->` | solid arrow | `..>` | dashed arrow (return, outbound, management) |
| `<->` | solid, both heads | `<..>` | dashed, both heads |
| `--` | solid, no heads (topology) | `..` | dashed, no heads |

- Ends: a node, an instance (`rds.1`), a group (the line stops 4px off its border:
  `alb -> asg`, nfw `vpca <-> tgw`), or a pattern `x.*` (every instance). The right side may
  list several: `"a -> b, c"`.
- Pairing: `a.* -> b.*` pairs equal numbers; `a.* -> b` is many-to-one; `a -> b.*`
  one-to-many. Each pair is its own line, each labelled — unless `trunk: true`, which
  merges many-to-one into one stem (nfw `nat.* -> igw`) or forks one-to-many from one
  stem (gwlb `igw -> gwlbe.*`; into group boxes, nlb-mtls `nlb -> besg.*`), label and
  badge drawn once. A trunk onto (or out of) one group meets it at one point, the group's
  center on its facing side (row / column center), as one HVH (VHV) stem — also when the
  group is an overlay whose rows cover the other ends' (`task.* -> aurora` with Aurora an
  overlay over `db.*`; `svc -> db.*` out of an ECS service overlay over `task.*`). Without
  `trunk` each instance runs straight into the overlay at its own row, which reads as
  "AZ 1 task → writer only". When the trunk cannot form (a `shape: H` / `V`, or other ends
  on both sides of the group), each instance keeps its own line and the engine warns
  `trunk: true not drawn, each instance keeps its own line — <why>`. Whatever shape its lines take, a trunk's shared end leaves (enters)
  one port: two VH from a source whose facing side is taken run down one stem
  (serverless `sfn -> reserve.*`), with no `from_offset: 0`. A branch always reaches the
  stem: when the first instance has to take another shape (an HV into the TGW's bottom),
  the others are drawn onto its line where they meet it (or, failing that, whole with
  their own arrowheads); check_layout flags a line end left on nothing (LOOSE END). Lines that are not a trunk
  never share a run: when the instances' bends would put their legs on top of each other
  (the target past every source on one side — `ec2.* ..> cw` with CloudWatch in a
  bottom-aligned flow column — or one source to targets all on one side), each instance
  gets its own lane, 12px apart and ordered so they don't cross, and the gutter grows by
  12 per extra lane. A line drawn in another shape than its rule's (a detour `UHVH` /
  `UVHV` back into a node, or an alternative) never lands on the port another line uses on
  that side: it takes its own, 12px past theirs toward its other end (alb → ec2.2 coming
  back into EC2's right side, where `ec2.2 ..> cw` leaves) or past them on the far side,
  whichever keeps its leg off the lines already drawn from there, and a detour onto such
  a side is drawn only when no other shape is clean; nor does it land on a port another
  fallback already drawn there took (two lines that both fall back to a VH out of one
  node's bottom leave 12px apart, not as one stem). A fallback that would cross a line out
  of the same node, or lie on one line with another flow's piece, comes after the other
  clean shapes, level with a detour; one with no port of its own left on the side (a
  fourth line onto a 48px side) is drawn only as the last resort and warned about
  (`no room for a port of its own`). Two different lines on one run are a `LINE ON LINE`
  problem — an arrow into a node's port and the next flow out of that same port included,
  and two edges out of (or into) one port that share its stem — and so are two spec lines
  with a piece each on one line less than 16px apart (24px with a third line crossing the
  gap): read as one straight line, the two flows join through the gap (one out of a
  port to the left, the other 12px beside it to the right; a gap of exactly 16 or 24px
  is not under the limit); layout.py's feedback widens the gap along that line where
  they part, so the fallback can take its planned shape, except a gap between two ports
  of one node, which no track sets. A feedback round that takes a document past the
  1800px width warning to redraw missed shapes is not kept over a round under it with
  no more check problems, however many shapes it redraws.
  For the instances of one `.*` line on one run, write `trunk: true` when they are meant
  to merge. Lines that meet one side of a group at one point (a group end takes the other
  end's coordinate where it faces the side, else the group's row / column center) are
  split as on a node's side, two ±8 (±10 on top / bottom) apart, more 12px apart, in the
  order of their other ends; on a tie (two other ends on one row) the nearer one takes
  the point toward the side both come from, and of every order the one whose routes
  cross least wins, so no two of them cross beside the border; a `to_offset`
  (`from_offset`) moves an end's own point that far along the side and keeps it for the
  end: from that point on a box group, and from the center of an overlay group (`over:`),
  which spans its members' rows (`to_offset: 0` is the overlay's center, not the other
  end's row).
- `label`: protocol and port, 10px squid ink (`"HTTPS :443"`). `verb`: a verb or
  attachment type, 10px grey (`DNS 조회`, `VPC attachment`). The loader rejects either one
  when a phrase in it, 3 characters or longer, scores ≥ 95 against a `service/` or
  `resource/` icon (SERVICE AS TEXT; `AWS Direct Connect`) — make it a node. Names the
  loader lets through — shorter ones (`S3`) and short forms that score lower (`IGW`,
  `ALB`) — must become nodes all the same: look for them yourself.
- Step badges: `step: n` (first instance only), plus `step_each: true` (every instance),
  or `steps: {gwlbe.1: 4, gwlbe.2: 4}` per instance. Every number needs exactly one
  `note.steps` row and the reverse (the loader checks). A line two flows cross in the
  same direction takes a list, `step: [4, 7]`, one badge per number, placed apart along
  the line in number order (`steps:` per instance takes lists the same way). Flows that
  cross it in opposite directions, or where one turns back and the other goes on, get a
  line each between the same two nodes (`a -> b` and `b -> a`, or `<->` and `->`), each
  with its own badge: a badge list on a two-way arrow does not say which way each flow
  goes.
- `step_at`: `mid` (default: the longest piece), `start`, `end`, `gap` (the piece outside
  every container), `stem` / `branch` (trunks), or `[x, y]` expressions. `label_at`: auto
  (above a horizontal piece, right of a vertical one; with a badge on the piece the two
  sit side by side above it), `above`, `below`, `left` / `right` (vertical pieces), or
  `{x, y, anchor: start|middle|end}`. Leave it on auto: labels go above a horizontal line
  (beside a step badge on the same piece) and right of a vertical one. Without room there
  the engine puts the label on its line over a background rect in the top layer, then
  (last) on the other side, and warns either way — widen that side (`min_gap_before`,
  `pad`, `min_w`); left on the other side it is an R-label L1 violation. A side you
  write in `label_at` is taken as given and not judged by L1. Ask for `below` / `left` only when the PNG shows the auto label read as
  another node's caption (an attachment label right under a route table's sub-caption), and
  check every mode again; often the cleaner fix is to put the label on another line of the
  same attachment type (`templates/dx-vpn-tgw.layout.yaml`: "VPC attachment" on the Dev VPC
  line, clear of the DXGW line beside the Prod VPC one).
- The shape is picked by rule (straight when the ends share a row or column, else HVH /
  VHV / HV / VH by which sides are free; headless spokes from one node up — or down — to
  both its left and its right are all VHV, so a hub's two sides mirror; a spoke forced to
  another shape takes no part, a spoke forced VHV does). Other diagonal lines, arrowed ones
  included, between one node (the hub) and other ends above it — or below it — on both
  its left and its right mirror too. Where the other end lies picks the hub's side, not
  the line's direction: a line to or from an end above the hub meets the hub's top, one
  to or from an end below it the hub's bottom. Each turns at the other end's row into
  that end's facing side (VH out of the hub, HV into it), so a hub with lines into all
  four quadrants draws a cross (`tests/corpus/sides/hub-cross.layout.yaml`). On a hub
  side that holds only these lines the two inner ones sit ±10 from its center, and more
  lines on one half take ports 12px apart outward; a side shared with another line is
  split as any node side.
  A line takes part only when the hub's boxes hold its other end too, that end's facing
  side is free (a group end only when the group spans one row), no node lies on either
  leg, and its corner lies in no box that holds neither end. A hub placed with `on:` or
  `xy:`, a `fork` line and a line with `shape`, `from_side` / `to_side`, `from_offset` /
  `to_offset`, `bend_x` / `bend_y`, `points` or `trunk` take no part. The rule applies
  only when lines that pass all this are left on both the left and the right of one hub
  side. When any of that side's mirrored lines does not draw clean (a leg over an icon,
  text, a header or a border, a short arrow, or a leg another line would read as one
  with), all of them go back — two on the left and one on the right: all three — each to
  the shape the rules above gave it (HVH, VHV, HV or VH).
  Override only when the render shows a bad path:
  `shape: H|V|HVH|VHV|HV|VH`, `bend_x` / `bend_y` (an expression or `gap`), `from_side` /
  `to_side` (`left|right|top|bottom`), `from_offset` / `to_offset` (px along the side),
  `points: [[x, y], …]` (the whole polyline, ends included; `e:` still names the ends).
  A side must leave along the shape's end piece (`HVH`: `left` / `right`, `VHV`: `top` /
  `bottom`, `HV`: horizontal then vertical); the loader rejects a mismatch. A `shape: HVH`
  (`VHV`) whose two ports come out level has no leg: it is drawn straight and warned about
  (`refusing the requested shape: HVH, drawn H — its ends are level`); move
  one end with `from_offset` / `to_offset`, or drop `shape`.
  One side alone (`from_side` or `to_side`, no `shape`) fixes that end and leaves the other
  end's side to the engine, which takes the fewest bends: when the given side faces the
  other end, one bend into the other end's facing side (`from_side: bottom` toward a node
  lower left: down, then across into its right side — VH; `from_side: left`: across, then
  down into its top — HV; `to_side` alone the same from the far end), if that side holds no
  other line and the line is clean, reads apart from every other line and crosses no more
  of them. Lines leaving one node side with the same hint change together or not at all.
  The engine then draws the spec both ways and keeps the one-bend drawing only when the
  whole of it is no worse: no more check problems or rule violations, no new warning, no
  larger canvas, no smaller text (the report names the lines drawn with one bend after
  `bends:`, or says why they were not; `--no-check` draws none). Otherwise the
  two-bend shape through the same kind of side at both ends (VHV for `top` / `bottom`, HVH
  for `left` / `right`), the shape the engine keeps room for either way. To hold the
  two-bend shape, give both sides, `shape`, or `bend_x` / `bend_y`; an offset on the free
  end, `trunk: true`, a free end that is a box (a group), and headless spokes fanning
  between one node and nodes on both sides keep it too. A spec that places anything by
  coordinates (`raw`, an edge's `points`, a `step_at` / `label_at` point, a node's `xy`)
  gets no one-bend line at all: what was placed against the two-bend line (a branch
  joined to it, a badge beside it, a junction dot) would stay behind, and the report says
  `bends: not tried, the spec places … by coordinates`. A side that an earlier
  line left for its one-bend shape still counts as taken for the lines after it (a
  conservative limit: such a line keeps its two bends).
  The same side at both ends of a `HVH` / `VHV` (`from_side: right, to_side: right`)
  draws an out-and-back on that side without `bend_x`: the leg sits at the nearest spot
  past both end segments that clears the labels along it, ≥ 12 from parallel borders and
  inside the box holding both ends (or the canvas) — on `top`, below that box's header
  (badge, title, CIDR), so the leg and its label never sit in the header row. The engine
  reserves that room, and the line's label beside the leg, between each end and that box's
  border (header) on that side — nothing between the two ends (a labelled leg runs outside
  boxes holding one end only, such as two AZs; a `bend_x` / `bend_y` expression places it
  yourself and reserves nothing); a refused one says which `pad_<side>` to give the box.
  The ends must differ along the leg: `left` / `right` at both ends needs them on
  different rows, `top` / `bottom` on different columns — the loader rejects ends sharing
  a row (column) and names the sides that work (`top` / `bottom` with `shape: VHV`).

```yaml
# from: slides/nfw-reference-architecture.layout.yaml
  - {e: "vpca <-> tgw", step: 1}
  - {e: "tgw <-> eni.1", shape: VH, verb: VPC attachment, step: 2, step_at: start}   # up / down around the Firewall RT
  - {e: "tgw <-> eni.2", shape: VH}
  - {e: "eni.* <-> fwe.*", step: 3}
  - {e: "fwe.* -> nat.*", step: 4}
  - {e: "nat.* -> igw", trunk: true, step: 5}
```

## note

One of `steps` (the step legend, `[hop, description]` per badge number, in order),
`summary` (one line) or `rows` (`[label, text]` pairs); `steps` may also take a
`summary`, drawn as the legend's first line: the design intent in one sentence. In
`steps`, a `{flow: "name"}` entry heads the rows of the flow that follows it (two flows
in one drawing); a step row must follow it, so two headings in a row or one at the end
fail to load. Plus `place: auto|panel|pane|lines`
and `width` (a pane's px). The note's text takes room like any other: a long row widens
the bottom panel and so the canvas, or deepens a pane — in a document that lowers the
text size in a 1200px column (R-fit), and `--explain` shows it only as wider gaps. Aim for
a short hop and a description under ~40 characters per row. What a step must say comes
first (guide, "Step legend": the route with its CIDRs, what happens at the hop, the
return path where it matters): when that runs longer in a document, keep it, let the
steps take the left pane (`place: pane` — a long row deepens it instead of widening the
panel) when the pane sits in room the drawing leaves free or the canvas with it stays
within 1200px (a pane that moves the Cloud right widens the canvas by its own width),
or split the diagram, and clear R-fit again. Detail beyond that goes in the
text around the figure. On a slide's plain lines the hop and its description are joined by
one space (`EC2 → TGW ENI App RT 기본 → TGW` reads as one path), so end each hop with a
colon (`"EC2 → TGW ENI:"`) or put the description in parentheses; the same rows then read
in a document panel and on a slide (the templates do this). An abbreviation you define in
a `rows` note is lost when you switch it to `steps`: spell it out in the step text, or
use the short form only where a node label already shows it. Leave `place` on auto: a document with steps gets a left pane
when the drawing is taller than 0.7 × its width or something left of the Cloud leaves
room above it, and the pane does not take the canvas past the width at which the text
meets the target (a pane that moves the Cloud right widens the canvas, and width alone
sets a document's text size), else the bottom panel; a slide gets a pane when it fits the slide's width
and height, else ≤ 3 plain lines, never a panel. Either pane is dropped (with a warning)
when it would push what sits under it more than 40px down. That is the first choice:
while R-fit remains the engine also draws the other place and keeps it when it scores
better, so the `note:` summary line names the place that stands.

```yaml
# from: gwlb-reference-architecture.layout.yaml
note:
  steps:
    - ["IGW → GWLBe", "IGW 엣지 RT가 App 서브넷 CIDR(10.0.1.0/24, 10.0.2.0/24)을 같은 AZ의 GWLBe로 보내, 들어오는 트래픽이 EC2보다 먼저 검사 경로로 갑니다."]
```

## request

Optional. The request list of SKILL.md step 1, written before the rest of the spec: what
the reader must find, which flows there are and the medium. The engine compares the
drawing with it; a spec without `request:` draws and reports as before.

```yaml
request:
  medium: document              # document | slide | both
  items:                        # what the reader must find; has: spec ids or "a -- b" lines (any op, either way)
    - {what: "us Prod VPC attached to production", has: "pvu -- spu"}
    - {what: "Network Firewall in each Inspection VPC", has: [fwu, fwe]}
    - {what: "IGW → Internet in each Region", has: ["igwu -- inu", "igwe -- ine"]}
  flows:
    - {what: "1: us Prod EC2 → eu Dev EC2 (dual-hop)", path: [ec2pu, spu, cwu, fwu, cwu, cwe, fwe, cwe, sde, ec2de], steps: [1, 6]}
    - {what: "2: eu Dev EC2 → Internet (send-to)", path: [ec2de, sde, cwe, fwe, nate, igwe, ine], steps: [7, 11]}
    # flow 2 goes back over sde -- cwe (the other way) and on from fwe to nate (flow 1
    # turns back there): each flow gets its own line for those pairs, one picture still
```

- `items[].has`: a node id, a group id, a `*` pattern, or a line `"a -- b"`; one or a
  list. A line matches an edge between the two in either direction, whatever its
  operator, and an end that is a group also matches an edge ending inside it. Write
  `what` in step 1 and add `has` as you give the nodes and edges their ids.
- `flows[].path`: the node and group ids the flow passes, in order, from the request's
  first node to its last (no `*` patterns); `steps: [first, last]` is the range of its
  badge numbers. Every neighboring pair of the path needs a line, except at the two
  ends: a first node followed by a group that holds it, and a group followed by the last
  node it holds (EC2 → its VPC, VPC → its EC2), count as joined. A middle pair needs its
  line even inside one group.
  Every badge of the range, each line of a `step_each` number included, must sit on a
  line of the path, rising along it; a number on several lines ends at the last of them
  before the next number starts. Going straight back over a line (A → B → A) is one
  hop. When two flows' paths hold the same pair, the check passes with one line that
  carries a badge of each (`step: [a, b]`), or with a line per flow; draw a line per
  flow when they go opposite ways (see Step badges).
- The `request:` line echoes each flow as its first and last id and its step range;
  check those ends against the user's request.
- `medium` must agree with the spec's `mode` (or `--mode`); `both` agrees with either.

Each mismatch is a `REQUEST` line and counts as a problem, so the last line cannot be
`Layout OK` until the drawing holds every item: a `has` target that is not drawn, a
path pair with no line, a badge off its path, a medium that differs. An id in `has` or
`path` that the spec does not define is reported the same way, not as a spec error: the
drawing is still written. Badges missing from a range are reported as ranges (`steps
7–11 have no badge`). Only a malformed `request:` is a spec error, and so is one with
no medium, no items and no flows (`medium: null` included).

The engine sees presence and connection only. Whether a line really is the attachment
its `what` names, or a label says what the request meant, is still yours to check
(SKILL.md step 7). Change `request:` only when the user changes the request.

## Expressions and raw

Hints that take a position (`bend_x`, `bend_y`, `points`, `step_at` / `label_at` `[x, y]`,
`raw` placeholders, and a node's `xy` within the subset above) take a number or an
expression, each with an optional `±n`:
`<id>.(x0|x1|cx|y0|y1|cy)` (a node's icon box, a group's rect), `<node>.label.(…)` (its
label stack), `col.<track>` / `row.<track>` (a track center), `gap(<a>,<b>)` (the middle
of the widest free corridor between two tracks of one axis). Examples: `"besg.1.x0-22"`,
`"res.1.y0-36"`, `"gap(br,ext)"`.

`raw: [{layer: below|above, svg: '…'}]` adds an SVG fragment of the draft subset with
`{expression}` placeholders — for a mark nothing above can say; prefer `sub` for text.
`- {layer: above, svg: '<text x="{alb.cx}" y="{alb.label.y1+16}" font-size="10" text-anchor="middle" fill="#545B64">internet-facing</text>'}`
Raw text without `font-size` starts at 16px and scales with the other fonts.
A parent `<g font-size="…">` is flattened onto its text before checking/export, so
inherited sizes and explicit overrides use the same multiplier.

## Running it and reading the output

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/layout.py arch.layout.yaml -o arch.draft.svg   # --explain, --mode slide, --title / --no-title
```

`--explain` also prints, per track, the chain of constraints that set its position (the
draft is still written).
PyYAML is needed for `.yaml`; without it run `uv run --with pyyaml python ...`.

- Text is measured at the reader's size: the smallest drawn font on a fitted 16:9 slide
  (target 10pt, floor 8pt), or in a 1200px document/web column without enlargement
  (target 10px, floor 8px). `text_scale: auto` enlarges all fonts together and lays out
  again, at most twice, by `min(1.8, target / actual)` each time, rounded to integer px (each step grows the smallest text by at least 1px).
  It keeps the previous result if text becomes smaller or check/other rule counts increase.
  `text_scale: off` preserves the original layout; a number fixes the multiplier and
  disables retries. Text still below the floor needs a split diagram, in the medium the
  user asked for (`text_fit.md`, "The tuning budget").
- **Spec errors** (exit 1, nothing written): one line each, located — `nodes[1] alb: icon:
  alias 'alb' has no match scoring ≥ 95; write the full ref — candidates: …`, then `N
  problems in the spec`. Fix them all, re-run.
- **Summary**: `draft:` path, `canvas: W × H (mode); smallest text Fpx → Npx in a 1200px column (target 10)`
  for documents, or `on a 16:9 slide the smallest text (Fpx) → N pt` (the smallest
  font-size the draft draws, at the size svg2pptx gives it; `SLIDE TOO SMALL` under 10pt),
  `note:` place and size, `icons`, `alias` resolutions, `warning:` lines (read them —
  an LB inside a template, note text past the canvas, a phase-2 key drawn another way;
  `drew X instead of Y`: something blocks the planned shape — the engine re-solves with
  the gaps the edge spans widened (a feedback round, even when the check is clean) and
  keeps the warning only when that didn't help. The engine then takes back room the
  chosen drawing does not need, one gap at a time, and keeps a redraw only when it is no
  worse: the canvas smaller on one side and no larger on the other, the text no smaller,
  no more check problems, rule violations or solve warnings, no line shape, label or
  badge worse off. A redraw that gains height alone (an AZ gap, or a document whose text
  meets the target) must also bring no new warning on any line and no line newly through
  a box. It is not tried at all when the spec places something by coordinates (`raw`, an
  edge's `points`, a `step_at` / `label_at` point, a node's `xy`): such a thing stays
  where the spec put it while the rest moves, and no check relates the two. The drawing
  is then the chosen one and the summary says `az gap: not tried, the spec places raw,
  xy by coordinates` (or `feedback: room on y not taken back, …`). Two kinds of room,
  each with its own line:
  `az gap: room between stacked AZ boxes taken back … (az.1 | az.2 126 → 119, waz.1 | waz.2
  110 → 16; 1315×1598 → 1315×1497)` — in a document, the AZ gap of a pair with no node
  standing in it, each pair with the distance drawn before and after (at most 8 redraws);
  `feedback: room added for check problems taken back … (5 dropped, 3 narrowed; 1596×1630 →
  1510×1534)` — the room the feedback rounds added (at most 24 redraws). When the text is
  under the target (or a slide too small) that is room on both axes, since a smaller
  canvas is larger text. In a document whose text meets the target it is room on y only:
  the width sets the text size, so only height is left to gain. A slide at its target is
  left as drawn. `--no-check` skips both. Run `--explain` to see
  which tracks coincide, then separate them with `min_gap_before`; when Y was your own
  `shape` / `from_side` / `to_side`, the line goes on with `refusing the requested …`, what
  blocked it (`bend_y tgwa.y0-60 = 148: LINE OVER TEXT '10.1.0.0/16' of svcs`) and what to
  try — the nearest clean `bend_y: tgwa.y0-27 (= 181; …)`, widening the gap between the
  ends, or for a same-side out-and-back `give <box> pad_right`; a refused request runs no
  re-solve of its own). Your own `bend_x` / `bend_y` drawn although it hits something says
  what (`LINE OVER ICON of S3 gateway EP (Consumer A VPC), LINE OVER TEXT 'S3' of S3 (best
  of the candidates)`) and
  `try bend_y: row.main+76 (= 346; row.main-90 = 180 now), the nearest clear value`; a
  `points` line whose inner piece hits something gets `points: …; try points: move the
  horizontal piece at y=80 (points 2–3) to y=53`. A line over a caption or a box title
  (`LINE OVER TEXT …`, best of the candidates or a refused shape) with no such value gets
  one the engine drew again from your spec and found clean (that warning gone, no new
  rule violation): the field that moves the piece over the text (`from_offset` /
  `to_offset` within the end's side for an end piece, `bend_x` / `bend_y` for the middle
  one), else a move of the text's owner off the line (`nodes[8] rtvpc (VPC RT): dx: 11`,
  `cols: {id: rtvpc, min_gap_before: 171}`), as `try <change> (<value> now) — drawn again,
  the line clears '<text>'` (a refusal: `the requested VH is drawn`). With none it says
  `no value: <why>` (a trunk line, the text's owner is an end of the line, none of the four
  nearest changes clears it) and keeps the general advice. A change a single build already
  turns down ends `in one build` (`… (2 checked in one build, none drawn again: …)`): it was
  not drawn again in full, so feedback rounds might still clear it. When nothing else is
  offered, apply it and run again before giving up on it. `SLIDE TOO SMALL` names the note first
  when it is what adds to the overflowing side (`note: {place: lines}` for a pane, shorter
  steps for note lines), and a gap hint (`min_gap_before`) on an auto-scaled drawing adds
  the `text_scale` it was measured at.
- `selection: default kept; evaluated N/M candidates`: when the rule checker flags the
  draft, the engine tries alternative drawings (other shapes or moves for the flagged
  edges) within a budget of M and keeps one only if it scores better. N is the number of
  candidates it evaluated; `default kept` means none scored better, and
  `selection: candidate i (…)` names the one it kept. N = 0 does not mean the draft is
  clean: it can also mean no automatic candidate applies to what was flagged (an R-twin
  row order, an R-fit text size), so the `rule:` lines stay — fix those in the spec as
  their `try:` / hint says. The line itself needs no action.
- `check: …` lines: what the engine already widened or repaired on its own — e.g. `line
  leaves box (vpc bottom): App → VPC bottom ≥ 94` when a route went round the outside of
  the box both ends are in (or `line off canvas (canvas top)` past the canvas edge): it
  grew the room on that side so the route runs inside. A round never trades a slide that
  fits for one under 10pt.
- **Problems**: `check_layout.py`'s message, then up to three lines — `fix:` the draft
  coordinate correction (spec path: ignore it; it applies only once you edit the draft),
  `spec:` the spec items behind the problem (`edges[3] alb -> asg (ALB → Web ASG) (label)`), `try:` the
  spec change to make (`label_at: …`, `shape / bend_x / …`, `dx / dy` (a flow-column
  node: `dx` and the column's `flow` / `align`), `pad / min_w`,
  `cols: {id: app, min_gap_before: 140}`; for `LINE LEAVES BOX` / `LINE OFF CANVAS` the
  room that side of the box needs, `groups[0] cloud (AWS Cloud): pad_bottom: 41`). `SLIDE TOO SMALL` lists the constraint chain of
  the overflowing axis.
- **Rules**: `rule: R-flow F3 …` and the other `rule:` lines judge the written draft.
  Each remaining enabled-rule violation also has a `warning: unresolved R-flow F3
  (edges[2] (ALB → App 1), edges[4] (App 1 → Aurora writer)); spec hint (not a guarantee): …`
  in the summary. It names the owners and reuses their existing spec-fix hints; if none
  applies, the warning says why.
  Messages name what they point at as the drawing shows it, so you can find it in the
  picture and in the spec: a line by its spec entry and its ends' labels (`edges[2] (ALB →
  App 1)`; the instances of one `.*` entry share its `edges[k]`), a node by its label and a
  box by its title, with the boxes that tell copies apart when a label repeats (`NAT RT
  (Availability Zone 2)`, `TGW ENI (Inspection VPC, Availability Zone 1)`), and where a hint
  says what to edit, the spec entry and id first (`nodes[2] db db.2 (Aurora reader 2): dy:
  32`). Owner ids such as `edge:3` or `node:nat.2` are draft element ids (`<g id>`), for
  tools only; only `check_layout.py` run by itself on an SVG, with no spec to name it from,
  shows a box as its drawn title and owner id (`box 'Data' (group:datasn.2)`). The reason
  text of an engine warning or `--explain` line (what moved a node, what keeps a gap) may
  still name nodes and boxes by their spec ids (`landed on box cloud`, `flow pitch 100 acm ↓
  cw`): search the spec for them.
  F3, F4, F5, F6 and L1 lead with a value to write, or with `no value: <why>` when
  there is none:
  - F3: the nearest `bend_x` / `bend_y` / `from_offset` / `to_offset` / `points` move of
    one piece of either line that takes the crossing off the bend or end and keeps every
    other tier-0 test on this draft (`edges[3] (A → C) from_offset: 16`). No value when both lines
    belong to a trunk or a `.*` line drawn several times (one value would move all its
    lines), or when no one-piece move within 160px clears.
  - F4: one or two node moves, each drawn again from your spec (feedback rounds and text
    scale included) and kept only when that F4 is gone: the `dx` / `dy` of the node the
    arrowhead also points at, or the `xy` of a node pinned on it (`nodes[2] s (Standby):
    xy: [q.cx+63, q.cy]`). No value when none of the six nearest moves clears it.
  - F5 / L1: a `label_at: {x: <end>.cx±n, y: <end>.cy±n, anchor: …}` or `step_at:
    [<end>.cx±n, <end>.cy±n]` on one of the edge's end nodes (L1: above / right of the
    line only). No value for a line drawn on several instances (one point would stack
    their labels), or when no spot beside its own line clears the others.
  Try the suggested spec change and draw again to check it.
  They are report-only: they change neither the draft nor the exit status. The last line
  starts with `Layout OK` (exit 0) or `N problems` (exit 1), followed, when needed, by
  `— 3 rule violations remain (R-flow F3 ×2, R-flow F5 ×1): fix them with the spec hints before delivering`.
  Change the spec and re-run until `Layout OK` **and no rule violations remain** (the
  two other ways to deliver, each with R-fit as the only rule left, are the 8pt
  exception for a slide the user asked for and the document floor exception:
  `text_fit.md`); see "What to try for a rule" below.
  R-fit alone is a text-size issue, with a budget of tuning re-runs: `text_fit.md`
  ("Document R-fit", "The tuning budget"). A rule checker error also appears
  in the last line; resolve it before delivering. Then look at the PNG.
  The same spec always gives a byte-identical draft.
- **Request and story lines**, after the `rule:` lines and before the last line, in this
  order. None of them changes the draft.
  - `REQUEST …` lines: one per mismatch between `request:` and the drawing; each counts
    as a problem ("request" above). Then one `request:` line with the totals and each
    flow's ends and steps.
  - `steps:` and one line per badge number: the line the badge sits on, by its two ends,
    next to the legend row for that number. Nothing is judged; compare the two yourself.
  - `story:` lines: two consecutive steps whose lines do not meet through a line without
    a lower step. Either the badge is on the wrong line, or the later step starts
    another flow or a setup action — then say so in its legend row.
  - `no line:` the nodes that no line reaches, themselves or through a group that holds
    them (route tables with `for:` left out). Information only: many nodes rightly have
    no line (ACM, CloudWatch); check each against the request list.
  - `next:` exactly one line, the one action to take now (`text_fit.md`, "`next:` lines").

### What to try for a rule

For a remaining rule, use its named owners to find the spec items and try these existing
keys (syntax and constraints: ["edges"](#edges)). Check the PNG after the rules pass;
moving a label must keep it visibly attached to its own flow.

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
| R-border B5: two boxes' borders touch or run side by side | The two boxes are not nested, so a gap must show between them: add `min_gap_before` on the column or row between them (the `try:` names it and the amount), or lower the `pad` of the overlay that reaches the other box. An overlay may cross a box; its border must not run along that box's border. The engine already parts an overlay from the boxes and the other overlays beside it (`over:` above, per axis), so this is left for the pairs it leaves out there whose borders still come within 8px. |
| R-rt RT1–RT5: table association is unclear | Check `for:` / `via:`; move the table's `at` tracks or `dx` / `dy` beside its associated lines/subnets, within their bracket and clear of other flows. |

## Common patterns (all from `docs/examples/specs/`)

- **Long pipeline** (serverless-order-pipeline; more than ~8 nodes in one row): fold it into
  lanes. A lane is one main row read left → right plus the helper rows it needs (a node
  above or below the line, such as an authorizer or a payment step, or a VPC's AZ rows);
  every lane shares the same columns. The wrap edge from the end of one lane goes back left
  in the corridor above the next lane's main row (`shape: VHV, from_side: bottom, to_side:
  top`; the router finds the bend and reserves the corridor — give `bend_y` as the gap
  between the previous lane's main row and the next one's only when you must pin it). Put
  side nodes in empty slots of an existing row rather than in a row of their own, so no
  row is left mostly empty, and fill a row's slots from the left with none empty between
  (the top row's regional services). A row of its own is fine when it adds no height: AWS
  WAF sits under CloudFront in the global strip, on a `waf` row inside the request →
  analytics wrap, because CloudFront → S3 leaves upward through `[edge, web]`. The shared
  columns take the widest pitch any lane needs, and a VPC lane's rows usually set it: keep
  the labels in the VPC short and put a long one on the hop with room. A HVH reserves its
  label's run before the bend (`proxy -> writer.1` is `shape: HV`, so "PostgreSQL :5432"
  sits on the proxy's own row), and an overlay over both AZs keeps its left edge right of
  each crossed subnet's header — an empty strip in every one of them — so the Aurora
  cluster has none: an `Aurora writer` in AZ 1 and an `Aurora reader` per AZ, the DB
  subnet `span`ning both DB columns so the two AZs match. A per-AZ fork is `trunk: true`
  (one stem from one port, forking to each AZ). layout.py warns past 1800 px wide.

- **AZ template** (nlb): `az` with `per`, subnets `in: az`, nodes `col:` only, an ASG
  overlay over both EC2 columns and one arrow into it; the LB (`in: vpc, at: [pub, main]`)
  and the IGW (`on: vpc, at: [igw, main]`) on the gap row.
- **Regional services row** (alb, nlb): a flow row, services `in: region, row: svc`, Route
  53 `in: cloud, at: [r53, svc]` (global); as a column instead, on the AZ slots (nlb-mtls
  `at: [svc, az1]` …) or, evenly spaced and free of the AZ rows, a flow column `{id: svc,
  flow: 110}` beside the VPC with services `in: region, col: svc` and Route 53 `in: cloud,
  col: r53` on `{id: r53, flow: true, align: top}` (slides/alb).
- **Trunks**: merge `nat.* -> igw`, fork `igw -> gwlbe.*`, both `trunk: true`.
- **Numbered flow** (gwlb, nfw, tgw): `step` on the edges + `note.steps`.
- **Hub and topology** (tgw): `--` edges, `at: [b1..b2, main]` under two spokes, route
  tables as nodes with routes in `sub` and `for:` every attachment of their TGW (its only
  table), `step_at: gap` for a badge between Regions.
- **TGW route tables beside their attachments** (nfw slide): a column for each table on the
  TGW's row — `rtsp` between the spoke VPCs and the TGW, `rtfw` between the TGW and the
  inspection VPC — `shape: VH` on `tgw <-> eni.*` so the inspection lines leave the TGW's
  top and bottom around `rtfw`; each table says which attachments it is associated with,
  `rtsp` `for: [vpca, vpcb]` and `rtfw` `for: [eni.*]` (centralized-egress: `for: [enia.*,
  enib.*]` and `for: [seni.*]`, the TGW's lines from the TGW ENIs). Neither the document
  nor the slide needs an empty column: the engine keeps the Spoke RT beside VPC A and VPC B
  (diagonal neighbours) on x, since apart on y the table would sit in the spoke column
  between the two VPCs, left of their lines to the TGW (the slide titled or not, and as a
  document). The nfw document example takes the narrower form: `rtsp` at `[spoke, main]`
  between VPC A and VPC B, the spoke lines `shape: VHV` with `from_offset: -60` into the
  TGW's top and bottom so the table sits inside their bracket, and `tgw <-> eni.*`
  `shape: HVH` with `bend_x: "rtfw.label.x0-14"` so the inspection lines bend just left of
  the Firewall RT.
- **Two VPCs** (gwlb): two `vpc` groups in one Region, each with its own `az` template.

```yaml
# from: alb-reference-architecture.layout.yaml
rows: [{id: svc, flow: 160}, az1, main, az2]
  - {id: acm,   icon: service/AWS-Certificate-Manager, label: ACM, sub: HTTPS 리스너 인증서, in: region, row: svc}
  - {id: rds,   icon: service/Amazon-RDS, label: {1: RDS Primary, 2: RDS Standby}, in: dbsn, col: db}
  - {id: alb,   icon: resource/Elastic-Load-Balancing_Application-Load-Balancer, label: ALB, in: vpc, at: [pub, main]}
  - {e: "rds.1 ..> rds.2", verb: 동기식 복제, label_at: left}
```

## What the engine cannot do yet, and the way out

- **Slides from a document spec**: `--mode slide` uses slide spacing but shortens nothing;
  the document examples come out at 7.4–8.2pt. When the user asked for a slide, write a
  slide spec (short labels and captions, a note of ≤ 3 short lines, the services row as
  a column), or take the draft path from `docs/examples/slides/`.
- **A bus with drops** (`fork: bus`, phase 2) is drawn as a trunk fork with a warning;
  bedrock-dx draws its buses as `points` edges, one per segment.
- **Gateways on a top / bottom border**, border nodes inside a template, nested or
  multi-row templates, emphasis size (64), a TGW route table drawn as a table:
  not in the engine. Multi-account diagrams need no layout of their own: `account` boxes
  nest like the other groups (see "groups").
- **Cloud WAN**: the engine draws the core network as a `cloudwan` group with `over:`
  (its dash pattern is a guess: the guide gives none) and everything else from ordinary
  nodes, groups and edges (guide, "Common diagram types", Cloud WAN, engine path). It
  does not draw a segment row box across Regions or a junction dot where an attachment
  crosses it; a request that needs those takes the draft path.
- **No key picks the label / badge piece** beyond `step_at` / `label_at`; **no key aligns a
  node to another group's side**; `gap()` treats every icon footprint as an obstacle.
- **`points`** reserve no space (widen with `min_gap_before` / `pad_top`) and cannot use
  `*`: write one edge per instance (bedrock-dx).
- **Extra rows between the AZs** keep the full AZ gap when a node stands in it (on a
  column the AZ boxes cover), so such a layout comes out larger than a hand-drawn one
  (bedrock-dx). Slides keep it in every case.

The way out, in order: (1) spec hints — `shape`, `bend_x`/`bend_y`, `from_side`/`to_side`,
`step_at`, `label_at`, `min_gap_before`, `pad`/`pad_top`/`min_w`/`min_h`, `dx`/`dy`;
(2) `points`, `xy`, `raw`; (3) edit the generated draft with Edit and
`check_layout.py --fix`, as for any draft. From the first hand edit on, the draft is the
source: do not regenerate it from the spec (that would drop the edits).
