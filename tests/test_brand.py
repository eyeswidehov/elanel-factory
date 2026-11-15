#!/usr/bin/env python3
# tests/test_brand.py rev1 - 2026-11-15 PST. The EwDsgnCo / ewhaus boundary (agents/brand.py, config/brands.yaml) and where it is wired in:
# HERALD publish and update, SCRIBE, OUTLETS, SOCIAL, HARDGOODS. Etsy is never called: HERALD's client is replaced by one that fails the test.
# Run: .venv/bin/python tests/test_brand.py
import io, json, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import brand
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)

# --- the rules
check("no brand field is EwDsgnCo", brand.of({}, None, {"x": 1}) == "ewdsgnco")
check("a stamped brand is kept", brand.of({"brand": "ewhaus"}, {}) == "ewhaus")
try: brand.of({"brand": "ewdsgnco"}, {"brand": "ewhaus"}); check("two records that disagree raise", False)
except brand.BrandError: check("two records that disagree raise", True)
try: brand.of({"brand": "ewhouse"}); check("an unknown brand raises", False)
except brand.BrandError: check("an unknown brand raises", True)
check("a disagreement holds, never guesses", "disagree" in brand.held({"brand": "ewdsgnco"}, {"brand": "ewhaus"}))
check("an unknown brand holds", "unknown brand" in brand.held({"brand": "ewhouse"}))
ew = {"brand": "ewhaus"}
check("ewhaus is never sold as files", "never sold as files" in brand.held(ew, as_files=True))
check("ewhaus is never listed in the EwDsgnCo shop (as a shirt either)", "no listings in the EwDsgnCo shop" in brand.held(ew, as_files=False, for_herald=True))
check("ewhaus not for sale is not held (its DTF files for Hov's press are fine)", brand.held(ew, card={"lines": ["kindness above all"]}) == "")
check("an EwDsgnCo digital design passes", brand.held({}, card={"lines": ["Saddle Up"]}, as_files=True, for_herald=True) == "")
for words, name in ((["Made by EwDsgnCo"], "ewdsgnco"), (["ew haus"], "ewhaus"), (["EW-DSGN co"], "ewdsgn")):
    check(f"{words[0]!r} on an EwDsgnCo design holds it", name in brand.held({}, card={"lines": words}, as_files=True))
check("a name read back by VISION holds it", "ewhaus" in brand.held({}, card={"vision": {"read": "EWHAUS club"}}))
check("a name read by LENS's OCR holds it", "ewhaus" in brand.held({}, card={"lens": {"ocr": ["ewhaus"]}}))
check("ewhaus may carry its own name", brand.held(ew, card={"lines": ["ewhaus"]}) == "")
check("ewhaus never carries EwDsgnCo", "ewdsgnco" in brand.held(ew, card={"lines": ["EwDsgnCo"]}))
check("paths, prompts and notes are not read as design words", brand.held({}, card={"file": "out/ewhaus/x.png", "prompt": "ewhaus", "note": "ewdsgnco"}) == "")
check("the config's default and HERALD's shop are EwDsgnCo", brand.rules()["default"] == "ewdsgnco" and brand.rules()["herald_shop"] == "ewdsgnco")

# --- every design on record today is EwDsgnCo and none is held
p03 = ROOT / "queue" / "03-designs.json"
if p03.exists():
    D = json.loads(p03.read_text())["designs"]
    bad = [v["variant_id"] for d in D for v in d.get("variants", []) if brand.held(d, card=v)]
    check("no design on record is held by the boundary today", not bad, bad[:5])

# --- HERALD publish: an ewhaus listing is held before anything else, and Etsy is never reached
import herald
tmp = Path(tempfile.mkdtemp())
L = lambda vid, **k: {"variant_id": vid, "concept_id": "c1", "status": "ready", "files": {"print_png": "x.png"}, "title": "T", "digital": True, **k}
(tmp / "05-listings.json").write_text(json.dumps({"listings": [L("v-files-ewhaus"), L("v-shirt-ewhaus", digital=False)]}))
(tmp / "03-designs.json").write_text(json.dumps({"designs": [{"concept_id": "c1", "brand": "ewhaus", "variants": [{"variant_id": "v-files-ewhaus", "status": "approved"}, {"variant_id": "v-shirt-ewhaus", "status": "approved"}]}]}))
herald.QUEUE = tmp; herald.env_read = lambda: {"ETSY_SHOP_ID": "0"}
herald.design_statuses = lambda: {"v-files-ewhaus": "approved", "v-shirt-ewhaus": "approved"}
def no_etsy(*a, **k): raise AssertionError("Etsy was called")
herald.client = no_etsy
out = io.StringIO()
try:
    with redirect_stdout(out): herald.do_publish(None)
    ok = True
except AssertionError: ok = False
s = out.getvalue()
check("HERALD publish never reaches Etsy for ewhaus records", ok)
check("HERALD holds the ewhaus files listing", "v-files-ewhaus\n    HELD: brand: ewhaus artwork is never sold as files" in s, s[:400])
check("HERALD holds the ewhaus shirt listing", "v-shirt-ewhaus\n    HELD: brand: ewhaus has no listings in the EwDsgnCo shop" in s, s[:400])
check("HERALD's summary counts them", "2 held by the brand boundary" in s, s[-300:])

# --- OUTLETS and SOCIAL skip ewhaus; SCRIBE, HERALD update and HARDGOODS carry the check
import outlets, social
v = {"variant_id": "v1", "status": "approved", "files": {"print_png": "a.png", "card": "c.png"}}
(tmp / "03-designs.json").write_text(json.dumps({"designs": [{"concept_id": "c1", "brand": "ewhaus", "variants": [v]}]}))
(tmp / "05-listings.json").write_text(json.dumps({"listings": [L("v1", brand="ewhaus")]}))
(tmp / "07-published.json").write_text(json.dumps({"published": [{"variant_id": "v1", "listing_id": 1, "etsy_state": "active"}]}))
outlets.QUEUE = tmp; social.QUEUE = tmp; social.read_posts = lambda: []
check("OUTLETS makes no pack of an ewhaus design", outlets.packable() == [])
check("SOCIAL makes no EwDsgnCo post kit of an ewhaus listing", social.candidates() == [])
src = {f: (ROOT / "agents" / f).read_text() for f in ("scribe.py", "herald.py", "hardgoods.py")}
check("SCRIBE holds ewhaus before writing shop copy", "brand.held(d, v, card=v, as_files=d.get(\"digital\", True), for_herald=True)" in src["scribe.py"])
check("HERALD update holds ewhaus drafts", "[w for w in [brand.held(L, as_files=L.get(\"digital\", True), for_herald=True)] if w]" in src["herald.py"])
check("HARDGOODS builds no EwDsgnCo shirt from an ewhaus design", "if brand.held(d, card=v, for_herald=True):" in src["hardgoods.py"])
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
