#!/usr/bin/env python3
# test_publish_dupes-rev1-2026-11-09.py
# Created 2026-11-09 22:55 PST (pipeline audit Medium 6). HERALD rev31 must not make a second Etsy listing when a create's answer is lost,
# and the duplicate rule (R7) must count a draft made earlier in the same run. Stub client and stub uploads; no call reaches Etsy.
# Run: .venv/bin/python tests/test_publish_dupes.py
import sys
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import herald, listing_rules

fails = []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name); ok or fails.append(name)

L = {"variant_id": "v1", "concept_id": "c1", "title": "Merry Christmas SVG PNG, Retro Shirt Design", "digital": True, "files": {}}
herald.listing_images = lambda files, slug: []          # no photos or files in these tests
herald.file_slug = lambda t: "x"
created = []
def fake_create(c, shop, L, price):
    created.append(L["variant_id"]); return {"listing_id": 900 + len(created), "state": "draft", "url": "u"}
herald.create_draft = fake_create

class Resp:
    def __init__(s, results): s.results = results; s.status_code = 200
    def raise_for_status(s): pass
    def json(s): return {"results": s.results}
class C:
    def __init__(s, drafts): s.drafts = drafts; s.calls = []
    def get(s, url, params=None): s.calls.append((url, params)); return Resp(s.drafts)

# 1. a create whose answer was lost: the record says creating, Etsy has the draft -> adopt it, create nothing
t0 = datetime.now().astimezone() - timedelta(minutes=5)
rec = {"variant_id": "v1", "concept_id": "c1", "creating_at": t0.isoformat(timespec="seconds"), "complete": False}
pub = {"published": [rec]}; by = {"v1": rec}; saves = []
c = C([{"listing_id": 777, "title": L["title"].replace("'", "&#39;"), "created_timestamp": int(t0.timestamp()) + 3, "state": "draft"}])
herald.publish_one(c, "1", L, 3.5, {}, "x", rec, pub, by, lambda: saves.append(1))
check("lost answer: no second create", created == [])
check("lost answer: the draft on Etsy is adopted", by["v1"].get("listing_id") == 777 and by["v1"].get("complete") is True and "creating_at" not in by["v1"])
check("lost answer: one record, not two", len(pub["published"]) == 1)

# 2. same, but Etsy has no such draft (the create really failed) -> create once
rec = {"variant_id": "v1", "concept_id": "c1", "creating_at": t0.isoformat(timespec="seconds"), "complete": False}
pub = {"published": [rec]}; by = {"v1": rec}
herald.publish_one(C([{"listing_id": 5, "title": "Something else", "created_timestamp": int(t0.timestamp()) + 3}]), "1", L, 3.5, {}, "x", rec, pub, by, lambda: None)
check("no draft found: created once", created == ["v1"] and by["v1"]["listing_id"] == 901)

# 3. an older draft with the same title (made before this attempt) is not taken for the lost one
created.clear(); rec = {"variant_id": "v1", "concept_id": "c1", "creating_at": t0.isoformat(timespec="seconds"), "complete": False}
pub = {"published": [rec]}; by = {"v1": rec}
herald.publish_one(C([{"listing_id": 6, "title": L["title"], "created_timestamp": int(t0.timestamp()) - 3600}]), "1", L, 3.5, {}, "x", rec, pub, by, lambda: None)
check("older same-title draft ignored", created == ["v1"])

# 4. a fresh listing: 'creating' is saved BEFORE the create call, so a crash inside it leaves the marker
created.clear(); seen = {}
def boom(c, shop, L, price):
    seen["rec"] = dict(by.get("v1") or {}); raise TimeoutError("answer lost")
herald.create_draft = boom; pub = {"published": []}; by = {}; saved = []
try:
    herald.publish_one(C([]), "1", L, 3.5, {}, "x", None, pub, by, lambda: saved.append([dict(p) for p in pub["published"]]))
except TimeoutError:
    pass
check("crash in create: marker saved first", bool(saved) and saved[0][0].get("creating_at") and not saved[0][0].get("listing_id"))
herald.create_draft = fake_create

# 5. R7 inside one run: the second listing with the same phrase, niche and layout is held once the first is made
ctx = listing_rules.Context.__new__(listing_rules.Context)
ctx.cards = {"a": {"text": "Merry Christmas", "_niche": "christmas", "typeset": {"template": "hero"}},
             "b": {"text": "Merry Christmas", "_niche": "christmas", "typeset": {"template": "hero"}}}
ctx.on_etsy = {}; ctx._keys = {}
A, B = {"variant_id": "a", "niche": "christmas"}, {"variant_id": "b", "niche": "christmas"}
k = ctx.dup_key(B)
check("R7: nothing live yet", not [v for v in ctx._keys.get(k, []) if v != "b"])
ctx.on_etsy["a"] = {"listing_id": 901, "etsy_state": "draft"}; ctx.add_live(A)
check("R7: tonight's first draft now counts", [v for v in ctx._keys.get(k, []) if v != "b"] == ["a"])
ctx.add_live(A); check("R7: adding twice keeps one", ctx._keys[k] == ["a"])

print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
