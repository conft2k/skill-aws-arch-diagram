"""What the drawing tells, read from the Spec alone (never the draft geometry): which line
each step badge sits on, where consecutive steps do not meet, which nodes no line reaches,
and whether the spec's `request:` list is drawn.

Pure functions over a loaded Spec; layout.main() prints their lines after the draft is
written, so none of them can change a drawing.

    step_echo(spec)      "steps: …" block: each badge's line beside its legend row
    step_breaks(spec)    "story: …" lines: steps k and k+1 that no line joins
    lonely_nodes(spec)   "no line: …": nodes no line reaches
    request_check(spec)  ("REQUEST …" problem lines, "request: …" line)

Two ends are the same place when they are the same id or one is a box (a group, a border
gateway's VPC, an overlay) that holds the other: a line drawn to a VPC reaches the nodes in it.
"""
from __future__ import annotations

import re
from fnmatch import fnmatchcase
from typing import Dict, List, Optional, Sequence, Set, Tuple

import layout_model as M

LINE_RE = re.compile(r"^\s*(\S+)\s+(?:<\.\.>|<->|\.\.>|->|--|\.\.)\s+(\S+)\s*$")
OTHER_FLOW = "line carries step {k} of another flow; one line holds one badge"


# =======================================================================================
# The spec as a graph

def _boxes(spec, x: str) -> Set[str]:
    """The boxes that hold x: a node's groups, the VPC it sits on, the overlays over it; a
    group's ancestors."""
    n = spec.nodes.get(x)
    if n is not None:
        out = set(spec.node_chain(x)) if n.parent in spec.groups else set()
        if n.on:
            out.add(n.on)
        out.update(g.id for g in spec.groups.values() if x in g.over)
        return out
    g = spec.groups.get(x)
    return set(spec.ancestors(g.parent)) if g is not None and g.parent in spec.groups else set()


class _Graph:
    def __init__(self, spec):
        self.spec = spec
        self.ends: Set[str] = {x for e in spec.edges for x in (e.a, e.b)}
        self._box: Dict[str, Set[str]] = {}

    def boxes(self, x: str) -> Set[str]:
        if x not in self._box:
            self._box[x] = _boxes(self.spec, x)
        return self._box[x]

    def at(self, end: str, target: str) -> bool:
        """An edge end is at `target`: the same id, or one holds the other."""
        return end == target or target in self.boxes(end) or end in self.boxes(target)

    def same(self, x: str) -> Set[str]:
        """x and the edge ends that are the same place."""
        return {x} | {y for y in self.ends if self.at(y, x)}

    def between(self, a: Sequence[str], b: Sequence[str]) -> List:
        """The edges with one end at an id of `a` and the other at an id of `b`, either way."""
        def hit(end, ids):
            return any(self.at(end, i) for i in ids)
        return [e for e in self.spec.edges
                if (hit(e.a, a) and hit(e.b, b)) or (hit(e.a, b) and hit(e.b, a))]


def _by_step(spec) -> Dict[int, List]:
    out: Dict[int, List] = {}
    for e in spec.edges:
        if e.step is not None:
            out.setdefault(e.step, []).append(e)
    return dict(sorted(out.items()))


def _edges_name(spec, edges: Sequence) -> str:
    return ", ".join(M.edge_name(spec, e.n) for e in edges)


# =======================================================================================
# steps: / story: / no line:

def step_echo(spec) -> List[str]:
    """Each badge number, the line(s) it sits on and its legend row's hop; [] without steps.
    No verdict: the reader compares the two sides."""
    by = _by_step(spec)
    if not by:
        return []
    rows = spec.note.steps if spec.note else []
    lines = [f"steps: {len(by)} badge{'s' if len(by) != 1 else ''}"]
    for k, edges in by.items():
        legend = M._one_line(rows[k - 1][0]) if 1 <= k <= len(rows) else "(no legend row)"
        lines.append(f"  {k}: {_edges_name(spec, edges)}; legend: {legend}")
    return lines


def _flow_bounds(spec) -> Tuple[Set[int], Set[int]]:
    """(first steps, last steps) of the request's flows: a break there is the flow boundary."""
    req = getattr(spec, "request", None)
    flows = req.flows if req is not None else []
    return {f.steps[0] for f in flows}, {f.steps[1] for f in flows}


def _breaks(spec) -> List[Tuple[int, int]]:
    """(k, next step) pairs whose lines are not joined by lines that carry no step or a
    later one (a line with an earlier badge is a part of the path already walked)."""
    by = _by_step(spec)
    ks = list(by)
    if len(ks) < 2:
        return []
    g = _Graph(spec)
    firsts, lasts = _flow_bounds(spec)
    out = []
    for a, b in zip(ks, ks[1:]):
        if a in lasts or b in firsts:
            continue
        adj: Dict[str, Set[str]] = {}
        for e in spec.edges:
            if e.step is None or e.step > a:
                adj.setdefault(e.a, set()).add(e.b)
                adj.setdefault(e.b, set()).add(e.a)
        start = {y for e in by[a] for x in (e.a, e.b) for y in g.same(x)}
        goal = {y for e in by[b] for x in (e.a, e.b) for y in g.same(x)}
        seen, todo = set(start), list(start)
        while todo and not seen & goal:
            for y in adj.get(todo.pop(), ()):
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
        if not seen & goal:
            out.append((a, b))
    return out


def step_breaks(spec) -> List[str]:
    """One `story:` line per pair of consecutive steps that do not meet."""
    by = _by_step(spec)
    return [f"story: steps {a} → {b} do not meet: no line without a lower step joins "
            f"{_edges_name(spec, by[a])} and {_edges_name(spec, by[b])}; if {b} starts another flow "
            "or a setup action, say so in its legend row"
            for a, b in _breaks(spec)]


def lonely_nodes(spec) -> Optional[str]:
    """The nodes no line reaches — none at the node, at a box that holds it, or declared by
    `for:` (a route table beside what it is associated with); None when every node has one."""
    g = _Graph(spec)
    lonely = [n.id for n in spec.nodes.values()
              if n.assoc is None and n.id not in g.ends and not g.boxes(n.id) & g.ends]
    if not lonely:
        return None
    return "no line: " + ", ".join(M.node_name(spec, i) for i in lonely)


# =======================================================================================
# request:

def _ids(spec, pat: str) -> List[str]:
    """The spec ids a `has` / `path` entry names: the id itself, or every id a `*` matches."""
    every = list(spec.nodes) + list(spec.groups)
    if "*" in pat:
        return [i for i in every if fnmatchcase(i, pat)]
    return [pat] if pat in spec.nodes or pat in spec.groups else []


def _unknown(spec, pat: str) -> str:
    copies = [i for i in list(spec.nodes) + list(spec.groups) if i.startswith(pat + ".")]
    return f"{pat!r} is not in the spec" + (f" ({pat}.* names its copies)" if copies and "*" not in pat else "")


def _names(spec, ids: Sequence[str]) -> str:
    return M.item_name(spec, ids[0]) + (f" (+{len(ids) - 1})" if len(ids) > 1 else "")


def _has(spec, g: _Graph, target: str) -> Optional[str]:
    """Why a `has` target is not drawn; None when it is."""
    m = LINE_RE.match(target)
    if m is None:
        return None if _ids(spec, target.strip()) else _unknown(spec, target.strip())
    a, b = _ids(spec, m[1]), _ids(spec, m[2])
    gone = [_unknown(spec, p) for p, ids in ((m[1], a), (m[2], b)) if not ids]
    if gone:
        return "; ".join(gone)
    if not g.between(a, b):
        return f"no line {m[1]} – {m[2]} ({_names(spec, a)} – {_names(spec, b)})"
    return None


def _flow(spec, g: _Graph, f) -> List[str]:
    """What keeps a flow from following its path."""
    fails = [_unknown(spec, p) for p in dict.fromkeys(f.path) if not _ids(spec, p)]
    if fails:                                    # the path itself is not drawn: its badges have no place yet
        return fails
    hops: List[Tuple[str, str]] = []
    for a, b in zip(f.path, f.path[1:]):
        if hops and hops[-1] == (b, a):          # straight back over the same line: one hop
            continue
        hops.append((a, b))
    on: List[List] = []                          # the lines of each hop
    for a, b in hops:
        ia, ib = _ids(spec, a), _ids(spec, b)
        edges = g.between(ia, ib) if ia and ib else []
        on.append(edges)
        if ia and ib and not edges:
            fails.append(f"no line {a} – {b} ({_names(spec, ia)} – {_names(spec, ib)})")
    lo, hi = f.steps
    by = _by_step(spec)
    pos = 0
    for k in range(lo, hi + 1):
        edges = by.get(k)
        if not edges:
            fails.append(f"no badge {k}")
            continue
        idx = [i for i, hop in enumerate(on) if any(e in hop for e in edges)]
        if not idx:
            fails.append(f"badge {k} is on {_edges_name(spec, edges)}, not on a line of this path")
            continue
        later = [i for i in idx if i >= pos]
        if not later:
            fails.append(f"badge {k} on {_edges_name(spec, edges)} comes before badge {k - 1} on the path")
            continue
        pos = later[0]
    for hop in on:
        if hop and all(e.step is not None and not lo <= e.step <= hi for e in hop):
            fails.append(f"{M.edge_name(spec, hop[0].n)}: " + OTHER_FLOW.format(k=hop[0].step)
                         + " — draw this flow its own line, or split the diagram by flow")
    return fails


def request_check(spec) -> Tuple[List[str], Optional[str]]:
    """The spec's `request:` list against the spec: (REQUEST problem lines — one per failing
    item, flow and medium — and the `request:` summary line); ([], None) without the key."""
    req = getattr(spec, "request", None)
    if req is None:
        return [], None
    g = _Graph(spec)
    problems: List[str] = []
    drawn = 0
    for it in req.items:
        why = list(dict.fromkeys(w for t in it.has for w in (_has(spec, g, t) or "").split("; ") if w))
        if why:
            problems.append(f'REQUEST MISSING {it.src} "{M._one_line(it.what)}": ' + "; ".join(why))
        else:
            drawn += 1
    follow = 0
    for f in req.flows:
        why = _flow(spec, g, f)
        if why:
            problems.append(f'REQUEST FLOW {f.src} "{M._one_line(f.what)}": ' + "; ".join(why))
        else:
            follow += 1
    line = (f"request: {drawn}/{len(req.items)} items drawn; "
            f"flows {follow}/{len(req.flows)} follow their paths")
    if req.medium is not None:
        line += f"; medium {req.medium}"
        if req.medium not in ("both", spec.mode):
            problems.append(f"REQUEST MEDIUM {req.src}.medium: the request is a {req.medium}, this run draws a "
                            f"{spec.mode} (mode / --mode) — draw it as a {req.medium}"
                            + ("; a document request stays a document" if req.medium == "document" else ""))
    return problems, line
