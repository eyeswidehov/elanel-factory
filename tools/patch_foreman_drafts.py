#!/usr/bin/env python3
# patch_foreman_drafts.py rev1 - 2026-11-07 21:55 PST
# FOREMAN rev16 (Hov 2026-11-07: "Yes, add it"): Etsy's API cannot set "How is this digital content created?", so the report carries a
# checklist of every listing still in draft on Etsy (title, listing id, link), newest first, with the AI answer to pick before publishing.
#   - "drafts on Etsy" now counts listings whose last known Etsy state is draft (unknown + created as a draft counts too), not every
#     record HERALD ever completed (it said 101 while Etsy had about 30).
#   - new drafts of this cycle are counted by their published_at, not by before/after (Hov's publishing between cycles made that wrong).
#   - `foreman.py drafts` prints the checklist by hand.
#   - the link is the Shop Manager editor when config/factory.yaml `etsy.editor_url` is set (a pattern with {listing_id}, copied from
#     a real editor page, never guessed), otherwise the listing's public URL from the record.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
F = ROOT / "agents" / "foreman.py"
MARK = "foreman-rev16-2026-11-07.py"

DRAFTS_FN = '''def drafts_waiting() -> list[dict]:
    """rev16: listings still in draft on Etsy, newest first. The state is the last `herald.py states` read (FOREMAN runs it before
    `herald publish`); a record never read since HERALD created it counts as a draft. Etsy's API cannot set the AI-generator answer,
    so each of these needs it set by hand before Hov publishes."""
    published = rj("07-published.json", {"published": []})["published"]
    titles = {l.get("variant_id"): l.get("title") for l in rj("05-listings.json", {"listings": []})["listings"]}
    try:
        pattern = (yaml.safe_load(listing_rules.CONFIG.read_text()).get("etsy") or {}).get("editor_url")
    except Exception:
        pattern = None
    out = []
    for p in published:
        st = p.get("etsy_state") or (p.get("state") if p.get("etsy_state") is None else None)
        if not p.get("complete") or st != "draft" or not p.get("listing_id"):
            continue
        link = pattern.format(listing_id=p["listing_id"]) if pattern else p.get("url")
        out.append({"listing_id": p["listing_id"], "title": titles.get(p.get("variant_id")) or p.get("variant_id"), "link": link,
                    "published_at": p.get("published_at") or "", "checked": p.get("state_checked_at")})
    return sorted(out, key=lambda d: d["published_at"], reverse=True)


def drafts_checklist() -> list[str]:
    """rev16: the report's checklist lines (also `foreman.py drafts`)."""
    ds = drafts_waiting()
    if not ds:
        return []
    checked = max((d["checked"] or "" for d in ds), default="") or "never"
    L = [f"In each draft, set **How is this digital content created? = With an AI generator**, then publish. "
         f"Etsy's API has no field for it. Etsy state last read: {checked[:16]}."]
    for d in ds:
        L.append(f"- [ ] {d['title']} (listing {d['listing_id']}, drafted {d['published_at'][:16]}): {d['link']}")
    return L


def scout_due() -> tuple[bool, str]:'''

EDITS = [
    ("foreman-rev15-2026-11-07.py\n", MARK + "\n"),
    ("rev15 2026-11-07 PST — `mockup pair`",
     "rev16 2026-11-07 PST — the report lists every listing still in draft on Etsy (title, id, link) with the AI-generator answer to set before\n"
     "  publishing; \"drafts on Etsy\" counts only those; `foreman.py drafts` prints the list. `tools/patch_foreman_drafts.py`.\n"
     "rev15 2026-11-07 PST — `mockup pair`"),
    ("import httpx\n", "import httpx\nimport yaml                           # rev16: config/factory.yaml etsy.editor_url\n"),
    ('''        "drafts_on_etsy": sum(1 for p in published if p.get("complete")),''',
     '''        "drafts_on_etsy": len(drafts_waiting()),                                  # rev16: still in draft on Etsy, not every record'''),
    ("def scout_due() -> tuple[bool, str]:", DRAFTS_FN),
    ('''    L.append(f"- **{after['drafts_on_etsy']} drafts** on Etsy (Shop Manager → Drafts); nothing was activated")''',
     '''    L.append(f"- **{after['drafts_on_etsy']} drafts** on Etsy wait for you: set the AI answer, then publish (list under Drafts to publish); nothing was activated")'''),
    ('''    if after["drafts_on_etsy"] > before["drafts_on_etsy"]:                       # rev12
        L.append(f"- **{after['drafts_on_etsy'] - before['drafts_on_etsy']} new draft(s): set \\"How is this digital content created?\\" = With an AI generator in the Etsy editor before publishing** (the API has no field for it)")
    L.append("")''',
     '''    new = sum(1 for d in drafts_waiting() if d["published_at"] >= f"{self.started:%Y-%m-%dT%H:%M:%S}")   # rev16: by creation time
    if new:                                                                      # rev12
        L.append(f"- **{new} new draft(s) this cycle**: set \\"How is this digital content created?\\" = With an AI generator in the Etsy editor before publishing (the API has no field for it)")
    L.append("")
    if after["drafts_on_etsy"]:                                                  # rev16: the checklist itself
        L.append("## Drafts to publish")
        L.extend(drafts_checklist())
        L.append("")'''),
    ('''PDT by FOREMAN rev11_''', '''PDT by FOREMAN rev16_'''),
    ('''    sub.add_parser("status")\n''', '''    sub.add_parser("status")\n    sub.add_parser("drafts", help="rev16: listings still in draft on Etsy, with the AI answer to set before publishing")\n'''),
    ('''    cmd_status() if args.cmd == "status" else cmd_run(args)''',
     '''    if args.cmd == "drafts":                                                     # rev16
        L = drafts_checklist(); print("\\n".join(L) if L else "no listing is in draft on Etsy (as of the last herald.py states)"); return
    cmd_status() if args.cmd == "status" else cmd_run(args)'''),
]

src = F.read_text()
if MARK in src:
    print(f"foreman.py already patched ({MARK}); skipped"); sys.exit(0)
out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"foreman.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/foreman.py", "b/foreman.py")); sys.exit(0)
bak = ROOT / "out" / f"foreman.py.bak-{STAMP}-pre-drafts"
shutil.copy2(F, bak); print(f"backup {bak}")
try:
    F.write_text(out); py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy2(bak, F); sys.exit(f"foreman.py FAILED, restored from backup: {e}")
print(f"foreman.py: patched ({MARK}); compiles")
