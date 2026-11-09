#!/usr/bin/env python3
# patch_title_rule-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: the one-comma rule "is ridiculous"; long-tail keyword chains are the way to go). listing_rules rev4, config title limits, SCRIBE's prompt.
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TS = datetime.now().strftime("%Y-%m-%d-%H%M%S")
F = {"lr": ROOT / "agents/listing_rules.py", "cfg": ROOT / "config/factory.yaml", "md": ROOT / "prompts/scribe.md"}
S = {k: p.read_text() for k, p in F.items()}
if "max_word_uses" in S["lr"]:
    print("already patched"); sys.exit(0)
new_text = ('TITLE_RULE_TEXT = ("Up to 140 characters. Lead with the design\'s own phrase or subject and the format word(s) that are included (SVG, PNG), "\n'
            '                   "then a chain of long-tail phrases a shopper would type, separated by commas, such as \'Retro Christmas Shirt Design, Funny Holiday Tee\'. "\n'
            '                   "No pipes (|). A word may appear at most 3 times. No \'digital download\' or \'instant download\'. Say \'Bundle\' only when the listing holds several designs.")\n')
P = {"lr": [
  ('listing_rules-rev3-2026-11-07.py\n', 'listing_rules-rev4-2026-11-09.py\n'),
  ('TITLE_RULE_TEXT = ("At most 15 words. Lead with the design\'s own phrase or subject, then the format word(s) that are included (SVG, PNG), "\n'
   '                   "then one short descriptor such as \'Retro Christmas Shirt Design\'. One comma at most. No pipes (|). No word twice. "\n'
   '                   "No \'digital download\' or \'instant download\'. Say \'Bundle\' only when the listing holds several designs. "\n'
   '                   "Buyer-search phrases belong in the tags, not the title.")\n', new_text),
  ('    if "|" in title:\n        errs.append("pipe-stacked (|)")\n',
   '    if len(title) > int(cfg["max_chars"]):\n        errs.append(f"{len(title)} characters, at most {cfg[\'max_chars\']}")\n    if "|" in title:\n        errs.append("pipe-stacked (|)")\n'),
  ('    seen = set()\n    for w in ws:\n        n = norm_word(w)\n        if len(n) < 3 or n in STOP:\n            continue\n        if n in seen and n not in twice:\n            errs.append(f"\'{w}\' twice"); break\n        seen.add(n)\n',
   '    uses, limit = {}, int(cfg["max_word_uses"])                               # rev4: long-tail chains repeat a word like Christmas; 3 is the ceiling\n    for w in ws:\n        n = norm_word(w)\n        if len(n) < 3 or n in STOP:\n            continue\n        uses[n] = uses.get(n, 0) + 1\n        if uses[n] > limit and n not in twice:\n            errs.append(f"\'{w}\' more than {limit} times"); break\n'),
  ('    at most one comma and 15 words kept."""', '    the configured commas, words and characters kept."""'),
  ('    out, seen = [], set()\n', '    out, seen, limit = [], {}, int(cfg["max_word_uses"])\n'),
  ('                if n in seen and n not in twice: continue\n                seen.add(n)\n', '                if seen.get(n, 0) >= limit and n not in twice: continue\n                seen[n] = seen.get(n, 0) + 1\n'),
  ('    ws = words_of(t)[: int(cfg["max_words"])]\n    t = " ".join(ws).strip(" ,")\n', '    ws = words_of(t)[: int(cfg["max_words"])]\n    t = " ".join(ws).strip(" ,")\n    while len(t) > int(cfg["max_chars"]):\n        t = t.rsplit(",", 1)[0].strip(" ,") if "," in t else t[: int(cfg["max_chars"])].rsplit(" ", 1)[0]\n'),
  ('  2  title shape: at most 15 words, one comma, no pipes, no repeated word, no download filler; "Bundle" only for several designs', '  2  title shape: up to 140 characters, long-tail phrases chained with commas (rev4, Hov 2026-11-09), no pipes, a word at most 3 times, no download filler; "Bundle" only for several designs'),
 ],
 "cfg": [('    max_words: 15\n    max_commas: 1\n', '    max_chars: 140                  # Etsy\'s limit\n    max_words: 26                   # Hov 2026-11-09: long-tail chains; was 15 (the 11-06 patch)\n    max_commas: 6                   # Hov 2026-11-09: the one-comma rule "is ridiculous"\n    max_word_uses: 3                # Claude\'s default: a chain can repeat Christmas, not stuff it\n')],
 "md": [('- "title": at most 15 words. Lead with the design\'s own phrase or subject, then the format word(s) that are included (SVG, PNG), then ONE short descriptor such as "Retro Christmas Shirt Design". One comma at most. No pipes (|). No word twice. No "digital download" or "instant download". Buyer-search phrases go in the tags, not the title. Never ALL CAPS. No emoji.',
         '- "title": up to 140 characters. Lead with the design\'s own phrase or subject and the format word(s) that are included (SVG, PNG), then a chain of long-tail phrases a shopper would type, separated by commas, such as "Retro Christmas Shirt Design, Funny Holiday Tee". No pipes (|). A word at most 3 times. No "digital download" or "instant download". No colors, fonts or art techniques. Never ALL CAPS. No emoji.')],
}
for k, L in P.items():
    for a, _ in L:
        if S[k].count(a) != 1: sys.exit(f"{k}: anchor found {S[k].count(a)} times, nothing changed: {a[:70]!r}")
for k, p in F.items(): shutil.copy2(p, ROOT / "out" / f"{p.name}.bak-{TS}-patch-title-rule")
for k, L in P.items():
    for a, b in L: S[k] = S[k].replace(a, b, 1)
    F[k].write_text(S[k])
try:
    py_compile.compile(str(F["lr"]), doraise=True)
except py_compile.PyCompileError as e:
    for k, p in F.items(): shutil.copy2(ROOT / "out" / f"{p.name}.bak-{TS}-patch-title-rule", p)
    sys.exit(f"compile failed, restored: {e}")
print("patched; backups out/*.bak-" + TS + "-patch-title-rule")
