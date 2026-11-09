#!/usr/bin/env python3
# patch_herald_update.py rev1 - 2026-11-08 00:05 PST
# HERALD rev25 (Hov 2026-11-07: "We need to rewrite the 15 older drafts before publishing"): `herald.py update` brings an existing
# Etsy DRAFT in line with its rewritten copy (SCRIBE --redo) and today's listing standard. Dry run unless --apply.
#   - only listings whose last known Etsy state is draft (Hov publishes; HERALD never touches an active listing); the design must be
#     approved and the copy must pass the listing rules (listing_rules.Context.validate), else HELD, nothing sent
#   - updateListing (PATCH): title, description, tags, shop_section_id (Open API v3 spec read 2026-11-07: updateListing has no price)
#   - updateListingInventory (PUT): the ladder price on every offering, everything else as read from getListingInventory
#   - photos: the standard set (preview card, then on-white and on-charcoal, as listing_images builds them) uploaded at ranks 1..n with
#     overwrite=true ("replaces the existing image at a given rank", the spec); photos past n are left as they are
#   - before anything is written, the listing's previous title, description, tags, section, price and image ids are stored on the 07
#     record (`before_update`), so it can be put back; the record gets `updated_at` and `update_ok`
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
F = ROOT / "agents" / "herald.py"
MARK = "herald-rev25-2026-11-07.py"

UPDATE_FN = '''def upload_image_at(c: httpx.Client, shop_id: str, listing_id: int, path: Path, rank: int, alt: str) -> dict:
    """rev25: uploadListingImage with overwrite=true: replaces the image at this rank (or adds one when the rank is free)."""
    with open(path, "rb") as f:
        r = c.post(f"/shops/{shop_id}/listings/{listing_id}/images",
                   files={"image": (path.name, f, "image/jpeg")}, data={"rank": str(rank), "overwrite": "true", "alt_text": alt[:500]})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"image upload failed {r.status_code}: {r.text[:300]}")
    return r.json()


def do_update(args: list[str]):
    """rev25: bring existing Etsy drafts in line with their (rewritten) copy: title, description, tags, section, ladder price, photos.
    Dry run unless --apply. Only drafts; approved designs; copy that passes the listing rules."""
    apply = "--apply" in args
    variant = args[args.index("--variant") + 1] if "--variant" in args else None
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    listings = {l.get("variant_id"): l for l in json.loads((QUEUE / "05-listings.json").read_text())["listings"] if l.get("variant_id")}
    pub_path = QUEUE / "07-published.json"; pub = json.loads(pub_path.read_text())
    recs = [p for p in pub["published"] if p.get("listing_id") and p.get("complete") and p.get("variant_id") in listings
            and (variant is None or p["variant_id"] == variant)]
    statuses = design_statuses()
    p03 = QUEUE / "03-designs.json"
    cards = {v.get("variant_id"): v.get("files") or {} for d in json.loads(p03.read_text()).get("designs", []) for v in d.get("variants", [])}
    ctx = listing_rules.Context()
    save = lambda: pub_path.write_text(json.dumps(pub, indent=2))
    n_ok = n_held = n_same = 0
    with client() as c:
        for p in recs:
            L = listings[p["variant_id"]]; lid = p["listing_id"]
            r = c.get(f"/listings/{lid}")
            if r.status_code != 200:
                print(f"  {lid}: getListing {r.status_code}; skipped"); continue
            cur = r.json()
            if cur.get("state") != "draft":
                if variant: print(f"  {lid}: state {cur.get('state')}, not a draft: HERALD only updates drafts")
                continue
            why = ([f"design is {statuses.get(p['variant_id'])}"] if statuses.get(p["variant_id"]) not in APPROVED else []) + \\
                  ([] if L.get("status") == "ready" else [f"listing is {L.get('status')}"]) + ctx.validate(L)
            if why:
                n_held += 1; print(f"  {lid} {p['variant_id']}\\n    HELD: " + "; ".join(why)); continue
            price = listing_rules.ladder_price(listing_rules.design_count(L.get("files") or {}))
            inv = c.get(f"/listings/{lid}/inventory"); inv.raise_for_status(); inv = inv.json()
            cur_prices = sorted({o["price"]["amount"] / o["price"]["divisor"] for pr in inv["products"] for o in pr["offerings"]})
            sid = section_id(c, shop_id, L)
            files = {**(L.get("files") or {}), **{k: v for k, v in (cards.get(p["variant_id"]) or {}).items() if k in ("card", "mockups")}}
            want = {"title": L["title"], "description": L["description"], "tags": list(L["tags"][:13]), "shop_section_id": sid}
            diff = [k for k in want if (sorted(cur.get(k) or []) != sorted(want[k]) if k == "tags" else cur.get(k) != want[k])]
            price_diff = cur_prices != [round(float(price), 2)]
            imgs = c.get(f"/listings/{lid}/images"); imgs.raise_for_status(); imgs = imgs.json().get("results", [])
            has_card = bool(files.get("card")) and not (p.get("card_uploaded"))
            if not diff and not price_diff and not has_card:
                n_same += 1; continue
            print(f"  {lid} {p['variant_id']}")
            for k in diff:
                if k == "description":
                    print(f"    description: {len(cur.get(k) or '')} -> {len(want[k])} characters")
                else:
                    print(f"    {k}: {cur.get(k)!r}\\n      -> {want[k]!r}")
            if price_diff: print(f"    price: {cur_prices} -> {price}")
            shots = listing_images(files, p["variant_id"]) if has_card else []
            if shots: print(f"    photos: {len(imgs)} now -> {', '.join(a for a, _ in shots)} at ranks 1-{len(shots)}")
            if not apply:
                n_ok += 1; continue
            p["before_update"] = {"at": datetime.now().isoformat(timespec="seconds"), "title": cur.get("title"), "description": cur.get("description"),
                                  "tags": cur.get("tags"), "shop_section_id": cur.get("shop_section_id"), "prices": cur_prices,
                                  "images": [{"listing_image_id": i["listing_image_id"], "rank": i["rank"]} for i in imgs]}
            p["update_ok"] = False; save()                                  # the before-values are on disk BEFORE any write
            if diff:
                body = {"title": want["title"], "description": want["description"], "tags": ",".join(want["tags"])}
                if sid: body["shop_section_id"] = sid
                u = c.patch(f"/shops/{shop_id}/listings/{lid}", data=body)
                if u.status_code != 200:
                    print(f"    updateListing FAILED {u.status_code}: {u.text[:300]}"); continue
            if price_diff:
                prods = [{"sku": pr.get("sku") or "", "property_values": [{k: v for k, v in pv.items() if k in ("property_id", "property_name", "scale_id", "value_ids", "values")} for pv in pr.get("property_values") or []],
                          "offerings": [{"price": round(float(price), 2), "quantity": o["quantity"], "is_enabled": o["is_enabled"], "readiness_state_id": o.get("readiness_state_id")}
                                        for o in pr["offerings"] if not o.get("is_deleted")]} for pr in inv["products"] if not pr.get("is_deleted")]
                body = {"products": prods, **{k: inv.get(k) or [] for k in ("price_on_property", "quantity_on_property", "sku_on_property", "readiness_state_on_property")}}
                u = c.put(f"/listings/{lid}/inventory", json=body)
                if u.status_code not in (200, 201):
                    print(f"    updateListingInventory FAILED {u.status_code}: {u.text[:300]}"); continue
            new_imgs = []
            for rank, (alt, path) in enumerate(shots, start=1):
                res = upload_image_at(c, shop_id, lid, path, rank, f"{L['title'][:80]} — {alt}")
                new_imgs.append({"rank": rank, "listing_image_id": res.get("listing_image_id")})
            if shots:
                p["images"] = new_imgs; p["card_uploaded"] = True
            p["update_ok"] = True; p["updated_at"] = datetime.now().isoformat(timespec="seconds"); save()
            n_ok += 1; print("    updated")
    print(f"done — {n_ok} draft(s) {'updated' if apply else 'would be updated (dry run; --apply sends)'}, {n_same} already match, {n_held} held. "
          "HERALD only updates drafts and never activates a listing.")


def do_states():'''

EDITS = [
    ("herald-rev24-2026-11-07.py\n", MARK + "\n"),
    ("rev24 2026-11-07 PST — the front + back",
     "rev25 2026-11-07 PST — `herald.py update [--variant id] [--apply]`: an existing DRAFT gets its rewritten copy (title, description, tags),\n"
     "  its shop section, the ladder price (updateListingInventory) and the standard photos (card first, overwrite by rank); dry run unless\n"
     "  --apply; before-values kept on the record. `tools/patch_herald_update.py`.\n"
     "rev24 2026-11-07 PST — the front + back"),
    ("def do_states():", UPDATE_FN),
    ('''"states": do_states,''', '''"states": do_states, "update": lambda: do_update(sys.argv[2:]),'''),
]

src = F.read_text()
if MARK in src:
    print(f"herald.py already patched ({MARK}); skipped"); sys.exit(0)
out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"herald.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/herald.py", "b/herald.py")); sys.exit(0)
bak = ROOT / "out" / f"herald.py.bak-{STAMP}-pre-update"
shutil.copy2(F, bak); print(f"backup {bak}")
try:
    F.write_text(out); py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy2(bak, F); sys.exit(f"herald.py FAILED, restored from backup: {e}")
print(f"herald.py: patched ({MARK}); compiles")
