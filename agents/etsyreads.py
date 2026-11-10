#!/usr/bin/env python3
"""
etsyreads-rev1-2026-11-09.py
Elanel Agent Factory — one switch for reading data from Etsy beyond what a listing needs (pipeline audit Medium 11).
Created: 2026-11-09 23:05 PST.

Etsy's API terms (last updated 2026-11-05, read in the browser 2026-11-09) bar requesting content for analytics or automated analysis
unless Etsy authorizes it in writing; Hov emailed developer@etsy.com and SCOUT is held until the answer (config scout.enabled).
Two other kinds of read had no switch, only a line in CLAUDE.md. They read config/factory.yaml `etsy_reads:` at the moment they run:
  competitor_search   other sellers' listings through GET /listings/active (tools/color_probe.py, tools/phrase_miner.py): the same
                      kind of read as SCOUT, so it starts OFF, the same as SCOUT.
  own_shop_stats      views and favorites of the shop's own listings (herald.py stats, every Sunday in the cycle; tools/leadtest.py read).
                      Whether this counts as analytics under the terms is part of Hov's question to Etsy; it stays ON as it was until Hov says.
A missing key counts as off.
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def allowed(kind: str) -> bool:
    try:
        cfg = yaml.safe_load((ROOT / "config" / "factory.yaml").read_text()) or {}
    except (OSError, yaml.YAMLError):
        return False
    return bool((cfg.get("etsy_reads") or {}).get(kind, False))


def require(kind: str, who: str):
    """Stop the program (before it loads any key) when this kind of Etsy read is switched off."""
    if not allowed(kind):
        sys.exit(f"{who}: held. config/factory.yaml etsy_reads.{kind} is off (Etsy's API terms; see agents/etsyreads.py). Nothing was read.")
