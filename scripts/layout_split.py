"""Column splitting: the nodes of one column that need not line up get columns of their own.

    column_classes(spec) -> {col id: [[node id, …], …]}     the columns that split, and how
    split_tracks(spec)   -> (spec', {alias id: col id})      the spec drawn with them split

A column is one x for the whole drawing. Two boxes in different rows that both use columns
`a` and `b` therefore get the same a → b gap: the larger of what each needs, and the one
that needs less is drawn wider than its content (layout_solve.imposed_widths measures it).
Nothing in the picture asks for that when the two boxes' nodes have no reason to line up.

column_classes groups the nodes of each column into classes that do have a reason, and
split_tracks gives every class after the first an *alias* column: `<col>~1`, `<col>~2`, ….
An alias stands at its column's place in every decision taken by column order (which box
is left of which, which way a line runs, what is diagonal to what): Track.alias_of names
the column and Track.index is the column's. Only its x is its own. The spec's own columns
keep their places in `cols`; aliases follow them, so `cols[i]` is still column i.

Nodes of one column stay in one class when
  1. they are in the same box (or both in none), or on the border of the same box;
  2. a line joins them, or joins the boxes (overlays) they are in, each end having a node on
     the column (it runs straight down the column);
  3. their boxes are drawn alike: twins, or instances of one template (and the instances
     of one template node);
  4. their boxes sit in parallel: below the box that holds both, the two chains of boxes
     have the same length and, level by level, the same type and the same columns (the
     same place in two Regions).
A column does not split when a colspan node starts or ends on it, a box's `span` names it,
an `xy`, a raw fragment or a line's own geometry (`bend_x`, `points`, `label_at`,
`step_at`) names it, a route table (`for:`) sits on it, it is a flow column, a line enters
a box over it (_entered: every column of that box and of the line's other end), or the
spec says `shared: true` on it.

Splitting only relaxes the x solve: every constraint of the split model is one of the
unsplit model's, so on the same requirements no coordinate grows. Routes and feedback then
run on other gaps, so layout.py draws the split spec as a candidate and keeps it only when
it is no worse (layout.compact_tracks). Standard library only.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout_solve  # noqa: E402
from layout_model import Expr, Place, Spec  # noqa: E402

ALIAS_SEP = "~"       # not in a spec id ([A-Za-z0-9_-]), so an alias id never meets one


def base(spec: Spec, tid: str) -> str:
    """The spec column a column id stands for (itself unless it is an alias)."""
    for t in spec.cols:
        if t.id == tid:
            return t.alias_of or tid
    return tid


def _named_cols(spec: Spec) -> set:
    """The columns an expression names: `xy`, raw fragments, a line's own geometry."""
    exprs: List[object] = []
    for n in spec.nodes.values():
        exprs += list(n.xy or ())
    for r in spec.raw:
        exprs += list(r.exprs.values())
    for e in spec.edges:
        exprs += [e.bend_x, e.bend_y]
        for p in e.points or ():
            exprs += list(p)
        for at in (e.step_at, e.label_at):
            if isinstance(at, Place):
                exprs += [at.x, at.y]
    out = set()
    for x in exprs:
        if isinstance(x, Expr) and x.kind in ("col", "gap"):
            out.update(t for t in (x.ref, x.ref2) if t)
    return out


def _kept_whole(spec: Spec) -> set:
    """The columns that never split (the module docstring's list)."""
    out = _named_cols(spec)
    out |= {t.id for t in spec.cols if t.shared or t.flow is not None or t.alias_of is not None}
    for n in spec.nodes.values():
        if n.col2:
            out |= {n.col, n.col2}
        if n.assoc is not None and n.col:
            out.add(n.col)
    for g in spec.groups.values():
        out.update(g.span_cols or ())
    return out | _entered(spec)


def _alike(spec: Spec) -> Dict[str, str]:
    """Box id → the box it is drawn like (twins, template instances), one per class."""
    m = layout_solve._Model(spec)
    out: Dict[str, str] = {}
    for cls in m.twin_sets():
        first = cls[0][2]                       # the first twin's boxes, in corresponding order
        for _, _, order, _ in cls:
            for a, b in zip(first, order):
                out.setdefault(b, out.get(a, a))
    for ids in m.template_sets():
        for g in ids:
            out.setdefault(g, out.get(ids[0], ids[0]))
    return out


def _at(spec: Spec, nid: str, end: str) -> bool:
    """A node is a line's end, in (on the border of) the box that is, or a member of the
    overlay that is."""
    if end == nid:
        return True
    if end not in spec.groups:
        return False
    n = spec.nodes[nid]
    return nid in spec.groups[end].over or end in spec.ancestors(n.parent) or end in spec.ancestors(n.on)


def _range(spec: Spec, end: str, place: Dict[str, int]) -> Optional[Tuple[int, int]]:
    """The column places a line's end covers, as the router reads them (layout_route._end):
    a node's column(s), the column its `xy` is tied to, a box's range."""
    if end in spec.groups:
        c = spec.groups[end].cols
        return (place[c[0]], place[c[1]]) if c else None
    n = spec.nodes[end]
    if n.xy is not None:
        x = n.xy[0]
        return (place[x.ref], place[x.ref]) if isinstance(x, Expr) and x.kind == "col" and x.ref in place else None
    if n.col is None:
        return None
    return tuple(sorted((place[n.col], place[n.col2 or n.col])))


def _entered(spec: Spec) -> set:
    """The columns of a box (or overlay) a line enters from outside over its own columns,
    and of what it comes from: the line runs straight down a column into the box, on the
    strength of the column order alone (the box may have no node on that column), so every
    column of the two ends stays one x."""
    place = spec.col_index()
    out = set()
    for e in spec.edges:
        if e.a not in spec.groups and e.b not in spec.groups:
            continue
        ra, rb = _range(spec, e.a, place), _range(spec, e.b, place)
        if ra is None or rb is None or ra[1] < rb[0] or rb[1] < ra[0]:
            continue
        lo, hi = min(ra[0], rb[0]), max(ra[1], rb[1])
        out |= {t.id for t in spec.cols if lo <= place[t.id] <= hi}
    return out


def column_classes(spec: Spec) -> Dict[str, List[List[str]]]:
    """Per column that splits: its nodes in classes of two rules' making or more (the
    module docstring), classes and their nodes in spec order. A column all of whose nodes
    are one class is left out."""
    whole = _kept_whole(spec)
    alike = _alike(spec)
    box = {nid: (n.on or n.parent) for nid, n in spec.nodes.items()}

    def chain(gid) -> List[str]:
        return spec.ancestors(gid)[::-1]

    def parallel(a: Optional[str], b: Optional[str]) -> bool:
        ca, cb = chain(a), chain(b)
        k = 0
        while k < min(len(ca), len(cb)) and ca[k] == cb[k]:
            k += 1
        ra, rb = ca[k:], cb[k:]
        return bool(ra) and len(ra) == len(rb) and all(
            spec.groups[x].type == spec.groups[y].type and spec.groups[x].cols == spec.groups[y].cols
            for x, y in zip(ra, rb))

    out: Dict[str, List[List[str]]] = {}
    for t in spec.cols:
        ids = [nid for nid, n in spec.nodes.items() if n.col == t.id and n.xy is None and n.row is not None]
        if t.id in whole or len(ids) < 2:
            continue
        if any(n.col == t.id and (n.xy is not None or n.row is None) for n in spec.nodes.values()):
            continue                            # a flow or `xy` node that still names the column
        cls = {i: i for i in ids}

        def find(i):
            while cls[i] != i:
                i = cls[i]
            return i

        def join(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                cls[max(ra, rb, key=ids.index)] = min(ra, rb, key=ids.index)

        for k, a in enumerate(ids):
            for b in ids[k + 1:]:
                pa, pb = box[a], box[b]
                na, nb = spec.nodes[a], spec.nodes[b]
                if pa == pb or alike.get(pa, pa) == alike.get(pb, pb) or parallel(pa, pb) \
                        or (na.template is not None and na.template == nb.template
                            and na.instance != nb.instance and a.rsplit(".", 1)[0] == b.rsplit(".", 1)[0]):
                    join(a, b)
        for e in spec.edges:
            # only a column both ends are on: the nodes of one end alone are not tied by it
            at_a, at_b = [i for i in ids if _at(spec, i, e.a)], [i for i in ids if _at(spec, i, e.b)]
            if at_a and at_b:
                for i in at_a[1:] + at_b:
                    join(at_a[0], i)
        groups: Dict[str, List[str]] = {}
        for i in ids:
            groups.setdefault(find(i), []).append(i)
        if len(groups) > 1:
            out[t.id] = list(groups.values())
    return out


def split_tracks(spec: Spec) -> Tuple[Spec, Dict[str, str]]:
    """The spec with every class of column_classes after a column's first on an alias column
    (`<col>~k`, appended to `cols`), and {alias id: column id}. The spec given is not
    changed; with nothing to split it is returned as it is, with no aliases."""
    classes = column_classes(spec)
    if not classes:
        return spec, {}
    aliases: Dict[str, str] = {}
    moved: Dict[str, str] = {}
    tail = []
    for t in spec.cols:
        for k, ids in enumerate(classes.get(t.id, [])[1:], 1):
            aid = f"{t.id}{ALIAS_SEP}{k}"
            tail.append(replace(t, id=aid, min_gap_before=0.0, min_w=0.0, alias_of=t.id))
            aliases[aid] = t.id
            moved.update((nid, aid) for nid in ids)
    nodes = {nid: replace(n, col=moved[nid]) if nid in moved else n for nid, n in spec.nodes.items()}
    return replace(spec, cols=list(spec.cols) + tail, nodes=nodes), aliases
