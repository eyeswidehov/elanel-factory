#!/usr/bin/env python3
# patch_herald_physical.py rev1 - 2026-11-03 PST
# HERALD rev13: physical listings are held out of publish. Until now they only stopped when a setting happened to be missing:
#   the skip tested the shipping profile, and a later failure came from ETSY_TAXONOMY_PHYSICAL. Filling those in would have let them through.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "herald.py"
src = PY.read_text()
if "herald-rev13-2026-11-03.py" in src:
    print("herald.py already has rev13; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''herald-rev12-2026-11-03.py\n''', '''herald-rev13-2026-11-03.py\n'''),
    ('''rev12 2026-11-03 PST — Etsy attributes''',
     '''rev13 2026-11-03 PST — publish holds every listing that isn't digital, whatever the physical settings say. Lift this when the physical line starts.
rev12 2026-11-03 PST — Etsy attributes'''),
    ('''            if not L.get("digital", True) and not (env_read().get("ETSY_SHIPPING_PROFILE_US") and env_read().get("ETSY_READINESS_STATE_ID")):
                print(f"  {L['variant_id']}\\n    SKIP physical listing: run herald.py setup-physical first"); skipped += 1; continue\n''',
     '''            if L.get("digital") is not True:
                print(f"  {L['variant_id']}\\n    SKIP physical listing: digital only until the physical line starts"); skipped += 1; continue\n'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "herald.py", "herald.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"herald.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev13"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/herald.py to rev13; backup {b.relative_to(ROOT)}")
