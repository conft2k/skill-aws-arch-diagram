#!/usr/bin/env python3
"""The edge router (scripts/layout_route.py) against the reference examples.

    python3 tests/test_layout_route.py

Specs and drafts are the examples as frozen at 91062e1 in tests/fixtures/examples-91062e1/: specs/*.layout.yaml (layout_spec.load); the Geometry is built
here straight from each example's draft (embed.unembed in memory): node icons, label lines
and masks, group rects and headers, track centers — no solver involved. The router's
lines, labels and badges are then checked against the coordinates the examples use
(DESIGN 3: NFW badges 645 / 929 / 1059; current TGW badges 988.3 / 1762.2 / 2250.7,
nlb-mtls trunk 642, ALB "아웃바운드"), the shape table, candidate validation on synthetic obstacles, the plan's
requirements on the example geometry, and check_layout.py on a minimal SVG of groups +
nodes + routed edges.
"""
import contextlib
import io
import math
import re
import statistics
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import legacy_type  # noqa: E402


# The coordinates below reproduce drawings made with the v1.1 text sizes: the test classes
# derive from legacy_type.TestCase, which runs each test with them under either test runner.

import check_layout as CL  # noqa: E402
import embed  # noqa: E402
import layout_const as K  # noqa: E402
import layout_model as M  # noqa: E402
import layout_route as R  # noqa: E402
import layout_spec  # noqa: E402
from layout_text import font_context, scaled_spec, svg_factor, svg_steps  # noqa: E402

NS = "{http://www.w3.org/2000/svg}"
# The examples as drawn at 91062e1, frozen: the module under test is checked against fixed
# reference geometry, so redrawing docs/examples with a newer engine does not move it.
EXAMPLES = ROOT / "tests/fixtures/examples-91062e1"
SPECS = EXAMPLES / "specs"
NAMES = ["alb", "nfw", "tgw", "nlb", "gwlb", "nlb-mtls", "example"]


def draft_path(name):
    return EXAMPLES / "example.svg" if name == "example" else EXAMPLES / f"{name}-reference-architecture.svg"


def spec_path(name):
    return SPECS / ("example.layout.yaml" if name == "example" else f"{name}-reference-architecture.layout.yaml")


# ---------------------------------------------------------------------------------------
# Example draft → Geometry

class Draft:
    """Absolute-coordinate elements of an example (translate applied)."""

    def __init__(self, path):
        out, _, problems = embed.unembed(path.read_text(encoding="utf-8"))
        assert not problems, problems
        self.root = ET.fromstring(out)
        vb = [float(v) for v in self.root.get("viewBox").split()]
        self.w, self.h = vb[2], vb[3]
        self.rects, self.images, self.texts = [], [], []
        self._walk(self.root, 0.0, 0.0)

    def _walk(self, el, ox, oy):
        dx, dy = CL.translate(el)
        ox, oy = ox + dx, oy + dy
        tag = el.tag.replace(NS, "")
        n = lambda k: CL.num(el.get(k))  # noqa: E731
        if tag in ("defs", "marker"):
            return
        if tag == "rect" and el.get("width") and not (n("width") >= self.w and n("height") >= self.h):
            self.rects.append({"box": M.Box.xywh(n("x") + ox, n("y") + oy, n("width"), n("height")),
                               "stroke": el.get("stroke"), "fill": (el.get("fill") or "").lower(),
                               "dash": el.get("stroke-dasharray"), "width": el.get("stroke-width")})
        elif tag == "image":
            href = el.get("href", "")
            self.images.append({"ref": href[len("bundle:"):], "box": M.Box.xywh(n("x") + ox, n("y") + oy, n("width"), n("height"))})
        elif tag == "text":
            s = "".join(el.itertext()).strip()
            if s:
                self.texts.append(M.TextLine(s, n("x") + ox, n("y") + oy, n("font-size"), el.get("fill", ""),
                                             el.get("font-weight", ""), el.get("text-anchor", "start")))
        for c in el:
            self._walk(c, ox, oy)


def geometry(spec, name):
    """The example's Geometry for this spec (ids matched by icon ref and track position)."""
    d = Draft(draft_path(name))
    spec.font_factor, spec.font_steps = svg_factor(d.root), svg_steps(d.root)
    with font_context(spec.font_factor, spec.font_steps):
        return _geometry(spec, name, d)


def _geometry(spec, name, d):
    icons = [i for i in d.images if not i["ref"].startswith("group/")]
    nodes = list(spec.nodes.values())
    by_ref = {}
    for i in icons:
        by_ref.setdefault(i["ref"], []).append(i)
    # nodes sharing an icon ref ↔ the draft's icons of that ref, both in reading order
    # (row index, column index / flow order) vs (cy, cx)
    ci = {t.id: i for i, t in enumerate(spec.cols)}
    ri = {t.id: i for i, t in enumerate(spec.rows)}
    pos = {}
    for ref, imgs in by_ref.items():
        ns = [n for n in nodes if n.icon == ref]
        if len(ns) != len(imgs):
            continue
        ns.sort(key=lambda n: (ri.get(n.row, -1), ci[n.col] if n.col else (n.flow_index or 0)))
        imgs = sorted(imgs, key=lambda i: (round(i["box"].cy), i["box"].cx))
        pos.update({n.id: i for n, i in zip(ns, imgs)})
    cols, rows = {}, {}
    cs, rs = {}, {}
    for n in nodes:
        if n.id not in pos or n.xy is not None:
            continue
        b = pos[n.id]["box"]
        if n.col and not n.col2 and not n.on:
            cs.setdefault(n.col, []).append(b.cx - n.dx)
        if n.row and spec.track(n.row).flow is None:
            rs.setdefault(n.row, []).append(b.cy - n.dy)
    cols.update({k: statistics.median(v) for k, v in cs.items()})
    rows.update({k: statistics.median(v) for k, v in rs.items()})
    missing = [n.id for n in nodes if n.id not in pos]
    assert not missing, f"{name}: no icon for {missing}"
    for t in spec.cols:                 # tracks with only colspan / border nodes
        if t.id not in cols:
            xs = [pos[n.id]["box"].cx for n in nodes if n.col == t.id]
            if xs:
                cols[t.id] = xs[0]
    for t in spec.rows:
        if t.id not in rows:
            ys = [pos[n.id]["box"].cy for n in nodes if n.row == t.id]
            if ys:
                rows[t.id] = ys[0]
    ngeo = {}
    for n in nodes:
        b = pos[n.id]["box"]
        lines, y = [], b.y1 + K.NODE_LABEL_DY
        for t in sorted(d.texts, key=lambda t: t.y):
            if t.anchor == "middle" and abs(t.x - b.cx) < 0.6 and abs(t.y - y) < 0.6:
                lines.append(t)
                y += K.SUB_PITCH
        mask = next((r["box"] for r in d.rects if r["fill"] in ("#ffffff", "white") and not r["stroke"]
                     and abs(r["box"].x0 - b.x0) < 1 and abs(r["box"].y0 - b.y0) < 1), None)
        ngeo[n.id] = M.NodeGeom(n.id, b.cx, b.cy, b, lines, mask, n.side)
    # groups: the smallest rect of the type holding the group's nodes, inside its parent
    boxes = []
    for r in d.rects:
        if r["stroke"] and r["fill"] == "none":
            badge = next((i["ref"] for i in d.images if i["ref"].startswith(("group/", "service/AWS-Cloud-WAN"))
                          and abs(i["box"].x0 - r["box"].x0) < 1 and abs(i["box"].y0 - r["box"].y0) < 1), None)
            r["type"] = K.group_type_of(r["stroke"], r["dash"], badge)
            boxes.append(r)
    ggeo, used = {}, set()

    def members(g):
        if g.overlay:
            return g.over
        return [n.id for n in nodes if g.id in spec.node_chain(n.id) and not (n.on and n.on == g.id)]

    order = sorted(spec.groups.values(), key=lambda g: (g.depth, 0 if members(g) else 1))
    for g in sorted(order, key=lambda g: (0 if members(g) else 1, g.depth)):
        mem = [ngeo[m].icon for m in members(g)]
        parent = ggeo[g.parent].rect if g.parent in ggeo else None
        cand = [r for r in boxes if r["type"] == g.type and id(r) not in used
                and all(r["box"].contains(b, 1) for b in mem)
                and (parent is None or parent.contains(r["box"], 1))]
        if not mem:
            cand.sort(key=lambda r: (r["box"].y0, r["box"].x0))
            k = (g.instance or 1) - 1 if g.instance else 0
            sibl = [s for s in spec.groups.values() if s.parent == g.parent and s.type == g.type and not members(s)]
            k = sibl.index(g) if g in sibl else 0
            pick = cand[min(k, len(cand) - 1)] if cand else None
        else:
            pick = min(cand, key=lambda r: r["box"].w * r["box"].h) if cand else None
        assert pick is not None, f"{name}: no rect for group {g.id}"
        used.add(id(pick))
        rb = pick["box"]
        st = K.style(g.type)
        badge = M.Box.xywh(rb.x0, rb.y0, st.badge_size, st.badge_size) if st.badge else None
        title = next((t for t in d.texts if t.weight == "600" and abs(t.y - (rb.y0 + st.title_dy)) < 1
                      and abs(t.x - (rb.x0 + st.title_dx)) < 1), None)
        cidr = next((t for t in d.texts if title and abs(t.x - title.x) < 1 and abs(t.y - (rb.y0 + K.CIDR_DY)) < 1
                     and t.size == K.TEXT_CIDR.size), None)
        ggeo[g.id] = M.GroupGeom(g.id, rb, badge, title, cidr)
        pick["gid"] = g.id
    groups = {gid: ggeo[gid] for gid in spec.groups}
    drawing = M.union_all([g.rect for g in groups.values()] + [n.footprint() for n in ngeo.values()])
    geom = M.Geometry(spec.mode, spec.S, d.w, d.h, {t.id: cols[t.id] for t in spec.cols if t.id in cols},
                      {t.id: rows[t.id] for t in spec.rows if t.id in rows}, groups=groups,
                      nodes={n.id: ngeo[n.id] for n in nodes}, drawing=drawing)
    return geom, d, boxes


def load(name):
    spec = layout_spec.load(spec_path(name))
    geom, d, boxes = geometry(spec, name)
    return spec, geom, d, boxes


@scaled_spec
def svg_of(spec, geom, d, boxes, elements):
    """A minimal SVG: the example's group rects (+ badges, headers), nodes (mask, icon,
    label lines) from the Geometry, then the routed elements."""
    out = [f'<svg viewBox="0 0 {M.fmt_num(geom.canvas_w)} {M.fmt_num(geom.canvas_h)}" xmlns="http://www.w3.org/2000/svg" '
           f'font-family="{K.FONT_FAMILY_DEFAULT}" data-text-scale="{spec.font_factor}" '
           f'data-text-steps="{",".join(map(str, spec.font_steps))}">',
           f"<defs>{K.MARKER_ARROW}{K.MARKER_ARROW_START}</defs>",
           f'<rect width="{M.fmt_num(geom.canvas_w)}" height="{M.fmt_num(geom.canvas_h)}" fill="#FFFFFF"/>']
    els = []
    for gid, g in geom.groups.items():
        st = K.style(spec.groups[gid].type)
        els.append(M.el_rect(g.rect, stroke=st.stroke, width=st.width, dash=spec.groups[gid].dash or st.dash))
        if g.badge:
            els.append(M.el_image(st.badge, g.badge))
        for t in (g.title, g.cidr):
            if t:
                els.append(M.el_text(t))
    for nid, n in geom.nodes.items():
        if n.mask:
            els.append(M.el_rect(n.mask, fill="#FFFFFF"))
        els.append(M.el_image(spec.nodes[nid].icon, n.icon))
        els += [M.el_text(t) for t in n.lines]
    for el in sorted(els + list(elements), key=lambda e: e.z):
        out.append(emit(el))
    out.append("</svg>")
    return "\n".join(out)


def emit(el):
    attrs = " ".join(f'{k}="{M.fmt_num(v) if isinstance(v, (int, float)) else esc(str(v))}"' for k, v in el.attrs.items())
    if el.kind == "text":
        return f"<text {attrs}>{esc(el.text)}</text>"
    return f"<{el.kind} {attrs}/>"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def badges_of(elements):
    """{(owner, digit): (cx, cy)} of the step badges."""
    out = {}
    circles = [e for e in elements if e.kind == "circle"]
    digits = [e for e in elements if e.kind == "text" and e.z == K.Z_BADGE]
    for c, t in zip(circles, digits):
        out[int(t.text)] = (c.attrs["cx"], c.attrs["cy"])
    return out


def lines_of(elements, n):
    return [e for e in elements if e.owner == f"edge:{n}" and e.kind in ("line", "polyline")]


def points(el):
    if el.kind == "line":
        a = el.attrs
        return [(a["x1"], a["y1"]), (a["x2"], a["y2"])]
    vals = [float(v) for v in re.split(r"[ ,]+", el.attrs["points"])]
    return list(zip(vals[::2], vals[1::2]))


CACHE = {}


def routed(name):
    if name not in CACHE:
        spec, geom, d, boxes = load(name)
        with font_context(spec.font_factor, spec.font_steps):
            els, warns = R.draw(spec, geom)
        CACHE[name] = (spec, geom, d, boxes, els, warns)
    return CACHE[name]


# ---------------------------------------------------------------------------------------

class Fixture(legacy_type.TestCase):
    def test_scaled_examples_preserve_labels_and_headers(self):
        for name, counts in (("nlb", (17, 10)), ("tgw", (26, 4))):
            spec, geom, d, boxes = load(name)
            with self.subTest(example=name):
                self.assertEqual((sum(len(n.lines) for n in geom.nodes.values()),
                                  sum(g.title is not None for g in geom.groups.values())), counts)
                for nid, node in spec.nodes.items():
                    self.assertEqual([t.text for t in geom.nodes[nid].lines], [node.label, *node.sub], nid)
                for gid, group in spec.groups.items():
                    self.assertEqual(geom.groups[gid].title.text, group.label, gid)
                    if group.cidr:
                        self.assertEqual(geom.groups[gid].cidr.text, group.cidr, gid)
                # Text retained in Geometry must also reach the SVG used for collision checks.
                root = ET.fromstring(svg_of(spec, geom, d, boxes, []))
                actual = [t.text for t in root.iter(NS + "text")]
                expected = [t.text for n in geom.nodes.values() for t in n.lines]
                expected += [t.text for g in geom.groups.values() for t in (g.title, g.cidr) if t]
                self.assertCountEqual(actual, expected)
                self.assertEqual((svg_factor(root), svg_steps(root)), (svg_factor(d.root), svg_steps(d.root)))


EXPECTED_SHAPES = {
    # one entry per expanded edge instance, in Edge.n order
    "alb": ["H", "H", "H", "H", "VH", "H", "H", "V"],
    "nfw": ["HVH", "HVH", "VH", "VH", "H", "H", "H", "H", "HVH", "HVH", "H"],
    "tgw": ["H", "H", "H", "VHV", "VHV", "VHV", "VHV", "H", "H", "V", "V"],
    "nlb": ["H", "H", "H", "VH", "H", "H"],
    "gwlb": ["H", "HVH", "HVH", "HV", "HV", "H", "H", "H"],
    "nlb-mtls": ["V", "H", "H", "HVH", "HVH"],
    "example": ["H", "H"],
}


class Shapes(legacy_type.TestCase):
    def test_table(self):
        total = 0
        for name, want in EXPECTED_SHAPES.items():
            spec = layout_spec.load(spec_path(name))
            got = R.shapes(spec)
            self.assertEqual([got[e.n] for e in spec.edges], want, name)
            total += len({e.line for e in spec.edges})
        self.assertGreaterEqual(total, 26)

    def test_tgw_spokes_without_overrides(self):
        """Rule 5: the hub's sides hold the VPN and peering lines; the lower spokes' VH leg
        would cross TGW A RT, the upper ones are headless hub spokes → VHV either way."""
        spec = layout_spec.load(spec_path("tgw"))
        for e in spec.edges:
            if e.a == "tgwa" and e.b in ("svcs", "prod", "dev", "test"):
                e.shape = None
        got = R.shapes(spec)
        self.assertEqual([got[e.n] for e in spec.edges if e.a == "tgwa" and e.b != "peer"], ["VHV"] * 4)
        topo = R._topology(spec)
        notes = {spec.edges[n].b: t.note for n, t in topo.items()}
        self.assertIn("cross a node", notes["dev"])
        self.assertIn("hub", notes["svcs"])

    def test_fan_of_spokes_mirrors(self):
        """A node with headless spokes up to both its left and its right gets VHV on both,
        even with one horizontal side free (slide tgw TGW B on its own column between DR
        and Analytics VPC, the peering line on its left): not VH on one side and HVH on
        the other. With arrowheads, or spokes to one side only, the old rules stand."""
        spec = layout_spec.load({
            "name": "fan", "mode": "slide", "cols": ["peer", "b1", "bm", "b2"], "rows": ["top", "main"],
            "groups": [{"id": "cloud", "type": "cloud"}, {"id": "rb", "type": "region", "in": "cloud"}],
            "nodes": [{"id": "peer", "icon": "resource/Amazon-VPC_Peering-Connection", "label": "peer", "in": "cloud",
                       "at": ["peer", "main"]},
                      {"id": "tgwb", "icon": "service/AWS-Transit-Gateway", "label": "TGW B", "in": "rb",
                       "at": ["bm", "main"]},
                      {"id": "dr", "icon": "service/Amazon-Virtual-Private-Cloud", "label": "DR", "in": "rb",
                       "at": ["b1", "top"]},
                      {"id": "ana", "icon": "service/Amazon-Virtual-Private-Cloud", "label": "Analytics", "in": "rb",
                       "at": ["b2", "top"]}],
            "edges": [{"e": "peer -- tgwb"}, {"e": "tgwb -- dr"}, {"e": "ana -- tgwb"}]})
        topo = R._topology(spec)
        self.assertEqual([topo[n].shape for n in (1, 2)], ["VHV", "VHV"])
        self.assertIn("fan of spokes", topo[1].note)
        self.assertIn("not VH", topo[1].note)
        for e in spec.edges[1:]:
            e.op = "->"
        # with arrowheads the fan rule stands aside and rule 7 (hub-symmetry) mirrors the
        # pair instead: VH out of TGW B's top, HV into it (was VH on one side, HVH the other)
        topo = R._topology(spec)
        self.assertEqual([topo[n].shape for n in (1, 2)], ["VH", "HV"])
        self.assertEqual((topo[1].sym, topo[2].sym), (("tgwb", -1), ("tgwb", -1)))
        self.assertEqual(topo[2].plain[0], "HVH")

    def test_fan_ignores_a_forced_spoke(self):
        """A spoke forced HVH (shape: or sides) is no fan member: the other spoke keeps its own
        rule instead of flipping to VHV; a spoke forced VHV is a member, and the other
        mirrors it."""
        def topo(force):
            return R._topology(layout_spec.load({
                "name": "fanf", "mode": "slide", "cols": ["a1", "a2", "a3"], "rows": ["top", "main"],
                "groups": [{"id": "cloud", "type": "cloud"}],
                "nodes": [{"id": "hub", "icon": "service/AWS-Transit-Gateway", "label": "Hub", "in": "cloud",
                           "at": ["a2", "main"]},
                          {"id": "l", "icon": "service/Amazon-Virtual-Private-Cloud", "label": "L", "in": "cloud",
                           "at": ["a1", "top"]},
                          {"id": "r", "icon": "service/Amazon-Virtual-Private-Cloud", "label": "R", "in": "cloud",
                           "at": ["a3", "top"]}],
                "edges": [dict({"e": "hub -- l"}, **force), {"e": "hub -- r"}]}))
        for force in ({"shape": "HVH"}, {"from_side": "left", "to_side": "right"}):
            with self.subTest(force=force):
                t = topo(force)
                self.assertEqual((t[0].shape, t[1].shape), ("HVH", "HVH"))
                self.assertNotIn("fan", t[1].note)
        for force in ({"shape": "VHV"}, {"from_side": "top", "to_side": "bottom"}):
            with self.subTest(force=force):
                t = topo(force)
                self.assertEqual((t[0].shape, t[1].shape), ("VHV", "VHV"))
                self.assertIn("fan of spokes", t[1].note)

    def test_users_route53_is_vh(self):
        spec = layout_spec.load(spec_path("alb"))
        self.assertEqual(R.shapes(spec)[4], "VH")

    def test_trunk_roles(self):
        topo = R._topology(layout_spec.load(spec_path("nfw")))
        self.assertEqual((topo[8].trunk, topo[9].trunk, topo[9].first), ("merge", "merge", 8))
        topo = R._topology(layout_spec.load(spec_path("gwlb")))
        self.assertEqual((topo[1].trunk, topo[2].trunk), ("fork", "fork"))
        self.assertIsNone(topo[3].trunk)          # gwlb <-> gwlbe.* is not a trunk: two lines



HUB_CROSS = ROOT / "tests/corpus/sides/hub-cross.layout.yaml"
HUB_BOX = ROOT / "tests/corpus/sides/hub-pair-into-box.layout.yaml"


def _svg_lines(svg):
    """{edge n: [points]} of a draft's connectors, and {node id: (cx, cy)} of its icons."""
    lines = {int(n): [tuple(map(float, p.split(","))) for p in pts.split()]
             for n, pts in re.findall(r'<g id="edge:(\d+)">\s*<polyline points="([^"]+)"', svg)}
    icons = {nid: (float(x) + float(w) / 2, float(y) + float(h) / 2)
             for nid, x, y, w, h in re.findall(
                 r'<g id="node:([^"]+)">\s*<image [^>]*x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)}
    return lines, icons


class HubSymmetry(legacy_type.TestCase):
    """Rule 7: a hub's diagonal lines toward one vertical side that reach both its left and
    its right mirror (VH out of the hub, HV into it, ports ±10 round its center), arrowed
    lines included; hints, headless fans and unclean pairs keep the old shapes."""

    def test_cross_shapes(self):
        topo = R._topology(layout_spec.load(HUB_CROSS))
        got = [(topo[n].shape, topo[n].side_a, topo[n].side_b, topo[n].sym) for n in range(4)]
        self.assertEqual(got, [("HV", "right", "bottom", ("edge", 1)),     # vpcd -> edge
                               ("VH", "top", "left", ("edge", -1)),        # edge <-> fwi
                               ("VH", "top", "right", ("edge", -1)),       # edge -> vpcp
                               ("VH", "bottom", "left", ("edge", 1))])     # edge -> fwe
        self.assertTrue(all(topo[n].plain[0] == "HVH" and "rule 7" in topo[n].note for n in range(4)))

    def test_cross_draws_mirrored(self):
        """The default spec draws clean (no warning, Layout OK) and the four lines mirror
        round the hub's center: left / right pairs at cx ∓ 10 turning at one y, the upper and
        lower pairs on the same x."""
        import layout
        for mode in ("document", "slide"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "x.draft.svg"
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    layout.main([str(HUB_CROSS), "--mode", mode, "-o", str(out)])
                text = buf.getvalue()
                self.assertFalse([ln for ln in text.splitlines() if ln.startswith("warning:") and "edges[" in ln],
                                 text)
                if mode == "document":
                    self.assertIn("Layout OK", text)
                    self.assertNotIn("problem", text)
                lines, icons = _svg_lines(out.read_text(encoding="utf-8"))
                cx, cy = icons["edge"]
                up_r, up_l = lines[1], lines[2]          # edge <-> fwi, edge -> vpcp: out of the top
                dn_l, dn_r = lines[0], lines[3]          # vpcd -> edge (into the bottom), edge -> fwe
                self.assertEqual([len(p) for p in (dn_l, up_r, up_l, dn_r)], [3, 3, 3, 3])
                for a, b in ((up_l[0], up_r[0]), (dn_l[-1], dn_r[0])):        # the hub's ports
                    self.assertAlmostEqual(cx - a[0], b[0] - cx, delta=1)
                    self.assertAlmostEqual(b[0] - cx, K.PORT_TOPBOT, delta=1)
                    self.assertAlmostEqual(a[1], b[1], delta=1)
                for a, b in ((up_l[1], up_r[1]), (dn_l[1], dn_r[1])):         # the turns
                    self.assertAlmostEqual(cx - a[0], b[0] - cx, delta=1)
                    self.assertAlmostEqual(a[1], b[1], delta=1)
                self.assertAlmostEqual(up_l[0][0], dn_l[-1][0], delta=1)      # up / down on one x
                self.assertAlmostEqual(up_r[0][0], dn_r[0][0], delta=1)
                self.assertLess(up_l[0][1], cy)
                self.assertGreater(dn_r[0][1], cy)

    def test_pair_into_a_box_passes_its_header(self):
        """A VH pair out of the hub's bottom into one VPC holding both targets: plan keeps the
        hub's column right of the VPC's header, and the pair draws clean."""
        spec = layout_spec.load(HUB_BOX)
        topo = R._topology(spec)
        self.assertEqual([(topo[n].shape, topo[n].sym) for n in (0, 1)], [("VH", ("hub", 1))] * 2)
        reqs = [r for r in R.plan(spec) if "header" in r.why and r.a == "group:shared.L" and r.b == "node:hub"]
        self.assertTrue(reqs)
        import layout
        b = layout.build(spec, [], {}, None, "x.layout.yaml")
        with font_context(spec.font_factor, spec.font_steps):
            els, warns = R.draw(spec, b.geom)
        self.assertEqual(warns, [])
        hub = b.geom.nodes["hub"]
        pa, pb = points(lines_of(els, 0)[0]), points(lines_of(els, 1)[0])
        self.assertEqual((len(pa), len(pb)), (3, 3))
        self.assertAlmostEqual(hub.cx - pa[0][0], pb[0][0] - hub.cx, delta=1)
        self.assertAlmostEqual(pa[1][1], pb[1][1], delta=1)

    def test_hint_keeps_its_shape(self):
        """A line with an author hint (shape, sides, an offset, a bend) is no member: the line
        above on the other side has no mirror left and keeps its rule-3 HVH; the lower pair
        still mirrors."""
        for force in ({"shape": "HVH"}, {"from_side": "left", "to_side": "right"}, {"from_offset": -8},
                      {"bend_x": layout_spec.parse_expr("edge.x0-28")}):
            with self.subTest(force=force):
                spec = layout_spec.load(HUB_CROSS)
                for k, v in force.items():
                    setattr(spec.edges[2], k, v)
                topo = R._topology(spec)
                self.assertEqual([topo[n].shape for n in range(4)], ["HV", "HVH", "HVH", "VH"])
                self.assertIsNone(topo[1].sym)

    def test_headless_fan_unchanged(self):
        """Headless spokes to both sides stay rule 5's VHV fan (no rule 7 pair)."""
        spec = layout_spec.load(HUB_CROSS)
        for e in spec.edges[:4]:
            e.op = "--"
        topo = R._topology(spec)
        self.assertTrue(all(topo[n].shape == "VHV" and topo[n].sym is None for n in range(4)))

    def test_unclean_pair_goes_back(self):
        """A pair whose own shape is not clean at its ports goes back, both lines, to the
        shapes rules 3-6 gave (HVH out of the hub's sides)."""
        import layout
        spec = layout_spec.load(HUB_CROSS)
        b = layout.build(spec, [], {}, None, "x.layout.yaml")
        hub = b.geom.nodes["edge"]
        real = R._line_problems

        def dirty_pairs(ctx, pts, hs, he, headers=False):
            return ["LINE OVER TEXT (0,0)"] if headers is True else real(ctx, pts, hs, he, headers)

        with font_context(spec.font_factor, spec.font_steps):
            els, _ = R.draw(spec, b.geom)
            self.assertEqual(len(points(lines_of(els, 2)[0])), 3)          # the VH, clean
            with unittest.mock.patch.object(R, "_line_problems", side_effect=dirty_pairs):
                els, warns = R.draw(spec, b.geom)
        # back to rule 3's HVH out of the hub's sides: on this geometry (solved for the
        # mirrored pairs) some take a fallback shape, warned as the old rules warn it
        up_l, up_r = points(lines_of(els, 2)[0]), points(lines_of(els, 1)[0])
        self.assertEqual(len(up_r), 4)
        self.assertGreater(up_r[0][0], hub.icon.x1)                        # out of the right side
        self.assertLess(up_l[0][0], hub.icon.x0)                           # and the left one
        self.assertTrue(warns and all("instead of HVH" in w for w in warns), warns)



def _grid_spec(cols, rows, nodes, edges, groups=(), **kw):
    """A small spec: nodes [(id, col, row)] (EC2 icons labelled by id), edges [dict]."""
    d = dict(name="demo", cols=list(cols), rows=list(rows), edges=list(edges), groups=list(groups),
             nodes=[dict(id=i, icon="service/Amazon-EC2", label=i, at=[c, r]) for i, c, r in nodes], **kw)
    return d


def _one_build(d, mode=None, no_pairs=False):
    """layout.build of a spec dict (one build with its feedback rounds): (build, problems),
    with rule 7 off when no_pairs (the drawing before hub-symmetry)."""
    import layout
    spec = layout_spec.load(d, mode) if mode else layout_spec.load(d)
    with unittest.mock.patch.object(R, "_hub_pairs", (lambda *a: None) if no_pairs else R._hub_pairs):
        b = layout.build(spec, [], {}, None, "x.layout.yaml")
        probs = [(p.iss.kind, p.owners) for p in layout.RuleGuard().problems(b.feedback_svg)]
    return b, probs


def _one_bend_build(d):
    """layout.build of a spec dict with every eligible one-sided line named in
    Spec.one_bend (as layout.fewer_bends names them): (spec, build, check problems)."""
    import layout
    spec = layout_spec.load(d)
    spec = replace(spec, one_bend=frozenset(n for g in R.one_bend_groups(spec) for n in g))
    b = layout.build(spec, [], {}, None, "x.layout.yaml")
    return spec, b, [(p.iss.kind, p.owners) for p in layout.RuleGuard().problems(b.feedback_svg)]


class OneBend(legacy_type.TestCase):
    """Rule 0: one of from_side / to_side leaves the other end's side to the router, which
    draws the one-bend line (for the lines Spec.one_bend names) when it is clean and the
    two-bend shape otherwise."""

    NODES = [("hub", "c2", "r1"), ("t", "c1", "r2")]         # t lower-left of hub

    def drawn(self, edge, nodes=NODES):
        d = _grid_spec([{"id": c, "min_gap_before": 120} for c in ("c1", "c2", "c3")], ["r1", "r2"], nodes, [edge])
        spec, b, probs = _one_bend_build(d)
        with font_context(spec.font_factor, spec.font_steps):
            els, warns = R.draw(spec, b.geom)
        return R._topology(spec)[0], points(lines_of(els, 0)[0]), b.geom, warns, probs

    def test_not_named_keeps_two_bends(self):
        """Without Spec.one_bend the router draws the two-bend shape: the swap is
        layout.fewer_bends' decision, on the whole drawing."""
        d = _grid_spec([{"id": c, "min_gap_before": 120} for c in ("c1", "c2", "c3")], ["r1", "r2"], self.NODES,
                       [{"e": "hub -- t", "from_side": "bottom"}])
        b, probs = _one_build(d)
        spec = layout_spec.load(d)
        self.assertEqual(R.one_bend_groups(spec), [[0]])
        with font_context(spec.font_factor, spec.font_steps):
            els, warns = R.draw(spec, b.geom)
        self.assertEqual((len(points(lines_of(els, 0)[0])), warns, probs), (4, [], []))

    def test_vertical_side_alone_is_vh(self):
        t, pts, geom, warns, probs = self.drawn({"e": "hub -- t", "from_side": "bottom"})
        self.assertEqual((t.shape, t.one), ("VHV", "VH"))
        self.assertEqual(len(pts), 3, pts)
        self.assertAlmostEqual(pts[0][0], pts[1][0])                        # down out of the hub's bottom
        self.assertGreater(pts[0][1], geom.nodes["hub"].icon.y1)
        self.assertAlmostEqual(pts[1][1], pts[2][1])                        # across into t's right side
        self.assertGreater(pts[2][0], geom.nodes["t"].icon.x1)
        self.assertEqual((warns, probs), ([], []))

    def test_falls_back_to_vhv_when_the_vh_is_not_clean(self):
        """A node under the hub on t's row: the VH's vertical leg would end on it."""
        t, pts, geom, warns, probs = self.drawn({"e": "hub -- t", "from_side": "bottom"},
                                                self.NODES + [("block", "c2", "r2")])
        self.assertEqual((t.shape, t.one), ("VHV", "VH"))
        self.assertEqual(len(pts), 4, pts)
        self.assertAlmostEqual(pts[0][0], pts[1][0])
        self.assertAlmostEqual(pts[2][0], pts[3][0])                        # down into t's top
        self.assertLess(pts[3][1], geom.nodes["t"].icon.y0)
        self.assertEqual((warns, probs), ([], []))

    def test_horizontal_side_alone_is_hv(self):
        t, pts, geom, warns, probs = self.drawn({"e": "hub -- t", "from_side": "left"})
        self.assertEqual((t.shape, t.one), ("HVH", "HV"))
        self.assertEqual(len(pts), 3, pts)
        self.assertAlmostEqual(pts[0][1], pts[1][1])                        # out of the hub's left side
        self.assertLess(pts[0][0], geom.nodes["hub"].icon.x0)
        self.assertAlmostEqual(pts[1][0], pts[2][0])                        # down into t's top
        self.assertLess(pts[2][1], geom.nodes["t"].icon.y0)
        self.assertEqual((warns, probs), ([], []))

    def test_to_side_alone_mirrors(self):
        for side, one, n in (("right", "VH", 0), ("top", "HV", 1)):
            with self.subTest(to_side=side):
                t, pts, geom, warns, probs = self.drawn({"e": "hub -> t", "to_side": side})
                self.assertEqual(t.one, one)
                self.assertEqual(len(pts), 3, pts)
                self.assertAlmostEqual(pts[0][n], pts[1][n])
                self.assertEqual((warns, probs), ([], []))

    def test_spec_that_says_more_keeps_its_shape(self):
        for hint, shape, npts in (({"from_side": "bottom", "to_side": "top"}, "VHV", 4),
                                  ({"from_side": "left", "to_side": "right"}, "HVH", 4),
                                  ({"from_side": "bottom", "shape": "VHV"}, "VHV", 4),
                                  ({"from_side": "bottom", "bend_y": "gap"}, "VHV", 4),
                                  ({"from_side": "bottom", "to_side": "right"}, "VH", 3)):
            with self.subTest(hint=hint):
                t, pts, _, _, _ = self.drawn(dict({"e": "hub -- t"}, **hint))
                self.assertEqual((t.shape, t.one, len(pts)), (shape, None, npts))

    def test_pair_out_of_one_side_changes_together_or_not(self):
        """Two lines out of the hub's right side to the nodes above and below on one column:
        their HVs would meet on one line, so both keep the HVH pair (one shared bend)."""
        d = _grid_spec([{"id": c, "min_gap_before": 120} for c in ("c1", "c2")], ["r1", "r2", "r3"],
                       [("hub", "c1", "r2"), ("up", "c2", "r1"), ("dn", "c2", "r3")],
                       [{"e": "hub -- up", "from_side": "right"}, {"e": "hub -- dn", "from_side": "right"}])
        spec, b, probs = _one_bend_build(d)
        with font_context(spec.font_factor, spec.font_steps):
            els, warns = R.draw(spec, b.geom)
        topo = R._topology(spec)
        self.assertEqual([topo[n].one for n in (0, 1)], ["HV", "HV"])
        self.assertEqual(R.one_bend_groups(spec), [[0, 1]])
        up, dn = points(lines_of(els, 0)[0]), points(lines_of(els, 1)[0])
        self.assertEqual((len(up), len(dn)), (4, 4), (up, dn))
        self.assertAlmostEqual(up[1][0], dn[1][0])                          # one bend for the pair
        self.assertEqual((warns, probs), ([], []))

    def test_side_facing_away_or_taken_is_no_one_bend(self):
        t, _, _, _, _ = self.drawn({"e": "hub -- t", "from_side": "top"})   # t is below: an out-and-up
        self.assertIsNone(t.one)
        d = _grid_spec(["c1", "c2", "c3"], ["r1", "r2"], self.NODES + [("u", "c2", "r2")],
                       [{"e": "hub -- t", "from_side": "bottom"}, {"e": "u -> t"}])
        topo = R._topology(layout_spec.load(d))                             # u -> t straight into t's right
        self.assertEqual((topo[0].shape, topo[0].one), ("VHV", None))


class HubSymmetryReview(legacy_type.TestCase):
    """Codex review round 1 of hub-symmetry: each a drawing clean before rule 7."""

    def assert_no_worse(self, d, mode=None):
        old, old_probs = _one_build(d, mode, no_pairs=True)
        new, new_probs = _one_build(d, mode)
        self.assertEqual(old_probs, [], "the case must be clean before rule 7")
        self.assertEqual(new_probs, [], new.warnings)
        return new

    def test_pair_beside_a_hinted_line_on_its_side(self):
        """A hinted VH (from_offset 10) out of the hub's top shares the right line's leg at
        +10: the pair goes back as a whole instead of drawing LINE ON LINE."""
        d = _grid_spec("lmr", "abc", [("hub", "m", "c"), ("lft", "l", "a"), ("rgt", "r", "a"), ("oth", "r", "b")],
                       [{"e": "hub -> lft"}, {"e": "hub -> rgt"}, {"e": "hub -> oth", "shape": "VH", "from_offset": 10}])
        b = self.assert_no_worse(d)
        self.assertFalse([w for w in b.warnings if "instead of" in w], b.warnings)

    def test_two_lines_a_side_read_apart(self):
        """Two lines a side: the inner ports 12 apart turn on one row into collinear
        horizontals that read as one line; the pair goes back."""
        d = _grid_spec("lmr", "abc", [("hub", "m", "c"), ("lft", "l", "a"), ("lfb", "l", "b"), ("rgt", "r", "a"),
                                      ("rgb", "r", "b")], [{"e": f"hub -> {n}"} for n in ("lft", "lfb", "rgb", "rgt")])
        self.assert_no_worse(d)

    def test_pairs_checked_again_after_ports_move(self):
        """h's pair goes back (an xy node on its legs), which moves q -> h's port on h's
        side; q's pair is checked again and goes back whole, not one line of it."""
        d = _grid_spec([{"id": c, "min_gap_before": 180} for c in ("l", "m", "r", "far")],
                       [{"id": r, "min_gap_before": 180} for r in ("a", "b", "c")],
                       [("h", "m", "b"), ("q", "r", "c"), ("lft", "l", "a"), ("rgt", "r", "a"), ("far", "far", "b")],
                       [{"e": e} for e in ("h -> lft", "h -> rgt", "q -> h", "q -> far")])
        d["nodes"] += [dict(id=i, icon="service/Amazon-EC2", label=i, xy=[x, y])
                       for i, x, y in (("block1", "h.cx", "h.cy-80"), ("block2", "h.cx+70", "h.cy+31"))]
        import layout
        spec = layout_spec.load(d)
        b = layout.build(spec, [], {}, None, "x.layout.yaml")
        with font_context(spec.font_factor, spec.font_steps):
            els, warns = R.draw(spec, b.geom)
            with unittest.mock.patch.object(R, "_hub_pairs", lambda *a: None):
                plain, plain_warns = R.draw(spec, b.geom)
        # both pairs went back whole: the drawing the rules give without rule 7, not q -> h
        # alone as a fallback HV beside q -> far's VH
        self.assertEqual([points(lines_of(els, n)[0]) for n in range(4)],
                         [points(lines_of(plain, n)[0]) for n in range(4)])
        self.assertEqual(warns, plain_warns)
        self.assertFalse([w for w in warns if re.search(r"instead of (VH|HV)\b", w)], warns)

    def test_group_ends_below_get_their_leg(self):
        """Arrows into two VPC groups on the row below the hub: plan keeps each group's top
        below the hub's center and its row a leg below the hub's bottom port (where the line
        meets the group's side), so the pair draws clean in the first draft."""
        d = _grid_spec("lmr", "ab", [("hub", "m", "a"), ("lft", "l", "b"), ("rgt", "r", "b")],
                       [{"e": "hub -> gl"}, {"e": "hub -> gr"}],
                       [{"id": "gl", "type": "vpc", "label": "Left"}, {"id": "gr", "type": "vpc", "label": "Right"}])
        d["nodes"][1]["in"], d["nodes"][2]["in"] = "gl", "gr"
        b = self.assert_no_worse(d)
        self.assertEqual(b.warnings, [])

    def test_header_room_counts_the_port_split(self):
        """Three lines a side into one VPC below the hub: the outermost leg is 30px off the
        hub's center, and the header room counts it, so the pairs stay."""
        yaml, loader = layout_spec._yaml_loader()
        d = yaml.load(HUB_BOX.read_text(encoding="utf-8"), Loader=loader)
        d["groups"][2]["label"] = "W" * 11
        for i in range(2):
            d["rows"].append(f"bot{i}")
            for side, col in (("lft", "l"), ("rgt", "r")):
                d["nodes"].append(dict(d["nodes"][1], id=f"{side}{i}", at=[col, f"bot{i}"]))
                d["edges"].append({"e": f"hub -> {side}{i}"})
        spec = layout_spec.load(d)
        reqs = [r for r in R.plan(spec) if r.a == "group:shared.L" and r.b == "node:hub" and "header" in r.why
                and not r.soft]
        self.assertTrue(reqs)
        b, probs = _one_build(d)
        self.assertFalse([x for x in b.warnings if "instead of" in x], b.warnings)
        self.assertEqual(probs, [])

    def test_contested_line_goes_to_the_larger_eligible_pair(self):
        """A -> B could join A's pair above (4 candidates, 2 eligible) or B's below (3
        eligible): it goes to B's, the larger pair that can form."""
        d = _grid_spec([f"c{i}" for i in range(7)], ["r0", "r1", "r2"],
                       [("A", "c4", "r2"), ("B", "c2", "r0"), ("x1", "c6", "r0"), ("x2", "c5", "r1"), ("x3", "c6", "r1"),
                        ("z", "c3", "r1"), ("y1", "c0", "r1"), ("y3", "c1", "r2")],
                       [{"e": e} for e in ("A -> B", "A -> x1", "A -> x2", "A -> x3", "z -> x2", "x2 -> x3",
                                           "B -> y1", "B -> y3")])
        topo = R._topology(layout_spec.load(d))
        self.assertEqual(topo[0].sym, ("B", 1))
        self.assertEqual({topo[n].sym for n in (6, 7)}, {("B", 1)})
        self.assertIsNone(topo[1].sym)


class Reproduce(legacy_type.TestCase):
    """Coordinates traced in the current example goldens (±8)."""

    def near(self, got, want, msg, tol=8):
        self.assertLessEqual(abs(got - want), tol, f"{msg}: {got} vs {want}")

    def test_nfw_badges(self):
        spec, geom, d, boxes, els, warns = routed("nfw")
        b = badges_of(els)
        for n, x in ((3, 793), (4, 1077), (5, 1207)):
            self.near(b[n][0], x, f"nfw badge {n} x")
            self.near(b[n][1], 208, f"nfw badge {n} cy")

    def test_nfw_trunk_and_ports(self):
        spec, geom, d, boxes, els, warns = routed("nfw")
        first, second = points(lines_of(els, 8)[0]), points(lines_of(els, 9)[0])
        self.assertEqual(first[-1], (1332, 382))                 # one arrow on the IGW's center line
        self.near(first[1][0], 1284, "trunk x")
        self.assertEqual(second[-1], (first[1][0], 382))         # the AZ 2 line stops at the junction
        self.assertNotIn("marker-end", lines_of(els, 9)[0].attrs)
        spokes = [points(lines_of(els, n)[0])[-1][1] for n in (0, 1)]
        self.assertEqual(spokes, [374, 390])                     # ±8 into the TGW's left side

    def test_tgw_badges(self):
        spec, geom, d, boxes, els, warns = routed("tgw")
        with font_context(spec.font_factor, spec.font_steps):
            b = badges_of(els)
            for n, x in ((3, 1762.2), (4, 2250.7)):
                self.near(b[n][0], x, f"tgw badge {n} x")
            self.near(b[4][1], 364, "tgw badge 4 cy")
            golden = {}
            for group in d.root:
                if group.get("id", "").startswith("edge:") and group.get("id").endswith(":badge"):
                    circle, digit = group.find(NS + "circle"), group.find(NS + "text")
                    golden[int(digit.text)] = (float(circle.get("cx")), float(circle.get("cy")))
            self.assertEqual(set(b), set(golden))
            for n, (x, y) in golden.items():
                self.assertAlmostEqual(b[n][0], x, places=9)
                self.assertAlmostEqual(b[n][1], y, places=9)
            tops = sorted(points(lines_of(els, n)[0])[0][0] for n in (3, 4))
            self.assertEqual(tops, [1309.2, 1347.2])
            # Each protocol label and badge stays side by side above the scaled line.
            for n in (1, 2):
                label = next(e for e in els if e.owner == f"edge:{n}" and e.kind == "text"
                             and e.z == K.Z_EDGE_LABEL)
                self.assertEqual(label.attrs["y"], 404 - spec.const.label_above)
                self.assertEqual(b[n][1], 404 - K.BADGE_DY)
                self.assertLessEqual(b[n][0] + K.BADGE_R + 4,
                                     label.attrs["x"] - M.text_width(label.text, label.attrs["font-size"]) / 2)

    def test_nlb_mtls_trunk(self):
        spec, geom, d, boxes, els, warns = routed("nlb-mtls")
        trunk_xs = {p[0] for n in (3, 4) for p in points(lines_of(els, n)[0])[1:-1]}
        self.assertEqual(len(trunk_xs), 1)
        self.near(trunk_xs.pop(), 642, "nlb trunk x")

    def test_alb_outbound_labels(self):
        spec, geom, d, boxes, els, warns = routed("alb")
        for n, y in ((5, 334), (6, 634)):
            t = next(e for e in els if e.owner == f"edge:{n}" and e.kind == "text")
            self.assertEqual(t.text, "아웃바운드")
            self.near(t.attrs["x"], 553, "outbound label x")
            self.near(t.attrs["y"], y, "outbound label y")
        t = next(e for e in els if e.owner == "edge:7" and e.kind == "text")
        self.assertEqual((t.attrs.get("text-anchor", "start"), t.attrs["x"]), ("start", 986))  # 10 right of the vertical
        self.near(t.attrs["y"], 481, "replication label y")
        t = next(e for e in els if e.owner == "edge:0" and e.kind == "text")
        self.assertLess(t.attrs["x"] + M.text_width(t.text, 12) / 2, geom.groups["cloud"].rect.x0)  # outside the Cloud

    def test_route53_vh(self):
        spec, geom, d, boxes, els, warns = routed("alb")
        self.assertEqual(points(lines_of(els, 4)[0]), [(40, 449), (40, 112), (175, 112)])


class Checker(legacy_type.TestCase):
    """Groups + nodes + routed edges pass check_layout.py with no problem."""

    def test_examples_layout_ok(self):
        # These six shape fallbacks are already present in the scaled TGW golden.
        expected_warnings = {
            "tgw": [
                "edges[3] tgwa -- svcs: drew VH instead of VHV (re-solve may be needed)",
                "edges[4] tgwa -- prod: drew HVH instead of VHV (re-solve may be needed)",
                "edges[5] tgwa -- dev: drew HVH instead of VHV (re-solve may be needed)",
                "edges[6] tgwa -- test: drew HVH instead of VHV (re-solve may be needed)",
                "edges[9] tgwb -- dr: drew UHVH instead of V (re-solve may be needed)",
                "edges[10] tgwb -- ana: drew UHVH instead of V (re-solve may be needed)",
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name in NAMES:
                spec, geom, d, boxes, els, warns = routed(name)
                self.assertEqual(warns, expected_warnings.get(name, []), name)
                path = Path(tmp) / f"{name}.draft.svg"
                path.write_text(svg_of(spec, geom, d, boxes, els), encoding="utf-8")
                lines, _ = CL.run_file(str(path), False)     # in this process: the checker reads the same sizes
                self.assertEqual(lines[-1], "Layout OK", f"{name}:\n" + "\n".join(lines))

    def test_deterministic(self):
        spec, geom, d, boxes = load("nfw")
        a, b = R.draw(spec, geom), R.draw(spec, geom)
        self.assertEqual([(e.kind, e.attrs, e.text, e.z, e.owner) for e in a[0]],
                         [(e.kind, e.attrs, e.text, e.z, e.owner) for e in b[0]])

    def test_z_and_markers(self):
        spec, geom, d, boxes, els, warns = routed("nfw")
        zs = [e.z for e in els]
        self.assertEqual(zs, sorted(zs))
        two_way = lines_of(els, 4)[0].attrs
        self.assertEqual((two_way["marker-start"], two_way["marker-end"]), (K.MARKER_START_ATTR, K.MARKER_END_ATTR))
        spec, geom, d, boxes, els, warns = routed("alb")
        self.assertEqual(lines_of(els, 4)[0].attrs["stroke-dasharray"], K.DASH_DASHED)
        self.assertNotIn("marker-start", lines_of(els, 4)[0].attrs)


class Plan(legacy_type.TestCase):
    def value(self, geom, var, axis):
        if var == "origin":
            return 0.0
        kind, _, rest = var.partition(":")
        if kind == "node":
            n = geom.nodes[rest]
            return n.cx if axis == "x" else n.cy
        if kind in ("col", "row"):
            return geom.track(rest)
        gid, _, edge = rest.rpartition(".")
        return geom.groups[gid].rect.get({"L": "x0", "R": "x1", "T": "y0", "B": "y1"}[edge])

    def test_hard_requirements_hold_on_examples(self):
        for name in NAMES:
            spec, geom, d, boxes = load(name)
            with font_context(spec.font_factor, spec.font_steps):
                for r in R.plan(spec):
                    if r.soft:
                        continue
                    got = self.value(geom, r.b, r.axis) - self.value(geom, r.a, r.axis)
                    slack = 0.01
                    if r.why.startswith("label"):       # reserved at 0.6 em; the examples used 0.55 em
                        text = re.search(r"'(.*)'", r.why).group(1)
                        size = K.TEXT_PROTO.size
                        slack += M.layout_text_width(text, size) - M.text_width(text, size)
                    self.assertGreaterEqual(got + slack, r.d, f"{name}: {r}")

    def test_nfw_trunk_corridor(self):
        reqs = R.plan(layout_spec.load(spec_path("nfw")))
        corr = [r for r in reqs if r.owner == "edge:8" and r.b == "node:igw" and r.axis == "x"]
        self.assertEqual(sorted((r.soft, r.d) for r in corr), [(False, 60.0), (True, 104.0)])
        self.assertTrue(all(r.a == "group:az.1.R" for r in corr))

    def test_label_room_outside_cloud(self):
        reqs = R.plan(layout_spec.load(spec_path("alb")))
        lab = [r for r in reqs if r.owner == "edge:0" and r.why.startswith("label")]
        self.assertEqual([(r.a, r.b) for r in lab], [("node:users", "group:cloud.L"), ("node:users", "node:igw")])
        self.assertEqual(lab[0].d, 24 + 8 + M.layout_text_width("HTTPS :443", 12) + 8)
        # a verb (attachment type) has no outside-the-Cloud piece: tgw's sits in the Region
        reqs = R.plan(layout_spec.load(spec_path("tgw")))
        self.assertFalse([r for r in reqs if r.owner == "edge:2" and "outside" in r.why])


    def test_bend_gutter_past_the_source_labels(self):
        """A HVH that leaves a node sideways and drops past its label stack keeps the
        node's whole footprint (its widest line) a sibling gap from the next node on its
        row (bedrock-dx PC → Internet past 고객 라우터): the solver's line-by-line spacing
        would let the router's neighbour come closer than the vertical leg needs."""
        spec = layout_spec.load(SPECS / "bedrock-dx-reference-architecture.layout.yaml")
        gut = [r for r in R.plan(spec) if "bend gutter past" in r.why]
        self.assertEqual([(r.a, r.b, r.owner) for r in gut], [("node:pc", "node:rtr", "edge:0")])
        want = 16 + math.ceil(M.layout_text_width("CLAUDE_CODE_USE_BEDROCK=1", 12) / 2) + \
            math.ceil(M.layout_text_width("고객 라우터", 14) / 2)
        self.assertEqual(gut[0].d, want)
        self.assertFalse(gut[0].soft)
        # only the nearest sibling toward the other end: the leg drops before it
        ec2 = "service/Amazon-EC2"
        spec = layout_spec.load({
            "name": "gut", "cols": ["a", "b", "c", "d"], "rows": ["top", "bot"],
            "nodes": [{"id": "x", "icon": ec2, "label": "X", "sub": ["a long line under the source"], "at": ["a", "top"]},
                      {"id": "s1", "icon": ec2, "label": "S1", "at": ["b", "top"]},
                      {"id": "s2", "icon": ec2, "label": "S2", "at": ["c", "top"]},
                      {"id": "t", "icon": ec2, "label": "T", "at": ["d", "bot"]}],
            "edges": [{"e": "x -> t"}]})
        self.assertEqual(R.shapes(spec)[0], "HVH")
        gut = [(r.a, r.b) for r in R.plan(spec) if "bend gutter past" in r.why]
        self.assertEqual(gut, [("node:x", "node:s1")])
        # a VHV's labelled horizontal piece asks for its label run in a document only
        spec = layout_spec.load(spec_path("tgw"))
        run = [r for r in R.plan(spec) if r.why.startswith("label 'VPC attachment' run on the bend")]
        self.assertEqual([(r.a, r.b, r.soft) for r in run], [("node:svcs", "node:tgwa", True)])
        spec = layout_spec.load(SPECS / "slides/tgw-reference-architecture.layout.yaml")
        self.assertFalse([r for r in R.plan(spec) if "run on the bend" in r.why])

    def test_vhv_label_run_solved(self):
        """The document's soft VHV label run takes effect: svcs ↔ tgwa grows from the 112 the
        rest asks to the label + 8 each side past the split port, and the router sets "VPC
        attachment" on that horizontal piece with 8 to spare at both ends."""
        import layout_solve as LS
        spec = layout_spec.load(spec_path("tgw"))
        reqs = R.plan(spec)
        run = [r for r in reqs if r.why.startswith("label 'VPC attachment' run on the bend")]
        self.assertEqual(len(run), 1)
        pitch = lambda g: g.nodes["tgwa"].cx - g.nodes["svcs"].cx
        without = LS.solve(spec, [r for r in reqs if r not in run])
        geom = LS.solve(spec, reqs)
        self.assertLess(pitch(without), run[0].d)
        self.assertAlmostEqual(pitch(geom), run[0].d, places=6)
        n = run[0].owner.split(":")[1]
        els, _ = R.draw(spec, geom)
        pts = points(lines_of(els, int(n))[0])
        horiz = [(p, q) for p, q in zip(pts, pts[1:]) if abs(p[1] - q[1]) < 1e-6]
        self.assertEqual(len(horiz), 1)
        (x0, y), (x1, _) = horiz[0]
        x0, x1 = sorted((x0, x1))
        text = [e for e in els if e.owner == run[0].owner and e.kind == "text"]
        self.assertEqual([t.text for t in text], ["VPC attachment"])
        half = M.layout_text_width("VPC attachment", 12) / 2
        self.assertGreaterEqual(text[0].attrs["x"] - half - x0, K.LABEL_CLEAR - 1e-6)
        self.assertGreaterEqual(x1 - text[0].attrs["x"] - half, K.LABEL_CLEAR - 1e-6)
        self.assertLess(abs(text[0].attrs["y"] - y), 12)                 # on that piece, not beside a leg


class Synthetic(legacy_type.TestCase):
    """Candidate validation on a tiny hand-made geometry."""

    def setup(self, blocker=True):
        spec = M.Spec("t", cols=[M.Track("a", "col", 0), M.Track("m", "col", 1), M.Track("b", "col", 2)],
                      rows=[M.Track("r", "row", 0), M.Track("s", "row", 1)])
        spec.nodes = {"x": M.Node("x", "service/Amazon-EC2", "X", col="a", row="r"),
                      "y": M.Node("y", "service/Amazon-EC2", "Y", col="b", row="r")}
        if blocker:
            spec.nodes["z"] = M.Node("z", "service/Amazon-S3", "Z", col="m", row="r")
        spec.edges = [M.Edge(0, "x", "y", "->")]
        cols, rows = {"a": 100, "m": 300, "b": 500}, {"r": 200, "s": 400}
        nodes = {}
        for nid, n in spec.nodes.items():
            cx, cy = cols[n.col], rows[n.row]
            icon = M.Box(cx - 24, cy - 24, cx + 24, cy + 24)
            nodes[nid] = M.NodeGeom(nid, cx, cy, icon, [M.TextLine(n.label, cx, icon.y1 + 18, 14, K.INK, "", "middle")])
        geom = M.Geometry("document", 48, 700, 500, cols, rows, nodes=nodes)
        return spec, geom

    def test_straight_blocked_by_icon(self):
        spec, geom = self.setup()
        els, warns = R.draw(spec, geom)
        pts = points(lines_of(els, 0)[0])
        self.assertGreater(len(pts), 2)                          # not the straight line through Z
        for p, q in zip(pts, pts[1:]):
            for nid in geom.nodes:
                self.assertFalse(CL.seg_hits_box(p, q, geom.nodes[nid].icon.t()), (p, q, nid))
        self.assertTrue(any("instead of H" in w for w in warns))

    def test_straight_when_clear(self):
        spec, geom = self.setup(blocker=False)
        els, warns = R.draw(spec, geom)
        self.assertEqual(points(lines_of(els, 0)[0]), [(128, 200), (472, 200)])
        self.assertEqual(warns, [])

    def test_skip_takes_next_candidate(self):
        spec, geom = self.setup()
        a = points(lines_of(R.draw(spec, geom)[0], 0)[0])
        b = points(lines_of(R.draw(spec, geom, skip={0: 1})[0], 0)[0])
        self.assertNotEqual(a, b)

    def test_refused_shape_says_why(self):
        """A requested shape the router cannot draw clean is replaced, and the warning says
        it was the spec's own request, what blocked it and the bend that would work."""
        spec, geom = self.setup(blocker=False)
        spec.nodes["y"].row = "s"
        geom.nodes["y"] = M.NodeGeom("y", 500, 400, M.Box(476, 376, 524, 424),
                                     [M.TextLine("Y", 500, 442, 14, K.INK, "", "middle")])
        spec.nodes["z"] = M.Node("z", "service/Amazon-S3", "Z", xy=(300.0, 320.0))
        geom.nodes["z"] = M.NodeGeom("z", 300, 320, M.Box(276, 296, 324, 344),
                                     [M.TextLine("Z", 300, 362, 14, K.INK, "", "middle")])
        spec.edges = [M.Edge(0, "x", "y", "--", src="edges[0]", shape="VHV", bend_y=M.Expr("num", offset=320))]
        els, warns = R.draw(spec, geom)
        w = [m for m in warns if "refusing the requested shape: VHV" in m]
        self.assertEqual(len(w), 1, warns)
        self.assertIn("bend_y 320 = 320: LINE OVER ICON of Z", w[0])      # by its label (display name)
        self.assertIn("try bend_y: 293 (320 now), the nearest clear value", w[0])
        self.assertRegex(w[0], r"try bend_y: \d+")
        self.assertRegex(w[0], r"^edges\[0\][^:]*: drew \S+ instead of VHV")    # layout.py's feedback still reads it
        # the bend it suggests draws the VHV clean
        v = float(re.search(r"try bend_y: (\d+(?:\.\d+)?)", w[0]).group(1))
        spec.edges[0].bend_y = M.Expr("num", offset=v)
        els, warns = R.draw(spec, geom)
        self.assertEqual(warns, [])
        self.assertEqual(len(points(lines_of(els, 0)[0])), 4)

    def test_refused_shape_without_a_hint(self):
        """No bend hint: the warning names what blocks every bend of the shape and asks for a
        wider gap instead of a bend value."""
        spec, geom = self.setup(blocker=False)
        spec.nodes["y"].row = "s"
        geom.nodes["y"] = M.NodeGeom("y", 500, 400, M.Box(476, 376, 524, 424),
                                     [M.TextLine("Y", 500, 442, 14, K.INK, "", "middle")])
        for i, cy in enumerate((262, 334)):            # two icons with wide labels fill the gutter
            nid = f"z{i}"
            spec.nodes[nid] = M.Node(nid, "service/Amazon-S3", "Z", xy=(300.0, float(cy)))
            geom.nodes[nid] = M.NodeGeom(nid, 300, cy, M.Box(276, cy - 24, 324, cy + 24),
                                         [M.TextLine("a wide label for z", 300, cy + 42, 14, K.INK, "", "middle")])
        spec.edges = [M.Edge(0, "x", "y", "--", src="edges[0]", shape="VHV")]
        warns = R.draw(spec, geom)[1]
        w = [m for m in warns if "refusing the requested shape: VHV" in m]
        self.assertEqual(len(w), 1, warns)
        self.assertRegex(w[0], r"^edges\[0\][^:]*: drew \S+ instead of VHV, refusing the requested shape: VHV — "
                               r"LINE OVER (ICON|TEXT)")
        self.assertNotIn("bend_y", w[0])
        self.assertIn("try widen the gap between the ends (min_gap_before / pad) so a VHV has a clean bend", w[0])

    def test_refused_shape_that_cannot_fit(self):
        """Ends too close for the shape's bend (no candidate of it at all): the warning says
        none fits; with from_side / to_side the request is named as such."""
        spec, geom = self.setup(blocker=False)
        spec.nodes["y"].row = "s"
        geom.nodes["y"] = M.NodeGeom("y", 500, 288, M.Box(476, 264, 524, 312),
                                     [M.TextLine("Y", 500, 330, 14, K.INK, "", "middle")])
        for kw, asked in (({"shape": "VHV"}, "shape: VHV"),
                          ({"from_side": "bottom", "to_side": "top"}, "from_side / to_side → VHV")):
            with self.subTest(asked=asked):
                spec.edges = [M.Edge(0, "x", "y", "--", src="edges[0]", **kw)]
                warns = R.draw(spec, geom)[1]
                w = [m for m in warns if "refusing" in m]
                self.assertEqual(len(w), 1, warns)
                self.assertIn(f"refusing the requested {asked} — no VHV fits between the two ends "
                              f"(no free stretch for its bend); try widen the gap", w[0])

    def test_bend_avoids_label(self):
        """HVH: the vertical leg keeps out of a label standing in the gutter."""
        spec, geom = self.setup(blocker=False)
        spec.nodes["y"].row = "s"
        geom.nodes["y"] = M.NodeGeom("y", 500, 400, M.Box(476, 376, 524, 424), [M.TextLine("Y", 500, 442, 14, K.INK, "", "middle")])
        geom.nodes["w"] = M.NodeGeom("w", 380, 300, M.Box(356, 276, 404, 324),
                                     [M.TextLine("a wide label here", 380, 342, 14, K.INK, "", "middle")])
        spec.nodes["w"] = M.Node("w", "service/Amazon-S3", "a wide label here", col="m", row="r", xy=(380, 300))
        els, warns = R.draw(spec, geom)
        pts = points(lines_of(els, 0)[0])
        self.assertEqual(R.shapes(spec)[0], "HVH")
        x = pts[1][0]
        lab = geom.nodes["w"].lines[0].box()
        self.assertFalse(lab.x0 - 4 < x < lab.x1 + 4 or 352 < x < 408, x)
        self.assertEqual(warns, [])

    def test_same_side_hvh_out_and_back(self):
        """HVH right → right between two nodes of one column, no bend_x: the line goes out
        of both right sides and back, its leg clear of the wide label and HUG_CLEAR inside
        the box holding both ends (not a U round the other side)."""
        spec, geom = self.setup(blocker=False)
        spec.groups = {"sn": M.Group("sn", "private", label=None, nodes=["x", "y"])}
        spec.nodes["x"].parent = spec.nodes["y"].parent = "sn"
        spec.nodes["x"].label = "a very wide label"
        spec.nodes["y"].col, spec.nodes["y"].row = "a", "s"
        geom.groups = {"sn": M.GroupGeom("sn", M.Box(40, 150, 220, 470))}
        geom.nodes["x"].lines = [M.TextLine("a very wide label", 100, 242, 14, K.INK, "", "middle")]
        geom.nodes["y"] = M.NodeGeom("y", 100, 400, M.Box(76, 376, 124, 424),
                                     [M.TextLine("Y", 100, 442, 14, K.INK, "", "middle")])
        spec.edges = [M.Edge(0, "x", "y", "->", shape="HVH", from_side="right", to_side="right")]
        els, warns = R.draw(spec, geom)
        pts = points(lines_of(els, 0)[0])
        self.assertEqual(len(pts), 4, pts)
        port = 124 + K.END_GAP
        self.assertEqual((pts[0], pts[-1]), ((port, 200), (port, 400)))
        bend = pts[1][0]
        self.assertEqual(pts[2][0], bend)
        self.assertGreaterEqual(bend, port + K.MIN_ARROW)
        self.assertGreaterEqual(bend, geom.nodes["x"].lines[0].box(conservative=True).x1 + 4)
        self.assertLessEqual(bend, 220 - K.HUG_CLEAR)
        self.assertFalse(any("instead of" in w for w in warns), warns)
        # a box edge 196: the leg still fits past the label, HUG_CLEAR off the border
        geom.groups["sn"] = M.GroupGeom("sn", M.Box(40, 150, 196, 470))
        pts = points(lines_of(R.draw(spec, geom)[0], 0)[0])
        self.assertEqual(pts[1][0], bend)
        self.assertLessEqual(bend, 196 - K.HUG_CLEAR)
        # 180: no spot past the label 12 inside the border, so no out-and-back is drawn
        # (not one hugging the border or crossing the label); the warning says which pad
        # gives the leg room, not "widen the gap between the ends"
        geom.groups["sn"] = M.GroupGeom("sn", M.Box(40, 150, 180, 470))
        els, warns = R.draw(spec, geom)
        pts = points(lines_of(els, 0)[0])
        self.assertTrue(all(p[0] <= 180 - K.HUG_CLEAR for p in pts), pts)
        self.assertNotEqual(len(pts), 4, pts)
        w, = [w for w in warns if "instead of HVH" in w]
        self.assertIn("no room right of both ends inside sn", w)
        self.assertIn("give sn pad_right", w)
        self.assertNotIn("between the ends", w)

    def test_same_side_needs_a_side_along_the_shape(self):
        """An out-and-back only on a side the shape's end pieces leave along: HVH top / top
        is no out-and-back (the loader rejects it; a Spec built by hand gets the plain HVH
        search, no horizontal piece off a top port)."""
        spec, _ = self.setup(blocker=False)
        spec.nodes["y"].col, spec.nodes["y"].row = "a", "s"
        spec.edges = [M.Edge(0, "x", "y", "->", shape="HVH", from_side="top", to_side="top")]
        self.assertFalse(R._same_side("HVH", "top", "top"))
        self.assertFalse(R._same_side("VHV", "left", "left"))
        self.assertTrue(R._same_side("VHV", "bottom", "bottom"))
        self.assertEqual([r for r in R.plan(spec) if "out-and-back" in r.why], [])

    def test_same_side_needs_ends_apart_along_the_leg(self):
        """A HVH right / right whose ends share a row (VHV top / top sharing a column) has no
        leg to run out and back: no out-and-back, no room for one in plan(), and a Spec built
        by hand (the loader rejects it: same_side_problems) gets no 'move the ends off the
        canvas right edge' hint for a leg that cannot exist."""
        self.assertFalse(R._same_side("HVH", "right", "right", 0))
        self.assertFalse(R._same_side("VHV", "top", "top", 0))
        self.assertTrue(R._same_side("HVH", "right", "right", 1))
        self.assertTrue(R._same_side("VHV", "top", "top", -1))
        self.assertTrue(R._same_side("HVH", "right", "right", None))      # position unknown: as before
        spec, geom = self.setup(blocker=False)
        spec.edges = [M.Edge(0, "x", "y", "->", shape="HVH", from_side="right", to_side="right", src="edges[0]")]
        self.assertEqual([r for r in R.plan(spec) if "out-and-back" in r.why], [])
        (where, msg), = R.same_side_problems(spec)
        self.assertEqual(where, "edges[0] x -> y")
        self.assertIn("needs ends on different rows, but x and y share a row", msg)
        _, warns = R.draw(spec, geom)
        self.assertFalse([w for w in warns if "off the canvas" in w or "pad_right" in w], warns)
        # on different rows: an out-and-back, and nothing for the loader to report
        spec.nodes["y"].col, spec.nodes["y"].row = "a", "s"
        self.assertEqual(R.same_side_problems(spec), [])
        self.assertTrue([r for r in R.plan(spec) if "out-and-back" in r.why])



class Lanes(legacy_type.TestCase):
    """Instances of one `.*` line whose legs would share a bend run in lanes of their own
    (review: EC2 ×2 → a bottom-aligned flow-column CloudWatch, both legs on x=462 for
    272px); a `trunk: true` line still merges on one leg."""

    def setup(self, **edge):
        spec = M.Spec("t", cols=[M.Track("a", "col", 0), M.Track("b", "col", 1)],
                      rows=[M.Track("r", "row", 0), M.Track("s", "row", 1), M.Track("t", "row", 2)])
        spec.nodes = {"x1": M.Node("x1", "service/Amazon-EC2", "X1", col="a", row="r"),
                      "x2": M.Node("x2", "service/Amazon-EC2", "X2", col="a", row="s"),
                      "y": M.Node("y", "service/Amazon-CloudWatch", "Y", col="b", row="t")}
        spec.edges = [M.Edge(0, "x1", "y", "..>", line=0, k=0, src="edges[0]", **edge),
                      M.Edge(1, "x2", "y", "..>", line=0, k=1, src="edges[0]", **edge)]
        cols, rows = {"a": 100, "b": 400}, {"r": 100, "s": 250, "t": 400}
        nodes = {}
        for nid, n in spec.nodes.items():
            cx, cy = cols[n.col], rows[n.row]
            icon = M.Box(cx - 24, cy - 24, cx + 24, cy + 24)
            nodes[nid] = M.NodeGeom(nid, cx, cy, icon, [M.TextLine(n.label, cx, icon.y1 + 18, 14, K.INK, "", "middle")])
        return spec, M.Geometry("document", 48, 520, 500, cols, rows, nodes=nodes)

    def legs(self, els):
        return [points(lines_of(els, n)[0]) for n in (0, 1)]

    def test_each_instance_its_own_lane(self):
        spec, geom = self.setup()
        self.assertEqual(R.shapes(spec), {0: "HVH", 1: "HVH"})
        els, warns = R.draw(spec, geom)
        a, b = self.legs(els)
        self.assertEqual(len(a), 4)
        self.assertEqual(len(b), 4)
        self.assertEqual(abs(a[1][0] - b[1][0]), R.LANE_PITCH, (a, b))
        # ordered so they don't cross: the upper source's leg runs outside (nearer the target)
        self.assertGreater(a[1][0], b[1][0])
        self.assertEqual(R._crossings([a, b]), 0)
        self.assertFalse([w for w in warns if "instead of" in w], warns)
        root = ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 500">'
                             + "".join(f'<polyline points="{" ".join(f"{x:g},{y:g}" for x, y in p)}" fill="none" '
                                       'stroke="#232F3E"/>' for p in (a, b)) + "</svg>")
        self.assertEqual([i for i in CL.run_checks(root) if i.kind == "LINE ON LINE"], [])

    def test_trunk_instances_merge(self):
        spec, geom = self.setup(trunk=True)
        a, b = self.legs(R.draw(spec, geom)[0])
        self.assertEqual(a[1][0], b[1][0])                  # one leg: the follower stops on it
        self.assertEqual(b[-1], (a[1][0], a[-1][1]))

    def test_plan_reserves_the_lanes(self):
        spec, _ = self.setup()
        self.assertEqual(R.lane_counts(spec), {0: 2, 1: 2})
        with_lanes = {r.why: r.d for r in R.plan(spec) if "bend gutter" in r.why and not r.soft}
        with unittest.mock.patch.object(R, "lane_counts", return_value={}):
            without = {r.why: r.d for r in R.plan(spec) if "bend gutter" in r.why and not r.soft}
        self.assertEqual(sorted(with_lanes), sorted(without))
        for why, d in with_lanes.items():
            self.assertEqual(d, without[why] + R.LANE_PITCH, why)
        spec.edges = [M.Edge(e.n, e.a, e.b, e.op, line=e.line, k=e.k, trunk=True) for e in spec.edges]
        self.assertEqual(R.lane_counts(spec), {})

    def test_fan_to_both_sides_shares_its_bend(self):
        """One source to targets above and below: the legs meet only at the source, one bend."""
        spec, geom = self.setup()
        spec.edges = [M.Edge(0, "x2", "x1", "->", line=0, k=0), M.Edge(1, "x2", "y", "->", line=0, k=1)]
        spec.nodes["x1"].col = "b"
        geom.nodes["x1"] = M.NodeGeom("x1", 400, 100, M.Box(376, 76, 424, 124),
                                      [M.TextLine("X1", 400, 142, 14, K.INK, "", "middle")])
        self.assertEqual(R.lane_counts(spec), {})
        a, b = self.legs(R.draw(spec, geom)[0])
        self.assertEqual(a[1][0], b[1][0])


class DetourPorts(legacy_type.TestCase):
    """A detour (U) or alternative shape ending on a side another edge's chosen shape uses
    takes a port of its own there, not the center (review: alb -> ec2.2's UHVH came back
    into EC2's right side at (382,426), the point ec2.2 ..> cw leaves from, 48px on top of
    it: the solid line read as carrying on as the dashed one)."""

    def setup(self):
        spec = M.Spec("t", cols=[M.Track("a", "col", 0), M.Track("m", "col", 1), M.Track("b", "col", 2),
                                 M.Track("c", "col", 3)],
                      rows=[M.Track("r", "row", 0)])
        spec.nodes = {i: M.Node(i, "service/Amazon-EC2", i.upper(), col=c, row="r")
                      for i, c in (("x", "a"), ("z", "m"), ("y", "b"), ("w", "c"))}
        spec.edges = [M.Edge(0, "x", "y", "->", line=0), M.Edge(1, "y", "w", "..>", line=1)]
        cols, rows = {"a": 100, "m": 300, "b": 500, "c": 700}, {"r": 200}
        nodes = {}
        for nid, n in spec.nodes.items():
            cx, cy = cols[n.col], rows[n.row]
            icon = M.Box(cx - 24, cy - 24, cx + 24, cy + 24)
            nodes[nid] = M.NodeGeom(nid, cx, cy, icon, [M.TextLine(n.label, cx, icon.y1 + 18, 14, K.INK, "", "middle")])
        geom = M.Geometry("document", 48, 800, 400, cols, rows, nodes=nodes)
        ctx = R._Ctx(spec, geom)
        topo = R._topology(spec)
        xs = {e.n: R._Edge(ctx, e, topo[e.n]) for e in spec.edges}
        ports = R._assign_ports(ctx, xs)
        ctx.side_use = R._side_use(xs, ports)
        return ctx, xs, ports

    def test_u_end_beside_the_next_flows_port(self):
        ctx, xs, ports = self.setup()
        x = xs[0]
        self.assertEqual(ctx.side_use[("y", "right")], [(1, "a", 0.0, 1, False)])
        us = {}
        for shape, pa, pb, bend in R._detours(ctx, x, ports):
            us.setdefault((shape, pb[0] > 524), (pa, pb))
        pa, pb = us[("UHVH", True)]                     # right / right: into y's right side
        self.assertEqual(pb, (528, 200 - K.PORT_PITCH))  # y → w leaves from (528, 200)
        pa, pb = us[("UHVH", False)]                    # left / left: y's left is x → y's own side
        self.assertEqual(pb[1], 200)
        self.assertTrue(R._u_taken(ctx, x, "UHVH", (128, 200), (528, 188)))
        self.assertFalse(R._u_taken(ctx, x, "UVHV", (100, 172), (500, 172)))

    def test_drawn_detour_never_lands_on_the_next_flows_start(self):
        """Every candidate x → y has: none ends where y → w starts."""
        ctx, xs, ports = self.setup()
        for shape, pa, pb, bend in R._candidates(ctx, xs[0], ports):
            self.assertNotEqual(pb, (528, 200), shape)

    def test_side_offset_falls_back_inside_the_icon(self):
        ctx, xs, ports = self.setup()
        ctx.side_use[("y", "right")] = [(1, "a", -12.0, 1, False), (2, "a", 12.0, 2, False)]
        self.assertEqual(R._end_off(ctx, xs[0], "b", "right", ports), 0.0)    # ±24 is off the icon
        ctx.side_use[("y", "right")] = [(1, "a", -8.0, 1, False)]
        self.assertEqual(R._end_off(ctx, xs[0], "b", "right", ports), -20.0)
        ctx.side_use[("y", "right")] = [(1, "a", -16.0, 1, False)]
        self.assertEqual(R._end_off(ctx, xs[0], "b", "right", ports), -4.0)

    def test_drawn_fallbacks_count_and_trunk_mates_do_not(self):
        """A port a route already drew on a side its chosen shape does not use (drawn_use)
        is taken like a planned one; the instances of x's own trunk line share it."""
        ctx, xs, ports = self.setup()
        x = xs[0]
        ctx.drawn_use[("y", "top")] = [(5, "a", 0.0, 5, False)]
        self.assertEqual(R._side_taken(ctx, x, "b", "top"), [0.0])
        self.assertNotEqual(R._end_off(ctx, x, "b", "top", ports), 0.0)
        x.e.trunk = True
        ctx.drawn_use[("y", "top")] = [(5, "a", 0.0, x.e.line, True)]
        self.assertEqual(R._side_taken(ctx, x, "b", "top"), [])
        self.assertEqual(R._end_off(ctx, x, "b", "top", ports), 0.0)

    def test_crowded_side_finds_a_free_spot(self):
        """A line onto a crowded side: a spot a pitch clear of every taken port, else the spot
        farthest from all of them (the fourth onto a 48px side after 0 and ±12, ±24 off the
        icon: its end toward the other end, -20), never a taken one while another exists."""
        ctx, xs, ports = self.setup()
        ctx.drawn_use[("y", "top")] = [(5, "a", 0.0, 5, False), (6, "a", 12.0, 6, False), (7, "a", -12.0, 7, False)]
        self.assertEqual(R._end_off(ctx, xs[0], "b", "top", ports), -20.0)     # toward x (left)
        # a pitch clear of every port: the center between ±12 ...
        ctx.drawn_use[("y", "top")] = [(6, "a", 12.0, 6, False), (7, "a", -12.0, 7, False)]
        self.assertEqual(R._end_off(ctx, xs[0], "b", "top", ports), 0.0)
        # ... or, packed tighter than a pitch, the widest gap, never a taken port
        taken = [float(v) for v in range(-18, 19, 3)]
        ctx.drawn_use[("y", "top")] = [(10 + i, "a", o, 10 + i, False) for i, o in enumerate(taken)]
        v = R._end_off(ctx, xs[0], "b", "top", ports)
        self.assertEqual(v, -20.0)
        ctx.drawn_use[("y", "top")] = [(10 + i, "a", o, 10 + i, False)
                                       for i, o in enumerate([-20.0, -16.0, -8.0, 0.0, 8.0, 16.0, 20.0])]
        v = R._end_off(ctx, xs[0], "b", "top", ports)
        self.assertEqual(v, -4.0)                       # gaps of 8: the middle nearest the center, toward x
        g = ctx.geom.nodes["y"]                         # an icon of 8.5: half 0.25, its center taken
        xs[0].B.box = M.Box(g.cx - 4.25, g.cy - 4.25, g.cx + 4.25, g.cy + 4.25)
        ctx.drawn_use[("y", "top")] = [(5, "a", 0.0, 5, False)]
        self.assertEqual(R._end_off(ctx, xs[0], "b", "top", ports), -0.25)
        xs[0].B.box = M.Box(g.cx - 2, g.cy - 2, g.cx + 2, g.cy + 2)        # half < 0: the center only
        self.assertEqual(R._end_off(ctx, xs[0], "b", "top", ports), 0.0)

    def test_both_ends_of_the_row_are_offered(self):
        """A side with one taken port offers a pitch past it toward the other end first, then
        on the far side (draw() takes the one whose leg crosses no line drawn there)."""
        ctx, xs, ports = self.setup()
        ctx.drawn_use[("y", "top")] = [(5, "a", 0.0, 5, False)]
        self.assertEqual(R._end_offs(ctx, xs[0], "b", "top", ports), [-12.0, 12.0])     # x is left of y
        ctx.drawn_use[("y", "top")] = [(5, "a", 0.0, 5, False), (6, "a", -12.0, 6, False)]
        self.assertEqual(R._end_offs(ctx, xs[0], "b", "top", ports), [12.0])            # -24 is off the icon

    def test_no_room_for_a_port_of_its_own(self):
        """An end on a side another line takes, less than a pitch from its port: unclean
        (no room), at a pitch or more: clean."""
        ctx, xs, ports = self.setup()
        x = xs[0]
        ctx.drawn_use[("y", "top")] = [(5, "a", -12.0, 5, False)]
        self.assertEqual(R._crowded(ctx, x, [(128, 200), (480, 200), (480, 172)]),
                         ["no room for a port of its own on y top (8px from another line's)"])
        self.assertEqual(R._crowded(ctx, x, [(128, 200), (500, 200), (500, 172)]), [])

    def test_conflicts(self):
        """Misread against a drawn line: a piece on one line with another flow's two port
        pitches apart or less, or a crossing with a line sharing an end; the same flow, a
        line farther along, or a crossing with an unrelated line are not."""
        ctx, xs, ports = self.setup()
        x = xs[0]                                       # x -> y, flow "0.0"
        pts = [(500, 228), (500, 260), (300, 260)]
        self.assertEqual(R._conflicts(x, pts, [("1.0", [(512, 228), (512, 260), (700, 260)], ("y", "w"))]), 1)
        self.assertEqual(R._conflicts(x, pts, [("1.0", [(524, 228), (524, 260), (700, 260)], ("y", "w"))]), 1)
        self.assertEqual(R._conflicts(x, pts, [("1.0", [(530, 228), (530, 260), (700, 260)], ("y", "w"))]), 0)
        self.assertEqual(R._conflicts(x, pts, [("0.0", [(512, 228), (512, 260), (700, 260)], ("y", "w"))]), 0)
        across = [(400, 240), (400, 300)]
        self.assertEqual(R._conflicts(x, pts, [("1.0", across, ("y", "w"))]), 1)
        self.assertEqual(R._conflicts(x, pts, [("1.0", across, ("z", "w"))]), 0)


class GroupPorts(legacy_type.TestCase):
    """Lines meeting one side of a group at one point get a point each (review rr-port gm4:
    a -> vpc and b -> vpc, from above and below, both into the VPC's row center)."""

    def setup(self, offset=None, third=False):
        spec = M.Spec("t", cols=[M.Track("a", "col", 0), M.Track("v", "col", 1)],
                      rows=[M.Track("r1", "row", 0), M.Track("r2", "row", 1), M.Track("r3", "row", 2)])
        spec.groups = {"vpc": M.Group("vpc", "vpc", label="VPC", cols=("v", "v"), rows=("r2", "r2"))}
        spec.nodes = {i: M.Node(i, "service/Amazon-EC2", i.upper(), col="a", row=r)
                      for i, r in (("p", "r1"), ("q", "r3"), ("s", "r2"))[:3 if third else 2]}
        spec.edges = [M.Edge(0, "p", "vpc", "->", line=0, b_kind="group"),
                      M.Edge(1, "q", "vpc", "->", line=1, b_kind="group", to_offset=offset)]
        if third:
            spec.edges.append(M.Edge(2, "s", "vpc", "->", line=2, b_kind="group"))
        cols, rows = {"a": 100, "v": 400}, {"r1": 100, "r2": 200, "r3": 300}
        nodes = {}
        for nid, n in spec.nodes.items():
            cx, cy = cols[n.col], rows[n.row]
            icon = M.Box(cx - 24, cy - 24, cx + 24, cy + 24)
            nodes[nid] = M.NodeGeom(nid, cx, cy, icon, [M.TextLine(n.label, cx, icon.y1 + 18, 14, K.INK, "", "middle")])
        geom = M.Geometry("document", 48, 600, 400, cols, rows, nodes=nodes,
                          groups={"vpc": M.GroupGeom("vpc", M.Box(340, 150, 460, 250))})
        ctx = R._Ctx(spec, geom)
        topo = R._topology(spec)
        xs = {e.n: R._Edge(ctx, e, topo[e.n]) for e in spec.edges}
        return ctx, xs

    def test_two_into_one_point_split(self):
        ctx, xs = self.setup()
        ports = R._assign_ports(ctx, xs)
        self.assertEqual((ports[(0, "b")], ports[(1, "b")]), (-K.PORT_SIDE, K.PORT_SIDE))   # p above: on top

    def test_offset_keeps_its_point_and_a_straight_line_its_spot(self):
        ctx, xs = self.setup(offset=12)
        self.assertNotIn((0, "b"), R._assign_ports(ctx, xs))       # alone at the center now
        ctx, xs = self.setup(third=True)                            # s faces the side: straight
        ports = R._assign_ports(ctx, xs)
        self.assertEqual((ports[(0, "b")], ports[(1, "b")], ports[(2, "b")]),
                         (-K.PORT_PITCH, K.PORT_PITCH, 0.0))

    def tie(self, flip):
        """p (col a) -> vpc and vpc -> s (col m, nearer the VPC), both on row r1: their
        other ends tie on the VPC's left side."""
        spec = M.Spec("t", cols=[M.Track("a", "col", 0), M.Track("m", "col", 1), M.Track("v", "col", 2)],
                      rows=[M.Track("r1", "row", 0), M.Track("r2", "row", 1)])
        spec.groups = {"vpc": M.Group("vpc", "vpc", label="VPC", cols=("v", "v"), rows=("r2", "r2"))}
        spec.nodes = {i: M.Node(i, "service/Amazon-EC2", i.upper(), col=c, row="r1")
                      for i, c in (("p", "a"), ("s", "m"))}
        edges = [M.Edge(0, "p", "vpc", "->", line=0, b_kind="group"),
                 M.Edge(1, "vpc", "s", "->", line=1, a_kind="group")]
        spec.edges = [replace(e, n=k, line=k) for k, e in enumerate(edges[::-1] if flip else edges)]
        cols, rows = {"a": 100, "m": 250, "v": 400}, {"r1": 100, "r2": 200}
        nodes = {}
        for nid, n in spec.nodes.items():
            cx, cy = cols[n.col], rows[n.row]
            icon = M.Box(cx - 24, cy - 24, cx + 24, cy + 24)
            nodes[nid] = M.NodeGeom(nid, cx, cy, icon, [M.TextLine(n.label, cx, icon.y1 + 18, 14, K.INK, "", "middle")])
        geom = M.Geometry("document", 48, 600, 400, cols, rows, nodes=nodes,
                          groups={"vpc": M.GroupGeom("vpc", M.Box(340, 150, 460, 250))})
        ctx = R._Ctx(spec, geom)
        topo = R._topology(spec)
        xs = {e.n: R._Edge(ctx, e, topo[e.n]) for e in spec.edges}
        return ctx, xs

    def test_a_tie_puts_the_nearer_end_outside(self):
        """Review rr-port2 g1: on a tie the edge order decided and p's last run crossed
        s's leg beside the border; the nearer other end (s) takes the port toward the side
        both come from (above), in either edge order."""
        for flip in (False, True):
            with self.subTest(flip=flip):
                ctx, xs = self.tie(flip)
                ports = R._assign_ports(ctx, xs)
                at = {("p" if x.e.a == "p" else "s"): ports[(n, "b" if x.e.a == "p" else "a")] for n, x in xs.items()}
                self.assertEqual(at, {"s": -K.PORT_SIDE, "p": K.PORT_SIDE})
                runs = []
                for n, x in xs.items():
                    pa, pb = x.ends(x.t.shape, ports.get((n, "a"), 0.0), ports.get((n, "b"), 0.0))
                    runs.append(R._path(x.t.shape, pa, pb, (R._bends(ctx, x, x.t.shape, pa, pb) or [None])[0]))
                self.assertEqual(R._crossings(runs), 0, runs)

    def test_fewest_crossings_order_wins(self):
        """A non-tied order whose estimated routes cross loses to one that does not: s's
        row a little lower than p's (toward order: p above) still puts s outside."""
        ctx, xs = self.tie(False)
        n = ctx.geom.nodes["s"]
        ctx.geom.nodes["s"] = M.NodeGeom("s", n.cx, n.cy + 4, M.Box(n.icon.x0, n.icon.y0 + 4, n.icon.x1, n.icon.y1 + 4),
                                         n.lines)
        xs = {k: R._Edge(ctx, x.e, x.t) for k, x in xs.items()}
        ports = R._assign_ports(ctx, xs)
        self.assertEqual((ports[(0, "b")], ports[(1, "a")]), (K.PORT_SIDE, -K.PORT_SIDE))


class StaticSegmentCacheTests(legacy_type.TestCase):
    def test_repeated_segments_keep_path_and_arrow_diagnostics(self):
        spec = M.Spec("segment-cache")
        geom = M.Geometry("document", 48, 400, 200, {}, {},
                          nodes={"n": M.NodeGeom("n", 100, 100, M.Box(76, 76, 124, 124), [])})
        ctx = R._Ctx(spec, geom)
        points = [(50, 100), (150, 100)]
        with unittest.mock.patch.object(CL, "seg_hits_box", wraps=CL.seg_hits_box) as hits:
            original = R._line_problems(ctx, points, False, False)
            self.assertTrue(any(p.startswith("LINE OVER ICON") for p in original))
            checked = hits.call_count
            self.assertEqual(R._line_problems(ctx, points, True, True), original)
            self.assertEqual(hits.call_count, checked)
        # Only static segment defects are cached; arrow and path checks are per route.
        short = [(0, 0), (1, 0)]
        self.assertEqual(R._line_problems(ctx, [(150, 100), (200, 100)], False, False), [])
        self.assertEqual(R._line_problems(ctx, short, False, False), [])
        self.assertIn("SHORT ARROW (end)", R._line_problems(ctx, short, False, True))
        self.assertIn("doubles back", R._line_problems(ctx, [(0, 0), (20, 0), (1, 0)], False, False))
        # A different solved drawing owns a separate obstacle cache.
        empty = R._Ctx(spec, M.Geometry("document", 48, 400, 200, {}, {}))
        self.assertEqual(R._line_problems(empty, points, False, False), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
