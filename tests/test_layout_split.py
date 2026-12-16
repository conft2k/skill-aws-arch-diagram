"""Column splitting (v1.4.0): layout_split.column_classes says which nodes of a column
need not line up, split_tracks gives them alias columns."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import layout_spec  # noqa: E402
import layout_split  # noqa: E402

EC2 = "service/Amazon-EC2"
EXAMPLES = ROOT / "docs" / "examples" / "specs"


def node(i, box, col, row, **kw):
    return {"id": i, "icon": EC2, "label": i.upper(), "in": box, "at": [col, row], **kw}


def rows(**over):
    """A VPC with two nodes in the first row, a subnet with two in the second, both on
    columns c1 and c2: nothing ties the VPC's nodes to the subnet's."""
    spec = {"name": "t", "mode": "document", "cols": ["c1", "c2"], "rows": ["r1", "r2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "sn", "type": "private", "label": "Subnet", "in": "cloud"}],
            "nodes": [node("a", "vpc", "c1", "r1"), node("b", "vpc", "c2", "r1"),
                      node("c", "sn", "c1", "r2"), node("d", "sn", "c2", "r2")],
            "edges": []}
    spec.update(over)
    return spec


def classes(spec):
    return layout_split.column_classes(layout_spec.load(spec))


def test_nodes_of_one_column_in_unrelated_boxes_are_two_classes():
    assert classes(rows()) == {"c1": [["a"], ["c"]], "c2": [["b"], ["d"]]}


def test_nodes_in_one_box_stay_together():
    spec = rows()
    spec["nodes"][2:] = [node("c", "vpc", "c1", "r2"), node("d", "vpc", "c2", "r2")]
    spec["groups"].pop()
    assert classes(spec) == {}


def test_a_line_between_two_nodes_of_the_column_keeps_them_on_one_x():
    assert classes(rows(edges=[{"e": "a -> c"}])) == {"c2": [["b"], ["d"]]}
    assert classes(rows(edges=[{"e": "a -> c"}, {"e": "d -> b"}])) == {}


def test_a_line_to_another_column_ties_nothing():
    assert classes(rows(edges=[{"e": "a -> d"}])) == {"c1": [["a"], ["c"]], "c2": [["b"], ["d"]]}


def test_twins_stay_together():
    spec = rows()
    spec["groups"][2]["type"] = "vpc"               # two VPCs of one structure: twins
    assert classes(spec) == {}


def test_boxes_in_the_same_place_of_two_parents_stay_together():
    spec = {"name": "t", "mode": "document", "cols": ["c1", "c2"], "rows": ["r1", "r2", "r3"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "ra", "type": "region", "label": "Region A", "in": "cloud"},
                       {"id": "rb", "type": "region", "label": "Region B", "in": "cloud"}],
            "nodes": [node("a", "ra", "c1", "r1"), node("b", "ra", "c2", "r1"),
                      node("c", "rb", "c1", "r2", sub="a caption that makes the twins unlike"),
                      node("d", "rb", "c2", "r2"), node("e", "rb", "c2", "r3")],
            "edges": []}
    assert classes(spec) == {}                      # not twins (rb has a third node), but parallel
    spec["nodes"][4]["at"] = ["c1", "r3"]
    spec["nodes"].append(node("f", "cloud", "c1", "r3"))
    spec["nodes"][4] = node("e", "rb", "c2", "r3")
    assert classes(spec) == {"c1": [["a", "c"], ["f"]]}


def test_template_instances_stay_together():
    spec = {"name": "t", "mode": "document", "cols": ["c1"], "rows": ["r0", "az1", "az2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "az", "type": "az", "in": "vpc", "per": ["az1", "az2"]},
                       {"id": "sn", "type": "private", "label": "Subnet {n}", "in": "az"}],
            "nodes": [{"id": "x", "icon": EC2, "label": "X", "in": "cloud", "at": ["c1", "r0"]},
                      {"id": "ec", "icon": EC2, "label": "EC2 {n}", "in": "sn", "col": "c1"}],
            "edges": []}
    assert classes(spec) == {"c1": [["x"], ["ec.1", "ec.2"]]}


@pytest.mark.parametrize("change", [
    lambda s: s["cols"].__setitem__(0, {"id": "c1", "shared": True}),
    lambda s: s["groups"][2].update(span={"cols": ["c1", "c2"]}),
    lambda s: s["nodes"].append({"id": "p", "icon": EC2, "label": "P", "in": "cloud", "xy": ["col.c1", 400]}),
    lambda s: (s["cols"].append("c3"), s["rows"].append("r3"),
               s["nodes"].append({"id": "w", "icon": EC2, "label": "Wide", "in": "cloud", "at": ["c1..c3", "r3"]})),
    lambda s: s.update(edges=[{"e": "a -> d", "bend_x": "col.c1+40"}]),
    lambda s: s.update(raw=[{"layer": "above", "svg": '<rect x="{col.c1}" y="10" width="4" height="4"/>'}]),
], ids=["shared", "span", "xy", "colspan", "bend_x", "raw"])
def test_a_column_something_names_or_spans_is_not_split(change):
    spec = rows()
    change(spec)
    got = classes(spec)
    assert "c1" not in got


def test_the_route_table_column_is_not_split():
    got = layout_split.column_classes(layout_spec.load(EXAMPLES / "nfw-reference-architecture.layout.yaml"))
    spec = layout_spec.load(EXAMPLES / "nfw-reference-architecture.layout.yaml")
    held = {n.col for n in spec.nodes.values() if n.assoc is not None}
    assert held and not held & set(got)
    assert got == {"fw": [["fwe.1", "fwe.2"], ["nfw"]]}


def test_the_cloud_wan_example_splits_the_two_columns_its_inspection_vpcs_share():
    spec = layout_spec.load(EXAMPLES / "cloudwan-service-insertion.layout.yaml")
    assert layout_split.column_classes(spec) == {"sD": [["sd_u", "sd_e"], ["fw_u", "fw_e"]],
                                                "dc": [["ec_du", "ec_de"], ["nat_u", "nat_e"]]}


def test_split_tracks_appends_aliases_and_leaves_the_spec_alone():
    spec = layout_spec.load(rows())
    cols = [(t.id, t.index) for t in spec.cols]
    out, aliases = layout_split.split_tracks(spec)
    assert aliases == {"c1~1": "c1", "c2~1": "c2"}
    assert [(t.id, t.index, t.alias_of) for t in out.cols] == [("c1", 0, None), ("c2", 1, None),
                                                              ("c1~1", 0, "c1"), ("c2~1", 1, "c2")]
    assert {i: n.col for i, n in out.nodes.items()} == {"a": "c1", "b": "c2", "c": "c1~1", "d": "c2~1"}
    assert [(t.id, t.index) for t in spec.cols] == cols and spec.nodes["c"].col == "c1"
    assert out.groups is spec.groups and out.groups["sn"].cols == ("c1", "c2")
    assert layout_split.base(out, "c1~1") == "c1" and layout_split.base(out, "c2") == "c2"


def test_an_alias_takes_no_gap_of_its_column_and_a_split_spec_does_not_split_again():
    spec = layout_spec.load(rows(cols=["c1", {"id": "c2", "min_gap_before": 200, "min_w": 90}]))
    out, _ = layout_split.split_tracks(spec)
    alias = next(t for t in out.cols if t.id == "c2~1")
    assert (alias.min_gap_before, alias.min_w) == (0.0, 0.0)
    again, aliases = layout_split.split_tracks(out)
    assert again is out and aliases == {}


def test_nothing_to_split_returns_the_spec_itself():
    spec = layout_spec.load(rows(edges=[{"e": "a -> c"}, {"e": "d -> b"}]))
    out, aliases = layout_split.split_tracks(spec)
    assert out is spec and aliases == {}


def test_shared_is_a_column_key_only():
    with pytest.raises(layout_spec.SpecError) as e:
        layout_spec.load(rows(rows=[{"id": "r1", "shared": True}, "r2"]))
    assert "only a column takes shared" in str(e.value)
    with pytest.raises(layout_spec.SpecError) as e:
        layout_spec.load(rows(cols=[{"id": "c1", "shared": "yes"}, "c2"]))
    assert "shared: expected true or false" in str(e.value)


# ---- the split spec solved and routed (aliases read as their column wherever order decides)

import layout  # noqa: E402
import layout_route  # noqa: E402
import layout_solve as LS  # noqa: E402
import layout_text  # noqa: E402
from layout_model import Geometry  # noqa: E402

LONG = "a caption far wider than the icon above it"


def wide_low():
    """rows(), the subnet's captions wide: its row sets the c1 → c2 gap for the VPC too."""
    spec = rows(cols=["c1", "c2", "c3"])
    for n in spec["nodes"][2:]:
        n["sub"] = LONG
    spec["nodes"].append(node("e", "sn", "c3", "r2"))       # a third column: the two boxes are not aligned
    spec["edges"] = [{"e": "a -> b"}, {"e": "c -> d"}]
    return spec


def plan(spec):
    with layout_text.font_context(spec.font_factor, spec.font_steps):
        return layout_route.plan(spec)


def x_solve(spec, reqs):
    """The minimal x of every variable (before hug) under the given route requirements."""
    with layout_text.font_context(spec.font_factor, spec.font_steps):
        m = LS._Model(spec)
        return m, LS._solve_x(m, reqs)[0]


def test_an_alias_has_its_columns_index_for_the_solver_and_the_router():
    out, _ = layout_split.split_tracks(layout_spec.load(rows()))
    assert out.col_index() == {"c1": 0, "c2": 1, "c1~1": 0, "c2~1": 1}
    assert LS._Model(out).ci == out.col_index() and layout_route._indices(out)[0] == out.col_index()
    m = LS._Model(out)
    assert m.item_node("c").xr == m.item_node("a").xr == (0, 0)
    assert m.item_group("sn").xr == m.item_group("vpc").xr == (0, 1)


def test_splitting_never_moves_a_variable_right_on_the_same_requirements():
    for make in (rows, wide_low):
        spec = layout_spec.load(make())
        out, aliases = layout_split.split_tracks(spec)
        reqs = plan(spec)                       # one plan for both solves: the solver alone is compared
        _, before = x_solve(spec, reqs)
        _, after = x_solve(out, reqs)
        for v, x in after.items():
            kind, _, ref = v.partition(":")
            old = before[f"col:{aliases[ref]}"] if kind == "col" and ref in aliases else before[v]
            assert x <= old + 1e-6, (v, x, old)
    assert after["col:c2"] - after["col:c1"] < before["col:c2"] - before["col:c1"] - 50   # the VPC's own gap


def test_the_cloud_wan_example_solves_no_wider_split_and_its_inspection_vpc_narrower():
    spec = layout_spec.load(EXAMPLES / "cloudwan-service-insertion.layout.yaml")
    out, aliases = layout_split.split_tracks(spec)
    reqs = plan(spec)
    assert sorted(map(repr, plan(out))) == sorted(map(repr, reqs))      # and the router asks the same of both
    _, before = x_solve(spec, reqs)
    _, after = x_solve(out, reqs)
    for v, x in after.items():
        kind, _, ref = v.partition(":")
        old = before[f"col:{aliases[ref]}"] if kind == "col" and ref in aliases else before[v]
        assert x <= old + 1e-6, (v, x, old)
    assert after["group:iu.R"] < before["group:iu.R"] - 100


def test_an_alias_is_held_only_by_the_columns_its_own_boxes_use():
    spec = wide_low()
    spec["cols"] = ["c0", "c1", "c2", "c3"]
    spec["nodes"].append(node("z", "vpc", "c0", "r1"))
    out, _ = layout_split.split_tracks(layout_spec.load(spec))
    assert {i: n.col for i, n in out.nodes.items() if "~" in n.col} == {"c": "c1~1", "d": "c2~1"}
    m = LS._Model(out)
    m.build("x")
    order = sorted((c.a, c.b) for c in m.cons["x"] if c.owner.startswith("track:"))
    assert order == [("col:c0", "col:c1"), ("col:c1", "col:c2"), ("col:c1~1", "col:c2~1"), ("col:c2", "col:c3"),
                     ("col:c2~1", "col:c3")]      # the subnet's c1~1 → c2~1 → c3; nothing ties them to c0, c1, c2


def test_twins_on_alias_columns_are_measured_on_their_own_columns():
    spec = rows()
    spec["groups"][2]["type"] = "vpc"                     # vpc and sn: twins on c1, c2
    spec["groups"].append({"id": "other", "type": "private", "label": "Other", "in": "cloud"})
    spec["rows"].append("r3")
    spec["nodes"] += [node("e", "other", "c1", "r3", sub=LONG), node("f", "other", "c2", "r3", sub=LONG)]
    out, aliases = layout_split.split_tracks(layout_spec.load(spec))
    assert out.nodes["a"].col == out.nodes["c"].col == "c1" and out.nodes["e"].col == "c1~1"
    m = LS._Model(out)
    (cls,) = m.twin_sets()
    assert [mem[1][1] for mem in cls] == [["c1", "c2"], ["c1", "c2"]]
    spec["nodes"].insert(0, node("y", "other", "c1", "r3", sub=LONG))     # first on c1: the twins come second there
    out, _ = layout_split.split_tracks(layout_spec.load(spec))
    assert out.nodes["a"].col == out.nodes["c"].col == "c1~1" and out.nodes["b"].col == "c2"
    (cls,) = LS._Model(out).twin_sets()
    assert [mem[1][1] for mem in cls] == [["c1~1", "c2"], ["c1~1", "c2"]]


def test_a_line_into_a_box_keeps_its_end_on_the_boxs_column():
    spec = rows(edges=[{"e": "a -> sn"}])
    assert classes(spec) == {}       # a stays above the subnet, and the subnet's columns stay whole


def test_the_feedback_bracket_never_asks_for_a_gap_against_the_column_order():
    geom = Geometry("document", 64, 0, 0, {"c1": 100.0, "c2": 400.0, "c3": 600.0, "c2~1": 250.0, "c1~1": 300.0}, {})
    geom.col_alias = {"c2~1": "c2", "c1~1": "c1"}
    assert layout.bracket(geom, "x", 150) == ("col:c1", "col:c2~1", 150.0)
    assert layout.bracket(geom, "x", 270) == ("col:c2~1", "col:c3", 350.0)     # not c1~1 (before it), not c2 (itself)
    assert layout.bracket(geom, "x", 350) == ("col:c1~1", "col:c2", 100.0)
    assert layout.bracket(geom, "x", 50) is None and layout.bracket(geom, "x", 700) is None
    plain = Geometry("document", 64, 0, 0, {"c1": 100.0, "c2": 400.0, "c3": 600.0}, {})
    assert layout.bracket(plain, "x", 450) == ("col:c2", "col:c3", 200.0)


def test_an_alias_is_named_by_its_column_and_its_boxes():
    out, _ = layout_split.split_tracks(layout_spec.load(rows()))
    assert layout.track_name(out, "c1~1") == "c1 (Subnet)" and layout.track_name(out, "c1") == "c1"
    assert layout.var_name(out, "col:c2~1") == "col:c2 (Subnet)"


def test_a_split_spec_draws_and_checks_like_any_other(tmp_path):
    out, aliases = layout_split.split_tracks(layout_spec.load(wide_low()))
    assert aliases
    whole = layout.render_readable(layout_spec.load(wide_low()), "t.yaml", tmp_path / "a.svg")
    split = layout.render_readable(out, "t.yaml", tmp_path / "b.svg")
    assert split[0].geom.groups["vpc"].rect.w < whole[0].geom.groups["vpc"].rect.w - 50
    assert split[0].geom.canvas_w <= whole[0].geom.canvas_w
    assert layout.problem_count(split[3]) == 0
    with layout_text.font_context(out.font_factor, out.font_steps):
        got = {i.gid: i for i in LS.imposed_widths(split[0].spec, layout_route.plan(split[0].spec), split[0].geom)}
    assert got["vpc"].imposed == 0


# ---- review of d55f1c4..ab9839a ---------------------------------------------------------

def test_a_line_onto_an_overlay_keeps_its_end_above_the_overlays_member():
    spec = rows(edges=[{"e": "a -> ov"}])
    spec["groups"].append({"id": "ov", "type": "generic", "label": "Overlay", "over": ["c"]})
    assert "c1" not in classes(spec)


def test_a_line_into_a_box_from_a_column_between_its_own_keeps_the_boxs_columns_whole():
    spec = {"name": "t", "mode": "document", "cols": ["c1", "c2", "c3"], "rows": ["r1", "r2", "r3"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "sn", "type": "private", "label": "Subnet", "in": "cloud"}],
            "nodes": [node("a", "vpc", "c1", "r1"), node("b", "vpc", "c3", "r1"),
                      node("c", "sn", "c1", "r2"), node("d", "sn", "c2", "r2"), node("e", "sn", "c3", "r2"),
                      node("x", "cloud", "c2", "r3")],
            "edges": []}
    assert set(classes(spec)) == {"c1", "c2", "c3"}
    spec["edges"] = [{"e": "x -> vpc"}]                      # straight up column c2 into the VPC on c1 and c3
    assert classes(spec) == {}


def test_a_line_into_a_box_from_an_xy_node_tied_to_a_column_between_its_own_keeps_them_whole():
    """Review of ab9839a..bfe34cb: the router reads `xy: [col.c2, …]` as on c2 (layout_route._end),
    so the line runs straight up c2 into the VPC on c1 and c3 just the same."""
    spec = {"name": "t", "mode": "document", "cols": ["c1", {"id": "c2", "min_gap_before": 500}, "c3", "c4"],
            "rows": ["r1", "r2", "r3"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "sn", "type": "private", "label": "Subnet", "in": "cloud"}],
            "nodes": [node("a", "vpc", "c1", "r1"), node("b", "vpc", "c3", "r1"),
                      node("c", "sn", "c1", "r2"), node("e", "sn", "c3", "r2"), node("f", "sn", "c4", "r2"),
                      {"id": "x", "icon": EC2, "label": "X", "in": "cloud", "xy": ["col.c2", "row.r3"]}],
            "edges": []}
    assert {"c1", "c3"} <= set(classes(spec))
    spec["edges"] = [{"e": "x -> vpc"}]
    assert not {"c1", "c3"} & set(classes(spec))
    loaded = layout_spec.load(spec)
    assert layout_split._range(loaded, "x", loaded.col_index()) == (1, 1)


def test_a_line_ties_only_columns_both_of_its_ends_are_on():
    spec = rows(cols=["c1", "c2", "c3"], edges=[{"e": "cloud -> x"}])
    spec["nodes"].append(node("x", None, "c3", "r1"))
    del spec["nodes"][-1]["in"]
    assert classes(spec) == {"c1": [["a"], ["c"]], "c2": [["b"], ["d"]]}


def test_two_template_nodes_are_not_each_others_instances():
    spec = {"name": "t", "mode": "document", "cols": ["c1"], "rows": ["az1", "az2"],
            "groups": [{"id": "cloud", "type": "cloud"},
                       {"id": "vpc", "type": "vpc", "label": "VPC", "in": "cloud"},
                       {"id": "az", "type": "az", "in": "vpc", "per": ["az1", "az2"]},
                       {"id": "pub", "type": "public", "label": "Public", "in": "az", "only": [1]},
                       {"id": "prv", "type": "private", "label": "Private", "in": "az", "only": [2]}],
            "nodes": [{"id": "s", "icon": EC2, "label": "S", "in": "pub", "col": "c1"},
                      {"id": "w", "icon": EC2, "label": "W", "in": "prv", "col": "c1"}],
            "edges": []}
    loaded = layout_spec.load(spec)
    assert sorted(loaded.nodes) == ["s.1", "w.2"]
    assert layout_split.column_classes(loaded) == {"c1": [["s.1"], ["w.2"]]}


def test_the_bracket_tries_an_earlier_left_track_when_the_nearest_has_none_after_it():
    geom = Geometry("document", 64, 0, 0, {"c1": 100.0, "c2": 400.0, "c2~1": 200.0}, {})
    geom.col_alias = {"c2~1": "c2"}
    assert layout.bracket(geom, "x", 250) == ("col:c1", "col:c2", 300.0)
