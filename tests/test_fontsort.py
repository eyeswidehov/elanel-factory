#!/usr/bin/env python3
# test_fontsort-rev1-2026-11-11.py. FONTSORT and BENCH /fonts on a scratch font folder: scan keeps one entry per family and skips copies and
# non-fonts, a re-scan keeps the model's tags, the model's answer is checked against the kinds, Hov's move beats the tag, picks are saved and
# refused when bad, the page lists a font under its first and second kind. The model is stubbed; the real fonts/, catalog and picks are not touched.
# Run: .venv/bin/python tests/test_fontsort.py
import json, os, shutil, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "agents"))
os.environ.setdefault("BENCH_AUTH_FILE", str(Path(tempfile.mkdtemp()) / "auth"))
from fastapi import HTTPException
import fontsort as F
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)

real_cat = json.loads(F.CATALOG.read_text()) if F.CATALOG.exists() else {"families": {}}
pair = next((f["members"][:2] for f in real_cat["families"].values() if len(f.get("members", [])) >= 2), None)
t = Path(tempfile.mkdtemp()); fd = t / "fonts"; fd.mkdir()
F.FONT_DIR, F.OUT = fd, t / "out"; F.SAMPLES, F.CATALOG, F.PICKS = F.OUT / "samples", F.OUT / "catalog.json", t / "font-picks.json"
shutil.copy(ROOT / "fonts/alfaslabone/AlfaSlabOne-Regular.ttf", fd / "AlfaSlabOne-Regular.ttf")
shutil.copy(ROOT / "fonts/pacifico/Pacifico-Regular.ttf", fd / "Pacifico-Regular.ttf")
shutil.copy(ROOT / "fonts/pacifico/Pacifico-Regular.ttf", fd / "Pacifico copy.ttf")            # the same bytes twice
(fd / "broken.ttf").write_bytes(b"not a font"); (fd / "readme.txt").write_text("x")
if pair:
    for m in pair: shutil.copy(ROOT / "fonts" / m["file"], fd / m["file"])
class A: limit = 0
F.cmd_scan(A())
cat = F.load_catalog(); fams = cat["families"]
check("a broken file is skipped, not a family", cat["skipped"].get("broken", 0) == 1, cat["skipped"])
check("the same file twice counts once", cat["skipped"].get("same file twice", 0) == 1, cat["skipped"])
check("two styles of one family make one entry", (len(fams) == 3) if pair else len(fams) == 2, sorted(fams))
if pair: check("the family keeps both styles", max(len(f["members"]) for f in fams.values()) == 2)
check("every family has a sample image", all((F.SAMPLES / f"{i}.png").exists() for i in fams))
pac = next(i for i, f in fams.items() if f["family"].lower().startswith("pacifico")); alfa = next(i for i, f in fams.items() if f["family"].lower().startswith("alfa"))
check("measured: the slab is heavier than the script", fams[alfa]["weight"] > fams[pac]["weight"], (fams[alfa]["weight"], fams[pac]["weight"]))

# the model's answer, stubbed
import forge, vision
answers = {pac: '{"letters": true, "demo": false, "kind": "brush_script", "second": "brush_script", "look": "bouncy script"}',
           alfa: '{"letters": true, "kind": "cowboy", "second": "slab", "look": "heavy slab"}'}
current = {}
class R:
    def __init__(s, txt): s.txt = txt
    def raise_for_status(s): pass
    def json(s): return {"choices": [{"message": {"content": s.txt}}]}
import httpx
httpx.post = lambda url, json=None, timeout=0: R(answers[current["id"]])
real_tag_one = F.tag_one
F.tag_one = lambda png: (current.update(id=png.stem), real_tag_one(png))[1]
vision.up = lambda: True
class T: limit = 0; ids = f"{pac},{alfa}"; redo = False; until = ""
F.cmd_tag(T())
fams = F.load_catalog()["families"]
check("a tag is stored", fams[pac]["tag"]["kind"] == "brush_script" and fams[pac]["tag"]["look"] == "bouncy script", fams[pac].get("tag"))
check("a second kind equal to the first is dropped", fams[pac]["tag"]["second"] == "", fams[pac]["tag"])
check("an unknown kind becomes novelty, the model's word kept", fams[alfa]["tag"]["kind"] == "novelty" and fams[alfa]["tag"]["raw_kind"] == "cowboy", fams[alfa]["tag"])
F.cmd_scan(A()); fams = F.load_catalog()["families"]
check("a re-scan keeps the tags", fams[pac].get("tag", {}).get("kind") == "brush_script")

# picks
check("kind: the tag", F.kind_of(fams[pac], {}) == "brush_script")
F.save_pick(pac, True); F.save_pick(alfa, None, "slab")
p = F.read_picks()
check("a keep is saved", p[pac]["keep"] is True)
check("Hov's move beats the tag", F.kind_of(fams[alfa], p) == "slab", p)
for n, args, exc in (("an unknown font", ("nope", True), KeyError), ("an unknown kind", (pac, True, "fancy"), ValueError), ("keep not true/false/null", (pac, "yes"), ValueError)):
    try: F.save_pick(*args); check(n + " is refused", False)
    except exc: check(n + " is refused", True)
fake = {"id": "x", "tag": {"letters": False, "kind": "serif"}}
check("not letters gets its own pile", F.kind_of(fake, {}) == "not_letters")
check("no tag falls back to the name guess", F.kind_of({"id": "y", "guess": "bubble"}, {}) == "bubble" and F.kind_of({"id": "z", "guess": ""}, {}) == "unsorted")

# BENCH
import bench.app as B
body = lambda r: json.loads(r.body)
F.save_pick(alfa, None)                                     # undo the move: alfa is novelty first, slab second again
p = F.read_picks(); p[alfa].pop("kind"); F.PICKS.write_text(json.dumps(p))
d = body(B.fonts_data())
kinds = {k["kind"]: k for k in d["kinds"]}
check("the page counts kinds and kept fonts", kinds["brush_script"]["kept"] == 1 and kinds["brush_script"]["total"] == 1, kinds)
d = body(B.fonts_data(kind="slab", show="all"))
check("a font shows under its second kind, marked also", [f["also"] for f in d["fonts"] if f["id"] == alfa] == [True], d["fonts"])
d = body(B.fonts_data(kind="brush_script", show="todo")); check("a kept font leaves To judge", d["fonts"] == [], d["fonts"])
d = body(B.fonts_data(kind="brush_script", show="kept")); check("and shows under Kept with its sample", d["fonts"][0]["sample"] == f"/files/fontsamples/{pac}.png", d["fonts"])
for n, kw, code in (("an unknown kind", {"kind": "../x"}, 404), ("a bad filter", {"kind": "slab", "show": "x"}, 400)):
    try: B.fonts_data(**kw); check(n + " is refused", False)
    except HTTPException as e: check(n + " is refused", e.status_code == code, e.status_code)
for n, kw, code in (("a pick for an unknown font", {"id": "nope", "keep": True}, 404), ("a pick to an unknown kind", {"id": pac, "kind": "fancy"}, 400)):
    try: B.fonts_pick(B.FontPick(**kw)); check(n + " is refused", False)
    except HTTPException as e: check(n + " is refused", e.status_code == code, e.status_code)
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
