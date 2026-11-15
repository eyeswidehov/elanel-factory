#!/usr/bin/env python3
# test_hardgoods-rev1-2026-11-11.py. agents/hardgoods.py rev1 and BENCH /shirts (v2.18) on scratch files: picks, the listing record
# (title, tags, variations, prices, copy), the real-photo hold, withdraw, and the page's routes. The mock-up drawing and the color
# check are stubbed (they need the blank photos); the real picks, queue/12-hardgoods.json, BENCH and Etsy are not touched.
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "agents"))
os.environ.setdefault("BENCH_AUTH_FILE", str(Path(tempfile.mkdtemp()) / "auth"))
from fastapi import HTTPException
import hardgoods as H, bench.app as A
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
t = Path(tempfile.mkdtemp()); H.OUT = t; H.SHOTS = t / "hardgoods"; H.PICKS = t / "picks.json"; H.LISTINGS = t / "12.json"; H.DESIGNS = t / "03.json"
def variant(vid, text, status="approved", **files):
    return {"variant_id": vid, "text": text, "status": status, "made_by": "typeset", "file": f"designs/{vid}.jpg", "files": {"print_png": f"files/{vid}/design-3600.png", **files}}
H.DESIGNS.write_text(json.dumps({"designs": [
    {"concept_id": "c1", "niche": "christmas", "keyword": "christmas svg", "variants": [variant("v-single", "Christmas  Crew"), variant("v-rejected", "Nope", "hov_rejected"),
                                                                                         variant("v-bundle", "Bundle", bundle={"kind": "bundle"}), variant("v-nowords", "")]},
    {"concept_id": "c2", "niche": "streetwear", "keyword": "streetwear svg", "variants": [variant("v-pair", "Walk By Faith Not By Sight.", dark_png="files/v-pair/dark.png", chest_png="files/v-pair/chest.png")]},
    {"concept_id": "c3", "niche": "default", "keyword": "x", "variants": [variant("v-plain", "Touch Grass")]}]}))
reads = {"v-single": ["White", "Sand", "Ivory"], "v-pair": ["Black", "Sand"], "v-plain": []}
def fake_colors(d, v, P):
    names = P.get("pair_colors") if H.is_pair(v["files"]) else list(P["colors"])
    ok = [n for n in names if n in reads[v["variant_id"]]]; return ok, [n for n in names if n not in ok]
H.reading_colors = fake_colors
H.make_photos = lambda d, v, P, colors, dest: ([f"hardgoods/{dest.name}/mock-{c.lower()}.jpg" for c in colors], [f"mock-up, {c.lower()}" for c in colors])
C = H.cfg(); crew, tee = C["products"]["crew"], C["products"]["tee"]
D = {v["variant_id"]: (d, v) for d, v in H.designs()}

check("only approved single designs are offered", sorted(D) == ["v-nowords", "v-pair", "v-plain", "v-single"], sorted(D))
check("the phrase drops spare spaces and the final period", H.phrase(D["v-single"][1]) == "Christmas Crew" and H.phrase(D["v-pair"][1]) == "Walk By Faith Not By Sight")
check("a front + back design is crewneck only", H.can_make(D["v-pair"][1], crew) == "" and "crewneck only" in H.can_make(D["v-pair"][1], tee))
check("a design with no words is not offered", "no words" in H.can_make(D["v-nowords"][1], crew))
ti = H.title_of(*D["v-single"], crew, C)
check("the title leads with the phrase and the product", ti.startswith("Christmas Crew Sweatshirt, Christmas Crewneck Sweatshirt"), ti)
check("titles fit Etsy's 140 characters", all(len(H.title_of(*D[k], P, C)) <= 140 for k in D for P in (crew, tee)))
ti = H.title_of(*D["v-plain"], tee, C); check("a niche with no word drops that part of the title", "{niche}" not in ti and ti.startswith("Touch Grass T-Shirt, Comfort Colors"), ti)
tg = H.tags_of(*D["v-single"], tee, C)
check("tags: 13 at most, 20 characters at most, no repeats", len(tg) <= 13 and all(len(x) <= 20 for x in tg) and len(set(tg)) == len(tg), tg)
check("the phrase is a tag when it fits, and is left out when it does not", tg[0] == "christmas crew" and "walk by faith not by sight" not in H.tags_of(*D["v-pair"], crew, C))
var, left = H.variations_of(crew, ["Black", "Sand"])
check("crewneck: 7 sizes x 2 colors, 5XL left out (Etsy's list ends at 4X)", len(var["products"]) == 14 and left == ["5XL"], (len(var["products"]), left))
by = {(r["unisex shirt size"], r["color"]): r for r in var["products"]}
check("sizes use Etsy's names and the upcharges apply", by[("L", "Black")]["price"] == 39.99 and by[("2X", "Black")]["price"] == 41.99 and by[("4X", "Sand")]["price"] == 44.99, {k: v["price"] for k, v in by.items()})
check("each row has a SKU with the catalog size", by[("2X", "Sand")]["sku"] == "G18000-SAN-2XL", by[("2X", "Sand")]["sku"])
check("the color axis is a custom property", var["axes"] == ["Unisex shirt size", "Color"] and var["axis_property"] == {"Color": "custom1"})
var, left = H.variations_of(tee, ["Ivory"]); check("tee: S to 3XL from 25.99", len(var["products"]) == 6 and left == [] and min(r["price"] for r in var["products"]) == 25.99, var["products"])

# picks and records
H.save_pick("v-single", "crew", True); H.save_pick("v-single", "tee", True); H.save_pick("v-pair", "crew", True); H.save_pick("v-plain", "tee", True)
try: H.save_pick("v-rejected", "crew", True); check("a rejected design cannot be picked", False)
except KeyError: check("a rejected design cannot be picked", True)
try: H.save_pick("v-single", "mug", True); check("an unknown product is refused", False)
except ValueError: check("an unknown product is refused", True)
quiet = lambda *a, **k: None
r = H.sync(dry=True, log=quiet); check("a dry run builds in memory and writes nothing", r["built"] == 3 and not H.LISTINGS.exists(), r)
r = H.sync(log=quiet); L = {x["variant_id"]: x for x in H.read_listings()}
check("3 built, 1 not built", r == {"built": 3, "not_built": 1, "withdrawn": 0} and len(L) == 4, r)
rec = L["v-single--crew"]
check("a record is never digital and names its design", rec["digital"] is False and rec["design_variant_id"] == "v-single" and rec["factory"] == "elanel-etsy" and rec["taxonomy_id"] == 2202)
check("colors are only the ones the design reads on", rec["colors"] == ["White", "Sand"] and L["v-single--tee"]["colors"] == ["Ivory", "White"], (rec["colors"], L["v-single--tee"]["colors"]))
check("one mock-up per color, with alt text", len(rec["files"]["mockups"]) == 2 == len(rec["files"]["mockup_alts"]))
check("it waits for a real photo", rec["status"] == "needs_photo" and "real, unedited photo" in rec["holds"][0])
de = rec["description"]
check("the copy states garment, colors, sizes, processing, shipping, care and the credit",
      all(x in de for x in ("Gildan 18000", "Colors: White, Sand", "Sizes: S, M, L, XL, 2XL, 3XL, 4XL", "5 to 7 business days", "Free US shipping", "CARE", H.credit())), de)
check("the copy says the photos are mock-ups", "digital mock-ups of the print" in de)
check("the tee charges shipping", "US shipping $5.50" in L["v-single--tee"]["description"] and L["v-single--tee"]["shipping"] == {"charge": 5.5, "profile_env": "ETSY_SHIPPING_PROFILE_US_PAID"})
check("a pair's copy names both prints", "left chest" in L["v-pair--crew"]["description"] and "on the back" in L["v-pair--crew"]["description"] and L["v-pair--crew"]["colors"] == ["Black", "Sand"])
check("a design that reads on no color is recorded as not built, with the reason", L["v-plain--tee"]["status"] == "not_built" and "does not read" in L["v-plain--tee"]["holds"][0])
r = H.sync(log=quiet); check("a second run rebuilds nothing", r["built"] == 0, r)

# the real photo
ph = t / "pressed.jpg"; ph.write_bytes(b"jpeg")
rec = H.attach_photo("v-single--crew", ph)
check("a real photo makes it ready and is copied in", rec["status"] == "ready" and rec["holds"] == [] and (t / rec["files"]["photos"][0]).read_bytes() == b"jpeg", rec["status"])
check("the copy then says which photos are mock-ups", "photos marked as mock-ups" in rec["description"])
bad = t / "notes.txt"; bad.write_text("x")
try: H.attach_photo("v-single--crew", bad); check("a non-image is refused", False)
except ValueError: check("a non-image is refused", True)
try: H.attach_photo("v-plain--tee", ph); check("a record that was not built takes no photo", False)
except KeyError: check("a record that was not built takes no photo", True)
r = H.sync(redo=True, log=quiet); L = {x["variant_id"]: x for x in H.read_listings()}
check("a rebuild keeps the real photo", L["v-single--crew"]["status"] == "ready" and len(L["v-single--crew"]["files"]["photos"]) == 1, L["v-single--crew"]["status"])

# unpick
H.save_pick("v-single", "tee", False); r = H.sync(log=quiet); L = {x["variant_id"]: x for x in H.read_listings()}
check("an unpicked listing is withdrawn, the other stays", r["withdrawn"] == 1 and L["v-single--tee"]["status"] == "withdrawn" and L["v-single--crew"]["status"] == "ready", r)
H.save_pick("v-single", "tee", True); r = H.sync(log=quiet); check("picking it again builds it again", r["built"] == 1 and {x["variant_id"]: x for x in H.read_listings()}["v-single--tee"]["status"] == "needs_photo", r)
check("counts by status", H.counts() == {"ready": 1, "needs_photo": 2, "not_built": 1}, H.counts())

# the band is put back
import mockup as M
before = (M.file_band, M.view_photo)
with H.shirt_band("Crewneck Sweatshirt", {}): inside = M.file_band is not before[0]
check("the shirt band replaces the file band only while it is open", inside and (M.file_band, M.view_photo) == before)

# BENCH /shirts
built = []; A.shirts_build = lambda vid: built.append(vid)
body = lambda r: json.loads(r.body)
r = body(A.shirts_data())
check("the page lists the 4 designs, two products and the niches", len(r["designs"]) == 4 and [p["key"] for p in r["products"]] == ["crew", "tee"] and r["total"] == 4 and {n["name"] for n in r["niches"]} == {"christmas", "streetwear", "default"}, r["niches"])
row = next(d for d in r["designs"] if d["variant_id"] == "v-single")
check("a picked design shows its listing's state, colors, prices and mock-ups", row["items"]["crew"]["status"] == "ready" and row["items"]["crew"]["colors"] == ["White", "Sand"]
      and row["items"]["crew"]["prices"] == [39.99, 44.99] and row["items"]["crew"]["mockups"][0].startswith("/files/hardgoods/"), row["items"]["crew"])
row = next(d for d in r["designs"] if d["variant_id"] == "v-pair"); check("a pair says why the tee is off", "crewneck only" in row["items"]["tee"]["cant"] and row["pair"] is True)
check("filters: niche and picked", [d["variant_id"] for d in body(A.shirts_data(niche="streetwear"))["designs"]] == ["v-pair"] and len(body(A.shirts_data(show="picked"))["designs"]) == 3
      and [d["variant_id"] for d in body(A.shirts_data(show="todo"))["designs"]] == ["v-nowords"])
A.shirts_pick(A.ShirtPick(variant_id="v-plain", product="crew", on=True))
check("a tap saves the pick and starts the build", H.read_picks()["v-plain"]["crew"] is True and built == ["v-plain"], built)
A.shirts_pick(A.ShirtPick(variant_id="v-plain", product="crew", on=False)); check("a second tap unpicks", H.read_picks()["v-plain"]["crew"] is False and len(built) == 2)
def refused(n, code, **k):
    try: A.shirts_pick(A.ShirtPick(**k)); check(n, False)
    except HTTPException as e: check(n, e.status_code == code, e.status_code)
refused("an unknown product is 400", 400, variant_id="v-single", product="mug", on=True)
refused("a design that is not approved is 404", 404, variant_id="v-rejected", product="crew", on=True)
refused("a pair on the tee is 400", 400, variant_id="v-pair", product="tee", on=True)
try: A.shirts_data(show="weird"); check("an unknown tab is 400", False)
except HTTPException as e: check("an unknown tab is 400", e.status_code == 400)
print(f"\n{len(fails)} failed" if fails else "\nall passed"); sys.exit(1 if fails else 0)
