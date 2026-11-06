#!/usr/bin/env python3
# patch_print_svg.py rev1 - 2026-11-06 03:00 PST
# Hov 2026-11-06: no cut files for now; SVGs for printing. Keep the ability to make cut files later.
#   FORGE rev20  : FORGE_CUT_FILES (default off). Off: keywords asking for a cut file (cricut, silhouette, laser, dxf, cut file...) are held;
#                  plain "svg" keywords get the normal rich look; waiting flat briefs are held and re-briefed; Fix chips that ask for a
#                  flat re-render (needs_svg, wrong_finish) fall back to a reseed. On: rev19 behavior.
#   STUDIO rev8  : every rich design also gets design.svg, a full-color print SVG (up to 48 colors) kept at fidelity >= 0.975; black-or-white
#                  art gets a 1-color file only when it is as faithful (Hov: 1 color is fine, never preferred). None passes -> PNG only.
#                  The cut trace stays for flat designs (only made when FORGE_CUT_FILES=on).
#   SCRIBE rev10 : a print SVG is described as a full-color print file; cut-file words never appear with it.
# Anchors must occur exactly once; backups to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "agents"
FORGE, STUDIO, SCRIBE = A / "forge.py", A / "studio.py", A / "scribe.py"
if "forge-rev20-2026-11-06.py" in FORGE.read_text():
    print("forge.py already has rev20; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

FORGE_EDITS = [
    ('forge-rev19-2026-11-05.py\n', 'forge-rev20-2026-11-06.py\n'),
    ("rev19 2026-11-05 PST — '#@styles house: a, b'",
     "rev20 2026-11-06 PST — cut files off (Hov): FORGE_CUT_FILES=on brings rev19 back. Off: cricut/silhouette/laser/dxf/cut-file keywords are\n"
     "  held, plain svg keywords get the rich look (STUDIO rev8 makes a print SVG), waiting flat briefs are held and re-briefed, and the\n"
     "  needs_svg / wrong_finish Fix chips reseed instead of re-rendering flat.\n"
     "rev19 2026-11-05 PST — '#@styles house: a, b'"),
    ('FLAT_WORDS = ("svg", "cut file", "cut files", "cricut", "silhouette", "laser", "dxf", "cut-ready", "cutting")\n',
     'FLAT_WORDS = ("svg", "cut file", "cut files", "cricut", "silhouette", "laser", "dxf", "cut-ready", "cutting")\n'
     'CUT_WORDS = ("cut file", "cut files", "cricut", "silhouette", "laser", "dxf", "cut-ready", "cutting")   # rev20: the keyword asks for a cut file\n'
     'CUT_FILES = os.environ.get("FORGE_CUT_FILES", "off").lower() == "on"   # rev20 (Hov 2026-11-06): off; "on" restores rev19\n'),
    ('    r = set(reasons or [])\n    if r & NEEDS_SVG: return "flat_rerender"',
     '    r = set(reasons or [])\n'
     '    if not CUT_FILES: r -= NEEDS_SVG | FLIP_FINISH                          # rev20: no flat re-renders while cut files are off\n'
     '    if r & NEEDS_SVG: return "flat_rerender"'),
    ('    return "flat" if any(w in kw for w in FLAT_WORDS) else "rich"\n',
     '    return "flat" if CUT_FILES and any(w in kw for w in FLAT_WORDS) else "rich"   # rev20\n'),
    ('''        strict = strict_styles(b.get("niche", "default"))
        if strict and b.get("status") == "ready" and b.get("kind") != "fix" and b.get("briefed_at") not in rendered \\
                and {v.get("style_id") for v in b.get("variants", [])} - strict:
            stale.add(b["concept_id"])
''', '''        strict = strict_styles(b.get("niche", "default"))
        off_list = strict and {v.get("style_id") for v in b.get("variants", [])} - strict
        flat_left = not CUT_FILES and b.get("finish") == "flat" and not is_cut(b)     # rev20: drawn flat for a cut file no longer made
        if (off_list or flat_left) and b.get("status") == "ready" and b.get("kind") != "fix" and b.get("briefed_at") not in rendered:
            stale.add(b["concept_id"])
'''),
    ('waiting brief(s) use a style off their strict list: re-briefing")',
     'waiting brief(s) use a style off their strict list or the old flat look: re-briefing")'),
    ('''def active_niche(niche) -> bool:
''', '''def is_cut(c) -> bool:
    """rev20: the keyword asks for a cut file (cricut, silhouette, laser, dxf, cut file)."""
    k = (c.get("keyword") or "").lower()
    return any(w in k for w in CUT_WORDS)

def active_niche(niche) -> bool:
'''),
    ('''    if is_pack(c): return "pack"
    niche = c.get("niche", "default")
''', '''    if is_pack(c): return "pack"
    if not CUT_FILES and is_cut(c): return "cut file (off)"                  # rev20
    if not CUT_FILES and c.get("finish") == "flat": return "flat brief (re-brief)"   # rev20: a brief, not a concept
    niche = c.get("niche", "default")
'''),
]

STUDIO_EDITS = [
    ('studio-rev7-2026-10-31.py\n', 'studio-rev8-2026-11-06.py\n'),
    ('rev7 2026-10-31 05:30 PDT — race fix',
     'rev8 2026-11-06 PST — print SVG (Hov: no cut files for now). Every rich design also gets design.svg (svg_kind "print"), traced in\n'
     '  full color (PRINT_COLORS_MAX) to match the art; fidelity < PRINT_FIDELITY_MIN -> PNG only, reason on the card. Art that is black or\n'
     '  white gets a 1-color file (pure #000000 / #FFFFFF) only when that is as faithful as the full trace; 1 color never takes precedence.\n'
     '  Side-by-side 2026-11-06: today\'s 6-color cut trace and 16 colors shifted colors on shaded art. The cut trace below is unchanged and\n'
     '  only runs for flat designs (FORGE_CUT_FILES=on). `test` defaults to rich.\n'
     'rev7 2026-10-31 05:30 PDT — race fix'),
    ('SNAP_DIST = 36 ',
     'PRINT_COLORS_MAX = 48                # rev8: full color; Hov 2026-11-06: an SVG is not reduced to the fewest colors\n'
     'ONE_COLOR_SLACK = 0.01               # rev8: a black-or-white design gets 1 color only if within this of the full-color fidelity\n'
     'PRINT_FIDELITY_MIN = 0.975           # rev8: measured 2026-11-06: blotchy 16-color Santa 0.965 and grey snowman 0.878 fail; good traces 0.978-0.994 pass\n'
     'SVG_MAX_BYTES = 20 * 1024 * 1024     # Etsy digital file limit (HERALD skips bigger files)\n'
     'SNAP_DIST = 36 '),
    ('''# ---------------------------------------------------------------- raster print files (2x Lanczos; rev6)
''', '''def near_bw(hexc: str) -> bool:
    """The color is already black or white (low saturation, very dark or very light). A red one-color design is not."""
    r, g, b = hex_to_rgb(hexc)
    return max(r, g, b) - min(r, g, b) <= 40 and (max(r, g, b) <= 70 or min(r, g, b) >= 200)


def print_svg(png_bytes: bytes, rgba: Image.Image, dest: Path, log) -> dict:
    """rev8: print SVG in full color (up to PRINT_COLORS_MAX), as close to the art as the tracer gets. Hov 2026-11-06: 1 color is fine
    for art that is black or white, but it never takes precedence: the 1-color trace is used only when it is as faithful as the full one."""
    import vtracer
    def trace(n):
        t0 = time.time()
        svg = vtracer.Config(mode="spline", filter_speckle=2, color_precision=8, max_colors=n, optimize=2, simplify=0.8).convert_bytes(png_bytes)
        fid = fidelity(svg, rgba)
        fills = sorted({c.upper() for c in re.findall(r'fill="(#[0-9a-fA-F]{3,6})"', svg)})
        log(f"    print svg {n:2} colors: {len(re.findall(r'<path', svg))} paths, {len(fills)} fills, fidelity {fid:.3f}, {len(svg) // 1024} KB, {time.time() - t0:.1f}s")
        return svg, fid, fills
    svg, fid, colors = trace(PRINT_COLORS_MAX)
    if fid < PRINT_FIDELITY_MIN or len(svg.encode()) > SVG_MAX_BYTES:
        return {"png_only": True, "svg_note": f"png only: print svg fidelity {fid:.2f} < {PRINT_FIDELITY_MIN} at {PRINT_COLORS_MAX} colors"
                if fid < PRINT_FIDELITY_MIN else f"png only: print svg {len(svg.encode()) // 2**20} MB is over Etsy's 20 MB"}
    one, fid1, fills1 = trace(1)                                      # black-or-white art: a clean 1-color file, if just as faithful
    if len(fills1) == 1 and near_bw(fills1[0]) and fid1 >= PRINT_FIDELITY_MIN and fid1 >= fid - ONE_COLOR_SLACK:
        r, g, b = hex_to_rgb(fills1[0])
        bw = "#000000" if 0.299 * r + 0.587 * g + 0.114 * b < 128 else "#FFFFFF"
        svg, fid, colors = re.sub(r'fill="#[0-9a-fA-F]{3,6}"', f'fill="{bw}"', one), fid1, [bw]
        log(f"    black-or-white art: 1-color svg ({bw}), fidelity {fid1:.3f} vs {PRINT_COLORS_MAX} colors")
    (dest / "design.svg").write_text(svg)
    return {"svg": rel(dest / "design.svg"), "svg_kind": "print", "colors": colors, "paths": len(re.findall(r"<path", svg)),
            "svg_kb": round(len(svg) / 1024, 1), "fidelity": round(fid, 3)}


# ---------------------------------------------------------------- raster print files (2x Lanczos; rev6)
'''),
    ('            out.update({"svg": rel(dest / "design.svg"), "print_png"',
     '            out.update({"svg": rel(dest / "design.svg"), "svg_kind": "cut", "print_png"'),
    ('''    else:
        out.update(raster_print_files(rgba, dest, f"{dest.parent.name}-{dest.name}"[-60:], log))
    preview(rgba)''', '''    else:
        out.update(raster_print_files(rgba, dest, f"{dest.parent.name}-{dest.name}"[-60:], log))
        out.update(print_svg((dest / "design-transparent.png").read_bytes(), rgba, dest, log))   # rev8
    preview(rgba)'''),
    ('("svg", "print_png", "transparent_png", "preview", "colors", "print_px", "paths", "png_only", "svg_note",',
     '("svg", "svg_kind", "print_png", "transparent_png", "preview", "colors", "print_px", "paths", "png_only", "svg_note",'),
    ('    finish = "flat" if args.flat else ("rich" if args.rich else "flat")\n',
     '    finish = "flat" if args.flat else "rich"                         # rev8: rich (print SVG) by default\n'),
]

SCRIBE_EDITS = [
    ('scribe-rev9-2026-11-03.py\nElanel Agent Factory — SCRIBE (Agent 5: listing copy)\n',
     'scribe-rev10-2026-11-06.py\nElanel Agent Factory — SCRIBE (Agent 5: listing copy)\n'
     'rev10 2026-11-06 PST — print SVG (STUDIO rev8, svg_kind "print"): described as a full-color print file, and cut-file words\n'
     '  (cut file, cricut, silhouette, dxf, cutting, vinyl) never appear with it. A cut SVG (svg_kind "cut" or unset) is unchanged.\n'),
    ('''def formats_of(files: dict) -> list[str]:
''', '''def is_print_svg(files: dict) -> bool:
    """rev10: STUDIO rev8's full-color print SVG, not a cut file."""
    return bool(files.get("svg")) and files.get("svg_kind") == "print"


def formats_of(files: dict) -> list[str]:
'''),
    ('        out.append("SVG (vector cut file, layered by color)")\n',
     '        out.append("SVG (full-color vector for printing and resizing, layered by color)" if is_print_svg(files) else "SVG (vector cut file, layered by color)")\n'),
    ('        lines.append("SVG vector file" + (f", {n} colors" if n else ""))\n',
     '        lines.append("SVG vector file" + (f", {n} colors" if n else "") + ("; for printing and resizing, not a single-color cut file" if is_print_svg(files) else ""))\n'),
    ('            "RULE": "Name ONLY these formats',
     '            "RULE": ("The SVG is a full-color print file, never a cut file: never write cut file, cricut, silhouette, cutting or vinyl. " if is_print_svg(files) else "") + "Name ONLY these formats'),
    ('''    if not files.get("svg"):
        words += FORMAT_WORDS["svg"]
''', '''    if not files.get("svg"):
        words += FORMAT_WORDS["svg"]
    elif is_print_svg(files):                                            # rev10: a print SVG is not a cut file
        words += [w for w in FORMAT_WORDS["svg"] if w not in ("svg", "vector", "vectors")]
'''),
    ('''            k = re.sub(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", have, k, flags=re.I)
    return " ".join(PACK_RE.sub("", k).split())
''', '''            k = re.sub(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", have, k, flags=re.I)
    elif is_print_svg(files):                                            # rev10: "cricut svg" sells as "svg"
        for w in FORMAT_WORDS["svg"]:
            if w not in ("svg", "vector", "vectors"):
                k = re.sub(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", "", k, flags=re.I)
    return " ".join(PACK_RE.sub("", k).split())
'''),
    ('''    if files.get("svg"):
        return text
    have_png = bool(files.get("print_png") or files.get("transparent_png"))
    t = re.sub(r"(?i)(?<![a-z0-9])svgs?(?![a-z0-9])", "PNG" if have_png else "", text)
''', '''    if files.get("svg") and not is_print_svg(files):                     # rev10: a print SVG still loses cut-file phrases
        return text
    have_png = bool(files.get("print_png") or files.get("transparent_png"))
    t = text if files.get("svg") else re.sub(r"(?i)(?<![a-z0-9])svgs?(?![a-z0-9])", "PNG" if have_png else "", text)
'''),
]


def apply(path, edits):
    src = path.read_text(); out = src
    for old, new in edits:
        n = out.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times, expected 1:\n{old[:200]}")
        out = out.replace(old, new)
    return src, out


plans = [(p, *apply(p, e)) for p, e in ((FORGE, FORGE_EDITS), (STUDIO, STUDIO_EDITS), (SCRIBE, SCRIBE_EDITS))]
if DRY:
    for p, src, out in plans:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{p.name}", f"b/{p.name}"))
    sys.exit(0)
ts = time.strftime("%Y-%m-%d-%H%M%S")
backups = []
for p, src, out in plans:
    bak = ROOT / "out" / f"{p.name}.bak-{ts}-pre-print-svg"
    shutil.copy2(p, bak); backups.append((p, bak)); print(f"backup {bak}")
try:
    for p, src, out in plans:
        p.write_text(out); py_compile.compile(str(p), doraise=True)
except Exception as e:
    for p, bak in backups:
        shutil.copy2(bak, p)
    sys.exit(f"FAILED, restored from backups: {e}")
print("forge.py rev20, studio.py rev8, scribe.py rev10 applied; all compile")
