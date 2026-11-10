#!/usr/bin/env python3
# titlerules-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: long-tail keyword chains in titles; "Yes, wire it in"). How a listing's title is built. One module, used by SCRIBE (new listings) and tools/retitle.py (existing listings).
# Shape: the design's phrase + formats, then long-tail buyer phrases chained with commas, then what the files are for.
# Facts come from the file record: cut-file words only when every design has a cut file. The text model only writes the buyer phrases.
import json, re
import listing_rules, tagrules
MAX = 140
TECH = re.compile(r"\b(arched|overlap\w*|stacked|typography|typeface|lettering|font|crest|emblem|linocut|poster|crosshatch|engraved|icon|graphics?|illustration|cream|teal|indigo|charcoal|mocha|caramel|rust|sage|pastel|art|digital|download|instant|best|perfect|premium|unique|cute)\b", re.I)
FORMAT = re.compile(r"\b(svg|png|dtf|htv|cricut|silhouette|sublimation|file|files|vector|clipart|clip art|bundle)\b", re.I)
PH = re.compile(r"[A-Za-z0-9' \-&]+")
SYSTEM = """You write the keyword part of an Etsy title for one digital design that buyers print on shirts. Return ONLY JSON: {"phrases": [...]}.
Give 5 long-tail search phrases, 2 to 5 words each, that a shopper for this exact design would type: who it is for, the occasion, the style, the product (shirt, tee, sweatshirt). Each must be true of this design and different from the others.
Never name small decorations in the art (a holly leaf, a pine needle, a star), colors, fonts, lettering, layouts or art techniques. Never use the words svg, png, file, bundle, digital, download, best, perfect, unique or cute. Never repeat the design's own phrase.
Examples for a funny western Christmas design: "Funny Cowboy Christmas Shirt", "Western Holiday Tee", "Country Christmas Gift", "Cowgirl Christmas Sweatshirt"."""


def tc(s):
    return " ".join(w if w.isupper() or "'" in w[1:3] else w[:1].upper() + w[1:] for w in s.split())


def head_of(title, v, kind, svg, from_phrase=False):
    """The opening of the title. from_phrase (new listings): built from the design's phrase and files, so the model's wording cannot change it."""
    t = (title or "").strip(); fmt = "SVG PNG" if svg else "PNG"; segs = [x.strip() for x in re.split(r"[,|]", t)]; ph = (v.get("text") or "").rstrip(". ")
    if from_phrase and ph:
        if kind == "set": return f"{tc(ph)} Bundle {fmt}"
        m = re.match(r"(.+?) bundle, (\d+) designs", ph, re.I)
        if kind in ("bundle", "clipart") and m: return f"{tc(m[1])} {fmt} Bundle, {m[2]} Designs"
        if kind not in ("bundle", "clipart"): return f"{ph} {fmt}"
    if kind == "bundle" and len(segs) > 1: return f"{segs[0]}, {re.sub(r'(?i)\s*(png|svg|cut files?)\b', '', segs[1]).strip()}"
    if kind == "set" or len(segs) > 1: return segs[0]
    return f"{ph} {fmt}" if ph else t


def tail_of(cut, kind):
    return "Cut File for Cricut" if cut else ("Print Files for DTF and Sublimation" if kind in ("bundle", "clipart") else "Shirt Design for DTF and Sublimation")


def clean(xs, head, blocked=lambda t: False):
    out, seen = [], head.lower()
    for x in xs or []:
        x = " ".join(str(x).split())
        if PH.fullmatch(x) and 2 <= len(x.split()) <= 5 and not TECH.search(x) and not FORMAT.search(x) and not blocked(x) and x.lower() not in seen and x.lower() not in [o.lower() for o in out]: out.append(tc(x))
    return out


def compose(head, phrases, tail):
    t = head; used = {}
    for w in re.findall(r"[a-z0-9']+", head.lower()): used[w] = used.get(w, 0) + 1
    ordered = sorted(phrases, key=lambda p: sum(1 for w in re.findall(r"[a-z0-9']+", p.lower()) if w in used))      # phrases that add new words go first
    room = MAX - len(", " + tail); n = 0
    for p in ordered:
        if len(t) + 2 + len(p) > room or n >= 4: continue
        t += ", " + p; n += 1
    return t + ", " + tail


def build(title, v, info, llm, blocked=lambda t: False, from_phrase=False):
    """Returns (title, errors, note). info: niche, description, tags. errors is empty when the title passes the listing rules."""
    kind, svg, cut = tagrules.facts(v); head = head_of(title, v, kind, svg, from_phrase); ph = v.get("text") or ""; phrases, note = [], ""
    user = json.dumps({"current_title": title, "design_phrase": ph, "kind": tagrules.KIND_WORDS.get(kind, "one design"), "niche": info.get("niche"), "theme": (v.get("typeset") or {}).get("theme"), "what_it_is": (info.get("description") or "")[:320], "buyer_tags": info.get("tags")}, ensure_ascii=False)
    for _ in range(3):
        try:
            phrases = clean(llm(SYSTEM, user).get("phrases"), head, blocked)
        except Exception as e:
            note = type(e).__name__; continue
        if len(phrases) >= 3: break
    new = compose(head, phrases, tail_of(cut, kind)); errs = listing_rules.title_shape_errors(new, v.get("files") or {}, ph)
    while errs and phrases:                                                   # a phrase that repeats a word too often gives way
        phrases = phrases[:-1]; new = compose(head, phrases, tail_of(cut, kind)); errs = listing_rules.title_shape_errors(new, v.get("files") or {}, ph)
    caps = len(re.findall(r"\b[A-Z]{2}", new))
    if caps > 3: errs = errs + [f"{caps} capital words"]
    return new, errs, note
