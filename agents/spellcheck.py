#!/usr/bin/env python3
"""
spellcheck-rev1-2026-11-10.py
Elanel Agent Factory — spelling check for every line of text the factory sets or sells (Hov: "Vision check + spell check"; MUSE let
"GALANTINE'S" through, 2026-11-10).
Dictionary: pyspellchecker 0.9.1 (MIT, English word frequency list) PLUS the shop's own vocabulary, so slang Hov approved is not flagged:
every word in seeds/typeset/*.txt and seeds/phrases/*.txt (lines Hov wrote or approved), config/spell-allow.txt (one word per line, Hov
edits it), and the format words below. A word counts when it is known in any of those; possessive 's and plural forms are tried too.

  check(text) -> [(word, best_guess)]          unknown words in one line
  python3 agents/spellcheck.py "Galantine's Day Brunch"
  python3 agents/spellcheck.py scan [--listings]   every word-file and phrase-list line; with --listings, titles and tags in queue/05 too
"""
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMAT_WORDS = {"svg", "png", "dtf", "htv", "pdf", "jpg", "dpi", "cricut", "sublimation", "clipart", "tee", "tees", "est", "diy", "bff",
                "bffs", "xoxo", "vday", "yall", "y'all", "howdy", "yeehaw", "giddy", "ok", "okay", "tshirt", "sweatshirt", "crewneck", "merch"}
WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")
RARE = 200      # a dictionary word seen this rarely (galantine 50; lassoed 125; branding 1,243; painting 38,472) can still be a slip for a niche word


def shop_words() -> set[str]:
    out = set(FORMAT_WORDS)
    files = list((ROOT / "seeds" / "typeset").glob("*.txt")) + list((ROOT / "seeds" / "phrases").glob("*.txt"))
    allow = ROOT / "config" / "spell-allow.txt"
    if allow.exists(): files.append(allow)
    tp = ROOT / "config" / "tag-phrases.yaml"                                  # the shop's buyer phrases
    if tp.exists(): out |= {w.lower() for w in WORD.findall(tp.read_text())}
    out |= {f.stem.lower() for f in (ROOT / "seeds").glob("*.txt")}            # niche names (streetwear, ...)
    out |= niche_terms()
    for f in files:
        for line in f.read_text().splitlines():
            if line.strip().startswith(("#", "[")): continue
            out |= {w.lower().replace("’", "'") for w in WORD.findall(line)}
    return out


def niche_terms() -> set[str]:
    """Words of 5+ letters the niches are built on: research subjects and Hov's own finds (research/library), so "galentine" is known."""
    out = set()
    for f in (ROOT / "research" / "library").glob("*.jsonl"):
        for line in f.read_text().splitlines():
            try: r = json.loads(line)
            except ValueError: continue
            out |= {w.lower().replace("’", "'").removesuffix("'s") for w in WORD.findall(r.get("subject", "")) if len(w) >= 5}
    return out


def near_miss(w: str) -> str:
    """A real dictionary word one or two letters away from a niche word is probably a slip ("galantine" for "galentine")."""
    from spellchecker import SpellChecker
    w = w.lower().replace("’", "'").removesuffix("'s")
    if len(w) < 6: return ""
    wf = _checker()[0].word_frequency
    if w in wf and wf[w] > RARE: return ""                                      # a common word is meant (painting, greeting)
    for t in _terms():
        if t != w and abs(len(t) - len(w)) <= 2 and len(t) >= 6 and t[0] == w[0] and _dist(t, w) <= 2 and t[-3:] == w[-3:]:
            return t
    return ""


@lru_cache(maxsize=1)
def _terms():
    return tuple(sorted(niche_terms()))


def _dist(a, b):
    p = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        c = [i]
        for j, cb in enumerate(b, 1): c.append(min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (ca != cb)))
        p = c
    return p[-1]


@lru_cache(maxsize=1)
def _checker():
    from spellchecker import SpellChecker
    sp = SpellChecker(language="en")
    return sp, shop_words()


def known(word: str) -> bool:
    sp, shop = _checker()
    w = word.lower().replace("’", "'").strip("'")
    if not w or len(w) == 1 or w in shop: return True
    plural = w[:-1] if w.endswith("s") and not w.endswith("ss") else None    # "christmass" is not a plural of christmas
    for cand in (w, w[:-2] if w.endswith("'s") else None, w.replace("'", ""), plural):
        if cand and (cand in shop or sp.known([cand])): return True
    if w.endswith("in") and sp.known([w + "g"]): return True                  # boot scootin -> scooting
    if w.endswith("in'") and sp.known([w[:-1] + "g"]): return True          # boot scootin' -> scooting
    return False


def check(text: str) -> list[tuple[str, str]]:
    """Unknown words in one line of design or listing text, each with the checker's best guess (or "")."""
    sp, _ = _checker(); bad = []
    for w in WORD.findall(text or ""):
        nm = near_miss(w) if w.lower().replace("’", "'").removesuffix("'s") not in _checker()[1] else ""
        if nm:
            bad.append((w, nm)); continue
        if not known(w):
            guess = sp.correction(w.lower().replace("’", "'")) or ""
            bad.append((w, guess if guess != w.lower() else ""))
    return bad


def scan(listings: bool = False) -> list[tuple[str, str, list]]:
    rows = []
    for f in sorted((ROOT / "seeds" / "typeset").glob("*.txt")) + sorted((ROOT / "seeds" / "phrases").glob("*.txt")):
        for i, line in enumerate(f.read_text().splitlines(), 1):
            if line.strip() and not line.strip().startswith(("#", "[")):
                b = check(line.replace(" / ", " "))
                if b: rows.append((f"{f.relative_to(ROOT)}:{i}", line.strip(), b))
    if listings:
        for l in json.loads((ROOT / "queue" / "05-listings.json").read_text())["listings"]:
            for kind, t in [("title", l.get("title") or "")] + [("tag", x) for x in l.get("tags") or []]:
                b = check(t)
                if b: rows.append((f"05 {l.get('variant_id', '?')[-28:]} {kind}", t, b))
    return rows


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "scan":
        rows = scan("--listings" in a)
        for where, line, b in rows: print(f"{where}: {line!r}  -> " + ", ".join(f"{w}{' ('+g+'?)' if g else ''}" for w, g in b))
        print(f"done: {len(rows)} line(s) with an unknown word"); sys.exit(0)
    for t in a or [sys.stdin.read()]:
        b = check(t); print(f"{t!r}: " + ("ok" if not b else ", ".join(f"{w}{' -> '+g if g else ''}" for w, g in b)))
