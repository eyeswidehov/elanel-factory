#!/usr/bin/env python3
# patch_scout_products.py rev1 - 2026-10-30 13:45 PDT
# Adds catalog-based product classification to agents/scout.py (SCOUT rev5).
#  - new function classify_products(keyword, digital) reading catalog/products.yaml + catalog/garments.yaml
#  - one line after the merge loop stamps c["products"] on every concept in the queue, every run
# Touches nothing else: status, reasons, note, warden, digital are untouched. Idempotent: refuses to patch twice.
import sys, shutil, difflib, py_compile, json, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCOUT = ROOT / "agents" / "scout.py"
src = SCOUT.read_text()

if "def classify_products(" in src:
    print("scout.py already has classify_products; nothing to do"); sys.exit(0)

ANCHOR_DEF = "def merge_queue(existing: dict, results: list[dict], niche_of: dict, stamp: str, min_opp: float) -> tuple[dict, dict]:"
ANCHOR_SORT = '    existing["queue"].sort(key=lambda c: -(c.get("opportunity") or 0))'
for a in (ANCHOR_DEF, ANCHOR_SORT):
    n = src.count(a)
    if n != 1:
        print(f"anchor found {n} times, expected 1 -- not patching:\n  {a}"); sys.exit(1)

NEW_FUNC = '''import re as _re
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
    ["not_mine"] when a not_mine word matches; ["unclassified"] when nothing matches; ["no_catalog"] if the files are missing.
    Whole-word matching so 'shirt' does not match inside 'sweatshirt'. Derived data: recomputed every run, never kept on merge."""
    cat = _load_catalog()
    if not cat:
        return ["no_catalog"]
    classes, products, garments = cat
    k = (keyword or "").lower()
    def hit(words):
        return any(_re.search(r"\\b" + _re.escape(w.lower()) + r"\\b", k) for w in words)
    if hit(classes.get("not_mine", [])):
        return ["not_mine"]
    if digital:
        return [p for p, v in products.items() if v.get("digital")] or ["unclassified"]
    out = []
    for cls, words in classes.items():
        if cls == "not_mine" or not hit(words):
            continue
        out += [p for p, v in products.items() if garments.get(v.get("garment"), {}).get("class") == cls]
    return out or ["unclassified"]

'''
NEW_LINE = '    for c in existing["queue"]: c["products"] = classify_products(c.get("keyword", ""), bool(c.get("digital", True)))  # rev5: catalog classification, derived every run\n'

patched = src.replace(ANCHOR_DEF, NEW_FUNC + ANCHOR_DEF).replace(ANCHOR_SORT, NEW_LINE + ANCHOR_SORT)

bak = ROOT / "out" / f"scout.py.bak-{time.strftime('%Y-%m-%d-%H%M')}"
shutil.copy(SCOUT, bak)
SCOUT.write_text(patched)
try:
    py_compile.compile(str(SCOUT), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy(bak, SCOUT); print("compile failed, restored backup:\n", e); sys.exit(1)

print(f"backup: {bak}")
print("".join(difflib.unified_diff(src.splitlines(True), patched.splitlines(True), "scout.py (before)", "scout.py (after)", n=1)))

# read-only preview against the live queue
sys.path.insert(0, str(ROOT / "agents"))
import importlib; scout = importlib.import_module("scout")
q = json.load(open(ROOT / "queue" / "01-concepts.json"))["queue"]
from collections import Counter
summary = Counter()
print("\n=== preview (queue untouched) ===")
for c in q:
    p = scout.classify_products(c.get("keyword", ""), bool(c.get("digital", True)))
    tag = p[0] if p[0] in ("not_mine", "unclassified", "no_catalog") else f"{len(p)} products"
    summary[tag] += 1
    if tag != "unclassified" or True:
        print(f"  {str(c.get('status')):18} {str(c.get('niche')):10} {tag:12} {c.get('keyword')}")
print("\nsummary:", dict(summary))
print("next: python3 agents/scout.py --seeds seeds/ --expand 2   (stamps products on the real queue)")
