#!/usr/bin/env python3
# patch_scribe_tagrules-rev1-2026-11-08.py
# Created 2026-11-08 23:52 PST. SCRIBE rev17: new listings get their tags from agents/tagrules.py, the rules applied to the 78 listings on 2026-11-08.
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "agents" / "scribe.py"
s = F.read_text()
if "import tagrules" in s:
    print("already patched"); sys.exit(0)
P = [
    ('scribe-rev16-2026-11-08.py\n', 'scribe-rev17-2026-11-08.py\n'),
    ('rev16 2026-11-08 PST — a framed set',
     'rev17 2026-11-08 PST — digital listings get their 13 tags from agents/tagrules.py (format and print-method tags from the file record, the design\'s own phrase, buyer phrases from\n'
     '  config/tag-phrases.yaml chosen by the model). The model\'s own tags fill empty slots only, and stay as they are for a niche with no phrase list. Hov 2026-11-08: "some of these tags seem terrible".\n'
     'rev16 2026-11-08 PST — a framed set'),
    ('import listing_rules                  # agents/listing_rules.py (rev14)\n',
     'import listing_rules                  # agents/listing_rules.py (rev14)\nimport tagrules                       # agents/tagrules.py (rev17)\n'),
    ('            if added:\n                log(f"    keyword tags added: {added}")\n',
     '            if added:\n                log(f"    keyword tags added: {added}")\n'
     '            if c.get("digital", True):                                        # rev17\n'
     '                new_tags, why = tagrules.build(c.get("niche"), f"{L.title} {c.get(\'keyword\')}", L.title, L.description, v,\n'
     '                                               lambda s_, u_: extract_json(call_llm(s_, u_, reasoning_budget, log)),\n'
     '                                               lambda t: any(h["phrase"] not in allowed for h in check_text(t, entries)), fallback=L.tags)\n'
     '                if new_tags and len(new_tags) == TAG_COUNT:\n'
     '                    L.tags = new_tags; log(f"    tags from the tag rules{\' (\' + why + \')\' if why else \'\'}")\n'
     '                else:\n'
     '                    log(f"    tag rules not used ({why or \'short of 13\'}); the model\'s tags stay")\n'),
]
for a, _ in P:
    if s.count(a) != 1:
        sys.exit(f"anchor found {s.count(a)} times, nothing changed: {a[:60]!r}")
bak = ROOT / "out" / f"scribe.py.bak-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}-patch-tagrules"
shutil.copy2(F, bak)
for a, b in P:
    s = s.replace(a, b, 1)
F.write_text(s)
try:
    py_compile.compile(str(F), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy2(bak, F); sys.exit(f"compile failed, restored: {e}")
print(f"patched; backup {bak}")
