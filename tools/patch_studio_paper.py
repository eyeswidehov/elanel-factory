#!/usr/bin/env python3
# patch_studio_paper.py rev1 - 2026-11-06 11:52 PST
# STUDIO rev10 (Hov 2026-11-06: "Yes, use it in STUDIO"). The image model draws on cream paper with grain, not on pure white. The old
#   background removal cleared only pixels within 28 (sum of channel differences) of each corner's color, so the grain stayed behind as
#   light specks, and on some designs as large white clouds that would print on a dark shirt. Measured on 24 approved designs: dust on
#   0.54% of the canvas, and 3 of the 6 most affected carried big clouds.
#   New `remove_paper`: the paper color is the median of the edge ring; every pixel within PAPER_TOL (largest channel difference) of it
#   AND connected to the edge is cleared; paper-colored specks a few pixels across are cleared; ink is never dropped. A render whose
#   edge is not one even color (a full-bleed picture) keeps the old method. With PAPER_TOL 24 dust falls to 0.12%.
#   Known cost: a white outline or light streak that touches the background is cleared with it (a crayon design lost its white
#   sticker border; brush lettering lost thin cream streaks). PAPER_TOL 16 keeps those but left paper patches on 2 of the 6.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
STUDIO = ROOT / "agents" / "studio.py"
if "studio-rev10-2026-11-06.py" in STUDIO.read_text():
    print("studio.py already has rev10; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ("studio-rev9-2026-11-06.py\n", "studio-rev10-2026-11-06.py\n"),
    ("rev9 2026-11-06 PST — a design made by TYPESET",
     "rev10 2026-11-06 PST — background removal that takes the paper grain with it (`remove_paper`). The renders sit on cream paper with grain;\n"
     "  the corner flood fill left the grain as light specks, on some designs as white clouds that would print on a dark shirt. Now the paper\n"
     "  color is measured on the edge ring and everything within PAPER_TOL of it that is connected to the edge is cleared, plus paper-colored\n"
     "  specks. A render with an uneven edge keeps the old method. Known cost: a white outline or light streak touching the background goes too.\n"
     "rev9 2026-11-06 PST — a design made by TYPESET"),
    ("BG_TOL = 28 ", "PAPER_TOL = 24           # rev10: largest channel difference from the paper color that still counts as paper (16 keeps more light art, leaves some paper)\n"
                     "PAPER_EDGE_MAX = 25      # rev10: an edge ring less even than this is not paper (a full-bleed picture): the old method is used\n"
                     "BG_TOL = 28 "),
    ('''def trim(rgba: Image.Image, pad=24) -> Image.Image:
''', '''def remove_paper(img: Image.Image, tol=None, speck=5) -> Image.Image:
    """rev10: the render with its paper made transparent. The paper color is the median of the 12 px edge ring; a pixel is paper when it
    is within `tol` of that color (largest channel difference) and connected to the edge through such pixels. Paper-colored specks a
    few pixels across go too; ink never does. Enclosed light areas (a cream fill inside a letter) stay. Falls back to remove_background
    when the edge is not one even color."""
    import numpy as np
    from PIL import ImageFilter
    tol = PAPER_TOL if tol is None else tol
    a = np.asarray(img.convert("RGB")).astype(int); h, w = a.shape[:2]
    ring = np.concatenate([a[:12].reshape(-1, 3), a[-12:].reshape(-1, 3), a[:, :12].reshape(-1, 3), a[:, -12:].reshape(-1, 3)])
    paper = np.median(ring, axis=0)
    if np.percentile(np.abs(ring - paper).max(-1), 90) > PAPER_EDGE_MAX:
        return remove_background(img)
    dist = np.abs(a - paper).max(-1)
    cand = Image.fromarray(np.where(dist <= tol, 255, 0).astype("uint8"), "L").copy()
    for seed in [(x, y) for x in range(0, w, 48) for y in (0, h - 1)] + [(x, y) for y in range(0, h, 48) for x in (0, w - 1)]:
        if cand.getpixel(seed) == 255:
            ImageDraw.floodfill(cand, seed, 128)
    alpha = np.where(np.array(cand) == 128, 0, 255).astype("uint8")
    kept = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.MedianFilter(speck)))
    alpha[(kept == 0) & (dist <= 110)] = 0                             # specks that are paper-like; ink is never dropped
    alpha = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.7)))
    return Image.fromarray(np.dstack([a.astype("uint8"), alpha]), "RGBA")


def trim(rgba: Image.Image, pad=24) -> Image.Image:
'''),
    ('''    rgba = trim(remove_background(img))
''', '''    rgba = trim(remove_paper(img))                                   # rev10
'''),
]

src = STUDIO.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"studio.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/studio.py", "b/studio.py"))
    sys.exit(0)
bak = ROOT / "out" / f"studio.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-paper"
shutil.copy2(STUDIO, bak); print(f"backup {bak}")
try:
    STUDIO.write_text(out); py_compile.compile(str(STUDIO), doraise=True)
except Exception as e:
    shutil.copy2(bak, STUDIO)
    sys.exit(f"FAILED, restored from backup: {e}")
print("studio.py rev10 applied; compiles")
