#!/usr/bin/env python3
# laser_log.py rev1 - 2026-11-01 12:45 PST
# Passive evidence log for the laser-engraver (xTool) investment case. Reads SCOUT result files that already exist
# (out/demand-*.json); makes no Etsy calls of its own. Appends every keyword that looks laser-producible to
# investor/laser-demand.csv, one row per (keyword, run), never duplicating a row already there.
#   laser-producible = the keyword names a laser product (cake topper, acrylic, engraved, wood sign, leather patch, ...)
#                      OR at least 2 of the run's sample top listings have a laser material/process in their title.
# Usage: python3 tools/laser_log.py [out/demand-2026-11-01-1159.json ...]   (no args = every out/demand-*.json)
import sys, csv, json, re, html
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "investor" / "laser-demand.csv"
KW = re.compile(r"\b(cake toppers?|toppers?|acrylic|engraved|engraving|laser|wood(en)? signs?|wood|leather patch(es)?|"
                r"keychains?|ornaments?|coasters?|slate|cutting boards?|door hangers?|proposal box(es)?|"
                r"ring box(es)?|flasks?|plaques?|place cards?)\b", re.I)          # not bare "sign": printable templates matched
MAX_SUPPLY = 1_000_000                                                          # 'svg', 'digital download': generic, not a product
TITLE = re.compile(r"\b(acrylic|engraved|engraving|laser|wood|wooden|leather patch|cake topper|etched|walnut|bamboo|"
                   r"plywood|mirror acrylic|slate)\b", re.I)
COLS = ["measured", "run_file", "keyword", "niche", "laser_fit", "how_matched", "supply", "price_median_usd",
        "demand", "opportunity", "fav_velocity", "digital_share", "laser_titles_in_sample", "example_listing"]

def rows_from(path: Path):
    d = json.loads(path.read_text())
    measured = (d.get("generated") or "")[:16]
    for r in d.get("results", []):
        kw = r.get("keyword", "")
        samples = r.get("samples") or []
        lt = [s for s in samples if TITLE.search(html.unescape(s.get("title") or ""))]
        by_kw = bool(KW.search(kw))
        if (not by_kw and len(lt) < 2) or (r.get("supply") or 0) > MAX_SUPPLY:
            continue
        digital = r.get("digital_share") or 0
        fit = "file for laser owners (digital)" if digital >= 0.6 else "physical laser product"
        ex = (lt or samples or [{}])[0]
        yield {"measured": measured, "run_file": path.name, "keyword": kw, "niche": r.get("niche", ""), "laser_fit": fit,
               "how_matched": "keyword" if by_kw else "listing titles", "supply": r.get("supply"),
               "price_median_usd": r.get("price_median"), "demand": r.get("demand"), "opportunity": r.get("opportunity"),
               "fav_velocity": r.get("fav_velocity"), "digital_share": digital,
               "laser_titles_in_sample": f"{len(lt)}/{len(samples)}",
               "example_listing": f"{html.unescape(ex.get('title') or '')[:90]} {ex.get('url') or ''}".strip()}

def main():
    files = [Path(a) for a in sys.argv[1:]] or sorted((ROOT / "out").glob("demand-*.json"))
    LOG.parent.mkdir(exist_ok=True)
    have = set()
    if LOG.exists():
        with open(LOG) as f:
            have = {(r["keyword"], r["run_file"]) for r in csv.DictReader(f)}
    new = [r for p in files for r in rows_from(p) if (r["keyword"], r["run_file"]) not in have]
    write_header = not LOG.exists()
    with open(LOG, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if write_header: w.writeheader()
        w.writerows(new)
    print(f"{len(new)} new row(s) -> {LOG.relative_to(ROOT)} ({len(files)} run file(s) read)")
    for r in sorted(new, key=lambda r: -(r["demand"] or 0))[:15]:
        print(f"  {r['keyword']:34} {r['laser_fit']:32} demand {r['demand']:>8} supply {r['supply']:>8} ${r['price_median_usd']}")

if __name__ == "__main__":
    main()
