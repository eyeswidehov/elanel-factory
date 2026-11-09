#!/usr/bin/env python3
# patch_herald_live_photos.py rev1 - 2026-11-08 PST
# HERALD rev28 (Hov 2026-11-08: "Yes, add them" for the active listings): `herald.py live-photos [--variant id] [--apply]` puts a design's standard photo set
# (preview card, mock-up deck, on white, on charcoal) on a listing that is ACTIVE. Dry run unless --apply.
#   - photos only: never the title, description, tags, price, section, files or state
#   - only a listing whose design has a recorded deck (files.deck_at), whose every photo on Etsy is HERALD's own, and which has fewer photos than the standard set
#   - before-values go on the 07 record (`before_photos`) before the first upload; ids are re-read from Etsy afterwards, also after a failed upload
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
F = ROOT / "agents" / "herald.py"
MARK = "herald-rev28-2026-11-08.py"
FN = '''def do_live_photos(args: list[str]):
    """rev28: the standard photo set on ACTIVE listings. Photos only; dry run unless --apply."""
    apply = "--apply" in args
    variant = args[args.index("--variant") + 1] if "--variant" in args else None
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    pub_path = QUEUE / "07-published.json"; pub = json.loads(pub_path.read_text())
    cards = {v.get("variant_id"): v.get("files") or {} for d in json.loads((QUEUE / "03-designs.json").read_text()).get("designs", []) for v in d.get("variants", [])}
    statuses = design_statuses(); save = lambda: pub_path.write_text(json.dumps(pub, indent=2))
    n_ok = n_held = n_same = n_fail = 0
    with client() as c:
        for p in pub["published"]:
            lid = p.get("listing_id"); vid = p.get("variant_id")
            if not lid or (variant and vid != variant) or p.get("etsy_state") != "active" or not (cards.get(vid) or {}).get("deck_at"):
                continue
            cur = c.get(f"/listings/{lid}"); cur.raise_for_status(); cur = cur.json()
            if cur.get("state") != "active":
                print(f"  {lid}: state {cur.get('state')}, skipped"); continue
            imgs = c.get(f"/listings/{lid}/images"); imgs.raise_for_status(); imgs = imgs.json().get("results", [])
            why = ([f"design is {statuses.get(vid)}"] if statuses.get(vid) not in APPROVED else []) + \\
                  (["a photo on Etsy is not HERALD's own"] if {i["listing_image_id"] for i in imgs} - {i.get("listing_image_id") for i in p.get("images") or []} else [])
            if why:
                n_held += 1; print(f"  {lid} {vid}\\n    HELD: " + "; ".join(why)); continue
            shots = listing_images(cards[vid], vid)
            if len(imgs) >= len(shots):
                n_same += 1; continue
            print(f"  {lid} {vid}\\n    photos: {len(imgs)} now -> {len(shots)}: {', '.join(a for a, _ in shots)}", flush=True)
            if not apply:
                n_ok += 1; continue
            p["before_photos"] = {"at": datetime.now().isoformat(timespec="seconds"), "images": [{"listing_image_id": i["listing_image_id"], "rank": i["rank"]} for i in imgs]}
            p["live_photos_ok"] = False; save()                                 # the before-values are on disk BEFORE any write
            title = html.unescape(cur.get("title") or "")
            try:
                for rank, (alt, path) in enumerate(shots, start=1):
                    upload_image_at(c, shop_id, lid, path, rank, f"{title[:80]} — {alt}")
                p["live_photos_ok"] = True; p["live_photos_at"] = datetime.now().isoformat(timespec="seconds"); n_ok += 1; print("    updated", flush=True)
            except Exception as ex:
                n_fail += 1; print(f"    FAILED: {type(ex).__name__}: {str(ex)[:200]}", flush=True)
            now_imgs = c.get(f"/listings/{lid}/images"); now_imgs.raise_for_status()
            p["images"] = [{"rank": i["rank"], "listing_image_id": i["listing_image_id"]} for i in now_imgs.json().get("results", [])]; p["card_uploaded"] = True; save()
    print(f"done — {n_ok} active listing(s) {'updated' if apply else 'would be updated (dry run; --apply sends)'}, {n_same} already have them, {n_held} held, {n_fail} failed. Photos only.")


def do_states():'''
src = F.read_text()
if MARK in src:
    print(f"herald.py already patched ({MARK}); skipped"); sys.exit(0)
m = re.search(r"herald-rev27-[0-9-]+\.py\n", src)
if not m: sys.exit("rev marker not found")
EDITS = [
    (m.group(0), MARK + "\n"),
    ("rev27 2026-11-08 PST — mock-up decks", "rev28 2026-11-08 PST — `herald.py live-photos [--variant id] [--apply]`: the standard photo set on ACTIVE listings, photos only (Hov's go). `tools/patch_herald_live_photos.py`.\nrev27 2026-11-08 PST — mock-up decks"),
    ("def do_states():", FN),
    ('''"states": do_states,''', '''"states": do_states, "live-photos": lambda: do_live_photos(sys.argv[2:]),'''),
]
out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"herald.py: anchor found {n} times, expected 1:\\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/herald.py", "b/herald.py")); sys.exit(0)
bak = ROOT / "out" / f"herald.py.bak-{STAMP}-pre-live-photos"
shutil.copy2(F, bak); print(f"backup {bak}")
try:
    F.write_text(out); py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy2(bak, F); sys.exit(f"herald.py FAILED, restored from backup: {e}")
print(f"herald.py: patched ({MARK}); compiles")
