#!/usr/bin/env python3
"""
research_common-rev1-2026-11-10.py
Elanel Agent Factory — shared helpers for the three research agents (ALMANAC, COMPASS, MUSE).
Created: 2026-11-10 PST (Hov: "from there i want to build out the 3 agents"; Valentine's Day pilot). Design: out/research-agents-design-rev1-2026-11-09.md.

- Paths: research/library/<niche>.jsonl (ALMANAC's findings), research/briefs/<niche>-<date>.yaml (COMPASS), research/inbox/ (Hov's hand finds),
  research/cache/ (fetched pages, not in git), queue/08-proposals.json (MUSE; written through queuefile.update_json).
- Fetching: one client for every outside source. Wikimedia requires a descriptive User-Agent with contact information
  (foundation.wikimedia.org Policy:Wikimedia Foundation User-Agent Policy, read 2026-11-10); the contact is config research.contact
  (the shop's public page, not an email). A pause between requests (config research.pause_seconds) and a disk cache, so a re-run
  costs the sources nothing. Etsy is never fetched here (hard rule 10, API terms): the host list refuses etsy.com.
- The text model: FORGE's llama-server client (agents/forge.py call_llm / extract_json). It never browses; code fetches, the model reads.
"""
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
RESEARCH = ROOT / "research"
LIBRARY, BRIEFS, INBOX, CACHE = RESEARCH / "library", RESEARCH / "briefs", RESEARCH / "inbox", RESEARCH / "cache"
QUEUE = ROOT / "queue"
PROPOSALS = QUEUE / "08-proposals.json"
FACTORY = "elanel-etsy"
NEVER_HOSTS = ("etsy.com", "etsystatic.com")          # hard rule 10: Etsy only through HERALD's API, never from research


def cfg() -> dict:
    c = (yaml.safe_load((ROOT / "config" / "factory.yaml").read_text()) or {}).get("research") or {}
    c.setdefault("contact", "https://www.etsy.com/shop/EwDsgnCo"); c.setdefault("pause_seconds", 1.0)
    return c


def user_agent() -> str:
    return f"ElanelResearchBot/1.0 ({cfg()['contact']}) httpx/{httpx.__version__}"


_last = [0.0]


def fetch_json(url: str, params: dict | None = None, ttl_days: float = 30) -> dict:
    """GET a JSON document politely: cache first, one request at a time with a pause, identifying User-Agent."""
    host = urlparse(url).hostname or ""
    if any(host == h or host.endswith("." + h) for h in NEVER_HOSTS):
        raise RuntimeError(f"refused: {host} is never fetched by the research agents (hard rule 10)")
    key = hashlib.sha1((url + "?" + json.dumps(params or {}, sort_keys=True)).encode()).hexdigest()
    CACHE.mkdir(parents=True, exist_ok=True); cp = CACHE / f"{key}.json"
    if cp.exists() and (time.time() - cp.stat().st_mtime) < ttl_days * 86400:
        return json.loads(cp.read_text())
    wait = cfg()["pause_seconds"] - (time.time() - _last[0])
    if wait > 0: time.sleep(wait)
    r = httpx.get(url, params=params, headers={"User-Agent": user_agent(), "Accept": "application/json"}, timeout=30, follow_redirects=True)
    _last[0] = time.time()
    if r.status_code == 404:
        data = {"_status": 404}
    else:
        r.raise_for_status(); data = r.json()
    tmp = cp.with_suffix(".tmp"); tmp.write_text(json.dumps(data)); tmp.replace(cp)
    return data


def norm(s: str) -> str:
    """For the evidence check: case, quotes, dashes and whitespace don't count."""
    s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", s).strip()


def llm_json(system: str, user: str, log=print, retries: int = 2):
    """One JSON answer from the local text model; a malformed answer is retried, then raises."""
    import forge
    if not forge.llama_up():
        sys.exit(f"llama-server not reachable at {forge.LLM_BASE_URL}. Start it: systemctl --user start llama-server")
    last = None
    for _ in range(retries + 1):
        try:
            return forge.extract_json(forge.call_llm(system, user, None, log))
        except (json.JSONDecodeError, ValueError) as e:
            last = e; log(f"    model answer was not JSON ({e}); asking again")
    raise RuntimeError(f"no usable JSON from the model: {last}")


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def latest_brief(niche: str) -> tuple[Path | None, dict]:
    fs = sorted(BRIEFS.glob(f"{niche}-*.yaml"))
    return (fs[-1], yaml.safe_load(fs[-1].read_text())) if fs else (None, {})


def read_library(niche: str) -> list[dict]:
    p = LIBRARY / f"{niche}.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
