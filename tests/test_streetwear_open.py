#!/usr/bin/env python3
# test_streetwear_open-rev1-2026-11-11.py, 2026-11-11 04:50 PST. TYPESET rev4p (Hov: "Words and color first"): the phrase file feeds the
# streetwear statements, generated colorways clear the contrast bar, and a spec whose colorway the config no longer makes still builds.
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import typeset as T

ok = bad = 0
def check(name, cond):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    print(("  ok    " if cond else "  FAIL  ") + name)

# 1. rows split the way Hov split his own (seeds/typeset/streetwear.txt)
for phrase, want in [("Mind Your Business", ["Mind Your", "Business."]), ("Made for More", ["Made", "for", "More."]),
                     ("It Is What It Is", ["It Is", "What", "It Is."]), ("Everything Is Temporary", ["Everything", "Is", "Temporary."]),
                     ("Not for Everyone", ["Not for", "Everyone."]), ("Unbothered", ["Unbothered."]), ("Nobody Cares!", ["Nobody", "Cares!"])]:
    check(f"split {phrase!r} -> {' / '.join(want)}", T.split_rows(phrase) == want)
check("no row ends on a small word", all(not r.split()[-1].lower() in T.LINK_WORDS for r in T.split_rows("I Paused My Game to Be Here")[:-1]))
check("a row over 12 characters only if it is one word", all(len(r) <= 12 or " " not in r for r in T.split_rows("Overdressed and Underpaid")))
check("too long to set in 4 rows -> None", T.split_rows("one two three four five six seven eight nine") is None)

# 2. the phrase file feeds the street lane, nothing doubled, faith untouched
P = T.pools("streetwear")
norm = lambda rows: " ".join("".join(c for c in " ".join(rows).lower() if c.isalnum() or c == " ").split())
street = [norm(r) for _, r in P["statement"]["street"]]
check("street lane grew past the word file's 18", len(street) > 18)
check("no statement twice in the street lane", len(street) == len(set(street)))
check("'sarcasm loading' (phrase file only) is in", "sarcasm loading" in street)
check("'stay humble' (inside Hov's Stay | Humble. / Stay / Hungry.) is not added again", "stay humble" not in street)
check("faith lane is the word file's 14", len(P["statement"]["faith"]) == 14)
check("every statement fits 4 rows", all(len(r) <= 4 for _, r in P["statement"]["street"]))

# 3. generated colorways clear the bar in the config
cw = T.pools_config("streetwear")["colorways"]; bar = cw["bar"]; ls, ds = cw["light_shirt"], cw["dark_shirt"]
gen = T.GENERATED.get("streetwear", [])
check("generated colorways exist", len(gen) > 10)
fails = [n for n in gen if not (T.contrast(T.PALETTES[n]["ink"], ls) >= bar["light_ink"] and T.contrast(T.PALETTES[n]["pop"], ls) >= bar["light_accent"]
         and T.contrast(T.PALETTES[n]["ink"], T.PALETTES[n]["pop"]) >= bar["ink_vs_accent"]
         and T.contrast(T.PALETTES[n + "_dark"]["ink"], ds) >= bar["dark_ink"] and T.contrast(T.PALETTES[n + "_dark"]["pop"], ds) >= bar["dark_accent"]
         and T.contrast(T.PALETTES[n + "_dark"]["ink"], T.PALETTES[n + "_dark"]["pop"]) >= bar["dark_ink_vs_accent"])]
check("every generated colorway clears every bar", not fails)
check("each has a dark-shirt twin", all(T.INK_PAIRS.get(n) == n + "_dark" for n in gen))
check("Hov's picks unchanged", T.PALETTES["street_rust"] == {"ink": "#2E2B28", "pop": "#C2622D", "paper": "#F2EDE3"} and T.INK_PAIRS["street_rust"] == "street_rust_dark")
check("generation is the same every run", T.generate_colorways(cw).keys() == T.generate_colorways(cw).keys() and list(T.generate_colorways(cw)) == gen)

# 4. a spec whose generated colorway is gone from the config still builds from its saved colors
d = {"palette": "gen_gone_test", "palette_dark": "gen_gone_test_dark", "colors": {"ink": "#111111", "pop": "#C2622D", "paper": "#F2EDE3"},
     "colors_dark": {"ink": "#EEEEEE", "pop": "#E07B3E", "paper": "#151515"}}
check("pal_of light from saved colors", T.pal_of(d)["ink"] == "#111111")
check("pal_of dark from saved colors", T.pal_of(d, dark=True)["ink"] == "#EEEEEE")
check("pal_of on a pick is the pick", T.pal_of({"palette": "street_mono", "palette_dark": "street_mono_dark"}, True) is T.PALETTES["street_mono_dark"])

print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
