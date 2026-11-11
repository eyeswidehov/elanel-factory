#!/usr/bin/env python3
# patch_typeset_streetlook-rev1-2026-11-11.py (Hov: "Streetwear look first"; "why are we not using all of the layouts").
# TYPESET rev4s: the look is separate from the niche (agents/streetlook.py). brief_pools can take another niche's pools and hand its
# designs back; cmd_brief mixes the two kinds of layout in ONE batch folder. Anchor-checked, idempotent, backs up to out/, compiles.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; F = ROOT / "agents" / "typeset.py"
s = F.read_text()
if "rev4s" in s: print("already patched"); sys.exit(0)
EDITS = [
 ('rev4q 2026-11-11 PST — every colorway open',
  'rev4s 2026-11-11 PST — the look is separate from the niche (Hov: "even if the niche is valentines day, i still kind of want a streetwear look"; "why are we not using all of the layouts"; agents/streetlook.py, config/typeset-pools.yaml `look:`): a theme niche\'s words go through the streetwear layouts for a share of each batch, and streetwear\'s statements go through the top/part1/part2/bottom layouts for a share; one batch folder (write_batch).\nrev4q 2026-11-11 PST — every colorway open'),
 ('def brief_pools(args, log):\n', 'def brief_pools(args, log, P=None, count=None, keep=False):\n'),
 ('    P = pools(args.niche); rnd = random.Random(time.time_ns()); key =',
  '    P = P or pools(args.niche); n_want = args.n if count is None else count   # rev4s: another niche\'s words as pools; part of a batch\n    rnd = random.Random(time.time_ns()); key ='),
 ('    for i in range(args.n):\n        t = tnames[i % len(tnames)]; lay = LAYOUTS[t]; lane = lanes',
  '    for i in range(n_want):\n        t = tnames[i % len(tnames)]; lay = LAYOUTS[t]; lane = lanes'),
 ('        cwc = pools_config(args.niche).get("colorways") or {} ',
  '        cwc = pools_config(args.niche).get("colorways") or pools_config("streetwear").get("colorways") or {} '),
 ('        gen = GENERATED.get(args.niche) if t in (cwc.get("layouts") or [])',
  '        gen = (GENERATED.get(args.niche) or GENERATED.get("streetwear")) if t in (cwc.get("layouts") or [])'),
 ('''subline={d['subline']!r}")
    day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}"
    for suffix in "bcdefgh":
        if not (day / "specs.json").exists(): break
        day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}{suffix}"
    day.mkdir(parents=True, exist_ok=True)
    (day / "specs.json").write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "designs": specs}, indent=1))
    log(f"done: {len(specs)} ready, {args.n - len(specs)} failed -> {day / 'specs.json'}")
''',
  '''subline={d['subline']!r}")
    if keep: return specs, made, used, rnd                               # rev4s: the caller adds the other kind and writes the batch
    write_batch(specs, args.n, log)


def write_batch(specs, wanted, log):
    """rev4s: one folder per batch, the designs numbered 1.. in order (file names start with the number)."""
    for i, d in enumerate(specs, 1): d["n"] = i
    day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}"
    for suffix in "bcdefgh":
        if not (day / "specs.json").exists(): break
        day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}{suffix}"
    day.mkdir(parents=True, exist_ok=True)
    (day / "specs.json").write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "designs": specs}, indent=1))
    log(f"done: {len(specs)} ready, {wanted - len(specs)} failed -> {day / 'specs.json'}")
'''),
 ('    if is_pools(args.niche): return brief_pools(args, log)              # rev4: streetwear is composed by code; no text model\n',
  '''    import streetlook
    look = streetlook.config(); pre = []; total = args.n
    if is_pools(args.niche):                                             # rev4: streetwear is composed by code; no text model
        n_other = 0 if args.layout or args.palette else round(args.n * float(look.get("other_layouts_share") or 0))
        if not n_other or not streetlook.parts_layouts(args.niche): return brief_pools(args, log)
        specs, made, used, rnd = brief_pools(args, log, count=args.n - n_other, keep=True)   # rev4s: the rest in the niche layouts
        pals = list(dict.fromkeys([*STREET_COLORWAYS, *(GENERATED.get(args.niche) or [])]))
        log(f"    + {n_other} in the top/part1/part2/bottom layouts {streetlook.parts_layouts(args.niche)}")
        specs += streetlook.parts_specs(args.niche, pools(args.niche), n_other, rnd, made, used, pals, log)
        return write_batch(specs, total, log)
    n_street = 0                                                         # rev4s: a theme niche's words in the streetwear layouts
    if LAYOUTS.get(args.layout, {}).get("words") == "pools": n_street = args.n
    elif not args.layout and not args.art and not args.palette: n_street = round(args.n * float(look.get("streetwear_share") or 0))
    if n_street:
        P = streetlook.theme_pools(args.niche)
        if any(P["statement"].values()):
            pre = brief_pools(args, log, P=P, count=n_street, keep=True)[0]
            for d in pre: d["look"] = "streetwear layout, niche words"
        if n_street >= total: return write_batch(pre, total, log)
        args.n = total - len(pre)
'''),
 ('''    specs = [done[n] for n in sorted(done)]
    (day / "specs.json").write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "designs": specs}, indent=1))
    log(f"done: {len(specs)} ready, {args.n - len(specs)} failed -> {day / 'specs.json'}")
''',
  '''    specs = pre + [done[n] for n in sorted(done)]                        # rev4s: the streetwear-look designs first
    for i, d in enumerate(specs, 1): d["n"] = i
    (day / "specs.json").write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "designs": specs}, indent=1))
    log(f"done: {len(specs)} ready, {total - len(specs)} failed -> {day / 'specs.json'}")
'''),
]
for a, b in EDITS:
    if s.count(a) != 1: sys.exit(f"anchor found {s.count(a)} times, nothing written: {a[:70]!r}")
    s = s.replace(a, b)
bak = ROOT / "out" / f"typeset.py.bak-{datetime.now():%Y-%m-%d-%H%M%S}-streetlook"; shutil.copy(F, bak)
F.write_text(s)
try: py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy(bak, F); sys.exit(f"did not compile, restored: {e}")
print(f"patched; backup {bak.name}")
