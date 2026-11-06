#!/usr/bin/env python3
# patch_typeset_handoff.py rev1 - 2026-11-06 08:50 PST
# Wire TYPESET into the factory (Hov 2026-11-06: "Yes, wire it in"). typeset.py `queue` puts each built design into
# queue/03-designs.json as a BENCH card (made_by "typeset") with its finished files already attached. These edits let the other
# agents take such a design from there:
#   STUDIO rev9   : skips typeset designs, also with --redo (their files are final; STUDIO would re-trace the picture of them).
#   FORGE rev21   : a typeset design marked Fix is not FORGE's to re-render.
#   SCRIBE rev11  : the files block lists the two cut files a typeset design brings.
#   HERALD rev16  : uploads those two cut files with the SVG and the PNG.
#   FOREMAN rev7  : nightly cycle runs typeset: brief in the text window, icons in the image window, then build, cut and queue.
#                   --typeset N designs per night (default 6; 0 turns it off). A typeset design marked Fix is listed under Needs you.
# Anchors must occur exactly once; backups to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "agents"
if "foreman-rev7-2026-11-06.py" in (A / "foreman.py").read_text():
    print("foreman.py already has rev7; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = {
    "studio.py": [
        ("studio-rev8-2026-11-06.py\n", "studio-rev9-2026-11-06.py\n"),
        ("rev8 2026-11-06 PST — print SVG (Hov: no cut files for now).",
         "rev9 2026-11-06 PST — a design made by TYPESET (made_by \"typeset\") is skipped, also with --redo: its files are final and already attached.\n"
         "rev8 2026-11-06 PST — print SVG (Hov: no cut files for now)."),
        ('''            if v.get("status") != "approved" or not v.get("file"):
                continue
''', '''            if v.get("made_by") == "typeset":                     # rev9: typeset attaches its own finished files
                continue
            if v.get("status") != "approved" or not v.get("file"):
                continue
'''),
    ],
    "forge.py": [
        ("forge-rev20-2026-11-06.py\n", "forge-rev21-2026-11-06.py\n"),
        ("rev20 2026-11-06 PST — cut files off (Hov):",
         "rev21 2026-11-06 PST — a design made by TYPESET is never a FORGE fix: marking one Fix in BENCH leaves it for typeset (FOREMAN lists it).\n"
         "rev20 2026-11-06 PST — cut files off (Hov):"),
        ('''            if v.get("status") == "fix" and not v.get("fix_state"):
                out.append((c, v))
''', '''            if v.get("status") == "fix" and not v.get("fix_state") and v.get("made_by") != "typeset":   # rev21
                out.append((c, v))
'''),
    ],
    "scribe.py": [
        ("scribe-rev10-2026-11-06.py\n", "scribe-rev11-2026-11-06.py\n"),
        ("rev10 2026-11-06 PST — print SVG (STUDIO rev8, svg_kind \"print\"):",
         "rev11 2026-11-06 PST — the files block lists the cut files a TYPESET design brings (cut_svg, cut_1color_svg).\n"
         "rev10 2026-11-06 PST — print SVG (STUDIO rev8, svg_kind \"print\"):"),
        ('''        lines.append("SVG vector file" + (f", {n} colors" if n else "") + ("; for printing and resizing, not a single-color cut file" if is_print_svg(files) else ""))
''', '''        lines.append("SVG vector file" + (f", {n} colors" if n else "") + ("; for printing and resizing, not a single-color cut file" if is_print_svg(files) else ""))
    for key, label in (("cut_svg", "SVG cut file, one layer per color, no overlapping shapes"), ("cut_1color_svg", "SVG cut file in one color")):   # rev11
        if files.get(key) and (OUT / files[key]).stat().st_size <= FILE_MAX:
            lines.append(label)
'''),
    ],
    "herald.py": [
        ("herald-rev15-2026-11-03.py\n", "herald-rev16-2026-11-06.py\n"),
        ("rev15 2026-11-03 PST — buyer file names:",
         "rev16 2026-11-06 PST — a TYPESET design's two cut files (cut_svg, cut_1color_svg) are uploaded with its SVG and PNG.\n"
         "rev15 2026-11-03 PST — buyer file names:"),
        ('''            if L.get("digital", True) and files.get("transparent_png"):
                uploads.append((OUT / files["transparent_png"], etsy_filename(fname, "-transparent.png")))
''', '''            if L.get("digital", True) and files.get("transparent_png"):
                uploads.append((OUT / files["transparent_png"], etsy_filename(fname, "-transparent.png")))
            for key, tail in (("cut_svg", "-cut-file.svg"), ("cut_1color_svg", "-cut-file-1-color.svg")):   # rev16: typeset designs
                if L.get("digital", True) and files.get(key):
                    uploads.append((OUT / files[key], etsy_filename(fname, tail)))
'''),
    ],
    "foreman.py": [
        ("foreman-rev6-2026-11-06.py\n", "foreman-rev7-2026-11-06.py\n"),
        ("rev6 2026-11-06 PST — render-time and reload alarm.",
         "rev7 2026-11-06 PST — TYPESET in the cycle (Hov): `typeset brief` after forge brief (text window), `typeset icons` after forge render\n"
         "  (image window; the window also opens when only typeset needs art), then `typeset build`, `cut`, `queue` (CPU). --typeset N designs a\n"
         "  night, default TYPESET_PER_NIGHT, 0 = off. One niche a night: the first with a seeds/typeset/<niche>.txt. A typeset design marked Fix\n"
         "  is not counted as a FORGE fix and is listed under Needs you.\n"
         "rev6 2026-11-06 PST — render-time and reload alarm."),
        ("RENDER_LIMIT = 5           # rev5",
         "TYPESET_PER_NIGHT = 6      # rev7: typeset designs a night (2 per layout); --typeset 0 turns it off\n"
         "RENDER_LIMIT = 5           # rev5"),
        ('''def pending_counts():
''', '''def typeset_niche():
    """rev7: the niche typeset works tonight: the first with a word file, or "" when there is none."""
    files = sorted((ROOT / "seeds" / "typeset").glob("*.txt"))
    return files[0].stem if files else ""


def typeset_missing() -> int:
    """rev7: icons and illustrations the newest typeset batch still needs drawn."""
    try:
        import typeset
        specs = json.loads((typeset.latest() / "specs.json").read_text())["designs"]
        return sum(1 for x in typeset.needed(specs) if not typeset.lib_file(*x).exists())
    except (Exception, SystemExit):
        return 0


def pending_counts():
'''),
        ('''        "designs_fix": sum(1 for v in variants if v.get("status") == "fix" and not (v.get("fix_state") or {}).get("status") in ("rendered", "dormant_prestyle")),   # rev3
''', '''        "designs_fix": sum(1 for v in variants if v.get("status") == "fix" and v.get("made_by") != "typeset"
                           and not (v.get("fix_state") or {}).get("status") in ("rendered", "dormant_prestyle")),   # rev3; rev7: not typeset's
        "typeset_fix": sum(1 for v in variants if v.get("status") == "fix" and v.get("made_by") == "typeset"),   # rev7
'''),
        ('''            cy.agent("warden")
            cy.agent("forge", "brief", needs="llama", summary_tail=2)
''', '''            cy.agent("warden")
            cy.agent("forge", "brief", needs="llama", summary_tail=2)
            if args.typeset and typeset_niche():                                 # rev7
                cy.agent("typeset", "brief", "--n", str(args.typeset), "--niche", typeset_niche(), needs="llama")
'''),
        ('''        want_render = (mid["briefs_unrendered"] + mid["designs_fix"]) > 0
''', '''        art = typeset_missing() if args.typeset and not cy.dry else 0           # rev7
        want_render = (mid["briefs_unrendered"] + mid["designs_fix"] + art) > 0
'''),
        ('''            cy.agent("forge", "render", "--limit", str(args.render_limit), needs="comfy", summary_tail=2)   # rev3: cap per cycle
''', '''            cy.agent("forge", "render", "--limit", str(args.render_limit), needs="comfy", summary_tail=2)   # rev3: cap per cycle
            if art: cy.agent("typeset", "icons", needs="comfy")                                             # rev7
'''),
        ('''        cy.agent("lens")
        cy.agent("studio", "files")
''', '''        cy.agent("lens")
        cy.agent("studio", "files")
        if args.typeset and typeset_niche():                                     # rev7: CPU only; `queue` hands the designs to BENCH
            cy.agent("typeset", "build"); cy.agent("typeset", "cut"); cy.agent("typeset", "queue")
'''),
        ('''    if after["listings_parked"]:
''', '''    if after.get("typeset_fix"):                                                 # rev7
        L.append(f"- {after['typeset_fix']} typeset design(s) marked Fix: typeset can't act on Fix yet. Reject it, or approve it as it is")
    if after["listings_parked"]:
'''),
        ('''    r.add_argument("--no-publish", action="store_true"); r.add_argument("--dry-run", action="store_true")
''', '''    r.add_argument("--no-publish", action="store_true"); r.add_argument("--dry-run", action="store_true")
    r.add_argument("--typeset", type=int, default=TYPESET_PER_NIGHT, help=f"typeset designs made per cycle (default {TYPESET_PER_NIGHT}; 0 = none)")   # rev7
'''),
        ("PDT by FOREMAN rev6_", "PDT by FOREMAN rev7_"),
    ],
}


def apply(path, edits):
    src = path.read_text(); out = src
    for old, new in edits:
        n = out.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times, expected 1:\n{old[:200]}")
        out = out.replace(old, new)
    return src, out


plans = [(A / name, *apply(A / name, edits)) for name, edits in EDITS.items()]
if DRY:
    for p, src, out in plans:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{p.name}", f"b/{p.name}"))
    sys.exit(0)
ts = time.strftime("%Y-%m-%d-%H%M%S")
backups = []
for p, src, out in plans:
    bak = ROOT / "out" / f"{p.name}.bak-{ts}-pre-typeset-handoff"
    shutil.copy2(p, bak); backups.append((p, bak)); print(f"backup {bak}")
try:
    for p, src, out in plans:
        p.write_text(out); py_compile.compile(str(p), doraise=True)
except Exception as e:
    for p, bak in backups:
        shutil.copy2(bak, p)
    sys.exit(f"FAILED, restored from backups: {e}")
print("studio rev9, forge rev21, scribe rev11, herald rev16, foreman rev7 applied; all compile")
