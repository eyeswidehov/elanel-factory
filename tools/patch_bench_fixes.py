#!/usr/bin/env python3
# patch_bench_fixes.py rev1 - 2026-11-02 23:15 PST
# Three fixes from the 2026-11-02 BENCH and .env read:
#   SCOUT rev6: classify_products checks digital before not_mine. A digital file for a mug or porch sign is Hov's product;
#     BENCH hid 'christmas porch sign svg', 'fall porch sign svg' and 'christmas mug wrap png' as NOT MINE.
#   BENCH v2.12: Floor's log tail takes the newest log by time, not the last by name (warden-* always won). Floor counts
#     04-files.json and 07-published.json, which showed 0; published records have a state, not a status.
#   HERALD rev9: a missing category raises instead of sys.exit, so the first physical listing without one is recorded as
#     failed and the run continues. SystemExit went past the per-listing `except Exception` and stopped the run.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing;
# every file must compile, or all of them are restored.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv

PATCHES = {
"agents/scout.py": ("scout-rev6-2026-11-02.py", [
    ('''scout-rev4-2026-10-24.py\n''', '''scout-rev6-2026-11-02.py\n'''),
    ('''rev4: TWO SCORES, because''',
     '''rev6 2026-11-02 23:15 PST — classify_products checks digital before not_mine: a digital file for a mug or porch sign is
  sellable; only the physical object is not Hov's. Those keywords were hidden in BENCH as NOT MINE.
rev4: TWO SCORES, because'''),
    ('''    ["not_mine"] when a not_mine word matches; ["unclassified"] when nothing matches;''',
     '''    Digital keywords get the digital products. Otherwise ["not_mine"] when a not_mine word matches; ["unclassified"] when nothing matches;'''),
    ('''    if hit(classes.get("not_mine", [])):
        return ["not_mine"]
    if digital:
        return [p for p, v in products.items() if v.get("digital")] or ["unclassified"]
''',
     '''    if digital:                                            # rev6: before not_mine; the file is the product, not the object
        return [p for p, v in products.items() if v.get("digital")] or ["unclassified"]
    if hit(classes.get("not_mine", [])):
        return ["not_mine"]
'''),
]),
"bench/app.py": ("BENCH v2.12", [
    ('''bench/app.py — BENCH v2.9 (rev9, 2026-10-24 05:30 PDT) — concept reasons''',
     '''bench/app.py — BENCH v2.12 (2026-11-02 23:15 PST) — Floor: log tail is the newest log by time; 04-files and 07-published are counted. v2.9 (rev9, 2026-10-24 05:30 PDT) — concept reasons'''),
    ('''        items = data.get("queue") or data.get("items") or data.get("listings") or data.get("briefs") or []
''',
     '''        items = data.get("queue") or data.get("items") or data.get("listings") or data.get("briefs") or data.get("files") or data.get("published") or []
'''),
    ('''            counts[it.get("status", "?")] = counts.get(it.get("status", "?"), 0) + 1
''',
     '''            st = it.get("status") or it.get("state") or "?"   # v2.12: published records carry a state
            counts[st] = counts.get(st, 0) + 1
'''),
    ('''    logs = sorted((ROOT / "out").glob("*.log"))
''',
     '''    logs = sorted((ROOT / "out").glob("*.log"), key=lambda p: p.stat().st_mtime)   # v2.12: by time; by name warden-* always won
'''),
]),
"agents/herald.py": ("herald-rev9-2026-11-02.py", [
    ('''herald-rev8-2026-10-24.py\n''', '''herald-rev9-2026-11-02.py\n'''),
    ('''rev8 2026-10-24 11:00 PDT — Etsy (live 400)''',
     '''rev9 2026-11-02 23:15 PST — a missing category raises RuntimeError instead of sys.exit, so the rev4 rule holds: one listing
  failing is recorded and the run continues. SystemExit went past `except Exception` and the first physical listing without a
  category stopped the run. `publish` still refuses before any draft when ETSY_TAXONOMY_DIGITAL is missing.
rev8 2026-10-24 11:00 PDT — Etsy (live 400)'''),
    ('''        sys.exit(f"{key} is not set in .env. Find it:''', '''        raise RuntimeError(f"{key} is not set in .env. Find it:'''),
    ('''    taxonomy_id_for(True)   # fail early, before any draft is created
''',
     '''    try:
        taxonomy_id_for(True)   # fail early, before any draft is created
    except RuntimeError as err:
        sys.exit(str(err))
'''),
]),
}

stamp = time.strftime("%Y-%m-%d-%H%M%S")
work = []
for rel, (marker, edits) in PATCHES.items():
    p = ROOT / rel
    src = p.read_text()
    if marker in src:
        print(f"{rel}: already patched; nothing to do"); continue
    out = src
    for old, new in edits:
        if out.count(old) != 1:
            print(f"{rel}: anchor found {out.count(old)}x, expected 1 — not patching anything:\n  {old[:120]}"); sys.exit(1)
        out = out.replace(old, new)
    work.append((p, src, out))

if DRY:
    for p, src, out in work:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), str(p), str(p), n=0))
    print("\ndry run: nothing written"); sys.exit(0)

backups = []
for p, src, out in work:
    b = ROOT / "out" / f"{p.name}.bak-{stamp}-pre-bench-fixes"
    shutil.copy2(p, b); backups.append((p, b))
    p.write_text(out)
try:
    for p, _, _ in work:
        py_compile.compile(str(p), doraise=True)
except Exception as e:
    for p, b in backups:
        shutil.copy2(b, p)
    print(f"compile failed, all files restored: {e}"); sys.exit(1)
for p, b in backups:
    print(f"patched {p.relative_to(ROOT)}; backup {b.relative_to(ROOT)}")
