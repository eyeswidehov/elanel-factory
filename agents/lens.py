#!/usr/bin/env python3
"""
lens-rev3-2026-10-31.py
Elanel Agent Factory — LENS (Agent 4: quality gate)
Created: 2026-10-24 03:10 PDT  (rev1)
rev3 2026-10-31 05:30 PDT — race fix: LENS no longer writes 03-designs.json from the copy it loaded at start (a BENCH
  decision made during the run was reverted when LENS finished; reproduced 05:15). Each variant's "lens" record is
  merged into a fresh read of the file under a lock (agents/queuefile.py), every 20 images and at the end.
rev2 2026-10-24 05:00 PDT — first run on 56 real renders: OCR cannot read arched/curved text (every emblem came back
  empty) and rev1 called that a FAIL. An empty read is now "unsure" (Hov looks); a wrong read stays a fail.

LENS checks every FORGE render against the two hard gates of the review rubric and gives it a 0-100 score so
BENCH can show Hov the likely winners first and the obvious rejects last. LENS never decides. It annotates.

Gate 1 — text correct (OCR, rapidocr on CPU, ~0.5 s/image):
    reads the render, compares to the brief's lines (fuzzy, rapidfuzz):
      match >= 85      pass
      60 .. 85         unsure (stylized type confuses OCR; Hov looks)
      < 60 / no text   FAIL text_mismatch
    an expected word found split across OCR fragments  -> FAIL broken_word      ("Cow" + "girl")
    expected phrase found twice                        -> FAIL text_duplicated
    punctuation in the OCR that is not in the lines    -> WARN punctuation       ("Denim.")
    a design with no text expected skips the gate.
Gate 2 — print-ready (pixels):
    corners near white (isolated on white)             else FAIL not_isolated
    artwork not touching the canvas edge               else FAIL touches_edge
    artwork fills 25-95% of the canvas                 else WARN fill_low / fill_high
    flat finish: <= 6 significant colors and >= 90% of artwork pixels near the palette, else WARN not_flat
Score: 100 minus penalties (FAIL 40, WARN 10, unsure 15, legibility/contrast up to 10). Gates failing cap at 45.

Reads:  queue/03-designs.json, queue/02-briefs.json (for lines when a render record lacks them), out/designs/*
Writes: v["lens"] = {score, gates:{text, print}, flags:[], ocr:[...], checked_at} per variant, out/lens-<date>.log
Deps (venv): pip install rapidocr-onnxruntime rapidfuzz pillow

Usage (from ~/elanel-factory, venv active):
  python3 agents/lens.py              # every render without a LENS record
  python3 agents/lens.py --all        # re-check everything (after tuning thresholds)
  python3 agents/lens.py --test <image.png> --lines "Cowgirl" "Glam"   # one image, prints the verdict
"""

import argparse
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from queuefile import DesignsWriter   # agents/queuefile.py (rev3)

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"

PASS, UNSURE = 85, 60
EDGE_BAND = 0.02        # 2% of canvas: artwork inside this band = touches edge
FILL_LO, FILL_HI = 0.25, 0.95
WHITE_TOL = 30
FLAT_MAX_COLORS = 6
FLAT_NEAR = 0.90

_ocr = None
def ocr():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    return _ocr


def logger():
    OUT.mkdir(exist_ok=True)
    f = open(OUT / f"lens-{datetime.now():%Y-%m-%d}.log", "a")
    def log(s):
        print(s); f.write(s + "\n"); f.flush()
    return log


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9&]+", "", s.lower())


# ---------------------------------------------------------------- gate 1: text
def check_text(path: Path, lines: list[str]) -> dict:
    from rapidfuzz import fuzz
    res, _ = ocr()(str(path))
    frags = [(r[1], float(r[2])) for r in (res or [])]
    found = [t for t, c in frags if c >= 0.35]
    out = {"expected": lines, "ocr": found, "flags": [], "gate": "pass", "match": None}
    if not lines:
        out["gate"] = "skip"
        if found and any(len(norm(t)) >= 3 for t in found):
            out["flags"].append("unexpected_text"); out["gate"] = "unsure"
        return out
    expected = norm(" ".join(lines)); got = norm(" ".join(found))
    if not got:
        out["gate"] = "unsure"; out["flags"].append("text_unreadable"); out["match"] = None; return out   # arched/script type; not evidence of a defect
    match = fuzz.ratio(expected, got)
    out["match"] = round(match)
    # a word split across fragments: "cow" + "girl" where "cowgirl" expected
    words = [norm(w) for l in lines for w in l.split()]
    fn = [norm(t) for t in found]
    for w in words:
        if len(w) < 5 or w in fn or any(w in t for t in fn):
            continue
        for i in range(len(fn) - 1):
            if fn[i] and fn[i + 1] and w.startswith(fn[i]) and (fn[i] + fn[i + 1]).startswith(w[: len(fn[i]) + 2]):
                out["flags"].append("broken_word"); break
    # duplicated phrase
    phrase = norm(lines[0]) if len(lines) == 1 else norm("".join(lines))
    if phrase and len(phrase) >= 4 and got.count(phrase) >= 2:
        out["flags"].append("text_duplicated")
    # stray punctuation
    raw = " ".join(found); allowed = set(re.findall(r"[^\w\s]", " ".join(lines)))
    stray = [c for c in set(re.findall(r"[,.;:!?]", raw)) if c not in allowed]
    if stray:
        out["flags"].append("punctuation")
    if "broken_word" in out["flags"] or "text_duplicated" in out["flags"] or match < UNSURE:
        out["gate"] = "fail"
        if match < UNSURE: out["flags"].append("text_mismatch")
    elif match < PASS or stray:
        out["gate"] = "unsure"
    return out


# ---------------------------------------------------------------- gate 2: print-ready
def check_print(path: Path, finish: str) -> dict:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    small = im.resize((256, 256), Image.BILINEAR); px = small.load()
    flags = []
    corners = [px[0, 0], px[255, 0], px[0, 255], px[255, 255]]
    if any(max(255 - c for c in p) > WHITE_TOL for p in corners):
        flags.append("not_isolated")
    # artwork mask: pixels not near white
    mask = [[max(255 - c for c in px[x, y]) > WHITE_TOL for x in range(256)] for y in range(256)]
    xs = [x for y in range(256) for x in range(256) if mask[y][x]]; ys = [y for y in range(256) for x in range(256) if mask[y][x]]
    if not xs:
        return {"gate": "fail", "flags": ["blank"], "fill": 0}
    band = int(256 * EDGE_BAND)
    if min(xs) < band or min(ys) < band or max(xs) > 255 - band or max(ys) > 255 - band:
        flags.append("touches_edge")
    fill = len(xs) / 65536
    if fill < FILL_LO: flags.append("fill_low")
    if fill > FILL_HI: flags.append("fill_high")
    out = {"flags": flags, "fill": round(fill, 2)}
    if finish == "flat":
        q = small.quantize(colors=16, method=Image.Quantize.MEDIANCUT).convert("RGB")
        counts = Counter(q.getpixel((x, y)) for y in range(256) for x in range(256) if mask[y][x])
        total = sum(counts.values())
        # merge anti-aliasing shades into their parent color (within 48), then keep colors with >= 2% share
        palette = []
        for c, n in counts.most_common():
            if n / total < 0.02: break
            if all(sum(abs(a - b) for a, b in zip(c, pc)) > 48 for pc in palette):
                palette.append(c)
        near = sum(1 for y in range(256) for x in range(256) if mask[y][x] and min(sum(abs(a - b) for a, b in zip(px[x, y], c)) for c in palette) <= 48)
        out["colors"] = len(palette); out["near_palette"] = round(near / max(total, 1), 2)
        if len(palette) > FLAT_MAX_COLORS or out["near_palette"] < FLAT_NEAR:
            flags.append("not_flat")
    out["gate"] = "fail" if any(f in ("not_isolated", "touches_edge", "blank") for f in flags) else ("unsure" if flags else "pass")
    return out


def score(text: dict, prnt: dict) -> int:
    s = 100
    for g in (text, prnt):
        if g["gate"] == "fail": s -= 40
        elif g["gate"] == "unsure": s -= 15
        s -= 10 * len([f for f in g.get("flags", []) if f in ("punctuation", "fill_low", "fill_high", "not_flat", "unexpected_text")])
    if text["gate"] == "fail" or prnt["gate"] == "fail":
        s = min(s, 45)
    return max(0, s)


def check_variant(path: Path, lines: list[str], finish: str) -> dict:
    t = check_text(path, lines); p = check_print(path, finish)
    return {"score": score(t, p), "gates": {"text": t["gate"], "print": p["gate"]},
            "flags": t["flags"] + p["flags"], "match": t.get("match"), "ocr": t["ocr"][:6], "fill": p.get("fill"),
            "colors": p.get("colors"), "checked_at": datetime.now().isoformat(timespec="seconds")}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--test"); ap.add_argument("--lines", nargs="*", default=[]); ap.add_argument("--finish", default="rich")
    args = ap.parse_args()
    log = logger()
    if args.test:
        print(json.dumps(check_variant(Path(args.test), args.lines, args.finish), indent=2)); return
    dp = QUEUE / "03-designs.json"
    designs = json.loads(dp.read_text()) if dp.exists() else sys.exit("queue/03-designs.json not found — run FORGE first")
    briefs = {}
    bp = QUEUE / "02-briefs.json"
    if bp.exists():
        for b in json.loads(bp.read_text())["briefs"]:
            for v in b.get("variants", []):
                briefs[(b["concept_id"], v["name"], b.get("briefed_at"))] = v.get("lines") or []
    n = fails = 0; t0 = time.time()
    w = DesignsWriter(dp)                       # rev3: merge-write; the in-memory `designs` is read-only from here on
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] LENS: checking renders")
    for c in designs["designs"]:
        for v in c.get("variants", []):
            if not v.get("file") or (v.get("lens") and not args.all):
                continue
            lines = v.get("lines") or briefs.get((c["concept_id"], v.get("name"), v.get("brief_at")), [])
            try:
                L = check_variant(OUT / v["file"], lines, v.get("finish") or c.get("finish") or "rich"); n += 1
                tag = "FAIL" if "fail" in L["gates"].values() else ("?   " if "unsure" in L["gates"].values() else "ok  ")
                if tag == "FAIL": fails += 1
                log(f"  {tag} {L['score']:3d}  {v['variant_id'][-28:]}  text={L['gates']['text']}({L['match']}) print={L['gates']['print']}  {','.join(L['flags']) or '-'}  ocr={L['ocr'][:3]}")
            except Exception as e:
                L = {"score": None, "error": str(e)[:200], "checked_at": datetime.now().isoformat(timespec="seconds")}
                log(f"  ERR     {v['variant_id'][-28:]}  {str(e)[:120]}")
            w.patch(c["concept_id"], v["variant_id"], lens=L)
            if n % 20 == 0:
                w.flush()
    st = w.flush()
    log(f"done: {n} checked, {fails} gate failures, {time.time()-t0:.0f}s  (LENS never decides; BENCH sorts by score)")
    if st["missing_variant"]:
        log(f"  note: {st['missing_variant']} variant(s) vanished from the file during the run; their LENS records were dropped")


if __name__ == "__main__":
    main()
