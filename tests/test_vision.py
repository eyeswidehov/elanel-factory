#!/usr/bin/env python3
# test_vision-rev1-2026-11-10.py
# Created 2026-11-10 PST. agents/vision.py's verdict, decided in code from what the model read: missing or repeated text FAILS, extra words,
# spelling or real defect flags CHECK, a clean read is OK; the model's "misspelled" claims count only when the spell check agrees; the
# expected text comes from each layout's own fields. Offline: reads are canned, no model or server.
# Run: .venv/bin/python tests/test_vision.py
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import vision

fails = []
def check(name, ok, got=""):
    print(("PASS " if ok else "FAIL ") + name + (f"   got {got!r}" if not ok else "")); ok or fails.append(name)

V = lambda exp, text, defects=(), opt=None: vision.verdict(exp, {"text": list(text), "defects": list(defects)}, opt)
r = V(["Walk", "By Faith", "Not By", "Sight."], ["WALK", "BY", "NOT", "BY", "SIGHT", "FAITH", "NOT", "BY", "SIGHT"])
check("repeated line (Kittl's Walk By Faith) FAILS", r["status"] == "FAIL" and r["repeated"], r)
r = V(["Hot Cocoa", "Season", "Warm & Fuzzy", "Handmade Comfort"], ["WARM & FUZZY", "HOT COCOA", "SEASON", "HANDMADE COMFORT"])
check("clean read is OK", r["status"] == "OK", r)
r = V(["Merry", "Christmas"], ["MERRY"])
check("missing word FAILS", r["status"] == "FAIL" and r["missing"] == ["CHRISTMAS"], r)
r = V(["Grace", "Upon", "Grace."], ["GRACE", "UPON", "GRACE."])
check("a word the design repeats on purpose is not a repeat", r["status"] == "OK", r)
r = V(["Howdy", "Y'all"], ["HOWDY", "Y'ALL", "EST. 2026"])
check("fixed layout words (EST., year) are allowed", r["status"] == "OK", r)
r = V(["Howdy", "Y'all"], ["HOWDY", "Y'ALL", "PARTNER"])
check("an extra word is CHECK", r["status"] == "CHECK" and r["extra"] == ["PARTNER"], r)
r = V(["Walk", "By Faith"], ["WALK", "BY FAITH", "Let's walk it out together."], opt=["Let's walk it out together."])
check("optional small text is allowed", r["status"] == "OK", r)
r = V(["Reindeer", "Rodeo"], ["REINDEER", "RODEO"], ["REINDEER is a misspelling of REINDEER"])
check("model spelling claim without a spell-check hit is dropped", r["status"] == "OK" and not r["flags"], r)
r = V(["Merry", "Christmas"], ["MERRY", "CHRISTMAS"], ["The 'M' of Merry is cut off at the left edge"])
check("a cut-off flag is CHECK", r["status"] == "CHECK" and r["flags"], r)
r = V(["Everything", "Is", "Temporary."], ["EVERYTHING", "IS", "TEMPORARY.", "Everything Is Temporary"],
      ["Repeated text: 'Everything Is Temporary' appears as a cursive overlay"], opt=["Everything Is Temporary."])
check("overlap script repeating the phrase is the design's own", r["status"] == "OK", r)
r = V(["Ho Ho Ho"], ["Ho", "Ho Ho"], ["The text 'Ho Ho Ho' is repeated, split over two lines"])
check("a model 'repeated' claim the line count doesn't back is dropped", r["status"] == "OK", r)
r = V([], ["SOUTHERN", "& CHIC"])
check("a picture design with no recorded text: its lettering is not extra", r["status"] == "OK", r)
r = V([], ["The optical tlextig"])
check("...but its spelling is still checked", r["status"] == "CHECK" and r["spelling"], r)

vision._specs = {"h": {"part1": "Merry", "part2": "Christmas", "top": "Made With Love", "bottom": "Secret Recipe", "main": "Merry Christmas"},
                 "s": {"lines": ["Walk", "By Faith"], "main": "Walk By Faith", "script": "Walk By Faith", "subline": "Let's go", "micro": "Psalm"},
                 "g": {"lines": ["Redeemed"], "title": "Redeemed", "tagline": "Made new", "main": "Redeemed"}}
req, opt = vision.expected_of({"variant_id": "h"})
check("hero: main phrase + small lines required", req == ["Merry", "Christmas", "Made With Love", "Secret Recipe"], req)
req, opt = vision.expected_of({"variant_id": "s"})
check("statement: lines required, script/subline/micro optional", req == ["Walk", "By Faith"] and "Walk By Faith" in opt and "Psalm" in opt, (req, opt))
req, opt = vision.expected_of({"variant_id": "g"})
check("gothic: title not counted twice", req == ["Redeemed"], req)
req, opt = vision.expected_of({"variant_id": "none", "text": "Bride Tribe"})
check("no spec: the card's text", req == ["Bride Tribe"], req)

# the hold (agents/visionhold.py)
import visionhold as H
F = {"status": "FAIL", "at": "t1", "missing": ["SANTA"], "repeated": []}
check("hold: FAIL is held and says why", "missing SANTA" in H.held({"vision": F}), H.held({"vision": F}))
check("hold: CHECK and OK are not held", not H.held({"vision": {"status": "CHECK", "at": "t1"}}) and not H.held({"vision": {"status": "OK", "at": "t1"}}))
check("hold: a design not read is not held", not H.held({}) and not H.held(None))
check("hold: released read is not held", not H.held({"vision": F, "vision_ok": {"by": "hov", "read_at": "t1"}}))
check("hold: a new read needs a new release", bool(H.held({"vision": dict(F, at="t2"), "vision_ok": {"by": "hov", "read_at": "t1"}})))
check("hold: undone release (None) is held", bool(H.held({"vision": F, "vision_ok": None})))

print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
