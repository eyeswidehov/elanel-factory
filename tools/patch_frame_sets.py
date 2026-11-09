#!/usr/bin/env python3
# patch_frame_sets.py rev1 - 2026-11-08 01:15 PST
# Framed designs become real sets (Hov 2026-11-08: "i thought framed designs were bundle packs? and if they are not then we need to treat them
# as such"; "Yes, make them sets"): one framed design + its 5 illustrations as separate transparent PNGs, 6 pieces.
#   TYPESET rev4c `sets [--variant ...] [--dry-run]`: cuts the 5 placed illustrations out of the art library (the same background removal the design
#       itself uses), writes illustrations/NN-<slug>.png and a preview on white, one zip, and records files.bundle {kind: set, count: 6, zips, lines,
#       formats, svg, cut: false, previews}. The design's own svg and PNG stay on the record and on the listing.
#   listing_rules needs nothing: design_count reads bundle.count (6: the 4-6 ladder tier, 8.00; section Bundles; title says Bundle; "A bundle of 6 designs").
#   SCRIBE rev16: the model is told what the set is.
#   MOCKUP rev5: a set's card and band carry "+ 5 ILLUSTRATIONS" and the design's own sizes; `views` takes sets.
#   HERALD rev26: a new draft of a set uploads the design's zip and PNG plus the set's zip; `update --set-live` may update an ACTIVE set: only a listing
#       of kind set, only when every photo on Etsy is one HERALD put there; adds the set's zip, deletes nothing.
# Anchors must occur exactly as counted; backup to out/; idempotent; --dry-run prints the diffs and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
A = ROOT / "agents"

CMD_SETS = '''def cmd_sets(args):
    """rev4c: a framed design as a real set: the design plus its 5 placed illustrations as separate transparent PNGs in one zip (files.bundle, kind set)."""
    import glob, zipfile, studio
    from PIL import Image
    from queuefile import DesignsWriter, write_json_atomic
    out = ROOT / "out"; q = ROOT / "queue"
    specs = {}
    for fp in glob.glob(str(out / "typeset" / "*" / "specs.json")):
        s = json.loads(Path(fp).read_text()); s = s if isinstance(s, list) else next((x for x in s.values() if isinstance(x, list)), [])
        specs.update({x["variant_id"]: x for x in s if isinstance(x, dict) and x.get("variant_id")})
    designs = json.loads((q / "03-designs.json").read_text())["designs"]
    w = DesignsWriter(q / "03-designs.json"); made = {}
    for c in designs:
        for v in c["variants"]:
            if v.get("status") != "approved" or (v.get("typeset") or {}).get("template") != "frame" or not v.get("files"): continue
            if args.variant and v["variant_id"] not in args.variant: continue
            if (v["files"].get("bundle") or {}).get("kind") == "set" and not args.redo: continue
            d = specs.get(v["variant_id"])
            if not d: log(f"  {v['variant_id']}: no spec found; skipped"); continue
            names = [d["side_icon"], d["small_icons"][0], d["hero_icon"], d["small_icons"][1], d["small_icons"][2]]
            base = out / Path(v["files"]["print_png"]).parent; ill = base / "illustrations"; pngs = []; sizes = []; prev = []; bad = []
            for i, n in enumerate(names, start=1):
                src = ART_DIR / art_key(d) / f"{slug(n)}.png"
                if not src.exists(): bad.append(n); continue
                rgba = studio.trim(studio.remove_background(Image.open(src), tol=40), pad=6)
                sizes.append(rgba.size); pngs.append((f"{i:02d}-{slug(n)}.png", rgba))
            if bad or len(pngs) != 5:
                log(f"  {v['variant_id']}: illustrations missing: {bad}; skipped"); continue
            zname = f"{slug(v.get('text') or 'framed-design')}-5-illustrations.zip"
            mw, mh = max(s[0] for s in sizes), max(s[1] for s in sizes)
            log(f"  {v['variant_id']}  {v.get('text')}: 5 illustrations, up to {mw} x {mh} px -> {zname}")
            if args.dry_run: continue
            ill.mkdir(exist_ok=True)
            for name, rgba in pngs:
                rgba.save(ill / name, dpi=(300, 300))
                white = Image.new("RGB", (2000, 2000), "white"); im = rgba.copy()
                k = min(1700 / im.width, 1700 / im.height); im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
                white.paste(im, ((2000 - im.width) // 2, (2000 - im.height) // 2), im); pj = ill / (Path(name).stem + "-preview.jpg"); white.save(pj, quality=90)
                prev.append(str(pj.relative_to(out)))
            z = base / zname
            with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
                for name, _ in pngs: zf.write(ill / name, name)
            with Image.open(out / v["files"]["print_png"]) as im: W, H = im.size
            pretty = "; ".join(n for n in names)
            lines = ["ZIP file with the framed design: SVG vector file (for printing and resizing, not a cut file) and a copy of the PNG",
                     f"PNG of the framed design, transparent background, {W} x {H} px (about {W / 300:.1f} x {H / 300:.1f} in at 300 DPI)",
                     f"ZIP file with its 5 illustrations as separate PNGs with transparent backgrounds, up to {mw} x {mh} px (about {mw / 300:.1f} x {mh / 300:.1f} in at 300 DPI): {pretty}"]
            files = dict(v["files"])
            files["bundle"] = {"kind": "set", "count": 6, "members": [], "zips": [str(z.relative_to(out))], "lines": lines, "svg": True, "cut": False,
                               "formats": ["SVG vector print file", "PNG transparent background, 300 DPI print size"], "previews": prev}
            w.patch(c["concept_id"], v["variant_id"], files=files); made[v["variant_id"]] = files
    if args.dry_run or not made:
        log(f"done — {len(made)} set(s) recorded" + (" (dry run)" if args.dry_run else "")); return
    st = w.flush()
    fp = q / "04-files.json"; rec = json.loads(fp.read_text())
    for r in rec["files"]:
        if r.get("variant_id") in made: r["bundle"] = made[r["variant_id"]]["bundle"]
    write_json_atomic(fp, rec)
    log(f"done — {len(made)} set(s), {st.get('patched', 0)} card record(s) patched")


def main():'''

SET_RULE = '''("This listing is a SET: one framed design plus its 5 illustrations as separate PNG files, 6 pieces in all. Say so plainly. " if (files.get("bundle") or {}).get("kind") == "set" else "") + ("This design comes as a back print'''

EDITS = {
 A / "typeset.py": ("rev4c 2026-11-08 PST", [
    ("rev4b 2026-11-07 PST — streetwear refs 17 and 18:", "rev4c 2026-11-08 PST — `sets`: a framed design + its 5 illustrations as separate transparent PNGs, one zip, files.bundle kind set (`tools/patch_frame_sets.py`).\nrev4b 2026-11-07 PST — streetwear refs 17 and 18:", 1),
    ("def main():", CMD_SETS, 1),
    ('''    u = sub.add_parser("bundle");''', '''    st_ = sub.add_parser("sets"); st_.add_argument("--variant", nargs="*", default=[]); st_.add_argument("--redo", action="store_true"); st_.add_argument("--dry-run", action="store_true")   # rev4c
    u = sub.add_parser("bundle");''', 1),
    ('''"bundle": cmd_bundle}''', '''"bundle": cmd_bundle, "sets": cmd_sets}''', 1),
 ]),
 A / "scribe.py": ("scribe-rev16-2026-11-08.py", [
    ("scribe-rev15-2026-11-07.py\n", "scribe-rev16-2026-11-08.py\n", 1),
    ("rev15 2026-11-07 PST — streetwear pairs", "rev16 2026-11-08 PST — a framed set (files.bundle kind set): the model is told it is one framed design plus its 5 illustrations.\nrev15 2026-11-07 PST — streetwear pairs", 1),
    ('''"RULE": ("This design comes as a back print''', '''"RULE": ''' + SET_RULE, 1),
 ]),
 A / "mockup.py": ("mockup-rev5-2026-11-08.py", [
    ("mockup-rev4-2026-11-08.py\n", "mockup-rev5-2026-11-08.py\n", 1),
    ("rev4 2026-11-08 PST: `views`", "rev5 2026-11-08 PST: a framed set's card and band say + 5 ILLUSTRATIONS and give the design's own sizes; `views` takes sets.\nrev4 2026-11-08 PST: `views`", 1),
    ('''    f["front_back"], f["two_inks"] = bool(files.get("chest_png")), bool(files.get("dark_png"))   # rev2''',
     '''    f["front_back"], f["two_inks"] = bool(files.get("chest_png")), bool(files.get("dark_png"))   # rev2
    if b.get("kind") == "set":                                          # rev5: one framed design + its illustrations: the design's own sizes, one extra pill
        f["extra"] = [f"+ {int(b['count']) - 1} ILLUSTRATIONS"]; f["count"] = 1''', 1),
    ('''+ (["FRONT + BACK"] if f.get("front_back") else []) + (["LIGHT + DARK"] if f.get("two_inks") else [])''',
     '''+ (["FRONT + BACK"] if f.get("front_back") else []) + (["LIGHT + DARK"] if f.get("two_inks") else []) + f.get("extra", [])''', 2),
    ('''    todo = [(d, v) for d, v in approved_with_files() if not (v["files"].get("bundle"))
            and (not args.variant''', '''    todo = [(d, v) for d, v in approved_with_files() if (not v["files"].get("bundle") or v["files"]["bundle"].get("kind") == "set")   # rev5: sets too
            and (not args.variant''', 1),
 ]),
 A / "herald.py": ("herald-rev26-2026-11-08.py", [
    ("herald-rev25-2026-11-07.py\n", "herald-rev26-2026-11-08.py\n", 1),
    ("rev25b 2026-11-08 PST —", "rev26 2026-11-08 PST — a framed set (files.bundle kind set): a new draft uploads the design's zip and PNG plus the set's zip; `update --set-live` may update an ACTIVE set\n  (only kind set, only when every photo on Etsy is HERALD's own): copy, price, section, photos, adds the set's zip, deletes nothing. `tools/patch_frame_sets.py`.\nrev25b 2026-11-08 PST —", 1),
    ('''            elif files.get("bundle"):                                             # rev17: a bundle is its zip file(s), nothing else''',
     '''            elif files.get("bundle") and files["bundle"].get("kind") != "set":    # rev17: a bundle is its zip file(s), nothing else; rev26: a set also ships the design''', 1),
    ('''            if L.get("digital", True) and files.get("print_png") and not files.get("bundle"):''',
     '''            if (files.get("bundle") or {}).get("kind") == "set":                  # rev26: the set's zip of illustrations, after the design's own zip
                uploads += [(OUT / z, Path(z).name) for z in files["bundle"]["zips"]]
            if L.get("digital", True) and files.get("print_png") and (not files.get("bundle") or files["bundle"].get("kind") == "set"):''', 1),
    ('''    apply = "--apply" in args
    variant = args[args.index("--variant") + 1] if "--variant" in args else None
    e = env_read(); shop_id''', '''    apply = "--apply" in args
    set_live = "--set-live" in args                                             # rev26
    variant = args[args.index("--variant") + 1] if "--variant" in args else None
    e = env_read(); shop_id''', 1),
    ('''            if cur.get("state") != "draft":
                if variant: print(f"  {lid}: state {cur.get('state')}, not a draft: HERALD only updates drafts")
                continue''', '''            is_set = ((L.get("files") or {}).get("bundle") or {}).get("kind") == "set"   # rev26
            if cur.get("state") != "draft" and not (set_live and is_set and cur.get("state") == "active"):
                if variant: print(f"  {lid}: state {cur.get('state')}, not a draft: HERALD only updates drafts (an active framed set needs --set-live)")
                continue''', 1),
    ('''            std = listing_images(files, p["variant_id"]) if files.get("card") else []''',
     '''            if cur.get("state") == "active" and {i["listing_image_id"] for i in imgs} != {i["listing_image_id"] for i in p.get("images") or []}:   # rev26
                n_held += 1; print(f"  {lid} {p['variant_id']}\\n    HELD: photos on this active listing are not all HERALD's own"); continue
            fl = c.get(f"/shops/{shop_id}/listings/{lid}/files"); fl.raise_for_status(); have_f = {x.get("filename") for x in fl.json().get("results", [])}   # rev26
            add_zips = [z for z in ((L.get("files") or {}).get("bundle") or {}).get("zips", []) if is_set and Path(z).name not in have_f]
            std = listing_images(files, p["variant_id"]) if files.get("card") else []''', 1),
    ('''            if not diff and not price_diff and not has_card:''', '''            if not diff and not price_diff and not has_card and not add_zips:''', 1),
    ('''            if not apply:
                n_ok += 1; continue
            p["before_update"] = {''', '''            if add_zips: print(f"    files: add {', '.join(Path(z).name for z in add_zips)} (keeps {sorted(have_f)})")
            if not apply:
                n_ok += 1; continue
            p["before_update"] = {"files": sorted(have_f), ''', 1),
    ('''            if shots:
                p["images"] = new_imgs; p["card_uploaded"] = True''', '''            for i, z in enumerate(add_zips):                                     # rev26: adds only; nothing is deleted
                res = upload_file(c, shop_id, lid, OUT / z, Path(z).name, len(have_f) + 1 + i)
                p.setdefault("files", []).append({"name": Path(z).name, "listing_file_id": res.get("listing_file_id"), "bytes": (OUT / z).stat().st_size})
            if shots:
                p["images"] = new_imgs; p["card_uploaded"] = True''', 1),
 ]),
}

todo = {}
for path, (marker, edits) in EDITS.items():
    src = path.read_text()
    if marker in src:
        print(f"{path.name}: already patched ({marker}); skipped"); continue
    out = src
    for old, new, want in edits:
        n = out.count(old)
        if n != want:
            sys.exit(f"{path.name}: anchor found {n} times, expected {want}:\n{old[:200]}")
        out = out.replace(old, new)
    todo[path] = (src, out)
for path, (src, out) in todo.items():
    if DRY:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{path.name}", f"b/{path.name}")); continue
    bak = ROOT / "out" / f"{path.name}.bak-{STAMP}-pre-frame-sets"
    shutil.copy2(path, bak); print(f"backup {bak}")
    try:
        path.write_text(out); py_compile.compile(str(path), doraise=True)
    except Exception as e:
        shutil.copy2(bak, path); sys.exit(f"{path.name} FAILED, restored from backup: {e}")
    print(f"{path.name}: patched; compiles")
