#!/usr/bin/env python3
# patch_herald_file_names.py rev1 - 2026-11-03 PST
# HERALD rev15: buyer file names come from the title's first phrase, ending before the first format word, cut between words.
#   Before: most-likely-to-burn-the-cookies-png-funn-3424px.png (40 characters of the whole title, cut mid-word).
#   After:  most-likely-to-burn-the-cookies-3424px.png
#   New uploads only. No incomplete draft in 07-published.json has files up (read 2026-11-03), so a resume can't upload a file twice under a new name.
#   The listing-images folder keeps its old slug.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "herald.py"
src = PY.read_text()
if "herald-rev15-2026-11-03.py" in src:
    print("herald.py already has rev15; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''herald-rev14-2026-11-03.py\n''', '''herald-rev15-2026-11-03.py\n'''),
    ('''rev14 2026-11-03 PST — publish --variant''',
     '''rev15 2026-11-03 PST — buyer file names: the title's first phrase, ending before the first format word, cut between words.
rev14 2026-11-03 PST — publish --variant'''),
    ('''def etsy_filename(slug: str, suffix: str) -> str:\n''',
     '''def file_slug(title: str, n: int = 40) -> str:
    """Buyer file names: the title's first phrase, ending before the first format word, cut between words. rev15"""
    s = re.sub(r"[^a-z0-9]+", "-", title.split("|")[0].lower().replace("'", "")).strip("-")
    s = re.split(r"-(?:png|svg|digital-download)(?:-|$)", s)[0]
    if len(s) > n: s = s[: n + 1].rsplit("-", 1)[0]
    return s or slugify(title, n)


def etsy_filename(slug: str, suffix: str) -> str:\n'''),
    ('''            uploads = []\n            if not L.get("digital", True):\n''',
     '''            uploads = []\n            fname = file_slug(L["title"])\n            if not L.get("digital", True):\n'''),
    ('''etsy_filename(slug, ".svg")''', '''etsy_filename(fname, ".svg")'''),
    ('''etsy_filename(slug, f"-{files.get('print_px')}px.png")''', '''etsy_filename(fname, f"-{files.get('print_px')}px.png")'''),
    ('''etsy_filename(slug, "-transparent.png")''', '''etsy_filename(fname, "-transparent.png")'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "herald.py", "herald.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"herald.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev15"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/herald.py to rev15; backup {b.relative_to(ROOT)}")
