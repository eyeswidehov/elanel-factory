#!/usr/bin/env python3
# relabel_niche.py rev3 - 2026-11-01 13:10 PST
# rev3: backup name adds the source niche, and an existing backup is never overwritten (rev2 still collided: two runs with
#       the same target in the same second, 2026-11-01 13:04:33).
# rev2: backup names carry seconds and the target niche (rev1 used minutes, so four runs in one minute overwrote one backup).
# Moves concepts to another niche in queue/01-concepts.json, 02-briefs.json and 03-designs.json (the concept-level "niche"
# field only; variants, briefs and decisions are untouched). Needed because SCOUT's merge keeps an existing concept's niche,
# so moving a keyword to another seed file does not move the concept.
# Dry run by default; --apply writes. Each file: backup to out/, re-read under the queuefile lock, atomic write.
# Usage: python3 tools/relabel_niche.py --from streetwear --to 1980s --ids 2026-10-31-001,2026-10-31-002 [--apply]
import sys, shutil, time, argparse
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import locked, read_json, write_json_atomic

FILES = (("01-concepts.json", "queue"), ("02-briefs.json", "briefs"), ("03-designs.json", "designs"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True)
    ap.add_argument("--to", dest="dst", required=True)
    ap.add_argument("--ids", required=True, help="comma-separated concept_ids")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ids = {x.strip() for x in a.ids.split(",") if x.strip()}
    stamp = time.strftime("%Y-%m-%d-%H%M%S") + f"-{a.src}-to-{a.dst}"   # rev3: source + target + seconds, and never overwrite (below)
    for name, key in FILES:
        p = ROOT / "queue" / name
        with locked(p):
            data = read_json(p, {key: []})
            hits = [r for r in data[key] if r.get("concept_id") in ids]
            for r in hits:
                ok = r.get("niche") == a.src
                print(f"{name:17} {r['concept_id']}  {r.get('keyword', '')!r:22} {r.get('niche')} -> "
                      + (a.dst if ok else f"SKIP (niche is not {a.src!r})"))
                if ok and a.apply:
                    r["niche"] = a.dst
            missing = ids - {r.get("concept_id") for r in hits}
            if missing:
                print(f"{name:17} not present: {sorted(missing)}")
            if a.apply and any(r.get("niche") == a.dst for r in hits):
                bak = ROOT / "out" / f"{name}.bak-{stamp}-relabel"
                n = 2
                while bak.exists():                                   # rev3: a backup is never overwritten
                    bak = ROOT / "out" / f"{name}.bak-{stamp}-relabel-{n}"; n += 1
                shutil.copy(p, bak)
                write_json_atomic(p, data)
    print("applied; backups in out/" if a.apply else "dry run: nothing written (--apply to write)")

if __name__ == "__main__":
    main()
