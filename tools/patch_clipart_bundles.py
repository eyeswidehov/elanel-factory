#!/usr/bin/env python3
# patch_clipart_bundles-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "bundles of the icons we create for the individual designs"; "Yes, build them"). TYPESET rev4h `clipart`; PRINTDECK, tagrules and titlerules know the new kind.
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; TS = datetime.now().strftime("%Y-%m-%d-%H%M%S")
Fs = {n: ROOT / "agents" / f"{n}.py" for n in ("typeset", "printdeck", "tagrules", "titlerules")}; S = {k: p.read_text() for k, p in Fs.items()}
if "def cmd_clipart" in S["typeset"]: print("already patched"); sys.exit(0)
CODE = r'''def clipart_groups(niche):
    """(theme -> [(name)]): the flat icons drawn for approved designs of a niche, by theme. Full-color illustrations stay out: one look per bundle."""
    specs = {}
    for f in sorted((ROOT / "out" / "typeset").glob("*/specs.json")):
        for s in json.loads(f.read_text()).get("designs", []): specs[s.get("variant_id")] = s
    groups = {}
    for d in json.loads((ROOT / "queue" / "03-designs.json").read_text())["designs"]:
        if d.get("niche") != niche: continue
        for v in d.get("variants", []):
            s = specs.get(v.get("variant_id"))
            if s and v.get("status") in ("approved", "hov_star") and s.get("theme"):
                for kind, _, name in needed([s]):
                    if kind == "icon": groups.setdefault(s["theme"], {})[slug(name)] = name
    return {k: sorted(v.values()) for k, v in groups.items()}


def clipart_piece(name):
    """The library icon as drawn, cut out; None if it is not a clean single object."""
    import studio
    f = ICON_DIR / f"{slug(name)}.png"
    if not f.exists() or not icon(name, PALETTES["gingerbread"]): return None
    return studio.trim(studio.remove_background(Image.open(f), tol=70), pad=4)


def cmd_clipart(args):
    """rev4h: clip art bundles of the icons drawn for the designs, one bundle per theme. Each is a BENCH card; nothing goes to Etsy from here."""
    log = logger(); queue, out = ROOT / "queue", ROOT / "out"; skip = {slug(x) for x in (args.skip or "").split(",") if x}
    concepts = json.loads((queue / "01-concepts.json").read_text())["queue"]
    c = next((x for x in concepts if x.get("keyword") == args.keyword and x.get("niche") == args.niche and x.get("status") in ("approved", "hov_star") and x.get("digital") is True), None)
    if not c: sys.exit(f"{args.keyword!r} is not an approved digital keyword of {args.niche}")
    groups = clipart_groups(args.niche); plan = {}
    for th, names in sorted(groups.items()):
        if args.theme and th != args.theme: continue
        ps = [(n, p) for n, p in ((n, clipart_piece(n)) for n in names if slug(n) not in skip) if p is not None]
        if len(ps) >= args.min: plan[th] = ps
        else: log(f"  {th}: {len(ps)} piece(s), under {args.min}: no bundle")
    if args.dry_run:
        th, rows = 200, sum((len(p) + 13) // 14 for p in plan.values()); sh = Image.new("RGB", (14 * th, rows * th + 40 * len(plan)), (250, 248, 243)); dr = ImageDraw.Draw(sh); y = 0
        f = ImageFont.truetype(str(FONT_DIR / "zillaslab/ZillaSlab-Medium.ttf"), 30)
        for t, ps in plan.items():
            dr.text((8, y + 2), f"{args.niche} / {t}: {len(ps)}", font=f, fill=(150, 40, 40)); y += 40
            for i, (n, p) in enumerate(ps):
                q = p.copy(); q.thumbnail((th - 12, th - 12)); sh.paste(q, (i % 14 * th + 6, y + i // 14 * th + 6), q)
            y += (len(ps) + 13) // 14 * th
        dest = out / "mockups" / "printed-test" / f"clipart-review-{args.niche}.jpg"; sh.save(dest, quality=86); log(f"  review sheet: {dest}")
        for t, ps in plan.items(): log(f"  {t}: {len(ps)} pieces")
        return
    fp = queue / "04-files.json"; files = json.loads(fp.read_text()) if fp.exists() else {"generated": None, "files": []}
    w = DesignsWriter(queue / "03-designs.json"); new_files = []; cid = c["concept_id"]; old = {v.get("variant_id") for d in json.loads((queue / "03-designs.json").read_text())["designs"] for v in d.get("variants", [])}
    pretty = args.niche.replace("-", " ").title()
    for th, ps in plan.items():
        n = len(ps); label = th.title() if args.niche in th else f"{pretty} {th.title()}"; bid = f"{slug(args.niche)}-{slug(th)}-{n}-clipart-{datetime.now():%Y-%m-%d}"; vid = f"{cid}-typeset-clipart-{bid}"
        if vid in old: log(f"  {th}: already made today"); continue
        ddir, fdir = out / "designs" / cid, out / "files" / cid / vid; pdir = fdir / "pieces"; pdir.mkdir(parents=True, exist_ok=True); ddir.mkdir(parents=True, exist_ok=True)
        pieces, previews = [], []
        for i, (name, p) in enumerate(ps, 1):
            q = pdir / f"{i:02d}-{slug(name)}.png"; p.save(q, dpi=(300, 300)); pieces.append(q)
            white = Image.new("RGB", (2000, 2000), "white"); s_ = min(1700 / p.width, 1700 / p.height); b = p.resize((round(p.width * s_), round(p.height * s_)), Image.LANCZOS); white.paste(b, ((2000 - b.width) // 2, (2000 - b.height) // 2), b)
            pj = pdir / f"{i:02d}-{slug(name)}-preview.jpg"; white.save(pj, quality=90); previews.append(pj)
        zname = f"{slug(args.niche)}-{slug(th)}-clip-art-{n}-png"; z = fdir / f"{zname}.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for q in pieces: zf.write(q, f"{zname}/{q.name}")
        if z.stat().st_size > 20 * 1024 * 1024: log(f"  {th}: HELD, zip over Etsy's 20 MB"); continue
        S_, band = 3000, 560; col = PALETTES["classic"] if args.niche == "christmas" else PALETTES["gingerbread"]; canvas = Image.new("RGBA", (S_, S_), (0, 0, 0, 0)); dr = ImageDraw.Draw(canvas)
        dr.rectangle((0, 0, S_, band), fill=(*rgb(col["pop"]), 255)); head = f"{n} {label.upper()} CLIP ART"; size_ = 250
        while size_ > 90 and dr.textlength(head, font=ImageFont.truetype(str(FONT_DIR / "alfaslabone/AlfaSlabOne-Regular.ttf"), size_)) > S_ - 240: size_ -= 10
        f1 = ImageFont.truetype(str(FONT_DIR / "alfaslabone/AlfaSlabOne-Regular.ttf"), size_); f2 = ImageFont.truetype(str(FONT_DIR / "zillaslab/ZillaSlab-Medium.ttf"), 110)
        dr.text((S_ / 2, 215), head, font=f1, fill=(*rgb(col["paper"]), 255), anchor="mm"); dr.text((S_ / 2, 430), "PNG  ·  TRANSPARENT  ·  BUNDLE", font=f2, fill=(*rgb(col["paper"]), 255), anchor="mm")
        cols = math.ceil(math.sqrt(n)); rows = math.ceil(n / cols); cw, ch = (S_ - 80) / cols, (S_ - band - 80) / rows
        for i, (_, p) in enumerate(ps):
            q = p.copy(); q.thumbnail((int(cw - 50), int(ch - 50)), Image.LANCZOS); canvas.alpha_composite(q, (int(40 + (i % cols) * cw + (cw - q.width) / 2), int(band + 40 + (i // cols) * ch + (ch - q.height) / 2)))
        canvas.save(fdir / "bundle-3000.png", dpi=(300, 300)); white = Image.new("RGB", (S_, S_), "white"); white.paste(canvas, mask=canvas.split()[3]); white.thumbnail((1400, 1400)); white.save(fdir / "preview.jpg", quality=90)
        card = ddir / f"typeset-clipart-{bid}.jpg"; shutil.copy2(fdir / "preview.jpg", card); rel = lambda q: str(q.relative_to(out)); now = datetime.now().isoformat(timespec="seconds")
        mw = max(p.width for _, p in ps); mh = max(p.height for _, p in ps)
        vfiles = {"bundle": {"kind": "clipart", "count": n, "zips": [rel(z)], "members": [f"clipart:{slug(a)}" for a, _ in ps], "pieces": [rel(q) for q in pieces], "svg": False, "cut": False,
                             "lines": [f"1 ZIP file with {n} separate clip art PNG files", f"Every piece on a transparent background, up to {mw} x {mh} px (about {mw / 300:.1f} x {mh / 300:.1f} in at 300 DPI)"],
                             "formats": ["PNG transparent background, 300 DPI"], "previews": [rel(q) for q in previews][:8]},
                  "print_png": rel(fdir / "bundle-3000.png"), "print_px": S_, "preview": rel(fdir / "preview.jpg")}
        names = [a for a, _ in ps]
        variant = {"variant_id": vid, "name": "typeset-bundle", "style": f"clip art bundle of {n} icons", "style_id": "typeset_clipart", "text_source": "typeset", "text": f"{label} Clip Art bundle, {n} designs", "lines": names, "finish": "typeset",
                   "brief_prompt": f"A bundle of {n} separate {pretty.lower()} {th} clip art pictures: " + ", ".join(names) + ". Pictures only, no words.", "aspect": "square", "width": S_, "height": S_, "file": str(card.relative_to(out)), "rendered_at": now,
                   "status": "pending_lens", "made_by": "typeset", "typeset": {"bundle": True, "group": f"clipart {th}", "template": "bundle", "palette": "", "theme": th}, "lens": {"score": 100, "gates": {"text": "pass", "print": "pass"}, "flags": [], "ocr": [], "by": "typeset: clip art from the icon library", "checked_at": now}, "files": vfiles}
        w.append(cid, variant, meta={"keyword": c["keyword"], "niche": c.get("niche", args.niche), "digital": c.get("digital")})
        new_files.append({**vfiles, "finish": "typeset", "status": "ready", "made_at": now, "made_by": "typeset", "concept_id": cid, "variant_id": vid, "keyword": c["keyword"], "niche": c.get("niche", args.niche), "digital": c.get("digital")})
        log(f"  {th}: {n} pieces, zip {z.stat().st_size / 1048576:.1f} MB")
    if new_files:
        st = w.flush(); files["files"] += new_files; files["generated"] = datetime.now().isoformat(timespec="minutes"); write_json_atomic(fp, files); log(f"  {st['appended']} card(s) added")
    log(f"done: {len(new_files)} ready, 0 failed -> BENCH /designs")


def cmd_sets(args):
'''
P = {"typeset": [('typeset-rev4g-2026-11-09.py\n', 'typeset-rev4h-2026-11-09.py\n'), ('def cmd_sets(args):\n', CODE),
   ('    {"brief": cmd_brief, "icons": cmd_icons, "build": cmd_build, "check": cmd_check, "cut": cmd_cut, "queue": cmd_queue, "bundle": cmd_bundle, "sets": cmd_sets}[args.cmd](args)',
    '    {"brief": cmd_brief, "icons": cmd_icons, "build": cmd_build, "check": cmd_check, "cut": cmd_cut, "queue": cmd_queue, "bundle": cmd_bundle, "sets": cmd_sets, "clipart": cmd_clipart}[args.cmd](args)'),
   ('    u = sub.add_parser("bundle");', '    ca = sub.add_parser("clipart"); ca.add_argument("--niche", required=True); ca.add_argument("--keyword", required=True, help="an approved digital keyword of the niche"); ca.add_argument("--theme", default=""); ca.add_argument("--min", type=int, default=6); ca.add_argument("--skip", default="", help="icons to leave out, comma separated"); ca.add_argument("--dry-run", action="store_true")\n    u = sub.add_parser("bundle");')],
 "printdeck": [('printdeck-rev1-2026-11-09.py\n', 'printdeck-rev2-2026-11-09.py\n'),
   ('    f = v["files"]; b = f["bundle"]\n    if b.get("kind") == "set":\n', '    f = v["files"]; b = f["bundle"]\n    if b.get("kind") == "clipart":                                            # rev2: separate pictures, no design\n        pool = [{"path": OUT / p, "kind": "illustration", "im": art(OUT / p, 1100)} for p in b["pieces"]]\n        return pool, None, f"{b[\'count\']} clip art pieces", False\n    if b.get("kind") == "set":\n')],
 "tagrules": [('    kind = "set" if b.get("kind") == "set" else "bundle" if b else "pair" if f.get("dark_png") else "single"\n', '    kind = "set" if b.get("kind") == "set" else "clipart" if b.get("kind") == "clipart" else "bundle" if b else "pair" if f.get("dark_png") else "single"\n'),
   ('    elif kind == "set":\n        o += [first_fit(f"{N} png bundle", f"{N} bundle"), first_fit(f"{N} clipart", "holiday clipart")]\n', '    elif kind == "set":\n        o += [first_fit(f"{N} png bundle", f"{N} bundle"), first_fit(f"{N} clipart", "holiday clipart")]\n    elif kind == "clipart":\n        o += [first_fit(f"{N} clipart", "holiday clipart"), first_fit(f"{N} clip art", "clip art"), first_fit(f"{N} clipart bundle", f"{N} png bundle"), first_fit(f"{N} png bundle", f"{N} bundle")]\n'),
   ('    if kind not in ("bundle",): o.append(first_fit', '    if kind not in ("bundle", "clipart"): o.append(first_fit'),
   ('KIND_WORDS = {"bundle": "a bundle of several designs",', 'KIND_WORDS = {"clipart": "a bundle of separate clip art pictures, no words", "bundle": "a bundle of several designs",'),
   ('phrase_tag(v) if kind != "bundle" else None', 'phrase_tag(v) if kind not in ("bundle", "clipart") else None'),
   ('        if kind == "bundle": spec = []', '        if kind in ("bundle", "clipart"): spec = []')],
 "titlerules": [('        if kind == "bundle" and m: return', '        if kind in ("bundle", "clipart") and m: return'), ('        if kind != "bundle": return f"{ph} {fmt}"', '        if kind not in ("bundle", "clipart"): return f"{ph} {fmt}"'),
   ('if cut else ("Print Files for DTF and Sublimation" if kind == "bundle" else', 'if cut else ("Print Files for DTF and Sublimation" if kind in ("bundle", "clipart") else')],
}
for k, L in P.items():
    for a, _ in L:
        if S[k].count(a) != 1: sys.exit(f"{k}: anchor found {S[k].count(a)} times, nothing changed: {a[:70]!r}")
for k, p in Fs.items(): shutil.copy2(p, ROOT / "out" / f"{p.name}.bak-{TS}-patch-clipart")
for k, L in P.items():
    for a, b in L: S[k] = S[k].replace(a, b, 1)
for p, k in ((Fs[k], k) for k in Fs): p.write_text(S[k])
try:
    for p in Fs.values(): py_compile.compile(str(p), doraise=True)
except py_compile.PyCompileError as e:
    for k, p in Fs.items(): shutil.copy2(ROOT / "out" / f"{p.name}.bak-{TS}-patch-clipart", p)
    sys.exit(f"compile failed, restored: {e}")
print("patched")
