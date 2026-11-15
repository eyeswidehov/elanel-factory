#!/usr/bin/env python3
# tools/patch_typeset_warp.py rev1 - 2026-11-12 PST: TYPESET rev4u, the `warp` layout step (agents/textwarp.py). Anchor-checked, idempotent.
import py_compile, sys
from pathlib import Path
F = Path(__file__).resolve().parent.parent / "agents" / "typeset.py"
s = F.read_text()
if "rev4u" in s: print("already patched"); sys.exit(0)
EDITS = [
 ('typeset-rev4r-2026-11-11.py\n',
  'typeset-rev4r-2026-11-11.py\nrev4u 2026-11-12 PST — the `warp` layout step (Hov: "Is there no way to create a feature that is able to alter text like the attached image"; "Yes, build it in"):\n  one word stretched to fill a shape (wedge, perspective, arch, valley, bulge, squeeze, flag, rise), still vector, with an optional filled block behind it (agents/textwarp.py).\n'),
 ('              "rows", "paragraph", "ellipse")                            # rev4, rev4b',
  '              "rows", "paragraph", "ellipse", "warp")                    # rev4, rev4b, rev4u'),
 ('elif st["kind"] in ("text", "text_rows", "arc", "rows", "paragraph") and st.get("face") not in FACES',
  'elif st["kind"] in ("text", "text_rows", "arc", "rows", "paragraph", "warp") and st.get("face") not in FACES'),
 ('''        else:
            raise ValueError(f"layout {lay['name']}: unknown step kind {k!r}")''',
  '''        elif k == "warp":                                                # rev4u: one word stretched to fill a shape, letters still vector
            import textwarp
            t = words_of(d, st); x0, x1, y0, y1 = E(st["x0"]), E(st["x1"]), E(st["top"]), E(st["bottom"])
            shp, amt, flip = st.get("shape", "wedge"), st.get("amount", 0.6), bool(st.get("flip"))
            if st.get("block"):
                b = st["block"]; p.append(textwarp.block_svg(x0, x1, y0, y1, shp, amt, flip, E(b.get("pad", 0)), color(b.get("fill", "paper"))))
            p.append(textwarp.warp_svg(face(st["face"]), t, x0, x1, y0, y1, shp, amt, flip, st.get("spacing", 0.0), color(st["fill"])))
            expose(st.get("id"), top=y0, bottom=y1, left=x0, right=x1, w=x1 - x0, h=y1 - y0)
        else:
            raise ValueError(f"layout {lay['name']}: unknown step kind {k!r}")'''),
]
for a, b in EDITS:
    if s.count(a) != 1: sys.exit(f"anchor not found once: {a[:60]!r}")
    s = s.replace(a, b)
F.write_text(s); py_compile.compile(str(F), doraise=True); print("patched", F)
