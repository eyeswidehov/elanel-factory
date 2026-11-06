#!/usr/bin/env python3
"""
typeset-rev2-2026-11-06.py
Elanel Agent Factory — TYPESET (layout designs: words set in real fonts by code, icons from the icon library)
Created: 2026-11-06 06:20 PST  (rev1 — a batch tool)
rev2 2026-11-06 08:49 PST — wired into the factory (Hov): `queue` hands each built design to BENCH under an approved digital keyword of its
  niche, with its finished files attached (queue/03-designs.json through the lock, queue/04-files.json). FOREMAN rev7 runs brief, icons,
  build, cut and queue every night. A main phrase is not made twice in the same layout. Also since rev1: cut files, icon lists, the
  frame and stack layouts, the antique worn finish.

Why (Hov 2026-11-06): the image model cannot be trusted with lettering, and lettering was the top reject reason. Hov's reference
designs (refs/christmas/) are layouts: a few fonts and small flat icons, arranged. So here the work is split:
  words    code sets them in real fonts (fonts/, SIL OFL 1.1) and converts them to outlines; always spelled right
  icons    the image model draws ONE simple object per render; kept in out/icons/<slug>.png and reused by every later design
  layout   templates in this file (sign, crest, poster): fixed slots, each line fitted to its slot from the real letter widths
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
import io
import json
import math
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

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
}
TEMPLATES = {
    "sign":   "part1 is set BIG in tall capitals, part2 in script under it; top is an arch over the icons; bottom is a small line",
    "crest":  "a round crest: part1 in large script, part2 in capitals under it; top and bottom curve around the edge",
    "poster": "part1 in very large bold capitals, part2 in script over it; top is a small line above; bottom sits in an outlined pill",
    "frame":  "a framed card: top in script, part1 in big heavy capitals, part2 in script under it, bottom in script low in the middle. "
              "Its icons are FIVE LARGE storybook illustrations, not small icons: name each in 2 to 5 words, a cute character or treat "
              "(hero_icon is the middle one; side_icon and the first three small_icons are the other four)",
    "stack":  "four rows, small / BIG / small / HUGE, given as \"lines\" (see STACK LAYOUT); three large illustrations sit between rows 3 and 4",
}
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
ART_COLORS = {"gingerbread": "caramel, warm brown, cream and a little soft red", "retro": "red, mint green, caramel and cream",
              "evergreen": "deep green, gold, cream and a little red", "classic": "red, green, cream and black", "blush": "soft pink, rose, cream and a little gold",
              "atomic": "bubblegum pink, turquoise, cherry red, cream and a little gold"}
THEME_PALETTE = {"coquette": "blush", "western": "gingerbread", "cookie tray": "gingerbread", "kitsch mid century": "atomic", "nostalgia": "classic"}   # a theme's own color set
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


# ---------------------------------------------------------------- templates: (svg body, height)
def tpl_sign(d, pal):
    """Arch line, date, icon row, tall headline, script word, small line, garland. (refs/christmas: the bakery sign)"""
    cx = W / 2; ink, pop = pal["ink"], pal["pop"]; p = []
    R, cy = 1500, 1750
    f = face("caps"); sz = f.fit(d["top"].upper(), R * 2.0, 185, 0.31)
    path, span = f.arc(d["top"].upper(), cx, cy, R, sz, ink, 0.31)
    p.append(path)
    p += [place(d["side_icon"], pal, cx - 640, 560, 500, 420), place(d["hero_icon"], pal, cx, 480, 600, 640), place(d["side_icon"], pal, cx + 640, 560, 500, 420)]
    for dx, dy, r in ((-345, 600, 46), (345, 600, 46), (-930, 760, 40), (930, 760, 40), (-360, 980, 58), (360, 980, 58)):
        p.append(snowflake(cx + dx, dy, r, ink))
    for x, word in ((520, "EST."), (W - 520, "2026")):
        p.append(face("slab").line(word, x, 1120, 135, ink, 0.25))
    h = face("serif"); t1 = d["part1"].upper(); hs = h.fit(t1, 3000, 740, 0.012, 0.84)
    hb = 1290 + h.cap * hs
    p.append(h.line(t1, cx, hb, hs, pop, 0.012, 0.84))
    s = face("script"); ss = s.fit(d["part2"], 2100, 400)
    sb = hb + 0.8 * ss
    p.append(s.line(d["part2"], cx, sb, ss, ink, over=True))
    half = s.width(d["part2"], ss) / 2
    for k in (1, 2):                                                     # stars beside the script word, where there is room
        x = half + 170 + (k - 1) * 210
        if cx + x < W - 300:
            p += [star(cx - x, sb - 100, 62, ink), star(cx + x, sb - 100, 62, ink)]
    t = face("slab"); tb = sb + 310; bt = d["bottom"].upper(); ts = t.fit(bt, 3000, 122, 0.33)
    p.append(t.line(bt, cx, tb, ts, pop, 0.33))
    for dx, r in ((-250, 42), (0, 62), (250, 42)):
        p.append(snowflake(cx + dx, tb + 150, r, ink))
    x0, x1, y0, sag = 880, W - 880, tb + 280, 150
    p.append(f'<path d="M {x0} {y0} Q {cx} {y0 + 2 * sag} {x1} {y0}" fill="none" stroke="{ink}" stroke-width="{lw(9)}" stroke-linecap="round"/>')
    hang = (d["small_icons"] * 3)[:6]
    for i, name in enumerate(hang):
        q = 0.06 + i * (0.88 / (len(hang) - 1))
        x = (1 - q) ** 2 * x0 + 2 * q * (1 - q) * cx + q ** 2 * x1
        y = (1 - q) ** 2 * y0 + 2 * q * (1 - q) * (y0 + 2 * sag) + q ** 2 * y0
        p.append(place(name, pal, x, y - 6, 215, 230))
    return "\n".join(p), y0 + sag + 215 + 70


def tpl_crest(d, pal):
    """A round crest: curved line on top, three icons, script word, capitals, date line, curved line below. (refs/christmas: the sweatshirt)"""
    cx = W / 2; ink, pop = pal["ink"], pal["pop"]; p = []
    R, cy = 1360, 1680
    f = face("slab"); top, bot = d["top"].upper(), d["bottom"].upper()
    sz = min(f.fit(top, R * 1.9, 160, 0.26), f.fit(bot, R * 1.9, 160, 0.26))
    path, span = f.arc(top, cx, cy, R, sz, ink, 0.26); p.append(path)
    path2, span2 = f.arc(bot, cx, cy, R + f.cap * sz, sz, ink, 0.26, top=False); p.append(path2)
    for sp, sign in ((span, -1), (span2, 1)):                            # a dot at each end of both curved lines
        for side in (-1, 1):
            t = side * (sp / 2 + 0.07); rr = R + f.cap * sz / 2
            p.append(f'<circle cx="{cx + rr * math.sin(t):.1f}" cy="{cy + sign * rr * math.cos(t):.1f}" r="22" fill="{pop}"/>')
    p += [place(d["side_icon"], pal, cx - 500, 640, 420, 420), place(d["hero_icon"], pal, cx, 560, 520, 520), place(d["side_icon"], pal, cx + 500, 640, 420, 420)]
    s = face("script"); ss = s.fit(d["part1"], 2300, 620)
    sb = 1170 + 0.95 * ss
    p.append(s.line(d["part1"], cx, sb, ss, pop))
    h = face("serif"); t2 = d["part2"].upper(); hs = h.fit(t2, 2300, 420, 0.10)
    hb = sb + 0.30 * ss + h.cap * hs
    p.append(h.line(t2, cx, hb, hs, ink, 0.10, over=True))
    e = face("slab"); ey = hb + 350
    p += [e.line("EST.", cx - 480, ey, 150, ink, 0.22), e.line("2026", cx + 480, ey, 150, ink, 0.22),
          place(d["small_icons"][0], pal, cx, ey - 205, 250, 260)]
    for x in (cx - 860, cx + 860):
        p.append(snowflake(x, ey - 55, 50, pop))
    return "\n".join(p), cy + R + f.cap * sz + 130


def tpl_poster(d, pal):
    """Icons on top, a small line between rules, very large bold capitals, script over them, a pill line, a row of small icons."""
    cx = W / 2; ink, pop = pal["ink"], pal["pop"]; p = []
    sm = d["small_icons"]
    p += [place(sm[0], pal, cx - 760, 420, 380, 400), place(d["hero_icon"], pal, cx, 150, 660, 760), place(sm[1 % len(sm)], pal, cx + 760, 420, 380, 400)]
    for dx, dy, r in ((-420, 300, 44), (420, 300, 44), (-1120, 560, 38), (1120, 560, 38)):
        p.append(snowflake(cx + dx, dy, r, ink))
    f = face("sans"); top = d["top"].upper(); sz = f.fit(top, 2100, 150, 0.30); ty = 1060
    tw = f.width(top, sz, 0.30)
    p.append(f.line(top, cx, ty, sz, ink, 0.30))
    for side in (-1, 1):
        xa, xb = cx + side * (tw / 2 + 90), cx + side * 1500
        p.append(f'<line x1="{xa:.1f}" y1="{ty - f.cap * sz / 2:.1f}" x2="{xb:.1f}" y2="{ty - f.cap * sz / 2:.1f}" stroke="{ink}" stroke-width="{lw(10)}" stroke-linecap="round"/>')
        p.append(star(xb + side * 80, ty - f.cap * sz / 2, 48, ink))
    h = face("poster"); t1 = d["part1"].upper(); hs = h.fit(t1, 3100, 880, 0.02)
    hb = 1200 + h.cap * hs
    p.append(h.line(t1, cx, hb, hs, pop, 0.02))
    s = face("script"); ss = s.fit(d["part2"], 2400, 470)
    sb = hb + 0.70 * ss
    p.append(s.line(d["part2"], cx, sb, ss, ink, over=True))
    t = face("slab"); bt = d["bottom"].upper(); ts = t.fit(bt, 2400, 118, 0.28)
    tb = sb + 360; bw = t.width(bt, ts, 0.28); ph = ts * 2.1
    p.append(f'<rect x="{cx - bw / 2 - 110:.1f}" y="{tb - t.cap * ts / 2 - ph / 2:.1f}" width="{bw + 220:.1f}" height="{ph:.1f}" rx="{ph / 2:.1f}" fill="none" stroke="{ink}" stroke-width="{lw(10)}"/>')
    p.append(t.line(bt, cx, tb, ts, ink, 0.28))
    row = (sm[2:] + sm)[:4]; y = tb + ph / 2 + 60
    for i, name in enumerate(row):
        p.append(place(name, pal, cx + (i - 1.5) * 520, y, 240, 300))
    return "\n".join(p), y + 240 + 90


def tpl_frame(d, pal):
    """A framed card: script line and heavy capitals on top, five large illustrations, a script line low in the middle.
    (refs/christmas: the framed gingerbread bakery)"""
    cx = W / 2; ink, pop = pal["ink"], pal["pop"]; H = 3900; p = []
    def border(m, r, sw):                                                # a line frame with notched corners
        x0, y0, x1, y1 = m, m, W - m, H - m
        return (f'<path d="M {x0 + r} {y0} L {x1 - r} {y0} A {r} {r} 0 0 0 {x1} {y0 + r} L {x1} {y1 - r} A {r} {r} 0 0 0 {x1 - r} {y1} '
                f'L {x0 + r} {y1} A {r} {r} 0 0 0 {x0} {y1 - r} L {x0} {y0 + r} A {r} {r} 0 0 0 {x0 + r} {y0} Z" fill="none" stroke="{pop}" stroke-width="{lw(sw)}"/>')
    p += [border(80, 150, 24), border(150, 110, 9)]
    s = face("script"); ts = s.fit(d["top"], 1700, 250)
    p.append(s.line(d["top"], cx - 420, 520, ts, ink))
    h = face("black"); t1 = d["part1"].upper(); hs = h.fit(t1, 3050, 600, 0.02)
    hb = 640 + h.cap * hs
    p.append(h.line(t1, cx, hb, hs, pop, 0.02))
    ss = s.fit(d["part2"], 1500, 300); sb = hb + 0.92 * ss
    p.append(s.line(d["part2"], cx + 760, sb, ss, ink))
    arts = [d["side_icon"], *d["small_icons"]][:4]
    top_y, low_y = sb + 520, 3180
    p += [place_art(arts[0], art_key(d), pal, cx - 1090, top_y, 980, 980), place_art(arts[1], art_key(d), pal, cx + 1090, top_y, 980, 980),
          place_art(d["hero_icon"], art_key(d), pal, cx, (top_y + low_y) / 2 - 120, 1150, 1350),
          place_art(arts[2], art_key(d), pal, cx - 1090, low_y, 980, 1050), place_art(arts[3], art_key(d), pal, cx + 1090, low_y, 980, 1050)]
    words = d["bottom"].split()                                           # the low script line, on two rows when it is long
    cut_at = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:])))) if len(d["bottom"]) > 12 and len(words) > 1 else len(words)
    rows = [" ".join(words[:cut_at])] + ([" ".join(words[cut_at:])] if cut_at < len(words) else [])
    bs = min(s.fit(r, 1150, 220) for r in rows)
    for i, r in enumerate(rows):
        p.append(s.line(r, cx, low_y + 330 + i * bs * 1.25 - (len(rows) - 1) * bs * 0.6, bs, ink))
    for dx, y, r, c in ((-560, top_y - 420, 60, ink), (560, top_y - 380, 52, pop), (-1480, (top_y + low_y) / 2, 50, pop), (1480, (top_y + low_y) / 2 + 60, 58, ink),
                        (-520, low_y - 330, 48, pop), (540, low_y - 300, 56, ink), (-1500, 760, 44, ink), (1500, 800, 44, pop)):
        p.append(snowflake(cx + dx, y, r, c))
    return "\n".join(p), H


def caps(text):
    """Capitals, but a year keeps its small s: 90's, not 90'S."""
    return re.sub(r"(\d)['\u2019]S\b", r"\1's", text.upper())


def lights(p0, c0, p1, c1, p2, ink, n=4):
    """A string of colored bulbs along two sagging curves."""
    out = [f'<path d="M {p0[0]} {p0[1]} Q {c0[0]} {c0[1]} {p1[0]} {p1[1]} Q {c1[0]} {c1[1]} {p2[0]} {p2[1]}" fill="none" stroke="{ink}" stroke-width="{lw(13)}" stroke-linecap="round"/>']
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


def third(d):
    """The stack layout's third illustration: the first small icon that isn't already the first or second."""
    return next((x for x in d["small_icons"] if slug(x) not in (slug(d["hero_icon"]), slug(d["side_icon"]))), d["small_icons"][0])


def tpl_stack(d, pal):
    """Four stacked rows, small / big / small / huge, with bars beside the small ones, three illustrations in a band and a string
    of lights. (refs/christmas: the 90's design)"""
    cx = W / 2; ink, pop = pal["ink"], pal["pop"]; p = []
    l1, l2, l3, l4 = (caps(x) for x in d["lines"])
    small, heavy = face("slabx"), face("heavy")
    def ruled(text, top):                                                # a small row with two bars on each side
        sz = small.fit(text, 2000, 430, 0.03); base = top + small.cap * sz
        out = [small.line(text, cx, base, sz, pop, 0.03)]
        half = small.width(text, sz, 0.03) / 2
        for side in (-1, 1):
            xa, xb = cx + side * (half + 90), cx + side * (W / 2 - 170)
            if abs(xb - xa) > 160:
                for k in (0.30, 0.72):
                    out.append(f'<rect x="{min(xa, xb):.1f}" y="{top + small.cap * sz * k - 22:.1f}" width="{abs(xb - xa):.1f}" height="44" fill="{pop}"/>')
        return out, base
    a, b1 = ruled(l1, 230); p += a
    s2 = heavy.fit(l2, 3260, 900); b2 = b1 + 130 + heavy.cap * s2
    p.append(heavy.line(l2, cx, b2, s2, ink))
    a, b3 = ruled(l3, b2 + 130); p += a
    band = b3 + 90                                                       # the illustrations sit here and reach down over the last row
    s4 = heavy.fit(l4, 3260, 1500); b4 = band + 760 + heavy.cap * s4
    p.append(heavy.line(l4, cx, b4, s4, pop))
    top4 = band + 760; ov = 0.16 * heavy.cap * s4                         # how far the illustrations reach down into the last row
    p += [place_art(d["hero_icon"], art_key(d), pal, cx - 620, top4 + ov - 410, 1500, 820), place_art(d["side_icon"], art_key(d), pal, cx + 560, top4 + ov - 380, 1250, 760),
          place_art(third(d), art_key(d), pal, cx + 1400, top4 + ov - 400, 520, 800)]
    p.append(lights((120, top4 - 200), (700, top4 + ov * 1.5), (1700, top4 - 30), (2500, top4 - 150), (W - 120, top4 + ov * 0.6), ink))
    for dx, y, r, c in ((-1560, band + 150, 70, ink), (-1250, band + 20, 44, pop), (1120, band + 30, 52, ink), (1620, band + 950, 60, pop),
                        (-1600, b4 - 500, 66, pop), (-1560, b4 - 60, 50, ink), (1600, b4 - 160, 56, ink)):
        p.append(snowflake(cx + dx, y, r, c))
    return "\n".join(p), b4 + 190


TPL = {"sign": tpl_sign, "crest": tpl_crest, "poster": tpl_poster, "frame": tpl_frame, "stack": tpl_stack}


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
        body, h = TPL[d["template"]](d, aged(PALETTES[d["palette"]]) if old else PALETTES[d["palette"]])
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


def iconlists(niche):
    """{theme: [objects]} from the [icons: theme] sections of seeds/typeset/<niche>.txt. Empty: the text model names icons freely."""
    f = ROOT / "seeds" / "typeset" / f"{niche}.txt"
    out, cur = {}, None
    if f.exists():
        for l in f.read_text().splitlines():
            l = l.strip()
            m = re.fullmatch(r"\[\s*(\w+)\s*(?::\s*([\w \-]+?)\s*)?\]", l)
            if m: cur = out.setdefault(m.group(2).lower(), []) if m.group(1).lower() == "icons" and m.group(2) else None
            elif cur is not None and l and not l.startswith("#"): cur.append(l.lower())
    return out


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


def check_spec(x, bank, used_main, entries, support=None, mains=(), template="", four=(), icons=None):
    """Errors for one design's words and icons; [] when it can be built."""
    if template == "stack": return check_stack(x, bank, used_main, entries, four, icons)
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
    if main in used_main: errs.append(f"main phrase '{x['part1']} {x['part2']}' is already used by another design")
    if support:
        theme = norm(x.get("theme", ""))
        if theme not in support: errs.append(f"theme '{x.get('theme')}' must be one of {sorted(support)}")
        else:
            lines = {norm(l) for l in support[theme]}
            for k in ("top", "bottom"):
                if norm(x[k]) not in lines: errs.append(f"{k} '{x[k]}' is not a line of theme '{theme}' in SUPPORT")
                elif template in ("sign", "crest") and DATED.match(x[k].strip()): errs.append(f"{k} '{x[k]}': this layout already prints EST. 2026; pick another line")
    else:
        for k in ("top", "bottom"):
            if norm(x[k]) not in bankn: errs.append(f"{k} '{x[k]}' is not a whole phrase in PHRASES")
            elif norm(x[k]) == main: errs.append(f"{k} repeats the main phrase")
    if norm(x["top"]) == norm(x["bottom"]): errs.append("top and bottom are the same line")
    for k, n in LIMITS.items():
        if len(x[k].strip()) > n: errs.append(f"{k} '{x[k]}' is {len(x[k].strip())} characters, limit {n}")
    mine = (icons or {}).get(norm(x.get("theme", "")))
    return errs + icon_errs(x, entries, set(mine) if mine else None)


def icon_errs(x, entries, allowed=None):
    from warden import check_text
    errs = []
    if allowed is not None:                                              # Hov's list for this theme: nothing else is drawn
        off = [str(s) for s in [x.get("hero_icon"), x.get("side_icon"), *(x.get("small_icons") or [])] if " ".join(str(s).lower().split()) not in allowed]
        if off: errs.append(f"not on this theme's ICON_LISTS list: {off}. Choose from: {sorted(allowed)}")
    for k in ("hero_icon", "side_icon"):
        if not isinstance(x.get(k), str) or not x[k].strip(): return [f"{k} is missing"]
    sm = x.get("small_icons")
    if not isinstance(sm, list) or len({slug(str(s)) for s in sm}) < 4: errs.append("small_icons must list 5 different objects")
    else:
        for s in [x["hero_icon"], x["side_icon"], *sm]:
            if not isinstance(s, str) or not re.fullmatch(r"[A-Za-z][A-Za-z '\-]{2,48}", s.strip()) or len(s.split()) > 6:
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
    roles = {"small line": ("caps", "slab", "sans"), "part1": ("serif", "poster", "script"), "part2": ("script", "serif")}
    def letters(text, kind):
        return sorted({ch for r in roles[kind] for t in (text, text.upper()) for ch in t if ch != " " and ord(ch) not in face(r).tt.getBestCmap()})
    bad = 0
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
    if args.themes:                                                      # only these themes' small lines and icons are offered
        keep = {t.strip().lower() for t in args.themes.split(",")}
        support = {k: v for k, v in support.items() if k in keep}; icons = {k: v for k, v in icons.items() if k in keep}
    tnames, pnames = ([args.layout] if args.layout else [t for t in TEMPLATES if t not in ("frame", "stack")]), list(PALETTES)
    system = SYSTEM_HEAD + (SYSTEM_THEMED if support else SYSTEM_PLAIN) + (SYSTEM_STACK if "stack" in tnames else "") + SYSTEM_ICONS + (SYSTEM_LISTS if icons else "")
    plan = [{"n": i + 1, "template": tnames[i % len(tnames)], "palette": args.palette or pnames[(i // len(tnames) + i) % len(pnames)]} for i in range(args.n)]
    drawn = sorted(p.stem.replace("-", " ") for p in ICON_DIR.glob("*.png"))
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] TYPESET brief: {args.n} design(s), niche {args.niche}, {len(bank)} phrases, {sum(len(v) for v in support.values())} small lines in {len(support)} theme(s), {len(mains)} fixed splits, {len(drawn)} icons in the library")
    made = {}                                                            # {layout: main phrases already built in an earlier batch}: not made twice
    for f in OUT.glob("*/specs.json"):
        for d in json.loads(f.read_text())["designs"]:
            if (f.parent / f"{d['n']:02d}-{slug(d['main'])}.svg").exists(): made.setdefault(d["template"], set()).add(" ".join(d["main"].lower().split()))
    done, errors = {}, {}
    for attempt in (1, 2, 3, 4):
        todo = [p for p in plan if p["n"] not in done]
        if not todo: break
        user = json.dumps({"designs": [{"n": p["n"], "layout": p["template"], "how_it_is_set": TEMPLATES[p["template"]], "main_phrases_already_made_in_this_layout": sorted(made.get(p["template"], ())),
                                        **({"fix_these_errors": errors[p["n"]]} if p["n"] in errors else {})} for p in todo],
                           "main_phrases_already_used": sorted(d["main"] for d in done.values()),
                           **({"SUPPORT": support} if support else {}), **({"MAIN_SPLITS": [f"{x} / {y}" for x, y in mains]} if mains else {}),
                           **({"STACKS": [" / ".join(f) for f in four]} if four and "stack" in tnames else {}), **({"ICON_LISTS": icons} if icons else {}),
                           "PHRASES": bank, "ALREADY_DRAWN": drawn}, indent=1)
        try:
            got = forge.extract_json(forge.call_llm(system, user, 600, log)).get("designs", [])
        except Exception as e:
            log(f"    attempt {attempt} failed: {type(e).__name__}: {str(e)[:160]}"); continue
        for x in got:
            p = next((q for q in todo if q["n"] == x.get("n")), None)
            if not p or p["n"] in done: continue
            errs = check_spec(x, bank, {" ".join(d["main"].lower().split()) for d in done.values()}, entries, support, mains, p["template"], four, icons)
            if not errs:
                mainx = " ".join((" ".join(x["lines"]) if p["template"] == "stack" else f"{x['part1']} {x['part2']}").lower().split())
                if mainx in made.get(p["template"], ()): errs = [f"'{mainx}' was already made in the {p['template']} layout in an earlier batch: choose another main phrase"]
            if errs:
                errors[p["n"]] = errs; log(f"    design {p['n']} attempt {attempt}: {'; '.join(errs)[:260]}"); continue
            sm = list(dict.fromkeys(str(s).strip().lower() for s in x["small_icons"]))[:5]
            words = ({"lines": [l.strip() for l in x["lines"]], "main": " ".join(l.strip() for l in x["lines"]), "finish": "worn"} if p["template"] == "stack" else
                     {"top": x["top"].strip(), "part1": x["part1"].strip(), "part2": x["part2"].strip(), "bottom": x["bottom"].strip(), "main": f"{x['part1'].strip()} {x['part2'].strip()}"})
            theme = " ".join(str(x.get("theme", "")).lower().split())
            style = args.art or (THEME_ART.get(theme, "") if p["template"] in ("frame", "stack") else "")
            done[p["n"]] = {**p, **({"art_style": style} if style else {}), "palette": args.palette or THEME_PALETTE.get(theme) or p["palette"], "factory": "elanel-etsy", "niche": args.niche, "theme": theme, **words,
                            "hero_icon": x["hero_icon"].strip().lower(), "side_icon": x["side_icon"].strip().lower(), "small_icons": sm}
            log(f"    {p['n']:2} {p['template']:6} {done[p['n']]['palette']:11} {done[p['n']]['main']!r}  [{done[p['n']]['theme']}]  " + (f"rows={words['lines']}" if "lines" in words else f"top={x['top']!r} bottom={x['bottom']!r}") + f"  icons={[done[p['n']]['hero_icon'], done[p['n']]['side_icon'], *sm]}")
    day = OUT / f"{datetime.now():%Y-%m-%d-%H%M}"; day.mkdir(parents=True, exist_ok=True)      # one folder per batch
    specs = [done[n] for n in sorted(done)]
    (day / "specs.json").write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "designs": specs}, indent=1))
    log(f"done: {len(specs)} ready, {args.n - len(specs)} failed -> {day / 'specs.json'}")


# ---------------------------------------------------------------- icons: render what the specs need and the library lacks
def latest():
    days = sorted(p for p in OUT.glob("*") if (p / "specs.json").exists())
    if not days: sys.exit("no specs yet: run `typeset.py brief` first")
    return days[-1]


def needed(specs):
    """[(kind, palette, name)]: flat icons are shared by every palette; a frame design's illustrations are drawn per palette."""
    out = []
    for d in specs:
        if d["template"] == "frame": out += [("art", art_key(d), n) for n in [d["hero_icon"], d["side_icon"], *d["small_icons"][:3]]]
        elif d["template"] == "stack": out += [("art", art_key(d), n) for n in [d["hero_icon"], d["side_icon"], third(d)]]
        elif d.get("art_style"): out += [("art", art_key(d), n) for n in [d["hero_icon"], d["side_icon"], *d["small_icons"]]]   # a flat layout drawn with pictures
        else: out += [("icon", "", n) for n in [d["hero_icon"], d["side_icon"], *d["small_icons"]]]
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
            g["6"]["inputs"]["text"] = (ART_STYLES[style] + ART_TAIL).format(what=name, colors=ART_COLORS[colors]) if kind == "art" else ICON_PROMPT.format(what=("a " + name))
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
        if d["template"] in ("frame", "stack") or d.get("art_style"):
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
STYLE_NAMES = {"sign": "vintage sign lettering with small icons", "crest": "round crest lettering with small icons", "poster": "bold poster lettering with small icons",
               "frame": "framed card lettering with five illustrations", "stack": "stacked slab lettering with illustrations and string lights"}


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
    fmts = ("png",) if d["template"] in ("frame", "stack") else ("svg", "png")   # a flat design ships both an SVG and a PNG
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
    days = days if args.all else days[-1:]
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
    b.add_argument("--layout", default="", choices=["", *TEMPLATES], help="only this layout (frame and stack are only made when asked for)")
    b.add_argument("--palette", default="", choices=["", *PALETTES], help="only this color set")
    b.add_argument("--themes", default="", help="only these themes, comma-separated (default: all in the word file)")
    b.add_argument("--art", default="", choices=["", *ART_STYLES], help="draw every picture in this art style (a flat layout then gets no cut files)")
    sub.add_parser("icons"); sub.add_parser("build"); sub.add_parser("cut")
    q = sub.add_parser("queue"); q.add_argument("--all", action="store_true", help="every batch, not only the newest"); q.add_argument("--dry-run", action="store_true")
    u = sub.add_parser("bundle"); u.add_argument("--niche", default="christmas"); u.add_argument("--theme", default="", help="only this group (a theme, or all)")
    u.add_argument("--min", type=int, default=4, help="approved designs a theme needs for a bundle"); u.add_argument("--min-all", type=int, default=8, help="approved flat designs the niche needs for its whole bundle")
    u.add_argument("--grow", type=int, default=5, help="new designs a group needs before it gets another bundle"); u.add_argument("--dry-run", action="store_true")
    c = sub.add_parser("check"); c.add_argument("--niche", default="christmas")
    args = ap.parse_args()
    {"brief": cmd_brief, "icons": cmd_icons, "build": cmd_build, "check": cmd_check, "cut": cmd_cut, "queue": cmd_queue, "bundle": cmd_bundle}[args.cmd](args)


if __name__ == "__main__":
    main()
