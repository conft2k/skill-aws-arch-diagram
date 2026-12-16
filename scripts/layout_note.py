"""The note of a layout-engine draft (W4): place, size, elements and pane requirements.

    block(spec, geom, place=None, width=None) -> NoteBlock

The contract (call order, the note's rect per place, the pane Requirements, NoteBlock.below())
is in layout_model.py's docstring, sections 1 and 4; the numbers are layout_const's note
block (QR 169-183, DG "The note — one place per diagram" and "Step legend").

Places (DESIGN 4.7):
  panel  documents: a box below the drawing, one row per step (badge, bold hop, description
         column 16 right of the widest hop), or one summary row, or label rows; descriptions
         wrap within the column and add rows to the panel.
  pane   a box left of the AWS Cloud, steps only, descriptions wrapped under each hop; the
         Cloud starts 24 right of it and what sits left of the Cloud goes below it.
  lines  slides: plain 10px lines below the drawing at the Cloud's left edge, step items
         flowed in a row (20 from a text end to the next badge), ≤ 3 lines. Overflowing
         notes use the full footer width, wrapping words onto text lines LINES_TEXT_PITCH apart.
  none   no note.
Auto rule: a document with steps gets a pane when its drawing is taller than 0.7 × its
width, or when top-level items sit left of the AWS Cloud and the pane fits above them
without pushing them (the space is free: bedrock-dx, nlb-mtls) — and, where the pane moves
the Cloud right, only while the canvas stays within the width at which the text meets the
document target (width alone sets a document's text size) — otherwise a panel; a slide with steps gets a pane when pane + drawing fit the
slide width, otherwise lines; a slide never gets a panel. A pane whose coupling would push
what sits under it down by more than 40 px is widened to 320 first, then given up for the
panel / lines (with a warning).

Text widths that must agree with the examples use text_width (0.55 em Latin): the panel
description column, the slide line flow and the pane wrapping (every example's hand-wrapped
pane lines come out with the same line count only at 0.55 em; 0.6 em breaks two of them).
Pure: reads spec and geom, mutates neither.
"""
from __future__ import annotations

import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout_const as K  # noqa: E402
import layout_model as M  # noqa: E402
from layout_model import Box, Element, Geometry, NoteBlock, Requirement, Spec, TextLine  # noqa: E402

OWNER = M.NOTE_EID
Z = K.Z_NOTE
PLACES = ("auto", "panel", "pane", "lines")
PANE_MAX_PUSH = 40        # DESIGN 4.7: a pane pushing what sits under it down by more than this is widened / dropped
SIZE = K.TEXT_NOTE.size   # every note text is TEXT_NOTE.size (10 px)


# =======================================================================================
# Public entry point

def block(spec: Spec, geom: Geometry, place: Optional[str] = None, width: Optional[float] = None,
          *, wrap_text: bool = True) -> NoteBlock:
    """The note for this geom. wrap_text=False retains the drawing's feedback evaluation."""
    note = spec.note
    if note is None or not (note.steps or note.summary or note.rows):
        return NoteBlock("none")
    warns: List[str] = []
    want = place or note.place or "auto"
    if want not in PLACES and want != "none":
        warns.append(f"{note.src}: unknown place {want!r}, using auto")
        want = "auto"
    if want == "none":
        return NoteBlock("none")
    slide = spec.mode == "slide"
    cloud = _cloud(spec, geom)
    fixed_w = width if width is not None else note.width

    if want == "panel" and slide:
        warns.append(f"{note.src}: a slide never gets a bottom panel (DG \"The note\"); using plain lines")
        want = "lines"
    if want == "lines" and not slide:
        warns.append(f"{note.src}: plain lines are for slides; using the bottom panel")
        want = "panel"
    if want == "pane":
        why = _pane_unfit(spec, cloud)
        if why:
            warns.append(f"{note.src}: {why}; using the {'plain lines' if slide else 'bottom panel'}")
            want = "lines" if slide else "panel"

    if want == "auto":
        want, w, msg = _auto(spec, geom, cloud, fixed_w)
        if msg:
            warns.append(msg)
    else:
        w = None

    if want == "pane":
        nb = _pane(spec, geom, cloud, w if w is not None else pane_width(spec, geom, cloud, fixed_w))
    elif want == "panel":
        nb = _panel(spec, geom, wrap_text=wrap_text)
    else:
        nb = _lines(spec, geom, cloud, wrap_text=wrap_text)
    nb.warnings = warns + nb.warnings
    return nb


# =======================================================================================
# Auto rule

def _auto(spec: Spec, geom: Geometry, cloud: Optional[Box], fixed_w: Optional[float]):
    """(place, pane width or None, warning or None) by DESIGN 4.7."""
    note, slide = spec.note, spec.mode == "slide"
    other = "lines" if slide else "panel"
    if not note.steps or _pane_unfit(spec, cloud):
        return other, None, None
    d = geom.drawing
    w = pane_width(spec, geom, cloud, fixed_w)
    if slide:
        h = pane_height(_legend(note), w)
        fit_w = K.PANE_X + w + K.PANE_GAP + d.w + spec.const.canvas_margin
        fit_h = cloud.y0 + h + spec.const.canvas_margin
        max_w, max_h = K.slide_max(bool(spec.title), SIZE)       # where the note's text is still ≥ 10pt
        if fit_w > max_w or fit_h > max_h:
            return other, None, None
    elif not d.h > K.PANE_RATIO * d.w and not _pane_free(spec, geom, cloud, w):
        return other, None, None
    # pane coupling: widen before giving up when it pushes what sits under the pane too far
    tries = [w] + ([K.PANE_W_WIDE] if fixed_w is None and w < K.PANE_W_WIDE else [])
    push = None
    for tw in tries:
        if not slide and _pane_costs_text(spec, geom, cloud, tw):
            return other, None, None            # a wider pane costs more: no later candidate fits
        push = pane_push(spec, geom, cloud, tw)
        if push <= PANE_MAX_PUSH:
            return "pane", tw, None
    return other, None, (f"{note.src}: the legend pane would push what sits under it {push:.0f}px down "
                         f"(> {PANE_MAX_PUSH}); using the {'plain lines' if slide else 'bottom panel'}")


def _pane_costs_text(spec: Spec, geom: Geometry, cloud: Box, w: float) -> bool:
    """A document is read in a DOCUMENT_COLUMN_PX column, so width alone sets its text size:
    a pane that moves the AWS Cloud right and takes the canvas past the column, and past the
    width where the drawing's smallest text still meets the target, makes the text smaller
    than the bottom panel would. A pane in room that is there already (the Cloud stays) costs
    nothing, and neither does one whose canvas stays within the column (nothing shrinks)."""
    widen = K.PANE_X + w + K.PANE_GAP - cloud.x0
    if widen <= 0:
        return False
    canvas = geom.drawing.x1 + spec.const.canvas_margin + widen
    if canvas <= K.DOCUMENT_COLUMN_PX:
        return False
    return canvas > K.DOCUMENT_COLUMN_PX * smallest_text(spec) / K.DOCUMENT_TARGET_PX


def smallest_text(spec: Spec) -> float:
    """The smallest text the drawing will hold, in px as drawn now (what R-fit measures): the
    engine's own smallest style under the active font context, and every raw <text> at its
    declared or inherited font-size (16 without one), scaled as layout.scale_raw_text does."""
    import layout_text
    sizes = [v.size for v in vars(K).values() if isinstance(v, K.TextStyle)]

    def walk(el, font):
        tag = el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else None
        if tag is None or (el.get("display") or "").strip().lower() == "none" \
                or (el.get("visibility") or "").strip().lower() in ("hidden", "collapse"):
            return
        declared = (el.get("font-size") or "").strip()
        if re.fullmatch(r"[0-9.]+", declared) and declared.count(".") <= 1 and declared != ".":
            font = float(declared)
        if tag == "text":
            if font and "".join(el.itertext()).strip():
                sizes.append(layout_text.font_size(font, spec.font_factor, spec.font_steps))
            return
        for ch in el:
            walk(ch, font)

    for r in spec.raw:
        try:
            root = ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{r.svg}</svg>')
        except ET.ParseError:
            continue                    # the loader reports a fragment that does not parse
        walk(root, 16.0)
    return float(min(sizes))


def _pane_free(spec: Spec, geom: Geometry, cloud: Box, w: float) -> bool:
    """A document's pane costs nothing when top-level items sit left of the AWS Cloud and the
    pane fits above them as they are (no push): the space is there already (ex bedrock-dx,
    drawing 1040 high < 0.7 × 1498 wide; nlb-mtls 764 vs 763 — both drafts use a pane)."""
    nodes, groups = _left_items(spec, geom, cloud)
    return bool(nodes or groups) and pane_push(spec, geom, cloud, w) <= 0


def _pane_unfit(spec: Spec, cloud: Optional[Box]) -> Optional[str]:
    if cloud is None:
        return "a legend pane needs an AWS Cloud group to sit beside"
    if not spec.note.steps:
        return "only step rows go in the legend pane"
    return None


def _cloud(spec: Spec, geom: Geometry) -> Optional[Box]:
    cid = spec.cloud_id()
    return geom.groups[cid].rect if cid is not None and cid in geom.groups else None


# =======================================================================================
# Text helpers

def wrap(text: str, width: float, size: float = SIZE) -> List[str]:
    """Greedy word wrap to `width` px (text_width; Hangul words are space separated too).

    A "\\n" in the text forces a break. A single word wider than `width` gets a line of its
    own (the caller warns)."""
    out: List[str] = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split():
            cand = f"{cur} {word}" if cur else word
            if not cur or M.text_width(cand, size) <= width:
                cur = cand
            else:
                out.append(cur)
                cur = word
        out.append(cur)
    return [s for s in out if s] or [""]


def _wrap_hard(text: str, width: float) -> List[str]:
    """wrap(), and a word wider than `width` split over lines too (a summary or a flow
    heading never runs past its box)."""
    out: List[str] = []
    for line in wrap(text, width):
        while M.text_width(line, SIZE) > width and len(line) > 1:
            k = next((k for k in range(1, len(line)) if M.text_width(line[:k + 1], SIZE) > width), len(line) - 1)
            out.append(line[:k])
            line = line[k:]
        out.append(line)
    return out


def _wrap_if_needed(text: str, width: float) -> List[str]:
    """Keep fitting text byte-for-byte; wrap only overflow or explicit line breaks."""
    return [text] if "\n" not in text and M.text_width(text, SIZE) <= width else wrap(text, width)


def _t(s: str, x: float, y: float, style: K.TextStyle, anchor: str = "start") -> Element:
    return M.el_text(TextLine(s, x, y, style.size, style.fill, style.weight, anchor), z=Z, owner=OWNER)


def _badge(cx: float, cy: float, n: int) -> List[Element]:
    return M.el_badge(cx, cy, n, z=Z, owner=OWNER)


def _rect(box: Box) -> Element:
    return M.el_rect(box, fill=K.NOTE_FILL, stroke=K.NOTE_STROKE, width=K.NOTE_STROKE_W, z=Z, owner=OWNER)


# =======================================================================================
# Bottom panel (documents)

def panel_height(rows: int) -> float:
    return K.PANEL_FIRST + K.PANEL_PITCH * (rows - 1) + K.PANEL_LAST


def _panel_kind(note) -> Tuple[str, List[str]]:
    """The one row kind a panel shows (steps > rows > summary) and warnings for the rest."""
    kinds = [k for k, v in (("steps", note.steps), ("rows", note.rows), ("summary", note.summary)) if v]
    if kinds[0] == "steps" and "summary" in kinds:
        kinds.remove("summary")         # the step legend's first line, not a row kind of its own
    warns = []
    if len(kinds) > 1:
        warns.append(f"{note.src}: a note shows one row kind (DG \"Bottom note panel\"); "
                     f"showing {kinds[0]}, dropping {', '.join(kinds[1:])}")
    return kinds[0], warns


def _panel(spec: Spec, geom: Geometry, *, wrap_text: bool = True) -> NoteBlock:
    note = spec.note
    kind, warns = _panel_kind(note)
    x0, y0 = K.PANEL_X, geom.drawing.y1 + K.PANEL_GAP
    w = geom.canvas_w - 2 * K.PANEL_X
    right = x0 + w - (K.PANEL_ROW_X - K.PANEL_X)

    def text_lines(text, room):
        return _wrap_if_needed(text, room) if wrap_text else [text]

    heads = {}      # row index → "summary" | "flow": a text row without a badge
    if kind == "steps":
        col = K.PANEL_HOP_X + max(M.text_width(hop, SIZE) for hop, _ in note.steps) + K.PANEL_DESC_GAP
        rows = [(hop, text_lines(desc, right - col) if desc else [])
                for hop, desc in note.steps]
        if note.summary or note.flows:
            rows, steps = [], rows
            def head_lines(text):
                return _wrap_hard(text, right - K.PANEL_ROW_X) if wrap_text else [text]

            if note.summary:
                heads[0] = "summary"
                rows.append(("", head_lines(note.summary)))
            for i, r in enumerate(steps):
                for _, name in (f for f in note.flows if f[0] == i):
                    heads[len(rows)] = "flow"
                    rows.append(("", head_lines(name)))
                rows.append(r)
    elif kind == "rows":
        col = K.PANEL_ROW_X + max(M.text_width(lab, SIZE) for lab, _ in note.rows) + K.PANEL_DESC_GAP
        rows = [(lab, text_lines(text, right - col) if text else [])
                for lab, text in note.rows]
    else:
        col = K.PANEL_ROW_X
        rows = [("", text_lines(note.summary, right - col))]
    n = sum(max(1, len(lines)) for _, lines in rows)
    h = panel_height(n)
    rect = Box.xywh(x0, y0, w, h)
    els = [_rect(rect)]
    row = 0
    step = 0
    for i, (label, lines) in enumerate(rows):
        b = y0 + K.PANEL_FIRST + K.PANEL_PITCH * row
        if i in heads:
            # the summary line (note text) or a flow heading (bold), from the panel's row edge
            for k, text in enumerate(lines):
                els.append(_t(text, K.PANEL_ROW_X, b + K.PANEL_PITCH * k,
                              K.TEXT_HOP if heads[i] == "flow" else K.TEXT_NOTE))
            for text in lines:
                end = K.PANEL_ROW_X + M.text_width(text, SIZE)
                if end > right:
                    warns.append(f"{note.src}: {heads[i]} {text[:24]!r}… runs {end - right:.0f}px "
                                 f"past the bottom panel; shorten it")
            row += max(1, len(lines))
            continue
        i, step = step, step + 1
        if kind == "steps":
            els += _badge(K.PANEL_BADGE_CX, b - K.BADGE_TEXT_DY, i + 1)
        if kind != "summary":
            label_x = K.PANEL_HOP_X if kind == "steps" else K.PANEL_ROW_X
            els.append(_t(label, label_x, b, K.TEXT_HOP))
            end = label_x + M.text_width(label, SIZE)
            if end > right:
                warns.append(f"{note.src}: {kind[:-1]} {i + 1} label runs {end - right:.0f}px "
                             f"past the bottom panel; shorten it")
        for k, text in enumerate(lines):
            els.append(_t(text, col, b + K.PANEL_PITCH * k, K.TEXT_NOTE))
            end = col + M.text_width(text, SIZE)
            if end > right:
                warns.append(f"{note.src}: {kind[:-1] if kind != 'summary' else kind} {i + 1}: "
                             f"{text!r} runs {end - right:.0f}px past the bottom panel; shorten it")
        row += max(1, len(lines))
    return NoteBlock("panel", w=w, h=h, rect=rect, elements=els, warnings=warns)


# =======================================================================================
# Left legend pane

def _left_items(spec: Spec, geom: Geometry, cloud: Box):
    """Top-level nodes and groups entirely left of the AWS Cloud (what goes under the pane)."""
    cid = spec.cloud_id()
    nodes = [nid for nid, n in spec.nodes.items()
             if n.parent is None and n.on is None and nid in geom.nodes
             and geom.nodes[nid].footprint().x1 <= cloud.x0]
    groups = [gid for gid, g in spec.groups.items()
              if g.parent is None and not g.overlay and gid != cid and gid in geom.groups
              and geom.groups[gid].rect.x1 <= cloud.x0]
    return nodes, groups


def _base_width(steps) -> float:
    """300, or 320 when a description would run past four lines at 300 (QR 182)."""
    for _, desc in steps:
        if desc and len(wrap(desc, K.PANE_W - K.PANE_WRAP_INSET)) > K.PANE_WIDE_LINES:
            return K.PANE_W_WIDE
    return K.PANE_W


def pane_width(spec: Spec, geom: Geometry, cloud: Box, fixed: Optional[float] = None) -> float:
    """The pane width: fixed, else max(300 / 320, the left column below it).

    The left column is the room left of the Cloud when something sits there (an on-premises
    group plus a Direct Connect column): the pane takes Cloud.x − 24 − 16 of it, so the Cloud
    doesn't move and no empty column opens beside the pane (ex bedrock-dx 496 − 40 = 456)."""
    if fixed is not None:
        return float(fixed)
    w = _base_width(spec.note.steps)
    nodes, groups = _left_items(spec, geom, cloud)
    if nodes or groups:
        w = max(w, math.floor(cloud.x0 - K.PANE_GAP - K.PANE_X))
    return float(w)


class _Legend(list):
    """A note's step rows, with what the pane draws around them: `heads` {step index:
    [(text, bold)]}, the text blocks above that step's row (the summary, a flow heading)."""
    heads: dict = {}


def _legend(note) -> list:
    """note.steps for the pane functions; a _Legend when a summary or flow headings go with them."""
    if not (note.summary or note.flows) or not note.steps:
        return note.steps
    out = _Legend(note.steps)
    out.heads = {}
    if note.summary:
        out.heads.setdefault(0, []).append((note.summary, False))
    for i, name in note.flows:
        out.heads.setdefault(min(i, len(note.steps) - 1), []).append((name, True))
    return out


def _pane_layout(steps, w: float, y0: float):
    """[(badge cy, hop baseline, [(line, baseline)])], last baseline, wrap warnings. A
    _Legend's head blocks come back as its `drawn`: [(line, baseline, bold)], from the
    badges' left edge, the pane's inset wide on both sides."""
    out, warns = [], []
    room = w - K.PANE_WRAP_INSET
    hop_b = y0 + K.PANE_FIRST_CY + K.BADGE_TEXT_DY
    last = hop_b
    heads = getattr(steps, "heads", {})
    drawn = []
    head_x = K.PANE_BADGE_CX - K.BADGE_R
    for i, (hop, desc) in enumerate(steps):
        if i:
            hop_b = last + K.PANE_NEXT_HOP
        for text, bold in heads.get(i, ()):
            for k, s in enumerate(_wrap_hard(text, w - 2 * head_x)):
                drawn.append((s, hop_b + K.PANE_DESC_PITCH * k, bold))
            hop_b = drawn[-1][1] + K.PANE_NEXT_HOP
        lines = wrap(desc, room) if desc else []
        if M.text_width(hop, SIZE) > room:
            warns.append(f"step {i + 1} hop is {M.text_width(hop, SIZE) - room:.0f}px wider than the pane text column")
        for s in lines:
            if M.text_width(s, SIZE) > room:
                warns.append(f"step {i + 1}: {s!r} does not fit the pane text column ({room:.0f}px)")
        placed = [(s, hop_b + K.PANE_DESC_DY + K.PANE_DESC_PITCH * k) for k, s in enumerate(lines)]
        last = placed[-1][1] if placed else hop_b
        out.append((hop_b - K.BADGE_TEXT_DY, hop_b, placed))
    if heads:
        steps.drawn = drawn
    return out, last, warns


def pane_height(steps, w: float) -> float:
    _, last, _ = _pane_layout(steps, w, 0.0)
    return last + K.PANE_END


def pane_requirements(spec: Spec, geom: Geometry, cloud: Box, w: float, h: float) -> List[Requirement]:
    """The coupling (layout_model section 4): Cloud right of the pane, what is left of it below."""
    cid = spec.cloud_id()
    cl, ct = f"group:{cid}.L", f"group:{cid}.T"
    reqs = [Requirement("x", "origin", cl, K.PANE_X + w + K.PANE_GAP, "Cloud starts 24 right of the legend pane", OWNER)]
    nodes, groups = _left_items(spec, geom, cloud)
    # Pin the client to the pane's center when it alone sits under a 300/320 pane (a column
    # of top-level nodes, no group); a pane as wide as the left column leaves it where it is.
    wide = w > _base_width(spec.note.steps)
    if nodes and not groups and not wide and len({spec.nodes[n].col for n in nodes}) == 1:
        cx = K.PANE_X + w / 2
        for nid in nodes:
            reqs.append(Requirement("x", "origin", f"node:{nid}", cx, "client centered under the legend pane", OWNER))
            reqs.append(Requirement("x", f"node:{nid}", "origin", -cx, "client centered under the legend pane", OWNER))
    half = spec.S / 2
    for nid in nodes:
        reqs.append(Requirement("y", ct, f"node:{nid}", h + K.PANE_CLIENT_GAP + half,
                                "node under the legend pane: icon ≥ 16 below it", OWNER))
    for gid in groups:
        reqs.append(Requirement("y", ct, f"group:{gid}.T", h + K.PANE_OUTER_GAP,
                                "group under the legend pane: top ≥ 24 below it", OWNER))
    return reqs


def _value(var: str, geom: Geometry, axis: str) -> float:
    if var == "origin":
        return 0.0
    kind, ref = var.split(":", 1)
    if kind == "node":
        n = geom.nodes[ref]
        return n.cx if axis == "x" else n.cy
    gid, edge = ref.rsplit(".", 1)
    return geom.groups[gid].rect.get({"L": "x0", "R": "x1", "T": "y0", "B": "y1"}[edge])


def pane_push(spec: Spec, geom: Geometry, cloud: Box, w: float) -> float:
    """How far (px) the pane's y coupling would push what sits under it, on this geom."""
    h = pane_height(_legend(spec.note), w)
    push = 0.0
    for r in pane_requirements(spec, geom, cloud, w, h):
        if r.axis == "y":
            push = max(push, r.d - (_value(r.b, geom, "y") - _value(r.a, geom, "y")))
    return push


def _pane(spec: Spec, geom: Geometry, cloud: Box, w: float) -> NoteBlock:
    note = spec.note
    warns = []
    if note.rows:
        warns.append(f"{note.src}: only step rows go in the legend pane; dropping rows")
    y0 = cloud.y0
    legend = _legend(note)
    rows, last, wrap_warns = _pane_layout(legend, w, y0)
    warns += [f"{note.src}: {m}" for m in wrap_warns]
    h = last + K.PANE_END - y0
    rect = Box.xywh(K.PANE_X, y0, w, h)
    els = [_rect(rect)]
    for text, b, bold in getattr(legend, "drawn", ()):
        els.append(_t(text, K.PANE_BADGE_CX - K.BADGE_R, b, K.TEXT_HOP if bold else K.TEXT_NOTE))
    for i, ((hop, _), (cy, hop_b, lines)) in enumerate(zip(note.steps, rows)):
        els += _badge(K.PANE_BADGE_CX, cy, i + 1)
        els.append(_t(hop, K.PANE_HOP_X, hop_b, K.TEXT_HOP))
        els += [_t(s, K.PANE_HOP_X, b, K.TEXT_NOTE) for s, b in lines]
    reqs = pane_requirements(spec, geom, cloud, w, h)
    return NoteBlock("pane", w=w, h=h, rect=rect, elements=els, requirements=reqs, warnings=warns)


# =======================================================================================
# Slide plain lines

def _line_items(note) -> Tuple[List[str], List[str]]:
    """(step item texts, text-only lines). A slide item is one plain text: the hop, then the
    description's few words (QR 165-167: no bold hop on slides)."""
    items = [f"{hop} {desc}".strip() if desc else hop for hop, desc in note.steps]
    plain = ([note.summary] if note.summary and not note.steps else []) \
        + [f"{lab} {text}".strip() for lab, text in note.rows]
    return items, plain


def _line_heads(note) -> Tuple[List[str], dict]:
    """What goes with a slide's step items: (the summary as the first line, {item index:
    flow heading}). Both empty without steps."""
    if not note.steps:
        return [], {}
    return ([note.summary] if note.summary else []), {min(i, len(note.steps) - 1): name for i, name in note.flows}


def _lines_height(els: List[Element], last_b: float, bottom: float, lead: bool = False) -> float:
    """Fit badge ink inside the footer, reusing its spare top space before growing it."""
    # A badge extends below its digit's baseline by r - BADGE_TEXT_DY, which can
    # exceed the text's bottom allowance. Reuse the empty space above the legend
    # before growing the canvas: slides already at 10pt must not shrink their text
    # just to exchange unused top space for the missing bottom of a circle.
    text_end = last_b + K.LINES_END
    badges = [e for e in els if e.kind == "circle"]
    if badges and lead:             # a summary line above the badges: no spare top space to reuse
        text_end = max(text_end, max(float(e.attrs["cy"]) + float(e.attrs["r"]) for e in badges))
    elif badges:
        def radius(e):
            a = e.attrs
            return float(a["r"]) + (float(a.get("stroke-width", 1)) / 2
                                   if a.get("stroke", "none") != "none" else 0)

        top = min(float(e.attrs["cy"]) - radius(e) for e in badges)
        end = max(float(e.attrs["cy"]) + radius(e) for e in badges)
        shift = min(max(0, end - text_end), max(0, top - bottom - K.LINES_END))
        if shift:
            for e in els:
                key = "cy" if e.kind == "circle" else "y"
                e.attrs[key] = float(e.attrs[key]) - shift
        text_end = max(text_end, end - shift)
    return text_end - bottom


def _lines(spec: Spec, geom: Geometry, cloud: Optional[Box], *, wrap_text: bool = True) -> NoteBlock:
    note = spec.note
    warns: List[str] = []
    x0 = cloud.x0 if cloud is not None else geom.drawing.x0
    limit = geom.canvas_w - spec.const.canvas_margin
    bottom = geom.drawing.y1
    items, plain = _line_items(note)
    lead, heads = _line_heads(note)
    needs_wrap = (any("\n" in s or M.text_width(s, SIZE) > limit - x0 - K.LINES_TEXT_DX for s in items)
                  or any("\n" in s or M.text_width(s, SIZE) > limit - x0 for s in plain + lead))
    els: List[Element] = []
    n_lines, last_b, right = 0, None, x0

    if items:
        cy = bottom + K.LINES_FIRST_CY
        for k, s in enumerate(lead):            # the summary: a text line above the items
            b = bottom + K.LINES_TEXT_ONLY_DY + K.LINES_TEXT_PITCH * k
            els.append(_t(s, x0, b, K.TEXT_NOTE))
            right = max(right, x0 + M.text_width(s, SIZE))
            cy = b + K.LINES_ROW_PITCH - K.BADGE_TEXT_DY
        cx = x0 + K.LINES_BADGE_DX
        n_lines = 1 + len(lead)
        fresh = True                            # no item on this row yet
        for i, s in enumerate(items):
            if i in heads:
                # a flow heading: bold text lines of its own (wrapped to the width), then
                # its items from the left edge on the row below
                hl = _wrap_hard(heads[i], limit - x0)
                if not fresh:
                    cy, n_lines = cy + K.LINES_ROW_PITCH, n_lines + 1
                hb = cy + K.BADGE_TEXT_DY
                for k, text in enumerate(hl):
                    els.append(_t(text, x0, hb + K.LINES_TEXT_PITCH * k, K.TEXT_HOP))
                    right = max(right, x0 + M.text_width(text, SIZE))
                n_lines += len(hl)
                cy = hb + K.LINES_TEXT_PITCH * (len(hl) - 1) + K.LINES_ROW_PITCH - K.BADGE_TEXT_DY
                cx = x0 + K.LINES_BADGE_DX
                fresh = True
            tx = cx + (K.LINES_TEXT_DX - K.LINES_BADGE_DX)
            end = tx + M.text_width(s, SIZE)
            if not fresh and end > limit:               # continue on a second row, same left edge
                cx, cy, n_lines = x0 + K.LINES_BADGE_DX, cy + K.LINES_ROW_PITCH, n_lines + 1
                tx = cx + (K.LINES_TEXT_DX - K.LINES_BADGE_DX)
                end = tx + M.text_width(s, SIZE)
            if end > limit:
                warns.append(f"{note.src}: step {i + 1} runs {end - limit:.0f}px past the canvas; shorten it")
            els += _badge(cx, cy, i + 1)
            els.append(_t(s, tx, cy + K.BADGE_TEXT_DY, K.TEXT_NOTE))
            right = max(right, end)
            cx = end + K.LINES_ITEM_GAP + K.BADGE_R
            fresh = False
        last_b = cy + K.BADGE_TEXT_DY
    after_items = bool(items)
    for s in plain:
        # a text-only line: first at bottom + 17; 16 below a text line, 24 below a badge row
        if last_b is None:
            b = bottom + K.LINES_TEXT_ONLY_DY
        else:
            b = last_b + (K.LINES_ROW_PITCH if after_items else K.LINES_TEXT_PITCH)
        after_items = False
        els.append(_t(s, x0, b, K.TEXT_NOTE))
        end = x0 + M.text_width(s, SIZE)
        if end > limit:
            warns.append(f"{note.src}: {s[:24]!r}… runs {end - limit:.0f}px past the canvas; shorten it")
        right = max(right, end)
        last_b, n_lines = b, n_lines + 1
    if n_lines > K.LINES_MAX:
        warns.append(f"{note.src}: {n_lines} note lines on a slide (≤ {K.LINES_MAX}); drop the route line "
                     f"or shorten the items")
    h = _lines_height(els, last_b, bottom, bool(items and lead))
    if wrap_text and needs_wrap:
        return _wrapped_lines(spec, geom, items, plain, h, lead, heads)
    rect = Box(x0, bottom, right, bottom + h)
    return NoteBlock("lines", w=rect.w, h=h, rect=rect, elements=els, warnings=warns)


def _wrapped_lines(spec: Spec, geom: Geometry, items: List[str], plain: List[str],
                   min_h: float, lead: Sequence[str] = (), heads: Optional[dict] = None) -> NoteBlock:
    """Flow overflowing notes across the canvas, wrapping words and sharing tail space.

    Fitting notes retain the Cloud-aligned layout above. Long notes use all available
    footer width and 16px text lines so wrapping need not shrink the diagram on a slide.
    Badge rows with horizontally overlapping badges retain their 24px separation.
    Keep the original footer height as a minimum: compacting text must not change the
    drawing's choice of diagonal layout or the routes that depend on that choice.
    """
    x0 = spec.const.canvas_margin
    limit = geom.canvas_w - spec.const.canvas_margin
    bottom = geom.drawing.y1
    tx = x0 + K.LINES_TEXT_DX
    b = bottom + K.LINES_FIRST_CY + K.BADGE_TEXT_DY
    n_lines = 1 if items else 0
    right = x0
    els: List[Element] = []
    warns: List[str] = []
    badges: List[Tuple[float, float]] = []

    def next_line(badge: bool = False):
        nonlocal tx, b, n_lines
        tx = x0 + K.LINES_TEXT_DX
        pitch = K.LINES_TEXT_PITCH
        if badge:
            cx = x0 + K.LINES_BADGE_DX
            for bx, baseline in badges:
                if abs(cx - bx) < 2 * K.BADGE_R:
                    pitch = max(pitch, baseline + K.LINES_ROW_PITCH - b)
        b += pitch
        n_lines += 1

    heads = heads or {}
    if items and lead:              # the summary: text lines above the items
        lb = bottom + K.LINES_TEXT_ONLY_DY - K.LINES_TEXT_PITCH
        for text in lead:
            for line in (_wrap_hard(text, limit - x0) if M.text_width(text, SIZE) > limit - x0 or "\n" in text
                         else [text]):
                lb += K.LINES_TEXT_PITCH
                els.append(_t(line, x0, lb, K.TEXT_NOTE))
                right = max(right, x0 + M.text_width(line, SIZE))
                n_lines += 1
        b = lb + K.LINES_ROW_PITCH
    for i, text in enumerate(items):
        first = text.split()[0] if text.split() else ""
        if i in heads:
            # a flow heading: bold text lines of its own, then its items on the row below
            if i:
                next_line(badge=True)
            for k, line in enumerate(_wrap_hard(heads[i], limit - x0)):
                if k:
                    b += K.LINES_TEXT_PITCH
                    n_lines += 1
                els.append(_t(line, x0, b, K.TEXT_HOP))
                right = max(right, x0 + M.text_width(line, SIZE))
            b += K.LINES_ROW_PITCH
            n_lines += 1
            tx = x0 + K.LINES_TEXT_DX
        elif i:
            tx += K.LINES_ITEM_GAP + K.LINES_TEXT_DX
            if tx + M.text_width(first, SIZE) > limit:
                next_line(badge=True)
        cx = tx - (K.LINES_TEXT_DX - K.LINES_BADGE_DX)
        els += _badge(cx, b - K.BADGE_TEXT_DY, i + 1)
        badges.append((cx, b))
        for p, para in enumerate(text.split("\n")):
            if p:
                next_line()
            cur = ""
            for word in para.split():
                cand = f"{cur} {word}" if cur else word
                if cur and tx + M.text_width(cand, SIZE) > limit:
                    els.append(_t(cur, tx, b, K.TEXT_NOTE))
                    right = max(right, tx + M.text_width(cur, SIZE))
                    next_line()
                    cur = word
                else:
                    cur = cand
                if not cur or tx + M.text_width(cur, SIZE) <= limit:
                    continue
                # Move a word that fits a full line out of the remaining tail space.
                if M.text_width(cur, SIZE) <= limit - x0 - K.LINES_TEXT_DX:
                    next_line()
                else:
                    warns.append(f"{spec.note.src}: step {i + 1}: {word!r} does not fit "
                                 f"the canvas text column ({limit - x0 - K.LINES_TEXT_DX:.0f}px)")
            els.append(_t(cur, tx, b, K.TEXT_NOTE))
            tx += M.text_width(cur, SIZE)
            right = max(right, tx)

    last_b = b if items else None
    after_items = bool(items)
    for text in plain:
        b = (bottom + K.LINES_TEXT_ONLY_DY if last_b is None else
             last_b + (K.LINES_ROW_PITCH if after_items else K.LINES_TEXT_PITCH))
        after_items = False
        for k, line in enumerate(_wrap_if_needed(text, limit - x0)):
            if k:
                b += K.LINES_TEXT_PITCH
            els.append(_t(line, x0, b, K.TEXT_NOTE))
            end = x0 + M.text_width(line, SIZE)
            right = max(right, end)
            if end > limit:
                warns.append(f"{spec.note.src}: {line!r} runs {end - limit:.0f}px past the canvas; shorten it")
            n_lines += 1
        last_b = b
    if n_lines > K.LINES_MAX:
        warns.append(f"{spec.note.src}: {n_lines} note lines on a slide (≤ {K.LINES_MAX}); drop the route line "
                     f"or shorten the items")
    h = max(min_h, _lines_height(els, last_b, bottom, bool(items and lead)))
    rect = Box(x0, bottom, right, bottom + h)
    return NoteBlock("lines", w=rect.w, h=h, rect=rect, elements=els, warnings=warns)

