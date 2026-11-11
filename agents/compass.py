#!/usr/bin/env python3
"""
compass-rev1-2026-11-10.py
Elanel Agent Factory — COMPASS, the translator (research agent 1 of 3)
Created: 2026-11-10 PST (Hov: "build out the 3 agents"; Valentine's Day pilot). Design: out/research-agents-design-rev1-2026-11-09.md section 1.

Works out what this shop's buyers respond to and says it in a brief the other two agents follow; later it ranks MUSE's ideas.
Evidence, all local (no Etsy call, hard rule 10 and the API terms):
  - Hov's BENCH verdicts: the last verdict per design from out/design-decisions.jsonl (the log repeats autosaves; only the last counts),
    joined with queue/03-designs.json for typeset layout and theme; reject/fix reasons and notes in Hov's words.
  - What is live on Etsy: queue/07-published.json last known states, by niche.
  - The shop's own views and favorites, if herald.py stats wrote out/stats/weekly-*.json (config etsy_reads.own_shop_stats).
  - Hov's own phrase lists (seeds/phrases/*.txt above the mined line) as samples of his voice.
  Sales: none on record yet. Every brief says what its evidence is, so a reader knows it is taste, not sales.

  brief --niche N [--label "Valentine's Day"] [--dry-run]   research/briefs/<niche>-<date>.yaml: wanted, avoid, ask_almanac, tell_muse
  rank  --niche N [--dry-run]                                scores MUSE's pending proposals 0-100 with a one-line reason (queue/08)
  taste                                                      prints the evidence tables (read-only)
"""
import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime

import yaml

import research_common as R

ROOT = R.ROOT


# ---------------------------------------------------------------- evidence
def verdicts() -> dict:
    last = {}
    p = ROOT / "out" / "design-decisions.jsonl"
    for line in (p.read_text().splitlines() if p.exists() else []):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("variant_id"): last[r["variant_id"]] = r
    return last


def taste() -> dict:
    last = verdicts()
    d03 = json.loads((ROOT / "queue" / "03-designs.json").read_text())["designs"]
    meta = {v["variant_id"]: (g.get("niche"), v) for g in d03 for v in g.get("variants", []) if v.get("variant_id")}
    by_layout, by_theme, by_kind = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    reasons, notes = Counter(), []
    for vid, r in last.items():
        st = r.get("status")
        if st not in ("approved", "hov_rejected", "fix"): continue
        niche, v = meta.get(vid, (None, {}))
        ts = v.get("typeset") or {}
        kind = "typeset" if v.get("made_by") == "typeset" else "picture"
        by_kind[kind][st] += 1
        if ts.get("template"): by_layout[ts["template"]][st] += 1
        if ts.get("theme"): by_theme[ts["theme"]][st] += 1
        for x in r.get("reasons") or []: reasons[(st, x)] += 1
        if r.get("note") and not r["note"].startswith("Hov 20"): notes.append(r["note"])
    pub = json.loads((ROOT / "queue" / "07-published.json").read_text())["published"]
    p05 = {l.get("variant_id"): l for l in json.loads((ROOT / "queue" / "05-listings.json").read_text())["listings"] if l.get("variant_id")}
    live = Counter((p05.get(p.get("variant_id")) or {}).get("niche") for p in pub if p.get("etsy_state") == "active" and p.get("listing_id"))
    stats = sorted((ROOT / "out" / "stats").glob("weekly-*.json"))
    top = []
    if stats:
        rows = json.loads(stats[-1].read_text()).get("listings", [])
        import html
        top = [(html.unescape(r.get("title", ""))[:70], r.get("views", 0), r.get("num_favorers", r.get("favorites", 0))) for r in sorted(rows, key=lambda r: -(r.get("views") or 0))[:10]]
    voice = {}
    for f in sorted((ROOT / "seeds" / "phrases").glob("*-phrases.txt")):
        own = f.read_text().split("# --- mined")[0]
        voice[f.stem.replace("-phrases", "")] = [l.strip() for l in own.splitlines() if l.strip() and not l.startswith("#")][:12]
    return {"by_kind": by_kind, "by_layout": by_layout, "by_theme": by_theme, "reasons": reasons, "notes": notes[-40:], "live": live,
            "top_viewed": top, "stats_file": stats[-1].name if stats else None, "voice": voice, "judged": len(last)}


def rate(c: Counter) -> str:
    n = c["approved"] + c["hov_rejected"] + c["fix"]
    return f"{c['approved']} of {n} approved" if n else "none judged"


def evidence_lines(t: dict) -> list[str]:
    L = [f"{t['judged']} designs judged in BENCH; typeset {rate(t['by_kind']['typeset'])}, pictures {rate(t['by_kind']['picture'])}",
         "layouts: " + "; ".join(f"{k} {rate(v)}" for k, v in sorted(t["by_layout"].items(), key=lambda kv: -sum(kv[1].values()))),
         "themes: " + "; ".join(f"{k} {rate(v)}" for k, v in sorted(t["by_theme"].items(), key=lambda kv: -sum(kv[1].values()))[:14]),
         "reasons on rejects and fixes: " + ", ".join(f"{x} {n}" for x, n in sum((Counter({x: n}) for (st, x), n in t["reasons"].items() if st != "approved"), Counter()).most_common(14)),
         "reasons on approvals: " + ", ".join(f"{x} {n}" for (st, x), n in t["reasons"].most_common(30) if st == "approved")[:300],
         "live on Etsy by niche: " + ", ".join(f"{k} {n}" for k, n in t["live"].most_common() if k),
         "sales: none on record"]
    if t["top_viewed"]:
        L.append(f"most viewed listings ({t['stats_file']}): " + "; ".join(f"{a} ({b} views, {c} favorites)" for a, b, c in t["top_viewed"][:6]))
    return L


# ---------------------------------------------------------------- brief
SYSTEM_BRIEF = """You are COMPASS, the buyer translator for a small Etsy shop that sells digital shirt designs (SVG and PNG files that buyers print on
t-shirts and sweatshirts with DTF, sublimation or vinyl). The owner, Hov, judges every design. You turn the evidence you are given into a short
brief for two other agents: ALMANAC (a researcher that reads Wikipedia articles) and MUSE (an idea finder that writes sayings, small lines,
icon lists and themes for a typography design tool).
Rules: use only the evidence given; do not invent sales or statistics; say plainly when evidence is thin. The designs are words set in real
fonts plus simple icons or one illustration; main phrases are short (2 to 5 words, split in two parts of at most 12 and 16 characters).
Keep two things apart. The evidence is about HOW Hov judges design (craft, tone, what he rejects): turn it into wanted/avoid lines about
craft and attitude, never into a list of other niches' layouts or themes. WHAT the niche is about comes from the niche itself: its themes are
angles inside it (who is buying or wearing it, the mood, the occasion), named in the niche's own words; never reuse another niche's theme
names (a Christmas or western theme is not a Valentine's theme). ALMANAC's topics are concrete subjects that each have their own Wikipedia
article (a tradition, an object, a symbol, a sub-celebration, a decade's custom), never "X in film" or "X in pop culture".
Answer with JSON only."""


def cmd_brief(a):
    t = taste()
    ev = evidence_lines(t)
    label = a.label or a.niche.replace("-", " ").title()
    user = json.dumps({
        "niche": a.niche, "niche_label": label,
        "evidence": ev, "hov_notes_recent": t["notes"][-25:],
        "hov_voice_samples": {k: v for k, v in t["voice"].items() if v},
        "task": ("Write the brief for this niche. Return JSON with keys: "
                 "wanted (5-8 short lines: what designs for this niche should be, grounded in the evidence about Hov's taste), "
                 "avoid (4-8 short lines), "
                 "ask_almanac (10-14 Wikipedia article titles or search phrases ALMANAC should read for this niche: traditions, history by decade, "
                 "sayings, symbols, colors, sub-celebrations; plain topics, no brand or celebrity names), "
                 "tell_muse (object with themes: 4-6 theme names for this niche each 1-3 words, tone: one line, max_words: integer, "
                 "palette_notes: one line on colors), "
                 "evidence_note (one line on how strong the evidence is for THIS niche).")}, indent=1)
    if a.dry_run:
        print("\n".join(ev)); print(f"(dry run: would ask the model for the {label} brief)"); return
    out = R.llm_json(SYSTEM_BRIEF, user)
    brief = {"factory": R.FACTORY, "niche": a.niche, "label": label, "written": datetime.now().isoformat(timespec="minutes"),
             "evidence": ev, "evidence_note": out.get("evidence_note", ""), "wanted": out.get("wanted", []), "avoid": out.get("avoid", []),
             "ask_almanac": out.get("ask_almanac", []), "tell_muse": out.get("tell_muse", {})}
    R.BRIEFS.mkdir(parents=True, exist_ok=True)
    p = R.BRIEFS / f"{a.niche}-{datetime.now():%Y-%m-%d-%H%M}.yaml"
    p.write_text(f"# COMPASS brief for {label}, written {brief['written']} PST. Evidence: Hov's verdicts and the shop's own records; no sales yet.\n"
                 + yaml.safe_dump(brief, sort_keys=False, allow_unicode=True, width=140))
    print(f"brief -> {p}")
    for k in ("wanted", "avoid", "ask_almanac"): print(f"  {k}: {brief[k]}")
    print(f"  themes: {(brief['tell_muse'] or {}).get('themes')}")


# ---------------------------------------------------------------- rank
SYSTEM_RANK = """You are COMPASS, scoring ideas for an Etsy shop's typography shirt designs against a brief written from the owner's own verdicts.
Score each idea 0-100 for how likely the owner approves it AND a buyer would wear it: specific beats generic, a clear attitude or joke beats a
plain label, short and readable on a shirt, fits the niche and its theme. Penalize anything the brief says to avoid, cliches every shop has, and
lines that only make sense with context. Give one plain sentence of why. Answer with JSON only."""


def cmd_rank(a):
    from queuefile import update_json
    _, brief = R.latest_brief(a.niche)
    if not brief: raise SystemExit(f"no brief for {a.niche}: run compass.py brief --niche {a.niche} first")
    data = json.loads(R.PROPOSALS.read_text()) if R.PROPOSALS.exists() else {"proposals": []}
    todo = [p for p in data["proposals"] if p.get("niche") == a.niche and p.get("status") == "pending" and p.get("score") is None
            and p.get("kind") not in ("tag", "theme")]                       # tags and theme names are not shirt designs; Hov reads them plainly
    print(f"COMPASS rank: {len(todo)} pending idea(s) for {a.niche}")
    if a.dry_run or not todo: return
    lib = {f["id"]: f for f in R.read_library(a.niche)}
    scores = {}
    for i in range(0, len(todo), 25):
        chunk = todo[i:i + 25]
        items = [{"id": p["id"], "kind": p["kind"], "theme": p.get("theme"), "text": p["text"],
                  "evidence": [lib[f]["summary"] for f in p.get("findings", []) if f in lib][:2]} for p in chunk]
        out = R.llm_json(SYSTEM_RANK, json.dumps({"brief": {k: brief.get(k) for k in ("label", "wanted", "avoid", "tell_muse")}, "ideas": items,
                                                  "task": "Return JSON {\"scores\": [{\"id\": ..., \"score\": 0-100, \"why\": \"...\"}]} for every idea."}, indent=1))
        for s in out.get("scores", []):
            if s.get("id") in {p["id"] for p in chunk}: scores[s["id"]] = (max(0, min(100, int(s.get("score", 0)))), str(s.get("why", ""))[:200])
    def apply(d):
        for p in d.get("proposals", []):
            if p["id"] in scores and p.get("status") == "pending":
                p["score"], p["score_why"] = scores[p["id"]]; p["scored_at"] = datetime.now().isoformat(timespec="seconds")
        return d
    update_json(R.PROPOSALS, {"proposals": []}, apply)
    print(f"done: {len(scores)} scored, {len(todo) - len(scores)} failed (no score from the model)")


def cmd_taste(a):
    print("\n".join(evidence_lines(taste())))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="COMPASS, the buyer translator")
    s = ap.add_subparsers(dest="cmd", required=True)
    b = s.add_parser("brief"); b.add_argument("--niche", required=True); b.add_argument("--label"); b.add_argument("--dry-run", action="store_true")
    r = s.add_parser("rank"); r.add_argument("--niche", required=True); r.add_argument("--dry-run", action="store_true")
    s.add_parser("taste")
    a = ap.parse_args(); {"brief": cmd_brief, "rank": cmd_rank, "taste": cmd_taste}[a.cmd](a)
