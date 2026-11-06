#!/usr/bin/env python3
# patch_foreman_typeset_rotate.py rev1 - 2026-11-06 14:17 PST
# FOREMAN rev11: typeset's niche rotates. rev7 took the first word file by name, so a second file (western.txt) would have switched every
#   night's typeset run away from christmas. Now the night goes to the word-file niche whose newest typeset batch is oldest (a niche
#   never briefed comes first; ties by name), so the niches take turns.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "agents" / "foreman.py"
if "foreman-rev11-2026-11-06.py" in F.read_text():
    print("foreman.py already has rev11; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv
EDITS = [
    ("foreman-rev10-2026-11-06.py\n", "foreman-rev11-2026-11-06.py\n"),
    ("rev10 2026-11-06 PST — approved designs held", "rev11 2026-11-06 PST — typeset's niche rotates: the word-file niche whose newest typeset batch is oldest gets the night.\nrev10 2026-11-06 PST — approved designs held"),
    ('''def typeset_niche():
    """rev7: the niche typeset works tonight: the first with a word file, or "" when there is none."""
    files = sorted((ROOT / "seeds" / "typeset").glob("*.txt"))
    return files[0].stem if files else ""
''', '''def typeset_niche():
    """rev11: the niche typeset works tonight: of the niches with a word file, the one whose newest typeset batch is oldest (never
    briefed first, then by name), so they take turns. "" when there is no word file."""
    niches = sorted(p.stem for p in (ROOT / "seeds" / "typeset").glob("*.txt"))
    if not niches: return ""
    last = {}
    for f in sorted((ROOT / "out" / "typeset").glob("*/specs.json")):
        try:
            for d in json.loads(f.read_text()).get("designs", []):
                if d.get("niche") in niches: last[d["niche"]] = f.parent.name
        except Exception:
            continue
    return min(niches, key=lambda n: (last.get(n, ""), n))
'''),
    ("PDT by FOREMAN rev10_", "PDT by FOREMAN rev11_"),
]
src = F.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1: sys.exit(f"foreman.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/foreman.py", "b/foreman.py")); sys.exit(0)
bak = ROOT / "out" / f"foreman.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-typeset-rotate"
shutil.copy2(F, bak); print(f"backup {bak}")
try:
    F.write_text(out); py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy2(bak, F); sys.exit(f"FAILED, restored from backup: {e}")
print("foreman.py rev11 applied; compiles")
