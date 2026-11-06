#!/usr/bin/env python3
# patch_dark_check.py rev1 - 2026-11-06 12:22 PST
# The dark-background check (Hov 2026-11-06: "Yes, add the check"), so a file that would show white on a dark shirt cannot reach Etsy
# unseen. The measuring is in agents/darkcheck.py (new, shared). These edits use it:
#   STUDIO rev11  : every file it makes is measured; the result goes on the card and the files record (`dark_check`); a file over a
#                   limit also gets on-dark.jpg. New commands: `dark-check [--apply] [--all]` measures the designs that already have
#                   files (typeset's too), `dark-ok <variant_id> [--undo]` is Hov's release after looking.
#   HERALD rev18  : publish holds a listing whose design fails the check and is not released. A file never checked is measured there.
#   FOREMAN rev10 : held designs are counted and listed under Needs you.
#   BENCH         : the card says HELD in red with the reason and a link to the picture on dark (index.html only; no restart needed).
# Anchors must occur exactly once; backups to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "agents"
if "studio-rev11-2026-11-06.py" in (A / "studio.py").read_text():
    print("studio.py already has rev11; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = {
    A / "studio.py": [
        ("studio-rev10-2026-11-06.py\n", "studio-rev11-2026-11-06.py\n"),
        ("rev10 2026-11-06 PST — background removal that takes the paper grain",
         "rev11 2026-11-06 PST — the dark-background check (agents/darkcheck.py). Every file made here is measured for light specks and for a\n"
         "  light background left behind; the result goes on the card and the record as `dark_check`. A file over a limit is held from Etsy by\n"
         "  HERALD until Hov has looked at it on dark: `dark-ok <variant_id>` releases it. `dark-check` measures designs that already have files.\n"
         "rev10 2026-11-06 PST — background removal that takes the paper grain"),
        ("from queuefile import DesignsWriter", "import darkcheck                      # agents/darkcheck.py (rev11)\nfrom queuefile import DesignsWriter"),
        (r'''           "size_px": list(rgba.size)}
''', r'''           "size_px": list(rgba.size)}
    out["dark_check"] = darkcheck.check(rgba, dest / "on-dark.jpg")  # rev11
    if not out["dark_check"]["ok"]:
        out["dark_check"]["preview"] = rel(dest / "on-dark.jpg"); log(f"    HELD from Etsy: {out['dark_check']['why']}")
'''),
        ('"press_png", "press_px", "upscale") if k in rec}', '"press_png", "press_px", "upscale", "dark_check") if k in rec}'),
        (r'''def cmd_test(args):
''', r'''def cmd_dark_check(args):
    """rev11: measure the file of every approved design on a dark background, typeset's too (bundles are not measured: their designs
    are). Read-only unless --apply, which records the result on designs that have none; --all re-measures every one and keeps a release."""
    dp = QUEUE / "03-designs.json"; designs = read_json(dp, None) or sys.exit("queue/03-designs.json not found")
    fp = QUEUE / "04-files.json"; files = read_json(fp, {"generated": None, "files": []}); recs = {f["variant_id"]: f for f in files["files"]}
    w = DesignsWriter(dp); n = bad = wrote = 0
    for c in designs["designs"]:
        for v in c.get("variants", []):
            vf = v.get("files") or {}; src = vf.get("transparent_png") or vf.get("print_png")
            if v.get("status") != "approved" or not src or vf.get("bundle") or (args.variant and v["variant_id"] != args.variant):
                continue
            if not (OUT / src).exists():
                print(f"  ??    file missing: {src}"); continue
            old = vf.get("dark_check"); write = args.apply and (args.all or not old)
            dc = old if old and not args.all else darkcheck.check(OUT / src, (OUT / src).parent / "on-dark.jpg" if write else None)
            if not dc["ok"] and write:
                dc["preview"] = rel((OUT / src).parent / "on-dark.jpg")
                dc.update({k: old[k] for k in ("ok_by", "ok_at") if old and k in old})
            n += 1; bad += bool(darkcheck.held({"dark_check": dc}))
            if not dc["ok"]:
                print(f"  {'ok by ' + dc['ok_by'] if dc.get('ok_by') else 'HELD':10} specks {dc['specks']:.2%}  backdrop {dc['backdrop']:.0%}  {v['variant_id']}  {(v.get('text') or v.get('name') or '')[:40]}")
            if write:
                w.patch(c["concept_id"], v["variant_id"], files={**vf, "dark_check": dc}); wrote += 1
                if v["variant_id"] in recs: recs[v["variant_id"]]["dark_check"] = dc
    if wrote:
        w.flush(); write_json(fp, files)
    print(f"done: {n} approved design(s) measured, {bad} held, {wrote} record(s) written" + ("" if args.apply else " (nothing written; --apply records the results)"))


def cmd_dark_ok(args):
    """rev11: Hov has looked at a held design on a dark background and it is right as it is. --undo takes the release back."""
    dp = QUEUE / "03-designs.json"; designs = read_json(dp, None) or sys.exit("queue/03-designs.json not found")
    hit = next(((c, v) for c in designs["designs"] for v in c.get("variants", []) if v.get("variant_id") == args.variant_id), None)
    if not hit: sys.exit(f"{args.variant_id}: no such design")
    c, v = hit; vf = v.get("files") or {}; dc = dict(vf.get("dark_check") or {})
    if not dc: sys.exit("this design has no dark-background check on record: run studio.py dark-check --apply first")
    if dc.get("ok"): sys.exit("this design passed the check; nothing to release")
    if args.undo:
        dc.pop("ok_by", None); dc.pop("ok_at", None)
    else:
        dc["ok_by"] = "hov"; dc["ok_at"] = datetime.now().isoformat(timespec="seconds")
    w = DesignsWriter(dp); w.patch(c["concept_id"], v["variant_id"], files={**vf, "dark_check": dc}); w.flush()
    fp = QUEUE / "04-files.json"; files = read_json(fp, {"generated": None, "files": []})
    for f in files["files"]:
        if f.get("variant_id") == args.variant_id: f["dark_check"] = dc
    write_json(fp, files)
    print(f"{args.variant_id}: " + ("held again" if args.undo else "released; HERALD will draft it at the next publish"))


def cmd_test(args):
'''),
        (r'''    args = ap.parse_args()
    cmd_files(args) if args.cmd == "files" else cmd_test(args)
''', r'''    d = sub.add_parser("dark-check"); d.add_argument("--apply", action="store_true"); d.add_argument("--all", action="store_true"); d.add_argument("--variant", default="")   # rev11
    k = sub.add_parser("dark-ok"); k.add_argument("variant_id"); k.add_argument("--undo", action="store_true")                                                                # rev11
    args = ap.parse_args()
    {"files": cmd_files, "test": cmd_test, "dark-check": cmd_dark_check, "dark-ok": cmd_dark_ok}[args.cmd](args)
'''),
    ],
    A / "herald.py": [
        ("herald-rev17-2026-11-06.py\n", "herald-rev18-2026-11-06.py\n"),
        ("rev17 2026-11-06 PST — zips.",
         "rev18 2026-11-06 PST — the dark-background check (agents/darkcheck.py): publish holds a listing whose design file would show white on a\n"
         "  dark shirt, until Hov releases it (`studio.py dark-ok <variant_id>`) or the file is remade. A file with no check on record is measured here.\n"
         "rev17 2026-11-06 PST — zips."),
        ("import httpx\nfrom PIL import Image\n", "import httpx\nfrom PIL import Image\n\nimport darkcheck                      # agents/darkcheck.py (rev18)\n"),
        (r'''def do_publish(limit: int | None, variant: str | None = None):
''', r'''def dark_reason(files: dict) -> str:
    """rev18: why this design's file is held by the dark-background check, or "". Taken from the card as STUDIO wrote it; a file with no
    check on record (made before STUDIO rev11, or by typeset) is measured here. A bundle is not measured: its designs are."""
    if files.get("bundle") or files.get("dark_check"):
        return darkcheck.held(files)
    src = files.get("transparent_png") or files.get("print_png")
    if not src or not (OUT / src).exists():
        return ""
    return darkcheck.held({"dark_check": darkcheck.check(OUT / src)})


def do_publish(limit: int | None, variant: str | None = None):
'''),
        (r'''        print(f"  {l['variant_id']}\n    HELD: design is {statuses.get(l['variant_id'])}, not approved")
    stale = len(stale_drafts(pub["published"], statuses))
''', r'''        print(f"  {l['variant_id']}\n    HELD: design is {statuses.get(l['variant_id'])}, not approved")
    p03 = QUEUE / "03-designs.json"                           # rev18: the dark-background check, on the card's files as they are now
    cards = {v.get("variant_id"): v.get("files") or {} for d in (json.loads(p03.read_text()).get("designs", []) if p03.exists() else []) for v in d.get("variants", [])}
    dark = {}
    for l in todo:
        why = dark_reason(cards.get(l["variant_id"]) or l["files"])
        if why:
            dark[l["variant_id"]] = why
            print(f"  {l['variant_id']}\n    HELD: {why}. Look at it on dark, then release it (studio.py dark-ok {l['variant_id']}) or remake the file")
    todo = [l for l in todo if l["variant_id"] not in dark]
    stale = len(stale_drafts(pub["published"], statuses))
'''),
        ('''nothing ready to publish, {len(held)} held (approve designs''', '''nothing ready to publish, {len(held)} held, {len(dark)} held by the dark-background check (approve designs'''),
        ('''{len(held) + late} held (design not approved), {failed} failed.''', '''{len(held) + late} held (design not approved), {len(dark)} held (white on dark), {failed} failed.'''),
    ],
    A / "foreman.py": [
        ("foreman-rev9-2026-11-06.py\n", "foreman-rev10-2026-11-06.py\n"),
        ("rev9 2026-11-06 PST — `typeset bundle` runs after",
         "rev10 2026-11-06 PST — approved designs held from Etsy by the dark-background check (agents/darkcheck.py) are counted and listed under Needs you.\n"
         "rev9 2026-11-06 PST — `typeset bundle` runs after"),
        ("from forge import not_listable", "import darkcheck                      # agents/darkcheck.py (rev10)\nfrom forge import not_listable"),
        (r'''        "designs_approved_no_files": sum(1 for v in variants if v.get("status") == "approved" and not v.get("files")),
''', r'''        "designs_approved_no_files": sum(1 for v in variants if v.get("status") == "approved" and not v.get("files")),
        "dark_held": sum(1 for v in variants if v.get("status") == "approved" and darkcheck.held(v.get("files"))),   # rev10
'''),
        (r'''    if after["listings_parked"]:
''', r'''    if after.get("dark_held"):                                                   # rev10
        L.append(f"- **{after['dark_held']} approved design(s) held from Etsy by the dark-background check** (white would show on a dark shirt). BENCH marks them in red; `python3 agents/studio.py dark-check` lists them. Look at each on dark, then `studio.py dark-ok <variant_id>` or remake the file")
    if after["listings_parked"]:
'''),
        ("PDT by FOREMAN rev9_", "PDT by FOREMAN rev10_"),
    ],
    ROOT / "bench" / "index.html": [
        (r'''${v.files.png_only ? `<div style="color:var(--quiet);margin-top:2px">${esc(v.files.svg_note)}</div>` : ''}''',
         r'''${v.files.png_only ? `<div style="color:var(--quiet);margin-top:2px">${esc(v.files.svg_note)}</div>` : ''}${v.files.dark_check && !v.files.dark_check.ok ? (v.files.dark_check.ok_by ? `<div style="color:var(--quiet);margin-top:2px">dark-background check: released by ${esc(v.files.dark_check.ok_by)}</div>` : `<div style="color:var(--red);margin-top:2px">HELD from Etsy: ${esc(v.files.dark_check.why)}${v.files.dark_check.preview ? ` · <a style="color:var(--red)" href="/files/${esc(v.files.dark_check.preview)}" target="_blank">see it on dark</a>` : ''}</div>`) : ''}'''),
    ],
}


def apply(path, edits):
    src = path.read_text(); out = src
    for old, new in edits:
        n = out.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times, expected 1:\n{old[:200]}")
        out = out.replace(old, new)
    return src, out


plans = [(p, *apply(p, edits)) for p, edits in EDITS.items()]
if DRY:
    for p, src, out in plans:
        sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), f"a/{p.name}", f"b/{p.name}"))
    sys.exit(0)
ts = time.strftime("%Y-%m-%d-%H%M%S")
backups = []
for p, src, out in plans:
    bak = ROOT / "out" / f"{p.name}.bak-{ts}-pre-dark-check"
    shutil.copy2(p, bak); backups.append((p, bak)); print(f"backup {bak}")
try:
    for p, src, out in plans:
        p.write_text(out)
        if p.suffix == ".py": py_compile.compile(str(p), doraise=True)
except Exception as e:
    for p, bak in backups:
        shutil.copy2(bak, p)
    sys.exit(f"FAILED, restored from backups: {e}")
print("studio rev11, herald rev18, foreman rev10 and bench/index.html applied; all compile")
