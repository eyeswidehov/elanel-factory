#!/usr/bin/env python3
"""
studio-rev1-2026-10-23.py
Elanel Agent Factory — STUDIO (Agent 6: print files, later mockups and video)
Created: 2026-10-23 07:30 PDT  (rev1 — the "files" step only)

Turns an APPROVED design (BENCH decision on a FORGE render) into shippable files:

  flat finish (svg / cut-file concepts):
      design.svg              vector trace (vtracer), transparent, palette snapped, 3-6 fills
      design-3600.png         rasterized from the SVG at 3600 px (12 in @ 300 dpi), transparent
      design-transparent.png  the render with the white background removed, original size
      preview.jpg             1000 px on white, for listings and BENCH
  rich finish (png / sublimation / DTF concepts):
      design-transparent.png  background removed, original size
      design-2656.png         2x Lanczos upscale, transparent  (STUDIO rev2 replaces this with a real upscaler)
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

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
FILES = OUT / "files"

PRINT_PX = 3600          # 12 in at 300 dpi
BG_TOL = 28              # flood-fill tolerance for "white" background (model renders are not pure white)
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


def vectorize(png_bytes: bytes, max_colors=6) -> str:
    import vtracer
    cfg = vtracer.Config(mode="spline", filter_speckle=8, color_precision=6, max_colors=max_colors, optimize=2, simplify=1.5)
    return cfg.convert_bytes(png_bytes)


def rasterize(svg: str, width: int) -> bytes:
    import resvg_py
    return resvg_py.svg_to_bytes(svg_string=svg, width=width)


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
    rgba = trim(remove_background(img))
    rgba.save(dest / "design-transparent.png")
    out = {"finish": finish, "source": rel(src), "transparent_png": rel(dest / "design-transparent.png"),
           "size_px": list(rgba.size)}
    if finish == "flat":
        buf = dest / "design-transparent.png"
        svg = vectorize(buf.read_bytes())
        svg, colors = snap_palette(svg)
        (dest / "design.svg").write_text(svg)
        (dest / f"design-{PRINT_PX}.png").write_bytes(rasterize(svg, PRINT_PX))
        out.update({"svg": rel(dest / "design.svg"), "print_png": rel(dest / f"design-{PRINT_PX}.png"),
                    "print_px": PRINT_PX, "colors": colors, "paths": len(re.findall(r"<path", svg)), "svg_kb": round(len(svg) / 1024, 1)})
        log(f"    svg {out['svg_kb']} KB, {out['paths']} paths, {len(colors)} colors {colors}; print png {PRINT_PX}px")
    else:
        up = rgba.resize((rgba.width * 2, rgba.height * 2), Image.LANCZOS)
        up.save(dest / f"design-{up.width}.png")
        out.update({"print_png": rel(dest / f"design-{up.width}.png"), "print_px": up.width,
                    "note": "2x Lanczos; STUDIO rev2 replaces with a model upscaler"})
        log(f"    rich: transparent png {rgba.size}, 2x upscale {up.size}")
    preview(rgba).save(dest / "preview.jpg", quality=88)
    out["preview"] = rel(dest / "preview.jpg")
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
            if v.get("status") != "approved" or not v.get("file"):
                continue
            if args.variant and v["variant_id"] != args.variant:
                continue
            if v["variant_id"] in have and not args.redo:
                continue
            todo.append((c, v))
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] STUDIO files: {len(todo)} approved design(s) to process")
    if not todo:
        log("nothing to do (approve designs in BENCH /designs, or --redo)"); return
    ok = fail = 0
    for c, v in todo:
        finish = v.get("finish") or c.get("finish") or "rich"
        log(f"  {v['variant_id']}  {v.get('name')}  finish={finish}")
        try:
            rec = make_files(OUT / v["file"], FILES / c["concept_id"] / v["variant_id"], finish, log)
            rec.update({"concept_id": c["concept_id"], "variant_id": v["variant_id"], "keyword": c.get("keyword"),
                        "niche": c.get("niche", "default"), "digital": c.get("digital", True), "status": "ready"})
            v["files"] = {k: rec[k] for k in ("svg", "print_png", "transparent_png", "preview", "colors", "print_px") if k in rec}
            files["files"] = [f for f in files["files"] if f["variant_id"] != v["variant_id"]] + [rec]; ok += 1
            log(f"    OK {rec['seconds']}s -> out/files/{c['concept_id']}/{v['variant_id']}/")
        except Exception as e:
            fail += 1; log(f"    FAILED {type(e).__name__}: {str(e)[:300]}")
            files["files"] = [f for f in files["files"] if f["variant_id"] != v["variant_id"]] + [
                {"concept_id": c["concept_id"], "variant_id": v["variant_id"], "status": "failed", "error": str(e)[:300]}]
        files["generated"] = datetime.now().isoformat(timespec="minutes"); write_json(fp, files); write_json(dp, designs)
    log(f"done: {ok} ready, {fail} failed -> {fp}")


def cmd_test(args):
    log = logger()
    src = Path(args.image).resolve()
    finish = "flat" if args.flat else ("rich" if args.rich else "flat")
    rec = make_files(src, src.parent / (src.stem + "-files"), finish, log)
    print(json.dumps(rec, indent=2))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("files"); f.add_argument("--redo", action="store_true"); f.add_argument("--variant", default="")
    t = sub.add_parser("test"); t.add_argument("image"); t.add_argument("--flat", action="store_true"); t.add_argument("--rich", action="store_true")
    args = ap.parse_args()
    cmd_files(args) if args.cmd == "files" else cmd_test(args)


if __name__ == "__main__":
    main()
