#!/usr/bin/env python3
"""Center-in-box (docs/dev/center-in-box): a box's spare width / height split evenly around
its content.

    python3 tests/test_center_in_box.py [-v]

Solve-level cases build specs as dicts through layout_spec.load and compare
layout_solve.solve with Decisions(center=False) (the minimal solve: content against the
left / top) and Decisions(center=True). The end-to-end cases run layout.main on the
corpus repro (twin/center-stacked-vpcs) and on a case whose centered redraw scores worse.
"""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
import layout_model as M  # noqa: E402
import layout_solve as LS  # noqa: E402
import layout_spec as LP  # noqa: E402

EC2 = "service/Amazon-EC2"
CORPUS = ROOT / "tests" / "corpus"


def load(groups, nodes, cols, rows, mode="document"):
    return LP.load({"name": "t", "mode": mode, "cols": cols, "rows": rows,
                    "groups": groups, "nodes": nodes})


def solve(spec, center=True):
    return LS.solve(spec, [], decisions=LS.Decisions(center=center))


def mid_x(box):
    return (box.x0 + box.x1) / 2


def mid_y(box):
    return (box.y0 + box.y1) / 2


def off_x(geom, nid, gid):
    """Node center minus box center on x."""
    return geom.nodes[nid].cx - mid_x(geom.groups[gid].rect)


CLOUD = {"id": "cloud", "type": "cloud"}
# a short Region title: the Region has no spare width of its own, so its content (the VPCs)
# stays where the minimal solve puts it and each case measures only the VPCs' own move
REGION = {"id": "region", "type": "region", "label": "Region", "in": "cloud"}


class SolveTest(unittest.TestCase):
    def test_title_wider_than_its_one_node_centers_the_node(self):
        spec = load([CLOUD, REGION,
                     {"id": "v", "type": "vpc", "label": "Production VPC", "cidr": "10.11.0.0/16", "in": "region"}],
                    [{"id": "e", "icon": EC2, "label": "EC2", "in": "v", "at": ["a", "r"]}], ["a"], ["r"])
        before, after = solve(spec, center=False), solve(spec)
        self.assertGreater(abs(off_x(before, "e", "v")), 10)        # the bug: all slack on the right
        self.assertLessEqual(abs(off_x(after, "e", "v")), 1)
        self.assertEqual(before.groups["v"].rect, after.groups["v"].rect)
        self.assertEqual((before.canvas_w, before.canvas_h), (after.canvas_w, after.canvas_h))
        self.assertTrue(any(ax == "x" and "v" in bs for ax, bs, _ in after.center_moves))

    def test_two_vpcs_stacked_on_one_column_move_together(self):
        spec = load([CLOUD, REGION,
                     {"id": "p", "type": "vpc", "label": "PROD VPC", "cidr": "10.11.0.0/16", "in": "region"},
                     {"id": "d", "type": "vpc", "label": "DEV VPC", "cidr": "10.13.0.0/16", "in": "region"}],
                    [{"id": "ep", "icon": EC2, "label": "EC2", "in": "p", "at": ["a", "r1"]},
                     {"id": "ed", "icon": EC2, "label": "EC2", "in": "d", "at": ["a", "r2"]}], ["a"], ["r1", "r2"])
        g = solve(spec)
        self.assertLessEqual(abs(off_x(g, "ep", "p")), 1)
        self.assertLessEqual(abs(off_x(g, "ed", "d")), 1)
        moves = [bs for ax, bs, _ in g.center_moves if ax == "x"]
        self.assertIn(("d", "p"), moves)                           # one move for both boxes

    def test_a_shared_track_moves_by_the_smaller_wish(self):
        # one column, two aligned VPCs: d's node sits 10 px right of the track (dx), so d
        # wants 5 px less; the track moves by d's wish, never past it
        spec = load([CLOUD, REGION,
                     {"id": "p", "type": "vpc", "label": "PROD VPC", "cidr": "10.11.0.0/16", "in": "region"},
                     {"id": "d", "type": "vpc", "label": "DEV VPC", "cidr": "10.13.0.0/16", "in": "region"}],
                    [{"id": "ep", "icon": EC2, "label": "EC2", "in": "p", "at": ["a", "r1"]},
                     {"id": "ed", "icon": EC2, "label": "EC2", "in": "d", "at": ["a", "r2"], "dx": 10}],
                    ["a"], ["r1", "r2"])
        before, g = solve(spec, center=False), solve(spec)
        self.assertLessEqual(abs(off_x(g, "ed", "d")), 1)
        self.assertLess(off_x(g, "ep", "p"), -3)                   # p is left short of its center
        self.assertLess(abs(off_x(g, "ep", "p")), abs(off_x(before, "ep", "p")))
        for gid in ("p", "d"):
            self.assertEqual(before.groups[gid].rect, g.groups[gid].rect)

    def test_a_node_of_the_parent_on_the_track_keeps_the_box_as_it_was(self):
        # the region's own node on the VPC's column would move without its box
        spec = load([CLOUD, REGION,
                     {"id": "v", "type": "vpc", "label": "Production VPC", "cidr": "10.11.0.0/16", "in": "region"}],
                    [{"id": "e", "icon": EC2, "label": "EC2", "in": "v", "at": ["a", "r1"]},
                     {"id": "s", "icon": "service/Amazon-Simple-Storage-Service", "label": "S3", "in": "region",
                      "at": ["a", "r2"]}], ["a"], ["r1", "r2"])
        before, g = solve(spec, center=False), solve(spec)
        self.assertEqual(before.nodes["e"].cx, g.nodes["e"].cx)
        self.assertEqual(before.nodes["s"].cx, g.nodes["s"].cx)

    def test_pad_left_or_pad_right_keeps_the_content_where_it_was(self):
        for pad in ("pad_left", "pad_right"):
            spec = load([CLOUD, REGION,
                         {"id": "v", "type": "vpc", "label": "Production VPC", "cidr": "10.11.0.0/16",
                          "in": "region", pad: 20}],
                        [{"id": "e", "icon": EC2, "label": "EC2", "in": "v", "at": ["a", "r"]}], ["a"], ["r"])
            before, g = solve(spec, center=False), solve(spec)
            self.assertEqual(before.nodes["e"].cx, g.nodes["e"].cx, pad)
            self.assertFalse([bs for ax, bs, _ in g.center_moves if ax == "x" and "v" in bs], pad)

    def test_twins_move_alike(self):
        spec = load([CLOUD, REGION,
                     {"id": "a", "type": "vpc", "label": "Workload VPC", "cidr": "10.1.0.0/16", "in": "region"},
                     {"id": "b", "type": "vpc", "label": "Shared services VPC", "cidr": "10.2.0.0/16", "in": "region"}],
                    [{"id": "ea", "icon": EC2, "label": "EC2", "in": "a", "at": ["c1", "r"]},
                     {"id": "eb", "icon": EC2, "label": "EC2", "in": "b", "at": ["c2", "r"]}], ["c1", "c2"], ["r"])
        g = solve(spec)
        ra, rb = g.groups["a"].rect, g.groups["b"].rect
        self.assertEqual(ra.x1 - ra.x0, rb.x1 - rb.x0)
        self.assertEqual(g.nodes["ea"].cx - ra.x0, g.nodes["eb"].cx - rb.x0)
        self.assertLessEqual(abs(off_x(g, "ea", "a")), 1)
        self.assertFalse([w for w in g.warnings if "unlike" in w])

    def test_min_h_centers_vertically_below_the_header(self):
        spec = load([CLOUD, {"id": "v", "type": "vpc", "label": "VPC", "in": "cloud", "min_h": 300}],
                    [{"id": "e", "icon": EC2, "label": "EC2", "in": "v", "at": ["a", "r"]}], ["a"], ["r"])
        before, g = solve(spec, center=False), solve(spec)
        bare = solve(load([CLOUD, {"id": "v", "type": "vpc", "label": "VPC", "in": "cloud"}],
                          [{"id": "e", "icon": EC2, "label": "EC2", "in": "v", "at": ["a", "r"]}], ["a"], ["r"]))
        rb, fb = bare.groups["v"].rect, bare.nodes["e"].footprint()
        need_bottom = rb.y1 - fb.y1                                  # the bottom room without min_h
        r, f0, f1 = g.groups["v"].rect, before.nodes["e"].footprint(), g.nodes["e"].footprint()
        spare = (r.y1 - f0.y1) - need_bottom
        self.assertGreater(spare, 100)                               # all spare height below
        self.assertEqual(f0.y0 - r.y0, fb.y0 - rb.y0)                # the header inset above
        # the header inset stays above; the spare height beyond it is split evenly
        self.assertLessEqual(abs((f1.y0 - f0.y0) - spare / 2), 1)
        r0 = before.groups["v"].rect
        self.assertEqual((r0.y0, r0.y1, r0.x1 - r0.x0), (r.y0, r.y1, r.x1 - r.x0))

    def test_a_border_node_stays_on_its_border(self):
        spec = load([CLOUD, REGION,
                     {"id": "v", "type": "vpc", "label": "Production VPC with a long title", "in": "region"}],
                    [{"id": "igw", "icon": "resource/Amazon-VPC_Internet-Gateway", "label": "IGW", "on": "v",
                      "at": ["g", "r"]},
                     {"id": "e", "icon": EC2, "label": "EC2", "in": "v", "at": ["a", "r"]}], ["g", "a"], ["r"])
        g = solve(spec)
        self.assertEqual(g.nodes["igw"].cx, g.groups["v"].rect.x0)

    def test_an_xy_number_is_kept(self):
        spec = load([CLOUD, REGION,
                     {"id": "v", "type": "vpc", "label": "Production VPC", "cidr": "10.11.0.0/16", "in": "region"}],
                    [{"id": "e", "icon": EC2, "label": "EC2", "in": "v", "xy": [120, 160]}], ["a"], ["r"])
        before, g = solve(spec, center=False), solve(spec)
        self.assertEqual((before.nodes["e"].cx, before.nodes["e"].cy), (g.nodes["e"].cx, g.nodes["e"].cy))

    def test_a_shared_track_with_a_nested_box_moves_alike_in_any_declaration_order(self):
        # VPC A's node, VPC B's own node and subnet C's (inside B) node on one column: the
        # unit is A and B with C's box carried inside B, whichever VPC comes first
        a = {"id": "A", "type": "vpc", "label": "VPC A with a long title", "cidr": "10.0.0.0/16", "in": "region"}
        b = {"id": "B", "type": "vpc", "label": "B", "in": "region"}
        c = {"id": "C", "type": "private", "label": "Private subnet C long", "in": "B"}
        nodes = [{"id": "a", "icon": EC2, "label": "a", "in": "A", "at": ["c", "r1"]},
                 {"id": "b", "icon": EC2, "label": "b", "in": "B", "at": ["c", "r2"]},
                 {"id": "cc", "icon": EC2, "label": "c", "in": "C", "at": ["c", "r3"]}]
        seen = []
        for groups in ([a, b, c], [b, c, a]):
            g = solve(load([CLOUD, REGION] + groups, nodes, ["c"], ["r1", "r2", "r3"]))
            seen.append(({k: g.groups[k].rect for k in "ABC"}, {k: g.nodes[k].cx for k in ("a", "b", "cc")},
                         sorted((ax, bs, sh) for ax, bs, sh in g.center_moves)))
            for ax, bs, _ in g.center_moves:
                self.assertFalse("C" in bs and "B" in bs, bs)     # never a box with its ancestor
        self.assertEqual(seen[0], seen[1])

    def test_a_box_spanning_a_moved_track_keeps_its_pad(self):
        # an empty VPC spanning the column with pad_left: 40 holds that column where it is,
        # whichever VPC comes first
        v = {"id": "V", "type": "vpc", "label": "VPC with a long title here", "cidr": "10.0.0.0/16", "in": "region"}
        e = {"id": "E", "type": "vpc", "label": "E", "in": "region", "span": {"cols": ["c", "c"]}, "pad_left": 40}
        nodes = [{"id": "v", "icon": EC2, "label": "v", "in": "V", "at": ["c", "r1"]}]
        for groups in ([v, e], [e, v]):
            spec = load([CLOUD, REGION] + groups, nodes, ["c"], ["r1", "r2"])
            before, after = solve(spec, center=False), solve(spec)
            self.assertEqual(before.cols, after.cols)
            self.assertEqual(before.nodes["v"].cx, after.nodes["v"].cx)

    def test_an_overlay_spanning_a_moved_track_keeps_its_pad(self):
        # an overlay over another VPC's node spans the column too: with pad_left set the
        # column stays, without it the VPC's node moves toward the middle (as far as the
        # next column lets it)
        for pad in (None, 40):
            ov = {"id": "S", "type": "sg", "label": "SG", "over": ["w"], "span": {"cols": ["c", "d"]}}
            if pad:
                ov["pad_left"] = pad
            spec = load([CLOUD, REGION,
                         {"id": "V", "type": "vpc", "label": "VPC with a long title here", "cidr": "10.0.0.0/16",
                          "in": "region"},
                         {"id": "W", "type": "vpc", "label": "W", "in": "region"}, ov],
                        [{"id": "v", "icon": EC2, "label": "v", "in": "V", "at": ["c", "r1"]},
                         {"id": "w", "icon": EC2, "label": "w", "in": "W", "at": ["d", "r2"]}],
                        ["c", "d"], ["r1", "r2"])
            before, after = solve(spec, center=False), solve(spec)
            if pad:
                self.assertEqual(before.cols, after.cols)
            else:
                self.assertLess(abs(off_x(after, "v", "V")), abs(off_x(before, "v", "V")))

    def test_a_backward_move_keeps_every_coordinate_at_or_above_zero(self):
        # a node dx 148 in a min_w 160 VPC wants to move left, but its column is already
        # at 0 (the outside node reads the VPC's left edge, so the VPC does not move)
        spec = load([{"id": "V", "type": "vpc", "label": "V", "min_w": 160}],
                    [{"id": "v", "icon": EC2, "label": "v", "in": "V", "at": ["c", "r1"], "dx": 148},
                     {"id": "o", "icon": EC2, "label": "o", "xy": ["V.x0", 300]}], ["c"], ["r1"])
        before, after = solve(spec, center=False), solve(spec)
        self.assertEqual(before.cols["c"], 0)
        self.assertGreaterEqual(after.cols["c"], 0)
        self.assertEqual(before.groups["V"].rect, after.groups["V"].rect)

    def test_the_minimal_solve_is_unchanged_without_the_decision(self):
        spec = LP.load(CORPUS / "twin" / "center-stacked-vpcs.layout.yaml")
        g = LS.solve(spec, [])
        self.assertEqual(g.center_moves, [])
        self.assertEqual(g.centered, {})


class FeedbackTest(unittest.TestCase):
    def test_bracket_measures_the_solved_gap(self):
        geom = M.Geometry(mode="document", S=48, canvas_w=0, canvas_h=0,
                          cols={"a": 100.0, "b": 220.0}, rows={})
        self.assertEqual(layout.bracket(geom, "x", 150), ("col:a", "col:b", 120.0))
        geom.centered = {"x": {"col:b": 20.0}}                     # b drawn 20 px right of its solve
        self.assertEqual(layout.bracket(geom, "x", 150), ("col:a", "col:b", 100.0))


def run_main(path, *args):
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp:
        draft = Path(tmp) / "x.draft.svg"
        with contextlib.redirect_stdout(out):
            code = layout.main([str(path), "-o", str(draft), *args])
        return code, out.getvalue(), draft.read_text(encoding="utf-8")


class EndToEndTest(unittest.TestCase):
    def test_the_repro_draws_each_ec2_in_the_middle_of_its_vpc(self):
        code, text, svg = run_main(CORPUS / "twin" / "center-stacked-vpcs.layout.yaml")
        self.assertIn("Layout OK", text)
        self.assertIn("center-in-box: 2 box(es) centered", text)
        vpcs = [tuple(map(float, m)) for m in re.findall(
            r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" fill="none" stroke="#8C4FFF"', svg)]
        icons = [tuple(map(float, m)) for m in re.findall(
            r'<image [^>]*?x="([\d.]+)" y="([\d.]+)" width="48" height="48"', svg)]
        for name_y in (95.0, 426.0):                               # PROD VPC, DEV VPC
            x, y, w, h = next(v for v in vpcs if abs(v[1] - name_y) < 60)
            ix = next(i[0] for i in icons if x < i[0] < x + w and y < i[1] < y + h)
            self.assertLessEqual(abs((ix + 24) - (x + w / 2)), 1)

    def test_a_centered_redraw_that_scores_worse_is_not_kept(self):
        # centering GWLB in the Security VPC lets the row rise, and the IGW on the App
        # VPC's left border then meets that VPC's badge (BADGE NEAR ICON)
        code, text, _ = run_main(CORPUS / "qa" / "ex-gwlb-slide-arrowhead-on-border.layout.yaml",
                                 "--mode", "slide", "--title")
        self.assertIn("center-in-box: not applied, the centered redraw scores worse", text)
        self.assertIn("Layout OK", text)


    def test_no_check_keeps_the_canvas_size_rule(self):
        # --no-check skips the check and the rule verdict, not the canvas rule: a centered
        # redraw that needs a taller canvas (here forced: centering x can move a node under
        # a badge and the y solve then needs more room) is not kept
        spec = load([CLOUD, REGION,
                     {"id": "v", "type": "vpc", "label": "Production VPC", "cidr": "10.11.0.0/16", "in": "region"}],
                    [{"id": "e", "icon": EC2, "label": "EC2", "in": "v", "at": ["a", "r"]}], ["a"], ["r"])
        b = layout.build(spec, [], {}, None, "t.layout.yaml")
        self.assertTrue(b.geom.center_possible)
        real = layout.build

        def taller(*args, **kwargs):
            out = real(*args, **kwargs)
            if out.geom.centered:
                out.geom.canvas_h += 4
            return out

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(layout, "build", taller):
            result, line = layout.center_in_box((b, b.svg, 0, [], 0, [], {}), "t.layout.yaml",
                                                Path(tmp), layout.RuleGuard(), no_check=True)
        self.assertIs(result[0], b)
        self.assertEqual(line, "center-in-box: not applied, the centered redraw needs a larger canvas")

    def test_a_new_tier0_identity_is_refused_even_when_the_count_drops(self):
        import rules
        spec = load([CLOUD, REGION,
                     {"id": "v", "type": "vpc", "label": "Production VPC", "cidr": "10.11.0.0/16", "in": "region"}],
                    [{"id": "e", "icon": EC2, "label": "EC2", "in": "v", "at": ["a", "r"]}], ["a"], ["r"])

        class Guard(layout.RuleGuard):
            # uncentered: two tier-0 violations; centered: one, but on another element
            def check(self, spec, geom, data):
                if geom.centered:
                    return [rules.Violation("R-label", ("node:e",), "z", code="L2")]
                return [rules.Violation("R-label", ("group:v",), "x", code="L1"),
                        rules.Violation("R-label", ("group:region",), "y", code="L1")]

            def problems(self, data):
                return []

        with tempfile.TemporaryDirectory() as tmp:
            b = layout.build(spec, [], {}, None, "t.layout.yaml")
            self.assertTrue(b.geom.center_possible)
            guard = Guard(protect=True, selection=True)
            self.assertTrue(guard.admits(b, b.svg, b, b.svg))
            result, line = layout.center_in_box((b, b.svg, 0, [], 0, [], {}), "t.layout.yaml",
                                                Path(tmp), guard)
        self.assertIs(result[0], b)
        self.assertIn("center-in-box: not applied, the centered redraw adds a tier-0 violation", line)

if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]] + [a for a in sys.argv[1:] if a != "-v"],
                  verbosity=2 if "-v" in sys.argv else 1)
