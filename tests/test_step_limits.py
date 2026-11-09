#!/usr/bin/env python3
# test_step_limits-rev1-2026-11-09.py
# Created 2026-11-09 PST. A stuck step is stopped and the night goes on; repeated render failures end a render. Scratch folders, no ComfyUI, no Etsy. Run: .venv/bin/python tests/test_step_limits.py
import json, os, subprocess, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import foreman as F, forge, typeset as T
ok = []
def check(n, c, x=""): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (f"   {x}" if x else ""), flush=True)
d = Path(tempfile.mkdtemp()); pid = d / "child.pid"
(d / "stuck.py").write_text(f"import subprocess, sys, time\np = subprocess.Popen(['sleep', '300']); open({str(pid)!r}, 'w').write(str(p.pid))\nprint('started', flush=True); time.sleep(300)\n")
(d / "fine.py").write_text("print('done: 1 ready')\n")
(d / "deaf.py").write_text("import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nprint('ignoring', flush=True); time.sleep(300)\n")
real = F.nightly; F.nightly = lambda k, default=False: {"default": 0.05} if k == "step_limit_minutes" else real(k, default)
cy = types.SimpleNamespace(dry=False, steps=[], log=lambda s: None)
t = time.time(); F.Cycle.agent(cy, "stuck", where=d); e = time.time() - t
st = cy.steps[-1]; check("a stuck step is stopped at its limit", st[1] == "FAILED" and "limit" in st[3] and e < 15, f"{st[1]}, {e:.0f}s, {st[3]}")
time.sleep(0.5); gone = subprocess.run(["ps", "-o", "stat=", "-p", pid.read_text()], capture_output=True, text=True).stdout.strip()
check("what it started is stopped too", gone == "" or gone.startswith("Z"), f"state {gone!r}")
F.Cycle.agent(cy, "fine", where=d); check("the night goes on to the next step", cy.steps[-1][1] == "ok")
F.Cycle.agent(cy, "deaf", where=d); check("a step that ignores a polite stop is still ended", cy.steps[-1][1] == "FAILED")
F.nightly = real
check("limits come from config", F.step_limit("forge", ["render", "--limit", "5"]) == 240 and F.step_limit("warden", []) == 60)
# FORGE: 3 failures in a row end the render
q = d / "q"; q.mkdir(); forge.QUEUE = q
vs = [{"name": f"v{i}", "prompt": "p", "style": "s"} for i in range(4)]
(q / "02-briefs.json").write_text(json.dumps({"briefs": [{"concept_id": f"c{i}", "keyword": "k", "status": "ready", "briefed_at": "t", "variants": vs} for i in range(3)]}))
(q / "01-concepts.json").write_text(json.dumps({"queue": []})); (q / "03-designs.json").write_text(json.dumps({"generated": None, "designs": []}))
calls = []; forge.llama_up = lambda: False; forge.comfy_up = lambda: True; forge.render_variant = lambda *a, **k: (calls.append(1), (_ for _ in ()).throw(RuntimeError("stuck")))[1]
forge.render_fixes = lambda *a, **k: 0
for n in ("wait_ready", "llama_stopped"):
    pass
a = types.SimpleNamespace(concept="", variants="", seeds=2, all=True, reseed=False, limit=0, timeout=1, dry_run=False)
try:
    forge.cmd_render(a)
except SystemExit as e:
    print("exit", e)
check("FORGE stops after 3 failures in a row", len(calls) == 3, f"{len(calls)} tries of 24")
# TYPESET: same, through the icon loop
calls.clear(); import subprocess as sp; rr = sp.run
b = d / "batch"; b.mkdir(); (b / "specs.json").write_text(json.dumps({"designs": []}))
T.latest = lambda *a, **k: b; T.needed = lambda s: [("icon", "gingerbread", f"thing{i}") for i in range(10)]; T.lib_file = lambda k, p, n: d / "icons" / f"{n}.png"; T.logger = lambda: (lambda m: print(m, flush=True))
forge.load_graph = lambda: {"6": {"inputs": {}}, "3": {"inputs": {}}, "58": {"inputs": {}}, "60": {"inputs": {}}}; forge.submit = lambda *a: "id"
forge.wait_for = lambda *a: (calls.append(1), (_ for _ in ()).throw(RuntimeError("stuck")))[1]
sp.run = lambda *a, **k: types.SimpleNamespace(returncode=1)
try: T.cmd_icons(types.SimpleNamespace(batch=""))
finally: sp.run = rr
check("TYPESET stops after 3 failures in a row", len(calls) == 3, f"{len(calls)} tries")
print(f"{sum(ok)} of {len(ok)} passed"); sys.exit(0 if all(ok) else 1)
