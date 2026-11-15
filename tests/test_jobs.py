#!/usr/bin/env python3
# test_jobs-rev1-2026-11-12.py. JOBS on scratch files with stand-in jobs: only listed jobs start, numbers are checked, one job at a time (the second waits
# and then runs), a job waits while a nightly cycle holds FOREMAN's lock, stop ends a running job and its children and takes a queued one out of line,
# a job over its time limit is ended as failed, halt stops everything and leaves a record. The real jobs.json, logs and foreman.lock are not touched.
# Run: .venv/bin/python tests/test_jobs.py
import json, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
t = Path(tempfile.mkdtemp())
(t / "jobs_scratch.py").write_text(f'''import sys; sys.path.insert(0, {str(ROOT / "agents")!r})
from pathlib import Path
import jobs as J
t = Path({str(t)!r})
J.OUT = t; J.STATE = t / "status" / "jobs.json"; J.LOGS = t / "jobs"; J.RUNLOCK = t / "status" / "jobs.run.lock"; J.FOREMAN_LOCK = t / "foreman.lock"
(t / "status").mkdir(exist_ok=True)
def _is_runner(pid):                      # the scratch runner's command line says jobs_scratch.py, in the test and inside every runner
    try: return b"jobs_scratch.py" in Path(f"/proc/{{int(pid)}}/cmdline").read_bytes()
    except (OSError, TypeError, ValueError): return False
J.is_runner = _is_runner
J.JOBS = {{
 "quick": {{"label": "Quick", "station": "x", "limit_min": 1, "what": "", "argv": ["-c", "print('done: 1 made')"]}},
 "slow": {{"label": "Slow", "station": "x", "limit_min": 1, "what": "", "argv": ["-c", "import time,subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); print('working', flush=True); time.sleep(60)"]}},
 "numbered": {{"label": "Numbered", "station": "x", "limit_min": 1, "what": "", "argv": ["-c", "import sys; print('done:', sys.argv[1:])"], "params": {{"n": {{"flag": "--n", "min": 1, "max": 5, "default": 2, "label": "How many"}}}}}},
 "bad": {{"label": "Bad", "station": "x", "limit_min": 1, "what": "", "argv": ["-c", "print('boom'); raise SystemExit(3)"]}},
 "long": {{"label": "Long", "station": "x", "limit_min": 0.03, "what": "", "argv": ["-c", "import time; time.sleep(30)"]}},
}}
if __name__ == "__main__":
    sys.argv = ["jobs.py", *sys.argv[1:]]; J.main()
''')
sys.path.insert(0, str(t)); import jobs_scratch, jobs as J
J.__file__ = str(t / "jobs_scratch.py")          # the runner is started from the scratch copy, so it sees the scratch paths and jobs
def stragglers():
    """pids of the stand-in jobs' sleeping children (read from /proc, so no shell whose own command line holds the pattern is counted)."""
    out = []
    for d in Path("/proc").iterdir():
        if d.name.isdigit() and int(d.name) != os.getpid():
            try:
                if b"time.sleep(60)" in (d / "cmdline").read_bytes(): out.append(int(d.name))
            except OSError: pass
    return out
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
def wait(rid, states, secs=25):
    end = time.time() + secs
    while time.time() < end:
        r = next(x for x in J.runs() if x["id"] == rid)
        if r["state"] in states: return r
        time.sleep(0.3)
    return r
for n, a, k in (("an unknown job", ("rm -rf",), {}), ("a number out of range", ("numbered", {"n": 9}), {}), ("a number that is not one", ("numbered", {"n": "x"}), {}), ("a parameter the job does not take", ("quick", {"n": 2}), {})):
    try: J.start(*a, **k); check(n + " is refused", False)
    except ValueError: check(n + " is refused", True)
r = wait(J.start("quick")["id"], ("done", "failed")); check("a listed job runs to done", r["state"] == "done" and r["result"] == "done: 1 made", r)
check("its log is kept", "done: 1 made" in J.tail(r["id"]))
r = wait(J.start("numbered", {"n": 4})["id"], ("done", "failed")); check("a number reaches the job", "'--n', '4'" in r.get("result", ""), r)
r = wait(J.start("bad")["id"], ("done", "failed")); check("a job that exits with an error is failed", r["state"] == "failed" and r["exit"] == 3, r)
a = J.start("slow"); wait(a["id"], ("running",))
try: J.start("slow"); check("the same job twice is refused", False)
except ValueError: check("the same job twice is refused", True)
b = J.start("quick"); time.sleep(4); rb = next(x for x in J.runs() if x["id"] == b["id"])
check("a second job waits in line", rb["state"] == "queued" and "job ahead" in rb.get("waiting", ""), rb)
J.stop(a["id"]); ra = wait(a["id"], ("stopped", "failed", "done")); check("stop ends a running job", ra["state"] == "stopped", ra)
time.sleep(1.5); kids = stragglers()
check("and nothing it started is left", not kids, kids)
rb = wait(b["id"], ("done", "failed")); check("then the waiting job runs", rb["state"] == "done", rb)
(t / "foreman.lock").write_text(str(os.getpid()))                    # a live pid: a cycle is running
c = J.start("quick"); time.sleep(4); rc = next(x for x in J.runs() if x["id"] == c["id"])
check("a job waits while a nightly cycle runs", rc["state"] == "queued" and "nightly cycle" in rc.get("waiting", ""), rc)
J.stop(c["id"]); rc = wait(c["id"], ("stopped",)); check("a queued job can be taken out of line", rc["state"] == "stopped", rc)
(t / "foreman.lock").unlink()
r = wait(J.start("long")["id"], ("failed", "done", "stopped")); check("a job over its time limit is ended as failed", r["state"] == "failed" and "limit" in r["result"], r)
a = J.start("slow"); wait(a["id"], ("running",)); b = J.start("quick"); time.sleep(1)
h = J.halt(by="test"); ra = wait(a["id"], ("stopped",)); rb = wait(b["id"], ("stopped",))
check("halt stops the running and the waiting job", ra["state"] == "stopped" and rb["state"] == "stopped" and set(h["jobs"]) == {a["id"], b["id"]}, h)
check("halt leaves a record and does not claim a cycle it did not stop", json.loads(J.STATE.read_text())["halts"][-1]["cycle_stopped"] is False)
for k in stragglers(): os.kill(k, 9)
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
