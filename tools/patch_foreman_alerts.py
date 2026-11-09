#!/usr/bin/env python3
# patch_foreman_alerts-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Phone alert"). FOREMAN rev23: a short status alert to the phone after every real cycle, from the same `finally` that writes the report. Anchor-checked and idempotent; backs up to out/.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; TS = datetime.now().strftime("%Y-%m-%d-%H%M%S"); F = ROOT / "agents/foreman.py"; C = ROOT / "config/factory.yaml"
s = F.read_text(); c = C.read_text()
if "import notify" in s: print("already patched"); sys.exit(0)
FN = '''def phone_alert(steps, after, interrupted, minutes, backup_bad):
    """rev23: the report's headline for the phone. Counts and step names only: the public ntfy channel has no login."""
    bad = [f"{n} ({st.lower()})" for n, st, _, _ in steps if st in ("FAILED", "PARTIAL")]; L = []
    if interrupted: L.append(f"Did not finish: {str(interrupted)[:100]}")
    else: L.append(f"Finished in {minutes} min.")
    if bad: L.append("Problems: " + ", ".join(bad))
    if backup_bad: L.append("Backup needs a look.")
    for k, label in (("designs_pending", "designs to judge"), ("drafts_on_etsy", "drafts to publish"), ("dark_held", "held by the dark check")):
        if after.get(k): L.append(f"{after[k]} {label}")
    if isinstance(after.get("rules_held"), str): L.append("Listing rules could not be checked")
    elif after.get("rules_held"): L.append(f"{after['rules_held']} held by the listing rules")
    L.append("Full report: BENCH, Floor page")
    trouble = bool(interrupted or bad or backup_bad)
    return ("Elanel: nightly run NEEDS A LOOK" if trouble else notify.TITLE_OK), "\\n".join(L), (4 if trouble else 3), ("warning" if trouble else "white_check_mark")


'''
P = [('foreman-rev22-2026-11-09.py\n', 'foreman-rev23-2026-11-09.py\n'),
     ('rev22 2026-11-09 PST — the report:', 'rev23 2026-11-09 PST — a short status alert to the phone after every real cycle (agents/notify.py, ntfy; config alerts). `tools/patch_foreman_alerts.py`.\nrev22 2026-11-09 PST — the report:'),
     ('import listing_rules                  # agents/listing_rules.py', 'import notify                         # agents/notify.py (rev23)\nimport listing_rules                  # agents/listing_rules.py'),
     ('def _report(self, before, after, args, interrupted=None):\n', FN + 'def _report(self, before, after, args, interrupted=None):\n'),
     ('    if not self.dry:\n        (REPORTS / "latest.md").write_text(p.read_text())\n', '    if not self.dry:\n        (REPORTS / "latest.md").write_text(p.read_text())\n        title, body, prio, tags = phone_alert(self.steps, after, interrupted, int(took.total_seconds() // 60), bool(backup_lines()))   # rev23\n        notify.send(title, body, prio, tags)\n'),
     ('by FOREMAN rev22_', 'by FOREMAN rev23_')]
for a, _ in P:
    if s.count(a) != 1: sys.exit(f"anchor found {s.count(a)} times, nothing changed: {a[:60]!r}")
shutil.copy2(F, ROOT / "out" / f"foreman.py.bak-{TS}-patch-alerts"); shutil.copy2(C, ROOT / "out" / f"factory.yaml.bak-{TS}-patch-alerts")
for a, b in P: s = s.replace(a, b, 1)
F.write_text(s); C.write_text(c.rstrip("\n") + "\n\nalerts:                             # short status alerts to Hov's phone (Hov 2026-11-09: \"Phone alert\"); agents/notify.py\n  enabled: true\n  server: https://ntfy.sh           # public server, no login: alerts carry counts and step names only. The channel name is in ~/.config/elanel-factory/ntfy-topic\n")
try: py_compile.compile(str(F), doraise=True)
except py_compile.PyCompileError as e:
    shutil.copy2(ROOT / "out" / f"foreman.py.bak-{TS}-patch-alerts", F); shutil.copy2(ROOT / "out" / f"factory.yaml.bak-{TS}-patch-alerts", C); sys.exit(f"compile failed, restored: {e}")
print("patched")
