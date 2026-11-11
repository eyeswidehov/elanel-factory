#!/usr/bin/env python3
"""
pairing-rev1-2026-11-11.py
Elanel Agent Factory — PAIRING: which picture goes with which statement (Hov 2026-11-11: "Yes, start pictures"; the graphic part of a
design must couple smoothly with the text).

Pictures carry moods in config/picture-sets.yaml (Claude's draft, Hov edits). Statements get moods once from the local text model and are
stored in config/statement-moods.yaml, which Hov edits too: a line there is never re-tagged. A design pairs its statement only with a kept
picture that shares at least one mood; the most shared moods win, then the picture used least.

  tag [--niche streetwear] [--redo]   moods for every statement of the niche's pools that has none (needs llama-server)
  show [--niche streetwear]           every statement with its moods and the kept pictures it can pair with
"""
import argparse
import random
import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
MOODS_FILE = ROOT / "config" / "statement-moods.yaml"
MOODS = ["faith", "hustle", "money", "rebel", "dark", "love", "chill", "city", "humor", "tech", "freedom", "time", "power", "pain", "nostalgia"]
MOOD_HELP = {"faith": "God, prayer, grace, church, angels", "hustle": "work, grind, ambition, discipline, winning", "money": "wealth, cash, luxury, gambling",
             "rebel": "defiance, rule breaking, danger, attitude", "dark": "death, night, evil, gothic, menace", "love": "romance, heart, affection, friendship",
             "chill": "calm, vibes, relaxed, unbothered", "city": "streets, urban, nightlife, worldwide", "humor": "sarcasm, jokes, internet slang, irony",
             "tech": "phones, screens, glitch, online, signal, error", "freedom": "flying, escape, wild, free", "time": "clocks, deadlines, temporary, waiting",
             "power": "strength, kings, crowns, lions, dominance", "pain": "sadness, heartbreak, struggle, tears", "nostalgia": "retro, the past, vintage, childhood"}


def key(text):
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", text.lower()).split())


def statements(niche):
    """{key: (text as set, lane)} for every statement of the niche's pools (word file + phrase file)."""
    import typeset
    out = {}
    for lane, items in typeset.pools(niche)["statement"].items():
        for ow, rows in items:
            text = " ".join([ow, *rows]).strip(); out[key(text)] = (text, lane)
    return out


def read_moods():
    try: return yaml.safe_load(MOODS_FILE.read_text()) or {}
    except FileNotFoundError: return {}


def write_moods(m):
    head = (f"# statement-moods-rev1 (written {datetime.now():%Y-%m-%d %H:%M} PST by agents/pairing.py tag). One statement per line, its moods after the colon.\n"
            f"# Edit freely: a line here is never re-tagged. Moods: {', '.join(MOODS)}.\n"
            "# A design pairs a statement with a kept picture (BENCH /pictures) that shares one of these moods.\n")
    body = "".join(f"{yaml.safe_dump({k: v}, default_flow_style=None, allow_unicode=True, width=1000)}" for k, v in sorted(m.items()))
    tmp = MOODS_FILE.with_suffix(".tmp"); tmp.write_text(head + body); tmp.replace(MOODS_FILE)


def moods_of(text):
    return [x for x in (read_moods().get(key(text)) or []) if x in MOODS]


def cmd_tag(a):
    import research_common as rc
    have = {} if a.redo else read_moods(); todo = {k: v for k, v in statements(a.niche).items() if k not in have}
    print(f"[{datetime.now():%Y-%m-%d %H:%M}] PAIRING tag: {len(todo)} statement(s) of {a.niche} without moods", flush=True)
    system = ("You tag streetwear shirt statements with moods, so a picture can be paired with each. Moods (use only these words): "
              + "; ".join(f"{m} = {h}" for m, h in MOOD_HELP.items())
              + ". Give each statement 1 to 3 moods, the strongest first, judged by what the words mean to a buyer. "
              'Answer JSON only: {"tags": [{"n": <number>, "moods": ["...", "..."]}]}')
    items = list(todo.items()); done = bad = 0
    for i in range(0, len(items), 20):
        chunk = items[i:i + 20]
        user = "\n".join(f"{n}. {text}  (lane: {lane})" for n, (_, (text, lane)) in enumerate(chunk, 1))
        ans = rc.llm_json(system, user)
        got = {t.get("n"): t.get("moods") for t in (ans.get("tags") or []) if isinstance(t, dict)}
        for n, (k, (text, lane)) in enumerate(chunk, 1):
            ms = [m for m in (got.get(n) or []) if m in MOODS][:3]
            if lane == "faith" and "faith" not in ms: ms = ["faith"] + ms[:2]      # the faith lane is faith, whatever else it is
            if ms: have[k] = ms; done += 1; print(f"  {text}: {', '.join(ms)}", flush=True)
            else: bad += 1; print(f"  {text}: no usable moods", flush=True)
    write_moods(have)
    print(f"done: {done} ready, {bad} failed -> {MOODS_FILE.relative_to(ROOT)}")


def pick(text, kept, used, rnd=None):
    """The kept picture for this statement: shares a mood (most shared first, then least used, then chance). None when nothing fits."""
    rnd = rnd or random.Random(); ms = set(moods_of(text))
    scored = [(len(ms & set(p["moods"])), -used.get(f"{p['art']}/{p['stem']}", 0), rnd.random(), p) for p in kept]
    scored = [x for x in scored if x[0] > 0]
    return max(scored, key=lambda x: x[:3])[3] if scored else None


def cmd_show(a):
    import picset
    kept = picset.kept_pictures(a.niche); m = read_moods()
    for k, (text, lane) in sorted(statements(a.niche).items()):
        ms = m.get(k) or []; fits = [p["what"] for p in kept if set(ms) & set(p["moods"])]
        print(f"  [{lane}] {text}: {', '.join(ms) or 'NO MOODS'}  -> {len(fits)} kept picture(s){': ' + '; '.join(fits[:4]) if fits else ''}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tag"); t.add_argument("--niche", default="streetwear"); t.add_argument("--redo", action="store_true")
    s = sub.add_parser("show"); s.add_argument("--niche", default="streetwear")
    a = ap.parse_args(); {"tag": cmd_tag, "show": cmd_show}[a.cmd](a)
