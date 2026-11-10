#!/usr/bin/env python3
"""
queuefile-rev4-2026-11-10.py
rev4 2026-11-10 00:15 PST — a patch may carry `files_update={...}`: those keys are merged into the variant's `files` as the file is NOW, under the lock,
  so a long run no longer writes back a whole `files` copy from when it started (audit Medium 3). tests/test_files_merge.py.
Elanel Agent Factory — shared, race-safe writes to the queue files
Created: 2026-10-31 05:30 PDT  (rev1)
rev3 2026-11-09 PST — hold_records() and save_records(): the listing records 05 and 07 get one lock for a whole command and a crash-safe save (pipeline audit Critical 1).
rev2 2026-11-01 16:55 PST — update_json(): the same lock + fresh read + atomic write for any queue file. 01-concepts.json
  (BENCH decide, SCOUT merge, WARDEN) and 02-briefs.json (FORGE brief) were still rewritten unlocked from stale copies.

Why: FORGE render, LENS and STUDIO each loaded 03-designs.json once, worked for minutes to hours, and wrote the
whole file back from that stale copy. Every BENCH decision Hov made in that window was reverted by the next write.
Reproduced 2026-10-31 05:15 (lens.py --all running; a BENCH undo came back as rejected when LENS finished).

Rule: nobody writes 03-designs.json from memory. An agent re-reads the file under a lock, applies ONLY the fields it
owns on ONLY the variants it touched, and writes. BENCH takes the same lock around its read-modify-write.

  patches  {(concept_id, variant_id): {field: value, ...}}   fields merged into an existing variant (agent-owned keys)
  appends  {concept_id: [variant_record, ...]}               new variants; skipped if the variant_id already exists
  meta     {concept_id: {keyword, niche, digital, concept_summary}}   used only to create a concept that is not in the file yet

Owned fields, by convention (BENCH owns status / reasons / note / decided_at on judged variants):
  FORGE   new variant records; on a fixed original: status="superseded", fix_state
  LENS    "lens"
  STUDIO  "files"
"""

import fcntl
import json
import os
import shutil
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


@contextmanager
def locked(path: Path):
    """Exclusive advisory lock on <path>.lock for the duration of a read-modify-write."""
    lp = path.with_suffix(path.suffix + ".lock")
    lp.parent.mkdir(parents=True, exist_ok=True)
    with open(lp, "a+") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


# ---- rev3: the listing records (05-listings.json, 07-published.json) -----------------------------------------------------------
_records_lock = None
_backup_after = False
ROOT = Path(__file__).resolve().parent.parent


def _backup_on_exit():
    """rev4 (audit High 6): a command that changed the real listing records starts one factory backup as it exits, in the background.
    Off with config backup.after_record_writes: false; skipped inside a FOREMAN cycle (it backs up at the end) and for scratch copies."""
    try:
        import subprocess, yaml
        if not ((yaml.safe_load((ROOT / "config" / "factory.yaml").read_text()) or {}).get("backup") or {}).get("after_record_writes", True):
            return
        log = ROOT / "out" / "status" / "backup-after-writes.log"; log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a") as f:
            f.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] after {' '.join(sys.argv)[:200]}\n"); f.flush()
            subprocess.Popen([sys.executable, str(ROOT / "tools" / "backup.py"), "run", "--set", "factory"], cwd=ROOT,
                             stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass                                                         # a backup that can't start must never fail the command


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
    global _backup_after
    if not _backup_after and path.resolve().parent == (ROOT / "queue").resolve() and not os.environ.get("ELANEL_IN_CYCLE"):
        import atexit; atexit.register(_backup_on_exit); _backup_after = True   # rev4: once per command, at exit


def read_json(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def write_json_atomic(p: Path, data):
    tmp = p.with_suffix(".tmp"); tmp.write_text(json.dumps(data, indent=2)); tmp.replace(p)


def update_json(path: Path, default, mutate):
    """rev2: read-modify-write any queue file under its lock. `mutate(data)` changes ONLY the records its caller owns, in
    place (or returns a replacement object); raise inside it to abort without writing. Keep it fast: the lock is held."""
    with locked(path):
        data = read_json(path, default)
        new = mutate(data)
        if new is not None:
            data = new
        write_json_atomic(path, data)
        return data


def merge_designs(path: Path, patches: dict | None = None, appends: dict | None = None, meta: dict | None = None) -> dict:
    """Re-read the designs file under lock, apply patches/appends, write. Returns counts.
    Never removes anything; never touches a variant or field it was not handed."""
    patches, appends, meta = patches or {}, appends or {}, meta or {}
    stats = {"patched": 0, "appended": 0, "skipped_existing": 0, "missing_variant": 0, "concepts_created": 0}
    with locked(path):
        data = read_json(path, {"generated": None, "designs": []})
        by_c = {c.get("concept_id"): c for c in data["designs"]}
        for cid in set(list(appends) + [k[0] for k in patches]):
            if cid not in by_c:
                m = meta.get(cid, {})
                rec = {"concept_id": cid, "keyword": m.get("keyword", ""), "niche": m.get("niche", "default"),
                       "digital": m.get("digital", True), "concept_summary": m.get("concept_summary", ""), "variants": []}
                data["designs"].append(rec); by_c[cid] = rec; stats["concepts_created"] += 1
        for cid, recs in appends.items():
            have = {v.get("variant_id") for v in by_c[cid].setdefault("variants", [])}
            for v in recs:
                if v.get("variant_id") in have:
                    stats["skipped_existing"] += 1; continue
                by_c[cid]["variants"].append(v); have.add(v.get("variant_id")); stats["appended"] += 1
        for cid, m in meta.items():                       # concept_summary is FORGE-owned; refresh it when given
            if cid in by_c and m.get("concept_summary"):
                by_c[cid]["concept_summary"] = m["concept_summary"]
        for (cid, vid), fields in patches.items():
            hit = next((v for v in by_c[cid].get("variants", []) if v.get("variant_id") == vid), None)
            if hit is None:
                stats["missing_variant"] += 1; continue
            fields = dict(fields); cond = fields.pop("__if__", None)
            if cond and any(hit.get(k) != val for k, val in cond.items()):
                stats["skipped_condition"] = stats.get("skipped_condition", 0) + 1; continue   # BENCH changed it meanwhile; BENCH wins
            fu = fields.pop("files_update", None)                     # rev4 (audit Medium 3): only these keys of `files`, on the file as it is now
            if fu:
                hit["files"] = {**(hit.get("files") or {}), **fu}
            hit.update(fields); stats["patched"] += 1
        data["generated"] = datetime.now().isoformat(timespec="minutes")
        write_json_atomic(path, data)
    return stats


class DesignsWriter:
    """Collects an agent's changes and flushes them with merge_designs. Use one per run.
    w.patch(cid, vid, lens=...); w.append(cid, record, meta=...); w.flush()  -> stats"""

    def __init__(self, path: Path):
        self.path = path; self.patches = {}; self.appends = {}; self.meta = {}

    def patch(self, cid: str, vid: str, **fields):
        self.patches.setdefault((cid, vid), {}).update(fields)

    def append(self, cid: str, record: dict, meta: dict | None = None):
        self.appends.setdefault(cid, []).append(record)
        if meta: self.meta[cid] = {k: meta.get(k) for k in ("keyword", "niche", "digital", "concept_summary") if k in meta}

    def flush(self) -> dict:
        if not self.patches and not self.appends:
            return {"patched": 0, "appended": 0, "skipped_existing": 0, "missing_variant": 0, "concepts_created": 0}
        st = merge_designs(self.path, self.patches, self.appends, self.meta)
        self.patches, self.appends, self.meta = {}, {}, {}
        return st
