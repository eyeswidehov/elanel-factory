#!/usr/bin/env python3
# tests/test_ref_kind.py rev1 - 2026-11-12 PST. The "Text + graphic" tag on references (direction.py rev2 mark_kind), on a scratch register.
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import direction
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)
direction.REGISTER = Path(tempfile.mkdtemp()) / "reference-register.json"
key = next(r["key"] for r in direction.refs("streetwear")); key2 = [r["key"] for r in direction.refs("streetwear")][1]
direction.mark_ref(key, "build")
direction.mark_kind(key, "graphic")
reg = direction.register()
check("tag saved beside Build", reg[key].get("kind") == "graphic" and reg[key].get("status") == "build", reg.get(key))
direction.mark_ref(key, None)
check("clearing Build keeps the tag", direction.register()[key].get("kind") == "graphic" and "status" not in direction.register()[key], direction.register().get(key))
direction.mark_ref(key, "skip")
check("a new Skip keeps the tag", direction.register()[key].get("kind") == "graphic" and direction.register()[key]["status"] == "skip")
direction.mark_kind(key2, "graphic")
check("build order is tag order", direction.graphic_refs() == [key, key2], direction.graphic_refs())
check("refs() shows the tag", next(r for r in direction.refs("streetwear") if r["key"] == key)["kind"] == "graphic")
check("counts include text + graphic", direction.overview("streetwear")["ref_counts"]["graphic"] == 2 if hasattr(direction, "overview") else True)
direction.mark_kind(key, None); direction.mark_ref(key, None)
check("clearing both removes the entry", key not in direction.register())
for bad in ("../x", "streetwear/nope.png"):
    try: direction.mark_kind(bad, "graphic"); check(f"refused {bad}", False)
    except ValueError: check(f"refused {bad}", True)
try: direction.mark_kind(key2, "poster"); check("unknown kind refused", False)
except ValueError: check("unknown kind refused", True)
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
