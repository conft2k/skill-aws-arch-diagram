"""The typography of v1.1 (node labels 14px, every other text 12px), for the tests that
reproduce a drawing made with it pixel by pixel.

v1.2 draws all text at 0.86× of these sizes, and its offsets follow from the sizes
(layout_const.text_slots: glyph + a fixed gap). At these sizes text_slots gives the tables
below exactly. Under a text_scale v1.1 multiplied every offset by the factor instead, and
three frozen drawings were made that way, so inside the scope `v11_slots` stands in for
text_slots: the tables × the factor, as v1.1's font_context did.
The frozen example drawings (tests/fixtures/examples-91062e1) and the coordinates the
solver, router, note and model tests were written against come from the sizes below, so
those tests run inside `scope()`: they check the engine's arithmetic, not the base sizes.
What a draft looks like with today's sizes is covered by the corpus and by the tests that
read layout_const.

    class SomeTest(legacy_type.TestCase): ...      # every test of the class, either runner
    with legacy_type.scope(): ...                  # or one scenario
"""
import sys
import unittest
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import layout_const as K        # noqa: E402
import layout_text as T         # noqa: E402
import layout_note              # noqa: E402,F401  (font_context sets its SIZE only when it is loaded)
import check_layout             # noqa: E402  (caches header metrics at import: load it outside the scope)

LENGTHS = dict(
    NODE_LABEL_DY=18, SUB_PITCH=16, TEXT_TITLE_SIZE=14, TITLE_DY=18, CLOUD_TITLE_DY=22, CIDR_DY=34,
    BADGE_R=10, BADGE_DY=14, BADGE_TEXT_DY=4, VBADGE_DX=22,
    PANEL_FIRST=26, PANEL_PITCH=24, PANEL_LAST=18, PANEL_BADGE_CX=38, PANEL_HOP_X=56,
    PANE_FIRST_CY=22, PANE_BADGE_CX=38, PANE_HOP_X=56, PANE_DESC_DY=20, PANE_DESC_PITCH=16,
    PANE_WRAP_INSET=52, PANE_NEXT_HOP=28, PANE_END=14,
    LINES_BADGE_DX=10, LINES_TEXT_DX=28, LINES_FIRST_CY=18, LINES_TEXT_ONLY_DY=17,
    LINES_ROW_PITCH=24, LINES_TEXT_PITCH=16, LINES_END=4,
)
SIZES = dict(TEXT_NODE=14, TEXT_SUB=12, TEXT_CLOUD_TITLE=15, TEXT_CIDR=12, TEXT_PROTO=12, TEXT_VERB=12,
             TEXT_HOP=12, TEXT_NOTE=12, TEXT_BADGE=12)
GROUP_TOPS = {      # type: (top_box, top_icon), each (document, slide)
    "cloud": ((40, 34), (40, 34)), "account": ((30, 30), (30, 28)), "region": ((32, 30), (32, 30)),
    "az": ((30, 30), (32, 28)), "vpc": ((30, 30), (32, 28)), "public": ((30, 30), (32, 28)),
    "private": ((30, 30), (32, 28)), "sg": ((30, 30), (28, 28)), "asg": ((30, 30), (30, 28)),
    "ec2contents": ((30, 30), (30, 28)), "spotfleet": ((30, 30), (30, 28)), "beanstalk": ((30, 30), (30, 28)),
    "onprem": ((30, 30), (34, 30)), "server": ((30, 30), (34, 30)), "generic": ((30, 30), (32, 30)),
    "sfn": ((30, 30), (30, 28)), "cloudwan": ((30, 30), (30, 28)),
}
MODES = {"document": dict(mask_extra=24, label_bottom=12, label_above=9, label_below=16),
         "slide": dict(mask_extra=22, label_bottom=12, label_above=9, label_below=16)}
CIDR_TOP_BOX, CIDR_TOP_ICON = (46, 46), (50, 46)
MEDIA = dict(MIN_FONT=12, SLIDE_MAX_W=1108, SLIDE_MAX_H={True: 540, False: 600},
             DOCUMENT_TARGET_PX=11, DOCUMENT_FLOOR_PX=9)


def label_size(S: float = K.S_DEFAULT) -> int:
    return max(12, int(round(0.3 * S)))


def v11_slots(**sizes) -> dict:
    """What v1.1 used at the text scale now in force: every offset × the factor."""
    factor = T._KEY[0] if isinstance(T._KEY[0], float) else 1.0
    r = lambda v: T.rounded(v, factor)              # noqa: E731
    slots = {name: r(v) for name, v in LENGTHS.items() if name != "TEXT_TITLE_SIZE"}
    slots["BADGE_DY"] = slots["BADGE_R"] + LENGTHS["BADGE_DY"] - LENGTHS["BADGE_R"]
    slots["VBADGE_DX"] = slots["BADGE_R"] + LENGTHS["VBADGE_DX"] - LENGTHS["BADGE_R"]
    grown = sizes["proto"] - SIZES["TEXT_PROTO"]
    slots.update(
        CIDR_TOP_BOX=tuple(r(v) for v in CIDR_TOP_BOX), CIDR_TOP_ICON=tuple(r(v) for v in CIDR_TOP_ICON),
        GROUP_TOPS={t: tuple(tuple(r(v) for v in pair) for pair in tops) for t, tops in GROUP_TOPS.items()},
        MODES={name: dict(mask_extra=r(m["mask_extra"]), label_bottom=r(m["label_bottom"]),
                          label_above=m["label_above"] + K.GLYPH_DESCENT * grown,
                          label_below=m["label_below"] + K.GLYPH_ASCENT * grown) for name, m in MODES.items()})
    return slots


_ACTIVE = False


@contextmanager
def scope():
    """Draw and check with the v1.1 sizes; every value is put back on exit."""
    global _ACTIVE
    if _ACTIVE:
        yield
        return
    with T._LOCK:
        assert T._KEY == (1.0, ()), "legacy_type.scope() starts outside any text scale"
        saved = []

        def set_(obj, name, value):
            saved.append((obj, name, getattr(obj, name)))
            setattr(obj, name, value)

        try:
            set_(T, "_STYLES", {name: replace(style, size=SIZES[name]) for name, style in T._STYLES.items()})
            set_(T, "_TITLE", LENGTHS["TEXT_TITLE_SIZE"])
            set_(T, "_LABEL_SIZE", label_size)
            assert v11_slots(proto=SIZES["TEXT_PROTO"]) == dict(K.text_slots(
                node=14, sub=12, title=14, cloud=15, cidr=12, proto=12, badge=12, note=12), LINES_END=K.LINES_END)
            set_(K, "text_slots", v11_slots)
            for name, value in MEDIA.items():
                set_(K, name, value)
            set_(check_layout, "MIN_FONT", MEDIA["MIN_FONT"])
            set_(check_layout, "GROUP_BADGE_MIN", 2 * LENGTHS["BADGE_R"] + 1)
            for function in (K.slide_pt, K.slide_max, check_layout.slide_fit, check_layout.slide_fits):
                set_(function, "__defaults__", function.__defaults__[:-1] + (MEDIA["MIN_FONT"],))
            T._KEY = ("v1.1", ())           # not (1.0, ()): font_context then writes the bases above into K
            _ACTIVE = True
            with T.font_context(1.0):
                yield
        finally:
            _ACTIVE = False
            for obj, name, value in reversed(saved):
                setattr(obj, name, value)
            T._KEY = (1.0, ())


class TestCase(unittest.TestCase):
    """A TestCase whose tests run inside scope(), under unittest and under pytest alike."""

    def run(self, result=None):
        with scope():
            return super().run(result)
