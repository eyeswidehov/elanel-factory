#!/usr/bin/env python3
# patch_nightly_switches-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Yes, add them"; pipeline audit High 5). FOREMAN rev21: config nightly.picture_line and nightly.auto_draft; HERALD `publish --max N`.
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; TS = datetime.now().strftime("%Y-%m-%d-%H%M%S")
Fs = {"f": ROOT / "agents/foreman.py", "h": ROOT / "agents/herald.py", "c": ROOT / "config/factory.yaml"}; S = {k: p.read_text() for k, p in Fs.items()}
if "def nightly" in S["f"]: print("already patched"); sys.exit(0)
P = {"f": [
 ('foreman-rev20-2026-11-09.py\n', 'foreman-rev21-2026-11-09.py\n'),
 ('rev20 2026-11-09 PST — config scout.enabled', 'rev21 2026-11-09 PST — config nightly.picture_line (forge and studio, off: Hov scrapped render-and-judge 2026-11-06) and nightly.auto_draft (herald publish, off; on, capped by max_new_drafts_per_night). `tools/patch_nightly_switches.py`.\nrev20 2026-11-09 PST — config scout.enabled'),
 ('def scout_due() -> tuple[bool, str]:\n', 'def nightly(key, default=False):\n    """rev21: a nightly-cycle switch from config/factory.yaml; read at the moment it is needed."""\n    return (yaml.safe_load((ROOT / "config/factory.yaml").read_text()).get("nightly") or {}).get(key, default)\n\n\ndef scout_due() -> tuple[bool, str]:\n'),
 ('            cy.agent("forge", "brief", needs="llama", summary_tail=2)\n', '            if nightly("picture_line"):                                          # rev21\n                cy.agent("forge", "brief", needs="llama", summary_tail=2)\n            else:\n                cy.steps.append(("forge brief", "skipped", 0, "picture line off in config"))\n'),
 ('        want_render = (mid["briefs_unrendered"] + mid["designs_fix"] + art) > 0\n', '        want_render = ((mid["briefs_unrendered"] + mid["designs_fix"] if nightly("picture_line") else 0) + art) > 0   # rev21\n'),
 ('            cy.agent("forge", "render", "--limit", str(args.render_limit), needs="comfy", summary_tail=2)   # rev3: cap per cycle\n', '            if nightly("picture_line"): cy.agent("forge", "render", "--limit", str(args.render_limit), needs="comfy", summary_tail=2)   # rev3: cap per cycle; rev21\n'),
 ('        cy.agent("studio", "files")\n', '        if nightly("picture_line"):                                              # rev21: approved picture designs without files stay as they are\n            cy.agent("studio", "files")\n        else:\n            cy.steps.append(("studio files", "skipped", 0, "picture line off in config"))\n'),
 ('            cy.agent("herald", "publish", summary_tail=1)\n', '            if nightly("auto_draft"):                                            # rev21\n                cy.agent("herald", "publish", "--max", str(int(nightly("max_new_drafts_per_night", 5))), summary_tail=1)\n            else:\n                cy.steps.append(("herald publish", "skipped", 0, "automatic drafting off in config; by hand: herald.py publish --max N"))\n'),
 ],
 "h": [('     "publish": lambda: do_publish(None, sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else None),', '     "publish": lambda: do_publish(int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else None, sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else None),')],
}
for k, L in P.items():
    for a, _ in L:
        if S[k].count(a) != 1: sys.exit(f"{k}: anchor found {S[k].count(a)} times, nothing changed: {a[:60]!r}")
for k, p in Fs.items(): shutil.copy2(p, ROOT / "out" / f"{p.name}.bak-{TS}-patch-nightly")
for k, L in P.items():
    for a, b in L: S[k] = S[k].replace(a, b, 1)
S["c"] = S["c"].rstrip("\n") + '\n\nnightly:                            # switches for the nightly cycle; read when each step is reached\n  picture_line: false               # FORGE brief and render, STUDIO files. Off: Hov scrapped render-and-judge 2026-11-06; the 63 approved picture designs without files stay as they are\n  auto_draft: false                 # HERALD creating new Etsy drafts in the cycle. Off until Hov says; by hand: herald.py publish --max N\n  max_new_drafts_per_night: 5       # used when auto_draft is on (Claude\'s default)\n'
for k, p in Fs.items(): p.write_text(S[k])
try:
    for k in ("f", "h"): py_compile.compile(str(Fs[k]), doraise=True)
except py_compile.PyCompileError as e:
    for k, p in Fs.items(): shutil.copy2(ROOT / "out" / f"{p.name}.bak-{TS}-patch-nightly", p)
    sys.exit(f"compile failed, restored: {e}")
print("patched")
