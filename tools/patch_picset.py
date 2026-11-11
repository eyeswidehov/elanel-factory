#!/usr/bin/env python3
# patch_picset-rev1-2026-11-10.py (Hov 2026-11-10: "Yes, build it"): TYPESET rev4o `clipart --only`, FOREMAN rev29 picset steps, defringe rev3 lists the sets, config nightly.picture_sets.
# Anchor-checked, idempotent; py_compile afterwards; restore the out/ backup on failure.
import py_compile, sys
from pathlib import Path
A = Path(__file__).resolve().parent.parent / "agents"
def patch(f, marker, R):
    s = f.read_text()
    if marker in s: print(f.name, "already patched"); return
    for a, b in R:
        if s.count(a) != 1: sys.exit(f"{f.name}: anchor not found once: {a[:70]!r}")
        s = s.replace(a, b)
    f.write_text(s)
    if f.suffix == ".py": py_compile.compile(str(f), doraise=True)
    print(f.name, "patched")
patch(A / "typeset.py", "rev4o", [
 ("typeset-rev4n-2026-11-10.py\n", "typeset-rev4o-2026-11-10.py\nrev4o 2026-11-10 PST — `clipart --art ... --only a,b`: only these pictures (agents/picset.py picks them).\n"),
 ("        ps = [(f.stem.replace(\"-\", \" \"), p) for f in fs if f.stem not in skip", "        if args.only: fs = [f for f in fs if f.stem in set(args.only.split(\",\"))]   # rev4o\n        ps = [(f.stem.replace(\"-\", \" \"), p) for f in fs if f.stem not in skip"),
 ("ca.add_argument(\"--defringe\", action=\"store_true\",", "ca.add_argument(\"--only\", default=\"\", help=\"rev4o: with --art: only these picture stems, comma separated\"); ca.add_argument(\"--defringe\", action=\"store_true\","),
])
patch(A / "foreman.py", "rev29", [
 ("foreman-rev28-2026-11-10.py\n", "foreman-rev29-2026-11-10.py\nrev29 2026-11-10 PST — config nightly.picture_sets: PICSET draws the next pictures in the image window, prepares BENCH Spots and builds bundle cards (agents/picset.py; Hov: western nights are pictures).\n"),
 ("        want_render = ((mid[\"briefs_unrendered\"] + mid[\"designs_fix\"] if nightly(\"picture_line\") else 0) + art) > 0   # rev21\n",
  "        pics = 0\n        if nightly(\"picture_sets\"):                                              # rev29\n            import picset\n            pics = picset.missing()\n        want_render = ((mid[\"briefs_unrendered\"] + mid[\"designs_fix\"] if nightly(\"picture_line\") else 0) + art + pics) > 0   # rev21; rev29\n"),
 ("            if art: cy.agent(\"typeset\", \"icons\", needs=\"comfy\")                                             # rev7\n",
  "            if art: cy.agent(\"typeset\", \"icons\", needs=\"comfy\")                                             # rev7\n            if pics: cy.agent(\"picset\", \"render\", needs=\"comfy\")                                            # rev29\n"),
 ("        cy.agent(\"mockup\", \"card\")                                            # rev14",
  "        if nightly(\"picture_sets\"):                                              # rev29: CPU only; a bundle is a BENCH card\n            cy.agent(\"picset\", \"prepare\"); cy.agent(\"picset\", \"build\")\n        cy.agent(\"mockup\", \"card\")                                            # rev14"),
 ("    if after.get(\"typeset_fix\"):                                                 # rev7\n",
  "    if nightly(\"picture_sets\"):                                                  # rev29\n        try:\n            import picset\n            n = picset.waiting_taps()\n            if n: L.append(f\"- {n} picture(s) waiting on BENCH Spots: tap the paper patches and mark them Done, or they stay out of bundles\")\n        except Exception as e:\n            L.append(f\"- could not count the pictures waiting on BENCH Spots: {e}\")\n    if after.get(\"typeset_fix\"):                                                 # rev7\n"),
])
patch(A / "defringe.py", "rev3 2026", [
 ("defringe-rev2-2026-11-10.py\n", "defringe-rev3-2026-11-10.py\nrev3 2026-11-10 PST — BENCH Spots also lists every defringe set in config/picture-sets.yaml.\n"),
 ("    return list((yaml.safe_load(CONFIG.read_text()).get(\"defringe\") or {}).get(\"art_folders\") or [])\n",
  "    folders = list((yaml.safe_load(CONFIG.read_text()).get(\"defringe\") or {}).get(\"art_folders\") or [])\n    sets = CONFIG.with_name(\"picture-sets.yaml\")\n    if sets.exists(): folders += [s[\"art\"] for s in yaml.safe_load(sets.read_text())[\"sets\"] if s.get(\"defringe\") and s[\"art\"] not in folders]\n    return folders\n"),
])
patch(A.parent / "config" / "factory.yaml", "picture_sets:", [
 ("  vision: true ", "  picture_sets: true                # PICSET: nightly picture sets from config/picture-sets.yaml (Hov 2026-11-10: \"Yes, build it\"); false stops the rendering and building\n  vision: true "),
])
