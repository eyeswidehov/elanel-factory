#!/usr/bin/env python3
# patch_png_dpi-rev1-2026-11-08.py
# Created 2026-11-09 00:05 PST (Hov: "Yes, fix DPI"). New print PNGs carry 300 DPI: TYPESET rev4d (agents/pngdpi.py), STUDIO rev12 (Pillow's dpi=).
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TS = datetime.now().strftime("%Y-%m-%d-%H%M%S")
J = {
 "typeset.py": ("import pngdpi", [
   ('typeset-rev4-2026-11-07.py\n', 'typeset-rev4d-2026-11-08.py\n'),
   ('import argparse\nimport ast\n', 'import argparse\nimport ast\nimport pngdpi                         # agents/pngdpi.py (rev4d: every print PNG carries 300 DPI)\n'),
   ('(day / f"{stem}-{name}.png").write_bytes(png)\n', '(day / f"{stem}-{name}.png").write_bytes(pngdpi.stamp(png))\n'),
   ('(day / f"{stem}.png").write_bytes(png)\n', '(day / f"{stem}.png").write_bytes(pngdpi.stamp(png))\n'),
 ]),
 "studio.py": ('rev12 2026-11-08', [
   ('studio-rev11-2026-11-06.py\n', 'studio-rev12-2026-11-08.py\nrev12 2026-11-08 PST — print PNGs carry 300 DPI (Hov: "Yes, fix DPI").\n'),
   ('big.save(dest / f"design-press-{big.width}px.png")', 'big.save(dest / f"design-press-{big.width}px.png", dpi=(300, 300))'),
   ('small.save(dest / f"design-{PRINT_PX}.png")', 'small.save(dest / f"design-{PRINT_PX}.png", dpi=(300, 300))'),
   ('rgba.save(dest / "design-transparent.png")', 'rgba.save(dest / "design-transparent.png", dpi=(300, 300))'),
 ]),
}
for name, (mark, P) in J.items():
    F = ROOT / "agents" / name; s = F.read_text()
    if mark in s: print(name, "already patched"); continue
    for a, _ in P:
        if s.count(a) != 1: sys.exit(f"{name}: anchor found {s.count(a)} times, nothing changed: {a[:60]!r}")
    bak = ROOT / "out" / f"{name}.bak-{TS}-patch-dpi"; shutil.copy2(F, bak)
    for a, b in P: s = s.replace(a, b, 1)
    F.write_text(s)
    try: py_compile.compile(str(F), doraise=True)
    except py_compile.PyCompileError as e: shutil.copy2(bak, F); sys.exit(f"{name}: compile failed, restored: {e}")
    print(name, "patched; backup", bak.name)
