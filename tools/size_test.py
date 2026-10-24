#!/usr/bin/env python3
"""
size-test-rev2-2026-10-24.py
Elanel Agent Factory — tools/size_test.py  (one-off: does a bigger native render fix the softness?)
Created: 2026-10-24 12:45 PDT   ·   rev2 12:50 PDT: look up the variant by its render file name too (rev1-era IDs lack the seed)

Re-renders ONE existing variant through FORGE's own graph (same prompt, same seed, same LoRA) at a larger size,
so the only thing that changes is the pixel count. Writes the native result and a 2x Lanczos copy for judging.
Needs the image window (llama-server stopped) exactly like forge.py render; refuses otherwise.

Usage (from ~/elanel-factory, venv active, llama-server stopped, ComfyUI up):
  python3 tools/size_test.py <variant_id | render file name, e.g. illustrative-3326298452105264.png> --size 2048
      --size N = long side in px (default 2048); the short side keeps the variant's aspect, rounded to 16
Outputs: out/compare/size-<N>/<variant_id>.png  and  out/compare/size-<N>/<variant_id>-lanczos2x.png
"""
import argparse, json, sys, time, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import forge                                   # agents/forge.py: load_graph, submit, wait_for, fetch_images, llama_up
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant_id", help="variant_id, or the render file name / path under out/designs"); ap.add_argument("--size", type=int, default=2048); ap.add_argument("--timeout", type=int, default=1200)
    a = ap.parse_args()
    designs = json.loads((ROOT / "queue" / "03-designs.json").read_text())
    key = Path(a.variant_id).name.removesuffix(".png")
    v = next((v for c in designs["designs"] for v in c.get("variants", [])
              if v["variant_id"] == a.variant_id or (v.get("file") and Path(v["file"]).stem == key)), None)
    if not v:
        sys.exit(f"{a.variant_id} matches no variant_id or render file in queue/03-designs.json")
    a.variant_id = v["variant_id"]
    if forge.llama_up():
        sys.exit("llama-server is up; this needs the image window:  systemctl --user stop llama-server")
    w0, h0 = v["width"], v["height"]
    k = a.size / max(w0, h0)
    w, h = (int(round(w0 * k / 16)) * 16, int(round(h0 * k / 16)) * 16)
    g = forge.load_graph()
    g["6"]["inputs"]["text"] = v["prompt"]
    g["3"]["inputs"]["seed"] = v["seed"]
    g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = w, h
    g["60"]["inputs"]["filename_prefix"] = f"sizetest/{a.variant_id}"
    dest = ROOT / "out" / "compare" / f"size-{a.size}"
    print(f"{a.variant_id}: {w0}x{h0} -> {w}x{h}, seed {v['seed']}  (first render after a restart includes ~150 s model load)")
    t0 = time.time()
    pid = forge.submit(g, f"sizetest-{uuid.uuid4()}")
    outputs, secs = forge.wait_for(pid, a.timeout, print)
    files = forge.fetch_images(outputs, dest, a.variant_id)
    if not files:
        sys.exit("ComfyUI finished but returned no image")
    im = Image.open(files[0]).convert("RGB")
    big = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    big.save(dest / f"{a.variant_id}-lanczos2x.png")
    print(f"rendered {im.size} in {secs:.0f}s (total {time.time()-t0:.0f}s)")
    print(f"native:    {files[0]}")
    print(f"lanczos2x: {dest / (a.variant_id + '-lanczos2x.png')}  ({big.width}px = {big.width/300:.1f} in at 300 DPI)")


if __name__ == "__main__":
    main()
