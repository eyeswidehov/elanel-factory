#!/usr/bin/env python3
# ab_render.py rev1 - 2026-11-05 23:00 PST
# Quality-lock A/B (Hov 2026-11-05): the same briefs and seeds rendered with three sampler settings, judged blind by Hov.
#   A = today: Lightning 4-step LoRA, 4 steps, CFG 1 (prompts/forge-graph-qwen-image-4step.json as is)
#   B = Lightning 8-step LoRA, 8 steps, CFG 1
#   C = no LoRA, Qwen-Image-2512 model card settings: 50 steps, CFG 4, the card's negative prompt
# Everything else is FORGE's: final_prompt, size (2048 / 1536x2048), sampler euler/simple, shift. Nothing is written to queue/;
# images, timings and the blind key go to out/ab/<date>/. Sheets show the three arms in a shuffled order as 1/2/3.
# Usage: python3 tools/ab_render.py [--dry-run]
import sys, json, random, time, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import forge
from PIL import Image, ImageDraw

PICKS = [("2026-11-01-030", "words"), ("2026-10-24-038", "subject"), ("2026-11-01-001", "words")]   # chalk png, mid-century png, mid-century svg
SEEDS = [271828182845, 314159265358]
NEG = "低分辨率，低画质，肢体畸形，手指畸形，画面过饱和，蜡像感，人脸无细节，过度光滑，画面具有AI感。构图混乱。文字模糊，扭曲。"   # Qwen/Qwen-Image-2512 model card
OUT = ROOT / "out" / "ab" / time.strftime("%Y-%m-%d")


def graph(arm):
    g = forge.load_graph()
    assert g["66"]["inputs"]["model"][0] == "73" and g["73"]["class_type"] == "LoraLoaderModelOnly", "graph layout changed"
    if arm == "B":
        g["73"]["inputs"]["lora_name"] = "Qwen-Image-2512-Lightning-8steps-V1.0-bf16.safetensors"
        g["3"]["inputs"]["steps"] = 8
    elif arm == "C":
        g["66"]["inputs"]["model"] = g["73"]["inputs"]["model"]          # UNET straight into the shift node
        del g["73"]
        g["3"]["inputs"]["steps"], g["3"]["inputs"]["cfg"] = 50, 4.0
        g["7"]["inputs"]["text"] = NEG
    return g


def main():
    dry = "--dry-run" in sys.argv
    briefs = {b["concept_id"]: b for b in forge.read_json(forge.QUEUE / "02-briefs.json", {"briefs": []})["briefs"]
              if b.get("status") == "ready" and b.get("kind") != "fix" and b.get("variants")}
    jobs = []
    for cid, name in PICKS:
        b = briefs[cid]; v = next(x for x in b["variants"] if x["name"] == name)
        for seed in SEEDS:
            for arm in "ABC":
                jobs.append((arm, b, v, seed))
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"{len(jobs)} images -> {OUT}")
    rows = []
    for arm, b, v, seed in jobs:
        g = graph(arm)
        w, h = forge.SIZES[v["aspect"]]
        g["6"]["inputs"]["text"] = forge.final_prompt(b, v)
        g["3"]["inputs"]["seed"] = seed
        g["58"]["inputs"]["width"], g["58"]["inputs"]["height"] = w, h
        g["60"]["inputs"]["filename_prefix"] = f"ab/{arm}"
        stem = f"{arm}-{b['concept_id']}-{v['name']}-{seed}"
        if dry:
            print(" ", stem, {k: g["3"]["inputs"][k] for k in ("steps", "cfg")}, "lora:", g.get("73", {}).get("inputs", {}).get("lora_name", "none"),
                  "neg:", bool(g["7"]["inputs"]["text"])); continue
        t0 = time.time()
        pid = forge.submit(g, f"ab-{uuid.uuid4()}")
        outputs, secs = forge.wait_for(pid, 5400, print)
        f = forge.fetch_images(outputs, OUT, stem)[0]
        rows.append({"arm": arm, "concept_id": b["concept_id"], "keyword": b["keyword"], "variant": v["name"], "lines": v.get("lines"),
                     "style_id": v.get("style_id"), "seed": seed, "seconds": round(time.time() - t0, 1), "file": f.name})
        print(f"  {stem}  {rows[-1]['seconds']}s", flush=True)
        (OUT / "results.json").write_text(json.dumps(rows, indent=1))
    if dry:
        return
    # blind sheets: per brief+seed, the three arms in a shuffled order labelled 1 2 3; the key stays in key.json
    key, rng = {}, random.Random()
    for cid, name in PICKS:
        for seed in SEEDS:
            group = [r for r in rows if r["concept_id"] == cid and r["variant"] == name and r["seed"] == seed]
            rng.shuffle(group)
            sheet = Image.new("RGB", (3 * 700, 760), "white"); d = ImageDraw.Draw(sheet)
            for i, r in enumerate(group):
                im = Image.open(OUT / r["file"]).convert("RGB"); im.thumbnail((690, 690)); sheet.paste(im, (i * 700 + 5, 60))
                d.text((i * 700 + 330, 20), str(i + 1), fill="black")
            sid = f"{cid}-{name}-{seed}"
            sheet.save(OUT / f"sheet-{sid}.jpg", quality=90)
            key[sid] = {str(i + 1): r["arm"] for i, r in enumerate(group)}
    (OUT / "key.json").write_text(json.dumps(key, indent=1))
    print("sheets and key.json written")


if __name__ == "__main__":
    main()
