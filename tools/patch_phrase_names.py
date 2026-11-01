#!/usr/bin/env python3
# patch_phrase_names.py rev1 - 2026-11-01 09:00 PST
# Phrase banks are named <niche>-phrases.txt so they can't be confused with seed files (<niche>.txt).
#   forge.py (rev10)        : reads seeds/phrases/<niche>-phrases.txt (falls back to the old <niche>.txt name)
#   tools/phrase_miner.py   : writes seeds/phrases/<niche>-phrases.txt
#   existing seeds/phrases/<niche>.txt files are renamed (never overwritten if the new name already exists)
# Anchors must occur exactly once; backups to out/; idempotent.
import sys, shutil, time, py_compile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
stamp = time.strftime("%Y-%m-%d-%H%M")

def patch(path, edits, marker):
    s = path.read_text()
    if marker in s:
        print(f"{path.name}: already patched"); return
    for old, _ in edits:
        if s.count(old) != 1:
            print(f"{path.name}: anchor found {s.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    bak = ROOT / "out" / f"{path.name}.bak-{stamp}-prenames"; shutil.copy(path, bak)
    for old, new in edits: s = s.replace(old, new)
    path.write_text(s)
    try: py_compile.compile(str(path), doraise=True)
    except py_compile.PyCompileError as e:
        shutil.copy(bak, path); print(f"{path.name}: compile failed, restored: {e}"); sys.exit(1)
    print(f"{path.name}: patched (backup {bak.name})")

patch(ROOT / "agents" / "forge.py", [
    ('''    f = _PHRASES_DIR / f"{c.get('niche', 'default')}.txt"
    if f.exists():''',
     '''    niche = c.get('niche', 'default')                          # phrase banks: <niche>-phrases.txt (old <niche>.txt still read)
    f = next((p for p in (_PHRASES_DIR / f"{niche}-phrases.txt", _PHRASES_DIR / f"{niche}.txt") if p.exists()), _PHRASES_DIR / f"{niche}-phrases.txt")
    if f.exists():'''),
], marker="-phrases.txt")

patch(ROOT / "tools" / "phrase_miner.py", [
    ('''        f = outdir / f"{niche}.txt"''',
     '''        f = outdir / f"{niche}-phrases.txt"
        old = outdir / f"{niche}.txt"
        if old.exists() and not f.exists(): old.rename(f)'''),
    ('''            hov_part = [f"# seeds/phrases/{niche}.txt — FORGE text bank''',
     '''            hov_part = [f"# seeds/phrases/{niche}-phrases.txt — FORGE text bank'''),
], marker="-phrases.txt")

pd = ROOT / "seeds" / "phrases"
if pd.exists():
    for p in sorted(pd.glob("*.txt")):
        if p.name.endswith("-phrases.txt"): continue
        new = pd / f"{p.stem}-phrases.txt"
        if new.exists(): print(f"  kept {p.name}: {new.name} already exists"); continue
        p.rename(new); print(f"  renamed {p.name} -> {new.name}")
print("phrase banks now:", sorted(x.name for x in pd.glob("*.txt")) if pd.exists() else "none")
