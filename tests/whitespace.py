#!/usr/bin/env python3
"""How much of each container is empty, and how much wider it is than its content needs.

    python3 tests/whitespace.py SPEC.layout.yaml ... [--mode document|slide] [--boxes]

Draws each spec as scripts/layout.py does and prints one row: canvas, the smallest text in
a 1200px column (documents), then two measures over its containers.

  empty     per box, the share of its inside that nothing needs: not its pad ring or header,
            a child box or node (each with 8px around it), an overlay across it, a line's
            corridor (8px each side), a line's label or badge. Measured on a 4px raster. The
            row gives the mean over the boxes and the boxes with an empty rectangle a node
            would fit in (≥ 100 × 80, whether or not it is the box's largest). A box's own
            `pad` (and per-side pads) is its pad ring. An L-shaped content in a rectangular box counts too,
            so this compares two drawings of one spec; it is no verdict by itself.
  imposed   per box, its drawn width minus the width its content needs when its subtree is
            solved alone (layout_solve.imposed_widths): what other rows on its columns and
            feedback widenings add. The row gives the sum over the boxes and the largest.

--boxes lists every box. Evaluation only: nothing in the engine reads these numbers.
"""
import argparse
import math
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_layout as CL  # noqa: E402
import layout  # noqa: E402
import layout_route  # noqa: E402
import layout_solve  # noqa: E402
import layout_spec  # noqa: E402
import layout_text  # noqa: E402

RES = 4            # px per raster cell
CLEAR = 8          # px a box, a node and a line keep around themselves
HOLE = (100, 80)   # an empty rectangle a node would fit in


def _largest_empty(occ, w, h, fit=(0, 0)):
    """((area, x, y, w, h) in cells of the largest rectangle of free cells, whether some
    rectangle of free cells is at least fit = (w, h) cells): histogram stack, every maximal
    rectangle is seen once."""
    hist, best, fits = [0] * w, (0, 0, 0, 0, 0), False
    for y in range(h):
        for x in range(w):
            hist[x] = 0 if occ[y][x] else hist[x] + 1
        stack = []
        for x in range(w + 1):
            hh = hist[x] if x < w else 0
            start = x
            while stack and stack[-1][1] >= hh:
                s0, sh = stack.pop()
                fits = fits or (x - s0 >= fit[0] and sh >= fit[1])
                if sh * (x - s0) > best[0]:
                    best = (sh * (x - s0), s0, y - sh + 1, x - s0, sh)
                start = s0
            stack.append((start, hh))
    return best, fits


def _pads(spec, gid):
    """A box's own pad per side (left, top, right, bottom): its `pad` and per-side keys,
    else the mode's."""
    g = spec.groups[gid]
    base = g.pad if g.pad is not None else spec.const.pad
    return tuple(base if v is None else v for v in (g.pad_left, None, g.pad_right, g.pad_bottom))


def empty_space(spec, geom, svg):
    """Per box id: (empty share, the largest empty rectangle (x, y, w, h) in px, whether a
    HOLE-sized empty rectangle exists)."""
    texts, segs, _, icons, _ = CL.collect(ET.fromstring(svg))
    lines = [s for s in segs if s["kind"] == "connector"]
    marks = [t["box"] for t in texts if str(t.get("own") or "").startswith("edge")]
    marks += [i["box"] for i in icons if i.get("badge") and str(i.get("own") or "").startswith("edge")]
    children = {gid: [] for gid in spec.groups}
    for gid, g in spec.groups.items():
        if g.parent and not g.overlay:
            children[g.parent].append(geom.groups[gid].rect)
        if g.overlay:
            children[gid] = [geom.nodes[n].footprint() for n in g.over if n in geom.nodes]
    for nid, n in spec.nodes.items():
        if (n.on or n.parent) and nid in geom.nodes:
            children[n.on or n.parent].append(geom.nodes[nid].footprint())
    out = {}
    for gid, gg in geom.groups.items():
        r = gg.rect
        x0, y0 = math.floor(r.x0 / RES), math.floor(r.y0 / RES)
        w, h = math.ceil(r.x1 / RES) - x0, math.ceil(r.y1 / RES) - y0
        if w <= 0 or h <= 0:
            continue
        occ = [[False] * w for _ in range(h)]

        def mark(ax0, ay0, ax1, ay1, d=0):
            cx0, cy0 = max(math.floor((ax0 - d) / RES) - x0, 0), max(math.floor((ay0 - d) / RES) - y0, 0)
            cx1, cy1 = min(math.ceil((ax1 + d) / RES) - x0, w), min(math.ceil((ay1 + d) / RES) - y0, h)
            for yy in range(cy0, cy1):
                row = occ[yy]
                for xx in range(cx0, cx1):
                    row[xx] = True

        left, top, right, bottom = _pads(spec, gid)
        mark(r.x0, r.y0, r.x1, r.y0 + top)
        mark(r.x0, r.y1 - bottom, r.x1, r.y1)
        mark(r.x0, r.y0, r.x0 + left, r.y1)
        mark(r.x1 - right, r.y0, r.x1, r.y1)
        head = gg.header()
        if head:
            mark(r.x0, r.y0, head.x1, head.y1, CLEAR)
        above = set(spec.ancestors(gid))
        for oid, og in geom.groups.items():
            if oid not in above and spec.groups[oid].overlay and og.rect.overlaps(r):
                mark(*og.rect.t(), CLEAR)
        for c in children[gid]:
            mark(*c.t(), CLEAR)
        for s in lines:
            (px, py), (qx, qy) = s["p"], s["q"]
            mark(min(px, qx), min(py, qy), max(px, qx), max(py, qy), CLEAR)
        for bx in marks:
            mark(*bx, 4)
        free = sum(1 for row in occ for v in row if not v)
        (_, bx, by, bw, bh), fits = _largest_empty(occ, w, h, (math.ceil(HOLE[0] / RES), math.ceil(HOLE[1] / RES)))
        out[gid] = (free / (w * h), ((x0 + bx) * RES, (y0 + by) * RES, bw * RES, bh * RES), fits)
    return out


def measure(path, mode=None):
    spec = layout_spec.load(path, mode=mode)
    with tempfile.TemporaryDirectory(prefix="whitespace-", dir="/tmp") as tmp:
        result, _, _ = layout.draw_final(spec, str(path), Path(tmp) / "round.svg")
    b, data = result[0], result[1]
    empty = empty_space(b.spec, b.geom, data)
    with layout_text.font_context(b.spec.font_factor, b.spec.font_steps):
        imposed = {i.gid: i for i in layout_solve.imposed_widths(b.spec, layout_route.plan(b.spec), b.geom,
                                                                 b.decisions)}
    text = layout.drawn_text(b.spec, data)[0][0] if b.spec.mode == "document" else None
    return b, empty, imposed, text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("specs", nargs="+", type=Path)
    ap.add_argument("--mode", choices=["document", "slide"])
    ap.add_argument("--boxes", action="store_true", help="list every box")
    a = ap.parse_args(argv)
    print(f"{'canvas':>11s} {'text':>6s} {'empty':>6s} {'holes':>5s} {'imposed':>8s} {'max':>5s}  spec")
    for path in a.specs:
        b, empty, imposed, text = measure(path, a.mode)
        holes = [g for g, (_, _, fits) in empty.items() if fits]
        mean = 100 * sum(e for e, _, _ in empty.values()) / max(1, len(empty))
        total = sum(i.imposed for i in imposed.values())
        top = max((i.imposed for i in imposed.values()), default=0.0)
        print(f"{b.geom.canvas_w:5.0f}×{b.geom.canvas_h:<5.0f} {'' if text is None else f'{text:.2f}':>6s} {mean:5.1f}% "
              f"{len(holes):5d} {total:8.0f} {top:5.0f}  {path}")
        if a.boxes:
            for gid, gg in b.geom.groups.items():
                e, (hx, hy, hw, hh), _ = empty.get(gid, (0.0, (0, 0, 0, 0), False))
                i = imposed.get(gid)
                need = "" if i is None else f"needs {i.alone:5.0f}, {i.imposed:4.0f} more"
                print(f"    {gid:12s} {gg.rect.w:5.0f}×{gg.rect.h:<5.0f} empty {100 * e:5.1f}%  hole {hw:4.0f}×{hh:<4.0f} "
                      f"at ({hx:.0f},{hy:.0f})  {need}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
