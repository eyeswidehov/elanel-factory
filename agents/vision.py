#!/usr/bin/env python3
"""
vision-rev2-2026-11-10.py
rev2 2026-11-10 PST — the hold (Hov: "Yes, build the hold"; agents/visionhold.py): `ok <variant_id> [--undo]` releases a FAIL; `--status` takes a comma list;
  `--new` also re-reads a design whose file changed (the read records the file's sha); a framed set's own design is read too.
Elanel Agent Factory — VISION, the factory's eyes (Hov: "Vision check + spell check", 2026-11-10).
The text model we already run (Qwen3.6-35B-A3B Q8_0, image-text-to-text) reads a design through its own vision projector
(unsloth mmproj-F16.gguf, 0.90 GB, checksum matched; llama-server.service rev3 `--mmproj`). The model only READS and DESCRIBES; the verdict
is decided in code:
  FAIL   an expected word is missing, or a line is printed twice (Kittl's Walk By Faith repeated "NOT BY SIGHT")
  CHECK  extra words that are not the design's own (fixed layout words like EST. 2026 are allowed), a misspelling the spell check finds in
         what was read, or the model reports a cut-off/cropped part, a malformed word or a stray object
  OK     everything expected is there once and nothing else is flagged
Expected words: a typeset card's `lines` (every line it sets), else its `text`; a picture design with no text expects none.
The design is shown on white at 1024 px (transparent files would otherwise read as black). About 3-5 s a design.

  check --variant ID [ID ...] [--apply]      read designs from queue/03 (approved or pending); --apply records `vision` on the card
  check --batch out/typeset/<batch> [--apply]
  check --file PATH --expect "line; line"    any image, nothing recorded
  check --all [--status approved,pending_lens] [--limit N] [--new] [--apply]
  ok VARIANT_ID [--undo]                     Hov releases a FAIL, so HERALD may draft it; a new read needs a new release
"""
import argparse
import base64
import io
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import forge                                       # LLM_BASE_URL, LLM_MODEL
import visionhold
QUEUE, OUT = ROOT / "queue", ROOT / "out"
ALLOWED_EXTRA = {"EST", "ESTD", "&", "AND", "THE", "OF"}             # layout words and joiners a layout may add
DEFECT_WORDS = ("cut off", "cropped", "truncat", "misspell", "malformed", "stray", "repeated", "duplicat", "garbled", "illegible")
PROMPT = ("This is a shirt design. 1) Transcribe EVERY word printed on it exactly, letter by letter, including punctuation, in reading "
          "order, one line per text line. 2) List only real defects: misspelled or malformed words, repeated text, parts cut off at the edge, "
          "stray objects or marks that don't belong. A deliberate distressed or worn texture is NOT a defect. "
          "Answer JSON: {\"text\": [\"...\"], \"defects\": [\"...\"]}")


def up() -> bool:
    try:
        d = httpx.get(f"{forge.LLM_BASE_URL}/models", timeout=5).json()
        return any("multimodal" in (m.get("capabilities") or []) for m in d.get("models", []))
    except Exception:
        return False


def b64png(path: Path, size: int = 1024) -> str:
    im = Image.open(path).convert("RGBA"); bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
    bg = bg.convert("RGB"); bg.thumbnail((size, size)); buf = io.BytesIO(); bg.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def read(path: Path) -> dict:
    img = b64png(path)
    retry = (" Keep every defect to one short sentence. Skip tiny decorative text (fake labels, numbers, UI marks); list each text line once,"
             " at most 30 lines.")
    for attempt, (tokens, extra, rp) in enumerate(((700, "", 1.0), (1500, retry, 1.15))):    # the retry also stops a "000","000",... loop
        body = {"model": forge.LLM_MODEL, "temperature": 0, "max_tokens": tokens, "response_format": {"type": "json_object"}, "repeat_penalty": rp,
                "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}},
                                                          {"type": "text", "text": PROMPT + extra}]}]}
        r = httpx.post(f"{forge.LLM_BASE_URL}/chat/completions", json=body, timeout=300); r.raise_for_status()
        try:
            out = forge.extract_json(r.json()["choices"][0]["message"]["content"])
            return {"text": [str(x) for x in out.get("text", [])], "defects": [str(x) for x in out.get("defects", [])]}
        except ValueError:                                                    # cut-off or malformed JSON: one retry with more room
            if attempt: raise


def words(lines) -> list[str]:
    return [w for l in lines for w in re.findall(r"[A-Z0-9][A-Z0-9'&]*", str(l).upper().replace("’", "'"))]


def verdict(expected: list[str], seen: dict, optional: list[str] | None = None) -> dict:
    """expected: lines that must be there; optional: tiny lines (subline, micro text) that may be there but needn't be readable."""
    exp, got, opt = Counter(words(expected)), Counter(words(seen["text"])), Counter(words(optional or []))
    missing = sorted((exp - got).elements())
    extra = sorted(w for w in (got - exp - opt).elements() if w not in ALLOWED_EXTRA and not w.isdigit())
    norm = lambda l: " ".join(words([l]))
    want = Counter(norm(e) for e in list(expected) + list(optional or []) if norm(e))   # an overlay line repeating the phrase (overlap script) is the design's own
    lines_seen = Counter(norm(l) for l in seen["text"] if norm(l))
    repeated = sorted(l for l, n in lines_seen.items() if l in want and n > want[l])     # read more often than the design sets it
    joined, joined_exp = " ".join(norm(l) for l in seen["text"]), " ".join(norm(e) for e in list(expected) + list(optional or []))
    for e in want:                                                        # a multi-word line read twice, split differently
        if len(e.split()) >= 2 and joined.count(e) > max(1, joined_exp.count(e)) and e not in repeated: repeated.append(e)
    import spellcheck
    spelling = [f"{w}->{g}" if g else w for l in seen["text"] for w, g in spellcheck.check(l)]
    flags = [d for d in seen["defects"] if any(k in d.lower() for k in DEFECT_WORDS)]
    if not spelling:                                                      # the model's "misspelled" claims count only if the spell check agrees
        flags = [d for d in flags if not any(k in d.lower() for k in ("misspell", "malformed", "spelling"))]
    if not repeated:                                                      # likewise "repeated": only when the line count shows it (Ho / Ho Ho)
        flags = [d for d in flags if not any(k in d.lower() for k in ("repeat", "duplicat"))]
    if not expected:                                                      # a picture design with no recorded text: its own lettering is not "extra"
        extra = []
    if missing or repeated:
        st = "FAIL"
    elif extra or spelling or flags:
        st = "CHECK"
    else:
        st = "OK"
    return {"status": st, "missing": missing, "extra": extra, "repeated": repeated, "spelling": spelling, "flags": flags,
            "read": seen["text"], "notes": [d for d in seen["defects"] if d not in flags]}


OPTIONAL_KEYS = ("subline", "micro", "tagline")
_specs = None


def spec_of(vid: str) -> dict:
    """The typeset batch spec for this design (every piece of text it sets), indexed once from out/typeset/*/specs.json."""
    global _specs
    if _specs is None:
        _specs = {}
        for f in (OUT / "typeset").glob("*/specs.json"):
            try:
                for d in json.loads(f.read_text()).get("designs", []):
                    if d.get("variant_id"): _specs[d["variant_id"]] = d
            except ValueError:
                pass
    return _specs.get(vid, {})


def flat(d: dict, keys) -> list[str]:
    out = []
    for k in keys:
        v = d.get(k)
        if isinstance(v, list): out += [str(x) for x in v if x]
        elif v: out.append(str(v))
    return out


def expected_of(v: dict) -> tuple[list[str], list[str]]:
    sp = spec_of(v.get("variant_id", ""))
    if sp:
        main = flat(sp, ("lines",)) or flat(sp, ("part1", "part2"))           # stack and streetwear set `lines`; hero, sign, crest, poster, frame part1/part2
        req = main + flat(sp, ("top", "bottom", "overwrite"))
        return req, flat(sp, OPTIONAL_KEYS + ("script", "title", "wordmark"))  # title/wordmark/script repeat the main phrase; only some layouts print them
    return [l for l in (v.get("lines") or ([v["text"]] if v.get("text") else [])) if l], []


def design_png(v: dict) -> Path | None:
    f = v.get("files") or {}
    for k in ("print_png", "transparent_png"):
        if f.get(k) and (OUT / f[k]).exists(): return OUT / f[k]
    if v.get("file") and (OUT / "designs").exists():
        for base in (OUT / "designs", OUT):
            p = base / v["file"]
            if p.exists() and p.suffix.lower() == ".png": return p
    return None


def release(vid: str, undo: bool = False):
    """Hov's release of a FAIL (like `studio.py dark-ok`): HERALD may draft this design. It covers this read only."""
    from queuefile import DesignsWriter
    for g in json.loads((QUEUE / "03-designs.json").read_text())["designs"]:
        for v in g.get("variants", []):
            if v.get("variant_id") != vid: continue
            vs = v.get("vision") or {}
            if not undo and vs.get("status") != "FAIL": sys.exit(f"{vid}: last read is {vs.get('status') or 'none'}, nothing to release")
            ok = None if undo else {"by": "hov", "at": datetime.now().isoformat(timespec="seconds"), "read_at": vs.get("at")}
            w = DesignsWriter(QUEUE / "03-designs.json"); w.patch(g["concept_id"], vid, vision_ok=ok); w.flush()
            print(f"{vid}: " + ("release withdrawn, held again" if undo else f"released ({visionhold.reason(vs)})")); return
    sys.exit(f"{vid}: no such design")


def main():
    ap = argparse.ArgumentParser(description="VISION: read designs back and check their text")
    s = ap.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("check")
    c.add_argument("--variant", nargs="*", default=[]); c.add_argument("--batch"); c.add_argument("--file"); c.add_argument("--expect", default="")
    c.add_argument("--all", action="store_true"); c.add_argument("--status", default="approved"); c.add_argument("--limit", type=int, default=0)
    c.add_argument("--apply", action="store_true")
    c.add_argument("--new", action="store_true", help="skip designs already read in their current file (the nightly step)")
    k = s.add_parser("ok"); k.add_argument("variant_id"); k.add_argument("--undo", action="store_true")
    a = ap.parse_args()
    if a.cmd == "ok": return release(a.variant_id, a.undo)
    if not up(): sys.exit(f"the text model at {forge.LLM_BASE_URL} is not up with vision (llama-server.service rev3 has --mmproj): systemctl --user start llama-server")
    if a.file:
        res = verdict([x.strip() for x in a.expect.split(";") if x.strip()], read(Path(a.file)))
        print(json.dumps(res, indent=1, ensure_ascii=False)); return
    todo = []
    if a.batch:
        specs = json.loads((Path(a.batch) / "specs.json").read_text())["designs"]
        for i, d in enumerate(specs, 1):
            p = next(iter(sorted(Path(a.batch).glob(f"*{d.get('stem', '')}*.png"))), None) if d.get("stem") else None
            lines = [d.get(k) for k in ("top", "part1", "part2", "bottom") if d.get(k)]
            if p: todo.append((None, None, {"variant_id": d.get("variant_id") or f"{Path(a.batch).name}#{i}", "lines": lines}, p))
    else:
        d03 = json.loads((QUEUE / "03-designs.json").read_text())["designs"]
        for g in d03:
            for v in g.get("variants", []):
                b = (v.get("files") or {}).get("bundle")
                if b and b.get("kind") != "set": continue                     # a bundle's designs are read one by one; a framed set IS a design
                if (a.variant and v.get("variant_id") in a.variant) or (a.all and v.get("status") in a.status.split(",")):
                    p = design_png(v)
                    if p and not (a.new and (v.get("vision") or {}).get("sha") == visionhold.file_sha(p)):
                        todo.append((g["concept_id"], v["variant_id"], v, p))
        if a.limit: todo = todo[: a.limit]
    print(f"VISION: {len(todo)} design(s)")
    counts, results = Counter(), {}
    for cid, vid, v, p in todo:
        t0 = time.time()
        try:
            req, opt = expected_of(v)
            res = verdict(req, read(p), opt)
        except Exception as e:
            counts["error"] += 1; print(f"  {v['variant_id'][-34:]}  ERROR {type(e).__name__}: {str(e)[:120]}"); continue
        res["at"] = datetime.now().isoformat(timespec="seconds"); res["sha"] = visionhold.file_sha(p); counts[res["status"]] += 1; results[(cid, vid)] = res
        why = "; ".join(x for x in [("missing " + " ".join(res["missing"])) if res["missing"] else "", ("repeated " + " | ".join(res["repeated"])) if res["repeated"] else "",
                                     ("extra " + " ".join(res["extra"][:6])) if res["extra"] else "", ("spelling " + ", ".join(res["spelling"])) if res["spelling"] else "",
                                     ("flag: " + res["flags"][0][:90]) if res["flags"] else ""] if x)
        print(f"  {res['status']:5} {v['variant_id'][-34:]:34} {time.time() - t0:4.1f}s  {why}", flush=True)
    if a.apply and results and not a.batch:
        from queuefile import DesignsWriter
        w = DesignsWriter(QUEUE / "03-designs.json")
        for (cid, vid), res in results.items(): w.patch(cid, vid, vision=res)
        w.flush(); print(f"recorded on {len(results)} card(s) (field `vision`)")
    # "N failed" in a done line marks a broken step in FOREMAN; a design that doesn't pass the read is a finding, so it is "not passing"
    print(f"done: {counts['OK']} ok, {counts['CHECK']} to check, {counts['FAIL']} not passing, {counts['error']} failed (read errors)")


if __name__ == "__main__":
    main()
