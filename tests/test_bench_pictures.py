#!/usr/bin/env python3
# test_bench_pictures-rev1-2026-11-11.py. BENCH /pictures (v2.17) on a scratch picture set: lists, keeps, drops, refuses unknown pictures.
# Calls the route functions; the running BENCH, the real picture sets and config/picture-picks.json are not touched.
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "agents"))
os.environ.setdefault("BENCH_AUTH_FILE", str(Path(tempfile.mkdtemp()) / "auth"))
from fastapi import HTTPException
from PIL import Image
import bench.app as A, picset as P
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
t = Path(tempfile.mkdtemp()); P.ART = t / "art"; P.PICKS = t / "picks.json"; A.OUT = t
d = P.ART / "s/street"; d.mkdir(parents=True)
for st in ("a-rose", "a-crown"): Image.new("RGB", (20, 20), "white").save(d / f"{st}.png")
(t / "picset" / "previews" / "s/street").mkdir(parents=True); (t / "picset" / "previews" / "s/street" / "a-rose.jpg").write_bytes(b"x")
S = {"name": "test set", "niche": "streetwear", "art": "s/street", "approve": True, "from": "ref 7",
     "subjects": [{"what": "a rose", "moods": ["love"]}, {"what": "a crown", "moods": ["power"]}, {"what": "a phone", "moods": ["tech"]}]}
P.load = lambda: {"sets": [S, {"name": "western", "art": "w/x", "subjects": []}]}
body = lambda r: json.loads(r.body)
r = body(A.pictures_data()); check("only approve sets are listed", [s["name"] for s in r["sets"]] == ["test set"], r)
check("counts: 2 drawn of 3, 2 to judge", r["sets"][0]["drawn"] == 2 and r["sets"][0]["subjects"] == 3 and r["sets"][0]["todo"] == 2, r)
r = body(A.pictures_data(set="test set"))
check("to judge lists both, with moods", sorted(p["what"] for p in r["pictures"]) == ["a crown", "a rose"] and all(p["moods"] for p in r["pictures"]), r)
check("a picture with a preview links it, one without says none", {p["what"]: bool(p["img"]) for p in r["pictures"]} == {"a rose": True, "a crown": False}, r)
A.pictures_pick(A.PicturePick(key="s/street/a-rose", keep=True)); A.pictures_pick(A.PicturePick(key="s/street/a-crown", keep=False))
check("keep and drop are saved", {k: v["keep"] for k, v in json.loads(P.PICKS.read_text()).items()} == {"s/street/a-rose": True, "s/street/a-crown": False})
check("kept tab shows the rose", [p["what"] for p in body(A.pictures_data(set="test set", show="kept"))["pictures"]] == ["a rose"])
check("dropped tab shows the crown", [p["what"] for p in body(A.pictures_data(set="test set", show="dropped"))["pictures"]] == ["a crown"])
check("nothing left to judge", body(A.pictures_data(set="test set"))["pictures"] == [])
A.pictures_pick(A.PicturePick(key="s/street/a-crown", keep=None)); check("undo puts it back", len(body(A.pictures_data(set="test set"))["pictures"]) == 1)
def refused(n, code, **k):
    try: A.pictures_pick(A.PicturePick(**k)); check(n, False)
    except HTTPException as e: check(n, e.status_code == code, e.status_code)
refused("a picture not drawn", 404, key="s/street/a-phone", keep=True); refused("a folder not in an approve set", 404, key="w/x/skull", keep=True)
refused("a path escape", 404, key="s/street/../../../queue/03", keep=True)
try: A.pictures_data(set="nope"); check("an unknown set is 404", False)
except HTTPException as e: check("an unknown set is 404", e.status_code == 404)
try: A.pictures_data(set="test set", show="weird"); check("an unknown tab is 400", False)
except HTTPException as e: check("an unknown tab is 400", e.status_code == 400)
check("the page file exists", (ROOT / "bench" / "pictures.html").exists())
print(f"\n{'ALL PASS' if not fails else str(len(fails)) + ' FAILED'}"); sys.exit(1 if fails else 0)
