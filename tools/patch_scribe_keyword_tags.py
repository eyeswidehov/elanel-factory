#!/usr/bin/env python3
# patch_scribe_keyword_tags.py rev1 - 2026-11-03 PST
# SCRIBE rev9: every digital listing's tags carry the search phrase it was made for. The smoke-test draft 4609179394, made for
#   "most likely to svg", had neither "most likely to png" nor "most likely to". The model picked all 13 tags.
#   Adds the phrase as sold, and without the format word when that leaves 2+ words. A phrase over Etsy's 20 characters is left out.
#   Only affects listings written after this patch; existing records in 05-listings.json aren't touched.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "scribe.py"
src = PY.read_text()
if "scribe-rev9-2026-11-03.py" in src:
    print("scribe.py already has rev9; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''scribe-rev8-2026-11-03.py\n''', '''scribe-rev9-2026-11-03.py\n'''),
    ('''rev8 2026-11-03 PST — Etsy attributes on every digital record''',
     '''rev9 2026-11-03 PST — the tags carry the search phrase the listing was made for, as sold and without the format word, where they fit 20 characters.
rev8 2026-11-03 PST — Etsy attributes on every digital record'''),
    ('''def format_violations(L: "Listing", files: dict) -> list[str]:\n''',
     '''def keyword_tags(keyword: str, files: dict) -> list[str]:
    """The search phrase as sold, and without the format word when that leaves 2+ words. Only what fits a tag. rev9"""
    sold = re.sub(r"\\b(\\w+)(?: \\1\\b)+", r"\\1", sell_keyword(keyword, files).lower())        # "cricut svg" sells as "png png"
    core = " ".join(w for w in sold.split() if w not in ("png", "svg"))
    if not core: return []
    want = dict.fromkeys([sold] + ([core] if len(core.split()) >= 2 else []))
    return [t for t in want if len(t) <= TAG_MAX_LEN and re.fullmatch(r"[a-z0-9 \\-']+", t) and not mentions(t, missing_format_words(files))]


def add_keyword_tags(L: "Listing", keyword: str, files: dict) -> list[str]:
    """Put the missing keyword tags first; the model's last tags make room. Returns what was added. rev9"""
    added = [t for t in keyword_tags(keyword, files) if t not in L.tags]
    L.tags = (added + L.tags)[:TAG_COUNT]
    return added


def format_violations(L: "Listing", files: dict) -> list[str]:\n'''),
    ('''                log(f"    tags repaired: dropped {dropped}")\n''',
     '''                log(f"    tags repaired: dropped {dropped}")
            added = add_keyword_tags(L, c["keyword"], files_)                 # rev9
            if added:
                log(f"    keyword tags added: {added}")\n'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "scribe.py", "scribe.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"scribe.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev9"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/scribe.py to rev9; backup {b.relative_to(ROOT)}")
