#!/usr/bin/env python3
"""
purge-rev1-2026-11-07.py
Clear artwork the factory will never use (Hov 2026-11-07: "we definitely have a lot of artwork files that are unusable and will never
be used ... how do we purge them?").
Created: 2026-11-07 23:00 PST (rev1)

DRY RUN BY DEFAULT. `python3 tools/purge.py` lists what would go, by category, and writes the list to
out/purge/purge-<stamp>.txt (for Hov) and .json (for --apply). Nothing is touched.
`python3 tools/purge.py --apply out/purge/purge-<stamp>.json` deletes exactly that list (each path re-checked: a path that no longer
qualifies is skipped), after Hov's OK (rule 2). Every deleted path goes to out/purge/purge-log-<date>.jsonl.

Categories (settings in config/factory.yaml `purge:`):
  rejected      designs Hov rejected (hov_rejected) and older versions replaced by a fix (superseded): the full render and any files
                (out/files/<concept>/<variant>/) are deleted; a 512 px JPEG thumbnail is written first beside the render
                (out/designs/<concept>/<stem>.thumb.jpg) and the card's `file` points to it, so BENCH still shows it and the taste
                pre-sort keeps its negative example (the 7b decision). Prompt, seed, style and verdict stay on the card.
                KEPT: any design with an Etsy listing on record that is active, draft, inactive or never read (only `gone` is purged).
  comfy         ~/comfy-outputs: ComfyUI's own copy of every render. No factory code reads it (FORGE, typeset and MOCKUP fetch each
                image through ComfyUI's /view the moment it is made). Files older than keep_hours.
  unreferenced  files in out/designs and out/files that no record in queue/*.json points to (old design-press PNGs, leftovers).
  folders       whole folders listed in config (old tests, the pre-remake rollback copy).
A purged design cannot be approved back into a listing from its thumbnail: it would be re-rendered from its prompt and seed.
"""
import argparse
import json
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
Q = ROOT / "queue"
sys.path.insert(0, str(ROOT / "agents"))
import queuefile                                                    # noqa: E402  (agents/queuefile.py: the 03 lock)

PURGE_DIR = OUT / "purge"
THUMB_PX = 512
KEEP_STATES = {"active", "draft", "inactive", None}                 # an Etsy listing on record in one of these keeps the design whole


def cfg() -> dict:
    return yaml.safe_load((ROOT / "config" / "factory.yaml").read_text())["purge"]


def rj(name):
    return json.loads((Q / name).read_text())


def size(p: Path) -> int:
    if p.is_dir():
        return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    return p.stat().st_size if p.exists() else 0


def out_path(rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else OUT / p


def referenced() -> set[str]:
    """Every file path any queue record names, resolved."""
    refs = set()

    def walk(o):
        if isinstance(o, dict):
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
        elif isinstance(o, str) and "/" in o and "." in o[-6:] and len(o) < 400:
            for base in (OUT, ROOT):
                p = Path(o) if o.startswith("/") else base / o
                if p.exists():
                    refs.add(str(p.resolve()))
    for f in Q.glob("*.json"):
        walk(json.loads(f.read_text()))
    return refs


def protected_variants() -> set[str]:
    return {p.get("variant_id") for p in rj("07-published.json")["published"] if p.get("etsy_state") in KEEP_STATES and p.get("variant_id")}


def variant_files(v: dict) -> list[Path]:
    fs = []
    for k, val in (v.get("files") or {}).items():
        if isinstance(val, str) and "/" in val and Path(val).suffix:
            fs.append(out_path(val))
        elif isinstance(val, list):
            fs += [out_path(x) for x in val if isinstance(x, str) and "/" in x]
    folders = {p.parent for p in fs if p.parent.parent.parent == OUT / "files"}   # out/files/<concept>/<variant>/
    return sorted({p for p in fs if p.exists()} | {f for d in folders if d.exists() for f in d.rglob("*") if f.is_file()})


def plan() -> dict:
    c = cfg()
    keep = protected_variants()
    P = {"made": datetime.now().isoformat(timespec="seconds"), "rejected": [], "comfy": [], "unreferenced": [], "folders": [], "kept_for_etsy": []}
    claimed = set()
    for d in rj("03-designs.json")["designs"]:
        for v in d["variants"]:
            if v.get("status") not in c["statuses"] or v.get("purged_at"):
                continue
            if v["variant_id"] in keep:
                P["kept_for_etsy"].append(v["variant_id"]); continue
            render = out_path(v["file"]) if v.get("file") else None
            files = [f for f in variant_files(v) if not render or f.resolve() != render.resolve()]
            item = {"variant_id": v["variant_id"], "concept_id": d["concept_id"], "status": v["status"],
                    "render": str(render) if render and render.exists() else None, "files": [str(f) for f in files]}
            item["bytes"] = (size(render) if item["render"] else 0) + sum(size(f) for f in files)
            if item["render"] or files:
                P["rejected"].append(item); claimed |= {str(Path(x).resolve()) for x in [item["render"], *item["files"]] if x}
    cut = time.time() - c["comfy_keep_hours"] * 3600
    comfy = Path(os.path.expanduser(c["comfy_outputs"]))
    if comfy.exists():
        P["comfy"] = [{"path": str(f), "bytes": f.stat().st_size} for f in comfy.rglob("*") if f.is_file() and f.stat().st_mtime < cut]
    refs = referenced()
    for top in ("designs", "files"):
        for f in (OUT / top).rglob("*"):
            r = str(f.resolve())
            if f.is_file() and r not in refs and r not in claimed and not f.name.endswith(".thumb.jpg"):
                P["unreferenced"].append({"path": str(f), "bytes": f.stat().st_size})
    for rel in c["folders"]:
        p = OUT / rel
        if p.exists():
            P["folders"].append({"path": str(p), "bytes": size(p), "files": sum(1 for f in p.rglob("*") if f.is_file()) if p.is_dir() else 1})
    return P


def gb(n): return f"{n / 1e9:.2f} GB"


def report(P: dict) -> str:
    L = [f"PURGE DRY RUN {P['made']} (nothing deleted). Approve, then: python3 tools/purge.py --apply <this file's .json twin>", ""]
    tot = 0
    rj_ = sum(i["bytes"] for i in P["rejected"]); tot += rj_
    by = {}
    for i in P["rejected"]: by[i["status"]] = by.get(i["status"], 0) + 1
    L.append(f"REJECTED / SUPERSEDED DESIGNS: {len(P['rejected'])} designs {by}, {gb(rj_)} "
             f"(renders {sum(1 for i in P['rejected'] if i['render'])}, other files {sum(len(i['files']) for i in P['rejected'])}); "
             f"each keeps a {THUMB_PX} px thumbnail on its BENCH card")
    L.append(f"  kept whole because an Etsy listing is on record (active/draft/inactive/unread): {len(P['kept_for_etsy'])} {P['kept_for_etsy']}")
    cm = sum(i["bytes"] for i in P["comfy"]); tot += cm
    L.append(f"COMFYUI OUTPUT COPIES (~/comfy-outputs, older than {cfg()['comfy_keep_hours']} h): {len(P['comfy'])} files, {gb(cm)}")
    un = sum(i["bytes"] for i in P["unreferenced"]); tot += un
    L.append(f"UNREFERENCED FILES in out/designs and out/files: {len(P['unreferenced'])} files, {gb(un)}")
    fo = sum(i["bytes"] for i in P["folders"]); tot += fo
    L.append(f"FOLDERS: {len(P['folders'])}, {gb(fo)}")
    for i in P["folders"]:
        L.append(f"  {i['path']}  {i['files']} files  {gb(i['bytes'])}")
    L += ["", f"TOTAL: {gb(tot)}", "", "== every path =="]
    for i in P["rejected"]:
        L.append(f"[{i['status']}] {i['variant_id']}  {gb(i['bytes'])}")
        for x in [i["render"], *i["files"]]:
            if x: L.append(f"    {x}")
    L.append("[unreferenced]"); L += [f"    {i['path']}" for i in P["unreferenced"]]
    L.append(f"[comfy] {len(P['comfy'])} files under ~/comfy-outputs (by subfolder):")
    sub = {}
    for i in P["comfy"]:
        k = Path(i["path"]).relative_to(Path(os.path.expanduser(cfg()["comfy_outputs"]))).parts[0]
        sub[k] = sub.get(k, [0, 0]); sub[k][0] += 1; sub[k][1] += i["bytes"]
    L += [f"    {k}: {n} files, {gb(b)}" for k, (n, b) in sorted(sub.items())]
    return "\n".join(L) + "\n"


def thumb(src: Path) -> Path:
    t = src.with_name(src.stem + ".thumb.jpg")
    with Image.open(src) as im:
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255)); bg.paste(im, mask=im.getchannel("A"))
        bg.thumbnail((THUMB_PX, THUMB_PX), Image.LANCZOS); bg.save(t, "JPEG", quality=82)
    return t


def apply(jf: Path):
    P = json.loads(jf.read_text())
    now = plan()                                                    # re-check: only what still qualifies
    ok_variants = {i["variant_id"] for i in now["rejected"]}
    ok_paths = {i["path"] for k in ("comfy", "unreferenced", "folders") for i in now[k]}
    PURGE_DIR.mkdir(parents=True, exist_ok=True)
    log = (PURGE_DIR / f"purge-log-{datetime.now():%Y-%m-%d}.jsonl").open("a")
    freed = 0; skipped = 0

    def gone(path: Path, cat: str, vid=None):
        nonlocal freed
        b = size(path)
        shutil.rmtree(path) if path.is_dir() else path.unlink()
        freed += b
        log.write(json.dumps({"when": datetime.now().isoformat(timespec="seconds"), "category": cat, "path": str(path), "bytes": b, "variant_id": vid}) + "\n")

    patches = {}
    for i in P["rejected"]:
        if i["variant_id"] not in ok_variants:
            skipped += 1; continue
        rel = None
        if i["render"] and Path(i["render"]).exists():
            t = thumb(Path(i["render"]))                            # thumbnail FIRST, then the full render goes
            rel = str(t.relative_to(OUT))
        patches[i["variant_id"]] = {"file": rel, "full_render": i["render"], "files_purged": i["files"]}

    def mutate(data):                                               # point each purged card at its thumbnail (03, under its lock)
        for d in data["designs"]:
            for v in d["variants"]:
                p = patches.get(v["variant_id"])
                if p:
                    if p["file"]: v["file"] = p["file"]
                    v["purged_at"] = datetime.now().isoformat(timespec="seconds")
                    v["purged"] = {"full_render": p["full_render"], "files": p["files_purged"], "files_record": v.pop("files", None)}
    queuefile.update_json(Q / "03-designs.json", {"designs": []}, mutate)
    for i in P["rejected"]:
        if i["variant_id"] in patches:
            for x in [i["render"], *i["files"]]:
                if x and Path(x).exists(): gone(Path(x), "rejected", i["variant_id"])
    for k in ("comfy", "unreferenced", "folders"):
        for i in P[k]:
            if i["path"] in ok_paths and Path(i["path"]).exists():
                gone(Path(i["path"]), k)
            else:
                skipped += 1
    for top in ("designs", "files"):                                # empty variant folders left behind
        for dpath in sorted((OUT / top).rglob("*"), key=lambda p: -len(p.parts)):
            if dpath.is_dir() and not any(dpath.iterdir()): dpath.rmdir()
    log.close()
    print(f"purged: {gb(freed)} freed, {len(patches)} design cards now show a thumbnail, {skipped} item(s) skipped (no longer qualified). "
          f"Log: {log.name}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", metavar="PLAN_JSON", help="delete exactly the list in this dry-run file")
    a = ap.parse_args()
    if a.apply:
        apply(Path(a.apply)); return
    P = plan()
    PURGE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    (PURGE_DIR / f"purge-{stamp}.json").write_text(json.dumps(P))
    txt = report(P)
    (PURGE_DIR / f"purge-{stamp}.txt").write_text(txt)
    print(txt.split("\n== every path ==")[0])
    print(f"full list: {PURGE_DIR / f'purge-{stamp}.txt'}")


if __name__ == "__main__":
    main()
