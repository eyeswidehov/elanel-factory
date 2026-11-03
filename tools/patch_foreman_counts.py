#!/usr/bin/env python3
# patch_foreman_counts.py rev1 - 2026-11-03 PST
# FOREMAN rev5, for the shorter route to the timer:
#   * a step's status comes from the counts in its "done" line as well as its exit code. forge render exits 0 with every image failed.
#   * selfcheck runs first; if it fails the cycle doesn't start and the report says why.
#   * tools/laser_log.py runs after every SCOUT run (Hov's standing rule; FOREMAN didn't run it).
#   * briefs_unrendered counts only what FORGE rev16 will render, so held briefs don't open the image window every night.
#   * render cap 15 -> 5 concepts: 5 x 4 variants x 2 seeds = 40 images, about 80 min at 118 s. 15 made 120 against ~22 needed.
# Needs FORGE rev16 (not_listable) and agents/selfcheck.py.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "agents" / "foreman.py"
src = PY.read_text()
if "foreman-rev5-2026-11-03.py" in src:
    print("foreman.py already has rev5; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ('''foreman-rev4-2026-10-31.py\n''', '''foreman-rev5-2026-11-03.py\n'''),
    ('''rev4 2026-10-31 06:45 PDT — SCRIBE moved''',
     '''rev5 2026-11-03 PST — step status from the counts in the "done" line, not only the exit code (new status PARTIAL). selfcheck first: a failure
  stops the cycle and the report says why. laser_log after every SCOUT run. briefs_unrendered counts only what FORGE rev16 will render.
  Render cap 15 -> 5 concepts (40 images, about 80 min at 118 s).
rev4 2026-10-31 06:45 PDT — SCRIBE moved'''),
    ('''import os\nimport signal\n''', '''import os\nimport re\nimport signal\n'''),
    ('''import httpx\n''', '''import httpx\n\nfrom forge import not_listable\n'''),
    ('''RENDER_LIMIT = 15          # rev3: concepts per cycle (Hov, 2026-10-31); 4 variants x 2 seeds x ~50 s ≈ 100 min\n''',
     '''RENDER_LIMIT = 5           # rev5: concepts per cycle; 4 variants x 2 seeds x ~118 s ≈ 80 min. Was 15 (Hov, 2026-10-31), about 4 h\n'''),
    ('''class Cycle:\n''',
     '''def step_status(name, returncode, out):
    """rev5: judged by the last "done" line's counts too: forge render exits 0 with every image failed. Scout must reach its queue line."""
    if returncode != 0: return "FAILED"
    if name == "scout" and "queue:" not in out: return "FAILED"
    done = re.findall(r"^\\s*done\\b.*$", out, re.M)
    if not done: return "ok"
    bad = sum(int(n) for n in re.findall(r"(\\d+) (?:failed|parked)\\b", done[-1]))
    if not bad: return "ok"
    good = re.search(r"(\\d+) (?:rendered|ready|draft\\(s\\) complete)\\b", done[-1])
    return "PARTIAL" if good and int(good.group(1)) else "FAILED"


class Cycle:\n'''),
    ('''    def agent(self, name, *args, needs=None, summary_tail=1):\n''', '''    def agent(self, name, *args, needs=None, summary_tail=1, where=AGENTS):\n'''),
    ('''[PY, str(AGENTS / f"{name}.py"), *args]''', '''[PY, str(where / f"{name}.py"), *args]'''),
    ('''        status = "ok" if r.returncode == 0 else "FAILED"\n''', '''        status = step_status(name, r.returncode, out)\n'''),
    ('''        "briefs_unrendered": sum(1 for b in briefs if b.get("status") == "ready" and b.get("briefed_at") not in rendered_briefs),\n''',
     '''        "briefs_unrendered": sum(1 for b in briefs if b.get("status") == "ready" and b.get("briefed_at") not in rendered_briefs
                                 and not not_listable(b, status.get(b.get("concept_id"), ""))),   # rev5: what FORGE rev16 will render\n'''),
    ('''    rendered_briefs = {(v.get("brief_at")) for v in variants}\n''',
     '''    rendered_briefs = {(v.get("brief_at")) for v in variants}
    status = {c.get("concept_id"): c.get("status") or "" for c in concepts}\n'''),
    ('''# ---------------------------------------------------------------- the cycle\ndef cmd_run(args):\n''',
     '''# ---------------------------------------------------------------- the cycle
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


def cmd_run(args):\n'''),
    ('''    try:\n        # ---- text window\n''', '''    try:\n        preflight(cy)\n        # ---- text window\n'''),
    ('''                if not cy.dry and "queue:" in out: mark_scouted()\n''',
     '''                if not cy.dry and "queue:" in out: mark_scouted()
                cy.agent("laser_log", where=ROOT / "tools")                      # rev5: after every SCOUT run\n'''),
    ('''    except Interrupted as e:\n        interrupted = e.signame\n''',
     '''    except SelfcheckFailed as e:
        interrupted = f"selfcheck failed: {e}"
        log(f"\\n  !! cycle not started: {interrupted}")
    except Interrupted as e:\n        interrupted = e.signame\n'''),
    ('''    L.append("## Needs you")\n''',
     '''    sc = OUT / "status" / "selfcheck.json"
    if sc.exists():
        s = json.loads(sc.read_text())
        L.append(f"## selfcheck {'passed' if s['ok'] else 'FAILED'}")
        L += [f"- {c['name']}: {c['detail']}" for c in s["checks"] if not c["ok"]]
        L += [f"- note: {n}" for n in s["notes"]]
        L.append("")
    L.append("## Needs you")\n'''),
    ('''{"ok": "✓", "FAILED": "✗", "skipped": "–", "dry": "·"}''', '''{"ok": "✓", "PARTIAL": "!", "FAILED": "✗", "skipped": "–", "dry": "·"}'''),
    ('''by FOREMAN rev4_''', '''by FOREMAN rev5_'''),
]
out = src
for old, new in EDITS:
    if out.count(old) != 1:
        print(f"anchor found {out.count(old)}x, expected 1 — not patching:\n  {old[:120]}"); sys.exit(1)
    out = out.replace(old, new)

if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "foreman.py", "foreman.py", n=0))
    print("\ndry run: nothing written"); sys.exit(0)

b = ROOT / "out" / f"foreman.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-rev5"
shutil.copy2(PY, b)
PY.write_text(out)
try:
    py_compile.compile(str(PY), doraise=True)
except Exception as e:
    shutil.copy2(b, PY)
    print(f"compile failed, restored from {b}: {e}"); sys.exit(1)
print(f"patched agents/foreman.py to rev5; backup {b.relative_to(ROOT)}")
