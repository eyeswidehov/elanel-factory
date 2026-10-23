#!/usr/bin/env python3
"""
scribe-rev3-2026-10-22.py
Elanel Agent Factory — SCRIBE (Agent 5: listing copy)
Created: 2026-10-22 02:25 PDT  (rev1)
rev3: 2026-10-22 23:40 PDT — --reasoning N now sends the fields llama.cpp actually reads
  (chat_template_kwargs.enable_thinking + reasoning_budget_tokens); rev2 sent an ignored field name.
rev2: 2026-10-22 15:10 PDT — WARDEN integration:
  * tags that match prompts/blocklist.txt are stripped before the prompt is built
  * the finished listing (title, tags, description, materials) is re-checked; a blocklist
    phrase that was NOT already in the approved keyword parks the listing as needs_copy.
    (A phrase that is in the keyword itself was on the BENCH card when Hov approved it,
    so it is allowed through — WARDEN flags, Hov decides, SCRIBE never overrules him.)

Turns an approved concept into a validated Etsy listing: title, 13 tags,
description, materials, disclosure. Talks to llama-server (OpenAI-compatible)
at LLM_BASE_URL. Reasoning off (server default) — this is formatting work.

rev1 reads from queue/01-concepts.json (SCOUT output, status approved|hov_star)
because FORGE/LENS don't exist yet. When they do, the input moves to
queue/04-approved.json and the design's image description joins the prompt.

Usage (from ~/elanel-factory, venv active):
  python3 agents/scribe.py                 # all approved/starred concepts not yet written
  python3 agents/scribe.py --limit 3       # first 3 only (the gate test)
  python3 agents/scribe.py --redo          # rewrite even if already in 05-listings.json
  python3 agents/scribe.py --reasoning 500 # test: thinking on with a 500-token budget

Reads:  queue/01-concepts.json, prompts/scribe.md (system prompt), niches/<slug>/config.yaml (optional voice)
Writes: queue/05-listings.json (appends/replaces by concept_id), out/scribe-<date>.log
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from warden import BLOCKLIST, check_text, load_blocklist   # agents/warden.py

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
PROMPTS = ROOT / "prompts"
NICHES = ROOT / "niches"

# ---------------------------------------------------------------- env
def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

load_env()
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:8080/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.6-35b-a3b")

# ---------------------------------------------------------------- Etsy hard limits (API-enforced)
TITLE_MAX = 140
TAG_MAX_LEN = 20
TAG_COUNT = 13
DESC_MAX = 10000
MATERIALS_MAX = 13

DISCLOSURE = "Designed by Elanel Make & Motion. Created with the assistance of AI tools and finished by hand."


class Listing(BaseModel):
    title: str = Field(min_length=10, max_length=TITLE_MAX)
    tags: list[str] = Field(min_length=TAG_COUNT, max_length=TAG_COUNT)
    description: str = Field(min_length=120, max_length=DESC_MAX)
    materials: list[str] = Field(min_length=1, max_length=MATERIALS_MAX)
    who_made: str = "i_did"
    when_made: str = "2020_2026"
    is_supply: bool = False

    @field_validator("title")
    @classmethod
    def title_rules(cls, v):
        v = " ".join(v.split())
        if v.isupper():
            raise ValueError("title is ALL CAPS")
        if v.count("|") > 4:
            raise ValueError("too many pipe separators")
        return v

    @field_validator("tags")
    @classmethod
    def tag_rules(cls, v):
        clean = []
        for t in v:
            t = " ".join(t.lower().split())
            if not t or len(t) > TAG_MAX_LEN:
                raise ValueError(f"tag '{t}' empty or over {TAG_MAX_LEN} chars")
            if not re.fullmatch(r"[a-z0-9 \-&']+", t):
                raise ValueError(f"tag '{t}' has disallowed characters")
            clean.append(t)
        if len(set(clean)) != len(clean):
            raise ValueError("duplicate tags")
        return clean

    @field_validator("description")
    @classmethod
    def desc_rules(cls, v):
        v = v.strip()
        if "AI" not in v and "ai tools" not in v.lower():
            v = v + "\n\n" + DISCLOSURE
        return v


# ---------------------------------------------------------------- prompt
DEFAULT_SYSTEM = """You write Etsy listings for a custom print shop. Output ONLY a JSON object, no prose, no markdown fences.

Fields and hard rules:
- "title": under 140 characters. Front-load the two strongest search phrases. Pipe-separated phrases are fine (max 4 pipes). Never ALL CAPS. No emoji.
- "tags": exactly 13 strings, each 20 characters or fewer, lowercase, multi-word phrases preferred, no duplicates, do not repeat the title word-for-word, no hashtags.
- "description": 120 to 900 words. First 160 characters must say what it is and what the buyer gets (that is the search snippet). Then: what's included (file formats, sizes, resolution), how to use it, usage rights (personal and small-business commercial use; no reselling the files themselves), then one line disclosing that AI tools assisted the design. Plain language, short paragraphs, no emoji walls, no "Welcome to my shop".
- "materials": 1 to 13 short strings (e.g. "digital file", "png", "svg").
- "is_supply": true if this is sold to other makers/decorators as a supply (transfer packs, cut files for resale use), false if it is a finished design for an end customer.

Write in a confident, plain voice. Specific beats generic. Never invent file counts or sizes that were not given; if unknown, describe the format class only."""


def load_system_prompt(niche: str) -> str:
    p = PROMPTS / "scribe.md"
    base = p.read_text() if p.exists() else DEFAULT_SYSTEM
    voice = ""
    cfg = NICHES / niche / "config.yaml"
    if cfg.exists():
        txt = cfg.read_text()
        m = re.search(r"voice:\s*\|?\s*\n((?:[ \t]+.*\n?)+)", txt)
        if m:
            voice = "\n\nVoice notes for this niche:\n" + m.group(1)
    return base + voice


def split_tags(c: dict, entries) -> tuple[list[str], list[str]]:
    """Return (clean_tags, stripped_tags). A tag is stripped if it matches the blocklist."""
    clean, stripped = [], []
    for t in c.get("tag_bank") or []:
        (stripped if check_text(t, entries) else clean).append(t)
    return clean, stripped


def allowed_phrases(c: dict, entries) -> set[str]:
    """Blocklist phrases present in the approved keyword itself — Hov saw these on the card."""
    return {h["phrase"] for h in check_text(c.get("keyword", ""), entries)}


def recheck_listing(L: "Listing", allowed: set[str], entries) -> list[str]:
    """Blocklist phrases in the finished listing that were not in the approved keyword."""
    bad = []
    for where, text in [("title", L.title), ("description", L.description)] + \
                       [("tag", t) for t in L.tags] + [("materials", m) for m in L.materials]:
        for h in check_text(text, entries):
            if h["phrase"] not in allowed:
                bad.append(f"'{h['phrase']}' ({h['reason']}) in {where}: {text[:60]}")
    return bad


def build_user_prompt(c: dict, clean_tags: list[str]) -> str:
    digital = c.get("digital", True)
    return json.dumps({
        "keyword": c["keyword"],
        "product_type": "digital download" if digital else "physical printed product",
        "price_target_usd": c.get("price_target"),
        "search_tags_buyers_use": clean_tags[:15],
        "niche": c.get("niche", "default"),
        "opportunity_score": c.get("opportunity"),
    }, indent=2)


# ---------------------------------------------------------------- llm
def call_llm(system: str, user: str, reasoning_budget: int | None, log) -> str:
    body = {
        "model": LLM_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": 2000,
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
    }
    if reasoning_budget is not None:
        # llama.cpp per-request thinking (verified 2026-10-22): enable_thinking kwarg + reasoning_budget_tokens
        body["chat_template_kwargs"] = {"enable_thinking": True}
        body["reasoning_budget_tokens"] = reasoning_budget
    t0 = time.time()
    with httpx.Client(timeout=180) as s:
        r = s.post(f"{LLM_BASE_URL}/chat/completions", json=body)
    r.raise_for_status()
    data = r.json()
    msg = data["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    usage = data.get("usage", {})
    log(f"    llm {time.time()-t0:.1f}s  tokens out={usage.get('completion_tokens')}  reasoning_chars={len(msg.get('reasoning_content') or '')}  finish={data['choices'][0].get('finish_reason')}")
    return content


def extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise
        return json.loads(m.group(0))


def write_listing(c: dict, reasoning_budget, log, entries) -> tuple[Listing | None, str, list[str]]:
    system = load_system_prompt(c.get("niche", "default"))
    clean_tags, stripped = split_tags(c, entries)
    if stripped:
        log(f"    WARDEN stripped {len(stripped)} tag(s) before prompt: " + ", ".join(stripped))
    allowed = allowed_phrases(c, entries)
    if allowed:
        log(f"    keyword itself matches blocklist ({', '.join(sorted(allowed))}) — approved on card, allowed through")
    user = build_user_prompt(c, clean_tags)
    last_err = ""
    for attempt in (1, 2):
        raw = call_llm(system, user if attempt == 1 else user + f"\n\nYour previous output failed validation: {last_err}\nFix it and return the corrected JSON only.", reasoning_budget, log)
        try:
            obj = extract_json(raw)
            L = Listing(**obj)
        except (ValidationError, json.JSONDecodeError, TypeError) as e:
            last_err = str(e)[:600]
            log(f"    attempt {attempt} failed: {last_err.splitlines()[0]}")
            continue
        bad = recheck_listing(L, allowed, entries)
        if bad:
            last_err = "blocklist phrase in output: " + "; ".join(bad)
            log(f"    attempt {attempt} WARDEN recheck failed: {last_err[:200]}")
            continue
        return L, "", stripped
    return None, last_err, stripped


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--reasoning", type=int, default=None, help="thinking budget in tokens (default: server setting, off)")
    ap.add_argument("--statuses", default="approved,hov_star")
    args = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    entries = load_blocklist(BLOCKLIST)
    logf = open(OUT / f"scribe-{datetime.now():%Y-%m-%d}.log", "a")
    def log(s):
        print(s); logf.write(s + "\n"); logf.flush()

    try:
        httpx.get(f"{LLM_BASE_URL}/models", timeout=5).raise_for_status()
    except Exception as e:
        sys.exit(f"llama-server not reachable at {LLM_BASE_URL}: {e}")

    concepts = json.loads((QUEUE / "01-concepts.json").read_text())["queue"]
    want = set(args.statuses.split(","))
    todo = [c for c in concepts if c.get("status") in want]

    lpath = QUEUE / "05-listings.json"
    existing = json.loads(lpath.read_text()) if lpath.exists() else {"generated": None, "listings": []}
    done_ids = {l["concept_id"] for l in existing["listings"]}
    if not args.redo:
        todo = [c for c in todo if c["concept_id"] not in done_ids]
    if args.limit:
        todo = todo[: args.limit]

    log(f"[{datetime.now():%Y-%m-%d %H:%M}] SCRIBE: {len(todo)} concept(s) to write  model={LLM_MODEL}  reasoning={'server default' if args.reasoning is None else args.reasoning}  blocklist={len(entries)} entries")
    if not todo:
        log("nothing to do (approve or star concepts in BENCH first, or use --redo)")
        return

    ok = fail = 0
    for c in todo:
        log(f"  {c['concept_id']}  {c['keyword']}")
        listing, err, stripped = write_listing(c, args.reasoning, log, entries)
        rec = {"concept_id": c["concept_id"], "keyword": c["keyword"], "niche": c.get("niche", "default"),
               "written_at": datetime.now().isoformat(timespec="seconds"), "warden_stripped_tags": stripped}
        if listing:
            rec.update(listing.model_dump()); rec["status"] = "ready"
            log(f"    OK  title({len(listing.title)}): {listing.title}")
            ok += 1
        else:
            rec.update({"status": "needs_copy", "error": err}); fail += 1
            log(f"    PARKED needs_copy")
        existing["listings"] = [l for l in existing["listings"] if l["concept_id"] != c["concept_id"]] + [rec]
        existing["generated"] = datetime.now().isoformat(timespec="minutes")
        lpath.write_text(json.dumps(existing, indent=2))

    log(f"done: {ok} ready, {fail} parked -> {lpath}")


if __name__ == "__main__":
    main()
