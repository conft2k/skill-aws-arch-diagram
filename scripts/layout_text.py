"""Scoped typography for a complete layout/check pass.

The engine and checker share layout_const. Scaling those metrics together lets the
existing solvers reserve room for larger glyphs, including note wrapping and badges.
The scope restores every value, even after a rejected solve. CLI/corpus renders are
serialized within a process; corpus parallelism uses separate worker processes.
"""
from __future__ import annotations

import math
import sys
import threading
from contextlib import contextmanager
from dataclasses import replace
from functools import wraps

import layout_const as K

_LOCK = threading.RLock()
_KEY = (1.0, ())
# The text sizes scale; every offset and slot that holds text follows from the scaled sizes
# (layout_const.text_slots: glyph + a fixed gap), so icon sizes, canvas margins, routing
# clearances and the gaps around text stay as they are.
_STYLES = {name: value for name, value in vars(K).items() if isinstance(value, K.TextStyle)}
_TITLE = K.TEXT_TITLE_SIZE
_GROUPS = K.GROUP_STYLES
_MODES = K.MODES
_LABEL_SIZE = K.label_size
_CHECKERS = []


def register_checker(module):
    """The checker may run as check_layout or as __main__; both cache header metrics."""
    if module not in _CHECKERS:
        _CHECKERS.append(module)


def rounded(value: float, factor: float) -> int:
    return max(1, math.floor(value * factor + 0.5))


def font_size(value: float, factor: float, steps=()) -> int:
    """Fixed scaling rounds once; automatic passes round the previous integer size."""
    if not steps:
        return rounded(value, factor)
    for step in steps:
        value = rounded(value, step)
    return value


def svg_steps(root):
    try:
        steps = tuple(float(v) for v in root.get("data-text-steps", "").split(",") if v)
        return steps if all(math.isfinite(v) and v > 0 for v in steps) else ()
    except ValueError:
        return ()


def svg_factor(root) -> float:
    """Invalid/untrusted SVG metadata never controls the checker's metrics."""
    try:
        value = float(root.get("data-text-scale", "1"))
        return value if math.isfinite(value) and value > 0 else 1.0
    except (ValueError, TypeError):
        return 1.0


@contextmanager
def font_context(factor: float, steps=()):
    """Use one font multiplier consistently through solve, draw and check."""
    global _KEY
    with _LOCK:
        key = (factor, tuple(steps))
        if key == _KEY:
            yield
            return
        changed = []

        def set_(obj, name, value):
            changed.append((obj, name, getattr(obj, name)))
            setattr(obj, name, value)

        previous = _KEY
        try:
            _KEY = key
            sizes = {name: font_size(style.size, factor, steps) for name, style in _STYLES.items()}
            title = font_size(_TITLE, factor, steps)
            for name, style in _STYLES.items():
                set_(K, name, replace(style, size=sizes[name]))
            set_(K, "TEXT_TITLE_SIZE", title)
            set_(K, "label_size", lambda size=K.S_DEFAULT: font_size(_LABEL_SIZE(size), factor, steps))
            slots = K.text_slots(node=sizes["TEXT_NODE"], sub=sizes["TEXT_SUB"], title=title,
                                 cloud=sizes["TEXT_CLOUD_TITLE"], cidr=sizes["TEXT_CIDR"],
                                 proto=sizes["TEXT_PROTO"], badge=sizes["TEXT_BADGE"], note=sizes["TEXT_NOTE"])
            tops, modes = slots.pop("GROUP_TOPS"), slots.pop("MODES")
            for name, value in slots.items():
                set_(K, name, value)
            set_(K, "GROUP_STYLES", {name: replace(st, top_box=tops[name][0], top_icon=tops[name][1])
                                     for name, st in _GROUPS.items()})
            set_(K, "MODES", {name: replace(mode, **modes[name]) for name, mode in _MODES.items()})
            note = sys.modules.get("layout_note")
            if note is not None:
                set_(note, "SIZE", K.TEXT_NOTE.size)
                set_(note.wrap, "__defaults__", (K.TEXT_NOTE.size,))
            for checker in _CHECKERS:
                # check_layout caches these values at import time.
                for name in ("NODE_LABEL_DY", "SUB_PITCH"):
                    set_(checker, name, getattr(K, name))
                for name, value in {
                    "TITLE_SIZES": (K.TEXT_TITLE_SIZE, K.TEXT_CLOUD_TITLE.size),
                    "TITLE_ROW": K.CLOUD_TITLE_DY + 4,
                    "CIDR_PITCH": K.CIDR_DY - K.TITLE_DY,
                    "NESTED_TOP": min(v for st in K.GROUP_STYLES.values() for v in st.top_box),
                    "NESTED_TOP_CIDR": max(K.CIDR_TOP_BOX),
                    "STACK_REACH": K.NODE_LABEL_DY + K.SUB_PITCH + 10,
                    "STACK_STEP": K.SUB_PITCH + 4,
                }.items():
                    set_(checker, name, value)
            yield
        finally:
            for obj, name, value in reversed(changed):
                setattr(obj, name, value)
            _KEY = previous


def scaled_svg(function):
    """Wrap a checker entry point whose first argument is an SVG root."""
    @wraps(function)
    def wrapped(root, *args, **kwargs):
        with font_context(svg_factor(root), svg_steps(root)):
            return function(root, *args, **kwargs)
    return wrapped


def scaled_spec(function):
    """Wrap a rule checker whose first argument is an expanded spec."""
    @wraps(function)
    def wrapped(spec, *args, **kwargs):
        with font_context(getattr(spec, "font_factor", 1.0), getattr(spec, "font_steps", ())):
            return function(spec, *args, **kwargs)
    return wrapped


def scaled_advisor(cls):
    """Keep direct Advisor calls and CLI fixes in the SVG's typography scope."""
    for name, function in list(vars(cls).items()):
        if isinstance(function, (staticmethod, classmethod)) or not callable(function):
            continue
        @wraps(function)
        def wrapped(self, *args, _function=function, _name=name, **kwargs):
            root = (args[0] if args else kwargs["root"]) if _name == "__init__" else self.root
            with font_context(svg_factor(root), svg_steps(root)):
                return _function(self, *args, **kwargs)
        setattr(cls, name, wrapped)
    return cls
