#!/usr/bin/env python3
# test_research-rev1-2026-11-10.py
# Created 2026-11-10 PST (the three research agents). Offline: the text model and every outside source are stubbed; scratch folders only.
# Checks the promises the design makes: no source no finding (ALMANAC's evidence check), Etsy is never fetched, MUSE's lines obey TYPESET's
# limits, WARDEN and de-duplication, and nothing reaches a word file until Hov approves it. Run: .venv/bin/python tests/test_research.py
import json, sys, tempfile, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import research_common as R, almanac, muse

fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)

tmp = Path(tempfile.mkdtemp())
for k in ("LIBRARY", "BRIEFS", "INBOX", "CACHE"): setattr(R, k, tmp / k.lower())
R.PROPOSALS = tmp / "08-proposals.json"; muse.ROOT = tmp
(tmp / "briefs").mkdir(); (tmp / "inbox").mkdir()
(tmp / "briefs" / "testniche-2026-11-10-0000.yaml").write_text("label: Test Day\nwanted: [funny]\navoid: [generic]\nask_almanac: [Topic]\ntell_muse: {themes: [Galentines]}\n")

# 1. Etsy is refused before any request
try:
    R.fetch_json("https://openapi.etsy.com/v3/application/listings/active"); check("etsy refused", False)
except RuntimeError as e:
    check("etsy refused (hard rule 10)", "never fetched" in str(e))

# 2. ALMANAC keeps a finding only when its evidence is in the source text
TEXT = "Galentine's Day is celebrated on February 13 by women who honor their female friendships. Conversation hearts are small candies."
almanac.search = lambda t, n=2: ["Galentine's Day"]
almanac.article = lambda t: ("Galentine's Day", TEXT, "https://en.wikipedia.org/w/index.php?title=Galentine%27s_Day&oldid=1")
almanac.pageview_signal = lambda t, p: {"season_lift": 6.0}
almanac.wiki_license = lambda: "CC BY-SA 4.0 (test)"
R.llm_json = lambda s, u, log=print, retries=2: {"findings": [
    {"kind": "event", "subject": "Galentine's Day", "summary": "Friends celebrate the day before.", "evidence_text": "celebrated on February 13 by women who honor their female friendships"},
    {"kind": "saying", "subject": "made up", "summary": "Invented.", "evidence_text": "Galentine's Day was invented by a famous candy company in 1950"},
    {"kind": "imagery", "subject": "short", "summary": "Too short.", "evidence_text": "small candies"}]}
(tmp / "inbox" / "testniche-hov.txt").write_text("# my finds\nPalentine's brunch shirts sell\n")   # 2026-11-12: ALMANAC reads only <niche>-*.txt
(tmp / "inbox" / "othernich-hov.txt").write_text("Another niche's line\n")
a = types.SimpleNamespace(niche="testniche", topics="Galentine's Day", peak="02-14", max_articles=5, chunks=1, dry_run=False, no_discover=True, discover_top=0)
almanac.cmd_run(a)
lib = R.read_library("testniche")
check("evidence found in the text: kept", any("February 13" in f["evidence_text"] for f in lib))
check("evidence not in the text: dropped", not any("candy company" in f["evidence_text"] for f in lib))
check("evidence under 25 characters: dropped", not any(f["evidence_text"] == "small candies" for f in lib))
check("every finding has source, license and date", all(f["source"] and f["license"] and f["fetched"] for f in lib))
check("Hov's inbox line kept as hov_note", any(f["kind"] == "hov_note" and "Palentine" in f["summary"] for f in lib))
check("another niche's inbox file not read", not any("Another niche" in f["summary"] for f in lib))
almanac.cmd_run(a); check("a second run adds no duplicates", len(R.read_library("testniche")) == len(lib))

# 3. MUSE: limits, WARDEN, duplicates, then approve -> write
fid = next(f["id"] for f in lib if f["kind"] == "event")
answers = iter([
    {"themes": ["Galentines"]},
    {"main": [{"part1": "Galentines", "part2": "Club", "findings": [fid]}, {"part1": "Way Too Long Part One", "part2": "x"}, {"part1": "Howdy", "part2": "Y'all"}],
     "support": [{"text": "Est. February 13", "findings": [fid]}, {"text": "This small line is far longer than twenty six"}],
     "icons": [{"text": "conversation heart"}, {"text": "a very long icon name with too many words"}],
     "hero": [{"text": "two friends sharing a heart shaped donut"}],
     "phrases": [{"text": "Disney Princess Galentine"}, {"text": "Gals Before Pals"}]},
    {"tags": ["galentines shirt", "a tag that is much too long for etsy"]}])
R.llm_json = lambda s, u, log=print, retries=2: next(answers)
(tmp / "seeds" / "typeset").mkdir(parents=True); (tmp / "seeds" / "phrases").mkdir(parents=True)
(tmp / "seeds" / "typeset" / "western.txt").write_text("[main]\nHowdy / Y'all\n")
import compass; compass.taste = lambda: {"voice": {}}
muse.cmd_propose(types.SimpleNamespace(niche="testniche", dry_run=False))
ps = json.loads(R.PROPOSALS.read_text())["proposals"]; texts = {p["text"] for p in ps}
check("main within 12/16 kept, with its finding", any(p["text"] == "Galentines / Club" and p["findings"] == [fid] for p in ps))
check("main over the limit dropped", not any("Way Too Long" in t for t in texts))
check("a line another word file has: dropped", "Howdy / Y'all" not in texts)
check("support over 26 characters dropped", not any("far longer" in t for t in texts))
check("icon over 5 words dropped", not any("too many words" in t for t in texts))
check("WARDEN name dropped", not any("Disney" in t for t in texts))
check("tag over 20 characters dropped", "a tag that is much too long for etsy" not in texts and "galentines shirt" in texts)
check("all proposals pending, none written", all(p["status"] == "pending" for p in ps) and not (tmp / "seeds" / "typeset" / "testniche.txt").exists())
muse.cmd_decide(types.SimpleNamespace(niche="testniche", approve=",".join(p["id"] for p in ps if p["text"] != "Gals Before Pals"), approve_above=None,
                                      reject=next(p["id"] for p in ps if p["text"] == "Gals Before Pals"), why="test"))
ROOT_SAVE = muse.ROOT; (tmp / "out" / "research").mkdir(parents=True, exist_ok=True)
muse.cmd_write(types.SimpleNamespace(niche="testniche", dry_run=False))
wf = (tmp / "seeds" / "typeset" / "testniche.txt").read_text(); pf = (tmp / "seeds" / "phrases" / "testniche-phrases.txt").read_text()
check("word file written with [main] and [support: galentines]", "[main]\nGalentines / Club" in wf and "[support: galentines]\nEst. February 13" in wf)
check("icons and hero sections written", "[icons: galentines]" in wf and "[hero: galentines]" in wf)
check("rejected line not written", "Gals Before Pals" not in wf + pf)
check("phrases go below the mined line", pf.index("# --- mined") < pf.index("Galentines Club"))
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
