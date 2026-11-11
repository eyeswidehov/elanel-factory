#!/usr/bin/env python3
# test_spellcheck-rev1-2026-11-10.py
# Created 2026-11-10 PST (Hov: "Vision check + spell check"). agents/spellcheck.py on known cases: the slips it must catch (a real but
# rare word next to a niche word, a doubled letter), the shop vocabulary it must accept, and listing rule R12. Offline.
# Run: .venv/bin/python tests/test_spellcheck.py
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import spellcheck, listing_rules

fails = []
def check(name, ok, got=""):
    print(("PASS " if ok else "FAIL ") + name + (f"   got {got!r}" if not ok else "")); ok or fails.append(name)

for text, want in [("GALANTINE'S DAY BRUNCH", "galentine"), ("Merry Christmass", "christmas")]:
    b = spellcheck.check(text); check(f"caught: {text}", any(g == want for _, g in b), b)
for text in ["Galentine's Day Brunch", "Palentine Vibes", "Howdy Y'all", "Boot Scootin", "Santa's Favorite", "Not Your Valentine",
             "Oil Painting Greeting", "Lassoed Heart", "Streetwear Text PNG Bundle", "SVG PNG DTF Sublimation", "Cottagecore Hoodie"]:
    b = spellcheck.check(text); check(f"accepted: {text}", b == [], b)

ctx = listing_rules.Context()
L = {"variant_id": "x", "niche": "christmas", "digital": True, "files": {"print_png": "a.png"}, "title": "Galantine's Day Brunch PNG",
     "tags": ["christmass tee"], "description": listing_rules.credit()}
r12 = [e for e in ctx.validate(L) if e.startswith("R12")]
check("R12 holds a misspelled title and tag", len(r12) == 1 and "galentine" in r12[0] and "christmas" in r12[0], r12)
L.update(title="Galentine's Day Brunch PNG", tags=["christmas tee"])
check("R12 passes clean words", not [e for e in ctx.validate(L) if e.startswith("R12")])

print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
