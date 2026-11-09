#!/usr/bin/env python3
# patch_scout_hold-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Hold and email Etsy"). config scout.enabled false: SCOUT refuses to run at all, dry runs included (they call Etsy too); FOREMAN treats it as not due.
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; TS = datetime.now().strftime("%Y-%m-%d-%H%M%S")
Fs = {"scout": ROOT / "agents/scout.py", "foreman": ROOT / "agents/foreman.py", "cfg": ROOT / "config/factory.yaml"}
S = {k: p.read_text() for k, p in Fs.items()}
if "scout.enabled" in S["scout"]: print("already patched"); sys.exit(0)
P = {"scout": [('scout-rev7-2026-11-03.py\n', 'scout-rev8-2026-11-09.py\n'),
               ('    args = ap.parse_args()\n\n    key = load_key()\n', '    args = ap.parse_args()\n\n    if not (_yaml.safe_load((Path(__file__).resolve().parent.parent / "config/factory.yaml").read_text()).get("scout") or {}).get("enabled"):   # rev8\n        print("SCOUT is held: config scout.enabled is false (Hov 2026-11-09, waiting on Etsy\'s written answer about the API terms). Nothing was sent to Etsy."); return\n\n    key = load_key()\n')],
     "foreman": [('foreman-rev19-2026-11-09.py\n', 'foreman-rev20-2026-11-09.py\n'),
                 ('rev19 2026-11-09 PST — `printdeck deck`', 'rev20 2026-11-09 PST — config scout.enabled false holds SCOUT: never due, and --scout does not force it. `tools/patch_scout_hold.py`.\nrev19 2026-11-09 PST — `printdeck deck`'),
                 ('def scout_due() -> tuple[bool, str]:\n', 'def scout_due() -> tuple[bool, str]:\n    import yaml as _y\n    if not (_y.safe_load((ROOT / "config/factory.yaml").read_text()).get("scout") or {}).get("enabled"):   # rev20\n        return False, "held: config scout.enabled is false, waiting on Etsy"\n'),
                 ('            if args.scout or due:\n', '            if (args.scout and not why.startswith("held")) or due:\n')],
     "cfg": []}
for k, L in P.items():
    for a, _ in L:
        if S[k].count(a) != 1: sys.exit(f"{k}: anchor found {S[k].count(a)} times, nothing changed: {a[:60]!r}")
for k, p in Fs.items(): shutil.copy2(p, ROOT / "out" / f"{p.name}.bak-{TS}-patch-scout-hold")
for k, L in P.items():
    for a, b in L: S[k] = S[k].replace(a, b, 1)
S["cfg"] = S["cfg"].rstrip("\n") + '\n\nscout:\n  enabled: false                    # Hov 2026-11-09: held until Etsy answers in writing about the API terms (analytics clause). True lets SCOUT run again; a seed-file change then triggers a real run.\n'
for k, p in Fs.items(): p.write_text(S[k])
try:
    for k in ("scout", "foreman"): py_compile.compile(str(Fs[k]), doraise=True)
except py_compile.PyCompileError as e:
    for k, p in Fs.items(): shutil.copy2(ROOT / "out" / f"{p.name}.bak-{TS}-patch-scout-hold", p)
    sys.exit(f"compile failed, restored: {e}")
print("patched")
