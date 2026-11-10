#!/usr/bin/env python3
"""
studio-rev13-2026-11-10.py
rev13 2026-11-10 00:15 PST — pipeline audit: a purged design (only a 512 px thumbnail left) is skipped, never made into print files (Medium 2); dark-check and
  dark-ok write only `files.dark_check` (Medium 3).
rev12 2026-11-08 PST — print PNGs carry 300 DPI (Hov: "Yes, fix DPI").
Elanel Agent Factory — STUDIO (Agent 6: print files, later mockups and video)
Created: 2026-10-23 07:30 PDT  (rev1 — the "files" step only)
rev11 2026-11-06 PST — the dark-background check (agents/darkcheck.py). Every file made here is measured for light specks and for a
  light background left behind; the result goes on the card and the record as `dark_check`. A file over a limit is held from Etsy by
  HERALD until Hov has looked at it on dark: `dark-ok <variant_id>` releases it. `dark-check` measures designs that already have files.
rev10 2026-11-06 PST — background removal that takes the paper grain with it (`remove_paper`). The renders sit on cream paper with grain;
  the corner flood fill left the grain as light specks, on some designs as white clouds that would print on a dark shirt. Now the paper
  color is measured on the edge ring and everything within PAPER_TOL of it that is connected to the edge is cleared, plus paper-colored
  specks. A render with an uneven edge keeps the old method. Known cost: a white outline or light streak touching the background goes too.
rev9 2026-11-06 PST — a design made by TYPESET (made_by "typeset") is skipped, also with --redo: its files are final and already attached.
rev8 2026-11-06 PST — print SVG (Hov: no cut files for now). Every rich design also gets design.svg (svg_kind "print"), traced in
  full color (PRINT_COLORS_MAX) to match the art; fidelity < PRINT_FIDELITY_MIN -> PNG only, reason on the card. Art that is black or
  white gets a 1-color file (pure #000000 / #FFFFFF) only when that is as faithful as the full trace; 1 color never takes precedence.
  Side-by-side 2026-11-06: today's 6-color cut trace and 16 colors shifted colors on shaded art. The cut trace below is unchanged and
  only runs for flat designs (FORGE_CUT_FILES=on). `test` defaults to rich.
rev7 2026-10-31 05:30 PDT — race fix: the "files" annotation on each variant is merged into a fresh read of
  03-designs.json under a lock (agents/queuefile.py) instead of rewriting the file from the copy loaded at start.
  04-files.json is STUDIO's own file and is written as before.
rev4 2026-10-24 11:30 PDT — REAL UPSCALER for raster print files. RealESRGAN_x4plus (BSD-3, xinntao; the popular
  4x-UltraSharp is CC-BY-NC and cannot touch a product that is sold) through ComfyUI's core nodes, verified in the
  ComfyUI source 2026-10-24: POST /upload/image (multipart "image", subfolder, overwrite) -> LoadImage ->
  UpscaleModelLoader -> ImageUpscaleWithModel -> SaveImage; model folder key "upscale_models", mapped through
  comfy/extra_model_paths.yaml loaded with --extra-model-paths-config (kyuz0's yaml does not map it).
  Output per rich / png-only design: design-upscaled-<W>px.png (4x, transparent, for the press; ~17 in at 300 DPI)
  and design-3600.png (downsampled, transparent, for Etsy digital files). Falls back to 2x Lanczos with a note when
  ComfyUI is unreachable or the model is missing. Runs any time: the upscaler is 64 MB and fits beside llama-server.
rev6 2026-10-24 13:20 PDT — MODEL UPSCALER REMOVED. Measured on the real box 2026-10-24 (tools/upscale_compare.py,
  tools/size_test.py): no enlarger makes a 1328 render press-grade — RealESRGAN x4plus/anime_6B/x4v3 invented texture
  (cracked denim), Lanczos was soft. A native 2048 render (FORGE rev6) plus 2x Lanczos (4096 px, 13.7 in at 300 DPI) is.
  So STUDIO's raster print files are now: design-press-<W>px.png = 2x Lanczos of the trimmed render (transparent) and
  design-3600.png = the Etsy copy (never enlarged past the press file). "upscale" in the record is always "lanczos_2x";
  press_px tells PRESS/HERALD what they really have (a legacy 1328 render gives 2656 px = 8.9 in; a 2048 render 4096).
  No ComfyUI call: STUDIO runs any time, beside llama-server. The three .pth files and comfy/extra_model_paths.yaml are gone.
rev5 2026-10-24 11:45 PDT — fix: /object_info reports V3 nodes (UpscaleModelLoader is one) as ["COMBO", {"options": [..]}]
  and legacy nodes as [[..], {}] (comfy_api/latest/_io.py add_to_dict_v1 vs server.py node_info). rev4 read element 0
  and saw the word "COMBO", so every design fell back to Lanczos on the real box. Both shapes parsed now.
rev3 2026-10-24 00:15 PDT — APPROVE MEANS SELL. rev2 threw approved designs back to FORGE when the SVG trace failed;
  Hov had approved them as PNG products. Now: PNG files always (transparent + print size); SVG when the trace passes
  the gate; a failed trace is recorded on the card as "png only" with the reason. Nothing is sent back automatically.
  If Hov wants the cut file he presses Fix -> "needs cut file (svg)" (reason needs_svg), which triggers FORGE's flat re-render.
rev2 2026-10-23 22:50 PDT — the cut-file gate. rev1 blessed a 2,452-path trace of a textured render as "ready".
  * a flat trace must come in under PATH_BUDGET paths after a second, coarser pass; otherwise the design is
    NOT ready: it is sent back to FORGE as a Fix (status fix, reason wrong_finish, note "STUDIO: ...") and FORGE
    re-renders it flat-first (rev4). BENCH shows the reason on the card. No green line for an uncuttable file.

Turns an APPROVED design (BENCH decision on a FORGE render) into shippable files:

  flat finish (svg / cut-file concepts):
      design.svg              vector trace (vtracer), transparent, palette snapped, 3-6 fills
      design-3600.png         rasterized from the SVG at 3600 px (12 in @ 300 dpi), transparent
      design-transparent.png  the render with the white background removed, original size
      preview.jpg             1000 px on white, for listings and BENCH
  rich finish (png / sublimation / DTF concepts):
      design-transparent.png  background removed, original size
      design-press-<W>px.png  2x Lanczos of the trimmed render, transparent (rev6: the press file; 4096 px from a 2048 render)
      design-3600.png         Etsy digital copy (<= 3600 px, never enlarged past the press file)
      preview.jpg

Reads:  queue/03-designs.json (variants with status approved), out/designs/<concept>/<file>.png
Writes: out/files/<concept_id>/<variant_id>/..., queue/04-files.json, annotates the variant with "files",
        out/studio-<date>.log

Deps (venv): pip install "vtracer==1.0.0a4" resvg-py pillow
  vtracer  — visioncortex VTracer 1.0.0-alpha.4, Python binding (abi3 wheel, works on 3.14)
  resvg-py — resvg SVG renderer, self-contained wheel (no system cairo)

Usage (from ~/elanel-factory, venv active):
  python3 agents/studio.py files              # every approved design without files
  python3 agents/studio.py files --redo       # rebuild files
  python3 agents/studio.py files --variant <variant_id>
  python3 agents/studio.py test <image.png> [--flat|--rich]   # try one image, writes next to it
"""

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import darkcheck                      # agents/darkcheck.py (rev11)
from queuefile import DesignsWriter   # agents/queuefile.py (rev7)

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
FILES = OUT / "files"

PRINT_PX = 3600          # 12 in at 300 dpi
PATH_BUDGET = 150        # a cut file is tens of paths; above this it is a picture, not a cut file
FIDELITY_MIN = 0.95      # fraction of pixels the SVG must reproduce (within COLOR_TOL); the clean test badge scores 0.98, a trace that lost its pearls 0.90
COLOR_TOL = 60           # per-pixel |dR|+|dG|+|dB| counted as "same"
PAPER_TOL = 24           # rev10: largest channel difference from the paper color that still counts as paper (16 keeps more light art, leaves some paper)
PAPER_EDGE_MAX = 25      # rev10: an edge ring less even than this is not paper (a full-bleed picture): the old method is used
BG_TOL = 28              # flood-fill tolerance for "white" background (model renders are not pure white)
PRINT_COLORS_MAX = 48                # rev8: full color; Hov 2026-11-06: an SVG is not reduced to the fewest colors
ONE_COLOR_SLACK = 0.01               # rev8: a black-or-white design gets 1 color only if within this of the full-color fidelity
PRINT_FIDELITY_MIN = 0.975           # rev8: measured 2026-11-06: blotchy 16-color Santa 0.965 and grey snowman 0.878 fail; good traces 0.978-0.994 pass
SVG_MAX_BYTES = 20 * 1024 * 1024     # Etsy digital file limit (HERALD skips bigger files)
SNAP_DIST = 36           # sum of |dR|+|dG|+|dB| under which two SVG fills are merged


# ---------------------------------------------------------------- helpers
def logger():
    OUT.mkdir(exist_ok=True)
    f = open(OUT / f"studio-{datetime.now():%Y-%m-%d}.log", "a")
    def log(s):
        print(s); f.write(s + "\n"); f.flush()
    return log


def read_json(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def write_json(p, data):
    tmp = p.with_suffix(".tmp"); tmp.write_text(json.dumps(data, indent=2)); tmp.replace(p)


def remove_background(img: Image.Image, tol=BG_TOL) -> Image.Image:
    """Flood-fill the near-white background from the four corners to transparent. Interior whites survive."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    for seed in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if rgba.getpixel(seed)[3] == 0:
            continue
        ImageDraw.floodfill(rgba, seed, (0, 0, 0, 0), thresh=tol)
    return rgba


def remove_paper(img: Image.Image, tol=None, speck=5) -> Image.Image:
    """rev10: the render with its paper made transparent. The paper color is the median of the 12 px edge ring; a pixel is paper when it
    is within `tol` of that color (largest channel difference) and connected to the edge through such pixels. Paper-colored specks a
    few pixels across go too; ink never does. Enclosed light areas (a cream fill inside a letter) stay. Falls back to remove_background
    when the edge is not one even color."""
    import numpy as np
    from PIL import ImageFilter
    tol = PAPER_TOL if tol is None else tol
    a = np.asarray(img.convert("RGB")).astype(int); h, w = a.shape[:2]
    ring = np.concatenate([a[:12].reshape(-1, 3), a[-12:].reshape(-1, 3), a[:, :12].reshape(-1, 3), a[:, -12:].reshape(-1, 3)])
    paper = np.median(ring, axis=0)
    if np.percentile(np.abs(ring - paper).max(-1), 90) > PAPER_EDGE_MAX:
        return remove_background(img)
    dist = np.abs(a - paper).max(-1)
    cand = Image.fromarray(np.where(dist <= tol, 255, 0).astype("uint8"), "L").copy()
    for seed in [(x, y) for x in range(0, w, 48) for y in (0, h - 1)] + [(x, y) for y in range(0, h, 48) for x in (0, w - 1)]:
        if cand.getpixel(seed) == 255:
            ImageDraw.floodfill(cand, seed, 128)
    alpha = np.where(np.array(cand) == 128, 0, 255).astype("uint8")
    kept = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.MedianFilter(speck)))
    alpha[(kept == 0) & (dist <= 110)] = 0                             # specks that are paper-like; ink is never dropped
    alpha = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.7)))
    return Image.fromarray(np.dstack([a.astype("uint8"), alpha]), "RGBA")


def trim(rgba: Image.Image, pad=24) -> Image.Image:
    bbox = rgba.getbbox()
    if not bbox:
        return rgba
    l, t, r, b = bbox
    l, t = max(0, l - pad), max(0, t - pad); r, b = min(rgba.width, r + pad), min(rgba.height, b + pad)
    return rgba.crop((l, t, r, b))


def hex_to_rgb(h):
    h = h.lstrip("#")
    if len(h) == 3: h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def snap_palette(svg: str, dist=SNAP_DIST) -> tuple[str, list[str]]:
    """Merge near-identical fills (anti-aliasing split by the tracer) into the fill with the most path area (by count)."""
    fills = re.findall(r'fill="(#[0-9a-fA-F]{3,6})"', svg)
    if not fills:
        return svg, []
    counts = {}
    for f in fills:
        counts[f.upper()] = counts.get(f.upper(), 0) + 1
    order = sorted(counts, key=lambda k: -counts[k])
    canon = {}
    for f in order:
        rgb = hex_to_rgb(f)
        for c in canon.values():
            if sum(abs(a - b) for a, b in zip(rgb, hex_to_rgb(c))) <= dist:
                canon[f] = c; break
        else:
            canon[f] = f
    def rep(m):
        return f'fill="{canon.get(m.group(1).upper(), m.group(1))}"'
    svg = re.sub(r'fill="(#[0-9a-fA-F]{3,6})"', rep, svg)
    return svg, sorted(set(canon.values()))


def vectorize(png_bytes: bytes, max_colors=6, coarse=False) -> str:
    import vtracer
    if coarse:   # second pass: drop speckle and detail, fewer colors
        cfg = vtracer.Config(mode="spline", filter_speckle=32, color_precision=5, max_colors=4, optimize=2, simplify=2.5)
    else:
        cfg = vtracer.Config(mode="spline", filter_speckle=8, color_precision=6, max_colors=max_colors, optimize=2, simplify=1.5)
    return cfg.convert_bytes(png_bytes)


def rasterize(svg: str, width: int) -> bytes:
    import resvg_py
    return resvg_py.svg_to_bytes(svg_string=svg, width=width)


def fidelity(svg: str, rgba: Image.Image) -> float:
    """How much of the source the SVG reproduces: both flattened on white, downsampled, pixel agreement ratio."""
    png = rasterize(svg, rgba.width)
    import io
    a = Image.open(io.BytesIO(png)).convert("RGBA")
    def flat(x):
        bg = Image.new("RGB", x.size, "white"); bg.paste(x, mask=x.split()[3]); return bg.resize((256, 256), Image.BILINEAR)
    A, B = flat(a), flat(rgba)
    pa, pb = A.load(), B.load(); same = 0
    for y in range(256):
        for x in range(256):
            c1, c2 = pa[x, y], pb[x, y]
            if abs(c1[0]-c2[0]) + abs(c1[1]-c2[1]) + abs(c1[2]-c2[2]) <= COLOR_TOL: same += 1
    return same / 65536


def near_bw(hexc: str) -> bool:
    """The color is already black or white (low saturation, very dark or very light). A red one-color design is not."""
    r, g, b = hex_to_rgb(hexc)
    return max(r, g, b) - min(r, g, b) <= 40 and (max(r, g, b) <= 70 or min(r, g, b) >= 200)


def print_svg(png_bytes: bytes, rgba: Image.Image, dest: Path, log) -> dict:
    """rev8: print SVG in full color (up to PRINT_COLORS_MAX), as close to the art as the tracer gets. Hov 2026-11-06: 1 color is fine
    for art that is black or white, but it never takes precedence: the 1-color trace is used only when it is as faithful as the full one."""
    import vtracer
    def trace(n):
        t0 = time.time()
        svg = vtracer.Config(mode="spline", filter_speckle=2, color_precision=8, max_colors=n, optimize=2, simplify=0.8).convert_bytes(png_bytes)
        fid = fidelity(svg, rgba)
        fills = sorted({c.upper() for c in re.findall(r'fill="(#[0-9a-fA-F]{3,6})"', svg)})
        log(f"    print svg {n:2} colors: {len(re.findall(r'<path', svg))} paths, {len(fills)} fills, fidelity {fid:.3f}, {len(svg) // 1024} KB, {time.time() - t0:.1f}s")
        return svg, fid, fills
    svg, fid, colors = trace(PRINT_COLORS_MAX)
    if fid < PRINT_FIDELITY_MIN or len(svg.encode()) > SVG_MAX_BYTES:
        return {"png_only": True, "svg_note": f"png only: print svg fidelity {fid:.2f} < {PRINT_FIDELITY_MIN} at {PRINT_COLORS_MAX} colors"
                if fid < PRINT_FIDELITY_MIN else f"png only: print svg {len(svg.encode()) // 2**20} MB is over Etsy's 20 MB"}
    one, fid1, fills1 = trace(1)                                      # black-or-white art: a clean 1-color file, if just as faithful
    if len(fills1) == 1 and near_bw(fills1[0]) and fid1 >= PRINT_FIDELITY_MIN and fid1 >= fid - ONE_COLOR_SLACK:
        r, g, b = hex_to_rgb(fills1[0])
        bw = "#000000" if 0.299 * r + 0.587 * g + 0.114 * b < 128 else "#FFFFFF"
        svg, fid, colors = re.sub(r'fill="#[0-9a-fA-F]{3,6}"', f'fill="{bw}"', one), fid1, [bw]
        log(f"    black-or-white art: 1-color svg ({bw}), fidelity {fid1:.3f} vs {PRINT_COLORS_MAX} colors")
    (dest / "design.svg").write_text(svg)
    return {"svg": rel(dest / "design.svg"), "svg_kind": "print", "colors": colors, "paths": len(re.findall(r"<path", svg)),
            "svg_kb": round(len(svg) / 1024, 1), "fidelity": round(fid, 3)}


# ---------------------------------------------------------------- raster print files (2x Lanczos; rev6)
def raster_print_files(rgba: Image.Image, dest: Path, stem: str, log) -> dict:
    """design-press-<W>px.png (2x Lanczos of the trimmed render, transparent) + design-3600.png (Etsy copy). Returns record fields."""
    t0 = time.time()
    for old in dest.glob("design-upscaled-*px.png"):   # rev4/rev5 model-upscaled files: superseded, remove
        old.unlink()
    big = rgba.resize((rgba.width * 2, rgba.height * 2), Image.LANCZOS)
    big.save(dest / f"design-press-{big.width}px.png", dpi=(300, 300))
    small = big.copy(); small.thumbnail((PRINT_PX, PRINT_PX), Image.LANCZOS)
    small.save(dest / f"design-{PRINT_PX}.png", dpi=(300, 300))
    log(f"    raster: lanczos_2x -> {big.size} ({big.width/300:.1f} in at 300 DPI) in {time.time()-t0:.1f}s; etsy copy {small.size}")
    return {"print_png": rel(dest / f"design-{PRINT_PX}.png"), "print_px": small.width,
            "press_png": rel(dest / f"design-press-{big.width}px.png"), "press_px": big.width, "upscale": "lanczos_2x"}


def preview(rgba: Image.Image, size=1000) -> Image.Image:
    bg = Image.new("RGB", rgba.size, "white"); bg.paste(rgba, mask=rgba.split()[3])
    bg.thumbnail((size, size), Image.LANCZOS)
    return bg


# ---------------------------------------------------------------- the step
def rel(p: Path) -> str:
    """Path relative to out/ when inside it (the normal case); absolute otherwise (the test command)."""
    try:
        return str(p.relative_to(OUT))
    except ValueError:
        return str(p)


def make_files(src: Path, dest: Path, finish: str, log) -> dict:
    t0 = time.time()
    dest.mkdir(parents=True, exist_ok=True)
    img = Image.open(src)
    rgba = trim(remove_paper(img))                                   # rev10
    rgba.save(dest / "design-transparent.png", dpi=(300, 300))
    out = {"finish": finish, "source": rel(src), "transparent_png": rel(dest / "design-transparent.png"),
           "size_px": list(rgba.size)}
    out["dark_check"] = darkcheck.check(rgba, dest / "on-dark.jpg")  # rev11
    if not out["dark_check"]["ok"]:
        out["dark_check"]["preview"] = rel(dest / "on-dark.jpg"); log(f"    HELD from Etsy: {out['dark_check']['why']}")
    if finish == "flat":
        buf = dest / "design-transparent.png"
        src_bytes = buf.read_bytes()
        candidates = []
        for coarse in (False, True):
            svg_c, colors_c = snap_palette(vectorize(src_bytes, coarse=coarse))
            paths_c = len(re.findall(r"<path", svg_c)); fid_c = fidelity(svg_c, rgba)
            candidates.append((coarse, svg_c, colors_c, paths_c, fid_c))
            log(f"    trace {'coarse' if coarse else 'fine  '}: {paths_c} paths, {len(colors_c)} colors, fidelity {fid_c:.3f}")
            if paths_c <= PATH_BUDGET and fid_c >= FIDELITY_MIN:
                break
        good = [c for c in candidates if c[3] <= PATH_BUDGET and c[4] >= FIDELITY_MIN]
        if good:
            _, svg, colors, paths, fid = good[0]
            out["fidelity"] = round(fid, 3)
            (dest / "design.svg").write_text(svg)
            (dest / f"design-{PRINT_PX}.png").write_bytes(rasterize(svg, PRINT_PX))
            out.update({"svg": rel(dest / "design.svg"), "svg_kind": "cut", "print_png": rel(dest / f"design-{PRINT_PX}.png"),
                        "print_px": PRINT_PX, "colors": colors, "paths": len(re.findall(r"<path", svg)), "svg_kb": round(len(svg) / 1024, 1)})
            log(f"    svg {out['svg_kb']} KB, {out['paths']} paths, {len(colors)} colors {colors}; print png {PRINT_PX}px")
        else:
            # no cut file from this render: PNG product only, say why on the card, do NOT send it back
            fine, coarse_ = candidates[0], candidates[-1]
            (dest / "design-trace-attempt.svg").write_text(fine[1])
            why = (f"trace {fine[3]} paths (budget {PATH_BUDGET}); simplified trace {coarse_[3]} paths but fidelity {coarse_[4]:.2f} < {FIDELITY_MIN}"
                   if coarse_[3] <= PATH_BUDGET else f"trace {coarse_[3]} paths after simplification (budget {PATH_BUDGET})")
            out.update(raster_print_files(rgba, dest, f"{dest.parent.name}-{dest.name}"[-60:], log))
            out.update({"png_only": True, "svg_note": "png only: " + why + "; press Fix -> 'needs cut file (svg)' for a flatter re-render"})
            log(f"    PNG ONLY: {out['svg_note']}")
    else:
        out.update(raster_print_files(rgba, dest, f"{dest.parent.name}-{dest.name}"[-60:], log))
        out.update(print_svg((dest / "design-transparent.png").read_bytes(), rgba, dest, log))   # rev8
    preview(rgba).save(dest / "preview.jpg", quality=88)
    out["preview"] = rel(dest / "preview.jpg")
    out["status"] = "ready"
    out["made_at"] = datetime.now().isoformat(timespec="seconds"); out["seconds"] = round(time.time() - t0, 1)
    return out


def cmd_files(args):
    log = logger()
    dp = QUEUE / "03-designs.json"
    designs = read_json(dp, None)
    if not designs:
        sys.exit("queue/03-designs.json not found — run FORGE first")
    fp = QUEUE / "04-files.json"
    files = read_json(fp, {"generated": None, "files": []})
    have = {f["variant_id"] for f in files["files"]}
    todo = []
    for c in designs["designs"]:
        for v in c.get("variants", []):
            if v.get("made_by") == "typeset":                     # rev9: typeset attaches its own finished files
                continue
            if v.get("status") != "approved" or not v.get("file"):
                continue
            if args.variant and v["variant_id"] != args.variant:
                continue
            if v.get("purged_at"):                                    # rev13 (audit Medium 2): `file` is a 512 px thumbnail now
                log(f"  {v['variant_id']}: SKIP, its render was purged (only a thumbnail is left); re-render it before making files"); continue
            if v["variant_id"] in have and not args.redo:
                continue
            todo.append((c, v))
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] STUDIO files: {len(todo)} approved design(s) to process")
    if not todo:
        log("nothing to do (approve designs in BENCH /designs, or --redo)"); return
    ok = fail = 0
    w = DesignsWriter(dp)                       # rev7: merge-write into 03-designs.json; `designs` is read-only from here on
    for c, v in todo:
        finish = v.get("finish") or c.get("finish") or "rich"
        log(f"  {v['variant_id']}  {v.get('name')}  finish={finish}")
        try:
            rec = make_files(OUT / v["file"], FILES / c["concept_id"] / v["variant_id"], finish, log)
            rec.update({"concept_id": c["concept_id"], "variant_id": v["variant_id"], "keyword": c.get("keyword"),
                        "niche": c.get("niche", "default"), "digital": c.get("digital", True)})
            vfiles = {k: rec[k] for k in ("svg", "svg_kind", "print_png", "transparent_png", "preview", "colors", "print_px", "paths", "png_only", "svg_note", "press_png", "press_px", "upscale", "dark_check") if k in rec}
            w.patch(c["concept_id"], v["variant_id"], files=vfiles)
            ok += 1
            log(f"    OK {rec['seconds']}s -> out/files/{c['concept_id']}/{v['variant_id']}/")
            files["files"] = [f for f in files["files"] if f["variant_id"] != v["variant_id"]] + [rec]
        except Exception as e:
            fail += 1; log(f"    FAILED {type(e).__name__}: {str(e)[:300]}")
            files["files"] = [f for f in files["files"] if f["variant_id"] != v["variant_id"]] + [
                {"concept_id": c["concept_id"], "variant_id": v["variant_id"], "status": "failed", "error": str(e)[:300]}]
        files["generated"] = datetime.now().isoformat(timespec="minutes"); write_json(fp, files); w.flush()
    log(f"done: {ok} ready, {fail} failed -> {fp}")


def cmd_dark_check(args):
    """rev11: measure the file of every approved design on a dark background, typeset's too (bundles are not measured: their designs
    are). Read-only unless --apply, which records the result on designs that have none; --all re-measures every one and keeps a release."""
    dp = QUEUE / "03-designs.json"; designs = read_json(dp, None) or sys.exit("queue/03-designs.json not found")
    fp = QUEUE / "04-files.json"; files = read_json(fp, {"generated": None, "files": []}); recs = {f["variant_id"]: f for f in files["files"]}
    w = DesignsWriter(dp); n = bad = wrote = 0
    for c in designs["designs"]:
        for v in c.get("variants", []):
            vf = v.get("files") or {}; src = vf.get("transparent_png") or vf.get("print_png")
            if v.get("status") != "approved" or not src or vf.get("bundle") or (args.variant and v["variant_id"] != args.variant):
                continue
            if not (OUT / src).exists():
                print(f"  ??    file missing: {src}"); continue
            old = vf.get("dark_check"); write = args.apply and (args.all or not old)
            dc = old if old and not args.all else darkcheck.check(OUT / src, (OUT / src).parent / "on-dark.jpg" if write else None)
            if not dc["ok"] and write:
                dc["preview"] = rel((OUT / src).parent / "on-dark.jpg")
                dc.update({k: old[k] for k in ("ok_by", "ok_at") if old and k in old})
            n += 1; bad += bool(darkcheck.held({"dark_check": dc}))
            if not dc["ok"]:
                print(f"  {'ok by ' + dc['ok_by'] if dc.get('ok_by') else 'HELD':10} specks {dc['specks']:.2%}  backdrop {dc['backdrop']:.0%}  {v['variant_id']}  {(v.get('text') or v.get('name') or '')[:40]}")
            if write:
                w.patch(c["concept_id"], v["variant_id"], files_update={"dark_check": dc}); wrote += 1   # rev13: keys only (audit Medium 3)
                if v["variant_id"] in recs: recs[v["variant_id"]]["dark_check"] = dc
    if wrote:
        w.flush(); write_json(fp, files)
    print(f"done: {n} approved design(s) measured, {bad} held, {wrote} record(s) written" + ("" if args.apply else " (nothing written; --apply records the results)"))


def cmd_dark_ok(args):
    """rev11: Hov has looked at a held design on a dark background and it is right as it is. --undo takes the release back."""
    dp = QUEUE / "03-designs.json"; designs = read_json(dp, None) or sys.exit("queue/03-designs.json not found")
    hit = next(((c, v) for c in designs["designs"] for v in c.get("variants", []) if v.get("variant_id") == args.variant_id), None)
    if not hit: sys.exit(f"{args.variant_id}: no such design")
    c, v = hit; vf = v.get("files") or {}; dc = dict(vf.get("dark_check") or {})
    if not dc: sys.exit("this design has no dark-background check on record: run studio.py dark-check --apply first")
    if dc.get("ok"): sys.exit("this design passed the check; nothing to release")
    if args.undo:
        dc.pop("ok_by", None); dc.pop("ok_at", None)
    else:
        dc["ok_by"] = "hov"; dc["ok_at"] = datetime.now().isoformat(timespec="seconds")
    w = DesignsWriter(dp); w.patch(c["concept_id"], v["variant_id"], files_update={"dark_check": dc}); w.flush()
    fp = QUEUE / "04-files.json"; files = read_json(fp, {"generated": None, "files": []})
    for f in files["files"]:
        if f.get("variant_id") == args.variant_id: f["dark_check"] = dc
    write_json(fp, files)
    print(f"{args.variant_id}: " + ("held again" if args.undo else "released; HERALD will draft it at the next publish"))


def cmd_test(args):
    log = logger()
    src = Path(args.image).resolve()
    finish = "flat" if args.flat else "rich"                         # rev8: rich (print SVG) by default
    rec = make_files(src, src.parent / (src.stem + "-files"), finish, log)
    print(json.dumps(rec, indent=2))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("files"); f.add_argument("--redo", action="store_true"); f.add_argument("--variant", default="")
    t = sub.add_parser("test"); t.add_argument("image"); t.add_argument("--flat", action="store_true"); t.add_argument("--rich", action="store_true")
    d = sub.add_parser("dark-check"); d.add_argument("--apply", action="store_true"); d.add_argument("--all", action="store_true"); d.add_argument("--variant", default="")   # rev11
    k = sub.add_parser("dark-ok"); k.add_argument("variant_id"); k.add_argument("--undo", action="store_true")                                                                # rev11
    args = ap.parse_args()
    {"files": cmd_files, "test": cmd_test, "dark-check": cmd_dark_check, "dark-ok": cmd_dark_ok}[args.cmd](args)


if __name__ == "__main__":
    main()
