#!/usr/bin/env python3
# test_picset-rev1-2026-11-10.py. Offline, scratch files: which subjects are next, which pictures may enter a bundle, the Done gate, numbering of later bundles, and FOREMAN's wiring.
# Run: .venv/bin/python tests/test_picset.py
import json, sys, tempfile, types
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import picset as P
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
t = Path(tempfile.mkdtemp()); P.ART = t / "art"; P.CONFIG = t / "sets.yaml"; P.DESIGNS = t / "03.json"
S = {"name": "outlaw grunge", "niche": "western", "keyword": "western png", "art": "g/o", "defringe": True, "skip": ["a-skip"], "wording": "{what}", "subjects": ["a skull", "a boot", "a hat", "a star"]}
T = {**S, "name": "outlaw tattoo", "art": "t/o", "defringe": False, "skip": []}
P.CONFIG.write_text(yaml.safe_dump({"per_set_per_night": 2, "min_new_for_bundle": 2, "colors": "x", "tail": "y", "sets": [S, T]}))
for d in ("g/o", "t/o"): (P.ART / d).mkdir(parents=True)
for n in ("a-skull.png", "a-boot.rejected.png", "a-skip.png", "old-one.png", "new-one.png"): (P.ART / "g/o" / n).write_bytes(b"x")
for n in ("a-skull.png", "a-boot.png", "a-hat.png"): (P.ART / "t/o" / n).write_bytes(b"x")
card = lambda g, m: {"variant_id": g, "typeset": {"group": f"clipart {g}"}, "files": {"bundle": {"members": [f"clipart:{x}" for x in m]}}}
P.DESIGNS.write_text(json.dumps({"designs": [{"variants": [card("outlaw grunge", ["old-one"]), card("outlaw tattoo", ["a-skull"]), card("other set", ["new-one"])]}]}))
check("drawn and rejected subjects are not redrawn", P.todo(S) == ["a hat", "a star"], P.todo(S))
check("a night is capped per set", P.missing() == 3, P.missing())
check("earlier bundles of this set only", P.earlier_bundles(S) == (1, {"old-one"}), P.earlier_bundles(S))
check("a picture already bundled, a skipped one and a rejected one stay out", set(P.unbundled(S)) == {"a-skull", "new-one"}, P.unbundled(S))
check("a defringe set waits for Done", P.pool(S) == [], P.pool(S))
check("taps waiting are counted", P.waiting_taps() == 2, P.waiting_taps())
(P.ART / "g/o" / "paper-picks.json").write_text(json.dumps({"a-skull": {"spots": [1], "checked": True}, "new-one": {"spots": [1]}}))
check("only Done pictures enter", P.pool(S) == ["a-skull"], P.pool(S))
check("taps waiting go down", P.waiting_taps() == 1, P.waiting_taps())
check("a clean set needs no Done", set(P.pool(T)) == {"a-boot", "a-hat"}, P.pool(T))
calls = []
real = P.subprocess.run
P.subprocess.run = lambda cmd, **k: (calls.append(cmd), types.SimpleNamespace(returncode=0, stdout="ok", stderr=""))[1]
P.cmd_build(types.SimpleNamespace(dry_run=False)); P.subprocess.run = real
check("only the set with enough pictures builds", len(calls) == 1, calls)
c = calls[0]; v = lambda f: c[c.index(f) + 1]
check("a later bundle is numbered", v("--theme") == "outlaw tattoo vol 2", c)
check("the bundle takes only the new pictures", set(v("--only").split(",")) == {"a-boot", "a-hat"}, c)
check("a clean set is not defringed", "--defringe" not in c, c)
real_conf = yaml.safe_load((ROOT / "config" / "picture-sets.yaml").read_text())
check("every real set names its folder, keyword, wording and subjects", all(s["art"] and s["keyword"] and "{what}" in s["wording"] and s["subjects"] for s in real_conf["sets"]))
check("no real subject is listed twice in a set", all(len({w for w, _ in P.subjects(s)}) == len(s["subjects"]) for s in real_conf["sets"]))
src = (ROOT / "agents" / "foreman.py").read_text()
check("FOREMAN runs render, prepare and build behind the switch", all(x in src for x in ('nightly("picture_sets")', 'cy.agent("picset", "render", needs="comfy")', 'cy.agent("picset", "prepare")', 'cy.agent("picset", "build")')))
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
