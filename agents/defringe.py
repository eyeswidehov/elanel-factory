#!/usr/bin/env python3
"""
defringe-rev3-2026-11-10.py
rev3 2026-11-10 PST — BENCH Spots also lists every defringe set in config/picture-sets.yaml.
rev2 2026-11-10 PST — the hand pass moved to BENCH /spots (Hov: "i am ok with building the BENCH taps"): `prepare` writes previews and numbered patches to out/defringe/cache/, save_pick stores Hov's taps.
Elanel Agent Factory — DEFRINGE: takes the paper out of splatter (Hov 2026-11-10: the white outline of the splatter "kills the design" on dark colors).
The image model draws on paper, so every black speck has a pale rim. On a black shirt the black goes and only the rim shows.

  defringe(rgba, paper) -> (rgba, body)   outside the subject's solid body, the paper color is taken out of every pixel: a pale rim goes transparent, red and turquoise
                                          keep their own color; the body is left as drawn apart from a 2 px soft choke. Paper patches beside the body and slivers reached
                                          from outside through paper-colored pixels are cleared too. An inked outline stops that flood, so bone inside a subject stays.
  pale_spots(orig, cleaned, paper)        the pale patches still opaque after defringe, numbered in a fixed order: for the hand pass.
  clear_picks(orig, cleaned, paper, pick) clears the patches picked by number, and any paper color inside the boxes.
  picks_for(art_dir, stem)                the hand picks for one picture, from <art_dir>/paper-picks.json: {"stem": {"spots": [6, 11], "boxes": [[x0, y0, x1, y1]]}} (boxes as shares).

WHY THERE IS A HAND PASS: some skull bone is exactly the paper's color (measured 2026-11-10: bone 5, paper 3-4 levels from the paper's median), so no rule can tell a walled-in
paper patch from a forehead. `python3 agents/defringe.py spots --art style/palette` draws the numbers; write the paper ones into paper-picks.json.
Settings were tuned on the 10 Outlaw Western grunge pictures only (1328 px renders); other art or other sizes are unproven. Meant for splatter art: it is an option, never automatic.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

PAPER_NEAR = 26      # a pixel this close to the paper (largest channel difference) counts as paper-colored
SPOT_MIN = .00015    # a numbered patch covers at least this share of the picture
ROOT = Path(__file__).resolve().parent.parent
ART_ROOT = ROOT / "out" / "art"
CACHE = ROOT / "out" / "defringe" / "cache"
CONFIG = ROOT / "config" / "factory.yaml"
PICKS_FILE = "paper-picks.json"


def paper_of(render):
    """The paper color of a render: the median of its 12 px edge ring."""
    a = np.asarray(render.convert("RGB")); r = 12
    ring = np.concatenate([a[:r].reshape(-1, 3), a[-r:].reshape(-1, 3), a[:, :r].reshape(-1, 3), a[:, -r:].reshape(-1, 3)])
    return np.median(ring, axis=0)


def _layers(a, paper):
    rgb, al = a[..., :3], a[..., 3] / 255
    near = np.abs(rgb - paper).max(-1) < PAPER_NEAR
    return rgb, al, near, (al > .5) & ~near


def defringe(rgba, paper, body_r=12, grow=9, choke=2, gain=1.35, seal=8, patch=.0004, sliver=45):
    a = np.asarray(rgba.convert("RGBA")).astype(float); rgb, al, near_paper, ink = _layers(a, paper)
    sealed = ndimage.binary_closing(ink, iterations=seal)                    # pale bone is cracked into small pockets of paper color: closing the ink joins them
    seed = ndimage.binary_opening(sealed, ndimage.iterate_structure(ndimage.generate_binary_structure(2, 1), body_r))   # thin splatter can't survive this
    lab, n = ndimage.label(seed)
    if n > 1:                                                                # the body is the big piece(s); a fat blob of splatter is not
        sz = ndimage.sum(seed, lab, range(1, n + 1)); seed = np.isin(lab, [i + 1 for i, s in enumerate(sz) if s > .12 * sz.max()])
    body = ndimage.binary_fill_holes(ndimage.binary_dilation(seed, iterations=grow) & (al > .5))     # highlights inside the subject stay
    pocket = ~ndimage.binary_closing(ink, iterations=2) & (al > .5)
    plab, pn = ndimage.label(pocket); pidx = np.arange(1, pn + 1); parea = ndimage.sum(pocket, plab, pidx)
    air = ndimage.binary_opening(al <= .5, iterations=2); near_air = ndimage.binary_dilation(air, iterations=10); big_paper = np.zeros_like(pocket)
    for i in pidx[parea > patch * pocket.size]:                              # measured on 10 pictures: bone sits inside the subject (ring air 0-.09), paper beside it (.10-.46)
        m = plab == i; rim = m & ~ndimage.binary_erosion(m); ring = ndimage.binary_dilation(m, iterations=25) & ~m
        if (al[ring] <= .5).mean() >= .2 or near_air[rim].mean() >= .1: big_paper |= m
    body &= ~ndimage.binary_dilation(big_paper, iterations=2)
    outside = ~body                                                          # slivers: flood in from outside through paper-colored pixels only
    body &= ~ndimage.binary_dilation(outside, iterations=sliver, mask=outside | near_paper)
    body = ndimage.binary_erosion(body, iterations=choke)
    soft = np.clip(ndimage.gaussian_filter(body.astype(float), 1.0), 0, 1)
    P = np.maximum(paper, 1)                                                 # how far each channel is below the paper
    am = np.clip(((P - rgb) / P).max(-1) * gain, 0, 1)
    col = np.clip((rgb - (1 - am[..., None]) * P) / np.maximum(am[..., None], 1e-3), 0, 255)
    out_rgb = soft[..., None] * rgb + (1 - soft[..., None]) * col
    out_al = soft * al + (1 - soft) * al * am
    return Image.fromarray(np.dstack([out_rgb, out_al * 255]).round().astype("uint8"), "RGBA"), body


def _pockets(orig, cleaned, paper):
    a = np.asarray(orig.convert("RGBA")).astype(float); _, al, near, ink = _layers(a, paper)
    pocket = ~ndimage.binary_closing(ink, iterations=2) & (al > .5) & (np.asarray(cleaned.convert("RGBA"))[..., 3] > 128)
    lab, n = ndimage.label(pocket); idx = np.arange(1, n + 1); ar = ndimage.sum(pocket, lab, idx)
    return lab, [int(i) for i in idx[ar > SPOT_MIN * pocket.size]], near & (al > .5), pocket


def pale_spots(orig, cleaned, paper):
    """[(number, x, y, area)] in pixels; the numbers are the ones clear_picks takes."""
    lab, keep, _, pocket = _pockets(orig, cleaned, paper)
    if not keep: return []
    return [(j, cx, cy, int(ar)) for j, ((cy, cx), ar) in enumerate(zip(ndimage.center_of_mass(pocket, lab, keep), ndimage.sum(pocket, lab, keep)), 1)]


def clear_picks(orig, cleaned, paper, pick):
    lab, keep, near, pocket = _pockets(orig, cleaned, paper); h, w = pocket.shape
    bad = [j for j in pick.get("spots", []) if not 1 <= j <= len(keep)]
    if bad: raise ValueError(f"no patch numbered {bad}; {len(keep)} patches on this picture")
    picked = np.isin(lab, [keep[j - 1] for j in pick.get("spots", [])])
    for x0, y0, x1, y1 in pick.get("boxes", []):
        b = np.zeros_like(pocket); b[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = True; picked |= b & near
    if not picked.any(): return cleaned
    grown = ndimage.binary_dilation(picked, iterations=40, mask=near)        # a pick's thin edges go with it
    soft = np.clip(ndimage.gaussian_filter(ndimage.binary_dilation(grown, iterations=1).astype(float), .8) * 1.6, 0, 1)
    new = np.asarray(cleaned.convert("RGBA")).copy(); new[..., 3] = np.round(new[..., 3] * (1 - soft)).astype("uint8")
    return Image.fromarray(new, "RGBA")


def picks_for(art_dir, stem):
    f = Path(art_dir) / "paper-picks.json"
    return (json.loads(f.read_text()).get(stem) or {}) if f.exists() else {}


def clean_piece(cutout, render, art_dir, stem):
    """Everything: defringe, then the hand picks for this picture if it has any."""
    paper = paper_of(render); new, _ = defringe(cutout, paper); pick = picks_for(art_dir, stem)
    return clear_picks(cutout, new, paper, pick) if pick else new


def art_folders():
    """The art folders that show on BENCH /spots: config defringe.art_folders."""
    import yaml
    folders = list((yaml.safe_load(CONFIG.read_text()).get("defringe") or {}).get("art_folders") or [])
    sets = CONFIG.with_name("picture-sets.yaml")
    if sets.exists(): folders += [s["art"] for s in yaml.safe_load(sets.read_text())["sets"] if s.get("defringe") and s["art"] not in folders]
    return folders


def art_slug(art):
    return re.sub(r"[^a-z0-9]+", "-", art.lower()).strip("-")


def sources(art):
    return {x.stem: x.stat().st_mtime_ns for x in sorted((ART_ROOT / art).glob("*.png")) if not x.name.endswith(".rejected.png")}


def manifest(art):
    f = CACHE / art_slug(art) / "manifest.json"
    return json.loads(f.read_text()) if f.exists() else None


def forget(art, stem):
    """A picture Hov removed (picset.remove) leaves the Spots cache at once, so the folder is not prepared again for it."""
    from queuefile import write_json_atomic
    m = manifest(art)
    if not m: return
    m["sources"].pop(stem, None); m["pictures"] = [p for p in m["pictures"] if p["stem"] != stem]
    write_json_atomic(CACHE / art_slug(art) / "manifest.json", m)


def is_fresh(art, m):
    return bool(m) and m.get("sources") == sources(art)


def cmd_prepare(art):
    """Previews and numbered patches for BENCH /spots. CPU only; a picture that is not a clean single object is left out. Numbers match clear_picks."""
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import typeset
    from queuefile import write_json_atomic
    src = sources(art); out = CACHE / art_slug(art); out.mkdir(parents=True, exist_ok=True); rows = []
    if not src: sys.exit(f"no pictures in {ART_ROOT / art}")
    for stem in src:
        f = ART_ROOT / art / f"{stem}.png"; cut = typeset.art_piece(f)
        if cut is None: print(f"  {stem}: not a clean single object, left out", flush=True); continue
        paper = paper_of(Image.open(f)); new, _ = defringe(cut, paper); w, h = new.size
        bg = Image.new("RGBA", new.size, (20, 20, 22, 255)); bg.alpha_composite(new); q = bg.convert("RGB"); q.thumbnail((1000, 1000), Image.LANCZOS); q.save(out / f"{stem}.jpg", quality=88)
        rows.append({"stem": stem, "img": f"{art_slug(art)}/{stem}.jpg", "w": q.width, "h": q.height, "spots": [{"n": j, "x": round(x / w, 4), "y": round(y / h, 4), "area": a} for j, x, y, a in pale_spots(cut, new, paper)]})
        print(f"  {stem}: {len(rows[-1]['spots'])} pale patches", flush=True)
    write_json_atomic(out / "manifest.json", {"art": art, "sources": src, "pictures": rows}); print(f"done: {len(rows)} ready, {len(src) - len(rows)} left out -> BENCH /spots")


def read_picks(art):
    f = ART_ROOT / art / PICKS_FILE
    return json.loads(f.read_text()) if f.exists() else {}


def save_pick(art, stem, spots, boxes, checked):
    """One picture's whole record: the patches tapped as paper, the boxes drawn, and whether Hov has finished it."""
    from queuefile import update_json
    pic = next((p for p in (manifest(art) or {}).get("pictures", []) if p["stem"] == stem), None)
    if pic is None: raise KeyError(stem)
    valid = {s["n"] for s in pic["spots"]}; spots = sorted({int(n) for n in spots})
    if set(spots) - valid: raise ValueError(f"no patch numbered {sorted(set(spots) - valid)}")
    clean = []
    for b in boxes:
        if len(b) != 4 or not (0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1): raise ValueError(f"bad box {b}")
        clean.append([round(float(v), 4) for v in b])
    rec = {k: v for k, v in (("spots", spots), ("boxes", clean), ("checked", bool(checked))) if v}
    def apply(d):
        if rec: d[stem] = rec
        else: d.pop(stem, None)
    update_json(ART_ROOT / art / PICKS_FILE, {}, apply); return rec


def cmd_spots(art):
    from datetime import date
    from PIL import ImageDraw, ImageFont
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import typeset
    d = typeset.ART_DIR / art; fs = sorted(x for x in d.glob("*.png") if not x.name.endswith(".rejected.png"))
    if not fs: sys.exit(f"no pictures in {d}")
    C, cols = 660, 3; rows = (len(fs) + cols - 1) // cols; sheet = Image.new("RGB", (cols * C, rows * C), (20, 20, 22)); dr = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(str(typeset.FONT_DIR / "zillaslab/ZillaSlab-Medium.ttf"), 22)
    for k, f in enumerate(fs):
        cut = typeset.art_piece(f)
        if cut is None: print(f"  {f.stem}: not a clean single object, left out"); continue
        paper = paper_of(Image.open(f)); new, _ = defringe(cut, paper); spots = pale_spots(cut, new, paper); s = (C - 16) / max(new.size)
        bg = Image.new("RGBA", new.size, (20, 20, 22, 255)); bg.alpha_composite(new); x0, y0 = k % cols * C + 8, k // cols * C + 8
        sheet.paste(bg.resize((round(new.width * s), round(new.height * s)), Image.LANCZOS).convert("RGB"), (x0, y0)); dr.text((x0 + 2, y0), f.stem[:48], font=font, fill=(255, 230, 0))
        for j, cx, cy, _ in spots: dr.text((x0 + cx * s + 2, y0 + cy * s - 10), str(j), font=font, fill=(0, 255, 120), stroke_width=2, stroke_fill=(0, 0, 0))
        print(f"  {f.stem}: {len(spots)} pale patches")
    dest = typeset.ROOT / "out" / "defringe" / f"spots-{typeset.slug(art)}-{date.today()}.jpg"; dest.parent.mkdir(parents=True, exist_ok=True); sheet.save(dest, quality=90)
    print(f"sheet: {dest}\nPut the paper ones in {d / 'paper-picks.json'}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] in ("spots", "prepare") and sys.argv[2] == "--art": (cmd_spots if sys.argv[1] == "spots" else cmd_prepare)(sys.argv[3])
    else: sys.exit("usage: defringe.py spots|prepare --art style/palette")
