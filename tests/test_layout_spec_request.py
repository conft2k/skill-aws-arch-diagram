"""The `request:` spec key: layout_spec loads its form into Spec.request (layout_model
RequestSpec), reports a wrong form as a spec problem, and leaves an id the spec does not have
to the REQUEST check on the drawing (layout_story.request_check). A spec draws the same
draft, byte for byte, with the key and without it."""
import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
import layout_model as M  # noqa: E402
import layout_spec as L  # noqa: E402
import layout_story  # noqa: E402

EC2 = "service/Amazon-EC2"


def spec(request=None, **more):
    d = {"name": "t", "cols": ["c1", "c2", "c3"], "rows": ["r"],
         "nodes": [{"id": n, "icon": EC2, "label": n.upper(), "at": [f"c{i + 1}", "r"]} for i, n in enumerate("abc")],
         "edges": [{"e": "a -> b", "step": 1}, {"e": "b -> c", "step": 2}],
         "note": {"steps": [["A → B", "one"], ["B → C", "two"]]}}
    if request is not None:
        d["request"] = request
    d.update(more)
    return d


def problems(request):
    with pytest.raises(M.SpecError) as e:
        L.load(spec(request))
    return e.value.problems


def test_no_request_key_is_none():
    assert L.load(spec()).request is None


def test_request_loads_into_the_model():
    r = L.load(spec({
        "medium": "document",
        "items": [{"what": "A reaches B", "has": "a  --  b"},
                  {"what": "both ends", "has": ["a", "c", "b <-> c"]}],
        "flows": [{"what": "1: A to C", "path": ["a", "b", "c"], "steps": [1, 2]},
                  {"what": "one step", "path": ["a", "b"], "steps": 1}],
    })).request
    assert r == M.RequestSpec(
        medium="document",
        items=[M.RequestItem(what="A reaches B", has=["a -- b"], src="request.items[0]"),
               M.RequestItem(what="both ends", has=["a", "c", "b <-> c"], src="request.items[1]")],
        flows=[M.RequestFlow(what="1: A to C", path=["a", "b", "c"], steps=(1, 2), src="request.flows[0]"),
               M.RequestFlow(what="one step", path=["a", "b"], steps=(1, 1), src="request.flows[1]")],
        src="request")


def test_medium_alone_is_a_request():
    r = L.load(spec({"medium": "both"})).request
    assert (r.medium, r.items, r.flows) == ("both", [], [])


def test_an_id_the_spec_does_not_have_is_not_a_spec_error():
    s = L.load(spec({"items": [{"what": "a firewall", "has": ["fw", "a -- fw", "nat.*"]}],
                     "flows": [{"what": "to the firewall", "path": ["a", "fw"], "steps": [1, 1]}]}))
    found, line = layout_story.request_check(s)
    assert found == [
        "REQUEST MISSING request.items[0] \"a firewall\": 'fw' is not in the spec; 'nat.*' is not in the spec",
        "REQUEST FLOW request.flows[0] \"to the firewall\": 'fw' is not in the spec"]
    assert line == "request: 0/1 items drawn; flows 0/1 follow their paths; flow 1: a → fw, step 1"


@pytest.mark.parametrize("request_, want", [
    ("document", ["request: expected a mapping {medium, items, flows}, got 'document'"]),
    ({}, ["request: give medium, items or flows (or drop the request)"]),
    ({"medium": None}, ["request: give medium, items or flows (or drop the request)"]),
    ({"medium": None, "items": [], "flows": []}, ["request: give medium, items or flows (or drop the request)"]),
    ({"flows": [{"what": "f", "path": ["a", "*", "c"], "steps": 1}]},
     ["request.flows[0]: path: expected a list of two or more spec ids the flow passes, in order "
      "(ids only: a `*` pattern goes in items[].has), got ['a', '*', 'c']"]),
    ({"medium": "pptx"}, ["request: medium: expected document | slide | both, got 'pptx'"]),
    ({"medium": "slide", "item": []},
     ["request: unknown key 'item' (did you mean 'items'?) (known: medium, items, flows)"]),
    ({"items": {"what": "x"}}, ["request: items: expected a list of {what, has} mappings, got {'what': 'x'}"]),
    ({"flows": "a b"}, ["request: flows: expected a list of {what, path, steps} mappings, got 'a b'"]),
    ({"items": ["a -- b"]}, ["request.items[0]: expected a mapping {what, has}, got 'a -- b'"]),
    ({"items": [{"has": "a"}]},
     ["request.items[0]: what: required, the request's words for this entry, got None"]),
    ({"items": [{"what": "x"}]},
     ['request.items[0]: has: expected a spec id, a line "a -- b" or a list of them, got None']),
    ({"items": [{"what": "x", "has": ["a", "a => b", 3]}]},
     ['request.items[0]: has: expected a spec id (nat, nat.*) or a line "a OP b" with OP one of '
      "<..> <-> ..> -> -- .., got 'a => b'",
      'request.items[0]: has: expected a spec id (nat, nat.*) or a line "a OP b" with OP one of '
      "<..> <-> ..> -> -- .., got 3"]),
    ({"flows": [{"what": "f", "path": ["a"], "steps": [1, 2]}]},
     ["request.flows[0]: path: expected a list of two or more spec ids the flow passes, in order "
      "(ids only: a `*` pattern goes in items[].has), got ['a']"]),
    ({"flows": [{"what": "f", "path": ["a", "b"], "steps": [2, 1]}]},
     ["request.flows[0]: steps: expected [first, last] badge numbers of the flow (1 ≤ first ≤ last), "
      "got [2, 1]"]),
    ({"flows": [{"what": "f", "path": "a b", "step": 1}]},
     ["request.flows[0]: unknown key 'step' (did you mean 'steps'?) (known: what, path, steps)",
      "request.flows[0]: path: expected a list of two or more spec ids the flow passes, in order "
      "(ids only: a `*` pattern goes in items[].has), got 'a b'",
      "request.flows[0]: steps: expected [first, last] badge numbers of the flow (1 ≤ first ≤ last), got None"]),
])
def test_a_wrong_form_is_a_spec_problem(request_, want):
    assert problems(request_) == want


# ---- the key never changes a drawing

REQUESTS = {
    "gwlb": {"medium": "document",
             "items": [{"what": "something the drawing does not have", "has": ["nope", "nope -- nada"]}],
             "flows": [{"what": "a path it does not have", "path": ["nope", "nada"], "steps": [1, 99]}]},
    "nfw": {"medium": "slide", "items": [{"what": "a pattern", "has": "*"}]},
    "tgw": {"medium": "both"},
}


@pytest.mark.parametrize("name", sorted(REQUESTS))
def test_the_draft_is_the_same_bytes_with_the_key(name, capsys):
    data = L._read(ROOT / f"docs/examples/specs/{name}-reference-architecture.layout.yaml")[0]
    with tempfile.TemporaryDirectory() as tmp:
        drafts = []
        for sub, d in (("plain", data), ("keyed", dict(data, request=REQUESTS[name]))):
            (Path(tmp) / sub).mkdir()
            path = Path(tmp) / sub / f"{name}.layout.json"          # the same name: a draft names its spec
            path.write_text(json.dumps(d), encoding="utf-8")
            layout.main([str(path), "-o", str(path.with_suffix(".svg"))])
            drafts.append(path.with_suffix(".svg").read_bytes().replace(str(path).encode(), b"SPEC"))
        capsys.readouterr()
        assert drafts[0] == drafts[1]
