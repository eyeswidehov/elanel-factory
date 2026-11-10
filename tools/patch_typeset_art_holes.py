#!/usr/bin/env python3
# patch_typeset_art_holes-rev1-2026-11-09.py
# Created 2026-11-09 20:05 PST (Hov: the cream in the wreath's centre, between the sled's runners and inside the cocoa cup's handle
# "get's printed as well and just looks terrible"). TYPESET rev4j: every full-color picture, not only chrome, has its ENCLOSED paper cleared.
# The rule, measured on the 5 retro hero pictures: paper = median of the render's 12 px edge ring; a patch within 24 (largest channel
# difference) of it that the edge flood can't reach is a hole when it covers more than 0.25% of the canvas (handle 1.42%, sled gaps
# 0.26-0.84%, wreath centre 6.55%); a patch over 0.05% that touches such a hole goes too (the part of the wreath centre a ribbon cuts off).
# Smaller patches stay: marshmallow tops and glass highlights measured 0.10-0.16%. Each hole then takes its soft rim (within 40).
# Edited by hand after this patch the same evening (backups out/typeset.py.bak-*-holes-guard and -holes-ring): a patch counts as a hole only when
# it is ringed by the drawing's outline (ring brightness under 165; holes measured 41-128), its mean difference from the paper is at most 16,
# and it does not touch the cleared outside. A glossy slipper highlight (ring 197) and a doodle sticker border (217, touching) stay.
# So this file's B1 is the first version; the live function is in agents/typeset.py. Re-running prints "already patched".
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "agents" / "typeset.py"
s = F.read_text()
if "def clear_holes(" in s:
    print("already patched"); sys.exit(0)
A1 = '''_art = {}
def art(name, palette):'''
B1 = '''def clear_holes(src, rgba, big=0.0025, near_big=0.0005, tol=24, rim=40):
    """rev4j: paper the edge flood can't reach (a cup handle's hole, between sled runners, a wreath's centre) is background too."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    A = np.asarray(src.convert("RGB")).astype(int)
    ring = np.concatenate([A[:12].reshape(-1, 3), A[-12:].reshape(-1, 3), A[:, :12].reshape(-1, 3), A[:, -12:].reshape(-1, 3)])
    paper = np.median(ring, 0); a = np.asarray(rgba).copy(); diff = np.abs(a[..., :3].astype(int) - paper).max(-1); solid = a[..., 3] > 0
    near = (diff <= tol) & solid; lab, n = ndimage.label(near)
    if not n: return rgba, 0
    sizes = ndimage.sum(near, lab, range(1, n + 1)); N = near.size
    holes = np.isin(lab, [i + 1 for i, sz in enumerate(sizes) if sz > big * N])
    if not holes.any(): return rgba, 0
    grown = ndimage.binary_dilation(holes, iterations=6)
    mid = [i + 1 for i, sz in enumerate(sizes) if near_big * N < sz <= big * N and grown[lab == i + 1].any()]
    holes |= np.isin(lab, mid)
    soft = (diff <= rim) & solid; sl, _ = ndimage.label(soft)
    keep = np.unique(sl[holes]); keep = keep[keep > 0]
    holes |= np.isin(sl, keep) & ndimage.binary_dilation(holes, iterations=4)
    a[holes, 3] = 0
    return Image.fromarray(a, "RGBA"), int(holes.sum())


_art = {}
def art(name, palette):'''
A2 = '''        rgba = studio.trim(studio.remove_background(Image.open(f), tol=40), pad=6)
        if palette.startswith("chrome/"):'''
B2 = '''        rgba = studio.remove_background(Image.open(f), tol=40)
        if not palette.startswith("chrome/"):                            # rev4j: enclosed paper is background (Hov 2026-11-09)
            rgba, _ = clear_holes(Image.open(f), rgba)
        rgba = studio.trim(rgba, pad=6)
        if palette.startswith("chrome/"):'''
for a in (A1, A2):
    if s.count(a) != 1:
        sys.exit(f"anchor found {s.count(a)} times, nothing changed: {a[:60]!r}")
bak = ROOT / "out" / f"typeset.py.bak-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}-patch-art-holes"
shutil.copy2(F, bak)
s = s.replace(A1, B1, 1).replace(A2, B2, 1)
F.write_text(s)
try:
    py_compile.compile(str(F), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy2(bak, F); sys.exit(f"compile failed, restored: {e}")
print(f"patched; backup {bak}")
