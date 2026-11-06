#!/usr/bin/env python3
# patch_forge_house.py rev1 - 2026-11-05 PST
# FORGE rev19 + selfcheck rev4 (Hov 2026-11-05: two house styles). A '#@styles house: a, b' line in seeds/<niche>.txt gives the niche
#   a house look: every concept is drawn in ONE of those 1-2 styles (the least used tonight that fits the finish, so the two alternate),
#   and its 4 variants are 4 ideas in that one look (words / subject / scene / free) instead of typographic / illustrative / emblem /
#   wildcard in 4 different looks. No forced emblem. The house list is also the niche's strict list: waiting briefs in other styles are
#   held at render and re-briefed (rev18 machinery). Without the line nothing changes. selfcheck fails a house line that isn't 1-2 known ids.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FORGE, CHECK = ROOT / "agents" / "forge.py", ROOT / "agents" / "selfcheck.py"
if "forge-rev19-2026-11-05.py" in FORGE.read_text():
    print("forge.py already has rev19; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

FORGE_EDITS = [
    (r'''forge-rev18-2026-11-03.py
''', r'''forge-rev19-2026-11-05.py
'''),
    (r'''rev18 2026-11-03 PST — '#@styles strict' in a seed file''',
     r'''rev19 2026-11-05 PST — '#@styles house: a, b' in a seed file: every concept in that niche is drawn in ONE house style (1-2 listed,
  alternating), and its 4 variants are 4 ideas in that look (words / subject / scene / free). No forced emblem. The house list is the
  niche's strict list, so waiting briefs in other styles are held and re-briefed.
rev18 2026-11-03 PST — '#@styles strict' in a seed file'''),
    (r'''VARIANT_NAMES = ["typographic", "illustrative", "emblem", "wildcard"]
''', r'''VARIANT_NAMES = ["typographic", "illustrative", "emblem", "wildcard"]
HOUSE_NAMES = ["words", "subject", "scene", "free"]                  # rev19: a house-look concept: 4 ideas, one style
'''),
    (r'''        if v not in VARIANT_NAMES and not re.fullmatch(r"piece_\d{2}", v):   # rev9: pack pieces
            raise ValueError(f"variant name must be one of {VARIANT_NAMES} or piece_NN")
''', r'''        if v not in VARIANT_NAMES + HOUSE_NAMES and not re.fullmatch(r"piece_\d{2}", v):   # rev9: pack pieces; rev19: house names
            raise ValueError(f"variant name must be one of {VARIANT_NAMES}, {HOUSE_NAMES} or piece_NN")
'''),
    (r'''        if sorted(names) != sorted(VARIANT_NAMES):
            raise ValueError(f"need exactly one of each: {VARIANT_NAMES}, got {names}")
''', r'''        if sorted(names) not in (sorted(VARIANT_NAMES), sorted(HOUSE_NAMES)):   # rev19
            raise ValueError(f"need exactly one of each: {VARIANT_NAMES} (or {HOUSE_NAMES} for a house look), got {names}")
'''),
    (r'''def strict_styles(niche: str) -> set:
    """The only styles a niche may use when its seed file has a '#@styles strict' line: its prefer list. Empty = not strict. rev18"""
''', r'''def house_styles(niche: str) -> list:
    """The niche's house look: '#@styles house: a, b' in seeds/<niche>.txt, 1 or 2 style ids in order. Empty = no house look. rev19
    With a house look every variant of a concept is drawn in ONE of these styles; the four variants differ by idea, not by look."""
    f = ROOT / "seeds" / f"{niche}.txt"
    if not f.exists():
        return []
    for line in f.read_text().splitlines():
        m = re.match(r"\s*#\s*@styles\s+house\s*:\s*(.*)$", line, re.I)
        if m:
            return [x.strip() for x in m.group(1).split(",") if x.strip()]
    return []


def strict_styles(niche: str) -> set:
    """The only styles a niche may use when its seed file has a '#@styles strict' line: its prefer list. Empty = not strict. rev18"""
    house = house_styles(niche)                                          # rev19: a house look is the strictest list
    if house:
        return set(house)
'''),
    (r'''    styles = load_styles(); usage = _load_usage(); fin = finish_for(c); text = _theme_text(c)
''', r'''    styles = load_styles(); usage = _load_usage(); fin = finish_for(c); text = _theme_text(c)
    listed = [s for s in styles if s["id"] in house_styles(c.get("niche", "default"))]   # rev19: one look per concept, four ideas
    if listed:
        fits = [s for s in listed if fin in s.get("finish", [])] or listed
        key = lambda s: f"house:{c.get('niche', 'default')}:{fin}:{s['id']}"   # counted per niche and finish, so the two alternate
        low = min(usage.get(key(s), 0) for s in fits)
        s = rng.choice([x for x in fits if usage.get(key(x), 0) == low])
        usage[key(s)] = low + 1; usage[s["id"]] = usage.get(s["id"], 0) + 1
        try: _usage_file().write_text(json.dumps(usage, indent=1))
        except Exception: pass
        return {name: s for name in HOUSE_NAMES}
'''),
    (r'''    slot = "typographic" if any(w in k for w in TEXT_PACK_WORDS) else "illustrative"
    return picks[slot]
''', r'''    slot = "typographic" if any(w in k for w in TEXT_PACK_WORDS) else "illustrative"
    return picks.get(slot) or next(iter(picks.values()))               # rev19: house picks have no slots
'''),
    (r'''def is_pack(c) -> bool:
''', r'''HOUSE_SYSTEM_SUFFIX = """

This niche has a HOUSE LOOK, and it replaces the four angles above. All 4 variants use the ONE style given under "styles" (same style_id,
same techniques, one palette), so they look like one shop made them. They differ by IDEA, not by look. Name them exactly:
1. "words": the phrase is the design; lettering in the house style, with at most a few small accents from the concept.
2. "subject": one central subject from the concept (a character, animal or object), large; the words small beneath it, or no words.
3. "scene": that subject doing something in a small, simple vignette, with the words worked into the composition.
4. "free": the next idea a top seller in this niche would make, still in the house style.
No badge, crest, seal, patch or emblem unless the house style itself is an emblem style. Use the JSON shape above with these four names."""

def is_pack(c) -> bool:
'''),
    (r'''    if pack_n:
        system += PACK_SYSTEM_SUFFIX.format(n=pack_n)
        user = pack_user_prompt(c, entries, pack_style, pack_n)
    else:
        user = brief_user_prompt(c, entries, picks)
''', r'''    house = bool(house_styles(c.get("niche", "default"))) and not pack_n   # rev19
    if pack_n:
        system += PACK_SYSTEM_SUFFIX.format(n=pack_n)
        user = pack_user_prompt(c, entries, pack_style, pack_n)
    else:
        if house: system += HOUSE_SYSTEM_SUFFIX
        user = brief_user_prompt(c, entries, picks)
'''),
    (r'''        if pack_n and len(b.variants) < max(4, int(pack_n * 0.75)):
''', r'''        if house and sorted(v.name for v in b.variants) != sorted(HOUSE_NAMES):   # rev19
            err = f"house look: name the variants exactly {HOUSE_NAMES}"; log(f"    attempt {attempt} {err}"); continue
        if pack_n and len(b.variants) < max(4, int(pack_n * 0.75)):
'''),
    (r'''            elif v.style_id not in valid_ids:
                v.style_id = picks.get(v.name, picks["wildcard"])["id"]
''', r'''            elif house or v.style_id not in valid_ids:             # rev19: a house brief always carries its one style
                v.style_id = (picks.get(v.name) or picks.get("wildcard") or next(iter(picks.values())))["id"]
'''),
    (r'''        user = json.dumps({**json.loads(brief_user_prompt(concept, entries)),
''', r'''        hs = [s for s in load_styles() if s["id"] == v.get("style_id") and s["id"] in house_styles(c.get("niche", "default"))]   # rev19: a house fix keeps its look
        user = json.dumps({**json.loads(brief_user_prompt(concept, entries, {v["name"]: hs[0]} if hs else None)),
'''),
    (r'''                nv = Variant(**vs[0])
''', r'''                nv = Variant(**vs[0])
                if hs: nv.style_id = hs[0]["id"]
'''),
    (r'''            if p or a:
                print(f"{f.stem:14} prefer {len(p):2}  avoid {len(a):2}" + ("  STRICT" if strict_styles(f.stem) else "") + (f"   UNKNOWN: {sorted((p | a) - ids)}" if (p | a) - ids else ""))
''', r'''            h = house_styles(f.stem)                                   # rev19
            if p or a or h:
                print(f"{f.stem:14} prefer {len(p):2}  avoid {len(a):2}" + (f"  HOUSE {', '.join(h)}" if h else "  STRICT" if strict_styles(f.stem) else "") + (f"   UNKNOWN: {sorted((p | a | set(h)) - ids)}" if (p | a | set(h)) - ids else ""))
'''),
]

CHECK_EDITS = [
    (r'''selfcheck-rev3-2026-11-03.py
''', r'''selfcheck-rev4-2026-11-05.py
'''),
    (r'''rev3 2026-11-03 PST — a strict style list''', r'''rev4 2026-11-05 PST — a house look ('#@styles house:') must be 1 or 2 known styles; a niche with one skips the 4-style strict rule.
rev3 2026-11-03 PST — a strict style list'''),
    (r'''        strict = forge.strict_styles(f.stem)
        if strict and len(strict & ids) < 4:
''', r'''        strict = forge.strict_styles(f.stem)
        house = forge.house_styles(f.stem)                                  # rev4
        if house and (len(house) > 2 or set(house) - ids):
            bad[f.stem] = f"house look must be 1 or 2 known styles, got {house}"
        elif strict and not house and len(strict & ids) < 4:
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


plans = [(p, *apply(p, e)) for p, e in ((FORGE, FORGE_EDITS), (CHECK, CHECK_EDITS))]
if DRY:
    for p, src, out in plans:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{p.name}", f"b/{p.name}"))
    sys.exit(0)
ts = time.strftime("%Y-%m-%d-%H%M%S")
backups = []
for p, src, out in plans:
    bak = ROOT / "out" / f"{p.name}.bak-{ts}-pre-house"
    shutil.copy2(p, bak); backups.append((p, bak)); print(f"backup {bak}")
try:
    for p, src, out in plans:
        p.write_text(out); py_compile.compile(str(p), doraise=True)
except Exception as e:
    for p, bak in backups:
        shutil.copy2(bak, p)
    sys.exit(f"FAILED, restored from backups: {e}")
print("forge.py rev19 and selfcheck.py rev4 applied; both compile")
