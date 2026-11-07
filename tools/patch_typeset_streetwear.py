#!/usr/bin/env python3
# patch_typeset_streetwear.py rev1 - 2026-11-07 01:10 PST
# TYPESET rev4 (Hov 2026-11-07: streetwear from refs 10, 12, 17, 18; faith and street words; both inks; front + back as one product):
#   - a POOLS word file (seeds/typeset/streetwear.txt: [statement|subline|micro: lane]) is composed by code, no text model (`brief_pools`)
#   - fonts: anton (heavy condensed), marker (Permanent Marker), brush (Kaushan Script), metal (Metal Mania); all OFL/Apache, licenses in fonts/
#   - color sets street_black / street_white and faith_blue / faith_blue_dark; INK_PAIRS: each light-shirt set's dark-shirt twin
#   - layout steps `rows` (stacked rows, one size or each filling the width) and `paragraph` (a wrapped small block); `text` takes `left`
#     (left-aligned) and `rotate` (a scrawled word at an angle)
#   - a layout may say `trim: true` (the SVG is cut to its drawing, so a left-aligned block sits in the middle of the file), `cut: false`
#     (no cut files), `chest_steps` + `chest_height` (the front chest print), `palettes` (a list, or {lane: palette}), `max_rows`, `no_overwrite`
#   - build: the dark-shirt version (<stem>-dark), the chest print (<stem>-chest, 1200 px = 4 in at 300 dpi) and its dark twin; the preview is a
#     two-panel card (light shirt | dark shirt, front and back); queue copies those files onto the card
#   - listing_rules rev2: R10 holds a design whose dark-shirt or chest files HERALD does not ship yet
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diffs and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
TYPESET = ROOT / "agents" / "typeset.py"; RULES = ROOT / "agents" / "listing_rules.py"

T = [
    ("typeset-rev3-2026-11-06.py\n", "typeset-rev4-2026-11-07.py\n"),
    ("rev3c 2026-11-06 PST — ready for a second niche:",
     "rev4 2026-11-07 PST — streetwear (Hov's refs 10, 12, 17, 18): a POOLS word file ([statement|subline|micro: lane]) is composed by code with\n"
     "  no text model; fonts anton, marker, brush, metal; color sets street_* and faith_* with dark-shirt twins (INK_PAIRS); layout steps `rows`\n"
     "  and `paragraph`, `text` with `left` and `rotate`; layout flags trim, cut, chest_steps, palettes, max_rows, no_overwrite. Build writes the\n"
     "  dark-shirt version and the front chest print beside the back print; the preview card shows both shirts.\n"
     "rev3c 2026-11-06 PST — ready for a second niche:"),
    ('''    "slabx":  ("rokkitt/Rokkitt-VF.ttf", 800),
}
''', '''    "slabx":  ("rokkitt/Rokkitt-VF.ttf", 800),
    "anton":  ("anton/Anton-Regular.ttf", None),                       # rev4: streetwear (heavy condensed capitals)
    "marker": ("permanentmarker/PermanentMarker-Regular.ttf", None),   # rev4: the scrawled red word
    "brush":  ("kaushanscript/KaushanScript-Regular.ttf", None),       # rev4: the script laid over block letters
    "metal":  ("metalmania/MetalMania-Regular.ttf", None),             # rev4: the gothic title (ref 17)
}
'''),
    ('''    "turquoise":   {"ink": "#3B2A1A", "pop": "#2A8C86", "paper": "#FFF6E8"},   # western: dark leather brown and turquoise on cream
}
''', '''    "turquoise":   {"ink": "#3B2A1A", "pop": "#2A8C86", "paper": "#FFF6E8"},   # western: dark leather brown and turquoise on cream
    "street_black":    {"ink": "#151515", "pop": "#C8232B", "paper": "#F2EDE3"},   # rev4 streetwear, for light shirts: black and red
    "street_white":    {"ink": "#F2EDE3", "pop": "#E53A30", "paper": "#151515"},   # its dark-shirt twin: cream and a brighter red
    "faith_blue":      {"ink": "#4E86C8", "pop": "#E05A7E", "paper": "#FFF6EE"},   # rev4 ref 12: sky blue block letters, pink script
    "faith_blue_dark": {"ink": "#8DBBF0", "pop": "#F47E9E", "paper": "#141414"},   # its dark-shirt twin: lighter, so it reads on black
}
INK_PAIRS = {"street_black": "street_white", "faith_blue": "faith_blue_dark"}   # rev4: a light-shirt color set -> its dark-shirt twin
'''),
    ('''            x = E(st.get("cx", "cx")); y = E(st["y"]) if "y" in st else E(st["top"]) + f.cap * size
            w = f.width(t, size, sp, sx); fill = color(st["fill"])
''', '''            y = E(st["y"]) if "y" in st else E(st["top"]) + f.cap * size
            w = f.width(t, size, sp, sx); fill = color(st["fill"])
            x = E(st["left"]) + w / 2 if "left" in st else E(st.get("cx", "cx"))   # rev4: `left` sets the line left-aligned
'''),
    ('''            p.append(f.line(t, x, y, size, fill, sp, sx, over=bool(st.get("over"))))
''', '''            line_ = f.line(t, x, y, size, fill, sp, sx, over=bool(st.get("over")))
            p.append(f'<g transform="rotate({st["rotate"]} {x:.1f} {y:.1f})">{line_}</g>' if st.get("rotate") else line_)   # rev4: a scrawled word at an angle
'''),
    ('''            expose(st.get("id"), y=y, size=size, w=w, cap=f.cap * size, top=y - f.cap * size)
''', '''            expose(st.get("id"), y=y, size=size, w=w, cap=f.cap * size, top=y - f.cap * size, left=x - w / 2, right=x + w / 2)
'''),
    ('''        elif k == "arc":
            f = face(st["face"]); t = words_of(d, st); sp = st.get("spacing", 0.0)
''', '''        elif k == "rows":                                                # rev4: stacked rows in one face (streetwear statements)
            f = face(st["face"]); sp, sx = st.get("spacing", 0.0), st.get("sx", 1.0)
            rows = [{"upper": r.upper(), "caps": caps(r)}.get(st.get("case"), r) for r in d[st.get("text", "lines")]]
            mw = E(st["max_w"])
            if st.get("mode") == "fill":                                 # every row as wide as the block: a justified stack
                sizes = [min(f.fit(r, mw, 100000, sp, sx), E(st["max_size"])) for r in rows]
            else:                                                        # one size for every row, set by the widest
                s = min(f.fit(r, mw, E(st["size"]), sp, sx) for r in rows); sizes = [s] * len(rows)
            top = E(st["top"]); y = top; ws = []
            for i, (r, s) in enumerate(zip(rows, sizes)):
                y += f.cap * s if i == 0 else f.cap * s + st.get("gap", 0.1) * sizes[i - 1]
                w = f.width(r, s, sp, sx); ws.append(w)
                x = E(st["left"]) + w / 2 if st.get("align") == "left" else E(st.get("cx", "cx"))
                p.append(f.line(r, x, y, s, color(st["fill"]), sp, sx))
            left = E(st["left"]) if st.get("align") == "left" else E(st.get("cx", "cx")) - max(ws) / 2
            expose(st.get("id"), top=top, bottom=y, size=sizes[0], last=sizes[-1], w=max(ws), left=left, right=left + max(ws), rows=len(rows))
        elif k == "paragraph":                                           # rev4: a small wrapped block of text
            f = face(st["face"]); t = words_of(d, st); size = E(st["size"]); width = E(st["width"]); sp = st.get("spacing", 0.0)
            lines_, cur = [], ""
            for wd in t.split():
                trial = (cur + " " + wd).strip()
                if cur and f.width(trial, size, sp) > width: lines_.append(cur); cur = wd
                else: cur = trial
            if cur: lines_.append(cur)
            top = E(st["top"]); y = top
            for i, ln in enumerate(lines_):
                y = top + f.cap * size + i * size * st.get("leading", 1.4)
                w = f.width(ln, size, sp)
                x = E(st["left"]) + w / 2 if "left" in st else E(st.get("cx", "cx"))
                p.append(f.line(ln, x, y, size, color(st["fill"]), sp))
            expose(st.get("id"), top=top, bottom=y, lines=len(lines_), size=size)
        elif k == "arc":
            f = face(st["face"]); t = words_of(d, st); sp = st.get("spacing", 0.0)
'''),
    ('''STEP_KINDS = ("set", "text", "text_rows", "arc", "arc_dots", "icon", "art", "icon_row", "garland", "snowflakes", "stars_beside", "rules_beside", "border", "lights")''',
     '''STEP_KINDS = ("set", "text", "text_rows", "arc", "arc_dots", "icon", "art", "icon_row", "garland", "snowflakes", "stars_beside", "rules_beside", "border", "lights",
              "rows", "paragraph")                                       # rev4'''),
    ('''    if lay.get("words") not in ("parts", "lines"): errs.append(f"words must be parts or lines, not {lay.get('words')!r}")''',
     '''    if lay.get("words") not in ("parts", "lines", "pools"): errs.append(f"words must be parts, lines or pools, not {lay.get('words')!r}")'''),
    ('''        elif st["kind"] in ("text", "text_rows", "arc") and st.get("face") not in FACES: errs.append(f"step {i + 1}: unknown face {st.get('face')!r}")''',
     '''        elif st["kind"] in ("text", "text_rows", "arc", "rows", "paragraph") and st.get("face") not in FACES: errs.append(f"step {i + 1}: unknown face {st.get('face')!r}")'''),
    ('''                  "main": "Sample Design", "hero_icon": "star",''',
     '''                  "overwrite": "Sample", "subline": "A sample subline", "micro": "Sample small text that runs on for a line or two, to test the wrapping.", "script": "Sample Design",   # rev4
                  "main": "Sample Design", "hero_icon": "star",'''),
    ('''            global _cur; _cur = sample; draw(lay, sample, PALETTES["gingerbread"])
''', '''            global _cur; _cur = sample; draw(lay, sample, PALETTES["gingerbread"])
            if lay.get("chest_steps"): draw(chest_layout(lay), sample, PALETTES["gingerbread"])   # rev4
'''),
    ('''def assemble(d, cut=False) -> str:
    import zlib
    global _cut, _cur
    _cut, _cur = cut, d
    try:
        old = d.get("finish") == "worn" and not cut
        body, h = draw(LAYOUTS[d["template"]], d, aged(PALETTES[d["palette"]]) if old else PALETTES[d["palette"]])   # rev3
    finally:
        _cut, _cur = False, None
    if old:                            # a worn print is for printing; a cut file stays clean
        body = worn(W, h, zlib.crc32(d["main"].encode())) + f'\\n<g mask="url(#worn)">\\n{body}\\n</g>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h:.0f}" viewBox="0 0 {W} {h:.0f}">\\n{body}\\n</svg>'
''', '''def chest_layout(lay):
    """rev4: the layout's front chest print: its chest_steps and chest_height in place of the back print's."""
    return {**lay, "steps": lay["chest_steps"], "height": lay["chest_height"]}


def trim_svg(svg, pad=0.04):
    """rev4: the SVG's viewBox cut to what is drawn plus a margin, so a left-aligned block sits in the middle of the file."""
    import numpy as np, resvg_py
    from PIL import Image
    m = re.match(r'<svg[^>]*viewBox="0 0 ([\\d.]+) ([\\d.]+)"[^>]*>', svg); w = float(m.group(1)); k = 900 / w
    a = np.asarray(Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=svg, width=900, skip_system_fonts=True))).convert("RGBA"))[..., 3]
    ys, xs = np.where(a > 8)
    if not len(xs): return svg
    x0, x1, y0, y1 = xs.min() / k, (xs.max() + 1) / k, ys.min() / k, (ys.max() + 1) / k
    p = pad * max(x1 - x0, y1 - y0); x0, y0, x1, y1 = x0 - p, y0 - p, x1 + p, y1 + p
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{x1 - x0:.0f}" height="{y1 - y0:.0f}" viewBox="{x0:.1f} {y0:.1f} {x1 - x0:.1f} {y1 - y0:.1f}">'
            + svg[m.end():])


def assemble(d, cut=False, dark=False, chest=False) -> str:
    """The design as an SVG. rev4: dark draws it in the design's dark-shirt color set (palette_dark); chest draws its front chest print."""
    import zlib
    global _cut, _cur
    _cut, _cur = cut, d
    lay = LAYOUTS[d["template"]]
    try:
        old = d.get("finish") == "worn" and not cut
        pal = PALETTES[d.get("palette_dark") or d["palette"]] if dark else PALETTES[d["palette"]]
        body, h = draw(chest_layout(lay) if chest else lay, d, aged(pal) if old else pal)   # rev3; rev4: dark, chest
    finally:
        _cut, _cur = False, None
    if old:                            # a worn print is for printing; a cut file stays clean
        body = worn(W, h, zlib.crc32(d["main"].encode())) + f'\\n<g mask="url(#worn)">\\n{body}\\n</g>'
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h:.0f}" viewBox="0 0 {W} {h:.0f}">\\n{body}\\n</svg>'
    return trim_svg(svg) if lay.get("trim") and not cut else svg      # rev4
'''),
    ('''def stacks(niche):''', '''def pools(niche):
    """rev4: a POOLS word file (streetwear): {"statement": {lane: [(overwrite, [rows])]}, "subline": {lane: [...]}, "micro": {lane: [...]}}.
    A statement line is "overwrite | row / row / row" or "row / row"."""
    f = ROOT / "seeds" / "typeset" / f"{niche}.txt"; out = {"statement": {}, "subline": {}, "micro": {}}; cur = kind = None
    if f.exists():
        for l in f.read_text().splitlines():
            l = l.strip()
            m = re.fullmatch(r"\\[\\s*(statement|subline|micro)\\s*:\\s*([\\w \\-]+?)\\s*\\]", l, re.I)
            if m: kind = m.group(1).lower(); cur = out[kind].setdefault(m.group(2).lower(), []); continue
            if l.startswith("["): cur = None; continue
            if cur is None or not l or l.startswith("#"): continue
            if kind == "statement":
                ow, _, rest = l.partition(" | ") if " | " in l else ("", "", l)
                cur.append((ow.strip(), [r.strip() for r in rest.split(" / ") if r.strip()]))
            else: cur.append(l)
    return out


def is_pools(niche): return bool(pools(niche)["statement"])          # rev4


def stacks(niche):'''),
    ('''def cmd_brief(args):''', '''def brief_pools(args, log):
    """rev4: a pools niche (streetwear) is composed by code, no text model: every word comes verbatim from the word file. The layouts with
    `words: pools` take turns, the lanes take turns, a statement is never made twice in one layout (this batch or an earlier one), and the
    subline and small text are drawn at random from the statement's lane."""
    import random
    P = pools(args.niche); rnd = random.Random(time.time_ns()); key = lambda s: " ".join(s.lower().split())
    lanes = sorted(P["statement"])
    if args.themes: lanes = [l for l in lanes if l in {t.strip().lower() for t in args.themes.split(",")}]
    tnames = [args.layout] if args.layout else [t for t, l in LAYOUTS.items() if l.get("words") == "pools"]
    if not lanes or not tnames: sys.exit(f"nothing to compose: lanes {lanes}, pools layouts {tnames}")
    made = {}
    for f in OUT.glob("*/specs.json"):
        for d in json.loads(f.read_text())["designs"]:
            if (f.parent / f"{d['n']:02d}-{slug(d['main'])}.svg").exists(): made.setdefault(d["template"], set()).add(key(d["main"]))
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] TYPESET brief (pools, no text model): {args.n} design(s), niche {args.niche}, layouts {tnames}, "
        + ", ".join(f"{l} {len(P['statement'].get(l, []))} statements" for l in lanes))
    specs, used = [], set()
    for i in range(args.n):
        t = tnames[i % len(tnames)]; lay = LAYOUTS[t]; lane = lanes[(i // len(tnames)) % len(lanes)]
        free = [(ow, rows) for ow, rows in P["statement"].get(lane, [])
                if len(rows) <= lay.get("max_rows", 4) and not (ow and lay.get("no_overwrite")) and key(" ".join([ow, *rows])) not in made.get(t, set()) | used]
        if not free: log(f"    {i + 1:2} {t}: no {lane} statement left that this layout can set"); continue
        ow, rows = rnd.choice(free); main = " ".join([ow, *rows]).strip(); used.add(key(main))
        pals = lay.get("palettes") or ["street_black"]
        if args.palette: pal = args.palette
        elif isinstance(pals, dict): pal = pals.get(lane) or next(iter(pals.values()))
        else: pal = pals[(i // len(tnames)) % len(pals)]
        d = {"n": i + 1, "template": t, "palette": pal, "palette_dark": INK_PAIRS.get(pal, pal), "factory": "elanel-etsy", "niche": args.niche, "theme": lane,
             "main": main, "lines": rows, "overwrite": ow, "script": " ".join(r.rstrip(".") for r in rows),
             "subline": rnd.choice(P["subline"].get(lane) or [""]), "micro": rnd.choice(P["micro"].get(lane) or [""]),
             "hero_icon": "", "side_icon": "", "small_icons": []}
        specs.append(d)
        log(f"    {d['n']:2} {t:9} {pal:13} {main!r}  [{lane}]" + (f"  overwrite={ow!r}" if ow else "") + f"  subline={d['subline']!r}")
    day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}"
    for suffix in "bcdefgh":
        if not (day / "specs.json").exists(): break
        day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}{suffix}"
    day.mkdir(parents=True, exist_ok=True)
    (day / "specs.json").write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "designs": specs}, indent=1))
    log(f"done: {len(specs)} ready, {args.n - len(specs)} failed -> {day / 'specs.json'}")


def cmd_brief(args):'''),
    ('''    log = logger()
    if not forge.llama_up():
        sys.exit(f"llama-server not reachable at {forge.LLM_BASE_URL}. Start it: systemctl --user start llama-server")
    bank = phrases(args.niche)''', '''    log = logger()
    if is_pools(args.niche): return brief_pools(args, log)              # rev4: streetwear is composed by code; no text model
    if not forge.llama_up():
        sys.exit(f"llama-server not reachable at {forge.LLM_BASE_URL}. Start it: systemctl --user start llama-server")
    bank = phrases(args.niche)'''),
    ('''    """Read-only: does every line of the niche's words fit its slot, and does every font have its letters?"""
''', '''    """Read-only: does every line of the niche's words fit its slot, and does every font have its letters?"""
    if is_pools(args.niche):                                             # rev4: a pools word file (streetwear)
        P = pools(args.niche); bad = 0
        for f in sorted(LAYOUT_DIR.glob("*.yaml")):
            for e in layout_errs(LAYOUTS.get(f.stem, {})): bad += 1; print(f"  PROBLEM  layouts/{f.name}: {e}")
        need = {"statement": ("anton", "marker", "brush"), "subline": ("marker",), "micro": ("sans",)}
        for kind, roles in need.items():
            for lane, items in P[kind].items():
                for it in items:
                    text = " ".join([it[0], *it[1]]) if kind == "statement" else it
                    miss = sorted({ch for r in roles for t_ in (text, text.upper()) for ch in t_ if ch != " " and ord(ch) not in face(r).tt.getBestCmap()})
                    if miss: bad += 1; print(f"  PROBLEM  [{kind}: {lane}] {text!r}: no letter for {miss}")
        print(f"{args.niche} (pools): " + "; ".join(f"{k} " + ", ".join(f"{l} {len(v)}" for l, v in P[k].items()) for k in P))
        print("check passed" if not bad else f"{bad} problem line(s)"); sys.exit(1 if bad else 0)
'''),
    ('''def cmd_build(args):''', '''CHEST_PX = 1200                                                       # rev4: the front chest print, 4 in at 300 dpi
LIGHT_SHIRT, DARK_SHIRT = (232, 225, 212), (28, 28, 30)


def build_extras(d, day, stem, resvg_py):
    """rev4: the dark-shirt version (palette_dark) and the front chest print of a design, SVG + PNG beside the back print. {name: RGBA image}."""
    from PIL import Image
    jobs = []
    two = bool(d.get("palette_dark")) and d["palette_dark"] != d["palette"]
    if two: jobs.append(("dark", {"dark": True}, W))
    if LAYOUTS[d["template"]].get("chest_steps"):
        jobs.append(("chest", {"chest": True}, CHEST_PX))
        if two: jobs.append(("chest-dark", {"chest": True, "dark": True}, CHEST_PX))
    out = {}
    for name, kw, px in jobs:
        svg = assemble(d, **kw); (day / f"{stem}-{name}.svg").write_text(svg)
        png = resvg_py.svg_to_bytes(svg_string=svg, width=px, skip_system_fonts=True); (day / f"{stem}-{name}.png").write_bytes(png)
        out[name] = Image.open(io.BytesIO(png)).convert("RGBA")
    return out


def pair_preview(back, extra):
    """rev4: the BENCH card for a two-ink, front-and-back design: the light-shirt version on a light swatch and the dark-shirt version on a
    dark one, the chest print in the corner of each."""
    from PIL import Image, ImageDraw, ImageFont
    P = 1000; H = int(P * 1.12)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
    panels = [("FOR LIGHT SHIRTS", back, extra.get("chest"), LIGHT_SHIRT)] + ([("FOR DARK SHIRTS", extra["dark"], extra.get("chest-dark"), DARK_SHIRT)] if "dark" in extra else [])
    card = Image.new("RGB", (P * len(panels), H), "white")
    for i, (label, b, c, sw) in enumerate(panels):
        pnl = Image.new("RGB", (P, H), sw); dr = ImageDraw.Draw(pnl); grey = (115, 108, 98) if sw == LIGHT_SHIRT else (165, 165, 168)
        bb = b.copy(); bb.thumbnail((int(P * 0.80), int(P * 0.70)))
        pnl.paste(bb, ((P - bb.width) // 2, int(P * 0.33) + (int(P * 0.70) - bb.height) // 2), bb)
        dr.text((int(P * 0.06), int(P * 0.30)), "BACK", fill=grey, font=font)
        if c is not None:
            cc = c.copy(); cc.thumbnail((int(P * 0.22), int(P * 0.17))); pnl.paste(cc, (int(P * 0.06), int(P * 0.09)), cc)
            dr.text((int(P * 0.06), int(P * 0.04)), "FRONT", fill=grey, font=font)
        dr.text((P - int(P * 0.06) - dr.textlength(label, font=font), int(P * 0.04)), label, fill=grey, font=font)
        card.paste(pnl, (i * P, 0))
    return card


def cmd_build(args):'''),
    ('''            im = Image.open(io.BytesIO(png)).convert("RGBA")
            bg = Image.new("RGB", im.size, "white"); bg.paste(im, mask=im.split()[3]); bg.thumbnail((1400, 1400))
            bg.save(day / f"{stem}-preview.jpg", quality=90)
''', '''            im = Image.open(io.BytesIO(png)).convert("RGBA")
            extra = build_extras(d, day, stem, resvg_py) if (d.get("palette_dark") or LAYOUTS[d["template"]].get("chest_steps")) else {}   # rev4
            if extra:
                bg = pair_preview(im, extra)
            else:
                bg = Image.new("RGB", im.size, "white"); bg.paste(im, mask=im.split()[3]); bg.thumbnail((1400, 1400))
            bg.save(day / f"{stem}-preview.jpg", quality=90)
'''),
    ('''        if is_art(d["template"]) or d.get("art_style"):
            log(f"  {stem}  skipped: this design has full-color pictures, which can't be cut"); continue
''', '''        if is_art(d["template"]) or d.get("art_style"):
            log(f"  {stem}  skipped: this design has full-color pictures, which can't be cut"); continue
        if LAYOUTS[d["template"]].get("cut") is False:                   # rev4
            log(f"  {stem}  skipped: the {d['template']} layout makes no cut files"); continue
'''),
    ('''                      "cut_svg": ("-cut", ".svg", "design-cut.svg"), "cut_1color_svg": ("-cut-1color", ".svg", "design-cut-1color.svg")}''',
     '''                      "cut_svg": ("-cut", ".svg", "design-cut.svg"), "cut_1color_svg": ("-cut-1color", ".svg", "design-cut-1color.svg"),
                      "dark_svg": ("-dark", ".svg", "design-dark.svg"), "dark_png": ("-dark", ".png", "design-dark-3600.png"),                  # rev4
                      "chest_svg": ("-chest", ".svg", "design-chest.svg"), "chest_png": ("-chest", ".png", "design-chest-1200.png"),
                      "chest_dark_svg": ("-chest-dark", ".svg", "design-chest-dark.svg"), "chest_dark_png": ("-chest-dark", ".png", "design-chest-dark-1200.png")}'''),
    ('''                       "brief_prompt": f'The words "{d["main"]}" set as {STYLE_NAMES[d["template"]]}{small}, with {d.get("theme") or d["niche"]} pictures: '
                                       + ", ".join(dict.fromkeys(n for k, pl, n in needed([d]))) + ".",''',
     '''                       "brief_prompt": f'The words "{d["main"]}" set as {STYLE_NAMES[d["template"]]}{small}'
                                       + (f', with {d.get("theme") or d["niche"]} pictures: ' + ", ".join(pics) + "." if (pics := list(dict.fromkeys(n for k, pl, n in needed([d])))) else "."),   # rev4: no pictures, no list'''),
    ('''"typeset": {"batch": day.name, "n": d["n"], "template": d["template"], "palette": d["palette"], "theme": d.get("theme", ""), "keyword_matched_on": own},''',
     '''"typeset": {"batch": day.name, "n": d["n"], "template": d["template"], "palette": d["palette"], **({"palette_dark": d["palette_dark"]} if d.get("palette_dark") else {}), "theme": d.get("theme", ""), "keyword_matched_on": own},'''),
]

R = [
    ("listing_rules-rev1-2026-11-06.py\n", "listing_rules-rev2-2026-11-07.py\n"),
    ('''                errs.append(f"R9 promise word '{w}'"); break
        return errs
''', '''                errs.append(f"R9 promise word '{w}'"); break
        # 10 (rev2, 2026-11-07): a streetwear design brings a dark-shirt version and a front chest print; HERALD does not ship those yet
        if any(files.get(k) for k in ("dark_png", "chest_png")):
            errs.append("R10 the design has dark-shirt / front-chest files that HERALD does not ship yet")
        return errs
'''),
]

for path, marker, edits in ((TYPESET, "typeset-rev4-2026-11-07.py", T), (RULES, "listing_rules-rev2-2026-11-07.py", R)):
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
    bak = ROOT / "out" / f"{path.name}.bak-{STAMP}-pre-streetwear"
    shutil.copy2(path, bak); print(f"backup {bak}")
    try:
        path.write_text(out); py_compile.compile(str(path), doraise=True)
    except Exception as e:
        shutil.copy2(bak, path); sys.exit(f"{path.name} FAILED, restored from backup: {e}")
    print(f"{path.name}: patched ({marker}); compiles")
