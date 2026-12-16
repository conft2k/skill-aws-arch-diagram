"""Text fit at the reader's slide/page size, and opt-in/out layout scaling."""
import sys
import copy
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import layout_const as K
import layout
import layout_spec
import layout_text


COLUMN = K.DOCUMENT_COLUMN_PX
# a canvas on which the smallest text (MIN_FONT) comes out under the floor, and the column gap that draws it
WIDE = round(1034 * COLUMN / 760)
assert K.MIN_FONT * COLUMN / WIDE < K.DOCUMENT_FLOOR_PX
SUB, NODE = K.TEXT_SUB.size, K.TEXT_NODE.size


@pytest.mark.parametrize("width,size,actual", [
    (COLUMN - 94, 12, 12), (COLUMN, 11, 11), (2 * COLUMN, 22, 11), (2 * COLUMN, 18, 9),
    (COLUMN + 1020, 12, 12 * COLUMN / (COLUMN + 1020)),
])
def test_document_effective_text(width, size, actual):
    value, unit, target, floor = K.effective_text("document", width, 100, size, True)
    assert value == pytest.approx(actual)
    assert (unit, target, floor) == ("px", K.DOCUMENT_TARGET_PX, K.DOCUMENT_FLOOR_PX)


@pytest.mark.parametrize("title", [True, False])
def test_slide_effective_text(title):
    value, unit, target, floor = K.effective_text("slide", 1200, 700, 12, title)
    assert value == K.slide_pt(1200, 700, title, 12)
    assert (unit, target, floor) == ("pt", K.SLIDE_MIN_PT, K.SLIDE_FLOOR_PT)


@pytest.mark.parametrize("title", [True, False])
@pytest.mark.parametrize("boundary", [8, 10])
def test_slide_threshold_boundaries(title, boundary):
    width = K.SLIDE_AVAIL_W_PT * 12 / boundary
    height = K.SLIDE_AVAIL_H_PT[title] * 12 / boundary
    assert K.effective_text("slide", width, height, 12, title)[0] == pytest.approx(boundary)


def wide_spec(mode="document"):
    return {"name": "wide", "mode": mode, "cols": ["a", {"id": "b", "min_gap_before": WIDE - 84}],
            "rows": ["main"],
            "nodes": [{"id": "a", "icon": "service/AWS-Lambda", "label": "First", "sub": "Details",
                       "at": ["a", "main"]},
                      {"id": "b", "icon": "service/AWS-Lambda", "label": "Second", "sub": "Details",
                       "at": ["b", "main"]}]}


def test_large_document_enlarges_toward_target(tmp_path):
    sp = layout_spec.load(wide_spec())
    before = layout.render_checked(sp, "wide.yaml", tmp_path / "round.svg")
    after = layout.render_readable(sp, "wide.yaml", tmp_path / "round.svg")
    old = layout.drawn_text(sp, before[1])[0][0]
    new = layout.drawn_text(after[0].spec, after[1])[0][0]
    assert old < K.DOCUMENT_FLOOR_PX
    assert new > old
    assert new >= K.DOCUMENT_TARGET_PX - 0.5
    assert not after[3]


def test_small_example_and_off_are_byte_identical(tmp_path):
    for sp in (layout_spec.load(ROOT / "docs/examples/specs/example.layout.yaml"),
               layout_spec.load({**wide_spec(), "text_scale": "off"})):
        before = layout.render_checked(sp, "same.yaml", tmp_path / "round.svg")
        after = layout.render_readable(sp, "same.yaml", tmp_path / "round.svg")
        assert before[1] == after[1]
        assert after[0].spec.font_factor == 1


def test_slide_enlarges_and_fixed_multiplier_does_not_retry(tmp_path):
    document = wide_spec("slide")
    document["cols"][1]["min_gap_before"] = 1300
    sp = layout_spec.load(document)
    before = layout.render_checked(sp, "wide.yaml", tmp_path / "round.svg")
    after = layout.render_readable(sp, "wide.yaml", tmp_path / "round.svg")
    assert layout.drawn_text(after[0].spec, after[1])[0][0] > layout.drawn_text(sp, before[1])[0][0]
    fixed = layout_spec.load({**document, "text_scale": 1.5})
    result = layout.render_readable(fixed, "wide.yaml", tmp_path / "round.svg")
    assert result[0].spec.font_factor == 1.5
    assert {int(t.get("font-size")) for t in ET.fromstring(result[1]).iter()
            if t.tag.endswith("}text")} == {layout_text.rounded(SUB, 1.5), layout_text.rounded(NODE, 1.5)}


@pytest.mark.parametrize("scale,expected", [("auto", None), (1.5, 24), ("off", 16)])
def test_raw_default_font_scales_with_nodes(tmp_path, scale, expected):
    document = {**wide_spec(), "text_scale": scale,
                "raw": [{"layer": "above", "svg": '<text x="400" y="60">Raw annotation</text>'}]}
    sp = layout_spec.load(document)
    result = layout.render_readable(sp, "wide.yaml", tmp_path / "round.svg")
    texts = list(layout.CL.slide_texts(ET.fromstring(result[1])))
    if scale == "auto":      # the 16px SVG default grows by the passes the engine chose for its own text
        drawn = result[0].spec
        assert drawn.font_factor > 1
        expected = layout_text.font_size(16, drawn.font_factor, drawn.font_steps)
    assert next(size for size, text in texts if text == "Raw annotation") == expected
    assert not result[3]
    if scale == "off":
        assert result[1] == layout.render_checked(sp, "wide.yaml", tmp_path / "round.svg")[1]
        assert '<text x="400" y="60">Raw annotation</text>' in result[1].decode()


@pytest.mark.parametrize("scale,expected", [(1.5, [24, 24, 18]), ("off", [16, 16, 12])])
def test_raw_explicit_and_nested_inherited_fonts(tmp_path, scale, expected):
    fragment = ('<!-- 그대로 > 유지 -->'
                '<g font-size="16"><g transform="translate(0,0)">'
                '<text x="400" y="40">Inherited annotation</text>'
                '<text x="400" y="70" font-size="16">Explicit annotation</text>'
                '<g font-size="12"><text x="400" y="100" font-size="inherit">Nested annotation</text>'
                '</g></g></g>')
    sp = layout_spec.load({**wide_spec(), "text_scale": scale,
                           "raw": [{"layer": "above", "svg": fragment}]})
    result = layout.render_readable(sp, "wide.yaml", tmp_path / "round.svg")
    root = ET.fromstring(result[1])
    text_sizes = {text: size for size, text in layout.CL.slide_texts(root)}
    assert [text_sizes[text] for text in ("Inherited annotation", "Explicit annotation", "Nested annotation")] == expected
    assert "<!-- 그대로 > 유지 -->" in result[1].decode()
    assert all("font-size" not in group.attrib for group in root.iter() if group.tag.endswith("}g"))
    assert not result[3]


def test_raw_font_transform_preserves_unrelated_bytes_and_rounds_each_pass():
    source = '<g id="주석"><text x="400" y="60" font-size="12">한글 > text</text></g>'
    assert layout.scale_raw_text(source, 1) == source
    changed = layout.scale_raw_text(source, 3.24, (1.8, 1.8))
    assert changed == '<g id="주석"><text x="400" y="60" font-size="40">한글 > text</text></g>'
    quoted = '<text data-note="keep font-size=\'12\' > text" font-size=\'16\' x="400">Text</text>'
    assert layout.scale_raw_text(quoted, 1.5) == quoted.replace("font-size='16'", "font-size='24'")


@pytest.mark.parametrize("scale,expected", [("off", 16), ("auto", None), (1.5, 24)])
@pytest.mark.parametrize("fragment", [
    '<text x="400" y="60">Raw <tspan>annotation</tspan></text>',
    '<text x="400" y="60">Raw <tspan id="part"><tspan>annotation</tspan></tspan></text>',
    '<g font-size="16"><text x="400" y="60">Raw <tspan>annotation</tspan></text></g>',
])
def test_plain_raw_tspan_layout_and_pptx_export(tmp_path, scale, expected, fragment):
    import json
    import subprocess
    from pptx import Presentation

    source, draft, deck = (tmp_path / name for name in ("wide.json", "wide.svg", "wide.pptx"))
    source.write_text(json.dumps({**wide_spec(), "text_scale": scale,
                                 "raw": [{"layer": "above", "svg": fragment}]}))
    rendered = subprocess.run([sys.executable, str(ROOT / "scripts/layout.py"), str(source), "-o", str(draft)],
                              capture_output=True, text=True)
    assert rendered.returncode == 0, rendered.stdout + rendered.stderr
    root = ET.fromstring(draft.read_bytes())
    assert all("font-size" not in span.attrib for span in root.iter() if span.tag.endswith("}tspan"))
    if scale == "auto":      # the passes the engine chose, as the draft records them
        expected = layout_text.font_size(16, layout_text.svg_factor(root), layout_text.svg_steps(root))
        assert expected > 16
    assert (expected, "Raw annotation") in layout.CL.slide_texts(root)

    exported = subprocess.run([sys.executable, str(ROOT / "scripts/export.py"), str(draft), "--pptx", str(deck)],
                              capture_output=True, text=True)
    assert exported.returncode == 0, exported.stdout + exported.stderr
    assert deck.exists()

    def annotation_sizes(shapes):
        for shape in shapes:
            if shape.shape_type == 6:
                yield from annotation_sizes(shape.shapes)
            elif shape.has_text_frame and shape.text_frame.text == "Raw annotation":
                yield from (run.font.size.pt for paragraph in shape.text_frame.paragraphs
                            for run in paragraph.runs if run.text)

    _, _, width, height = layout.CL.viewbox(root)[0]
    assert list(annotation_sizes(Presentation(deck).slides[0].shapes)) == pytest.approx(
        [K.slide_pt(width, height, True, expected)], abs=0.01)


@pytest.mark.parametrize("factor", [1, 1.259, 1.5])
@pytest.mark.parametrize("attributes,diagnostic", [
    ('font-size="16"', "sets font-size"),
    ('style="font-size:16px"', "uses style=/class="),
])
def test_formatted_raw_tspan_keeps_its_existing_rejection(factor, attributes, diagnostic):
    import svg2pptx
    original = f'<text x="400" y="60">Raw <tspan {attributes}>annotation</tspan></text>'
    changed = layout.scale_raw_text(original, factor)
    before, after = (ET.fromstring(f'<svg xmlns="{layout.SVG_NS}" viewBox="0 0 1200 120">{body}</svg>')
                     for body in (original, changed))
    assert list(before)[0][0].attrib == list(after)[0][0].attrib
    for root in (before, after):
        assert any(diagnostic in problem for problem in svg2pptx.collect(root)[2])
    if attributes.startswith("style"):
        assert layout.raw_problems(original) == layout.raw_problems(changed)


@pytest.mark.parametrize("bad", [True, 0, -1, float("inf"), float("nan"), "large"])
def test_reject_invalid_scale(bad):
    with pytest.raises(layout.M.SpecError, match="text_scale"):
        layout_spec.load({**wide_spec(), "text_scale": bad})


def test_yaml_false_disables_scaling():
    assert layout_spec.load({**wide_spec(), "text_scale": False}).text_scale == "off"


def test_small_document_text_is_warning_without_check_problem(tmp_path, capsys):
    import json
    source = tmp_path / "wide.json"
    source.write_text(json.dumps({**wide_spec(), "text_scale": "off"}))
    assert layout.main([str(source), "-o", str(tmp_path / "wide.svg")]) == 0
    text = capsys.readouterr().out
    assert f"in a {COLUMN}px column (target {K.DOCUMENT_TARGET_PX})" in text
    assert "warning: smallest text" in text
    assert "split the diagram or write a mode: slide spec" in text
    assert "TEXT TOO SMALL" not in text
    assert "Layout OK" in text


def test_every_engine_font_uses_the_uniform_factor():
    sp = layout_spec.load(ROOT / "docs/examples/specs/centralized-egress.layout.yaml")
    sp.font_factor = 1.0            # the spec fixes a text_scale of its own: compare from the base sizes
    before = layout.build(sp, [], {}, None, "same.yaml")
    scaled = copy.deepcopy(sp)
    scaled.font_factor = 1.5
    after = layout.build(scaled, [], {}, None, "same.yaml")
    def fonts(data):
        return {t.text: int(t.get("font-size")) for t in ET.fromstring(data).iter()
                if t.tag.endswith("}text")}
    original, enlarged = fonts(before.svg), fonts(after.svg)
    assert len(original) > 30  # node, sub, CIDR, titles, connector labels, note, badge
    # Larger notes may wrap into different strings; every unchanged label still
    # scales uniformly, and all newly wrapped fragments use the enlarged note font.
    assert all(enlarged[text] == layout_text.rounded(original[text], 1.5)
               for text in original.keys() & enlarged.keys())
    assert all(size == layout_text.rounded(K.TEXT_NOTE.size, 1.5)
               for text, size in enlarged.items() if text not in original)


@pytest.mark.parametrize("factor", [1.5, 1.8 * 1.8])
def test_wrapped_footer_uses_enlarged_words_and_contains_badges(factor):
    import layout_note as note
    from layout_model import Box, Geometry, NoteSpec, Spec
    sp = Spec(name="wrapped", mode="slide", note=NoteSpec())
    geom = Geometry("slide", 48, 500, 200, {}, {}, drawing=Box(16, 16, 484, 160))
    text = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu " * 3
    normal = note._wrapped_lines(sp, geom, [text], [], 0)
    with layout_text.font_context(factor):
        enlarged = note._wrapped_lines(sp, geom, [text], [], 0)
        assert enlarged.h > normal.h
        assert all(float(e.attrs["font-size"]) == K.TEXT_NOTE.size
                   for e in enlarged.elements if e.kind == "text")
        for e in enlarged.elements:
            if e.kind == "text" and e.text != "1":
                assert (float(e.attrs["x"]) + layout.M.text_width(e.text, K.TEXT_NOTE.size)
                        <= geom.canvas_w - sp.const.canvas_margin)
            elif e.kind == "circle":
                assert float(e.attrs["cy"]) + float(e.attrs["r"]) <= enlarged.rect.y1
                assert float(e.attrs["cy"]) - float(e.attrs["r"]) >= enlarged.rect.y0


def test_slots_follow_the_sizes_and_give_v11_numbers_at_v11_sizes():
    """Every text offset is the glyph plus a fixed gap, so the sizes of v1.1 give its tables
    (what an enlarged slide comes back to), and larger text keeps the same gaps."""
    sys.path.insert(0, str(ROOT / "tests"))
    import legacy_type as v11
    got = K.text_slots(node=14, sub=12, title=14, cloud=15, cidr=12, proto=12, badge=12, note=12)
    assert got.pop("GROUP_TOPS") == v11.GROUP_TOPS
    assert got.pop("MODES") == v11.MODES
    assert (got.pop("CIDR_TOP_BOX"), got.pop("CIDR_TOP_ICON")) == (v11.CIDR_TOP_BOX, v11.CIDR_TOP_ICON)
    assert got == {name: v11.LENGTHS[name] for name in got}
    here = {name: getattr(K, name) for name in got}
    with layout_text.font_context(1.8):
        label, sub = K.TEXT_NODE.size, K.TEXT_SUB.size
        assert K.NODE_LABEL_DY - K.GLYPH_ASCENT * label == pytest.approx(7.5, abs=0.5)      # label top ↔ icon
        assert K.SUB_PITCH - sub == here["SUB_PITCH"] - SUB                                 # between two lines
        assert K.MODES["document"].label_bottom - K.GLYPH_DESCENT * label == pytest.approx(8.5, abs=0.5)
        assert K.BADGE_DY - K.BADGE_R == here["BADGE_DY"] - here["BADGE_R"]                 # badge ↔ its line
    assert {name: getattr(K, name) for name in got} == here


def test_enlarged_cidr_extends_checked_header_band():
    import check_layout as checker
    header_size = K.TEXT_CIDR.size
    with layout_text.font_context(1.5):
        line_y = 100 + K.CIDR_DY          # on the enlarged CIDR line's baseline, under the unscaled one
    def header(factor):
        with layout_text.font_context(factor):
            root = ET.fromstring(
                f'<svg xmlns="{layout.SVG_NS}" viewBox="0 0 600 300" data-text-scale="{factor}">'
                '<g id="group:vpc"><rect x="100" y="100" width="400" height="180" '
                'fill="none" stroke="#00A4A6"/>'
                f'<text x="112" y="{100 + K.CIDR_DY}" font-size="{K.TEXT_CIDR.size}">'
                '2001:db8::/64</text></g>'
                f'<line x1="110" y1="{line_y}" x2="350" y2="{line_y}" stroke="#232F3E"/></svg>')
        return [p for p in checker.run_checks(root) if p.kind == "LINE IN HEADER"]
    assert not header(1)
    issue, = header(1.5)
    with layout_text.font_context(1.5):
        assert K.TEXT_CIDR.size == layout_text.rounded(header_size, 1.5)
        assert issue.ctx["band"][3] == 100 + K.CIDR_DY + K.TEXT_CIDR.size * K.GLYPH_DESCENT


def test_scaled_step_circle_is_not_a_group_badge():
    import check_layout as checker
    root = ET.fromstring(
        f'<svg xmlns="{layout.SVG_NS}" viewBox="0 0 200 200" data-text-scale="1.8">'
        '<g id="edge:0:badge"><circle cx="50" cy="50" r="18" fill="#232F3E"/></g>'
        '<image href="bundle:service/AWS-Lambda" x="72" y="32" width="48" height="48"/>'
        '</svg>')
    assert not any(p.kind == "BADGE NEAR ICON" for p in checker.run_checks(root))


def test_fixed_cidr_uses_scaled_size_in_final_draft(tmp_path):
    document = wide_spec("slide")
    document["rows"] = ["main", {"id": "bottom", "min_gap_before": 500}]
    document["nodes"][1]["at"] = ["b", "bottom"]
    document["raw"] = [{"layer": "above", "svg":
                        '<text x="30" y="200" font-size="20" font-weight="bold">'
                        'VPC 10.0.0.0/16</text>'}]
    document["text_scale"] = 1.5
    sp = layout_spec.load(document)
    result = layout.render_readable(sp, "raw.yaml", tmp_path / "round.svg")
    cidr, = [t for t in ET.fromstring(result[1]).iter()
             if t.tag.endswith("}text") and t.text == "10.0.0.0/16"]
    assert cidr.get("font-size") == str(layout_text.rounded(K.TEXT_CIDR.size, 1.5))
    assert layout.drawn_text(sp, result[1])[1][0] == layout_text.rounded(K.MIN_FONT, 1.5)


def test_structure_allows_scaled_note_reflow_but_checks_its_content(tmp_path):
    sys.path.insert(0, str(ROOT / "tests"))
    import compare_structure as compare
    source = (ROOT / "docs/examples/specs/nlb-mtls-reference-architecture.layout.yaml").read_text(encoding="utf-8")

    def drawn(name, scale):
        path = tmp_path / f"{name}.layout.yaml"
        path.write_text(source + f"\ntext_scale: {scale}\n", encoding="utf-8")
        out = tmp_path / f"{name}.svg"
        out.write_bytes(layout.render_readable(layout_spec.load(path), "nlb.yaml", tmp_path / "round.svg")[1])
        return out

    # unscaled the note is a pane beside the drawing; at 1.86× it reflows into a panel below
    orig_path, gen_path = drawn("orig", "off"), drawn("enlarged", 1.86)
    old, new = compare.Draft(orig_path), compare.Draft(gen_path)
    assert (old.note_kind, new.note_kind) == ("pane", "panel")
    assert not compare.compare(old, new)
    new.note_text += " lost"
    assert any(line.startswith("(g)") for line in compare.compare(old, new))
    new.text_scale = 1
    assert any(line.startswith("(e)") for line in compare.compare(old, new))


def test_typography_scope_restores_after_exception():
    import layout_note
    before = (K.TEXT_NOTE, K.GROUP_STYLES, K.MODES, layout_note.SIZE, layout_note.wrap.__defaults__)
    with pytest.raises(RuntimeError):
        with layout_text.font_context(1.8):
            large = layout_text.rounded(before[0].size, 1.8)
            assert K.TEXT_NOTE.size == large > before[0].size
            assert layout_note.SIZE == large
            with layout_text.font_context(1):
                assert K.TEXT_NOTE == before[0]
            assert K.TEXT_NOTE.size == large
            raise RuntimeError()
    assert (K.TEXT_NOTE, K.GROUP_STYLES, K.MODES, layout_note.SIZE, layout_note.wrap.__defaults__) == before


def test_each_automatic_pass_rounds_the_previous_font_size():
    assert layout_text.font_size(12, 1.8 * 1.8, (1.8, 1.8)) == 40      # 12 → 22 → 40, not round(38.88)
    twice = lambda size: layout_text.rounded(layout_text.rounded(size, 1.8), 1.8)  # noqa: E731
    title = K.TEXT_TITLE_SIZE
    with layout_text.font_context(1.8 * 1.8, (1.8, 1.8)):
        assert K.TEXT_SUB.size == twice(SUB)
        assert K.TEXT_TITLE_SIZE == twice(title)
    assert K.TEXT_SUB.size == SUB


def test_standalone_checker_uses_scaled_header_metrics(tmp_path):
    import subprocess
    document = wide_spec()
    document["groups"] = [{"id": "vpc", "type": "vpc", "cidr": "10.0.0.0/16"}]
    for node in document["nodes"]:
        node["in"] = "vpc"
    document["text_scale"] = 1.5
    sp = layout_spec.load(document)
    result = layout.render_readable(sp, "scaled.yaml", tmp_path / "round.svg")
    draft = tmp_path / "scaled.svg"
    draft.write_bytes(result[1])
    checked = subprocess.run([sys.executable, str(ROOT / "scripts/check_layout.py"), str(draft)],
                             capture_output=True, text=True)
    assert checked.returncode == 0, checked.stdout
    assert "Layout OK" in checked.stdout


def test_trunk_badge_keeps_its_branch_attribution(tmp_path):
    sp = layout_spec.load(ROOT / "docs/examples/specs/centralized-egress.layout.yaml")
    before = layout.render_checked(sp, "same.yaml", tmp_path / "round.svg")
    after = layout.render_readable(sp, "same.yaml", tmp_path / "round.svg")
    assert layout.trunk_badge_branches(sp, before[1]) == layout.trunk_badge_branches(after[0].spec, after[1])


@pytest.mark.parametrize("regression", ["size", "checks", "rules"])
def test_rejected_candidate_keeps_previous_result(tmp_path, monkeypatch, regression):
    sp = layout_spec.load(wide_spec())
    original = layout.render_checked(sp, "wide.yaml", tmp_path / "round.svg")
    trial = copy.deepcopy(sp)
    trial.font_factor = 1.5
    candidate = list(layout.render_checked(trial, "wide.yaml", tmp_path / "round.svg"))
    if regression == "size":
        root = ET.fromstring(candidate[1])
        root.set("viewBox", "0 0 10000 100")
        candidate[1] = ET.tostring(root)
    elif regression == "checks":
        candidate[3] = [object()]
    else:
        monkeypatch.setattr(layout, "other_rule_counts",
                            lambda spec, *args: Counter({"R-flow": 1}) if spec.font_factor > 1 else Counter())
    calls = iter((original, tuple(candidate)))
    monkeypatch.setattr(layout, "render_checked", lambda *args: next(calls))
    assert layout.render_readable(sp, "wide.yaml", tmp_path / "round.svg")[1] == original[1]


def test_policy_values():
    """The R-fit policy itself, written out: a document's text is judged in a 1200px column
    against 10px (floor 8px), a slide's against 10pt (floor 8pt), and a draft's smallest
    text is 10px."""
    assert K.effective_text("document", 2400, 100, 20, True) == (10, "px", 10, 8)
    assert K.effective_text("document", 1200, 100, 8, True) == (8, "px", 10, 8)
    assert K.effective_text("slide", 924, 450, 10, True)[1:] == ("pt", 10, 8)
    assert K.effective_text("slide", 924, 450, 10, True)[0] == pytest.approx(10)
    assert K.effective_text("slide", 924, 504, 10, False)[0] == pytest.approx(10)
    assert K.MIN_FONT == 10


def test_slide_limit_for_12px_text():
    """12px text is ≥ 10pt up to 1108 × 540 with a title band and 1108 × 604 without."""
    import check_layout as checker
    assert K.slide_max(True, 12) == (1108, 540) and K.slide_max(False, 12) == (1108, 604)
    assert checker.slide_fits(1108, 604, False, 12) and not checker.slide_fits(1108, 608, False, 12)
    assert checker.slide_fits(1108, 540, True, 12) and not checker.slide_fits(1108, 544, True, 12)
    assert "1108 × 540" in checker.slide_fit(12) and "604" in checker.slide_fit(12)


def _checked(tmp_path, spec):
    """(check problems, SVG root) of the draft the engine writes for a spec dict."""
    import check_layout as checker
    result = layout.render_readable(layout_spec.load(spec), "t.yaml", tmp_path / "round.svg")
    root = ET.fromstring(result[1])
    return [p.msg for p in checker.run_checks(root)], root


def _one_in_a_vpc(**more):
    return dict({"name": "t", "cols": ["c"], "rows": ["r"], "groups": [{"id": "vpc", "type": "vpc", "label": "VPC"}],
                 "nodes": [{"id": "e", "icon": "service/Amazon-EC2", "label": "EC2", "in": "vpc", "at": ["c", "r"]}]},
                **more)


def test_enlarged_slide_note_line_stays_on_the_canvas(tmp_path):
    """The room under a slide's last note line grows with its glyph (review: at 1.8× the
    18px 'OK' ran 0.5px past the 88 × 149 canvas)."""
    problems, root = _checked(tmp_path, _one_in_a_vpc(mode="slide", text_scale=1.8,
                                                      note={"place": "lines", "summary": "OK"}))
    assert problems == []
    note = next(t for t in root.iter(f"{{{layout.SVG_NS}}}text") if t.text == "OK")
    height = float(root.get("viewBox").split()[3])
    assert float(note.get("y")) + K.GLYPH_DESCENT * float(note.get("font-size")) <= height


def test_enlarged_title_keeps_clear_of_its_box_top(tmp_path):
    """A title enlarged past its badge keeps BORDER_CLEAR above its glyph, and what sits
    under the header moves down with it (review: at 2.4× a 29px VPC title was 2.25px
    under the border)."""
    problems, _ = _checked(tmp_path, _one_in_a_vpc(mode="document", text_scale=2.4))
    assert problems == []
    with layout_text.font_context(2.4):
        assert K.TITLE_DY - K.GLYPH_ASCENT * K.TEXT_TITLE_SIZE >= K.BORDER_CLEAR
        assert K.CLOUD_TITLE_DY - K.GLYPH_ASCENT * K.TEXT_CLOUD_TITLE.size >= K.BORDER_CLEAR
        vpc = K.GROUP_STYLES["vpc"]
        assert min(vpc.top_box + vpc.top_icon) > K.TITLE_DY + K.GLYPH_DESCENT * K.TEXT_TITLE_SIZE


def test_border_node_mask_covers_a_larger_icons_label(tmp_path):
    """The mask under a node on a border reaches its label's glyph bottom whatever the icon
    size (review: S 60 at 1.8× left the 27px label 0.75px past a 90px mask)."""
    spec = _one_in_a_vpc(mode="slide", text_scale=1.8, S=60)
    spec["cols"] = ["c", "d"]
    spec["nodes"][0]["at"] = ["d", "r"]
    spec["nodes"].insert(0, {"id": "g", "icon": "resource/Amazon-VPC_Internet-Gateway", "label": "IGW",
                             "on": "vpc", "at": ["c", "r"]})
    problems, root = _checked(tmp_path, spec)
    assert problems == []
    ns = f"{{{layout.SVG_NS}}}"
    label = next(t for t in root.iter(ns + "text") if t.text == "IGW")
    bottom = float(label.get("y")) + K.GLYPH_DESCENT * float(label.get("font-size"))
    masks = [r for r in root.iter(ns + "rect") if r.get("fill") == "#FFFFFF" and r.get("x") is not None]
    assert masks and any(float(r.get("y")) + float(r.get("height")) >= bottom for r in masks)
