#!/usr/bin/env python3
# patch_forge_render_packs.py rev1 - 2026-10-31 03:10 PDT
# FORGE rev9b, written against the full forge.py (rev8 + rev9 brief side applied):
#   1. render: no --variants given -> render every variant in the brief (pieces included), not just the 4 angle names
#   2. render: packs default to 1 seed per piece; --seeds N still overrides for everything
#   3. text_clause: no punctuation directly after a closing quote (the "Merry," comma) + explicit "no punctuation marks"
# Anchors must occur exactly once; backup to out/; compile check; idempotent.
import sys, shutil, py_compile, time, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "forge.py"
src = PY.read_text()
if "rev9b" in src:
    print("forge.py already has rev9b; nothing to do"); sys.exit(0)

EDITS = [
    # 3. text clause
    ('''        return f'The only text is "{lines[0]}", written once on a single line, spelled exactly.\'''',
     '''        return f'The only text is "{lines[0]}" written once on a single line with no punctuation marks, spelled exactly.\'   # rev9b'''),
    ('''    spelled = "; ".join(f'line {i+1}: "{l}"' for i, l in enumerate(lines))
    return f"The only text is {len(lines)} lines, each word kept whole on its line, written once, spelled exactly: {spelled}."''',
     '''    spelled = " then ".join(f'"{l}" on line {i+1}' for i, l in enumerate(lines))   # rev9b: never punctuation right after a closing quote (the model rendered it: "Merry,")
    return f"The only text is {spelled} and nothing else: each word whole on its line, written once, spelled exactly, with no commas or other punctuation marks."'''),
    # 1. variant filter
    ('''    want_variants = set(args.variants.split(",")) if args.variants else set(VARIANT_NAMES)''',
     '''    want_variants = set(args.variants.split(",")) if args.variants else None   # rev9b: None = every variant in the brief (pack pieces included)
    auto_seeds = args.seeds is None
    if auto_seeds:
        args.seeds = 2                                                           # fixes and 4-angle briefs keep 2 seeds'''),
    ('''        missing = [v for v in b["variants"] if v["name"] in want_variants and (args.reseed or v["name"] not in have)]''',
     '''        missing = [v for v in b["variants"] if (want_variants is None or v["name"] in want_variants) and (args.reseed or v["name"] not in have)]'''),
    # 2. seeds per brief
    ('''    n_imgs = sum(len(m) for _, m in todo) * args.seeds''',
     '''    seeds_for = lambda b: 1 if (auto_seeds and b.get("pack")) else args.seeds   # rev9b: packs render 1 seed per piece unless --seeds given
    n_imgs = sum(len(m) * seeds_for(b) for b, m in todo)'''),
    ('''        for v in missing:
            for k in range(args.seeds):
                log(f"  {b['concept_id']}  {v['name']:<12} seed {k+1}/{args.seeds}  {v['style']}")''',
     '''        nseeds = seeds_for(b)
        for v in missing:
            for k in range(nseeds):
                log(f"  {b['concept_id']}  {v['name']:<12} seed {k+1}/{nseeds}  [{v.get('style_id','')}] {v['style']}")'''),
    ('''    r.add_argument("--seeds", type=int, default=2, help="renders per variant (default 2)")''',
     '''    r.add_argument("--seeds", type=int, default=None, help="renders per variant (default 2; packs default 1)")'''),
]
for old, _ in EDITS:
    n = src.count(old)
    if n != 1: print(f"anchor found {n}x, expected 1 — not patching:\n  {old[:140]}"); sys.exit(1)
out = src
for o, n in EDITS: out = out.replace(o, n)
stamp = time.strftime("%Y-%m-%d-%H%M"); bak = ROOT / "out" / f"forge.py.bak-{stamp}-pre9b"
shutil.copy(PY, bak); PY.write_text(out)
try: py_compile.compile(str(PY), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy(bak, PY); print("compile failed, restored:", e); sys.exit(1)
print(f"backup: {bak}")
print("".join(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "forge.py", "forge.py rev9b", n=0)))
