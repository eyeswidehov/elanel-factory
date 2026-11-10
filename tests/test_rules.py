#!/usr/bin/env python3
# test_rules-rev1-2026-11-09.py
# Created 2026-11-10 00:05 PST (pipeline audit Medium 14: "tests for listing_rules, step_status, fixed_block ... since those guard money").
# Reads config/factory.yaml and real files under out/ only; writes nothing; no call reaches Etsy or the text model.
# Run: .venv/bin/python tests/test_rules.py
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import listing_rules as R, foreman, scribe

fails = []
def check(name, ok, got=""):
    print(("PASS " if ok else "FAIL ") + name + (f"   got {got!r}" if not ok and got != "" else "")); ok or fails.append(name)

# ---- the price ladder (config/factory.yaml)
for n, want in ((1, 3.50), (2, 6.00), (3, 6.00), (4, 8.00), (6, 8.00), (7, 11.00), (12, 11.00), (13, 15.00), (21, 15.00), (25, 15.00), (26, 25.00), (77, 25.00), (150, 25.00), (151, None), (0, None)):
    check(f"ladder: {n} design(s) -> {want}", R.ladder_price(n) == want, R.ladder_price(n))
check("design count: single", R.design_count({"print_png": "x"}) == 1)
check("design count: bundle", R.design_count({"bundle": {"count": 21}}) == 21)
check("design count: set", R.design_count({"bundle": {"kind": "set", "count": 6}}) == 6)

# ---- validate() on hand-made listings
ctx = R.Context.__new__(R.Context); ctx.cfg = R.config(); ctx.cards = {}; ctx.listings = {}; ctx.on_etsy = {}; ctx.live = {}; ctx._keys = {}
good = {"variant_id": "t1", "niche": "christmas", "digital": True, "files": {"print_png": "a.png"},
        "title": "Merry Christmas PNG, Retro Christmas Shirt Design for DTF and Sublimation",
        "description": "A retro design.\n\nWHAT YOU GET\nOne design, 1 file:\n- PNG\n\n" + R.credit()}
check("a clean single passes", ctx.validate(good) == [], ctx.validate(good))
bad = lambda **k: ctx.validate({**good, **k})
check("R1: SVG in the title with no SVG", any(e.startswith("R1") for e in bad(title="Merry Christmas SVG PNG, Retro Shirt Design")))
check("R3: 151 designs has no price", any(e.startswith("R3") for e in bad(files={"bundle": {"count": 151, "members": []}})))
check("R5: missing credit", any(e.startswith("R5") for e in bad(description="WHAT YOU GET\nOne design, 1 file:\n- PNG")))
check("R6: single without 'One design'", any(e.startswith("R6") for e in bad(description="A design.\n" + R.credit())))
check("R8: unmapped niche", any(e.startswith("R8") for e in bad(niche="no-such-niche")))
promise = (ctx.cfg.get("no_promises") or ["best seller"])[0]
check(f"R9: promise word '{promise}'", any(e.startswith("R9") for e in bad(description=good["description"] + f"\nOur {promise}!")))
check("R2: pipe-stacked title", any(e.startswith("R2") for e in bad(title="Merry Christmas PNG | Retro | Shirt | DTF | Sublimation")))
# R7: same phrase, niche and layout as a live listing
ctx.cards = {"t1": {"text": "Merry Christmas", "_niche": "christmas", "typeset": {"template": "hero"}},
             "t0": {"text": "Merry Christmas", "_niche": "christmas", "typeset": {"template": "hero"}}}
ctx.on_etsy = {"t0": {"listing_id": 1, "etsy_state": "active"}}; ctx._keys = {ctx.dup_key({"variant_id": "t0", "niche": "christmas"}): ["t0"]}
check("R7: duplicate of a live listing", any(e.startswith("R7") for e in ctx.validate(good)))

# ---- FOREMAN's step status from the done line
for name, rc, out, want in (("scribe", 0, "done: 4 ready, 0 parked -> x", "ok"), ("scribe", 0, "done: 3 ready, 1 parked -> x", "PARTIAL"),
                            ("scribe", 0, "done: 0 ready, 2 parked -> x", "FAILED"), ("forge", 1, "anything", "FAILED"),
                            ("scout", 0, "no queue line", "FAILED"), ("herald", 0, "checked on Etsy: 3, HTTP 429 on 2", "PARTIAL"),
                            ("herald", 0, "done — 2 draft(s) complete, 0 skipped (physical), 1 failed.", "PARTIAL"), ("lens", 0, "no done line at all", "ok")):
    got = foreman.step_status(name, rc, out); check(f"step_status {name}: {out[:40]!r} -> {want}", got == want, got)

# ---- SCRIBE's fixed block, on a real approved typeset design's files (read only)
d = json.loads((ROOT / "queue" / "03-designs.json").read_text())
v = next(v for c in d["designs"] for v in c.get("variants", []) if v.get("status") == "approved" and v.get("made_by") == "typeset"
         and (v.get("files") or {}).get("svg") and not (v.get("files") or {}).get("bundle") and (ROOT / "out" / v["files"]["print_png"]).exists())
blk = scribe.fixed_block({"digital": True}, v["files"])
check("fixed block: WHAT YOU GET, one design", blk.startswith("WHAT YOU GET\nOne design,"), blk[:40])
check("fixed block: ends with the credit", blk.rstrip().endswith(R.credit()), blk[-80:])
check("fixed block: the SVG travels in a ZIP", "ZIP file with" in blk)
from PIL import Image
with Image.open(ROOT / "out" / v["files"]["print_png"]) as im: w, h = im.size
check("fixed block: states the measured pixel size", f"{w} x {h} px" in blk)
check("fixed block: physical gets the credit only", scribe.fixed_block({"digital": False}, {}) == scribe.DISCLOSURE)

print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
