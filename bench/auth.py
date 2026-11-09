#!/usr/bin/env python3
# auth-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Yes, add it"; pipeline audit High 1). A login for BENCH: the browser's own username and password box (HTTP Basic), checked against a salted scrypt hash.
# The hash is in ~/.config/elanel-factory/bench-auth, made by tools/bench_password.py, which Hov runs himself. Without that file BENCH refuses everything. BENCH_AUTH_FILE overrides the path for tests.
# Basic auth over plain HTTP suits a home network only: anyone able to read the Wi-Fi traffic could read the password. Before BENCH is reachable from outside, it needs HTTPS.
import base64, hashlib, hmac, json, os, time
from pathlib import Path
from fastapi.responses import PlainTextResponse
AUTH = Path(os.environ.get("BENCH_AUTH_FILE", Path.home() / ".config" / "elanel-factory" / "bench-auth"))
PUBLIC = {"/api/health"}
MAX_FAILS, LOCK_S = 10, 300
N, R, P = 2 ** 14, 8, 1
_good, _good_mtime, _fails = set(), None, {}


def make_record(user: str, password: str) -> dict:
    salt = os.urandom(16)
    return {"user": user, "salt": salt.hex(), "hash": hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P).hex(), "n": N, "r": R, "p": P}


def _verify(user: str, password: str, rec: dict) -> bool:
    h = hashlib.scrypt(password.encode(), salt=bytes.fromhex(rec["salt"]), n=rec["n"], r=rec["r"], p=rec["p"]).hex()
    return hmac.compare_digest(user, rec["user"]) & hmac.compare_digest(h, rec["hash"])


def check(path: str, header: str | None, client: str):
    """None when the request may go on, otherwise the response to send."""
    global _good, _good_mtime
    if path in PUBLIC:
        return None
    if not AUTH.exists():
        return PlainTextResponse("BENCH has no password yet. On the box run: .venv/bin/python tools/bench_password.py\n", status_code=503)
    mtime = AUTH.stat().st_mtime
    if mtime != _good_mtime:
        _good, _good_mtime = set(), mtime                                     # a new password logs everyone out
    n, until = _fails.get(client, (0, 0))
    if until > time.time():
        return PlainTextResponse("Too many wrong passwords. Try again in a few minutes.\n", status_code=429)
    digest = hashlib.sha256((header or "").encode()).hexdigest()
    if digest in _good:
        return None
    ok = False
    if header and header.lower().startswith("basic "):
        try:
            user, _, password = base64.b64decode(header[6:]).decode().partition(":")
            ok = _verify(user, password, json.loads(AUTH.read_text()))
        except Exception:
            ok = False
    if ok:
        _good.add(digest); _fails.pop(client, None); return None
    if header:                                                                # the browser's first request carries no password; that is not a wrong guess
        n += 1; _fails[client] = (0, time.time() + LOCK_S) if n >= MAX_FAILS else (n, 0)
    return PlainTextResponse("Log in to BENCH.\n", status_code=401, headers={"WWW-Authenticate": 'Basic realm="BENCH", charset="UTF-8"'})
