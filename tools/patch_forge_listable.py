#!/usr/bin/env python3
# patch_forge_listable.py rev1 - 2026-11-03 PST
# FORGE rev16: brief and render take only what can become an Etsy listing today: digital, not a pack, in an active niche
#   (seeds/<niche>.txt and seeds/phrases/<niche>-phrases.txt both exist; Hov 2026-11-03). Render also needs the concept still approved.
#   Read 2026-11-03: of 68 unrendered ready briefs, 30 pass (120 variants); render took the first N in file order.
#   --concept or --all is Hov's choice and skips the gate. Fix requests are Hov's asks and aren't touched.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "forge.py"
src = PY.read_text()
if "forge-rev16-2026-11-03.py" in src:
    print("forge.py already has rev16; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''forge-rev15-2026-11-01.py\n''', '''forge-rev16-2026-11-03.py\n'''),
    ('''rev15 2026-11-01 22:10 PST — brief max_tokens''',
     '''rev16 2026-11-03 PST — brief and render take only what can list today: digital, not a pack, active niche (seed file + phrases file);
  render also needs the concept still approved. --concept or --all skips the gate; fix requests aren't touched.
rev15 2026-11-01 22:10 PST — brief max_tokens'''),
    ('''def pack_size(c) -> int:\n''',
     '''def active_niche(niche) -> bool:
    """Hov 2026-11-03: a niche is active when it has a seed file and a phrases file. rev16"""
    return (ROOT / "seeds" / f"{niche}.txt").exists() and (ROOT / "seeds" / "phrases" / f"{niche}-phrases.txt").exists()

def not_listable(c, status=None) -> str:
    """Why this concept or brief can't become a listing today; "" if it can. status: the concept's status, when the caller has it. rev16"""
    if status is not None and status not in ("approved", "hov_star"): return f"concept {status or 'missing'}"
    if c.get("digital") is not True: return "physical"
    if is_pack(c): return "pack"
    niche = c.get("niche", "default")
    return "" if active_niche(niche) else f"inactive niche {niche}"

def pack_size(c) -> int:\n'''),
    ('''    if args.limit:\n        todo = todo[: args.limit]\n    if getattr(args, "concept", ""):''',
     '''    if not (getattr(args, "concept", "") or getattr(args, "all", False)):     # rev16
        held = {}
        for c in todo:
            why = not_listable(c)
            if why: held[why] = held.get(why, 0) + 1
        todo = [c for c in todo if not not_listable(c)]
        if held: log(f"  held back, can't list yet: {held}")
    if args.limit:\n        todo = todo[: args.limit]\n    if getattr(args, "concept", ""):'''),
    ('''    todo = []\n    for b in briefs:\n''',
     '''    todo = []
    held = {}
    gated = not (args.concept or args.all)                                    # rev16
    cstatus = {c["concept_id"]: c.get("status") or "" for c in read_json(QUEUE / "01-concepts.json", {"queue": []})["queue"]}
    for b in briefs:\n'''),
    ('''        if missing:\n            todo.append((b, missing))\n''',
     '''        if missing:
            why = not_listable(b, cstatus.get(b["concept_id"], "")) if gated else ""
            if why:
                held[why] = held.get(why, 0) + 1
                continue
            todo.append((b, missing))\n'''),
    ('''    if args.limit:\n        todo = todo[: args.limit]\n    seeds_for = ''',
     '''    if held: log(f"  held back, can't list yet: {held}")
    if args.limit:\n        todo = todo[: args.limit]\n    seeds_for = '''),
    ('''b.add_argument("--statuses", default="approved,hov_star")\n''',
     '''b.add_argument("--statuses", default="approved,hov_star")
    b.add_argument("--all", action="store_true", help="include physical, packs and inactive niches")\n'''),
    ('''    r = sub.add_parser("render"); r.add_argument("--limit", type=int, default=0)\n''',
     '''    r = sub.add_parser("render"); r.add_argument("--limit", type=int, default=0)
    r.add_argument("--all", action="store_true", help="include physical, packs, inactive niches and unapproved concepts")\n'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "forge.py", "forge.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"forge.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev16"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/forge.py to rev16; backup {b.relative_to(ROOT)}")
