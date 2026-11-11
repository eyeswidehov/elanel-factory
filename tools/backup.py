#!/usr/bin/env python3
"""
backup-rev2-2026-11-09.py
rev2 2026-11-09 23:50 PST — pipeline audit Low 4: a path in a set that no longer exists makes the set FAILED (it was skipped and counted ok);
  `run --auto` runs `restic check` (read-only) every config backup.check_every_days (7) and records it in out/status/backup.json "check".
Elanel factory backup (Hov 2026-11-07: "we should backup the out folder and any other folder that needs to be backed up").
Created: 2026-11-07 22:25 PST (rev1)

restic (0.18.1, Ubuntu's package) to a repository on the external SSD labelled ElanelBackups (Samsung T7, ext4). restic encrypts,
keeps dated snapshots and stores only what changed, so a bad queue write can be undone by restoring an older snapshot.

Two sets:
  factory  the repo folder (out/, queue/, refs/, catalog/blanks/, _ref/, code incl. uncommitted work) minus .env, .venv and caches,
           plus the systemd user units and Claude's memory for this project. About 7 GB. Every run.
  models   ~/models, ~/comfy-models, ~/comfy-outputs (about 88 GB, can be downloaded again but slowly). Weekly with --auto.
.env is NEVER included (hard rule 3): Hov keeps his own copy of it.

Commands:
  run [--set factory|models|all] [--auto] [--dry-run]   back up; --auto = factory, plus models when its last snapshot is 7+ days old
  status                                                 last result per set (out/status/backup.json) and the repository's snapshots
  check                                                  restic check (reads the repository's structure, not every byte)
  images [--dry-run]                                     podman save the two distrobox images (ComfyUI is tagged :latest; this keeps the
                                                         exact working version) into <ssd>/elanel-factory-images/
Settings live in config/factory.yaml `backup:`. The password is read by restic from the password file; this script never opens it.
Writes out/status/backup.json. Exit 1 on failure, 2 when the SSD or the repository is not ready.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()
STATUS = ROOT / "out" / "status" / "backup.json"
CONFIG = ROOT / "config" / "factory.yaml"


def cfg() -> dict:
    return yaml.safe_load(CONFIG.read_text())["backup"]


def X(p: str) -> str:
    return os.path.expanduser(p)


def load_status() -> dict:
    return json.loads(STATUS.read_text()) if STATUS.exists() else {}


def save_status(st: dict):
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    STATUS.write_text(json.dumps(st, indent=1))


def ensure_mounted(c: dict) -> tuple[bool, str]:
    """The SSD must be mounted at its mountpoint. If it is plugged in but not mounted, mount it through udisks (as the desktop would)."""
    mnt = Path(c["mountpoint"])
    if os.path.ismount(mnt):
        return True, f"SSD mounted at {mnt}"
    dev = Path("/dev/disk/by-label") / c["label"]
    if not dev.exists():
        return False, f"SSD '{c['label']}' is not plugged in"
    r = subprocess.run(["udisksctl", "mount", "-b", str(dev)], capture_output=True, text=True)
    if os.path.ismount(mnt):
        return True, f"SSD mounted at {mnt} ({r.stdout.strip()})"
    return False, f"SSD '{c['label']}' did not mount at {mnt}: {(r.stderr or r.stdout).strip()[:200]}"


def env(c: dict) -> dict:
    e = dict(os.environ)
    e["RESTIC_REPOSITORY"] = X(c["repository"])
    e["RESTIC_PASSWORD_FILE"] = X(c["password_file"])
    return e


def ready(c: dict) -> tuple[bool, str]:
    ok, why = ensure_mounted(c)
    if not ok:
        return False, why
    if not Path(X(c["password_file"])).exists():
        return False, f"no password file at {c['password_file']} (Hov creates it; see CLAUDE.md BACKUP)"
    if not (Path(X(c["repository"])) / "config").exists():
        return False, f"no restic repository at {c['repository']} yet (Hov runs restic init once; see CLAUDE.md BACKUP)"
    return True, why


def backup_set(c: dict, name: str, dry: bool) -> dict:
    s = c["sets"][name]
    paths = [X(p) for p in s["paths"] if Path(X(p)).exists()]
    missing = [p for p in s["paths"] if not Path(X(p)).exists()]
    cmd = ["restic", "backup", "--json", "--one-file-system", "--exclude-caches", "--tag", f"elanel-factory,{name}"]
    for ex in s.get("exclude", []):
        cmd += ["--exclude", X(ex)]
    if dry:
        cmd.append("--dry-run")
    t0 = time.time()
    r = subprocess.run(cmd + paths, capture_output=True, text=True, env=env(c))
    summary = {}
    for line in r.stdout.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("message_type") == "summary":
            summary = m
    errs = [json.loads(l).get("error", {}).get("message", l) for l in r.stdout.splitlines() if '"message_type":"error"' in l][:5]
    out = {"factory": "elanel-etsy", "set": name, "when": datetime.now().isoformat(timespec="seconds"), "dry_run": dry,
           "ok": r.returncode == 0 and not missing, "exit": r.returncode, "seconds": round(time.time() - t0, 1), "paths": paths, "missing_paths": missing,   # rev2: a gone path fails the set
           "snapshot": summary.get("snapshot_id"), "files_new": summary.get("files_new"), "files_changed": summary.get("files_changed"),
           "files_total": summary.get("total_files_processed"), "bytes_total": summary.get("total_bytes_processed"),
           "bytes_added": summary.get("data_added"), "errors": errs or ([r.stderr.strip()[-300:]] if r.returncode and r.stderr.strip() else [])}
    # restic exit 3 = snapshot made but some files could not be read (restic docs): keep the snapshot, report it as not ok
    return out


def gb(n) -> str:
    return "?" if n is None else f"{n / 1e9:.2f} GB"


def cmd_run(a):
    c = cfg()
    ok, why = ready(c)
    st = load_status()
    if not ok:
        st["last_attempt"] = {"when": datetime.now().isoformat(timespec="seconds"), "ok": False, "why": why}
        if not a.dry_run:
            save_status(st)
        print(f"backup NOT run: {why}")
        sys.exit(2)
    sets = ["factory", "models"] if a.set == "all" else [a.set]
    if a.auto:
        sets = ["factory"]
        last = (st.get("models") or {}).get("when")
        if not last or (datetime.now() - datetime.fromisoformat(last)).days >= c.get("models_every_days", 7):
            sets.append("models")
    failed = False
    for name in sets:
        print(f"backing up {name} ...", flush=True)
        res = backup_set(c, name, a.dry_run)
        failed |= not res["ok"]
        if not a.dry_run:
            st[name] = res
        print(f"  {name}: {'ok' if res['ok'] else 'FAILED (exit %s)' % res['exit']}, {res['seconds']} s, snapshot {res['snapshot']}, "
              f"{res['files_total']} files / {gb(res['bytes_total'])} seen, {res['files_new']} new, {res['files_changed']} changed, {gb(res['bytes_added'])} added"
              + (f"; missing: {res['missing_paths']}" if res["missing_paths"] else "") + (f"; errors: {res['errors']}" if res["errors"] else ""))
    if a.auto and not a.dry_run and not failed:                   # rev2 (audit Low 4): restic check (read-only) every check_every_days
        last = (st.get("check") or {}).get("when"); last_ok = (st.get("check") or {}).get("ok")   # rev3: a failed check is retried next run
        if not last or not last_ok or (datetime.now() - datetime.fromisoformat(last)).days >= c.get("check_every_days", 7):
            t0 = time.time(); r = subprocess.run(["restic", "check"], capture_output=True, text=True, env=env(c))
            st["check"] = {"when": datetime.now().isoformat(timespec="seconds"), "ok": r.returncode == 0, "seconds": round(time.time() - t0, 1),
                           "tail": (r.stdout + r.stderr).strip()[-300:]}
            failed |= r.returncode != 0
            print(f"  restic check: {'no errors' if r.returncode == 0 else 'FAILED'} ({st['check']['seconds']} s)")
    st["last_attempt"] = {"when": datetime.now().isoformat(timespec="seconds"), "ok": not failed, "why": why}
    if not a.dry_run:
        save_status(st)
    sys.exit(1 if failed else 0)


def cmd_status(a):
    st = load_status()
    for name in ("factory", "models"):
        r = st.get(name)
        print(f"{name}: " + (f"{r['when']} {'ok' if r['ok'] else 'FAILED'} snapshot {r['snapshot']} {gb(r['bytes_total'])}" if r else "never backed up"))
    la = st.get("last_attempt")
    if la:
        print(f"last attempt: {la['when']} {'ok' if la['ok'] else 'NOT ok: ' + la.get('why', '')}")
    c = cfg()
    ok, why = ready(c)
    if ok:
        sys.stdout.flush()                                          # our lines first, then restic's table
        subprocess.run(["restic", "snapshots", "--compact"], env=env(c))
    else:
        print(f"repository not readable now: {why}")


def cmd_check(a):
    c = cfg()
    ok, why = ready(c)
    if not ok:
        sys.exit(f"{why}")
    t0 = time.time(); rc = subprocess.run(["restic", "check"], env=env(c)).returncode   # rev3: a hand check is recorded too
    st = load_status(); st["check"] = {"when": datetime.now().isoformat(timespec="seconds"), "ok": rc == 0, "seconds": round(time.time() - t0, 1),
                                       "tail": "run by hand: " + ("no errors" if rc == 0 else f"exit {rc}")}
    save_status(st); sys.exit(rc)


def cmd_images(a):
    c = cfg()
    ok, why = ensure_mounted(c)
    if not ok:
        sys.exit(why)
    dest = Path(c["mountpoint"]) / "elanel-factory-images"
    for img in c["images"]:
        iid = subprocess.run(["podman", "image", "inspect", "--format", "{{.Id}}", img], capture_output=True, text=True).stdout.strip()
        f = dest / (img.replace("/", "_").replace(":", "_") + f"-{iid[:12]}.tar")
        if f.exists():
            print(f"{img}: already saved as {f.name}"); continue
        print(f"{img}: save -> {f}" + (" (dry run)" if a.dry_run else ""), flush=True)
        if not a.dry_run:
            dest.mkdir(exist_ok=True)
            r = subprocess.run(["podman", "save", "-o", str(f), img])
            if r.returncode:
                f.unlink(missing_ok=True); sys.exit(f"podman save failed for {img}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--set", choices=["factory", "models", "all"], default="factory")
    r.add_argument("--auto", action="store_true"); r.add_argument("--dry-run", action="store_true")
    sub.add_parser("status"); sub.add_parser("check")
    i = sub.add_parser("images"); i.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"run": cmd_run, "status": cmd_status, "check": cmd_check, "images": cmd_images}[a.cmd](a)


if __name__ == "__main__":
    main()
