#!/usr/bin/env python3
"""
patch_bench_drops-rev1-2026-11-15.py (Claude, 2026-11-15 PST). BENCH v2.20: /drops, the ewhaus drop line (agents/drops.py), and a Drops link
in every page's header. Anchor-checked and idempotent; backups to out/patches/drops-<date>/; app.py must compile; restored on failure.
"""
import py_compile
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"drops-{datetime.now():%Y-%m-%d-%H%M}"
APP = ROOT / "bench" / "app.py"

MOUNT_ANCHOR = 'app.mount("/files/picpreviews", StaticFiles(directory=OUT / "picset" / "previews"), name="picpreviews")   # v2.17\n'
MOUNT = MOUNT_ANCHOR + '(OUT / "ewhaus" / "drops").mkdir(parents=True, exist_ok=True)\napp.mount("/files/drops", StaticFiles(directory=OUT / "ewhaus" / "drops"), name="drops")   # v2.20\n'

ROUTES_ANCHOR = '@app.get("/api/health")'
ROUTES = '''# ---------------------------------------------------------------- Drops (v2.20, 2026-11-15: agents/drops.py, the ewhaus drop line)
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
    out = {"drops": [D.summary(d) for d in data["drops"]], "niches": C["niches"], "blanks": list(C["blanks"]),
           "locations": {k: v["label"] for k, v in C["locations"].items()}}
    if drop:
        try:
            d = D.find(data, drop)
        except KeyError:
            raise HTTPException(404, "no such drop")
        out["drop"] = {**D.summary(d), "words_file": d["words_file"], "pieces": [
            {**{k: p.get(k) for k in ("piece_id", "source", "from", "px", "transparent", "verdict", "note", "notes", "spec", "ocr_checked")},
             "img": _drop_url(p.get("preview")), "hold": D.piece_hold(p), "gaps": D.spec_gaps(p),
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
async def drops_upload(request: Request, drop: str, name: str):
    """The image is the raw request body (no form library needed). Saved to a temp file, then added like `drops.py add`."""
    import drops as D, tempfile
    body = await request.body()
    if not body or len(body) > 80 * 1024 * 1024:
        raise HTTPException(400, "send one image, up to 80 MB")
    ext = Path(name).suffix.lower()
    if ext not in D.IMAGE_EXT or "/" in name or ".." in name:
        raise HTTPException(400, "a png, jpg or webp")
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / ("upload" + ext); f.write_bytes(body)
        p = _drops_call(D.add_piece, drop, f, "hov", "", None, name)
    return {"piece": p["piece_id"], "hold": D.piece_hold(p)}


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


'''

NAV_OLD = '<a href="/control">Control</a></header>'
NAV_NEW = '<a href="/control">Control</a><a href="/drops">Drops</a></header>'
HUB_OLD = '<a href="/control" data-v="control">Control</a></header>'
HUB_NEW = '<a href="/control" data-v="control">Control</a><a href="/drops">Drops</a></header>'


def main():
    BK.mkdir(parents=True, exist_ok=True)
    s = APP.read_text()
    if "/api/drops" not in s:
        for a in (MOUNT_ANCHOR, ROUTES_ANCHOR):
            if s.count(a) != 1:
                sys.exit(f"app.py: anchor found {s.count(a)} times: {a[:60]!r}")
        shutil.copy2(APP, BK / "app.py")
        s = s.replace(MOUNT_ANCHOR, MOUNT).replace(ROUTES_ANCHOR, ROUTES + ROUTES_ANCHOR)
        s = s.replace('bench/app.py — BENCH v2.19 (', 'bench/app.py — BENCH v2.20 (2026-11-15: /drops, the ewhaus drop line, agents/drops.py). v2.19 (', 1)
        APP.write_text(s)
        try:
            py_compile.compile(str(APP), doraise=True); print("bench/app.py: patched")
        except py_compile.PyCompileError as e:
            shutil.copy2(BK / "app.py", APP); sys.exit(f"app.py did not compile, restored: {e}")
    else:
        print("bench/app.py: already patched")
    for f in sorted((ROOT / "bench").glob("*.html")):
        t = f.read_text()
        if 'href="/drops"' in t or f.name == "drops.html":
            continue
        old, new = (HUB_OLD, HUB_NEW) if HUB_OLD in t else (NAV_OLD, NAV_NEW)
        if t.count(old) == 1:
            shutil.copy2(f, BK / f.name); f.write_text(t.replace(old, new)); print(f"{f.name}: Drops link added")
        else:
            print(f"{f.name}: no header anchor, left alone")
    print(f"backups in {BK.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
