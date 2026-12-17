"""Fewer bends (rule 0): layout.fewer_bends draws a spec again with its one-sided lines bent
once (layout_route's swap, Spec.one_bend) and keeps that drawing only when the whole of it
is no worse. The router's own tests see the swapped line only; each case here is damage
the swap does somewhere else in the drawing, which the whole check must refuse."""
import dataclasses
import sys
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import layout  # noqa: E402
import layout_route as R  # noqa: E402
import layout_spec  # noqa: E402
import rules  # noqa: E402

EC2 = "service/Amazon-EC2"


def grid(cols, rows, nodes, edges, gap_x=150, gap_y=140):
    """A small spec: nodes [(id, col, row)] (EC2 icons labelled by id), edges [dict]."""
    return dict(name="demo", cols=[{"id": c, "min_gap_before": gap_x} for c in cols],
                rows=[{"id": r, "min_gap_before": gap_y} for r in rows], groups=[], edges=list(edges),
                nodes=[dict(id=i, icon=EC2, label=i, at=[c, r]) for i, c, r in nodes])


def bends(data, n=0):
    return layout.bend_counts(data)[n]


def kinds(probs):
    return sorted(p.iss.kind for p in probs)


def final(d, tmp_path, swap=True):
    """draw_final of a spec dict: (data, check problems, selection); swap=False with rule 0
    off (no line eligible): the drawing as it is without the swap."""
    with unittest.mock.patch.object(R, "_one_bend", R._one_bend if swap else (lambda *a: None)):
        (b, data, _, probs, *_), selection, _ = layout.draw_final(layout_spec.load(d), "t.yaml",
                                                                  tmp_path / f"final{int(swap)}.svg")
    return data, probs, selection


def forced(d, tmp_path):
    """The spec drawn with every eligible line named, unjudged: (build, data, problems)."""
    spec = layout_spec.load(d)
    spec = dataclasses.replace(spec, one_bend=frozenset(n for g in R.one_bend_groups(spec) for n in g))
    (b, data, _, probs, *_), _, _ = layout._draw_final(spec, "t.yaml", tmp_path / "forced.svg")
    return b, data, probs


def not_tried(d, tmp_path, *keys):
    """The spec places something by coordinates: no swap is tried, the drawing is the one
    without it (edges[0] with its two bends) and the `bends:` line names the keys."""
    data, probs, selection = final(d, tmp_path)
    plain, plain_probs, _ = final(d, tmp_path, swap=False)
    assert data == plain and kinds(probs) == kinds(plain_probs)
    assert bends(data) == 2
    assert f"bends: not tried, the spec places {', '.join(keys)} by coordinates" in selection, selection
    return plain_probs


def refused(d, tmp_path, *keys):
    """A spec with coordinate keys whose swap damages the drawing elsewhere. As drawn: not
    tried. With the coordinate exclusion off, the whole check alone must refuse it too:
    the drawing is still the one without the swap and the selection says why. Returns the
    forced drawing (the swap the router's own tests pass) and the unswapped problems."""
    plain_probs = not_tried(d, tmp_path, *keys)
    plain, _, _ = final(d, tmp_path, swap=False)
    with unittest.mock.patch.object(layout, "coordinate_placed", lambda spec: []):
        data, probs, selection = final(d, tmp_path)
    assert data == plain and kinds(probs) == kinds(plain_probs)
    assert any(s.startswith("bends:") and "not drawn with one bend" in s for s in selection), selection
    b, fdata, fprobs = forced(d, tmp_path)
    assert bends(fdata) == 1, "the router's own tests must pass the swap for this case to test the whole check"
    return b, fdata, fprobs, plain_probs


def test_a_clean_swap_is_kept(tmp_path):
    d = grid("lmr", "ud", [("a", "l", "u"), ("h", "r", "d")], [dict(e="a -> h", from_side="bottom")])
    data, probs, selection = final(d, tmp_path)
    plain, plain_probs, _ = final(d, tmp_path, swap=False)
    assert (bends(plain), bends(data)) == (2, 1) and kinds(probs) == kinds(plain_probs) == []
    assert any(s.startswith("bends:") and "drawn with one bend" in s and "edges[0]" in s for s in selection)


def test_no_check_draws_no_swap(tmp_path):
    d = grid("lmr", "ud", [("a", "l", "u"), ("h", "r", "d")], [dict(e="a -> h", from_side="bottom")])
    (b, data, *_), _, _ = layout.draw_final(layout_spec.load(d), "t.yaml", tmp_path / "nc.svg", True)
    assert bends(data) == 2


def test_a_points_branch_on_the_old_line_keeps_it(tmp_path):
    """A `points` branch ends on the VHV's middle piece; the VH moves that piece away and
    leaves the branch with a loose end."""
    d = grid("lmr", "ud", [("a", "l", "u"), ("b", "m", "u"), ("h", "r", "d")],
             [dict(e="a -> h", from_side="bottom"),
              dict(e="b -- a", points=[["b.cx", "b.label.y1+4"], ["b.cx", 104]])])
    _, _, fprobs, plain_probs = refused(d, tmp_path, "points")
    assert kinds(fprobs).count("LOOSE END") > kinds(plain_probs).count("LOOSE END")


def test_another_lines_label_on_the_new_piece_keeps_it(tmp_path):
    """Another line's label, placed by `label_at` where the VH's horizontal piece runs."""
    d = grid("lmr", "ud", [("a", "l", "u"), ("h", "m", "d"), ("b", "r", "u"), ("j", "r", "d")],
             [dict(e="a -> h", from_side="bottom"),
              dict(e="b -- j", label="lab", label_at=dict(x="h.cx-75", y="h.cy+3"))], gap_y=130)
    _, _, fprobs, plain_probs = refused(d, tmp_path, "label_at")
    assert "LINE OVER TEXT" in kinds(fprobs) and "LINE OVER TEXT" not in kinds(plain_probs)


def test_a_crossing_beside_the_arrowhead_keeps_it(tmp_path):
    """A line runs down 8px left of the target: the VHV crosses it mid-way, the VH right
    before its arrowhead, which reads as a junction (R-flow F3)."""
    d = grid("lmr", "udv", [("a", "l", "u"), ("b", "r", "u"), ("j", "r", "v"), ("h", "r", "d")],
             [dict(e="a -> h", from_side="bottom"),
              dict(e="b -- j", points=[["b.x0-4", "b.cy"], ["h.x0-8", "b.cy"], ["h.x0-8", "j.cy"], ["j.x0-4", "j.cy"]])])
    b, fdata, _, _ = refused(d, tmp_path, "points")
    assert [v.code for v in rules.check(b.spec, b.geom, fdata) if v.code == "F3"]
    plain, _, _ = final(d, tmp_path, swap=False)
    assert not [v for v in rules._junctions(layout_spec.load(d), rules.Drawn.parse(plain))]


def test_a_leg_across_the_gap_of_two_other_lines_keeps_it(tmp_path):
    """Two other lines end 20px apart on one y, read apart; the VH's vertical leg runs
    through that gap, and the two read as one line (LINE ON LINE)."""
    d = grid("lmrs", "ud", [("p", "l", "u"), ("a", "m", "u"), ("q", "r", "u"), ("h", "s", "d")],
             [dict(e="a -> h", from_side="bottom"),
              dict(e="p -- a", points=[["p.cx", "p.label.y1+4"], ["p.cx", 150], ["a.cx-10", 150]]),
              dict(e="q -- a", points=[["q.cx", "q.label.y1+4"], ["q.cx", 150], ["a.cx+10", 150]])])
    _, _, fprobs, plain_probs = refused(d, tmp_path, "points")
    assert "LINE ON LINE" in kinds(fprobs) and "LINE ON LINE" not in kinds(plain_probs)


def test_fan_centered_on_the_free_end_keeps_the_mirror():
    """Headless spokes from the nodes above left and right into one node below, each
    `from_side: bottom`: the fan is the lower node's (the free end), and both keep VHV —
    also when one of them holds its shape with `bend_y`."""
    for hint in ({}, {"bend_y": "gap"}):
        d = grid("lmr", "ud", [("a", "l", "u"), ("b", "r", "u"), ("h", "m", "d")],
                 [dict(e="a -- h", from_side="bottom"), dict(e="b -- h", from_side="bottom", **hint)], gap_y=0)
        spec = layout_spec.load(d)
        topo = R._topology(spec)
        assert [(topo[n].shape, topo[n].one) for n in (0, 1)] == [("VHV", None)] * 2
        assert R.one_bend_groups(spec) == []


def test_a_points_branch_joined_to_a_third_line_is_not_tried(tmp_path):
    """Review round 2, P1. The branch of test_a_points_branch_on_the_old_line_keeps_it with
    a third line's end on its start: the check reports no LOOSE END for a branch another
    line's end touches, so the swap would leave the branch's far end in the air unseen."""
    d = grid("lmr", "ud", [("a", "l", "u"), ("b", "m", "u"), ("h", "r", "d"), ("c", "r", "u")],
             [dict(e="a -> h", from_side="bottom"),
              dict(e="b -- a", points=[["b.cx", "b.label.y1+4"], ["b.cx", 104]]),
              dict(e="c -- b", points=[["c.cx", "c.label.y1+4"], ["c.cx", "b.label.y1+4"], ["b.cx", "b.label.y1+4"]])])
    not_tried(d, tmp_path, "points")


def test_a_step_at_point_badge_is_not_tried(tmp_path):
    """Review round 2, P1. A badge placed by `step_at: [x, y]` beside the VHV's middle
    piece stays there while the VH moves that piece 76px away, with no warning."""
    d = grid("lmr", "ud", [("a", "l", "u"), ("h", "r", "d")],
             [dict(e="a -> h", from_side="bottom", step=1, step_at=[190, 86])])
    d["note"] = {"steps": [["a -> h", "step"]]}
    not_tried(d, tmp_path, "step_at")


def test_a_raw_dot_on_the_old_line_is_not_tried(tmp_path):
    d = grid("lmr", "ud", [("a", "l", "u"), ("h", "r", "d")], [dict(e="a -> h", from_side="bottom")])
    d["raw"] = [{"svg": '<circle cx="190" cy="104" r="4" fill="#232F3E"/>'}]
    not_tried(d, tmp_path, "raw")


def test_a_points_line_into_the_free_ends_side_is_not_tried(tmp_path):
    """A `points` line between two other nodes ends on the target's left side, 16px below
    its center: the router knows a `points` line's sides only once drawn."""
    d = grid("lm", "udv", [("a", "l", "u"), ("h", "m", "d"), ("b", "l", "v"), ("c", "m", "v")],
             [dict(e="a -> h", from_side="bottom"),
              dict(e="b -- c", points=[["b.cx", "b.y0-4"], ["b.cx", "h.cy+16"], ["h.x0-4", "h.cy+16"]])])
    not_tried(d, tmp_path, "points")


def test_a_group_free_end_is_not_eligible(tmp_path):
    """The free end is a box: the lines on a box's sides are not counted, so none of its
    sides is known free (another line may already enter that side)."""
    d = grid("lm", "udv", [("a", "l", "u"), ("x", "m", "d"), ("y", "m", "v"), ("b", "l", "v")],
             [dict(e="a -> g", from_side="bottom"), dict(e="b -> g")])
    d["groups"] = [{"id": "g", "type": "vpc", "label": "G"}]
    for n in d["nodes"]:
        if n["id"] in ("x", "y"):
            n["in"] = "g"
    spec = layout_spec.load(d)
    assert R._topology(spec)[0].one is None and R.one_bend_groups(spec) == []
    data, _, selection = final(d, tmp_path)
    plain, _, _ = final(d, tmp_path, swap=False)
    assert data == plain and not any(s.startswith("bends:") for s in selection)


def test_a_line_the_router_already_drew_with_one_bend_is_not_reported(tmp_path):
    """A node in the middle of a 3 × 3 grid blocks the VHV, and the router's fallback is
    already the clean VH: the report must not say the line was not drawn with one bend."""
    d = grid("lmr", "udv", [("a", "l", "u"), ("k", "m", "d"), ("h", "r", "v")],
             [dict(e="a -> h", from_side="bottom")], gap_x=40, gap_y=40)
    data, _, selection = final(d, tmp_path)
    plain, _, _ = final(d, tmp_path, swap=False)
    assert bends(plain) == 1 and data == plain
    assert not any(s.startswith("bends:") for s in selection), selection
