#!/usr/bin/env python3
# patch_foreman_states.py rev1 - 2026-11-06 21:40 PST
# FOREMAN rev13 (Hov 2026-11-06 "Add states to FOREMAN first"): `herald.py states` runs right before `herald.py publish` in the cycle, so the
#   listing rules' R7 (near-duplicate) judges against the live Etsy state of every listing on record, not against a record that still lists
#   what Hov deactivated or deleted in Shop Manager. Read-only on Etsy (one GET per listing, about 10 s for 88).
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FOREMAN = ROOT / "agents" / "foreman.py"
if "foreman-rev13-2026-11-06.py" in FOREMAN.read_text():
    print("foreman.py already has rev13; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ("foreman-rev12-2026-11-06.py\n", "foreman-rev13-2026-11-06.py\n"),
    ("rev12 2026-11-06 PST — step 8b: ready listings held",
     "rev13 2026-11-06 PST — `herald.py states` runs before `herald.py publish`: the listing rules' duplicate check reads each listing's live Etsy\n"
     "  state from the record, and the record only knows it from this step (Hov deactivates and deletes in Shop Manager).\n"
     "rev12 2026-11-06 PST — step 8b: ready listings held"),
    ('''            cy.agent("herald", "publish", summary_tail=1)
''', '''            cy.agent("herald", "states", summary_tail=1)                     # rev13: live Etsy states onto the record, for the duplicate rule
            cy.agent("herald", "publish", summary_tail=1)
'''),
]

src = FOREMAN.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"foreman.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/foreman.py", "b/foreman.py")); sys.exit(0)
bak = ROOT / "out" / f"foreman.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-states"
shutil.copy2(FOREMAN, bak); print(f"backup {bak}")
try:
    FOREMAN.write_text(out); py_compile.compile(str(FOREMAN), doraise=True)
except Exception as e:
    shutil.copy2(bak, FOREMAN); sys.exit(f"FAILED, restored from backup: {e}")
print("foreman.py rev13 applied; compiles")
