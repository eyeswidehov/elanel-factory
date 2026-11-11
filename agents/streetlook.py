#!/usr/bin/env python3
"""
streetlook-rev1-2026-11-11.py
Elanel Agent Factory — the look is separate from the niche (Hov 2026-11-11: "my style is streetwear, so even if the niche is valentines day,
i still kind of want a streetwear look to it"; "why are we not using all of the layouts").

A niche gives the words and the subjects; a layout gives the look. Two bridges, both by code, no text model:
  theme_pools(niche)      a theme niche's word file (christmas, western, valentines...) as POOLS, so the streetwear layouts
                          (statement, overlap, gothic, wordmark...) can set its words. Lanes are the niche's themes.
  parts_specs(...)        a pools niche's statements (streetwear) as top / part1 / part2 / bottom designs, so the layouts written for
                          the theme niches (poster_brush, echo, varsity, bubble, crest...) can set streetwear words.
How much of a batch takes the other look is config/typeset-pools.yaml `look:`.
Every word comes verbatim from Hov's word files and phrase lists; code only splits it into rows.
"""
import re

import typeset as T

DEFAULTS = {"streetwear_share": 0.67, "other_layouts_share": 0.34, "skip_layouts": ["neon"],
            "icons": ["lightning bolt", "flame", "four point star", "barbed wire", "pair of dice", "crown", "rose", "chain link", "eye", "globe", "smiley face", "skull"]}
norm = lambda s: " ".join(re.sub(r"[^a-z0-9 ]+", " ", s.lower()).split())


def config() -> dict:
    return {**DEFAULTS, **(T.pools_config("look") or {})}


def share_for(niche: str) -> float:
    """How much of a theme niche's batch is set in the streetwear layouts: `look.niche_share[niche]` when given, else `streetwear_share`.
    Hov 2026-11-11: "why are we still mixing western with streetwear?" -> western: 0."""
    c = config(); per = c.get("niche_share") or {}
    return float(per[niche] if niche in per else c.get("streetwear_share") or 0)


def theme_pools(niche: str) -> dict:
    """{kind: {lane: [...]}} in the shape typeset.pools() returns, built from a theme niche's words."""
    support, mains = T.wordfile(niche); heroes = T.heroes(niche); icons = T.iconlists(niche)
    try: bank = T.phrases(niche)
    except FileNotFoundError: bank = []
    lines = [f"{a} {b}" for a, b in mains] + bank
    statements, short, seen = [], [], set()
    for l in lines:
        n = norm(l)
        if not n or n in seen: continue
        seen.add(n)
        rows = T.split_rows(l)
        if rows: statements.append(("", rows))
        bare = l.strip().rstrip(".!")
        if len(bare.split()) <= 2 and len(bare) <= 13: short.append(bare)
    lanes = [t for t, v in support.items() if len(v) >= 2] or ["general"]
    every = [x for v in support.values() for x in v]
    out = {k: {} for k in T.POOL_KINDS}
    for lane in lanes:
        small = support.get(lane) or every or [""]
        out["statement"][lane] = list(statements)
        out["subline"][lane] = list(small); out["tagline"][lane] = list(small)
        out["micro"][lane] = [" • ".join(dict.fromkeys(small[(i + j) % len(small)] for j in range(3))) for i in range(len(small))]
        out["title"][lane] = list(short); out["wordmark"][lane] = list(short)
        out["subject"][lane] = heroes.get(lane) or icons.get(lane) or [x for v in (heroes or icons).values() for x in v]
    return out


def two_parts(rows, one_word=None):
    """Statement rows as (part1, part2) within typeset's limits (12 and 16 characters), the cut that balances them best.
    one_word=(lo, hi): part1 must be the first word alone, lo..hi letters (the echo layout). None when it can't be set."""
    words = " ".join(r.rstrip(".") for r in rows).split()
    if len(words) < 2: return None
    if one_word:
        a, b = words[0], " ".join(words[1:])
        return (a, b) if one_word[0] <= len(re.sub(r"[^A-Za-z]", "", a)) <= one_word[1] and len(b) <= 16 else None
    best = None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        if len(a) > 12 or len(b) > 16: continue
        if best is None or abs(len(a) - len(b)) < best[0]: best = (abs(len(a) - len(b)), a, b)
    return (best[1], best[2]) if best else None


ONE_WORD = {"echo": (4, 8), "neon": (3, 8)}                               # layouts whose part1 is one word (their `brief` says so)


def parts_layouts(niche: str) -> list:
    """The top/part1/part2/bottom layouts a pools niche may borrow: flat ones with icons, in rotation, allowed in this niche."""
    skip = set(config().get("skip_layouts") or [])
    return [t for t, l in T.LAYOUTS.items() if l.get("words") == "parts" and l.get("pictures") == "icons" and not l.get("on_request")
            and t not in skip and (not l.get("niches") or niche in l["niches"])]


def parts_specs(niche, P, count, rnd, made, used, palettes, log):
    """`count` designs for the parts layouts from a pools niche's statements. `made` {layout: {main}} and `used` {main} as in brief_pools."""
    tnames = parts_layouts(niche); lanes = sorted(P["statement"]); icons = config()["icons"]; out = []; decks = {}
    if not tnames or not lanes: return out
    def deal(kind, lane, fallback=("",)):
        k = (kind, lane); src = P[kind].get(lane) or list(fallback)
        if not decks.get(k): decks[k] = rnd.sample(src, len(src))
        return decks[k].pop()
    tnames.sort(key=lambda t: (len(made.get(t, ())), rnd.random()))        # the layout used least so far goes first, so nights differ
    pal_cycle = []
    for i in range(count):
        t = tnames[i % len(tnames)]; lane = lanes[i % len(lanes)]          # lanes alternate design by design
        free = []
        for ow, rows in P["statement"].get(lane, []):
            if ow: continue                                                # a scrawled word has no slot in these layouts
            pp = two_parts(rows, ONE_WORD.get(t))
            if pp and norm(" ".join(pp)) not in made.get(t, set()) | used: free.append(pp)
        if not free: log(f"    {t}: no {lane} statement left that this layout can set"); continue
        p1, p2 = rnd.choice(free); main = f"{p1} {p2}"; used.add(norm(main))
        if not pal_cycle: pal_cycle = rnd.sample(palettes, len(palettes))
        pal = pal_cycle.pop(); top = deal("subline", lane); bottom = deal("tagline", lane, P["subline"].get(lane) or ("",))
        if norm(bottom) == norm(top): bottom = deal("tagline", lane, P["subline"].get(lane) or ("",))
        mine = (icons.get(lane) or icons.get("default") or DEFAULTS["icons"]) if isinstance(icons, dict) else icons   # per lane: no skulls on faith words
        pics = rnd.sample(mine, min(7, len(mine)))
        pics += [pics[i % len(pics)] for i in range(7 - len(pics))]
        d = {"template": t, "palette": pal, "factory": "elanel-etsy", "niche": niche, "theme": lane, "top": top, "part1": p1, "part2": p2, "bottom": bottom,
             "main": main, "hero_icon": pics[0], "side_icon": pics[1], "small_icons": pics[2:7], "look": "niche layout, streetwear words",
             **({"colors": T.PALETTES[pal], "colorway": T.GENERATED_LABELS[pal]} if pal in T.GENERATED_LABELS else {})}
        out.append(d); log(f"       {t:13} {pal:22} {main!r}  [{lane}]  top={top!r}")
    return out
