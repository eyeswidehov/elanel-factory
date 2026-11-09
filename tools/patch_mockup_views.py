#!/usr/bin/env python3
# patch_mockup_views.py rev1 - 2026-11-08 00:45 PST
# MOCKUP rev4 (Hov 2026-11-08: "1 image for front and 1 image for back (obviously the back only matters if there is a back print involved)
# ... we need to add the file detail band to the mockup images as well. Etsy allows ... the more images the more trust"):
#   `mockup.py views [--variant ...] [--sample N] [--redo]`: one 2000 px photo per garment color and view, each with the card's file band.
#   - a streetwear pair: front view with the chest print, back view with the back print; black takes the dark-shirt ink, sand the light-shirt ink
#     (placement as Hov approved for `pair` 2026-11-07 02:45: chest 3.75 in down, 4 in toward the wearer's left, settle 1/4; back 16 x 15 in box
#     4 in down, settle 1/8)
#   - a single design: a front view with the design as a full-front print (16 x 15 in box, the catalog's 3.0 in below the collar seam, settle 1/8),
#     on every garment color where its ink reads (share of ink close to the garment's lightness under INK_LOST_MAX), else on the best one
#   - the band: the card's pills (formats, + CUT FILES, FRONT + BACK, LIGHT + DARK, N DESIGNS) and its fine-print line, led by the view
#     ("Back print" / "Front print" / "Left chest print")
#   Samples go to out/mockups/views/ with a contact sheet and record nothing; a real run records files.mockups (the old `pair` images stay on
#   disk, unreferenced, until a purge).
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
F = ROOT / "agents" / "mockup.py"
MARK = "mockup-rev4-2026-11-08.py"

VIEWS = '''# ---------------------------------------------------------------- rev4: one photo per view, with the file band (Hov 2026-11-08)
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


def file_band(canvas: Image.Image, files: dict, view: str):
    """The card's pills and fine print on a light band across the bottom of a mock-up photo."""
    f = facts(files)
    W, H = canvas.size; y0 = H - VIEW_BAND_H
    d = ImageDraw.Draw(canvas); band_fill = (236, 231, 222); tc = INK
    d.rectangle([0, y0, W, H], fill=band_fill)
    L = LOOKS[DEFAULT_LOOK]; fnt = font(L["font"], 64, L["weight"]); tiny = font("zillaslab/ZillaSlab-Medium.ttf", 38)
    labels = ([f"{f['count']} DESIGNS"] if f["count"] > 1 else []) + f["formats"] + (["+ CUT FILES"] if f["cut"] else []) \\
        + (["FRONT + BACK"] if f.get("front_back") else []) + (["LIGHT + DARK"] if f.get("two_inks") else [])
    pills_w = sum(d.textlength(t, font=fnt) + 68 for t in labels) + 26 * (len(labels) - 1)
    if pills_w > W - 160:
        fnt = font(L["font"], 52, L["weight"]); pills_w = sum(d.textlength(t, font=fnt) + 68 for t in labels) + 26 * (len(labels) - 1)
    x = (W - pills_w) // 2; py = y0 + 30
    for i, t in enumerate(labels):
        solid = f["count"] > 1 and i == 0
        x = pill(d, (x, py), t, fnt, tc if solid else None, tc, text_fill=(band_fill if solid else tc)) + 26
    line = f"{view}  ·  Instant Download  ·  {f['w']} x {f['h']} px  ·  {f['w'] / PRINT_DPI:.0f} x {f['h'] / PRINT_DPI:.0f} in at {PRINT_DPI} DPI" \\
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
    todo = [(d, v) for d, v in approved_with_files() if not (v["files"].get("bundle"))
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
            files = dict(v["files"]); files["mockups"] = recs; w.patch(d["concept_id"], v["variant_id"], files=files)
        made += 1; print(f"  {v['variant_id']}  {v.get('text') or ''}  -> {len(recs)} photo(s): {', '.join(Path(r).name for r in recs)}")
    if args.sample:
        th = 640; cols = 3; rows = -(-len(paths) // cols); sheet = Image.new("RGB", (cols * th, rows * th), "white")
        for i, p in enumerate(paths):
            im = Image.open(p); im.thumbnail((th - 10, th - 10)); sheet.paste(im, ((i % cols) * th + 5, (i // cols) * th + 5))
        sp = OUT / "mockups" / "views" / "sheet.jpg"; sheet.save(sp, quality=88); print(f"{len(paths)} photo(s); sheet -> {sp}")
    else:
        print(f"done — {made} design(s), {w.flush().get('patched', 0)} card record(s) patched")


def cmd_card(args):'''

EDITS = [
    ("mockup-rev3-2026-11-07.py\n", MARK + "\n"),
    ("rev3 2026-11-07 PST: front + back mock-ups",
     "rev4 2026-11-08 PST: `views`: one photo per garment view (front; back when there is a back print), each with the card's file band;\n"
     "single designs as a full-front print on every garment color their ink reads on. `tools/patch_mockup_views.py`.\n"
     "rev3 2026-11-07 PST: front + back mock-ups"),
    ("def cmd_card(args):", VIEWS),
    ('''    c = sub.add_parser("card");''', '''    vw = sub.add_parser("views"); vw.add_argument("--variant", nargs="*", default=[]); vw.add_argument("--sample", type=int, default=0); vw.add_argument("--redo", action="store_true")   # rev4
    c = sub.add_parser("card");'''),
    ('''"scene": cmd_scene, "pair": cmd_pair}''', '''"scene": cmd_scene, "pair": cmd_pair, "views": cmd_views}'''),
]

src = F.read_text()
if MARK in src:
    print(f"mockup.py already patched ({MARK}); skipped"); sys.exit(0)
out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"mockup.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/mockup.py", "b/mockup.py")); sys.exit(0)
bak = ROOT / "out" / f"mockup.py.bak-{STAMP}-pre-views"
shutil.copy2(F, bak); print(f"backup {bak}")
try:
    F.write_text(out); py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy2(bak, F); sys.exit(f"mockup.py FAILED, restored from backup: {e}")
print(f"mockup.py: patched ({MARK}); compiles")
