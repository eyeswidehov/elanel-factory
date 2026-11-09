#!/usr/bin/env python3
"""
scout-rev8-2026-11-09.py
Elanel Agent Factory — SCOUT (Agent 1: Demand)
Created: 2026-10-19 08:00 PDT (rev1)  ·  rev2 2026-10-21 23:10 PDT  ·  rev3 02:20 PDT  ·  rev4 2026-10-24 02:50 PDT
rev7 2026-11-03 PST — a merge keeps a concept's card `phrases`.
rev6 2026-11-02 23:15 PST — classify_products checks digital before not_mine: a digital file for a mug or porch sign is
  sellable; only the physical object is not Hov's. Those keywords were hidden in BENCH as NOT MINE.
rev4: TWO SCORES, because Hov chases both small uncontested keywords and big markets.
  opportunity = median fav/day * 1000 / log(supply)   demand per unit of competition; favors small supply (unchanged)
  demand      = top-quartile fav/day * 1000            how fast the WINNERS in this keyword earn favorites, supply ignored;
                                                       physical categories (40k-660k listings, median listing earns nothing)
                                                       stop reading as zero. BENCH shows both and sorts by either.
rev3:
  * MERGES into queue/01-concepts.json instead of overwriting it. A keyword already in the queue keeps its
    concept_id, status, decision reasons/note and WARDEN flags; its market numbers and tag bank are refreshed.
    New keywords get new ids. Nothing Hov decided is ever lost by scouting again.
  * SEED FOLDERS: --seeds seeds/hardgoods.txt  -> niche "hardgoods" on every concept it produces.
    --seeds seeds/  runs every .txt in the folder. seeds.txt (old) -> niche "default".
  * SUPPLY FLOOR (--min-supply, default 20): a keyword with fewer live listings than this is skipped; one lucky
    listing with 1 favorite/day would otherwise top the board.
  * TAG BANK CLEANING: tags that appear across most keywords in the run ("digital download", "instant download",
    "commercial use") are generic; they are kept aside as generic_tags and left out of tag_bank so FORGE and
    SCRIBE get the tags that define the niche.
  * Etsy caps offset+limit at 100 on /listings/active; --top is capped to 100 (rev2 patch, now in code).
  * out/demand-<date>-<HHMM>.csv/json so same-day runs don't overwrite each other.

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
  python3 agents/scout.py --seeds seeds/digital.txt
  python3 agents/scout.py --seeds seeds/ --expand 2        # every file in the folder, with tag snowball
  python3 agents/scout.py --seeds seeds/hardgoods.txt --min-supply 50
  python3 agents/scout.py --seeds seeds/digital.txt --dry-run   # score and print, do not touch the queue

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
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import update_json                  # 2026-11-01: 01-concepts.json merge under the shared lock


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
    limit = min(limit, 100)          # Etsy: offset + limit must be <= 100 on /listings/active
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
    vs = sorted(velocities, reverse=True)
    top_q = vs[: max(1, len(vs) // 4)]                       # top quartile of sampled listings
    top_velocity = statistics.mean(top_q)
    demand = top_velocity * 1000
    return {
        "keyword": keyword,
        "supply": supply,
        "sampled": len(rows),
        "fav_velocity": round(fav_velocity, 4),
        "top_velocity": round(top_velocity, 4),
        "demand": round(demand, 2),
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
def load_seed_files(arg: str) -> list[tuple[str, list[str]]]:
    """[(niche, [keywords])]. A folder = every .txt in it; a file = one niche named after the file."""
    p = Path(arg)
    files = sorted(p.glob("*.txt")) if p.is_dir() else [p]
    if not files:
        sys.exit(f"no seed files in {p}")
    out = []
    for f in files:
        if not f.exists():
            sys.exit(f"seed file not found: {f}")
        niche = "default" if f.stem == "seeds" else f.stem.lower()
        # 2026-11-01: a trailing " # note" is a comment, so an uncommented BORDERLINE line ("kw   # opp ...") searches just "kw"
        kws = [k for k in (ln.split(" #")[0].strip() for ln in f.read_text().splitlines() if not ln.startswith("#")) if k]
        out.append((niche, kws))
    return out


def clean_tag_banks(results: list[dict], share: float = 0.6) -> list[str]:
    """Tags present in >= share of all keyword tag banks are generic: pulled out of tag_bank into generic_tags."""
    if len(results) < 3:
        return []
    counts = Counter(t for r in results for t in set(r["tags"]))
    generic = {t for t, n in counts.items() if n / len(results) >= share}
    for r in results:
        kw = r["keyword"].lower()
        r["generic_tags"] = [t for t in r["tags"] if t in generic]
        r["tags"] = [t for t in r["tags"] if t not in generic and t != kw]
    return sorted(generic)


KEEP_ON_MERGE = ("concept_id", "status", "reasons", "note", "decided_at", "warden", "niche", "phrases")


import re as _re
import yaml as _yaml
from pathlib import Path as _Path

_CATALOG = None
def _load_catalog():
    """catalog/products.yaml (keyword_classes, products) + catalog/garments.yaml (class per garment). None if absent."""
    global _CATALOG
    if _CATALOG is not None:
        return _CATALOG
    cat_dir = _Path(__file__).resolve().parent.parent / "catalog"
    try:
        products = _yaml.safe_load(open(cat_dir / "products.yaml"))
        garments = _yaml.safe_load(open(cat_dir / "garments.yaml"))
    except FileNotFoundError:
        _CATALOG = False
        return _CATALOG
    _CATALOG = (products.get("keyword_classes", {}), products.get("products", {}), garments.get("garments", {}))
    return _CATALOG

def classify_products(keyword: str, digital: bool) -> list[str]:
    """Product keys from catalog/products.yaml that this keyword can be made as.
    Digital keywords get the digital products. Otherwise ["not_mine"] when a not_mine word matches; ["unclassified"] when nothing matches; ["no_catalog"] if the files are missing.
    Whole-word matching so 'shirt' does not match inside 'sweatshirt'. Derived data: recomputed every run, never kept on merge."""
    cat = _load_catalog()
    if not cat:
        return ["no_catalog"]
    classes, products, garments = cat
    k = (keyword or "").lower()
    def hit(words):
        return any(_re.search(r"\b" + _re.escape(w.lower()) + r"s?\b", k) for w in words)
    if digital:                                            # rev6: before not_mine; the file is the product, not the object
        return [p for p, v in products.items() if v.get("digital")] or ["unclassified"]
    if hit(classes.get("not_mine", [])):
        return ["not_mine"]
    out = []
    for cls, words in classes.items():
        if cls == "not_mine" or not hit(words):
            continue
        out += [p for p, v in products.items() if garments.get(v.get("garment"), {}).get("class") == cls]
    return out or ["unclassified"]

def merge_queue(existing: dict, results: list[dict], niche_of: dict, stamp: str, min_opp: float) -> tuple[dict, dict]:
    """Merge scored keywords into the queue. Decided concepts keep everything Hov and WARDEN wrote."""
    by_kw = {c["keyword"].lower(): c for c in existing.get("queue", [])}
    today = [c["concept_id"] for c in existing.get("queue", []) if c["concept_id"].startswith(stamp + "-")]
    n = max([int(c.split("-")[-1]) for c in today] + [0])
    stats = {"new": 0, "refreshed": 0, "kept_decided": 0, "below_floor": 0}
    now = datetime.now().isoformat(timespec="minutes")
    for r in results:
        if r["opportunity"] < min_opp:
            stats["below_floor"] += 1; continue
        k = r["keyword"].lower()
        fresh = {"keyword": r["keyword"], "opportunity": r["opportunity"], "demand": r["demand"], "supply": r["supply"], "fav_velocity": r["fav_velocity"], "top_velocity": r["top_velocity"],
                 "price_target": r["price_median"], "digital_share": r["digital_share"], "tag_bank": r["tags"],
                 "generic_tags": r.get("generic_tags", []), "round": r["round"], "last_scouted": now}
        c = by_kw.get(k)
        if c:
            decided = c.get("status") not in (None, "pending_trademark")
            # refresh market numbers; union the tag bank (old first, keep order); never touch decisions
            old_tags = c.get("tag_bank") or []
            fresh["tag_bank"] = old_tags + [t for t in r["tags"] if t not in old_tags]
            fresh["tag_bank"] = fresh["tag_bank"][:40]
            for key in KEEP_ON_MERGE:
                if key in c: fresh[key] = c[key]
            if decided:
                fresh["digital"] = c.get("digital", r["digital_share"] >= 0.5); stats["kept_decided"] += 1
            else:
                fresh["digital"] = r["digital_share"] >= 0.5; stats["refreshed"] += 1
            if "first_scouted" in c: fresh["first_scouted"] = c["first_scouted"]
            c.clear(); c.update(fresh)
        else:
            n += 1
            fresh.update({"concept_id": f"{stamp}-{n:03d}", "digital": r["digital_share"] >= 0.5,
                          "niche": niche_of.get(k, "default"), "status": "pending_trademark", "first_scouted": now})
            existing.setdefault("queue", []).append(fresh); by_kw[k] = fresh; stats["new"] += 1
    for c in existing["queue"]: c["products"] = classify_products(c.get("keyword", ""), bool(c.get("digital", True)))  # rev5: catalog classification, derived every run
    existing["queue"].sort(key=lambda c: -(c.get("opportunity") or 0))
    existing["generated"] = now
    return existing, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", required=True, help="a seed file (niche = file name) or a folder of seed files")
    ap.add_argument("--top", type=int, default=100, help="listings sampled per keyword (Etsy caps at 100)")
    ap.add_argument("--expand", type=int, default=0, help="snowball: score top N tags from each strong seed")
    ap.add_argument("--min-opportunity", type=float, default=0.0, help="floor for the concept queue")
    ap.add_argument("--min-supply", type=int, default=20, help="skip keywords with fewer live listings than this")
    ap.add_argument("--dry-run", action="store_true", help="score and print only; do not write the queue")
    args = ap.parse_args()

    if not (_yaml.safe_load((Path(__file__).resolve().parent.parent / "config/factory.yaml").read_text()).get("scout") or {}).get("enabled"):   # rev8
        print("SCOUT is held: config scout.enabled is false (Hov 2026-11-09, waiting on Etsy's written answer about the API terms). Nothing was sent to Etsy."); return

    key = load_key()
    s = session(key)
    ping(s)

    seed_sets = load_seed_files(args.seeds)
    OUT.mkdir(exist_ok=True); QUEUE.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d")
    hhmm = datetime.now().strftime("%H%M")

    results, seen, niche_of = [], set(), {}

    def run_round(keywords, label, niche):
        for kw in keywords:
            k = kw.lower()
            if k in seen:
                continue
            seen.add(k); niche_of[k] = niche
            rows, supply = search(s, kw, args.top)
            if supply < args.min_supply:
                print(f"  {'skip':>8}  supply={supply:>7}  below floor {args.min_supply}  {kw}"); continue
            sc = score_keyword(kw, rows, supply)
            if sc:
                sc["round"] = label; sc["niche"] = niche
                results.append(sc)
                print(f"  opp {sc['opportunity']:7.2f}  demand {sc['demand']:7.1f}  supply={supply:>7}  digital={sc['digital_share']:.2f}  {kw}")

    for niche, kws in seed_sets:
        print(f"\nround 1 [{niche}]: {len(kws)} seeds")
        run_round(kws, "seed", niche)

    if args.expand:
        strong = sorted(results, key=lambda x: x["opportunity"], reverse=True)[: max(3, len(results) // 3)]
        expansions = []
        for r in strong:
            expansions += [(t, r["niche"]) for t in r["tags"][: args.expand] if t not in seen]
        print(f"\nround 2 (expand): {len(expansions)} tag-derived keywords")
        for t, niche in expansions:
            run_round([t], "expand", niche)

    results.sort(key=lambda x: x["opportunity"], reverse=True)
    generic = clean_tag_banks(results)
    if generic:
        print(f"\ngeneric tags set aside (in {int(0.6*100)}%+ of keywords): {', '.join(generic[:12])}{' ...' if len(generic) > 12 else ''}")

    # ---- write
    csv_path = OUT / f"demand-{stamp}-{hhmm}.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["opportunity", "demand", "keyword", "niche", "round", "supply", "fav_velocity", "top_velocity", "digital_share", "price_median", "top_tags"])
        for r in results:
            w.writerow([r["opportunity"], r["demand"], r["keyword"], r["niche"], r["round"], r["supply"], r["fav_velocity"], r["top_velocity"],
                        r["digital_share"], r["price_median"], " | ".join(r["tags"][:10])])

    json_path = OUT / f"demand-{stamp}-{hhmm}.json"
    json_path.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="minutes"), "results": results}, indent=2))

    if args.dry_run:
        print(f"\ndry run: wrote {csv_path} and {json_path}; queue untouched ({len(results)} keywords scored)"); return

    q_path = QUEUE / "01-concepts.json"
    box = {}

    def apply(existing):                                   # 2026-11-01: merge under the shared lock (BENCH decides concurrently)
        box["before"] = len(existing.get("queue", []))
        merged, box["stats"] = merge_queue(existing, results, niche_of, stamp, args.min_opportunity)
        return merged

    merged = update_json(q_path, {"generated": None, "queue": []}, apply)
    before, stats = box["before"], box["stats"]

    print(f"\nwrote {csv_path}, {json_path}")
    print(f"queue: {before} -> {len(merged['queue'])} concepts  (+{stats['new']} new, {stats['refreshed']} refreshed, {stats['kept_decided']} decided & kept, {stats['below_floor']} below opportunity floor)")
    print("next: python3 agents/warden.py   (flags the new ones), then BENCH /")
    print("Read opportunity as demand-per-unit-of-competition. High supply + low fav_velocity = saturated; skip.")


if __name__ == "__main__":
    main()
