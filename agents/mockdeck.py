#!/usr/bin/env python3
"""
mockdeck-rev4-2026-11-10.py
rev4 2026-11-10 00:15 PST: the deck is saved as `files_update` (mockups, mockup_alts, deck_at only), not a whole `files` copy (audit Medium 3).
rev3: a thin outline on an icon no longer counts as a word on bare shirt (`outline_free_max`; Merry Cowboy and Chief Elf). tools/patch_mockdeck_outlines.py.
rev2: a failed design no longer stops the run; color use carries across runs (variety score); nightly step in FOREMAN rev18.
Elanel Agent Factory — MOCKDECK: a listing's set of mock-up photos, dealt from Hov's mock-up files (Hov 2026-11-08: "I want variety").
Reads catalog/blanks/mock_scenes.yaml (scenes and approved placements), catalog/blanks/bases/ (from tools/extract_mock_bases.py) and config/factory.yaml `mockups:`.

How a color is chosen:
  1. Can it be read? Each ink of the design against the shirt color (WCAG contrast): a typeset design needs every ink over min_contrast, a shaded picture most of it.
  2. Score out of 100: contrast of the weakest ink, whether the color is on the niche's list, and how little it has been used so far.
  3. The deck in config says which scenes a listing gets; fixed-color photos are used only when the design reads on them.
Each photo is 2000 px square with the card's file band along the bottom. CPU only.

Commands:
  deck [--variant ID ...] [--sample N] [--redo]   make the photos. --sample: a spread of designs into out/mockups/deck/ plus sheet.jpg, nothing recorded
  check --variant ID [--family tee|crew]          print how a design scores on every color; read-only
Sets, bundles: skipped (no mock-up layout decided yet).
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
import yaml
from PIL import Image, ImageFilter
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mockup as M

ROOT = M.ROOT; OUT = M.OUT; QUEUE = M.QUEUE
BLANKS = ROOT / "catalog" / "blanks"; DECK_DIR = OUT / "mockups" / "deck"
W = M.CARD_PX; H_IMG = W - M.VIEW_BAND_H
_c = {}


def cfg():
    return _c.setdefault("cfg", yaml.safe_load((ROOT / "config" / "factory.yaml").read_text())["mockups"])

def scenes():
    return _c.setdefault("scn", yaml.safe_load((BLANKS / "mock_scenes.yaml").read_text()))

def colors():
    if "col" not in _c:
        c = json.loads((BLANKS / "bases" / "colors.json").read_text()); o = scenes()["color_override"]
        for fam, d in o.items():
            c[fam].update(d)
        _c["col"] = c
    return _c["col"]

def bg():
    return tuple(scenes()["backdrop"])


# ---- readability -------------------------------------------------------------------------------------------------
def rel_lum(rgb) -> float:
    c = np.asarray(rgb, dtype=float) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])

def contrast(a, b) -> float:
    x, y = rel_lum(a), rel_lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)

def inks(art: Image.Image, n=8):
    """The design's main ink colors: (color, share of the ink, how much of it sits right on the shirt instead of inside another shape)."""
    a = art.convert("RGBA"); a.thumbnail((900, 900), Image.BILINEAR); A = a.getchannel("A")
    solid = np.asarray(A.point(lambda v: 255 if v > 250 else 0).filter(ImageFilter.MinFilter(5))) > 0     # inside the shapes only: letter edges blend and read as false colors
    near_shirt = np.asarray(A.point(lambda v: 255 if v < 50 else 0).filter(ImageFilter.MaxFilter(15))) > 0
    arr = np.asarray(a); px = arr[solid][:, :3]
    if not len(px):
        return []
    q = Image.fromarray(px[None, ...].astype(np.uint8)).quantize(colors=n, method=Image.Quantize.MEDIANCUT)
    idx = np.asarray(q)[0]; pal = np.array(q.getpalette()[:3 * n]).reshape(-1, 3); ns = near_shirt[solid]
    label = np.full(solid.shape, -1, dtype=np.int16); label[solid] = idx; found = np.unique(idx); out = []
    for i in found:
        if (idx == i).mean() < 0.01: continue
        far = [j for j in found if j != i and np.abs(pal[j].astype(int) - pal[i].astype(int)).sum() > 60]     # shades of one ink are not another ink
        near_other = np.asarray(Image.fromarray((np.isin(label, far) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7))) > 0
        free = float((near_shirt & ~near_other)[label == i].mean())                                           # rev3: almost none free = an outline on an icon, not a word
        out.append((tuple(int(x) for x in pal[i]), float((idx == i).mean()), 0.0 if free < cfg()["outline_free_max"] else float(ns[idx == i].mean())))
    return out

def verdict(ik, rgb, kind: str) -> dict:
    C = cfg(); low = C["min_contrast"]; big = C["main_ink_share"]
    rows = [(contrast(c, rgb), s, e) for c, s, e in ik]
    weakest = min((r for r, s, e in rows if s >= big), default=max(r for r, s, e in rows))
    under = [(s, e) for r, s, e in rows if r < low]
    if kind == "typeset":     # a big ink, or a smaller one that sits directly on the shirt (a word), must read; highlights inside icons don't count
        ok = not any((r < low and s >= C["big_ink_fail"]) or (r < C["on_shirt_min_contrast"] and s >= C["on_shirt_share"] and e >= C["on_shirt_exposed"]) for r, s, e in rows)
        if rel_lum(rgb) < C["dark_shirt_lum"]:     # dark shirts: red and green lettering measured 2.2-2.7 and read dim on black in the 29-draft check
            ok = ok and not any(r < C["dark_shirt_min_contrast"] and s >= big for r, s, e in rows)
    else:
        ok = sum(s for s, e in under) < C["max_fail_share"]["picture"]
    return {"weakest": weakest, "fail": sum(s for s, e in under), "ok": ok}

def score(v: dict, name: str, fam: str, niche: str, usage: dict) -> float:
    C = cfg(); w = C["weights"]; L = (C["colors"].get(niche) or C["colors"]["default"]).get(fam, [])
    c = min(1.0, max(0.0, (v["weakest"] - C["min_contrast"]) / (C["contrast_full"] - C["min_contrast"])))
    return w["contrast"] * c + w["niche"] * (name in L) + w["variety"] / (1 + usage.get(f"{fam}:{name}", 0))

def ranked(ik, fam, niche, kind, usage, skip=()):
    out = []
    for name, rgb in colors()[fam].items():
        if name in skip: continue
        v = verdict(ik, rgb, kind)
        if v["ok"]: out.append((score(v, name, fam, niche, usage), name))
    return [n for _, n in sorted(out, reverse=True)]


# ---- drawing -----------------------------------------------------------------------------------------------------
def load_art(p: Path) -> Image.Image:
    c = _c.setdefault("art", {})
    if p not in c:
        if len(c) > 8: c.clear()
        a = Image.open(p).convert("RGBA"); c[p] = a.crop(a.getchannel("A").getbbox())
    return c[p]

def inks_of(p: Path):
    c = _c.setdefault("ink", {})
    if p not in c:
        c[p] = inks(load_art(p))
    return c[p]

def fit(a: Image.Image, w: float, h=None) -> Image.Image:
    nh = a.height * w / a.width
    if h and nh > h: w, nh = w * h / nh, h
    return a.resize((max(1, int(w)), max(1, int(nh))), Image.LANCZOS)

def paste_art(base: Image.Image, a: Image.Image, cx: float, cy: float, rotate=0, blur=14) -> Image.Image:
    r = a.rotate(rotate, Image.BICUBIC, expand=True) if rotate else a
    x, y = int(cx - r.width / 2), int(cy - r.height / 2)
    b = np.asarray(base.convert("RGB")).astype(np.float32); ra = np.asarray(r).astype(np.float32)
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(b.shape[1], x + r.width), min(b.shape[0], y + r.height)
    ra = ra[y0 - y:y1 - y, x0 - x:x1 - x]; region = b[y0:y1, x0:x1]
    al = ra[..., 3:] / 255 * 0.94; lum = region.mean(2)
    soft = np.asarray(Image.fromarray(lum.astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))).astype(np.float32)
    tex = ((lum - soft) * 0.85)[..., None]
    b[y0:y1, x0:x1] = np.clip(region * (1 - al) + (ra[..., :3] + tex) * al, 0, 255)
    return Image.fromarray(b.astype(np.uint8))

def photo_frame(im: Image.Image, cx: float, art_bottom: float) -> Image.Image:
    """Crop to the area above the band, the design centered as far as the photo allows and never cut off."""
    x0 = int(min(max(0, cx - W / 2), im.width - W)); y0 = int(min(max(0, art_bottom + 70 - H_IMG), im.height - H_IMG))
    return im.crop((x0, y0, x0 + W, y0 + H_IMG))

def draw_folded(s: dict, color: str, art_p: Path) -> Image.Image:
    im = Image.open(BLANKS / s["dir"] / s["pattern"].format(color=color)).convert("RGB")
    k = max(W / im.width, H_IMG / im.height); b = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    a = fit(load_art(art_p), s["box"][0] * k, s["box"][1] * k); h = a.height / k
    top = s["rib"] + s["top_share"] * (s["hem"] - s["rib"] - h); cy = top + h / 2
    xb = s["body_axis"][0] + s["body_axis"][1] * cy; ca = s["collar_axis"]; xc = ca[0] + ca[1] * (cy - ca[2])
    cx = (xb + s["pull"] * (xc - xb)) * k
    return photo_frame(paste_art(b, a, cx, cy * k, s["rotate"], blur=14 * k), cx, (top + h) * k)

def draw_photo(s: dict, art_p: Path, vid: str = "") -> Image.Image:
    im = Image.open(BLANKS / s["file"]).convert("RGB")
    k = max(W / im.width, H_IMG / im.height); b = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    a0 = load_art(art_p); w = s["w"]
    if s.get("box_h"):
        a = fit(a0, w * k, s["box_h"] * k); top = s["top"] + (s["box_h"] - a.height / k) / 8
    else:
        a = fit(a0, w * k, s["max_h"] * k if s.get("max_h") else None); top = s["top"] + max(0, 0.96 * w - a.height / k) / 4
    cy = top + a.height / k / 2; cx = (s["cx"] + (s.get("nudge") or {}).get(vid, 0)) * k      # nudge: a one-design correction by Hov, in source px
    return photo_frame(paste_art(b, a, cx, cy * k, s.get("rotate", 0), blur=14 * k), cx, (top + a.height / k) * k)

def draw_psd(s: dict, rgb, art_p: Path) -> Image.Image:
    d = BLANKS / "bases" / s["base"]; meta = json.loads((d / "meta.json").read_text()); k = meta["scale"]
    R = np.asarray(Image.open(d / "shade.png")).astype(np.float32) / 10000; alpha = Image.open(d / "alpha.png").convert("L")
    Hh, Ww = R.shape; T = np.asarray(rgb, np.float32); lum = float(T.mean())
    gar = np.clip(T[None, None, :] * (R[..., None] ** (s["g_light"] if lum > 170 else s["g_dark"])) + max(0.0, s["lift"] * (1 - lum / 110)) * (R[..., None] - 1), 0, 255)
    body = s["body"]; bw, bh = s["box"][0] * body * k, s["box"][1] * body * k
    a = fit(load_art(art_p), bw, bh); spare = bh - a.height; h0 = a.height
    if s.get("scale", 1.0) != 1.0:
        a = a.resize((int(a.width * s["scale"]), int(a.height * s["scale"])), Image.LANCZOS)
    top = s["seam"] * k + s["down"] * body * k + spare / 8 - (a.height - h0) / 2
    r = a.rotate(s.get("rotate", 0), Image.BICUBIC, expand=True) if s.get("rotate") else a
    x = int(s["cx"] * k - r.width / 2); y = int(top - (r.height - a.height) / 2)
    al = np.zeros((Hh, Ww), np.float32); ink = np.zeros((Hh, Ww, 3), np.float32); aa = np.asarray(r).astype(np.float32)
    al[y:y + r.height, x:x + r.width] = aa[..., 3] / 255 * 0.96; ink[y:y + r.height, x:x + r.width] = aa[..., :3]
    ink = np.clip(ink * (R[..., None] ** 0.7), 0, 255)
    out = gar * (1 - al[..., None]) + ink * al[..., None]
    c = Image.new("RGB", (Ww, Hh), bg())
    sh = alpha.filter(ImageFilter.GaussianBlur(45 * k)).point(lambda v: int(v * 0.28)); c.paste(Image.new("RGB", (Ww, Hh), (40, 36, 30)), (int(14 * k), int(30 * k)), sh)
    c.paste(Image.fromarray(out.astype(np.uint8)), (0, 0), alpha)
    bb = alpha.getbbox(); m = int(70 * k); c = c.crop((max(0, bb[0] - m), max(0, bb[1] - m), min(Ww, bb[2] + m), min(Hh, bb[3] + m)))
    c.thumbnail((int(W * 0.90), H_IMG - 60), Image.LANCZOS)
    frame = Image.new("RGB", (W, H_IMG), bg()); frame.paste(c, ((W - c.width) // 2, (H_IMG - c.height) // 2))
    return frame

def finish(frame: Image.Image, files: dict, view: str, dest: Path) -> str:
    canvas = Image.new("RGB", (W, W), bg()); canvas.paste(frame, (0, 0))
    M.file_band(canvas, files, view)
    dest.parent.mkdir(parents=True, exist_ok=True); canvas.save(dest, quality=92)
    return str(dest.relative_to(OUT))


# ---- the deck ----------------------------------------------------------------------------------------------------
def art_for(files: dict, rgb) -> Path:
    if files.get("dark_png") and rel_lum(rgb) < 0.18:
        return OUT / files["dark_png"]
    return OUT / (files.get("print_png") or files.get("transparent_png"))

def photo_rgb(s: dict) -> tuple:
    """A fixed-color photo's shirt color: the median where the print goes."""
    im = Image.open(BLANKS / s["file"]).convert("RGB"); a = np.asarray(im)
    x, y, w = int(s["cx"]), int(s["top"]), int(s["w"])
    return tuple(float(v) for v in np.median(a[y:y + w // 2, x - w // 3:x + w // 3].reshape(-1, 3), 0))

def deal(pool: list, turn: dict, key: str, can_use) -> str | None:
    """The next scene in rotation that the design reads on."""
    for _ in range(len(pool)):
        name = pool[turn.get(key, 0) % len(pool)]; turn[key] = turn.get(key, 0) + 1
        if can_use(name):
            return name
    return None

def build_deck(d: dict, v: dict, dest_dir: Path, stem: str, usage: dict, turn: dict) -> tuple[list[str], list[str]]:
    files = v["files"]; S = scenes()["scenes"]; C = cfg(); niche = d.get("niche") or "default"
    pair = bool(files.get("dark_png") or files.get("chest_png")); kind = "typeset" if v.get("made_by") == "typeset" else "picture"
    deck = C["decks"]["pair" if pair else "single"]; used = {"tee": set(), "crew": set()}; recs, notes, alts = [], [], []; shown = set()
    def ik_on(rgb): return inks_of(art_for(files, rgb))
    def reads(scene): 
        s = S[scene]; rgb = photo_rgb(s); return verdict(ik_on(rgb), rgb, kind)["ok"]
    for i, slot in enumerate(deck, start=1):
        if slot == "cutouts":
            mk = M.PAIR_BACKDROP; mk.update(black=bg(), sand=bg())      # Hov 2026-11-08: the old backdrop behind the light sweatshirt "looks terrible"
            got = M.view_mockups(files, dest_dir, stem); recs += got; notes += [Path(g).stem[len(stem) + 1:] for g in got]
            alts += [f"mock-up, {'black' if 'black' in Path(g).name else 'sand'} crewneck, {'left chest print' if Path(g).stem.endswith('front') else 'back print'}" for g in got]; continue
        scene = slot
        if slot in ("pose", "model", "back-model"):
            scene = deal(C[slot], turn, slot, (lambda n: (S[n]["kind"] != "photo" or reads(n)) and n not in shown))
            if not scene:
                notes.append(f"{slot}: nothing readable"); continue
        s = S[scene]; shown.add(scene); view = "Back print" if s["view"] == "back" else "Front print"; n = f"{i:02d}-{scene}"
        if s["kind"] == "photo":
            frame = draw_photo(s, art_for(files, photo_rgb(s)), v["variant_id"]); alt = f"mock-up, {s['label']}, {view.lower()}"
        else:
            fam = s["family"]; best = None
            for name in [x for x in colors()[fam] if x not in used[fam]]:
                rgb = colors()[fam][name]; p = art_for(files, rgb)
                ik = inks_of(p); vd = verdict(ik, rgb, kind)
                if vd["ok"]:
                    sc = score(vd, name, fam, niche, usage)
                    if best is None or sc > best[0]: best = (sc, name)
            if best is None:
                notes.append(f"{scene}: no color reads"); continue
            name = best[1]; rgb = colors()[fam][name]; used[fam].add(name); usage[f"{fam}:{name}"] = usage.get(f"{fam}:{name}", 0) + 1
            frame = draw_folded(s, name, art_for(files, rgb)) if s["kind"] == "folded" else draw_psd(s, rgb, art_for(files, rgb))
            n += f"-{name.replace('/', '-').replace(' ', '-').replace(chr(39), '')}"; alt = f"mock-up, {s['label']} in {name}, {view.lower()}"
        recs.append(finish(frame, files, view, dest_dir / f"{stem}-{n}.jpg")); notes.append(n); alts.append(alt)
    return recs, notes, alts

def used_so_far() -> dict:
    """How often each color already appears in recorded decks, so the variety score carries from night to night."""
    slugs = {f"{fam}:{n.replace('/', '-').replace(' ', '-').replace(chr(39), '')}": f"{fam}:{n}" for fam, d in colors().items() for n in d}; u = {}
    for _, v in M.approved_with_files():
        for rel in v["files"].get("mockups") or []:
            parts = Path(rel).stem.split("-")
            for scene, fam, cut in (("tee-folded", "tee", 2), ("tee-flat-front", "tee", 3), ("tee-flat-back", "tee", 3), ("crew-a", "crew", 2), ("crew-b", "crew", 2)):
                head = scene.split("-")
                for i in range(len(parts) - len(head)):
                    if parts[i:i + len(head)] == head:
                        k = slugs.get(f"{fam}:{'-'.join(parts[i + len(head):])}")
                        if k: u[k] = u.get(k, 0) + 1
    return u

def eligible():
    for d, v in M.approved_with_files():
        if not v["files"].get("bundle"):
            yield d, v

def cmd_deck(a):
    from queuefile import DesignsWriter
    todo = [(d, v) for d, v in eligible() if not a.variant or v["variant_id"] in a.variant]
    usage, turn = ({} if a.sample else used_so_far()), {}; failed = 0
    if a.sample and not a.variant:
        seen, pick = {}, []
        for d, v in todo:
            f = v["files"]; k = "pair" if f.get("dark_png") else (v.get("made_by") or "picture") + ":" + str(d.get("niche"))
            if seen.get(k, 0) < 1: seen[k] = 1; pick.append((d, v))
        todo = pick[:a.sample]
    elif not a.redo:
        todo = [(d, v) for d, v in todo if not v["files"].get("deck_at")]
    w = None if a.sample else DesignsWriter(QUEUE / "03-designs.json"); paths = []
    for d, v in todo:
        dest = DECK_DIR if a.sample else OUT / Path(v["files"].get("print_png") or v["files"]["transparent_png"]).parent
        stem = v["variant_id"][-24:] if a.sample else "mock"
        try:
            recs, notes, alts = build_deck(d, v, dest, stem, usage, turn); paths += [(OUT / r, v) for r in recs]
        except Exception as ex:                                       # one bad design must not cost the night's others
            failed += 1; print(f"  {v['variant_id']}  FAILED: {type(ex).__name__}: {str(ex)[:160]}", flush=True); continue
        print(f"  {v['variant_id']}  {v.get('text') or ''}  [{d.get('niche')}]  {len(recs)} photo(s): {', '.join(notes)}", flush=True)
        if w is not None:
            from datetime import datetime
            w.patch(d["concept_id"], v["variant_id"], files_update={"mockups": recs, "mockup_alts": alts, "deck_at": datetime.now().isoformat(timespec="seconds")})   # rev4: keys only (audit Medium 3)
    if a.sample:
        th, cols = 500, 6; rows = -(-len(paths) // cols); sh = Image.new("RGB", (cols * th, rows * th), "white")
        for i, (p, _) in enumerate(paths):
            im = Image.open(p); im.thumbnail((th - 8, th - 8)); sh.paste(im, ((i % cols) * th + 4, (i // cols) * th + 4))
        sh.save(DECK_DIR / "sheet.jpg", quality=86); print(f"{len(paths)} photos; sheet -> {DECK_DIR / 'sheet.jpg'}")
    else:
        print(f"done — {len(todo) - failed} ready, {w.flush().get('patched', 0)} card record(s) patched, {failed} failed")

def cmd_check(a):
    v = next(x for d, x in eligible() if x["variant_id"] == a.variant); f = v["files"]; kind = "typeset" if v.get("made_by") == "typeset" else "picture"
    print(v.get("text"), kind)
    for fam in ([a.family] if a.family else ["tee", "crew"]):
        for name, rgb in colors()[fam].items():
            vd = verdict(inks_of(art_for(f, rgb)), rgb, kind); print(f"  {fam:4s} {name:18s} weakest {vd['weakest']:.2f}  under-min share {vd['fail']:.2f}  {'ok' if vd['ok'] else 'NO'}")

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("deck"); d.add_argument("--variant", nargs="*", default=[]); d.add_argument("--sample", type=int, default=0); d.add_argument("--redo", action="store_true")
    c = sub.add_parser("check"); c.add_argument("--variant", required=True); c.add_argument("--family", default="")
    a = ap.parse_args(); {"deck": cmd_deck, "check": cmd_check}[a.cmd](a)

if __name__ == "__main__":
    main()
