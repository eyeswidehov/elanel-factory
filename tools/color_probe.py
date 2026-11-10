#!/usr/bin/env python3
# color_probe.py rev3 - 2026-10-30 00:55 PDT - counts color words in live Etsy listing titles per blank style.
# Read-only: GET /listings/active, 100 per query, writes out/color-probe-<date>.csv. Nothing touches queue/.
# Delivered as a file because long heredoc pastes were being truncated in the terminal.
import os, re, csv, time, collections, requests, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "agents"))
import etsyreads                                                   # 2026-11-09: held unless config etsy_reads.competitor_search is on
etsyreads.require("competitor_search", "color_probe")
from dotenv import load_dotenv

load_dotenv()
KEY = f"{os.environ['ETSY_KEYSTRING']}:{os.environ['ETSY_SHARED_SECRET']}"
H = {"x-api-key": KEY}

STYLES = {
    "CC 1717 tee":         ["comfort colors 1717", "comfort colors shirt"],
    "Gildan 64000 tee":    ["gildan 64000", "gildan softstyle shirt"],
    "Gildan 5000 tee":     ["gildan 5000", "gildan heavy cotton shirt"],
    "CC 1566 crew":        ["comfort colors 1566", "comfort colors sweatshirt"],
    "Gildan 18000 crew":   ["gildan 18000", "gildan sweatshirt"],
    "Gildan 18500 hoodie": ["gildan 18500", "gildan hoodie"],
    "Richardson 112 cap":  ["richardson 112", "richardson 112 trucker hat"],
}

# multi-word colors first so "blue jean" is not also counted as "blue"
COLORS = [
    "blue jean", "chalky mint", "light pink", "sport grey", "sport gray", "dark heather", "military green",
    "forest green", "irish green", "light blue", "royal blue", "true navy", "washed denim", "dusty rose",
    "island reef", "flo blue", "heather grey", "heather gray", "loden",
    "black", "white", "ivory", "pepper", "grey", "gray", "sand", "sandstone", "navy", "butter", "seafoam",
    "watermelon", "grape", "moss", "crimson", "yam", "banana", "lagoon", "terracotta", "orchid", "violet",
    "blossom", "pink", "red", "maroon", "burgundy", "olive", "khaki", "tan", "cream", "oatmeal", "charcoal",
    "ash", "brown", "chocolate", "mustard", "gold", "orange", "purple", "lavender", "mint", "sage", "teal",
    "royal", "denim", "berry", "bay", "hemp", "granite", "pistachio", "peachy", "melon", "crunchberry",
    "topaz", "mauve", "rust", "cardinal", "coral", "natural", "heather",
]
PAT = re.compile(r"\b(" + "|".join(re.escape(c) for c in COLORS) + r")\b", re.I)


def fetch(q):
    r = requests.get(
        "https://openapi.etsy.com/v3/application/listings/active",
        params={"keywords": q, "limit": 100, "sort_on": "score"},
        headers=H, timeout=30,
    )
    if r.status_code != 200:
        print(f"  '{q}': HTTP {r.status_code} {r.text[:120]}")
        return []
    return r.json().get("results", [])


rows = []
for style, queries in STYLES.items():
    seen, garment, mock = set(), collections.Counter(), collections.Counter()
    for q in queries:
        for l in fetch(q):
            lid = l.get("listing_id")
            if lid in seen:
                continue
            seen.add(lid)
            title = (l.get("title") or "").lower()
            is_mock = "mockup" in title or "mock up" in title or "mock-up" in title
            found = {m.lower() for m in PAT.findall(title)}
            found = {("grey" if f in ("gray", "sport gray", "heather gray") else f) for f in found}
            (mock if is_mock else garment).update(found)
        time.sleep(0.6)
    print(f"\n{style}: {len(seen)} listings")
    print("  garment listings, top colors:", ", ".join(f"{c} {n}" for c, n in garment.most_common(10)) or "none")
    print("  mockup listings,  top colors:", ", ".join(f"{c} {n}" for c, n in mock.most_common(10)) or "none")
    for c, n in garment.most_common():
        rows.append([style, "garment", c, n])
    for c, n in mock.most_common():
        rows.append([style, "mockup", c, n])

out = f"out/color-probe-{time.strftime('%Y-%m-%d-%H%M')}.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["style", "listing_kind", "color", "listings"])
    w.writerows(rows)
print("\nwrote", out)
