"""--explain names the boxes drawn wider than their own content needs (v1.4.0):
layout_solve.imposed_widths solves each box's subtree alone (sub_spec) and compares."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import layout  # noqa: E402
import layout_route  # noqa: E402
import layout_solve as LS  # noqa: E402
import layout_spec  # noqa: E402
import layout_text  # noqa: E402

EC2 = "service/Amazon-EC2"
LONG = "a caption far wider than the icon above it"


def two_rows(**over):
    """Two VPCs one above the other, the upper one on the first two of the lower one's three
    columns: the lower one's captions are wide, so its row sets the gap between the columns
    and the upper VPC gets it too."""
    spec = {"name": "t", "mode": "document", "cols": ["c1", "c2", "c3"], "rows": ["r1", "r2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "top", "type": "vpc", "label": "Top", "in": "cloud"},
                       {"id": "low", "type": "vpc", "label": "Low", "in": "cloud"}],
            "nodes": [{"id": "a", "icon": EC2, "label": "A", "in": "top", "at": ["c1", "r1"]},
                      {"id": "b", "icon": EC2, "label": "B", "in": "top", "at": ["c2", "r1"]},
                      {"id": "c", "icon": EC2, "label": "C", "sub": LONG, "in": "low", "at": ["c1", "r2"]},
                      {"id": "d", "icon": EC2, "label": "D", "sub": LONG, "in": "low", "at": ["c2", "r2"]},
                      {"id": "e", "icon": EC2, "label": "E", "in": "low", "at": ["c3", "r2"]}],
            "edges": []}
    spec.update(over)
    return spec


def measure(spec, tmp_path):
    b = layout.render_readable(layout_spec.load(spec), "t.yaml", tmp_path / "round.svg")[0]
    with layout_text.font_context(b.spec.font_factor, b.spec.font_steps):
        got = LS.imposed_widths(b.spec, layout_route.plan(b.spec), b.geom, b.decisions)
    return b, {i.gid: i for i in got}


def test_a_box_on_columns_another_row_widens_is_wider_than_its_content(tmp_path):
    b, got = measure(two_rows(), tmp_path)
    top, low = got["top"], got["low"]
    assert low.imposed == 0 and low.gaps == []
    assert top.drawn == pytest.approx(b.geom.groups["top"].rect.w)
    assert top.alone < top.drawn - 100
    (a, c, drawn, alone, chain), = top.gaps
    assert (a, c) == ("c1", "c2")
    assert drawn == pytest.approx(b.geom.cols["c2"] - b.geom.cols["c1"])
    assert drawn - alone == pytest.approx(top.imposed, abs=1)
    assert any("label gap" in r.why and r.owner == "group:low" for r in chain)


def test_the_width_a_box_needs_is_its_width_when_it_is_the_only_box(tmp_path):
    b, got = measure(two_rows(), tmp_path)
    only = two_rows()
    only["groups"] = [g for g in only["groups"] if g["id"] != "low"]
    only["nodes"] = [n for n in only["nodes"] if n["in"] == "top"]
    alone = layout.render_readable(layout_spec.load(only), "t.yaml", tmp_path / "alone.svg")[0]
    assert got["top"].alone == pytest.approx(alone.geom.groups["top"].rect.w)


def test_a_line_inside_the_box_counts_as_its_content_and_one_outside_does_not(tmp_path):
    spec = two_rows(edges=[{"e": "a -> b", "label": "a label that needs a long run of line"}])
    _, got = measure(spec, tmp_path)
    assert got["top"].imposed == 0          # its own label run now sets the gap
    spec = two_rows(edges=[{"e": "c -> d", "label": "a label that needs a long run of line, longer than the captions "
                                                  "of the two nodes it joins"}])
    _, got = measure(spec, tmp_path)
    assert got["top"].imposed > 100 and got["low"].imposed == 0


def test_boxes_drawn_alike_take_the_largest_need_of_their_class(tmp_path):
    spec = two_rows()
    spec["nodes"].pop()                     # both on c1 and c2: aligned siblings, and twins
    b, got = measure(spec, tmp_path)
    assert b.geom.groups["top"].rect.w == pytest.approx(b.geom.groups["low"].rect.w)   # drawn alike
    assert got["top"].alone == pytest.approx(got["low"].alone)
    assert got["top"].imposed == 0


def test_a_column_between_its_own_that_holds_only_other_nodes_is_named(tmp_path):
    spec = two_rows(cols=["c1", "mid", "c2", "c3"])
    spec["nodes"].append({"id": "m", "icon": EC2, "label": "Between", "in": "low", "at": ["mid", "r2"]})
    b, got = measure(spec, tmp_path)
    (t, a, c, px), = got["top"].foreign
    assert (t, a, c) == ("mid", "c1", "c2") and px == pytest.approx(b.geom.cols["c2"] - b.geom.cols["c1"])
    assert got["top"].imposed > 0
    lines = layout.imposed_lines(b)
    assert any("col mid lies between its columns c1 and c2" in ln for ln in lines)


def test_sub_spec_keeps_the_subtree_its_columns_and_a_gap_between_two_of_them(tmp_path):
    spec = two_rows(cols=["c0", {"id": "c1", "min_gap_before": 50}, {"id": "c2", "min_gap_before": 300}, "c3"])
    spec["nodes"].append({"id": "z", "icon": EC2, "label": "Z", "in": "low", "at": ["c0", "r2"]})
    loaded = layout_spec.load(spec)
    sub = LS.sub_spec(loaded, "top")
    assert [(t.id, t.index, t.min_gap_before) for t in sub.cols] == [("c1", 0, 0.0), ("c2", 1, 300.0)]
    assert list(sub.groups) == ["top"] and sub.groups["top"].parent is None
    assert list(sub.nodes) == ["a", "b"] and sub.edges == [] and sub.note is None
    assert [t.id for t in loaded.cols] == ["c0", "c1", "c2", "c3"]    # the spec itself is not touched
    _, got = measure(spec, tmp_path)
    assert got["top"].imposed == 0          # the author's gap between its own columns is its own


def test_an_overlay_reaching_into_the_box_is_measured_around_its_members_inside():
    spec = two_rows()
    spec["groups"].append({"id": "ov", "type": "generic", "label": "Overlay", "over": ["a", "c"]})
    sub = LS.sub_spec(layout_spec.load(spec), "top")
    assert sub.groups["ov"].over == ["a"]
    assert sub.groups["ov"].cols == ("c1", "c1") and sub.groups["ov"].rows == ("r1", "r1")


def test_a_box_holding_a_node_placed_by_an_absolute_xy_is_left_out(tmp_path):
    spec = two_rows()
    spec["nodes"].append({"id": "p", "icon": EC2, "label": "P", "in": "top", "xy": [400, 90]})
    assert LS.sub_spec(layout_spec.load(spec), "top") is None
    _, got = measure(spec, tmp_path)
    assert "top" not in got and "cloud" not in got and "low" in got


def test_explain_prints_the_boxes_and_what_set_their_columns(tmp_path, capsys):
    import json
    path = tmp_path / "t.layout.json"
    path.write_text(json.dumps(two_rows()))
    out = tmp_path / "t.draft.svg"
    layout.main([str(path), "-o", str(out), "--explain"])
    text = capsys.readouterr().out
    assert "wider than its content" in text
    assert "  Top: " in text and "col c1 → c2 is " in text and "label gap" in text
    drawn = out.read_bytes()
    layout.main([str(path), "-o", str(out)])
    assert "wider than its content" not in capsys.readouterr().out
    assert out.read_bytes() == drawn        # the diagnostic changes no drawing


def test_nothing_is_printed_when_no_box_is_wider(tmp_path):
    spec = two_rows()
    spec["groups"] = spec["groups"][:2]
    spec["nodes"] = spec["nodes"][:2]
    b, _ = measure(spec, tmp_path)
    assert layout.imposed_lines(b) == []


# ---- review of d55f1c4..ab9839a ---------------------------------------------------------

import layout_split  # noqa: E402
from layout_model import Requirement  # noqa: E402


def node(i, box, col, row, **kw):
    return {"id": i, "icon": EC2, "label": i.upper(), "in": box, "at": [col, row], **kw}


def boxes(nodes, cols, rows, edges=(), groups=("vpc", "sn")):
    kinds = {"vpc": ("vpc", "VPC"), "sn": ("private", "Subnet")}
    return {"name": "t", "mode": "document", "cols": cols, "rows": rows,
            "groups": [{"id": "cloud", "type": "cloud"}] + [{"id": g, "type": kinds[g][0], "label": kinds[g][1],
                                                              "in": "cloud"} for g in groups],
            "nodes": nodes, "edges": list(edges)}


def widths(spec, extra=()):
    b = layout.build(spec, list(extra), {}, None, "t.yaml")
    with layout_text.font_context(spec.font_factor, spec.font_steps):
        return b, {i.gid: i for i in LS.imposed_widths(spec, layout_route.plan(spec), b.geom, b.decisions)}


def test_twins_of_xy_nodes_on_bare_columns_solve(tmp_path):
    spec = {"name": "t", "mode": "document", "cols": ["c1", "c2"], "rows": ["r1", "r2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "va", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "vb", "type": "vpc", "label": "VPC", "in": "cloud"}],
            "nodes": [{"id": "a", "icon": EC2, "label": "A", "in": "va", "xy": ["col.c1", "row.r1"]},
                      {"id": "b", "icon": EC2, "label": "B", "in": "vb", "xy": ["col.c2", "row.r2"]}],
            "edges": []}
    loaded = layout_spec.load(spec)
    (cls,) = LS._Model(loaded).twin_sets()
    assert [mem[1][1] for mem in cls] == [["c1"], ["c2"]]
    b = layout.render_readable(loaded, "t.yaml", tmp_path / "round.svg")[0]
    assert b.geom.groups["va"].rect.w == pytest.approx(b.geom.groups["vb"].rect.w)


def test_a_box_whose_only_column_is_an_alias_is_measured(tmp_path):
    spec = boxes([node("a", "vpc", "c1", "r1"), node("c", "sn", "c1", "r2", sub=LONG)], ["c1"], ["r1", "r2"])
    out, aliases = layout_split.split_tracks(layout_spec.load(spec))
    assert aliases == {"c1~1": "c1"}
    b, got = widths(out)
    assert got["sn"].imposed == 0 and got["sn"].alone == pytest.approx(b.geom.groups["sn"].rect.w)


def test_a_diagonal_pair_inside_the_box_is_its_own_need():
    spec = layout_spec.load(boxes([node("a", "vpc", "c1", "r1"), node("d", "sn", "c2", "r2")], ["c1", "c2"],
                                  ["r1", "r2"]))
    b, got = widths(spec)
    assert got["cloud"].alone == pytest.approx(b.geom.groups["cloud"].rect.w) and got["cloud"].imposed == 0


def test_the_room_a_line_leaving_the_box_asks_for_is_not_its_content():
    long_label = "a label long enough to need a great deal of room beside its line"
    spec = boxes([node("a", "vpc", "c1", "r1"), node("b", "vpc", "c2", "r2"), node("c", "cloud", "c1", "r3")],
                 ["c1", "c2"], ["r1", "r2", "r3"], edges=[{"e": "a -> c", "label": long_label}], groups=("vpc",))
    loaded = layout_spec.load(spec)
    b, got = widths(loaded)
    spec["edges"] = []
    _, bare = widths(layout_spec.load(spec))
    assert got["vpc"].alone == pytest.approx(bare["vpc"].alone)
    assert got["vpc"].drawn > got["vpc"].alone + 100            # the line's room is what the rest imposes


def test_a_columns_gap_counts_only_between_the_two_columns_the_spec_gives_it():
    spec = two_rows(cols=["c1", "c2", {"id": "c3", "min_gap_before": 400}])
    spec["groups"][2]["type"] = "private"
    out, aliases = layout_split.split_tracks(layout_spec.load(spec))
    assert out.nodes["c"].col == "c1~1" and out.nodes["d"].col == "c2~1" and out.nodes["e"].col == "c3"
    sub = LS.sub_spec(out, "low")
    assert [(t.id, t.min_gap_before) for t in sub.cols] == [("c1~1", 0.0), ("c2~1", 0.0), ("c3", 0.0)]
    b, got = widths(out)
    assert got["low"].alone <= got["low"].drawn + 0.5


def test_template_instances_on_other_columns_keep_their_own_need():
    spec = {"name": "t", "mode": "document", "cols": ["c1", "c2"], "rows": ["az1", "az2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "az", "type": "az", "in": "vpc", "per": ["az1", "az2"]}],
            "nodes": [{"id": "s", "icon": EC2, "label": "S", "in": "az", "col": "c1", "only": [1]},
                      {"id": "w", "icon": EC2, "label": "W", "sub": LONG, "in": "az", "col": "c2", "only": [2]}],
            "edges": []}
    b, got = widths(layout_spec.load(spec))
    one, two = b.geom.groups["az.1"].rect.w, b.geom.groups["az.2"].rect.w
    assert one < two - 50
    assert got["az.1"].alone == pytest.approx(one) and got["az.2"].alone == pytest.approx(two)


def test_gaps_are_compared_in_the_boxs_column_order():
    spec = two_rows()
    spec["groups"][2]["type"] = "private"
    out, _ = layout_split.split_tracks(layout_spec.load(spec))
    assert [out.nodes[i].col for i in "cde"] == ["c1~1", "c2~1", "c3"]
    wide = Requirement("x", "col:c1~1", "col:c2~1", 700.0, "feedback: test", "edge:0")
    b, got = widths(out, [wide])
    assert [(a, c) for a, c, *_ in got["low"].gaps] == [("c1~1", "c2~1")]
    assert got["low"].imposed > 100


# review of ab9839a..bfe34cb

@pytest.mark.parametrize("outside_first", [True, False])
def test_room_two_lines_ask_for_alike_stays_when_only_one_of_them_leaves_the_box(outside_first):
    """The plan keeps one owner per requirement (the first line to ask): with the line that
    leaves the VPC written first, the same room the line inside asks for went with it."""
    long_label = "a label long enough to need a great deal of room beside its line"
    edges = [{"e": "a -> c", "label": long_label}, {"e": "a -> d", "label": long_label}]
    spec = boxes([node("a", "vpc", "c1", "r1"), node("b", "vpc", "c2", "r2"), node("d", "vpc", "c1", "r3"),
                  node("c", "cloud", "c1", "r4")], ["c1", "c2"], ["r1", "r2", "r3", "r4"],
                 edges=edges if outside_first else edges[::-1], groups=("vpc",))
    b, got = widths(layout_spec.load(spec))
    assert got["vpc"].alone == pytest.approx(got["vpc"].drawn) and got["vpc"].drawn > 300


def test_room_that_keeps_sibling_boxes_apart_is_the_boxs_own_need():
    spec = {"name": "t", "mode": "document", "cols": ["c1", {"id": "c2", "min_gap_before": 180}], "rows": ["r1", "r2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "one", "type": "account", "label": "One", "in": "cloud"},
                       {"id": "two", "type": "account", "label": "Two", "in": "cloud"}],
            "nodes": [node("a", "one", "c1", "r1"), node("b", "one", "c2", "r2"), node("c", "two", "c2", "r1")],
            "edges": []}
    b, got = widths(layout_spec.load(spec))
    assert got["cloud"].alone == pytest.approx(got["cloud"].drawn) and got["cloud"].imposed == 0


def test_a_span_column_between_the_boxs_nodes_keeps_its_gaps():
    spec = boxes([node("a", "vpc", "c1", "r1"), node("b", "vpc", "c3", "r1")],
                 ["c1", {"id": "c2", "min_gap_before": 300}, {"id": "c3", "min_gap_before": 300}], ["r1"],
                 groups=("vpc",))
    spec["groups"][1]["span"] = {"cols": ["c2", "c2"]}
    loaded = layout_spec.load(spec)
    assert [t.id for t in LS.sub_spec(loaded, "vpc").cols] == ["c1", "c2", "c3"]
    b, got = widths(loaded)
    assert got["vpc"].alone == pytest.approx(got["vpc"].drawn) and got["vpc"].drawn > 600
