#!/usr/bin/env python3
# tests/test_drops.py rev1 - 2026-11-15 PST. The ewhaus drop line (agents/drops.py, BENCH /drops) on a scratch root: a drop, candidates (cut-out
# PNG and opaque JPG), the name check, keep/kill and the cap of 12, print specs, DTF export (size, DPI, transparency), stages, release, and the
# brand boundary. OCR is stubbed. The real queue/20-drops.json, out/ewhaus and ewhaus/words are not touched.
# Run: .venv/bin/python tests/test_drops.py
import asyncio, json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "agents"))
os.environ.setdefault("BENCH_AUTH_FILE", str(Path(tempfile.mkdtemp()) / "auth"))
from PIL import Image, ImageDraw
import drops, brand
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
def refused(n, fn, exc=ValueError, word=""):
    try: fn(); check(n + " is refused", False)
    except exc as e: check(n + " is refused", word in str(e), str(e))

T = Path(tempfile.mkdtemp())
drops.ROOT = T; drops.DROPS = T / "queue" / "20-drops.json"; drops.OUTDIR = T / "out" / "ewhaus" / "drops"; drops.WORDS = T / "ewhaus" / "words"
OCR = {}; drops.ocr_words = lambda p: OCR.get(Path(p).name, [])
def art(name, w=1200, h=800, alpha=True):
    im = Image.new("RGBA" if alpha else "RGB", (w, h), (0, 0, 0, 0) if alpha else (255, 255, 255))
    ImageDraw.Draw(im).rectangle([100, 100, w - 101, h - 101], fill=(244, 184, 166, 255) if alpha else (244, 184, 166))
    p = T / name; im.save(p); return p

# ---- a drop
refused("a niche ewhaus doesn't have", lambda: drops.new_drop("X", "christmas", "s"), word="niche must be one of")
refused("a drop with no story", lambda: drops.new_drop("X", "spiritual", "  "))
d = drops.new_drop("Sovereign Children", "spiritual", "Raised to break the curse, free by their own design.")
did = d["drop_id"]
check("the drop is stamped ewhaus", d["brand"] == "ewhaus" and brand.of(d) == "ewhaus")
check("it takes 12 pieces from the config", d["target"] == 12)
check("a words file is made for Hov's phrases", (T / d["words_file"]).exists())
check("a new drop is at the brief stage", drops.stage(drops.find(drops.read(), did)) == "brief")
refused("the same drop twice", lambda: drops.new_drop("Sovereign Children", "spiritual", "again"), word="exists")

# ---- candidates
p1 = drops.add_piece(did, art("angel.png"))
check("a piece is stamped ewhaus and copied in", p1["brand"] == "ewhaus" and (T / p1["file"]).exists() and p1["piece_id"] == "p01")
check("a small preview is made for BENCH", (T / p1["preview"]).exists() and max(Image.open(T / p1["preview"]).size) <= 900)
p2 = drops.add_piece(did, art("mock.jpg", alpha=False))
check("an opaque JPG is taken but marked not a print file", p2["transparent"] is False)
refused("a file that isn't an image", lambda: drops.add_piece(did, T / "x.txt"), word="a piece is an image")
OCR["shop.png"] = ["kindness above all", "EwDsgnCo"]
p3 = drops.add_piece(did, art("shop.png"))
check("a piece that reads EwDsgnCo is held", "ewdsgnco" in drops.piece_hold(p3))
refused("keeping a held piece", lambda: drops.set_verdict(did, p3["piece_id"], "keep"), word="held")
check("a held piece can still be killed", drops.set_verdict(did, p3["piece_id"], "kill")["verdict"] == "kill")
OCR["own.png"] = ["ewhaus"]
check("ewhaus may carry its own name", drops.piece_hold(drops.add_piece(did, art("own.png"))) == "")

# ---- the cut: at most 12 kept
for i in range(12): drops.add_piece(did, art(f"c{i}.png", 600, 900))
ids = [p["piece_id"] for p in drops.find(drops.read(), did)["pieces"] if p["piece_id"] not in (p2["piece_id"], p3["piece_id"])]
for pid in ids[:12]: drops.set_verdict(did, pid, "keep")
refused("a 13th keep", lambda: drops.set_verdict(did, ids[12], "keep"), word="12 pieces are kept")
check("keeping a kept piece again is fine", drops.set_verdict(did, ids[0], "keep", note="the scrawl should be bigger")["verdict"] == "keep")
check("a note is kept with its history", drops.add_note(did, ids[0], "peach, not orange")["notes"][-1]["text"] == "peach, not orange")
check("12 kept and nothing specced is finishing", drops.stage(drops.find(drops.read(), did)) == "finishing")

# ---- specs
refused("a location ewhaus doesn't print", lambda: drops.set_spec(did, ids[0], ["pocket:4x4"]), word="location must be one of")
refused("a size written wrong", lambda: drops.set_spec(did, ids[0], ["back:12by14"]), word="location:WIDTHxHEIGHT")
refused("two prints in one place", lambda: drops.set_spec(did, ids[0], ["back:12x14", "back:10x10"]), word="one print per location")
refused("no prints", lambda: drops.set_spec(did, ids[0], []))
C = drops.cfg(); real_cfg = drops.cfg
drops.cfg = lambda: {**C, "max_transfer_in": [11, 17], "locations": {**C["locations"], "front_chest": {"label": "Front chest", "max_in": [4.5, 4.5]}}}
refused("a print over the location's largest", lambda: drops.set_spec(did, ids[0], ["front_chest:5x4"]), word="at most 4.5x4.5")
refused("a print over the largest transfer", lambda: drops.set_spec(did, ids[0], ["back:12x18"]), word="largest transfer")
check("a print that fits turned sideways passes", drops.set_spec(did, ids[0], ["back:17x11"])["spec"]["prints"][0]["w_in"] == 17)
drops.cfg = real_cfg
s = drops.set_spec(did, ids[0], ["back:12x14", "front_chest:4x4"], ["black", "light gray"])["spec"]
check("a spec keeps the prints, colors and the default blank", len(s["prints"]) == 2 and s["colors"] == ["black", "light gray"] and s["blank"] == "tapstitch-R00037")

# ---- DTF export
r = drops.export(did, ids[0])[0]
f = {x["location"]: x for x in r["files"]}
im = Image.open(T / f["back"]["file"])
check("the back file fits 12x14 in at 300 DPI, aspect kept", im.size[0] <= 3600 and im.size[1] <= 4200 and abs(im.size[0] / im.size[1] - 1000 / 600) < 0.01, im.size)
check("it is tagged 300 DPI and keeps its transparency", round(im.info.get("dpi", (0,))[0]) == 300 and im.mode == "RGBA")
check("the art is trimmed to its edges first", im.getchannel("A").getbbox() == (0, 0) + im.size, im.getchannel("A").getbbox())
check("a big print from a small source is marked soft", f["back"]["soft"] is True and f["back"]["source_dpi"] < 200, f["back"])
check("the chest file is 4 in wide", f["front_chest"]["px"][0] == 1200)
op = drops.find(drops.read(), did)
jp = next(p for p in op["pieces"] if p["piece_id"] == p2["piece_id"])
drops.set_spec(did, jp["piece_id"], ["back:10x10"])
check("an opaque image makes no DTF file", "no transparent background" in drops.export(did, jp["piece_id"])[0]["error"])
check("a spec changed after export needs a new file", (drops.set_spec(did, ids[0], ["back:11x14"]) and "no DTF file for back 11.0x14.0 in" in drops.spec_gaps(next(p for p in drops.find(drops.read(), did)["pieces"] if p["piece_id"] == ids[0]))))

# ---- ready and release
refused("releasing a drop that isn't ready", lambda: drops.release(did), word="not ready")
for pid in ids[:12]: drops.set_spec(did, pid, ["back:11x14"])
made = drops.export(did)
check("export of the whole drop makes one file per kept piece", len(made) == 12 and all(m.get("files") for m in made), [m.get("error") for m in made])
check("12 kept, specced and exported is ready", drops.stage(drops.find(drops.read(), did)) == "ready")
check("release marks the date and the stage", drops.release(did)["released_at"] and drops.stage(drops.find(drops.read(), did)) == "released")

# ---- the boundary
check("an ewhaus piece is never sold as files", "never sold as files" in brand.held(p1, as_files=True))
check("an ewhaus piece is never listed in the EwDsgnCo shop", "no listings in the EwDsgnCo shop" in brand.held(p1, for_herald=True))
data = json.loads(drops.DROPS.read_text()); data["drops"].append({**data["drops"][0], "drop_id": "x-ewd", "brand": "ewdsgnco", "pieces": []}); drops.DROPS.write_text(json.dumps(data))
refused("changing a drop that isn't ewhaus", lambda: drops.add_note("x-ewd", "p01", "x"), word="not an ewhaus record")
night = " ".join((ROOT / "agents" / f).read_text() for f in ("foreman.py", "typeset.py", "picset.py", "herald.py", "scribe.py"))
check("no nightly agent reads the drop records", "20-drops" not in night and "import drops" not in night)

# ---- BENCH routes (called directly; the real files are not touched)
from bench import app as A
from fastapi import HTTPException
g = json.loads(A.drops_data(did).body)
check("BENCH lists the drop and its pieces with preview URLs", g["drop"]["drop_id"] == did and g["drop"]["pieces"][0]["img"].startswith("/files/drops/"), g["drop"]["pieces"][0].get("img"))
check("BENCH shows the held piece's reason", any("ewdsgnco" in p["hold"] for p in g["drop"]["pieces"]))
try: A.drops_data("nope"); check("an unknown drop is a 404", False)
except HTTPException as e: check("an unknown drop is a 404", e.status_code == 404)
d2 = A.drops_new(A.DropNew(title="Dust and Sage", niche="festival", story="After hours at the edge of the desert."))["drop"]
class Req:
    def __init__(s, b): s.b = b
    async def body(s): return s.b
art("up.png").rename(T / "up2.png")
u = asyncio.run(A.drops_upload(Req((T / "up2.png").read_bytes()), d2, "up2.png"))
check("an upload from BENCH becomes a piece", u["piece"] == "p01" and u["hold"] == "")
try: asyncio.run(A.drops_upload(Req(b"x"), d2, "../evil.png")); check("a path in the upload name is refused", False)
except HTTPException as e: check("a path in the upload name is refused", e.status_code == 400)
try: A.drops_verdict(A.DropVerdict(drop=d2, piece="p01", verdict="maybe")); check("a verdict that isn't keep or kill is a 400", False)
except HTTPException as e: check("a verdict that isn't keep or kill is a 400", e.status_code == 400)
check("BENCH keep and spec", A.drops_verdict(A.DropVerdict(drop=d2, piece="p01", verdict="keep"))["verdict"] == "keep"
      and A.drops_spec(A.DropSpec(drop=d2, piece="p01", prints=[{"location": "back", "w_in": 12, "h_in": 14}]))["spec"]["prints"][0]["location"] == "back")
check("BENCH export", A.drops_export(A.DropOnly(drop=d2, piece="p01"))["made"][0]["files"][0]["px"][1] <= 4200)
check("the page exists with its header link", 'href="/drops" class="on"' in (ROOT / "bench" / "drops.html").read_text())
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
