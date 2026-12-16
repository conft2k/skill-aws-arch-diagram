"""tests/whitespace.py: the empty-space measure (evaluation tool, v1.4.0)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import layout_spec  # noqa: E402
import whitespace  # noqa: E402


def grid(w, h, free):
    occ = [[True] * w for _ in range(h)]
    for x0, y0, x1, y1 in free:
        for y in range(y0, y1):
            for x in range(x0, x1):
                occ[y][x] = False
    return occ


def test_a_node_sized_hole_counts_when_a_flatter_one_is_larger():
    # cells of 4px: a 300 × 40 strip (75 × 10) and, apart from it, a 100 × 80 hole (25 × 20)
    occ = grid(120, 60, [(0, 0, 75, 10), (90, 30, 115, 50)])
    best, fits = whitespace._largest_empty(occ, 120, 60, (25, 20))
    assert best[3:] == (75, 10) and fits
    best, fits = whitespace._largest_empty(grid(120, 60, [(0, 0, 75, 10), (90, 30, 114, 50)]), 120, 60, (25, 20))
    assert not fits


def test_a_boxs_own_pads_are_its_pad_ring():
    spec = layout_spec.load({
        "name": "t", "mode": "document", "cols": ["c1"], "rows": ["r1"],
        "groups": [{"id": "cloud", "type": "cloud"},
                   {"id": "wide", "type": "vpc", "label": "VPC", "in": "cloud", "pad_left": 120},
                   {"id": "tight", "type": "private", "label": "Subnet", "in": "wide", "pad": 0}],
        "nodes": [{"id": "a", "icon": "service/Amazon-EC2", "label": "A", "in": "tight", "at": ["c1", "r1"]}],
        "edges": []})
    assert whitespace._pads(spec, "wide")[0] == 120 and whitespace._pads(spec, "wide")[2] == spec.const.pad
    assert whitespace._pads(spec, "tight") == (0, 0, 0, 0)
    assert whitespace._pads(spec, "cloud") == (spec.const.pad,) * 4
