#!/usr/bin/env python3
# patch_herald_lists.py rev1 - 2026-11-03 PST
# HERALD rev11: tags and materials go to Etsy as one comma-separated value.
#   httpx turns a list in data= into repeated form fields (tags=a&tags=b) and Etsy keeps only the last one. Read back from
#   Etsy 2026-11-03: draft 4607231394 had 1 of 13 tags and 1 of 4 materials, both the last value sent. Etsy's spec describes
#   tags as "A comma-separated list of tag strings". Neither field's allowed characters include a comma.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "herald.py"
src = PY.read_text()
if "herald-rev11-2026-11-03.py" in src:
    print("herald.py already has rev11; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''herald-rev10-2026-11-02.py\n''', '''herald-rev11-2026-11-03.py\n'''),
    ('''rev10 2026-11-02 23:25 PST — BENCH's decision''',
     '''rev11 2026-11-03 PST — tags and materials are sent as one comma-separated value. As a list, httpx repeats the form field and
  Etsy keeps only the last value (read back 2026-11-03: draft 4607231394 had 1 of 13 tags, 1 of 4 materials).
rev10 2026-11-02 23:25 PST — BENCH's decision'''),
    ('''        "tags": L["tags"][:13],\n''', '''        "tags": ",".join(L["tags"][:13]),\n'''),
    ('''        "materials": L["materials"][:13],\n''', '''        "materials": ",".join(L["materials"][:13]),\n'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "herald.py", "herald.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"herald.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev11"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/herald.py to rev11; backup {b.relative_to(ROOT)}")
