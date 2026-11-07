#!/usr/bin/env python3
# patch_herald_states.py rev1 - 2026-11-06 21:20 PST
# HERALD rev21: `herald.py states` reads every listing on record from Etsy (getListing, one GET each) and stores its live state on the
#   07-published.json record: `etsy_state` (active, inactive, draft, expired, sold_out, or "gone" on 404) and `state_checked_at`.
#   Found 2026-11-06: the record listed 19 "duplicates" that Hov had already deactivated (7) or deleted (5) in Shop Manager; the record
#   never knew. The listing rules' R7 now counts only listings whose last known state is active or draft (agents/listing_rules.py).
#   Read-only on Etsy; writes only the local record.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
HERALD = ROOT / "agents" / "herald.py"
if "herald-rev21-2026-11-06.py" in HERALD.read_text():
    print("herald.py already has rev21; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ("herald-rev20-2026-11-06.py\n", "herald-rev21-2026-11-06.py\n"),
    ("rev20 2026-11-06 PST — step 8b, the Etsy listing rules",
     "rev21 2026-11-06 PST — `herald.py states`: the live Etsy state of every listing on record (getListing) is stored as `etsy_state` and\n"
     "  `state_checked_at` on the 07 record; 404 = \"gone\". Hov deactivates and deletes listings in Shop Manager and the record never knew:\n"
     "  the listing rules' R7 flagged 19 duplicates that were already handled. Read-only on Etsy.\n"
     "rev20 2026-11-06 PST — step 8b, the Etsy listing rules"),
    ('''def do_stale():
''', '''def do_states():
    """rev21: refresh etsy_state on every record that has a listing_id. One GET per listing; nothing is written to Etsy."""
    pub_path = QUEUE / "07-published.json"
    pub = json.loads(pub_path.read_text())
    recs = [p for p in pub["published"] if p.get("listing_id")]
    counts = {}
    with client() as c:
        for p in recs:
            r = c.get(f"/listings/{p['listing_id']}")
            state = r.json().get("state") if r.status_code == 200 else ("gone" if r.status_code == 404 else f"HTTP {r.status_code}")
            p["etsy_state"] = state; p["state_checked_at"] = datetime.now().isoformat(timespec="seconds")
            counts[state] = counts.get(state, 0) + 1
    pub["generated"] = datetime.now().isoformat(timespec="minutes"); pub_path.write_text(json.dumps(pub, indent=2))
    print(f"{len(recs)} listing(s) checked on Etsy: {counts} -> {pub_path}")


def do_stale():
'''),
    ('"stale": do_stale,', '"stale": do_stale, "states": do_states,'),
]

src = HERALD.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"herald.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/herald.py", "b/herald.py")); sys.exit(0)
bak = ROOT / "out" / f"herald.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-states"
shutil.copy2(HERALD, bak); print(f"backup {bak}")
try:
    HERALD.write_text(out); py_compile.compile(str(HERALD), doraise=True)
except Exception as e:
    shutil.copy2(bak, HERALD); sys.exit(f"FAILED, restored from backup: {e}")
print("herald.py rev21 applied; compiles")
