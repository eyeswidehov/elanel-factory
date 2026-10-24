#!/usr/bin/env python3
"""
forge-rev7-2026-10-24.py
Elanel Agent Factory — FORGE (Agent 3: design)
Created: 2026-10-22 23:25 PDT  (rev1)
rev7 2026-10-24 13:50 PDT — wait_for rides through a slow /history answer (ComfyUI can take >10 s to reply while it
  is loading 40 GB of weights or mid-step at 2048); a poll timeout/connection error is logged and retried until the
  overall --timeout, instead of marking the render failed while ComfyUI goes on to finish it (seen 2026-10-24 13:36:
  seed 1 "ReadTimeout", seed 2 then took 191 s because it queued behind seed 1).
rev6 2026-10-24 13:15 PDT — render at 2048 natively (square 2048x2048, portrait 1536x2048). Measured 2026-10-24: a 1328
  render enlarged by any upscaler (RealESRGAN x4plus / anime_6B / x4v3, or Lanczos) was not press-grade — the models
  invented texture, Lanczos was soft. A 2048 native render fits the EVO-X2 (llama down) and takes ~50 s vs 24 s; its
  2x Lanczos copy (4096 px, 13.7 in at 300 DPI) is press-grade. A design is NOT the same picture at another size
  (same seed, different composition), so the size is fixed here, before Hov approves anything. Timeout 900 s.
rev5 2026-10-24 00:15 PDT — reason needs_svg (Hov asks for a cut file) -> flat_rerender; STUDIO no longer hands back on its own
rev4 2026-10-23 22:45 PDT — flat finish actually flat:
  * the finish sentence leads the prompt for flat concepts (the model weighted the brief's "denim texture" over a
    "no texture" rule at the tail; Southern Glam rev3 traced to 2,452 paths)
  * the brief step gets a flat-specific rule: describe shapes, never materials or lighting
  * STUDIO rev2 can send a design back as a Fix with reason wrong_finish; fix_action keeps flip_finish for Hov's
    manual flips, and a new "flat_rerender" action re-renders with the strongest flat prompt
rev3 2026-10-23 06:40 PDT — the Fix loop (BENCH v2 decision model: Approve / Fix / Reject + reasons):
  * a design marked "fix" in BENCH is never lost. Reasons decide the action:
      text reasons (typo, broken_word, text_hidden, text_duplicated) -> RESEED with a stricter text clause
      look reasons (composition, color, too_busy, too_plain)          -> RESEED with Hov's note appended
      typeface                                                        -> RE-BRIEF this variant, note = lettering direction
      fit reasons (generic, off_brief, wrong_subject)                 -> RE-BRIEF this variant, new idea, note fed in
      wrong_finish                                                    -> flip flat/rich for this variant and reseed
    `brief` writes the re-briefs (text window); `render` renders every pending fix (image window).
    The new render carries fix_of=<original variant_id>; the original becomes "superseded".
  * lines are sanitized: leading/trailing punctuation stripped (the "Denim," comma), & and ' kept
  * every prompt now ends with: nothing may overlap or cover any letter; emblem text sits on the ring/banner only
rev2 2026-10-23 04:20 PDT — after the first two gate runs (Hov's decisions in out/design-decisions.jsonl):
  * text as explicit lines: brief gives "lines"; prompt states which words sit on which line, once.
    (rev1 broke "Cowgirl" across two lines on every seed; emblem printed the text twice)
  * finish per concept: keyword says svg / cut file / cricut / cut-ready -> "flat" (cuttable vector look);
    png / sublimation / dtf / everything else -> "rich" (shaded, the boot Hov approved)
  * --seeds N (default 2): N renders per variant; the seed changed quality, not the idea
  * --redo now writes NEW briefs; --reseed re-rolls an existing brief on purpose

Two phases, because the box has one memory pool and the two big models do not fit together
(measured 2026-10-22: llama-server 35 GB resident + Qwen-Image load peak 78 GB GTT = OOM):

  brief   TEXT WINDOW  — llama-server must be up. For each approved/starred concept, asks the LLM
                         for 4 design briefs (typographic / illustrative / emblem / wildcard).
                         Writes queue/02-briefs.json.
  render  IMAGE WINDOW — llama-server must be DOWN (FORGE refuses otherwise). Sends each brief
                         through ComfyUI (Qwen-Image 2512 BF16 + 4-step Lightning LoRA), pulls the
                         PNGs into out/designs/<concept_id>/, writes queue/03-designs.json for BENCH.

Usage (from ~/elanel-factory, venv active):
  python3 agents/forge.py brief                 # all approved/starred concepts without a brief
  python3 agents/forge.py brief --limit 1       # the gate test
  python3 agents/forge.py brief --redo          # NEW briefs for concepts that already have one
  python3 agents/forge.py render                # all briefs not yet rendered, 2 seeds per variant
  python3 agents/forge.py render --limit 1 --seeds 1
  python3 agents/forge.py render --variants typographic,emblem   # subset
  python3 agents/forge.py render --reseed --concept 2026-10-21-001 --variants illustrative --seeds 3

Reads:  queue/01-concepts.json, prompts/forge.md, prompts/forge-graph-qwen-image-4step.json, agents/warden.py
Writes: queue/02-briefs.json, queue/03-designs.json, out/designs/<concept_id>/*.png, out/forge-<date>.log
"""

import argparse
import json
import os
import random
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
OUT = ROOT / "out"
PROMPTS = ROOT / "prompts"
DESIGNS = OUT / "designs"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from warden import BLOCKLIST, check_text, load_blocklist  # agents/warden.py


# ---------------------------------------------------------------- env
def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

load_env()
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:8080/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.6-35b-a3b")
COMFY_URL = os.environ.get("COMFY_URL", "http://localhost:8188").rstrip("/")

SIZES = {"square": (2048, 2048), "portrait": (1536, 2048)}   # rev6: native press resolution; multiples of 16
VARIANT_NAMES = ["typographic", "illustrative", "emblem", "wildcard"]
FLAT_WORDS = ("svg", "cut file", "cut files", "cricut", "silhouette", "laser", "dxf", "cut-ready", "cutting")

FINISH = {
    "rich": "Finish: screen-print illustration style with clean shading and highlights, bold outlines, 4 to 6 colors.",
    "flat": "Flat vector cut-file artwork, like a vinyl decal or a paper cutout: solid single-color fills only, no shading, no gradients, no texture, no fabric, no highlights, no drop shadows, bold uniform outlines, 3 to 4 colors total, every shape a clean closed region.",
}
FLAT_STRICT = "Simplify further: fewer, larger shapes; no stitching, no dots, no grain, no small decorations; every element must be cuttable from a single sheet of vinyl."
TEXT_GUARD = "No element of the illustration may overlap, touch or cover any letter; every letter is fully visible."
EMBLEM_GUARD = "In an emblem the words sit on the ring or banner only; the center holds the icon, never the words."
STRICT_TEXT = "Render the text exactly as specified and nowhere else; do not add, repeat, abbreviate or decorate the words."

# BENCH reason code -> FORGE action
RESEED_TEXT = {"typo", "broken_word", "text_hidden", "text_duplicated"}
RESEED_LOOK = {"composition", "color", "too_busy", "too_plain"}
REBRIEF = {"typeface", "generic", "off_brief", "wrong_subject"}
FLIP_FINISH = {"wrong_finish"}
NEEDS_SVG = {"needs_svg"}


def fix_action(reasons: list[str], note: str = "") -> str:
    r = set(reasons or [])
    if r & NEEDS_SVG: return "flat_rerender"                                     # Hov wants the cut file: same idea, flatter
    if r & REBRIEF: return "rebrief"
    if r & FLIP_FINISH and note.startswith("STUDIO:"): return "flat_rerender"   # legacy STUDIO rev2 hand-backs
    if r & FLIP_FINISH: return "flip_finish"
    if r & RESEED_TEXT: return "reseed_text"
    return "reseed"


def finish_for(c: dict) -> str:
    kw = (c.get("keyword") or "").lower()
    return "flat" if any(w in kw for w in FLAT_WORDS) else "rich"


def text_clause(lines: list[str]) -> str:
    """Spell out the lettering so the model cannot pick its own breaks or repeat the words."""
    lines = [l.strip() for l in lines if l and l.strip()]
    if not lines:
        return "No text anywhere in the image."
    if len(lines) == 1:
        return f'The only text is "{lines[0]}", written once on a single line, spelled exactly.'
    spelled = "; ".join(f'line {i+1}: "{l}"' for i, l in enumerate(lines))
    return f"The only text is {len(lines)} lines, each word kept whole on its line, written once, spelled exactly: {spelled}."


# ---------------------------------------------------------------- brief schema
class Variant(BaseModel):
    name: str
    style: str = Field(min_length=3, max_length=80)
    lines: list[str] = Field(default_factory=list, max_length=4)
    aspect: str = "square"
    prompt: str = Field(min_length=40, max_length=1200)

    @property
    def text(self) -> str:
        return " ".join(l.strip() for l in self.lines if l.strip())

    @field_validator("lines")
    @classmethod
    def lines_ok(cls, v):
        out = []
        for l in v:
            l = " ".join(str(l).split()).strip(" .,;:!?-–—\"“”")   # the "Denim," comma; keep & and '
            if len(l) > 24:
                raise ValueError(f"line '{l}' is over 24 characters; long lines render badly")
            if l: out.append(l)
        return out

    @field_validator("name")
    @classmethod
    def name_ok(cls, v):
        v = v.strip().lower()
        if v not in VARIANT_NAMES:
            raise ValueError(f"variant name must be one of {VARIANT_NAMES}")
        return v

    @field_validator("aspect")
    @classmethod
    def aspect_ok(cls, v):
        v = v.strip().lower()
        if v not in SIZES:
            raise ValueError(f"aspect must be one of {list(SIZES)}")
        return v


class Brief(BaseModel):
    concept_summary: str = Field(min_length=10)
    variants: list[Variant] = Field(min_length=4, max_length=4)

    @field_validator("variants")
    @classmethod
    def distinct(cls, v):
        names = [x.name for x in v]
        if sorted(names) != sorted(VARIANT_NAMES):
            raise ValueError(f"need exactly one of each: {VARIANT_NAMES}, got {names}")
        return v


# ---------------------------------------------------------------- shared
def logger(name):
    OUT.mkdir(exist_ok=True)
    f = open(OUT / f"forge-{datetime.now():%Y-%m-%d}.log", "a")
    def log(s):
        print(s); f.write(s + "\n"); f.flush()
    return log


def read_json(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def write_json(p: Path, data):
    tmp = p.with_suffix(".tmp"); tmp.write_text(json.dumps(data, indent=2)); tmp.replace(p)


def llama_up(timeout=2.0) -> bool:
    try:
        httpx.get(f"{LLM_BASE_URL}/models", timeout=timeout).raise_for_status(); return True
    except Exception:
        return False


def comfy_up(timeout=3.0) -> bool:
    try:
        httpx.get(f"{COMFY_URL}/system_stats", timeout=timeout).raise_for_status(); return True
    except Exception:
        return False


# ---------------------------------------------------------------- brief (text window)
def call_llm(system, user, reasoning_budget, log):
    body = {"model": LLM_MODEL, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": 2500, "temperature": 0.8, "response_format": {"type": "json_object"}}
    if reasoning_budget is not None:
        # llama.cpp server (verified in tools/server/server-common.cpp, 2026-10-22): per-request thinking is
        # enabled with chat_template_kwargs.enable_thinking and capped with reasoning_budget_tokens.
        body["chat_template_kwargs"] = {"enable_thinking": True}
        body["reasoning_budget_tokens"] = reasoning_budget
    t0 = time.time()
    with httpx.Client(timeout=300) as s:
        r = s.post(f"{LLM_BASE_URL}/chat/completions", json=body)
    r.raise_for_status()
    d = r.json(); msg = d["choices"][0]["message"]
    log(f"    llm {time.time()-t0:.1f}s tokens_out={d.get('usage',{}).get('completion_tokens')} reasoning_chars={len(msg.get('reasoning_content') or '')} finish={d['choices'][0].get('finish_reason')}")
    return (msg.get("content") or "").strip()


def extract_json(text):
    import re
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m: raise
        return json.loads(m.group(0))


def brief_user_prompt(c, entries):
    clean_tags = [t for t in (c.get("tag_bank") or []) if not check_text(t, entries)]
    return json.dumps({
        "keyword": c["keyword"],
        "sold_as": "digital download (SVG/PNG files)" if c.get("digital", True) else "printed on garments (DTF transfer)",
        "price_target_usd": c.get("price_target"),
        "what_buyers_search": clean_tags[:15],
        "niche": c.get("niche", "default"),
        "finish": finish_for(c),
        "finish_rule": FINISH[finish_for(c)] + (" BRIEF RULE FOR FLAT: describe SHAPES and LETTERING only. Never name a material, fabric, texture, lighting or surface (no denim, leather, wood, glitter, pearls with highlights, stitching, grain, embossing, metallic). Pearls become plain circles; denim becomes a solid blue shape." if finish_for(c) == "flat" else ""),
    }, indent=2)


def write_brief(c, entries, reasoning_budget, log):
    system = (PROMPTS / "forge.md").read_text()
    user = brief_user_prompt(c, entries)
    allowed = {h["phrase"] for h in check_text(c.get("keyword", ""), entries)}
    err = ""
    for attempt in (1, 2):
        raw = call_llm(system, user if attempt == 1 else user + f"\n\nYour previous output failed validation: {err}\nReturn corrected JSON only.", reasoning_budget, log)
        try:
            b = Brief(**extract_json(raw))
        except (ValidationError, json.JSONDecodeError, TypeError) as e:
            err = str(e)[:500]; log(f"    attempt {attempt} failed: {err.splitlines()[0]}"); continue
        # WARDEN recheck on the prompts and rendered text (same rule as SCRIBE: keyword phrases are allowed)
        bad = []
        for v in b.variants:
            for h in check_text(v.prompt + " " + v.text, entries):
                if h["phrase"] not in allowed:
                    bad.append(f"'{h['phrase']}' in {v.name}")
        if bad:
            err = "blocklist phrase in brief: " + "; ".join(bad); log(f"    attempt {attempt} WARDEN: {err}"); continue
        return b, ""
    return None, err


FIX_SYSTEM_SUFFIX = """

This is a FIX request for ONE variant that Hov (the owner) judged in review. Return the same JSON shape but with exactly one
variant, named as requested. Hov's reasons and note are in the input; treat the note as art direction from the client."""


def pending_fixes(designs):
    """(concept_rec, variant) pairs marked fix in BENCH and not yet worked."""
    out = []
    for c in designs.get("designs", []):
        for v in c.get("variants", []):
            if v.get("status") == "fix" and not v.get("fix_state"):
                out.append((c, v))
    return out


def rebrief_fixes(args, entries, log):
    """Text window: write a one-variant re-brief for each fix whose reasons need a new idea."""
    dp = QUEUE / "03-designs.json"
    designs = read_json(dp, {"generated": None, "designs": []})
    bp = QUEUE / "02-briefs.json"
    briefs = read_json(bp, {"generated": None, "briefs": []})
    concepts = {c["concept_id"]: c for c in read_json(QUEUE / "01-concepts.json", {"queue": []})["queue"]}
    todo = [(c, v) for c, v in pending_fixes(designs) if fix_action(v.get("reasons"), v.get("note", "")) == "rebrief"]
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        return 0
    log(f"  fix re-briefs: {len(todo)}")
    n = 0
    for c, v in todo:
        concept = concepts.get(c["concept_id"], {"keyword": c["keyword"], "tag_bank": [], "digital": c.get("digital", True)})
        system = (PROMPTS / "forge.md").read_text() + FIX_SYSTEM_SUFFIX
        user = json.dumps({**json.loads(brief_user_prompt(concept, entries)),
                           "fix_request": {"variant": v["name"], "previous_style": v.get("style"), "previous_lines": v.get("lines", []),
                                           "hov_reasons": v.get("reasons", []), "hov_note": v.get("note", "")}}, indent=2)
        allowed = {h["phrase"] for h in check_text(concept.get("keyword", ""), entries)}
        err, nv = "", None
        for attempt in (1, 2):
            raw = call_llm(system, user if attempt == 1 else user + f"\n\nYour previous output failed validation: {err}\nReturn corrected JSON only.", args.reasoning, log)
            try:
                obj = extract_json(raw)
                vs = obj.get("variants") or []
                if len(vs) != 1: raise ValueError(f"need exactly 1 variant, got {len(vs)}")
                vs[0]["name"] = v["name"]
                nv = Variant(**vs[0])
                bad = [h["phrase"] for h in check_text(nv.prompt + " " + nv.text, entries) if h["phrase"] not in allowed]
                if bad: raise ValueError("blocklist phrase in brief: " + ", ".join(bad))
                break
            except (ValidationError, json.JSONDecodeError, TypeError, ValueError) as e:
                err = str(e)[:400]; nv = None; log(f"    attempt {attempt} failed: {err.splitlines()[0]}")
        if not nv:
            v["fix_state"] = {"action": "rebrief", "status": "needs_brief", "error": err}; continue
        rec = {"concept_id": c["concept_id"], "keyword": c["keyword"], "niche": c.get("niche", "default"), "digital": c.get("digital", True),
               "kind": "fix", "fix_of": v["variant_id"], "concept_summary": c.get("concept_summary", ""),
               "finish": v.get("finish") or finish_for(concept), "briefed_at": datetime.now().isoformat(timespec="seconds"),
               "variants": [nv.model_dump()], "status": "ready"}
        briefs["briefs"].append(rec)
        v["fix_state"] = {"action": "rebrief", "status": "briefed", "brief_at": rec["briefed_at"]}
        log(f"    {c['concept_id']} {v['name']:<12} re-briefed: {nv.style}  lines={nv.lines}"); n += 1
    briefs["generated"] = datetime.now().isoformat(timespec="minutes"); write_json(bp, briefs)
    write_json(dp, designs)
    return n


def cmd_brief(args):
    log = logger("brief")
    if not llama_up():
        sys.exit(f"llama-server not reachable at {LLM_BASE_URL}. Start it: systemctl --user start llama-server")
    entries = load_blocklist(BLOCKLIST)
    nfix = rebrief_fixes(args, entries, log)
    concepts = read_json(QUEUE / "01-concepts.json", {"queue": []})["queue"]
    want = set(args.statuses.split(","))
    todo = [c for c in concepts if c.get("status") in want]
    bp = QUEUE / "02-briefs.json"
    briefs = read_json(bp, {"generated": None, "briefs": []})
    done = {b["concept_id"] for b in briefs["briefs"]}
    if not args.redo:
        todo = [c for c in todo if c["concept_id"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] FORGE brief: {len(todo)} concept(s) + {nfix} fix re-brief(s)  model={LLM_MODEL}  reasoning={'server default' if args.reasoning is None else args.reasoning}")
    if not todo:
        log("no new concepts to brief (approve concepts in BENCH, or --redo)"); return
    ok = fail = 0
    for c in todo:
        log(f"  {c['concept_id']}  {c['keyword']}")
        b, err = write_brief(c, entries, args.reasoning, log)
        rec = {"concept_id": c["concept_id"], "keyword": c["keyword"], "niche": c.get("niche", "default"),
               "digital": c.get("digital", True), "briefed_at": datetime.now().isoformat(timespec="seconds")}
        if b:
            rec.update(b.model_dump()); rec["finish"] = finish_for(c); rec["status"] = "ready"; ok += 1
            for v in b.variants:
                log(f"    {v.name:<12} {v.style}  lines={v.lines}  aspect={v.aspect}")
        else:
            rec.update({"status": "needs_brief", "error": err}); fail += 1; log("    PARKED needs_brief")
        briefs["briefs"] = [x for x in briefs["briefs"] if x["concept_id"] != c["concept_id"]] + [rec]
        briefs["generated"] = datetime.now().isoformat(timespec="minutes")
        write_json(bp, briefs)
    log(f"done: {ok} ready, {fail} parked -> {bp}")
    if ok:
        log("next: systemctl --user stop llama-server && python3 agents/forge.py render")


# ---------------------------------------------------------------- render (image window)
def load_graph():
    g = json.loads((PROMPTS / "forge-graph-qwen-image-4step.json").read_text())
    return {k: v for k, v in g.items() if not k.startswith("_")}


def submit(graph, client_id):
    r = httpx.post(f"{COMFY_URL}/prompt", json={"prompt": graph, "client_id": client_id}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"ComfyUI rejected graph: {r.text[:400]}")
    return r.json()["prompt_id"]


def wait_for(prompt_id, timeout, log):
    t0 = time.time(); slow = 0
    while time.time() - t0 < timeout:
        try:
            h = httpx.get(f"{COMFY_URL}/history/{prompt_id}", timeout=30).json()
        except (httpx.TimeoutException, httpx.TransportError) as e:
            slow += 1
            if slow == 1:
                log(f"    (ComfyUI slow to answer — {type(e).__name__}; still waiting, {int(time.time()-t0)}s so far)")
            time.sleep(5); continue
        if prompt_id in h:
            entry = h[prompt_id]
            st = entry.get("status") or {}
            if st.get("status_str") == "error":
                msgs = [m for m in st.get("messages", []) if m and m[0] == "execution_error"]
                raise RuntimeError(f"ComfyUI execution error: {json.dumps(msgs)[:400]}")
            if st.get("completed") or entry.get("outputs"):
                return entry["outputs"], time.time() - t0
        time.sleep(3)
    raise TimeoutError(f"ComfyUI did not finish {prompt_id} in {timeout}s")


def fetch_images(outputs, dest_dir: Path, stem: str):
    files = []
    for node_out in outputs.values():
        for im in node_out.get("images", []):
            if im.get("type") != "output":
                continue
            r = httpx.get(f"{COMFY_URL}/view", params={"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": "output"}, timeout=60)
            r.raise_for_status()
            dest_dir.mkdir(parents=True, exist_ok=True)
            p = dest_dir / f"{stem}.png"
            p.write_bytes(r.content); files.append(p)
    return files


def final_prompt(brief, v, extra: str = "") -> str:
    lines = v.get("lines") or ([v["text"]] if v.get("text") else [])
    finish = v.get("finish_override") or brief.get("finish") or "rich"
    # flat: the finish LEADS, because the model weights the opening of the prompt most
    parts = [FINISH["flat"] + " Subject: " + v["prompt"].strip()] if finish == "flat" else [v["prompt"].strip()]
    parts.append(text_clause(lines))
    if lines:
        parts.append(TEXT_GUARD)
        if v.get("name") == "emblem":
            parts.append(EMBLEM_GUARD)
    if extra:
        parts.append(extra.strip())
    if finish != "flat":
        parts.append(FINISH[finish])
    parts.append("Isolated on a plain white background, centered, no mockup, no watermark.")
    return " ".join(parts)


def render_variant(brief, v, log, timeout, seed=None, extra=""):
    g = load_graph()
    seed = seed or random.randrange(1, 2**53)
    w, h = SIZES[v["aspect"]]
    prompt = final_prompt(brief, v, extra)
    g["6"]["inputs"]["text"] = prompt
    g["3"]["inputs"]["seed"] = seed
    g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = w, h
    g["60"]["inputs"]["filename_prefix"] = f"forge/{brief['concept_id']}/{v['name']}"
    pid = submit(g, f"forge-{uuid.uuid4()}")
    outputs, secs = wait_for(pid, timeout, log)
    stem = f"{v['name']}-{seed}"
    files = fetch_images(outputs, DESIGNS / brief["concept_id"], stem)
    if not files:
        raise RuntimeError("ComfyUI finished but returned no output image")
    lines = v.get("lines") or ([v["text"]] if v.get("text") else [])
    return {"variant_id": f"{brief['concept_id']}-{v['name']}-{seed}", "name": v["name"], "style": v["style"],
            "text": " ".join(lines), "lines": lines, "finish": v.get("finish_override") or brief.get("finish", "rich"),
            "brief_prompt": v["prompt"],   # raw brief prompt, kept so a Fix can reseed even after the brief is replaced
            "aspect": v["aspect"], "width": w, "height": h, "seed": seed, "prompt": prompt,
            "file": str(files[0].relative_to(OUT)), "render_seconds": round(secs, 1),
            "rendered_at": datetime.now().isoformat(timespec="seconds"), "status": "pending_lens"}


def render_fixes(designs, by_id, briefs, fix_briefs, args, log) -> int:
    fixes = pending_fixes(designs) + [(c, v) for c in designs["designs"] for v in c.get("variants", [])
                                      if v.get("status") == "fix" and (v.get("fix_state") or {}).get("status") == "briefed"]
    seen, uniq = set(), []
    for c, v in fixes:
        if v["variant_id"] not in seen and (not args.concept or c["concept_id"] == args.concept):
            seen.add(v["variant_id"]); uniq.append((c, v))
    if not uniq:
        return 0
    log(f"  fixes pending: {len(uniq)}")
    n = 0
    for c, v in uniq:
        action = fix_action(v.get("reasons"), v.get("note", ""))
        # the brief this variant came from
        src = next((b for b in briefs if b["concept_id"] == c["concept_id"] and b.get("briefed_at") == v.get("brief_at")), None)
        if action == "rebrief":
            fb = fix_briefs.get(v["variant_id"])
            if not fb:
                log(f"    {v['variant_id']}: needs re-brief first (run: forge.py brief with llama-server up)"); continue
            brief, var, extra = fb, dict(fb["variants"][0]), ""
        else:
            # rebuild the variant from the render record itself; fall back to the source brief for rev1/rev2 records
            srcvar = next((x for x in (src or {}).get("variants", []) if x["name"] == v["name"]), {})
            var = {"name": v["name"], "style": v.get("style") or srcvar.get("style", ""), "lines": v.get("lines") or srcvar.get("lines", []),
                   "aspect": v.get("aspect") or srcvar.get("aspect", "square"),
                   "prompt": v.get("brief_prompt") or srcvar.get("prompt") or v.get("prompt")}
            if not var["prompt"]:
                log(f"    {v['variant_id']}: no prompt on record; skipping"); continue
            brief = src or {"concept_id": c["concept_id"], "finish": v.get("finish", "rich"), "briefed_at": v.get("brief_at")}
            extra = ""
            if action == "reseed_text":
                extra = STRICT_TEXT
            if action == "flat_rerender":
                var["finish_override"] = "flat"; extra = FLAT_STRICT
            if action == "flip_finish":
                var["finish_override"] = "flat" if (v.get("finish") or brief.get("finish")) == "rich" else "rich"
            if v.get("note") and not v["note"].startswith("STUDIO:"):
                extra = (extra + " " + f"Client direction: {v['note'].strip()}.").strip()
        for k in range(args.seeds):
            log(f"  FIX {c['concept_id']}  {v['name']:<12} {action:<12} seed {k+1}/{args.seeds}  reasons={v.get('reasons')}")
            try:
                out = render_variant(brief, var, log, args.timeout, extra=extra)
                out["brief_at"] = brief.get("briefed_at"); out["fix_of"] = v["variant_id"]; out["fix_action"] = action
                log(f"    OK {out['render_seconds']}s -> {out['file']}")
                c["variants"].append(out); n += 1
                v["status"] = "superseded"
                v["fix_state"] = {"action": action, "status": "rendered", "new": out["variant_id"]}
            except Exception as e:
                log(f"    FAILED {type(e).__name__}: {str(e)[:300]}")
                v["fix_state"] = {"action": action, "status": "failed", "error": str(e)[:300]}
        by_id[c["concept_id"]] = c
    return n


def cmd_render(args):
    log = logger("render")
    if llama_up():
        sys.exit("llama-server is running. The image model does not fit beside it (measured OOM 2026-10-22).\n"
                 "Run:  systemctl --user stop llama-server   then try again. Start it back after: systemctl --user start llama-server")
    if not comfy_up():
        sys.exit(f"ComfyUI not reachable at {COMFY_URL}. Check: systemctl --user status comfyui")
    for k in ("6", "3", "58", "60", "73"):
        assert k in load_graph(), f"graph missing node {k}"

    all_briefs = [b for b in read_json(QUEUE / "02-briefs.json", {"briefs": []})["briefs"] if b.get("status") == "ready"]
    briefs = [b for b in all_briefs if b.get("kind") != "fix"]
    fix_briefs = {b["fix_of"]: b for b in all_briefs if b.get("kind") == "fix"}
    if args.concept:
        briefs = [b for b in briefs if b["concept_id"] == args.concept]
    dp = QUEUE / "03-designs.json"
    designs = read_json(dp, {"generated": None, "designs": []})
    by_id = {d["concept_id"]: d for d in designs["designs"]}
    want_variants = set(args.variants.split(",")) if args.variants else set(VARIANT_NAMES)

    # ---- fixes first: they are Hov's explicit asks
    nfix = render_fixes(designs, by_id, briefs, fix_briefs, args, log)
    if nfix:
        write_json(dp, designs)

    todo = []
    for b in briefs:
        rendered = by_id.get(b["concept_id"], {}).get("variants", [])
        have = {v["name"] for v in rendered if v.get("brief_at") == b.get("briefed_at")}   # renders of THIS brief
        missing = [v for v in b["variants"] if v["name"] in want_variants and (args.reseed or v["name"] not in have)]
        if missing:
            todo.append((b, missing))
    if args.limit:
        todo = todo[: args.limit]
    n_imgs = sum(len(m) for _, m in todo) * args.seeds
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] FORGE render: {len(todo)} concept(s), {n_imgs} image(s) ({args.seeds} seed/variant)  comfy={COMFY_URL}  ~{(150 + n_imgs*50)//60} min (150 s cold load, then ~50 s each at 2048)")
    if not todo:
        log("nothing to render (run forge.py brief first; --reseed re-rolls existing briefs)"); return

    ok = fail = 0
    for b, missing in todo:
        rec = by_id.get(b["concept_id"]) or {"concept_id": b["concept_id"], "keyword": b["keyword"], "niche": b.get("niche", "default"),
                                              "digital": b.get("digital", True), "concept_summary": b.get("concept_summary", ""), "variants": []}
        rec["concept_summary"] = b.get("concept_summary", rec.get("concept_summary", ""))
        for v in missing:
            for k in range(args.seeds):
                log(f"  {b['concept_id']}  {v['name']:<12} seed {k+1}/{args.seeds}  {v['style']}")
                try:
                    out = render_variant(b, v, log, args.timeout)
                    out["brief_at"] = b.get("briefed_at")
                    log(f"    OK {out['render_seconds']}s -> {out['file']}")
                    rec["variants"].append(out); ok += 1
                except Exception as e:
                    log(f"    FAILED {type(e).__name__}: {str(e)[:300]}"); fail += 1
                    rec["variants"].append({"variant_id": f"{b['concept_id']}-{v['name']}-fail-{int(time.time())}", "name": v["name"],
                                            "style": v["style"], "prompt": v["prompt"], "brief_at": b.get("briefed_at"),
                                            "status": "render_failed", "error": str(e)[:300]})
                by_id[b["concept_id"]] = rec
                designs["designs"] = list(by_id.values())
                designs["generated"] = datetime.now().isoformat(timespec="minutes")
                write_json(dp, designs)
    log(f"done: {ok} rendered, {fail} failed -> {dp}   (open BENCH /designs)")
    log("next: systemctl --user start llama-server   (text window back)")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("brief"); b.add_argument("--limit", type=int, default=0); b.add_argument("--redo", action="store_true")
    b.add_argument("--reasoning", type=int, default=600, help="thinking budget in tokens; 0 = off"); b.add_argument("--statuses", default="approved,hov_star")
    r = sub.add_parser("render"); r.add_argument("--limit", type=int, default=0)
    r.add_argument("--reseed", action="store_true", help="re-roll variants that already have renders for this brief")
    r.add_argument("--seeds", type=int, default=2, help="renders per variant (default 2)")
    r.add_argument("--concept", default="", help="only this concept_id")
    r.add_argument("--variants", default=""); r.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()
    if args.cmd == "brief":
        if args.reasoning == 0: args.reasoning = None
        cmd_brief(args)
    else:
        cmd_render(args)


if __name__ == "__main__":
    main()
