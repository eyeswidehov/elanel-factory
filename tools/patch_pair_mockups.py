#!/usr/bin/env python3
# patch_pair_mockups.py rev1 - 2026-11-07 02:40 PST
# The front + back crewneck mock-ups (MOCKUP rev3 `pair`, on Hov's four cutouts) go into listings (Hov 2026-11-07: "Yes, build them"):
#   HERALD rev24: the design card's `files.mockups` are listing photos 2 and 3 (after the preview card); like the card they are taken from the
#                 design card, so listings written before the mock-ups existed get them too, and they never count as a remake.
#   FOREMAN rev15: `mockup pair` runs after `mockup card` (CPU).
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diffs and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
A = ROOT / "agents"

EDITS = {
 A / "herald.py": ("herald-rev24-2026-11-07.py", [
    ("herald-rev23-2026-11-07.py\n", "herald-rev24-2026-11-07.py\n"),
    ("rev23 2026-11-07 PST — streetwear pairs", "rev24 2026-11-07 PST — the front + back crewneck mock-ups (files.mockups, MOCKUP rev3) are photos 2 and 3, taken from the design card.\n"
     "rev23 2026-11-07 PST — streetwear pairs"),
    ('''        shots.append(("preview card", OUT / files["card"]))''',
     '''        shots.append(("preview card", OUT / files["card"]))
    for rel in files.get("mockups") or []:                                   # rev24: front + back on the black and the sand crewneck
        if (OUT / rel).exists():
            shots.append((f"mock-up, front and back, {'black' if 'black' in Path(rel).name else 'sand'} crewneck", OUT / rel))'''),
    ('''    same = lambda f: {k: v for k, v in (f or {}).items() if k not in ("dark_check", "card")}   # rev22: a card is not a remake''',
     '''    same = lambda f: {k: v for k, v in (f or {}).items() if k not in ("dark_check", "card", "mockups")}   # rev22: a card is not a remake; rev24: nor a mock-up'''),
    ('''            if (cards.get(L["variant_id"]) or {}).get("card"):                 # rev22: the card lives on the design card
                files["card"] = cards[L["variant_id"]]["card"]''',
     '''            if (cards.get(L["variant_id"]) or {}).get("card"):                 # rev22: the card lives on the design card
                files["card"] = cards[L["variant_id"]]["card"]
            if (cards.get(L["variant_id"]) or {}).get("mockups"):              # rev24: so do the mock-ups
                files["mockups"] = cards[L["variant_id"]]["mockups"]'''),
 ]),
 A / "foreman.py": ("foreman-rev15-2026-11-07.py", [
    ("foreman-rev14-2026-11-06.py\n", "foreman-rev15-2026-11-07.py\n"),
    ("rev14 2026-11-06 PST — `mockup card`", "rev15 2026-11-07 PST — `mockup pair` (front + back crewneck mock-ups for streetwear pairs) runs after `mockup card`.\n"
     "rev14 2026-11-06 PST — `mockup card`"),
    ('''        cy.agent("mockup", "card")                                            # rev14: preview cards for approved designs without one (CPU)''',
     '''        cy.agent("mockup", "card")                                            # rev14: preview cards for approved designs without one (CPU)
        cy.agent("mockup", "pair")                                            # rev15: front + back crewneck mock-ups for streetwear pairs (CPU)'''),
 ]),
}

for path, (marker, edits) in EDITS.items():
    src = path.read_text()
    if marker in src:
        print(f"{path.name}: already patched ({marker}); skipped"); continue
    out = src
    for old, new in edits:
        n = out.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times, expected 1:\n{old[:200]}")
        out = out.replace(old, new)
    if DRY:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{path.name}", f"b/{path.name}")); continue
    bak = ROOT / "out" / f"{path.name}.bak-{STAMP}-pre-pair-mockups"
    shutil.copy2(path, bak); print(f"backup {bak}")
    try:
        path.write_text(out); py_compile.compile(str(path), doraise=True)
    except Exception as e:
        shutil.copy2(bak, path); sys.exit(f"{path.name} FAILED, restored from backup: {e}")
    print(f"{path.name}: patched ({marker}); compiles")
