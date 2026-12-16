"""Compact containers (v1.4.0): layout.shrink_feedback takes back the room feedback rounds
added and the chosen drawing does not need, judged like every other replacement."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import layout  # noqa: E402
import layout_spec  # noqa: E402
import layout_text  # noqa: E402
from layout_model import Requirement  # noqa: E402

EC2 = "service/Amazon-EC2"


def row(n=12):
    """One row of `n` nodes in a document: wider than the 1200px column, so its text is
    under the target and a narrower canvas is larger text."""
    cols = [f"c{i}" for i in range(1, n + 1)]
    return {"name": "t", "mode": "document", "cols": cols, "rows": ["r1"],
            "groups": [{"id": "cloud", "type": "cloud"}],
            "nodes": [{"id": f"n{i}", "icon": EC2, "label": f"Node number {i}", "in": "cloud", "at": [c, "r1"]}
                      for i, c in enumerate(cols, 1)],
            "edges": [{"e": f"n{i} -> n{i + 1}"} for i in range(1, n)]}


def widened(spec, tmp_path, *reqs):
    """The chosen drawing of `spec`, drawn again with `reqs` as if feedback had added them."""
    (b, data, fixed, probs, rnd, used, skipped), _, guard = layout.draw_selected(
        layout_spec.load(spec), "t.yaml", tmp_path / "plain.svg")
    place = b.nb.place if b.nb.place != "none" else None
    used = list(used) + list(reqs)
    with layout_text.font_context(b.spec.font_factor, b.spec.font_steps):
        wb = layout.build(b.spec, used, dict(skipped), place, "t.yaml", avoid_headers=b.avoid_headers,
                          decisions=b.decisions)
        wd, wfixed = layout.fixed_build(wb, tmp_path / "wide.svg", guard)
        wprobs = guard.problems(wd)
    return b, (wb, wd, wfixed, wprobs, rnd, used, skipped), guard


def room(a, b, d):
    return Requirement("x", f"col:{a}", f"col:{b}", float(d), "test: room a round added", "edge:0")


def shrink(result, guard, tmp_path):
    return layout.shrink_feedback(result, "t.yaml", tmp_path / "shrink.svg", guard)


def test_room_the_drawing_does_not_need_is_dropped(tmp_path):
    plain, wide, guard = widened(row(), tmp_path, room("c2", "c3", 400), room("c7", "c8", 300))
    assert wide[0].geom.canvas_w > plain.geom.canvas_w + 300
    (b, data, _, probs, _, used, _), line = shrink(wide, guard, tmp_path)
    assert b.geom.canvas_w == pytest.approx(plain.geom.canvas_w) and b.geom.canvas_h <= wide[0].geom.canvas_h
    assert not any(r.why.startswith("test:") for r in used)
    assert layout.problem_count(probs) <= layout.problem_count(wide[3])
    assert line.startswith("feedback: ") and "2 dropped" in line
    assert f"→ {int(b.geom.canvas_w)}×{int(b.geom.canvas_h)}" in line
    assert layout.drawn_text(b.spec, data)[0][0] > layout.drawn_text(wide[0].spec, wide[1])[0][0]


def test_a_drawing_with_its_text_at_the_target_is_left_alone(tmp_path, monkeypatch):
    _, wide, guard = widened(row(3), tmp_path, room("c1", "c2", 400))
    monkeypatch.setattr(layout, "build", lambda *a, **k: pytest.fail("no redraw"))
    assert shrink(wide, guard, tmp_path) == (wide, None)


def test_a_drawing_without_added_room_is_left_alone(tmp_path, monkeypatch):
    _, same, guard = widened(row(), tmp_path)
    assert not same[5]
    monkeypatch.setattr(layout, "build", lambda *a, **k: pytest.fail("no redraw"))
    assert shrink(same, guard, tmp_path) == (same, None)


def test_room_that_keeps_a_label_off_its_line_is_narrowed_only_as_far_as_it_holds(tmp_path, monkeypatch):
    plain, wide, guard = widened(row(), tmp_path, room("c2", "c3", 400))
    least = plain.geom.cols["c3"] - plain.geom.cols["c2"]
    assert least < 250
    monkeypatch.setattr(layout, "labels_on_line",
                        lambda b: ["x"] if b.geom.cols["c3"] - b.geom.cols["c2"] < 250 else [])
    (b, *_, used, _), line = shrink(wide, guard, tmp_path)
    got = b.geom.cols["c3"] - b.geom.cols["c2"]
    assert 250 <= got < 250 + layout.WIDEN
    assert [r.d for r in used if r.why.startswith("test:")] == [got] and got % layout.WIDEN == 0
    assert "1 narrowed" in line and "dropped" not in line


@pytest.mark.parametrize("worse", ["problems", "violations", "shapes"])
def test_a_redraw_that_is_worse_keeps_the_room(tmp_path, monkeypatch, worse):
    _, wide, guard = widened(row(), tmp_path, room("c2", "c3", 400))
    first = wide[0]
    if worse == "problems":
        count = layout.problem_count
        monkeypatch.setattr(layout, "problem_count", lambda probs: count(probs) + (probs is not wide[3]))
    elif worse == "violations":
        check = guard.check
        monkeypatch.setattr(guard, "check", lambda spec, geom, data: (
            check(spec, geom, data) + ([] if geom is first.geom else [check_violation(), check_violation()])))   # FIT goes, two come
    else:
        monkeypatch.setattr(layout, "shape_misses", lambda b: 0 if b is first else 1)
    assert shrink(wide, guard, tmp_path) == (wide, None)


def check_violation():
    import rules
    return rules.Violation("R-label", ("edge:0",), "a violation only the redraw has", tier=1, code="L1")


def test_the_redraws_are_bounded(tmp_path, monkeypatch):
    reqs = [room(f"c{i}", f"c{i + 1}", 400) for i in range(1, 11)]
    _, wide, guard = widened(row(), tmp_path, *reqs)
    monkeypatch.setattr(layout, "labels_on_line", lambda b: [] if b is wide[0] else ["x"])   # nothing passes
    build, n = layout.build, []
    monkeypatch.setattr(layout, "build", lambda *a, **k: n.append(1) or build(*a, **k))
    assert shrink(wide, guard, tmp_path) == (wide, None)
    assert len(n) == layout.SHRINK_BUILDS


# review of ab9839a..bfe34cb

def tail_node(data, n):
    """The node the tail of edge n is drawn on, or None."""
    import rules
    d = rules.Drawn.parse(data)
    hit = rules.CL.end_icon(d.points(d.edge_paths[n][0])[0], d.feet)
    return d.icon_node.get(id(hit)) if hit is not None else None


def test_room_that_keeps_a_node_under_a_hand_placed_line_end_stays(tmp_path):
    """`n4 -> n1` by `points`, its tail where N4 is with one column's width of added room
    before it. Without the room N5 stands there: the tail is on a node (no LOOSE END), the
    arrowhead where it was (no F4), and the line reads N5 → N1."""
    g = layout.draw_selected(layout_spec.load(row()), "t.yaml", tmp_path / "first.svg")[0][0].geom
    pitch = g.cols["c5"] - g.cols["c4"]
    x, x1, top = g.cols["c4"] + pitch, g.cols["c1"], g.nodes["n4"].icon.y0
    spec = row()
    spec["edges"].append({"e": "n4 -> n1", "points": [[x, top], [x, top - 14], [x1, top - 14], [x1, top]]})
    n = len(spec["edges"]) - 1
    _, wide, guard = widened(spec, tmp_path, room("c3", "c4", 2 * pitch))
    assert tail_node(wide[1], n) == "n4"
    (b, data, *_), _ = shrink(wide, guard, tmp_path)
    assert tail_node(data, n) == "n4"
    assert b.geom.cols["c4"] - b.geom.cols["c3"] > pitch


def test_a_redraw_with_a_badge_newly_unclear_keeps_the_room(tmp_path, monkeypatch):
    _, wide, guard = widened(row(), tmp_path, room("c2", "c3", 400))
    build = layout.build

    def unclear(*a, **k):
        b = build(*a, **k)
        b.warnings.append("edges[0] n1 -> n2: step_at puts badges 1–2 in a row from (1,1) along the line, "
                          "where one is not clear of a line, an icon, a text or the canvas edge; move the point")
        return b

    monkeypatch.setattr(layout, "build", unclear)
    assert shrink(wide, guard, tmp_path) == (wide, None)
