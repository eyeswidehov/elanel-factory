#!/usr/bin/env python3
"""
bench/app.py — BENCH v2.17 (2026-11-11: /pictures, keep or drop each streetwear picture before a design may use it, agents/picset.py rev2; Hov: "Yes, start pictures"). v2.16 (2026-11-11: /fonts, sort Hov's loose fonts by kind and tap the ones to keep, agents/fontsort.py; Hov: "Yes, build it"). v2.15 (2026-11-10: /spots, tap the paper patches left on splatter art, agents/defringe.py; Hov: "building the BENCH taps"). v2.14 (2026-11-10: the Desk, /desk and /api/desk*, OFFICE's sorted inbox, drafts to Gmail Drafts on Hov's button; nothing is sent). v2.13 (2026-11-10 00:15 PST: Approve refused on a purged design, 409, audit Medium 2; the Floor counts 07 by its last Etsy state, Low 2). v2.12 (2026-11-02 23:15 PST) — Floor: log tail is the newest log by time; 04-files and 07-published are counted. v2.9 (rev9, 2026-10-24 05:30 PDT) — concept reasons (steer SCOUT) separate from design reasons (steer FORGE/LENS); score scale served to the page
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
(OUT / "defringe" / "cache").mkdir(parents=True, exist_ok=True)
app.mount("/files/defringe", StaticFiles(directory=OUT / "defringe" / "cache"), name="defringe")
(OUT / "fonts" / "samples").mkdir(parents=True, exist_ok=True)
app.mount("/files/fontsamples", StaticFiles(directory=OUT / "fonts" / "samples"), name="fontsamples")
(OUT / "picset" / "previews").mkdir(parents=True, exist_ok=True)
app.mount("/files/picpreviews", StaticFiles(directory=OUT / "picset" / "previews"), name="picpreviews")   # v2.17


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


# ---------------------------------------------------------------- the Desk (v2.14, 2026-11-10: OFFICE step 1)
_spot_jobs = {}     # art folder -> the running or finished `defringe.py prepare`


@app.get("/spots")
def spots_page():
    return FileResponse(HERE / "spots.html", headers=NO_CACHE)


@app.get("/api/spots")
def spots_data():
    """Every art folder on the list: its previews, numbered patches and Hov's taps. A folder with new or changed pictures is prepared in the background (CPU only)."""
    import defringe
    rows = []
    for art in defringe.art_folders():
        m = defringe.manifest(art); job = _spot_jobs.get(art); state = "ready" if defringe.is_fresh(art, m) else "preparing"
        if state == "preparing":
            if job is not None and job.poll() not in (None, 0): state = "failed"
            elif job is None or job.poll() == 0:
                log = OUT / "defringe" / "prepare.log"
                with log.open("a") as fh:
                    _spot_jobs[art] = subprocess.Popen([sys.executable, str(ROOT / "agents" / "defringe.py"), "prepare", "--art", art], cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT)
        rows.append({"art": art, "state": state, "pictures": (m or {}).get("pictures", []) if state == "ready" else [], "picks": defringe.read_picks(art) if state == "ready" else {}})
    return JSONResponse({"folders": rows}, headers=NO_CACHE)


class SpotPick(BaseModel):
    art: str
    stem: str
    spots: list[int] = []
    boxes: list[list[float]] = []
    checked: bool = False


@app.post("/api/spots/pick")
def spots_pick(d: SpotPick):
    import defringe
    if d.art not in defringe.art_folders(): raise HTTPException(404, "art folder not on the list")
    try:
        return {"saved": defringe.save_pick(d.art, d.stem, d.spots, d.boxes, d.checked)}
    except KeyError:
        raise HTTPException(404, "picture not found")
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------------------------------------------------------------- Pictures (v2.17, 2026-11-11: agents/picset.py rev2)
@app.get("/pictures")
def pictures_page():
    return FileResponse(HERE / "pictures.html", headers=NO_CACHE)


@app.get("/api/pictures")
def pictures_data(set: str = "", show: str = "todo"):
    """The approve sets with counts; with ?set=, that set's drawn pictures (preview on cream and charcoal, moods, Hov's keep)."""
    import picset
    picks = picset.read_picks(); sets = picset.approval_sets(); out = {"sets": [], "pictures": []}
    for s in sets:
        dr = picset.drawn(s); ks = [(picks.get(f"{s['art']}/{st}") or {}).get("keep") for st, _, _ in dr]
        out["sets"].append({"name": s["name"], "drawn": len(dr), "kept": ks.count(True), "dropped": ks.count(False), "todo": ks.count(None),
                            "subjects": len(s["subjects"]), "from": s.get("from", "")})
    s = next((x for x in sets if x["name"] == set), None)
    if set and not s: raise HTTPException(404, "no such picture set")
    if s:
        want = {"todo": lambda k: k is None, "kept": lambda k: k is True, "dropped": lambda k: k is False, "all": lambda k: True}.get(show)
        if not want: raise HTTPException(400, "show is todo, kept, dropped or all")
        for st, what, moods in picset.drawn(s):
            k = f"{s['art']}/{st}"; keep = (picks.get(k) or {}).get("keep")
            if not want(keep): continue
            pv = OUT / "picset" / "previews" / s["art"] / f"{st}.jpg"
            out["pictures"].append({"key": k, "what": what, "moods": moods, "keep": keep,
                                    "img": f"/files/picpreviews/{s['art']}/{st}.jpg" if pv.exists() else None})
    return JSONResponse(out, headers=NO_CACHE)


class PicturePick(BaseModel):
    key: str
    keep: bool | None = None


@app.post("/api/pictures/pick")
def pictures_pick(d: PicturePick):
    import picset
    if ".." in d.key or not any(d.key.startswith(s["art"] + "/") for s in picset.approval_sets()):
        raise HTTPException(404, "picture not found")
    try:
        return {"saved": picset.save_pick(d.key, d.keep)}
    except KeyError:
        raise HTTPException(404, "picture not found")
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------------------------------------------------------------- Fonts (v2.16, 2026-11-11: agents/fontsort.py)
@app.get("/fonts")
def fonts_page():
    return FileResponse(HERE / "fonts.html", headers=NO_CACHE)


@app.get("/api/fonts")
def fonts_data(kind: str = "", show: str = "todo", offset: int = 0, limit: int = 60):
    """Kinds with counts; with ?kind=, that kind's fonts (its first kind, or its second when Hov has not moved it), newest-judged last."""
    import fontsort
    cat = fontsort.load_catalog(); fams = cat.get("families", {}); picks = fontsort.read_picks()
    def kinds_of(f):
        k = fontsort.kind_of(f, picks); t = f.get("tag") or {}
        return [k] + ([t["second"]] if t.get("second") and not picks.get(f["id"], {}).get("kind") and k not in ("not_letters",) else [])
    groups = {}
    for f in fams.values():
        for n, k in enumerate(kinds_of(f)): groups.setdefault(k, []).append((n, f))
    labels = {**fontsort.KINDS, "unsorted": "not sorted by the model yet", "not_letters": "the model says these are not letters"}
    counts = [{"kind": k, "label": labels.get(k, k), "total": len(v), "kept": sum(1 for _, f in v if picks.get(f["id"], {}).get("keep") is True),
               "judged": sum(1 for _, f in v if picks.get(f["id"], {}).get("keep") is not None)} for k, v in groups.items()]
    order = list(labels)
    counts.sort(key=lambda c: order.index(c["kind"]) if c["kind"] in order else 99)
    out = {"kinds": counts, "kind_names": list(fontsort.KINDS), "tagged": sum("tag" in f for f in fams.values()), "families": len(fams), "fonts": [], "more": False}
    if kind:
        if kind not in groups and kind not in labels: raise HTTPException(404, "unknown kind")
        keep = lambda f: picks.get(f["id"], {}).get("keep")
        want = {"todo": lambda f: keep(f) is None, "kept": lambda f: keep(f) is True, "dropped": lambda f: keep(f) is False, "all": lambda f: True}.get(show)
        if want is None: raise HTTPException(400, "show is todo, kept, dropped or all")
        rows = sorted((r for r in groups.get(kind, []) if want(r[1])), key=lambda r: (r[0], "tag" not in r[1], r[1]["family"].lower()))   # first kind, then fonts the model has seen, then by name
        page = rows[max(offset, 0):max(offset, 0) + max(1, min(limit, 200))]
        out["fonts"] = [{"id": f["id"], "family": f["family"], "styles": len(f.get("members", [])), "look": (f.get("tag") or {}).get("look", ""),
                         "demo": bool((f.get("tag") or {}).get("demo")), "also": n == 1, "keep": picks.get(f["id"], {}).get("keep"),
                         "kind": fontsort.kind_of(f, picks), "sample": f"/files/fontsamples/{f['id']}.png"} for n, f in page]
        out["more"] = offset + len(page) < len(rows); out["count"] = len(rows)
    return JSONResponse(out, headers=NO_CACHE)


class FontPick(BaseModel):
    id: str
    keep: bool | None = None
    kind: str | None = None


@app.post("/api/fonts/pick")
def fonts_pick(d: FontPick):
    import fontsort
    try:
        return {"saved": fontsort.save_pick(d.id, d.keep, d.kind)}
    except KeyError:
        raise HTTPException(404, "font not found")
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/desk")
def desk_page():
    return FileResponse(HERE / "desk.html", headers=NO_CACHE)


@app.get("/api/desk")
def desk_data():
    """OFFICE's sorted inbox (newest first) and the desk notes Hov sees. Bodies are cut to 4,000 characters for the page."""
    import desk
    inbox = read_json(QUEUE / "11-office-inbox.json", {"emails": []}).get("emails", [])
    rows = [{k: e.get(k) for k in ("id", "from", "subject", "date", "snippet", "status", "triage", "draft", "gmail_draft")} | {"body": (e.get("body") or "")[:4000]}
            for e in sorted(inbox, key=lambda e: e.get("fetched_at", ""), reverse=True)]
    return {"emails": rows, "notes": desk.for_agent("hov", unread=False)[-60:]}


class DeskStatus(BaseModel):
    status: str


@app.post("/api/desk/{mid}/status")
def desk_status(mid: str, d: DeskStatus):
    if d.status not in ("done", "skipped", "triaged"):
        raise HTTPException(400, "status must be done, skipped or triaged")
    import office
    if not any(e["id"] == mid for e in office.load()["emails"]):
        raise HTTPException(404, "no such email")
    office.patch(mid, status=d.status, decided_at=datetime.now().isoformat(timespec="seconds"), decided_by="hov")
    return {"ok": True}


class DeskDraft(BaseModel):
    text: str


@app.post("/api/desk/{mid}/gmail")
def desk_to_gmail(mid: str, d: DeskDraft):
    """Hov's button: put the (edited) reply into Gmail Drafts. Nothing is sent; Hov sends from Gmail."""
    import office
    try:
        did = office.to_gmail(mid, d.text)
    except SystemExit as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "gmail_draft": did}


@app.get("/api/health")
def health():
    return {"ok": True}                 # public: says nothing else
