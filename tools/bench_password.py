#!/usr/bin/env python3
# bench_password-rev1-2026-11-09.py
# Created 2026-11-09 PST. Hov runs this himself to set or change the BENCH password; only a salted hash is saved (bench/auth.py), and the password never appears on screen or in any log.
import getpass, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bench import auth
user = input("BENCH username [hov]: ").strip() or "hov"
a = getpass.getpass("New password (at least 12 characters, nothing shows as you type): ")
b = getpass.getpass("Same password again: ")
if a != b: sys.exit("They didn't match. Nothing was saved.")
if len(a) < 12: sys.exit("Too short: use at least 12 characters. Nothing was saved.")
auth.AUTH.parent.mkdir(parents=True, exist_ok=True)
fd = os.open(auth.AUTH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f: json.dump(auth.make_record(user, a), f)
print(f"Saved. Username: {user}. Now tell Claude the password is set; BENCH needs one restart.")
