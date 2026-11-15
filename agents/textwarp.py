"""
agents/textwarp.py rev1 — 2026-11-12 PST — envelope warps for set type (Hov: "Is there no way to create a feature that is able to alter text like
the attached image"; the rebel-angel reference's ANGEL stretched to fill a white wedge; "Yes, build it in").

The letters stay vector: each glyph outline is cut into short straight pieces (curves flattened), then every point is moved by where it sits
across the word (u, 0..1 left to right) and up it (v, 0 at the lowest point, 1 at the highest). The word is stretched to fill the box's width,
and its top and bottom follow the shape's edges. Used by TYPESET's `warp` layout step; no font, picture or model is needed beyond the outline.

Shapes (`amount` 0..1, how strong; `flip` mirrors left and right):
  wedge        bottom straight, the top rises left to right: letters grow from (1 - amount) of the height to all of it (the reference)
  perspective  top and bottom close in toward the right, centered (a word going away)
  arch         bottom straight, the top bows up in the middle
  valley       bottom straight, the top dips in the middle
  bulge        top and bottom bow out in the middle
  squeeze      top and bottom pinch in the middle
  flag         constant height, the word rides a wave
  rise         constant height, the whole word bends up in the middle (a smile turned over: a rainbow without rotated letters)
"""
import math

from fontTools.pens.basePen import BasePen

SHAPES = ("wedge", "perspective", "arch", "valley", "bulge", "squeeze", "flag", "rise")
STEPS = 12          # straight pieces per curve


class _Flat(BasePen):
    def __init__(self, glyphset, xf):
        super().__init__(glyphset); self.xf, self.contours, self.cur = xf, [], []

    def _moveTo(self, p): self.cur = [self.xf(p)]
    def _lineTo(self, p): self.cur.append(self.xf(p))

    def _curveToOne(self, p1, p2, p3):
        p0 = self._getCurrentPoint()
        for i in range(1, STEPS + 1):
            t = i / STEPS
            self.cur.append(self.xf(tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d for a, b, c, d in zip(p0, p1, p2, p3))))

    def _qCurveToOne(self, p1, p2):
        p0 = self._getCurrentPoint()
        for i in range(1, STEPS + 1):
            t = i / STEPS
            self.cur.append(self.xf(tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * b + t * t * c for a, b, c in zip(p0, p1, p2))))

    def _closePath(self):
        if len(self.cur) > 2: self.contours.append(self.cur)
        self.cur = []
    _endPath = _closePath


def flat_outline(face, text, spacing=0.0):
    """The text's outlines as point lists in font units (x from 0, baseline 0, y up), with kerning; face is a typeset Face."""
    x, out = 0.0, []
    for name, adv, xo, yo in face.shape(text):
        pen = _Flat(face.glyphs, lambda q, x=x, xo=xo, yo=yo: (q[0] + x + xo, q[1] + yo))
        face.glyphs[name].draw(pen); out += pen.contours
        x += adv + spacing * face.upm
    return out


def edges(shape, amount=0.6, flip=False):
    """(top(u), bottom(u)): where the letters' top and bottom sit across the word, as a share of the box height from its top (0) to its bottom (1)."""
    if shape not in SHAPES: raise ValueError(f"unknown warp shape {shape!r}; known: {', '.join(SHAPES)}")
    a = max(0.0, min(0.95, float(amount)))
    s = lambda u: math.sin(math.pi * u)
    f = {
        "wedge":       (lambda u: a * (1 - u),                       lambda u: 1.0),
        "perspective": (lambda u: a / 2 * u,                         lambda u: 1 - a / 2 * u),
        "arch":        (lambda u: a * (1 - s(u)),                    lambda u: 1.0),
        "valley":      (lambda u: a * s(u),                          lambda u: 1.0),
        "bulge":       (lambda u: a / 2 * (1 - s(u)),                lambda u: 1 - a / 2 * (1 - s(u))),
        "squeeze":     (lambda u: a / 2 * s(u),                      lambda u: 1 - a / 2 * s(u)),
        "flag":        (lambda u: a / 2 * (1 + math.sin(2 * math.pi * u)), lambda u: 1 - a / 2 * (1 - math.sin(2 * math.pi * u))),
        "rise":        (lambda u: a * (1 - s(u)),                    lambda u: 1 - a * s(u)),
    }[shape]
    if flip: return (lambda u: f[0](1 - u)), (lambda u: f[1](1 - u))
    return f


def warp_svg(face, text, x0, x1, top, bottom, shape, amount=0.6, flip=False, spacing=0.0, fill="#000000"):
    """One <path> with the text stretched across x0..x1 and its top and bottom on the shape's edges inside top..bottom (SVG units, y down)."""
    cs = flat_outline(face, text, spacing)
    if not cs: return ""
    xs = [p[0] for c in cs for p in c]; ys = [p[1] for c in cs for p in c]
    lo, hi, xmin, xmax = min(ys), max(ys), min(xs), max(xs)
    tf, bf = edges(shape, amount, flip); H = bottom - top
    def mv(p):
        u = (p[0] - xmin) / (xmax - xmin); v = (p[1] - lo) / (hi - lo)
        yt, yb = top + tf(u) * H, top + bf(u) * H
        return x0 + (x1 - x0) * u, yb + (yt - yb) * v
    d = " ".join("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in map(mv, c)) + "Z" for c in cs)
    return f'<path d="{d}" fill="{fill}"/>'


def block_svg(x0, x1, top, bottom, shape, amount=0.6, flip=False, pad=0.0, fill="#ffffff", n=48):
    """The shape itself, filled: the area between its two edges, grown by `pad` (for the white wedge behind the reference's word)."""
    tf, bf = edges(shape, amount, flip); H = bottom - top
    us = [i / n for i in range(n + 1)]
    xs = [x0 - pad + (x1 - x0 + 2 * pad) * u for u in us]
    upper = [(x, top + tf(u) * H - pad) for x, u in zip(xs, us)]
    lower = [(x, top + bf(u) * H + pad) for x, u in reversed(list(zip(xs, us)))]
    if shape == "wedge" and amount >= 0.95:                         # a true triangle: start the top edge at the bottom corner
        upper[0] = (upper[0][0], top + H + pad)
    return '<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in upper + lower) + f'" fill="{fill}"/>'
