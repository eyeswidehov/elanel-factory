#!/usr/bin/env python3
# patch_bench_hub-rev1-2026-11-12.py: BENCH v2.19 attaches bench/hub.py (Videos, Social, Outlets, Run) and adds the four links to every page's menu.
# Anchor-checked, idempotent; the caller backs the files up first; app.py must compile.
import py_compile, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent if Path(__file__).resolve().parent.name == "tools" else Path("/home/ewhov/elanel-factory")
app = ROOT / "bench" / "app.py"; s = app.read_text()
if "hub.attach(app)" not in s:
    a = '@app.get("/api/health")\n'
    if s.count(a) != 1: sys.exit("app.py: anchor not found once, nothing written")
    s = s.replace(a, '# ---------------------------------------------------------------- Videos, Social, Outlets, Run (v2.19, 2026-11-12: bench/hub.py)\nfrom bench import hub\nhub.attach(app)\n\n\n' + a)
    a = "bench/app.py — BENCH v2.18 ("
    if s.count(a) != 1: sys.exit("app.py: version anchor not found once, nothing written")
    s = s.replace(a, 'bench/app.py — BENCH v2.19 (2026-11-12: /videos, /social, /outlets, /run in bench/hub.py: REEL, SOCIAL, OUTLETS and JOBS; Hov: "let\'s build the video, the social, and add the other marketplaces"). v2.18 (')
    app.write_text(s); py_compile.compile(str(app), doraise=True); print("app.py patched")
links = '<a href="/videos">Videos</a><a href="/social">Social</a><a href="/outlets">Outlets</a><a href="/run">Run</a>'
for name in ("desk", "spots", "fonts", "pictures", "shirts"):
    p = ROOT / "bench" / f"{name}.html"; t = p.read_text()
    if 'href="/videos"' in t: continue
    if t.count("</header>") != 1: sys.exit(f"{name}.html: header not found once")
    p.write_text(t.replace("</header>", links + "</header>")); print(name + ".html menu")
