"""
bench/hub.py rev2 — 2026-11-12 PST — rev2: BENCH v2.20 /control, the switches and "What to make" (agents/controls.py, agents/direction.py). rev1: BENCH v2.19: Videos, Social, Outlets and Run (Hov 2026-11-11: "let's build the video, the social, and add the
other marketplaces"; "i have no way of selecting anything unless i am speaking with you").

One router, attached by bench/app.py with `hub.attach(app)`, so the login middleware covers it. Every number and state here is read from the
factory's own files at request time; nothing is a placeholder. Nothing here talks to Etsy or to any other outside service.

  /videos   keep or redo each design's video (agents/reel.py); kept listing videos go to Etsy only through `reel.py etsy --apply`
  /social   approve, edit or discard post kits (agents/social.py); mark a post as posted by hand; no platform is connected
  /outlets  the register of places to sell (config/outlets.yaml), want / skip per outlet, the upload packs built (agents/outlets.py)
  /run      start and stop the listed jobs, halt everything (agents/jobs.py)
"""
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; OUT = ROOT / "out"; QUEUE = ROOT / "queue"
NO_CACHE = {"Cache-Control": "no-store, max-age=0"}
router = APIRouter()


def attach(app):
    for name in ("social", "outlets"):
        (OUT / name).mkdir(parents=True, exist_ok=True)
        app.mount(f"/files/{name}", StaticFiles(directory=OUT / name), name=f"hub_{name}")
    app.mount("/files/refs", StaticFiles(directory=ROOT / "refs"), name="hub_refs")              # rev2: the reference images, for /control
    app.include_router(router)


def _page():
    return FileResponse(HERE / "hub.html", headers=NO_CACHE)


for _p in ("/videos", "/social", "/outlets", "/run", "/control"):
    router.add_api_route(_p, _page, methods=["GET"], include_in_schema=False)


def _cards():
    for d in json.loads((QUEUE / "03-designs.json").read_text())["designs"]:
        for v in d.get("variants", []): yield d, v


def _published() -> dict:
    p = QUEUE / "07-published.json"
    return {x.get("variant_id"): x for x in (json.loads(p.read_text()).get("published", []) if p.exists() else []) if x.get("listing_id")}


def _url(rel) -> str | None:
    """A path under out/ as a BENCH link, or None when the file is gone."""
    return "/files/" + str(rel) if rel and (OUT / str(rel)).exists() else None


# ---------------------------------------------------------------- Videos
@router.get("/api/hub/videos")
def videos_data(show: str = "todo", offset: int = 0, limit: int = 12):
    want = {"todo": lambda v: v is None, "keep": lambda v: v == "keep", "redo": lambda v: v == "redo", "all": lambda v: True}.get(show)
    if not want: raise HTTPException(400, "show is todo, keep, redo or all")
    pub = _published(); rows = []; counts = {"todo": 0, "keep": 0, "redo": 0, "no_video": 0, "on_etsy": 0}
    for d, v in _cards():
        if v.get("status") not in ("approved", "hov_star"): continue
        vid = v.get("video") or {}
        if not vid.get("listing") or not _url(vid["listing"]):
            counts["no_video"] += 1 if (v.get("files") or {}).get("card") else 0; continue
        ver = vid.get("verdict"); counts[ver or "todo"] += 1
        p = pub.get(v["variant_id"]) or {}; on = (p.get("video") or {}).get("made_at") == vid.get("at")
        counts["on_etsy"] += 1 if on else 0
        if want(ver):
            rows.append({"variant_id": v["variant_id"], "phrase": v.get("text") or v.get("name") or "", "niche": d.get("niche") or "",
                         "listing": _url(vid["listing"]), "vertical": _url(vid.get("vertical")), "seconds": vid.get("seconds"), "at": vid.get("at"),
                         "verdict": ver, "note": vid.get("note") or "", "etsy_state": p.get("etsy_state"), "listing_id": p.get("listing_id"), "on_etsy": on})
    rows.sort(key=lambda r: r["at"] or "", reverse=True)
    return JSONResponse({"counts": counts, "total": len(rows), "videos": rows[offset:offset + max(1, min(limit, 48))]}, headers=NO_CACHE)


class VideoVerdict(BaseModel):
    variant_id: str
    verdict: str | None = None
    note: str = ""


@router.post("/api/hub/videos/verdict")
def videos_verdict(d: VideoVerdict):
    import reel
    try: return {"saved": reel.set_verdict(d.variant_id, d.verdict, d.note)}
    except KeyError: raise HTTPException(404, "no video for that design")
    except ValueError as e: raise HTTPException(400, str(e))


# ---------------------------------------------------------------- Social
@router.get("/api/hub/social")
def social_data(show: str = "draft"):
    import social
    if show not in (*social.STATUSES, "all"): raise HTTPException(400, "show is draft, approved, discarded or all")
    c = social.cfg(); posts = social.read_posts(); counts = {s: sum(1 for p in posts if p.get("status") == s) for s in social.STATUSES}
    counts["posted"] = sum(1 for p in posts if p.get("posted")); rows = []
    for p in reversed(posts):
        if show != "all" and p.get("status") != show: continue
        a = p.get("assets") or {}
        rows.append({**{k: p.get(k) for k in ("id", "variant_id", "niche", "listing_id", "url", "phrase", "status", "captions", "posted", "made_at", "words_by", "edited")},
                     "portrait": _url(a.get("portrait")), "pin": _url(a.get("pin")), "video": _url(a.get("video"))})
    return JSONResponse({"platforms": c["platforms"], "limits": c["limits"], "counts": counts, "waiting": len(social.candidates()), "posts": rows}, headers=NO_CACHE)


class SocialChange(BaseModel):
    id: str
    status: str | None = None
    key: str | None = None
    text: str | None = None
    platform: str | None = None
    url: str = ""
    undo: bool = False


@router.post("/api/hub/social/change")
def social_change(d: SocialChange):
    """One change to one post: its status, one caption, or a posted mark. The post is returned as saved."""
    import social
    try:
        if d.status is not None: p = social.set_status(d.id, d.status)
        elif d.key is not None: p = social.set_caption(d.id, d.key, d.text or "")
        elif d.platform is not None: p = social.set_posted(d.id, d.platform, d.url, d.undo)
        else: raise HTTPException(400, "nothing to change")
    except KeyError: raise HTTPException(404, "no such post")
    except ValueError as e: raise HTTPException(400, str(e))
    return {"saved": {k: p.get(k) for k in ("id", "status", "captions", "posted", "edited")}}


# ---------------------------------------------------------------- Outlets
@router.get("/api/hub/outlets")
def outlets_data():
    import outlets
    try: R = outlets.register()
    except Exception as e: raise HTTPException(500, f"config/outlets.yaml cannot be read: {str(e)[:200]}")
    picks = outlets.read_picks(); rows = []
    for o in R["outlets"]:
        rows.append({**{k: o.get(k) for k in ("id", "name", "line", "built", "verdict", "fit", "fees", "ai", "ai_note", "route", "route_note", "entry", "pack", "src", "unverified")},
                     "want": (picks.get(o["id"]) or {}).get("want"), "packs": len(list((OUT / "outlets" / o["id"]).glob("*/pack.json"))) if o["pack"] != "none" else 0})
    return JSONResponse({"meta": R["meta"], "outlets": rows, "packable": len(outlets.packable())}, headers=NO_CACHE)


class OutletPick(BaseModel):
    id: str
    want: bool | None = None


@router.post("/api/hub/outlets/pick")
def outlets_pick(d: OutletPick):
    import outlets
    try: return {"saved": outlets.save_pick(d.id, d.want)}
    except KeyError: raise HTTPException(404, "no such outlet")


@router.get("/api/hub/outlets/packs")
def outlets_packs(id: str, offset: int = 0, limit: int = 20):
    import outlets
    if id not in {o["id"] for o in outlets.register()["outlets"]}: raise HTTPException(404, "no such outlet")
    rows = outlets.packs(id); out = []
    for r in rows[offset:offset + max(1, min(limit, 60))]:
        base = "/files/" + r["folder"]
        out.append({"title": r["title"], "price": r.get("price"), "made_at": r.get("made_at"), "listing": base + "/listing.txt",
                    "files": [base + "/files/" + n for n in r.get("files", [])], "photos": [base + "/photos/" + n for n in r.get("photos", [])]})
    return JSONResponse({"total": len(rows), "packs": out, "sheet": f"/files/outlets/{id}/sheet.csv" if (OUT / "outlets" / id / "sheet.csv").exists() else None}, headers=NO_CACHE)


# ---------------------------------------------------------------- Run
@router.get("/api/hub/jobs")
def jobs_data():
    import jobs
    return JSONResponse({"jobs": [{"name": k, "label": J["label"], "what": J["what"], "station": J["station"], "limit_min": J["limit_min"],
                                   "params": [{"key": pk, **{x: ps.get(x) for x in ("label", "min", "max", "default")}, "choices": _choices(ps)} for pk, ps in (J.get("params") or {}).items()]}
                                  for k, J in jobs.JOBS.items()],
                         "runs": list(reversed(jobs.runs()))[:15], "cycle_running": jobs.cycle_running(), "next_cycle": jobs.next_cycle()}, headers=NO_CACHE)


class JobStart(BaseModel):
    name: str
    params: dict | None = None


class JobId(BaseModel):
    id: str


@router.post("/api/hub/jobs/start")
def jobs_start(d: JobStart):
    import jobs
    try: return {"run": jobs.start(d.name, d.params, by="bench")}
    except ValueError as e: raise HTTPException(400, str(e))


@router.post("/api/hub/jobs/stop")
def jobs_stop(d: JobId):
    import jobs
    try: return {"run": jobs.stop(d.id)}
    except KeyError: raise HTTPException(404, "no such run")


@router.post("/api/hub/jobs/halt")
def jobs_halt():
    import jobs
    return {"halt": jobs.halt(by="bench")}


@router.post("/api/hub/cycle/start")
def cycle_start():
    """rev3: Run a cycle now (Hov 2026-11-12). The same unit the timer starts; refused while a cycle or a job runs."""
    import jobs
    try: return {"cycle": jobs.start_cycle(by="bench")}
    except ValueError as e: raise HTTPException(409, str(e))


@router.get("/api/hub/jobs/log")
def jobs_log(id: str):
    import jobs
    try: return JSONResponse({"log": jobs.tail(id, 60)}, headers=NO_CACHE)
    except KeyError: raise HTTPException(404, "no such run")


def _choices(ps):
    c = ps.get("choices")
    if c == "word_niches":
        import direction
        return direction.niches()
    return list(c) if c else None


# ---------------------------------------------------------------- Control (rev2)
def _last_cycle() -> dict:
    p = OUT / "reports" / "latest.md"
    if not p.exists(): return {}
    lines = p.read_text().splitlines()
    head = next((l.lstrip("# ") for l in lines if l.startswith("# FOREMAN report")), "")
    import re as _re
    failed = []
    for l in lines:
        m = _re.match(r"- \*\*STEP (\w+): `([^`]+)`", l)
        if m: failed.append(f"{m.group(2).split(' --')[0]}: {m.group(1).lower()}")
        elif "CYCLE DID NOT FINISH" in l: failed.append("the cycle did not finish")
    return {"head": head.replace("FOREMAN report — ", ""), "problems": failed[:6]}


def _ready_not_on_etsy() -> int:
    p = QUEUE / "05-listings.json"
    if not p.exists(): return 0
    on = set(_published())
    return sum(1 for l in json.loads(p.read_text()).get("listings", []) if l.get("status") == "ready" and l.get("variant_id") and l["variant_id"] not in on)


@router.get("/api/hub/control")
def control_data():
    import controls, foreman, picset, direction
    vals = {k: controls.value(k) for k in controls.CONTROLS}
    timer = controls.timer_state()
    nxt = ""
    try:
        from datetime import datetime as _dt
        import subprocess as _sp
        r = _sp.run(["date", "-d", timer["next"], "+%Y-%m-%d"], capture_output=True, text=True, timeout=5) if timer.get("next") and timer["next"] != "n/a" else None
        nxt = r.stdout.strip() if r and r.returncode == 0 else ""
    except Exception: pass
    only = vals.get("typeset_only") or {}
    if only and str(only.get("cycle")) == nxt: tniche = only.get("niche")
    else:
        try: tniche = foreman.typeset_niche()
        except Exception: tniche = ""
    per = vals.get("typeset_per_niche") or {}                                # from the values shown, so the preview matches the switches
    count = (per.get(tniche, vals["typeset_per_night"]) if vals["typeset"] else 0) if tniche else 0
    try:
        c = picset.load(); off = set(vals.get("sets_off") or [])
        pics = sum(min(vals["per_set_per_night"], len(picset.todo(st))) for st in c["sets"] if st["name"] not in off) if vals["picture_sets"] else 0
    except Exception: pics = None
    try: scout_due = foreman.scout_due()
    except Exception as e: scout_due = (False, str(e)[:120])
    sets = []
    for st in picset.load().get("sets", []):
        try: left = len(picset.todo(st))
        except Exception: left = None
        sets.append({"name": st["name"], "niche": st.get("niche"), "left": left})
    return JSONResponse({"values": vals, "limits": {k: c[3] for k, c in controls.CONTROLS.items()}, "niches": direction.niches(), "sets": sets,
                         "timer": timer, "next_cycle_date": nxt, "cycle_running": __import__("jobs").cycle_running(), "last": _last_cycle(),
                         "tonight": {"typeset_niche": tniche if count else "", "typeset_count": count, "pictures": pics,
                                     "drafts_max": vals["max_new_drafts_per_night"] if vals["auto_draft"] else 0, "ready_listings": _ready_not_on_etsy(),
                                     "scout": {"due": bool(scout_due[0]), "why": scout_due[1]}},
                         "changes": controls.changes(15)}, headers=NO_CACHE)


class ControlSet(BaseModel):
    key: str
    value: object = None


@router.post("/api/hub/control/set")
def control_set(d: ControlSet):
    import controls
    try: return {"saved": controls.set_value(d.key, d.value, by="bench")}
    except ValueError as e: raise HTTPException(400, str(e))


class TimerSet(BaseModel):
    on: bool


@router.post("/api/hub/control/timer")
def control_timer(d: TimerSet):
    import controls
    try: return {"timer": controls.timer(d.on, by="bench")}
    except ValueError as e: raise HTTPException(400, str(e))


@router.get("/api/hub/direction")
def direction_data(niche: str = "streetwear"):
    import direction
    try: o = direction.overview(niche)
    except ValueError as e: raise HTTPException(404, str(e))
    return JSONResponse({**o, "niches": direction.niches(), "sources": direction.SOURCES}, headers=NO_CACHE)


class RefMark(BaseModel):
    key: str
    status: str | None = None
    note: str = ""
    kind: str | None = None
    set_kind: bool = False                                                   # rev3: true = this call sets the kind tag, not Build/Skip


@router.post("/api/hub/direction/ref")
def direction_ref(d: RefMark):
    import direction
    try: return {"saved": direction.mark_kind(d.key, d.kind) if d.set_kind else direction.mark_ref(d.key, d.status, d.note)}
    except ValueError as e: raise HTTPException(400, str(e))


class Find(BaseModel):
    niche: str
    text: str
    source: str = ""


@router.post("/api/hub/direction/find")
def direction_find(d: Find):
    import direction
    try: return {"added": direction.add_find(d.niche, d.text, d.source)}
    except ValueError as e: raise HTTPException(400, str(e))


class IdeaDecision(BaseModel):
    ids: list[str]
    status: str


@router.post("/api/hub/direction/ideas")
def direction_ideas(d: IdeaDecision):
    import direction
    try: return {"changed": direction.decide(d.ids, d.status)}
    except ValueError as e: raise HTTPException(400, str(e))


class NicheOnly(BaseModel):
    niche: str


@router.post("/api/hub/direction/add")
def direction_add(d: NicheOnly):
    import direction
    try: return direction.add_approved(d.niche)
    except ValueError as e: raise HTTPException(400, str(e))
