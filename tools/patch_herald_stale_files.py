#!/usr/bin/env python3
# patch_herald_stale_files.py rev1 - 2026-11-06 12:29 PST
# HERALD rev19. Found 2026-11-06 while remaking 18 designs' files: HERALD uploads the file paths saved on the listing when SCRIBE wrote
#   its copy, not the card's current ones. STUDIO names some files by their width, so a remake can leave the old file in the folder
#   under its old name, and the listing would still upload it, and its copy would state the old sizes, while the dark-background check
#   read the new file. Now publish compares the listing's saved files with the card's: when they differ the listing is held until
#   SCRIBE rewrites it (`scribe.py --redo --variant <id>`). The dark-background check then speaks about the file that is uploaded.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
HERALD = ROOT / "agents" / "herald.py"
if "herald-rev19-2026-11-06.py" in HERALD.read_text():
    print("herald.py already has rev19; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ("herald-rev18-2026-11-06.py\n", "herald-rev19-2026-11-06.py\n"),
    ("rev18 2026-11-06 PST — the dark-background check",
     "rev19 2026-11-06 PST — publish holds a listing whose saved files differ from the card's (the files were remade after SCRIBE wrote the copy):\n"
     "  HERALD uploads the listing's saved paths, and a remake can leave an old file behind under its old name. `scribe.py --redo --variant` clears it.\n"
     "rev18 2026-11-06 PST — the dark-background check"),
    (r'''    dark = {}
    for l in todo:
        why = dark_reason(cards.get(l["variant_id"]) or l["files"])
''', r'''    dark = {}; remade = set()
    same = lambda f: {k: v for k, v in (f or {}).items() if k != "dark_check"}
    for l in todo:
        if cards.get(l["variant_id"]) and same(cards[l["variant_id"]]) != same(l["files"]):   # rev19: the copy was written for other files
            remade.add(l["variant_id"])
            print(f"  {l['variant_id']}\n    HELD: the design's files were remade after this copy was written. Rewrite it: scribe.py --redo --variant {l['variant_id']}")
            continue
        why = dark_reason(cards.get(l["variant_id"]) or l["files"])
'''),
    (r'''    todo = [l for l in todo if l["variant_id"] not in dark]
''', r'''    todo = [l for l in todo if l["variant_id"] not in dark and l["variant_id"] not in remade]
'''),
    ('''{len(dark)} held by the dark-background check (approve designs''', '''{len(dark)} held by the dark-background check, {len(remade)} held for new copy (approve designs'''),
    ('''{len(dark)} held (white on dark), {failed} failed.''', '''{len(dark)} held (white on dark), {len(remade)} held (files newer than the copy), {failed} failed.'''),
]

src = HERALD.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"herald.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/herald.py", "b/herald.py"))
    sys.exit(0)
bak = ROOT / "out" / f"herald.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-stale-files"
shutil.copy2(HERALD, bak); print(f"backup {bak}")
try:
    HERALD.write_text(out); py_compile.compile(str(HERALD), doraise=True)
except Exception as e:
    shutil.copy2(bak, HERALD)
    sys.exit(f"FAILED, restored from backup: {e}")
print("herald.py rev19 applied; compiles")
