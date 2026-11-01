#!/usr/bin/env python3
"""
dormant_prestyle-rev1-2026-10-31.py
Elanel Agent Factory — put the pre-style-bank backlog to sleep before the nightly timer goes back on.
Created: 2026-10-31 06:35 PDT  (rev1)

Decision (Hov, 2026-10-31 06:26): everything briefed or requested before the style bank (FORGE rev8, styles.yaml) is
set dormant, not deleted, so FOREMAN renders only styled work from here on. Dormant = the record stays, with a status
FORGE and FOREMAN skip. Both queue files are backed up to out/ first. Nothing Hov decided is changed.

Rules
  brief   -> status "dormant_prestyle"   if status ready AND not yet rendered AND
                                           (fresh brief with no style_id on its variants)
                                        OR (kind fix whose original variant has no style_id)
  variant -> fix_state {"status": "dormant_prestyle"}   if status fix AND the variant has no style_id
Untouched: styled briefs, styled fixes, pending_lens renders, approvals, listings, concepts.

After --apply, `forge.py brief` (rev11) re-briefs the dormant fresh concepts with assigned styles on its next run,
because rev11 no longer counts a dormant record as "already briefed".

Usage (from ~/elanel-factory, venv active):
  python3 tools/dormant_prestyle.py            # dry run: prints what WOULD change, writes nothing
  python3 tools/dormant_prestyle.py --apply    # backs up both files to out/, then writes
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import DesignsWriter, write_json_atomic   # agents/queuefile.py

DORMANT = "dormant_prestyle"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write the changes (default is a dry run)")
    args = ap.parse_args()

    bp, dp = QUEUE / "02-briefs.json", QUEUE / "03-designs.json"
    briefs = json.loads(bp.read_text())
    designs = json.loads(dp.read_text())
    variants = {v["variant_id"]: v for c in designs["designs"] for v in c.get("variants", [])}
    rendered_briefs = {v.get("brief_at") for v in variants.values()}
    now = datetime.now().isoformat(timespec="seconds")

    # ---- briefs
    sleep_briefs = []
    for b in briefs["briefs"]:
        if b.get("status") != "ready" or b.get("briefed_at") in rendered_briefs:
            continue
        styled = all(v.get("style_id") for v in b.get("variants", []))
        if b.get("kind") == "fix":
            orig = variants.get(b.get("fix_of"), {})
            if not orig.get("style_id"):
                sleep_briefs.append((b, "fix re-brief of a pre-style render"))
        elif not styled:
            sleep_briefs.append((b, "fresh brief without assigned styles"))

    # ---- fix requests
    sleep_fixes = []
    for c in designs["designs"]:
        for v in c.get("variants", []):
            if v.get("status") == "fix" and not v.get("style_id"):
                sleep_fixes.append((c, v))

    print(f"[{now}] dormant_prestyle {'APPLY' if args.apply else 'DRY RUN'}")
    print(f"  briefs to set dormant: {len(sleep_briefs)}")
    for b, why in sleep_briefs:
        print(f"    {b['concept_id']:<16} {b.get('kind','fresh'):<5} {b.get('briefed_at','')[:16]}  {b.get('keyword','')[:40]:<40}  {why}")
    print(f"  fix requests to set dormant: {len(sleep_fixes)}")
    for c, v in sleep_fixes:
        print(f"    {v['variant_id'][-34:]:<34} fix_state={((v.get('fix_state') or {}).get('status'))}  reasons={v.get('reasons')}")
    untouched_ready = sum(1 for b in briefs['briefs'] if b.get('status') == 'ready' and b.get('briefed_at') not in rendered_briefs) - len(sleep_briefs)
    print(f"  left active: {untouched_ready} unrendered brief(s), {sum(1 for v in variants.values() if v.get('status')=='fix') - len(sleep_fixes)} fix request(s)")

    if not args.apply:
        print("\ndry run — nothing written. Re-run with --apply to do it."); return

    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    for p in (bp, dp):
        bak = OUT / f"{p.name}.bak-{stamp}-predormant"; bak.write_text(p.read_text()); print(f"  backup: {bak}")

    for b, why in sleep_briefs:
        b["status"] = DORMANT; b["dormant_at"] = now; b["dormant_why"] = why
    briefs["generated"] = datetime.now().isoformat(timespec="minutes")
    write_json_atomic(bp, briefs)

    w = DesignsWriter(dp)
    for c, v in sleep_fixes:
        w.patch(c["concept_id"], v["variant_id"], __if__={"status": "fix"},
                fix_state={"action": "dormant", "status": DORMANT, "at": now, "previous": v.get("fix_state")})
    st = w.flush()
    print(f"  written: {len(sleep_briefs)} brief(s) dormant; fix requests patched={st['patched']} skipped(changed meanwhile)={st.get('skipped_condition', 0)}")
    print("next: turn the timer on when ready — FOREMAN briefs the dormant fresh concepts with styles on its next text window")


if __name__ == "__main__":
    main()
