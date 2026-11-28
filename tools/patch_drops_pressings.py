#!/usr/bin/env python3
"""
patch_drops_pressings-rev1-2026-11-27.py  (2026-11-27 21:10 PST)
Hov: "i want the tool to tell me when a print needs more than one pressing or more than one transfer. this is not a negative issue, it
would just be nice to know for the sake of the production". DROPS rev5: `production(print)` counts pressings (config press_in) and
transfers (config film_width_in) for one print; shown on BENCH /drops beside the print spec and in `drops.py show` / `spec`. Information
only: nothing is held or refused. Anchor-checked, idempotent, backups in out/patches/pressings-<stamp>/, py_compile, restore on failure.
"""
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"pressings-{datetime.now():%Y-%m-%d-%H%M}"

EDITS = {
"agents/drops.py": ("def production(", [
    ('drops-rev4-2026-11-27.py\n',
     'drops-rev5-2026-11-27.py\nrev5 2026-11-27 PST: `production(print)`: how many pressings and transfers a print takes (Hov: "it would just be nice to know for the\n'
     '  sake of the production"). Information only, never a hold. Sizes come from config press_in and film_width_in.\n'),
    ('import json\nimport re\n', 'import json\nimport math\nimport re\n'),
    ('def set_spec(drop_id: str, piece_id: str, prints: list,',
     'def production(pr: dict, C: dict | None = None) -> dict:\n'
     '    """rev5: the pressings and transfers one print takes at the least (no overlap counted). Information only: nothing is held.\n'
     '    A pressing covers press_in (either way round); a transfer is film_width_in wide and any length."""\n'
     '    C = cfg() if C is None else C; w, h = float(pr["w_in"]), float(pr["h_in"]); P, F = C.get("press_in"), C.get("film_width_in")\n'
     '    hits = min(math.ceil(w / P[0]) * math.ceil(h / P[1]), math.ceil(w / P[1]) * math.ceil(h / P[0])) if P else 1\n'
     '    films = math.ceil(min(w, h) / F) if F else 1\n'
     '    parts = ([f"at least {hits} pressings"] if hits > 1 else []) + ([f"{films} transfers"] if films > 1 else [])\n'
     '    return {"pressings": hits, "transfers": films, "note": ", ".join(parts)}\n\n\n'
     'def _pnote(pr: dict) -> str:\n'
     '    n = production(pr)["note"]\n'
     '    return f" ({n})" if n else ""\n\n\n'
     'def set_spec(drop_id: str, piece_id: str, prints: list,'),
    ('''sp = ", ".join(f"{x['location']} {x['w_in']:g}x{x['h_in']:g}" for x in''',
     '''sp = ", ".join(f"{x['location']} {x['w_in']:g}x{x['h_in']:g}{_pnote(x)}" for x in'''),
    ('''", ".join(f"{q['location']} {q['w_in']:g}x{q['h_in']:g} in" for q in p["spec"]["prints"])''',
     '''", ".join(f"{q['location']} {q['w_in']:g}x{q['h_in']:g} in{_pnote(q)}" for q in p["spec"]["prints"])'''),
]),
"bench/app.py": ('"production": [D.production(', [
    ('"hold": D.piece_hold(p), "gaps": D.spec_gaps(p),',
     '"hold": D.piece_hold(p), "gaps": D.spec_gaps(p),\n'
     '             "production": [D.production(pr) for pr in (p.get("spec") or {}).get("prints") or []],'),
]),
"bench/drops.html": ("p.production", [
    ("p.spec.prints.map(x => `${esc(LOC[x.location] || x.location)} ${x.w_in}×${x.h_in} in`).join(' · ')",
     "p.spec.prints.map((x, k) => `${esc(LOC[x.location] || x.location)} ${x.w_in}×${x.h_in} in${p.production && p.production[k] && p.production[k].note ? ' (' + esc(p.production[k].note) + ')' : ''}`).join(' · ')"),
]),
"tests/test_drops.py": ("drops.production(", [
    ('print("ALL PASS" if not fails else',
     '# ---- rev5: pressings and transfers (information only)\n'
     'PC = {"press_in": [15.5, 23.5], "film_width_in": 22}\n'
     'pp = lambda w, h: drops.production({"w_in": w, "h_in": h}, PC)\n'
     'check("a print inside the press is one pressing, one transfer, no note", pp(12, 14) == {"pressings": 1, "transfers": 1, "note": ""})\n'
     'check("the press turned sideways still counts as one", pp(23.5, 15.5)["pressings"] == 1)\n'
     'check("a print over the press says how many pressings", pp(16, 20)["pressings"] == 2 and pp(16, 20)["note"] == "at least 2 pressings")\n'
     'check("a long print on the film is still one transfer", pp(22, 40)["transfers"] == 1 and pp(22, 40)["pressings"] == 3)\n'
     'check("a print wider than the film both ways needs more transfers", pp(30, 30)["transfers"] == 2 and "2 transfers" in pp(30, 30)["note"])\n'
     'check("no press or film in config means no note", drops.production({"w_in": 30, "h_in": 30}, {})["note"] == "")\n'
     'print("ALL PASS" if not fails else'),
]),
}


def main() -> int:
    plan = {}
    for rel, (marker, edits) in EDITS.items():
        s = (ROOT / rel).read_text()
        if marker in s:
            print(f"{rel}: already patched"); continue
        for old, new in edits:
            if s.count(old) != 1:
                print(f"{rel}: anchor found {s.count(old)} times, nothing changed anywhere: {old[:70]!r}"); return 1
            s = s.replace(old, new)
        plan[rel] = s
    if not plan:
        return 0
    BK.mkdir(parents=True, exist_ok=True)
    for rel in plan:
        shutil.copy2(ROOT / rel, BK / rel.replace("/", "__"))
    try:
        for rel, s in plan.items():
            (ROOT / rel).write_text(s)
            if rel.endswith(".py"):
                py_compile.compile(str(ROOT / rel), doraise=True)
            print(f"{rel}: patched")
    except Exception as e:
        for rel in plan:
            shutil.copy2(BK / rel.replace("/", "__"), ROOT / rel)
        print(f"FAILED, every file restored: {e}"); return 1
    print(f"backups: {BK.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
