#!/usr/bin/env python3
# live_cleanup-rev1-2026-11-09.py
# Created 2026-11-09 PST. One-off changes to live listings that Hov asked for on 2026-11-09. Dry run unless --apply; before-values saved first; every listing read back.
#   swap --listing ID [--edit "old=>new" ...] [--apply]   the PNG files become the design's current files; WHAT YOU GET rebuilt
#   credit [--listing ID ...] [--apply]   closing credit becomes config listing_rules.credit ("just go with EwDsgnCo for all"); description only
import argparse, html, json, re, sys, time
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents")); sys.path.insert(0, str(ROOT / "tools"))
import herald, listing_rules, retag, dpi_fix, scribe
import queuefile                      # rev3: the listing records' lock and save
Q, OUT = ROOT / "queue", ROOT / "out"
OLD = re.compile(r"Designed by (?:Elanel Make & Motion|Hov at EwDsgnCo)\b[^\n]*?with the assistance of AI tools\.")


def records():
    pub = json.loads((Q / "07-published.json").read_text()); lis = json.loads((Q / "05-listings.json").read_text())
    return pub, lis


def live(pub):
    return [p for p in pub["published"] if p.get("listing_id") and p.get("retag_ok") and p.get("etsy_state") in ("active", "inactive") and p["listing_id"] != 4607231394]


def save(pub, lis):
    queuefile.save_records(Q / "07-published.json", pub); queuefile.save_records(Q / "05-listings.json", lis)


def credit(a):
    if a.apply: queuefile.hold_records(Q, "live_cleanup credit")
    new = listing_rules.credit(); pub, lis = records(); shop = herald.env_read()["ETSY_SHOP_ID"]
    rows = [p for p in live(pub) if not a.listing or p["listing_id"] in a.listing]
    todo, held, same, before = [], 0, 0, {}
    with herald.client() as c:
        for p in rows:
            lid = p["listing_id"]; b = retag.snap(c, shop, lid); d = html.unescape(b["fields"]["description"] or "")
            hits = OLD.findall(d)
            if new in d and not hits: same += 1; continue
            if len(hits) != 1: held += 1; print(f"  {lid} HELD: {len(hits)} credit lines found", flush=True); continue
            before[str(lid)] = b; todo.append((p, OLD.sub(new, d))); time.sleep(0.05)
        print(f"{len(todo)} to change, {same} already right, {held} held. New credit: {new}", flush=True)
        if not a.apply: print("Dry run: nothing sent; --apply sends. Description only."); return
        if before: (OUT / f"etsy-before-credit-{datetime.now():%Y-%m-%d-%H%M%S}.json").write_text(json.dumps(before, indent=1))
        ok = bad = 0
        for p, text in todo:
            lid = p["listing_id"]; b = before[str(lid)]
            u = c.patch(f"/shops/{shop}/listings/{lid}", data={"description": text})
            if u.status_code != 200: bad += 1; print(f"  {lid} FAILED {u.status_code}: {u.text[:300]}", flush=True); break
            n = retag.snap(c, shop, lid); probs = []
            if html.unescape(n["fields"]["description"] or "") != text: probs.append("description read back differently")
            if {k: v for k, v in n["fields"].items() if k != "description"} != {k: v for k, v in b["fields"].items() if k != "description"}: probs.append("another field changed")
            if n["images"] != b["images"] or n["files"] != b["files"] or sorted(n["tags"]) != sorted(b["tags"]): probs.append("photos, files or tags changed")
            if probs: bad += 1; print(f"  {lid} PROBLEM: {'; '.join(probs)}", flush=True); break
            for l in lis["listings"]:
                if l.get("variant_id") == p["variant_id"]: l.setdefault("before_credit", l.get("description")); l["description"] = text
            p["credit_at"] = datetime.now().isoformat(timespec="seconds"); save(pub, lis); ok += 1; print(f"  {lid} ok", flush=True); time.sleep(0.05)
    print(f"done — {ok} updated and read back, {bad} problem(s), {same} already right, {held} held. Description only.")


def swap(a):
    if a.apply: queuefile.hold_records(Q, "live_cleanup swap")
    """A listing's PNG files become the design's current files (new file up and confirmed before the old is deleted); the WHAT YOU GET block is rebuilt from them; --edit fixes wording that no longer fits the art."""
    pub, lis = records(); shop = herald.env_read()["ETSY_SHOP_ID"]; p = next(x for x in pub["published"] if x.get("listing_id") == a.listing); lid, vid = p["listing_id"], p["variant_id"]
    ds = json.loads((Q / "03-designs.json").read_text())["designs"]; d, v = next((d, v) for d in ds for v in d.get("variants", []) if v["variant_id"] == vid); files = v["files"]
    concepts = {c["concept_id"]: c for c in json.loads((Q / "01-concepts.json").read_text())["queue"]}; c_ = concepts.get(d["concept_id"], {"concept_id": d["concept_id"], "keyword": d["keyword"], "tag_bank": [], "digital": d.get("digital", True)})
    with herald.client() as c:
        b = retag.snap(c, shop, lid); old = dpi_fix.fsnap(c, shop, lid); text = html.unescape(b["fields"]["description"] or "")
        if "WHAT YOU GET" not in text: sys.exit("no WHAT YOU GET block")
        for e in a.edit:
            x, y = e.split("=>"); 
            if text.count(x) != 1: sys.exit(f"edit found {text.count(x)} times: {x[:50]}")
            text = text.replace(x, y)
        new_text = text[:text.index("WHAT YOU GET")] + scribe.fixed_block(c_, files)
        plan = []
        for f in old:
            n = f["filename"]
            if n.endswith("-transparent.png"): plan.append((f, OUT / files["transparent_png"], n))
            elif re.search(r"-\d+px\.png$", n): plan.append((f, OUT / files["print_png"], re.sub(r"-\d+px\.png$", f"-{files['print_px']}px.png", n)))
            else: sys.exit(f"no rule for {n}")
        print(new_text[-620:]); print([(f["filename"], str(path.relative_to(OUT)), name) for f, path, name in plan])
        if listing_rules.credit() not in new_text: sys.exit("the block has no credit")
        if not a.apply: print("Dry run: nothing sent; --apply sends."); return
        (OUT / f"etsy-before-swap-{lid}-{datetime.now():%Y-%m-%d-%H%M%S}.json").write_text(json.dumps({"snap": b, "files": old}, indent=1)); p["before_swap"] = {"at": datetime.now().isoformat(timespec="seconds"), "files": old}; save(pub, lis)
        for f, path, name in plan:
            live_now = dpi_fix.fsnap(c, shop, lid); new = herald.upload_file(c, shop, lid, path, name, len(live_now) + 1)
            got = [x for x in dpi_fix.fsnap(c, shop, lid) if x["listing_file_id"] == new.get("listing_file_id")]
            if not got or not dpi_fix.close(path, got[0]): sys.exit(f"{name}: not confirmed on Etsy, old file kept")
            r = c.delete(f"/shops/{shop}/listings/{lid}/files/{f['listing_file_id']}")
            if r.status_code not in (200, 204): sys.exit(f"delete failed {r.status_code}: {r.text[:200]}")
        u = c.patch(f"/shops/{shop}/listings/{lid}", data={"description": new_text})
        if u.status_code != 200: sys.exit(f"description FAILED {u.status_code}: {u.text[:300]}")
        n = retag.snap(c, shop, lid); final = dpi_fix.fsnap(c, shop, lid); probs = []
        if html.unescape(n["fields"]["description"] or "") != new_text: probs.append("description read back differently")
        if {k: v2 for k, v2 in n["fields"].items() if k != "description"} != {k: v2 for k, v2 in b["fields"].items() if k != "description"}: probs.append("another field changed")
        if n["images"] != b["images"] or sorted(n["tags"]) != sorted(b["tags"]): probs.append("photos or tags changed")
        if [x["filename"] for x in final] != [name for _, _, name in plan]: probs.append(f"files now {[x['filename'] for x in final]}")
        print("PROBLEM: " + "; ".join(probs) if probs else f"replaced and read back: {[(x['filename'], x.get('filesize')) for x in final]}")
        by = {name: path for _, path, name in plan}
        p["files"] = [{"rank": x.get("rank"), "name": x["filename"], "listing_file_id": x["listing_file_id"], "bytes": by[x["filename"]].stat().st_size} for x in final]; p["swap_at"] = datetime.now().isoformat(timespec="seconds"); p["dpi_ok"] = True
        for l in lis["listings"]:
            if l.get("variant_id") == vid: l.setdefault("before_swap", {"description": l.get("description"), "files": l.get("files")}); l["description"] = new_text; l["files"] = files
        save(pub, lis)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("credit"); x.add_argument("--listing", nargs="*", type=int, default=[]); x.add_argument("--apply", action="store_true")
    w = s.add_parser("swap"); w.add_argument("--listing", type=int, required=True); w.add_argument("--edit", action="append", default=[]); w.add_argument("--apply", action="store_true")
    a = ap.parse_args(); {"credit": credit, "swap": swap}[a.cmd](a)
