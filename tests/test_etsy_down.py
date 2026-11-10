#!/usr/bin/env python3
# test_etsy_down-rev1-2026-11-09.py
# Created 2026-11-10 00:10 PST (pipeline audit Medium 9). When the selfcheck records Etsy refusing the token, the cycle must still start and
# FOREMAN must know to skip the Etsy steps. Scratch status folder; no service is touched. Run: .venv/bin/python tests/test_etsy_down.py
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import foreman
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
d = Path(tempfile.mkdtemp()); (d / "status").mkdir(); foreman.OUT = d; foreman.comfy_up = lambda: True
class Cy:
    dry = False
    def __init__(s): s.steps = [("selfcheck", "ok", 0, "")]
    def agent(s, *a, **k): pass
    def text_window(s): return True
for etsy_ok, want in ((False, "Etsy answered 401"), (True, None)):
    (d / "status" / "selfcheck.json").write_text(json.dumps({"ok": True, "etsy_ok": etsy_ok, "checks": [{"name": "etsy token", "ok": etsy_ok, "detail": "Etsy answered 401"}], "notes": []}))
    cy = Cy(); foreman.preflight(cy)
    check(f"etsy_ok {etsy_ok}: the cycle starts, etsy_down = {want!r}", cy.etsy_down == want)
(d / "status" / "selfcheck.json").write_text(json.dumps({"ok": True, "checks": [], "notes": []}))   # written before selfcheck rev5
cy = Cy(); foreman.preflight(cy); check("an old selfcheck.json without etsy_ok: Etsy steps run", cy.etsy_down is None)
print("ALL PASS" if all(ok) else "FAILED"); sys.exit(0 if all(ok) else 1)
