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


@pytest.mark.parametrize("place", ["panel", "pane", "lines"])
def test_a_note_without_the_new_keys_is_laid_out_as_before(place):
    """The legend of plain step rows does not move when the summary / heading code runs."""
    mode = "slide" if place == "lines" else "document"
    plain = layout_spec.load(chain(EDGES, {"steps": hops(3), "place": place}, mode=mode))
    b = layout.build(plain, [], {}, None, "t.yaml")
    nb = layout_note.block(plain, b.geom, place)
    assert nb.place == place
    ys = sorted({round(float(e.attrs["y"]), 2) for e in nb.elements if e.kind == "text" and not e.attrs.get("text-anchor")})
    with_heads = layout_spec.load(chain(EDGES, dict(LEGEND, place=place), mode=mode))
    nb2 = layout_note.block(with_heads, b.geom, place)
    assert nb2.h >= nb.h and len(nb2.elements) == len(nb.elements) + 3      # the summary and two headings
    assert ys == sorted(ys)
