#!/usr/bin/env python3
# patch_foreman_backup.py rev1 - 2026-11-07 22:40 PST
# FOREMAN rev17 (Hov 2026-11-07: back up out/ and anything else that needs it): at the end of every cycle, after HERALD and before the
# report, FOREMAN runs `tools/backup.py run --auto` (restic to the ElanelBackups SSD: the factory set every time, models weekly).
#   - it runs in `finally`, so a cycle that failed part-way is still backed up; not after SIGTERM/SIGINT (systemd timeout or Ctrl-C:
#     get out fast), and not in a dry run.
#   - Needs you: the backup did not run (SSD unplugged, no repository, no password file) or failed, or the last good factory backup is
#     more than 2 days old. The report's footer line gives the last good factory snapshot.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
STAMP = time.strftime("%Y-%m-%d-%H%M%S")
F = ROOT / "agents" / "foreman.py"
MARK = "foreman-rev17-2026-11-07.py"

BACKUP_FN = '''def backup_lines() -> list[str]:
    """rev17: Needs-you lines from out/status/backup.json (tools/backup.py)."""
    p = OUT / "status" / "backup.json"
    if not p.exists():
        return ["- **No backup has ever run.** `python3 tools/backup.py run --set all` once by hand (see CLAUDE.md BACKUP)"]
    st = json.loads(p.read_text())
    L, la, fac = [], st.get("last_attempt") or {}, st.get("factory") or {}
    if la and not la.get("ok"):
        L.append(f"- **Backup did not run or failed** ({la.get('when', '?')[:16]}): {la.get('why', '')}. `python3 tools/backup.py status`")
    if fac.get("ok") and fac.get("when"):
        age = (datetime.now() - datetime.fromisoformat(fac["when"])).total_seconds() / 86400
        if age > 2:
            L.append(f"- **Last good backup is {age:.0f} days old** ({fac['when'][:16]}). Plug in the ElanelBackups SSD")
    elif not fac.get("ok"):
        L.append("- **No good factory backup on record.** `python3 tools/backup.py status`")
    return L


def backup_footer() -> str:
    p = OUT / "status" / "backup.json"
    fac = (json.loads(p.read_text()).get("factory") or {}) if p.exists() else {}
    return (f"- last good factory backup: {fac['when'][:16]}, snapshot {str(fac.get('snapshot'))[:8]}, {fac.get('bytes_total', 0) / 1e9:.1f} GB"
            if fac.get("ok") else "- last good factory backup: none")


def scout_due() -> tuple[bool, str]:'''

EDITS = [
    ("foreman-rev16-2026-11-07.py\n", MARK + "\n"),
    ("rev16 2026-11-07 PST — the report lists",
     "rev17 2026-11-07 PST — `tools/backup.py run --auto` (restic to the ElanelBackups SSD) at the end of every cycle, from `finally`, not after a\n"
     "  signal or in a dry run; Needs you when it did not run, failed, or the last good backup is over 2 days old. `tools/patch_foreman_backup.py`.\n"
     "rev16 2026-11-07 PST — the report lists"),
    ("def scout_due() -> tuple[bool, str]:", BACKUP_FN),
    ('''    finally:
        LOCK.unlink(missing_ok=True)
        try:
            after = pending_counts()''',
     '''    finally:
        if not cy.dry and not (interrupted and interrupted in ("SIGTERM", "SIGINT")):   # rev17: back up, unless asked to stop
            try:
                cy.agent("backup", "run", "--auto", where=ROOT / "tools", summary_tail=2)
            except Exception as e:
                log(f"  !! backup step crashed: {e}")
        LOCK.unlink(missing_ok=True)
        try:
            after = pending_counts()'''),
    ('''    L.append("")
    if after["drafts_on_etsy"]:                                                  # rev16: the checklist itself''',
     '''    L.extend(backup_lines())                                                    # rev17
    L.append("")
    if after["drafts_on_etsy"]:                                                  # rev16: the checklist itself'''),
    ('''    for k, label in keys:
        L.append(f"- {label}: {before[k]} → {after[k]}")''',
     '''    for k, label in keys:
        L.append(f"- {label}: {before[k]} → {after[k]}")
    L.append(backup_footer())                                                    # rev17'''),
    ('''PDT by FOREMAN rev16_''', '''PDT by FOREMAN rev17_'''),
]

src = F.read_text()
if MARK in src:
    print(f"foreman.py already patched ({MARK}); skipped"); sys.exit(0)
out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"foreman.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/foreman.py", "b/foreman.py")); sys.exit(0)
bak = ROOT / "out" / f"foreman.py.bak-{STAMP}-pre-backup"
shutil.copy2(F, bak); print(f"backup {bak}")
try:
    F.write_text(out); py_compile.compile(str(F), doraise=True)
except Exception as e:
    shutil.copy2(bak, F); sys.exit(f"foreman.py FAILED, restored from backup: {e}")
print(f"foreman.py: patched ({MARK}); compiles")
