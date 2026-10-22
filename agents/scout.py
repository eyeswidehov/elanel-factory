#!/usr/bin/env python3
"""
scout-rev2-2026-10-21.py
Elanel Agent Factory — SCOUT (Agent 1: Demand)
Created: 2026-10-19 08:00 PDT (rev1)  ·  Revised: 2026-10-21 23:10 PDT (rev2)
rev2: Seller-App auth (keystring:shared_secret), .env in factory root, writes queue/01-concepts.json

Reads live Etsy marketplace data through the official Open API v3 (api-key only,
no OAuth, no scraping) and scores niches by demand vs. supply. Output is a ranked
niche report plus a concept queue that Agents 2 and 3 consume.

What it measures per seed keyword:
  supply        total active listings matching the keyword (count from the API)
  fav_velocity  median favorites-per-day across the top listings (demand signal)
  digital_share fraction of top listings that are instant downloads
  price_median  median price of top listings
  opportunity   fav_velocity * 1000 / log(supply)  -> higher = more demand per unit of competition
  tags          most common tags across top listings (your listing tag bank)

Usage:
  ETSY_KEYSTRING and ETSY_SHARED_SECRET in ~/elanel-factory/.env  (Seller App auth = keystring:secret)
  python3 agents/scout.py --seeds seeds.txt
  python3 agents/scout.py --seeds seeds.txt --top 100 --expand 2

  seeds.txt = one keyword phrase per line, e.g.
      dtf transfer ready to press
      western boutique svg bundle
      gym motivation printable wall art

  --expand N  snowballs: after scoring the seeds, takes the top N tags from each
              high-opportunity seed and scores those too (one extra round).

Outputs:
  out/demand-<date>.csv       one row per keyword, ranked by opportunity
  out/demand-<date>.json      same plus per-keyword tag banks and sample listings
  queue/01-concepts.json      the concept queue WARDEN reads next

Deps:  pip install requests --break-system-packages
Rate limits (Etsy): 10 req/sec, 10,000 req/day. This script stays well under both.
"""

import argparse
import csv
import json
import math
import os
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests

API = "https://openapi.etsy.com/v3/application"
UA = "ElanelFactory/1.0"
ROOT = Path(__file__).resolve().parent.parent      # ~/elanel-factory
OUT = ROOT / "out"
QUEUE = ROOT / "queue"


# ---------------------------------------------------------------- key
def load_key() -> str:
    """Seller App auth: x-api-key = keystring:shared_secret. Both read from ROOT/.env (or env vars)."""
    vals = {}
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
    key = os.environ.get("ETSY_KEYSTRING") or vals.get("ETSY_KEYSTRING")
    sec = os.environ.get("ETSY_SHARED_SECRET") or vals.get("ETSY_SHARED_SECRET")
    if not key:
        sys.exit("No ETSY_KEYSTRING in .env")
    if not sec:
        sys.exit("No ETSY_SHARED_SECRET in .env (Seller Apps need both)")
    return f"{key}:{sec}"


def session(key: str) -> requests.Session:
    s = requests.Session()
    s.headers.update({"x-api-key": key, "User-Agent": UA})
    return s


def ping(s: requests.Session):
    r = s.get(f"{API}/openapi-ping", timeout=15)
    if r.status_code != 200:
        sys.exit(f"Key not active yet (HTTP {r.status_code}): {r.text[:200]}")
    print(f"key OK — application_id {r.json().get('application_id')}")


# ---------------------------------------------------------------- pull
def search(s: requests.Session, keyword: str, limit: int):
    """Top listings by Etsy's own relevance score, plus total match count."""
    rows, offset, total = [], 0, None
    while len(rows) < limit and offset < 100:
        page = min(100, limit - len(rows))
        r = s.get(f"{API}/listings/active",
                  params={"keywords": keyword, "sort_on": "score", "limit": page, "offset": offset},
                  timeout=30)
        if r.status_code == 429:
            time.sleep(2); continue
        r.raise_for_status()
        data = r.json()
        total = data.get("count", total)
        batch = data.get("results", [])
        if not batch:
            break
        rows.extend(batch)
        offset += page
        time.sleep(0.15)  # ~6 req/s ceiling, under Etsy's 10
    return rows, (total or 0)


# ---------------------------------------------------------------- score
def days_live(listing) -> float:
    ts = listing.get("original_creation_timestamp") or listing.get("created_timestamp") or 0
    age = (datetime.now(timezone.utc).timestamp() - ts) / 86400
    return max(age, 1.0)


def score_keyword(keyword: str, rows, supply: int):
    if not rows:
        return None
    velocities = [l.get("num_favorers", 0) / days_live(l) for l in rows]
    prices = []
    for l in rows:
        p = l.get("price") or {}
        if p.get("amount") and p.get("divisor"):
            prices.append(p["amount"] / p["divisor"])
    digital = sum(1 for l in rows if l.get("listing_type") == "download")
    tags = Counter(t.lower() for l in rows for t in (l.get("tags") or []))
    fav_velocity = statistics.median(velocities)
    opportunity = fav_velocity * 1000 / max(math.log(supply + 2), 1)
    return {
        "keyword": keyword,
        "supply": supply,
        "sampled": len(rows),
        "fav_velocity": round(fav_velocity, 4),
        "digital_share": round(digital / len(rows), 2),
        "price_median": round(statistics.median(prices), 2) if prices else None,
        "opportunity": round(opportunity, 2),
        "tags": [t for t, _ in tags.most_common(25)],
        "samples": [
            {"listing_id": l.get("listing_id"), "title": l.get("title"),
             "favorers": l.get("num_favorers"), "days_live": round(days_live(l)),
             "type": l.get("listing_type"), "url": l.get("url")}
            for l in sorted(rows, key=lambda x: x.get("num_favorers", 0), reverse=True)[:5]
        ],
    }


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", required=True, help="text file, one keyword per line")
    ap.add_argument("--top", type=int, default=100, help="listings sampled per keyword (max 200)")
    ap.add_argument("--expand", type=int, default=0, help="snowball: score top N tags from each strong seed")
    ap.add_argument("--min-opportunity", type=float, default=0.0, help="floor for the concept queue")
    args = ap.parse_args()

    key = load_key()
    s = session(key)
    ping(s)

    seeds = [ln.strip() for ln in Path(args.seeds).read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    OUT.mkdir(exist_ok=True); QUEUE.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d")

    results, seen = [], set()

    def run_round(keywords, label):
        for kw in keywords:
            k = kw.lower()
            if k in seen:
                continue
            seen.add(k)
            rows, supply = search(s, kw, min(args.top, 100))
            sc = score_keyword(kw, rows, supply)
            if sc:
                sc["round"] = label
                results.append(sc)
                print(f"  {sc['opportunity']:8.2f}  supply={supply:>7}  fav/day={sc['fav_velocity']:.3f}  digital={sc['digital_share']:.2f}  {kw}")

    print(f"\nround 1: {len(seeds)} seeds")
    run_round(seeds, "seed")

    if args.expand:
        strong = sorted(results, key=lambda x: x["opportunity"], reverse=True)[: max(3, len(results) // 3)]
        expansions = []
        for r in strong:
            expansions += [t for t in r["tags"][: args.expand] if t not in seen]
        print(f"\nround 2 (expand): {len(expansions)} tag-derived keywords")
        run_round(expansions, "expand")

    results.sort(key=lambda x: x["opportunity"], reverse=True)

    # ---- write
    csv_path = OUT / f"demand-{stamp}.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["opportunity", "keyword", "round", "supply", "fav_velocity", "digital_share", "price_median", "top_tags"])
        for r in results:
            w.writerow([r["opportunity"], r["keyword"], r["round"], r["supply"], r["fav_velocity"],
                        r["digital_share"], r["price_median"], " | ".join(r["tags"][:10])])

    json_path = OUT / f"demand-{stamp}.json"
    json_path.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "results": results}, indent=2))

    queue = [
        {"concept_id": f"{stamp}-{i:03d}", "keyword": r["keyword"], "opportunity": r["opportunity"],
         "price_target": r["price_median"], "digital": r["digital_share"] >= 0.5, "tag_bank": r["tags"],
         "niche": "default", "status": "pending_trademark"}
        for i, r in enumerate(results, 1) if r["opportunity"] >= args.min_opportunity
    ]
    q_path = QUEUE / "01-concepts.json"
    q_path.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "queue": queue}, indent=2))

    print(f"\nwrote {csv_path}, {json_path}, {q_path}  ({len(results)} keywords, {len(queue)} queued)")
    print("Read opportunity as demand-per-unit-of-competition. High supply + low fav_velocity = saturated; skip.")


if __name__ == "__main__":
    main()
