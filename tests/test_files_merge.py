#!/usr/bin/env python3
# test_files_merge-rev1-2026-11-09.py
# Created 2026-11-09 23:20 PST (pipeline audit Medium 3). A deck run that started before Hov released a design with `dark-ok` must not erase
# the release when it saves: writers hand queuefile only the keys of `files` they changed (`files_update`). Scratch file only.
# Run: .venv/bin/python tests/test_files_merge.py
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "agents")); import queuefile
p = Path(tempfile.mkdtemp()) / "03-designs.json"
p.write_text(json.dumps({"designs": [{"concept_id": "c", "variants": [{"variant_id": "v", "files": {"print_png": "a.png", "dark_check": {"ok": False}}}]}]}))
w = queuefile.DesignsWriter(p); w.patch("c", "v", files_update={"dark_check": {"ok": False, "ok_by": "hov"}}); w.flush()   # Hov releases it
w = queuefile.DesignsWriter(p); w.patch("c", "v", files_update={"mockups": ["m.jpg"], "deck_at": "t"}); w.flush()          # the deck run saves
f = json.loads(p.read_text())["designs"][0]["variants"][0]["files"]
ok = f["dark_check"].get("ok_by") == "hov" and f["mockups"] == ["m.jpg"] and f["print_png"] == "a.png"
print(f); print("PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
