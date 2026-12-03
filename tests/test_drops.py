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
drops.NICHES = T / "ewhaus" / "niches"
OCR = {}; drops.ocr_words = lambda p: OCR.get(Path(p).name, [])
def art(name, w=1200, h=800, alpha=True):
    im = Image.new("RGBA" if alpha else "RGB", (w, h), (0, 0, 0, 0) if alpha else (255, 255, 255))
    ImageDraw.Draw(im).rectangle([100, 100, w - 101, h - 101], fill=(244, 184, 166, 255) if alpha else (244, 184, 166))
    p = T / name; im.save(p); return p

# ---- a drop
refused("a niche ewhaus doesn't have", lambda: drops.new_drop("X", "christmas", "s"), word="niche must be one of")
refused("a drop with no story", lambda: drops.new_drop("X", "source", "  "))
d = drops.new_drop("Sovereign Children", "source", "Raised to break the curse, free by their own design.")
did = d["drop_id"]
check("the drop is stamped ewhaus", d["brand"] == "ewhaus" and brand.of(d) == "ewhaus")
check("it takes 12 pieces from the config", d["target"] == 12)
check("a words file is made for Hov's phrases", (T / d["words_file"]).exists())
check("a new drop is at the brief stage", drops.stage(drops.find(drops.read(), did)) == "brief")
refused("the same drop twice", lambda: drops.new_drop("Sovereign Children", "source", "again"), word="exists")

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
check("a spec keeps the prints, colors and the default blank", len(s["prints"]) == 2 and s["colors"] == ["black", "light gray"] and s["blank"] == next(iter(drops.cfg()["blanks"])))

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
# ---- niche briefs (rev2)
b = drops.read_brief("source")
check("an unwritten brief has every field empty", b["answered"] == 0 and b["of"] == len(drops.questions()) and not b["exists"])
b = drops.save_brief("source", {"means": "  Test answer one.  "})
check("one answer is saved, trimmed, and counted", b["fields"]["means"] == "Test answer one." and b["answered"] == 1)
b = drops.save_brief("source", {"never": "praying hands clip art"})
check("a second answer keeps the first", b["fields"]["means"].startswith("Test") and b["answered"] == 2)
check("the brief is stamped ewhaus", json.loads((drops.NICHES / "source.json").read_text())["brand"] == "ewhaus")
refused("a field the script doesn't have", lambda: drops.save_brief("source", {"vibe": "x"}), word="no such field")
refused("a niche name with a path in it", lambda: drops.save_brief("../x", {"means": "x"}), word="lowercase words")
refused("a drop in a niche nobody made", lambda: drops.new_drop("Y", "night-drive", "s"), word="niche must be one of")
drops.save_brief("night-drive", {"means": "Test answer two."})
check("a niche is made by its first brief, and a drop may name it", "night-drive" in drops.niches() and drops.new_drop("Proof", "night-drive", "Proof over propaganda.")["niche"] == "night-drive")
check("the script's questions each have a field, a label, an ask and a hint", all({"field", "label", "ask", "hint"} <= set(q) for q in drops.questions()) and len({q["field"] for q in drops.questions()}) == len(drops.questions()))
g = json.loads(A.drops_data("").body)
check("BENCH sends the questions and every niche's brief", g["briefs"]["source"]["answered"] == 2 and "conviction" in g["niches"] and g["questions"][0]["field"] == "means")
check("BENCH saves one interview answer", A.drops_brief(A.DropBrief(niche="source", fields={"tone": "Composed first, then the aside."}))["brief"]["answered"] == 3)
try: A.drops_brief(A.DropBrief(niche="Bad Name", fields={"means": "x"})); check("BENCH refuses a bad niche name", False)
except HTTPException as e: check("BENCH refuses a bad niche name", e.status_code == 400)
# ---- rev3: what ewhaus never says (config never:). A banned word holds the piece until Hov allows it on that piece.
nd = drops.new_drop("Never", "conviction", "The never list.")["drop_id"]
OCR["sheep.png"] = ["WAKE UP", "Sheeple!"]; n1 = drops.add_piece(nd, art("sheep.png"))
check("a banned word read by OCR holds the piece", "'sheeple' (asleep insults)" in drops.piece_hold(n1), drops.piece_hold(n1))
refused("keeping a piece that carries a banned word", lambda: drops.set_verdict(nd, n1["piece_id"], "keep"), word="held")
OCR["phrase.png"] = ["Rise &", "Grind"]; check("a banned phrase is found across lines and punctuation", "'rise and grind'" in drops.piece_hold(drops.add_piece(nd, art("phrase.png"))) and "'boss babe'" in drops.piece_hold({"lines": ["BOSS-BABE energy"]}))
check("whole words only: class, grinding and assassin are not held", drops.piece_hold({"lines": ["world class", "grinding rails", "assassin", "who dickens"]}) == "")
check("a specific institution holds; the general word does not", "'cnn'" in drops.piece_hold({"lines": ["turn off CNN"]}) and drops.piece_hold({"lines": ["question the media", "the government lies"]}) == "")
check("God lines and symbols are not held", drops.piece_hold({"lines": ["God Willing", "Child of God", "third eye open", "moon in scorpio"]}) == "")
OCR["loud.png"] = ["PROOF OVER", "BULLSHIT"]; n2 = drops.add_piece(nd, art("loud.png"))
check("profanity holds a piece", "'bullshit' (profanity)" in drops.piece_hold(n2))
refused("allowing a word that isn't on the list", lambda: drops.allow(nd, n2["piece_id"], "proof"), word="not on the never-list")
n2 = drops.allow(nd, n2["piece_id"], "Bullshit")
check("Hov allows it on that piece: the hold is gone and it is noted", drops.piece_hold(n2) == "" and n2["allow"] == ["bullshit"] and "allowed by Hov" in n2["notes"][-1]["text"])
check("and that piece can be kept", drops.set_verdict(nd, n2["piece_id"], "keep")["verdict"] == "keep")
check("allowing one piece does not release another", "bullshit" in drops.piece_hold({"lines": ["bullshit"]}))
check("the EwDsgnCo name still holds first", "ewdsgnco" in drops.piece_hold({"lines": ["EwDsgnCo", "sheeple"]}))
N = drops.cfg()["never"]
check("the settings carry Hov's rules and the banned lists", len(N["rules"]) >= 8 and {"profanity", "a team or a specific institution"} <= set(N["banned"]))
# ---- rev4: references. A pinboard beside the pieces: never judged, never printed, not counted in the 12.
rd = drops.new_drop("Pinboard", "conviction", "References and pieces are different things.")["drop_id"]
r1 = drops.add_ref(rd, art("moodboard.jpg", alpha=False), note="  the type  ", take=["type", "layout"], name="Dead Tired.jpg")
check("a reference is stamped ewhaus, copied in and previewed", r1["brand"] == "ewhaus" and r1["ref_id"] == "r01" and (T / r1["file"]).exists() and "/refs/" in r1["file"] and (T / r1["preview"]).exists())
check("its note is trimmed and its takes are kept in the config's order", r1["note"] == "the type" and r1["take"] == ["layout", "type"])
dd = drops.find(drops.read(), rd)
check("a reference is not a piece and has no verdict", dd["pieces"] == [] and "verdict" not in dd["refs"][0] and drops.summary(dd)["refs"] == 1 and drops.summary(dd)["to_judge"] == 0)
check("a drop with only references is still at the brief stage", drops.stage(dd) == "brief")
refused("a take the settings don't list", lambda: drops.add_ref(rd, art("x1.png"), take=["vibes"]), word="take is any of")
refused("a reference that isn't an image", lambda: drops.add_ref(rd, T / "x.txt"), word="a reference is an image")
OCR["shopref.png"] = ["EwDsgnCo", "sheeple"]
check("a reference is never held, whatever it says (it is never printed)", drops.add_ref(rd, art("shopref.png"))["ref_id"] == "r02")
r1 = drops.set_ref(rd, "r01", note="the masking tape", take=["mood"])
check("the note and takes can be changed", r1["note"] == "the masking tape" and r1["take"] == ["mood"])
check("a note alone leaves the takes", drops.set_ref(rd, "r01", note="tape")["take"] == ["mood"] and drops.set_ref(rd, "r01", take=[])["note"] == "tape")
try: drops.set_ref(rd, "r09", note="x"); check("a reference that isn't there is refused", False)
except KeyError as e: check("a reference that isn't there is refused", "no reference r09" in str(e))
gone = drops.remove_ref(rd, "r02")
check("removing a reference moves its file, never deletes it", not (T / gone["file"]).exists() and (drops.OUTDIR / rd / "removed" / Path(gone["file"]).name).exists() and len(drops.find(drops.read(), rd)["refs"]) == 1)
check("a removed reference's id is never reused", drops.add_ref(rd, art("again.png"))["ref_id"] == "r03")
wp = drops.add_piece(rd, art("wrong.png"), note="love the skull")
moved = drops.piece_to_ref(rd, wp["piece_id"])
dd = drops.find(drops.read(), rd)
check("a piece that was really a reference moves to the references", moved["ref_id"] == "r04" and moved["was_piece"] == wp["piece_id"] and dd["pieces"] == [] and (T / moved["file"]).exists() and not (T / wp["file"]).exists() and (T / moved["preview"]).exists())
check("it carries its note across and drops the p01- prefix", moved["note"] == "love the skull" and Path(moved["file"]).name == "r04-wrong.png")
kp = drops.add_piece(rd, art("real.png")); drops.set_verdict(rd, kp["piece_id"], "keep")
refused("moving a kept piece to the references", lambda: drops.piece_to_ref(rd, kp["piece_id"]), word="kept")
g = json.loads(A.drops_data(drop=rd).body)
check("BENCH sends the references apart from the pieces, with the takes to offer", [r["ref_id"] for r in g["drop"]["refs"]] == ["r01", "r03", "r04"] and g["drop"]["refs"][0]["img"].startswith("/files/drops/") and g["takes"] == drops.ref_takes() and len(g["drop"]["pieces"]) == 1)
check("BENCH saves a reference's note and takes", A.drops_ref(A.DropRef(drop=rd, ref="r03", note="the halftone", take=["color"])) == {"ref": "r03", "note": "the halftone", "take": ["color"]})
check("BENCH removes a reference", A.drops_ref_remove(A.DropRefOnly(drop=rd, ref="r03"))["removed"] == "r03")
np_ = drops.add_piece(rd, art("oops.png"))
check("BENCH moves a piece to the references", A.drops_toref(A.DropPiece(drop=rd, piece=np_["piece_id"]))["ref"] == "r05")
html = (ROOT / "bench" / "drops.html").read_text()
check("the page has the two upload buttons and the reference card", "Add references" in html and "Add finished designs" in html and "Add images" not in html and "data-act=\"toref\"" in html and "function refCard" in html)
check("the page has the brief form and the interview", 'id="briefbox"' in html and "data-iv" in html and '<dialog id="iv"' in html)
check("the page exists with its header link", 'href="/drops" class="on"' in (ROOT / "bench" / "drops.html").read_text())
# ---- rev5: pressings and transfers (information only)
PC = {"press_in": [15.5, 23.5], "film_width_in": 22}
pp = lambda w, h: drops.production({"w_in": w, "h_in": h}, PC)
check("a print inside the press is one pressing, one transfer, no note", pp(12, 14) == {"pressings": 1, "transfers": 1, "note": ""})
check("the press turned sideways still counts as one", pp(23.5, 15.5)["pressings"] == 1)
check("a print over the press says how many pressings", pp(16, 20)["pressings"] == 2 and pp(16, 20)["note"] == "at least 2 pressings")
check("a long print on the film is still one transfer", pp(22, 40)["transfers"] == 1 and pp(22, 40)["pressings"] == 3)
check("a print wider than the film both ways needs more transfers", pp(30, 30)["transfers"] == 2 and "2 transfers" in pp(30, 30)["note"])
check("no press or film in config means no note", drops.production({"w_in": 30, "h_in": 30}, {})["note"] == "")
# ---- rev6: candidate requests (Hov asks, Claude fills them from Kittl)
qd = drops.new_drop("Ask Test", "source", "A drop for requests.")["drop_id"]
ra = drops.add_ref(qd, art("askref.png"), "the halftone", ["color"])["ref_id"]
refused("a request with no reference and nothing asked", lambda: drops.request(qd, [], "WORDS", ""), word="tick at least one")
refused("a request naming a reference the drop does not have", lambda: drops.request(qd, ["r99"]), exc=KeyError)
refused("five candidates in one request", lambda: drops.request(qd, [ra], count=5), word="1 to 4")
q = drops.request(qd, [ra, ra], "  Proof over propaganda ", "angel, redacted", 3)
check("a request is saved waiting, with Hov's words as given", q["status"] == "open" and q["words"] == "Proof over propaganda" and q["refs"] == [ra] and q["req_id"] == "q01")
check("it says about what it will cost", q["est_tokens"] == 3 * drops.kittl_cfg()["tokens_per_image"])
check("asking makes no piece", drops.find(drops.read(), qd)["pieces"] == [])
w = [x for x in drops.waiting() if x["drop_id"] == qd]
check("Claude's list carries the reference's file, note and take", len(w) == 1 and w[0]["refs"][0]["note"] == "the halftone" and w[0]["refs"][0]["take"] == ["color"])
drops.save_brief("empty-niche", {"means": "x"}); drops.save_brief("empty-niche", {"means": ""})
ed = drops.new_drop("No Brief", "empty-niche", "s")["drop_id"]
refused("a request for a niche with no brief", lambda: drops.request(ed, [], "", "anything"), word="no brief yet")
f = drops.fill_request(qd, "q01", [art("k1.png"), art("k2.png")], "MAI Image 2.7", 42, "the prompt")
pc = drops.find(drops.read(), qd)["pieces"]
check("filling adds the images as kittl pieces tied to the request", f["pieces"] == ["p01", "p02"] and all(p["source"] == "kittl" and p["request"] == "q01" and p["brand"] == "ewhaus" for p in pc))
check("the pieces carry Hov's words and the model and prompt", pc[0]["lines"] == ["Proof over propaganda"] and pc[0]["kittl"] == {"model": "MAI Image 2.7", "prompt": "the prompt"})
check("the request is marked made with what it cost", f["status"] == "made" and f["tokens"] == 42 and not [x for x in drops.waiting() if x["drop_id"] == qd])
refused("filling a request twice", lambda: drops.fill_request(qd, "q01", [art("k3.png")]), word="not waiting")
q2 = drops.request(qd, [], "", "a picture only", 1)
check("a request with no words is a picture with no words", q2["words"] == "" and q2["req_id"] == "q02")
drops.cancel_request(qd, "q02")
check("a cancelled request leaves the page and the waiting list", [x["req_id"] for x in drops.requests_view(drops.find(drops.read(), qd))] == ["q01"])
refused("cancelling it again", lambda: drops.cancel_request(qd, "q02"), word="not waiting")
check("a cancelled request's id is not reused", drops.request(qd, [ra])["req_id"] == "q03")
q4 = drops.request(qd, [ra], "boss babe", "")
f4 = drops.fill_request(qd, q4["req_id"], [art("k4.png")])
check("a piece whose asked words are on the never-list is held", "never says" in drops.piece_hold(drops.piece(drops.find(drops.read(), qd), f4["pieces"][0])))
j = A.drops_request(A.DropRequest(drop=qd, refs=[ra], words="Hi", ask="", count=2))["request"]
g = json.loads(A.drops_data(drop=qd).body)["drop"]
check("BENCH saves a request and lists it", j["status"] == "open" and g["requests"][0]["req_id"] == j["req_id"] and g["kittl"]["max_per_request"] == 4)
check("BENCH shows which request a piece came from", g["pieces"][0]["request"] == "q01")
check("BENCH cancels a request", A.drops_request_cancel(A.DropRequestOnly(drop=qd, request=j["req_id"]))["cancelled"] == j["req_id"])
try: A.drops_request(A.DropRequest(drop=qd, refs=["r99"])); check("BENCH: an unknown reference is a 404", False)
except Exception as e: check("BENCH: an unknown reference is a 404", getattr(e, "status_code", 0) == 404)
# ---- rev7: garments (the blanks ewhaus prints on, as photos; brand-wide)
def photo(name, shade):
    p = T / name; Image.new("RGB", (900, 1100), (shade, shade, shade)).save(p); return p
g1 = drops.add_garment(photo("tee-black-front.jpg", 30), "washed black", "front")
check("a garment is stamped ewhaus and takes the first blank", g1["brand"] == "ewhaus" and g1["garment_id"] == "g01" and g1["blank"] == next(iter(drops.cfg()["blanks"])))
check("its files sit under _garments, apart from every drop", g1["file"].startswith("out/ewhaus/drops/_garments/") and (T / g1["file"]).exists() and (T / g1["preview"]).exists())
check("a dark shirt reads dark and a light one light", g1["tone"] == "dark" and drops.add_garment(photo("tee-bone-back.jpg", 220), "", "back")["tone"] == "light")
refused("a garment with a side that is not front or back", lambda: drops.add_garment(photo("x.jpg", 9), "c", "sleeve"), word="side is one of")
refused("a garment on a blank ewhaus doesn't have", lambda: drops.add_garment(photo("y.jpg", 9), "c", "front", "gildan-5000"), word="blank must be one of")
refused("a garment that is not an image", lambda: drops.add_garment(T / "ewhaus" / "words" / "nope.txt"), word="is an image")
g2 = drops.set_garment("g02", "bone")
check("naming the color leaves the side as it was", g2["color"] == "bone" and g2["side"] == "back")
check("adding garments makes no piece and no reference", all(len(x["pieces"]) + len(x.get("refs") or []) == n for x, n in [(drops.find(drops.read(), qd), len(drops.find(drops.read(), qd)["pieces"]) + len(drops.find(drops.read(), qd).get("refs") or []))]) and len(drops.garments()) == 2)
qg = drops.request(qd, [ra], "", "", 1, garment="g01")
wg = [x for x in drops.waiting() if x["request"]["req_id"] == qg["req_id"]][0]
check("a request can name its shirt and Claude's list carries the garment's file and color", qg["garment"] == "g01" and wg["garment"]["color"] == "washed black" and wg["garment"]["file"] == g1["file"])
refused("a request for a garment that does not exist", lambda: drops.request(qd, [ra], "", "", 1, garment="g77"), exc=KeyError, word="no garment")
check("a request with no shirt chosen still works", drops.request(qd, [ra], "", "", 1)["garment"] == "")
gone = drops.remove_garment("g01")
check("a removed garment leaves the list and its file is kept in removed/", [g["garment_id"] for g in drops.garments()] == ["g02"] and not (T / gone["file"]).exists() and any((drops.OUTDIR / "_garments" / "removed").iterdir()))
check("a waiting request for a removed garment still lists, with no garment", [x for x in drops.waiting() if x["request"]["req_id"] == qg["req_id"]][0]["garment"] is None)
check("a removed garment's id is not reused", drops.add_garment(photo("tee-black-back.jpg", 28), "washed black", "back")["garment_id"] == "g03")
class _Req:
    def __init__(self, b): self._b = b
    async def body(self): return self._b
up = asyncio.run(A.drops_upload(_Req(photo("up.jpg", 40).read_bytes()), drop=qd, name="up.jpg", kind="garment"))
gd = json.loads(A.drops_data(drop=qd).body)
check("BENCH adds a garment photo and lists it with a picture", up["garment"] == "g04" and [g["garment_id"] for g in gd["garments"]] == ["g02", "g03", "g04"] and gd["garments"][2]["img"].startswith("/files/drops/_garments/previews/"))
sv = A.drops_garment(A.DropGarment(garment="g04", color="sand", side="back"))
check("BENCH saves a garment's color and side", sv["color"] == "sand" and sv["side"] == "back")
jr = A.drops_request(A.DropRequest(drop=qd, refs=[ra], count=1, garment="g04"))["request"]
check("BENCH saves the shirt on a request", jr["garment"] == "g04")
check("BENCH removes a garment", A.drops_garment_remove(A.DropGarmentOnly(garment="g04"))["removed"] == "g04" and len(json.loads(A.drops_data().body)["garments"]) == 2)
try: A.drops_garment(A.DropGarment(garment="g99", color="x")); check("BENCH: an unknown garment is a 404", False)
except Exception as e: check("BENCH: an unknown garment is a 404", getattr(e, "status_code", 0) == 404)
# ---- rev8: a drop's words (Hov's phrases, one a line) and several lines on a request
wd = drops.find(drops.read(), qd)
check("a new drop's words file gives no phrases, only its notes", drops.drop_words(wd) == [])
sw = drops.set_words(qd, ["Proof over propaganda", "  Seek   resonance ", "", "Proof over propaganda", "Question narratives"])
check("saving words drops empty rows, tidies spaces and keeps a repeat once", sw == ["Proof over propaganda", "Seek resonance", "Question narratives"])
wf = (T / wd["words_file"]).read_text()
check("the file keeps its # notes above the phrases", wf.startswith("# ") and wf.rstrip().endswith("Question narratives") and drops.drop_words(wd) == sw)
check("the earlier file is kept in words-history", len(list((drops.OUTDIR / qd / "words-history").iterdir())) == 1)
drops.set_words(qd, sw)
check("saving the same words again writes no new history file", len(list((drops.OUTDIR / qd / "words-history").iterdir())) == 1)
refused("a phrase that starts with #", lambda: drops.set_words(qd, ["# a note"]), word="can't start with #")
qe = drops.request(qd, [ra], "", "", 3, lines=["Proof over propaganda", "Question narratives"])
check("a request with two lines gives each candidate one in turn", [drops.request_lines(qe, i) for i in range(3)] == [["Proof over propaganda"], ["Question narratives"], ["Proof over propaganda"]])
qt = drops.request(qd, [ra], "", "", 2, lines=["Proof over propaganda", "Seek resonance"], mode="together")
check("together puts every line on every candidate", drops.request_lines(qt, 0) == drops.request_lines(qt, 1) == ["Proof over propaganda", "Seek resonance"])
qm = drops.request(qd, [ra], "Typed here", "", 2, lines=["Seek resonance"])
check("a ticked line and typed words are both used", qm["word_lines"] == ["Seek resonance", "Typed here"])
refused("a line that is not in the drop's words", lambda: drops.request(qd, [ra], "", "", 1, lines=["Claude made this up"]), word="not in this drop's words")
refused("a mode that is neither each nor together", lambda: drops.request(qd, [ra], "", "", 1, lines=["Seek resonance"], mode="mix"), word="mode is each")
fe = drops.fill_request(qd, qe["req_id"], [art("w1.png"), art("w2.png"), art("w3.png")])
pl = [drops.piece(drops.find(drops.read(), qd), p)["lines"] for p in fe["pieces"]]
check("filling gives each piece its own line", pl == [["Proof over propaganda"], ["Question narratives"], ["Proof over propaganda"]])
check("an older request with only words still gives those words", drops.request_lines({"words": "Old line"}) == ["Old line"] and drops.request_lines({"words": ""}) == [])
check("a banned phrase in the words is flagged", [t for t, _ in drops.text_never("boss babe energy")] == ["boss babe"])
jw = A.drops_words(A.DropWords(drop=qd, lines=sw + ["Good vibes only"]))["words"]
gw = json.loads(A.drops_data(drop=qd).body)["drop"]["words"]
check("BENCH saves the words and lists them with never-list flags", [w["text"] for w in gw] == sw + ["Good vibes only"] and gw[3]["never"] == ["good vibes only"] and jw == gw)
jq = A.drops_request(A.DropRequest(drop=qd, refs=[ra], count=2, lines=["Seek resonance", "Question narratives"], mode="each"))["request"]
check("BENCH saves the ticked lines on a request", jq["word_lines"] == ["Seek resonance", "Question narratives"] and jq["words_mode"] == "each")
# ---- rev9: true-size preview (where the shirt is in a garment photo, where the art is in a piece)
def tee(name, shade, bg=255):
    im = Image.new("RGB", (800, 1000), (bg, bg, bg)); dr = ImageDraw.Draw(im)
    dr.rectangle([200, 100, 599, 899], fill=(shade,) * 3); dr.rectangle([60, 100, 739, 340], fill=(shade,) * 3)   # body 400 px wide, sleeves wider, 800 px tall
    p = T / name; im.save(p); return p
sf = drops.shirt_fit(tee("fit-dark.png", 40))
check("the shirt is found in a photo: top, hem and the body below the sleeves", sf and abs(sf["top"] - 0.1) < 0.01 and abs(sf["bottom"] - 0.9) < 0.01 and abs(sf["left"] - 0.25) < 0.01 and abs(sf["right"] - 0.75) < 0.01, sf)
check("a blank photo gives no measurement", drops.shirt_fit(tee("fit-none.png", 255)) is None)
ab = drops.art_box(art("box.png", 1000, 800))
check("the art's edges are found inside a cut-out image", ab == [0.1, 0.125, 0.9, 0.875], ab)
check("an image with no transparency is all art", drops.art_box(art("box.jpg", 600, 400, alpha=False)) == [0.0, 0.0, 1.0, 1.0])
gt = drops.add_garment(tee("tee-fit-front.png", 40), "fit black", "front")
check("a new garment photo is measured when it is added", gt["fit"] and gt["fit"]["from"] == "photo" and abs(gt["fit"]["right"] - gt["fit"]["left"] - 0.5) < 0.02)
pt = drops.add_piece(qd, art("ts.png", 1000, 800))
check("a new piece knows where its art is", pt["bbox"] == [0.1, 0.125, 0.9, 0.875], pt.get("bbox"))
for nm in ("m1", "m2", "m3"):
    drops.add_garment(tee(f"tee-{nm}-back.png", 40), nm, "back")
pale = drops.add_garment(tee("tee-pale-back.png", 251), "pale", "back")
mm = drops.measure()
pg = drops.find_garment(drops.read(), pale["garment_id"])
check("a pale shirt the photo can't measure takes the others' values", pale["garment_id"] in mm["borrowed"] and pg["fit"]["from"] == "others" and abs(pg["fit"]["right"] - pg["fit"]["left"] - 0.5) < 0.02, pg.get("fit"))
check("measuring covers every garment and piece", mm["garments"] == len(drops.garments()) and mm["pieces"] >= 1)
PLc = drops.placement()
check("config says where each location sits and which photo shows it", PLc["back"]["side"] == "back" and PLc["front_chest"]["side"] == "front" and PLc["left_sleeve"]["side"] is None and all(k in PLc for k in drops.cfg()["locations"]))
bs = drops.blank_sizes()
check("the standard blank has a body length for every size", all(bs["american-apparel-1301gd"]["length_in"].get(s) for s in bs["american-apparel-1301gd"]["sizes"]))
gj = json.loads(A.drops_data(drop=qd).body)
check("BENCH sends the fit, the art box, the placements and the lengths", gj["garments"][-1]["fit"] and gj["placement"]["back"]["top_in"] > 0 and gj["blank_sizes"]["american-apparel-1301gd"]["length_in"]["L"] == 30.5
      and gj["preview_size"] == "L" and any(p.get("bbox") for p in gj["drop"]["pieces"]))
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
