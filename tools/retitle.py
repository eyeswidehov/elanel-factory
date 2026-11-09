#!/usr/bin/env python3
# retitle-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: long-tail keyword chains in titles). `draft` reads only and sends nothing to Etsy; writes out/titles/proposed-<date>.json and a review sheet.
# Shape: the design's phrase + formats, then long-tail buyer phrases chained with commas, then what the files are for. Facts come from the file record (cut-file words only when every design has one).
#   draft [--variant ID ...] [--limit N]
#   apply [--listing ID ...] [--apply]   sends the newest proposed-<date>.json, titles only (Hov 2026-11-09: "Yes, apply them"); dry run unless --apply
import argparse, html, json, re, sys, time
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
sys.path.insert(0, str(ROOT / "tools"))
import herald, listing_rules, retag, scribe, tagrules, titlerules
import queuefile                      # rev3: the listing records' lock and save
Q, OUT = ROOT / "queue", ROOT / "out"
MAX = titlerules.MAX


def draft(a):
    pub = [p for p in json.loads((Q / "07-published.json").read_text())["published"] if p.get("listing_id") and p.get("retag_ok") and p["listing_id"] != 4607231394]
    L = {l["variant_id"]: l for l in json.loads((Q / "05-listings.json").read_text())["listings"] if l.get("variant_id")}
    C = {v["variant_id"]: (d, v) for d in json.loads((Q / "03-designs.json").read_text())["designs"] for v in d.get("variants", [])}
    llm = lambda s, u: scribe.extract_json(scribe.call_llm(s, u, None, lambda m: None)); out = []; n = 0
    for p in pub:
        vid = p["variant_id"]
        if a.variant and vid not in a.variant: continue
        if a.limit and n >= a.limit: break
        n += 1; l = L[vid]; d, v = C[vid]; kind, svg, cut = tagrules.facts(v)
        title, errs, note = titlerules.build(l.get("title"), v, {"niche": l.get("niche"), "description": l.get("description"), "tags": l.get("tags")}, llm)
        out.append({"listing_id": p["listing_id"], "variant_id": vid, "kind": kind, "cut": cut, "old": l.get("title"), "new": title, "chars": len(title), "errs": errs, "note": note})
        print(f"{n:3d} {len(title):3d} {title}" + (f"   !! {errs}" if errs else ""), flush=True)
    (OUT / "titles").mkdir(exist_ok=True); day = datetime.now().strftime("%Y-%m-%d")
    (OUT / "titles" / (f"sample-{day}.json" if a.variant or a.limit else f"proposed-{day}.json")).write_text(json.dumps(out, indent=1))
    if not (a.variant or a.limit):
        now = datetime.now().strftime("%Y-%m-%d %H:%M PST")
        (OUT / "titles" / f"titles-review-rev1-{day}.md").write_text(f"# Title review, rev1, {now}\n\nNothing here is on Etsy. Limit 140 characters.\n\n| Listing | Now | New | Chars |\n|---|---|---|---|\n" + "".join(f"| {x['listing_id']} | {x['old']} | {x['new']} | {x['chars']} |\n" for x in out))
    print(f"done — {len(out)} drafted, {sum(1 for x in out if x['errs'])} break a rule. Nothing sent to Etsy.")


def apply(a):
    if a.apply: queuefile.hold_records(Q, "retitle apply")
    """Titles only (updateListing PATCH with one field). Dry run unless --apply. The title on Etsy must still be the one the draft was made against."""
    props = json.loads(sorted((OUT / "titles").glob("proposed-*.json"))[-1].read_text()); props = [x for x in props if not a.listing or x["listing_id"] in a.listing]
    shop = herald.env_read()["ETSY_SHOP_ID"]; pub_p, lis_p = Q / "07-published.json", Q / "05-listings.json"; pub = json.loads(pub_p.read_text()); lis = json.loads(lis_p.read_text())
    P = {p["listing_id"]: p for p in pub["published"] if p.get("listing_id")}
    C = {v["variant_id"]: v for d in json.loads((Q / "03-designs.json").read_text())["designs"] for v in d.get("variants", [])}
    todo, before, held, same = [], {}, 0, 0
    with herald.client() as c:
        for x in props:
            lid = x["listing_id"]; b = retag.snap(c, shop, lid); cur = html.unescape(b["fields"]["title"] or ""); v = C[x["variant_id"]]
            why = list(listing_rules.title_shape_errors(x["new"], v.get("files") or {}, v.get("text") or ""))
            if len(x["new"]) > MAX or len(re.findall(r"\b[A-Z]{2}", x["new"])) > 3 or x["new"].count("&") > 1: why.append("breaks Etsy's title limits")
            if b["fields"]["state"] not in ("active", "inactive"): why.append(f"state {b['fields']['state']}")
            if cur == x["new"]: same += 1; continue
            if cur != x["old"]: why.append(f"title on Etsy changed: {cur[:60]}")
            if why: held += 1; print(f"  {lid} HELD: {'; '.join(why)}", flush=True); continue
            before[str(lid)] = b; todo.append(x); time.sleep(0.05)
        print(f"{len(todo)} to change, {same} already new, {held} held.", flush=True)
        if not a.apply: print("Dry run: nothing sent; --apply sends. Titles only."); return
        if before: (OUT / "titles" / f"etsy-before-titles-{datetime.now():%Y-%m-%d-%H%M%S}.json").write_text(json.dumps(before, indent=1))
        ok = bad = 0
        for x in todo:
            lid = x["listing_id"]; b = before[str(lid)]; p = P[lid]
            p["before_title"] = {"at": datetime.now().isoformat(timespec="seconds"), "title": b["fields"]["title"]}; queuefile.save_records(pub_p, pub)
            u = c.patch(f"/shops/{shop}/listings/{lid}", data={"title": x["new"]})
            if u.status_code != 200: bad += 1; print(f"  {lid} FAILED {u.status_code}: {u.text[:300]}", flush=True); break
            n = retag.snap(c, shop, lid); probs = []
            if html.unescape(n["fields"]["title"] or "") != x["new"]: probs.append(f"title read back as {n['fields']['title']}")
            if {k: v2 for k, v2 in n["fields"].items() if k != "title"} != {k: v2 for k, v2 in b["fields"].items() if k != "title"}: probs.append("another field changed")
            if n["images"] != b["images"] or n["files"] != b["files"] or sorted(n["tags"]) != sorted(b["tags"]): probs.append("photos, files or tags changed")
            if probs: bad += 1; print(f"  {lid} PROBLEM: {'; '.join(probs)}", flush=True); break
            for l in lis["listings"]:
                if l.get("variant_id") == x["variant_id"]: l.setdefault("before_retitle", l.get("title")); l["title"] = x["new"]
            p["retitle_at"] = datetime.now().isoformat(timespec="seconds"); queuefile.save_records(pub_p, pub); queuefile.save_records(lis_p, lis); ok += 1
            print(f"  {lid} [{n['fields']['state']}] ok", flush=True); time.sleep(0.05)
    print(f"done — {ok} updated and read back, {bad} problem(s), {same} already new, {held} held. Titles only.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest="cmd", required=True)
    d = s.add_parser("draft"); d.add_argument("--variant", nargs="*", default=[]); d.add_argument("--limit", type=int, default=0)
    e = s.add_parser("apply"); e.add_argument("--listing", nargs="*", type=int, default=[]); e.add_argument("--apply", action="store_true")
    a = ap.parse_args(); {"draft": draft, "apply": apply}[a.cmd](a)
