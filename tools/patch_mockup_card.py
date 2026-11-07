#!/usr/bin/env python3
# patch_mockup_card.py rev1 - 2026-11-06 22:15 PST
# The preview card (OPEN 4, Hov 2026-11-06; look "light band" chosen 22:10) becomes listing photo 1.
#   HERALD rev22: `listing_images` puts the design's card.jpg (files.card, made by agents/mockup.py) first, before on-white and
#                 on-charcoal; the card comes from the design card in 03 so listings written before the card existed get it too; the
#                 rev19 "files newer than the copy" comparison ignores `card` (and `dark_check`), so adding a card never holds a listing.
#   FOREMAN rev14: `mockup card` runs after STUDIO and typeset, before SCRIBE (CPU only).
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diffs and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
HERALD = ROOT / "agents" / "herald.py"; FOREMAN = ROOT / "agents" / "foreman.py"

EDITS = {
 HERALD: ("herald-rev22-2026-11-06.py", [
    ("herald-rev21-2026-11-06.py\n", "herald-rev22-2026-11-06.py\n"),
    ("rev21 2026-11-06 PST — `herald.py states`:",
     "rev22 2026-11-06 PST — the preview card (agents/mockup.py, files.card on the design card) is listing photo 1, before on-white and\n"
     "  on-charcoal. The rev19 files comparison ignores `card`, so a card added after the copy was written never holds the listing.\n"
     "rev21 2026-11-06 PST — `herald.py states`:"),
    ('''def listing_images(files: dict, slug: str) -> list[tuple[str, Path]]:
    """Build the listing photos from STUDIO's print PNG: on white, and on charcoal. Returns [(alt, path)]."""
    src = OUT / (files.get("print_png") or files.get("transparent_png"))
    art = Image.open(src).convert("RGBA")
    art.thumbnail((IMG_PX - 200, IMG_PX - 200), Image.LANCZOS)
    outdir = OUT / "listing-images" / slug; outdir.mkdir(parents=True, exist_ok=True)
    shots = []
''', '''def listing_images(files: dict, slug: str) -> list[tuple[str, Path]]:
    """Build the listing photos: the preview card first (rev22, when the design has one), then STUDIO's print PNG on white and on
    charcoal. Returns [(alt, path)]."""
    src = OUT / (files.get("print_png") or files.get("transparent_png"))
    art = Image.open(src).convert("RGBA")
    art.thumbnail((IMG_PX - 200, IMG_PX - 200), Image.LANCZOS)
    outdir = OUT / "listing-images" / slug; outdir.mkdir(parents=True, exist_ok=True)
    shots = []
    if files.get("card") and (OUT / files["card"]).exists():                 # rev22: agents/mockup.py card
        shots.append(("preview card", OUT / files["card"]))
'''),
    ('''    same = lambda f: {k: v for k, v in (f or {}).items() if k != "dark_check"}
''', '''    same = lambda f: {k: v for k, v in (f or {}).items() if k not in ("dark_check", "card")}   # rev22: a card is not a remake
'''),
    ('''            files = L["files"]; slug = slugify(L["title"])
''', '''            files = dict(L["files"]); slug = slugify(L["title"])
            if (cards.get(L["variant_id"]) or {}).get("card"):                 # rev22: the card lives on the design card
                files["card"] = cards[L["variant_id"]]["card"]
'''),
 ]),
 FOREMAN: ("foreman-rev14-2026-11-06.py", [
    ("foreman-rev13-2026-11-06.py\n", "foreman-rev14-2026-11-06.py\n"),
    ("rev13 2026-11-06 PST — `herald.py states` runs before",
     "rev14 2026-11-06 PST — `mockup card` (agents/mockup.py, the preview card = listing photo 1) runs after STUDIO and typeset, before SCRIBE.\n"
     "rev13 2026-11-06 PST — `herald.py states` runs before"),
    ('''        if not cy.text_window():                                   # rev4: llama back up (no-op if it never went down)
            cy.steps.append(("scribe", "skipped", 0, "llama-server not reachable after the image window"))
''', '''        cy.agent("mockup", "card")                                            # rev14: preview cards for approved designs without one (CPU)
        if not cy.text_window():                                   # rev4: llama back up (no-op if it never went down)
            cy.steps.append(("scribe", "skipped", 0, "llama-server not reachable after the image window"))
'''),
 ]),
}

for path, (marker, edits) in EDITS.items():
    src = path.read_text()
    if marker in src:
        print(f"{path.name}: already patched ({marker}); skipped"); continue
    out = src
    for old, new in edits:
        n = out.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times, expected 1:\n{old[:200]}")
        out = out.replace(old, new)
    if DRY:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{path.name}", f"b/{path.name}")); continue
    bak = ROOT / "out" / f"{path.name}.bak-{STAMP}-pre-mockup-card"
    shutil.copy2(path, bak); print(f"backup {bak}")
    try:
        path.write_text(out); py_compile.compile(str(path), doraise=True)
    except Exception as e:
        shutil.copy2(bak, path); sys.exit(f"{path.name} FAILED, restored from backup: {e}")
    print(f"{path.name}: patched ({marker}); compiles")
