#!/usr/bin/env python3
# test_streetlook-rev1-2026-11-11.py. The look is separate from the niche (agents/streetlook.py, TYPESET rev4s): a theme niche's words as
# pools, streetwear statements as top/part1/part2/bottom, and the split of a batch. Briefs go to a scratch out/typeset; no text model, no GPU.
# Run: .venv/bin/python tests/test_streetlook.py
import argparse, json, random, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import typeset as T, streetlook as S
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)

P = S.theme_pools("western")
sup, mains = T.wordfile("western")
check("a theme niche's themes become lanes", set(P["statement"]) == {t for t, v in sup.items() if len(v) >= 2}, sorted(P["statement"]))
lane = sorted(P["statement"])[0]
words = {S.norm(f"{a} {b}") for a, b in mains} | {S.norm(l) for l in T.phrases("western")}
check("every statement is Hov's own words, only split into rows", all(S.norm(" ".join(r)) in words for _, r in P["statement"][lane]))
check("rows keep to 12 characters unless one long word", all(len(x) <= 12 or " " not in x for _, r in P["statement"][lane] for x in r))
check("small lines come from that theme", P["subline"][lane] == sup[lane])
check("titles are one or two words, 13 characters at most", all(len(t.split()) <= 2 and len(t) <= 13 for t in P["title"][lane]) and P["title"][lane])
check("subjects come from the theme's hero list", P["subject"][lane] == T.heroes("western")[lane])
check("a niche with no word file still gives one lane from its phrase list", list(S.theme_pools("bachelorette")["statement"]) == ["general"])

check("two parts within 12 and 16 characters", S.two_parts(["No Days", "Off."]) == ("No Days", "Off"), S.two_parts(["No Days", "Off."]))
check("the most even cut wins", S.two_parts(["Mind", "Your", "Business."]) == ("Mind Your", "Business"), S.two_parts(["Mind", "Your", "Business."]))
check("too long to cut is refused", S.two_parts(["Everything", "Is Temporary", "Especially This."]) is None)
check("one word is refused", S.two_parts(["Unbothered."]) is None)
check("echo wants one first word of 4 to 8 letters", S.two_parts(["Blessed", "Not Lucky."], (4, 8)) == ("Blessed", "Not Lucky") and S.two_parts(["No", "Days Off."], (4, 8)) is None)

lay = S.parts_layouts("streetwear")
check("borrowed layouts: flat, in rotation, not neon, not on request", "neon" not in lay and all(T.LAYOUTS[t].get("words") == "parts" and not T.LAYOUTS[t].get("on_request") for t in lay) and {"echo", "varsity", "bubble", "poster_brush"} <= set(lay), lay)

tmp = Path(tempfile.mkdtemp()); T.OUT = tmp; T.logger = lambda: (lambda m: None)
A = lambda **k: argparse.Namespace(**{"palette": "", "layout": "", "themes": "", "art": "", "batch": "", "dry_run": False, **k})
def newest(): return json.loads(max(tmp.glob("*/specs.json"), key=lambda p: p.stat().st_mtime).read_text())["designs"]
cfg = S.config()
S.config = lambda: {**cfg, "other_layouts_share": 0.34}
T.cmd_brief(A(niche="streetwear", n=6)); d = newest()
parts = [x for x in d if T.LAYOUTS[x["template"]].get("words") == "parts"]
check("streetwear: a third of the batch in the borrowed layouts", len(parts) == 2 and len(d) <= 6, [x["template"] for x in d])
check("one batch, numbered 1.. with no gaps", [x["n"] for x in d] == list(range(1, len(d) + 1)))
check("a borrowed design has top, two parts, bottom and seven icons", all(x["part1"] and x["part2"] and len(x["small_icons"]) == 5 and x["hero_icon"] and x["side_icon"] for x in parts), parts[:1])
check("its lanes alternate", len({x["theme"] for x in parts}) == 2, [x["theme"] for x in parts])
check("a generated colorway carries its colors for a later rebuild", all("colors" in x for x in parts if x["palette"] in T.GENERATED_LABELS))
S.config = lambda: {**cfg, "other_layouts_share": 0}
T.cmd_brief(A(niche="streetwear", n=4)); d = newest()
check("share 0: streetwear as before", all(T.LAYOUTS[x["template"]].get("words") == "pools" for x in d))
T.cmd_brief(A(niche="streetwear", n=3, layout="statement")); d = newest()
check("a named layout is not mixed", {x["template"] for x in d} == {"statement"})

check("western keeps its own look (config niche_share)", S.share_for("western") == 0 and S.share_for("valentines") == cfg["streetwear_share"], (S.share_for("western"), S.share_for("valentines")))
S.config = lambda: {**cfg, "streetwear_share": 1.0, "niche_share": {}}
T.cmd_brief(A(niche="western", n=6)); d = newest()
check("a theme niche in the streetwear layouts, no text model", len(d) == 6 and all(T.LAYOUTS[x["template"]].get("words") == "pools" and x["niche"] == "western" for x in d), [x["template"] for x in d])
check("it draws streetwear's colorways", any(x["palette"] in T.GENERATED_LABELS or x["palette"] in T.STREET_COLORWAYS for x in d))
check("top line and italic line differ", all(not x["tagline"] or x["tagline"].lower() != x["subline"].lower() for x in d))
T.cmd_brief(A(niche="valentines", n=4)); d = newest()
check("a layout with no words for it passes its turn (valentines has no titles)", len(d) == 4 and not {x["template"] for x in d} & {"gothic", "wordmark"}, [x["template"] for x in d])
T.cmd_brief(A(niche="western", n=3, layout="tallbubble")); d = newest()
check("tallbubble takes two-row statements only", len(d) == 3 and all(len(x["lines"]) == 2 for x in d), [x["lines"] for x in d])
S.config = lambda: {**cfg, "streetwear_share": 0.67, "niche_share": {}}
import forge
forge.llama_up = lambda: False
try: T.cmd_brief(A(niche="western", n=6)); check("the niche-layout share still needs the text model", False)
except SystemExit as e: check("the niche-layout share still needs the text model", "llama-server" in str(e), str(e))
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
