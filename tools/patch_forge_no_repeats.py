#!/usr/bin/env python3
# patch_forge_no_repeats.py rev1 - 2026-11-03 PST
# FORGE rev17: a brief may not repeat a phrase across variants when there are enough phrases to go round. The prompt only asked ("where
#   possible"): 3 of 15 re-briefs on 2026-11-03 repeated one, dog mom svg three times. It now fails validation, so the model retries once.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "forge.py"
src = PY.read_text()
if "forge-rev17-2026-11-03.py" in src:
    print("forge.py already has rev17; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''forge-rev16-2026-11-03.py\n''', '''forge-rev17-2026-11-03.py\n'''),
    ('''rev16 2026-11-03 PST — brief and render take''',
     '''rev17 2026-11-03 PST — a repeated phrase across variants fails validation when there are enough phrases to go round.
rev16 2026-11-03 PST — brief and render take'''),
    ('''            return f"variant {v.name} has text '{t}' but no text is allowed; set lines: []."
    return ""\n''',
     '''            return f"variant {v.name} has text '{t}' but no text is allowed; set lines: []."
    texts = [_norm(" ".join(v.lines)) for v in variants if " ".join(v.lines).strip()]   # rev17
    dupes = sorted({t for t in texts if texts.count(t) > 1})
    if dupes and (not opts or len(allowed) >= len(texts)):
        return f"phrase repeated across variants: {dupes}. Use a different phrase for each variant."
    return ""\n'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "forge.py", "forge.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"forge.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev17"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/forge.py to rev17; backup {b.relative_to(ROOT)}")
