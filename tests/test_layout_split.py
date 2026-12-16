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
