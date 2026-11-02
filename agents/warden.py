#!/usr/bin/env python3
"""
warden-rev2-2026-11-01.py
Elanel Agent Factory — WARDEN (Agent 2: trademark FLAG, not gate)
Created: 2026-10-22 04:55 PDT  (rev1)
rev2 2026-11-01 16:55 PST — 01-concepts.json is annotated under the shared queue lock from a fresh read (queuefile.update_json),
  so a BENCH decision made while WARDEN runs is no longer overwritten.

Decision (Hov, 2026-10-22): no USPTO lookup. WARDEN never blocks. It checks each
concept's keyword and tags against prompts/blocklist.txt and attaches a flag that
BENCH shows as a red TM FLAG badge. Hov decides at approval.

Reads:  queue/01-concepts.json, prompts/blocklist.txt
Writes: the same concepts annotated with c["warden"] = {checked_at, flagged, hits[]}
        (status is never changed), and out/warden-<date>.log

Blocklist format (prompts/blocklist.txt):
  # comment lines and blank lines ignored
  [Section name]            groups entries; the section name is shown as the reason
  phrase                    matched as whole words, case-insensitive
Matching: whole-word / whole-phrase only ("nike" flags "nike style tee", not "unikey").

Usage (from ~/elanel-factory, venv active):
  python3 agents/warden.py            # check every concept not yet checked
  python3 agents/warden.py --all      # re-check everything (after editing the blocklist)
  python3 agents/warden.py --test "mama bear tee"   # check one phrase, print result
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
BLOCKLIST = ROOT / "prompts" / "blocklist.txt"
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import update_json   # rev2


def load_blocklist(path: Path):
    if not path.exists():
        sys.exit(f"blocklist not found: {path}")
    entries, section = [], "Uncategorized"
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"\[(.+)\]", line)
        if m:
            section = m.group(1).strip(); continue
        phrase = " ".join(line.lower().split())
        pat = re.compile(r"(?<![a-z0-9])" + r"[\s\-_]+".join(map(re.escape, phrase.split())) + r"(?![a-z0-9])")
        entries.append((phrase, section, pat))
    return entries


def check_text(text: str, entries) -> list[dict]:
    t = " ".join(str(text).lower().split())
    return [{"phrase": p, "reason": s} for p, s, pat in entries if pat.search(t)]


def check_concept(c: dict, entries) -> dict:
    hits, seen = [], set()
    fields = [("keyword", c.get("keyword", ""))] + [("tag", t) for t in (c.get("tag_bank") or [])]
    for where, text in fields:
        for h in check_text(text, entries):
            key = (h["phrase"], where, text)
            if key not in seen:
                seen.add(key); hits.append({**h, "found_in": where, "text": text})
    return {"checked_at": datetime.now().isoformat(timespec="seconds"), "flagged": bool(hits), "hits": hits}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--test")
    args = ap.parse_args()

    entries = load_blocklist(BLOCKLIST)

    if args.test:
        hits = check_text(args.test, entries)
        print(f"{len(entries)} blocklist entries loaded")
        print("FLAG: " + "; ".join(f"'{h['phrase']}' ({h['reason']})" for h in hits) if hits else "clear — no blocklist match")
        return

    p = QUEUE / "01-concepts.json"
    if not p.exists():
        sys.exit(f"not found: {p}")
    OUT.mkdir(exist_ok=True)
    log = open(OUT / f"warden-{datetime.now():%Y-%m-%d}.log", "a")
    def say(s): print(s); log.write(s + "\n")

    say(f"[{datetime.now():%Y-%m-%d %H:%M}] WARDEN: {len(entries)} blocklist entries")
    count = {"n": 0, "flagged": 0}

    def apply(data):                       # rev2: local blocklist checks only, so the lock is held for well under a second
        for c in data["queue"]:
            if c.get("warden") and not args.all:
                continue
            c["warden"] = check_concept(c, entries); count["n"] += 1
            if c["warden"]["flagged"]:
                count["flagged"] += 1
                say(f"  FLAG  {c['keyword']}  <- " + ", ".join(f"'{h['phrase']}' ({h['reason']}, in {h['found_in']})" for h in c['warden']['hits']))
            else:
                say(f"  clear {c['keyword']}")

    update_json(p, None, apply)
    say(f"done: {count['n']} checked, {count['flagged']} flagged, 0 blocked (WARDEN never blocks)")


if __name__ == "__main__":
    main()
