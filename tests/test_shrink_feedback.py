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


# AZ gaps and height: a document's AZ gap is a starting value, and height alone is a gain

AZ_PAIR = ("az1", "az2")


def stacked(col="side", edges=(), cols=("app", "side"), mode="document", mid="Resolver"):
    """A VPC with two stacked AZ boxes (an EC2 each on `app`) and a node of the VPC on the
    row between them, on `col`."""
    return {"name": "t", "mode": mode, "cols": list(cols), "rows": ["az1", "main", "az2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "az1", "type": "az", "label": "Availability Zone 1", "in": "vpc"},
                       {"id": "az2", "type": "az", "label": "Availability Zone 2", "in": "vpc"}],
            "nodes": [{"id": "e1", "icon": EC2, "label": "EC2", "in": "az1", "at": ["app", "az1"]},
                      {"id": "e2", "icon": EC2, "label": "EC2", "in": "az2", "at": ["app", "az2"]},
                      {"id": "mid", "icon": EC2, "label": mid, "in": "vpc", "at": [col, "main"]}],
            "edges": list(edges)}


def beside():
    """The node beside the AZ boxes, a labelled line to each EC2: nothing is in the gap."""
    return stacked(edges=[{"e": "mid -> e1", "label": "HTTPS"}, {"e": "mid -> e2", "label": "HTTPS"}])


def through():
    """An endpoint's box over both EC2s, and its line to the node beside the AZ boxes: the
    line leaves the box between the AZs, past a second column of theirs, with a label and
    a step badge that need room there."""
    spec = stacked(cols=("app", "db", "side"), edges=[{"e": "inb -> mid", "step": 1, "label": "DNS query"}])
    spec["cols"][2] = {"id": "side", "min_gap_before": 200}      # the node's icon clear of the AZ boxes' x range
    spec["groups"].append({"id": "inb", "type": "generic", "label": "Inbound endpoint", "over": ["e1", "e2"]})
    spec["nodes"] += [{"id": f"d{i}", "icon": EC2, "label": "Database", "in": f"az{i}", "at": ["db", f"az{i}"]}
                      for i in (1, 2)]
    spec["note"] = {"summary": "One step.", "steps": [["endpoint → Resolver:", "an ENI per AZ"]]}
    return spec


def az_gap(b):
    return b.geom.groups["az2"].rect.y0 - b.geom.groups["az1"].rect.y1


def test_an_az_gap_nothing_needs_is_taken_back(tmp_path):
    mc = layout_spec.load(beside()).const
    chosen, _, guard = layout.draw_selected(layout_spec.load(beside()), "t.yaml", tmp_path / "first.svg")
    first = chosen[0]
    assert az_gap(first) == pytest.approx(mc.az_gap) and first.geom.az_gaps == ((AZ_PAIR, mc.az_gap),)
    assert layout.drawn_text(first.spec, chosen[1])[0][0] >= layout.drawn_text(first.spec, chosen[1])[0][2]
    (b, data, _, probs, *_), line = shrink(chosen, guard, tmp_path)
    assert az_gap(b) == pytest.approx(mc.sibling_gap)
    assert b.decisions.az_gap == ((*AZ_PAIR, float(mc.sibling_gap)),)
    assert b.geom.canvas_h == pytest.approx(first.geom.canvas_h - (mc.az_gap - mc.sibling_gap))
    assert b.geom.canvas_w <= first.geom.canvas_w
    assert layout.drawn_text(b.spec, data)[0][0] >= layout.drawn_text(first.spec, chosen[1])[0][0]
    assert layout.problem_count(probs) <= layout.problem_count(chosen[3])
    assert len(guard.check(b.spec, b.geom, data)) <= len(guard.check(first.spec, first.geom, chosen[1]))
    assert line == (f"az gap: room between stacked AZ boxes taken back where the drawing holds without it "
                    f"(az1 | az2 110 → 16; {int(first.geom.canvas_w)}×{int(first.geom.canvas_h)} → "
                    f"{int(b.geom.canvas_w)}×{int(b.geom.canvas_h)})")


def test_an_az_gap_a_line_with_its_label_and_badge_needs_is_kept_as_far_as_they_need(tmp_path, monkeypatch):
    import dataclasses
    mc = layout_spec.load(through()).const
    chosen, _, guard = layout.draw_selected(layout_spec.load(through()), "t.yaml", tmp_path / "first.svg")
    first, used, skipped = chosen[0], chosen[5], chosen[6]
    assert first.geom.az_gaps == ((AZ_PAIR, mc.az_gap),)
    # with the sibling gap the line loses its shape and the check has more to say
    tight = layout.build(first.spec, used, dict(skipped), first.nb.place, "t.yaml", avoid_headers=first.avoid_headers,
                         decisions=dataclasses.replace(first.decisions, az_gap=((*AZ_PAIR, float(mc.sibling_gap)),)))
    with layout_text.font_context(first.spec.font_factor, first.spec.font_steps):
        tight_probs = guard.problems(layout.fixed_build(tight, tmp_path / "tight.svg", guard)[0])
    assert tight.geom.canvas_h < first.geom.canvas_h
    assert layout.problem_count(tight_probs) > layout.problem_count(chosen[3]) \
        or layout.shape_misses(tight) > layout.shape_misses(first)
    assert layout.az_candidates(first) == [AZ_PAIR]             # the pair really is tried
    build, asked = layout.build, []
    monkeypatch.setattr(layout, "build", lambda *a, **k: asked.append(k["decisions"].az_gap) or build(*a, **k))
    (b, data, _, probs, *_), line = shrink(chosen, guard, tmp_path)
    assert asked[0] == ((*AZ_PAIR, float(mc.sibling_gap)),)     # 16px first, and refused
    kept = dict((g[:2], g[2]) for g in b.decisions.az_gap).get(AZ_PAIR, mc.az_gap)
    assert kept > mc.sibling_gap and az_gap(b) >= kept
    assert b.geom.rows["main"] - b.geom.groups["az1"].rect.y1 >= kept / 2
    assert layout.problem_count(probs) <= layout.problem_count(chosen[3])
    assert layout.shape_misses(b) <= layout.shape_misses(first)
    assert not layout.badge_warnings(b) - layout.badge_warnings(first)
    assert not layout.labels_on_line(b)
    assert b.geom.canvas_w <= first.geom.canvas_w and b.geom.canvas_h <= first.geom.canvas_h


@pytest.mark.parametrize("spec", [
    stacked(col="app", edges=[{"e": "mid -> e1"}, {"e": "mid -> e2"}], mid="Application Load Balancer"),
    dict(stacked(col="left", cols=("left", "app")),
         nodes=stacked(col="left")["nodes"] + [{"id": "pin", "icon": EC2, "label": "Pinned", "in": "vpc",
                                                "xy": ["col.app", "row.main"]}]),
], ids=["on a column the AZ boxes cover", "an xy node outside the AZ boxes"])
def test_an_az_gap_with_a_node_standing_in_it_is_not_tried(tmp_path, monkeypatch, spec):
    chosen, _, guard = layout.draw_selected(layout_spec.load(spec), "t.yaml", tmp_path / "first.svg")
    assert chosen[0].geom.az_gaps == () and az_gap(chosen[0]) >= chosen[0].spec.const.az_gap
    monkeypatch.setattr(layout, "build", lambda *a, **k: pytest.fail("no redraw"))
    assert shrink(chosen, guard, tmp_path) == (chosen, None)


def test_a_slide_keeps_its_az_gap(tmp_path, monkeypatch):
    chosen, _, guard = layout.draw_selected(layout_spec.load(stacked(mode="slide")), "t.yaml", tmp_path / "first.svg")
    assert chosen[0].geom.az_gaps
    build, seen = layout.build, []
    monkeypatch.setattr(layout, "build", lambda *a, **k: seen.append(k["decisions"].az_gap) or build(*a, **k))
    (b, *_), _ = shrink(chosen, guard, tmp_path)
    assert not any(seen) and b.decisions.az_gap == ()


def test_the_az_redraws_are_bounded(tmp_path, monkeypatch):
    chosen, _, guard = layout.draw_selected(layout_spec.load(beside()), "t.yaml", tmp_path / "first.svg")
    monkeypatch.setattr(layout, "shape_misses", lambda b: 0 if b is chosen[0] else 1)     # nothing passes
    build, n = layout.build, []
    monkeypatch.setattr(layout, "build", lambda *a, **k: n.append(1) or build(*a, **k))
    assert shrink(chosen, guard, tmp_path) == (chosen, None)
    steps = -(-(chosen[0].spec.const.az_gap - chosen[0].spec.const.sibling_gap) // layout.WIDEN)
    assert 1 < len(n) <= min(layout.AZ_BUILDS, 1 + steps.bit_length())


def two_rows():
    """Two rows of three nodes in a document: narrow, so its text meets the target."""
    spec = row(3)
    spec["rows"] = ["r1", "r2"]
    spec["nodes"] += [{"id": f"m{i}", "icon": EC2, "label": f"Lower {i}", "in": "cloud", "at": [f"c{i}", "r2"]}
                      for i in (1, 2, 3)]
    return spec


def test_a_document_with_its_text_at_the_target_gets_the_height_back(tmp_path):
    tall = Requirement("y", "row:r1", "row:r2", 400.0, "test: room a round added", "edge:0")
    wide_x = room("c1", "c2", 400)
    plain, wide, guard = widened(two_rows(), tmp_path, wide_x, tall)
    actual, _, target, _ = layout.drawn_text(wide[0].spec, wide[1])[0]
    assert actual >= target and wide[0].geom.canvas_h > plain.geom.canvas_h + 200
    (b, data, _, probs, _, used, _), line = shrink(wide, guard, tmp_path)
    assert b.geom.canvas_h == pytest.approx(plain.geom.canvas_h)
    assert used == [wide_x]                 # width is no gain here: the room on x is not tried
    assert b.geom.canvas_w == pytest.approx(wide[0].geom.canvas_w)
    assert layout.drawn_text(b.spec, data)[0][0] >= actual
    assert layout.problem_count(probs) <= layout.problem_count(wide[3])
    assert line.startswith("feedback: ") and "1 dropped" in line


def test_a_taken_back_az_gap_keeps_its_rows_between_the_boxes():
    import layout_solve
    for mode in ("document", "slide"):
        spec = layout_spec.load(stacked(mode=mode))
        mc = spec.const
        for asked, got in ((0.0, mc.sibling_gap), (48.0, 48.0), (500.0, mc.az_gap)):
            g = layout_solve.solve(spec, [], decisions=layout_solve.Decisions(az_gap=((*AZ_PAIR, asked),)))
            top, bottom = g.groups["az1"].rect.y1, g.groups["az2"].rect.y0
            assert bottom - top >= got - 1e-6 and g.az_gaps == ((AZ_PAIR, got),)
            assert top + got / 2 - 1e-6 <= g.rows["main"] <= bottom - got / 2 + 1e-6


# review of d5f259a: what the check and the rules do not see in a redraw with a smaller AZ gap

def final(spec, tmp_path):
    """(the chosen drawing, the one draw_final writes, its selection lines)."""
    chosen, _, _ = layout.draw_selected(layout_spec.load(spec), "t.yaml", tmp_path / "first.svg")
    result, lines, _ = layout.draw_final(layout_spec.load(spec), "t.yaml", tmp_path / "final.svg")
    return chosen, result, lines


def crossing():
    """Two nodes of the VPC left and right of the AZ boxes, joined by `points` over a piece
    34px above their row: under the upper AZ at the full gap, through it at the sibling gap."""
    spec = stacked(col="left", cols=("left", "app", "right"), edges=[
        {"e": "mid -> far", "points": [["mid.cx", "mid.y0"], ["mid.cx", "row.main-34"],
                                       ["far.cx", "row.main-34"], ["far.cx", "far.y0"]]}])
    spec["cols"] = ["left", {"id": "app", "min_gap_before": 200}, {"id": "right", "min_gap_before": 200}]
    spec["nodes"].append({"id": "far", "icon": EC2, "label": "End", "in": "vpc", "at": ["right", "main"]})
    return spec


def not_tried(spec, tmp_path, monkeypatch, what):
    """The chosen drawing of `spec` has an AZ pair to try, and shrink_feedback leaves it as
    chosen without a redraw, saying which keys place by coordinates."""
    chosen, _, guard = layout.draw_selected(layout_spec.load(spec), "t.yaml", tmp_path / "first.svg")
    assert layout.az_candidates(chosen[0]) == [AZ_PAIR]
    monkeypatch.setattr(layout, "build", lambda *a, **k: pytest.fail("no redraw"))
    assert shrink(chosen, guard, tmp_path) == (
        chosen, f"az gap: not tried, the spec places {what} by coordinates")


def test_a_raw_line_that_would_newly_run_through_a_box_gets_no_height_take_back(tmp_path, monkeypatch):
    """crossing()'s line as a `raw` polyline: at the sibling gap its piece 34px above the
    row would run through the upper AZ, and nothing compares raw lines across redraws."""
    spec = crossing()
    spec["edges"] = []
    spec["raw"] = [{"layer": "above", "svg": '<polyline points="{mid.cx},{mid.y0} {mid.cx},{row.main-34} '
                    '{far.cx},{row.main-34} {far.cx},{far.y0}" fill="none" stroke="#545B64"/>'}]
    not_tried(spec, tmp_path, monkeypatch, "raw")


def placed_badge():
    """A line in the lower AZ with its step badge placed by a point just above it."""
    spec = stacked(cols=("app", "remote", "side"), edges=[{"e": "e2 -> end", "step": 1, "step_at": [198, 343]}])
    spec["cols"][1] = {"id": "remote", "min_gap_before": 220}
    spec["nodes"].append({"id": "end", "icon": EC2, "label": "Database", "in": "az2", "at": ["remote", "az2"]})
    spec["note"] = {"summary": "One step.", "steps": [["Step:", "test"]], "place": "panel"}
    return spec


def test_a_placed_badge_beside_a_raw_line_gets_no_height_take_back(tmp_path, monkeypatch):
    """A step badge placed by a point just above its line, and a raw vertical line beside
    it that joins the line's net: a redraw moves the line from under the badge, and the
    raw line keeps the badge "by its net"."""
    spec = placed_badge()
    spec["cols"][2] = {"id": "side", "min_gap_before": 180}
    spec["raw"] = [{"layer": "above", "svg": '<line x1="214" y1="{row.az2}" x2="214" y2="338" stroke="#545B64"/>'}]
    not_tried(spec, tmp_path, monkeypatch, "raw, step_at")


def test_a_line_by_points_gets_no_height_take_back(tmp_path, monkeypatch):
    not_tried(crossing(), tmp_path, monkeypatch, "points")


def test_coordinate_placed_names_each_key_once():
    assert layout.coordinate_placed(layout_spec.load(beside())) == []
    spec = beside()
    spec["edges"][0]["label_at"] = {"x": "mid.cx", "y": "mid.y0-20"}
    spec["nodes"].append({"id": "pin", "icon": EC2, "label": "Pinned", "in": "vpc", "xy": ["mid.cx+120", "mid.cy"]})
    assert layout.coordinate_placed(layout_spec.load(spec)) == ["label_at", "xy"]
    spec = beside()
    for e in spec["edges"]:
        e["label_at"] = "left"                          # a side word is the router's to place
    assert layout.coordinate_placed(layout_spec.load(spec)) == []


def test_a_document_at_its_target_that_places_by_coordinates_keeps_its_row_room(tmp_path, monkeypatch):
    spec = two_rows()
    spec["raw"] = [{"layer": "above", "svg": '<line x1="{n1.cx}" y1="{n1.y1}" x2="{n1.cx}" y2="{m1.y0}" stroke="#545B64"/>'}]
    tall = Requirement("y", "row:r1", "row:r2", 400.0, "test: room a round added", "edge:0")
    _, wide, guard = widened(spec, tmp_path, tall)
    monkeypatch.setattr(layout, "build", lambda *a, **k: pytest.fail("no redraw"))
    assert shrink(wide, guard, tmp_path) == (
        wide, "feedback: room on y not taken back, the spec places raw by coordinates")


def test_boxes_crossed_names_the_boxes_a_line_runs_through(tmp_path):
    chosen, _, _ = layout.draw_selected(layout_spec.load(beside()), "t.yaml", tmp_path / "first.svg")
    crossed = layout.boxes_crossed(chosen[1])
    assert {(0, "az1"), (1, "az2")} <= crossed and not {(0, "az2"), (1, "az1")} & crossed


def test_a_redraw_with_a_label_pushed_off_its_side_keeps_the_az_gap(tmp_path):
    spec = beside()
    for e in spec["edges"]:
        e.update(label="TLS connection", label_at="left")
    chosen, (b, *_), _ = final(spec, tmp_path)
    assert chosen[0].geom.az_gaps and not any("went right of its line" in w for w in chosen[0].warnings)
    assert not any("went right of its line" in w for w in b.warnings)
    assert not layout.warning_kinds(b) - layout.warning_kinds(chosen[0])


def test_warning_kinds_are_per_line_and_blind_to_coordinates():
    class B:
        warnings = ["edges[0] a -> b: no clear spot for badge 1; placed at (466,203)", "note: text past the canvas"]
    class C:
        warnings = ["edges[0] a -> b: no clear spot for badge 1; placed at (12.5,-3)",
                    "edges[1] a -> c: no clear spot for badge 2; placed at (466,203)"]
    assert layout.warning_kinds(C) - layout.warning_kinds(B) == {
        ("edges[1] a -> c", "no clear spot for badge #; placed at (#,#)")}


@pytest.mark.parametrize("rows, pin", [
    (["az1", "main", "az2"], ["col.pincol", "row.main"]),               # a row a grid node uses
    (["pinrow", "az1", "main", "az2"], ["col.pincol", "row.pinrow"]),   # a row of its own
], ids=["used row", "unused row"])
def test_an_xy_node_of_the_vpc_outside_the_az_boxes_keeps_the_full_gap(tmp_path, rows, pin):
    spec = stacked(cols=("app", "side", "pincol"))
    spec["rows"] = rows
    spec["nodes"].append({"id": "pin", "icon": EC2, "label": "Pinned", "in": "vpc", "xy": pin})
    chosen, (b, *_), lines = final(spec, tmp_path)
    assert chosen[0].geom.az_gaps == () and b.decisions.az_gap == ()
    assert az_gap(b) >= b.spec.const.az_gap and not any(l.startswith("az gap:") for l in lines)


def test_a_node_drawn_between_the_az_boxes_on_another_column_keeps_the_full_gap(tmp_path, monkeypatch):
    """No edges: `app` and `side` solve to one x, and the node on `side` stands between the
    AZ boxes. The solve calls the pair open (other column); the drawing says otherwise."""
    chosen, _, guard = layout.draw_selected(layout_spec.load(stacked()), "t.yaml", tmp_path / "first.svg")
    b = chosen[0]
    assert b.geom.cols["app"] == b.geom.cols["side"] and b.geom.az_gaps
    other = layout.draw_selected(layout_spec.load(beside()), "t.yaml", tmp_path / "b.svg")[0][0]
    with monkeypatch.context() as m:
        m.setattr(layout, "build", lambda *a, **k: pytest.fail("no redraw"))
        assert shrink(chosen, guard, tmp_path) == (chosen, None)
    assert layout.az_candidates(b) == [] and layout.az_candidates(other) == [AZ_PAIR]


def three_az(ids=("z", "a", "b")):
    """Three stacked AZ boxes, top to bottom `ids`, a node of the VPC beside each gap, a
    labelled line from each to the EC2 above it."""
    rows = ["r1", "g1", "r2", "g2", "r3"]
    spec = {"name": "t", "mode": "document", "cols": ["app", "side"], "rows": rows,
            "groups": [{"id": "cloud", "type": "cloud"}, {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"}],
            "nodes": [], "edges": []}
    for i, gid in enumerate(ids):
        spec["groups"].append({"id": gid, "type": "az", "label": f"Availability Zone {i + 1}", "in": "vpc"})
        spec["nodes"].append({"id": f"e{i}", "icon": EC2, "label": "EC2", "in": gid, "at": ["app", rows[2 * i]]})
    for i in (0, 1):
        spec["nodes"].append({"id": f"s{i}", "icon": EC2, "label": "Resolver", "in": "vpc", "at": ["side", rows[2 * i + 1]]})
        spec["edges"].append({"e": f"s{i} -> e{i}", "label": "HTTPS"})
    return spec


def test_az_pairs_go_top_to_bottom_whatever_their_ids(tmp_path):
    chosen, _, guard = layout.draw_selected(layout_spec.load(three_az()), "t.yaml", tmp_path / "first.svg")
    assert [p for p, _ in chosen[0].geom.az_gaps] == [("z", "a"), ("a", "b")]
    assert layout.az_candidates(chosen[0]) == [("z", "a"), ("a", "b")]


def test_the_az_budget_is_one_for_all_pairs_and_the_feedback_room_has_its_own(tmp_path, monkeypatch):
    tall = Requirement("y", "row:r1", "row:g1", 400.0, "test: room a round added", "edge:0")
    _, wide, guard = widened(three_az(), tmp_path, tall)
    start = wide[0].decisions.az_gap
    assert len(layout.az_candidates(wide[0])) == 2
    monkeypatch.setattr(layout, "AZ_BUILDS", 3)
    monkeypatch.setattr(layout, "SHRINK_BUILDS", 2)
    monkeypatch.setattr(layout, "shape_misses", lambda b: 0 if b is wide[0] else 1)       # nothing passes
    build, az, room_ = layout.build, [], []
    monkeypatch.setattr(layout, "build", lambda spec, reqs, *a, **k: (
        az if k["decisions"].az_gap != start else room_).append(list(reqs)) or build(spec, reqs, *a, **k))
    assert shrink(wide, guard, tmp_path) == (wide, None)
    assert len(az) == 3                 # one pair alone would end its bisection in 4: the budget stops both
    assert len(room_) == 2 and all(tall not in r or r[r.index(tall)].d < 400 for r in room_)
