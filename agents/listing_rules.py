#!/usr/bin/env python3
"""
listing_rules-rev6-2026-11-10.py
rev6 2026-11-10 PST — R12 spelling: a listing whose title or tags hold a word agents/spellcheck.py doesn't know (or a near-miss of a niche
  word, like "galantine" for "galentine") is held, with the word and a guess. config/spell-allow.txt takes Hov's own words.
rev5 2026-11-10 00:15 PST — `Context.add_live(L)`: HERALD adds each new draft to the duplicate rule as it is made (audit Medium 6). tests/test_rules.py.
Elanel Agent Factory — ETSY LISTING RULES (step 8b; shared helper, imported by SCRIBE, HERALD and FOREMAN)
Created: 2026-11-06 21:00 PST (rev1)
The rules Hov decided on 2026-11-06 after fixing the live shop by hand (CLAUDE.md "ETSY LISTING RULES"). Every rule is checked in code
against the listing's FILE RECORD (what STUDIO or TYPESET actually wrote), never the keyword, the finish or the brief. HERALD runs
`Context.validate` right before it would create a draft; a listing that breaks any rule is held and listed under "Needs you" with the rule.
Settings (price ladder, shop sections, credit, title limits) come from config/factory.yaml; nothing here is a number Hov would want to edit.

Rules (numbers as in CLAUDE.md):
  1  format word: "SVG" in the title only when an SVG ships (print or cut); cut-file words only when EVERY design has a cut file; "PNG" only with a PNG
  2  title shape: up to 140 characters, long-tail phrases chained with commas (rev4, Hov 2026-11-09), no pipes, a word at most 3 times, no download filler; "Bundle" only for several designs
  3  price: from the ladder by design count; a count the ladder does not cover holds the draft
  4  AI field: Etsy's Open API v3 has no field for "How is this digital content created?" (spec read 2026-11-06), so this is a note, not a check
  5  the one designer credit closes the description
  6  what-you-get matches the record: the stated design count, and "every design ... cut" only when true
  7  near-duplicate: same phrase + niche + layout as a listing already on Etsy is held, with the listing id
  8  shop section: the niche must map to a section (several designs -> the bundle section)
  9  no promises the shop can't keep (best seller, discount codes, delivery claims)

Run by hand (read-only):  python3 agents/listing_rules.py [--variant ID] [--drafted]   (default: listings with copy that are not on Etsy yet)
"""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
CONFIG = ROOT / "config" / "factory.yaml"

TITLE_RULE_TEXT = ("Up to 140 characters. Lead with the design's own phrase or subject and the format word(s) that are included (SVG, PNG), "
                   "then a chain of long-tail phrases a shopper would type, separated by commas, such as 'Retro Christmas Shirt Design, Funny Holiday Tee'. "
                   "No pipes (|). A word may appear at most 3 times. No 'digital download' or 'instant download'. Say 'Bundle' only when the listing holds several designs.")
STOP = {"a", "an", "and", "the", "for", "of", "to", "in", "on", "with", "or", "my", "your", "by", "at", "it", "is", "&"}
_cfg = None


def config() -> dict:
    global _cfg
    if _cfg is None:
        _cfg = yaml.safe_load(CONFIG.read_text())
    return _cfg["listing_rules"]


def credit() -> str:
    return config()["credit"]


def design_count(files: dict) -> int:
    b = (files or {}).get("bundle")
    return int(b.get("count") or len(b.get("members") or [])) if b else 1


def ladder_price(count: int):
    """The ladder price for this many designs, or None when no range covers it (the draft is then held)."""
    for step in config()["price_ladder_usd"]:
        if int(step["min"]) <= count <= int(step["max"]) and step.get("price") is not None:
            return round(float(step["price"]), 2)
    return None


def section_name(L: dict) -> str | None:
    cfg = config()
    if design_count(L.get("files") or {}) > 1:
        return cfg.get("bundle_section")
    return (cfg.get("sections") or {}).get(L.get("niche") or "")


def words_of(title: str) -> list[str]:
    return [w for w in re.split(r"\s+", title.strip()) if w]


def norm_word(w: str) -> str:
    return re.sub(r"[^a-z0-9']", "", w.lower())


def title_shape_errors(title: str, files: dict, phrase: str = "") -> list[str]:
    """Rule 2 on a title; [] when it passes."""
    cfg = config()["title"]; errs = []
    ws = words_of(title)
    if len(ws) > int(cfg["max_words"]):
        errs.append(f"{len(ws)} words, at most {cfg['max_words']}")
    if title.count(",") > int(cfg["max_commas"]):
        errs.append(f"{title.count(',')} commas, at most {cfg['max_commas']}")
    if len(title) > int(cfg["max_chars"]):
        errs.append(f"{len(title)} characters, at most {cfg['max_chars']}")
    if "|" in title:
        errs.append("pipe-stacked (|)")
    low = title.lower()
    for f in cfg.get("filler") or []:
        if f in low:
            errs.append(f"filler '{f}'")
    twice = {w for w in (norm_word(x) for x in phrase.split()) if [norm_word(y) for y in phrase.split()].count(w) > 1}   # rev3b: "Grace Upon Grace" may say Grace twice
    uses, limit = {}, int(cfg["max_word_uses"])                               # rev4: long-tail chains repeat a word like Christmas; 3 is the ceiling
    for w in ws:
        n = norm_word(w)
        if len(n) < 3 or n in STOP:
            continue
        uses[n] = uses.get(n, 0) + 1
        if uses[n] > limit and n not in twice:
            errs.append(f"'{w}' more than {limit} times"); break
    many = design_count(files) > 1
    if re.search(r"\bbundles?\b", low) and not many:
        errs.append("says Bundle for one design")
    if many and not re.search(r"\bbundle\b", low):
        errs.append("several designs but no 'Bundle'")
    return errs


def fix_title_shape(title: str, files: dict, phrase: str = "") -> str:
    """Mechanical repair when the model will not: pipes become commas, segments are deduplicated, filler and repeated words dropped,
    the configured commas, words and characters kept."""
    cfg = config()["title"]
    t = title.replace("|", ",")
    for f in cfg.get("filler") or []:
        t = re.sub(re.escape(f), "", t, flags=re.I)
    segs = []
    for s in t.split(","):
        s = " ".join(s.split()).strip(" -:")
        if s and s.lower() not in {x.lower() for x in segs}:
            segs.append(s)
    twice = {w for w in (norm_word(x) for x in phrase.split()) if [norm_word(y) for y in phrase.split()].count(w) > 1}   # rev3b: "Grace Upon Grace" may say Grace twice
    out, seen, limit = [], {}, int(cfg["max_word_uses"])
    for i, s in enumerate(segs[: int(cfg["max_commas"]) + 1]):
        kept = []
        for w in words_of(s):
            n = norm_word(w)
            if len(n) >= 3 and n not in STOP:
                if seen.get(n, 0) >= limit and n not in twice: continue
                seen[n] = seen.get(n, 0) + 1
            kept.append(w)
        if kept: out.append(" ".join(kept))
    t = ", ".join(out)
    ws = words_of(t)[: int(cfg["max_words"])]
    t = " ".join(ws).strip(" ,")
    while len(t) > int(cfg["max_chars"]):
        t = t.rsplit(",", 1)[0].strip(" ,") if "," in t else t[: int(cfg["max_chars"])].rsplit(" ", 1)[0]
    if design_count(files) <= 1:
        t = re.sub(r"\s*\bbundles?\b", "", t, flags=re.I)
    return " ".join(t.split())


class Context:
    """Everything the rules compare a listing against: the cards (phrase, layout, member files) and what is already on Etsy."""

    def __init__(self):
        self.cfg = config()
        p03 = QUEUE / "03-designs.json"
        designs = json.loads(p03.read_text()).get("designs", []) if p03.exists() else []
        self.cards = {}
        for d in designs:
            for v in d.get("variants", []):
                if v.get("variant_id"):
                    self.cards[v["variant_id"]] = {**v, "_niche": d.get("niche"), "_keyword": d.get("keyword")}
        p05 = QUEUE / "05-listings.json"
        self.listings = {l.get("variant_id"): l for l in (json.loads(p05.read_text()).get("listings", []) if p05.exists() else []) if l.get("variant_id")}
        p07 = QUEUE / "07-published.json"
        pub = json.loads(p07.read_text()).get("published", []) if p07.exists() else []
        self.on_etsy = {p["variant_id"]: p for p in pub if p.get("variant_id") and p.get("listing_id")}
        # R7 compares against listings that are live or still drafts. `herald.py states` writes each record's last known Etsy state;
        # a record never checked counts (Hov deactivates and deletes in Shop Manager, and the record would not know otherwise).
        self.live = {v: p for v, p in self.on_etsy.items() if p.get("etsy_state") in (None, "active", "draft")}
        self._keys = {}
        for vid in self.live:
            k = self.dup_key(self.listings.get(vid) or {"variant_id": vid})
            if k: self._keys.setdefault(k, []).append(vid)

    def add_live(self, L: dict):
        """rev5: a draft made during this run counts for R7 at once, so two listings with one phrase, niche and layout can't both go out tonight."""
        vid = L.get("variant_id"); k = self.dup_key(L)
        if vid and k and vid not in self._keys.get(k, []):
            self._keys.setdefault(k, []).append(vid)

    # ---- facts from the record
    def card(self, L: dict) -> dict:
        return self.cards.get(L.get("variant_id")) or {}

    def members(self, L: dict) -> list[dict]:
        b = (L.get("files") or {}).get("bundle") or {}
        return [self.cards.get(m) or {} for m in b.get("members") or []]

    def has_svg(self, files: dict) -> bool:
        if files.get("bundle"):
            return any("svg" in f.lower() for f in files["bundle"].get("formats") or []) or any((m.get("files") or {}).get("svg") for m in self._members_files(files))
        return any(files.get(k) for k in ("svg", "cut_svg", "cut_1color_svg"))

    def has_png(self, files: dict) -> bool:
        if files.get("bundle"):                                  # typeset packs every bundle member as PNG
            return True
        return bool(files.get("print_png") or files.get("transparent_png"))

    def _members_files(self, files: dict) -> list[dict]:
        return [self.cards.get(m) or {} for m in (files.get("bundle") or {}).get("members") or []]

    def all_cut(self, files: dict) -> bool:
        if files.get("bundle"):
            ms = self._members_files(files)
            return bool(ms) and all((m.get("files") or {}).get("cut_svg") for m in ms)
        return bool(files.get("cut_svg"))

    def phrase(self, L: dict) -> str:
        c = self.card(L)
        t = c.get("text") or ""
        if not t and (L.get("files") or {}).get("bundle"):
            t = "bundle:" + ",".join(sorted((L["files"]["bundle"].get("members") or [])))
        return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()

    def layout(self, L: dict) -> str:
        c = self.card(L)
        return ((c.get("typeset") or {}).get("template") or c.get("name") or "").lower()

    def dup_key(self, L: dict):
        ph = self.phrase(L)
        if not ph:
            return None
        return (ph, (L.get("niche") or self.card(L).get("_niche") or "").lower(), self.layout(L))

    def price(self, L: dict):
        return ladder_price(design_count(L.get("files") or {}))

    # ---- the rules
    def validate(self, L: dict) -> list[str]:
        files = L.get("files") or {}
        title = L.get("title") or ""; desc = L.get("description") or ""; low = (title + "\n" + desc).lower()
        cfg = self.cfg; errs = []
        n = design_count(files)
        digital = L.get("digital", True) is not False      # SCOUT's flag, carried; a physical listing has no files block and no ladder price
        # 1 format word
        if digital and re.search(r"\bsvg\b", title, re.I) and not self.has_svg(files):
            errs.append("R1 title says SVG but no SVG file ships")
        if digital and re.search(r"\bpng\b", title, re.I) and not self.has_png(files):
            errs.append("R1 title says PNG but no PNG ships")
        if digital and any(w in title.lower() for w in cfg["title"].get("cut_words") or []) and not self.all_cut(files):
            errs.append("R1 title promises a cut file that not every design has")
        # 2 title shape
        errs += [f"R2 title: {e}" for e in title_shape_errors(title, files, self.card(L).get("text") or "")]
        # 3 price
        if digital and ladder_price(n) is None:
            errs.append(f"R3 no ladder price for {n} design(s): set it in config/factory.yaml")
        # 5 credit
        if credit() not in desc:
            errs.append("R5 description lacks the designer credit")
        # 6 what you get (digital only: a physical listing's description has no files block)
        if digital and n > 1:
            if f"A bundle of {n} designs" not in desc:
                errs.append(f"R6 description does not state 'A bundle of {n} designs'")
            if re.search(r"every design (?:also )?as [^\n]*cut", desc, re.I) and not self.all_cut(files):
                errs.append("R6 description claims cut files for every design; the record says otherwise")
        elif digital and "One design" not in desc:
            errs.append("R6 description does not state 'One design'")
        # 7 near-duplicate
        k = self.dup_key(L)
        if k:
            others = [v for v in self._keys.get(k, []) if v != L.get("variant_id")]
            if others:
                errs.append("R7 duplicate of listing " + ", ".join(f"{self.on_etsy[v]['listing_id']} ({self.on_etsy[v].get('etsy_state') or 'state unknown'})" if v in self.on_etsy else f"{v} (drafted earlier in this run)" for v in others) + " (same phrase, niche and layout)")   # rev7: a listing add_live counted this run has no Etsy record yet
        # 12 spelling (rev6, Hov 2026-11-10: "Vision check + spell check"): title and tags through agents/spellcheck.py
        try:
            import spellcheck
            sb = spellcheck.check(title) + [x for t in (L.get("tags") or []) for x in spellcheck.check(t)]
            if sb: errs.append("R12 spelling: " + ", ".join(f"{w}" + (f" (did you mean {g}?)" if g else "") for w, g in dict.fromkeys(sb)))
        except ImportError:
            pass
        # 8 section
        if not section_name(L):
            errs.append(f"R8 niche '{L.get('niche')}' has no shop section in config/factory.yaml")
        # 9 promises
        for w in cfg.get("no_promises") or []:
            if w in low:
                errs.append(f"R9 promise word '{w}'"); break
        # 10 (rev2) removed in rev3, 2026-11-07: HERALD rev23 ships a streetwear pair's dark-shirt and chest files
        return errs

    def notes(self, L: dict) -> list[str]:
        return ["R4 set 'How is this digital content created?' = With an AI generator in the Etsy editor before publishing (no API field)"]

    def pending(self) -> list[dict]:
        """Listings with copy that HERALD would send next: ready, with files, not a complete draft."""
        return [l for l in self.listings.values() if l.get("status") == "ready" and l.get("files")
                and not self.on_etsy.get(l["variant_id"], {}).get("complete")]


def held_count():
    """For FOREMAN: how many APPROVED pending listings the rules would hold (HERALD already refuses unapproved designs). A string means the check itself failed. rev4b"""
    try:
        ctx = Context()
        return sum(1 for l in ctx.pending() if ctx.card(l).get("status") in ("approved", "hov_star") and ctx.validate(l))
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:160]}"


def main(argv: list[str]):
    ctx = Context()
    variant = argv[argv.index("--variant") + 1] if "--variant" in argv else None
    if variant:
        todo = [ctx.listings[variant]] if variant in ctx.listings else sys.exit(f"{variant}: no listing with copy")
    elif "--drafted" in argv:                      # what is live or still a draft on Etsy (herald.py states refreshes the states)
        todo = [l for v, l in ctx.listings.items() if v in ctx.live and l.get("title")]
    else:
        todo = ctx.pending()
    from collections import Counter
    per_rule = Counter(); held = 0
    for L in todo:
        errs = ctx.validate(L)
        rec = ctx.on_etsy.get(L["variant_id"], {}); lid = rec.get("listing_id")
        tag = f"etsy {lid} {rec.get('etsy_state') or 'state unknown'}" if lid else "not drafted"
        print(f"{L['variant_id']}  [{tag}]  {design_count(L.get('files') or {})} design(s)  ladder {ladder_price(design_count(L.get('files') or {}))}  section {section_name(L)}")
        print(f"    {L.get('title', '')[:120]}")
        for e in errs:
            print(f"    BREAKS {e}"); per_rule[e.split()[0]] += 1
        held += bool(errs)
    print(f"\n{len(todo)} listing(s) checked, {held} would be held; by rule: {dict(sorted(per_rule.items()))}")
    print("R4 (AI field) is set by hand in the Etsy editor on every new draft; the API has no field for it.")


if __name__ == "__main__":
    main(sys.argv[1:])
