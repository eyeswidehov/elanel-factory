#!/usr/bin/env python3
"""
scribe-rev7-2026-11-03.py
Elanel Agent Factory — SCRIBE (Agent 5: listing copy)
Created: 2026-10-22 02:25 PDT  (rev1)
rev7 2026-11-03 PST — the listing says only what the buyer gets. The model writes the opening; files, sizes (measured), delivery,
  usage and the AI line are a fixed block. bundle/pack/set/collection, zip and vector are removed or refused. The brief tells the
  model what the artwork shows, and at most 8 tags may be copied from SCOUT's bank. Tags and materials keep to Etsy's characters.
  Pack pieces are held until STUDIO assembles packs (ledger 7).
rev6 2026-10-24 01:50 PDT — rev5 still parked 4 of 6 because the concept keyword itself says "svg bundle".
  The keyword is now rewritten for the prompt with the missing format swapped for the one in the folder
  ("western boutique png bundle"), and a deterministic cleanup strips stray cut-file phrases from title,
  description and materials before validation. The model is asked again only if something survives that.
rev5 2026-10-24 01:25 PDT — rev4 parked 5 of 6: the prompt said "never say svg" while feeding the model ten buyer
  tags that said svg/cricut. Now: format words for formats not in the folder are removed from the tags BEFORE the
  prompt; after the model answers, violating tags are dropped and backfilled deterministically; only a title or
  description that still names a missing format goes back to the model (3 attempts), then parks.
rev4 2026-10-24 01:00 PDT — ONE LISTING PER APPROVED DESIGN. Input is now queue/03-designs.json (variants with
  status approved AND files from STUDIO) joined to the concept. The copy may only name the formats actually in
  the folder: a PNG-only design is never titled or tagged "svg" (validated, whole-word). Listings are keyed by
  variant_id. Old per-concept records in 05-listings.json are kept but ignored by HERALD rev2.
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
from PIL import Image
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

DISCLOSURE = "Designed by Elanel Make & Motion with the assistance of AI tools."
USAGE = "Personal and small-business commercial use. No reselling the files themselves."
FILE_MAX = 20 * 1024 * 1024     # HERALD skips anything larger (Etsy's limit), so the copy must not count it
PRINT_DPI = 300
MAX_COPIED_TAGS = 8             # the prompt says 6; past 8 the model is asked again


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
        if any(v.count(ch) > 1 for ch in "%:&+"):               # rev7: Etsy allows each of these once in a title
            raise ValueError("a title may use each of % : & + only once")
        return v

    @field_validator("tags")
    @classmethod
    def tag_rules(cls, v):
        clean = []
        for t in v:
            t = " ".join(t.lower().split())
            if not t or len(t) > TAG_MAX_LEN:
                raise ValueError(f"tag '{t}' empty or over {TAG_MAX_LEN} chars")
            if not re.fullmatch(r"[a-z0-9 \-']+", t):            # rev7: Etsy's spec does not allow &
                raise ValueError(f"tag '{t}' has disallowed characters")
            clean.append(t)
        if len(set(clean)) != len(clean):
            raise ValueError("duplicate tags")
        return clean

    @field_validator("description")
    @classmethod
    def desc_rules(cls, v):
        return v.strip()

    @field_validator("materials")
    @classmethod
    def material_rules(cls, v):
        clean = [" ".join(re.sub(r"[^\w ]|_", " ", m).split()) for m in v]     # Etsy: letters, numbers and spaces only
        clean = list(dict.fromkeys(m for m in clean if m))
        if not clean:
            raise ValueError("no usable materials")
        return clean


# ---------------------------------------------------------------- prompt
DEFAULT_SYSTEM = """You write Etsy listings for a custom print shop. Output ONLY a JSON object, no prose, no markdown fences.

Fields and hard rules:
- "title": under 140 characters. Front-load the two strongest search phrases. Pipe-separated phrases are fine (max 4 pipes). Never ALL CAPS. No emoji.
- "tags": exactly 13 strings, each 20 characters or fewer, lowercase, multi-word phrases preferred, no duplicates, do not repeat the title word-for-word, no hashtags, only letters, numbers, spaces, hyphens and apostrophes. At most 6 may come from search_tags_buyers_use, and only if true of this design; the others must describe its subject, style or text. Never describe a background.
- "description": 60 to 150 words of plain sentences: what the design shows and what a buyer could make with it. The first 160 characters must say what it is (that is the search snippet). Do NOT mention file formats, file counts, sizes, resolution, delivery, usage rights or AI; the system adds those. No emoji, no "Welcome to my shop".
- "materials": 1 to 13 short strings of letters, numbers and spaces only (e.g. "digital file", "png", "svg").
- "is_supply": true if this is sold to other makers/decorators as a supply (transfer packs, cut files for resale use), false if it is a finished design for an end customer.

Write in a confident, plain voice. Specific beats generic. A listing is ONE design: never call it a bundle, pack, set or collection, whatever the keyword says. Claim only what this_design says is in the artwork: no motif, season or color it does not name. When product_type is digital download, the title names the format and the buyer is getting a file: never call the product itself a tee, shirt or print."""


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


def formats_of(files: dict) -> list[str]:
    out = []
    if files.get("svg"):
        out.append("SVG (vector cut file, layered by color)")
    if files.get("print_png"):
        out.append(f"PNG {files.get('print_px')}px transparent background, 300 DPI print size")
    if files.get("transparent_png") and not files.get("print_png"):
        out.append("PNG transparent background")
    return out


RENDER_NOTES = re.compile(r"(?i)\b(?:vector|svg|cut[\s-]?file|flat|shading|solid fills?|closed shapes?|clean edges|background|isolated|no\s+\w+)\b")
BACKDROP = re.compile(r"(?i)\s+(?:on|against|over)\s+an?\s+[\w\s-]*background")


def design_subject(v: dict) -> str:
    """What the artwork should show, from the brief. Clauses that instruct the renderer (flat, no shading, plain background) are
    dropped: a render does not always obey them, and the copy must not promise them."""
    parts = re.split(r"(?<=[,.])\s+", BACKDROP.sub("", v.get("brief_prompt") or ""))
    return " ".join(p for p in parts if not RENDER_NOTES.search(p)).strip(" ,")


def file_lines(files: dict) -> list[str]:
    """One line per file HERALD uploads, measured from the file itself."""
    lines = []
    if files.get("svg") and (OUT / files["svg"]).stat().st_size <= FILE_MAX:
        n = len(files.get("colors") or [])
        lines.append("SVG vector file" + (f", {n} colors" if n else ""))
    for key in ("print_png", "transparent_png"):
        if not files.get(key) or (OUT / files[key]).stat().st_size > FILE_MAX:
            continue
        with Image.open(OUT / files[key]) as im:
            w, h = im.size
            clear = im.mode == "RGBA" and im.getchannel("A").getextrema()[0] == 0
        lines.append(f"PNG{', transparent background' if clear else ''}, {w} x {h} px (about {w / PRINT_DPI:.1f} x {h / PRINT_DPI:.1f} in at {PRINT_DPI} DPI)")
    return lines


def fixed_block(c: dict, files: dict) -> str:
    """The part of the description that states facts. Written here, not by the model, so it cannot drift from the files."""
    if not c.get("digital", True):
        return DISCLOSURE
    lines = file_lines(files)
    if not lines:
        raise ValueError("no file HERALD could upload")
    got = "\n".join(f"- {l}" for l in lines)
    return (f"WHAT YOU GET\nOne design, {len(lines)} file{'s' if len(lines) > 1 else ''}:\n{got}\nDownload from Etsy after purchase. Nothing is shipped.\n\n"
            f"USAGE\n{USAGE}\n\n{DISCLOSURE}")


def build_user_prompt(c: dict, clean_tags: list[str], v: dict | None = None) -> str:
    digital = c.get("digital", True)
    files_ = (v or {}).get("files") or {}
    body = {
        "keyword": sell_keyword(c["keyword"], files_) if v else c["keyword"],
        "product_type": "digital download" if digital else "physical printed product",
        "price_target_usd": c.get("price_target"),
        "search_tags_buyers_use": clean_tags[:15],
        "niche": c.get("niche", "default"),
        "opportunity_score": c.get("opportunity"),
    }
    if v:
        files = v.get("files") or {}
        body["this_design"] = {
            "subject": design_subject(v), "style": v.get("style"), "angle": v.get("name"), "text_on_design": v.get("text") or "",
            "finish": v.get("finish"), "colors": files.get("colors") or [],
            "formats": [f.split()[0] for f in formats_of(files)],
            "RULE": "Name ONLY these formats in the title and tags. If SVG is not listed, the words svg, vector, cut file, cricut, silhouette must not appear anywhere. This is ONE design: no bundle, pack, set or collection.",
        }
    return json.dumps(body, indent=2)


FORMAT_WORDS = {"svg": ["svg", "cut file", "cut files", "cricut", "silhouette", "dxf", "eps", "cutting file", "cut ready", "cameo", "vector", "vectors"]}
# rev7: every listing is one design until STUDIO assembles packs (ledger 7). HERALD uploads loose files, never an archive.
PACK_WORDS = ["bundle", "bundles", "pack", "packs", "collection", "collections", "set of", "clipart set", "design set", "png set", "svg set"]
PACK_RE = re.compile(r"(?i)(?<![a-z0-9])(?:bundles?|packs?|collections?|sets?)(?![a-z0-9])")
DELIVERY_WORDS = ["zip", "zipped", "unzip", "archive"]
# The fixed block states these from the files and the shop's terms; the model's text must not.
FACT_WORDS = ["dpi", "px", "pixel", "pixels", "resolution", "unlimited", "license", "licence", "licensed", "commercial", "resell", "resale", "reselling", "business", "ai", "file", "files", "single", "background", "backgrounds", "isolated", "flat", "shading", "cutting", "vinyl"]


def missing_format_words(files: dict) -> list[str]:
    words = []
    if not files.get("svg"):
        words += FORMAT_WORDS["svg"]
    if not (files.get("print_png") or files.get("transparent_png")):
        words.append("png")
    return words + PACK_WORDS + DELIVERY_WORDS


def drop_pack_words(text: str) -> str:
    t = re.sub(r"\s+([,.;:!?])", r"\1", PACK_RE.sub("", text))
    return " ".join(re.sub(r"\|\s*\|", "|", t).split()).strip(" ,|-")


def mentions(text: str, words: list[str]) -> list[str]:
    t = text.lower()
    return [w for w in words if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", t)]


def sell_keyword(keyword: str, files: dict) -> str:
    """The search phrase for THIS listing: formats not in the folder are swapped for the one that is."""
    k = keyword
    if not files.get("svg"):
        have = "png" if (files.get("print_png") or files.get("transparent_png")) else ""
        for w in FORMAT_WORDS["svg"]:
            k = re.sub(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", have, k, flags=re.I)
    return " ".join(PACK_RE.sub("", k).split())


CUT_PHRASE = re.compile(r"(?i)(?:\b(?:for|with|on|and|or|your)\s+)?(?:a\s+)?\b(?:cricut|silhouette(?:\s+cameo)?|cameo|cut[\s-]?ready|cutting\s+files?|cut\s+files?|dxf|eps)\b(?:\s+(?:machines?|users?|files?|ready|compatible))?")


def sanitize_copy(text: str, files: dict) -> str:
    """Deterministic cleanup for formats not in the folder. svg -> png when png exists; cut-file phrases removed."""
    if files.get("svg"):
        return text
    have_png = bool(files.get("print_png") or files.get("transparent_png"))
    t = re.sub(r"(?i)(?<![a-z0-9])svgs?(?![a-z0-9])", "PNG" if have_png else "", text)
    t = CUT_PHRASE.sub("", t)
    t = re.sub(r"(?i)\ban PNG\b", "a PNG", t)
    t = re.sub(r"(?i)\bPNG(,| and| or) PNG\b", "PNG", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)          # " ," -> ","
    t = re.sub(r"([,;:])\s*\1+", r"\1", t)           # ",," -> ","
    t = re.sub(r"\(\s*\)", "", t)                      # empty parens
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\s*\|\s*\|", " |", t)               # "| |" from a removed title segment
    return t.strip(" ,|-")


def rewrite_description(desc: str, words: list[str], files: dict, reasoning_budget, log) -> str | None:
    """Ask the model to remove the forbidden format words from the description only. None if it cannot."""
    system = ("You edit Etsy listing descriptions. Return ONLY a JSON object {\"description\": \"...\"}. "
              "Remove every mention of the forbidden words and any sentence that only makes sense with them; keep everything else, "
              "the same voice, length and paragraphing. Do not add new claims.")
    user = json.dumps({"forbidden_words": words, "files_actually_included": formats_of(files), "description": desc}, indent=2)
    for attempt in (1, 2, 3):
        try:
            raw = call_llm(system, user, None, log)
            d = extract_json(raw).get("description", "").strip()
            if len(d) >= 120 and not mentions(d, words):
                return d
            log(f"    description rewrite attempt {attempt} still mentions {mentions(d, words)}")
        except Exception as e:
            log(f"    description rewrite attempt {attempt} failed: {str(e)[:120]}")
    return None


def repair_tags(L: "Listing", files: dict, pool: list[str]) -> tuple["Listing", list[str]]:
    """Drop tags naming formats not in the folder; backfill from clean pool tags so the count stays 13."""
    bad = missing_format_words(files)
    keep = [t for t in L.tags if not mentions(t, bad)]
    dropped = [t for t in L.tags if mentions(t, bad)]
    for t in pool:
        if len(keep) >= TAG_COUNT: break
        t = " ".join(t.lower().split())
        if t and t not in keep and len(t) <= TAG_MAX_LEN and not mentions(t, bad) and re.fullmatch(r"[a-z0-9 \-']+", t):
            keep.append(t)
    while len(keep) < TAG_COUNT:     # last resort: generic fillers that are always true
        for f in ("digital download", "instant download", "printable design", "transparent png", "sublimation design", "shirt design", "commercial use"):
            if len(keep) >= TAG_COUNT: break
            if f not in keep and not mentions(f, bad): keep.append(f)
        break
    L.tags = keep[:TAG_COUNT]
    return L, dropped


def format_violations(L: "Listing", files: dict) -> list[str]:
    """Words for formats the folder does not contain, in title / description / materials (tags are repaired separately)."""
    bad = missing_format_words(files)
    return sorted(set(mentions(" ".join([L.title] + L.materials), bad) + mentions(L.description, bad + FACT_WORDS)))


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


def write_listing(c: dict, reasoning_budget, log, entries, v: dict | None = None) -> tuple[Listing | None, str, list[str]]:
    system = load_system_prompt(c.get("niche", "default"))
    clean_tags, stripped = split_tags(c, entries)
    if stripped:
        log(f"    WARDEN stripped {len(stripped)} tag(s) before prompt: " + ", ".join(stripped))
    allowed = allowed_phrases(c, entries)
    if allowed:
        log(f"    keyword itself matches blocklist ({', '.join(sorted(allowed))}) — approved on card, allowed through")
    if v:
        bad_words = missing_format_words(v.get("files") or {})
        before = len(clean_tags)
        clean_tags = [t for t in clean_tags if not mentions(t, bad_words)]
        if len(clean_tags) < before:
            log(f"    {before - len(clean_tags)} buyer tag(s) dropped from the prompt (name formats not included: {bad_words[:4]}...)")
    user = build_user_prompt(c, clean_tags, v)
    block = ""
    if v:
        try:
            block = fixed_block(c, v.get("files") or {})
        except (OSError, ValueError) as e:
            return None, f"files: {e}", stripped
    last_err = ""
    for attempt in (1, 2, 3):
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
        if v:
            files_ = v.get("files") or {}
            copied = set(L.tags) & {" ".join(t.lower().split()) for t in clean_tags}
            if len(copied) > MAX_COPIED_TAGS and attempt < 3:
                last_err = f"{len(copied)} tags were copied from search_tags_buyers_use. Keep at most 6; the rest must describe this design's subject, style or text."
                log(f"    attempt {attempt} tags: {len(copied)} copied from the bank")
                continue
            L, dropped = repair_tags(L, files_, clean_tags)
            if dropped:
                log(f"    tags repaired: dropped {dropped}")
            bad_words = missing_format_words(files_)
            if mentions(L.title, bad_words) or PACK_RE.search(L.title):
                L.title = drop_pack_words(sanitize_copy(L.title, files_))[:TITLE_MAX]; log(f"    title sanitized -> {L.title}")
            L.materials = [m for m in (sanitize_copy(m, files_) for m in L.materials) if m.strip() and not mentions(m, PACK_WORDS + DELIVERY_WORDS)] or ["digital file"]
            if mentions(L.description, bad_words + FACT_WORDS):
                new = rewrite_description(L.description, mentions(L.description, bad_words + FACT_WORDS), files_, reasoning_budget, log)
                if new:
                    L.description = new; log("    description rewritten by the model (format words removed)")
                else:
                    L.description = sanitize_copy(L.description, files_); log("    description sanitized mechanically (fallback)")
            fv = format_violations(L, files_)
            if fv:
                last_err = (f"The title, description or materials mention {fv}, but those formats are NOT included. "
                            f"Remove every one of these words: {missing_format_words(v.get('files') or {})}. Only these are included: {formats_of(v.get('files') or {})}")
                log(f"    attempt {attempt} format check failed in title/description: {fv}")
                continue
            if c.get("digital", True) and not mentions(L.title, ["png", "svg"]):
                last_err = "The title must name the format the buyer gets, and must not call the product a tee, shirt or print."
                log(f"    attempt {attempt} title names no format: {L.title[:60]}")
                continue
            L.description = L.description.rstrip() + "\n\n" + block
        return L, "", stripped
    return None, last_err, stripped


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--reasoning", type=int, default=None, help="thinking budget in tokens (default: server setting, off)")
    ap.add_argument("--variant", default="", help="only this variant_id")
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

    concepts = {c["concept_id"]: c for c in json.loads((QUEUE / "01-concepts.json").read_text())["queue"]}
    designs = json.loads((QUEUE / "03-designs.json").read_text())["designs"] if (QUEUE / "03-designs.json").exists() else []
    todo, held = [], 0
    for d in designs:
        for v in d.get("variants", []):
            if v.get("status") == "approved" and v.get("files") and (not args.variant or v["variant_id"] == args.variant):
                if re.fullmatch(r"piece_\d{2}", v.get("name") or ""):     # rev7: one image of a pack is not a listing (ledger 7)
                    held += 1; continue
                todo.append((concepts.get(d["concept_id"], {"concept_id": d["concept_id"], "keyword": d["keyword"], "tag_bank": [], "digital": d.get("digital", True)}), d, v))

    lpath = QUEUE / "05-listings.json"
    existing = json.loads(lpath.read_text()) if lpath.exists() else {"generated": None, "listings": []}
    done_ids = {l.get("variant_id") for l in existing["listings"] if l.get("variant_id")}
    if not args.redo:
        todo = [t for t in todo if t[2]["variant_id"] not in done_ids]
    if args.limit:
        todo = todo[: args.limit]

    if held:
        log(f"{held} approved pack piece(s) held: STUDIO does not assemble packs yet (ledger 7)")
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] SCRIBE: {len(todo)} approved design(s) to write  model={LLM_MODEL}  reasoning={'server default' if args.reasoning is None else args.reasoning}  blocklist={len(entries)} entries")
    if not todo:
        log("nothing to do (approve designs in BENCH /designs and run studio.py files first, or use --redo)")
        return

    ok = fail = 0
    for c, d, v in todo:
        log(f"  {v['variant_id']}  {c['keyword']}  [{v.get('name')}: {v.get('style')}]  files={formats_of(v.get('files') or {})}")
        listing, err, stripped = write_listing(c, args.reasoning, log, entries, v)
        rec = {"variant_id": v["variant_id"], "concept_id": c["concept_id"], "keyword": c["keyword"], "niche": c.get("niche", "default"),
               "digital": c.get("digital", True), "price_target": c.get("price_target"), "files": v.get("files"),
               "written_at": datetime.now().isoformat(timespec="seconds"), "warden_stripped_tags": stripped}
        if listing:
            rec.update(listing.model_dump()); rec["status"] = "ready"
            log(f"    OK  title({len(listing.title)}): {listing.title}")
            ok += 1
        else:
            rec.update({"status": "needs_copy", "error": err}); fail += 1
            log(f"    PARKED needs_copy")
        existing["listings"] = [l for l in existing["listings"] if l.get("variant_id") != v["variant_id"]] + [rec]
        existing["generated"] = datetime.now().isoformat(timespec="minutes")
        lpath.write_text(json.dumps(existing, indent=2))

    log(f"done: {ok} ready, {fail} parked -> {lpath}")


if __name__ == "__main__":
    main()
