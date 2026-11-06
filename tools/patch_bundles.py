#!/usr/bin/env python3
# patch_bundles.py rev1 - 2026-11-06 10:36 PST
# Bundles and zipped SVGs (Hov 2026-11-06: "Yes, build bundles"). Etsy's help page 115015628347 (read 2026-11-06): 5 digital files per
# listing, 20 MB each; .zip is accepted and .svg is NOT on the accepted list. typeset.py `bundle` builds the zip(s), the collage and
# the BENCH card. These edits let the listing steps take a bundle, and put every listing's SVG files in a zip:
#   SCRIBE rev12  : a bundle listing may say bundle and zip; its facts (count, what is in the zips) come from typeset's record.
#                   A single design's SVG files are described as one ZIP file.
#   HERALD rev17  : a bundle uploads its zip(s) and shows some of its designs as extra photos. A single design's SVG files are
#                   zipped when the draft is made (with a copy of the PNG); no loose .svg is uploaded any more.
#   FOREMAN rev9  : `typeset bundle` runs after `typeset queue`.
# Anchors must occur exactly once; backups to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "agents"
if "scribe-rev12-2026-11-06.py" in (A / "scribe.py").read_text():
    print("scribe.py already has rev12; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = {
    "scribe.py": [
        ("scribe-rev11-2026-11-06.py\n", "scribe-rev12-2026-11-06.py\n"),
        ("rev11 2026-11-06 PST — the files block lists the cut files a TYPESET design brings",
         "rev12 2026-11-06 PST — bundles and zips. A TYPESET bundle (files.bundle) is listed as a bundle: bundle, pack and zip words are allowed, the\n"
         "  title must say bundle, and the files block comes from typeset's own record of what is in the zip(s). A single design's SVG files are\n"
         "  described as one ZIP file, because Etsy takes no loose .svg (help page 115015628347, read 2026-11-06).\n"
         "rev11 2026-11-06 PST — the files block lists the cut files a TYPESET design brings"),
        ('''def formats_of(files: dict) -> list[str]:
    out = []
''', '''def is_bundle(files: dict) -> bool:
    """rev12: a TYPESET bundle: several approved designs delivered in zip file(s)."""
    return bool(files.get("bundle"))


def formats_of(files: dict) -> list[str]:
    if is_bundle(files):
        return list(files["bundle"].get("formats") or [])
    out = []
'''),
        ('''    """One line per file HERALD uploads, measured from the file itself."""
    lines = []
''', '''    """One line per file HERALD uploads, measured from the file itself."""
    if is_bundle(files):                                                 # rev12: typeset wrote these when it built the zip(s)
        return list(files["bundle"].get("lines") or [])
    lines = []
'''),
        ('''            lines.append(label)
    for key in ("print_png", "transparent_png"):
''', '''            lines.append(label)
    if lines:                                                            # rev12: Etsy takes no loose .svg, so the SVG files travel in one ZIP
        lines = [f"ZIP file with {len(lines)} SVG file{'s' if len(lines) > 1 else ''} (and a copy of the PNG): " + "; ".join(lines)]
    for key in ("print_png", "transparent_png"):
'''),
        ('''    return (f"WHAT YOU GET\\nOne design, {len(lines)} file{'s' if len(lines) > 1 else ''}:\\n{got}\\nDownload from Etsy after purchase. Nothing is shipped.\\n\\n"
''', '''    head = f"A bundle of {files['bundle']['count']} designs:" if is_bundle(files) else f"One design, {len(lines)} file{'s' if len(lines) > 1 else ''}:"   # rev12
    return (f"WHAT YOU GET\\n{head}\\n{got}\\nDownload from Etsy after purchase. Nothing is shipped.\\n\\n"
'''),
        ('''must not appear anywhere. This is ONE design: no bundle, pack, set or collection.",
''', '''must not appear anywhere. " + (f"This is a BUNDLE of {files['bundle']['count']} designs: the title must say bundle and give the number of designs; never describe it as one design." if is_bundle(files) else "This is ONE design: no bundle, pack, set or collection."),
'''),
        ('''def missing_format_words(files: dict) -> list[str]:
    words = []
''', '''def missing_format_words(files: dict) -> list[str]:
    if is_bundle(files):                                                 # rev12: a bundle may say bundle and zip; format words follow what is inside it
        b = files["bundle"]
        return [] if b.get("cut") else ([w for w in FORMAT_WORDS["svg"] if w not in ("svg", "vector", "vectors")] if b.get("svg") else list(FORMAT_WORDS["svg"]))
    words = []
'''),
        ('''    """The search phrase for THIS listing: formats not in the folder are swapped for the one that is."""
    k = keyword
''', '''    """The search phrase for THIS listing: formats not in the folder are swapped for the one that is."""
    if is_bundle(files):                                                 # rev12: a bundle is sold under its bundle keyword as it is
        return " ".join(keyword.split())
    k = keyword
'''),
        ('''    """Deterministic cleanup for formats not in the folder. svg -> png when png exists; cut-file phrases removed."""
''', '''    """Deterministic cleanup for formats not in the folder. svg -> png when png exists; cut-file phrases removed."""
    if is_bundle(files):                                                 # rev12: clean by what the bundle holds
        b = files["bundle"]
        if b.get("cut"): return text
        files = {"svg": "x", "svg_kind": "print", "print_png": "x"} if b.get("svg") else {"print_png": "x"}
'''),
        ('''            if mentions(L.title, bad_words) or PACK_RE.search(L.title):
                L.title = drop_pack_words(sanitize_copy(L.title, files_))[:TITLE_MAX]; log(f"    title sanitized -> {L.title}")
            L.materials = [m for m in (sanitize_copy(m, files_) for m in L.materials) if m.strip() and not mentions(m, PACK_WORDS + DELIVERY_WORDS)] or ["digital file"]
''', '''            if mentions(L.title, bad_words) or (PACK_RE.search(L.title) and not is_bundle(files_)):
                L.title = (sanitize_copy(L.title, files_) if is_bundle(files_) else drop_pack_words(sanitize_copy(L.title, files_)))[:TITLE_MAX]; log(f"    title sanitized -> {L.title}")
            L.materials = [m for m in (sanitize_copy(m, files_) for m in L.materials) if m.strip() and not mentions(m, [] if is_bundle(files_) else PACK_WORDS + DELIVERY_WORDS)] or ["digital file"]
'''),
        ('''            if c.get("digital", True) and not mentions(L.title, ["png", "svg"]):
''', '''            if is_bundle(files_) and not mentions(L.title, ["bundle"]):          # rev12
                last_err = f"This is a bundle of {files_['bundle']['count']} designs: the title must say bundle and the number of designs."
                log(f"    attempt {attempt} title does not say bundle: {L.title[:60]}")
                continue
            if c.get("digital", True) and not mentions(L.title, ["png", "svg"]):
'''),
    ],
    "herald.py": [
        ("herald-rev16-2026-11-06.py\n", "herald-rev17-2026-11-06.py\n"),
        ("rev16 2026-11-06 PST — a TYPESET design's two cut files (cut_svg, cut_1color_svg) are uploaded with its SVG and PNG.",
         "rev17 2026-11-06 PST — zips. Etsy takes 5 digital files of 20 MB and .zip, but no loose .svg (help page 115015628347, read 2026-11-06).\n"
         "  A listing's SVG files (svg, cut_svg, cut_1color_svg) are zipped when the draft is made, with a copy of the PNG; the PNG is also\n"
         "  uploaded loose. A TYPESET bundle uploads its zip file(s) only, and adds up to 8 of its designs as extra listing photos.\n"
         "rev16 2026-11-06 PST — a TYPESET design's two cut files (cut_svg, cut_1color_svg) are uploaded with its SVG and PNG."),
        ('''    return shots


''', '''    for i, rel in enumerate(((files.get("bundle") or {}).get("previews") or [])[:8], start=1):   # rev17: a bundle also shows some of its designs
        shots.append((f"design {i}", OUT / rel))
    return shots


'''),
        ('''def publish_one(c, shop_id, L, price, files, slug, rec, pub, by_variant, save):
''', '''def svg_zip(files: dict, fname: str, variant_id: str) -> Path:
    """rev17: one zip with the listing's SVG files and a copy of its PNG, built when the draft is made (Etsy takes no loose .svg)."""
    import zipfile
    out = OUT / "listing-files" / variant_id; out.mkdir(parents=True, exist_ok=True)
    z = out / f"{fname}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for key, tail in (("svg", ".svg"), ("cut_svg", "-cut-file.svg"), ("cut_1color_svg", "-cut-file-1-color.svg"), ("print_png", f"-{files.get('print_px')}px.png")):
            if files.get(key): zf.write(OUT / files[key], f"{fname}{tail}")
    return z


def publish_one(c, shop_id, L, price, files, slug, rec, pub, by_variant, save):
'''),
        ('''            elif files.get("svg"):
                uploads.append((OUT / files["svg"], etsy_filename(fname, ".svg")))
            if L.get("digital", True) and files.get("print_png"):
                uploads.append((OUT / files["print_png"], etsy_filename(fname, f"-{files.get('print_px')}px.png")))
            if L.get("digital", True) and files.get("transparent_png"):
                uploads.append((OUT / files["transparent_png"], etsy_filename(fname, "-transparent.png")))
            for key, tail in (("cut_svg", "-cut-file.svg"), ("cut_1color_svg", "-cut-file-1-color.svg")):   # rev16: typeset designs
                if L.get("digital", True) and files.get(key):
                    uploads.append((OUT / files[key], etsy_filename(fname, tail)))
''', '''            elif files.get("bundle"):                                             # rev17: a bundle is its zip file(s), nothing else
                zs = files["bundle"]["zips"]
                uploads = [(OUT / z, Path(z).name) for z in zs]                   # typeset names them for the buyer: christmas-bundle-21-designs.zip
            elif any(files.get(k) for k in ("svg", "cut_svg", "cut_1color_svg")):   # rev17: the SVG files travel in one zip
                uploads.append((svg_zip(files, fname, L["variant_id"]), etsy_filename(fname, ".zip")))
            if L.get("digital", True) and files.get("print_png") and not files.get("bundle"):
                uploads.append((OUT / files["print_png"], etsy_filename(fname, f"-{files.get('print_px')}px.png")))
            if L.get("digital", True) and files.get("transparent_png") and not files.get("bundle"):
                uploads.append((OUT / files["transparent_png"], etsy_filename(fname, "-transparent.png")))
'''),
    ],
    "foreman.py": [
        ("foreman-rev8-2026-11-06.py\n", "foreman-rev9-2026-11-06.py\n"),
        ("rev8 2026-11-06 PST — the image window checks that llama-server is really gone.",
         "rev9 2026-11-06 PST — `typeset bundle` runs after `typeset queue`: approved typeset designs become bundle cards when a group is large enough.\n"
         "rev8 2026-11-06 PST — the image window checks that llama-server is really gone."),
        ('''            cy.agent("typeset", "build"); cy.agent("typeset", "cut"); cy.agent("typeset", "queue")
''', '''            cy.agent("typeset", "build"); cy.agent("typeset", "cut"); cy.agent("typeset", "queue")
            cy.agent("typeset", "bundle", "--niche", typeset_niche())             # rev9
'''),
        ("PDT by FOREMAN rev8_", "PDT by FOREMAN rev9_"),
    ],
}


def apply(path, edits):
    src = path.read_text(); out = src
    for old, new in edits:
        n = out.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times, expected 1:\n{old[:200]}")
        out = out.replace(old, new)
    return src, out


plans = [(A / name, *apply(A / name, edits)) for name, edits in EDITS.items()]
if DRY:
    for p, src, out in plans:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{p.name}", f"b/{p.name}"))
    sys.exit(0)
ts = time.strftime("%Y-%m-%d-%H%M%S")
backups = []
for p, src, out in plans:
    bak = ROOT / "out" / f"{p.name}.bak-{ts}-pre-bundles"
    shutil.copy2(p, bak); backups.append((p, bak)); print(f"backup {bak}")
try:
    for p, src, out in plans:
        p.write_text(out); py_compile.compile(str(p), doraise=True)
except Exception as e:
    for p, bak in backups:
        shutil.copy2(bak, p)
    sys.exit(f"FAILED, restored from backups: {e}")
print("scribe rev12, herald rev17, foreman rev9 applied; all compile")
