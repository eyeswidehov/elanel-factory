#!/usr/bin/env python3
# extract_mock_bases.py rev1 - 2026-11-08 PST
# Turns Hov's layered PSD mock-ups (catalog/blanks/psd/) into plain files agents/mockdeck.py can use without psd-tools:
#   catalog/blanks/bases/<id>/shade.png  16-bit relative light (1.0 = the torso's average light; value / 10000), at most 2048 px
#                             alpha.png  the garment's outline, same size
#                             base.jpg   (fixed-color PSDs) the flattened photo
#                             meta.json  source size and the scale of the files above
#   catalog/blanks/bases/colors.json     tee colors sampled from the folded Comfort Colors photos; crewneck colors read from the PSD's swatch layers
# Read-only on the PSDs. Safe to re-run: it only rewrites catalog/blanks/bases/.
import json, sys, warnings
from pathlib import Path
import numpy as np
from PIL import Image
from psd_tools import PSDImage
warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
PSD = ROOT / "catalog" / "blanks" / "psd"; OUT = ROOT / "catalog" / "blanks" / "bases"
MAX_PX = 2048
BG = (245, 244, 241)                    # Hov-approved backdrop (placement tests 2026-11-08)


def walk(g):
    for l in g:
        yield l
        if l.is_group():
            yield from walk(l)


def save(name, W, H, shade=None, alpha=None, base=None):
    d = OUT / name; d.mkdir(parents=True, exist_ok=True)
    k = min(1.0, MAX_PX / max(W, H)); size = (round(W * k), round(H * k))
    if shade is not None:
        s = np.clip(shade * 10000, 0, 65535).astype(np.uint16)
        Image.fromarray(s).resize(size, Image.BILINEAR).save(d / "shade.png")
    if alpha is not None:
        alpha.resize(size, Image.LANCZOS).save(d / "alpha.png")
    if base is not None:
        base.save(d / "base.jpg", quality=95)
    (d / "meta.json").write_text(json.dumps({"source": [W, H], "scale": k if base is None else 1.0}))
    print(f"  {name}: {W}x{H} -> scale {k if base is None else 1.0:.3f}")


def tee(fn, name):
    """Color-able 1717 PSDs. psd-tools reports Curves as (output, input), so the file's curve is input 0/17/47 -> 0/161/255; then the file's Levels
    (output 57-220; gamma as stored), then Multiply by the fill. Checked: with the file's own fill this reproduces its saved image."""
    p = PSDImage.open(PSD / fn); b = next(iter(p)); W, H = p.width, p.height
    gamma = 0.57                        # the front file's Levels gamma; the back file stores 0.47, but 0.57 sits closer to its saved image and is what Hov approved
    a = np.asarray(b.topil().convert("RGBA")).astype(np.float32); g = a[..., :3].mean(2)
    x = np.interp(g, [0, 17, 47, 255], [0, 161, 255, 255]) / 255
    lv = 57 + 163 * (x ** (1 / gamma))
    full = np.zeros((H, W), np.float32); al = np.zeros((H, W), np.uint8)
    full[b.top:b.top + a.shape[0], b.left:b.left + a.shape[1]] = lv
    al[b.top:b.top + a.shape[0], b.left:b.left + a.shape[1]] = a[..., 3].astype(np.uint8)
    t = full[1400:2600, 1400:2600]; t = t[t > 0]
    fill = next(l for l in p if l.kind == "solidcolorfill").data[b"Rd  "]
    c = np.asarray(p.topil().convert("RGBA")).astype(np.float32); c = c[1400:2600, 1400:2600, :3].mean()
    print(f"  {name}: file's own fill predicts {t.mean() * fill / 255:.1f}, saved image {c:.1f}, gamma {gamma}")
    save(name, W, H, shade=np.where(full > 0, full / t.mean(), 1.0), alpha=Image.fromarray(al))


def crew(fn, name):
    """Flat-lay crewneck PSDs: shading is the Lights and Darks layers on mid-gray, relative to the torso's average."""
    p = PSDImage.open(PSD / fn); W, H = p.width, p.height; L = list(walk(p))
    by = lambda n, k=None: next(l for l in L if l.name == n and (k is None or l.kind == k))
    def fulla(l):
        c = np.zeros((H, W), np.float32); a = np.asarray(l.topil().convert("RGBA").getchannel("A")).astype(np.float32) / 255
        c[max(0, l.top):l.top + a.shape[0], max(0, l.left):l.left + a.shape[1]] = a[max(0, -l.top):H - l.top, max(0, -l.left):W - l.left]
        return c
    g = by("T-shirt", "group"); m = Image.new("L", (W, H), g.mask.background_color); m.paste(g.mask.topil().convert("L"), (g.mask.left, g.mask.top))
    Da = fulla(by("Darks")) * (by("Darks").opacity / 255); La = fulla(by("Lights")) * (by("Lights").opacity / 255)
    S = 0.5 * (1 - Da) * (1 - La) + La
    save(name, W, H, shade=S / S[1500:2400, 1500:2500].mean(), alpha=m)
    return {l.name: [float(x) for x in np.asarray(l.topil().convert("RGB"))[2000, 2000]] for l in by("Sample Colors", "group") if l.kind == "pixel"}


def flat(fn, name):
    p = PSDImage.open(PSD / fn); im = p.topil().convert("RGBA"); c = Image.new("RGB", im.size, BG); c.paste(im, (0, 0), im.getchannel("A"))
    save(name, *im.size, base=c)


def hanger(fn, name):
    p = PSDImage.open(PSD / fn); im = p.topil().convert("RGBA"); c = Image.new("RGB", (2480, 2480), BG); c.paste(im, ((2480 - im.width) // 2, 0), im.getchannel("A"))
    save(name, 2480, 2480, base=c)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tee("1717-Front-Color-able.psd", "tee1717-front"); tee("1717-Back-Color-able.psd", "tee1717-back")
    sw = crew("18000-crewneck-flatlay-front-alt.psd", "crew-a"); crew("18000-crewneck-flatlay-front.psd", "crew-b")
    flat("18000.Black-front-model.psd", "model-black-front"); flat("18000.Black-back-model.psd", "model-black-back")
    flat("18000.Sand-front-model.psd", "model-sand-front"); flat("18000.Sand-back-model.psd", "model-sand-back")
    hanger("18000-crewneck-sweatshirt-hanger.psd", "hanger-black")
    tee_c = {}
    for f in sorted((PSD / "1717 - Comfort Colors - Mockup - folded").glob("1717BohoFlatLay*.jpg")):
        a = np.asarray(Image.open(f).convert("RGB")).astype(np.float32)[1300:2100, 1400:2200].reshape(-1, 3)
        tee_c[f.stem.replace("1717BohoFlatLay", "")] = [round(float(x), 1) for x in np.median(a, 0)]
    (OUT / "colors.json").write_text(json.dumps({"tee": tee_c, "crew": sw}, indent=1))
    print(f"colors: {len(tee_c)} tee, {len(sw)} crewneck")


if __name__ == "__main__":
    main()
