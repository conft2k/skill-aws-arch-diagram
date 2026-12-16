"""check_layout: a connector label skimmed by another connector's line; a connector off the
canvas or out of the box both of its ends are in.

    python3 tests/test_check_layout.py

A connector label sits above its own line (hand drafts as close as 3px) or 8px or more
beside or below it, so a line within 4px of its top or a side is another connector's
(the replication label under the ALB → endpoint line in the ecs-fargate run), while a
line just under its bottom edge is its own.

A connector whose ends are both inside one box (the AWS Cloud, a Region, a VPC) stays in
it: a route out past its border and back in is a detour (LINE LEAVES BOX), and any route
past the canvas edge is cut off in the render (LINE OFF CANVAS). A line between nodes in
different boxes, one ending at a gateway on the border, and a bracket whose stem leads
out of the box are not detours.
"""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_layout as CL  # noqa: E402


def svg(*parts):
    body = "\n".join(parts)
    return ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 300">'
                         f'<rect x="0" y="0" width="600" height="300" fill="#FFFFFF"/>{body}</svg>')


LINE = '<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#232F3E" stroke-width="1.5"/>'
TEXT = '<text x="{x}" y="{y}" font-size="12" text-anchor="{a}" fill="#545B64">{s}</text>'


class AutomaticRepairs(unittest.TestCase):
    def test_automatic_plan_keeps_fixed_answers_and_manual_problems(self):
        parts = (
            '<text x="40" y="40" font-size="8">Small annotation</text>',
            LINE.format(x1=100, y1=180, x2=500, y2=180).replace("/>", ' data-flow="0"/>'),
            LINE.format(x1=200, y1=180, x2=450, y2=180).replace("/>", ' data-flow="1"/>'),
        )
        full = CL.Advisor(svg(*parts))
        full.plan()
        automatic = CL.Advisor(svg(*parts))
        _, accepted = automatic.plan(auto_only=True)
        self.assertEqual([iss.kind for iss, _ in accepted], ["SMALL TEXT"])
        self.assertEqual(ET.tostring(automatic.root), ET.tostring(full.root))
        self.assertTrue(any(i.kind == "LINE ON LINE" for i in CL.run_checks(automatic.root)))


def near(root):
    return [i.msg for i in CL.run_checks(root) if i.msg.startswith("LINE NEAR TEXT")]


class ConnectorLabelNearLine(unittest.TestCase):
    def setUp(self):
        # A vertical connector at x=300 and its label 10px to the left (anchor end).
        self.own = LINE.format(x1=300, y1=60, x2=300, y2=240)

    def test_line_over_the_top(self):
        """The label's glyph top (y - 9) 2px under a horizontal connector: flagged."""
        msgs = near(svg(self.own, LINE.format(x1=100, y1=154, x2=500, y2=154),
                        TEXT.format(x=290, y=165, a="end", s="replication")))
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("'replication'", msgs[0])

    def test_line_clear_of_the_top(self):
        msgs = near(svg(self.own, LINE.format(x1=100, y1=154, x2=500, y2=154),
                        TEXT.format(x=290, y=168, a="end", s="replication")))
        self.assertEqual(msgs, [])

    def test_line_beside(self):
        """A vertical connector 2px left of the label box (x0 = 217.4): flagged."""
        msgs = near(svg(self.own, LINE.format(x1=215.4, y1=60, x2=215.4, y2=240),
                        TEXT.format(x=290, y=165, a="end", s="replication")))
        self.assertEqual(len(msgs), 1, msgs)

    def test_own_line_just_below(self):
        """A label 6px above its own horizontal line (bottom edge 3px above it): not flagged."""
        msgs = near(svg(LINE.format(x1=100, y1=154, x2=500, y2=154),
                        TEXT.format(x=300, y=148, a="middle", s="HTTPS :443")))
        self.assertEqual(msgs, [])


class ConnectorInHeader(unittest.TestCase):
    HEADER = ('<g id="group:sn"><rect x="100" y="100" width="300" height="180" fill="none" '
              'stroke="#00A4A6"/><image href="bundle:group/Private-subnet_32" x="100" y="100" '
              'width="24" height="24"/><text x="132" y="118" font-size="14" font-weight="600">'
              'App subnet</text><text x="132" y="134" font-size="12">2001:db8::/64</text></g>')

    def hits(self, *parts):
        return [i for i in CL.run_checks(svg(self.HEADER, *parts)) if i.kind == "LINE IN HEADER"]

    def test_band_boundaries_use_the_existing_half_pixel_tolerance(self):
        # The CIDR descender ends at 137, so the tested interior ends at 136.5.
        for y, hit in ((100.5, False), (100.501, True), (136.499, True),
                       (136.5, False), (137, False)):
            with self.subTest(y=y):
                self.assertEqual(bool(self.hits(LINE.format(x1=90, y1=y, x2=390, y2=y))), hit)
        for x, hit in ((100, False), (100.5, False), (100.501, True)):
            with self.subTest(x=x):
                self.assertEqual(bool(self.hits(LINE.format(x1=x, y1=80, x2=x, y2=180))), hit)

    def test_message_names_the_gap_and_the_move(self):
        line = LINE.format(x1=126, y1=80, x2=126, y2=180)
        iss, = self.hits(line)
        self.assertIn("the header band of box 'App subnet' (group:sn) between its badge and title", iss.msg)
        self.assertRegex(iss.msg, r"move this run right [\d.]+px")
        adv = CL.Advisor(svg(self.HEADER, line), engine=True)
        hint = adv.hint(next(i for i in adv.issues if i.kind == "LINE IN HEADER"))
        self.assertTrue(hint.text)
        self.assertFalse(hint.auto)

    def test_one_hit_per_edge_and_group_and_later_mask(self):
        lines = (f'<g id="edge:3">{LINE.format(x1=126, y1=80, x2=126, y2=180)}'
                 f'{LINE.format(x1=128, y1=80, x2=128, y2=180)}</g>')
        self.assertEqual(len(self.hits(lines)), 1)
        mask = '<rect x="125" y="100" width="4" height="38" fill="#FFFFFF"/>'
        self.assertEqual(self.hits(lines, mask), [])
        self.assertEqual(len(self.hits(mask, lines)), 1)

    def test_translated_groups_use_the_drawn_band(self):
        root = svg(f'<g transform="translate(50,20)">{self.HEADER}</g>',
                   LINE.format(x1=176, y1=100, x2=176, y2=200))
        iss, = [i for i in CL.run_checks(root) if i.kind == "LINE IN HEADER"]
        self.assertEqual(iss.ctx["band"][:2], (150, 120))

    def test_unowned_connectors_keep_document_order(self):
        parts = [LINE.format(x1=x, y1=80, x2=x, y2=180) for x in (128, 126, 130)]
        for _ in range(3):
            self.assertEqual([i.ctx["s"]["p"][0] for i in self.hits(*parts)], [128, 126, 130])


ICON = '<image href="bundle:service/AWS-Lambda" x="{x}" y="{y}" width="48" height="48"/>'
POLY = '<polyline points="{pts}" fill="none" stroke="#232F3E" stroke-width="1.5" marker-end="url(#arrow)"/>'
BOX = '<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="#232F3E" stroke-width="2"/>'
TITLE = '<text x="{x}" y="{y}" font-size="14" font-weight="bold" fill="#232F3E">{s}</text>'
# A box (100,40)–(500,260) titled "AWS Cloud" with two nodes inside it: a at (180,80), b at (180,180).
CLOUD = (BOX.format(x=100, y=40, w=400, h=220), TITLE.format(x=112, y=58, s="AWS Cloud"),
         ICON.format(x=180, y=80), ICON.format(x=180, y=180))


def detours(root, kinds=("LINE OFF CANVAS", "LINE LEAVES BOX")):
    return [i for i in CL.run_checks(root) if i.kind in kinds]


class ConnectorOffCanvas(unittest.TestCase):
    def test_past_the_left_edge(self):
        msgs = [i.msg for i in detours(svg(POLY.format(pts="176,104 -6,104 -6,204 176,204")))]
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("LINE OFF CANVAS connector (-6,104)→(-6,204) runs 6px past the left edge of the 600 × 300 "
                      "canvas", msgs[0])

    def test_on_the_edge(self):
        msgs = [i.msg for i in detours(svg(POLY.format(pts="176,104 300,104 300,300")))]
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("runs on the bottom edge", msgs[0])

    def test_inside(self):
        self.assertEqual(detours(svg(POLY.format(pts="176,104 4,104 4,204 176,204"))), [])

    def test_fix_moves_the_outer_run_in(self):
        root = svg(POLY.format(pts="176,104 -6,104 -6,204 176,204"))
        adv = CL.Advisor(root)
        iss, = [i for i in adv.issues if i.kind == "LINE OFF CANVAS"]
        h = adv.hint(iss)
        self.assertIn("move the run polyline segment (-6,104)→(-6,204) right 18px to (12,104)→(12,204)", h.text)
        CL.apply_tree(root, h.edits)
        self.assertEqual(detours(root), [])


class ConnectorLeavesBox(unittest.TestCase):
    def test_detour_past_the_border(self):
        """a → b out past the Cloud's right border and back in: flagged, named by its title."""
        iss = detours(svg(*CLOUD, POLY.format(pts="232,104 540,104 540,204 232,204")))
        self.assertEqual([i.kind for i in iss], ["LINE LEAVES BOX"])
        self.assertIn("connector (540,104)→(540,204) runs 40px out past the right border of 'AWS Cloud' "
                      "(100,40 400×220) and back in — both of its ends are inside that box", iss[0].msg)

    def test_fix_brings_the_run_inside(self):
        root = svg(*CLOUD, POLY.format(pts="232,104 540,104 540,204 232,204"))
        adv = CL.Advisor(root)
        iss, = [i for i in adv.issues if i.kind == "LINE LEAVES BOX"]
        h = adv.hint(iss)
        self.assertIn("move the run polyline segment (540,104)→(540,204) left 52px to (488,104)→(488,204)", h.text)
        self.assertIn("12px inside the right border of rect 'AWS Cloud'", h.text)
        CL.apply_tree(root, h.edits)
        self.assertEqual(detours(root), [])

    def test_route_inside(self):
        self.assertEqual(detours(svg(*CLOUD, POLY.format(pts="232,104 300,104 300,204 232,204"))), [])

    def test_line_to_a_node_outside_crosses_on_purpose(self):
        """b inside the Cloud → a node right of it: the line crosses the border, not a detour."""
        self.assertEqual(detours(svg(*CLOUD, ICON.format(x=530, y=180),
                                     POLY.format(pts="232,204 380,204 380,120 520,120 520,176"))), [])

    def test_gateway_on_the_border(self):
        """An end at a gateway sitting across the border belongs to both sides of it."""
        gw = ('<image href="bundle:resource/Amazon-VPC_Internet-Gateway" x="476" y="120" width="48" '
              'height="48"/>', '<rect x="476" y="120" width="48" height="48" fill="#FFFFFF"/>')
        self.assertEqual(detours(svg(*CLOUD, gw[1], gw[0],
                                     POLY.format(pts="490,116 490,20 206,20 206,76"))), [])

    def test_bracket_stem_leads_out(self):
        """A bracket gathering a and b with its bar outside the box and a stem to a node
        outside it: a net whose ends are not all in the box."""
        bar = '<polyline points="232,104 520,104 520,204 232,204" fill="none" stroke="#232F3E" stroke-width="1.5"/>'
        stem = LINE.format(x1=520, y1=154, x2=540, y2=154)
        self.assertEqual(detours(svg(*CLOUD, ICON.format(x=544, y=130), bar, stem)), [])

    def test_two_edges_out_of_one_node(self):
        """Two edges leaving a at the same point are two edges, not a net joined there: a → b
        is a detour although a's other edge goes to a node left of the box."""
        out = ICON.format(x=20, y=230)
        iss = detours(svg(*CLOUD, out, POLY.format(pts="176,104 80,104 80,204 176,204"),
                          POLY.format(pts="176,104 80,104 80,140 44,140 44,226")))
        self.assertEqual([(i.kind, CL.fmt(i.ctx["s"])) for i in iss], [("LINE LEAVES BOX", "(80,104)→(80,204)")],
                         [i.msg for i in iss])


def hint_of(root, kind="LINE LEAVES BOX", seg=None):
    adv = CL.Advisor(root)
    iss = [i for i in adv.issues if i.kind == kind and (seg is None or CL.fmt(i.ctx["s"]) == seg)]
    return adv, iss, adv.hint(iss[0])


class DetourNets(unittest.TestCase):
    """The fix for a detour moves the other lines of its net with it (a branch's end on the
    trunk, a bracket's stem, the next <line> piece of a route), shifts a point two collinear
    runs share once, and is never a move that cuts a line off its net."""

    def check_fix(self, parts, seg, *want):
        root = svg(*CLOUD, *parts)
        _, _, h = hint_of(root, seg=seg)
        for w in want:
            self.assertIn(w, h.text)
        before = CL.loose_ends(root)
        CL.apply_tree(root, h.edits)
        self.assertEqual(detours(root), [])
        self.assertEqual(set(CL.loose_ends(root)), set(before))
        return root

    def test_trunk_takes_its_branch(self):
        self.check_fix([ICON.format(x=380, y=180), POLY.format(pts="206,76 206,20 404,20 404,176"),
                        POLY.format(pts="300,20 300,150 228,150 228,204")], "(206,20)→(404,20)",
                       "down 32px to (206,52)→(404,52), with the end of polyline segment (300,20)→(300,150)")

    def test_bracket_takes_its_stem(self):
        bar = '<polyline points="232,104 540,104 540,204 232,204" fill="none" stroke="#232F3E" stroke-width="1.5"/>'
        root = self.check_fix([ICON.format(x=380, y=130), bar, POLY.format(pts="540,154 432,154")],
                              "(540,104)→(540,204)", "with the end of polyline segment (540,154)→(432,154)")
        stem = [e for e in root.iter() if e.get("points", "").endswith("432,154")]
        self.assertEqual(stem[0].get("points"), "488,154 432,154")

    def test_route_in_line_pieces(self):
        """A detour drawn as three <line>s: the middle one moves with the ends of the others."""
        root = self.check_fix([ICON.format(x=380, y=80), LINE.format(x1=206, y1=76, x2=206, y2=20),
                               LINE.format(x1=206, y1=20, x2=404, y2=20), LINE.format(x1=404, y1=20, x2=404, y2=76)],
                              "(206,20)→(404,20)", "with the ends of line (206,76)→(206,20), line (404,20)→(404,76)")
        self.assertEqual(sorted((e.get("y1"), e.get("y2")) for e in root.iter(NS_LINE)),
                         [("52", "52"), ("52", "76"), ("76", "52")])

    def test_collinear_runs_share_a_point(self):
        root = svg(*CLOUD, POLY.format(pts="232,104 540,104 540,150 540,204 232,204"))
        _, _, h = hint_of(root)
        self.assertEqual([e[3] for e in h.edits], ["232,104 488,104 488,150 488,204 232,204"])

    def test_end_running_along_the_run_declines(self):
        """A line whose end piece lies along the run to move: no move offered, only the why."""
        _, _, h = hint_of(svg(*CLOUD, ICON.format(x=380, y=80), POLY.format(pts="206,76 206,20 404,20 404,76"),
                              LINE.format(x1=250, y1=20, x2=300, y2=20)), seg="(206,20)→(404,20)")
        self.assertFalse(h.edits)
        self.assertIn("ends on it, running along it: move both lines together", h.text)

    def test_move_that_cuts_a_line_off_is_dirty(self):
        """trial() counts a new loose end (the branch's end off the trunk) as a new problem."""
        root = svg(*CLOUD, ICON.format(x=380, y=180), POLY.format(pts="206,76 206,20 404,20 404,176"),
                   POLY.format(pts="300,20 300,150 228,150 228,204"))
        adv, iss, _ = hint_of(root, seg="(206,20)→(404,20)")
        trunk = next(e for e in root.iter() if e.get("points", "").startswith("206,76"))
        ok, new = adv.trial([("attr", trunk, "points", "206,76 206,52 404,52 404,176")], iss[0].key)
        self.assertTrue(ok)
        self.assertIn("LOOSE END", [i.kind for i in new])

    def test_bus_below_the_box(self):
        """A bus line under the Cloud with drops up to two nodes and a feeder from a: its open
        ends touch nothing and say nothing about the box — the net's node ends are all in it."""
        iss = detours(svg(*CLOUD, ICON.format(x=400, y=180), LINE.format(x1=150, y1=280, x2=450, y2=280),
                          LINE.format(x1=204, y1=280, x2=204, y2=232), LINE.format(x1=424, y1=280, x2=424, y2=232),
                          POLY.format(pts="232,104 440,104 440,280")))
        self.assertEqual(sorted(CL.fmt(i.ctx["s"]) for i in iss),
                         ["(150,280)→(450,280)", "(204,280)→(204,232)", "(424,280)→(424,232)",
                          "(440,104)→(440,280)"], [i.msg for i in iss])

    def test_stub_to_nowhere_is_no_detour(self):
        """A line from one node that ends on nothing: no second end, so no way back in."""
        self.assertEqual(detours(svg(*CLOUD, POLY.format(pts="232,104 540,104"))), [])

    def test_stem_a_px_or_two_off_the_bar_joins_it(self):
        bar = '<polyline points="232,104 520,104 520,204 232,204" fill="none" stroke="#232F3E" stroke-width="1.5"/>'
        self.assertEqual(detours(svg(*CLOUD, ICON.format(x=544, y=130), bar,
                                     LINE.format(x1=522, y1=154, x2=540, y2=154))), [])


class OffCanvasOutOfBox(unittest.TestCase):
    def test_one_problem_for_one_segment(self):
        """Past the canvas edge and out of the box on the same side: one LINE OFF CANVAS that
        names the box too, and its fix brings the run inside the box."""
        root = svg(*CLOUD, POLY.format(pts="232,104 610,104 610,204 232,204"))
        iss = detours(root)
        self.assertEqual([i.kind for i in iss], ["LINE OFF CANVAS"], [i.msg for i in iss])
        self.assertIn("runs 10px past the right edge of the 600 × 300 canvas, 110px out past the right border of "
                      "'AWS Cloud' (100,40 400×220) where both of its ends are", iss[0].msg)
        _, _, h = hint_of(root, kind="LINE OFF CANVAS")
        self.assertIn("left 122px to (488,104)→(488,204)", h.text)
        self.assertNotIn("grow the viewBox", h.text)
        CL.apply_tree(root, h.edits)
        self.assertEqual(detours(root), [])

    def test_grow_the_viewbox(self):
        parts = (ICON.format(x=500, y=80), ICON.format(x=500, y=180), POLY.format(pts="552,104 610,104 610,204 552,204"))
        _, _, h = hint_of(svg(*parts), kind="LINE OFF CANVAS")
        self.assertIn("or grow the viewBox width to 626 (and the white background rect)", h.text)
        root = svg(*parts)
        adv = CL.Advisor(root, engine=True)
        h = adv.hint(adv.issues[0])
        self.assertNotIn("viewBox", h.text)
        self.assertIn("from the layout spec", h.text)

    def test_grow_past_the_slide_limit(self):
        """A 1100-wide canvas grown past 1108: its smallest text, 12px, under 10pt on a slide,
        said so; with 14px the smallest, 1126 still fits (11.5pt) and nothing is said."""
        def grown(fs):
            return ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 500">'
                                 '<rect x="0" y="0" width="1100" height="500" fill="#FFFFFF"/>'
                                 + ICON.format(x=1000, y=80) + ICON.format(x=1000, y=180)
                                 + f'<text x="1024" y="146" font-size="{fs}" text-anchor="middle" '
                                 'fill="#232F3E">Lambda</text>'
                                 + POLY.format(pts="1052,104 1110,104 1110,204 1052,204") + '</svg>')
        _, _, h = hint_of(grown(12), kind="LINE OFF CANVAS")
        self.assertIn("grow the viewBox width to 1126", h.text)
        self.assertIn(f"on a 16:9 slide that takes the smallest text (12px) under 10pt ({CL.slide_fit(12)})", h.text)
        self.assertIn("(≤ 1108 × 540 with a title band, × 604 without)", h.text)
        _, _, h = hint_of(grown(14), kind="LINE OFF CANVAS")
        self.assertIn("grow the viewBox width to 1126", h.text)
        self.assertNotIn("16:9", h.text)


NS_LINE = "{http://www.w3.org/2000/svg}line"
DASHED = ('<polyline points="{pts}" fill="none" stroke="#232F3E" stroke-width="1.5" stroke-dasharray="5,4" '
          'marker-end="url(#arrow)"/>')


def kinds(root, kind):
    return [i for i in CL.run_checks(root) if i.kind == kind]


def polylines(root):
    return [e.get("points") for e in root.iter() if e.tag.endswith("polyline")]


class LineOnLine(unittest.TestCase):
    """Two different flows on one run read as one line that splits unannounced; lines
    joined at a point (a trunk, a stem out of one port) are one net and share on purpose."""

    def test_two_flows_on_one_run(self):
        """a → b and c → d both on (300,104)→(300,204): flagged, once."""
        iss = kinds(svg(*CLOUD, ICON.format(x=380, y=80), ICON.format(x=380, y=180),
                        POLY.format(pts="232,104 300,104 300,204 232,204"),
                        POLY.format(pts="376,104 300,104 300,204 376,204")), "LINE ON LINE")
        self.assertEqual(len(iss), 1, [i.msg for i in iss])
        self.assertIn("runs on top of connector", iss[0].msg)
        self.assertEqual(iss[0].ctx["d"], 100)

    def test_engine_instances_sharing_a_leg(self):
        """The pre-fix draft of `ec2.* ..> cw` into a bottom-aligned flow column: two dashed
        lines on x=462 for 272px, ending 16px apart on CloudWatch."""
        head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 900">'
        root = ET.fromstring(head + DASHED.format(pts="398,180 462,180 462,730 482,730")
                             + DASHED.format(pts="398,458 462,458 462,746 482,746") + "</svg>")
        iss = kinds(root, "LINE ON LINE")
        self.assertEqual([(CL.fmt(i.ctx["s"]), CL.fmt(i.ctx["o"]), i.ctx["d"]) for i in iss],
                         [("(462,180)→(462,730)", "(462,458)→(462,746)", 272)])
        # their own lanes, 12px apart: clean
        root = ET.fromstring(head + DASHED.format(pts="398,180 474,180 474,730 494,730")
                             + DASHED.format(pts="398,458 462,458 462,746 494,746") + "</svg>")
        self.assertEqual(kinds(root, "LINE ON LINE"), [])

    def test_two_px_apart_reads_as_one(self):
        for dx, n in ((2, 1), (3, 0), (12, 0)):
            with self.subTest(dx=dx):
                root = svg(POLY.format(pts="100,50 300,50 300,250 400,250"),
                           POLY.format(pts=f"100,80 {300 + dx},80 {300 + dx},270 400,270"))
                self.assertEqual(len(kinds(root, "LINE ON LINE")), n)

    def test_short_touch_is_not_a_run(self):
        """8px or less in common: not flagged."""
        root = svg(POLY.format(pts="100,50 300,50 300,250"), POLY.format(pts="100,242 300,242 300,300"))
        self.assertEqual(kinds(root, "LINE ON LINE"), [])

    def test_trunk_merge_is_one_net(self):
        """A merge: the second instance stops on the first one's leg (a `trunk: true` line)."""
        root = svg(*CLOUD, ICON.format(x=380, y=130), POLY.format(pts="232,104 300,104 300,154 376,154"),
                   '<polyline points="232,204 300,204 300,154" fill="none" stroke="#232F3E" stroke-width="1.5"/>')
        self.assertEqual(kinds(root, "LINE ON LINE"), [])

    def test_stem_out_of_one_port(self):
        """A fork from one shared port: both lines start at one point and share their stem."""
        root = svg(*CLOUD, ICON.format(x=380, y=80), ICON.format(x=380, y=180),
                   POLY.format(pts="232,154 300,154 300,104 376,104"),
                   POLY.format(pts="232,154 300,154 300,204 376,204"))
        self.assertEqual(kinds(root, "LINE ON LINE"), [])

    def test_stem_of_two_flows_out_of_one_port(self):
        """Review x-fork-b: tgw -> enib.1 and tgw -> seni.2 both fell back to a VH out of the
        TGW's bottom port and shared its stem, so VPC B's ENI and the Security VPC's read as
        one straight line the TGW taps into. Drafts mark each connector's flow (data-flow):
        different values are two flows even from one point; one value (the instances of a
        `trunk: true` line) or none (hand-drawn) is still one net."""
        stem = '<polyline points="{pts}" fill="none" stroke="#232F3E" stroke-width="1.5" ' \
               'marker-end="url(#arrow)"{flow}/>'
        for fa, fb, n in (("3", "5.0", 1), ("3.0", "3.1", 1), ("3", "3", 0), (None, "5.0", 0), (None, None, 0)):
            with self.subTest(flows=(fa, fb)):
                root = svg(*CLOUD, ICON.format(x=380, y=80), ICON.format(x=380, y=180),
                           stem.format(pts="232,154 300,154 300,104 376,104",
                                       flow=f' data-flow="{fa}"' if fa else ""),
                           stem.format(pts="232,154 300,154 300,204 376,204",
                                       flow=f' data-flow="{fb}"' if fb else ""))
                iss = kinds(root, "LINE ON LINE")
                self.assertEqual([(CL.fmt(i.ctx["s"]), i.ctx["d"]) for i in iss],
                                 [("(232,154)→(300,154)", 68)] * n, [i.msg for i in iss])

    def test_stem_of_two_flows_into_one_point(self):
        """The merge side: two flows ending at one point share their last run — flagged with
        different data-flow values; one `trunk: true` line's instances (one value) or lines
        without it are a merge."""
        stem = '<polyline points="{pts}" fill="none" stroke="#232F3E" stroke-width="1.5" ' \
               'marker-end="url(#arrow)"{flow}/>'
        for fa, fb, n in (("1.0", "2.0", 1), ("4", "4", 0), (None, None, 0)):
            with self.subTest(flows=(fa, fb)):
                root = svg(*CLOUD, ICON.format(x=380, y=130),
                           stem.format(pts="232,104 300,104 300,154 376,154",
                                       flow=f' data-flow="{fa}"' if fa else ""),
                           stem.format(pts="232,204 300,204 300,154 376,154",
                                       flow=f' data-flow="{fb}"' if fb else ""))
                iss = kinds(root, "LINE ON LINE")
                self.assertEqual([i.ctx["d"] for i in iss], [76] * n, [i.msg for i in iss])

    def test_two_flows_on_one_line_through_a_gap(self):
        """Review rr-port xnt: tgw -> enib.1 turns left and tgw -> seni.2 right along one row
        out of TGW bottom ports 12px apart: one straight line through the gap, flagged for
        two spec lines; the 16 / 20px two lines into one side are split by read as two
        unless a third line crosses the gap; the instances of one `.*` line (one fanning
        out), lines without data-flow and lines touching (a join) are not reported."""
        leg = '<polyline points="{pts}" fill="none" stroke="#232F3E" stroke-width="1.5"{flow}/>'
        cross = POLY.format(pts="320,60 320,200")
        for a, b, fa, fb, extra, n in ((304, 316, "3.0", "5.0", (), 1), (310, 330, "3.0", "5.0", (), 0),
                                       (310, 330, "3.0", "5.0", (cross,), 1), (304, 316, "3.0", "3.1", (), 0),
                                       (304, 316, None, "5.0", (), 0), (310, 310, "3.0", "5.0", (), 0)):
            with self.subTest(gap=b - a, flows=(fa, fb), cross=bool(extra)):
                root = svg(*CLOUD, ICON.format(x=286, y=40),
                           leg.format(pts=f"{a},104 {a},150 150,150", flow=f' data-flow="{fa}"' if fa else ""),
                           leg.format(pts=f"{b},104 {b},150 450,150", flow=f' data-flow="{fb}"' if fb else ""),
                           *extra)
                iss = [i for i in kinds(root, "LINE ON LINE") if "lies on one line" in i.msg]
                self.assertEqual([i.ctx["d"] for i in iss], [b - a] * n, [i.msg for i in iss])

    def test_arrow_in_where_the_next_flow_leaves(self):
        """Y → T arrives at T's port and T → X leaves from it, sharing (320,144)→(376,144):
        two flows (it reads as Y forking to T and X), flagged solid or dashed, although an
        end of each sits on the other."""
        box = (BOX.format(x=100, y=20, w=400, h=260), TITLE.format(x=112, y=38, s="AWS Cloud"),
               ICON.format(x=380, y=120), ICON.format(x=180, y=200), ICON.format(x=180, y=60))
        for out in (POLY, DASHED):
            with self.subTest(dashed=out is DASHED):
                iss = kinds(svg(*box, POLY.format(pts="232,224 320,224 320,144 376,144"),
                                out.format(pts="376,144 320,144 320,84 232,84")), "LINE ON LINE")
                self.assertEqual([(CL.fmt(i.ctx["s"]), CL.fmt(i.ctx["o"]), i.ctx["d"]) for i in iss],
                                 [("(320,144)→(376,144)", "(376,144)→(320,144)", 56)], [i.msg for i in iss])

    def test_detour_back_onto_the_next_flows_port(self):
        """Review t4_one_bottom: alb → ec2.2's UHVH ends at EC2's right port (382,426), the
        point ec2.2 ..> cw leaves from going right: 48px on top of each other, flagged; on a
        port of its own 12px up, clean."""
        head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 520">'
        for end, n in ((426, 1), (414, 0)):
            with self.subTest(end=end):
                root = ET.fromstring(head + POLY.format(pts=f"224,290 430,290 430,{end} 382,{end}")
                                     + DASHED.format(pts="382,426 462,426 462,458 494,458") + "</svg>")
                iss = kinds(root, "LINE ON LINE")
                self.assertEqual(len(iss), n, [i.msg for i in iss])
                if n:
                    self.assertEqual(iss[0].ctx["d"], 48)

    def test_merge_into_one_port_is_one_net(self):
        """Both lines end at one point (a merge into one port): one net, not flagged."""
        root = svg(*CLOUD, ICON.format(x=380, y=130), POLY.format(pts="232,104 300,104 300,154 376,154"),
                   POLY.format(pts="232,204 300,204 300,154 376,154"))
        self.assertEqual(kinds(root, "LINE ON LINE"), [])

    def test_route_in_pieces_is_one_net(self):
        """A route drawn in pieces (the first, with no arrowhead, ends where the next starts)
        is one net; with an arrowhead at that point it is two flows."""
        for head, nets in (("", 1), (' marker-end="url(#arrow)"', 2)):
            with self.subTest(head=bool(head)):
                root = svg(*CLOUD, ICON.format(x=380, y=80),
                           f'<polyline points="232,204 300,204 300,150" fill="none" stroke="#232F3E"{head}/>',
                           POLY.format(pts="300,150 300,104 376,104"))
                paths = {}
                for seg in CL.collect(root)[1]:
                    if seg["kind"] == "connector":
                        paths.setdefault(id(seg["el"]), []).append(seg)
                self.assertEqual(len(set(CL.joined(paths).values())), nets)

    def test_hint_gives_one_its_own_lane(self):
        root = svg(*CLOUD, ICON.format(x=380, y=80), ICON.format(x=380, y=180),
                   POLY.format(pts="232,104 300,104 300,204 232,204"),
                   POLY.format(pts="376,104 300,104 300,204 376,204"))
        _, _, h = hint_of(root, kind="LINE ON LINE")
        self.assertIn("its own lane, 12px off the other line", h.text)
        CL.apply_tree(root, h.edits)
        self.assertEqual(kinds(root, "LINE ON LINE"), [])


class DetourHintsKeepTheRoute(unittest.TestCase):
    """A detour's fix never lands on another flow's run (nor on one an earlier hint took),
    never squeezes a U flat, takes the trunk's junction dot along; a bus's own label at its
    open end does not close the bus."""

    def test_fix_keeps_off_another_flows_run(self):
        """A → B out past the right border; C → D already runs at x=488 inside: the run comes
        in at 476 (HUG_CLEAR off C → D), not onto 488."""
        root = svg(*CLOUD, ICON.format(x=440, y=10), ICON.format(x=440, y=262),
                   POLY.format(pts="232,104 540,104 540,204 232,204"),
                   POLY.format(pts="464,62 464,70 488,70 488,250 464,250 464,258"))
        _, _, h = hint_of(root, seg="(540,104)→(540,204)")
        self.assertIn("to (476,104)→(476,204)", h.text)
        CL.apply_tree(root, h.edits)
        self.assertEqual(kinds(root, "LINE ON LINE"), [])

    def test_two_hints_take_two_lanes(self):
        """Two detours out past one border, hinted independently: the second keeps off the
        lane the first takes (both went to x=488 before)."""
        root = svg(BOX.format(x=100, y=40, w=400, h=220), TITLE.format(x=112, y=58, s="AWS Cloud"),
                   ICON.format(x=180, y=80), ICON.format(x=180, y=140), ICON.format(x=400, y=50),
                   ICON.format(x=400, y=200), POLY.format(pts="232,104 540,104 540,164 232,164"),
                   POLY.format(pts="452,74 548,74 548,224 452,224"))
        adv = CL.Advisor(root)
        hints = [adv.hint(i) for i in adv.issues]
        for h in hints:
            CL.apply_tree(root, h.edits)
        self.assertEqual(polylines(root), ["232,104 488,104 488,164 232,164", "452,74 476,74 476,224 452,224"])
        self.assertEqual(CL.run_checks(root), [])

    def test_no_target_squeezes_the_u_flat(self):
        """C → D's ends at x=472: every target inside the border leaves an end piece under
        MIN_ARROW (472 itself: zero-length, points 472,74 472,74 …): no move, the
        route-inside fallback instead."""
        root = svg(BOX.format(x=100, y=40, w=400, h=220), TITLE.format(x=112, y=58, s="AWS Cloud"),
                   ICON.format(x=420, y=50), ICON.format(x=420, y=200), POLY.format(pts="472,74 548,74 548,224 472,224"))
        _, _, h = hint_of(root)
        self.assertFalse(h.edits, h.text)
        self.assertIn("a bend between them instead of a detour around the outside", h.text)

    def test_zero_length_pieces_are_flagged(self):
        root = svg(POLY.format(pts="472,74 472,74 472,224 472,224"))
        msgs = [i.msg for i in CL.run_checks(root)]
        self.assertTrue(any(m.startswith("SHORT ARROW") and "has no length" in m for m in msgs), msgs)
        self.assertTrue(any(m.startswith("REPEATED POINT") and "(472,74)" in m for m in msgs), msgs)
        adv = CL.Advisor(root)
        rp, = [i for i in adv.issues if i.kind == "REPEATED POINT"]
        self.assertEqual(adv.hint(rp).edits[0][3], "472,74 472,224 472,224")

    def test_junction_dot_moves_with_the_trunk(self):
        dot = '<circle cx="300" cy="20" r="4" fill="#232F3E"/>'
        root = svg(*CLOUD, ICON.format(x=380, y=180), POLY.format(pts="206,76 206,20 404,20 404,176"),
                   POLY.format(pts="300,20 300,150 228,150 228,204"), dot)
        adv, iss, h = hint_of(root, seg="(206,20)→(404,20)")
        self.assertNotIn("but then", h.text)
        circle = next(e for e in root.iter() if e.tag.endswith("circle"))
        # a move that leaves the dot behind is a dirty one
        trunk = next(e for e in root.iter() if e.get("points", "").startswith("206,76"))
        branch = next(e for e in root.iter() if e.get("points", "").startswith("300,20"))
        ok, new = adv.trial([("attr", trunk, "points", "206,76 206,52 404,52 404,176"),
                             ("attr", branch, "points", "300,52 300,150 228,150 228,204")], iss[0].key)
        self.assertTrue(ok)
        self.assertIn("LOOSE DOT", [i.kind for i in new])
        CL.apply_tree(root, h.edits)
        self.assertEqual((circle.get("cx"), circle.get("cy")), ("300", "52"))
        self.assertEqual(CL.run_checks(root), [])

    def test_bus_label_does_not_close_the_bus(self):
        """The bus's name at its open end is its label, not something the end attaches to:
        the bus out under the Cloud is still a detour."""
        parts = (ICON.format(x=300, y=180), ICON.format(x=400, y=180), LINE.format(x1=150, y1=280, x2=450, y2=280),
                 LINE.format(x1=204, y1=280, x2=204, y2=232), LINE.format(x1=424, y1=280, x2=424, y2=232),
                 POLY.format(pts="232,104 520,104 520,280"), '<text x="456" y="284" font-size="12">bus</text>')
        iss = detours(svg(*CLOUD, *parts))
        self.assertIn("(150,280)→(450,280)", [CL.fmt(i.ctx["s"]) for i in iss])

    def test_arrow_into_a_label_attaches_to_it(self):
        """An arrowhead pointing into a label (a text-only end): the line ends there, so a
        line from a in the Cloud to a label outside it crosses on purpose."""
        root = svg(*CLOUD, POLY.format(pts="232,104 300,104 300,284 540,284"),
                   '<text x="546" y="288" font-size="12">On-premises</text>')
        self.assertEqual(detours(root), [])


class LooseEnd(unittest.TestCase):
    """A line no other line touches with an end (no arrowhead there) on nothing: a trunk
    branch cut off the line it was to merge into (centralized-egress, TGW labelled "TGW":
    App VPC B's AZ 2 stem stopped beside the lead, which entered the TGW from below)."""
    BARE = '<polyline points="{pts}" fill="none" stroke="#232F3E" stroke-width="1.5"/>'

    def test_branch_short_of_its_trunk(self):
        """lead a → T ends in T; the branch from b stops at (300,150), on no line: flagged."""
        root = svg(ICON.format(x=80, y=40), ICON.format(x=80, y=180), ICON.format(x=480, y=80),
                   POLY.format(pts="128,64 300,64 300,104 476,104"),
                   self.BARE.format(pts="128,204 300,204 300,150"))
        iss = kinds(root, "LOOSE END")
        self.assertEqual(len(iss), 1, [i.msg for i in iss])
        self.assertIn("(300,150)", iss[0].msg)

    def test_branch_on_its_trunk(self):
        """The same branch drawn up to the lead's vertical: one net, nothing flagged."""
        root = svg(ICON.format(x=80, y=40), ICON.format(x=80, y=180), ICON.format(x=480, y=80),
                   POLY.format(pts="128,64 300,64 300,104 476,104"),
                   self.BARE.format(pts="128,204 300,204 300,104"))
        self.assertEqual(kinds(root, "LOOSE END"), [])

    def test_arrowhead_and_bus_ends_are_not_loose(self):
        """An arrowhead end points at what it means; a bus line's open end has its drops."""
        root = svg(ICON.format(x=80, y=40), ICON.format(x=380, y=180), ICON.format(x=480, y=180),
                   POLY.format(pts="128,64 250,64"),                       # an arrow into empty space
                   self.BARE.format(pts="350,150 520,150"),                # a bus, both ends open
                   POLY.format(pts="404,150 404,176"), POLY.format(pts="504,150 504,176"))
        self.assertEqual(kinds(root, "LOOSE END"), [])

    # a's label and two sub lines, centered under its icon (80,40)–(128,88): baselines 106,
    # 122, 138 (the third more than 44px under the icon), as layout.py stacks them
    STACK = ('<text x="104" y="106" font-size="14" text-anchor="middle">SQS</text>'
             '<text x="104" y="122" font-size="12" text-anchor="middle">orders queue</text>'
             '<text x="104" y="138" font-size="12" text-anchor="middle">DLQ after 3</text>')

    def test_stem_under_a_label_stack(self):
        """A line leaving the bottom of a node with a label and two sub lines starts just
        under the third line: it starts at the node, nothing flagged."""
        root = svg(ICON.format(x=80, y=40), self.STACK, ICON.format(x=80, y=200),
                   POLY.format(pts="104,146 104,196"))
        self.assertEqual(kinds(root, "LOOSE END"), [])

    def test_follower_stem_short_of_its_lead(self):
        """The same stem stopping 20px above the lead (b → T under it): its far end is
        flagged, its start under the label stack is not."""
        root = svg(ICON.format(x=80, y=40), self.STACK, ICON.format(x=200, y=196), ICON.format(x=480, y=196),
                   POLY.format(pts="248,220 476,220"),
                   self.BARE.format(pts="104,146 104,200"))
        iss = kinds(root, "LOOSE END")
        self.assertEqual(len(iss), 1, [i.msg for i in iss])
        self.assertIn("ends at (104,200)", iss[0].msg)
        hint = CL.Advisor(root).hint(iss[0]).text
        self.assertIn("draw the line on", hint)
        self.assertNotIn("trunk", hint)             # a hand-drawn line: no layout spec, no trunk


class NodeLabelStack(unittest.TestCase):
    """A node's label and every sub line under it (label_stack: within STACK_REACH of the
    icon, then STACK_STEP apart) name that node, so a service named on its third line is
    not a connector label's; a centered line farther down is a connector's label again."""

    # q's label and two sub lines under its icon (80,40)–(128,88), the third 50px under it
    STACK = ('<text x="104" y="106" font-size="14" text-anchor="middle">SQS</text>'
             '<text x="104" y="122" font-size="12" text-anchor="middle">orders queue</text>'
             '<text x="104" y="138" font-size="12" text-anchor="middle">DLQ · DynamoDB</text>')

    def test_service_on_a_third_sub_line(self):
        """q → f straight down from under q's stack (the rr-loose svc repro): Layout OK."""
        self.assertGreater(138 - 88, CL.STACK_REACH)
        root = svg(ICON.format(x=80, y=40), self.STACK, ICON.format(x=80, y=200),
                   '<text x="104" y="266" font-size="14" text-anchor="middle">Lambda</text>',
                   POLY.format(pts="104,146 104,196"))
        self.assertEqual([i.msg for i in CL.run_checks(root)], [])

    def test_line_from_the_node_beside_its_stack(self):
        """q's other flow leaves its right side and runs down within LABEL_REACH of the third
        line (the rr-loose svc draft): a line of q's own still, Layout OK."""
        root = svg(ICON.format(x=80, y=40), self.STACK, ICON.format(x=80, y=200), ICON.format(x=180, y=200),
                   '<text x="104" y="266" font-size="14" text-anchor="middle">Lambda</text>',
                   '<text x="204" y="266" font-size="14" text-anchor="middle">Worker</text>',
                   POLY.format(pts="104,146 104,196"), POLY.format(pts="128,64 156,64 156,224 176,224"))
        self.assertEqual([i.msg for i in CL.run_checks(root)], [])

    def connector_label(self, y, label="writes · DynamoDB"):
        """A flow passing under q's stack at y + 7, labelled centered under q."""
        return svg(ICON.format(x=80, y=40), self.STACK, ICON.format(x=380, y=148),
                   POLY.format(pts=f"20,{y + 7} 376,{y + 7}"),
                   f'<text x="104" y="{y}" font-size="12" text-anchor="middle">{label}</text>')

    def test_connector_label_under_the_stack(self):
        """Centered under q but more than STACK_STEP under its last line: a connector label."""
        iss = kinds(self.connector_label(138 + CL.STACK_STEP + 6), "SERVICE AS TEXT")
        self.assertEqual(len(iss), 1, [i.msg for i in iss])
        self.assertIn("connector label 'writes · DynamoDB'", iss[0].msg)

    def test_label_of_a_flow_passing_under_the_stack(self):
        """The same line STACK_STEP under the last one, but with a flow that doesn't end on q
        passing right under it: that flow's label, not q's fourth line."""
        iss = kinds(self.connector_label(138 + CL.STACK_STEP), "SERVICE AS TEXT")
        self.assertEqual(len(iss), 1, [i.msg for i in iss])
        self.assertIn("connector label 'writes · DynamoDB'", iss[0].msg)

    def test_cidr_of_a_flow_passing_under_the_stack(self):
        """A bare CIDR there labels the flow, not q: it floats (CIDR OFF HEADER)."""
        iss = kinds(self.connector_label(138 + CL.STACK_STEP, "10.0.0.0/16"), "CIDR OFF HEADER")
        self.assertEqual(len(iss), 1, [i.msg for i in iss])
        self.assertIn("'10.0.0.0/16' floats inside a box", iss[0].msg)

    def test_next_line_over_a_stem_of_its_own(self):
        """A fourth line STACK_STEP under the third, with q's own stem leaving right under it:
        still q's own line."""
        root = svg(ICON.format(x=80, y=40), self.STACK,
                   '<text x="104" y="154" font-size="12" text-anchor="middle">writes · DynamoDB</text>',
                   ICON.format(x=80, y=220), POLY.format(pts="104,162 104,216"))
        self.assertEqual(kinds(root, "SERVICE AS TEXT"), [])
        self.assertEqual(kinds(root, "LOOSE END"), [])

    def test_side_label_of_a_stem_is_not_centered_into_the_stack(self):
        """'SQS' beside q's stem, 8px right of it under the stack: SERVICE AS TEXT asks to draw
        SQS as a node — centering it under q would put it on the stem."""
        root = svg(ICON.format(x=80, y=40),
                   '<text x="104" y="106" font-size="14" text-anchor="middle">Orders</text>'
                   '<text x="104" y="122" font-size="12" text-anchor="middle">orders queue</text>',
                   ICON.format(x=80, y=240), POLY.format(pts="104,130 104,236"),
                   '<text x="112" y="140" font-size="12">SQS</text>')
        iss = kinds(root, "SERVICE AS TEXT")
        self.assertEqual(len(iss), 1, [i.msg for i in iss])
        self.assertIn("draw 'SQS' as a node", CL.Advisor(root).hint(iss[0]).text)

    def test_text_near_icon(self):
        """A node's own stack may sit close to its icon; a connector label beside an icon, or
        a stack's last line just over the next node's icon, is still too close."""
        own = svg(ICON.format(x=80, y=40), self.STACK)
        self.assertEqual(kinds(own, "TEXT NEAR ICON"), [])
        beside = svg(ICON.format(x=80, y=40), self.STACK,
                     '<text x="134" y="70" font-size="12" fill="#545B64">poll</text>')
        self.assertEqual([i.msg for i in kinds(beside, "TEXT NEAR ICON")],
                         ["TEXT NEAR ICON  'poll' is within 8px of the icon at (80,40)"])
        over = svg(ICON.format(x=80, y=40), self.STACK, ICON.format(x=80, y=144))
        self.assertEqual([i.msg for i in kinds(over, "TEXT NEAR ICON")],
                         ["TEXT NEAR ICON  'DLQ · DynamoDB' is within 8px of the icon at (80,144)"])



class DraftNodeGroups(unittest.TestCase):
    """In a layout.py draft a node's lines are the ones in its <g id="node:<nid>"> (with its
    icon): a flow's leg beside the third line does not cut it off the node, and a connector
    label centered under a label-only node is not taken for the node's sub line. Hand-drawn
    SVGs (no such groups) fall back to label_stack, and attach line ends to the uncut stack."""

    G = '<g id="{id}">{body}</g>'

    def stack_beside_a_leg(self, third, groups):
        """q (80,100) with its label and two sub lines (the third, 50px under the icon, as
        given), its own stem down into q2 from BOTTOM_PORT_GAP under the third line, and m1's
        unrelated leg straight down 10px right of the third line, then right into m2."""
        g = (lambda gid, *parts: self.G.format(id=gid, body="".join(parts))) if groups else \
            (lambda gid, *parts: "".join(parts))
        right = 104 + CL.text_width(third, 12) / 2
        x = right + 10
        stack = ('<text x="104" y="166" font-size="14" text-anchor="middle">SQS</text>'
                 '<text x="104" y="182" font-size="12" text-anchor="middle">orders queue</text>'
                 f'<text x="104" y="198" font-size="12" text-anchor="middle">{third}</text>')
        return svg(g("node:q", ICON.format(x=80, y=100), stack),
                   g("node:q2", ICON.format(x=80, y=240)),
                   g("node:m1", ICON.format(x=x - 24, y=0),
                     f'<text x="{x}" y="66" font-size="14" text-anchor="middle">Worker</text>'),
                   g("node:m2", ICON.format(x=300, y=240)),
                   g("edge:0", POLY.format(pts=f"104,{198 + 8} 104,236")),
                   g("edge:1", POLY.format(pts=f"{x},74 {x},264 296,264")))

    def test_service_on_the_third_line_beside_a_leg(self):
        """The audit's P1 repro: no SERVICE AS TEXT, no LOOSE END (q's stem starts at q)."""
        root = self.stack_beside_a_leg("DLQ · DynamoDB", groups=True)
        self.assertGreater(198 - 148, CL.STACK_REACH)
        self.assertEqual([i.msg for i in CL.run_checks(root)], [])

    def test_cidr_on_the_third_line_beside_a_leg(self):
        """A bare CIDR sub line there is q's: no CIDR OFF HEADER."""
        root = self.stack_beside_a_leg("10.1.0.0/16", groups=True)
        self.assertEqual([i.msg for i in CL.run_checks(root)], [])

    def test_hand_drawn_stem_attaches_to_the_uncut_stack(self):
        """Without node groups the leg still cuts the third line off q's labels (it reads as
        the leg's label), but q's own stem starting under it is q's: no LOOSE END."""
        for third in ("DLQ · DynamoDB", "10.1.0.0/16"):
            with self.subTest(third=third):
                root = self.stack_beside_a_leg(third, groups=False)
                self.assertEqual(kinds(root, "LOOSE END"), [])
                texts, segs, _, icons, _ = CL.collect(root)
                q = next(i for i in icons if i["box"][1] == 100)
                self.assertEqual([t["y"] for t in CL.node_stacks(icons, texts, segs)[id(q["el"])]], [166, 182])
                self.assertEqual(next(b for i, b in CL.footprints(icons, texts) if i is q)[3], 198 + CL.K.GLYPH_DESCENT * 12)

    def label_under_a_label_only_node(self, groups):
        """p (180,40) labelled 'Lambda' only; the flow l → r passes under it at y=137 with its
        label centered under p, 42px under p's icon (within STACK_REACH)."""
        g = (lambda gid, *parts: self.G.format(id=gid, body="".join(parts))) if groups else \
            (lambda gid, *parts: "".join(parts))
        return svg(g("node:p", ICON.format(x=180, y=40),
                     '<text x="204" y="106" font-size="14" text-anchor="middle">Lambda</text>'),
                   g("node:l", ICON.format(x=0, y=113)), g("node:r", ICON.format(x=400, y=113)),
                   g("edge:0", POLY.format(pts="52,137 396,137")),
                   g("edge:0:label", '<text x="204" y="130" font-size="12" text-anchor="middle">'
                                     'writes · DynamoDB</text>'))

    def test_connector_label_under_a_label_only_node(self):
        """In a draft the label is the flow's (edge:0:label): SERVICE AS TEXT."""
        self.assertLessEqual(130 - 88, CL.STACK_REACH)
        iss = kinds(self.label_under_a_label_only_node(groups=True), "SERVICE AS TEXT")
        self.assertEqual(len(iss), 1, [i.msg for i in iss])
        self.assertIn("connector label 'writes · DynamoDB'", iss[0].msg)

    def test_hand_drawn_label_under_a_label_only_node(self):
        """Without groups, a centered line that close under the icon is read as p's sub line."""
        self.assertEqual(kinds(self.label_under_a_label_only_node(groups=False), "SERVICE AS TEXT"), [])

    def test_owner_of_each_element(self):
        """collect records each element's nearest <g id> (None outside any)."""
        texts, segs, _, icons, _ = CL.collect(self.label_under_a_label_only_node(groups=True))
        self.assertEqual([t["own"] for t in texts], ["node:p", "edge:0:label"])
        self.assertEqual({s["own"] for s in segs if s["kind"] == "connector"}, {"edge:0"})
        self.assertEqual([i["own"] for i in icons], ["node:p", "node:l", "node:r"])
        texts, _, _, icons, _ = CL.collect(self.label_under_a_label_only_node(groups=False))
        self.assertEqual({t["own"] for t in texts} | {i["own"] for i in icons}, {None})


class InLineClose(unittest.TestCase):
    def test_limits(self):
        """Under 16px (24 with a crossing) reads as one line; exactly at a limit does not,
        nor just under it by float noise (the ±8 ports' 16.0)."""
        self.assertTrue(CL.in_line_close(12))
        self.assertFalse(CL.in_line_close(16))
        self.assertFalse(CL.in_line_close(16 - 1e-9))
        self.assertTrue(CL.in_line_close(20, crossed=True))
        self.assertFalse(CL.in_line_close(24 - 1e-9, crossed=True))


class SegmentInteriorTests(unittest.TestCase):
    def test_axis_aligned_segments_cross_the_interior_only(self):
        box = (0, 0, 10, 10)
        cases = [
            ((-1, 5), (11, 5), True), ((5, -1), (5, 11), True),
            ((-1, 0), (11, 0), False), ((0, -1), (0, 11), False),
            ((-1, 10), (11, 10), False), ((10, -1), (10, 11), False),
            ((-1, 5), (0, 5), False), ((5, -1), (5, 0), False),
            ((0, 5), (1, 5), True), ((5, 0), (5, 1), True),
            ((5, 5), (5, 5), True), ((0, 5), (0, 5), False),
            ((-1, -1), (11, 11), True), ((-1, 1), (1, -1), False),
        ]
        for p, q, expected in cases:
            for a, b in ((p, q), (q, p)):
                with self.subTest(p=a, q=b):
                    self.assertEqual(CL.seg_hits_box(a, b, box), expected)
        self.assertFalse(CL.seg_hits_box((5, -1), (5, 11), (5, 0, 5, 10)))
        self.assertFalse(CL.seg_hits_box((-1, 5), (11, 5), (5, 0, 5, 10)))
        self.assertFalse(CL.seg_hits_box((5, -1), (5, 11), (0, 5, 10, 5)))


class OutsideCloudReason(unittest.TestCase):
    """OUTSIDE CLOUD names the right reason per icon: the Internet is not in AWS, while
    Direct Connect and Site-to-Site VPN are AWS services drawn outside the Cloud because
    they are built for the external connection."""
    CLOUD = ('<g id="group:cloud"><rect x="100" y="40" width="460" height="240" fill="none" '
             'stroke="#232F3E"/><image href="bundle:group/AWS-Cloud-logo_32" x="100" y="40" '
             'width="24" height="24"/></g>')

    def msgs(self, ref):
        icon = f'<image href="bundle:{ref}" x="300" y="140" width="48" height="48"/>'
        return [i.msg for i in CL.run_checks(svg(self.CLOUD, icon)) if i.kind == "OUTSIDE CLOUD"]

    def test_internet_is_not_in_aws(self):
        self.assertEqual(self.msgs("resource/Internet"), [
            "OUTSIDE CLOUD   resource/Internet at (300,140) is inside the AWS Cloud box — it isn't in AWS; "
            "place it between the on-premises group and the Cloud"])

    def test_dx_and_vpn_are_aws_services_for_the_external_connection(self):
        for ref in ("service/AWS-Direct-Connect", "service/AWS-Site-to-Site-VPN"):
            with self.subTest(ref=ref):
                self.assertEqual(self.msgs(ref), [
                    f"OUTSIDE CLOUD   {ref} at (300,140) is inside the AWS Cloud box — it is drawn outside the "
                    "AWS Cloud (an AWS service built for the external connection); place it between the "
                    "on-premises group and the Cloud"])

    def test_outside_the_box_is_not_flagged(self):
        icon = '<image href="bundle:service/AWS-Site-to-Site-VPN" x="20" y="140" width="48" height="48"/>'
        self.assertEqual([i for i in CL.run_checks(svg(self.CLOUD, icon)) if i.kind == "OUTSIDE CLOUD"], [])


if __name__ == "__main__":
    unittest.main()
