#!/usr/bin/env python3
"""
picset-rev2-2026-11-11.py
rev2 2026-11-11 PST (Hov: "Yes, start pictures"): a subject may be {what, moods}; a set may name its own `colors`; a set with `approve: true` uses
  only pictures Hov keeps on BENCH /pictures (config/picture-picks.json), in bundles and in designs (kept_pictures); `render --set NAME`.
Elanel Agent Factory — PICSET: the nightly picture line for clip art sets (Hov 2026-11-10: western nights are pictures, not letters; "Yes, build it"). config/picture-sets.yaml says what to draw.

  render [--n N]   draws the next subjects of each set into the art library (ComfyUI); a render that is not a clean single object after 2 seeds is renamed .rejected.png
  prepare          previews and numbered patches for BENCH /spots, for defringe sets with new pictures (CPU)
  build [--dry-run] a clip art bundle card for each set with enough new pictures: never in an earlier bundle of that set, and, for defringe sets, marked Done on Spots

Nothing reaches Etsy from here: a bundle is a BENCH card waiting for Hov's verdict, like any other. FOREMAN runs these when config nightly.picture_sets is true.
"""
import argparse
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
CONFIG = ROOT / "config" / "picture-sets.yaml"
DESIGNS = ROOT / "queue" / "03-designs.json"
ART = ROOT / "out" / "art"
SEEDS = (20261110, 20261111)


def load():
    return yaml.safe_load(CONFIG.read_text())


def slug(s):
    import re
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


PICKS = ROOT / "config" / "picture-picks.json"


def subjects(s):
    """rev2: [(what, moods)] whether the config line is a plain subject or {what, moods}."""
    return [(x["what"], list(x.get("moods") or [])) if isinstance(x, dict) else (x, []) for x in s["subjects"]]


def read_picks():
    try: return json.loads(PICKS.read_text())
    except FileNotFoundError: return {}


def save_pick(key, keep):
    """BENCH's tap on /pictures: keep true/false/None (None = not judged) for '<art>/<stem>'."""
    from queuefile import update_json
    from datetime import datetime
    if keep not in (True, False, None): raise ValueError("keep must be true, false or null")
    if not (ART / f"{key}.png").exists(): raise KeyError(key)
    def upd(d): d[key] = {"keep": keep, "at": datetime.now().isoformat(timespec="seconds")}
    update_json(PICKS, {}, upd)
    return read_picks()[key]


def approval_sets(niche=None):
    return [s for s in load()["sets"] if s.get("approve") and (niche is None or s["niche"] == niche)]


def drawn(s):
    """(stem, what, moods) of every picture of a set that was drawn cleanly (skips left out)."""
    d = ART / s["art"]; skip = set(s.get("skip") or [])
    return [(slug(w), w, m) for w, m in subjects(s) if (d / f"{slug(w)}.png").exists() and slug(w) not in skip]


def kept_pictures(niche):
    """rev2: the pictures designs of this niche may use: drawn, in an approve set, and kept by Hov. [{art, stem, what, moods, set}]"""
    p = read_picks()
    return [{"art": s["art"], "stem": st, "what": w, "moods": m, "set": s["name"]} for s in approval_sets(niche) for st, w, m in drawn(s)
            if (p.get(f"{s['art']}/{st}") or {}).get("keep") is True]


def waiting_keeps():
    """Pictures waiting for Hov's keep or drop on BENCH /pictures."""
    p = read_picks()
    return sum(1 for s in approval_sets() for st, _, _ in drawn(s) if (p.get(f"{s['art']}/{st}") or {}).get("keep") is None)


def todo(s):
    """The subjects of a set not drawn yet (a rejected one counts as tried)."""
    d = ART / s["art"]
    return [w for w, _ in subjects(s) if not (d / f"{slug(w)}.png").exists() and not (d / f"{slug(w)}.rejected.png").exists()]


def drawing_sets(c):
    """rev3 (BENCH /control): the sets drawn tonight; a set named in `sets_off` keeps its pictures and bundles but draws nothing new."""
    off = set(c.get("sets_off") or [])
    return [s for s in c["sets"] if s["name"] not in off]


def missing():
    """How many pictures tonight's render would draw: FOREMAN opens the image window on this."""
    c = load(); n = c["per_set_per_night"]
    return sum(min(n, len(todo(s))) for s in drawing_sets(c))


def earlier_bundles(s):
    """(number of bundles of this set so far, stems already in one). A rejected bundle counts: its pictures were judged."""
    count, used = 0, set()
    for d in json.loads(DESIGNS.read_text())["designs"]:
        for v in d.get("variants", []):
            t = v.get("typeset") or {}
            if str(t.get("group", "")).startswith(f"clipart {s['name']}"):
                count += 1; used |= {m.split(":", 1)[1] for m in (v.get("files") or {}).get("bundle", {}).get("members", [])}
    return count, used


def picks(s):
    f = ART / s["art"] / "paper-picks.json"
    return json.loads(f.read_text()) if f.exists() else {}


def unbundled(s):
    d = ART / s["art"]; _, used = earlier_bundles(s); skip = set(s.get("skip") or [])
    return [x.stem for x in sorted(d.glob("*.png")) if not x.name.endswith(".rejected.png") and x.stem not in used and x.stem not in skip]


def pool(s):
    """The pictures the next bundle of this set may take."""
    stems = unbundled(s)
    if s.get("defringe"):
        p = picks(s); stems = [x for x in stems if (p.get(x) or {}).get("checked")]
    if s.get("approve"):                                                 # rev2: only what Hov kept
        k = read_picks(); stems = [x for x in stems if (k.get(f"{s['art']}/{x}") or {}).get("keep") is True]
    return stems


# ---------------------------------------------------------------- rev4: Hov removes a picture (gone from every page)
REMOVED_LOG = ROOT / "out" / "picset" / "removed.jsonl"


def _art_key(key):
    art, _, stem = str(key).rpartition("/")
    if not art or not stem or ".." in key or key.startswith("/") or not (ART / art).is_dir(): raise KeyError(key)
    return art, stem


def remove(key, by="bench"):
    """rev4 (Hov 2026-11-27: "if i want something to disappear i want it gone from everywhere"). '<art>/<stem>' is renamed
    <stem>.rejected.png, the mark every reader skips (Pictures, Spots, bundles, pairing, clip art; the nightly draw counts it as tried and
    does not redraw it). Its keep and its paper taps go too. Nothing is deleted: restore(key) brings it back. A bundle already built keeps
    its own copy."""
    from queuefile import update_json
    from datetime import datetime
    art, stem = _art_key(key); f = ART / art / f"{stem}.png"
    if not f.exists(): raise KeyError(key)
    old = {"pick": read_picks().get(key), "paper": picks({"art": art}).get(stem)}
    f.rename(f.with_suffix(".rejected.png"))
    if old["pick"] is not None: update_json(PICKS, {}, lambda d: (d.pop(key, None), None)[1])
    if old["paper"] is not None: update_json(ART / art / "paper-picks.json", {}, lambda d: (d.pop(stem, None), None)[1])
    try:
        import defringe; defringe.forget(art, stem)
    except Exception as e:                                               # the Spots cache only; it re-prepares itself
        print(f"  spots cache not updated for {key}: {e}", file=sys.stderr)
    REMOVED_LOG.parent.mkdir(parents=True, exist_ok=True)
    with REMOVED_LOG.open("a") as fh:
        fh.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "key": key, "by": by, **old}) + "\n")
    return {"removed": key}


def restore(key):
    """Undo of remove(): the picture, its keep and its paper taps come back (Spots prepares the folder again by itself)."""
    from queuefile import update_json
    art, stem = _art_key(key); f = ART / art / f"{stem}.png"; r = f.with_suffix(".rejected.png")
    rows = [json.loads(x) for x in REMOVED_LOG.read_text().splitlines() if x.strip()] if REMOVED_LOG.exists() else []
    last = next((x for x in reversed(rows) if x["key"] == key), None)
    if last is None or not r.exists() or f.exists(): raise KeyError(key)
    r.rename(f)
    if last.get("pick") is not None: update_json(PICKS, {}, lambda d: d.__setitem__(key, last["pick"]))
    if last.get("paper") is not None: update_json(ART / art / "paper-picks.json", {}, lambda d: d.__setitem__(stem, last["paper"]))
    return {"restored": key}


def remove_dropped(set_name):
    """Every picture of an approve set that Hov dropped (keep false) is removed."""
    s = next((x for x in approval_sets() if x["name"] == set_name), None)
    if s is None: raise KeyError(set_name)
    k = read_picks(); keys = [f"{s['art']}/{st}" for st, _, _ in drawn(s) if (k.get(f"{s['art']}/{st}") or {}).get("keep") is False]
    for key in keys: remove(key)
    return {"removed": len(keys)}


def waiting_taps():
    """Pictures waiting for Hov on BENCH /spots."""
    n = 0
    for s in load()["sets"]:
        if s.get("defringe"):
            p = picks(s); n += sum(1 for x in unbundled(s) if not (p.get(x) or {}).get("checked"))
    return n


def cmd_render(a):
    import forge, typeset
    c = load(); per = a.n or c["per_set_per_night"]
    if subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True).returncode == 0: sys.exit("llama-server is running: it and the image model never run together")
    if not forge.comfy_up(): sys.exit("ComfyUI not reachable")
    ok = bad = rej = streak = 0; t0 = time.time()
    for s in (c["sets"] if a.set else drawing_sets(c)):                   # rev3: --set still draws a set that is off
        if a.set and s["name"] != a.set: continue                        # rev2
        for what in todo(s)[:per]:
            if streak >= 3: break
            dest = typeset.ART_DIR / s["art"] / f"{typeset.slug(what)}.png"; dest.parent.mkdir(parents=True, exist_ok=True); good = False
            try:
                for seed in SEEDS:
                    g = forge.load_graph(); g["6"]["inputs"]["text"] = s["wording"].format(what=what) + "." + c["tail"].format(colors=s.get("colors") or c["colors"]); g["3"]["inputs"]["seed"] = seed
                    g["58"]["inputs"]["width"] = g["58"]["inputs"]["height"] = typeset.ICON_PX; g["60"]["inputs"]["filename_prefix"] = "picset/art"
                    outputs, secs = forge.wait_for(forge.submit(g, f"picset-{uuid.uuid4()}"), 420, lambda *x: None)
                    forge.fetch_images(outputs, dest.parent, typeset.slug(what)); typeset._art.clear()
                    if typeset.art(what, s["art"]): good = True; break
            except Exception as e:
                bad += 1; streak += 1; print(f"  {what}: failed: {e}", flush=True); continue
            streak = 0
            if good: ok += 1; print(f"  {s['name']}: {what}", flush=True)
            else:
                rej += 1; print(f"  {what}: not a clean single object", flush=True)
                if dest.exists(): dest.rename(dest.with_suffix(".rejected.png"))
    print(f"done: {ok} rendered, {bad} failed, {rej} rejected, {time.time() - t0:.0f}s")


PREVIEWS = ROOT / "out" / "picset" / "previews"


def preview(s, stem):
    """rev2: the picture cut out the way typeset uses it (art_piece), on cream and on charcoal side by side: what Hov judges on /pictures.
    None when typeset finds no clean single object in it."""
    import typeset
    from PIL import Image
    f = ART / s["art"] / f"{stem}.png"; out = PREVIEWS / s["art"] / f"{stem}.jpg"
    if out.exists() and out.stat().st_mtime >= f.stat().st_mtime: return out
    piece = typeset.art_piece(f)
    if piece is None: return None
    piece.thumbnail((560, 560)); W, H = 1240, 640
    im = Image.new("RGB", (W, H), "#F2EDE3"); im.paste(Image.new("RGB", (W // 2, H), "#1C1C1E"), (W // 2, 0))
    for x0 in (0, W // 2): im.paste(piece, (x0 + (W // 2 - piece.width) // 2, (H - piece.height) // 2), piece)
    out.parent.mkdir(parents=True, exist_ok=True); im.save(out, quality=86)
    return out


def cmd_prepare(a):
    import defringe
    n = bad = 0
    for s in load()["sets"]:
        if s.get("defringe") and not defringe.is_fresh(s["art"], defringe.manifest(s["art"])):
            defringe.cmd_prepare(s["art"]); n += 1
        if s.get("approve"):                                             # rev2: previews for BENCH /pictures
            for st, _, _ in drawn(s):
                f = PREVIEWS / s["art"] / f"{st}.jpg"
                if f.exists() and f.stat().st_mtime >= (ART / s["art"] / f"{st}.png").stat().st_mtime: continue
                try:
                    if preview(s, st): n += 1
                    else: bad += 1; print(f"  {s['name']}: {st}: no clean single object", flush=True)
                except Exception as e: bad += 1; print(f"  {s['name']}: {st}: {e}", flush=True)
    print(f"done: {n} ready, {bad} failed")


def cmd_build(a):
    c = load(); need = c["min_new_for_bundle"]; ok = bad = 0
    for s in c["sets"]:
        stems = pool(s); count, _ = earlier_bundles(s)
        if len(stems) < need:
            print(f"  {s['name']}: {len(stems)} new picture(s) ready, {need} needed", flush=True); continue
        theme = s["name"] if not count else f"{s['name']} vol {count + 1}"
        cmd = [sys.executable, str(ROOT / "agents" / "typeset.py"), "clipart", "--niche", s["niche"], "--keyword", s["keyword"], "--art", s["art"], "--theme", theme, "--min", str(need), "--only", ",".join(stems)] + (["--defringe"] if s.get("defringe") else []) + (["--dry-run"] if a.dry_run else [])
        print(f"  {theme}: {len(stems)} pictures", flush=True)
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True); print(r.stdout.strip()[-400:], flush=True)
        if r.returncode: bad += 1; print(f"  {theme}: {r.stderr.strip()[-300:]}", flush=True)
        else: ok += 1
    print(f"done: {ok} ready, {bad} failed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render"); r.add_argument("--n", type=int, default=0, help="pictures per set; default from the config"); r.add_argument("--set", default="", help="only this set (rev2)")
    sub.add_parser("prepare"); b = sub.add_parser("build"); b.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(); {"render": cmd_render, "prepare": cmd_prepare, "build": cmd_build}[a.cmd](a)
