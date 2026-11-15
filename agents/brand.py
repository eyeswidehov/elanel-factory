#!/usr/bin/env python3
"""
brand-rev1-2026-11-15.py
Elanel Agent Factory: the brand boundary between EwDsgnCo and ewhaus. Created 2026-11-15 PST (Hov: "Yes, build it").
Hov 2026-11-13: "We definitely need to create a hard boundary between ewdsgnco and ewhaus".

Plain functions with no model, no server and no Etsy call, so HERALD, SCRIBE, OUTLETS, SOCIAL, HARDGOODS and the tests ask the same question
the same way. The rules live in config/brands.yaml.

  - A record's brand is decided once, where it is born, and carried through (like `digital`). No `brand` field = the default (EwDsgnCo).
  - Two records of the same design that name different brands are a conflict: the design is held, never guessed.
  - A brand that doesn't sell files is never listed as files (ewhaus artwork is never sold as files).
  - HERALD lists only the brand whose Etsy shop is HERALD's (EwDsgnCo); any other brand is held there.
  - Names that a brand bans on its artwork (neither name on a digital design; EwDsgnCo never on ewhaus) hold the design. The words are taken
    from what the design says (its lines and text) and what was read back from it (VISION's read, LENS's OCR).

  brand.py check                 every design on record: brand, and anything the boundary would hold
"""
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "brands.yaml"
QUEUE = ROOT / "queue"


class BrandError(ValueError):
    """An unknown brand, or two records of one design that disagree."""


@lru_cache(maxsize=1)
def rules() -> dict:
    R = yaml.safe_load(CONFIG.read_text())
    if R.get("default") not in R.get("brands", {}) or R.get("herald_shop") not in {b.get("etsy_shop") for b in R["brands"].values()}:
        raise BrandError(f"{CONFIG}: default and herald_shop must name a brand and its shop")
    return R


def of(*records) -> str:
    """The brand of a design, from any of its records (concept, design, card, listing). Missing = default; disagreement raises."""
    R = rules(); seen = {r["brand"] for r in records if r and r.get("brand") is not None}
    for b in seen:
        if b not in R["brands"]:
            raise BrandError(f"unknown brand {b!r} (config/brands.yaml knows {', '.join(R['brands'])})")
    if len(seen) > 1:
        raise BrandError("records disagree on the brand: " + " vs ".join(sorted(seen)))
    return seen.pop() if seen else R["default"]


def info(brand: str) -> dict:
    return rules()["brands"][brand]


def _flat(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def design_words(card: dict | None) -> list[str]:
    """What the design says and what was read back from it. Only text fields: never paths, prompts or notes."""
    c = card or {}; out = []
    for k in ("text", "lines"):
        x = c.get(k)
        out += [x] if isinstance(x, str) else [s for s in (x or []) if isinstance(s, str)]
    read = (c.get("vision") or {}).get("read")
    out += [read] if isinstance(read, str) else [s for s in (read or []) if isinstance(s, str)]
    out += [s for s in ((c.get("lens") or {}).get("ocr") or []) if isinstance(s, str)]
    return out


def names_on(card: dict | None, brand: str) -> list[str]:
    """The banned brand names that appear on this design (spaces, case and punctuation ignored)."""
    words = _flat(" ".join(design_words(card)))
    return [n for n in info(brand).get("banned_names_on_design") or [] if _flat(n) in words]


def held(*records, card: dict | None = None, as_files: bool | None = None, for_herald: bool = False) -> str:
    """Why the boundary holds this design from selling, or "". as_files: it would be sold as files (the listing's `digital`)."""
    try:
        b = of(*records, card)
    except BrandError as e:
        return f"brand: {e}"
    B = info(b)
    if as_files and not B.get("sells_files"):
        return f"brand: {B['label']} artwork is never sold as files"
    if for_herald and B.get("etsy_shop") != rules()["herald_shop"]:
        return f"brand: {B['label']} has no listings in the {info(rules()['default'])['label']} shop" + ("" if B.get("etsy_shop") else " (it has no Etsy shop yet)")
    found = names_on(card, b)
    if found:
        return f"brand: the name {', '.join(found)} is on the design ({B['label']} never carries it)"
    return ""


def cmd_check():
    p03 = QUEUE / "03-designs.json"
    designs = json.loads(p03.read_text()).get("designs", []) if p03.exists() else []
    counts = {}; holds = 0
    for d in designs:
        for v in d.get("variants", []):
            why = held(d, card=v)
            try:
                b = of(d, v)
            except BrandError:
                b = "conflict"
            counts[b] = counts.get(b, 0) + 1
            if why:
                holds += 1; print(f"  {v.get('variant_id')}\n    {why}")
    print("designs by brand: " + (", ".join(f"{k} {n}" for k, n in sorted(counts.items())) or "none") + f"; {holds} held by the boundary")


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        cmd_check()
    else:
        sys.exit(__doc__)
