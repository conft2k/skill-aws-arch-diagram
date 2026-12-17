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


# ---- review of 6caee75 ------------------------------------------------------------------

CLOUD = {"id": "cloud", "type": "cloud"}


def node(i, at=None, parent="cloud", **more):
    n = dict({"id": i, "icon": EC2, "label": i.upper()}, **more)
    if at:
        n["at"] = at
    if parent:
        n["in"] = parent
    return n


def doc(groups, nodes, cols, rows, edges=()):
    return {"name": "t", "mode": "document", "cols": cols, "rows": rows, "groups": groups, "nodes": nodes,
            "edges": list(edges)}


def b5(b, svg):
    return [v for v in rules.check(b.spec, b.geom, svg) if v.code == "B5"]


def test_a_box_a_member_sits_on_is_crossed_not_kept_away(tmp_path):
    """An IGW `on:` a VPC inside an overlay: the overlay crosses that VPC. Keeping it a gap
    left of the VPC's border, where the IGW's centre is, made a 56px cycle (no drawing)."""
    spec = doc([CLOUD, {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                {"id": "ov", "type": "generic", "label": "Edge", "over": ["igw"]}],
               [{"id": "igw", "icon": "resource/Amazon-VPC_Internet-Gateway", "label": "IGW", "on": "vpc",
                 "at": ["a", "r"]},
                node("e", ["b", "r"], "vpc")], ["a", "b"], ["r"])
    b, svg = draw(spec, tmp_path)
    ov, vpc = b.geom.groups["ov"].rect, b.geom.groups["vpc"].rect
    assert ov.x0 < vpc.x0 < ov.x1                          # across the border the IGW sits on


def test_nothing_is_decided_from_part_of_the_members(tmp_path):
    """An `xy` member has no column: the overlay's extent in x is not known from the other
    member alone, so no x gap is asked (it moved the xy node 196px off its expression)."""
    spec = doc([CLOUD, {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                {"id": "ov", "type": "generic", "label": "Pair", "over": ["i", "j"]}],
               [node("i", ["a", "r"]), {"id": "j", "icon": EC2, "label": "J", "in": "cloud", "xy": ["e.cx+100", "i.cy"]},
                node("e", ["b", "t"], "vpc")], ["a", "b"], ["r", {"id": "t", "min_gap_before": 240}])
    b, _ = draw(spec, tmp_path)
    assert b.geom.nodes["j"].cx == pytest.approx(b.geom.nodes["e"].cx + 100)
    assert b.geom.groups["vpc"].rect.y0 - b.geom.groups["ov"].rect.y1 >= K.MODES["document"].sibling_gap


def test_a_top_level_box_beside_an_overlay_of_nodes_in_no_box(tmp_path):
    """The canvas is the common parent: the two borders lay on one x."""
    spec = doc([{"id": "vpc", "type": "vpc", "label": "VPC"}, {"id": "ov", "type": "generic", "label": "Out", "over": ["x"]}],
               [node("x", ["a", "r"], None), node("e", ["b", "r"], "vpc")], ["a", "b"], ["r"])
    b, svg = draw(spec, tmp_path)
    assert b.geom.groups["vpc"].rect.x0 - b.geom.groups["ov"].rect.x1 >= K.MODES["document"].sibling_gap
    assert b5(b, svg) == []


def test_a_box_known_on_one_axis_is_kept_apart_on_that_axis(tmp_path):
    """A VPC of flow-column nodes has columns and no rows: left / right needs the columns only."""
    spec = doc([CLOUD, {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                {"id": "ov", "type": "generic", "label": "Left", "over": ["x"]}],
               [node("x", ["a", "r"]), {"id": "e", "icon": EC2, "label": "E", "in": "vpc", "col": "b"}],
               ["a", {"id": "b", "flow": True}], ["r"])
    b, svg = draw(spec, tmp_path)
    assert b.geom.groups["vpc"].rect.x0 - b.geom.groups["ov"].rect.x1 >= K.MODES["document"].sibling_gap
    assert b5(b, svg) == []


def test_a_diagonal_box_already_apart_on_one_axis_gets_nothing_on_the_other(tmp_path):
    """Overlay at [a, r], VPC at [b, t] with 240px between the rows: they are 131px apart in
    y, so nothing parts them in x as well (the Cloud grew from 233 to 329px wide)."""
    spec = doc([CLOUD, {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                {"id": "ov", "type": "generic", "label": "One", "over": ["x"]}],
               [node("x", ["a", "r"]), node("e", ["b", "t"], "vpc")],
               ["a", "b"], ["r", {"id": "t", "min_gap_before": 240}])
    b, svg = draw(spec, tmp_path)
    ov, vpc = b.geom.groups["ov"].rect, b.geom.groups["vpc"].rect
    assert vpc.y0 - ov.y1 >= K.MODES["document"].sibling_gap
    assert vpc.x0 < ov.x1 + K.MODES["document"].sibling_gap           # not pushed apart in x too
    assert b.geom.groups["cloud"].rect.x1 == 233
    assert b5(b, svg) == []


def test_b5_judges_nesting_exactly():
    def r(x, y, w, h):
        return (x, y, w, h, None)
    outer = r(0, 0, 100, 100)
    assert CL.close_borders([outer, r(1, 1, 98, 98)], 8) == []             # inside, a 1px pad
    out = CL.close_borders([outer, r(1, 0, 100, 100)], 8)                  # 1px out on the right
    assert ("y", 0, 99) in [(axis, d, run) for _, _, axis, d, run in out]  # the tops lie on each other
    assert CL.close_borders([outer, r(0, -1, 100, 100)], 8) != []


def two_overlays(gap=None, placed=False):
    """Two overlays over one node each, one above the other. placed=True puts the lower
    node by `xy` on a row another node uses, so its tracks are not known and the engine
    does not part the pair (it did not part any pair before ticket 13's item 1)."""
    rows = ["r1", "r2" if gap is None else {"id": "r2", "min_gap_before": gap}]
    y = node("y", xy=["col.a", "row.r2"]) if placed else node("y", ["a", "r2"])
    return doc([CLOUD, {"id": "up", "type": "generic", "over": ["x"]}, {"id": "down", "type": "generic", "over": ["y"]}],
               [node("x", ["a", "r1"]), y] + ([node("w", ["b", "r2"])] if placed else []),
               ["a", "b"] if placed else ["a"], rows)


def test_the_b5_hint_names_a_value_that_clears_it(tmp_path):
    import re
    b, svg = draw(two_overlays(placed=True), tmp_path)
    bad = b5(b, svg)
    assert len(bad) == 1
    m = re.match(r"`min_gap_before: (\d+)` on row r2", bad[0].hint[0])
    assert m, bad[0].hint
    again, svg2 = draw(two_overlays(int(m[1]), placed=True), tmp_path)
    assert b5(again, svg2) == []
    assert int(m[1]) > b.geom.rows["r2"] - b.geom.rows["r1"]              # an absolute distance, past today's


def test_the_b5_hint_counts_boxes_into_each_other_and_gives_no_number_without_a_track():
    sp = layout_spec.load(two_overlays())
    geom = type("G", (), {"cols": {"a": 100.0}, "rows": {"r1": 100.0, "r2": 240.0}})()

    def hint(y_down):
        svg = (f'<svg viewBox="0 0 400 500" xmlns="http://www.w3.org/2000/svg">'
               f'<g id="group:up"><rect x="50" y="50" width="100" height="100" fill="none" stroke="#000"/></g>'
               f'<g id="group:down"><rect x="60" y="{y_down}" width="100" height="100" fill="none" stroke="#000"/></g>'
               f'</svg>').encode()
        (v,) = rules.box_gap_rules(sp, rules.Drawn.parse(svg), geom)
        return v.hint[0]
    assert hint(153).startswith("`min_gap_before: 145` on row r2")          # 3px apart: 5 more than 140
    assert hint(143).startswith("`min_gap_before: 155` on row r2")          # 7px into each other: 15 more
    geom.rows = {"r1": 100.0}
    assert "min_gap_before:" not in hint(153) and "more room between" in hint(153)


def test_the_tool_searches_up_to_its_limit(tmp_path):
    sys.path.insert(0, str(ROOT / "tests"))
    import box_gap
    f = tmp_path / "far.svg"
    f.write_text('<svg viewBox="0 0 400 300" xmlns="http://www.w3.org/2000/svg">'
                 '<g id="group:a"><rect x="0" y="0" width="100" height="100" fill="none" stroke="#000"/></g>'
                 '<g id="group:b"><rect x="150" y="0" width="100" height="100" fill="none" stroke="#000"/></g></svg>')
    assert len(box_gap.measure(f, 60)[0]) == 1 and box_gap.measure(f, 40)[0] == []


# ---- two overlays beside each other (ticket 13, item 1) ------------------------------------

def gap_between(b, first, second, axis):
    a, c = b.geom.groups[first].rect, b.geom.groups[second].rect
    return c.y0 - a.y1 if axis == "y" else c.x0 - a.x1


def test_two_overlays_in_consecutive_rows_keep_the_sibling_gap(tmp_path):
    """The review's repro: two `generic` overlays around EC2s in two consecutive rows of one
    column ended 1px apart along 80px."""
    b, svg = draw(two_overlays(), tmp_path)
    assert gap_between(b, "up", "down", "y") >= K.MODES["document"].sibling_gap
    assert b5(b, svg) == []


def test_two_overlays_in_adjacent_columns_keep_the_sibling_gap(tmp_path):
    """Hybrid DNS: an inbound and an outbound endpoint box over the ENIs of two AZ rows, in
    adjacent columns of one subnet per AZ, ran 7px apart along their whole height."""
    groups = [CLOUD, {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
              {"id": "az", "type": "az", "in": "vpc", "per": ["r1", "r2"]},
              {"id": "sn", "type": "private", "label": "Subnet", "in": "az", "span": {"cols": ["a", "b"]}},
              {"id": "inx", "type": "generic", "label": "Inbound endpoint", "dash": "6,4", "over": ["i.*"]},
              {"id": "outx", "type": "generic", "label": "Outbound endpoint", "dash": "6,4", "over": ["o.*"]}]
    nodes = [node("i", parent="sn", col="a", label="Inbound ENI"), node("o", parent="sn", col="b", label="Outbound ENI")]
    b, svg = draw(doc(groups, nodes, ["a", "b"], ["r1", "r2"]), tmp_path)
    assert gap_between(b, "inx", "outx", "x") >= K.MODES["document"].sibling_gap
    assert b5(b, svg) == []


def test_the_later_overlay_of_a_pair_may_come_first_on_the_page(tmp_path):
    sp = two_overlays()
    sp["groups"][1], sp["groups"][2] = sp["groups"][2], sp["groups"][1]
    b, svg = draw(sp, tmp_path)
    assert gap_between(b, "up", "down", "y") >= K.MODES["document"].sibling_gap
    assert b5(b, svg) == []


def test_diagonal_overlays_are_parted_on_one_axis_only(tmp_path):
    """Apart on x by the columns already (a plain node holds column b right of a): y gets
    nothing, so the rows stay where they are without the overlays."""
    def spec(over):
        groups = [CLOUD] + ([{"id": "up", "type": "generic", "over": ["x"]},
                             {"id": "down", "type": "generic", "over": ["y"]}] if over else [])
        return doc(groups, [node("x", ["a", "r1"]), node("w", ["b", "r1"]), node("y", ["b", "r2"])],
                   ["a", "b"], ["r1", "r2"])
    b, svg = draw(spec(True), tmp_path)
    plain, _ = draw(spec(False), tmp_path)
    assert b5(b, svg) == []
    assert gap_between(b, "up", "down", "x") >= K.MODES["document"].sibling_gap
    assert b.geom.rows["r2"] - b.geom.rows["r1"] == plain.geom.rows["r2"] - plain.geom.rows["r1"]


def test_diagonal_overlays_on_one_x_are_parted_on_y(tmp_path):
    """Nothing holds column b right of a, so the two columns are drawn at one x: the pair
    is parted on y."""
    groups = [CLOUD, {"id": "up", "type": "generic", "over": ["x"]}, {"id": "down", "type": "generic", "over": ["y"]}]
    b, svg = draw(doc(groups, [node("x", ["a", "r1"]), node("y", ["b", "r2"])], ["a", "b"], ["r1", "r2"]), tmp_path)
    assert b5(b, svg) == []
    assert b.geom.cols["a"] == b.geom.cols["b"]
    assert gap_between(b, "up", "down", "y") >= K.MODES["document"].sibling_gap


def test_overlays_with_interleaved_members_get_no_side(tmp_path):
    """A cross: one overlay along a row, one along a column through it. The members
    interleave on both axes, so there is no order to keep a gap in: no constraint is added
    (none that could close a cycle) and the drawing solves as it did."""
    groups = [CLOUD, {"id": "wide", "type": "generic", "over": ["x", "z"]}, {"id": "tall", "type": "generic", "over": ["p", "q"]}]
    nodes = [node("x", ["a", "r2"]), node("z", ["c", "r2"]), node("p", ["b", "r1"]), node("q", ["b", "r3"])]
    sp = layout_spec.load(doc(groups, nodes, ["a", "b", "c"], ["r1", "r2", "r3"]))
    from layout_solve import _Model
    m = _Model(sp)
    assert m._overlay_beside_boxes(sp.groups["tall"]) == [] and m._overlay_beside_boxes(sp.groups["wide"]) == []
    b, svg = draw(doc(groups, nodes, ["a", "b", "c"], ["r1", "r2", "r3"]), tmp_path)
    wide, tall = b.geom.groups["wide"].rect, b.geom.groups["tall"].rect
    assert tall.y0 < wide.y0 < wide.y1 < tall.y1 and wide.x0 <= tall.x0 < wide.x1     # they cross


IGW = "resource/Amazon-VPC_Internet-Gateway"


def test_overlays_of_gateways_on_one_border_get_no_gap_on_that_axis(tmp_path):
    """Gateways `on:` one VPC border share one x whatever their columns: an overlay around
    the ones at [a, r1] and [a, r3] and one around the one at [b, r2] are not left / right
    of each other. A gap from the column order made a 96px cycle (no drawing)."""
    def gw(i, col, row):
        return {"id": i, "icon": IGW, "label": i.upper(), "on": "vpc", "at": [col, row]}
    spec = doc([CLOUD, {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                {"id": "A", "type": "generic", "over": ["g1", "g3"]}, {"id": "B", "type": "generic", "over": ["g2"]}],
               [gw("g1", "a", "r1"), gw("g3", "a", "r3"), gw("g2", "b", "r2"), node("e", ["c", "r2"], "vpc")],
               ["a", "b", "c"], ["r1", "r2", "r3"])
    b, svg = draw(spec, tmp_path)
    A, B = b.geom.groups["A"].rect, b.geom.groups["B"].rect
    assert A.x0 <= B.x0 and B.x1 <= A.x1 and A.y0 < B.y0 and B.y1 < A.y1      # B inside A, as before


def test_a_diagonal_pair_apart_on_x_the_other_way_round_gets_nothing_on_y(tmp_path):
    """`dx: 350` draws the first column's node right of the second column's: the boxes are
    apart on x already, so the rows stay where they are without the overlays."""
    def spec(over):
        groups = [CLOUD] + ([{"id": "up", "type": "generic", "over": ["x"]},
                             {"id": "down", "type": "generic", "over": ["y"]}] if over else [])
        return doc(groups, [node("x", ["a", "r1"], dx=350), node("y", ["b", "r2"])], ["a", "b"], ["r1", "r2"])
    b, svg = draw(spec(True), tmp_path)
    plain, _ = draw(spec(False), tmp_path)
    assert gap_between(b, "down", "up", "x") >= K.MODES["document"].sibling_gap
    assert b.geom.rows["r2"] - b.geom.rows["r1"] == plain.geom.rows["r2"] - plain.geom.rows["r1"]
    assert b5(b, svg) == []


def pinned_columns(a_over, b_over, **second):
    """Columns a and b share one x: a gateway of each sits on the VPC's left border (the
    VPC's content is in c). Plain EC2s on a and b, outside the VPC, in two overlays."""
    def gw(i, col, row):
        return {"id": i, "icon": IGW, "label": i.upper(), "on": "vpc", "at": [col, row]}
    ec2 = {"x": ["a", "r1"], "y": ["b", "r2"], "z": ["a", "r3"]}
    nodes = [node(i, at, **(second if i == "y" else {})) for i, at in ec2.items() if i in a_over + b_over]
    return doc([CLOUD, {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                {"id": "A", "type": "generic", "over": a_over}, {"id": "B", "type": "generic", "over": b_over}],
               nodes + [gw("g1", "a", "r5"), gw("g2", "b", "r6"), node("e", ["c", "r5"], "vpc")],
               ["a", "b", "c"], ["r1", "r2", "r3", "r4", "r5", "r6"])


def test_a_pair_with_a_moved_member_is_left_out(tmp_path):
    """The second review's repro: `dy: 1` on the second EC2 left x as the only axis, and x
    is one for both columns — a 96px cycle (no drawing). A pair with a member placed by
    `xy`, moved by `dx` / `dy` or `on:` a border gets no gap at all."""
    spec = pinned_columns(["x"], ["y"], dy=1)
    import layout_solve
    assert layout_solve.overlay_pairs(layout_spec.load(spec)) == []
    b, svg = draw(spec, tmp_path)
    assert layout_solve.OVERLAY_PAIR_DROPPED not in b.geom.warnings
    assert b.geom.cols["a"] == b.geom.cols["b"]


def test_a_contradictory_pair_gap_is_dropped_and_the_spec_still_draws(tmp_path):
    """Plain members, so the pair is a candidate: A over [a, r1] and [a, r3], B over
    [b, r2], left of each other by their columns — which share one x. The solve fails with
    the gap, is run again without it, and says so."""
    import layout_solve
    spec = pinned_columns(["x", "z"], ["y"])
    sp = layout_spec.load(spec)
    assert layout_solve.overlay_pairs(sp) == [("B", "A")]
    b, svg = draw(spec, tmp_path)
    assert b.spec.overlay_pair_gap is False
    assert layout_solve.OVERLAY_PAIR_DROPPED in b.geom.warnings
    A, B = b.geom.groups["A"].rect, b.geom.groups["B"].rect
    assert A.x0 <= B.x0 and B.x1 <= A.x1 and A.y0 < B.y0 and B.y1 < A.y1      # B inside A, as on 0483bda


def test_an_error_of_the_spec_itself_is_not_hidden():
    """No overlay pair in the spec: a contradiction raises as it did. With a pair: the
    error raised is the one of the solve without the pair gap."""
    import layout_route
    from layout_model import Requirement, SolveError
    for groups in ([CLOUD], [CLOUD, {"id": "up", "type": "generic", "over": ["x"]},
                             {"id": "down", "type": "generic", "over": ["y"]}]):
        sp = layout_spec.load(doc(groups, [node("x", ["a", "r1"]), node("y", ["a", "r2"])], ["a"], ["r1", "r2"]))
        bad = [Requirement("y", "row:r1", "row:r2", 500.0, "test far", "node:x"),
               Requirement("y", "row:r2", "row:r1", -100.0, "test near", "node:y")]
        with pytest.raises(SolveError) as e:
            layout_solve_solve(sp, layout_route.plan(sp) + bad)
        assert "test far" in str(e.value) or "test near" in str(e.value)
        assert "overlay down" not in str(e.value)
        assert sp.overlay_pair_gap is (len(groups) == 1)


def layout_solve_solve(sp, reqs):
    import layout_solve
    return layout_solve.solve(sp, reqs)
