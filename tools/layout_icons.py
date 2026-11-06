#!/usr/bin/env python3
# layout_icons.py rev1 - 2026-11-06 05:30 PST
# Prototype (Hov 2026-11-06: "build a sample"): the image model draws ONE simple flat icon per render; tools/layout_sample.py traces
# them and sets them into a code-made layout with real fonts. Uses FORGE's graph and size as is. Nothing is written to queue/;
# renders go to out/layout-sample/icons/.
# Usage: python3 tools/layout_icons.py [name ...]
import sys, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import forge

OUT = ROOT / "out" / "layout-sample" / "icons"
ICONS = {
    "cookie": "a round chocolate chip cookie",
    "milk": "a glass milk bottle with a striped paper straw",
    "candycane": "a single candy cane",
    "stocking": "a Christmas stocking",
    "mitten": "a single winter mitten",
    "santahat": "a Santa hat",
}
PROMPT = ("A single flat vector icon of {what}. Exactly two colors: a solid caramel-brown fill with cream-white line details. "
          "No outline shading, no gradients, no shadows, no texture, no 3D. Thick simple shapes, like a rubber stamp or a clip-art icon. "
          "One object only, centered, filling about two thirds of the frame, on a pure white background. No text, no border, no other objects.")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    w, h = forge.SIZES["square"]
    for name in (sys.argv[1:] or ICONS):
        g = forge.load_graph()
        g["6"]["inputs"]["text"] = PROMPT.format(what=ICONS[name])
        g["3"]["inputs"]["seed"] = 20261106
        g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = w, h
        g["60"]["inputs"]["filename_prefix"] = "layout-sample/icon"
        pid = forge.submit(g, f"icon-{uuid.uuid4()}")
        outputs, secs = forge.wait_for(pid, 1800, lambda *a: None)
        f = forge.fetch_images(outputs, OUT, name)[0]
        print(f"{name}: {f.name} {secs:.0f}s", flush=True)


if __name__ == "__main__":
    main()
