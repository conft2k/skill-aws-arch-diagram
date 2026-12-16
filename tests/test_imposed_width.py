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
