#!/usr/bin/env python3
"""
outlets-rev1-2026-11-12.py — OUTLETS: the register of places to sell, and upload packs for the ones Hov wants.
  2026-11-15 PST: packs skip any design the brand boundary holds (agents/brand.py).
Created 2026-11-12 00:10 PST (Hov 2026-11-11: "add the other marketplaces").

The register is config/outlets.yaml (every marketplace researched 2026-11-11, with what is real for each one today). Hov's choice per outlet,
want or skip, is config/outlet-picks.json (BENCH /outlets). Only Etsy has an account connected to the factory, so for every other outlet the most
this can honestly do is build a PACK: the files a buyer gets, the listing photos and the words, shaped to that outlet's rules, in a folder Hov
uploads by hand. Nothing here signs up, logs in or uploads anywhere.

  digital pack  out/outlets/<outlet>/<design>/   the same buyer files HERALD sends to Etsy (as one ZIP where the outlet wants one), the listing
                photos numbered in order, listing.txt (title, suggested price, tags, description, what to tick about AI when uploading)
  print pack    for print-on-demand uploads: the print PNG (and the dark-shirt and chest versions of a pair), the preview card, listing.txt with
                words for a printed product (no file talk). Single designs and pairs only.

Files are hard links to the factory's own files where the disk allows, so a pack costs almost no space; a pack is rebuilt when its listing's copy
or files changed. A design is packed only if it is approved, has copy (05), is not held by the dark or the vision check.

Commands
  outlets.py list [--line digital|pod|physical]
  outlets.py sheet                          the register as one page: out/outlets/outlets-register-<date>.md
  outlets.py pick OUTLET want|skip|none
  outlets.py export [--outlet ID ...] [--variant ID ...] [--n N] [--redo] [--dry-run]     default: every outlet Hov wants that has a pack
"""
import argparse, csv, json, os, re, shutil, sys, zipfile
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import update_json
import brand  # the EwDsgnCo / ewhaus boundary
QUEUE, OUT = ROOT / "queue", ROOT / "out"
REGISTER = ROOT / "config" / "outlets.yaml"; PICKS = ROOT / "config" / "outlet-picks.json"; DIR = OUT / "outlets"
LINES = ("digital", "pod", "physical"); BUILT = ("live", "pack", "none"); VERDICTS = ("go", "later", "avoid", "closed")
FILE_WORDS = re.compile(r"\b(svg|png|dtf|sublimation|htv|cricut|silhouette|cut file|clip ?art|bundle|digital|download|vector|file|files)\b", re.I)


def register() -> dict:
    r = yaml.safe_load(REGISTER.read_text()); seen = set()
    for o in r["outlets"]:
        for k in ("id", "name", "line", "built", "verdict", "fit", "fees", "ai", "route", "entry", "pack"):
            if k not in o: raise ValueError(f"outlet {o.get('id')}: no '{k}'")
        if o["line"] not in LINES or o["built"] not in BUILT or o["verdict"] not in VERDICTS or o["pack"] not in ("digital", "print", "none"):
            raise ValueError(f"outlet {o['id']}: a value is not one of the allowed ones")
        if o["built"] == "pack" and o["pack"] == "none" and o["id"] != "etsy_physical": raise ValueError(f"outlet {o['id']}: built says pack, pack says none")
        if o["id"] in seen: raise ValueError(f"outlet {o['id']} twice")
        seen.add(o["id"])
    return r


def read_picks() -> dict:
    return json.loads(PICKS.read_text()) if PICKS.exists() else {}


def save_pick(oid: str, want) -> dict:
    """want True | False | None for one outlet. KeyError: unknown outlet. ValueError: bad value."""
    if want not in (True, False, None): raise ValueError("want is true, false or null")
    if oid not in {o["id"] for o in register()["outlets"]}: raise KeyError(oid)
    box = {}
    def upd(d):
        if want is None: d.pop(oid, None)
        else: d[oid] = {"want": want, "at": datetime.now().isoformat(timespec="seconds")}
        box["r"] = d.get(oid) or {}
    update_json(PICKS, {}, upd); return box["r"]


# ---------------------------------------------------------------- what can be packed
def packable(want: set | None = None) -> list:
    """[(card, listing)] approved designs with copy and files, not held by a check."""
    cards = {v["variant_id"]: v for d in json.loads((QUEUE / "03-designs.json").read_text())["designs"] for v in d.get("variants", [])}
    out = []
    for L in json.loads((QUEUE / "05-listings.json").read_text()).get("listings", []):
        v = cards.get(L.get("variant_id"))
        if not v or (want and L["variant_id"] not in want): continue
        f = v.get("files") or {}
        if v.get("status") not in ("approved", "hov_star") or not L.get("digital", True) or L.get("status") != "ready" or not L.get("title"): continue
        if brand.held(L, v, card=v, as_files=True, for_herald=True): continue      # brand boundary: EwDsgnCo files only
        if not (f.get("print_png") or f.get("transparent_png")) or not f.get("card"): continue
        if (f.get("dark_check") or {}).get("ok") is False and not (f.get("dark_check") or {}).get("ok_by"): continue
        if (v.get("vision") or {}).get("status") == "FAIL" and not v.get("vision_ok"): continue
        out.append((v, L))
    return out


def link(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True); dst.unlink(missing_ok=True)
    try: os.link(src, dst)
    except OSError: shutil.copy2(src, dst)


def cut_title(t: str, n: int) -> str:
    t = t.strip()
    if len(t) <= n: return t
    parts = [p.strip() for p in t.split(",")]; out = parts[0]
    for p in parts[1:]:
        if len(out) + 2 + len(p) > n: break
        out += ", " + p
    return out if len(out) <= n else out[:n].rsplit(" ", 1)[0]


def stamp(L: dict, card: dict) -> str:
    """What a pack was built from; a change here rebuilds it."""
    f = card.get("files") or {}
    return json.dumps([L.get("written_at"), L.get("title"), L.get("price"), f.get("print_png"), f.get("deck_at"), f.get("card")], sort_keys=True)


def listing_text(o: dict, title: str, price, tags: list, desc: str, files: list, photos: list, files_head: str = "FILES FOR THE BUYER") -> str:
    ai = {"label": "This outlet wants AI-made work labelled: " + (o.get("ai_note") or "tick its AI option when uploading."),
          "allowed": "No AI label is asked for." + (" " + o["ai_note"] if o.get("ai_note") else ""),
          "unknown": "This outlet's AI rule could not be confirmed: " + (o.get("ai_note") or "ask before uploading."),
          "banned": "This outlet bans AI-made work. Do not upload."}[o["ai"]]
    return "\n".join([f"OUTLET: {o['name']}", "", "TITLE", title, "", f"SUGGESTED PRICE (USD): {price}", "", "TAGS", ", ".join(tags), "", "DESCRIPTION", desc, "",
                      "AI", ai, "", files_head, *[f"  {x}" for x in files], *(["", "PHOTOS, IN ORDER", *[f"  {x}" for x in photos]] if photos else []), ""])


def pack_digital(o: dict, R: dict, card: dict, L: dict, dest: Path) -> dict:
    import herald as H
    rules = {**R["pack_defaults"]["digital"], **(o.get("pack_rules") or {})}; f = card["files"]; fname = H.file_slug(L["title"])
    ups = H.planned_uploads(L, f, fname)
    if not ups: raise ValueError("no buyer files")
    if dest.exists(): shutil.rmtree(dest)
    (dest / "files").mkdir(parents=True); names = []; one = False
    if rules.get("one_zip") and (len(ups) > 1 or not ups[0][1].lower().endswith(".zip")):
        z = dest / "files" / f"{fname}.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:         # one flat ZIP: the members of the factory's zips and the loose files, no zip inside a zip
            seen = set()
            for path, name in ups:
                if name.lower().endswith(".zip"):
                    with zipfile.ZipFile(path) as inner:
                        for m in inner.infolist():
                            if m.is_dir() or m.filename in seen: continue
                            seen.add(m.filename); zf.writestr(m, inner.read(m))
                elif name not in seen:
                    seen.add(name); zf.write(path, name)
        names.append(z.name); one = True
    else:
        for path, name in ups: link(path, dest / "files" / name); names.append(name)
    photos = []
    for i, (alt, path) in enumerate(H.listing_images(f, card["variant_id"])[: int(rules["max_photos"])], start=1):
        n = f"{i:02d}-{H.slugify(alt, 40)}.jpg"; link(path, dest / "photos" / n); photos.append(n)
    desc = (L.get("description") or "").replace("Download from Etsy after purchase. Nothing is shipped.",
                                                ("On this marketplace everything above arrives in one ZIP file. " if one else "") + rules["delivery"])
    if "Etsy" in desc: raise ValueError("the description still names Etsy")
    tags = [*(L.get("tags") or [])][: int(rules["tags_max"])] + list(rules.get("extra_tags") or [])
    price = max(float(L.get("price") or 0), float(rules.get("min_price") or 0))
    title = cut_title(L["title"], int(rules["title_max"]))
    (dest / "listing.txt").write_text(listing_text(o, title, f"{price:.2f}", tags, desc, names, photos))
    return {"title": title, "price": price, "tags": tags, "files": names, "photos": photos}


def pack_print(o: dict, R: dict, card: dict, L: dict, dest: Path) -> dict:
    import herald as H
    f = card["files"]
    if f.get("bundle"): raise ValueError("print packs are for single designs and pairs")
    rules = {**R["pack_defaults"]["print"], **(o.get("pack_rules") or {})}
    phrase = (card.get("text") or L["title"].split(",")[0]).strip(); slug = H.slugify(phrase, 40) or card["variant_id"][-12:]
    if dest.exists(): shutil.rmtree(dest)
    names = []
    for key, tail in (("print_png", "light-shirts" if f.get("dark_png") else "print"), ("dark_png", "dark-shirts"), ("chest_png", "chest-light-shirts"), ("chest_dark_png", "chest-dark-shirts")):
        if f.get(key) and (OUT / f[key]).exists():
            n = f"{slug}-{tail}.png"; link(OUT / f[key], dest / "files" / n); names.append(n)
    photos = []                                                          # the outlet draws its own product pictures; the card and mock-ups say "digital download"
    opening = (L.get("description") or "").split("\n\n")[0]
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", opening) if s.strip() and not FILE_WORDS.search(s)]
    desc = " ".join(sents[:3]) or phrase
    if rules.get("ai_line"): desc += "\n\n" + rules["ai_line"]
    tags = []
    for t in L.get("tags") or []:
        t2 = re.sub(r"\s+", " ", FILE_WORDS.sub("", t)).strip()
        if len(t2) >= 3 and t2 not in tags: tags.append(t2)
    tags = tags[: int(rules["tags_max"])] + list(rules.get("extra_tags") or [])
    title = cut_title((phrase.title() if phrase.isupper() or phrase.islower() else phrase).rstrip("."), int(rules["title_max"]))
    with_px = []
    from PIL import Image
    for n in names:
        with Image.open(dest / "files" / n) as im: with_px.append(f"{n}  ({im.width} x {im.height} px)")
    (dest / "listing.txt").write_text(listing_text(o, title, "set on the outlet", tags, desc, with_px, photos, "FILES TO UPLOAD"))
    return {"title": title, "price": None, "tags": tags, "files": names, "photos": photos}


# ---------------------------------------------------------------- commands
def cmd_list(a):
    R = register(); picks = read_picks()
    for o in R["outlets"]:
        if a.line and o["line"] != a.line: continue
        w = (picks.get(o["id"]) or {}).get("want"); mark = "WANT" if w else "skip" if w is False else "    "
        print(f"{mark} {o['line']:8} {o['verdict']:6} {o['built']:5} {o['id']:18} {o['name']}")


def cmd_pick(a):
    try: r = save_pick(a.outlet, {"want": True, "skip": False, "none": None}[a.want])
    except KeyError: sys.exit("no such outlet")
    print(a.outlet, r or "cleared")


def cmd_sheet(a):
    R = register(); picks = read_picks(); day = datetime.now(); DIR.mkdir(parents=True, exist_ok=True)
    out = [f"# Outlets register, {day:%Y-%m-%d %H:%M} PST", "", f"From config/outlets.yaml rev{R['meta']['rev']}, pages read {R['meta']['read']}. "
           "Only Etsy has an account connected to the factory. \"Pack\" means the factory can build the files, photos and words for a hand upload.", ""]
    heads = {"digital": "Digital files", "pod": "Print on demand (someone else prints and ships)", "physical": "Pressed shirts (made in-house)"}
    for line in LINES:
        out += [f"## {heads[line]}", ""]
        for v in VERDICTS:
            rows = [o for o in R["outlets"] if o["line"] == line and o["verdict"] == v]
            if not rows: continue
            out += ["### " + {"go": "Worth opening", "later": "Later", "avoid": "Avoid", "closed": "Closed or gone"}[v], ""]
            for o in rows:
                w = (picks.get(o["id"]) or {}).get("want")
                out += [f"**{o['name']}**" + (" (you want this)" if w else " (you skipped this)" if w is False else ""),
                        f"- Fit: {o['fit']}", f"- Fees: {o['fees']}", f"- AI: {o['ai']}" + (f". {o['ai_note']}" if o.get("ai_note") else ""),
                        f"- Listing route: {o['route']}" + (f". {o['route_note']}" if o.get("route_note") else ""), f"- Getting in: {o['entry']}",
                        "- Built today: " + {"live": "live", "pack": "upload pack", "none": "nothing"}[o["built"]]]
                if o.get("unverified"): out.append("- Not verified: " + ", ".join(o["unverified"]))
                if o.get("src"): out.append("- Sources: " + " , ".join(o["src"]))
                out.append("")
    p = DIR / f"outlets-register-rev{R['meta']['rev']}-{day:%Y-%m-%d}.md"; p.write_text("\n".join(out)); print(p)


def cmd_export(a):
    R = register(); picks = read_picks(); by = {o["id"]: o for o in R["outlets"]}
    if a.outlet:
        bad = [x for x in a.outlet if x not in by or by[x]["pack"] == "none"]
        if bad: sys.exit(f"no pack for: {', '.join(bad)}")
        todo = [by[x] for x in a.outlet]
    else:
        todo = [o for o in R["outlets"] if o["pack"] != "none" and (picks.get(o["id"]) or {}).get("want")]
    if not todo: print("done: 0 packs made (no outlet with a pack is marked 'want'; choose on BENCH /outlets)"); return 0
    rows = packable(set(a.variant) if a.variant else None); made = same = fail = skipped = 0
    for o in todo:
        base = DIR / o["id"]; base.mkdir(parents=True, exist_ok=True); n = 0; sheet = []
        for card, L in rows:
            if o["pack"] == "print" and card["files"].get("bundle"): skipped += 1; continue
            if a.n and n >= a.n: break
            import herald as H
            dest = base / (H.slugify(L["title"], 50) + "-" + card["variant_id"][-6:]); meta = dest / "pack.json"; st = stamp(L, card)
            old = json.loads(meta.read_text()) if meta.exists() else {}
            if old.get("stamp") == st and not a.redo:
                same += 1; n += 1; sheet.append(old); continue
            if a.dry_run: print(f"  would pack {o['id']}: {L['title'][:70]}"); n += 1; continue
            try:
                rec = (pack_digital if o["pack"] == "digital" else pack_print)(o, R, card, L, dest)
            except Exception as ex:
                fail += 1; print(f"  FAILED {o['id']} {card['variant_id']}: {type(ex).__name__}: {str(ex)[:160]}", flush=True); shutil.rmtree(dest, ignore_errors=True); continue
            rec.update(outlet=o["id"], variant_id=card["variant_id"], folder=str(dest.relative_to(OUT)), stamp=st, made_at=datetime.now().isoformat(timespec="seconds"))
            meta.write_text(json.dumps(rec, indent=1)); made += 1; n += 1; sheet.append(rec)
        if not a.dry_run and sheet:
            with open(base / "sheet.csv", "w", newline="") as fh:
                w = csv.writer(fh); w.writerow(["folder", "title", "suggested_price", "tags", "files", "photos"])
                for r in sheet: w.writerow([r["folder"], r["title"], r["price"] or "", ", ".join(r["tags"]), len(r["files"]), len(r["photos"])])
        print(f"  {o['name']}: {n} design(s) in {base.relative_to(ROOT)}", flush=True)
    print(f"done: {made} packs made, {same} already current, {fail} failed" + (f", {skipped} bundles left out of print packs" if skipped else ""))
    return 1 if fail and not made else 0


def packs(oid: str) -> list:
    """The packs built for one outlet, newest first (for BENCH)."""
    out = []
    for m in sorted((DIR / oid).glob("*/pack.json")):
        try: out.append(json.loads(m.read_text()))
        except (OSError, json.JSONDecodeError): pass
    return sorted(out, key=lambda r: r.get("made_at") or "", reverse=True)


def main():
    ap = argparse.ArgumentParser(description="OUTLETS: the register of places to sell, and upload packs"); sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("list"); l.add_argument("--line", choices=LINES); l.set_defaults(fn=cmd_list)
    sub.add_parser("sheet").set_defaults(fn=cmd_sheet)
    p = sub.add_parser("pick"); p.add_argument("outlet"); p.add_argument("want", choices=["want", "skip", "none"]); p.set_defaults(fn=cmd_pick)
    e = sub.add_parser("export"); e.add_argument("--outlet", action="append"); e.add_argument("--variant", action="append"); e.add_argument("--n", type=int, default=0)
    e.add_argument("--redo", action="store_true"); e.add_argument("--dry-run", action="store_true"); e.set_defaults(fn=cmd_export)
    a = ap.parse_args(); sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
