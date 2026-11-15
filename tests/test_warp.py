#!/usr/bin/env python3
# tests/test_warp.py rev1 - 2026-11-12 PST. TYPESET rev4u `warp` step and agents/textwarp.py. Run: .venv/bin/python tests/test_warp.py
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import typeset, textwarp
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
f = typeset.face("metal")
pts = lambda svg: [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+),(-?[\d.]+)", svg)]
for shp in textwarp.SHAPES:
    svg = textwarp.warp_svg(f, "ANGEL", 100, 1100, 200, 600, shp, 0.8)
    P = pts(svg); xs, ys = [p[0] for p in P], [p[1] for p in P]
    check(f"{shp}: stays inside its box", min(xs) >= 99.9 and max(xs) <= 1100.1 and min(ys) >= 199.9 and max(ys) <= 600.1, (min(xs), max(xs), min(ys), max(ys)))
    check(f"{shp}: fills the width", min(xs) < 100.5 and max(xs) > 1099.5)
# wedge: letters at the left are short, at the right full height
svg = textwarp.warp_svg(f, "ANGEL", 0, 1000, 0, 1000, "wedge", 0.8); P = pts(svg)
left = [y for x, y in P if x < 100]; right = [y for x, y in P if x > 650]   # E and L: the L foot alone reaches the far right
check("wedge: left letters short, right ones full height", min(left) > 700 and min(right) < 150, (min(left), min(right)))
_, _ = textwarp.edges("wedge", 0.8, flip=True)
t, b = textwarp.edges("wedge", 0.8, flip=True); check("flip mirrors the wedge", t(0) == 0 and abs(t(1) - 0.8) < 1e-9)
try: textwarp.edges("spiral"); check("unknown shape refused", False)
except ValueError: check("unknown shape refused", True)
check("a block is a closed filled polygon", textwarp.block_svg(0, 100, 0, 50, "wedge", 0.95, pad=4, fill="#fff").startswith("<polygon"))
# through a layout: the step draws, exposes its box, and a bad face is caught by the layout check
lay = {"name": "t", "brief": "x", "sells_as": "x", "words": "parts", "pictures": "icons", "height": "1000",
       "steps": [{"kind": "warp", "id": "w", "text": "part2", "case": "upper", "face": "metal", "fill": "ink", "x0": 100, "x1": "W - 100", "top": 300, "bottom": 900,
                  "shape": "wedge", "amount": 0.85, "block": {"fill": "paper", "pad": 30}}]}
check("layout with a warp step passes the check", typeset.layout_errs(lay) == [], typeset.layout_errs(lay))
body = typeset.draw(lay, {"part2": "Grace"}, typeset.PALETTES["gingerbread"])
body = body[0] if isinstance(body, tuple) else body
check("draw gives the block and the word", body.count("<polygon") == 1 and body.count("<path") == 1)
bad = {**lay, "steps": [{**lay["steps"][0], "face": "nope"}]}
check("unknown face caught", any("unknown face" in e for e in typeset.layout_errs(bad)))
check("every existing layout still passes", all(typeset.layout_errs(l) == [] for l in typeset.LAYOUTS.values()))
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
