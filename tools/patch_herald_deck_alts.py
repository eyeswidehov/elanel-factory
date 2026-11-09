#!/usr/bin/env python3
# patch_herald_deck_alts.py rev1 - 2026-11-08 PST
# HERALD rev27 (Hov 2026-11-08: "Yes, connect them"): a design's mock-up deck (agents/mockdeck.py) goes on its listing after the preview card. The alt text comes from the
# deck's own record (`files.mockup_alts`), because the old wording ("front and back, black crewneck") is wrong for the new photos. Nothing else about photos changes.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
F = ROOT / "agents" / "herald.py"
MARK = "herald-rev27-2026-11-08.py"
src = F.read_text()
if MARK in src:
    print(f"herald.py already patched ({MARK}); skipped"); sys.exit(0)
import re
m = re.search(r"herald-rev26-[0-9-]+\.py\n", src)
if not m: sys.exit("rev marker not found")
EDITS = [
    (m.group(0), MARK + "\n"),
    ("rev26 2026-11-08 PST — a framed set", "rev27 2026-11-08 PST — mock-up decks (MOCKDECK): alt text from files.mockup_alts. `tools/patch_herald_deck_alts.py`.\nrev26 2026-11-08 PST — a framed set"),
    ('''    for rel in files.get("mockups") or []:                                   # rev24: front + back on the black and the sand crewneck
        if (OUT / rel).exists():
            shots.append((f"mock-up, front and back, {'black' if 'black' in Path(rel).name else 'sand'} crewneck", OUT / rel))''',
     '''    alts = files.get("mockup_alts") or []                                    # rev27: a deck names its own photos
    for i, rel in enumerate(files.get("mockups") or []):                     # rev24: front + back on the black and the sand crewneck
        if (OUT / rel).exists():
            shots.append((alts[i] if i < len(alts) else f"mock-up, front and back, {'black' if 'black' in Path(rel).name else 'sand'} crewneck", OUT / rel))'''),
    ('''k not in ("dark_check", "card", "mockups")}''', '''k not in ("dark_check", "card", "mockups", "mockup_alts", "deck_at")}'''),
    ('''                files["mockups"] = cards[L["variant_id"]]["mockups"]''', '''                files["mockups"] = cards[L["variant_id"]]["mockups"]; files["mockup_alts"] = cards[L["variant_id"]].get("mockup_alts") or []   # rev27'''),
    ('''if k in ("card", "mockups")}}''', '''if k in ("card", "mockups", "mockup_alts")}}'''),
]
out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"herald.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/herald.py", "b/herald.py")); sys.exit(0)
bak = ROOT / "out" / f"herald.py.bak-{STAMP}-pre-deck-alts"
shutil.copy2(F, bak); print(f"backup {bak}")
try:
    F.write_text(out); py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy2(bak, F); sys.exit(f"herald.py FAILED, restored from backup: {e}")
print(f"herald.py: patched ({MARK}); compiles")
