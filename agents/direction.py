"""
agents/direction.py rev1 — 2026-11-12 PST — "What to make", the second half of BENCH /control (Hov 2026-11-12: "i need to know how to direct
the factory to create exactly what is popular. i feel like a lot of these designs ... are just being churned out with no regard for the
reference feeds"; "include the what to make section").

Per niche with a word file, read from the factory's own files at request time:
  words      where the niche's words came from (the files' own header notes), how many lines there are, how many have never been made
  refs       every image in refs/<niche>/: built into a layout or art style (found by its file name in layouts/*.yaml, or Hov's mark),
             or still waiting; Hov marks each Build / Skip in config/reference-register.json
  finds      what Hov pasted in as trending (research/inbox/<niche>-hov-<date>.txt); ALMANAC reads them, MUSE turns them into lines
  ideas      MUSE's lines waiting for a yes or no (queue/08-proposals.json); "Add approved lines" writes approved phrases into the niche's
             phrase list below its "# --- mined" line, where TYPESET takes main phrases from (backup first)
  shop       views and favourites of the niche's live listings from the last weekly read of the shop's own stats (out/stats/weekly-*.json),
             summed by layout and by colorway: what is earning attention. Traffic is small, so only big gaps mean anything.
Nothing here calls Etsy or any outside service.
"""
import json
import re
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEEDS = ROOT / "seeds"; REFS = ROOT / "refs"; OUT = ROOT / "out"; QUEUE = ROOT / "queue"
REGISTER = ROOT / "config" / "reference-register.json"
INBOX = ROOT / "research" / "inbox"
PROPOSALS = QUEUE / "08-proposals.json"
import os as _os
SCRATCH = Path(_os.environ["CONTROL_SCRATCH_DIR"]) if _os.environ.get("CONTROL_SCRATCH_DIR") else None   # tests: writes go to copies
if SCRATCH:
    for _src in (REGISTER, PROPOSALS):
        if _src.exists() and not (SCRATCH / _src.name).exists(): shutil.copy2(_src, SCRATCH / _src.name)
    REGISTER = SCRATCH / REGISTER.name; PROPOSALS = SCRATCH / PROPOSALS.name; INBOX = SCRATCH / "inbox"
IMG = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif"}

# What CLAUDE.md records about references that fed art styles or layouts without their file name in a layout file (2026-11-06).
KNOWN = {
    "christmas/IMG_5196.jpg": "art style doodle", "christmas/IMG_5197.jpg": "art style doodle", "christmas/IMG_5198.jpg": "art style doodle",
    "christmas/IMG_5199.jpg": "art style doodle", "christmas/IMG_5201.jpg": "art style midcentury", "christmas/IMG_5202.jpg": "art style kitsch",
    "christmas/IMG_5203.jpg": "art style kitsch", "christmas/IMG_5205.jpg": "art style kitsch",
    "christmas/christmas-bakery-reference.jpg": "layout sign (\"the bakery sign\", by its description)",
}


def now() -> str: return datetime.now().isoformat(timespec="seconds")


def _rel(p: Path) -> str:
    try: return str(p.relative_to(ROOT))
    except ValueError: return str(p)


def norm(s: str) -> str:
    s = s.split("|", 1)[1] if "|" in s else s
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]+", " ", s.lower().replace("’", "'"))).strip()


def niches() -> list[str]:
    return sorted(p.stem for p in (SEEDS / "typeset").glob("*.txt"))


def _check(niche: str):
    if niche not in niches(): raise ValueError("no word file for that niche")


# ---------------------------------------------------------------- words
def _sections(path: Path) -> dict[str, list[str]]:
    out = defaultdict(list); cur = "lines"
    if not path.exists(): return out
    for ln in path.read_text().splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            if s.startswith("# ---") and "mined" in s: cur = "mined"
            continue
        m = re.match(r"^\[([a-z_ ]+)(?::\s*([^\]]+))?\]$", s)
        if m: cur = m.group(1).strip(); continue
        out[cur].append(s)
    return out


def _notes(path: Path, n: int = 3) -> list[str]:
    if not path.exists(): return []
    return [l.lstrip("# ").strip() for l in path.read_text().splitlines()[:12] if l.startswith("#") and len(l) > 3][:n]


def _made() -> dict[str, set]:
    made = defaultdict(set)
    for f in (OUT / "typeset").glob("*/specs.json"):
        try:
            for d in json.loads(f.read_text()).get("designs", []):
                t = d.get("main") or " ".join(x for x in (d.get("part1"), d.get("part2")) if x) or d.get("title") or d.get("wordmark") or ""
                if t: made[d.get("niche") or ""].add(norm(t))
        except Exception:
            continue
    return made


def words(niche: str, made=None) -> dict:
    wf = SEEDS / "typeset" / f"{niche}.txt"; pf = SEEDS / "phrases" / f"{niche}-phrases.txt"
    w = _sections(wf); p = _sections(pf)
    mains = [x for k in ("main", "statement", "stack") for x in w.get(k, [])]
    phrases = p.get("lines", []) + p.get("mined", [])
    pool = []; seen = set()
    for x in mains + phrases:
        k = norm(x.replace(" / ", " "))
        if k and k not in seen: seen.add(k); pool.append(x)
    made = (made or _made()).get(niche, set())
    unused = [x for x in pool if norm(x.replace(" / ", " ")) not in made]
    return {"wordfile": str(wf.relative_to(ROOT)), "phrasefile": str(pf.relative_to(ROOT)) if pf.exists() else None,
            "wordfile_notes": _notes(wf), "phrasefile_notes": _notes(pf, 2),
            "counts": {"main_lines": len(mains), "phrase_list_hov": len(p.get("lines", [])), "phrase_list_mined": len(p.get("mined", [])),
                       "small_lines": sum(len(v) for k, v in w.items() if k in ("support", "subline", "micro", "tagline")),
                       "pool": len(pool), "made": len(pool) - len(unused), "never_made": len(unused)},
            "never_made_sample": unused[:12]}


# ---------------------------------------------------------------- references
def register() -> dict:
    return json.loads(REGISTER.read_text()) if REGISTER.exists() else {}


def refs(niche: str) -> list[dict]:
    d = REFS / niche
    if not d.is_dir(): return []
    lay = {p.stem: p.read_text() for p in (ROOT / "layouts").glob("*.yaml")}
    reg = register(); out = []
    for f in sorted(x for x in d.iterdir() if x.suffix.lower() in IMG):
        key = f"{niche}/{f.name}"
        hits = [n for n, t in lay.items() if f.stem in t]
        built = ("layout " + ", ".join(sorted(hits))) if hits else KNOWN.get(key)
        mark = reg.get(key) or {}
        status = mark.get("status") or ("built" if built else "waiting")
        out.append({"key": key, "url": f"/files/refs/{key}", "built": built, "status": status, "note": mark.get("note", ""), "at": mark.get("at"),
                    "kind": mark.get("kind")})                              # rev2: "graphic" = a text + graphic statement design (Hov 2026-11-12)
    return out


def mark_ref(key: str, status: str | None, note: str = "", by: str = "hov") -> dict:
    if status not in ("build", "skip", "built", None): raise ValueError("build, skip, built or clear")
    niche, _, name = key.partition("/")
    if not (REFS / niche / name).is_file() or "/" in name or ".." in key: raise ValueError("no such reference")
    from queuefile import update_json
    def f(d):
        kind = (d.get(key) or {}).get("kind")                              # rev2: clearing Build/Skip keeps the kind tag
        if status is None:
            if kind: d[key] = {"kind": kind, "kind_by": d[key].get("kind_by", by), "kind_at": d[key].get("kind_at")}
            else: d.pop(key, None)
        else: d[key] = {**({k: v for k, v in (d.get(key) or {}).items() if k.startswith("kind")}), "status": status, "note": note[:300], "by": by, "at": now()}
    update_json(REGISTER, {}, f)
    return register().get(key) or {"status": None}


KINDS = ("graphic",)                                                         # rev2: what kind of design a reference is


def mark_kind(key: str, kind: str | None, by: str = "hov") -> dict:
    """rev2 (Hov 2026-11-12: "Yes, add the tag"): tag a reference as a text + graphic statement design, or clear the tag. Build/Skip are untouched."""
    if kind not in KINDS + (None,): raise ValueError("graphic or clear")
    niche, _, name = key.partition("/")
    if not (REFS / niche / name).is_file() or "/" in name or ".." in key: raise ValueError("no such reference")
    from queuefile import update_json
    def f(d):
        e = dict(d.get(key) or {})
        for k in ("kind", "kind_by", "kind_at"): e.pop(k, None)
        if kind: e.update(kind=kind, kind_by=by, kind_at=now())
        if e: d[key] = e
        else: d.pop(key, None)
    update_json(REGISTER, {}, f)
    return register().get(key) or {}


def graphic_refs() -> list[str]:
    """Every reference tagged text + graphic, oldest tag first: the build order for the statement-graphics line."""
    reg = register()
    return [k for k, v in sorted(reg.items(), key=lambda kv: kv[1].get("kind_at") or "") if v.get("kind") == "graphic"]


# ---------------------------------------------------------------- finds
def finds(niche: str, n: int = 30) -> list[dict]:
    out = []
    for f in sorted(INBOX.glob(f"{niche}-*.txt")):
        for ln in f.read_text().splitlines():
            s = ln.strip()
            if s and not s.startswith("#"): out.append({"file": f.name, "text": s})
    return out[-n:][::-1]


def add_find(niche: str, text: str, source: str = "", by: str = "hov") -> int:
    _check(niche)
    lines = [re.sub(r"\s+", " ", l).strip(" -*\t") for l in (text or "").splitlines()]
    lines = [l[:300] for l in lines if l and not l.startswith("#")]
    if not lines: raise ValueError("nothing to add")
    if len(lines) > 50: raise ValueError("50 lines at a time")
    src = re.sub(r"[\r\n]+", " ", source or "").strip()[:80]
    INBOX.mkdir(parents=True, exist_ok=True)
    f = INBOX / f"{niche}-hov-{datetime.now():%Y-%m-%d}.txt"
    new = not f.exists()
    with f.open("a") as h:
        if new: h.write(f"# {niche} finds pasted by Hov on BENCH /control, {datetime.now():%Y-%m-%d}. One per line; ALMANAC reads them as Hov's notes.\n")
        h.write(f"# {now()}" + (f" from {src}" if src else "") + "\n")
        for l in lines: h.write(l + (f" ({src})" if src and src.lower() not in l.lower() else "") + "\n")
    return len(lines)


# ---------------------------------------------------------------- ideas
def _proposals() -> list[dict]:
    return json.loads(PROPOSALS.read_text()).get("proposals", []) if PROPOSALS.exists() else []


def idea_text(p: dict) -> str:
    if p.get("kind") == "main" and (p.get("part1") or p.get("part2")): return f"{p.get('part1', '')} / {p.get('part2', '')}".strip(" /")
    return p.get("text") or ""


def ideas(niche: str) -> dict:
    ps = [p for p in _proposals() if p.get("niche") == niche]
    pend = sorted((p for p in ps if p.get("status") == "pending"), key=lambda p: -(p.get("score") or 0))
    ready = [p for p in ps if p.get("status") == "approved" and p.get("kind") in ("main", "phrase") and not p.get("written_at")]
    row = lambda p: {"id": p["id"], "kind": p.get("kind"), "theme": p.get("theme"), "text": idea_text(p), "score": p.get("score"), "reason": p.get("score_reason") or p.get("reason") or ""}
    return {"pending": [row(p) for p in pend[:60]], "pending_total": len(pend), "approved_to_add": [row(p) for p in ready],
            "decided": sum(1 for p in ps if p.get("status") in ("approved", "rejected"))}


def decide(ids: list[str], status: str, why: str = "") -> int:
    if status not in ("approved", "rejected", "pending"): raise ValueError("approved, rejected or pending")
    from queuefile import update_json
    n = [0]; want = set(ids)
    def f(d):
        for p in d.get("proposals", []):
            if p["id"] in want:
                p["status"] = status; p["decided_at"] = now(); p["decided_by"] = "hov"
                if why: p["why"] = why[:200]
                n[0] += 1
    update_json(PROPOSALS, {"proposals": []}, f)
    log = (SCRATCH or OUT / "research") / "idea-decisions.jsonl"; log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as h: h.write(json.dumps({"ts": now(), "via": "bench/control", status: sorted(want), "why": why, "count": n[0]}) + "\n")
    return n[0]


def add_approved(niche: str) -> dict:
    """Approved main and phrase ideas -> the niche's phrase list, below '# --- mined'. TYPESET splits phrase-list lines into its rows."""
    _check(niche)
    ready = [p for p in _proposals() if p.get("niche") == niche and p.get("status") == "approved" and p.get("kind") in ("main", "phrase") and not p.get("written_at")]
    if not ready: return {"added": 0}
    pf = SEEDS / "phrases" / f"{niche}-phrases.txt"
    if SCRATCH:
        sp = SCRATCH / pf.name
        if pf.exists() and not sp.exists(): shutil.copy2(pf, sp)
        pf = sp
    text = pf.read_text() if pf.exists() else f"# seeds/phrases/{niche}-phrases.txt — text bank — niche \"{niche}\"\n"
    have = {norm(l) for l in text.splitlines() if l.strip() and not l.startswith("#")}
    lines = []
    for p in ready:
        t = re.sub(r"\s*/\s*", " ", idea_text(p)).strip()
        t = re.sub(r"[,.]", "", t)[:48].strip()
        if t and norm(t) not in have: lines.append(t); have.add(norm(t))
    if pf.exists():
        bak = (SCRATCH or OUT) / f"{pf.name}.bak-{datetime.now():%Y%m%d-%H%M%S}-control"; shutil.copy2(pf, bak)
    if "# --- mined" not in text: text = text.rstrip("\n") + "\n# --- mined (MUSE, approved by Hov)\n"
    if lines: text = text.rstrip("\n") + "\n" + f"# added from BENCH /control {now()}\n" + "\n".join(lines) + "\n"
    tmp = pf.with_name(f".{pf.name}.tmp"); tmp.write_text(text); tmp.replace(pf)
    from queuefile import update_json
    ids = {p["id"] for p in ready}
    def f(d):
        for p in d.get("proposals", []):
            if p["id"] in ids: p["written_at"] = now(); p["written_to"] = _rel(pf)
    update_json(PROPOSALS, {"proposals": []}, f)
    return {"added": len(lines), "file": _rel(pf), "skipped_as_known": len(ready) - len(lines)}


# ---------------------------------------------------------------- shop numbers
def shop(niche: str) -> dict:
    stats = sorted((OUT / "stats").glob("weekly-*.json"))
    if not stats: return {"read": None, "listings": 0}
    st = json.loads(stats[-1].read_text()); by_id = {x["listing_id"]: x for x in st.get("listings", [])}
    spec = {}
    for f in (OUT / "typeset").glob("*/specs.json"):
        try:
            for d in json.loads(f.read_text()).get("designs", []):
                if d.get("variant_id"): spec[d["variant_id"]] = d
        except Exception:
            continue
    pub = json.loads((QUEUE / "07-published.json").read_text()).get("published", [])
    groups = {"layout": defaultdict(lambda: [0, 0, 0]), "colorway": defaultdict(lambda: [0, 0, 0])}; rows = []
    for r in pub:
        s = spec.get(r.get("variant_id") or "")
        x = by_id.get(r.get("listing_id"))
        if not s or not x or s.get("niche") != niche: continue
        for g, k in (("layout", s.get("template")), ("colorway", s.get("colorway") or s.get("palette"))):
            if k: a = groups[g][k]; a[0] += 1; a[1] += x.get("views") or 0; a[2] += x.get("favorites") or 0
        rows.append({"title": (x.get("title") or "")[:70], "views": x.get("views") or 0, "favorites": x.get("favorites") or 0, "listing_id": r.get("listing_id")})
    rows.sort(key=lambda r: (-r["favorites"], -r["views"]))
    fmt = lambda g: sorted(({"name": k, "listings": v[0], "views": v[1], "favorites": v[2]} for k, v in groups[g].items()), key=lambda r: (-r["views"], -r["favorites"]))
    return {"read": st.get("generated") or stats[-1].stem.replace("weekly-", ""), "listings": len(rows), "views": sum(r["views"] for r in rows),
            "favorites": sum(r["favorites"] for r in rows), "top": rows[:5], "by_layout": fmt("layout")[:8], "by_colorway": fmt("colorway")[:8]}


def overview(niche: str) -> dict:
    _check(niche)
    rs = refs(niche)
    return {"niche": niche, "words": words(niche), "refs": rs, "ref_counts": {**{s: sum(1 for r in rs if r["status"] == s) for s in ("built", "build", "waiting", "skip")}, "graphic": sum(1 for r in rs if r.get("kind") == "graphic")},
            "finds": finds(niche), "ideas": ideas(niche), "shop": shop(niche),
            "library": sum(1 for _ in (ROOT / "research" / "library" / f"{niche}.jsonl").open()) if (ROOT / "research" / "library" / f"{niche}.jsonl").exists() else 0}


SOURCES = [  # from the trend-source research of 2026-11-12 (out/research/trend-sources-rev1-2026-11-12.md); re-read the pages before building one
    {"name": "Pinterest Trends (website)", "route": "by hand", "status": "use now",
     "what": "trends.pinterest.com with a Business account: growing searches, weekly / monthly / yearly change, up to 2 years. Paste what you see into Finds."},
    {"name": "Pinterest Predicts", "route": "by hand", "status": "use now", "what": "Pinterest's yearly trend report (newsroom.pinterest.com). Paste the trends that fit into Finds."},
    {"name": "Pinterest API trending keywords", "route": "API, not built", "status": "possible",
     "what": "Top growing / monthly / yearly / seasonal search keywords by region with growth %. Needs a Pinterest developer app (Trial approval, a demo video for Standard). Its terms bar STORING the data and 'platform insights' features without written OK: use it live each night only, or ask Pinterest in writing."},
    {"name": "Instagram hashtag top posts", "route": "API, not built", "status": "later",
     "what": "Captions and like counts of the most popular public posts for up to 30 hashtags a week. Needs a Business account linked to a Facebook Page, business verification and App Review. Worth it only once the Instagram account exists for posting."},
    {"name": "Facebook", "route": "none", "status": "no route",
     "what": "No trend or hashtag data for a shop. Meta's Content Library is for not-for-profit research only; CrowdTangle ended 2024-08-14 (news reports)."},
    {"name": "Kittl", "route": "none", "status": "no route",
     "what": "No trend data in its tools or terms, and its terms bar automated monitoring. Kittl stays a design tool; what you notice there goes into Finds by hand."},
]


if __name__ == "__main__":
    import sys
    n = sys.argv[1] if len(sys.argv) > 1 else "streetwear"
    o = overview(n)
    print(json.dumps({k: (v if k not in ("refs", "finds") else len(v)) for k, v in o.items()}, indent=1, default=str)[:3000])
