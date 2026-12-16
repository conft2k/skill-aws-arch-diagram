"""Two flows that share lines in one drawing (ticket 07): `step: [4, 7]` puts a badge of
each flow on a line, the `request:` FLOW check accepts it, and the note takes a summary
line and a `{flow: "name"}` heading per flow with its step rows."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_layout as checker  # noqa: E402
import layout  # noqa: E402
import layout_const as K  # noqa: E402
import layout_model as M  # noqa: E402
import layout_note  # noqa: E402
import layout_spec  # noqa: E402
import layout_story as S  # noqa: E402
import rules  # noqa: E402

EC2 = "service/Amazon-EC2"
SVG = f"{{{layout.SVG_NS}}}"


def chain(edges, rows, nodes="abc", **more):
    """EC2 nodes a, b, c … in a row inside a Cloud, the given edges and note."""
    note = rows if isinstance(rows, dict) else {"steps": rows}
    return dict({"name": "t", "cols": [f"c{i}" for i in range(len(nodes))], "rows": ["r"],
                 "groups": [{"id": "cloud", "type": "cloud"}],
                 "nodes": [{"id": n, "icon": EC2, "label": n.upper(), "in": "cloud", "at": [f"c{i}", "r"]}
                           for i, n in enumerate(nodes)],
                 "edges": edges, "note": note}, **more)


def hops(n):
    return [[f"hop {k}:", f"text {k}"] for k in range(1, n + 1)]


def drawn(tmp_path, spec):
    """(loaded spec, check problems, rule violations, SVG root) of the engine's draft."""
    sp = layout_spec.load(spec)
    result = layout.render_readable(sp, "t.yaml", tmp_path / "round.svg")
    root = ET.fromstring(result[1])
    b = result[0]
    return b.spec, [p.msg for p in checker.run_checks(root)], rules.check(b.spec, b.geom, result[1]), root


def badges(root, owner=None):
    """{digit: (cx, cy)} of the step badges drawn on lines (not the legend's)."""
    out = {}
    for g in root.iter(f"{SVG}g"):
        gid = g.get("id") or ""
        if not (gid.startswith("edge:") and gid.endswith(":badge")) or (owner is not None and gid != f"{owner}:badge"):
            continue
        circles = [c for c in g.iter(f"{SVG}circle")]
        digits = [t for t in g.iter(f"{SVG}text") if (t.text or "").isdigit()]
        for c in circles:
            cx, cy = float(c.get("cx")), float(c.get("cy"))
            d = min(digits, key=lambda t: abs(float(t.get("x")) - cx) + abs(float(t.get("y")) - cy))
            out[d.text] = (cx, cy)
    return out


# ---- 1: a list of badge numbers on one line

def test_step_list_loads_as_one_badge_per_number():
    sp = layout_spec.load(chain([{"e": "a -> b", "step": [2, 1]}, {"e": "b -> c", "step": 3}], hops(3)))
    assert [e.step_nums for e in sp.edges] == [(1, 2), (3,)]
    assert (sp.edges[0].step, sp.edges[0].step_more) == (1, (2,))


def test_steps_per_instance_take_lists():
    spec = chain([{"e": "a -> b, c", "steps": {"b": [1, 2], "c": 3}}], hops(3))
    assert [e.step_nums for e in layout_spec.load(spec).edges] == [(1, 2), (3,)]


@pytest.mark.parametrize("value", [[1, 1], [], [0, 1], [1, "2"]])
def test_step_list_needs_different_badge_numbers(value):
    with pytest.raises(layout_spec.SpecError) as err:
        layout_spec.load(chain([{"e": "a -> b", "step": value}], hops(1)))
    assert "step: expected a badge number ≥ 1" in str(err.value)


def test_every_number_of_a_list_needs_its_legend_row_and_the_reverse():
    with pytest.raises(layout_spec.SpecError) as err:
        layout_spec.load(chain([{"e": "a -> b", "step": [1, 3]}], hops(2)))
    assert "step 3: note.steps has only 2 rows" in str(err.value) and "no edge has step 2" in str(err.value)


@pytest.mark.parametrize("label", [None, "HTTPS :443"])
def test_a_step_list_draws_its_badges_apart_in_number_order(tmp_path, label):
    edge = dict({"e": "a -> b", "step": [1, 2]}, **({"label": label} if label else {}))
    sp, problems, violations, root = drawn(tmp_path, chain([edge, {"e": "b -> c", "step": 3}], hops(3)))
    assert problems == [] and violations == []
    on = badges(root, "edge:0")
    assert sorted(on) == ["1", "2"]
    (x1, y1), (x2, y2) = on["1"], on["2"]
    assert y1 == y2 and x2 - x1 >= 2 * K.BADGE_R + 4          # side by side, left to right, clear of each other
    assert sorted(badges(root)) == ["1", "2", "3"]


def test_a_step_list_on_a_vertical_line_reads_downward(tmp_path):
    spec = {"name": "t", "cols": ["c"], "rows": ["r1", {"id": "r2", "min_gap_before": 160}],
            "groups": [{"id": "cloud", "type": "cloud"}],
            "nodes": [{"id": "a", "icon": EC2, "label": "A", "in": "cloud", "at": ["c", "r1"]},
                      {"id": "b", "icon": EC2, "label": "B", "in": "cloud", "at": ["c", "r2"]}],
            "edges": [{"e": "a -> b", "step": [1, 2]}], "note": {"steps": hops(2)}}
    _, problems, violations, root = drawn(tmp_path, spec)
    assert problems == [] and violations == []
    on = badges(root, "edge:0")
    assert on["1"][0] == on["2"][0] and on["2"][1] - on["1"][1] >= 2 * K.BADGE_R + 4


# ---- 2: the request's FLOW check on a line two flows share

def request(spec, flows):
    spec.request = NS(medium=None, src="request", items=[],
                      flows=[NS(what=w, path=list(p), steps=tuple(s), src=f"request.flows[{i}]")
                             for i, (w, p, s) in enumerate(flows)])
    return spec


def test_a_line_on_two_flows_paths_carries_a_badge_of_each():
    sp = layout_spec.load(chain([{"e": "a -> b", "step": 1}, {"e": "b <-> c", "step": [2, 3]},
                                 {"e": "c -> d", "step": 4}], hops(4), nodes="abcd"))
    problems, line = S.request_check(request(sp, [("one", "abc", (1, 2)), ("two", "bcd", (3, 4))]))
    assert problems == []
    assert line == ("request: 0/0 items drawn; flows 2/2 follow their paths; "
                    "flow 1: a → c, steps 1–2; flow 2: b → d, steps 3–4")
    assert S.step_breaks(sp) == []
    assert [ln.split(";")[0] for ln in S.step_echo(sp)[2:4]] == ["  2: edges[1] (B ↔ C)", "  3: edges[1] (B ↔ C)"]


def test_a_shared_line_with_only_the_other_flows_badge_is_still_reported():
    sp = layout_spec.load(chain([{"e": "a -> b", "step": 1}, {"e": "b <-> c", "step": 2},
                                 {"e": "c -> d", "step": 3}], hops(3), nodes="abcd"))
    problems, _ = S.request_check(request(sp, [("one", "abc", (1, 2)), ("two", "bcd", (3, 3))]))
    assert len(problems) == 1 and problems[0].startswith('REQUEST FLOW request.flows[1] "two"')
    assert "line carries step 2 of another flow and no badge of this one" in problems[0]


def test_a_badge_on_no_line_of_its_flows_path_is_still_reported():
    sp = layout_spec.load(chain([{"e": "a -> b", "step": [1, 3]}, {"e": "b -> c", "step": 2},
                                 {"e": "c -> d", "step": 4}], hops(4), nodes="abcd"))
    problems, _ = S.request_check(request(sp, [("one", "abc", (1, 2)), ("two", "bcd", (3, 4))]))
    assert len(problems) == 1
    assert "badge 3 is on edges[0] (A → B), not on a line of this path" in problems[0]


# ---- 3: a summary and flow headings in the step legend

LEGEND = {"summary": "Both flows are inspected.",
          "steps": [{"flow": "Flow 1 — in"}, ["hop 1:", "text 1"], ["hop 2:", "text 2"],
                    {"flow": "Flow 2 — out"}, ["hop 3:", "text 3"]]}
EDGES = [{"e": "a -> b", "step": 1}, {"e": "b <-> c", "step": [2, 3]}]


def test_flow_headings_are_not_step_rows():
    note = layout_spec.load(chain(EDGES, LEGEND)).note
    assert note.steps == [("hop 1:", "text 1"), ("hop 2:", "text 2"), ("hop 3:", "text 3")]
    assert note.flows == [(0, "Flow 1 — in"), (2, "Flow 2 — out")]
    assert note.summary == "Both flows are inspected."


def test_a_flow_heading_is_a_mapping_with_a_name():
    with pytest.raises(layout_spec.SpecError) as err:
        layout_spec.load(chain(EDGES, {"steps": [{"flow": ""}] + hops(3)}))
    assert 'a flow heading {flow: "name"}' in str(err.value)


def legend(root):
    """The note's (text, x, y, bold) rows top to bottom and its badge digits in order."""
    g = next(g for g in root.iter(f"{SVG}g") if g.get("id") == "note")
    texts = sorted(((t.text, float(t.get("x")), float(t.get("y")), t.get("font-weight") in ("600", "700", "bold"))
                    for t in g.iter(f"{SVG}text") if not (t.text or "").isdigit()), key=lambda t: (t[2], t[1]))
    digits = [t.text for t in sorted((t for t in g.iter(f"{SVG}text") if (t.text or "").isdigit()),
                                     key=lambda t: (float(t.get("y")), float(t.get("x"))))]
    return texts, digits, len(list(g.iter(f"{SVG}circle")))


@pytest.mark.parametrize("mode,place", [("document", "panel"), ("document", "pane"), ("slide", "pane"),
                                        ("slide", "lines")])
def test_summary_and_flow_headings_are_drawn_in_every_note_place(tmp_path, mode, place):
    sp, problems, violations, root = drawn(tmp_path, chain(EDGES, dict(LEGEND, place=place), mode=mode))
    assert [p for p in problems if "SLIDE TOO SMALL" not in p] == []
    assert [v for v in violations if v.rule != "R-fit"] == []
    texts, digits, circles = legend(root)
    assert digits == ["1", "2", "3"] and circles == 3            # a heading takes no badge and no number
    order = [t[0] for t in texts]
    assert order[0] == "Both flows are inspected."               # the summary is the legend's first line
    assert not texts[0][3]                                        # in the note text style
    heads = {t[0]: t for t in texts if t[0].startswith("Flow ")}
    assert sorted(heads) == ["Flow 1 — in", "Flow 2 — out"] and all(t[3] for t in heads.values())   # bold
    first = order.index("Flow 1 — in")
    second = order.index("Flow 2 — out")
    hop = {s: order.index(next(o for o in order if o.startswith(s))) for s in ("hop 1:", "hop 2:", "hop 3:")}
    assert 0 < first < hop["hop 1:"] < hop["hop 2:"] < second < hop["hop 3:"]


def plain(place):
    """Scalar badges and plain step rows only: a spec of before the step lists."""
    return {"name": "t", "mode": "slide" if place == "lines" else "document", "cols": ["c0", "c1", "c2"], "rows": ["r"],
            "groups": [{"id": "cloud", "type": "cloud"}],
            "nodes": [{"id": n, "icon": EC2, "label": n.upper(), "in": "cloud", "at": [f"c{i}", "r"]}
                      for i, n in enumerate("abc")],
            "edges": [{"e": "a -> b", "step": 1, "label": "HTTPS :443"}, {"e": "b <-> c", "step": 2}],
            "note": {"place": place, "steps": [["hop 1:", "text 1"],
                                               ["hop 2:", "a longer description of the second hop"]]}}


@pytest.mark.parametrize("place", ["panel", "pane", "lines"])
def test_a_spec_without_the_new_keys_draws_the_same_bytes(tmp_path, place):
    """The draft of a spec with scalar badges and plain step rows, byte for byte as the
    engine wrote it before step lists and flow headings (fixtures written at 0c19076)."""
    result = layout.render_readable(layout_spec.load(plain(place)), "t.yaml", tmp_path / "round.svg")
    assert result[1] == (ROOT / f"tests/fixtures/two_flows/plain-{place}.svg").read_bytes()


# ---- review of a9f30ea: each scenario as the review wrote it

def two(**edge):
    """Two EC2s at the default gap and one line between them."""
    n = len(edge["step"])
    return chain([dict({"e": "a -> b"}, **edge)], hops(n), nodes="ab")


@pytest.mark.parametrize("n", [4, 8])
def test_a_short_line_gets_the_room_its_badge_row_needs(tmp_path, n):
    """The row's width is in the gap the plan asks for: no badge over the target icon or
    off the canvas (review: 3 and 4 of [1, 2, 3, 4] over the icon, 8 badges off the canvas)."""
    _, problems, violations, root = drawn(tmp_path, two(step=list(range(1, n + 1))))
    assert problems == [] and violations == []
    on = badges(root, "edge:0")
    xs = [on[str(k)][0] for k in range(1, n + 1)]
    icons = sorted(float(i.get("x")) for i in root.iter(f"{SVG}image"))
    assert xs == sorted(xs) and len({y for _, y in on.values()}) == 1
    assert icons[0] + 48 < xs[0] - K.BADGE_R and xs[-1] + K.BADGE_R < icons[-1]      # between the two icons


@pytest.mark.parametrize("e", ["a -> b", "b -> a"])
def test_a_vertical_badge_row_starts_below_the_upper_nodes_captions(tmp_path, e):
    """The row's room on a vertical line is counted from the ports: the upper node's port
    lies below its captions (review: badge 1 over the second caption, 4 over the target icon)."""
    spec = {"name": "t", "cols": ["c"], "rows": ["r1", "r2"], "groups": [{"id": "cloud", "type": "cloud"}],
            "nodes": [{"id": "a", "icon": EC2, "label": "A", "sub": ["one caption line", "another caption line"],
                       "in": "cloud", "at": ["c", "r1"]},
                      {"id": "b", "icon": EC2, "label": "B", "in": "cloud", "at": ["c", "r2"]}],
            "edges": [{"e": e, "step": [1, 2, 3, 4]}], "note": {"steps": hops(4)}}
    result = layout.draw_final(layout_spec.load(spec), "t.yaml", tmp_path / "round.svg")[0]
    problems = [p.msg for p in checker.run_checks(ET.fromstring(result[1]))]
    assert not [m for m in problems if "TEXT OVERLAP" in m]
    assert problems == [] and result[0].warnings == []


def test_a_badge_row_that_fits_no_piece_is_reported_not_drawn_blindly(tmp_path):
    """No room and none to make (the gap is the spec's own xy): the row stays centered on
    the line and the engine says so."""
    spec = two(step=[1, 2, 3, 4])
    spec["nodes"][1] = dict(spec["nodes"][1], xy=["a.cx+96", "a.cy"])
    del spec["nodes"][1]["at"]
    spec["edges"][0]["shape"] = "H"
    sp = layout_spec.load(spec)
    b = layout.build(sp, [], {}, None, "t.yaml")
    assert any("no piece of the line holds its 4 badges in a row" in w for w in b.warnings)
    on = badges(ET.fromstring(b.svg), "edge:0")
    mid = (b.geom.nodes["a"].cx + b.geom.nodes["b"].cx) / 2
    assert sum(x for x, _ in on.values()) / 4 == pytest.approx(mid, abs=1)             # centered, not from the middle on


def test_a_step_at_point_lays_the_row_along_its_line(tmp_path):
    spec = {"name": "t", "cols": ["c"], "rows": ["r1", {"id": "r2", "min_gap_before": 220}],
            "groups": [{"id": "cloud", "type": "cloud", "pad": 60}],
            "nodes": [{"id": "a", "icon": EC2, "label": "A", "in": "cloud", "at": ["c", "r1"]},
                      {"id": "b", "icon": EC2, "label": "B", "in": "cloud", "at": ["c", "r2"]}],
            "edges": [{"e": "a -> b", "step": [1, 2], "step_at": ["a.cx-21", "a.cy+90"]}], "note": {"steps": hops(2)}}
    _, problems, violations, root = drawn(tmp_path, spec)
    assert problems == [] and violations == []
    on = badges(root, "edge:0")
    assert on["1"][0] == on["2"][0] and on["2"][1] - on["1"][1] == 2 * K.BADGE_R + 4     # down the vertical line


def test_a_badge_row_and_its_label_stay_one_group_at_any_step_at(tmp_path):
    """[badges][label] above the line with step_at: end too (review: the label above, the
    badges under the line)."""
    _, problems, violations, root = drawn(tmp_path, two(step=[1, 2], step_at="end", label="HTTPS"))
    assert problems == [] and violations == []
    on = badges(root, "edge:0")
    label = next(t for t in root.iter(f"{SVG}text") if t.text == "HTTPS")
    line_y = float(next(iter(root.iter(f"{SVG}line"))).get("y1"))
    assert on["1"][1] == on["2"][1] < line_y and float(label.get("y")) < line_y
    assert on["1"][0] < on["2"][0] < float(label.get("x"))


def test_a_line_already_walked_does_not_join_later_steps_through_another_flows_number():
    """a-b [1, 4], b-c 2, a-d 3: steps 2 and 3 only meet back over the line of step 1."""
    sp = layout_spec.load(chain([{"e": "a -> b", "step": [1, 4]}, {"e": "b -> c", "step": 2},
                                 {"e": "a -> d", "step": 3}], hops(4), nodes="abcd"))
    assert [ln.split(" do not meet")[0] for ln in S.step_breaks(sp)] == ["story: steps 2 → 3"]


def test_a_flow_heading_needs_a_step_row_after_it():
    for rows in ([{"flow": "one"}, {"flow": "two"}] + hops(3), hops(3) + [{"flow": "last"}]):
        with pytest.raises(layout_spec.SpecError) as err:
            layout_spec.load(chain(EDGES, {"steps": rows}))
        assert "a {flow:} row needs a step row after it" in str(err.value)


def note_block(place, legend_spec, mode=None, canvas=None):
    mode = mode or ("slide" if place == "lines" else "document")
    sp = layout_spec.load(chain(EDGES, dict(legend_spec, place=place), mode=mode))
    b = layout.build(sp, [], {}, None, "t.yaml")
    return sp, b, layout_note.block(sp, b.geom, place)


def test_a_slide_flow_heading_takes_a_row_of_its_own():
    """The heading is a text row above its badge row, wrapped to the width and counted in
    the height (review: it shared the first badge row)."""
    sp, b, nb = note_block("lines", LEGEND)
    texts = [e for e in nb.elements if e.kind == "text" and not e.text.isdigit()]
    circles = [e for e in nb.elements if e.kind == "circle"]
    for name in ("Flow 1 — in", "Flow 2 — out"):
        head = next(t for t in texts if t.text == name)
        assert not any(abs(float(c.attrs["cy"]) + K.BADGE_TEXT_DY - float(head.attrs["y"])) < 1 for c in circles)
        below = min(float(c.attrs["cy"]) for c in circles if float(c.attrs["cy"]) > float(head.attrs["y"]))
        assert below + K.BADGE_TEXT_DY - float(head.attrs["y"]) == K.LINES_ROW_PITCH
    lowest = max(float(e.attrs["cy"]) + K.BADGE_R for e in circles)
    assert nb.rect.y1 >= lowest
    long = dict(LEGEND, steps=[{"flow": "Flow one, " + "a long heading " * 12}] + LEGEND["steps"][1:])
    _, b2, nb2 = note_block("lines", long)
    heads = [e for e in nb2.elements if e.kind == "text" and e.attrs.get("font-weight") == K.TEXT_HOP.weight
             and not e.text.isdigit() and "heading" in e.text]
    assert len(heads) >= 2 and nb2.h > nb.h
    limit = b2.geom.canvas_w - sp.const.canvas_margin
    assert all(float(e.attrs["x"]) + M.text_width(e.text, K.TEXT_NOTE.size) <= limit for e in heads)


@pytest.mark.parametrize("place", ["panel", "pane"])
def test_long_headings_and_unbreakable_summaries_stay_inside_the_note(place):
    plain_h = note_block(place, LEGEND)[2].h
    long = dict(LEGEND, summary="x" * 150, steps=[{"flow": "Flow one, " + "a long heading " * 12}] + LEGEND["steps"][1:])
    _, _, nb = note_block(place, long)
    assert nb.h > plain_h and not [w for w in nb.warnings if "past" in w or "does not fit" in w]
    inner = nb.rect.x1 - (K.PANEL_ROW_X - K.PANEL_X if place == "panel" else K.PANE_BADGE_CX - K.BADGE_R - K.PANE_X)
    for e in nb.elements:
        if e.kind == "text" and not e.attrs.get("text-anchor"):
            assert float(e.attrs["x"]) + M.text_width(e.text, K.TEXT_NOTE.size) <= inner + 1e-6
