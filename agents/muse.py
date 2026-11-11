#!/usr/bin/env python3
"""
muse-rev1-2026-11-10.py
Elanel Agent Factory — MUSE, the idea finder (research agent 3 of 3)
Created: 2026-11-10 PST (Hov: "build out the 3 agents"; Valentine's Day pilot). Design: out/research-agents-design-rev1-2026-11-09.md sections 3-4.

Reads COMPASS's brief and ALMANAC's library and proposes ideas in the shapes the factory already reads, one proposal per idea, in
queue/08-proposals.json (through queuefile.update_json). Nothing reaches a word file until Hov approves it.
  kind      goes to (once approved)                                   checked in code
  theme     the [support/icons/hero: theme] section names             1-3 words
  main      seeds/typeset/<niche>.txt [main] "part1 / part2"          part1 <= 12, part2 <= 16 characters (TYPESET LIMITS)
  support   [support: theme]                                          <= 26 characters
  icon      [icons: theme]                                            1-5 words
  hero      [hero: theme]                                             <= 8 words
  phrase    seeds/phrases/<niche>-phrases.txt, below "# --- mined"    <= 48 characters, no commas or periods
  tag       a buyer-tag list for config/tag-phrases.yaml (Hov adds)   <= 20 characters
Every line passes WARDEN's blocklist (brands, bands, teams) and is dropped if any word file, phrase list or earlier proposal already has it.
Hard rule 8: names used as such and full lyric or quote lines stay out; the model is told so, WARDEN catches the listed names.

  propose --niche N [--themes "a; b"] [--dry-run]   ideas from the brief + library (text model); --themes = Hov names the themes
  sheet   --niche N                    review sheet, best first: out/research/<niche>-review-<date>.md
  decide  --approve ID,... | --approve-above SCORE  [--reject ID,...] [--why "..."]
  write   --niche N [--replace] [--dry-run]   approved ideas -> the word file and phrase list (a new niche), a draft beside them (an existing one), or over them with --replace (backed up first)
"""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import research_common as R
from queuefile import update_json

ROOT = R.ROOT
LIM = {"part1": 12, "part2": 16, "support": 26, "phrase": 48, "tag": 20, "icon_words": 5, "hero_words": 8, "theme_words": 3}

SYSTEM = """You are MUSE, the idea finder for a small Etsy shop that sells digital typography shirt designs. You write the words and picture
subjects a layout tool sets in real fonts: a main phrase in two parts, two small lines, small icons and one large hero illustration.
Follow the brief, which comes from the owner's own verdicts. Use the research findings for real traditions, symbols, sayings and decade
looks, and cite the ids you drew on. Rules: short, wearable, specific; humor and attitude beat plain labels; no names of real people,
characters, brands, teams, songs or films; no full song lyric or famous quote lines; no lines that need context to make sense.
Answer with JSON only."""


def pid(niche, kind, theme, text):
    return "m" + hashlib.sha1(f"{niche}|{kind}|{theme}|{text.lower()}".encode()).hexdigest()[:10]


def known_lines() -> set[str]:
    out = set()
    for f in list((ROOT / "seeds" / "typeset").glob("*.txt")) + list((ROOT / "seeds" / "phrases").glob("*.txt")):
        for l in f.read_text().splitlines():
            l = l.strip()
            if l and not l.startswith(("#", "[")): out.add(R.norm(l.replace(" / ", " ")))
    return out


def blocklist():
    from warden import BLOCKLIST, check_text, load_blocklist
    return check_text, load_blocklist(BLOCKLIST)


def check(kind: str, text: str, part1: str = "", part2: str = "") -> list[str]:
    w = len(text.split()); bad = []
    if kind == "main":
        if not part1 or not part2: bad.append("main phrase needs two parts")
        if len(part1) > LIM["part1"]: bad.append(f"part1 {len(part1)} > {LIM['part1']}")
        if len(part2) > LIM["part2"]: bad.append(f"part2 {len(part2)} > {LIM['part2']}")
    elif kind == "support" and len(text) > LIM["support"]: bad.append(f"{len(text)} > {LIM['support']} characters")
    elif kind == "phrase":
        if len(text) > LIM["phrase"]: bad.append(f"{len(text)} > {LIM['phrase']} characters")
        if re.search(r"[,.]", text): bad.append("commas or periods")
    elif kind == "tag" and len(text) > LIM["tag"]: bad.append(f"{len(text)} > {LIM['tag']} characters")
    elif kind == "icon" and not 1 <= w <= LIM["icon_words"]: bad.append(f"{w} words")
    elif kind == "hero" and not 1 <= w <= LIM["hero_words"]: bad.append(f"{w} words")
    elif kind == "theme" and not 1 <= w <= LIM["theme_words"]: bad.append(f"{w} words")
    return bad


def library_digest(lib: list[dict], n: int = 60) -> list[dict]:
    lib = sorted(lib, key=lambda f: (f.get("kind") != "hov_note", -((f.get("signal") or {}).get("season_lift") or 0)))   # hand finds always in
    return [{"id": f["id"], "kind": f["kind"], "subject": f["subject"], "summary": f["summary"], "decades": f.get("decades", []),
             "season_lift": (f.get("signal") or {}).get("season_lift")} for f in lib[:n]]


def cmd_propose(a):
    bp, brief = R.latest_brief(a.niche)
    if not brief: raise SystemExit(f"no brief: run compass.py brief --niche {a.niche}")
    lib = R.read_library(a.niche)
    if not lib: raise SystemExit(f"no library: run almanac.py run --niche {a.niche}")
    themes = [str(t) for t in ((brief.get("tell_muse") or {}).get("themes") or [])][:6]
    given = [t.strip() for t in (getattr(a, "themes", None) or "").split(";") if t.strip()]          # Hov's own theme names win; no model theme step then
    print(f"MUSE {a.niche}: brief {bp.name}, {len(lib)} findings, themes {themes}")
    if a.dry_run: return
    ids = {f["id"] for f in lib}; seen = known_lines(); check_text, entries = blocklist()
    existing = json.loads(R.PROPOSALS.read_text())["proposals"] if R.PROPOSALS.exists() else []
    have = {p["id"] for p in existing}
    digest = library_digest(lib); new, dropped = [], defaultdict(int)
    other = {th for f in (ROOT / "seeds" / "typeset").glob("*.txt") if f.stem != a.niche
             for th in re.findall(r"^\[(?:support|icons|hero):\s*([^\]]+)\]", f.read_text(), re.M)}
    if given: themes = given
    try:                                                                      # the final theme list: the brief's, checked against the research
        if given: raise LookupError
        out = R.llm_json(SYSTEM, json.dumps({"brief_themes": themes, "other_niches_themes": sorted(other), "research": digest[:40],
                                             "task": "Return JSON {\"themes\": [\"...\"]}: 6 themes for this niche, 1-3 words each. At least 4 must be angles "
                                                     "of this niche alone (who wears it, the mood, the occasion: e.g. romance, friendship, humor, kids), at least "
                                                     "2 of them taken from the research (a sub-celebration, audience or custom with a high season_lift). At most 2 "
                                                     "may cross this niche with one of the other niches' themes, and never 2 with the same other niche. "
                                                     "Name each in this niche's own words."}, ensure_ascii=False))
        final = [str(t).strip() for t in out.get("themes", []) if 1 <= len(str(t).split()) <= 3][:6]
        if final: themes = final
    except LookupError:
        pass
    except RuntimeError as e:
        print(f"  theme check failed, keeping the brief's: {e}")
    print(f"  final themes: {themes}")
    from compass import taste
    voice = {k: v for k, v in taste()["voice"].items() if v}

    def add(kind, theme, text, findings, part1="", part2=""):
        text = re.sub(r"\s+", " ", str(text)).strip().strip('"')
        if not text: return
        why = check(kind, text, part1, part2)
        hits = [h.get("phrase") for h in check_text(text, entries)]
        if hits: why.append(f"WARDEN: {hits[:2]}")
        if kind != "tag":                                                      # spelling (agents/spellcheck.py); tags are buyer search words
            import spellcheck
            sb = spellcheck.check(text.replace(" / ", " "))
            if sb: why.append("spelling: " + ", ".join(f"{w}->{g}" for w, g in sb))
        if kind != "theme" and R.norm(text.replace(" / ", " ")) in seen: why.append("already in a word file or phrase list")
        i = pid(a.niche, kind, theme, text)
        if i in have: why.append("already proposed")
        if why:
            dropped[f"{kind} ({'WARDEN' if why[0].startswith('WARDEN') else 'spelling' if why[0].startswith('spelling') else 'duplicate' if 'already' in why[0] else 'limits'})"] += 1
            if why[0].startswith("spelling"): print(f"    dropped for spelling: {text!r} ({why[0]})")
            return
        have.add(i); seen.add(R.norm(text.replace(" / ", " ")))
        new.append({"id": i, "factory": R.FACTORY, "niche": a.niche, "kind": kind, "theme": theme, "text": text,
                    **({"part1": part1, "part2": part2} if kind == "main" else {}),
                    "findings": [f for f in (findings or []) if f in ids][:4], "status": "pending", "score": None,
                    "by": "muse", "brief": bp.name, "created": datetime.now().isoformat(timespec="seconds")})

    for th in themes:
        add("theme", th, th, [])
        kinds = set((getattr(a, "kinds", None) or "main,support,icon,hero,phrase,tag").split(","))   # --kinds: a top-up asks for these only
        task = (f"Theme: {th}. Return JSON {{\"main\": [{{\"part1\": \"...\", \"part2\": \"...\", \"findings\": [ids]}}] (6-8; part1 at most 12 "
                f"characters, part2 at most 16; together they read as one phrase), \"support\": [{{\"text\": \"...\", \"findings\": []}}] (8, at most "
                f"26 characters each: small lines that sit above and below the main phrase), \"icons\": [{{\"text\": \"...\", \"findings\": []}}] (12 small "
                f"objects, 1-5 words, drawable as one flat icon), \"hero\": [{{\"text\": \"...\", \"findings\": []}}] (5 full subjects for one large "
                f"illustration, up to 8 words, characters welcome), \"phrases\": [{{\"text\": \"...\", \"findings\": []}}] (5 wearable phrases, at most 48 "
                f"characters, no commas or periods)}}")
        if kinds != {"main", "support", "icon", "hero", "phrase", "tag"}:
            keys = {"main": "main", "support": "support", "icon": "icons", "hero": "hero", "phrase": "phrases"}   # the JSON keys the model answers in
            task += (f" ONLY these keys matter now: {sorted(keys[k] for k in kinds if k in keys)}; leave the other keys empty. Give 10 support lines, "
                     f"12 icons and 6 heroes when asked; a hero is at most 8 words.")
        try:
            out = R.llm_json(SYSTEM, json.dumps({"brief": {k: brief.get(k) for k in ("label", "wanted", "avoid", "tell_muse")}, "theme": th,
                                                 "research": digest, "hov_voice_samples": voice, "task": task}, ensure_ascii=False))
        except RuntimeError as e:
            print(f"  {th}: model failed: {e}"); continue
        for m in (out.get("main", []) if "main" in kinds else []):
            p1, p2 = str(m.get("part1", "")).strip(), str(m.get("part2", "")).strip()
            add("main", th, f"{p1} / {p2}", m.get("findings"), p1, p2)
        for k, kind in (("support", "support"), ("icons", "icon"), ("hero", "hero"), ("phrases", "phrase")):
            if kind not in kinds: continue
            for x in out.get(k, []): add(kind, th, x.get("text") if isinstance(x, dict) else x, x.get("findings") if isinstance(x, dict) else [])
        print(f"  {th}: {sum(1 for p in new if p['theme'] == th)} kept", flush=True)
    try:
        if "tag" not in set((getattr(a, "kinds", None) or "tag").split(",")): raise LookupError
        out = R.llm_json(SYSTEM, json.dumps({"brief": {k: brief.get(k) for k in ("label", "wanted", "tell_muse")}, "research": digest[:30],
                                             "task": "Return JSON {\"tags\": [\"...\"]}: 20 short search phrases a buyer types on Etsy for this niche's shirt "
                                                     "designs, at most 20 characters each, no brand or character names."}, ensure_ascii=False))
        for t in out.get("tags", []): add("tag", "", t, [])
    except LookupError:
        pass
    except RuntimeError as e:
        print(f"  tags: model failed: {e}")
    update_json(R.PROPOSALS, {"proposals": []}, lambda d: d.setdefault("proposals", []).extend(new))
    print(f"done: {len(new)} proposal(s) for {a.niche}, {sum(dropped.values())} dropped by the checks {dict(dropped)} -> {R.PROPOSALS}")


def cmd_sheet(a):
    ps = [p for p in json.loads(R.PROPOSALS.read_text())["proposals"] if p["niche"] == a.niche] if R.PROPOSALS.exists() else []
    lib = {f["id"]: f for f in R.read_library(a.niche)}
    bp, brief = R.latest_brief(a.niche)
    L = [f"# Ideas for {brief.get('label') or a.niche}: review sheet", "",
         f"Written {datetime.now():%Y-%m-%d %H:%M} PST by MUSE, scored by COMPASS. {len(ps)} ideas; pending {sum(p['status'] == 'pending' for p in ps)}, "
         f"approved {sum(p['status'] == 'approved' for p in ps)}, rejected {sum(p['status'] == 'rejected' for p in ps)}.", "",
         f"Evidence: {brief.get('evidence_note', '')}", "", "To decide, tell Claude the ids, or: `python3 agents/muse.py decide --approve id,id --reject id,id`.", ""]
    by_theme = defaultdict(list)
    for p in ps: by_theme[p.get("theme") or "buyer tags"].append(p)
    order = {"theme": 0, "main": 1, "support": 2, "hero": 3, "icon": 4, "phrase": 5, "tag": 6}
    for th, items in by_theme.items():
        L += [f"## {th}", "", "| id | kind | idea | score | why | source |", "|---|---|---|---|---|---|"]
        for p in sorted(items, key=lambda p: (order[p["kind"]], -(p.get("score") or 0))):
            src = "; ".join(sorted({lib[f]["title"] for f in p.get("findings", []) if f in lib}))
            mark = {"approved": " ✓", "rejected": " ✗"}.get(p["status"], "")
            L.append(f"| `{p['id']}`{mark} | {p['kind']} | {p['text']} | {p.get('score') if p.get('score') is not None else '-'} | "
                     f"{(p.get('score_why') or '').replace('|', '/')} | {src} |")
        L.append("")
    out = ROOT / "out" / "research" / f"{a.niche}-review-{datetime.now():%Y-%m-%d}.md"; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L)); print(f"sheet -> {out}")


def cmd_decide(a):
    yes = {x.strip() for x in (a.approve or "").split(",") if x.strip()}; no = {x.strip() for x in (a.reject or "").split(",") if x.strip()}
    n = {"approved": 0, "rejected": 0}
    def apply(d):
        for p in d.get("proposals", []):
            if a.niche and p["niche"] != a.niche: continue
            st = "approved" if p["id"] in yes or (a.approve_above is not None and (p.get("score") or -1) >= a.approve_above and p["status"] == "pending" and p["id"] not in no) \
                else "rejected" if p["id"] in no else None
            if st:
                p["status"] = st; p["decided_at"] = datetime.now().isoformat(timespec="seconds"); p["decided_by"] = "hov"
                if a.why: p["why"] = a.why
                n[st] += 1
    update_json(R.PROPOSALS, {"proposals": []}, apply)
    log = ROOT / "out" / "research" / "idea-decisions.jsonl"; log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as f: f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "approve": sorted(yes), "reject": sorted(no),
                                                 "approve_above": a.approve_above, "why": a.why, "counts": n}) + "\n")
    print(f"recorded: {n['approved']} approved, {n['rejected']} rejected")


def cmd_write(a):
    ps = [p for p in json.loads(R.PROPOSALS.read_text())["proposals"] if p["niche"] == a.niche and p["status"] == "approved"]
    if not ps: raise SystemExit("nothing approved yet")
    _, brief = R.latest_brief(a.niche); label = brief.get("label") or a.niche
    themes = [p["text"] for p in ps if p["kind"] == "theme"] or sorted({p["theme"] for p in ps if p.get("theme")})
    for p in ps:                                                              # ALL-CAPS model lines in the files' own Title Case; layouts set capitals
        if p["kind"] != "tag" and p["text"] in (p["text"].upper(), p["text"].lower()) and any(c.isalpha() for c in p["text"]):   # all caps or all lower
            p["text"] = " ".join(w[:1].upper() + w[1:].lower() if w != "/" else w for w in p["text"].split(" "))
    for p in ps:                                                              # an approved line whose theme Hov did not approve: the general group
        if p["kind"] in ("support", "icon", "hero") and p.get("theme") not in themes: p["theme"] = "general"
    if any(p.get("theme") == "general" for p in ps): themes = themes + ["general"]
    k = lambda kind, th=None: [p for p in ps if p["kind"] == kind and (th is None or p.get("theme") == th)]
    wf0 = ROOT / "seeds" / "typeset" / f"{a.niche}.txt"
    rev = int((re.search(r"— rev(\d+) —", wf0.read_text()) or [0, 0])[1]) + 1 if wf0.exists() and getattr(a, "replace", False) else 1
    W = [f"# seeds/typeset/{a.niche}.txt — TYPESET word file — niche \"{a.niche}\" — rev{rev} — {datetime.now():%Y-%m-%d %H:%M} PST",
         f"# Written by MUSE from ideas Hov approved ({len(ps)}); research in research/library/{a.niche}.jsonl. Same format as western.txt.", ""]
    for th in themes:
        if k("support", th): W += [f"[support: {th.lower()}]"] + [p["text"] for p in k("support", th)] + [""]
    W += ["[main]"] + [p["text"] for p in k("main")] + [""]
    for th in themes:
        if k("icon", th): W += [f"[icons: {th.lower()}]"] + [p["text"].lower() for p in k("icon", th)] + [""]
    for th in themes:
        if k("hero", th): W += [f"[hero: {th.lower()}]"] + [p["text"].lower() for p in k("hero", th)] + [""]
    P = [f"# seeds/phrases/{a.niche}-phrases.txt — FORGE text bank — niche \"{a.niche}\" — rev{rev} — {datetime.now():%Y-%m-%d %H:%M} PST",
         "# One phrase per line, exactly as printed. 48 chars max. No commas or periods.",
         "# Everything above the \"# --- mined\" line is Hov's and is never changed by a tool. MUSE's approved lines go below it.", "",
         "# --- mined (MUSE, approved by Hov)"] + [p["text"] for p in k("phrase")] + [p["text"].replace(" / ", " ") for p in k("main")]
    T = [f"# buyer tags for {label}, approved by Hov; add to config/tag-phrases.yaml under {a.niche}"] + [p["text"] for p in k("tag")]
    wf, pf = ROOT / "seeds" / "typeset" / f"{a.niche}.txt", ROOT / "seeds" / "phrases" / f"{a.niche}-phrases.txt"
    drafts = ROOT / "research" / "drafts"; drafts.mkdir(parents=True, exist_ok=True)
    replace = getattr(a, "replace", False)                                     # Hov asked for a rewrite: back up, then overwrite
    if replace and not a.dry_run:
        import shutil
        stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
        for f in (wf, pf):
            if f.exists(): shutil.copy2(f, ROOT / "out" / f"{f.name}.bak-{stamp}"); print(f"backup: out/{f.name}.bak-{stamp}")
    targets = [(wf if replace or not wf.exists() else drafts / f"{a.niche}-wordfile-{R.today()}.txt", W),
               (pf if replace or not pf.exists() else drafts / f"{a.niche}-phrases-{R.today()}.txt", P),
               (drafts / f"{a.niche}-tags-{R.today()}.txt", T)]
    for p, lines in targets:
        print(f"{'(dry run) ' if a.dry_run else ''}{p.relative_to(ROOT)}: {len(lines)} lines" + ("  (a draft: the file exists, merge by hand)" if p.parent == drafts and p is not targets[2][0] else ""))
        if not a.dry_run: p.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="MUSE, the idea finder")
    s = ap.add_subparsers(dest="cmd", required=True)
    for n in ("propose", "sheet", "write"):
        x = s.add_parser(n); x.add_argument("--niche", required=True); x.add_argument("--dry-run", action="store_true")
        if n == "write": x.add_argument("--replace", action="store_true", help="overwrite the niche's files (backed up to out/ first)")
        if n == "propose":
            x.add_argument("--themes", help='Hov\'s theme names, "a; b; c": skips the model\'s theme step')
            x.add_argument("--kinds", help="a top-up: only these kinds, e.g. support,icon,hero")
    d = s.add_parser("decide"); d.add_argument("--niche"); d.add_argument("--approve"); d.add_argument("--approve-above", type=int); d.add_argument("--reject"); d.add_argument("--why")
    a = ap.parse_args(); {"propose": cmd_propose, "sheet": cmd_sheet, "decide": cmd_decide, "write": cmd_write}[a.cmd](a)
