#!/usr/bin/env python3
"""
drops-rev9-2026-11-28.py
rev9 2026-11-28 PST: true-size preview (Hov: "ok build the true-size preview"): `measure` finds the shirt in each garment photo
  (`fit`) and the art in each piece (`bbox`); config `placement:` says where each print location sits. BENCH draws the piece at its spec's size.
rev8 2026-11-28 PST: a drop's words on BENCH (Hov: "Where do i give new and original language?"; "yes build the words box"):
  `drop_words`, `set_words` (the earlier file is kept in the drop's words-history/), and a request may carry several lines, one on each
  candidate in turn or all together (`request(lines=, mode=)`, `request_lines`).
rev7 2026-11-28 PST: garments (Hov: "build garments"): a photo or mock-up of each blank ewhaus prints on, with its color, side and blank.
  Brand-wide, not per drop. BENCH shows pieces on them, and a candidate request can name the shirt it is made for.
rev6 2026-11-28 PST: candidate requests (Hov: "yes build kittl generation into drops"). Hov ticks references, gives the words and asks
  for 1-4 candidates on BENCH; the request waits until a Claude session makes the images through the Kittl connector (the box cannot
  reach Kittl) and adds them as pieces with `fill`. The words on a piece are only Hov's; no words given means a picture with none.
rev5 2026-11-27 PST: `production(print)`: how many pressings and transfers a print takes (Hov: "it would just be nice to know for the
  sake of the production"). Information only, never a hold. Sizes come from config press_in and film_width_in.
rev4 2026-11-27 PST: references (Hov: "the 4 current reference images are asking for keep or kill and i am confused"). A drop has two
  kinds of image: references (a pinboard: what inspires the drop, a note and what to take from each; never printed, never judged, not
  counted in the 12) and pieces (designs that may be released). A piece added by mistake moves to the references with `toref`.
rev3 2026-11-15 PST: what ewhaus never says (Hov: "all of the never examples are good", "no profanity unless i ask for it", "do not give
  specifics for institutions"). config `never:` rules and banned words; a piece carrying a banned word is held until Hov allows it.
rev2 2026-11-15 PST: niche briefs (Hov: "how do you know what i expect from the niche i select in the drop?"): what each niche means in
  Hov's words, a fixed interview script in config/ewhaus.yaml, and a niche is made by its first brief.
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
  drops.py never                                    rev3: what ewhaus never says: the rules and the banned words (config never:)
  drops.py allow <drop> <piece> "<term>"            rev3: Hov asked for a banned word on this piece; releases that hold for that piece only
  drops.py ref <drop> <image>... [--note N] [--take layout,type]   rev4: add references (never printed; config ref_takes lists what can be taken)
  drops.py toref <drop> <piece>                     rev4: a piece that was really a reference moves to the references
  drops.py request <drop> [--refs r01,r02] [--words W] [--ask A] [--count N]   rev6: ask for candidates (BENCH does this for Hov)
  drops.py requests | fill <drop> <request> <image>... [--model M] [--tokens N] [--prompt P] | cancel <drop> <request>   rev6: Claude's side
  drops.py garments | garment <image>... [--color C] [--side front|back] [--blank B] | ungarment <garment>   rev7: the blanks, as photos
  drops.py words <drop> [--add "a phrase"]...       rev8: the drop's phrases (Hov's; edited on BENCH /drops, "Words for this drop")
  drops.py measure                                  rev9: find the shirt in each garment photo and the art in each piece (for the true-size preview)
  drops.py brief [niche]                            rev2: the niche briefs (Hov's words, ewhaus/niches/<niche>.json; edited on BENCH /drops)
Settings: config/ewhaus.yaml (pieces per drop, niches, locations and their largest sizes, largest transfer, blanks).
"""
import argparse
import json
import math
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
NICHES = ROOT / "ewhaus" / "niches"   # rev2: one brief a niche, in Hov's words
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


# ---------------------------------------------------------------- niche briefs (rev2)
def niches() -> list:
    """The niches a drop may name: the config's list, then any niche Hov has made a brief for."""
    base = list(cfg()["niches"])
    return base + sorted(f.stem for f in NICHES.glob("*.json") if f.stem not in base) if NICHES.exists() else base


def questions() -> list:
    return cfg()["brief_questions"]


def read_brief(niche: str) -> dict:
    """A niche's brief: every field in the script (empty when unanswered), how many are answered, when it was last changed."""
    saved = read_json(NICHES / f"{niche}.json", {})
    fields = {q["field"]: (saved.get("fields") or {}).get(q["field"], "") for q in questions()}
    return {"niche": niche, "fields": fields, "answered": sum(bool(v.strip()) for v in fields.values()), "of": len(fields),
            "updated_at": saved.get("updated_at"), "exists": bool(saved)}


def save_brief(niche: str, fields: dict, by: str = "cli") -> dict:
    """Merge the given fields into a niche's brief (other fields stay as they are). A niche not in the list is made by its first save."""
    niche = niche.strip().lower()
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", niche) or len(niche) > 40:
        raise ValueError("a niche name is lowercase words joined by hyphens, like western-glam")
    known = {q["field"] for q in questions()}
    bad = [k for k in fields if k not in known]
    if bad:
        raise ValueError(f"no such field: {', '.join(bad)}")
    if any(not isinstance(v, str) or len(v) > 6000 for v in fields.values()):
        raise ValueError("an answer is text, up to 6000 characters")
    NICHES.mkdir(parents=True, exist_ok=True)
    def mutate(data):
        data.update({"factory": FACTORY, "brand": "ewhaus", "niche": niche})
        data.setdefault("fields", {}).update({k: v.strip() for k, v in fields.items()})
        data["updated_at"] = now(); data["updated_by"] = by
    update_json(NICHES / f"{niche}.json", {}, mutate)
    return read_brief(niche)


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


def never_hits(p: dict) -> list:
    """rev3: (term, group) for every banned word or phrase on the piece (config `never: banned`), whole words only, minus what Hov allowed."""
    words = " " + re.sub(r"[^a-z0-9]+", " ", " ".join((p.get("lines") or []) + (p.get("ocr") or [])).lower().replace("&", " and ")).strip() + " "
    ok = {t.lower() for t in p.get("allow") or []}
    return [(t, g) for g, terms in ((cfg().get("never") or {}).get("banned") or {}).items() for t in terms
            if t.lower() not in ok and " " + re.sub(r"[^a-z0-9]+", " ", t.lower()).strip() + " " in words]


def piece_hold(p: dict) -> str:
    why = brand.held(p, card={"lines": p.get("lines") or [], "lens": {"ocr": p.get("ocr") or []}})
    if why:
        return why
    hits = never_hits(p)
    return ("ewhaus never says: " + ", ".join(f"'{t}' ({g})" for t, g in hits) + ". If Hov asked for it: drops.py allow") if hits else ""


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
            "refs": len(d.get("refs") or []), "pieces": len(ps), "kept": len(kept), "killed": sum(p.get("verdict") == "kill" for p in ps),
            "to_judge": sum(not p.get("verdict") for p in ps), "requests_open": sum(q["status"] == "open" for q in d.get("requests") or []), "held": sum(bool(piece_hold(p)) for p in ps),
            "missing": {p["piece_id"]: spec_gaps(p) + [w for w in [piece_hold(p)] if w] for p in kept if spec_gaps(p) or piece_hold(p)},
            "released_at": d.get("released_at"), "created_at": d["created_at"]}


# ---------------------------------------------------------------- actions (BENCH calls these too)
def new_drop(title: str, niche: str, story: str, by: str = "cli") -> dict:
    C = cfg()
    if niche not in niches():
        raise ValueError(f"niche must be one of {', '.join(niches())}")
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


def add_piece(drop_id: str, src: Path, source: str = "hov", note: str = "", lines: list | None = None, name: str | None = None,
              extra: dict | None = None) -> dict:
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
             "verdict": None, "note": note, "notes": [{"at": now(), "text": note}] if note else [], "spec": None, "dtf": [], "added_at": now(),
             "bbox": art_box(pv)}
        p.update(extra or {}); d["pieces"].append(p); made["p"] = p
    change(drop_id, fn)
    return made["p"]


# ---------------------------------------------------------------- references (rev4): a pinboard, never printed, never judged
def ref_takes() -> list:
    return list(cfg().get("ref_takes") or [])


def _take(take) -> list:
    T = ref_takes(); bad = [t for t in take or [] if t not in T]
    if bad:
        raise ValueError(f"take is any of {', '.join(T)} (got {', '.join(bad)})")
    return [t for t in T if t in (take or [])]


def find_ref(d: dict, ref_id: str) -> dict:
    for r in d.get("refs") or []:
        if r["ref_id"] == ref_id:
            return r
    raise KeyError(f"no reference {ref_id} in {d['drop_id']}")


def _new_ref(d: dict, drop_id: str, stem: str, ext: str) -> tuple:
    d["ref_seq"] = int(d.get("ref_seq") or 0) + 1; rid = f"r{d['ref_seq']:02d}"       # a counter, so a removed reference's id is never reused
    dest = OUTDIR / drop_id / "refs" / f"{rid}-{slug(stem)}{ext}"; dest.parent.mkdir(parents=True, exist_ok=True)
    pv = OUTDIR / drop_id / "previews" / f"{rid}.png"; pv.parent.mkdir(parents=True, exist_ok=True)
    return rid, dest, pv


def add_ref(drop_id: str, src: Path, note: str = "", take: list | None = None, name: str | None = None) -> dict:
    src = Path(src); take = _take(take)
    if src.suffix.lower() not in IMAGE_EXT:
        raise ValueError(f"{src.name}: a reference is an image ({', '.join(sorted(IMAGE_EXT))})")
    with Image.open(src) as im:
        im.verify()
    with Image.open(src) as im:
        size = im.size
    made = {}
    def fn(d):
        rid, dest, pv = _new_ref(d, drop_id, Path(name or src.name).stem, src.suffix.lower())
        shutil.copy2(src, dest)
        with Image.open(dest) as im:
            im = im.convert("RGBA"); im.thumbnail((900, 900)); im.save(pv)
        r = {"factory": FACTORY, "brand": "ewhaus", "ref_id": rid, "file": str(dest.relative_to(ROOT)), "from": Path(name or src.name).name,
             "preview": str(pv.relative_to(ROOT)), "px": list(size), "note": note.strip(), "take": take, "added_at": now()}
        d.setdefault("refs", []).append(r); made["r"] = r
    change(drop_id, fn)
    return made["r"]


def set_ref(drop_id: str, ref_id: str, note: str | None = None, take: list | None = None) -> dict:
    """What Hov likes about a reference (note) and what to take from it (take). None leaves a field as it is."""
    tk = None if take is None else _take(take); out = {}
    def fn(d):
        r = find_ref(d, ref_id)
        if note is not None:
            r["note"] = note.strip()
        if tk is not None:
            r["take"] = tk
        r["updated_at"] = now(); out["r"] = r
    change(drop_id, fn)
    return out["r"]


def remove_ref(drop_id: str, ref_id: str) -> dict:
    """Takes a reference off the pinboard. Its files are moved to the drop's removed/ folder, never deleted."""
    out = {}
    def fn(d):
        r = find_ref(d, ref_id); gone = OUTDIR / drop_id / "removed"; gone.mkdir(parents=True, exist_ok=True)
        for k in ("file", "preview"):
            f = ROOT / r[k]
            if f.exists():
                shutil.move(str(f), str(gone / (f.name if k == "file" else f"{ref_id}-preview.png")))
        d["refs"] = [x for x in d["refs"] if x["ref_id"] != ref_id]; out["r"] = r
    change(drop_id, fn)
    return out["r"]


def piece_to_ref(drop_id: str, piece_id: str) -> dict:
    """A piece that was really a reference (added with the wrong button) becomes one. Refused for a kept piece or one with DTF files."""
    out = {}
    def fn(d):
        p = piece(d, piece_id)
        if p.get("verdict") == "keep" or p.get("dtf"):
            raise ValueError(f"{piece_id} is kept or has DTF files: clear its verdict first if it is really a reference")
        src = ROOT / p["file"]; rid, dest, pv = _new_ref(d, drop_id, re.sub(r"^p\d+-", "", src.stem), src.suffix.lower())
        if src.exists():
            shutil.move(str(src), str(dest))
        old = ROOT / p["preview"]
        if old.exists():
            shutil.move(str(old), str(pv))
        r = {"factory": FACTORY, "brand": "ewhaus", "ref_id": rid, "file": str(dest.relative_to(ROOT)), "from": p.get("from") or src.name,
             "preview": str(pv.relative_to(ROOT)), "px": p.get("px"), "note": (p.get("note") or "").strip(), "take": [],
             "added_at": p.get("added_at") or now(), "was_piece": piece_id, "updated_at": now()}
        d.setdefault("refs", []).append(r); d["pieces"] = [x for x in d["pieces"] if x["piece_id"] != piece_id]; out["r"] = r
    change(drop_id, fn)
    return out["r"]


# ---------------------------------------------------------------- a drop's words (rev8): Hov's phrases, one a line, edited on BENCH
MAX_WORD_LINES = 200


def text_never(text: str) -> list:
    """Banned words and phrases (config never:) in a line of text, as never_hits gives them for a piece."""
    return never_hits({"lines": [text]})


def drop_words(d: dict) -> list:
    """The drop's phrases: every line of its words file that is not empty and not a # note, in order."""
    f = ROOT / d["words_file"]
    return [l.strip() for l in f.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")] if f.exists() else []


def set_words(drop_id: str, lines: list) -> list:
    """Replace the drop's phrases with these (one phrase each; empty ones dropped, repeats kept once). The file's # notes stay at the top.
    The file as it was is copied to the drop's words-history/ folder first, so no line of Hov's is ever lost."""
    d = find(read(), drop_id)
    if brand.of(d) != "ewhaus":
        raise ValueError(f"{drop_id} is not an ewhaus record")
    keep = list(dict.fromkeys(" ".join(str(l).split()) for l in lines if str(l).strip()))
    if any(l.startswith("#") for l in keep):
        raise ValueError("a phrase can't start with #: that marks a note in the words file")
    if len(keep) > MAX_WORD_LINES or any(len(l) > 600 for l in keep):
        raise ValueError(f"up to {MAX_WORD_LINES} phrases, each up to 600 characters")
    f = ROOT / d["words_file"]; f.parent.mkdir(parents=True, exist_ok=True)
    old = f.read_text() if f.exists() else ""
    notes = [l for l in old.splitlines() if l.lstrip().startswith("#")]
    new = "\n".join(notes + keep) + "\n"
    if new != old:
        if old:
            h = OUTDIR / drop_id / "words-history"; h.mkdir(parents=True, exist_ok=True)
            (h / f"{datetime.now():%Y-%m-%d-%H%M%S}.txt").write_text(old)
        f.write_text(new)
    return keep


def request_lines(q: dict, i: int = 0) -> list:
    """The words that go on candidate number i (from 0) of a request: none, the same for all, or one line each in turn."""
    L = q.get("word_lines") or ([q["words"]] if q.get("words") else [])
    return [L[i % len(L)]] if len(L) > 1 and q.get("words_mode") == "each" else list(L)


# ---------------------------------------------------------------- true-size preview (rev9): where the shirt is in a photo, where the art is in a piece
def art_box(path: Path) -> list:
    """The art's edges inside an image, as fractions [left, top, right, bottom] (what export trims to). No transparency: the whole image."""
    with Image.open(path) as im:
        if not ("A" in im.getbands() or "transparency" in im.info):
            return [0.0, 0.0, 1.0, 1.0]
        a = im.convert("RGBA").getchannel("A").point(lambda v: 255 if v > 8 else 0); w, h = a.size; b = a.getbbox()
    return [round(b[0] / w, 4), round(b[1] / h, 4), round(b[2] / w, 4), round(b[3] / h, 4)] if b else [0.0, 0.0, 1.0, 1.0]


def shirt_fit(path: Path) -> dict | None:
    """Where the shirt is in a garment photo on a plain background, as fractions of the image: top (highest point of the shoulders), bottom
    (the hem), and the left and right edges of the body below the sleeves. None when no shirt stands out from the background."""
    from PIL import ImageChops
    with Image.open(path) as im:
        im = im.convert("RGB"); im.thumbnail((500, 500)); w, h = im.size
    diff = ImageChops.difference(im, Image.new("RGB", im.size, im.getpixel((2, 2)))).convert("L").point(lambda v: 255 if v > 8 else 0)
    px = diff.load(); rows = []
    for y in range(h):
        xs = [x for x in range(w) if px[x, y]]
        rows.append((xs[0], xs[-1]) if len(xs) > w * 0.02 else None)
    ys = [y for y, r in enumerate(rows) if r]
    if len(ys) < h * 0.2:
        return None
    top, bot = ys[0], ys[-1]; H = bot - top
    band = [rows[y] for y in range(top + int(H * 0.55), top + int(H * 0.85)) if rows[y]]
    if not band:
        return None
    L = sorted(r[0] for r in band)[len(band) // 2]; R = sorted(r[1] for r in band)[len(band) // 2]
    return {"top": round(top / h, 4), "bottom": round((bot + 1) / h, 4), "left": round(L / w, 4), "right": round((R + 1) / w, 4), "from": "photo"}


def _fit_ok(f: dict | None) -> bool:
    return bool(f) and 0.25 < f["right"] - f["left"] < 0.95 and f["bottom"] - f["top"] > 0.3


def measure() -> dict:
    """Finds the shirt in every garment photo and the art in every piece, and saves both. A photo whose body width is far from the others
    of its blank and side (a pale shirt on a white background) takes their middle values instead. Run again after any change to the photos."""
    out = {"garments": 0, "borrowed": [], "unmeasured": [], "pieces": 0}
    def mutate(data):
        G = data.get("garments") or []
        for g in G:
            f = ROOT / g["preview"]; g["fit"] = shirt_fit(f) if f.exists() else None
        for g in G:
            mates = [m["fit"] for m in G if m is not g and m["blank"] == g["blank"] and m["side"] == g["side"] and _fit_ok(m.get("fit")) and m["fit"]["from"] == "photo"]
            mid = (lambda k: sorted(m[k] for m in mates)[len(mates) // 2]) if mates else None
            f = g.get("fit")
            if mid and (not _fit_ok(f) or abs((f["right"] - f["left"]) - (mid("right") - mid("left"))) > 0.08):
                g["fit"] = {k: mid(k) for k in ("top", "bottom", "left", "right")} | {"from": "others"}; out["borrowed"].append(g["garment_id"])
            elif not _fit_ok(f):
                g["fit"] = None; out["unmeasured"].append(g["garment_id"])
            out["garments"] += 1
        for d in data.get("drops") or []:
            for p in d.get("pieces") or []:
                f = ROOT / p["preview"]
                if f.exists():
                    p["bbox"] = art_box(f); out["pieces"] += 1
    update_json(DROPS, EMPTY, mutate)
    return out


def placement() -> dict:
    """config `placement:`: for each print location, the photo side it shows on and where the print's top sits (inches below the top of the
    shoulders, or above the hem), and how far off center. A location with no entry, or side null, is not drawn."""
    return cfg().get("placement") or {}


def blank_sizes() -> dict:
    return {k: {"sizes": v.get("sizes") or [], "length_in": v.get("length_in") or {}, "chest_in": v.get("chest_in") or {}} for k, v in cfg()["blanks"].items()}


# ---------------------------------------------------------------- garments (rev7): the blanks ewhaus prints on, as photos; brand-wide, not per drop
GDIR = "_garments"               # under OUTDIR, so BENCH's /files/drops serves them; a drop id never starts with an underscore
SIDES = ("front", "back")


def garments() -> list:
    return list(read().get("garments") or [])


def find_garment(data: dict, garment_id: str) -> dict:
    for g in data.get("garments") or []:
        if g["garment_id"] == garment_id:
            return g
    raise KeyError(f"no garment {garment_id}")


def _gcheck(side, blank) -> None:
    if side is not None and side not in SIDES:
        raise ValueError(f"side is one of {', '.join(SIDES)}")
    if blank is not None and blank not in cfg()["blanks"]:
        raise ValueError(f"blank must be one of {', '.join(cfg()['blanks'])}")


def add_garment(src: Path, color: str = "", side: str = "front", blank: str | None = None, name: str | None = None) -> dict:
    """A photo or mock-up of a blank. `color` is the color as Hov calls it (he may name it after the upload). Never printed, never a piece."""
    src = Path(src); blank = blank or next(iter(cfg()["blanks"])); _gcheck(side, blank)
    if src.suffix.lower() not in IMAGE_EXT:
        raise ValueError(f"{src.name}: a garment photo is an image ({', '.join(sorted(IMAGE_EXT))})")
    with Image.open(src) as im:
        im.verify()
    with Image.open(src) as im:
        size = im.size; w, h = size
        mid = im.convert("L").crop((w // 3, h // 3, 2 * w // 3, 2 * h // 3)).resize((1, 1)).getpixel((0, 0))   # the middle of the shirt
    made = {}
    def mutate(data):
        data.setdefault("drops", [])
        data["garment_seq"] = int(data.get("garment_seq") or 0) + 1; gid = f"g{data['garment_seq']:02d}"   # a counter: a removed id is never reused
        dest = OUTDIR / GDIR / f"{gid}-{slug(Path(name or src.name).stem)}{src.suffix.lower()}"; dest.parent.mkdir(parents=True, exist_ok=True)
        pv = OUTDIR / GDIR / "previews" / f"{gid}.png"; pv.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        with Image.open(dest) as im:
            im = im.convert("RGBA"); im.thumbnail((1200, 1200)); im.save(pv)
        g = {"factory": FACTORY, "brand": "ewhaus", "garment_id": gid, "blank": blank, "color": color.strip()[:60], "side": side,
             "file": str(dest.relative_to(ROOT)), "preview": str(pv.relative_to(ROOT)), "from": Path(name or src.name).name, "px": list(size),
             "tone": "dark" if mid < 110 else "light", "added_at": now(), "fit": (lambda f: f if _fit_ok(f) else None)(shirt_fit(pv))}
        data.setdefault("garments", []).append(g); made["g"] = g
    update_json(DROPS, EMPTY, mutate)
    return made["g"]


def set_garment(garment_id: str, color: str | None = None, side: str | None = None, blank: str | None = None) -> dict:
    """None leaves a field as it is."""
    _gcheck(side, blank); out = {}
    def mutate(data):
        g = find_garment(data, garment_id)
        if color is not None:
            g["color"] = color.strip()[:60]
        if side is not None:
            g["side"] = side
        if blank is not None:
            g["blank"] = blank
        g["updated_at"] = now(); out["g"] = g
    update_json(DROPS, EMPTY, mutate)
    return out["g"]


def remove_garment(garment_id: str) -> dict:
    """Takes a garment off every page. Its files move to _garments/removed/, never deleted. A request that named it keeps the id only."""
    out = {}
    def mutate(data):
        g = find_garment(data, garment_id); gone = OUTDIR / GDIR / "removed"; gone.mkdir(parents=True, exist_ok=True)
        for k in ("file", "preview"):
            f = ROOT / g[k]
            if f.exists():
                shutil.move(str(f), str(gone / (f.name if k == "file" else f"{garment_id}-preview.png")))
        data["garments"] = [x for x in data["garments"] if x["garment_id"] != garment_id]; out["g"] = g
    update_json(DROPS, EMPTY, mutate)
    return out["g"]


# ---------------------------------------------------------------- candidate requests (rev6): Hov asks on BENCH, Claude makes them through Kittl
def kittl_cfg() -> dict:
    K = cfg().get("kittl") or {}
    return {"max_per_request": int(K.get("max_per_request") or 4), "default_count": int(K.get("default_count") or 3),
            "tokens_per_image": int(K.get("tokens_per_image") or 0)}


def find_request(d: dict, req_id: str) -> dict:
    for q in d.get("requests") or []:
        if q["req_id"] == req_id:
            return q
    raise KeyError(f"no request {req_id} in {d['drop_id']}")


def request(drop_id: str, refs: list | None = None, words: str = "", ask: str = "", count: int | None = None, by: str = "cli", garment: str = "",
            lines: list | None = None, mode: str = "each") -> dict:
    """Hov asks for candidates made from references. Nothing is generated here: the request waits for a Claude session (`requests`, `fill`).
    `words` is the text on the piece, exactly as Hov gives it; empty means a picture with no words (Claude adds none of its own)."""
    K = kittl_cfg(); count = int(count or K["default_count"]); refs = list(dict.fromkeys(refs or []))
    if not 1 <= count <= K["max_per_request"]:
        raise ValueError(f"1 to {K['max_per_request']} candidates a request")
    if not refs and not ask.strip():
        raise ValueError("tick at least one reference, or say what you want")
    if len(words) > 600 or len(ask) > 2000:
        raise ValueError("words up to 600 characters, what you want up to 2000")
    if mode not in ("each", "together"):
        raise ValueError("mode is each (a different line on each candidate) or together (all lines on every candidate)")
    lines = list(dict.fromkeys(" ".join(str(l).split()) for l in (lines or []) if str(l).strip()))   # rev8: phrases ticked from the drop's words
    garment = (garment or "").strip()
    if garment:
        find_garment(read(), garment)                                  # rev7: the shirt it is made for
    out = {}
    def fn(d):
        if d.get("released_at"):
            raise ValueError(f"{drop_id} is released")
        for r in refs:
            find_ref(d, r)
        have = set(drop_words(d)); stray = [l for l in lines if l not in have]
        if stray:
            raise ValueError(f"not in this drop's words: {stray[0][:60]!r}. Add it under Words for this drop first, or type it in the words box")
        if not read_brief(d["niche"])["answered"]:
            raise ValueError(f"the {d['niche']} niche has no brief yet: answer at least one question under Niche briefs first")
        L = lines + ([words.strip()] if words.strip() and words.strip() not in lines else [])
        d["req_seq"] = int(d.get("req_seq") or 0) + 1                  # a counter, so a cancelled request's id is never reused
        q = {"req_id": f"q{d['req_seq']:02d}", "refs": refs, "words": " | ".join(L) if lines else words.strip(), "word_lines": L, "words_mode": mode if len(L) > 1 else "each", "ask": ask.strip(), "count": count, "status": "open",
             "est_tokens": count * K["tokens_per_image"], "asked_at": now(), "asked_by": by, "pieces": [], "garment": garment}
        d.setdefault("requests", []).append(q); out["q"] = q
    change(drop_id, fn)
    return out["q"]


def cancel_request(drop_id: str, req_id: str) -> dict:
    out = {}
    def fn(d):
        q = find_request(d, req_id)
        if q["status"] != "open":
            raise ValueError(f"{req_id} is {q['status']}, not waiting")
        q["status"] = "cancelled"; q["cancelled_at"] = now(); out["q"] = q
    change(drop_id, fn)
    return out["q"]


def fill_request(drop_id: str, req_id: str, images: list, model: str = "", tokens: int = 0, prompt: str = "") -> dict:
    """Claude's side: the images made for a request become pieces (source kittl) and the request is marked made, with what it cost."""
    q = find_request(find(read(), drop_id), req_id)
    if q["status"] != "open":
        raise ValueError(f"{req_id} is {q['status']}, not waiting")
    if not images:
        raise ValueError("no images")
    made = [add_piece(drop_id, Path(f), "kittl", "", request_lines(q, i),
                      extra={"request": req_id, "kittl": {"model": model, "prompt": prompt}})["piece_id"] for i, f in enumerate(images)]
    out = {}
    def fn(d):
        r = find_request(d, req_id)
        r.update({"status": "made", "pieces": made, "model": model, "prompt": prompt, "tokens": int(tokens), "made_at": now()}); out["q"] = r
    change(drop_id, fn)
    return out["q"]


def requests_view(d: dict) -> list:
    """What BENCH shows: waiting and made requests (a cancelled one is gone from the page), newest first."""
    return [q for q in reversed(d.get("requests") or []) if q["status"] != "cancelled"]


def waiting() -> list:
    """Every waiting request with what Claude needs to make it: the references' files, notes and takes, the words, the niche brief."""
    out = []; data = read(); G = {g["garment_id"]: g for g in data.get("garments") or []}
    for d in data["drops"]:
        for q in d.get("requests") or []:
            if q["status"] == "open":
                out.append({"drop_id": d["drop_id"], "title": d["title"], "niche": d["niche"], "story": d["story"], "words_file": d["words_file"],
                            "brief": read_brief(d["niche"])["fields"], "request": q, "refs": [r for r in d.get("refs") or [] if r["ref_id"] in q["refs"]],
                            "garment": G.get(q.get("garment") or "")})       # rev7: the shirt it is made for (None: not chosen, or removed since)
    return out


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


def allow(drop_id: str, piece_id: str, term: str) -> dict:
    """rev3: Hov asked for this word on this piece ("no profanity unless i ask for it"). Only a term the never-list bans can be allowed."""
    banned = {t.lower() for terms in ((cfg().get("never") or {}).get("banned") or {}).values() for t in terms}
    if term.strip().lower() not in banned:
        raise ValueError(f"{term!r} is not on the never-list (config/ewhaus.yaml never: banned)")
    out = {}
    def fn(d):
        p = piece(d, piece_id)
        if term.strip().lower() not in [t.lower() for t in p.get("allow") or []]:
            p.setdefault("allow", []).append(term.strip().lower())
            p.setdefault("notes", []).append({"at": now(), "text": f"allowed by Hov: {term.strip().lower()}"})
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


def production(pr: dict, C: dict | None = None) -> dict:
    """rev5: the pressings and transfers one print takes at the least (no overlap counted). Information only: nothing is held.
    A pressing covers press_in (either way round); a transfer is film_width_in wide and any length."""
    C = cfg() if C is None else C; w, h = float(pr["w_in"]), float(pr["h_in"]); P, F = C.get("press_in"), C.get("film_width_in")
    hits = min(math.ceil(w / P[0]) * math.ceil(h / P[1]), math.ceil(w / P[1]) * math.ceil(h / P[0])) if P else 1
    films = math.ceil(min(w, h) / F) if F else 1
    parts = ([f"at least {hits} pressings"] if hits > 1 else []) + ([f"{films} transfers"] if films > 1 else [])
    return {"pressings": hits, "transfers": films, "note": ", ".join(parts)}


def _pnote(pr: dict) -> str:
    n = production(pr)["note"]
    return f" ({n})" if n else ""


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
        sp = ", ".join(f"{x['location']} {x['w_in']:g}x{x['h_in']:g}{_pnote(x)}" for x in (p.get("spec") or {}).get("prints") or []) or "no spec"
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
    sub.add_parser("brief").add_argument("niche", nargs="?")
    for c in ("show", "check", "release"):
        sub.add_parser(c).add_argument("drop")
    a = sub.add_parser("add"); a.add_argument("drop"); a.add_argument("images", nargs="+"); a.add_argument("--source", default="hov"); a.add_argument("--note", default="")
    a = sub.add_parser("verdict"); a.add_argument("drop"); a.add_argument("piece"); a.add_argument("verdict", choices=["keep", "kill", "clear"]); a.add_argument("--note", default="")
    a = sub.add_parser("note"); a.add_argument("drop"); a.add_argument("piece"); a.add_argument("text")
    a = sub.add_parser("allow"); a.add_argument("drop"); a.add_argument("piece"); a.add_argument("term")
    a = sub.add_parser("ref"); a.add_argument("drop"); a.add_argument("images", nargs="+"); a.add_argument("--note", default=""); a.add_argument("--take", default="")
    a = sub.add_parser("toref"); a.add_argument("drop"); a.add_argument("piece")
    a = sub.add_parser("request"); a.add_argument("drop"); a.add_argument("--refs", default=""); a.add_argument("--words", default="")
    a.add_argument("--ask", default=""); a.add_argument("--count", type=int); a.add_argument("--garment", default="")
    a.add_argument("--line", dest="lines", action="append", default=[]); a.add_argument("--mode", default="each")
    a = sub.add_parser("words"); a.add_argument("drop"); a.add_argument("--add", action="append", default=[])
    sub.add_parser("garments"); sub.add_parser("ungarment").add_argument("garment"); sub.add_parser("measure")
    a = sub.add_parser("garment"); a.add_argument("images", nargs="+"); a.add_argument("--color", default=""); a.add_argument("--side", default="front"); a.add_argument("--blank")
    sub.add_parser("requests")
    a = sub.add_parser("fill"); a.add_argument("drop"); a.add_argument("request"); a.add_argument("images", nargs="+")
    a.add_argument("--model", default=""); a.add_argument("--tokens", type=int, default=0); a.add_argument("--prompt", default="")
    a = sub.add_parser("cancel"); a.add_argument("drop"); a.add_argument("request")
    sub.add_parser("never")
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
        elif x.cmd == "brief":
            for n in ([x.niche] if x.niche else niches()):
                b = read_brief(n); print(f"{n}  {b['answered']} of {b['of']} answered" + (f"  (changed {b['updated_at']})" if b["updated_at"] else "  (no brief yet)"))
                if x.niche:
                    for q in questions():
                        print(f"\n  {q['label']}:\n    " + (b["fields"][q["field"]].replace("\n", "\n    ") or "-"))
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
        elif x.cmd == "ref":
            for f in x.images:
                r = add_ref(x.drop, Path(f), x.note, [t.strip() for t in x.take.split(",") if t.strip()]); print(f"  {r['ref_id']}  {r['file']}")
        elif x.cmd == "request":
            q = request(x.drop, [t.strip() for t in x.refs.split(",") if t.strip()], x.words, x.ask, x.count, garment=x.garment, lines=x.lines, mode=x.mode)
            print(f"{q['req_id']}: {q['count']} candidates asked, about {q['est_tokens']} Kittl tokens. Waiting for a Claude session.")
        elif x.cmd == "requests":
            W = waiting()
            print(f"{len(W)} request(s) waiting") if W else print("no requests waiting")
            for w in W:
                q = w["request"]
                print(f"\n{w['drop_id']}  {q['req_id']}  {q['count']} candidates (about {q['est_tokens']} tokens)  asked {q['asked_at']}\n"
                      f"  drop: {w['title']} ({w['niche']}): {w['story']}\n  words on the piece: " + ("(none: a picture with no words)" if not request_lines(q) else "; ".join(
                          f"candidate {i + 1}: {' + '.join(request_lines(q, i))}" for i in range(q['count'])) if len(q.get('word_lines') or []) > 1 and q.get('words_mode') == 'each'
                          else ' + '.join(request_lines(q))) + "\n"
                      f"  what Hov wants: {q['ask'] or '-'}\n  words file: {w['words_file']}")
                if w["garment"]:
                    g = w["garment"]; print(f"  made for garment {g['garment_id']}: {g['color'] or 'color not named'}, {g['side']}, {g['tone']}, {g['blank']}  {g['file']}")
                for r in w["refs"]:
                    print(f"  {r['ref_id']}  {r['file']}  take: {', '.join(r.get('take') or []) or '-'}  note: {r.get('note') or '-'}")
                for k, v in w["brief"].items():
                    if v: print(f"  brief {k}: {v[:300]}")
        elif x.cmd == "words":
            d = find(read(), x.drop)
            L = set_words(x.drop, drop_words(d) + x.add) if x.add else drop_words(d)
            print(f"{len(L)} phrase(s) in {d['words_file']}"); [print(f"  {l}") for l in L]
        elif x.cmd == "measure":
            m = measure()
            print(f"{m['garments']} garment photo(s) and {m['pieces']} piece(s) measured"
                  + (f"; took the others' values for {', '.join(m['borrowed'])}" if m["borrowed"] else "")
                  + (f"; no shirt found in {', '.join(m['unmeasured'])} (shown by eye)" if m["unmeasured"] else ""))
        elif x.cmd == "garments":
            for g in garments():
                print(f"  {g['garment_id']}  {g['color'] or '(color not named)'}  {g['side']}  {g['tone']}  {g['blank']}  {g['file']}")
            garments() or print("no garments yet")
        elif x.cmd == "garment":
            for f in x.images:
                g = add_garment(Path(f), x.color, x.side, x.blank); print(f"  {g['garment_id']}  {g['file']}")
        elif x.cmd == "ungarment":
            remove_garment(x.garment); print(f"{x.garment} removed (its files are in _garments/removed)")
        elif x.cmd == "fill":
            q = fill_request(x.drop, x.request, x.images, x.model, x.tokens, x.prompt)
            print(f"{q['req_id']} made: {', '.join(q['pieces'])} ({q['tokens']} tokens, {q['model'] or 'model not given'})")
        elif x.cmd == "cancel":
            cancel_request(x.drop, x.request); print(f"{x.request} cancelled")
        elif x.cmd == "toref":
            r = piece_to_ref(x.drop, x.piece); print(f"{x.piece} is now reference {r['ref_id']}: never printed, not counted in the 12")
        elif x.cmd == "allow":
            p = allow(x.drop, x.piece, x.term); print(f"{x.piece}: {x.term!r} allowed" + (f"\n    still HELD: {piece_hold(p)}" if piece_hold(p) else ""))
        elif x.cmd == "never":
            N = cfg().get("never") or {}
            print("ewhaus never (rules, checked by reading):"); [print(f"  - {r}") for r in N.get("rules") or []]
            print("\nbanned words and phrases (a piece carrying one is held):"); [print(f"  {g}: {', '.join(t)}") for g, t in (N.get("banned") or {}).items()]
        elif x.cmd == "spec":
            p = set_spec(x.drop, x.piece, x.prints, x.colors.split(",") if x.colors else [], x.blank)
            print(f"{x.piece}: " + ", ".join(f"{q['location']} {q['w_in']:g}x{q['h_in']:g} in{_pnote(q)}" for q in p["spec"]["prints"]))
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
