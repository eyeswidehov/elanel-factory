#!/usr/bin/env python3
# patch_scribe_titlerules-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Yes, wire it in"). SCRIBE rev18: a digital listing's title comes from agents/titlerules.py, the shape applied to the 77 live titles on 2026-11-09.
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; F = ROOT / "agents" / "scribe.py"; s = F.read_text()
if "import titlerules" in s: print("already patched"); sys.exit(0)
P = [('scribe-rev17-2026-11-08.py\n', 'scribe-rev18-2026-11-09.py\n'),
     ('rev17 2026-11-08 PST — digital listings get their 13 tags', 'rev18 2026-11-09 PST — digital listings get their title from agents/titlerules.py: phrase + formats from the record, long-tail buyer phrases from the model, what the files are for. The model\'s own title stays only if that build breaks a listing rule. Hov 2026-11-09.\nrev17 2026-11-08 PST — digital listings get their 13 tags'),
     ('import tagrules                       # agents/tagrules.py (rev17)\n', 'import tagrules                       # agents/tagrules.py (rev17)\nimport titlerules                     # agents/titlerules.py (rev18)\n'),
     ('                    log(f"    tag rules not used ({why or \'short of 13\'}); the model\'s tags stay")\n',
      '                    log(f"    tag rules not used ({why or \'short of 13\'}); the model\'s tags stay")\n'
      '                new_title, title_errs, title_note = titlerules.build(L.title, v, {"niche": c.get("niche"), "description": L.description, "tags": L.tags},   # rev18\n'
      '                                                                     lambda s_, u_: extract_json(call_llm(s_, u_, reasoning_budget, log)),\n'
      '                                                                     lambda t: any(h["phrase"] not in allowed for h in check_text(t, entries)), from_phrase=True)\n'
      '                if title_errs:\n'
      '                    log(f"    title builder not used ({title_errs}); the model\'s title stays")\n'
      '                else:\n'
      '                    L.title = new_title; log(f"    title built: {new_title}")\n')]
for a, _ in P:
    if s.count(a) != 1: sys.exit(f"anchor found {s.count(a)} times, nothing changed: {a[:60]!r}")
b = ROOT / "out" / f"scribe.py.bak-{datetime.now():%Y-%m-%d-%H%M%S}-patch-titlerules"; shutil.copy2(F, b)
for a, x in P: s = s.replace(a, x, 1)
F.write_text(s)
try: py_compile.compile(str(F), doraise=True)
except py_compile.PyCompileError as e: shutil.copy2(b, F); sys.exit(f"compile failed, restored: {e}")
print("patched; backup", b.name)
