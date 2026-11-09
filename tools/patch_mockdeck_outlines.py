#!/usr/bin/env python3
# patch_mockdeck_outlines.py rev1 - 2026-11-08 PST
# MOCKDECK rev3 (Hov 2026-11-08: listing 4611472168, Merry Cowboy, had no mock-ups: "Yes, fix and add"). The readability check took thin
# light outlines around small icons for words on bare shirt and failed every light shirt, so Merry Cowboy and Chief Elf got 0 photos.
# An ink is now an outline, and not a word, when under `outline_free_max` of it lies near bare shirt and clear of any other ink.
# Measured 2026-11-08 on the 6 designs whose verdict could change: outlines 0.00-0.08, words 0.55 and up. 4,088 design and color pairs
# were compared before this was written; a plain "near another ink" discount also passed Saddle Up on dark shirts, so words keep the old measure.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
F = ROOT / "agents" / "mockdeck.py"; Y = ROOT / "config" / "factory.yaml"
MARK = "outline_free_max"

OLD = '''    idx = np.asarray(q)[0]; pal = np.array(q.getpalette()[:3 * n]).reshape(-1, 3); ns = near_shirt[solid]
    return [(tuple(int(x) for x in pal[i]), float((idx == i).mean()), float(ns[idx == i].mean())) for i in np.unique(idx) if (idx == i).mean() >= 0.01]
'''
NEW = '''    idx = np.asarray(q)[0]; pal = np.array(q.getpalette()[:3 * n]).reshape(-1, 3); ns = near_shirt[solid]
    label = np.full(solid.shape, -1, dtype=np.int16); label[solid] = idx; found = np.unique(idx); out = []
    for i in found:
        if (idx == i).mean() < 0.01: continue
        far = [j for j in found if j != i and np.abs(pal[j].astype(int) - pal[i].astype(int)).sum() > 60]     # shades of one ink are not another ink
        near_other = np.asarray(Image.fromarray((np.isin(label, far) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7))) > 0
        free = float((near_shirt & ~near_other)[label == i].mean())                                           # rev3: almost none free = an outline on an icon, not a word
        out.append((tuple(int(x) for x in pal[i]), float((idx == i).mean()), 0.0 if free < cfg()["outline_free_max"] else float(ns[idx == i].mean())))
    return out
'''
YOLD = "  on_shirt_min_contrast: 2.6"
YNEW = ("  outline_free_max: 0.25            # rev1f: under this share of an ink clear of bare-shirt-and-other-ink contact = an icon outline, not a word (measured: outlines 0.00-0.08, words 0.55+)\n"
        "  on_shirt_min_contrast: 2.6")

src, ysrc = F.read_text(), Y.read_text()
if MARK in src and MARK in ysrc:
    print("already patched; skipped"); sys.exit(0)
if src.count(OLD) != 1: sys.exit(f"mockdeck.py: anchor found {src.count(OLD)} times")
if ysrc.count(YOLD) != 1: sys.exit(f"factory.yaml: anchor found {ysrc.count(YOLD)} times")
out, yout = src.replace(OLD, NEW), ysrc.replace(YOLD, YNEW)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/mockdeck.py", "b/mockdeck.py"))
    sys.stdout.writelines(difflib.unified_diff(ysrc.splitlines(True), yout.splitlines(True), "a/factory.yaml", "b/factory.yaml")); sys.exit(0)
b1, b2 = ROOT / "out" / f"mockdeck.py.bak-{STAMP}-pre-outlines", ROOT / "out" / f"factory.yaml.bak-{STAMP}-pre-outlines"
shutil.copy2(F, b1); shutil.copy2(Y, b2); print(f"backup {b1}\nbackup {b2}")
try:
    F.write_text(out); Y.write_text(yout); py_compile.compile(str(F), doraise=True)
    import yaml; assert yaml.safe_load(Y.read_text())["mockups"]["outline_free_max"] == 0.25
except Exception as e:
    shutil.copy2(b1, F); shutil.copy2(b2, Y); sys.exit(f"FAILED, restored from backup: {e}")
print("mockdeck.py and factory.yaml patched; compile and parse OK")
