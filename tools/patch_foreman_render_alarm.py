#!/usr/bin/env python3
# patch_foreman_render_alarm.py rev1 - 2026-11-06 00:55 PST
# FOREMAN rev6 (Hov 2026-11-06: build the render-time and reload alarm). The per-image model reload ran 5 nights unnoticed because
#   FOREMAN never looked at render times. Now, for the image window, FOREMAN reads ComfyUI's journal and reports images, median and
#   slowest seconds, and how many times the 39 GB image model loaded. "Needs you" gets a line when the median is over 150 s
#   (Hov 2026-11-03) or the image model loaded more than once. One line per night goes to out/status/render-nights.jsonl and the
#   report shows the last 7. `foreman.py render-check --since ... --until ...` runs the same check on any past window.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FOREMAN = ROOT / "agents" / "foreman.py"
if "foreman-rev6-2026-11-06.py" in FOREMAN.read_text():
    print("foreman.py already has rev6; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    (r'''foreman-rev5-2026-11-03.py
''', r'''foreman-rev6-2026-11-06.py
'''),
    (r'''rev5 2026-11-03 PST — step status''', r'''rev6 2026-11-06 PST — render-time and reload alarm. After the image window FOREMAN reads ComfyUI's journal for that window: images,
  median and slowest seconds, image-model loads. Median over RENDER_ALARM_S (150 s, Hov 2026-11-03) or more than one load of the image
  model -> "Needs you". One line per night in out/status/render-nights.jsonl; the report shows the last 7. `render-check` runs it by hand.
rev5 2026-11-03 PST — step status'''),
    (r'''RENDER_LIMIT = 5           # rev5''', r'''RENDER_ALARM_S = 150       # rev6: median render seconds over this -> "Needs you" (Hov 2026-11-03)
RENDER_NIGHTS = OUT / "status" / "render-nights.jsonl"   # rev6: one line per image window
RENDER_LIMIT = 5           # rev5'''),
    (r'''class Cycle:
    def __init__(self, dry):
''', r'''def render_check(since: datetime, until: datetime) -> dict:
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
'''),
    (r'''        self.steps = []          # (name, status, seconds, summary)
''', r'''        self.steps = []          # (name, status, seconds, summary)
        self.render_window = None   # rev6: when forge render started; the report checks ComfyUI's journal from here
'''),
    (r'''            cy.agent("forge", "render", "--limit", str(args.render_limit), needs="comfy", summary_tail=2)   # rev3: cap per cycle
''', r'''            cy.render_window = datetime.now()                                                               # rev6
            cy.agent("forge", "render", "--limit", str(args.render_limit), needs="comfy", summary_tail=2)   # rev3: cap per cycle
'''),
    (r'''    L.append("## Needs you")
''', r'''    rc = None
    if self.render_window and not self.dry:                     # rev6: also runs for an interrupted cycle
        try:
            rc = render_check(self.render_window, datetime.now())
            RENDER_NIGHTS.parent.mkdir(parents=True, exist_ok=True)
            with RENDER_NIGHTS.open("a") as f:
                f.write(json.dumps(rc) + "\n")
        except Exception as e:
            rc = {"alarms": [f"render check failed: {type(e).__name__}: {str(e)[:160]}"]}
    L.append("## Needs you")
    for a in (rc or {}).get("alarms", []):
        L.append(f"- **RENDER ALARM:** {a}")
'''),
    (r'''    L.append("## Pipeline")
''', r'''    if RENDER_NIGHTS.exists():                                    # rev6
        nights = [json.loads(x) for x in RENDER_NIGHTS.read_text().splitlines() if x.strip()][-7:]
        L.append("## Render times (last 7 image windows)")
        L.append("| started | images | median s | slowest s | image-model loads | alarm |")
        L.append("|---|---|---|---|---|---|")
        for n in nights:
            L.append(f"| {n.get('since', '?')[:16]} | {n.get('images', 0)} | {n.get('median_s') or '-'} | {n.get('slowest_s') or '-'} | "
                     f"{n.get('image_model_loads', '?')} | {'YES' if n.get('alarms') else ''} |")
        L.append("")
    L.append("## Pipeline")
'''),
    (r'''PDT by FOREMAN rev5_''', r'''PDT by FOREMAN rev6_'''),
    (r'''    sub.add_parser("status")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    cmd_status() if args.cmd == "status" else cmd_run(args)
''', r'''    sub.add_parser("status")
    k = sub.add_parser("render-check", help="rev6: render times and model loads for a past window, from ComfyUI's journal")
    k.add_argument("--since", required=True, help='"YYYY-MM-DD HH:MM"'); k.add_argument("--until", default=None, help='"YYYY-MM-DD HH:MM" (default now)')
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    if args.cmd == "render-check":
        rc = render_check(datetime.fromisoformat(args.since), datetime.fromisoformat(args.until) if args.until else datetime.now())
        print(json.dumps(rc, indent=1)); sys.exit(1 if rc["alarms"] else 0)
    cmd_status() if args.cmd == "status" else cmd_run(args)
'''),
]


src = FOREMAN.read_text(); out = src
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"foreman.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/foreman.py", "b/foreman.py"))
    sys.exit(0)
bak = ROOT / "out" / f"foreman.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-render-alarm"
shutil.copy2(FOREMAN, bak); print(f"backup {bak}")
try:
    FOREMAN.write_text(out); py_compile.compile(str(FOREMAN), doraise=True)
except Exception as e:
    shutil.copy2(bak, FOREMAN)
    sys.exit(f"FAILED, restored from backup: {e}")
print("foreman.py rev6 applied; compiles")
