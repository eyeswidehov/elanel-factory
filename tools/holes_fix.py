#!/usr/bin/env python3
# holes_fix-rev1-2026-11-09.py
# Created 2026-11-09 20:35 PST (Hov: "Yes, fix all 9"). Live listings whose pictures had enclosed paper (cream in a cup handle, between sleigh
# runners, in an ornament's loop) get the rebuilt files (TYPESET rev4j) and photos. Of the 9 flagged, 7 changed; Cookie Crew 4611566573 and
# Merry Girl 4611584192 rebuilt identical (their flagged pictures are not placed, or kept by the final rule), so they are left alone.
#   files  [--listing ID ...] [--limit N] [--apply]   each file: new one up and confirmed on Etsy BEFORE the old is deleted (dpi_fix's method);
#                                                     out/holes-fix/plan.json maps Etsy files to disk (written and matched BEFORE the rebuild)
#   photos [--listing ID ...] [--limit N] [--apply]   every photo replaced at its own rank with overwrite, alt text kept; a photo-1 test listing
#                                                     (leadtest_ok) keeps its lead photo at 1 and the card at 2
# Dry run unless --apply. Before-values on 07 (`before_holes`); stops at the first problem; every listing read back.
import argparse, html, json, sys, time
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents")); sys.path.insert(0, str(ROOT / "tools"))
import herald, dpi_fix, retag, queuefile
Q, OUT = ROOT / "queue", ROOT / "out"; PLAN = OUT / "holes-fix" / "plan.json"
LISTINGS = [4611452467, 4611452565, 4611452821, 4611584024, 4611470362, 4611451943, 4611470636, 4611473370, 4611454705]   # + the Santa and Cozy bundles (Hov: "Yes, fix both"): their zips carry rebuilt member PNGs, collage tiles repainted


def pick(a):
    ids = [l for l in LISTINGS if not a.listing or l in a.listing]
    return ids[: a.limit] if a.limit else ids


def files(a):
    if a.apply: queuefile.hold_records(Q, "holes_fix files")
    rows = json.loads(PLAN.read_text()); shop = herald.env_read()["ETSY_SHOP_ID"]
    pub_p = Q / "07-published.json"; pub = json.loads(pub_p.read_text()); P = {p["listing_id"]: p for p in pub["published"] if p.get("listing_id")}
    n_ok = n_files = 0
    with herald.client() as c:
        for lid in pick(a):
            p = P[lid]; rs = [r for r in rows if r["listing_id"] == lid]
            if p.get("holes_files_ok"): print(f"  {lid} already done"); continue
            before = retag.snap(c, shop, lid); live = dpi_fix.fsnap(c, shop, lid)
            if sorted(f["listing_file_id"] for f in live) != sorted(r["file_id"] for r in rs):
                print(f"  {lid} HELD: the files on Etsy are not the ones in the plan"); break
            print(f"  {lid} [{before['fields']['state']}] {len(rs)} file(s): {', '.join(r['name'] for r in rs)}", flush=True)
            if not a.apply: n_ok += 1; continue
            p.setdefault("before_holes", {})["files"] = live; p["before_holes"]["at"] = datetime.now().isoformat(timespec="seconds"); p["holes_files_ok"] = False
            queuefile.save_records(pub_p, pub)
            try:
                for r in rs:
                    live = dpi_fix.fsnap(c, shop, lid)
                    if len(live) >= 5: raise RuntimeError("already 5 files, no room to upload first")
                    new = herald.upload_file(c, shop, lid, Path(r["path"]), r["name"], len(live) + 1)
                    got = [f for f in dpi_fix.fsnap(c, shop, lid) if f["listing_file_id"] == new.get("listing_file_id")]
                    if not got or not dpi_fix.close(Path(r["path"]), got[0]): raise RuntimeError(f"{r['name']}: new file not confirmed on Etsy, old file kept")
                    d = c.delete(f"/shops/{shop}/listings/{lid}/files/{r['file_id']}")
                    if d.status_code not in (200, 204): raise RuntimeError(f"delete {r['name']} failed {d.status_code}: {d.text[:200]}")
                    n_files += 1; time.sleep(0.05)
                after = retag.snap(c, shop, lid); final = dpi_fix.fsnap(c, shop, lid); bad = []
                if [f["filename"] for f in final] != [r["name"] for r in rs]: bad.append(f"files now {[f['filename'] for f in final]}")
                if {r["file_id"] for r in rs} & {f["listing_file_id"] for f in final}: bad.append("an old file is still there")
                if after["fields"] != before["fields"]: bad.append("fields changed: " + str([k for k in before["fields"] if before["fields"][k] != after["fields"][k]]))
                if after["images"] != before["images"] or sorted(after["tags"]) != sorted(before["tags"]): bad.append("photos or tags changed")
                if bad: raise RuntimeError("; ".join(bad))
                p["files"] = [{"rank": f.get("rank"), "name": f["filename"], "listing_file_id": f["listing_file_id"], "bytes": next(Path(r["path"]).stat().st_size for r in rs if r["name"] == f["filename"])} for f in final]
                p["holes_files_ok"] = True; p["holes_files_at"] = datetime.now().isoformat(timespec="seconds"); queuefile.save_records(pub_p, pub)
                n_ok += 1; print(f"    replaced and read back: {[(f['filename'], f.get('filesize')) for f in final]}", flush=True)
            except Exception as ex:
                queuefile.save_records(pub_p, pub); print(f"    PROBLEM: {type(ex).__name__}: {str(ex)[:300]}"); break
    print(f"done — {n_ok} listing(s) {'replaced' if a.apply else 'would be replaced (dry run; --apply sends)'}, {n_files} file(s).")


def photos(a):
    if a.apply: queuefile.hold_records(Q, "holes_fix photos")
    shop = herald.env_read()["ETSY_SHOP_ID"]
    pub_p = Q / "07-published.json"; pub = json.loads(pub_p.read_text()); P = {p["listing_id"]: p for p in pub["published"] if p.get("listing_id")}
    C = dpi_fix.cards(); n_ok = 0
    with herald.client() as c:
        for lid in pick(a):
            p = P[lid]; vid = p["variant_id"]
            if p.get("holes_photos_ok"): print(f"  {lid} already done"); continue
            shots = [(alt, path) for alt, path in herald.listing_images(C[vid]["files"], vid)]
            if p.get("leadtest_ok"):
                shots = [("lead", OUT / "leadtest" / "leads" / f"{lid}-lead.jpg"), shots[0]] + shots[2:]
            before = retag.snap(c, shop, lid); imgs = c.get(f"/listings/{lid}/images"); imgs.raise_for_status()
            imgs = sorted(imgs.json()["results"], key=lambda i: i["rank"]); why = []
            if before["fields"]["state"] != "active": why.append(f"state {before['fields']['state']}")
            if len(imgs) != len(shots): why.append(f"{len(imgs)} photos on Etsy, {len(shots)} made")
            if {i["listing_image_id"] for i in imgs} - {i.get("listing_image_id") for i in p.get("images") or []}: why.append("a photo on Etsy is not HERALD's own")
            if not all(Path(x).exists() for _, x in shots): why.append("a photo file is missing")
            if why: print(f"  {lid} HELD: {'; '.join(why)}"); break
            print(f"  {lid} {len(shots)} photos: " + ", ".join(Path(x).name for _, x in shots), flush=True)
            if not a.apply: n_ok += 1; continue
            p.setdefault("before_holes", {})["images"] = [{"listing_image_id": i["listing_image_id"], "rank": i["rank"], "alt_text": i.get("alt_text")} for i in imgs]
            p["holes_photos_ok"] = False; queuefile.save_records(pub_p, pub)
            try:
                for i, (_, path) in zip(imgs, shots):
                    herald.upload_image_at(c, shop, lid, Path(path), i["rank"], html.unescape(i.get("alt_text") or "")); time.sleep(0.1)
                after = retag.snap(c, shop, lid); now = c.get(f"/listings/{lid}/images"); now.raise_for_status(); now = sorted(now.json()["results"], key=lambda i: i["rank"]); bad = []
                if len(now) != len(imgs): bad.append(f"{len(imgs)} photos before, {len(now)} after")
                if [html.unescape(i.get("alt_text") or "") for i in now] != [html.unescape(i.get("alt_text") or "") for i in imgs]: bad.append("alt text or order changed")
                if after["fields"] != before["fields"] or sorted(after["tags"]) != sorted(before["tags"]) or after["files"] != before["files"]: bad.append("another field, the tags or the files changed")
                p["images"] = [{"rank": i["rank"], "listing_image_id": i["listing_image_id"]} for i in now]
                if bad: queuefile.save_records(pub_p, pub); print(f"    PROBLEM: {'; '.join(bad)}"); break
                p["holes_photos_ok"] = True; p["holes_photos_at"] = datetime.now().isoformat(timespec="seconds"); queuefile.save_records(pub_p, pub)
                n_ok += 1; print(f"    replaced and read back ({len(now)} photos)", flush=True)
            except Exception as ex:
                queuefile.save_records(pub_p, pub); print(f"    PROBLEM: {type(ex).__name__}: {str(ex)[:300]}"); break
    print(f"done — {n_ok} listing(s) {'updated' if a.apply else 'would be updated (dry run; --apply sends)'}.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest="cmd", required=True)
    for n in ("files", "photos"):
        x = s.add_parser(n); x.add_argument("--listing", nargs="*", type=int, default=[]); x.add_argument("--limit", type=int, default=0); x.add_argument("--apply", action="store_true")
    a = ap.parse_args(); {"files": files, "photos": photos}[a.cmd](a)
