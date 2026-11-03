#!/usr/bin/env python3
# patch_etsy_attributes.py rev1 - 2026-11-03 PST
# SCRIBE rev8 + HERALD rev12: Etsy attributes (listing properties). Nothing ever set them: read 2026-11-03, a draft held 0.
#   Allowed names and ids come from catalog/etsy-properties-6844.json (herald.py attr-cache refreshes it from Etsy).
#   SCRIBE: colors are measured from the file. Craft type is fixed, because category 6844 offers only 4 and marks it required.
#     The model picks subject, holiday and occasion from Etsy's lists; a value not on the list is dropped.
#     `scribe.py --attributes` fills records that have copy but no attributes, without touching the copy.
#   HERALD: publish sets them on new drafts and reads them back. `herald.py attributes [variant_id] [--apply]` does the same for
#     existing drafts; it is a dry run unless --apply, and without a variant_id it only touches approved designs.
#   Canvas length and width stay unset: a clip art file has no canvas, and the sizes are in the description.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing;
# every file must compile, or all of them are restored.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv

SCRIBE = ("scribe-rev8-2026-11-03.py", [
    ('''scribe-rev7-2026-11-03.py\n''', '''scribe-rev8-2026-11-03.py\n'''),
    ('''rev7 2026-11-03 PST — the listing says''',
     '''rev8 2026-11-03 PST — Etsy attributes on every digital record: colors measured from the file, craft type fixed, subject, holiday
  and occasion picked by the model from Etsy's lists. `--attributes` fills records that have none, without touching the copy.
rev7 2026-11-03 PST — the listing says'''),
    ('''import argparse\nimport json\n''', '''import argparse\nimport colorsys\nimport json\n'''),
    ('''from datetime import datetime\nfrom pathlib import Path\n''', '''from collections import Counter\nfrom datetime import datetime\nfrom pathlib import Path\n'''),
    ('''NICHES = ROOT / "niches"\n''', '''NICHES = ROOT / "niches"\nPROPS_CACHE = ROOT / "catalog" / "etsy-properties-6844.json"\n'''),
    ('''MAX_COPIED_TAGS = 8             # the prompt says 6; past 8 the model is asked again\n''',
     '''MAX_COPIED_TAGS = 8             # the prompt says 6; past 8 the model is asked again
CRAFT_TYPES = ["Card making & stationery", "Collage", "Scrapbooking"]   # required by category 6844; a transparent PNG suits these 3 of its 4
COLOR_MIN_SHARE = 0.08          # a color under this share of the artwork is an accent, not the secondary color\n'''),
    ('''# ---------------------------------------------------------------- main\n''',
     '''# ---------------------------------------------------------------- attributes
def color_name(r: int, g: int, b: int) -> str:
    """Nearest of Etsy's color names for one pixel."""
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    if v < 0.18:
        return "Black"
    if s < 0.12:
        return "White" if v > 0.85 else "Gray"
    if h < 15 or h >= 345:
        return "Pink" if s < 0.5 and v > 0.7 else "Red"
    if h < 40:
        if s < 0.35 and v > 0.7:
            return "Beige"
        return "Brown" if v < 0.55 else "Orange"
    if h < 65:
        if s < 0.35 and v > 0.7:
            return "Beige"
        return "Yellow" if s > 0.7 and v > 0.85 else "Gold"
    if h < 170:
        return "Green"
    if h < 260:
        return "Blue"
    return "Purple" if h < 300 else "Pink"


def measured_colors(files: dict) -> list[str]:
    """The two largest colors in the artwork, ignoring transparent pixels."""
    with Image.open(OUT / (files.get("transparent_png") or files["print_png"])) as im:
        rgba = im.convert("RGBA")
    rgba.thumbnail((200, 200))
    counts = Counter(color_name(r, g, b) for r, g, b, a in rgba.getdata() if a > 128)
    total = sum(counts.values()) or 1
    return [n for n, k in counts.most_common() if k / total >= COLOR_MIN_SHARE][:2]


def design_attributes(c: dict, v: dict, log) -> dict:
    """{Etsy property name: value or list}. Digital only: the category and its lists are the digital ones."""
    if not c.get("digital", True) or not PROPS_CACHE.exists():
        return {}
    allowed = {p["name"]: [x["name"] for x in p["possible_values"]] for p in json.loads(PROPS_CACHE.read_text())["properties"]}
    attrs = {"Craft type": CRAFT_TYPES}
    colors = measured_colors(v.get("files") or {})
    for name, color in zip(("Primary color", "Secondary color"), colors):
        attrs[name] = color
    system = ("You choose Etsy attributes for one design. Return ONLY a JSON object: {\\"art_subject\\": [1 to 3 values], \\"holiday\\": value or null, \\"occasion\\": value or null}. "
              "Use the exact wording of the lists. Choose a subject only if it is the design's main theme: usually 1 or 2. If the design has words on it, include Phrase & saying. "
              "Stars & celestial means space and astrology, not decorative stars. Fashion means fashion itself, not that it could go on clothing. "
              "Choose a holiday or occasion only if the design is clearly about it; otherwise null.")
    user = json.dumps({"keyword": c.get("keyword"), "niche": c.get("niche"), "subject": design_subject(v), "style": v.get("style"), "text_on_design": v.get("text") or "",
                       "art_subject_list": allowed["Art subject"], "holiday_list": allowed["Holiday"], "occasion_list": allowed["Occasion"]}, indent=2)
    try:
        got = extract_json(call_llm(system, user, None, log))
    except Exception as e:
        log(f"    attributes: model failed ({str(e)[:120]}); subject, holiday and occasion left unset")
        return attrs
    subjects = [s for s in (got.get("art_subject") or []) if s in allowed["Art subject"]][:3]
    if subjects:
        attrs["Art subject"] = subjects
    if got.get("holiday") in allowed["Holiday"]:
        attrs["Holiday"] = got["holiday"]
    if got.get("occasion") in allowed["Occasion"]:
        attrs["Occasion"] = got["occasion"]
    return attrs


def fill_attributes(concepts: dict, designs: list, args, log):
    """Attributes for records that have copy but none yet. The copy is not touched."""
    lpath = QUEUE / "05-listings.json"
    data = json.loads(lpath.read_text())
    variants = {v["variant_id"]: v for d in designs for v in d.get("variants", [])}
    n = 0
    for l in data["listings"]:
        vid = l.get("variant_id")
        if not vid or l.get("attributes") or l.get("status") != "ready" or vid not in variants or (args.variant and vid != args.variant):
            continue
        l["attributes"] = design_attributes({**concepts.get(l["concept_id"], {}), "digital": l.get("digital", True)}, variants[vid], log)
        log(f"  {vid}  {l['attributes']}")
        lpath.write_text(json.dumps(data, indent=2)); n += 1
    log(f"done: attributes on {n} record(s) -> {lpath}")


# ---------------------------------------------------------------- main\n'''),
    ('''    ap.add_argument("--variant", default="", help="only this variant_id")\n''',
     '''    ap.add_argument("--variant", default="", help="only this variant_id")
    ap.add_argument("--attributes", action="store_true", help="fill attributes on records that have none; the copy is not touched")\n'''),
    ('''    designs = json.loads((QUEUE / "03-designs.json").read_text())["designs"] if (QUEUE / "03-designs.json").exists() else []\n''',
     '''    designs = json.loads((QUEUE / "03-designs.json").read_text())["designs"] if (QUEUE / "03-designs.json").exists() else []
    if args.attributes:
        fill_attributes(concepts, designs, args, log); return\n'''),
    ('''            rec.update(listing.model_dump()); rec["status"] = "ready"\n''',
     '''            rec.update(listing.model_dump()); rec["status"] = "ready"
            rec["attributes"] = design_attributes(c, v, log)\n'''),
])

HERALD = ("herald-rev12-2026-11-03.py", [
    ('''herald-rev11-2026-11-03.py\n''', '''herald-rev12-2026-11-03.py\n'''),
    ('''rev11 2026-11-03 PST — tags and materials''',
     '''rev12 2026-11-03 PST — Etsy attributes (updateListingProperty): publish sets a record's "attributes" on new drafts and reads them
  back. `attributes [variant_id] [--apply]` does the same for existing drafts, dry run unless --apply. Names and ids come from
  catalog/etsy-properties-6844.json; `attr-cache` refreshes it from Etsy.
rev11 2026-11-03 PST — tags and materials'''),
    ('''  python3 agents/herald.py stale\n''',
     '''  python3 agents/herald.py stale
  python3 agents/herald.py attributes [variant_id] [--apply]
  python3 agents/herald.py attr-cache\n'''),
    ('''MAX_FILE_BYTES = 20 * 1024 * 1024''', '''PROPS_CACHE = ROOT / "catalog" / "etsy-properties-6844.json"
MAX_FILE_BYTES = 20 * 1024 * 1024'''),
    ('''            rec["complete"] = True; save()\n''',
     '''            if L.get("attributes") and "attributes" not in rec:
                try:
                    rec["attributes"] = set_attributes(c, shop_id, lid, L["attributes"]); rec.pop("attributes_error", None); save()
                    print(f"    attributes: {list(rec['attributes'])}")
                except (httpx.HTTPError, RuntimeError, ValueError) as err:      # the draft and its files are still good
                    rec["attributes_error"] = str(err)[:300]; save()
                    print(f"    attributes FAILED (herald.py attributes retries): {str(err)[:200]}")
            rec["complete"] = True; save()\n'''),
    ('''# ---------------------------------------------------------------- stale\n''',
     '''# ---------------------------------------------------------------- attributes
def attribute_bodies(attrs: dict) -> list[tuple[str, int, dict]]:
    """[(name, property_id, form body)]. Raises if a name or value is not on Etsy's list for the category."""
    table = {p["name"]: p for p in json.loads(PROPS_CACHE.read_text())["properties"]}
    out = []
    for name, vals in attrs.items():
        vals = [vals] if isinstance(vals, str) else vals
        ids = {v["name"]: v["value_id"] for v in table[name]["possible_values"]} if name in table else {}
        unknown = [v for v in vals if v not in ids]
        if unknown:
            raise ValueError(f"{name}: not on Etsy's list: {unknown}")
        out.append((name, table[name]["property_id"], {"value_ids": ",".join(str(ids[v]) for v in vals), "values": ",".join(vals)}))
    return out


def set_attributes(c: httpx.Client, shop_id: str, listing_id: int, attrs: dict) -> dict:
    """PUT each attribute, then read them back. Raises if Etsy does not hold what was sent."""
    sent = attribute_bodies(attrs)
    for name, pid, body in sent:
        r = c.put(f"/shops/{shop_id}/listings/{listing_id}/properties/{pid}", data=body)
        if r.status_code != 200:
            raise RuntimeError(f"{name}: {r.status_code} {r.text[:200]}")
    r = c.get(f"/shops/{shop_id}/listings/{listing_id}/properties"); r.raise_for_status()
    held = {p["property_id"]: p.get("values") or [] for p in r.json().get("results", [])}
    wrong = {name: held.get(pid) for name, pid, body in sent if sorted(held.get(pid) or []) != sorted(body["values"].split(","))}
    if wrong:
        raise RuntimeError(f"Etsy holds something else: {wrong}")
    return {name: body["values"].split(",") for name, pid, body in sent}


def do_attributes(args: list[str]):
    """Existing drafts. Dry run unless --apply. Without a variant_id, only approved designs that have no attributes yet."""
    apply = "--apply" in args
    only = next((a for a in args if not a.startswith("--")), None)
    listings = {l.get("variant_id"): l for l in json.loads((QUEUE / "05-listings.json").read_text())["listings"]}
    pub_path = QUEUE / "07-published.json"
    pub = json.loads(pub_path.read_text())
    statuses = design_statuses()
    todo = [p for p in pub["published"] if p.get("variant_id") and p.get("listing_id") and listings.get(p["variant_id"], {}).get("attributes")
            and "attributes" not in p and (p["variant_id"] == only if only else statuses.get(p["variant_id"]) in APPROVED)]
    if not apply:
        for p in todo:
            print(f"  listing {p['listing_id']}  {p['variant_id']}")
            for name, pid, body in attribute_bodies(listings[p["variant_id"]]["attributes"]):
                print(f"    PUT properties/{pid}  {name}: {body['values']}")
        print(f"dry run: {len(todo)} draft(s), nothing sent. --apply sends these.")
        return
    shop_id = env_read().get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    ok = 0
    with client() as c:
        for p in todo:
            try:
                p["attributes"] = set_attributes(c, shop_id, p["listing_id"], listings[p["variant_id"]]["attributes"])
                p.pop("attributes_error", None); ok += 1
                print(f"  listing {p['listing_id']}  OK  {p['attributes']}")
            except (httpx.HTTPError, RuntimeError, ValueError) as err:
                p["attributes_error"] = str(err)[:300]
                print(f"  listing {p['listing_id']}  FAILED  {str(err)[:300]}")
            pub_path.write_text(json.dumps(pub, indent=2))
    print(f"{ok} of {len(todo)} draft(s) have their attributes.")


def do_attr_cache():
    """Refresh the cached attribute lists from Etsy. Read-only on Etsy."""
    tax = taxonomy_id_for(True)
    with client() as c:
        r = c.get(f"/seller-taxonomy/nodes/{tax}/properties"); r.raise_for_status()
    keep = [{"property_id": p["property_id"], "name": p["name"], "is_required": p["is_required"], "is_multivalued": p["is_multivalued"], "max_values_allowed": p["max_values_allowed"],
             "possible_values": [{"value_id": v["value_id"], "name": v["name"]} for v in p["possible_values"]]}
            for p in r.json()["results"] if p.get("supports_attributes") and p.get("possible_values")]
    PROPS_CACHE.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "taxonomy_id": tax, "properties": keep}, indent=1))
    print(f"{len(keep)} attributes for category {tax} -> {PROPS_CACHE}")


# ---------------------------------------------------------------- stale\n'''),
    ('''"carriers": do_carriers, "stale": do_stale}''',
     '''"carriers": do_carriers, "stale": do_stale, "attributes": lambda: do_attributes(sys.argv[2:]), "attr-cache": do_attr_cache}'''),
])

PATCHES = {"agents/scribe.py": SCRIBE, "agents/herald.py": HERALD}
stamp = time.strftime("%Y-%m-%d-%H%M%S")
work = []
for rel, (marker, edits) in PATCHES.items():
    p = ROOT / rel
    src = p.read_text()
    if marker in src:
        print(f"{rel}: already patched; nothing to do"); continue
    out = src
    for old, new in edits:
        if out.count(old) != 1:
            print(f"{rel}: anchor found {out.count(old)}x, expected 1 — not patching anything:\n  {old[:120]}"); sys.exit(1)
        out = out.replace(old, new)
    work.append((p, src, out))

if DRY:
    for p, src, out in work:
        print(f"{p.name}: {len(out.splitlines()) - len(src.splitlines())} lines added")
    print("dry run: nothing written"); sys.exit(0)

backups = []
for p, src, out in work:
    b = ROOT / "out" / f"{p.name}.bak-{stamp}-pre-attributes"
    shutil.copy2(p, b); backups.append((p, b))
    p.write_text(out)
try:
    for p, _, _ in work:
        py_compile.compile(str(p), doraise=True)
except Exception as e:
    for p, b in backups:
        shutil.copy2(b, p)
    print(f"compile failed, all files restored: {e}"); sys.exit(1)
for p, b in backups:
    print(f"patched {p.relative_to(ROOT)}; backup {b.relative_to(ROOT)}")
