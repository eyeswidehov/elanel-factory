#!/usr/bin/env python3
# dtf_halftone.py rev1 - 2026-10-30 22:45 PDT
# Hov's Photoshop DTF knockout, automated: screen the ALPHA channel (not the colors) into a round-dot halftone so every
# pixel is either fully opaque ink or fully transparent. Recipe mirrored from his steps 2026-10-30:
#   flatten on black -> grayscale -> levels (push whites) -> bitmap/halftone 300 dpi, 35 lpi, 23.5 deg, round -> paste as layer mask.
# Here: alpha = tone; levels = white_point/gamma; halftone = rotated Euclidean round-dot threshold screen; mask = new alpha.
# Usage: python3 tools/dtf_halftone.py in.png out.png [--lpi 35] [--angle 23.5] [--dpi 300] [--white-point 0.85] [--gamma 1.0]
#        [--min-partial 0.002]   (skip screening if fewer than this fraction of pixels have partial alpha; file is copied)
import argparse, sys
import numpy as np
from PIL import Image


def dot_screen_threshold(h, w, cell_px, angle_deg):
    """Threshold matrix in [0,1] for a rotated round-dot (Euclidean) screen. 0 at dot centers, 1 at cell corners."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    a = np.deg2rad(angle_deg)
    u = (xx * np.cos(a) + yy * np.sin(a)) / cell_px
    v = (-xx * np.sin(a) + yy * np.cos(a)) / cell_px
    fu = u - np.floor(u) - 0.5
    fv = v - np.floor(v) - 0.5
    t = (fu * fu + fv * fv) / 0.5          # 0 at center, 1 at corner (0.5^2+0.5^2 = 0.5)
    return np.clip(t, 0, 1)


def halftone_alpha(img: Image.Image, lpi=35.0, angle=23.5, dpi=300.0, white_point=0.85, gamma=1.0, min_partial=0.002):
    rgba = np.asarray(img.convert("RGBA")).copy()
    alpha = rgba[..., 3].astype(np.float64) / 255.0
    partial = np.mean((alpha > 0.0) & (alpha < 1.0))
    if partial < min_partial:
        return img.convert("RGBA"), {"screened": False, "partial_fraction": float(partial)}
    # levels: push whites (tone / white_point, clipped), optional gamma
    tone = np.clip(alpha / max(white_point, 1e-6), 0, 1) ** gamma
    cell = dpi / lpi
    thr = dot_screen_threshold(*alpha.shape, cell, angle)
    on = tone > thr
    rgba[..., 3] = np.where(on, 255, 0).astype(np.uint8)
    # fully transparent pixels keep no color (avoids fringe when flattened elsewhere)
    rgba[~on, :3] = rgba[~on, :3]
    return Image.fromarray(rgba, "RGBA"), {"screened": True, "partial_fraction": float(partial), "cell_px": cell,
                                           "lpi": lpi, "angle": angle, "dpi": dpi, "white_point": white_point, "gamma": gamma}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--lpi", type=float, default=35.0)
    ap.add_argument("--angle", type=float, default=23.5)
    ap.add_argument("--dpi", type=float, default=300.0)
    ap.add_argument("--white-point", type=float, default=0.85)
    ap.add_argument("--gamma", type=float, default=1.0)
    ap.add_argument("--min-partial", type=float, default=0.002)
    a = ap.parse_args()
    out, info = halftone_alpha(Image.open(a.src), a.lpi, a.angle, a.dpi, a.white_point, a.gamma, a.min_partial)
    out.save(a.dst)
    print(info)
