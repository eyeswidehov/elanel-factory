#!/usr/bin/env python3
# patch_bench_login-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Yes, add it"). BENCH checks a login on every request except a bare health check. Anchor-checked and idempotent; backs up to out/.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; F = ROOT / "bench/app.py"; s = F.read_text()
if "require_login" in s: print("already patched"); sys.exit(0)
P = [('from fastapi import FastAPI, HTTPException\n', 'from fastapi import FastAPI, HTTPException, Request\n'),
     ('app = FastAPI(title="BENCH", version="1.4")\n', 'app = FastAPI(title="BENCH", version="1.4")\n\nfrom bench import auth   # v2.13 (2026-11-09): login, pipeline audit High 1\n\n\n@app.middleware("http")\nasync def require_login(request: Request, call_next):\n    stop = auth.check(request.url.path, request.headers.get("authorization"), request.client.host if request.client else "?")\n    return stop if stop is not None else await call_next(request)\n'),
     ('    return {"ok": True, "root": str(ROOT)}\n', '    return {"ok": True}                 # public: says nothing else\n')]
for a, _ in P:
    if s.count(a) != 1: sys.exit(f"anchor found {s.count(a)} times, nothing changed: {a[:60]!r}")
b = ROOT / "out" / f"app.py.bak-{datetime.now():%Y-%m-%d-%H%M%S}-patch-login"; shutil.copy2(F, b)
for a, x in P: s = s.replace(a, x, 1)
F.write_text(s)
try: py_compile.compile(str(F), doraise=True)
except py_compile.PyCompileError as e: shutil.copy2(b, F); sys.exit(f"compile failed, restored: {e}")
print("patched; backup", b.name)
