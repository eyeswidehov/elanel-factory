#!/usr/bin/env python3
# test_env_token-rev1-2026-11-10.py
# Created 2026-11-10 (pipeline audit Medium 5). HERALD rev32 writes .env whole (never half), 0600, under a lock; a refresh after someone else's
# refresh reuses theirs; a 401 refreshes once and repeats the request. A scratch .env with FAKE values and stubbed Etsy; the real .env is not read.
# Run: .venv/bin/python tests/test_env_token.py
import os, stat, sys, tempfile, threading, time
from pathlib import Path
import httpx
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import herald
d = Path(tempfile.mkdtemp()); herald.ENV = d / ".env"; herald.ENV_LOCK = d / ".env.lock"
herald.ENV.write_text("ETSY_KEYSTRING=fakekey\nETSY_SHARED_SECRET=fakesecret\nETSY_ACCESS_TOKEN=1.old\nETSY_REFRESH_TOKEN=r0\nETSY_TOKEN_EXPIRES=0\nOTHER=keep\n")
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
calls = []
class R:
    status_code = 200
    def __init__(s, n): s.n = n
    def json(s): return {"access_token": f"1.new{s.n}", "refresh_token": f"r{s.n}", "expires_in": 3600}
def fake_post(url, data=None, timeout=None):
    calls.append(data["refresh_token"]); time.sleep(0.2); return R(len(calls))
herald.httpx.post = fake_post
# two programs refreshing at once: one refresh, both get the same new token
got = []
ts = [threading.Thread(target=lambda: got.append(herald.access_token(herald.env_read()))) for _ in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
check("two at once: Etsy asked once", calls == ["r0"])
check("two at once: both use the new token", got == ["1.new1", "1.new1"])
e = herald.env_read()
check(".env keeps the other keys", e.get("OTHER") == "keep" and e.get("ETSY_SHARED_SECRET") == "fakesecret" and e["ETSY_REFRESH_TOKEN"] == "r1")
check(".env is 0600", stat.S_IMODE(os.stat(herald.ENV).st_mode) == 0o600)
check("no temp file left", not list(d.glob(".env.*.tmp")))
herald.env_set(ETSY_SHOP_ID="123"); check("env_set adds a key, keeps the rest", herald.env_read().get("ETSY_SHOP_ID") == "123" and herald.env_read().get("OTHER") == "keep")
# a 401 mid-run: refresh once, the request is repeated with the new token
seen = []
def handler(req):
    seen.append(req.headers["Authorization"])
    return httpx.Response(401 if len(seen) == 1 else 200, json={"ok": True})
c = herald.EtsyClient(herald.env_read(), base_url="https://example.invalid", transport=httpx.MockTransport(handler))
r = c.get("/x")
check("401: repeated once and answered", r.status_code == 200 and len(seen) == 2 and seen[0] != seen[1] and seen[1] == "Bearer 1.new2")
seen.clear(); r = c.post("/y", data={"a": "b"}); check("a form POST after a 401 is repeated too", r.status_code == 200 and len(seen) == 2)
print("ALL PASS" if all(ok) else "FAILED"); sys.exit(0 if all(ok) else 1)
