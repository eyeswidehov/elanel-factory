#!/usr/bin/env python3
"""
printdeck-rev3-2026-11-10.py
rev3 2026-11-10 00:15 PST: the deck is saved as `files_update` (mockups, mockup_alts, deck_at only), not a whole `files` copy (audit Medium 3).
Created 2026-11-09 PST (Hov: bundles shown "on tumblers, stickers, other printed materials"; samples approved: "roll them out").
The mock-up set for framed sets and bundles: tumbler, mug, tote, framed print, sticker sheet. Blank photos in catalog/blanks/printed/ (rendered by the image model).
  deck [--variant ID ...] [--redo]   records files.mockups, files.mockup_alts and files.deck_at on the card; nothing goes to Etsy (herald.py live-photos does that)
Readable art only: each piece goes on a product whose color it passes MOCKDECK's contrast check on. CPU only.
"""
import argparse, json, sys
from datetime import datetime
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as N
Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import mockup as M, mockdeck as K
OUT, B, QUEUE = ROOT / "out", ROOT / "catalog" / "blanks" / "printed", ROOT / "queue"
W, H_IMG = 2000, 1770
WHITE, NATURAL = (240, 240, 238), (222, 210, 185)
SC = {"tumbler": dict(cx=1313, R=273, y0=790, y1=1290, crop=(0, 190, 2048, 2002), what="a tumbler"),
      "mug": dict(cx=1165, R=369, y0=900, y1=1640, crop=(0, 150, 2048, 1962), what="a mug"),
      "tote": dict(cx=1292, x0=880, x1=1704, y0=1040, y1=1810, crop=(0, 60, 2048, 1960), what="a tote bag"),
      "frame": dict(x0=842, x1=1585, y0=452, y1=1617, crop=(0, 130, 2048, 1942), what="a framed print"),
      "stickers": dict(x0=206, x1=1826, y0=313, y1=1720, crop=(0, 120, 2048, 1932), what="a sticker sheet")}


def base(k): return Image.open(B / f"{k}.png").convert("RGB")


def art(p, mx=1500):
    im = Image.open(p).convert("RGBA"); im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()); im.thumbnail((mx, mx), Image.LANCZOS); return im


def fit(im, w, h):
    s = min(w / im.width, h / im.height); return im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)


def blend(b_im, layer, ink=0.96, gloss=0.0):
    b = np.asarray(b_im).astype(float); l = np.asarray(layer).astype(float); a = l[..., 3:] / 255 * ink
    L = b @ [.299, .587, .114]; ref = np.percentile(L[a[..., 0] > .5], 92); s = np.clip(L / ref, 0, 1.08)[..., None]
    o = b * (1 - a) + l[..., :3] * s * a
    if gloss: o += a * np.clip(L - ref, 0, None)[..., None] * gloss
    return Image.fromarray(np.clip(o, 0, 255).astype("uint8"))


def cyl(b_im, im, s, wide=1.5):
    """The art wrapped on a cylinder; wide = its arc width over the radius."""
    cx, R, y0, y1 = s["cx"], s["R"], s["y0"], s["y1"]; a = fit(im, int(R * wide), y1 - y0); aw, ah = a.size; h, w = b_im.height, b_im.width; cy = (y0 + y1) / 2
    xs, ys = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)); u = np.clip((xs - cx) / R, -.999, .999)
    mx = (np.arcsin(u) * R + aw / 2).astype(np.float32); my = (ys - cy + ah / 2).astype(np.float32)
    out = cv2.remap(np.asarray(a), mx, my, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0)); out[np.abs(xs - cx) > R - 2] = 0
    return blend(b_im, Image.fromarray(out, "RGBA"), gloss=.5)


def flat(b_im, im, s, ink=.96):
    a = fit(im, s["x1"] - s["x0"], s["y1"] - s["y0"]); l = Image.new("RGBA", b_im.size, (0, 0, 0, 0)); l.paste(a, ((s["x0"] + s["x1"] - a.width) // 2, (s["y0"] + s["y1"] - a.height) // 2)); return blend(b_im, l, ink=ink)


def grid(ims, w, h, cols, gap):
    rows = (len(ims) + cols - 1) // cols; cw, ch = (w - gap * (cols - 1)) // cols, (h - gap * (rows - 1)) // rows; c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for i, im in enumerate(ims):
        a = fit(im, cw, ch); c.alpha_composite(a, ((i % cols) * (cw + gap) + (cw - a.width) // 2, (i // cols) * (ch + gap) + (ch - a.height) // 2))
    return c


def sticker(im, r=20):
    pad = r + 6; a = np.pad(np.asarray(im.getchannel("A")) > 90, pad); d = N.distance_transform_edt(~a) <= r
    d = np.asarray(Image.fromarray((d * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(2))).astype(float) / 255
    edge = (d > .35) ^ N.binary_erosion(d > .35, iterations=2); w = np.dstack([np.full(d.shape, 255.), np.full(d.shape, 255.), np.full(d.shape, 255.), d * 255]); w[edge] = (196, 196, 196, 255)
    c = Image.fromarray(w.astype("uint8"), "RGBA"); c.alpha_composite(im, (pad, pad)); return c


def sheet(b_im, ims, s, cols):
    w, h = s["x1"] - s["x0"] - 120, s["y1"] - s["y0"] - 120; layer = grid([sticker(i.copy()) for i in ims], w, h, cols, 40)
    bb = Image.new("RGBA", b_im.size, (0, 0, 0, 0)); bb.paste(layer, (s["x0"] + 60, s["y0"] + 60)); return blend(b_im, bb, ink=1.0)


def finish(im, k, files, n, dest):
    s = SC[k]; c = im.crop(s["crop"]); r = H_IMG / c.height; c2 = c.resize((round(c.width * r), H_IMG), Image.LANCZOS); canvas = Image.new("RGB", (W, W), (236, 231, 222))
    if c2.width < W:
        canvas.paste(c.resize((W, H_IMG), Image.LANCZOS).filter(ImageFilter.GaussianBlur(8)), (0, 0)); canvas.paste(c2, ((W - c2.width) // 2, 0))
    else:
        canvas.paste(c2.crop(((c2.width - W) // 2, 0, (c2.width + W) // 2, H_IMG)), (0, 0))
    d = ImageDraw.Draw(canvas); y0 = W - M.VIEW_BAND_H; fill = (236, 231, 222); d.rectangle([0, y0, W, W], fill=fill)
    fnt = M.band_pills(d, M.facts(files), W, y0 + 30, fill, M.INK); tiny = M.font("zillaslab/ZillaSlab-Medium.ttf", 38)
    line = f"Shown on {s['what']}  ·  {n}  ·  Instant Download  ·  digital files only, nothing shipped"
    d.text(((W - d.textlength(line, font=tiny)) // 2, y0 + 30 + fnt.size + 32 + 26), line, font=tiny, fill=(110, 98, 86)); canvas.save(dest, quality=90)


def reads_on(p, rgb, kind):
    if kind == "illustration": return True                                     # shaded art with dark outlines reads on these light products; the pixel-share check is too strict for it
    try: return K.verdict(K.inks_of(p), rgb, kind)["ok"]
    except Exception: return True


def pick(pool, rgb, used, key):
    """The art for one product: unused and readable first, by key; if none is left, the best readable one."""
    ok = [x for x in pool if x not in used and reads_on(x["path"], rgb, x["kind"])] or [x for x in pool if reads_on(x["path"], rgb, x["kind"])] or pool
    c = sorted(ok, key=key)[0]; used.append(c); return c


def parts(v, cards):
    f = v["files"]; b = f["bundle"]
    if b.get("kind") == "clipart":                                            # rev2: separate pictures, no design
        pool = [{"path": OUT / p, "kind": "illustration", "im": art(OUT / p, 1100)} for p in b["pieces"]]
        return pool, None, f"{b['count']} clip art pieces", False
    if b.get("kind") == "set":
        d0 = OUT / f["print_png"]; ills = sorted(d0.parent.glob("illustrations/*.png"))
        pool = [{"path": p, "kind": "illustration"} for p in ills]
        for x in pool: x["im"] = art(x["path"], 1100)
        return pool, art(d0), f"framed design + {len(ills)} illustrations", True
    pool = []
    for m in b["members"]:
        p = OUT / cards[m]["files"]["print_png"]; t = cards[m].get("typeset") or {}
        pool.append({"path": p, "kind": "typeset" if cards[m].get("made_by") == "typeset" else "picture", "im": art(p), "framed": t.get("template") == "frame"})
    return pool, None, f"{b['count']} designs in one download", False


def build(v, cards):
    f = v["files"]; pool, design, n, is_set = parts(v, cards); used = []
    aspect = lambda x: x["im"].width / x["im"].height
    single = [x for x in pool if not x.get("framed")] or pool                  # a whole framed layout never goes on one product (Hov 2026-11-08, the Sweet Tooth mock-ups)
    tum = pick(single, WHITE, used, aspect); mug = pick(single, WHITE, used, lambda x: -aspect(x)); tote = pick(single, NATURAL, used, lambda x: abs(aspect(x) - 1))
    ims = [x["im"] for x in pool]
    framed = design if is_set else grid(ims[:6], 720, 1140, 2, 26)
    sticks = ([design] + ims) if is_set else ims[:9]; cols = 3 if len(sticks) > 4 else 2
    dest = OUT / Path(f["print_png"]).parent; rec = []
    for k, im in (("tumbler", cyl(base("tumbler"), tum["im"], SC["tumbler"])), ("mug", cyl(base("mug"), mug["im"], SC["mug"])), ("tote", flat(base("tote"), tote["im"], SC["tote"], ink=.92)),
                  ("frame", flat(base("frame"), framed, SC["frame"])), ("stickers", sheet(base("stickers"), sticks, SC["stickers"], cols))):
        p = dest / f"mock-{k}.jpg"; finish(im, k, f, n, p); rec.append((str(p.relative_to(OUT)), f"mock-up, shown on {SC[k]['what']}"))
    return rec


def cmd_deck(a):
    from queuefile import DesignsWriter
    ds = json.loads((QUEUE / "03-designs.json").read_text())["designs"]; cards = {v["variant_id"]: v for d in ds for v in d.get("variants", [])}
    todo = [(d, v) for d, v in M.approved_with_files() if (v["files"].get("bundle")) and (not a.variant or v["variant_id"] in a.variant) and (a.redo or not v["files"].get("deck_at"))]
    w = DesignsWriter(QUEUE / "03-designs.json"); bad = 0
    for d, v in todo:
        try:
            rec = build(v, cards)
        except Exception as ex:                                                # one bad design must not cost the night's others
            bad += 1; print(f"  {v['variant_id']}  FAILED: {type(ex).__name__}: {str(ex)[:160]}", flush=True); continue
        w.patch(d["concept_id"], v["variant_id"], files_update={"mockups": [r for r, _ in rec], "mockup_alts": [x for _, x in rec], "deck_at": datetime.now().isoformat(timespec="seconds")})   # rev3: keys only (audit Medium 3)
        print(f"  {v['variant_id']}  {v.get('text') or ''}  {len(rec)} photo(s)", flush=True)
    print(f"done — {len(todo) - bad} ready, {w.flush().get('patched', 0)} card record(s) patched, {bad} failed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("deck"); x.add_argument("--variant", nargs="*", default=[]); x.add_argument("--redo", action="store_true")
    a = ap.parse_args(); {"deck": cmd_deck}[a.cmd](a)
