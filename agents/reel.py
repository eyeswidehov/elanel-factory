#!/usr/bin/env python3
"""
reel-rev1-2026-11-11.py — REEL, the video maker. Created 2026-11-11 23:20 PST (Hov: "let's build the video, the social, and add the other marketplaces").

What it makes, per approved design that has a preview card:
  video-listing.mp4   1080 x 1080, about 6-12 s, no sound: the Etsy listing video (Etsy: 5-15 s; the API call is uploadListingVideo, scope listings_w,
                      10 uploads per listing per day; out/spec/etsy-oas.json).
  video-vertical.mp4  1080 x 1920: the same scenes in the middle, the design's phrase above, "DIGITAL DOWNLOAD" and the formats under. For social posts.

Every frame comes from files the factory already made and checked: the design on its paper tone, up to four mock-up photos from its deck, the design on
charcoal (the dark-shirt version when the design has one), and the preview card last, so the clip ends on what the buyer gets. Nothing is invented and
no image model runs. Motion is one slow push per scene through a float transform with sub-pixel resampling (Hov called the first test "very glitchy":
whole-pixel steps), scenes cross-fade.

The clip is recorded on the design card as `video` {listing, vertical, seconds, scenes, at, verdict}, NOT inside `files`: HERALD holds a listing whose
`files` differ from the ones its copy was written for, and a new key there would hold every listing that gets a video.

Encoder: ffmpeg. The host has none; the ComfyUI image has one (libopenh264), run as a throwaway container with no network (`podman run --rm`), which does
not touch the ComfyUI service. A host ffmpeg with libx264 is used instead when there is one.

Commands
  reel.py make [--variant ID ...] [--sample N] [--redo] [--only listing|vertical] [--scratch DIR]
        default: every approved design with a card and no video. --scratch writes to DIR and records nothing.
  reel.py verdict VARIANT keep|redo|none [--note "..."]      Hov's judgement (BENCH /videos does the same)
  reel.py etsy [--variant ID ...] [--apply]                   put kept listing videos on their Etsy listings. Dry run unless --apply. An Etsy write.
  reel.py probe FILE                                          what ffprobe says about a clip
"""
import argparse, json, shutil, subprocess, sys, time
from datetime import datetime
from pathlib import Path

import cv2, numpy as np, yaml
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import mockup as M
QUEUE, OUT = ROOT / "queue", ROOT / "out"

DEFAULTS = {"fps": 30, "size": 1080, "bitrate": "8M", "image": "docker.io/kyuz0/amd-strix-halo-comfyui:latest",
            "open_s": 1.8, "mock_s": 1.5, "dark_s": 1.3, "card_s": 2.4, "fade_s": 0.45, "max_mockups": 4, "push": 0.06, "min_s": 6.0, "max_s": 14.5}
CHARCOAL = (40, 40, 43)


def cfg() -> dict:
    c = yaml.safe_load((ROOT / "config" / "factory.yaml").read_text()) or {}
    return {**DEFAULTS, **(c.get("video") or {})}


def ease(x):
    u = min(1.0, max(0.0, x)); return u * u * u * (u * (6 * u - 15) + 10)


# ---------------------------------------------------------------- scenes
def _square(im: Image.Image, side: int, fill) -> np.ndarray:
    """An image on a square plate of `side` px, fitted whole, never cropped."""
    im = im.convert("RGB"); s = min(side / im.width, side / im.height)
    r = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    p = Image.new("RGB", (side, side), fill); p.paste(r, ((side - r.width) // 2, (side - r.height) // 2))
    return np.asarray(p)


def _on(art: Image.Image, side: int, fill, share=0.74) -> np.ndarray:
    """A transparent design centered on a flat color, trimmed to its ink."""
    a = art.convert("RGBA"); box = a.getchannel("A").getbbox()
    if box: a = a.crop(box)
    s = min(share * side / a.width, share * side / a.height)
    a = a.resize((max(1, round(a.width * s)), max(1, round(a.height * s))), Image.LANCZOS)
    p = Image.new("RGB", (side, side), fill); p.paste(a, ((side - a.width) // 2, (side - a.height) // 2), a)
    return np.asarray(p)


def spread(items: list, n: int) -> list:
    """Up to n items, evenly through the list (first and last kept), so the clip shows the deck's range."""
    if len(items) <= n: return list(items)
    if n == 1: return [items[0]]
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


def scenes_for(card: dict, c: dict) -> list:
    """[(name, plate, seconds)] from the design's own files. Raises ValueError when the card or the print file is missing."""
    f = card.get("files") or {}; side = round(c["size"] * 1.1)
    src = f.get("print_png") or f.get("transparent_png")
    if not src or not (OUT / src).exists(): raise ValueError("no print file")
    if not f.get("card") or not (OUT / f["card"]).exists(): raise ValueError("no preview card")
    art = Image.open(OUT / src)
    out = [("design", _on(art, side, M.paper_for(f, card, art)), c["open_s"])]
    for m in spread([m for m in f.get("mockups") or [] if (OUT / m).exists()], int(c["max_mockups"])):
        out.append((Path(m).stem, _square(Image.open(OUT / m), side, (245, 244, 241)), c["mock_s"]))
    dark_ok = (f.get("dark_check") or {}).get("ok", True)
    if not f.get("bundle") and dark_ok:                                  # a bundle's collage carries its own banner; a held design is not shown on dark
        dk = f.get("dark_png")
        out.append(("on charcoal", _on(Image.open(OUT / dk) if dk and (OUT / dk).exists() else art, side, CHARCOAL), c["dark_s"]))
    out.append(("card", _square(Image.open(OUT / f["card"]), side, (246, 241, 231)), c["card_s"]))
    total = sum(s for _, _, s in out)
    if total < c["min_s"]: out = [(n, p, s * c["min_s"] / total) for n, p, s in out]
    if total > c["max_s"]: out = [(n, p, s * c["max_s"] / total) for n, p, s in out]
    return out


def frames(scenes: list, c: dict):
    """Yield (H, W, 3) uint8 frames. Scene i fades in over the last `fade_s` of scene i-1; every scene pushes in or out slowly."""
    W, fps, X, push = int(c["size"]), int(c["fps"]), float(c["fade_s"]), float(c["push"])
    starts = []; t = 0.0
    for _, _, s in scenes: starts.append(t); t += s
    total = t; n = round(total * fps)
    for i in range(n):
        t = i / fps; canvas = None
        for k, (name, plate, secs) in enumerate(scenes):
            a, b = starts[k] - (X if k else 0), starts[k] + secs                    # visible from a (fading in) to b
            if not (a <= t < b + 1e-9): continue
            u = (t - a) / (b - a); last = k == len(scenes) - 1
            z = (1 + push * (1 - ease(u / 0.75))) if last else (1 + push * u) if k % 2 == 0 else (1 + push * (1 - u))   # the card settles to rest
            s = z * W / plate.shape[0]; off = W / 2 - s * plate.shape[0] / 2
            img = cv2.warpAffine(plate, np.float32([[s, 0, off], [0, s, off]]), (W, W), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            alpha = ease((t - a) / X) if k else 1.0
            canvas = img if canvas is None else canvas * (1 - alpha) + img * alpha
        yield np.clip(canvas + 0.5, 0, 255).astype(np.uint8)


def poster_maker(card: dict, W: int, H: int, title: str = "", top: int | None = None):
    """Returns f(square W x W image) -> W x H image: the design's phrase above, the square in the middle, "DIGITAL DOWNLOAD" and the formats under.
    Used for the vertical clip (1080 x 1920) and by social.py for the still posts (1080 x 1350, 1000 x 1500). Type sizes follow the room there is."""
    f = card.get("files") or {}; facts = M.facts(f)
    bg = Image.new("RGB", (W, H), M.INK); d = ImageDraw.Draw(bg); L = M.LOOKS[M.DEFAULT_LOOK]
    if top is None: top = round((H - W) * 0.45)                           # the square sits a little above center: apps cover the bottom of a tall post
    foot = H - top - W; k = W / 1080
    phrase = (card.get("text") or title.split(",")[0] or "").strip().upper()
    lines = [phrase]
    if len(phrase) > 16 and " " in phrase:                                # two lines, cut nearest the middle
        words = phrase.split(); best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
        lines = [" ".join(words[:best]), " ".join(words[best:])]
    size = int(min(150 * k, (top - 36 * k) / (len(lines) * 1.05)))
    while size > 24 and max(d.textlength(x, font=M.font(L["font"], size, L["weight"])) for x in lines) > W - 120 * k: size -= 2
    fnt = M.font(L["font"], size, L["weight"]); y = (top - len(lines) * size * 1.05) / 2 + size * 0.04
    for x in lines:
        d.text(((W - d.textlength(x, font=fnt)) / 2, y), x, font=fnt, fill=M.CREAM); y += size * 1.05
    hs = int(min(84 * k, foot * 0.34)); ts = int(min(44 * k, foot * 0.17)); py = top + W + min(54 * k, foot * 0.13)
    big = M.font(L["font"], hs, L["weight"]); head = "DIGITAL DOWNLOAD"   # the mock-ups and the card already carry the format pills: say the one thing they don't
    d.text(((W - d.textlength(head, font=big)) / 2, py), head, font=big, fill=M.CREAM)
    tiny = M.font("zillaslab/ZillaSlab-Medium.ttf", ts); line = " + ".join(facts["formats"]) + " files  ·  nothing is shipped"
    d.text(((W - d.textlength(line, font=tiny)) / 2, py + hs * 1.34), line, font=tiny, fill=(200, 192, 180))
    base = np.asarray(bg).copy()
    def make(sq):
        fr = base.copy(); fr[top:top + W] = sq; return fr
    return make, (W, H)


def vertical_frame_maker(card: dict, c: dict, title: str = ""):
    W = int(c["size"]); H = round(W * 16 / 9)
    return poster_maker(card, W, H, title, top=(H - W) // 2 - 40)


# ---------------------------------------------------------------- encode
def _ffmpeg(c: dict, workdir: Path, tool="ffmpeg") -> list:
    host = shutil.which(tool)
    if host: return [host]
    return ["podman", "run", "--rm", "-i", "--network", "none", "--entrypoint", tool, "-v", f"{workdir}:/work", "-w", "/work", c["image"]]


def encode(frame_iter, size, dest: Path, c: dict) -> None:
    """Raw frames in, an H.264 MP4 out (yuv420p, faststart, no sound). Written to a temp name and renamed, so a killed run leaves no half clip."""
    w, h = size; tmp = dest.with_name(dest.stem + ".tmp.mp4"); base = _ffmpeg(c, dest.parent)
    codec = ["-c:v", "libx264", "-crf", "18", "-preset", "medium"] if shutil.which("ffmpeg") else ["-c:v", "libopenh264", "-b:v", str(c["bitrate"])]
    cmd = base + ["-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(c["fps"]), "-i", "-",
                  "-an", *codec, "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp.name if base[0] == "podman" else str(tmp)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for fr in frame_iter: p.stdin.write(fr.tobytes())
        p.stdin.close(); err = p.stderr.read().decode(errors="replace"); rc = p.wait(timeout=300)
    except BrokenPipeError:
        err = p.stderr.read().decode(errors="replace"); rc = p.wait(timeout=60) or 1
    if rc != 0 or not tmp.exists() or tmp.stat().st_size < 10_000:
        tmp.unlink(missing_ok=True); raise RuntimeError(f"ffmpeg failed ({rc}): {err.strip()[-300:]}")
    tmp.replace(dest)


def probe(path: Path, c: dict | None = None) -> dict:
    c = c or cfg(); base = _ffmpeg(c, path.parent, "ffprobe")
    r = subprocess.run(base + ["-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate:format=duration,size",
                               "-of", "json", path.name if base[0] == "podman" else str(path)], capture_output=True, text=True, timeout=120)
    if r.returncode != 0: raise RuntimeError(f"ffprobe failed: {r.stderr.strip()[-200:]}")
    j = json.loads(r.stdout); v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
    return {"codec": v.get("codec_name"), "width": v.get("width"), "height": v.get("height"), "pix_fmt": v.get("pix_fmt"), "fps": v.get("r_frame_rate"),
            "seconds": round(float(j["format"]["duration"]), 2), "bytes": int(j["format"]["size"]), "audio": any(s.get("codec_type") == "audio" for s in j.get("streams", []))}


def check(info: dict, w: int, h: int, c: dict) -> list:
    """Why a clip is not usable; empty = fine. Etsy takes 5-15 s; the factory keeps well under 100 MB."""
    bad = []
    if info["codec"] != "h264": bad.append(f"codec {info['codec']}")
    if (info["width"], info["height"]) != (w, h): bad.append(f"size {info['width']}x{info['height']}")
    if info["pix_fmt"] != "yuv420p": bad.append(f"pixel format {info['pix_fmt']}")
    if not 5.0 <= info["seconds"] <= 15.0: bad.append(f"{info['seconds']} s, outside 5-15")
    if info["bytes"] > 90_000_000: bad.append(f"{info['bytes'] / 1e6:.0f} MB")
    if info["audio"]: bad.append("has a sound track")
    return bad


def make_one(card: dict, dest_dir: Path, c: dict, only: str = "", title: str = "") -> dict:
    sc = scenes_for(card, c); W = int(c["size"]); rec = {"scenes": [n for n, _, _ in sc]}
    dest_dir.mkdir(parents=True, exist_ok=True)
    if only != "vertical":
        p = dest_dir / "video-listing.mp4"; encode(frames(sc, c), (W, W), p, c); info = probe(p, c)
        bad = check(info, W, W, c)
        if bad: p.unlink(missing_ok=True); raise RuntimeError("listing clip failed its check: " + ", ".join(bad))
        rec.update(listing=p, seconds=info["seconds"], listing_bytes=info["bytes"])
    if only != "listing":
        mk, (w, h) = vertical_frame_maker(card, c, title)
        p = dest_dir / "video-vertical.mp4"; encode((mk(fr) for fr in frames(sc, c)), (w, h), p, c); info = probe(p, c)
        bad = check(info, w, h, c)
        if bad: p.unlink(missing_ok=True); raise RuntimeError("vertical clip failed its check: " + ", ".join(bad))
        rec.update(vertical=p, seconds=info["seconds"], vertical_bytes=info["bytes"])
    return rec


# ---------------------------------------------------------------- commands
def all_cards():
    for d in json.loads((QUEUE / "03-designs.json").read_text())["designs"]:
        for v in d.get("variants", []): yield d, v


def titles() -> dict:
    p = QUEUE / "05-listings.json"
    return {l.get("variant_id"): l.get("title") or "" for l in (json.loads(p.read_text()).get("listings", []) if p.exists() else [])}


def cmd_make(a):
    from queuefile import DesignsWriter
    c = cfg(); want = set(a.variant or []); T = titles(); todo = []
    for d, v in all_cards():
        if v.get("status") not in ("approved", "hov_star"): continue
        f = v.get("files") or {}
        if want and v["variant_id"] not in want: continue
        if not f.get("card"): continue
        vid = v.get("video") or {}
        if vid.get("listing") and (OUT / vid["listing"]).exists() and not a.redo and not want and not a.scratch: continue
        todo.append((d, v))
    if a.sample: todo = spread(todo, a.sample)
    w = None if a.scratch else DesignsWriter(QUEUE / "03-designs.json"); ok = fail = 0; t0 = time.time()
    print(f"REEL: {len(todo)} design(s) to make" + (" (scratch, nothing recorded)" if a.scratch else ""), flush=True)
    for d, v in todo:
        f = v["files"]; dest = Path(a.scratch) / v["variant_id"] if a.scratch else (OUT / f["card"]).parent; t1 = time.time()
        try:
            rec = make_one(v, dest, c, a.only or "", T.get(v["variant_id"], ""))
        except Exception as ex:
            fail += 1; print(f"  FAILED {v['variant_id']}: {type(ex).__name__}: {str(ex)[:200]}", flush=True); continue
        ok += 1; print(f"  {v['variant_id']}: {rec['seconds']} s, {len(rec['scenes'])} scenes, {time.time() - t1:.0f} s to make", flush=True)
        if w:
            old = v.get("video") or {}
            new = {**{k: old[k] for k in ("listing", "vertical", "listing_bytes", "vertical_bytes") if k in old},
                   **{k: (str(x.relative_to(OUT)) if isinstance(x, Path) else x) for k, x in rec.items()}, "at": datetime.now().isoformat(timespec="seconds")}
            w.patch(d["concept_id"], v["variant_id"], video=new)      # a remade clip has no verdict and is not on Etsy: the old ones are dropped
            w.flush()
    print(f"done: {ok} made, {fail} failed, {time.time() - t0:.0f} s")
    return 1 if fail and not ok else 0


def set_verdict(variant_id: str, verdict: str | None, note: str = "") -> dict:
    """keep | redo | None on a design's video. Returns the video record. Raises KeyError (unknown design / no video) or ValueError (bad verdict)."""
    if verdict not in ("keep", "redo", None): raise ValueError("verdict must be keep, redo or none")
    from queuefile import DesignsWriter
    for d, v in all_cards():
        if v.get("variant_id") == variant_id:
            if not (v.get("video") or {}).get("listing"): raise KeyError("no video")
            vid = {**v["video"], "verdict": verdict, "verdict_at": datetime.now().isoformat(timespec="seconds"), "note": (note or "")[:500]}
            if verdict is None: vid.pop("verdict"); vid.pop("verdict_at")
            w = DesignsWriter(QUEUE / "03-designs.json"); w.patch(d["concept_id"], variant_id, video=vid); w.flush(); return vid
    raise KeyError("unknown design")


def cmd_verdict(a):
    try: v = set_verdict(a.variant, None if a.verdict == "none" else a.verdict, a.note or "")
    except (KeyError, ValueError) as ex: sys.exit(f"not saved: {ex}")
    print(f"{a.variant}: {v.get('verdict') or 'no verdict'}")


def cmd_etsy(a):
    """Kept listing videos -> their Etsy listings (active or draft). One call per listing; the listing's state, title and photo count are read before
    and after. Dry run unless --apply."""
    import herald as H, queuefile
    want = set(a.variant or []); cards = {v["variant_id"]: v for _, v in all_cards()}
    lock = queuefile.hold_records(QUEUE, "reel etsy") if a.apply else None
    pub_path = QUEUE / "07-published.json"; pub = json.loads(pub_path.read_text())
    e = H.env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run herald.py whoami first")
    todo = []
    for p in pub["published"]:
        v = cards.get(p.get("variant_id")) or {}; vid = v.get("video") or {}
        if not p.get("listing_id") or p.get("etsy_state") not in ("active", "draft") or (want and p["variant_id"] not in want): continue
        if v.get("status") not in ("approved", "hov_star"): continue
        if vid.get("verdict") != "keep" or not vid.get("listing") or not (OUT / vid["listing"]).exists(): continue
        if (p.get("video") or {}).get("made_at") == vid.get("at"): continue          # this clip is already there
        todo.append((p, vid))
    print(f"REEL etsy: {len(todo)} listing(s) with a kept video not yet on Etsy" + ("" if a.apply else " (dry run; --apply sends)"))
    ok = fail = 0
    if todo:
        with H.client() as c:
            for p, vid in todo:
                lid = p["listing_id"]; path = OUT / vid["listing"]
                print(f"  {lid} {p['variant_id']}: {path.name}, {path.stat().st_size / 1e6:.1f} MB, {vid.get('seconds')} s", flush=True)
                if not a.apply: ok += 1; continue
                try:
                    cur = c.get(f"/listings/{lid}"); cur.raise_for_status(); cur = cur.json()
                    if cur.get("state") not in ("active", "draft"): print(f"    state {cur.get('state')}, skipped"); continue
                    before = c.get(f"/listings/{lid}/videos"); before.raise_for_status(); before = before.json().get("results", [])
                    p["before_video"] = {"at": datetime.now().isoformat(timespec="seconds"), "videos": [x.get("video_id") for x in before]}; queuefile.save_records(pub_path, pub)
                    with open(path, "rb") as fh:
                        r = c.post(f"/shops/{shop_id}/listings/{lid}/videos", files={"video": (path.name, fh, "video/mp4")}, data={"name": path.name}, timeout=300)
                    if r.status_code not in (200, 201): raise RuntimeError(f"upload failed {r.status_code}: {r.text[:300]}")
                    after = c.get(f"/listings/{lid}"); after.raise_for_status(); after = after.json()
                    if (after.get("state"), after.get("title")) != (cur.get("state"), cur.get("title")): raise RuntimeError("the listing's state or title changed")
                    p["video"] = {"video_id": r.json().get("video_id"), "made_at": vid.get("at"), "uploaded_at": datetime.now().isoformat(timespec="seconds")}
                    queuefile.save_records(pub_path, pub); ok += 1; print("    uploaded", flush=True)
                except Exception as ex:
                    fail += 1; print(f"    FAILED: {type(ex).__name__}: {str(ex)[:250]}", flush=True)
                    if "429" in str(ex): print("    Etsy's limit reached, stopping"); break
    print(f"done: {ok} {'uploaded' if a.apply else 'would be uploaded'}, {fail} failed")
    return 1 if fail else 0


def main():
    ap = argparse.ArgumentParser(description="REEL: listing and social videos from a design's own files"); sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make"); m.add_argument("--variant", action="append"); m.add_argument("--sample", type=int, default=0); m.add_argument("--redo", action="store_true")
    m.add_argument("--only", choices=["listing", "vertical"]); m.add_argument("--scratch"); m.set_defaults(fn=cmd_make)
    v = sub.add_parser("verdict"); v.add_argument("variant"); v.add_argument("verdict", choices=["keep", "redo", "none"]); v.add_argument("--note"); v.set_defaults(fn=cmd_verdict)
    e = sub.add_parser("etsy"); e.add_argument("--variant", action="append"); e.add_argument("--apply", action="store_true"); e.set_defaults(fn=cmd_etsy)
    p = sub.add_parser("probe"); p.add_argument("file"); p.set_defaults(fn=lambda a: print(json.dumps(probe(Path(a.file).resolve()), indent=1)))
    a = ap.parse_args(); sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
