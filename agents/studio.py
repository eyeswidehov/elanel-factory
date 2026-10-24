#!/usr/bin/env python3
"""
studio-rev5-2026-10-24.py
Elanel Agent Factory — STUDIO (Agent 6: print files, later mockups and video)
Created: 2026-10-23 07:30 PDT  (rev1 — the "files" step only)
rev4 2026-10-24 11:30 PDT — REAL UPSCALER for raster print files. RealESRGAN_x4plus (BSD-3, xinntao; the popular
  4x-UltraSharp is CC-BY-NC and cannot touch a product that is sold) through ComfyUI's core nodes, verified in the
  ComfyUI source 2026-10-24: POST /upload/image (multipart "image", subfolder, overwrite) -> LoadImage ->
  UpscaleModelLoader -> ImageUpscaleWithModel -> SaveImage; model folder key "upscale_models", mapped through
  comfy/extra_model_paths.yaml loaded with --extra-model-paths-config (kyuz0's yaml does not map it).
  Output per rich / png-only design: design-upscaled-<W>px.png (4x, transparent, for the press; ~17 in at 300 DPI)
  and design-3600.png (downsampled, transparent, for Etsy digital files). Falls back to 2x Lanczos with a note when
  ComfyUI is unreachable or the model is missing. Runs any time: the upscaler is 64 MB and fits beside llama-server.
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
COMFY_URL = __import__("os").environ.get("COMFY_URL", "http://localhost:8188").rstrip("/")
UPSCALE_MODEL = "RealESRGAN_x4plus.pth"
PATH_BUDGET = 150        # a cut file is tens of paths; above this it is a picture, not a cut file
FIDELITY_MIN = 0.95      # fraction of pixels the SVG must reproduce (within COLOR_TOL); the clean test badge scores 0.98, a trace that lost its pearls 0.90
COLOR_TOL = 60           # per-pixel |dR|+|dG|+|dB| counted as "same"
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


# ---------------------------------------------------------------- upscaler (ComfyUI, RealESRGAN x4)
def comfy_upscale(rgba: Image.Image, stem: str, log, timeout=300) -> Image.Image | None:
    """4x upscale of the artwork (flattened on white) through ComfyUI; alpha re-derived at full size. None on any failure."""
    import io, json as _json, uuid
    try:
        import httpx
        r = httpx.get(f"{COMFY_URL}/object_info/UpscaleModelLoader", timeout=5); r.raise_for_status()
        spec = r.json()["UpscaleModelLoader"]["input"]["required"]["model_name"]
        models = spec[1].get("options", []) if isinstance(spec[0], str) else spec[0]   # V3 ["COMBO",{options}] | legacy [[..],{}]
        if UPSCALE_MODEL not in models:
            log(f"    upscale: {UPSCALE_MODEL} not in ComfyUI's upscale_models {models[:3]}; using Lanczos"); return None
        flat = Image.new("RGB", rgba.size, "white"); flat.paste(rgba, mask=rgba.split()[3])
        buf = io.BytesIO(); flat.save(buf, "PNG"); buf.seek(0)
        up = httpx.post(f"{COMFY_URL}/upload/image", files={"image": (f"{stem}.png", buf, "image/png")},
                        data={"subfolder": "elanel", "overwrite": "true"}, timeout=60); up.raise_for_status()
        name = up.json()["name"]; sub = up.json().get("subfolder", "")
        g = {"1": {"class_type": "LoadImage", "inputs": {"image": f"{sub}/{name}" if sub else name}},
             "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": UPSCALE_MODEL}},
             "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},
             "4": {"class_type": "SaveImage", "inputs": {"images": ["3", 0], "filename_prefix": f"studio/{stem}"}}}
        pr = httpx.post(f"{COMFY_URL}/prompt", json={"prompt": g, "client_id": f"studio-{uuid.uuid4()}"}, timeout=30)
        if pr.status_code != 200:
            log(f"    upscale: ComfyUI rejected graph: {pr.text[:200]}"); return None
        pid = pr.json()["prompt_id"]; t0 = time.time()
        while time.time() - t0 < timeout:
            h = httpx.get(f"{COMFY_URL}/history/{pid}", timeout=10).json()
            if pid in h:
                st = h[pid].get("status") or {}
                if st.get("status_str") == "error":
                    log(f"    upscale: ComfyUI error {_json.dumps(st.get('messages'))[:200]}"); return None
                if st.get("completed") or h[pid].get("outputs"):
                    break
            time.sleep(2)
        else:
            log("    upscale: timed out"); return None
        imgs = [im for o in h[pid]["outputs"].values() for im in o.get("images", []) if im.get("type") == "output"]
        if not imgs:
            log("    upscale: no output image"); return None
        im = imgs[0]
        v = httpx.get(f"{COMFY_URL}/view", params={"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": "output"}, timeout=120)
        v.raise_for_status()
        big = Image.open(io.BytesIO(v.content)).convert("RGB")
        return remove_background(big)
    except Exception as e:
        log(f"    upscale: {type(e).__name__}: {str(e)[:160]}; using Lanczos"); return None


def raster_print_files(rgba: Image.Image, dest: Path, stem: str, log) -> dict:
    """design-upscaled-<W>px.png (4x via model, or 2x Lanczos fallback) + design-3600.png. Returns record fields."""
    t0 = time.time()
    big = comfy_upscale(rgba, stem, log)
    method = "realesrgan_x4plus" if big is not None else "lanczos_2x"
    if big is None:
        big = rgba.resize((rgba.width * 2, rgba.height * 2), Image.LANCZOS)
    big.save(dest / f"design-upscaled-{big.width}px.png")
    small = big.copy(); small.thumbnail((PRINT_PX, PRINT_PX), Image.LANCZOS)
    small.save(dest / f"design-{PRINT_PX}.png")
    log(f"    raster: {method} -> {big.size} in {time.time()-t0:.1f}s; etsy copy {small.size}")
    return {"print_png": rel(dest / f"design-{PRINT_PX}.png"), "print_px": small.width,
            "press_png": rel(dest / f"design-upscaled-{big.width}px.png"), "press_px": big.width, "upscale": method}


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
            out.update({"svg": rel(dest / "design.svg"), "print_png": rel(dest / f"design-{PRINT_PX}.png"),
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
                        "niche": c.get("niche", "default"), "digital": c.get("digital", True)})
            v["files"] = {k: rec[k] for k in ("svg", "print_png", "transparent_png", "preview", "colors", "print_px", "paths", "png_only", "svg_note", "press_png", "press_px", "upscale") if k in rec}
            ok += 1
            log(f"    OK {rec['seconds']}s -> out/files/{c['concept_id']}/{v['variant_id']}/")
            files["files"] = [f for f in files["files"] if f["variant_id"] != v["variant_id"]] + [rec]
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
