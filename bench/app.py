#!/usr/bin/env python3
"""
bench/app.py — BENCH v2.28 (2026-12-02: two sides, "/" is the front door bench/home.html and Approve is /approve; Hov: "yes split bench into the two sides"). v2.27 (2026-11-28: true-size preview on /drops, a piece drawn on the garment at its print spec's size; Hov: "ok build the true-size preview"). v2.26 (2026-11-28: "Words for this drop" on /drops and several lines on a candidate request; Hov: "yes build the words box"). v2.25 (2026-11-28: garments on /drops, photos of the blanks ewhaus prints on; Hov: "build garments"). v2.24 (2026-11-28: "Ask for candidates" on /drops, requests Claude fills through Kittl; Hov: "yes build kittl generation into drops"). v2.23 (2026-11-27: Remove on /pictures and /spots, the enlarged picture view, Clear on /shirts; Hov: "if i want something to disappear i want it gone from everywhere"). v2.22 (2026-11-27: references on a drop, a pinboard beside the pieces; Hov: "checkboxes plus a note, and yes build the pinboard now"). v2.21 (2026-11-15: niche briefs and the interview on /drops). v2.20 (2026-11-15: /drops, the ewhaus drop line, agents/drops.py). v2.19 (2026-11-12: /videos, /social, /outlets, /run in bench/hub.py: REEL, SOCIAL, OUTLETS and JOBS; Hov: "let's build the video, the social, and add the other marketplaces"). v2.18 (2026-11-11: /shirts, Hov picks which approved designs become pressed made-to-order listings, agents/hardgoods.py rev1; Hov: "I pick each one on BENCH"). v2.17 (2026-11-11: /pictures, keep or drop each streetwear picture before a design may use it, agents/picset.py rev2; Hov: "Yes, start pictures"). v2.16 (2026-11-11: /fonts, sort Hov's loose fonts by kind and tap the ones to keep, agents/fontsort.py; Hov: "Yes, build it"). v2.15 (2026-11-10: /spots, tap the paper patches left on splatter art, agents/defringe.py; Hov: "building the BENCH taps"). v2.14 (2026-11-10: the Desk, /desk and /api/desk*, OFFICE's sorted inbox, drafts to Gmail Drafts on Hov's button; nothing is sent). v2.13 (2026-11-10 00:15 PST: Approve refused on a purged design, 409, audit Medium 2; the Floor counts 07 by its last Etsy state, Low 2). v2.12 (2026-11-02 23:15 PST) — Floor: log tail is the newest log by time; 04-files and 07-published are counted. v2.9 (rev9, 2026-10-24 05:30 PDT) — concept reasons (steer SCOUT) separate from design reasons (steer FORGE/LENS); score scale served to the page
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
(OUT / "art").mkdir(parents=True, exist_ok=True)
app.mount("/files/art", StaticFiles(directory=OUT / "art"), name="art")   # v2.23: the full-size picture behind /pictures' enlarged view
(OUT / "ewhaus" / "drops").mkdir(parents=True, exist_ok=True)
app.mount("/files/drops", StaticFiles(directory=OUT / "ewhaus" / "drops"), name="drops")   # v2.20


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
def home_page():                                    # v2.28: the front door, one card for each brand
    return FileResponse(HERE / "home.html", headers=NO_CACHE)


@app.get("/approve")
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
            out["pictures"].append({"key": k, "what": what, "moods": moods, "keep": keep, "full": f"/files/art/{k}.png",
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


class PictureRemove(BaseModel):
    key: str
    undo: bool = False


def _picture_art_ok(key: str) -> bool:
    import picset, defringe
    arts = {s["art"] for s in picset.approval_sets()} | set(defringe.art_folders())
    return ".." not in key and key.rpartition("/")[0] in arts


@app.post("/api/pictures/remove")
def pictures_remove(d: PictureRemove):
    """v2.23: a picture Hov does not want leaves every page (picset.remove renames it .rejected.png); undo brings it back."""
    import picset
    if not _picture_art_ok(d.key): raise HTTPException(404, "picture not found")
    try:
        return picset.restore(d.key) if d.undo else picset.remove(d.key)
    except KeyError:
        raise HTTPException(404, "picture not found")


class PictureSet(BaseModel):
    set: str


@app.post("/api/pictures/remove-dropped")
def pictures_remove_dropped(d: PictureSet):
    """v2.23: every dropped picture of one set is removed."""
    import picset
    try:
        return picset.remove_dropped(d.set)
    except KeyError:
        raise HTTPException(404, "no such picture set")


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


# ---------------------------------------------------------------- Shirts (v2.18, 2026-11-11: agents/hardgoods.py rev1)
(OUT / "hardgoods").mkdir(parents=True, exist_ok=True)
app.mount("/files/hardgoods", StaticFiles(directory=OUT / "hardgoods"), name="hardgoods")


@app.get("/shirts")
def shirts_page():
    return FileResponse(HERE / "shirts.html", headers=NO_CACHE)


@app.get("/api/shirts")
def shirts_data(niche: str = "", show: str = "all"):
    """Approved single designs with Hov's shirt picks and, for each pick, the built listing's state. Nothing here talks to Etsy."""
    import hardgoods
    if show not in ("all", "picked", "todo", "cleared"): raise HTTPException(400, "show is all, picked, todo or cleared")
    C = hardgoods.cfg(); picks = hardgoods.read_picks(); have = {r["variant_id"]: r for r in hardgoods.read_listings()}
    prods = [{"key": k, "button": P["button"], "label": P["label"], "price": P["price"], "ship": P["shipping"]["charge"]} for k, P in C["products"].items()]
    rows, niches, total = [], {}, 0
    for d, v in hardgoods.designs():
        n = d.get("niche") or "default"; row = picks.get(v["variant_id"]) or {}; picked = any(row.get(k) for k in C["products"])
        cleared = bool(row.get("cleared")) and not picked                # v2.23: cleared designs show only under Cleared
        if cleared != (show == "cleared"): continue
        niches[n] = niches.get(n, 0) + 1; total += 1
        if (niche and n != niche) or (show == "picked" and not picked) or (show == "todo" and picked): continue
        items = {}
        for k, P in C["products"].items():
            rec = have.get(hardgoods.lid(v["variant_id"], k)) if row.get(k) else None
            if rec and rec.get("status") == "withdrawn": rec = None
            pr = [r["price"] for r in ((rec or {}).get("variations") or {}).get("products", [])]
            items[k] = {"on": bool(row.get(k)), "cant": hardgoods.can_make(v, P), "status": (rec or {}).get("status"), "colors": (rec or {}).get("colors") or [],
                        "holds": (rec or {}).get("holds") or [], "prices": [min(pr), max(pr)] if pr else None,
                        "mockups": ["/files/" + m for m in ((rec or {}).get("files") or {}).get("mockups", [])]}
        rows.append({"variant_id": v["variant_id"], "phrase": hardgoods.phrase(v), "niche": n, "pair": hardgoods.is_pair(v["files"]), "cleared": cleared,
                     "img": "/files/" + str(v.get("file") or ""), "items": items})
    return JSONResponse({"products": prods, "niches": [{"name": k, "count": c} for k, c in sorted(niches.items())], "total": total, "designs": rows,
                         "counts": hardgoods.counts(), "require_photo": bool(C.get("require_real_photo", True))}, headers=NO_CACHE)


class ShirtPick(BaseModel):
    variant_id: str
    product: str
    on: bool


def shirts_build(variant_id: str):
    """Build (or withdraw) that design's listing records in the background: CPU only, a few seconds; log out/hardgoods/build.log."""
    log = open(OUT / "hardgoods" / "build.log", "a")
    subprocess.Popen([sys.executable, str(ROOT / "agents" / "hardgoods.py"), "build", "--variant", variant_id], stdout=log, stderr=subprocess.STDOUT, cwd=str(ROOT))


@app.post("/api/shirts/pick")
def shirts_pick(d: ShirtPick):
    import hardgoods
    C = hardgoods.cfg()
    if d.product not in C["products"]: raise HTTPException(400, "no such product")
    v = next((v for _, v in hardgoods.designs() if v["variant_id"] == d.variant_id), None)
    if v is None: raise HTTPException(404, "not an approved single design")
    why = hardgoods.can_make(v, C["products"][d.product])
    if d.on and why: raise HTTPException(400, why)
    row = hardgoods.save_pick(d.variant_id, d.product, d.on)
    shirts_build(d.variant_id)
    return {"saved": row}


class ShirtClear(BaseModel):
    variant_id: str
    on: bool = True


@app.post("/api/shirts/clear")
def shirts_clear(d: ShirtClear):
    """v2.23: a design Hov does not want as a shirt leaves the list (hardgoods.clear); on=false puts it back."""
    import hardgoods
    try:
        return {"saved": hardgoods.clear(d.variant_id, d.on)}
    except KeyError:
        raise HTTPException(404, "not an approved single design")
    except ValueError as e:
        raise HTTPException(400, str(e))


class ShirtClearMany(BaseModel):
    variant_ids: list[str]


@app.post("/api/shirts/clear-many")
def shirts_clear_many(d: ShirtClearMany):
    """v2.23: every listed design that is not picked leaves /shirts in one go."""
    import hardgoods
    return hardgoods.clear_many(d.variant_ids)


# ---------------------------------------------------------------- Videos, Social, Outlets, Run (v2.19, 2026-11-12: bench/hub.py)
from bench import hub
hub.attach(app)


# ---------------------------------------------------------------- Drops (v2.20, 2026-11-15: agents/drops.py, the ewhaus drop line)
@app.get("/drops")
def drops_page():
    return FileResponse(HERE / "drops.html", headers=NO_CACHE)


def _drop_url(rel: str | None) -> str | None:
    pre = "out/ewhaus/drops/"
    return "/files/drops/" + rel[len(pre):] if rel and rel.startswith(pre) else None


@app.get("/api/drops")
def drops_data(drop: str = ""):
    """Every drop's summary; with ?drop=, its pieces (preview, verdict, notes, spec, DTF files, holds) and the settings the page needs."""
    import drops as D
    data = D.read(); C = D.cfg()
    out = {"drops": [D.summary(d) for d in data["drops"]], "niches": D.niches(), "blanks": list(C["blanks"]),
           "locations": {k: v["label"] for k, v in C["locations"].items()},
           "questions": D.questions(), "briefs": {n: D.read_brief(n) for n in D.niches()},   # v2.21
           "takes": D.ref_takes(),
           "garments": [{**{k: g.get(k) for k in ("garment_id", "color", "side", "blank", "from", "px", "tone", "fit")}, "img": _drop_url(g.get("preview"))}
                        for g in data.get("garments") or []],                               # v2.25
           "placement": D.placement(), "blank_sizes": D.blank_sizes(), "preview_size": C.get("preview_size") or ""}   # v2.27
    kittl = D.kittl_cfg()                                                                     # v2.24                                                            # v2.22
    if drop:
        try:
            d = D.find(data, drop)
        except KeyError:
            raise HTTPException(404, "no such drop")
        out["drop"] = {**D.summary(d), "words_file": d["words_file"], "requests": D.requests_view(d), "kittl": kittl,
                       "words": [{"text": l, "never": [t for t, _ in D.text_never(l)]} for l in D.drop_words(d)],   # v2.26
                       "refs": [{**{k: r.get(k) for k in ("ref_id", "from", "px", "note", "take", "added_at")}, "img": _drop_url(r.get("preview"))}
                                for r in d.get("refs") or []], "pieces": [
            {**{k: p.get(k) for k in ("piece_id", "source", "from", "px", "transparent", "verdict", "note", "notes", "spec", "ocr_checked", "request", "bbox")},
             "img": _drop_url(p.get("preview")), "hold": D.piece_hold(p), "gaps": D.spec_gaps(p),
             "production": [D.production(pr) for pr in (p.get("spec") or {}).get("prints") or []],
             "dtf": [{**f, "url": _drop_url(f["file"])} for f in p.get("dtf") or []]} for p in d["pieces"]]}
    return JSONResponse(out, headers=NO_CACHE)


def _drops_call(fn, *a, **k):
    try:
        return fn(*a, **k)
    except KeyError as e:
        raise HTTPException(404, str(e.args[0] if e.args else e))
    except ValueError as e:
        raise HTTPException(400, str(e))


class DropNew(BaseModel):
    title: str
    niche: str
    story: str


@app.post("/api/drops/new")
def drops_new(b: DropNew):
    import drops as D
    return {"drop": _drops_call(D.new_drop, b.title, b.niche, b.story, by="bench")["drop_id"]}


@app.post("/api/drops/upload")
async def drops_upload(request: Request, drop: str, name: str, kind: str = "piece"):
    """The image is the raw request body (no form library needed). Saved to a temp file, then added like `drops.py add`
    (kind=piece) or `drops.py ref` (kind=ref, v2.22: a reference, never printed or judged)."""
    if kind not in ("piece", "ref", "garment"):
        raise HTTPException(400, "kind is piece, ref or garment")
    import drops as D, tempfile
    body = await request.body()
    if not body or len(body) > 80 * 1024 * 1024:
        raise HTTPException(400, "send one image, up to 80 MB")
    ext = Path(name).suffix.lower()
    if ext not in D.IMAGE_EXT or "/" in name or ".." in name:
        raise HTTPException(400, "a png, jpg or webp")
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / ("upload" + ext); f.write_bytes(body)
        if kind == "garment":                                    # v2.25: brand-wide, the drop is not used
            return {"garment": _drops_call(D.add_garment, f, "", "front", None, name)["garment_id"]}
        if kind == "ref":
            return {"ref": _drops_call(D.add_ref, drop, f, "", None, name)["ref_id"]}
        p = _drops_call(D.add_piece, drop, f, "hov", "", None, name)
    return {"piece": p["piece_id"], "hold": D.piece_hold(p)}


class DropRef(BaseModel):
    drop: str
    ref: str
    note: str | None = None
    take: list[str] | None = None


@app.post("/api/drops/ref")
def drops_ref(b: DropRef):
    """v2.22: what Hov likes about a reference, and what to take from it."""
    import drops as D
    r = _drops_call(D.set_ref, b.drop, b.ref, b.note, b.take)
    return {"ref": r["ref_id"], "note": r["note"], "take": r["take"]}


class DropRefOnly(BaseModel):
    drop: str
    ref: str


@app.post("/api/drops/ref/remove")
def drops_ref_remove(b: DropRefOnly):
    """v2.22: takes a reference off the pinboard (its files move to the drop's removed/ folder)."""
    import drops as D
    return {"removed": _drops_call(D.remove_ref, b.drop, b.ref)["ref_id"]}


class DropPiece(BaseModel):
    drop: str
    piece: str


@app.post("/api/drops/toref")
def drops_toref(b: DropPiece):
    """v2.22: a piece that was really a reference moves to the references."""
    import drops as D
    return {"ref": _drops_call(D.piece_to_ref, b.drop, b.piece)["ref_id"]}


class DropBrief(BaseModel):
    niche: str
    fields: dict[str, str]


@app.post("/api/drops/brief")
def drops_brief(b: DropBrief):
    """v2.21: save some fields of a niche's brief (the form saves all, the interview one at a time). A new niche is made by its first save."""
    import drops as D
    return {"brief": _drops_call(D.save_brief, b.niche, b.fields, by="bench")}


class DropWords(BaseModel):
    drop: str
    lines: list[str]


@app.post("/api/drops/words")
def drops_words(b: DropWords):
    """v2.26: Hov's phrases for a drop, one a line (ewhaus/words/<drop>.txt; the earlier file is kept in the drop's words-history/)."""
    import drops as D
    L = _drops_call(D.set_words, b.drop, b.lines)
    return {"words": [{"text": l, "never": [t for t, _ in D.text_never(l)]} for l in L]}


class DropGarment(BaseModel):
    garment: str
    color: str | None = None
    side: str | None = None
    blank: str | None = None


@app.post("/api/drops/garment")
def drops_garment(b: DropGarment):
    """v2.25: the color (as Hov calls it), side and blank of a garment photo."""
    import drops as D
    g = _drops_call(D.set_garment, b.garment, b.color, b.side, b.blank)
    return {"garment": g["garment_id"], "color": g["color"], "side": g["side"], "blank": g["blank"]}


class DropGarmentOnly(BaseModel):
    garment: str


@app.post("/api/drops/garment/remove")
def drops_garment_remove(b: DropGarmentOnly):
    """v2.25: takes a garment off every page (its files move to _garments/removed/)."""
    import drops as D
    return {"removed": _drops_call(D.remove_garment, b.garment)["garment_id"]}


class DropRequest(BaseModel):
    drop: str
    refs: list[str] = []
    words: str = ""
    ask: str = ""
    count: int = 3
    garment: str = ""
    lines: list[str] = []
    mode: str = "each"


@app.post("/api/drops/request")
def drops_request(b: DropRequest):
    """v2.24: Hov asks for candidates made from references. Only records the request: Claude makes the images in a session (Kittl connector)."""
    import drops as D
    return {"request": _drops_call(D.request, b.drop, b.refs, b.words, b.ask, b.count, by="bench", garment=b.garment, lines=b.lines, mode=b.mode)}


class DropRequestOnly(BaseModel):
    drop: str
    request: str


@app.post("/api/drops/request/cancel")
def drops_request_cancel(b: DropRequestOnly):
    import drops as D
    return {"cancelled": _drops_call(D.cancel_request, b.drop, b.request)["req_id"]}


class DropVerdict(BaseModel):
    drop: str
    piece: str
    verdict: str | None = None
    note: str = ""


@app.post("/api/drops/verdict")
def drops_verdict(b: DropVerdict):
    import drops as D
    return {"verdict": _drops_call(D.set_verdict, b.drop, b.piece, b.verdict, b.note)["verdict"]}


class DropNote(BaseModel):
    drop: str
    piece: str
    text: str


@app.post("/api/drops/note")
def drops_note(b: DropNote):
    import drops as D
    return {"note": _drops_call(D.add_note, b.drop, b.piece, b.text)["note"]}


class DropSpec(BaseModel):
    drop: str
    piece: str
    prints: list[dict]
    colors: list[str] = []
    blank: str | None = None


@app.post("/api/drops/spec")
def drops_spec(b: DropSpec):
    import drops as D
    return {"spec": _drops_call(D.set_spec, b.drop, b.piece, b.prints, b.colors, b.blank)["spec"]}


class DropOnly(BaseModel):
    drop: str
    piece: str | None = None


@app.post("/api/drops/export")
def drops_export(b: DropOnly):
    import drops as D
    return {"made": _drops_call(D.export, b.drop, b.piece)}


@app.post("/api/drops/release")
def drops_release(b: DropOnly):
    import drops as D
    return {"released_at": _drops_call(D.release, b.drop)["released_at"]}


@app.get("/api/health")
def health():
    return {"ok": True}                 # public: says nothing else
