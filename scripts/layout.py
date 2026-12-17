#!/usr/bin/env python3
"""Turn a layout spec (<name>.layout.yaml) into a draft SVG that passes check_layout.py.

    python3 scripts/layout.py arch.layout.yaml [-o arch.draft.svg] [--mode slide]
                              [--title | --no-title] [--explain] [--no-check]

The spec names tracks (columns, rows), containers, nodes, edges and the note; the engine
computes every coordinate. Without -o the draft goes next to the spec as <name>.draft.svg.

Pipeline (the contract is layout_model.py's docstring, section 1):
  load → route.plan → solve (no note) → note.block → solve (with the note) → note.block
  (place and width fixed) → route.draw → emit → check_layout in process. A slide that
  comes out under 10pt with diagonal pairs kept apart on y is built once more with every
  such pair on x in a second decision set, and the candidate with the larger text is kept.
The check applies check_layout --fix's fixed-answer repairs, then answers what is left by
kind and solves again (at most 5 rounds): SHORT ARROW, LINE HUGS BORDER and a label or
badge crowded by a border, icon or another label widen the column / row gap it sits in
(in a flow column, which has no rows, the pitch between its two nodes around the spot);
a connector over a label or icon takes that edge's next routing candidate; LINE LEAVES BOX
and LINE OFF CANVAS (a detour around the outside of the box both ends are in, or past the
canvas edge) grow the room on that side — the box's border (as its pad_top / pad_bottom /
pad_left / pad_right would) or the canvas moves out past the line by its overshoot + 12,
so the next route runs inside (a line still past it after that takes its next routing
candidate); an edge the router could not draw in its planned shape (its "drew X instead
of Y" warning) widens the gaps it spans — a round runs for that even when the check is
clean, since the detour it drew may still pass the check (a shape the spec asked for and
the router refused is not counted: no widening is planned for it). The round with the
fewest problems (a slide that comes out too small counts as one), then the fewest edges
drawn in another shape, is written.
The CLI keeps the existing complete default as an incumbent, reusing its solves to judge
feedback rounds, fixed-answer repairs and text scale by the rule checker's Verdict from
the first render. It then tries at most 12 document / 16 slide Candidates, generated from
R-border, R-flow, R-rt and R-fit violations. A winner left with a line over a node (F6) then
gets at most 4 channel candidates (the gap the crossing piece runs through widened, a trunk's
stem bend searched along every member), then at most 3 shape candidates (the F6 lines' route
candidates include the step-around VHVH / HVHV that leave the source off its row or column),
a probe of a hand-placed F6 line without its placement and, for an author trunk, a
separate-lines try; the probe and the try are only reported. Skip-only Candidates share
solved geometry. Only
a strictly better Verdict replaces the incumbent; ties retain the earlier Draft. Later
stages preserve the winner's Verdict. Explicit Spec placements have no neighbouring move.
Before ranking, a new tier-0 identity (rule, code, owner set) requires a strictly lower
tier-0 count. Selection retains its fixed text floor; later stages retain below-target
text within 1% of the held drawing unless the total tier-0 count strictly decreases.
The complete default also protects against higher check counts or a worse full Verdict
on rules outside the enabled group. A checker failure restores it and is reported once.

The retained draft's remaining LINE IN HEADER problems get at most five further feedback
rounds: mark those edges' header bands as routing obstacles, then, if no acceptable route
fits, require room from the group's left/top wall to the contained end node. Keep a
candidate only when it reduces header crossings without adding another check code or
rule violation, or taking a previously fitting slide below 10pt.

Output: a summary (canvas, the size the smallest text gets on a 16:9 slide, the note, the icon
refs, warnings), then check_layout's problem lines, each with the spec items behind it and
a spec change to try, the `rule:` verdict, then what the drawing tells, read from the spec
alone (layout_story): `REQUEST …` problems and a `request:` line when the spec has a
`request:` list, the `steps:` block (each badge's line beside its legend row), `story:`
lines (consecutive steps no line joins), `no line:` (nodes no line reaches); then exactly
one `next:` line (NEXT, next_action) and last `Layout OK` or `N problems`, with any
remaining rule violations and delivery guidance appended. Exit status 0 when check_layout,
slide fit and the request list pass, 1 when their problems remain or the spec is invalid;
rule violations, `story:` and `no line:` are report-only.
--explain also prints, per track
(and per flow-column node), the chain of constraints that set its position, then the boxes
drawn wider than their own content needs and which columns another row set wider apart
(imposed_lines). --no-check skips the check (and the
feedback rounds). The same spec always gives a byte-identical draft.

Needs PyYAML for .yaml specs (`uv run --with pyyaml python3 scripts/layout.py ...` when it
is missing; a .json spec needs nothing). Python 3.9+, standard library otherwise.
"""
import argparse
import copy
import dataclasses
import math
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import xml.parsers.expat
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_layout as CL  # noqa: E402
import layout_const as K  # noqa: E402
import layout_model as M  # noqa: E402
import layout_note  # noqa: E402
import layout_route  # noqa: E402
import layout_solve  # noqa: E402
import layout_spec  # noqa: E402
import layout_story  # noqa: E402
import layout_text  # noqa: E402
from layout_model import Element, Geometry, NoteBlock, Requirement, Spec  # noqa: E402

MAX_ROUNDS = 5          # feedback rounds after the first solve (DESIGN 4.10)
WIDEN = 16              # px a feedback round adds to a gap
MAX_SKIP = 3            # candidates an edge may skip before its gap is widened instead
# Rule groups enter selection one ticket at a time (step 2 spec): group 1 R-border and
# R-flow, group 2 R-rt, group 3 R-twin and R-label. All tier-0 rules now count.
RULE_GROUPS = (frozenset(("R-border", "R-flow")), frozenset(("R-rt",)), frozenset(("R-twin", "R-label")))
SELECTION_RULES = frozenset().union(*RULE_GROUPS)
# Rule codes the pre-selection stages (the default drawing, the original spec's
# re-evaluation) do not see: F6 counts only where selection compares candidates.
PRE_SELECTION_IGNORED = frozenset(("F6",))
MAX_CANDIDATES = {"document": 12, "slide": 16}
MIN_TEXT_RETENTION = 0.9  # below-target text keeps at least 90% of the completed default's size
REPAIR_TEXT_RETENTION = 0.99  # greater later shrink below target requires fewer tier-0 violations
# The router's warning for an edge drawn in another shape than plan() reserved space for.
SHAPE_MISS = re.compile(r"drew (\S+) instead of")
# A shape the spec asked for and the router refused (the warning says what to change).
REFUSED = "refusing the requested"
# check_layout's detour problems: the room on that side of the box (or canvas) grows.
DETOURS = ("LINE OFF CANVAS", "LINE LEAVES BOX")
# check_layout's text clashes: one set of owners clashing counts once in a round's score.
TEXT_CLASH = ("TEXT NEAR ICON", "TEXT OVERLAP")
# check_layout's problems that put an overlay's title in conflict with text or a line.
HEADER_CONFLICTS = TEXT_CLASH + ("LINE IN HEADER", "LINE OVER TEXT", "LINE NEAR TEXT")
SIDE_VAR = {"left": "L", "right": "R", "top": "T", "bottom": "B"}
SVG_NS = "http://www.w3.org/2000/svg"
# The tags, and the <g> attributes, svg2pptx.collect accepts (DRAWN / its <g> rule).
RAW_TAGS = {"g", "rect", "image", "text", "line", "polyline", "circle", "tspan"}


# =======================================================================================
# One build: spec + feedback → elements

class Build:
    """One candidate, including its decisions and available neighbours.

    diag_pairs includes open pairs from the solves both before and after placing the note.
    With collect_alternatives=True, routing_alternatives maps edge instance numbers to
    later clean routes and their skip values. Spec placements are excluded from these moves.
    Default builds leave it empty and do not evaluate routes just to collect neighbours.
    """

    def __init__(self, spec: Spec, geom: Geometry, nb: NoteBlock, elements: List[Element],
                 warnings: List[str], svg: bytes, avoid_headers=None,
                 feedback_svg: Optional[bytes] = None, decisions=None,
                 diag_pairs=(), routing_alternatives=None):
        self.spec, self.geom, self.nb, self.elements = spec, geom, nb, elements
        self.warnings, self.svg = warnings, svg
        self.avoid_headers = set(avoid_headers or ())
        self.feedback_svg = feedback_svg if feedback_svg is not None else svg
        self.decisions = decisions or layout_solve.Decisions()
        self.diag_pairs = tuple(diag_pairs)
        self.routing_alternatives = dict(routing_alternatives or {})


class RuleGuard:
    """Share admission and verdicts; a checker bug never costs a draft.

    Candidate selection uses the completed default's fixed text floor. Every repair
    of a held drawing, including candidate construction, retains text within 1%
    unless its total tier-0 violation count strictly decreases.
    """

    def __init__(self, protect: bool = True, selection: bool = False, build_cache=None,
                 enabled_rules=None, min_text_size=None, candidate_build=False, incumbent=None,
                 ignore_codes=frozenset()):
        self.protect = protect
        # Codes this guard does not see. The default drawing (the unprotected first stage)
        # and the original spec's re-evaluation in select_drawing are built without F6:
        # only selection's candidate comparisons weigh a line over a node (line-cross 01).
        self.ignore_codes = frozenset(ignore_codes)
        self.selection = selection
        self.error = None
        self._checked = {}
        self.build_cache = build_cache
        self.enabled_rules = SELECTION_RULES if enabled_rules is None else frozenset(enabled_rules)
        self.min_text_size = min_text_size
        self.candidate_build = candidate_build
        self.incumbent = incumbent
        self._problems = {}
        self._text = {}

    def text(self, spec, data):
        key = (spec.mode, spec.title, data)
        if key not in self._text:
            self._text[key] = drawn_text(spec, data)
        return self._text[key]

    def problems(self, data):
        if data not in self._problems:
            self._problems[data] = problems_of(data)[0]
        return self._problems[data]

    def build(self, spec, extra, skip, place, source, **kwargs):
        """Reuse baseline solves when judging the same rounds by the Verdict.

        One CLI invocation shares a cache only between the original Spec and its
        uniform font copies. All other layout inputs form the key.
        """
        if self.build_cache is None:
            return build(spec, extra, skip, place, source, **kwargs)
        decisions = kwargs.get("decisions") or layout_solve.Decisions()
        # Match _build's effective inputs: explicit decisions and feedback dictionaries
        # can describe the same solve. Their different spelling must not redraw it.
        chosen_skip = dict(skip)
        movable = {e.n for e in spec.edges if layout_route.skippable(e)}
        chosen_skip.update((n, k) for n, k in decisions.skip if n in movable)
        if decisions.place is not None and (spec.note is None or spec.note.place == "auto"):
            place = decisions.place
        decisions = dataclasses.replace(decisions, skip=tuple(sorted(chosen_skip.items())), place=place)
        key = (spec.font_factor, spec.font_steps,
               tuple(tuple(vars(r).items()) for r in extra),
               source, frozenset(kwargs.get("avoid_headers") or ()), decisions,
               bool(kwargs.get("collect_alternatives")))
        if key not in self.build_cache:
            b = build(spec, extra, skip, place, source, **kwargs)
            self.build_cache[key] = b
            # The automatic diagonal fallback may already have drawn an explicit
            # axis set. Pinning that same set needs no second solve.
            alias = (*key[:-2], b.decisions, key[-1])
            self.build_cache.setdefault(alias, b)
            if (spec.note is not None and spec.note.place == "auto"
                    and b.nb.place != "none" and b.decisions.place is None):
                # For the same fonts/requirements, pinning the note where this solve
                # already put it is identical. Preserve the explicit decision on a
                # shallow copy so later font trials retain the caller's placement.
                pinned = copy.copy(b)
                pinned.decisions = dataclasses.replace(b.decisions, place=b.nb.place)
                alias = (*key[:-2], pinned.decisions, key[-1])
                self.build_cache.setdefault(alias, pinned)
        return self.build_cache[key]

    def failed(self, error):
        if self.error is None:
            self.error = repr(error)

    def check(self, spec: Spec, geom: Geometry, data: bytes):
        key = (id(spec), id(geom), data)
        if key in self._checked:
            return self._seen(self._checked[key][2])
        try:
            import rules
            with layout_text.font_context(spec.font_factor, spec.font_steps):
                violations = rules.check(spec, geom, data)
        except Exception as error:  # noqa: BLE001 — rules are unavailable, not a refusal
            self.failed(error)
            return None
        # Retain the objects too, so ids cannot be reused by a later build.
        self._checked[key] = (spec, geom, violations)
        return self._seen(violations)

    def _seen(self, violations):
        if not self.ignore_codes or violations is None:
            return violations
        return [v for v in violations if v.code not in self.ignore_codes]

    def counts(self, spec: Spec, geom: Geometry, data: bytes):
        if not self.protect:
            return None
        violations = self.check(spec, geom, data)
        if violations is None:
            return None
        return Counter(v.rule for v in violations)

    @staticmethod
    def adds(before, after):
        if before is None or after is None:
            return False
        return bool(after - before)

    def header_counts(self, spec: Spec, geom: Geometry, data: bytes):
        if self.protect:
            return self.counts(spec, geom, data)
        violations = self.check(spec, geom, data)
        return (None if violations is None else
                Counter((v.rule, v.code) for v in violations if v.code != "B2"))

    def verdict(self, b: Build, data: bytes, probs=None, enabled=True):
        violations = self.check(b.spec, b.geom, data)
        if violations is None:
            return None
        try:
            import rules
            if probs is None:
                probs = self.problems(data)
            checks = list(probs)
            if slide_problem(b.spec, data):
                checks.append("SLIDE TOO SMALL")
            return rules.score(violations, checks, b.geom, b.spec, shape_misses(b),
                               enabled_rules=self.enabled_rules if enabled else None)
        except Exception as error:  # noqa: BLE001 — preserve the default drawing
            self.failed(error)
            return None

    def admits(self, before: Build, old: bytes, after: Build, new: bytes, later=True):
        """Gate replacement before ranking, including rules outside the search group."""
        if not self.protect and not self.selection:
            # Build the historical complete default before it becomes an incumbent.
            # Its unfinished rounds are not replacements of a selected drawing.
            return True
        if not self.preserves_text(before, old, after, new, later=later):
            return False
        before_viol = self.check(before.spec, before.geom, old)
        after_viol = self.check(after.spec, after.geom, new)
        if before_viol is None or after_viol is None:
            return True
        before_hard = [v for v in before_viol if v.tier == 0]
        after_hard = [v for v in after_viol if v.tier == 0]
        identities = {(v.rule, v.code, frozenset(v.owners)) for v in before_hard}
        new_identity = any((v.rule, v.code, frozenset(v.owners)) not in identities
                           for v in after_hard)
        return not new_identity or len(after_hard) < len(before_hard)

    def preserves_text(self, before: Build, old: bytes, after: Build, new: bytes, later=True):
        if not self.accepts_text(after, new):
            return False
        if later:
            actual, _, target, _ = self.text(before.spec, old)[0]
            if actual < target - 1e-9:
                if self.text(after.spec, new)[0][0] < actual * REPAIR_TEXT_RETENTION - 1e-9:
                    before_viol = self.check(before.spec, before.geom, old)
                    after_viol = self.check(after.spec, after.geom, new)
                    # Cost/check improvements cannot pay for smaller undersized text.
                    # An unavailable checker cannot establish the required reduction.
                    return (before_viol is not None and after_viol is not None
                            and sum(v.tier == 0 for v in after_viol)
                            < sum(v.tier == 0 for v in before_viol))
        return True

    def accepts(self, before: Build, old: bytes, after: Build, new: bytes, later=True):
        """Later stages compare complete verdicts, with unavailable rules falling back."""
        if not self.admits(before, old, after, new, later=later):
            return False
        a, b = self.verdict(before, old), self.verdict(after, new)
        if a is None or b is None:
            return True
        return b < a

    def accepts_text(self, b: Build, data: bytes) -> bool:
        """Target-sized text follows the verdict; below target, retain the fixed floor."""
        if self.min_text_size is None:
            return True
        actual, _, target, _ = self.text(b.spec, data)[0]
        return actual >= min(self.min_text_size, target) - 1e-9


def slide_text_pt(spec: Spec, svg: bytes) -> Tuple[float, Optional[Tuple[float, str]], Tuple[float, float]]:
    """(pt, (font-size, text), (w, h)) of the smallest text the draft `svg` puts on a 16:9
    slide (check_layout.slide_texts), at the size svg2pptx gives it on its viewBox
    (layout_const.smallest_pt; inf without text or a usable viewBox)."""
    root = ET.fromstring(svg)
    vb = CL.viewbox(root)[0]
    if vb is None:
        return math.inf, None, (0.0, 0.0)
    pt, t = K.smallest_pt(vb[2], vb[3], spec.title, CL.slide_texts(root))
    return pt, t, (vb[2], vb[3])


def drawn_text(spec: Spec, svg: bytes):
    """(effective size/unit/target/floor, smallest canvas text, canvas size)."""
    root = ET.fromstring(svg)
    vb = CL.viewbox(root)[0]
    t = K.smallest_text(CL.slide_texts(root))
    if vb is None or t is None:
        return (math.inf, "pt" if spec.mode == "slide" else "px", 0, 0), None, (0, 0)
    return K.effective_text(spec.mode, vb[2], vb[3], t[0], spec.title), t, (vb[2], vb[3])


# check_layout's fixed answers that change a text's size (SMALL TEXT raises it to MIN_FONT; CIDR
# IN TITLE uses the scoped CIDR font on its own line): a round showing one is judged on its
# draft after fix_pass, as the written draft will be.
TEXT_SIZE_FIXES = {"SMALL TEXT", "CIDR IN TITLE"}


def value(var: str, geom: Geometry, axis: str) -> float:
    """A Requirement variable's value on a solved geometry (layout_model section 4)."""
    if var == "origin":
        return 0.0
    if var == "drawing":
        return geom.drawing.x1 if axis == "x" else geom.drawing.y1
    kind, ref = var.split(":", 1)
    if kind == "col" or kind == "row":
        return geom.track(ref)
    if kind == "node":
        n = geom.nodes[ref]
        return n.cx if axis == "x" else n.cy
    gid, side = ref.rsplit(".", 1)
    return geom.groups[gid].rect.get({"L": "x0", "R": "x1", "T": "y0", "B": "y1"}[side])


def solved(var: str, geom: Geometry, axis: str) -> float:
    """value() before center-in-box moved it (Geometry.centered): the solve's own value, for
    a distance a new Requirement is built from."""
    return value(var, geom, axis) - geom.centered.get(axis, {}).get(var, 0.0)


def build(spec: Spec, extra: Sequence[Requirement], skip: Dict[int, int], place: Optional[str],
          source: str, avoid_headers=None, decisions=None, collect_alternatives=False) -> Build:
    with layout_text.font_context(spec.font_factor, spec.font_steps):
        return build_at_size(spec, extra, skip, place, source, avoid_headers, decisions,
                             collect_alternatives)


def build_at_size(spec: Spec, extra: Sequence[Requirement], skip: Dict[int, int], place: Optional[str],
                  source: str, avoid_headers=None, decisions=None, collect_alternatives=False) -> Build:
    route_kw = {"avoid_headers": avoid_headers} if avoid_headers else {}
    if collect_alternatives:
        route_kw["collect_alternatives"] = True
    decisions = decisions or layout_solve.Decisions()
    b = _build(spec, extra, skip, place, source, decisions=decisions, **route_kw)
    if decisions.diag is None and b.geom.diag_y and slide_problem(spec, b.feedback_svg):
        # the solve weighs a diagonal pair's x and y growth px for px, but a 924 × 450
        # slide has half the room down: with the pairs put on y leaving the text under
        # 10pt, build again with every pair on x and keep the larger text (both passes
        # solve the note too, so its place and size follow the geometry it sits on)
        try:
            all_x = dataclasses.replace(decisions, diag=frozenset(p.key for p in b.diag_pairs))
            alt = _build(spec, extra, skip, place, source, decisions=all_x, **route_kw)
        except M.LayoutError:
            return b
        if slide_text_pt(spec, alt.feedback_svg)[0] > slide_text_pt(spec, b.feedback_svg)[0]:
            return alt
    return b


def _build(spec: Spec, extra: Sequence[Requirement], skip: Dict[int, int], place: Optional[str],
           source: str, decisions=None, avoid_headers=None, collect_alternatives=False) -> Build:
    decisions = decisions or layout_solve.Decisions()
    chosen_skip = dict(skip)
    for n, k in decisions.skip:
        edge = next((e for e in spec.edges if e.n == n), None)
        if edge is not None and layout_route.skippable(edge):
            chosen_skip[n] = k
    if decisions.place is not None and (spec.note is None or spec.note.place == "auto"):
        place = decisions.place
    decisions = dataclasses.replace(decisions, skip=tuple(sorted(chosen_skip.items())), place=place)
    reqs = layout_route.plan(spec) + list(extra)
    geom0 = layout_solve.solve(spec, reqs, decisions=decisions)
    nb0 = layout_note.block(spec, geom0, place=place)
    # Notes must not change which drawing/route wins feedback merely by fixing a text
    # overflow. Evaluate the existing note layout, then wrap on the chosen geometry.
    old_nb0 = layout_note.block(spec, geom0, place=nb0.place,
                               width=nb0.w if nb0.place == "pane" else None, wrap_text=False)
    geom = layout_solve.solve(spec, reqs + nb0.requirements, note_block=old_nb0, decisions=decisions)
    nb = layout_note.block(spec, geom, place=nb0.place, width=nb0.w if nb0.place == "pane" else None)
    old_nb = layout_note.block(spec, geom, place=nb0.place,
                              width=nb0.w if nb0.place == "pane" else None, wrap_text=False)
    warns = list(nb0.warnings)
    for r in nb.requirements:          # the contract: nb's requirements hold on geom
        got = value(r.b, geom, r.axis) - value(r.a, geom, r.axis)
        if got < r.d - 0.5:
            warns.append(f"note: requirement {r.why!r} short by {M.fmt_num(r.d - got)}px on the final geometry")
    route_kw = {"avoid_headers": avoid_headers} if avoid_headers else {}
    alternatives = {} if collect_alternatives else None
    if decisions.stems:
        route_kw["stems"] = decisions.stems
    if decisions.steps:
        route_kw["steps"] = decisions.steps
    edges, route_warns = layout_route.draw(spec, geom, chosen_skip, alternatives=alternatives, **route_kw)
    raws, raw_warns = raw_elements(spec, geom)
    drawing = layout_solve.draw(spec, geom) + edges
    feedback_svg = emit(spec, geom, drawing + old_nb.elements + raws, source)
    elements = drawing + nb.elements + raws
    geom.canvas_h = max(geom.canvas_h, math.ceil(geom.drawing.y1 + nb.below()))
    warns += [w for w in nb.warnings if w not in warns] + route_warns + raw_warns
    pairs = {p.key: p for p in geom0.diag_pairs}
    pairs.update((p.key, p) for p in geom.diag_pairs)
    return Build(spec, geom, nb, elements, warns, emit(spec, geom, elements, source),
                 avoid_headers=avoid_headers, feedback_svg=feedback_svg, decisions=decisions,
                 diag_pairs=pairs.values(), routing_alternatives=alternatives)


# =======================================================================================
# raw fragments

PLACEHOLDER = re.compile(r"\{([^{}]+)\}")
RAW_ATTRIBUTES = re.compile(rb'\s+([^\s=/>]+)\s*=\s*("[^"]*"|\'[^\']*\')')


def scale_raw_text(svg: str, factor: float, steps=()) -> str:
    """Materialize default/inherited text sizes and scale each original size once.

    Flatten group font inheritance onto text so SVG, the checker and svg2pptx see
    the same size. Byte edits preserve the rest of the fragment, including comments;
    unscaled fragments without inheritance stay byte-identical.
    """
    prefix = f'<svg xmlns="{SVG_NS}">'.encode()
    raw = svg.encode()
    wrapped = prefix + raw + b"</svg>"
    parser = xml.parsers.expat.ParserCreate()
    stack, edits = [(16.0, False)], []   # svg2pptx's default text size

    def start(name, attrs):
        tag = name.rsplit(":", 1)[-1]
        font, inherited = stack[-1]
        declared = attrs.get("font-size")
        valid = declared is None or declared == "inherit"
        if declared is not None and declared != "inherit":
            try:
                value = float(declared)
                valid = math.isfinite(value) and value >= 0
                if valid:
                    font = value
            except ValueError:
                pass
        group_font = tag == "g" and declared is not None and valid
        stack.append((font, inherited or group_font))
        # Plain tspans inherit the parent's scaled size. Formatting on a tspan is
        # already refused by svg2pptx; preserve it for the same diagnostic.
        text_font = tag == "text" and valid and (
            factor != 1 or inherited or declared == "inherit")
        if not group_font and not text_font:
            return
        begin = parser.CurrentByteIndex
        end, quote = begin, None
        while end < len(wrapped):
            char = wrapped[end]
            if quote is not None:
                if char == quote:
                    quote = None
            elif char in (34, 39):
                quote = char
            elif char == 62:
                break
            end += 1
        opening = wrapped[begin:end + 1]
        attr = next((m for m in RAW_ATTRIBUTES.finditer(opening) if m[1] == b"font-size"), None)
        updated = opening
        if group_font and attr:
            updated = opening[:attr.start()] + opening[attr.end():]
        if text_font:
            size = layout_text.font_size(font, factor, steps) if font else 0
            if attr:
                quote_byte = attr[2][:1]
                updated = opening[:attr.start(2)] + quote_byte + str(size).encode() + quote_byte + opening[attr.end(2):]
            else:
                at = len(updated) - (2 if updated.endswith(b"/>") else 1)
                updated = updated[:at] + f' font-size="{size}"'.encode() + updated[at:]
        edits.append((begin - len(prefix), end + 1 - len(prefix), updated))

    parser.StartElementHandler = start
    parser.EndElementHandler = lambda name: stack.pop()
    try:
        parser.Parse(wrapped, True)
    except xml.parsers.expat.ExpatError:
        return svg                    # raw_problems supplies the existing diagnostic
    for begin, end, updated in reversed(edits):
        raw = raw[:begin] + updated + raw[end:]
    return raw.decode()


def raw_elements(spec: Spec, geom: Geometry) -> Tuple[List[Element], List[str]]:
    """raw[i] with its {expr} placeholders replaced, checked against the draft subset."""
    out, problems = [], []
    for i, r in enumerate(spec.raw):
        def sub(m, r=r):
            key = m.group(1)
            e = r.exprs.get(key) or layout_spec.parse_expr(key, spec)
            return M.fmt_num(M.eval_expr(e, geom))
        try:
            svg = PLACEHOLDER.sub(sub, r.svg)
        except (KeyError, ValueError, M.LayoutError) as err:
            raise M.SpecError([f"{r.src or f'raw[{i}]'}: placeholder {err}"])
        svg = scale_raw_text(svg, spec.font_factor, spec.font_steps)
        bad = raw_problems(svg)
        if bad:
            raise M.SpecError([f"{r.src or f'raw[{i}]'}: {b}" for b in bad])
        z = K.Z_RAW_BELOW if r.layer == "below" else K.Z_RAW_ABOVE
        out.append(M.el_raw(svg, z=z, owner=M.raw_eid(i)))
    return out, problems


def raw_problems(svg: str) -> List[str]:
    """What keeps a raw fragment out of the shared draft subset (svg2pptx.collect's rules)."""
    try:
        root = ET.fromstring(f'<svg xmlns="{SVG_NS}" viewBox="0 0 10 10">{svg}</svg>')
    except ET.ParseError as e:
        return [f"not well-formed SVG ({e})"]
    probs = []
    for el in root.iter():
        tag = el.tag.replace("{%s}" % SVG_NS, "")
        if el is root:
            continue
        if tag not in RAW_TAGS:
            probs.append(f"<{tag}> is not in the draft subset (rect, image, text, line, polyline, circle, g)")
        if el.get("style") or el.get("class"):
            probs.append(f"<{tag}> uses style=/class=; write presentation attributes instead")
        if tag != "g" and ((el.get("display") or "").strip().lower() not in ("", "inline", "inherit")
                           or (el.get("visibility") or "").strip().lower() not in ("", "visible", "inherit")):
            probs.append(f"<{tag}> sets display= / visibility= (svg2pptx takes only the defaults); "
                         "leave a hidden element out of the fragment")
        if tag == "g":
            extra = sorted(k for k in el.keys() if k not in ("id", "transform"))
            if extra:
                probs.append(f"<g> carries {', '.join(extra)}; svg2pptx takes only id (and translate)")
            if el.get("transform") and not re.fullmatch(r"\s*translate\([^)]*\)\s*", el.get("transform")):
                probs.append("<g transform> other than translate()")
        if tag == "image":
            href = el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or ""
            ref = href[len("bundle:"):] if href.startswith("bundle:") else None
            if ref is None:
                probs.append(f"<image href={href[:40]!r}>: use bundle:set/name")
            elif not _bundle_has(ref):
                probs.append(f"<image href='bundle:{ref}'>: not in the icon bundle")
        if tag == "polyline" and (el.get("fill") or "none").lower() != "none":
            probs.append('<polyline> needs fill="none"')
        if tag == "text" and el.get("stroke"):
            probs.append("<text> with a stroke (halo); use a white mask rect")
    return probs


def _bundle_has(ref: str) -> bool:
    import find_icon
    set_, _, name = ref.partition("/")
    return name in find_icon.SETS.get(set_, {})


# =======================================================================================
# emit

def _esc(s: str, attr: bool = False) -> str:
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return s.replace('"', "&quot;") if attr else s


def el_xml(e: Element) -> str:
    if e.kind == "raw":
        return (e.text or "").strip()
    attrs = " ".join(f'{k}="{M.fmt_num(v) if isinstance(v, (int, float)) else _esc(str(v), True)}"'
                     for k, v in e.attrs.items())
    if e.kind == "text":
        return f"<text {attrs}>{_esc(e.text or '')}</text>"
    return f"<{e.kind} {attrs}/>"


def emit(spec: Spec, geom: Geometry, elements: Sequence[Element], source: str) -> bytes:
    """The draft: root header, defs, background, then every element by z in <g id> runs."""
    W, H = M.fmt_num(geom.canvas_w), M.fmt_num(geom.canvas_h)
    first: Dict[Tuple[int, str], int] = {}
    for i, e in enumerate(elements):
        first.setdefault((e.z, e.owner), i)
    # ascending z; an owner's elements stay together in the layer, in production order
    order = sorted(range(len(elements)), key=lambda i: (elements[i].z, first[(elements[i].z, elements[i].owner)], i))
    start = any("marker-start" in e.attrs for e in elements)
    name = Path(source).name.replace("--", "- -")
    scale_attr = (f' data-text-scale="{spec.font_factor:.17g}"' if spec.font_factor != 1 else "")
    if spec.font_steps:
        scale_attr += ' data-text-steps="' + ",".join(f"{s:.17g}" for s in spec.font_steps) + '"'
    out = [f'<svg viewBox="0 0 {W} {H}" xmlns="{SVG_NS}" font-family="{_esc(spec.font, True)}"{scale_attr}>',
           f"  <!-- generated by layout.py from {_esc(name)} — edit the spec and re-run; "
           "hand edits are lost on regeneration -->",
           "  <defs>", "    " + K.MARKER_ARROW]
    if start:
        out.append("    " + K.MARKER_ARROW_START)
    out += ["  </defs>", f'  <rect width="{W}" height="{H}" fill="#FFFFFF"/>']
    cur, seen = None, set()
    for i in order:
        e = elements[i]
        gid = M.g_id(e.owner, e.z) if e.owner else None
        if gid != cur:
            if cur is not None:
                out.append("  </g>")
            cur = gid
            if gid is not None:
                if gid in seen:
                    raise M.LayoutError([f"emit: element id {gid!r} used twice"])
                seen.add(gid)
                out.append(f'  <g id="{_esc(gid, True)}">')
        out.append(("    " if cur is not None else "  ") + el_xml(e))
    if cur is not None:
        out.append("  </g>")
    out.append("</svg>")
    return ("\n".join(out) + "\n").encode("utf-8")


# =======================================================================================
# In-process check (check_layout --fix, then what is left)

def fix_pass(data: bytes, scratch: Path, spec: Optional[Spec] = None,
             geom: Optional[Geometry] = None, rule_guard: Optional[RuleGuard] = None) -> Tuple[bytes, int]:
    """check_layout --fix on the bytes (its fixed-answer repairs, re-checked, ≤ 5 passes)."""
    fixed = 0
    for _ in range(5):
        adv = CL.Advisor(ET.fromstring(data))
        if not adv.issues:
            break
        _, accepted = adv.plan(auto_only=True) if rule_guard is not None and rule_guard.selection else adv.plan()
        real = [(iss, h) for iss, h in accepted if h.note != "cleared by an earlier fix"]
        if not real:
            break
        CL.write_edits(scratch, data, adv.order, [e for _, h in real for e in h.auto])
        candidate = scratch.read_bytes()
        if rule_guard is not None:
            b = Build(spec, geom, None, [], [], data)
            if rule_guard.selection:
                if not rule_guard.accepts(b, data, b, candidate):
                    break
            else:
                if not rule_guard.admits(b, data, b, candidate):
                    break
                before = rule_guard.counts(spec, geom, data)
                after = rule_guard.counts(spec, geom, candidate)
                if rule_guard.adds(before, after):
                    break
        data = candidate
        fixed += len(real)
    return data, fixed


def fixed_build(b: Build, scratch: Path, rule_guard: Optional[RuleGuard] = None) -> Tuple[bytes, int]:
    """Reuse a build's identical fixed-answer pass during header repair and output."""
    cached = getattr(b, "_fixed_draft", None)
    if (cached is not None and cached[0] == b.svg and cached[1] is rule_guard
            and len(cached) == 3):
        # A completed incumbent explicitly handed over by render_checked takes
        # precedence over a memoized repair of the underlying raw build.
        return cached[2]
    namespace = None if rule_guard is None else rule_guard._checked
    policy = (None if rule_guard is None else
              (rule_guard.protect, rule_guard.selection, rule_guard.enabled_rules,
               rule_guard.min_text_size))
    key = (id(namespace), policy)
    records = getattr(b, "_fixed_results", {})
    previous = records.get(key)
    if previous is not None and previous[0] == b.svg:
        b._fixed_draft = (b.svg, rule_guard, previous[2], key)
        return previous[2]
    if (cached is not None and cached[1] is rule_guard and len(cached) > 3
            and cached[3] != key):
        cached = None
    if cached is not None and cached[0] == b.svg and cached[1] is not rule_guard:
        previous = cached[1]
        if (previous is not None and not previous.protect and cached[2][0] == b.svg):
            return cached[2]       # the unguarded fix pass had no applicable edits
        if (rule_guard is not None and rule_guard.selection
                and rule_guard.accepts(b, b.svg, b, cached[2][0])):
            b._fixed_draft = (b.svg, rule_guard, cached[2])
            return cached[2]
    if cached is None or cached[0] != b.svg or cached[1] is not rule_guard:
        cached = (b.svg, rule_guard, fix_pass(b.svg, scratch, b.spec, b.geom, rule_guard), key)
        b._fixed_draft = cached
    if rule_guard is None or rule_guard.error is None:
        # Keep the checker namespace alive too: an unrelated render cannot reuse an
        # id or a repair accepted with a different floor/rule group.
        records[key] = (b.svg, namespace, cached[2])
        b._fixed_results = records
    return cached[2]


class Problem:
    def __init__(self, iss, owners: List[str], items: List[dict]):
        self.iss, self.owners, self.items = iss, owners, items


def problems_of(data: bytes, hints: bool = False) -> Tuple[List[Problem], "CL.Advisor", List]:
    """Every check_layout problem, with the element ids (<g id>) of what it involves; with
    hints, check_layout's fix line for each (slow: it re-checks candidate moves)."""
    root = ET.fromstring(data)
    adv = CL.Advisor(root, engine=True)
    hint_list = [(iss, adv.hint(iss)) for iss in adv.issues] if hints else []
    parent = {c: p for p in root.iter() for c in p}
    out = []
    for iss in adv.issues:
        owners, items = [], []
        for v in iss.ctx.values():
            if isinstance(v, tuple) and len(v) == 5:     # a container rect (x, y, w, h, element)
                el = v[4]
            elif isinstance(v, dict) and "el" in v:
                items.append(v)
                el = v["el"]
            else:
                continue
            while el is not None and not (el.tag.endswith("}g") and el.get("id")):
                el = parent.get(el)
            if el is not None and el.get("id") not in owners:
                owners.append(el.get("id"))
        out.append(Problem(iss, owners, items))
    return out, adv, hint_list


def _centre(it: dict) -> Tuple[float, float]:
    if "box" in it:
        b = it["box"]
        return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    (x1, y1), (x2, y2) = it["p"], it["q"]
    return (x1 + x2) / 2, (y1 + y2) / 2


def _vertical(seg: dict) -> bool:
    (x1, y1), (x2, y2) = seg["p"], seg["q"]
    return abs(x2 - x1) < abs(y2 - y1)


def _box(it: dict) -> Tuple[float, float, float, float]:
    if "box" in it:
        return it["box"]
    return CL.seg_box(it)


def between_ports(spec: Spec, geom: Geometry, p: Problem, lo: float, hi: float, i: int) -> bool:
    """Does the gap lo..hi (on axis i) of an in-line LINE ON LINE lie between two ports of
    one node both its lines end on: inside that node's icon along the line (two lines out
    of one side at ±8, turning apart along one line at the ports' height)? No track gap
    opens it: the ports' spacing sets it."""
    nodes = None
    for n, part in (e for e in (edge_of(o) for o in p.owners) if e):
        if part or n >= len(spec.edges):
            continue
        e = spec.edges[n]
        mine = {v for v, kd in ((e.a, e.a_kind), (e.b, e.b_kind)) if kd == "node"}
        nodes = mine if nodes is None else nodes & mine
    for nid in nodes or ():
        b = geom.nodes[nid].icon if nid in geom.nodes else None
        if b is not None and (b.x0, b.y0)[i] - 0.5 <= lo and hi <= (b.x1, b.y1)[i] + 0.5:
            return True
    return False


def where_to_widen(p: Problem, spec: Optional[Spec] = None,
                   geom: Optional[Geometry] = None) -> Optional[Tuple[str, float]]:
    """(axis, coordinate) of the gap a problem asks to widen, or None (also for an in-line
    LINE ON LINE whose gap lies between two ports of one node, given spec and geom:
    between_ports)."""
    k, c = p.iss.kind, p.iss.ctx
    if k == "SHORT ARROW":
        s = c["s"]
        return ("y" if _vertical(s) else "x"), _centre(s)[1 if _vertical(s) else 0]
    if k == "LINE ON LINE":
        s = c["s"]
        if CL.collinear_run(s, c["o"]) <= K.ON_LINE_RUN:
            # two flows on one line with a gap between them (lines_in_line): the gap along
            # the line grows where they part, so the one drawn in a fallback has room for
            # its own shape; not when the gap lies between two ports of one node, whose
            # spacing no track sets (ce-tgw round 0: enib.1 -> tgw and tgw -> seni.2's
            # VHV fallback turning apart under the TGW's bottom ports 12px apart; the
            # fallback's miss feedback widens its gaps: drew another shape)
            ax = "y" if _vertical(s) else "x"
            i = 0 if ax == "x" else 1
            ends = sorted(v for seg in (s, c["o"]) for v in (seg["p"][i], seg["q"][i]))
            if spec is not None and geom is not None and between_ports(spec, geom, p, ends[1], ends[2], i):
                return None
            return ax, (ends[1] + ends[2]) / 2
        # two flows on one run: the gap the run lies in grows, so the router has room for a
        # lane each (layout_route lane_counts / _lanes)
        ax = "x" if _vertical(s) else "y"
        return ax, _centre(s)[0 if ax == "x" else 1]
    if k == "LINE HUGS BORDER":
        s, b = c["s"], c["b"]
        ax = "x" if _vertical(s) else "y"
        i = 0 if ax == "x" else 1
        return ax, (_centre(s)[i] + _centre(b)[i]) / 2
    if k in ("TEXT AT BORDER", "LINE OVER TEXT", "LINE NEAR TEXT", "LINE OVER ICON"):
        s = c["s"]
        t = c.get("t") or c.get("i")
        ax = "x" if _vertical(s) else "y"
        i = 0 if ax == "x" else 1
        return ax, _centre(t)[i]
    pair = [v for v in p.items if "box" in v]
    if len(pair) >= 2:
        a, b = _box(pair[0]), _box(pair[1])
        ox = min(a[2], b[2]) - max(a[0], b[0])      # overlap on x (negative: apart)
        oy = min(a[3], b[3]) - max(a[1], b[1])
        ax = "x" if ox < oy else "y"                # the axis where less movement separates them
        i = 0 if ax == "x" else 1
        return ax, (_centre(pair[0])[i] + _centre(pair[1])[i]) / 2
    return None


def bracket(geom: Geometry, axis: str, v: float) -> Optional[Tuple[str, str, float]]:
    """The neighbouring tracks (a, b) on an axis with a ≤ v < b, and their distance. With
    split columns (Geometry.col_alias) the next track by x may be another row's that column
    order puts at or before a: b is then the nearest one past v that comes after a in
    column order, so the gap asked for never runs against the order; a is the nearest track
    left of v that has such a b."""
    tr = geom.cols if axis == "x" else geom.rows
    pre = "col" if axis == "x" else "row"
    pos = sorted(((p, t) for t, p in tr.items()), key=lambda it: it[0])
    moved = geom.centered.get(axis, {})
    if axis == "x" and geom.col_alias:
        place: Dict[str, int] = {}
        for t in tr:
            if t not in geom.col_alias:
                place[t] = len(place)
        for pa, ta in reversed([(p, t) for p, t in pos if p <= v]):     # the nearest left of v first
            at = place[geom.col_alias.get(ta, ta)]
            for pb, tb in pos:
                if pb > v and pb - pa > 0.5 and place[geom.col_alias.get(tb, tb)] > at:
                    a, b = f"{pre}:{ta}", f"{pre}:{tb}"
                    return a, b, pb - pa - moved.get(b, 0.0) + moved.get(a, 0.0)
        return None
    for (pa, ta), (pb, tb) in zip(pos, pos[1:]):
        if pa <= v < pb and pb - pa > 0.5:
            a, b = f"{pre}:{ta}", f"{pre}:{tb}"
            return a, b, pb - pa - moved.get(b, 0.0) + moved.get(a, 0.0)
    return None


def stack_bracket(spec: Spec, geom: Geometry, owners: Sequence[str], v: float) -> Optional[Tuple[str, str, float, str]]:
    """A y spot in a flow column one of `owners` sits in: the neighbouring nodes (a, b) of
    that stack with a ≤ v < b, their distance and the column (flow columns have no rows)."""
    nids = {M.split_eid(o)[1] for o in owners if M.split_eid(o)[0] == "node"}
    for (_, col), ids in spec.flow_stacks().items():
        if not nids & set(ids):
            continue
        for a, c in zip(ids, ids[1:]):
            pa, pc = geom.nodes[a].cy, geom.nodes[c].cy
            if pa <= v < pc:
                moved = geom.centered.get("y", {})
                return (f"node:{a}", f"node:{c}", pc - pa - moved.get(f"node:{c}", 0.0)
                        + moved.get(f"node:{a}", 0.0), col)
    return None


def edge_of(owner: str) -> Optional[Tuple[int, str]]:
    kind, ref, part = M.split_eid(owner)
    if kind == "edge" and ref.isdigit():
        return int(ref), part
    return None


def feedback(b: Build, probs: List[Problem], extra: Dict[Tuple[str, str, str], Requirement],
             skip: Dict[int, int], avoid_headers=None) -> bool:
    """Answer the problems left with new requirements / skips. False when nothing changes."""
    changed = False
    widened = set()
    roomed = set()          # edges whose detour got room on its side this round

    def widen(axis: str, v: float, why: str, owner: str, owners: Sequence[str] = ()):
        nonlocal changed
        br = (stack_bracket(b.spec, b.geom, owners, v) if axis == "y" else None) or bracket(b.geom, axis, v)
        if br is None:
            return
        a, c, cur = br[:3]
        key = (axis, a, c)
        if key in widened:
            return
        widened.add(key)
        old = extra.get(key)
        d = max(cur, old.d if old else 0.0) + WIDEN
        extra[key] = Requirement(axis, a, c, d, f"feedback: {why}", owner)
        changed = True

    for p in probs:
        k = p.iss.kind
        edges = [e for e in (edge_of(o) for o in p.owners) if e]
        line_edges = [n for n, part in edges if part == ""]
        owner = p.owners[0] if p.owners else "check"
        if k == "LINE IN HEADER" and line_edges:
            n = line_edges[0]
            # First constrain routing on the existing geometry. Only a crossing that
            # remains after that asks the solve to open room beside/below the header.
            if avoid_headers is not None and n not in avoid_headers:
                avoid_headers.add(n)
                changed = True
                continue
            r = header_room(b, p, n)
            if r is not None:
                key = (r.axis, r.a, r.b)
                if r.d > (extra[key].d if key in extra else -1e9):
                    extra[key] = r
                    changed = True
                    continue
            if skip.get(n, 0) < MAX_SKIP:
                skip[n] = skip.get(n, 0) + 1
                changed = True
            continue
        if k in DETOURS and line_edges:
            n = line_edges[0]
            r = room(b, p, n)
            if r is not None and (r.d > (extra[(r.axis, r.a, r.b)].d if (r.axis, r.a, r.b) in extra else -1e9)):
                extra[(r.axis, r.a, r.b)] = r
                roomed.add(n)
                changed = True
            elif skip.get(n, 0) < MAX_SKIP:     # the room is there and the route still leaves it
                skip[n] = skip.get(n, 0) + 1
                changed = True
            continue
        if k in ("LINE OVER TEXT", "LINE OVER ICON", "LINE NEAR TEXT", "LOOSE END") and line_edges \
                and p.iss.ctx["s"].get("kind") == "connector":
            n = line_edges[0]
            if skip.get(n, 0) < MAX_SKIP:
                skip[n] = skip.get(n, 0) + 1
                changed = True
                continue
        w = where_to_widen(p, b.spec, b.geom)
        if w:
            widen(w[0], w[1], k.lower(), owner, p.owners)
    # an edge the router drew in another shape than plan() reserved space for: widen the
    # gaps its planned route crosses (DESIGN 4.5 "re-solve")
    for wmsg in b.warnings:
        m = re.match(r"(edges\[\d+\])[^:]*: drew (\S+) instead of (\S+)", wmsg)
        if not m:
            continue
        for e in b.spec.edges:
            if e.src != m.group(1) or not re.search(re.escape(f"{e.a}") + r"\b", wmsg):
                continue
            if e.n in roomed:       # its detour is being given room: that is the answer this round
                continue
            pa, pb = _end_center(b.geom, e.a), _end_center(b.geom, e.b)
            if pa is None or pb is None:
                continue
            ends = [f"node:{i}" for i, k in ((e.a, e.a_kind), (e.b, e.b_kind)) if k == "node"]
            for axis, i in (("x", 0), ("y", 1)):
                if abs(pa[i] - pb[i]) > 1:      # two nodes of one flow column: their pitch
                    widen(axis, (pa[i] + pb[i]) / 2, "drew another shape", M.edge_eid(e.n), ends)
                    # and every other gap between the two ends' tracks: the obstacle that
                    # kept the planned shape out may sit in any of them (ce-tgw: tgw ->
                    # seni.2's HVH needs its bend before Firewall RT, not past it)
                    lo, hi = sorted((pa[i], pb[i]))
                    tr = sorted(v for v in (b.geom.cols if axis == "x" else b.geom.rows).values() if lo - 0.5 <= v <= hi + 0.5)
                    for u, v in zip(tr, tr[1:]):
                        widen(axis, (u + v) / 2, "drew another shape", M.edge_eid(e.n), ends)
    return changed


def problem_count(probs: List[Problem]) -> int:
    """The problems a round is scored by: check_layout's count, with the text clashes
    (TEXT_CLASH) between one set of owners counted once — two nodes drawn on top of each
    other report a TEXT NEAR ICON and a TEXT OVERLAP for one collision, which must not tie
    that round with one that leaves a line on a border instead."""
    seen, n = set(), 0
    for p in probs:
        if p.iss.kind in TEXT_CLASH and p.owners:
            key = frozenset(p.owners)
            if key in seen:
                continue
            seen.add(key)
        n += 1
    return n


def shape_misses(b: Build) -> int:
    """How many edges the router drew in another shape than planned (each asks a re-solve);
    a shape the spec asked for and the router refused is left out (widening the gaps the
    edge spans is not what it needs: its warning says what is)."""
    return sum(1 for w in b.warnings if SHAPE_MISS.search(w) and REFUSED not in w)


def detour_side(p: Problem, spec: Spec) -> Optional[Tuple[Optional[str], str, float]]:
    """(group id or None for the canvas, side, px past it) of a LINE LEAVES BOX / LINE OFF
    CANVAS problem: the box it leaves (an off-canvas line out of its box too: that box);
    None for a box that is no spec group (a raw rect)."""
    c = p.iss.ctx
    side = c["side"]
    if c.get("r") is None:
        return None, side, c["d"]
    gid = next((M.split_eid(o)[1] for o in p.owners if M.split_eid(o)[0] == "group"
                and M.split_eid(o)[1] in spec.groups), None)
    if gid is None:
        return None
    return gid, side, c["box_d"] if c.get("box_d") is not None else c["d"]


def room(b: Build, p: Problem, n: int) -> Optional[Requirement]:
    """The requirement that moves the border (or canvas edge) a detour leaves past out by
    its overshoot + HUG_CLEAR, measured from edge n's end on that axis: the router keeps
    its detour where it was relative to the ends, so it then runs inside."""
    spec, geom = b.spec, b.geom
    where = detour_side(p, spec)
    if where is None:
        return None
    gid, side, over = where
    e = spec.edges[n]
    axis = "x" if side in ("left", "right") else "y"
    far = side in ("right", "bottom")
    end = next((f"node:{i}" for i, kd in ((e.a, e.a_kind), (e.b, e.b_kind)) if kd == "node"), None)
    if end is None:
        g = next((i for i, kd in ((e.a, e.a_kind), (e.b, e.b_kind)) if kd == "group" and i != gid), None)
        if g is None:
            return None
        end = f"group:{g}.{SIDE_VAR[side]}"
    if gid is not None:
        wall = f"group:{gid}.{SIDE_VAR[side]}"
        need = over + CL.HUG_CLEAR
    elif far:
        # the canvas edge is the drawing's + canvas_margin (more with a note below)
        wall = "drawing"
        edge = geom.canvas_w if axis == "x" else geom.canvas_h
        need = edge + over + CL.HUG_CLEAR - spec.const.canvas_margin - value("drawing", geom, axis)
    else:
        wall = "origin"
        need = over + CL.HUG_CLEAR
    if need <= 0:
        return None
    a, c = (end, wall) if far else (wall, end)
    cur = solved(c, geom, axis) - solved(a, geom, axis)
    where = f"{gid} {side}" if gid else f"canvas {side}"
    return Requirement(axis, a, c, cur + need, f"feedback: {p.iss.kind.lower()} ({where})", M.edge_eid(n))


def header_room(b: Build, p: Problem, n: int) -> Optional[Requirement]:
    """Keep a header-crossing leg past the band's right/bottom edge.

    As with detour room(), measure from a group wall to the line's contained end.
    Preserve the leg's offset from that end when asking the solve for more room,
    rather than widening an unrelated neighbouring track by a fixed increment.
    """
    spec, geom = b.spec, b.geom
    gid = next((M.split_eid(o)[1] for o in p.owners if M.split_eid(o)[0] == "group"
                and M.split_eid(o)[1] in spec.groups), None)
    if gid is None:
        return None
    e = spec.edges[n]
    ends = [nid for nid, kind in ((e.b, e.b_kind), (e.a, e.a_kind))
            if kind == "node" and gid in spec.node_chain(nid)]
    if not ends or e.points:
        return None
    s, band = p.iss.ctx["s"], p.iss.ctx["band"]
    axis = "x" if _vertical(s) else "y"
    i = 0 if axis == "x" else 1
    nid = min(ends, key=lambda v: abs(value(f"node:{v}", geom, axis) - _centre(s)[i]))
    wall, end = f"group:{gid}.{'L' if axis == 'x' else 'T'}", f"node:{nid}"
    need = band[i + 2] + CL.LINE_CLEAR - min(s["p"][i], s["q"][i])
    cur = solved(end, geom, axis) - solved(wall, geom, axis)
    return Requirement(axis, wall, end, cur + need, f"feedback: line in header ({gid})", M.edge_eid(n))


def repair_headers(b: Build, rnd: int, used: Sequence[Requirement], skipped: Dict[int, int],
                   source: str, scratch: Path, max_rounds: int = MAX_ROUNDS,
                   rule_guard: Optional[RuleGuard] = None):
    """Repair B2 on the retained draft, preserving its other checks, rules and slide fit.

    Earlier rounds can clear transient header crossings by resolving their original
    problems. Start here only if the retained, auto-repaired draft still has B2, so
    inputs whose final draft had no B2 keep their existing output.
    """
    rule_guard = rule_guard if rule_guard is not None else RuleGuard()
    raw_probs = rule_guard.problems(b.svg)
    if not any(p.iss.kind in {"LINE IN HEADER", "TITLE OFFSET", "CIDR IN TITLE",
                              "CIDR OFF HEADER", "SMALL TEXT"} for p in raw_probs):
        return rnd, b, list(used), skipped
    initial = fixed_build(b, scratch, rule_guard)[0]
    probs = rule_guard.problems(initial)
    headers = [p for p in probs if p.iss.kind == "LINE IN HEADER"]
    if not headers:
        return rnd, b, list(used), skipped
    def judge(candidate):
        data = fixed_build(candidate, scratch, rule_guard)[0]
        probs = rule_guard.problems(data)
        other = Counter(p.iss.kind for p in probs if p.iss.kind != "LINE IN HEADER")
        viol = rule_guard.header_counts(candidate.spec, candidate.geom, data)
        return probs, other, viol, bool(slide_problem(candidate.spec, data))

    base_checks = Counter(p.iss.kind for p in probs if p.iss.kind != "LINE IN HEADER")
    best_rules = rule_guard.header_counts(b.spec, b.geom, initial)
    base_small = bool(slide_problem(b.spec, initial))
    best = (len(headers), rnd, b, list(used), dict(skipped))
    extra = {(r.axis, r.a, r.b): r for r in used}
    skip, avoid = dict(skipped), set()
    place = b.nb.place if b.nb.place != "none" else None
    for step in range(1, max_rounds + 1):
        if not feedback(b, headers, extra, skip, avoid):
            break
        previous, previous_headers = b, headers
        try:
            b = rule_guard.build(b.spec, list(extra.values()), skip, place, source, avoid_headers=avoid,
                                 decisions=dataclasses.replace(b.decisions, skip=tuple(sorted(skip.items()))))
        except M.LayoutError:
            break
        probs, checks, violations, small = judge(b)
        headers = [p for p in probs if p.iss.kind == "LINE IN HEADER"]
        rules_worse = rule_guard.adds(best_rules, violations)
        if rule_guard.selection:
            rules_worse = not rule_guard.accepts(best[2], fixed_build(best[2], scratch, rule_guard)[0],
                                                 b, fixed_build(b, scratch, rule_guard)[0])
        else:
            rules_worse = rules_worse or not rule_guard.admits(
                best[2], fixed_build(best[2], scratch, rule_guard)[0],
                b, fixed_build(b, scratch, rule_guard)[0])
        if not (checks - base_checks or rules_worse or (small and not base_small)):
            if len(headers) < best[0]:
                best = (len(headers), rnd + step, b, list(extra.values()), dict(skip))
                if rule_guard.protect:
                    best_rules = violations
            if not headers:
                break
        elif not headers:
            # A route that clears B2 by creating another defect is not a repair.
            # Ask for room from the last crossing, then try another candidate.
            b, headers = previous, previous_headers
    return best[1:]


def _end_center(geom: Geometry, eid: str) -> Optional[Tuple[float, float]]:
    if eid in geom.nodes:
        n = geom.nodes[eid]
        return n.cx, n.cy
    if eid in geom.groups:
        r = geom.groups[eid].rect
        return r.cx, r.cy
    return None


# =======================================================================================
# Reporting

def spec_item(spec: Spec, owner: str) -> str:
    kind, ref, part = M.split_eid(owner)
    if kind == "node" and ref in spec.nodes:
        return M.node_ref(spec, ref)
    if kind == "group" and ref in spec.groups:
        return M.group_ref(spec, ref)
    if kind == "edge" and ref.isdigit() and int(ref) < len(spec.edges):
        e = spec.edges[int(ref)]
        return f"{e.src} {e.a} {e.op} {e.b} ({M.line_name(spec, e.n)})" + (f" ({part})" if part else "")
    if kind == "raw":
        return f"raw[{ref}]"
    return owner


def edge_ref(spec: Spec, owner: str) -> str:
    """The spec entry an edge owner's hint edits, with the line it draws:
    "edges[0] (Order 2 → Aurora writer)" (spec_item's first word when it is no edge)."""
    e = edge_of(owner)
    if e is not None and e[0] < len(spec.edges):
        return M.edge_name(spec, e[0])
    return spec_item(spec, owner).split(" ")[0]


def spec_fix(spec: Spec, geom: Geometry, p: Problem) -> str:
    """A spec change to try for a problem the engine could not clear."""
    tips = []
    if p.iss.kind in DETOURS and detour_tip(spec, geom, p):
        tips.append(detour_tip(spec, geom, p))
    stacked = {nid: col for (_, col), ids in spec.flow_stacks().items() for nid in ids}
    lines = {spec.edges[e[0]].line for e in (edge_of(o) for o in p.owners)
             if e and e[1] == "" and e[0] < len(spec.edges)}
    n_edges = sum(1 for o in p.owners if (e := edge_of(o)) and e[1] == "")
    one_line = n_edges >= 2 and len(lines) == 1        # the instances of one `.*` line
    for o in p.owners:
        kind, ref, part = M.split_eid(o)
        if kind == "edge" and part in ("label", "badge"):
            tips.append(f"{edge_ref(spec, o)}: "
                        + ("step_at: start|end|gap|[x, y]" if part == "badge" else "label_at: above|below|left|right"))
        elif kind == "edge":
            # two flows out of (into) one port: an offset gives one a port of its own; one
            # offset is shared by all the instances of a `.*` line, which merge with
            # trunk: true or take one spec line each with its own offset
            offs = ""
            if p.iss.kind in ("LINE ON LINE", "F1", "F2"):
                offs = " / from_offset / to_offset" + (
                    " (instances of one line: trunk: true when they merge, else one spec line each with its"
                    " own offset)" if one_line else "")
            tips.append(f"{edge_ref(spec, o)}: shape / bend_x / bend_y / from_side / to_side{offs}")
            if p.iss.kind == "LOOSE END" and ref.isdigit() and int(ref) < len(spec.edges) \
                    and spec.edges[int(ref)].trunk:
                # a trunk follower that stops short of its lead
                tips.append(f"{edge_ref(spec, o)}: drop `trunk: true` so each instance has its "
                            "own arrow")
        elif kind == "node" and ref in stacked:
            # a flow-column node takes no dy: the stack sets its y
            tips.append(f"{M.node_ref(spec, ref)}: dx (its y: flow / align on column {stacked[ref]})")
        elif kind == "node" and ref in spec.nodes:
            tips.append(f"{M.node_ref(spec, ref)}: dx / dy")
        elif kind == "group" and ref in spec.groups and p.iss.kind in ("TEXT AT BORDER", "HEADER CLEARANCE",
                                                                       "LINE HUGS BORDER", "LINE IN HEADER",
                                                                       "B1", "B2"):
            tips.append(f"{M.group_ref(spec, ref)}: pad / min_w / min_h")
    w = where_to_widen(p, spec, geom)
    st = stack_bracket(spec, geom, p.owners, w[1]) if w and w[0] == "y" else None
    if st:
        al = spec.track(st[3]).align
        tips.append(f"cols: {{id: {st[3]}, flow: {M.fmt_num(st[2] + WIDEN)}"
                    + (f", align: {al}" if al != "center" else "") + "}")
    elif w:
        br = bracket(geom, w[0], w[1])
        if br:
            a, b, cur = br
            split = [t for t in (a.split(":", 1)[1], b.split(":", 1)[1]) if t in geom.col_alias] if w[0] == "x" else []
            if split:
                # no spec key sets the distance of a split column from another row's:
                # shared puts the column back on one x, and the next run names the gap
                tips.append("; ".join(f"cols: {{id: {geom.col_alias[t]}, shared: true}}" for t in split)
                            + " (the column is drawn split, each box on it at its own x; shared keeps it on one "
                              "x, then run again for the gap to widen)")
            else:
                tips.append(f"{'cols' if w[0] == 'x' else 'rows'}: {{id: {b.split(':', 1)[1]}, "
                            f"min_gap_before: {M.fmt_num(cur + WIDEN)}}}")
    if (st or w) and spec.text_scale == "auto" and spec.font_factor != 1 and any(
            "min_gap_before" in t or "flow:" in t for t in tips):
        # the gap is measured at the text scale the engine chose for this drawing; a wider
        # gap can make it choose another (and the needed gap moves): pin the scale with it
        tips.append(f"text_scale: {spec.font_factor:.3g} with it (the gap above is at this drawing's "
                    "text scale; with text_scale on auto a wider gap can change the scale and the gap it needs)")
    seen, out = set(), []
    for t in tips:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return "; ".join(out)


# (the spec as loaded, its source path) of the run being reported: f4_tip draws a node move
# again from it to keep only the moves that clear the F4. Set by main() around summary().
HINT_SOURCE: Optional[Tuple[Spec, str]] = None
# The drawing that run chose (draw_final's result), for a hint that judges a spec change on
# it with one build before drawing the change again in full (_lot_cheap). Set with HINT_SOURCE.
HINT_DRAWN = None
F4_TRIES = 6           # node moves drawn again per F4 (nearest first)
F4_KEEP = 2            # verified moves offered


def f4_tip(spec: Spec, drawn, v) -> str:
    """The node moves (rules.f4_moves) that, drawn again from the loaded spec (feedback
    rounds and text scale included, no candidate selection), leave no F4 on the same
    arrowhead (edge instance and target), whatever other node it would point at then;
    `no value: <why>` when none does or the run has no loaded spec to draw again."""
    import rules
    moves, why = rules.f4_moves(spec, drawn, v)
    if not moves:
        return f"no value: {why}" if why else ""
    if HINT_SOURCE is None:
        return ""
    base, source = HINT_SOURCE
    # the same arrowhead: that edge instance into that target, whatever else it points at
    head = tuple(v.owners[:2])
    kept = []
    with tempfile.TemporaryDirectory() as tmp:
        for mv in moves[:F4_TRIES]:
            trial = copy.deepcopy(base)
            node = trial.nodes.get(mv.nid)
            if node is None:
                continue
            setattr(node, mv.key, mv.value)
            try:
                guard = RuleGuard(protect=False, build_cache={})
                b, data = render_readable(trial, source, Path(tmp) / "f4.svg", False, guard)[:2]
                with layout_text.font_context(b.spec.font_factor, b.spec.font_steps):
                    after = rules.check(b.spec, b.geom, data)
            except Exception:  # noqa: BLE001 — a move that cannot be drawn is not offered
                continue
            if not any(w.rule == v.rule and w.code == "F4" and tuple(w.owners[:2]) == head for w in after):
                kept.append(mv.text)
                if len(kept) == F4_KEEP:
                    break
    if not kept:
        return (f"no value: none of the {min(len(moves), F4_TRIES)} nearest node moves "
                f"({'; '.join(mv.text for mv in moves[:2])}, …) clears it when drawn again")
    return (f"{' or '.join(kept)} (each drawn again: the arrowhead then points at "
            f"{rules._display(spec, v.owners[1][5:]) if len(v.owners) > 1 else 'its target'} only)")


LOT_TRIES = 4          # spec changes drawn again per router LINE OVER TEXT warning (nearest first)
LOT_SPARE = 3          # px past the router's text clearance a text owner's move adds


@dataclasses.dataclass
class _LotMove:
    """One spec change for a router LINE OVER TEXT warning: shown as `shown (now)`, made on
    a copy of the loaded spec by apply(spec)."""
    cost: float
    shown: str
    now: str
    apply: object


def _lot_moves(spec: Spec, geom: Geometry, w) -> Tuple[List[_LotMove], str]:
    """The changes to draw again for router warning w (a layout_route.RouteWarning), from its
    structured data only: the router's clean piece move first (from_offset / to_offset /
    bend_x / bend_y on w's spec line), then moves of the first hit's text owner off the
    piece, nearest first — the node's dx / dy (not an end of the line, not placed by xy or
    a flow stack on that axis) and the min_gap_before of a column (row) between the piece
    and the text, which moves the text (or the line) away by the overlap. Also why the
    text owner has no move ("" when it has one)."""
    out: List[_LotMove] = []
    for t in w.tries:
        def put(trial, t=t):
            for e in trial.edges:
                if e.line == w.line:
                    setattr(e, t.field, t.value)
        out.append(_LotMove(0.0, t.shown, t.now, put))
    if not w.hits:
        return out, ""
    h = w.hits[0]
    clear = K.LINE_CLEAR + LOT_SPARE
    k = 0 if h.axis == "v" else 1
    # every text the same piece runs over (a header's title and CIDR line) moves off it
    same = [o for o in w.hits if o.piece == h.piece]
    lo = min(o.box[k] for o in same)
    hi = max(o.box[k + 2] for o in same)
    gn = geom.nodes.get(h.owner.id) if h.owner.kind == "node" else None
    if gn is not None:
        # a node moves whole: its icon and every line of its caption clear the piece
        boxes = [gn.icon.t()] + [t.box(conservative=True).t() for t in gn.lines]
        lo, hi = min(b[k] for b in boxes), max(b[k + 2] for b in boxes)
    # the text moves past the piece one way or the other: + toward higher coordinates
    shifts = sorted((h.at + clear - lo, h.at - clear - hi), key=abs)
    owner = h.owner
    e = spec.edges[w.edge] if 0 <= w.edge < len(spec.edges) else None
    ends = {e.a, e.b} if e is not None else set()
    node = spec.nodes.get(owner.id) if owner.kind == "node" else None
    stacked = {i for ids in spec.flow_stacks().values() for i in ids}
    if node is not None and owner.id not in ends and node.xy is None and not (k == 1 and owner.id in stacked):
        a = "dx" if k == 0 else "dy"
        now = getattr(node, a)
        for sh in shifts:
            val = float(math.ceil(now + sh) if sh > 0 else math.floor(now + sh))

            def put(trial, src=node.src, a=a, val=val):
                for o in trial.nodes.values():      # the spec entry: every instance it draws
                    if o.src == src:
                        setattr(o, a, val)
            out.append(_LotMove(abs(sh), f"{M.node_ref(spec, owner.id)}: {a}: {M.fmt_num(val)}",
                                M.fmt_num(now), put))
    # a wider gap before a track between the piece and the text's middle moves every track
    # from it on: the text when the piece is before it, the piece's end when it is after
    tracks = [t for t in spec.cols if t.alias_of is None] if k == 0 else spec.rows   # min_gap_before is the spec's
    pos = geom.cols if k == 0 else geom.rows
    mid = (lo + hi) / 2
    if owner.kind == "group" and owner.id in geom.groups:
        # a header sits at its box's start: the box's first track carries it
        r = geom.groups[owner.id].rect
        inside = sorted(c for c in pos.values() if (r.x0 if k == 0 else r.y0) < c < (r.x1 if k == 0 else r.y1))
        mid = inside[0] if inside else mid
    need = h.at + clear - lo if h.at < mid else hi + clear - h.at
    span = (h.at, mid + 0.5) if h.at < mid else (mid + 0.5, h.at)
    for i, tr in enumerate(tracks):
        if i == 0 or tr.id not in pos or tracks[i - 1].id not in pos:
            continue
        c = pos[tr.id]
        if not span[0] < c <= span[1]:
            continue
        # the solved gap: a center-in-box move is not a gap the author's value holds
        moved = geom.centered.get("x" if k == 0 else "y", {})
        pre = "col" if k == 0 else "row"
        gap = (c - pos[tracks[i - 1].id] - moved.get(f"{pre}:{tr.id}", 0.0)
               + moved.get(f"{pre}:{tracks[i - 1].id}", 0.0))
        val = float(math.ceil(gap + need))

        def put(trial, tid=tr.id, val=val):
            trial.track(tid).min_gap_before = val
        out.append(_LotMove(need + 0.5 * abs(c - mid) / max(1.0, hi - lo),
                            f"{'cols' if k == 0 else 'rows'}: {{id: {tr.id}, min_gap_before: {M.fmt_num(val)}}}",
                            f"gap {M.fmt_num(gap)}", put))
    out[len(w.tries):] = sorted(out[len(w.tries):], key=lambda m: m.cost)
    why = ""
    if len(out) == len(w.tries):
        whose = (f"{M.node_name(spec, owner.id)}'s {owner.text!r}" if owner.kind == "node"
                 else f"{M.group_name(spec, owner.id)}'s header {owner.text!r}")
        mover = ("it is an end of this line" if owner.id in ends else
                 "it is placed by xy" if node.xy is not None else
                 "a flow column sets its y" if k == 1 and owner.id in stacked else "") if node is not None else ""
        why = (f"{whose} has no move off the line: {mover + ', and ' if mover else ''}no "
               f"{'column' if k == 0 else 'row'} lies between the line and the text to widen")
    return out, why


def _lot_left(w, tb) -> str:
    """What of router warning w the redraw tb still shows (by spec line and text owner), or ""."""
    owners = {h.owner for h in w.hits}
    for t in tb.warnings:
        if not isinstance(t, layout_route.RouteWarning) or t.line != w.line:
            continue
        if w.refused and t.refused:
            return f"still refuses the requested {t.shape}"
        left = owners & {h.owner for h in t.hits}
        if left:
            o = next(iter(left))
            return f"still over {o.text!r}"
    return ""


def _lot_cheap(spec: Spec, w, mv, held, scratch: Path) -> str:
    """Why change mv is not worth drawing again for router warning w, from two single
    builds (no feedback round, no selection), or "" when both leave the line clear:
      - the loaded spec with the change, as the first build of a redraw solves it (no
        requirement, skip or decision yet). A LayoutError here is the redraw's own;
      - this run's chosen drawing (HINT_DRAWN) with the change: its feedback requirements,
        skips, note place and decisions kept, then the fixed-answer repairs and the rules.
    A redraw starts at the first and, the change being small, ends near the second: a
    change that leaves the warning on either (or a new tier-0 identity on the second) is
    answered here, and only one that clears both is drawn again in full."""
    base, source = HINT_SOURCE
    trial = copy.deepcopy(base)
    try:
        mv.apply(trial)
        first = build(trial, [], {}, None, source)
    except Exception:  # noqa: BLE001 — a change that cannot be drawn is not offered
        return "cannot be drawn"
    left = _lot_left(w, first)
    if left:
        return left
    if HINT_DRAWN is None or HINT_DRAWN[0].spec is not spec:
        return ""
    b, _, _, _, _, used, skipped = HINT_DRAWN
    try:
        trial = copy.deepcopy(b.spec)
        mv.apply(trial)
        cb = build(trial, list(used), dict(skipped), b.nb.place if b.nb.place != "none" else None, source,
                   avoid_headers=b.avoid_headers, decisions=b.decisions)
        left = _lot_left(w, cb)
        if left:
            return left
        guard = RuleGuard()
        with layout_text.font_context(trial.font_factor, trial.font_steps):
            after = guard.check(cb.spec, cb.geom, fixed_build(cb, scratch, guard)[0])
    except Exception:  # noqa: BLE001 — no answer from this build: the full redraw decides
        return ""
    new = tier0_identities(after) - held if after is not None else ()
    return f"adds {', '.join(sorted(f'{r} {c}' for r, c, _ in new))}" if new else ""


def line_over_text_tip(spec: Spec, geom: Geometry, w, before) -> str:
    """For a router LINE OVER TEXT warning (layout_route.RouteWarning with hits): the first
    of its spec changes (_lot_moves) that, drawn again from the loaded spec the way main()
    draws it (feedback rounds, repairs and selection included), leaves no such warning on
    the same spec line over the same text (a refusal: no refusal) and adds no tier-0
    identity to `before` (this drawing's violations), as `try <change> (<now> now) …`;
    `no value: <why>` when none does; "" with no loaded spec to draw from.

    The whole redraw (draw_final) is spent only on a change two single builds leave clear
    (_lot_cheap): the others get their reason from those builds, marked `in one build`,
    and the `no value` line counts them apart from the changes drawn again — a change a
    single build turns down is one the feedback rounds or the selection of a whole redraw
    might still clear, so it is not reported as drawn again. A value is offered only
    after its whole redraw."""
    if HINT_SOURCE is None or not w.searchable:
        return ""
    base, source = HINT_SOURCE
    moves, owner_why = _lot_moves(spec, geom, w)
    if not moves:
        return f"no value: {'; '.join(t for t in (w.why_none, owner_why) if t) or 'nothing to move'}"
    held = tier0_identities(before or ())
    whys = []
    single = 0             # changes turned down by a single build, not drawn again
    text = w.hits[0].owner.text
    with tempfile.TemporaryDirectory() as tmp:
        for mv in moves[:LOT_TRIES]:
            why = _lot_cheap(spec, w, mv, held, Path(tmp) / "lot.svg")
            if why:
                # not drawn again: a whole redraw's feedback rounds might still clear it
                whys.append(f"{mv.shown}: {why} in one build")
                single += 1
                continue
            trial = copy.deepcopy(base)
            try:
                mv.apply(trial)
                (tb, tdata, *_), _, guard = draw_final(trial, source, Path(tmp) / "lot.svg")
                after = guard.check(tb.spec, tb.geom, tdata)
            except Exception:  # noqa: BLE001 — a change that cannot be drawn is not offered
                whys.append(f"{mv.shown}: cannot be drawn")
                continue
            if after is None:
                # no rule result: "no new tier-0 violation" is not confirmed, so not offered
                whys.append(f"{mv.shown}: its rule check failed ({guard.error or 'no result'})")
                continue
            left = _lot_left(w, tb)
            new = tier0_identities(after) - held
            if left:
                whys.append(f"{mv.shown}: {left}")
            elif new:
                whys.append(f"{mv.shown}: adds {', '.join(sorted(f'{r} {c}' for r, c, _ in new))}")
            else:
                got = (f"the requested {w.shape} is drawn" if w.refused else f"the line clears {text!r}")
                return f"try {mv.shown} ({mv.now} now) — drawn again, {got}"
    first = "".join(f"{t}; " for t in (w.why_none if not w.tries else "", owner_why) if t)
    tried = min(len(moves), LOT_TRIES)
    how = (" when drawn again (" if not single else
           f" ({tried - single} drawn again, {single} checked in one build: " if single < tried else
           f" ({single} checked in one build, none drawn again: ")
    return (f"no value: {first}none of the {tried} nearest changes clears it{how}"
            f"{'; '.join(whys[:2])}{', …' if len(whys) > 2 else ''})")


def route_warning_text(spec: Spec, geom: Geometry, w, before) -> str:
    """A router warning as summary() prints it: a LINE OVER TEXT one with its verified value
    (line_over_text_tip) in place of a refusal's generic try, or `no value: <why>` after it."""
    if not isinstance(w, layout_route.RouteWarning):
        return w
    tip = line_over_text_tip(spec, geom, w, before)
    if not tip and w.hits and not w.searchable and w.why_none and HINT_SOURCE is not None:
        tip = f"no value: {w.why_none}"     # a same-side out-and-back: its own (pad) advice follows
    if not tip:
        return w
    if tip.startswith("try "):
        return f"{w.base}; {tip}"
    return f"{w.base}; {tip}" + (f"; try {w.fix}" if w.fix else "")


def unfixable_warnings(spec: Spec, geom: Geometry, violations, problems: Sequence[Problem],
                       draft: Optional[bytes] = None) -> List[str]:
    """Reuse spec-fix guidance for each enabled violation in the written draft.

    A rule can remain without a matching check problem (false junctions and label
    attribution, for example). In that case only its owners' existing hints apply;
    do not invent geometry or claim a suggested placement was verified.
    """
    check_kind = {"F1": ("LINE ON LINE",), "F2": ("LINE ON LINE",), "F4": ("LOOSE END",),
                  "F6": ("LINE OVER ICON", "LINE OVER TEXT"),
                  "B1": ("LINE HUGS BORDER",), "B2": ("LINE IN HEADER",)}
    lines = []
    drawn = None
    for v in violations:
        if v.rule not in SELECTION_RULES and v.rule != "R-fit":
            continue
        owners = list(v.owners)
        if v.rule == "R-fit":
            tip = "text_scale / shorten labels / rearrange tracks / split the diagram"
        elif (v.rule, v.code) in (("R-twin", "TWR"), ("R-border", "B5")):
            tip = v.hint[0] if v.hint else ""      # the row order / the gap to write: no draft geometry
        else:
            problem = next((p for p in problems if p.iss.kind in check_kind.get(v.code, ())
                            and set(owners) <= set(p.owners)), None)
            if problem is None:
                # F5 names the edge, but spec_fix needs its label/badge owner.
                if v.rule == "R-flow" and v.code == "F5" and owners:
                    part = "badge" if v.hint[:1] == ("badge",) else "label"
                    if edge_of(owners[0]):
                        owners[0] = f"edge:{edge_of(owners[0])[0]}:{part}"
                elif v.rule == "R-label" and v.code == "L1" and owners:
                    if edge_of(owners[0]):
                        owners[0] = f"edge:{edge_of(owners[0])[0]}:label"
                problem = Problem(CL.Issue(v.code, v.message, [], {}), owners, [])
            tip = spec_fix(spec, geom, problem)
            if v.code == "F6" and v.hint:
                # the value that moves the crossing piece (or the node) clear comes first
                tip = "; ".join(t for t in (v.hint[0], tip) if t)
            elif (v.rule, v.code) == ("R-flow", "F4") and draft is not None:
                import rules
                if drawn is None:
                    drawn = rules.Drawn.parse(draft)
                tip = "; ".join(t for t in (f4_tip(spec, drawn, v), tip) if t)
            elif (v.rule, v.code) in (("R-flow", "F3"), ("R-flow", "F5"), ("R-label", "L1")) \
                    and draft is not None:
                # the nearest clear value for one piece, label or badge (rules.flow_try)
                import rules
                if drawn is None:
                    drawn = rules.Drawn.parse(draft)
                tip = "; ".join(t for t in (rules.flow_try(spec, drawn, v), tip) if t)
        lead = f"warning: unresolved {v.rule} {v.code} ({M.owners_name(spec, v.owners)})"
        lines.append(lead + (f"; spec hint (not a guarantee): {tip}" if tip else
                             "; no spec hint: the existing spec-fix hints do not apply to these owners"))
    return lines


def detour_tip(spec: Spec, geom: Geometry, p: Problem) -> str:
    """The room a detour past a box border (or the canvas edge) needs: that side's pad, at
    the room it has now + the overshoot + 12 — or, on the canvas, a route between the ends."""
    where = detour_side(p, spec)
    if where is None:
        return ""
    gid, side, over = where
    if gid is None:
        return (f"the canvas {side} edge leaves no room for a route round the ends: from_side / to_side / shape "
                f"that keep the line between them, or a node / box beyond them on that side")
    r = geom.groups[gid].rect
    inner = [n.icon if side == "top" else n.footprint() for n in geom.nodes.values()]
    inner += [g.rect for i, g in geom.groups.items() if i != gid]
    inner = [b for b in inner if r.x0 <= b.x0 and b.x1 <= r.x1 and r.y0 <= b.y0 and b.y1 <= r.y1 and b != r]
    k = {"left": 0, "top": 1, "right": 2, "bottom": 3}[side]
    edge = (r.x0, r.y0, r.x1, r.y1)[k]
    have = min((abs(edge - (b.x0, b.y0, b.x1, b.y1)[k]) for b in inner), default=0.0)
    return (f"{M.group_ref(spec, gid)}: pad_{side}: {M.fmt_num(math.ceil(have + over + CL.HUG_CLEAR))} "
            f"(room {side} of what it holds for the line, {M.fmt_num(have)} now)")


SIDE_WORDS = {"L": "left", "R": "right", "T": "top", "B": "bottom"}


def track_name(spec: Spec, tid: str) -> str:
    """A column id as the summary names it: an alias column (layout_split) by the spec
    column it stands for and the boxes whose nodes it carries ("sD (Inspection VPC)"), so
    the author finds it in the spec."""
    t = next((t for t in spec.cols if t.id == tid), None)
    if t is None or t.alias_of is None:
        return tid
    boxes = list(dict.fromkeys(n.on or n.parent for n in spec.nodes.values() if n.col == tid))
    names = [M.group_name(spec, g) for g in boxes if g is not None]
    return f"{t.alias_of} ({', '.join(names)})" if names else f"{t.alias_of} (outside every box)"


def var_name(spec: Spec, v: str) -> str:
    """A solve variable as the summary names it: tracks by their spec id ("row:az2"), a
    node by its label, a box side by the box's title ("Availability Zone 1 bottom")."""
    kind, _, ref = v.partition(":")
    if kind == "col":
        return f"col:{track_name(spec, ref)}"
    if kind == "node" and ref in spec.nodes:
        return M.node_name(spec, ref)
    if kind == "group":
        gid, _, side = ref.rpartition(".")
        if gid in spec.groups and side in SIDE_WORDS:
            return f"{M.group_name(spec, gid)} {SIDE_WORDS[side]}"
        if ref in spec.groups:
            return M.group_name(spec, ref)
    return v


ALIAS_TOKEN = re.compile(r"[\w.\-]+~\d+")      # an alias column id (layout_split): never a spec id
OWNER_TOKEN = re.compile(r"\b(?:node|group|edge):[\w.\-]+(?::[a-z]+)?")
# quoted text (labels, `spec keys`) is the author's own and stays as written
QUOTED = re.compile(r"(?<![\w)])'[^']*'|`[^`]*`")


def named_tokens(spec: Spec, text: str) -> str:
    """The owner ids and box-side variables a reason quotes by their display names
    ("sibling gap 16 group:cloud | node:kms" → "… AWS Cloud | KMS"), once each. Bare spec
    ids in a reason ("landed on box cloud") stay as written: telling an id from an
    ordinary word or an expression in free text is not reliable."""
    def name(m):
        tok = m.group()
        kind, ref, _ = M.split_eid(tok)
        if kind == "edge" and ref.isdigit() and int(ref) < len(spec.edges):
            return M.owner_name(spec, tok)
        if kind in ("node", "group") and tok.count(":") == 1:
            got = var_name(spec, tok)
            return tok if got == tok else got
        return tok

    alias = {t.id for t in spec.cols if t.alias_of is not None}

    def plain(part):
        part = OWNER_TOKEN.sub(name, part)
        return ALIAS_TOKEN.sub(lambda m: track_name(spec, m.group()) if m.group() in alias else m.group(), part) \
            if alias else part

    out, at = [], 0
    for q in QUOTED.finditer(text):
        out += [plain(text[at:q.start()]), q.group()]
        at = q.end()
    out.append(plain(text[at:]))
    return "".join(out)


def named_check(spec: Spec, msg: str) -> str:
    """A check_layout problem as the engine prints it: a box check_layout can only name by
    its drawn title and owner id ("box 'Data' (group:datasn.2)") by its display name
    ("Data (Availability Zone 2)")."""
    def box(m):
        gid = m.group(2)
        return M.group_name(spec, gid) if gid in spec.groups else m.group()
    # the title as repr() quotes it: '…', or "…" when it holds an apostrophe ("Writer's subnet")
    return re.sub(r"""box ('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*") \(group:([\w.\-]+)\)""", box, msg)


def named_warning(spec: Spec, w: str) -> str:
    """An engine warning with the display names of the spec item it starts with, so the
    author can find it in the picture as well as in the spec: "edges[0] orders.2 -> db.1
    (Order 2 → Aurora writer): …", "nodes[2] s3 (Log bucket): …", and of the owner ids its
    reason quotes (named_tokens). The engine reads its own warnings (shape misses,
    re-solve) in the plain form, so names go in only here."""
    head, sep, rest = w.partition(": ")
    if not sep or not head.startswith(("edges[", "nodes[", "groups[", "note", "spec")):
        return named_tokens(spec, w)
    rest = named_tokens(spec, rest)
    toks = head.split(" ")
    loc = toks[0]
    if loc.startswith("edges[") and len(toks) == 4:
        e = next((x for x in spec.edges if x.src == loc and (x.a, x.op, x.b) == tuple(toks[1:])), None)
        if e is not None:
            return f"{head} ({M.line_name(spec, e.n)}){sep}{rest}"
    elif (loc.startswith("nodes[") or loc.startswith("groups[")) and len(toks) >= 2:
        pool = spec.nodes if loc.startswith("nodes[") else spec.groups
        ids = [t.rstrip(",") for t in toks[2:]] or [toks[1]]
        if all(i in pool and pool[i].src == f"{loc} {toks[1]}" for i in ids):
            names = [M.item_name(spec, i) for i in ids]
            if names != ids:
                # a single item gives its id once ("nodes[2] q (Q)"), as layout_model.node_ref
                at = f"{loc} {toks[1]}" if ids == toks[1:2] == toks[2:] else head
                return f"{at} ({', '.join(dict.fromkeys(names))}){sep}{rest}"
    return f"{head}{sep}{rest}"


IMPOSED_MIN = 16     # px: a box drawn this much wider than its content needs is named (--explain)


def imposed_lines(b: Build) -> List[str]:
    """--explain: the boxes drawn wider than their own content needs, and why
    (layout_solve.imposed_widths): the columns of theirs another row or a feedback widening
    set wider apart, with what set them, and the columns between their own that hold only
    other boxes' nodes. Nothing when no box is IMPOSED_MIN px wider."""
    spec = b.spec
    with layout_text.font_context(spec.font_factor, spec.font_steps):
        got = layout_solve.imposed_widths(spec, layout_route.plan(spec), b.geom, b.decisions)
    wide = {i.gid: i for i in got if i.imposed >= IMPOSED_MIN}
    out = []
    for i in wide.values():
        below = [wide[g] for g in wide if g != i.gid and i.gid in spec.ancestors(g)]
        told = {(a, c) for j in below for a, c, *_ in j.gaps} | {(t, a, c) for j in below for t, a, c, _ in j.foreign}
        out.append(f"  {M.group_name(spec, i.gid)}: {M.fmt_num(round(i.drawn))} wide, its content needs "
                   f"{M.fmt_num(round(i.alone))} ({M.fmt_num(round(i.imposed))} more, "
                   f"{round(100 * i.imposed / i.drawn)}%)")
        for a, c, drawn, alone, chain in i.gaps:
            if (a, c) in told:
                continue
            top = max(chain, key=lambda r: r.d, default=None)
            by = f": {M.fmt_num(round(top.d))} of it {named_tokens(spec, f'{top.why}, {top.owner}')}" if top else ""
            out.append(f"    col {track_name(spec, a)} → {track_name(spec, c)} is {M.fmt_num(round(drawn))}, its content needs "
                       f"{M.fmt_num(round(alone))}{by}")
        for t, a, c, px in i.foreign:
            if (t, a, c) not in told:
                out.append(f"    col {track_name(spec, t)} lies between its columns {track_name(spec, a)} and "
                           f"{track_name(spec, c)} ({M.fmt_num(round(px))} apart) and holds "
                           f"none of its nodes")
    if out:
        out.insert(0, "wider than its content (a column is one x for every row; give a box its own columns, or "
                      "move what sits between them, to narrow it):")
    return out


def summary(spec: Spec, b: Build, out_path: Path, svg: Optional[bytes] = None,
            rule_guard: Optional[RuleGuard] = None) -> List[str]:
    """The summary lines; the slide text size from `svg`, the draft as written (b.svg if None)."""
    g, nb = b.geom, b.nb
    W, H = g.canvas_w, g.canvas_h
    lines = [f"draft: {out_path}"]
    data = b.svg if svg is None else svg
    (actual, unit, target, floor), t, _ = drawn_text(spec, data)
    if spec.mode == "slide":
        lines.append(f"canvas: {M.fmt_num(W)} × {M.fmt_num(H)} ({spec.mode}); on a 16:9 slide "
                 f"({'titled' if spec.title else 'untitled'}) "
                 + ("no text" if t is None else f"the smallest text ({M.fmt_num(t[0])}px) → {actual:.1f}pt"
                    + (f" (OK ≥ {target})" if actual >= target else f" (< {target}pt)")))
    else:
        lines.append(f"canvas: {M.fmt_num(W)} × {M.fmt_num(H)} ({spec.mode}); "
                     + ("no text" if t is None else
                        f"smallest text {M.fmt_num(t[0])}px → {actual:.1f}px in a "
                        f"{K.DOCUMENT_COLUMN_PX}px column (target {target})"))
    if t is not None and actual < target:
        lines.append(f"warning: smallest text {actual:.1f}{unit} below target {target}{unit}"
                     + (f" and floor {floor}{unit}; split the diagram"
                        + (" or write a mode: slide spec"
                           if spec.mode != "slide" and not document_request(spec) else "")
                        if actual < floor else ""))
    if spec.font_factor != 1:
        lines.append(f"text scale: {spec.font_factor:.3g}× (uniform fonts, re-laid out)")
    if nb.place == "none":
        lines.append("note: none")
    else:
        n = spec.note
        what = (f"{len(n.steps)} steps" if n.steps else "summary" if n.summary else f"{len(n.rows)} rows")
        lines.append(f"note: {nb.place}, {what}, {M.fmt_num(nb.w)} × {M.fmt_num(nb.h)}"
                     + (f" at ({M.fmt_num(nb.rect.x0)},{M.fmt_num(nb.rect.y0)})" if nb.rect else ""))
    refs = Counter(n.icon for n in spec.nodes.values())
    lines.append(f"icons ({len(spec.nodes)} nodes): " + ", ".join(
        f"{r}" + (f" ×{c}" if c > 1 else "") for r, c in refs.items()))
    for n in spec.nodes.values():
        if n.icon_query and n.template is None or (n.icon_query and n.instance == 1):
            lines.append(f"  alias {n.icon_query!r} → {n.icon} ({n.src})")
    violations = rule_guard.check(spec, g, data) if rule_guard is not None else None
    for w in spec.warnings + g.warnings + b.warnings:
        if rule_guard is not None and violations is not None:
            w = route_warning_text(spec, g, w, violations)
        lines.append(f"warning: {named_warning(spec, w)}")
    if rule_guard is not None:
        if violations is not None:
            lines.extend(unfixable_warnings(spec, g, violations, rule_guard.problems(data), data))
    return lines


def slide_problem(spec: Spec, svg: bytes, nb=None) -> Optional[str]:
    """SLIDE TOO SMALL when the smallest text the draft `svg` draws comes out under 10pt;
    with the note block `nb`, a note that adds to the overflowing axis is named first (a
    pane beside the drawing widens it, note lines under it heighten it)."""
    if spec.mode != "slide":
        return None
    (pt, _, target, _), t, (W, H) = drawn_text(spec, svg)
    if t is None or pt >= K.SLIDE_MIN_PT:
        return None
    px = t[0]
    lim_w, lim_h = K.slide_max(spec.title, px)
    over_w, over_h = W - lim_w, H - lim_h
    wide = over_w >= over_h * lim_w / lim_h
    which = f"{M.fmt_num(over_w)}px too wide" if wide else f"{M.fmt_num(over_h)}px too tall"
    note = ""
    if nb is not None and nb.place == "pane" and wide:
        note = (f"the note pane beside the drawing takes {M.fmt_num(nb.w)}px of the width: "
                "`note: {place: lines}` puts it in plain lines under the drawing, or shorten the steps; ")
    elif nb is not None and nb.place in ("lines", "panel") and not wide:
        note = (f"the note under the drawing takes {M.fmt_num(nb.h)}px of the height: shorten the steps "
                f"(fewer, shorter rows){'' if nb.place == 'lines' else ', or `note: {place: lines}`'}; ")
    return (f"SLIDE TOO SMALL smallest text ({M.fmt_num(px)}px, {t[1]!r}) comes out at {pt:.1f}pt "
            f"(< {K.SLIDE_MIN_PT}) at {M.fmt_num(W)} × {M.fmt_num(H)}: {which} for "
            f"{lim_w} × {lim_h} — {note}shorten the widest column's labels (see --explain), "
            "move the regional services row into a column, or split the slide")


def rule_lines(spec: Spec, geom: Geometry, data: bytes,
               rule_guard: Optional[RuleGuard] = None) -> List[str]:
    """The user rules' verdict on the written draft (scripts/rules.py), one `rule:` line per
    violation. Reporting leaves the check-based exit status unchanged."""
    rule_guard = rule_guard if rule_guard is not None else RuleGuard()
    violations = rule_guard.check(spec, geom, data)
    lines = []
    if violations is not None:
        try:
            import rules
            lines = rules.lines(violations)
        except Exception as error:  # noqa: BLE001 — summary failure still leaves the draft
            rule_guard.failed(error)
    if rule_guard.error is not None:
        lines.append(f"rule: checker error {rule_guard.error}")
    return lines


def result_line(n: int, verdict: Sequence[str], document_on_slide: bool = False) -> str:
    """Keep the check's status, but make unresolved report-only rules visible at the end.

    Use the verdict already printed, so the final line describes that same written draft
    and a checker failure cannot silently become an unqualified success.
    """
    status = f"{n} problem{'s' if n != 1 else ''}" if n else "Layout OK"
    counts: Counter = Counter()
    checker_error = False
    for line in verdict:
        match = re.match(r"rule: (R-\S+) ([A-Z][A-Z0-9]*)\b", line)
        if match:
            counts[(match[1], match[2])] += 1
        else:
            checker_error = True
    if counts:
        total = sum(counts.values())
        details = ", ".join(f"{rule} {code} ×{count}" for (rule, code), count in sorted(counts.items()))
        fit_only = all(rule == "R-fit" for rule, _ in counts)
        guidance = ("text-size issue only: adjust text_scale, shorten labels, rearrange tracks, "
                    "or split the diagram before delivering" if fit_only else
                    "fix them with the spec hints before delivering")
        if document_on_slide and any(rule == "R-fit" for rule, _ in counts):
            guidance += "; write a slide spec (see docs/examples/specs/slides/)"
        status += (f" — {total} rule violation{'s' if total != 1 else ''} "
                   f"{'remain' if total != 1 else 'remains'} "
                   f"({details}): {guidance}")
    if checker_error:
        status += " — rule checker error: resolve it before delivering"
    return status


# =======================================================================================
# The next action (docs/dev: guidance redesign 4.2)

# The one definition of every `next:` line. main() prints exactly one, the first that
# applies in next_action()'s order: content (the request list), then the story (the steps),
# then how it looks (problems, rules, text size).
# There is no N3 ("text_scale alone cannot reach the target"): it needs the size the reader
# sees to grow at most in step with text_scale, and 17 of the corpus's 879 automatic
# enlargements grew it more (up to 16%: fonts round up, a re-laid-out canvas can shrink).
NEXT = {
    "N1": "next: fix every spec line above in one edit, then re-run",
    "N2": "next: apply every try: line above in one batch, then re-run (rules without try: "
          'references/layout_spec.md "What to try for a rule")',
    "N4": "next: text under the floor ({actual} < {floor}{unit}): stop tuning — change the layout once ({layout}: "
          "--explain), then {split}, or ask the user",
    "N5": "next: R-fit: tune size or width (text_scale ≈ {need}; widest column: --explain) — at most two "
          "tuning runs after the first draft, then {then}{auto}",
    "N6": "next: on the numbers this slide meets the 8pt exception; use it only if the user asked for a slide "
          "and tightening, shortening and splitting each lose something it must show (references/text_fit.md)",
    "N7": "next: this is a document spec drawn as a slide — write a slide spec only if a slide was asked for "
          "(references/text_fit.md)",
    "N8": "next: resolve the rule checker error before anything else",
    "N9": "next: the engine has nothing left — export, then check the request list, the steps and the PNG "
          "(SKILL.md step 7)",
    "N10": "next: {k} REQUEST {problems} above — {actions}; do not edit request: to pass",
    "N11": "next: step {k} does not continue step {prev} — check that its badge is on a line of the path its "
           "legend row names (steps: above)",
}
# N10's action for each kind of REQUEST line, in this order when several kinds remain.
NEXT_REQUEST = {
    "MISSING": "draw the missing items",
    "FLOW": "put each badge on its own flow's line; when two flows share a line, split the diagram by flow",
    "MEDIUM": "draw it in the requested medium",
}
NEXT_SPLIT = {"document": "split the diagram (by Region or by flow) as a document", "slide": "split over slides"}
# N4's layout change, by the mode drawn: the axis that limits the text (references/text_fit.md
# "The tuning budget", What comes next).
NEXT_LAYOUT = {"document": "narrower and taller", "slide": "along the side that fills the slide first"}
NEXT_AUTO = " (auto already enlarged twice)"
# How N5 ends. A document page of two or more flows with its text at or above the floor may
# be delivered as it is: references/text_fit.md "The document floor exception" holds the
# conditions, the line only points there. N5 is reached with R-fit alone left (N10, N2 first).
NEXT_THEN_SPLIT = "split as a {medium} or ask"
NEXT_THEN_ONE_PAGE = ("change the layout once (narrower and taller: --explain), then deliver this page of {flows} "
                      "flows under the document floor exception if it holds in full (references/text_fit.md); "
                      "otherwise " + NEXT_THEN_SPLIT)
STORY_BREAK = re.compile(r"story: steps (\d+) → (\d+) ")
RULE_LINE = re.compile(r"rule: (R-\S+) ([A-Z][A-Z0-9]*)\b")


def document_request(spec: Spec) -> bool:
    """The spec's request list asks for a document: no advice may turn it into a slide."""
    return spec.request is not None and spec.request.medium == "document"


def requested_medium(spec: Spec) -> str:
    """The medium a split stays in: the request's, else (not given, or both) this run's mode."""
    medium = spec.request.medium if spec.request is not None else None
    return medium if medium in ("document", "slide") else spec.mode


def flow_count(spec: Spec) -> int:
    """How many flows the drawing holds: the request's flows (`request.flows`) when the spec
    has a request list with any, else the note's `{flow: …}` heading rows."""
    flows = getattr(spec.request, "flows", None)
    if flows:
        return len(flows)
    return len(getattr(getattr(spec, "note", None), "flows", None) or ())


def next_action(spec: Spec, problems: int, slide: Optional[str], verdict: Sequence[str], text,
                request: Sequence[str] = (), story: Sequence[str] = (), document_on_slide: bool = False) -> str:
    """The one `next:` line for the written draft, from values main() already has.

    `problems` counts the check's problems, `slide` is slide_problem()'s line, `verdict` the
    rule lines as printed, `text` is drawn_text()'s (effective size, unit, target, floor) and
    smallest text, `request` holds the REQUEST lines and `story` the `story:` lines.
    """
    if request:
        kinds = {line.split()[1] for line in request}
        return NEXT["N10"].format(k=len(request), problems="problem" if len(request) == 1 else "problems",
                                  actions="; ".join(a for kind, a in NEXT_REQUEST.items() if kind in kinds))
    for line in story:
        m = STORY_BREAK.match(line)
        if m:
            return NEXT["N11"].format(k=m[2], prev=m[1])
    rules = [RULE_LINE.match(line) for line in verdict]
    if not all(rules):
        return NEXT["N8"]
    fit = [m for m in rules if m[1] == "R-fit"]
    if problems or len(fit) < len(rules):
        return NEXT["N2"]
    (actual, unit, target, floor), smallest = text
    if smallest is None or not (fit or slide):
        return NEXT["N9"]
    medium = requested_medium(spec)
    if actual < floor:
        return NEXT["N4"].format(actual=f"{actual:.1f}", floor=floor, unit=unit, split=NEXT_SPLIT[medium],
                                 layout=NEXT_LAYOUT["slide" if spec.mode == "slide" else "document"])
    if document_on_slide:
        return NEXT["N7"]
    if (spec.mode == "slide" and slide and len(fit) == 1 and K.SLIDE_FLOOR_PT <= actual < K.SLIDE_MIN_PT
            and not document_request(spec)):
        return NEXT["N6"]
    # The multiplier that reaches the target if the canvas keeps its size: an estimate (the
    # canvas usually grows with the text, so the size the reader sees grows more slowly).
    need = spec.font_factor * target / actual
    auto = NEXT_AUTO if spec.text_scale == "auto" and len(spec.font_steps) == 2 else ""
    flows = flow_count(spec)
    if spec.mode == "document" and medium == "document" and flows >= 2 and floor <= actual < target:
        then = NEXT_THEN_ONE_PAGE.format(flows=flows, medium=medium)
    else:
        then = NEXT_THEN_SPLIT.format(medium=medium)
    return NEXT["N5"].format(need=f"{math.ceil(need * 100 - 1e-9) / 100:.2f}", then=then, auto=auto)


def story_lines(spec: Spec) -> Tuple[List[str], List[str], List[str]]:
    """(lines to print after the rule verdict, the REQUEST problem lines, `story:` lines), read
    from the spec alone (layout_story): REQUEST problems and the `request:` line, the
    `steps:` block, `story:` breaks, `no line:`."""
    request, summary_line = layout_story.request_check(spec)
    story = layout_story.step_breaks(spec)
    lonely = layout_story.lonely_nodes(spec)
    lines = (request + ([summary_line] if summary_line else []) + layout_story.step_echo(spec) + story
             + ([lonely] if lonely else []))
    return lines, request, story


# =======================================================================================
# CLI

def render_checked(spec: Spec, source: str, scratch: Path, no_check: bool = False,
                   max_rounds: int = MAX_ROUNDS, rule_guard: Optional[RuleGuard] = None,
                   chosen=None, decisions=None):
    """One font size, with the existing routing feedback and fixed-answer repairs."""
    rule_guard = rule_guard if rule_guard is not None else RuleGuard()
    with layout_text.font_context(spec.font_factor, spec.font_steps):
        extra: Dict[Tuple[str, str, str], Requirement] = (
            {(r.axis, r.a, r.b): r for r in chosen[5]} if chosen is not None else {})
        skip: Dict[int, int] = dict(chosen[6]) if chosen is not None else {}
        best, place, best_rules = None, None, None
        decisions = chosen[0].decisions if chosen is not None else decisions
        avoid_headers = set(chosen[0].avoid_headers) if chosen is not None else set()
        base_round = chosen[4] if chosen is not None else 0
        if chosen is not None:
            chosen[0]._fixed_draft = (chosen[0].svg, rule_guard, (chosen[1], chosen[2]))
        elif rule_guard.incumbent is not None:
            ib, data, fixed, ip, ir, iu, isk = rule_guard.incumbent
            ib._fixed_draft = (ib.svg, rule_guard, (data, fixed))
            rank = rule_guard.verdict(ib, data, ip)
            if rank is not None:
                best = (rank, ir, ib, list(iu), dict(isk))
        for rnd in range(max_rounds + 1):
            try:
                kwargs = ({"decisions": dataclasses.replace(decisions, skip=tuple(sorted(skip.items())))}
                          if decisions is not None else {})
                if avoid_headers:
                    kwargs["avoid_headers"] = avoid_headers
                b = (chosen[0] if chosen is not None and rnd == 0 else
                     rule_guard.build(spec, list(extra.values()), dict(skip), place, source, **kwargs))
            except M.LayoutError:
                if best is None:
                    raise
                break
            place = b.nb.place if b.nb.place != "none" else None
            if no_check:
                best = ((0, 0, 0), base_round + rnd, b, [], {})
                break
            feedback_data = (chosen[1] if rnd == 0 else b.svg) if chosen is not None else b.feedback_svg
            probs = [p for p in rule_guard.problems(feedback_data) if p.iss.kind != "LINE IN HEADER"]
            wide = int(spec.mode == "document" and b.geom.canvas_w > K.DOC_WIDE)
            judged = feedback_data
            if spec.mode == "slide" and any(p.iss.kind in TEXT_SIZE_FIXES for p in probs):
                judged = fix_pass(feedback_data, scratch, b.spec, b.geom, rule_guard)[0]
            score = (problem_count(probs) + (1 if slide_problem(spec, judged) else 0), wide, shape_misses(b))
            if rule_guard.selection:
                data = chosen[1] if chosen is not None and rnd == 0 else fixed_build(b, scratch, rule_guard)[0]
                verdict = rule_guard.verdict(b, data)
                rank = verdict if verdict is not None else score
                kept = (base_round + rnd, b, list(extra.values()), dict(skip))
                improves = best is None or rank < best[0]
                admitted = best is None
                if best is not None:
                    old = fixed_build(best[2], scratch, rule_guard)[0]
                    admitted = rule_guard.admits(best[2], old, b, data)
                    if (not admitted and rule_guard.candidate_build and verdict is not None
                            and rule_guard.accepts_text(b, data) and any(
                            p.iss.kind == "LINE IN HEADER" for p in rule_guard.problems(data))):
                        # A moved B2 is not an improvement. Finish its header repair
                        # without holding the intermediate drawing, then gate again.
                        kept = repair_headers(b, base_round + rnd, list(extra.values()),
                                              dict(skip), source, scratch, min(2, MAX_ROUNDS),
                                              rule_guard)
                        kb = kept[1]
                        data = fixed_build(kb, scratch, rule_guard)[0]
                        repaired = rule_guard.verdict(kb, data)
                        if repaired is not None:
                            rank = repaired
                            improves = rank < best[0]
                            admitted = rule_guard.admits(best[2], old, kb, data)
                if improves and admitted:
                    best = (rank, *kept)
                    if kept[1] is not b:
                        # Continue from the completed, admitted repair. Forgetting its
                        # header obstacles would reintroduce B2 in the next round.
                        b = kept[1]
                        extra = {(r.axis, r.a, r.b): r for r in kept[2]}
                        skip = dict(kept[3])
                        decisions, avoid_headers = b.decisions, set(b.avoid_headers)
                        probs = [p for p in rule_guard.problems(b.feedback_svg)
                                 if p.iss.kind != "LINE IN HEADER"]
                        score = (problem_count(probs) + bool(slide_problem(b.spec, data)),
                                 int(b.spec.mode == "document" and b.geom.canvas_w > K.DOC_WIDE),
                                 shape_misses(b))
                if score == (0, 0, 0) or rnd == max_rounds or not feedback(b, probs, extra, skip):
                    break
                continue
            if best is None or score < best[0]:
                data = (chosen[1] if chosen is not None and rnd == 0 else
                        fixed_build(b, scratch, rule_guard)[0] if chosen is not None else b.svg)
                violations = rule_guard.counts(b.spec, b.geom, data)
                kept = (base_round + rnd, b, list(extra.values()), dict(skip))
                if (best is not None and rule_guard.adds(best_rules, violations)
                        and violations["R-border"] > best_rules["R-border"]):
                    # Judge a feedback round after its header repair: a temporary
                    # B2 that the existing repair clears must not block that round.
                    kept = repair_headers(b, rnd, list(extra.values()), dict(skip),
                                          source, scratch, max_rounds, rule_guard)
                    kb = kept[1]
                    violations = rule_guard.counts(kb.spec, kb.geom,
                                                   fixed_build(kb, scratch, rule_guard)[0])
                previous_data = (None if best is None else
                                 fixed_build(best[2], scratch, rule_guard)[0]
                                 if chosen is not None else best[2].svg)
                kept_data = (fixed_build(kept[1], scratch, rule_guard)[0]
                             if chosen is not None else kept[1].svg)
                if best is None or (not rule_guard.adds(best_rules, violations)
                                    and rule_guard.admits(best[2], previous_data, kept[1], kept_data)):
                    best = (score, *kept)
                    best_rules = violations
            if score == (0, 0, 0) or rnd == max_rounds or not feedback(b, probs, extra, skip):
                break
        _, rnd, b, used, skipped = best
        if not no_check:
            rnd, b, used, skipped = repair_headers(b, rnd, used, skipped, source, scratch,
                                                  max_rounds, rule_guard)
        data, fixed = (b.svg, 0) if no_check else fixed_build(b, scratch, rule_guard)
        probs = [] if no_check else rule_guard.problems(data)
        return b, data, fixed, probs, rnd, used, skipped


def other_rule_counts(spec: Spec, b: Build, data: bytes,
                      rule_guard: Optional[RuleGuard] = None):
    """Text scale may remove fit violations, but must not introduce any violation."""
    rule_guard = rule_guard if rule_guard is not None else RuleGuard()
    if not rule_guard.protect:
        violations = rule_guard.check(spec, b.geom, data)
        return (None if violations is None else
                Counter(v.rule for v in violations if v.rule != "R-fit"))
    return rule_guard.counts(spec, b.geom, data)


def trunk_badge_branches(spec: Spec, data: bytes):
    """Keep a step badge on the same side of a trunk's merge/fork junctions.

    A badge moving from one branch onto the shared stem changes which hop it names,
    even when the larger circle and digit still pass the geometric checks.
    """
    if not any(e.trunk and e.step is not None for e in spec.edges):
        return {}
    import rules
    out = {}
    with layout_text.font_context(spec.font_factor, spec.font_steps):
        d = rules.Drawn.parse(data)
        for e in spec.edges:
            if not e.trunk or e.step is None:
                continue
            for box, digit in d.badges.get(e.n, ()):
                center = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
                paths = d.edge_paths.get(e.n, ())
                if not paths:
                    continue
                pid = min(paths, key=lambda p: min(rules._pt_seg(center, s["p"], s["q"])[0]
                                                  for s in d.paths[p]))
                points = d.points(pid)

                def along(point):
                    total, candidates = 0.0, []
                    for a, b in zip(points, points[1:]):
                        distance, projection = rules._pt_seg(point, a, b)
                        candidates.append((distance, total + math.dist(a, projection)))
                        total += math.dist(a, b)
                    return min(candidates, key=lambda c: c[0])

                joins = set()
                for other in d.paths:
                    if other == pid or d.net[other] != d.net[pid]:
                        continue
                    for point in (d.points(other)[0], d.points(other)[-1]):
                        distance, position = along(point)
                        if distance <= K.JOIN_REACH:
                            joins.add(round(position, 2))
                position = along(center)[1]
                out[(e.n, digit)] = sum(join < position for join in joins)
    return out


def render_readable(spec: Spec, source: str, scratch: Path, no_check: bool = False,
                    rule_guard: Optional[RuleGuard] = None, chosen=None):
    """Render, then try at most two uniform font enlargements; keep a safe improvement."""
    rule_guard = rule_guard if rule_guard is not None else RuleGuard()
    gentle = False
    held = None             # the tier-0 identities a gentle step may not add to (F6-only winner)
    if chosen is None:
        result = render_checked(spec, source, scratch, no_check, MAX_ROUNDS, rule_guard)
        if rule_guard.incumbent is not None and result[1] == rule_guard.incumbent[1]:
            return result
    else:
        result = render_checked(spec, source, scratch, no_check, min(2, MAX_ROUNDS), rule_guard, chosen)
        if result[1] == chosen[1]:
            # A newly routed candidate has not tried text scale yet. Keep its clean
            # rules and feedback geometry while trying one canvas font unit at a time.
            violations = rule_guard.check(result[0].spec, result[0].geom, result[1])
            hard = [v for v in violations or () if v.tier == 0]
            # A line over a node (F6) is reported, not repaired by text size: a winner whose
            # only tier-0 violations are F6 still tries text scale, keeping only a result
            # whose tier-0 set does not grow (line-cross ticket 01, trunk/v-fork slide).
            gentle = (rule_guard.selection and not no_check
                      and not getattr(result[0], "_text_scale_attempted", False)
                      and violations is not None and all(v.code == "F6" for v in hard))
            if gentle and hard:
                held = {(v.rule, v.code, frozenset(v.owners)) for v in hard}
            if not gentle:
                return result
    if spec.text_scale != "auto":
        return result
    for _ in range(2):
        b, data, _, probs, *_ = result
        (actual, _, target, _), t, _ = rule_guard.text(b.spec, data)
        if t is None or actual >= target:
            break
        trial = copy.deepcopy(b.spec)
        # at least one whole px on the smallest text: a smaller step rounds back to the same sizes
        step = min(1.8, max(target / actual, 1 + 0.5 / t[0] + 1e-9))
        if gentle:
            step = min(step, 1 + 1 / t[0])
        trial.font_factor *= step
        trial.font_steps += (step,)
        try:
            # The initial render gets the full feedback budget. Font retries have a
            # smaller budget: unresolved collisions safely keep that initial result.
            if gentle:
                cb = rule_guard.build(trial, result[5], result[6],
                                      b.nb.place if b.nb.place != "none" else None, source,
                                      decisions=b.decisions, avoid_headers=b.avoid_headers)
                cd, fixed = fixed_build(cb, scratch, rule_guard)
                candidate = (cb, cd, fixed, rule_guard.problems(cd), *result[4:])
            else:
                kwargs = {"decisions": b.decisions} if rule_guard.selection else {}
                candidate = render_checked(trial, source, scratch, no_check, min(2, MAX_ROUNDS), rule_guard,
                                           **kwargs)
        except M.LayoutError:
            break
        cb, cd, _, cp, *_ = candidate
        new_actual = rule_guard.text(trial, cd)[0][0]
        if new_actual < actual or len(cp) > len(probs):
            break
        try:
            if trunk_badge_branches(b.spec, data) != trunk_badge_branches(trial, cd):
                break
        except Exception as error:  # noqa: BLE001 — branch information is unavailable too
            rule_guard.failed(error)
        if not no_check:
            if rule_guard.selection:
                if not rule_guard.accepts(b, data, cb, cd):
                    break
                if held is not None:
                    after = rule_guard.check(cb.spec, cb.geom, cd)
                    if after is None or not {(v.rule, v.code, frozenset(v.owners))
                                             for v in after if v.tier == 0} <= held:
                        break
            else:
                if not rule_guard.admits(b, data, cb, cd):
                    break
                before = other_rule_counts(b.spec, b, data, rule_guard)
                after = other_rule_counts(trial, cb, cd, rule_guard)
                if rule_guard.adds(before, after):
                    break
        result = candidate
    result[0]._text_scale_attempted = True
    return result


def twin_copy(b: Build, src: str, dst: str):
    """One twin's decisions copied to the other: its diagonal pairs' axes, its overlays'
    header places and its edges' routing alternatives. None when no twin map pairs them
    or nothing changes; spec placements (xy, header, pinned routes) are not varied."""
    decisions = b.decisions
    mapping = None
    for a, c, m in layout_solve.twin_maps(b.spec):
        if (a, c) == (src, dst):
            mapping = m
        elif (a, c) == (dst, src):
            mapping = {v: k for k, v in m.items()}
    if mapping is None:
        return None
    nodes = b.spec.nodes
    pinned = {f"node:{n}" for n, node in nodes.items() if node.xy is not None}
    on_x = set(decisions.diag if decisions.diag is not None else
               (p.key for p in b.diag_pairs if p.default_axis == "x"))
    keys = {p.key for p in b.diag_pairs}
    for p in sorted(keys, key=lambda k: tuple(sorted(k))):
        if not any(x in mapping for x in p):
            continue
        q = frozenset(mapping.get(x, x) for x in p)
        if q == p or q not in keys or q & pinned:
            continue
        on_x.discard(q)
        if p in on_x:
            on_x.add(q)
    diag = frozenset(on_x)
    if decisions.diag is None and diag == frozenset(p.key for p in b.diag_pairs if p.default_axis == "x"):
        diag = None
    overlay = dict(decisions.overlay)
    heads = layout_solve.overlay_headers(b.spec, decisions)
    for key, value in mapping.items():
        o, t = key[6:], value[6:]
        if key.startswith("group:") and o in heads and t in heads and heads[o] != heads[t]:
            overlay[t] = heads[o]
    skips = dict(decisions.skip)
    ends = {}
    for e in b.spec.edges:
        ends.setdefault((e.a, e.b), []).append(e)
    for e in b.spec.edges:
        a, c = (f"node:{e.a}" if e.a in nodes else f"group:{e.a}"), (f"node:{e.b}" if e.b in nodes else f"group:{e.b}")
        if a not in mapping and c not in mapping:
            continue
        ta, tc = mapping.get(a, a), mapping.get(c, c)
        twins = ends.get((ta.split(":", 1)[1], tc.split(":", 1)[1]), [])
        if len(twins) != 1 or twins[0] is e or not layout_route.skippable(twins[0]):
            continue
        k = skips.get(e.n, 0)
        if k != skips.get(twins[0].n, 0):
            skips[twins[0].n] = k
    move = dataclasses.replace(decisions, diag=diag, overlay=tuple(sorted(overlay.items())),
                               skip=tuple(sorted(skips.items())))
    return None if move == decisions else move


def header_flips(b: Build, problems=(), violations=()):
    """Flip the title of each overlay a header conflict involves (beside ↔ above); an
    overlay with a spec `header:` keeps it."""
    heads = layout_solve.overlay_headers(b.spec, b.decisions)
    involved = []
    for p in problems:
        if p.iss.kind in HEADER_CONFLICTS:
            involved += p.owners
    for v in violations:
        if v.rule == "R-border":
            involved += v.owners
    overlay = dict(b.decisions.overlay)
    for owner in involved:
        gid = owner[6:] if owner.startswith("group:") else None
        if gid in heads:
            flipped = {**overlay, gid: "above" if heads[gid] == "beside" else "beside"}
            yield dataclasses.replace(b.decisions, overlay=tuple(sorted(flipped.items())))


def neighbours(b: Build, violations, enabled_rules=None, problems=()):
    """Violation-driven moves, in a stable order; pinned placements have no moves."""
    decisions = b.decisions
    skips = dict(decisions.skip)
    edges = {e.n: e for e in b.spec.edges}
    seen = set()
    enabled_rules = SELECTION_RULES if enabled_rules is None else enabled_rules
    for v in sorted(violations, key=lambda v: (v.tier, v.rule, v.owners, v.code, v.message)):
        moves = []
        if v.rule == "R-twin" and v.rule in enabled_rules:
            # Copy either twin's decisions to the other, the first-named one first.
            groups = [o[6:] for o in v.owners if o.startswith("group:")]
            if len(groups) == 2:
                for src, dst in (groups, groups[::-1]):
                    move = twin_copy(b, src, dst)
                    if move is not None:
                        moves.append(move)
        elif v.rule == "R-rt" and v.rule in enabled_rules:
            # Only the associated table owns these moves; the other node owner
            # may be its hub. Keep every unrelated pair on its current axis.
            on_x = (decisions.diag if decisions.diag is not None else
                    frozenset(p.key for p in b.diag_pairs if p.default_axis == "x"))
            for owner in v.owners:
                node = b.spec.nodes.get(owner[5:]) if owner.startswith("node:") else None
                if node is None or node.assoc is None or node.xy is not None:
                    continue
                pairs = sorted((p.key for p in b.diag_pairs if owner in p.key),
                               key=lambda key: (key in on_x, tuple(sorted(key))))
                for key in pairs:  # y → x first, then x → y
                    moves.append(dataclasses.replace(decisions, diag=on_x ^ {key}))
                if pairs:
                    moves.append(dataclasses.replace(decisions, diag=on_x ^ set(pairs)))
        elif v.rule in enabled_rules:
            for owner in v.owners:
                edge = edge_of(owner)
                if edge is None:
                    continue
                n = edge[0]
                if n not in edges or not layout_route.skippable(edges[n]):
                    continue
                alternatives = b.routing_alternatives.get(n, ())
                if alternatives:
                    k = alternatives[0].skip
                    changed = {**skips, n: k}
                    moves.append(dataclasses.replace(decisions, skip=tuple(sorted(changed.items()))))
        elif v.rule == "R-fit":
            all_x = frozenset(p.key for p in b.diag_pairs)
            if all_x and (decisions.diag != all_x and
                          (decisions.diag is not None or any(p.default_axis == "y" for p in b.diag_pairs))):
                moves.append(dataclasses.replace(decisions, diag=all_x))
            if b.spec.note is not None and b.spec.note.place == "auto" and b.nb.place != "none":
                other = ("lines" if b.spec.mode == "slide" else "panel") if b.nb.place == "pane" else "pane"
                moves.append(dataclasses.replace(decisions, place=other))
        for move in moves:
            if move not in seen:
                seen.add(move)
                yield move
    if {"R-twin", "R-label"} <= set(enabled_rules):
        # Group 3: an overlay title in conflict with text or a line moves to its other place.
        for move in header_flips(b, problems, [v for v in violations if v.rule in enabled_rules]):
            if move not in seen:
                seen.add(move)
                yield move


def redraw_routes(b: Build, decisions, source: str) -> Build:
    """A skip-only Candidate shares the solved geometry, note and raw elements."""
    with layout_text.font_context(b.spec.font_factor, b.spec.font_steps):
        edges, warns = layout_route.draw(b.spec, b.geom, dict(decisions.skip),
                                        avoid_headers=b.avoid_headers, stems=decisions.stems,
                                        steps=decisions.steps)
        elements = [e for e in b.elements if not e.owner.startswith("edge:")] + edges
        # Route warnings describe this Candidate's lines, not the previous route.
        warnings = [w for w in b.warnings if not w.startswith("edges[")] + warns
        return Build(b.spec, b.geom, b.nb, elements, warnings,
                     emit(b.spec, b.geom, elements, source), avoid_headers=b.avoid_headers,
                     decisions=decisions, diag_pairs=b.diag_pairs)


def selection_changes(before, after, spec=None):
    """What selection changed, edges by spec line and ends (layout_model.edge_name)."""
    name = (lambda n: M.edge_name(spec, n)) if spec is not None else (lambda n: f"edge:{n}")
    changes = []
    old_skip = dict(before.skip)
    for n, k in after.skip:
        if k != old_skip.get(n, 0):
            changes.append(f"skip {name(n)}={k}")
    if after.diag != before.diag:
        pairs = [" / ".join(sorted(p)) for p in sorted(after.diag or (), key=lambda p: tuple(sorted(p)))]
        changes.append("diagonal pairs on x: " + ", ".join(pairs))
    old_overlay = dict(before.overlay)
    for gid, place in after.overlay:
        if place != old_overlay.get(gid):
            changes.append(f"overlay {M.group_name(spec, gid) if spec is not None else gid} header {place}")
    if after.place != before.place:
        changes.append(f"note place={after.place}")
    if after.stems != before.stems:
        changes.append("trunk stem along every member: " + ", ".join(name(n) for n in after.stems))
    if after.steps != before.steps:
        changes.append("step-around shape tried: " + ", ".join(name(n) for n in after.steps))
    return "; ".join(changes)


def hard_placement_warnings(b: Build, violations):
    warnings = []
    fields = ("shape", "bend_x", "bend_y", "label_at", "from_side", "to_side",
              "from_offset", "to_offset", "points")
    edges = {e.n: e for e in b.spec.edges}
    for v in violations:
        if v.rule not in SELECTION_RULES:
            continue
        for owner in v.owners:
            edge = edge_of(owner)
            pinned = []
            if edge is not None and edge[0] in edges:
                e = edges[edge[0]]
                pinned = [f for f in fields if getattr(e, f, None) is not None
                          and (f != "points" or e.points)]
                if e.step_at != "mid":
                    pinned.append("step_at")
            elif owner.startswith("node:"):
                n = b.spec.nodes.get(owner[5:])
                if n is not None:
                    pinned = [f for f in ("xy", "dx", "dy") if getattr(n, f, None)]
            if pinned:
                where = (M.edge_name(b.spec, edge[0]) if edge is not None and edge[0] in edges
                         else M.node_ref(b.spec, owner[5:]))
                line = f"warning: hard placement {where} ({', '.join(pinned)}) keeps {v.rule} {v.code}"
                if line not in warnings:
                    warnings.append(line)
    return warnings


def tier0_identities(violations) -> set:
    return {(v.rule, v.code, frozenset(v.owners)) for v in violations if v.tier == 0}


def channel_widenings(b: Build, violations, extra: Sequence[Requirement]):
    """Line-cross ticket 02 (b), channel widening: for each F6 on a line the engine routes
    (no author placement: layout_route.skippable) whose piece runs through a gap beside the
    crossed node, not through its centre, the track gap that piece lies in, widened by the
    footprint's overlap with the piece plus ICON_CLEAR on both sides, so the router has a
    clear stretch for it. A piece on the node's own track (a straight line through a node in
    its row or column) has no gap to widen. One candidate per gap, in violation order:
    [(key, Requirement, trunk leads whose stem bend is searched along the whole trunk)]."""
    have = {(r.axis, r.a, r.b): r for r in extra}
    out: Dict[Tuple[str, str, str], Tuple[Requirement, set]] = {}
    for v in sorted(violations, key=lambda v: (v.owners, v.message)):
        if v.code != "F6" or not v.at:
            continue
        nid = next((o[5:] for o in v.owners if o.startswith("node:")), None)
        n = edge_of(v.owners[0])[0] if edge_of(v.owners[0]) is not None else None
        e = b.spec.edges[n] if n is not None and n < len(b.spec.edges) else None
        if nid is None or nid not in b.geom.nodes or e is None or not layout_route.skippable(e):
            continue        # an author-placed line is reported with its try: value only
        (px, py), (qx, qy), foot = v.at
        if abs(px - qx) < 0.5:
            axis, at = "x", px
        elif abs(py - qy) < 0.5:
            axis, at = "y", py
        else:
            continue
        i = 0 if axis == "x" else 1
        centre = value(f"node:{nid}", b.geom, axis)
        if abs(at - centre) < 1:
            continue
        need = (at - foot[i] if at < centre else foot[i + 2] - at) + 2 * CL.ICON_CLEAR
        br = (stack_bracket(b.spec, b.geom, [f"node:{nid}"], at) if axis == "y" else None) \
            or bracket(b.geom, axis, at)
        if br is None or need <= 0:
            continue
        a, c, cur = br[:3]
        key = (axis, a, c)
        old = have.get(key)
        d = max(cur, old.d if old else 0.0) + need
        # a trunk member's piece may be the stem its followers extend: search the lead's
        # bend along the whole trunk, so the wider channel is used where they all run
        lead = (min((x for x in b.spec.edges if x.line == e.line), key=lambda x: x.k).n
                if e.trunk or e.fork else None)
        if key not in out or d > out[key][0].d:
            out[key] = (Requirement(axis, a, c, d, f"selection: widen the channel past {nid} (F6)",
                                    v.owners[0]), out.get(key, (None, set()))[1])
        if lead is not None:
            out[key][1].add(lead)
    return [(key, req, tuple(sorted(stems))) for key, (req, stems) in out.items()]


def unbundled(spec: Spec, line: int) -> Spec:
    """The spec with the instances of spec line `line` drawn as separate lines (no trunk)."""
    probe = copy.copy(spec)
    probe.edges = [dataclasses.replace(e, trunk=False, fork=None) if e.line == line else e
                   for e in spec.edges]
    return probe


def step_moves(b: Build, violations):
    """Line-cross ticket 03, shape move: the edge sets whose lines are drawn again with the
    step-around shapes (layout_route VHVH / HVHV) as extra route candidates, for the F6 a
    straight piece along the crossed node's own row or column leaves (no gap to widen).
    Per spec line: the F6 owner edges the engine routes (layout_route.skippable; an author
    placement keeps its route and its try: value), and for a trunk every member, so the
    shared stem moves as one. All lines together first, then each spec line alone, then
    each F6 owner edge alone."""
    edges = {e.n: e for e in b.spec.edges}
    lines: Dict[int, set] = {}
    owners = set()
    for v in sorted(violations, key=lambda v: (v.owners, v.message)):
        if v.code != "F6":
            continue
        n = next((edge_of(o)[0] for o in v.owners if edge_of(o) is not None), None)
        e = edges.get(n)
        if e is None or not layout_route.skippable(e):
            continue
        members = {x.n for x in b.spec.edges if x.line == e.line} if (e.trunk or e.fork) else {n}
        if all(layout_route.skippable(edges[m]) for m in members):
            lines.setdefault(e.line, set()).update(members)
            owners.add(n)
    out = []
    if lines:
        out.append(tuple(sorted(set().union(*lines.values()))))
    if len(lines) > 1:
        out += [tuple(sorted(ns)) for _, ns in sorted(lines.items())]
    if len(out[0] if out else ()) > 1:
        out += [(m,) for m in sorted(owners)]      # each F6 line alone
    return list(dict.fromkeys(out))


PLACEMENT_FIELDS = ("shape", "bend_x", "bend_y", "label_at", "from_side", "to_side",
                    "from_offset", "to_offset")


def author_placement(e) -> List[str]:
    """The placement fields the author wrote on edge e (what layout_route.skippable reads)."""
    out = [f for f in PLACEMENT_FIELDS if getattr(e, f) is not None]
    if e.points:
        out.append("points")
    if e.step_at != "mid":
        out.append("step_at")
    return out


def unplaced(spec: Spec, src: str) -> Spec:
    """The spec with the placement fields of spec line `src` (every instance) dropped."""
    probe = copy.copy(spec)
    probe.edges = [dataclasses.replace(e, **{f: None for f in PLACEMENT_FIELDS}, points=None,
                                       step_at="mid") if e.src == src else e for e in spec.edges]
    return probe


MAX_LINE_OVER_MOVES = 4    # extra candidates for F6 after the hill-climb (line-cross ticket 02)
MAX_SHAPE_MOVES = 3        # step-around candidates after them (line-cross ticket 03)
MAX_AUTHOR_PROBES = 1      # hand-placed F6 lines probed without their placement (try: only)


def line_over_node_moves(best, source: str, scratch: Path, rule_guard: RuleGuard):
    """Line-cross tickets 02 and 03: moves for the F6 the hill-climb leaves on its winner.

    (b) channel widening: one candidate per gap a crossing piece runs through
    (channel_widenings), built with the winner's decisions and requirements plus the wider
    gap. It replaces the winner only on the same strict-improvement verdict as every other
    candidate (enabled and full verdicts, no more checks, admits), and only when its tier-0
    identities are a strict subset of the winner's (it removes an F6 and adds nothing) and
    its smallest text does not drop below the medium floor it was above.
    (a) trunk unbundling: a trunk line whose instance is an F6 owner is drawn once with its
    members as separate lines. Every trunk is the author's `trunk: true`, so the result is
    never adopted; when it removes F6 on the same verdict it is reported as a try: value.
    (c) shape move (ticket 03): the winner so far is built again with Decisions.steps naming
    the F6 lines (step_moves), so their route candidates include the step-around shapes
    that leave the source off the crossed node's row or column; adopted on the same test as
    (b). A hand-placed F6 line is drawn as written: one probe without its placement
    (unplaced) is reported as a try: value when it lowers F6 and the tier-0 count on a
    better verdict, naming any tier-0 violation it adds.
    Runs only when the winner has F6, so a run without F6 draws exactly as before.
    Returns (best, chosen requirement or None, warning lines)."""
    b, data = best[0], best[1]
    violations = rule_guard.check(b.spec, b.geom, data)
    if not violations or not any(v.code == "F6" for v in violations):
        return best, None, []
    score = rule_guard.verdict(b, data, best[3])
    full = rule_guard.verdict(b, data, best[3], enabled=False)
    if score is None or full is None:
        return best, None, []
    held = tier0_identities(violations)
    (actual, _, _, floor), _, _ = rule_guard.text(b.spec, data)

    def keeps_text(spec, cd):
        # A strict tier-0 subset is a strict tier-0 decrease, which already pays for a
        # below-target shrink (Glossary: Candidate); text above the floor stays above it.
        return not (actual >= floor and rule_guard.text(spec, cd)[0][0] < floor - 1e-9)

    def better(cb, cd, cp, then):
        s = rule_guard.verdict(cb, cd, cp)
        f = rule_guard.verdict(cb, cd, cp, enabled=False)
        after = rule_guard.check(cb.spec, cb.geom, cd)
        if s is None or f is None or after is None:
            return None
        ids = tier0_identities(after)
        # It must take an F6 away and add no tier-0 identity at all.
        if not (s < then[0] and f < then[1] and s.checks <= then[0].checks and ids < then[2]
                and any(code == "F6" for _, code, _ in then[2] - ids) and keeps_text(cb.spec, cd)):
            return None
        return s, f, ids, after

    count, chosen, lines = 0, None, []
    place = b.nb.place if b.nb.place != "none" else None
    then = (score, full, held)
    base = best         # every channel candidate is one change of the winner; the best one wins
    for key, req, stems in channel_widenings(b, violations, base[5]):
        if count >= MAX_LINE_OVER_MOVES:
            break
        count += 1
        extra = [r for r in base[5] if (r.axis, r.a, r.b) != key] + [req]
        decisions = dataclasses.replace(b.decisions, stems=tuple(sorted(set(b.decisions.stems) | set(stems))))
        try:
            cb = rule_guard.build(b.spec, extra, dict(base[6]), place, source,
                                  decisions=decisions, avoid_headers=b.avoid_headers)
        except M.LayoutError:
            continue
        cd, fixed = fixed_build(cb, scratch, rule_guard)
        cp = rule_guard.problems(cd)
        got = better(cb, cd, cp, then)
        if rule_guard.error is not None:
            return best, None, []
        if got is not None and rule_guard.admits(b, data, cb, cd, later=False):
            best, chosen, then = (cb, cd, fixed, cp, base[4], extra, dict(base[6])), req, got[:3]
    # (c) the shape move: the F6 lines drawn with the step-around shapes as candidates too,
    # on the winner's geometry; every candidate is one change of the winner so far
    b, data = best[0], best[1]
    violations = rule_guard.check(b.spec, b.geom, data) or []
    base = best
    for steps in step_moves(b, violations)[:MAX_SHAPE_MOVES]:
        decisions = dataclasses.replace(b.decisions, steps=tuple(sorted(set(b.decisions.steps) | set(steps))))
        if decisions == b.decisions:
            continue
        try:
            cb = rule_guard.build(b.spec, base[5], dict(base[6]), place, source,
                                  decisions=decisions, avoid_headers=b.avoid_headers)
        except M.LayoutError:
            continue
        cd, fixed = fixed_build(cb, scratch, rule_guard)
        cp = rule_guard.problems(cd)
        got = better(cb, cd, cp, then)
        if rule_guard.error is not None:
            return best, None, []
        if got is not None and rule_guard.admits(b, data, cb, cd, later=False):
            best, then = (cb, cd, fixed, cp, base[4], base[5], dict(base[6])), got[:3]
    # an F6 on a line the author placed: the same move on a probe with the placement
    # dropped; never adopted (the author's fields stay), reported as a try: value
    b, data = best[0], best[1]
    violations = rule_guard.check(b.spec, b.geom, data) or []
    tried_src = set()
    for v in sorted(violations, key=lambda v: (v.owners, v.message)):
        if v.code != "F6" or len(tried_src) >= MAX_AUTHOR_PROBES:
            continue
        n = next((edge_of(o)[0] for o in v.owners if edge_of(o) is not None), None)
        e = next((x for x in b.spec.edges if x.n == n), None)
        if e is None or layout_route.skippable(e) or e.src in tried_src:
            continue
        tried_src.add(e.src)
        fields = author_placement(e)
        probe = unplaced(b.spec, e.src)
        steps = tuple(x.n for x in probe.edges if x.src == e.src)
        try:
            cb = build(probe, best[5], dict(best[6]), place, source,
                       decisions=dataclasses.replace(b.decisions, steps=steps), avoid_headers=b.avoid_headers)
        except M.LayoutError:
            continue
        cd, _ = fixed_build(cb, scratch, rule_guard)
        cp = rule_guard.problems(cd)
        sc = rule_guard.verdict(cb, cd, cp)
        fc = rule_guard.verdict(cb, cd, cp, enabled=False)
        after = rule_guard.check(cb.spec, cb.geom, cd)
        if rule_guard.error is not None:
            return best, None, []
        if sc is None or fc is None or after is None:
            continue
        removed = sum(x.code == "F6" for x in violations) - sum(x.code == "F6" for x in after)
        # a hint, not an adoption: fewer F6 and fewer tier-0 violations on a better verdict;
        # any new tier-0 violation is named, so the author sees what the change costs
        if (removed > 0 and sc < then[0] and fc < then[1] and sc.checks <= then[0].checks
                and sc.tier_0_count < then[0].tier_0_count):
            added = sorted(tier0_identities(after) - then[2], key=str)
            cost = ("no new tier-0 violation" if not added else
                    "new " + ", ".join(f"{r} {c} ({M.owners_name(b.spec, sorted(o))})" for r, c, o in added))
            lines.append(f"warning: hand placement {M.entry_name(b.spec, e.line)} ({', '.join(fields)}) keeps "
                         f"R-flow F6; try: drop "
                         f"{' / '.join(f'`{f}`' for f in fields)} from {e.src} so selection can route it "
                         f"around the node (tried: F6 −{removed}, tier-0 {then[0].tier_0_count} → "
                         f"{sc.tier_0_count}, {cost})")
    b, data = best[0], best[1]
    violations = rule_guard.check(b.spec, b.geom, data) or []
    edges = {e.n: e for e in b.spec.edges}
    probed = set()
    for v in sorted(violations, key=lambda v: (v.owners, v.message)):
        if v.code != "F6" or count >= MAX_LINE_OVER_MOVES:
            continue
        n = next((edge_of(o)[0] for o in v.owners if edge_of(o) is not None), None)
        e = edges.get(n)
        if e is None or not (e.trunk or e.fork) or e.line in probed:
            continue
        members = [x for x in b.spec.edges if x.line == e.line]
        if len(members) < 2:
            continue
        probed.add(e.line)
        count += 1
        probe = unbundled(b.spec, e.line)
        try:
            # The probe's spec differs from the cached one: build it outside the cache.
            cb = build(probe, best[5], dict(best[6]), place, source,
                       decisions=b.decisions, avoid_headers=b.avoid_headers)
        except M.LayoutError:
            continue
        cd, _ = fixed_build(cb, scratch, rule_guard)
        cp = rule_guard.problems(cd)
        got = better(cb, cd, cp, then)
        if rule_guard.error is not None:
            return best, None, []
        if got is None:
            continue
        removed = sum(x.code == "F6" for x in violations) - sum(x.code == "F6" for x in got[3])
        if removed <= 0:
            continue
        key = "fork: bus" if e.fork else "trunk: true"
        lines.append(f"warning: author trunk {M.entry_name(b.spec, e.line)} ({key}) keeps R-flow F6; "
                     f"try: drop `{key}` "
                     f"from {e.src} so its {len(members)} lines are drawn separately "
                     f"(tried: F6 −{removed}, no new tier-0 violation, verdict better)")
    return best, chosen, lines


def select_drawing(default, source: str, scratch: Path, rule_guard: RuleGuard, original_spec=None,
                   _budget=None):
    """Bounded best-improvement hill-climb, retaining the complete default on failure."""
    b, data, _, probs, *_ = default
    if rule_guard.min_text_size is None:
        actual = drawn_text(b.spec, data)[0][0]
        if math.isfinite(actual):
            rule_guard.min_text_size = actual * MIN_TEXT_RETENTION
    first = rule_guard.check(b.spec, b.geom, data)
    score = rule_guard.verdict(b, data, probs)
    if first is None or score is None or rule_guard.error is not None:
        return default, ["selection: default kept (rule checker unavailable)"]
    first_score = score
    base_decisions = b.decisions
    shared = _budget if _budget is not None else {"count": 0, "index": 0}
    best, index, count = default, shared["index"], shared["count"]
    later = [k for k, group in enumerate(RULE_GROUPS) if k and group <= rule_guard.enabled_rules
             and any(v.rule in group for v in first)]
    if later:
        # A new group's greedy move can leave the previous groups' better drawing
        # unreachable. Keep that winner as the incumbent, sharing one fixed budget.
        earlier = frozenset().union(*RULE_GROUPS[:later[-1]]) & rule_guard.enabled_rules
        previous = RuleGuard(selection=True, build_cache=rule_guard.build_cache,
                             enabled_rules=earlier,
                             min_text_size=rule_guard.min_text_size)
        previous._checked = rule_guard._checked
        previous._problems = rule_guard._problems
        previous._text = rule_guard._text
        best, _ = select_drawing(default, source, scratch, previous, original_spec, shared)
        if previous.error is not None:
            rule_guard.error = previous.error
            return default, ["selection: default kept (rule checker unavailable)"]
        score = rule_guard.verdict(best[0], best[1], best[3])
        if score is None or rule_guard.error is not None:
            return default, ["selection: default kept (rule checker unavailable)"]
        index, count = shared["index"], shared["count"]
    if original_spec is not None and (probs or any(
            v.rule in rule_guard.enabled_rules or v.rule == "R-fit" for v in first)):
        # The original complete drawing remains the failure-safe incumbent. Reuse
        # its solves to compare feedback, fixed answers and font tries by Verdict
        # from the first render, without restoring an unfinished drawing.
        incumbent = None
        hard = [v for v in first if v.tier == 0]
        if hard and all(v.rule == "R-flow" and v.code == "F5" for v in hard):
            incumbent = best
        elif not hard:
            initial = rule_guard.build(original_spec, [], {}, None, source)
            initial_violations = rule_guard.check(initial.spec, initial.geom, initial.svg)
            if initial_violations is None:
                return default, ["selection: default kept (rule checker unavailable)"]
            initial_score = rule_guard.verdict(initial, initial.svg)
            if (not any(v.tier == 0 for v in initial_violations)
                    and initial_score is not None and initial_score.checks > score.checks):
                # A check-only replay already has a completed incumbent. An
                # unfinished first round must not replace that retention reference.
                # A clean first round still needs its own font retry budget.
                incumbent = best
        guarded = RuleGuard(selection=True, build_cache=rule_guard.build_cache,
                            enabled_rules=rule_guard.enabled_rules,
                            min_text_size=rule_guard.min_text_size, candidate_build=True,
                            incumbent=incumbent, ignore_codes=PRE_SELECTION_IGNORED)
        guarded._checked = rule_guard._checked
        guarded._problems = rule_guard._problems
        guarded._text = rule_guard._text
        result = render_readable(original_spec, source, scratch, rule_guard=guarded)
        if guarded.error is not None:
            rule_guard.error = guarded.error
            return default, ["selection: default kept (rule checker unavailable)"]
        candidate_score = rule_guard.verdict(result[0], result[1], result[3])
        if candidate_score is None or rule_guard.error is not None:
            return default, ["selection: default kept (rule checker unavailable)"]
        all_after = rule_guard.verdict(result[0], result[1], result[3], enabled=False)
        all_before = rule_guard.verdict(best[0], best[1], best[3], enabled=False)
        if all_after is None or all_before is None or rule_guard.error is not None:
            return default, ["selection: default kept (rule checker unavailable)"]
        if (candidate_score < score and candidate_score.checks <= score.checks
                and all_after < all_before
                and rule_guard.admits(best[0], best[1], result[0], result[1], later=False)):
            best, score = result, candidate_score
    budget = MAX_CANDIDATES[b.spec.mode]
    held_violations = rule_guard.check(best[0].spec, best[0].geom, best[1])
    if (count < budget and not best[3] and any(v.rule == "R-flow" and v.code == "F5"
                                             for v in held_violations)):
        # An unambiguous badge can require another gap even when geometric checks
        # pass. Compare one independent spacing Candidate with the completed default;
        # do not adopt a shrinking feedback intermediate inside candidate replay.
        extra = {(r.axis, r.a, r.b): copy.copy(r) for r in best[5]}
        skip = dict(best[6])
        if feedback(best[0], [], extra, skip):
            count += 1
            try:
                cb = rule_guard.build(best[0].spec, list(extra.values()), skip,
                                      best[0].nb.place if best[0].nb.place != "none" else None,
                                      source, decisions=best[0].decisions,
                                      avoid_headers=best[0].avoid_headers)
                cd, fixed = fixed_build(cb, scratch, rule_guard)
                cp = rule_guard.problems(cd)
                candidate_score = rule_guard.verdict(cb, cd, cp)
                all_after = rule_guard.verdict(cb, cd, cp, enabled=False)
                all_before = rule_guard.verdict(best[0], best[1], best[3], enabled=False)
                if (candidate_score is not None and all_after is not None and all_before is not None
                        and candidate_score < score and all_after < all_before
                        and candidate_score.checks <= score.checks
                        and rule_guard.admits(best[0], best[1], cb, cd, later=False)):
                    best = (cb, cd, fixed, cp, best[4] + 1, list(extra.values()), skip)
                    score, index = candidate_score, count
            except M.LayoutError:
                pass
            if rule_guard.error is not None:
                return default, ["selection: default kept (rule checker unavailable)"]
    tried = {base_decisions, best[0].decisions}
    drafts = {data}
    while count < budget:
        current = best[0]
        violations = rule_guard.check(current.spec, current.geom, best[1])
        movable = {e.n for e in current.spec.edges if layout_route.skippable(e)}
        wanted = {edge_of(o)[0] for v in violations if v.rule in rule_guard.enabled_rules
                  and v.rule != "R-rt"
                  for o in v.owners if edge_of(o) is not None and edge_of(o)[0] in movable}
        if wanted and getattr(current, "_alternative_edges", None) != wanted:
            # Collect only the implicated edges' distinct, later routing alternatives.
            # In particular, duplicate clean routes must not hide the next neighbour.
            with layout_text.font_context(current.spec.font_factor, current.spec.font_steps):
                alternatives = {}
                layout_route.draw(current.spec, current.geom, dict(current.decisions.skip),
                                  avoid_headers=current.avoid_headers, alternatives=alternatives,
                                  alternative_edges=wanted)
            current.routing_alternatives = alternatives
            current._alternative_edges = wanted
        round_best, round_score, round_index = best, score, index
        proposals = [(current, d) for d in neighbours(current, violations, rule_guard.enabled_rules,
                                                      problems=best[3])]
        for origin, decisions in proposals:
            if decisions in tried:
                continue
            tried.add(decisions)
            count += 1
            try:
                skip_only = dataclasses.replace(decisions, skip=origin.decisions.skip) == origin.decisions
                cb = (redraw_routes(origin, decisions, source) if skip_only else
                      rule_guard.build(origin.spec, best[5], dict(decisions.skip), decisions.place,
                                       source, avoid_headers=origin.avoid_headers, decisions=decisions))
            except M.LayoutError:
                if count >= budget:
                    break
                continue
            # Rule information precedes the drawing checks; prune a worse tier 0.
            tier = rule_guard.verdict(cb, cb.svg, [])
            if tier is None or rule_guard.error is not None:
                return default, ["selection: default kept (rule checker unavailable)"]
            # Clipping is unknown until drawing checks. An already clipped incumbent
            # may improve that critical part even if its rule-only tier 0 is worse.
            tier_worse = ((tier.tier_0_count, tier.tier_0_cost)
                          > (score.tier_0_count, score.tier_0_cost))
            if cb.svg not in drafts and (score.clipping or not tier_worse):
                drafts.add(cb.svg)
                cd, fixed = fixed_build(cb, scratch, rule_guard)
                cp = rule_guard.problems(cd)
                candidate_score = rule_guard.verdict(cb, cd, cp)
                all_before = rule_guard.verdict(current, best[1], best[3], enabled=False)
                all_after = rule_guard.verdict(cb, cd, cp, enabled=False)
                if rule_guard.error is not None:
                    return default, ["selection: default kept (rule checker unavailable)"]
                # The enabled group steers the search; other rules and checks still
                # protect the corpus. A changed draft must improve its full Verdict.
                if (candidate_score < round_score and all_after < all_before
                        and candidate_score.checks <= score.checks):
                    if rule_guard.admits(current, best[1], cb, cd, later=False):
                        round_best = (cb, cd, fixed, cp, best[4], best[5], dict(decisions.skip))
                        round_score, round_index = candidate_score, count
                    elif origin is current:
                        # A collinear gap is not a safe replacement for an overlap.
                        # Try one further route in the same budget without holding it.
                        gaps = [v for v in rule_guard.check(cb.spec, cb.geom, cd)
                                if v.rule == "R-flow" and v.code == "F2"]
                        wanted = {edge_of(o)[0] for v in gaps for o in v.owners
                                  if edge_of(o) is not None and edge_of(o)[0] in movable}
                        if wanted and rule_guard.text(cb.spec, cd)[0][0] >= (
                                rule_guard.text(current.spec, best[1])[0][0] * 0.99):
                            alternatives = {}
                            with layout_text.font_context(cb.spec.font_factor, cb.spec.font_steps):
                                layout_route.draw(cb.spec, cb.geom, dict(cb.decisions.skip),
                                                  avoid_headers=cb.avoid_headers,
                                                  alternatives=alternatives, alternative_edges=wanted)
                            cb.routing_alternatives = alternatives
                            proposals.extend((cb, d) for d in neighbours(
                                cb, gaps, rule_guard.enabled_rules))
            if count >= budget:
                break
        if round_best is best:
            break
        best, score, index = round_best, round_score, round_index
    if best[1] != default[1]:
        # Winner repairs start at its first render and preserve the complete Verdict.
        guarded = RuleGuard(selection=True, build_cache=rule_guard.build_cache,
                            enabled_rules=rule_guard.enabled_rules,
                            min_text_size=rule_guard.min_text_size)
        guarded._checked = rule_guard._checked
        guarded._problems = rule_guard._problems
        guarded._text = rule_guard._text
        result = render_readable(best[0].spec, source, scratch, rule_guard=guarded, chosen=best)
        if guarded.error is not None:
            rule_guard.error = guarded.error
            return default, ["selection: default kept (rule checker unavailable)"]
        result_score = rule_guard.verdict(result[0], result[1], result[3], enabled=False)
        best_score = rule_guard.verdict(best[0], best[1], best[3], enabled=False)
        if result_score is None or best_score is None or rule_guard.error is not None:
            return default, ["selection: default kept (rule checker unavailable)"]
        if (result_score < best_score and result_score.checks <= best_score.checks
                and rule_guard.admits(best[0], best[1], result[0], result[1])):
            best = result
    widened, trunk_tries = None, []
    if _budget is None:
        # Only the outermost selection, after its winner repair: the line-cross moves.
        best, widened, trunk_tries = line_over_node_moves(best, source, scratch, rule_guard)
        if rule_guard.error is not None:
            return default, ["selection: default kept (rule checker unavailable)"]
    if best[1] != default[1]:
        after = rule_guard.check(best[0].spec, best[0].geom, best[1])
        removed = Counter((v.rule, v.code) for v in first) - Counter((v.rule, v.code) for v in after)
        detail = ", ".join(f"{r} {c} ×{n}" for (r, c), n in sorted(removed.items())) or "none"
        changes = selection_changes(base_decisions, best[0].decisions, best[0].spec)
        if widened is not None:
            changes = "; ".join(filter(None, (changes, f"gap {var_name(best[0].spec, widened.a)} → "
                                                       f"{var_name(best[0].spec, widened.b)} ≥ "
                                                       f"{M.fmt_num(widened.d)} (F6 channel)")))
        changes = changes or "default decisions; verdict-selected rounds"
        final_score = rule_guard.verdict(best[0], best[1], best[3])
        if final_score is None or rule_guard.error is not None:
            return default, ["selection: default kept (rule checker unavailable)"]
        gains = []
        if final_score.clipping < first_score.clipping:
            gains.append(f"canvas clipping checks {first_score.clipping} → {final_score.clipping}")
        if final_score.tier_0_cost < first_score.tier_0_cost:
            gains.append(f"tier-0 cost {first_score.tier_0_cost:.6g} → {final_score.tier_0_cost:.6g}")
        if final_score.text_shortfall < first_score.text_shortfall:
            gains.append(f"R-fit shortfall {first_score.text_shortfall:.6g} → {final_score.text_shortfall:.6g}")
        lines = [f"selection: candidate {index} ({changes}); "
                 f"removed {detail}" + (f"; {'; '.join(gains)}" if gains else "")
                 + f"; evaluated {count}/{budget} candidates"]
    else:
        after = first
        lines = [f"selection: default kept; evaluated {count}/{budget} candidates"]
    shared.update(count=count, index=index)
    return best, lines + hard_placement_warnings(best[0], after) + trunk_tries


def draw_final(spec: Spec, source: str, scratch: Path, no_check: bool = False):
    """The drawing main() writes for `spec`: the default build with its feedback rounds, a
    guarded repair when the check still has problems, then rule-checked selection
    (draw_selected); the same again with its columns split when that is narrower and no
    worse (compact_tracks); the AZ gaps and the room of its feedback rounds it does not need
    taken back (shrink_feedback); then center-in-box. A spec with one-sided lines that could
    bend once is drawn that way too, and that drawing kept when it is no worse (fewer_bends).
    Returns (result, selection lines, rule guard); result as render_readable's."""
    chosen = _draw_final(spec, source, scratch, no_check)
    return chosen if no_check else fewer_bends(spec, chosen, source, scratch)


ONE_BEND_BUILDS = 4    # drawings fewer_bends may spend on one spec: all its sets at once, then set by set


def bend_counts(data: bytes) -> Dict[int, int]:
    """Corners of each edge's drawn connector(s), by Edge.n."""
    import rules
    d = rules.Drawn.parse(data)
    out = {}
    for n, pids in d.edge_paths.items():
        k = 0
        for pid in pids:
            pts = d.points(pid)
            for a, c, e in zip(pts, pts[1:], pts[2:]):
                k += abs((c[0] - a[0]) * (e[1] - c[1]) - (c[1] - a[1]) * (e[0] - c[0])) > 1e-6
        out[n] = k
    return out


def fewer_bends(spec: Spec, chosen, source: str, scratch: Path):
    """The chosen drawing of `spec` (_draw_final's triple), or the same spec drawn with its
    one-sided lines bent once (layout_route rule 0, Spec.one_bend) when that drawing is no
    worse as a whole.

    The router swaps such a line after its own tests, which see that line only. What the
    swap does elsewhere — a `points` branch that ended on the old line, another line's
    label on the new piece, a crossing that now reads as a junction, a third line across
    the gap of two others, a header band — shows in the finished drawing, so the decision
    is made there: the spec goes through the whole of _draw_final again with the lines
    named, and that drawing replaces the chosen one only when it has fewer bends on the
    named lines and no line with more, a canvas no larger on either side, text no smaller
    (sizes above the target count as the target), no more check problems in all or of any
    one kind, no more rule violations, no worse complete verdict, no new tier-0 violation
    identity, no more solve warnings, refused or missed shapes or labels on their line, no
    line end off what it was on and no badge newly unclear (placement_lost), no warning
    of a new kind on any line and no line newly through a box (redraw_lost).

    All the sets that change together (layout_route.one_bend_groups) are tried at once;
    when that drawing is refused and there is more than one set, they are tried one after
    the other, each on top of those kept. At most ONE_BEND_BUILDS drawings, in the order
    of the spec's lines: deterministic. A spec with no such line costs one topology pass,
    one whose lines the router's own tests all refuse on the chosen geometry one routing pass.
    Not tried at all for a spec that places something by coordinates (coordinate_placed:
    `raw`, `points`, a `step_at` / `label_at` point, `xy`): such a thing stays where the
    spec put it while the swap moves the line it was placed against (a branch joined to
    it, a badge beside it, a junction dot on it), and neither the check nor the rules
    relate the two; the `bends:` line says so. A set whose lines the router already drew
    with one bend is left out (nothing to gain, nothing reported).
    Returns _draw_final's triple, a `bends:` line added to the selection."""
    groups = layout_route.one_bend_groups(spec)
    if not groups:
        return chosen
    placed = coordinate_placed(spec)
    if placed:
        result, selection, rule_guard = chosen
        return result, selection + [f"bends: not tried, the spec places {', '.join(placed)} by coordinates"], rule_guard
    # a line the router already drew with one bend (its two-bend shape was not clean there,
    # and its fallback is the one-bend line) has nothing to gain and is not reported
    try:
        base_bends = bend_counts(chosen[0][1])
    except Exception:  # noqa: BLE001 — unreadable draft: keep the drawing as chosen
        return chosen
    groups = [g for g in groups if any(base_bends.get(n, 0) > 1 for n in g)]
    if not groups:
        return chosen
    target = drawn_text(chosen[0][0].spec, chosen[0][1])[0][2]

    def hard(vs):
        return {(v.rule, v.code, frozenset(v.owners)) for v in vs if v.tier == 0}

    def judge(cand, cur, named):
        """None when `cand` may replace `cur`, else why not."""
        (cb, cd, _, cp, *_), _, guard = cand
        (b, data, _, probs, *_), _, rule_guard = cur
        try:
            new_bends, old_bends = bend_counts(cd), bend_counts(data)
        except Exception:  # noqa: BLE001 — unreadable drafts: keep the drawing as chosen
            return "the drafts could not be compared"
        if any(new_bends.get(n, 0) > k for n, k in old_bends.items()):
            return "a line bends more often"
        if sum(new_bends.get(n, 0) for n in named) >= sum(old_bends.get(n, 0) for n in named):
            return "no one-bend line there is clean"
        if cb.geom.canvas_w > b.geom.canvas_w + 1e-9 or cb.geom.canvas_h > b.geom.canvas_h + 1e-9:
            return "its canvas is larger"
        new_size, old_size = drawn_text(cb.spec, cd)[0][0], drawn_text(b.spec, data)[0][0]
        if min(new_size, target) < min(old_size, target) - 1e-9:
            return "its text is smaller"
        if problem_count(cp) > problem_count(probs) or Counter(p.iss.kind for p in cp) - Counter(
                p.iss.kind for p in probs):
            return "it has more check problems"
        if bool(slide_problem(cb.spec, cd)) > bool(slide_problem(b.spec, data)):
            return "it is too small on its slide"
        if shape_misses(cb) > shape_misses(b) or sum(REFUSED in w for w in cb.warnings) > sum(
                REFUSED in w for w in b.warnings):
            return "more lines miss their shape"
        if len(labels_on_line(cb)) > len(labels_on_line(b)):
            return "a label lands on its line"
        if len(cb.geom.warnings) > len(b.geom.warnings):
            return "it has more solve warnings"
        lost = placement_lost(b, data, cb, cd) or redraw_lost(b, data, cb, cd)
        if lost:
            return lost
        before = rule_guard.verdict(b, data, probs, enabled=False)
        after = guard.verdict(cb, cd, cp, enabled=False)
        old, new = rule_guard.check(b.spec, b.geom, data), guard.check(cb.spec, cb.geom, cd)
        if before is None or after is None or old is None or new is None:
            return "the rule checker did not run"
        if after > before:
            return f"it scores worse ({tuple(before)} → {tuple(after)})"
        if len(new) > len(old) or Counter(v.rule for v in new) - Counter(v.rule for v in old):
            return "it has more rule violations"
        if hard(new) - hard(old):
            return "it adds a tier-0 violation"
        return None

    def draw(named):
        try:
            return _draw_final(dataclasses.replace(spec, one_bend=frozenset(named)), source, scratch, False)
        except M.LayoutError:
            return None

    def attempt(named, cur):
        cand = draw(named)
        return cand, ("the spec does not solve that way" if cand is None else judge(cand, cur, named))

    everything = [n for g in groups for n in g]
    # the router's own tests on the chosen drawing's geometry (one routing pass): when
    # they pass no line there, the spec is not drawn again
    b0 = chosen[0][0]
    kw = {k: v for k, v in (("avoid_headers", b0.avoid_headers), ("stems", b0.decisions.stems),
                            ("steps", b0.decisions.steps)) if v}
    with layout_text.font_context(b0.spec.font_factor, b0.spec.font_steps):
        els, _ = layout_route.draw(dataclasses.replace(b0.spec, one_bend=frozenset(everything)), b0.geom,
                                   dict(b0.decisions.skip), **kw)

    def corners(elements):
        return {e.owner: len(str(e.attrs.get("points", "")).split()) for e in elements
                if e.kind in ("line", "polyline") and e.owner in {M.edge_eid(n) for n in everything}}
    if corners(els) == corners(b0.elements):
        result, selection, rule_guard = chosen
        names = ", ".join(_where_edge(spec, n) for n in everything)
        return result, selection + [f"bends: {names} not drawn with one bend, no one-bend line there is clean"], rule_guard
    budget = ONE_BEND_BUILDS - 1
    best, why = attempt(everything, chosen)
    kept = everything if why is None else []
    if why is not None and len(groups) > 1:
        best = None
        for g in groups:
            if budget <= 0 or sorted(kept + g) == sorted(everything):
                break
            budget -= 1
            cand, w = attempt(kept + g, best or chosen)
            if w is None:
                best, kept = cand, kept + g
    if not kept:
        result, selection, rule_guard = chosen
        names = ", ".join(_where_edge(spec, n) for n in everything)
        return result, selection + [f"bends: {names} not drawn with one bend, {why}"], rule_guard
    result, selection, rule_guard = best
    old_bends, new_bends = bend_counts(chosen[0][1]), bend_counts(result[1])
    took = [n for n in kept if new_bends.get(n, 0) < old_bends.get(n, 0)]
    line = (f"bends: {', '.join(_where_edge(spec, n) for n in took)} drawn with one bend, into the free end's "
            f"facing side (the drawing is no worse than with two; give both sides, `shape` or `bend_x` / "
            f"`bend_y` to hold the two-bend shape)")
    return result, selection + [line], rule_guard


def _where_edge(spec: Spec, n: int) -> str:
    """edges[i] a OP b of Edge.n, as the router names a line."""
    return layout_route._where(next(e for e in spec.edges if e.n == n))


def _draw_final(spec: Spec, source: str, scratch: Path, no_check: bool = False):
    """draw_final without fewer_bends: the spec as given (Spec.one_bend included)."""
    result, selection, rule_guard = draw_selected(spec, source, scratch, no_check)
    if not no_check:
        result, selection, rule_guard = compact_tracks(spec, (result, selection, rule_guard), source, scratch)
        result, line = shrink_feedback(result, source, scratch, rule_guard)
        if line:
            selection.extend(line.split("\n"))
    result, line = center_in_box(result, source, scratch, rule_guard, no_check)
    if line:
        selection.append(line)
    return result, selection, rule_guard


SHRINK_BUILDS = 24     # redraws shrink_feedback may spend on one drawing's feedback room
AZ_BUILDS = 8          # … and on its AZ gaps
NO_GAIN = object()     # shrink_feedback: a redraw refused because its canvas is no smaller


def shrink_feedback(result, source: str, scratch: Path, rule_guard: RuleGuard):
    """The chosen drawing again without the room it turned out not to need, of two kinds.

    AZ gaps (documents). Two stacked AZ boxes with a node of their VPC on a row between
    them start az_gap apart. With a node standing in the gap (a load balancer between its
    targets) that stays. A node beside the boxes, on a column they do not cover, may need
    less: only a line, its label or its badge can want the room. Each such pair
    (geom.az_gaps, less those with a node icon drawn in the gap: az_candidates), top to
    bottom, is drawn with the sibling gap instead; when that redraw is refused, values
    between are tried in WIDEN steps (bisection) and the smallest value the bisection
    finds no worse stays (the checks are not monotonic in the gap, so a smaller value it
    never tried may pass too). A pair whose sibling-gap redraw is no smaller does not hold
    the canvas and is left.

    Feedback room. A round widens a gap for a problem, a later round or the selection may
    fix the same problem another way (or the widening may never have got the line its
    shape), and the gap stays wide. Each requirement in `used` is left out in turn, then
    each one left is narrowed in WIDEN steps (bisection).

    Every redraw keeps the same skips, note place and decisions. It replaces the drawing
    only when its canvas is smaller on one side and no larger on the other, its text no
    smaller (sizes above the target count as the target), and it has no more check
    problems, rule violations, solve warnings, refused or missed shapes or labels on their
    line, no line end off what it was on and no badge newly unclear (placement_lost), no
    worse complete verdict and no new tier-0 violation identity. A redraw for height alone
    (an AZ gap, or the feedback room of a document whose text meets its target) must also
    have no new warning of any kind on any line and no line newly through a box
    (redraw_lost), and is not tried at all for a spec that places something by coordinates
    (coordinate_placed: `raw`, `points`, a `step_at` / `label_at` point, `xy`), which
    says so in a line; the feedback room of a drawing with its text under the target is
    judged as before, where a line may trade one warning for another to get larger text.

    The AZ gaps are tried for every document. The feedback room is tried on both axes for
    a drawing whose text is under its target or that is too small on its slide (there a
    smaller canvas is larger text), and on y only for a document whose text meets its
    target (its width sets its text, so only height is left to gain). A slide at its
    target is left as drawn: there the redraws would buy only area. At most AZ_BUILDS
    redraws for the AZ gaps and SHRINK_BUILDS for the feedback room, in the order of the
    drawing's AZ pairs and of `used`: deterministic.
    Returns (result, the lines for the selection report joined by a newline, or None)."""
    b, data, fixed, probs, rnd, used, skipped = result
    used = list(used)
    mc = b.spec.const
    document = mc.name == "document"
    az = az_candidates(b) if document else []
    (actual, _, target, _) = drawn_text(b.spec, data)[0]
    short = actual < target - 1e-9 or bool(slide_problem(b.spec, data))
    if not short and not document:
        return result, None
    placed = coordinate_placed(b.spec) if document else []
    lines = []
    if placed and az:
        lines.append(f"az gap: not tried, the spec places {', '.join(placed)} by coordinates")
    elif placed and not short and any(r.axis == "y" for r in used):
        lines.append(f"feedback: room on y not taken back, the spec places {', '.join(placed)} by coordinates")
    if placed:
        az = []

    def tried(r):
        return short or (r.axis == "y" and not placed)

    if not az and not any(tried(r) for r in used):
        return result, ("\n".join(lines) or None)
    place = b.nb.place if b.nb.place != "none" else None
    budget = 0

    def hard(vs):
        return {(v.rule, v.code, frozenset(v.owners)) for v in vs if v.tier == 0}

    def attempt(reqs, decisions=None):
        """The result drawn from `reqs` (and `decisions`, else the current ones) when it may
        replace the current one; NO_GAIN when its canvas is no smaller; else None."""
        nonlocal budget
        budget -= 1
        cur, cur_data, _, cur_probs, *_ = result
        try:
            with layout_text.font_context(cur.spec.font_factor, cur.spec.font_steps):
                cb = build(cur.spec, reqs, dict(skipped), place, source, avoid_headers=cur.avoid_headers,
                           decisions=decisions or cur.decisions)
        except M.LayoutError:
            return None
        w0, h0, w1, h1 = cur.geom.canvas_w, cur.geom.canvas_h, cb.geom.canvas_w, cb.geom.canvas_h
        if w1 > w0 + 1e-9 or h1 > h0 + 1e-9:
            return None
        if w1 > w0 - 1 and h1 > h0 - 1:
            return NO_GAIN
        if shape_misses(cb) > shape_misses(cur) or sum(REFUSED in w for w in cb.warnings) > sum(
                REFUSED in w for w in cur.warnings) or len(labels_on_line(cb)) > len(labels_on_line(cur)) \
                or len(cb.geom.warnings) > len(cur.geom.warnings):
            return None
        with layout_text.font_context(cur.spec.font_factor, cur.spec.font_steps):
            cd, cfixed = fixed_build(cb, scratch, rule_guard)
            cprobs = rule_guard.problems(cd)
            if problem_count(cprobs) > problem_count(cur_probs) or placement_lost(cur, cur_data, cb, cd):
                return None
            if (decisions is not None or not short) and redraw_lost(cur, cur_data, cb, cd):
                return None          # a redraw for height alone: nothing may get worse for it
            new_size, old_size = drawn_text(cb.spec, cd)[0][0], drawn_text(cur.spec, cur_data)[0][0]
            if min(new_size, target) < min(old_size, target) - 1e-9:
                return None
            before = rule_guard.verdict(cur, cur_data, cur_probs, enabled=False)
            after = rule_guard.verdict(cb, cd, cprobs, enabled=False)
            old = rule_guard.check(cur.spec, cur.geom, cur_data)
            new = rule_guard.check(cb.spec, cb.geom, cd)
        if before is None or after is None or old is None or new is None:
            return None
        if after > before or len(new) > len(old) or hard(new) - hard(old):
            return None
        return (cb, cd, cfixed, cprobs, rnd, list(reqs), skipped)

    def size():
        g = result[0].geom
        return f"{M.fmt_num(g.canvas_w)}×{M.fmt_num(g.canvas_h)}"

    # ---- AZ gaps ----------------------------------------------------------------------
    budget, start, took = AZ_BUILDS, size(), []
    steps = math.ceil((mc.az_gap - mc.sibling_gap) / WIDEN)     # step k: sibling gap + k × WIDEN
    def drawn(pair):
        groups = result[0].geom.groups
        return M.fmt_num(groups[pair[1]].rect.y0 - groups[pair[0]].rect.y1)

    for pair in az:
        lo, hi = -1, steps                 # lo fails (or is untried), hi holds: the full gap
        was = drawn(pair)
        while hi - lo > 1 and budget > 0:
            mid = 0 if lo < 0 else (lo + hi) // 2
            cur = result[0].decisions
            gaps = tuple(sorted([g for g in cur.az_gap if g[:2] != pair]
                                + [(*pair, float(mc.sibling_gap + mid * WIDEN))]))
            trial = attempt(used, dataclasses.replace(cur, az_gap=gaps))
            if trial is NO_GAIN and mid == 0:
                break                      # the pair does not hold the canvas
            if trial is None or trial is NO_GAIN:
                lo = mid
            else:
                result, hi = trial, mid
        if hi < steps:
            took.append(f"{pair[0]} | {pair[1]} {was} → {drawn(pair)}")
    if took:
        lines.append(f"az gap: room between stacked AZ boxes taken back where the drawing holds without it "
                     f"({', '.join(took)}; {start} → {size()})")

    # ---- feedback room ----------------------------------------------------------------
    budget, start = SHRINK_BUILDS, size()
    dropped = narrowed = 0
    i = 0
    while i < len(used) and budget > 0:
        trial = attempt(used[:i] + used[i + 1:]) if tried(used[i]) else None
        if trial is None or trial is NO_GAIN:
            i += 1
        else:
            result, used, dropped = trial, used[:i] + used[i + 1:], dropped + 1
    for i in range(len(used)):
        if not tried(used[i]):
            continue
        lo, hi = 0, math.ceil(used[i].d / WIDEN)       # WIDEN steps: lo fails (or is 0), hi holds
        shrunk = False
        while hi - lo > 1 and budget > 0:
            mid = (lo + hi) // 2
            reqs = used[:i] + [dataclasses.replace(used[i], d=float(mid * WIDEN))] + used[i + 1:]
            trial = attempt(reqs)
            if trial is None or trial is NO_GAIN:
                lo = mid
            else:
                result, used, hi, shrunk = trial, reqs, mid, True
        narrowed += shrunk
    if dropped or narrowed:
        parts = ([f"{dropped} dropped"] if dropped else []) + ([f"{narrowed} narrowed"] if narrowed else [])
        lines.append(f"feedback: room added for check problems taken back where the drawing holds without it "
                     f"({', '.join(parts)}; {start} → {size()})")
    return result, ("\n".join(lines) or None)


ON_LINE = "sits on its line over a background"     # layout_route's warning: a label with no room beside its line
COMPACT_MIN = 16       # px narrower a column-split drawing must be to replace the one it came from
COMPACT_LIFTS = 3      # redraws spent narrowing the room given back to a label the split pushed onto its line


# layout_route's warnings for badges it could not place clear (each follows the line's locator)
BADGE_WARNINGS = (": no clear spot for badge ", ": no piece of the line holds its ", ": step_at puts badges ")


def badge_warnings(b: Build) -> set:
    """(line, kind) of each badge the router placed where it is not clear."""
    return {(w[:w.index(k)], k) for w in b.warnings for k in BADGE_WARNINGS if k in w}


def attached_ends(b: Build, data: bytes) -> set:
    """(edge, 0 tail | 1 head) of each line end drawn on what the spec attaches it to: a
    node's footprint, or a box's border within the check's reach. The rules look at
    arrowheads only (F4) and the check passes an end on any node (LOOSE END), so a redraw
    that moves a node from under a hand-placed end shows in neither."""
    import rules
    d = rules.Drawn.parse(data)
    out = set()
    for e in b.spec.edges:
        for pid in d.edge_paths.get(e.n, ()):
            pts = d.points(pid)
            for k, pt, target, kind in ((0, pts[0], e.a, e.a_kind), (1, pts[-1], e.b, e.b_kind)):
                if kind == "node":
                    hit = rules.CL.end_icon(pt, d.feet)
                    on = hit is not None and d.icon_node.get(id(hit)) == target
                else:
                    r = d.group_rect.get(target)
                    on = r is not None and rules._border_dist(pt, r) <= rules.CL.END_REACH
                if on:
                    out.add((e.n, k))
    return out


def placement_lost(b: Build, data: bytes, cb: Build, cd: bytes) -> Optional[str]:
    """Why a narrower redraw `cb` of `b` may not replace it for what neither the check nor
    the rules see, or None: a line end no longer on the node / box it was drawn on, or a
    badge the router could not place clear that it could before. Per line."""
    try:
        if attached_ends(b, data) - attached_ends(cb, cd):
            return "a line end comes off what it was drawn on"
    except Exception:  # noqa: BLE001 — unreadable drafts: keep the drawing as chosen
        return "the line ends could not be compared"
    if badge_warnings(cb) - badge_warnings(b):
        return "a badge lands where it is not clear"
    return None


def az_candidates(b: Build) -> List[Tuple[str, str]]:
    """The stacked AZ pairs of `b` whose gap shrink_feedback may take back, top to bottom:
    the open pairs of the solve (geom.az_gaps) still above the sibling gap, less those
    with a node icon drawn in the gap. Two columns may solve to one x, so a node on
    another column than the AZ boxes can still stand between them: the drawing decides."""
    g = b.geom
    out = []
    for (a, z), d in g.az_gaps:
        if d <= b.spec.const.sibling_gap + 1e-9 or a not in g.groups or z not in g.groups:
            continue
        ra, rz = g.groups[a].rect, g.groups[z].rect
        x0, x1 = min(ra.x0, rz.x0), max(ra.x1, rz.x1)
        if not any(n.icon.x0 < x1 and n.icon.x1 > x0 and n.icon.y0 < rz.y0 and n.icon.y1 > ra.y1
                   for n in g.nodes.values()):
            out.append((a, z))
    return out


def warning_kinds(b: Build) -> set:
    """(what it is about, kind) of each warning of the build: the text before the first
    ": " (a line as the router names it, "note", …) and the rest with its numbers blanked,
    so the same complaint at other coordinates is the same kind."""
    out = set()
    for w in b.warnings:
        where, sep, rest = w.partition(": ")
        if not sep:
            where, rest = "", w
        out.add((where, re.sub(r"-?\d+(?:\.\d+)?", "#", rest)))
    return out


CROSS_MIN = 1.0        # px of a line inside a box (1px in from its border) that count as through it


def boxes_crossed(data: bytes) -> set:
    """(edge, group) for each box a line of the edge runs through: more than CROSS_MIN px
    of it inside the box, 1px in from the border. The boxes its ends lie in are there in
    every drawing of the spec, so two drawings are compared as they are."""
    import rules
    d = rules.Drawn.parse(data)
    out = set()
    for n in d.edge_paths:
        for s in d.edge_segs(n):
            for gid, r in d.group_rect.items():
                if rules._inside_len(s["p"], s["q"], (r[0] + 1, r[1] + 1, r[2] - 1, r[3] - 1)) > CROSS_MIN:
                    out.add((n, gid))
    return out


def redraw_lost(b: Build, data: bytes, cb: Build, cd: bytes) -> Optional[str]:
    """Why a redraw `cb` of the same spec with less room may not replace `b` for what the
    check, the rules and placement_lost do not see, or None: a warning of a kind `b` does
    not have on that line (a label pushed off the side it was asked on, …), or a line
    through a box it did not run through. Both look at what the solver and the router
    drew; a spec that places something by coordinates gets no such redraw (coordinate_placed)."""
    if warning_kinds(cb) - warning_kinds(b):
        return "a new warning"
    try:
        if boxes_crossed(cd) - boxes_crossed(data):
            return "a line runs through a box it did not"
    except Exception:  # noqa: BLE001 — unreadable drafts: keep the drawing as chosen
        return "the drafts could not be compared"
    return None


def coordinate_placed(spec: Spec) -> List[str]:
    """The keys by which `spec` places something by coordinates rather than leaving it to
    the solver and the router: `raw`, an edge's `points`, a `step_at` / `label_at` point,
    a node's `xy`. Such a thing stays where the spec put it (or follows an expression)
    while a redraw moves what it was placed against, and neither the check nor the rules
    relate the two. So a redraw for height alone is not tried for such a spec."""
    out = []
    if spec.raw:
        out.append("raw")
    if any(e.points for e in spec.edges):
        out.append("points")
    if any(isinstance(e.step_at, M.Place) for e in spec.edges):
        out.append("step_at")
    if any(isinstance(e.label_at, M.Place) for e in spec.edges):
        out.append("label_at")
    if any(n.xy is not None for n in spec.nodes.values()):
        out.append("xy")
    return out


def labels_on_line(b: Build) -> List[str]:
    """The lines whose label the router put on the line itself for want of room beside it."""
    return sorted(w.split(": label ", 1)[0] for w in b.warnings if ON_LINE in w)


def _label_columns(spec: Spec, where: str) -> Optional[Tuple[str, str]]:
    """The two columns a line (as a route warning names it: "edges[3] a -> b") runs between,
    in column order; None when its ends are not two nodes on different columns."""
    place = spec.col_index()
    for e in spec.edges:
        if layout_route._where(e) != where:
            continue
        a, b = spec.nodes.get(e.a), spec.nodes.get(e.b)
        if a is None or b is None or a.xy is not None or b.xy is not None or not a.col or not b.col \
                or a.col2 or b.col2 or place[a.col] == place[b.col]:
            return None
        return (a.col, b.col) if place[a.col] < place[b.col] else (b.col, a.col)
    return None


def compact_tracks(spec: Spec, chosen, source: str, scratch: Path):
    """The chosen drawing of `spec` (draw_selected's triple), or the same spec drawn with
    its columns split (layout_split) when that is no worse and at least COMPACT_MIN px
    narrower: a column is one x for every row, so a box on columns another row needs wider
    apart is drawn wider than its content; split, each such box gets its own x there.

    The split spec goes through the whole of draw_selected again (its own feedback rounds
    and selection). It replaces the chosen drawing only when its canvas is narrower and no
    taller, its text no smaller (sizes above the target count as the target), it has no more
    check problems, no worse complete verdict,
    no new tier-0 violation identity, no more refused or missed line shapes, no more
    labels pushed onto their line (labels_on_line), no line end off the node or box it was
    on and no badge newly placed where it is not clear (placement_lost; neither the check
    nor the rules see those). When all that fails is a label the narrower gap pushed onto its line, the two
    columns that line runs between get their unsplit distance back (Spec.col_gaps), and up
    to COMPACT_LIFTS further redraws look for a smaller distance that still clears it.
    A spec with nothing to split, or one a single x solve shows no narrower split, costs
    one x solve. Returns draw_selected's triple, a `compact:` line added to the selection."""
    import layout_split
    result, selection, rule_guard = chosen
    split, aliases = layout_split.split_tracks(spec)
    if not aliases:
        return chosen
    b, data, _, probs, *_ = result
    try:
        with layout_text.font_context(spec.font_factor, spec.font_steps):
            reqs = layout_route.plan(spec)
            wide = max(layout_solve._solve_x(layout_solve._Model(spec), reqs)[0].values())
            narrow = max(layout_solve._solve_x(layout_solve._Model(split), layout_route.plan(split))[0].values())
    except M.LayoutError:
        return chosen
    if narrow > wide - COMPACT_MIN:
        return chosen
    cols = ", ".join(dict.fromkeys(aliases.values()))

    def judge(cand):
        """None when the candidate may replace the chosen drawing, else why not."""
        (cb, cd, _, cp, *_), _, guard = cand
        if cb.geom.canvas_w > b.geom.canvas_w - COMPACT_MIN:
            return "it is not narrower"
        if cb.geom.canvas_h > b.geom.canvas_h + 1e-9:
            return "it is taller"
        # text above the target is not a gain (auto scale only grows it to make up for the
        # shrink of a canvas wider than the column): compare what counts, up to the target
        (new_size, _, target, _), (old_size, *_) = drawn_text(cb.spec, cd)[0], drawn_text(b.spec, data)[0]
        if min(new_size, target) < min(old_size, target) - 1e-9:
            return "its text is smaller"
        if problem_count(cp) > problem_count(probs):
            return "it has more check problems"
        if shape_misses(cb) > shape_misses(b) or sum(REFUSED in w for w in cb.warnings) > sum(
                REFUSED in w for w in b.warnings):
            return "more lines miss their shape"
        if len(labels_on_line(cb)) > len(labels_on_line(b)):
            return "a label lands on its line"
        lost = placement_lost(b, data, cb, cd)
        if lost:
            return lost
        before = rule_guard.verdict(b, data, probs, enabled=False)
        after = guard.verdict(cb, cd, cp, enabled=False)
        old, new = rule_guard.check(b.spec, b.geom, data), guard.check(cb.spec, cb.geom, cd)
        if before is None or after is None or old is None or new is None:
            return "the rule checker did not run"
        if after > before:
            return f"it scores worse ({tuple(before)} → {tuple(after)})"
        if tier0_identities(new) - tier0_identities(old):
            return "it adds a tier-0 violation"
        return None

    def draw(sp):
        try:
            return draw_selected(sp, source, scratch, False)
        except M.LayoutError:
            return None

    cand = draw(split)
    why = "the split spec does not solve" if cand is None else judge(cand)
    if why == "a label lands on its line":
        # give the columns under each such label their unsplit distance back, then narrow it
        cb = cand[0][0]
        lifts = {}
        for where in set(labels_on_line(cb)) - set(labels_on_line(b)):
            pair = _label_columns(cb.spec, where)
            if pair is None:
                lifts = {}
                break
            a, c = pair
            full = b.geom.cols[aliases.get(c, c)] - b.geom.cols[aliases.get(a, a)]
            lifts[pair] = (cb.geom.cols[c] - cb.geom.cols[a], full)
        if lifts and all(full > now for now, full in lifts.values()):
            def lifted(share):
                gaps = tuple((a, c, math.ceil(now + share * (full - now))) for (a, c), (now, full) in sorted(lifts.items()))
                return draw(dataclasses.replace(split, col_gaps=gaps))
            best = lifted(1.0)
            if best is not None and judge(best) is None:
                lo, hi = 0.0, 1.0
                for _ in range(COMPACT_LIFTS):
                    mid = (lo + hi) / 2
                    trial = lifted(mid)
                    if trial is not None and judge(trial) is None:
                        best, hi = trial, mid
                    else:
                        lo = mid
                cand, why = best, None
    if why:
        return result, selection + [f"compact: columns {cols} not split, {why}"], rule_guard
    cres, csel, cguard = cand
    line = (f"compact: columns {cols} split, each box on them at its own x "
            f"({M.fmt_num(b.geom.canvas_w)} → {M.fmt_num(cres[0].geom.canvas_w)} wide; `shared: true` on a column "
            f"keeps it on one x)")
    return cres, csel + [line], cguard


def draw_selected(spec: Spec, source: str, scratch: Path, no_check: bool = False):
    """The default build of `spec` with its feedback rounds, a guarded repair when the check
    still has problems, then rule-checked selection. Returns (result, selection lines, rule
    guard); result as render_readable's."""
    rule_guard = RuleGuard()
    default_guard = RuleGuard(protect=False, build_cache={}, ignore_codes=PRE_SELECTION_IGNORED)
    rule_guard.build_cache = default_guard.build_cache
    default = render_readable(spec, source, scratch, no_check, default_guard)
    actual = drawn_text(default[0].spec, default[1])[0][0]
    if math.isfinite(actual):
        rule_guard.min_text_size = actual * MIN_TEXT_RETENTION
    rule_guard._checked = default_guard._checked
    rule_guard._problems = default_guard._problems
    if default_guard.error is not None:
        rule_guard.error = default_guard.error
    result = default
    # A completed default already used the feedback/text-scale budgets.
    # Only unresolved check problems warrant further guarded repairs.
    if not no_check and default[3]:
        candidate = render_readable(default[0].spec, source, scratch, False,
                                    rule_guard, default)
        db, dd, _, dp, *_ = default
        cb, cd, _, cp, *_ = candidate
        before = rule_guard.check(db.spec, db.geom, dd)
        after = rule_guard.check(cb.spec, cb.geom, cd)
        if before is None or after is None:
            if len(cp) <= len(dp) and rule_guard.admits(db, dd, cb, cd):
                result = candidate
        else:
            improves = (len(after) < len(before) or
                        (len(after) == len(before) and len(cp) < len(dp)))
            try:
                import rules
                old_score = rules.score(before, dp, db.geom, db.spec, shape_misses(db))
                new_score = rules.score(after, cp, cb.geom, cb.spec, shape_misses(cb))
            except Exception as error:  # noqa: BLE001 — keep the chosen draft
                rule_guard.failed(error)
            else:
                if (improves and len(cp) <= len(dp)
                        and not rule_guard.adds(Counter(v.rule for v in before),
                                               Counter(v.rule for v in after))
                        and new_score < old_score and rule_guard.admits(db, dd, cb, cd)):
                    result = candidate
    if no_check:
        selection = ["selection: default kept (--no-check)"]
    else:
        rule_guard.selection = True
        result, selection = select_drawing(result, source, scratch, rule_guard, spec)
    return result, selection, rule_guard


def center_in_box(result, source: str, scratch: Path, rule_guard: RuleGuard, no_check: bool = False):
    """The chosen drawing again with its boxes' spare width / height split evenly around
    their content (Decisions.center, layout_solve._center_content), from the same
    requirements, skips, note place and decisions. Kept unless its canvas is larger, its
    text is smaller, its complete verdict (every rule, the checks, text size, shape misses,
    area) is worse, or it adds a tier-0 violation identity (rule, code, owners) — even one
    that comes with fewer violations in all: then the drawing stays as chosen and the
    returned line says why. --no-check skips only the check and the rule verdict: the
    canvas and text size are still compared, on the unfixed drafts. Returns (result, a line
    for the selection report or None)."""
    b, data, fixed, probs, rnd, used, skipped = result
    if b.decisions.center or not b.geom.center_possible:
        return result, None
    decisions = dataclasses.replace(b.decisions, center=True)
    place = b.nb.place if b.nb.place != "none" else None
    try:
        with layout_text.font_context(b.spec.font_factor, b.spec.font_steps):
            cb = build(b.spec, used, dict(skipped), place, source, avoid_headers=b.avoid_headers,
                       decisions=decisions)
    except M.LayoutError:
        return result, None
    if not cb.geom.centered:
        return result, None
    boxes = len({g for _, gs, _ in cb.geom.center_moves for g in gs})

    def smaller_text(new: bytes) -> bool:
        return drawn_text(cb.spec, new)[0][0] < drawn_text(b.spec, data)[0][0] - 1e-9

    why = None
    if cb.geom.canvas_w > b.geom.canvas_w + 1e-9 or cb.geom.canvas_h > b.geom.canvas_h + 1e-9:
        why = "the centered redraw needs a larger canvas"
    elif no_check:
        if smaller_text(cb.svg):
            why = "the centered redraw has smaller text"
        else:
            return ((cb, cb.svg, 0, [], rnd, used, skipped),
                    f"center-in-box: {boxes} box(es) centered (unjudged, --no-check)")
    if why:
        return result, f"center-in-box: not applied, {why}"
    with layout_text.font_context(b.spec.font_factor, b.spec.font_steps):
        cd, cfixed = fixed_build(cb, scratch, rule_guard)
        cprobs = rule_guard.problems(cd)
        before = rule_guard.verdict(b, data, probs, enabled=False)
        after = rule_guard.verdict(cb, cd, cprobs, enabled=False)
        old_viol = rule_guard.check(b.spec, b.geom, data)
        new_viol = rule_guard.check(cb.spec, cb.geom, cd)
        if before is None or after is None or old_viol is None or new_viol is None:
            why = "the rule checker did not run"
        elif after > before:
            why = f"the centered redraw scores worse ({tuple(before)} → {tuple(after)})"
        else:
            def hard(vs):
                return {(v.rule, v.code, frozenset(v.owners)) for v in vs if v.tier == 0}
            added = hard(new_viol) - hard(old_viol)
            if added:
                names = ", ".join(sorted(f"{c or r} {' '.join(sorted(o))}" for r, c, o in added))
                why = f"the centered redraw adds a tier-0 violation ({names})"
            elif not rule_guard.admits(b, data, cb, cd):
                why = "the centered redraw adds a tier-0 violation or smaller text"
            elif smaller_text(cd):
                why = "the centered redraw has smaller text"
    if why:
        return result, f"center-in-box: not applied, {why}"
    return (cb, cd, cfixed, cprobs, rnd, used, skipped), f"center-in-box: {boxes} box(es) centered"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("spec", type=Path, help="<name>.layout.yaml (or .json)")
    ap.add_argument("-o", "--out", type=Path, help="draft to write (default <spec dir>/<name>.draft.svg)")
    ap.add_argument("--mode", choices=K.MODES_ORDER, help="override the spec's mode")
    t = ap.add_mutually_exclusive_group()
    t.add_argument("--title", dest="title", action="store_true", default=None,
                   help="slide with a title band (450pt high for the drawing)")
    t.add_argument("--no-title", dest="title", action="store_false", help="slide without one (504pt high)")
    ap.add_argument("--explain", action="store_true", help="print which constraints set each track")
    ap.add_argument("--no-check", action="store_true", help="skip the in-process check and its feedback rounds")
    a = ap.parse_args(argv)

    try:
        spec = layout_spec.load(a.spec, mode=a.mode, title=a.title)
        # The expanded spec retains the override, so read only the original mode to
        # distinguish a document converted with --mode slide from a slide-authored spec.
        document_on_slide = (a.mode == "slide" and
                             layout_spec._read(a.spec)[0].get("mode", "document") == "document")
    except M.LayoutError as e:
        print("\n".join(e.problems))
        print(NEXT["N1"])
        print(f"{len(e.problems)} problem{'s' if len(e.problems) != 1 else ''} in the spec")
        return 1
    loaded = copy.deepcopy(spec)       # as loaded, for hints that draw a spec change again
    out = a.out or a.spec.resolve().parent / f"{spec.name}.draft.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    source = str(a.spec)

    try:
        with tempfile.TemporaryDirectory() as tmp:
            result, selection, rule_guard = draw_final(spec, source, Path(tmp) / "round.svg", a.no_check)
            b, data, fixed, _, rnd, used, skipped = result
    except M.LayoutError as e:
        print("\n".join(e.problems))
        print(NEXT["N1"])
        print(f"{len(e.problems)} problem{'s' if len(e.problems) != 1 else ''}")
        return 1
    spec = b.spec
    out.write_bytes(data)
    probs, hints = ([], []) if a.no_check else problems_of(data, hints=True)[0::2]
    sp = slide_problem(spec, data, b.nb)
    n = len(probs) + (1 if sp else 0)
    global HINT_SOURCE, HINT_DRAWN
    HINT_SOURCE, HINT_DRAWN = (loaded, source), result
    try:
        report = summary(spec, b, out, data, None if a.no_check else rule_guard)
    finally:
        HINT_SOURCE = HINT_DRAWN = None
    for line in report:
        print(line)
    for line in selection:
        print(line)
    if rnd:
        print(f"check: {rnd} feedback round{'s' if rnd != 1 else ''} ("
              + ", ".join(f"{named_tokens(spec, r.why[len('feedback: '):])}: {var_name(spec, r.a)} → "
                          f"{var_name(spec, r.b)} "
                          f"≥ {M.fmt_num(r.d)}" for r in used)
              + (f"; next routing candidate for {', '.join(f'{M.edge_name(spec, k)} ×{v}' for k, v in skipped.items())}"
                 if skipped else "")
              + (f"; avoid header bands for {', '.join(M.edge_name(spec, k) for k in sorted(b.avoid_headers))}"
                 if b.avoid_headers else "") + ")")
    if fixed:
        print(f"check: {fixed} fixed-answer repair{'s' if fixed != 1 else ''} applied (check_layout --fix)")
    if a.explain:
        print("explain:")
        for line in b.geom.explain:
            print(f"  {named_tokens(spec, line)}")
        for line in imposed_lines(b):
            print(line)
    if a.no_check:
        print("check skipped (--no-check)")
        return 0
    hint_of = {id(iss): h for iss, h in hints}
    for p in probs:
        print(named_check(spec, p.iss.msg))
        h = hint_of.get(id(p.iss))
        if h is not None and h.text:
            print(f"  fix: {named_check(spec, h.text)}")
        if p.owners:
            print(f"  spec: {', '.join(spec_item(spec, o) for o in p.owners)}")
        tip = spec_fix(spec, b.geom, p)
        if tip:
            print(f"  try: {tip}")
    if sp:
        print(sp)
        if not a.explain:              # the evidence: what set each track on the axis that overflows
            pre = ("x col",) if "too wide" in sp else ("y row", "y flow")
            for line in b.geom.explain:
                if line.startswith(pre):
                    print(f"  {named_tokens(spec, line)}")
    verdict = rule_lines(spec, b.geom, data, rule_guard)
    for line in verdict:
        print(line)
    # What the drawing tells and what to do next: read from the spec and the values above,
    # after the draft is written, so no line here can change a drawing.
    told, missing, story = story_lines(spec)
    for line in told:
        print(line)
    print(next_action(spec, len(probs), sp, verdict, rule_guard.text(spec, data)[:2], missing, story,
                      document_on_slide))
    n += len(missing)                  # a request item not drawn is a problem: never `Layout OK`
    print(result_line(n, verdict, document_on_slide and not document_request(spec)))
    if n:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
