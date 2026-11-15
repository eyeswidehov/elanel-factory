#!/usr/bin/env python3
"""
almanac-rev1-2026-11-10.py
Elanel Agent Factory — ALMANAC, the researcher (research agent 2 of 3)
Created: 2026-11-10 PST (Hov: "build out the 3 agents"; Valentine's Day pilot). Design: out/research-agents-design-rev1-2026-11-09.md section 2.

Collects pop-culture facts for a niche, aimed by COMPASS's brief, into research/library/<niche>.jsonl, one finding per line, every finding
with its source, license and date. Sources in this version (the design's "yes, first version" list):
  - English Wikipedia: MediaWiki Action API (list=search to find articles, prop=extracts&explaintext for the text, prop=info for the
    permanent link). The text license is read from the site itself (meta=siteinfo, rightsinfo), not assumed.
  - Wikimedia pageviews (REST API metrics/pageviews/per-article): daily views per article give two signals, `season_lift` (views per day in
    the 30 days before the niche's peak date, divided by the year's average) and `yoy` (that window this year against last year).
  - research/inbox/*.txt|*.md: Hov's own finds, one per line, kept as kind hov_note with no model in between.
  Not in this version: Google Books Ngram, GDELT (design list, later), anything the design marks "don't automate", and Etsy (never).
How it avoids making things up: code fetches; the text model only lifts findings out of the fetched text; a finding is kept only if its
`evidence_text` appears in that text (case, quotes and spacing ignored) and is at least 25 characters. No source, no finding.

  - Discovery (rev1): the articles the niche's core article links to, kept when their views peak before the niche's day (pageviews), so the
    topics come from what the public looks up, not from the model's guess. The brief's topics follow.
  run --niche N [--topics "a; b"] [--max-articles 20] [--chunks 2] [--peak MM-DD] [--no-discover] [--discover-top 12] [--dry-run]
  show --niche N                 counts and a sample of the library
"""
import argparse
import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import research_common as R

WIKI = "https://en.wikipedia.org/w/api.php"
PAGEVIEWS = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia.org/all-access/user/{}/daily/{}/{}"
CHUNK = 7000
PEAKS = {"valentines": "02-14", "christmas": "12-25", "halloween": "10-31", "mothers-day": "05-09", "fathers-day": "06-20", "st-patricks": "03-17"}

SYSTEM = """You are ALMANAC, a careful researcher. You read one passage of a Wikipedia article and lift out facts that would help design
shirt graphics for a niche: sayings and phrases people really use, symbols and imagery, colors, traditions, sub-celebrations, how the
celebration looked in particular decades, and products tied to it. Rules: use only the passage; copy evidence_text EXACTLY, word for word,
as one sentence or clause from the passage (25 to 300 characters); write summary in your own plain words; skip anything about named
living people, brands or trademarks; if the passage has nothing useful, return an empty list. Answer with JSON only."""


def wiki_license() -> str:
    d = R.fetch_json(WIKI, {"action": "query", "meta": "siteinfo", "siprop": "rightsinfo", "format": "json"}, ttl_days=90)
    ri = (d.get("query") or {}).get("rightsinfo") or {}
    return f"{ri.get('text', '?')} ({ri.get('url', '?')})"


def search(topic: str, n: int = 2) -> list[str]:
    d = R.fetch_json(WIKI, {"action": "query", "list": "search", "srsearch": topic, "srlimit": n, "format": "json"})
    return [h["title"] for h in (d.get("query") or {}).get("search", [])]


def article(title: str) -> tuple[str, str, str]:
    d = R.fetch_json(WIKI, {"action": "query", "prop": "extracts|info", "explaintext": 1, "inprop": "url", "redirects": 1, "titles": title, "format": "json"})
    page = next(iter(((d.get("query") or {}).get("pages") or {}).values()), {})
    rev = page.get("lastrevid")
    url = f"https://en.wikipedia.org/w/index.php?title={quote(page.get('title', title).replace(' ', '_'))}&oldid={rev}" if rev else page.get("fullurl", "")
    return page.get("title", title), page.get("extract") or "", url


def pageview_signal(title: str, peak: str) -> dict:
    today = date.today(); mm, dd = map(int, peak.split("-"))
    p_this = date(today.year, mm, dd) if date(today.year, mm, dd) < today else date(today.year - 1, mm, dd)
    p_last = date(p_this.year - 1, mm, dd)
    start, end = p_last - timedelta(days=200), today - timedelta(days=2)
    d = R.fetch_json(PAGEVIEWS.format(quote(title.replace(" ", "_"), safe=""), f"{start:%Y%m%d}00", f"{end:%Y%m%d}00"), ttl_days=7)
    views = {datetime.strptime(i["timestamp"][:8], "%Y%m%d").date(): i["views"] for i in d.get("items", [])}
    if not views: return {}
    win = lambda p: [views.get(p - timedelta(days=k), 0) for k in range(1, 31)]
    year = [v for k, v in views.items() if p_this - timedelta(days=365) < k <= p_this]
    avg_year = sum(year) / max(1, len(year)); w_this, w_last = sum(win(p_this)) / 30, sum(win(p_last)) / 30
    return {"peak": f"{p_this}", "views_per_day_before_peak": round(w_this), "views_per_day_year": round(avg_year),
            "season_lift": round(w_this / avg_year, 2) if avg_year else None, "yoy": round(w_this / w_last, 2) if w_last else None}


CORE = {"valentines": "Valentine's Day", "christmas": "Christmas", "halloween": "Halloween"}
CORE_WORDS = {"valentines": ["valentine", "galentine", "cupid"], "christmas": ["christmas", "yule"], "halloween": ["halloween"]}


def discover(niche: str, peak: str, top: int, min_lift: float = 1.8, min_views: int = 100) -> list[tuple[str, dict]]:
    """Topics people look up before the niche's day: every article the core article links to, kept when its views in the 30 days before
    the peak are at least `min_lift` times its yearly average and at least `min_views` a day. Ranked by lift x log(views)."""
    import math
    core = CORE.get(niche)
    if not core or not peak: return []
    links, cont = [], {}
    while True:
        d = R.fetch_json(WIKI, {"action": "query", "prop": "links", "titles": core, "plnamespace": 0, "pllimit": "max", "redirects": 1, "format": "json", **cont})
        for pg in ((d.get("query") or {}).get("pages") or {}).values():
            links += [l["title"] for l in pg.get("links", [])]
        if not d.get("continue"): break
        cont = {k: v for k, v in d["continue"].items()}
    print(f"  discovering: {len(links)} articles linked from {core}; reading their pageviews (cached after the first run)", flush=True)
    keep = []
    for i, t in enumerate(links):
        try:
            s = pageview_signal(t, peak)
        except Exception:
            continue
        if s and (s.get("season_lift") or 0) >= min_lift and s.get("views_per_day_before_peak", 0) >= min_views:
            keep.append((t, s))
    # relevance: a peak in the same weeks is not enough (Groundhog Day, Chinese New Year peak then too); the candidate's own opening
    # paragraph must name the niche (CORE_WORDS), read in batches of 20 (prop=extracts with exintro allows exlimit 20)
    words = CORE_WORDS.get(niche, [core.split("'")[0].lower()])
    intro = {}
    for i in range(0, len(keep), 20):
        names = [t for t, _ in keep[i:i + 20]]
        d = R.fetch_json(WIKI, {"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "exlimit": 20, "redirects": 1,
                                "titles": "|".join(names), "format": "json"})
        q = d.get("query") or {}; back = {r["to"]: r["from"] for r in q.get("redirects", []) + q.get("normalized", [])}
        for pg in (q.get("pages") or {}).values():
            intro[back.get(pg.get("title"), pg.get("title"))] = (pg.get("extract") or "").lower()
    before = len(keep)
    keep = [(t, s) for t, s in keep if any(w in intro.get(t, "") for w in words)]
    print(f"  {before} peak before the day; {len(keep)} also name it in their opening paragraph", flush=True)
    keep.sort(key=lambda ts: -(ts[1]["season_lift"] * math.log10(max(10, ts[1]["views_per_day_before_peak"]))))
    return [(core, pageview_signal(core, peak))] + keep[:top]


def chunks(text: str, k: int) -> list[str]:
    paras, out, cur = [p for p in text.split("\n") if p.strip()], [], ""
    for p in paras:
        if p.startswith("=="): continue
        if len(cur) + len(p) > CHUNK and cur:
            out.append(cur); cur = ""
            if len(out) >= k: break
        cur += p + "\n"
    if cur and len(out) < k: out.append(cur)
    return out


def finding_id(source: str, evidence: str) -> str:
    return hashlib.sha1((source + "|" + R.norm(evidence)).encode()).hexdigest()[:12]


def inbox_findings(niche: str) -> list[dict]:
    out = []
    for f in sorted(R.INBOX.glob(f"{niche}-*.txt")) + sorted(R.INBOX.glob(f"{niche}-*.md")):   # rev2 2026-11-12: only this niche's files (it read every niche's)
        for line in f.read_text().splitlines():
            line = line.strip(" -*\t")
            if not line or line.startswith("#"): continue
            out.append({"id": finding_id(f"inbox:{f.name}", line), "kind": "hov_note", "subject": line[:60], "summary": line, "evidence_text": line,
                        "source": f"inbox:{f.name}", "title": f.name, "license": "Hov's own note", "fetched": R.today(), "niches": [niche], "signal": {}})
    return out


def cmd_run(a):
    _, brief = R.latest_brief(a.niche)
    topics = [t.strip() for t in (a.topics.split(";") if a.topics else brief.get("ask_almanac") or []) if t.strip()]
    if not topics: raise SystemExit(f"no topics: run compass.py brief --niche {a.niche}, or pass --topics \"a; b\"")
    peak = a.peak or PEAKS.get(a.niche, "")
    have = {f["id"] for f in R.read_library(a.niche)}
    titles = []
    if getattr(a, "inbox_only", False):                                        # only Hov's inbox (and Claude's hand reads filed there)
        new = [f for f in inbox_findings(a.niche) if f["id"] not in have]
        if not a.dry_run:
            R.LIBRARY.mkdir(parents=True, exist_ok=True)
            with (R.LIBRARY / f"{a.niche}.jsonl").open("a") as fh:
                for f in new: fh.write(json.dumps(f, ensure_ascii=False) + "\n")
        print(f"done: {len(new)} new finding(s) from the inbox{' (dry run)' if a.dry_run else ''} -> research/library/{a.niche}.jsonl"); return
    if not a.no_discover:                                                      # articles the public looks up before the day come first
        found = discover(a.niche, peak, a.discover_top)
        for t, s in found: print(f"    found: {t}  lift {s.get('season_lift')}  {s.get('views_per_day_before_peak')}/day")
        titles += [t for t, _ in found]
    for t in topics:
        for ti in search(t, 1):                                                # the best match only: a second one was mostly noise
            if ti not in titles: titles.append(ti)
    from warden import BLOCKLIST, check_text, load_blocklist
    entries, bad_words = load_blocklist(BLOCKLIST), [w.lower() for w in R.cfg().get("exclude_title_words", [])]
    skipped = [t for t in titles if any(w in t.lower() for w in bad_words) or check_text(t, entries)]
    if skipped: print(f"  skipped (config research.exclude_title_words or WARDEN): {skipped}")
    titles = [t for t in titles if t not in skipped][: a.max_articles]
    print(f"ALMANAC {a.niche}: {len(topics)} brief topic(s) + discovery -> {len(titles)} article(s): {titles}")
    if a.dry_run: return
    lic = wiki_license(); new, dropped, kept_inbox = [], 0, 0
    for ti in titles:
        title, text, url = article(ti)
        if not text: print(f"  {ti}: no text"); continue
        sig = pageview_signal(title, peak) if peak else {}
        print(f"  {title}: {len(text)} chars, signal {sig}", flush=True)
        for ch in chunks(text, a.chunks):
            try:
                out = R.llm_json(SYSTEM, json.dumps({"niche": brief.get("label") or a.niche, "article": title, "passage": ch,
                                                     "task": "Return JSON {\"findings\": [{\"kind\": \"saying|imagery|color|tradition|era|event|product|aesthetic\", "
                                                             "\"subject\": \"2-6 words\", \"summary\": \"one sentence\", \"evidence_text\": \"exact copy\", "
                                                             "\"decades\": [\"1950s\"], \"use_for\": [\"main|support|icon|hero|theme|palette\"]}]} - at most 8."}))
            except RuntimeError as e:
                print(f"    model failed on a passage: {e}"); continue
            hay = R.norm(ch)
            for f in out.get("findings", []):
                ev = str(f.get("evidence_text", ""))
                if len(ev) < 25 or R.norm(ev) not in hay:
                    dropped += 1; continue
                fid = finding_id(url, ev)
                if fid in have: continue
                have.add(fid)
                new.append({"id": fid, "kind": f.get("kind"), "subject": str(f.get("subject", ""))[:80], "summary": str(f.get("summary", ""))[:300],
                            "evidence_text": ev, "decades": f.get("decades") or [], "use_for": f.get("use_for") or [], "source": url, "title": title,
                            "license": lic, "fetched": R.today(), "niches": [a.niche], "signal": sig})
    for f in inbox_findings(a.niche):
        if f["id"] not in have: new.append(f); have.add(f["id"]); kept_inbox += 1
    R.LIBRARY.mkdir(parents=True, exist_ok=True)
    with (R.LIBRARY / f"{a.niche}.jsonl").open("a") as fh:
        for f in new: fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    print(f"done: {len(new)} new finding(s) ({kept_inbox} from the inbox), {dropped} dropped (evidence not found in the source) -> research/library/{a.niche}.jsonl")


def cmd_show(a):
    lib = R.read_library(a.niche)
    from collections import Counter
    print(f"{len(lib)} findings; by kind {dict(Counter(f['kind'] for f in lib))}; sources {len({f['source'] for f in lib})}")
    for f in lib[:12]: print(f"  [{f['kind']}] {f['subject']}: {f['summary'][:110]}  ({f['title']})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="ALMANAC, the researcher")
    s = ap.add_subparsers(dest="cmd", required=True)
    r = s.add_parser("run"); r.add_argument("--niche", required=True); r.add_argument("--topics"); r.add_argument("--max-articles", type=int, default=20)
    r.add_argument("--chunks", type=int, default=2); r.add_argument("--peak"); r.add_argument("--dry-run", action="store_true")
    r.add_argument("--no-discover", action="store_true"); r.add_argument("--discover-top", type=int, default=12)
    r.add_argument("--inbox-only", action="store_true", help="add research/inbox/ finds only; no fetching, no model")
    sh = s.add_parser("show"); sh.add_argument("--niche", required=True)
    a = ap.parse_args(); {"run": cmd_run, "show": cmd_show}[a.cmd](a)
