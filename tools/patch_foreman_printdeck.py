#!/usr/bin/env python3
# patch_foreman_printdeck-rev1-2026-11-09.py
# Created 2026-11-09 PST. FOREMAN rev19: `printdeck deck` after `mockdeck deck`, so a new set or bundle gets its tumbler, mug, tote, frame and sticker photos. Anchor-checked and idempotent.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; F = ROOT / "agents/foreman.py"; s = F.read_text()
if '"printdeck"' in s: print("already patched"); sys.exit(0)
a = '        cy.agent("mockdeck", "deck")                                          # rev18: mock-up sets for approved designs without one (CPU; replaces `mockup pair`, rev15)\n'
if s.count(a) != 1: sys.exit("anchor not found once")
h = 'rev18 2026-11-08 PST — `mockdeck deck`'
if s.count(h) != 1: sys.exit("header anchor not found once")
b = ROOT / "out" / f"foreman.py.bak-{datetime.now():%Y-%m-%d-%H%M%S}-patch-printdeck"; shutil.copy2(F, b)
s = s.replace(a, a + '        cy.agent("printdeck", "deck")                                         # rev19: tumbler, mug, tote, frame and sticker photos for sets and bundles without one (CPU)\n', 1)
s = s.replace(h, 'rev19 2026-11-09 PST — `printdeck deck` after `mockdeck deck`: mock-ups for framed sets and bundles. `tools/patch_foreman_printdeck.py`.\n' + h, 1)
F.write_text(s)
try: py_compile.compile(str(F), doraise=True)
except py_compile.PyCompileError as e: shutil.copy2(b, F); sys.exit(f"compile failed, restored: {e}")
print("patched; backup", b.name)
