#!/usr/bin/env python3
"""Check an SVG diagram for layout defects that only show up in a render.

    python scripts/check_layout.py draft.svg [more.svg ...]
    python scripts/check_layout.py --fix draft.svg      # also repair the fixed-answer ones in place

Reports, and exits with status 1 on any of them:
  LINE OVER TEXT   a connector or container border crosses a label
  LINE OVER ICON   a connector or container border crosses an icon or badge
  TEXT OVERLAP     two labels overlap, or a label overlaps an icon
  TEXT TOO CLOSE   two labels side by side are less than 4px apart (a label and its
                   sub-caption stack 14px apart and are not checked)
  TEXT AT BORDER   a label is closer than 8px to a container border (a bold header
                   label: 4px)
  OFF CANVAS       a label runs past the edge of the viewBox (min-x min-y width height,
                   separated by spaces and/or commas: the canvas starts at its min-x, min-y)
  BADGE OFF CANVAS a circular badge, including its stroke, runs past the viewBox
  LINE NEAR TEXT   a connector skims a node or header label (< 4px) without crossing it, or
                   the top or a side of a connector label (another connector's line)
  BADGE NEAR ICON  a group badge (e.g. an ASG's) is within 8px of a node icon
  TEXT NEAR ICON   a label is within 8px of a node icon it doesn't label (a header
                   label: 6px, so nodes start at subnet.y + 27 or lower)
  HEADER CLEARANCE a container title (or its CIDR line) has a nested box's top border
                   < 8px below it (nested boxes start at container.y + 29, + 43 with a CIDR)
  SMALL TEXT       a label is smaller than 10px
  SERVICE AS TEXT  a connector label names an AWS service or resource that has an
                   official icon in the bundle — draw it as an icon node instead
                   (labels centered under an icon are node labels and are skipped)
  SHORT ARROW      the segment carrying an arrowhead is shorter than 20px (a head
                   stuck on a bend or trunk junction), or has no length at all (a
                   repeated point: the head points nowhere)
  REPEATED POINT   a connector repeats a point (a zero-length piece without a head:
                   often a route squeezed flat)
  LINE HUGS BORDER a connector runs alongside (or on top of) a container border less
                   than 12px from it for more than 20px
  LINE IN HEADER  a connector passes through a group's badge, title and CIDR band,
                   including the gaps between them
  LINE ON LINE     two connectors run on top of each other (on one line, or 2px apart or
                   less) for more than 8px: two flows read as one line that splits
                   unannounced, and out-of-phase dashes look solid. Lines joined at a
                   point — an end of one on the other's interior (a trunk and its
                   branches), both starting at one point (a stem out of one shared port)
                   or ending at one (a merge), a route drawn in pieces — are one net and
                   are not reported; an arrowhead into the point another line leaves from
                   (Y → T, then T → X out of T's same port) is two flows and is
                   reported, and so are two lines of different flows in a layout.py
                   draft (different data-flow values: only the instances of one
                   `trunk: true` line share one) that leave or enter one point together.
                   Two lines of different spec lines (data-flow) with a piece each on
                   one line, their facing ends less than 16px apart (24px with a third
                   line crossing the gap) but not touching, are reported too: read as
                   one straight line, the two flows join through the gap (one out of a
                   port to the left, the other 12px beside it to the right)
  LOOSE END        a connector that no other line touches has an end without an arrowhead
                   on nothing — no node (icon or the labels under it), no line, no
                   container border within 6px: a branch cut off the trunk it
                   was to merge into (or a stem off its fork) reads as a flow that stops
                   short. A bus line's open end is part of a net (its drops sit on it) and
                   is not reported
  LINE OFF CANVAS  a connector runs past (or on) the edge of the viewBox (when that piece
                   also leaves the box its ends are in, on the same side, the line says so
                   and it is not reported again as LINE LEAVES BOX)
  LINE LEAVES BOX  a connector runs out of the innermost container that holds all of its
                   ends (the AWS Cloud, a Region, a VPC) and back in — a detour around the
                   outside, not a crossing. An end is the nearest node (icon and the labels
                   under it) within 6px; one at a gateway sitting across a border belongs
                   to neither side, and lines joined at a junction (an end within 3px of
                   another line: a trunk and its branches, a bracket and its stem, a bus
                   and its drops) count the ends of the whole net, so a line between nodes
                   in different boxes is never flagged. An end that touches nothing (no
                   node, border within 6px, nor a label its arrowhead points into: a bus
                   line's open end, even with the bus's name beside it) is left out
                   when two or more ends of the net touch something
  TITLE OFFSET     a container title not on its box's header row (baseline box.y + 17;
                   the 13px AWS Cloud title + 21)
  OUTSIDE CLOUD    a Direct Connect location, Internet or Site-to-Site VPN icon inside the
                   AWS Cloud box (drafts only: needs bundle: refs)
  CIDR IN TITLE    a container title that carries its CIDR (the CIDR is its own line)
  CIDR OFF HEADER  a bare CIDR label neither right under a container title nor a
                   node's sub-caption
  CIDR COLOR       a CIDR line under a title that isn't squid ink #232F3E
  GLYPH STEP       a label numbers steps with circled digits (①) — draw the legend's
                   numbers as the diagram's step badges instead
  BAD VIEWBOX      the root viewBox is not 4 finite numbers with a positive width and
                   height (the canvas checks are skipped; no viewBox at all skips them
                   without a problem)

Fix hints. Under every problem a `  fix: ...` line gives the change to make, with the
values already computed: which element (its text, id, bundle ref or coordinates as
written in the draft — inside a <g transform="translate(...)"> they are the local values
and the line says so) and the attribute values to set. A move ("move text 'NAT gateway'
down 6px: y=406→412") is the smallest one the checker found that clears the problem
without raising a new one — it re-runs the check with the move applied, and prefers a
move that also clears the element's other problems (several problems of one element get
the same move); "(still leaves its ...)", "but then: ..." or "(unverified)" says when it
found no such move. A line ending in "[--fix]" is one --fix applies by itself. A move of a
connector run takes the ends of the other lines sitting on it along (a branch, a stem, the
next <line> of a route drawn in pieces) and the junction dots on it; a move that would
leave a line end touching nothing it touched before or a dot on no line, hide another
line's detour by cutting it off its net, or lay a line on another (LINE ON LINE) is never
offered as clean. A detour is brought in no closer than 12px to another connector's
parallel run (nor to the run an earlier hint of the same check moved there), and never so
far that a piece into the moved run would flip or vanish or an end piece drop under 20px
(then the line needs a new route, and the hint says so).

--fix repairs, in place, only the problems whose answer is fixed, and only when the
re-check shows the change clears the problem and raises no new one:
  SMALL TEXT       font-size="10"
  TITLE OFFSET     the title's y (and its CIDR line's) back to box.y + 17 / + 21
  CIDR IN TITLE    the CIDR moved out of the title onto its own 10px #232F3E line
  CIDR OFF HEADER  the CIDR line set to the title's x, baseline 14px lower — or, when the
                   title itself drifted (≤ 12px) from its header slot, both put back there
  CIDR COLOR       fill="#232F3E"
  label centering  a node label a few px off its icon's center (seen as TEXT NEAR ICON
                   or SERVICE AS TEXT) gets text-anchor="middle" and x = icon center; a
                   node label overlapping its own icon gets baseline icon bottom + 17
  masks            a white mask rect that covers only part of the icon or label it hides
                   the border behind is grown to cover all of it (when nothing else
                   would disappear under it)
  arrow ends       a connector end inside an icon is pulled back to 4px short of its edge
Every other move (labels, lines, icons, boxes) can collide with something the checker
can't judge, so it stays a hint — apply those, then re-run. Only the changed attribute values are rewritten; the
rest of the file (indentation, attribute order, comments) is left as it was. After the
fix the file is checked again and the fixed items and what remains are printed.

The last line is "Layout OK", or "N problems (M auto-fixable with --fix)".

Anything covered by a white mask rect drawn later (the IGW/VGW on the VPC border)
is not reported, nor is a small junction dot (circle, r ≤ 6) sitting on its own line. Text widths are estimated (0.55 × font-size per Latin character,
1.0 × per Hangul/CJK character, arrow or circled digit), so a hit within a pixel or two is worth a look in
the render rather than a blind fix. Only translate() transforms are understood,
which is all the skill's diagrams use.
"""
import collections
import functools
import math
import re
import sys
import xml.etree.ElementTree as ET
import xml.parsers.expat
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import find_icon  # noqa: E402  (same directory; reuses the icon search and aliases)
import layout_const as K  # noqa: E402  (same directory, stdlib only: every number shared with layout.py)
from layout_text import register_checker, scaled_advisor, scaled_svg  # noqa: E402
from layout_const import (  # noqa: E402
    BORDER_CLEAR, END_REACH, HEADER_CLEAR, HEADER_ICON_CLEAR, HUG_CLEAR, HUG_OVERLAP, ICON_CLEAR,
    IN_LINE_CROSS_GAP, IN_LINE_EPS, IN_LINE_GAP, JOIN_REACH, LABEL_CLEAR, LABEL_REACH, LINE_CLEAR, MIN_ARROW, MIN_FONT,
    NODE_LABEL_DY, ON_LINE_GAP, ON_LINE_RUN, SUB_PITCH, TEXT_GAP,
)

NS = "{http://www.w3.org/2000/svg}"
# A white rect with no border is a mask (the IGW/VGW on the VPC border, a label's background on its line).
WHITE = {"#fff", "white", K.WHITE.lower(), K.LABEL_BG.lower()}


def num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def translate(el):
    m = re.search(r"translate\(\s*([-\d.]+)[ ,]*([-\d.]*)\s*\)", el.get("transform", ""))
    return (num(m.group(1)), num(m.group(2))) if m else (0.0, 0.0)


def text_width(s, fs):
    w = 0.0
    for c in s:
        # Hangul, CJK, and the arrows / circled digits / symbols (U+2190–U+2BFF) that CJK
        # fonts draw full-width ("→", "①").
        wide = ("ᄀ" <= c <= "ᇿ" or "\u2190" <= c <= "\u2bff" or "　" <= c <= "鿿"
                or "가" <= c <= "힣")
        w += fs * (K.WIDE_EM if wide else K.CHECK_LATIN_EM)
    return w


def shrink(b, d=1.0):
    x0, y0, x1, y1 = b
    return (x0 + d, y0 + d, x1 - d, y1 - d)


def boxes_overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def contains(outer, inner, tol=1.0):
    return (outer[0] - tol <= inner[0] and outer[1] - tol <= inner[1]
            and inner[2] <= outer[2] + tol and inner[3] <= outer[3] + tol)


def seg_hits_box(p, q, b):
    """Liang–Barsky: does segment p→q pass through the interior of box b?"""
    x0, y0, x1, y1 = b
    # Most routing/checking segments are orthogonal. Resolve their interior overlap
    # directly, preserving boundary touches and zero-length interior points.
    if p[0] == q[0]:
        return (y0 < y1 and x0 < p[0] < x1 and
                (p[1] > y0 or q[1] > y0) and (p[1] < y1 or q[1] < y1))
    if p[1] == q[1]:
        return (x0 < x1 and y0 < p[1] < y1 and
                (p[0] > x0 or q[0] > x0) and (p[0] < x1 or q[0] < x1))
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pk == 0:
            if qk <= 0:
                return False
        else:
            t = qk / pk
            if pk < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 >= t1:
                return False
    return True


VIEWBOX_SEP = re.compile(r"\s*,\s*|\s+")


def viewbox(svg_root):
    """The root's viewBox as ((min-x, min-y, width, height), None) — four numbers separated by
    whitespace and/or one comma, as SVG writes it — or (None, problem) when it is not four
    finite numbers with a positive width and height; (None, None) without a viewBox."""
    raw = svg_root.get("viewBox")
    if raw is None:
        return None, None
    s = raw.strip()
    vals = []
    for p in VIEWBOX_SEP.split(s) if s else []:
        try:
            vals.append(float(p))
        except ValueError:
            return None, f"viewBox={raw!r}: {p!r} is not a number"
    if len(vals) != 4:
        return None, f"viewBox={raw!r} has {len(vals)} value{'s' if len(vals) != 1 else ''}, not 4 numbers"
    if not all(math.isfinite(v) for v in vals):
        return None, f"viewBox={raw!r}: every value must be finite"
    if vals[2] <= 0 or vals[3] <= 0:
        return None, f"viewBox={raw!r}: its width and height must be positive"
    return tuple(vals), None


# svg2pptx DRAWN / SKIPPED: the tags it converts, and those it leaves out with what they hold.
SLIDE_DRAWN = {"svg", "g", "rect", "image", "text", "line", "polyline", "circle"}


def slide_texts(svg_root):
    """(font-size, characters) of each <text> svg2pptx puts on the slide, by its collect():
    never one inside defs / marker / title / desc or another element it does not convert, or
    under display="none" / visibility="hidden" | "collapse" (refused, never drawn); the
    characters are the text's own and its <tspan>s' without <title> / <desc> (text_run),
    stripped; a font-size missing or not a bare number is 16; a blank text or font-size 0
    draws nothing."""
    out = []

    def run(el):
        parts = [el.text or ""]
        for ch in el:
            if isinstance(ch.tag, str) and ch.tag.replace(NS, "") == "tspan":
                parts.append(run(ch))
            parts.append(ch.tail or "")
        return "".join(parts)

    def walk(el):
        tag = el.tag.replace(NS, "") if isinstance(el.tag, str) else None
        if tag not in SLIDE_DRAWN or (el.get("display") or "").strip().lower() == "none" \
                or (el.get("visibility") or "").strip().lower() in ("hidden", "collapse"):
            return
        if tag == "text":
            fsz = (el.get("font-size") or "").strip()
            fs = num(fsz, 16.0) if fsz and re.fullmatch(r"[0-9.]+", fsz) else 16.0
            s = run(el).strip()
            if s and fs > 0:
                out.append((fs, s))
            return
        for ch in el:
            walk(ch)

    walk(svg_root)
    return out


def canvas_desc(canvas):
    """'the W × H canvas', with its origin when that isn't (0,0)."""
    vx, vy, cw, ch = canvas
    at = f" at ({fnum(vx)},{fnum(vy)})" if vx or vy else ""
    return f"the {cw:g} × {ch:g} canvas{at}"


def canvas_box(canvas):
    """The canvas (min-x, min-y, width, height) as a box (x0, y0, x1, y1)."""
    vx, vy, cw, ch = canvas
    return (vx, vy, vx + cw, vy + ch)


def collect(svg_root):
    """The drawing's texts, segments (connectors and container borders), masks and icons
    (images, circles), each a dict with its element ("el"), document order ("o") and the
    id of its nearest enclosing <g id> ("own", None outside any: a layout.py draft wraps
    each owner's elements in one, "node:<nid>", "edge:<n>", "edge:<n>:label", ...), and
    the canvas (min-x, min-y, w, h) in the drawing's own coordinates — (0, 0, 0, 0) without
    a usable viewBox (see viewbox), when nothing is checked against the canvas."""
    texts, segs, masks, icons = [], [], [], []
    canvas = viewbox(svg_root)[0] or (0.0, 0.0, 0.0, 0.0)
    cw, ch = canvas[2], canvas[3]
    order = 0

    def walk(el, ox, oy, own):
        nonlocal order
        dx, dy = translate(el)
        ox, oy = ox + dx, oy + dy
        tag = el.tag.replace(NS, "")
        order += 1
        if tag == "defs" or tag == "marker":
            return
        if tag == "g" and el.get("id"):
            own = el.get("id")
        if tag == "text":
            s = "".join(el.itertext()).strip()
            if s:
                fs = num(el.get("font-size"), 16)
                x, y = num(el.get("x")) + ox, num(el.get("y")) + oy
                w = text_width(s, fs)
                anchor = el.get("text-anchor", "start")
                x0 = x - w / 2 if anchor == "middle" else x - w if anchor == "end" else x
                texts.append({"s": s, "fs": fs, "box": (x0, y - K.GLYPH_ASCENT * fs, x0 + w, y + K.GLYPH_DESCENT * fs), "o": order,
                              "fill": el.get("fill", "").lower(),
                              "cx": x0 + w / 2, "y": y,
                              "header": el.get("font-weight", "") in ("600", "700", "bold"),
                              "el": el, "off": (ox, oy), "own": own})
                texts[-1]["title"] = texts[-1]["header"] and fs >= K.TEXT_TITLE_SIZE
        elif tag in ("line", "polyline"):
            if tag == "line":
                pts = [(num(el.get("x1")) + ox, num(el.get("y1")) + oy),
                       (num(el.get("x2")) + ox, num(el.get("y2")) + oy)]
            else:
                pts = [num(v) for v in re.split(r"[ ,]+", el.get("points", "").strip()) if v]
                pts = [(pts[i] + ox, pts[i + 1] + oy) for i in range(0, len(pts) - 1, 2)]
            new = [{"p": p, "q": q, "kind": "connector", "o": order, "el": el, "i": k, "off": (ox, oy),
                    "n": len(pts) - 1, "own": own}
                   for k, (p, q) in enumerate(zip(pts, pts[1:]))]
            # The segment an arrowhead sits on (last for marker-end, first for marker-start).
            if new and el.get("marker-end"):
                new[-1]["head"] = True
                new[-1].setdefault("heads", set()).add("end")
            if new and el.get("marker-start"):
                new[0]["head"] = True
                new[0].setdefault("heads", set()).add("start")
            segs.extend(new)
        elif tag == "rect":
            x, y = num(el.get("x")) + ox, num(el.get("y")) + oy
            w, h = num(el.get("width")), num(el.get("height"))
            stroke = el.get("stroke", "none").lower()
            fill = el.get("fill", "#000").lower()
            if stroke != "none":
                c = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
                for k, (p, q) in enumerate(zip(c, c[1:] + c[:1])):
                    segs.append({"p": p, "q": q, "kind": "border", "o": order, "el": el, "i": k, "off": (ox, oy),
                                 "own": own})
            elif fill in WHITE and not (w >= cw and h >= ch):
                masks.append({"box": (x, y, x + w, y + h), "o": order, "el": el, "off": (ox, oy), "own": own})
        elif tag == "image":
            x, y = num(el.get("x")) + ox, num(el.get("y")) + oy
            href = el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or ""
            icons.append({"box": (x, y, x + num(el.get("width")), y + num(el.get("height"))),
                          "o": order, "badge": "group/" in href[:40],
                          "ref": href[len("bundle:"):] if href.startswith("bundle:") else "",
                          "el": el, "off": (ox, oy), "own": own})
        elif tag == "circle":
            cx, cy, r = num(el.get("cx")) + ox, num(el.get("cy")) + oy, num(el.get("r"))
            ink_r = r + (num(el.get("stroke-width"), 1) / 2
                         if el.get("stroke", "none").lower() != "none" else 0)
            # r <= JUNCTION_DOT_R: a junction dot drawn on a connector on purpose (e.g. segment membership)
            icons.append({"box": (cx - r, cy - r, cx + r, cy + r), "o": order, "badge": True,
                          "ink_box": (cx - ink_r, cy - ink_r, cx + ink_r, cy + ink_r),
                          "dot": (cx, cy) if r <= K.JUNCTION_DOT_R else None, "el": el, "off": (ox, oy),
                          "own": own})
        for child in el:
            walk(child, ox, oy, own)

    walk(svg_root, 0.0, 0.0, None)
    return texts, segs, masks, icons, canvas


# The thresholds (imported above from layout_const, which says what each one is):
# LABEL_REACH  a connector label is any text whose box comes within this of a connector
# BORDER_CLEAR a container title closer than this to a border reads as touching it
# LABEL_CLEAR  node labels, captions and connector labels keep this much room from any border
# LINE_CLEAR   a connector passing a node or header label keeps at least this much room
# ICON_CLEAR   group badges and labels keep this from node icons that aren't theirs
#              (HEADER_ICON_CLEAR for a header label)
# TEXT_GAP     two labels keep at least this much room between them
# HEADER_CLEAR a header label (bold) needs this much room above the next box below it
# MIN_ARROW    the segment carrying an arrowhead is at least this long (an 8px head plus a 12px
#              shaft), so the arrow reads as a line into the node, not a head stuck on a bend
# HUG_CLEAR    a connector running alongside a container border keeps at least this much room
#              from it for more than HUG_OVERLAP (a trunk squeezed into a corridor reads as part
#              of the border)
#
# A container's header row (layout_const group styles): its title at x = box.x + one of
# TITLE_DXS (beside the Cloud's 32px badge, a 24px badge, none), baseline box.y + TITLE_DY
# (CLOUD_TITLE_DY for the Cloud's larger title, which runs to TITLE_ROW at the most), and its
# CIDR line CIDR_PITCH under the title; nested boxes start at box.y + NESTED_TOP (NESTED_TOP_CIDR
# under a CIDR line). A badge at least CLOUD_BADGE_MIN wide is the Cloud's, one wider than
# GROUP_BADGE_MIN a group's (a step badge is 2 × BADGE_R).
TITLE_DXS = (K.CLOUD_TITLE_DX, K.TITLE_DX_BADGE, K.TITLE_DX_PLAIN)
TITLE_SIZES = (K.TEXT_TITLE_SIZE, K.TEXT_CLOUD_TITLE.size)
TITLE_ROW = K.CLOUD_TITLE_DY + 4
CIDR_PITCH = K.CIDR_DY - K.TITLE_DY
NESTED_TOP = min(st.top_box[i] for st in K.GROUP_STYLES.values() for i in (0, 1))
NESTED_TOP_CIDR = max(K.CIDR_TOP_BOX)
CLOUD_BADGE_MIN = K.CLOUD_BADGE_SIZE - 2
GROUP_BADGE_MIN = 2 * K.BADGE_R + 1


def title_dy(fs):
    """A container title's baseline offset below its box top, by its font size."""
    return K.CLOUD_TITLE_DY if fs == K.TEXT_CLOUD_TITLE.size else K.TITLE_DY


def cidr_below(dy, slack=2):
    """Is a CIDR line dy below a title where its header row puts it (within slack)?"""
    return CIDR_PITCH - slack <= dy <= CIDR_PITCH + slack


def title_at(t, r):
    """Is bold text t on rect r's header row (one of TITLE_DXS, baseline within TITLE_ROW)?"""
    return t["header"] and any(abs(t["box"][0] - (r[0] + off)) <= 1 for off in TITLE_DXS) \
        and r[1] < t["y"] <= r[1] + TITLE_ROW


# Circled digits (①–⑳, ❶–➓): a step legend repeats the diagram's badges instead.
CIRCLED = re.compile("[\u2460-\u2473\u2776-\u2793]")
# A label that is nothing but a CIDR. A container's CIDR is its own line right under the
# container's title (same x, CIDR_PITCH lower); a bare one elsewhere is allowed only as the
# sub-caption of a node (single-icon VPC, customer gateway).
BARE_CIDR = re.compile(r"^\d{1,3}(\.\d{1,3}){3}/\d{1,2}$")
CIDR_IN = re.compile(r"\d{1,3}(\.\d{1,3}){3}/\d{1,2}")
CIDR_COLOR = K.TEXT_CIDR.fill.lower()
# Things drawn between the on-premises group and the AWS Cloud box, never inside it: the Internet
# is not in AWS, and Direct Connect (a colocation facility) and Site-to-Site VPN are AWS services
# built for the external connection, so both sit outside the Cloud (an exception to "regional
# resources go in the Region"; references/diagram_guide.md, Technical correctness). Checked on
# drafts (bundle: refs).
OUTSIDE_CLOUD = ("service/AWS-Direct-Connect", "resource/Internet", "service/AWS-Site-to-Site-VPN")
ICON_SETS = ("service", "resource")
# A node label's baseline sits NODE_LABEL_DY below its icon's bottom (the guide's skeleton), and
# each sub line SUB_PITCH below the line before it. A node's own label lines (label_stack): the centered lines with a baseline within
# STACK_REACH of its icon's bottom (the label and its first sub line, with 10px to spare
# for hand drafts), then each next centered line at most STACK_STEP under the one before.
STACK_REACH = NODE_LABEL_DY + SUB_PITCH + 10
STACK_STEP = SUB_PITCH + 4
# A label this close to an icon's center line (but not within 3px) is that icon's label, off-center.
OFF_CENTER = 24


@functools.lru_cache(maxsize=None)
def official_icon(phrase):
    """The bundle icon a phrase names exactly (score ≥ 95), or None."""
    if len(find_icon.norm(phrase)) < 3:
        return None
    for score, ref in find_icon.search(phrase, k=3, lookup=False):
        if score >= 95 and ref.split("/", 1)[0] in ICON_SETS:
            return ref
    return None


def services_in_label(s):
    parts = re.split(r"\s+·\s+|[(),→⇄↔]|\s+-\s+", s)
    return [(p.strip(), ref) for p in parts if p.strip() for ref in [official_icon(p.strip())] if ref]


def expand(b, d):
    return (b[0] - d, b[1] - d, b[2] + d, b[3] + d)


def skims_top_or_side(box, s):
    """Does segment s run over box's top edge or beside it (not under its bottom edge,
    where a connector label's own line runs)?"""
    (x1, y1), (x2, y2) = s["p"], s["q"]
    if abs(y1 - y2) < 0.5:
        return y1 <= box[1]
    if abs(x1 - x2) < 0.5:
        return x1 <= box[0] or x1 >= box[2]
    return False


def through(dot, s):
    """Does segment s pass through point dot (a junction dot sits on its line)?"""
    (x1, y1), (x2, y2) = s["p"], s["q"]
    cx, cy = dot
    length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1.0
    dist = abs((x2 - x1) * (y1 - cy) - (x1 - cx) * (y2 - y1)) / length
    return dist < 1.0


def masked(box, after, masks):
    return any(m["o"] > after and contains(m["box"], box) for m in masks)


def container_rects(root):
    """Bordered rects (containers) with translate offsets applied: (x, y, w, h, element)."""
    out = []
    def walk(el, ox, oy):
        dx, dy = translate(el)
        ox, oy = ox + dx, oy + dy
        if (el.tag.replace(NS, "") == "rect" and el.get("stroke", "none").lower() != "none"
                and el.get("fill", "none").lower() == "none"):
            out.append((num(el.get("x")) + ox, num(el.get("y")) + oy, num(el.get("width")), num(el.get("height")), el))
        for c in el:
            walk(c, ox, oy)
    walk(root, 0, 0)
    return out


BORDER_RUN = 8.0          # two borders side by side for less than this are a corner meeting, not a shared stretch


def close_borders(rects, limit, run=BORDER_RUN):
    """Pairs of container borders that read as one line or as one box holding the other:
    two parallel borders of boxes neither of which lies inside the other, less than `limit`
    apart along a stretch longer than `run`. A box and one inside it are not judged (their
    border distance is the pad); boxes that cross on purpose (an overlay over a Region) are,
    where a border of one runs along a border of the other.
    -> [(rect a, rect b, "x" | "y", distance, shared length)], one per pair and axis (the
    closest), rects as container_rects gives them; "x": two vertical borders, `distance`
    apart in x."""
    out = []
    boxes = [(r[0], r[1], r[0] + r[2], r[1] + r[3]) for r in rects]
    for i, a in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            if contains(a, b, 0) or contains(b, a, 0):       # exactly: 1px out is not inside
                continue
            for axis, (lo, hi, plo, phi) in (("x", (0, 2, 1, 3)), ("y", (1, 3, 0, 2))):
                shared = min(a[phi], b[phi]) - max(a[plo], b[plo])
                if shared <= run:
                    continue
                d = min(abs(u - v) for u in (a[lo], a[hi]) for v in (b[lo], b[hi]))
                if d < limit:
                    out.append((rects[i], rects[j], axis, d, shared))
    return out


# A connector end within END_REACH of an icon's box (or its label lines) is that icon's end.
SIDES = ("left", "top", "right", "bottom")


def beyond(run, box, strict):
    """(segment, side, px) of the point of a connector (its segments, in order) farthest past
    box's edge — past by more than 0.5px when strict, else on the edge or past it; None
    when it stays inside."""
    best = None
    for s in run:
        for k, side in enumerate(SIDES):
            # how far past that side each end of the segment is; a run wholly past it wins a tie
            d1, d2 = ((box[k] - pt[k % 2]) * (1 if k < 2 else -1) for pt in (s["p"], s["q"]))
            d = max(d1, d2)
            if (d > 0.5 if strict else d >= 0) and (best is None or (d, min(d1, d2)) > best[3]):
                best = (s, side, round(d, 2), (d, min(d1, d2)))
    return best[:3] if best else None


def label_stack(box, texts, tol=3, cut=()):
    """The labels centered (within tol px) under an icon box: the lines with a baseline within
    STACK_REACH of its bottom (a label and its first sub line), then each next centered line
    while it sits at most STACK_STEP under the one before (a label with two or more sub lines)
    and no segment in cut runs within LABEL_REACH of it (there it is that line's label: a flow
    passing under the stack, labelled at its midpoint)."""
    x0, _, x1, y1 = box
    under = sorted((t for t in texts if abs(t["cx"] - (x0 + x1) / 2) <= tol and t["y"] > y1), key=lambda t: t["y"])
    out = []
    for t in under:
        if t["y"] <= y1 + STACK_REACH or (out and t["y"] - out[-1]["y"] <= STACK_STEP and not any(
                seg_hits_box(s["p"], s["q"], expand(t["box"], LABEL_REACH)) for s in cut)):
            out.append(t)
        else:
            break
    return out


def owned_stacks(icons, texts):
    """The label lines of each node icon in a layout.py draft's <g id="node:<nid>"> (W5 wraps
    a node's mask, icon and label lines in it), by baseline: {id(icon element): lines}. An
    icon outside such a group (a hand-drawn SVG, a raw fragment) is left out."""
    lines = {}
    for t in texts:
        if (t.get("own") or "").startswith("node:"):
            lines.setdefault(t["own"], []).append(t)
    return {id(i["el"]): sorted(lines.get(i["own"], ()), key=lambda t: t["y"])
            for i in icons if not i["badge"] and (i.get("own") or "").startswith("node:")}


def attach_stacks(icons, texts):
    """Each node's label lines a connector end attaches to ({id(icon element): lines}): its
    node group's lines in a draft (owned_stacks), else its whole label_stack (STACK_REACH and
    STACK_STEP alone, never cut: a stem out of a node leaves from under its last line)."""
    owned = owned_stacks(icons, texts)
    return {id(i["el"]): owned[id(i["el"])] if id(i["el"]) in owned else label_stack(i["box"], texts)
            for i in icons if not i["badge"]}


def node_stacks(icons, texts, segs, tol=3, feet=None):
    """Each node's own label lines ({id(icon element): lines}). In a layout.py draft they are
    the lines in its node group (owned_stacks). Elsewhere it is its label_stack, its chain
    past STACK_REACH cut at a line by a connector that doesn't end on that node (one leaving
    it may run beside its stack). Which node a connector end attaches to is read off the
    uncut stacks' footprints (feet: footprints(), attach_stacks), so the order is fixed:
    uncut stacks → their footprints → each end's node → the cut stacks."""
    out = owned_stacks(icons, texts)
    rest = [i for i in icons if not i["badge"] and id(i["el"]) not in out]
    if not rest:
        return out
    if feet is None:
        feet = footprints(icons, texts)
    runs = {}
    for s in segs:
        if s["kind"] == "connector":
            runs.setdefault(id(s["el"]), []).append(s)
    ends_on = []                                # (a connector's segments, ids of the nodes it ends on)
    for run in runs.values():
        pts = collections.Counter(pt for s in run for pt in (s["p"], s["q"]))
        owners = {id(i["el"]) for pt, n in pts.items() if n == 1 for i in [end_icon(pt, feet)] if i is not None}
        ends_on.append((run, owners))
    for i in rest:
        out[id(i["el"])] = label_stack(i["box"], texts, tol,
                                       [s for run, own in ends_on if id(i["el"]) not in own for s in run])
    return out


def footprints(icons, texts, stacks=None):
    """Each node icon (badges and junction dots aside) with its box grown over its label lines
    (stacks; default attach_stacks: its node group's lines in a draft, else its uncut
    label_stack) — what a connector end attaches to: [(icon, box)]."""
    if stacks is None:
        stacks = attach_stacks(icons, texts)
    out = []
    for i in icons:
        if i["badge"]:
            continue
        b = i["box"]
        for t in stacks[id(i["el"])]:
            b = union(b, t["box"])
        out.append((i, b))
    return out


def end_icon(pt, feet):
    """The node a connector end attaches to (the nearest footprint within END_REACH), or None."""
    best = None
    for i, (x0, y0, x1, y1) in feet:
        d = math.hypot(max(x0 - pt[0], 0, pt[0] - x1), max(y0 - pt[1], 0, pt[1] - y1))
        if d <= END_REACH and (best is None or d < best[0]):
            best = (d, i)
    return best[1] if best else None


def straddles(b, r):
    """Does box b sit across one of rect r's borders (a gateway on a VPC border)?"""
    x0, y0, x1, y1 = r[0], r[1], r[0] + r[2], r[1] + r[3]
    across_x = any(b[0] < v < b[2] for v in (x0, x1)) and b[1] < y1 and b[3] > y0
    across_y = any(b[1] < v < b[3] for v in (y0, y1)) and b[0] < x1 and b[2] > x0
    return across_x or across_y


def shared_box(ends, rects, feet):
    """The innermost container rect every one of a connector's (or a net's) ends is inside —
    not on its border, nor at an icon that sits across its border — or None."""
    owners = [end_icon(p, feet) for p in ends]
    best = None
    for r in rects:
        x0, y0, x1, y1 = r[0], r[1], r[0] + r[2], r[1] + r[3]
        if all(x0 + 0.5 < x < x1 - 0.5 and y0 + 0.5 < y < y1 - 0.5 for x, y in ends) \
                and not any(i and straddles(i["box"], r) for i in owners) \
                and (best is None or r[2] * r[3] < best[2] * best[3]):
            best = r
    return best


# A line end within JOIN_REACH of another line joins it (a hand-drawn stem a px or two off its bar).


def on_seg(pt, s, tol=JOIN_REACH):
    """Is point pt on segment s (within tol)?"""
    (x1, y1), (x2, y2) = s["p"], s["q"]
    dx, dy = x2 - x1, y2 - y1
    t = max(0.0, min(1.0, ((pt[0] - x1) * dx + (pt[1] - y1) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(x1 + t * dx - pt[0], y1 + t * dy - pt[1]) <= tol


def points_into(run, k, box):
    """Does the arrowhead at end k (0: start, 1: end) of a connector point into box (within
    END_REACH ahead of it)?"""
    s = run[0] if k == 0 else run[-1]
    if ("start" if k == 0 else "end") not in s.get("heads", ()):
        return False
    tip, tail = (s["p"], s["q"]) if k == 0 else (s["q"], s["p"])
    length = math.hypot(tip[0] - tail[0], tip[1] - tail[1])
    if length < 0.5:
        return False
    ux, uy = (tip[0] - tail[0]) / length, (tip[1] - tail[1]) / length
    ahead = (tip[0] + ux * (END_REACH + 1), tip[1] + uy * (END_REACH + 1))
    return seg_hits_box(tip, ahead, box)


def text_anchor(t, run, k):
    """Is label t what end k of a connector attaches to? Its arrowhead points into it, and
    the label is not one beside the line's other pieces (the line's own label: a bus's name
    at its open end does not close the bus)."""
    if not points_into(run, k, t["box"]):
        return False
    rest = run[1:] if k == 0 else run[:-1]
    near = expand(t["box"], LABEL_REACH)
    return not any(seg_hits_box(s["p"], s["q"], near) for s in rest)


def anchored(pt, feet, rects=(), texts=(), run=None, k=None):
    """Does a connector end attach to something: a node (its icon and the labels under it),
    a container border (an arrow into a box) or — with the connector's run and which end
    (k) — a label its arrowhead points into (text_anchor), within END_REACH?"""
    if end_icon(pt, feet):
        return True
    x, y = pt
    for r in rects:
        x0, y0, x1, y1 = r[0], r[1], r[0] + r[2], r[1] + r[3]
        on_x = min(abs(x - x0), abs(x - x1)) <= END_REACH and y0 - END_REACH <= y <= y1 + END_REACH
        on_y = min(abs(y - y0), abs(y - y1)) <= END_REACH and x0 - END_REACH <= x <= x1 + END_REACH
        if on_x or on_y:
            return True
    return run is not None and any(contains(expand(t["box"], END_REACH), (x, y, x, y), 0) and text_anchor(t, run, k)
                                   for t in texts)


def nets(paths, feet, rects=(), texts=()):
    """Connectors joined where one's end sits on another's line (a trunk and its branches, a
    bracket and its stem): [(the runs, the terminal ends — on no other line)]. A terminal end
    that touches nothing (no node, container border or label its arrowhead points into: a
    bus line's open end) says
    nothing about the box the net belongs in and is left out — unless fewer than two ends
    touch something (a stub from one node: no detour can come back in)."""
    runs = list(paths.values())
    parent = list(range(len(runs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    terms = []
    for i, run in enumerate(runs):
        for k, pt in enumerate((run[0]["p"], run[-1]["q"])):
            # two edges out of one node share their first point: each ends at the node
            hit = [] if end_icon(pt, feet) else [j for j, o in enumerate(runs)
                                                  if j != i and any(on_seg(pt, s) for s in o)]
            for j in hit:
                parent[find(i)] = find(j)
            if not hit:
                terms.append((i, k, pt))
    out = {}
    for i, run in enumerate(runs):
        out.setdefault(find(i), ([], [], []))[0].append(run)
    for i, k, pt in terms:
        out[find(i)][1 if anchored(pt, feet, rects, texts, runs[i], k) else 2].append(pt)
    return [(rs, ends if len(ends) >= 2 else ends + loose) for rs, ends, loose in out.values()]


# Two connectors ON_LINE_GAP close (or closer) side by side read as one line, and a shared run
# longer than ON_LINE_RUN reads as one flow (a merge nobody drew).


def _head_at(run, k):
    """Does end k (0: start, 1: end) of a connector carry an arrowhead?"""
    s = run[0] if k == 0 else run[-1]
    return ("start" if k == 0 else "end") in s.get("heads", ())


def chained(run, other):
    """Does one connector end where the other starts, with an arrowhead at that point (one
    flow arriving at a node, the next leaving it from the same port)? Two flows, not a net."""
    for k, o in ((1, 0), (0, 1)):
        pt = run[0]["p"] if k == 0 else run[-1]["q"]
        opt = other[0]["p"] if o == 0 else other[-1]["q"]
        if math.dist(pt, opt) <= JOIN_REACH and (_head_at(run, k) or _head_at(other, o)):
            return True
    return False


def attached(run, other):
    """Is end-point contact between two connectors a join (one net)? An end of one on the
    other's interior (a trunk and its branch), both starting at one point (a fork, a stem
    out of one shared port), both ending at one (a merge into one port), or one ending where
    the other starts with no arrowhead there (a route drawn in pieces). An arrowhead into a
    point the other line leaves from is two flows (chained), not a join."""
    for k, pt in ((0, run[0]["p"]), (1, run[-1]["q"])):
        if not any(on_seg(pt, s) for s in other):
            continue
        tips = [o for o, opt in ((0, other[0]["p"]), (1, other[-1]["q"])) if math.dist(pt, opt) <= JOIN_REACH]
        if not tips:
            return True                                     # on the other's interior
        if k in tips:
            return True                                     # fork / merge
        if not (_head_at(run, k) or _head_at(other, tips[0])):
            return True                                     # pieces of one route
    return False


def joined(paths):
    """Connectors joined where an end of one sits on the other's line (see attached: a trunk
    and its branches, a stem out of one shared port, a route drawn in pieces):
    {id(element): net number}."""
    ids = list(paths)
    parent = {k: k for k in ids}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for i, k in enumerate(ids):
        for o in ids[i + 1:]:
            if find(o) != find(k) and (attached(paths[k], paths[o]) or attached(paths[o], paths[k])):
                parent[find(k)] = find(o)
    return {k: find(k) for k in ids}


def collinear_run(s, o, gap=ON_LINE_GAP):
    """Length of the stretch two straight (vertical or horizontal) segments share while
    lying on (or within gap px of) one line; 0 when they don't."""
    (x1, y1), (x2, y2) = s["p"], s["q"]
    (u1, v1), (u2, v2) = o["p"], o["q"]
    if abs(x1 - x2) < 0.5 and abs(u1 - u2) < 0.5 and abs(x1 - u1) <= gap:
        lo, hi = max(min(y1, y2), min(v1, v2)), min(max(y1, y2), max(v1, v2))
    elif abs(y1 - y2) < 0.5 and abs(v1 - v2) < 0.5 and abs(y1 - v1) <= gap:
        lo, hi = max(min(x1, x2), min(u1, u2)), min(max(x1, x2), max(u1, u2))
    else:
        return 0.0
    return max(0.0, hi - lo)


def flow_of(run):
    """The spec line a layout.py connector draws (its data-flow attribute), or None for a
    line without one (hand-drawn, raw)."""
    return run[0]["el"].get("data-flow")


def two_flows(run, other):
    """Do two connectors draw different flows by their data-flow (layout.py drafts: the
    instances of one `trunk: true` line share it)? Unknown (either lacks it) is not two."""
    a, b = flow_of(run), flow_of(other)
    return a is not None and b is not None and a != b


def two_lines(run, other):
    """Do two connectors draw flows of different spec lines (data-flow "<line>" or
    "<line>.<instance>")? The instances of one `.*` line fanning out of one node read as
    the one line they are."""
    return two_flows(run, other) and flow_of(run).split(".")[0] != flow_of(other).split(".")[0]


def lines_on_lines(paths):
    """Pairs of connectors of different nets (see joined) running on top of each other for
    more than ON_LINE_RUN px: [(segment, other segment, shared px)], one per pair of lines.
    A pair chained at one point (an arrow into it, the next flow out of it) is two flows
    even when the rest of a net joins them, and so is a pair of different data-flow values
    (two flows out of one port: a shared stem reads as one line that forks)."""
    net = joined(paths)
    ids = list(paths)
    out = []
    for a_i, a in enumerate(ids):
        for b in ids[a_i + 1:]:
            if net[a] == net[b] and not chained(paths[a], paths[b]) and not two_flows(paths[a], paths[b]):
                continue
            best = None
            for s in paths[a]:
                for o in paths[b]:
                    d = collinear_run(s, o)
                    if d > ON_LINE_RUN and (best is None or d > best[2]):
                        best = (s, o, d)
            if best:
                out.append(best)
    return out


# Two flows' parallel pieces on one line (ON_LINE_GAP or less across) with their facing ends
# closer than IN_LINE_GAP read as one straight line through the gap (12px: the port pitch, two
# fallbacks out of one side); the 16 / 20px two lines into one side are split by read as two,
# unless a third line crosses the gap, which then reads as two lines crossing (a "+") up to
# IN_LINE_CROSS_GAP (two port pitches). A gap at a limit is not under it (IN_LINE_EPS).


def in_line_close(d, crossed=False):
    """Is a gap of d px between two flows' pieces on one line (in_line_gap, more than 0:
    not touching) close enough to read as one line through it: under IN_LINE_GAP, or
    under IN_LINE_CROSS_GAP with a third line crossing the gap? (layout_route's
    _conflicts takes the wider limit with it included: a line drawn later may cross.)"""
    return d < (IN_LINE_CROSS_GAP if crossed else IN_LINE_GAP) - IN_LINE_EPS


def in_line_gap(s, o, gap=ON_LINE_GAP):
    """How far apart along their line two straight segments lying on (or within gap px of)
    one line are (0 when they touch or overlap); None when they are not on one line."""
    (x1, y1), (x2, y2) = s["p"], s["q"]
    (u1, v1), (u2, v2) = o["p"], o["q"]
    if abs(x1 - x2) < 0.5 and abs(u1 - u2) < 0.5 and abs(x1 - u1) <= gap:
        a, b = (min(y1, y2), max(y1, y2)), (min(v1, v2), max(v1, v2))
    elif abs(y1 - y2) < 0.5 and abs(v1 - v2) < 0.5 and abs(y1 - v1) <= gap:
        a, b = (min(x1, x2), max(x1, x2)), (min(u1, u2), max(u1, u2))
    else:
        return None
    return max(0.0, max(a[0], b[0]) - min(a[1], b[1]))


def crosses_gap(s, o, segs):
    """Does a segment of segs run across the line s and o lie on, between their facing
    ends?"""
    vertical = abs(s["p"][0] - s["q"][0]) < 0.5
    i = 1 if vertical else 0                    # the axis along the line
    at = s["p"][1 - i]
    lo = min(max(s["p"][i], s["q"][i]), max(o["p"][i], o["q"][i]))
    hi = max(min(s["p"][i], s["q"][i]), min(o["p"][i], o["q"][i]))
    for g in segs:
        (x1, y1), (x2, y2) = g["p"], g["q"]
        u, v = (x1, x2) if vertical else (y1, y2)       # across: the other axis
        w = y1 if vertical else x1
        if abs(u - v) > 0.5 and abs((y1 - y2) if vertical else (x1 - x2)) < 0.5 \
                and min(u, v) < at < max(u, v) and lo < w < hi:
            return True
    return False


def lines_in_line(paths, skip=()):
    """Pairs of connectors of different spec lines by their data-flow (layout.py drafts:
    two_lines) with a piece each on one line, apart along it by less than IN_LINE_GAP px (or IN_LINE_CROSS_GAP
    with a third line crossing the gap: in_line_close) but not touching (a join: lines_on_lines' rules)
    nor running on top of each other: [(segment, other segment, gap px)], one per pair
    (the closest), leaving out the pairs (id, id) in skip. Read as one straight line, the
    two flows join into one through the gap (x-fork-b: tgw -> enib.1 out to the left and
    tgw -> seni.2 out to the right along one row, 12px apart)."""
    ids = list(paths)
    out = []
    for a_i, a in enumerate(ids):
        for b in ids[a_i + 1:]:
            if (a, b) in skip or (b, a) in skip or not two_lines(paths[a], paths[b]):
                continue
            best = None
            for s in paths[a]:
                for o in paths[b]:
                    d = in_line_gap(s, o)
                    if d is None or d < 0.5 or not in_line_close(d, True) or collinear_run(s, o) > ON_LINE_RUN:
                        continue
                    if not in_line_close(d) and not crosses_gap(s, o, [g for k, r in paths.items()
                                                                    if k not in (a, b) for g in r]):
                        continue
                    if best is None or d < best[2]:
                        best = (s, o, d)
            if best:
                out.append(best)
    return out


def line_hugs(segs, masks):
    """LINE HUGS BORDER: the connector pieces (collect's segments) running alongside a
    container border, both horizontal or both vertical, less than HUG_CLEAR from it for more
    than HUG_OVERLAP and not under a mask drawn after them: [(segment, border segment, px
    apart)], the first such border for each piece (rules.py R-border judges the same)."""
    out = []
    for s in segs:
        if s["kind"] != "connector":
            continue
        (x1, y1), (x2, y2) = s["p"], s["q"]
        for b in segs:
            if b["kind"] != "border":
                continue
            (bx1, by1), (bx2, by2) = b["p"], b["q"]
            if abs(x1 - x2) < 0.5 and abs(bx1 - bx2) < 0.5:      # both vertical
                d, lo, hi = abs(x1 - bx1), max(min(y1, y2), min(by1, by2)), min(max(y1, y2), max(by1, by2))
            elif abs(y1 - y2) < 0.5 and abs(by1 - by2) < 0.5:    # both horizontal
                d, lo, hi = abs(y1 - by1), max(min(x1, x2), min(bx1, bx2)), min(max(x1, x2), max(bx1, bx2))
            else:
                continue
            if d < HUG_CLEAR and hi - lo > HUG_OVERLAP and not masked((min(x1, bx1), lo, max(x1, bx1) + 0.1, hi), s["o"], masks):
                out.append((s, b, d))
                break
    return out


def group_owners(root):
    """Element id -> enclosing named <g> id, as layout.py drafts use for ownership."""
    owner = {}
    for g in root.iter(NS + "g"):
        gid = g.get("id")
        if gid:
            for el in g.iter():
                owner.setdefault(id(el), gid)
    return owner


def header_band(left, top, marks):
    """The box from a group's top-left border to the ends of its header marks."""
    return (left, top, max(b[2] for _, b in marks), max(b[3] for _, b in marks))


def header_bands(rects, icons, texts, owner):
    """[(group id, container rect, band, [(badge/title/CIDR line, box)])].

    Only the group's own marks count. A plain group with no marks has no band;
    CIDR lines count regardless of address family or whether a title is present.
    """
    out = []
    for r in rects:
        gid = owner.get(id(r[4]), "")
        if not gid.startswith("group:") or len(gid.split(":")) != 2:
            continue
        marks = [("badge", i["box"]) for i in icons
                 if i["badge"] and not i.get("dot") and owner.get(id(i["el"])) == gid][:1]
        ts = [t for t in texts if owner.get(id(t["el"])) == gid]
        marks += [("title", t["box"]) for t in ts if t["header"]][:1]
        marks += [("CIDR line", t["box"]) for t in ts if not t["header"]][:1]
        if marks:
            out.append((gid, r, header_band(r[0], r[1], marks), marks))
    return out


def lines_in_headers(segs, masks, bands, owner):
    """B2 / LINE IN HEADER: one visible connector piece per connector owner and group.

    The band's boundary has the existing B2 0.5px tolerance. Borders themselves and
    pieces hidden by a later mask do not count. Return (segment, rect, band, location).
    """
    out = []
    path_order = {id(s["el"]): j for j, s in enumerate(segs)}
    for gid, r, band, marks in bands:
        hit = {}
        for s in segs:
            if s["kind"] != "connector" or not segment_in_header(s, band, masks):
                continue
            inner = shrink(band, 0.5)
            sb = seg_box(s)
            part = (max(sb[0], inner[0]), max(sb[1], inner[1]),
                    min(sb[2], inner[2]), min(sb[3], inner[3]))
            pid = id(s["el"])
            key = (owner.get(pid, ""), 0 if pid in owner else path_order[pid])
            hit.setdefault(key, (s, part))
        box = dict(marks)
        for _, (s, part) in sorted(hit.items()):
            over = [w for w, b in marks if seg_hits_box(s["p"], s["q"], b)]
            if over:
                how = f"over its {' and '.join(over)}"
            elif "badge" in box and "title" in box and box["badge"][2] <= part[0] and part[2] <= box["title"][0]:
                how = "between its badge and title"
            else:
                how = "beside its " + " and ".join(w for w, _ in marks)
            out.append((s, r, band, how))
    return out


def segment_in_header(s, band, masks=()):
    """Whether a piece crosses the visible interior of a header band (B2 tolerance)."""
    inner = shrink(band, 0.5)
    if not seg_hits_box(s["p"], s["q"], inner):
        return False
    sb = seg_box(s)
    part = (max(sb[0], inner[0]), max(sb[1], inner[1]),
            min(sb[2], inner[2]), min(sb[3], inner[3]))
    return not masked(part, s.get("o", 0), masks)


def open_ends(paths, feet, rects, texts):
    """The connector ends (paths: id(element) -> its segments) that touch nothing — no node,
    no other line, no container border, no label its arrowhead points into — as
    {(id(element), 0 | 1): point}."""
    out = {}
    for eid, run in paths.items():
        for k, pt in ((0, run[0]["p"]), (1, run[-1]["q"])):
            if not anchored(pt, feet, rects, texts, run, k) and not any(
                    on_seg(pt, s) for o, other in paths.items() if o != eid for s in other):
                out[(eid, k)] = pt
    return out


def loose_ends(root):
    """open_ends of a drawing: a move that adds one cut a line off."""
    texts, segs, _, icons, _ = collect(root)
    paths = {}
    for s in segs:
        if s["kind"] == "connector":
            paths.setdefault(id(s["el"]), []).append(s)
    return open_ends(paths, footprints(icons, texts), container_rects(root), texts)


def stray_dots(root):
    """Junction dots (circles, r ≤ 6) on no connector, as {id(element): center}: a move
    that adds one left its dot behind."""
    _, segs, _, icons, _ = collect(root)
    lines = [s for s in segs if s["kind"] == "connector"]
    return {id(i["el"]): i["dot"] for i in icons if i.get("dot") and not any(on_seg(i["dot"], s, 1.0) for s in lines)}


def box_name(r, texts):
    """A container rect named by its title (when it has one) and its coordinates."""
    t = next((t for t in texts if title_at(t, r)), None)
    where = f"({r[0]:g},{r[1]:g} {r[2]:g}×{r[3]:g})"
    return f"{t['s']!r} {where}" if t else f"the box {where}"


class Issue:
    """One reported problem: its report line, a key that names the elements involved (so a
    re-check can tell whether this problem is gone), and the items the hint needs."""
    __slots__ = ("kind", "msg", "key", "ctx")

    def __init__(self, kind, msg, refs, ctx):
        self.kind, self.msg, self.ctx = kind, msg, ctx
        self.key = (kind,) + tuple(ref_id(r) for r in refs)


def key_ids(key):
    """The element ids a problem's key names."""
    return {p[0] if isinstance(p, tuple) else p for p in key[1:] if isinstance(p, (tuple, int))}


def ref_id(r):
    if isinstance(r, dict):
        return (id(r["el"]), r.get("i", -1)) if r.get("kind") else id(r["el"])
    if isinstance(r, tuple) and len(r) == 5:       # a container rect
        return id(r[4])
    return r


CANVAS_CLIPPING_CODES = frozenset(("LINE OFF CANVAS", "OFF CANVAS", "BADGE OFF CANVAS"))


def clipping_count(problems):
    """Count lost canvas content in checker Issues, engine Problems or corpus codes."""
    return sum(getattr(getattr(p, "iss", p), "kind", p if isinstance(p, str) else None)
               in CANVAS_CLIPPING_CODES for p in problems)


@scaled_svg
def run_checks(root):
    texts, segs, masks, icons, canvas = collect(root)
    cw, ch = canvas[2], canvas[3]
    issues = []
    # A node's label and its sub lines (node_stacks) name that node: they aren't connector
    # labels, and they may sit close to their own icon. A connector end attaches to a node's
    # footprint over all of its lines (uncut: a stem leaves from under the last one).
    feet = footprints(icons, texts)
    own_lines = node_stacks(icons, texts, segs, feet=feet)
    stacks = {id(i): {id(t) for t in own_lines[id(i["el"])]} for i in icons if not i["badge"]}
    node_labels = set().union(*stacks.values())

    def add(kind, msg, refs, **ctx):
        issues.append(Issue(kind, msg, refs, ctx))

    # A viewBox that doesn't parse leaves no canvas to check against (collect: 0 × 0).
    bad_view = viewbox(root)[1]
    if bad_view:
        add("BAD VIEWBOX", f"BAD VIEWBOX     {bad_view} — the canvas checks are skipped", [])
    for i in icons:
        ink = i.get("ink_box")
        if ink is not None and i.get("dot") is None and cw and ch \
                and not contains(canvas_box(canvas), ink, 0) and not masked(ink, i["o"], masks):
            add("BADGE OFF CANVAS", f"BADGE OFF CANVAS circle at "
                f"({num(i['el'].get('cx')) + i['off'][0]:g},"
                f"{num(i['el'].get('cy')) + i['off'][1]:g}), including its stroke, "
                f"runs past {canvas_desc(canvas)}", [i], i=i)
    # A container title sits in its box's header row: x = box.x + 32 (with a badge) or
    # + 12 (label only), baseline box.y + TITLE_DY. A title that drifted when content was moved
    # reads as belonging to nothing.
    rects = container_rects(root)
    clouds = [r for r in rects for i in icons
              if i.get("ref", "").startswith("group/AWS-Cloud-logo") and abs(i["box"][0] - r[0]) <= 1
              and abs(i["box"][1] - r[1]) <= 1]
    for i in icons:
        if i.get("ref") in OUTSIDE_CLOUD:
            x0, y0, x1, y1 = i["box"]
            for r in clouds:
                if r[0] <= x0 and x1 <= r[0] + r[2] and r[1] <= y0 and y1 <= r[1] + r[3]:
                    why = ("it isn't in AWS" if i["ref"] == "resource/Internet" else
                           "it is drawn outside the AWS Cloud (an AWS service built for the external connection)")
                    add("OUTSIDE CLOUD", f"OUTSIDE CLOUD   {i['ref']} at ({x0:g},{y0:g}) is inside the AWS Cloud box — "
                        f"{why}; place it between the on-premises group and the Cloud", [i], i=i, r=r)
                    break
    for t in texts:
        if not (t["title"] and t["fs"] in TITLE_SIZES):
            continue
        base = title_dy(t["fs"])
        owners = [r for r in rects if any(abs(t["box"][0] - (r[0] + off)) <= 1 for off in TITLE_DXS)
                  and r[1] < t["y"] < r[1] + r[3]]
        if owners:
            r = max(owners, key=lambda r: r[1])
            if abs(t["y"] - (r[1] + base)) > 1:
                add("TITLE OFFSET", f"TITLE OFFSET    {t['s']!r} sits {t['y'] - r[1]:g}px below its box top "
                    f"— a container title's baseline is box.y + {base}", [t], t=t, r=r, base=base)
    for s in segs:
        if s.get("head"):
            (x1, y1), (x2, y2) = s["p"], s["q"]
            length = math.hypot(x2 - x1, y2 - y1)
            if length < 0.5:
                add("SHORT ARROW", f"SHORT ARROW     {fmt(s)} has no length (a repeated point): its arrowhead "
                    "points nowhere — route the line so its last piece runs into the node", [s], s=s)
            elif length < MIN_ARROW:
                add("SHORT ARROW", f"SHORT ARROW     {fmt(s)} is under {MIN_ARROW}px — widen the gap so the arrow "
                    "has a visible shaft", [s], s=s)
        elif s["kind"] == "connector" and math.hypot(s["q"][0] - s["p"][0], s["q"][1] - s["p"][1]) < 0.5:
            add("REPEATED POINT", f"REPEATED POINT  a connector repeats the point ({s['p'][0]:g},{s['p'][1]:g}) — "
                "a zero-length piece, often a route squeezed flat: drop it, and check the line still reads as "
                "the route it was", [s], s=s)
    for s, b, d in line_hugs(segs, masks):
        where = "on top of" if d == 0 else f"{d:g}px from"
        add("LINE HUGS BORDER", f"LINE HUGS BORDER {fmt(s)} runs {where} the border {fmt(b)} — "
            f"keep {HUG_CLEAR}px or more", [s, b], s=s, b=b, d=d)
    owner = group_owners(root)
    for s, r, band, how in lines_in_headers(segs, masks, header_bands(rects, icons, texts, owner), owner):
        vertical = abs(s["p"][0] - s["q"][0]) < 0.5
        i = 0 if vertical else 1
        need = band[i + 2] + LINE_CLEAR - min(s["p"][i], s["q"][i])
        direction = "right" if vertical else "down"
        gid = owner[id(r[4])]
        # the box by the title it draws (the id, which a hand-drawn SVG may not mean, after it)
        title = next((t["s"] for t in texts if owner.get(id(t["el"])) == gid and t["header"]), None)
        box = f"box {title!r} ({gid})" if title else gid
        add("LINE IN HEADER", f"LINE IN HEADER {fmt(s)} passes through the header band of {box} {how} "
            f"(band {fnum(band[0])},{fnum(band[1])}–{fnum(band[2])},{fnum(band[3])}) — "
            f"move this run {direction} {fnum(need)}px to clear the header by {LINE_CLEAR}px",
            [s, r], s=s, r=r, band=band, how=how)
    # A connector stays on the canvas, and inside the innermost box that holds both of its
    # ends: a route that runs out of the box it starts and ends in (past the AWS Cloud or
    # Region border, or off the canvas) and back in is a detour, not a crossing.
    paths = {}
    for s in segs:
        if s["kind"] == "connector":
            paths.setdefault(id(s["el"]), []).append(s)
    off = {}                            # id(element) -> (segment, side, px) past the canvas edge
    for k, run in paths.items():
        if cw and ch:
            past = beyond(run, canvas_box(canvas), strict=False)
            if past:
                off[k] = past
    # Two flows on one run read as one line (out-of-phase dashes look solid) that then
    # splits: an unannounced merge. Lines joined at a point (a trunk, a stem out of one
    # port, a merge into one) are one net and share their stem on purpose; an arrow into
    # the port the next flow leaves from is not (see attached / chained).
    on_lines = lines_on_lines(paths)
    for s, o, d in on_lines:
        box = union(seg_box(s), seg_box(o))
        if masked((box[0], box[1], box[2] + 0.1, box[3] + 0.1), min(s["o"], o["o"]), masks):
            continue
        add("LINE ON LINE", f"LINE ON LINE    connector {fmt(s)} runs on top of connector {fmt(o)} for {d:g}px — "
            f"two flows read as one line; give each its own lane ({HUG_CLEAR}px apart) or draw them as one trunk",
            [s, o], s=s, o=o, d=d)
    # Two flows' pieces on one line with a gap under two port pitches between them read as
    # one straight line through it (a fork out of one side to both directions, a "+" with a
    # third line crossing the gap): the same problem, reported as LINE ON LINE.
    on = {(id(s["el"]), id(o["el"])) for s, o, _ in on_lines}
    for s, o, d in lines_in_line(paths, on):
        box = union(seg_box(s), seg_box(o))
        if masked((box[0], box[1], box[2] + 0.1, box[3] + 0.1), min(s["o"], o["o"]), masks):
            continue
        add("LINE ON LINE", f"LINE ON LINE    connector {fmt(s)} lies on one line with connector {fmt(o)}, "
            f"{d:g}px apart — two flows read as one straight line through the gap; take one off that line "
            f"(another shape, port or lane) or draw them as one trunk", [s, o], s=s, o=o, d=d)
    # A line alone in its net (no other line's end on it, its ends on no other line) with an
    # end on nothing leads nowhere: a merge branch left short of its trunk, a fork stem off
    # its branches. A net of several lines (a bus and its drops) may keep an open end, and an
    # arrowhead end points at what it means (END_REACH may miss a label).
    for (eid, k), pt in open_ends(paths, feet, rects, texts).items():
        run = paths[eid]
        if _head_at(run, k) or any(on_seg(p, seg) for e2, o in paths.items() if e2 != eid
                                   for p in (o[0]["p"], o[-1]["q"]) for seg in run):
            continue
        seg = run[0] if k == 0 else run[-1]
        add("LOOSE END", f"LOOSE END       connector {fmt(seg)} ends at ({fnum(pt[0])},{fnum(pt[1])}) on nothing — "
            "no node, line or border: a branch cut off the line it merges into reads as a flow that stops "
            "short; draw it on to that line or its node", [seg], s=seg, pt=pt)
    leaves, boxed = [], {}
    for runs, ends in nets(paths, feet, rects, texts):
        r = shared_box(ends, rects, feet) if ends else None
        if r is None:
            continue
        for run in runs:
            past = beyond(run, (r[0], r[1], r[0] + r[2], r[1] + r[3]), strict=True)
            if not past:
                continue
            s, side, d = past
            o = off.get(id(s["el"]))
            if o and o[0] is s and o[1] == side:
                boxed[id(s["el"])] = (r, d, len(runs))      # one problem: reported as off the canvas
            else:
                leaves.append((run, past, r, len(runs)))
    for k, (s, side, d) in off.items():
        where = f"{d:g}px past" if d > 0 else "on"
        r, bd, n = boxed.get(k, (None, None, 0))
        also = ""
        if r is not None:
            whose = "both of its ends are" if n == 1 else f"every end of the {n} lines it joins is"
            also = f", {bd:g}px out past the {side} border of {box_name(r, texts)} where {whose}"
        add("LINE OFF CANVAS", f"LINE OFF CANVAS connector {fmt(s)} runs {where} the {side} edge of "
            f"{canvas_desc(canvas)}{also} — route it inside", [{"el": s["el"]}], s=s, run=paths[k], side=side, d=d,
            r=r, box_d=bd)
    for run, (s, side, d), r, n in leaves:
        whose = "both of its ends are" if n == 1 else f"every end of the {n} lines it joins is"
        add("LINE LEAVES BOX", f"LINE LEAVES BOX connector {fmt(s)} runs {d:g}px out past the {side} border "
            f"of {box_name(r, texts)} and back in — {whose} inside that box; keep the route in it",
            [{"el": s["el"]}, r], s=s, run=run, side=side, d=d, r=r)
    for t in texts:
        if t["title"] and CIDR_IN.search(t["s"]):
            add("CIDR IN TITLE", f"CIDR IN TITLE   {t['s']!r} — put the CIDR on its own {K.TEXT_CIDR.size}px {CIDR_COLOR.upper()} line "
                f"under the title (same x, baseline {CIDR_PITCH}px lower)", [t], t=t)
        if BARE_CIDR.match(t["s"]) and id(t) not in node_labels:
            titles = [h for h in texts if h["title"] and h is not t]
            under = any(abs(h["box"][0] - t["box"][0]) <= 1 and cidr_below(t["y"] - h["y"]) for h in titles)
            if not under:
                near = min(titles, key=lambda h: abs(h["box"][0] - t["box"][0]) + abs(t["y"] - h["y"] - CIDR_PITCH),
                           default=None)
                if near and abs(near["box"][0] - t["box"][0]) <= 8 and cidr_below(t["y"] - near["y"], 8):
                    add("CIDR OFF HEADER", f"CIDR OFF HEADER {t['s']!r} is {t['box'][0] - near['box'][0]:+g}px off "
                        f"the x of {near['s']!r} and {t['y'] - near['y']:g}px below it — "
                        f"same x as the title, baseline {CIDR_PITCH}px lower", [t], t=t, title=near)
                else:
                    add("CIDR OFF HEADER", f"CIDR OFF HEADER {t['s']!r} floats inside a box — put it right under its "
                        "container's title and move whatever crosses the header instead", [t], t=t, title=None)
            elif not t["fill"]:
                add("CIDR COLOR", f"CIDR COLOR      {t['s']!r} has no fill attribute (inherits) — set "
                    f'fill="{CIDR_COLOR.upper()}"', [t], t=t)
            elif t["fill"] != CIDR_COLOR:
                add("CIDR COLOR", f"CIDR COLOR      {t['s']!r} under a title is {CIDR_COLOR.upper()} (squid ink), "
                    f"not {t['fill'].upper()}", [t], t=t)
        if CIRCLED.search(t["s"]):
            add("GLYPH STEP", f"GLYPH STEP      {t['s']!r} uses circled digits; draw step badges instead", [t], t=t)
        x0, y0, x1, y1 = t["box"]
        if cw and ch and not contains(canvas_box(canvas), t["box"], 0):
            add("OFF CANVAS", f"OFF CANVAS      {t['s']!r} runs past {canvas_desc(canvas)}", [t], t=t)
        if t["fs"] < MIN_FONT:
            add("SMALL TEXT", f"SMALL TEXT      {t['fs']:g}px  {t['s']!r}", [t], t=t)
        b = shrink(t["box"])
        for s in segs:
            if seg_hits_box(s["p"], s["q"], b) and not masked(t["box"], s["o"], masks):
                add("LINE OVER TEXT", f"LINE OVER TEXT  {s['kind']} {fmt(s)} crosses {t['s']!r}", [t, s], t=t, s=s)
                break
        else:
            if t["title"]:
                x0, _, x1, y1 = t["box"]
                cidr = next((c for c in texts if BARE_CIDR.match(c["s"]) and abs(c["box"][0] - x0) <= 1
                             and cidr_below(c["y"] - t["y"])), None)
                if cidr:
                    y1 = cidr["box"][3]
                below = (x0, y1, x1, y1 + HEADER_CLEAR)
                hit = next((s for s in segs if s["kind"] == "border" and s["p"][1] == s["q"][1]
                            and seg_hits_box(s["p"], s["q"], below)), None)
                if hit:
                    start = NESTED_TOP_CIDR if cidr else NESTED_TOP
                    add("HEADER CLEARANCE", f"HEADER CLEARANCE {t['s']!r} has a box border {fmt(hit)} less than "
                        f"{HEADER_CLEAR}px below it{' (under its CIDR line)' if cidr else ''} — "
                        f"start nested boxes at container.y + {start}", [t, hit], t=t, s=hit, cidr=cidr,
                        start=start, bottom=y1)
                    continue
            # A title sits at a fixed distance from its own container's border; every
            # other label (node, caption, connector label, legend row) keeps the full 8px.
            clear = BORDER_CLEAR if t["title"] else LABEL_CLEAR
            near = expand(t["box"], clear)
            for s in segs:
                if (s["kind"] == "border" and seg_hits_box(s["p"], s["q"], near)
                        and not masked(t["box"], s["o"], masks)):
                    add("TEXT AT BORDER", f"TEXT AT BORDER  {t['s']!r} is within {clear}px of the border "
                        f"{fmt(s)} — give it room", [t, s], t=t, s=s, clear=clear)
                    break
    connectors = [s for s in segs if s["kind"] == "connector"]
    for t in texts:
        # Node and header labels aren't connector labels, so a line skimming them is a
        # near miss, not a label sitting on its own line. A connector label sits above its
        # line (as close as 3px in hand drafts) or 8px or more beside or below it, so only a
        # line skimming its top or its sides is another connector's.
        own = not (t["header"] or id(t) in node_labels)
        b = expand(t["box"], LINE_CLEAR)
        for s in connectors:
            if own and not skims_top_or_side(t["box"], s):
                continue
            if seg_hits_box(s["p"], s["q"], b) and not seg_hits_box(s["p"], s["q"], shrink(t["box"])) \
                    and not masked(t["box"], s["o"], masks):
                add("LINE NEAR TEXT", f"LINE NEAR TEXT  connector {fmt(s)} passes within {LINE_CLEAR}px of {t['s']!r}",
                    [t, s], t=t, s=s)
                break
    for t in texts:
        near = expand(t["box"], LABEL_REACH)
        if id(t) not in node_labels and any(seg_hits_box(s["p"], s["q"], near) for s in connectors):
            for phrase, ref in services_in_label(t["s"]):
                add("SERVICE AS TEXT", f"SERVICE AS TEXT {phrase!r} in connector label {t['s']!r} has an "
                    f"official icon ({ref}) — draw it as a node", [t, phrase], t=t, phrase=phrase, ref=ref)
    for i in icons:
        b = shrink(i["box"], 2.0)
        for s in segs:
            if i.get("dot") and through(i["dot"], s):
                continue
            if seg_hits_box(s["p"], s["q"], b) and not masked(i["box"], s["o"], masks):
                what = "badge" if i["badge"] else "icon"
                add("LINE OVER ICON", f"LINE OVER ICON  {s['kind']} {fmt(s)} crosses the {what} at "
                    f"({i['box'][0]:g},{i['box'][1]:g})", [i, s], i=i, s=s)
                break
    nodes = [i for i in icons if not i["badge"]]
    for g in (i for i in icons if i["badge"] and not i.get("dot")
              and i["el"].tag != NS + "circle"
              and i["box"][2] - i["box"][0] > GROUP_BADGE_MIN):
        for n in nodes:
            if boxes_overlap(expand(g["box"], ICON_CLEAR), n["box"]) and not boxes_overlap(g["box"], n["box"]):
                add("BADGE NEAR ICON", f"BADGE NEAR ICON group badge at ({g['box'][0]:g},{g['box'][1]:g}) is within "
                    f"{ICON_CLEAR}px of the icon at ({n['box'][0]:g},{n['box'][1]:g})", [g, n], g=g, n=n)
                break
    for t in texts:
        # A header sits in its container's header row, so the first icon below it only
        # needs HEADER_ICON_CLEAR; every other label keeps ICON_CLEAR from icons it
        # doesn't label.
        clear = HEADER_ICON_CLEAR if t["title"] else ICON_CLEAR
        for n in nodes:
            x0, y0, x1, y1 = n["box"]
            own = id(t) in stacks[id(n)]
            if not own and boxes_overlap(expand(t["box"], clear), n["box"]) \
                    and not boxes_overlap(shrink(t["box"]), shrink(n["box"], 2.0)):
                add("TEXT NEAR ICON", f"TEXT NEAR ICON  {t['s']!r} is within {clear}px of the icon at "
                    f"({x0:g},{y0:g})", [t, n], t=t, n=n, clear=clear)
                break
    for a_i, a in enumerate(texts):
        for b in texts[a_i + 1:]:
            if boxes_overlap(shrink(a["box"]), shrink(b["box"])):
                add("TEXT OVERLAP", f"TEXT OVERLAP    {a['s']!r} and {b['s']!r}", [a, b], a=a, b=b)
            elif (min(a["box"][3], b["box"][3]) - max(a["box"][1], b["box"][1]) > 0  # side by side
                  and boxes_overlap(expand(a["box"], TEXT_GAP), b["box"])):
                add("TEXT TOO CLOSE", f"TEXT TOO CLOSE  {a['s']!r} and {b['s']!r} are less than {TEXT_GAP}px apart",
                    [a, b], a=a, b=b)
        for i in icons:
            if not i["badge"] and boxes_overlap(shrink(a["box"]), shrink(i["box"], 2.0)):
                add("TEXT OVERLAP", f"TEXT OVERLAP    {a['s']!r} overlaps the icon at ({i['box'][0]:g},{i['box'][1]:g})",
                    [a, i], a=a, i=i)
    return issues


def check(path):
    """The report lines for one SVG file (no hints)."""
    return [i.msg for i in run_checks(ET.parse(path).getroot())]


def fmt(s):
    (x1, y1), (x2, y2) = s["p"], s["q"]
    return f"({x1:g},{y1:g})→({x2:g},{y2:g})"


# ---------------------------------------------------------------------------------------
# Edits. An edit is ("attr", el, name, value), ("text", el, value) or
# ("insert", el, tag, [(name, value), ...], text) — a new element right after el. They are
# applied to the parsed tree to re-check (and undone), and to the file's bytes by --fix.

NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def fnum(v):
    v = round(v, 2)
    return str(int(v)) if v == int(v) else f"{v:g}"


def apply_tree(root, edits):
    """Apply edits to the tree; return a function that undoes them."""
    undo, parents = [], None
    for e in edits:
        if e[0] == "attr":
            _, el, k, v = e
            old = el.get(k)
            el.set(k, v)
            undo.append(lambda el=el, k=k, old=old: el.attrib.pop(k, None) if old is None else el.set(k, old))
        elif e[0] == "text":
            _, el, v = e
            old = el.text
            el.text = v
            undo.append(lambda el=el, old=old: setattr(el, "text", old))
        elif e[0] == "insert":
            _, el, tag, attrs, txt = e
            if parents is None:
                parents = {c: p for p in root.iter() for c in p}
            p = parents[el]
            new = ET.Element(NS + tag, dict(attrs))
            new.text, new.tail = txt, el.tail
            p.insert(list(p).index(el) + 1, new)
            undo.append(lambda p=p, new=new: p.remove(new))

    def run():
        for u in reversed(undo):
            u()
    return run


START_TAG = re.compile(rb"<[\w:.-]+(?:\s+[\w:.-]+\s*=\s*(?:\"[^\"]*\"|'[^']*'))*\s*/?>")


def start_offsets(data):
    """Byte offset of every element's start tag, in document order (= ElementTree's iter())."""
    offs = []
    p = xml.parsers.expat.ParserCreate()
    p.StartElementHandler = lambda name, attrs: offs.append(p.CurrentByteIndex)
    p.Parse(data, True)
    return offs


def xml_escape(s, attr=False):
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return s.replace('"', "&quot;") if attr else s


def set_attr_in_tag(tag, k, v):
    m = re.search(r"(\s" + re.escape(k) + r"\s*=\s*)([\"'])(.*?)\2", tag, re.S)
    if m:
        return tag[:m.start(3)] + xml_escape(v, True) + tag[m.end(3):]
    j = len(tag) - (2 if tag.endswith("/>") else 1)
    while j > 0 and tag[j - 1].isspace():
        j -= 1
    return tag[:j] + f' {k}="{xml_escape(v, True)}"' + tag[j:]


def write_edits(path, data, order, edits):
    """Rewrite only what the edits touch in the file's bytes: attribute values in their start
    tag, a text element's content, a new element on its own line after the anchor."""
    offs = start_offsets(data)
    reps = []                                     # (start, end, new bytes)
    by_el = {}
    for e in edits:
        by_el.setdefault(id(e[1]), []).append(e)
    for eid, es in by_el.items():
        start = offs[order[eid]]
        m = START_TAG.match(data, start)
        tag_end = m.end()
        tag = data[start:tag_end].decode("utf-8")
        for e in es:
            if e[0] == "attr":
                tag = set_attr_in_tag(tag, e[2], e[3])
        reps.append((start, tag_end, tag.encode("utf-8")))
        closing = None
        if not tag.endswith("/>"):
            name = re.match(r"<([\w:.-]+)", tag).group(1)
            closing = data.index(f"</{name}>".encode(), tag_end)
        for e in es:
            if e[0] == "text":
                reps.append((tag_end, closing, xml_escape(e[2]).encode("utf-8")))
            elif e[0] == "insert":
                _, el, tname, attrs, txt = e
                after = closing + len(f"</{name}>") if closing is not None else tag_end
                line_start = data.rfind(b"\n", 0, start) + 1
                indent = data[line_start:start]
                indent = indent if not indent.strip() else b""
                a = "".join(f' {k}="{xml_escape(v, True)}"' for k, v in attrs)
                markup = f"<{tname}{a}>{xml_escape(txt)}</{tname}>"
                reps.append((after, after, b"\n" + indent + markup.encode("utf-8")))
    out = data
    for s, e, b in sorted(reps, key=lambda r: (r[0], r[1]), reverse=True):
        out = out[:s] + b + out[e:]
    Path(path).write_bytes(out)


# ---------------------------------------------------------------------------------------
# Hints.

class Hint:
    """text: the fix line; auto: the edits --fix may apply; edits: the edits the text describes
    (a checked move's, for tests and tools); note: why an auto fix was held back."""
    __slots__ = ("text", "auto", "edits", "note")

    def __init__(self, text, auto=None, edits=None):
        self.text, self.auto, self.note = text, auto, ""
        self.edits = edits if edits is not None else auto


def direction(dx, dy):
    if dx and dy:
        return f"by ({fnum(dx)},{fnum(dy)})"
    if dx:
        return f"{'right' if dx > 0 else 'left'} {fnum(abs(dx))}px"
    return f"{'down' if dy > 0 else 'up'} {fnum(abs(dy))}px"


def away(box, ob, gap):
    """The four smallest whole-px shifts that put box `gap` px clear of obstacle box ob."""
    x0, y0, x1, y1 = box
    out = []
    up, down = math.floor(ob[1] - gap - y1), math.ceil(ob[3] + gap - y0)
    left, right = math.floor(ob[0] - gap - x1), math.ceil(ob[2] + gap - x0)
    for d, vertical in ((up, True), (down, True), (left, False), (right, False)):
        if d == 0:
            continue
        for extra in (0, 1, 2):
            dd = d + (extra if d > 0 else -extra)
            out.append((0, dd) if vertical else (dd, 0))
    return out


def seg_box(s):
    (x1, y1), (x2, y2) = s["p"], s["q"]
    return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))


def union(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


# A connector's detour problems (a move must clear them, not cut the line off its net).
DETOURS = {"LINE OFF CANVAS", "LINE LEAVES BOX"}


def slide_fit(px=K.MIN_FONT):
    """Largest canvas a 16:9 slide fits with px-size text at 10pt or more (layout_const.slide_max)."""
    (w, h), (_, h0) = K.slide_max(True, px), K.slide_max(False, px)
    return f"≤ {w} × {h} with a title band, × {h0} without"


def slide_fits(w, h, title, px=K.MIN_FONT):
    """Does a w × h canvas fit a 16:9 slide (title: with a title band) with px-size text at
    ≥ 10pt (layout_const.slide_pt, what svg2pptx scales it to)?"""
    return K.slide_pt(w, h, title, px) >= K.SLIDE_MIN_PT


# Problems no move can clear (a move that leaves them is still a clean move).
NOT_POSITIONAL = {"SMALL TEXT", "CIDR COLOR", "GLYPH STEP", "SERVICE AS TEXT", "CIDR IN TITLE"}


@scaled_advisor
class Advisor:
    """Computes the fix hint for each problem, checking a candidate change by re-running the
    check on the tree with the change applied."""

    MAX_TRIALS = 24

    def __init__(self, root, engine=False):
        self.root = root
        self.engine = engine                    # a layout.py draft: its spec, not the draft, is edited
        self.auto_only = False
        self.order = {id(el): k for k, el in enumerate(root.iter())}
        self.refresh()

    def refresh(self):
        self.issues = run_checks(self.root)
        self.keys = {i.key for i in self.issues}
        self.texts, self.segs, self.masks, self.icons, self.canvas = collect(self.root)
        self.rects = container_rects(self.root)
        # every node's label and sub lines (node_stacks), off-center ones too (center_fix)
        self.stacks = node_stacks(self.icons, self.texts, self.segs)
        self.loose_stacks = None
        # id(text el) of every node's label and sub lines
        self.node_labels = {id(t["el"]) for i in self.icons if not i["badge"] for t in self.own_labels(i)}
        self.settled = {}                       # id(element) -> a checked move that clears all its problems
        self.last_keys = set()
        self.loose = loose_ends(self.root)
        self.stray = stray_dots(self.root)
        self.claims, self.claimed = {}, []      # bring_inside's moves: id(edits) -> run; runs hints took
        self.titles = {}                        # id(rect el) -> its title text item
        for r in self.rects:
            for t in self.texts:
                if title_at(t, r):
                    self.titles[id(r[4])] = t
                    break

    # --- re-check ------------------------------------------------------------------
    def trial(self, edits, target):
        """(cleared, new problems) with edits applied."""
        undo = apply_tree(self.root, edits)
        try:
            after = run_checks(self.root)
            loose = loose_ends(self.root)
            stray = stray_dots(self.root)
        finally:
            undo()
        keys = {i.key for i in after}
        self.last_keys = keys
        new = [i for i in after if i.key not in self.keys]
        # A move that cuts a line off what it touched (a branch's end off a trunk it no longer
        # reaches) can hide a detour instead of clearing it: a new loose end, or a detour of
        # a line the move left alone gone with it, makes the move a dirty one.
        for k, pt in loose.items():
            if k not in self.loose:
                new.append(Issue("LOOSE END", f"LOOSE END       a line end at ({fnum(pt[0])},{fnum(pt[1])}) no "
                                 "longer touches the node, line or border it was on", [], {}))
                break
        for k, pt in stray.items():
            if k not in self.stray:
                new.append(Issue("LOOSE DOT", f"LOOSE DOT       a junction dot at ({fnum(pt[0])},{fnum(pt[1])}) is "
                                 "left on no line", [], {}))
                break
        moved = {id(e[1]) for e in edits}
        for i in self.issues:
            if i.kind in DETOURS and i.key != target and i.key not in keys and not key_ids(i.key) & moved:
                new.append(Issue(i.kind, f"{i.msg.strip()} — hidden, not cleared: the move cuts that line off "
                                 "the net it belonged to", [], {}))
                break
        return target not in keys, new

    def pick(self, target, cands, fallback=""):
        """cands: (size, edits, text). The smallest that clears the target without a new
        problem — preferring one that also clears the other problems of the element it
        moves, so one move settles them all; else the smallest that clears it, saying
        what it breaks."""
        if self.auto_only:
            # Positional suggestions never carry automatic edits. Candidate judging
            # only needs fixed answers; the final CLI report still computes hints.
            return Hint("")
        cands = sorted(cands, key=lambda c: c[0])
        clean = dirty = None
        seen = set()
        for size, edits, text in cands:
            sig = tuple((e[0], id(e[1])) + tuple(e[2:]) for e in edits)
            if sig in seen:
                continue
            seen.add(sig)
            if len(seen) > self.MAX_TRIALS:
                break
            ok, new = self.trial(edits, target)
            if ok and not new:
                moved = {id(e[1]) for e in edits}
                related = {i.key for i in self.issues if i.key != target and key_ids(i.key) & moved
                           and i.kind not in NOT_POSITIONAL}
                left = related & self.last_keys
                if not left:
                    h = Hint(text, edits=edits)
                    for eid in moved:
                        self.settled[eid] = h
                    return h
                if clean is None:
                    kinds = sorted({k[0] for k in left})
                    clean = Hint(f"{text} (still leaves its {', '.join(kinds)})", edits=edits)
            if ok and dirty is None:
                dirty = (text, new, edits)
        if clean:
            return clean
        if dirty:
            text, new, edits = dirty
            more = f" (+{len(new) - 1} more)" if len(new) > 1 else ""
            return Hint(f"{text} — clears it, but then: {new[0].msg.strip()}{more}", edits=edits)
        if fallback:
            return Hint(fallback)
        if cands:
            return Hint(f"{cands[0][2]} (unverified: no move tried clears it)")
        return Hint("")

    def related_boxes(self, item):
        """Boxes of the other things this element has a problem with (to clear them all at once)."""
        me = ref_id(item)
        out = []
        for iss in self.issues:
            if me not in iss.key[1:]:
                continue
            for v in iss.ctx.values():
                if isinstance(v, dict) and "el" in v and ref_id(v) != me:
                    out.append(v["box"] if "box" in v else seg_box(v))
        return out

    # --- describing elements, in the draft's own values ---------------------------
    @staticmethod
    def local(item):
        ox, oy = item["off"]
        return f" [draft coords inside translate({fnum(ox)},{fnum(oy)})]" if (ox, oy) != (0, 0) else ""

    @staticmethod
    def el_id(el):
        return f' id="{el.get("id")}"' if el.get("id") else ""

    def tdesc(self, t):
        return f"text {t['s']!r}{self.el_id(t['el'])}"

    def idesc(self, i):
        el = i["el"]
        if el.tag.replace(NS, "") == "circle":
            return f"circle at cx={el.get('cx')} cy={el.get('cy')}"
        what = f"image {i['ref']}" if i.get("ref") else "icon"
        return f"{what}{self.el_id(el)} (x={el.get('x')}, y={el.get('y')})"

    def sdesc(self, s):
        el = s["el"]
        tag = el.tag.replace(NS, "")
        ox, oy = s["off"]
        (x1, y1), (x2, y2) = s["p"], s["q"]
        pts = f"({fnum(x1 - ox)},{fnum(y1 - oy)})→({fnum(x2 - ox)},{fnum(y2 - oy)})"
        if tag == "rect":
            return self.rdesc(el)
        return f"{tag}{self.el_id(el)} {'segment ' if tag == 'polyline' else ''}{pts}"

    def rdesc(self, el):
        t = self.titles.get(id(el))
        name = f" {t['s']!r}" if t else ""
        return (f"rect{name}{self.el_id(el)} (x={el.get('x')}, y={el.get('y')}, "
                f"width={el.get('width')}, height={el.get('height')})")

    # --- moves -----------------------------------------------------------------------
    def move_text(self, t, dx, dy, also=()):
        edits, parts = [], []
        for item in (t,) + tuple(also):
            el = item["el"]
            for axis, d in (("x", dx), ("y", dy)):
                if d:
                    old = num(el.get(axis))
                    edits.append(("attr", el, axis, fnum(old + d)))
                    if item is t:
                        parts.append(f"{axis}={el.get(axis) or 0}→{fnum(old + d)}")
        extra = f" (with {', '.join(repr(a['s']) for a in also)})" if also else ""
        return edits, f"move {self.tdesc(t)}{extra} {direction(dx, dy)}: {', '.join(parts)}{self.local(t)}"

    def own_labels(self, i):
        stack = self.stacks.get(id(i["el"]))       # a badge (no node) has the plain label_stack
        return stack if stack is not None else label_stack(i["box"], self.texts)

    def move_icon(self, i, dx, dy):
        el = i["el"]
        edits, labels = [], self.own_labels(i)
        tag = el.tag.replace(NS, "")
        axes = (("cx", dx), ("cy", dy)) if tag == "circle" else (("x", dx), ("y", dy))
        parts = []
        for a, d in axes:
            if d:
                edits.append(("attr", el, a, fnum(num(el.get(a)) + d)))
                parts.append(f"{a}={el.get(a)}→{fnum(num(el.get(a)) + d)}")
        for t in labels:
            for a, d in (("x", dx), ("y", dy)):
                if d:
                    edits.append(("attr", t["el"], a, fnum(num(t["el"].get(a)) + d)))
        lab = f" and its label{'s' if len(labels) > 1 else ''} {', '.join(repr(t['s']) for t in labels)}" if labels else ""
        ends = any(s["kind"] == "connector" and (contains(expand(i["box"], 3), (*s["p"], *s["p"]), 0)
                                                 or contains(expand(i["box"], 3), (*s["q"], *s["q"]), 0))
                   for s in self.segs)
        tail = "; re-attach its connector ends" if ends else ""
        return edits, f"move {self.idesc(i)}{lab} {direction(dx, dy)}: {', '.join(parts)}{tail}{self.local(i)}"

    def move_run(self, s, dx, dy, tail=True):
        """Shift one straight run of a line/polyline sideways (both its points); tail: say
        when that moves the line's start or end."""
        el = s["el"]
        tag = el.tag.replace(NS, "")
        if tag == "line":
            edits = [("attr", el, a, fnum(num(el.get(a)) + d))
                     for a, d in (("x1", dx), ("x2", dx), ("y1", dy), ("y2", dy)) if d]
        elif tag == "polyline":
            edits = [("attr", el, "points", shift_points(el.get("points", ""), {s["i"], s["i"] + 1}, dx, dy))]
        else:
            return None, ""
        ox, oy = s["off"]
        (x1, y1), (x2, y2) = s["p"], s["q"]
        new = f"({fnum(x1 + dx - ox)},{fnum(y1 + dy - oy)})→({fnum(x2 + dx - ox)},{fnum(y2 + dy - oy)})"
        ends = []
        if tag == "line" or s["i"] == 0:
            ends.append("start")
        if tag == "line" or s["i"] == s["n"] - 1:
            ends.append("end")
        tail = (f" (this moves the line's {' and '.join(ends)} too: keep {'them' if len(ends) > 1 else 'it'} on the "
                "node)" if ends and tail else "")
        return edits, f"move the run {self.sdesc(s)} {direction(dx, dy)} to {new}{tail}{self.local(s)}"

    def title_home(self, t):
        """(rect, dx, dy) for a title within 12px each way of its box's header slot — x = box.x
        + 12 (+ 32 beside a 24px badge, + 42 beside the Cloud's 32px one), baseline box.y + TITLE_DY
        (CLOUD_TITLE_DY for the Cloud title); dx = dy = 0 when it sits there, None for a bold label
        that is no box's title."""
        if not t["title"]:
            return None
        base = title_dy(t["fs"])
        best = None
        for r in self.rects:
            badge = next((i for i in self.icons if i["badge"] and abs(i["box"][0] - r[0]) <= 1
                          and abs(i["box"][1] - r[1]) <= 1), None)
            off = (K.TITLE_DX_PLAIN if badge is None else K.CLOUD_TITLE_DX
                   if badge["box"][2] - badge["box"][0] >= CLOUD_BADGE_MIN else K.TITLE_DX_BADGE)
            dx, dy = r[0] + off - t["box"][0], r[1] + base - t["y"]
            if abs(dx) <= 12 and abs(dy) <= 12 and (best is None or abs(dx) + abs(dy) < best[0]):
                best = (abs(dx) + abs(dy), r, dx, dy)
        if best is None:
            return None
        _, r, dx, dy = best
        return r, round(dx if abs(dx) > 1 else 0, 2), round(dy if abs(dy) > 1 else 0, 2)

    def home_cand(self, t):
        """Put a drifted title (and the CIDR line that should be under it) back in its header slot."""
        home = self.title_home(t)
        if not home or not (home[1] or home[2]):
            return []
        r, dx, dy = home
        cidr = next((c for c in self.texts if BARE_CIDR.match(c["s"]) and cidr_below(c["y"] - t["y"], 6)
                     and abs(c["box"][0] - t["box"][0]) <= 12), None)
        edits, text = self.move_text(t, dx, dy)
        if cidr:
            cdx = t["box"][0] + dx - cidr["box"][0]
            cdy = t["y"] + dy + CIDR_PITCH - cidr["y"]
            for a, d in (("x", cdx), ("y", cdy)):
                if abs(d) > 1e-6:
                    edits.append(("attr", cidr["el"], a, fnum(num(cidr["el"].get(a)) + d)))
            if abs(cdx) > 1e-6 or abs(cdy) > 1e-6:
                text += f" with its CIDR line {cidr['s']!r} (same x, baseline {CIDR_PITCH}px lower)"
        return [(0.5, edits, f"{text} — back to the header slot of {self.rdesc(r[4])}")]

    def text_cands(self, t, ob, gap, axes="xy"):
        home = self.home_cand(t)
        # A node label stays on its icon's center line and a title on its header row's x.
        if self.title_home(t) or (BARE_CIDR.match(t["s"]) and self.header_of(t)):
            return home                         # a box's title (and CIDR line) only goes back to its header slot
        if id(t["el"]) in self.node_labels:
            axes = axes.replace("x", "")
        obs = [ob]
        rel = self.related_boxes(t)
        if rel:
            u = ob
            for b in rel:
                u = union(u, b)
            obs.append(u)
        out = []
        for dx, dy in (m for o in obs for m in away(t["box"], o, gap)):
            if (dx and "x" not in axes) or (dy and "y" not in axes):
                continue
            edits, text = self.move_text(t, dx, dy)
            # Prefer keeping a node label on its icon's center line: horizontal moves cost more.
            out.append((abs(dx) * 1.5 + abs(dy), edits, text))
        return home + out

    def run_cands(self, s, ob, gap):
        (x1, y1), (x2, y2) = s["p"], s["q"]
        out = []
        obs = [ob]
        rel = self.related_boxes(s)
        if rel:
            u = ob
            for b in rel:
                u = union(u, b)
            obs.append(u)
        if abs(x1 - x2) < 0.5:
            moves = [(d, 0) for o in obs for d in (math.floor(o[0] - gap - x1), math.ceil(o[2] + gap - x1))]
        elif abs(y1 - y2) < 0.5:
            moves = [(0, d) for o in obs for d in (math.floor(o[1] - gap - y1), math.ceil(o[3] + gap - y1))]
        else:
            return out
        for dx, dy in moves:
            for extra in (0, 1):
                ddx = dx + (extra if dx > 0 else -extra if dx < 0 else 0)
                ddy = dy + (extra if dy > 0 else -extra if dy < 0 else 0)
                edits, text = self.move_run(s, ddx, ddy)
                if edits:
                    out.append((abs(ddx) + abs(ddy) + 0.5, edits, text))   # a line move after an equal label move
        return out

    def icon_cands(self, i, ob, gap):
        box = i["box"]
        for t in self.own_labels(i):
            box = union(box, t["box"])
        out = []
        for dx, dy in away(box, ob, gap):
            edits, text = self.move_icon(i, dx, dy)
            out.append((abs(dx) + abs(dy), edits, text))
        return out

    def off_center_stack(self, n):
        """n's label lines centered within OFF_CENTER (node_stacks with that tolerance)."""
        if self.loose_stacks is None:
            self.loose_stacks = node_stacks(self.icons, self.texts, self.segs, OFF_CENTER)
        return self.loose_stacks[id(n["el"])]

    # --- fixed-answer fixes ------------------------------------------------------------
    def center_fix(self, t):
        """A label a few px off the center line of the icon right above it: center it."""
        for n in self.icons:
            if n["badge"]:
                continue
            x0, _, x1, _ = n["box"]
            cx = (x0 + x1) / 2
            if 3 < abs(t["cx"] - cx) <= OFF_CENTER and not len(t["el"]) and not t["title"] \
                    and any(o["el"] is t["el"] for o in self.off_center_stack(n)):
                el = t["el"]
                new_x = fnum(cx - t["off"][0])
                edits = [("attr", el, "x", new_x)]
                anchor = el.get("text-anchor", "start")
                set_anchor = ""
                if anchor != "middle":
                    edits.append(("attr", el, "text-anchor", "middle"))
                    set_anchor = ' text-anchor="middle"'
                return edits, (f"center {self.tdesc(t)} under {self.idesc(n)}: x={el.get('x')}→{new_x}"
                               f"{set_anchor}{self.local(t)}")
        return None

    def mask_fix(self, box, seg, pad=0.0):
        """Grow the white mask drawn after the line that covers part of box to cover it all —
        and everything else on top of that mask the same line crosses (the gateway icon and
        its label take one mask)."""
        cands = [m for m in self.masks if m["o"] > seg["o"] and boxes_overlap(m["box"], box)]
        if not cands:
            return None
        m = max(cands, key=lambda m: (min(m["box"][2], box[2]) - max(m["box"][0], box[0]))
                * (min(m["box"][3], box[3]) - max(m["box"][1], box[1])))
        mb = m["box"]
        need = (box[0] - pad, box[1], box[2] + pad, box[3])
        for item in self.icons + self.texts:
            ib = item["box"]
            if item["o"] > m["o"] and boxes_overlap(ib, mb) and seg_hits_box(seg["p"], seg["q"], shrink(ib)):
                tp = 4.0 if "s" in item else 0.0
                need = union(need, (ib[0] - tp, ib[1], ib[2] + tp, ib[3]))
        need = union(need, mb)
        need = (math.floor(need[0]), math.floor(need[1]), math.ceil(need[2]), math.ceil(need[3]))
        if max(mb[0] - need[0], mb[1] - need[1], need[2] - mb[2], need[3] - mb[3]) > 60:
            return None
        # Nothing else may vanish under the bigger mask: no line, icon or label drawn before it
        # that the old mask didn't already cover.
        for s in self.segs:
            if s["o"] < m["o"] and seg_hits_box(s["p"], s["q"], need) and not seg_hits_box(s["p"], s["q"], mb) \
                    and s is not seg and ref_id(s) != ref_id(seg):
                return None
        for i in self.icons + self.texts:
            if i["o"] < m["o"] and boxes_overlap(i["box"], need) and not boxes_overlap(i["box"], mb):
                return None
        el, (ox, oy) = m["el"], m["off"]
        vals = {"x": need[0] - ox, "y": need[1] - oy, "width": need[2] - need[0], "height": need[3] - need[1]}
        edits = [("attr", el, k, fnum(v)) for k, v in vals.items() if abs(num(el.get(k)) - v) > 1e-6]
        if not edits:
            return None
        old = f"x={el.get('x')} y={el.get('y')} width={el.get('width')} height={el.get('height')}"
        new = " ".join(f"{k}={fnum(v)}" for k, v in vals.items())
        return edits, f"grow the white mask rect{self.el_id(el)} ({old}) to {new}{self.local(m)}"

    def endpoint_fix(self, s, i):
        """A connector end inside an icon: pull it back to 4px short of the icon's edge."""
        el = s["el"]
        tag = el.tag.replace(NS, "")
        box = i["box"]
        inner = shrink(box, 2.0)
        p, q = s["p"], s["q"]
        if contains(inner, (*q, *q), 0) and not contains(box, (*p, *p), 0) and s["i"] == s["n"] - 1:
            inside, outside, idx = q, p, s["i"] + 1
        elif contains(inner, (*p, *p), 0) and not contains(box, (*q, *q), 0) and s["i"] == 0:
            inside, outside, idx = p, q, 0
        else:
            return None
        # Where outside→inside enters the box.
        dx, dy = inside[0] - outside[0], inside[1] - outside[1]
        t0 = 0.0
        for pk, qk in ((-dx, outside[0] - box[0]), (dx, box[2] - outside[0]),
                       (-dy, outside[1] - box[1]), (dy, box[3] - outside[1])):
            if pk < 0:
                t0 = max(t0, qk / pk)
        # Connectors stop 4px short of the icon (the guide: E/2 + 4 from its center).
        length = math.hypot(dx, dy) or 1.0
        back = min(4.0, t0 * length)
        nx, ny = outside[0] + t0 * dx - back * dx / length, outside[1] + t0 * dy - back * dy / length
        mx, my = nx - inside[0], ny - inside[1]
        ox, oy = s["off"]
        if tag == "line":
            a = ("x2", "y2") if idx == 1 else ("x1", "y1")
            edits = [("attr", el, a[0], fnum(nx - ox)), ("attr", el, a[1], fnum(ny - oy))]
            which = "(x2,y2)" if idx == 1 else "(x1,y1)"
        elif tag == "polyline":
            edits = [("attr", el, "points", shift_points(el.get("points", ""), {idx}, mx, my))]
            which = "last point" if idx else "first point"
        else:
            return None
        return edits, (f"end {self.sdesc(s)} 4px short of {self.idesc(i)}: its {which} "
                       f"({fnum(inside[0] - ox)},{fnum(inside[1] - oy)})→({fnum(nx - ox)},{fnum(ny - oy)}){self.local(s)}")

    # --- per problem -------------------------------------------------------------------
    def hint(self, iss):
        h = self._hint(iss)
        if not h.text:
            if any(isinstance(v, dict) and "s" in v and (v["title"] or self.header_of(v)) for v in iss.ctx.values()):
                h.text = ("a container title stays on its box's header row (x = box.x + 12, + 32 beside a badge; "
                          f"baseline box.y + {K.TITLE_DY}; its CIDR line {CIDR_PITCH}px lower): move the other "
                          "element, or the box")
            else:
                h.text = "no single move found that clears it — move the other element or resize the box"
        return h

    def _hint(self, iss):
        c, k = iss.ctx, iss.kind
        for eid in key_ids(iss.key):
            if eid in self.settled:             # the move given for another problem of this element clears this too
                h = self.settled[eid]
                return Hint(h.text, edits=h.edits)
        fn = getattr(self, "h_" + k.lower().replace(" ", "_"))
        h = fn(iss, **c)
        if isinstance(h, str):
            h = Hint(h)
        return h

    def h_outside_cloud(self, iss, i, r):
        ob = (r[0], r[1], r[0] + r[2], r[1] + r[3])
        cands = []
        box = i["box"]
        for t in self.own_labels(i):
            box = union(box, t["box"])
        for dx, dy in ((math.floor(ob[0] - 16 - box[2]), 0), (math.ceil(ob[2] + 16 - box[0]), 0),
                       (0, math.floor(ob[1] - 16 - box[3])), (0, math.ceil(ob[3] + 16 - box[1]))):
            edits, text = self.move_icon(i, dx, dy)
            cands.append((abs(dx) + abs(dy), edits, text + f" (16px outside the AWS Cloud box, x={fnum(ob[0])}..{fnum(ob[2])})"))
        return self.pick(iss.key, cands)

    def cidr_under(self, t):
        return next((c for c in self.texts if BARE_CIDR.match(c["s"]) and abs(c["box"][0] - t["box"][0]) <= 1
                     and cidr_below(c["y"] - t["y"])), None)

    def h_title_offset(self, iss, t, r, base):
        dy = r[1] + base - t["y"]
        cidr = self.cidr_under(t)
        edits, _ = self.move_text(t, 0, dy, also=(cidr,) if cidr else ())
        el = t["el"]
        text = (f"set y={fnum(num(el.get('y')) + dy)} on {self.tdesc(t)} (was {el.get('y')}; its box top is "
                f"y={fnum(r[1] - t['off'][1])}, + {base})")
        if cidr:
            text += f" and y={fnum(num(cidr['el'].get('y')) + dy)} on its CIDR line {cidr['s']!r}"
        return Hint(text + self.local(t), edits)

    def h_repeated_point(self, iss, s):
        el = s["el"]
        if el.tag.replace(NS, "") != "polyline":
            return Hint(f"{self.sdesc(s)} has no length: give it its two real ends{self.local(s)}")
        vals = [v for v in re.split(r"[ ,]+", el.get("points", "").strip()) if v]
        pairs = [f"{vals[i]},{vals[i + 1]}" for i in range(0, len(vals) - 1, 2)]
        del pairs[s["i"] + 1]
        new = " ".join(pairs)
        return Hint(f'drop the repeated point: points="{new}" on {self.sdesc(s)}{self.local(s)} — then check the '
                    "route still runs where it should", edits=[("attr", el, "points", new)])

    def h_short_arrow(self, iss, s):
        (x1, y1), (x2, y2) = s["p"], s["q"]
        length = math.hypot(x2 - x1, y2 - y1)
        if length < 0.5:
            return Hint("re-route the line: its head piece has no length, so no move of its tail gives the "
                        f"arrowhead a direction (widen the gap between the nodes by {MIN_ARROW}px or more)")
        need = math.ceil(MIN_ARROW - length)
        heads = s.get("heads", {"end"})
        # Lengthen away from the arrowhead: move the far point of the head segment back.
        if "end" in heads and s["i"] == s["n"] - 1:
            tail, head, tail_idx = s["p"], s["q"], s["i"]
        else:
            tail, head, tail_idx = s["q"], s["p"], s["i"] + 1
        ux, uy = (tail[0] - head[0]) / (length or 1), (tail[1] - head[1]) / (length or 1)
        dx, dy = round(ux * need, 2), round(uy * need, 2)
        el = s["el"]
        tag = el.tag.replace(NS, "")
        ox, oy = s["off"]
        nt = f"({fnum(tail[0] + dx - ox)},{fnum(tail[1] + dy - oy)})"
        ot = f"({fnum(tail[0] - ox)},{fnum(tail[1] - oy)})"
        cands = []
        if tag == "polyline" and 0 < tail_idx < s["n"]:
            # The bend and the run before it move together, so the route stays orthogonal.
            prev = tail_idx - 1 if tail_idx == s["i"] else tail_idx + 1
            edits = [("attr", el, "points", shift_points(el.get("points", ""), {tail_idx, prev}, dx, dy))]
            text = (f"lengthen the head segment {fnum(length)}→{MIN_ARROW}px: move the bend {ot} to {nt} "
                    f"together with the run before it{self.local(s)} — or widen the gap between the nodes by {need}px")
            cands.append((need, edits, text))
        elif tag in ("line", "polyline"):
            if tag == "line":
                a = ("x1", "y1") if tail_idx == 0 else ("x2", "y2")
                edits = [("attr", el, a[0], fnum(tail[0] + dx - ox)), ("attr", el, a[1], fnum(tail[1] + dy - oy))]
            else:
                edits = [("attr", el, "points", shift_points(el.get("points", ""), {tail_idx}, dx, dy))]
            text = (f"lengthen it {fnum(length)}→{MIN_ARROW}px: move its tail {ot} to {nt}{self.local(s)} "
                    f"(or widen the gap between the nodes by {need}px)")
            cands.append((need, edits, text))
        return self.pick(iss.key, cands, fallback=f"widen the gap so the head segment grows by {need}px to {MIN_ARROW}px")

    def h_line_hugs_border(self, iss, s, b, d):
        (x1, y1), (x2, y2) = s["p"], s["q"]
        (bx, by), _ = b["p"], b["q"]
        vertical = abs(x1 - x2) < 0.5
        cur, line = (x1, bx) if vertical else (y1, by)
        sides = [1, -1] if d == 0 else [1 if cur > line else -1]
        cands = []
        for sign, extra in ((sign, extra) for sign in sides for extra in (0, 2, 4, 8, 12, 16, 24)):
            target = line + sign * (HUG_CLEAR + extra)
            delta = target - cur
            edits, text = self.move_run(s, delta if vertical else 0, 0 if vertical else delta)
            if edits:
                where = f"{'x' if vertical else 'y'}={fnum(target - (s['off'][0] if vertical else s['off'][1]))}"
                cands.append((abs(delta), edits, f"{text} ({where}, {HUG_CLEAR + extra}px from the border of "
                                                 f"{self.rdesc(b['el'])})"))
        return self.pick(iss.key, cands)

    def h_line_in_header(self, iss, s, r, band, how):
        vertical = abs(s["p"][0] - s["q"][0]) < 0.5
        i = 0 if vertical else 1
        cur = s["p"][i]
        cands = []
        for target in (band[i + 2] + LINE_CLEAR, band[i] - HUG_CLEAR):
            delta = target - cur
            edits, text = self.move_run(s, delta if vertical else 0, 0 if vertical else delta)
            if edits:
                cands.append((abs(delta), edits, text + f" (outside {self.rdesc(r[4])}'s header band)"))
        return self.pick(iss.key, cands)

    def h_loose_end(self, iss, s, pt):
        # layout.py's try: line adds "drop `trunk: true`" when the line is a trunk instance
        return ("draw the line on until it reaches the node it goes to or the line it merges into"
                + (" (in a layout spec: the edge's shape / from_side / to_side)" if self.engine else ""))

    def h_line_on_line(self, iss, s, o, d):
        """Give one of the two runs its own lane: shift it sideways off the other."""
        cands = []
        for k, run in enumerate((o, s)):           # the later-listed line first, then the other
            vertical = abs(run["p"][0] - run["q"][0]) < 0.5
            for rank, m in enumerate((HUG_CLEAR, 16, 24, 8)):     # 8: only when nothing wider is clean
                for sign in (1, -1):
                    dv = sign * m
                    edits, text = self.move_run(run, dv if vertical else 0, 0 if vertical else dv)
                    if edits:
                        cands.append((rank + 0.5 * k, edits, f"{text} (its own lane, {m}px off the other line)"))
        fallback = (f"give each flow its own lane, {HUG_CLEAR}px apart (in a layout spec: bend_x / bend_y on one "
                    "line, or `trunk: true` when the instances of a `.*` line are meant to merge)")
        return self.pick(iss.key, cands, fallback=fallback)

    def bring_inside(self, iss, run, side, r):
        """Move the runs of a connector that lie wholly past one side of the canvas (r None) or
        of box r back inside it, together (one edit per line), with the ends of the other
        lines that sit on them (a branch off a trunk, a bracket's stem, the next <line> of a
        route drawn in pieces). Returns (candidates, what, why none)."""
        box = canvas_box(self.canvas) if r is None else (r[0], r[1], r[0] + r[2], r[1] + r[3])
        k = SIDES.index(side)
        edge, inward, axis = box[k], (1 if k < 2 else -1), k % 2      # axis 0: x, 1: y
        past = (lambda v: (edge - v) * inward >= 0) if r is None else (lambda v: (edge - v) * inward > 0.5)
        out = [s for s in run if all(past(pt[axis]) for pt in (s["p"], s["q"]))
               and abs(s["p"][axis] - s["q"][axis]) < 0.5]
        what = (canvas_desc(self.canvas) if r is None else self.rdesc(r[4]))
        el = out[0]["el"] if out else None
        if not out or el.tag.replace(NS, "") not in ("line", "polyline"):
            return None, what, ""
        lines = {}                                  # id(element) -> its points, in order
        for sg in self.segs:
            if sg["kind"] == "connector":
                lines.setdefault(id(sg["el"]), [sg["el"], sg["off"], [sg["p"]]])[2].append(sg["q"])
        name = lambda eid, idx: self.sdesc_pts(lines[eid][0], lines[eid][1], lines[eid][2], idx)  # noqa: E731
        # the other lines' ends lying on a run that moves: (element id, point index, run)
        riders = []
        for eid, (oel, _, pts) in lines.items():
            if oel is el:
                continue
            for idx in (0, len(pts) - 1):
                on = next((sg for sg in out if on_seg(pts[idx], sg)), None)
                if on is None:
                    continue
                nb = pts[1] if idx == 0 else pts[-2]
                if abs(nb[1 - axis] - pts[idx][1 - axis]) >= 0.5:
                    # its end piece runs along the moving run: moving the end alone would bend it
                    return None, what, (f"{name(eid, idx)} ends on it, running along it: move both lines "
                                        "together")
                riders.append((eid, idx, on))
        margins = (12, 16, 20, 24, 32, 40, 48) if r is None else tuple(HUG_CLEAR + e for e in (0, 4, 8, 12, 16, 24, 32))
        cands = []
        span = (min(min(sg["p"][1 - axis], sg["q"][1 - axis]) for sg in out),
                max(max(sg["p"][1 - axis], sg["q"][1 - axis]) for sg in out))
        for m in margins:
            target = edge + inward * m
            shifts = {}                             # id(element) -> {point index: shift}
            for sg in out:                          # collinear runs share a point: shift it once
                for idx in (sg["i"], sg["i"] + 1):
                    shifts.setdefault(id(el), {})[idx] = target - sg["p"][axis]
            for eid, idx, sg in riders:
                shifts.setdefault(eid, {})[idx] = target - sg["p"][axis]
            # never onto (or next to) another flow's run, nor one an earlier hint moved there
            if self.lane_taken(axis, target, span, set(shifts)):
                continue
            # the pieces into the moved run keep their direction, the ends of the line its
            # MIN_ARROW (a U squeezed flat leaves a zero-length head: converge 420)
            if any(self.collapses(lines[eid][0], lines[eid][2], moves, axis, eid == id(el)) for eid, moves in shifts.items()):
                continue
            edits = []
            for eid, moves in shifts.items():
                oel = lines[eid][0]
                if oel.tag.replace(NS, "") == "line":
                    for idx, dv in moves.items():
                        a = ("x1", "y1", "x2", "y2")[2 * idx + axis]
                        edits.append(("attr", oel, a, fnum(num(oel.get(a)) + dv)))
                else:
                    pts = oel.get("points", "")
                    for dv in sorted(set(moves.values())):
                        idxs = {i for i, v in moves.items() if v == dv}
                        pts = shift_points(pts, idxs, dv if axis == 0 else 0, dv if axis == 1 else 0)
                    edits.append(("attr", oel, "points", pts))
            # a junction dot on the moved run (or at a rider's end) goes with it
            for d in self.icons:
                if not d.get("dot"):
                    continue
                on = next((sg for sg in out if on_seg(d["dot"], sg, 1.0)), None)
                if on is None and not any(math.hypot(d["dot"][0] - lines[eid][2][idx][0],
                                                     d["dot"][1] - lines[eid][2][idx][1]) <= 1.0
                                          for eid, idx, _ in riders):
                    continue
                a = ("cx", "cy")[axis]
                edits.append(("attr", d["el"], a, fnum(num(d["el"].get(a)) + target - d["dot"][axis])))
            dv0 = target - out[0]["p"][axis]
            _, text = self.move_run(out[0], *((dv0, 0) if axis == 0 else (0, dv0)), tail=False)
            more = f" (and its {len(out) - 1} other run{'s' if len(out) > 2 else ''} past that side)" if len(out) > 1 else ""
            ride = ""
            if riders:
                names = [name(eid, idx) for eid, idx, _ in riders]
                ride = (f", with the end{'s' if len(names) > 1 else ''} of {', '.join(names)} that "
                        f"sit{'' if len(names) > 1 else 's'} on it")
            v = target - out[0]["off"][axis]
            self.claims[id(edits)] = (axis, target, span)
            cands.append((m, edits, f"{text}{more}{ride} ({'xy'[axis]}={fnum(v)}, {m}px inside the {side} "
                                    f"{'edge' if r is None else 'border'} of {what})"))
        return cands, what, ""

    def lane_taken(self, axis, target, span, moving):
        """Is a run at `target` (on axis 0: x of a vertical run) spanning `span` within
        HUG_CLEAR of another connector's parallel run (not one of the moving elements), or of
        a run an earlier hint of this check moved there?"""
        for sg in self.segs:
            if sg["kind"] != "connector" or id(sg["el"]) in moving or abs(sg["p"][axis] - sg["q"][axis]) >= 0.5:
                continue
            lo, hi = sorted((sg["p"][1 - axis], sg["q"][1 - axis]))
            if abs(sg["p"][axis] - target) < HUG_CLEAR and min(hi, span[1]) - max(lo, span[0]) > ON_LINE_RUN:
                return True
        return any(a == axis and abs(v - target) < HUG_CLEAR and min(sp[1], span[1]) - max(sp[0], span[0]) > ON_LINE_RUN
                   for a, v, sp in self.claimed)

    @staticmethod
    def collapses(el, pts, moves, axis, main):
        """Would shifting points `moves` ({index: shift} along axis) of a line flatten or
        reverse a piece into them — or leave a head piece (on the moving line `main`: either
        end piece) under MIN_ARROW?"""
        new = [(p[0] + (moves.get(i, 0) if axis == 0 else 0), p[1] + (moves.get(i, 0) if axis == 1 else 0))
               for i, p in enumerate(pts)]
        last = len(pts) - 2
        for i in range(len(pts) - 1):
            if (i in moves) == (i + 1 in moves):
                continue
            d0, d1 = pts[i + 1][axis] - pts[i][axis], new[i + 1][axis] - new[i][axis]
            head = (i == 0 and el.get("marker-start")) or (i == last and el.get("marker-end"))
            need = MIN_ARROW if head or (main and i in (0, last)) else 0.5
            if abs(d0) >= 0.5 and (d0 * d1 <= 0 or abs(d1) < need):
                return True
        return False

    def sdesc_pts(self, el, off, pts, idx):
        """A line named by the piece at one of its ends (idx 0: its first, else its last)."""
        tag = el.tag.replace(NS, "")
        p, q = (pts[0], pts[1]) if idx == 0 else (pts[-2], pts[-1])
        ox, oy = off
        return (f"{tag}{self.el_id(el)} {'segment ' if tag == 'polyline' else ''}"
                f"({fnum(p[0] - ox)},{fnum(p[1] - oy)})→({fnum(q[0] - ox)},{fnum(q[1] - oy)})")

    def grow_text(self, side, d):
        """The viewBox alternative for a line past the right or bottom canvas edge: not for an
        engine draft (its spec sets the canvas), and with what it costs on a slide."""
        if side not in ("right", "bottom"):
            return ""
        if self.engine:
            return " — or, from the layout spec, let layout.py grow the room on that side (its try: line)"
        cw, ch = self.canvas[2:]                  # d is past the edge: the origin doesn't count
        w, h = (math.ceil(cw + d + 16), ch) if side == "right" else (cw, math.ceil(ch + d + 16))
        text = (f" — or grow the viewBox {'width' if side == 'right' else 'height'} to "
                f"{fnum(w if side == 'right' else h)} (and the white background rect)")
        small = K.smallest_text(slide_texts(self.root))
        if small and any(slide_fits(cw, ch, t, small[0]) and not slide_fits(w, h, t, small[0]) for t in (True, False)):
            text += (f"; on a 16:9 slide that takes the smallest text ({fnum(small[0])}px) under 10pt "
                     f"({slide_fit(small[0])}), so move the run instead")
        return text

    def h_line_off_canvas(self, iss, s, run, side, d, r, box_d=None):
        cands, what, why = self.bring_inside(iss, run, side, r)
        grow = "" if r is not None else self.grow_text(side, d)
        where = f"inside {what}" + (", where its ends are," if r is not None else "")
        fallback = (f"route {self.sdesc(s)} {where} with a bend between its two ends instead of a detour around "
                    f"the outside{f' ({why})' if why else ''} (in a layout spec: shape / bend_x / bend_y, or widen "
                    f"the gap between the ends){grow}")
        if not cands:
            return Hint(fallback)
        h = self.pick(iss.key, cands, fallback=fallback)
        self.claim(h)
        h.text += grow if grow and grow not in h.text else ""
        return h

    def h_line_leaves_box(self, iss, s, run, side, d, r):
        cands, what, why = self.bring_inside(iss, run, side, r)
        fallback = (f"route {self.sdesc(s)} inside {what}, where both of its ends are: a bend between them "
                    f"instead of a detour around the outside{f' ({why})' if why else ''} (in a layout spec: "
                    "shape / bend_x / bend_y, or widen the gap between the ends)")
        if not cands:
            return Hint(fallback)
        return self.claim(self.pick(iss.key, cands, fallback=fallback))

    def claim(self, h):
        """Remember where the hint's move puts its run, so a later hint keeps off it (two
        detours brought in by independent hints must not land on one lane)."""
        c = self.claims.get(id(h.edits)) if h.edits else None
        if c:
            self.claimed.append(c)
        return h

    def h_cidr_in_title(self, iss, t):
        el = t["el"]
        m = CIDR_IN.search(t["s"])
        cidr = m.group()
        rest = (t["s"][:m.start()] + " " + t["s"][m.end():])
        rest = re.sub(r"[(\[]\s*[)\]]", " ", rest)
        rest = re.sub(r"\s+", " ", rest).strip(" -–—·:,|/()[]")
        y = fnum(num(el.get("y")) + CIDR_PITCH)
        attrs = [("x", el.get("x") or "0"), ("y", y),
                 ("font-size", str(K.TEXT_CIDR.size)), ("fill", CIDR_COLOR.upper())]
        if el.get("text-anchor"):
            attrs.insert(2, ("text-anchor", el.get("text-anchor")))
        new = "<text " + " ".join(f'{k}="{v}"' for k, v in attrs) + f">{cidr}</text>"
        text = (f"set the title {self.tdesc(t)} to {rest!r} and add {new} right after it "
                f"(nested boxes then start at container.y + {NESTED_TOP_CIDR}){self.local(t)}")
        if not rest:
            return Hint(f"{self.tdesc(t)} is only a CIDR: title the box with its name and put {cidr!r} on its "
                        f'own line under it (same x, baseline {CIDR_PITCH}px lower, '
                        f'font-size="{K.TEXT_CIDR.size}" fill="{CIDR_COLOR.upper()}", '
                        f"no font-weight){self.local(t)}")
        if len(el):
            return Hint(text)
        return Hint(text, [("text", el, rest), ("insert", el, "text", attrs, cidr)])

    def h_cidr_off_header(self, iss, t, title):
        el = t["el"]
        auto, route = True, ""
        if title is None:
            # Its own title right above it, drifted sideways: put whichever of the two is off its
            # box's header x back in line.
            above = [h for h in self.texts if h["title"] and cidr_below(t["y"] - h["y"])
                     and abs(h["box"][0] - t["box"][0]) <= 80]
            for h in above:
                home = self.home_cand(h)
                if home:
                    return Hint(home[0][2], home[0][1])
        if title is None:
            # Under the title of the innermost container the CIDR sits in, if that title has none yet.
            inside = [r for r in self.rects if id(r[4]) in self.titles
                      and contains((r[0], r[1], r[0] + r[2], r[1] + r[3]), t["box"], 0)]
            route = (f" — or, if it is a route's destination, give it its target in the same label "
                     f"('{t['s']} → <target>') so it isn't a bare CIDR")
            if not inside:
                return f"put it right under its container's title (same x, baseline title.y + {CIDR_PITCH})" + route
            r = min(inside, key=lambda r: r[2] * r[3])
            title = self.titles[id(r[4])]
            # Only a CIDR still in its box's header row is surely that box's CIDR.
            if self.cidr_under(title) or t["y"] - r[1] > NESTED_TOP_CIDR:
                auto = False
        dx, dy = title["box"][0] - t["box"][0], title["y"] + CIDR_PITCH - t["y"]
        home = None if route else self.home_cand(title)
        if home:
            # The title drifted from its header slot: put it (and this CIDR under it) back.
            return Hint(home[0][2], home[0][1])
        edits = []
        parts = []
        for a, d in (("x", dx), ("y", dy)):
            if abs(d) > 1e-6:
                edits.append(("attr", el, a, fnum(num(el.get(a)) + d)))
                parts.append(f"{a}={el.get(a)}→{fnum(num(el.get(a)) + d)}")
        lead = f"if it is the CIDR of {title['s']!r}, " if route else ""
        text = (f"{lead}move {self.tdesc(t)} under {title['s']!r}: {', '.join(parts)} "
                f"(the title's x, baseline {CIDR_PITCH}px below its y){self.local(t)}")
        if route and self.cidr_under(title):
            text = f"{title['s']!r} already has a CIDR line; delete this one" + route
        else:
            text += route
        return Hint(text, edits if auto and edits else None)

    def h_cidr_color(self, iss, t):
        return Hint(f'set fill="{CIDR_COLOR.upper()}" on {self.tdesc(t)}', [("attr", t["el"], "fill", CIDR_COLOR.upper())])

    def h_glyph_step(self, iss, t):
        plain = re.sub(r"\s+", " ", CIRCLED.sub("", t["s"])).strip()
        return (f"set {self.tdesc(t)} to {plain!r} and number the step with a badge instead: "
                f'<circle r="{K.BADGE_R}"> in the step color + a white bold {K.TEXT_BADGE.size}px digit '
                f'(baseline cy + {K.BADGE_TEXT_DY})')

    def h_off_canvas(self, iss, t):
        vx, vy, cw, ch = self.canvas
        ex, ey = vx + cw, vy + ch                   # the right and bottom edges
        x0, y0, x1, y1 = t["box"]
        dx = math.ceil(vx + 4 - x0) if x0 < vx else math.floor(ex - 4 - x1) if x1 > ex else 0
        dy = math.ceil(vy + 4 - y0) if y0 < vy else math.floor(ey - 4 - y1) if y1 > ey else 0
        grow = []
        if x1 > ex:
            grow.append(f"width {fnum(cw)}→{math.ceil(x1 + 4 - vx)}")
        if y1 > ey:
            grow.append(f"height {fnum(ch)}→{math.ceil(y1 + 4 - vy)}")
        alt = f" — or grow the viewBox {' and '.join(grow)} (and the white background rect)" if grow else ""
        edits, text = self.move_text(t, dx, dy)
        return self.pick(iss.key, [(abs(dx) + abs(dy), edits, text + alt)])

    def h_badge_off_canvas(self, iss, i):
        x0, y0, x1, y1 = i["ink_box"]
        vx, vy, cw, ch = self.canvas
        grow = []
        if x1 > vx + cw:
            grow.append(f"width {fnum(cw)}→{math.ceil(x1 - vx)}")
        if y1 > vy + ch:
            grow.append(f"height {fnum(ch)}→{math.ceil(y1 - vy)}")
        if grow:
            return f"grow the viewBox {' and '.join(grow)} and the white background rect to contain the whole badge"
        return "move the whole badge and its digit inside the viewBox, including half its stroke width"

    def h_bad_viewbox(self, iss):
        return ('write the root <svg> viewBox as 4 numbers "min-x min-y width height" (spaces and/or '
                'commas between them), width and height above 0 — the white background rect\'s box')

    def h_small_text(self, iss, t):
        return Hint(f'set font-size="{MIN_FONT}" on {self.tdesc(t)} (was {t["el"].get("font-size") or "unset"})',
                    [("attr", t["el"], "font-size", str(MIN_FONT))])

    def h_line_over_text(self, iss, t, s):
        pad = 4.0 if s["kind"] == "border" else 0.0
        mf = self.mask_fix(t["box"], s, pad)
        if mf:
            return Hint(mf[1], mf[0])
        if s["kind"] == "border":
            for i in self.icons:
                if not i["badge"] and any(o["el"] is t["el"] for o in self.own_labels(i)):
                    gm = self.gateway_mask(i, s)
                    if gm:
                        return gm
            gap = BORDER_CLEAR if t["title"] else LABEL_CLEAR
            cands = self.text_cands(t, seg_box(s), gap)
        else:
            cands = self.text_cands(t, seg_box(s), LINE_CLEAR) + self.run_cands(s, t["box"], LINE_CLEAR)
        return self.pick(iss.key, cands)

    def header_of(self, t):
        """(title, box rect, CIDR line or None) when t is a container's title or its CIDR line."""
        title = t
        if BARE_CIDR.match(t["s"]):
            title = next((h for h in self.texts if h["title"] and abs(h["box"][0] - t["box"][0]) <= 1
                          and cidr_below(t["y"] - h["y"])), None)
        if not title or not title["title"]:
            return None
        owner = next((r for r in self.rects if self.titles.get(id(r[4]), {}).get("el") is title["el"]), None)
        if owner is None:
            return None
        return title, owner, self.cidr_under(title)

    def push_down(self, t, s, bottom, start=None):
        """Move the nested box whose top border s sits under a header down far enough."""
        hy = s["p"][1]
        el = s["el"]
        head = self.header_of(t)
        need = math.ceil(bottom + HEADER_CLEAR - hy)
        goal = ""
        if head:
            title, owner, cidr = head
            start = start or (NESTED_TOP_CIDR if cidr else NESTED_TOP)
            need = max(need, math.ceil(owner[1] + start - hy))
            goal = f" (nested boxes start at the y of the box titled {title['s']!r} + {start} = {fnum(owner[1] + start - s['off'][1])})"
        return (f"move {self.rdesc(el)} down {need}px to y={fnum(num(el.get('y')) + need)} with everything inside it"
                f"{goal}, or move the top of the box titled {(head[0] if head else t)['s']!r} up {need}px"
                f"{self.local(s)}")

    def h_header_clearance(self, iss, t, s, cidr, start, bottom):
        return self.push_down(t, s, bottom, start)

    def h_text_at_border(self, iss, t, s, clear):
        mf = self.mask_fix(t["box"], s, 4.0)
        if mf:
            return Hint(mf[1], mf[0])
        (x1, y1), (x2, y2) = s["p"], s["q"]
        if self.header_of(t) and abs(y1 - y2) < 0.5 and y1 > t["y"]:
            # A header line stays put: the box under it moves.
            return self.push_down(t, s, t["box"][3])
        return self.pick(iss.key, self.text_cands(t, seg_box(s), clear))

    def h_line_near_text(self, iss, t, s):
        cands = self.text_cands(t, seg_box(s), LINE_CLEAR) + self.run_cands(s, t["box"], LINE_CLEAR)
        return self.pick(iss.key, cands)

    def h_service_as_text(self, iss, t, phrase, ref):
        # Centering an off-center line of a stack makes it that node's label — only when the
        # re-check agrees (a side label beside a stem off the stack centers onto that stem).
        cf = self.center_fix(t)
        if cf:
            ok, new = self.trial(cf[0], iss.key)
            if ok and not new:
                return Hint(cf[1] + " (then it reads as that icon's node label)", cf[0])
        rest = re.sub(r"\s+", " ", t["s"].replace(phrase, " ")).strip(" -·,()→")
        keep = f" and keep only {rest!r} on the connector" if rest else " and drop the connector label"
        return (f'draw {phrase!r} as a node: <image href="bundle:{ref}" width="48" height="48"/> on this '
                f"connector with {phrase!r} as its label {NODE_LABEL_DY}px below it{keep}")

    def gateway_mask(self, i, s):
        """An icon centered on a container border sits there on purpose (IGW/VGW on the VPC
        edge): the fix is the white mask of the guide, mask_w = max(S, label width + 8),
        mask_h = S + the document mask_extra (+ SUB_PITCH per extra label line), down to the
        last label's glyph bottom at least."""
        (x1, y1), (x2, y2) = s["p"], s["q"]
        x0, y0, xe, ye = i["box"]
        cx, cy = (x0 + xe) / 2, (y0 + ye) / 2
        if not ((abs(x1 - x2) < 0.5 and abs(x1 - cx) <= 2) or (abs(y1 - y2) < 0.5 and abs(y1 - cy) <= 2)):
            return None
        labels = self.own_labels(i)
        size = xe - x0
        tw = max((t["box"][2] - t["box"][0] for t in labels), default=0)
        mw = max(size, math.ceil(tw + K.MASK_TEXT_PAD))
        mh = size + K.MODES["document"].mask_extra + SUB_PITCH * max(0, len(labels) - 1)
        mh = max(mh, math.ceil(max((t["box"][3] for t in labels), default=y0) - y0 - 1e-9))
        ox, oy = i["off"]
        mask = (f'<rect x="{fnum(cx - mw / 2 - ox)}" y="{fnum(y0 - oy)}" width="{fnum(mw)}" '
                f'height="{fnum(mh)}" fill="#FFFFFF"/>')
        return (f"{self.idesc(i)} sits on the border on purpose (a gateway): add the mask {mask} after the "
                f"border's rect and before the icon{self.local(i)}")

    def h_line_over_icon(self, iss, i, s):
        mf = self.mask_fix(i["box"], s)
        if mf:
            return Hint(mf[1], mf[0])
        if s["kind"] == "connector":
            ef = self.endpoint_fix(s, i)
            if ef:
                return Hint(ef[1], ef[0])
            return self.pick(iss.key, self.run_cands(s, i["box"], LINE_CLEAR))
        # A container border through the icon.
        gm = self.gateway_mask(i, s)
        if gm:
            return gm
        return self.pick(iss.key, self.icon_cands(i, seg_box(s), ICON_CLEAR))

    def h_badge_near_icon(self, iss, g, n):
        return self.pick(iss.key, self.icon_cands(n, g["box"], ICON_CLEAR))

    def h_text_near_icon(self, iss, t, n, clear):
        cf = self.center_fix(t)
        if cf:
            return Hint(cf[1], cf[0])
        return self.pick(iss.key, self.text_cands(t, n["box"], clear))

    def h_text_overlap(self, iss, a, b=None, i=None):
        if i is not None:
            x0, _, x1, y1 = i["box"]
            cx = (x0 + x1) / 2
            if abs(a["cx"] - cx) <= OFF_CENTER and a["y"] > (i["box"][1] + y1) / 2 and not len(a["el"]) \
                    and not a["title"]:
                # Its own label, too high or off-center: centered, baseline icon bottom + NODE_LABEL_DY.
                el = a["el"]
                dy = y1 + NODE_LABEL_DY - a["y"]
                sub = [c for c in self.own_labels(i) if c["el"] is not a["el"] and c["y"] > a["y"]]
                edits, _ = self.move_text(a, 0, dy, also=tuple(sub))
                text = f"set y={fnum(num(el.get('y')) + dy)} on {self.tdesc(a)} (icon bottom + {NODE_LABEL_DY})"
                if sub:
                    text += f", moving {', '.join(repr(c['s']) for c in sub)} {direction(0, dy)} with it"
                if abs(a["cx"] - cx) > 3:
                    edits.append(("attr", el, "x", fnum(cx - a["off"][0])))
                    if el.get("text-anchor", "start") != "middle":
                        edits.append(("attr", el, "text-anchor", "middle"))
                    text += f', x={fnum(cx - a["off"][0])} text-anchor="middle"'
                return Hint(text + self.local(a), edits)
            return self.pick(iss.key, self.text_cands(a, i["box"], ICON_CLEAR))
        return self.pick(iss.key, self.text_cands(a, b["box"], TEXT_GAP) + self.text_cands(b, a["box"], TEXT_GAP))

    def h_text_too_close(self, iss, a, b):
        return self.pick(iss.key, self.text_cands(a, b["box"], TEXT_GAP) + self.text_cands(b, a["box"], TEXT_GAP))

    # --- the fixed-answer pass ------------------------------------------------------------
    def plan(self, auto_only=False):
        """Hints for every problem, then the auto fixes that hold up, applied one by one to the
        tree (each re-checked against the state the earlier ones left). Returns
        [(issue, hint)], [(issue, hint)] accepted."""
        previous = self.auto_only
        self.auto_only = auto_only
        try:
            hints = [(iss, self.hint(iss)) for iss in self.issues]
        finally:
            self.auto_only = previous
        accepted = []
        for iss, h in hints:
            if not h.auto:
                continue
            if any(id(e[1]) not in self.order for e in h.auto):
                h.note = "not auto-fixed: it edits an element added by another fix"
                continue
            if iss.key not in self.keys:
                h.note = "cleared by an earlier fix"
                accepted.append((iss, h))
                continue
            ok, new = self.trial(h.auto, iss.key)
            if ok and not new:
                apply_tree(self.root, h.auto)
                self.keys = {i.key for i in run_checks(self.root)}
                accepted.append((iss, h))
            else:
                h.note = ("not auto-fixed: " + (f"then {new[0].msg.strip()}" if new else "it doesn't clear it"))
                h.auto = None
        return hints, accepted


def shift_points(points, idxs, dx, dy):
    """Shift the given point indexes of a points="..." string, keeping its other text as is."""
    out, last = [], 0
    for k, m in enumerate(NUMBER.finditer(points)):
        pi, axis = divmod(k, 2)
        v = m.group()
        if pi in idxs:
            v = fnum(float(v) + (dx if axis == 0 else dy))
        out.append(points[last:m.start()] + v)
        last = m.end()
    return "".join(out) + points[last:]


def report(hints, accepted):
    ok_ids = {id(h) for _, h in accepted if h.note != "cleared by an earlier fix"}
    lines = []
    for iss, h in hints:
        lines.append(iss.msg)
        text = h.text
        if id(h) in ok_ids:
            text += "  [--fix]"
        elif h.note:
            text += f"  ({h.note})"
        if text:
            lines.append(f"  fix: {text}")
    n_auto = len(ok_ids)
    return lines, n_auto


def run_file(path, fix):
    """Check (and with fix, repair) one file. Returns (lines, problems left)."""
    out, fixed = [], []
    for n in range(6 if fix else 1):
        data = Path(path).read_bytes()
        adv = Advisor(ET.fromstring(data), engine=b"generated by layout.py" in data[:2000])
        hints, accepted = adv.plan() if adv.issues else ([], [])
        real = [(iss, h) for iss, h in accepted if h.note != "cleared by an earlier fix"]
        if not fix or not real or n == 5:
            break
        write_edits(path, data, adv.order, [e for _, h in real for e in h.auto])
        fixed += [f"  {iss.msg.strip()}\n    → {h.text}" for iss, h in real]
    if fix:
        if fixed:
            out.append(f"Fixed {len(fixed)}:")
            out += fixed
        elif hints:
            out.append("Nothing to fix automatically.")
        if fixed and hints:
            out.append("Still to fix:")
    lines, n_auto = report(hints, accepted)
    out += lines
    if hints:
        out.append(f"{len(hints)} problem{'s' if len(hints) != 1 else ''} ({n_auto} auto-fixable with --fix)")
    else:
        out.append("Layout OK")
    return out, len(hints)


def main():
    args = sys.argv[1:]
    fix = "--fix" in args
    files = [a for a in args if a != "--fix"]
    if not files or any(a.startswith("--") for a in files):
        print(__doc__)
        sys.exit(1)
    bad = 0
    for f in files:
        lines, n = run_file(f, fix)
        if len(files) > 1:
            print(f"== {f}")
        print("\n".join(lines), flush=True)
        bad += n
    if bad:
        sys.exit(1)


register_checker(sys.modules[__name__])

if __name__ == "__main__":
    main()
