#!/usr/bin/env python3
# patch_typeset_defringe-rev1-2026-11-10.py (Hov 2026-11-10: "Yes, build it in"): typeset rev4n, `clipart --art ... --defringe` runs agents/defringe.py on every piece.
# Anchor-checked, idempotent; py_compile afterwards; restore the out/ backup on failure.
import py_compile, sys
from pathlib import Path
F = Path(__file__).resolve().parent.parent / "agents" / "typeset.py"
s = F.read_text()
if "rev4n" in s: print("already patched"); sys.exit(0)
R = [
 ("typeset-rev4m-2026-11-10.py\n",
  "typeset-rev4n-2026-11-10.py\n"
  "rev4n 2026-11-10 PST — `clipart --art ... --defringe`: agents/defringe.py takes the paper out of splatter art, so no white outline on dark shirts (Hov).\n"),
 ("def art_piece(f):\n", "def art_piece(f, clean=False):\n"),
 ("    if not pal.startswith(\"chrome/\"): rgba, _ = clear_holes(Image.open(f), rgba)\n    return studio.trim(rgba, pad=6)\n",
  "    if not pal.startswith(\"chrome/\"): rgba, _ = clear_holes(Image.open(f), rgba)\n"
  "    rgba = studio.trim(rgba, pad=6)\n"
  "    if clean:                                                                # rev4n: splatter art only, by choice; see agents/defringe.py\n"
  "        import defringe\n"
  "        rgba = defringe.clean_piece(rgba, Image.open(f), f.parent, f.stem)\n"
  "    return rgba\n"),
 ("for p in [art_piece(f)] if p is not None]\n", "for p in [art_piece(f, args.defringe)] if p is not None]\n"),
 ("    groups = clipart_groups(args.niche); plan = {}\n",
  "    groups = clipart_groups(args.niche); plan = {}\n"
  "    if args.defringe and not args.art: sys.exit(\"--defringe only works with --art\")\n"),
 ("ca.add_argument(\"--art\", default=\"\", help=\"rev4m: art-library folders style/palette, comma separated; needs --theme\")",
  "ca.add_argument(\"--art\", default=\"\", help=\"rev4m: art-library folders style/palette, comma separated; needs --theme\"); ca.add_argument(\"--defringe\", action=\"store_true\", help=\"rev4n: with --art: take the paper out of splatter (agents/defringe.py)\")"),
]
for a, b in R:
    if s.count(a) != 1: sys.exit(f"anchor not found once: {a[:70]!r}")
    s = s.replace(a, b)
F.write_text(s); py_compile.compile(str(F), doraise=True); print("patched, compiles")
