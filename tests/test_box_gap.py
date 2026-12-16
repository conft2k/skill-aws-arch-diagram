"""Boxes that are not nested never touch or share a border (v1.2.1): an overlay keeps the
mode's sibling gap from the boxes beside it, check_layout.close_borders finds the pairs
that do not, and rules.py reports them as R-border B5."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_layout as CL  # noqa: E402
import layout  # noqa: E402
import layout_const as K  # noqa: E402
import layout_spec  # noqa: E402
import rules  # noqa: E402

EC2 = "service/Amazon-EC2"


def beside(mode):
    """An overlay over two nodes of a Region, with a VPC left and right of them and one
    above and below: the Cloud WAN example's shape."""
    def vpc(i, col, row):
        return [{"id": i, "type": "vpc", "label": f"VPC {i}", "in": "region"}], \
               [{"id": f"n{i}", "icon": EC2, "label": i.upper(), "in": i, "at": [col, row]}]
    groups, nodes = [{"id": "cloud", "type": "cloud"}, {"id": "region", "type": "region", "in": "cloud"}], []
    for i, col, row in (("l", "c1", "r2"), ("r", "c3", "r2"), ("t", "c2", "r1"), ("b", "c2", "r4")):
        g, n = vpc(i, col, row)
        groups += g
        nodes += n
    nodes += [{"id": "x", "icon": EC2, "label": "X", "sub": "a caption wider than the icon by far", "in": "region",
               "at": ["c2", "r2"]},
              {"id": "y", "icon": EC2, "label": "Y", "in": "region", "at": ["c2", "r3"]}]
    groups.append({"id": "over", "type": "generic", "label": "Overlay", "over": ["x", "y"]})
    return {"name": "t", "mode": mode, "cols": ["c1", "c2", "c3"], "rows": ["r1", "r2", "r3", "r4"],
            "groups": groups, "nodes": nodes, "edges": [{"e": "nl -> x"}, {"e": "x -> nr"}]}


def draw(spec, tmp_path):
    result = layout.render_readable(layout_spec.load(spec), "t.yaml", tmp_path / "round.svg")
    return result[0], result[1]


@pytest.mark.parametrize("mode", ["document", "slide"])
def test_an_overlay_keeps_the_sibling_gap_from_the_boxes_beside_it(tmp_path, mode):
    b, svg = draw(beside(mode), tmp_path)
    gap = K.MODES[mode].sibling_gap
    over = b.geom.groups["over"].rect
    box = {i: b.geom.groups[i].rect for i in "lrtb"}
    assert over.x0 - box["l"].x1 >= gap and box["r"].x0 - over.x1 >= gap
    assert over.y0 - box["t"].y1 >= gap and box["b"].y0 - over.y1 >= gap
    root = ET.fromstring(svg)
    assert CL.close_borders(CL.container_rects(root), K.BOX_BORDER_CLEAR) == []
    assert [v for v in rules.check(b.spec, b.geom, svg) if v.code == "B5"] == []


def test_the_cloud_wan_example_has_no_borders_on_each_other(tmp_path):
    """The core network overlay lay on the Production / Development VPC borders and 1–3px
    from the Inspection VPCs'."""
    out = tmp_path / "cw.svg"
    assert layout.main([str(ROOT / "docs/examples/specs/cloudwan-service-insertion.layout.yaml"), "-o", str(out)]) == 0
    root = ET.parse(out).getroot()
    owner = CL.group_owners(root)
    rects = CL.container_rects(root)
    assert CL.close_borders(rects, K.BOX_BORDER_CLEAR) == []
    core = next(r for r in rects if owner.get(id(r[4])) == "group:core")
    near = [(owner.get(id(a[4])), owner.get(id(b[4])), d) for a, b, _, d, _ in CL.close_borders(rects, 40)
            if core in (a, b)]
    assert near and all(d >= K.MODES["document"].sibling_gap for _, _, d in near)


def test_close_borders_leaves_nested_boxes_and_corner_meetings_out():
    def r(x, y, w, h):
        return (x, y, w, h, None)
    outer, inner = r(0, 0, 400, 300), r(8, 8, 100, 100)
    assert CL.close_borders([outer, inner], 8) == []                       # the pad
    a = r(0, 0, 100, 100)
    assert CL.close_borders([a, r(100, 100, 50, 50)], 8) == []             # corner to corner
    assert CL.close_borders([a, r(100, 96, 50, 50)], 8) == []              # 4px of shared stretch
    (_, _, axis, d, run), = CL.close_borders([a, r(103, 20, 50, 50)], 8)
    assert (axis, d, run) == ("x", 3, 50)
    assert CL.close_borders([a, r(108, 20, 50, 50)], 8) == []              # at the limit
    (_, _, axis, d, run), = CL.close_borders([a, r(50, 0, 100, 60)], 8)   # crossing, tops on one line
    assert (axis, d, run) == ("y", 0, 50)
