#!/usr/bin/env python3
# patch_forge_packs.py rev1 - 2026-10-31 02:45 PDT
# FORGE rev9: PACK mode. A concept whose keyword says bundle/pack/clipart/elements/set/collection (or pack: true) is briefed as
# N pieces in ONE style instead of 4 angles in 4 styles. Pieces are ordinary variants downstream (render, LENS, BENCH decisions);
# STUDIO/SCRIBE/HERALD pack assembly is the next patch. Requires FORGE rev8 (style bank) already applied.
import sys, shutil, difflib, py_compile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "forge.py"
src = PY.read_text()
if "def pick_styles(" not in src:
    print("FORGE rev8 (style bank) is not applied; run patch_forge_styles.py first"); sys.exit(1)
if "def is_pack(" in src:
    print("forge.py already has pack mode; nothing to do"); sys.exit(0)

EDITS = [
    # 1. pack helpers, inserted before brief_user_prompt
    ("\n\ndef brief_user_prompt(c, entries, picks=None):\n",
     '''

# ---------------------------------------------------------------- rev9: packs
PACK_WORDS = ("bundle", "pack", "clipart", "clip art", "elements", "set", "collection")
TEXT_PACK_WORDS = ("svg", "quote", "quotes", "saying", "sayings", "shirt design", "t-shirt design", "tee design")
ELEMENT_WORDS = ("clipart", "clip art", "elements", "element")
PACK_SYSTEM_SUFFIX = """

This is a PACK brief. Return the same JSON shape, but "variants" holds exactly {n} entries named "piece_01" through "piece_{n:02d}".
ALL pieces share the ONE style given in the input ("pack_style") and one palette, so the pack looks like a matched set.
Each piece is a DIFFERENT subject (for clipart/element packs) or a DIFFERENT short saying (for text packs); no two pieces alike;
vary composition and scale. A piece that needs no words has "lines": []. Set "style_id" on every piece to the given style_id."""

def is_pack(c) -> bool:
    k = (c.get("keyword") or "").lower()
    return bool(c.get("pack")) or any(re.search(r"\\b" + re.escape(w) + r"s?\\b", k) for w in PACK_WORDS)

def pack_size(c) -> int:
    if c.get("pack_size"): return int(c["pack_size"])
    k = (c.get("keyword") or "").lower()
    return 16 if any(w in k for w in ELEMENT_WORDS) else 10

def pack_style_for(c, picks):
    k = (c.get("keyword") or "").lower()
    slot = "typographic" if any(w in k for w in TEXT_PACK_WORDS) else "illustrative"
    return picks[slot]

def pack_user_prompt(c, entries, style, n):
    clean_tags = [t for t in (c.get("tag_bank") or []) if not check_text(t, entries)]
    k = (c.get("keyword") or "").lower()
    kind = "text pack: each piece is a different short saying (2 to 6 words) that buyers of this keyword would wear or cut" \\
        if any(w in k for w in TEXT_PACK_WORDS) else \\
        "element pack: each piece is a different single subject or motif for this theme; most pieces have no words, a few may carry one short word"
    return json.dumps({
        "mode": "pack", "pieces": n, "pack_kind": kind,
        "keyword": c["keyword"],
        "sold_as": "digital download (SVG/PNG files)" if c.get("digital", True) else "printed on garments (DTF transfer)",
        "price_target_usd": c.get("price_target"),
        "what_buyers_search": clean_tags[:15],
        "niche": c.get("niche", "default"),
        "finish": finish_for(c),
        "finish_rule": FINISH[finish_for(c)] + (" BRIEF RULE FOR FLAT: describe SHAPES and LETTERING only. Never name a material, fabric, texture, lighting or surface." if finish_for(c) == "flat" else ""),
        "pack_style": {"style_id": style["id"], "lead": style["lead"], "text_role": style.get("text_role", "lead"),
                       "art_direction": style["art_direction"], "palette_hint": style.get("palette_hint", "choose one palette and keep it for every piece")},
        "pack_rule": "One style, one palette, " + str(n) + " distinct pieces. Name the pieces piece_01.. in order. Pieces must read as a matched set at thumbnail size.",
    }, indent=2)


def brief_user_prompt(c, entries, picks=None):
'''),
    # 2. write_brief: branch to pack prompt
    ("    system = (PROMPTS / \"forge.md\").read_text()\n    picks = pick_styles(c)\n    user = brief_user_prompt(c, entries, picks)\n",
     "    system = (PROMPTS / \"forge.md\").read_text()\n    picks = pick_styles(c)\n    pack_n = pack_size(c) if is_pack(c) else 0           # rev9\n    pack_style = pack_style_for(c, picks) if pack_n else None\n    if pack_n:\n        system += PACK_SYSTEM_SUFFIX.format(n=pack_n)\n        user = pack_user_prompt(c, entries, pack_style, pack_n)\n    else:\n        user = brief_user_prompt(c, entries, picks)\n"),
    # 3. validation + stamping
    ("        valid_ids = {s[\"id\"] for s in load_styles()}\n        for v in b.variants:                                   # rev8: stamp the assigned style, strip echoed finish text\n            if v.style_id not in valid_ids:\n                v.style_id = picks.get(v.name, picks[\"wildcard\"])[\"id\"]\n            v.prompt = strip_finish_echo(v.prompt)\n        return b, \"\"",
     "        if pack_n and len(b.variants) < max(4, int(pack_n * 0.75)):\n            err = f\"pack needs {pack_n} pieces, got {len(b.variants)}\"; log(f\"    attempt {attempt} {err}\"); continue\n        valid_ids = {s[\"id\"] for s in load_styles()}\n        for v in b.variants:                                   # rev8: stamp the assigned style, strip echoed finish text\n            if pack_n:\n                v.style_id = pack_style[\"id\"]                   # rev9: one style per pack, no matter what the model echoed\n            elif v.style_id not in valid_ids:\n                v.style_id = picks.get(v.name, picks[\"wildcard\"])[\"id\"]\n            v.prompt = strip_finish_echo(v.prompt)\n        return b, \"\""),
    # 4. brief record carries pack flags
    ("            rec.update(b.model_dump()); rec[\"finish\"] = finish_for(c); rec[\"status\"] = \"ready\"; ok += 1",
     "            rec.update(b.model_dump()); rec[\"finish\"] = finish_for(c); rec[\"status\"] = \"ready\"; ok += 1\n            rec[\"pack\"] = is_pack(c); rec[\"pack_size\"] = pack_size(c) if rec[\"pack\"] else 0   # rev9"),
]
for old, _ in EDITS:
    n = src.count(old)
    if n != 1: print(f"anchor found {n}x, expected 1 — not patching:\n  {old[:140]}"); sys.exit(1)
out = src
for o, n in EDITS: out = out.replace(o, n)
stamp = time.strftime("%Y-%m-%d-%H%M")
bak = ROOT / "out" / f"forge.py.bak-{stamp}-prepack"; shutil.copy(PY, bak); PY.write_text(out)
try: py_compile.compile(str(PY), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy(bak, PY); print("compile failed, restored:\n", e); sys.exit(1)
print(f"backup: {bak}")
print("".join(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "forge.py rev8", "forge.py rev9", n=0))[:5000])

# dry check: which approved concepts are packs, and their size/style
import json, random
sys.path.insert(0, str(ROOT / "agents")); import importlib; forge = importlib.import_module("forge")
q = json.load(open(ROOT / "queue" / "01-concepts.json"))["queue"]
packs = [c for c in q if c.get("status") in ("approved", "hov_star") and forge.is_pack(c)]
print(f"\n=== {len(packs)} approved concepts would brief as packs ===")
rng = random.Random(3)
for c in packs[:30]:
    st = forge.pack_style_for(c, forge.pick_styles(c, rng))
    print(f"  {forge.pack_size(c):2} pcs  {forge.finish_for(c):4}  [{st['id']}]  {c['keyword']}")
print("\nnext: python3 agents/forge.py brief --redo --limit 1 on a pack concept, then render --concept <id> --seeds 1")
