#!/usr/bin/env python3
# test_bench_spots-rev1-2026-11-10.py. BENCH /spots on a scratch art folder: taps are saved, bad taps are refused, only listed folders work, a stale folder is prepared.
# Calls the route functions; the running BENCH and the real art folder are not touched. Run: .venv/bin/python tests/test_bench_spots.py
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "agents"))
os.environ.setdefault("BENCH_AUTH_FILE", str(Path(tempfile.mkdtemp()) / "auth"))
from fastapi import HTTPException
import bench.app as A, defringe as D
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
t = Path(tempfile.mkdtemp()); art = "style/pal"; D.ART_ROOT = t / "art"; D.CACHE = t / "cache"; A.OUT = t; (D.ART_ROOT / art).mkdir(parents=True); (D.CACHE / D.art_slug(art)).mkdir(parents=True); (t / "defringe").mkdir()
(D.ART_ROOT / art / "skull.png").write_bytes(b"x"); (D.ART_ROOT / art / "old.rejected.png").write_bytes(b"x"); D.art_folders = lambda: [art]
def man(src): (D.CACHE / D.art_slug(art) / "manifest.json").write_text(json.dumps({"art": art, "sources": src, "pictures": [{"stem": "skull", "img": "x.jpg", "w": 10, "h": 10, "spots": [{"n": 1, "x": .5, "y": .5, "area": 9}, {"n": 2, "x": .1, "y": .1, "area": 9}]}]}))
man(D.sources(art))
check("a rejected render is not a source", set(D.sources(art)) == {"skull"})
check("slug for a nested folder", D.art_slug("edgy_grunge/outlaw") == "edgy-grunge-outlaw")
body = lambda r: json.loads(r.body)
r = body(A.spots_data()); check("a fresh folder is ready", r["folders"][0]["state"] == "ready" and len(r["folders"][0]["pictures"]) == 1, r)
P = lambda **k: A.SpotPick(**{"art": art, "stem": "skull", **k})
A.spots_pick(P(spots=[2], boxes=[[.1, .1, .4, .4]], checked=True))
s = json.loads((D.ART_ROOT / art / "paper-picks.json").read_text())["skull"]
check("a tap is saved", s == {"spots": [2], "boxes": [[.1, .1, .4, .4]], "checked": True}, s)
check("a build reads it", D.picks_for(D.ART_ROOT / art, "skull")["spots"] == [2])
A.spots_pick(P(spots=[2, 1, 1])); check("numbers are sorted and unique; Done can be undone", D.read_picks(art)["skull"] == {"spots": [1, 2]}, D.read_picks(art))
A.spots_pick(P()); check("clearing everything removes the record", D.read_picks(art) == {}, D.read_picks(art))
def refused(n, code, **k):
    try:
        A.spots_pick(P(**k)); check(n, False)
    except HTTPException as e:
        check(n, e.status_code == code, e.status_code)
refused("an unknown patch number", 400, spots=[9]); refused("a box outside the picture", 400, boxes=[[.5, .5, 1.5, .9]]); refused("a backwards box", 400, boxes=[[.9, .5, .1, .9]])
refused("a picture not in the folder", 404, stem="../../x"); refused("a folder not on the list", 404, art="../../queue")
man({"skull": 1}); calls = []
class Job:
    def __init__(s, rc): s.rc = rc
    def poll(s): return s.rc
real = A.subprocess.Popen; A.subprocess.Popen = lambda *a, **k: (calls.append(a[0]), Job(None))[1]
r = body(A.spots_data()); check("a changed folder starts one prepare", r["folders"][0]["state"] == "preparing" and len(calls) == 1 and calls[0][-1] == art, (r, calls))
r = body(A.spots_data()); check("a running prepare is not started twice", len(calls) == 1)
A._spot_jobs[art] = Job(1); r = body(A.spots_data()); check("a failed prepare is reported and not looped", r["folders"][0]["state"] == "failed" and len(calls) == 1, r)
A.subprocess.Popen = real
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
