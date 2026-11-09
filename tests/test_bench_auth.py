#!/usr/bin/env python3
# test_bench_auth-rev1-2026-11-09.py
# Created 2026-11-09 PST. BENCH's login, on a spare port with a throwaway password; the running BENCH and the real password file are not touched. Run: .venv/bin/python tests/test_bench_auth.py
import json, os, secrets, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
d = Path(tempfile.mkdtemp()); af = d / "auth"; os.environ["BENCH_AUTH_FILE"] = str(af)
from bench import auth
PW = secrets.token_urlsafe(16); U = "http://127.0.0.1:8099"; ok = []
def check(n, c, x=""): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"   {x}" if x else ""), flush=True)
def start():
    p = subprocess.Popen([str(ROOT / ".venv/bin/uvicorn"), "bench.app:app", "--host", "127.0.0.1", "--port", "8099", "--log-level", "warning"], cwd=ROOT, env=os.environ)
    for _ in range(60):
        try: httpx.get(U + "/api/health", timeout=1); return p
        except Exception: time.sleep(0.5)
    sys.exit("BENCH did not start")
p = start()
try:
    r = httpx.get(U + "/"); check("no password file: BENCH refuses", r.status_code == 503, r.text.strip()[:60])
    af.write_text(json.dumps(auth.make_record("hov", PW))); A = ("hov", PW)
    check("the health check stays open and says only ok", httpx.get(U + "/api/health").json() == {"ok": True})
    r = httpx.get(U + "/"); check("no login: asked for one", r.status_code == 401 and "Basic" in r.headers.get("www-authenticate", ""))
    check("wrong password: refused", httpx.get(U + "/", auth=("hov", "wrong")).status_code == 401)
    check("wrong username: refused", httpx.get(U + "/", auth=("x", PW)).status_code == 401)
    check("right login: the page opens", httpx.get(U + "/", auth=A).status_code == 200)
    check("right login: data opens", httpx.get(U + "/api/report", auth=A).status_code == 200)
    jpg = next((ROOT / "out/files").glob("*/*/card.jpg")); rel = jpg.relative_to(ROOT / "out/files")
    check("a sale file's folder needs the login", httpx.get(f"{U}/files/files/{rel}").status_code == 401); check("and opens with it", httpx.get(f"{U}/files/files/{rel}", auth=A).status_code == 200)
    codes = [httpx.get(U + "/", auth=("hov", f"no{i}")).status_code for i in range(10)]; check("repeated wrong passwords lock out", codes[-1] in (401, 429) and httpx.get(U + "/", auth=A).status_code == 429, str(codes[-3:]))
finally:
    p.terminate(); p.wait()
print(f"{sum(ok)} of {len(ok)} passed"); sys.exit(0 if all(ok) else 1)
