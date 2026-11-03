#!/usr/bin/env python3
# patch_scribe_honest.py rev1 - 2026-11-03 PST
# SCRIBE rev7 and prompts/scribe.md rev2: the listing says only what the buyer actually gets.
#   Read 2026-11-03: all 6 per-design listings say "bundle" for one design (the word came from the keyword); descriptions claim a
#   ZIP (HERALD uploads loose files), "vector-like" on a PNG, and "unlimited" sales (terms nobody set); 5 of 6 share one tag set
#   because the model echoed SCOUT's tag bank.
#   - The model now writes only the opening. Files, sizes, delivery, usage and the AI line are a fixed block; sizes are measured
#     from the files HERALD will upload.
#   - bundle/pack/set/collection, zip and vector are removed or refused, unless a format is really in the folder.
#   - The model is told what the artwork shows (the brief), and may copy at most 8 tags from the bank before it is asked again.
#   - Tags and materials keep to Etsy's allowed characters. HERALD rev11 sends every value now, so a bad one would fail the draft.
#   - Pack pieces are held: each would be a one-image listing until STUDIO assembles packs (ledger 7).
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing;
# the .py must compile, or both files are restored.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
PY = ROOT / "agents" / "scribe.py"
MD = ROOT / "prompts" / "scribe.md"

PROMPT_EDITS = [
    ('''do not repeat the title word-for-word, no hashtags.''',
     '''do not repeat the title word-for-word, no hashtags, only letters, numbers, spaces, hyphens and apostrophes. At most 6 may come from search_tags_buyers_use, and only if true of this design; the others must describe its subject, style or text. Never describe a background.'''),
    ('''- "description": 120 to 900 words. First 160 characters must say what it is and what the buyer gets (that is the search snippet). Then: what's included (file formats, sizes, resolution), how to use it, usage rights (personal and small-business commercial use; no reselling the files themselves), then one line disclosing that AI tools assisted the design. Plain language, short paragraphs, no emoji walls, no "Welcome to my shop".''',
     '''- "description": 60 to 150 words of plain sentences: what the design shows and what a buyer could make with it. The first 160 characters must say what it is (that is the search snippet). Do NOT mention file formats, file counts, sizes, resolution, delivery, usage rights or AI; the system adds those. No emoji, no "Welcome to my shop".'''),
    ('''- "materials": 1 to 13 short strings (e.g. "digital file", "png", "svg").''',
     '''- "materials": 1 to 13 short strings of letters, numbers and spaces only (e.g. "digital file", "png", "svg").'''),
    ('''Specific beats generic. Never invent file counts or sizes that were not given; if unknown, describe the format class only.''',
     '''Specific beats generic. A listing is ONE design: never call it a bundle, pack, set or collection, whatever the keyword says. Claim only what this_design says is in the artwork: no motif, season or color it does not name. When product_type is digital download, the title names the format and the buyer is getting a file: never call the product itself a tee, shirt or print.'''),
]

PY_EDITS = PROMPT_EDITS + [
    ('''scribe-rev6-2026-10-24.py\n''', '''scribe-rev7-2026-11-03.py\n'''),
    ('''rev6 2026-10-24 01:50 PDT — rev5 still parked''',
     '''rev7 2026-11-03 PST — the listing says only what the buyer gets. The model writes the opening; files, sizes (measured), delivery,
  usage and the AI line are a fixed block. bundle/pack/set/collection, zip and vector are removed or refused. The brief tells the
  model what the artwork shows, and at most 8 tags may be copied from SCOUT's bank. Tags and materials keep to Etsy's characters.
  Pack pieces are held until STUDIO assembles packs (ledger 7).
rev6 2026-10-24 01:50 PDT — rev5 still parked'''),
    ('''from pydantic import BaseModel, Field, ValidationError, field_validator\n''',
     '''from PIL import Image
from pydantic import BaseModel, Field, ValidationError, field_validator\n'''),
    ('''DISCLOSURE = "Designed by Elanel Make & Motion. Created with the assistance of AI tools and finished by hand."''',
     '''DISCLOSURE = "Designed by Elanel Make & Motion with the assistance of AI tools."
USAGE = "Personal and small-business commercial use. No reselling the files themselves."
FILE_MAX = 20 * 1024 * 1024     # HERALD skips anything larger (Etsy's limit), so the copy must not count it
PRINT_DPI = 300
MAX_COPIED_TAGS = 8             # the prompt says 6; past 8 the model is asked again'''),
    (r'''            if not re.fullmatch(r"[a-z0-9 \-&']+", t):''',
     r'''            if not re.fullmatch(r"[a-z0-9 \-']+", t):            # rev7: Etsy's spec does not allow &'''),
    (r'''len(t) <= TAG_MAX_LEN and not mentions(t, bad) and re.fullmatch(r"[a-z0-9 \-&']+", t):''',
     r'''len(t) <= TAG_MAX_LEN and not mentions(t, bad) and re.fullmatch(r"[a-z0-9 \-']+", t):'''),
    ('''        v = v.strip()
        if "AI" not in v and "ai tools" not in v.lower():
            v = v + "\\n\\n" + DISCLOSURE
        return v
''',
     '''        return v.strip()

    @field_validator("materials")
    @classmethod
    def material_rules(cls, v):
        clean = [" ".join(re.sub(r"[^\\w ]|_", " ", m).split()) for m in v]     # Etsy: letters, numbers and spaces only
        clean = list(dict.fromkeys(m for m in clean if m))
        if not clean:
            raise ValueError("no usable materials")
        return clean
'''),
    ('''def build_user_prompt(c: dict, clean_tags: list[str], v: dict | None = None) -> str:\n''',
     '''RENDER_NOTES = re.compile(r"(?i)\\b(?:vector|svg|cut[\\s-]?file|flat|shading|solid fills?|closed shapes?|clean edges|background|isolated|no\\s+\\w+)\\b")
BACKDROP = re.compile(r"(?i)\\s+(?:on|against|over)\\s+an?\\s+[\\w\\s-]*background")


def design_subject(v: dict) -> str:
    """What the artwork should show, from the brief. Clauses that instruct the renderer (flat, no shading, plain background) are
    dropped: a render does not always obey them, and the copy must not promise them."""
    parts = re.split(r"(?<=[,.])\\s+", BACKDROP.sub("", v.get("brief_prompt") or ""))
    return " ".join(p for p in parts if not RENDER_NOTES.search(p)).strip(" ,")


def file_lines(files: dict) -> list[str]:
    """One line per file HERALD uploads, measured from the file itself."""
    lines = []
    if files.get("svg") and (OUT / files["svg"]).stat().st_size <= FILE_MAX:
        n = len(files.get("colors") or [])
        lines.append("SVG vector file" + (f", {n} colors" if n else ""))
    for key in ("print_png", "transparent_png"):
        if not files.get(key) or (OUT / files[key]).stat().st_size > FILE_MAX:
            continue
        with Image.open(OUT / files[key]) as im:
            w, h = im.size
            clear = im.mode == "RGBA" and im.getchannel("A").getextrema()[0] == 0
        lines.append(f"PNG{', transparent background' if clear else ''}, {w} x {h} px (about {w / PRINT_DPI:.1f} x {h / PRINT_DPI:.1f} in at {PRINT_DPI} DPI)")
    return lines


def fixed_block(c: dict, files: dict) -> str:
    """The part of the description that states facts. Written here, not by the model, so it cannot drift from the files."""
    if not c.get("digital", True):
        return DISCLOSURE
    lines = file_lines(files)
    if not lines:
        raise ValueError("no file HERALD could upload")
    got = "\\n".join(f"- {l}" for l in lines)
    return (f"WHAT YOU GET\\nOne design, {len(lines)} file{'s' if len(lines) > 1 else ''}:\\n{got}\\nDownload from Etsy after purchase. Nothing is shipped.\\n\\n"
            f"USAGE\\n{USAGE}\\n\\n{DISCLOSURE}")


def build_user_prompt(c: dict, clean_tags: list[str], v: dict | None = None) -> str:\n'''),
    ('''"style": v.get("style"), "angle": v.get("name"), "text_on_design": v.get("text") or "",''',
     '''"subject": design_subject(v), "style": v.get("style"), "angle": v.get("name"), "text_on_design": v.get("text") or "",'''),
    ('''            "files_included": formats_of(files),
            "RULE": "Name ONLY the formats in files_included. If SVG is not listed, the words svg, cut file, cricut, silhouette must not appear anywhere. Describe sizes only as given.",''',
     '''            "formats": [f.split()[0] for f in formats_of(files)],
            "RULE": "Name ONLY these formats in the title and tags. If SVG is not listed, the words svg, vector, cut file, cricut, silhouette must not appear anywhere. This is ONE design: no bundle, pack, set or collection.",'''),
    ('''"cut ready", "cameo"]}\n''',
     '''"cut ready", "cameo", "vector", "vectors"]}
# rev7: every listing is one design until STUDIO assembles packs (ledger 7). HERALD uploads loose files, never an archive.
PACK_WORDS = ["bundle", "bundles", "pack", "packs", "collection", "collections", "set of", "clipart set", "design set", "png set", "svg set"]
PACK_RE = re.compile(r"(?i)(?<![a-z0-9])(?:bundles?|packs?|collections?|sets?)(?![a-z0-9])")
DELIVERY_WORDS = ["zip", "zipped", "unzip", "archive"]
# The fixed block states these from the files and the shop's terms; the model's text must not.
FACT_WORDS = ["dpi", "px", "pixel", "pixels", "resolution", "unlimited", "license", "licence", "licensed", "commercial", "resell", "resale", "reselling", "business", "ai", "file", "files", "single", "background", "backgrounds", "isolated", "flat", "shading", "cutting", "vinyl"]\n'''),
    ('''    if not (files.get("print_png") or files.get("transparent_png")):
        words.append("png")
    return words
''',
     '''    if not (files.get("print_png") or files.get("transparent_png")):
        words.append("png")
    return words + PACK_WORDS + DELIVERY_WORDS
'''),
    ('''        if v.count("|") > 4:
            raise ValueError("too many pipe separators")
''',
     '''        if v.count("|") > 4:
            raise ValueError("too many pipe separators")
        if any(v.count(ch) > 1 for ch in "%:&+"):               # rev7: Etsy allows each of these once in a title
            raise ValueError("a title may use each of % : & + only once")
'''),
    ('''def mentions(text: str, words: list[str]) -> list[str]:\n''',
     '''def drop_pack_words(text: str) -> str:
    t = re.sub(r"\\s+([,.;:!?])", r"\\1", PACK_RE.sub("", text))
    return " ".join(re.sub(r"\\|\\s*\\|", "|", t).split()).strip(" ,|-")


def mentions(text: str, words: list[str]) -> list[str]:\n'''),
    ('''    return " ".join(k.split())\n''',
     '''    return " ".join(PACK_RE.sub("", k).split())\n'''),
    ('''    text = " ".join([L.title, L.description] + L.materials)
    return sorted(set(mentions(text, missing_format_words(files))))
''',
     '''    bad = missing_format_words(files)
    return sorted(set(mentions(" ".join([L.title] + L.materials), bad) + mentions(L.description, bad + FACT_WORDS)))
'''),
    ('''    user = build_user_prompt(c, clean_tags, v)\n''',
     '''    user = build_user_prompt(c, clean_tags, v)
    block = ""
    if v:
        try:
            block = fixed_block(c, v.get("files") or {})
        except (OSError, ValueError) as e:
            return None, f"files: {e}", stripped
'''),
    ('''            files_ = v.get("files") or {}
            L, dropped = repair_tags(L, files_, clean_tags)
''',
     '''            files_ = v.get("files") or {}
            copied = set(L.tags) & {" ".join(t.lower().split()) for t in clean_tags}
            if len(copied) > MAX_COPIED_TAGS and attempt < 3:
                last_err = f"{len(copied)} tags were copied from search_tags_buyers_use. Keep at most 6; the rest must describe this design's subject, style or text."
                log(f"    attempt {attempt} tags: {len(copied)} copied from the bank")
                continue
            L, dropped = repair_tags(L, files_, clean_tags)
'''),
    ('''            if mentions(L.title, bad_words):
                L.title = " ".join(sanitize_copy(L.title, files_).split())[:TITLE_MAX]; log(f"    title sanitized -> {L.title}")
            L.materials = [m for m in (sanitize_copy(m, files_) for m in L.materials) if m.strip()] or ["digital file"]
            if mentions(L.description, bad_words):
                new = rewrite_description(L.description, mentions(L.description, bad_words), files_, reasoning_budget, log)
''',
     '''            if mentions(L.title, bad_words) or PACK_RE.search(L.title):
                L.title = drop_pack_words(sanitize_copy(L.title, files_))[:TITLE_MAX]; log(f"    title sanitized -> {L.title}")
            L.materials = [m for m in (sanitize_copy(m, files_) for m in L.materials) if m.strip() and not mentions(m, PACK_WORDS + DELIVERY_WORDS)] or ["digital file"]
            if mentions(L.description, bad_words + FACT_WORDS):
                new = rewrite_description(L.description, mentions(L.description, bad_words + FACT_WORDS), files_, reasoning_budget, log)
'''),
    ('''                    L.description = sanitize_copy(L.description, files_); log("    description sanitized mechanically (fallback)")
                if "AI" not in L.description and "ai tools" not in L.description.lower():
                    L.description += "\\n\\n" + DISCLOSURE
''',
     '''                    L.description = sanitize_copy(L.description, files_); log("    description sanitized mechanically (fallback)")
'''),
    ('''                continue
        return L, "", stripped
''',
     '''                continue
            if c.get("digital", True) and not mentions(L.title, ["png", "svg"]):
                last_err = "The title must name the format the buyer gets, and must not call the product a tee, shirt or print."
                log(f"    attempt {attempt} title names no format: {L.title[:60]}")
                continue
            L.description = L.description.rstrip() + "\\n\\n" + block
        return L, "", stripped
'''),
    ('''    todo = []
    for d in designs:
''',
     '''    todo, held = [], 0
    for d in designs:
'''),
    ('''                todo.append((concepts.get(d["concept_id"]''',
     '''                if re.fullmatch(r"piece_\\d{2}", v.get("name") or ""):     # rev7: one image of a pack is not a listing (ledger 7)
                    held += 1; continue
                todo.append((concepts.get(d["concept_id"]'''),
    ('''    log(f"[{datetime.now():%Y-%m-%d %H:%M}] SCRIBE: {len(todo)} approved''',
     '''    if held:
        log(f"{held} approved pack piece(s) held: STUDIO does not assemble packs yet (ledger 7)")
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] SCRIBE: {len(todo)} approved'''),
]

MD_HEADER = "<!-- prompts/scribe.md rev2 - 2026-11-03 PST: one design, no bundle words; the model writes only the opening -->\n"

py_src, md_src = PY.read_text(), MD.read_text()
if "scribe-rev7-2026-11-03.py" in py_src:
    print("scribe.py already has rev7; nothing to do"); sys.exit(0)


def apply(name, src, edits):
    out = src
    for old, new in edits:
        if out.count(old) != 1:
            print(f"{name}: anchor found {out.count(old)}x, expected 1 — not patching anything:\n  {old[:120]}"); sys.exit(1)
        out = out.replace(old, new)
    return out


py_out = apply("scribe.py", py_src, PY_EDITS)
md_out = MD_HEADER + apply("scribe.md", md_src, PROMPT_EDITS)

if DRY:
    for name, src, out in (("agents/scribe.py", py_src, py_out), ("prompts/scribe.md", md_src, md_out)):
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), name, name, n=0))
    print("\ndry run: nothing written"); sys.exit(0)

stamp = time.strftime("%Y-%m-%d-%H%M%S")
backups = []
for p, out in ((PY, py_out), (MD, md_out)):
    b = ROOT / "out" / f"{p.name}.bak-{stamp}-pre-scribe-rev7"
    shutil.copy2(p, b); backups.append((p, b))
    p.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    for p, b in backups:
        shutil.copy2(b, p)
    print(f"compile failed, both files restored: {e}"); sys.exit(1)
for p, b in backups:
    print(f"patched {p.relative_to(ROOT)}; backup {b.relative_to(ROOT)}")
