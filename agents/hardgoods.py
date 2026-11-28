#!/usr/bin/env python3
"""agents/hardgoods.py rev1 — 2026-11-11 22:50 PST — pressed shirts, made to order (Hov 2026-11-11: "Designs and listings";
"I pick each one on BENCH").
  2026-11-15 PST: no EwDsgnCo shirt record is built from a design the brand boundary holds (agents/brand.py); ewhaus gets its own path.

An approved design Hov picks on BENCH /shirts becomes a physical listing record: one per design and product (crewneck, tee).
The record holds everything HERALD needs to make the Etsy draft: category, title, description, tags, the size x color
variations with their prices, the shipping profile to use, and the photos (mock-ups in every color the design reads on).

  list   [--picked]                       the approved designs and what is picked
  pick   VARIANT --product crew[,tee] [--off]
  build  [--variant ID ...] [--redo] [--dry-run]   picks -> records in queue/12-hardgoods.json (CPU only; nothing goes to Etsy)
  photo  LISTING FILE                     attach a real, unedited photo of the pressed piece (Etsy asks for one)
  show   LISTING                          print one record

Rules kept here: the product type is fixed by the pick (a hardgoods record is never digital); colors are offered only where
MOCKDECK's contrast check says the design reads; a front + back design goes on the crewneck only; nothing is sent to Etsy.
Settings: config/hardgoods.yaml. Picks: config/hardgoods-picks.json. Records: queue/12-hardgoods.json (queuefile lock).
"""
import argparse
import json
import re
import shutil
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import queuefile
import brand  # the EwDsgnCo / ewhaus boundary

OUT, QUEUE = ROOT / "out", ROOT / "queue"
CONFIG = ROOT / "config" / "hardgoods.yaml"
PICKS = ROOT / "config" / "hardgoods-picks.json"
LISTINGS = QUEUE / "12-hardgoods.json"
DESIGNS = QUEUE / "03-designs.json"
SHOTS = OUT / "hardgoods"
APPROVED = ("approved", "hov_star")
SIZE_ETSY = {"S": "S", "M": "M", "L": "L", "XL": "XL", "2XL": "2X", "3XL": "3X", "4XL": "4X"}   # Etsy's "Unisex shirt size" values (catalog/etsy-variations-*.json, read 2026-11-11); it has no 5X
FACTORY = "elanel-etsy"


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def cfg() -> dict:
    return yaml.safe_load(CONFIG.read_text())


def garments() -> dict:
    return yaml.safe_load((ROOT / "catalog" / "garments.yaml").read_text())["garments"]


def catalog_products() -> dict:
    return yaml.safe_load((ROOT / "catalog" / "products.yaml").read_text())["products"]


def credit() -> str:
    return yaml.safe_load((ROOT / "config" / "factory.yaml").read_text())["listing_rules"]["credit"]


# ---------------------------------------------------------------- designs and picks
def designs():
    """Approved single designs with files (a bundle is not a shirt)."""
    data = json.loads(DESIGNS.read_text()) if DESIGNS.exists() else {"designs": []}
    for d in data.get("designs", []):
        for v in d.get("variants", []):
            f = v.get("files") or {}
            if v.get("status") in APPROVED and (f.get("print_png") or f.get("transparent_png")) and not f.get("bundle"):
                yield d, v


def is_pair(files: dict) -> bool:
    return bool(files.get("dark_png") or files.get("chest_png"))


def phrase(v: dict) -> str:
    return re.sub(r"\s+", " ", str(v.get("text") or "")).strip().rstrip(".").strip()


def lid(variant_id: str, product: str) -> str:
    return f"{variant_id}--{product}"


def read_picks() -> dict:
    return queuefile.read_json(PICKS, {})


def save_pick(variant_id: str, product: str, on: bool) -> dict:
    if product not in cfg()["products"]:
        raise ValueError(f"no such product: {product}")
    if not any(v["variant_id"] == variant_id for _, v in designs()):
        raise KeyError(variant_id)
    def mutate(p):
        row = p.setdefault(variant_id, {})
        row[product] = bool(on); row["at"] = now()
    return queuefile.update_json(PICKS, {}, mutate)[variant_id]


def clear(variant_id: str, on: bool = True) -> dict:
    """rev2 (Hov 2026-11-27: "we need to figure out a way for me to clear designs from the queue"): a design Hov does not want as a shirt
    leaves BENCH /shirts. Only the shirts list changes; the design, its files and its listings are untouched. on=False puts it back."""
    if not any(v["variant_id"] == variant_id for _, v in designs()):
        raise KeyError(variant_id)
    if on and any((read_picks().get(variant_id) or {}).get(k) for k in cfg()["products"]):
        raise ValueError("this design is picked as a shirt: unpick it first")
    def mutate(p):
        row = p.setdefault(variant_id, {})
        row["cleared"] = bool(on); row["at"] = now()
    return queuefile.update_json(PICKS, {}, mutate)[variant_id]


def clear_many(variant_ids: list) -> dict:
    """Clear every listed design that is not picked as a shirt, in one write (BENCH /shirts "Clear all shown")."""
    ok = {v["variant_id"] for _, v in designs()} & set(variant_ids); prods = list(cfg()["products"]); done = []
    def mutate(p):
        for vid in sorted(ok):
            row = p.setdefault(vid, {})
            if any(row.get(k) for k in prods): continue
            row["cleared"] = True; row["at"] = now(); done.append(vid)
    queuefile.update_json(PICKS, {}, mutate)
    return {"cleared": len(done), "skipped": len(variant_ids) - len(done)}


def read_listings() -> list:
    return queuefile.read_json(LISTINGS, {"listings": []}).get("listings", [])


def can_make(v: dict, P: dict) -> str:
    """'' when this product can carry this design, else the reason it can't."""
    if is_pair(v.get("files") or {}) and not P.get("pairs"):
        return "front + back design: crewneck only for now"
    if not phrase(v):
        return "the design has no words on record to name the listing"
    return ""


# ---------------------------------------------------------------- colors and photos
def reading_colors(d: dict, v: dict, P: dict) -> tuple[list, list]:
    """(colors the design reads on, colors it does not), by MOCKDECK's contrast check on the print that shirt would get."""
    import mockdeck
    files = v["files"]; kind = "typeset" if v.get("made_by") == "typeset" else "picture"
    names = P.get("pair_colors") if is_pair(files) else list(P["colors"])
    sw = mockdeck.colors()[P["family"]]; ok, no = [], []
    for name in names:
        rgb = sw[P["colors"][name]]
        (ok if mockdeck.verdict(mockdeck.inks_of(mockdeck.art_for(files, rgb)), rgb, kind)["ok"] else no).append(name)
    return ok, no


@contextmanager
def shirt_band(label: str, state: dict):
    """MOCKUP's band under a mock-up photo says SVG, PNG and Instant Download: wrong on a shirt. While this is open the band
    names the product and color and says the photo is a mock-up."""
    import mockup as M
    from PIL import ImageDraw
    old_band, old_view = M.file_band, M.view_photo

    def band(canvas, files, view):
        W, H = canvas.size; y0 = H - M.VIEW_BAND_H; d = ImageDraw.Draw(canvas)
        d.rectangle([0, y0, W, H], fill=(236, 231, 222))
        big = M.font("zillaslab/ZillaSlab-Medium.ttf", 74); tiny = M.font("zillaslab/ZillaSlab-Medium.ttf", 38)
        head = f"{label} in {state.get('color', '')}".strip() if state.get("color") else label
        line = f"{view}  ·  Made to order  ·  Digital mock-up of the print"
        d.text(((W - d.textlength(head, font=big)) // 2, y0 + 34), head, font=big, fill=M.INK)
        d.text(((W - d.textlength(line, font=tiny)) // 2, y0 + 138), line, font=tiny, fill=(110, 98, 86))

    def view(base, color, files, view_name, dest):
        state["color"] = str(color).title()
        return old_view(base, color, files, view_name, dest)

    M.file_band, M.view_photo = band, view
    try:
        yield
    finally:
        M.file_band, M.view_photo = old_band, old_view


def make_photos(d: dict, v: dict, P: dict, colors: list, dest: Path) -> tuple[list, list]:
    """One mock-up per offered color (a pair: front and back per color). Returns (paths relative to out/, alt texts)."""
    import mockdeck
    import mockup as M
    files = v["files"]; state = {}; recs, alts = [], []
    if dest.exists():
        for old in dest.glob("mock-*.jpg"):
            old.unlink()
    with shirt_band(P["label"], state):
        if is_pair(files):
            M.PAIR_BACKDROP.update(black=mockdeck.bg(), sand=mockdeck.bg())
            for rel in M.view_mockups(files, dest, "mock"):
                color = "Black" if "-black-" in Path(rel).name else "Sand"
                if color not in colors:
                    (OUT / rel).unlink(missing_ok=True); continue
                side = "left chest print on the front" if Path(rel).stem.endswith("front") else "back print"
                recs.append(rel); alts.append(f"mock-up, {color.lower()} {P['label'].lower()}, {side}")
        else:
            S = mockdeck.scenes()["scenes"][P["scene"]]; sw = mockdeck.colors()[P["family"]]
            for color in colors:
                rgb = sw[P["colors"][color]]; state["color"] = color
                frame = mockdeck.draw_psd(S, rgb, mockdeck.art_for(files, rgb))
                recs.append(mockdeck.finish(frame, files, "Front print", dest / f"mock-{color.lower().replace(' ', '-')}.jpg"))
                alts.append(f"mock-up, {color.lower()} {P['label'].lower()}, front print")
    return recs, alts


# ---------------------------------------------------------------- the record
def niche_word(d: dict, C: dict) -> str:
    return (C.get("niche_words") or {}).get(str(d.get("niche") or ""), "")


def fill(template: str, ph: str, nw: str) -> str:
    """A title or tag template with {phrase} and {niche}; a part that needs a niche word is dropped when there is none."""
    if "{niche}" in template and not nw:
        return ""
    return re.sub(r"\s+", " ", template.replace("{phrase}", ph).replace("{niche}", nw)).strip()


def title_of(d: dict, v: dict, P: dict, C: dict) -> str:
    ph, nw = phrase(v), niche_word(d, C)
    parts = [fill(p.strip(), ph, nw) for p in P["title"].split(",")]
    parts = [p for p in parts if p]
    t = ", ".join(parts)
    while len(t) > 140 and len(parts) > 1:
        parts.pop(); t = ", ".join(parts)
    return t[:140].rstrip(", ")


def tags_of(d: dict, v: dict, P: dict, C: dict) -> list:
    ph, nw = phrase(v).lower(), niche_word(d, C).lower()
    out = []
    for t in ([ph] if 0 < len(ph) <= 20 else []) + [fill(t, ph, nw) for t in P["tags"]]:
        t = t.lower().replace("'", "")
        if t and len(t) <= 20 and t not in out:
            out.append(t)
    return out[:13]


def variations_of(P: dict, colors: list) -> tuple[dict, list]:
    g = garments()[P["garment"]]; up = catalog_products()[P["catalog_product"]].get("plus_upcharge") or {}
    sizes = [s for grp in ("adult", "plus") for s in g["size_groups"].get(grp, [])]
    left_out = [s for s in sizes if s not in SIZE_ETSY]
    rows = []
    for color in colors:
        for s in sizes:
            if s in SIZE_ETSY:
                rows.append({"unisex shirt size": SIZE_ETSY[s], "color": color, "price": round(P["price"] + float(up.get(s, 0)), 2),
                             "quantity": int(cfg().get("quantity", 10)), "sku": f"{P['garment']}-{color[:3].upper()}-{s}"})
    # the color axis is Etsy's free-named custom property: its "Primary color" list has no Sand, Pepper or Ivory. HERALD maps it when it sends
    return {"axes": ["Unisex shirt size", "Color"], "axis_property": {"Color": "custom1"}, "products": rows}, left_out


def print_lines(v: dict, P: dict) -> list:
    loc = garments()[P["garment"]]["locations"]
    if is_pair(v["files"]):
        b = loc["full_back"]["max_in"]["adult"]; c = loc["left_chest"]["max_in"]["adult"]
        return [f"Small print on the left chest (up to {c[0]} x {c[1]} in)", f"Large print on the back (up to {b[0]} x {b[1]} in)"]
    f = loc["full_front"]["max_in"]["adult"]
    return [f"Print on the front (up to {f[0]} x {f[1]} in)"]


def description_of(d: dict, v: dict, P: dict, C: dict, colors: list, var: dict, has_photo: bool) -> str:
    g = garments()[P["garment"]]; ph = phrase(v)
    sizes = [s for grp in ("adult", "plus") for s in g["size_groups"].get(grp, []) if s in SIZE_ETSY]
    prices = sorted({r["price"] for r in var["products"]})
    lo, hi = cfg().get("processing_days", [5, 7])
    ship = "Free US shipping" if not P["shipping"]["charge"] else f"US shipping ${P['shipping']['charge']:.2f}"
    out = [f"{ph}, printed on a {P['label'].lower()} and pressed to order in our own shop.", "",
           f"THE {P['short'].upper()}",
           f"• {g['name']}, unisex fit"]
    out += [f"• {l}" for l in print_lines(v, P)]
    out += ["• Printed with a DTF transfer and heat pressed",
            f"• Colors: {', '.join(colors)}",
            f"• Sizes: {', '.join(sizes)}" + (" (larger sizes cost a little more)" if len(prices) > 1 else ""), "",
            "MADE TO ORDER",
            f"• Each one is made after you order: allow {lo} to {hi} business days before it ships",
            f"• {ship}", "",
            "CARE"]
    out += [f"• {c}" for c in C.get("care") or []]
    out += ["", ("The shirt photos marked as mock-ups are digital previews of the print; " if has_photo else "The shirt photos are digital mock-ups of the print; ")
            + "colors can look a little different on your screen.", "", credit()]
    return "\n".join(out)


def build_record(d: dict, v: dict, pkey: str, C: dict, old: dict | None = None, dry: bool = False) -> tuple[dict | None, str]:
    """The listing record for one design on one product, or (None, why not)."""
    P = C["products"][pkey]; why = can_make(v, P)
    if why:
        return None, why
    colors, lost = reading_colors(d, v, P)
    if not colors:
        return None, f"the design does not read on any offered color ({', '.join(lost)})"
    files = v["files"]; ident = lid(v["variant_id"], pkey)
    var, left_out = variations_of(P, colors)
    photos = list((old or {}).get("files", {}).get("photos") or [])
    recs, alts = ([], []) if dry else make_photos(d, v, P, colors, SHOTS / ident)
    need_photo = bool(C.get("require_real_photo", True)) and not photos
    rec = {
        "factory": FACTORY, "variant_id": ident, "design_variant_id": v["variant_id"], "concept_id": d["concept_id"],
        "niche": d.get("niche"), "keyword": d.get("keyword"), "digital": False, "product": pkey, "garment": P["garment"],
        "pair": is_pair(files), "phrase": phrase(v),
        "title": title_of(d, v, P, C), "description": description_of(d, v, P, C, colors, var, bool(photos)),
        "tags": tags_of(d, v, P, C), "materials": list(P.get("materials") or []),
        "who_made": "i_did", "is_supply": False, "taxonomy_id": int(P["taxonomy_id"]),
        "price": float(P["price"]), "shipping": dict(P["shipping"]), "variations": var,
        "colors": colors, "colors_not_offered": lost, "sizes_left_out": left_out,
        "files": {k: files[k] for k in ("print_png", "dark_png", "chest_png", "chest_dark_png", "transparent_png") if files.get(k)}
                 | {"mockups": recs, "mockup_alts": alts, "photos": photos},
        "status": "needs_photo" if need_photo else "ready",
        "holds": ["a real, unedited photo of a pressed piece (hardgoods.py photo)"] if need_photo else [],
        "built_at": now(),
    }
    return rec, ""


def sync(variants: list | None = None, redo: bool = False, dry: bool = False, log=print) -> dict:
    """Bring the records in line with the picks: build what is picked and missing, withdraw what was unpicked and never sent."""
    C = cfg(); picks = read_picks(); have = {r["variant_id"]: r for r in read_listings()}
    made, skipped, withdrawn, new = 0, [], 0, {}
    for d, v in designs():
        if variants and v["variant_id"] not in variants:
            continue
        row = picks.get(v["variant_id"]) or {}
        if brand.held(d, card=v, for_herald=True):                     # brand boundary: these are EwDsgnCo shirts; ewhaus gets its own path
            continue
        for pkey in C["products"]:
            ident = lid(v["variant_id"], pkey); old = have.get(ident)
            if not row.get(pkey):
                if old and old.get("status") != "withdrawn" and not old.get("listing_id"):
                    new[ident] = {**old, "status": "withdrawn", "withdrawn_at": now()}; withdrawn += 1
                    log(f"  {ident}  withdrawn (no longer picked)")
                continue
            if old and old.get("status") != "withdrawn" and not redo:
                continue
            rec, why = build_record(d, v, pkey, C, old, dry)
            if rec is None:
                skipped.append((ident, why)); log(f"  {ident}  NOT BUILT: {why}")
                new[ident] = {"factory": FACTORY, "variant_id": ident, "design_variant_id": v["variant_id"], "concept_id": d["concept_id"],
                              "product": pkey, "digital": False, "phrase": phrase(v), "status": "not_built", "holds": [why], "built_at": now()}
                continue
            made += 1; new[ident] = rec
            log(f"  {ident}  {rec['phrase']}  [{rec['niche']}]  {len(rec['colors'])} color(s): {', '.join(rec['colors'])}; "
                f"{len(rec['variations']['products'])} size x color rows, {min(r['price'] for r in rec['variations']['products']):.2f}-"
                f"{max(r['price'] for r in rec['variations']['products']):.2f}; {len(rec['files']['mockups'])} mock-up(s); {rec['status']}")
    if new and not dry:
        def mutate(data):
            rows = data.setdefault("listings", []); at = {r["variant_id"]: i for i, r in enumerate(rows)}
            for ident, rec in new.items():
                if ident in at:
                    rows[at[ident]] = rec
                else:
                    rows.append(rec)
            data["generated"] = now()
        queuefile.update_json(LISTINGS, {"generated": None, "listings": []}, mutate)
    return {"built": made, "not_built": len(skipped), "withdrawn": withdrawn}


def attach_photo(ident: str, src: Path) -> dict:
    if not src.is_file():
        raise FileNotFoundError(src)
    if src.suffix.lower() not in (".jpg", ".jpeg", ".png"):
        raise ValueError("the photo must be a .jpg or .png")
    C = cfg(); found = {}
    def mutate(data):
        rec = next((r for r in data.get("listings", []) if r["variant_id"] == ident), None)
        if rec is None or rec.get("status") in ("withdrawn", "not_built"):
            raise KeyError(ident)
        dest = SHOTS / ident; dest.mkdir(parents=True, exist_ok=True)
        n = len(rec["files"].get("photos") or []) + 1; to = dest / f"real-{n:02d}{src.suffix.lower()}"
        shutil.copyfile(src, to)
        rec["files"].setdefault("photos", []).append(str(to.relative_to(OUT)))
        rec["holds"] = [h for h in rec.get("holds") or [] if "real, unedited photo" not in h]
        if rec.get("status") == "needs_photo":
            rec["status"] = "ready"
        rec["description"] = rec["description"].replace("The shirt photos are digital mock-ups of the print; ", "The shirt photos marked as mock-ups are digital previews of the print; ")
        rec["photo_at"] = now(); found.update(rec)
    queuefile.update_json(LISTINGS, {"generated": None, "listings": []}, mutate)
    return found


def counts() -> dict:
    """For FOREMAN and BENCH: records by status."""
    c = {}
    for r in read_listings():
        c[r.get("status")] = c.get(r.get("status"), 0) + 1
    return c


# ---------------------------------------------------------------- commands
def cmd_list(a):
    C = cfg(); picks = read_picks(); have = {r["variant_id"]: r for r in read_listings()}; n = 0
    for d, v in designs():
        row = picks.get(v["variant_id"]) or {}
        on = [k for k in C["products"] if row.get(k)]
        if a.picked and not on:
            continue
        n += 1
        st = ", ".join(f"{k}: {(have.get(lid(v['variant_id'], k)) or {}).get('status', 'not built yet')}" for k in on) or "-"
        print(f"  {v['variant_id']}  {phrase(v)[:44]:44s} [{d.get('niche')}]{' pair' if is_pair(v['files']) else ''}  {st}")
    print(f"{n} design(s); records: {counts() or 'none'}")


def cmd_pick(a):
    for p in a.product.split(","):
        row = save_pick(a.variant, p.strip(), not a.off)
        print(f"{a.variant}: {row}")
    print("next: hardgoods.py build")


def cmd_build(a):
    r = sync(a.variant or None, a.redo, a.dry_run)
    print(f"done — {r['built']} built, {r['not_built']} not built, {r['withdrawn']} withdrawn" + (" (dry run: nothing written)" if a.dry_run else ""))


def cmd_photo(a):
    rec = attach_photo(a.listing, Path(a.file).expanduser())
    print(f"{a.listing}: {len(rec['files']['photos'])} real photo(s); status {rec['status']}")


def cmd_show(a):
    rec = next((r for r in read_listings() if r["variant_id"] == a.listing), None)
    if rec is None:
        sys.exit(f"{a.listing}: no such record")
    print(json.dumps(rec, indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list"); s.add_argument("--picked", action="store_true"); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("pick"); s.add_argument("variant"); s.add_argument("--product", required=True); s.add_argument("--off", action="store_true"); s.set_defaults(fn=cmd_pick)
    s = sub.add_parser("build"); s.add_argument("--variant", nargs="*"); s.add_argument("--redo", action="store_true"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_build)
    s = sub.add_parser("photo"); s.add_argument("listing"); s.add_argument("file"); s.set_defaults(fn=cmd_photo)
    s = sub.add_parser("show"); s.add_argument("listing"); s.set_defaults(fn=cmd_show)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
