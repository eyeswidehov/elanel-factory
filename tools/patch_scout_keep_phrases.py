#!/usr/bin/env python3
# patch_scout_keep_phrases.py rev1 - 2026-11-03 PST
# SCOUT rev7: a re-merge keeps a concept's card `phrases`. KEEP_ON_MERGE didn't list them, so the next SCOUT run would have erased them,
#   and a later fix re-brief would fall back to the first 24 lines of the niche bank.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "scout.py"
src = PY.read_text()
if "scout-rev7-2026-11-03.py" in src:
    print("scout.py already has rev7; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''scout-rev6-2026-11-02.py\n''', '''scout-rev7-2026-11-03.py\n'''),
    ('''rev6 2026-11-02 23:15 PST — classify_products''',
     '''rev7 2026-11-03 PST — a merge keeps a concept's card `phrases`.
rev6 2026-11-02 23:15 PST — classify_products'''),
    ('''KEEP_ON_MERGE = ("concept_id", "status", "reasons", "note", "decided_at", "warden", "niche")''',
     '''KEEP_ON_MERGE = ("concept_id", "status", "reasons", "note", "decided_at", "warden", "niche", "phrases")'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "scout.py", "scout.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"scout.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev7"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/scout.py to rev7; backup {b.relative_to(ROOT)}")
