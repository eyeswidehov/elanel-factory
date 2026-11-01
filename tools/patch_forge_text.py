#!/usr/bin/env python3
# patch_forge_text.py rev1 - 2026-11-01 04:30 PST
# FORGE rev10: text control.
#   1. Text sources, in order: concept["phrases"] (Hov, BENCH card) > seeds/phrases/<niche>.txt (phrase bank) > model (fallback).
#      With phrases available, every lettered variant must use one of them verbatim (may split across lines); validated, retried.
#      FORGE_TEXT_FALLBACK=none in .env -> no phrases means no text at all (flip this once the banks are mined).
#   2. Ban list: product/format words (hat, shirt, svg, png, bundle, custom, personalized, ...) can never be rendered text.
#   3. Fake-transparency guard: "transparent"/"checkerboard" stripped from prompts; final prompt forbids a checkerboard.
#   4. Each render record carries text_source (hov | bank | model | none) so wins/losses can be counted per phrase and source.
# Requires FORGE rev9b. Anchors must occur exactly once. Backup to out/. Idempotent.
import sys, shutil, py_compile, time, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "forge.py"
src = PY.read_text()
if "rev9b" not in src:
    print("FORGE rev9b not applied; run patch_forge_render_packs.py first"); sys.exit(1)
if "def text_options(" in src:
    print("forge.py already has rev10 text control; nothing to do"); sys.exit(0)

TEXT_BLOCK = '''

# ---------------------------------------------------------------- rev10: text control
BANNED_TEXT_WORDS = ("hat", "hats", "cap", "caps", "shirt", "shirts", "tee", "tees", "t-shirt", "sweatshirt", "sweatshirts",
                     "hoodie", "hoodies", "crewneck", "svg", "png", "dtf", "pdf", "jpg", "bundle", "bundles", "pack", "clipart",
                     "design", "designs", "custom", "personalized", "personalised", "template", "file", "files", "sublimation",
                     "cricut", "cut", "printable", "digital", "download", "transfer", "mockup")
_PHRASES_DIR = ROOT / "seeds" / "phrases"

def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9&' ]+", " ", (s or "").lower()).split())

def banned_in(text: str) -> list:
    t = _norm(text)
    return [w for w in BANNED_TEXT_WORDS if re.search(r"\\b" + re.escape(w) + r"\\b", t)]

def text_options(c) -> tuple:
    """(phrases, source). Hov's card phrases override the niche bank; banned or over-long phrases are dropped."""
    def clean(lst):
        out = []
        for p in lst or []:
            p = " ".join(str(p).split()).strip()
            if p and not p.startswith("#") and not banned_in(p) and len(p) <= 48 and p not in out:
                out.append(p)
        return out
    hov = clean(c.get("phrases"))
    if hov:
        return hov, "hov"
    f = _PHRASES_DIR / f"{c.get('niche', 'default')}.txt"
    if f.exists():
        bank = clean(f.read_text().splitlines())
        if bank:
            kw = _norm(c.get("keyword", "")); kwset = set(kw.split())
            # prefer phrases sharing a word with the keyword, then the rest; cap what the model sees
            bank.sort(key=lambda p: -len(kwset & set(_norm(p).split())))
            return bank[:24], "bank"
    return [], ("model" if os.environ.get("FORGE_TEXT_FALLBACK", "model") != "none" else "none")

def text_rule(opts, source) -> str:
    base = ("The keyword and the tags describe the PRODUCT a buyer searches for; they are never the text on the design. "
            "Never render product or format words (hat, shirt, svg, png, bundle, custom, personalized, design, template, file). ")
    if opts:
        return base + ("Every variant that carries text must use ONE phrase from text_options exactly as written (you may split it "
                       "across lines at word boundaries; do not change, add or drop words). Use a different phrase per variant where "
                       "possible. A variant may also carry no text (lines: []).")
    if source == "none":
        return base + "No phrases are available: every variant has \\"lines\\": [] and no text at all."
    return base + ("Write short words a buyer would actually wear (2 to 5 words): a saying, a joke, a name-style line or a date "
                   "line that fits the theme. If nothing good fits, use lines: [].")

def check_text_choice(variants, opts, source) -> str:
    """'' if every variant's text is allowed, else an error for the retry message."""
    allowed = {_norm(p) for p in opts}
    for v in variants:
        t = " ".join(v.lines)
        if not t.strip():
            continue
        bad = banned_in(t)
        if bad:
            return f"variant {v.name} renders product word(s) {bad} as text: '{t}'. Use a buyer phrase or no text."
        if opts and _norm(t) not in allowed:
            return f"variant {v.name} text '{t}' is not one of text_options; use one exactly or no text."
        if source == "none":
            return f"variant {v.name} has text '{t}' but no text is allowed; set lines: []."
    return ""

_FAKE_ALPHA = re.compile(r",?\\s*\\b(?:on a |with a |against a )?(?:transparent|checkerboard|checkered|transparency)\\b(?: background| grid| pattern)?", re.I)
def strip_fake_alpha(prompt: str) -> str:
    return re.sub(r"\\s{2,}", " ", _FAKE_ALPHA.sub("", prompt)).strip(" ,")
'''

EDITS = [
    # 1. text block after the pack helpers (anchor: start of brief_user_prompt)
    ("\n\ndef brief_user_prompt(c, entries, picks=None):\n",
     TEXT_BLOCK + "\n\ndef brief_user_prompt(c, entries, picks=None):\n"),
    # 2. normal brief: text options + rule
    ('''        "styles": styles_block(picks) if picks else [],''',
     '''        "styles": styles_block(picks) if picks else [],
        "text_options": text_options(c)[0],
        "text_rule": text_rule(*text_options(c)),'''),
    # 3. pack brief: same
    ('''        "pack_rule": "One style, one palette, " + str(n) + " distinct pieces. Name the pieces piece_01.. in order. Pieces must read as a matched set at thumbnail size.",''',
     '''        "pack_rule": "One style, one palette, " + str(n) + " distinct pieces. Name the pieces piece_01.. in order. Pieces must read as a matched set at thumbnail size.",
        "text_options": text_options(c)[0],
        "text_rule": text_rule(*text_options(c)) + " In a pack, pieces without a fitting phrase carry no text.",'''),
    # 4. validate text choice after WARDEN, before the pack count check
    ('''        if pack_n and len(b.variants) < max(4, int(pack_n * 0.75)):''',
     '''        opts, tsrc = text_options(c)                                    # rev10: text must come from the allowed source
        terr = check_text_choice(b.variants, opts, tsrc)
        if terr:
            err = "text: " + terr; log(f"    attempt {attempt} {err}"); continue
        if pack_n and len(b.variants) < max(4, int(pack_n * 0.75)):'''),
    # 5. stamp text_source, strip fake alpha in the brief
    ('''            v.prompt = strip_finish_echo(v.prompt)
        return b, ""''',
     '''            v.prompt = strip_fake_alpha(strip_finish_echo(v.prompt))
        b._text_source = tsrc
        return b, ""'''),
    # 6. brief record keeps text_source
    ('''            rec["pack"] = is_pack(c); rec["pack_size"] = pack_size(c) if rec["pack"] else 0   # rev9''',
     '''            rec["pack"] = is_pack(c); rec["pack_size"] = pack_size(c) if rec["pack"] else 0   # rev9
            rec["text_source"] = getattr(b, "_text_source", "model")                            # rev10'''),
    # 7. final prompt: strip fake alpha, forbid checkerboard
    ('''    vp = strip_finish_echo(v["prompt"])''',
     '''    vp = strip_fake_alpha(strip_finish_echo(v["prompt"]))   # rev10'''),
    ('''    parts.append("Isolated on a plain white background, centered, no mockup, no watermark.")''',
     '''    parts.append("Isolated on a solid plain white background, centered, no mockup, no watermark, no checkerboard or transparency grid pattern.")   # rev10'''),
    # 8. render record carries text_source
    ('''    return {"variant_id": f"{brief['concept_id']}-{v['name']}-{seed}", "name": v["name"], "style": v["style"], "style_id": v.get("style_id", ""),''',
     '''    return {"variant_id": f"{brief['concept_id']}-{v['name']}-{seed}", "name": v["name"], "style": v["style"], "style_id": v.get("style_id", ""),
            "text_source": brief.get("text_source", "") if (v.get("lines") or v.get("text")) else "none",   # rev10'''),
]
for old, _ in EDITS:
    n = src.count(old)
    if n != 1:
        print(f"anchor found {n}x, expected 1 — not patching:\n  {old[:140]}"); sys.exit(1)
out = src
for o, n in EDITS:
    out = out.replace(o, n)
stamp = time.strftime("%Y-%m-%d-%H%M"); bak = ROOT / "out" / f"forge.py.bak-{stamp}-pre10"
shutil.copy(PY, bak); PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy(bak, PY); print("compile failed, restored:", e); sys.exit(1)
(ROOT / "seeds" / "phrases").mkdir(parents=True, exist_ok=True)
print(f"backup: {bak}")
print(f"forge.py rev10: {len(EDITS)} edits applied; seeds/phrases/ exists")
