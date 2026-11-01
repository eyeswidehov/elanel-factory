#!/usr/bin/env python3
# patch_forge_niche_styles.py rev2 - 2026-11-01 10:40 PST
# rev2: relabelled FORGE rev11 -> rev12 (forge.py was already rev11: dormant_prestyle, 2026-10-31); adds the rev12 entry to
#       forge.py's header; --dry-run prints the diff and writes nothing.
# FORGE rev12: per-niche style taste from the seed file.
#   seeds/<niche>.txt may contain (comment lines, so SCOUT ignores them):
#     #@styles prefer: id, id, id     -> those styles get a strong boost in the lettering / illustration / emblem slots
#     #@styles avoid:  id, id         -> never used for this niche, wildcard included
#   No directive = behaviour unchanged. Unknown style ids are ignored and listed by `python3 agents/forge.py styles-check`.
# Requires FORGE rev8+ (style bank). Anchors must occur exactly once; backup to out/; idempotent.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "forge.py"
src = PY.read_text()
if "def niche_style_prefs(" in src:
    print("forge.py already has rev12 niche style prefs; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    # header: file name + rev12 entry above rev11
    ('''forge-rev11-2026-10-31.py\n''', '''forge-rev12-2026-11-01.py\n'''),
    ('''rev11 2026-10-31 06:40 PDT — a brief with status "dormant_prestyle"''',
     '''rev12 2026-11-01 10:40 PST — per-niche style taste: '#@styles prefer:' / '#@styles avoid:' comment lines in seeds/<niche>.txt.
  prefer = 8x weight in the themed slots; avoid = removed from the pool (wildcard included). `forge.py styles-check` lists
  the directives per seed file and any unknown style id. Written in the cloud chat as "rev11"; renumbered on install.
rev11 2026-10-31 06:40 PDT — a brief with status "dormant_prestyle"'''),
    ('''def pick_styles(c, rng=None):''',
     '''def niche_style_prefs(niche: str):
    """(prefer:set, avoid:set) from '#@styles prefer:' / '#@styles avoid:' lines in seeds/<niche>.txt. rev12"""
    prefer, avoid = set(), set()
    f = ROOT / "seeds" / f"{niche}.txt"
    if f.exists():
        for line in f.read_text().splitlines():
            m = re.match(r"\\s*#\\s*@styles\\s+(prefer|avoid)\\s*:\\s*(.*)$", line, re.I)
            if m:
                ids = {x.strip() for x in m.group(2).split(",") if x.strip()}
                (prefer if m.group(1).lower() == "prefer" else avoid).update(ids)
    return prefer, avoid


def pick_styles(c, rng=None):'''),
    ('''    def weight(s, themed=True):
        # slots: 5x per theme hit so a wedding concept mostly draws wedding styles; wildcard: pure least-recently-used (the surprise slot)
        return ((1.0 + 4.0 * hits(s)) if themed else 1.0) / (1.0 + usage.get(s["id"], 0))
    pool = [s for s in styles if fin in s.get("finish", [])]''',
     '''    prefer, avoid = niche_style_prefs(c.get("niche", "default"))       # rev12: Hov's taste per niche
    def weight(s, themed=True):
        # slots: 5x per theme hit so a wedding concept mostly draws wedding styles; wildcard: pure least-recently-used (the surprise slot)
        w = ((1.0 + 4.0 * hits(s)) if themed else 1.0) / (1.0 + usage.get(s["id"], 0))
        return w * (8.0 if (themed and s["id"] in prefer) else 1.0)
    pool = [s for s in styles if fin in s.get("finish", []) and s["id"] not in avoid]'''),
    # styles-check subcommand
    ('''    args = ap.parse_args()
    if args.cmd == "brief":''',
     '''    sub.add_parser("styles-check", help="list #@styles directives per seed file and any unknown style ids")
    args = ap.parse_args()
    if args.cmd == "styles-check":
        ids = {s["id"] for s in load_styles()}
        for f in sorted((ROOT / "seeds").glob("*.txt")):
            p, a = niche_style_prefs(f.stem)
            if p or a:
                print(f"{f.stem:14} prefer {len(p):2}  avoid {len(a):2}" + (f"   UNKNOWN: {sorted((p | a) - ids)}" if (p | a) - ids else ""))
        return
    if args.cmd == "brief":'''),
]
for old, _ in EDITS:
    if src.count(old) != 1:
        print(f"anchor found {src.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
out = src
for o, n in EDITS: out = out.replace(o, n)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "forge.py", "forge.py (rev12)"))
    print("\ndry run: nothing written"); sys.exit(0)
bak = ROOT / "out" / f"forge.py.bak-{time.strftime('%Y-%m-%d-%H%M')}-pre12"; shutil.copy(PY, bak); PY.write_text(out)
try: py_compile.compile(str(PY), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy(bak, PY); print("compile failed, restored:", e); sys.exit(1)
print(f"forge.py rev12: niche style prefs (backup {bak.name}). Check directives: python3 agents/forge.py styles-check")
