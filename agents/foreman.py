#!/usr/bin/env python3
"""
rev31 2026-11-12 PST — BENCH /control (agents/controls.py): lettered designs per night from config (nightly.typeset, typeset_per_night, typeset_per_niche) and "only this niche tonight" (nightly.typeset_only).
foreman-rev29-2026-11-10.py
rev30 2026-11-11 PST — Needs you counts the streetwear pictures waiting for a keep or drop on BENCH /pictures (agents/picset.py rev2).
rev29 2026-11-10 PST — config nightly.picture_sets: PICSET draws the next pictures in the image window, prepares BENCH Spots and builds bundle cards (agents/picset.py; Hov: western nights are pictures).
rev28 2026-11-10 PST — the vision hold (Hov: "Yes, build the hold"): the nightly read also takes approved designs it has not read in their current file;
  designs held from Etsy by a FAIL are counted and listed under Needs you.
rev27 2026-11-10 PST — `vision check --all --status pending_lens --new --apply` before SCRIBE in the text window (agents/vision.py: the text model reads
  each new design back; FAIL/CHECK recorded on the card for BENCH). config nightly.vision (default on). Nothing is held from Etsy by it.
rev26 2026-11-09 23:40 PST — pipeline audit, the rest: Etsy refusing the token at selfcheck skips only the Etsy steps (one FAILED "etsy steps" line under Needs you; Medium 9); the Sunday `herald stats` obeys config etsy_reads.own_shop_stats (Medium 11); the typeset niche is chosen once per cycle, so the bundle step works on the niche just briefed (Low 1).
rev25 2026-11-09 PST — config nightly.typeset_niches_off: niches the nightly typeset step skips.
Elanel Agent Factory — FOREMAN (the supervisor)
Created: 2026-10-24 05:10 PDT  (rev1)
rev24 2026-11-09 PST — every step has a time limit (config nightly.step_limit_minutes): over it, the step and its children are stopped, it reports FAILED and the night goes on. `tools/patch_step_limits.py`.
rev23 2026-11-09 PST — a short status alert to the phone after every real cycle (agents/notify.py, ntfy; config alerts). `tools/patch_foreman_alerts.py`.
rev22 2026-11-09 PST — the report: failed and partial steps head Needs you, empty items are left out, "ready to draft" means approved and not on Etsy, a dry run writes dry-<date>.md and leaves latest.md alone, a failed rules check is reported. `tools/patch_report_honest.py`.
rev21 2026-11-09 PST — config nightly.picture_line (forge and studio, off: Hov scrapped render-and-judge 2026-11-06) and nightly.auto_draft (herald publish, off; on, capped by max_new_drafts_per_night). `tools/patch_nightly_switches.py`.
rev20 2026-11-09 PST — config scout.enabled false holds SCOUT: never due, and --scout does not force it. `tools/patch_scout_hold.py`.
rev19 2026-11-09 PST — `printdeck deck` after `mockdeck deck`: mock-ups for framed sets and bundles. `tools/patch_foreman_printdeck.py`.
rev18 2026-11-08 PST — `mockdeck deck` (a listing's mock-up set) after `mockup card`; it replaces `mockup pair`. `tools/patch_foreman_deck.py`.
rev17 2026-11-07 PST — `tools/backup.py run --auto` (restic to the ElanelBackups SSD) at the end of every cycle, from `finally`, not after a
  signal or in a dry run; Needs you when it did not run, failed, or the last good backup is over 2 days old. `tools/patch_foreman_backup.py`.
rev16 2026-11-07 PST — the report lists every listing still in draft on Etsy (title, id, link) with the AI-generator answer to set before
  publishing; "drafts on Etsy" counts only those; `foreman.py drafts` prints the list. `tools/patch_foreman_drafts.py`.
rev15 2026-11-07 PST — `mockup pair` (front + back crewneck mock-ups for streetwear pairs) runs after `mockup card`.
rev14 2026-11-06 PST — `mockup card` (agents/mockup.py, the preview card = listing photo 1) runs after STUDIO and typeset, before SCRIBE.
rev13 2026-11-06 PST — `herald.py states` runs before `herald.py publish`: the listing rules' duplicate check reads each listing's live Etsy
  state from the record, and the record only knows it from this step (Hov deactivates and deletes in Shop Manager).
rev12 2026-11-06 PST — step 8b: ready listings held by the Etsy listing rules (agents/listing_rules.py) are counted and listed under Needs you;
  new drafts get the reminder to set the AI-generator field by hand (Etsy's API has no field for it).
rev11 2026-11-06 PST — typeset's niche rotates: the word-file niche whose newest typeset batch is oldest gets the night.
rev10 2026-11-06 PST — approved designs held from Etsy by the dark-background check (agents/darkcheck.py) are counted and listed under Needs you.
rev9 2026-11-06 PST — `typeset bundle` runs after `typeset queue`: approved typeset designs become bundle cards when a group is large enough.
rev8 2026-11-06 PST — the image window checks that llama-server is really gone. `systemctl stop` reported stopped on 2026-11-06 while the
  process had hung and kept about 35 GB, and the kernel killed ComfyUI for memory. Now: stop, then look for the process by name; one that
  is still there is force-stopped; if it will not exit the window is not opened. A forced stop is listed under Needs you.
rev7 2026-11-06 PST — TYPESET in the cycle (Hov): `typeset brief` after forge brief (text window), `typeset icons` after forge render
  (image window; the window also opens when only typeset needs art), then `typeset build`, `cut`, `queue` (CPU). --typeset N designs a
  night, default TYPESET_PER_NIGHT, 0 = off. One niche a night: the first with a seeds/typeset/<niche>.txt. A typeset design marked Fix
  is not counted as a FORGE fix and is listed under Needs you.
rev6 2026-11-06 PST — render-time and reload alarm. After the image window FOREMAN reads ComfyUI's journal for that window: images,
  median and slowest seconds, image-model loads. Median over RENDER_ALARM_S (150 s, Hov 2026-11-03) or more than one load of the image
  model -> "Needs you". One line per night in out/status/render-nights.jsonl; the report shows the last 7. `render-check` runs it by hand.
rev5 2026-11-03 PST — step status from the counts in the "done" line, not only the exit code (new status PARTIAL). selfcheck first: a failure
  stops the cycle and the report says why. laser_log after every SCOUT run. briefs_unrendered counts only what FORGE rev16 will render.
  Render cap 15 -> 5 concepts (40 images, about 80 min at 118 s).
rev4 2026-10-31 06:45 PDT — SCRIBE moved after STUDIO. It ran in the text window BEFORE files existed, so a design
  approved today got files tonight and a listing tomorrow night (two nights to an Etsy draft). llama-server is back
  up after the image window closes, so SCRIBE now runs once, after STUDIO, and HERALD drafts the same night.
rev3 2026-10-31 06:40 PDT — render cap and dormant awareness (Hov, 06:26: 15 concepts per night):
  * `forge render` is called with --limit RENDER_LIMIT (default 15, flag --render-limit). 69 concepts were waiting
    (~550 renders, ~7.7 h); the cap keeps a cycle inside the 8 h budget and the morning queue judgeable. The rest
    waits for the next night; the report shows what is left.
  * fix requests with fix_state.status "dormant_prestyle" (tools/dormant_prestyle.py) are not counted as pending,
    so a night with nothing styled to render does not open the image window for them.
rev2 2026-10-31 05:50 PDT — three fixes from the 10-29 post-mortem (cycle started 21:24, killed at exactly 01:24 by
  systemd's TimeoutStartSec=4h; lock left behind; no LENS, no report):
  * SIGTERM/SIGINT are caught and raised as SystemExit, so `finally` runs: the lock is removed and a report is written
    that says the cycle was interrupted and at which step. (Python ignores `finally` on a default SIGTERM.)
  * The lock is PID-aware: a lock whose PID is no longer alive is stale and is replaced, whatever its age. A live PID
    still refuses. The old "6 hours" rule is gone — it blocked the 10-30 02:00 run behind a dead process.
  * The report is written from `finally`, so an interrupted or crashed cycle still leaves out/reports/latest.md.
  systemd/foreman.service rev2 raises TimeoutStartSec to 8h (the 10-29 cycle needed more than 4h for 87 renders).

FOREMAN runs one factory cycle unattended, in the only order the box's memory allows, and writes a report Hov
reads in the morning. It owns the two windows (llama-server up = text window; llama-server down = image window)
so no agent ever has to. Every step is one of the agents Hov already runs by hand; FOREMAN adds nothing new,
it just runs them in sequence, logs, and never stops the cycle because one step failed.

One cycle:
  TEXT WINDOW   (llama-server up)
    1. scout      when --scout, or a seeds/*.txt changed since the last scout, or 7 days passed
    2. warden     flags new concepts                          never blocks
    3. forge brief  briefs for approved concepts + re-briefs for Fix requests that need the LLM
  IMAGE WINDOW  (llama-server stopped, only if there is something to render)
    5. forge render  new briefs + pending fixes (2 seeds/variant)
       then POST /free to ComfyUI, llama-server back up
  ANY TIME
    6. lens       scores new renders
    7. studio files  files for approved designs
    7b. scribe    listings for approved designs that now have files (llama-server is up again; rev4)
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
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
import yaml                           # rev16: config/factory.yaml etsy.editor_url

import darkcheck                      # agents/darkcheck.py (rev10)
import visionhold                     # agents/visionhold.py (rev28)
import notify                         # agents/notify.py (rev23)
import listing_rules                  # agents/listing_rules.py (rev12)
from forge import not_listable


class Interrupted(SystemExit):
    """Raised from the signal handler so `finally` blocks run (lock removed, report written)."""
    def __init__(self, signame):
        super().__init__(f"interrupted by {signame}"); self.signame = signame


def _on_signal(signum, frame):
    raise Interrupted(signal.Signals(signum).name)


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def lock_holder(lock: Path):
    """(pid or None, alive) for an existing lock file."""
    try:
        pid = int(lock.read_text().strip())
    except Exception:
        return None, False
    return pid, pid_alive(pid)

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
RENDER_ALARM_S = 150       # rev6: median render seconds over this -> "Needs you" (Hov 2026-11-03)
RENDER_NIGHTS = OUT / "status" / "render-nights.jsonl"   # rev6: one line per image window
TYPESET_PER_NIGHT = 6      # rev7: typeset designs a night (2 per layout); --typeset 0 turns it off
RENDER_LIMIT = 5           # rev5: concepts per cycle; 4 variants x 2 seeds x ~118 s ≈ 80 min. Was 15 (Hov, 2026-10-31), about 4 h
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


def llama_alive() -> bool:
    """rev8: a llama-server process exists, whether or not it answers on its port (a hung one holds its memory)."""
    return subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True).returncode == 0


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


def step_status(name, returncode, out):
    """rev5: judged by the last "done" line's counts too: forge render exits 0 with every image failed. Scout must reach its queue line."""
    if returncode != 0: return "FAILED"
    if name == "scout" and "queue:" not in out: return "FAILED"
    if name == "herald" and re.search(r"checked on Etsy: .*HTTP \d+", out): return "PARTIAL"   # rev22: `states` prints no done line
    done = re.findall(r"^\s*done\b.*$", out, re.M)
    if not done: return "ok"
    bad = sum(int(n) for n in re.findall(r"(\d+) (?:failed|parked)\b", done[-1]))
    if not bad: return "ok"
    good = re.search(r"(\d+) (?:rendered|ready|draft\(s\) complete)\b", done[-1])
    return "PARTIAL" if good and int(good.group(1)) else "FAILED"


def render_check(since: datetime, until: datetime) -> dict:
    """rev6: render times and model loads for one image window, from ComfyUI's journal. A healthy window loads the image model once
    (or not at all if it was already resident); more than one load is the per-image reload found 2026-11-06."""
    import statistics
    r = subprocess.run(["journalctl", "--user", "-u", "comfyui", "--since", f"{since:%Y-%m-%d %H:%M:%S}", "--until", f"{until:%Y-%m-%d %H:%M:%S}",
                        "-o", "cat", "--no-pager"], capture_output=True, text=True)
    text = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout)
    secs = [float(x) for x in re.findall(r"Prompt executed in ([\d.]+) seconds", text)]
    loads = re.findall(r"Requested to load (\w+)", text)
    rc = {"factory": "elanel-etsy", "since": f"{since:%Y-%m-%d %H:%M:%S}", "until": f"{until:%Y-%m-%d %H:%M:%S}", "images": len(secs),
          "median_s": round(statistics.median(secs), 1) if secs else None, "slowest_s": round(max(secs), 1) if secs else None,
          "total_min": round(sum(secs) / 60, 1), "image_model_loads": loads.count("QwenImage"),
          "text_model_loads": loads.count("QwenImageTEModel_"), "alarms": []}
    if r.returncode != 0:
        rc["alarms"].append(f"could not read the ComfyUI journal: {r.stderr.strip()[:160]}")
    if secs and rc["median_s"] > RENDER_ALARM_S:
        rc["alarms"].append(f"median render {rc['median_s']:.0f} s is over {RENDER_ALARM_S} s (slowest {rc['slowest_s']:.0f} s)")
    if rc["image_model_loads"] > 1:
        rc["alarms"].append(f"the image model loaded {rc['image_model_loads']} times for {len(secs)} images (should be once): the per-image reload is back; "
                            "check the --cache-classic flag in comfyui.service and whether ComfyUI was updated")
    return rc


class Cycle:
    def __init__(self, dry):
        self.dry = dry
        REPORTS.mkdir(parents=True, exist_ok=True)
        self.started = datetime.now()
        self.lines = []          # report lines
        self.steps = []          # (name, status, seconds, summary)
        self.render_window = None   # rev6: when forge render started; the report checks ComfyUI's journal from here
        self.forced_stops = 0       # rev8: times llama-server had to be force-stopped
        self.window_fail = ""       # rev8: why the image window did not open
        self.logf = open(OUT / f"foreman-{self.started:%Y-%m-%d}.log", "a")

    def log(self, s):
        print(s); self.logf.write(s + "\n"); self.logf.flush()

    def agent(self, name, *args, needs=None, summary_tail=1, where=AGENTS):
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
        limit = step_limit(name, args)                                         # rev24
        p = subprocess.Popen([PY, str(where / f"{name}.py"), *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        over = False
        try:
            stdout, stderr = p.communicate(timeout=limit * 60)
        except subprocess.TimeoutExpired:
            over = True; stdout, stderr = stop_group(p)
        except BaseException:                                                  # Ctrl-C or a stop signal reaches FOREMAN only: take the step down with it
            stop_group(p); raise
        out = ((stdout or "") + (stderr or "")).strip()
        for ln in out.splitlines()[-40:]:
            self.log("  " + ln)
        tail = " | ".join(out.splitlines()[-summary_tail:]) if out else ""
        status = step_status(name, p.returncode, out)
        if over:
            status, tail = "FAILED", f"stopped: over its {limit:g}-minute limit"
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
        if llama_up() or llama_alive():
            t_stop = datetime.now()
            self.log("  stopping llama-server (image window)"); systemctl("stop", "llama-server"); time.sleep(3)
            j = subprocess.run(["journalctl", "--user", "-u", "llama-server", "--since", f"{t_stop:%Y-%m-%d %H:%M:%S}", "-o", "cat", "--no-pager"],
                               capture_output=True, text=True).stdout
            if "ignored TERM" in j:                                              # rev26: the unit's own ExecStop had to KILL it (unit rev2)
                self.log("  !! llama-server ignored TERM; its unit KILLed it after 30 s"); self.forced_stops += 1
        if llama_alive():                                                        # rev8: stopped on paper, still holding its memory
            self.log("  !! llama-server is still running after the stop: force-stopping it")
            subprocess.run(["pkill", "-9", "-x", "llama-server"]); self.forced_stops += 1
            t0 = time.time()
            while llama_alive() and time.time() - t0 < 30: time.sleep(1)
            if llama_alive():
                self.window_fail = "llama-server would not exit, so ComfyUI was not loaded beside it"
                self.log(f"  !! {self.window_fail}"); return False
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
def typeset_niche():
    """rev11: the niche typeset works tonight: of the niches with a word file, the one whose newest typeset batch is oldest (never
    briefed first, then by name), so they take turns. "" when there is no word file.
    rev31: BENCH /control "only this niche tonight" (nightly.typeset_only {niche, cycle}) wins for the cycle that starts on that date."""
    only = nightly("typeset_only", None) or {}
    if isinstance(only, dict) and only.get("niche") and str(only.get("cycle")) == datetime.now().strftime("%Y-%m-%d") \
            and (ROOT / "seeds" / "typeset" / f"{only['niche']}.txt").exists():
        return only["niche"]
    off = set(nightly("typeset_niches_off", []) or [])                         # rev25: Hov 2026-11-09, full on Christmas typeset designs
    niches = sorted(p.stem for p in (ROOT / "seeds" / "typeset").glob("*.txt") if p.stem not in off)
    if not niches: return ""
    last = {}
    for f in sorted((ROOT / "out" / "typeset").glob("*/specs.json")):
        try:
            for d in json.loads(f.read_text()).get("designs", []):
                if d.get("niche") in niches: last[d["niche"]] = f.parent.name
        except Exception:
            continue
    return min(niches, key=lambda n: (last.get(n, ""), n))


def typeset_count(niche: str) -> int:
    """rev31 (BENCH /control): lettered designs tonight = nightly.typeset_per_niche[niche], else nightly.typeset_per_night, else 6;
    0 when nightly.typeset is off."""
    if not nightly("typeset", True): return 0
    per = nightly("typeset_per_niche", {}) or {}
    n = per.get(niche) if isinstance(per, dict) and niche in per else nightly("typeset_per_night", TYPESET_PER_NIGHT)
    try: return max(0, int(n))
    except (TypeError, ValueError): return TYPESET_PER_NIGHT


def typeset_missing() -> int:
    """rev7: icons and illustrations the newest typeset batch still needs drawn."""
    try:
        import typeset
        specs = json.loads((typeset.latest() / "specs.json").read_text())["designs"]
        return sum(1 for x in typeset.needed(specs) if not typeset.lib_file(*x).exists())
    except (Exception, SystemExit):
        return 0


def pending_counts():
    concepts = rj("01-concepts.json", {"queue": []})["queue"]
    briefs = rj("02-briefs.json", {"briefs": []})["briefs"]
    designs = rj("03-designs.json", {"designs": []})["designs"]
    variants = [v for d in designs for v in d.get("variants", [])]
    listings = rj("05-listings.json", {"listings": []})["listings"]
    published = rj("07-published.json", {"published": []})["published"]
    rendered_briefs = {(v.get("brief_at")) for v in variants}
    status = {c.get("concept_id"): c.get("status") or "" for c in concepts}
    return {
        "concepts_pending": sum(1 for c in concepts if c.get("status") == "pending_trademark"),
        "concepts_approved": sum(1 for c in concepts if c.get("status") in ("approved", "hov_star")),
        "concepts_flagged_pending": sum(1 for c in concepts if c.get("status") == "pending_trademark" and (c.get("warden") or {}).get("flagged")),
        "briefs_unrendered": sum(1 for b in briefs if b.get("status") == "ready" and b.get("briefed_at") not in rendered_briefs
                                 and not not_listable(b, status.get(b.get("concept_id"), ""))),   # rev5: what FORGE rev16 will render
        "designs_pending": sum(1 for v in variants if v.get("status") == "pending_lens"),
        "designs_fix": sum(1 for v in variants if v.get("status") == "fix" and v.get("made_by") != "typeset"
                           and not (v.get("fix_state") or {}).get("status") in ("rendered", "dormant_prestyle")),   # rev3; rev7: not typeset's
        "typeset_fix": sum(1 for v in variants if v.get("status") == "fix" and v.get("made_by") == "typeset"),   # rev7
        "designs_approved_no_files": sum(1 for v in variants if v.get("status") == "approved" and not v.get("files")),
        "dark_held": sum(1 for v in variants if v.get("status") == "approved" and darkcheck.held(v.get("files"))),   # rev10
        "vision_held": sum(1 for v in variants if v.get("status") == "approved" and visionhold.held(v)),            # rev28
        "rules_held": listing_rules.held_count(),                                                                  # rev12
        "listings_ready": sum(1 for l in listings if l.get("status") == "ready" and l.get("variant_id")),
        "listings_waiting": sum(1 for l in listings if l.get("status") == "ready" and l.get("variant_id") and l.get("files") and l["variant_id"] not in {p.get("variant_id") for p in published if p.get("complete") and p.get("listing_id")}
                                and l["variant_id"] in {v.get("variant_id") for v in variants if v.get("status") in ("approved", "hov_star")}),   # rev22
        "listings_parked": sum(1 for l in listings if l.get("status") == "needs_copy"),
        "drafts_on_etsy": len(drafts_waiting()),                                  # rev16: still in draft on Etsy, not every record
        "lens_fail": sum(1 for v in variants if v.get("status") == "pending_lens" and "fail" in (v.get("lens") or {}).get("gates", {}).values()),
    }


def drafts_waiting() -> list[dict]:
    """rev16: listings still in draft on Etsy, newest first. The state is the last `herald.py states` read (FOREMAN runs it before
    `herald publish`); a record never read since HERALD created it counts as a draft. Etsy's API cannot set the AI-generator answer,
    so each of these needs it set by hand before Hov publishes."""
    published = rj("07-published.json", {"published": []})["published"]
    titles = {l.get("variant_id"): l.get("title") for l in rj("05-listings.json", {"listings": []})["listings"]}
    try:
        pattern = (yaml.safe_load(listing_rules.CONFIG.read_text()).get("etsy") or {}).get("editor_url")
    except Exception:
        pattern = None
    out = []
    for p in published:
        st = p.get("etsy_state") or (p.get("state") if p.get("etsy_state") is None else None)
        if not p.get("complete") or st != "draft" or not p.get("listing_id"):
            continue
        link = pattern.format(listing_id=p["listing_id"]) if pattern else p.get("url")
        out.append({"listing_id": p["listing_id"], "title": titles.get(p.get("variant_id")) or p.get("variant_id"), "link": link,
                    "published_at": p.get("published_at") or "", "checked": p.get("state_checked_at")})
    return sorted(out, key=lambda d: d["published_at"], reverse=True)


def drafts_checklist() -> list[str]:
    """rev16: the report's checklist lines (also `foreman.py drafts`)."""
    ds = drafts_waiting()
    if not ds:
        return []
    checked = max((d["checked"] or "" for d in ds), default="") or "never"
    L = [f"In each draft, set **How is this digital content created? = With an AI generator**, then publish. "
         f"Etsy's API has no field for it. Etsy state last read: {checked[:16]}."]
    for d in ds:
        L.append(f"- [ ] {d['title']} (listing {d['listing_id']}, drafted {d['published_at'][:16]}): {d['link']}")
    return L


def backup_lines() -> list[str]:
    """rev17: Needs-you lines from out/status/backup.json (tools/backup.py)."""
    p = OUT / "status" / "backup.json"
    if not p.exists():
        return ["- **No backup has ever run.** `python3 tools/backup.py run --set all` once by hand (see CLAUDE.md BACKUP)"]
    st = json.loads(p.read_text())
    L, la, fac = [], st.get("last_attempt") or {}, st.get("factory") or {}
    if la and not la.get("ok"):
        L.append(f"- **Backup did not run or failed** ({la.get('when', '?')[:16]}): {la.get('why', '')}. `python3 tools/backup.py status`")
    if fac.get("ok") and fac.get("when"):
        age = (datetime.now() - datetime.fromisoformat(fac["when"])).total_seconds() / 86400
        if age > 2:
            L.append(f"- **Last good backup is {age:.0f} days old** ({fac['when'][:16]}). Plug in the ElanelBackups SSD")
    elif not fac.get("ok"):
        L.append("- **No good factory backup on record.** `python3 tools/backup.py status`")
    if fac.get("missing_paths"):                                                 # rev26 (audit Low 4)
        L.append(f"- **The backup set names paths that are gone:** {', '.join(fac['missing_paths'])}. Fix config/factory.yaml `backup.sets`")
    ck = st.get("check") or {}
    if ck and not ck.get("ok"):
        L.append(f"- **`restic check` found errors in the backup repository** ({ck.get('when', '?')[:16]}): {ck.get('tail', '')[-160:]}. `python3 tools/backup.py check`")
    return L


def backup_footer() -> str:
    p = OUT / "status" / "backup.json"
    fac = (json.loads(p.read_text()).get("factory") or {}) if p.exists() else {}
    return (f"- last good factory backup: {fac['when'][:16]}, snapshot {str(fac.get('snapshot'))[:8]}, {fac.get('bytes_total', 0) / 1e9:.1f} GB"
            if fac.get("ok") else "- last good factory backup: none")


def step_limit(name, args):
    """rev24: minutes a step may run: `<agent> <first argument>`, then `<agent>`, then default."""
    L = nightly("step_limit_minutes", {}) or {}
    return float(L.get(f"{name} {args[0]}" if args else name) or L.get(name) or L.get("default") or 60)


def stop_group(p):
    """rev24: end a step and anything it started: politely, then for good after 20 s. Returns what it had printed."""
    for sig, wait in ((signal.SIGTERM, 20), (signal.SIGKILL, 10)):
        try:
            os.killpg(p.pid, sig)
        except ProcessLookupError:
            pass
        try:
            return p.communicate(timeout=wait)
        except subprocess.TimeoutExpired:
            continue
    return "", ""


def etsy_reads_ok(kind="own_shop_stats"):
    """rev26: config etsy_reads (agents/etsyreads.py); the Sunday stats step is skipped when it is off."""
    import etsyreads
    return etsyreads.allowed(kind)


def nightly(key, default=False):
    """rev21: a nightly-cycle switch from config/factory.yaml; read at the moment it is needed."""
    return (yaml.safe_load((ROOT / "config/factory.yaml").read_text()).get("nightly") or {}).get(key, default)


def scout_due() -> tuple[bool, str]:
    import yaml as _y
    if not (_y.safe_load((ROOT / "config/factory.yaml").read_text()).get("scout") or {}).get("enabled"):   # rev20
        return False, "held: config scout.enabled is false, waiting on Etsy"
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
class SelfcheckFailed(Exception):
    pass


def preflight(cy):
    """rev5: bring the services up the way the cycle would, then check. A failed check stops the cycle before it spends anything."""
    if not cy.dry:
        cy.text_window()
        if not comfy_up():
            systemctl("start", "comfyui"); wait_for(comfy_up, 180, "ComfyUI", cy.log)
    cy.agent("selfcheck")
    if cy.steps[-1][1] not in ("ok", "dry"):
        raise SelfcheckFailed(cy.steps[-1][3])
    try:                                                                         # rev26: Etsy down stops the Etsy steps only
        s = json.loads((OUT / "status" / "selfcheck.json").read_text())
        cy.etsy_down = None if cy.dry or s.get("etsy_ok", True) else next((c["detail"] for c in s["checks"] if c["name"] == "etsy token"), "Etsy check failed")
    except (OSError, ValueError):
        cy.etsy_down = None


def cmd_run(args):
    if LOCK.exists():
        pid, alive = lock_holder(LOCK)
        if alive:
            sys.exit(f"another FOREMAN cycle is running (pid {pid}, lock {LOCK}, {int((time.time()-LOCK.stat().st_mtime)/60)} min old).")
        print(f"stale lock from pid {pid} ({int((time.time()-LOCK.stat().st_mtime)/3600)} h old, process gone) — replacing it")
    LOCK.write_text(str(os.getpid()))
    os.environ["ELANEL_IN_CYCLE"] = "1"            # rev26: the steps' record writes don't each start a backup; the cycle backs up at its end
    signal.signal(signal.SIGTERM, _on_signal)      # rev2: systemd stop/timeout -> clean exit through `finally`
    signal.signal(signal.SIGINT, _on_signal)       #       Ctrl-C the same way
    cy = Cycle(args.dry_run)
    log = cy.log
    try:                                                                         # rev26 (audit Critical 1, the report gap): a damaged queue file
        before = pending_counts()                                                # must not cost the report
    except Exception as e:
        before = __import__("collections").defaultdict(int); print(f"  !! could not read the queue counts at start: {type(e).__name__}: {str(e)[:160]}")
    log(f"[{cy.started:%Y-%m-%d %H:%M}] FOREMAN cycle start {'(DRY RUN) ' if args.dry_run else ''}scout={args.scout} render={not args.no_render} publish={not args.no_publish}")
    log(f"  before: {json.dumps(before)}")
    interrupted = None
    try:
        preflight(cy)
        tniche = typeset_niche() if args.typeset != 0 else ""                    # rev26 (audit Low 1): asked once; the brief moves the rotation on
        if args.typeset is None:                                                 # rev31: no --typeset given: the count comes from BENCH /control
            args.typeset = typeset_count(tniche) if tniche else 0
            if not args.typeset: tniche = ""
        log(f"  lettered designs tonight: {args.typeset} {('for ' + tniche) if tniche else '(none)'}")
        # ---- text window
        if cy.text_window():
            due, why = scout_due()
            if (args.scout and not why.startswith("held")) or due:
                log(f"  scouting: {'--scout' if args.scout else why}")
                out = cy.agent("scout", "--seeds", "seeds/", summary_tail=3)
                if not cy.dry and "queue:" in out: mark_scouted()
                cy.agent("laser_log", where=ROOT / "tools")                      # rev5: after every SCOUT run
            else:
                log(f"  scout not due ({why})")
            cy.agent("warden")
            if nightly("picture_line"):                                          # rev21
                cy.agent("forge", "brief", needs="llama", summary_tail=2)
            else:
                cy.steps.append(("forge brief", "skipped", 0, "picture line off in config"))
            if args.typeset and tniche:                                          # rev7; rev26: the niche is chosen once per cycle
                cy.agent("typeset", "brief", "--n", str(args.typeset), "--niche", tniche, needs="llama")
        else:
            cy.steps.append(("text window", "FAILED", 0, "llama-server never came up"))
        # ---- image window
        mid = pending_counts()
        art = typeset_missing() if args.typeset and not cy.dry else 0           # rev7
        pics = 0
        if nightly("picture_sets"):                                              # rev29
            import picset
            pics = picset.missing()
        want_render = ((mid["briefs_unrendered"] + mid["designs_fix"] if nightly("picture_line") else 0) + art + pics) > 0   # rev21; rev29
        if args.no_render:
            log("\n  render skipped (--no-render)")
        elif not want_render:
            log("\n  nothing to render; image window not opened")
        elif cy.image_window():
            cy.render_window = datetime.now()                                                               # rev6
            if nightly("picture_line"): cy.agent("forge", "render", "--limit", str(args.render_limit), needs="comfy", summary_tail=2)   # rev3: cap per cycle; rev21
            if art: cy.agent("typeset", "icons", needs="comfy")                                             # rev7
            if pics: cy.agent("picset", "render", needs="comfy")                                            # rev29
            cy.close_image_window()
        else:
            cy.steps.append(("image window", "FAILED", 0, cy.window_fail or "ComfyUI never came up")); cy.text_window()
        # ---- any time
        cy.agent("lens")
        if nightly("picture_line"):                                              # rev21: approved picture designs without files stay as they are
            cy.agent("studio", "files")
        else:
            cy.steps.append(("studio files", "skipped", 0, "picture line off in config"))
        if args.typeset and tniche:                                              # rev7: CPU only; `queue` hands the designs to BENCH
            cy.agent("typeset", "build"); cy.agent("typeset", "cut"); cy.agent("typeset", "queue")
            cy.agent("typeset", "bundle", "--niche", tniche)                      # rev9; rev26: the brief's niche, not the rotation's next one (audit Low 1)
        if nightly("picture_sets"):                                              # rev29: CPU only; a bundle is a BENCH card
            cy.agent("picset", "prepare"); cy.agent("picset", "build")
        cy.agent("mockup", "card")                                            # rev14: preview cards for approved designs without one (CPU)
        cy.agent("mockdeck", "deck")                                          # rev18: mock-up sets for approved designs without one (CPU; replaces `mockup pair`, rev15)
        cy.agent("printdeck", "deck")                                         # rev19: tumbler, mug, tote, frame and sticker photos for sets and bundles without one (CPU)
        if not cy.text_window():                                   # rev4: llama back up (no-op if it never went down)
            cy.steps.append(("scribe", "skipped", 0, "llama-server not reachable after the image window"))
        else:
            if nightly("vision", True):                                          # rev27: read new designs back (agents/vision.py), recorded on the card
                cy.agent("vision", "check", "--all", "--status", "pending_lens,approved", "--new", "--apply", needs="llama")
            cy.agent("scribe", needs="llama")
        if args.no_publish:
            log("\n  publish skipped (--no-publish)")
        elif getattr(cy, "etsy_down", None):                                     # rev26
            cy.steps.append(("etsy steps", "FAILED", 0, f"Etsy refused the token check at selfcheck ({str(cy.etsy_down)[:160]}); herald states, publish and stats not run. Everything else ran"))
        else:
            cy.agent("herald", "states", summary_tail=1)                     # rev13: live Etsy states onto the record, for the duplicate rule
            if nightly("auto_draft"):                                            # rev21
                cy.agent("herald", "publish", "--max", str(int(nightly("max_new_drafts_per_night", 5))), summary_tail=1)
            else:
                cy.steps.append(("herald publish", "skipped", 0, "automatic drafting off in config; by hand: herald.py publish --max N"))
        if datetime.now().weekday() == 6 and not getattr(cy, "etsy_down", None) and etsy_reads_ok():   # rev26: no Etsy, or reads switched off
            cy.agent("herald", "stats")
    except SelfcheckFailed as e:
        interrupted = f"selfcheck failed: {e}"
        log(f"\n  !! cycle not started: {interrupted}")
    except Interrupted as e:
        interrupted = e.signame
        log(f"\n  !! cycle interrupted by {e.signame} at step {len(cy.steps)+1}; writing the report and releasing the lock")
        if not cy.dry and not llama_up():
            log("  (image window was open; llama-server left down — start it: systemctl --user start llama-server)")
    except Exception as e:
        interrupted = f"{type(e).__name__}: {str(e)[:200]}"
        log(f"\n  !! cycle crashed: {interrupted}")
    finally:
        if not cy.dry and not (interrupted and interrupted in ("SIGTERM", "SIGINT")):   # rev17: back up, unless asked to stop
            try:
                cy.agent("backup", "run", "--auto", where=ROOT / "tools", summary_tail=2)
            except Exception as e:
                log(f"  !! backup step crashed: {e}")
        LOCK.unlink(missing_ok=True)
        try:
            try:
                after = pending_counts()
            except Exception as e:                                               # rev26: say so in the report instead of writing none
                after = __import__("collections").defaultdict(int); interrupted = interrupted or f"queue counts unreadable at the end: {type(e).__name__}: {str(e)[:160]}"
            cy.report(before, after, args, interrupted)    # rev2: a report is written even when the cycle did not finish
        except Exception as e:
            log(f"  !! could not write the report: {e}")
            if not cy.dry:                                                       # rev26: and the phone hears about it
                try: notify.send("Elanel: nightly run NEEDS A LOOK", f"The report could not be written: {type(e).__name__}"[:200], 4, "warning")
                except Exception: pass
    if interrupted:
        sys.exit(1)


def phone_alert(steps, after, interrupted, minutes, backup_bad):
    """rev23: the report's headline for the phone. Counts and step names only: the public ntfy channel has no login."""
    bad = [f"{n} ({st.lower()})" for n, st, _, _ in steps if st in ("FAILED", "PARTIAL")]; L = []
    if interrupted: L.append(f"Did not finish: {str(interrupted)[:100]}")
    else: L.append(f"Finished in {minutes} min.")
    if bad: L.append("Problems: " + ", ".join(bad))
    if backup_bad: L.append("Backup needs a look.")
    for k, label in (("designs_pending", "designs to judge"), ("drafts_on_etsy", "drafts to publish"), ("dark_held", "held by the dark check"), ("vision_held", "held by the vision check")):
        if after.get(k): L.append(f"{after[k]} {label}")
    if isinstance(after.get("rules_held"), str): L.append("Listing rules could not be checked")
    elif after.get("rules_held"): L.append(f"{after['rules_held']} held by the listing rules")
    L.append("Full report: BENCH, Floor page")
    trouble = bool(interrupted or bad or backup_bad)
    return ("Elanel: nightly run NEEDS A LOOK" if trouble else notify.TITLE_OK), "\n".join(L), (4 if trouble else 3), ("warning" if trouble else "white_check_mark")


def _report(self, before, after, args, interrupted=None):
    took = datetime.now() - self.started
    L = []
    L.append(f"# FOREMAN report — {self.started:%Y-%m-%d %H:%M} → {datetime.now():%H:%M}  ({int(took.total_seconds()//60)} min){'  DRY RUN' if self.dry else ''}")
    L.append("")
    if interrupted:
        L.append(f"## CYCLE DID NOT FINISH — {interrupted}")
        L.append(f"Stopped after step {len(self.steps)} of the plan. Steps below are what completed" + ("; the pipeline counts are real." if after else "; the pipeline counts could not be read (shown as 0)."))
        L.append("")
    sc = OUT / "status" / "selfcheck.json"
    if sc.exists():
        s = json.loads(sc.read_text())
        L.append(f"## selfcheck {'passed' if s['ok'] else 'FAILED'}")
        L += [f"- {c['name']}: {c['detail']}" for c in s["checks"] if not c["ok"]]
        L += [f"- note: {n}" for n in s["notes"]]
        L.append("")
    rc = None
    if self.render_window and not self.dry:                     # rev6: also runs for an interrupted cycle
        try:
            rc = render_check(self.render_window, datetime.now())
            RENDER_NIGHTS.parent.mkdir(parents=True, exist_ok=True)
            with RENDER_NIGHTS.open("a") as f:
                f.write(json.dumps(rc) + "\n")
        except Exception as e:
            rc = {"alarms": [f"render check failed: {type(e).__name__}: {str(e)[:160]}"]}
    L.append("## Needs you")
    n_needs = len(L)                                                            # rev22
    if interrupted:                                                              # rev26: a cycle that did not finish is never "nothing"
        L.append(f"- **The cycle did not finish:** {str(interrupted)[:200]}")
    for name, status, secs, tail in self.steps:
        if status in ("FAILED", "PARTIAL"):
            L.append(f"- **STEP {status}: `{name}`**" + (f": {tail}" if tail else ""))
    for a in (rc or {}).get("alarms", []):
        L.append(f"- **RENDER ALARM:** {a}")
    if after['concepts_pending']:
        L.append(f"- **{after['concepts_pending']} concepts** to approve on BENCH ({after['concepts_flagged_pending']} carry a TM flag)")
    if after['designs_pending']:
        L.append(f"- **{after['designs_pending']} designs** to judge ({after['lens_fail']} failed a LENS gate; those sort last)")
    if after['drafts_on_etsy']:
        L.append(f"- **{after['drafts_on_etsy']} drafts** on Etsy wait for you: set the AI answer, then publish (list under Drafts to publish); nothing was activated")
    if after["briefs_unrendered"] and nightly("picture_line"):                   # rev22
        L.append(f"- {after['briefs_unrendered']} styled brief(s) still waiting to render (cap {getattr(args, 'render_limit', RENDER_LIMIT)} concepts per night)")
    if self.forced_stops:                                                        # rev8
        L.append(f"- **llama-server hung when stopped and was force-stopped ({self.forced_stops}x).** The cycle went on. If this shows up often, look at llama-server")
    if nightly("picture_sets"):                                                  # rev29
        try:
            import picset
            n = picset.waiting_taps()
            if n: L.append(f"- {n} picture(s) waiting on BENCH Spots: tap the paper patches and mark them Done, or they stay out of bundles")
            k = picset.waiting_keeps()                                           # rev30 (2026-11-11): streetwear pictures need a keep before use
            if k: L.append(f"- {k} streetwear picture(s) waiting on BENCH Pictures: keep or drop each; only kept ones go on designs or in bundles")
        except Exception as e:
            L.append(f"- could not count the pictures waiting on BENCH Spots: {e}")
    if after.get("typeset_fix"):                                                 # rev7
        L.append(f"- {after['typeset_fix']} typeset design(s) marked Fix: typeset can't act on Fix yet. Reject it, or approve it as it is")
    if after.get("dark_held"):                                                   # rev10
        L.append(f"- **{after['dark_held']} approved design(s) held from Etsy by the dark-background check** (white would show on a dark shirt). BENCH marks them in red; `python3 agents/studio.py dark-check` lists them. Look at each on dark, then `studio.py dark-ok <variant_id>` or remake the file")
    if after.get("vision_held"):                                                 # rev28
        L.append(f"- **{after['vision_held']} approved design(s) held from Etsy by the vision check** (a word missing or printed twice). BENCH marks them in red. Look at each, then `python3 agents/vision.py ok <variant_id>` or reject the design")
    if after["listings_parked"]:
        L.append(f"- {after['listings_parked']} listings parked (needs_copy): SCRIBE could not write honest copy; see out/scribe log")
    if isinstance(after.get("rules_held"), str):                                 # rev22: the check itself failed
        L.append(f"- **The listing rules could not be checked:** {after['rules_held']}")
    elif after.get("rules_held"):                                                # rev12
        L.append(f"- **{after['rules_held']} approved listing(s) held from Etsy by the listing rules** (title, price, section, duplicate, claims): `python3 agents/listing_rules.py` names each rule")
    sendable = after.get("listings_waiting", 0) - (after["rules_held"] if isinstance(after.get("rules_held"), int) else 0)   # rev22
    if sendable > 0 and not nightly("auto_draft"):
        L.append(f"- {sendable} approved listing(s) written and not on Etsy yet; automatic drafting is off. To send some: `python3 agents/herald.py publish --max N`")
    new = sum(1 for d in drafts_waiting() if d["published_at"] >= f"{self.started:%Y-%m-%dT%H:%M:%S}")   # rev16: by creation time
    if new:                                                                      # rev12
        L.append(f"- **{new} new draft(s) this cycle**: set \"How is this digital content created?\" = With an AI generator in the Etsy editor before publishing (the API has no field for it)")
    L.extend(backup_lines())                                                    # rev17
    if len(L) == n_needs:                                                        # rev22
        L.append("Nothing needs you.")
    L.append("")
    if after["drafts_on_etsy"]:                                                  # rev16: the checklist itself
        L.append("## Drafts to publish")
        L.extend(drafts_checklist())
        L.append("")
    L.append("## This cycle")
    for name, status, secs, tail in self.steps:
        mark = {"ok": "✓", "PARTIAL": "!", "FAILED": "✗", "skipped": "–", "dry": "·"}.get(status, "?")
        L.append(f"- {mark} `{name}` {status} {secs}s" + (f": {tail}" if tail else ""))
    L.append("")
    if RENDER_NIGHTS.exists():                                    # rev6
        nights = [json.loads(x) for x in RENDER_NIGHTS.read_text().splitlines() if x.strip()][-7:]
        L.append("## Render times (last 7 image windows)")
        L.append("| started | images | median s | slowest s | image-model loads | alarm |")
        L.append("|---|---|---|---|---|---|")
        for n in nights:
            L.append(f"| {n.get('since', '?')[:16]} | {n.get('images', 0)} | {n.get('median_s') or '-'} | {n.get('slowest_s') or '-'} | "
                     f"{n.get('image_model_loads', '?')} | {'YES' if n.get('alarms') else ''} |")
        L.append("")
    L.append("## Pipeline")
    keys = [("concepts_approved", "approved concepts"), ("briefs_unrendered", "briefs waiting to render"), ("designs_fix", "fixes pending"),
            ("designs_approved_no_files", "approved designs without files"), ("listings_waiting", "listings ready to draft (approved, not on Etsy)")]
    for k, label in keys:
        L.append(f"- {label}: {before.get(k, '?')} → {after.get(k, '?')}")
    L.append(backup_footer())                                                    # rev17
    text = "\n".join(L)
    p = REPORTS / (f"dry-{self.started:%Y-%m-%d-%H%M}.md" if self.dry else f"foreman-{self.started:%Y-%m-%d-%H%M}.md")   # rev22: a dry run never replaces the real report
    p.write_text(text + f"\n\n_generated {datetime.now():%Y-%m-%d %H:%M} PST by FOREMAN rev26_\n")
    if not self.dry:
        (REPORTS / "latest.md").write_text(p.read_text())
        title, body, prio, tags = phone_alert(self.steps, after, interrupted, int(took.total_seconds() // 60), bool(backup_lines()))   # rev23
        notify.send(title, body, prio, tags)
    self.log("\n" + text)
    self.log(f"\nreport: {p}")

Cycle.report = _report


# ---------------------------------------------------------------- cli
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--scout", action="store_true"); r.add_argument("--no-render", action="store_true")
    r.add_argument("--render-limit", type=int, default=RENDER_LIMIT, help=f"concepts rendered per cycle (default {RENDER_LIMIT}; fixes are extra)")
    r.add_argument("--no-publish", action="store_true"); r.add_argument("--dry-run", action="store_true")
    r.add_argument("--typeset", type=int, default=None, help=f"typeset designs made per cycle (default: config nightly.typeset_per_niche / typeset_per_night, else {TYPESET_PER_NIGHT}; 0 = none)")   # rev31   # rev7
    sub.add_parser("status")
    sub.add_parser("drafts", help="rev16: listings still in draft on Etsy, with the AI answer to set before publishing")
    k = sub.add_parser("render-check", help="rev6: render times and model loads for a past window, from ComfyUI's journal")
    k.add_argument("--since", required=True, help='"YYYY-MM-DD HH:MM"'); k.add_argument("--until", default=None, help='"YYYY-MM-DD HH:MM" (default now)')
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    if args.cmd == "render-check":
        rc = render_check(datetime.fromisoformat(args.since), datetime.fromisoformat(args.until) if args.until else datetime.now())
        print(json.dumps(rc, indent=1)); sys.exit(1 if rc["alarms"] else 0)
    if args.cmd == "drafts":                                                     # rev16
        L = drafts_checklist(); print("\n".join(L) if L else "no listing is in draft on Etsy (as of the last herald.py states)"); return
    cmd_status() if args.cmd == "status" else cmd_run(args)


if __name__ == "__main__":
    main()
