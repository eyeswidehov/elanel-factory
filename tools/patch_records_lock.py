#!/usr/bin/env python3
# patch_records_lock-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Yes, fix that first"; pipeline audit Critical 1). queuefile rev3: one lock for 05-listings.json and 07-published.json, held by a writing
# command for its whole run, and a crash-safe save. Every writer goes through it; a save without the lock raises.
# Anchor-checked and idempotent; backs up to out/; restores everything on a compile failure.
import py_compile, re, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; TS = datetime.now().strftime("%Y-%m-%d-%H%M%S")
paths = {n: ROOT / n for n in ("agents/queuefile.py", "agents/herald.py", "agents/scribe.py", "tools/retag.py", "tools/retitle.py", "tools/dpi_fix.py", "tools/live_cleanup.py")}
S = {n: p.read_text() for n, p in paths.items()}
if "def save_records" in S["agents/queuefile.py"]: print("already patched"); sys.exit(0)
NEW = '''

# ---- rev3: the listing records (05-listings.json, 07-published.json) -----------------------------------------------------------
_records_lock = None


def hold_records(queue_dir: Path, who: str, wait: float | None = None):
    """Exclusive lock on the listing records, held until this process ends (the system frees it even after a crash). Call it BEFORE loading 05 or 07.
    A second writer waits, then stops with exit code 3 and says who has the lock. The wait is RECORDS_LOCK_WAIT seconds, 900 by default."""
    global _records_lock
    if _records_lock is not None:
        return
    wait = float(os.environ.get("RECORDS_LOCK_WAIT", 900)) if wait is None else wait
    fh = open(Path(queue_dir) / ".records.lock", "a+"); t0 = time.time(); told = False
    while True:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB); break
        except BlockingIOError:
            fh.seek(0); holder = fh.read().strip() or "another job"
            if time.time() - t0 >= wait:
                print(f"BUSY: the listing records are in use by {holder}. Nothing was changed; run this again when that finishes.", flush=True); sys.exit(3)
            if not told:
                print(f"waiting for the listing records (in use by {holder}) ...", flush=True); told = True
            time.sleep(min(1.0, max(wait / 10, 0.05)))
    fh.seek(0); fh.truncate(); fh.write(f"{who} (pid {os.getpid()}, since {datetime.now():%H:%M:%S})"); fh.flush()
    _records_lock = fh


def save_records(path: Path, data):
    """Write 05 or 07 so that a crash leaves the old file or the new one, never half of one. The last version stays beside it as <name>.prev. Refuses without hold_records."""
    if _records_lock is None:
        raise RuntimeError(f"save_records({Path(path).name}) without hold_records: the listing records must be locked before they are loaded")
    path = Path(path); tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w") as f:
        f.write(json.dumps(data, indent=2)); f.flush(); os.fsync(f.fileno())
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".prev"))
    os.replace(tmp, path)
    d = os.open(path.parent, os.O_RDONLY)
    try: os.fsync(d)
    finally: os.close(d)
'''
P = {
 "agents/queuefile.py": [
  ('queuefile-rev2-2026-11-01.py\n', 'queuefile-rev3-2026-11-09.py\n'),
  ('rev2 2026-11-01 16:55 PST — update_json()', 'rev3 2026-11-09 PST — hold_records() and save_records(): the listing records 05 and 07 get one lock for a whole command and a crash-safe save (pipeline audit Critical 1).\nrev2 2026-11-01 16:55 PST — update_json()'),
  ('import fcntl\nimport json\n', 'import fcntl\nimport json\nimport os\nimport shutil\nimport sys\nimport time\n'),
  ('def read_json(p: Path, default):', NEW.lstrip("\n") + '\n\ndef read_json(p: Path, default):'),
 ],
 "agents/herald.py": [
  ('    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"\n    {"auth": do_auth,', '    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"\n    if cmd in ("publish", "test", "states") or (cmd in ("update", "attributes", "live-photos", "band-photos") and "--apply" in sys.argv):   # queuefile rev3\n        queuefile.hold_records(QUEUE, f"herald {cmd}")\n    {"auth": do_auth,'),
 ],
 "agents/scribe.py": [
  ('    concepts = {c["concept_id"]: c for c in json.loads((QUEUE / "01-concepts.json").read_text())["queue"]}\n    designs = json.loads((QUEUE / "03-designs.json").read_text())["designs"] if (QUEUE / "03-designs.json").exists() else []\n    if args.attributes:\n',
   '    queuefile.hold_records(QUEUE, "scribe")                               # queuefile rev3: before 05 is read\n    concepts = {c["concept_id"]: c for c in json.loads((QUEUE / "01-concepts.json").read_text())["queue"]}\n    designs = json.loads((QUEUE / "03-designs.json").read_text())["designs"] if (QUEUE / "03-designs.json").exists() else []\n    if args.attributes:\n'),
 ],
 "tools/live_cleanup.py": [
  ('    (Q / "07-published.json").write_text(json.dumps(pub, indent=2)); (Q / "05-listings.json").write_text(json.dumps(lis, indent=2))\n', '    queuefile.save_records(Q / "07-published.json", pub); queuefile.save_records(Q / "05-listings.json", lis)\n'),
  ('def credit(a):\n', 'def credit(a):\n    if a.apply: queuefile.hold_records(Q, "live_cleanup credit")\n'),
  ('def swap(a):\n    """', 'def swap(a):\n    if a.apply: queuefile.hold_records(Q, "live_cleanup swap")\n    """'),
 ],
}
for n, name in (("tools/retag.py", "retag apply"), ("tools/retitle.py", "retitle apply")):
    P[n] = [('def apply(a):\n', f'def apply(a):\n    if a.apply: queuefile.hold_records(Q, "{name}")\n')]
P["tools/dpi_fix.py"] = [('def upload(a):\n', 'def upload(a):\n    if a.apply: queuefile.hold_records(Q, "dpi_fix upload")\n')]
for n, a in (("agents/herald.py", "import darkcheck                      # agents/darkcheck.py (rev18)\n"), ("agents/scribe.py", "import titlerules                     # agents/titlerules.py (rev18)\n"),
             ("tools/retag.py", "import scribe, herald, tagrules\n"), ("tools/retitle.py", "import herald, listing_rules, retag, scribe, tagrules, titlerules\n"),
             ("tools/dpi_fix.py", "import herald, pngdpi, retag\n"), ("tools/live_cleanup.py", "import herald, listing_rules, retag, dpi_fix, scribe\n")):
    P[n].append((a, a + "import queuefile                      # rev3: the listing records' lock and save\n"))
for n, L in P.items():
    for a, _ in L:
        if S[n].count(a) != 1: sys.exit(f"{n}: anchor found {S[n].count(a)} times, nothing changed: {a[:60]!r}")
W = re.compile(r"\b(pub_path|pub_p|lis_p|lpath)\.write_text\(json\.dumps\((pub|lis|existing|data), indent=2\)\)")
for n, L in P.items():
    for a, b in L: S[n] = S[n].replace(a, b, 1)
counts = {}
for n in paths:
    if n == "agents/queuefile.py": continue
    S[n], k = W.subn(lambda m: f"queuefile.save_records({m[1]}, {m[2]})", S[n]); counts[n] = k
print(counts)
for n, p in paths.items(): shutil.copy2(p, ROOT / "out" / f"{p.name}.bak-{TS}-patch-records")
for n, p in paths.items(): p.write_text(S[n])
try:
    for p in paths.values(): py_compile.compile(str(p), doraise=True)
except py_compile.PyCompileError as e:
    for n, p in paths.items(): shutil.copy2(ROOT / "out" / f"{p.name}.bak-{TS}-patch-records", p)
    sys.exit(f"compile failed, restored: {e}")
print("patched; backups out/*.bak-" + TS + "-patch-records")
