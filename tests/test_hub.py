#!/usr/bin/env python3
# test_hub-rev1-2026-11-12.py. REEL, SOCIAL, OUTLETS and the BENCH hub routes on scratch files: a real clip is encoded and probed for one real design
# into a scratch folder; the clip checks refuse a wrong codec, size, length and a sound track; the video verdict, the post queue (status, captions,
# posted marks, refusals), the caption checks, the register's shape, outlet picks and a digital and a print pack are exercised. The model is not
# called. The real 03-designs, 12-social, outlet picks and out/outlets are not touched.
# Run: .venv/bin/python tests/test_hub.py
import json, os, shutil, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "agents"))
os.environ.setdefault("BENCH_AUTH_FILE", str(Path(tempfile.mkdtemp()) / "auth"))
from fastapi import HTTPException
import reel, social, outlets
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
def refused(n, fn, exc):
    try: fn(); check(n + " is refused", False)
    except exc: check(n + " is refused", True)
t = Path(tempfile.mkdtemp())

# ---- a real design with a card, a deck and copy
cards = {v["variant_id"]: (d, v) for d in json.loads((ROOT / "queue/03-designs.json").read_text())["designs"] for v in d.get("variants", [])}
L5 = {l["variant_id"]: l for l in json.loads((ROOT / "queue/05-listings.json").read_text())["listings"] if l.get("variant_id")}
vid = next(k for k, (d, v) in cards.items() if v.get("status") == "approved" and (v.get("files") or {}).get("card") and (v["files"].get("mockups")) and v["files"].get("cut_svg")
           and not v["files"].get("bundle") and k in L5 and L5[k].get("status") == "ready")
d0, card = cards[vid]; L = L5[vid]

# ---- REEL
c = reel.cfg()
check("spread keeps first and last", reel.spread(list(range(10)), 4) == [0, 3, 6, 9] and reel.spread([1, 2], 4) == [1, 2])
sc = reel.scenes_for(card, c); names = [n for n, _, _ in sc]
check("scenes: the design first, the card last, mock-ups between", names[0] == "design" and names[-1] == "card" and len(sc) >= 4, names)
check("a clip is 6 to 14.5 s", 6.0 <= sum(s for _, _, s in sc) <= 14.5)
refused("a design with no card", lambda: reel.scenes_for({"files": {"print_png": card["files"]["print_png"]}}, c), ValueError)
quick = {**c, "open_s": 1.5, "mock_s": 1.0, "dark_s": 1.0, "card_s": 1.5, "max_mockups": 1, "min_s": 5.0}
rec = reel.make_one(card, t / "clip", quick, title=L["title"])
info = reel.probe(rec["listing"], quick); vinfo = reel.probe(rec["vertical"], quick)
check("the listing clip is square H.264 with no sound", (info["codec"], info["width"], info["height"], info["audio"], info["pix_fmt"]) == ("h264", 1080, 1080, False, "yuv420p"), info)
check("the vertical clip is 1080 x 1920", (vinfo["width"], vinfo["height"]) == (1080, 1920), vinfo)
check("and inside Etsy's 5-15 s", 5 <= info["seconds"] <= 15, info["seconds"])
check("no half-written clip is left", not list((t / "clip").glob("*.tmp.mp4")))
good = {"codec": "h264", "width": 1080, "height": 1080, "pix_fmt": "yuv420p", "seconds": 9.0, "bytes": 5_000_000, "audio": False}
check("a good clip passes the check", reel.check(good, 1080, 1080, c) == [])
for n, ch in (("a wrong codec", {"codec": "mpeg4"}), ("a wrong size", {"width": 720}), ("a clip under 5 s", {"seconds": 3.0}), ("a clip over 15 s", {"seconds": 16.0}), ("a sound track", {"audio": True}), ("a huge file", {"bytes": 95_000_000})):
    check(n + " fails the check", reel.check({**good, **ch}, 1080, 1080, c) != [])
# the verdict, on a scratch copy of the designs
q = t / "queue"; q.mkdir(); shutil.copy(ROOT / "queue/03-designs.json", q / "03-designs.json"); reel.QUEUE = q
has = next((k for k, (_, v) in cards.items() if (v.get("video") or {}).get("listing")), None)
if has:
    check("keep is saved on the design's video, not in its files", reel.set_verdict(has, "keep", "")["verdict"] == "keep")
    now = next(v for _, v in reel.all_cards() if v["variant_id"] == has)
    check("the design's files are untouched (HERALD compares them)", now["files"] == cards[has][1]["files"] and "video" not in now["files"])
    check("a verdict can be cleared", "verdict" not in reel.set_verdict(has, None))
    refused("a made-up verdict", lambda: reel.set_verdict(has, "love"), ValueError)
refused("a verdict on an unknown design", lambda: reel.set_verdict("nope", "keep"), KeyError)
reel.QUEUE = ROOT / "queue"

# ---- SOCIAL
social.POSTS = t / "12-social.json"; social.DIR = t / "social"; cs = social.cfg()
tags = social.hashtags({"tags": ["christmas svg", "Family Tee!", "x", "christmas svg"], "niche": "christmas"}, 8)
check("hashtags: no spaces, no repeats, nothing too short", tags == ["#christmassvg", "#familytee", "#christmas"], tags)
check("a clean line passes", social.problems("A bold crest design for your next family shirt project.", 240, cs) == [])
for n, txt in (("a hashtag in the sentence", "Great design #fun"), ("a link", "See www.example.com"), ("a shipping claim", "Ships in two days."), ("a promise word", "Our best seller design."),
               ("a misspelling", "A grate desing for Chrismas."), ("an empty line", " "), ("a line over the limit", "word " * 80)):
    check(n + " is refused", social.problems(txt, 240, cs) != [], txt)
w = social.plain_words(card, L); caps = social.captions(w, L, "SVG + PNG", "https://www.etsy.com/listing/1", cs)
check("plain captions come from the listing", w["by"] == "listing" and w["hook"] and w["pin_title"] == L["title"][:100])
check("every caption is inside its platform's limit", all(len(caps[k]) <= cs["limits"][k] for k in caps), {k: len(v) for k, v in caps.items()})
check("the Instagram caption says digital download and carries hashtags", "Digital download (SVG + PNG)" in caps["instagram"] and "#" in caps["instagram"])
check("the pin says files only and has no hashtags", "files only" in caps["pinterest"] and "#" not in caps["pinterest"])
a = social.stills(card, L["title"], social.DIR / "p1")
from PIL import Image
check("the feed picture is 1080 x 1350 and the pin 1000 x 1500", Image.open(a["portrait"]).size == (1080, 1350) and Image.open(a["pin"]).size == (1000, 1500))
social.POSTS.write_text(json.dumps({"posts": [{"id": "s-1", "variant_id": vid, "status": "draft", "captions": dict(caps), "posted": {}}]}))
refused("posted before approval", lambda: social.set_posted("s-1", "instagram"), ValueError)
check("approve is saved", social.set_status("s-1", "approved")["status"] == "approved")
refused("a status that is not one", lambda: social.set_status("s-1", "sent"), ValueError)
refused("an unknown post", lambda: social.set_status("s-9", "approved"), KeyError)
check("an edited caption is saved and marked", social.set_caption("s-1", "tiktok", "New words.")["edited"] is True and social.read_posts()[0]["captions"]["tiktok"] == "New words.")
refused("a caption over the platform's limit", lambda: social.set_caption("s-1", "pinterest_title", "x" * 130), ValueError)
refused("an empty caption", lambda: social.set_caption("s-1", "tiktok", "  "), ValueError)
refused("a posted link that is not https", lambda: social.set_posted("s-1", "instagram", "javascript:alert(1)"), ValueError)
refused("an unknown platform", lambda: social.set_posted("s-1", "myspace"), ValueError)
check("a posted mark is saved by hand", social.set_posted("s-1", "pinterest", "https://example.com/pin/1")["posted"]["pinterest"]["by"] == "hand")
check("and can be undone", social.set_posted("s-1", "pinterest", undo=True)["posted"] == {})
check("no platform claims to be connected", not any(p.get("connected") for p in cs["platforms"].values()))

# ---- OUTLETS
R = outlets.register(); by = {o["id"]: o for o in R["outlets"]}
check("the register loads and only Etsy is live", [o["id"] for o in R["outlets"] if o["built"] == "live"] == ["etsy"], [o["id"] for o in R["outlets"] if o["built"] == "live"])
check("every outlet with AI banned is avoid or closed, with no pack", all(o["verdict"] in ("avoid", "closed") and o["pack"] == "none" for o in R["outlets"] if o["ai"] == "banned"))
check("every 'go' or 'later' outlet names a source", all(o.get("src") for o in R["outlets"] if o["verdict"] in ("go", "later")))
check("a long title is cut at a comma", outlets.cut_title("One Two SVG PNG, Family Shirt Design, Holiday Gift Idea", 40) == "One Two SVG PNG, Family Shirt Design")
outlets.PICKS = t / "outlet-picks.json"
check("want is saved", outlets.save_pick("creative_fabrica", True)["want"] is True and outlets.read_picks()["creative_fabrica"]["want"] is True)
check("and cleared", outlets.save_pick("creative_fabrica", None) == {} and "creative_fabrica" not in outlets.read_picks())
refused("a pick for an unknown outlet", lambda: outlets.save_pick("nope", True), KeyError)
outlets.DIR = t / "outlets"; real_out = outlets.OUT
rec = outlets.pack_digital(by["creative_fabrica"], R, card, L, outlets.DIR / "cf" / "x")
z = outlets.DIR / "cf" / "x" / "files" / rec["files"][0]
with zipfile.ZipFile(z) as zf: members = zf.namelist()
check("Creative Fabrica gets one flat ZIP with the SVGs and the PNG", len(rec["files"]) == 1 and not any(m.endswith(".zip") for m in members) and any(m.endswith(".png") for m in members) and sum(m.endswith(".svg") for m in members) >= 2, members)
txt = (outlets.DIR / "cf" / "x" / "listing.txt").read_text()
check("its words do not name Etsy and say how AI is labelled there", "Etsy" not in txt and "AI-Generated" in txt and "one ZIP file" in txt)
check("the photos are numbered, the card first", rec["photos"][0].startswith("01-preview-card"), rec["photos"][:2])
rec = outlets.pack_digital(by["gumroad"], R, card, L, outlets.DIR / "gm" / "x")
check("Gumroad keeps the files apart and suggests no price under its floor", len(rec["files"]) >= 2 and rec["price"] >= 5.0, rec)
rec = outlets.pack_print(by["threadless"], R, card, L, outlets.DIR / "th" / "x"); txt = (outlets.DIR / "th" / "x" / "listing.txt").read_text()
check("a print pack holds the print PNG, no photos, and names the AI tools for Threadless", rec["files"] and not rec["photos"] and "AI tools" in txt and "FILES TO UPLOAD" in txt, rec)
check("its tags carry no file words", not any(outlets.FILE_WORDS.search(x) for x in rec["tags"]), rec["tags"])
bundle = next((v for _, v in cards.values() if (v.get("files") or {}).get("bundle") and v.get("status") == "approved"), None)
if bundle: refused("a print pack for a bundle", lambda: outlets.pack_print(by["threadless"], R, bundle, L, outlets.DIR / "th" / "b"), ValueError)

# ---- the BENCH routes (functions called directly; the login is tested in test_bench_auth.py)
import bench.hub as H
body = lambda r: json.loads(r.body)
d = body(H.videos_data())
check("the videos page counts are numbers from the cards", all(isinstance(d["counts"][k], int) for k in ("todo", "keep", "redo", "no_video", "on_etsy")), d["counts"])
refused("a bad videos filter", lambda: H.videos_data(show="x"), HTTPException)
d = body(H.social_data(show="all"))
check("the social page lists the post with links that exist or are empty", len(d["posts"]) == 1 and d["posts"][0]["id"] == "s-1" and "waiting" in d)
try: H.social_change(H.SocialChange(id="s-1", key="tiktok", text="x" * 5000)); check("the page refuses a caption over the limit with a reason", False)
except HTTPException as e: check("the page refuses a caption over the limit with a reason", e.status_code == 400 and "characters" in e.detail, e.detail)
try: H.social_change(H.SocialChange(id="nope", status="approved")); check("an unknown post is a 404", False)
except HTTPException as e: check("an unknown post is a 404", e.status_code == 404)
d = body(H.outlets_data())
check("the outlets page serves every outlet with its state", len(d["outlets"]) == len(R["outlets"]) and all(o["built"] in outlets.BUILT for o in d["outlets"]))
try: H.outlets_packs(id="../../etc"); check("a made-up outlet's packs are a 404", False)
except HTTPException as e: check("a made-up outlet's packs are a 404", e.status_code == 404)
d = body(H.jobs_data()); check("the run page lists the jobs and the cycle state", {j["name"] for j in d["jobs"]} >= {"reel_make", "social_make", "outlets_export"} and isinstance(d["cycle_running"], bool))
try: H.jobs_start(H.JobStart(name="rm -rf /")); check("the page cannot start a job that is not on the list", False)
except HTTPException as e: check("the page cannot start a job that is not on the list", e.status_code == 400)
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
