#!/usr/bin/env python3
# tests/test_cycle_start.py rev1 - 2026-11-12 PST. "Run a cycle now" (jobs.py rev2 start_cycle, BENCH /api/hub/cycle/start). systemctl is stubbed;
# no real cycle is started. Run: .venv/bin/python tests/test_cycle_start.py
import os, sys, tempfile, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
os.environ.pop("CONTROL_SCRATCH_DIR", None); os.environ.pop("JOBS_NO_CYCLE", None)
import jobs
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
tmp = Path(tempfile.mkdtemp()); jobs.STATE = tmp / "jobs.json"; jobs.RUNLOCK = tmp / "jobs.run.lock"
calls = []
def fake_run(argv, **kw):
    calls.append(argv)
    if argv[:3] == ["systemctl", "--user", "is-active"]: return types.SimpleNamespace(returncode=3, stdout=STATE_UNIT + "\n", stderr="")
    return types.SimpleNamespace(returncode=RC, stdout="", stderr="Unit foreman.service not found." if RC else "")
jobs.subprocess = types.SimpleNamespace(run=fake_run)
STATE_UNIT, RC = "inactive", 0
jobs.cycle_running = lambda: False; jobs.runs = lambda: []
r = jobs.start_cycle(by="test")
check("idle: starts foreman.service without waiting", ["systemctl", "--user", "start", "--no-block", "foreman.service"] in calls and r["ok"])
check("the start is recorded", jobs.STATE.exists() and "cycle_starts" in jobs.STATE.read_text())
def refused(name, msg):
    calls.clear()
    try: jobs.start_cycle(by="test"); check(name, False)
    except ValueError as e: check(name, msg in str(e) and not any(c[:3] == ["systemctl", "--user", "start"] for c in calls), str(e))
jobs.cycle_running = lambda: True; refused("refused while a cycle holds the lock", "already running")
jobs.cycle_running = lambda: False; STATE_UNIT = "activating"; refused("refused while the unit is starting", "already running")
STATE_UNIT = "inactive"; jobs.runs = lambda: [{"id": "x", "label": "Turn finds into ideas", "state": "running"}]; refused("refused while a job runs", "Turn finds into ideas")
jobs.runs = lambda: []; os.environ["CONTROL_SCRATCH_DIR"] = str(tmp); refused("refused on a scratch BENCH", "scratch"); os.environ.pop("CONTROL_SCRATCH_DIR")
RC = 5
try: jobs.start_cycle(by="test"); check("a systemd refusal is reported", False)
except ValueError as e: check("a systemd refusal is reported", "systemd refused" in str(e))
html = (ROOT / "bench" / "hub.html").read_text(); hub = (ROOT / "bench" / "hub.py").read_text()
check("the Run page has the button and a confirm", 'id="cycnow"' in html and "Start a real cycle now?" in html)
check("BENCH has the route", '"/api/hub/cycle/start"' in hub)
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
