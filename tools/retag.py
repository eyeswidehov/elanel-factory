#!/usr/bin/env python3
# retag-rev1-2026-11-08.py
# Created 2026-11-08 PST (Hov: "we need to go through all of the listings and update the tags. some of these tags seem terrible").
# Drafts new Etsy tags for every listing on view, for Hov to review. `draft` reads only; it sends nothing to Etsy and changes no queue file.
# Etsy Seller Handbook: categories and attributes already act as tags, multi-word phrases beat single words, plurals don't matter.
# Slots: format and method tags come from the file record (DTF on any listing with a PNG; HTV and Cricut only when every design has cut files);
# one tag is the design's own phrase; the text model only chooses from Hov-editable buyer phrases in config/tag-phrases.yaml, plus up to 2 "<main subject> shirt/tee/sign" tags.
#   draft [--variant ID ...] [--limit N]   writes out/tags/proposed-<date>.json and out/tags/tags-review-rev1-<date>.md
#   apply [--variant ID ...] [--limit N] [--apply]   sends the newest proposed-<date>.json to Etsy, tags only; dry run unless --apply (Hov 2026-11-08: "Yes, apply them")
import argparse, html, json, re, sys, time
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import scribe, herald, tagrules
import queuefile                      # rev3: the listing records' lock and save
Q, OUT = ROOT / "queue", ROOT / "out"
MAX, COUNT, TAG_OK = tagrules.MAX, tagrules.COUNT, tagrules.TAG_OK
def load():
    pub = [p for p in json.loads((Q / "07-published.json").read_text())["published"] if p.get("listing_id") and p.get("band_ok")]
    L = {l["variant_id"]: l for l in json.loads((Q / "05-listings.json").read_text())["listings"] if l.get("variant_id")}
    C = {}
    for d in json.loads((Q / "03-designs.json").read_text())["designs"]:
        for v in d.get("variants", []): C[v["variant_id"]] = (d, v)
    return pub, L, C
def blocklist():
    return [x.strip().lower() for x in (ROOT / "prompts" / "blocklist.txt").read_text().splitlines() if x.strip() and not x.startswith("#")]
def draft(a):
    pub, L, C = load(); block = blocklist()
    is_blocked = lambda t: any(re.search(rf"\b{re.escape(x)}\b", t) for x in block)
    llm = lambda s, u: scribe.extract_json(scribe.call_llm(s, u, None, lambda m: None))
    etsy = json.loads(sorted(OUT.glob("etsy-before-band-all-*.json"))[-1].read_text())
    out = []; n = 0
    for p in pub:
        vid = p["variant_id"]
        if a.variant and vid not in a.variant: continue
        if a.limit and n >= a.limit: break
        n += 1; l = L[vid]; d, v = C[vid]; kind, svg, cut = tagrules.facts(v)
        cur = [t for t in etsy[str(p["listing_id"])]["tags"]]
        tags, note = tagrules.build(l.get("niche") or d.get("niche"), f"{l.get('title')} {l.get('keyword')}", l.get("title"), l.get("description"), v, llm, is_blocked)
        if tags is None:
            print(f"{n:3d} {p['listing_id']} skipped: {note}", flush=True); continue
        out.append({"listing_id": p["listing_id"], "variant_id": vid, "state": p.get("etsy_state"), "kind": kind, "cut": cut, "title": l.get("title"), "old": cur, "new": tags, "short": COUNT - len(tags), "note": note})
        print(f"{n:3d} {p['listing_id']} {kind:6s} {len(tags)}/13  {'; '.join(tags)}"[:230], flush=True)
    day = datetime.now().strftime("%Y-%m-%d")
    (OUT / "tags" / (f"sample-{day}.json" if a.variant or a.limit else f"proposed-{day}.json")).write_text(json.dumps(out, indent=1))   # a partial run never replaces the full proposal
    print(f"done — {len(out)} listing(s) drafted, {sum(1 for x in out if x['short'])} short of 13. Nothing sent to Etsy.")
KEEP = ("state", "title", "description", "price", "quantity", "shop_section_id", "taxonomy_id", "materials", "who_made", "when_made", "listing_type", "is_supply")
def snap(c, shop, lid):
    r = c.get(f"/listings/{lid}"); r.raise_for_status(); j = r.json()
    im = c.get(f"/listings/{lid}/images"); im.raise_for_status()
    fl = c.get(f"/shops/{shop}/listings/{lid}/files"); fl.raise_for_status()
    return {"fields": {k: j.get(k) for k in KEEP}, "tags": [html.unescape(t) for t in j.get("tags") or []],
            "images": sorted((i["rank"], i["listing_image_id"]) for i in im.json().get("results", [])),
            "files": sorted((f.get("listing_file_id"), f.get("filename"), f.get("filesize")) for f in fl.json().get("results", []))}
def valid(t):
    return len(t) == COUNT and len(set(t)) == COUNT and all(len(x) <= MAX and TAG_OK.fullmatch(x) for x in t)
def apply(a):
    if a.apply: queuefile.hold_records(Q, "retag apply")
    """Tags only (updateListing PATCH with one field). Dry run unless --apply. Live tags must still be the ones the draft was made against."""
    props = json.loads(sorted((OUT / "tags").glob("proposed-*.json"))[-1].read_text())
    if a.variant: props = [x for x in props if x["variant_id"] in a.variant]
    if a.limit: props = props[:a.limit]
    shop = herald.env_read().get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    pub_p, lis_p = Q / "07-published.json", Q / "05-listings.json"; pub = json.loads(pub_p.read_text()); lis = json.loads(lis_p.read_text())
    P = {p["listing_id"]: p for p in pub["published"] if p.get("listing_id")}
    todo, held, same, before = [], 0, 0, {}
    with herald.client() as c:
        for x in props:
            lid = x["listing_id"]; b = snap(c, shop, lid); why = []
            if b["fields"]["state"] not in ("active", "draft", "inactive"): why.append(f"state {b['fields']['state']}")
            if not valid(x["new"]): why.append("proposed tags break Etsy's limits")
            if sorted(b["tags"]) == sorted(x["new"]): same += 1; continue
            if sorted(b["tags"]) != sorted(x["old"]): why.append("tags on Etsy changed since the draft")
            if why: held += 1; print(f"  {lid} HELD: {'; '.join(why)}", flush=True); continue
            before[str(lid)] = b; todo.append(x); time.sleep(0.05)
        print(f"{len(todo)} to change, {same} already new, {held} held.", flush=True)
        if not a.apply:
            print("Dry run: nothing sent; --apply sends. Tags only."); return
        if before:
            (OUT / "tags" / f"etsy-before-tags-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}.json").write_text(json.dumps(before, indent=1))
        n_ok = n_bad = 0
        for x in todo:
            lid, vid = x["listing_id"], x["variant_id"]; b = before[str(lid)]; p = P[lid]
            p["before_tags"] = {"at": datetime.now().isoformat(timespec="seconds"), "tags": b["tags"]}; p["retag_ok"] = False
            queuefile.save_records(pub_p, pub)                       # the before-values are on disk BEFORE the write
            u = c.patch(f"/shops/{shop}/listings/{lid}", data={"tags": ",".join(x["new"])})
            if u.status_code != 200:
                n_bad += 1; print(f"  {lid} FAILED {u.status_code}: {u.text[:300]}", flush=True); continue
            n = snap(c, shop, lid); bad = []
            if sorted(n["tags"]) != sorted(x["new"]): bad.append(f"tags read back as {n['tags']}")
            for k in ("fields", "images", "files"):
                if n[k] != b[k]: bad.append(f"{k} changed: " + (str([f for f in b[k] if b[k][f] != n[k].get(f)]) if k == "fields" else "ids differ"))
            if bad:
                n_bad += 1; print(f"  {lid} PROBLEM: {'; '.join(bad)}", flush=True); continue
            p["retag_ok"] = True; p["retag_at"] = datetime.now().isoformat(timespec="seconds"); queuefile.save_records(pub_p, pub)
            for l in lis["listings"]:
                if l.get("variant_id") == vid: l.setdefault("before_retag", l.get("tags")); l["tags"] = x["new"]
            queuefile.save_records(lis_p, lis); n_ok += 1
            print(f"  {lid} [{n['fields']['state']}] ok", flush=True); time.sleep(0.05)
    print(f"done — {n_ok} updated and read back, {n_bad} problem(s), {same} already new, {held} held. Tags only.")
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest="cmd", required=True)
    d = s.add_parser("draft"); d.add_argument("--variant", nargs="*", default=[]); d.add_argument("--limit", type=int, default=0)
    e = s.add_parser("apply"); e.add_argument("--variant", nargs="*", default=[]); e.add_argument("--limit", type=int, default=0); e.add_argument("--apply", action="store_true")
    a = ap.parse_args(); {"draft": draft, "apply": apply}[a.cmd](a)
