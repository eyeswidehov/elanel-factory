#!/usr/bin/env python3
# test_states-rev1-2026-11-09.py
# Created 2026-11-09 PST. `herald states` must never write an API error as a listing's state. Scratch copy; no call reaches Etsy. Run: .venv/bin/python tests/test_states.py
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import herald, queuefile
d = Path(tempfile.mkdtemp()); herald.QUEUE = d; queuefile.hold_records(d, "test")
(d / "07-published.json").write_text(json.dumps({"published": [{"listing_id": i, "etsy_state": "active"} for i in (1, 2, 3, 4)]}))
class R:
    def __init__(s, code, state=None): s.status_code = code; s.state = state; s.headers = {"x-remaining-today": "0", "retry-after": "60"}
    def json(s): return {"state": s.state}
class C:
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def get(s, u): return {"1": R(200, "inactive"), "2": R(500), "3": R(404), "4": R(429)}[u.rsplit("/", 1)[1]]
herald.client = lambda: C(); herald.do_states()
got = [p["etsy_state"] for p in json.loads((d / "07-published.json").read_text())["published"]]
print(got); print("PASS" if got == ["inactive", "active", "gone", "active"] else "FAIL"); sys.exit(0 if got == ["inactive", "active", "gone", "active"] else 1)
