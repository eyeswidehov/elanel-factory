#!/usr/bin/env python3
# patch_listing_rules.py rev1 - 2026-11-06 21:05 PST
# Step 8b (Hov 2026-11-06 "Yes, build it"): the Etsy listing rules, enforced in code by agents/listing_rules.py (new) reading config/factory.yaml (new).
#   SCRIBE rev14: the designer credit comes from config; the price is the ladder price by design count (price_target stays on the record);
#                 the title must have rule 2's shape (the model is asked again, then the title is repaired mechanically); prompts/scribe.md rev3 says so.
#   HERALD rev20: every listing is validated right before create_draft; a broken rule = HELD, printed with the rule, nothing sent. The price is
#                 the ladder price. The draft carries shop_section_id from the niche -> section map (ids read from Etsy once, cached in
#                 catalog/etsy-sections.json; `herald.py sections` refreshes). The done line reminds that the AI field is set by hand.
#   FOREMAN rev12: listings held by the rules are counted and listed under Needs you; new drafts get the "set the AI field" line.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diffs and writes nothing.
import sys, shutil, time, py_compile, difflib, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")

SCRIBE = ROOT / "agents" / "scribe.py"
HERALD = ROOT / "agents" / "herald.py"
FOREMAN = ROOT / "agents" / "foreman.py"
PROMPT = ROOT / "prompts" / "scribe.md"

EDITS = {
 SCRIBE: ("scribe-rev14-2026-11-06.py", [
    ("scribe-rev13-2026-11-06.py\n", "scribe-rev14-2026-11-06.py\n"),
    ("rev13 2026-11-06 PST — Etsy refuses a title",
     "rev14 2026-11-06 PST — step 8b, the Etsy listing rules (agents/listing_rules.py, config/factory.yaml): the designer credit and the price\n"
     "  come from config (the price is the ladder price by design count; price_target stays on the record); a title must have rule 2's\n"
     "  shape (at most 15 words, one comma, no pipes, no repeated word, no download filler, Bundle only for several designs): the model is\n"
     "  asked again, then `listing_rules.fix_title_shape` repairs it.\n"
     "rev13 2026-11-06 PST — Etsy refuses a title"),
    ("import httpx\nfrom PIL import Image\n", "import httpx\nfrom PIL import Image\n\nimport listing_rules                  # agents/listing_rules.py (rev14)\n"),
    ('DISCLOSURE = "Designed by Elanel Make & Motion with the assistance of AI tools."\n',
     'DISCLOSURE = listing_rules.credit()    # rev14: the one designer credit, from config/factory.yaml\n'),
    ('''            if len(CAPS_RE.findall(L.title)) > TITLE_CAPS_MAX:                   # rev13
                L.title = fix_caps(L.title)[:TITLE_MAX]; log(f"    title had too many words in capitals for Etsy -> {L.title}")
''', '''            if len(CAPS_RE.findall(L.title)) > TITLE_CAPS_MAX:                   # rev13
                L.title = fix_caps(L.title)[:TITLE_MAX]; log(f"    title had too many words in capitals for Etsy -> {L.title}")
            shape = listing_rules.title_shape_errors(L.title, files_)           # rev14: rule 2
            if shape and attempt < 3:
                last_err = "The title breaks these rules: " + "; ".join(shape) + ". " + listing_rules.TITLE_RULE_TEXT
                log(f"    attempt {attempt} title shape: {shape}")
                continue
            if shape:
                L.title = listing_rules.fix_title_shape(L.title, files_)[:TITLE_MAX]; log(f"    title reshaped mechanically -> {L.title}")
'''),
    ('"digital": c.get("digital", True), "price_target": c.get("price_target"), "files": v.get("files"),',
     '"digital": c.get("digital", True), "price_target": c.get("price_target"), "files": v.get("files"),\n'
     '               "price": listing_rules.ladder_price(listing_rules.design_count(v.get("files") or {})),      # rev14: the ladder; None = held'),
 ]),
 HERALD: ("herald-rev20-2026-11-06.py", [
    ("herald-rev19-2026-11-06.py\n", "herald-rev20-2026-11-06.py\n"),
    ("rev19 2026-11-06 PST — publish holds a listing whose saved files differ",
     "rev20 2026-11-06 PST — step 8b, the Etsy listing rules (agents/listing_rules.py, config/factory.yaml): publish validates every listing\n"
     "  right before create_draft and holds one that breaks a rule, printing the rule; the price is the ladder price by design count; the\n"
     "  draft carries shop_section_id from the niche -> section map (section ids read from Etsy once, cached in catalog/etsy-sections.json;\n"
     "  `herald.py sections` lists and refreshes them). Etsy's API has no field for the AI-generator answer: the done line says to set it by hand.\n"
     "rev19 2026-11-06 PST — publish holds a listing whose saved files differ"),
    ("import darkcheck                      # agents/darkcheck.py (rev18)\n",
     "import darkcheck                      # agents/darkcheck.py (rev18)\nimport listing_rules                  # agents/listing_rules.py (rev20)\n"),
    ('''def create_draft(c: httpx.Client, shop_id: str, L: dict, price: float) -> dict:
''', '''SECTIONS_CACHE = ROOT / "catalog" / "etsy-sections.json"


def shop_sections(c: httpx.Client, shop_id: str, refresh: bool = False) -> dict:
    """rev20: {section title: shop_section_id} from Etsy (getShopSections), cached in catalog/etsy-sections.json."""
    if SECTIONS_CACHE.exists() and not refresh:
        return json.loads(SECTIONS_CACHE.read_text())
    r = c.get(f"/shops/{shop_id}/sections"); r.raise_for_status()
    secs = {s["title"]: s["shop_section_id"] for s in r.json().get("results", [])}
    SECTIONS_CACHE.parent.mkdir(exist_ok=True); SECTIONS_CACHE.write_text(json.dumps(secs, indent=2))
    return secs


def section_id(c: httpx.Client, shop_id: str, L: dict) -> int | None:
    """rev20: the shop_section_id for this listing, or None when the config names no section. A named section that Etsy does not have raises."""
    name = listing_rules.section_name(L)
    if not name:
        return None
    secs = shop_sections(c, shop_id)
    if name not in secs:
        secs = shop_sections(c, shop_id, refresh=True)
    if name not in secs:
        raise RuntimeError(f"shop section '{name}' (config/factory.yaml) does not exist on Etsy; Shop Manager has: {list(secs)}")
    return int(secs[name])


def do_sections():
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    with client() as c:
        secs = shop_sections(c, shop_id, refresh=True)
    print(f"{len(secs)} shop section(s) on Etsy -> {SECTIONS_CACHE}")
    for t, i in secs.items():
        print(f"  {i}  {t}")
    want = set((listing_rules.config().get("sections") or {}).values()) | {listing_rules.config().get("bundle_section")}
    missing = sorted(w for w in want if w and w not in secs)
    print("config/factory.yaml names sections Etsy does not have: " + (", ".join(missing) if missing else "none"))


def create_draft(c: httpx.Client, shop_id: str, L: dict, price: float) -> dict:
'''),
    ('''        "state": "draft",
        "type": "download" if digital else "physical",
    }
''', '''        "state": "draft",
        "type": "download" if digital else "physical",
    }
    sid = section_id(c, shop_id, L)                                            # rev20
    if sid:
        body["shop_section_id"] = sid
'''),
    ('''    todo = [l for l in todo if l["variant_id"] not in dark and l["variant_id"] not in remade]
''', '''    ctx = listing_rules.Context()                                              # rev20: the listing rules, on the record
    ruled = {}
    for l in todo:
        if l["variant_id"] in dark or l["variant_id"] in remade:
            continue
        broken = ctx.validate(l)
        if broken:
            ruled[l["variant_id"]] = broken
            print(f"  {l['variant_id']}\\n    HELD by the listing rules: " + "; ".join(broken))
    todo = [l for l in todo if l["variant_id"] not in dark and l["variant_id"] not in remade and l["variant_id"] not in ruled]
'''),
    ('''        print(f"nothing ready to publish, {len(held)} held, {len(dark)} held by the dark-background check, {len(remade)} held for new copy (approve designs, run studio.py files, then scribe.py).{stale_note}"); return
''', '''        print(f"nothing ready to publish, {len(held)} held, {len(dark)} held by the dark-background check, {len(remade)} held for new copy, {len(ruled)} held by the listing rules (approve designs, run studio.py files, then scribe.py).{stale_note}"); return
'''),
    ('''            price = L.get("price_target") or 4.99
''', '''            price = ctx.price(L)                                              # rev20: the ladder; validate() held any listing it does not cover
'''),
    ('''    print(f"done — {len(todo) - skipped - failed - late} draft(s) complete, {skipped} skipped (physical), {len(held) + late} held (design not approved), {len(dark)} held (white on dark), {len(remade)} held (files newer than the copy), {failed} failed. Shop Manager > Listings > Drafts. Nothing was activated.{stale_note}")
''', '''    made = len(todo) - skipped - failed - late
    print(f"done — {made} draft(s) complete, {skipped} skipped (physical), {len(held) + late} held (design not approved), {len(dark)} held (white on dark), {len(remade)} held (files newer than the copy), {len(ruled)} held (listing rules), {failed} failed. Shop Manager > Listings > Drafts. Nothing was activated.{stale_note}")
    if made:
        print(f"NEEDS YOU: on each of the {made} new draft(s), set \\"How is this digital content created?\\" = With an AI generator in the Etsy editor before publishing (the API has no field for it).")
'''),
    ('{"auth": do_auth, "whoami": do_whoami,', '{"auth": do_auth, "sections": do_sections, "whoami": do_whoami,'),
 ]),
 FOREMAN: ("foreman-rev12-2026-11-06.py", [
    ("foreman-rev11-2026-11-06.py\n", "foreman-rev12-2026-11-06.py\n"),
    ("rev11 2026-11-06 PST — typeset's niche rotates",
     "rev12 2026-11-06 PST — step 8b: ready listings held by the Etsy listing rules (agents/listing_rules.py) are counted and listed under Needs you;\n"
     "  new drafts get the reminder to set the AI-generator field by hand (Etsy's API has no field for it).\n"
     "rev11 2026-11-06 PST — typeset's niche rotates"),
    ("import darkcheck                      # agents/darkcheck.py (rev10)\n",
     "import darkcheck                      # agents/darkcheck.py (rev10)\nimport listing_rules                  # agents/listing_rules.py (rev12)\n"),
    ('''        "dark_held": sum(1 for v in variants if v.get("status") == "approved" and darkcheck.held(v.get("files"))),   # rev10
''', '''        "dark_held": sum(1 for v in variants if v.get("status") == "approved" and darkcheck.held(v.get("files"))),   # rev10
        "rules_held": listing_rules.held_count(),                                                                  # rev12
'''),
    ('''    if after["listings_parked"]:
        L.append(f"- {after['listings_parked']} listings parked (needs_copy): SCRIBE could not write honest copy; see out/scribe log")
''', '''    if after["listings_parked"]:
        L.append(f"- {after['listings_parked']} listings parked (needs_copy): SCRIBE could not write honest copy; see out/scribe log")
    if after.get("rules_held"):                                                  # rev12
        L.append(f"- **{after['rules_held']} ready listing(s) held from Etsy by the listing rules** (title, price, section, duplicate, claims): `python3 agents/listing_rules.py` names each rule; fix the copy (scribe.py --redo --variant) or the config")
    if after["drafts_on_etsy"] > before["drafts_on_etsy"]:                       # rev12
        L.append(f"- **{after['drafts_on_etsy'] - before['drafts_on_etsy']} new draft(s): set \\"How is this digital content created?\\" = With an AI generator in the Etsy editor before publishing** (the API has no field for it)")
'''),
 ]),
 PROMPT: ("prompts/scribe.md rev3", [
    ("<!-- prompts/scribe.md rev2 - 2026-11-03 PST: one design, no bundle words; the model writes only the opening -->",
     "<!-- prompts/scribe.md rev3 - 2026-11-06 PST: title shape per the Etsy listing rules (step 8b); rev2 2026-11-03: one design, no bundle words; the model writes only the opening -->"),
    ('- "title": under 140 characters. Front-load the two strongest search phrases. Pipe-separated phrases are fine (max 4 pipes). Never ALL CAPS. No emoji.',
     '- "title": at most 15 words. Lead with the design\'s own phrase or subject, then the format word(s) that are included (SVG, PNG), then ONE short descriptor such as "Retro Christmas Shirt Design". One comma at most. No pipes (|). No word twice. No "digital download" or "instant download". Buyer-search phrases go in the tags, not the title. Never ALL CAPS. No emoji.'),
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
    bak = ROOT / "out" / f"{path.name}.bak-{STAMP}-pre-listing-rules"
    shutil.copy2(path, bak); print(f"backup {bak}")
    try:
        path.write_text(out)
        if path.suffix == ".py":
            py_compile.compile(str(path), doraise=True)
    except Exception as e:
        shutil.copy2(bak, path)
        sys.exit(f"{path.name} FAILED, restored from backup: {e}")
    print(f"{path.name}: patched ({marker}); compiles" if path.suffix == ".py" else f"{path.name}: patched ({marker})")
