#!/usr/bin/env python3
# patch_forge_text_rank.py rev1 - 2026-11-01 13:15 PST
# FORGE rev13: phrase ranking ignores words every concept in the niche shares.
#   text_options sorts the niche bank by words shared with the keyword and keeps 24. In a niche where every keyword and
#   many phrases contain the same word ("christmas", "80s", "bride"), that word lifts every phrase containing it, so
#   12 of 24 slots went to "... Christmas" lines and the specific ones (Most Likely To ..., Dear Santa ...) never showed.
#   Now a keyword word is ignored for ranking if it is in the niche name or in >= 20% of the bank's phrases.
#   Measured 2026-11-01 (niche_check): 'christmas teacher shirt' -> Teacher of Little Elves first; '80s mom shirt' ->
#   80s Mom, Rad Mom first; 'last rodeo svg' -> Last Rodeo, One Last Rodeo first.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "forge.py"
src = PY.read_text()
if "rev13: ignore words the whole niche shares" in src:
    print("forge.py already has rev13 phrase ranking; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''forge-rev12-2026-11-01.py\n''', '''forge-rev13-2026-11-01.py\n'''),
    ('''rev12 2026-11-01 10:40 PST — per-niche style taste''',
     '''rev13 2026-11-01 13:15 PST — phrase ranking ignores keyword words the whole niche shares (in the niche name, or in >= 20% of
  the bank), so "christmas" / "80s" / "bride" no longer push every phrase containing them into the 24 the model sees.
rev12 2026-11-01 10:40 PST — per-niche style taste'''),
    ('''            kw = _norm(c.get("keyword", "")); kwset = set(kw.split())
            # prefer phrases sharing a word with the keyword, then the rest; cap what the model sees
            bank.sort(key=lambda p: -len(kwset & set(_norm(p).split())))''',
     '''            kw = _norm(c.get("keyword", "")); kwset = set(kw.split())
            # rev13: ignore words the whole niche shares (niche name, or in >= 20% of the bank); they rank nothing
            words = [set(_norm(p).split()) for p in bank]
            shared = set(_norm(niche.replace("-", " ")).split()) | {w for w in kwset if sum(w in ws for ws in words) >= len(bank) / 5}
            kwset -= shared
            # prefer phrases sharing a word with the keyword, then the rest; cap what the model sees
            bank.sort(key=lambda p: -len(kwset & set(_norm(p).split())))'''),
]
for old, _ in EDITS:
    if src.count(old) != 1:
        print(f"anchor found {src.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
out = src
for o, n in EDITS: out = out.replace(o, n)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "forge.py", "forge.py (rev13)"))
    print("\ndry run: nothing written"); sys.exit(0)
bak = ROOT / "out" / f"forge.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre13"; shutil.copy(PY, bak); PY.write_text(out)
try: py_compile.compile(str(PY), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy(bak, PY); print("compile failed, restored:", e); sys.exit(1)
print(f"forge.py rev13: phrase ranking (backup {bak.name}). Check: python3 tools/niche_check.py christmas --keyword 'christmas teacher shirt'")
