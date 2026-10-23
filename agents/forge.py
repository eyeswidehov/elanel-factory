#!/usr/bin/env python3
"""
forge-rev1-2026-10-22.py
Elanel Agent Factory — FORGE (Agent 3: design)
Created: 2026-10-22 23:25 PDT  (rev1)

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
  python3 agents/forge.py brief --redo          # rewrite briefs
  python3 agents/forge.py render                # all briefs not yet rendered
  python3 agents/forge.py render --limit 1
  python3 agents/forge.py render --variants typographic,emblem   # subset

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

SIZES = {"square": (1328, 1328), "portrait": (1024, 1360)}
VARIANT_NAMES = ["typographic", "illustrative", "emblem", "wildcard"]


# ---------------------------------------------------------------- brief schema
class Variant(BaseModel):
    name: str
    style: str = Field(min_length=3, max_length=80)
    text: str = ""
    aspect: str = "square"
    prompt: str = Field(min_length=40, max_length=1200)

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


def cmd_brief(args):
    log = logger("brief")
    if not llama_up():
        sys.exit(f"llama-server not reachable at {LLM_BASE_URL}. Start it: systemctl --user start llama-server")
    entries = load_blocklist(BLOCKLIST)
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
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] FORGE brief: {len(todo)} concept(s)  model={LLM_MODEL}  reasoning={'server default' if args.reasoning is None else args.reasoning}")
    if not todo:
        log("nothing to do (approve/star concepts in BENCH, or --redo)"); return
    ok = fail = 0
    for c in todo:
        log(f"  {c['concept_id']}  {c['keyword']}")
        b, err = write_brief(c, entries, args.reasoning, log)
        rec = {"concept_id": c["concept_id"], "keyword": c["keyword"], "niche": c.get("niche", "default"),
               "digital": c.get("digital", True), "briefed_at": datetime.now().isoformat(timespec="seconds")}
        if b:
            rec.update(b.model_dump()); rec["status"] = "ready"; ok += 1
            for v in b.variants:
                log(f"    {v.name:<12} {v.style}  text={v.text!r}  aspect={v.aspect}")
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
    t0 = time.time()
    while time.time() - t0 < timeout:
        h = httpx.get(f"{COMFY_URL}/history/{prompt_id}", timeout=10).json()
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


def render_variant(brief, v, log, timeout):
    g = load_graph()
    seed = random.randrange(1, 2**53)
    w, h = SIZES[v["aspect"]]
    g["6"]["inputs"]["text"] = v["prompt"]
    g["3"]["inputs"]["seed"] = seed
    g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = w, h
    g["60"]["inputs"]["filename_prefix"] = f"forge/{brief['concept_id']}/{v['name']}"
    pid = submit(g, f"forge-{uuid.uuid4()}")
    outputs, secs = wait_for(pid, timeout, log)
    stem = f"{v['name']}-{seed}"
    files = fetch_images(outputs, DESIGNS / brief["concept_id"], stem)
    if not files:
        raise RuntimeError("ComfyUI finished but returned no output image")
    return {"variant_id": f"{brief['concept_id']}-{v['name']}", "name": v["name"], "style": v["style"], "text": v["text"],
            "aspect": v["aspect"], "width": w, "height": h, "seed": seed, "prompt": v["prompt"],
            "file": str(files[0].relative_to(OUT)), "render_seconds": round(secs, 1),
            "rendered_at": datetime.now().isoformat(timespec="seconds"), "status": "pending_lens"}


def cmd_render(args):
    log = logger("render")
    if llama_up():
        sys.exit("llama-server is running. The image model does not fit beside it (measured OOM 2026-10-22).\n"
                 "Run:  systemctl --user stop llama-server   then try again. Start it back after: systemctl --user start llama-server")
    if not comfy_up():
        sys.exit(f"ComfyUI not reachable at {COMFY_URL}. Check: systemctl --user status comfyui")
    for k in ("6", "3", "58", "60", "73"):
        assert k in load_graph(), f"graph missing node {k}"

    briefs = [b for b in read_json(QUEUE / "02-briefs.json", {"briefs": []})["briefs"] if b.get("status") == "ready"]
    dp = QUEUE / "03-designs.json"
    designs = read_json(dp, {"generated": None, "designs": []})
    by_id = {d["concept_id"]: d for d in designs["designs"]}
    want_variants = set(args.variants.split(",")) if args.variants else set(VARIANT_NAMES)

    todo = []
    for b in briefs:
        have = {v["name"] for v in by_id.get(b["concept_id"], {}).get("variants", [])}
        missing = [v for v in b["variants"] if v["name"] in want_variants and (args.redo or v["name"] not in have)]
        if missing:
            todo.append((b, missing))
    if args.limit:
        todo = todo[: args.limit]
    n_imgs = sum(len(m) for _, m in todo)
    log(f"[{datetime.now():%Y-%m-%d %H:%M}] FORGE render: {len(todo)} concept(s), {n_imgs} image(s)  comfy={COMFY_URL}  ~{n_imgs*85//60} min at 85 s/image")
    if not todo:
        log("nothing to render (run forge.py brief first, or --redo)"); return

    ok = fail = 0
    for b, missing in todo:
        rec = by_id.get(b["concept_id"]) or {"concept_id": b["concept_id"], "keyword": b["keyword"], "niche": b.get("niche", "default"),
                                              "digital": b.get("digital", True), "concept_summary": b.get("concept_summary", ""), "variants": []}
        for v in missing:
            log(f"  {b['concept_id']}  {v['name']:<12} {v['style']}")
            try:
                out = render_variant(b, v, log, args.timeout)
                log(f"    OK {out['render_seconds']}s -> {out['file']}")
                rec["variants"] = [x for x in rec["variants"] if x["name"] != v["name"]] + [out]; ok += 1
            except Exception as e:
                log(f"    FAILED {type(e).__name__}: {str(e)[:300]}"); fail += 1
                rec["variants"] = [x for x in rec["variants"] if x["name"] != v["name"]] + [
                    {"variant_id": f"{b['concept_id']}-{v['name']}", "name": v["name"], "style": v["style"], "prompt": v["prompt"],
                     "status": "render_failed", "error": str(e)[:300]}]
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
    r = sub.add_parser("render"); r.add_argument("--limit", type=int, default=0); r.add_argument("--redo", action="store_true")
    r.add_argument("--variants", default=""); r.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()
    if args.cmd == "brief":
        if args.reasoning == 0: args.reasoning = None
        cmd_brief(args)
    else:
        cmd_render(args)


if __name__ == "__main__":
    main()
