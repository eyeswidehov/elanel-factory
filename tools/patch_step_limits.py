#!/usr/bin/env python3
# patch_step_limits-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Yes, add them"; pipeline audit High 3). FOREMAN rev24: a time limit on every step, the stuck step and its children stopped, the night goes on. FORGE rev22 and TYPESET rev4e: 3 render failures in a row end the render.
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; TS = datetime.now().strftime("%Y-%m-%d-%H%M%S")
Fs = {"foreman": ROOT / "agents/foreman.py", "forge": ROOT / "agents/forge.py", "typeset": ROOT / "agents/typeset.py", "cfg": ROOT / "config/factory.yaml"}; S = {k: p.read_text() for k, p in Fs.items()}
if "step_limit_minutes" in S["foreman"]: print("already patched"); sys.exit(0)
P = {"foreman": [
 ('foreman-rev23-2026-11-09.py\n', 'foreman-rev24-2026-11-09.py\n'),
 ('rev23 2026-11-09 PST — a short status alert', 'rev24 2026-11-09 PST — every step has a time limit (config nightly.step_limit_minutes): over it, the step and its children are stopped, it reports FAILED and the night goes on. `tools/patch_step_limits.py`.\nrev23 2026-11-09 PST — a short status alert'),
 ('by FOREMAN rev23_', 'by FOREMAN rev24_'),
 ('''        r = subprocess.run([PY, str(where / f"{name}.py"), *args], cwd=ROOT, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip()
        for ln in out.splitlines()[-40:]:
            self.log("  " + ln)
        tail = " | ".join(out.splitlines()[-summary_tail:]) if out else ""
        status = step_status(name, r.returncode, out)
''', '''        limit = step_limit(name, args)                                         # rev24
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
'''),
 ('def nightly(key, default=False):\n', '''def step_limit(name, args):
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


def nightly(key, default=False):
'''),
 ],
 "forge": [
 ('forge-rev21-2026-11-06.py\n', 'forge-rev22-2026-11-09.py\nrev22 2026-11-09 PST — 3 renders failing in a row end the render: a dead ComfyUI no longer costs 900 s an image (pipeline audit High 3).\n'),
 ('    ok = fail = 0\n    for b, missing in todo:\n', '    ok = fail = row = 0                                                       # rev22: row = failures in a row\n    for b, missing in todo:\n'),
 ("                    w.append(b[\"concept_id\"], out, meta=meta); ok += 1\n", "                    w.append(b[\"concept_id\"], out, meta=meta); ok += 1; row = 0\n"),
 ('                    log(f"    FAILED {type(e).__name__}: {str(e)[:300]}"); fail += 1\n                    w.append(b["concept_id"], {"variant_id": f"{b[\'concept_id\']}-{v[\'name\']}-fail-{int(time.time())}"', '                    log(f"    FAILED {type(e).__name__}: {str(e)[:300]}"); fail += 1; row += 1\n                    w.append(b["concept_id"], {"variant_id": f"{b[\'concept_id\']}-{v[\'name\']}-fail-{int(time.time())}"'),
 ('                w.flush()                                                           # rev10: merge into a fresh read after every render\n    log(f"done: {ok} rendered, {fail} failed -> {dp}   (open BENCH /designs)")\n',
  '                w.flush()                                                           # rev10: merge into a fresh read after every render\n                if row >= RENDER_FAIL_STOP: break\n            if row >= RENDER_FAIL_STOP: break\n        if row >= RENDER_FAIL_STOP:\n            log(f"  STOPPED: {row} renders failed in a row; is ComfyUI stuck? The rest wait for the next run."); break\n    log(f"done: {ok} rendered, {fail} failed -> {dp}   (open BENCH /designs)")\n'),
 ('def cmd_render(args):\n', 'RENDER_FAIL_STOP = 3                                                          # rev22\n\n\ndef cmd_render(args):\n'),
 ],
 "typeset": [
 ('typeset-rev4d-2026-11-08.py\n', 'typeset-rev4e-2026-11-09.py\n'),
 ('    ok = bad = 0\n    w = h = ICON_PX\n', '    ok = bad = row = 0                                                       # rev4e: row = failures in a row; 3 end the run\n    w = h = ICON_PX\n'),
 ('                log(f"  {name}: FAILED {type(e).__name__}: {str(e)[:160]}"); continue\n            _icons.clear(); _art.clear()\n', '                log(f"  {name}: FAILED {type(e).__name__}: {str(e)[:160]}"); row += 1\n                if row >= forge.RENDER_FAIL_STOP: break\n                continue\n            row = 0\n            _icons.clear(); _art.clear()\n'),
 ('            dest.rename(dest.with_suffix(".rejected.png")) if dest.exists() else None\n    log(f"done: {ok} rendered, {bad} failed -> {ICON_DIR}")\n', '            dest.rename(dest.with_suffix(".rejected.png")) if dest.exists() else None\n        if row >= forge.RENDER_FAIL_STOP:\n            bad += 1; log(f"  STOPPED: {row} renders failed in a row; is ComfyUI stuck? The rest wait for the next run."); break\n    log(f"done: {ok} rendered, {bad} failed -> {ICON_DIR}")\n'),
 ], "cfg": []}
for k, L in P.items():
    for a, _ in L:
        if S[k].count(a) != 1: sys.exit(f"{k}: anchor found {S[k].count(a)} times, nothing changed: {a[:70]!r}")
a = '  max_new_drafts_per_night: 5       # used when auto_draft is on (Claude\'s default)\n'
if S["cfg"].count(a) != 1: sys.exit("cfg anchor")
S["cfg"] = S["cfg"].replace(a, a + '  step_limit_minutes:               # how long one step may run before it is stopped and the night goes on (Claude\'s defaults, a few times the longest run seen)\n    default: 60\n    forge render: 240\n    forge brief: 60\n    typeset icons: 90\n    typeset brief: 30\n    studio files: 120\n    scribe: 120\n    mockdeck deck: 90\n    printdeck deck: 45\n    herald publish: 90\n    herald states: 20\n    backup run: 60\n')
for k, p in Fs.items(): shutil.copy2(p, ROOT / "out" / f"{p.name}.bak-{TS}-patch-limits")
for k, L in P.items():
    for a, b in L: S[k] = S[k].replace(a, b, 1)
for k, p in Fs.items(): p.write_text(S[k])
try:
    for k in ("foreman", "forge", "typeset"): py_compile.compile(str(Fs[k]), doraise=True)
except py_compile.PyCompileError as e:
    for k, p in Fs.items(): shutil.copy2(ROOT / "out" / f"{p.name}.bak-{TS}-patch-limits", p)
    sys.exit(f"compile failed, restored: {e}")
print("patched")
