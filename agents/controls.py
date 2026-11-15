"""
agents/controls.py rev1 — 2026-11-12 PST — the settings behind BENCH /control (step 5b; Hov 2026-11-12: "build the control page so i can flip
the switches"; "Should SCOUT and the timer get buttons? YES"; lettered designs per night "both" (one number, and per niche)).

Every switch the page can flip is listed in CONTROLS, with the file it lives in, its type and its limits. Nothing else can be written from
the page. A change:
  1. is checked against its limits,
  2. backs the file up to out/control/backups/,
  3. replaces only that value in the file, keeping every comment (line edit; the file is read back with yaml and the value compared,
     and a mismatch restores the backup),
  4. is logged to out/control/changes.jsonl (who, when, old, new).
FOREMAN reads these files when each step is reached, so a change takes effect at the next cycle (the one running finishes as it started).

The timer (`foreman.timer`) is not a file: `timer(on)` runs `systemctl --user enable --now` or `disable --now`, logged the same way.

CLI: `controls.py show`, `controls.py set KEY VALUE` (VALUE as YAML: true, 6, [a, b]), `controls.py log`.
"""
import json
import re
import shutil
import subprocess
import sys
import fcntl
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONF = ROOT / "config"
OUT = ROOT / "out" / "control"
LOG = OUT / "changes.jsonl"
FILES = {"factory": CONF / "factory.yaml", "pools": CONF / "typeset-pools.yaml", "pictures": CONF / "picture-sets.yaml"}
import os as _os
SCRATCH = Path(_os.environ["CONTROL_SCRATCH_DIR"]) if _os.environ.get("CONTROL_SCRATCH_DIR") else None   # tests: copies of the files, no systemctl
if SCRATCH:
    for _k, _f in list(FILES.items()):
        if not (SCRATCH / _f.name).exists(): shutil.copy2(_f, SCRATCH / _f.name)
        FILES[_k] = SCRATCH / _f.name
    OUT = SCRATCH / "control"; LOG = OUT / "changes.jsonl"


def word_niches() -> list[str]:
    return sorted(p.stem for p in (ROOT / "seeds" / "typeset").glob("*.txt"))


def picture_set_names() -> list[str]:
    return [s["name"] for s in (yaml.safe_load(FILES["pictures"].read_text()) or {}).get("sets", [])]


# key: (file, path, type, extra). Types: bool, int (min, max), share (0..1), niches (a list of word-file niches), counts ({niche: int}),
# sets (a list of picture set names), only ({niche, cycle} or null).
CONTROLS = {
    "typeset":            ("factory", ["nightly", "typeset"], "bool", {"default": True}),
    "typeset_per_night":  ("factory", ["nightly", "typeset_per_night"], "int", {"min": 0, "max": 24, "default": 6}),
    "typeset_per_niche":  ("factory", ["nightly", "typeset_per_niche"], "counts", {"min": 0, "max": 24, "default": {}}),
    "typeset_niches_off": ("factory", ["nightly", "typeset_niches_off"], "niches", {"default": []}),
    "typeset_only":       ("factory", ["nightly", "typeset_only"], "only", {"default": None}),
    "streetwear_share":   ("pools", ["look", "streetwear_share"], "share", {"default": 0.67}),
    "western_share":      ("pools", ["look", "niche_share", "western"], "share", {"default": 0}),
    "other_layouts_share": ("pools", ["look", "other_layouts_share"], "share", {"default": 0.34}),
    "picture_sets":       ("factory", ["nightly", "picture_sets"], "bool", {"default": False}),
    "per_set_per_night":  ("pictures", ["per_set_per_night"], "int", {"min": 0, "max": 20, "default": 6}),
    "sets_off":           ("pictures", ["sets_off"], "sets", {"default": []}),
    "picture_line":       ("factory", ["nightly", "picture_line"], "bool", {"default": False}),
    "vision":             ("factory", ["nightly", "vision"], "bool", {"default": True}),
    "auto_draft":         ("factory", ["nightly", "auto_draft"], "bool", {"default": False}),
    "max_new_drafts_per_night": ("factory", ["nightly", "max_new_drafts_per_night"], "int", {"min": 0, "max": 50, "default": 5}),
    "scout":              ("factory", ["scout", "enabled"], "bool", {"default": False}),
}


def now() -> str: return datetime.now().isoformat(timespec="seconds")


def rel(p: Path) -> str:
    try: return str(p.relative_to(ROOT))
    except ValueError: return str(p)


@contextmanager
def _lock():
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try: yield
        finally: fcntl.flock(f, fcntl.LOCK_UN)


def _dig(d, path):
    for k in path:
        if not isinstance(d, dict) or k not in d: return None, False
        d = d[k]
    return d, True


def value(key: str):
    fid, path, _, extra = CONTROLS[key]
    v, ok = _dig(yaml.safe_load(FILES[fid].read_text()) or {}, path)
    return v if ok else extra["default"]


def check(key: str, v):
    """The value as it will be written, or ValueError with a plain reason."""
    if key not in CONTROLS: raise ValueError("no such switch")
    _, _, t, ex = CONTROLS[key]
    if t == "bool":
        if not isinstance(v, bool): raise ValueError("on or off")
        return v
    if t == "int":
        if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v: raise ValueError("a whole number")
        if not ex["min"] <= int(v) <= ex["max"]: raise ValueError(f"{ex['min']} to {ex['max']}")
        return int(v)
    if t == "share":
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1: raise ValueError("0 to 1")
        return round(float(v), 2)
    if t in ("niches", "sets"):
        allowed = word_niches() if t == "niches" else picture_set_names()
        if not isinstance(v, list) or any(x not in allowed for x in v): raise ValueError("unknown name in the list")
        return sorted(set(v), key=allowed.index)
    if t == "counts":
        if not isinstance(v, dict): raise ValueError("niche: number pairs")
        out = {}
        for n, c in v.items():
            if n not in word_niches(): raise ValueError(f"no word file for {n}")
            if c is None: continue
            if isinstance(c, bool) or not isinstance(c, int) or not ex["min"] <= c <= ex["max"]: raise ValueError(f"{n}: {ex['min']} to {ex['max']}")
            out[n] = c
        return out
    if t == "only":
        if v is None: return None
        if not isinstance(v, dict) or v.get("niche") not in word_niches() or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v.get("cycle", ""))):
            raise ValueError("a niche with a word file and the cycle's date")
        return {"niche": v["niche"], "cycle": str(v["cycle"])}
    raise ValueError("unknown type")


def _flow(v) -> str:
    """One-line YAML for a value (flow style), so the line edit stays one line."""
    if v is None: return "null"
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (int, float)): return str(v)
    if isinstance(v, list): return "[" + ", ".join(_flow(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ", ".join(f"{k}: {_flow(x)}" for k, x in v.items()) + "}"
    s = str(v)
    plain = re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.\-]*", s) and yaml.safe_load(s) == s     # a date or a number would not read back as text
    return s if plain else json.dumps(s)


KEY_RE = re.compile(r"^(?P<ind>\s*)(?P<key>[A-Za-z0-9_\-]+):(?P<rest>.*)$")


def _split_comment(rest: str) -> tuple[str, str]:
    """' 6     # note' -> (' 6', '     # note'); a # inside quotes or brackets is not a comment start."""
    q = None; depth = 0
    for i, ch in enumerate(rest):
        if q:
            if ch == q: q = None
        elif ch in "\"'": q = ch
        elif ch in "[{": depth += 1
        elif ch in "]}": depth -= 1
        elif ch == "#" and depth == 0 and (i == 0 or rest[i - 1] in " \t"):
            j = i
            while j > 0 and rest[j - 1] in " \t": j -= 1
            return rest[:j], rest[j:]
    return rest.rstrip(), ""


def set_in_text(text: str, path: list[str], v) -> str:
    """Replace (or add) the scalar/flow value at `path` in a YAML text, keeping comments and every other line as it was."""
    lines = text.split("\n"); stack = []          # (indent, key)
    parent_line = {(): -1}
    for i, ln in enumerate(lines):
        if not ln.strip() or ln.lstrip().startswith("#") or ln.lstrip().startswith("- "): continue
        m = KEY_RE.match(ln)
        if not m: continue
        ind = len(m["ind"].expandtabs())
        while stack and stack[-1][0] >= ind: stack.pop()
        here = tuple(k for _, k in stack) + (m["key"],)
        stack.append((ind, m["key"]))
        parent_line.setdefault(here, i)
        if list(here) == path:
            val, com = _split_comment(m["rest"])
            if not val.strip() and i + 1 < len(lines) and lines[i + 1].strip() and len(lines[i + 1]) - len(lines[i + 1].lstrip()) > ind:
                raise ValueError(f"{'.'.join(path)} is written as a block; edit the file by hand")
            new = f"{m['ind']}{m['key']}: {_flow(v)}"
            if com:                                        # keep the comment in its column when the value fits
                col = len(f"{m['ind']}{m['key']}:{val}") + (len(com) - len(com.lstrip(" \t")))
                new += " " * max(1, col - len(new)) + com.lstrip(" \t")
            lines[i] = new
            return "\n".join(lines)
    # not found: add under the nearest parent that exists
    for depth in range(len(path) - 1, -1, -1):
        par = tuple(path[:depth])
        if par in parent_line:
            at = parent_line[par]
            ind = 0 if at < 0 else len(lines[at]) - len(lines[at].lstrip()) + 2
            block = []
            for j, k in enumerate(path[depth:]):
                last = j == len(path) - depth - 1
                block.append(" " * (ind + 2 * j) + f"{k}:" + (f" {_flow(v)}" if last else ""))
            if at < 0:                                             # a new top-level key: before the first one, after the header notes
                first = next((j for j, s in enumerate(lines) if s and not s[0].isspace() and not s.startswith("#")), len(lines))
                lines[first:first] = block
            else:
                ins = at + 1; j = at + 1                          # after the parent's last child line
                while j < len(lines):
                    s = lines[j]
                    if s.strip() and not s.lstrip().startswith("#"):
                        if len(s) - len(s.lstrip()) < ind: break
                        ins = j + 1
                    j += 1
                lines[ins:ins] = block
            return "\n".join(lines)
    raise ValueError("no place for it in the file")


def _log(rec: dict):
    OUT.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f: f.write(json.dumps({"ts": now(), "factory": "elanel-etsy", **rec}) + "\n")


def set_value(key: str, v, by: str = "hov") -> dict:
    v = check(key, v)
    fid, path, _, _ = CONTROLS[key]; f = FILES[fid]
    with _lock():
        old = value(key)
        if old == v: return {"key": key, "value": v, "changed": False}
        text = f.read_text()
        bak = OUT / "backups" / f"{f.name}.{datetime.now():%Y%m%d-%H%M%S-%f}"; bak.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, bak)
        new = set_in_text(text, path, v)
        got, ok = _dig(yaml.safe_load(new) or {}, path)
        if not ok or got != v: raise ValueError(f"the file would not read back as {_flow(v)}; nothing written")
        others = yaml.safe_load(text) or {}; after = yaml.safe_load(new) or {}
        _strip(others, path); _strip(after, path)
        if others != after: raise ValueError("the edit would change another setting; nothing written")
        tmp = f.with_name(f".{f.name}.tmp"); tmp.write_text(new); tmp.replace(f)
        _log({"key": key, "file": rel(f), "old": old, "new": v, "by": by, "backup": rel(bak)})
        _prune_backups()
    return {"key": key, "value": v, "old": old, "changed": True}


def _strip(d, path):
    for k in path[:-1]:
        if not isinstance(d, dict) or k not in d: return
        d = d[k]
    if isinstance(d, dict): d.pop(path[-1], None)
    # drop a parent the edit created empty
    return d


def _prune_backups(keep: int = 60):
    bs = sorted((OUT / "backups").glob("*"), key=lambda p: p.stat().st_mtime)
    for p in bs[:-keep]: p.unlink(missing_ok=True)


# ------------------------------------------------------------------ the timer
def _sc(*a) -> str:
    r = subprocess.run(["systemctl", "--user", *a], capture_output=True, text=True, timeout=20)
    return (r.stdout or r.stderr).strip()


def timer_state() -> dict:
    return {"enabled": _sc("is-enabled", "foreman.timer") == "enabled", "active": _sc("is-active", "foreman.timer") == "active",
            "next": _sc("show", "foreman.timer", "--property=NextElapseUSecRealtime", "--value"),
            "last": _sc("show", "foreman.timer", "--property=LastTriggerUSec", "--value")}


def timer(on: bool, by: str = "hov") -> dict:
    """Turn the nightly timer on or off. On: Persistent=true may start a cycle at once when a night was missed while it was off."""
    if not isinstance(on, bool): raise ValueError("on or off")
    if SCRATCH: raise ValueError("scratch copy: the timer is not touched")
    with _lock():
        old = timer_state()
        out = _sc("enable" if on else "disable", "--now", "foreman.timer")
        new = timer_state()
        _log({"key": "timer", "old": old["enabled"] and old["active"], "new": new["enabled"] and new["active"], "by": by, "systemctl": out[:300]})
    if (new["enabled"] and new["active"]) != on: raise ValueError(f"systemctl did not change it: {out[:200]}")
    return new


def changes(n: int = 30) -> list[dict]:
    if not LOG.exists(): return []
    return [json.loads(l) for l in LOG.read_text().splitlines()[-n:] if l.strip()][::-1]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd == "show":
        for k in CONTROLS: print(f"{k:28} {_flow(value(k))}")
        print(f"{'timer':28} {timer_state()}")
    elif cmd == "set" and len(sys.argv) == 4:
        print(set_value(sys.argv[2], yaml.safe_load(sys.argv[3]), by="cli"))
    elif cmd == "log":
        for c in changes(): print(c)
    else:
        print(__doc__)
