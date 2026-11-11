#!/usr/bin/env python3
"""
fontsort-rev1-2026-11-11.py
Elanel Agent Factory — FONTSORT: sort Hov's loose fonts by look so layouts can draw fresh fonts (Hov 2026-11-11: "i don't like that we are using
the same fonts for everything"; "Yes, build it").

  scan [--limit N]          CPU. Every loose font at the top of fonts/: full A-Z or it is skipped, broken files skipped, one entry per family
                            (members kept), a sample image out/fonts/samples/<id>.png, measurements (width, weight, roughness, lowercase) and a
                            kind guessed from the font's own name. Writes out/fonts/catalog.json. Re-running keeps tags and picks.
  tag [--limit N] [--ids a,b] [--redo]
                            The text model (llama-server with its vision projector) looks at each sample and answers whether it shows real
                            letters and which KIND it is. Code checks the answer against KINDS. Needs `systemctl --user start llama-server`.
  sheet --kind K [--n 40]   a contact sheet of one kind, for checking the tags (out/fonts/sheets/).
  stats                     families per kind, tagged, picked.

The kinds are what a layout will ask for ("rough brush script", "tall condensed caps"). Hov's choices live in config/font-picks.json
({id: {keep, kind, at}}), written by BENCH /fonts. Nothing here changes a layout yet.
"""
import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import update_json

FONT_DIR = ROOT / "fonts"
OUT = ROOT / "out" / "fonts"
SAMPLES = OUT / "samples"
CATALOG = OUT / "catalog.json"
PICKS = ROOT / "config" / "font-picks.json"
EXTS = {".ttf", ".otf", ".ttc"}
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"

# kind -> what it looks like (shown to the model and on the BENCH tabs)
KINDS = {
    "brush_script":  "brush or marker script: visible thick-thin brush strokes, rough or dry edges, energetic and slanted",
    "clean_script":  "smooth cursive with clean even strokes: formal, flowing, calligraphy, signature or wedding script",
    "handwritten":   "casual hand-printed letters, mostly NOT joined: pen, marker or kid lettering",
    "bubble":        "puffy, rounded, inflated or balloon letters",
    "blackletter":   "gothic / old english / fraktur letters with broken angular strokes",
    "condensed":     "tall narrow condensed capitals",
    "heavy_sans":    "bold or black sans-serif display (no serifs), wide or normal width",
    "slab":          "slab serif: thick square block serifs, including typewriter styles",
    "serif":         "ordinary serif (book, roman, italic, display serif) with no ornament",
    "western":       "ONLY ornamented wood type: tuscan or circus letters with spurs, split or decorated serifs. A plain serif, slab or condensed font is NOT western",
    "retro":         "retro display: 60s-70s groovy, art deco, diner or 80s",
    "grunge":        "distressed, scratched, cracked or dirty letters",
    "techno":        "futuristic, digital, pixel or sci-fi letters",
    "plain":         "plain everyday sans-serif text font (Arial, Helvetica style)",
    "novelty":       "anything else: stencil, striped, outline-only, shadowed, cut, themed shapes",
}
NAME_HINTS = [                                   # (regex on file + family name, kind), first hit wins; a guess only, the model's tag replaces it
    (r"brush|marker|paint|ink|graffit", "brush_script"),
    (r"bubble|puff|balloon|bouncy|chubby|jelly", "bubble"),
    (r"gothic|blackletter|fraktur|old ?english|textura|metal", "blackletter"),
    (r"grunge|distress|rough|dirty|scratch|crack|worn|grit|rust", "grunge"),
    (r"western|wanted|saloon|rodeo|cowboy|cowgirl|ranch|tuscan|circus|wood ?type|frontier|sheriff", "western"),
    (r"slab", "slab"),
    (r"script|signature|calligra|wedding|swash", "clean_script"),
    (r"hand|written|doodle|sketch|crayon|chalk|kid", "handwritten"),
    (r"condensed|narrow|compress|cond\b|tall", "condensed"),
    (r"retro|groovy|70s|80s|disco|deco|vintage|diner", "retro"),
    (r"pixel|digital|tech|future|cyber|robot|8.?bit|lcd", "techno"),
    (r"stencil|outline|shadow|inline|3d", "novelty"),
]


def log(msg):
    print(msg, flush=True)


def name_of(path: Path) -> tuple[str, str]:
    """(family, style) from the font's name table; the file name when it has none."""
    try:
        from fontTools.ttLib import TTFont
        t = TTFont(path, fontNumber=0, lazy=True)
        n = t["name"]
        fam = n.getDebugName(16) or n.getDebugName(1) or path.stem
        sty = n.getDebugName(17) or n.getDebugName(2) or "Regular"
        t.close()
        return fam.strip(), sty.strip()
    except Exception:
        return path.stem, "Regular"


def has_chars(path: Path) -> tuple[bool, bool, bool]:
    """(full A-Z, full a-z, digits) from the cmap."""
    from fontTools.ttLib import TTFont
    t = TTFont(path, fontNumber=0, lazy=True)
    cmap = t.getBestCmap() or {}
    t.close()
    up = all(ord(c) in cmap for c in UPPER); lo = all(ord(c) in cmap for c in LOWER); dg = all(ord(c) in cmap for c in "0123456789")
    return up, lo, dg


def ink(font, text, size_hint=0):
    """Render text black on white; return the boolean ink array (cropped) or None."""
    im = Image.new("L", (int(font.size * (len(text) + 2) * 1.3), int(font.size * 2.2)), 255)
    ImageDraw.Draw(im).text((font.size // 2, font.size // 3), text, font=font, fill=0)
    a = np.asarray(im) < 128
    if not a.any(): return None
    ys, xs = np.where(a)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def measure(path: Path) -> dict:
    """Code's look at one font: blank or identical letters (a symbol font maps letters to marks), width, weight, roughness."""
    f = ImageFont.truetype(str(path), 100, index=0)
    glyphs = [ink(f, c) for c in UPPER]
    if sum(g is None for g in glyphs) > 2: return {"bad": "blank letters"}
    shapes = {g.tobytes() + bytes(g.shape) for g in glyphs if g is not None}
    if len(shapes) < 20: return {"bad": "letters look alike (symbols or one shape)"}
    h = ink(f, "HAMBURGEFONSTIV")
    if h is None: return {"bad": "no ink"}
    H, W = h.shape
    area = h.sum(); edge = area - (h[1:-1, 1:-1] & h[:-2, 1:-1] & h[2:, 1:-1] & h[1:-1, :-2] & h[1:-1, 2:]).sum()
    return {"width": round(W / (15 * H), 3), "weight": round(float(area) / (W * H), 3), "rough": round(float(edge) / np.sqrt(area), 2)}


def sample(path: Path, out: Path, lower: bool, digits: bool):
    """The picture Hov and the model judge: two words big, the alphabet small."""
    W, Hh = 1000, 300
    im = Image.new("RGB", (W, Hh), "white"); d = ImageDraw.Draw(im)
    big = "Sample Type" if lower else "SAMPLE TYPE"
    small = ("ABCDEFGHIJKLM abcdefghijklm " if lower else "ABCDEFGHIJKLMNOPQRSTUVWXYZ ") + ("1998" if digits else "")
    for text, top, box_h in ((big, 14, 170), (small, 200, 80)):
        size = box_h
        while size > 12:
            f = ImageFont.truetype(str(path), size, index=0); bb = d.textbbox((0, 0), text, font=f)
            if bb[2] - bb[0] <= W - 40 and bb[3] - bb[1] <= box_h: break
            size = int(size * 0.92)
        bb = d.textbbox((0, 0), text, font=f)
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], top - bb[1] + (box_h - (bb[3] - bb[1])) / 2), text, font=f, fill="black")
    im.save(out)


def guess(text: str) -> str:
    t = text.lower()
    for rx, kind in NAME_HINTS:
        if re.search(rx, t): return kind
    return ""


def fid(fam: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", fam.lower()).strip("-")[:40] or "font"
    return f"{slug}-{hashlib.sha1(fam.lower().encode()).hexdigest()[:6]}"


def _one(path_s: str):
    path = Path(path_s)
    try:
        up, lo, dg = has_chars(path)
        if not up: return {"file": path.name, "skip": "no full A-Z"}
        m = measure(path)
        if "bad" in m: return {"file": path.name, "skip": m["bad"]}
        fam, sty = name_of(path)
        return {"file": path.name, "family": fam, "style": sty, "lower": lo, "digits": dg, "sha": hashlib.sha1(path.read_bytes()).hexdigest()[:12], **m}
    except Exception as e:
        return {"file": path.name, "skip": f"broken: {type(e).__name__}"}


STYLE_RANK = ["regular", "normal", "book", "roman", "medium", "bold", ""]


def rep_rank(r):
    s = r["style"].lower()
    for i, k in enumerate(STYLE_RANK):
        if k and s == k: return (0, i)
    return (1 if "italic" not in s and "oblique" not in s else 2, len(s))


def save_catalog(cat: dict):
    """Atomic: BENCH may be reading the catalog while tag writes it."""
    tmp = CATALOG.with_suffix(".json.tmp"); tmp.write_text(json.dumps(cat, indent=1)); tmp.replace(CATALOG)


def load_catalog() -> dict:
    try: return json.loads(CATALOG.read_text())
    except FileNotFoundError: return {"families": {}}


def cmd_scan(args):
    files = sorted(p for p in FONT_DIR.iterdir() if p.is_file() and p.suffix.lower() in EXTS)
    if args.limit: files = files[:args.limit]
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] FONTSORT scan: {len(files)} loose font files")
    t0 = time.time()
    if len(files) > 50:
        with Pool(8) as pool: rows = pool.map(_one, [str(p) for p in files], chunksize=16)
    else:
        rows = [_one(str(p)) for p in files]                       # a few files: no worker processes (and none started from a test module)
    skips = Counter(r["skip"].split(":")[0] for r in rows if "skip" in r)
    good = [r for r in rows if "skip" not in r]
    seen, fams = set(), {}
    for r in good:                                               # identical files once; then one entry per family
        if r["sha"] in seen: skips["same file twice"] += 1; continue
        seen.add(r["sha"]); fams.setdefault(r["family"].lower(), []).append(r)
    old = load_catalog()["families"]
    SAMPLES.mkdir(parents=True, exist_ok=True)
    out = {}
    for key, members in fams.items():
        members.sort(key=rep_rank); rep = members[0]; i = fid(rep["family"])
        prev = old.get(i, {})
        png = SAMPLES / f"{i}.png"
        if not png.exists() or prev.get("file") != rep["file"]:
            try: sample(FONT_DIR / rep["file"], png, rep["lower"], rep["digits"])
            except Exception as e: skips[f"sample failed"] += 1; continue
        out[i] = {"id": i, "family": rep["family"], "file": rep["file"], "style": rep["style"], "lower": rep["lower"], "digits": rep["digits"],
                  "width": rep["width"], "weight": rep["weight"], "rough": rep["rough"], "guess": guess(rep["file"] + " " + rep["family"]),
                  "members": [{"file": m["file"], "style": m["style"]} for m in members],
                  **{k: prev[k] for k in ("tag", "tagged_at") if k in prev}}
    save_catalog({"scanned_at": datetime.now().isoformat(timespec="seconds"), "files": len(files), "skipped": dict(skips), "families": out})
    log(f"  {len(good)} usable files in {len(out)} families; skipped {sum(skips.values())}: {dict(skips)}; {time.time() - t0:.0f} s")
    log(f"  done: {len(out)} families ready, 0 failed")


TAG_PROMPT = ("This image shows a font sample: two words large, then letters small. Judge ONLY the shapes of the letters, never what the words mean. 1) Are these real readable Latin letters (A-Z), or symbols, "
              "pictures or blank boxes? Do any letters show the word DEMO or a watermark in place of real letters? 2) Which ONE kind describes the font's look best, and optionally a second kind:\n{kinds}\n"
              "Answer JSON: {{\"letters\": true|false, \"demo\": true|false, \"kind\": \"<kind>\", \"second\": \"<kind or empty>\", \"look\": \"<5 words or fewer>\"}}")


def tag_one(png: Path) -> dict:
    import httpx, base64
    import forge
    kinds = "\n".join(f"- {k}: {v}" for k, v in KINDS.items())
    img = base64.b64encode(png.read_bytes()).decode()
    body = {"model": forge.LLM_MODEL, "temperature": 0, "max_tokens": 200, "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}},
                                                      {"type": "text", "text": TAG_PROMPT.format(kinds=kinds)}]}]}
    r = httpx.post(f"{forge.LLM_BASE_URL}/chat/completions", json=body, timeout=180); r.raise_for_status()
    a = forge.extract_json(r.json()["choices"][0]["message"]["content"])
    kind = str(a.get("kind", "")).strip().lower(); second = str(a.get("second", "") or "").strip().lower()
    return {"letters": bool(a.get("letters", True)), "demo": bool(a.get("demo", False)), "kind": kind if kind in KINDS else "novelty", "second": second if second in KINDS and second != kind else "",
            "look": str(a.get("look", ""))[:60], "raw_kind": kind if kind not in KINDS else ""}


def cmd_tag(args):
    import vision
    if not vision.up(): sys.exit("llama-server is not up with its vision projector: systemctl --user start llama-server")
    cat = load_catalog(); fams = cat["families"]
    ids = [i for i in (args.ids.split(",") if args.ids else fams) if i in fams and (args.redo or "tag" not in fams[i])]
    if args.limit: ids = ids[:args.limit]
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] FONTSORT tag: {len(ids)} families")
    ok = bad = 0; t0 = time.time()
    stop = datetime.strptime(args.until, "%H:%M").time() if args.until else None
    for n, i in enumerate(ids, 1):
        if stop and datetime.now().time() >= stop and datetime.now().hour < 12:
            log(f"  stopping at {args.until} as asked; {len(ids) - n + 1} left for the next run"); break
        try:
            fams[i]["tag"] = tag_one(SAMPLES / f"{i}.png"); fams[i]["tagged_at"] = datetime.now().isoformat(timespec="seconds"); ok += 1
        except Exception as e:
            bad += 1; log(f"  {i}: {type(e).__name__} {e}")
        if n % 25 == 0 or n == len(ids):
            save_catalog(cat); log(f"  {n}/{len(ids)}  {(time.time() - t0) / n:.1f} s each")
    save_catalog(cat)
    log(f"  done: {ok} tagged, {bad} failed")


def kind_of(f: dict, picks: dict | None = None) -> str:
    """Hov's move wins, then the model's tag, then the name guess; 'unsorted' when there is none. Not letters -> 'not_letters'."""
    p = (picks or {}).get(f["id"], {})
    if p.get("kind"): return p["kind"]
    t = f.get("tag")
    if t: return t["kind"] if t.get("letters", True) else "not_letters"
    return f.get("guess") or "unsorted"


def read_picks() -> dict:
    try: return json.loads(PICKS.read_text())
    except FileNotFoundError: return {}


def save_pick(i: str, keep, kind: str | None = None) -> dict:
    """BENCH's tap: keep true/false/None (None = not judged), and optionally move the font to another kind."""
    fams = load_catalog()["families"]
    if i not in fams: raise KeyError(i)
    if keep not in (True, False, None): raise ValueError("keep must be true, false or null")
    if kind is not None and kind not in KINDS: raise ValueError(f"unknown kind {kind!r}")
    out = {}
    def upd(d):
        rec = dict(d.get(i, {}))
        rec["keep"] = keep
        if kind is not None: rec["kind"] = kind
        rec["at"] = datetime.now().isoformat(timespec="seconds")
        d[i] = rec; out.update(rec)
        return d
    update_json(PICKS, {}, upd)
    return out


def cmd_sheet(args):
    from PIL import ImageFont as IF
    picks = read_picks(); fams = load_catalog()["families"]
    rows = [f for f in fams.values() if kind_of(f, picks) == args.kind][:args.n]
    if not rows: sys.exit(f"no fonts of kind {args.kind}")
    cols = 4; tw, th = 500, 180
    sheet = Image.new("RGB", (cols * tw, ((len(rows) + cols - 1) // cols) * th), "#CCCCCC"); lab = IF.truetype(str(FONT_DIR / "zillaslab/ZillaSlab-Medium.ttf"), 15)
    for n, f in enumerate(rows):
        t = Image.open(SAMPLES / f"{f['id']}.png").convert("RGB"); t.thumbnail((tw - 8, th - 30))
        x, y = n % cols * tw, n // cols * th; sheet.paste(t, (x + 4, y + 4))
        tg = f.get("tag") or {}
        ImageDraw.Draw(sheet).text((x + 6, y + th - 24), f"{n + 1}. {f['family'][:28]}  {tg.get('kind', '?')}/{tg.get('second', '')}  {tg.get('look', '')[:22]}", font=lab, fill="#111")
    (OUT / "sheets").mkdir(parents=True, exist_ok=True); p = OUT / "sheets" / f"{args.kind}-{datetime.now():%Y-%m-%d-%H%M}.jpg"
    sheet.save(p, quality=88); log(str(p))


def cmd_stats(args):
    picks = read_picks(); cat = load_catalog(); fams = cat["families"]
    c = Counter(kind_of(f, picks) for f in fams.values())
    log(f"{len(fams)} families from {cat.get('files')} files; tagged {sum('tag' in f for f in fams.values())}; kept {sum(1 for p in picks.values() if p.get('keep'))}")
    for k, n in c.most_common(): log(f"  {k:14} {n}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("--limit", type=int, default=0)
    t = sub.add_parser("tag"); t.add_argument("--limit", type=int, default=0); t.add_argument("--ids", default=""); t.add_argument("--redo", action="store_true"); t.add_argument("--until", default="", help="HH:MM (night hours): stop cleanly then, before a cycle")
    h = sub.add_parser("sheet"); h.add_argument("--kind", required=True); h.add_argument("--n", type=int, default=40)
    sub.add_parser("stats")
    a = ap.parse_args()
    {"scan": cmd_scan, "tag": cmd_tag, "sheet": cmd_sheet, "stats": cmd_stats}[a.cmd](a)


if __name__ == "__main__":
    main()
