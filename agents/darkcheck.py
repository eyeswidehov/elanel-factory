#!/usr/bin/env python3
"""
darkcheck-rev2-2026-11-09.py
rev2 2026-11-09 23:45 PST — transparent_background(): the one test for the words "transparent background" (SCRIBE, MOCKUP), audit Low 3.
Elanel Agent Factory — the dark-background check (shared helper; STUDIO, HERALD and FOREMAN use it)
Created: 2026-11-06 12:21 PST  (rev1, Hov 2026-11-06: "Yes, add the check")
A transparent design file is sold to be printed on any shirt color. Paper the background removal left behind does not show on BENCH's
white card, but prints as white haze on a dark shirt. Two things are measured on the file itself:
  specks   = share of the canvas covered by light specks: opaque, light, and gone after a 7 px median filter (paper grain left behind).
  backdrop = share of the design's outer edge (a 6 px ring on its bounding box) that is opaque and light (a whole light background left).
Measured 2026-11-06 on every approved design. 52 picture designs: files from the old background removal 18 over a limit (specks up to
2.93%); the same designs through STUDIO rev10: 49 clean (specks at most 0.20%, backdrop at most 9.9%) and 3 that keep a whole light
backdrop (specks 0.42-1.24%, backdrop 20.8-50.5%). 37 typeset designs: specks at most 0.05%, backdrop at most 0.4%.
The limits sit between the two groups. A design over a limit is HELD from Etsy until Hov has looked at it on dark:
  python3 agents/studio.py dark-ok <variant_id>     release it (the art is meant to look like that)
What it cannot see: light haze that is not speckled and does not reach the design's edge; colored leftovers.
By hand: python3 agents/darkcheck.py <file.png> [...]
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

SPECKS_MAX = 0.003       # 0.30% of the canvas in light specks (clean files: 0.20% at most; hazy files: 0.35% and up)
BACKDROP_MAX = 0.15      # 15% of the design's outer edge opaque and light (clean files: 9.9% at most; a left backdrop: 20.8% and up)
LIGHT = 170              # a pixel is light when its darkest channel is above this
DARK = (38, 38, 42)      # the background the preview is shown on


CLEAR_SHARE_MIN = 0.05  # rev2: at least 5% of the canvas fully clear ...
CLEAR_CORNERS_MIN = 2    # ... and at least 2 of the 4 corners (4 x 4 px) clear; a bundle collage's banner covers the other 2


def transparent_background(img: Image.Image) -> bool:
    """rev2 (pipeline audit Low 3): may the listing say "transparent background"? Before this, one clear pixel was enough. Measured
    2026-11-09 on the 197 approved designs with a print PNG: all pass (clear share 6.4% and up; single designs 4 corners, collages 2);
    a design on a whole paper or color rectangle has 0 clear corners and fails."""
    if img.mode != "RGBA":
        return False
    a = np.asarray(img.getchannel("A"))
    k = 4; corners = [a[:k, :k], a[:k, -k:], a[-k:, :k], a[-k:, -k:]]
    return float((a == 0).mean()) >= CLEAR_SHARE_MIN and sum((c < 8).mean() >= 0.9 for c in corners) >= CLEAR_CORNERS_MIN


def measure(img: Image.Image) -> dict:
    im = img.convert("RGBA").copy(); im.thumbnail((2048, 2048))
    a = np.asarray(im).astype(int); al = a[..., 3] > 128
    if not al.any():
        return {"specks": 0.0, "backdrop": 0.0}
    light = al & (a[..., :3].min(-1) > LIGHT)
    core = np.asarray(Image.fromarray((al * 255).astype("uint8")).filter(ImageFilter.MedianFilter(7))) > 128
    ys, xs = np.where(al); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    ring = np.concatenate([light[y0:y0 + 6, x0:x1 + 1].ravel(), light[max(y1 - 5, 0):y1 + 1, x0:x1 + 1].ravel(),
                           light[y0:y1 + 1, x0:x0 + 6].ravel(), light[y0:y1 + 1, max(x1 - 5, 0):x1 + 1].ravel()])
    return {"specks": round(float((light & ~core).mean()), 4), "backdrop": round(float(ring.mean()), 3)}


def on_dark(img: Image.Image, px=1200) -> Image.Image:
    im = img.convert("RGBA"); bg = Image.new("RGB", im.size, DARK); bg.paste(im, mask=im.split()[3]); bg.thumbnail((px, px))
    return bg


def check(src, preview_to: Path | None = None) -> dict:
    """{"specks", "backdrop", "ok", "why"} for a transparent file (a path or an image). A file over a limit also gets a picture of
    itself on a dark background at preview_to, for the person who decides."""
    img = src if isinstance(src, Image.Image) else Image.open(src)
    m = measure(img)
    why = []
    if m["specks"] > SPECKS_MAX: why.append(f"light specks on {m['specks']:.2%} of the file (limit {SPECKS_MAX:.2%})")
    if m["backdrop"] > BACKDROP_MAX: why.append(f"a light background still covers {m['backdrop']:.0%} of the design's edge (limit {BACKDROP_MAX:.0%})")
    m["ok"] = not why
    if why:
        m["why"] = "would show white on a dark shirt: " + "; ".join(why)
        if preview_to:
            on_dark(img).save(preview_to, quality=88)
    return m


def held(files: dict | None) -> str:
    """Why this design's files are held from Etsy, or "". A failed check that Hov released (ok_by) is not held."""
    dc = (files or {}).get("dark_check") or {}
    return "" if dc.get("ok", True) or dc.get("ok_by") else dc.get("why", "failed the dark-background check")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = check(p)
        print(f"{'ok  ' if r['ok'] else 'HOLD'}  specks {r['specks']:.2%}  backdrop {r['backdrop']:.0%}  {p}" + (f"\n      {r['why']}" if not r["ok"] else ""))
