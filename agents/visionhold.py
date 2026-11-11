#!/usr/bin/env python3
"""
visionhold-rev1-2026-11-10.py
Elanel Agent Factory — the vision hold (Hov: "Yes, build the hold", 2026-11-10). Plain functions with no model and no server, so HERALD, FOREMAN
and the tests can ask the question without loading VISION.
A design whose last read (agents/vision.py, the card's `vision`) is FAIL is held from new Etsy drafts until Hov releases THAT read
(`vision.py ok <variant_id>`, the card's `vision_ok` {by, at, read_at}). A new read needs a new release. CHECK does not hold. A design that has
not been read is not held: FOREMAN reads every new and approved design each night.
"""
import hashlib
from pathlib import Path


def file_sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reason(vs: dict) -> str:
    parts = [("missing " + " ".join(vs["missing"])) if vs.get("missing") else "", ("repeated " + " | ".join(vs["repeated"])) if vs.get("repeated") else ""]
    return "vision check: " + ("; ".join(p for p in parts if p) or "failed")


def held(card: dict | None) -> str:
    """Why this design is held from new Etsy drafts by the vision check, or ""."""
    vs = (card or {}).get("vision") or {}
    if vs.get("status") != "FAIL": return ""
    ok = (card or {}).get("vision_ok") or {}
    return "" if ok.get("read_at") and ok["read_at"] == vs.get("at") else reason(vs)
