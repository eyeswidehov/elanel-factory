#!/usr/bin/env python3
# tagrules-rev1-2026-11-08.py
# Created 2026-11-08 23:50 PST (Hov: "we need to go through all of the listings and update the tags"; "Yes, apply them").
# How a listing's 13 Etsy tags are built. One module, used by SCRIBE (new listings) and tools/retag.py (existing listings).
# Etsy Seller Handbook: categories and attributes already act as tags, multi-word phrases beat single words, plurals don't matter.
# Slots: format and method tags come from the file record (DTF on any listing with a PNG; HTV and Cricut only when every design has cut files);
# one tag is the design's own phrase; the text model only chooses from Hov-editable buyer phrases in config/tag-phrases.yaml, plus up to 2 "<main subject> shirt/tee/sign" tags.
import json, re
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parent.parent
POOL_FILE = ROOT / "config" / "tag-phrases.yaml"
MAX = 20; COUNT = 13
TAG_OK = re.compile(r"[a-z0-9 \-']+")
BAD = re.compile(r"\b(svg|png|dtf|htv|cricut|silhouette|sublimation|digital|download|clip ?art|clipart|file|files|vector|printable|bundle"
                 r"|icon|icons|graphic|graphics|art|artwork|style|lettering|typography|typeface|font|text|ornate|linocut|showcard|emblem|crest|badge|motif|illustration"
                 r"|cream|teal|indigo|charcoal|turquoise|mocha|caramel|rust|sage)\b")
EXTRA_BAD = re.compile(r"\b(lover|lovers|accent|accents|vibe|vibes|chic|stars?|snowflakes?|bells?|saddles?|feathers?|apparel|wear)\b")
WEAK_SPEC = re.compile(r"\b(vintage|retro|chrome|gothic|mid century|midcentury|cozy|vhs|mug)\b")
SPECIFIC = re.compile(r"[a-z0-9' \-]+ (shirt|tee|sweatshirt|sign)")
SYSTEM = """You choose Etsy search tags for one digital shirt design. Return ONLY JSON: {"picked": [...], "specific": [...]}.
"picked": copy phrases exactly from the candidates list, only ones that are clearly true of this design and that a shopper for this design would type. Best matches first. Never pick a phrase about a person, theme or object that the design does not have.
"specific": 0 to 2 tags for the design's MAIN subject, in the form "<subject> shirt", "<subject> tee" or "<subject> sign", 20 characters or fewer, only if the subject is the point of the design and is not already a candidate. Example: "cowboy boot shirt". Never name small decorations, colors, fonts or art techniques."""
KIND_WORDS = {"clipart": "a bundle of separate clip art pictures, no words", "bundle": "a bundle of several designs", "set": "one design plus its illustrations", "pair": "a streetwear front and back print"}


def pools():
    return yaml.safe_load(POOL_FILE.read_text())


def facts(v):
    """(kind, has svg, has cut files), read from the file record on the design card."""
    f = v.get("files") or {}; b = f.get("bundle") or {}
    kind = "set" if b.get("kind") == "set" else "clipart" if b.get("kind") == "clipart" else "bundle" if b else "pair" if f.get("dark_png") else "single"
    svg = any("svg" in x.lower() for x in b.get("formats") or []) if b else bool(f.get("svg"))
    return kind, svg, (bool(b.get("cut")) if b else bool(f.get("cut_svg")))


def first_fit(*opts):
    return next((o for o in opts if len(o) <= MAX), None)


def format_tags(N, kind, svg, cut):
    o = []
    if kind == "bundle":
        o += [first_fit(f"{N} svg bundle", f"{N} bundle") if svg else None, first_fit(f"{N} png bundle", f"{N} bundle"), "shirt design bundle"]
    elif kind == "set":
        o += [first_fit(f"{N} png bundle", f"{N} bundle"), first_fit(f"{N} clipart", "holiday clipart")]
    elif kind == "clipart":
        o += [first_fit(f"{N} clipart", "holiday clipart"), first_fit(f"{N} clip art", "clip art"), first_fit(f"{N} clipart bundle", f"{N} png bundle"), first_fit(f"{N} png bundle", f"{N} bundle")]
    if svg: o.append(f"{N} svg")
    o.append(f"{N} png")
    if kind not in ("bundle", "clipart"): o.append(first_fit(f"{N} shirt {'svg' if svg else 'png'}", f"{N} tee {'svg' if svg else 'png'}"))
    o.append(first_fit(f"{N} dtf png", "dtf png")); o.append("sublimation png")
    if cut: o += [first_fit(f"{N} htv svg", "htv svg"), "cricut cut file"]
    seen, out = set(), []
    for t in o:
        if t and t not in seen and len(t) <= MAX: seen.add(t); out.append(t)
    return out


def phrase_tag(v):
    t = re.sub(r"[^a-z0-9 \-']", "", (v.get("text") or "").lower().replace("’", "'")); t = " ".join(t.split())
    return t if 2 < len(t) <= MAX else None


def niche_word(niche, hay, pool):
    """The niche whose phrase list applies, or None when there is no list for it."""
    hay = (hay or "").lower()
    if niche in pool: return niche
    for w in ("christmas", "bachelorette", "wedding", "streetwear", "western"):
        if w in hay and w in pool: return w
    return "western" if "western" in pool and re.search(r"cowgirl|cowboy|howdy|rodeo", hay) else None


def clean(xs):
    return list(dict.fromkeys(" ".join(str(x).lower().split()) for x in xs or []))


def build(niche, hay, title, description, v, llm, blocked, fallback=(), N=None):
    """Returns (tags, note). tags is None when the niche has no phrase list; it may be short of 13 if the model and the fallback ran out.
    llm(system, user) returns the parsed JSON; blocked(tag) is the caller's blocklist check; fallback is only used to fill empty slots."""
    pool = pools(); N = N or niche_word(niche, hay, pool)
    if not N: return None, f"no phrase list for niche {niche}"
    kind, svg, cut = facts(v)
    fixed = format_tags(N, kind, svg, cut); ph = phrase_tag(v) if kind not in ("bundle", "clipart") else None
    if ph and ph not in fixed and not blocked(ph): fixed.append(ph)
    need = COUNT - len(fixed)
    cand = [t for t in pool[N] if t not in fixed and len(t) <= MAX and not blocked(t)]
    user = json.dumps({"title": title, "design_phrase": v.get("text"), "theme": (v.get("typeset") or {}).get("theme"), "what_it_is": (description or "")[:320],
                       "kind": KIND_WORDS.get(kind, "one shirt design"), "candidates": cand, "how_many_to_pick": need + 3}, ensure_ascii=False)
    picked, spec, note = [], [], ""
    for _ in range(3):
        try:
            raw = llm(SYSTEM, user)
        except Exception as e:
            note = type(e).__name__; continue
        picked = [t for t in clean(raw.get("picked")) if t in cand]
        spec = [t for t in clean(raw.get("specific"))
                if SPECIFIC.fullmatch(t) and TAG_OK.fullmatch(t) and 2 <= len(t.split()) <= 4 and len(t) <= MAX and not BAD.search(t) and t not in fixed and not blocked(t)
                and not EXTRA_BAD.search(t) and t not in picked and not WEAK_SPEC.search(t) and not (ph and ph in t)][:2]
        if kind in ("bundle", "clipart"): spec = []                                       # a bundle has no one main subject
        if len(picked) + len(spec) >= need: break
    got = spec + picked if len(picked) >= need - len(spec) else picked + spec
    tags = fixed + got[:need]
    for t in clean(fallback):                                                # only when the phrase list could not fill the slots
        if len(tags) >= COUNT: break
        if t not in tags and len(t) <= MAX and TAG_OK.fullmatch(t) and not BAD.search(t) and not blocked(t): tags.append(t); note = note or "filled from the fallback"
    return tags, note
