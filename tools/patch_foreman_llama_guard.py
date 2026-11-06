#!/usr/bin/env python3
# patch_foreman_llama_guard.py rev1 - 2026-11-06 10:25 PST
# FOREMAN rev8 (Hov 2026-11-06: "Yes, add it"). On 2026-11-06 09:05 `systemctl --user stop llama-server` reported stopped while the
#   llama-server process had hung (it ignored SIGTERM) and kept about 35 GB; ComfyUI loaded beside it and the kernel killed ComfyUI twice.
#   FOREMAN's image window trusted the stop and a 3 s sleep. Now it looks for the process itself: after the stop, a llama-server process
#   that is still there is force-stopped (SIGKILL) and waited for; if it will not go, the image window is not opened and the report says
#   why. A hung process is also caught when the server no longer answers on its port. A forced stop is listed under Needs you.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FOREMAN = ROOT / "agents" / "foreman.py"
if "foreman-rev8-2026-11-06.py" in FOREMAN.read_text():
    print("foreman.py already has rev8; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

EDITS = [
    ("foreman-rev7-2026-11-06.py\n", "foreman-rev8-2026-11-06.py\n"),
    ("rev7 2026-11-06 PST — TYPESET in the cycle (Hov):",
     "rev8 2026-11-06 PST — the image window checks that llama-server is really gone. `systemctl stop` reported stopped on 2026-11-06 while the\n"
     "  process had hung and kept about 35 GB, and the kernel killed ComfyUI for memory. Now: stop, then look for the process by name; one that\n"
     "  is still there is force-stopped; if it will not exit the window is not opened. A forced stop is listed under Needs you.\n"
     "rev7 2026-11-06 PST — TYPESET in the cycle (Hov):"),
    ('''def comfy_up(t=3.0):
''', '''def llama_alive() -> bool:
    """rev8: a llama-server process exists, whether or not it answers on its port (a hung one holds its memory)."""
    return subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True).returncode == 0


def comfy_up(t=3.0):
'''),
    ('''        self.render_window = None   # rev6: when forge render started; the report checks ComfyUI's journal from here
''', '''        self.render_window = None   # rev6: when forge render started; the report checks ComfyUI's journal from here
        self.forced_stops = 0       # rev8: times llama-server had to be force-stopped
        self.window_fail = ""       # rev8: why the image window did not open
'''),
    ('''        if llama_up():
            self.log("  stopping llama-server (image window)"); systemctl("stop", "llama-server"); time.sleep(3)
        if not comfy_up():
''', '''        if llama_up() or llama_alive():
            self.log("  stopping llama-server (image window)"); systemctl("stop", "llama-server"); time.sleep(3)
        if llama_alive():                                                        # rev8: stopped on paper, still holding its memory
            self.log("  !! llama-server is still running after the stop: force-stopping it")
            subprocess.run(["pkill", "-9", "-x", "llama-server"]); self.forced_stops += 1
            t0 = time.time()
            while llama_alive() and time.time() - t0 < 30: time.sleep(1)
            if llama_alive():
                self.window_fail = "llama-server would not exit, so ComfyUI was not loaded beside it"
                self.log(f"  !! {self.window_fail}"); return False
        if not comfy_up():
'''),
    ('''            cy.steps.append(("image window", "FAILED", 0, "ComfyUI never came up")); cy.text_window()
''', '''            cy.steps.append(("image window", "FAILED", 0, cy.window_fail or "ComfyUI never came up")); cy.text_window()
'''),
    ('''    if after.get("typeset_fix"):                                                 # rev7
''', '''    if self.forced_stops:                                                        # rev8
        L.append(f"- **llama-server hung when stopped and was force-stopped ({self.forced_stops}x).** The cycle went on. If this shows up often, look at llama-server")
    if after.get("typeset_fix"):                                                 # rev7
'''),
    ("PDT by FOREMAN rev7_", "PDT by FOREMAN rev8_"),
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
bak = ROOT / "out" / f"foreman.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-llama-guard"
shutil.copy2(FOREMAN, bak); print(f"backup {bak}")
try:
    FOREMAN.write_text(out); py_compile.compile(str(FOREMAN), doraise=True)
except Exception as e:
    shutil.copy2(bak, FOREMAN)
    sys.exit(f"FAILED, restored from backup: {e}")
print("foreman.py rev8 applied; compiles")
