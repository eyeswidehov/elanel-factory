#!/usr/bin/env python3
# test_bench_purged-rev1-2026-11-09.py
# Created 2026-11-09 23:30 PST (pipeline audit Medium 2). BENCH must refuse Approve on a purged design (only its 512 px thumbnail is left);
# Reject and Fix still work. Calls the route function on a scratch queue; the running BENCH and the real queue are not touched.
# Run: .venv/bin/python tests/test_bench_purged.py
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "agents"))
os.environ.setdefault("BENCH_AUTH_FILE", str(Path(tempfile.mkdtemp()) / "auth"))
from fastapi import HTTPException
import bench.app as A
d = Path(tempfile.mkdtemp()); (d / "out").mkdir(); A.QUEUE = d; A.OUT = d / "out"
(d / "03-designs.json").write_text(json.dumps({"designs": [{"concept_id": "c", "variants": [
    {"variant_id": "p", "status": "hov_rejected", "purged_at": "2026-11-07T22:44:00", "file": "c/p.thumb.jpg"},
    {"variant_id": "k", "status": "pending_lens", "file": "c/k.png"}]}]}))
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
try:
    A.design_decide(A.DesignDecision(concept_id="c", variant_id="p", status="approved")); check("purged: approve refused", False)
except HTTPException as e:
    check("purged: approve refused (409)", e.status_code == 409)
st = {v["variant_id"]: v["status"] for v in json.loads((d / "03-designs.json").read_text())["designs"][0]["variants"]}
check("purged: status unchanged", st["p"] == "hov_rejected")
A.design_decide(A.DesignDecision(concept_id="c", variant_id="p", status="fix", reasons=[A.REASONS and list(A.REASONS)[0]]))
check("purged: Fix still allowed (re-render)", json.loads((d / "03-designs.json").read_text())["designs"][0]["variants"][0]["status"] == "fix")
A.design_decide(A.DesignDecision(concept_id="c", variant_id="k", status="approved"))
check("not purged: approve works", json.loads((d / "03-designs.json").read_text())["designs"][0]["variants"][1]["status"] == "approved")
print("ALL PASS" if all(ok) else "FAILED"); sys.exit(0 if all(ok) else 1)
