#!/usr/bin/env python3
"""
notify-rev1-2026-11-09.py
Created 2026-11-09 PST (Hov: the morning report sent to the phone; "Phone alert").
Short status alerts through ntfy (docs.ntfy.sh/publish, read 2026-11-09). The public server has no login: the channel name is the only protection, so alerts carry
counts and step names only, never listing titles, Etsy ids or file paths. The channel name lives outside the repo, in ~/.config/elanel-factory/ntfy-topic.
  setup   makes the private channel name once and prints it
  test    sends one test alert
  died    FOREMAN's service failed and no alert went out for this cycle: says so (foreman-alert.service)
"""
import json, os, secrets, sys, time
from datetime import datetime
from pathlib import Path
import httpx, yaml
ROOT = Path(__file__).resolve().parent.parent
TOPIC_FILE = Path.home() / ".config" / "elanel-factory" / "ntfy-topic"
MARK = ROOT / "out" / "status" / "alert-last.json"
TITLE_OK, RECENT = "Elanel: nightly run OK", 1200


def cfg():
    return yaml.safe_load((ROOT / "config" / "factory.yaml").read_text()).get("alerts") or {}


def send(title: str, body: str, priority: int = 3, tags: str = "") -> bool:
    """Never raises: an alert that cannot be sent must not cost the night's report."""
    c = cfg()
    try:
        if not c.get("enabled") or not TOPIC_FILE.exists():
            print("alert not sent: alerts off or no channel (notify.py setup)"); return False
        headers = {"X-Title": title.encode("ascii", "replace").decode(), "X-Priority": str(priority)}
        if tags: headers["X-Tags"] = tags
        r = httpx.post(f"{c.get('server', 'https://ntfy.sh').rstrip('/')}/{TOPIC_FILE.read_text().strip()}", content=body[:3800].encode(), headers=headers, timeout=20)
        if r.status_code != 200:
            print(f"alert not sent: ntfy answered {r.status_code}"); return False
        MARK.parent.mkdir(parents=True, exist_ok=True); MARK.write_text(json.dumps({"at": time.time(), "title": title}))
        return True
    except Exception as e:
        print(f"alert not sent: {type(e).__name__}: {str(e)[:120]}"); return False


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "setup":
        if not TOPIC_FILE.exists():
            TOPIC_FILE.parent.mkdir(parents=True, exist_ok=True); TOPIC_FILE.touch(mode=0o600); TOPIC_FILE.write_text("elanel-" + secrets.token_hex(12) + "\n")
        print(TOPIC_FILE.read_text().strip())
    elif cmd == "test":
        print("sent" if send("Elanel: test alert", "If you can read this, the factory can reach your phone.") else "NOT sent")
    elif cmd == "died":
        recent = MARK.exists() and time.time() - json.loads(MARK.read_text()).get("at", 0) < RECENT
        if recent: print("an alert already went out for this cycle"); return
        print("sent" if send("Elanel: nightly run DIED", f"The run stopped at {datetime.now():%H:%M} without writing its report. Check the box.", 5, "rotating_light") else "NOT sent")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
