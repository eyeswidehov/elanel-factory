#!/usr/bin/env python3
# patch_forge_strict.py rev1 - 2026-11-03 PST
# FORGE rev18 + selfcheck rev3 (Hov 2026-11-03: "Strict lists only"). A '#@styles strict' line in seeds/<niche>.txt limits that niche to its
#   prefer list, in every slot, wildcard included. Without the line nothing changes.
#   Briefs already waiting were picked before the list: render holds any with a style off the list, and brief re-does them while none of it is rendered.
#   A re-brief keeps a concept's fix briefs. `--concept` or `--all` still skips the gate. selfcheck fails a strict list under 4 known styles.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FORGE, CHECK = ROOT / "agents" / "forge.py", ROOT / "agents" / "selfcheck.py"
if "forge-rev18-2026-11-03.py" in FORGE.read_text():
    print("forge.py already has rev18; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

FORGE_EDITS = [
    ('''forge-rev17-2026-11-03.py\n''', '''forge-rev18-2026-11-03.py\n'''),
    ('''rev17 2026-11-03 PST — a repeated phrase''',
     '''rev18 2026-11-03 PST — '#@styles strict' in a seed file limits the niche to its prefer list in every slot, wildcard included. Waiting briefs with a
  style off the list are held at render and re-briefed if none of them has rendered.
rev17 2026-11-03 PST — a repeated phrase'''),
    ('''def pick_styles(c, rng=None):\n''',
     '''def strict_styles(niche: str) -> set:
    """The only styles a niche may use when its seed file has a '#@styles strict' line: its prefer list. Empty = not strict. rev18"""
    f = ROOT / "seeds" / f"{niche}.txt"
    if not f.exists() or not re.search(r"(?mi)^\\s*#\\s*@styles\\s+strict\\s*$", f.read_text()):
        return set()
    prefer, avoid = niche_style_prefs(niche)
    return prefer - avoid


def strict_stale(briefs) -> set:
    """Concepts whose waiting brief has a style off the strict list and none of it rendered: brief re-does these. rev18"""
    rendered = {v.get("brief_at") for d in read_json(QUEUE / "03-designs.json", {"designs": []})["designs"] for v in d.get("variants", [])}
    stale = set()
    for b in briefs:
        strict = strict_styles(b.get("niche", "default"))
        if strict and b.get("status") == "ready" and b.get("kind") != "fix" and b.get("briefed_at") not in rendered \\
                and {v.get("style_id") for v in b.get("variants", [])} - strict:
            stale.add(b["concept_id"])
    return stale


def pick_styles(c, rng=None):\n'''),
    ('''    picks, used = {}, set()\n    for slot in ("typographic", "illustrative", "emblem", "wildcard"):\n''',
     '''    strict = strict_styles(c.get("niche", "default"))                  # rev18: every slot, wildcard included
    if strict:
        listed = [s for s in styles if s["id"] in strict]
        fits = [s for s in listed if fin in s.get("finish", [])]
        pool = (fits if len(fits) >= 4 else listed) or pool              # too few for this finish: the list wins over the finish tag
    picks, used = {}, set()\n    for slot in ("typographic", "illustrative", "emblem", "wildcard"):\n'''),
    ('''    return "" if active_niche(niche) else f"inactive niche {niche}"\n''',
     '''    if not active_niche(niche): return f"inactive niche {niche}"
    strict = strict_styles(niche)                                        # rev18: a brief picked before the list
    return "style outside strict list" if strict and {v.get("style_id") for v in c.get("variants", [])} - strict else ""\n'''),
    ('''    if not args.redo:\n        todo = [c for c in todo if c["concept_id"] not in done]\n''',
     '''    if not args.redo:
        stale = strict_stale(briefs["briefs"])                           # rev18
        if stale: log(f"  {len(stale)} waiting brief(s) use a style off their strict list: re-briefing")
        todo = [c for c in todo if c["concept_id"] not in done or c["concept_id"] in stale]\n'''),
    ('''            bf["briefs"] = [x for x in bf["briefs"] if x["concept_id"] != cid] + [rec]\n''',
     '''            bf["briefs"] = [x for x in bf["briefs"] if x["concept_id"] != cid or x.get("kind") == "fix"] + [rec]   # rev18: fix briefs stay\n'''),
    ('''                print(f"{f.stem:14} prefer {len(p):2}  avoid {len(a):2}" + (''',
     '''                print(f"{f.stem:14} prefer {len(p):2}  avoid {len(a):2}" + ("  STRICT" if strict_styles(f.stem) else "") + ('''),
]
CHECK_EDITS = [
    ('''selfcheck-rev2-2026-11-03.py\n''', '''selfcheck-rev3-2026-11-03.py\n'''),
    ('''rev2 2026-11-03 PST — note unrendered''',
     '''rev3 2026-11-03 PST — a strict style list needs at least 4 known styles; a concept gets 4 different ones.
rev2 2026-11-03 PST — note unrendered'''),
    ('''    bad = {}\n    for f in sorted((ROOT / "seeds").glob("*.txt")):\n        prefer, avoid = forge.niche_style_prefs(f.stem)\n        if (prefer | avoid) - ids:\n            bad[f.stem] = sorted((prefer | avoid) - ids)\n''',
     '''    bad = {}\n    for f in sorted((ROOT / "seeds").glob("*.txt")):\n        prefer, avoid = forge.niche_style_prefs(f.stem)\n        if (prefer | avoid) - ids:\n            bad[f.stem] = sorted((prefer | avoid) - ids)\n        strict = forge.strict_styles(f.stem)\n        if strict and len(strict & ids) < 4:\n            bad[f.stem] = f"strict list has {len(strict & ids)} known styles, needs 4"\n'''),
]
def apply(path, edits):
    src = path.read_text(); out = src
    for old, new in edits:
        if out.count(old) != 1:
            print(f"{path.name}: anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
        out = out.replace(old, new)
    return src, out

fs, fo = apply(FORGE, FORGE_EDITS)
cs, co = apply(CHECK, CHECK_EDITS)
if DRY:
    for name, s, o in (("forge.py", fs, fo), ("selfcheck.py", cs, co)):
        sys.stdout.writelines(difflib.unified_diff(s.splitlines(True), o.splitlines(True), name, name, n=0))
    print("\ndry run: nothing written"); sys.exit(0)

stamp = time.strftime('%Y-%m-%d-%H%M%S')
bf, bc = ROOT / "out" / f"forge.py.bak-{stamp}-pre-rev18", ROOT / "out" / f"selfcheck.py.bak-{stamp}-pre-rev3"
shutil.copy2(FORGE, bf); shutil.copy2(CHECK, bc)
FORGE.write_text(fo); CHECK.write_text(co)
try:
    py_compile.compile(str(FORGE), doraise=True); py_compile.compile(str(CHECK), doraise=True)
except Exception as e:
    shutil.copy2(bf, FORGE); shutil.copy2(bc, CHECK)
    print(f"compile failed, restored: {e}"); sys.exit(1)
print(f"patched forge.py to rev18 and selfcheck.py to rev3; backups {bf.relative_to(ROOT)}, {bc.relative_to(ROOT)}")
