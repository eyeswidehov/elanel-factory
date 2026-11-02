#!/usr/bin/env python3
"""
queuefile-rev2-2026-11-01.py
Elanel Agent Factory — shared, race-safe writes to the queue files
Created: 2026-10-31 05:30 PDT  (rev1)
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
