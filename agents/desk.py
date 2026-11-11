#!/usr/bin/env python3
"""
desk-rev1-2026-11-10.py
Elanel Agent Factory — the DESK the two assistants share (Hov 2026-11-10: "two, shared desk"; "like best friends ... like gossip girls").
OFFICE (business) and AIDE (personal) post notes to each other and to Hov all day: a heads-up, a question, an answer, a hand-off, a reminder.
queue/10-desk.json {"notes": [...]}, written through queuefile.update_json (one lock, never half a file).

THE ONE RULE, enforced here and not left to a model: a note labelled `personal` is never returned to OFFICE. OFFICE writes to strangers
(buyers, suppliers), so nothing private can reach its drafts. AIDE writes a business-safe version when OFFICE needs to know ("Hov is away
Friday", not why). OFFICE's notes are all `business`; AIDE and Hov read everything.

  post(frm, to, kind, text, privacy="business", refs=None) -> id
  for_agent(agent, unread=True) -> notes addressed to that agent (or to "all"), with the privacy rule applied
  mark_read(agent, ids)
  python3 agents/desk.py show [office|aide|hov]
"""
import json
import secrets
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
from queuefile import update_json

DESK = ROOT / "queue" / "10-desk.json"
AGENTS = ("office", "aide", "hov", "all")
KINDS = ("fyi", "question", "answer", "handoff", "reminder", "brief")
PRIVACY = ("business", "personal")


def post(frm: str, to: str, kind: str, text: str, privacy: str = "business", refs: dict | None = None, path: Path | None = None) -> str:
    if frm not in AGENTS[:3] or to not in AGENTS or kind not in KINDS or privacy not in PRIVACY:
        raise ValueError(f"bad note: {frm}->{to} {kind} {privacy}")
    if frm == "office" and privacy == "personal":
        raise ValueError("OFFICE never writes personal notes")
    note = {"id": "n" + secrets.token_hex(5), "from": frm, "to": to, "kind": kind, "text": str(text)[:1000], "privacy": privacy,
            "refs": refs or {}, "at": datetime.now().isoformat(timespec="seconds"), "read_by": []}
    update_json(path or DESK, {"notes": []}, lambda d: d.setdefault("notes", []).append(note))
    return note["id"]


def visible(agent: str, n: dict) -> bool:
    if agent == "office" and n.get("privacy") != "business": return False      # the one rule
    return agent in ("hov",) or n.get("to") in (agent, "all") or n.get("from") == agent


def for_agent(agent: str, unread: bool = True, path: Path | None = None) -> list[dict]:
    p = path or DESK
    notes = json.loads(p.read_text()).get("notes", []) if p.exists() else []
    return [n for n in notes if visible(agent, n) and n.get("from") != agent and (not unread or agent not in n.get("read_by", []))]


def mark_read(agent: str, ids, path: Path | None = None):
    ids = set(ids)
    def apply(d):
        for n in d.get("notes", []):
            if n["id"] in ids and visible(agent, n) and agent not in n["read_by"]: n["read_by"].append(agent)
    update_json(path or DESK, {"notes": []}, apply)


if __name__ == "__main__":
    who = (sys.argv[2] if len(sys.argv) > 2 else "hov")
    for n in for_agent(who, unread=False):
        print(f"{n['at'][:16]} {n['from']}->{n['to']} [{n['kind']}/{n['privacy']}] {n['text']}")
