#!/usr/bin/env python3
# patch_forge_styles.py rev2 - 2026-10-31 01:35 PDT (rev2: 5:1 theme weight on slots, wildcard pure LRU)
# FORGE rev8: style bank wiring.
#   forge.py: FINISH["rich"] -> print-ready rule (full color allowed); Variant gains style_id; pick_styles() chooses 4 styles per
#             concept from prompts/styles.yaml (theme-weighted, finish-filtered, least-recently-used per night, text quota);
#             brief_user_prompt carries the picks; write_brief stamps style_id and strips echoed finish text; final_prompt strips
#             echoes too (covers old briefs); render records carry style_id.
#   forge.md: rev5 — palette rule scoped to flat, assigned-style rule, style_id in the JSON shape.
# Every anchor must occur exactly once or nothing is written. Idempotent. Backups in out/.
import sys, shutil, difflib, py_compile, time, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "forge.py"
MD = ROOT / "prompts" / "forge.md"
py = PY.read_text(); md = MD.read_text()
if "def pick_styles(" in py:
    print("forge.py already patched; nothing to do"); sys.exit(0)

PY_EDITS = [
    # 1. rich finish = print-ready rule, not a look
    ('    "rich": "Finish: screen-print illustration style with clean shading and highlights, bold outlines, 4 to 6 colors.",',
     '    "rich": "Print-ready: full color is allowed, including gradients, glows, soft shadows, painterly or photographic rendering. The subject is isolated with clean edges, nothing thinner than a pencil line, and no text other than the specified words.",   # rev8: the look comes from the assigned style'),
    # 2. schema
    ('    style: str = Field(min_length=3, max_length=80)\n    lines: list[str] = Field(default_factory=list, max_length=4)',
     '    style: str = Field(min_length=3, max_length=80)\n    style_id: str = ""                                   # rev8: id from prompts/styles.yaml\n    lines: list[str] = Field(default_factory=list, max_length=4)'),
    # 3. style bank module, inserted before brief_user_prompt
    ('def brief_user_prompt(c, entries):\n',
     '''# ---------------------------------------------------------------- rev8: style bank
import yaml as _yaml
SLOT_LEAD = {"typographic": "lettering", "illustrative": "illustration", "emblem": "emblem", "wildcard": None}
_STYLES = None
_ECHO_PATTERNS = [
    r",?\\s*(?:rendered |drawn |done )?in (?:a )?screen[- ]print(?:ed)? illustration style(?: with clean shading and highlights)?(?:,? bold outlines)?(?:,? 4 to 6 colors)?",
    r",?\\s*screen[- ]print illustration style with clean shading and highlights,? bold outlines,? 4 to 6 colors",
]

def load_styles():
    global _STYLES
    if _STYLES is None:
        _STYLES = _yaml.safe_load((PROMPTS / "styles.yaml").read_text())["styles"]
    return _STYLES

def strip_finish_echo(prompt: str) -> str:
    """Remove the old finish sentence the brief model kept copying into its own prompt (every render looked the same)."""
    out = prompt
    for pat in _ECHO_PATTERNS:
        out = re.sub(pat, "", out, flags=re.I)
    return re.sub(r"\\s{2,}", " ", out).strip(" ,")

def _usage_file():
    return OUT / f"style-usage-{datetime.now():%Y-%m-%d}.json"

def _load_usage():
    p = _usage_file()
    try: return json.loads(p.read_text())
    except Exception: return {}

def _theme_text(c) -> str:
    return " ".join([c.get("keyword", ""), c.get("niche", ""), " ".join((c.get("tag_bank") or [])[:15])]).lower()

def pick_styles(c, rng=None):
    """Four styles for one concept: one per lead slot + a wildcard from the whole bank.
    slot weight = (1 + 4 * theme hits) / (1 + uses tonight); wildcard = 1 / (1 + uses); finish-filtered; no style twice in one concept;
    text quota: at least one pick has text_role support/none (the wildcard is swapped if needed)."""
    rng = rng or random
    styles = load_styles(); usage = _load_usage(); fin = finish_for(c); text = _theme_text(c)
    def hits(s):
        return sum(1 for t in s.get("themes", []) if re.search(r"\\b" + re.escape(t.lower()) + r"s?\\b", text))
    def weight(s, themed=True):
        # slots: 5x per theme hit so a wedding concept mostly draws wedding styles; wildcard: pure least-recently-used (the surprise slot)
        return ((1.0 + 4.0 * hits(s)) if themed else 1.0) / (1.0 + usage.get(s["id"], 0))
    pool = [s for s in styles if fin in s.get("finish", [])]
    picks, used = {}, set()
    for slot in ("typographic", "illustrative", "emblem", "wildcard"):
        lead = SLOT_LEAD[slot]
        cands = [s for s in pool if s["id"] not in used and (lead is None or s["lead"] == lead)]
        if not cands:
            cands = [s for s in pool if s["id"] not in used] or pool
        ws = [weight(s, themed=(lead is not None)) for s in cands]
        s = rng.choices(cands, weights=ws, k=1)[0]
        picks[slot] = s; used.add(s["id"])
    if all(p.get("text_role", "lead") == "lead" for p in picks.values()):
        alt = [s for s in pool if s["id"] not in used and s.get("text_role", "lead") != "lead"]
        if alt:
            s = rng.choices(alt, weights=[weight(x) for x in alt], k=1)[0]
            used.discard(picks["wildcard"]["id"]); picks["wildcard"] = s; used.add(s["id"])
    for s in picks.values():
        usage[s["id"]] = usage.get(s["id"], 0) + 1
    try: _usage_file().write_text(json.dumps(usage, indent=1))
    except Exception: pass
    return picks

def styles_block(picks):
    return [{"slot": slot, "style_id": s["id"], "lead": s["lead"], "text_role": s.get("text_role", "lead"),
             "art_direction": s["art_direction"], "palette_hint": s.get("palette_hint", "choose from the subject")}
            for slot, s in picks.items()]


def brief_user_prompt(c, entries, picks=None):
'''),
    # 4. picks into the user turn
    ('        "finish_rule": FINISH[finish_for(c)] + (" BRIEF RULE FOR FLAT: describe SHAPES and LETTERING only. Never name a material, fabric, texture, lighting or surface (no denim, leather, wood, glitter, pearls with highlights, stitching, grain, embossing, metallic). Pearls become plain circles; denim becomes a solid blue shape." if finish_for(c) == "flat" else ""),\n    }, indent=2)',
     '        "finish_rule": FINISH[finish_for(c)] + (" BRIEF RULE FOR FLAT: describe SHAPES and LETTERING only. Never name a material, fabric, texture, lighting or surface (no denim, leather, wood, glitter, pearls with highlights, stitching, grain, embossing, metallic). Pearls become plain circles; denim becomes a solid blue shape." if finish_for(c) == "flat" else ""),\n        "styles": styles_block(picks) if picks else [],\n        "style_rule": "Each slot above names the STYLE for that variant. Write the variant in that style: use its techniques and vocabulary in the prompt, treat palette_hint as a starting point you may extend or replace, and copy its style_id into the variant. Never fall back to a generic badge, default type or the same look as another variant. The variant whose text_role is support or none lets the image lead with little or no text.",\n    }, indent=2)'),
    # 5. write_brief: pick, pass, stamp, strip
    ('    system = (PROMPTS / "forge.md").read_text()\n    user = brief_user_prompt(c, entries)\n',
     '    system = (PROMPTS / "forge.md").read_text()\n    picks = pick_styles(c)\n    user = brief_user_prompt(c, entries, picks)\n'),
    ('        if bad:\n            err = "blocklist phrase in brief: " + "; ".join(bad); log(f"    attempt {attempt} WARDEN: {err}"); continue\n        return b, ""',
     '        if bad:\n            err = "blocklist phrase in brief: " + "; ".join(bad); log(f"    attempt {attempt} WARDEN: {err}"); continue\n        valid_ids = {s["id"] for s in load_styles()}\n        for v in b.variants:                                   # rev8: stamp the assigned style, strip echoed finish text\n            if v.style_id not in valid_ids:\n                v.style_id = picks.get(v.name, picks["wildcard"])["id"]\n            v.prompt = strip_finish_echo(v.prompt)\n        return b, ""'),
    # 6. log line shows style_id
    ('                log(f"    {v.name:<12} {v.style}  lines={v.lines}  aspect={v.aspect}")',
     '                log(f"    {v.name:<12} [{v.style_id}] {v.style}  lines={v.lines}  aspect={v.aspect}")'),
    # 7. final_prompt strips echoes (old briefs too)
    ('    parts = [FINISH["flat"] + " Subject: " + v["prompt"].strip()] if finish == "flat" else [v["prompt"].strip()]',
     '    vp = strip_finish_echo(v["prompt"])\n    parts = [FINISH["flat"] + " Subject: " + vp] if finish == "flat" else [vp]'),
    # 8. render record carries style_id
    ('    return {"variant_id": f"{brief[\'concept_id\']}-{v[\'name\']}-{seed}", "name": v["name"], "style": v["style"],',
     '    return {"variant_id": f"{brief[\'concept_id\']}-{v[\'name\']}-{seed}", "name": v["name"], "style": v["style"], "style_id": v.get("style_id", ""),'),
    ('                                            "style": v["style"], "prompt": v["prompt"], "brief_at": b.get("briefed_at"),',
     '                                            "style": v["style"], "style_id": v.get("style_id", ""), "prompt": v["prompt"], "brief_at": b.get("briefed_at"),'),
]

MD_EDITS = [
    ("# prompts/forge.md — FORGE design-brief system prompt — rev4 — 2026-10-23 22:45 PDT",
     "# prompts/forge.md — FORGE design-brief system prompt — rev5 — 2026-10-31 01:20 PDT\n# rev5: each variant renders in an ASSIGNED STYLE from prompts/styles.yaml (input \"styles\"); the palette/screen-print rule now applies to FLAT only; rich = full color"),
    ("- Printable: limited colors, clean edges, no photographic backgrounds, no gradients that fade to nothing (they print as mud). Think screen print, not photo.",
     "- Printable, RICH finish: full color is welcome, including gradients, glows, soft shadows, painterly or photographic rendering (soft edges are screened for DTF downstream). Keep the subject isolated, avoid hairline detail, and add no text beyond the specified words. Do NOT default to a screen-print look; the look comes from the assigned style.\n- Printable, FLAT finish: limited solid colors, clean closed shapes, no texture or gradient (cut files)."),
    ("- The input tells you the \"finish\" (rich = shaded screen-print illustration; flat = cuttable vector, solid fills).",
     "- The input tells you the \"finish\" (rich = full-color print art in the assigned style; flat = cuttable vector, solid fills)."),
    ("4. wildcard — the angle a top seller in this niche would try next; surprising but still on-brief",
     "4. wildcard — the angle a top seller in this niche would try next; surprising but still on-brief\n\nEach variant has an ASSIGNED STYLE in the input under \"styles\" (slot, style_id, art_direction, palette_hint, text_role). Write that variant in that style: name its techniques in the prompt, treat palette_hint as a starting point you may extend or replace to suit the concept, and copy the style_id into the variant JSON. Two variants must never share a look. The variant whose text_role is support or none is image-led: the words are small, or absent if text_role is none."),
    ("    {\"name\": \"typographic\", \"style\": \"3 to 8 word label for BENCH\", \"lines\": [\"Cowgirl\", \"Glam\"], \"aspect\": \"square|portrait\", \"prompt\": \"the image prompt\"},",
     "    {\"name\": \"typographic\", \"style_id\": \"the style_id assigned to this slot\", \"style\": \"3 to 8 word label for BENCH\", \"lines\": [\"Cowgirl\", \"Glam\"], \"aspect\": \"square|portrait\", \"prompt\": \"the image prompt\"},"),
]

for old, _ in PY_EDITS:
    n = py.count(old)
    if n != 1: print(f"forge.py anchor found {n}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
for old, _ in MD_EDITS:
    n = md.count(old)
    if n != 1: print(f"forge.md anchor found {n}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)

npy, nmd = py, md
for o, n in PY_EDITS: npy = npy.replace(o, n)
for o, n in MD_EDITS: nmd = nmd.replace(o, n)

stamp = time.strftime("%Y-%m-%d-%H%M")
shutil.copy(PY, ROOT / "out" / f"forge.py.bak-{stamp}"); shutil.copy(MD, ROOT / "out" / f"forge.md.bak-{stamp}")
PY.write_text(npy); MD.write_text(nmd)
try:
    py_compile.compile(str(PY), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy(ROOT / "out" / f"forge.py.bak-{stamp}", PY); shutil.copy(ROOT / "out" / f"forge.md.bak-{stamp}", MD)
    print("compile failed, both files restored:\n", e); sys.exit(1)
print(f"backups: out/forge.py.bak-{stamp}, out/forge.md.bak-{stamp}")
print("".join(difflib.unified_diff(py.splitlines(True), npy.splitlines(True), "forge.py", "forge.py rev8", n=0))[:6000])
print("".join(difflib.unified_diff(md.splitlines(True), nmd.splitlines(True), "forge.md", "forge.md rev5", n=0)))

# dry run: pick styles for five approved concepts, no LLM, usage file written to out/ (harmless)
print("\n=== dry pick on 5 approved concepts (no LLM call) ===")
sys.path.insert(0, str(ROOT / "agents"))
import importlib, random as _r
forge = importlib.import_module("forge")
q = json.load(open(ROOT / "queue" / "01-concepts.json"))["queue"]
appr = [c for c in q if c.get("status") in ("approved", "hov_star")]
rng = _r.Random(7)
for c in appr[:5]:
    p = forge.pick_styles(c, rng)
    print(f"  {c['keyword']} ({forge.finish_for(c)}): " + ", ".join(f"{k}={s['id']}" for k, s in p.items()))
print("  echo strip test:", forge.strip_finish_echo("cartoon snowman reading a survival guide, rendered in screen print illustration style with clean shading and highlights, bold outlines, 4 to 6 colors including icy white, mustard yellow"))
print("\nnext: python3 agents/forge.py brief --redo --limit 2   (two concepts under the bank, llama-server up)")
