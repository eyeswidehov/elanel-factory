#!/usr/bin/env python3
# niche_check.py rev1 - 2026-11-01 11:40 PST
# Read-only check of one niche's pair of files, using the same rules the agents apply (imported, not copied):
#   seeds/<niche>.txt                 keywords 2-5 words, no duplicates, no blocklist hit; per keyword: finish (flat/rich), pack
#   #@styles lines                    ids exist; prefer covers lettering/illustration/emblem; flat-capable count if svg keywords
#   seeds/phrases/<niche>-phrases.txt FORGE ban list, 48-char limit, 24-char words, duplicates, blocklist, "# --- mined" marker;
#                                     FORGE only shows the brief model 24 phrases, so the first 24 per keyword are printed
#   queue                             concepts whose keyword is in this seed file but carry another niche (relabel needed)
# Writes nothing. Usage: python3 tools/niche_check.py <niche> [--keyword "80s png" ...]
import sys, json, argparse, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import forge                                   # banned_in, text_options, load_styles, finish_for, is_pack, pack_size
from warden import BLOCKLIST, check_text, load_blocklist
from forge import niche_style_prefs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("niche")
    ap.add_argument("--keyword", action="append", default=[], help="show the 24 phrases FORGE would offer for this keyword")
    a = ap.parse_args()
    seed = ROOT / "seeds" / f"{a.niche}.txt"
    phr = ROOT / "seeds" / "phrases" / f"{a.niche}-phrases.txt"
    entries = load_blocklist(BLOCKLIST)
    problems = 0
    def bad(msg):
        nonlocal problems; problems += 1; print("  PROBLEM", msg)

    print(f"== seed file {seed.relative_to(ROOT)}")
    if not seed.exists():
        bad("missing"); kws = []
    else:
        kws = [k for k in (ln.split(" #")[0].strip() for ln in seed.read_text().splitlines() if not ln.startswith("#")) if k]   # SCOUT's rule (trailing " #" = comment)
        seen = collections.Counter(k.lower() for k in kws)
        for k in kws:
            n = len(k.split()); c = {"keyword": k}
            tags = [forge.finish_for(c)] + ([f"pack {forge.pack_size(c)}"] if forge.is_pack(c) else [])
            hits = check_text(k, entries)
            print(f"  {k:42} {' '.join(tags)}")
            if not 2 <= n <= 5: print(f"  note: '{k}' is {n} words (aim 2-5; keep it if the dry run shows buyers)")
            if seen[k.lower()] > 1: bad(f"'{k}': duplicate")
            if "#" in k: bad(f"'{k}': trailing comment; SCOUT would search the comment too (put numbers on the next line)")
            if hits: bad(f"'{k}': blocklist " + ", ".join(h["phrase"] for h in hits))
        print(f"  {len(kws)} keywords, {sum(forge.finish_for({'keyword': k}) == 'flat' for k in kws)} flat, "
              f"{sum(forge.is_pack({'keyword': k}) for k in kws)} packs")

    print("== style taste")
    styles = {s["id"]: s for s in forge.load_styles()}
    prefer, avoid = niche_style_prefs(a.niche)
    for i in sorted((prefer | avoid) - set(styles)): bad(f"unknown style id '{i}'")
    for i in sorted(prefer & avoid): bad(f"'{i}' is in both prefer and avoid")
    by_lead = collections.Counter(styles[i]["lead"] for i in prefer if i in styles)
    flat = sorted(i for i in prefer if i in styles and "flat" in styles[i]["finish"])
    print(f"  prefer {len(prefer)} ({dict(by_lead)}), avoid {len(avoid)}; flat-capable prefer: {', '.join(flat) or 'none'}")
    if not prefer: print("  note: no #@styles prefer line (FORGE behaves as before)")
    elif not 8 <= len(prefer) <= 16: bad(f"prefer has {len(prefer)} ids (8-16)")
    for lead in ("lettering", "illustration", "emblem"):
        if prefer and not by_lead.get(lead): print(f"  note: no preferred {lead} style; that slot draws from the whole bank")
    if prefer and any(forge.finish_for({"keyword": k}) == "flat" for k in kws) and len(flat) < 4:
        bad(f"svg/cut keywords present but only {len(flat)} flat-capable preferred styles (want 4+)")

    print(f"== phrase file {phr.relative_to(ROOT)}")
    if not phr.exists():
        bad("missing")
    else:
        lines = phr.read_text().splitlines()
        if not any(l.startswith("# --- mined") for l in lines): bad("no '# --- mined' marker line")
        mine = phr.read_text().split("\n# --- mined")[0].splitlines()
        ph = [" ".join(l.split()) for l in mine if l.strip() and not l.lstrip().startswith("#")]
        cnt = collections.Counter(p.lower() for p in ph)
        if any(l.startswith("#@styles") for l in lines) or (ph and sum(bool(forge.banned_in(p)) for p in ph) > len(ph) / 2):
            bad("this looks like a SEED file (keywords / #@styles), not a phrase list; FORGE drops almost every line")
        for p in ph:
            if forge.banned_in(p): bad(f"'{p}': banned word {forge.banned_in(p)} (FORGE drops it)")
            if len(p) > 48: bad(f"'{p}': {len(p)} chars (FORGE drops over 48)")
            if any(len(w) > 24 for w in p.split()): bad(f"'{p}': a word over 24 chars cannot fit a line")
            if any(ch in p for ch in ",."): bad(f"'{p}': comma or period")
            if cnt[p.lower()] > 1: bad(f"'{p}': duplicate")
            if "#" in p: bad(f"'{p}': trailing comment; FORGE would print it")
            if check_text(p, entries): bad(f"'{p}': blocklist " + ", ".join(h["phrase"] for h in check_text(p, entries)))
        print(f"  {len(ph)} phrases above the marker" + ("" if 30 <= len(ph) <= 60 else "  (aim 30-60)"))
        for k in a.keyword or kws[:3]:
            opts, src = forge.text_options({"keyword": k, "niche": a.niche})
            print(f"  FORGE offers for '{k}' ({src}, {len(opts)}): " + " | ".join(opts))

    print("== queue")
    q = json.loads((ROOT / "queue" / "01-concepts.json").read_text())["queue"]
    kwset = {k.lower() for k in kws}
    other = [c for c in q if c.get("keyword", "").lower() in kwset and c.get("niche") != a.niche]
    for c in other: print(f"  {c['concept_id']}  {c['keyword']!r}  niche {c.get('niche')!r}  status {c.get('status')}")
    if other:
        frm = collections.Counter(c.get("niche") for c in other)
        for n, _ in frm.items():
            ids = ",".join(c["concept_id"] for c in other if c.get("niche") == n)
            print(f"  relabel: python3 tools/relabel_niche.py --from {n} --to {a.niche} --ids {ids}   (then --apply)")
    else:
        print("  no concept from this seed file sits under another niche")
    print(f"\n{problems} problem(s)")
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
