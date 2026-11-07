#!/usr/bin/env python3
# patch_streetwear_listing.py rev1 - 2026-11-07 02:00 PST
# The listing side for streetwear's two-ink, front-and-back designs (Hov approved 7 of the first 8 on 2026-11-07; "just keep going"):
#   HERALD rev23: a pair (a design with dark_png or chest_png) uploads THREE files: one zip with all eight (back and front chest print, SVG and
#                 PNG, for light and for dark shirts, each named for what it is) and the two back-print PNGs loose. Photos: the preview card,
#                 the two-shirt front-and-back panel (the typeset preview), the light version on white, the dark version on charcoal.
#   SCRIBE rev15: the files block for a pair names the zip's eight files and the two loose PNGs with their measured sizes; the model is told it
#                 may say front and back, light and dark shirts.
#   MOCKUP rev2:  the preview card adds FRONT + BACK and LIGHT + DARK pills for a pair.
#   listing_rules rev3: R10 (hold pairs until HERALD ships them) is removed.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diffs and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
A = ROOT / "agents"

PAIR_ZIP = '''PAIR_FILES = (("svg", "-back-light-shirts.svg"), ("print_png", "-back-light-shirts.png"), ("dark_svg", "-back-dark-shirts.svg"),
              ("dark_png", "-back-dark-shirts.png"), ("chest_svg", "-front-chest-light-shirts.svg"), ("chest_png", "-front-chest-light-shirts.png"),
              ("chest_dark_svg", "-front-chest-dark-shirts.svg"), ("chest_dark_png", "-front-chest-dark-shirts.png"))   # rev23


def is_pair(files: dict) -> bool:
    """rev23: a streetwear design with a dark-shirt version and/or a front chest print (TYPESET rev4)."""
    return bool(files.get("dark_png") or files.get("chest_png"))


def svg_zip(files: dict, fname: str, variant_id: str) -> Path:'''

EDITS = {
 A / "herald.py": ("herald-rev23-2026-11-07.py", [
    ("herald-rev22-2026-11-06.py\n", "herald-rev23-2026-11-07.py\n"),
    ("rev22 2026-11-06 PST — the preview card", "rev23 2026-11-07 PST — streetwear pairs (TYPESET rev4: a back print and a front chest print, each for light and dark shirts):\n"
     "  three files (one zip with all eight, each named for what it is, and the two back-print PNGs loose); photos: card, the two-shirt panel,\n"
     "  the light version on white, the dark version on charcoal. `tools/patch_streetwear_listing.py`.\n"
     "rev22 2026-11-06 PST — the preview card"),
    ('''def svg_zip(files: dict, fname: str, variant_id: str) -> Path:''', PAIR_ZIP),
    ('''    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for key, tail in (("svg", ".svg"), ("cut_svg", "-cut-file.svg"), ("cut_1color_svg", "-cut-file-1-color.svg"), ("print_png", f"-{files.get('print_px')}px.png")):
            if files.get(key): zf.write(OUT / files[key], f"{fname}{tail}")''',
     '''    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        if is_pair(files):                                               # rev23: all eight files of a streetwear pair
            for key, tail in PAIR_FILES:
                if files.get(key): zf.write(OUT / files[key], f"{fname}{tail}")
            return z
        for key, tail in (("svg", ".svg"), ("cut_svg", "-cut-file.svg"), ("cut_1color_svg", "-cut-file-1-color.svg"), ("print_png", f"-{files.get('print_px')}px.png")):
            if files.get(key): zf.write(OUT / files[key], f"{fname}{tail}")'''),
    ('''            if L.get("digital", True) and files.get("print_png") and not files.get("bundle"):
                uploads.append((OUT / files["print_png"], etsy_filename(fname, f"-{files.get('print_px')}px.png")))''',
     '''            if L.get("digital", True) and files.get("print_png") and not files.get("bundle"):
                tail = "-back-light-shirts" if is_pair(files) else ""                 # rev23
                uploads.append((OUT / files["print_png"], etsy_filename(fname, f"{tail}-{files.get('print_px')}px.png")))
            if L.get("digital", True) and files.get("dark_png") and not files.get("bundle"):   # rev23: the dark-shirt back print, loose too
                uploads.append((OUT / files["dark_png"], etsy_filename(fname, f"-back-dark-shirts-{files.get('print_px')}px.png")))'''),
    ('''    for name, bg in (("on-white", (255, 255, 255)), ("on-charcoal", (38, 38, 42))):
        canvas = Image.new("RGB", (IMG_PX, IMG_PX), bg)
        canvas.paste(art, ((IMG_PX - art.width) // 2, (IMG_PX - art.height) // 2), art)''',
     '''    dark = None
    if files.get("dark_png"):                                                # rev23: a pair shows both shirts, then its dark version on charcoal
        if files.get("preview") and (OUT / files["preview"]).exists():
            shots.append(("light and dark shirt versions, front and back", OUT / files["preview"]))
        dark = Image.open(OUT / files["dark_png"]).convert("RGBA"); dark.thumbnail((IMG_PX - 200, IMG_PX - 200), Image.LANCZOS)
    for name, bg in (("on-white", (255, 255, 255)), ("on-charcoal", (38, 38, 42))):
        canvas = Image.new("RGB", (IMG_PX, IMG_PX), bg)
        a_ = dark if (dark is not None and name == "on-charcoal") else art
        canvas.paste(a_, ((IMG_PX - a_.width) // 2, (IMG_PX - a_.height) // 2), a_)'''),
 ]),
 A / "scribe.py": ("scribe-rev15-2026-11-07.py", [
    ("scribe-rev14-2026-11-06.py\n", "scribe-rev15-2026-11-07.py\n"),
    ("rev14 2026-11-06 PST — step 8b,", "rev15 2026-11-07 PST — streetwear pairs (a back print and a front chest print, each for light and dark shirts): the files block names the\n"
     "  zip's eight files and the two loose back-print PNGs with measured sizes; the model is told it may say front and back, light and dark shirts.\n"
     "rev14 2026-11-06 PST — step 8b,"),
    ('''    if is_bundle(files):                                                 # rev12: typeset wrote these when it built the zip(s)
        return list(files["bundle"].get("lines") or [])
    lines = []''', '''    if is_bundle(files):                                                 # rev12: typeset wrote these when it built the zip(s)
        return list(files["bundle"].get("lines") or [])
    if is_pair(files):                                                   # rev15: a streetwear pair, as HERALD rev23 uploads it
        keys = ("svg", "print_png", "dark_svg", "dark_png", "chest_svg", "chest_png", "chest_dark_svg", "chest_dark_png")
        n = sum(1 for k in keys if files.get(k))
        def size(rel):
            with Image.open(OUT / rel) as im: w, h = im.size
            return f"{w} x {h} px (about {w / PRINT_DPI:.1f} x {h / PRINT_DPI:.1f} in at {PRINT_DPI} DPI)"
        chest = f"; the front chest print is {size(files['chest_png'])}" if files.get("chest_png") else ""
        out = [f"ZIP file with {n} files: the back print and the front chest print, each as an SVG vector file (for printing and resizing, not a cut file) "
               f"and a transparent PNG, in a version for light shirts and a version for dark shirts{chest}"]
        out.append(f"PNG back print for light shirts, transparent background, {size(files['print_png'])}")
        if files.get("dark_png"): out.append(f"PNG back print for dark shirts, transparent background, {size(files['dark_png'])}")
        return out
    lines = []'''),
    ('''def is_print_svg(files: dict) -> bool:''', '''def is_pair(files: dict) -> bool:
    """rev15: a streetwear design with a dark-shirt version and/or a front chest print (TYPESET rev4)."""
    return bool(files.get("dark_png") or files.get("chest_png"))


def is_print_svg(files: dict) -> bool:'''),
    ('''            "RULE": ("The SVG is a full-color print file, never a cut file: never write cut file, cricut, silhouette, cutting or vinyl. " if is_print_svg(files) else "")''',
     '''            "RULE": ("This design comes as a back print plus a matching front chest print, each in a version for light shirts and one for dark shirts: you may say front and back, and light and dark shirts. " if is_pair(files) else "")   # rev15
                    + ("The SVG is a full-color print file, never a cut file: never write cut file, cricut, silhouette, cutting or vinyl. " if is_print_svg(files) else "")'''),
 ]),
 A / "mockup.py": ("mockup-rev2-2026-11-07.py", [
    ("mockup-rev1-2026-11-06.py\n", "mockup-rev2-2026-11-07.py\n"),
    ('''Created: 2026-11-06 21:55 PST (rev1)''', '''rev2 2026-11-07 PST: a streetwear pair (dark_png / chest_png) gets FRONT + BACK and LIGHT + DARK pills on the card.
Created: 2026-11-06 21:55 PST (rev1)'''),
    ('''    f["formats"] = fmts''', '''    f["formats"] = fmts
    f["front_back"], f["two_inks"] = bool(files.get("chest_png")), bool(files.get("dark_png"))   # rev2'''),
    ('''    labels = ([f"{f['count']} DESIGNS"] if f["count"] > 1 else []) + f["formats"] + (["+ CUT FILES"] if f["cut"] else [])''',
     '''    labels = ([f"{f['count']} DESIGNS"] if f["count"] > 1 else []) + f["formats"] + (["+ CUT FILES"] if f["cut"] else []) \\
        + (["FRONT + BACK"] if f.get("front_back") else []) + (["LIGHT + DARK"] if f.get("two_inks") else [])   # rev2'''),
 ]),
 A / "listing_rules.py": ("listing_rules-rev3-2026-11-07.py", [
    ("listing_rules-rev2-2026-11-07.py\n", "listing_rules-rev3-2026-11-07.py\n"),
    ('''        # 10 (rev2, 2026-11-07): a streetwear design brings a dark-shirt version and a front chest print; HERALD does not ship those yet
        if any(files.get(k) for k in ("dark_png", "chest_png")):
            errs.append("R10 the design has dark-shirt / front-chest files that HERALD does not ship yet")
''', '''        # 10 (rev2) removed in rev3, 2026-11-07: HERALD rev23 ships a streetwear pair's dark-shirt and chest files
'''),
 ]),
}

for path, (marker, edits) in EDITS.items():
    src = path.read_text()
    if marker in src:
        print(f"{path.name}: already patched ({marker}); skipped"); continue
    out = src
    for old, new in edits:
        n = out.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times, expected 1:\n{old[:200]}")
        out = out.replace(old, new)
    if DRY:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{path.name}", f"b/{path.name}")); continue
    bak = ROOT / "out" / f"{path.name}.bak-{STAMP}-pre-streetwear-listing"
    shutil.copy2(path, bak); print(f"backup {bak}")
    try:
        path.write_text(out); py_compile.compile(str(path), doraise=True)
    except Exception as e:
        shutil.copy2(bak, path); sys.exit(f"{path.name} FAILED, restored from backup: {e}")
    print(f"{path.name}: patched ({marker}); compiles")
