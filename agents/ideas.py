"""
agents/ideas.py rev1 — 2026-11-12 PST — "Turn finds into ideas" for BENCH /control (job ideas_from_finds).

`ideas.py from-finds --niche N`:
  1. the text model must be up (llama-server on 127.0.0.1:8080); this job never starts or stops a model;
  2. COMPASS writes a brief for the niche if it has none;
  3. ALMANAC adds the niche's finds (research/inbox/<niche>-*.txt: what Hov pasted, and hand reads filed there) to its library; no fetching;
  4. MUSE proposes main phrases and phrases from the library, hand finds first (its own checks: limits, blocklist, spelling, already known);
  5. COMPASS scores them.
The ideas wait in queue/08-proposals.json as pending; Hov says yes or no on BENCH /control. Nothing is written to a word file here.
"""
import argparse
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def llama_up() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8080/v1/models", timeout=5) as r: return r.status == 200
    except Exception:
        return False


def step(*argv) -> None:
    print("$", " ".join(argv[1:]), flush=True)
    r = subprocess.run([PY, *argv], cwd=ROOT)
    if r.returncode: sys.exit(f"stopped: {argv[1]} {argv[2]} exited {r.returncode}")


def from_finds(niche: str) -> None:
    if not (ROOT / "seeds" / "typeset" / f"{niche}.txt").exists(): sys.exit(f"no word file for {niche}")
    finds = sorted((ROOT / "research" / "inbox").glob(f"{niche}-*.txt"))
    if not finds: sys.exit(f"no finds for {niche} yet: paste some on the Control page first")
    if not llama_up(): sys.exit("the text model is not running (start it: systemctl --user start llama-server), and never during a nightly cycle")
    if not list((ROOT / "research" / "briefs").glob(f"{niche}-*.yaml")):
        step("agents/compass.py", "brief", "--niche", niche)
    step("agents/almanac.py", "run", "--niche", niche, "--inbox-only")
    step("agents/muse.py", "propose", "--niche", niche, "--kinds", "main,phrase")
    step("agents/compass.py", "rank", "--niche", niche)
    print("done: the ideas wait on BENCH /control")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    s = ap.add_subparsers(dest="cmd", required=True)
    f = s.add_parser("from-finds"); f.add_argument("--niche", required=True)
    a = ap.parse_args()
    from_finds(a.niche)
