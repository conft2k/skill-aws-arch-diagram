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
    assert S.request_check(spec) == ([], "request: 0/0 items drawn; flows 2/2 follow their paths; "
                                         "flow 1: ec2p_us → ec2d_eu, steps 1–5; flow 2: ec2d_eu → inet_eu, steps 6–8")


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
            "line carries step 6 of another flow and no badge of this one") in problems[0]
    assert line == "request: 0/0 items drawn; flows 0/1 follow their paths; flow 1: ec2pu → ec2de, steps 1–5"


def test_request_flow_reports_a_missing_hop_badge_and_order():
    spec = chain([{"e": "a -> b", "step": 2}, {"e": "b -> c", "step": 1}], steps=[1, 2])
    problems, _ = S.request_check(request(spec, flows=[("f", "abcd", (1, 3))]))
    assert problems == ['REQUEST FLOW request.flows[0] "f": no line c – d (C – D); no badge 3; '
                        "badge 2 on edges[0] (A → B) comes before badge 1 on the path"]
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


# ---- review round 1 (docs/dev: v1.2 review) and the v1.2 check runs

BOX = [{"id": "g", "type": "generic", "label": "Box", "_holds": "c"}]


def test_request_flow_wants_every_line_of_a_shared_number_on_the_path():
    """step_each puts badge 1 on a → b and on a → c: a path over a → b alone does not hold it."""
    edges = [{"e": "a -> b, c", "step": 1, "step_each": True}]
    problems, _ = S.request_check(request(chain(edges, steps=[1]), flows=[("f", "ab", (1, 1))]))
    assert problems == ['REQUEST FLOW request.flows[0] "f": badge 1 is on edges[0] (A → C), '
                        "not on a line of this path"]
    assert S.request_check(request(chain(edges, steps=[1]), flows=[("f", "abac", (1, 1))]))[0] == []


def test_request_names_a_split_overlay_by_the_id_the_spec_gave():
    """The loader draws the overlay `og` as boxes og and og.2 and ends `acm ..> og` on og.2."""
    data = layout_spec._read(ROOT / "tests/corpus/flowcol/r2-overlay-mixed.layout.yaml")[0]
    data["edges"] = list(data.get("edges") or []) + ["acm ..> og"]
    spec = layout_spec.load(data)
    assert spec.groups["og.2"].part_of == "og" and spec.groups["og"].part_of is None
    assert (spec.edges[-1].a, spec.edges[-1].b) == ("acm", "og.2")
    request(spec, items=[("ACM reports to the group", ["acm -- og"])],
            flows=[("f", ["acm", "og"], (1, 1))])
    problems, _ = S.request_check(spec)
    assert not any("no line" in p for p in problems), problems


def test_request_flow_reports_missing_badges_as_ranges_not_one_by_one():
    spec = chain([{"e": "a -> b", "step": 1}, {"e": "b -> c", "step": 2}], steps=[1, 2], nodes="abcd")
    spec.edges[1].step = 4                      # badges 1 and 4 drawn: 2–3 and everything after 4 are not
    problems, _ = S.request_check(request(spec, flows=[("f", "abc", (1, 1000000000))]))
    assert problems == ['REQUEST FLOW request.flows[0] "f": steps 2–3 have no badge; '
                        "steps 5–1000000000 have no badge"]
    problems, _ = S.request_check(request(spec, flows=[("f", "abc", (1, 5))]))
    assert problems == ['REQUEST FLOW request.flows[0] "f": steps 2–3 have no badge; no badge 5']


def test_story_follows_a_line_into_a_box_on_a_middle_hop():
    """1 on a → b, 2 on d → e, joined by b → Box and c → d with c inside the Box."""
    edges = [{"e": "a -> b", "step": 1}, "b -> g", "c -> d", {"e": "d -> e", "step": 2}]
    assert S.step_breaks(chain(edges, steps=[1, 2], nodes="abcde", groups=[dict(BOX[0])])) == []
    # without the box holding c the steps do not meet
    loose = chain(edges, steps=[1, 2], nodes="abcde", groups=[dict(BOX[0], _holds="")])
    assert [line.split(" do not meet")[0] for line in S.step_breaks(loose)] == ["story: steps 1 → 2"]


def test_story_keeps_a_break_inside_a_flow_another_flow_starts_at():
    spec = chain([{"e": "a -> b", "step": 1}, {"e": "c -> d", "step": 2}], steps=[1, 2])
    request(spec, flows=[("one", "abcd", (1, 2)), ("two", "cd", (2, 2))])
    assert [line.split(" do not meet")[0] for line in S.step_breaks(spec)] == ["story: steps 1 → 2"]


def test_request_flow_passes_from_a_node_to_the_box_that_holds_it():
    """The v1.2 check run: the attachment line ends on the VPC box, and the path names the
    EC2 in it first — [ec_pu, pu, ed_u, …]. A neighbour pair where one holds the other is
    joined without a line, either way round."""
    spec = layout_spec.load(ROOT / "docs/examples/specs/cloudwan-service-insertion.layout.yaml")
    request(spec, flows=[("1: us Production EC2 → eu Development EC2 (dual-hop)",
                          ["ec_pu", "pu", "ed_u", "nfg_u", "eni_u", "fw_u", "eni_u", "nfg_u", "ed_u", "ed_e",
                           "nfg_e", "eni_e", "fw_e", "eni_e", "nfg_e", "ed_e", "de", "ec_de"], (1, 5))])
    assert S.request_check(spec) == ([], "request: 0/0 items drawn; flows 1/1 follow their paths; "
                                         "flow 1: ec_pu → ec_de, steps 1–5")
    # a box that does not hold the node is still a hop that needs its line
    request(spec, flows=[("wrong VPC", ["ec_pu", "du", "ed_u"], (1, 1))])
    assert S.request_check(spec)[0] == [
        'REQUEST FLOW request.flows[0] "wrong VPC": no line ec_pu – du (Production EC2 (Region us-east-1) – '
        "Development VPC (Region us-east-1)); badge 1 is on edges[0] (Production VPC (Region us-east-1) → "
        "Core network edge (Region us-east-1)), not on a line of this path"]


def test_request_line_shows_each_flows_ends_and_steps():
    """A path cut short to pass shows on the request: line."""
    spec = chain([{"e": "a -> b", "step": 1}, {"e": "b -> c", "step": 2}, "c -> d"], steps=[1, 2])
    _, line = S.request_check(request(spec, flows=[("f", "abcd", (1, 2)), ("g", "bc", (2, 2))]))
    assert line == ("request: 0/0 items drawn; flows 2/2 follow their paths; "
                    "flow 1: a → d, steps 1–2; flow 2: b → c, step 2")


# ---- review round 2: each scenario as the review wrote it

def held(holds):
    return [{"id": "g", "type": "generic", "label": "Box", "_holds": holds}]


def test_request_flow_does_not_cross_between_siblings_through_their_box():
    """g holds b and c and the only line is a → b: [a, b, g, c] does not reach c."""
    spec = chain([{"e": "a -> b", "step": 1}], steps=[1], nodes="abc", groups=held("bc"))
    problems, _ = S.request_check(request(spec, flows=[("f", ["a", "b", "g", "c"], (1, 1))]))
    assert problems == ['REQUEST FLOW request.flows[0] "f": no line b – g (B – Box)']
    # the two places a box joins without a line: the first node's box, the last node's box
    spec = chain([{"e": "g -> c", "step": 1}], steps=[1], nodes="abcd", groups=held("ab"))
    assert S.request_check(request(spec, flows=[("f", ["a", "g", "c"], (1, 1))]))[0] == []
    spec = chain([{"e": "a -> g", "step": 1}], steps=[1], nodes="abcd", groups=held("bc"))
    assert S.request_check(request(spec, flows=[("f", ["a", "g", "c"], (1, 1))]))[0] == []


def test_request_flow_keeps_the_badge_of_a_line_between_a_node_and_its_box():
    """Badge 1 sits on the line b → g drawn inside g: [b, g] holds it."""
    spec = chain([{"e": "b -> g", "step": 1}], steps=[1], nodes="ab", groups=held("b"))
    assert S.request_check(request(spec, flows=[("f", ["b", "g"], (1, 1))]))[0] == []


def test_request_flow_leaves_a_split_overlay_from_the_box_it_arrived_at():
    """`acm ..> og` is drawn to og.2 and `og ..> alb` from og: no line joins the two boxes."""
    data = layout_spec._read(ROOT / "tests/corpus/flowcol/r2-overlay-mixed.layout.yaml")[0]
    data["edges"] = [{"e": "acm ..> og", "step": 1}, "og ..> alb"]
    data["note"] = {"steps": [["ACM → group", "one"]]}
    spec = layout_spec.load(data)
    assert [(e.a, e.b) for e in spec.edges] == [("acm", "og.2"), ("og", "alb")]
    problems, _ = S.request_check(request(spec, flows=[("f", ["acm", "og", "alb"], (1, 1))]))
    assert len(problems) == 1 and "no line og – alb" in problems[0], problems
    # each hop alone is drawn
    assert S.request_check(request(spec, items=[("x", ["acm -- og", "og -- alb"])]))[0] == []


def test_request_flow_starts_the_next_number_after_the_last_line_of_this_one():
    """1 on a → b and a → c, 2 on a → d: along [b, a, d, a, c] the badges read 1, 2, 1."""
    edges = [{"e": "a -> b, c", "step": 1, "step_each": True}, {"e": "a -> d", "step": 2}]
    spec = chain(edges, steps=[1, 2])
    problems, _ = S.request_check(request(spec, flows=[("f", "badac", (1, 2))]))
    assert problems == ['REQUEST FLOW request.flows[0] "f": badge 2 on edges[1] (A → D) comes before badge 1 '
                        "on the path"]
    assert S.request_check(request(spec, flows=[("f", "bacad", (1, 2))]))[0] == []


def test_story_does_not_meet_through_a_box_two_ends_only_share():
    """1 on g → x, 2 on a → b, b → u, 3 on c → d, with u and c inside g: after step 2 the
    line g → x is behind, and u and c are only siblings."""
    edges = [{"e": "g -> x", "step": 1}, {"e": "a -> b", "step": 2}, "b -> u", {"e": "c -> d", "step": 3}]
    spec = chain(edges, steps=[1, 2, 3], nodes="xabucd", groups=held("uc"))
    # 1 → 2 meets: g's line reaches u inside it, and u – b is a line
    assert [line.split(" do not meet")[0] for line in S.step_breaks(spec)] == ["story: steps 2 → 3"]
