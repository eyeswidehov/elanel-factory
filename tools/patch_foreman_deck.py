#!/usr/bin/env python3
# patch_foreman_deck.py rev1 - 2026-11-08 PST
# FOREMAN rev18 (Hov 2026-11-08: "Yes, add it"): the nightly cycle runs `mockdeck deck` after `mockup card`, for approved designs that have no deck yet. It replaces `mockup pair`,
# because a deck for a streetwear pair already includes the front and back cutout views. CPU only; before SCRIBE and HERALD, so a new draft gets its mock-ups the first time.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
F = ROOT / "agents" / "foreman.py"
MARK = "foreman-rev18-2026-11-08.py"
EDITS = [
    ("foreman-rev17-2026-11-07.py\n", MARK + "\n"),
    ("rev17 2026-11-07 PST — `tools/backup.py run --auto`",
     "rev18 2026-11-08 PST — `mockdeck deck` (a listing's mock-up set) after `mockup card`; it replaces `mockup pair`. `tools/patch_foreman_deck.py`.\nrev17 2026-11-07 PST — `tools/backup.py run --auto`"),
    ('''        cy.agent("mockup", "pair")                                            # rev15: front + back crewneck mock-ups for streetwear pairs (CPU)''',
     '''        cy.agent("mockdeck", "deck")                                          # rev18: mock-up sets for approved designs without one (CPU; replaces `mockup pair`, rev15)'''),
    ("PDT by FOREMAN rev17_", "PDT by FOREMAN rev18_"),
]
src = F.read_text()
if MARK in src:
    print(f"foreman.py already patched ({MARK}); skipped"); sys.exit(0)
out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"foreman.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/foreman.py", "b/foreman.py")); sys.exit(0)
bak = ROOT / "out" / f"foreman.py.bak-{STAMP}-pre-deck"
shutil.copy2(F, bak); print(f"backup {bak}")
try:
    F.write_text(out); py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy2(bak, F); sys.exit(f"foreman.py FAILED, restored from backup: {e}")
print(f"foreman.py: patched ({MARK}); compiles")
