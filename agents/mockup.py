#!/usr/bin/env python3
"""
mockup-rev7-2026-11-10.py
rev7 2026-11-10 00:15 PST: "transparent" from darkcheck.transparent_background() (audit Low 3); card, pair and views saved as `files_update` (Medium 3).
Elanel Agent Factory — MOCKUP (listing images: the preview card; shirt composites and the video come later)
rev6 2026-11-08 PST: `watermark`: the band's pills across the middle of a bare-design photo (Hov). `tools/patch_watermark_band.py`.
rev5 2026-11-08 PST: a framed set's card and band say + 5 ILLUSTRATIONS and give the design's own sizes; `views` takes sets.
rev4 2026-11-08 PST: `views`: one photo per garment view (front; back when there is a back print), each with the card's file band;
single designs as a full-front print on every garment color their ink reads on. `tools/patch_mockup_views.py`.
rev3 2026-11-07 PST: front + back mock-ups on Hov's crewneck cutouts (`pair`): the chest print on the front view, the back print on the back
view, black (dark-shirt ink) and sand (light-shirt ink).
rev2 2026-11-07 PST: a streetwear pair (dark_png / chest_png) gets FRONT + BACK and LIGHT + DARK pills on the card.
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
import darkcheck                      # audit Low 3: the transparent-background test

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
        clear = darkcheck.transparent_background(im)                      # audit Low 3: a share-of-canvas test, not one clear pixel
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
    f["front_back"], f["two_inks"] = bool(files.get("chest_png")), bool(files.get("dark_png"))   # rev2
    if b.get("kind") == "set":                                          # rev5: one framed design + its illustrations: the design's own sizes, one extra pill
        f["extra"] = [f"+ {int(b['count']) - 1} ILLUSTRATIONS"]; f["count"] = 1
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
    labels = ([f"{f['count']} DESIGNS"] if f["count"] > 1 else []) + f["formats"] + (["+ CUT FILES"] if f["cut"] else []) \
        + (["FRONT + BACK"] if f.get("front_back") else []) + (["LIGHT + DARK"] if f.get("two_inks") else []) + f.get("extra", [])   # rev2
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


# ---------------------------------------------------------------- flat lays: blank garments rendered by the image model, the base for shirt composites
GARMENTS = {   # style numbers are prompt knowledge only; listings never name a brand
    "crew-18000": ("a blank heavyweight crewneck sweatshirt, Gildan 18000 style: ribbed crew collar, ribbed cuffs and waistband, fleece cotton-blend, "
                   "boxy fit, soft heather sand color, the whole front is plain with nothing printed on it"),
    "tee-1717":   ("a blank garment-dyed heavyweight cotton t-shirt, Comfort Colors 1717 style: relaxed boxy fit, slightly faded pigment-dyed "
                   "ivory color, ribbed collar, dropped shoulders, the whole front is plain with nothing printed on it"),
}
FLATLAY_PROMPT = ("Top-down flat lay product photograph of {garment}, laid flat and neatly smoothed on a clean light linen surface, centered, "
                  "the entire garment from collar to hem inside the frame with the surface visible on all four sides, the chest area flat, unobstructed and evenly lit, soft natural window light, gentle real "
                  "fabric texture and a few soft natural folds, true-to-life colors, high-end apparel catalog photography, shot straight down. "
                  "{props}No text, no logos, no labels, no tags, no hands, no people, no mannequin, no hanger.")
FLATLAY_PROPS = {"plain": "", "christmas": "Styled sparingly around the garment: a ceramic mug of cocoa, a sprig of pine, two matte ornaments, a knit scarf folded at one corner. ",
                 "western": "Styled sparingly around the garment: a pair of worn leather cowboy boots, a felt cowboy hat, a folded bandana, a turquoise bracelet. "}
FLATLAY_DIR = OUT / "mockups" / "flatlays"


def cmd_flatlay(args):
    """Render blank flat lays with ComfyUI (FORGE's graph; the quality lock's settings): garments x seeds, one theme. Writes
    out/mockups/flatlays/<garment>-<theme>-<seed>.png and a sheet. Nothing is recorded; Hov picks."""
    import subprocess, uuid, sys as _sys
    _sys.path.insert(0, str(ROOT / "agents")); import forge
    if not forge.comfy_up():
        _sys.exit(f"ComfyUI not reachable at {forge.COMFY_URL}")
    if subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True).returncode == 0:
        _sys.exit("llama-server is still running: stop it first (the image model does not fit beside it)")
    FLATLAY_DIR.mkdir(parents=True, exist_ok=True)
    garments = args.garment or list(GARMENTS)
    seeds = [int(x) for x in args.seeds.split(",")] if args.seeds else [20261106 + i for i in range(args.n)]
    made = []
    for g_name in garments:
        for seed in seeds:
            stem = f"{g_name}-{args.theme}-{seed}"
            dest = FLATLAY_DIR / f"{stem}.png"
            if dest.exists() and not args.redo:
                made.append(dest); print(f"  {stem}: exists"); continue
            g = forge.load_graph()
            g["6"]["inputs"]["text"] = FLATLAY_PROMPT.format(garment=GARMENTS[g_name], props=FLATLAY_PROPS[args.theme])
            g["3"]["inputs"]["seed"] = seed
            g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = args.px, args.px
            g["60"]["inputs"]["filename_prefix"] = "mockup/flatlay"
            try:
                outputs, secs = forge.wait_for(forge.submit(g, f"flatlay-{uuid.uuid4()}"), 600, lambda *a: None)
                forge.fetch_images(outputs, FLATLAY_DIR, stem)
                made.append(dest); print(f"  {stem}: {secs:.0f}s")
            except Exception as e:
                print(f"  {stem}: FAILED {type(e).__name__}: {str(e)[:160]}")
    cols = len(seeds); rows = len(garments); th = 700
    sheet = Image.new("RGB", (cols * th, rows * th), (255, 255, 255))
    for i, pth in enumerate(made):
        if not pth.exists(): continue
        im = Image.open(pth); im.thumbnail((th - 10, th - 10)); sheet.paste(im, ((i % cols) * th + 5, (i // cols) * th + 5))
    sp = FLATLAY_DIR / f"sheet-{args.theme}.jpg"; sheet.save(sp, quality=88); print(f"{len(made)} flat lay(s); sheet -> {sp}")


# ---------------------------------------------------------------- shirt composites on a blank photo (catalog/blanks/)
BLANKS_FILE = ROOT / "catalog" / "blanks" / "blanks.yaml"


def blanks() -> dict:
    import yaml
    return yaml.safe_load(BLANKS_FILE.read_text())["blanks"] if BLANKS_FILE.exists() else {}


def garment_mask(im: Image.Image, b: dict):
    """Pixels of the garment: darker (or lighter) than the scene, by the blank's `mask` rule."""
    import numpy as np
    rule = b.get("mask") or {"max_below": 110}
    if rule.get("alpha"):                                           # rev3: a transparent cutout: the garment is its own alpha
        return np.asarray(im.convert("RGBA"))[..., 3] > 128
    if "file" in rule:                                              # a built scene: the garment cutout's own alpha
        return np.asarray(Image.open(ROOT / "catalog" / "blanks" / rule["file"]).convert("L")) > 128
    a = np.asarray(im.convert("RGB")).astype(int)
    if "max_below" in rule: return a.max(-1) < int(rule["max_below"])
    return a.min(-1) > int(rule["min_above"])


def fabric_detail(im: Image.Image, radius=6) -> Image.Image:
    """The fabric's fine texture and folds as a high-pass image around mid-grey, to lay over the printed design."""
    g = im.convert("L"); lo = g.filter(ImageFilter.GaussianBlur(radius))
    import numpy as np
    d = np.asarray(g).astype(int) - np.asarray(lo).astype(int)
    return Image.fromarray(np.clip(128 + d, 0, 255).astype("uint8"), "L")


def composite_shirt(files: dict, b: dict, dest: Path, location: str = "full_front", true_size: bool = False, max_in=None) -> dict:
    """The design placed on the blank photo in the catalog's print area, with the fabric's texture over it. By default the design
    fills the location's maximum (Hov 2026-11-06: an SVG scales freely and a PNG scales a little, so the file's pixel size is not
    the print size); `true_size` places it at its pixel size at PRINT_DPI instead. Scale on the photo: `body_px` / `body_in`."""
    import numpy as np, yaml
    base = Image.open(ROOT / "catalog" / "blanks" / b["file"]).convert("RGB")
    crop = b.get("crop")
    if crop: base = base.crop(tuple(crop))
    ox = crop[0] if crop else 0; oy = crop[1] if crop else 0
    ppi = b["body_px"] / b["body_in"]                              # pixels per inch on this photo
    garments = yaml.safe_load((ROOT / "catalog" / "garments.yaml").read_text())
    g = next(v for k, v in garments.get("garments", garments).items() if k == b["style"]) if isinstance(garments.get("garments", garments), dict) else None
    loc = (g or {}).get("locations", {}).get(location) or {"max_in": {"adult": [12, 16]}, "anchor": {"down_in": 3.0}}
    group = b.get("size_group", "adult")
    max_w_in, max_h_in = loc["max_in"][group]
    if b.get("mockup_max_in"):                                      # the mock-up's own print box (Hov 2026-11-06: show prints wider than the press catalog's 12 in)
        max_w_in, max_h_in = b["mockup_max_in"]
    if max_in:
        max_w_in, max_h_in = max_in
    down = loc["anchor"]["down_in"]; down = down[group] if isinstance(down, dict) else down
    art = Image.open(OUT / (files.get("print_png") or files.get("transparent_png"))).convert("RGBA")
    if true_size:                                                   # the file's pixel size at PRINT_DPI, capped by the location
        w_in = min(art.width / PRINT_DPI, max_w_in); h_in = min(art.height / PRINT_DPI, max_h_in)
        k = min(w_in / (art.width / PRINT_DPI), h_in / (art.height / PRINT_DPI)); w_in = art.width / PRINT_DPI * k; h_in = art.height / PRINT_DPI * k
    else:                                                           # fill the print area, aspect kept
        k = min(max_w_in / art.width, max_h_in / art.height); w_in, h_in = art.width * k, art.height * k
    w_px = int(round(w_in * ppi)); h_px = int(round(h_in * ppi))
    art = art.resize((w_px, h_px), Image.LANCZOS)
    cx = b["center_x"] - ox; top = b["collar_seam_y"] - oy + int(round(down * ppi))
    x0, y0 = cx - w_px // 2, top
    # the print only exists where there is fabric
    m = garment_mask(base, b)
    fab = Image.fromarray((m * 255).astype("uint8"), "L").filter(ImageFilter.GaussianBlur(1.5))
    alpha = art.getchannel("A")
    region = fab.crop((x0, y0, x0 + w_px, y0 + h_px))
    alpha = Image.fromarray((np.asarray(alpha).astype(int) * np.asarray(region).astype(int) // 255).astype("uint8"), "L")
    # ink sits in the fabric: a little opacity loss and the fabric's own texture over the print
    alpha = alpha.point(lambda v: int(v * b.get("ink_opacity", 0.94)))
    out = base.copy(); out.paste(art, (x0, y0), alpha)
    detail = fabric_detail(base, b.get("detail_radius", 6)).crop((x0, y0, x0 + w_px, y0 + h_px))
    printed = out.crop((x0, y0, x0 + w_px, y0 + h_px))
    from PIL import ImageChops
    textured = ImageChops.overlay(printed, Image.merge("RGB", (detail, detail, detail)))
    out.paste(Image.composite(textured, printed, alpha.point(lambda v: min(255, int(v * b.get("detail_strength", 0.85))))), (x0, y0))
    # the listing photo: square, the garment centered, 2000 px
    W = max(out.size); sq = Image.new("RGB", (W, W), tuple(b.get("pad_color", (242, 236, 226))))
    sq.paste(out, ((W - out.width) // 2, (W - out.height) // 2))
    sq = sq.resize((CARD_PX, CARD_PX), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True); sq.save(dest, quality=92)
    return {"mockup": str(dest.relative_to(OUT)), "blank": b["file"], "print_in": [round(w_in, 1), round(h_in, 1)], "ppi": round(ppi, 1)}


def cmd_shirt(args):
    """Composite approved designs on a blank. --sample writes to out/mockups/shirts/ and records nothing."""
    B = blanks()
    if not B: sys.exit(f"no blanks in {BLANKS_FILE}")
    b = B[args.blank] if args.blank else next(iter(B.values()))
    todo = [(d, v) for d, v in approved_with_files() if not args.variant or v["variant_id"] in args.variant]
    if args.sample:
        todo = todo[: args.sample]
    out = OUT / "mockups" / "shirts"
    paths = []
    for d, v in todo:
        if v["files"].get("bundle"): continue
        dest = (out / f"{v['variant_id'][-28:]}-{args.blank or 'blank'}.jpg") if args.sample else OUT / Path(v["files"]["print_png"]).parent / f"mockup-{b['id']}.jpg"
        info = composite_shirt(v["files"], b, dest, true_size=args.true_size); paths.append(dest)
        print(f"  {v['variant_id']}  {info['print_in'][0]} x {info['print_in'][1]} in at {info['ppi']} px/in -> {info['mockup']}")
    if args.sample and paths:
        th = 700; cols = min(3, len(paths)); rows = (len(paths) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * th, rows * th), (255, 255, 255))
        for i, pth in enumerate(paths):
            im = Image.open(pth); im.thumbnail((th - 10, th - 10)); sheet.paste(im, ((i % cols) * th + 5, (i // cols) * th + 5))
        sp = out / "sheet.jpg"; sheet.save(sp, quality=88); print(f"sheet -> {sp}")


# ---------------------------------------------------------------- scene parts: backdrops and props rendered by the image model
BACKDROPS = {   # the surface must fill the frame edge to edge: the first wording drew tables in rooms with windows (2026-11-06)
    "linen":   "Close-up overhead photograph of a light oatmeal linen fabric surface filling the entire frame edge to edge, flat, fine woven texture, a few very gentle creases, soft even daylight, no table edge, no room, no window, no objects",
    "wood":    "Close-up overhead photograph of light whitewashed wood planks filling the entire frame edge to edge, flat, subtle grain, soft even daylight, no table edge, no room, no window, no objects",
    "plaster": "Close-up overhead photograph of a warm off-white plaster wall surface filling the entire frame edge to edge, flat, very subtle texture, soft even daylight, no edges, no room, no window, no objects",
}
PROPS = {   # theme -> prop -> what to draw; each is rendered alone on white and cut out, like typeset's icons
    "plain":     {"eucalyptus": "a single sprig of eucalyptus with soft green leaves", "candle": "a short cream pillar candle in a small speckled ceramic dish, unlit",
                  "throw": "the folded corner of a chunky cream knit throw blanket with fringe"},
    "christmas": {"cocoa": "a cream ceramic mug of hot cocoa with marshmallows, seen from above", "pine": "a small sprig of fresh pine with two small pinecones",
                  "ornaments": "two matte Christmas ornaments, one deep red and one gold, lying on their side", "scarf": "a folded chunky knit scarf in cream and forest green"},
    "western":   {"boots": "a pair of worn brown leather cowboy boots lying on their side, seen from above", "hat": "a brown felt cowboy hat, seen from above",
                  "bandana": "a folded red paisley bandana", "bracelet": "a turquoise and silver cuff bracelet"},
}
PROP_PROMPT = ("Top-down studio photograph of {what}, alone, centered, on a plain pure white background, soft even daylight, true colors, "
               "sharp focus, real photograph, nothing else in the frame, no text, no logos.")
PARTS_DIR = OUT / "mockups" / "parts"


def cmd_parts(args):
    """Render the scene parts: backdrops (2048 square) and props (1328 square, on white). Nothing is recorded."""
    import subprocess, uuid, sys as _sys
    _sys.path.insert(0, str(ROOT / "agents")); import forge
    if not forge.comfy_up(): _sys.exit(f"ComfyUI not reachable at {forge.COMFY_URL}")
    if subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True).returncode == 0: _sys.exit("llama-server is still running: stop it first")
    jobs = []
    if args.backdrops:
        for name, prompt in BACKDROPS.items(): jobs.append(("backdrop", name, prompt, 2048))
    for theme in args.themes:
        for name, what in PROPS[theme].items(): jobs.append((f"prop-{theme}", name, PROP_PROMPT.format(what=what), 1328))
    for kind, name, prompt, px in jobs:
        d = PARTS_DIR / kind; d.mkdir(parents=True, exist_ok=True)
        dest = d / f"{name}.png"
        if dest.exists() and not args.redo: print(f"  {kind}/{name}: exists"); continue
        g = forge.load_graph()
        g["6"]["inputs"]["text"] = prompt; g["3"]["inputs"]["seed"] = args.seed
        g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = px, px
        g["60"]["inputs"]["filename_prefix"] = "mockup/parts"
        try:
            outputs, secs = forge.wait_for(forge.submit(g, f"parts-{uuid.uuid4()}"), 600, lambda *a: None)
            forge.fetch_images(outputs, d, name); print(f"  {kind}/{name}: {secs:.0f}s")
        except Exception as e:
            print(f"  {kind}/{name}: FAILED {type(e).__name__}: {str(e)[:160]}")
    print(f"done -> {PARTS_DIR}")


# ---------------------------------------------------------------- scenes: backdrop + garment cutout + props -> a new blank
SCENE_PX = 2048
SCENES = {   # theme -> backdrop and props: (prop, corner, width as a share of the canvas, rotation deg, dx, dy as shares of the canvas from that corner)
    "plain":     {"backdrop": "linen", "props": [("eucalyptus", "tr", 0.30, 20, -0.02, -0.04), ("candle", "br", 0.17, 0, -0.03, -0.03), ("throw", "bl", 0.34, 0, -0.08, -0.06)]},
    "christmas": {"backdrop": "linen", "props": [("pine", "tl", 0.30, -15, -0.05, -0.04), ("cocoa", "tr", 0.19, 0, -0.02, -0.02), ("ornaments", "br", 0.22, 10, -0.03, -0.03), ("scarf", "bl", 0.30, 0, -0.08, -0.05)]},
    "western":   {"backdrop": "wood", "props": [("boots", "bl", 0.36, 0, -0.10, -0.08), ("hat", "tr", 0.30, 15, -0.04, -0.06), ("bandana", "br", 0.20, 0, -0.03, -0.03), ("bracelet", "tl", 0.13, 0, 0.02, 0.02)]},
}
GARMENT_SHARE = 0.76          # the garment's width as a share of the scene
BACKDROP_CROP = {"wood": 0.70, "plaster": 0.80}   # the model still drew a table edge on the wood and a vignette on the plaster: keep the centre


def cutout(name: str) -> Image.Image:
    return Image.open(ROOT / "catalog" / "blanks" / f"{name}-cutout.png").convert("RGBA")


def prop_image(theme: str, name: str) -> Image.Image:
    """A rendered prop keyed off its studio background. The renders' "white" is a vignetted light grey (230-246 with darker corners,
    measured 2026-11-06), so the background is estimated as a smooth field with the object cut out, and alpha is the distance to that
    local background: the object goes solid, its own soft shadow stays as a faint translucent grey, the paper disappears. The color is
    un-premultiplied against the local background so edges carry no grey."""
    import numpy as np, cv2
    im = np.asarray(Image.open(PARTS_DIR / f"prop-{theme}" / f"{name}.png").convert("RGB")).astype(np.float32)
    H, W = im.shape[:2]
    ring = np.concatenate([im[:16].reshape(-1, 3), im[-16:].reshape(-1, 3), im[:, :16].reshape(-1, 3), im[:, -16:].reshape(-1, 3)])
    paper = np.median(ring, 0)
    rough = (np.abs(im - paper).max(-1) > 34).astype(np.uint8)                      # object and strong shadow
    rough = cv2.dilate(rough, np.ones((25, 25), np.uint8))
    bg = cv2.inpaint(np.clip(im, 0, 255).astype(np.uint8), rough, 7, cv2.INPAINT_TELEA).astype(np.float32)   # the paper under the object
    bg = cv2.GaussianBlur(bg, (0, 0), 25)
    dist = np.abs(im - bg).max(-1)
    alpha = np.clip((dist - 6) / 60.0, 0, 1)
    a3 = alpha[..., None]
    fg = np.where(a3 > 0.02, np.clip((im - (1 - a3) * bg) / np.maximum(a3, 0.02), 0, 255), im)
    out = Image.fromarray(np.dstack([fg, alpha * 255]).astype("uint8"), "RGBA")
    bb = out.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
    if bb:
        pad = 40; bb = (max(0, bb[0] - pad), max(0, bb[1] - pad), min(out.width, bb[2] + pad), min(out.height, bb[3] + pad))
        out = out.crop(bb)
    return out


def shadow_of(rgba: Image.Image, blur=40, dx=0, dy=28, strength=0.38) -> tuple:
    a = rgba.getchannel("A")
    pad = blur * 3
    sh = Image.new("RGBA", (rgba.width + 2 * pad, rgba.height + 2 * pad), (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", rgba.size, (35, 25, 15, int(255 * strength))), (pad + dx, pad + dy), a)
    return sh.filter(ImageFilter.GaussianBlur(blur)), pad


def build_scene(blank: str, theme: str, b: dict) -> dict:
    """The styled flat lay: backdrop, the garment cutout with a soft shadow, props at the corners. Writes catalog/blanks/scenes/<blank>-<theme>.jpg
    and the garment mask beside it; returns the blanks.yaml entry (measurements carried over from the source blank)."""
    sc = SCENES[theme]
    bg = Image.open(PARTS_DIR / "backdrop" / f"{sc['backdrop']}.png").convert("RGB")
    if sc["backdrop"] in BACKDROP_CROP:
        f = BACKDROP_CROP[sc["backdrop"]]; W0, H0 = bg.size; cw, ch = int(W0 * f), int(H0 * f)
        bg = bg.crop(((W0 - cw) // 2, (H0 - ch) // 2, (W0 + cw) // 2, (H0 + ch) // 2))
    bg = bg.resize((SCENE_PX, SCENE_PX), Image.LANCZOS)
    scene = bg.copy()
    cut = cutout(blank)
    k = SCENE_PX * GARMENT_SHARE / cut.width
    g = cut.resize((int(cut.width * k), int(cut.height * k)), Image.LANCZOS)
    gx, gy = (SCENE_PX - g.width) // 2, (SCENE_PX - g.height) // 2
    # props under the garment where they overlap it (a flat lay: the garment is laid on top of the throw, the boots beside it)
    for name, corner, share, rot, dx, dy in sc["props"]:
        pr = prop_image(theme, name)
        pk = SCENE_PX * share / pr.width
        pr = pr.resize((int(pr.width * pk), int(pr.height * pk)), Image.LANCZOS).rotate(rot, expand=True, resample=Image.BICUBIC)
        x = {"l": int(dx * SCENE_PX), "r": SCENE_PX - pr.width - int(-dx * SCENE_PX)}[corner[1]]
        y = {"t": int(dy * SCENE_PX), "b": SCENE_PX - pr.height - int(-dy * SCENE_PX)}[corner[0]]
        scene.paste(pr, (x, y), pr)                                 # the prop keeps its own rendered shadow
    sh, pad = shadow_of(g)
    scene.paste(sh, (gx - pad, gy - pad), sh); scene.paste(g, (gx, gy), g)
    d = ROOT / "catalog" / "blanks" / "scenes"; d.mkdir(parents=True, exist_ok=True)
    scene.save(d / f"{blank}-{theme}.jpg", quality=94)
    mask = Image.new("L", (SCENE_PX, SCENE_PX), 0); mask.paste(g.getchannel("A"), (gx, gy))
    mask.save(d / f"{blank}-{theme}-mask.png")
    # measurements: the source blank's pixels -> cutout pixels (minus the cutout's bbox origin) -> scene pixels
    ox, oy = b["cutout_origin"]
    return {"id": f"{blank}-{theme}", "file": f"scenes/{blank}-{theme}.jpg", "scene_of": blank, "theme": theme, "style": b["style"], "size": b.get("size"),
            "size_group": b.get("size_group", "adult"), "mask": {"file": f"scenes/{blank}-{theme}-mask.png"},
            "body_px": round(b["body_px"] * k, 1), "body_in": b["body_in"], "center_x": int(round((b["center_x"] - ox) * k + gx)),
            "collar_seam_y": int(round((b["collar_seam_y"] - oy) * k + gy)), "mockup_max_in": b.get("mockup_max_in"),
            "ink_opacity": b.get("ink_opacity", 0.94), "detail_strength": b.get("detail_strength", 0.85), "pad_color": b.get("pad_color")}


def cmd_scene(args):
    import yaml
    B = blanks(); b = B[args.blank]
    themes = list(SCENES) if args.theme == "all" else [args.theme]
    data = yaml.safe_load(BLANKS_FILE.read_text())
    for theme in themes:
        entry = build_scene(args.blank, theme, b)
        data["blanks"][entry["id"]] = entry
        print(f"  scene {entry['id']}: body {entry['body_px']} px, collar seam y {entry['collar_seam_y']}, center x {entry['center_x']} -> catalog/blanks/{entry['file']}")
    head = BLANKS_FILE.read_text().split("blanks:")[0]
    BLANKS_FILE.write_text(head + yaml.safe_dump({"blanks": data["blanks"]}, sort_keys=False, allow_unicode=True))
    print(f"blanks.yaml: {len(data['blanks'])} blank(s)")


# ---------------------------------------------------------------- rev3: front + back mock-ups on Hov's crewneck cutouts (streetwear pairs)
PAIR_BACKDROP = {"black": (232, 228, 221), "sand": (214, 208, 199)}     # a plain backdrop each garment reads against
BACK_BOX_IN = (16.0, 15.0)                                          # the back print's box: 16 in wide (Hov 2026-11-06), at most 15 in tall (Hov 2026-11-07:
                                                                    # Walk By Faith "a little big"; it had grown to about 18 in tall)
CHEST_DOWN_IN = 3.75                                                # the chest print's top below the collar seam (Hov 2026-11-07: "slightly on the high side"
                                                                    # at the catalog's 3.0, which is still [assume] there)


def place_print(base: Image.Image, art: Image.Image, ppi: float, cx: float, top: float, box_in, b: dict) -> Image.Image:
    """The print fitted into box_in (inches) at ppi, hanging from `top`, centred on cx; clipped to the garment, a little ink loss and the
    fabric's own texture laid over it (as composite_shirt)."""
    import numpy as np
    from PIL import ImageChops
    k = min(box_in[0] * ppi / art.width, box_in[1] * ppi / art.height)
    art = art.resize((max(1, int(art.width * k)), max(1, int(art.height * k))), Image.LANCZOS)
    x0, y0 = int(cx - art.width / 2), int(top)
    out = base.copy()
    fab = Image.fromarray((garment_mask(base, b) * 255).astype("uint8"), "L").filter(ImageFilter.GaussianBlur(1.5)).crop((x0, y0, x0 + art.width, y0 + art.height))
    alpha = Image.fromarray((np.asarray(art.getchannel("A")).astype(int) * np.asarray(fab).astype(int) // 255).astype("uint8"), "L")
    alpha = alpha.point(lambda v: int(v * b.get("ink_opacity", 0.94)))
    rgb = out.convert("RGB"); rgb.paste(art.convert("RGB"), (x0, y0), alpha)
    detail = fabric_detail(base.convert("RGB"), b.get("detail_radius", 6)).crop((x0, y0, x0 + art.width, y0 + art.height))
    printed = rgb.crop((x0, y0, x0 + art.width, y0 + art.height))
    textured = ImageChops.overlay(printed, Image.merge("RGB", (detail, detail, detail)))
    rgb.paste(Image.composite(textured, printed, alpha.point(lambda v: min(255, int(v * b.get("detail_strength", 0.85))))), (x0, y0))
    rgb.putalpha(base.getchannel("A")); return rgb


def pair_mockup(files: dict, color: str, dest: Path) -> dict:
    """One listing photo: the `color` crewneck's front view with the chest print and its back view with the back print, side by side on a
    plain backdrop. The black garment takes the dark-shirt version, sand the light-shirt version."""
    import yaml
    B = blanks(); fb, bb = B[f"G18000-{color}-front"], B[f"G18000-{color}-back"]
    garments = yaml.safe_load((ROOT / "catalog" / "garments.yaml").read_text())["garments"]["G18000"]["locations"]
    dark = fb["ink"] == "dark"
    chest = OUT / (files.get("chest_dark_png" if dark else "chest_png") or "")
    back = OUT / (files.get("dark_png" if dark else "print_png") or "")
    views = []
    for b, art_p, which in ((fb, chest, "front"), (bb, back, "back")):
        base = Image.open(ROOT / "catalog" / "blanks" / b["file"]).convert("RGBA"); ppi = b["body_px"] / b["body_in"]
        if art_p.is_file():
            art = Image.open(art_p).convert("RGBA")
            if which == "front":                                        # the catalog's left chest: 4 x 4 in, 3 in down, 4 in toward the wearer's left
                lc = garments["left_chest"]; down = CHEST_DOWN_IN; off = lc["anchor"].get("offset_in", 4.0)
                box = lc["max_in"]["adult"]; k = min(box[0] * ppi / art.width, box[1] * ppi / art.height)
                settle = (box[1] * ppi - art.height * k) / 4                # a short print drops a quarter of its spare height (Hov 2026-11-07:
                                                                            # No Days Off "down just a bit more"); a square one stays put
                base = place_print(base, art, ppi, b["center_x"] + off * ppi, b["collar_seam_y"] + down * ppi + settle, box, b)
            else:                                                       # the back print: the mock-up box, 4 in below the collar seam
                down = garments["full_back"]["anchor"]["down_in"]
                k = min(BACK_BOX_IN[0] * ppi / art.width, BACK_BOX_IN[1] * ppi / art.height)
                settle = (BACK_BOX_IN[1] * ppi - art.height * k) / 8          # a short back print drops an eighth of its spare height (Hov 2026-11-07:
                                                                            # Unbothered "down just a little bit"); a tall one stays put
                base = place_print(base, art, ppi, b["center_x"], b["collar_seam_y"] + down * ppi + settle, BACK_BOX_IN, b)
        views.append(base)
    W = CARD_PX; card = Image.new("RGB", (W, W), PAIR_BACKDROP[color])
    for i, v in enumerate(views):
        v = v.crop(v.getchannel("A").getbbox()); v.thumbnail((int(W * 0.49), int(W * 0.86)), Image.LANCZOS)
        x, y = int(W * (0.25 + 0.5 * i) - v.width / 2), (W - v.height) // 2      # front in the left half, back in the right half
        sh = Image.new("RGBA", (v.width + 160, v.height + 160), (0, 0, 0, 0))
        sh.paste(Image.new("RGBA", v.size, (40, 32, 25, 90)), (80, 104), v); sh = sh.filter(ImageFilter.GaussianBlur(34))
        card.paste(sh, (x - 80, y - 80), sh); card.paste(v, (x, y), v)
    dest.parent.mkdir(parents=True, exist_ok=True); card.save(dest, quality=92)
    return {"mockup": str(dest.relative_to(OUT)), "color": color}


def cmd_pair(args):
    """Front + back mock-ups (black and sand) for streetwear pairs. --sample writes to out/mockups/pairs/ and records nothing; otherwise
    files.mockups is recorded on the design card (03, through the lock)."""
    from queuefile import DesignsWriter
    todo = [(d, v) for d, v in approved_with_files() if (v["files"].get("dark_png") or v["files"].get("chest_png"))
            and (not args.variant or v["variant_id"] in args.variant) and (args.redo or args.sample or not v["files"].get("mockups"))]
    if args.sample: todo = todo[: args.sample]
    w = DesignsWriter(QUEUE / "03-designs.json"); made = 0; paths = []
    for d, v in todo:
        recs = []
        for color in ("black", "sand"):
            dest = (OUT / "mockups" / "pairs" / f"{v['variant_id'][-28:]}-{color}.jpg") if args.sample else OUT / Path(v["files"]["print_png"]).parent / f"mockup-{color}.jpg"
            recs.append(pair_mockup(v["files"], color, dest)["mockup"]); paths.append(dest)
        if not args.sample:
            w.patch(d["concept_id"], v["variant_id"], files_update={"mockups": recs})   # audit Medium 3: keys only
        made += 1; print(f"  {v['variant_id']}  {v.get('text')}  -> {recs}")
    if not args.sample: print(f"done — {made} design(s), {w.flush().get('patched', 0)} card record(s) patched")
    else:
        th = 700; cols = 2; rows = -(-len(paths) // cols); sheet = Image.new("RGB", (cols * th, rows * th), "white")
        for i, p in enumerate(paths):
            im = Image.open(p); im.thumbnail((th - 10, th - 10)); sheet.paste(im, ((i % cols) * th + 5, (i // cols) * th + 5))
        sp = OUT / "mockups" / "pairs" / "sheet.jpg"; sheet.save(sp, quality=88); print(f"sheet -> {sp}")


# ---------------------------------------------------------------- rev4: one photo per view, with the file band (Hov 2026-11-08)
FRONT_BOX_IN = (16.0, 15.0)            # a single design as a full-front print: as wide as the approved back box; the catalog's 3.0 in down
VIEW_BAND_H = 230                      # the file band along the bottom of a mock-up photo
INK_LOST_MAX = 0.30                    # a garment is used when less than this share of the design's ink sits close to its lightness
GARMENT_RGB = {"black": (29, 29, 28), "sand": (228, 223, 206)}   # measured on the cutouts' torsos 2026-11-08


def luminance(rgb) -> float:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ink_lost(art: Image.Image, color: str) -> float:
    """Share of the design's opaque pixels whose lightness is within 45 (of 255) of the garment's: those would vanish on it."""
    import numpy as np
    a = np.asarray(art.convert("RGBA").resize((200, max(1, int(200 * art.height / art.width))))).astype(float)
    ink = a[a[..., 3] > 200]
    if not len(ink):
        return 1.0
    g = luminance(np.array([GARMENT_RGB[color]], dtype=float))[0]
    return float((abs(luminance(ink) - g) < 45).mean())


def band_pills(d, f: dict, W: int, py: int, band_fill, tc):
    """The band's format pills, centered, at height py. Returns the font used."""
    L = LOOKS[DEFAULT_LOOK]; fnt = font(L["font"], 64, L["weight"])
    labels = ([f"{f['count']} DESIGNS"] if f["count"] > 1 else []) + f["formats"] + (["+ CUT FILES"] if f["cut"] else []) \
        + (["FRONT + BACK"] if f.get("front_back") else []) + (["LIGHT + DARK"] if f.get("two_inks") else []) + f.get("extra", [])
    pills_w = sum(d.textlength(t, font=fnt) + 68 for t in labels) + 26 * (len(labels) - 1)
    if pills_w > W - 160:
        fnt = font(L["font"], 52, L["weight"]); pills_w = sum(d.textlength(t, font=fnt) + 68 for t in labels) + 26 * (len(labels) - 1)
    x = (W - pills_w) // 2
    for i, t in enumerate(labels):
        solid = f["count"] > 1 and i == 0
        x = pill(d, (x, py), t, fnt, tc if solid else None, tc, text_fill=(band_fill if solid else tc)) + 26
    return fnt


def watermark(im: Image.Image, files: dict) -> Image.Image:
    """rev6: the band's pills across the middle of a photo that shows a bare design, opacity from config `mockups.watermark_opacity`."""
    import yaml
    op = float(yaml.safe_load((ROOT / "config" / "factory.yaml").read_text())["mockups"]["watermark_opacity"])
    fill = (236, 231, 222); W = 2000; band = Image.new("RGB", (W, VIEW_BAND_H), fill)
    band_pills(ImageDraw.Draw(band), facts(files), W, (VIEW_BAND_H - 96) // 2, fill, INK)
    band = band.resize((im.width, round(VIEW_BAND_H * im.width / W)), Image.LANCZOS)
    out = im.convert("RGB"); y = (out.height - band.height) // 2
    out.paste(Image.blend(out.crop((0, y, out.width, y + band.height)), band, op), (0, y))
    return out


def file_band(canvas: Image.Image, files: dict, view: str):
    """The card's pills and fine print on a light band across the bottom of a mock-up photo."""
    f = facts(files)
    W, H = canvas.size; y0 = H - VIEW_BAND_H
    d = ImageDraw.Draw(canvas); band_fill = (236, 231, 222); tc = INK
    d.rectangle([0, y0, W, H], fill=band_fill)
    py = y0 + 30; fnt = band_pills(d, f, W, py, band_fill, tc); tiny = font("zillaslab/ZillaSlab-Medium.ttf", 38)
    line = f"{view}  ·  Instant Download  ·  {f['w']} x {f['h']} px  ·  {f['w'] / PRINT_DPI:.0f} x {f['h'] / PRINT_DPI:.0f} in at {PRINT_DPI} DPI" \
        + ("  ·  transparent background" if f["transparent"] else "")
    if d.textlength(line, font=tiny) > W - 120:
        tiny = font("zillaslab/ZillaSlab-Medium.ttf", 32)
    d.text(((W - d.textlength(line, font=tiny)) // 2, py + fnt.size + 32 + 26), line, font=tiny, fill=(110, 98, 86))


def view_photo(base: Image.Image, color: str, files: dict, view: str, dest: Path) -> str:
    """One garment view on its plain backdrop, the file band under it."""
    W = CARD_PX; card = Image.new("RGB", (W, W), PAIR_BACKDROP[color])
    v = base.crop(base.getchannel("A").getbbox()); v.thumbnail((int(W * 0.84), W - VIEW_BAND_H - 120), Image.LANCZOS)
    x, y = (W - v.width) // 2, (W - VIEW_BAND_H - v.height) // 2 + 10
    sh = Image.new("RGBA", (v.width + 160, v.height + 160), (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", v.size, (40, 32, 25, 90)), (80, 104), v); sh = sh.filter(ImageFilter.GaussianBlur(34))
    card.paste(sh, (x - 80, y - 80), sh); card.paste(v, (x, y), v)
    file_band(card, files, view)
    dest.parent.mkdir(parents=True, exist_ok=True); card.save(dest, quality=92)
    return str(dest.relative_to(OUT))


def view_mockups(files: dict, dest_dir: Path, stem: str = "mockup") -> list[str]:
    """Every photo for one design: per garment color, the front view, and the back view when there is a back print."""
    import yaml
    B = blanks(); g = yaml.safe_load((ROOT / "catalog" / "garments.yaml").read_text())["garments"]["G18000"]["locations"]
    pair = bool(files.get("chest_png") or files.get("dark_png"))
    out = []
    if pair:
        for color in ("black", "sand"):
            fb, bb = B[f"G18000-{color}-front"], B[f"G18000-{color}-back"]; dark = fb["ink"] == "dark"
            chest = OUT / (files.get("chest_dark_png" if dark else "chest_png") or "")
            back = OUT / (files.get("dark_png" if dark else "print_png") or "")
            if chest.is_file():
                base = Image.open(ROOT / "catalog" / "blanks" / fb["file"]).convert("RGBA"); ppi = fb["body_px"] / fb["body_in"]
                art = Image.open(chest).convert("RGBA"); lc = g["left_chest"]; box = lc["max_in"]["adult"]
                k = min(box[0] * ppi / art.width, box[1] * ppi / art.height); settle = (box[1] * ppi - art.height * k) / 4
                base = place_print(base, art, ppi, fb["center_x"] + lc["anchor"].get("offset_in", 4.0) * ppi, fb["collar_seam_y"] + CHEST_DOWN_IN * ppi + settle, box, fb)
                out.append(view_photo(base, color, files, "Left chest print", dest_dir / f"{stem}-{color}-front.jpg"))
            if back.is_file():
                base = Image.open(ROOT / "catalog" / "blanks" / bb["file"]).convert("RGBA"); ppi = bb["body_px"] / bb["body_in"]
                art = Image.open(back).convert("RGBA")
                k = min(BACK_BOX_IN[0] * ppi / art.width, BACK_BOX_IN[1] * ppi / art.height); settle = (BACK_BOX_IN[1] * ppi - art.height * k) / 8
                base = place_print(base, art, ppi, bb["center_x"], bb["collar_seam_y"] + g["full_back"]["anchor"]["down_in"] * ppi + settle, BACK_BOX_IN, bb)
                out.append(view_photo(base, color, files, "Back print", dest_dir / f"{stem}-{color}-back.jpg"))
        return out
    src = OUT / (files.get("print_png") or files.get("transparent_png"))
    art = Image.open(src).convert("RGBA")
    lost = {c: ink_lost(art, c) for c in ("black", "sand")}
    colors = [c for c in ("black", "sand") if lost[c] < INK_LOST_MAX] or [min(lost, key=lost.get)]
    down = g["full_front"]["anchor"]["down_in"]; down = down.get("adult", 3.0) if isinstance(down, dict) else down
    for color in colors:
        fb = B[f"G18000-{color}-front"]; base = Image.open(ROOT / "catalog" / "blanks" / fb["file"]).convert("RGBA"); ppi = fb["body_px"] / fb["body_in"]
        k = min(FRONT_BOX_IN[0] * ppi / art.width, FRONT_BOX_IN[1] * ppi / art.height); settle = (FRONT_BOX_IN[1] * ppi - art.height * k) / 8
        base = place_print(base, art, ppi, fb["center_x"], fb["collar_seam_y"] + down * ppi + settle, FRONT_BOX_IN, fb)
        out.append(view_photo(base, color, files, "Front print", dest_dir / f"{stem}-{color}-front.jpg"))
    return out


def cmd_views(args):
    """rev4: one photo per garment view with the file band. --sample N: a spread of N designs (pairs and every layout) into
    out/mockups/views/ plus sheet.jpg, nothing recorded. Otherwise files.mockups is recorded on the design card (03, through the lock)."""
    from queuefile import DesignsWriter
    todo = [(d, v) for d, v in approved_with_files() if (not v["files"].get("bundle") or v["files"]["bundle"].get("kind") == "set")   # rev5: sets too
            and (not args.variant or v["variant_id"] in args.variant)]
    if args.sample:
        import json as _j, glob
        lay = {}
        for fp in glob.glob(str(OUT / "typeset" / "*" / "specs.json")):
            s = _j.loads(Path(fp).read_text()); s = s if isinstance(s, list) else next((x for x in s.values() if isinstance(x, list)), [])
            for x in s:
                if isinstance(x, dict) and x.get("variant_id"): lay[x["variant_id"]] = x.get("template")
        seen, pick = set(), []
        for d, v in todo:
            kind = "pair" if (v["files"].get("chest_png") or v["files"].get("dark_png")) else (lay.get(v["variant_id"]) or "picture")
            if sum(1 for k in seen if k[0] == kind) < (2 if kind in ("pair", "picture") else 1):
                seen.add((kind, v["variant_id"])); pick.append((d, v))
        todo = pick[: args.sample]
    elif not args.redo:
        todo = [(d, v) for d, v in todo if not any("-front.jpg" in m for m in (v["files"].get("mockups") or []))]
    w = DesignsWriter(QUEUE / "03-designs.json"); paths = []; made = 0
    for d, v in todo:
        dest_dir = (OUT / "mockups" / "views") if args.sample else OUT / Path(v["files"].get("print_png") or v["files"]["transparent_png"]).parent
        stem = v["variant_id"][-28:] if args.sample else "mockup"
        recs = view_mockups(v["files"], dest_dir, stem); paths += [OUT / r for r in recs]
        if not args.sample:
            w.patch(d["concept_id"], v["variant_id"], files_update={"mockups": recs})   # audit Medium 3: keys only
        made += 1; print(f"  {v['variant_id']}  {v.get('text') or ''}  -> {len(recs)} photo(s): {', '.join(Path(r).name for r in recs)}")
    if args.sample:
        th = 640; cols = 3; rows = -(-len(paths) // cols); sheet = Image.new("RGB", (cols * th, rows * th), "white")
        for i, p in enumerate(paths):
            im = Image.open(p); im.thumbnail((th - 10, th - 10)); sheet.paste(im, ((i % cols) * th + 5, (i // cols) * th + 5))
        sp = OUT / "mockups" / "views" / "sheet.jpg"; sheet.save(sp, quality=88); print(f"{len(paths)} photo(s); sheet -> {sp}")
    else:
        print(f"done — {made} design(s), {w.flush().get('patched', 0)} card record(s) patched")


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
        w.patch(d["concept_id"], v["variant_id"], files_update={"card": info["card"]})   # audit Medium 3: keys only
        made += 1
        print(f"  {v['variant_id']}  card {'/'.join(info['formats'])}{' + cut' if info['cut'] else ''}  -> {info['card']}")
    st = w.flush()
    print(f"done — {made} card(s) made, {failed} failed, {st.get('patched', 0)} card record(s) patched")


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("samples"); s.add_argument("--n", type=int, default=4); s.add_argument("--out", default="")
    k = sub.add_parser("looks"); k.add_argument("--variant", default=""); k.add_argument("--out", default="")
    g = sub.add_parser("grid"); g.add_argument("--n", type=int, default=12); g.add_argument("--look", default="safe"); g.add_argument("--seed", type=int, default=1); g.add_argument("--out", default=""); g.add_argument("--subtle", action="store_true")
    fl = sub.add_parser("flatlay"); fl.add_argument("--garment", nargs="*", default=[]); fl.add_argument("--theme", default="plain", choices=list(FLATLAY_PROPS))
    fl.add_argument("--n", type=int, default=3); fl.add_argument("--seeds", default=""); fl.add_argument("--px", type=int, default=2048); fl.add_argument("--redo", action="store_true")
    sh = sub.add_parser("shirt"); sh.add_argument("--blank", default=""); sh.add_argument("--variant", nargs="*", default=[]); sh.add_argument("--sample", type=int, default=0); sh.add_argument("--true-size", action="store_true")
    pr = sub.add_parser("parts"); pr.add_argument("--themes", nargs="*", default=["plain", "christmas", "western"]); pr.add_argument("--backdrops", action="store_true")
    pr.add_argument("--seed", type=int, default=20261106); pr.add_argument("--redo", action="store_true")
    sc = sub.add_parser("scene"); sc.add_argument("--blank", required=True); sc.add_argument("--theme", default="all")
    pa = sub.add_parser("pair"); pa.add_argument("--variant", nargs="*", default=[]); pa.add_argument("--sample", type=int, default=0); pa.add_argument("--redo", action="store_true")
    vw = sub.add_parser("views"); vw.add_argument("--variant", nargs="*", default=[]); vw.add_argument("--sample", type=int, default=0); vw.add_argument("--redo", action="store_true")   # rev4
    c = sub.add_parser("card"); c.add_argument("--variant", nargs="*", default=[]); c.add_argument("--all", action="store_true", help="(default) every approved design without a card")
    c.add_argument("--redo", action="store_true"); c.add_argument("--dry-run", action="store_true")   # --all is the default
    args = ap.parse_args()
    {"samples": cmd_samples, "looks": cmd_looks, "grid": cmd_grid, "card": cmd_card, "flatlay": cmd_flatlay, "shirt": cmd_shirt, "parts": cmd_parts, "scene": cmd_scene, "pair": cmd_pair, "views": cmd_views}[args.cmd](args)


if __name__ == "__main__":
    main()
