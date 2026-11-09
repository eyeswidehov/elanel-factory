#!/usr/bin/env python3
# test_records-rev1-2026-11-09.py
# Created 2026-11-09 PST. Proves the listing records' lock and safe save (queuefile rev3) on a scratch folder; the real queue/ is not touched. Run: .venv/bin/python tests/test_records.py
import json, os, random, signal, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; PY = sys.executable; AG = str(ROOT / "agents")
def run(code, *a, **k): return subprocess.Popen([PY, "-c", f"import sys; sys.path.insert(0, {AG!r})\nimport queuefile as q, json, time, os\nfrom pathlib import Path\nQ = Path({str(a[0])!r})\n" + code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **k)
results = []
def check(name, ok, detail=""):
    results.append(ok); print(("PASS " if ok else "FAIL ") + name + (f"   {detail}" if detail else ""), flush=True)
d = Path(tempfile.mkdtemp()); f = d / "07-published.json"
# 1 a save without the lock is refused
p = run('try:\n    q.save_records(Q / "x.json", {})\nexcept RuntimeError as e:\n    print("refused")', d); out = p.communicate()[0]; check("save without the lock is refused", "refused" in out, out.strip()[:60])
# 2 a kill during saves never leaves a broken file
f.write_text(json.dumps({"published": []})); bad = 0
for i in range(30):
    p = run('q.hold_records(Q, "t")\nd = {"published": [{"n": i, "pad": "x" * 200} for i in range(20000)]}\nwhile True:\n    q.save_records(Q / "07-published.json", d)', d)
    time.sleep(random.uniform(0.25, 0.6)); p.send_signal(signal.SIGKILL); p.wait()
    try: json.loads(f.read_text())
    except Exception: bad += 1
check("30 kills mid-save: the file is always whole", bad == 0, f"{bad} broken")
# 3 a second writer waits, then stops with exit 3 and names the holder
hold = run('q.hold_records(Q, "job-A")\nprint("held", flush=True)\ntime.sleep(4)', d); hold.stdout.readline()
p = run('q.hold_records(Q, "job-B", wait=1)\nprint("got it")', d); out = p.communicate()[0]; check("second writer stops with exit 3 and names the holder", p.returncode == 3 and "job-A" in out, out.strip()[:90])
# 4 a waiting writer gets the lock when the first finishes
p = run('q.hold_records(Q, "job-C", wait=10)\nprint("got it")', d); out = p.communicate()[0]; hold.wait(); check("a waiting writer proceeds when the first finishes", "got it" in out and p.returncode == 0)
# 5 the system frees the lock when a holder is killed
hold = run('q.hold_records(Q, "job-D")\nprint("held", flush=True)\ntime.sleep(30)', d); hold.stdout.readline(); hold.kill(); hold.wait()
p = run('q.hold_records(Q, "job-E", wait=2)\nprint("got it")', d); out = p.communicate()[0]; check("a killed holder does not leave the lock stuck", "got it" in out)
# 6 writers at once lose nothing
c = d / "05-listings.json"; c.write_text(json.dumps({"n": 0}))
ps = [run('for _ in range(1):\n    q.hold_records(Q, "w", wait=60)\n    x = json.loads((Q / "05-listings.json").read_text()); time.sleep(0.05); x["n"] += 1; q.save_records(Q / "05-listings.json", x)', d) for _ in range(20)]
for p in ps: p.communicate()
check("20 writers at once: no update lost", json.loads(c.read_text())["n"] == 20, f'n={json.loads(c.read_text())["n"]}')
# 7 the old version stays beside the new
q_prev = c.with_name(c.name + ".prev"); check("the previous version is kept", q_prev.exists() and json.loads(q_prev.read_text())["n"] == 19)
print(f"{sum(results)} of {len(results)} passed"); sys.exit(0 if all(results) else 1)
