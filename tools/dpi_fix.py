#!/usr/bin/env python3
# dpi_fix-rev1-2026-11-08.py
# Created 2026-11-08 23:58 PST (Hov: "Yes, fix DPI"). Puts 300 DPI into the print PNGs, on disk and on Etsy.
#   inventory                     read-only: which Etsy file comes from which file on disk, and whether they still match
#   plan                          read-only: saves that list to out/dpi/plan.json. Run BEFORE stamp; sizes can only be compared with Etsy before the files change
#   stamp [--apply]               writes 300 DPI into the PNGs and the PNGs inside zips, pixels checked identical; dry run unless --apply
#   upload [--variant ID ...] [--limit N] [--state S] [--apply]   replaces each listing's files on Etsy, new file first, then the old one deleted; dry run unless --apply
import argparse, hashlib, io, json, os, re, sys, time, zipfile
from datetime import datetime
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents")); sys.path.insert(0, str(ROOT / "tools"))
import herald, pngdpi, retag
import queuefile                      # rev3: the listing records' lock and save
Q, OUT = ROOT / "queue", ROOT / "out"
PLAN = OUT / "dpi" / "plan.json"


def walk(x, ext):
    if isinstance(x, dict):
        for v in x.values(): yield from walk(v, ext)
    elif isinstance(x, list):
        for v in x: yield from walk(v, ext)
    elif isinstance(x, str) and x.lower().endswith(ext):
        yield x


def cards():
    return {v["variant_id"]: v for d in json.loads((Q / "03-designs.json").read_text())["designs"] for v in d.get("variants", [])}


def local_for(name, vid, files):
    """The file on disk behind one file on Etsy, or None."""
    if name.endswith(".zip"):
        for z in ((files.get("bundle") or {}).get("zips") or []):
            if Path(z).name == name: return OUT / z
        p = OUT / "listing-files" / vid / name
        return p if p.exists() else None
    if name.endswith("-transparent.png") and files.get("transparent_png"): return OUT / files["transparent_png"]
    if "-back-dark-shirts-" in name and files.get("dark_png"): return OUT / files["dark_png"]
    if re.search(r"-\d+px\.png$", name) and files.get("print_png"): return OUT / files["print_png"]
    return None


def kb(s):
    m = re.match(r"([\d.,]+)\s*(KB|MB|B|GB)", str(s), re.I)
    return float(m[1].replace(",", "")) * {"b": 1 / 1024, "kb": 1, "mb": 1024, "gb": 1048576}[m[2].lower()] if m else None


def plan(c, shop):
    pub = [p for p in json.loads((Q / "07-published.json").read_text())["published"] if p.get("retag_ok")]
    C = cards(); rows = []
    for p in pub:
        lid, vid = p["listing_id"], p["variant_id"]; files = C[vid].get("files") or {}
        r = c.get(f"/shops/{shop}/listings/{lid}/files"); r.raise_for_status()
        for f in sorted(r.json().get("results", []), key=lambda x: x.get("rank", 0)):
            path = local_for(f["filename"], vid, files); size = path.stat().st_size if path and path.exists() else None
            rows.append({"listing_id": lid, "variant_id": vid, "state": p.get("etsy_state"), "file_id": f["listing_file_id"], "rank": f.get("rank"), "name": f["filename"], "etsy": f.get("filesize"),
                         "path": str(path) if path else None, "bytes": size, "match": bool(size) and abs(size / 1024 - (kb(f.get("filesize")) or 0)) <= max(0.02 * size / 1024, 2)})
    return rows


def inventory(a):
    with herald.client() as c:
        rows = plan(c, herald.env_read().get("ETSY_SHOP_ID") or sys.exit("run whoami first"))
    (OUT / "tags").mkdir(exist_ok=True)
    print(len(rows), "files on", len({r["listing_id"] for r in rows}), "listings;", sum(r["match"] for r in rows), "match the file on disk")
    per = {}
    for r in rows: per[r["listing_id"]] = per.get(r["listing_id"], 0) + 1
    print("most files on one listing:", max(per.values()), "| largest on disk MB:", round(max(r["bytes"] or 0 for r in rows) / 1048576, 1))
    for r in rows:
        if not r["match"]: print(f"  NO MATCH {r['listing_id']} [{r['state']}] {r['name']} etsy={r['etsy']} disk={r['bytes']} {r['path'] and Path(r['path']).relative_to(OUT)}")


def save_plan(a):
    """Written BEFORE any file on disk changes, while sizes can still be compared with Etsy."""
    with herald.client() as c:
        rows = plan(c, herald.env_read()["ETSY_SHOP_ID"])
    PLAN.parent.mkdir(exist_ok=True); PLAN.write_text(json.dumps(rows, indent=1))
    print(f"{len(rows)} files, {sum(r['match'] for r in rows)} match -> {PLAN}")


def targets():
    """Every print PNG and zip of an approved design or a listing on view. JPEGs, SVGs and the queue files are not touched."""
    keep = {p["variant_id"] for p in json.loads((Q / "07-published.json").read_text())["published"] if p.get("retag_ok")}
    png, zips = set(), set()
    for vid, v in cards().items():
        if v.get("status") != "approved" and vid not in keep: continue
        f = v.get("files") or {}
        png |= {OUT / x for x in walk(f, ".png")}; zips |= {OUT / x for x in walk(f, ".zip")}
        zips |= set((OUT / "listing-files" / vid).glob("*.zip"))
    return sorted(p for p in png if p.exists()), sorted(p for p in zips if p.exists())


def pixels(b):
    im = Image.open(io.BytesIO(b)); im.load()
    return im.size, im.mode, hashlib.sha256(im.tobytes()).hexdigest()


def replace(path, data):
    st = path.stat(); tmp = path.with_name(path.name + ".dpi-tmp"); tmp.write_bytes(data)
    os.replace(tmp, path); os.utime(path, (st.st_atime, st.st_mtime))       # the modified time stays: the design was not remade


def stamp_all(a):
    png, zips = targets(); n_p = n_z = same = 0
    for p in png:
        b = p.read_bytes(); new = pngdpi.stamp(b)
        if new == b: same += 1; continue
        if pixels(b) != pixels(new): sys.exit(f"pixels differ, stopped: {p}")
        n_p += 1
        if a.apply: replace(p, new)
    for z in zips:
        out = io.BytesIO(); changed = False
        with zipfile.ZipFile(z) as zi, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
            for m in zi.infolist():
                b = zi.read(m)
                if m.filename.lower().endswith(".png"):
                    new = pngdpi.stamp(b)
                    if new != b:
                        if pixels(b) != pixels(new): sys.exit(f"pixels differ, stopped: {z} {m.filename}")
                        b = new; changed = True
                zo.writestr(m, b, compress_type=zipfile.ZIP_DEFLATED)
        if not changed: same += 1; continue
        with zipfile.ZipFile(z) as x, zipfile.ZipFile(io.BytesIO(out.getvalue())) as y:
            if x.namelist() != y.namelist(): sys.exit(f"members differ, stopped: {z}")
            if any(x.getinfo(n).CRC != y.getinfo(n).CRC for n in x.namelist() if not n.lower().endswith(".png")): sys.exit(f"a non-PNG member changed, stopped: {z}")
            if y.testzip(): sys.exit(f"bad zip, stopped: {z}")
        n_z += 1
        if a.apply: replace(z, out.getvalue())
    print(f"{n_p} PNG(s), {n_z} zip(s) {'stamped' if a.apply else 'would be stamped (dry run; --apply writes)'}, {same} already 300 DPI, pixels verified identical.")


def fsnap(c, shop, lid):
    r = c.get(f"/shops/{shop}/listings/{lid}/files"); r.raise_for_status()
    return sorted(r.json().get("results", []), key=lambda x: x.get("rank", 0))


def close(path, f):
    size = path.stat().st_size / 1024; k = kb(f.get("filesize"))
    return k is not None and abs(size - k) <= max(0.02 * size, 2)


def upload(a):
    if a.apply: queuefile.hold_records(Q, "dpi_fix upload")
    """One file at a time: the new file goes up and is confirmed on Etsy BEFORE the old one is deleted (deleting a listing's last file makes it a physical listing)."""
    rows = json.loads(PLAN.read_text()); shop = herald.env_read()["ETSY_SHOP_ID"]
    pub_p = Q / "07-published.json"; pub = json.loads(pub_p.read_text()); P = {p["listing_id"]: p for p in pub["published"] if p.get("listing_id")}
    by = {}
    for r in rows: by.setdefault(r["listing_id"], []).append(r)
    n_ok = n_bad = n_held = n_done = n_files = 0
    with herald.client() as c:
        for lid, rs in by.items():
            p = P[lid]
            if a.variant and p["variant_id"] not in a.variant: continue
            if not all(r["match"] and r["path"] for r in rs):
                n_held += 1; print(f"  {lid} HELD: the file on disk is not the file on Etsy", flush=True); continue
            if p.get("dpi_ok"): n_done += 1; continue
            if a.limit and n_ok + n_bad >= a.limit: break
            if a.state and p.get("etsy_state") != a.state: continue
            before = retag.snap(c, shop, lid); live = fsnap(c, shop, lid)
            print(f"  {lid} [{before['fields']['state']}] {len(rs)} file(s)", flush=True)
            if not a.apply: n_ok += 1; n_files += len(rs); continue
            p.setdefault("before_dpi", {"at": datetime.now().isoformat(timespec="seconds"), "files": live}); p["dpi_ok"] = False; queuefile.save_records(pub_p, pub)
            kept = set()
            try:
                for r in rs:
                    live = fsnap(c, shop, lid); old_there = any(f["listing_file_id"] == r["file_id"] for f in live)
                    fresh = [f for f in live if f["filename"] == r["name"] and f["listing_file_id"] != r["file_id"]]
                    if not old_there and fresh: continue                    # done on an earlier run
                    if not old_there: raise RuntimeError(f"{r['name']} is gone from Etsy and has no replacement")
                    if not fresh:
                        if len(live) >= 5: raise RuntimeError("already 5 files, no room to upload first")
                        try:
                            new = herald.upload_file(c, shop, lid, Path(r["path"]), r["name"], len(live) + 1)
                        except RuntimeError as ex:
                            if f"File {r['file_id']} is already attached" in str(ex):   # Etsy already holds these exact bytes: the file needed no change, so it stays
                                kept.add(r["file_id"]); print(f"    unchanged, kept: {r['name']}", flush=True); continue
                            raise
                        fresh = [f for f in fsnap(c, shop, lid) if f["listing_file_id"] == new.get("listing_file_id")]
                    if not fresh or not close(Path(r["path"]), fresh[0]): raise RuntimeError(f"{r['name']}: new file not confirmed on Etsy, old file kept")
                    d = c.delete(f"/shops/{shop}/listings/{lid}/files/{r['file_id']}")
                    if d.status_code not in (200, 204): raise RuntimeError(f"delete {r['name']} failed {d.status_code}: {d.text[:200]}")
                    n_files += 1; time.sleep(0.05)
                after = retag.snap(c, shop, lid); final = fsnap(c, shop, lid); bad = []
                want, now = [r["name"] for r in rs], [f["filename"] for f in final]        # a kept file holds its place while the others go behind it, so the order can differ
                if (sorted(now) != sorted(want)) if kept else (now != want): bad.append(f"files now {now}")
                if ({r["file_id"] for r in rs} - kept) & {f["listing_file_id"] for f in final}: bad.append("an old file is still there")
                if after["fields"] != before["fields"]: bad.append("fields changed: " + str([k for k in before["fields"] if before["fields"][k] != after["fields"][k]]))
                if after["images"] != before["images"] or sorted(after["tags"]) != sorted(before["tags"]): bad.append("photos or tags changed")
                if bad: raise RuntimeError("; ".join(bad))
                p["files"] = [{"rank": f.get("rank"), "name": f["filename"], "listing_file_id": f["listing_file_id"], "bytes": next(Path(r["path"]).stat().st_size for r in rs if r["name"] == f["filename"])} for f in final]
                p["dpi_ok"] = True; p["dpi_at"] = datetime.now().isoformat(timespec="seconds"); n_ok += 1; print("    replaced and read back", flush=True)
            except Exception as ex:
                n_bad += 1; print(f"    PROBLEM: {type(ex).__name__}: {str(ex)[:300]}", flush=True)
                if a.apply: queuefile.save_records(pub_p, pub); break       # stop at the first problem
            queuefile.save_records(pub_p, pub)
    print(f"done — {n_ok} listing(s) {'replaced' if a.apply else 'would be replaced (dry run; --apply sends)'}, {n_files} file(s), {n_done} already done, {n_held} held, {n_bad} problem(s).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("inventory"); s.add_parser("plan")
    x = s.add_parser("stamp"); x.add_argument("--apply", action="store_true")
    u = s.add_parser("upload"); u.add_argument("--variant", nargs="*", default=[]); u.add_argument("--limit", type=int, default=0); u.add_argument("--state", default=""); u.add_argument("--apply", action="store_true")
    a = ap.parse_args(); {"inventory": inventory, "plan": save_plan, "stamp": stamp_all, "upload": upload}[a.cmd](a)
