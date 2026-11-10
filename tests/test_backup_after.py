#!/usr/bin/env python3
# test_backup_after-rev1-2026-11-10.py
# Created 2026-11-10 00:20 PST (pipeline audit High 6). A command that saves the listing records starts one backup as it exits; a scratch copy
# and a FOREMAN step do not. A stand-in backup.py in a scratch root writes a marker; the real backup and queue are not touched.
# Run: .venv/bin/python tests/test_backup_after.py
import os, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
def run(target_queue: bool, in_cycle: bool):
    r = Path(tempfile.mkdtemp()); (r / "queue").mkdir(); (r / "tools").mkdir(); (r / "config").mkdir(); (r / "scratch").mkdir()
    (r / "config" / "factory.yaml").write_text("backup: {after_record_writes: true}\n")
    (r / "tools" / "backup.py").write_text("from pathlib import Path; Path(__file__).resolve().parent.parent.joinpath('BACKED-UP').write_text('x')\n")
    q = r / ("queue" if target_queue else "scratch")
    code = (f"import sys; sys.path.insert(0, {str(ROOT / 'agents')!r}); import queuefile; from pathlib import Path; queuefile.ROOT = Path({str(r)!r}); "
            f"queuefile.hold_records(Path({str(q)!r}), 'test'); queuefile.save_records(Path({str(q)!r}) / '07-published.json', {{'published': []}}); "
            f"queuefile.save_records(Path({str(q)!r}) / '05-listings.json', {{'listings': []}})")
    env = dict(os.environ); env.pop("ELANEL_IN_CYCLE", None)
    if in_cycle: env["ELANEL_IN_CYCLE"] = "1"
    subprocess.run([sys.executable, "-c", code], env=env, check=True)
    for _ in range(40):
        if (r / "BACKED-UP").exists(): break
        time.sleep(0.1)
    log = r / "out" / "status" / "backup-after-writes.log"
    return (r / "BACKED-UP").exists(), (log.read_text().count("after ") if log.exists() else 0)
got = run(True, False); check("real queue, by hand: one backup started", got == (True, 1))
got = run(False, False); check("scratch copy: no backup", got == (False, 0))
got = run(True, True); check("inside a FOREMAN cycle: no backup", got == (False, 0))
print("ALL PASS" if all(ok) else "FAILED"); sys.exit(0 if all(ok) else 1)
