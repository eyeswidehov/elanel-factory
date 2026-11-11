#!/usr/bin/env python3
"""
google_auth-rev1-2026-11-10.py
Elanel Agent Factory — Google sign-in for the assistants (OFFICE now, AIDE later). Hov 2026-11-10: "Yes, start step 1".
OAuth 2.0 for Desktop Apps, from Google's own page (developers.google.com/identity/protocols/oauth2/native-app, read 2026-11-10):
authorization at https://accounts.google.com/o/oauth2/v2/auth with a loopback redirect http://127.0.0.1:<port>, PKCE (S256), code exchange
and refresh at https://oauth2.googleapis.com/token. No Google library: plain httpx, like HERALD's Etsy sign-in.

Files (Hov makes the client file; Claude never opens the client secret or a token, only checks they exist and their mode):
  ~/.config/elanel-factory/google-client.json     the "Desktop app" OAuth client Hov downloads from Google Cloud Console
  ~/.config/elanel-factory/google-<account>.json  one per signed-in account (business, personal); 0600, written whole under a lock
SENDING IS REFUSED HERE: gmail.compose also allows sending, so `GmailClient` rejects every request whose path ends in /send. Drafts only
(Hov's choice, 2026-11-10); auto-send would be a deliberate change to this file.

  python3 agents/google_auth.py signin business      opens the consent page; Hov signs in to the business Gmail
  python3 agents/google_auth.py status               which accounts are signed in (no secrets printed)
"""
import base64
import fcntl
import hashlib
import json
import os
import secrets
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

CONF = Path.home() / ".config" / "elanel-factory"
CLIENT = CONF / "google-client.json"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPES = {
    "business": ["https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.compose"],
    "personal": ["https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.compose",
                 "https://www.googleapis.com/auth/calendar.events"],
}


def token_file(account: str) -> Path:
    return CONF / f"google-{account}.json"


def _client() -> dict:
    if not CLIENT.exists():
        sys.exit(f"no Google client file at {CLIENT}: create a 'Desktop app' OAuth client in Google Cloud Console and save its JSON there "
                 "(out/assistants-design-rev1-2026-11-10.md, Google setup)")
    c = json.loads(CLIENT.read_text())
    return c.get("installed") or c.get("web") or c


def _locked(account: str):
    CONF.mkdir(parents=True, exist_ok=True)
    fh = open(CONF / f".google-{account}.lock", "a+"); fcntl.flock(fh.fileno(), fcntl.LOCK_EX); return fh


def _write(account: str, data: dict):
    p = token_file(account); tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(data)); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, p)


def signin(account: str, open_browser: bool = True):
    if account not in SCOPES: sys.exit(f"account must be one of {sorted(SCOPES)}")
    c = _client()
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).decode().rstrip("=")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(16); got = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = parse_qs(urlparse(self.path).query); got.update({k: v[0] for k, v in q.items()})
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write("Signed in. You can close this tab and go back to the factory.".encode())
        def log_message(self, *a): pass

    srv = HTTPServer(("127.0.0.1", 0), H); redirect = f"http://127.0.0.1:{srv.server_port}"
    url = AUTH_URL + "?" + urlencode({"client_id": c["client_id"], "redirect_uri": redirect, "response_type": "code",
                                      "scope": " ".join(SCOPES[account]), "code_challenge": challenge, "code_challenge_method": "S256",
                                      "state": state, "access_type": "offline", "prompt": "consent"})
    print(f"Sign in to the {account} Google account in the browser. If it did not open, go to:\n{url}\n", flush=True)
    if open_browser:
        try: webbrowser.open(url)
        except Exception: pass
    srv.handle_request()
    if got.get("state") != state: sys.exit("state mismatch: start over")
    if not got.get("code"): sys.exit(f"no code returned ({got.get('error', 'unknown error')})")
    r = httpx.post(c.get("token_uri", TOKEN_URL), data={"client_id": c["client_id"], "client_secret": c.get("client_secret", ""),
                                                        "code": got["code"], "code_verifier": verifier, "grant_type": "authorization_code",
                                                        "redirect_uri": redirect}, timeout=30)
    if r.status_code != 200: sys.exit(f"token exchange failed {r.status_code}: {r.text[:200]}")
    t = r.json()
    if not t.get("refresh_token"): sys.exit("Google returned no refresh token; remove the app's access in your Google account and sign in again")
    with _locked(account):
        _write(account, {"refresh_token": t["refresh_token"], "access_token": t["access_token"],
                         "expires_at": int(time.time()) + int(t.get("expires_in", 3600)), "scopes": t.get("scope", ""), "signed_in": int(time.time())})
    print(f"signed in: {account} (scopes: {t.get('scope', '')})")


def access_token(account: str, force: bool = False) -> str:
    with _locked(account):
        p = token_file(account)
        if not p.exists(): sys.exit(f"{account} is not signed in: python3 agents/google_auth.py signin {account}")
        d = json.loads(p.read_text())
        if not force and time.time() < d.get("expires_at", 0) - 120: return d["access_token"]
        c = _client()
        r = httpx.post(c.get("token_uri", TOKEN_URL), data={"client_id": c["client_id"], "client_secret": c.get("client_secret", ""),
                                                            "refresh_token": d["refresh_token"], "grant_type": "refresh_token"}, timeout=30)
        if r.status_code != 200: sys.exit(f"Google refresh failed {r.status_code}: {r.text[:200]} — sign in again: google_auth.py signin {account}")
        t = r.json(); d.update({"access_token": t["access_token"], "expires_at": int(time.time()) + int(t.get("expires_in", 3600))})
        if t.get("refresh_token"): d["refresh_token"] = t["refresh_token"]
        _write(account, d)
        return d["access_token"]


class SendRefused(RuntimeError):
    pass


class GmailClient(httpx.Client):
    """Gmail for one account. Refreshes before expiry and once on a 401. Any /send path is refused: drafts only."""
    def __init__(self, account: str, **kw):
        self.account = account
        super().__init__(base_url="https://gmail.googleapis.com/gmail/v1/users/me", timeout=60,
                         headers={"Authorization": f"Bearer {access_token(account)}"}, **kw)

    def send(self, request, **kw):
        if request.url.path.rstrip("/").endswith("/send"):
            raise SendRefused("sending is refused: the assistants write drafts only (agents/google_auth.py)")
        r = super().send(request, **kw)
        if r.status_code == 401:
            r.close(); tok = access_token(self.account, force=True)
            self.headers["Authorization"] = request.headers["Authorization"] = f"Bearer {tok}"
            r = super().send(request, **kw)
        return r


def status():
    print(f"client file: {'present' if CLIENT.exists() else 'MISSING'} ({CLIENT})")
    for a in SCOPES:
        p = token_file(a)
        if p.exists():
            d = json.loads(p.read_text()); mode = oct(p.stat().st_mode & 0o777)
            print(f"{a}: signed in {time.strftime('%Y-%m-%d %H:%M', time.localtime(d.get('signed_in', 0)))}, mode {mode}, scopes {d.get('scopes', '')}")
        else:
            print(f"{a}: not signed in")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["signin"] and len(a) == 2: signin(a[1])
    elif a[:1] == ["status"]: status()
    else: print(__doc__)
