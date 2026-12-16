"""layout.next_action and what layout.main() prints after the rule verdict: REQUEST problems
and the `request:` line, the `steps:` block, `story:` breaks, `no line:`, exactly one `next:`
line, then the unchanged last line.

NEXT is the one definition of the `next:` texts (N1 … N11); the order is content (the
request list), story (the steps), then how the drawing looks.
"""
import json
import math
import re
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
import layout_const as K  # noqa: E402

FIX = ROOT / "tests/fixtures/story"
TARGET, FLOOR = K.DOCUMENT_TARGET_PX, K.DOCUMENT_FLOOR_PX      # the document's text sizes, in px
UNDER = FLOOR - 0.2                                           # a document text under the floor


def need(factor, actual, target=TARGET):
    """The text_scale the tune line names: the factor that reaches the target, rounded up to 0.01."""
    return f"{math.ceil(factor * target / actual * 100 - 1e-9) / 100:.2f}"

FIT = "rule: R-fit FIT smallest text (12px, 'x') comes out at 9.5px"
F3 = "rule: R-flow F3 a crossing"
SLIDE = "SLIDE TOO SMALL smallest text …"
BREAK = "story: steps 4 → 5 do not meet: no line without a lower step joins edges[1] (A → B) and edges[2] (C → D)"


def spec(mode="document", medium=None, factor=1.0, scale="auto", steps=()):
    return NS(mode=mode, font_factor=factor, text_scale=scale, font_steps=tuple(steps),
              request=None if medium is None else NS(medium=medium))


def text(actual, mode="document"):
    unit, target, floor = ("pt", K.SLIDE_MIN_PT, K.SLIDE_FLOOR_PT) if mode == "slide" else \
        ("px", K.DOCUMENT_TARGET_PX, K.DOCUMENT_FLOOR_PX)
    return (actual, unit, target, floor), (12, "x")


def which(line):
    """The NEXT id whose text `line` is."""
    import re
    hits = [k for k, t in layout.NEXT.items()
            if re.fullmatch(re.sub(r"\\\{\w+\\\}", ".*", re.escape(t)), line)]
    assert len(hits) == 1, (line, hits)
    return hits[0]


def test_the_table_holds_every_id_once_and_every_text_is_a_next_line():
    # no N3: its lower bound on text_scale does not hold on the corpus (see layout.NEXT)
    assert sorted(layout.NEXT, key=lambda k: int(k[1:])) == [f"N{i}" for i in range(1, 12) if i != 3]
    assert all(t.startswith("next: ") and "\n" not in t for t in layout.NEXT.values())


# ---- the order: content > story > looks

MISSING = 'REQUEST MISSING request.items[0] "x": \'q\' is not in the spec'
FLOW = 'REQUEST FLOW request.flows[0] "f": badge 2 is on edges[1] (C → D), not on a line of this path'
MEDIUM = "REQUEST MEDIUM request.medium: the request is a document, this run draws a slide (mode / --mode)"


def test_request_comes_first():
    line = layout.next_action(spec(), 3, None, [F3, "rule: checker error boom"], text(FLOOR - 1),
                              request=[MISSING, MISSING], story=[BREAK])
    assert line == "next: 2 REQUEST problems above — draw the missing items; do not edit request: to pass"


def test_request_next_says_what_to_do_for_each_kind():
    """A FLOW or MEDIUM problem is not a missing item: "add them" led a run to cut the
    request's flow path instead of moving the badge."""
    def act(*lines):
        return layout.next_action(spec(), 0, None, [], text(12), request=list(lines))
    assert act(FLOW) == ("next: 1 REQUEST problem above — put each badge on its own flow's line; when two "
                         "flows share a line, split the diagram by flow; do not edit request: to pass")
    assert act(MEDIUM) == ("next: 1 REQUEST problem above — draw it in the requested medium; "
                           "do not edit request: to pass")
    assert act(MEDIUM, FLOW, MISSING) == (
        "next: 3 REQUEST problems above — draw the missing items; put each badge on its own flow's line; "
        "when two flows share a line, split the diagram by flow; draw it in the requested medium; "
        "do not edit request: to pass")
    assert "missing" not in act(FLOW, MEDIUM)


def test_story_comes_before_problems_and_rules():
    line = layout.next_action(spec(), 3, None, [F3, "rule: checker error boom"], text(FLOOR - 1), story=[BREAK])
    assert line == ("next: step 5 does not continue step 4 — check that its badge is on a line of the path "
                    "its legend row names (steps: above)")


def test_checker_error_then_problems_and_other_rules():
    assert which(layout.next_action(spec(), 2, None, [F3, "rule: checker error boom"], text(FLOOR - 1))) == "N8"
    for problems, verdict in ((1, []), (0, [F3]), (0, [F3, FIT]), (2, [FIT])):
        assert layout.next_action(spec(), problems, None, verdict, text(FLOOR + 0.5)) == layout.NEXT["N2"]


def test_nothing_left():
    assert layout.next_action(spec(), 0, None, [], text(12.0)) == layout.NEXT["N9"]
    assert layout.next_action(spec(), 0, None, [], ((float("inf"), "px", 0, 0), None)) == layout.NEXT["N9"]


# ---- R-fit: decided on the first run

def test_under_the_floor_stops_tuning_and_stays_in_the_medium():
    doc = (f"next: text under the floor ({UNDER} < {FLOOR}px): stop tuning — change the layout once (narrower and "
           "taller: --explain), then split the diagram (by Region or by flow) as a document, or ask the user")
    assert layout.next_action(spec(), 0, None, [FIT], text(UNDER)) == doc
    assert layout.next_action(spec(medium="document"), 0, None, [FIT], text(UNDER)) == doc
    slide = ("next: text under the floor (7.5 < 8pt): stop tuning — change the layout once (along the side that "
             "fills the slide first: --explain), then split over slides, or ask the user")
    assert layout.next_action(spec("slide"), 0, SLIDE, [FIT], text(7.5, "slide")) == slide
    assert layout.next_action(spec("slide", medium="both"), 0, SLIDE, [FIT], text(7.5, "slide")) == slide
    # a document request drawn with --mode slide never reads "split over slides"
    assert "as a document" in layout.next_action(spec("slide", medium="document"), 0, SLIDE, [FIT],
                                                 text(7.5, "slide"), document_on_slide=True)


def test_tune_names_a_text_scale_and_the_budget():
    assert layout.next_action(spec(), 0, None, [FIT], text(TARGET - 1)) == (
        f"next: R-fit: tune size or width (text_scale ≈ {need(1, TARGET - 1)}; widest column: --explain) — at most two tuning "
        "runs after the first draft, then split as a document or ask")
    twice = layout.next_action(spec(factor=1.21, steps=(1.1, 1.1)), 0, None, [FIT], text(TARGET - 0.5))
    assert twice.endswith("then split as a document or ask (auto already enlarged twice)")
    assert f"text_scale ≈ {need(1.21, TARGET - 0.5)};" in twice
    far = layout.next_action(spec(factor=1.5, scale=1.5), 0, None, [FIT], text(FLOOR + 0.1))
    assert f"text_scale ≈ {need(1.5, FLOOR + 0.1)};" in far
    fixed = layout.next_action(spec(factor=1.21, scale=1.21, steps=(1.1, 1.1)), 0, None, [FIT], text(TARGET - 0.5))
    assert fixed.endswith("or ask")


def flows(n, mode="document", medium=None, headings=0):
    """A spec whose request list holds `n` flows and whose note has `headings` {flow:} rows."""
    request = None if medium is None and not n else NS(medium=medium, flows=[NS()] * n)
    return NS(mode=mode, font_factor=1.0, text_scale=1.0, font_steps=(), request=request,
              note=NS(flows=[(k, f"Flow {k}") for k in range(headings)]))


ONE_PAGE = ("then change the layout once (narrower and taller: --explain), then deliver this page of {} flows "
            "under the document floor exception if it holds in full (references/text_fit.md); otherwise split as a "
            "document or ask")
SPLIT = "then split as a {} or ask"


def test_a_document_of_two_flows_between_floor_and_target_is_delivered_as_one_page():
    """references/text_fit.md "The document floor exception": such a page is not split."""
    for actual in (FLOOR, TARGET - 0.5):
        line = layout.next_action(flows(2), 0, None, [FIT], text(actual))
        assert which(line) == "N5"
        assert line == (f"next: R-fit: tune size or width (text_scale ≈ {need(1, actual)}; widest column: --explain) — "
                        "at most two tuning runs after the first draft, " + ONE_PAGE.format(2))
    # with a problem or another rule left the line is N2, with a REQUEST line N10: never this one
    assert layout.next_action(flows(2), 1, None, [FIT], text(9.0)) == layout.NEXT["N2"]
    assert layout.next_action(flows(2), 0, None, [FIT, F3], text(9.0)) == layout.NEXT["N2"]
    assert which(layout.next_action(flows(2), 0, None, [FIT], text(9.0), ["REQUEST MISSING x"])) == "N10"
    # the flows are the request's; without any, the note's {flow:} headings
    assert layout.next_action(flows(3, headings=2), 0, None, [FIT], text(9.0)).endswith(ONE_PAGE.format(3))
    assert layout.next_action(flows(0, headings=2), 0, None, [FIT], text(9.0)).endswith(ONE_PAGE.format(2))
    assert layout.next_action(flows(2, medium="document"), 0, None, [FIT], text(9.0)).endswith(ONE_PAGE.format(2))


def test_one_flow_a_slide_or_text_under_the_floor_still_splits():
    for one in (flows(1), flows(0), flows(0, headings=1), spec()):
        assert layout.next_action(one, 0, None, [FIT], text(9.0)).endswith(SPLIT.format("document"))
    slide = layout.next_action(flows(2, "slide"), 0, SLIDE, [FIT, FIT], text(9.0, "slide"))
    assert which(slide) == "N5" and slide.endswith(SPLIT.format("slide"))
    # a slide was asked for: the document run of that spec splits over slides
    assert layout.next_action(flows(2, medium="slide"), 0, None, [FIT], text(9.0)).endswith(SPLIT.format("slide"))
    under = layout.next_action(flows(2), 0, None, [FIT], text(UNDER))
    assert which(under) == "N4" and "split the diagram" in under


def test_document_spec_drawn_as_a_slide():
    assert layout.next_action(spec("slide"), 0, SLIDE, [FIT], text(9.0, "slide"),
                              document_on_slide=True) == layout.NEXT["N7"]


def test_eight_point_exception_only_on_the_numbers_and_for_a_slide():
    args = (0, SLIDE, [FIT], text(9.0, "slide"))
    assert layout.next_action(spec("slide"), *args) == layout.NEXT["N6"]
    assert layout.next_action(spec("slide", medium="slide"), *args) == layout.NEXT["N6"]
    assert layout.next_action(spec("slide", medium="both"), *args) == layout.NEXT["N6"]
    assert which(layout.next_action(spec("slide", medium="document"), *args)) == "N5"
    assert which(layout.next_action(spec("slide"), 0, SLIDE, [FIT, FIT], text(9.0, "slide"))) == "N5"


# ---- main()

def run(capsys, path, *args, tmp_path):
    rc = layout.main([str(path), "-o", str(tmp_path / "out.svg"), *args])
    return rc, capsys.readouterr().out.splitlines()


def test_ticket_05_reads_as_a_story_break(capsys, tmp_path):
    """cwan-si-base: step 5 ("eu edge → Dev EC2") sits on a us-east-1 line. The drawing
    passes every check, so only the story lines say it."""
    rc, out = run(capsys, FIX / "cwan-si-base.layout.yaml", tmp_path=tmp_path)
    assert (rc, out[-1]) == (0, "Layout OK")
    assert out[-2] == ("next: step 5 does not continue step 4 — check that its badge is on a line of the "
                       "path its legend row names (steps: above)")
    assert [line.split(" do not meet")[0] for line in out if line.startswith("story: ")] == [
        "story: steps 4 → 5", "story: steps 5 → 6", "story: steps 6 → 7"]
    i = out.index("steps: 9 badges")
    assert out[i + 5] == ("  5: edges[2] (Edge (Region us-east-1) – development (Region us-east-1)); "
                          "legend: eu edge → Dev EC2:")
    assert [line for line in out if line.startswith("next: ")] == [out[-2]]
    assert not any(line.startswith(("REQUEST", "request:", "no line:")) for line in out)


def test_two_missing_attachments_read_as_no_line(capsys, tmp_path):
    rc, out = run(capsys, FIX / "cwan-si-after.layout.yaml", tmp_path=tmp_path)
    assert (rc, out[-1]) == (0, "Layout OK")
    assert out[-3:-1] == [
        "no line: development (us-east-1), Dev EC2 (us-east-1), Prod EC2 (eu-west-1), production (eu-west-1)",
        layout.NEXT["N9"]]
    assert not any(line.startswith("story: ") for line in out)


def small(request=None, **more):
    d = {"name": "small", "cols": ["c1", "c2", "c3"], "rows": ["r"],
         "nodes": [{"id": n, "icon": "service/AWS-Lambda", "label": n.upper(), "at": [f"c{i + 1}", "r"]}
                   for i, n in enumerate("abc")],
         "edges": [{"e": "a -> b", "step": 1}, {"e": "b -> c", "step": 2}],
         "note": {"steps": [["A → B", "one"], ["B → C", "two"]]}}
    if request is not None:
        d["request"] = request
    d.update(more)
    return d


def run_dict(capsys, tmp_path, d, *args):
    src = tmp_path / "small.layout.json"
    src.write_text(json.dumps(d), encoding="utf-8")
    return run(capsys, src, *args, tmp_path=tmp_path)


def test_a_request_that_is_drawn_ends_layout_ok(capsys, tmp_path):
    rc, out = run_dict(capsys, tmp_path, small({
        "medium": "document", "items": [{"what": "A calls B", "has": "a -- b"}],
        "flows": [{"what": "1: A to C", "path": ["a", "b", "c"], "steps": [1, 2]}]}))
    assert rc == 0
    assert out[-6:-1] == [
        "request: 1/1 items drawn; flows 1/1 follow their paths; medium document; flow 1: a → c, steps 1–2",
        "steps: 2 badges",
        "  1: edges[0] (A → B); legend: A → B",
        "  2: edges[1] (B → C); legend: B → C",
        layout.NEXT["N9"]]
    assert out[-1] == "Layout OK"


def test_a_request_item_not_drawn_is_a_problem_and_never_layout_ok(capsys, tmp_path):
    rc, out = run_dict(capsys, tmp_path, small({
        "items": [{"what": "A calls C directly", "has": "a -- c"}, {"what": "a queue", "has": "q"}]}))
    assert rc == 1
    assert out[-1] == "2 problems"
    assert out[-2] == "next: 2 REQUEST problems above — draw the missing items; do not edit request: to pass"
    assert [line for line in out if line.startswith("REQUEST ")] == [
        'REQUEST MISSING request.items[0] "A calls C directly": no line a – c (A – C)',
        "REQUEST MISSING request.items[1] \"a queue\": 'q' is not in the spec"]
    assert "request: 0/2 items drawn; flows 0/0 follow their paths" in out
    assert (tmp_path / "out.svg").exists()                       # the drawing is still written


def test_a_document_request_drawn_as_a_slide_is_a_problem(capsys, tmp_path):
    rc, out = run_dict(capsys, tmp_path, small({"medium": "document"}), "--mode", "slide")
    assert rc == 1
    assert out[-1] == "1 problem"
    assert any(line.startswith("REQUEST MEDIUM request.medium: the request is a document, this run draws a "
                               "slide") for line in out)
    assert out[-2] == ("next: 1 REQUEST problem above — draw it in the requested medium; "
                       "do not edit request: to pass")
    assert layout.main([str(tmp_path / "small.layout.json"), "-o", str(tmp_path / "o.svg")]) == 0


def test_a_spec_error_says_fix_every_line(capsys, tmp_path):
    rc, out = run_dict(capsys, tmp_path, small(colz=1, request={"medium": "pptx"}))
    assert rc == 1
    assert out[-2:] == [layout.NEXT["N1"], "2 problems in the spec"]


def wide(request=None, **more):
    d = {"name": "wide", "mode": "document", "text_scale": "off",
         "cols": ["a", {"id": "b", "min_gap_before": round(1034 * K.DOCUMENT_COLUMN_PX / 760) - 84}], "rows": ["main"],
         "nodes": [{"id": i, "icon": "service/AWS-Lambda", "label": i.upper(), "sub": "Details",
                    "at": [i, "main"]} for i in ("a", "b")],
         "edges": ["a -> b"]}
    if request is not None:
        d["request"] = request
    d.update(more)
    return d


@pytest.mark.parametrize("request_, slide_advice", [(None, True), ({"medium": "both"}, True),
                                                    ({"medium": "document"}, False)])
def test_under_the_floor_a_document_request_is_not_told_to_become_a_slide(capsys, tmp_path, request_,
                                                                         slide_advice):
    rc, out = run_dict(capsys, tmp_path, wide(request_))
    assert rc == 0
    warning = next(line for line in out if line.startswith("warning: smallest text"))
    canvas = next(line for line in out if line.startswith("canvas: "))
    actual = re.search(r"→ ([\d.]+)px in a ", canvas).group(1)
    assert float(actual) < FLOOR
    assert warning == (f"warning: smallest text {actual}px below target {TARGET}px and floor {FLOOR}px; "
                       "split the diagram" + (" or write a mode: slide spec" if slide_advice else ""))
    assert out[-2] == (f"next: text under the floor ({actual} < {FLOOR}px): stop tuning — change the layout once "
                       "(narrower and taller: --explain), then split the diagram (by Region or by flow) as a "
                       "document, or ask the user")
    assert out[-1].startswith("Layout OK — 1 rule violation remains (R-fit FIT ×1): text-size issue only")


def test_no_check_prints_no_new_line(capsys, tmp_path):
    rc, out = run_dict(capsys, tmp_path, small({"items": [{"what": "a queue", "has": "q"}]}), "--no-check")
    assert (rc, out[-1]) == (0, "check skipped (--no-check)")
    assert not any(line.startswith(("next:", "REQUEST", "request:", "steps:", "story:", "no line:"))
                   for line in out)
