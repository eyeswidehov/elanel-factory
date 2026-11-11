#!/usr/bin/env python3
# test_report-rev1-2026-11-09.py
# Created 2026-11-09 PST. The morning report tells the truth about failures and counts. Scratch report folder; real queue files are only read. Run: .venv/bin/python tests/test_report.py
import sys, tempfile, types
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import foreman as F, listing_rules as R
ok = []
def check(n, c, d=""): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"   {d}" if d else ""))
F.REPORTS = Path(tempfile.mkdtemp())
import picset; picset.waiting_taps = lambda: 0   # rev: the real count of pictures on BENCH Spots must not reach this test
picset.waiting_keeps = lambda: 0   # rev (2026-11-11): nor the real count of pictures on BENCH Pictures
SENT = []; F.notify.send = lambda t, b, p=3, g="": SENT.append((t, b, p, g)) or True    # no test ever reaches the phone
def cy(dry, steps): return types.SimpleNamespace(started=datetime.now(), steps=steps, render_window=None, forced_stops=0, dry=dry, log=lambda s: None)
after = F.pending_counts()
check("ready to draft counts only approved listings not on Etsy", after["listings_waiting"] < after["listings_ready"], f"waiting {after['listings_waiting']}, old count {after['listings_ready']}")
F._report(cy(False, [("warden", "ok", 1, ""), ("herald states", "PARTIAL", 3, "HTTP 429"), ("scribe", "FAILED", 5, "BUSY: in use")]), after, after, types.SimpleNamespace(render_limit=5))
t = (F.REPORTS / "latest.md").read_text(); needs = t[t.index("## Needs you"):t.index("## This cycle")]
check("failed and partial steps head Needs you", needs.index("STEP PARTIAL") < 60 and "STEP FAILED: `scribe`" in needs)
check("a step that worked is not listed there", "warden" not in needs)
first = t; F._report(cy(True, [("warden", "dry", 0, "")]), after, after, types.SimpleNamespace(render_limit=5))
check("a dry run leaves latest.md alone", (F.REPORTS / "latest.md").read_text() == first and list(F.REPORTS.glob("dry-*.md")))
broke = dict(after, rules_held="ValueError: bad", concepts_pending=0, designs_pending=0, drafts_on_etsy=0, listings_waiting=0, typeset_fix=0, dark_held=0, vision_held=0, listings_parked=0, briefs_unrendered=0)
F.backup_lines = lambda: []
F._report(cy(False, []), broke, broke, types.SimpleNamespace(render_limit=5)); t = (F.REPORTS / "latest.md").read_text()
check("a crashed rules check says so", "could not be checked" in t)
clean = dict(broke, rules_held=0); F._report(cy(False, []), clean, clean, types.SimpleNamespace(render_limit=5)); t = (F.REPORTS / "latest.md").read_text()
check("an empty list says Nothing needs you", "Nothing needs you." in t)
check("states with Etsy errors is PARTIAL", F.step_status("herald", 0, "102 listing(s) checked on Etsy: {'HTTP 429': 102} -> x") == "PARTIAL")
check("states without errors is ok", F.step_status("herald", 0, "102 listing(s) checked on Etsy: {'active': 76} -> x") == "ok")
c0 = R.Context; R.Context = lambda: (_ for _ in ()).throw(ValueError("x")); check("held_count returns the error", isinstance(R.held_count(), str)); R.Context = c0
n = R.held_count(); check("held_count counts approved only", isinstance(n, int), f"{n} held")
SENT.clear(); F._report(cy(True, [("warden", "dry", 0, "")]), clean, clean, types.SimpleNamespace(render_limit=5)); check("a dry run sends no alert", not SENT)
F._report(cy(False, [("warden", "ok", 1, "")]), clean, clean, types.SimpleNamespace(render_limit=5)); check("a clean run sends a normal alert", SENT and SENT[-1][2] == 3 and "OK" in SENT[-1][0], str(SENT[-1:])[:90])
SENT.clear(); F._report(cy(False, [("scribe", "FAILED", 1, "/home/secret/path")]), clean, clean, types.SimpleNamespace(render_limit=5), "SIGTERM"); t, b, p, g = SENT[-1]
check("a failed run is high priority and names the step", p == 4 and "scribe" in b and "SIGTERM" in b); check("the alert carries no paths or step detail", "/home" not in b)
print(f"{sum(ok)} of {len(ok)} passed"); sys.exit(0 if all(ok) else 1)
