#!/usr/bin/env python3
# patch_herald_stale.py rev1 - 2026-11-02 23:25 PST
# HERALD rev10: BENCH's decision on a design now counts at publish time.
#   publish only looked at SCRIBE's listing status, so a design rejected after its listing was written still became a draft
#   (reproduced 2026-11-02 with a fake Etsy client). Listings whose design is not approved are now held, and the status is
#   read again just before each draft so a decision made during the run counts.
#   `herald.py stale` lists drafts already on Etsy whose design is no longer approved. Local files only: no API call, no .env.
#   HERALD still never deletes; a stale draft is Hov's call in Shop Manager. publish's last line carries the stale count,
#   because that line is what FOREMAN puts in the morning report.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "herald.py"
src = PY.read_text()
if "herald-rev10-2026-11-02.py" in src:
    print("herald.py already has rev10; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''herald-rev9-2026-11-02.py\n''', '''herald-rev10-2026-11-02.py\n'''),
    ('''rev9 2026-11-02 23:15 PST — a missing category''',
     '''rev10 2026-11-02 23:25 PST — BENCH's decision counts at publish time: a listing whose design is not approved is held, checked
  again just before each draft. `stale` lists drafts already on Etsy whose design is no longer approved (local files only).
  HERALD still never deletes a listing.
rev9 2026-11-02 23:15 PST — a missing category'''),
    ('''  stats    views/favorites per active listing -> out/stats/weekly-<date>.json\n''',
     '''  stats    views/favorites per active listing -> out/stats/weekly-<date>.json
  stale    drafts on Etsy whose design is no longer approved (local files only; deleting one is Hov's call in Shop Manager)\n'''),
    ('''  python3 agents/herald.py stats\n''', '''  python3 agents/herald.py stats\n  python3 agents/herald.py stale\n'''),
    ('''def do_publish(limit: int | None):\n''',
     '''def design_statuses() -> dict:
    """{variant_id: status} as BENCH last wrote it. A variant that is not in the file reads as None: not approved."""
    p = QUEUE / "03-designs.json"
    designs = json.loads(p.read_text()).get("designs", []) if p.exists() else []
    return {v.get("variant_id"): v.get("status") for d in designs for v in d.get("variants", [])}


def stale_drafts(published: list[dict], statuses: dict) -> list[dict]:
    """Records with a listing on Etsy whose design is no longer approved. Old per-concept records have no variant to check."""
    return [p for p in published if p.get("listing_id") and p.get("variant_id") and statuses.get(p["variant_id"]) not in APPROVED]


def do_publish(limit: int | None):\n'''),
    ('''MAX_FILE_BYTES = 20 * 1024 * 1024''', '''APPROVED = ("approved", "hov_star")    # BENCH reads legacy hov_star as approved
MAX_FILE_BYTES = 20 * 1024 * 1024'''),
    ('''            and not by_variant.get(l["variant_id"], {}).get("complete")]
    if limit:
        todo = todo[:limit]
    if not todo:
        print("nothing ready to publish (approve designs, run studio.py files, then scribe.py)"); return
''',
     '''            and not by_variant.get(l["variant_id"], {}).get("complete")]
    statuses = design_statuses()
    held = [l for l in todo if statuses.get(l["variant_id"]) not in APPROVED]
    todo = [l for l in todo if l not in held]
    for l in held:
        print(f"  {l['variant_id']}\\n    HELD: design is {statuses.get(l['variant_id'])}, not approved")
    stale = len(stale_drafts(pub["published"], statuses))
    stale_note = f" {stale} older draft(s) for designs no longer approved: herald.py stale." if stale else ""
    if limit:
        todo = todo[:limit]
    if not todo:
        print(f"nothing ready to publish, {len(held)} held (approve designs, run studio.py files, then scribe.py).{stale_note}"); return
'''),
    ('''    skipped = failed = 0\n''', '''    skipped = failed = late = 0\n'''),
    ('''            price = L.get("price_target") or 4.99\n''',
     '''            now = design_statuses().get(L["variant_id"])      # BENCH may have decided since the run started
            if now not in APPROVED:
                print(f"  {L['variant_id']}\\n    HELD: design is {now}, not approved"); late += 1; continue
            price = L.get("price_target") or 4.99\n'''),
    ('''    print(f"done — {len(todo) - skipped - failed} draft(s) complete, {skipped} skipped (physical), {failed} failed. Shop Manager > Listings > Drafts. Nothing was activated.")\n''',
     '''    print(f"done — {len(todo) - skipped - failed - late} draft(s) complete, {skipped} skipped (physical), {len(held) + late} held (design not approved), {failed} failed. Shop Manager > Listings > Drafts. Nothing was activated.{stale_note}")\n'''),
    ('''# ---------------------------------------------------------------- stats\n''',
     '''# ---------------------------------------------------------------- stale
def do_stale():
    """Read-only, from the local queue files: no API call and no .env. The state shown is the one recorded at draft time."""
    pp = QUEUE / "07-published.json"
    published = json.loads(pp.read_text())["published"] if pp.exists() else []
    statuses = design_statuses()
    rows = stale_drafts(published, statuses)
    for p in rows:
        print(f"  listing {p['listing_id']}  state {p.get('state')}  design {statuses.get(p['variant_id'])}  {p['variant_id']}\\n    {p.get('url')}")
    old = sum(1 for p in published if p.get("listing_id") and not p.get("variant_id"))
    print(f"{len(rows)} draft(s) for designs no longer approved; {old} older per-concept draft(s) have no design to check. HERALD never deletes: Shop Manager > Listings > Drafts.")


# ---------------------------------------------------------------- stats\n'''),
    ('''"carriers": do_carriers}''', '''"carriers": do_carriers, "stale": do_stale}'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "herald.py", "herald.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"herald.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev10"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/herald.py to rev10; backup {b.relative_to(ROOT)}")
