#!/usr/bin/env python3
"""
scribe-rev20-2026-11-09.py
rev21 2026-11-15 PST — the brand boundary (agents/brand.py): no EwDsgnCo shop copy is written for a design the boundary holds (ewhaus, a brand conflict, a brand name on the art).
rev20 2026-11-09 23:55 PST — pipeline audit: a model error (timeout, refused connection) skips that listing, saves nothing for it and goes on; 3 in a row stop the run; the done line counts them as failed (Low 5). "Transparent background" only when darkcheck.transparent_background() says so, not when one pixel is clear (Low 3).
rev19 2026-11-09 PST — a model title over 140 characters or a repeated tag no longer parks a listing (3 of 70 in the first run).
Elanel Agent Factory — SCRIBE (Agent 5: listing copy)
rev18 2026-11-09 PST — digital listings get their title from agents/titlerules.py: phrase + formats from the record, long-tail buyer phrases from the model, what the files are for. The model's own title stays only if that build breaks a listing rule. Hov 2026-11-09.
rev17 2026-11-08 PST — digital listings get their 13 tags from agents/tagrules.py (format and print-method tags from the file record, the design's own phrase, buyer phrases from
  config/tag-phrases.yaml chosen by the model). The model's own tags fill empty slots only, and stay as they are for a niche with no phrase list. Hov 2026-11-08: "some of these tags seem terrible".
rev16 2026-11-08 PST — a framed set (files.bundle kind set): the model is told it is one framed design plus its 5 illustrations.
rev15 2026-11-07 PST — streetwear pairs (a back print and a front chest print, each for light and dark shirts): the files block names the
  zip's eight files and the two loose back-print PNGs with measured sizes; the model is told it may say front and back, light and dark shirts.
rev14 2026-11-06 PST — step 8b, the Etsy listing rules (agents/listing_rules.py, config/factory.yaml): the designer credit and the price
  come from config (the price is the ladder price by design count; price_target stays on the record); a title must have rule 2's
  shape (at most 15 words, one comma, no pipes, no repeated word, no download filler, Bundle only for several designs): the model is
  asked again, then `listing_rules.fix_title_shape` repairs it.
rev13 2026-11-06 PST — Etsy refuses a title in which more than 3 words start with two capital letters (create failed 400, all_caps).
  `fix_caps` keeps a repeated capital word (SVG, PNG) once and sets any still over the limit in title case.
rev12 2026-11-06 PST — bundles and zips. A TYPESET bundle (files.bundle) is listed as a bundle: bundle, pack and zip words are allowed, the
  title must say bundle, and the files block comes from typeset's own record of what is in the zip(s). A single design's SVG files are
  described as one ZIP file, because Etsy takes no loose .svg (help page 115015628347, read 2026-11-06).
rev11 2026-11-06 PST — the files block lists the cut files a TYPESET design brings (cut_svg, cut_1color_svg).
rev10 2026-11-06 PST — print SVG (STUDIO rev8, svg_kind "print"): described as a full-color print file, and cut-file words
  (cut file, cricut, silhouette, dxf, cutting, vinyl) never appear with it. A cut SVG (svg_kind "cut" or unset) is unchanged.
Created: 2026-10-22 02:25 PDT  (rev1)
rev9 2026-11-03 PST — the tags carry the search phrase the listing was made for, as sold and without the format word, where they fit 20 characters.
rev8 2026-11-03 PST — Etsy attributes on every digital record: colors measured from the file, craft type fixed, subject, holiday
  and occasion picked by the model from Etsy's lists. `--attributes` fills records that have none, without touching the copy.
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
import colorsys
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import httpx
from PIL import Image

import listing_rules                  # agents/listing_rules.py (rev14)
import tagrules                       # agents/tagrules.py (rev17)
import titlerules                     # agents/titlerules.py (rev18)
import brand  # rev21: the EwDsgnCo / ewhaus boundary
import queuefile                      # rev3: the listing records' lock and save
import darkcheck                      # rev20: the transparent-background test
from pydantic import BaseModel, Field, ValidationError, field_validator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from warden import BLOCKLIST, check_text, load_blocklist   # agents/warden.py

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
PROMPTS = ROOT / "prompts"
NICHES = ROOT / "niches"
PROPS_CACHE = ROOT / "catalog" / "etsy-properties-6844.json"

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

DISCLOSURE = listing_rules.credit()    # rev14: the one designer credit, from config/factory.yaml
USAGE = "Personal and small-business commercial use. No reselling the files themselves."
FILE_MAX = 20 * 1024 * 1024     # HERALD skips anything larger (Etsy's limit), so the copy must not count it
PRINT_DPI = 300
MAX_COPIED_TAGS = 8             # the prompt says 6; past 8 the model is asked again
CRAFT_TYPES = ["Card making & stationery", "Collage", "Scrapbooking"]   # required by category 6844; a transparent PNG suits these 3 of its 4
COLOR_MIN_SHARE = 0.08          # a color under this share of the artwork is an accent, not the secondary color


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


def is_pair(files: dict) -> bool:
    """rev15: a streetwear design with a dark-shirt version and/or a front chest print (TYPESET rev4)."""
    return bool(files.get("dark_png") or files.get("chest_png"))


def is_print_svg(files: dict) -> bool:
    """rev10: STUDIO rev8's full-color print SVG, not a cut file."""
    return bool(files.get("svg")) and files.get("svg_kind") == "print"


def is_bundle(files: dict) -> bool:
    """rev12: a TYPESET bundle: several approved designs delivered in zip file(s)."""
    return bool(files.get("bundle"))


def formats_of(files: dict) -> list[str]:
    if is_bundle(files):
        return list(files["bundle"].get("formats") or [])
    out = []
    if files.get("svg"):
        out.append("SVG (full-color vector for printing and resizing, layered by color)" if is_print_svg(files) else "SVG (vector cut file, layered by color)")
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
    if is_bundle(files):                                                 # rev12: typeset wrote these when it built the zip(s)
        return list(files["bundle"].get("lines") or [])
    if is_pair(files):                                                   # rev15: a streetwear pair, as HERALD rev23 uploads it
        keys = ("svg", "print_png", "dark_svg", "dark_png", "chest_svg", "chest_png", "chest_dark_svg", "chest_dark_png")
        n = sum(1 for k in keys if files.get(k))
        def size(rel):
            with Image.open(OUT / rel) as im: w, h = im.size
            return f"{w} x {h} px (about {w / PRINT_DPI:.1f} x {h / PRINT_DPI:.1f} in at {PRINT_DPI} DPI)"
        chest = f"; the front chest print is {size(files['chest_png'])}" if files.get("chest_png") else ""
        out = [f"ZIP file with {n} files: the back print and the front chest print, each as an SVG vector file (for printing and resizing, not a cut file) "
               f"and a transparent PNG, in a version for light shirts and a version for dark shirts{chest}"]
        out.append(f"PNG back print for light shirts, transparent background, {size(files['print_png'])}")
        if files.get("dark_png"): out.append(f"PNG back print for dark shirts, transparent background, {size(files['dark_png'])}")
        return out
    lines = []
    if files.get("svg") and (OUT / files["svg"]).stat().st_size <= FILE_MAX:
        n = len(files.get("colors") or [])
        lines.append("SVG vector file" + (f", {n} colors" if n else "") + ("; for printing and resizing, not a single-color cut file" if is_print_svg(files) else ""))
    for key, label in (("cut_svg", "SVG cut file, one layer per color, no overlapping shapes"), ("cut_1color_svg", "SVG cut file in one color")):   # rev11
        if files.get(key) and (OUT / files[key]).stat().st_size <= FILE_MAX:
            lines.append(label)
    if lines:                                                            # rev12: Etsy takes no loose .svg, so the SVG files travel in one ZIP
        lines = [f"ZIP file with {len(lines)} SVG file{'s' if len(lines) > 1 else ''} (and a copy of the PNG): " + "; ".join(lines)]
    for key in ("print_png", "transparent_png"):
        if not files.get(key) or (OUT / files[key]).stat().st_size > FILE_MAX:
            continue
        with Image.open(OUT / files[key]) as im:
            w, h = im.size
            clear = darkcheck.transparent_background(im)                  # rev20: a share-of-canvas test, not one clear pixel (audit Low 3)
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
    head = f"A bundle of {files['bundle']['count']} designs:" if is_bundle(files) else f"One design, {len(lines)} file{'s' if len(lines) > 1 else ''}:"   # rev12
    return (f"WHAT YOU GET\n{head}\n{got}\nDownload from Etsy after purchase. Nothing is shipped.\n\n"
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
            "RULE": ("This listing is a SET: one framed design plus its 5 illustrations as separate PNG files, 6 pieces in all. Say so plainly. " if (files.get("bundle") or {}).get("kind") == "set" else "") + ("This design comes as a back print plus a matching front chest print, each in a version for light shirts and one for dark shirts: you may say front and back, and light and dark shirts. " if is_pair(files) else "")   # rev15
                    + ("The SVG is a full-color print file, never a cut file: never write cut file, cricut, silhouette, cutting or vinyl. " if is_print_svg(files) else "") + "Name ONLY these formats in the title and tags. If SVG is not listed, the words svg, vector, cut file, cricut, silhouette must not appear anywhere. " + (f"This is a BUNDLE of {files['bundle']['count']} designs: the title must say bundle and give the number of designs; never describe it as one design." if is_bundle(files) else "This is ONE design: no bundle, pack, set or collection."),
        }
    return json.dumps(body, indent=2)


FORMAT_WORDS = {"svg": ["svg", "cut file", "cut files", "cricut", "silhouette", "dxf", "eps", "cutting file", "cut ready", "cameo", "vector", "vectors"]}
# rev7: every listing is one design until STUDIO assembles packs (ledger 7). HERALD uploads loose files, never an archive.
PACK_WORDS = ["bundle", "bundles", "pack", "packs", "collection", "collections", "set of", "clipart set", "design set", "png set", "svg set"]
PACK_RE = re.compile(r"(?i)(?<![a-z0-9])(?:bundles?|packs?|collections?|sets?)(?![a-z0-9])")
DELIVERY_WORDS = ["zip", "zipped", "unzip", "archive"]
# The fixed block states these from the files and the shop's terms; the model's text must not.
FACT_WORDS = ["dpi", "px", "pixel", "pixels", "resolution", "unlimited", "license", "licence", "licensed", "commercial", "resell", "resale", "reselling", "business", "ai", "file", "files", "single", "background", "backgrounds", "isolated", "flat", "shading", "cutting", "vinyl"]


CAPS_RE = re.compile(r"\b[A-Z]{2}[A-Za-z0-9]*")
TITLE_CAPS_MAX = 3               # rev13: Etsy's limit on title words that start with two capital letters


def fix_caps(title: str) -> str:
    """rev13: at most TITLE_CAPS_MAX words in capitals. A repeated one is kept once; any still over the limit go to title case."""
    seen = set()
    def once(m):
        w = m.group(0)
        if w in seen: return ""
        seen.add(w); return w
    t = CAPS_RE.sub(once, title)
    t = re.sub(r"\s+([,:])", r"\1", t); t = re.sub(r",(?:\s*,)+", ",", t); t = re.sub(r"\|(?:\s*\|)+", "|", t); t = " ".join(t.split()).strip(" ,|-:")
    for w in CAPS_RE.findall(t)[TITLE_CAPS_MAX:]:
        t = re.sub(r"\b" + re.escape(w) + r"\b", w.capitalize(), t)
    return t


def missing_format_words(files: dict) -> list[str]:
    if is_bundle(files):                                                 # rev12: a bundle may say bundle and zip; format words follow what is inside it
        b = files["bundle"]
        return [] if b.get("cut") else ([w for w in FORMAT_WORDS["svg"] if w not in ("svg", "vector", "vectors")] if b.get("svg") else list(FORMAT_WORDS["svg"]))
    words = []
    if not files.get("svg"):
        words += FORMAT_WORDS["svg"]
    elif is_print_svg(files):                                            # rev10: a print SVG is not a cut file
        words += [w for w in FORMAT_WORDS["svg"] if w not in ("svg", "vector", "vectors")]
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
    if is_bundle(files):                                                 # rev12: a bundle is sold under its bundle keyword as it is
        return " ".join(keyword.split())
    k = keyword
    if not files.get("svg"):
        have = "png" if (files.get("print_png") or files.get("transparent_png")) else ""
        for w in FORMAT_WORDS["svg"]:
            k = re.sub(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", have, k, flags=re.I)
    elif is_print_svg(files):                                            # rev10: "cricut svg" sells as "svg"
        for w in FORMAT_WORDS["svg"]:
            if w not in ("svg", "vector", "vectors"):
                k = re.sub(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", "", k, flags=re.I)
    return " ".join(PACK_RE.sub("", k).split())


CUT_PHRASE = re.compile(r"(?i)(?:\b(?:for|with|on|and|or|your)\s+)?(?:a\s+)?\b(?:cricut|silhouette(?:\s+cameo)?|cameo|cut[\s-]?ready|cutting\s+files?|cut\s+files?|dxf|eps)\b(?:\s+(?:machines?|users?|files?|ready|compatible))?")


def sanitize_copy(text: str, files: dict) -> str:
    """Deterministic cleanup for formats not in the folder. svg -> png when png exists; cut-file phrases removed."""
    if is_bundle(files):                                                 # rev12: clean by what the bundle holds
        b = files["bundle"]
        if b.get("cut"): return text
        files = {"svg": "x", "svg_kind": "print", "print_png": "x"} if b.get("svg") else {"print_png": "x"}
    if files.get("svg") and not is_print_svg(files):                     # rev10: a print SVG still loses cut-file phrases
        return text
    have_png = bool(files.get("print_png") or files.get("transparent_png"))
    t = text if files.get("svg") else re.sub(r"(?i)(?<![a-z0-9])svgs?(?![a-z0-9])", "PNG" if have_png else "", text)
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


def keyword_tags(keyword: str, files: dict) -> list[str]:
    """The search phrase as sold, and without the format word when that leaves 2+ words. Only what fits a tag. rev9"""
    sold = re.sub(r"\b(\w+)(?: \1\b)+", r"\1", sell_keyword(keyword, files).lower())        # "cricut svg" sells as "png png"
    core = " ".join(w for w in sold.split() if w not in ("png", "svg"))
    if not core: return []
    want = dict.fromkeys([sold] + ([core] if len(core.split()) >= 2 else []))
    return [t for t in want if len(t) <= TAG_MAX_LEN and re.fullmatch(r"[a-z0-9 \-']+", t) and not mentions(t, missing_format_words(files))]


def add_keyword_tags(L: "Listing", keyword: str, files: dict) -> list[str]:
    """Put the missing keyword tags first; the model's last tags make room. Returns what was added. rev9"""
    added = [t for t in keyword_tags(keyword, files) if t not in L.tags]
    L.tags = (added + L.tags)[:TAG_COUNT]
    return added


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
            if isinstance(obj, dict) and isinstance(obj.get("tags"), list):   # rev15: a tag over Etsy's 20 characters is dropped and refilled from the buyer tags
                keep = list(dict.fromkeys(x.strip() for x in obj["tags"] if isinstance(x, str) and 0 < len(x.strip()) <= TAG_MAX_LEN))   # rev19: duplicates dropped, like over-long tags
                for x in clean_tags:
                    if len(keep) >= TAG_COUNT: break
                    if len(x) <= TAG_MAX_LEN and x not in keep: keep.append(x)
                obj["tags"] = keep[:TAG_COUNT]
            if isinstance(obj, dict) and isinstance(obj.get("title"), str) and len(obj["title"]) > TITLE_MAX:   # rev19: the title builder replaces it anyway; an over-long draft must not park the listing
                obj["title"] = obj["title"][:TITLE_MAX].rsplit(" ", 1)[0]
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
            added = add_keyword_tags(L, c["keyword"], files_)                 # rev9
            if added:
                log(f"    keyword tags added: {added}")
            if c.get("digital", True):                                        # rev17
                new_tags, why = tagrules.build(c.get("niche"), f"{L.title} {c.get('keyword')}", L.title, L.description, v,
                                               lambda s_, u_: extract_json(call_llm(s_, u_, reasoning_budget, log)),
                                               lambda t: any(h["phrase"] not in allowed for h in check_text(t, entries)), fallback=L.tags)
                if new_tags and len(new_tags) == TAG_COUNT:
                    L.tags = new_tags; log(f"    tags from the tag rules{' (' + why + ')' if why else ''}")
                else:
                    log(f"    tag rules not used ({why or 'short of 13'}); the model's tags stay")
                new_title, title_errs, title_note = titlerules.build(L.title, v, {"niche": c.get("niche"), "description": L.description, "tags": L.tags},   # rev18
                                                                     lambda s_, u_: extract_json(call_llm(s_, u_, reasoning_budget, log)),
                                                                     lambda t: any(h["phrase"] not in allowed for h in check_text(t, entries)), from_phrase=True)
                if title_errs:
                    log(f"    title builder not used ({title_errs}); the model's title stays")
                else:
                    L.title = new_title; log(f"    title built: {new_title}")
            bad_words = missing_format_words(files_)
            if mentions(L.title, bad_words) or (PACK_RE.search(L.title) and not is_bundle(files_)):
                L.title = (sanitize_copy(L.title, files_) if is_bundle(files_) else drop_pack_words(sanitize_copy(L.title, files_)))[:TITLE_MAX]; log(f"    title sanitized -> {L.title}")
            if len(CAPS_RE.findall(L.title)) > TITLE_CAPS_MAX:                   # rev13
                L.title = fix_caps(L.title)[:TITLE_MAX]; log(f"    title had too many words in capitals for Etsy -> {L.title}")
            shape = listing_rules.title_shape_errors(L.title, files_, (v or {}).get("text") or "")           # rev14: rule 2
            if shape and attempt < 3:
                last_err = "The title breaks these rules: " + "; ".join(shape) + ". " + listing_rules.TITLE_RULE_TEXT
                log(f"    attempt {attempt} title shape: {shape}")
                continue
            if shape:
                L.title = listing_rules.fix_title_shape(L.title, files_, (v or {}).get("text") or "")[:TITLE_MAX]; log(f"    title reshaped mechanically -> {L.title}")
            L.materials = [m for m in (sanitize_copy(m, files_) for m in L.materials) if m.strip() and not mentions(m, [] if is_bundle(files_) else PACK_WORDS + DELIVERY_WORDS)] or ["digital file"]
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
            if is_bundle(files_) and not mentions(L.title, ["bundle"]):          # rev12
                last_err = f"This is a bundle of {files_['bundle']['count']} designs: the title must say bundle and the number of designs."
                log(f"    attempt {attempt} title does not say bundle: {L.title[:60]}")
                continue
            if c.get("digital", True) and not mentions(L.title, ["png", "svg"]):
                last_err = "The title must name the format the buyer gets, and must not call the product a tee, shirt or print."
                log(f"    attempt {attempt} title names no format: {L.title[:60]}")
                continue
            L.description = L.description.rstrip() + "\n\n" + block
        return L, "", stripped
    return None, last_err, stripped


# ---------------------------------------------------------------- attributes
def color_name(r: int, g: int, b: int) -> str:
    """Nearest of Etsy's color names for one pixel."""
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    if v < 0.18:
        return "Black"
    if s < 0.12:
        return "White" if v > 0.85 else "Gray"
    if h < 15 or h >= 345:
        return "Pink" if s < 0.5 and v > 0.7 else "Red"
    if h < 40:
        if s < 0.35 and v > 0.7:
            return "Beige"
        return "Brown" if v < 0.55 else "Orange"
    if h < 65:
        if s < 0.35 and v > 0.7:
            return "Beige"
        return "Yellow" if s > 0.7 and v > 0.85 else "Gold"
    if h < 170:
        return "Green"
    if h < 260:
        return "Blue"
    return "Purple" if h < 300 else "Pink"


def measured_colors(files: dict) -> list[str]:
    """The two largest colors in the artwork, ignoring transparent pixels."""
    with Image.open(OUT / (files.get("transparent_png") or files["print_png"])) as im:
        rgba = im.convert("RGBA")
    rgba.thumbnail((200, 200))
    counts = Counter(color_name(r, g, b) for r, g, b, a in rgba.getdata() if a > 128)
    total = sum(counts.values()) or 1
    return [n for n, k in counts.most_common() if k / total >= COLOR_MIN_SHARE][:2]


def design_attributes(c: dict, v: dict, log) -> dict:
    """{Etsy property name: value or list}. Digital only: the category and its lists are the digital ones."""
    if not c.get("digital", True) or not PROPS_CACHE.exists():
        return {}
    allowed = {p["name"]: [x["name"] for x in p["possible_values"]] for p in json.loads(PROPS_CACHE.read_text())["properties"]}
    attrs = {"Craft type": CRAFT_TYPES}
    colors = measured_colors(v.get("files") or {})
    for name, color in zip(("Primary color", "Secondary color"), colors):
        attrs[name] = color
    system = ("You choose Etsy attributes for one design. Return ONLY a JSON object: {\"art_subject\": [1 to 3 values], \"holiday\": value or null, \"occasion\": value or null}. "
              "Use the exact wording of the lists. Choose a subject only if it is the design's main theme: usually 1 or 2. If the design has words on it, include Phrase & saying. "
              "Stars & celestial means space and astrology, not decorative stars. Fashion means fashion itself, not that it could go on clothing. "
              "Choose a holiday or occasion only if the design is clearly about it; otherwise null.")
    user = json.dumps({"keyword": c.get("keyword"), "niche": c.get("niche"), "subject": design_subject(v), "style": v.get("style"), "text_on_design": v.get("text") or "",
                       "art_subject_list": allowed["Art subject"], "holiday_list": allowed["Holiday"], "occasion_list": allowed["Occasion"]}, indent=2)
    try:
        got = extract_json(call_llm(system, user, None, log))
    except Exception as e:
        log(f"    attributes: model failed ({str(e)[:120]}); subject, holiday and occasion left unset")
        return attrs
    subjects = [s for s in (got.get("art_subject") or []) if s in allowed["Art subject"]][:3]
    if subjects:
        attrs["Art subject"] = subjects
    if got.get("holiday") in allowed["Holiday"]:
        attrs["Holiday"] = got["holiday"]
    if got.get("occasion") in allowed["Occasion"]:
        attrs["Occasion"] = got["occasion"]
    return attrs


def fill_attributes(concepts: dict, designs: list, args, log):
    """Attributes for records that have copy but none yet. The copy is not touched."""
    lpath = QUEUE / "05-listings.json"
    data = json.loads(lpath.read_text())
    variants = {v["variant_id"]: v for d in designs for v in d.get("variants", [])}
    n = 0
    for l in data["listings"]:
        vid = l.get("variant_id")
        if not vid or l.get("attributes") or l.get("status") != "ready" or vid not in variants or (args.variant and vid != args.variant):
            continue
        l["attributes"] = design_attributes({**concepts.get(l["concept_id"], {}), "digital": l.get("digital", True)}, variants[vid], log)
        log(f"  {vid}  {l['attributes']}")
        queuefile.save_records(lpath, data); n += 1
    log(f"done: attributes on {n} record(s) -> {lpath}")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--reasoning", type=int, default=None, help="thinking budget in tokens (default: server setting, off)")
    ap.add_argument("--variant", default="", help="only this variant_id")
    ap.add_argument("--attributes", action="store_true", help="fill attributes on records that have none; the copy is not touched")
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

    queuefile.hold_records(QUEUE, "scribe")                               # queuefile rev3: before 05 is read
    concepts = {c["concept_id"]: c for c in json.loads((QUEUE / "01-concepts.json").read_text())["queue"]}
    designs = json.loads((QUEUE / "03-designs.json").read_text())["designs"] if (QUEUE / "03-designs.json").exists() else []
    if args.attributes:
        fill_attributes(concepts, designs, args, log); return
    todo, held = [], 0
    for d in designs:
        for v in d.get("variants", []):
            if v.get("status") == "approved" and v.get("files") and (not args.variant or v["variant_id"] == args.variant):
                if brand.held(d, v, card=v, as_files=d.get("digital", True), for_herald=True):   # rev21: SCRIBE writes EwDsgnCo shop copy only
                    held += 1; log(f"  {v['variant_id']}  HELD: {brand.held(d, v, card=v, as_files=d.get('digital', True), for_herald=True)}"); continue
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

    ok = fail = model_fail = in_a_row = 0
    for c, d, v in todo:
        log(f"  {v['variant_id']}  {c['keyword']}  [{v.get('name')}: {v.get('style')}]  files={formats_of(v.get('files') or {})}")
        try:                                                                  # rev20 (audit Low 5): one model timeout no longer ends the night
            listing, err, stripped = write_listing(c, args.reasoning, log, entries, v)
        except httpx.HTTPError as e:
            model_fail += 1; in_a_row += 1
            log(f"    MODEL ERROR, nothing saved, retried next run: {type(e).__name__}: {str(e)[:160]}")
            if in_a_row >= 3:
                log("    3 model errors in a row: the text model looks down; stopping here"); break
            continue
        in_a_row = 0
        rec = {"variant_id": v["variant_id"], "concept_id": c["concept_id"], "keyword": c["keyword"], "niche": c.get("niche", "default"),
               "digital": c.get("digital", True), "price_target": c.get("price_target"), "files": v.get("files"),
               "price": listing_rules.ladder_price(listing_rules.design_count(v.get("files") or {})) if c.get("digital", True) else None,   # rev14: the ladder (digital only); None = held
               "written_at": datetime.now().isoformat(timespec="seconds"), "warden_stripped_tags": stripped}
        if listing:
            rec.update(listing.model_dump()); rec["status"] = "ready"
            rec["attributes"] = design_attributes(c, v, log)
            log(f"    OK  title({len(listing.title)}): {listing.title}")
            ok += 1
        else:
            rec.update({"status": "needs_copy", "error": err}); fail += 1
            log(f"    PARKED needs_copy")
        existing["listings"] = [l for l in existing["listings"] if l.get("variant_id") != v["variant_id"]] + [rec]
        existing["generated"] = datetime.now().isoformat(timespec="minutes")
        queuefile.save_records(lpath, existing)

    log(f"done: {ok} ready, {fail} parked, {model_fail} failed (model error; retried next run) -> {lpath}")


if __name__ == "__main__":
    main()
