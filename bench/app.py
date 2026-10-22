#!/usr/bin/env python3
"""
bench/app.py — BENCH v1 (rev1, 2026-10-22 00:40 PDT)
Elanel Agent Factory — the screen you work at.

Serves the queue files as JSON and accepts your decisions. Agents never depend
on this; it is a window onto the files.

Run from ~/elanel-factory with the venv active:
  uvicorn bench.app:app --host 0.0.0.0 --port 8000

Screens (v1):
  /            Approve — cards from queue/01-concepts.json (SCOUT output), keys A/R/S
  /floor       Floor   — GPU memory, queue depths, last SCOUT run, tail of a log
Later: /numbers (FOREMAN), PO tab (PRESS), content tab (VOICE)
"""

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
HERE = Path(__file__).resolve().parent

app = FastAPI(title="BENCH", version="1.0")

VALID = {"approved", "hov_rejected", "hov_star", "pending_trademark"}


# ---------------------------------------------------------------- helpers
def read_json(p: Path, default):
    try:
        return json.loads(p.read_text())
    except FileNotFoundError:
        return default


def write_json(p: Path, data):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(p)


def sysfs_gb(path: str) -> float | None:
    try:
        return round(int(Path(path).read_text()) / 1073741824, 1)
    except Exception:
        return None


# ---------------------------------------------------------------- pages
@app.get("/")
def approve_page():
    return FileResponse(HERE / "index.html")


@app.get("/floor")
def floor_page():
    return FileResponse(HERE / "index.html")


# ---------------------------------------------------------------- api: approve
@app.get("/api/concepts")
def concepts():
    data = read_json(QUEUE / "01-concepts.json", {"generated": None, "queue": []})
    return data


class Decision(BaseModel):
    concept_id: str
    status: str


@app.post("/api/decide")
def decide(d: Decision):
    if d.status not in VALID:
        raise HTTPException(400, f"status must be one of {sorted(VALID)}")
    p = QUEUE / "01-concepts.json"
    data = read_json(p, None)
    if data is None:
        raise HTTPException(404, "queue/01-concepts.json not found — run SCOUT first")
    hit = None
    for c in data["queue"]:
        if c.get("concept_id") == d.concept_id:
            c["status"] = d.status
            c["decided_at"] = datetime.now().isoformat(timespec="seconds")
            hit = c
    if not hit:
        raise HTTPException(404, f"concept {d.concept_id} not in queue")
    write_json(p, data)
    # append to the decisions log LENS's taste loop will read later
    log = OUT / "decisions.jsonl"
    with open(log, "a") as f:
        f.write(json.dumps({"ts": hit["decided_at"], "concept_id": d.concept_id,
                            "keyword": hit.get("keyword"), "status": d.status}) + "\n")
    return {"ok": True, "concept": hit}


# ---------------------------------------------------------------- api: floor
@app.get("/api/floor")
def floor():
    gtt_total = sysfs_gb("/sys/class/drm/card1/device/mem_info_gtt_total")
    gtt_used = sysfs_gb("/sys/class/drm/card1/device/mem_info_gtt_used")
    vram_used = sysfs_gb("/sys/class/drm/card1/device/mem_info_vram_used")
    try:
        busy = int(Path("/sys/class/drm/card1/device/gpu_busy_percent").read_text())
    except Exception:
        busy = None

    queues = {}
    for f in sorted(QUEUE.glob("*.json")):
        data = read_json(f, {})
        items = data.get("queue") or data.get("items") or []
        counts = {}
        for it in items:
            counts[it.get("status", "?")] = counts.get(it.get("status", "?"), 0) + 1
        queues[f.name] = {"total": len(items), "by_status": counts, "generated": data.get("generated")}

    demand = sorted(OUT.glob("demand-*.csv"))
    last_scout = demand[-1].name if demand else None

    # services (best effort; systemd user units may not exist yet)
    services = {}
    for unit in ("llama-server", "comfyui", "bench"):
        try:
            r = subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True, text=True, timeout=3)
            services[unit] = r.stdout.strip() or "unknown"
        except Exception:
            services[unit] = "unknown"

    # last 30 lines of the newest log, if any
    logs = sorted((ROOT / "out").glob("*.log"))
    tail = []
    if logs:
        try:
            tail = logs[-1].read_text().splitlines()[-30:]
        except Exception:
            pass

    return {
        "now": datetime.now().isoformat(timespec="seconds"),
        "gpu": {"busy_pct": busy, "gtt_used_gb": gtt_used, "gtt_total_gb": gtt_total, "vram_used_gb": vram_used},
        "queues": queues,
        "last_scout_csv": last_scout,
        "services": services,
        "log_tail": tail,
    }


@app.get("/api/health")
def health():
    return {"ok": True, "root": str(ROOT)}
