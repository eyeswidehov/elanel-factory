#!/usr/bin/env python3
"""
patch_brand_boundary-rev1-2026-11-15.py (Claude, 2026-11-15 PST). The brand boundary (agents/brand.py) wired into the agents that sell.
Anchor-checked and idempotent; each file is backed up to out/patches/brand-<date>/ first, must compile afterwards, and is restored on failure.
"""
import py_compile
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"brand-{datetime.now():%Y-%m-%d-%H%M}"
MARK = "brand.held("

P = {
"agents/herald.py": [
    ("import visionhold                     # agents/visionhold.py (rev33)\n",
     "import visionhold                     # agents/visionhold.py (rev33)\nimport brand                          # agents/brand.py (rev35): the EwDsgnCo / ewhaus boundary\n"),
    ("    for l in held:\n        print(f\"  {l['variant_id']}\\n    HELD: design is {statuses.get(l['variant_id'])}, not approved\")\n    p03 = QUEUE / \"03-designs.json\"                           # rev18",
     "    for l in held:\n        print(f\"  {l['variant_id']}\\n    HELD: design is {statuses.get(l['variant_id'])}, not approved\")\n"
     "    p03b = QUEUE / \"03-designs.json\"                          # rev35: the brand boundary, before anything else is looked at\n"
     "    owner = {v.get(\"variant_id\"): (d, v) for d in (json.loads(p03b.read_text()).get(\"designs\", []) if p03b.exists() else []) for v in d.get(\"variants\", [])}\n"
     "    walled = {}\n"
     "    for l in todo:\n"
     "        d_, v_ = owner.get(l[\"variant_id\"], (None, None))\n"
     "        why = brand.held(l, d_, card=v_, as_files=l.get(\"digital\", True), for_herald=True)\n"
     "        if why:\n"
     "            walled[l[\"variant_id\"]] = why; print(f\"  {l['variant_id']}\\n    HELD: {why}\")\n"
     "    todo = [l for l in todo if l[\"variant_id\"] not in walled]\n"
     "    p03 = QUEUE / \"03-designs.json\"                           # rev18"),
    ("print(f\"nothing ready to publish, {len(held)} held, ",
     "print(f\"nothing ready to publish, {len(held)} held, {len(walled)} held by the brand boundary, "),
    ("{len(held) + late} held (design not approved), {len(dark)} held (white on dark),",
     "{len(held) + late} held (design not approved), {len(walled)} held (brand boundary), {len(dark)} held (white on dark),"),
    ("                  ([] if L.get(\"status\") == \"ready\" else [f\"listing is {L.get('status')}\"]) + ctx.validate(L)\n",
     "                  ([] if L.get(\"status\") == \"ready\" else [f\"listing is {L.get('status')}\"]) + ctx.validate(L) + \\\n"
     "                  [w for w in [brand.held(L, as_files=L.get(\"digital\", True), for_herald=True)] if w]   # rev35\n"),
],
"agents/scribe.py": [
    ("import queuefile", "import brand  # rev21: the EwDsgnCo / ewhaus boundary\nimport queuefile"),
    ("                if re.fullmatch(r\"piece_\\d{2}\", v.get(\"name\") or \"\"):     # rev7",
     "                if brand.held(d, v, card=v, as_files=d.get(\"digital\", True), for_herald=True):   # rev21: SCRIBE writes EwDsgnCo shop copy only\n"
     "                    held += 1; log(f\"  {v['variant_id']}  HELD: {brand.held(d, v, card=v, as_files=d.get('digital', True), for_herald=True)}\"); continue\n"
     "                if re.fullmatch(r\"piece_\\d{2}\", v.get(\"name\") or \"\"):     # rev7"),
],
"agents/outlets.py": [
    ("        if v.get(\"status\") not in (\"approved\", \"hov_star\") or not L.get(\"digital\", True) or L.get(\"status\") != \"ready\" or not L.get(\"title\"): continue\n",
     "        if v.get(\"status\") not in (\"approved\", \"hov_star\") or not L.get(\"digital\", True) or L.get(\"status\") != \"ready\" or not L.get(\"title\"): continue\n"
     "        if brand.held(L, v, card=v, as_files=True, for_herald=True): continue      # brand boundary: EwDsgnCo files only\n"),
],
"agents/social.py": [
    ("        if (v.get(\"vision\") or {}).get(\"status\") == \"FAIL\" and not v.get(\"vision_ok\"): continue      # a design held by the vision check is not advertised\n",
     "        if (v.get(\"vision\") or {}).get(\"status\") == \"FAIL\" and not v.get(\"vision_ok\"): continue      # a design held by the vision check is not advertised\n"
     "        if brand.held(L[vid], v, card=v, for_herald=True): continue     # brand boundary: these kits advertise EwDsgnCo listings only\n"),
],
"agents/hardgoods.py": [
    ("        row = picks.get(v[\"variant_id\"]) or {}\n        for pkey in C[\"products\"]:",
     "        row = picks.get(v[\"variant_id\"]) or {}\n"
     "        if brand.held(d, card=v, for_herald=True):                     # brand boundary: these are EwDsgnCo shirts; ewhaus gets its own path\n"
     "            continue\n"
     "        for pkey in C[\"products\"]:"),
],
}
IMPORTS = {"agents/outlets.py": "import brand  # the EwDsgnCo / ewhaus boundary\n", "agents/social.py": "import brand  # the EwDsgnCo / ewhaus boundary\n", "agents/hardgoods.py": "import brand  # the EwDsgnCo / ewhaus boundary\n"}


def main():
    BK.mkdir(parents=True, exist_ok=True); bad = 0
    for rel, edits in P.items():
        f = ROOT / rel; src = f.read_text()
        if MARK in src:
            print(f"{rel}: already patched"); continue
        shutil.copy2(f, BK / f.name); new = src
        for old, rep in edits:
            if new.count(old) != 1:
                print(f"{rel}: anchor found {new.count(old)} times, not patched:\n  {old[:90]!r}"); new = None; break
            new = new.replace(old, rep)
        if new is None:
            bad += 1; continue
        if rel in IMPORTS:
            lines = new.split("\n"); i = max(n for n, l in enumerate(lines[:80]) if l.startswith(("import ", "from ")))
            lines.insert(i + 1, IMPORTS[rel].rstrip("\n")); new = "\n".join(lines)
        f.write_text(new)
        try:
            py_compile.compile(str(f), doraise=True); print(f"{rel}: patched")
        except py_compile.PyCompileError as e:
            shutil.copy2(BK / f.name, f); bad += 1; print(f"{rel}: did not compile, restored: {e}")
    print(f"backups in {BK.relative_to(ROOT)}"); sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
