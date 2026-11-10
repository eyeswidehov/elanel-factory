#!/usr/bin/env python3
# leadtest-rev1-2026-11-09.py
# Created 2026-11-09 19:40 PST (Hov: "Yes, set it up", the mock-up-first test on single designs).
# A photo-1 test: on the TEST half of a matched set of active single designs, photo 1 becomes a mock-up whose digital cue
# (DIGITAL DOWNLOAD + formats) sits inside Etsy's thumbnail safe zone (central 1500 px of 2000, MOCKUP's SAFE 0.75), so every
# crop still says it's a file, not a shirt (Etsy listing image policy: the first photo must not mislead about what is sold).
# The CONTROL half keeps the preview card first. Nothing else on a listing changes.
#   build   [--all]         lead photos for the picked listings -> out/leadtest/ (+ crops sheet). Local only.
#   baseline                views + favorites for both halves from Etsy (getListingsByShop, own shop, 1 call) -> out/leadtest/readings.jsonl
#   apply   [--apply]       TEST listings: rank 1 = lead photo, rank 2 = the preview card (overwrite=true; rank 2 was the same folded-tee
#                           mock-up the lead is made from). Dry run unless --apply. Before-values on 07 (`before_leadtest`).
#   read                    another reading (run weekly); prints test vs control
#   revert  [--apply]       puts the card back at 1 and the folded mock-up back at 2
import argparse, json, sys, time, random
from datetime import datetime
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import mockup as M, mockdeck as D
Q, OUT = ROOT / "queue", ROOT / "out"; LT = OUT / "leadtest"; PLAN = LT / "plan.json"
W = M.CARD_PX; S0, S1 = int(W * (1 - M.SAFE) / 2), int(W * (1 + M.SAFE) / 2)     # 250, 1750
CUE_H = 210; CUE_Y = S0 + 20                                                       # the cue panel sits at the TOP of the safe zone, over the collar
# (the folded-tee photo ends just under the print, so a bottom panel covered the design's last line: seen on Retro Claus 2026-11-09)
GAP = 30                                                                           # clear space wanted between the panel and the design
LAST = {}

def designs():
    C = {}
    for d in json.loads((Q / "03-designs.json").read_text())["designs"]:
        for v in d.get("variants", []): C[v["variant_id"]] = (d, v)
    return C

def pub():
    return [p for p in json.loads((Q / "07-published.json").read_text())["published"] if p.get("listing_id") and p.get("variant_id")]

def candidates():
    """Active single Christmas typeset designs whose deck starts with the folded tee: one niche, one product type, one age."""
    C = designs(); out = []
    for p in pub():
        d, v = C.get(p["variant_id"], (None, None))
        if not v or p.get("etsy_state") != "active" or d.get("niche") != "christmas" or v.get("made_by") != "typeset": continue
        f = v.get("files") or {}
        if f.get("bundle") or f.get("dark_png") or not f.get("mockups") or not f.get("card"): continue
        if "tee-folded" not in Path(f["mockups"][0]).name: continue
        out.append((p, d, v))
    return out

def lead_frame(im: Image.Image, cx: float, art_bottom: float) -> Image.Image:
    x0 = int(min(max(0, cx - W / 2), im.width - W)); y0 = max(0, im.height - W)
    LAST['y0'] = y0
    return im.crop((x0, y0, x0 + W, y0 + W))

def cue(canvas: Image.Image, files: dict):
    """A compact light panel inside the safe zone: DIGITAL DOWNLOAD (solid) + formats, then one fine-print line."""
    f = M.facts(files); d = ImageDraw.Draw(canvas, "RGBA"); fill = (236, 231, 222)
    d.rounded_rectangle([S0, CUE_Y, S1, CUE_Y + CUE_H], radius=34, fill=fill + (238,))
    fnt = M.font(M.LOOKS[M.DEFAULT_LOOK]["font"], 58, M.LOOKS[M.DEFAULT_LOOK]["weight"])
    labels = ["DIGITAL DOWNLOAD"] + f["formats"] + (["+ CUT FILES"] if f["cut"] else [])
    pw = lambda fn: sum(d.textlength(t, font=fn) + 68 for t in labels) + 22 * (len(labels) - 1)
    if pw(fnt) > (S1 - S0) - 60: fnt = M.font(M.LOOKS[M.DEFAULT_LOOK]["font"], 48, M.LOOKS[M.DEFAULT_LOOK]["weight"])
    x = (W - pw(fnt)) // 2; py = CUE_Y + 28
    for i, t in enumerate(labels):
        x = M.pill(d, (x, py), t, fnt, M.INK if i == 0 else None, M.INK, text_fill=(fill if i == 0 else M.INK)) + 22
    tiny = M.font("zillaslab/ZillaSlab-Medium.ttf", 36)
    line = "Shown on a tee  ·  files only, nothing shipped"
    d.text(((W - d.textlength(line, font=tiny)) // 2, py + fnt.size + 32 + 22), line, font=tiny, fill=(110, 98, 86))

def build_lead(v: dict, dest: Path) -> Path:
    files = v["files"]; first = Path(files["mockups"][0]).stem                      # mock-01-tee-folded-<Color>
    slug = first.split("tee-folded-", 1)[1]
    name = next(n for n in D.colors()["tee"] if n.replace("/", "-").replace(" ", "-").replace("'", "") == slug)
    rgb = D.colors()["tee"][name]; s = D.scenes()["scenes"]["tee-folded"]
    old_h, old_f, old_p = D.H_IMG, D.photo_frame, D.paste_art
    def rec_paste(b, a, cx, cy, *r, **k):
        LAST['art_top'] = cy - max(a.width, a.height) / 2 * 0 - a.height / 2 - a.width * 0.07   # 7.5 deg tilt lifts one corner by about w*sin/2
        return old_p(b, a, cx, cy, *r, **k)
    D.H_IMG, D.photo_frame, D.paste_art = W, lead_frame, rec_paste
    try:
        frame = D.draw_folded(s, name, D.art_for(files, rgb))
    finally:
        D.H_IMG, D.photo_frame, D.paste_art = old_h, old_f, old_p
    top = LAST['art_top'] - LAST['y0']; clear = top - (CUE_Y + CUE_H)
    if clear < GAP: print(f"     WARNING: design starts {clear:.0f} px under the panel (want {GAP})", flush=True)
    canvas = frame.convert("RGB"); cue(canvas, files)
    dest.parent.mkdir(parents=True, exist_ok=True); canvas.save(dest, quality=92)
    return dest

def cmd_build(a):
    plan = json.loads(PLAN.read_text()) if PLAN.exists() and not a.all else None
    C = designs(); todo = []
    if plan:
        todo = [(x["listing_id"], C[x["variant_id"]][1]) for x in plan["test"] + plan["control"]]
    else:
        todo = [(p["listing_id"], v) for p, d, v in candidates()]
    paths = []
    for lid, v in todo:
        p = build_lead(v, LT / "leads" / f"{lid}-lead.jpg"); paths.append((lid, v, p))
        print(f"  {lid}  {v.get('text')}  -> {p.relative_to(ROOT)}", flush=True)
    th = 520; rows = []
    for lid, v, p in paths:
        im = Image.open(p); card = Image.open(OUT / v["files"]["card"])
        pr = im.crop((int(W * 0.125), 0, int(W * 0.875), W))                 # portrait 3:4, centered
        ls = im.crop((0, int(W * 0.125), W, int(W * 0.875)))                 # landscape 4:3, centered
        tiles = [card, im, pr, ls]; row = Image.new("RGB", (th * 4 + 40, th + 8), "white"); x = 4
        for t in tiles:
            t = t.copy(); t.thumbnail((th, th)); row.paste(t, (x, 4 + (th - t.height) // 2)); x += th + 12
        rows.append(row)
    sheet = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)), "white"); y = 0
    for r in rows: sheet.paste(r, (0, y)); y += r.height
    sheet.save(LT / "leads-sheet.jpg", quality=85); print(f"{len(paths)} lead photo(s); sheet (card | lead | portrait crop | landscape crop) -> {LT / 'leads-sheet.jpg'}")

def read_stats(ids):
    import herald, etsyreads
    etsyreads.require("own_shop_stats", "leadtest")                       # 2026-11-09: config etsy_reads.own_shop_stats
    shop = herald.env_read().get("ETSY_SHOP_ID") or sys.exit("run whoami first"); got = {}
    with herald.client() as c:
        off = 0
        while True:
            r = c.get(f"/shops/{shop}/listings", params={"state": "active", "limit": 100, "offset": off}); r.raise_for_status(); res = r.json().get("results", [])
            for l in res:
                if l["listing_id"] in ids: got[l["listing_id"]] = {"views": l.get("views", 0), "favorites": l.get("num_favorers", 0)}
            if len(res) < 100: break
            off += 100
    return got

def cmd_pick(a):
    """Split the candidates into matched halves: sorted by views then favorites, consecutive pairs, a coin per pair (seeded, recorded)."""
    cand = candidates(); ids = {p["listing_id"] for p, _, _ in cand}; st = read_stats(ids)
    rows = sorted(cand, key=lambda t: (-st.get(t[0]["listing_id"], {}).get("views", 0), -st.get(t[0]["listing_id"], {}).get("favorites", 0), t[0]["listing_id"]))
    rows = rows[: a.n - a.n % 2]; rng = random.Random(a.seed); test, ctrl = [], []
    for i in range(0, len(rows), 2):
        pr = rows[i:i + 2]; rng.shuffle(pr)
        for (p, d, v), grp in zip(pr, (test, ctrl)):
            grp.append({"listing_id": p["listing_id"], "variant_id": v["variant_id"], "text": v.get("text"), "palette": (v.get("typeset") or {}).get("palette"), **st.get(p["listing_id"], {})})
    LT.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps({"made": datetime.now().isoformat(timespec="minutes"), "seed": a.seed, "n": len(rows), "test": test, "control": ctrl}, indent=1))
    for name, g in (("TEST", test), ("CONTROL", ctrl)):
        print(f"{name}: {sum(x.get('views', 0) for x in g)} views, {sum(x.get('favorites', 0) for x in g)} favorites")
        for x in g: print(f"   {x['listing_id']}  {x.get('views', 0):>3} v {x.get('favorites', 0)} f  {x['text']}  ({x['palette']})")
    print(f"plan -> {PLAN}")

def reading(tag):
    plan = json.loads(PLAN.read_text()); ids = {x["listing_id"] for x in plan["test"] + plan["control"]}; st = read_stats(ids)
    rec = {"at": datetime.now().isoformat(timespec="minutes"), "tag": tag, "stats": {str(k): v for k, v in st.items()}}
    with open(LT / "readings.jsonl", "a") as fh: fh.write(json.dumps(rec) + "\n")
    lines = (LT / "readings.jsonl").read_text().splitlines(); base = json.loads(next(l for l in lines if json.loads(l)["tag"] == "baseline")) if any(json.loads(l)["tag"] == "baseline" for l in lines) else rec
    for name in ("test", "control"):
        g = [str(x["listing_id"]) for x in plan[name]]
        dv = sum(st.get(int(i), {}).get("views", 0) - base["stats"].get(i, {}).get("views", 0) for i in g)
        df = sum(st.get(int(i), {}).get("favorites", 0) - base["stats"].get(i, {}).get("favorites", 0) for i in g)
        print(f"{name:8s} since baseline: +{dv} views, +{df} favorites  ({len(g)} listings)")
    missing = ids - set(st)
    if missing: print(f"not active now (left out): {sorted(missing)}")

def swap(a, revert=False):
    import herald, queuefile
    plan = json.loads(PLAN.read_text()); C = designs(); shop = herald.env_read().get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    if a.apply: queuefile.hold_records(Q, "leadtest " + ("revert" if revert else "apply"))
    pub_p = Q / "07-published.json"; P = json.loads(pub_p.read_text()); R = {p["listing_id"]: p for p in P["published"] if p.get("listing_id")}
    with herald.client() as c:
        for x in plan["test"][: a.limit or None]:
            lid = x["listing_id"]; v = C[x["variant_id"]][1]; f = v["files"]; p = R[lid]
            imgs = c.get(f"/listings/{lid}/images"); imgs.raise_for_status(); imgs = sorted(imgs.json()["results"], key=lambda i: i["rank"])
            lst = c.get(f"/listings/{lid}"); lst.raise_for_status(); state = lst.json().get("state")
            why = []
            if state != "active": why.append(f"state {state}")
            if {i["listing_image_id"] for i in imgs} - {i.get("listing_image_id") for i in p.get("images") or []}: why.append("a photo on Etsy is not HERALD's own")
            done = bool(p.get("leadtest_ok"))
            if (done and not revert) or (revert and not p.get("before_leadtest")): print(f"  {lid}  nothing to do"); continue
            if why: print(f"  {lid}  HELD: {'; '.join(why)}"); continue
            alt = {i["rank"]: i.get("alt_text") or "" for i in imgs}
            if revert:
                shots = [(1, OUT / f["card"], alt.get(1) or ""), (2, OUT / f["mockups"][0], (alt.get(2) or "").replace("lead mock-up", "mock-up"))]
            else:
                lead = LT / "leads" / f"{lid}-lead.jpg"
                if not lead.exists(): sys.exit(f"{lead} missing: run build first")
                title = lst.json().get("title", "")[:80]
                shots = [(1, lead, f"{title} — lead mock-up, folded tee, digital download"), (2, OUT / f["card"], alt.get(1) or f"{title} — preview card")]
            print(f"  {lid}  {x['text']}: " + ", ".join(f"rank {r} <- {pth.name}" for r, pth, _ in shots))
            if not a.apply: continue
            if not revert:
                p["before_leadtest"] = {"at": datetime.now().isoformat(timespec="seconds"), "images": [{"listing_image_id": i["listing_image_id"], "rank": i["rank"], "alt_text": i.get("alt_text")} for i in imgs]}
                queuefile.save_records(pub_p, P)
            for r, pth, al in shots:
                herald.upload_image_at(c, shop, lid, pth, r, al); time.sleep(0.2)
            now = c.get(f"/listings/{lid}/images"); now.raise_for_status(); now = sorted(now.json()["results"], key=lambda i: i["rank"])
            l2 = c.get(f"/listings/{lid}"); l2.raise_for_status(); bad = []
            if len(now) != len(imgs): bad.append(f"{len(imgs)} photos before, {len(now)} after")
            if l2.json().get("state") != "active": bad.append(f"state {l2.json().get('state')}")
            for k in ("title", "description", "tags", "price"):
                if json.dumps(l2.json().get(k), sort_keys=True) != json.dumps(lst.json().get(k), sort_keys=True): bad.append(f"{k} changed")
            p["images"] = [{"rank": i["rank"], "listing_image_id": i["listing_image_id"]} for i in now]
            if revert: p.pop("leadtest_ok", None); p["leadtest_reverted"] = datetime.now().isoformat(timespec="seconds")
            else: p["leadtest_ok"] = not bad; p["leadtest_at"] = datetime.now().isoformat(timespec="seconds")
            queuefile.save_records(pub_p, P)
            print(f"     read back: {len(now)} photos, {'ok' if not bad else 'PROBLEM: ' + '; '.join(bad)}")
    if not a.apply: print("Dry run: nothing sent; --apply sends. Two photos per TEST listing; CONTROL untouched.")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest="cmd", required=True)
    k = s.add_parser("pick"); k.add_argument("--n", type=int, default=10); k.add_argument("--seed", type=int, default=20261109)
    b = s.add_parser("build"); b.add_argument("--all", action="store_true")
    s.add_parser("baseline"); s.add_parser("read")
    for n in ("apply", "revert"):
        x = s.add_parser(n); x.add_argument("--apply", action="store_true")
        x.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    {"pick": cmd_pick, "build": cmd_build, "baseline": lambda a: reading("baseline"), "read": lambda a: reading("read"),
     "apply": lambda a: swap(a), "revert": lambda a: swap(a, True)}[a.cmd](a)
