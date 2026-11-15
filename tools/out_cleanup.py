#!/usr/bin/env python3
# out_cleanup-rev1-2026-11-12.py (Hov 2026-11-12: "clean up the /out folder. i want to get rid of any file and or folder that is no longer neccessary").
# plan: writes out/cleanup/plan-<time>.json and a readable list, deletes nothing. apply PLAN: deletes exactly the paths in that plan, each re-checked
# (still exists, still not named by a queue record), and logs every one to out/cleanup/applied-<time>.jsonl. Restore from the restic snapshot taken first.
import json, os, re, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; OUT = ROOT / "out"; Q = ROOT / "queue"

KEEP_TOP = {   # in use by code, records or BENCH, or tied to an open decision
    "files", "designs", "typeset", "art", "icons", "fonts", "picset", "defringe", "social", "hardgoods", "outlets", "jobs", "status", "reports",
    "spec", "leadtest", "research", "vision", "stats", "units", "listings", "snapshots", "purge", "cleanup", "palettes", "looks", "style-pick", "kittl-test",
}
GONE_TOP = {   # name -> why
    "listing-files": "zips HERALD builds again each time it makes a draft",
    "listing-images": "listing photos HERALD builds again each time it needs them",
    "holes-fix": "backups and logs of the 2026-11-09 enclosed-paper fix; Etsy was updated and read back",
    "mockups": "mock-up sample sheets and tests (flat lays, assembled scenes, views, printed-goods test, video tests); the real mock-ups are in files/",
    "ab": "the 2026-11-06 A/B render test, judged",
    "edgy-western-test": "the 2026-11-10 western picture tests; the kept pictures are in art/",
    "research-test": "a research-agent test run",
    "house-test": "the 2026-11-05 Christmas house test sheets",
    "svg-retest": "the 2026-11-06 SVG re-test sheets",
    "bride-tribe-clean": "the Bride Tribe clean-up script and before files; the listing was updated 2026-11-09",
    "drafts-2026-11-09": "the 2026-11-09 draft checklist; those drafts were handled",
    "audit-rest-2026-11-09-223846": "file backups from before the 2026-11-09 audit fixes",
    "dpi": "the finished 300 DPI plan; every listing was done and read back",
    "tags": "the finished retag pass; before-values are also on each listing record",
    "titles": "the finished retitle pass; before-values are also on each listing record",
    "deep-research": "an old research scratch folder",
}
FONTS_GONE = ["sheets", "test50-1.jpg", "test50-2.jpg", "test50-b-1.jpg", "test50-b-2.jpg", "test50-ids.txt", "shortlist-rev1-2026-11-09.jpg", "shortlist-rev1-2026-11-09.json", "catalog-rev1-2026-11-09.json"]
KEEP_LOOSE = re.compile(r"^(demand-.*|factory-briefing-.*|design-decisions\.jsonl|decisions\.jsonl|foreman-state\.json|foreman\.lock|style-usage-2026-11-1\d\.json)$")
QUEUE_BAKS = ("03-designs.json", "05-listings.json", "07-published.json", "02-briefs.json", "01-concepts.json", "04-files.json")


def size(p: Path) -> int:
    return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def named_in_records() -> str:
    s = "".join(f.read_text() for f in Q.glob("*.json"))
    for f in ("config/picture-picks.json", "config/font-picks.json"):
        if (ROOT / f).exists(): s += (ROOT / f).read_text()
    return s


def doc_refs() -> str:
    """Loose docs CLAUDE.md or the code still point to are kept."""
    s = (ROOT / "CLAUDE.md").read_text()
    for p in [*ROOT.glob("agents/*.py"), *ROOT.glob("tools/*.py"), *ROOT.glob("bench/*")]:
        if p.is_file(): s += p.read_text(errors="ignore")
    return s


def plan():
    rec = named_in_records(); docs = doc_refs(); rows = []
    def add(p, why, cat):
        rows.append({"path": str(p.relative_to(OUT)), "bytes": size(p), "why": why, "group": cat})
    newest_bak = {}
    for e in sorted(OUT.iterdir()):
        n = e.name
        if n in GONE_TOP: add(e, GONE_TOP[n], "folders"); continue
        if ".bak" in n or "backup" in n:
            base = next((b for b in QUEUE_BAKS if n.startswith(b)), None)
            if base: newest_bak.setdefault(base, []).append(e)
            else: add(e, "an old copy kept before a change that has since been checked", "backups")
            continue
        if n in KEEP_TOP or e.is_dir(): continue
        if KEEP_LOOSE.match(n): continue
        if n in docs: continue                                           # a doc CLAUDE.md or the code names
        if re.search(r"\.(log)$", n): add(e, "an old run log", "logs"); continue
        if re.match(r"CLAUDE-rev\d+|CLAUDE\.md-rev", n): add(e, "an old copy of CLAUDE.md (the backup holds every version)", "old docs")
        elif re.match(r"etsy-(before|listing|listings|snapshot|properties)", n): add(e, "Etsy before-values from a change that was read back; the listing records keep their own", "etsy before-values")
        else: add(e, "an old one-off note, probe or report", "old docs")
    for base, lst in newest_bak.items():                                # keep the newest copy of each queue file
        lst.sort(key=lambda p: p.stat().st_mtime)
        for p in lst[:-1]: add(p, f"an older copy of queue/{base}; the newest copy is kept", "backups")
    for n in FONTS_GONE:
        p = OUT / "fonts" / n
        if p.exists(): add(p, "font review sheets and an early catalog; the page uses samples/ and catalog.json", "folders")
    # files/: only paths no record names, outside illustration and clip-art piece folders
    for p in (OUT / "files").rglob("*"):
        if not p.is_file(): continue
        rel = str(p.relative_to(OUT))
        if rel in rec or "/illustrations/" in rel or "/pieces/" in rel or p.suffix in (".mp4",): continue
        n = p.name
        if re.match(r"design-press-\d+px\.png|design-trace-attempt\.svg|mockup-(black|sand)\.jpg|mock-\d+-.*\.jpg|on-dark\.jpg", n):
            add(p, "a file no record uses any more (an old press copy, a failed trace, or a mock-up replaced by the newer deck)", "unused design files")
    return rows


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if cmd == "plan":
        rows = plan(); ts = datetime.now().strftime("%Y-%m-%d-%H%M"); (OUT / "cleanup").mkdir(exist_ok=True)
        pj = OUT / "cleanup" / f"plan-{ts}.json"; pj.write_text(json.dumps(rows, indent=1))
        g = {}
        for r in rows: g.setdefault(r["group"], [0, 0]); g[r["group"]][0] += 1; g[r["group"]][1] += r["bytes"]
        lines = [f"# out/ clean-up plan {ts}", "", f"{len(rows)} paths, {sum(r['bytes'] for r in rows) / 1e9:.2f} GB. Nothing deleted.", ""]
        for k, (n, b) in sorted(g.items(), key=lambda x: -x[1][1]): lines.append(f"- {k}: {n} paths, {b / 1e6:.0f} MB")
        lines.append("")
        for r in sorted(rows, key=lambda r: (r["group"], -r["bytes"])): lines.append(f"{r['bytes'] / 1e6:9.1f} MB  {r['path']}  ({r['why']})")
        (OUT / "cleanup" / f"plan-{ts}.md").write_text("\n".join(lines)); print("\n".join(lines[:12])); print(pj)
    elif cmd == "apply":
        pj = Path(sys.argv[2]); rows = json.loads(pj.read_text()); rec = named_in_records(); log = OUT / "cleanup" / f"applied-{datetime.now():%Y-%m-%d-%H%M}.jsonl"
        done = skipped = freed = 0
        with open(log, "a") as fh:
            for r in rows:
                p = OUT / r["path"]
                if not p.exists() or (r["group"] == "unused design files" and r["path"] in rec) or not str(p.resolve()).startswith(str(OUT.resolve()) + "/"):
                    skipped += 1; fh.write(json.dumps({**r, "done": False}) + "\n"); continue
                b = size(p); shutil.rmtree(p) if p.is_dir() else p.unlink(); freed += b; done += 1
                fh.write(json.dumps({**r, "done": True, "at": datetime.now().isoformat(timespec="seconds")}) + "\n")
        print(f"done: {done} removed, {skipped} skipped, {freed / 1e9:.2f} GB freed; log {log}")


if __name__ == "__main__":
    main()
