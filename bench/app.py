#!/usr/bin/env python3
"""
bench/app.py — BENCH v2.13 (2026-11-10 00:15 PST: Approve refused on a purged design, 409, audit Medium 2; the Floor counts 07 by its last Etsy state, Low 2). v2.12 (2026-11-02 23:15 PST) — Floor: log tail is the newest log by time; 04-files and 07-published are counted. v2.9 (rev9, 2026-10-24 05:30 PDT) — concept reasons (steer SCOUT) separate from design reasons (steer FORGE/LENS); score scale served to the page
Elanel Agent Factory — the screen you work at.

Serves the queue files as JSON and accepts your decisions. Agents never depend
on this; it is a window onto the files.

Run from ~/elanel-factory with the venv active:
  uvicorn bench.app:app --host 0.0.0.0 --port 8000

Screens:
  /            Approve — cards from queue/01-concepts.json (SCOUT output), keys A/R/S/U
  /designs     Designs — FORGE renders from queue/03-designs.json, per-variant Approve / Fix / Reject + reasons (rev3)
Decision model (rev3, 2026-10-23): three verdicts. approved -> listing; fix -> back to FORGE with reasons (never lost);
hov_rejected -> out, kept as a negative example. Star removed (it was a second yes that did nothing); legacy hov_star reads as approved.
  /floor       Floor   — GPU memory, queue depths, services, tail of a log
Static: /files/designs/<concept_id>/<file>.png  <- out/designs
Later: /numbers (FOREMAN), PO tab (PRESS), content tab (VOICE)
"""

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
HERE = Path(__file__).resolve().parent

import sys
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import locked, update_json   # v2.10: designs lock; v2.11 (2026-11-01): concept decisions locked too

app = FastAPI(title="BENCH", version="1.4")

from bench import auth   # v2.13 (2026-11-09): login, pipeline audit High 1


@app.middleware("http")
async def require_login(request: Request, call_next):
    stop = auth.check(request.url.path, request.headers.get("authorization"), request.client.host if request.client else "?")
    return stop if stop is not None else await call_next(request)

VALID = {"approved", "hov_rejected", "pending_trademark", "hov_star"}          # hov_star accepted for old clients only
VALID_DESIGN = {"approved", "fix", "hov_rejected", "pending_lens"}
REASONS = {   # code -> (group, label). FORGE maps codes to actions; LENS learns from them.
    "typo": ("text", "typo / punctuation"), "broken_word": ("text", "word broken across lines"),
    "text_hidden": ("text", "text covered or cut off"), "text_duplicated": ("text", "text repeated"),
    "typeface": ("look", "typeface"), "composition": ("look", "composition"), "color": ("look", "color"),
    "too_busy": ("look", "too busy"), "too_plain": ("look", "too plain"),
    "generic": ("fit", "too generic"), "off_brief": ("fit", "off-brief"), "wrong_finish": ("fit", "wrong finish (flat/rich)"),
    "wrong_subject": ("fit", "wrong subject"), "needs_svg": ("fit", "needs cut file (svg)"),
    "idea": ("plus", "the idea"), "lettering": ("plus", "the lettering"), "subject": ("plus", "the subject"),
    "attitude": ("plus", "the attitude"), "composition_good": ("plus", "the composition"), "color_good": ("plus", "the color"),
}
CONCEPT_REASONS = {   # for keywords on the Approve page; these steer SCOUT, not FORGE
    "know_buyer": ("plus", "I know this buyer"), "my_line": ("plus", "my product line"), "low_competition": ("plus", "low competition"),
    "big_market": ("plus", "big market"), "seasonal": ("plus", "seasonal, now"), "can_press": ("plus", "I can press this"),
    "generic": ("minus", "too generic"), "tm_risk": ("minus", "trademark risk"), "not_my_niche": ("minus", "not my niche"),
    "price_low": ("minus", "price too low"), "saturated": ("minus", "saturated"), "cant_produce": ("minus", "can't produce it"),
}
SCALE = {   # calibrated on the 2026-10-24 run of 16 keywords; re-cut after a few hundred
    "opportunity": {"formula": "median favorites/day x 1000 / ln(supply)", "bands": [["weak", 0, 0.5], ["modest", 0.5, 1.5], ["solid", 1.5, 3], ["strong", 3, 6], ["hot", 6, None]]},
    "demand": {"formula": "top-quartile favorites/day x 1000", "bands": [["weak", 0, 100], ["modest", 100, 250], ["solid", 250, 500], ["strong", 500, 1000], ["hot", 1000, None]]},
}

(OUT / "designs").mkdir(parents=True, exist_ok=True)
(OUT / "files").mkdir(parents=True, exist_ok=True)
app.mount("/files/designs", StaticFiles(directory=OUT / "designs"), name="designs")
app.mount("/files/files", StaticFiles(directory=OUT / "files"), name="studio_files")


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
NO_CACHE = {"Cache-Control": "no-store, max-age=0"}


@app.get("/")
def approve_page():
    return FileResponse(HERE / "index.html", headers=NO_CACHE)


@app.get("/floor")
def floor_page():
    return FileResponse(HERE / "index.html", headers=NO_CACHE)


@app.get("/designs")
def designs_page():
    return FileResponse(HERE / "index.html", headers=NO_CACHE)


# ---------------------------------------------------------------- api: approve
@app.get("/api/concepts")
def concepts():
    data = read_json(QUEUE / "01-concepts.json", {"generated": None, "queue": []})
    data["reasons"] = CONCEPT_REASONS
    data["scale"] = SCALE
    return data


class Decision(BaseModel):
    concept_id: str
    status: str
    reasons: list[str] = []
    note: str = ""


@app.post("/api/decide")
def decide(d: Decision):
    if d.status not in VALID:
        raise HTTPException(400, f"status must be one of {sorted(VALID)}")
    if d.status == "hov_star":
        d.status = "approved"
    bad = [r for r in d.reasons if r not in CONCEPT_REASONS]
    if bad:
        raise HTTPException(400, f"unknown concept reasons {bad}")
    p = QUEUE / "01-concepts.json"
    hit = None

    def apply(data):                                       # v2.11: fresh read under the shared lock; only this concept changes
        nonlocal hit
        if data is None:
            raise HTTPException(404, "queue/01-concepts.json not found — run SCOUT first")
        for c in data["queue"]:
            if c.get("concept_id") == d.concept_id:
                c["status"] = d.status
                c["reasons"] = d.reasons
                c["note"] = d.note.strip()[:300]
                c["decided_at"] = datetime.now().isoformat(timespec="seconds")
                hit = c
        if not hit:
            raise HTTPException(404, f"concept {d.concept_id} not in queue")

    update_json(p, None, apply)
    # append to the decisions log LENS's taste loop will read later
    log = OUT / "decisions.jsonl"
    with open(log, "a") as f:
        f.write(json.dumps({"ts": hit["decided_at"], "concept_id": d.concept_id, "keyword": hit.get("keyword"),
                            "status": d.status, "reasons": d.reasons, "note": hit["note"]}) + "\n")
    return {"ok": True, "concept": hit}


# ---------------------------------------------------------------- api: designs (FORGE output)
@app.get("/api/designs")
def designs():
    data = read_json(QUEUE / "03-designs.json", {"generated": None, "designs": []})
    for c in data.get("designs", []):                       # legacy: stars read as approved
        for v in c.get("variants", []):
            if v.get("status") == "hov_star":
                v["status"] = "approved"
    data["reasons"] = REASONS
    return data


class DesignDecision(BaseModel):
    concept_id: str
    variant_id: str
    status: str
    reasons: list[str] = []
    note: str = ""


@app.post("/api/design_decide")
def design_decide(d: DesignDecision):
    if d.status == "hov_star":
        d.status = "approved"
    if d.status not in VALID_DESIGN:
        raise HTTPException(400, f"status must be one of {sorted(VALID_DESIGN)}")
    bad = [r for r in d.reasons if r not in REASONS]
    if bad:
        raise HTTPException(400, f"unknown reasons {bad}")
    if d.status == "fix" and not d.reasons:
        raise HTTPException(400, "fix needs at least one reason (FORGE acts on it)")
    p = QUEUE / "03-designs.json"
    with locked(p):                                        # v2.10: read-modify-write under the shared lock
        data = read_json(p, None)
        if data is None:
            raise HTTPException(404, "queue/03-designs.json not found — run FORGE first")
        hit = None
        for c in data["designs"]:
            if c.get("concept_id") != d.concept_id:
                continue
            for v in c.get("variants", []):
                if v.get("variant_id") == d.variant_id:
                    if v.get("purged_at") and d.status == "approved":   # 2026-11-09 (audit Medium 2): only a 512 px thumbnail is left
                        raise HTTPException(409, "this design's full render was purged (tools/purge.py); only a 512 px thumbnail is left, "
                                                 "so it can't be approved. Mark it Fix to have it rendered again")
                    v["status"] = d.status
                    v["reasons"] = d.reasons
                    v["note"] = d.note.strip()[:300]
                    v["decided_at"] = datetime.now().isoformat(timespec="seconds")
                    v.pop("fix_state", None)                   # every decision is a fresh request to FORGE
                    hit = v
        if not hit:
            raise HTTPException(404, f"variant {d.variant_id} not found")
        write_json(p, data)
    with open(OUT / "design-decisions.jsonl", "a") as f:   # LENS taste loop reads this later
        f.write(json.dumps({"ts": hit["decided_at"], "concept_id": d.concept_id, "variant_id": d.variant_id,
                            "name": hit.get("name"), "style": hit.get("style"), "finish": hit.get("finish"),
                            "status": d.status, "reasons": d.reasons, "note": hit["note"]}) + "\n")
    return {"ok": True, "variant": hit}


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
        items = data.get("queue") or data.get("items") or data.get("listings") or data.get("briefs") or data.get("files") or data.get("published") or []
        if "designs" in data:   # 03-designs.json: count variants
            items = [v for c in data["designs"] for v in c.get("variants", [])]
        counts = {}
        for it in items:
            st = it.get("etsy_state") or it.get("status") or it.get("state") or "?"   # v2.12: published records carry a state; v2.13: the last state read from Etsy first (audit Low 2)
            counts[st] = counts.get(st, 0) + 1
        queues[f.name] = {"total": len(items), "by_status": counts, "generated": data.get("generated")}

    demand = sorted(OUT.glob("demand-*.csv"))
    last_scout = demand[-1].name if demand else None

    # services (best effort; systemd user units may not exist yet)
    services = {}
    for unit in ("llama-server", "comfyui", "bench", "foreman.timer"):
        try:
            r = subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True, text=True, timeout=3)
            services[unit] = r.stdout.strip() or "unknown"
        except Exception:
            services[unit] = "unknown"

    # last 30 lines of the newest log, if any
    logs = sorted((ROOT / "out").glob("*.log"), key=lambda p: p.stat().st_mtime)   # v2.12: by time; by name warden-* always won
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


@app.get("/api/report")
def report():
    p = OUT / "reports" / "latest.md"
    return {"text": p.read_text() if p.exists() else "", "mtime": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="minutes") if p.exists() else None}


@app.get("/api/health")
def health():
    return {"ok": True}                 # public: says nothing else
