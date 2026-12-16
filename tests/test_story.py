"""layout_story: the story lines read from a Spec alone — `steps:`, `story:`, `no line:` and
the `request:` check (REQUEST MISSING / FLOW / MEDIUM).

The two Cloud WAN service insertion specs under tests/fixtures/story/ are drawings that went
out wrong: cwan-si-base puts step 5 ("eu edge → Dev EC2") on a us-east-1 line
(docs/dev/perf-iterations ticket 05); cwan-si-after leaves two VPC attachments out.
"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout_spec  # noqa: E402
import layout_story as S  # noqa: E402

FIX = ROOT / "tests/fixtures/story"
BASE = FIX / "cwan-si-base.layout.yaml"
AFTER = FIX / "cwan-si-after.layout.yaml"
EC2 = "service/Amazon-EC2"


def chain(edges, steps=(), nodes="abcd", groups=()):
    """A row of EC2 nodes a, b, c, …, the given edges and one legend row per step."""
    spec = {"name": "t", "cols": [f"c{i}" for i in range(len(nodes))], "rows": ["r"],
            "groups": list(groups),
            "nodes": [dict({"id": n, "icon": EC2, "label": n.upper(), "at": [f"c{i}", "r"]},
                           **({"in": groups[0]["id"]} if groups and n in groups[0].get("_holds", "") else {}))
                      for i, n in enumerate(nodes)],
            "edges": edges}
    for g in spec["groups"]:
        g.pop("_holds", None)
    if steps:
        spec["note"] = {"steps": [[f"hop {k}", f"text {k}"] for k in steps]}
    return layout_spec.load(spec)


def request(spec, items=(), flows=(), medium=None):
    spec.request = NS(medium=medium, src="request",
                      items=[NS(what=w, has=list(h), src=f"request.items[{i}]") for i, (w, h) in enumerate(items)],
                      flows=[NS(what=w, path=list(p), steps=tuple(s), src=f"request.flows[{i}]")
                             for i, (w, p, s) in enumerate(flows)])
    return spec


# ---- steps:

def test_step_echo_names_each_badge_line_and_its_legend_row():
    out = S.step_echo(layout_spec.load(BASE))
    assert out[0] == "steps: 9 badges"
    assert len(out) == 10
    assert out[5] == ("  5: edges[2] (Edge (Region us-east-1) – development (Region us-east-1)); "
                      "legend: eu edge → Dev EC2:")


def test_step_echo_is_empty_without_steps():
    assert S.step_echo(chain(["a -> b"])) == []


def test_step_echo_lists_every_line_of_a_shared_number():
    spec = chain([{"e": "a -> b, c", "step": 1, "step_each": True}], steps=[1])
    assert S.step_echo(spec) == ["steps: 1 badge", "  1: edges[0] (A → B), edges[0] (A → C); legend: hop 1"]


# ---- story:

def test_story_catches_the_badge_on_another_regions_line():
    """Ticket 05: step 5 sits on us-east-1's edge – development line, step 4 on eu-west-1's."""
    out = S.step_breaks(layout_spec.load(BASE))
    assert out[0] == (
        "story: steps 4 → 5 do not meet: no line without a lower step joins edges[10] (Edge (Region eu-west-1) "
        "– Firewall (Region eu-west-1)) and edges[2] (Edge (Region us-east-1) – development (Region "
        "us-east-1)); if 5 starts another flow or a setup action, say so in its legend row")
    assert [line.split(" do not meet")[0] for line in out] == [
        "story: steps 4 → 5", "story: steps 5 → 6", "story: steps 6 → 7"]


def test_story_is_silent_when_steps_follow_each_other():
    assert S.step_breaks(layout_spec.load(AFTER)) == []
    assert S.step_breaks(chain([{"e": "a -> b", "step": 1}, "b -> c", {"e": "c -> d", "step": 2}],
                               steps=[1, 2])) == []


def test_story_does_not_walk_back_over_a_lower_step():
    # 2 → 3 would only meet through step 1's line
    spec = chain([{"e": "b -> a", "step": 1}, {"e": "b -> c", "step": 2}, {"e": "a -> d", "step": 3}],
                 steps=[1, 2, 3])
    assert [line.split(" do not meet")[0] for line in S.step_breaks(spec)] == ["story: steps 2 → 3"]


def test_story_joins_a_line_to_a_box_with_the_nodes_in_it():
    groups = [{"id": "g", "type": "generic", "label": "Box", "_holds": "bc"}]
    spec = chain([{"e": "a -> g", "step": 1}, {"e": "c -> d", "step": 2}], steps=[1, 2], groups=groups)
    assert S.step_breaks(spec) == []


def test_story_skips_the_boundary_between_two_request_flows():
    spec = chain([{"e": "a -> b", "step": 1}, {"e": "c -> d", "step": 2}], steps=[1, 2])
    assert len(S.step_breaks(spec)) == 1
    request(spec, flows=[("one", "ab", (1, 1)), ("two", "cd", (2, 2))])
    assert S.step_breaks(spec) == []


# ---- no line:

def test_no_line_names_the_nodes_of_the_two_missing_attachments():
    assert S.lonely_nodes(layout_spec.load(AFTER)) == (
        "no line: development (us-east-1), Dev EC2 (us-east-1), Prod EC2 (eu-west-1), production (eu-west-1)")


def test_no_line_is_none_when_every_node_has_a_line():
    assert S.lonely_nodes(layout_spec.load(BASE)) is None


def test_no_line_counts_a_line_to_the_box_around_a_node():
    groups = [{"id": "g", "type": "generic", "label": "Box", "_holds": "bc"}]
    assert S.lonely_nodes(chain(["a -> g"], groups=groups)) == "no line: D"


# ---- request:

def test_no_request_no_lines():
    assert S.request_check(layout_spec.load(BASE)) == ([], None)


def test_request_missing_names_the_item_and_what_is_not_drawn():
    spec = request(layout_spec.load(AFTER), medium="document", items=[
        ("us Dev VPC attached to development", ["vpcd_us -- segd_us"]),
        ("eu Prod VPC attached to production", ["segp_eu -- vpcp_eu"]),
        ("us Prod VPC attached to production", ["vpcp_us -- segp_us"]),
        ("Network Firewall in each Inspection VPC", ["nfw_us", "nfw_eu"]),
        ("NFG in each Region", ["nfg_*"]),
        ("a transit gateway", ["tgw"]),
    ])
    problems, line = S.request_check(spec)
    assert problems == [
        'REQUEST MISSING request.items[0] "us Dev VPC attached to development": no line vpcd_us – segd_us '
        "(Development VPC (us-east-1) – development (us-east-1))",
        'REQUEST MISSING request.items[1] "eu Prod VPC attached to production": no line segp_eu – vpcp_eu '
        "(production (eu-west-1) – Production VPC (eu-west-1))",
        "REQUEST MISSING request.items[5] \"a transit gateway\": 'tgw' is not in the spec",
    ]
    assert line == "request: 3/6 items drawn; flows 0/0 follow their paths; medium document"


def test_request_line_matches_either_way_and_any_operator():
    spec = request(chain(["a ..> b"]), items=[("x", ["b -> a"]), ("y", ["a -- b"]), ("z", ["a <-> c"])])
    problems, line = S.request_check(spec)
    assert [p.split(":")[0] for p in problems] == ['REQUEST MISSING request.items[2] "z"']
    assert line == "request: 2/3 items drawn; flows 0/0 follow their paths"


def test_request_flow_passes_on_a_path_with_a_round_trip():
    spec = request(layout_spec.load(AFTER), flows=[
        ("1: us Prod EC2 → eu Dev EC2 (dual-hop)",
         ["ec2p_us", "segp_us", "edge_us", "nfw_us", "edge_us", "edge_eu", "nfw_eu", "edge_eu", "segd_eu",
          "ec2d_eu"], (1, 5)),
        ("2: eu Dev EC2 → Internet (send-to)",
         ["ec2d_eu", "segd_eu", "edge_eu", "nfw_eu", "nat_eu", "igw_eu", "inet_eu"], (6, 8)),
    ])
    assert S.request_check(spec) == ([], "request: 0/0 items drawn; flows 2/2 follow their paths")


def test_request_flow_catches_ticket_05_and_the_line_two_flows_share():
    spec = request(layout_spec.load(BASE), flows=[
        ("1: us Prod EC2 → eu Dev EC2", ["ec2pu", "spu", "cwu", "fwu", "cwu", "cwe", "fwe", "cwe", "sde", "ec2de"],
         (1, 5)),
    ])
    problems, line = S.request_check(spec)
    assert len(problems) == 1
    assert problems[0].startswith('REQUEST FLOW request.flows[0] "1: us Prod EC2 → eu Dev EC2": ')
    assert ("badge 5 is on edges[2] (Edge (Region us-east-1) – development (Region us-east-1)), "
            "not on a line of this path") in problems[0]
    assert ("edges[7] (development (Region eu-west-1) – EC2 (Region eu-west-1, Development VPC)): "
            "line carries step 6 of another flow; one line holds one badge") in problems[0]
    assert line == "request: 0/0 items drawn; flows 0/1 follow their paths"


def test_request_flow_reports_a_missing_hop_badge_and_order():
    spec = chain([{"e": "a -> b", "step": 2}, {"e": "b -> c", "step": 1}], steps=[1, 2])
    problems, _ = S.request_check(request(spec, flows=[("f", "abcd", (1, 3))]))
    assert problems == ['REQUEST FLOW request.flows[0] "f": no line c – d (C – D); '
                        "badge 2 on edges[0] (A → B) comes before badge 1 on the path; no badge 3"]
    problems, _ = S.request_check(request(spec, flows=[("f", "abx", (2, 2))]))
    assert problems == ["REQUEST FLOW request.flows[0] \"f\": 'x' is not in the spec"]


def test_request_medium():
    spec = chain(["a -> b"])
    assert S.request_check(request(spec, medium="document")) == (
        [], "request: 0/0 items drawn; flows 0/0 follow their paths; medium document")
    assert S.request_check(request(spec, medium="both"))[0] == []
    problems, _ = S.request_check(request(spec, medium="slide"))
    assert problems == ["REQUEST MEDIUM request.medium: the request is a slide, this run draws a document "
                        "(mode / --mode) — draw it as a slide"]
    spec.mode = "slide"
    problems, _ = S.request_check(request(spec, medium="document"))
    assert problems == ["REQUEST MEDIUM request.medium: the request is a document, this run draws a slide "
                        "(mode / --mode) — draw it as a document; a document request stays a document"]
