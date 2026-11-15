#!/usr/bin/env python3
"""
jobs-rev2-2026-11-12.py — JOBS, the job runner behind BENCH's Run page. Created 2026-11-12 00:05 PST (Hov 2026-11-11: "i have no way of selecting
anything unless i am speaking with you"; pipeline audit High 2).

What it is: a short list of named jobs (JOBS below) that Hov can start and stop from BENCH. Only a job on the list can be started; the page sends a
name and, where the job allows it, a number. One job runs at a time; a second one waits in line. No job starts while a nightly cycle is running
(FOREMAN's lock): it waits until the cycle ends. Every run has a log (out/jobs/<id>.log), a time limit, and a record in out/status/jobs.json.

Stop: a queued job is taken out of line; a running one gets TERM for its whole process group, then KILL after 10 s.
Halt: stops every queued and running job, and a running nightly cycle (`systemctl --user stop foreman.service`; FOREMAN writes its report on the
way out). The timer is NOT touched: the next cycle still starts at its usual time.

Run a cycle now (rev2, 2026-11-12, Hov: "what if i want to run a cycle at any time?"; "Yes, add it"): `start_cycle` starts foreman.service,
the same unit the timer starts, at once. Refused while a cycle runs or a job waits or runs (a cycle stops the text model), and on a scratch BENCH.
Each start is recorded in out/status/jobs.json "cycle_starts".

Not here yet: a GPU lock with a nightly budget (no job on the list uses the image model).

Commands
  jobs.py list                         the jobs that can be started, and the last runs
  jobs.py start NAME [--n N]           queue it (what BENCH does)
  jobs.py stop RUN_ID
  jobs.py halt
  jobs.py cycle                        start a real nightly cycle now (foreman.service)
  jobs.py _run RUN_ID                  the runner itself; started by `start`, not by hand
"""
import argparse, fcntl, json, os, signal, subprocess, sys, time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import update_json
OUT = ROOT / "out"; STATE = OUT / "status" / "jobs.json"; LOGS = OUT / "jobs"; RUNLOCK = OUT / "status" / "jobs.run.lock"
FOREMAN_LOCK = OUT / "foreman.lock"; PY = str(ROOT / ".venv" / "bin" / "python")
KEEP = 60                                   # run records kept

JOBS = {
    "reel_make": {"label": "Make videos", "station": "video", "limit_min": 120,
                  "what": "A listing video and a vertical video for every approved design that has a preview card and no video yet. About 6 s each. Nothing goes to Etsy.",
                  "argv": ["agents/reel.py", "make"]},
    "social_make": {"label": "Make posts", "station": "social", "limit_min": 30,
                    "what": "Post kits (two pictures, captions, the video when there is one) for live listings that have none. They wait on the Social page as drafts. Nothing is posted.",
                    "argv": ["agents/social.py", "make"], "params": {"n": {"flag": "--n", "min": 1, "max": 20, "default": 6, "label": "How many"}}},
    "outlets_export": {"label": "Build export packs", "station": "outlets", "limit_min": 60,
                       "what": "For every outlet you marked Want on the Outlets page, a folder per approved design with the buyer files, photos and listing words, ready to upload by hand. Nothing is uploaded.",
                       "argv": ["agents/outlets.py", "export"]},
    "ideas_from_finds": {"label": "Turn finds into ideas", "station": "research", "limit_min": 30,
                         "what": "Reads the finds you pasted for one niche (and its research library), has MUSE write new lines from them and COMPASS score them. They wait on the Control page for your yes or no. Needs the text model; nothing is written to a word file.",
                         "argv": ["agents/ideas.py", "from-finds"], "params": {"niche": {"flag": "--niche", "choices": "word_niches", "default": "streetwear", "label": "Niche"}}},
    "cycle_dry": {"label": "Preview tonight's cycle", "station": "hub", "limit_min": 10,
                  "what": "A dry run of the nightly cycle: which steps would run and in what order. Makes nothing, sends nothing.",
                  "argv": ["agents/foreman.py", "run", "--dry-run"]},
}
LIVE = ("queued", "running")


def now() -> str: return datetime.now().isoformat(timespec="seconds")


def alive(pid) -> bool:
    try: os.kill(int(pid), 0); return True
    except (OSError, TypeError, ValueError): return False


def is_runner(pid) -> bool:
    """That pid is one of our runners (a pid can be reused by another program)."""
    try: return b"jobs.py" in Path(f"/proc/{int(pid)}/cmdline").read_bytes()
    except (OSError, TypeError, ValueError): return False


def cycle_running() -> bool:
    try: return alive(int(FOREMAN_LOCK.read_text().strip()))
    except (OSError, ValueError): return False


def next_cycle() -> str:
    try:
        r = subprocess.run(["systemctl", "--user", "show", "foreman.timer", "--property=NextElapseUSecRealtime", "--value"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip()
    except Exception: return ""


def _mutate(fn):
    box = {}
    def upd(d):
        d.setdefault("runs", []); box["r"] = fn(d); d["runs"] = d["runs"][-KEEP:]
    update_json(STATE, {"runs": []}, upd); return box.get("r")


def runs() -> list:
    """Run records, oldest first. A run marked live whose runner is gone is closed as failed here."""
    def fix(d):
        for r in d["runs"]:
            if r["state"] in LIVE and not is_runner(r.get("runner_pid")):
                r.update(state="failed", ended_at=now(), result="the runner stopped without finishing")
        return list(d["runs"])
    return _mutate(fix) or []


def start(name: str, params: dict | None = None, by: str = "bench") -> dict:
    """Queue a job. ValueError: unknown job, bad number, or the same job already waiting or running."""
    J = JOBS.get(name)
    if not J: raise ValueError("no such job")
    argv = [PY, *J["argv"]]; given = {}
    for k, spec in (J.get("params") or {}).items():
        v = (params or {}).get(k, spec["default"])
        if "choices" in spec:                                                    # rev2: a named choice (a niche), not a number
            allowed = sorted(p.stem for p in (ROOT / "seeds" / "typeset").glob("*.txt")) if spec["choices"] == "word_niches" else list(spec["choices"])
            if v not in allowed: raise ValueError(f"{spec['label']} is one of {', '.join(allowed)}")
            argv += [spec["flag"], str(v)]; given[k] = v; continue
        try: v = int(v)
        except (TypeError, ValueError): raise ValueError(f"{spec['label']} must be a number")
        if not spec["min"] <= v <= spec["max"]: raise ValueError(f"{spec['label']} is {spec['min']} to {spec['max']}")
        argv += [spec["flag"], str(v)]; given[k] = v
    extra = set(params or {}) - set(J.get("params") or {})
    if extra: raise ValueError(f"this job takes no '{sorted(extra)[0]}'")
    LOGS.mkdir(parents=True, exist_ok=True); rid = f"{datetime.now():%Y%m%d-%H%M%S}-{name}"
    rec = {"id": rid, "name": name, "label": J["label"], "state": "queued", "queued_at": now(), "params": given, "argv": argv[1:], "by": by,
           "log": f"jobs/{rid}.log", "limit_min": J["limit_min"], "factory": "elanel-etsy"}
    def add(d):
        if any(r["name"] == name and r["state"] in LIVE and is_runner(r.get("runner_pid")) for r in d["runs"]): raise ValueError(f"'{J['label']}' is already waiting or running")
        if any(r["id"] == rid for r in d["runs"]): raise ValueError("started twice in one second; try again")
        d["runs"].append(rec)
    _mutate(add)
    log = open(OUT / rec["log"], "ab")
    p = subprocess.Popen([PY, str(Path(__file__).resolve()), "_run", rid], stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(ROOT), start_new_session=True)
    def pid(d):
        for r in d["runs"]:
            if r["id"] == rid: r["runner_pid"] = p.pid; return dict(r)
    return _mutate(pid)


def _set(rid: str, **kv):
    def f(d):
        for r in d["runs"]:
            if r["id"] == rid: r.update(kv); return dict(r)
    return _mutate(f)


def _signal_group(p, sig):
    try: os.killpg(p.pid, sig)
    except (ProcessLookupError, PermissionError): pass


def _run(rid: str) -> int:
    rec = next((r for r in runs() if r["id"] == rid), None) or sys.exit("no such run")
    _set(rid, runner_pid=os.getpid()); child = {"p": None, "stopped": False}
    def on_term(*_):
        child["stopped"] = True
        if child["p"] and child["p"].poll() is None: _signal_group(child["p"], signal.SIGTERM)
        else:
            _set(rid, state="stopped", ended_at=now(), result="taken out of line"); os._exit(0)
    signal.signal(signal.SIGTERM, on_term); signal.signal(signal.SIGINT, on_term)
    lock = open(RUNLOCK, "w"); waited = None
    while True:                                                           # one job at a time, and never beside a nightly cycle
        if child["stopped"]: _set(rid, state="stopped", ended_at=now(), result="taken out of line"); return 0
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if not cycle_running(): break
            fcntl.flock(lock, fcntl.LOCK_UN); why = "waiting for the nightly cycle to finish"
        except BlockingIOError: why = "waiting for the job ahead"
        if why != waited: waited = why; _set(rid, waiting=why); print(f"[{now()}] {why}", flush=True)
        time.sleep(3)
    _set(rid, state="running", started_at=now(), waiting="")
    print(f"[{now()}] start: {' '.join(rec['argv'])}", flush=True)
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}; last = ""; t0 = time.time()
    p = subprocess.Popen([PY, *rec["argv"]], cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, env=env,
                         start_new_session=True)                          # its own process group: a stop reaches everything the job started
    child["p"] = p; over = False
    import threading
    def watchdog():
        nonlocal over
        while p.poll() is None:
            if time.time() - t0 > rec["limit_min"] * 60 and not over: over = True; _signal_group(p, signal.SIGTERM); child.setdefault("t", time.time())
            if (child["stopped"] or over) and time.time() - child.setdefault("t", time.time()) > 10: _signal_group(p, signal.SIGKILL); break
            time.sleep(0.5)
        time.sleep(0.5); _signal_group(p, signal.SIGKILL)                 # anything the job left behind goes with it, so the log pipe closes
    threading.Thread(target=watchdog, daemon=True).start()
    for line in p.stdout:
        print(line, end="", flush=True)
        if line.strip(): last = line.strip()
    rc = p.wait()
    state = "stopped" if child["stopped"] else "failed" if (over or rc != 0) else "done"
    result = "stopped by hand" if child["stopped"] else f"over its {rec['limit_min']} minute limit" if over else last[:300]
    _set(rid, state=state, ended_at=now(), exit=rc, result=result, seconds=round(time.time() - t0))
    print(f"[{now()}] {state}: {result}", flush=True)
    return 0


def stop(rid: str) -> dict:
    rec = next((r for r in runs() if r["id"] == rid), None)
    if not rec: raise KeyError(rid)
    if rec["state"] not in LIVE: return rec
    if is_runner(rec.get("runner_pid")): os.kill(int(rec["runner_pid"]), signal.SIGTERM)
    else: _set(rid, state="stopped", ended_at=now(), result="taken out of line")
    return next(r for r in runs() if r["id"] == rid)


def halt(by: str = "bench") -> dict:
    """Stop every job and a running nightly cycle. The timer is left alone."""
    stopped = [stop(r["id"])["id"] for r in runs() if r["state"] in LIVE]; cyc = cycle_running(); err = ""
    if cyc:
        r = subprocess.run(["systemctl", "--user", "stop", "--no-block", "foreman.service"], capture_output=True, text=True, timeout=15)
        err = r.stderr.strip()[:200] if r.returncode else ""
    rec = {"at": now(), "by": by, "jobs": stopped, "cycle_stopped": bool(cyc and not err), "error": err}
    def f(d): d.setdefault("halts", []).append(rec); d["halts"] = d["halts"][-20:]
    _mutate(f); return rec


def unit_active() -> str:
    """foreman.service's state as systemd reports it (active, activating, inactive, failed...)."""
    try: return subprocess.run(["systemctl", "--user", "is-active", "foreman.service"], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception: return "unknown"


def start_cycle(by: str = "bench") -> dict:
    """rev2: a real nightly cycle now, through foreman.service (the timer's own unit: time limit, phone alert, report). Refuses rather than queues."""
    if os.environ.get("CONTROL_SCRATCH_DIR") or os.environ.get("JOBS_NO_CYCLE"): raise ValueError("this is a scratch BENCH: a real cycle can't start from here")
    if cycle_running() or unit_active() in ("active", "activating", "reloading"): raise ValueError("a cycle is already running")
    live = [r for r in runs() if r["state"] in LIVE]
    if live: raise ValueError(f"\"{live[0]['label']}\" is {live[0]['state']}: stop it or let it finish first (a cycle stops the text model)")
    r = subprocess.run(["systemctl", "--user", "start", "--no-block", "foreman.service"], capture_output=True, text=True, timeout=15)
    rec = {"at": now(), "by": by, "ok": r.returncode == 0, "error": r.stderr.strip()[:200] if r.returncode else ""}
    def f(d): d.setdefault("cycle_starts", []).append(rec); d["cycle_starts"] = d["cycle_starts"][-20:]
    _mutate(f)
    if r.returncode: raise ValueError(f"systemd refused: {rec['error']}")
    return rec


def tail(rid: str, lines: int = 40) -> str:
    rec = next((r for r in runs() if r["id"] == rid), None)
    if not rec: raise KeyError(rid)
    p = OUT / rec["log"]
    return "\n".join(p.read_text(errors="replace").splitlines()[-lines:]) if p.exists() else ""


def main():
    ap = argparse.ArgumentParser(description="JOBS: named jobs BENCH can start and stop"); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list"); s = sub.add_parser("start"); s.add_argument("name"); s.add_argument("--n", type=int)
    t = sub.add_parser("stop"); t.add_argument("run"); sub.add_parser("halt"); sub.add_parser("cycle"); r = sub.add_parser("_run"); r.add_argument("run")
    a = ap.parse_args()
    try:
        if a.cmd == "list":
            for k, J in JOBS.items(): print(f"{k:16} {J['label']}: {J['what']}")
            print(f"cycle running: {cycle_running()}; next cycle: {next_cycle()}")
            for x in runs()[-10:]: print(f"  {x['id']}  {x['state']:8} {x.get('result') or x.get('waiting') or ''}")
        elif a.cmd == "start": print(json.dumps(start(a.name, {"n": a.n} if a.n is not None else None, by="command"), indent=1))
        elif a.cmd == "stop": print(stop(a.run)["state"])
        elif a.cmd == "halt": print(json.dumps(halt(by="command"), indent=1))
        elif a.cmd == "cycle": print(json.dumps(start_cycle(by="command"), indent=1))
        elif a.cmd == "_run": sys.exit(_run(a.run))
    except (KeyError, ValueError) as ex: sys.exit(f"not done: {ex}")


if __name__ == "__main__":
    main()
