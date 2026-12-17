"""Edge routing for the layout engine (W3): shapes, the space routes need, lines, labels, badges.

    plan(spec) -> [Requirement]                  space the routes need (Spec only)
    draw(spec, geom, skip=None, avoid_headers=None, stems=(), steps=()) -> ([Element], [str])
    shapes(spec) -> {edge n: shape}              the rule-based shape choice plan() and draw() share
    same_side_problems(spec) -> [(where, msg)]   from_side = to_side lines no shape can draw (W1 rejects)

The contract (signatures, z layers, ids) is layout_model's docstring; numbers are layout_const.

Shape choice (DESIGN 4.5) is a pure function of the Spec, recomputed by plan() and draw():
  0. `points` → "P"; `shape`; from_side / to_side imply one (both horizontal → H/HVH, …).
     One side alone leaves the other end's side to the router: the shape is the two-bend
     one through the same kind of side at both ends (VHV / HVH; plan() keeps its room),
     and draw(), for the lines named in Spec.one_bend (layout.fewer_bends names them
     and keeps the drawing only when the whole of it — checks, rules, warnings, canvas,
     text — is no worse than the one drawn without), once every line is drawn, replaces
     it with the one-bend line (_one_bend:
     VH out of a top / bottom or into a left / right side, HV the other way round) when
     the given side faces the other end, no other line uses the free end's facing side
     and that line is clean, runs along or is misread against no other line, crosses no
     more of them and places its label / badge no worse; the other lines stay as drawn,
     lines sharing a bend (one node side, one spec line) change together or not at all,
     and there is no "drew X instead" warning for it. Not for a line
     with shape, both sides, points, bend_*, an offset on the free end or a trunk, ends
     sharing a row / column, a free end that is a group, or a fan of headless spokes to
     both sides from either end (rule 5); and for no line of a spec that places anything
     by coordinates (layout.coordinate_placed: fewer_bends names none).
  1. row ranges overlap → H; column ranges overlap → V (a colspan node covers its whole
     span, a group its track range, a flow-row node its parent's columns; a flow-column
     node, or a box holding only such nodes, sits between rows at its stack's slot,
     Spec.flow_slot: above the parent's first row (align top), below its last (bottom),
     at its middle (center), so it never shares a grid row; two nodes of one flow column
     are apart by stack order).
     Straight edges mark the node sides they use.
  2. (a colspan is caught by 1: its V / H to a node under one of its tracks draws with a
     jog through a free bend, like a VHV.)
  3. both facing horizontal sides free (columns apart) → HVH, the vertical in a gutter.
  4. the target's facing horizontal side taken and its facing vertical side free → HV.
  5. the source's facing horizontal side taken → VH, except VHV when the VH's vertical
     leg would run through a node in the source's column (tgw: a hub's lower spokes
     through its route table) or the source is a hub (both horizontal sides taken) and
     the line is headless topology ("--", "..": tgw's upper spokes). Rules 3-5 give way to
     VHV for headless lines from one node toward one vertical side that reach both its
     left and its right (a fan of spokes), so the two sides mirror (a hub with one free
     horizontal side would otherwise get a VH on one side and a HVH on the other).
  6. otherwise VHV.
  7. hub-symmetry (_hub_pairs): a node's diagonal lines from rules 3-6 toward one vertical
     side that reach both its left and its right (a hub's mirrored pair; arrowed lines
     too, the headless ones rule 5 already fans excepted) become VH out of the hub / HV
     into it, through that side at ±PORT_TOPBOT from its center, turning at the other
     end's row (hub-cross: the edge's four VPC lines as a cross, not a HVH per side with
     legs 12px and 58px off it). Only when the hub's boxes hold the other end, its facing
     side is free (a group end: a one-row group), no node sits on either leg and the
     corner lies in no box of neither end; lines with a hint (shape, sides, offsets,
     bend_*, points) and trunk lines take no part, and a line two hubs could pair goes to
     the hub with more lines left after these checks. plan() keeps the hub's legs clear of
     the other end's boxes (HUG_CLEAR / trunk_clear past the port split), right of a
     header they enter or leave through (past the split too), and a group end's side far
     enough past the hub for the leg's arrow; draw() puts a pair that is not clean at its
     ports, or that another fixed line would read as one with, back to the rules' shapes
     (t.plain, _hub_pairs_back), assigning ports and checking again until none goes back.
  Step-around (line-cross 03): an edge named in draw(steps=) (selection's shape move for a
  line over a node on its own row or column; never an author placement) also gets VHVH /
  HVHV candidates: out of the source's top / bottom (left / right), a lane in the first
  free stretch beyond that port inside the innermost box holding both ends, a leg between
  the ends and into the target's facing side. Its best clean one is drawn; a trunk follower
  of a stepped lead runs its own lane into the lead's leg. No "drew X instead" warning.
plan() also keeps a vertical leg at a node right of the headers of the boxes it enters
or leaves through their top, a HVH label's run before the bend, and an overlay a line
leaves sideways 16 inside its subnets (layout_model decision n).
Trunks: `trunk: true` instances of one spec line with one far end merge (first instance
draws the whole path and the arrowhead, the others stop at the junction); with one near end
they fork (a shared port, one arrowhead per branch). Labels and the badge of a trunk are
drawn once, on its first instance. A follower stopped short for a junction its lead does
not draw (the lead took another shape or bend) is drawn again onto the lead's drawn line —
the candidate that meets it and then runs along it, cut there — or, when none does, whole
with its own arrowheads: a trunk never leaves a branch hanging.
Other `*` instances are separate lines, each labelled.
A `trunk` line whose instances are no HVH / VHV trunk (VH / HV by rule 5) still shares
the port at its common end, so its branches leave as one stem.
Same side: a HVH (VHV) with from_side = to_side on a left / right (top / bottom) side and
its ends on different rows (columns) is an out-and-back on that side; plan() reserves its
leg between each end and the innermost common box's border there (on top: below its
header), or the canvas, nothing between the ends. Ends sharing the row (column) have no
leg to run: same_side_problems() names them and the loader rejects the spec.

Geometry: icon ends at cx ± (S/2 + 4), top at icon.y − 4, bottom at the last label baseline
+ 8; group ends 4 off the border, at the other end's center when it faces the side, else
the group's row / column center. Several lines on one node side split ±8 (left/right) /
±10 (top/bottom), 12 apart from three on; a straight line keeps the center and the others
move ±12; lines meeting one side of a group at one point are split the same way, in the
order whose routes cross least (_group_ports). A shape other than the chosen one onto a
side other lines take gets a port of its own on either end of their row (_end_offs); one
misread against a line already drawn (_conflicts) ranks with the detours, one with no
port of its own left is unclean (_crowded). A bend goes in the free stretch of its gutter
(icons, labels, parallel borders + trunk clearance avoided), preferring a last segment of
arrow_target (48 / 20), else the middle of the free stretch nearest the target. Every
candidate is tested with check_layout's own seg_hits_box against icons, labels and
borders (LINE OVER ICON/TEXT, LINE NEAR TEXT, LINE HUGS BORDER, SHORT ARROW); edges that share a spec line or a node
side try to share one bend. skip={n: k} takes edge n's k-th clean candidate instead.
Feedback's avoid_headers set marks edges whose remaining header crossings must clear
the whole badge/title/CIDR band, including the gaps. Their bend search blocks the band,
and their candidate checks use check_layout's shared B2 predicate.
Lanes: members of such a group whose legs would run over each other at the shared bend
(their spans along the leg overlap by more than K.ON_LINE_RUN; the instances of one
`trunk` line merge on purpose) each take a lane LANE_PITCH (12) apart round the bend
value, lines whose spans don't overlap sharing one, in the assignment with the fewest
lanes and then crossings (EC2 ×2 → a bottom-aligned flow-column CloudWatch: legs 462 and
474, not both 462); plan() reserves the extra lanes in the gutter (lane_counts). Only when
no lane set is clean do they share the bend, which check_layout reports as LINE ON LINE.

Labels and badges (DESIGN 4.6): the line is cut at container borders; the piece is the
longest horizontal one (only vertical pieces → the longest vertical). A line crossing the
AWS Cloud border ranks its piece outside the Cloud above one in the Cloud's bare strip
(Users → IGW), while a piece inside a Region still wins on length (tgw badge 2 at 518). Label baseline y − label_above / y + label_below;
beside a vertical piece x ∓ vlabel_dx (anchor end / start), baseline mid + 4. Badge cy =
y − 14 (vertical: cx = x − 22). A label goes above a horizontal piece and right of a
vertical one, badge or not (beside the badge when it sits on the same piece). Without room
there: on the line itself over a background rect, in the top layer (Z_LABEL_TOP), where no
other connector runs under it if possible; the other side last.
step_at: mid | start | end | gap (the piece inside no container but the ends' common
ones) | stem | branch | [x, y]. On a collision (label ↔ label 4, ↔ border 8, ↔ icon 8,
any line) the text moves 8 px at a time along the piece, then to the other side, then to
the next piece.
"""
from __future__ import annotations

import itertools
import math
import re
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_layout as CL  # noqa: E402
import layout_const as K  # noqa: E402
import layout_model as M  # noqa: E402
from layout_model import Box, Edge, Element, Geometry, Place, Requirement, Spec, TextLine  # noqa: E402

Pt = Tuple[float, float]


@dataclass(frozen=True)
class RoutingAlternative:
    skip: int
    shape: str
    points: Tuple[Pt, ...]


def skippable(edge: Edge) -> bool:
    """Neighbour decisions may not vary an author's explicit placement."""
    return not any(getattr(edge, name) is not None for name in
                   ("shape", "bend_x", "bend_y", "label_at", "from_side",
                    "to_side", "from_offset", "to_offset")) \
        and edge.step_at == "mid" and not edge.points


H, V, HVH, VHV, HV, VH, P = "H", "V", "HVH", "VHV", "HV", "VH", "P"
SHAPES = (H, V, HVH, VHV, HV, VH)
# step-around shapes (line-cross ticket 03): only for the edges selection names in
# draw(steps=); never a spec `shape:`. VHVH leaves its source through a top / bottom side,
# runs a horizontal lane off the source's row, a vertical leg in the gutter and into the
# target's facing left / right side (HVHV the other way round); bend = (lane, leg).
VHVH, HVHV = "VHVH", "HVHV"
STEPS = (VHVH, HVHV)
ALTERNATIVES = {H: (HVH, VHV), V: (VHV, HVH), HVH: (VHV, HV, VH), VHV: (HVH, VH, HV),
                HV: (VH, HVH, VHV), VH: (HV, VHV, HVH), P: ()}
HORIZ = ("left", "right")
VERT = ("top", "bottom")
MIN_SEG = 12          # shortest headless end segment (ex tgw spoke stubs 226 → 214)
NUDGE = 8             # bend / label / badge step (DESIGN 4.5-4.6)
OVERLAY_EXIT = 16     # overlay side a line leaves through ↔ its member subnet's border
OBST_CLEAR = 4        # a bend keeps this from icons and labels (LINE_CLEAR)
BADGE_CLEAR = 4       # badge circle ↔ icon / text / other badge
LANE_PITCH = 12       # legs of one line's instances that would overlap: lanes this far apart (CL HUG_CLEAR)


# =======================================================================================
# Topology (Spec only): shared by plan() and draw()

@dataclass
class _End:
    id: str
    kind: str                                  # node | group
    cext: Optional[Tuple[float, float]]        # column index extent
    rext: Optional[Tuple[float, float]]        # row index extent


@dataclass
class _Topo:
    shape: str
    side_a: Optional[str]
    side_b: Optional[str]
    dx: Optional[int]                          # +1 b right of a, -1 left, 0 overlap, None unknown
    dy: Optional[int]                          # +1 b below a, -1 above
    trunk: Optional[str] = None                # merge | fork (first instance and the others)
    first: Optional[int] = None                # n of the trunk's first instance
    note: str = ""                             # why (for warnings / tests)
    pin: Optional[str] = None                  # a | b: the trunk's shared group end (meets at its center)
    trunk_why: str = ""                        # a trunk onto (out of) one group that cannot form: why
    sym: Optional[Tuple[str, int]] = None      # (hub node, -1 up / 1 down): a hub's mirrored pair (rule 7)
    plain: Optional[Tuple[str, str]] = None    # (shape, note) rules 3-6 gave before rule 7
    one: Optional[str] = None                  # VH | HV: the one-bend shape a single from_side / to_side allows (rule 0)


def _indices(spec: Spec):
    return spec.col_index(), {t.id: i for i, t in enumerate(spec.rows)}


def _end(spec: Spec, eid: str, kind: str, ci, ri) -> _End:
    if kind == "group":
        g = spec.groups[eid]
        c = (ci[g.cols[0]], ci[g.cols[1]]) if g.cols else None
        r = (ri[g.rows[0]], ri[g.rows[1]]) if g.rows else None
        a = None if g.rows else spec.float_align(eid)
        if a is not None:                                   # a box holding only flow columns: its slot
            s = spec.flow_slot(g.parent, a)
            r = (s, s) if s is not None else None
        return _End(eid, kind, c, r)
    n = spec.nodes[eid]
    if n.xy is not None:
        # an xy tied to a track sits on it (`xy: [col.a2, row.bot+10]`); numbers: unknown
        c, r = ((idx[x.ref], idx[x.ref]) if isinstance(x, M.Expr) and x.kind == k else None
                for x, k, idx in ((n.xy[0], "col", ci), (n.xy[1], "row", ri)))
        return _End(eid, kind, c, r)
    c = None
    if n.col is not None:
        c1 = ci[n.col]
        c2 = ci[n.col2] if n.col2 else c1
        c = (min(c1, c2), max(c1, c2))
    elif n.parent and spec.groups[n.parent].cols:          # flow-row node: somewhere in its parent
        pc = spec.groups[n.parent].cols
        c = (ci[pc[0]], ci[pc[1]])
    r = None
    if n.row is not None:
        r = (ri[n.row], ri[n.row])
    elif n.col is not None and n.col2 is None:             # flow-column node: its stack's slot between rows
        s = spec.flow_slot(n.parent, spec.track(n.col).align)
        r = (s, s) if s is not None else None
    return _End(eid, kind, c, r)


def _rel(a, b) -> Optional[int]:
    if a is None or b is None:
        return None
    if a[1] < b[0]:
        return 1
    if b[1] < a[0]:
        return -1
    return 0


def _hside(d: Optional[int]) -> Optional[str]:
    return None if d not in (1, -1) else ("right" if d > 0 else "left")


def _vside(d: Optional[int]) -> Optional[str]:
    return None if d not in (1, -1) else ("bottom" if d > 0 else "top")


def _forced(e: Edge, dx, dy) -> Optional[str]:
    if e.points:
        return P
    if e.shape:
        return e.shape
    fs, ts = e.from_side, e.to_side
    if not (fs or ts):
        return None
    fh = (fs in HORIZ) if fs else (ts in HORIZ)
    th = (ts in HORIZ) if ts else fh
    if fh and th:
        return H if dy == 0 else HVH
    if not fh and not th:
        return V if dx == 0 else VHV
    return HV if fh else VH


def _one_bend(e: Edge, t: "_Topo", occ: set, fan: Dict[Tuple[str, int], set]) -> Optional[str]:
    """Rule 0's one-bend shape for a line with one of from_side / to_side and nothing else
    that fixes its route: the given end keeps its side, facing the other end, and the free
    end takes its own facing side (VH out of a top / bottom or into a left / right side, HV
    the other way round). None when the spec says more (shape, both sides, points, bend_*,
    an offset on the free end, a trunk), the ends share a row or column (or their place is
    unknown), the given side faces away, a straight line already uses the free end's side,
    the free end is a group (a box: the lines on its sides are not counted, so no side
    of it is known free), or the line is one of a fan of headless spokes to both sides,
    whichever of its ends the fan leaves from (they mirror as VHVs)."""
    fs, ts = e.from_side, e.to_side
    if (e.points or e.shape or bool(fs) == bool(ts) or e.bend_x is not None or e.bend_y is not None
            or e.trunk or e.fork or t.trunk or t.note != "override" or t.shape not in (HVH, VHV)
            or t.dx not in (1, -1) or t.dy not in (1, -1)):
        return None
    if fs:
        if e.to_offset is not None or fs != (_vside(t.dy) if fs in VERT else _hside(t.dx)):
            return None
        shape, free, kind = (VH, _hside(-t.dx), e.b_kind) if fs in VERT else (HV, _vside(-t.dy), e.b_kind)
        eid = e.b
    else:
        if e.from_offset is not None or ts != (_vside(-t.dy) if ts in VERT else _hside(-t.dx)):
            return None
        shape, free, kind = (HV, _hside(t.dx), e.a_kind) if ts in VERT else (VH, _vside(t.dy), e.a_kind)
        eid = e.a
    if kind != "node" or (eid, free) in occ:
        return None
    if t.shape == VHV and not (e.head_end or e.head_start) and (
            len(fan.get((e.a, t.dy), ())) == 2 or len(fan.get((e.b, -t.dy), ())) == 2):
        return None
    return shape


def _sides(e: Edge, shape: str, dx, dy) -> Tuple[Optional[str], Optional[str]]:
    if shape in (H, HVH):
        sa, sb = _hside(dx), _hside(-dx if dx else None)
    elif shape in (V, VHV):
        sa, sb = _vside(dy), _vside(-dy if dy else None)
    elif shape == HV:
        sa, sb = _hside(dx), _vside(-dy if dy else None)
    elif shape == VH:
        sa, sb = _vside(dy), _hside(-dx if dx else None)
    else:
        sa = sb = None
    return e.from_side or sa, e.to_side or sb


def _topology(spec: Spec) -> Dict[int, _Topo]:
    ci, ri = _indices(spec)
    cache: Dict[Tuple[str, str], _End] = {}

    def end(eid, kind):
        if (eid, kind) not in cache:
            cache[(eid, kind)] = _end(spec, eid, kind, ci, ri)
        return cache[(eid, kind)]

    stack = {nid: (key, k) for key, ids in spec.flow_stacks().items() for k, nid in enumerate(ids)}
    occ = set()
    out: Dict[int, _Topo] = {}
    for e in spec.edges:
        A, B = end(e.a, e.a_kind), end(e.b, e.b_kind)
        dx, dy = _rel(A.cext, B.cext), _rel(A.rext, B.rext)
        ka = stack.get(e.a) if e.a_kind == "node" else None
        kb = stack.get(e.b) if e.b_kind == "node" else None
        if ka and kb and ka[0] == kb[0]:                # two nodes of one flow column: by stack order
            dy = 1 if kb[1] > ka[1] else -1
        shape = _forced(e, dx, dy)
        note = "override" if shape else ""
        if shape is None:
            if dy == 0:
                shape, note = H, "rows overlap"
            elif dx == 0:
                shape, note = V, "columns overlap"
        out[e.n] = _Topo(shape, None, None, dx, dy, note=note)
        if shape in (H, V):
            sa, sb = _sides(e, shape, dx, dy)
            if e.a_kind == "node" and sa:
                occ.add((e.a, sa))
            if e.b_kind == "node" and sb:
                occ.add((e.b, sb))
    # fans: a node's headless diagonal lines toward one vertical side, by horizontal side:
    # the lines the rules below shape, and forced VHVs through that side (a forced HVH /
    # HV / VH is no member, so forcing one spoke does not flip the other: fan_forced)
    fan: Dict[Tuple[str, int], set] = {}
    for e in spec.edges:
        t = out[e.n]
        if t.dx in (1, -1) and t.dy in (1, -1) and not (e.head_end or e.head_start) and not e.points:
            sa, sb = _sides(e, VHV, t.dx, t.dy) if t.shape == VHV else (_vside(t.dy), _vside(-t.dy))
            if t.shape not in (None, VHV):
                continue
            if e.a_kind == "node" and sa == _vside(t.dy):
                fan.setdefault((e.a, t.dy), set()).add(t.dx)
            if e.b_kind == "node" and sb == _vside(-t.dy):
                fan.setdefault((e.b, -t.dy), set()).add(-t.dx)
    for e in spec.edges:
        t = out[e.n]
        if t.shape is not None:
            continue
        A, B = end(e.a, e.a_kind), end(e.b, e.b_kind)
        dx, dy = t.dx, t.dy
        if dx in (1, -1) and dy in (1, -1):
            free_a = e.a_kind == "group" or (e.a, _hside(dx)) not in occ
            free_b = e.b_kind == "group" or (e.b, _hside(-dx)) not in occ
            vfree_b = e.b_kind == "group" or (e.b, _vside(-dy)) not in occ
            if free_a and free_b:
                t.shape, t.note = HVH, "rule 3: facing sides free"
            elif not free_b and vfree_b:
                t.shape, t.note = HV, "rule 4: target side taken"
            elif not free_a and free_b:
                hub = e.a_kind == "node" and all((e.a, s) in occ for s in HORIZ)
                if _column_blocked(spec, e, A, B, ri):
                    t.shape, t.note = VHV, "rule 5: VH leg would cross a node"
                elif hub and not (e.head_end or e.head_start):
                    t.shape, t.note = VHV, "rule 5: hub spoke (topology)"
                else:
                    t.shape, t.note = VH, "rule 5: source side taken"
            else:
                t.shape, t.note = VHV, "rule 6"
            if t.shape != VHV and not (e.head_end or e.head_start) and (
                    len(fan.get((e.a, dy), ())) == 2 or len(fan.get((e.b, -dy), ())) == 2):
                # headless spokes leaving one node up (or down) to both sides: every one
                # VHV, out of that node's top (bottom), so the two sides mirror (slide tgw
                # TGW B: VH into DR VPC's side, HVH into Analytics VPC's otherwise)
                t.shape, t.note = VHV, f"rule 5: fan of spokes to both sides (topology; not {t.shape})"
        else:
            t.shape, t.note = VHV, "rule 6 (position unknown)"
    _hub_pairs(spec, out, occ, fan, end, ci, ri)
    # trunks: instances of one spec line marked trunk (or fork: bus, phase 2 → a trunk fork)
    lines: Dict[int, List[Edge]] = {}
    for e in spec.edges:
        if e.trunk or e.fork:
            lines.setdefault(e.line, []).append(e)
    why: Dict[int, str] = {}
    for es in lines.values():
        if len(es) >= 2:
            why.update(_group_trunk(spec, sorted(es, key=lambda e: e.k), out))
    for e in spec.edges:
        t = out[e.n]
        t.side_a, t.side_b = _sides(e, t.shape, t.dx, t.dy)
    for es in lines.values():
        if len(es) < 2:
            continue
        es = sorted(es, key=lambda e: e.k)
        if len({out[e.n].shape for e in es}) != 1 or out[es[0].n].shape not in (HVH, VHV):
            if es[0].line in why or _group_end(spec, es) is None:
                continue
            got = sorted({out[e.n].shape for e in es})
            out[es[0].n].trunk_why = (f"its instances take {' / '.join(got)}" if len(got) > 1 else
                                      f"each instance is drawn {got[0]} on its own")
            continue
        if len({(e.b, e.b_kind) for e in es}) == 1:
            kind = "merge"
        elif len({(e.a, e.a_kind) for e in es}) == 1:
            kind = "fork"
        else:
            continue
        shared = _group_end(spec, es)
        for e in es:
            out[e.n].trunk, out[e.n].first = kind, es[0].n
            out[e.n].pin = shared
    for es in lines.values():
        if es and es[0].line in why:
            out[min(es, key=lambda e: e.k).n].trunk_why = why[es[0].line]
    for e in spec.edges:
        out[e.n].one = _one_bend(e, out[e.n], occ, fan)
    return out


def _group_end(spec: Spec, es: Sequence[Edge]) -> Optional[str]:
    """"a" / "b": the end the instances of one trunk line share, when it is a group (an
    overlay such as an Aurora cluster over db.*); None otherwise."""
    for end in ("b", "a"):
        ids = {(getattr(e, end), getattr(e, end + "_kind")) for e in es}
        if len(ids) == 1 and next(iter(ids))[1] == "group":
            return end
    return None


def _group_trunk(spec: Spec, es: Sequence[Edge], out: Dict[int, _Topo]) -> Dict[int, str]:
    """A trunk onto (out of) one group whose range covers the other ends' rows (columns):
    each instance alone runs straight into the group at its own row (`task.* -> aurora`,
    two lines side by side), so the line takes the bent shape whose legs meet at one point
    on the group (HVH; VHV for columns), all on one side of it. A shape the spec forces
    straight, or other ends on both sides of the group, cannot form one: {line: why}."""
    end = _group_end(spec, es)
    if end is None:
        return {}
    gid = getattr(es[0], end)
    ts = [out[e.n] for e in es]
    straight = [t for t in ts if t.shape in (H, V)]
    if not straight:
        return {}
    forced = next((e for e in es if e.shape in (H, V)), None)
    if forced is not None:
        return {es[0].line: f"shape: {forced.shape} draws each instance straight into {gid} at its own "
                            f"{'row' if forced.shape == H else 'column'}; drop shape (or write "
                            f"{HVH if forced.shape == H else VHV})"}
    horiz = straight[0].shape == H
    if any(t.shape != straight[0].shape for t in straight):
        return {es[0].line: f"its instances run straight into {gid} both across and along it"}
    if any(s and (s in HORIZ) != horiz for e in es for s in (e.from_side, e.to_side)):
        return {es[0].line: f"from_side / to_side need a {HVH if horiz else VHV} into {gid} "
                            f"({'left / right' if horiz else 'top / bottom'} sides)"}
    d = {t.dx if horiz else t.dy for t in ts}
    if len(d) != 1 or d & {0, None}:
        return {es[0].line: f"the other ends are not all on one side of {gid} (they share its "
                            f"{'columns' if horiz else 'rows'} or lie on both sides)"}
    for t in straight:
        t.shape, t.note = (HVH if horiz else VHV), "trunk onto a group"
    return {}


HINTS = ("shape", "from_side", "to_side", "from_offset", "to_offset", "bend_x", "bend_y")


def _hub_pairs(spec: Spec, out: Dict[int, _Topo], occ: set, fan: Dict[Tuple[str, int], set],
               end, ci, ri) -> None:
    """Rule 7 (hub-symmetry): a node's diagonal lines toward one vertical side (all above
    it, or all below) that reach both its left and its right leave (enter) it through that
    side and meet the other end at its facing left / right side: a VH out of the hub, a HV
    into it. The two sides then mirror: ports ±PORT_TOPBOT round the hub's center, each
    line turning at the other end's row, instead of a HVH on each side whose legs the
    gutters put at different distances (one 12px off the hub, the other past its labels).
    A member's hub leg leaves no box of its own (every box holding the hub holds the other
    end too: no border, header or subnet to cross on the way out); the other end has its
    facing side free (a group end: a one-row group, whose side plan() can put at the leg's
    row); neither leg runs through a node (the vertical
    along the hub's column between the two rows, the horizontal along the other end's row
    between the two columns); and the corner lies in no box that holds neither end. Lines
    the rules already fan (headless VHV spokes to both sides: rule 5), lines with an author
    hint (shape, sides, offsets, bend_x / bend_y, points) and trunk lines are no members; a
    line between two hubs goes to the pair with more members left after these checks. No
    member left on one side: no pair, the rules' shapes stay. t.plain keeps those shapes:
    draw() goes back to them when the pair does not draw clean, or reads as one with
    another fixed line (_hub_pairs_back)."""
    nodes = []
    for n in spec.nodes.values():
        if n.xy is not None or n.col is None or n.row is None:
            continue
        c1, c2 = sorted((ci[n.col], ci[n.col2 or n.col]))
        nodes.append((n.id, c1, c2, ri[n.row]))

    boxes = {}
    for g in spec.groups.values():
        if g.cols and g.rows and not g.overlay:
            boxes[g.id] = (ci[g.cols[0]], ci[g.cols[1]], ri[g.rows[0]], ri[g.rows[1]])

    def blocked(e: Edge, H: _End, O: _End) -> bool:
        if H.cext is None or H.rext is None or O.cext is None or O.rext is None:
            return True
        hc, oc = sum(H.cext) / 2, sum(O.cext) / 2
        rlo, rhi = sorted((H.rext[0], O.rext[0]))
        for nid, c1, c2, r in nodes:
            if nid in (e.a, e.b):
                continue
            if c1 <= hc <= c2 and rlo <= r <= rhi:                      # the vertical leg
                return True
            if O.rext[0] <= r <= O.rext[1] and c2 > min(hc, oc) and c1 < max(hc, oc) \
                    and not (c1 <= oc <= c2):                          # the horizontal leg
                return True
        mine = set(_chain(spec, e.a, e.a_kind)) | set(_chain(spec, e.b, e.b_kind))
        for gid, (c1, c2, r1, r2) in boxes.items():
            if gid not in mine and c1 <= hc <= c2 and r1 <= sum(O.rext) / 2 <= r2:
                return True                                             # the corner in a box of neither end
        return False

    pairs: Dict[Tuple[str, int], List[Tuple[Edge, int, str]]] = {}
    for e in spec.edges:
        t = out[e.n]
        if t.dx not in (1, -1) or t.dy not in (1, -1) or e.points or e.trunk or e.fork \
                or any(getattr(e, k) is not None for k in HINTS) \
                or not t.note.startswith("rule ") or t.note.startswith("rule 5: fan"):
            continue
        for hub, kind, sgn, shape in ((e.a, e.a_kind, 1, VH), (e.b, e.b_kind, -1, HV)):
            n = spec.nodes.get(hub) if kind == "node" else None
            if n is None or n.on or n.xy is not None or len(fan.get((hub, sgn * t.dy), ())) == 2:
                continue
            pairs.setdefault((hub, sgn * t.dy), []).append((e, sgn * t.dx, shape))
    def eligible(e: Edge, shape: str) -> bool:
        t = out[e.n]
        A, B = end(e.a, e.a_kind), end(e.b, e.b_kind)
        H, O = (A, B) if shape == VH else (B, A)
        oid, okind = (e.b, e.b_kind) if shape == VH else (e.a, e.a_kind)
        side = _hside(-t.dx) if shape == VH else _hside(t.dx)
        own = _nonshared(spec, e)[0 if shape == VH else 1]
        if own or (okind == "node" and (oid, side) in occ) or blocked(e, H, O):
            return False
        if okind == "group":
            # its port sits at the group's row center: a group on one row only (plan keeps
            # its facing border past the hub's port)
            g = spec.groups[oid]
            return bool(g.rows) and g.rows[0] == g.rows[1]
        return True

    # the larger pair first, counted by the lines that can join it (not the candidates
    # the checks above drop)
    pairs = {k: [m for m in ms if eligible(m[0], m[2])] for k, ms in pairs.items()}
    pairs = {k: ms for k, ms in pairs.items() if {hd for _, hd, _ in ms} == {-1, 1}}
    taken = set()
    for key in sorted(pairs, key=lambda k: (-len(pairs[k]), k)):
        ok = [m for m in pairs[key] if m[0].n not in taken]
        if {hd for _, hd, _ in ok} != {-1, 1}:
            continue
        where = "above" if key[1] < 0 else "below"
        for e, hd, shape in ok:
            t = out[e.n]
            t.plain = (t.shape, t.note)
            t.shape, t.sym = shape, key
            t.note = f"rule 7: {key[0]}'s mirrored pair {where} (hub-symmetry; not {t.plain[0]})"
            taken.add(e.n)


def _column_blocked(spec: Spec, e: Edge, A: _End, B: _End, ri) -> bool:
    """Would a VH's vertical leg (the source's column, from its row to the target's) run
    through another node? Spec-only, by track indices."""
    if e.a_kind != "node" or A.cext is None or A.rext is None or B.rext is None:
        return False
    lo, hi = sorted((A.rext[0], B.rext[0]))
    for n in spec.nodes.values():
        if n.id in (e.a, e.b) or n.xy is not None or n.col is None or n.row is None:
            continue
        ci, _ = _indices(spec)
        c1 = ci[n.col]
        c2 = ci[n.col2] if n.col2 else c1
        if (c1 + c2) / 2 == (A.cext[0] + A.cext[1]) / 2 and lo <= ri[n.row] <= hi:
            return True
    return False


def one_bend_groups(spec: Spec) -> List[List[int]]:
    """The one-sided lines rule 0 may draw with one bend (Edge.n), in the sets that change
    together: lines of one spec line, or leaving / entering one node side in one shape
    (as _bend_groups shares their bend), each set only when every line in it is eligible.
    Spec only; draw() swaps the lines named in Spec.one_bend, by these sets."""
    topo = _topology(spec)
    parent = {e.n: e.n for e in spec.edges}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    keys: Dict[tuple, int] = {}
    for e in spec.edges:
        t = topo[e.n]
        if t.shape not in (HVH, VHV) or e.bend_x is not None or e.bend_y is not None:
            continue
        for key in (("line", e.line, t.shape, t.dx, t.dy), ("end", e.a, t.side_a, t.shape),
                    ("end", e.b, t.side_b, t.shape)):
            if key[0] == "end" and key[2] is None:
                continue
            if key in keys:
                parent[find(e.n)] = find(keys[key])
            else:
                keys[key] = e.n
    groups: Dict[int, List[int]] = {}
    for e in spec.edges:
        groups.setdefault(find(e.n), []).append(e.n)
    return [sorted(g) for g in sorted(groups.values(), key=min) if all(topo[n].one for n in g)]


def shapes(spec: Spec) -> Dict[int, str]:
    """{edge n: shape} by the rules above (also what plan() and draw() use)."""
    return {n: t.shape for n, t in _topology(spec).items()}


# =======================================================================================
# Containment chains (both phases)

def _common_chain(spec: Spec, nids: Sequence[str]) -> List[str]:
    chains = [spec.node_chain(n) for n in nids if n in spec.nodes]
    if not chains:
        return []
    common = set(chains[0]).intersection(*map(set, chains[1:]))
    return [g for g in chains[0] if g in common]


def _chain(spec: Spec, eid: str, kind: str) -> List[str]:
    """Groups containing an endpoint, innermost first (a group endpoint: itself first; an
    overlay: itself, then its members' common containers; a border node: its VPC first)."""
    if kind == "group":
        g = spec.groups[eid]
        if g.overlay:
            return [eid] + _common_chain(spec, g.over)
        return spec.ancestors(eid)
    n = spec.nodes[eid]
    ch = spec.node_chain(eid)
    return ([n.on] + ch) if n.on else ch


def _nonshared(spec: Spec, e: Edge) -> Tuple[List[str], List[str], List[str]]:
    """(a's groups not containing b, b's not containing a, common) innermost first; the
    endpoint groups themselves are left out. A border node counts its VPC only when the
    other end is inside that VPC."""
    ca, cb = _chain(spec, e.a, e.a_kind), _chain(spec, e.b, e.b_kind)
    na = spec.nodes.get(e.a) if e.a_kind == "node" else None
    nb = spec.nodes.get(e.b) if e.b_kind == "node" else None
    if na is not None and na.on and na.on not in cb:
        ca = ca[1:]
    if nb is not None and nb.on and nb.on not in ca:
        cb = cb[1:]
    shared = set(ca) & set(cb)
    sa = [g for g in ca if g not in shared and not (e.a_kind == "group" and g == e.a)]
    sb = [g for g in cb if g not in shared and not (e.b_kind == "group" and g == e.b)]
    return sa, sb, [g for g in ca if g in shared]


# =======================================================================================
# plan(): the space each route needs, as difference constraints

def _lines_count(spec: Spec, nid: str) -> int:
    n = spec.nodes[nid]
    return (1 if n.label else 0) + len(n.sub)


def _off(spec: Spec, eid: str, kind: str, side: str) -> float:
    """Distance from an endpoint's variable to its port on `side` (along the axis)."""
    if kind == "group":
        return K.GROUP_END_GAP
    S = spec.S
    if side == "bottom":
        k = _lines_count(spec, eid)
        return S / 2 + (K.NODE_LABEL_DY + K.SUB_PITCH * (k - 1) + K.BOTTOM_PORT_GAP if k else K.END_GAP)
    return S / 2 + K.END_GAP


def _var(eid: str, kind: str, edge: str) -> str:
    return f"group:{eid}.{edge}" if kind == "group" else f"node:{eid}"


def _is_span(spec: Spec, eid: str, kind: str) -> bool:
    return kind == "node" and spec.nodes[eid].col2 is not None


def _clusters(keys: Sequence, meet) -> List[List]:
    """The keys joined (transitively) by meet(a, b), clusters of two or more, in key order."""
    parent = {k: k for k in keys}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if find(a) != find(b) and meet(a, b):
                parent[find(b)] = find(a)
    out: Dict = {}
    for k in keys:
        out.setdefault(find(k), []).append(k)
    return [c for c in out.values() if len(c) >= 2]


def _lane_free(e: Edge) -> bool:
    """A line whose instances may share a leg on purpose: `trunk` (merge / fork / one stem)."""
    return bool(e.trunk or e.fork)


def _depth(spans: Sequence[Tuple[float, float]]) -> int:
    """How many of the spans overlap at one point at most (their interiors)."""
    cuts = sorted({v for sp in spans for v in sp})
    mids = [(a + b) / 2 for a, b in zip(cuts, cuts[1:])]
    return max((sum(1 for lo, hi in spans if lo < m < hi) for m in mids), default=1)


def lane_counts(spec: Spec, topo: Optional[Dict[int, _Topo]] = None) -> Dict[int, int]:
    """HVH / VHV lines that draw() bends at one shared value (_bend_groups: the instances of
    one spec line, or lines on one node side) whose legs would run over each other there —
    the target past every source on one side (EC2 ×2 → a flow-column CloudWatch below
    both), or one source to targets all on one side: {edge n: lanes its cluster takes}. A
    leg spans from the source's row (a HVH; column for a VHV) to the target's; two lines
    need their own lanes when the spans overlap in more than a point (a fan to both sides
    shares its bend), except the instances of one `trunk` line (they merge on purpose).
    plan() reserves LANE_PITCH per extra lane in the bend's gutter; draw() spreads the
    legs that far apart (_lanes)."""
    topo = topo or _topology(spec)
    ci, ri = _indices(spec)
    span: Dict[int, Tuple[float, float]] = {}
    keys: Dict[tuple, List[int]] = {}
    by_n = {e.n: e for e in spec.edges}
    for e in spec.edges:
        t = topo[e.n]
        if t.shape not in (HVH, VHV) or t.trunk or e.bend_x is not None or e.bend_y is not None \
                or t.dx not in (1, -1) or t.dy not in (1, -1) \
                or _same_side(t.shape, t.side_a, t.side_b, t.dy if t.shape == HVH else t.dx):
            continue
        A, B = _end(spec, e.a, e.a_kind, ci, ri), _end(spec, e.b, e.b_kind, ci, ri)
        ea, eb = (A.rext, B.rext) if t.shape == HVH else (A.cext, B.cext)
        if ea is None or eb is None:
            continue
        a, b = sum(ea) / 2, sum(eb) / 2
        span[e.n] = (min(a, b), max(a, b))
        for key in (("line", e.line, t.shape, t.dx, t.dy), ("end", e.a, t.side_a, t.shape),
                    ("end", e.b, t.side_b, t.shape)):
            keys.setdefault(key, []).append(e.n)
    groups = _clusters(sorted(span), lambda p, q: any(p in ns and q in ns for ns in keys.values()))

    def meet(p, q):
        if by_n[p].line == by_n[q].line and _lane_free(by_n[p]):
            return False
        return min(span[p][1], span[q][1]) - max(span[p][0], span[q][0]) > 1e-6

    out: Dict[int, int] = {}
    for g in groups:
        for c in _clusters(g, meet):
            d = _depth([span[n] for n in c])
            for n in c:
                out[n] = max(out.get(n, 1), d)
    return out


def plan(spec: Spec) -> List[Requirement]:
    """The space every route needs (DESIGN 4.3 #10) as Requirements, from the Spec alone:
    a straight line's arrow segment (soft arrow_target, hard arrow_min) and label run, a
    HVH / VHV bend's gutter (trunk_clear soft / HUG_CLEAR hard from the boxes it passes,
    the arrow into the target), an HV / VH's two legs. Fork trunks get none: the router
    puts their trunk beside the targets."""
    m = spec.const
    topo = _topology(spec)
    lanes = lane_counts(spec, topo)
    ci, ri = _indices(spec)
    reqs: List[Requirement] = []
    seen = set()

    def add(axis, a, b, d, why, owner, soft=False):
        key = (axis, a, b, round(d, 2), soft)
        if a != b and key not in seen:
            seen.add(key)
            reqs.append(Requirement(axis, a, b, float(d), why, owner, soft))

    def ext(gid, axis):
        g = spec.groups[gid]
        tr, idx = (g.cols, ci) if axis == "x" else (g.rows, ri)
        return (idx[tr[0]], idx[tr[1]]) if tr else None

    def outer(chain, other, axis, d, near):
        """Outermost group of `chain` wholly before (near: a's, toward d) the other end."""
        out = None
        for g in chain:
            ge = ext(g, axis)
            if ge is None or other is None:
                break
            if near:
                ok = ge[1] < other[0] if d > 0 else ge[0] > other[1]
            else:
                ok = ge[0] > other[1] if d > 0 else ge[1] < other[0]
            if not ok:
                break
            out = g
        return out

    hub_spread = _hub_spread(spec, topo)
    for e in spec.edges:
        t = topo[e.n]
        if t.shape == P:
            continue
        owner = M.edge_eid(e.n)
        A = _end(spec, e.a, e.a_kind, ci, ri)
        B = _end(spec, e.b, e.b_kind, ci, ri)
        na, nb, _ = _nonshared(spec, e)
        follower = t.trunk == "merge" and t.first != e.n
        hs, he = e.head_start, e.head_end and not follower
        shape = t.shape
        if shape == V and (_is_span(spec, e.a, e.a_kind) or _is_span(spec, e.b, e.b_kind)):
            shape = VHV                 # a colspan's V jogs between the two centers
        if shape == H and (_is_span(spec, e.a, e.a_kind) or _is_span(spec, e.b, e.b_kind)) and t.dy != 0:
            shape = HVH

        def seg(head, soft):
            return (m.arrow_target if soft else m.arrow_min) if head else MIN_SEG

        oab = _same_side(shape, t.side_a, t.side_b, t.dy if shape == HVH else t.dx)
        if oab:
            _out_and_back_reqs(spec, e, t, shape, hs, he, add)
        for axis, d in (("x", t.dx), ("y", t.dy)):
            if d not in (1, -1):
                continue
            hor = axis == "x"
            sa, sb = (_hside(d), _hside(-d)) if hor else (_vside(d), _vside(-d))
            ea, eb = (("R", "L") if d > 0 else ("L", "R")) if hor else (("B", "T") if d > 0 else ("T", "B"))
            va, vb = _var(e.a, e.a_kind, ea), _var(e.b, e.b_kind, eb)
            oa, ob = _off(spec, e.a, e.a_kind, sa), _off(spec, e.b, e.b_kind, sb)
            ae, be = (A.cext, B.cext) if hor else (A.rext, B.rext)

            def req(lo_a, hi_b, need, why, soft):
                add(axis, *((lo_a, hi_b) if d > 0 else (hi_b, lo_a)), need, why, owner, soft)

            if (shape == H and hor) or (shape == V and not hor):
                for soft in (False, True):
                    need = oa + ob + max(seg(hs, soft), seg(he, soft))
                    if soft and need == oa + ob + max(seg(hs, False), seg(he, False)):
                        continue
                    req(va, vb, need, f"arrow {need - oa - ob:g} + ends {e.a}→{e.b}", soft)
                if e.step_more and isinstance(e.step_at, str):
                    # a row of badges (`step: [4, 7]`) fits between the ends, clear of both,
                    # with the label beside it where the label goes above the line too
                    row = len(e.step_nums) * 2 * K.BADGE_R + len(e.step_more) * BADGE_ROW_GAP
                    texts = [s for s in (e.label, e.verb) if s] if hor and e.label_at in (None, "above") else []
                    if texts:
                        row += COMBO_GAP + max(M.layout_text_width(s, K.TEXT_PROTO.size) for s in texts)
                    # a vertical line leaves a node below its captions: the row starts past
                    # that port (_off), not past the icon
                    ends = [max(spec.S / 2 + K.ICON_CLEAR, 0 if hor else o + BADGE_CLEAR) if k == "node"
                            else o + K.LABEL_CLEAR for k, o in ((e.a_kind, oa), (e.b_kind, ob))]
                    req(va, vb, sum(ends) + row, f"badges {e.step}–{e.step_nums[-1]} in a row", False)
                if hor:
                    _label_req(spec, e, d, na, nb, ae, be, outer, req, va, vb, oa, ob)
                else:
                    _vlabel_req(spec, e, A, B, ci, ri, add, owner)
            elif oab and ((shape == HVH and hor) or (shape == VHV and not hor)):
                continue                # no bend between the ends: _out_and_back_reqs
            elif (shape == HVH and hor) or (shape == VHV and not hor):
                ga, gb = outer(na, be, axis, d, True), outer(nb, ae, axis, d, False)
                if t.trunk == "fork" and not ga:
                    # a bare source (IGW on the VPC border): the trunk runs inside the
                    # target's own box, before the branch arrows (ex gwlb)
                    gb = nb[0] if gb else None
                    if gb:
                        for soft in (False, True):
                            clear = m.trunk_clear if soft else K.HUG_CLEAR
                            req(f"group:{gb}.{eb}", vb, clear + ob + seg(he, soft), f"fork trunk inside {gb}", soft)
                        if hor and d > 0:
                            # the trunk enters these boxes through their top / bottom border:
                            # it passes right of their header (layout width + 8)
                            for g in nb:
                                grp = spec.groups[g]
                                if grp.label:
                                    st = K.style(grp.type)
                                    hw = st.title_dx + M.text_width(grp.label, st.title_size) + OBST_CLEAR + 1
                                    req(f"group:{g}.L", vb, hw + ob + seg(he, False), f"fork trunk past {g}'s header", False)
                                    # preferred: the render's wider glyphs + 8, and the arrow at its target length
                                    hw = st.title_dx + M.layout_text_width(grp.label, st.title_size) + K.LABEL_CLEAR
                                    req(f"group:{g}.L", vb, hw + ob + seg(he, True), f"fork trunk past {g}'s header", True)
                    continue
                xa = f"group:{ga}.{ea}" if ga else va
                xb = f"group:{gb}.{eb}" if gb else vb
                extra = MIN_SEG if (not hor and (e.label or e.verb or e.step)) else 0
                # instances of one line that would share this leg take a lane each
                extra += (lanes.get(e.n, 1) - 1) * LANE_PITCH
                hard = None
                for soft in (False, True):
                    clear = m.trunk_clear if soft else K.HUG_CLEAR
                    need = (clear if ga else oa + seg(hs, soft)) + (clear if gb else ob + seg(he, soft)) + extra
                    if soft and need == hard:
                        continue
                    hard = need
                    req(xa, xb, need, f"{'trunk' if t.trunk else 'bend'} gutter {e.a}→{e.b}", soft)
                texts = [s for s in (e.label, e.verb) if s]
                if not hor and texts and not follower and m.name == "document":
                    # a VHV's horizontal piece holds its label with 8 to spare each side
                    # past a split port (ex tgw "VPC attachment" on a spoke); slides put a
                    # label that does not fit beside the vertical piece instead
                    w = max(M.layout_text_width(s, K.TEXT_PROTO.size) for s in texts)
                    ha, hb = (f"node:{e.a}" if e.a_kind == "node" else None), (f"node:{e.b}" if e.b_kind == "node" else None)
                    if ha and hb and t.dx in (1, -1):
                        need = w + 2 * K.LABEL_CLEAR + K.PORT_TOPBOT
                        add("x", *((ha, hb) if t.dx > 0 else (hb, ha)), need, f"label {texts[0]!r} run on the bend", owner, True)
                if hor and texts and not follower:
                    # the label's run: the piece before the bend holds the text + 8 from the
                    # box (or icon) and 4 from the bend, the arrow piece follows (ex nfw
                    # "VPC attachment" 316 − 220); a preference, the router finds another piece
                    w = max(M.layout_text_width(s, K.TEXT_PROTO.size) for s in texts)
                    near = K.LABEL_CLEAR if ga else spec.S / 2 + K.ICON_CLEAR
                    far = m.trunk_clear if gb else ob + seg(he, True)
                    req(xa, xb, near + w + OBST_CLEAR + far, f"label {texts[0]!r} run before the bend", True)
            elif (shape == HV and hor) or (shape == VH and not hor):
                if e.b_kind == "node":         # a's port → b's center line
                    spread = hub_spread.get(e.n, 0.0) if hor else 0.0
                    req(va, f"node:{e.b}", oa + seg(hs, False) + spread, f"first leg {e.a}→{e.b}", False)
                if hor and e.n in hub_spread:
                    # rule 7: the hub's vertical leg (b's column ± its port) clears the
                    # border of a's outermost box before it, as a HVH's gutter does
                    ga = outer(na, be, axis, d, True)
                    if ga:
                        for soft in (False, True):
                            clear = m.trunk_clear if soft else K.HUG_CLEAR
                            req(f"group:{ga}.{ea}", f"node:{e.b}", clear + hub_spread[e.n],
                                f"hub leg {e.b} clear of {ga}", soft)
            elif (shape == HV and not hor) or (shape == VH and hor):
                if e.a_kind == "node":         # a's center line → b's port
                    spread = hub_spread.get(e.n, 0.0) if hor else 0.0
                    for soft in (False, True):
                        if soft and seg(he, True) == seg(he, False):
                            continue
                        req(f"node:{e.a}", vb, ob + seg(he, soft) + spread, f"arrow {seg(he, soft):g} into {e.b}", soft)
                if hor and e.n in hub_spread:
                    gb = outer(nb, ae, axis, d, False)     # rule 7: as above, b's box after it
                    if gb:
                        for soft in (False, True):
                            clear = m.trunk_clear if soft else K.HUG_CLEAR
                            req(f"node:{e.a}", f"group:{gb}.{eb}", clear + hub_spread[e.n],
                                f"hub leg {e.a} clear of {gb}", soft)
        # a vertical leg at a node crosses the top border of the node's boxes the other end
        # is outside of (entering from above, or leaving upward): it passes right of their
        # header (badge, title, CIDR; layout widths + 8), as alb's RDS replication
        # a line leaving an overlay (ASG) box sideways starts 4 off its border: keep the
        # member subnets' parallel border 16 beyond it so the start reads as the ASG's
        # (ex alb SQL 816 → 836, nlb 916 → 932; QR 48's 8 elsewhere)
        for gid, kind, side in ((e.a, e.a_kind, t.side_a), (e.b, e.b_kind, t.side_b)):
            if kind == "group" and spec.groups[gid].overlay and side in ("left", "right"):
                for sub in dict.fromkeys(spec.nodes[m].parent for m in spec.groups[gid].over):
                    if sub is None:
                        continue
                    if side == "right":
                        add("x", f"group:{gid}.R", f"group:{sub}.R", OVERLAY_EXIT, f"line out of {gid} clear of {sub}", owner)
                    else:
                        add("x", f"group:{sub}.L", f"group:{gid}.L", OVERLAY_EXIT, f"line out of {gid} clear of {sub}", owner)
        if shape == HVH and t.dx in (1, -1) and not oab:
            # the vertical leg drops past the labels of an end it leaves sideways: the
            # stack's widest line, not just the lines beside a neighbour (bedrock-dx PC)
            if e.a_kind == "node" and t.dy == 1:
                _gutter_reqs(spec, e.a, B, t.dx, owner, add)
            if e.b_kind == "node" and t.dy == -1:
                _gutter_reqs(spec, e.b, A, -t.dx, owner, add)
        if t.sym is not None and A.cext is not None and B.cext is not None:
            # rule 7: the hub's leg runs into (out of) the other end's boxes over the hub's
            # column through their top border: it passes right of their header
            hub, o_chain, hc = (e.a, nb, A.cext) if shape == VH else (e.b, na, B.cext)
            if (t.dy == 1) == (shape == VH):
                over = [g for g in o_chain if (gx := ext(g, "x")) and gx[0] <= sum(hc) / 2 <= gx[1]]
                _header_reqs(spec, hub, over, owner, add, hub_spread.get(e.n, 0.0))
            oid, okind = (e.b, e.b_kind) if shape == VH else (e.a, e.a_kind)
            if okind == "group":
                # a group end's port sits at its row's center while the hub's center lies
                # outside the group's rect (_port; else at the hub's height, no VH / HV): the
                # facing border stays past the hub's center, and the row past the hub's
                # port by the leg (the first one out of the hub, or the arrow into it)
                down = (t.dy == 1) == (shape == VH)          # the group lies below the hub
                hside = "bottom" if down else "top"
                head = hs if shape == VH else he
                g_var = f"group:{oid}.{'T' if down else 'B'}"
                r_var = f"row:{spec.groups[oid].rows[0]}"
                a_, b_ = (f"node:{hub}", g_var) if down else (g_var, f"node:{hub}")
                add("y", a_, b_, 0.0, f"hub {hub} outside {oid}'s rows", owner, False)
                for soft in (False, True):
                    need = _off(spec, hub, "node", hside) + seg(head, soft)
                    a_, b_ = (f"node:{hub}", r_var) if down else (r_var, f"node:{hub}")
                    add("y", a_, b_, need, f"hub leg {hub} to {oid}'s side", owner, soft)
        if t.dy == 1 and shape in (V, VHV, HV) and e.b_kind == "node":
            _header_reqs(spec, e.b, nb, owner, add)
        if t.dy == -1 and shape in (V, VHV, VH) and e.a_kind == "node":
            _header_reqs(spec, e.a, na, owner, add)
    # a line leaving or entering a node through its top / bottom runs at its center (±
    # the port split): a row neighbour's label line or icon below (above) the node's stack
    # must clear it, which the solver's band-by-band spacing does not see (QR 74)
    ports: Dict[Tuple[str, str], List[int]] = {}
    for e in spec.edges:
        t = topo[e.n]
        if t.shape == P:
            continue
        for nid, kind, side in ((e.a, e.a_kind, t.side_a), (e.b, e.b_kind, t.side_b)):
            if kind == "node" and side in VERT:
                ports.setdefault((nid, side), []).append(e.n)
    for (nid, side), ns in ports.items():
        _port_reqs(spec, nid, side, len(ns), M.edge_eid(ns[0]), add)
    return reqs


def _hub_spread(spec: Spec, topo: Dict[int, _Topo]) -> Dict[int, float]:
    """{edge n: how far its port may lie off its hub's center} for rule 7's mirrored lines:
    the lines on the hub's top (bottom) side split ±PORT_TOPBOT, PORT_PITCH apart from
    three on (draw: _assign_ports; a side with only the pair's lines: ±PORT_TOPBOT, then
    PORT_PITCH outward per half), so plan() keeps the hub's legs, and a header they pass,
    that far beyond the room a centered port would need."""
    use: Dict[Tuple[str, str], int] = {}
    for e in spec.edges:
        t = topo[e.n]
        if t.shape == P:
            continue
        for nid, kind, side in ((e.a, e.a_kind, t.side_a), (e.b, e.b_kind, t.side_b)):
            if kind == "node" and side in VERT:
                use[(nid, side)] = use.get((nid, side), 0) + 1
    half: Dict[Tuple[Tuple[str, int], int], int] = {}      # (pair, -1 left / 1 right) → lines
    for e in spec.edges:
        t = topo[e.n]
        if t.sym is not None:
            hd = t.dx if t.shape == VH else -t.dx
            half[(t.sym, hd)] = half.get((t.sym, hd), 0) + 1
    out: Dict[int, float] = {}
    for e in spec.edges:
        t = topo[e.n]
        if t.sym is None:
            continue
        side = t.side_a if t.shape == VH else t.side_b
        k = use.get((t.sym[0], side), 1)
        most = max(half.get((t.sym, -1), 0), half.get((t.sym, 1), 0))
        # the general split (mixed sides), or the pair's own: ±PORT_TOPBOT, PORT_PITCH out
        out[e.n] = 0.0 if k < 2 else max(float(K.PORT_TOPBOT), K.PORT_PITCH * (k - 1) / 2,
                                         K.PORT_TOPBOT + K.PORT_PITCH * (most - 1))
    return out


def _same_side(shape: str, sa: Optional[str], sb: Optional[str], d: Optional[int] = None) -> bool:
    """A HVH (VHV) whose ends leave one left / right (top / bottom) side: drawn as an
    out-and-back on that side (draw: _out_and_back), with no bend between the ends. `d` is
    the ends' relation along the leg (t.dy for a HVH, t.dx for a VHV): 0 (they share a row
    / column) has no leg to run, so no out-and-back (the loader rejects it: same_side_problems)."""
    return (sa is not None and sa == sb and d != 0
            and ((shape == HVH and sa in HORIZ) or (shape == VHV and sa in VERT)))


def same_side_problems(spec: Spec) -> List[Tuple[str, str]]:
    """(edge location, message) for each spec line whose two ends leave one side
    (from_side / to_side, given or implied) while they share a row (left / right) or
    column (top / bottom): no out-and-back can run there (its leg would have no length)
    and no other shape joins two ports that face the same way. The loader reports these
    (layout_spec)."""
    out: List[Tuple[str, str]] = []
    topo = _topology(spec)
    seen = set()
    for e in spec.edges:
        t = topo[e.n]
        if t.shape == P or t.side_a is None or t.side_a != t.side_b or not (e.from_side or e.to_side):
            continue
        side = t.side_a
        horiz = side in HORIZ
        if (t.dy if horiz else t.dx) != 0 or e.line in seen:
            continue
        seen.add(e.line)
        share, other = ("row", "top or bottom (shape: VHV)") if horiz else ("column", "left or right (shape: HVH)")
        out.append((_where(e), f"from_side = to_side {side} needs ends on different {share}s, but {e.a} and {e.b} "
                           f"share a {share} (an out-and-back's leg would have no length); use from_side / "
                           f"to_side {other} for a line out and back {'above or below' if horiz else 'beside'} "
                           f"them, or drop from_side / to_side"))
    return out


def _header_band(spec: Spec, gid: str) -> float:
    """Depth of a box's header (badge, title, CIDR glyph boxes) below its top border: what
    an out-and-back's leg and label above the ends stay under (W2 _geometry's header)."""
    g, st = spec.groups[gid], K.style(spec.groups[gid].type)
    parts = [float(st.badge_size)] if st.badge else []
    if g.label:
        parts.append(st.title_dy + K.GLYPH_DESCENT * st.title_size)
    if g.cidr:
        parts.append(K.CIDR_DY + K.GLYPH_DESCENT * K.TEXT_CIDR.size)
    return max(parts, default=0.0)


def _leg_room(m, e: Edge, leg_x: bool, far: bool) -> float:
    """Room an out-and-back's label takes beside its leg, + LABEL_CLEAR (0 without one):
    beside a vertical leg its widest line + vlabel_dx; above (below) a horizontal one its
    lines' height + label_above (label_below)."""
    texts = [s for s in (e.label, e.verb) if s]
    if not texts:
        return 0.0
    sz = K.TEXT_PROTO.size
    if leg_x:
        return m.vlabel_dx + max(M.layout_text_width(s, sz) for s in texts) + K.LABEL_CLEAR
    stack = K.SUB_PITCH * (len(texts) - 1)
    return (m.label_below + K.GLYPH_DESCENT * sz if far else m.label_above + sz) + stack + K.LABEL_CLEAR


def _out_and_back_reqs(spec: Spec, e: Edge, t: _Topo, shape: str, hs: bool, he: bool, add) -> None:
    """Room for an out-and-back's leg (draw: _out_and_back) between each end and the
    innermost box holding both on that side (no such box: the canvas): the port, the end
    segment (or arrow) and the end's labels the leg runs past — with a label, HUG_CLEAR
    past the boxes of one end only, which the leg then runs outside — then HUG_CLEAR to the
    border, or the line's label beside the leg + LABEL_CLEAR when wider. None with a
    bend_x / bend_y expression: the spec placed the leg. On top inside a common box the
    leg and its label also stay below the box's header (badge, title, CIDR): the hard
    needs count from the header's bottom, so neither lands in the header row (slide vtop
    'sync'); the soft arrow-at-target need keeps the border (draw puts the leg nearest the
    ends, so that room only spaces the box)."""
    m, side = spec.const, t.side_a
    axis = "x" if shape == HVH else "y"
    hint = e.bend_x if axis == "x" else e.bend_y
    if hint is not None and hint != "gap":
        return                          # the spec placed the leg (slide alb bend_x rds.1.x1+28)
    far = side in ("right", "bottom")
    common = _nonshared(spec, e)[2]
    e_ = {"right": "R", "left": "L", "bottom": "B", "top": "T"}[side]
    # top inside a common box: its header band is wall too (hard needs only: the soft
    # arrow-at-target room may reach into it, as draw puts the leg nearest the ends)
    hb = _header_band(spec, common[0]) if common and side == "top" else 0.0
    if common:
        wall, margin = f"group:{common[0]}.{e_}", 0.0
    else:
        wall, margin = ("drawing", m.canvas_margin) if far else ("origin", 0.0)
    texts = [s for s in (e.label, e.verb) if s]
    room = _leg_room(m, e, axis == "x", far)
    owner = M.edge_eid(e.n)
    # a labelled leg runs outside the boxes of one end only (HUG_CLEAR off their border),
    # its label beside it: inside them it would cross their border (n1 'replication')
    na, nb, _ = _nonshared(spec, e)
    for g in (dict.fromkeys(na + nb) if texts else ()):
        v = f"group:{g}.{e_}"
        a, b = (v, wall) if far else (wall, v)
        add(axis, a, b, K.HUG_CLEAR + max(K.HUG_CLEAR, room) + hb - margin,
            f"out-and-back {side} of {g} inside {common[0] if common else 'the canvas'}", owner)
    upper = {1: "a", -1: "b"}.get(t.dy if axis == "x" else None)
    for end, eid, kind, head in (("a", e.a, e.a_kind, hs), ("b", e.b, e.b_kind, he)):
        for soft in ((False, True) if head else (False,)):     # soft: the arrow at its target length
            reach = _off(spec, eid, kind, side) + ((m.arrow_target if soft else m.arrow_min) if head else MIN_SEG)
            if kind == "node" and axis == "x" and upper in (None, end):
                reach = max(reach, _half(spec, spec.nodes[eid]) + OBST_CLEAR)   # past its labels
            need = reach + max(K.HUG_CLEAR, room) + (0.0 if soft else hb) - margin
            v = f"group:{eid}.{e_}" if kind == "group" else f"node:{eid}"
            a, b = (v, wall) if far else (wall, v)
            add(axis, a, b, need, f"out-and-back {side} of {eid} inside {common[0] if common else 'the canvas'}",
                owner, soft)


def _half(spec: Spec, n) -> float:
    """A node's footprint half width (icon or widest label line at 0.6 em), as the solver's."""
    ws = [M.layout_text_width(n.label, K.label_size(spec.S))] if n.label else []
    ws += [M.layout_text_width(s, K.TEXT_SUB.size) for s in n.sub]
    return float(math.ceil(max([spec.S] + ws) / 2 - 1e-9))


def _gutter_reqs(spec: Spec, nid: str, other: _End, d: int, owner: str, add) -> None:
    """A HVH leaving node `nid` sideways (toward d) and turning down: its vertical runs
    between nid and the first sibling on nid's row toward the other end, past both label
    stacks, so those two keep their whole footprints (widest lines) a sibling gap apart.
    Only that nearest sibling: the leg runs before it, and the ones past it keep their own
    spacing from it. (The solver separates side-by-side nodes by the label lines level with
    each other only.)"""
    n = spec.nodes[nid]
    if n.on or n.xy is not None or n.col is None or n.row is None or other.cext is None:
        return
    ci, _ = _indices(spec)
    lo, hi = ci[n.col], ci[n.col2 or n.col]
    near: Dict[int, list] = {}                      # the first sibling's column toward d → siblings
    for o in spec.nodes.values():
        if o.id == nid or o.parent != n.parent or o.on or o.xy is not None or o.col is None or o.row != n.row:
            continue
        olo, ohi = ci[o.col], ci[o.col2 or o.col]
        if hi < olo <= other.cext[1] if d > 0 else other.cext[0] <= ohi < lo:
            near.setdefault(olo if d > 0 else -ohi, []).append(o)
    for o in near[min(near)] if near else ():
        need = spec.const.sibling_gap + _half(spec, n) + _half(spec, o)
        a, b = (nid, o.id) if d > 0 else (o.id, nid)
        add("x", f"node:{a}", f"node:{b}", need, f"bend gutter past {nid}'s labels | {o.id}", owner)


def _bands(spec: Spec, n) -> List[Tuple[float, float, float]]:
    """A node's icon and label lines as (y0, y1, half width) from its icon center (the
    solver's _Foot.bands: glyph boxes, 0.6 em widths)."""
    S = spec.S
    out = [(-S / 2, S / 2, S / 2)]
    lines = ([(n.label, K.label_size(S))] if n.label else []) + [(s, K.TEXT_SUB.size) for s in n.sub]
    for i, (s, sz) in enumerate(lines):
        b = S / 2 + K.NODE_LABEL_DY + K.SUB_PITCH * i
        out.append((b - K.GLYPH_ASCENT * sz, b + K.GLYPH_DESCENT * sz, M.layout_text_width(s, sz) / 2))
    return out


def _port_reqs(spec: Spec, nid: str, side: str, k: int, owner: str, add) -> None:
    """`k` lines leave / enter node `nid` through its `side` (top or bottom) and run
    vertically from its port: every same-row sibling's icon or label line past that port
    keeps its half width + OBST_CLEAR + 1 (+ the port split) from nid's center, toward
    whichever side it sits (v1: a neighbour's long sub line under a spoke's bottom port)."""
    n = spec.nodes[nid]
    if n.on or n.xy is not None or n.col is None or n.row is None:
        return
    ci, _ = _indices(spec)
    lo, hi = sorted((ci[n.col], ci[n.col2 or n.col]))
    spread = 0.0 if k < 2 else max(K.PORT_TOPBOT, K.PORT_PITCH * (k - 1))
    port = _off(spec, nid, "node", side)            # icon center → port, along the line
    for o in spec.nodes.values():
        if o.id == nid or o.parent != n.parent or o.on or o.xy is not None or o.col is None or o.row != n.row:
            continue
        olo, ohi = sorted((ci[o.col], ci[o.col2 or o.col]))
        if lo <= ohi and olo <= hi:
            continue
        off = o.dy - n.dy
        half = 0.0
        for y0, y1, h in _bands(spec, o):
            if (side == "bottom" and y1 + off > port - OBST_CLEAR) or (side == "top" and y0 + off < -port + OBST_CLEAR):
                half = max(half, h)
        if not half:
            continue
        need = math.ceil(half + OBST_CLEAR + 1 + spread - 1e-9)
        a, b = (o.id, nid) if ohi < lo else (nid, o.id)
        add("x", f"node:{a}", f"node:{b}", need, f"line through {nid}'s {side} clear of {o.id}", owner)


def _header_reqs(spec: Spec, nid: str, groups: Sequence[str], owner: str, add, spread: float = 0.0) -> None:
    """A vertical line at node nid passes right of these boxes' headers; `spread`: the
    line runs that far left of nid's center (rule 7's split hub ports)."""
    if spec.nodes[nid].on or spec.nodes[nid].xy is not None:
        return
    for g in groups:
        grp = spec.groups[g]
        if grp.overlay:
            continue
        st = K.style(grp.type)
        for soft, tw, clear in ((False, M.text_width, OBST_CLEAR + 1), (True, M.layout_text_width, K.LABEL_CLEAR)):
            w = max([tw(grp.label, st.title_size)] if grp.label else [0.0]
                    + ([tw(grp.cidr, K.TEXT_CIDR.size)] if grp.cidr else []))
            if w:
                add("x", f"group:{g}.L", f"node:{nid}", st.title_dx + w + clear + spread,
                    f"vertical line at {nid} passes right of {g}'s header", owner, soft)


def _label_req(spec, e, d, na, nb, ae, be, outer, req, va, vb, oa, ob):
    """A straight line's label needs a run of text + 8 each side between its ends. Which
    piece it lands on (outside the Cloud, inside a Region, ...) is the router's choice on
    the solved geometry, so only the whole line is required; when both ends sit in groups
    of their own, the solver's paddings already size the pieces."""
    texts = [s for s in (e.label, e.verb) if s]
    if not texts:
        return
    w = max(M.layout_text_width(s, K.TEXT_PROTO.size) for s in texts)
    cloud = spec.cloud_id()
    if e.label and cloud and (cloud in na) != (cloud in nb):
        # a protocol label on a line into the AWS Cloud from outside sits outside it, clear
        # of the Cloud and Region borders (DG "Room outside the AWS Cloud", ex alb 110 px)
        wl = M.layout_text_width(e.label, K.TEXT_PROTO.size)
        ea, eb = ("R", "L") if d > 0 else ("L", "R")
        if cloud in nb:
            end_a = spec.S / 2 + K.ICON_CLEAR if e.a_kind == "node" else oa + K.LABEL_CLEAR
            req(va, f"group:{cloud}.{eb}", end_a + wl + K.LABEL_CLEAR, f"label {e.label!r} outside the Cloud", False)
        else:
            end_b = spec.S / 2 + K.ICON_CLEAR if e.b_kind == "node" else ob + K.LABEL_CLEAR
            req(f"group:{cloud}.{ea}", vb, K.LABEL_CLEAR + wl + end_b, f"label {e.label!r} outside the Cloud", False)
    if outer(na, be, "x", d, True) and outer(nb, ae, "x", d, False):
        return
    end_a = spec.S / 2 + K.ICON_CLEAR if e.a_kind == "node" else oa + K.LABEL_CLEAR
    end_b = spec.S / 2 + K.ICON_CLEAR if e.b_kind == "node" else ob + K.LABEL_CLEAR
    req(va, vb, end_a + w + end_b, f"label {texts[0]!r} run", False)
    if e.step is not None and e.step_at in (None, "mid") and e.label_at in (None, "above"):
        # preferred: room for the badge beside the label, both above the line
        need = end_a + 2 * K.BADGE_R + COMBO_GAP + w + end_b
        if e.step_more:             # a row of badges (`step: [4, 7]`)
            need += len(e.step_more) * (2 * K.BADGE_R + BADGE_ROW_GAP)
        req(va, vb, need, f"badge {e.step} + label {texts[0]!r} run", True)


def _vlabel_req(spec, e, A: _End, B: _End, ci, ri, add, owner) -> None:
    """A straight vertical line's label sits beside it, level with the middle (and with the
    hop's badge on the other side). A node of the next column on a row between the line's
    ends stands in that stretch, so its column starts past the label: without the room the
    label slides to an end of the line, into the row of a box title or past a border."""
    texts = [s for s in (e.label, e.verb) if s]
    if not texts or e.a_kind != "node" or e.b_kind != "node" or isinstance(e.label_at, Place):
        return
    if e.label_at not in (None, "right", "left") or None in (A.cext, B.cext, A.rext, B.rext):
        return
    if A.cext != B.cext or A.cext[0] != A.cext[1]:
        return
    side = -1 if e.label_at == "left" else 1
    lo, hi = sorted((A.rext[0], B.rext[0]))
    need = spec.const.vlabel_dx + max(M.layout_text_width(s, K.TEXT_PROTO.size) for s in texts) \
        + K.ICON_CLEAR + spec.S / 2
    for n in spec.nodes.values():
        if n.xy is not None or n.col is None or n.col2 is not None or n.row is None:
            continue
        if ci[n.col] == A.cext[0] + side and lo < ri[n.row] < hi:
            pair = (f"node:{e.a}", f"node:{n.id}") if side > 0 else (f"node:{n.id}", f"node:{e.a}")
            add("x", *pair, need, f"label {texts[0]!r} beside the line", owner, True)


# =======================================================================================
# draw(): structured LINE OVER TEXT warnings

@dataclass(frozen=True)
class TextOwner:
    """Whose text a line runs over: a node's label / sub line, or a group's title / CIDR line."""
    kind: str               # "node" | "group"
    id: str
    what: str               # "line" (node) | "title" | "CIDR line" (group)
    text: str


@dataclass(frozen=True)
class TextHit:
    """One piece of a polyline over one text box (the router's LINE OVER TEXT)."""
    piece: int              # segment index in the polyline
    pieces: int             # its number of segments
    axis: str               # "h" | "v": the piece's direction
    at: float               # its fixed coordinate (y of an h piece, x of a v piece)
    box: Tuple[float, float, float, float]   # the text box as drawn (x0, y0, x1, y1)
    owner: TextOwner


@dataclass(frozen=True)
class PieceTry:
    """A move of the hitting piece that the router found clean on this geometry (unverified:
    layout.py draws it again from the spec): `field` of spec edge `line` set to `value`."""
    field: str              # from_offset | to_offset | bend_x | bend_y
    value: object           # float (offsets), or an Expr (bend_x / bend_y: a number or the author's Expr moved)
    now: str                # the value it has now, as text
    shown: str              # "<field>: <value>" as the author writes it


class RouteWarning(str):
    """A router warning (its text unchanged, so everything that reads warnings as strings
    keeps working) with the structured data a verified hint is drawn from: the edge, its
    spec line, whether it refuses the author's shape, the LINE OVER TEXT hits of the drawn
    (refused: the requested) polyline and the piece moves the router found clean. `base` and
    `fix` split a refusal into its reason and its generic try, so a verified value can
    replace the latter (layout.summary)."""
    edge: int = -1
    line: int = -1
    refused: bool = False
    shape: str = ""
    hits: Tuple[TextHit, ...] = ()
    tries: Tuple[PieceTry, ...] = ()
    why_none: str = ""       # why no piece move was found
    searchable: bool = False  # layout.summary looks for a verified value (no value printed yet)
    base: str = ""
    fix: str = ""

    def __new__(cls, text: str = "", **kw):
        s = super().__new__(cls, text)
        s.__dict__.update(kw)
        return s


def _text_hits(ctx: "_Ctx", pts: Sequence[Pt]) -> Tuple[TextHit, ...]:
    """Every (piece, text box) pair the router's LINE OVER TEXT test flags on pts."""
    out = []
    segs = list(zip(pts, pts[1:]))
    for k, (p, q) in enumerate(segs):
        x0, x1 = min(p[0], q[0]), max(p[0], q[0])
        y0, y1 = min(p[1], q[1]), max(p[1], q[1])
        for t, b in ctx.text_t:
            if t[0] <= x1 and x0 <= t[2] and t[1] <= y1 and y0 <= t[3] and CL.seg_hits_box(p, q, t):
                owner = ctx.text_owner.get(id(b))
                if owner is None:
                    continue
                h = abs(p[1] - q[1]) < 0.5
                out.append(TextHit(k, len(segs), "h" if h else "v", p[1] if h else p[0], b.t(), owner))
    return tuple(out)


# =======================================================================================
# draw(): context

class _Ctx:
    """Static obstacles of a solved Geometry. Node labels use the conservative 0.6 em glyph
    boxes: the checker's 0.55 em runs short of the render on capitals and underscores
    (bedrock-dx CLAUDE_CODE_USE_BEDROCK=1), and a line should miss the real glyphs. Headers
    keep the checker's boxes (plan() reserves their room at 0.6 em already)."""

    def __init__(self, spec: Spec, geom: Geometry):
        self.spec, self.geom = spec, geom
        self.m = K.mode(geom.mode or spec.mode)
        self.S = geom.S or spec.S
        self.node_icons: List[Box] = []
        self.badges: List[Box] = []          # group badge images
        self.texts: List[Box] = []           # node labels, headers
        self.text_owner: Dict[int, TextOwner] = {}   # id(box in texts) → whose text it is
        self.headers: List[Tuple[str, Box]] = []
        self.avoid_headers = set()
        self.borders: List[Tuple[str, float, float, float, str]] = []   # (h|v, pos, lo, hi, gid)
        self.border_segs: List[Tuple[Pt, Pt]] = []
        for gid, g in geom.groups.items():
            r = g.rect
            self.borders += [("h", r.y0, r.x0, r.x1, gid), ("h", r.y1, r.x0, r.x1, gid),
                             ("v", r.x0, r.y0, r.y1, gid), ("v", r.x1, r.y0, r.y1, gid)]
            self.border_segs += [((r.x0, r.y0), (r.x1, r.y0)), ((r.x1, r.y0), (r.x1, r.y1)),
                                 ((r.x1, r.y1), (r.x0, r.y1)), ((r.x0, r.y1), (r.x0, r.y0))]
            if g.badge:
                self.badges.append(g.badge)
            for what, t in (("title", g.title), ("CIDR line", g.cidr)):
                if t:
                    self.texts.append(t.box())
                    self.text_owner[id(self.texts[-1])] = TextOwner("group", gid, what, t.text)
            marks = [("badge", g.badge.t())] if g.badge else []
            marks += [(what, t.box().t()) for what, t in (("title", g.title), ("CIDR line", g.cidr)) if t]
            if marks:
                self.headers.append((gid, Box(*CL.header_band(r.x0, r.y0, marks))))
        for nid, n in geom.nodes.items():
            self.node_icons.append(n.icon)
            for t in n.lines:
                self.texts.append(t.box(conservative=True))
                self.text_owner[id(self.texts[-1])] = TextOwner("node", nid, "line", t.text)
        self.icons = self.node_icons + self.badges
        # obstacle tuples as _line_problems tests them (icons + 1, texts + LINE_CLEAR)
        self.icon_t = [(b.expand(1).t(), b) for b in self.icons]
        self.text_t = [(b.expand(K.LINE_CLEAR).t(), b) for b in self.texts]
        self.segment_checks = {}  # static obstacles; shared legs recur across route candidates
        self.obstacle_bands = {}  # many bends share a horizontal row or vertical column
        self.stem_span = {}       # draw(stems=): trunk leads searched along the whole trunk
        self.steps = frozenset()  # draw(steps=): edges that also try the step-around shapes
        cloud = spec.cloud_id()
        self.cloud = geom.groups[cloud].rect if cloud in geom.groups else None
        # {(node id, side): [(edge n, end, port offset, spec line, trunk)]}: the ports the
        # edges' chosen shapes take (draw() fills it after _assign_ports)
        self.side_use: Dict[Tuple[str, str], List[Tuple[int, str, float, int, bool]]] = {}
        # the same for the ends of routes already drawn on a side their chosen shape does
        # not use (a fallback shape, a detour): draw() adds each route as it commits it, so
        # the next fallback onto that side takes a port of its own (_note_drawn)
        self.drawn_use: Dict[Tuple[str, str], List[Tuple[int, str, float, int, bool]]] = {}


@dataclass
class _EG:
    """Endpoint geometry."""
    id: str
    kind: str
    box: Box             # icon or rect
    cx: float
    cy: float
    bottom: float        # bottom port y
    rowc: float          # group: its row center (or rect center)
    colc: float


def _eg(spec: Spec, geom: Geometry, eid: str, kind: str) -> _EG:
    if kind == "group":
        r = geom.groups[eid].rect
        g = spec.groups[eid]
        rowc = geom.rows[g.rows[0]] if g.rows and g.rows[0] == g.rows[1] and g.rows[0] in geom.rows else r.cy
        colc = geom.cols[g.cols[0]] if g.cols and g.cols[0] == g.cols[1] and g.cols[0] in geom.cols else r.cx
        if not r.y0 < rowc < r.y1:
            rowc = r.cy
        if not r.x0 < colc < r.x1:
            colc = r.cx
        return _EG(eid, kind, r, r.cx, r.cy, r.y1 + K.GROUP_END_GAP, rowc, colc)
    n = geom.nodes[eid]
    bottom = (n.last_baseline + K.BOTTOM_PORT_GAP) if n.lines else n.icon.y1 + K.END_GAP
    return _EG(eid, kind, n.icon, n.cx, n.cy, bottom, n.cy, n.cx)


def _port(g: _EG, side: str, toward: float, off: float = 0.0) -> Pt:
    """Where a line meets an endpoint on `side`; toward = the other end's coordinate along
    the side (a group uses it when it faces the side, else its row / column center)."""
    b = g.box
    if g.kind == "group":
        if side in HORIZ:
            y = toward if b.y0 + 4 < toward < b.y1 - 4 else g.rowc
            return (b.x0 - K.GROUP_END_GAP if side == "left" else b.x1 + K.GROUP_END_GAP, y + off)
        x = toward if b.x0 + 4 < toward < b.x1 - 4 else g.colc
        return (x + off, b.y0 - K.GROUP_END_GAP if side == "top" else b.y1 + K.GROUP_END_GAP)
    if side == "left":
        return (b.x0 - K.END_GAP, g.cy + off)
    if side == "right":
        return (b.x1 + K.END_GAP, g.cy + off)
    if side == "top":
        return (g.cx + off, b.y0 - K.END_GAP)
    return (g.cx + off, g.bottom)


def _simplify(pts: Sequence[Pt]) -> List[Pt]:
    out: List[Pt] = []
    for p in pts:
        p = (float(p[0]), float(p[1]))
        if out and abs(out[-1][0] - p[0]) < 1e-6 and abs(out[-1][1] - p[1]) < 1e-6:
            continue
        if len(out) >= 2:
            (x0, y0), (x1, y1) = out[-2], out[-1]
            if (abs(x0 - x1) < 1e-6 and abs(x1 - p[0]) < 1e-6) or (abs(y0 - y1) < 1e-6 and abs(y1 - p[1]) < 1e-6):
                # collinear: drop the middle point unless the line doubles back
                if (x1 - x0) * (p[0] - x1) >= 0 and (y1 - y0) * (p[1] - y1) >= 0:
                    out[-1] = p
                    continue
        out.append(p)
    return out


def _len(p: Pt, q: Pt) -> float:
    return math.hypot(q[0] - p[0], q[1] - p[1])


# =======================================================================================
# draw(): candidate validation

def _segment_problems(ctx: _Ctx, p: Pt, q: Pt, headers: bool) -> Tuple[str, ...]:
    """Cache only static obstacle tests, scoped to this solved drawing."""
    key = (tuple(p), tuple(q), headers)
    if key in ctx.segment_checks:
        return ctx.segment_checks[key]
    probs = []
    x0, x1 = (p[0], q[0]) if p[0] <= q[0] else (q[0], p[0])
    y0, y1 = (p[1], q[1]) if p[1] <= q[1] else (q[1], p[1])
    horiz = abs(p[1] - q[1]) < 0.5
    vert = abs(p[0] - q[0]) < 0.5
    icons, texts, borders = ctx.icon_t, ctx.text_t, ctx.borders
    # Exact orthogonal segments can only hit obstacles containing their fixed
    # coordinate. Keep the existing tests/order within that smaller static set.
    if p[1] == q[1] or p[0] == q[0]:
        axis = 1 if p[1] == q[1] else 0
        pos = p[axis]
        band_key = (axis, pos)
        if band_key not in ctx.obstacle_bands:
            ctx.obstacle_bands[band_key] = (
                [(t, b) for t, b in ctx.icon_t if t[axis] <= pos <= t[axis + 2]],
                [(t, b) for t, b in ctx.text_t if t[axis] <= pos <= t[axis + 2]],
                [b for b in ctx.borders if b[0] == ("h" if axis else "v")
                 and abs(pos - b[1]) < K.HUG_CLEAR])
        icons, texts, borders = ctx.obstacle_bands[band_key]
    if headers:
        for gid, b in ctx.headers:
            if CL.segment_in_header({"p": p, "q": q}, b.t()):
                probs.append(f"LINE IN HEADER {gid}")
                break
    for t, b in icons:
        if t[0] <= x1 and x0 <= t[2] and t[1] <= y1 and y0 <= t[3] and CL.seg_hits_box(p, q, t):
            probs.append(f"LINE OVER ICON ({b.x0:g},{b.y0:g})")
            break
    for t, b in texts:
        if t[0] <= x1 and x0 <= t[2] and t[1] <= y1 and y0 <= t[3] and CL.seg_hits_box(p, q, t):
            probs.append(f"LINE OVER TEXT ({b.x0:.0f},{b.y0:.0f})")
            break
    for ax, pos, lo, hi, gid in borders:
        if horiz and ax == "h":
            d, s0, s1 = abs(p[1] - pos), max(min(p[0], q[0]), lo), min(max(p[0], q[0]), hi)
        elif vert and ax == "v":
            d, s0, s1 = abs(p[0] - pos), max(min(p[1], q[1]), lo), min(max(p[1], q[1]), hi)
        else:
            continue
        if d < K.HUG_CLEAR and s1 - s0 > K.HUG_OVERLAP:
            probs.append(f"LINE HUGS BORDER {gid}")
            break
    result = tuple(probs)
    ctx.segment_checks[key] = result
    return result


def _line_problems(ctx: _Ctx, pts: Sequence[Pt], hs: bool, he: bool, headers: bool = False) -> List[str]:
    """What check_layout would say about these segments (plus a 1 px margin round icons)."""
    probs = []
    segs = list(zip(pts, pts[1:]))
    if not segs:
        return ["no segment"]
    for i, (p, q) in enumerate(segs):
        probs.extend(_segment_problems(ctx, p, q, headers))
        horiz = abs(p[1] - q[1]) < 0.5
        vert = abs(p[0] - q[0]) < 0.5
        if i and not (horiz or vert):
            probs.append("diagonal")
    for i in range(1, len(segs)):            # doubling back on itself
        (p0, p1), (q0, q1) = segs[i - 1], segs[i]
        d1 = (p1[0] - p0[0], p1[1] - p0[1])
        d2 = (q1[0] - q0[0], q1[1] - q0[1])
        if d1[0] * d2[0] + d1[1] * d2[1] < 0:
            probs.append("doubles back")
    if he and _len(*segs[-1]) < K.MIN_ARROW:
        probs.append("SHORT ARROW (end)")
    if hs and _len(*segs[0]) < K.MIN_ARROW:
        probs.append("SHORT ARROW (start)")
    return probs


def _name_prob(ctx: _Ctx, p: str) -> str:
    """A _line_problems entry with the node (or group) it hits named as the drawing shows it."""
    b = re.match(r"(LINE HUGS BORDER|LINE IN HEADER) (\S+)$", p)
    if b and b.group(2) in ctx.spec.groups:
        return f"{b.group(1)} of {M.group_name(ctx.spec, b.group(2))}"
    m = re.match(r"(LINE OVER (?:TEXT|ICON)) \((-?[\d.]+),(-?[\d.]+)\)$", p)
    if not m:
        return p
    x, y = float(m.group(2)), float(m.group(3))
    for nid, n in ctx.geom.nodes.items():
        if m.group(1).endswith("ICON") and abs(n.icon.x0 - x) < 1 and abs(n.icon.y0 - y) < 1:
            return f"{m.group(1)} of {M.node_name(ctx.spec, nid)}"
        for t in n.lines:
            b = t.box(conservative=True)
            if m.group(1).endswith("TEXT") and abs(b.x0 - x) < 1 and abs(b.y0 - y) < 1:
                return f"{m.group(1)} {t.text!r} of {M.node_name(ctx.spec, nid)}"
    for gid, g in ctx.geom.groups.items():
        for t in (g.title, g.cidr):
            if t and abs(t.box().x0 - x) < 1 and abs(t.box().y0 - y) < 1:
                return f"{m.group(1)} {t.text!r} ({M.group_name(ctx.spec, gid)}'s header)"
    return p


def _expr_text(e: M.Expr) -> str:
    base = {"num": "", "col": f"col.{e.ref}", "row": f"row.{e.ref}", "gap": f"gap({e.ref},{e.ref2})",
            "label": f"{e.ref}.label.{e.attr}"}.get(e.kind, f"{e.ref}.{e.attr}")
    if not base:
        return M.fmt_num(e.offset)
    return base + (f"{'+' if e.offset > 0 else '-'}{M.fmt_num(abs(e.offset))}" if e.offset else "")


def _subtract(lo: float, hi: float, blocks) -> List[Tuple[float, float]]:
    free, cur = [], lo
    for s, t in sorted(blocks):
        if t < cur:
            continue
        if s > cur:
            free.append((cur, min(s, hi)))
        cur = max(cur, t)
        if cur >= hi:
            break
    if cur <= hi:
        free.append((cur, hi))
    return [(a, b) for a, b in free if b - a >= 0 and a <= hi and b >= lo]


def _free(ctx: _Ctx, leg_x: bool, lo: float, hi: float, s0: float, s1: float, clear: float,
          headers: bool = False):
    """Free stretches for a leg at v ∈ [lo, hi] (x when leg_x: a vertical leg) running
    s0..s1 on the other axis: icons and labels + 4, parallel borders + clear blocked."""
    if lo > hi:
        return []
    s0, s1 = min(s0, s1), max(s0, s1)
    blocks = []
    obstacles = ctx.icons + ctx.texts + ([b for _, b in ctx.headers] if headers else [])
    for b in obstacles:
        a0, a1, o0, o1 = (b.x0, b.x1, b.y0, b.y1) if leg_x else (b.y0, b.y1, b.x0, b.x1)
        if o1 + OBST_CLEAR > s0 and o0 - OBST_CLEAR < s1:
            blocks.append((a0 - OBST_CLEAR, a1 + OBST_CLEAR))
    for ax, pos, l0, l1, _ in ctx.borders:
        if (ax == "v") == leg_x and min(l1, s1) - max(l0, s0) > K.HUG_OVERLAP:
            blocks.append((pos - clear, pos + clear))
    return _subtract(lo, hi, blocks)


# =======================================================================================
# draw(): one edge's route

@dataclass
class _Route:
    n: int
    shape: str
    pts: List[Pt]            # what is drawn
    hs: bool                 # marker-start drawn
    he: bool                 # marker-end drawn
    probs: List[str] = field(default_factory=list)
    stem: Tuple[int, int] = (0, 0)   # segment index range of the trunk's shared part (stem)
    bend: Optional[float] = None
    quality: int = 3                 # 0 clean + label/badge at their first spot, 1 clean + placed, 2 clean, 3 dirty
    joined: bool = False             # a trunk follower re-drawn onto its lead's line (the lead reports the shape)
    one: bool = False                # rule 0's one-bend line, taken for the two-bend shape (no warning)


class _Edge:
    """Everything draw() needs about one edge: endpoints, sides, ports, chains."""

    def __init__(self, ctx: _Ctx, e: Edge, t: _Topo):
        self.e, self.t = e, t
        spec, geom = ctx.spec, ctx.geom
        self.A = _eg(spec, geom, e.a, e.a_kind)
        self.B = _eg(spec, geom, e.b, e.b_kind)
        self.na, self.nb, _ = _nonshared(spec, e)
        dx = t.dx if t.dx in (1, -1) else (1 if self.B.cx >= self.A.cx else -1)
        dy = t.dy if t.dy in (1, -1) else (1 if self.B.cy >= self.A.cy else -1)
        self.dx, self.dy = dx, dy
        self.off_a = e.from_offset or 0.0
        self.off_b = e.to_offset or 0.0
        # a group end measured from the group's center (its row / column center) instead of
        # the other end's coordinate: a trunk's shared group end, where every instance meets
        # at one point, and an overlay end with from_offset / to_offset (0 is the center:
        # an overlay spans its members' rows, so the other end's row is no reference)
        def pinned(eid, kind, off, end):
            return kind == "group" and (t.pin == end or (off is not None and spec.groups[eid].overlay))
        self.pin_a = pinned(e.a, e.a_kind, e.from_offset, "a")
        self.pin_b = pinned(e.b, e.b_kind, e.to_offset, "b")
        follower = t.trunk is not None and t.first != e.n
        self.hs = e.head_start and not (t.trunk == "fork" and follower)
        self.he = e.head_end and not (t.trunk == "merge" and follower)

    def sides(self, shape: str) -> Tuple[str, str]:
        """The chosen shape uses the topology's sides (hints included); an alternative
        shape takes plain sides by direction."""
        t, e = self.t, self.e
        if shape == t.shape:
            sa, sb = t.side_a, t.side_b
            d = _sides(e, shape, self.dx, self.dy)
            return sa or d[0], sb or d[1]
        return _sides(Edge(e.n, e.a, e.b, e.op), shape, self.dx, self.dy)

    def port(self, end: str, side: str, off: float = 0.0) -> Pt:
        """Where `end` meets its endpoint on `side` (_port), off px along the side; a
        pinned group end (pin_a / pin_b) from the group's center on that side."""
        g, other = (self.A, self.B) if end == "a" else (self.B, self.A)
        if self.pin_a if end == "a" else self.pin_b:
            toward = g.rowc if side in HORIZ else g.colc
        else:
            toward = other.cy if side in HORIZ else other.cx
        return _port(g, side, toward, off)

    def ends(self, shape: str, oa: float, ob: float) -> Tuple[Pt, Pt]:
        sa, sb = self.sides(shape)
        return self.port("a", sa, oa), self.port("b", sb, ob)

    def aligned(self) -> bool:
        """A straight H / V whose two ends really share the line (no colspan jog)."""
        if self.t.shape == H:
            return self.A.kind == "group" or self.B.kind == "group" or abs(self.A.cy - self.B.cy) < 0.5
        if self.t.shape == V:
            return self.A.kind == "group" or self.B.kind == "group" or abs(self.A.cx - self.B.cx) < 0.5
        return False


CLEAR_REACH = 240     # px an author's bend / points piece is searched for its nearest clear value
CLEAR_SPARE = 2       # px the values either side of a suggested one must be clean too


def _beside_lines(pts: Sequence[Pt], others: Sequence[Tuple[Pt, Pt]]) -> bool:
    """Does a piece of pts run along one of the other flows' pieces closer than a lane
    (LANE_PITCH), overlapping it (read as one line: LINE ON LINE)?"""
    for p, q in zip(pts, pts[1:]):
        for a, b in others:
            if abs(p[1] - q[1]) < 0.5 and abs(a[1] - b[1]) < 0.5:
                d, lo, hi = abs(p[1] - a[1]), max(min(p[0], q[0]), min(a[0], b[0])), min(max(p[0], q[0]), max(a[0], b[0]))
            elif abs(p[0] - q[0]) < 0.5 and abs(a[0] - b[0]) < 0.5:
                d, lo, hi = abs(p[0] - a[0]), max(min(p[1], q[1]), min(a[1], b[1])), min(max(p[1], q[1]), max(a[1], b[1]))
            else:
                continue
            if d < LANE_PITCH and hi - lo > 0.5:
                return True
    return False


def _own_end_touch(ctx: _Ctx, x: "_Edge", k: int, n: int, prob: str) -> bool:
    """An end piece's LINE OVER ICON on its own end node's icon: a `points` end written on
    the icon border (a.y0) touches the router's 1px margin; check_layout's attach test
    judges it, not this search."""
    m = re.match(r"LINE OVER ICON \((-?[\d.]+),(-?[\d.]+)\)$", prob)
    if not m or k not in (0, n - 1):
        return False
    ref = x.e.a if k == 0 else x.e.b
    node = ctx.geom.nodes.get(ref)
    return node is not None and abs(node.icon.x0 - float(m.group(1))) < 1 and abs(node.icon.y0 - float(m.group(2))) < 1


def _clean(ctx: _Ctx, x: "_Edge", pts: Sequence[Pt], others, own_ends: bool = False) -> bool:
    """No _line_problems (own_ends: but an end piece touching its own end's icon) and no
    piece along another flow's line."""
    if _beside_lines(pts, others):
        return False
    if not own_ends:
        return not _line_problems(ctx, pts, x.hs, x.he, x.e.n in ctx.avoid_headers)
    segs = list(zip(pts, pts[1:]))
    for k, (p, q) in enumerate(segs):
        if any(not _own_end_touch(ctx, x, k, len(segs), pr)
               for pr in _segment_problems(ctx, p, q, x.e.n in ctx.avoid_headers)):
            return False
    return not [pr for pr in _line_problems(ctx, pts, x.hs, x.he) if not pr.startswith("LINE ")]


def _nearest_clear(ctx: _Ctx, x: "_Edge", at: float, make, others, own_ends: bool = False) -> Optional[float]:
    """The value nearest `at` (1px steps, within CLEAR_REACH) whose polyline make(v) is
    _clean, and so are the values CLEAR_SPARE either side (a value at the very edge of a
    margin reads as touching it, and a re-solve may shift it a little); None when none is."""
    seen: Dict[float, bool] = {}

    def ok(v):
        if v not in seen:
            pts = make(v)
            seen[v] = pts is not None and _clean(ctx, x, pts, others, own_ends)
        return seen[v]

    span = (-CLEAR_SPARE, CLEAR_SPARE)
    for k in range(1, CLEAR_REACH + 1):
        for v in (at - k, at + k):
            if ok(v) and all(ok(v + o) for o in span):
                return v
    return None


def _piece_tries(ctx: _Ctx, x: "_Edge", shape: str, pts: Sequence[Pt], bend, others,
                 hits: Sequence[TextHit]) -> Tuple[Tuple[PieceTry, ...], str]:
    """For a line in `shape` (drawn as pts with `bend`) whose piece runs over text: the spec
    field that moves the first such piece — from_offset / to_offset for an end piece,
    bend_x / bend_y for the middle one of three — at the nearest value (CLEAR_REACH, values
    CLEAR_SPARE either side clean too) at which the whole line is clean here. ((), why)
    when there is none. Unverified: layout.summary draws it again from the spec."""
    if not hits:
        return (), ""
    e, t = x.e, x.t
    if t.trunk is not None:
        return (), "a trunk line: its pieces are shared with the other instances"
    if shape != t.shape or shape not in (H, V, HV, VH, HVH, VHV) or len(pts) < 2:
        return (), f"the line is drawn {shape}, not as its own {t.shape}: no field of its own moves that piece"
    k, n = hits[0].piece, hits[0].pieces
    pa, pb = pts[0], pts[-1]
    if n == 1:
        return (), "a straight line: moving it means moving an end node"
    if k in (0, n - 1):
        end = "a" if k == 0 else "b"
        fixed = e.from_offset if end == "a" else e.to_offset
        p0, q0 = x.ends(shape, 0.0, 0.0)
        base = p0 if end == "a" else q0
        here = pa if end == "a" else pb
        vertical = hits[0].axis == "v"      # a vertical end piece leaves a top / bottom side
        i = 0 if vertical else 1
        now = here[i] - base[i]
        g = x.A if end == "a" else x.B
        half = (g.box.x1 - g.box.x0 if i == 0 else g.box.y1 - g.box.y0) / 2

        def make(d, end=end, i=i):
            if abs(now + d) > half:
                return None         # an offset past the side's end leaves the icon (box)
            a, b = list(pa), list(pb)
            (a if end == "a" else b)[i] += d
            return _drawn(x, shape, tuple(a), tuple(b), bend, None)[0]

        d = _nearest_clear(ctx, x, 0.0, make, others)
        if d is None:
            return (), (f"no {'from' if end == 'a' else 'to'}_offset along that side "
                        f"(±{M.fmt_num(half)}) draws a clean {shape}")
        name = "from_offset" if end == "a" else "to_offset"
        v = round(now + d, 1)
        return (PieceTry(name, v, M.fmt_num(fixed) if fixed is not None else f"none; port at {M.fmt_num(now)}",
                         f"{name}: {M.fmt_num(v)}"),), ""
    if n == 3 and k == 1 and shape in (H, V, HVH, VHV) and isinstance(bend, (int, float)):
        leg = "bend_x" if shape in (HVH, H) else "bend_y"
        hint = getattr(e, leg)
        v = _nearest_clear(ctx, x, bend, lambda v: _drawn(x, shape, pa, pb, v, None)[0], others)
        if v is None:
            return (), f"no {leg} within {CLEAR_REACH}px draws a clean {shape}"
        if isinstance(hint, M.Expr) and hint.kind != "num":
            return (PieceTry(leg, replace(hint, offset=hint.offset + v - bend),
                             f"{_expr_text(hint)} = {M.fmt_num(bend)}", f"{leg}: {_with_offset(hint, v - bend)}"),), ""
        now = (M.fmt_num(bend) if isinstance(hint, M.Expr) else f"{hint} = {M.fmt_num(bend)}" if hint
               else f"none; the router's {M.fmt_num(bend)}")
        # the spec's bend fields hold an Expr (or "gap"): a plain number is Expr("num")
        return (PieceTry(leg, M.Expr("num", offset=float(v)), now, f"{leg}: {M.fmt_num(v)}"),), ""
    return (), "the piece over the text is not an end piece or a single middle bend"


def _with_offset(hint: M.Expr, delta: float) -> str:
    """The author's bend expression moved by delta, with the value it has now."""
    if hint.kind == "num":
        return M.fmt_num(hint.offset + delta)
    return _expr_text(replace(hint, offset=hint.offset + delta))


def _points_try(ctx: _Ctx, x: "_Edge", pts: Sequence[Pt], others) -> str:
    """For a `points` line with problems: the one piece move (the nearest clear value of the
    first piece that has a problem) that clears the whole line, as a points edit; ""."""
    pts = list(pts)
    n = len(pts) - 1
    for k, (p, q) in enumerate(zip(pts, pts[1:])):
        if all(_own_end_touch(ctx, x, k, n, pr) for pr in _segment_problems(ctx, p, q, x.e.n in ctx.avoid_headers)) \
                and not _beside_lines([p, q], others):
            continue
        vert, horiz = abs(p[0] - q[0]) < 0.5, abs(p[1] - q[1]) < 0.5
        if not (vert or horiz) or k in (0, len(pts) - 2):
            continue        # an end piece moves its end off the node: not a one-value change
        i = 0 if vert else 1

        def make(v, k=k, i=i):
            new = [list(t) for t in pts]
            new[k][i] = new[k + 1][i] = v
            return [tuple(t) for t in new]

        v = _nearest_clear(ctx, x, p[i], make, others, own_ends=True)
        if v is not None:
            a = "x" if vert else "y"
            return (f"points: move the {'vertical' if vert else 'horizontal'} piece at {a}={M.fmt_num(p[i])} "
                    f"(points {k + 1}–{k + 2}) to {a}={M.fmt_num(v)}, the nearest clear value")
    return ""


def _path(shape: str, pa: Pt, pb: Pt, bend: Optional[float]) -> List[Pt]:
    if shape.startswith("U"):            # a detour out of one side of both ends
        shape = shape[1:]
    if shape == H:
        if abs(pa[1] - pb[1]) < 0.5:
            return [pa, pb]
        x = bend if bend is not None else (pa[0] + pb[0]) / 2
        return [pa, (x, pa[1]), (x, pb[1]), pb]
    if shape == V:
        if abs(pa[0] - pb[0]) < 0.5:
            return [pa, pb]
        y = bend if bend is not None else (pa[1] + pb[1]) / 2
        return [pa, (pa[0], y), (pb[0], y), pb]
    if shape == HVH:
        return [pa, (bend, pa[1]), (bend, pb[1]), pb]
    if shape == VHV:
        return [pa, (pa[0], bend), (pb[0], bend), pb]
    if shape == HV:
        return [pa, (pb[0], pa[1]), pb]
    if shape == VH:
        return [pa, (pa[0], pb[1]), pb]
    if shape == VHVH:
        return [pa, (pa[0], bend[0]), (bend[1], bend[0]), (bend[1], pb[1]), pb]
    if shape == HVHV:
        return [pa, (bend[0], pa[1]), (bend[0], bend[1]), (pb[0], bend[1]), pb]
    raise ValueError(shape)


def _stem_spans(xs: Dict[int, "_Edge"], stems) -> Dict[int, Tuple[Pt, Pt]]:
    """{lead n: ((x lo, x hi), (y lo, y hi))} of the ends of every member of the trunks led
    by `stems`: the run their shared bend's leg covers once the followers join it."""
    out = {}
    for n in stems:
        lead = xs.get(n)
        if lead is None or lead.t.trunk is None or lead.t.first != n:
            continue
        ends = [p for x in xs.values() if x.t.trunk is not None and x.t.first == n
                for p in ((x.A.cx, x.A.cy), (x.B.cx, x.B.cy))]
        out[n] = ((min(p[0] for p in ends), max(p[0] for p in ends)),
                  (min(p[1] for p in ends), max(p[1] for p in ends)))
    return out


def _bends(ctx: _Ctx, x: _Edge, shape: str, pa: Pt, pb: Pt) -> List[float]:
    """Ordered bend coordinates for a HVH (x of the vertical) / VHV (y of the horizontal);
    a V / H with a jog uses the same search. [] for shapes without a free bend."""
    e, m = x.e, ctx.m
    if shape in (HVH, H):
        leg_x, i = True, 0
    elif shape in (VHV, V):
        leg_x, i = False, 1
    else:
        return []
    if shape in (H, V) and abs(pa[1 - i] - pb[1 - i]) < 0.5:
        return []
    hint = e.bend_x if leg_x else e.bend_y
    if hint is not None and hint != "gap":
        try:
            return [M.eval_expr(hint, ctx.geom)]
        except (KeyError, ValueError):
            pass
    if shape in (HVH, VHV):
        sa, sb = x.sides(shape)
        if _same_side(shape, sa, sb, x.t.dy if leg_x else x.t.dx):
            return _out_and_back(ctx, x, leg_x, i, pa, pb, sa)
    a, b = pa[i], pb[i]
    d = 1 if b >= a else -1
    if shape in (H, V):          # a jog: the bend runs along the other axis
        a, b = pa[i], pb[i]
    s0, s1 = pa[1 - i], pb[1 - i]
    span = ctx.stem_span.get(e.n) if shape in (HVH, VHV) else None
    if span is not None:
        # a stem the followers extend: its leg runs along the whole trunk
        s0, s1 = min(s0, s1, span[1 - i][0]), max(s0, s1, span[1 - i][1])
    min_a = K.MIN_ARROW if x.hs else MIN_SEG
    min_b = K.MIN_ARROW if x.he else MIN_SEG
    lo, hi = (a + min_a, b - min_b) if d > 0 else (b + min_b, a - min_a)
    # the gutter: outside a's groups that lie before b, and b's that lie after that
    ga, gb = a, b
    for gid in x.na:
        r = ctx.geom.groups[gid].rect
        edge = (r.x1 if d > 0 else r.x0) if leg_x else (r.y1 if d > 0 else r.y0)
        if (edge - ga) * d >= 0 and (b - edge) * d > 0:
            ga = edge
        else:
            break
    for gid in x.nb:
        r = ctx.geom.groups[gid].rect
        edge = (r.x0 if d > 0 else r.x1) if leg_x else (r.y0 if d > 0 else r.y1)
        if (edge - ga) * d > 0 and (gb - edge) * d >= 0:
            gb = edge
        else:
            break
    if x.t.trunk == "fork" and ga == a and x.nb:
        r = ctx.geom.groups[x.nb[0]].rect          # bare source: trunk inside the target's box
        edge = (r.x0 if d > 0 else r.x1) if leg_x else (r.y0 if d > 0 else r.y1)
        if (edge - a) * d > 0 and (b - edge) * d > 0:
            ga, gb = edge, b
    glo, ghi = (max(lo, ga), min(hi, gb)) if d > 0 else (max(lo, gb), min(hi, ga))
    want = b - d * m.arrow_target if x.he or (x.t.trunk == "merge") else None
    out: List[float] = []

    def push(v):
        r = round(v * 2) / 2
        v = r if lo - 1e-6 <= r <= hi + 1e-6 else v
        if lo - 1e-6 <= v <= hi + 1e-6 and all(abs(v - u) > 0.25 for u in out):
            out.append(v)

    tiers = []
    for (l, h) in ((glo, ghi), (lo, hi)):
        for clear in (m.trunk_clear, K.HUG_CLEAR):
            tiers.append(_free(ctx, leg_x, l, h, s0, s1, clear, x.e.n in ctx.avoid_headers))
    for free in tiers:
        free = sorted(free, key=lambda iv: -abs((iv[0] + iv[1]) / 2 - a))   # target side first
        if want is not None:
            for f0, f1 in free:
                if f0 <= want <= f1:
                    push(want)
        for f0, f1 in free:
            c = (f0 + f1) / 2
            push(c)
            for k in (1, 2, 3):
                for s in (d, -d):
                    v = c + s * k * NUDGE
                    if f0 <= v <= f1:
                        push(v)
    if not out and lo <= hi:
        push((lo + hi) / 2)
    return out


def _out_and_back(ctx: _Ctx, x: _Edge, leg_x: bool, i: int, pa: Pt, pb: Pt, side: str) -> List[float]:
    """Bends of a HVH / VHV out of the same side of both ends and back (from_side = to_side,
    e.g. a replication line beside one column): beyond both ports by the end segments,
    clear of icons and labels along the leg, trunk_clear then HUG_CLEAR from parallel
    borders; nearest first, up to 15 nudges out and HUG_CLEAR inside the innermost box
    holding both ends (or the canvas); on top inside that box, below its header by
    HUG_CLEAR or the label's room above the leg, whichever is more (plan: the same wall)."""
    m, geom = ctx.m, ctx.geom
    sgn = 1 if side in ("right", "bottom") else -1
    min_a = K.MIN_ARROW if x.hs else MIN_SEG
    min_b = K.MIN_ARROW if x.he else MIN_SEG
    near = (max if sgn > 0 else min)(pa[i] + sgn * min_a, pb[i] + sgn * min_b)
    far = near + sgn * 15 * NUDGE
    common = _nonshared(ctx.spec, x.e)[2]
    clear = K.HUG_CLEAR
    if common:
        r = geom.groups[common[0]].rect
        wall = (r.x1 if sgn > 0 else r.x0) if leg_x else (r.y1 if sgn > 0 else r.y0)
        if side == "top":           # the header band is wall too, and the label sits above the leg
            wall += _header_band(ctx.spec, common[0])
            clear = max(clear, _leg_room(m, x.e, leg_x, False))
    else:
        wall = ((geom.canvas_w if leg_x else geom.canvas_h) if sgn > 0 else 0.0)
    wall -= sgn * clear
    far = min(far, wall) if sgn > 0 else max(far, wall)
    lo, hi = sorted((near, far))
    if (far - near) * sgn < 0:
        return []
    out: List[float] = []
    for clear in (m.trunk_clear, K.HUG_CLEAR):
        free = _free(ctx, leg_x, lo, hi, pa[1 - i], pb[1 - i], clear, x.e.n in ctx.avoid_headers)
        for f0, f1 in sorted(free, key=lambda iv: abs((iv[0] if sgn > 0 else iv[1]) - near)):
            start = math.ceil(f0 * 2) / 2 if sgn > 0 else math.floor(f1 * 2) / 2
            for k in range(4):
                v = start + sgn * k * NUDGE
                if f0 - 1e-6 <= v <= f1 + 1e-6 and all(abs(v - u) > 0.25 for u in out):
                    out.append(v)
    return out


def _candidates(ctx: _Ctx, x: _Edge, ports: Dict[Tuple[int, str], float]):
    """(shape, pa, pb, bend) in preference order: the chosen shape's bends, then the
    alternative shapes'. An alternative's end on a side another edge's chosen shape uses
    takes a port of its own beside that edge's, on either end of their row (_end_offs)."""
    t = x.t
    out = []
    for k, shape in enumerate((t.shape,) + ALTERNATIVES.get(t.shape, ())):
        if k == 0:
            oa = x.off_a if x.e.from_offset is not None else ports.get((x.e.n, "a"), 0.0)
            ob = x.off_b if x.e.to_offset is not None else ports.get((x.e.n, "b"), 0.0)
        else:
            sa, sb = x.sides(shape)
            oa, ob = _end_offs(ctx, x, "a", sa, ports), _end_offs(ctx, x, "b", sb, ports)
        for a_off, b_off in itertools.product(oa if k else [oa], ob if k else [ob]):
            pa, pb = x.ends(shape, a_off, b_off)
            bends = _bends(ctx, x, shape, pa, pb)
            if shape in (HVH, VHV) and not bends:
                continue
            for b in (bends or [None]):
                out.append((shape, pa, pb, b))
    if x.e.n in ctx.steps:
        out += _steps(ctx, x, ports)
    out += _detours(ctx, x, ports)
    return out


STEP_TRIES = 4        # lane and leg values tried per side (nearest first)


def _steps(ctx: _Ctx, x: _Edge, ports: Dict[Tuple[int, str], float]):
    """Step-around candidates (line-cross ticket 03) for a line whose straight piece runs
    along its source's row (column) over another node: a VHVH out of the source's bottom or
    top side, a horizontal lane in the first free stretch beyond that side's port (clear of
    icons and labels along the whole run between the ends), a vertical leg in the free
    stretch between the ends (the target's arrow_target first, as a HVH bend) and into the
    target's facing left / right side; HVHV the same turned by 90°. Shortest first. An
    author placement never gets here (draw(steps=) names engine-routed edges only)."""
    A, B = x.A, x.B
    min_a = K.MIN_ARROW if x.hs else MIN_SEG
    min_b = K.MIN_ARROW if x.he else MIN_SEG
    headers = x.e.n in ctx.avoid_headers
    out = []
    for shape, i, dx in ((VHVH, 1, B.cx - A.cx), (HVHV, 0, B.cy - A.cy)):
        if abs(dx) < 0.5:
            continue
        d = 1 if dx > 0 else -1
        sb = (_hside if shape == VHVH else _vside)(-d)
        firsts = VERT if shape == VHVH else HORIZ
        for sa in firsts:
            pa = x.port("a", sa, _end_off(ctx, x, "a", sa, ports))
            pb = x.port("b", sb, _end_off(ctx, x, "b", sb, ports))
            sgn = 1 if sa in ("bottom", "right") else -1
            # the lane: beyond the source's port, running from the source to the target
            near = pa[i] + sgn * min_a
            far = near + sgn * 15 * NUDGE
            # inside the innermost box holding both ends (or the canvas), as an out-and-back
            common = _nonshared(ctx.spec, x.e)[2]
            if common:
                r = ctx.geom.groups[common[0]].rect
                wall = (r.y1 if sgn > 0 else r.y0) if i == 1 else (r.x1 if sgn > 0 else r.x0)
            else:
                wall = ((ctx.geom.canvas_h if i == 1 else ctx.geom.canvas_w) if sgn > 0 else 0.0)
            wall -= sgn * K.HUG_CLEAR
            far = min(far, wall) if sgn > 0 else max(far, wall)
            if (far - near) * sgn < 0:
                continue
            lo, hi = sorted((near, far))
            lanes: List[float] = []
            for clear in (ctx.m.trunk_clear, K.HUG_CLEAR):
                for f0, f1 in sorted(_free(ctx, i == 0, lo, hi, pa[1 - i], pb[1 - i], clear, headers),
                                     key=lambda iv: abs((iv[0] if sgn > 0 else iv[1]) - near)):
                    start = math.ceil(f0 * 2) / 2 if sgn > 0 else math.floor(f1 * 2) / 2
                    for k in range(2):
                        v = start + sgn * k * NUDGE
                        if f0 - 1e-6 <= v <= f1 + 1e-6 and all(abs(v - u) > 0.25 for u in lanes):
                            lanes.append(v)
                if lanes:
                    break
            for lane in lanes[:STEP_TRIES]:
                # the leg: between the ends, the target's last piece at least min_b long
                a0, b0 = pa[1 - i], pb[1 - i]
                llo, lhi = (a0 + NUDGE, b0 - min_b) if d > 0 else (b0 + min_b, a0 - NUDGE)
                want = b0 - d * ctx.m.arrow_target
                legs: List[float] = []
                for clear in (ctx.m.trunk_clear, K.HUG_CLEAR):
                    free = _free(ctx, i == 1, llo, lhi, lane, pb[i], clear, headers)
                    for f0, f1 in sorted(free, key=lambda iv: -abs((iv[0] + iv[1]) / 2 - a0)):
                        for v in ([want] if f0 <= want <= f1 else []) + [(f0 + f1) / 2]:
                            v = round(v * 2) / 2
                            if f0 - 1e-6 <= v <= f1 + 1e-6 and all(abs(v - u) > 0.25 for u in legs):
                                legs.append(v)
                    if legs:
                        break
                for leg in legs[:STEP_TRIES]:
                    out.append((shape, pa, pb, (lane, leg)))
    def length(c):
        pts = _path(*c)
        return sum(_len(p, q) for p, q in zip(pts, pts[1:]))
    return sorted(out, key=length)


def _side_use(xs: Dict[int, "_Edge"], ports: Dict[Tuple[int, str], float]):
    """The node sides the edges' chosen shapes use and the port offset each takes there."""
    out: Dict[Tuple[str, str], List[Tuple[int, str, float, int, bool]]] = {}
    for n, y in xs.items():
        if y.t.shape == P:
            continue
        sa, sb = y.sides(y.t.shape)
        trunk = bool(y.e.trunk or y.e.fork)
        for end, eid, kind, side, fixed in (("a", y.e.a, y.e.a_kind, sa, y.e.from_offset),
                                            ("b", y.e.b, y.e.b_kind, sb, y.e.to_offset)):
            if kind != "node" or side is None:
                continue
            off = fixed if fixed is not None else ports.get((n, end), 0.0)
            out.setdefault((eid, side), []).append((n, end, off, y.e.line, trunk))
    return out


def _side_taken(ctx: _Ctx, x: "_Edge", end: str, side: str) -> List[float]:
    """Port offsets other edges take on `side` of x's end node: their chosen shapes' and
    those of routes already drawn there in another shape (ctx.drawn_use); the instances of
    x's own trunk line share its stem and don't count."""
    e = x.e
    eid, kind = (e.a, e.a_kind) if end == "a" else (e.b, e.b_kind)
    if kind != "node":
        return []
    mine = bool(e.trunk or e.fork)
    use = ctx.side_use.get((eid, side), []) + ctx.drawn_use.get((eid, side), [])
    return [o for n, _, o, line, trunk in use if n != e.n and not (mine and trunk and line == e.line)]


def _free_end(x: "_Edge") -> Tuple[str, str]:
    """(end, side): the end a one-sided hint leaves free and the side its one-bend shape
    (x.t.one) enters it through."""
    end = "b" if x.e.from_side else "a"
    return end, x.sides(x.t.one)[end == "b"]


def _note_drawn(ctx: _Ctx, x: "_Edge", r: "_Route") -> None:
    """Record where route r of edge x meets its end nodes on a side its chosen shape does
    not use (ctx.drawn_use): two edges that both fall back to, say, a VH out of one node's
    bottom must not leave from one port and share a stem — read as one line, the two flows
    join into one that forks (x-fork-b: tgw -> enib.1 and tgw -> seni.2, a straight line
    from VPC B's ENI to the Security VPC's through the TGW's port). A trunk follower's end
    on its lead's line is no port and is left out."""
    if x.t.shape == P or len(r.pts) < 2:
        return
    trunk = bool(x.e.trunk or x.e.fork)
    for end, g, side, off in _off_plan_ends(x, r.pts):
        ctx.drawn_use.setdefault((g.id, side), []).append((x.e.n, end, off, x.e.line, trunk))


def _off_plan_ends(x: "_Edge", pts: Sequence[Pt]):
    """The ends of polyline pts that meet a node of x on a side x's chosen shape does not
    use, as (end, node, side, port offset): a fallback's or a detour's ends (a trunk
    follower's end on its lead's line is no port and is left out)."""
    planned = x.sides(x.t.shape) if x.t.shape != P else (None, None)
    for k, (end, g, kind, p) in enumerate((("a", x.A, x.e.a_kind, pts[0]), ("b", x.B, x.e.b_kind, pts[-1]))):
        if kind != "node":
            continue
        b = g.box
        if b.x0 - 0.5 <= p[0] <= b.x1 + 0.5:
            side = "top" if p[1] < b.y0 else "bottom" if p[1] > b.y1 else None
        elif b.y0 - 0.5 <= p[1] <= b.y1 + 0.5:
            side = "left" if p[0] < b.x0 else "right"
        else:
            side = None
        if side is None or side == planned[k]:
            continue
        off = p[0] - g.cx if side in VERT else p[1] - g.cy
        if _len(p, _port(g, side, 0.0, off)) > 0.5:
            continue                    # not on the node's port line (a follower's junction)
        yield end, g, side, off


def _crowded(ctx: _Ctx, x: "_Edge", pts: Sequence[Pt]) -> List[str]:
    """An end of pts on a side other lines take (a fallback's, a detour's) less than
    PORT_PITCH from one of their ports: no room there for a port of its own (the fourth
    fallback onto a 48px side, 8px from the third's): parallel stems that close read as
    one, so the route counts as unclean and, drawn as the best left, is warned about."""
    out = []
    for end, g, side, off in _off_plan_ends(x, pts):
        near = [o for o in _side_taken(ctx, x, end, side) if abs(o - off) < K.PORT_PITCH - 0.5]
        if near:
            gap = min(abs(o - off) for o in near)
            out.append(f"no room for a port of its own on {g.id} {side} ({M.fmt_num(gap)}px from another line's)")
    return out


def _conflicts(x: "_Edge", pts: Sequence[Pt], drawn) -> int:
    """How many routes already drawn (drawn: [(data-flow, points, end ids)]) of other flows
    polyline pts would be misread against: a piece of each on one line, touching or with a
    gap up to the checker's widest limit, at it included (K.IN_LINE_CROSS_GAP: a line
    drawn later may cross the gap, and one just at the limit still reads nearly as one
    line; x-fork-b's tgw -> enib.1 out to the left, tgw -> seni.2 12px beside it out to
    the right, read as one straight line through the gap), unless both are instances
    of one `.*` spec line (check_layout's two_lines: they read as the one line they are);
    or, for a route sharing an end with it, a crossing (a fan out of one side whose lines
    swap over: read as a junction)."""
    flow, mine = _flow(x.e), {x.e.a, x.e.b}
    line = flow.split(".")[0]
    segs = [{"p": p, "q": q} for p, q in zip(pts, pts[1:])]
    n = 0
    for f, dpts, ends in drawn:
        if f == flow:
            continue
        other = [{"p": p, "q": q} for p, q in zip(dpts, dpts[1:])]
        hit = f.split(".")[0] != line and any(
            (d := CL.in_line_gap(s, o)) is not None and d <= K.IN_LINE_CROSS_GAP + K.IN_LINE_EPS
            for s in segs for o in other)
        if not hit and mine & set(ends):
            hit = _crossings([pts, dpts]) > 0
        n += hit
    return n


def _end_offs(ctx: _Ctx, x: "_Edge", end: str, side: str, ports: Dict[Tuple[int, str], float]) -> List[float]:
    """The port offsets x's `end` may take on `side` in a shape other than its chosen one,
    best first: the spec's from_offset / to_offset; on the chosen shape's side its assigned
    port; on a side other edges use, PORT_PITCH past their outermost port toward the other
    end, then PORT_PITCH past the innermost one on the far side (so an arrow into a node
    never lands on the port the next flow leaves from: alb → ec2.2's detour into EC2's
    right side beside ec2.2 ..> cw; and draw() can take the one whose leg crosses no line
    already drawn from there: x-fork-b's tgw -> enib.2 outside enib.1's turn); when
    neither end of the row of ports has room on the icon, a spot PORT_PITCH clear of every
    taken port (the center, or one pitch beside a taken one), else the spot on the side
    farthest from every taken port (the fourth fallback onto a 48px side, after 0 and ±12:
    the icon's end toward the other end, ±20, which draw() counts as no room: _crowded) —
    never a taken one while the side has another; else the center."""
    e = x.e
    fixed = e.from_offset if end == "a" else e.to_offset
    if fixed is not None:
        return [fixed]
    if x.t.shape != P and side == x.sides(x.t.shape)[0 if end == "a" else 1]:
        return [ports.get((e.n, end), 0.0)]
    others = _side_taken(ctx, x, end, side)
    if not others:
        return [0.0]
    g, other = (x.A, x.B) if end == "a" else (x.B, x.A)
    center, toward = (g.cy, other.cy) if side in HORIZ else (g.cx, other.cx)
    half = (g.box.y1 - g.box.y0 if side in HORIZ else g.box.x1 - g.box.x0) / 2 - K.END_GAP
    first = -1 if toward <= center else 1
    out = []
    for d in (first, -first):
        v = (min(others) - K.PORT_PITCH) if d < 0 else (max(others) + K.PORT_PITCH)
        if abs(v) <= half:
            out.append(v)
    if out:
        return out
    spots = [0.0] + [o + k * K.PORT_PITCH for o in others for k in (-1, 1)]
    free = [v for v in spots if abs(v) <= half and all(abs(v - o) >= K.PORT_PITCH - 0.5 for o in others)]
    if free:
        return [min(free, key=lambda v: (abs(v), -first * v))]
    if half < 0:
        return [0.0]                    # an icon too small for more than its center
    grid = sorted({k / 2 for k in range(-int(2 * half), int(2 * half) + 1)} | {-half, half})
    return [max(grid, key=lambda v: (min(abs(v - o) for o in others), -abs(v), first * v))]


def _end_off(ctx: _Ctx, x: "_Edge", end: str, side: str, ports: Dict[Tuple[int, str], float]) -> float:
    """The best of _end_offs."""
    return _end_offs(ctx, x, end, side, ports)[0]


def _detours(ctx: _Ctx, x: _Edge, ports: Optional[Dict[Tuple[int, str], float]] = None):
    """U-shaped candidates for a line whose straight path is blocked: out of the same side
    of both ends (top/top, bottom/bottom for a horizontal run; left/left, right/right for a
    vertical one) and round the obstacle 24 … 120 px beyond the ports. Each end takes its
    side's port (_end_off), not the center another line on that side may be using."""
    out = []
    A, B = x.A, x.B
    ports = ports or {}
    pairs = (("top", "top", VHV, 1), ("bottom", "bottom", VHV, 1), ("left", "left", HVH, 0), ("right", "right", HVH, 0))
    for sa, sb, shape, i in pairs:
        pa = x.port("a", sa, _end_off(ctx, x, "a", sa, ports))
        pb = x.port("b", sb, _end_off(ctx, x, "b", sb, ports))
        sgn = -1 if sa in ("top", "left") else 1
        edge = min(pa[i], pb[i]) if sgn < 0 else max(pa[i], pb[i])
        for k in range(3, 16):
            out.append(("U" + shape, pa, pb, edge + sgn * k * NUDGE))
    return out


def _u_taken(ctx: _Ctx, x: "_Edge", shape: str, pa: Pt, pb: Pt) -> bool:
    """Is this a detour (U) with an end on a side, other than its chosen shape's, that
    another edge's chosen shape uses?"""
    if not shape.startswith("U"):
        return False
    planned = x.sides(x.t.shape) if x.t.shape != P else (None, None)
    for k, (end, g, p) in enumerate((("a", x.A, pa), ("b", x.B, pb))):
        b = g.box
        side = ("left" if p[0] < b.x0 else "right" if p[0] > b.x1 else "top" if p[1] < b.y0 else "bottom")
        if side != planned[k] and _side_taken(ctx, x, end, side):
            return True
    return False


def _drawn(x: _Edge, shape: str, pa: Pt, pb: Pt, bend, lead: Optional[_Route]) -> Tuple[List[Pt], Tuple[int, int]]:
    """The polyline actually drawn: a trunk follower stops at (merge) / starts from (fork)
    the junction on the first instance's trunk."""
    full = _path(shape, pa, pb, bend)
    t = x.t
    if t.trunk is None:
        return _simplify(full), (0, 0)
    if t.trunk == "merge":
        if t.first == x.e.n:
            pts = _simplify(full)
            return pts, (len(pts) - 2, len(pts) - 1)
        return _simplify(full[:-1]), (0, 0)
    if t.first == x.e.n:
        return _simplify(full), (0, 1)
    return _simplify(full[1:]), (0, 0)


def _ends_on(r: "_Route", lead: "_Route", merge: bool) -> bool:
    """A trunk follower's drawn end (merge: its last point; fork: its first) lies on the
    lead's drawn line."""
    q = r.pts[-1] if merge else r.pts[0]
    for a, b in zip(lead.pts, lead.pts[1:]):
        if min(a[0], b[0]) - 0.5 <= q[0] <= max(a[0], b[0]) + 0.5 and \
                min(a[1], b[1]) - 0.5 <= q[1] <= max(a[1], b[1]) + 0.5:
            return True
    return False


def _run_apart(f: Sequence[Pt], g: Sequence[Pt]) -> Optional[Tuple[Pt, int]]:
    """Two polylines from one point: walk along both while they run together; (the point
    where they part, the index of f's segment it lies on). None when they part at once."""
    if _len(f[0], g[0]) > 0.5:
        return None
    p, i, j = f[0], 0, 0

    def way(q):
        return (round(math.copysign(1, q[0] - p[0])) if abs(q[0] - p[0]) > 0.25 else 0,
                round(math.copysign(1, q[1] - p[1])) if abs(q[1] - p[1]) > 0.25 else 0)

    while i + 1 < len(f) and j + 1 < len(g):
        if _len(p, f[i + 1]) <= 0.25:
            i += 1
            continue
        if _len(p, g[j + 1]) <= 0.25:
            j += 1
            continue
        if way(f[i + 1]) != way(g[j + 1]):
            break
        lf, lg = _len(p, f[i + 1]), _len(p, g[j + 1])
        if lf <= lg + 0.25:
            p, i = f[i + 1], i + 1
            if abs(lf - lg) <= 0.25:
                j += 1
        else:
            p, j = g[j + 1], j + 1
    return None if _len(p, f[0]) <= 0.25 else (p, i)


def _joined(full: Sequence[Pt], lead: Sequence[Pt], merge: bool) -> Optional[List[Pt]]:
    """A trunk follower's full path cut where it joins the lead's drawn line for good: a
    merge keeps its start up to the point from which the rest runs along the lead's end, a
    fork the rest from where its start parts from the lead's. None when they share no run
    (or the follower lies on the lead whole)."""
    f, g = (list(full)[::-1], list(lead)[::-1]) if merge else (list(full), list(lead))
    got = _run_apart(f, g)
    if got is None:
        return None
    p, i = got
    rest = _simplify([p] + f[i + 1:])
    if len(rest) < 2:
        return None
    return rest[::-1] if merge else rest


# =======================================================================================
# draw(): pieces, labels, badges

@dataclass
class _Piece:
    p: Pt
    q: Pt
    horiz: bool
    seg: int                 # index of its segment in the path
    depth: int               # containers around its middle
    out_cloud: bool
    strip: bool = False      # inside the AWS Cloud but in no group within it (global strip)

    @property
    def length(self) -> float:
        return _len(self.p, self.q)

    @property
    def mid(self) -> Pt:
        return ((self.p[0] + self.q[0]) / 2, (self.p[1] + self.q[1]) / 2)


def _pieces(ctx: _Ctx, pts: Sequence[Pt]) -> List[_Piece]:
    out = []
    rects = [g.rect for g in ctx.geom.groups.values()]
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        horiz = abs(p[1] - q[1]) < 0.5
        if horiz:
            y = p[1]
            cuts = [x for r in rects if r.y0 < y < r.y1 for x in (r.x0, r.x1)
                    if min(p[0], q[0]) < x < max(p[0], q[0])]
            ts = sorted({(c - p[0]) / (q[0] - p[0]) for c in cuts})
        else:
            x = p[0]
            cuts = [y for r in rects if r.x0 < x < r.x1 for y in (r.y0, r.y1)
                    if min(p[1], q[1]) < y < max(p[1], q[1])]
            ts = sorted({(c - p[1]) / (q[1] - p[1]) for c in cuts}) if q[1] != p[1] else []
        ts = [0.0] + ts + [1.0]
        for t0, t1 in zip(ts, ts[1:]):
            a = (p[0] + (q[0] - p[0]) * t0, p[1] + (q[1] - p[1]) * t0)
            b = (p[0] + (q[0] - p[0]) * t1, p[1] + (q[1] - p[1]) * t1)
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            depth = sum(1 for r in rects if r.x0 < mx < r.x1 and r.y0 < my < r.y1)
            inside = [r for r in rects if r.x0 < mx < r.x1 and r.y0 < my < r.y1]
            oc = ctx.cloud is not None and ctx.cloud not in inside
            strip = ctx.cloud is not None and bool(inside) and min(inside, key=lambda r: r.w * r.h) is ctx.cloud
            out.append(_Piece(a, b, horiz, i, depth, oc, strip))
    return out


def _piece_order(pieces: List[_Piece], vertical_first: bool = False) -> List[_Piece]:
    """Label / badge preference: the longest horizontal piece, then the longest vertical
    (vertical_first swaps the two). A line that crosses the AWS Cloud border puts its
    piece outside the Cloud before a piece in the Cloud's bare strip (Users → IGW: the
    label stays out of the strip that holds global services); a piece inside a Region
    still wins on length (tgw VPN attachment: badge 2 at 518, not on the 48 px outside)."""
    crosses = any(p.out_cloud for p in pieces) and not all(p.out_cloud for p in pieces)

    def key(p):
        return (0 if (p.horiz != vertical_first) else 1, 1 if (crosses and p.strip) else 0, -p.length)
    return sorted(pieces, key=key)


class _Placer:
    """Collision tests for labels and badges against everything already on the canvas."""

    def __init__(self, ctx: _Ctx, lines: List[Tuple[Pt, Pt]]):
        self.ctx = ctx
        self.lines = lines
        self.texts: List[Box] = list(ctx.texts)
        self.circles: List[Box] = []
        g = ctx.geom
        self.canvas = Box(0, 0, g.canvas_w, g.canvas_h) if g.canvas_w and g.canvas_h else None

    def _common(self, b: Box, icon_clear: float) -> bool:
        if self.canvas and not self.canvas.contains(b):
            return False
        near = b.expand(K.LABEL_CLEAR).t()
        if any(CL.seg_hits_box(p, q, near) for p, q in self.ctx.border_segs):
            return False
        bt = b.expand(K.LINE_CLEAR).t()       # check_layout LINE NEAR TEXT: a line skims its top or sides
        if any(CL.seg_hits_box(p, q, bt) for p, q in self.lines):
            return False
        if any(b.expand(icon_clear).overlaps(i) for i in self.ctx.node_icons):
            return False
        if any(b.expand(BADGE_CLEAR).overlaps(i) for i in self.ctx.badges + self.circles):
            return False
        return not any(b.expand(K.TEXT_GAP).overlaps(t) for t in self.texts)

    def text_ok(self, t: TextLine) -> bool:
        return self._common(t.box(), K.ICON_CLEAR)

    def badge_ok(self, cx: float, cy: float, n: int) -> bool:
        c = Box(cx - K.BADGE_R, cy - K.BADGE_R, cx + K.BADGE_R, cy + K.BADGE_R)
        if self.canvas and not self.canvas.contains(c):
            return False
        ct = c.t()
        if any(CL.seg_hits_box(p, q, ct) for p, q in self.lines + self.ctx.border_segs):
            return False
        ce = c.expand(BADGE_CLEAR)
        if any(ce.overlaps(i) for i in self.ctx.icons + self.circles):
            return False
        if any(ce.overlaps(t) for t in self.texts):
            return False
        digit = _digit(cx, cy, n).box()
        return self._common(digit, K.ICON_CLEAR) or False

    def take_text(self, b: Box):
        self.texts.append(b)

    def bg_ok(self, b: Box) -> bool:
        """A label's background on its line: like text_ok but lines may run under it."""
        if self.canvas and not self.canvas.contains(b):
            return False
        near = b.expand(K.LABEL_CLEAR).t()
        if any(CL.seg_hits_box(p, q, near) for p, q in self.ctx.border_segs):
            return False
        if any(b.expand(K.ICON_CLEAR).overlaps(i) for i in self.ctx.node_icons):
            return False
        if any(b.expand(BADGE_CLEAR).overlaps(i) for i in self.ctx.badges + self.circles):
            return False
        return not any(b.expand(K.TEXT_GAP).overlaps(t) for t in self.texts)

    def take_badge(self, cx, cy, n):
        self.circles.append(Box(cx - K.BADGE_R, cy - K.BADGE_R, cx + K.BADGE_R, cy + K.BADGE_R))
        self.texts.append(_digit(cx, cy, n).box())


def _digit(cx, cy, n) -> TextLine:
    st = K.TEXT_BADGE
    return TextLine(str(n), cx, cy + K.BADGE_TEXT_DY, st.size, st.fill, st.weight, "middle")


def _slide(length: float, half: float) -> List[float]:
    """Offsets along a piece: 0, ±8, ±16 … while the center stays within the piece."""
    out = [0.0]
    k = 1
    while k * NUDGE <= length / 2 and k < 40:
        out += [k * NUDGE, -k * NUDGE]
        k += 1
    return out


def _badge_spots(piece: _Piece):
    """Badge centers on a piece in order: along it, above (left) first, then the other side."""
    m = piece.mid
    if piece.horiz:
        lo, hi = sorted((piece.p[0], piece.q[0]))
        for side in (-1, 1):
            for o in _slide(piece.length, K.BADGE_R):
                x = m[0] + o
                if lo - 1e-6 <= x <= hi + 1e-6:
                    yield x, m[1] + side * K.BADGE_DY
    else:
        lo, hi = sorted((piece.p[1], piece.q[1]))
        for side in (-1, 1):
            for o in _slide(piece.length, K.BADGE_R):
                y = m[1] + o
                if lo - 1e-6 <= y <= hi + 1e-6:
                    yield m[0] + side * K.VBADGE_DX, y


BADGE_ROW_GAP = 4     # between the badges of one line (`step: [4, 7]`), along it


def _badge_row(piece: _Piece, cx: float, cy: float, n: int, clip: bool = True,
               first: bool = False) -> Optional[List[Pt]]:
    """The centers of n badges in a row along `piece`, the row centered on (cx, cy) (first:
    starting there), in reading order (left to right, top to bottom); None when the row
    runs past the piece (clip). One badge: the spot itself."""
    if n == 1:
        return [(cx, cy)]
    pitch = 2 * K.BADGE_R + BADGE_ROW_GAP
    offs = [k * pitch if first else (k - (n - 1) / 2) * pitch for k in range(n)]
    i = 0 if piece.horiz else 1
    lo, hi = sorted((piece.p[i], piece.q[i]))
    at = cx if piece.horiz else cy
    if clip and (at + offs[0] < lo - 1e-6 or at + offs[-1] > hi + 1e-6):
        return None
    return [(cx + o, cy) if piece.horiz else (cx, cy + o) for o in offs]


def _row_ok(pl: "_Placer", row: Optional[List[Pt]], nums: Sequence[int]) -> bool:
    """Every badge of the row is clear (of what is taken, not of each other: the row's
    own pitch keeps them apart)."""
    return row is not None and all(pl.badge_ok(cx, cy, n) for (cx, cy), n in zip(row, nums))


def _badge_pieces(ctx: _Ctx, x: _Edge, route: _Route, pieces: List[_Piece]) -> List[_Piece]:
    e = x.e
    order = _piece_order(pieces)
    horiz = [p for p in pieces if p.horiz]
    at = e.step_at if isinstance(e.step_at, str) else "mid"
    first: Optional[_Piece] = None
    if at == "start":
        first = (horiz or pieces)[0]
    elif at == "end":
        first = (horiz or pieces)[-1]
    elif at == "gap":
        cands = sorted(pieces, key=lambda p: (p.depth, 0 if p.horiz else 1, -p.length))
        first = cands[0] if cands else None
    elif at in ("stem", "branch"):
        s0, s1 = route.stem
        trunk = x.t.trunk
        if trunk is None:
            want = [p for p in pieces if p.seg == 0] if at == "stem" else [p for p in pieces if p.seg == len(route.pts) - 2]
        elif at == "stem":
            want = [p for p in pieces if s0 <= p.seg < s1] or [p for p in pieces if p.seg in (s0, s1)]
        else:
            want = [p for p in pieces if not (s0 <= p.seg < s1)]
        want = _piece_order(want)
        first = want[0] if want else None
    if first is not None:
        order = [first] + [p for p in order if p is not first]
    return order


COMBO_GAP = 6     # badge circle ↔ its label beside it, both above the line


def _badge_and_label(ctx: _Ctx, x: _Edge, route: _Route, pieces: List[_Piece], pl: _Placer):
    """A hop's badge and its label side by side above one horizontal piece (badge left,
    label right, the pair centered and slid along the piece), so the label stays above
    the line like every other connector label. Takes them in pl and returns
    ([badge centers], text lines, first spot?) or None when no spot is clear. A line with
    several badges (`step: [4, 7]`) takes them in a row left of the label."""
    e, m = x.e, ctx.m
    texts = [(s, st) for s, st in ((e.label, K.TEXT_PROTO), (e.verb, K.TEXT_VERB)) if s]
    if not texts:
        return None
    nums = e.step_nums
    w = max(TextLine(s, 0, 0, st.size, st.fill, st.weight, "middle").width() for s, st in texts)
    more = (len(nums) - 1) * (2 * K.BADGE_R + BADGE_ROW_GAP)       # 0 for one badge
    span = 2 * K.BADGE_R + COMBO_GAP + w + more
    order = [p for p in _badge_pieces(ctx, x, route, pieces) if p.horiz]
    for i, pc in enumerate(order):
        lo, hi = sorted((pc.p[0], pc.q[0]))
        for j, o in enumerate(_slide(pc.length, 0)):
            x0 = pc.mid[0] + o - span / 2
            cx, tx = x0 + K.BADGE_R, x0 + 2 * K.BADGE_R + COMBO_GAP + w / 2
            if more:
                tx += more
            if not (lo + K.BADGE_R - 1e-6 <= cx and tx <= hi + 1e-6):
                continue
            cy = pc.mid[1] - K.BADGE_DY
            tls = [TextLine(s, tx, pc.mid[1] - m.label_above - (len(texts) - 1 - k) * K.SUB_PITCH,
                            st.size, st.fill, st.weight, "middle") for k, (s, st) in enumerate(texts)]
            row = [(cx + k * (2 * K.BADGE_R + BADGE_ROW_GAP), cy) for k in range(len(nums))]
            if not _row_ok(pl, row, nums):
                continue
            for (bx, by), n in zip(row, nums):
                pl.take_badge(bx, by, n)
            if all(pl.text_ok(t) for t in tls) and not _overlap_each(tls):
                for t in tls:
                    pl.take_text(t.box())
                return row, tls, i == 0 and j == 0
            del pl.circles[-len(nums):]
            del pl.texts[-len(nums):]
    # no room for the pair: the label alone above a horizontal piece, the badge wherever
    # it fits (another piece, the other side)
    for i, pc in enumerate([p for p in _piece_order(pieces) if p.horiz]):
        lo, hi = sorted((pc.p[0], pc.q[0]))
        for o in _slide(pc.length, 0):
            tx = pc.mid[0] + o
            if not lo - 1e-6 <= tx <= hi + 1e-6:
                continue
            tls = [TextLine(s, tx, pc.mid[1] - m.label_above - (len(texts) - 1 - k) * K.SUB_PITCH,
                            st.size, st.fill, st.weight, "middle") for k, (s, st) in enumerate(texts)]
            if not all(pl.text_ok(t) for t in tls) or _overlap_each(tls):
                continue
            for t in tls:
                pl.take_text(t.box())
            for bp in _badge_pieces(ctx, x, route, pieces):
                for cx, cy in _badge_spots(bp):
                    row = _badge_row(bp, cx, cy, len(nums))
                    if _row_ok(pl, row, nums):
                        for (bx, by), n in zip(row, nums):
                            pl.take_badge(bx, by, n)
                        return row, tls, False
            del pl.texts[-len(tls):]
    return None


def _place(ctx: _Ctx, x: _Edge, route: _Route, pl: _Placer, draw_texts: bool
           ) -> Tuple[List[Element], List[str], bool]:
    """Badge then labels of one edge. Returns (elements, warnings, perfect): perfect when
    each went to its first spot (no nudge, no other side, no other piece)."""
    e = x.e
    perfect = True
    owner = M.edge_eid(e.n)
    els: List[Element] = []
    warns: List[str] = []
    pieces = _pieces(ctx, route.pts)
    badge_piece: Optional[_Piece] = None
    if e.step is not None:
        spot = None
        if isinstance(e.step_at, Place):
            try:
                spot = (M.eval_expr(e.step_at.x, ctx.geom), M.eval_expr(e.step_at.y, ctx.geom))
            except (KeyError, ValueError) as err:
                warns.append(f"{_where(e)}: step_at {err}")
        if spot is None and draw_texts and e.label_at in (None, "above"):
            combo = _badge_and_label(ctx, x, route, pieces, pl)
            if combo is not None:
                row, tls, first = combo
                for (cx, cy), n in zip(row, e.step_nums):
                    els += M.el_badge(cx, cy, n, z=K.Z_BADGE, owner=owner)
                for t in tls:
                    els.append(M.el_text(t, z=K.Z_EDGE_LABEL, owner=owner))
                return els, warns, perfect and first
        if spot is None:
            order = _badge_pieces(ctx, x, route, pieces)
            for i, pc in enumerate(order):
                for j, (cx, cy) in enumerate(_badge_spots(pc)):
                    if _row_ok(pl, _badge_row(pc, cx, cy, len(e.step_nums)), e.step_nums):
                        spot, badge_piece = (cx, cy), pc
                        perfect = perfect and i == 0 and j == 0
                        break
                if spot:
                    break
            if spot is None and order:
                pc = order[0]
                cx, cy = pc.mid if not pc.horiz else (pc.mid[0], pc.mid[1] - K.BADGE_DY)
                if not pc.horiz:
                    cx -= K.VBADGE_DX
                spot, badge_piece, perfect = (cx, cy), pc, False
                warns.append(f"{_where(e)}: no clear spot for badge {e.step}; placed at ({cx:g},{cy:g})")
                if e.step_more:
                    warns[-1] = (f"{_where(e)}: no piece of the line holds its {len(e.step_nums)} badges in a row "
                                 f"clear of everything; placed round ({cx:g},{cy:g}): widen the gap between the "
                                 f"line's ends (min_gap_before) or move the row (step_at)")
        if spot:
            nums = e.step_nums
            if badge_piece is not None:
                # a spot found (the row fits the piece and is clear), or none: the row centered
                # on the piece all the same, with the warning above
                row = _badge_row(badge_piece, spot[0], spot[1], len(nums), clip=False)
            elif len(nums) == 1 or not pieces:
                row = [spot]
            else:
                # a step_at point: the first badge there, the others along the piece nearest to it
                def away(pc: _Piece) -> float:      # from the point to the piece (axis-parallel)
                    (x0, x1), (y0, y1) = sorted((pc.p[0], pc.q[0])), sorted((pc.p[1], pc.q[1]))
                    return math.hypot(spot[0] - min(max(spot[0], x0), x1), spot[1] - min(max(spot[1], y0), y1))
                near = min(pieces, key=away)
                row = _badge_row(near, spot[0], spot[1], len(nums), clip=False, first=True)
                if not _row_ok(pl, row, nums):
                    warns.append(f"{_where(e)}: step_at puts badges {nums[0]}–{nums[-1]} in a row from "
                                 f"({spot[0]:g},{spot[1]:g}) along the line, where one is not clear of a line, "
                                 f"an icon, a text or the canvas edge; move the point")
            for (cx, cy), n in zip(row, e.step_nums):
                pl.take_badge(cx, cy, n)
                els += M.el_badge(cx, cy, n, z=K.Z_BADGE, owner=owner)
    if not draw_texts:
        return els, warns, perfect
    texts = [(s, st) for s, st in ((e.label, K.TEXT_PROTO), (e.verb, K.TEXT_VERB)) if s]
    if not texts:
        return els, warns, perfect
    if isinstance(e.label_at, Place):
        try:
            x0, y0 = M.eval_expr(e.label_at.x, ctx.geom), M.eval_expr(e.label_at.y, ctx.geom)
            for k, (s, st) in enumerate(texts):
                tl = TextLine(s, x0, y0 + k * K.SUB_PITCH, st.size, st.fill, st.weight, e.label_at.anchor)
                pl.take_text(tl.box())
                els.append(M.el_text(tl, z=K.Z_EDGE_LABEL, owner=owner))
            return els, warns, perfect
        except (KeyError, ValueError) as err:
            warns.append(f"{_where(e)}: label_at {err}")
    want = e.label_at if isinstance(e.label_at, str) else None
    order = _piece_order(pieces, vertical_first=want in ("left", "right"))
    if badge_piece is not None and want is None:
        # the badge's piece first: its label sits above the line beside the badge
        order = [p for p in order if p is badge_piece] + [p for p in order if p is not badge_piece] \
            if order and order[0] is badge_piece else order
    placed = None
    rule_side = want in (None, "above", "right")     # the preferred side (asked for or by default)
    for i, pc in enumerate(order):
        for j, tls in enumerate(_label_spots(ctx, pc, texts, want, pc is badge_piece, other=not rule_side)):
            if all(pl.text_ok(t) for t in tls) and not _overlap_each(tls):
                placed = tls
                perfect = perfect and i == 0 and j == 0
                break
        if placed:
            break
    if placed is None and rule_side and order:
        # second best: on the line itself, over a background rect, on top of everything
        on_line = _on_line(ctx, order, texts, route, pl)
        if on_line is not None:
            for t in on_line:
                b = t.box(conservative=True).expand(K.LABEL_BG_PAD)
                pl.take_text(b)
                els.append(M.el_rect(b, fill=K.LABEL_BG, z=K.Z_LABEL_TOP, owner=owner))
                els.append(M.el_text(t, z=K.Z_LABEL_TOP, owner=owner))
            warns.append(f"{_where(e)}: label {texts[0][0]!r} sits on its line over a background — no room "
                         f"above / right of it; widen that side (min_gap_before, pad, min_w) to lift it off")
            return els, warns, False
    if placed is None and rule_side:
        # last: the other side
        for pc in order:
            for tls in _label_spots(ctx, pc, texts, want, pc is badge_piece):
                if all(pl.text_ok(t) for t in tls) and not _overlap_each(tls):
                    placed = tls
                    break
            if placed:
                break
        perfect = False
    if placed is None and order:
        perfect = False
        placed = next(iter(_label_spots(ctx, order[0], texts, want, order[0] is badge_piece)), None)
        if placed:
            warns.append(f"{_where(e)}: no clear spot for label {texts[0][0]!r}")
    elif placed:
        side = _label_side(placed, pieces)
        rule = want or ("right" if side in ("left", "right") else "above")
        if side and side != rule:
            warns.append(f"{_where(e)}: label {texts[0][0]!r} went {side} of its line — no room {rule} of it "
                         f"(labels go above a horizontal line and right of a vertical one); widen that side "
                         f"(min_gap_before, pad, min_w)")
    for t in placed or []:
        pl.take_text(t.box())
        els.append(M.el_text(t, z=K.Z_EDGE_LABEL, owner=owner))
    return els, warns, perfect


def _on_line(ctx: _Ctx, order: List[_Piece], texts, route: _Route, pl: _Placer) -> Optional[List[TextLine]]:
    """Label lines centered on a piece of the route (crossing it), clear of icons, badges,
    labels and borders; first where no other connector runs under the background, then
    anywhere."""
    own = set()
    for p, q in zip(route.pts, route.pts[1:]):
        own.add((tuple(p), tuple(q)))
        own.add((tuple(q), tuple(p)))
    others = [(p, q) for p, q in pl.lines if (tuple(p), tuple(q)) not in own]
    n = len(texts)
    for strict in (True, False):
        for pc in order:
            lo, hi = sorted((pc.p[0], pc.q[0])) if pc.horiz else sorted((pc.p[1], pc.q[1]))
            for o in _slide(pc.length, 0):
                c = (pc.mid[0] if pc.horiz else pc.mid[1]) + o
                if not lo - 1e-6 <= c <= hi + 1e-6:
                    continue
                x, yc = (c, pc.mid[1]) if pc.horiz else (pc.mid[0], c)
                tls = [TextLine(s, x, yc + 3 + (k - (n - 1) / 2) * K.SUB_PITCH, st.size, st.fill, st.weight, "middle")
                       for k, (s, st) in enumerate(texts)]
                bgs = [t.box(conservative=True).expand(K.LABEL_BG_PAD) for t in tls]
                if _overlap_each(tls) or not all(pl.bg_ok(b) for b in bgs):
                    continue
                if strict and any(CL.seg_hits_box(p, q, b.t()) for p, q in others for b in bgs):
                    continue
                return tls
    return None


def _label_side(tls: List[TextLine], pieces: List[_Piece]) -> Optional[str]:
    """Which side of its piece a placed label went: above / below / left / right."""
    t = tls[0]
    if t.anchor in ("start", "end"):
        return "right" if t.anchor == "start" else "left"
    top, bottom = tls[0].box().y0, tls[-1].box().y1
    best = None
    for pc in pieces:
        lo, hi = sorted((pc.p[0], pc.q[0]))
        if pc.horiz and lo - 1e-6 <= t.x <= hi + 1e-6:
            y = pc.p[1]
            d, side = (y - bottom, "above") if bottom <= y + 1e-6 else (top - y, "below")
            if d >= -1e-6 and (best is None or d < best[0]):
                best = (d, side)
    return best[1] if best else None


def _overlap_each(tls: List[TextLine]) -> bool:
    bs = [t.box() for t in tls]
    return any(a.expand(K.TEXT_GAP).overlaps(b) for i, a in enumerate(bs) for b in bs[i + 1:])


def _label_spots(ctx: _Ctx, pc: _Piece, texts, want, has_badge: bool, other: bool = True):
    """Candidate label line sets on a piece: centered and slid 8 px at a time, the wanted
    side first, then the other side."""
    m = ctx.m
    mid = pc.mid
    if pc.horiz:
        sides = ["below", "above"] if want == "below" else ["above", "below"]
        if want in (None, "above") and not other:
            sides = ["above"]
        lo, hi = sorted((pc.p[0], pc.q[0]))
        for side in sides:
            for o in _slide(pc.length, 0):
                x = mid[0] + o
                if not lo - 1e-6 <= x <= hi + 1e-6:
                    continue
                out = []
                for k, (s, st) in enumerate(texts):
                    if side == "above":
                        y = mid[1] - m.label_above - (len(texts) - 1 - k) * K.SUB_PITCH
                    else:
                        y = mid[1] + m.label_below + k * K.SUB_PITCH
                    out.append(TextLine(s, x, y, st.size, st.fill, st.weight, "middle"))
                yield out
    else:
        sides = ["left", "right"] if want == "left" else ["right", "left"]
        if want in (None, "right") and not other:
            sides = ["right"]
        lo, hi = sorted((pc.p[1], pc.q[1]))
        n = len(texts)
        for side in sides:
            for o in _slide(pc.length, 0):
                yc = mid[1] + o
                if not lo - 1e-6 <= yc <= hi + 1e-6:
                    continue
                x = mid[0] - m.vlabel_dx if side == "left" else mid[0] + m.vlabel_dx
                anchor = "end" if side == "left" else "start"
                out = []
                for k, (s, st) in enumerate(texts):
                    y = yc + 4 + (k - (n - 1) / 2) * K.SUB_PITCH
                    out.append(TextLine(s, x, y, st.size, st.fill, st.weight, anchor))
                yield out


def _flow(e: Edge) -> str:
    """An edge connector's data-flow: its spec line for the instances of a `trunk: true` /
    `fork` line (one flow that forks or merges: they may share a stem), else line.k, one
    per instance (lines that are no trunk never share a run)."""
    return str(e.line) if e.trunk or e.fork else f"{e.line}.{e.k}"


def _where(e: Edge) -> str:
    return f"{e.src or f'edges[{e.line}]'} {e.a} {e.op} {e.b}"


# =======================================================================================
# draw(): ports and bend groups

def _assign_ports(ctx: _Ctx, xs: Dict[int, _Edge]) -> Dict[Tuple[int, str], float]:
    """Split several lines on one node side (DESIGN 4.5 ports), and those meeting one side
    of a group at one point (_group_ports)."""
    sides: Dict[Tuple[str, str], List[Tuple[float, int, str, bool, List[Tuple[int, str]]]]] = {}
    # the instances of one `trunk` line leaving one node side (a fork) or entering one (a
    # merge) share a port, whatever their shape: one stem that forks, not parallel lines
    # (serverless sfn → reserve.*: two VH out of one bottom port)
    ends: Dict[Tuple[int, str], set] = {}
    for x in xs.values():
        t, e = x.t, x.e
        if (e.trunk or e.fork) and t.shape != P:
            ends.setdefault((e.line, "a"), set()).add((e.a, e.a_kind, t.side_a))
            ends.setdefault((e.line, "b"), set()).add((e.b, e.b_kind, t.side_b))
    count: Dict[int, int] = {}
    for x in xs.values():
        if (x.e.trunk or x.e.fork) and x.t.shape != P:
            count[x.e.line] = count.get(x.e.line, 0) + 1
    first: Dict[Tuple[int, str], Tuple[int, str]] = {}
    for n, x in xs.items():
        t, e = x.t, x.e
        if t.shape == P:
            continue
        straight = x.aligned()
        for end, eid, kind, side, other in (("a", e.a, e.a_kind, t.side_a, x.B), ("b", e.b, e.b_kind, t.side_b, x.A)):
            if kind != "node" or side is None:
                continue
            if (end == "a" and e.from_offset is not None) or (end == "b" and e.to_offset is not None):
                continue
            shared = (t.trunk == "fork" and end == "a") or (t.trunk == "merge" and end == "b") or (
                (e.trunk or e.fork) and count.get(e.line, 0) > 1 and len(ends[(e.line, end)]) == 1)
            key = (eid, side)
            if shared:
                tk = (e.line, end)
                if tk in first:
                    for item in sides.get(key, []):
                        if item[4][0] == first[tk]:
                            item[4].append((n, end))
                    continue
                first[tk] = (n, end)
            coord = other.cy if side in HORIZ else other.cx
            sides.setdefault(key, []).append((coord, n, end, straight, [(n, end)]))
    out: Dict[Tuple[int, str], float] = {}
    for (eid, side), items in sides.items():
        if len(items) < 2:
            continue
        g = ctx.geom.nodes[eid]
        center = g.cy if side in HORIZ else g.cx
        items.sort(key=lambda it: (it[0], it[1]))
        offs: List[float] = []
        pair = {xs[it[1]].t.sym for it in items}
        if len(pair) == 1 and None not in pair and side in VERT:
            # rule 7's mirrored pair alone on the hub's side: each half's line that turns
            # first (its other end nearest the hub's row) takes the outermost port, so no
            # leg crosses another; the halves mirror ±PORT_TOPBOT, PORT_PITCH outward, and
            # the two inner ports stay 2 × PORT_TOPBOT apart (two legs turning on one row
            # 12px apart would read as one line through the gap)
            def dist(it):
                x = xs[it[1]]
                o = x.B if it[2] == "a" else x.A
                return (abs(o.cy - g.cy), it[1])
            res = {}
            for sgn, half in ((-1, [it for it in items if it[0] < center]), (1, [it for it in items if it[0] >= center])):
                half.sort(key=dist)
                for k, it in enumerate(half):
                    res[id(it)] = sgn * (K.PORT_TOPBOT + K.PORT_PITCH * (len(half) - 1 - k))
            for it in items:
                for key in it[4]:
                    out[key] = res[id(it)]
            continue
        if any(it[3] for it in items):
            below = [it for it in items if not it[3] and it[0] < center]
            above = [it for it in items if not it[3] and it[0] >= center]
            res = {}
            for k, it in enumerate(reversed(below)):
                res[id(it)] = -K.PORT_PITCH * (k + 1)
            for k, it in enumerate(above):
                res[id(it)] = K.PORT_PITCH * (k + 1)
            offs = [0.0 if it[3] else res[id(it)] for it in items]
        elif len(items) == 2:
            d = K.PORT_SIDE if side in HORIZ else K.PORT_TOPBOT
            offs = [-d, d]
        else:
            offs = [(i - (len(items) - 1) / 2) * K.PORT_PITCH for i in range(len(items))]
        for it, o in zip(items, offs):
            for key in it[4]:
                out[key] = o
    out.update(_group_ports(ctx, xs, ends, count, dict(out)))
    return out


def _group_ports(ctx: _Ctx, xs: Dict[int, _Edge], ends: Dict[Tuple[int, str], set],
                 count: Dict[int, int], node_ports: Dict[Tuple[int, str], float]) -> Dict[Tuple[int, str], float]:
    """Split the lines that meet one side of a group at one point (_port: the other end's
    coordinate where it faces the side, else the group's row / column center) as a node's
    side is split: two ±PORT_SIDE / ±PORT_TOPBOT apart, more PORT_PITCH apart, in the order
    of their other ends; a straight line facing the side keeps its spot. Two flows into one
    point would share its last run and one arrowhead (a -> vpc and b -> vpc from above and
    below, into the VPC's row center). Lines whose other ends tie (one row: a -> vpc and vpc -> s from
    above) go by how far out their other end lies: the nearer one comes toward the side it
    approaches from, outside the other's, whose last run then passes under its leg instead
    of across it (rr-port2 g1: A's run across S's leg 24px from the VPC border); and of
    every order of a side's lines (up to 6) the one whose estimated routes (_fan_paths)
    cross least wins, that order first on a tie. The instances of one trunk line share
    their point, and an end with from_offset / to_offset keeps it."""
    Item = Tuple[float, float, bool, List[Tuple[int, str]], float]
    sides: Dict[Tuple[str, str], List[Item]] = {}
    first: Dict[Tuple[int, str], List[Tuple[int, str]]] = {}
    for n, x in xs.items():
        t, e = x.t, x.e
        if t.shape == P:
            continue
        sa, sb = x.sides(t.shape)
        for end, eid, kind, side, g, other, fixed in (("a", e.a, e.a_kind, sa, x.A, x.B, e.from_offset),
                                                      ("b", e.b, e.b_kind, sb, x.B, x.A, e.to_offset)):
            if kind != "group" or side is None or fixed is not None:
                continue
            shared = (t.trunk == "fork" and end == "a") or (t.trunk == "merge" and end == "b") or (
                (e.trunk or e.fork) and count.get(e.line, 0) > 1 and len(ends[(e.line, end)]) == 1)
            if shared and (e.line, end) in first:
                first[(e.line, end)].append((n, end))
                continue
            toward = other.cy if side in HORIZ else other.cx
            p = x.port(end, side)
            coord = p[1] if side in HORIZ else p[0]
            facing = abs(coord - toward) < 0.5 and t.shape in (H, V)
            out_by = abs((other.cx - p[0]) if side in HORIZ else (other.cy - p[1]))
            members = [(n, end)]
            if shared:
                first[(e.line, end)] = members
            sides.setdefault((eid, side), []).append((coord, toward, facing, members, out_by))
    out: Dict[Tuple[int, str], float] = {}
    for (gid, side), items in sides.items():
        items.sort(key=lambda it: (it[0], it[1]))
        clusters: List[List[Item]] = []
        for it in items:
            if clusters and it[0] - clusters[-1][-1][0] < K.PORT_PITCH - 0.5:
                clusters[-1].append(it)
            else:
                clusters.append([it])
        for c in clusters:
            if len(c) < 2:
                continue
            # by the other end's coordinate; a tie: the nearer other end toward the side it
            # comes from (before the other from below, after it from above)
            c.sort(key=lambda it: (it[1], it[4] if it[1] < it[0] else -it[4] if it[1] > it[0] else 0.0))
            best, seen = None, set()
            for k, order in enumerate(itertools.permutations(c) if len(c) <= 6 else [tuple(c)]):
                want = _fan(order, side)
                spots = frozenset((id(it), v) for it, v in zip(order, want))
                if spots in seen:           # another order of lines on opposite sides of a straight one
                    continue
                seen.add(spots)
                key = (_crossings(_fan_paths(ctx, xs, order, want, node_ports, out)), k)
                if best is None or key < best[0]:
                    best = (key, order, want)
                if key[0] == 0:
                    break
            for it, v in zip(best[1], best[2]):
                for m in it[3]:
                    out[m] = v - it[0]
    return out


def _fan(order: Sequence[tuple], side: str) -> Tuple[float, ...]:
    """The points _group_ports gives a group side's lines (items of one cluster) in this
    order: a straight line keeps its spot and the rest fan out round it, PORT_PITCH apart,
    on the side their other end lies; else two ±PORT_SIDE / ±PORT_TOPBOT round the middle,
    more PORT_PITCH apart."""
    base = next((it[0] for it in order if it[2]), None)
    if base is not None:
        below = [it for it in order if not it[2] and it[1] < base]
        above = [it for it in order if not it[2] and it[1] >= base]
        want = {id(it): base for it in order if it[2]}
        for k, it in enumerate(reversed(below)):
            want[id(it)] = base - K.PORT_PITCH * (k + 1)
        for k, it in enumerate(above):
            want[id(it)] = base + K.PORT_PITCH * (k + 1)
        return tuple(want[id(it)] for it in order)
    mid = sum(it[0] for it in order) / len(order)
    if len(order) == 2:
        d = K.PORT_SIDE if side in HORIZ else K.PORT_TOPBOT
        return (mid - d, mid + d)
    return tuple(mid + (k - (len(order) - 1) / 2) * K.PORT_PITCH for k in range(len(order)))


def _fan_paths(ctx: _Ctx, xs: Dict[int, _Edge], order: Sequence[tuple], want: Sequence[float],
               node_ports: Dict[Tuple[int, str], float], group_ports: Dict[Tuple[int, str], float]) -> List[List[Pt]]:
    """The routes the lines of one group side's cluster would take with these points: the
    chosen shape at its first bend (_bends), each other end at its port (a trunk's shared
    point: its first instance)."""
    paths = []
    for it, v in zip(order, want):
        n, end = it[3][0]
        x = xs[n]
        e, shape = x.e, x.t.shape
        offs = {}
        for k, fixed in (("a", e.from_offset), ("b", e.to_offset)):
            offs[k] = fixed if fixed is not None else node_ports.get((n, k), group_ports.get((n, k), 0.0))
        offs[end] = v - it[0]
        pa, pb = x.ends(shape, offs["a"], offs["b"])
        bends = _bends(ctx, x, shape, pa, pb)
        if shape in (HVH, VHV) and not bends:
            continue
        paths.append(_simplify(_path(shape, pa, pb, bends[0] if bends else None)))
    return paths


def _crossings(paths: Sequence[Sequence[Pt]]) -> int:
    """How often the polylines cross one another (orthogonal pieces, strictly inside both)."""
    segs = [(k, p, q) for k, pts in enumerate(paths) for p, q in zip(pts, pts[1:])]
    n = 0
    for i, (k, p, q) in enumerate(segs):
        for l, u, w in segs[i + 1:]:
            if l == k:
                continue
            for (a, b), (c, d) in (((p, q), (u, w)), ((u, w), (p, q))):
                if abs(a[0] - b[0]) < 0.5 and abs(c[1] - d[1]) < 0.5:      # a vertical, c horizontal
                    if min(c[0], d[0]) + 0.5 < a[0] < max(c[0], d[0]) - 0.5 \
                            and min(a[1], b[1]) + 0.5 < c[1] < max(a[1], b[1]) - 0.5:
                        n += 1
    return n


def _lanes(todo: Sequence[_Edge], per, v0: float) -> Dict[int, Tuple[int, int]]:
    """Members of one bend group whose legs would run over each other at a shared bend
    (spans overlapping by more than K.ON_LINE_RUN; the instances of one `trunk` line merge
    on purpose): {edge n: (lane, lanes)}, lane 0 at the lowest bend coordinate. Lines whose
    spans don't overlap may share a lane; of the assignments tried (first fit in every
    order of a cluster up to 6 lines, both directions) the one with the fewest lanes, then
    the fewest crossings among the cluster's lines wins (plan: lane_counts)."""
    if not todo or todo[0].t.shape not in (HVH, VHV, H, V):
        return {}
    i = 0 if todo[0].t.shape in (HVH, H) else 1            # the bend's axis: x of a vertical leg
    ends = {x.e.n: per[x.e.n][0] for x in todo}
    span = {n: tuple(sorted((c[1][1 - i], c[2][1 - i]))) for n, c in ends.items()}
    by_n = {x.e.n: x for x in todo}

    def meet(a, b):
        ea, eb = by_n[a].e, by_n[b].e
        if ea.line == eb.line and _lane_free(ea):
            return False
        return min(span[a][1], span[b][1]) - max(span[a][0], span[b][0]) > K.ON_LINE_RUN

    out: Dict[int, Tuple[int, int]] = {}
    for c in _clusters([x.e.n for x in todo], meet):
        orders = itertools.permutations(c) if len(c) <= 6 else [tuple(sorted(c, key=lambda n: span[n]))]
        best = None
        for k, order in enumerate(orders):
            lane: Dict[int, int] = {}
            for n in order:
                used = {lane[o] for o in lane if meet(n, o)}
                lane[n] = next(j for j in range(len(c)) if j not in used)
            m = max(lane.values()) + 1
            for flip in (False, True):
                slot = {n: (m - 1 - j if flip else j) for n, j in lane.items()}
                paths = [_path(ends[n][0], ends[n][1], ends[n][2], v0 + slot[n] * LANE_PITCH) for n in c]
                key = (m, _crossings(paths), k, flip)
                if best is None or key < best[0]:
                    best = (key, slot)
            if best[0][1] == 0 and best[0][0] == _depth([span[n] for n in c]):
                break
        for n, j in best[1].items():
            out[n] = (j, best[0][0])
    return out


def _misread(pts: Sequence[Pt], other: Sequence[Pt], crossers: Sequence[dict]) -> bool:
    """Would two flows' polylines read as one line, as check_layout's LINE ON LINE has it:
    pieces running on top of each other for more than ON_LINE_RUN, or on one line with a gap
    under IN_LINE_GAP (under IN_LINE_CROSS_GAP when one of `crossers` crosses the gap)?"""
    segs = [{"p": p, "q": q} for p, q in zip(pts, pts[1:])]
    others = [{"p": p, "q": q} for p, q in zip(other, other[1:])]
    for a in segs:
        for b in others:
            if CL.collinear_run(a, b) > K.ON_LINE_RUN:
                return True
            d = CL.in_line_gap(a, b)
            if d is None or d < 0.5 or not CL.in_line_close(d, True):
                continue
            if CL.in_line_close(d) or CL.crosses_gap(a, b, crossers):
                return True
    return False


def _hub_pairs_back(ctx: _Ctx, xs: Dict[int, _Edge], ports: Dict[Tuple[int, str], float]) -> bool:
    """Rule 7's mirrored lines of one hub side (t.sym) that do not draw clean in their own
    shape at their assigned ports: a leg over an icon, text, header or border, a short
    arrow, or a piece another flow's fixed line (one of the pair, or any other line whose
    shape has no free bend: H / V, HV / VH, points) would be read as one with (_misread:
    a hinted VH sharing the pair's leg; two lines a side whose inner ports turn on one row
    12px apart). The whole pair goes back to the shapes rules 3-6 gave (t.plain), so one
    side never mirrors nothing. True when any went back: draw() assigns the ports again and
    checks the pairs left, until none goes back (a pair's new ports on a shared side can
    move another pair's line)."""
    fixed: Dict[int, List[Pt]] = {}
    for n, x in xs.items():
        t, e = x.t, x.e
        if t.shape == P:
            try:
                fixed[n] = _simplify([(M.eval_expr(a, ctx.geom), M.eval_expr(b, ctx.geom)) for a, b in e.points])
            except (KeyError, ValueError):
                pass
            continue
        if t.shape in (HV, VH) or x.aligned():
            oa = x.off_a if e.from_offset is not None else ports.get((n, "a"), 0.0)
            ob = x.off_b if e.to_offset is not None else ports.get((n, "b"), 0.0)
            pa, pb = x.ends(t.shape, oa, ob)
            fixed[n] = _simplify(_path(t.shape, pa, pb, None))
    crossers = [{"p": p, "q": q} for pts in fixed.values() for p, q in zip(pts, pts[1:])]
    bad = set()
    for n, x in xs.items():
        t = x.t
        if t.sym is None or t.sym in bad or n not in fixed:
            continue
        pts, line = fixed[n], _flow(x.e).split(".")[0]
        if _line_problems(ctx, pts, x.hs, x.he, True) or any(
                _misread(pts, other, crossers) for m, other in fixed.items()
                if m != n and _flow(xs[m].e).split(".")[0] != line):
            bad.add(t.sym)
    for x in xs.values():
        t = x.t
        if t.sym is not None and t.sym in bad:
            t.shape, t.note = t.plain
            t.sym = t.plain = None
            t.side_a, t.side_b = _sides(x.e, t.shape, t.dx, t.dy)
    return bool(bad)


def _bend_groups(xs: Dict[int, _Edge]) -> List[List[int]]:
    """Edges that should share a bend: one spec line, or one node side with one shape."""
    parent = {n: n for n in xs}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    keys: Dict[tuple, int] = {}
    for n, x in xs.items():
        t, e = x.t, x.e
        if not (t.shape in (HVH, VHV) or (t.shape in (H, V) and not x.aligned())) \
                or e.bend_x is not None or e.bend_y is not None:
            continue
        for key in (("line", e.line, t.shape, x.dx, x.dy),
                    ("end", e.a, t.side_a, t.shape), ("end", e.b, t.side_b, t.shape)):
            if key[0] == "end" and key[2] is None:
                continue
            if key in keys:
                parent[find(n)] = find(keys[key])
            else:
                keys[key] = n
    groups: Dict[int, List[int]] = {}
    for n in xs:
        groups.setdefault(find(n), []).append(n)
    return [sorted(g) for g in sorted(groups.values(), key=min)]


# =======================================================================================
# draw()

def draw(spec: Spec, geom: Geometry, skip: Optional[Dict[int, int]] = None,
         avoid_headers=None, alternatives=None, alternative_edges=None,
         stems=(), steps=()) -> Tuple[List[Element], List[str]]:
    skip = dict(skip or {})
    ctx = _Ctx(spec, geom)
    ctx.avoid_headers = set(avoid_headers or ())
    ctx.steps = frozenset(steps)
    topo = _topology(spec)
    warns: List[str] = []
    xs: Dict[int, _Edge] = {}
    for e in spec.edges:
        try:
            xs[e.n] = _Edge(ctx, e, topo[e.n])
        except KeyError as err:
            warns.append(f"{_where(e)}: endpoint {err} not in the geometry; edge skipped")
    ctx.stem_span = _stem_spans(xs, stems)
    for e in spec.edges:
        if e.fork and e.n in xs:
            warns.append(f"{_where(e)}: fork: {e.fork} is phase 2; drawn as a trunk fork")
            break
    for e in spec.edges:
        if topo[e.n].trunk_why and e.n in xs:
            warns.append(f"{_where(e)}: trunk: true not drawn, each instance keeps its own line — "
                         f"{topo[e.n].trunk_why}")
    ports = _assign_ports(ctx, xs)
    for _ in range(len(xs) + 1):            # each pass takes at least one pair back
        if not _hub_pairs_back(ctx, xs, ports):
            break
        ports = _assign_ports(ctx, xs)
    ctx.side_use = _side_use(xs, ports)
    routes: Dict[int, _Route] = {}
    done_lines: List[Tuple[Pt, Pt]] = []
    drawn: List[Tuple[str, List[Pt], Tuple[str, str]]] = []     # (data-flow, points, end ids)

    def commit(x: _Edge, r: _Route) -> None:
        routes[x.e.n] = r
        done_lines.extend(zip(r.pts, r.pts[1:]))
        drawn.append((_flow(x.e), r.pts, (x.e.a, x.e.b)))
        _note_drawn(ctx, x, r)

    def build(x: _Edge, cand) -> _Route:
        shape, pa, pb, bend = cand
        pts, stem = _drawn(x, shape, pa, pb, bend, None)
        hs, he = x.hs and len(pts) >= 2, x.he and len(pts) >= 2
        probs = _line_problems(ctx, pts, hs, he, x.e.n in ctx.avoid_headers) \
            + (_crowded(ctx, x, pts) if shape != x.t.shape else [])
        r = _Route(x.e.n, shape, pts, hs, he, probs, stem, bend)
        if r.probs:
            r.quality = 3
        elif x.e.step is None and not (x.e.label or x.e.verb):
            r.quality = 0
        else:
            pl = _Placer(ctx, done_lines + list(zip(pts, pts[1:])))
            _, w, perfect = _place(ctx, x, r, pl, x.t.trunk is None or x.t.first == x.e.n)
            r.quality = 2 if w else 0 if perfect else 1
        return r

    def points_route(x: _Edge) -> _Route:
        try:
            pts = [(M.eval_expr(a, geom), M.eval_expr(b, geom)) for a, b in x.e.points]
        except (KeyError, ValueError) as err:
            warns.append(f"{_where(x.e)}: points {err}")
            pts = list(x.ends(H, 0, 0))
        pts = _simplify(pts)
        return _Route(x.e.n, P, pts, x.hs, x.he,
                      _line_problems(ctx, pts, x.hs, x.he, x.e.n in ctx.avoid_headers))

    def ranked_routes(x: _Edge):
        t = x.t
        # a clean line in the chosen shape beats any other shape (that would change the
        # gutters plan() reserved); a detour into (or out of) a side other lines use comes
        # after every other clean shape, then a detour and a shape misread against a line
        # already drawn (on one line with it, or crossing a line out of the same node:
        # _conflicts) after the rest — the two last resorts in candidate order, so that a
        # misread VH (which check_layout reports, and the feedback re-solves) still comes
        # before a detour, fewer misreadings first; within a shape, the better label /
        # badge spot wins
        def last(r: _Route) -> int:
            if r.shape == t.shape:
                return 0
            return r.shape.startswith("U") + _conflicts(x, r.pts, drawn)
        # a trunk onto (out of) one group: a detour leaves the trunk for lines of their own,
        # so it ranks with the unclean candidates, after its own shape (whose gap layout.py's
        # feedback widens when that line is unclean)
        def dirty(r: _Route) -> bool:
            return r.quality == 3 or (t.pin is not None and r.shape.startswith("U"))
        ranked = [((dirty(r), r.shape != t.shape, _u_taken(ctx, x, c[0], c[1], c[2]), last(r), r.quality), i, r)
                  for i, (c, r) in enumerate((c, build(x, c)) for c in _candidates(ctx, x, ports))]
        ranked.sort(key=lambda it: (it[0], it[1]))
        clean = [r for q, _, r in ranked if not q[0]]
        if (alternatives is not None and (alternative_edges is None or x.e.n in alternative_edges)
                and skippable(x.e) and not (t.trunk and t.first != x.e.n)):
            moves = tuple(RoutingAlternative(i, r.shape, tuple(r.pts))
                          for i, r in enumerate(clean) if i > skip.get(x.e.n, 0))
            if moves:
                alternatives[x.e.n] = moves
        return ranked, clean

    def individual(x: _Edge, k: int = 0) -> _Route:
        t = x.t
        lead = routes.get(t.first) if t.trunk and t.first != x.e.n else None
        if lead is not None and lead.shape == t.shape:      # a trunk follower takes the lead's bend
            pa, pb = x.ends(t.shape, ports.get((x.e.n, "a"), 0.0), ports.get((x.e.n, "b"), 0.0))
            return build(x, (t.shape, pa, pb, lead.bend))
        if lead is not None and lead.shape in STEPS and x.e.n in ctx.steps:
            # a step-around lead: the follower runs its own lane into the lead's leg
            seen, joins = set(), []
            for c in _steps(ctx, x, ports):
                if c[0] != lead.shape:
                    continue
                cand = (c[0], c[1], c[2], (c[3][0], lead.bend[1]))
                if cand not in seen:
                    seen.add(cand)
                    r = build(x, cand)
                    if r.quality < 3:
                        joins.append(r)
            if joins:
                return min(joins, key=lambda r: r.quality)
        ranked, clean = ranked_routes(x)
        if not ranked:
            pa, pb = x.ends(H, 0, 0)
            return _Route(x.e.n, H, [pa, pb], x.hs, x.he, ["no candidate"])
        stepped = [r for r in clean if r.shape in STEPS] if x.e.n in ctx.steps else []
        if stepped:         # selection asked for the step-around shape: its best clean one
            return stepped[0]
        return clean[min(k, len(clean) - 1)] if clean else ranked[0][2]

    def rejoin(x: _Edge, lead: _Route) -> _Route:
        """x (a trunk follower) re-drawn against its lead's drawn line: the best candidate
        that joins it, else the best whole line with x's own arrowheads."""
        merge = x.t.trunk == "merge"
        joins, whole = [], []
        for k, (shape, pa, pb, bend) in enumerate(_candidates(ctx, x, ports)):
            full = _simplify(_path(shape, pa, pb, bend))
            pts = _joined(full, lead.pts, merge)
            if pts is not None:
                joins.append(rate(x, _Route(x.e.n, shape, pts, x.hs and len(pts) >= 2, x.he and len(pts) >= 2,
                                            _line_problems(ctx, pts, x.hs, x.he, x.e.n in ctx.avoid_headers),
                                            (0, 0), bend), k))
            hs, he = x.e.head_start, x.e.head_end
            whole.append(rate(x, _Route(x.e.n, shape, full, hs, he,
                                       _line_problems(ctx, full, hs, he, x.e.n in ctx.avoid_headers), (0, 0), bend),
                              k))
        joins.sort(key=lambda it: it[:2])
        whole.sort(key=lambda it: it[:2])
        if joins and joins[0][0] < 3:
            joins[0][2].joined = True
            return joins[0][2]
        if whole:
            return whole[0][2]
        pa, pb = x.ends(H, 0, 0)
        return _Route(x.e.n, H, [pa, pb], x.e.head_start, x.e.head_end, ["no candidate"])

    def rate(x: _Edge, r: _Route, k: int):
        """(quality, candidate index, route) as build() rates a route."""
        if r.probs:
            r.quality = 3
        elif x.e.step is None and not (x.e.label or x.e.verb):
            r.quality = 0
        else:
            pl = _Placer(ctx, done_lines + list(zip(r.pts, r.pts[1:])))
            _, w, perfect = _place(ctx, x, r, pl, False)
            r.quality = 2 if w else 0 if perfect else 1
        return (r.quality, k, r)

    def shared(todo: List[_Edge]) -> Optional[Dict[int, _Route]]:
        """One bend for every member: the best value by the worst member's quality. Members
        whose legs would run over each other there (_lanes) get a lane each, LANE_PITCH
        apart round that value; only when no such set is clean do they share it."""
        per = {x.e.n: [c for c in _candidates(ctx, x, ports) if c[0] == x.t.shape] for x in todo}
        values: List[float] = []
        for x in todo:
            for c in per[x.e.n]:
                if c[3] is not None and all(abs(c[3] - v) > 0.25 for v in values):
                    values.append(c[3])
        if any(not per[x.e.n] for x in todo):
            return None
        slots = _lanes(todo, per, values[0]) if values else {}
        best, best_q = None, 3
        offsets = [{}]
        if slots:
            offsets = [{n: (k - anchor(m)) * LANE_PITCH for n, (k, m) in slots.items()}
                       for anchor in (lambda m: (m - 1) / 2, lambda m: 0, lambda m: m - 1)] + [{}]
        for offs in offsets:
            for v in values:
                rs = {}
                for x in todo:
                    c = per[x.e.n][0]
                    rs[x.e.n] = build(x, (c[0], c[1], c[2], v + offs.get(x.e.n, 0.0)))
                q = max(r.quality for r in rs.values())
                if q < best_q:
                    best, best_q = rs, q
                    if q == 0:
                        break
            if best is not None:
                break
        return best

    for group in _bend_groups(xs):
        members = [xs[n] for n in group]
        todo = [x for x in members if x.e.n not in skip and x.t.shape != P]
        if len(todo) >= 2:
            chosen = shared(todo)
            for n, r in (chosen or {}).items():
                if (alternatives is not None and (alternative_edges is None or n in alternative_edges)
                        and skippable(xs[n].e)):
                    ranked_routes(xs[n])
                commit(xs[n], r)
        for x in members:
            if x.e.n in routes:
                continue
            commit(x, points_route(x) if x.t.shape == P else individual(x, skip.get(x.e.n, 0)))
    def refused(x: _Edge, r: _Route) -> str:
        """Why the spec's own shape (`shape`, or the one from_side / to_side imply) was not
        drawn, and the change that would let it."""
        e, want = x.e, x.t.shape
        asked = f"shape: {want}" if e.shape else f"from_side / to_side → {want}"
        leg = "bend_x" if want in (HVH, H) else "bend_y" if want in (VHV, V) else None
        hint = getattr(e, leg) if leg else None
        hint = hint if isinstance(hint, M.Expr) else None
        cands = [c for c in _candidates(ctx, x, ports) if c[0] == want]
        mine = [build(x, c) for c in cands]
        side = x.sides(want)[0] if _same_side(want, *x.sides(want), x.t.dy if want == HVH else x.t.dx) else None
        box = (_nonshared(ctx.spec, e)[2] or [None])[0]
        if not mine and side:
            why = f"no room {side} of both ends {f'inside {box}' if box else 'on the canvas'} for its out-and-back leg"
        elif not mine:
            why = f"no {want} fits between the two ends (no free stretch for its bend)"
        else:
            probs = list(dict.fromkeys(mine[0].probs))[:3]
            why = "; ".join(_name_prob(ctx, p) for p in probs) or "a cleaner candidate won"
            if hint is not None:
                why = f"{leg} {_expr_text(hint)} = {M.fmt_num(mine[0].bend)}: {why}"
        near, clean = "", []
        if side:
            # an out-and-back: its leg needs room on that side, not a gap between the ends
            room = f"give {box} pad_{side}" if box else f"move the ends off the canvas {side} edge"
            fix = (f"{room} (room {side} of both ends for the leg"
                   f"{' and its label' if e.label or e.verb else ''}), or drop {leg} / shape")
        elif hint is not None and mine and (near := bend_try(x, want, mine[0].bend)):
            fix = f"{near} (or drop {leg}: the router finds that bend)"
        elif hint is not None:
            x2 = _Edge(ctx, replace(e, **{leg: None}), x.t)
            clean = [c for c in _candidates(ctx, x2, ports) if c[0] == want and c[3] is not None
                     and not build(x2, c).probs]
            fix = (f"{leg}: {M.fmt_num(clean[0][3])} (or drop {leg}: the router finds that bend)" if clean else
                   f"no {leg} draws a clean {want} here: widen the gap between the ends (min_gap_before / pad), "
                   f"or drop shape / {leg}")
        else:
            fix = (f"widen the gap between the ends (min_gap_before / pad) so a {want} has a clean bend, "
                   f"or drop the hint and let the rule pick")
        base = f"{_where(e)}: drew {r.shape} instead of {want}, refusing the requested {asked} — {why}"
        hits, tries, none = (), (), ""
        if mine:
            hits = _text_hits(ctx, mine[0].pts)
            if side:
                none = (f"a same-side out-and-back: no field of the line takes it off the text, its leg "
                        f"needs room {side} of both ends")
            elif hits and not near and not clean:
                tries, none = _piece_tries(ctx, x, want, mine[0].pts, cands[0][3], others_of(x), hits)
        return RouteWarning(f"{base}; try {fix}", edge=e.n, line=e.line, refused=True, shape=want,
                            hits=hits, tries=tries, why_none=none, base=base, fix=fix,
                            searchable=bool(hits) and not side and not near and not clean)

    def others_of(x: _Edge) -> List[Tuple[Pt, Pt]]:
        return [seg for n, r in routes.items() if n != x.e.n and _flow(xs[n].e) != _flow(x.e)
                for seg in zip(r.pts, r.pts[1:])]

    def bend_try(x: _Edge, shape: str, at: Optional[float]) -> str:
        """`<leg>: <value>` nearest the author's own bend (expression) at which the line in
        `shape` is clean, or ""."""
        e = x.e
        leg = "bend_x" if shape in (HVH, H) else "bend_y" if shape in (VHV, V) else None
        hint = getattr(e, leg) if leg else None
        if not isinstance(hint, M.Expr) or at is None or x.t.trunk:
            return ""
        cand = next((c for c in _candidates(ctx, x, ports) if c[0] == shape and c[3] is not None
                     and abs(c[3] - at) < 0.25), None)
        if cand is None:
            return ""
        _, pa, pb, _ = cand
        v = _nearest_clear(ctx, x, at, lambda v: _drawn(x, shape, pa, pb, v, None)[0], others_of(x))
        if v is None:
            return ""
        if hint.kind == "num":
            return f"{leg}: {M.fmt_num(v)} ({M.fmt_num(at)} now), the nearest clear value"
        return (f"{leg}: {_with_offset(hint, v - at)} (= {M.fmt_num(v)}; {_expr_text(hint)} = {M.fmt_num(at)} "
                f"now), the nearest clear value")

    # a trunk follower drawn only up to its junction must end on the lead's drawn line: when
    # the lead took another shape (or bend) than the one the follower stopped short for, the
    # follower is drawn again to join the lead where their lines meet and then run together
    # (an HV lead: up its vertical), or, when no candidate joins it, whole with its own
    # arrowhead — never a stem left hanging beside the lead
    for n in sorted(routes):
        x, r = xs[n], routes[n]
        t = x.t
        lead = routes.get(t.first) if t.trunk and t.first != n else None
        if lead is None or t.shape == P or _ends_on(r, lead, t.trunk == "merge"):
            continue
        routes[n] = rejoin(x, lead)
        for key in ctx.drawn_use:           # the route it replaces leaves its ports free
            ctx.drawn_use[key] = [u for u in ctx.drawn_use[key] if u[0] != n]
        _note_drawn(ctx, x, routes[n])
    # rule 0: a line with one side given that Spec.one_bend names, drawn as the rules above
    # draw it, takes its one-bend shape (t.one) instead when that line passes the router's
    # own tests: no other line on the free end's side, none it runs along, is misread
    # against or crosses more often than the line it replaces, and a label / badge spot
    # no worse. Lines that share a bend (_bend_groups: one spec line, or one node side)
    # change together or not at all, so a pair out of one side keeps reading as a pair.
    # These tests see this line only: what the swap does to the rest of the drawing (a
    # `points` branch that ended on the old line, another line's label, a crossing that
    # now reads as a junction, a header band) is for layout.fewer_bends, which draws the
    # spec with and without Spec.one_bend and keeps the one that is no worse as a whole
    # (and names no line when the spec places anything by coordinates: what was placed
    # against the old line stays where it is, and no check relates the two).
    def one_bend(x: _Edge) -> bool:
        n, old = x.e.n, routes[x.e.n]
        if old.joined:
            return False
        rest = [(_flow(xs[m].e), o.pts, (xs[m].e.a, xs[m].e.b)) for m, o in sorted(routes.items()) if m != n]
        others = others_of(x)
        cross = lambda pts: sum(_crossings([pts, o.pts]) for m, o in routes.items() if m != n)
        for key in ctx.drawn_use:
            ctx.drawn_use[key] = [u for u in ctx.drawn_use[key] if u[0] != n]
        done_lines[:] = [seg for m, o in sorted(routes.items()) if m != n for seg in zip(o.pts, o.pts[1:])]
        if _side_taken(ctx, x, *_free_end(x)):
            return False
        # (a fallback that already drew this shape is judged the same way: it is the
        # one-bend line, with no warning, only when it holds against every line drawn)
        for r in ([old] if old.shape == x.t.one else
                  (build(x, c) for c in _candidates(ctx, x, ports) if c[0] == x.t.one)):
            if (r.quality < 3 and r.quality <= old.quality and not _beside_lines(r.pts, others)
                    and not _conflicts(x, r.pts, rest) and cross(r.pts) <= cross(old.pts)):
                r.one = True
                routes[n] = r
                done_lines.extend(zip(r.pts, r.pts[1:]))
                _note_drawn(ctx, x, r)
                return True
        return False

    for group in _bend_groups(xs):
        members = [xs[n] for n in group]
        if not all(x.t.one and x.e.n in routes and x.e.n in spec.one_bend for x in members):
            continue
        kept = (dict(routes), {key: list(use) for key, use in ctx.drawn_use.items()}, list(done_lines))
        if not all(one_bend(x) for x in members):
            routes.clear()
            routes.update(kept[0])
            ctx.drawn_use.clear()
            ctx.drawn_use.update(kept[1])
            done_lines[:] = kept[2]
            for x in members:
                routes[x.e.n].one = False
    # trunks whose followers could not share the first instance's bend: report
    for n, r in sorted(routes.items()):
        x = xs[n]
        if r.probs and x.t.shape != P:      # `points` is the spec's own route: check_layout judges it
            tip = bend_try(x, r.shape, r.bend) if r.shape == x.t.shape else ""
            base = (f"{_where(x.e)}: {', '.join(sorted(set(_name_prob(ctx, p) for p in r.probs)))} "
                    "(best of the candidates)")
            hits = _text_hits(ctx, r.pts)
            tries, none = _piece_tries(ctx, x, r.shape, r.pts, r.bend, others_of(x), hits) \
                if hits and not tip else ((), "")
            warns.append(RouteWarning(base + (f"; try {tip}" if tip else ""), edge=x.e.n, line=x.e.line,
                                      shape=r.shape, hits=hits, tries=tries, why_none=none, base=base,
                                      fix=tip, searchable=bool(hits) and not tip))
        elif r.probs and x.e.points:
            # the author's own polyline: name what it hits and the nearest clear piece value
            tip = _points_try(ctx, x, r.pts, others_of(x))
            if tip:
                segs = list(zip(r.pts, r.pts[1:]))
                hit = [pr for k, (p, q) in enumerate(segs)
                       for pr in _segment_problems(ctx, p, q, x.e.n in ctx.avoid_headers)
                       if not _own_end_touch(ctx, x, k, len(segs), pr)]
                named = "; ".join(dict.fromkeys(_name_prob(ctx, p) for p in hit))
                warns.append(f"{_where(x.e)}: points: {named}; try {tip}")
        if r.shape != x.t.shape and x.t.shape != P and not r.joined and r.shape not in STEPS \
                and not r.one:
            if x.t.note == "override":
                warns.append(refused(x, r))
            else:
                warns.append(f"{_where(x.e)}: drew {r.shape} instead of {x.t.shape} (re-solve may be needed)")
        elif (r.shape == x.t.shape in (HVH, VHV) and x.e.shape == r.shape and len(r.pts) == 2
              and not (x.t.trunk and x.t.first != n)):
            # the requested bent shape between two level ends collapses to a straight line
            flat = H if abs(r.pts[0][1] - r.pts[1][1]) < 0.5 else V
            axis = "y" if flat == H else "x"
            # (worded without "drew X instead of": layout.py's feedback widens gaps for those,
            # and no gap gives level ends a leg)
            warns.append(f"{_where(x.e)}: refusing the requested shape: {r.shape}, drawn {flat} — its ends are "
                         f"level ({axis} = {M.fmt_num(r.pts[0][1 if flat == H else 0])}), so the bend has no leg; "
                         f"try from_offset / to_offset on one end, or drop shape")
    # elements: lines (Edge.n order), then labels, then badges
    els: List[Element] = []
    all_lines = [s for r in routes.values() for s in zip(r.pts, r.pts[1:])]
    for n in sorted(routes):
        r, x = routes[n], xs[n]
        els.append(M.el_path(r.pts, dash=K.DASH_DASHED if x.e.dashed else None, start=r.hs, end=r.he,
                             z=K.Z_EDGE, owner=M.edge_eid(n), flow=_flow(x.e)))
    pl = _Placer(ctx, all_lines)
    labels: List[Element] = []
    badges: List[Element] = []
    on_line: List[Element] = []
    for n in sorted(routes):
        r, x = routes[n], xs[n]
        texts_here = x.t.trunk is None or x.t.first == n
        e_els, w, _ = _place(ctx, x, r, pl, texts_here)
        warns += w
        labels += [el for el in e_els if el.z == K.Z_EDGE_LABEL]
        badges += [el for el in e_els if el.z == K.Z_BADGE]
        on_line += [el for el in e_els if el.z == K.Z_LABEL_TOP]
    if alternatives is not None:
        def coordinates(points):
            return tuple((M.fmt_num(x), M.fmt_num(y)) for x, y in points)
        for n, moves in list(alternatives.items()):
            seen = {coordinates(routes[n].pts)}
            unique = []
            for move in moves:
                points = coordinates(move.points)
                if points not in seen:
                    seen.add(points)
                    unique.append(move)
            if unique:
                alternatives[n] = tuple(unique)
            else:
                del alternatives[n]
    return els + labels + badges + on_line, warns
