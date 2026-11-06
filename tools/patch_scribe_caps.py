#!/usr/bin/env python3
# patch_scribe_caps.py rev1 - 2026-11-06 12:03 PST
# SCRIBE rev13. Etsy refused a draft on 2026-11-06 (create failed 400, type all_caps): "more than 3 start with 2 sequential capital
#   letters". The title was "Cookie Crew SVG PNG, Christmas Cookies For Santa SVG, Milk And Cookies SVG, Reindeer Carrot SVG, ...".
#   Now a title with more than TITLE_CAPS_MAX words in capitals is repaired before it is saved: a capital word that repeats is kept
#   once, and any still over the limit are set in title case.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
SCRIBE = ROOT / "agents" / "scribe.py"
if "scribe-rev13-2026-11-06.py" in SCRIBE.read_text():
    print("scribe.py already has rev13; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ("scribe-rev12-2026-11-06.py\n", "scribe-rev13-2026-11-06.py\n"),
    ("rev12 2026-11-06 PST — bundles and zips.",
     "rev13 2026-11-06 PST — Etsy refuses a title in which more than 3 words start with two capital letters (create failed 400, all_caps).\n"
     "  `fix_caps` keeps a repeated capital word (SVG, PNG) once and sets any still over the limit in title case.\n"
     "rev12 2026-11-06 PST — bundles and zips."),
    ('''def missing_format_words(files: dict) -> list[str]:
''', '''CAPS_RE = re.compile(r"\\b[A-Z]{2}[A-Za-z0-9]*")
TITLE_CAPS_MAX = 3               # rev13: Etsy's limit on title words that start with two capital letters


def fix_caps(title: str) -> str:
    """rev13: at most TITLE_CAPS_MAX words in capitals. A repeated one is kept once; any still over the limit go to title case."""
    seen = set()
    def once(m):
        w = m.group(0)
        if w in seen: return ""
        seen.add(w); return w
    t = CAPS_RE.sub(once, title)
    t = re.sub(r"\\s+([,:])", r"\\1", t); t = re.sub(r",(?:\\s*,)+", ",", t); t = re.sub(r"\\|(?:\\s*\\|)+", "|", t); t = " ".join(t.split()).strip(" ,|-:")
    for w in CAPS_RE.findall(t)[TITLE_CAPS_MAX:]:
        t = re.sub(r"\\b" + re.escape(w) + r"\\b", w.capitalize(), t)
    return t


def missing_format_words(files: dict) -> list[str]:
'''),
    ('''            L.materials = [m for m in (sanitize_copy(m, files_) for m in L.materials) if m.strip() and not mentions(m, [] if is_bundle(files_) else PACK_WORDS + DELIVERY_WORDS)] or ["digital file"]
''', '''            if len(CAPS_RE.findall(L.title)) > TITLE_CAPS_MAX:                   # rev13
                L.title = fix_caps(L.title)[:TITLE_MAX]; log(f"    title had too many words in capitals for Etsy -> {L.title}")
            L.materials = [m for m in (sanitize_copy(m, files_) for m in L.materials) if m.strip() and not mentions(m, [] if is_bundle(files_) else PACK_WORDS + DELIVERY_WORDS)] or ["digital file"]
'''),
]

src = SCRIBE.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"scribe.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/scribe.py", "b/scribe.py"))
    sys.exit(0)
bak = ROOT / "out" / f"scribe.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-caps"
shutil.copy2(SCRIBE, bak); print(f"backup {bak}")
try:
    SCRIBE.write_text(out); py_compile.compile(str(SCRIBE), doraise=True)
except Exception as e:
    shutil.copy2(bak, SCRIBE)
    sys.exit(f"FAILED, restored from backup: {e}")
print("scribe.py rev13 applied; compiles")
