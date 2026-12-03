#!/usr/bin/env python3
"""
patch_bench_sides-rev1-2026-12-02.py  (2026-12-02 PST)
Hov 2026-12-01: "we are currently workin on two systems it seems. first we have BENCH and then we have the second BENCH for ewhaus by way of
DROPS"; "yes split bench into the two sides". BENCH v2.28: "/" is a front door with two sides (bench/home.html, written beside this tool);
the Approve page moves to /approve; every factory page's menu says EwDsgnCo and no longer lists Drops, with one link across to ewhaus; the
Drops page's menu lists only Drops, with one link across to the factory. No page, route or record is removed; nothing in the data changes.
Anchor-checked, idempotent, backups in out/patches/sides-<stamp>/, py_compile, restore on failure.
"""
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"sides-{datetime.now():%Y-%m-%d-%H%M}"

CSS_OLD = "header a.on{color:var(--ink);background:var(--panel)}"
CSS_NEW = CSS_OLD + " header a.home{color:var(--ink);font-weight:700;letter-spacing:.08em;padding-left:0} header b.side{color:var(--quiet);font-weight:600} header a.other{border:1px solid var(--line)}"
HEAD_OLD = '<header><b>BENCH</b><a href="/">Approve</a>'
HEAD_NEW = '<header><a class="home" href="/" title="Both sides of BENCH">BENCH</a><b class="side">EwDsgnCo</b><a href="/approve">Approve</a>'
TAIL_OLD = '<a href="/drops">Drops</a></header>'
TAIL_NEW = '<a class="other" href="/drops" title="The ewhaus side">ewhaus &rarr;</a></header>'


def factory_page(extra=()):
    return ("header a.home{", [(CSS_OLD, CSS_NEW), (HEAD_OLD, HEAD_NEW), (TAIL_OLD, TAIL_NEW), *extra])


EDITS = {
    "bench/app.py": ('"home.html"', [
        ('bench/app.py — BENCH v2.27 (', 'bench/app.py — BENCH v2.28 (2026-12-02: two sides, "/" is the front door bench/home.html and Approve is /approve; Hov: "yes split bench into the two sides"). v2.27 ('),
        ('@app.get("/")\ndef approve_page():\n    return FileResponse(HERE / "index.html", headers=NO_CACHE)\n',
         '@app.get("/")\ndef home_page():                                    # v2.28: the front door, one card for each brand\n'
         '    return FileResponse(HERE / "home.html", headers=NO_CACHE)\n\n\n'
         '@app.get("/approve")\ndef approve_page():\n    return FileResponse(HERE / "index.html", headers=NO_CACHE)\n'),
    ]),
    "bench/index.html": ("header a.home{", [
        ("  header a.on{color:var(--ink);background:var(--panel)}\n",
         "  header a.on{color:var(--ink);background:var(--panel)}\n"
         "  header a.home{color:var(--ink);font-weight:700;font-size:18px;letter-spacing:.08em;padding-left:0} header b.side{color:var(--quiet);font-weight:600;font-size:15px;letter-spacing:0} header a.other{border:1px solid var(--line)}\n"),
        ('  <b>BENCH</b>\n  <a href="/" id="nav-approve">Approve</a>\n',
         '  <a class="home" href="/" title="Both sides of BENCH">BENCH</a>\n  <b class="side">EwDsgnCo</b>\n  <a href="/approve" id="nav-approve">Approve</a>\n'),
        ('  <a href="/drops">Drops</a>\n', '  <a class="other" href="/drops" title="The ewhaus side">ewhaus &rarr;</a>\n'),
    ]),
    "bench/desk.html": factory_page(),
    "bench/fonts.html": factory_page(),
    "bench/hub.html": factory_page(),
    "bench/pictures.html": factory_page(),
    "bench/shirts.html": factory_page(),
    "bench/spots.html": factory_page(),
    "bench/drops.html": ("header a.home{", [
        ("  header a.on{color:#000;background:var(--peach)}\n",
         "  header a.on{color:#000;background:var(--peach)}\n"
         "  header a.home{color:var(--ink);font-weight:700;letter-spacing:.08em;padding-left:0} header a.other{border:1px solid var(--line)}\n"),
        ('<header><b>BENCH <span class="wm">ew<i>haus</i></span></b><a href="/">Approve</a><a href="/designs">Designs</a><a href="/floor">Floor</a><a href="/desk">Desk</a><a href="/spots">Spots</a><a href="/fonts">Fonts</a><a href="/pictures">Pictures</a><a href="/shirts">Shirts</a><a href="/videos">Videos</a><a href="/social">Social</a><a href="/outlets">Outlets</a><a href="/run">Run</a><a href="/control">Control</a><a href="/drops" class="on">Drops</a></header>',
         '<header><a class="home" href="/" title="Both sides of BENCH">BENCH</a><b><span class="wm">ew<i>haus</i></span></b><a href="/drops" class="on">Drops</a><a class="other" href="/approve" title="The EwDsgnCo side">EwDsgnCo factory &rarr;</a></header>'),
    ]),
}


def main():
    if not (ROOT / "bench" / "home.html").exists():
        sys.exit("bench/home.html is missing: nothing changed")
    plan = {}
    for rel, (marker, edits) in EDITS.items():
        p = ROOT / rel; s = p.read_text()
        if marker in s:
            print(f"  already done: {rel}"); continue
        for old, new in edits:
            if s.count(old) != 1:
                sys.exit(f"anchor found {s.count(old)} times in {rel} (wanted 1), nothing changed:\n  {old[:90]!r}")
            s = s.replace(old, new)
        plan[p] = s
    if not plan:
        print("nothing to do"); return
    BK.mkdir(parents=True, exist_ok=True)
    for p in plan:
        shutil.copy2(p, BK / p.name)
    try:
        for p, s in plan.items():
            p.write_text(s)
            if p.suffix == ".py":
                py_compile.compile(str(p), doraise=True)
    except Exception as e:
        for p in plan:
            shutil.copy2(BK / p.name, p)
        sys.exit(f"failed, every file restored from {BK}: {e}")
    print(f"patched {len(plan)} files; backups in {BK}")


if __name__ == "__main__":
    main()
