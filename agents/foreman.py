#!/usr/bin/env python3
"""
foreman-rev1-2026-10-24.py
Elanel Agent Factory — FOREMAN (the supervisor)
Created: 2026-10-24 05:10 PDT  (rev1)

FOREMAN runs one factory cycle unattended, in the only order the box's memory allows, and writes a report Hov
reads in the morning. It owns the two windows (llama-server up = text window; llama-server down = image window)
so no agent ever has to. Every step is one of the agents Hov already runs by hand; FOREMAN adds nothing new,
it just runs them in sequence, logs, and never stops the cycle because one step failed.

One cycle:
  TEXT WINDOW   (llama-server up)
    1. scout      when --scout, or a seeds/*.txt changed since the last scout, or 7 days passed
    2. warden     flags new concepts                          never blocks
    3. forge brief  briefs for approved concepts + re-briefs for Fix requests that need the LLM
    4. scribe     listings for approved designs that have files
  IMAGE WINDOW  (llama-server stopped, only if there is something to render)
    5. forge render  new briefs + pending fixes (2 seeds/variant)
       then POST /free to ComfyUI, llama-server back up
  ANY TIME
    6. lens       scores new renders
    7. studio files  files for approved designs
    8. herald publish  Etsy DRAFTS for ready listings (never activates); --no-publish to skip
    9. herald stats    Sundays only (active listings' views/favorites)
  REPORT        out/reports/foreman-<date>.md  + the same text printed; BENCH Floor shows the latest

Guards: refuses to start if another FOREMAN is running (lock file). If llama-server or ComfyUI are not reachable
when a step needs them, that step is skipped and reported; the cycle continues.

Usage (from ~/elanel-factory, venv active):
  python3 agents/foreman.py run                 # the nightly cycle
  python3 agents/foreman.py run --scout         # include a SCOUT pass over seeds/
  python3 agents/foreman.py run --no-render     # text-only cycle (keeps llama up the whole time)
  python3 agents/foreman.py run --no-publish    # everything but Etsy drafts
  python3 agents/foreman.py run --dry-run       # print the plan with counts, run nothing
  python3 agents/foreman.py status              # what is waiting on Hov right now
The systemd timer (systemd/foreman.timer) runs `run` on the schedule Hov sets; see the unit file.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ROOT / "agents"
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
REPORTS = OUT / "reports"
LOCK = OUT / "foreman.lock"
PY = sys.executable

def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

load_env()
STATE = OUT / "foreman-state.json"
SCOUT_EVERY_DAYS = 7
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:8080/v1")
COMFY_URL = os.environ.get("COMFY_URL", "http://localhost:8188").rstrip("/")


# ---------------------------------------------------------------- helpers
def rj(name, default):
    p = QUEUE / name
    try:
        return json.loads(p.read_text())
    except FileNotFoundError:
        return default


def llama_up(t=2.0):
    try: httpx.get(f"{LLM_BASE_URL}/models", timeout=t).raise_for_status(); return True
    except Exception: return False


def comfy_up(t=3.0):
    try: httpx.get(f"{COMFY_URL}/system_stats", timeout=t).raise_for_status(); return True
    except Exception: return False


def systemctl(*args):
    return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True)


def wait_for(fn, seconds, label, log):
    t0 = time.time()
    while time.time() - t0 < seconds:
        if fn(): return True
        time.sleep(3)
    log(f"  !! {label} did not come up in {seconds}s"); return False


class Cycle:
    def __init__(self, dry):
        self.dry = dry
        REPORTS.mkdir(parents=True, exist_ok=True)
        self.started = datetime.now()
        self.lines = []          # report lines
        self.steps = []          # (name, status, seconds, summary)
        self.logf = open(OUT / f"foreman-{self.started:%Y-%m-%d}.log", "a")

    def log(self, s):
        print(s); self.logf.write(s + "\n"); self.logf.flush()

    def agent(self, name, *args, needs=None, summary_tail=1):
        """Run agents/<name>.py with args; capture output; last line(s) become the summary. Never raises."""
        label = f"{name} {' '.join(args)}".strip()
        if self.dry:
            self.steps.append((label, "dry", 0, "")); self.log(f"  [dry] {label}"); return ""
        if needs == "llama" and not llama_up():
            self.steps.append((label, "skipped", 0, "llama-server not reachable")); self.log(f"  SKIP {label}: llama-server not reachable"); return ""
        if needs == "comfy" and not comfy_up():
            self.steps.append((label, "skipped", 0, "ComfyUI not reachable")); self.log(f"  SKIP {label}: ComfyUI not reachable"); return ""
        self.log(f"\n== {label}  [{datetime.now():%H:%M:%S}]")
        t0 = time.time()
        r = subprocess.run([PY, str(AGENTS / f"{name}.py"), *args], cwd=ROOT, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip()
        for ln in out.splitlines()[-40:]:
            self.log("  " + ln)
        tail = " | ".join(out.splitlines()[-summary_tail:]) if out else ""
        status = "ok" if r.returncode == 0 else "FAILED"
        self.steps.append((label, status, round(time.time() - t0), tail[:300]))
        return out

    # ---- windows
    def text_window(self):
        if self.dry: return True
        if llama_up(): return True
        self.log("  starting llama-server (text window)"); systemctl("start", "llama-server")
        return wait_for(llama_up, 180, "llama-server", self.log)

    def image_window(self):
        if self.dry: return True
        if llama_up():
            self.log("  stopping llama-server (image window)"); systemctl("stop", "llama-server"); time.sleep(3)
        if not comfy_up():
            self.log("  starting comfyui"); systemctl("start", "comfyui")
        return wait_for(comfy_up, 180, "ComfyUI", self.log)

    def close_image_window(self):
        if self.dry: return
        try:
            httpx.post(f"{COMFY_URL}/free", json={"unload_models": True, "free_memory": True}, timeout=10)
            self.log("  ComfyUI models freed")
        except Exception as e:
            self.log(f"  !! could not free ComfyUI memory: {e}")
        time.sleep(5)
        self.text_window()


# ---------------------------------------------------------------- what is waiting
def pending_counts():
    concepts = rj("01-concepts.json", {"queue": []})["queue"]
    briefs = rj("02-briefs.json", {"briefs": []})["briefs"]
    designs = rj("03-designs.json", {"designs": []})["designs"]
    variants = [v for d in designs for v in d.get("variants", [])]
    listings = rj("05-listings.json", {"listings": []})["listings"]
    published = rj("07-published.json", {"published": []})["published"]
    rendered_briefs = {(v.get("brief_at")) for v in variants}
    return {
        "concepts_pending": sum(1 for c in concepts if c.get("status") == "pending_trademark"),
        "concepts_approved": sum(1 for c in concepts if c.get("status") in ("approved", "hov_star")),
        "concepts_flagged_pending": sum(1 for c in concepts if c.get("status") == "pending_trademark" and (c.get("warden") or {}).get("flagged")),
        "briefs_unrendered": sum(1 for b in briefs if b.get("status") == "ready" and b.get("briefed_at") not in rendered_briefs),
        "designs_pending": sum(1 for v in variants if v.get("status") == "pending_lens"),
        "designs_fix": sum(1 for v in variants if v.get("status") == "fix" and not (v.get("fix_state") or {}).get("status") in ("rendered",)),
        "designs_approved_no_files": sum(1 for v in variants if v.get("status") == "approved" and not v.get("files")),
        "listings_ready": sum(1 for l in listings if l.get("status") == "ready" and l.get("variant_id")),
        "listings_parked": sum(1 for l in listings if l.get("status") == "needs_copy"),
        "drafts_on_etsy": sum(1 for p in published if p.get("complete")),
        "lens_fail": sum(1 for v in variants if v.get("status") == "pending_lens" and "fail" in (v.get("lens") or {}).get("gates", {}).values()),
    }


def scout_due() -> tuple[bool, str]:
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    last = st.get("last_scout", 0)
    seeds = list((ROOT / "seeds").glob("*.txt"))
    if not seeds:
        return False, "no seeds/*.txt"
    if any(f.stat().st_mtime > last for f in seeds):
        return True, "a seed file changed"
    if time.time() - last > SCOUT_EVERY_DAYS * 86400:
        return True, f"{SCOUT_EVERY_DAYS}+ days since the last scout"
    return False, "seeds unchanged, scouted recently"


def mark_scouted():
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    st["last_scout"] = time.time(); STATE.write_text(json.dumps(st))


def cmd_status():
    c = pending_counts()
    print(f"[{datetime.now():%Y-%m-%d %H:%M}] FOREMAN status")
    print(f"  waiting on Hov:  {c['concepts_pending']} concepts to approve ({c['concepts_flagged_pending']} TM-flagged), {c['designs_pending']} designs to judge ({c['lens_fail']} LENS gate fails), {c['drafts_on_etsy']} Etsy drafts to review")
    print(f"  waiting on the factory:  {c['concepts_approved']} approved concepts, {c['briefs_unrendered']} briefs to render, {c['designs_fix']} fixes pending, {c['designs_approved_no_files']} approved designs without files, {c['listings_ready']} listings ready to draft, {c['listings_parked']} parked")


# ---------------------------------------------------------------- the cycle
def cmd_run(args):
    if LOCK.exists() and time.time() - LOCK.stat().st_mtime < 6 * 3600:
        sys.exit(f"another FOREMAN cycle is running (lock {LOCK}, {int((time.time()-LOCK.stat().st_mtime)/60)} min old). Delete the lock if it is stale.")
    LOCK.write_text(str(os.getpid()))
    cy = Cycle(args.dry_run)
    log = cy.log
    before = pending_counts()
    log(f"[{cy.started:%Y-%m-%d %H:%M}] FOREMAN cycle start {'(DRY RUN) ' if args.dry_run else ''}scout={args.scout} render={not args.no_render} publish={not args.no_publish}")
    log(f"  before: {json.dumps(before)}")
    try:
        # ---- text window
        if cy.text_window():
            due, why = scout_due()
            if args.scout or due:
                log(f"  scouting: {'--scout' if args.scout else why}")
                out = cy.agent("scout", "--seeds", "seeds/", summary_tail=3)
                if not cy.dry and "queue:" in out: mark_scouted()
            else:
                log(f"  scout not due ({why})")
            cy.agent("warden")
            cy.agent("forge", "brief", needs="llama", summary_tail=2)
            cy.agent("scribe", needs="llama")
        else:
            cy.steps.append(("text window", "FAILED", 0, "llama-server never came up"))
        # ---- image window
        mid = pending_counts()
        want_render = (mid["briefs_unrendered"] + mid["designs_fix"]) > 0
        if args.no_render:
            log("\n  render skipped (--no-render)")
        elif not want_render:
            log("\n  nothing to render; image window not opened")
        elif cy.image_window():
            cy.agent("forge", "render", needs="comfy", summary_tail=2)
            cy.close_image_window()
        else:
            cy.steps.append(("image window", "FAILED", 0, "ComfyUI never came up")); cy.text_window()
        # ---- any time
        cy.agent("lens")
        cy.agent("studio", "files")
        if args.no_publish:
            log("\n  publish skipped (--no-publish)")
        else:
            cy.agent("herald", "publish", summary_tail=1)
        if datetime.now().weekday() == 6:
            cy.agent("herald", "stats")
    finally:
        LOCK.unlink(missing_ok=True)
    after = pending_counts()
    cy.report(before, after, args)


def _report(self, before, after, args):
    took = datetime.now() - self.started
    L = []
    L.append(f"# FOREMAN report — {self.started:%Y-%m-%d %H:%M} → {datetime.now():%H:%M}  ({int(took.total_seconds()//60)} min){'  DRY RUN' if self.dry else ''}")
    L.append("")
    L.append("## Needs you")
    L.append(f"- **{after['concepts_pending']} concepts** to approve on BENCH ({after['concepts_flagged_pending']} carry a TM flag)")
    L.append(f"- **{after['designs_pending']} designs** to judge ({after['lens_fail']} failed a LENS gate; those sort last)")
    L.append(f"- **{after['drafts_on_etsy']} drafts** on Etsy (Shop Manager → Drafts); nothing was activated")
    if after["listings_parked"]:
        L.append(f"- {after['listings_parked']} listings parked (needs_copy): SCRIBE could not write honest copy; see out/scribe log")
    L.append("")
    L.append("## This cycle")
    for name, status, secs, tail in self.steps:
        mark = {"ok": "✓", "FAILED": "✗", "skipped": "–", "dry": "·"}.get(status, "?")
        L.append(f"- {mark} `{name}` {status} {secs}s" + (f": {tail}" if tail else ""))
    L.append("")
    L.append("## Pipeline")
    keys = [("concepts_approved", "approved concepts"), ("briefs_unrendered", "briefs waiting to render"), ("designs_fix", "fixes pending"),
            ("designs_approved_no_files", "approved designs without files"), ("listings_ready", "listings ready to draft")]
    for k, label in keys:
        L.append(f"- {label}: {before[k]} → {after[k]}")
    text = "\n".join(L)
    p = REPORTS / f"foreman-{self.started:%Y-%m-%d-%H%M}.md"
    p.write_text(text + f"\n\n_generated {datetime.now():%Y-%m-%d %H:%M} PDT by FOREMAN rev1_\n")
    (REPORTS / "latest.md").write_text(p.read_text())
    self.log("\n" + text)
    self.log(f"\nreport: {p}")

Cycle.report = _report


# ---------------------------------------------------------------- cli
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--scout", action="store_true"); r.add_argument("--no-render", action="store_true")
    r.add_argument("--no-publish", action="store_true"); r.add_argument("--dry-run", action="store_true")
    sub.add_parser("status")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    cmd_status() if args.cmd == "status" else cmd_run(args)


if __name__ == "__main__":
    main()
