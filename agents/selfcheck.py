#!/usr/bin/env python3
"""
selfcheck-rev5-2026-11-09.py
Elanel Agent Factory — selfcheck (FOREMAN's preflight)
Created: 2026-11-03 PST  (rev1)
rev5 2026-11-09 23:58 PST — pipeline audit: Etsy refusing the token no longer stops the cycle; it is recorded (`etsy_ok` false) and FOREMAN skips
  only the Etsy steps (Medium 9). New notes: Etsy's when_made year range has ended (Medium 10); ComfyUI is not config comfyui.expected_version (Low 6).
rev4 2026-11-05 PST — a house look ('#@styles house:') must be 1 or 2 known styles; a niche with one skips the 4-style strict rule.
rev3 2026-11-03 PST — a strict style list needs at least 4 known styles; a concept gets 4 different ones.
rev2 2026-11-03 PST — note unrendered listable briefs older than their niche's phrase file: they would render without the current phrases.

Checks that a cycle can run before it starts. A failed check stops the cycle and the report says why. Writes
out/status/selfcheck.json. Exit 0 = all passed, 1 = at least one failed. Changes nothing, except that the Etsy check
refreshes the token through HERALD when it's due.

Fails: llama-server or ComfyUI not answering; a concept without `digital`; an unknown style id in a seed file; another
       FOREMAN cycle holding the lock; under MIN_FREE_GB of disk. Etsy refusing the token is recorded, not a failure (rev5).
Notes: approved concepts in inactive niches (FORGE doesn't render them); briefs older than their phrase file; a stale lock (FOREMAN replaces it).
"""
import json
import re
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

import forge
import herald

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
LOCK = OUT / "foreman.lock"
MIN_FREE_GB = 20
ETSY_RETRY_SECONDS = 30      # one retry, so a brief network drop doesn't cost the night


def check_services():
    down = [n for n, up in (("llama-server :8080", forge.llama_up()), ("ComfyUI :8188", forge.comfy_up())) if not up]
    return not down, f"not answering: {', '.join(down)}" if down else "llama-server and ComfyUI answer"


def check_digital(concepts):
    bad = [c.get("concept_id") for c in concepts if not isinstance(c.get("digital"), bool)]
    return not bad, f"{len(bad)} concept(s) without digital: {bad[:5]}" if bad else f"all {len(concepts)} concepts have it"


def check_styles():
    ids = {s["id"] for s in forge.load_styles()}
    bad = {}
    for f in sorted((ROOT / "seeds").glob("*.txt")):
        prefer, avoid = forge.niche_style_prefs(f.stem)
        if (prefer | avoid) - ids:
            bad[f.stem] = sorted((prefer | avoid) - ids)
        strict = forge.strict_styles(f.stem)
        house = forge.house_styles(f.stem)                                  # rev4
        if house and (len(house) > 2 or set(house) - ids):
            bad[f.stem] = f"house look must be 1 or 2 known styles, got {house}"
        elif strict and not house and len(strict & ids) < 4:
            bad[f.stem] = f"strict list has {len(strict & ids)} known styles, needs 4"
    return not bad, f"unknown style ids: {bad}" if bad else "every style id exists"


def check_lock(notes):
    if not LOCK.exists():
        return True, "no lock"
    try:
        pid = int(LOCK.read_text().strip())
    except ValueError:
        pid = 0
    if pid == os.getppid():
        return True, "held by the FOREMAN cycle that started this check"
    try:
        os.kill(pid, 0) if pid else None
        alive = bool(pid)
    except ProcessLookupError:
        alive = False
    except PermissionError:
        alive = True
    if alive:
        return False, f"another cycle holds the lock (pid {pid})"
    notes.append(f"stale lock from pid {pid}; FOREMAN replaces it")
    return True, "stale lock, FOREMAN replaces it"


def etsy_once():
    try:
        with herald.client() as c:
            r = c.get("/users/me")
        return (True, "Etsy accepts the token") if r.status_code == 200 else (False, f"Etsy answered {r.status_code}: {r.text[:200]}")
    except SystemExit as e:                     # herald exits when a key is missing or the refresh is refused
        return False, str(e)[:300]
    except httpx.HTTPError as e:
        return False, f"{type(e).__name__}: {str(e)[:200]}"


def check_etsy():
    ok, detail = etsy_once()
    if not ok:
        time.sleep(ETSY_RETRY_SECONDS)
        ok, detail = etsy_once()
    return ok, detail


def check_disk():
    free = shutil.disk_usage(ROOT).free / 1e9
    return free >= MIN_FREE_GB, f"{free:.0f} GB free (minimum {MIN_FREE_GB})"


def comfy_version_notes():
    """rev5 (audit Low 6): ComfyUI is not pinned (image :latest). A version other than the one measured is a note: re-measure first."""
    try:
        import yaml
        want = str(((yaml.safe_load((ROOT / "config" / "factory.yaml").read_text()) or {}).get("comfyui") or {}).get("expected_version") or "")
        got = (httpx.get("http://127.0.0.1:8188/system_stats", timeout=5).json().get("system") or {}).get("comfyui_version")
    except Exception:
        return []                                                     # not answering is check_services' job
    if want and got and got != want:
        return [f"ComfyUI is {got}, config comfyui.expected_version says {want}: before trusting a night, re-measure render times, model loads "
                f"and the idle spin (CLAUDE.md, ComfyUI), then set expected_version"]
    return []


def when_made_notes():
    """rev5 (audit Medium 10): Etsy's when_made value names a year range; warn once the year is past its end."""
    try:
        import herald
        v = herald.when_made({})
    except Exception as e:
        return [f"when_made could not be read from the saved spec: {type(e).__name__}"]
    if re.fullmatch(r"\d{4}_\d{4}", v) and datetime.now().year > int(v[-4:]):
        return [f"when_made '{v}' ends before {datetime.now().year}: Etsy's list has probably changed and new drafts may be refused. Save Etsy's current Open API spec over out/spec/etsy-oas.json"]
    return []


def inactive_notes(concepts):
    held = {}
    for c in concepts:
        n = c.get("niche", "default")
        if c.get("status") in ("approved", "hov_star") and not forge.active_niche(n):
            held[n] = held.get(n, 0) + 1
    return [f"{sum(held.values())} approved concept(s) in inactive niches, not rendered: {held}"] if held else []


def stale_brief_notes(concepts):
    briefs = forge.read_json(ROOT / "queue" / "02-briefs.json", {"briefs": []})["briefs"]
    designs = forge.read_json(ROOT / "queue" / "03-designs.json", {"designs": []})["designs"]
    rendered = {v.get("brief_at") for d in designs for v in d.get("variants", [])}
    status = {c["concept_id"]: c.get("status") or "" for c in concepts}
    stale = []
    for b in briefs:
        if b.get("status") != "ready" or b.get("kind") == "fix" or b.get("briefed_at") in rendered:
            continue
        if forge.not_listable(b, status.get(b["concept_id"], "")):
            continue
        bank = ROOT / "seeds" / "phrases" / f"{b['niche']}-phrases.txt"
        if datetime.fromisoformat(b["briefed_at"]).timestamp() < bank.stat().st_mtime:
            stale.append(b["keyword"])
    return [f"{len(stale)} brief(s) older than their phrase file; re-brief before rendering: {stale}"] if stale else []


def main():
    concepts = forge.read_json(ROOT / "queue" / "01-concepts.json", {"queue": []})["queue"]
    notes = inactive_notes(concepts) + stale_brief_notes(concepts) + when_made_notes() + comfy_version_notes()
    checks = []
    for name, fn in (("services", check_services), ("digital flag", lambda: check_digital(concepts)), ("styles", check_styles),
                     ("lock", lambda: check_lock(notes)), ("disk", check_disk), ("etsy token", check_etsy)):
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"{type(e).__name__}: {str(e)[:200]}"
        checks.append({"name": name, "ok": ok, "detail": detail})
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: {detail}")
    for n in notes:
        print(f"  note {n}")
    # rev5 (pipeline audit Medium 9): Etsy refusing the token stops only the Etsy steps. Rendering, typesetting and copy don't need Etsy,
    # so the cycle still runs; FOREMAN reads `etsy_ok` and skips herald states, publish and stats, listed under Needs you.
    passed = all(c["ok"] for c in checks if c["name"] != "etsy token")
    etsy_ok = next((c["ok"] for c in checks if c["name"] == "etsy token"), False)
    p = OUT / "status" / "selfcheck.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"ok": passed, "etsy_ok": etsy_ok, "checked_at": datetime.now().isoformat(timespec="seconds"), "checks": checks, "notes": notes}, indent=2))
    tmp.replace(p)
    failed = [c["name"] for c in checks if not c["ok"] and c["name"] != "etsy token"]
    if not passed:
        print(f"selfcheck FAILED: {', '.join(failed)}")
    elif not etsy_ok:
        print("selfcheck passed WITHOUT Etsy: the Etsy steps will be skipped tonight")
    else:
        print("selfcheck passed")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
