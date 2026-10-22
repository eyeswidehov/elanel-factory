#!/usr/bin/env python3
"""
herald-rev1-2026-10-22.py
Elanel Agent Factory — HERALD (Agent 7: publish + watch)
Created: 2026-10-22 03:05 PDT  (rev1)

rev1 scope: Etsy only.
  auth     one-time OAuth 2.0 PKCE; stores access + refresh tokens in .env
  whoami   prints user id, shop id, shop name; writes ETSY_SHOP_ID to .env
  test     creates ONE draft listing (state=draft) from the first 'ready' row
           in queue/05-listings.json so you can see it in Shop Manager; never activates
  publish  creates drafts for every 'ready' listing not yet published (still draft)
  stats    pulls views/favorites per listing for the shop -> out/stats/weekly-<date>.json
Later revs: images, digital files, video upload, Adobe SFTP, Merch automation, kill loop.

Auth facts (from https://developers.etsy.com/documentation/essentials/authentication, read 2026-10-22):
  authorize  GET  https://www.etsy.com/oauth/connect  ?response_type=code&client_id=KEYSTRING&redirect_uri=...&scope=a%20b&state=...&code_challenge=...&code_challenge_method=S256
  token      POST https://api.etsy.com/v3/public/oauth/token  (form) grant_type=authorization_code&client_id&redirect_uri&code&code_verifier
  refresh    POST same URL  grant_type=refresh_token&client_id&refresh_token
  lifetimes  access 3600 s, refresh 90 days
  headers    x-api-key: KEYSTRING:SHARED_SECRET   and   Authorization: Bearer ACCESS_TOKEN
  redirect_uri MUST be https:// and match the app's registered callback exactly.
  access_token is prefixed with the numeric user id: "12345678.xxxx" -> user id = part before the dot.

Usage (from ~/elanel-factory, venv active):
  python3 agents/herald.py auth
  python3 agents/herald.py whoami
  python3 agents/herald.py test
  python3 agents/herald.py publish
  python3 agents/herald.py stats
"""

import base64
import hashlib
import json
import os
import re
import secrets
import sys
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
QUEUE = ROOT / "queue"
OUT = ROOT / "out"

API = "https://openapi.etsy.com/v3/application"
AUTH_URL = "https://www.etsy.com/oauth/connect"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"
REDIRECT = "https://localhost:3003/callback"   # must match the app's registered callback exactly
SCOPES = "listings_r listings_w shops_r transactions_r"


# ---------------------------------------------------------------- .env
def env_read() -> dict:
    d = {}
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip().strip('"').strip("'")
    return d


def env_set(**kv):
    lines = ENV.read_text().splitlines() if ENV.exists() else []
    for k, v in kv.items():
        pat = re.compile(rf"^{re.escape(k)}=")
        hit = [i for i, l in enumerate(lines) if pat.match(l)]
        if hit:
            lines[hit[0]] = f"{k}={v}"
        else:
            lines.append(f"{k}={v}")
    ENV.write_text("\n".join(lines) + "\n")
    os.chmod(ENV, 0o600)


# ---------------------------------------------------------------- auth
def api_key_header(e: dict) -> str:
    if not e.get("ETSY_KEYSTRING") or not e.get("ETSY_SHARED_SECRET"):
        sys.exit("ETSY_KEYSTRING and ETSY_SHARED_SECRET must be in .env")
    return f"{e['ETSY_KEYSTRING']}:{e['ETSY_SHARED_SECRET']}"


def do_auth():
    e = env_read()
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).decode().rstrip("=")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(16)
    url = AUTH_URL + "?" + urlencode({
        "response_type": "code", "client_id": e["ETSY_KEYSTRING"], "redirect_uri": REDIRECT,
        "scope": SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
    })
    print("\n1. Your browser will open Etsy's consent page. Click 'Grant access'.")
    print("2. Etsy redirects to https://localhost:3003/callback?... — the page will NOT load (that's expected).")
    print("3. Copy the ENTIRE URL from the browser's address bar and paste it here.\n")
    print("If the browser did not open, go to:\n" + url + "\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    pasted = input("Paste the full redirected URL: ").strip()
    q = parse_qs(urlparse(pasted).query)
    if q.get("state", [""])[0] != state:
        sys.exit("state mismatch — start over (someone may have tampered, or you pasted an old URL)")
    code = q.get("code", [""])[0]
    if not code:
        sys.exit("no code in that URL")
    r = httpx.post(TOKEN_URL, data={
        "grant_type": "authorization_code", "client_id": e["ETSY_KEYSTRING"],
        "redirect_uri": REDIRECT, "code": code, "code_verifier": verifier,
    }, timeout=30)
    if r.status_code != 200:
        sys.exit(f"token exchange failed {r.status_code}: {r.text[:300]}")
    t = r.json()
    env_set(ETSY_ACCESS_TOKEN=t["access_token"], ETSY_REFRESH_TOKEN=t["refresh_token"],
            ETSY_TOKEN_EXPIRES=str(int(time.time()) + int(t.get("expires_in", 3600))))
    uid = t["access_token"].split(".")[0]
    env_set(ETSY_USER_ID=uid)
    print(f"\nOK — tokens saved to .env. user_id={uid}  scope={t.get('scope')}")


def access_token(e: dict) -> str:
    tok, exp = e.get("ETSY_ACCESS_TOKEN"), int(e.get("ETSY_TOKEN_EXPIRES", "0") or 0)
    if not tok:
        sys.exit("no token — run: python3 agents/herald.py auth")
    if time.time() < exp - 120:
        return tok
    r = httpx.post(TOKEN_URL, data={"grant_type": "refresh_token", "client_id": e["ETSY_KEYSTRING"],
                                    "refresh_token": e["ETSY_REFRESH_TOKEN"]}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"refresh failed {r.status_code}: {r.text[:300]} — run auth again")
    t = r.json()
    env_set(ETSY_ACCESS_TOKEN=t["access_token"], ETSY_REFRESH_TOKEN=t["refresh_token"],
            ETSY_TOKEN_EXPIRES=str(int(time.time()) + int(t.get("expires_in", 3600))))
    return t["access_token"]


def client() -> httpx.Client:
    e = env_read()
    return httpx.Client(base_url=API, timeout=60, headers={
        "x-api-key": api_key_header(e), "Authorization": f"Bearer {access_token(e)}"})


# ---------------------------------------------------------------- whoami
def do_whoami():
    e = env_read()
    with client() as c:
        me = c.get("/users/me"); me.raise_for_status(); me = me.json()
        shop = c.get(f"/users/{me['user_id']}/shops"); shop.raise_for_status(); shop = shop.json()
    print(json.dumps({"user_id": me.get("user_id"), "shop_id": shop.get("shop_id"),
                      "shop_name": shop.get("shop_name"), "currency": shop.get("currency_code"),
                      "listing_active_count": shop.get("listing_active_count")}, indent=2))
    env_set(ETSY_SHOP_ID=str(shop["shop_id"]))
    print("ETSY_SHOP_ID written to .env")


# ---------------------------------------------------------------- listings
def shipping_profile_id(c: httpx.Client, shop_id: str) -> int | None:
    r = c.get(f"/shops/{shop_id}/shipping-profiles")
    if r.status_code != 200:
        return None
    res = r.json().get("results", [])
    return res[0]["shipping_profile_id"] if res else None


def taxonomy_id_for(c: httpx.Client, digital: bool) -> int:
    """Best-effort default: 'Digital Prints' style node for digital, generic 'Clothing' for physical.
    Etsy's seller taxonomy is large; rev2 maps per niche. These are placeholders you can override in .env."""
    e = env_read()
    if e.get("ETSY_TAXONOMY_ID"):
        return int(e["ETSY_TAXONOMY_ID"])
    r = c.get("/seller-taxonomy/nodes"); r.raise_for_status()
    nodes = r.json().get("results", [])
    want = "paper & party supplies" if digital else "clothing"
    for n in nodes:
        if n["name"].lower() == want:
            return n["id"]
    return nodes[0]["id"]


def create_draft(c: httpx.Client, shop_id: str, L: dict, price: float) -> dict:
    digital = bool(L.get("digital", True))
    body = {
        "quantity": 999 if digital else 10,
        "title": L["title"],
        "description": L["description"],
        "price": round(float(price), 2),
        "who_made": L.get("who_made", "i_did"),
        "when_made": L.get("when_made", "2020_2026"),
        "taxonomy_id": taxonomy_id_for(c, digital),
        "tags": L["tags"][:13],
        "materials": L["materials"][:13],
        "is_supply": bool(L.get("is_supply", False)),
        "state": "draft",
        "type": "download" if digital else "physical",
    }
    if not digital:
        sp = shipping_profile_id(c, shop_id)
        if not sp:
            raise RuntimeError("physical listing needs a shipping profile — create one in Shop Manager first")
        body["shipping_profile_id"] = sp
    r = c.post(f"/shops/{shop_id}/listings", data=body)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"create failed {r.status_code}: {r.text[:400]}")
    return r.json()


def do_publish(limit: int | None):
    e = env_read()
    shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    lp = QUEUE / "05-listings.json"
    data = json.loads(lp.read_text())
    pub_path = QUEUE / "07-published.json"
    pub = json.loads(pub_path.read_text()) if pub_path.exists() else {"generated": None, "published": []}
    done = {p["concept_id"] for p in pub["published"]}
    todo = [l for l in data["listings"] if l.get("status") == "ready" and l["concept_id"] not in done]
    if limit:
        todo = todo[:limit]
    if not todo:
        print("nothing ready to publish"); return
    concepts = {c["concept_id"]: c for c in json.loads((QUEUE / "01-concepts.json").read_text())["queue"]}
    with client() as c:
        for L in todo:
            cc = concepts.get(L["concept_id"], {}); price = cc.get("price_target") or 4.99; L["digital"] = cc.get("digital", True)
            print(f"  creating draft: {L['title'][:70]}...")
            res = create_draft(c, shop_id, L, price)
            rec = {"concept_id": L["concept_id"], "listing_id": res["listing_id"], "state": res.get("state"),
                   "url": res.get("url"), "published_at": datetime.now().isoformat(timespec="seconds"),
                   "marketplaces": ["etsy"]}
            pub["published"].append(rec)
            pub["generated"] = datetime.now().isoformat(timespec="minutes")
            pub_path.write_text(json.dumps(pub, indent=2))
            print(f"    listing_id={res['listing_id']}  state={res.get('state')}  {res.get('url')}")
    print(f"done — {len(todo)} draft(s). Open Shop Manager > Listings > Drafts to see them. Nothing was activated.")


# ---------------------------------------------------------------- stats
def do_stats():
    e = env_read()
    shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    rows, offset = [], 0
    with client() as c:
        while True:
            r = c.get(f"/shops/{shop_id}/listings", params={"state": "active", "limit": 100, "offset": offset})
            r.raise_for_status()
            res = r.json().get("results", [])
            for l in res:
                age = max((time.time() - l.get("original_creation_timestamp", time.time())) / 86400, 1)
                rows.append({"listing_id": l["listing_id"], "title": l["title"], "views": l.get("views", 0),
                             "favorites": l.get("num_favorers", 0), "age_days": round(age),
                             "views_per_day": round(l.get("views", 0) / age, 3)})
            if len(res) < 100:
                break
            offset += 100
    (OUT / "stats").mkdir(parents=True, exist_ok=True)
    p = OUT / "stats" / f"weekly-{datetime.now():%Y-%m-%d}.json"
    p.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "listings": rows}, indent=2))
    print(f"{len(rows)} active listings -> {p}")


# ---------------------------------------------------------------- cli
if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    {"auth": do_auth, "whoami": do_whoami, "test": lambda: do_publish(1),
     "publish": lambda: do_publish(None), "stats": do_stats}.get(cmd, lambda: print(__doc__))()
