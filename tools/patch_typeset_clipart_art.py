#!/usr/bin/env python3
# patch_typeset_clipart_art-rev1-2026-11-10.py (Hov 2026-11-10: "Yes, do both": an Outlaw Western bundle from the edgy art pictures)
# typeset rev4m: `clipart --art <style>/<palette>[,..] --theme <name>` makes ONE clip art bundle from pictures in the art library
# (out/art/<style>/<palette>/*.png, *.rejected.png left out), each cut out the way art() does and kept only if art() finds a clean single object.
# Anchor-checked, idempotent; py_compile afterwards; restore the out/ backup on failure.
import py_compile, sys
from pathlib import Path
F = Path(__file__).resolve().parent.parent / "agents" / "typeset.py"
s = F.read_text()
if "rev4m" in s: print("already patched"); sys.exit(0)
R = [
 ("typeset-rev4k-2026-11-10.py\n",
  "typeset-rev4m-2026-11-10.py\n"
  "rev4m 2026-11-10 PST — `clipart --art style/palette[,..] --theme NAME`: one clip art bundle from art-library pictures (Hov: Outlaw Western bundle).\n"
  "rev4l 2026-11-10 04:55 PST — `cut` counts layouts that make no cut files as skipped, not failed.\n"),
 ("def clipart_piece(name):\n",
  "def art_piece(f):\n"
  "    \"\"\"rev4m: an art-library picture cut out at its own size (background, enclosed paper, trim); None unless art() finds a clean single object.\"\"\"\n"
  "    import studio\n"
  "    from PIL import Image\n"
  "    pal = str(f.parent.relative_to(ART_DIR))\n"
  "    if not art(f.stem, pal): return None\n"
  "    rgba = studio.remove_background(Image.open(f), tol=40)\n"
  "    if not pal.startswith(\"chrome/\"): rgba, _ = clear_holes(Image.open(f), rgba)\n"
  "    return studio.trim(rgba, pad=6)\n\n\n"
  "def clipart_piece(name):\n"),
 ("    groups = clipart_groups(args.niche); plan = {}\n",
  "    groups = clipart_groups(args.niche); plan = {}\n"
  "    if args.art:                                                             # rev4m: pictures from the art library, one bundle named by --theme\n"
  "        if not args.theme: sys.exit(\"--art needs --theme (the bundle's name)\")\n"
  "        groups = {}; fs = sorted(x for d in args.art.split(\",\") if d for x in (ART_DIR / d).glob(\"*.png\") if not x.name.endswith(\".rejected.png\"))\n"
  "        ps = [(f.stem.replace(\"-\", \" \"), p) for f in fs if f.stem not in skip for p in [art_piece(f)] if p is not None]\n"
  "        log(f\"  {args.theme}: {len(ps)} of {len(fs)} pictures usable\")\n"
  "        if len(ps) >= args.min: plan[args.theme] = ps\n"
  "        else: log(f\"  {args.theme}: under {args.min}: no bundle\")\n"),
 ("        zname = (f\"mega-clip-art-{n}-png\" if args.mega else f\"{slug(args.niche)}-{slug(th)}-clip-art-{n}-png\"); packs, cur, size = [], [], 0\n",
  "        zname = (f\"mega-clip-art-{n}-png\" if args.mega else f\"{slug(th)}-clip-art-{n}-png\" if args.art and args.niche in th else f\"{slug(args.niche)}-{slug(th)}-clip-art-{n}-png\"); packs, cur, size = [], [], 0\n"),
 ("col = PALETTES[\"classic\"] if args.niche == \"christmas\" else PALETTES[\"gingerbread\"];",
  "col = {\"pop\": \"#1C1A19\", \"paper\": \"#EFE6D2\"} if args.art else PALETTES[\"classic\"] if args.niche == \"christmas\" else PALETTES[\"gingerbread\"];"),
 ("\"by\": \"typeset: clip art from the icon library\"",
  "\"by\": \"typeset: clip art from the art library\" if args.art else \"typeset: clip art from the icon library\""),
 ("ca.add_argument(\"--also\", default=\"\", help=\"with --mega: other niches, comma separated\")",
  "ca.add_argument(\"--also\", default=\"\", help=\"with --mega: other niches, comma separated\"); ca.add_argument(\"--art\", default=\"\", help=\"rev4m: art-library folders style/palette, comma separated; needs --theme\")"),
]
for a, b in R:
    if s.count(a) != 1: sys.exit(f"anchor not found once: {a[:70]!r}")
    s = s.replace(a, b)
F.write_text(s); py_compile.compile(str(F), doraise=True); print("patched, compiles")
