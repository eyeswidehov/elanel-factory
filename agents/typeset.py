#!/usr/bin/env python3
"""
typeset-rev3-2026-11-06.py
Elanel Agent Factory — TYPESET (layout designs: words set in real fonts by code, icons from the icon library)
Created: 2026-11-06 06:20 PST  (rev1 — a batch tool)
rev3c 2026-11-06 PST — ready for a second niche: `[hero: theme]` lists in the word file (a hero subject comes from the design's theme's list when
  there is one); the brief is told which main phrases are still free in a layout, not only which are taken; icons/build/cut take `--batch <name>`;
  the `turquoise` color set. FOREMAN rev11 rotates the niche across the word files.
rev3b 2026-11-06 PST — pictures in a picture-line style: `art_style` may be a prompts/styles.yaml id (its art_direction becomes the picture
  prompt); `brief --art a,b` alternates styles across a batch. The hero layout (layouts/hero.yaml) is the first use: the combined line.
rev3 2026-11-06 PST — layouts are files (Hov: piece 1 of "the factory reads the references"): layouts/<name>.yaml, read at start and drawn by
  one interpreter (`draw`), with small expressions for the positions that depend on fitted sizes. brief, check, needed, cut and queue read the
  file's fields (words, pictures, on_request, prints_est, finish, brief, sells_as). `check` validates the files. Same drawing as rev2.
rev2 2026-11-06 08:49 PST — wired into the factory (Hov): `queue` hands each built design to BENCH under an approved digital keyword of its
  niche, with its finished files attached (queue/03-designs.json through the lock, queue/04-files.json). FOREMAN rev7 runs brief, icons,
  build, cut and queue every night. A main phrase is not made twice in the same layout. Also since rev1: cut files, icon lists, the
  frame and stack layouts, the antique worn finish.

Why (Hov 2026-11-06): the image model cannot be trusted with lettering, and lettering was the top reject reason. Hov's reference
designs (refs/christmas/) are layouts: a few fonts and small flat icons, arranged. So here the work is split:
  words    code sets them in real fonts (fonts/, SIL OFL 1.1) and converts them to outlines; always spelled right
  icons    the image model draws ONE simple object per render; kept in out/icons/<slug>.png and reused by every later design
  layout   files in layouts/<name>.yaml (sign, crest, poster, frame, stack): fixed slots, each line fitted to its slot from the real letter widths
  choices  the text model picks the words (only lines from seeds/phrases/<niche>-phrases.txt) and the icon subjects; code checks them

Steps (each its own command, so the two models never run together):
  python3 agents/typeset.py brief  --n 12 [--niche christmas]   text window (llama-server): writes out/typeset/<date>/specs.json
  python3 agents/typeset.py icons                               image window (ComfyUI): renders icons the specs need and the library lacks
  python3 agents/typeset.py build                               CPU only: <nn>-<slug>.svg (outlined), .png (transparent, 3600 px), sheet.jpg
  python3 agents/typeset.py cut                                 CPU only: <stem>-cut.svg (a layer per color, nothing overlapping, no stroked
                                                                lines) and <stem>-cut-1color.svg (one welded shape), plus cut-sheet.jpg
  python3 agents/typeset.py queue  [--all] [--dry-run]          CPU only: each built design becomes a card in BENCH under an approved digital
                                                                keyword of its niche, with its finished files attached (nothing goes to Etsy)
  python3 agents/typeset.py bundle [--niche christmas] [--theme x] [--dry-run]   CPU only: approved designs -> bundles (zip file(s) and a collage),
                                                                each a BENCH card under the niche's bundle keyword (nothing goes to Etsy)
  python3 agents/typeset.py check  [--niche christmas]          read-only: every line fits its slot and every font has its letters
Words: main phrases come from seeds/phrases/<niche>-phrases.txt (typeset splits them) and from the [main] lines of Hov's word file
  seeds/typeset/<niche>.txt (split marked " / "). With a word file, a design's two small lines come from ONE [support: theme] group in it.
Deps (venv): fonttools, uharfbuzz (letter widths, kerning, outlines), vtracer, resvg-py, pillow, numpy.
"""

import argparse
import ast
import io
import json
import math
import operator
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
FONT_DIR = ROOT / "fonts"
ICON_DIR = ROOT / "out" / "icons"
OUT = ROOT / "out" / "typeset"
W = 3600                                                              # 12 in at 300 dpi

# role -> (font file, variable-font weight or None)
FACES = {
    "caps":   ("oswald/Oswald-VF.ttf", 500),
    "poster": ("oswald/Oswald-VF.ttf", 700),
    "serif":  ("playfairdisplay/PlayfairDisplay-VF.ttf", 400),
    "slab":   ("zillaslab/ZillaSlab-Medium.ttf", None),
    "sans":   ("josefinsans/JosefinSans-VF.ttf", 600),
    "script": ("pacifico/Pacifico-Regular.ttf", None),
    "black":  ("playfairdisplay/PlayfairDisplay-VF.ttf", 900),
    "heavy":  ("alfaslabone/AlfaSlabOne-Regular.ttf", None),
    "slabx":  ("rokkitt/Rokkitt-VF.ttf", 800),
}
# ink = dark lines and script; pop = headline and icon fill; paper = the light details inside icons
PALETTES = {
    "gingerbread": {"ink": "#5B2A1C", "pop": "#C8873A", "paper": "#FFF7EA"},
    "retro":       {"ink": "#1F5F5B", "pop": "#B5382F", "paper": "#FBF1DF"},
    "evergreen":   {"ink": "#1F4D3A", "pop": "#B8862B", "paper": "#FFF9EC"},
    "classic":     {"ink": "#1F5B38", "pop": "#B4302A", "paper": "#FBF1DF"},
    "blush":       {"ink": "#8A2D4B", "pop": "#E38AA5", "paper": "#FFF4F6"},
    "atomic":      {"ink": "#1F6F74", "pop": "#D9486B", "paper": "#FFF6E9"},
    "turquoise":   {"ink": "#3B2A1A", "pop": "#2A8C86", "paper": "#FFF6E8"},   # western: dark leather brown and turquoise on cream
}
LAYOUT_DIR = ROOT / "layouts"                                        # rev3: one file per layout; read at start (LAYOUTS, below)
ART_DIR = ROOT / "out" / "art"                                        # full-color illustrations for the frame layout: out/art/<palette>/<slug>.png
# 2026-11-06: the first wording said "storybook illustration" and "like a Christmas card"; 9 of 20 renders came out as a literal book or framed picture.
ART_TAIL = (" Colors: {colors}. One object only, centered, filling about two thirds of the frame, isolated on a pure white background. "
            "No text, no letters, no border, no ground shadow, no other objects.")
# Art styles (Hov's references, 2026-11-06). "painted" is the first one and keeps its library at out/art/<palette>/; the others live in
# out/art/<style>/<palette>/. A design names its style in "art_style"; a flat layout with a style uses these pictures in place of its icons.
ART_STYLES = {
    "painted":    "A single cute hand-painted illustration of {what}, in a vintage 1950s Christmas style with soft shading and gentle texture. "
                  "The whole object has a clean dark brown outline.",
    "doodle":     "A single hand-drawn doodle sticker of {what}: a bold, slightly wobbly black marker outline, flat color fills with no shading, "
                  "a few tiny white highlight marks, cute and simple like a planner sticker.",
    "midcentury": "A single flat mid-century modern illustration of {what}, 1950s atomic-age graphic style: simple geometric shapes in solid flat colors, "
                  "starburst and diamond details, crisp edges, no outlines, no shading, no gradients, no texture.",
    "kitsch":     "A single vintage 1950s kitsch Christmas illustration of {what}, painted like mid-century holiday advertising art: soft airbrushed shading, "
                  "rosy highlights, a little glitter sparkle, a slightly faded print look, with a thin dark outline around the whole object.",
}
ART_PROMPT = ART_STYLES["painted"] + ART_TAIL                         # kept for anything that still names it


# A picture-line style's art_direction describes a whole design (example subjects, captions). Used as a picture prompt it must describe
# the drawing only: the first test (2026-11-06) put pink flamingos in every kitsch_retro picture because the wording names one.
PICTURE_WORDING = {
    "kitsch_retro":     "vintage 1950s kitsch illustration, tacky on purpose: saturated candy colors, soft airbrushed shading, starbursts and sparkles, a slightly faded retro-advertising print look",
    "mid_century_flat": "mid-century modern illustration: flat geometric shapes, off-register fills, a limited palette, a textured paper feel, a friendly stylized form",
    "linocut_woodcut":  "bold linocut print: visible carving marks, uneven ink coverage, one or two colors on cream, a chunky silhouette with hatched shading",
    "farmhouse_cottagecore": "farmhouse cottagecore illustration: rustic and cozy, gingham and linen textures, warm tones, a soft hand-painted look",
}
PICTURE_GUARD = " Use the style for the drawing technique and colors only; draw nothing but {what}: no caption, no extra objects or figures."


def art_prompt(style: str) -> str:
    """The picture prompt for an art style: one of typeset's own, or a picture-line style from prompts/styles.yaml by its id (its
    PICTURE_WORDING when there is one, else its art_direction with a guard). Raises KeyError for a style that is neither."""
    if style in ART_STYLES: return ART_STYLES[style]
    bank = {s["id"]: s for s in yaml.safe_load((ROOT / "prompts" / "styles.yaml").read_text())["styles"]}
    if style not in bank: raise KeyError(f"unknown art style {style!r}: not in typeset ({', '.join(ART_STYLES)}) and not a prompts/styles.yaml id")
    wording = PICTURE_WORDING.get(style) or bank[style]["art_direction"].rstrip(". ")
    return "A single illustration of {what}, drawn in this style: " + wording + "." + PICTURE_GUARD
ART_COLORS = {"gingerbread": "caramel, warm brown, cream and a little soft red", "retro": "red, mint green, caramel and cream", "turquoise": "turquoise, leather brown, caramel, cream and a little rust red",
              "evergreen": "deep green, gold, cream and a little red", "classic": "red, green, cream and black", "blush": "soft pink, rose, cream and a little gold",
              "atomic": "bubblegum pink, turquoise, cherry red, cream and a little gold"}
THEME_PALETTE = {"coquette": "blush", "western": "gingerbread", "cookie tray": "gingerbread", "kitsch mid century": "atomic", "nostalgia": "classic",
                 "cowgirl": "turquoise", "rodeo": "turquoise", "howdy": "turquoise", "boutique": "blush", "buckaroo": "gingerbread", "country music": "gingerbread"}   # a theme's own color set
THEME_ART = {"kitsch mid century": "kitsch", "nostalgia": "doodle"}   # a theme's own art style (frame and stack; other layouts only with --art)


def art_key(d):
    """Where a design's illustrations live under out/art/: <palette> for the painted style, <style>/<palette> for the others."""
    style = d.get("art_style") or "painted"
    return d["palette"] if style == "painted" else f"{style}/{d['palette']}"
LIGHTS = ["#C8392E", "#E8B92F", "#2E8B57", "#2F7FB8", "#E07B2A"]      # bulb colors on a string of lights
STACK_LIMITS = (16, 12, 14, 10)                                       # characters per row of the stack layout
ICON_PROMPT = ("A single flat vector icon of {what}. Exactly two colors: a solid caramel-brown fill with cream-white line details. "
               "No outline shading, no gradients, no shadows, no texture, no 3D. Thick simple shapes, like a rubber stamp or a clip-art icon. "
               "One object only, centered, filling about two thirds of the frame, on a pure white background. No text, no border, no other objects.")
ICON_PX = 1328                                                        # icons are shrunk to 900 px, so the model's native size is plenty (2048 was waste)
CUT_MIN_LINE = 16                                                     # px at 3600 wide = 1.35 mm on a 12 in design; thinner lines tear when weeded
CUT_HALO = 14                                                         # px: the gap cut around a line that sits on another, in the 1-color file
CUT_SCALE = 2                                                         # cut files are traced from a 2x render, for smooth curves
_cut = False                                                          # True while a cut version is being drawn: thin lines are thickened
_cur = None                                                           # the design being drawn, so an icon's spot knows the design's art style
def lw(v): return max(v, CUT_MIN_LINE) if _cut else v


LIMITS = {"part1": 12, "part2": 16, "top": 26, "bottom": 26}


def logger():
    (ROOT / "out").mkdir(exist_ok=True)
    f = open(ROOT / "out" / f"typeset-{datetime.now():%Y-%m-%d}.log", "a")
    def log(s):
        print(s, flush=True); f.write(s + "\n"); f.flush()
    return log


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


# ---------------------------------------------------------------- fonts: widths, kerning, outlines
class Face:
    def __init__(self, role):
        import uharfbuzz as hb
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
        file, wght = FACES[role]
        tt = TTFont(FONT_DIR / file)
        if wght is not None and "fvar" in tt:
            tt = instancer.instantiateVariableFont(tt, {"wght": wght})
        buf = io.BytesIO(); tt.save(buf)
        self.role = role
        self.tt, self.hb = tt, hb.Font(hb.Face(hb.Blob(buf.getvalue())))
        self.glyphs = tt.getGlyphSet()
        self.upm = tt["head"].unitsPerEm
        self.cap = (getattr(tt["OS/2"], "sCapHeight", 0) or 0.7 * self.upm) / self.upm     # cap height in em

    def shape(self, text):
        """[(glyph name, advance, x offset, y offset)] in font units, kerning and ligatures applied."""
        import uharfbuzz as hb
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": True})
        if any(i.codepoint == 0 for i in buf.glyph_infos):               # never print an empty box for a letter the font lacks
            raise ValueError(f"the {self.role} font has no letter for something in {text!r}")
        return [(self.tt.getGlyphName(i.codepoint), p.x_advance, p.x_offset, p.y_offset) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def width(self, text, size, spacing=0.0, sx=1.0):
        g = self.shape(text)
        return (sum(a for _, a, _, _ in g) * size / self.upm + spacing * size * max(0, len(g) - 1)) * sx

    def fit(self, text, max_w, size, spacing=0.0, sx=1.0):
        """The largest size up to `size` at which the line fits max_w."""
        w = self.width(text, size, spacing, sx)
        return size if w <= max_w else size * max_w / w

    def _pen(self):
        from fontTools.pens.svgPathPen import SVGPathPen
        return SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}")

    def line(self, text, cx, y, size, fill, spacing=0.0, sx=1.0, over=False):
        """Outlined text centered on cx with its baseline at y. sx < 1 sets it narrow. over: this line sits on top of another one."""
        from fontTools.pens.transformPen import TransformPen
        s = size / self.upm; pen = self._pen()
        x = cx - self.width(text, size, spacing, sx) / 2
        for name, adv, xo, yo in self.shape(text):
            self.glyphs[name].draw(TransformPen(pen, (s * sx, 0, 0, -s, x + xo * s * sx, y - yo * s)))
            x += (adv * s + spacing * size) * sx
        return f'<path d="{pen.getCommands()}" fill="{fill}"{' data-over="1"' if over else ""}/>'

    def arc(self, text, cx, cy, r, size, fill, spacing=0.0, top=True):
        """Outlined text on a circle (center cx,cy, baseline radius r), centered on the top or the bottom of it, reading left to right."""
        from fontTools.pens.transformPen import TransformPen
        s = size / self.upm; pen = self._pen(); g = self.shape(text)
        total = sum(a for _, a, _, _ in g) * s + spacing * size * max(0, len(g) - 1)
        u = -total / 2
        for name, adv, xo, yo in g:
            a = adv * s
            t = (u + a / 2) / r                                         # angle of this glyph's middle, from the top (or bottom)
            px, py, rot = (cx + r * math.sin(t), cy - r * math.cos(t), t) if top else (cx + r * math.sin(t), cy + r * math.cos(t), -t)
            c, sn = math.cos(rot), math.sin(rot)
            self.glyphs[name].draw(TransformPen(pen, (s * c, s * sn, s * sn, -s * c, px - c * a / 2, py - sn * a / 2)))
            u += a + spacing * size
        return f'<path d="{pen.getCommands()}" fill="{fill}"/>', total / r   # the path and the angle it spans (radians)


_faces = {}
def face(role):
    if role not in _faces: _faces[role] = Face(role)
    return _faces[role]


# ---------------------------------------------------------------- icons: library, recolor, trace
_icons = {}
def icon(name, pal):
    """(svg paths, w, h) for a library icon in this palette, or None if the library lacks it or the render is unusable."""
    import numpy as np, vtracer, studio
    from PIL import Image
    key = (slug(name), pal["ink"], pal["pop"])
    if key in _icons: return _icons[key]
    f = ICON_DIR / f"{slug(name)}.png"
    out = None
    if f.exists():
        rgba = studio.trim(studio.remove_background(Image.open(f), tol=70), pad=4)   # 70: takes the soft off-white glow too
        full = Image.open(f).size
        share = (np.asarray(rgba)[..., 3] >= 128).mean()
        if rgba.size[0] < full[0] - 8 and rgba.size[1] < full[1] - 8 and 0.12 <= share <= 0.95:    # isolated, and not a speck or a slab
            rgba.thumbnail((900, 900), Image.LANCZOS)                   # small icons: smooth edges, a few KB each
            a = np.asarray(rgba).astype(int)
            lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
            px = np.zeros_like(a); px[...] = (*rgb(pal["pop"]), 255)
            px[lum >= 185] = (*rgb(pal["paper"]), 255); px[lum < 75] = (*rgb(pal["ink"]), 255); px[a[..., 3] < 128] = (0, 0, 0, 0)
            buf = io.BytesIO(); Image.fromarray(px.astype("uint8"), "RGBA").save(buf, "PNG")
            svg = vtracer.Config(mode="spline", filter_speckle=8, color_precision=8, max_colors=8, optimize=2, simplify=1.5).convert_bytes(buf.getvalue())
            three = [pal["ink"], pal["pop"], pal["paper"]]
            def snap(m):
                h = m.group(1) if len(m.group(1)) == 7 else "#" + "".join(ch * 2 for ch in m.group(1)[1:])
                return 'fill="%s"' % min(three, key=lambda p: sum(abs(x - y) for x, y in zip(rgb(h), rgb(p))))
            out = ("".join(re.sub(r'fill="(#[0-9a-fA-F]{3,6})"', snap, p) for p in re.findall(r"<path[^>]*/>", svg)), rgba.width, rgba.height)
    _icons[key] = out
    return out


_art = {}
def art(name, palette):
    """(svg paths, w, h) for a full-color illustration: background removed, traced in up to 32 colors. None if missing or unusable."""
    import numpy as np, vtracer, studio
    from PIL import Image
    key = (slug(name), palette)
    if key in _art: return _art[key]
    f = ART_DIR / palette / f"{slug(name)}.png"
    out = None
    if f.exists():
        full = Image.open(f).size
        rgba = studio.trim(studio.remove_background(Image.open(f), tol=40), pad=6)
        share = (np.asarray(rgba)[..., 3] >= 128).mean()
        if rgba.size[0] < full[0] - 8 and rgba.size[1] < full[1] - 8 and 0.12 <= share <= 0.97:
            rgba.thumbnail((1300, 1300), Image.LANCZOS)
            buf = io.BytesIO(); rgba.save(buf, "PNG")
            svg = vtracer.Config(mode="spline", filter_speckle=4, color_precision=7, max_colors=32, optimize=2, simplify=1.0).convert_bytes(buf.getvalue())
            out = ("".join(re.findall(r"<path[^>]*/>", svg)), rgba.width, rgba.height)
    _art[key] = out
    return out


def place_art(name, palette, pal, cx, cy, box_w, box_h):
    """The illustration fitted inside a box centered on cx, cy. A star stands in for a missing one."""
    a = art(name, palette) if name else None
    if not a:
        return star(cx, cy, min(box_w, box_h) * 0.3, pal["pop"])
    paths, w, h = a
    s = min(box_w / w, box_h / h)
    return f'<g transform="translate({cx - w * s / 2:.1f},{cy - h * s / 2:.1f}) scale({s:.4f})">{paths}</g>'


def place(name, pal, cx, top, height, max_w=None):
    """The icon centered on cx, hanging down from `top`, `height` tall (narrowed to max_w). A star stands in for a missing icon.
    When the design names an art style, the full-color picture in that style is placed in the icon's spot."""
    if _cur is not None and _cur.get("art_style"):
        return place_art(name, art_key(_cur), pal, cx, top + height / 2, max_w or height * 1.25, height)
    ic = icon(name, pal) if name else None
    if not ic:
        return star(cx, top + height / 2, height * 0.3, pal["pop"])
    paths, w, h = ic
    s = height / h
    if max_w and w * s > max_w: s = max_w / w
    return f'<g transform="translate({cx - w * s / 2:.1f},{top + (height - h * s) / 2:.1f}) scale({s:.4f})">{paths}</g>'


def star(cx, cy, r, fill):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.42
        t = -math.pi / 2 + i * math.pi / 5
        pts.append(f"{cx + rr * math.cos(t):.1f},{cy + rr * math.sin(t):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'


NICHE_ORNAMENT = {"christmas": "snowflake"}                           # rev3c: the small ornament a layout scatters; other niches get a sparkle


def sparkle(cx, cy, r, color):
    """A four-point sparkle, the ornament for niches that have no snow."""
    k = r * 0.22
    pts = [(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k), (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)]
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{color}"/>'


def ornament(cx, cy, r, color):
    """The design's niche decides: snowflakes for christmas, sparkles elsewhere (the layout files say `snowflakes`; they mean this)."""
    kind = NICHE_ORNAMENT.get((_cur or {}).get("niche", "christmas"), "sparkle")
    return snowflake(cx, cy, r, color) if kind == "snowflake" else sparkle(cx, cy, r, color)


def snowflake(cx, cy, r, color):
    out = []
    for k in range(6):
        t = k * math.pi / 3
        out.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{cx + r * math.cos(t):.1f}" y2="{cy + r * math.sin(t):.1f}"/>')
        bx, by = cx + 0.62 * r * math.cos(t), cy + 0.62 * r * math.sin(t)
        for d in (-1, 1):
            tt = t + d * math.pi / 4
            out.append(f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{bx + 0.32 * r * math.cos(tt):.1f}" y2="{by + 0.32 * r * math.sin(tt):.1f}"/>')
    return f'<g stroke="{color}" stroke-width="{lw(max(6, r * 0.13)):.1f}" stroke-linecap="round" fill="none">{"".join(out)}</g>'


# ---------------------------------------------------------------- layouts: files in layouts/, drawn by one interpreter (rev3)
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}


def ev(x, ns):
    """A number from a layout file: a number as it is, or a small arithmetic expression over the names set so far (+ - * / min max abs)."""
    if isinstance(x, (int, float)): return x
    def go(n):
        if isinstance(n, ast.Expression): return go(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.Name): return ns[n.id]
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name): return ns[f"{n.value.id}.{n.attr}"]
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS: return _OPS[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS: return _OPS[type(n.op)](go(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("min", "max", "abs") and not n.keywords:
            return {"min": min, "max": max, "abs": abs}[n.func.id](*(go(a) for a in n.args))
        raise ValueError(f"not allowed in a layout expression: {x!r}")
    try:
        return go(ast.parse(str(x), mode="eval"))
    except KeyError as e:
        raise ValueError(f"unknown name {e} in {x!r}")


def caps(text):
    """Capitals, but a year keeps its small s: 90's, not 90'S."""
    return re.sub(r"(\d)['’]S\b", r"\1's", text.upper())


def words_of(d, st):
    """The text a step sets: a literal, or one of the design's lines, in the step's case."""
    if "literal" in st: t = str(st["literal"])
    else:
        src = st["text"]; m = re.fullmatch(r"lines\[(\d)\]", src)
        t = d["lines"][int(m.group(1))] if m else d[src]
    return {"upper": t.upper(), "caps": caps(t)}.get(st.get("case"), t)


def picture_name(d, src):
    """The icon or illustration a step places: hero_icon, side_icon, small_icons[i] or third."""
    if src == "third": return third(d)
    m = re.fullmatch(r"small_icons\[(\d)\]", src)
    return d["small_icons"][int(m.group(1)) % len(d["small_icons"])] if m else d[src]


def step_names(d, st):
    """Every picture name one step places, in order."""
    k = st["kind"]
    if k in ("icon", "art"): return [picture_name(d, st["name"])]
    if k == "icon_row": names = d[st["names"]]; return (names[st["start"]:] + names)[:st["count"]]
    if k == "garland": return (d[st["names"]] * 3)[:st["count"]]
    return []


def pictures_of(d):
    """[(kind, palette, name)] the design's layout places, in order; art when the layout or the design asks for full-color pictures."""
    lay = LAYOUTS[d["template"]]; art_ = lay["pictures"] == "art" or bool(d.get("art_style"))
    names = [n for st in lay["steps"] for n in step_names(d, st)]
    return [("art", art_key(d), n) if art_ else ("icon", "", n) for n in names]


def third(d):
    """The stack layout's third illustration: the first small icon that isn't already the first or second."""
    return next((x for x in d["small_icons"] if slug(x) not in (slug(d["hero_icon"]), slug(d["side_icon"]))), d["small_icons"][0])


def lights(p0, c0, p1, c1, p2, ink, n=4, width=13):
    """A string of colored bulbs along two sagging curves."""
    out = [f'<path d="M {p0[0]} {p0[1]} Q {c0[0]} {c0[1]} {p1[0]} {p1[1]} Q {c1[0]} {c1[1]} {p2[0]} {p2[1]}" fill="none" stroke="{ink}" stroke-width="{lw(width)}" stroke-linecap="round"/>']
    k = 0
    for a, c, b in ((p0, c0, p1), (p1, c1, p2)):
        for i in range(n):
            t = (i + 0.6) / n
            x = (1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0]
            y = (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1]
            ang = math.degrees(math.atan2(2 * (1 - t) * (c[1] - a[1]) + 2 * t * (b[1] - c[1]), 2 * (1 - t) * (c[0] - a[0]) + 2 * t * (b[0] - c[0]))) + (22 if k % 2 else -22)
            out.append(f'<g transform="translate({x:.1f},{y:.1f}) rotate({ang:.1f})"><rect x="-28" y="-8" width="56" height="52" rx="9" fill="{ink}"/>'
                       f'<path d="M -46 44 C -64 118 -32 200 0 226 C 32 200 64 118 46 44 Z" fill="{LIGHTS[k % len(LIGHTS)]}"/></g>')
            k += 1
    return "".join(out)


def border(m, r, sw, H, color):
    """A line frame with notched corners."""
    x0, y0, x1, y1 = m, m, W - m, H - m
    return (f'<path d="M {x0 + r} {y0} L {x1 - r} {y0} A {r} {r} 0 0 0 {x1} {y0 + r} L {x1} {y1 - r} A {r} {r} 0 0 0 {x1 - r} {y1} '
            f'L {x0 + r} {y1} A {r} {r} 0 0 0 {x0} {y1 - r} L {x0} {y0 + r} A {r} {r} 0 0 0 {x0 + r} {y0} Z" fill="none" stroke="{color}" stroke-width="{lw(sw)}"/>')


STEP_KINDS = ("set", "text", "text_rows", "arc", "arc_dots", "icon", "art", "icon_row", "garland", "snowflakes", "stars_beside", "rules_beside", "border", "lights")


def draw(lay, d, pal):
    """(svg body, height): the design `d` drawn by the layout file `lay` in the color set `pal`. Steps run in order; a step with an id
    exposes its numbers (y, size, w, cap, top, ...) to the expressions of later steps."""
    cx = W / 2; ns = {"W": W, "cx": cx}; p = []
    color = lambda v: pal[v] if v in pal else v
    E = lambda x: ev(x, ns)
    def expose(sid, **vals):
        if sid:
            for k, v in vals.items(): ns[f"{sid}.{k}"] = v
    for st in lay["steps"]:
        k = st["kind"]
        if k == "set":
            for name, expr in st.items():
                if name != "kind": ns[name] = E(expr)
        elif k == "text":
            f = face(st["face"]); t = words_of(d, st); sp, sx = st.get("spacing", 0.0), st.get("sx", 1.0)
            size = f.fit(t, E(st["max_w"]), E(st["size"]), sp, sx) if "max_w" in st else E(st["size"])
            ns["size"], ns["cap"] = size, f.cap * size
            x = E(st.get("cx", "cx")); y = E(st["y"]) if "y" in st else E(st["top"]) + f.cap * size
            w = f.width(t, size, sp, sx); fill = color(st["fill"])
            if "pill" in st:
                pad, ph = st["pill"]["pad"], size * st["pill"]["height"]
                p.append(f'<rect x="{x - w / 2 - pad:.1f}" y="{y - f.cap * size / 2 - ph / 2:.1f}" width="{w + 2 * pad:.1f}" height="{ph:.1f}" rx="{ph / 2:.1f}" fill="none" stroke="{color(st["pill"].get("fill", "ink"))}" stroke-width="{lw(st["pill"]["width"])}"/>')
                expose(st.get("id"), pill_h=ph)
            p.append(f.line(t, x, y, size, fill, sp, sx, over=bool(st.get("over"))))
            if "bars" in st:
                b = st["bars"]; top = y - f.cap * size; half = w / 2
                for side in (-1, 1):
                    xa, xb = x + side * (half + b["gap"]), x + side * (W / 2 - b["reach"])
                    if abs(xb - xa) > b["min"]:
                        for kk in b["at"]:
                            p.append(f'<rect x="{min(xa, xb):.1f}" y="{top + f.cap * size * kk - b["h"] / 2:.1f}" width="{abs(xb - xa):.1f}" height="{b["h"]}" fill="{color(b["fill"])}"/>')
            expose(st.get("id"), y=y, size=size, w=w, cap=f.cap * size, top=y - f.cap * size)
        elif k == "text_rows":
            f = face(st["face"]); t = words_of(d, st); words = t.split(); x = E(st.get("cx", "cx")); y = E(st["y"])
            cut_at = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:])))) if len(t) > st["split_at"] and len(words) > 1 else len(words)
            rows = [" ".join(words[:cut_at])] + ([" ".join(words[cut_at:])] if cut_at < len(words) else [])
            bs = min(f.fit(r, E(st["max_w"]), E(st["size"])) for r in rows)
            for i, r in enumerate(rows):
                p.append(f.line(r, x, y + i * bs * st["gap"] - (len(rows) - 1) * bs * st["shift"], bs, color(st["fill"])))
            expose(st.get("id"), y=y, size=bs, rows=len(rows))
        elif k == "arc":
            f = face(st["face"]); t = words_of(d, st); sp = st.get("spacing", 0.0)
            if "max_w" in st:                                            # same_size_as: one size for this line and those others
                others = [words_of(d, {**st, "text": o}) for o in st.get("same_size_as", [])]
                size = min(f.fit(x, E(st["max_w"]), E(st["size"]), sp) for x in [t, *others])
            else:
                size = E(st["size"])
            ns["size"], ns["cap"] = size, f.cap * size
            path, span = f.arc(t, E(st.get("cx", "cx")), E(st["cy"]), E(st["r"]), size, color(st["fill"]), sp, top=bool(st.get("top", True)))
            p.append(path); expose(st.get("id"), size=size, cap=f.cap * size, span=span, r=E(st["r"]))
        elif k == "arc_dots":
            sp = ns[f"{st['arc']}.span"]; rr = E(st["rr"]); x0, y0 = E(st.get("cx", "cx")), E(st["cy"])
            for side in (-1, 1):
                t = side * (sp / 2 + st["extra"])
                p.append(f'<circle cx="{x0 + rr * math.sin(t):.1f}" cy="{y0 + st["sign"] * rr * math.cos(t):.1f}" r="{st["r"]}" fill="{color(st["fill"])}"/>')
        elif k == "icon":
            p.append(place(picture_name(d, st["name"]), pal, E(st.get("cx", "cx")), E(st["top"]), E(st["height"]), E(st["max_w"]) if "max_w" in st else None))
        elif k == "art":
            p.append(place_art(picture_name(d, st["name"]), art_key(d), pal, E(st.get("cx", "cx")), E(st["cy"]), E(st["w"]), E(st["h"])))
        elif k == "icon_row":
            names = step_names(d, st); y = E(st["y"]); n = len(names)
            for i, name in enumerate(names):
                p.append(place(name, pal, E(st.get("cx", "cx")) + (i - (st["count"] - 1) / 2) * st["step"], y, E(st["height"]), E(st["max_w"]) if "max_w" in st else None))
            expose(st.get("id"), y=y, height=E(st["height"]), count=n)
        elif k == "garland":
            x0, x1, y0, sag = E(st["x0"]), E(st["x1"]), E(st["y0"]), E(st["sag"]); x_ = E(st.get("cx", "cx"))
            p.append(f'<path d="M {x0} {y0} Q {x_} {y0 + 2 * sag} {x1} {y0}" fill="none" stroke="{color(st.get("fill", "ink"))}" stroke-width="{lw(st["width"])}" stroke-linecap="round"/>')
            hang = step_names(d, st)
            for i, name in enumerate(hang):
                q = st["q0"] + i * (st["span"] / (len(hang) - 1))
                x = (1 - q) ** 2 * x0 + 2 * q * (1 - q) * x_ + q ** 2 * x1
                y = (1 - q) ** 2 * y0 + 2 * q * (1 - q) * (y0 + 2 * sag) + q ** 2 * y0
                p.append(place(name, pal, x, y + st["dy"], E(st["height"]), E(st["max_w"]) if "max_w" in st else None))
            expose(st.get("id"), y0=y0, sag=sag, height=E(st["height"]))
        elif k == "snowflakes":
            for entry in st["at"]:
                dx, y, r = (E(v) for v in entry[:3])
                p.append(ornament(cx + dx, y, r, color(entry[3] if len(entry) > 3 else st["fill"])))
        elif k == "stars_beside":
            r_ = st["ref"]; half = ns[f"{r_}.w"] / 2; yb = ns[f"{r_}.y"]
            for kk in range(1, st["n"] + 1):
                x = half + st["gap"] + (kk - 1) * st["step"]
                if cx + x < W - st["margin"]:
                    p += [star(cx - x, yb + st["dy"], st["r"], color(st["fill"])), star(cx + x, yb + st["dy"], st["r"], color(st["fill"]))]
        elif k == "rules_beside":
            r_ = st["ref"]; tw = ns[f"{r_}.w"]; y = ns[f"{r_}.y"] - ns[f"{r_}.cap"] / 2; c = color(st["fill"])
            for side in (-1, 1):
                xa, xb = cx + side * (tw / 2 + st["gap"]), cx + side * st["reach"]
                p.append(f'<line x1="{xa:.1f}" y1="{y:.1f}" x2="{xb:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="{lw(st["width"])}" stroke-linecap="round"/>')
                p.append(star(xb + side * st["star_gap"], y, st["star_r"], c))
        elif k == "border":
            p.append(border(st["margin"], st["r"], st["width"], E(st["H"]), color(st["fill"])))
        elif k == "lights":
            pts = [(E(a), E(b)) for a, b in st["points"]]
            p.append(lights(*pts, color(st.get("fill", "ink")), n=st.get("n", 4), width=st.get("width", 13)))
        else:
            raise ValueError(f"layout {lay['name']}: unknown step kind {k!r}")
    return "\n".join(p), ev(lay["height"], ns)


def layout_errs(lay) -> list[str]:
    """What is wrong with a layout file; [] when it can be used."""
    errs = []
    for key in ("name", "brief", "sells_as", "words", "pictures", "height", "steps"):
        if key not in lay: errs.append(f"missing {key!r}")
    if lay.get("words") not in ("parts", "lines"): errs.append(f"words must be parts or lines, not {lay.get('words')!r}")
    if lay.get("pictures") not in ("icons", "art"): errs.append(f"pictures must be icons or art, not {lay.get('pictures')!r}")
    for i, st in enumerate(lay.get("steps") or []):
        if not isinstance(st, dict) or st.get("kind") not in STEP_KINDS: errs.append(f"step {i + 1}: unknown kind {getattr(st, 'get', lambda k: st)('kind')!r}")
        elif st["kind"] in ("text", "text_rows", "arc") and st.get("face") not in FACES: errs.append(f"step {i + 1}: unknown face {st.get('face')!r}")
    if not errs:
        sample = {"top": "Sample Top Line", "part1": "Sample", "part2": "Design", "bottom": "A Sample Bottom Line", "lines": ["Sample", "Big", "And", "Huge"],
                  "main": "Sample Design", "hero_icon": "star", "side_icon": "star", "small_icons": ["star"] * 5, "template": lay["name"], "palette": "gingerbread"}
        try:
            global _cur; _cur = sample; draw(lay, sample, PALETTES["gingerbread"])
        except Exception as e:
            errs.append(f"does not draw: {type(e).__name__}: {str(e)[:160]}")
        finally:
            _cur = None
    return errs


def load_layouts() -> dict:
    """{name: layout} from layouts/*.yaml. A file with a problem is left out and named on stderr, so one bad file does not stop the rest."""
    out = {}
    for f in sorted(LAYOUT_DIR.glob("*.yaml")):
        try:
            lay = yaml.safe_load(f.read_text()); lay.setdefault("name", f.stem)
        except Exception as e:
            print(f"layouts/{f.name}: cannot read: {e}", file=sys.stderr); continue
        out[lay["name"]] = lay
    return out


LAYOUTS = load_layouts()
TEMPLATES = {n: l.get("brief", "") for n, l in LAYOUTS.items()}        # what the text model is told about each layout
STYLE_NAMES = {n: l.get("sells_as", n) for n, l in LAYOUTS.items()}     # the style name on the BENCH card and in the copy
def is_lines(t): return LAYOUTS.get(t, {}).get("words") == "lines"      # the stack kind: four rows instead of top/part1/part2/bottom
def is_art(t): return LAYOUTS.get(t, {}).get("pictures") == "art"       # full-color illustrations: PNG only, no cut files


def worn(w, h, seed):
    """A mask that ages the print (Hov 2026-11-06: less distress, more antique): soft uneven fading, light fine grain and a few
    hairline scratches. The same every time for one design."""
    import random
    r = random.Random(seed); out = []
    fade = []
    for _ in range(int(w * h / 520000)):                                 # soft patches where the ink has faded a little
        fade.append(f'<ellipse cx="{r.uniform(0, w):.0f}" cy="{r.uniform(0, h):.0f}" rx="{r.uniform(160, 520):.0f}" ry="{r.uniform(120, 380):.0f}" opacity="{r.uniform(0.10, 0.26):.2f}"/>')
    for _ in range(int(w * h / 30000)):                                  # cluster centers: light, fine grain
        cx, cy, spread = r.uniform(0, w), r.uniform(0, h), r.uniform(20, 130)
        for _ in range(r.randint(8, 36)):
            rad = min(5.5, r.lognormvariate(0.55, 0.45))
            x, y = r.gauss(cx, spread), r.gauss(cy, spread)
            out.append(f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="{rad:.1f}" ry="{rad * r.uniform(0.45, 1.0):.1f}" transform="rotate({r.uniform(0, 180):.0f} {x:.0f} {y:.0f})"/>')
    for _ in range(int(w * h / 900000)):                                 # a few hairline scratches
        x, y, a, l = r.uniform(0, w), r.uniform(0, h), r.uniform(0, math.pi), r.uniform(40, 220)
        out.append(f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x + l * math.cos(a):.0f}" y2="{y + l * math.sin(a):.0f}" stroke="black" stroke-width="{r.uniform(1.2, 2.4):.1f}"/>')
    return (f'<filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="70"/></filter>'
            f'<mask id="worn" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h:.0f}"><rect width="{w}" height="{h:.0f}" fill="white"/>'
            f'<g fill="black" filter="url(#soft)">{"".join(fade)}</g><g fill="black">{"".join(out)}</g></mask>')


def aged(pal, k=0.16):
    """The palette as an old print: each color pulled a little toward warm brown."""
    mix = lambda h: "#%02X%02X%02X" % tuple(round(c * (1 - k) + t * k) for c, t in zip(rgb(h), (96, 72, 48)))
    return {**pal, "ink": mix(pal["ink"]), "pop": mix(pal["pop"])}


def assemble(d, cut=False) -> str:
    import zlib
    global _cut, _cur
    _cut, _cur = cut, d
    try:
        old = d.get("finish") == "worn" and not cut
        body, h = draw(LAYOUTS[d["template"]], d, aged(PALETTES[d["palette"]]) if old else PALETTES[d["palette"]])   # rev3
    finally:
        _cut, _cur = False, None
    if old:                            # a worn print is for printing; a cut file stays clean
        body = worn(W, h, zlib.crc32(d["main"].encode())) + f'\n<g mask="url(#worn)">\n{body}\n</g>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h:.0f}" viewBox="0 0 {W} {h:.0f}">\n{body}\n</svg>'


# ---------------------------------------------------------------- brief: the text model picks words and icons; code checks them
def phrases(niche):
    f = ROOT / "seeds" / "phrases" / f"{niche}-phrases.txt"
    return [l.strip() for l in f.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]


def wordfile(niche):
    """Hov's typeset words, seeds/typeset/<niche>.txt: ({theme: [small lines]}, [(part1, part2)]). Both empty when the niche has no file."""
    f = ROOT / "seeds" / "typeset" / f"{niche}.txt"
    support, mains, sec = {}, [], None
    if f.exists():
        for l in f.read_text().splitlines():
            l = l.strip()
            if not l or l.startswith("#"): continue
            m = re.fullmatch(r"\[\s*(\w+)\s*(?::\s*([\w \-]+?)\s*)?\]", l, re.I)
            if m:
                sec = (m.group(1).lower(), (m.group(2) or "").lower())
                if sec[0] == "support": support.setdefault(sec[1] or "general", []); sec = ("support", sec[1] or "general")
            elif sec and sec[0] == "support": support[sec[1]].append(l)
            elif sec and sec[0] == "main" and l.count(" / ") == 1:
                x, y = l.split(" / ", 1); mains.append((x.strip(), y.strip()))
    return support, mains


def iconlists(niche, section="icons"):
    """{theme: [objects]} from the [icons: theme] sections of seeds/typeset/<niche>.txt. Empty: the text model names icons freely."""
    f = ROOT / "seeds" / "typeset" / f"{niche}.txt"
    out, cur = {}, None
    if f.exists():
        for l in f.read_text().splitlines():
            l = l.strip()
            m = re.fullmatch(r"\[\s*(\w+)\s*(?::\s*([\w \-]+?)\s*)?\]", l)
            if m: cur = out.setdefault(m.group(2).lower(), []) if m.group(1).lower() == section and m.group(2) else None
            elif cur is not None and l and not l.startswith("#"): cur.append(l.lower())
    return out


def heroes(niche):
    """{theme: [full subjects]} from the [hero: theme] sections of the word file: what a layout with a `subject` may draw large."""
    return iconlists(niche, "hero")


def stacks(niche):
    """Four-row main phrases from the [main] section of seeds/typeset/<niche>.txt: lines written "a / b / c / d"."""
    f = ROOT / "seeds" / "typeset" / f"{niche}.txt"
    out, sec = [], ""
    if f.exists():
        for l in f.read_text().splitlines():
            l = l.strip()
            if l.startswith("["): sec = l.lower()
            elif sec.startswith("[main") and not l.startswith("#") and l.count(" / ") == 3:
                out.append(tuple(x.strip() for x in l.split(" / ")))
    return out


DATED = re.compile(r"(?i)^(est\.?|since)\s")                           # sign and crest already print "EST. 2026"
SYSTEM_HEAD = """You fill in Christmas design layouts for an Etsy shop. Each design is typeset: a few lines of words plus small flat icons.
For every design in "designs" choose the words and the icons. Reply with JSON only:
{"designs": [{"n": 1, "theme": "...", "top": "...", "part1": "...", "part2": "...", "bottom": "...", "hero_icon": "...", "side_icon": "...", "small_icons": ["...", "...", "...", "...", "..."]}]}

WORDS. Never invent or change a word: every line is copied exactly (same words, same spelling, same order) from the lists you are given.
- The main phrase is part1 + " " + part2. Take it from one of these:
    MAIN_SPLITS (when given): use an entry exactly as it is split there, "part1 / part2".
    PHRASES: one whole phrase, split in two at a natural break.
  part1: at most 12 characters. part2: at most 16 characters. Neither may be empty. No two designs may share a main phrase.
  When a design lists main_phrases_still_free_in_this_layout, its main phrase MUST be one of those (the others were made already).
"""
SYSTEM_PLAIN = """- top and bottom are each one WHOLE phrase from PHRASES, at most 26 characters each, different from each other and from the main phrase,
  and they should suit the main phrase (one theme per design: baking, Santa, cozy, family, funny...). "theme" is one word for that theme.
- Avoid reusing the same top or bottom in many designs.
"""
SYSTEM_THEMED = """- top and bottom are the small lines that back up the main phrase. Pick the ONE theme in SUPPORT that suits the main phrase, put its
  name in "theme", and take top and bottom from that theme's lines: two different lines, copied exactly.
- A line that starts with "Est." or "Since" may only be used in the poster layout (sign and crest already print EST. 2026).
- Spread the designs across the themes, and avoid using the same small line in many designs.
"""
SYSTEM_STACK = """
STACK LAYOUT. A design whose layout is "stack" has no top, part1, part2 or bottom. Give "lines": four strings, set as four rows,
small / BIG / small / HUGE. Take them from one of these:
    STACKS (when given): one entry used exactly as written, "a / b / c / d".
    PHRASES: one whole phrase cut into four parts in order: a short lead-in, the key word, short link words, the punch word.
  Limits: 16, 12, 14 and 10 characters. "theme" is one word for the mood. Its icons are three large illustrations, each named in
  2 to 5 words: hero_icon, side_icon and the first of small_icons (still list 5 in small_icons).
"""
SYSTEM_SUBJECT = """
HERO SUBJECT. For a design marked "hero_is_a_subject", hero_icon is not a small icon: it is ONE full subject that suits the main phrase,
named in 3 to 7 plain words, a character, animal, vehicle, treat or small scene ("santa claus winking with rosy cheeks", "vintage red
pickup truck carrying a tree", "cowboy boots with holly and bells"). When HERO_SUBJECTS is given, copy it exactly from the list of the
design's theme; otherwise invent it to fit the words. It is NOT taken from ICON_LISTS and is never a brand, a named character or a real
person. side_icon and small_icons stay as described (from ICON_LISTS when given).
"""
SYSTEM_LISTS = """
ICON LISTS. ICON_LISTS is given, so do not invent icons: every icon (hero_icon, side_icon and each of small_icons) is copied exactly
from the list of the design's theme. For a stack design, "theme" must be the name of one ICON_LISTS theme.
"""
SYSTEM_ICONS = """
ICONS. Each icon is one simple object that suits the design's theme, named in 1 to 3 plain words (for example: gingerbread man,
christmas tree, cocoa mug, wrapped gift, jingle bell, wreath, snow globe, sleigh, reindeer, ornament, holly sprig, rolling pin).
- hero_icon is the main object. side_icon is a different object. small_icons is a list of exactly 5 different objects.
- Objects only: no words, no people's names, no character or brand names.
- Prefer icons from ALREADY_DRAWN when they suit the theme; add new ones where the theme needs them."""


def check_spec(x, bank, used_main, entries, support=None, mains=(), template="", four=(), icons=None, hero_lists=None):
    """Errors for one design's words and icons; [] when it can be built."""
    if is_lines(template): return check_stack(x, bank, used_main, entries, four, icons)   # rev3
    from warden import check_text
    norm = lambda s: " ".join(str(s).lower().split())
    bankn = {norm(b): b for b in bank}
    errs = []
    for k in ("top", "part1", "part2", "bottom", "hero_icon", "side_icon"):
        if not isinstance(x.get(k), str) or not x[k].strip(): errs.append(f"{k} is missing")
    if errs: return errs
    main = norm(x["part1"] + " " + x["part2"])
    fixed = {norm(a + " " + b): (a, b) for a, b in mains}
    if main in fixed and (norm(x["part1"]), norm(x["part2"])) != tuple(norm(v) for v in fixed[main]):
        errs.append(f"'{x['part1']} {x['part2']}' is in MAIN_SPLITS: split it as '{fixed[main][0]} / {fixed[main][1]}'")
    elif main not in fixed and main not in bankn: errs.append(f"part1 + part2 = '{x['part1']} {x['part2']}' is not in MAIN_SPLITS or PHRASES")
    for k in ("top", "bottom"):                                           # rev3c: a small line that repeats the main phrase (seen 2026-11-06)
        if norm(x[k]) == main: errs.append(f"{k} repeats the main phrase; pick another line")
    if main in used_main: errs.append(f"main phrase '{x['part1']} {x['part2']}' is already used by another design")
    if support:
        theme = norm(x.get("theme", ""))
        if theme not in support: errs.append(f"theme '{x.get('theme')}' must be one of {sorted(support)}")
        else:
            lines = {norm(l) for l in support[theme]}
            for k in ("top", "bottom"):
                if norm(x[k]) not in lines: errs.append(f"{k} '{x[k]}' is not a line of theme '{theme}' in SUPPORT")
                elif LAYOUTS.get(template, {}).get("prints_est") and DATED.match(x[k].strip()): errs.append(f"{k} '{x[k]}': this layout already prints EST. 2026; pick another line")
    else:
        for k in ("top", "bottom"):
            if norm(x[k]) not in bankn: errs.append(f"{k} '{x[k]}' is not a whole phrase in PHRASES")
            elif norm(x[k]) == main: errs.append(f"{k} repeats the main phrase")
    if norm(x["top"]) == norm(x["bottom"]): errs.append("top and bottom are the same line")
    for k, n in LIMITS.items():
        if len(x[k].strip()) > n: errs.append(f"{k} '{x[k]}' is {len(x[k].strip())} characters, limit {n}")
    mine = (icons or {}).get(norm(x.get("theme", "")))
    theme_ = " ".join(str(x.get("theme", "")).lower().split())
    return errs + icon_errs(x, entries, set(mine) if mine else None, free_hero=bool(LAYOUTS.get(template, {}).get("subject")),
                            hero_list=set((hero_lists or {}).get(theme_, ())))


def icon_errs(x, entries, allowed=None, free_hero=False, hero_list=None):
    """free_hero: the layout wants a full subject as its hero (layouts/<name>.yaml `subject`), so hero_icon may be off the icon lists and
    longer; with hero_list (the theme's [hero] lines) it must be one of those."""
    from warden import check_text
    errs = []
    if free_hero and hero_list and " ".join(str(x.get("hero_icon", "")).lower().split()) not in hero_list:
        errs.append(f"hero_icon '{x.get('hero_icon')}' is not on this theme's HERO_SUBJECTS list. Choose from: {sorted(hero_list)}")
    if allowed is not None:                                              # Hov's list for this theme: nothing else is drawn
        off = [str(s) for s in [*([] if free_hero else [x.get("hero_icon")]), x.get("side_icon"), *(x.get("small_icons") or [])] if " ".join(str(s).lower().split()) not in allowed]
        if off: errs.append(f"not on this theme's ICON_LISTS list: {off}. Choose from: {sorted(allowed)}")
    for k in ("hero_icon", "side_icon"):
        if not isinstance(x.get(k), str) or not x[k].strip(): return [f"{k} is missing"]
    sm = x.get("small_icons")
    if not isinstance(sm, list) or len({slug(str(s)) for s in sm}) < 4: errs.append("small_icons must list 5 different objects")
    else:
        for s in [x["hero_icon"], x["side_icon"], *sm]:
            if not isinstance(s, str) or not re.fullmatch(r"[A-Za-z][A-Za-z '\-]{2,64}", s.strip()) or len(s.split()) > (8 if free_hero and s == x["hero_icon"] else 6):
                errs.append(f"icon '{s}' must be a few plain words")
            elif check_text(s, entries): errs.append(f"icon '{s}' names something on the blocklist")
        if slug(x["hero_icon"]) == slug(x["side_icon"]): errs.append("hero_icon and side_icon are the same object")
    return errs


def check_stack(x, bank, used_main, entries, four, icons=None):
    """Errors for a stack design: its four rows and its illustrations."""
    norm = lambda t: " ".join(str(t).lower().replace("\u2019", "'").split())
    ls = x.get("lines")
    if not isinstance(ls, list) or len(ls) != 4 or not all(isinstance(l, str) and l.strip() for l in ls):
        return ['"lines" must be four non-empty strings']
    errs = []; main = norm(" ".join(ls)); fixed = {norm(" ".join(f)): f for f in four}
    if main in fixed and [norm(l) for l in ls] != [norm(l) for l in fixed[main]]: errs.append(f"use the STACKS entry as it is split: {' / '.join(fixed[main])}")
    elif main not in fixed and main not in {norm(b) for b in bank}: errs.append(f"lines '{' / '.join(ls)}' are not a STACKS entry, nor one PHRASES phrase cut in four")
    if main in used_main: errs.append("this main phrase is already used by another design")
    for l, n in zip(ls, STACK_LIMITS):
        if len(l.strip()) > n: errs.append(f"row '{l}' is {len(l.strip())} characters, limit {n}")
    for i in (1, 3):                                                     # rows 2 and 4 are the big ones
        if norm(ls[i]) in ("and", "the", "to", "of", "in", "for", "a", "an", "is", "it", "or", "on", "at", "be", "by", "with"):
            errs.append(f"row {i + 1} '{ls[i]}' is set very large: it must be a key word, not a link word")
    theme = norm(x.get("theme", ""))
    if icons and theme not in icons: return errs + [f"theme '{x.get('theme')}' must be one of the ICON_LISTS themes {sorted(icons)}"]
    return errs + icon_errs(x, entries, set(icons[theme]) if icons else None)


def cmd_check(args):
    """Read-only: does every line of the niche's words fit its slot, and does every font have its letters?"""
    bank = phrases(args.niche); support, mains = wordfile(args.niche)
    bad = 0
    for f in sorted(LAYOUT_DIR.glob("*.yaml")):                        # rev3: the layout files
        if f.stem not in LAYOUTS: bad += 1; print(f"  PROBLEM  layouts/{f.name}: cannot be read")
        for e in layout_errs(LAYOUTS.get(f.stem, {})): bad += 1; print(f"  PROBLEM  layouts/{f.name}: {e}")
    print(f"layouts: {len(LAYOUTS)} ({', '.join(LAYOUTS)})")
    roles = {"small line": ("caps", "slab", "sans"), "part1": ("serif", "poster", "script"), "part2": ("script", "serif")}
    def letters(text, kind):
        return sorted({ch for r in roles[kind] for t in (text, text.upper()) for ch in t if ch != " " and ord(ch) not in face(r).tt.getBestCmap()})
    for theme, lines in support.items():
        for l in lines:
            why = ([f"{len(l)} characters, limit {LIMITS['top']}"] if len(l) > LIMITS["top"] else []) + ([f"no letter for {letters(l, 'small line')}"] if letters(l, "small line") else [])
            if why: bad += 1; print(f"  PROBLEM  [{theme}] {l!r}: {'; '.join(why)}")
    for a, b in mains:
        why = ([f"first part {len(a)} characters, limit {LIMITS['part1']}"] if len(a) > LIMITS["part1"] else []) + ([f"second part {len(b)} characters, limit {LIMITS['part2']}"] if len(b) > LIMITS["part2"] else []) \
            + ([f"no letter for {letters(a, 'part1') + letters(b, 'part2')}"] if letters(a, "part1") + letters(b, "part2") else [])
        if why: bad += 1; print(f"  PROBLEM  [main] '{a} / {b}': {'; '.join(why)}")
    def splits(ph):
        w = ph.split(); return any(len(" ".join(w[:i])) <= LIMITS["part1"] and len(" ".join(w[i:])) <= LIMITS["part2"] for i in range(1, len(w)))
    unused = [ph for ph in bank if not splits(ph)]
    print(f"{args.niche}: {sum(len(v) for v in support.values())} small lines in {len(support)} theme(s) {sorted(support)}; {len(mains)} main phrases with a fixed split; "
          f"{len(bank) - len(unused)} of {len(bank)} phrase-list lines usable as a main phrase")
    if unused: print(f"  phrase-list lines with no split that fits (never a main phrase): {unused}")
    print("check passed" if not bad else f"{bad} problem line(s): typeset will never use them until they are fixed")
    sys.exit(1 if bad else 0)


def cmd_brief(args):
    import forge
    from warden import BLOCKLIST, load_blocklist
    log = logger()
    if not forge.llama_up():
        sys.exit(f"llama-server not reachable at {forge.LLM_BASE_URL}. Start it: systemctl --user start llama-server")
    bank = phrases(args.niche); entries = load_blocklist(BLOCKLIST); support, mains = wordfile(args.niche); four = stacks(args.niche); icons = iconlists(args.niche)
    hero_lists = heroes(args.niche)
    arts = [a.strip() for a in (args.art or "").split(",") if a.strip()]   # rev3b: one or more art styles, alternating across the batch
    for a in arts: art_prompt(a)                                            # an unknown style fails here, before the text model is called
    if args.themes:                                                      # only these themes' small lines and icons are offered
        keep = {t.strip().lower() for t in args.themes.split(",")}
        support = {k: v for k, v in support.items() if k in keep}; icons = {k: v for k, v in icons.items() if k in keep}; hero_lists = {k: v for k, v in hero_lists.items() if k in keep}
    tnames, pnames = ([args.layout] if args.layout else [t for t in LAYOUTS if not LAYOUTS[t].get("on_request")]), list(PALETTES)   # rev3
    rows = any(is_lines(t) for t in tnames)
    subj = any(LAYOUTS[t].get("subject") for t in tnames)                 # a layout whose hero is a full subject, not an icon
    system = SYSTEM_HEAD + (SYSTEM_THEMED if support else SYSTEM_PLAIN) + (SYSTEM_STACK if rows else "") + SYSTEM_ICONS + (SYSTEM_SUBJECT if subj else "") + (SYSTEM_LISTS if icons else "")
    plan = [{"n": i + 1, "template": tnames[i % len(tnames)], "palette": args.palette or pnames[(i // len(tnames) + i) % len(pnames)]} for i in range(args.n)]
    drawn = sorted(p.stem.replace("-", " ") for p in ICON_DIR.glob("*.png"))
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] TYPESET brief: {args.n} design(s), niche {args.niche}, {len(bank)} phrases, {sum(len(v) for v in support.values())} small lines in {len(support)} theme(s), {len(mains)} fixed splits, {len(drawn)} icons in the library")
    made = {}                                                            # {layout: main phrases already built in an earlier batch}: not made twice
    for f in OUT.glob("*/specs.json"):
        for d in json.loads(f.read_text())["designs"]:
            if (f.parent / f"{d['n']:02d}-{slug(d['main'])}.svg").exists(): made.setdefault(d["template"], set()).add(" ".join(d["main"].lower().split()))
    def splittable(ph):                                                  # a phrase-list line the layout can set as part1 / part2
        w = ph.split(); return any(len(" ".join(w[:i])) <= LIMITS["part1"] and len(" ".join(w[i:])) <= LIMITS["part2"] for i in range(1, len(w)))
    candidates = [f"{a} / {b}" for a, b in mains] + [ph for ph in bank if splittable(ph) and " ".join(ph.lower().split()) not in {" ".join(f"{a} {b}".lower().split()) for a, b in mains}]
    def free_in(template, done):                                         # rev3c: what the model may still pick, not only what is taken
        taken = made.get(template, set()) | {" ".join(d["main"].lower().split()) for d in done.values()}
        return [c for c in candidates if " ".join(c.replace(" / ", " ").lower().split()) not in taken]
    done, errors = {}, {}
    for attempt in (1, 2, 3, 4):
        todo = [p for p in plan if p["n"] not in done]
        if not todo: break
        user = json.dumps({"designs": [{"n": p["n"], "layout": p["template"], "how_it_is_set": TEMPLATES[p["template"]],
                                        **({"main_phrases_still_free_in_this_layout": free_in(p["template"], done)} if not is_lines(p["template"]) else {}),
                                        **({"hero_is_a_subject": True} if LAYOUTS[p["template"]].get("subject") else {}),
                                        **({"fix_these_errors": errors[p["n"]]} if p["n"] in errors else {})} for p in todo],
                           "main_phrases_already_used": sorted(d["main"] for d in done.values()),
                           **({"SUPPORT": support} if support else {}), **({"MAIN_SPLITS": [f"{x} / {y}" for x, y in mains]} if mains else {}),
                           **({"STACKS": [" / ".join(f) for f in four]} if four and rows else {}), **({"ICON_LISTS": icons} if icons else {}),
                           **({"HERO_SUBJECTS": hero_lists} if hero_lists and subj else {}),
                           "PHRASES": bank, "ALREADY_DRAWN": drawn}, indent=1)
        try:
            got = forge.extract_json(forge.call_llm(system, user, 600, log)).get("designs", [])
        except Exception as e:
            log(f"    attempt {attempt} failed: {type(e).__name__}: {str(e)[:160]}"); continue
        for x in got:
            p = next((q for q in todo if q["n"] == x.get("n")), None)
            if not p or p["n"] in done: continue
            errs = check_spec(x, bank, {" ".join(d["main"].lower().split()) for d in done.values()}, entries, support, mains, p["template"], four, icons, hero_lists)
            if not errs:
                mainx = " ".join((" ".join(x["lines"]) if is_lines(p["template"]) else f"{x['part1']} {x['part2']}").lower().split())
                if mainx in made.get(p["template"], ()): errs = [f"'{mainx}' was already made in the {p['template']} layout in an earlier batch: choose another main phrase"]
            if errs:
                errors[p["n"]] = errs; log(f"    design {p['n']} attempt {attempt}: {'; '.join(errs)[:260]}"); continue
            sm = list(dict.fromkeys(str(s).strip().lower() for s in x["small_icons"]))[:5]
            words = ({"lines": [l.strip() for l in x["lines"]], "main": " ".join(l.strip() for l in x["lines"])} if is_lines(p["template"]) else
                     {"top": x["top"].strip(), "part1": x["part1"].strip(), "part2": x["part2"].strip(), "bottom": x["bottom"].strip(), "main": f"{x['part1'].strip()} {x['part2'].strip()}"})
            if LAYOUTS[p["template"]].get("finish"): words["finish"] = LAYOUTS[p["template"]]["finish"]   # rev3: the layout's finish (stack: worn)
            theme = " ".join(str(x.get("theme", "")).lower().split())
            style = (arts[(p["n"] - 1) % len(arts)] if arts else "") or (THEME_ART.get(theme, "") if is_art(p["template"]) else "")
            done[p["n"]] = {**p, **({"art_style": style} if style else {}), "palette": args.palette or THEME_PALETTE.get(theme) or p["palette"], "factory": "elanel-etsy", "niche": args.niche, "theme": theme, **words,
                            "hero_icon": x["hero_icon"].strip().lower(), "side_icon": x["side_icon"].strip().lower(), "small_icons": sm}
            log(f"    {p['n']:2} {p['template']:6} {done[p['n']]['palette']:11} {done[p['n']]['main']!r}  [{done[p['n']]['theme']}]  " + (f"rows={words['lines']}" if "lines" in words else f"top={x['top']!r} bottom={x['bottom']!r}") + f"  icons={[done[p['n']]['hero_icon'], done[p['n']]['side_icon'], *sm]}")
    day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}"                      # one folder per batch
    for suffix in "bcdefgh":                                             # rev3c: two briefs in one minute overwrote each other once (2026-11-06)
        if not (day / "specs.json").exists(): break
        day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}{suffix}"
    day.mkdir(parents=True, exist_ok=True)
    specs = [done[n] for n in sorted(done)]
    (day / "specs.json").write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "designs": specs}, indent=1))
    log(f"done: {len(specs)} ready, {args.n - len(specs)} failed -> {day / 'specs.json'}")


# ---------------------------------------------------------------- icons: render what the specs need and the library lacks
_batch = ""                                                           # rev3c: --batch <folder name> picks a batch; "" is the newest
def latest():
    if _batch:
        if not (OUT / _batch / "specs.json").exists(): sys.exit(f"no batch {_batch!r} in {OUT}")
        return OUT / _batch
    days = sorted(p for p in OUT.glob("*") if (p / "specs.json").exists())
    if not days: sys.exit("no specs yet: run `typeset.py brief` first")
    return days[-1]


def needed(specs):
    """[(kind, palette, name)]: flat icons are shared by every palette; a frame design's illustrations are drawn per palette."""
    out = []
    for d in specs:
        out += pictures_of(d)                                            # rev3: what the layout file places, nothing it never shows
    return list(dict.fromkeys(out))


def lib_file(kind, palette, name):
    return (ART_DIR / palette if kind == "art" else ICON_DIR) / f"{slug(name)}.png"


def cmd_icons(args):
    import forge
    log = logger()
    specs = json.loads((latest() / "specs.json").read_text())["designs"]
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    missing = [x for x in needed(specs) if not lib_file(*x).exists()]
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] TYPESET icons: {len(needed(specs))} needed, {len(missing)} to render (about {len(missing) * 35 // 60 + 3} min)")
    if missing and not forge.comfy_up():
        sys.exit(f"ComfyUI not reachable at {forge.COMFY_URL}")
    import subprocess                                                    # 2026-11-06: a hung llama-server kept 35 GB and the kernel killed ComfyUI twice
    if missing and subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True).returncode == 0:   # by process name: a -f match also hits any shell whose command mentions it
        sys.exit("llama-server is still running: the image model does not fit in memory beside it. Stop it: systemctl --user stop llama-server "
                 "(if the process is still there afterwards: pkill -9 -f 'llama-server -m')")
    ok = bad = 0
    w = h = ICON_PX
    for kind, palette, name in missing:
        dest = lib_file(kind, palette, name); dest.parent.mkdir(parents=True, exist_ok=True)
        for seed in (20261106, 20261107):                                # one retry with a new seed when the render is not a clean single object
            g = forge.load_graph()
            style, colors = palette.split("/") if "/" in palette else ("painted", palette)       # for art, `palette` is the library key
            g["6"]["inputs"]["text"] = (art_prompt(style) + ART_TAIL).format(what=name, colors=ART_COLORS[colors]) if kind == "art" else ICON_PROMPT.format(what=("a " + name))
            g["3"]["inputs"]["seed"] = seed
            g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = w, h
            g["60"]["inputs"]["filename_prefix"] = "typeset/icon"
            try:
                outputs, secs = forge.wait_for(forge.submit(g, f"icon-{uuid.uuid4()}"), 420, lambda *a: None)   # 25 s each, about 3 min with a model load; 1800 hid a dead ComfyUI for half an hour
                forge.fetch_images(outputs, dest.parent, slug(name))
            except Exception as e:
                log(f"  {name}: FAILED {type(e).__name__}: {str(e)[:160]}"); continue
            _icons.clear(); _art.clear()
            if (art(name, palette) if kind == "art" else icon(name, PALETTES["gingerbread"])):
                ok += 1; log(f"  {name}: ok {secs:.0f}s"); break
            log(f"  {name}: seed {seed} is not a clean single object")
        else:
            bad += 1
            dest.rename(dest.with_suffix(".rejected.png")) if dest.exists() else None
    log(f"done: {ok} rendered, {bad} failed -> {ICON_DIR}")


# ---------------------------------------------------------------- build: svg (outlined), png, preview, sheet
def cmd_build(args):
    import resvg_py
    from PIL import Image, ImageDraw, ImageFont
    log = logger()
    day = latest(); specs = json.loads((day / "specs.json").read_text())["designs"]
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] TYPESET build: {len(specs)} design(s) -> {day}")
    made = []
    for d in specs:
        t0 = time.time()
        stem = f"{d['n']:02d}-{slug(d['main'])}"
        try:
            svg = assemble(d)
            (day / f"{stem}.svg").write_text(svg)
            png = resvg_py.svg_to_bytes(svg_string=svg, width=W, skip_system_fonts=True)
            (day / f"{stem}.png").write_bytes(png)
            im = Image.open(io.BytesIO(png)).convert("RGBA")
            bg = Image.new("RGB", im.size, "white"); bg.paste(im, mask=im.split()[3]); bg.thumbnail((1400, 1400))
            bg.save(day / f"{stem}-preview.jpg", quality=90)
            lost = [n for k, pl, n in needed([d]) if not (art(n, pl) if k == "art" else icon(n, PALETTES[d["palette"]]))]
            made.append((d, stem, bg))
            log(f"  {stem}  {d['template']}/{d['palette']}  svg {len(svg) // 1024} KB  png {im.size[0]}x{im.size[1]}  {time.time() - t0:.1f}s" + (f"  NO ICON: {lost}" if lost else ""))
        except Exception as e:
            log(f"  {stem}  FAILED {type(e).__name__}: {str(e)[:200]}")
    if made:
        T, cols = 760, 4
        rows = -(-len(made) // cols)
        sheet = Image.new("RGB", (cols * (T + 20) + 20, rows * (T + 60) + 20), "#e9e9e9"); dr = ImageDraw.Draw(sheet)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
        for i, (d, stem, im) in enumerate(made):
            x, y = 20 + (i % cols) * (T + 20), 20 + (i // cols) * (T + 60)
            dr.rectangle((x, y, x + T, y + T), fill="white")
            th = im.copy(); th.thumbnail((T - 30, T - 30)); sheet.paste(th, (x + (T - th.width) // 2, y + (T - th.height) // 2))
            dr.text((x + 4, y + T + 8), f"{d['n']}. {d['template']} / {d['palette']}", fill="black", font=font)
        sheet.save(day / "sheet.jpg", quality=88)
    log(f"done: {len(made)} ready, {len(specs) - len(made)} failed -> {day}")


# ---------------------------------------------------------------- cut: files a cutting machine can use
def cut_files(d, day, stem):
    """<stem>-cut.svg (one layer per color, nothing overlapping, no stroked lines) and <stem>-cut-1color.svg (one welded shape).
    Both are traced from a 2x render of the design drawn with thicker lines, so overlapping letters are welded and every line is a
    filled shape. In the 1-color file the light icon details are holes, and a line that sits on another gets a gap around it."""
    import numpy as np, vtracer, resvg_py
    from PIL import Image, ImageFilter
    pal = PALETTES[d["palette"]]; S = CUT_SCALE
    svg = assemble(d, cut=True)
    m = re.match(r'<svg[^>]*viewBox="0 0 (\d+) (\d+)"[^>]*>', svg); w, h = int(m.group(1)), int(m.group(2)); head = m.group(0)
    def render(x):     # crisp edges: no blended edge pixels, so no hairline of a third color between two colors
        return np.asarray(Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=x, width=w * S, skip_system_fonts=True, shape_rendering="crisp_edges"))).convert("RGBA")).astype(int)
    a = render(svg); solid = a[..., 3] >= 128
    keys = ("ink", "pop", "paper")
    near = np.stack([np.abs(a[..., :3] - np.array(rgb(pal[k]))).sum(-1) for k in keys]).argmin(0)
    mask = {k: solid & (near == i) for i, k in enumerate(keys)}
    over = "".join(re.findall(r'<path[^>]*data-over="1"[^>]*/>', svg))
    shape = render(head + over + "</svg>")[..., 3] >= 128
    halo = render(head + over.replace('data-over="1"', f'stroke="#000000" stroke-width="{2 * CUT_HALO}" stroke-linejoin="round"') + "</svg>")[..., 3] >= 128
    one = ((mask["ink"] | mask["pop"]) & ~halo) | (shape & solid)
    def trace(msk, fill):
        px = np.zeros((*msk.shape, 4), "uint8"); px[msk] = (0, 0, 0, 255)
        buf = io.BytesIO(); Image.fromarray(px, "RGBA").save(buf, "PNG")
        t = vtracer.Config(mode="spline", filter_speckle=10 * S, color_precision=8, max_colors=2, optimize=2, simplify=1.0).convert_bytes(buf.getvalue())
        paths = re.findall(r"<path[^>]*/>", t)
        return "".join(re.sub(r'fill="#[0-9a-fA-F]{3,6}"', f'fill="{fill}"', q) for q in paths), sum(q.count("Z") + q.count("z") for q in paths)
    layers = [(k, *trace(mask[k], pal[k])) for k in ("pop", "ink", "paper")]
    (day / f"{stem}-cut.svg").write_text(head + "\n" + "\n".join(f'<g id="{k}" transform="scale({1 / S})">{q}</g>' for k, q, n in layers if n) + "\n</svg>")
    q1, n1 = trace(one, "#000000")
    (day / f"{stem}-cut-1color.svg").write_text(f'{head}\n<g id="cut" transform="scale({1 / S})">{q1}</g>\n</svg>')
    # how much of the 1-color shape is thinner than the minimum line: those parts are the weeding risk
    small = Image.fromarray((one[::S, ::S] * 255).astype("uint8"))
    k = CUT_MIN_LINE - 3 | 1
    opened = np.asarray(small.filter(ImageFilter.MinFilter(k)).filter(ImageFilter.MaxFilter(k))) > 127
    thin = (np.asarray(small) > 127) & ~opened
    return {"layers": {k: n for k, q, n in layers}, "pieces_1color": n1, "thin_share": round(float(thin.sum()) / max(1, int((np.asarray(small) > 127).sum())), 3)}


def cmd_cut(args):
    import resvg_py
    from PIL import Image, ImageDraw, ImageFont
    log = logger()
    day = latest(); specs = json.loads((day / "specs.json").read_text())["designs"]
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] TYPESET cut: {len(specs)} design(s) -> {day}")
    tiles = []
    for d in specs:
        t0 = time.time(); stem = f"{d['n']:02d}-{slug(d['main'])}"
        if is_art(d["template"]) or d.get("art_style"):
            log(f"  {stem}  skipped: this design has full-color pictures, which can't be cut"); continue
        try:
            r = cut_files(d, day, stem)
            ims = []
            for name in (f"{stem}-cut.svg", f"{stem}-cut-1color.svg"):
                png = resvg_py.svg_to_bytes(svg_path=str(day / name), width=900, skip_system_fonts=True, background="#ffffff")
                ims.append(Image.open(io.BytesIO(png)).convert("RGB"))
            tiles.append((d, ims))
            kb = [(day / f"{stem}{x}.svg").stat().st_size // 1024 for x in ("-cut", "-cut-1color")]
            log(f"  {stem}  layers {r['layers']}  1-color {r['pieces_1color']} pieces  thin parts {r['thin_share']:.1%}  {kb[0]} + {kb[1]} KB  {time.time() - t0:.1f}s")
        except Exception as e:
            log(f"  {stem}  FAILED {type(e).__name__}: {str(e)[:200]}")
    if tiles:
        T, cols = 620, 4                                               # each design: its layered cut file, then its 1-color file
        rows = -(-len(tiles) * 2 // cols)
        sheet = Image.new("RGB", (cols * (T + 16) + 16, rows * (T + 50) + 16), "#e9e9e9"); dr = ImageDraw.Draw(sheet)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
        for i, (d, ims) in enumerate(tiles):
            for j, im in enumerate(ims):
                n = i * 2 + j; x, y = 16 + (n % cols) * (T + 16), 16 + (n // cols) * (T + 50)
                dr.rectangle((x, y, x + T, y + T), fill="white")
                th = im.copy(); th.thumbnail((T - 24, T - 24)); sheet.paste(th, (x + (T - th.width) // 2, y + (T - th.height) // 2))
                dr.text((x + 4, y + T + 8), f"{d['n']}. {'layered by color' if j == 0 else '1 color'}", fill="black", font=font)
        sheet.save(day / "cut-sheet.jpg", quality=88)
    log(f"done: {len(tiles)} ready, {len(specs) - len(tiles)} failed -> {day}")


# ---------------------------------------------------------------- queue: hand finished designs to the factory (BENCH, then copy and drafts)
GENERIC = {"svg", "png", "file", "files", "shirt", "design", "designs", "and", "the", "a", "to", "for", "of"}   # keyword words any design matches


def design_words(d):
    """Every word a keyword could match: the main phrase, the theme, the layout and the main icon. Not the small lines or small icons:
    an ornament in a corner does not make an ornament design, and "Est. 2026" does not make a Christmas 2026 design."""
    text = " ".join([d["main"], d.get("theme", ""), d["template"], d["hero_icon"]])
    words = set(re.findall(r"[a-z0-9']+", text.lower().replace("&", " and ")))
    words |= {x[:-2] for x in words if x.endswith("'s")}                 # "santa's" also counts as "santa"
    if d.get("theme") == "nostalgia" or d.get("finish") == "worn": words |= {"retro", "vintage"}
    return words


def match_concept(d, concepts, load):
    """(concept, the keyword's own words) this design is listed under. The keyword must be an approved digital one in the design's niche
    (its `digital` flag is SCOUT's and is carried, never re-decided here). Illustrated layouts go under png keywords; flat layouts under
    svg or png keywords, svg first when two fit equally. A keyword fits when every word of its own (not the niche, not svg/png) is in the design; the most specific fit wins, then
    a fit on the design's theme, then
    the keyword with the fewest typeset designs so far, then SCOUT's opportunity. (None, []) when the niche has no keyword to use."""
    import forge
    fmts = ("png",) if is_art(d["template"]) else ("svg", "png")   # a flat design ships both an SVG and a PNG
    words, best = design_words(d), None
    for c in concepts:
        if c.get("niche") != d["niche"] or c.get("status") not in ("approved", "hov_star") or c.get("digital") is not True or forge.is_pack(c): continue
        toks = re.findall(r"[a-z0-9']+", (c.get("keyword") or "").lower())
        if not any(f in toks for f in fmts): continue
        own = [t for t in toks if t not in GENERIC and t != d["niche"]]
        if own and not set(own) <= words: continue
        on_theme = bool(set(own) & set(re.findall(r"[a-z0-9']+", (d.get("theme") or "").lower())))   # the theme outranks the layout or a stray word
        key = (len(own), on_theme, fmts[0] in toks, -load.get(c["concept_id"], 0), float(c.get("opportunity") or 0))
        if best is None or key > best[0]: best = (key, c, own)
    return (best[1], best[2]) if best else (None, [])


def cmd_queue(args):
    """Built designs -> queue/03-designs.json as cards for Hov to judge in BENCH, with their finished files already attached
    (out/files/<concept>/<variant>/ and a queue/04-files.json record), so STUDIO has nothing to do and SCRIBE and HERALD take an
    approved one from there. Nothing is sent to Etsy here. --dry-run prints the keyword matches and writes nothing."""
    import shutil
    from PIL import Image
    from queuefile import DesignsWriter, write_json_atomic
    log = logger()
    queue, out = ROOT / "queue", ROOT / "out"
    concepts = json.loads((queue / "01-concepts.json").read_text())["queue"]
    fp = queue / "04-files.json"; files = json.loads(fp.read_text()) if fp.exists() else {"generated": None, "files": []}
    load = {}
    for c in json.loads((queue / "03-designs.json").read_text())["designs"]:
        load[c["concept_id"]] = sum(1 for v in c.get("variants", []) if v.get("made_by") == "typeset" and not (v.get("files") or {}).get("bundle"))
    days = sorted(q for q in OUT.glob("*") if (q / "specs.json").exists())
    days = days if args.all else [latest()]                                 # rev3c: --batch picks one; else the newest
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] TYPESET queue: {len(days)} batch(es){' (DRY RUN)' if args.dry_run else ''}")
    w = DesignsWriter(queue / "03-designs.json"); ok = held = already = unbuilt = 0; new_files = []
    for day in days:
        sp = day / "specs.json"; j = json.loads(sp.read_text())
        for d in j["designs"]:
            stem = f"{d['n']:02d}-{slug(d['main'])}"
            if d.get("variant_id"): already += 1; continue
            if not all((day / f"{stem}{x}").exists() for x in (".svg", ".png", "-preview.jpg")):
                unbuilt += 1; continue
            c, own = match_concept(d, concepts, load)
            if not c:
                held += 1; log(f"  {day.name}/{stem}  HELD: niche {d['niche']} has no approved digital {'png' if d['template'] in ('frame', 'stack') else 'svg'} keyword"); continue
            cid = c["concept_id"]; vid = f"{cid}-typeset-{day.name}-{d['n']:02d}"; load[cid] = load.get(cid, 0) + 1
            log(f"  {day.name}/{stem}  -> '{c['keyword']}'  ({'matched on ' + ', '.join(own) if own else 'the plain keyword'})")
            if args.dry_run: ok += 1; continue
            ddir, fdir = out / "designs" / cid, out / "files" / cid / vid
            ddir.mkdir(parents=True, exist_ok=True); fdir.mkdir(parents=True, exist_ok=True)
            card = ddir / f"typeset-{day.name}-{d['n']:02d}.jpg"                  # what BENCH shows: the design on white
            shutil.copy2(day / f"{stem}-preview.jpg", card)
            copies = {"svg": ("", ".svg", "design.svg"), "print_png": ("", ".png", "design-3600.png"), "preview": ("-preview", ".jpg", "preview.jpg"),
                      "cut_svg": ("-cut", ".svg", "design-cut.svg"), "cut_1color_svg": ("-cut-1color", ".svg", "design-cut-1color.svg")}
            vfiles = {}
            for key, (tail, ext, name) in copies.items():
                src = day / f"{stem}{tail}{ext}"
                if src.exists(): shutil.copy2(src, fdir / name); vfiles[key] = str((fdir / name).relative_to(out))
            with Image.open(fdir / "design-3600.png") as im: wpx, hpx = im.size
            flat = "cut_svg" in vfiles
            pal = PALETTES[d["palette"]]
            vfiles.update({"svg_kind": "typeset" if flat else "print", "print_px": wpx, **({"colors": [pal["ink"], pal["pop"], pal["paper"]]} if flat else {})})
            rows = d["lines"] if "lines" in d else [d["top"], d["part1"], d["part2"], d["bottom"]]
            small = "" if "lines" in d else f' with the smaller lines "{d["top"]}" and "{d["bottom"]}"'
            now = datetime.now().isoformat(timespec="seconds")
            variant = {"variant_id": vid, "name": f"typeset-{d['template']}", "style": STYLE_NAMES[d["template"]], "style_id": f"typeset_{d['template']}",
                       "text_source": "typeset", "text": d["main"], "lines": rows, "finish": "typeset",
                       "brief_prompt": f'The words "{d["main"]}" set as {STYLE_NAMES[d["template"]]}{small}, with {d.get("theme") or d["niche"]} pictures: '
                                       + ", ".join(dict.fromkeys(n for k, pl, n in needed([d]))) + ".",
                       "aspect": "portrait" if hpx > wpx * 1.1 else "square", "width": wpx, "height": hpx, "file": str(card.relative_to(out)),
                       "rendered_at": now, "status": "pending_lens", "made_by": "typeset",
                       "typeset": {"batch": day.name, "n": d["n"], "template": d["template"], "palette": d["palette"], "theme": d.get("theme", ""), "keyword_matched_on": own},
                       "lens": {"score": 100, "gates": {"text": "pass", "print": "pass"}, "flags": [], "ocr": [], "by": "typeset: the words are set by code", "checked_at": now},
                       "files": vfiles}
            w.append(cid, variant, meta={"keyword": c["keyword"], "niche": c.get("niche", d["niche"]), "digital": c.get("digital")})
            new_files.append({**vfiles, "finish": "typeset", "source": str((day / f"{stem}.png").relative_to(out)), "status": "ready", "made_at": now, "made_by": "typeset",
                              "concept_id": cid, "variant_id": vid, "keyword": c["keyword"], "niche": c.get("niche", d["niche"]), "digital": c.get("digital")})
            d.update({"variant_id": vid, "concept_id": cid, "keyword": c["keyword"]}); ok += 1
        if not args.dry_run: sp.write_text(json.dumps(j, indent=1))
    if not args.dry_run and new_files:
        st = w.flush()
        have = {f["variant_id"] for f in new_files}
        files["files"] = [f for f in files["files"] if f.get("variant_id") not in have] + new_files
        files["generated"] = datetime.now().isoformat(timespec="minutes"); write_json_atomic(fp, files)
        log(f"  queue/03-designs.json: {st['appended']} card(s) added, {st['skipped_existing']} already there; queue/04-files.json: {len(new_files)} record(s)")
    log(f"done: {ok} ready, 0 failed, {held} held, {already} already queued, {unbuilt} never built -> BENCH /designs")


# ---------------------------------------------------------------- bundle: approved designs sold together
BUNDLE_ZIP_MAX = 19 * 1024 * 1024     # Etsy: 20 MB per digital file and 5 files per listing; .zip is accepted and loose .svg is not on the
BUNDLE_ZIPS_MAX = 5                   # accepted list (help.etsy.com/hc/en-us/articles/115015628347, read 2026-11-06)


def bundle_concept(niche, has_svg, concepts):
    """The approved digital bundle keyword of the niche: a plain one ("christmas png bundle"), svg-named when the bundle has SVGs."""
    nw = set(re.findall(r"[a-z0-9']+", niche.lower())); best = None
    for c in concepts:
        toks = re.findall(r"[a-z0-9']+", (c.get("keyword") or "").lower())
        if c.get("niche") != niche or c.get("status") not in ("approved", "hov_star") or c.get("digital") is not True or "bundle" not in toks: continue
        if [t for t in toks if t not in GENERIC and t not in nw and t != "bundle"]: continue     # "clipart bundle" is for picture sets
        key = (("svg" in toks) == has_svg, float(c.get("opportunity") or 0))
        if best is None or key > best[0]: best = (key, c)
    return best[1] if best else None


def cmd_bundle(args):
    """Approved typeset designs -> bundles, each one BENCH card for Hov to approve. A bundle is zip file(s) with every design in its own
    folder (flat designs: PNG, SVG and two cut files; illustrated designs: PNG), plus a collage for the listing photo.
    Bundles made: every approved flat design of the niche (--min-all or more), and every theme with --min or more approved designs.
    A group gets a new bundle only when it has none yet, or has grown by --grow designs since its last one. Nothing goes to Etsy here."""
    import shutil, zipfile
    from PIL import Image, ImageDraw, ImageFont
    from queuefile import DesignsWriter, write_json_atomic
    log = logger()
    queue, out = ROOT / "queue", ROOT / "out"
    concepts = json.loads((queue / "01-concepts.json").read_text())["queue"]
    designs = json.loads((queue / "03-designs.json").read_text())["designs"]
    mine = [(d, v) for d in designs if d.get("niche") == args.niche for v in d.get("variants", []) if v.get("made_by") == "typeset"]
    singles = [(d, v) for d, v in mine if v.get("status") == "approved" and not (v.get("files") or {}).get("bundle")]
    old = [v for d, v in mine if (v.get("files") or {}).get("bundle")]
    groups = {}
    flat = [x for x in singles if x[1]["files"].get("cut_svg")]
    if len(flat) >= args.min_all: groups["all"] = flat
    by = {}
    for x in singles: by.setdefault((x[1].get("typeset") or {}).get("theme") or "", []).append(x)
    groups.update({th: xs for th, xs in by.items() if th and len(xs) >= args.min})
    if args.theme: groups = {k: v for k, v in groups.items() if k == args.theme}
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] TYPESET bundle: niche {args.niche}, {len(singles)} approved design(s), {len(groups)} group(s) large enough{' (DRY RUN)' if args.dry_run else ''}")
    fp = queue / "04-files.json"; files = json.loads(fp.read_text()) if fp.exists() else {"generated": None, "files": []}
    w = DesignsWriter(queue / "03-designs.json"); ok = held = same = 0; new_files = []
    for group, xs in groups.items():
        xs = sorted(xs, key=lambda x: x[1]["variant_id"]); n = len(xs)
        last = max((len(v["files"]["bundle"]["members"]) for v in old if (v.get("typeset") or {}).get("group") == group), default=0)
        if last and n < last + args.grow:
            same += 1; log(f"  {group}: {n} designs, already bundled at {last} (a new bundle at {last + args.grow})"); continue
        k = sum(1 for _, v in xs if v["files"].get("cut_svg"))
        c = bundle_concept(args.niche, bool(k), concepts)
        if not c:
            held += 1; log(f"  {group}: HELD, niche {args.niche} has no approved digital bundle keyword"); continue
        cid = c["concept_id"]; bid = f"{slug(args.niche)}-{slug(group)}-{n}-designs-{datetime.now():%Y-%m-%d}"; vid = f"{cid}-typeset-bundle-{bid}"
        label = args.niche.replace("-", " ").title() if group == "all" else group.title()
        log(f"  {group}: {n} designs ({k} with SVG and cut files) -> '{c['keyword']}'  [{bid}]")
        if args.dry_run: ok += 1; continue
        ddir, fdir = out / "designs" / cid, out / "files" / cid / vid
        ddir.mkdir(parents=True, exist_ok=True); fdir.mkdir(parents=True, exist_ok=True)
        entries = []                                                          # one folder per design inside the zip
        for i, (d, v) in enumerate(xs, 1):
            f = v["files"]; base = f"{i:02d}-{slug(v['text'])}-{v['typeset']['template']}"
            kinds = [("print_png", ".png")] + ([("svg", ".svg"), ("cut_svg", "-cut-file.svg"), ("cut_1color_svg", "-cut-file-1-color.svg")] if f.get("cut_svg") else [])
            entries.append([(out / f[key], f"{base}/{base}{tail}") for key, tail in kinds if f.get(key)])
        packs, cur, size = [], [], 0
        for e in entries:
            sz = sum(q.stat().st_size for q, _ in e)
            if cur and size + sz > BUNDLE_ZIP_MAX: packs.append(cur); cur, size = [], 0
            cur += e; size += sz
        if cur: packs.append(cur)
        zips = []
        for i, pack in enumerate(packs, 1):
            zname = f"{slug(args.niche)}-{'' if group == 'all' else slug(group) + '-'}bundle-{n}-designs"     # the name the buyer downloads
            z = fdir / (f"{zname}.zip" if len(packs) == 1 else f"{zname}-part-{i}-of-{len(packs)}.zip")
            with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
                for q, arc in pack: zf.write(q, arc)
            zips.append(z)
        if len(zips) > BUNDLE_ZIPS_MAX or any(z.stat().st_size > 20 * 1024 * 1024 for z in zips):
            held += 1; log(f"    HELD: {len(zips)} zip(s), largest {max(z.stat().st_size for z in zips) / 1048576:.1f} MB: over Etsy's 5 files of 20 MB"); continue
        # the collage: a banner and every design, on a transparent ground (HERALD sets it on white and on charcoal)
        S, band = 3000, 560
        col = PALETTES["classic"] if args.niche == "christmas" else PALETTES["gingerbread"]
        canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0)); dr = ImageDraw.Draw(canvas)
        dr.rectangle((0, 0, S, band), fill=(*rgb(col["pop"]), 255))
        head = f"{n} {label.upper()} DESIGNS"; sub = "  ·  ".join((["SVG", "CUT FILES"] if k else []) + ["PNG", "BUNDLE"])
        size_ = 250
        while size_ > 90 and dr.textlength(head, font=ImageFont.truetype(str(FONT_DIR / "alfaslabone/AlfaSlabOne-Regular.ttf"), size_)) > S - 240: size_ -= 10
        f1 = ImageFont.truetype(str(FONT_DIR / "alfaslabone/AlfaSlabOne-Regular.ttf"), size_); f2 = ImageFont.truetype(str(FONT_DIR / "zillaslab/ZillaSlab-Medium.ttf"), 110)
        dr.text((S / 2, 215), head, font=f1, fill=(*rgb(col["paper"]), 255), anchor="mm"); dr.text((S / 2, 430), sub, font=f2, fill=(*rgb(col["paper"]), 255), anchor="mm")
        cols = math.ceil(math.sqrt(n)); rows = math.ceil(n / cols); cw, ch = (S - 80) / cols, (S - band - 80) / rows
        for i, (d, v) in enumerate(xs):
            with Image.open(out / v["files"]["print_png"]) as im:
                im = im.convert("RGBA"); im.thumbnail((int(cw - 50), int(ch - 50)), Image.LANCZOS)
            x0 = 40 + (i % cols) * cw + (cw - im.width) / 2; y0 = band + 40 + (i // cols) * ch + (ch - im.height) / 2
            canvas.alpha_composite(im, (int(x0), int(y0)))
        canvas.save(fdir / "bundle-3000.png")
        white = Image.new("RGB", (S, S), "white"); white.paste(canvas, mask=canvas.split()[3]); white.thumbnail((1400, 1400))
        white.save(fdir / "preview.jpg", quality=90); card = ddir / f"typeset-bundle-{bid}.jpg"; shutil.copy2(fdir / "preview.jpg", card)
        z = len(zips); rel = lambda q: str(q.relative_to(out))
        lines = [f"{z} ZIP file{'s' if z > 1 else ''} with {n} designs, each in its own folder",
                 "Every design as a PNG with a transparent background, 3600 px wide (12 in at 300 DPI)"]
        if k == n: lines.append("Every design also as an SVG vector file, an SVG cut file layered by color and an SVG cut file in one color")
        elif k: lines.append(f"{k} of the {n} designs also as an SVG vector file and two SVG cut files (layered by color, and one color)")
        texts = list(dict.fromkeys(v["text"] for _, v in xs)); now = datetime.now().isoformat(timespec="seconds")
        vfiles = {"bundle": {"count": n, "zips": [rel(q) for q in zips], "members": [v["variant_id"] for _, v in xs], "lines": lines, "svg": bool(k), "cut": k == n,
                             "formats": (["SVG (vector and cut files, layered by color)"] if k else []) + ["PNG 3600px transparent background, 300 DPI print size"],
                             "previews": [v["files"]["preview"] for _, v in xs if v["files"].get("preview")][:8]},
                  "print_png": rel(fdir / "bundle-3000.png"), "print_px": S, "preview": rel(fdir / "preview.jpg"), "svg_kind": "typeset" if k == n else "print"}
        variant = {"variant_id": vid, "name": "typeset-bundle", "style": f"bundle of {n} typeset designs", "style_id": "typeset_bundle", "text_source": "typeset",
                   "text": f"{label} bundle, {n} designs", "lines": texts, "finish": "typeset",
                   "brief_prompt": f"A bundle of {n} {args.niche.replace('-', ' ')} designs set in lettering with small pictures. The designs read: " + "; ".join(texts) + ".",
                   "aspect": "square", "width": S, "height": S, "file": str(card.relative_to(out)), "rendered_at": now, "status": "pending_lens", "made_by": "typeset",
                   "typeset": {"bundle": True, "group": group, "template": "bundle", "palette": "", "theme": "" if group == "all" else group},
                   "lens": {"score": 100, "gates": {"text": "pass", "print": "pass"}, "flags": [], "ocr": [], "by": "typeset: a bundle of approved designs", "checked_at": now},
                   "files": vfiles}
        w.append(cid, variant, meta={"keyword": c["keyword"], "niche": c.get("niche", args.niche), "digital": c.get("digital")})
        new_files.append({**vfiles, "finish": "typeset", "status": "ready", "made_at": now, "made_by": "typeset", "concept_id": cid, "variant_id": vid,
                          "keyword": c["keyword"], "niche": c.get("niche", args.niche), "digital": c.get("digital")})
        log(f"    {z} zip(s): {', '.join(f'{q.stat().st_size / 1048576:.1f} MB' for q in zips)}; collage and BENCH card written"); ok += 1
    if not args.dry_run and new_files:
        st = w.flush(); have = {f["variant_id"] for f in new_files}
        files["files"] = [f for f in files["files"] if f.get("variant_id") not in have] + new_files
        files["generated"] = datetime.now().isoformat(timespec="minutes"); write_json_atomic(fp, files)
        log(f"  queue/03-designs.json: {st['appended']} bundle card(s) added; queue/04-files.json: {len(new_files)} record(s)")
    log(f"done: {ok} ready, 0 failed, {held} held, {same} already bundled -> BENCH /designs")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("brief"); b.add_argument("--n", type=int, default=12); b.add_argument("--niche", default="christmas")
    b.add_argument("--layout", default="", choices=["", *LAYOUTS], help="only this layout (a layout marked on_request is only made when asked for)")
    b.add_argument("--palette", default="", choices=["", *PALETTES], help="only this color set")
    b.add_argument("--themes", default="", help="only these themes, comma-separated (default: all in the word file)")
    b.add_argument("--art", default="", help="draw the pictures in this art style, or alternate several: a,b (typeset's own or a prompts/styles.yaml id; a flat layout then gets no cut files)")   # rev3b
    for name in ("icons", "build", "cut"):
        sub.add_parser(name).add_argument("--batch", default="", help="this batch folder under out/typeset (default: the newest)")   # rev3c
    q = sub.add_parser("queue"); q.add_argument("--batch", default="", help="this batch folder under out/typeset (default: the newest)"); q.add_argument("--all", action="store_true", help="every batch, not only the newest"); q.add_argument("--dry-run", action="store_true")
    u = sub.add_parser("bundle"); u.add_argument("--niche", default="christmas"); u.add_argument("--theme", default="", help="only this group (a theme, or all)")
    u.add_argument("--min", type=int, default=4, help="approved designs a theme needs for a bundle"); u.add_argument("--min-all", type=int, default=8, help="approved flat designs the niche needs for its whole bundle")
    u.add_argument("--grow", type=int, default=5, help="new designs a group needs before it gets another bundle"); u.add_argument("--dry-run", action="store_true")
    c = sub.add_parser("check"); c.add_argument("--niche", default="christmas")
    args = ap.parse_args()
    global _batch; _batch = getattr(args, "batch", "") or ""             # rev3c
    {"brief": cmd_brief, "icons": cmd_icons, "build": cmd_build, "check": cmd_check, "cut": cmd_cut, "queue": cmd_queue, "bundle": cmd_bundle}[args.cmd](args)


if __name__ == "__main__":
    main()
