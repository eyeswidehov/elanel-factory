#!/usr/bin/env python3
# patch_herald_one_variant.py rev1 - 2026-11-03 PST
# HERALD rev14: `publish --variant <variant_id>` drafts one chosen listing. `test` only takes the first record in the file, and on
#   2026-11-03 that record was a physical design it skips. Every other check in publish still applies.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "herald.py"
src = PY.read_text()
if "herald-rev14-2026-11-03.py" in src:
    print("herald.py already has rev14; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''herald-rev13-2026-11-03.py\n''', '''herald-rev14-2026-11-03.py\n'''),
    ('''rev13 2026-11-03 PST — publish holds''',
     '''rev14 2026-11-03 PST — publish --variant <variant_id> drafts one chosen listing; every other publish check still applies.
rev13 2026-11-03 PST — publish holds'''),
    ('''def do_publish(limit: int | None):\n''', '''def do_publish(limit: int | None, variant: str | None = None):\n'''),
    ('''    statuses = design_statuses()\n    held = [l for l in todo if statuses''',
     '''    if variant:                                               # rev14
        todo = [l for l in todo if l["variant_id"] == variant]
        if not todo:
            sys.exit(f"{variant}: no ready listing with files that isn't already a complete draft")
    statuses = design_statuses()\n    held = [l for l in todo if statuses'''),
    ('''"publish": lambda: do_publish(None),''',
     '''"publish": lambda: do_publish(None, sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else None),'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "herald.py", "herald.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"herald.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev14"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/herald.py to rev14; backup {b.relative_to(ROOT)}")
