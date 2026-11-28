#!/usr/bin/env python3
# test_remove_clear-rev1-2026-11-27.py. Remove a picture from every page (picset.remove/restore, BENCH /api/pictures/remove), the Spots cache
# forgetting it, and Clear on /shirts (hardgoods.clear). Scratch files only: the real art, picks and BENCH are not touched.
# Run: .venv/bin/python tests/test_remove_clear.py
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "agents"))
os.environ.setdefault("BENCH_AUTH_FILE", str(Path(tempfile.mkdtemp()) / "auth"))
from fastapi import HTTPException
from PIL import Image
import bench.app as A, picset as P, defringe as D, hardgoods as H
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
def status(fn):
    try: fn(); return 200
    except HTTPException as e: return e.status_code
body = lambda r: json.loads(r.body)

t = Path(tempfile.mkdtemp()); P.ART = D.ART_ROOT = t / "art"; P.PICKS = t / "picks.json"; P.REMOVED_LOG = t / "removed.jsonl"; D.CACHE = t / "cache"; A.OUT = t
d = P.ART / "s/street"; d.mkdir(parents=True)
for st in ("a-rose", "a-crown", "a-phone"): Image.new("RGB", (20, 20), "white").save(d / f"{st}.png")
S = {"name": "test set", "niche": "streetwear", "art": "s/street", "approve": True, "defringe": True, "from": "ref 7",
     "subjects": [{"what": "a rose", "moods": ["love"]}, {"what": "a crown", "moods": ["power"]}, {"what": "a phone", "moods": ["tech"]}, {"what": "a key", "moods": ["tech"]}]}
P.load = lambda: {"per_set_per_night": 9, "sets": [S]}; D.art_folders = lambda: ["s/street"]
P.DESIGNS = t / "03.json"; P.DESIGNS.write_text(json.dumps({"designs": []}))
P.save_pick("s/street/a-rose", True); P.save_pick("s/street/a-crown", False); P.save_pick("s/street/a-phone", False)
(d / "paper-picks.json").write_text(json.dumps({"a-crown": {"spots": [1], "checked": True}}))
(D.CACHE / "s-street").mkdir(parents=True)
(D.CACHE / "s-street" / "manifest.json").write_text(json.dumps({"art": "s/street", "sources": D.sources("s/street"), "pictures": [{"stem": x, "spots": []} for x in ("a-rose", "a-crown", "a-phone")]}))

# ---- remove: gone from every reader
check("the full-size file is linked for the enlarged view", body(A.pictures_data(set="test set", show="all"))["pictures"][0]["full"] == "/files/art/s/street/a-rose.png")
A.pictures_remove(A.PictureRemove(key="s/street/a-crown"))
check("the file is kept under the rejected mark, not deleted", (d / "a-crown.rejected.png").exists() and not (d / "a-crown.png").exists())
check("gone from Pictures (every tab)", "a crown" not in [p["what"] for p in body(A.pictures_data(set="test set", show="all"))["pictures"]])
check("its keep is gone", "s/street/a-crown" not in P.read_picks())
check("its paper taps are gone", "a-crown" not in json.loads((d / "paper-picks.json").read_text()))
check("gone from bundles", "a-crown" not in P.unbundled(S))
check("not drawn again", P.todo(S) == ["a key"], P.todo(S))
m = D.manifest("s/street")
check("gone from Spots without preparing the folder again", "a-crown" not in [p["stem"] for p in m["pictures"]] and D.is_fresh("s/street", m))
check("the removal is logged with what it had", json.loads(P.REMOVED_LOG.read_text().splitlines()[-1])["pick"]["keep"] is False)
check("removing it twice is refused", status(lambda: A.pictures_remove(A.PictureRemove(key="s/street/a-crown"))) == 404)
check("a picture outside the listed folders is refused", status(lambda: A.pictures_remove(A.PictureRemove(key="other/x"))) == 404)
check("a path that climbs out is refused", status(lambda: A.pictures_remove(A.PictureRemove(key="s/street/../../x"))) == 404)

# ---- undo
A.pictures_remove(A.PictureRemove(key="s/street/a-crown", undo=True))
check("undo brings the picture back", (d / "a-crown.png").exists() and not (d / "a-crown.rejected.png").exists())
check("undo brings its drop and its taps back", P.read_picks()["s/street/a-crown"]["keep"] is False and json.loads((d / "paper-picks.json").read_text())["a-crown"]["checked"] is True)
check("undo of a picture never removed is refused", status(lambda: A.pictures_remove(A.PictureRemove(key="s/street/a-rose", undo=True))) == 404)

# ---- remove all dropped
r = A.pictures_remove_dropped(A.PictureSet(set="test set"))
check("remove all dropped takes the two dropped ones", r == {"removed": 2}, r)
check("the kept picture stays", [p["what"] for p in body(A.pictures_data(set="test set", show="all"))["pictures"]] == ["a rose"])
check("an unknown set is refused", status(lambda: A.pictures_remove_dropped(A.PictureSet(set="nope"))) == 404)

# ---- Clear on /shirts
H.PICKS = t / "hg-picks.json"; H.LISTINGS = t / "12.json"
V = [({"niche": "streetwear"}, {"variant_id": f"v{i}", "status": "approved", "text": f"design {i}", "file": f"x/{i}.png", "files": {"print_png": "p.png"}}) for i in (1, 2, 3)]
H.designs = lambda: iter(V); H.read_listings = lambda: []; H.can_make = lambda v, P_: ""
ids = lambda **k: [x["variant_id"] for x in body(A.shirts_data(**k))["designs"]]
check("all three designs are listed", ids() == ["v1", "v2", "v3"], ids())
A.shirts_clear(A.ShirtClear(variant_id="v2"))
check("a cleared design leaves every normal tab", ids() == ["v1", "v3"] and ids(show="todo") == ["v1", "v3"])
check("the niche count drops with it", body(A.shirts_data())["total"] == 2)
check("it shows under Cleared", ids(show="cleared") == ["v2"])
A.shirts_clear(A.ShirtClear(variant_id="v2", on=False))
check("Put back returns it", ids() == ["v1", "v2", "v3"])
H.save_pick("v1", next(iter(H.cfg()["products"])), True)
check("a picked design cannot be cleared", status(lambda: A.shirts_clear(A.ShirtClear(variant_id="v1"))) == 400)
r = A.shirts_clear_many(A.ShirtClearMany(variant_ids=["v1", "v2", "v3", "nope"]))
check("clear all takes the unpicked ones and skips the picked and the unknown", r == {"cleared": 2, "skipped": 2} and ids() == ["v1"] and ids(show="cleared") == ["v2", "v3"], r)
check("an unknown design is refused", status(lambda: A.shirts_clear(A.ShirtClear(variant_id="nope"))) == 404)
check("a bad tab name is refused", status(lambda: A.shirts_data(show="bogus")) == 400)

print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
