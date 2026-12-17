"""Unresolved rules give the spec author guidance without changing the draft."""
import contextlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import layout
import legacy_type
import rules


def draw(source, tmp_path, capsys, *args):
    draft = tmp_path / "warning.svg"
    status = layout.main([str(source), "-o", str(draft), *args])
    return status, draft.read_bytes(), capsys.readouterr().out


@pytest.mark.parametrize(("case", "mode", "rule", "code", "hint"), [
    ("ports/u3", "document", "R-flow", "F3", "shape / bend_x / bend_y"),
    ("sides/xy3", "document", "R-flow", "F4", "dx / dy"),
    ("qa/t2-alb-trunk-header", "slide", "R-border", "B2", "pad / min_w / min_h"),
    # (t3-dns-trunk slide's F1 is gone since line-cross 03's shape move: order-14steps keeps one)
    ("qa/t4-order-14steps", "slide", "R-flow", "F1", "from_offset / to_offset"),
    ("qa/t3-cache-label", "slide", "R-flow", "F5", "label_at: above|below|left|right"),
    ("qa/t4-order-14steps", "slide", "R-flow", "F5", "label_at: above|below|left|right"),
    # line-cross 01: F6 leads with its own try value (the piece or the node moved clear)
    # (t3-ssm-trunk slide's F6 is gone since line-cross 02's channel move, t3-dns-trunk slide's
    # and nat-route-table's rt.1 since line-cross 03's shape move; rt.2 keeps its own)
    ("qa/t3-nat-route-table", "slide", "R-flow", "F6", "rt.2 (NAT RT (Availability Zone 2)): dy: "),
])
def test_each_remaining_enabled_violation_has_an_owner_hint(
        tmp_path, capsys, case, mode, rule, code, hint):
    source = ROOT / f"tests/corpus/{case}.layout.yaml"
    _, first, text = draw(source, tmp_path, capsys, "--mode", mode)
    violations = [line for line in text.splitlines()
                  if re.match(r"rule: (R-flow|R-border|R-fit) ", line)]
    warnings = [line for line in text.splitlines() if line.startswith("warning: unresolved ")]
    assert violations and len(warnings) == len(violations)
    matching = [line for line in warnings if line.startswith(f"warning: unresolved {rule} {code} ")]
    assert matching and any(hint in line for line in matching)
    assert all("spec hint (not a guarantee):" in line for line in warnings)
    assert all("edges[" in line or "canvas" in line for line in warnings)
    assert "rule violation" in text.splitlines()[-1]
    _, again, repeated = draw(source, tmp_path, capsys, "--mode", mode)
    assert again == first
    assert warnings == [line for line in repeated.splitlines()
                        if line.startswith("warning: unresolved ")]


def simple_source(tmp_path):
    source = tmp_path / "simple.json"
    source.write_text(json.dumps({
        "name": "simple", "text_scale": "off", "cols": ["a", "b"], "rows": ["r"],
        "nodes": [{"id": n, "icon": "service/AWS-Lambda", "label": n, "at": [n, "r"]}
                  for n in ("a", "b")], "edges": [{"e": "a -> b"}],
    }))
    return source


def test_no_applicable_owner_hint_explains_why_and_keeps_drawing(tmp_path, capsys, monkeypatch):
    source = simple_source(tmp_path)
    _, expected, clean = draw(source, tmp_path, capsys)
    assert "warning: unresolved" not in clean
    monkeypatch.setattr(rules, "check", lambda *a, **kw: [
        rules.Violation("R-border", ("canvas",), "B4 unsupported owner", code="B4")])
    _, draft, text = draw(source, tmp_path, capsys)
    assert draft == expected
    assert ("warning: unresolved R-border B4 (canvas); no spec hint: "
            "the existing spec-fix hints do not apply to these owners") in text
    assert text.splitlines()[-1].startswith("Layout OK — 1 rule violation remains")


def test_fit_is_enabled_and_disabled_rules_do_not_get_unfixable_warnings(
        tmp_path, capsys, monkeypatch):
    source = simple_source(tmp_path)
    # Keep this reporting test independent of the next ticket's enabled group.
    monkeypatch.setattr(layout, "SELECTION_RULES", frozenset(("R-flow", "R-border")))
    monkeypatch.setattr(rules, "check", lambda *a, **kw: [
        rules.Violation("R-rt", ("node:a",), "RT1 outside bracket", code="RT1"),
        rules.Violation("R-fit", ("canvas",), "FIT text below target", tier=2, code="FIT")])
    _, _, text = draw(source, tmp_path, capsys)
    assert "warning: unresolved R-rt" not in text
    assert "warning: unresolved R-fit FIT (canvas); spec hint (not a guarantee):" in text
    assert "text_scale" in text
    assert "rule: R-rt RT1" in text
    assert "2 rule violations remain" in text.splitlines()[-1]


def test_badge_attribution_suggests_step_place(tmp_path, capsys, monkeypatch):
    source = simple_source(tmp_path)
    monkeypatch.setattr(rules, "check", lambda *a, **kw: [
        rules.Violation("R-flow", ("edge:0",), "F5 edge:0's badge '1' is too far", code="F5", hint=("badge",))])
    _, _, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines()
                   if line.startswith("warning: unresolved R-flow F5 "))
    assert "edges[0] (a → b): step_at: start|end|gap|[x, y]" in warning


def test_no_check_and_checker_failure_do_not_invent_spec_hints(tmp_path, capsys, monkeypatch):
    source = simple_source(tmp_path)
    _, _, skipped = draw(source, tmp_path, capsys, "--no-check")
    assert "warning: unresolved" not in skipped

    def broken(*args, **kwargs):
        raise RuntimeError("checker unavailable")

    monkeypatch.setattr(rules, "check", broken)
    _, _, text = draw(source, tmp_path, capsys)
    assert "warning: unresolved" not in text
    assert text.count("rule: checker error") == 1


# stage 5 (actionable hints): F3 / F4 / F5 lead with a value; applied to the spec and drawn
# again, that violation is gone (the hint names a real field that moves the thing)

def applied(source, tmp_path, item, key, value):
    import yaml
    spec = yaml.safe_load(source.read_text())
    kind, idx = re.match(r"(\w+)\[(\d+)\]", item).groups()
    spec[kind][int(idx)][key] = yaml.safe_load(value)
    out = tmp_path / "applied.layout.yaml"
    out.write_text(yaml.safe_dump(spec, allow_unicode=True))
    return out


def hint_value(line, item, key):
    m = re.search(re.escape(item) + r"(?: \S+ \S+:)? [^;]*?\b" + re.escape(key) + r": (\{[^}]*\}|[^\s;,()]+)", line)
    assert m, line
    return m.group(1)


@pytest.mark.parametrize(("case", "mode", "code", "owner", "item", "key"), [
    ("ports/u3", "document", "F3", "edge:3", "edges[3]", "from_offset"),
    ("ports/g1", "slide", "F3", "edge:0", "edges[0]", "bend_y"),
    ("qa/t2-false-junction", "slide", "F5", "edge:1", "edges[1]", "label_at"),
    ("qa/t4-order-14steps", "slide", "F5", "edge:14", "edges[14]", "label_at"),
])
def test_flow_hint_value_clears_the_violation_when_applied(tmp_path, capsys, case, mode, code, owner, item, key):
    source = ROOT / f"tests/corpus/{case}.layout.yaml"
    _, _, text = draw(source, tmp_path, capsys, "--mode", mode)
    # messages name the edge by its spec entry and ends (layout_model.edge_name)
    owner = layout.M.edge_name(layout.layout_spec.load(source, mode=mode), int(owner.split(":")[1]))
    rule = f"rule: R-flow {code} {owner}"
    assert any(line.startswith(rule) for line in text.splitlines())
    warning = next(line for line in text.splitlines()
                   if line.startswith(f"warning: unresolved R-flow {code} ({owner}"))
    hint = warning.split("spec hint (not a guarantee): ", 1)[1]
    assert hint.startswith(item), hint          # the value leads, before the generic fields
    value = hint_value(hint, item, key)
    _, _, again = draw(applied(source, tmp_path, item, key, value), tmp_path, capsys, "--mode", mode)
    assert not any(line.startswith(rule) for line in again.splitlines()), again


def test_label_hint_is_relative_to_an_end_node(tmp_path, capsys):
    source = ROOT / "tests/corpus/qa/t2-false-junction.layout.yaml"
    _, _, text = draw(source, tmp_path, capsys, "--mode", "slide")
    warning = next(line for line in text.splitlines() if line.startswith("warning: unresolved R-flow F5 "))
    assert re.search(r"label_at: \{x: \w+\.cx[+-]\d+, y: \w+\.cy[+-]\d+, anchor: \w+\}", warning), warning


def test_label_point_is_not_suggested_for_a_line_drawn_several_times(tmp_path, capsys):
    # t3-ssm-trunk's edges[1] is `ec2.* ..> ep.*`: one point would stack both labels
    source = ROOT / "tests/corpus/qa/t3-ssm-trunk.layout.yaml"
    _, _, text = draw(source, tmp_path, capsys, "--mode", "document")
    warning = next(line for line in text.splitlines() if line.startswith("warning: unresolved R-flow F5 "))
    assert "label_at: {" not in warning


def test_label_rule_hint_gives_a_spot_above_the_line(tmp_path, capsys, monkeypatch):
    source = tmp_path / "l1.json"
    source.write_text(json.dumps({
        "name": "l1", "text_scale": "off", "cols": ["a", "b"], "rows": ["r"],
        "nodes": [{"id": n, "icon": "service/AWS-Lambda", "label": n, "at": [n, "r"]} for n in ("a", "b")],
        "edges": [{"e": "a -> b", "label": "HTTPS :443", "label_at": "below"}],
    }))
    real = rules.check
    monkeypatch.setattr(rules, "check", lambda *a, **kw: real(*a, **kw) + [
        rules.Violation("R-label", ("edge:0",), "L1 edge:0's label 'HTTPS :443' is below its line", code="L1")])
    _, draft, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines() if line.startswith("warning: unresolved R-label L1 "))
    m = re.search(r"label_at: \{x: (\S+), y: (\S+), anchor: (\w+)\}.*at \((-?[\d.]+),(-?[\d.]+)\) now", warning)
    assert m, warning
    line_y = float(re.search(rb'<g id="edge:0">\s*<line [^>]*y1="([\d.]+)"', draft).group(1))
    assert float(m.group(5)) < line_y        # the baseline it names sits above the line


def test_author_bend_collision_names_what_it_hits_and_the_nearest_clear_value(tmp_path, capsys):
    source = ROOT / "tests/corpus/qa/t1-privatelink.layout.yaml"
    _, _, text = draw(source, tmp_path, capsys, "--mode", "slide")
    # edge instance 12 is edges[11] s3b ..> s3: its F6 lines name it by entry and ends
    over = f"rule: R-flow F6 {layout.M.edge_name(layout.layout_spec.load(source, mode='slide'), 12)} "
    assert any(line.startswith(over) for line in text.splitlines())
    warning = next(line for line in text.splitlines()
                   if line.startswith("warning: edges[11] s3b ..> s3 (") and "best of the candidates" in line)
    assert ("LINE OVER ICON of S3 gateway EP (Consumer A VPC)" in warning
            and "LINE OVER TEXT 'S3' of S3 (" in warning and "LINE HUGS BORDER of Provider AZ 1" in warning)
    value = re.search(r"try bend_y: (\S+) \(= [\d.]+; row\.main-90 = 180 now\), the nearest clear value",
                      warning).group(1)
    _, _, again = draw(applied(source, tmp_path, "edges[11]", "bend_y", value), tmp_path, capsys,
                       "--mode", "slide")
    assert "edges[11] s3b ..> s3 (" not in again
    assert not any(line.startswith(over) for line in again.splitlines())
    assert "rule: R-flow F1 " not in again


def test_author_points_collision_suggests_the_nearest_clear_piece_value(tmp_path, capsys):
    import yaml
    spec = {"name": "pts", "mode": "document", "text_scale": "off",
            "cols": ["c1", {"id": "c2", "min_gap_before": 120}, {"id": "c3", "min_gap_before": 120}],
            "rows": ["r0", "r1"], "groups": [{"id": "cloud", "type": "cloud"}],
            "nodes": [{"id": "m", "icon": "service/AWS-Lambda", "label": "M", "in": "cloud", "at": ["c2", "r0"]},
                      {"id": "a", "icon": "service/AWS-Lambda", "label": "A", "in": "cloud", "at": ["c1", "r1"]},
                      {"id": "b", "icon": "service/AWS-Lambda", "label": "B", "in": "cloud", "at": ["c3", "r1"]}],
            "edges": [{"e": "a -> b", "points": [["a.cx", "a.y0"], ["a.cx", "m.cy"], ["b.cx", "m.cy"],
                                                 ["b.cx", "b.y0"]]}]}
    source = tmp_path / "pts.layout.yaml"
    source.write_text(yaml.safe_dump(spec))
    _, _, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines() if line.startswith("warning: edges[0] a -> b (A → B): points: "))
    assert "LINE OVER ICON of M" in warning and "of A" not in warning    # its own ends' touch is not a hit
    y = re.search(r"move the horizontal piece at y=[\d.]+ \(points 2–3\) to y=([\d.]+), the nearest clear value",
                  warning).group(1)
    spec["edges"][0]["points"] = [["a.cx", "a.y0"], ["a.cx", float(y)], ["b.cx", float(y)], ["b.cx", "b.y0"]]
    source.write_text(yaml.safe_dump(spec))
    _, _, again = draw(source, tmp_path, capsys)
    assert again.splitlines()[-1] == "Layout OK", again


def test_slide_too_small_names_the_note_and_drops_circular_slide_advice(tmp_path, capsys):
    source = ROOT / "tests/corpus/slide-fit/nfw-doc.layout.yaml"
    _, _, text = draw(source, tmp_path, capsys, "--mode", "slide")
    small = next(line for line in text.splitlines() if line.startswith("SLIDE TOO SMALL "))
    assert "too tall" in small and "— the note under the drawing takes 122px of the height: shorten the steps" in small
    floor = next(line for line in text.splitlines() if line.startswith("warning: smallest text "))
    assert floor.endswith("; split the diagram")       # the run is a slide already
    # a document spec drawn with --mode slide still learns it can become a slide spec
    assert "write a slide spec (see docs/examples/specs/slides/)" in text.splitlines()[-1]


@pytest.mark.parametrize(("case", "mode"), [
    ("lanes/a", "slide"),
    # r's dx is taken back by the solver here: only moves that clear it when drawn again
    ("xy/xy-off", "document"),
    # s is pinned with xy on q: its xy is moved past q's footprint
    ("sides/xy3", "document"),
])
def test_every_offered_f4_move_clears_it_when_applied(tmp_path, capsys, case, mode):
    source = ROOT / f"tests/corpus/{case}.layout.yaml"
    _, _, text = draw(source, tmp_path, capsys, "--mode", mode)
    warning = next(line for line in text.splitlines() if line.startswith("warning: unresolved R-flow F4 "))
    hint = warning.split("spec hint (not a guarantee): ", 1)[1].split(" (each drawn again", 1)[0]
    moves = re.findall(r"(nodes\[\d+\]) [^:;]*?: (dx|dy|xy): (\[[^\]]*\]|-?[\d.]+)", hint)
    assert moves, warning
    for item, key, value in moves:
        _, _, again = draw(applied(source, tmp_path, item, key, value), tmp_path, capsys, "--mode", mode)
        # each case has one F4 (that arrowhead): none may remain
        assert not any(line.startswith("rule: R-flow F4 ") for line in again.splitlines()), \
            (item, key, value, again)


def test_no_value_says_why(tmp_path, capsys):
    source = ROOT / "tests/corpus/trunk/merge-v3az-top.layout.yaml"
    _, _, text = draw(source, tmp_path, capsys, "--mode", "slide", "--no-title")
    warning = next(line for line in text.splitlines() if line.startswith("warning: unresolved R-flow F3 "))
    assert ("spec hint (not a guarantee): no value: edges[2] (ALB → EC2 (Availability Zone 1), ALB → EC2 "
            "(Availability Zone 2), ALB → EC2 (Availability Zone 3)) draws several lines (a trunk or a `.*` line)"
            in warning), warning


def test_f4_move_that_lands_the_arrowhead_on_a_third_node_is_not_offered(tmp_path, capsys):
    # sides/xy3 plus a node z where s's nearest xy move would put s: that move only trades q
    # for z (Codex re-review of s5-hints), so it must not be offered
    import yaml
    spec = yaml.safe_load((ROOT / "tests/corpus/sides/xy3.layout.yaml").read_text())
    q = next(n for n in spec["nodes"] if n["id"] == "q")
    spec["nodes"].append({**q, "id": "z", "label": "Z", "xy": ["q.cx+63", "q.cy"]})
    spec["nodes"][-1].pop("at", None)
    source = tmp_path / "xy3z.layout.yaml"
    source.write_text(yaml.safe_dump(spec))
    _, _, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines() if line.startswith("warning: unresolved R-flow F4 "))
    assert "xy: [q.cx+63, q.cy]" not in warning, warning
    hint = warning.split("spec hint (not a guarantee): ", 1)[1].split(" (each drawn again", 1)[0]
    for item, key, value in re.findall(r"(nodes\[\d+\]) [^:;]*?: (dx|dy|xy): (\[[^\]]*\]|-?[\d.]+)", hint):
        _, _, again = draw(applied(source, tmp_path, item, key, value), tmp_path, capsys)
        assert not any(line.startswith("rule: R-flow F4 ") for line in again.splitlines()), \
            (item, key, value, again)


def test_f4_hint_does_not_read_the_message_text(tmp_path, capsys):
    # a label holding "at (x,y)" once broke the hint, which parsed the tip out of the message
    # (Codex rebase check): the tip comes from the violation's data
    import yaml
    spec = yaml.safe_load((ROOT / "tests/corpus/sides/xy3.layout.yaml").read_text())
    next(n for n in spec["nodes"] if n["id"] == "s")["label"] = "Standby at (10.0.0.1,10.0.0.2)"
    source = tmp_path / "xy3label.layout.yaml"
    source.write_text(yaml.safe_dump(spec))
    _, _, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines() if line.startswith("warning: unresolved R-flow F4 "))
    hint = warning.split("spec hint (not a guarantee): ", 1)[1].split(" (each drawn again", 1)[0]
    moves = re.findall(r"(nodes\[\d+\]) [^:;]*?: (dx|dy|xy): (\[[^\]]*\]|-?[\d.]+)", hint)
    assert moves, warning
    for item, key, value in moves:
        _, _, again = draw(applied(source, tmp_path, item, key, value), tmp_path, capsys)
        assert not any(line.startswith("rule: R-flow F4 ") for line in again.splitlines()), (item, value)


# engine-blockers 03: the router's LINE OVER TEXT warning (best of the candidates, or a refused
# shape that cites it) carries a value only after drawing it again cleared that warning

def lot_applied(source, tmp_path, warning):
    """The spec with the warning's `try` applied: an edge field on the warning's own entry, a
    node's dx / dy, or a track's min_gap_before."""
    import yaml
    spec = yaml.safe_load(source.read_text())
    tip = warning.split("; try ", 1)[1].split(" — drawn again", 1)[0]
    m = re.match(r"(from_offset|to_offset|bend_x|bend_y): (\S+) \(", tip)
    if m:
        idx = int(re.match(r"warning: edges\[(\d+)\]", warning).group(1))
        spec["edges"][idx][m.group(1)] = yaml.safe_load(m.group(2))
    elif (m := re.match(r"nodes\[(\d+)\] [^:]*: (dx|dy): (-?[\d.]+) \(", tip)):
        spec["nodes"][int(m.group(1))][m.group(2)] = float(m.group(3))
    else:
        m = re.match(r"(cols|rows): \{id: (\S+), min_gap_before: (-?[\d.]+)\} \(", tip)
        assert m, tip
        tracks = spec[m.group(1)]
        i = next(i for i, t in enumerate(tracks) if (t if isinstance(t, str) else t["id"]) == m.group(2))
        tracks[i] = {**({} if isinstance(tracks[i], str) else tracks[i]), "id": m.group(2),
                     "min_gap_before": float(m.group(3))}
    out = tmp_path / "lot.layout.yaml"
    out.write_text(yaml.safe_dump(spec, allow_unicode=True))
    return out


@pytest.mark.parametrize(("case", "mode", "edge"), [
    ("qa/eb03-dx-qa-r3", "slide", "edges[7]"),           # the DX QA stuck case (best of the candidates)
    ("qa/eb03-dx-line-over-text", "slide", "edges[1]"),  # reduced: the requested VH is refused over it
])
def test_line_over_text_value_clears_the_warning_when_applied(tmp_path, capsys, case, mode, edge):
    source = ROOT / f"tests/corpus/{case}.layout.yaml"
    _, first, text = draw(source, tmp_path, capsys, "--mode", mode)
    warning = next(line for line in text.splitlines()
                   if line.startswith(f"warning: {edge} ") and "LINE OVER TEXT" in line)
    assert "; try " in warning and " — drawn again, " in warning, warning
    assert "widen the gap between the ends" not in warning, warning
    _, _, again = draw(lot_applied(source, tmp_path, warning), tmp_path, capsys, "--mode", mode)
    left = [line for line in again.splitlines() if line.startswith(f"warning: {edge} ")]
    assert not any("LINE OVER TEXT" in line or "refusing" in line for line in left), again
    assert not any(line.startswith("rule: ") for line in again.splitlines()), again


def middle_spec(tmp_path):
    """A requested HVH whose middle piece runs over a caption; a bend_x the router finds
    clears it. Its coordinates are for the v1.1 text sizes (tests/v11_type_tests.txt)."""
    import yaml
    source = tmp_path / "middle.layout.yaml"
    source.write_text(yaml.safe_dump({
        "name": "middle", "mode": "document", "text_scale": "off", "cols": ["c"], "rows": ["r"],
        "nodes": [{"id": "a", "icon": "service/AWS-Lambda", "label": "A", "xy": [100, 100]},
                  {"id": "b", "icon": "service/AWS-Lambda", "label": "B", "xy": [450, 350]},
                  {"id": "m1", "icon": "service/AWS-Lambda", "label": "Text text text", "xy": [194, 290]},
                  {"id": "m3", "icon": "service/AWS-Lambda", "label": "Text text text", "xy": [340, 245]},
                  {"id": "m4", "icon": "service/AWS-Lambda", "label": "MMMMMMMM", "xy": [286, 125]}],
        "edges": [{"e": "a -> b", "shape": "HVH"}]}))
    return source


def test_numeric_bend_value_is_drawn_again_and_clears_the_warning(tmp_path, capsys):
    # a plain-number bend_x (no author hint): the redraw sets it as the spec's Expr("num"), so
    # it is verified and offered, not dropped as "cannot be drawn" (eb03 review)
    source = middle_spec(tmp_path)
    _, _, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines()
                   if line.startswith("warning: edges[0] ") and "LINE OVER TEXT" in line)
    assert re.search(r"; try bend_x: \d+ \(none; the router's \d+ now\) — drawn again, "
                     r"the requested HVH is drawn$", warning), warning
    assert "cannot be drawn" not in warning, warning
    _, _, again = draw(lot_applied(source, tmp_path, warning), tmp_path, capsys)
    assert not any(line.startswith("warning: edges[0] ") for line in again.splitlines()), again
    assert not any(line.startswith("rule: ") for line in again.splitlines()), again
    assert "Layout OK" in again, again


def test_line_over_text_value_is_not_offered_when_its_rule_check_fails(tmp_path, capsys, monkeypatch):
    # the candidates' redraws get no rule result: "no new tier-0 violation" is unconfirmed,
    # so no value is offered (a missing result is not an empty one)
    source = ROOT / "tests/corpus/qa/eb03-dx-qa-r3.layout.yaml"
    real_check, real_tip = rules.check, layout.line_over_text_tip
    inside = []

    def check(*a, **kw):
        if inside:
            raise RuntimeError("checker down for a candidate")
        return real_check(*a, **kw)

    def tip(*a, **kw):
        inside.append(1)
        try:
            return real_tip(*a, **kw)
        finally:
            inside.pop()

    monkeypatch.setattr(rules, "check", check)
    monkeypatch.setattr(layout, "line_over_text_tip", tip)
    _, _, text = draw(source, tmp_path, capsys, "--mode", "slide")
    warning = next(line for line in text.splitlines()
                   if line.startswith("warning: edges[7] ") and "LINE OVER TEXT" in line)
    assert " — drawn again, " not in warning, warning
    assert "; no value: " in warning and "its rule check failed (RuntimeError(" in warning, warning


def test_line_over_text_hint_leaves_the_draft_alone(tmp_path, capsys):
    source = ROOT / "tests/corpus/qa/eb03-dx-qa-r3.layout.yaml"
    _, with_hint, _ = draw(source, tmp_path, capsys, "--mode", "slide")
    layout_hint = layout.line_over_text_tip
    try:
        layout.line_over_text_tip = lambda *a: ""
        _, without, _ = draw(source, tmp_path, capsys, "--mode", "slide")
    finally:
        layout.line_over_text_tip = layout_hint
    assert with_hint == without


def test_line_over_text_hint_reads_structured_data_not_the_message(tmp_path):
    import copy
    import tempfile
    import layout_route
    import layout_spec
    source = ROOT / "tests/corpus/qa/eb03-dx-qa-r3.layout.yaml"
    spec = layout_spec.load(source, mode="slide")
    loaded = copy.deepcopy(spec)
    with tempfile.TemporaryDirectory() as tmp:
        (b, data, *_), _, guard = layout.draw_final(spec, str(source), Path(tmp) / "x.svg")
    w = next(w for w in b.warnings if isinstance(w, layout_route.RouteWarning) and w.hits)
    owner = w.hits[0].owner
    assert (owner.kind, owner.id, owner.text) == ("node", "rtvpc", "10.0.0.0/8 → DX (VPN 백업)")
    assert w.hits[0].axis == "v" and w.hits[0].piece == 0
    # the same data under a message that says nothing: the same verified value
    blank = layout_route.RouteWarning("edges[7] x -- y: nothing", **w.__dict__)
    layout.HINT_SOURCE = (loaded, str(source))
    try:
        before = guard.check(b.spec, b.geom, data)
        assert layout.line_over_text_tip(b.spec, b.geom, blank, before) == \
            layout.line_over_text_tip(b.spec, b.geom, w, before)
        assert layout.line_over_text_tip(b.spec, b.geom, blank, before).startswith("try nodes[8] rtvpc")
    finally:
        layout.HINT_SOURCE = None


@pytest.mark.parametrize(("case", "mode", "edge", "why", "advice"), [
    # the requested VH leaves the TGW's bottom through its own caption: no offset within the
    # side clears it, and the caption's node is the line's own end
    ("rt/single", "document", "edges[2]", "no from_offset along that side (±24) draws a clean VH; TGW's 'TGW' "
     "has no move off the line: it is an end of this line", "or drop the hint and let the rule pick"),
    # a same-side out-and-back: its own advice (room for the leg) follows the reason
    ("xy/oab2", "document", "edges[1]", "a same-side out-and-back: no field of the line takes it off the text",
     "or drop bend_y / shape"),
    # a trunk line: its pieces are shared, and the box header has no gap before it to widen
    ("lanes/g", "document", "edges[20]", "a trunk line: its pieces are shared with the other instances", ""),
])
def test_line_over_text_without_a_value_says_why(tmp_path, capsys, case, mode, edge, why, advice):
    source = ROOT / f"tests/corpus/{case}.layout.yaml"
    if case == "rt/single":
        # the TGW caption reaches the line only at 1.5× text: what the automatic enlargement gave
        # this document for a 760px column, pinned so the case does not move with the column width
        source = tmp_path / "single.layout.yaml"
        source.write_text((ROOT / f"tests/corpus/{case}.layout.yaml").read_text(encoding="utf-8")
                          + "\ntext_scale: 1.5\n", encoding="utf-8")
    if case == "lanes/g":
        # the trunk reaches the AZ header only at the v1.1 text sizes without enlargement
        source = tmp_path / "g.layout.yaml"
        source.write_text((ROOT / f"tests/corpus/{case}.layout.yaml").read_text(encoding="utf-8")
                          + "\ntext_scale: off\n", encoding="utf-8")
    with legacy_type.scope() if case == "lanes/g" else contextlib.nullcontext():
        _, _, text = draw(source, tmp_path, capsys, "--mode", mode)
    warning = next(line for line in text.splitlines()
                   if line.startswith(f"warning: {edge} ") and "LINE OVER TEXT" in line)
    assert f"; no value: {why}" in warning, warning
    assert " — drawn again, " not in warning, warning
    assert warning.endswith(advice), warning


# tip-cost: a change is drawn again in full (draw_final) only after two single builds leave
# the line clear; the others get their reason from those builds

def counted(monkeypatch, name):
    """layout.<name> wrapped to count its calls: the list of the calls' first arguments."""
    calls, real = [], getattr(layout, name)

    def wrapped(*a, **kw):
        calls.append(a[0])
        return real(*a, **kw)
    monkeypatch.setattr(layout, name, wrapped)
    return calls


def test_line_over_text_changes_that_do_not_clear_cost_no_whole_redraw(tmp_path, capsys, monkeypatch):
    # three changes, none clears the trunk line: each is answered by single builds, so the
    # run draws in full once (main's own) and no trial reaches the column split, the
    # feedback take-back or the selection
    source = ROOT / "tests/corpus/qa/t3-dns-trunk.layout.yaml"
    finals = counted(monkeypatch, "draw_final")
    real_tip = layout.line_over_text_tip
    inside = []

    def tip(*a, **kw):
        inside.append(1)
        try:
            return real_tip(*a, **kw)
        finally:
            inside.pop()

    ran = []        # recorded, not asserted in place: the hint swallows a trial's exceptions

    def never(name):
        real = getattr(layout, name)

        def stage(*a, **kw):
            if inside:
                ran.append(name)
            return real(*a, **kw)
        monkeypatch.setattr(layout, name, stage)

    monkeypatch.setattr(layout, "line_over_text_tip", tip)
    for name in ("compact_tracks", "shrink_feedback", "select_drawing", "draw_selected", "render_readable"):
        never(name)
    _, _, text = draw(source, tmp_path, capsys, "--mode", "slide")
    warning = next(line for line in text.splitlines()
                   if line.startswith("warning: edges[0] ") and "LINE OVER TEXT" in line)
    assert ran == [], ran
    assert ("none of the 3 nearest changes clears it (3 checked in one build, none drawn again: nodes[1] inbound "
            "inbound.1 (Inbound ENI (Availability Zone 1)): dx: 6: still over 'Inbound ENI' in one build; "
            "cols: {id: inbound, min_gap_before: 372}: still over 'Inbound ENI' in one build, …)") in warning, warning
    assert len(finals) == 1, len(finals)


def test_line_over_text_value_is_still_offered_after_one_whole_redraw(tmp_path, capsys, monkeypatch):
    # the change that clears it passes the single builds and is then drawn again in full,
    # once: the value offered is a verified one, and applying it clears the warning
    source = middle_spec(tmp_path)
    finals = counted(monkeypatch, "draw_final")
    _, _, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines()
                   if line.startswith("warning: edges[0] ") and "LINE OVER TEXT" in line)
    value = re.search(r"; try bend_x: (\d+) \(none; the router's \d+ now\) — drawn again, "
                      r"the requested HVH is drawn$", warning)
    assert value, warning
    assert len(finals) == 2, len(finals)           # main's drawing, and the one change that passed
    assert finals[1].edges[0].bend_x.offset == float(value.group(1))
    _, _, again = draw(lot_applied(source, tmp_path, warning), tmp_path, capsys)
    assert not any(line.startswith("warning: edges[0] ") for line in again.splitlines()), again
    assert "Layout OK" in again, again


def test_line_over_text_single_builds_never_offer_a_value_themselves(tmp_path, capsys, monkeypatch):
    # the single builds only turn changes down: with the whole redraw of the change that
    # passes them failing, no value is offered
    source = middle_spec(tmp_path)
    real = layout.draw_final
    seen = []

    def final(spec, *a, **kw):
        seen.append(spec)
        if len(seen) > 1:
            raise layout.M.LayoutError(["the whole redraw fails"])
        return real(spec, *a, **kw)
    monkeypatch.setattr(layout, "draw_final", final)
    _, _, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines()
                   if line.startswith("warning: edges[0] ") and "LINE OVER TEXT" in line)
    assert len(seen) > 1, warning
    assert " — drawn again, " not in warning, warning
    assert re.search(r"bend_x: \d+: cannot be drawn", warning), warning


def test_line_over_text_change_turned_down_by_one_build_is_not_reported_as_drawn_again(tmp_path, capsys):
    # m's dx: 101 is turned down by the first build, yet a whole redraw clears it after two
    # feedback rounds (Codex review of tip-cost): the summary says it was checked in one
    # build, not that it fails when drawn again
    import yaml
    spec = yaml.safe_load((ROOT / "tests/corpus/xy/refuse.layout.yaml").read_text())
    next(n for n in spec["nodes"] if n["id"] == "a")["dx"] = 40
    next(n for n in spec["nodes"] if n["id"] == "m")["label"] = "A longer middle node label"
    source = tmp_path / "refuse-long.layout.yaml"
    source.write_text(yaml.safe_dump(spec))
    _, _, text = draw(source, tmp_path, capsys)
    warning = next(line for line in text.splitlines()
                   if line.startswith("warning: edges[0] ") and "LINE OVER TEXT" in line)
    assert "dx: 101: still refuses the requested VHV in one build" in warning, warning
    assert "clears it when drawn again" not in warning, warning
    assert "checked in one build" in warning, warning
    spec["nodes"][next(i for i, n in enumerate(spec["nodes"]) if n["id"] == "m")]["dx"] = 101
    source.write_text(yaml.safe_dump(spec))
    _, _, again = draw(source, tmp_path, capsys)
    assert not any(line.startswith("warning: edges[0] ") and ("LINE OVER TEXT" in line or "refusing" in line)
                   for line in again.splitlines()), again
