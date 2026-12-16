"""Compact containers (v1.4.0): layout.compact_tracks draws the spec again with its columns
split (layout_split) and keeps that drawing only when it is narrower and no worse."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import layout  # noqa: E402
import layout_spec  # noqa: E402
import layout_split  # noqa: E402
import rules  # noqa: E402

EC2 = "service/Amazon-EC2"
LONG = "a caption far wider than the icon above it"
EXAMPLES = ROOT / "docs" / "examples" / "specs"


def node(i, box, col, row, **kw):
    return {"id": i, "icon": EC2, "label": i.upper(), "in": box, "at": [col, row], **kw}


def sticks_out(**over):
    """A VPC with four nodes in a row above a subnet whose two nodes, on the VPC's first two
    columns, have wide captions: the subnet sets c1 → c2, and the VPC's other two columns
    stick out to the right of everything else."""
    spec = {"name": "t", "mode": "document", "cols": ["c1", "c2", "c3", "c4"], "rows": ["r1", "r2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "sn", "type": "private", "label": "Subnet", "in": "cloud"}],
            "nodes": [node("a", "vpc", "c1", "r1"), node("b", "vpc", "c2", "r1"), node("e", "vpc", "c3", "r1"),
                      node("f", "vpc", "c4", "r1"),
                      node("c", "sn", "c1", "r2", sub=LONG), node("d", "sn", "c2", "r2", sub=LONG)],
            "edges": [{"e": "a -> b"}, {"e": "c -> d"}]}
    spec.update(over)
    return spec


def final(spec, tmp_path, no_check=False):
    result, selection, _ = layout.draw_final(layout_spec.load(spec), "t.yaml", tmp_path / "round.svg", no_check)
    return result, selection


def chosen(spec, tmp_path):
    return layout.draw_selected(layout_spec.load(spec), "t.yaml", tmp_path / "plain.svg")[0]


def test_a_box_another_row_widens_is_drawn_narrower_and_so_is_the_canvas(tmp_path):
    before = chosen(sticks_out(), tmp_path)[0]
    (b, data, _, probs, *_), selection = final(sticks_out(), tmp_path)
    line = next(s for s in selection if s.startswith("compact:"))
    assert "columns c1, c2 split" in line and "`shared: true`" in line
    assert b.geom.canvas_w <= before.geom.canvas_w - layout.COMPACT_MIN
    assert b.geom.canvas_h <= before.geom.canvas_h
    assert b.geom.groups["vpc"].rect.w < before.geom.groups["vpc"].rect.w - 100
    assert b.geom.groups["sn"].rect.w == pytest.approx(before.geom.groups["sn"].rect.w)
    assert layout.problem_count(probs) == 0 and rules.check(b.spec, b.geom, data) == []
    assert b.geom.col_alias == {"c1~1": "c1", "c2~1": "c2"}


def test_shared_columns_keep_the_drawing_as_it_was(tmp_path):
    spec = sticks_out(cols=[{"id": "c1", "shared": True}, {"id": "c2", "shared": True}, "c3", "c4"])
    (b, data, *_), selection = final(spec, tmp_path)
    assert not any(s.startswith("compact:") for s in selection)
    before = chosen(sticks_out(), tmp_path)[0]
    assert (b.geom.canvas_w, b.geom.canvas_h) == (before.geom.canvas_w, before.geom.canvas_h)
    assert b.geom.col_alias == {}


def test_a_split_that_makes_the_canvas_no_narrower_is_not_drawn(tmp_path):
    spec = sticks_out()
    spec["nodes"] = [n for n in spec["nodes"] if n["id"] not in ("e", "f")]      # the subnet is the widest row
    spec["groups"][2]["type"] = "generic"
    assert layout_split.column_classes(layout_spec.load(spec))
    (b, *_), selection = final(spec, tmp_path)
    assert not any(s.startswith("compact:") for s in selection) and b.geom.col_alias == {}


def test_no_check_draws_the_spec_as_written(tmp_path):
    (b, *_), selection = final(sticks_out(), tmp_path, no_check=True)
    assert b.geom.col_alias == {} and not any(s.startswith("compact:") for s in selection)


def test_a_taller_split_drawing_is_refused(tmp_path):
    path = EXAMPLES / "serverless-order-pipeline.layout.yaml"
    result, selection, _ = layout.draw_final(layout_spec.load(path), str(path), tmp_path / "round.svg")
    assert "compact: columns x2, x3 not split, it is taller" in selection
    assert result[0].geom.col_alias == {}


def test_the_cloud_wan_example_is_narrower_and_no_label_lands_on_its_line(tmp_path):
    path = EXAMPLES / "cloudwan-service-insertion.layout.yaml"
    spec = layout_spec.load(path)
    before = layout.draw_selected(spec, str(path), tmp_path / "plain.svg")[0][0]
    (b, data, _, probs, *_), selection, _ = layout.draw_final(spec, str(path), tmp_path / "round.svg")
    assert any(s.startswith("compact: columns sD, dc split") for s in selection)
    assert b.geom.canvas_w <= before.geom.canvas_w - 150 and b.geom.canvas_h <= before.geom.canvas_h
    assert b.geom.groups["iu"].rect.w <= before.geom.groups["iu"].rect.w - 100
    assert layout.labels_on_line(b) == [] and layout.problem_count(probs) == 0
    assert rules.check(b.spec, b.geom, data) == []
    # the split alone pushes the eu "VPC route" label onto its line; nothing else reports it
    split, _ = layout_split.split_tracks(spec)
    (sb, sdata, _, sprobs, *_), _, _ = layout.draw_selected(split, str(path), tmp_path / "split.svg")
    assert layout.labels_on_line(sb) == ["edges[12] eni_e -> fw_e"]
    assert layout.problem_count(sprobs) == 0 and rules.check(sb.spec, sb.geom, sdata) == []
    assert b.spec.col_gaps and b.spec.col_gaps[0][:2] == ("cC", "sD~1")          # room given back under it
    assert b.spec.col_gaps[0][2] < before.geom.cols["sD"] - before.geom.cols["cC"]


def test_messages_name_a_split_column_by_the_spec_column(tmp_path, capsys):
    path = tmp_path / "t.layout.json"
    path.write_text(json.dumps(sticks_out()))
    layout.main([str(path), "-o", str(tmp_path / "t.draft.svg"), "--explain"])
    text = capsys.readouterr().out
    assert "compact: columns c1, c2 split" in text
    assert "x col c1 (Subnet) = " in text or "x col c1 (VPC) = " in text
    assert "~" not in text


def test_a_gap_hint_never_names_a_split_column(tmp_path, monkeypatch):
    (b, data, *_), _ = final(sticks_out(), tmp_path)
    alias = sorted(b.geom.col_alias)[0]
    x = b.geom.cols[alias] + 1
    assert layout.bracket(b.geom, "x", x)[0] == f"col:{alias}"
    monkeypatch.setattr(layout, "where_to_widen", lambda *a, **k: ("x", x))
    iss = layout.CL.Issue("TEXT OVERLAP", "TEXT OVERLAP  a | b", (), None)
    tip = layout.spec_fix(b.spec, b.geom, layout.Problem(iss, [], []))
    assert "~" not in tip and "min_gap_before" not in tip
    assert "cols: {id: c1, shared: true}" in tip
    plain = chosen(sticks_out(), tmp_path)[0]
    tip = layout.spec_fix(plain.spec, plain.geom, layout.Problem(iss, [], []))
    assert "min_gap_before" in tip and "shared" not in tip


def tail_node(data, n=0):
    """The node the tail of edge n is drawn on, or None."""
    d = rules.Drawn.parse(data)
    hit = rules.CL.end_icon(d.points(d.edge_paths[n][0])[0], d.feet)
    return d.icon_node.get(id(hit)) if hit is not None else None


def test_a_split_that_takes_a_node_from_under_a_hand_placed_line_end_is_refused(tmp_path):
    """Review of ab9839a..bfe34cb: `a -> d` by `points` from A's right border. Split, A moves
    left and the tail comes to lie 2px from B: the line reads B → D, with no check problem
    and no rule violation (F4 looks at arrowheads, LOOSE END passes an end on any node)."""
    spec = sticks_out()
    spec["edges"] = [{"e": "a -> d", "points": [[198, 111], [220, 111], [220, 192], [442, 192], [442, 212]]},
                     {"e": "c -> d"}]
    before = chosen(spec, tmp_path)
    assert tail_node(before[1]) == "a"
    (b, data, *_), selection = final(spec, tmp_path)
    assert tail_node(data) == "a"
    assert b.geom.canvas_w == before[0].geom.canvas_w and b.geom.col_alias == {}
    assert any(s.startswith("compact: columns c1, c2 not split, a line end comes off") for s in selection)


def test_a_split_that_leaves_a_badge_row_no_clear_place_is_refused(tmp_path):
    """Review of ab9839a..bfe34cb: the row of badges 1–2 at a step_at point is clear in the
    drawing as chosen; split, the piece is too short for it and the router warns, with no
    check problem and no rule violation."""
    spec = sticks_out()
    spec["edges"][0] = {"e": "a -> b", "step": [1, 2], "step_at": ["a.cx+46", 75]}
    spec["note"] = {"steps": [["A → B", "one"], ["A → B", "two"]]}
    before = chosen(spec, tmp_path)[0]
    assert not [w for w in before.warnings if "step_at puts badges" in w]
    (b, *_), selection = final(spec, tmp_path)
    assert not [w for w in b.warnings if "step_at puts badges" in w]
    assert b.geom.canvas_w == before.geom.canvas_w
    assert any(s.startswith("compact: columns c1, c2 not split, a badge lands") for s in selection)
