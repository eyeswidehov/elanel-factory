#!/usr/bin/env python3
# test_report_bad_queue-rev1-2026-11-10.py
# Created 2026-11-10 00:30 PST (pipeline audit Critical 1, the report gap). With the queue counts unreadable, a dry cycle still writes its report
# and says why. pending_counts is replaced by one that raises; the real queue is only read by the dry steps. Run: .venv/bin/python tests/test_report_bad_queue.py
import sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import foreman
d = Path(tempfile.mkdtemp()); foreman.REPORTS = d
def broken(): raise ValueError("Expecting value: line 1 column 1 (char 0)")
foreman.pending_counts = broken
sys.argv = ["foreman.py", "run", "--dry-run"]
try:
    foreman.main()
except SystemExit:
    pass
reps = list(d.glob("dry-*.md")); txt = reps[0].read_text() if reps else ""
ok = bool(reps) and "CYCLE DID NOT FINISH" in txt and "**The cycle did not finish:**" in txt and "Nothing needs you" not in txt and "## Pipeline" in txt
print(("PASS" if ok else "FAIL") + f" report written with the reason ({len(reps)} report(s))"); sys.exit(0 if ok else 1)
