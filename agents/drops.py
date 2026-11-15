#!/usr/bin/env python3
"""
drops-rev1-2026-11-15.py
Elanel Agent Factory: DROPS, the ewhaus drop line. Created 2026-11-15 PST (Hov: "let's build what's not built yet on the ewhaus side").

A drop is 12 pieces, one niche, one story, released together (Hov 2026-11-15). Hov is the designer and the factory is the studio crew: Hov
writes the brief and makes the cut; this tool keeps the records, the verdicts and notes, each piece's print spec, and the DTF files for Hov's
own press. Nothing here runs in the nightly cycle, nothing goes to Etsy, and no file is ever listed for sale (config/brands.yaml: ewhaus
artwork is never sold as files). It writes only queue/20-drops.json, out/ewhaus/ and ewhaus/words/; the nightly agents never read them.

Every drop and piece is stamped `brand: ewhaus` when it is created (agents/brand.py), and nothing changes it. A piece whose words, as OCR reads
them, carry a name ewhaus bans (EwDsgnCo) is held: it can't be kept or exported until it is replaced.

Stages (worked out from the record, never stored): brief (no pieces yet), cutting (fewer than 12 kept), finishing (12 kept, a spec or a DTF
file missing), ready (12 kept, every spec and file there), released (Hov ran `release`; that only marks the date).

  drops.py new --title T --niche N --story S        a drop; also makes ewhaus/words/<drop>.txt for Hov's phrases
  drops.py list | show <drop> | check <drop>
  drops.py add <drop> <image>... [--source hov|kittl|typeset|other] [--note N]
  drops.py verdict <drop> <piece> keep|kill|clear [--note N]
  drops.py note <drop> <piece> <text>
  drops.py spec <drop> <piece> --print back:12x14 [--print front_chest:4x4] [--colors black,gray] [--blank tapstitch-R00037]
  drops.py export <drop> [piece]                    DTF PNGs, 300 DPI, transparent, one per print location, sized to the spec
  drops.py release <drop>                           marks a ready drop released (sends nothing anywhere)
Settings: config/ewhaus.yaml (pieces per drop, niches, locations and their largest sizes, largest transfer, blanks).
"""
import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import brand                     # the EwDsgnCo / ewhaus boundary
from queuefile import update_json, read_json

FACTORY = "elanel-etsy"
CONFIG = ROOT / "config" / "ewhaus.yaml"
DROPS = ROOT / "queue" / "20-drops.json"
OUTDIR = ROOT / "out" / "ewhaus" / "drops"
WORDS = ROOT / "ewhaus" / "words"
EMPTY = {"drops": []}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
LOW_DPI = 200                    # below this a print looks soft; export says so
OCR_PX = 2400                    # OCR reads a copy no wider or taller than this (a 16x upscale is 400+ megapixels)
Image.MAX_IMAGE_PIXELS = 800_000_000   # Hov's own files: some 16x upscales are 434 megapixels, over PIL's guard against hostile images


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def cfg() -> dict:
    return yaml.safe_load(CONFIG.read_text())


def slug(s: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-")[:40] or "drop"


def read() -> dict:
    return read_json(DROPS, EMPTY)


def find(data: dict, drop_id: str) -> dict:
    for d in data["drops"]:
        if d["drop_id"] == drop_id:
            return d
    raise KeyError(f"no drop {drop_id!r}")


def piece(d: dict, piece_id: str) -> dict:
    for p in d["pieces"]:
        if p["piece_id"] == piece_id:
            return p
    raise KeyError(f"no piece {piece_id!r} in {d['drop_id']}")


def change(drop_id: str, fn):
    """Apply fn(drop) to one drop under the file's lock and return the drop as saved. fn raises to abort without writing."""
    out = {}
    def mutate(data):
        data.setdefault("drops", [])
        d = find(data, drop_id)
        if brand.of(d) != "ewhaus":
            raise ValueError(f"{drop_id} is not an ewhaus record")
        fn(d); d["updated_at"] = now(); out["d"] = d
    update_json(DROPS, EMPTY, mutate)
    return out["d"]


# ---------------------------------------------------------------- the boundary on a piece
def ocr_words(path: Path) -> list | None:
    """What OCR reads on the image (LENS's reader, CPU). None when the reader isn't available: the piece is then not checked, and says so."""
    try:
        import lens, tempfile
        with Image.open(path) as im, tempfile.TemporaryDirectory() as t:
            im = im.convert("RGBA"); im.thumbnail((OCR_PX, OCR_PX))
            flat = Image.new("RGB", im.size, (128, 128, 128)); flat.paste(im, mask=im.getchannel("A"))   # mid gray: light and dark ink both show
            f = Path(t) / "ocr.png"; flat.save(f)
            res, _ = lens.ocr()(str(f))
        return [r[1] for r in (res or [])]
    except Exception:
        return None


def piece_hold(p: dict) -> str:
    return brand.held(p, card={"lines": p.get("lines") or [], "lens": {"ocr": p.get("ocr") or []}})


# ---------------------------------------------------------------- stages
def spec_gaps(p: dict) -> list:
    s = p.get("spec") or {}
    gaps = [] if s.get("prints") else ["no print spec"]
    have = {(f["location"], f["w_in"], f["h_in"]) for f in p.get("dtf") or []}
    for pr in s.get("prints") or []:
        if (pr["location"], pr["w_in"], pr["h_in"]) not in have:
            gaps.append(f"no DTF file for {pr['location']} {pr['w_in']}x{pr['h_in']} in")
    return gaps


def stage(d: dict) -> str:
    if d.get("released_at"):
        return "released"
    if not d["pieces"]:
        return "brief"
    kept = [p for p in d["pieces"] if p.get("verdict") == "keep"]
    if len(kept) < d["target"]:
        return "cutting"
    return "ready" if not any(spec_gaps(p) or piece_hold(p) for p in kept) else "finishing"


def summary(d: dict) -> dict:
    ps = d["pieces"]; kept = [p for p in ps if p.get("verdict") == "keep"]
    return {"drop_id": d["drop_id"], "title": d["title"], "niche": d["niche"], "story": d["story"], "stage": stage(d), "target": d["target"],
            "pieces": len(ps), "kept": len(kept), "killed": sum(p.get("verdict") == "kill" for p in ps),
            "to_judge": sum(not p.get("verdict") for p in ps), "held": sum(bool(piece_hold(p)) for p in ps),
            "missing": {p["piece_id"]: spec_gaps(p) + [w for w in [piece_hold(p)] if w] for p in kept if spec_gaps(p) or piece_hold(p)},
            "released_at": d.get("released_at"), "created_at": d["created_at"]}


# ---------------------------------------------------------------- actions (BENCH calls these too)
def new_drop(title: str, niche: str, story: str, by: str = "cli") -> dict:
    C = cfg()
    if niche not in C["niches"]:
        raise ValueError(f"niche must be one of {', '.join(C['niches'])}")
    if not title.strip() or not story.strip():
        raise ValueError("a drop needs a title and a story")
    drop_id = f"{datetime.now():%Y-%m-%d}-{slug(title)}"
    rec = {"factory": FACTORY, "brand": "ewhaus", "drop_id": drop_id, "title": title.strip(), "niche": niche, "story": story.strip(),
           "target": int(C["pieces_per_drop"]), "words_file": str((WORDS / f"{drop_id}.txt").relative_to(ROOT)), "refs": [],
           "pieces": [], "created_at": now(), "created_by": by, "updated_at": now()}
    def mutate(data):
        data.setdefault("drops", [])
        if any(d["drop_id"] == drop_id for d in data["drops"]):
            raise ValueError(f"{drop_id} exists already")
        data["drops"].append(rec)
    update_json(DROPS, EMPTY, mutate)
    WORDS.mkdir(parents=True, exist_ok=True); wf = WORDS / f"{drop_id}.txt"
    if not wf.exists():
        wf.write_text(f"# {drop_id} (made {now()}): Hov's words for the drop \"{title.strip()}\". One phrase a line; # lines are notes.\n"
                      f"# Niche: {niche}. Story: {story.strip()}\n")
    (OUTDIR / drop_id / "candidates").mkdir(parents=True, exist_ok=True)
    return rec


def add_piece(drop_id: str, src: Path, source: str = "hov", note: str = "", lines: list | None = None, name: str | None = None) -> dict:
    src = Path(src)
    if src.suffix.lower() not in IMAGE_EXT:
        raise ValueError(f"{src.name}: a piece is an image ({', '.join(sorted(IMAGE_EXT))})")
    with Image.open(src) as im:
        im.verify()
    with Image.open(src) as im:
        size, alpha = im.size, ("A" in im.getbands() or "transparency" in im.info)
    ocr = ocr_words(src)
    made = {}
    def fn(d):
        n = 1 + max([int(p["piece_id"][1:]) for p in d["pieces"]] or [0]); pid = f"p{n:02d}"
        dest = OUTDIR / drop_id / "candidates" / f"{pid}-{slug(Path(name or src.name).stem)}{src.suffix.lower()}"
        dest.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dest)
        pv = OUTDIR / drop_id / "previews" / f"{pid}.png"; pv.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(dest) as im:                                  # BENCH shows this, never the full file (some sources are 16x upscales)
            im = im.convert("RGBA"); im.thumbnail((900, 900)); im.save(pv)
        p = {"factory": FACTORY, "brand": "ewhaus", "piece_id": pid, "file": str(dest.relative_to(ROOT)), "source": source,
             "from": src.name, "preview": str(pv.relative_to(ROOT)), "px": list(size), "transparent": bool(alpha), "lines": lines or [], "ocr": ocr, "ocr_checked": ocr is not None,
             "verdict": None, "note": note, "notes": [{"at": now(), "text": note}] if note else [], "spec": None, "dtf": [], "added_at": now()}
        d["pieces"].append(p); made["p"] = p
    change(drop_id, fn)
    return made["p"]


def set_verdict(drop_id: str, piece_id: str, verdict: str | None, note: str = "") -> dict:
    if verdict not in ("keep", "kill", None):
        raise ValueError("verdict is keep, kill or clear")
    out = {}
    def fn(d):
        p = piece(d, piece_id)
        if verdict == "keep":
            why = piece_hold(p)
            if why:
                raise ValueError(f"{piece_id} is held: {why}")
            if p.get("verdict") != "keep" and sum(x.get("verdict") == "keep" for x in d["pieces"]) >= d["target"]:
                raise ValueError(f"{d['target']} pieces are kept already: kill or clear one first")
        p["verdict"] = verdict; p["decided_at"] = now()
        if note: p["note"] = note; p.setdefault("notes", []).append({"at": now(), "text": note})
        out["p"] = p
    change(drop_id, fn)
    return out["p"]


def add_note(drop_id: str, piece_id: str, text: str) -> dict:
    if not text.strip():
        raise ValueError("an empty note")
    out = {}
    def fn(d):
        p = piece(d, piece_id); p["note"] = text.strip(); p.setdefault("notes", []).append({"at": now(), "text": text.strip()}); out["p"] = p
    change(drop_id, fn)
    return out["p"]


def parse_print(s: str) -> dict:
    m = re.fullmatch(r"([a-z_]+):(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", s.strip())
    if not m:
        raise ValueError(f"{s!r}: a print is location:WIDTHxHEIGHT in inches, like back:12x14")
    return {"location": m[1], "w_in": float(m[2]), "h_in": float(m[3])}


def check_print(pr: dict, C: dict) -> None:
    L = C["locations"]
    if pr["location"] not in L:
        raise ValueError(f"location must be one of {', '.join(L)}")
    if not (0 < pr["w_in"] <= 40 and 0 < pr["h_in"] <= 40):
        raise ValueError("width and height are inches, more than 0 and at most 40")
    mx = L[pr["location"]].get("max_in")
    if mx and (pr["w_in"] > mx[0] or pr["h_in"] > mx[1]):
        raise ValueError(f"{L[pr['location']]['label']} takes at most {mx[0]}x{mx[1]} in")
    mt = C.get("max_transfer_in")
    if mt and not ((pr["w_in"] <= mt[0] and pr["h_in"] <= mt[1]) or (pr["w_in"] <= mt[1] and pr["h_in"] <= mt[0])):
        raise ValueError(f"the largest transfer is {mt[0]}x{mt[1]} in")


def set_spec(drop_id: str, piece_id: str, prints: list, colors: list | None = None, blank: str | None = None) -> dict:
    C = cfg(); prints = [parse_print(x) if isinstance(x, str) else {"location": x["location"], "w_in": float(x["w_in"]), "h_in": float(x["h_in"])} for x in prints]
    if not prints:
        raise ValueError("a spec needs at least one print")
    for pr in prints:
        check_print(pr, C)
    if len({pr["location"] for pr in prints}) != len(prints):
        raise ValueError("one print per location")
    blank = blank or next(iter(C["blanks"]))
    if blank not in C["blanks"]:
        raise ValueError(f"blank must be one of {', '.join(C['blanks'])}")
    out = {}
    def fn(d):
        p = piece(d, piece_id)
        p["spec"] = {"blank": blank, "colors": [c.strip() for c in (colors or []) if c.strip()], "prints": prints, "set_at": now()}
        out["p"] = p
    change(drop_id, fn)
    return out["p"]


def export(drop_id: str, piece_id: str | None = None) -> list:
    """DTF PNGs for every kept piece (or one piece) with a spec: trimmed to the art, scaled to fit the print's box, 300 DPI, transparent."""
    C = cfg(); dpi = int(C["dpi"]); d = find(read(), drop_id); made = []
    todo = [p for p in d["pieces"] if (p["piece_id"] == piece_id if piece_id else p.get("verdict") == "keep")]
    if piece_id and not todo:
        raise KeyError(f"no piece {piece_id!r} in {drop_id}")
    for p in todo:
        why = piece_hold(p)
        if why:
            made.append({"piece_id": p["piece_id"], "error": why}); continue
        if not (p.get("spec") or {}).get("prints"):
            made.append({"piece_id": p["piece_id"], "error": "no print spec"}); continue
        with Image.open(ROOT / p["file"]) as im:
            if not ("A" in im.getbands() or "transparency" in im.info):
                made.append({"piece_id": p["piece_id"], "error": "no transparent background: a DTF file needs the art cut out"}); continue
            art = im.convert("RGBA")
        box = art.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
        if not box:
            made.append({"piece_id": p["piece_id"], "error": "the image is empty"}); continue
        art = art.crop(box); files = []
        for pr in p["spec"]["prints"]:
            W, H = round(pr["w_in"] * dpi), round(pr["h_in"] * dpi)
            k = min(W / art.width, H / art.height); size = (max(1, round(art.width * k)), max(1, round(art.height * k)))
            eff = round(dpi / k) if k > 1 else dpi
            dest = OUTDIR / drop_id / "dtf" / f"{drop_id}-{p['piece_id']}-{pr['location']}-{pr['w_in']:g}x{pr['h_in']:g}in.png"
            dest.parent.mkdir(parents=True, exist_ok=True)
            art.resize(size, Image.LANCZOS).save(dest, dpi=(dpi, dpi))
            files.append({"location": pr["location"], "w_in": pr["w_in"], "h_in": pr["h_in"], "file": str(dest.relative_to(ROOT)), "px": list(size),
                          "print_in": [round(size[0] / dpi, 2), round(size[1] / dpi, 2)], "source_dpi": eff, "soft": eff < LOW_DPI, "made_at": now()})
        def fn(dd, pid=p["piece_id"], files=files):
            piece(dd, pid)["dtf"] = files
        change(drop_id, fn)
        made.append({"piece_id": p["piece_id"], "files": files})
    return made


def release(drop_id: str) -> dict:
    def fn(d):
        st = stage(d)
        if st != "ready":
            raise ValueError(f"{drop_id} is {st}, not ready: {json.dumps(summary(d)['missing'])}")
        d["released_at"] = now()
    return change(drop_id, fn)


# ---------------------------------------------------------------- CLI
def show(d: dict):
    s = summary(d)
    print(f"{d['drop_id']}  [{s['stage']}]  {d['title']}  ({d['niche']})\n  story: {d['story']}\n  words: {d['words_file']}\n"
          f"  {s['kept']} of {d['target']} kept, {s['killed']} killed, {s['to_judge']} to judge, {s['held']} held")
    for p in d["pieces"]:
        sp = ", ".join(f"{x['location']} {x['w_in']:g}x{x['h_in']:g}" for x in (p.get("spec") or {}).get("prints") or []) or "no spec"
        print(f"  {p['piece_id']}  {p.get('verdict') or '-':5}  {p['file']}  [{sp}]  dtf {len(p.get('dtf') or [])}"
              + (f"\n        note: {p['note']}" if p.get("note") else "") + (f"\n        HELD: {piece_hold(p)}" if piece_hold(p) else "")
              + ("" if p.get("ocr_checked") else "\n        (OCR was not available when it was added: its words were not checked)"))
    for pid, gaps in s["missing"].items():
        print(f"  missing {pid}: " + "; ".join(gaps))


def main():
    ap = argparse.ArgumentParser(description="DROPS: the ewhaus drop line (no Etsy, no nightly cycle)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("new"); a.add_argument("--title", required=True); a.add_argument("--niche", required=True); a.add_argument("--story", required=True)
    sub.add_parser("list")
    for c in ("show", "check", "release"):
        sub.add_parser(c).add_argument("drop")
    a = sub.add_parser("add"); a.add_argument("drop"); a.add_argument("images", nargs="+"); a.add_argument("--source", default="hov"); a.add_argument("--note", default="")
    a = sub.add_parser("verdict"); a.add_argument("drop"); a.add_argument("piece"); a.add_argument("verdict", choices=["keep", "kill", "clear"]); a.add_argument("--note", default="")
    a = sub.add_parser("note"); a.add_argument("drop"); a.add_argument("piece"); a.add_argument("text")
    a = sub.add_parser("spec"); a.add_argument("drop"); a.add_argument("piece"); a.add_argument("--print", dest="prints", action="append", default=[])
    a.add_argument("--colors", default=""); a.add_argument("--blank")
    a = sub.add_parser("export"); a.add_argument("drop"); a.add_argument("piece", nargs="?")
    x = ap.parse_args()
    try:
        if x.cmd == "new":
            d = new_drop(x.title, x.niche, x.story); print(f"made {d['drop_id']}; Hov's words go in {d['words_file']}")
        elif x.cmd == "list":
            for d in read()["drops"]:
                s = summary(d); print(f"{d['drop_id']}  [{s['stage']}]  {s['kept']}/{d['target']} kept  {d['title']} ({d['niche']})")
        elif x.cmd in ("show", "check"):
            show(find(read(), x.drop))
        elif x.cmd == "add":
            for f in x.images:
                p = add_piece(x.drop, Path(f), x.source, x.note)
                print(f"  {p['piece_id']}  {p['file']}" + ("" if p["transparent"] else "  (no transparent background: fine to judge, not a print file)")
                      + (f"\n    HELD: {piece_hold(p)}" if piece_hold(p) else ""))
        elif x.cmd == "verdict":
            p = set_verdict(x.drop, x.piece, None if x.verdict == "clear" else x.verdict, x.note); print(f"{x.piece}: {p['verdict'] or 'cleared'}")
        elif x.cmd == "note":
            add_note(x.drop, x.piece, x.text); print("noted")
        elif x.cmd == "spec":
            p = set_spec(x.drop, x.piece, x.prints, x.colors.split(",") if x.colors else [], x.blank)
            print(f"{x.piece}: " + ", ".join(f"{q['location']} {q['w_in']:g}x{q['h_in']:g} in" for q in p["spec"]["prints"]))
        elif x.cmd == "export":
            for r in export(x.drop, x.piece):
                if r.get("error"): print(f"  {r['piece_id']}  NOT MADE: {r['error']}")
                for f in r.get("files") or []:
                    print(f"  {r['piece_id']}  {f['file']}  {f['px'][0]}x{f['px'][1]} px, prints {f['print_in'][0]}x{f['print_in'][1]} in"
                          + (f"  SOFT: the source gives {f['source_dpi']} DPI at this size" if f["soft"] else ""))
        elif x.cmd == "release":
            release(x.drop); print(f"{x.drop} marked released. Nothing was sent anywhere.")
    except (KeyError, ValueError) as e:
        sys.exit(f"refused: {e.args[0] if e.args else e}")


if __name__ == "__main__":
    main()
