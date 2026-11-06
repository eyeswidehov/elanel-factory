#!/usr/bin/env python3
# layout_sample.py rev1 - 2026-11-06 05:40 PST
# Prototype (Hov 2026-11-06: "build a sample"): a typeset layout design. Code sets the words in real fonts (OFL fonts in
# out/layout-sample/fonts/) and arranges them; the icons are single-object renders from tools/layout_icons.py, recolored to the
# palette and traced to vector. One template ("sign": arch line, date, icon row, headline, script word, tagline, garland) and one
# word set, every line from seeds/phrases/christmas-phrases.txt. Text is live SVG text here; a sold SVG needs it as outlines (not built).
# Writes out/layout-sample/sample-1.svg, .png (transparent, 3600 px) and -preview.jpg. Nothing touches queue/.
# Usage: python3 -I tools/layout_sample.py
import io, math, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import numpy as np
import resvg_py, vtracer
from PIL import Image
import studio

OUT = ROOT / "out" / "layout-sample"
FONTS = sorted(str(p) for p in (OUT / "fonts").rglob("*.ttf"))
DARK, MID, CREAM = "#5B2A1C", "#C8873A", "#FFF7EA"
W, H = 3600, 3150

WORDS = {"arch": "BAKING SPIRITS BRIGHT", "est": ("EST.", "2026"), "headline": "COOKIES", "script": "for Santa",
         "tagline": "DEAR SANTA I CAN EXPLAIN"}


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def icon(name: str):
    """A render -> (svg paths, width, height): background removed, every pixel snapped to DARK / MID / CREAM, traced."""
    rgba = studio.trim(studio.remove_background(Image.open(OUT / "icons" / f"{name}.png"), tol=70), pad=4)   # 70: takes the soft off-white glow too
    rgba.thumbnail((900, 900), Image.LANCZOS)                       # small icons: smooth edges, a few KB each
    a = np.asarray(rgba).astype(int)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    out = np.zeros_like(a)
    out[...] = (*rgb(MID), 255)
    out[lum >= 185] = (*rgb(CREAM), 255)
    out[lum < 75] = (*rgb(DARK), 255)
    out[a[..., 3] < 128] = (0, 0, 0, 0)
    buf = io.BytesIO(); Image.fromarray(out.astype("uint8"), "RGBA").save(buf, "PNG")
    svg = vtracer.Config(mode="spline", filter_speckle=8, color_precision=8, max_colors=8, optimize=2, simplify=1.5).convert_bytes(buf.getvalue())
    pal = [DARK, MID, CREAM]
    def snap(m):
        c = rgb(m.group(1) if len(m.group(1)) == 7 else "#" + "".join(ch * 2 for ch in m.group(1)[1:]))
        return 'fill="%s"' % min(pal, key=lambda p: sum(abs(x - y) for x, y in zip(c, rgb(p))))
    paths = [re.sub(r'fill="(#[0-9a-fA-F]{3,6})"', snap, p) for p in re.findall(r"<path[^>]*/>", svg)]
    return "".join(paths), rgba.width, rgba.height


def place(name, cx, top, height):
    """The icon centered on cx, hanging down from `top`, scaled to `height`."""
    paths, w, h = icon(name)
    s = height / h
    return f'<g transform="translate({cx - w * s / 2:.1f},{top:.1f}) scale({s:.4f})">{paths}</g>'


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
        x2, y2 = cx + r * math.cos(t), cy + r * math.sin(t)
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{x2:.1f}" y2="{y2:.1f}"/>')
        bx, by = cx + 0.62 * r * math.cos(t), cy + 0.62 * r * math.sin(t)
        for d in (-1, 1):
            tt = t + d * math.pi / 4
            out.append(f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{bx + 0.32 * r * math.cos(tt):.1f}" y2="{by + 0.32 * r * math.sin(tt):.1f}"/>')
    return f'<g stroke="{color}" stroke-width="{max(6, r * 0.13):.1f}" stroke-linecap="round">{"".join(out)}</g>'


def build() -> str:
    cx = W / 2
    R, cy = 1500, 1750                                              # the arch: a circle through the top of the design
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         f'<path id="arch" d="M {cx - R} {cy} A {R} {R} 0 0 1 {cx + R} {cy}" fill="none"/>',
         f'<text font-family="Oswald" font-weight="500" font-size="185" letter-spacing="58" fill="{DARK}" text-anchor="middle">'
         f'<textPath href="#arch" startOffset="50%">{WORDS["arch"]}</textPath></text>']
    # icon row under the arch
    p += [place("milk", cx - 640, 560, 500), place("cookie", cx, 480, 600), place("milk", cx + 640, 560, 500)]
    for dx, dy, r in ((-330, 600, 46), (330, 600, 46), (-900, 760, 40), (900, 760, 40), (-345, 960, 58), (345, 960, 58)):
        p.append(snowflake(cx + dx, dy, r, DARK))
    for x, word in ((520, WORDS["est"][0]), (W - 520, WORDS["est"][1])):
        p.append(f'<text x="{x}" y="1120" font-family="Zilla Slab" font-weight="500" font-size="135" letter-spacing="34" fill="{DARK}" text-anchor="middle">{word}</text>')
    p.append(f'<g transform="translate({cx},0) scale(0.84,1) translate({-cx},0)"><text x="{cx}" y="1810" font-family="Playfair Display" font-size="740" letter-spacing="10" fill="{MID}" text-anchor="middle">{WORDS["headline"]}</text></g>')   # set narrow and tall
    p.append(f'<text x="{cx}" y="2130" font-family="Pacifico" font-size="400" fill="{DARK}" text-anchor="middle">{WORDS["script"]}</text>')
    for x in (430, 640, W - 640, W - 430):
        p.append(star(x, 2030, 62, DARK))
    p.append(f'<text x="{cx}" y="2440" font-family="Zilla Slab" font-weight="500" font-size="122" letter-spacing="40" fill="{MID}" text-anchor="middle">{WORDS["tagline"]}</text>')
    for dx, r in ((-250, 42), (0, 62), (250, 42)):
        p.append(snowflake(cx + dx, 2590, r, DARK))
    # garland: a sagging string with small icons hanging from it
    x0, x1, y0, sag = 880, W - 880, 2720, 150
    p.append(f'<path d="M {x0} {y0} Q {cx} {y0 + 2 * sag} {x1} {y0}" fill="none" stroke="{DARK}" stroke-width="9" stroke-linecap="round"/>')
    hang = ["candycane", "stocking", "cookie", "santahat", "mitten", "candycane"]
    for i, name in enumerate(hang):
        t = 0.06 + i * (0.88 / (len(hang) - 1))
        x = (1 - t) ** 2 * x0 + 2 * t * (1 - t) * cx + t ** 2 * x1
        y = (1 - t) ** 2 * y0 + 2 * t * (1 - t) * (y0 + 2 * sag) + t ** 2 * y0
        p.append(place(name, x, y - 6, 215))
    p.append("</svg>")
    return "\n".join(p)


def main():
    svg = build()
    (OUT / "sample-1.svg").write_text(svg)
    png = resvg_py.svg_to_bytes(svg_string=svg, width=W, font_files=FONTS, skip_system_fonts=True)
    (OUT / "sample-1.png").write_bytes(png)
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    bg = Image.new("RGB", im.size, "white"); bg.paste(im, mask=im.split()[3]); bg.thumbnail((1600, 1600))
    bg.save(OUT / "sample-1-preview.jpg", quality=90)
    print(f"sample-1: svg {len(svg) // 1024} KB, {len(re.findall('<path', svg))} paths, png {im.size}, fonts {len(FONTS)}")


if __name__ == "__main__":
    main()
