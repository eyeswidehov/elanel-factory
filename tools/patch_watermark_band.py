#!/usr/bin/env python3
# patch_watermark_band.py rev1 - 2026-11-08 PST
# MOCKUP rev6, HERALD rev29 (Hov 2026-11-08: bundle photos of the individual graphics have no protection; band across the middle, "All bare
# photos"; 85% solid and pills only were Claude's recommendation on the sample sheet, out/mockups/watermark-test/sheet.jpg).
#   mockup.watermark(im, files): the file band's pills, no fine print, across the middle of a photo, opacity from config `mockups.watermark_opacity`.
#   herald.listing_images: on-white and on-charcoal, the two-shirt panel and bundle/set member photos are banded when built, so new drafts carry it.
#     A bundle's collage (its on-white and on-charcoal) stays clean: each design on it is tiny. The preview card and the mock-ups stay clean.
#   herald.py band-photos [--variant id] [--redo] [--apply]: replaces only those photos on existing listings, each at its own rank, keeping its alt
#     text. Photos are found by their alt text on Etsy, never by position. Active and draft listings, plus inactive framed sets. Dry run unless --apply.
#     Before-values go on the 07 record (`before_band`) before any write.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
MO, HE, CF = ROOT / "agents" / "mockup.py", ROOT / "agents" / "herald.py", ROOT / "config" / "factory.yaml"

BAND_OLD = '''    L = LOOKS[DEFAULT_LOOK]; fnt = font(L["font"], 64, L["weight"]); tiny = font("zillaslab/ZillaSlab-Medium.ttf", 38)
    labels = ([f"{f['count']} DESIGNS"] if f["count"] > 1 else []) + f["formats"] + (["+ CUT FILES"] if f["cut"] else []) \\
        + (["FRONT + BACK"] if f.get("front_back") else []) + (["LIGHT + DARK"] if f.get("two_inks") else []) + f.get("extra", [])
    pills_w = sum(d.textlength(t, font=fnt) + 68 for t in labels) + 26 * (len(labels) - 1)
    if pills_w > W - 160:
        fnt = font(L["font"], 52, L["weight"]); pills_w = sum(d.textlength(t, font=fnt) + 68 for t in labels) + 26 * (len(labels) - 1)
    x = (W - pills_w) // 2; py = y0 + 30
    for i, t in enumerate(labels):
        solid = f["count"] > 1 and i == 0
        x = pill(d, (x, py), t, fnt, tc if solid else None, tc, text_fill=(band_fill if solid else tc)) + 26
'''
BAND_NEW = '''    py = y0 + 30; fnt = band_pills(d, f, W, py, band_fill, tc); tiny = font("zillaslab/ZillaSlab-Medium.ttf", 38)
'''
HELPERS = '''def band_pills(d, f: dict, W: int, py: int, band_fill, tc):
    """The band's format pills, centered, at height py. Returns the font used."""
    L = LOOKS[DEFAULT_LOOK]; fnt = font(L["font"], 64, L["weight"])
    labels = ([f"{f['count']} DESIGNS"] if f["count"] > 1 else []) + f["formats"] + (["+ CUT FILES"] if f["cut"] else []) \\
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


def file_band(canvas: Image.Image, files: dict, view: str):'''

BAND_FN = r'''BARE_PHOTO = re.compile(r"(?:— |\()(on white|on charcoal|design \d+|light and dark shirt versions, front and back)\)?\s*$")


def do_band_photos(args: list[str]):
    """rev29: put the protective band on the bare-design photos of existing listings. Only those photos change, each at its own rank. Dry run unless --apply."""
    apply, redo = "--apply" in args, "--redo" in args
    variant = args[args.index("--variant") + 1] if "--variant" in args else None
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    pub_path = QUEUE / "07-published.json"; pub = json.loads(pub_path.read_text())
    cards = {v.get("variant_id"): v.get("files") or {} for d in json.loads((QUEUE / "03-designs.json").read_text()).get("designs", []) for v in d.get("variants", [])}
    save = lambda: pub_path.write_text(json.dumps(pub, indent=2))
    n_ok = n_held = n_same = n_fail = n_photos = 0
    with client() as c:
        for p in pub["published"]:
            lid, vid = p.get("listing_id"), p.get("variant_id")
            if not lid or (variant and vid != variant) or p.get("etsy_state") not in ("active", "draft", "inactive"):
                continue
            f = cards.get(vid) or {}; b = f.get("bundle") or {}; is_set = b.get("kind") == "set"; collage = bool(b) and not is_set
            if p.get("etsy_state") == "inactive" and not is_set:             # Hov's deactivated duplicates are not on view
                continue
            if p.get("band_ok") and not redo:
                n_same += 1; continue
            cur = c.get(f"/listings/{lid}"); cur.raise_for_status(); cur = cur.json()
            if cur.get("state") not in ("active", "draft", "inactive"):
                print(f"  {lid}: state {cur.get('state')}, skipped"); continue
            imgs = c.get(f"/listings/{lid}/images"); imgs.raise_for_status(); imgs = sorted(imgs.json().get("results", []), key=lambda i: i["rank"])
            why = ["a photo on Etsy is not HERALD's own"] if {i["listing_image_id"] for i in imgs} - {i.get("listing_image_id") for i in p.get("images") or []} else []
            if not why:
                try:
                    shots = dict(listing_images(f, vid))
                except Exception as ex:
                    why = [f"photos could not be built: {type(ex).__name__}: {str(ex)[:120]}"]
            todo = []
            if not why:
                for i in imgs:
                    alt = html.unescape(i.get("alt_text") or ""); m = BARE_PHOTO.search(alt)
                    if not m or (collage and m[1].startswith("on ")):
                        continue
                    if m[1] not in shots:
                        why.append(f"no photo built for {m[1]!r}"); continue
                    todo.append((i["rank"], m[1], shots[m[1]], alt))
                if not todo and not why:
                    why.append("no bare photo found by its alt text")
            if why:
                n_held += 1; print(f"  {lid} {vid}\n    HELD: " + "; ".join(why), flush=True); continue
            print(f"  {lid} [{cur.get('state')}] {vid}\n    band on: " + ", ".join(f"{r}:{n}" for r, n, _, _ in todo), flush=True)
            n_photos += len(todo)
            if not apply:
                n_ok += 1; continue
            p["before_band"] = {"at": datetime.now().isoformat(timespec="seconds"), "images": [{"listing_image_id": i["listing_image_id"], "rank": i["rank"], "alt_text": i.get("alt_text")} for i in imgs]}
            p["band_ok"] = False; save()                                     # the before-values are on disk BEFORE any write
            try:
                for rank, _, path, alt in todo:
                    upload_image_at(c, shop_id, lid, path, rank, alt)
                p["band_ok"] = True; p["band_at"] = datetime.now().isoformat(timespec="seconds"); n_ok += 1; print("    updated", flush=True)
            except Exception as ex:
                n_fail += 1; print(f"    FAILED: {type(ex).__name__}: {str(ex)[:200]}", flush=True)
            now_imgs = c.get(f"/listings/{lid}/images"); now_imgs.raise_for_status()
            p["images"] = [{"rank": i["rank"], "listing_image_id": i["listing_image_id"]} for i in now_imgs.json().get("results", [])]; save()
    print(f"done — {n_ok} listing(s) {'updated' if apply else 'would be updated (dry run; --apply sends)'}, {n_photos} photo(s), {n_same} already banded, {n_held} held, {n_fail} failed. Photos only.")


def do_states():'''

M_EDITS = [
    ("mockup-rev5-2026-11-08.py\n", "mockup-rev6-2026-11-08.py\n"),
    ("rev5 2026-11-08 PST: a framed set's card", "rev6 2026-11-08 PST: `watermark`: the band's pills across the middle of a bare-design photo (Hov). `tools/patch_watermark_band.py`.\nrev5 2026-11-08 PST: a framed set's card"),
    (BAND_OLD, BAND_NEW),
    ("def file_band(canvas: Image.Image, files: dict, view: str):", HELPERS),
]
H_EDITS = [
    ("herald-rev28-2026-11-08.py\n", "herald-rev29-2026-11-08.py\n"),
    ("rev28 2026-11-08 PST — `herald.py live-photos", "rev29 2026-11-08 PST — bare-design photos carry the protective band (mockup.watermark); `herald.py band-photos [--variant id] [--redo] [--apply]` puts it on existing listings, those photos only. `tools/patch_watermark_band.py`.\nrev28 2026-11-08 PST — `herald.py live-photos"),
    ('''    src = OUT / (files.get("print_png") or files.get("transparent_png"))
    art = Image.open(src).convert("RGBA")
    art.thumbnail((IMG_PX - 200, IMG_PX - 200), Image.LANCZOS)
''', '''    import mockup                                                            # rev29: the protective band
    src = OUT / (files.get("print_png") or files.get("transparent_png"))
    art = Image.open(src).convert("RGBA")
    art.thumbnail((IMG_PX - 200, IMG_PX - 200), Image.LANCZOS)
    b_ = files.get("bundle") or {}; collage = bool(b_) and b_.get("kind") != "set"   # a bundle's on-white and on-charcoal are its collage: left clean
'''),
    ('''            shots.append(("light and dark shirt versions, front and back", OUT / files["preview"]))
''', '''            p_ = outdir / "panel.jpg"; mockup.watermark(Image.open(OUT / files["preview"]), files).save(p_, quality=90)
            shots.append(("light and dark shirt versions, front and back", p_))
'''),
    ('''        p = outdir / f"{name}.jpg"; canvas.save(p, quality=90); shots.append((name.replace("-", " "), p))
''', '''        if not collage:
            canvas = mockup.watermark(canvas, files)
        p = outdir / f"{name}.jpg"; canvas.save(p, quality=90); shots.append((name.replace("-", " "), p))
'''),
    ('''        shots.append((f"design {i}", OUT / rel))
''', '''        p_ = outdir / f"design-{i}.jpg"; mockup.watermark(Image.open(OUT / rel), files).save(p_, quality=90)
        shots.append((f"design {i}", p_))
'''),
    ("def do_states():", BAND_FN),
    ('"states": do_states,', '"states": do_states, "band-photos": lambda: do_band_photos(sys.argv[2:]),'),
]
C_EDITS = [
    ("mockups:                            # rev1f 2026-11-08", "mockups:                            # rev1g 2026-11-08"),
    ("  min_contrast: 2.0 ", "  watermark_opacity: 0.85           # how solid the protective band is across bare-design listing photos (1.0 = solid)\n  min_contrast: 2.0 "),
]
def apply(path, edits, mark):
    src = path.read_text()
    if mark in src:
        print(f"{path.name}: already patched; skipped"); return None
    out = src
    for old, new in edits:
        n = out.count(old)
        if n != 1: sys.exit(f"{path.name}: anchor found {n} times, expected 1:\n{old[:160]}")
        out = out.replace(old, new)
    return src, out
jobs = [(MO, apply(MO, M_EDITS, "def watermark(")), (HE, apply(HE, H_EDITS, "def do_band_photos(")), (CF, apply(CF, C_EDITS, "watermark_opacity"))]
jobs = [(p, j) for p, j in jobs if j]
if DRY:
    for p, (a, b) in jobs: print(p.name, "would change:", sum(1 for l in difflib.unified_diff(a.splitlines(), b.splitlines()) if l[:1] in "+-"), "lines")
    sys.exit(0)
baks = []
for p, _ in jobs:
    b = ROOT / "out" / f"{p.name}.bak-{STAMP}-pre-watermark"; shutil.copy2(p, b); baks.append((p, b)); print(f"backup {b}")
try:
    for p, (_, out) in jobs: p.write_text(out)
    py_compile.compile(str(MO), doraise=True); py_compile.compile(str(HE), doraise=True)
    import yaml; assert yaml.safe_load(CF.read_text())["mockups"]["watermark_opacity"] == 0.85
except Exception as e:
    for p, b in baks: shutil.copy2(b, p)
    sys.exit(f"FAILED, restored from backup: {e}")
print("patched; both agents compile and the config parses")
