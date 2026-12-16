#!/usr/bin/env python3
"""Container borders that touch or run close along a shared stretch, per draft SVG.

    python3 tests/box_gap.py DRAFT.svg ... [--limit PX] [--pairs]

For each draft: the pairs of container borders (check_layout.container_rects) that are
parallel, share a stretch and are closer than --limit (default 8), by
check_layout.close_borders: a box and one inside it are left out. Prints one row per draft
(pairs under the limit, the smallest distance), with --pairs each pair, then the
distribution of the distances under 40px over all drafts in 4px bins.
"""
import argparse
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_layout as CL  # noqa: E402

FAR = 40.0


def name(root, owner, r):
    return owner.get(id(r[4])) or f"rect({r[0]:g},{r[1]:g} {r[2]:g}×{r[3]:g})"


def measure(path, limit):
    root = ET.parse(path).getroot()
    rects = CL.container_rects(root)
    owner = CL.group_owners(root)
    pairs = CL.close_borders(rects, max(FAR, limit))     # the 40px cut is the histogram's only
    rows = [(name(root, owner, a), name(root, owner, b), axis, d, run) for a, b, axis, d, run in pairs]
    return [r for r in rows if r[3] < limit], [r[3] for r in rows]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("drafts", nargs="+", type=Path)
    ap.add_argument("--limit", type=float, default=8.0)
    ap.add_argument("--pairs", action="store_true", help="list each pair under the limit")
    a = ap.parse_args(argv)
    hist, total = Counter(), 0
    for path in a.drafts:
        close, dists = measure(path, a.limit)
        total += len(close)
        hist.update(int(d // 4) * 4 for d in dists if d < FAR)
        print(f"{len(close):3d}  {min((r[3] for r in close), default=float('nan')):6.1f}  {path}")
        if a.pairs:
            for x, y, axis, d, run in close:
                print(f"       {x} | {y}: {'vertical' if axis == 'x' else 'horizontal'} borders {d:g}px apart "
                      f"along {run:g}px")
    print(f"\n{total} pairs under {a.limit:g}px in {len(a.drafts)} drafts")
    print("distance (px)  pairs")
    for lo in range(0, int(FAR), 4):
        print(f"  {lo:2d}–{lo + 4:<2d}       {hist.get(lo, 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
