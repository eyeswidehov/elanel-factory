#!/usr/bin/env python3
# set_card_phrases.py rev1 - 2026-11-03 PST
# Writes per-concept phrase lists from a JSON file to each concept's `phrases` in queue/01-concepts.json, under the queue lock.
# Refuses the whole file if any line isn't exactly in that concept's niche bank, or would be dropped by FORGE's text filter.
# Dry run unless --apply. Usage: python3 tools/set_card_phrases.py seeds/phrases/card-phrases-rev1-2026-11-03.json [--apply]
import json, shutil, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import forge
from queuefile import update_json
P = ROOT / "queue" / "01-concepts.json"
wanted = {k: v for k, v in json.loads(Path(sys.argv[1]).read_text()).items() if not k.startswith("_")}
concepts = {c["concept_id"]: c for c in json.loads(P.read_text())["queue"]}
bad = []
for cid, lines in wanted.items():
    c = concepts.get(cid)
    if not c:
        bad.append(f"{cid}: no such concept"); continue
    bank = {l.strip() for l in (ROOT / "seeds" / "phrases" / f"{c['niche']}-phrases.txt").read_text().splitlines() if l.strip() and not l.startswith("#")}
    bad += [f"{cid} ({c['niche']}): not in the bank: {l}" for l in lines if l not in bank]
    kept, source = forge.text_options({"phrases": lines})
    bad += [f"{cid}: FORGE would drop: {l}" for l in lines if l not in kept]
    if len(set(lines)) != len(lines): bad.append(f"{cid}: repeated line")
    print(f"{cid} {c['niche']:13} {c['keyword']:32} {len(lines):2} phrases  source={source}")
if bad:
    print("\n".join(["REFUSED:"] + bad)); sys.exit(1)
if "--apply" not in sys.argv:
    print("dry run: nothing written"); sys.exit(0)
b = ROOT / "out" / f"01-concepts.json.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-card-phrases"
shutil.copy2(P, b)
def mutate(d):
    for c in d["queue"]:
        if c["concept_id"] in wanted:
            c["phrases"] = wanted[c["concept_id"]]
update_json(P, {"queue": []}, mutate)
print(f"wrote {len(wanted)} concept(s); backup {b.relative_to(ROOT)}")
