#!/usr/bin/env python3
"""
forge-rev22-2026-11-09.py
rev22 2026-11-09 PST — 3 renders failing in a row end the render: a dead ComfyUI no longer costs 900 s an image (pipeline audit High 3).
Elanel Agent Factory — FORGE (Agent 3: design)
Created: 2026-10-22 23:25 PDT  (rev1)
rev21 2026-11-06 PST — a design made by TYPESET is never a FORGE fix: marking one Fix in BENCH leaves it for typeset (FOREMAN lists it).
rev20 2026-11-06 PST — cut files off (Hov): FORGE_CUT_FILES=on brings rev19 back. Off: cricut/silhouette/laser/dxf/cut-file keywords are
  held, plain svg keywords get the rich look (STUDIO rev8 makes a print SVG), waiting flat briefs are held and re-briefed, and the
  needs_svg / wrong_finish Fix chips reseed instead of re-rendering flat.
rev19 2026-11-05 PST — '#@styles house: a, b' in a seed file: every concept in that niche is drawn in ONE house style (1-2 listed,
  alternating), and its 4 variants are 4 ideas in that look (words / subject / scene / free). No forced emblem. The house list is the
  niche's strict list, so waiting briefs in other styles are held and re-briefed.
rev18 2026-11-03 PST — '#@styles strict' in a seed file limits the niche to its prefer list in every slot, wildcard included. Waiting briefs with a
  style off the list are held at render and re-briefed if none of them has rendered.
rev17 2026-11-03 PST — a repeated phrase across variants fails validation when there are enough phrases to go round.
rev16 2026-11-03 PST — brief and render take only what can list today: digital, not a pack, active niche (seed file + phrases file);
  render also needs the concept still approved. --concept or --all skips the gate; fix requests aren't touched.
rev15 2026-11-01 22:10 PST — brief max_tokens 2500 -> 8000: 16-piece packs were cut off mid-JSON at ~7500 chars (parked as "Expecting ',' delimiter").
rev14 2026-11-01 16:55 PST — the rev10 race fix, finished: `brief`'s fix re-briefs (rebrief_fixes) wrote all of 03-designs.json
  from the copy loaded before minutes of model calls, reverting BENCH decisions made meanwhile. fix_state now goes through
  DesignsWriter, only if the variant is still the fix Hov set (status and decided_at unchanged). 02-briefs.json is written
  through queuefile.update_json (locked fresh read; only the concept being briefed changes).
rev13 2026-11-01 13:15 PST — phrase ranking ignores keyword words the whole niche shares (in the niche name, or in >= 20% of
  the bank), so "christmas" / "80s" / "bride" no longer push every phrase containing them into the 24 the model sees.
rev12 2026-11-01 10:40 PST — per-niche style taste: '#@styles prefer:' / '#@styles avoid:' comment lines in seeds/<niche>.txt.
  prefer = 8x weight in the themed slots; avoid = removed from the pool (wildcard included). `forge.py styles-check` lists
  the directives per seed file and any unknown style id. Written in the cloud chat as "rev11"; renumbered on install.
rev11 2026-10-31 06:40 PDT — a brief with status "dormant_prestyle" (tools/dormant_prestyle.py) does not count as "already
  briefed": `brief` writes a new, styled brief for that concept and replaces the dormant record. `render` already
  skipped non-ready briefs; `pending_fixes` already skipped variants with any fix_state (dormant included).
rev10 2026-10-31 05:30 PDT — race fix in `render`: 03-designs.json was rewritten after every render from the copy loaded
  at the start of the run, so every BENCH decision Hov made during a render window was reverted (28/28 variants judged
  during the 10-29 window and 9/9 during the 10-31 window had to be judged again; reproduced with LENS 05:15).
  New renders are APPENDED and fixed originals PATCHED into a fresh read of the file under a lock (agents/queuefile.py).
  A fixed original is marked superseded only if its status is still "fix" when the render lands — if Hov re-decided it
  meanwhile, his decision stands. The in-memory `designs` is read-only after load.
rev7 2026-10-24 13:50 PDT — wait_for rides through a slow /history answer (ComfyUI can take >10 s to reply while it
  is loading 40 GB of weights or mid-step at 2048); a poll timeout/connection error is logged and retried until the
  overall --timeout, instead of marking the render failed while ComfyUI goes on to finish it (seen 2026-10-24 13:36:
  seed 1 "ReadTimeout", seed 2 then took 191 s because it queued behind seed 1).
rev6 2026-10-24 13:15 PDT — render at 2048 natively (square 2048x2048, portrait 1536x2048). Measured 2026-10-24: a 1328
  render enlarged by any upscaler (RealESRGAN x4plus / anime_6B / x4v3, or Lanczos) was not press-grade — the models
  invented texture, Lanczos was soft. A 2048 native render fits the EVO-X2 (llama down) and takes ~50 s vs 24 s; its
  2x Lanczos copy (4096 px, 13.7 in at 300 DPI) is press-grade. A design is NOT the same picture at another size
  (same seed, different composition), so the size is fixed here, before Hov approves anything. Timeout 900 s.
rev5 2026-10-24 00:15 PDT — reason needs_svg (Hov asks for a cut file) -> flat_rerender; STUDIO no longer hands back on its own
rev4 2026-10-23 22:45 PDT — flat finish actually flat:
  * the finish sentence leads the prompt for flat concepts (the model weighted the brief's "denim texture" over a
    "no texture" rule at the tail; Southern Glam rev3 traced to 2,452 paths)
  * the brief step gets a flat-specific rule: describe shapes, never materials or lighting
  * STUDIO rev2 can send a design back as a Fix with reason wrong_finish; fix_action keeps flip_finish for Hov's
    manual flips, and a new "flat_rerender" action re-renders with the strongest flat prompt
rev3 2026-10-23 06:40 PDT — the Fix loop (BENCH v2 decision model: Approve / Fix / Reject + reasons):
  * a design marked "fix" in BENCH is never lost. Reasons decide the action:
      text reasons (typo, broken_word, text_hidden, text_duplicated) -> RESEED with a stricter text clause
      look reasons (composition, color, too_busy, too_plain)          -> RESEED with Hov's note appended
      typeface                                                        -> RE-BRIEF this variant, note = lettering direction
      fit reasons (generic, off_brief, wrong_subject)                 -> RE-BRIEF this variant, new idea, note fed in
      wrong_finish                                                    -> flip flat/rich for this variant and reseed
    `brief` writes the re-briefs (text window); `render` renders every pending fix (image window).
    The new render carries fix_of=<original variant_id>; the original becomes "superseded".
  * lines are sanitized: leading/trailing punctuation stripped (the "Denim," comma), & and ' kept
  * every prompt now ends with: nothing may overlap or cover any letter; emblem text sits on the ring/banner only
rev2 2026-10-23 04:20 PDT — after the first two gate runs (Hov's decisions in out/design-decisions.jsonl):
  * text as explicit lines: brief gives "lines"; prompt states which words sit on which line, once.
    (rev1 broke "Cowgirl" across two lines on every seed; emblem printed the text twice)
  * finish per concept: keyword says svg / cut file / cricut / cut-ready -> "flat" (cuttable vector look);
    png / sublimation / dtf / everything else -> "rich" (shaded, the boot Hov approved)
  * --seeds N (default 2): N renders per variant; the seed changed quality, not the idea
  * --redo now writes NEW briefs; --reseed re-rolls an existing brief on purpose

Two phases, because the box has one memory pool and the two big models do not fit together
(measured 2026-10-22: llama-server 35 GB resident + Qwen-Image load peak 78 GB GTT = OOM):

  brief   TEXT WINDOW  — llama-server must be up. For each approved/starred concept, asks the LLM
                         for 4 design briefs (typographic / illustrative / emblem / wildcard).
                         Writes queue/02-briefs.json.
  render  IMAGE WINDOW — llama-server must be DOWN (FORGE refuses otherwise). Sends each brief
                         through ComfyUI (Qwen-Image 2512 BF16 + 4-step Lightning LoRA), pulls the
                         PNGs into out/designs/<concept_id>/, writes queue/03-designs.json for BENCH.

Usage (from ~/elanel-factory, venv active):
  python3 agents/forge.py brief                 # all approved/starred concepts without a brief
  python3 agents/forge.py brief --limit 1       # the gate test
  python3 agents/forge.py brief --redo          # NEW briefs for concepts that already have one
  python3 agents/forge.py render                # all briefs not yet rendered, 2 seeds per variant
  python3 agents/forge.py render --limit 1 --seeds 1
  python3 agents/forge.py render --variants typographic,emblem   # subset
  python3 agents/forge.py render --reseed --concept 2026-10-21-001 --variants illustrative --seeds 3

Reads:  queue/01-concepts.json, prompts/forge.md, prompts/forge-graph-qwen-image-4step.json, agents/warden.py
Writes: queue/02-briefs.json, queue/03-designs.json, out/designs/<concept_id>/*.png, out/forge-<date>.log
"""

import argparse
import json
import os
import random
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
PROMPTS = ROOT / "prompts"
DESIGNS = OUT / "designs"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from warden import BLOCKLIST, check_text, load_blocklist  # agents/warden.py
from queuefile import DesignsWriter, update_json          # agents/queuefile.py (rev10; update_json rev14)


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
COMFY_URL = os.environ.get("COMFY_URL", "http://localhost:8188").rstrip("/")

SIZES = {"square": (2048, 2048), "portrait": (1536, 2048)}   # rev6: native press resolution; multiples of 16
VARIANT_NAMES = ["typographic", "illustrative", "emblem", "wildcard"]
HOUSE_NAMES = ["words", "subject", "scene", "free"]                  # rev19: a house-look concept: 4 ideas, one style
FLAT_WORDS = ("svg", "cut file", "cut files", "cricut", "silhouette", "laser", "dxf", "cut-ready", "cutting")
CUT_WORDS = ("cut file", "cut files", "cricut", "silhouette", "laser", "dxf", "cut-ready", "cutting")   # rev20: the keyword asks for a cut file
CUT_FILES = os.environ.get("FORGE_CUT_FILES", "off").lower() == "on"   # rev20 (Hov 2026-11-06): off; "on" restores rev19

FINISH = {
    "rich": "Print-ready: full color is allowed, including gradients, glows, soft shadows, painterly or photographic rendering. The subject is isolated with clean edges, nothing thinner than a pencil line, and no text other than the specified words.",   # rev8: the look comes from the assigned style
    "flat": "Flat vector cut-file artwork, like a vinyl decal or a paper cutout: solid single-color fills only, no shading, no gradients, no texture, no fabric, no highlights, no drop shadows, bold uniform outlines, 3 to 4 colors total, every shape a clean closed region.",
}
FLAT_STRICT = "Simplify further: fewer, larger shapes; no stitching, no dots, no grain, no small decorations; every element must be cuttable from a single sheet of vinyl."
TEXT_GUARD = "No element of the illustration may overlap, touch or cover any letter; every letter is fully visible."
EMBLEM_GUARD = "In an emblem the words sit on the ring or banner only; the center holds the icon, never the words."
STRICT_TEXT = "Render the text exactly as specified and nowhere else; do not add, repeat, abbreviate or decorate the words."

# BENCH reason code -> FORGE action
RESEED_TEXT = {"typo", "broken_word", "text_hidden", "text_duplicated"}
RESEED_LOOK = {"composition", "color", "too_busy", "too_plain"}
REBRIEF = {"typeface", "generic", "off_brief", "wrong_subject"}
FLIP_FINISH = {"wrong_finish"}
NEEDS_SVG = {"needs_svg"}


def fix_action(reasons: list[str], note: str = "") -> str:
    r = set(reasons or [])
    if not CUT_FILES: r -= NEEDS_SVG | FLIP_FINISH                          # rev20: no flat re-renders while cut files are off
    if r & NEEDS_SVG: return "flat_rerender"                                     # Hov wants the cut file: same idea, flatter
    if r & REBRIEF: return "rebrief"
    if r & FLIP_FINISH and note.startswith("STUDIO:"): return "flat_rerender"   # legacy STUDIO rev2 hand-backs
    if r & FLIP_FINISH: return "flip_finish"
    if r & RESEED_TEXT: return "reseed_text"
    return "reseed"


def finish_for(c: dict) -> str:
    kw = (c.get("keyword") or "").lower()
    return "flat" if CUT_FILES and any(w in kw for w in FLAT_WORDS) else "rich"   # rev20


def text_clause(lines: list[str]) -> str:
    """Spell out the lettering so the model cannot pick its own breaks or repeat the words."""
    lines = [l.strip() for l in lines if l and l.strip()]
    if not lines:
        return "No text anywhere in the image."
    if len(lines) == 1:
        return f'The only text is "{lines[0]}" written once on a single line with no punctuation marks, spelled exactly.'   # rev9b
    spelled = " then ".join(f'"{l}" on line {i+1}' for i, l in enumerate(lines))   # rev9b: never punctuation right after a closing quote (the model rendered it: "Merry,")
    return f"The only text is {spelled} and nothing else: each word whole on its line, written once, spelled exactly, with no commas or other punctuation marks."


# ---------------------------------------------------------------- brief schema
class Variant(BaseModel):
    name: str
    style: str = Field(min_length=3, max_length=80)
    style_id: str = ""                                   # rev8: id from prompts/styles.yaml
    lines: list[str] = Field(default_factory=list, max_length=4)
    aspect: str = "square"
    prompt: str = Field(min_length=40, max_length=1200)

    @property
    def text(self) -> str:
        return " ".join(l.strip() for l in self.lines if l.strip())

    @field_validator("lines")
    @classmethod
    def lines_ok(cls, v):
        out = []
        for l in v:
            l = " ".join(str(l).split()).strip(" .,;:!?-–—\"“”")   # the "Denim," comma; keep & and '
            if len(l) > 24:
                raise ValueError(f"line '{l}' is over 24 characters; long lines render badly")
            if l: out.append(l)
        return out

    @field_validator("name")
    @classmethod
    def name_ok(cls, v):
        v = v.strip().lower()
        if v not in VARIANT_NAMES + HOUSE_NAMES and not re.fullmatch(r"piece_\d{2}", v):   # rev9: pack pieces; rev19: house names
            raise ValueError(f"variant name must be one of {VARIANT_NAMES}, {HOUSE_NAMES} or piece_NN")
        return v

    @field_validator("aspect")
    @classmethod
    def aspect_ok(cls, v):
        v = v.strip().lower()
        if v not in SIZES:
            raise ValueError(f"aspect must be one of {list(SIZES)}")
        return v


class Brief(BaseModel):
    concept_summary: str = Field(min_length=10)
    variants: list[Variant] = Field(min_length=1, max_length=40)   # rev9: 4 angles, or up to 40 pack pieces

    @field_validator("variants")
    @classmethod
    def distinct(cls, v):
        names = [x.name for x in v]
        if names and all(n.startswith("piece_") for n in names):      # rev9: pack brief — distinct piece names, count checked in write_brief
            if len(set(names)) != len(names):
                raise ValueError(f"duplicate piece names: {names}")
            return v
        if sorted(names) not in (sorted(VARIANT_NAMES), sorted(HOUSE_NAMES)):   # rev19
            raise ValueError(f"need exactly one of each: {VARIANT_NAMES} (or {HOUSE_NAMES} for a house look), got {names}")
        return v


# ---------------------------------------------------------------- shared
def logger(name):
    OUT.mkdir(exist_ok=True)
    f = open(OUT / f"forge-{datetime.now():%Y-%m-%d}.log", "a")
    def log(s):
        print(s); f.write(s + "\n"); f.flush()
    return log


def read_json(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def write_json(p: Path, data):
    tmp = p.with_suffix(".tmp"); tmp.write_text(json.dumps(data, indent=2)); tmp.replace(p)


def llama_up(timeout=2.0) -> bool:
    try:
        httpx.get(f"{LLM_BASE_URL}/models", timeout=timeout).raise_for_status(); return True
    except Exception:
        return False


def comfy_up(timeout=3.0) -> bool:
    try:
        httpx.get(f"{COMFY_URL}/system_stats", timeout=timeout).raise_for_status(); return True
    except Exception:
        return False


# ---------------------------------------------------------------- brief (text window)
def call_llm(system, user, reasoning_budget, log):
    body = {"model": LLM_MODEL, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": 8000, "temperature": 0.8, "response_format": {"type": "json_object"}}
    if reasoning_budget is not None:
        # llama.cpp server (verified in tools/server/server-common.cpp, 2026-10-22): per-request thinking is
        # enabled with chat_template_kwargs.enable_thinking and capped with reasoning_budget_tokens.
        body["chat_template_kwargs"] = {"enable_thinking": True}
        body["reasoning_budget_tokens"] = reasoning_budget
    t0 = time.time()
    with httpx.Client(timeout=300) as s:
        r = s.post(f"{LLM_BASE_URL}/chat/completions", json=body)
    r.raise_for_status()
    d = r.json(); msg = d["choices"][0]["message"]
    log(f"    llm {time.time()-t0:.1f}s tokens_out={d.get('usage',{}).get('completion_tokens')} reasoning_chars={len(msg.get('reasoning_content') or '')} finish={d['choices'][0].get('finish_reason')}")
    return (msg.get("content") or "").strip()


def extract_json(text):
    import re
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m: raise
        return json.loads(m.group(0))


# ---------------------------------------------------------------- rev8: style bank
import yaml as _yaml
import re
SLOT_LEAD = {"typographic": "lettering", "illustrative": "illustration", "emblem": "emblem", "wildcard": None}
_STYLES = None
_ECHO_PATTERNS = [
    r",?\s*(?:rendered |drawn |done )?in (?:a )?screen[- ]print(?:ed)? illustration style(?: with clean shading and highlights)?(?:,? bold outlines)?(?:,? 4 to 6 colors)?",
    r",?\s*screen[- ]print illustration style with clean shading and highlights,? bold outlines,? 4 to 6 colors",
]

def load_styles():
    global _STYLES
    if _STYLES is None:
        _STYLES = _yaml.safe_load((PROMPTS / "styles.yaml").read_text())["styles"]
    return _STYLES

def strip_finish_echo(prompt: str) -> str:
    """Remove the old finish sentence the brief model kept copying into its own prompt (every render looked the same)."""
    out = prompt
    for pat in _ECHO_PATTERNS:
        out = re.sub(pat, "", out, flags=re.I)
    return re.sub(r"\s{2,}", " ", out).strip(" ,")

def _usage_file():
    return OUT / f"style-usage-{datetime.now():%Y-%m-%d}.json"

def _load_usage():
    p = _usage_file()
    try: return json.loads(p.read_text())
    except Exception: return {}

def _theme_text(c) -> str:
    return " ".join([c.get("keyword", ""), c.get("niche", ""), " ".join((c.get("tag_bank") or [])[:15])]).lower()

def niche_style_prefs(niche: str):
    """(prefer:set, avoid:set) from '#@styles prefer:' / '#@styles avoid:' lines in seeds/<niche>.txt. rev12"""
    prefer, avoid = set(), set()
    f = ROOT / "seeds" / f"{niche}.txt"
    if f.exists():
        for line in f.read_text().splitlines():
            m = re.match(r"\s*#\s*@styles\s+(prefer|avoid)\s*:\s*(.*)$", line, re.I)
            if m:
                ids = {x.strip() for x in m.group(2).split(",") if x.strip()}
                (prefer if m.group(1).lower() == "prefer" else avoid).update(ids)
    return prefer, avoid


def house_styles(niche: str) -> list:
    """The niche's house look: '#@styles house: a, b' in seeds/<niche>.txt, 1 or 2 style ids in order. Empty = no house look. rev19
    With a house look every variant of a concept is drawn in ONE of these styles; the four variants differ by idea, not by look."""
    f = ROOT / "seeds" / f"{niche}.txt"
    if not f.exists():
        return []
    for line in f.read_text().splitlines():
        m = re.match(r"\s*#\s*@styles\s+house\s*:\s*(.*)$", line, re.I)
        if m:
            return [x.strip() for x in m.group(1).split(",") if x.strip()]
    return []


def strict_styles(niche: str) -> set:
    """The only styles a niche may use when its seed file has a '#@styles strict' line: its prefer list. Empty = not strict. rev18"""
    house = house_styles(niche)                                          # rev19: a house look is the strictest list
    if house:
        return set(house)
    f = ROOT / "seeds" / f"{niche}.txt"
    if not f.exists() or not re.search(r"(?mi)^\s*#\s*@styles\s+strict\s*$", f.read_text()):
        return set()
    prefer, avoid = niche_style_prefs(niche)
    return prefer - avoid


def strict_stale(briefs) -> set:
    """Concepts whose waiting brief has a style off the strict list and none of it rendered: brief re-does these. rev18"""
    rendered = {v.get("brief_at") for d in read_json(QUEUE / "03-designs.json", {"designs": []})["designs"] for v in d.get("variants", [])}
    stale = set()
    for b in briefs:
        strict = strict_styles(b.get("niche", "default"))
        off_list = strict and {v.get("style_id") for v in b.get("variants", [])} - strict
        flat_left = not CUT_FILES and b.get("finish") == "flat" and not is_cut(b)     # rev20: drawn flat for a cut file no longer made
        if (off_list or flat_left) and b.get("status") == "ready" and b.get("kind") != "fix" and b.get("briefed_at") not in rendered:
            stale.add(b["concept_id"])
    return stale


def pick_styles(c, rng=None):
    """Four styles for one concept: one per lead slot + a wildcard from the whole bank.
    slot weight = (1 + 4 * theme hits) / (1 + uses tonight); wildcard = 1 / (1 + uses); finish-filtered; no style twice in one concept;
    text quota: at least one pick has text_role support/none (the wildcard is swapped if needed)."""
    rng = rng or random
    styles = load_styles(); usage = _load_usage(); fin = finish_for(c); text = _theme_text(c)
    listed = [s for s in styles if s["id"] in house_styles(c.get("niche", "default"))]   # rev19: one look per concept, four ideas
    if listed:
        fits = [s for s in listed if fin in s.get("finish", [])] or listed
        key = lambda s: f"house:{c.get('niche', 'default')}:{fin}:{s['id']}"   # counted per niche and finish, so the two alternate
        low = min(usage.get(key(s), 0) for s in fits)
        s = rng.choice([x for x in fits if usage.get(key(x), 0) == low])
        usage[key(s)] = low + 1; usage[s["id"]] = usage.get(s["id"], 0) + 1
        try: _usage_file().write_text(json.dumps(usage, indent=1))
        except Exception: pass
        return {name: s for name in HOUSE_NAMES}
    def hits(s):
        return sum(1 for t in s.get("themes", []) if re.search(r"\b" + re.escape(t.lower()) + r"s?\b", text))
    prefer, avoid = niche_style_prefs(c.get("niche", "default"))       # rev12: Hov's taste per niche
    def weight(s, themed=True):
        # slots: 5x per theme hit so a wedding concept mostly draws wedding styles; wildcard: pure least-recently-used (the surprise slot)
        w = ((1.0 + 4.0 * hits(s)) if themed else 1.0) / (1.0 + usage.get(s["id"], 0))
        return w * (8.0 if (themed and s["id"] in prefer) else 1.0)
    pool = [s for s in styles if fin in s.get("finish", []) and s["id"] not in avoid]
    strict = strict_styles(c.get("niche", "default"))                  # rev18: every slot, wildcard included
    if strict:
        listed = [s for s in styles if s["id"] in strict]
        fits = [s for s in listed if fin in s.get("finish", [])]
        pool = (fits if len(fits) >= 4 else listed) or pool              # too few for this finish: the list wins over the finish tag
    picks, used = {}, set()
    for slot in ("typographic", "illustrative", "emblem", "wildcard"):
        lead = SLOT_LEAD[slot]
        cands = [s for s in pool if s["id"] not in used and (lead is None or s["lead"] == lead)]
        if not cands:
            cands = [s for s in pool if s["id"] not in used] or pool
        ws = [weight(s, themed=(lead is not None)) for s in cands]
        s = rng.choices(cands, weights=ws, k=1)[0]
        picks[slot] = s; used.add(s["id"])
    if all(p.get("text_role", "lead") == "lead" for p in picks.values()):
        alt = [s for s in pool if s["id"] not in used and s.get("text_role", "lead") != "lead"]
        if alt:
            s = rng.choices(alt, weights=[weight(x) for x in alt], k=1)[0]
            used.discard(picks["wildcard"]["id"]); picks["wildcard"] = s; used.add(s["id"])
    for s in picks.values():
        usage[s["id"]] = usage.get(s["id"], 0) + 1
    try: _usage_file().write_text(json.dumps(usage, indent=1))
    except Exception: pass
    return picks

def styles_block(picks):
    return [{"slot": slot, "style_id": s["id"], "lead": s["lead"], "text_role": s.get("text_role", "lead"),
             "art_direction": s["art_direction"], "palette_hint": s.get("palette_hint", "choose from the subject")}
            for slot, s in picks.items()]


# ---------------------------------------------------------------- rev9: packs
PACK_WORDS = ("bundle", "pack", "clipart", "clip art", "elements", "set", "collection")
TEXT_PACK_WORDS = ("svg", "quote", "quotes", "saying", "sayings", "shirt design", "t-shirt design", "tee design")
ELEMENT_WORDS = ("clipart", "clip art", "elements", "element")
PACK_SYSTEM_SUFFIX = """

This is a PACK brief. Return the same JSON shape, but "variants" holds exactly {n} entries named "piece_01" through "piece_{n:02d}".
ALL pieces share the ONE style given in the input ("pack_style") and one palette, so the pack looks like a matched set.
Each piece is a DIFFERENT subject (for clipart/element packs) or a DIFFERENT short saying (for text packs); no two pieces alike;
vary composition and scale. A piece that needs no words has "lines": []. Set "style_id" on every piece to the given style_id."""

HOUSE_SYSTEM_SUFFIX = """

This niche has a HOUSE LOOK, and it replaces the four angles above. All 4 variants use the ONE style given under "styles" (same style_id,
same techniques, one palette), so they look like one shop made them. They differ by IDEA, not by look. Name them exactly:
1. "words": the phrase is the design; lettering in the house style, with at most a few small accents from the concept.
2. "subject": one central subject from the concept (a character, animal or object), large; the words small beneath it, or no words.
3. "scene": that subject doing something in a small, simple vignette, with the words worked into the composition.
4. "free": the next idea a top seller in this niche would make, still in the house style.
No badge, crest, seal, patch or emblem unless the house style itself is an emblem style. Use the JSON shape above with these four names."""

def is_pack(c) -> bool:
    k = (c.get("keyword") or "").lower()
    return bool(c.get("pack")) or any(re.search(r"\b" + re.escape(w) + r"s?\b", k) for w in PACK_WORDS)

def is_cut(c) -> bool:
    """rev20: the keyword asks for a cut file (cricut, silhouette, laser, dxf, cut file)."""
    k = (c.get("keyword") or "").lower()
    return any(w in k for w in CUT_WORDS)

def active_niche(niche) -> bool:
    """Hov 2026-11-03: a niche is active when it has a seed file and a phrases file. rev16"""
    return (ROOT / "seeds" / f"{niche}.txt").exists() and (ROOT / "seeds" / "phrases" / f"{niche}-phrases.txt").exists()

def not_listable(c, status=None) -> str:
    """Why this concept or brief can't become a listing today; "" if it can. status: the concept's status, when the caller has it. rev16"""
    if status is not None and status not in ("approved", "hov_star"): return f"concept {status or 'missing'}"
    if c.get("digital") is not True: return "physical"
    if is_pack(c): return "pack"
    if not CUT_FILES and is_cut(c): return "cut file (off)"                  # rev20
    if not CUT_FILES and c.get("finish") == "flat": return "flat brief (re-brief)"   # rev20: a brief, not a concept
    niche = c.get("niche", "default")
    if not active_niche(niche): return f"inactive niche {niche}"
    strict = strict_styles(niche)                                        # rev18: a brief picked before the list
    return "style outside strict list" if strict and {v.get("style_id") for v in c.get("variants", [])} - strict else ""

def pack_size(c) -> int:
    if c.get("pack_size"): return int(c["pack_size"])
    k = (c.get("keyword") or "").lower()
    return 16 if any(w in k for w in ELEMENT_WORDS) else 10

def pack_style_for(c, picks):
    k = (c.get("keyword") or "").lower()
    slot = "typographic" if any(w in k for w in TEXT_PACK_WORDS) else "illustrative"
    return picks.get(slot) or next(iter(picks.values()))               # rev19: house picks have no slots

def pack_user_prompt(c, entries, style, n):
    clean_tags = [t for t in (c.get("tag_bank") or []) if not check_text(t, entries)]
    k = (c.get("keyword") or "").lower()
    kind = "text pack: each piece is a different short saying (2 to 6 words) that buyers of this keyword would wear or cut" \
        if any(w in k for w in TEXT_PACK_WORDS) else \
        "element pack: each piece is a different single subject or motif for this theme; most pieces have no words, a few may carry one short word"
    return json.dumps({
        "mode": "pack", "pieces": n, "pack_kind": kind,
        "keyword": c["keyword"],
        "sold_as": "digital download (SVG/PNG files)" if c.get("digital", True) else "printed on garments (DTF transfer)",
        "price_target_usd": c.get("price_target"),
        "what_buyers_search": clean_tags[:15],
        "niche": c.get("niche", "default"),
        "finish": finish_for(c),
        "finish_rule": FINISH[finish_for(c)] + (" BRIEF RULE FOR FLAT: describe SHAPES and LETTERING only. Never name a material, fabric, texture, lighting or surface." if finish_for(c) == "flat" else ""),
        "pack_style": {"style_id": style["id"], "lead": style["lead"], "text_role": style.get("text_role", "lead"),
                       "art_direction": style["art_direction"], "palette_hint": style.get("palette_hint", "choose one palette and keep it for every piece")},
        "pack_rule": "One style, one palette, " + str(n) + " distinct pieces. Name the pieces piece_01.. in order. Pieces must read as a matched set at thumbnail size.",
        "text_options": text_options(c)[0],
        "text_rule": text_rule(*text_options(c)) + " In a pack, pieces without a fitting phrase carry no text.",
    }, indent=2)


# ---------------------------------------------------------------- rev10: text control
BANNED_TEXT_WORDS = ("hat", "hats", "cap", "caps", "shirt", "shirts", "tee", "tees", "t-shirt", "sweatshirt", "sweatshirts",
                     "hoodie", "hoodies", "crewneck", "svg", "png", "dtf", "pdf", "jpg", "bundle", "bundles", "pack", "clipart",
                     "design", "designs", "custom", "personalized", "personalised", "template", "file", "files", "sublimation",
                     "cricut", "cut", "printable", "digital", "download", "transfer", "mockup")
_PHRASES_DIR = ROOT / "seeds" / "phrases"

def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9&' ]+", " ", (s or "").lower()).split())

def banned_in(text: str) -> list:
    t = _norm(text)
    return [w for w in BANNED_TEXT_WORDS if re.search(r"\b" + re.escape(w) + r"\b", t)]

def text_options(c) -> tuple:
    """(phrases, source). Hov's card phrases override the niche bank; banned or over-long phrases are dropped."""
    def clean(lst):
        out = []
        for p in lst or []:
            p = " ".join(str(p).split()).strip()
            if p and not p.startswith("#") and not banned_in(p) and len(p) <= 48 and p not in out:
                out.append(p)
        return out
    hov = clean(c.get("phrases"))
    if hov:
        return hov, "hov"
    niche = c.get('niche', 'default')                          # phrase banks: <niche>-phrases.txt (old <niche>.txt still read)
    f = next((p for p in (_PHRASES_DIR / f"{niche}-phrases.txt", _PHRASES_DIR / f"{niche}.txt") if p.exists()), _PHRASES_DIR / f"{niche}-phrases.txt")
    if f.exists():
        bank = clean(f.read_text().splitlines())
        if bank:
            kw = _norm(c.get("keyword", "")); kwset = set(kw.split())
            # rev13: ignore words the whole niche shares (niche name, or in >= 20% of the bank); they rank nothing
            words = [set(_norm(p).split()) for p in bank]
            shared = set(_norm(niche.replace("-", " ")).split()) | {w for w in kwset if sum(w in ws for ws in words) >= len(bank) / 5}
            kwset -= shared
            # prefer phrases sharing a word with the keyword, then the rest; cap what the model sees
            bank.sort(key=lambda p: -len(kwset & set(_norm(p).split())))
            return bank[:24], "bank"
    return [], ("model" if os.environ.get("FORGE_TEXT_FALLBACK", "model") != "none" else "none")

def text_rule(opts, source) -> str:
    base = ("The keyword and the tags describe the PRODUCT a buyer searches for; they are never the text on the design. "
            "Never render product or format words (hat, shirt, svg, png, bundle, custom, personalized, design, template, file). ")
    if opts:
        return base + ("Every variant that carries text must use ONE phrase from text_options exactly as written (you may split it "
                       "across lines at word boundaries; do not change, add or drop words). Use a different phrase per variant where "
                       "possible. A variant may also carry no text (lines: []).")
    if source == "none":
        return base + "No phrases are available: every variant has \"lines\": [] and no text at all."
    return base + ("Write short words a buyer would actually wear (2 to 5 words): a saying, a joke, a name-style line or a date "
                   "line that fits the theme. If nothing good fits, use lines: [].")

def check_text_choice(variants, opts, source) -> str:
    """'' if every variant's text is allowed, else an error for the retry message."""
    allowed = {_norm(p) for p in opts}
    for v in variants:
        t = " ".join(v.lines)
        if not t.strip():
            continue
        bad = banned_in(t)
        if bad:
            return f"variant {v.name} renders product word(s) {bad} as text: '{t}'. Use a buyer phrase or no text."
        if opts and _norm(t) not in allowed:
            return f"variant {v.name} text '{t}' is not one of text_options; use one exactly or no text."
        if source == "none":
            return f"variant {v.name} has text '{t}' but no text is allowed; set lines: []."
    texts = [_norm(" ".join(v.lines)) for v in variants if " ".join(v.lines).strip()]   # rev17
    dupes = sorted({t for t in texts if texts.count(t) > 1})
    if dupes and (not opts or len(allowed) >= len(texts)):
        return f"phrase repeated across variants: {dupes}. Use a different phrase for each variant."
    return ""

_FAKE_ALPHA = re.compile(r",?\s*\b(?:on a |with a |against a )?(?:transparent|checkerboard|checkered|transparency)\b(?: background| grid| pattern)?", re.I)
def strip_fake_alpha(prompt: str) -> str:
    return re.sub(r"\s{2,}", " ", _FAKE_ALPHA.sub("", prompt)).strip(" ,")


def brief_user_prompt(c, entries, picks=None):
    clean_tags = [t for t in (c.get("tag_bank") or []) if not check_text(t, entries)]
    return json.dumps({
        "keyword": c["keyword"],
        "sold_as": "digital download (SVG/PNG files)" if c.get("digital", True) else "printed on garments (DTF transfer)",
        "price_target_usd": c.get("price_target"),
        "what_buyers_search": clean_tags[:15],
        "niche": c.get("niche", "default"),
        "finish": finish_for(c),
        "finish_rule": FINISH[finish_for(c)] + (" BRIEF RULE FOR FLAT: describe SHAPES and LETTERING only. Never name a material, fabric, texture, lighting or surface (no denim, leather, wood, glitter, pearls with highlights, stitching, grain, embossing, metallic). Pearls become plain circles; denim becomes a solid blue shape." if finish_for(c) == "flat" else ""),
        "styles": styles_block(picks) if picks else [],
        "text_options": text_options(c)[0],
        "text_rule": text_rule(*text_options(c)),
        "style_rule": "Each slot above names the STYLE for that variant. Write the variant in that style: use its techniques and vocabulary in the prompt, treat palette_hint as a starting point you may extend or replace, and copy its style_id into the variant. Never fall back to a generic badge, default type or the same look as another variant. The variant whose text_role is support or none lets the image lead with little or no text.",
    }, indent=2)


def write_brief(c, entries, reasoning_budget, log):
    system = (PROMPTS / "forge.md").read_text()
    picks = pick_styles(c)
    pack_n = pack_size(c) if is_pack(c) else 0           # rev9
    pack_style = pack_style_for(c, picks) if pack_n else None
    house = bool(house_styles(c.get("niche", "default"))) and not pack_n   # rev19
    if pack_n:
        system += PACK_SYSTEM_SUFFIX.format(n=pack_n)
        user = pack_user_prompt(c, entries, pack_style, pack_n)
    else:
        if house: system += HOUSE_SYSTEM_SUFFIX
        user = brief_user_prompt(c, entries, picks)
    allowed = {h["phrase"] for h in check_text(c.get("keyword", ""), entries)}
    err = ""
    for attempt in (1, 2):
        raw = call_llm(system, user if attempt == 1 else user + f"\n\nYour previous output failed validation: {err}\nReturn corrected JSON only.", reasoning_budget, log)
        try:
            data = extract_json(raw)
            if pack_n:                                              # rev9: pieces are named by position, whatever the model called them
                for i, pv in enumerate(data.get("variants") or []):
                    if isinstance(pv, dict): pv["name"] = f"piece_{i+1:02d}"
            b = Brief(**data)
        except (ValidationError, json.JSONDecodeError, TypeError) as e:
            err = str(e)[:500]; log(f"    attempt {attempt} failed: {err.splitlines()[0]}"); continue
        # WARDEN recheck on the prompts and rendered text (same rule as SCRIBE: keyword phrases are allowed)
        bad = []
        for v in b.variants:
            for h in check_text(v.prompt + " " + v.text, entries):
                if h["phrase"] not in allowed:
                    bad.append(f"'{h['phrase']}' in {v.name}")
        if bad:
            err = "blocklist phrase in brief: " + "; ".join(bad); log(f"    attempt {attempt} WARDEN: {err}"); continue
        opts, tsrc = text_options(c)                                    # rev10: text must come from the allowed source
        terr = check_text_choice(b.variants, opts, tsrc)
        if terr:
            err = "text: " + terr; log(f"    attempt {attempt} {err}"); continue
        if house and sorted(v.name for v in b.variants) != sorted(HOUSE_NAMES):   # rev19
            err = f"house look: name the variants exactly {HOUSE_NAMES}"; log(f"    attempt {attempt} {err}"); continue
        if pack_n and len(b.variants) < max(4, int(pack_n * 0.75)):
            err = f"pack needs {pack_n} pieces, got {len(b.variants)}"; log(f"    attempt {attempt} {err}"); continue
        valid_ids = {s["id"] for s in load_styles()}
        for v in b.variants:                                   # rev8: stamp the assigned style, strip echoed finish text
            if pack_n:
                v.style_id = pack_style["id"]                   # rev9: one style per pack, no matter what the model echoed
            elif house or v.style_id not in valid_ids:             # rev19: a house brief always carries its one style
                v.style_id = (picks.get(v.name) or picks.get("wildcard") or next(iter(picks.values())))["id"]
            v.prompt = strip_fake_alpha(strip_finish_echo(v.prompt))
        b._text_source = tsrc
        return b, ""
    return None, err


FIX_SYSTEM_SUFFIX = """

This is a FIX request for ONE variant that Hov (the owner) judged in review. Return the same JSON shape but with exactly one
variant, named as requested. Hov's reasons and note are in the input; treat the note as art direction from the client."""


def pending_fixes(designs):
    """(concept_rec, variant) pairs marked fix in BENCH and not yet worked."""
    out = []
    for c in designs.get("designs", []):
        for v in c.get("variants", []):
            if v.get("status") == "fix" and not v.get("fix_state") and v.get("made_by") != "typeset":   # rev21
                out.append((c, v))
    return out


def rebrief_fixes(args, entries, log):
    """Text window: write a one-variant re-brief for each fix whose reasons need a new idea."""
    dp = QUEUE / "03-designs.json"
    designs = read_json(dp, {"generated": None, "designs": []})
    bp = QUEUE / "02-briefs.json"
    briefs = read_json(bp, {"generated": None, "briefs": []})
    concepts = {c["concept_id"]: c for c in read_json(QUEUE / "01-concepts.json", {"queue": []})["queue"]}
    todo = [(c, v) for c, v in pending_fixes(designs) if fix_action(v.get("reasons"), v.get("note", "")) == "rebrief"]
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        return 0
    log(f"  fix re-briefs: {len(todo)}")
    n = 0
    w = DesignsWriter(dp)                  # rev14: fix_state is patched into a fresh locked read, never the copy loaded above
    new_briefs = []
    for c, v in todo:
        still = {"status": "fix", "decided_at": v.get("decided_at")}   # rev14: skip if Hov re-decided while the model worked
        concept = concepts.get(c["concept_id"], {"keyword": c["keyword"], "tag_bank": [], "digital": c.get("digital", True)})
        system = (PROMPTS / "forge.md").read_text() + FIX_SYSTEM_SUFFIX
        hs = [s for s in load_styles() if s["id"] == v.get("style_id") and s["id"] in house_styles(c.get("niche", "default"))]   # rev19: a house fix keeps its look
        user = json.dumps({**json.loads(brief_user_prompt(concept, entries, {v["name"]: hs[0]} if hs else None)),
                           "fix_request": {"variant": v["name"], "previous_style": v.get("style"), "previous_lines": v.get("lines", []),
                                           "hov_reasons": v.get("reasons", []), "hov_note": v.get("note", "")}}, indent=2)
        allowed = {h["phrase"] for h in check_text(concept.get("keyword", ""), entries)}
        err, nv = "", None
        for attempt in (1, 2):
            raw = call_llm(system, user if attempt == 1 else user + f"\n\nYour previous output failed validation: {err}\nReturn corrected JSON only.", args.reasoning, log)
            try:
                obj = extract_json(raw)
                vs = obj.get("variants") or []
                if len(vs) != 1: raise ValueError(f"need exactly 1 variant, got {len(vs)}")
                vs[0]["name"] = v["name"]
                nv = Variant(**vs[0])
                if hs: nv.style_id = hs[0]["id"]
                bad = [h["phrase"] for h in check_text(nv.prompt + " " + nv.text, entries) if h["phrase"] not in allowed]
                if bad: raise ValueError("blocklist phrase in brief: " + ", ".join(bad))
                break
            except (ValidationError, json.JSONDecodeError, TypeError, ValueError) as e:
                err = str(e)[:400]; nv = None; log(f"    attempt {attempt} failed: {err.splitlines()[0]}")
        if not nv:
            w.patch(c["concept_id"], v["variant_id"], fix_state={"action": "rebrief", "status": "needs_brief", "error": err}, __if__=still)
            continue
        rec = {"concept_id": c["concept_id"], "keyword": c["keyword"], "niche": c.get("niche", "default"), "digital": c.get("digital", True),
               "kind": "fix", "fix_of": v["variant_id"], "concept_summary": c.get("concept_summary", ""),
               "finish": v.get("finish") or finish_for(concept), "briefed_at": datetime.now().isoformat(timespec="seconds"),
               "variants": [nv.model_dump()], "status": "ready"}
        new_briefs.append(rec)
        w.patch(c["concept_id"], v["variant_id"], fix_state={"action": "rebrief", "status": "briefed", "brief_at": rec["briefed_at"]}, __if__=still)
        log(f"    {c['concept_id']} {v['name']:<12} re-briefed: {nv.style}  lines={nv.lines}"); n += 1

    def add(b):                            # rev14: append to a fresh locked read of 02-briefs.json
        b["briefs"].extend(new_briefs); b["generated"] = datetime.now().isoformat(timespec="minutes")
    if new_briefs:
        update_json(bp, {"generated": None, "briefs": []}, add)
    st = w.flush()
    if st.get("skipped_condition"):
        log(f"    {st['skipped_condition']} fix(es) re-decided in BENCH during the re-brief: left as Hov set them")
    return n


def cmd_brief(args):
    log = logger("brief")
    if not llama_up():
        sys.exit(f"llama-server not reachable at {LLM_BASE_URL}. Start it: systemctl --user start llama-server")
    entries = load_blocklist(BLOCKLIST)
    nfix = rebrief_fixes(args, entries, log)
    concepts = read_json(QUEUE / "01-concepts.json", {"queue": []})["queue"]
    want = set(args.statuses.split(","))
    todo = [c for c in concepts if c.get("status") in want]
    bp = QUEUE / "02-briefs.json"
    briefs = read_json(bp, {"generated": None, "briefs": []})
    done = {b["concept_id"] for b in briefs["briefs"] if b.get("status") != "dormant_prestyle"}   # rev11: a dormant brief does not count as briefed
    if not args.redo:
        stale = strict_stale(briefs["briefs"])                           # rev18
        if stale: log(f"  {len(stale)} waiting brief(s) use a style off their strict list or the old flat look: re-briefing")
        todo = [c for c in todo if c["concept_id"] not in done or c["concept_id"] in stale]
    if not (getattr(args, "concept", "") or getattr(args, "all", False)):     # rev16
        held = {}
        for c in todo:
            why = not_listable(c)
            if why: held[why] = held.get(why, 0) + 1
        todo = [c for c in todo if not not_listable(c)]
        if held: log(f"  held back, can't list yet: {held}")
    if args.limit:
        todo = todo[: args.limit]
    if getattr(args, "concept", ""): todo = [c for c in todo if c["concept_id"] == args.concept]   # rev9
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] FORGE brief: {len(todo)} concept(s) + {nfix} fix re-brief(s)  model={LLM_MODEL}  reasoning={'server default' if args.reasoning is None else args.reasoning}")
    if not todo:
        log("no new concepts to brief (approve concepts in BENCH, or --redo)"); return
    ok = fail = 0
    for c in todo:
        log(f"  {c['concept_id']}  {c['keyword']}")
        b, err = write_brief(c, entries, args.reasoning, log)
        rec = {"concept_id": c["concept_id"], "keyword": c["keyword"], "niche": c.get("niche", "default"),
               "digital": c.get("digital", True), "briefed_at": datetime.now().isoformat(timespec="seconds")}
        if b:
            rec.update(b.model_dump()); rec["finish"] = finish_for(c); rec["status"] = "ready"; ok += 1
            rec["pack"] = is_pack(c); rec["pack_size"] = pack_size(c) if rec["pack"] else 0   # rev9
            rec["text_source"] = getattr(b, "_text_source", "model")                            # rev10
            for v in b.variants:
                log(f"    {v.name:<12} [{v.style_id}] {v.style}  lines={v.lines}  aspect={v.aspect}")
        else:
            rec.update({"status": "needs_brief", "error": err}); fail += 1; log("    PARKED needs_brief")
        def put(bf, rec=rec, cid=c["concept_id"]):   # rev14: replace this concept's brief in a fresh locked read
            bf["briefs"] = [x for x in bf["briefs"] if x["concept_id"] != cid or x.get("kind") == "fix"] + [rec]   # rev18: fix briefs stay
            bf["generated"] = datetime.now().isoformat(timespec="minutes")
        update_json(bp, {"generated": None, "briefs": []}, put)
    log(f"done: {ok} ready, {fail} parked -> {bp}")
    if ok:
        log("next: systemctl --user stop llama-server && python3 agents/forge.py render")


# ---------------------------------------------------------------- render (image window)
def load_graph():
    g = json.loads((PROMPTS / "forge-graph-qwen-image-4step.json").read_text())
    return {k: v for k, v in g.items() if not k.startswith("_")}


def submit(graph, client_id):
    r = httpx.post(f"{COMFY_URL}/prompt", json={"prompt": graph, "client_id": client_id}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"ComfyUI rejected graph: {r.text[:400]}")
    return r.json()["prompt_id"]


def wait_for(prompt_id, timeout, log):
    t0 = time.time(); slow = 0
    while time.time() - t0 < timeout:
        try:
            h = httpx.get(f"{COMFY_URL}/history/{prompt_id}", timeout=30).json()
        except (httpx.TimeoutException, httpx.TransportError) as e:
            slow += 1
            if slow == 1:
                log(f"    (ComfyUI slow to answer — {type(e).__name__}; still waiting, {int(time.time()-t0)}s so far)")
            time.sleep(5); continue
        if prompt_id in h:
            entry = h[prompt_id]
            st = entry.get("status") or {}
            if st.get("status_str") == "error":
                msgs = [m for m in st.get("messages", []) if m and m[0] == "execution_error"]
                raise RuntimeError(f"ComfyUI execution error: {json.dumps(msgs)[:400]}")
            if st.get("completed") or entry.get("outputs"):
                return entry["outputs"], time.time() - t0
        time.sleep(3)
    raise TimeoutError(f"ComfyUI did not finish {prompt_id} in {timeout}s")


def fetch_images(outputs, dest_dir: Path, stem: str):
    files = []
    for node_out in outputs.values():
        for im in node_out.get("images", []):
            if im.get("type") != "output":
                continue
            r = httpx.get(f"{COMFY_URL}/view", params={"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": "output"}, timeout=60)
            r.raise_for_status()
            dest_dir.mkdir(parents=True, exist_ok=True)
            p = dest_dir / f"{stem}.png"
            p.write_bytes(r.content); files.append(p)
    return files


def final_prompt(brief, v, extra: str = "") -> str:
    lines = v.get("lines") or ([v["text"]] if v.get("text") else [])
    finish = v.get("finish_override") or brief.get("finish") or "rich"
    # flat: the finish LEADS, because the model weights the opening of the prompt most
    vp = strip_fake_alpha(strip_finish_echo(v["prompt"]))   # rev10
    parts = [FINISH["flat"] + " Subject: " + vp] if finish == "flat" else [vp]
    parts.append(text_clause(lines))
    if lines:
        parts.append(TEXT_GUARD)
        if v.get("name") == "emblem":
            parts.append(EMBLEM_GUARD)
    if extra:
        parts.append(extra.strip())
    if finish != "flat":
        parts.append(FINISH[finish])
    parts.append("Isolated on a solid plain white background, centered, no mockup, no watermark, no checkerboard or transparency grid pattern.")   # rev10
    return " ".join(parts)


def render_variant(brief, v, log, timeout, seed=None, extra=""):
    g = load_graph()
    seed = seed or random.randrange(1, 2**53)
    w, h = SIZES[v["aspect"]]
    prompt = final_prompt(brief, v, extra)
    g["6"]["inputs"]["text"] = prompt
    g["3"]["inputs"]["seed"] = seed
    g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = w, h
    g["60"]["inputs"]["filename_prefix"] = f"forge/{brief['concept_id']}/{v['name']}"
    pid = submit(g, f"forge-{uuid.uuid4()}")
    outputs, secs = wait_for(pid, timeout, log)
    stem = f"{v['name']}-{seed}"
    files = fetch_images(outputs, DESIGNS / brief["concept_id"], stem)
    if not files:
        raise RuntimeError("ComfyUI finished but returned no output image")
    lines = v.get("lines") or ([v["text"]] if v.get("text") else [])
    return {"variant_id": f"{brief['concept_id']}-{v['name']}-{seed}", "name": v["name"], "style": v["style"], "style_id": v.get("style_id", ""),
            "text_source": brief.get("text_source", "") if (v.get("lines") or v.get("text")) else "none",   # rev10
            "text": " ".join(lines), "lines": lines, "finish": v.get("finish_override") or brief.get("finish", "rich"),
            "brief_prompt": v["prompt"],   # raw brief prompt, kept so a Fix can reseed even after the brief is replaced
            "aspect": v["aspect"], "width": w, "height": h, "seed": seed, "prompt": prompt,
            "file": str(files[0].relative_to(OUT)), "render_seconds": round(secs, 1),
            "rendered_at": datetime.now().isoformat(timespec="seconds"), "status": "pending_lens"}


def _meta(c) -> dict:
    return {"keyword": c.get("keyword", ""), "niche": c.get("niche", "default"), "digital": c.get("digital", True), "concept_summary": c.get("concept_summary", "")}


def render_fixes(designs, w: DesignsWriter, briefs, fix_briefs, args, log) -> int:
    fixes = pending_fixes(designs) + [(c, v) for c in designs["designs"] for v in c.get("variants", [])
                                      if v.get("status") == "fix" and (v.get("fix_state") or {}).get("status") == "briefed"]
    seen, uniq = set(), []
    for c, v in fixes:
        if v["variant_id"] not in seen and (not args.concept or c["concept_id"] == args.concept):
            seen.add(v["variant_id"]); uniq.append((c, v))
    if not uniq:
        return 0
    log(f"  fixes pending: {len(uniq)}")
    n = 0
    for c, v in uniq:
        action = fix_action(v.get("reasons"), v.get("note", ""))
        # the brief this variant came from
        src = next((b for b in briefs if b["concept_id"] == c["concept_id"] and b.get("briefed_at") == v.get("brief_at")), None)
        if action == "rebrief":
            fb = fix_briefs.get(v["variant_id"])
            if not fb:
                log(f"    {v['variant_id']}: needs re-brief first (run: forge.py brief with llama-server up)"); continue
            brief, var, extra = fb, dict(fb["variants"][0]), ""
        else:
            # rebuild the variant from the render record itself; fall back to the source brief for rev1/rev2 records
            srcvar = next((x for x in (src or {}).get("variants", []) if x["name"] == v["name"]), {})
            var = {"name": v["name"], "style": v.get("style") or srcvar.get("style", ""), "lines": v.get("lines") or srcvar.get("lines", []),
                   "aspect": v.get("aspect") or srcvar.get("aspect", "square"),
                   "prompt": v.get("brief_prompt") or srcvar.get("prompt") or v.get("prompt")}
            if not var["prompt"]:
                log(f"    {v['variant_id']}: no prompt on record; skipping"); continue
            brief = src or {"concept_id": c["concept_id"], "finish": v.get("finish", "rich"), "briefed_at": v.get("brief_at")}
            extra = ""
            if action == "reseed_text":
                extra = STRICT_TEXT
            if action == "flat_rerender":
                var["finish_override"] = "flat"; extra = FLAT_STRICT
            if action == "flip_finish":
                var["finish_override"] = "flat" if (v.get("finish") or brief.get("finish")) == "rich" else "rich"
            if v.get("note") and not v["note"].startswith("STUDIO:"):
                extra = (extra + " " + f"Client direction: {v['note'].strip()}.").strip()
        for k in range(args.seeds):
            log(f"  FIX {c['concept_id']}  {v['name']:<12} {action:<12} seed {k+1}/{args.seeds}  reasons={v.get('reasons')}")
            try:
                out = render_variant(brief, var, log, args.timeout, extra=extra)
                out["brief_at"] = brief.get("briefed_at"); out["fix_of"] = v["variant_id"]; out["fix_action"] = action
                log(f"    OK {out['render_seconds']}s -> {out['file']}")
                w.append(c["concept_id"], out, meta=_meta(c)); n += 1
                # the original is superseded only if Hov has not re-decided it since the run started (BENCH wins)
                w.patch(c["concept_id"], v["variant_id"], __if__={"status": "fix"},
                        status="superseded", fix_state={"action": action, "status": "rendered", "new": out["variant_id"]})
            except Exception as e:
                log(f"    FAILED {type(e).__name__}: {str(e)[:300]}")
                w.patch(c["concept_id"], v["variant_id"], __if__={"status": "fix"},
                        fix_state={"action": action, "status": "failed", "error": str(e)[:300]})
            st = w.flush()
            if st.get("skipped_condition"):
                log(f"    note: original was re-decided in BENCH during the run; left as Hov set it")
    return n


RENDER_FAIL_STOP = 3                                                          # rev22


def cmd_render(args):
    log = logger("render")
    if llama_up():
        sys.exit("llama-server is running. The image model does not fit beside it (measured OOM 2026-10-22).\n"
                 "Run:  systemctl --user stop llama-server   then try again. Start it back after: systemctl --user start llama-server")
    if not comfy_up():
        sys.exit(f"ComfyUI not reachable at {COMFY_URL}. Check: systemctl --user status comfyui")
    for k in ("6", "3", "58", "60", "73"):
        assert k in load_graph(), f"graph missing node {k}"

    all_briefs = [b for b in read_json(QUEUE / "02-briefs.json", {"briefs": []})["briefs"] if b.get("status") == "ready"]
    briefs = [b for b in all_briefs if b.get("kind") != "fix"]
    fix_briefs = {b["fix_of"]: b for b in all_briefs if b.get("kind") == "fix"}
    if args.concept:
        briefs = [b for b in briefs if b["concept_id"] == args.concept]
    dp = QUEUE / "03-designs.json"
    designs = read_json(dp, {"generated": None, "designs": []})     # rev10: read-only snapshot for planning; never written back
    by_id = {d["concept_id"]: d for d in designs["designs"]}
    w = DesignsWriter(dp)                                             # rev10: every write goes through a fresh locked read
    want_variants = set(args.variants.split(",")) if args.variants else None   # rev9b: None = every variant in the brief (pack pieces included)
    auto_seeds = args.seeds is None
    if auto_seeds:
        args.seeds = 2                                                           # fixes and 4-angle briefs keep 2 seeds

    # ---- fixes first: they are Hov's explicit asks
    nfix = render_fixes(designs, w, briefs, fix_briefs, args, log)

    todo = []
    held = {}
    gated = not (args.concept or args.all)                                    # rev16
    cstatus = {c["concept_id"]: c.get("status") or "" for c in read_json(QUEUE / "01-concepts.json", {"queue": []})["queue"]}
    for b in briefs:
        rendered = by_id.get(b["concept_id"], {}).get("variants", [])
        have = {v["name"] for v in rendered if v.get("brief_at") == b.get("briefed_at")}   # renders of THIS brief
        missing = [v for v in b["variants"] if (want_variants is None or v["name"] in want_variants) and (args.reseed or v["name"] not in have)]
        if missing:
            why = not_listable(b, cstatus.get(b["concept_id"], "")) if gated else ""
            if why:
                held[why] = held.get(why, 0) + 1
                continue
            todo.append((b, missing))
    if held: log(f"  held back, can't list yet: {held}")
    if args.limit:
        todo = todo[: args.limit]
    seeds_for = lambda b: 1 if (auto_seeds and b.get("pack")) else args.seeds   # rev9b: packs render 1 seed per piece unless --seeds given
    n_imgs = sum(len(m) * seeds_for(b) for b, m in todo)
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] FORGE render: {len(todo)} concept(s), {n_imgs} image(s) ({args.seeds} seed/variant)  comfy={COMFY_URL}  ~{(150 + n_imgs*50)//60} min (150 s cold load, then ~50 s each at 2048)")
    if not todo:
        log("nothing to render (run forge.py brief first; --reseed re-rolls existing briefs)"); return

    ok = fail = row = 0                                                       # rev22: row = failures in a row
    for b, missing in todo:
        meta = {"keyword": b["keyword"], "niche": b.get("niche", "default"), "digital": b.get("digital", True),
                "concept_summary": b.get("concept_summary", "")}                   # creates the concept in the file if new; refreshes the summary
        nseeds = seeds_for(b)
        for v in missing:
            for k in range(nseeds):
                log(f"  {b['concept_id']}  {v['name']:<12} seed {k+1}/{nseeds}  [{v.get('style_id','')}] {v['style']}")
                try:
                    out = render_variant(b, v, log, args.timeout)
                    out["brief_at"] = b.get("briefed_at")
                    log(f"    OK {out['render_seconds']}s -> {out['file']}")
                    w.append(b["concept_id"], out, meta=meta); ok += 1; row = 0
                except Exception as e:
                    log(f"    FAILED {type(e).__name__}: {str(e)[:300]}"); fail += 1; row += 1
                    w.append(b["concept_id"], {"variant_id": f"{b['concept_id']}-{v['name']}-fail-{int(time.time())}", "name": v["name"],
                                               "style": v["style"], "style_id": v.get("style_id", ""), "prompt": v["prompt"], "brief_at": b.get("briefed_at"),
                                               "status": "render_failed", "error": str(e)[:300]}, meta=meta)
                w.flush()                                                           # rev10: merge into a fresh read after every render
                if row >= RENDER_FAIL_STOP: break
            if row >= RENDER_FAIL_STOP: break
        if row >= RENDER_FAIL_STOP:
            log(f"  STOPPED: {row} renders failed in a row; is ComfyUI stuck? The rest wait for the next run."); break
    log(f"done: {ok} rendered, {fail} failed -> {dp}   (open BENCH /designs)")
    log("next: systemctl --user start llama-server   (text window back)")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("brief"); b.add_argument("--limit", type=int, default=0); b.add_argument("--redo", action="store_true"); b.add_argument("--concept", default="", help="only this concept_id")
    b.add_argument("--reasoning", type=int, default=600, help="thinking budget in tokens; 0 = off"); b.add_argument("--statuses", default="approved,hov_star")
    b.add_argument("--all", action="store_true", help="include physical, packs and inactive niches")
    r = sub.add_parser("render"); r.add_argument("--limit", type=int, default=0)
    r.add_argument("--all", action="store_true", help="include physical, packs, inactive niches and unapproved concepts")
    r.add_argument("--reseed", action="store_true", help="re-roll variants that already have renders for this brief")
    r.add_argument("--seeds", type=int, default=None, help="renders per variant (default 2; packs default 1)")
    r.add_argument("--concept", default="", help="only this concept_id")
    r.add_argument("--variants", default=""); r.add_argument("--timeout", type=int, default=900)
    sub.add_parser("styles-check", help="list #@styles directives per seed file and any unknown style ids")
    args = ap.parse_args()
    if args.cmd == "styles-check":
        ids = {s["id"] for s in load_styles()}
        for f in sorted((ROOT / "seeds").glob("*.txt")):
            p, a = niche_style_prefs(f.stem)
            h = house_styles(f.stem)                                   # rev19
            if p or a or h:
                print(f"{f.stem:14} prefer {len(p):2}  avoid {len(a):2}" + (f"  HOUSE {', '.join(h)}" if h else "  STRICT" if strict_styles(f.stem) else "") + (f"   UNKNOWN: {sorted((p | a | set(h)) - ids)}" if (p | a | set(h)) - ids else ""))
        return
    if args.cmd == "brief":
        if args.reasoning == 0: args.reasoning = None
        cmd_brief(args)
    else:
        cmd_render(args)


if __name__ == "__main__":
    main()
