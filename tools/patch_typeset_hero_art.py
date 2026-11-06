#!/usr/bin/env python3
# patch_typeset_hero_art.py rev1 - 2026-11-06 13:35 PST
# TYPESET: a design's pictures may be drawn in a picture-line style (Hov 2026-11-06: "Build the test", the combined line). An art
#   style is now either one of typeset's own (ART_STYLES) or the id of a style in prompts/styles.yaml, whose art_direction becomes
#   the picture prompt (one object, no words, white background, as every typeset picture). `brief --art a,b` alternates styles
#   across the batch and refuses an unknown one before calling the text model. The art library key is the style id, as before.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TS = ROOT / "agents" / "typeset.py"
if "def art_prompt(" in TS.read_text():
    print("typeset.py already has art_prompt; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ("rev3 2026-11-06 PST — layouts are files",
     "rev3b 2026-11-06 PST — pictures in a picture-line style: `art_style` may be a prompts/styles.yaml id (its art_direction becomes the picture\n"
     "  prompt); `brief --art a,b` alternates styles across a batch. The hero layout (layouts/hero.yaml) is the first use: the combined line.\n"
     "rev3 2026-11-06 PST — layouts are files"),
    ('''ART_PROMPT = ART_STYLES["painted"] + ART_TAIL                         # kept for anything that still names it
''', '''ART_PROMPT = ART_STYLES["painted"] + ART_TAIL                         # kept for anything that still names it


def art_prompt(style: str) -> str:
    """The picture prompt for an art style: one of typeset's own, or a picture-line style from prompts/styles.yaml by its id
    (its art_direction, asked for as one object). Raises KeyError for a style that is neither."""
    if style in ART_STYLES: return ART_STYLES[style]
    bank = {s["id"]: s for s in yaml.safe_load((ROOT / "prompts" / "styles.yaml").read_text())["styles"]}
    if style not in bank: raise KeyError(f"unknown art style {style!r}: not in typeset ({', '.join(ART_STYLES)}) and not a prompts/styles.yaml id")
    return "A single illustration of {what}, drawn in this style: " + bank[style]["art_direction"].rstrip(". ") + "."
'''),
    ('''            g["6"]["inputs"]["text"] = (ART_STYLES[style] + ART_TAIL).format(what=name, colors=ART_COLORS[colors]) if kind == "art" else ICON_PROMPT.format(what=("a " + name))
''', '''            g["6"]["inputs"]["text"] = (art_prompt(style) + ART_TAIL).format(what=name, colors=ART_COLORS[colors]) if kind == "art" else ICON_PROMPT.format(what=("a " + name))
'''),
    ('''    bank = phrases(args.niche); entries = load_blocklist(BLOCKLIST); support, mains = wordfile(args.niche); four = stacks(args.niche); icons = iconlists(args.niche)
''', '''    bank = phrases(args.niche); entries = load_blocklist(BLOCKLIST); support, mains = wordfile(args.niche); four = stacks(args.niche); icons = iconlists(args.niche)
    arts = [a.strip() for a in (args.art or "").split(",") if a.strip()]   # rev3b: one or more art styles, alternating across the batch
    for a in arts: art_prompt(a)                                            # an unknown style fails here, before the text model is called
'''),
    ('''            style = args.art or (THEME_ART.get(theme, "") if is_art(p["template"]) else "")''',
     '''            style = (arts[(p["n"] - 1) % len(arts)] if arts else "") or (THEME_ART.get(theme, "") if is_art(p["template"]) else "")'''),
]
src = TS.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1: sys.exit(f"typeset.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/typeset.py", "b/typeset.py")); sys.exit(0)
bak = ROOT / "out" / f"typeset.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-hero-art"
shutil.copy2(TS, bak); print(f"backup {bak}")
try:
    TS.write_text(out); py_compile.compile(str(TS), doraise=True)
except Exception as e:
    shutil.copy2(bak, TS); sys.exit(f"FAILED, restored from backup: {e}")
print("typeset.py rev3b applied; compiles")
