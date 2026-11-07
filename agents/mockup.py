#!/usr/bin/env python3
"""
mockup-rev1-2026-11-06.py
Elanel Agent Factory — MOCKUP (listing images: the preview card; shirt composites and the video come later)
Created: 2026-11-06 21:55 PST (rev1); look settled 22:50 PST: safe zone (the central 75% survives Etsy's square, portrait and landscape
thumbnail crops; help article 115015663347), light band, Rokkitt pills, paper tone keyed to the design (bold set).
OPEN 4 (Hov 2026-11-06): image 1 of every listing is a PREVIEW CARD: the design on a plain background with the formats and
"instant download". Everything on the card is read from the design's file record (the files that were written), never typed in.
CPU only (PIL). Writes card.jpg beside the design's files; HERALD puts it first among the listing photos once wired (rev22).

Commands:
  card [--variant ID ...] [--all] [--redo]      make card.jpg for approved designs with files (default: those without a card)
  samples [--n 4] [--out DIR]                   a few cards of different kinds plus a contact sheet, for Hov to judge; records nothing
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
FONTS = ROOT / "fonts"

CARD_PX = 2000                      # square, like HERALD's other listing photos (IMG_PX)
PAPER = (246, 241, 231)             # the card's plain background
INK = (43, 37, 32)                  # the band
CREAM = (246, 241, 231)
BAND_H = 330
MARGIN = 110
PRINT_DPI = 300
LOOKS = {                                   # Hov picks one (2026-11-06); the chosen one becomes DEFAULT_LOOK
    "dark":    {"band": "bottom", "band_fill": INK,   "text": CREAM, "pill_text": CREAM, "font": "oswald/Oswald-VF.ttf", "weight": "Bold", "size": (2000, 2000)},
    "light":   {"band": "bottom", "band_fill": (236, 229, 215), "text": INK, "pill_text": INK, "font": "rokkitt/Rokkitt-VF.ttf", "weight": "ExtraBold", "size": (2000, 2000)},
    "top":     {"band": "top",    "band_fill": INK,   "text": CREAM, "pill_text": CREAM, "font": "oswald/Oswald-VF.ttf", "weight": "Bold", "size": (2000, 1500)},
    "safe":    {"band": "safe",   "band_fill": (236, 229, 215), "text": INK, "pill_text": INK, "font": "rokkitt/Rokkitt-VF.ttf", "weight": "ExtraBold", "size": (2000, 2000)},
    "caption": {"band": "none",   "band_fill": None,  "text": INK, "pill_text": INK, "font": "zillaslab/ZillaSlab-Medium.ttf", "weight": None, "size": (2000, 2000)},
}
PAPERS_SUBTLE = {                           # the quieter set, kept for the record (grid --subtle); Hov chose the bold set 2026-11-06 22:50
    "cream":  (246, 241, 231), "sand": (236, 228, 212), "sage": (226, 234, 222), "ice": (232, 238, 242),
    "blush":  (247, 230, 232), "aqua": (224, 239, 238), "butter": (248, 241, 216), "lilac": (238, 232, 243),
}
PAPERS = {                                  # paper tones (Hov 2026-11-06 22:50: "Bold tones"); a typeset palette maps to one, a picture design gets a tint of its own hue
    "cream":  (246, 241, 231), "sand": (228, 214, 190), "sage": (210, 226, 204), "ice": (216, 228, 238),
    "blush":  (244, 216, 220), "aqua": (204, 230, 228), "butter": (246, 234, 190), "lilac": (228, 220, 240),
}
PALETTE_PAPER = {"gingerbread": "cream", "retro": "sand", "evergreen": "sage", "classic": "ice", "blush": "blush", "atomic": "aqua", "turquoise": "aqua"}
TONES = True                                # Hov 2026-11-06: vary the card tone across the shop grid
DEFAULT_LOOK = "safe"                       # Hov 2026-11-06 22:10 "Light band", then 22:45 the safe-zone version of it (survives Etsy's three crops)
SAFE = 0.75                                 # Etsy crops the first photo to square, portrait and landscape thumbnails, centered (help article
                                            # 115015663347): on a square card the middle 75% in each direction survives all three


def font(name: str, size: int, weight: str | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / name), size)
    if weight:
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
    return f


def facts(files: dict) -> dict:
    """What the card may say, from the record and the files themselves."""
    b = files.get("bundle") or {}
    src = OUT / (files.get("print_png") or files.get("transparent_png"))
    with Image.open(src) as im:
        w, h = im.size
        clear = im.mode == "RGBA" and im.getchannel("A").getextrema()[0] == 0
    f = {"src": src, "w": w, "h": h, "transparent": clear, "count": int(b.get("count") or 1) if b else 1}
    fmts = []
    if b:
        f["svg"] = any("svg" in x.lower() for x in b.get("formats") or [])
        f["cut"] = bool(b.get("cut"))
        f["png"] = True
    else:
        f["svg"] = bool(files.get("svg")); f["cut"] = bool(files.get("cut_svg")); f["png"] = bool(files.get("print_png") or files.get("transparent_png"))
    if f["svg"]: fmts.append("SVG")
    if f["png"]: fmts.append("PNG")
    f["formats"] = fmts
    return f


def paper_for(files: dict, card: dict | None, art: Image.Image) -> tuple:
    """The card's paper tone. A bundle stays cream (its collage carries the color). A typeset design takes its palette's paper. A picture
    design gets a faint tint of its dominant hue. A tone too close to the design's own light colors falls back to a contrasting one."""
    import colorsys
    if not TONES or files.get("bundle"):
        return PAPERS["cream"]
    pal = ((card or {}).get("typeset") or {}).get("palette")
    if pal in PALETTE_PAPER:
        tone = PAPERS[PALETTE_PAPER[pal]]
    else:
        small = art.convert("RGBA").resize((64, 64)); px = [p for p in small.getdata() if p[3] > 200]
        if not px:
            return PAPERS["cream"]
        hs = []
        for r, g, b, a in px:
            h, l, sat = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            if sat > 0.25 and 0.15 < l < 0.85: hs.append(h)
        if not hs:
            return PAPERS["cream"]
        import statistics
        h = statistics.median(hs)
        r, g, b = colorsys.hls_to_rgb(h, 0.93, 0.35)
        tone = (int(r * 255), int(g * 255), int(b * 255))
    # contrast: the design must not vanish into its paper (its lightest big color vs the tone)
    small = art.convert("RGBA").resize((64, 64)); light = [p for p in small.getdata() if p[3] > 200 and min(p[:3]) > 200]
    if light and len(light) > 0.35 * sum(1 for p in small.getdata() if p[3] > 200):
        return PAPERS["sand"] if tone != PAPERS["sand"] else PAPERS["sage"]
    return tone


def pill(draw: ImageDraw.ImageDraw, xy, text: str, fnt, fill, outline, pad=(34, 16), radius=28, text_fill=None):
    x, y = xy
    tw = draw.textlength(text, font=fnt); th = fnt.size
    box = [x, y, x + tw + 2 * pad[0], y + th + 2 * pad[1]]
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=4)
    draw.text((x + pad[0], y + pad[1] - fnt.size * 0.12), text, font=fnt, fill=text_fill or (outline if fill is None else CREAM if fill == INK else INK))
    return box[2]


def make_card(files: dict, dest: Path, look: str | None = None, card_rec: dict | None = None) -> dict:
    f = facts(files)
    L = LOOKS[look or DEFAULT_LOOK]
    W, H = L["size"]; band = L["band"]; bh = BAND_H if band != "none" else 0
    art = Image.open(f["src"]).convert("RGBA")
    paper = paper_for(files, card_rec, art)
    band_fill = tuple(max(0, c - 12) for c in paper) if L["band_fill"] and L["text"] == INK else L["band_fill"]   # a light band is the paper, a shade deeper
    card = Image.new("RGB", (W, H), paper)
    cap_h = 130 if band == "none" else 0                            # the caption look keeps one line of text under the art
    if band == "safe":                                              # the whole message inside the central SAFE square
        zx, zy = int(W * (1 - SAFE) / 2), int(H * (1 - SAFE) / 2); zw, zh = W - 2 * zx, H - 2 * zy
        bh = 260; gap = 40
        box_w, box_h = zw - 2 * 40, zh - bh - gap
    else:
        box_w, box_h = W - 2 * MARGIN, H - bh - cap_h - 2 * MARGIN
    art.thumbnail((box_w, box_h), Image.LANCZOS)
    ax = (W - art.width) // 2
    if band == "safe":
        ay = zy + (box_h - art.height) // 2
    else:
        ay = (bh if band == "top" else 0) + MARGIN + (box_h - art.height) // 2
    if f["transparent"] and f["count"] == 1:                       # a soft shadow lifts a transparent design off the paper
        sh = Image.new("RGBA", (art.width + 120, art.height + 120), (0, 0, 0, 0))
        sh.paste(Image.new("RGBA", art.size, (60, 50, 40, 70)), (60, 72), art)
        sh = sh.filter(ImageFilter.GaussianBlur(28))
        card.paste(sh, (ax - 60, ay - 60), sh)
    card.paste(art, (ax, ay), art)
    d = ImageDraw.Draw(card)
    big = font(L["font"], 72, L["weight"]); small = font(L["font"], 44, L["weight"]); tiny = font("zillaslab/ZillaSlab-Medium.ttf", 40)
    labels = ([f"{f['count']} DESIGNS"] if f["count"] > 1 else []) + f["formats"] + (["+ CUT FILES"] if f["cut"] else [])
    if f["count"] == 1:
        line = f"{f['w']} x {f['h']} px  ·  {f['w'] / PRINT_DPI:.0f} x {f['h'] / PRINT_DPI:.0f} in at {PRINT_DPI} DPI" + ("  ·  transparent background" if f["transparent"] else "")
    else:
        line = f"{f['count']} designs in one download" + ("  ·  every design with cut files" if f["cut"] else "")
    right = "INSTANT DOWNLOAD"
    if band == "safe":                                              # pills and fine print centered on one band inside the zone
        y_band = zy + zh - bh
        d.rectangle([0, y_band, W, y_band + bh], fill=band_fill)
        tc = L["text"]
        fnt = big
        pills_w = sum(d.textlength(t, font=fnt) + 68 for t in labels) + 26 * (len(labels) - 1)
        if pills_w > zw - 80:
            fnt = font(L["font"], 58, L["weight"]); pills_w = sum(d.textlength(t, font=fnt) + 68 for t in labels) + 26 * (len(labels) - 1)
        x = (W - pills_w) // 2; y0 = y_band + 36
        for i, t in enumerate(labels):
            solid = f["count"] > 1 and i == 0
            x = pill(d, (x, y0), t, fnt, tc if solid else None, tc, text_fill=(band_fill if solid else tc)) + 26
        sub = right.title() + "  ·  " + line
        sf = tiny
        if d.textlength(sub, font=sf) > zw - 80:
            sf = font("zillaslab/ZillaSlab-Medium.ttf", 34)
        d.text(((W - d.textlength(sub, font=sf)) // 2, y0 + fnt.size + 32 + 28), sub, font=sf, fill=(110, 98, 86))
    elif band == "none":                                            # caption: one quiet line, no pills
        cap = "  ·  ".join(labels + [right.title()]) + "\n" + line
        y = H - MARGIN - 100
        d.multiline_text((MARGIN, y), cap, font=tiny, fill=(120, 108, 96), spacing=16)
    else:
        y_band = H - bh if band == "bottom" else 0
        d.rectangle([0, y_band, W, y_band + bh], fill=band_fill)
        y0 = y_band + 62; tc = L["text"]
        rw = d.textlength(right, font=big)
        pills_w = sum(d.textlength(t, font=big) + 68 + 26 for t in labels)
        fits = MARGIN + pills_w + 60 + rw <= W - MARGIN
        if not fits:                                                 # one size down first; a still-wide pill row pushes INSTANT DOWNLOAD to the second line
            big = font(L["font"], 62, L["weight"]); rw = d.textlength(right, font=big)
            pills_w = sum(d.textlength(t, font=big) + 68 + 26 for t in labels)
            fits = MARGIN + pills_w + 60 + rw <= W - MARGIN
        x = MARGIN
        for i, t in enumerate(labels):
            solid = f["count"] > 1 and i == 0
            x = pill(d, (x, y0), t, big, tc if solid else None, tc, text_fill=(band_fill if solid else tc)) + 26
        y1 = y0 + 150
        if fits:
            d.text((W - MARGIN - rw, y0 + 16), right, font=big, fill=tc)
        else:
            rw2 = d.textlength(right, font=small); d.text((W - MARGIN - rw2, y1 - 6), right, font=small, fill=tc)
        d.text((MARGIN, y1), line, font=tiny, fill=(200, 190, 178) if tc == CREAM else (110, 98, 86))
    dest.parent.mkdir(parents=True, exist_ok=True)
    card.save(dest, quality=92)
    return {"card": str(dest.relative_to(OUT)), "formats": f["formats"], "cut": f["cut"], "count": f["count"], "look": look or DEFAULT_LOOK, "paper": paper}


def approved_with_files():
    designs = json.loads((QUEUE / "03-designs.json").read_text())["designs"]
    for d in designs:
        for v in d.get("variants", []):
            if v.get("status") in ("approved", "hov_star") and v.get("files") and (v["files"].get("print_png") or v["files"].get("transparent_png")):
                yield d, v


def cmd_samples(args):
    out = Path(args.out).resolve() if args.out else OUT / "mockups" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    picks, kinds = [], set()
    for d, v in approved_with_files():
        fl = v["files"]
        kind = ("bundle" if fl.get("bundle") else "typeset-cut" if fl.get("cut_svg") else "typeset-print" if v.get("made_by") == "typeset"
                else "picture-svg" if fl.get("svg") else "picture")
        if kind in kinds: continue
        kinds.add(kind); picks.append((kind, d, v))
        if len(picks) >= args.n: break
    paths = []
    for kind, d, v in picks:
        p = out / f"{kind}-{v['variant_id'][-24:]}.jpg"
        info = make_card(v["files"], p); paths.append(p)
        print(f"{kind:14s} {v['variant_id']}  {info}")
    cols = 2; rows = (len(paths) + cols - 1) // cols; th = 900
    sheet = Image.new("RGB", (cols * th, rows * th), (255, 255, 255))
    for i, p in enumerate(paths):
        im = Image.open(p); im.thumbnail((th - 20, th - 20))
        sheet.paste(im, ((i % cols) * th + 10, (i // cols) * th + 10))
    sp = out / "sheet.jpg"; sheet.save(sp, quality=88); print(f"sheet -> {sp}")


def cmd_looks(args):
    """One design (or the first typeset design with cut files) in every look, plus a sheet, for Hov to pick."""
    out = Path(args.out).resolve() if args.out else OUT / "mockups" / "looks"
    out.mkdir(parents=True, exist_ok=True)
    pick = None
    for d, v in approved_with_files():
        if (args.variant and v["variant_id"] == args.variant) or (not args.variant and v["files"].get("cut_svg")):
            pick = v; break
    if not pick: sys.exit("no design to draw")
    paths = []
    for name in LOOKS:
        p = out / f"{name}.jpg"; make_card(pick["files"], p, look=name); paths.append(p); print(f"{name:8s} -> {p}")
        crops(p, out / f"{name}-crops.jpg")
    th = 1000; sheet = Image.new("RGB", (2 * th, 2 * th), (255, 255, 255))
    for i, p in enumerate(paths):
        im = Image.open(p); im.thumbnail((th - 20, th - 20)); sheet.paste(im, ((i % 2) * th + 10, (i // 2) * th + 10))
    sp = out / "sheet.jpg"; sheet.save(sp, quality=88); print(f"sheet -> {sp}")


def crops(card_path: Path, out: Path) -> Path:
    """The three centered thumbnail crops Etsy makes of a first photo (square, portrait 3:4, landscape 4:3), side by side."""
    im = Image.open(card_path); W, H = im.size
    views = {"square": im, "portrait 3:4": im.crop(((W - int(H * 0.75)) // 2, 0, (W + int(H * 0.75)) // 2, H)),
             "landscape 4:3": im.crop((0, (H - int(W * 0.75)) // 2, W, (H + int(W * 0.75)) // 2))}
    th = 700; sheet = Image.new("RGB", (3 * th + 80, th + 120), (255, 255, 255)); d = ImageDraw.Draw(sheet)
    lab = font("zillaslab/ZillaSlab-Medium.ttf", 34)
    for i, (name, v) in enumerate(views.items()):
        v = v.copy(); v.thumbnail((th, th)); x = 20 + i * (th + 20)
        sheet.paste(v, (x + (th - v.width) // 2, 20 + (th - v.height) // 2)); d.text((x, th + 50), name, font=lab, fill=(40, 40, 40))
    sheet.save(out, quality=88); return out


def cmd_grid(args):
    """N approved designs as cards in the shop grid (4 across), for judging tone variety; records nothing."""
    out = Path(args.out).resolve() if args.out else OUT / "mockups" / "grid"
    out.mkdir(parents=True, exist_ok=True)
    if args.subtle:
        PAPERS.update(PAPERS_SUBTLE)
    picks = []
    for d, v in approved_with_files():
        if v.get("made_by") == "typeset" and not v["files"].get("bundle"): picks.append(v)
    import random; random.Random(args.seed).shuffle(picks)
    picks = picks[: args.n]
    th = 500; cols = 4; rows = (len(picks) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * th + 50, rows * th + 50), (255, 255, 255))
    for i, v in enumerate(picks):
        p = out / f"{v['variant_id'][-20:]}.jpg"; make_card(v["files"], p, look=args.look, card_rec=v)
        im = Image.open(p); im.thumbnail((th - 10, th - 10)); sheet.paste(im, (10 + (i % cols) * th, 10 + (i // cols) * th))
    sp = out / "grid.jpg"; sheet.save(sp, quality=88); print(f"{len(picks)} cards -> {sp}")


def cmd_card(args):
    """card.jpg for approved designs with files; `files.card` is recorded on the design card (queue/03-designs.json, through the lock).
    HERALD reads the card from there and puts it first among the listing photos."""
    from queuefile import DesignsWriter        # agents/queuefile.py: merge-write of 03 by variant_id
    todo = [(d, v) for d, v in approved_with_files()
            if (not args.variant or v["variant_id"] in args.variant) and (args.redo or not v["files"].get("card"))]
    if args.dry_run:
        print(f"{len(todo)} card(s) would be made"); return
    w = DesignsWriter(QUEUE / "03-designs.json"); made = failed = 0
    for d, v in todo:
        try:
            dest = OUT / Path(v["files"].get("print_png") or v["files"]["transparent_png"]).parent / "card.jpg"
            info = make_card(v["files"], dest, card_rec=v)
        except Exception as e:
            failed += 1; print(f"  {v['variant_id']}  FAILED: {type(e).__name__}: {str(e)[:120]}"); continue
        files = dict(v["files"]); files["card"] = info["card"]
        w.patch(d["concept_id"], v["variant_id"], files=files)
        made += 1
        print(f"  {v['variant_id']}  card {'/'.join(info['formats'])}{' + cut' if info['cut'] else ''}  -> {info['card']}")
    st = w.flush()
    print(f"done — {made} card(s) made, {failed} failed, {st.get('patched', 0)} card record(s) patched")


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("samples"); s.add_argument("--n", type=int, default=4); s.add_argument("--out", default="")
    k = sub.add_parser("looks"); k.add_argument("--variant", default=""); k.add_argument("--out", default="")
    g = sub.add_parser("grid"); g.add_argument("--n", type=int, default=12); g.add_argument("--look", default="safe"); g.add_argument("--seed", type=int, default=1); g.add_argument("--out", default=""); g.add_argument("--subtle", action="store_true")
    c = sub.add_parser("card"); c.add_argument("--variant", nargs="*", default=[]); c.add_argument("--all", action="store_true", help="(default) every approved design without a card")
    c.add_argument("--redo", action="store_true"); c.add_argument("--dry-run", action="store_true")   # --all is the default
    args = ap.parse_args()
    {"samples": cmd_samples, "looks": cmd_looks, "grid": cmd_grid, "card": cmd_card}[args.cmd](args)


if __name__ == "__main__":
    main()
