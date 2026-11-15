#!/usr/bin/env python3
"""
herald-rev33-2026-11-10.py
rev35 2026-11-15 PST — the brand boundary (agents/brand.py, config/brands.yaml; Hov: "Yes, build it"): publish and update hold any listing whose brand is not
  EwDsgnCo's shop, any ewhaus listing as files, records that disagree on the brand, and a design that carries a banned brand name. Held first, before Etsy.
rev33 2026-11-10 PST — the vision hold (Hov: "Yes, build the hold"; agents/visionhold.py): publish holds a design whose last read is FAIL until Hov releases it
  (`vision.py ok <variant_id>`). Listings already on Etsy are not touched.
Elanel Agent Factory — HERALD (Agent 7: publish + watch)
Created: 2026-10-22 03:05 PDT  (rev1)
rev32 2026-11-10 PST — .env (Hov: "yes write the access code into .env"; audit Medium 5): written whole through a 0600 temp file, fsync and
  rename under a lock (.env.lock), never emptied and refilled; a refresh re-reads .env under the lock and reuses a token another program just
  got; EtsyClient refreshes before the hour runs out mid-run and, on a 401, refreshes once and repeats the request (bodies that can be re-sent).
  tests/test_env_token.py on a fake .env; `whoami` ran through it 2026-11-10 (token refreshed, .env 0600, same size).
rev31 2026-11-10 00:15 PST — pipeline audit, the rest: a draft is recorded as "creating" before createDraftListing, and a retry looks for that draft among the
  shop's own drafts (same title, created since) before making another (Medium 6); each draft made in a run counts for R7 at once and every
  listing is re-validated just before its create (Medium 6); `when_made` from the saved spec's list (Medium 10); a set's illustrations are
  dark-checked (Low 3); a listing that would need more than Etsy's 5 files is refused before anything is created (Low 6); `stats` obeys
  config etsy_reads.own_shop_stats (Medium 11); the `if True:` leftovers removed (Medium 14). tests/test_publish_dupes.py.
rev30 2026-11-09 PST — `states`: an API error (a 429 wrote "HTTP 429" as the state of all 102 records) no longer replaces the last known state; a rate limit stops the pass. Listing records save through queuefile rev3.
rev29 2026-11-08 PST — bare-design photos carry the protective band (mockup.watermark); `herald.py band-photos [--variant id] [--redo] [--apply]` puts it on existing listings, those photos only. `tools/patch_watermark_band.py`.
rev28 2026-11-08 PST — `herald.py live-photos [--variant id] [--apply]`: the standard photo set on ACTIVE listings, photos only (Hov's go). `tools/patch_herald_live_photos.py`.
rev27 2026-11-08 PST — mock-up decks (MOCKDECK): alt text from files.mockup_alts. `tools/patch_herald_deck_alts.py`.
rev26 2026-11-08 PST — a framed set (files.bundle kind set): a new draft uploads the design's zip and PNG plus the set's zip; `update --set-live` may update an ACTIVE set
  (only kind set, only when every photo on Etsy is HERALD's own): copy, price, section, photos, adds the set's zip, deletes nothing. `tools/patch_frame_sets.py`.
rev25b 2026-11-08 PST — update compares Etsy's text unescaped (&#39;) and replaces photos only on a listing with fewer than the standard set.
rev25 2026-11-07 PST — `herald.py update [--variant id] [--apply]`: an existing DRAFT gets its rewritten copy (title, description, tags),
  its shop section, the ladder price (updateListingInventory) and the standard photos (card first, overwrite by rank); dry run unless
  --apply; before-values kept on the record. `tools/patch_herald_update.py`.
rev24 2026-11-07 PST — the front + back crewneck mock-ups (files.mockups, MOCKUP rev3) are photos 2 and 3, taken from the design card.
rev23 2026-11-07 PST — streetwear pairs (TYPESET rev4: a back print and a front chest print, each for light and dark shirts):
  three files (one zip with all eight, each named for what it is, and the two back-print PNGs loose); photos: card, the two-shirt panel,
  the light version on white, the dark version on charcoal. `tools/patch_streetwear_listing.py`.
rev22 2026-11-06 PST — the preview card (agents/mockup.py, files.card on the design card) is listing photo 1, before on-white and
  on-charcoal. The rev19 files comparison ignores `card`, so a card added after the copy was written never holds the listing.
rev21 2026-11-06 PST — `herald.py states`: the live Etsy state of every listing on record (getListing) is stored as `etsy_state` and
  `state_checked_at` on the 07 record; 404 = "gone". Hov deactivates and deletes listings in Shop Manager and the record never knew:
  the listing rules' R7 flagged 19 duplicates that were already handled. Read-only on Etsy.
rev20 2026-11-06 PST — step 8b, the Etsy listing rules (agents/listing_rules.py, config/factory.yaml): publish validates every listing
  right before create_draft and holds one that breaks a rule, printing the rule; the price is the ladder price by design count; the
  draft carries shop_section_id from the niche -> section map (section ids read from Etsy once, cached in catalog/etsy-sections.json;
  `herald.py sections` lists and refreshes them). Etsy's API has no field for the AI-generator answer: the done line says to set it by hand.
rev19 2026-11-06 PST — publish holds a listing whose saved files differ from the card's (the files were remade after SCRIBE wrote the copy):
  HERALD uploads the listing's saved paths, and a remake can leave an old file behind under its old name. `scribe.py --redo --variant` clears it.
rev18 2026-11-06 PST — the dark-background check (agents/darkcheck.py): publish holds a listing whose design file would show white on a
  dark shirt, until Hov releases it (`studio.py dark-ok <variant_id>`) or the file is remade. A file with no check on record is measured here.
rev17 2026-11-06 PST — zips. Etsy takes 5 digital files of 20 MB and .zip, but no loose .svg (help page 115015628347, read 2026-11-06).
  A listing's SVG files (svg, cut_svg, cut_1color_svg) are zipped when the draft is made, with a copy of the PNG; the PNG is also
  uploaded loose. A TYPESET bundle uploads its zip file(s) only, and adds up to 8 of its designs as extra listing photos.
rev16 2026-11-06 PST — a TYPESET design's two cut files (cut_svg, cut_1color_svg) are uploaded with its SVG and PNG.
rev15 2026-11-03 PST — buyer file names: the title's first phrase, ending before the first format word, cut between words.
rev14 2026-11-03 PST — publish --variant <variant_id> drafts one chosen listing; every other publish check still applies.
rev13 2026-11-03 PST — publish holds every listing that isn't digital, whatever the physical settings say. Lift this when the physical line starts.
rev12 2026-11-03 PST — Etsy attributes (updateListingProperty): publish sets a record's "attributes" on new drafts and reads them
  back. `attributes [variant_id] [--apply]` does the same for existing drafts, dry run unless --apply. Names and ids come from
  catalog/etsy-properties-6844.json; `attr-cache` refreshes it from Etsy.
rev11 2026-11-03 PST — tags and materials are sent as one comma-separated value. As a list, httpx repeats the form field and
  Etsy keeps only the last value (read back 2026-11-03: draft 4607231394 had 1 of 13 tags, 1 of 4 materials).
rev10 2026-11-02 23:25 PST — BENCH's decision counts at publish time: a listing whose design is not approved is held, checked
  again just before each draft. `stale` lists drafts already on Etsy whose design is no longer approved (local files only).
  HERALD still never deletes a listing.
rev9 2026-11-02 23:15 PST — a missing category raises RuntimeError instead of sys.exit, so the rev4 rule holds: one listing
  failing is recorded and the run continues. SystemExit went past `except Exception` and the first physical listing without a
  category stopped the run. `publish` still refuses before any draft when ETSY_TAXONOMY_DIGITAL is missing.
rev8 2026-10-24 11:00 PDT — Etsy (live 400): a US destination needs EITHER shipping_carrier_id + mail_class OR
  min/max delivery days. `herald.py carriers` prints Etsy's carrier list (GET /shipping-carriers?origin_country_iso=US);
  put SHIP_US_CARRIER_ID and SHIP_US_MAIL_CLASS in .env (or SHIP_US_MIN_DAYS / SHIP_US_MAX_DAYS), then setup-physical.
rev7 2026-10-24 10:55 PDT — readiness state response field is readiness_state_id (live response, not guessed).
rev6 2026-10-24 10:30 PDT — scopes: setup-physical needs shops_w and ship needs transactions_w (the 403 said so).
  Re-run `herald.py auth` once after installing this; the old token keeps working for listings until then.
rev5 2026-10-24 10:40 PDT — PHYSICAL listings (verified 2026-10-24 against Etsy's OpenAPI, read in full on the box):
  setup-physical   one-time: POST /shops/{id}/readiness-state-definitions (made_to_order, PROCESSING_MIN..MAX days)
                   and POST /shops/{id}/shipping-profiles (US, origin SHIP_ORIGIN_ZIP, primary/secondary cost from .env).
                   Writes ETSY_READINESS_STATE_ID and ETSY_SHIPPING_PROFILE_US to .env. Refuses to create twice.
  partners         GET /shops/{id}/production-partners (created in Shop Manager; listed here; POD listings need one)
  properties <tax> GET /seller-taxonomy/nodes/{tax}/properties?supports_variations=true  (size/color ids for a category)
  ship <receipt_id> <tracking> [carrier]   POST /shops/{id}/receipts/{receipt_id}/tracking  (closes a sold order)
  publish          physical listing records (digital=false) now carry shipping_profile_id, readiness_state_id,
                   production_partner_ids (from the record's "partner" name), the category from the record's
                   "taxonomy_id", and variations via PUT /listings/{id}/inventory built from the record's "variations".
  International destinations: not yet (needs createShopShippingProfileDestination read + Hov's rates).
  POD ship-from: per supplier facility, set when RELAY is built; never Hov's ZIP.
rev4 2026-10-24 05:25 PDT — unattended-safe: one listing failing (physical with no shipping profile, an Etsy 4xx,
  a missing file) is recorded as failed in 07-published.json with the reason and the run CONTINUES to the next
  listing. Physical listings are skipped up front with "PRESS not built" until the physical path exists.
  A failed listing is retried on the next run.
rev3 2026-10-24 01:25 PDT — Etsy rejected rev2's file names (rule from the 400: 3-70 chars, letters, numbers,
  hyphens, underscores, periods). Names are now a 40-char slug + suffix, capped at 70. The draft is recorded in
  07-published.json the moment it is created (complete=false) and a half-finished draft is RESUMED on the next run
  (images/files that already uploaded are skipped), so a crash can never create a duplicate listing.
rev2 2026-10-24 01:20 PDT — a listing is a DESIGN with FILES:
  publish reads SCRIBE rev4 records (keyed by variant_id, with STUDIO's files) and for each one:
    1. createDraftListing  POST /shops/{shop_id}/listings   type=download, state=draft, quantity 999
    2. uploadListingImage  POST /shops/{shop_id}/listings/{id}/images   multipart 'image', rank, alt_text
         image 1: the design on white (2000 px JPG, built from STUDIO's print PNG)
         image 2: the design on charcoal (how it reads on a dark garment)
    3. uploadListingFile   POST /shops/{shop_id}/listings/{id}/files    multipart 'file' + 'name' + rank
         svg (if any), print PNG, transparent PNG   (skips any file over 20 MB and says so)
  Verified 2026-10-24 against Etsy's published OpenAPI (www.etsy.com/openapi/generated/oas/3.0.0.json):
    uploadListingImage: image(binary), listing_image_id, rank(default 1), overwrite, is_watermarked, alt_text(<=500)
    uploadListingFile : file(binary), listing_file_id, name(string), rank(default 1)
    createDraftListing: type enum physical|download|both; required quantity,title,description,price,who_made,when_made,taxonomy_id
    state: setting a draft to active publishes it and requires an image — HERALD never does this on its own.
  taxonomy <words>  searches Etsy's LIVE seller taxonomy tree for a category and prints id + full path.
                    Set ETSY_TAXONOMY_DIGITAL=<id> in .env (required; rev1 guessed a category, rev2 refuses to).

  auth     one-time OAuth 2.0 PKCE; stores access + refresh tokens in .env
  whoami   prints user id, shop id, shop name; writes ETSY_SHOP_ID to .env
  test     publishes ONE ready design as a draft (images + files) so you can see it in Shop Manager
  publish  every ready design not yet published (still draft)
  stats    views/favorites per active listing -> out/stats/weekly-<date>.json
  stale    drafts on Etsy whose design is no longer approved (local files only; deleting one is Hov's call in Shop Manager)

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
  python3 agents/herald.py taxonomy clip art          # find the category id, put it in .env
  python3 agents/herald.py test
  python3 agents/herald.py publish
  python3 agents/herald.py stats
  python3 agents/herald.py stale
  python3 agents/herald.py attributes [variant_id] [--apply]
  python3 agents/herald.py attr-cache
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

import html
import httpx
from PIL import Image

import darkcheck                      # agents/darkcheck.py (rev18)
import visionhold                     # agents/visionhold.py (rev33)
import brand                          # agents/brand.py (rev35): the EwDsgnCo / ewhaus boundary
import queuefile                      # rev3: the listing records' lock and save
import listing_rules                  # agents/listing_rules.py (rev20)

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
QUEUE = ROOT / "queue"
OUT = ROOT / "out"

API = "https://openapi.etsy.com/v3/application"
AUTH_URL = "https://www.etsy.com/oauth/connect"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"
REDIRECT = "https://localhost:3003/callback"   # must match the app's registered callback exactly
SCOPES = "listings_r listings_w shops_r shops_w transactions_r transactions_w"   # rev6: shops_w for shipping profiles / readiness states, transactions_w for tracking


# ---------------------------------------------------------------- .env
def env_read() -> dict:
    d = {}
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip().strip('"').strip("'")
    return d


ENV_LOCK = ROOT / ".env.lock"                                                   # rev32: holds no secret; only a lock


def _env_locked():
    """rev32 (pipeline audit Medium 5): one writer of .env at a time, across programs. The system frees the lock if the holder dies."""
    import fcntl
    fh = open(ENV_LOCK, "a+"); fcntl.flock(fh.fileno(), fcntl.LOCK_EX); return fh


def _env_write(lines: list[str]):
    """rev32: .env is replaced whole, never emptied and refilled: a temp file made 0600 from the start, fsync, rename, fsync the folder.
    No .prev copy is kept (it would be a second copy of the keys, and the backup would pick it up)."""
    tmp = ENV.with_name(f".env.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w") as f:
            f.write("\n".join(lines) + "\n"); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, ENV)
    finally:
        if tmp.exists(): tmp.unlink()
    d = os.open(ENV.parent, os.O_RDONLY)
    try: os.fsync(d)
    finally: os.close(d)


def env_set(**kv):
    with _env_locked():                                                         # rev32: re-read under the lock, change only these keys
        lines = ENV.read_text().splitlines() if ENV.exists() else []
        for k, v in kv.items():
            pat = re.compile(rf"^{re.escape(k)}=")
            hit = [i for i, l in enumerate(lines) if pat.match(l)]
            if hit:
                lines[hit[0]] = f"{k}={v}"
            else:
                lines.append(f"{k}={v}")
        _env_write(lines)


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


def access_token(e: dict, force: bool = False) -> str:
    """rev32 (audit Medium 5): the refresh happens under the .env lock, after a fresh read, so two programs refreshing at once don't each
    spend the refresh token (the second finds the first's new token and uses it). `force` refreshes even before the expiry (after a 401)."""
    tok, exp = e.get("ETSY_ACCESS_TOKEN"), int(e.get("ETSY_TOKEN_EXPIRES", "0") or 0)
    if not tok:
        sys.exit("no token — run: python3 agents/herald.py auth")
    if not force and time.time() < exp - 120:
        return tok
    with _env_locked():
        e2 = env_read()
        if e2.get("ETSY_ACCESS_TOKEN") and e2.get("ETSY_ACCESS_TOKEN") != tok and time.time() < int(e2.get("ETSY_TOKEN_EXPIRES", "0") or 0) - 120:
            return e2["ETSY_ACCESS_TOKEN"]                                      # another program refreshed it meanwhile
        r = httpx.post(TOKEN_URL, data={"grant_type": "refresh_token", "client_id": e2["ETSY_KEYSTRING"],
                                        "refresh_token": e2["ETSY_REFRESH_TOKEN"]}, timeout=30)
        if r.status_code != 200:
            sys.exit(f"refresh failed {r.status_code}: {r.text[:300]} — run auth again")
        t = r.json()
        lines = ENV.read_text().splitlines()
        new = {"ETSY_ACCESS_TOKEN": t["access_token"], "ETSY_REFRESH_TOKEN": t["refresh_token"],
               "ETSY_TOKEN_EXPIRES": str(int(time.time()) + int(t.get("expires_in", 3600)))}
        for k, v in new.items():
            hit = [i for i, l in enumerate(lines) if l.startswith(k + "=")]
            if hit: lines[hit[0]] = f"{k}={v}"
            else: lines.append(f"{k}={v}")
        _env_write(lines)
    return t["access_token"]


class EtsyClient(httpx.Client):
    """rev32 (audit Medium 5): a run longer than the token's hour refreshes it before it expires, and a 401 refreshes once and repeats the
    request. A multipart upload is repeated only if its body can be read again; otherwise the 401 is returned as before."""
    def __init__(self, e: dict, **kw):
        self._e = e; tok = access_token(e)
        super().__init__(headers={"x-api-key": api_key_header(e), "Authorization": f"Bearer {tok}"}, **kw)

    def _renew(self, force: bool):
        self._e = env_read(); tok = access_token(self._e, force=force)
        self.headers["Authorization"] = f"Bearer {tok}"; return tok

    def send(self, request, **kw):
        if time.time() >= int(self._e.get("ETSY_TOKEN_EXPIRES", "0") or 0) - 120:
            request.headers["Authorization"] = f"Bearer {self._renew(False)}"
        r = super().send(request, **kw)
        if r.status_code == 401 and isinstance(request.stream, httpx.ByteStream):
            r.close()
            request.headers["Authorization"] = f"Bearer {self._renew(True)}"
            r = super().send(request, **kw)
        return r


def client() -> httpx.Client:
    return EtsyClient(env_read(), base_url=API, timeout=60)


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
# ---------------------------------------------------------------- physical setup (one-time)
def do_setup_physical():
    e = env_read()
    shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    need = ["SHIP_ORIGIN_ZIP", "PROCESSING_MIN_DAYS", "PROCESSING_MAX_DAYS", "SHIP_US_FIRST_ITEM", "SHIP_US_ADDITIONAL_ITEM"]
    missing = [k for k in need if not e.get(k)]
    if missing:
        sys.exit(f"add to .env first: {', '.join(missing)}   (e.g. SHIP_ORIGIN_ZIP=91737 PROCESSING_MIN_DAYS=5 PROCESSING_MAX_DAYS=7 SHIP_US_FIRST_ITEM=0 SHIP_US_ADDITIONAL_ITEM=0)")
    with client() as c:
        if e.get("ETSY_READINESS_STATE_ID"):
            print(f"readiness state already set: {e['ETSY_READINESS_STATE_ID']} (delete the line in .env to recreate)")
        else:
            body = {"readiness_state": "made_to_order", "min_processing_time": int(e["PROCESSING_MIN_DAYS"]),
                    "max_processing_time": int(e["PROCESSING_MAX_DAYS"]), "processing_time_unit": "days"}
            r = c.post(f"/shops/{shop_id}/readiness-state-definitions", data=body)
            if r.status_code not in (200, 201):
                sys.exit(f"readiness state failed {r.status_code}: {r.text[:400]}")
            rid = r.json().get("readiness_state_id") or r.json().get("readiness_state_definition_id") or r.json().get("id")   # Etsy returns readiness_state_id (seen live 2026-10-24)
            if not rid:
                sys.exit(f"readiness state created but no id in response: {r.text[:300]}")
            env_set(ETSY_READINESS_STATE_ID=str(rid)); print(f"readiness state created: {rid}  (made_to_order, {body['min_processing_time']}-{body['max_processing_time']} days)")
        if e.get("ETSY_SHIPPING_PROFILE_US"):
            print(f"US shipping profile already set: {e['ETSY_SHIPPING_PROFILE_US']}")
        else:
            body = {"title": "Elanel — made to order, US", "origin_country_iso": "US", "origin_postal_code": e["SHIP_ORIGIN_ZIP"],
                    "primary_cost": float(e["SHIP_US_FIRST_ITEM"]), "secondary_cost": float(e["SHIP_US_ADDITIONAL_ITEM"]),
                    "min_processing_time": int(e["PROCESSING_MIN_DAYS"]), "max_processing_time": int(e["PROCESSING_MAX_DAYS"]),
                    "processing_time_unit": "business_days", "destination_country_iso": "US"}
            if e.get("SHIP_US_CARRIER_ID") and e.get("SHIP_US_MAIL_CLASS"):
                body["shipping_carrier_id"] = int(e["SHIP_US_CARRIER_ID"]); body["mail_class"] = e["SHIP_US_MAIL_CLASS"]
            elif e.get("SHIP_US_MIN_DAYS") and e.get("SHIP_US_MAX_DAYS"):
                body["min_delivery_days"] = int(e["SHIP_US_MIN_DAYS"]); body["max_delivery_days"] = int(e["SHIP_US_MAX_DAYS"])
            else:
                sys.exit("Etsy needs a delivery estimate for US: run `herald.py carriers`, then add SHIP_US_CARRIER_ID= and SHIP_US_MAIL_CLASS= to .env (or SHIP_US_MIN_DAYS= / SHIP_US_MAX_DAYS=)")
            r = c.post(f"/shops/{shop_id}/shipping-profiles", data=body)
            if r.status_code not in (200, 201):
                sys.exit(f"shipping profile failed {r.status_code}: {r.text[:400]}")
            sid = r.json().get("shipping_profile_id")
            env_set(ETSY_SHIPPING_PROFILE_US=str(sid)); print(f"US shipping profile created: {sid}  (free={float(e['SHIP_US_FIRST_ITEM'])==0})")
    print("done. International destinations: pending rates + a verified read of createShopShippingProfileDestination.")


def do_carriers():
    with client() as c:
        r = c.get("/shipping-carriers", params={"origin_country_iso": "US"}); r.raise_for_status()
    for car in r.json().get("results", []):
        print(f"  carrier {car.get('shipping_carrier_id'):>6}  {car.get('name')}")
        for mc in car.get("domestic_classes") or []:
            print(f"      mail_class {mc.get('mail_class_key')}   {mc.get('name')}")
    print("Put the carrier id and the mail_class key in .env as SHIP_US_CARRIER_ID= and SHIP_US_MAIL_CLASS=, then run setup-physical.")


def do_partners():
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    with client() as c:
        r = c.get(f"/shops/{shop_id}/production-partners"); r.raise_for_status()
    res = r.json().get("results", [])
    for p in res:
        print(f"  {p.get('production_partner_id'):>10}  {p.get('partner_name')}  ({p.get('location')})")
    print(f"{len(res)} production partner(s). Create them in Shop Manager > Settings > Production partners; the catalog names one per POD product.")


def do_properties(args: list[str]):
    if not args: sys.exit("usage: herald.py properties <taxonomy_id>")
    with client() as c:
        r = c.get(f"/seller-taxonomy/nodes/{int(args[0])}/properties", params={"supports_variations": "true"}); r.raise_for_status()
    for p in r.json().get("results", []):
        vals = p.get("possible_values") or []
        print(f"  property {p.get('property_id')}  {p.get('name')}  scales={[s.get('scale_id') for s in (p.get('selected_values') or [])][:3]}  values={len(vals)}  e.g. {[v.get('name') for v in vals[:6]]}")


def do_ship(args: list[str]):
    if len(args) < 2: sys.exit("usage: herald.py ship <receipt_id> <tracking_code> [carrier_name]")
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    body = {"tracking_code": args[1], "carrier_name": args[2] if len(args) > 2 else "usps", "send_bcc": True}
    with client() as c:
        r = c.post(f"/shops/{shop_id}/receipts/{int(args[0])}/tracking", data=body)
    if r.status_code not in (200, 201): sys.exit(f"ship failed {r.status_code}: {r.text[:300]}")
    print(f"receipt {args[0]} marked shipped, tracking {args[1]} ({body['carrier_name']}); buyer notified")


def variation_properties(c: httpx.Client, taxonomy_id: int) -> dict:
    """{property name lower: {id, values:{name lower: (value_id, scale_id)}}} for the category."""
    r = c.get(f"/seller-taxonomy/nodes/{taxonomy_id}/properties", params={"supports_variations": "true"}); r.raise_for_status()
    out = {}
    for p in r.json().get("results", []):
        vals = {}
        for v in p.get("possible_values") or []:
            vals[str(v.get("name", "")).lower()] = (v.get("value_id"), v.get("scale_id"))
        out[str(p.get("name", "")).lower()] = {"id": p.get("property_id"), "values": vals}
    return out


def put_inventory(c: httpx.Client, listing_id: int, taxonomy_id: int, variations: dict, readiness_state_id: int) -> dict:
    """variations = {"axes": ["Size", "Primary color"], "products": [{"size": "L", "primary color": "Black", "price": 24.99, "quantity": 10, "sku": "..."}]}
    Values are matched to Etsy's own value ids when the category offers them; otherwise sent as free text (value_ids []).
    Prices differ per product -> price_on_property lists the axes that change price (all axes, simplest honest choice)."""
    props = variation_properties(c, taxonomy_id)
    axes = [a.lower() for a in variations["axes"]]
    for a in axes:
        if a not in props:
            raise RuntimeError(f"category {taxonomy_id} has no variation property named '{a}'; it offers {list(props)}")
    products = []
    for pr in variations["products"]:
        pv = []
        for a in axes:
            val = str(pr[a]); vid, scale = props[a]["values"].get(val.lower(), (None, None))
            entry = {"property_id": props[a]["id"], "property_name": variations["axes"][axes.index(a)], "values": [val], "value_ids": [vid] if vid else []}
            if scale: entry["scale_id"] = scale
            pv.append(entry)
        products.append({"sku": pr.get("sku", ""), "property_values": pv,
                         "offerings": [{"price": round(float(pr["price"]), 2), "quantity": int(pr.get("quantity", 10)), "is_enabled": True, "readiness_state_id": readiness_state_id}]})
    prices = {round(float(pr["price"]), 2) for pr in variations["products"]}
    body = {"products": products,
            "price_on_property": [props[a]["id"] for a in axes] if len(prices) > 1 else [],
            "quantity_on_property": [], "sku_on_property": [props[a]["id"] for a in axes] if any(pr.get("sku") for pr in variations["products"]) else [],
            "readiness_state_on_property": []}
    r = c.put(f"/listings/{listing_id}/inventory", json=body)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"inventory failed {r.status_code}: {r.text[:400]}")
    return r.json()


def walk_taxonomy(nodes, path=()):
    for n in nodes:
        here = path + (n["name"],)
        yield n["id"], here
        yield from walk_taxonomy(n.get("children") or [], here)


def do_taxonomy(words: list[str]):
    """Search Etsy's live seller taxonomy. Prints id and full path for every node whose path contains all words."""
    q = [w.lower() for w in words]
    if not q:
        sys.exit("usage: herald.py taxonomy <word> [word ...]   e.g. taxonomy clip art")
    with client() as c:
        r = c.get("/seller-taxonomy/nodes"); r.raise_for_status()
    hits = [(i, " > ".join(p)) for i, p in walk_taxonomy(r.json().get("results", [])) if all(w in " > ".join(p).lower() for w in q)]
    for i, p in hits[:60]:
        print(f"{i:>6}  {p}")
    print(f"{len(hits)} match(es). Put the one you want in .env as ETSY_TAXONOMY_DIGITAL=<id>")


def taxonomy_id_for(digital: bool, L: dict | None = None) -> int:
    e = env_read()
    if L and L.get("taxonomy_id"):
        return int(L["taxonomy_id"])          # physical: the catalog names the category per product
    key = "ETSY_TAXONOMY_DIGITAL" if digital else "ETSY_TAXONOMY_PHYSICAL"
    if not e.get(key):
        raise RuntimeError(f"{key} is not set in .env. Find it: python3 agents/herald.py taxonomy <words>   (then add {key}=<id> to .env)")
    return int(e[key])


SECTIONS_CACHE = ROOT / "catalog" / "etsy-sections.json"


def shop_sections(c: httpx.Client, shop_id: str, refresh: bool = False) -> dict:
    """rev20: {section title: shop_section_id} from Etsy (getShopSections), cached in catalog/etsy-sections.json."""
    if SECTIONS_CACHE.exists() and not refresh:
        return json.loads(SECTIONS_CACHE.read_text())
    r = c.get(f"/shops/{shop_id}/sections"); r.raise_for_status()
    secs = {s["title"]: s["shop_section_id"] for s in r.json().get("results", [])}
    SECTIONS_CACHE.parent.mkdir(exist_ok=True); SECTIONS_CACHE.write_text(json.dumps(secs, indent=2))
    return secs


def section_id(c: httpx.Client, shop_id: str, L: dict) -> int | None:
    """rev20: the shop_section_id for this listing, or None when the config names no section. A named section that Etsy does not have raises."""
    name = listing_rules.section_name(L)
    if not name:
        return None
    secs = shop_sections(c, shop_id)
    if name not in secs:
        secs = shop_sections(c, shop_id, refresh=True)
    if name not in secs:
        raise RuntimeError(f"shop section '{name}' (config/factory.yaml) does not exist on Etsy; Shop Manager has: {list(secs)}")
    return int(secs[name])


def do_sections():
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    with client() as c:
        secs = shop_sections(c, shop_id, refresh=True)
    print(f"{len(secs)} shop section(s) on Etsy -> {SECTIONS_CACHE}")
    for t, i in secs.items():
        print(f"  {i}  {t}")
    want = set((listing_rules.config().get("sections") or {}).values()) | {listing_rules.config().get("bundle_section")}
    missing = sorted(w for w in want if w and w not in secs)
    print("config/factory.yaml names sections Etsy does not have: " + (", ".join(missing) if missing else "none"))


SPEC = ROOT / "out" / "spec" / "etsy-oas.json"


def when_made_values() -> list[str]:
    """rev31 (pipeline audit Medium 10): createDraftListing's allowed `when_made` values, from the saved Open API spec."""
    try:
        s = json.loads(SPEC.read_text())
        body = s["paths"]["/v3/application/shops/{shop_id}/listings"]["post"]["requestBody"]["content"]["application/x-www-form-urlencoded"]["schema"]
        return list(body["properties"]["when_made"]["enum"])
    except (OSError, KeyError, ValueError):
        return []


def when_made(L: dict) -> str:
    """The record's value when the spec allows it, else the spec's newest year range (2020_2026 today). SCRIBE writes 2020_2026 on every record."""
    vals = when_made_values(); v = L.get("when_made") or "2020_2026"
    if not vals or v in vals:
        return v
    ranges = [x for x in vals if re.fullmatch(r"\d{4}_\d{4}", x)]
    return max(ranges, key=lambda x: int(x[-4:])) if ranges else v


def create_draft(c: httpx.Client, shop_id: str, L: dict, price: float) -> dict:
    digital = bool(L.get("digital", True))      # decided upstream by SCOUT; never re-inferred from materials
    body = {
        "quantity": 999 if digital else 10,
        "title": L["title"],
        "description": L["description"],
        "price": round(float(price), 2),
        "who_made": L.get("who_made", "i_did"),
        "when_made": when_made(L),                                             # rev31
        "taxonomy_id": taxonomy_id_for(digital, L),
        "tags": ",".join(L["tags"][:13]),
        "materials": ",".join(L["materials"][:13]),
        "is_supply": bool(L.get("is_supply", False)),
        "state": "draft",
        "type": "download" if digital else "physical",
    }
    sid = section_id(c, shop_id, L)                                            # rev20
    if sid:
        body["shop_section_id"] = sid
    if not digital:
        e = env_read()
        sp, rs = e.get("ETSY_SHIPPING_PROFILE_US"), e.get("ETSY_READINESS_STATE_ID")
        if not sp or not rs:
            raise RuntimeError("physical listing needs ETSY_SHIPPING_PROFILE_US and ETSY_READINESS_STATE_ID — run: herald.py setup-physical")
        body["shipping_profile_id"] = int(sp); body["readiness_state_id"] = int(rs)
        if L.get("partner"):
            r = c.get(f"/shops/{shop_id}/production-partners"); r.raise_for_status()
            match = [p for p in r.json().get("results", []) if str(p.get("partner_name", "")).lower() == str(L["partner"]).lower()]
            if not match:
                raise RuntimeError(f"production partner '{L['partner']}' not found in Shop Manager > Settings > Production partners")
            body["production_partner_ids"] = [match[0]["production_partner_id"]]
    r = c.post(f"/shops/{shop_id}/listings", data=body)
    if r.status_code not in (200, 201):
        hint = " (Etsy may have changed its when_made list for the new year: save Etsy's current Open API spec over out/spec/etsy-oas.json)" if "when_made" in r.text else ""
        raise RuntimeError(f"create failed {r.status_code}: {r.text[:400]}{hint}")
    return r.json()


APPROVED = ("approved", "hov_star")    # BENCH reads legacy hov_star as approved
PROPS_CACHE = ROOT / "catalog" / "etsy-properties-6844.json"
MAX_FILE_BYTES = 20 * 1024 * 1024     # Etsy digital file limit per file
IMG_PX = 2000


def listing_images(files: dict, slug: str) -> list[tuple[str, Path]]:
    """Build the listing photos: the preview card first (rev22, when the design has one), then STUDIO's print PNG on white and on
    charcoal. Returns [(alt, path)]."""
    import mockup                                                            # rev29: the protective band
    src = OUT / (files.get("print_png") or files.get("transparent_png"))
    art = Image.open(src).convert("RGBA")
    art.thumbnail((IMG_PX - 200, IMG_PX - 200), Image.LANCZOS)
    b_ = files.get("bundle") or {}; collage = bool(b_) and b_.get("kind") != "set"   # a bundle's on-white and on-charcoal are its collage: left clean
    outdir = OUT / "listing-images" / slug; outdir.mkdir(parents=True, exist_ok=True)
    shots = []
    if files.get("card") and (OUT / files["card"]).exists():                 # rev22: agents/mockup.py card
        shots.append(("preview card", OUT / files["card"]))
    alts = files.get("mockup_alts") or []                                    # rev27: a deck names its own photos
    for i, rel in enumerate(files.get("mockups") or []):                     # rev24: front + back on the black and the sand crewneck
        if (OUT / rel).exists():
            shots.append((alts[i] if i < len(alts) else f"mock-up, front and back, {'black' if 'black' in Path(rel).name else 'sand'} crewneck", OUT / rel))
    dark = None
    if files.get("dark_png"):                                                # rev23: a pair shows both shirts, then its dark version on charcoal
        if files.get("preview") and (OUT / files["preview"]).exists():
            p_ = outdir / "panel.jpg"; mockup.watermark(Image.open(OUT / files["preview"]), files).save(p_, quality=90)
            shots.append(("light and dark shirt versions, front and back", p_))
        dark = Image.open(OUT / files["dark_png"]).convert("RGBA"); dark.thumbnail((IMG_PX - 200, IMG_PX - 200), Image.LANCZOS)
    for name, bg in (("on-white", (255, 255, 255)), ("on-charcoal", (38, 38, 42))):
        canvas = Image.new("RGB", (IMG_PX, IMG_PX), bg)
        a_ = dark if (dark is not None and name == "on-charcoal") else art
        canvas.paste(a_, ((IMG_PX - a_.width) // 2, (IMG_PX - a_.height) // 2), a_)
        if not collage:
            canvas = mockup.watermark(canvas, files)
        p = outdir / f"{name}.jpg"; canvas.save(p, quality=90); shots.append((name.replace("-", " "), p))
    for i, rel in enumerate(((files.get("bundle") or {}).get("previews") or [])[:8], start=1):   # rev17: a bundle also shows some of its designs
        p_ = outdir / f"design-{i}.jpg"; mockup.watermark(Image.open(OUT / rel), files).save(p_, quality=90)
        shots.append((f"design {i}", p_))
    return shots


def upload_image(c: httpx.Client, shop_id: str, listing_id: int, path: Path, rank: int, alt: str) -> dict:
    with open(path, "rb") as f:
        r = c.post(f"/shops/{shop_id}/listings/{listing_id}/images",
                   files={"image": (path.name, f, "image/jpeg")}, data={"rank": str(rank), "alt_text": alt[:500]})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"image upload failed {r.status_code}: {r.text[:300]}")
    return r.json()


def upload_file(c: httpx.Client, shop_id: str, listing_id: int, path: Path, name: str, rank: int) -> dict:
    with open(path, "rb") as f:
        r = c.post(f"/shops/{shop_id}/listings/{listing_id}/files",
                   files={"file": (name, f, "application/octet-stream")}, data={"name": name, "rank": str(rank)})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"file upload failed {r.status_code}: {r.text[:300]}")
    return r.json()


def slugify(s: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:n].strip("-")


def file_slug(title: str, n: int = 40) -> str:
    """Buyer file names: the title's first phrase, ending before the first format word, cut between words. rev15"""
    s = re.sub(r"[^a-z0-9]+", "-", title.split("|")[0].lower().replace("'", "")).strip("-")
    s = re.split(r"-(?:png|svg|digital-download)(?:-|$)", s)[0]
    if len(s) > n: s = s[: n + 1].rsplit("-", 1)[0]
    return s or slugify(title, n)


def etsy_filename(slug: str, suffix: str) -> str:
    """Etsy: 3-70 chars, letters/numbers/hyphens/underscores/periods only."""
    name = f"{slug}{suffix}"
    if len(name) > 70:
        name = slug[: 70 - len(suffix)].strip("-") + suffix
    name = re.sub(r"[^A-Za-z0-9._-]", "-", name)
    return name if len(name) >= 3 else f"design{suffix}"


def design_statuses() -> dict:
    """{variant_id: status} as BENCH last wrote it. A variant that is not in the file reads as None: not approved."""
    p = QUEUE / "03-designs.json"
    designs = json.loads(p.read_text()).get("designs", []) if p.exists() else []
    return {v.get("variant_id"): v.get("status") for d in designs for v in d.get("variants", [])}


def stale_drafts(published: list[dict], statuses: dict) -> list[dict]:
    """Records with a listing on Etsy whose design is no longer approved. Old per-concept records have no variant to check."""
    return [p for p in published if p.get("listing_id") and p.get("variant_id") and statuses.get(p["variant_id"]) not in APPROVED]


def dark_reason(files: dict) -> str:
    """rev18: why this design's file is held by the dark-background check, or "". Taken from the card as STUDIO wrote it; a file with no
    check on record (made before STUDIO rev11, or by typeset) is measured here. A bundle is not measured: its designs are."""
    b = files.get("bundle") or {}
    if b.get("kind") == "set" and files.get("print_png"):                        # rev31 (audit Low 3): a set's illustrations are sold too
        for p in sorted((OUT / files["print_png"]).parent.glob("illustrations/[0-9]*.png")):
            if not p.name.endswith("-preview.png"):
                why = darkcheck.held({"dark_check": darkcheck.check(p)})
                if why: return f"illustration {p.name}: {why}"
    if files.get("bundle") or files.get("dark_check"):
        return darkcheck.held(files)
    src = files.get("transparent_png") or files.get("print_png")
    if not src or not (OUT / src).exists():
        return ""
    return darkcheck.held({"dark_check": darkcheck.check(OUT / src)})


def do_publish(limit: int | None, variant: str | None = None):
    e = env_read()
    shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    lp = QUEUE / "05-listings.json"
    data = json.loads(lp.read_text())
    pub_path = QUEUE / "07-published.json"
    pub = json.loads(pub_path.read_text()) if pub_path.exists() else {"generated": None, "published": []}
    by_variant = {p.get("variant_id"): p for p in pub["published"] if p.get("variant_id")}
    todo = [l for l in data["listings"] if l.get("status") == "ready" and l.get("variant_id") and l.get("files")
            and not by_variant.get(l["variant_id"], {}).get("complete")]
    if variant:                                               # rev14
        todo = [l for l in todo if l["variant_id"] == variant]
        if not todo:
            sys.exit(f"{variant}: no ready listing with files that isn't already a complete draft")
    statuses = design_statuses()
    held = [l for l in todo if statuses.get(l["variant_id"]) not in APPROVED]
    todo = [l for l in todo if l not in held]
    for l in held:
        print(f"  {l['variant_id']}\n    HELD: design is {statuses.get(l['variant_id'])}, not approved")
    p03b = QUEUE / "03-designs.json"                          # rev35: the brand boundary, before anything else is looked at
    owner = {v.get("variant_id"): (d, v) for d in (json.loads(p03b.read_text()).get("designs", []) if p03b.exists() else []) for v in d.get("variants", [])}
    walled = {}
    for l in todo:
        d_, v_ = owner.get(l["variant_id"], (None, None))
        why = brand.held(l, d_, card=v_, as_files=l.get("digital", True), for_herald=True)
        if why:
            walled[l["variant_id"]] = why; print(f"  {l['variant_id']}\n    HELD: {why}")
    todo = [l for l in todo if l["variant_id"] not in walled]
    p03 = QUEUE / "03-designs.json"                           # rev18: the dark-background check, on the card's files as they are now
    whole = {v.get("variant_id"): v for d in (json.loads(p03.read_text()).get("designs", []) if p03.exists() else []) for v in d.get("variants", [])}
    cards = {k: v.get("files") or {} for k, v in whole.items()}
    dark = {}; remade = set(); seen_fail = {}
    same = lambda f: {k: v for k, v in (f or {}).items() if k not in ("dark_check", "card", "mockups", "mockup_alts", "deck_at")}   # rev22: a card is not a remake; rev24: nor a mock-up
    for l in todo:
        if cards.get(l["variant_id"]) and same(cards[l["variant_id"]]) != same(l["files"]):   # rev19: the copy was written for other files
            remade.add(l["variant_id"])
            print(f"  {l['variant_id']}\n    HELD: the design's files were remade after this copy was written. Rewrite it: scribe.py --redo --variant {l['variant_id']}")
            continue
        why = dark_reason(cards.get(l["variant_id"]) or l["files"])
        if why:
            dark[l["variant_id"]] = why
            print(f"  {l['variant_id']}\n    HELD: {why}. Look at it on dark, then release it (studio.py dark-ok {l['variant_id']}) or remake the file")
            continue
        why = visionhold.held(whole.get(l["variant_id"]))                       # rev33
        if why:
            seen_fail[l["variant_id"]] = why
            print(f"  {l['variant_id']}\n    HELD: {why}. Look at it, then release it (vision.py ok {l['variant_id']}) or reject the design")
    ctx = listing_rules.Context()                                              # rev20: the listing rules, on the record
    ruled = {}
    for l in todo:
        if l["variant_id"] in dark or l["variant_id"] in remade or l["variant_id"] in seen_fail:
            continue
        broken = ctx.validate(l)
        if broken:
            ruled[l["variant_id"]] = broken
            print(f"  {l['variant_id']}\n    HELD by the listing rules: " + "; ".join(broken))
    todo = [l for l in todo if l["variant_id"] not in dark and l["variant_id"] not in remade and l["variant_id"] not in ruled and l["variant_id"] not in seen_fail]
    stale = len(stale_drafts(pub["published"], statuses))
    stale_note = f" {stale} older draft(s) for designs no longer approved: herald.py stale." if stale else ""
    if limit:
        todo = todo[:limit]
    if not todo:
        print(f"nothing ready to publish, {len(held)} held, {len(walled)} held by the brand boundary, {len(dark)} held by the dark-background check, {len(seen_fail)} held by the vision check, {len(remade)} held for new copy, {len(ruled)} held by the listing rules (approve designs, run studio.py files, then scribe.py).{stale_note}"); return
    try:
        taxonomy_id_for(True)   # fail early, before any draft is created
    except RuntimeError as err:
        sys.exit(str(err))

    def save():
        pub["generated"] = datetime.now().isoformat(timespec="minutes"); queuefile.save_records(pub_path, pub)

    skipped = failed = late = late_ruled = 0
    with client() as c:
        for L in todo:
            now = design_statuses().get(L["variant_id"])      # BENCH may have decided since the run started
            if now not in APPROVED:
                print(f"  {L['variant_id']}\n    HELD: design is {now}, not approved"); late += 1; continue
            price = ctx.price(L)                                              # rev20: the ladder; validate() held any listing it does not cover
            files = dict(L["files"]); slug = slugify(L["title"])
            if (cards.get(L["variant_id"]) or {}).get("card"):                 # rev22: the card lives on the design card
                files["card"] = cards[L["variant_id"]]["card"]
            if (cards.get(L["variant_id"]) or {}).get("mockups"):              # rev24: so do the mock-ups
                files["mockups"] = cards[L["variant_id"]]["mockups"]; files["mockup_alts"] = cards[L["variant_id"]].get("mockup_alts") or []   # rev27
            if L.get("digital") is not True:
                print(f"  {L['variant_id']}\n    SKIP physical listing: digital only until the physical line starts"); skipped += 1; continue
            broken = ctx.validate(L)                                          # rev31: again, now that tonight's earlier drafts count for R7
            if broken:
                ruled[L["variant_id"]] = broken; late_ruled += 1
                print(f"  {L['variant_id']}\n    HELD by the listing rules: " + "; ".join(broken)); continue
            rec = by_variant.get(L["variant_id"])
            if rec and rec.get("failed"):
                rec.pop("failed", None); rec.pop("error", None)   # retry
            try:
                publish_one(c, shop_id, L, price, files, slug, rec, pub, by_variant, save)
                ctx.add_live(L)
            except Exception as e:
                if (by_variant.get(L["variant_id"]) or {}).get("listing_id"): ctx.add_live(L)
                failed += 1
                rec = by_variant.get(L["variant_id"]) or {"variant_id": L["variant_id"], "concept_id": L["concept_id"], "marketplaces": ["etsy"], "complete": False}
                rec["failed"] = True; rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"; rec["failed_at"] = datetime.now().isoformat(timespec="seconds")
                if rec not in pub["published"]: pub["published"].append(rec)
                by_variant[L["variant_id"]] = rec; save()
                print(f"    FAILED (will retry next run): {rec['error'][:200]}")
    made = len(todo) - skipped - failed - late - late_ruled
    print(f"done — {made} draft(s) complete, {skipped} skipped (physical), {len(held) + late} held (design not approved), {len(walled)} held (brand boundary), {len(dark)} held (white on dark), {len(seen_fail)} held (vision check), {len(remade)} held (files newer than the copy), {len(ruled)} held (listing rules), {failed} failed. Shop Manager > Listings > Drafts. Nothing was activated.{stale_note}")
    if made:
        print(f"NEEDS YOU: on each of the {made} new draft(s), set \"How is this digital content created?\" = With an AI generator in the Etsy editor before publishing (the API has no field for it).")


PAIR_FILES = (("svg", "-back-light-shirts.svg"), ("print_png", "-back-light-shirts.png"), ("dark_svg", "-back-dark-shirts.svg"),
              ("dark_png", "-back-dark-shirts.png"), ("chest_svg", "-front-chest-light-shirts.svg"), ("chest_png", "-front-chest-light-shirts.png"),
              ("chest_dark_svg", "-front-chest-dark-shirts.svg"), ("chest_dark_png", "-front-chest-dark-shirts.png"))   # rev23


def is_pair(files: dict) -> bool:
    """rev23: a streetwear design with a dark-shirt version and/or a front chest print (TYPESET rev4)."""
    return bool(files.get("dark_png") or files.get("chest_png"))


def svg_zip(files: dict, fname: str, variant_id: str) -> Path:
    """rev17: one zip with the listing's SVG files and a copy of its PNG, built when the draft is made (Etsy takes no loose .svg)."""
    import zipfile
    out = OUT / "listing-files" / variant_id; out.mkdir(parents=True, exist_ok=True)
    z = out / f"{fname}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        if is_pair(files):                                               # rev23: all eight files of a streetwear pair
            for key, tail in PAIR_FILES:
                if files.get(key): zf.write(OUT / files[key], f"{fname}{tail}")
            return z
        for key, tail in (("svg", ".svg"), ("cut_svg", "-cut-file.svg"), ("cut_1color_svg", "-cut-file-1-color.svg"), ("print_png", f"-{files.get('print_px')}px.png")):
            if files.get(key): zf.write(OUT / files[key], f"{fname}{tail}")
    return z


def find_lost_draft(c, shop_id, title, since_iso, pages=5):
    """rev31: a draft with this exact title created at or after `since_iso` (minus a minute), from the shop's own drafts; None if none."""
    since = datetime.fromisoformat(since_iso).timestamp() - 60
    want = html.unescape(title).strip()
    for page in range(pages):
        r = c.get(f"/shops/{shop_id}/listings", params={"state": "draft", "limit": 100, "offset": 100 * page}); r.raise_for_status()
        res = r.json().get("results", [])
        for l in res:
            if html.unescape(l.get("title") or "").strip() == want and (l.get("created_timestamp") or l.get("creation_timestamp") or 0) >= since:
                return l
        if len(res) < 100: break
    return None


def planned_uploads(L: dict, files: dict, fname: str) -> list:
    """rev31: the (path, buyer name) files this listing uploads, worked out before the draft is made (Etsy allows 5)."""
    uploads = []
    if not L.get("digital", True):
        uploads = []                                  # physical: no digital files on the listing
    elif files.get("bundle") and files["bundle"].get("kind") != "set":    # rev17: a bundle is its zip file(s), nothing else; rev26: a set also ships the design
        zs = files["bundle"]["zips"]
        uploads = [(OUT / z, Path(z).name) for z in zs]                   # typeset names them for the buyer: christmas-bundle-21-designs.zip
    elif any(files.get(k) for k in ("svg", "cut_svg", "cut_1color_svg")):   # rev17: the SVG files travel in one zip
        uploads.append((svg_zip(files, fname, L["variant_id"]), etsy_filename(fname, ".zip")))
    if (files.get("bundle") or {}).get("kind") == "set":                  # rev26: the set's zip of illustrations, after the design's own zip
        uploads += [(OUT / z, Path(z).name) for z in files["bundle"]["zips"]]
    if L.get("digital", True) and files.get("print_png") and (not files.get("bundle") or files["bundle"].get("kind") == "set"):
        tail = "-back-light-shirts" if is_pair(files) else ""                 # rev23
        uploads.append((OUT / files["print_png"], etsy_filename(fname, f"{tail}-{files.get('print_px')}px.png")))
    if L.get("digital", True) and files.get("dark_png") and not files.get("bundle"):   # rev23: the dark-shirt back print, loose too
        uploads.append((OUT / files["dark_png"], etsy_filename(fname, f"-back-dark-shirts-{files.get('print_px')}px.png")))
    if L.get("digital", True) and files.get("transparent_png") and not files.get("bundle"):
        uploads.append((OUT / files["transparent_png"], etsy_filename(fname, "-transparent.png")))
    return uploads


MAX_LISTING_FILES = 5                                                          # Etsy: 5 digital files per listing (help article 115015628347)


def publish_one(c, shop_id, L, price, files, slug, rec, pub, by_variant, save):
    if L.get("digital", True):                                                   # rev31 (audit Low 6): before anything is made on Etsy
        n = len(planned_uploads(L, files, file_slug(L["title"])))
        if n > MAX_LISTING_FILES:
            raise RuntimeError(f"this listing would need {n} files; Etsy allows {MAX_LISTING_FILES}. Nothing was created")
    found = None
    if rec and not rec.get("listing_id") and rec.get("creating_at"):       # rev31: a create whose answer was lost: look on Etsy before making another
        found = find_lost_draft(c, shop_id, L["title"], rec["creating_at"])
        if found:
            print(f"  {L['variant_id']}\n    found the draft a lost answer left behind: {found['listing_id']}")
    if rec and rec.get("listing_id"):
        print(f"  {L['variant_id']}\n    resuming draft {rec['listing_id']} ({len(rec.get('images', []))} images, {len(rec.get('files', []))} files already up)")
    else:
        if not found:
            print(f"  {L['variant_id']}\n    draft: {L['title'][:80]}")
            if rec is None:
                rec = {"variant_id": L["variant_id"], "concept_id": L["concept_id"], "marketplaces": ["etsy"], "complete": False}
                pub["published"].append(rec); by_variant[L["variant_id"]] = rec
            rec["creating_at"] = datetime.now().astimezone().isoformat(timespec="seconds"); save()   # rev31: recorded BEFORE the create call
            res = create_draft(c, shop_id, L, price)
        else:
            res = found
        rec.update({"listing_id": res["listing_id"], "state": res.get("state"), "url": res.get("url"),
                    "published_at": datetime.now().isoformat(timespec="seconds"), "marketplaces": ["etsy"],
                    "images": rec.get("images") or [], "files": rec.get("files") or [], "skipped_files": rec.get("skipped_files") or [], "complete": False})
        rec.pop("creating_at", None)
        if rec not in pub["published"]: pub["published"].append(rec)
        by_variant[L["variant_id"]] = rec; save()                                   # recorded BEFORE any upload
        print(f"    listing_id={rec['listing_id']}  state={res.get('state')}")
    lid = rec["listing_id"]
    if not L.get("digital", True) and L.get("variations") and not rec.get("inventory"):
        inv = put_inventory(c, lid, taxonomy_id_for(False, L), L["variations"], int(env_read()["ETSY_READINESS_STATE_ID"]))
        rec["inventory"] = {"products": len(inv.get("products", [])), "at": datetime.now().isoformat(timespec="seconds")}; save()
        print(f"    variations: {rec['inventory']['products']} products ({' x '.join(L['variations']['axes'])})")
    have_img = {i["rank"] for i in rec.get("images", [])}
    for rank, (alt, path) in enumerate(listing_images(files, slug), start=1):
        if rank in have_img: continue
        im = upload_image(c, shop_id, lid, path, rank, f"{L['title'][:400]} ({alt})")
        rec["images"].append({"rank": rank, "listing_image_id": im.get("listing_image_id")}); save()
        print(f"    image {rank}: {path.name} -> {im.get('listing_image_id')}")
    uploads = planned_uploads(L, files, file_slug(L["title"]))
    have_files = {f["name"] for f in rec.get("files", [])}
    rank = len(rec.get("files", [])) + 1
    for path, name in uploads:
        if name in have_files: continue
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            rec["skipped_files"].append({"name": name, "bytes": size, "why": "over 20 MB Etsy limit"}); save()
            print(f"    SKIP {name}: {size/1048576:.1f} MB over the 20 MB limit"); continue
        fr = upload_file(c, shop_id, lid, path, name, rank)
        rec["files"].append({"rank": rank, "name": name, "listing_file_id": fr.get("listing_file_id"), "bytes": size}); save()
        print(f"    file {rank}: {name} ({size/1048576:.1f} MB) -> {fr.get('listing_file_id')}"); rank += 1
    if L.get("attributes") and "attributes" not in rec:
        try:
            rec["attributes"] = set_attributes(c, shop_id, lid, L["attributes"]); rec.pop("attributes_error", None); save()
            print(f"    attributes: {list(rec['attributes'])}")
        except (httpx.HTTPError, RuntimeError, ValueError) as err:      # the draft and its files are still good
            rec["attributes_error"] = str(err)[:300]; save()
            print(f"    attributes FAILED (herald.py attributes retries): {str(err)[:200]}")
    rec["complete"] = True; save()
    print(f"    {rec.get('url')}")


# ---------------------------------------------------------------- attributes
def attribute_bodies(attrs: dict) -> list[tuple[str, int, dict]]:
    """[(name, property_id, form body)]. Raises if a name or value is not on Etsy's list for the category."""
    table = {p["name"]: p for p in json.loads(PROPS_CACHE.read_text())["properties"]}
    out = []
    for name, vals in attrs.items():
        vals = [vals] if isinstance(vals, str) else vals
        ids = {v["name"]: v["value_id"] for v in table[name]["possible_values"]} if name in table else {}
        unknown = [v for v in vals if v not in ids]
        if unknown:
            raise ValueError(f"{name}: not on Etsy's list: {unknown}")
        out.append((name, table[name]["property_id"], {"value_ids": ",".join(str(ids[v]) for v in vals), "values": ",".join(vals)}))
    return out


def set_attributes(c: httpx.Client, shop_id: str, listing_id: int, attrs: dict) -> dict:
    """PUT each attribute, then read them back. Raises if Etsy does not hold what was sent."""
    sent = attribute_bodies(attrs)
    for name, pid, body in sent:
        r = c.put(f"/shops/{shop_id}/listings/{listing_id}/properties/{pid}", data=body)
        if r.status_code != 200:
            raise RuntimeError(f"{name}: {r.status_code} {r.text[:200]}")
    r = c.get(f"/shops/{shop_id}/listings/{listing_id}/properties"); r.raise_for_status()
    held = {p["property_id"]: p.get("values") or [] for p in r.json().get("results", [])}
    wrong = {name: held.get(pid) for name, pid, body in sent if sorted(held.get(pid) or []) != sorted(body["values"].split(","))}
    if wrong:
        raise RuntimeError(f"Etsy holds something else: {wrong}")
    return {name: body["values"].split(",") for name, pid, body in sent}


def do_attributes(args: list[str]):
    """Existing drafts. Dry run unless --apply. Without a variant_id, only approved designs that have no attributes yet."""
    apply = "--apply" in args
    only = next((a for a in args if not a.startswith("--")), None)
    listings = {l.get("variant_id"): l for l in json.loads((QUEUE / "05-listings.json").read_text())["listings"]}
    pub_path = QUEUE / "07-published.json"
    pub = json.loads(pub_path.read_text())
    statuses = design_statuses()
    todo = [p for p in pub["published"] if p.get("variant_id") and p.get("listing_id") and listings.get(p["variant_id"], {}).get("attributes")
            and "attributes" not in p and (p["variant_id"] == only if only else statuses.get(p["variant_id"]) in APPROVED)]
    if not apply:
        for p in todo:
            print(f"  listing {p['listing_id']}  {p['variant_id']}")
            for name, pid, body in attribute_bodies(listings[p["variant_id"]]["attributes"]):
                print(f"    PUT properties/{pid}  {name}: {body['values']}")
        print(f"dry run: {len(todo)} draft(s), nothing sent. --apply sends these.")
        return
    shop_id = env_read().get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    ok = 0
    with client() as c:
        for p in todo:
            try:
                p["attributes"] = set_attributes(c, shop_id, p["listing_id"], listings[p["variant_id"]]["attributes"])
                p.pop("attributes_error", None); ok += 1
                print(f"  listing {p['listing_id']}  OK  {p['attributes']}")
            except (httpx.HTTPError, RuntimeError, ValueError) as err:
                p["attributes_error"] = str(err)[:300]
                print(f"  listing {p['listing_id']}  FAILED  {str(err)[:300]}")
            queuefile.save_records(pub_path, pub)
    print(f"{ok} of {len(todo)} draft(s) have their attributes.")


def do_attr_cache():
    """Refresh the cached attribute lists from Etsy. Read-only on Etsy."""
    tax = taxonomy_id_for(True)
    with client() as c:
        r = c.get(f"/seller-taxonomy/nodes/{tax}/properties"); r.raise_for_status()
    keep = [{"property_id": p["property_id"], "name": p["name"], "is_required": p["is_required"], "is_multivalued": p["is_multivalued"], "max_values_allowed": p["max_values_allowed"],
             "possible_values": [{"value_id": v["value_id"], "name": v["name"]} for v in p["possible_values"]]}
            for p in r.json()["results"] if p.get("supports_attributes") and p.get("possible_values")]
    PROPS_CACHE.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "taxonomy_id": tax, "properties": keep}, indent=1))
    print(f"{len(keep)} attributes for category {tax} -> {PROPS_CACHE}")


# ---------------------------------------------------------------- stale
def upload_image_at(c: httpx.Client, shop_id: str, listing_id: int, path: Path, rank: int, alt: str) -> dict:
    """rev25: uploadListingImage with overwrite=true: replaces the image at this rank (or adds one when the rank is free)."""
    with open(path, "rb") as f:
        r = c.post(f"/shops/{shop_id}/listings/{listing_id}/images",
                   files={"image": (path.name, f, "image/jpeg")}, data={"rank": str(rank), "overwrite": "true", "alt_text": alt[:500]})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"image upload failed {r.status_code}: {r.text[:300]}")
    return r.json()


def do_update(args: list[str]):
    """rev25: bring existing Etsy drafts in line with their (rewritten) copy: title, description, tags, section, ladder price, photos.
    Dry run unless --apply. Only drafts; approved designs; copy that passes the listing rules."""
    apply = "--apply" in args
    set_live = "--set-live" in args                                             # rev26
    variant = args[args.index("--variant") + 1] if "--variant" in args else None
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    listings = {l.get("variant_id"): l for l in json.loads((QUEUE / "05-listings.json").read_text())["listings"] if l.get("variant_id")}
    pub_path = QUEUE / "07-published.json"; pub = json.loads(pub_path.read_text())
    recs = [p for p in pub["published"] if p.get("listing_id") and p.get("complete") and p.get("variant_id") in listings
            and (variant is None or p["variant_id"] == variant)]
    statuses = design_statuses()
    p03 = QUEUE / "03-designs.json"
    cards = {v.get("variant_id"): v.get("files") or {} for d in json.loads(p03.read_text()).get("designs", []) for v in d.get("variants", [])}
    ctx = listing_rules.Context()
    save = lambda: queuefile.save_records(pub_path, pub)
    n_ok = n_held = n_same = 0
    with client() as c:
        for p in recs:
            L = listings[p["variant_id"]]; lid = p["listing_id"]
            r = c.get(f"/listings/{lid}")
            if r.status_code != 200:
                print(f"  {lid}: getListing {r.status_code}; skipped"); continue
            cur = r.json()
            is_set = ((L.get("files") or {}).get("bundle") or {}).get("kind") == "set"   # rev26
            if cur.get("state") != "draft" and not (set_live and is_set and cur.get("state") == "active"):
                if variant: print(f"  {lid}: state {cur.get('state')}, not a draft: HERALD only updates drafts (an active framed set needs --set-live)")
                continue
            why = ([f"design is {statuses.get(p['variant_id'])}"] if statuses.get(p["variant_id"]) not in APPROVED else []) + \
                  ([] if L.get("status") == "ready" else [f"listing is {L.get('status')}"]) + ctx.validate(L) + \
                  [w for w in [brand.held(L, as_files=L.get("digital", True), for_herald=True)] if w]   # rev35
            if why:
                n_held += 1; print(f"  {lid} {p['variant_id']}\n    HELD: " + "; ".join(why)); continue
            price = listing_rules.ladder_price(listing_rules.design_count(L.get("files") or {}))
            inv = c.get(f"/listings/{lid}/inventory"); inv.raise_for_status(); inv = inv.json()
            cur_prices = sorted({o["price"]["amount"] / o["price"]["divisor"] for pr in inv["products"] for o in pr["offerings"]})
            sid = section_id(c, shop_id, L)
            files = {**(L.get("files") or {}), **{k: v for k, v in (cards.get(p["variant_id"]) or {}).items() if k in ("card", "mockups", "mockup_alts")}}
            want = {"title": L["title"], "description": L["description"], "tags": list(L["tags"][:13]), "shop_section_id": sid}
            un = lambda v: [html.unescape(x) for x in v] if isinstance(v, list) else (html.unescape(v) if isinstance(v, str) else v)   # rev25b: Etsy returns ' as &#39;
            diff = [k for k in want if (sorted(un(cur.get(k) or [])) != sorted(want[k]) if k == "tags" else un(cur.get(k)) != want[k])]
            price_diff = cur_prices != [round(float(price), 2)]
            imgs = c.get(f"/listings/{lid}/images"); imgs.raise_for_status(); imgs = imgs.json().get("results", [])
            if cur.get("state") == "active" and {i["listing_image_id"] for i in imgs} != {i["listing_image_id"] for i in p.get("images") or []}:   # rev26
                n_held += 1; print(f"  {lid} {p['variant_id']}\n    HELD: photos on this active listing are not all HERALD's own"); continue
            fl = c.get(f"/shops/{shop_id}/listings/{lid}/files"); fl.raise_for_status(); have_f = {x.get("filename") for x in fl.json().get("results", [])}   # rev26
            add_zips = [z for z in ((L.get("files") or {}).get("bundle") or {}).get("zips", []) if is_set and Path(z).name not in have_f]
            std = listing_images(files, p["variant_id"]) if files.get("card") else []        # rev25b: the standard photo set
            has_card = bool(std) and len(imgs) < len(std)                                 # replace photos only when the listing has fewer
            if not diff and not price_diff and not has_card and not add_zips:
                n_same += 1; continue
            print(f"  {lid} {p['variant_id']}")
            for k in diff:
                if k == "description":
                    print(f"    description: {len(cur.get(k) or '')} -> {len(want[k])} characters")
                else:
                    print(f"    {k}: {cur.get(k)!r}\n      -> {want[k]!r}")
            if price_diff: print(f"    price: {cur_prices} -> {price}")
            shots = std if has_card else []
            if shots: print(f"    photos: {len(imgs)} now -> {', '.join(a for a, _ in shots)} at ranks 1-{len(shots)}")
            if add_zips: print(f"    files: add {', '.join(Path(z).name for z in add_zips)} (keeps {sorted(have_f)})")
            if not apply:
                n_ok += 1; continue
            p["before_update"] = {"files": sorted(have_f), "at": datetime.now().isoformat(timespec="seconds"), "title": cur.get("title"), "description": cur.get("description"),
                                  "tags": cur.get("tags"), "shop_section_id": cur.get("shop_section_id"), "prices": cur_prices,
                                  "images": [{"listing_image_id": i["listing_image_id"], "rank": i["rank"]} for i in imgs]}
            p["update_ok"] = False; save()                                  # the before-values are on disk BEFORE any write
            if diff:
                body = {"title": want["title"], "description": want["description"], "tags": ",".join(want["tags"])}
                if sid: body["shop_section_id"] = sid
                u = c.patch(f"/shops/{shop_id}/listings/{lid}", data=body)
                if u.status_code != 200:
                    print(f"    updateListing FAILED {u.status_code}: {u.text[:300]}"); continue
            if price_diff:
                prods = [{"sku": pr.get("sku") or "", "property_values": [{k: v for k, v in pv.items() if k in ("property_id", "property_name", "scale_id", "value_ids", "values")} for pv in pr.get("property_values") or []],
                          "offerings": [{"price": round(float(price), 2), "quantity": o["quantity"], "is_enabled": o["is_enabled"], "readiness_state_id": o.get("readiness_state_id")}
                                        for o in pr["offerings"] if not o.get("is_deleted")]} for pr in inv["products"] if not pr.get("is_deleted")]
                body = {"products": prods, **{k: inv.get(k) or [] for k in ("price_on_property", "quantity_on_property", "sku_on_property", "readiness_state_on_property")}}
                u = c.put(f"/listings/{lid}/inventory", json=body)
                if u.status_code not in (200, 201):
                    print(f"    updateListingInventory FAILED {u.status_code}: {u.text[:300]}"); continue
            new_imgs = []
            for rank, (alt, path) in enumerate(shots, start=1):
                res = upload_image_at(c, shop_id, lid, path, rank, f"{L['title'][:80]} — {alt}")
                new_imgs.append({"rank": rank, "listing_image_id": res.get("listing_image_id")})
            for i, z in enumerate(add_zips):                                     # rev26: adds only; nothing is deleted
                res = upload_file(c, shop_id, lid, OUT / z, Path(z).name, len(have_f) + 1 + i)
                p.setdefault("files", []).append({"name": Path(z).name, "listing_file_id": res.get("listing_file_id"), "bytes": (OUT / z).stat().st_size})
            if shots:
                p["images"] = new_imgs; p["card_uploaded"] = True
            p["update_ok"] = True; p["updated_at"] = datetime.now().isoformat(timespec="seconds"); save()
            n_ok += 1; print("    updated")
    print(f"done — {n_ok} draft(s) {'updated' if apply else 'would be updated (dry run; --apply sends)'}, {n_same} already match, {n_held} held. "
          "HERALD only updates drafts and never activates a listing.")


def do_live_photos(args: list[str]):
    """rev28: the standard photo set on ACTIVE listings. Photos only; dry run unless --apply."""
    apply = "--apply" in args
    variant = args[args.index("--variant") + 1] if "--variant" in args else None
    skip = set(args[args.index("--skip") + 1].split(",")) if "--skip" in args else set()      # designs Hov or Claude held back after looking at their photos
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    pub_path = QUEUE / "07-published.json"; pub = json.loads(pub_path.read_text())
    cards = {v.get("variant_id"): v.get("files") or {} for d in json.loads((QUEUE / "03-designs.json").read_text()).get("designs", []) for v in d.get("variants", [])}
    statuses = design_statuses(); save = lambda: queuefile.save_records(pub_path, pub)
    n_ok = n_held = n_same = n_fail = 0
    with client() as c:
        for p in pub["published"]:
            lid = p.get("listing_id"); vid = p.get("variant_id")
            if not lid or (variant and vid != variant) or vid in skip or p.get("etsy_state") != "active" or not (cards.get(vid) or {}).get("deck_at") or not (cards.get(vid) or {}).get("mockups"):
                continue
            cur = c.get(f"/listings/{lid}"); cur.raise_for_status(); cur = cur.json()
            if cur.get("state") != "active":
                print(f"  {lid}: state {cur.get('state')}, skipped"); continue
            imgs = c.get(f"/listings/{lid}/images"); imgs.raise_for_status(); imgs = imgs.json().get("results", [])
            why = ([f"design is {statuses.get(vid)}"] if statuses.get(vid) not in APPROVED else []) + \
                  (["a photo on Etsy is not HERALD's own"] if {i["listing_image_id"] for i in imgs} - {i.get("listing_image_id") for i in p.get("images") or []} else [])
            if why:
                n_held += 1; print(f"  {lid} {vid}\n    HELD: " + "; ".join(why)); continue
            shots = listing_images(cards[vid], vid)
            if len(imgs) >= len(shots):
                n_same += 1; continue
            print(f"  {lid} {vid}\n    photos: {len(imgs)} now -> {len(shots)}: {', '.join(a for a, _ in shots)}", flush=True)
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


BARE_PHOTO = re.compile(r"(?:— |\()(on white|on charcoal|design \d+|light and dark shirt versions, front and back)\)?\s*$")


def do_band_photos(args: list[str]):
    """rev29: put the protective band on the bare-design photos of existing listings. Only those photos change, each at its own rank. Dry run unless --apply."""
    apply, redo = "--apply" in args, "--redo" in args
    variant = args[args.index("--variant") + 1] if "--variant" in args else None
    e = env_read(); shop_id = e.get("ETSY_SHOP_ID") or sys.exit("run whoami first")
    pub_path = QUEUE / "07-published.json"; pub = json.loads(pub_path.read_text())
    cards = {v.get("variant_id"): v.get("files") or {} for d in json.loads((QUEUE / "03-designs.json").read_text()).get("designs", []) for v in d.get("variants", [])}
    save = lambda: queuefile.save_records(pub_path, pub)
    n_ok = n_held = n_same = n_fail = n_photos = 0
    with client() as c:
        for p in pub["published"]:
            lid, vid = p.get("listing_id"), p.get("variant_id")
            if not lid or (variant and vid != variant) or p.get("etsy_state") not in ("active", "draft", "inactive"):
                continue
            f = cards.get(vid) or {}; b = f.get("bundle") or {}; is_set = b.get("kind") == "set"; collage = bool(b) and not is_set
            if p.get("etsy_state") == "inactive" and not is_set:             # Hov's deactivated duplicates are not on view
                continue
            if p.get("band_ok") and not redo:
                n_same += 1; continue
            cur = c.get(f"/listings/{lid}"); cur.raise_for_status(); cur = cur.json()
            if cur.get("state") not in ("active", "draft", "inactive"):
                print(f"  {lid}: state {cur.get('state')}, skipped"); continue
            imgs = c.get(f"/listings/{lid}/images"); imgs.raise_for_status(); imgs = sorted(imgs.json().get("results", []), key=lambda i: i["rank"])
            why = ["a photo on Etsy is not HERALD's own"] if {i["listing_image_id"] for i in imgs} - {i.get("listing_image_id") for i in p.get("images") or []} else []
            if not why:
                try:
                    shots = dict(listing_images(f, vid))
                except Exception as ex:
                    why = [f"photos could not be built: {type(ex).__name__}: {str(ex)[:120]}"]
            todo = []
            if not why:
                for i in imgs:
                    alt = html.unescape(i.get("alt_text") or ""); m = BARE_PHOTO.search(alt)
                    if not m or (collage and m[1].startswith("on ")):
                        continue
                    if m[1] not in shots:
                        why.append(f"no photo built for {m[1]!r}"); continue
                    todo.append((i["rank"], m[1], shots[m[1]], alt))
                if not todo and not why:
                    why.append("no bare photo found by its alt text")
            if why:
                n_held += 1; print(f"  {lid} {vid}\n    HELD: " + "; ".join(why), flush=True); continue
            print(f"  {lid} [{cur.get('state')}] {vid}\n    band on: " + ", ".join(f"{r}:{n}" for r, n, _, _ in todo), flush=True)
            n_photos += len(todo)
            if not apply:
                n_ok += 1; continue
            p["before_band"] = {"at": datetime.now().isoformat(timespec="seconds"), "images": [{"listing_image_id": i["listing_image_id"], "rank": i["rank"], "alt_text": i.get("alt_text")} for i in imgs]}
            p["band_ok"] = False; save()                                     # the before-values are on disk BEFORE any write
            try:
                for rank, _, path, alt in todo:
                    upload_image_at(c, shop_id, lid, path, rank, alt)
                p["band_ok"] = True; p["band_at"] = datetime.now().isoformat(timespec="seconds"); n_ok += 1; print("    updated", flush=True)
            except Exception as ex:
                n_fail += 1; print(f"    FAILED: {type(ex).__name__}: {str(ex)[:200]}", flush=True)
            now_imgs = c.get(f"/listings/{lid}/images"); now_imgs.raise_for_status()
            p["images"] = [{"rank": i["rank"], "listing_image_id": i["listing_image_id"]} for i in now_imgs.json().get("results", [])]; save()
    print(f"done — {n_ok} listing(s) {'updated' if apply else 'would be updated (dry run; --apply sends)'}, {n_photos} photo(s), {n_same} already banded, {n_held} held, {n_fail} failed. Photos only.")


def do_states():
    """rev21: refresh etsy_state on every record that has a listing_id. One GET per listing; nothing is written to Etsy."""
    pub_path = QUEUE / "07-published.json"
    pub = json.loads(pub_path.read_text())
    recs = [p for p in pub["published"] if p.get("listing_id")]
    counts = {}
    with client() as c:
        for p in recs:
            r = c.get(f"/listings/{p['listing_id']}")
            if r.status_code not in (200, 404):                                  # rev30: an error is not a listing state; the last known state stays
                counts[f"HTTP {r.status_code}"] = counts.get(f"HTTP {r.status_code}", 0) + 1
                if r.status_code == 429:
                    print(f"Etsy rate limit reached ({r.headers.get('x-remaining-today')} calls left today, retry after {r.headers.get('retry-after')} s); stopping, known states kept.", flush=True); break
                continue
            state = r.json().get("state") if r.status_code == 200 else "gone"
            p["etsy_state"] = state; p["state_checked_at"] = datetime.now().isoformat(timespec="seconds")
            counts[state] = counts.get(state, 0) + 1
    pub["generated"] = datetime.now().isoformat(timespec="minutes"); queuefile.save_records(pub_path, pub)
    print(f"{len(recs)} listing(s) checked on Etsy: {counts} -> {pub_path}")


def do_stale():
    """Read-only, from the local queue files: no API call and no .env. The state shown is the one recorded at draft time."""
    pp = QUEUE / "07-published.json"
    published = json.loads(pp.read_text())["published"] if pp.exists() else []
    statuses = design_statuses()
    rows = stale_drafts(published, statuses)
    for p in rows:
        print(f"  listing {p['listing_id']}  state {p.get('state')}  design {statuses.get(p['variant_id'])}  {p['variant_id']}\n    {p.get('url')}")
    old = sum(1 for p in published if p.get("listing_id") and not p.get("variant_id"))
    print(f"{len(rows)} draft(s) for designs no longer approved; {old} older per-concept draft(s) have no design to check. HERALD never deletes: Shop Manager > Listings > Drafts.")


# ---------------------------------------------------------------- stats
def do_stats():
    import etsyreads                                                            # rev31: config etsy_reads.own_shop_stats
    etsyreads.require("own_shop_stats", "herald stats")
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
    if cmd in ("publish", "test") and any(x in sys.argv for x in ("--dry-run", "--dry", "-n")):   # rev34: publish has NO dry run; a dry-run flag was once ignored and drafts were made for real (2026-11-12)
        sys.exit("refused: `herald.py publish` has no dry run and would create real Etsy drafts. Use `python3 agents/listing_rules.py` to see what would be held.")
    if cmd in ("publish", "test", "states") or (cmd in ("update", "attributes", "live-photos", "band-photos") and "--apply" in sys.argv):   # queuefile rev3
        queuefile.hold_records(QUEUE, f"herald {cmd}")
    {"auth": do_auth, "sections": do_sections, "whoami": do_whoami, "test": lambda: do_publish(1), "taxonomy": lambda: do_taxonomy(sys.argv[2:]),
     "publish": lambda: do_publish(int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else None, sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else None), "stats": do_stats, "setup-physical": do_setup_physical, "partners": do_partners,
     "properties": lambda: do_properties(sys.argv[2:]), "ship": lambda: do_ship(sys.argv[2:]), "carriers": do_carriers, "stale": do_stale, "states": do_states, "band-photos": lambda: do_band_photos(sys.argv[2:]), "live-photos": lambda: do_live_photos(sys.argv[2:]), "update": lambda: do_update(sys.argv[2:]), "attributes": lambda: do_attributes(sys.argv[2:]), "attr-cache": do_attr_cache}.get(cmd, lambda: print(__doc__))()
