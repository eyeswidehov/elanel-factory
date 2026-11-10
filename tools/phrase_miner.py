#!/usr/bin/env python3
# phrase_miner.py rev2 - 2026-11-01 05:40 PST
# rev2: HTML entities decoded; blank brands / print methods / digital-SEO words stripped; every candidate list is judged by the
#       local LLM (llama-server) — only phrases someone would WEAR as the words of a design survive. llama-server must be up.
#       --show prints every kept and dropped phrase so Hov can audit the filter.
# Fills seeds/phrases/<niche>.txt with wearable phrases that recur across live Etsy listing titles.
# Read-only against Etsy (GET /listings/active, api key only). For every concept in queue/01-concepts.json (default: approved),
# titles are split on separators (, | - • :), product/format words are trimmed off segment ends ("Bride Squad Shirt" -> "Bride Squad"),
# and a segment is kept only if: 2–5 words, not a search tag of the concept, no banned product word left inside, not a WARDEN
# blocklist hit, and it appears in titles from >= 3 DIFFERENT shops (common phrases, never one seller's original line).
# Hov's own lines (everything above the "# --- mined" marker) are preserved verbatim; only the mined section is rewritten.
# Usage: python3 tools/phrase_miner.py [--statuses approved,hov_star] [--niche wedding] [--min-shops 3] [--per-niche 40] [--dry-run]
import os, re, sys, json, time, argparse, collections, html
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import etsyreads                                                   # 2026-11-09: held unless config etsy_reads.competitor_search is on
etsyreads.require("competitor_search", "phrase_miner")
from warden import BLOCKLIST, check_text, load_blocklist          # same blocklist WARDEN uses

def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
load_env()
H = {"x-api-key": f"{os.environ['ETSY_KEYSTRING']}:{os.environ['ETSY_SHARED_SECRET']}"}
URL = "https://openapi.etsy.com/v3/application/listings/active"

PRODUCT = set("""hat hats cap caps shirt shirts tee tees t-shirt tshirt sweatshirt sweatshirts hoodie hoodies crewneck crewnecks
trucker snapback beanie onesie bodysuit svg svgs png pngs dtf pdf jpg eps dxf bundle bundles pack clipart design designs custom personalized personalised template file files
sublimation cricut cut printable digital download instant transfer transfers mockup sticker stickers decal tumbler mug gift gifts
idea ideas for her him women womens men mens unisex kids youth toddler adult size sizes matching set
comfort colors gildan bella canvas next level dtg embroidered embroidery print printed screen vinyl htv
lifetime access commercial use license instant social media editable canva digital name names text""".split())
FILLER = set("a an the and or of for with to in on my your our".split())
SEP = re.compile(r"\s*(?:,|\||•|·|–|—| - |:|/)\s*")
WORD = re.compile(r"[A-Za-z0-9&']+")

def segments(title):
    title = html.unescape(html.unescape(title or "")).replace("\u2019", "'")
    for seg in SEP.split(title):
        seg = re.sub(r"\b(?:crew\s+neck|t\s+shirt|clip\s+art|cut\s+file|png\s+file|gift\s+idea)s?\b", " ", seg, flags=re.I)   # two-word product names
        words = WORD.findall(seg)
        while words and (words[-1].lower() in PRODUCT or words[-1].lower() in FILLER):   # trim product tail
            words.pop()
        while words and (words[0].lower() in PRODUCT or words[0].lower() in FILLER):     # trim product head
            words.pop(0)
        if 2 <= len(words) <= 5 and not any(w.lower() in PRODUCT for w in words):
            yield " ".join(words)

LLM_URL = os.environ.get("LLM_BASE_URL", "http://localhost:8080/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.6-35b-a3b")
JUDGE = """You pick the words that go ON a t-shirt, hat, sticker or print design. You are given candidate phrases mined from Etsy
listing titles in the niche "{niche}". KEEP a phrase only if a buyer would wear or display those exact words as the text of a
design: a saying, a joke, an identity line, a slogan, a group name (e.g. "Bride Squad", "Mom Life", "Killing Them With Kindness",
"Will You Be My Bridesmaid"). DROP anything that describes a product, style or category instead of being the text itself:
style words ("Retro Holiday", "Western Graphic", "Funny Gym", "Distressed Vintage"), occasions/categories ("Wedding Party",
"Mothers Day", "Hen Party", "Bridesmaid Proposal Box"), audiences ("Dog Lover", "Cat Lover", "Pet Lover"), brands, file or
print terms, and placeholders. When unsure, DROP. Return JSON only: {{"keep": ["exact phrase", ...]}} using the phrases exactly as given."""

def judge(niche, cands):
    if not cands: return []
    body = {"model": LLM_MODEL, "temperature": 0.1, "max_tokens": 2000, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": JUDGE.format(niche=niche)},
                         {"role": "user", "content": json.dumps({"candidates": cands})}]}
    r = requests.post(f"{LLM_URL}/chat/completions", json=body, timeout=300); r.raise_for_status()
    txt = (r.json()["choices"][0]["message"].get("content") or "").strip()
    try: keep = json.loads(re.sub(r"^```(?:json)?|```$", "", txt).strip()).get("keep", [])
    except Exception: keep = []
    allowed = {c.lower(): c for c in cands}
    return [allowed[k.lower()] for k in keep if isinstance(k, str) and k.lower() in allowed]

def fetch_titles(q):
    r = requests.get(URL, params={"keywords": q, "limit": 100, "sort_on": "score"}, headers=H, timeout=30)
    if r.status_code != 200:
        print(f"  '{q}': HTTP {r.status_code} {r.text[:100]}"); return []
    return [(l.get("title") or "", l.get("shop_id")) for l in r.json().get("results", [])]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--statuses", default="approved,hov_star")
    ap.add_argument("--niche", default="")
    ap.add_argument("--min-shops", type=int, default=3)
    ap.add_argument("--per-niche", type=int, default=40)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--show", action="store_true", help="print every kept and dropped phrase")
    ap.add_argument("--candidates", type=int, default=80, help="most-shared candidates sent to the judge per niche")
    a = ap.parse_args()
    entries = load_blocklist(BLOCKLIST)
    try: requests.get(f"{LLM_URL}/models", timeout=3).raise_for_status()
    except Exception: sys.exit(f"llama-server not reachable at {LLM_URL}; the phrase judge needs it. systemctl --user start llama-server")
    q = json.load(open(ROOT / "queue" / "01-concepts.json"))["queue"]
    want = set(a.statuses.split(","))
    concepts = [c for c in q if c.get("status") in want and (not a.niche or c.get("niche") == a.niche)]
    by_niche = collections.defaultdict(list)
    for c in concepts: by_niche[c.get("niche", "default")].append(c)
    outdir = ROOT / "seeds" / "phrases"; outdir.mkdir(parents=True, exist_ok=True)
    for niche, cs in sorted(by_niche.items()):
        shops = collections.defaultdict(set); display = {}
        tags = {t.lower() for c in cs for t in (c.get("tag_bank") or [])} | {c["keyword"].lower() for c in cs}
        for c in cs:
            for title, shop in fetch_titles(c["keyword"]):
                for s in segments(title):
                    key = s.lower()
                    if key in tags or check_text(s, entries):
                        continue
                    shops[key].add(shop); display.setdefault(key, s.title() if s.islower() or s.isupper() else s)
            time.sleep(0.6)
        ranked = sorted((k for k in shops if len(shops[k]) >= a.min_shops), key=lambda k: -len(shops[k]))[: a.candidates]
        cands = [display[k] for k in ranked]
        mined = judge(niche, cands)[: a.per_niche]
        if a.show:
            print(f"\n[{niche}] KEPT ({len(mined)}): " + " | ".join(mined))
            print(f"[{niche}] DROPPED ({len(cands)-len(mined)}): " + " | ".join(c for c in cands if c not in mined))
        f = outdir / f"{niche}-phrases.txt"
        old = outdir / f"{niche}.txt"
        if old.exists() and not f.exists(): old.rename(f)
        hov_part = []
        if f.exists():
            txt = f.read_text().split("\n# --- mined")[0].rstrip("\n").splitlines()
            hov_part = [l for l in txt if l.strip()]
        if not hov_part:
            hov_part = [f"# seeds/phrases/{niche}-phrases.txt — FORGE text bank — Hov's phrases go here, above the mined section.",
                        "# One phrase per line. Hov's lines are never overwritten. # lines ignored."]
        body = "\n".join(hov_part) + f"\n\n# --- mined {time.strftime('%Y-%m-%d %H:%M')} by tools/phrase_miner.py rev2 from {len(cs)} keyword(s); >= {a.min_shops} shops each; LLM-judged wearable; rewritten every run\n" + "\n".join(mined) + "\n"
        print(f"{niche:12} {len(cs):3} keywords -> {len(cands):3} candidates -> {len(mined):3} kept   " + " | ".join(mined[:8]))
        if not a.dry_run:
            f.write_text(body)
    if a.dry_run: print("dry run: nothing written")

if __name__ == "__main__":
    main()
