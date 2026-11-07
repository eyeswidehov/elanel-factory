#!/usr/bin/env python3
# patch_typeset_chrome.py rev1 - 2026-11-07 01:55 PST
# TYPESET rev4b (Hov 2026-11-07: "thought you were going to move on to other reference styles": streetwear refs 17 and 18):
#   - chrome lettering: a text step with `fill: chrome` gets a metallic gradient (the color set's `chrome` stops) across the line's cap height,
#     `outline: {fill, width}` draws a stroke under it, `skew` slants it (deg); rotate still works
#   - layout step `ellipse` (an oval ring); color sets chrome_light (gunmetal, for light shirts) and chrome_dark (silver, for dark shirts)
#   - art style `chrome` (polished chrome metal emblem, for the gothic format's one picture)
#   - pools: [title|wordmark|tagline|subject: lane]; a layout's `main_from` (statement, title or wordmark) says which pool gives its words; a
#     layout with `art_style` gets a subject from the lane's [subject] list as its picture
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TYPESET = ROOT / "agents" / "typeset.py"
MARK = "rev4b 2026-11-07 PST"
if MARK in TYPESET.read_text():
    print("typeset.py already has rev4b; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ("rev4 2026-11-07 PST — streetwear (Hov's refs 10, 12, 17, 18):",
     "rev4b 2026-11-07 PST — streetwear refs 17 and 18: chrome lettering (`fill: chrome`, `outline`, `skew`), the `ellipse` step, color sets\n"
     "  chrome_light / chrome_dark, art style `chrome`, pools [title|wordmark|tagline|subject: lane] and a layout's `main_from`.\n"
     "rev4 2026-11-07 PST — streetwear (Hov's refs 10, 12, 17, 18):"),
    ('''STREET_COLORWAYS = ["street_mono", "street_rust", "street_mocha", "street_chrome", "faith_blue"]   # Hov 2026-11-07''',
     '''STREET_COLORWAYS = ["street_mono", "street_rust", "street_mocha", "street_chrome", "faith_blue"]   # Hov 2026-11-07
# rev4b: chrome lettering (refs 17 and 18). `chrome` is the gradient across a line's cap height, top to baseline: [offset, color].
PALETTES.update({
    "chrome_light": {"ink": "#26292E", "pop": "#5E646C", "paper": "#F2EDE3", "outline": "#0E1012",          # gunmetal, for light shirts
                     "chrome": [[0, "#9AA1AA"], [0.42, "#3A3F46"], [0.5, "#101215"], [0.56, "#5C626B"], [1, "#B9BFC7"]]},
    "chrome_dark":  {"ink": "#D8DCE2", "pop": "#A8AEB6", "paper": "#151515", "outline": "#050506",          # bright silver, for dark shirts
                     "chrome": [[0, "#FFFFFF"], [0.40, "#C3C9D1"], [0.5, "#4A5058"], [0.56, "#9AA1AA"], [1, "#F4F6F8"]]},
})
INK_PAIRS["chrome_light"] = "chrome_dark"'''),
    ('''ART_PROMPT = ART_STYLES["painted"] + ART_TAIL''',
     '''ART_STYLES["chrome"] = ("A single polished chrome metal illustration of {what}: mirror-like silver with sharp white highlights and deep black "
                        "reflections, high contrast, intricate gothic detail, like a heavy metal album emblem, with a thick dark outline around the whole object.")   # rev4b
ART_PROMPT = ART_STYLES["painted"] + ART_TAIL'''),
    ('''THEME_PALETTE = {"coquette": "blush",''', '''ART_COLORS["chrome_light"] = "silver, black and white only"           # rev4b: the chrome pictures (one library for both inks)
THEME_PALETTE = {"coquette": "blush",'''),
    ('''            line_ = f.line(t, x, y, size, fill, sp, sx, over=bool(st.get("over")))
            p.append(f'<g transform="rotate({st["rotate"]} {x:.1f} {y:.1f})">{line_}</g>' if st.get("rotate") else line_)   # rev4: a scrawled word at an angle
''', '''            parts = []
            if st.get("fill") == "chrome":                               # rev4b: a metallic gradient across the cap height
                stops = pal.get("chrome")
                if stops:
                    gid = f"chrome{len(p)}"; y0 = y - f.cap * size
                    p.append(f'<defs><linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" y1="{y0:.1f}" x2="0" y2="{y:.1f}">'
                             + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + '</linearGradient></defs>')
                    fill = f"url(#{gid})"
                else:
                    fill = color("ink")
            if st.get("outline"):                                        # rev4b: a dark stroke under the letters
                oc = color(st["outline"].get("fill", "outline")) if st["outline"].get("fill", "outline") in pal else st["outline"].get("fill", "#000000")
                ol = f.line(t, x, y, size, oc, sp, sx)
                parts.append(ol.replace(f'fill="{oc}"', f'fill="{oc}" stroke="{oc}" stroke-width="{st["outline"]["width"]}" stroke-linejoin="round"'))
            parts.append(f.line(t, x, y, size, fill, sp, sx, over=bool(st.get("over"))))
            tf = ([f'rotate({st["rotate"]} {x:.1f} {y:.1f})'] if st.get("rotate") else []) + ([f'translate({x:.1f} {y:.1f}) skewX({st["skew"]}) translate({-x:.1f} {-y:.1f})'] if st.get("skew") else [])
            p.append(f'<g transform="{" ".join(tf)}">{"".join(parts)}</g>' if tf else "".join(parts))   # rev4: rotate (a scrawled word); rev4b: skew
'''),
    ('''        elif k == "paragraph":                                           # rev4: a small wrapped block of text
''', '''        elif k == "ellipse":                                             # rev4b: an oval ring (the wordmark format)
            ecx, ecy, rx, ry = E(st.get("cx", "cx")), E(st["cy"]), E(st["rx"]), E(st["ry"])
            p.append(f'<ellipse cx="{ecx:.1f}" cy="{ecy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="none" stroke="{color(st["fill"])}" stroke-width="{lw(st["width"])}"/>')
            expose(st.get("id"), cy=ecy, rx=rx, ry=ry, top=ecy - ry, bottom=ecy + ry)
        elif k == "paragraph":                                           # rev4: a small wrapped block of text
'''),
    ('''              "rows", "paragraph")                                       # rev4''', '''              "rows", "paragraph", "ellipse")                            # rev4, rev4b'''),
    ('''                  "overwrite": "Sample", "subline": "A sample subline",''', '''                  "title": "Sample", "wordmark": "Sample", "tagline": "A sample tagline",   # rev4b
                  "overwrite": "Sample", "subline": "A sample subline",'''),
    ('''f = ROOT / "seeds" / "typeset" / f"{niche}.txt"; out = {"statement": {}, "subline": {}, "micro": {}}; cur = kind = None''',
     '''f = ROOT / "seeds" / "typeset" / f"{niche}.txt"; out = {k: {} for k in POOL_KINDS}; cur = kind = None'''),
    ('''            m = re.fullmatch(r"\\[\\s*(statement|subline|micro)\\s*:\\s*([\\w \\-]+?)\\s*\\]", l, re.I)''',
     '''            m = re.fullmatch(r"\\[\\s*(" + "|".join(POOL_KINDS) + r")\\s*:\\s*([\\w \\-]+?)\\s*\\]", l, re.I)'''),
    ('''def pools(niche):''', '''POOL_KINDS = ("statement", "subline", "micro", "title", "wordmark", "tagline", "subject")   # rev4b


def pools(niche):'''),
    ('''        free = [(ow, rows) for ow, rows in P["statement"].get(lane, [])
                if len(rows) <= lay.get("max_rows", 4) and not (ow and lay.get("no_overwrite")) and key(" ".join([ow, *rows])) not in made.get(t, set()) | used]
        if not free: log(f"    {i + 1:2} {t}: no {lane} statement left that this layout can set"); continue''',
     '''        src = lay.get("main_from", "statement")                          # rev4b: which pool gives this layout its words
        pool = P["statement"].get(lane, []) if src == "statement" else [("", [x]) for x in P.get(src, {}).get(lane, [])]
        free = [(ow, rows) for ow, rows in pool
                if len(rows) <= lay.get("max_rows", 4) and not (ow and lay.get("no_overwrite")) and key(" ".join([ow, *rows])) not in made.get(t, set()) | used]
        if not free: log(f"    {i + 1:2} {t}: no {lane} {src} left that this layout can set"); continue'''),
    ('''             "subline": rnd.choice(P["subline"].get(lane) or [""]), "micro": rnd.choice(P["micro"].get(lane) or [""]),
             "hero_icon": "", "side_icon": "", "small_icons": []}''',
     '''             "subline": rnd.choice(P["subline"].get(lane) or [""]), "micro": rnd.choice(P["micro"].get(lane) or [""]),
             "title": main if src == "title" else "", "wordmark": main if src == "wordmark" else "", "tagline": rnd.choice(P["tagline"].get(lane) or [""]),   # rev4b
             "hero_icon": rnd.choice(P["subject"].get(lane) or [""]) if lay.get("art_style") else "", "side_icon": "", "small_icons": []}
        if lay.get("art_style"): d["art_style"] = lay["art_style"]       # rev4b: the gothic format's picture'''),
    ('''        need = {"statement": ("street_block", "street_scrawl", "street_script"), "subline": ("street_scrawl",), "micro": ("sans",)}''',
     '''        need = {"statement": ("street_block", "street_scrawl", "street_script"), "subline": ("street_scrawl",), "micro": ("sans",),
                "title": ("metal",), "wordmark": ("street_block",), "tagline": ("sans", "street_script")}   # rev4b'''),
]

src = TYPESET.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"typeset.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/typeset.py", "b/typeset.py")); sys.exit(0)
bak = ROOT / "out" / f"typeset.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-chrome"
shutil.copy2(TYPESET, bak); print(f"backup {bak}")
try:
    TYPESET.write_text(out); py_compile.compile(str(TYPESET), doraise=True)
except Exception as e:
    shutil.copy2(bak, TYPESET); sys.exit(f"FAILED, restored from backup: {e}")
print("typeset.py rev4b applied; compiles")
