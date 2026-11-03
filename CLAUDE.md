# CLAUDE.md: Elanel Factory (~/elanel-factory on the GMKtec EVO-X2)
# rev14, 2026-11-03 15:40 PST. Timer on (Hov); SCRIBE rev9 keyword tags; HERALD rev15 file names; stale FOREMAN and FORGE lines corrected.
# rev13, 2026-11-03 PST. Merges cloud rev12 with what the local Code session did and verified 2026-11-01 to 11-03.
# rev13: status marked on every go-live step; local work, rules and Etsy state restored; rev12 claims corrected from the box; OPEN decisions listed; shorter route to the timer (Hov 2026-11-03).
# rev12: premade DTF gang sheets are a PRODUCT (digital PNG sheet + physical printed sheet), built on packs; first item after go-live.
# rev11: audit fixes: 15-concept cap is interim; phrase-miner dry run parked; decision-log dedupe moved onto the path; backlog dormant before timer;
#        rev8/rev9 markers added; .env rule clarified; STUDIO CPU claim marked unverified; phrase banks added to Owed by Hov.
# rev10: quality lock on render settings; render-time drift alarm; pin ComfyUI version.
# rev9: target changed to 70 listings/week; Hov must be able to raise/lower it from the Control page any time.
# rev8: target 49 listings/week drives render count; physical concepts gated out of HERALD for go-live; DTF gang-sheet builder spec parked.
# rev7: thumbnail decided (keep hidden 256 px); morning report location defined (file + BENCH home).
# rev6: 7b hardened after stress test: quick delete + pattern-proposed rules, synonym lists, negative-prompt support to be verified, rule-rot warnings, thumbnail decision owed by Hov.
# rev5: step 7b BENCH Delete with enforced rules (Hov's delete reasons must be enforced in code, never just a note to the model).
# rev4: step 5b BENCH Control page (Hov has no UI to choose what runs, when, how many); approve-rate baseline resets at FORGE rev11.
# rev3: efficiency metrics + campus-ready conventions folded into steps 3-5 (no refactor, no directory moves).
# rev2: open ledger replaced by the GO-LIVE critical path; everything else parked until the factory runs unattended.
# Keep the file name CLAUDE.md: Claude Code only loads it under that name. Rev and date are tracked in this header.

## Who and what
- Owner: Hov (Erik Hover), Elanel Make & Motion LLC. Ubuntu 26.04, user `ewhov`, repo root `~/elanel-factory`.
- The factory sells digital designs (SVG, PNG, DTF PNG) on Etsy. In-house pressed physical goods come later. As of 2026-11-03 no design has produced an SVG (see step 9).
- Goal: run as autonomously as possible, with Hov approving in BENCH only where he chooses to.

## Hard rules (Hov's standing instructions)
1. Verify before stating anything. Base every claim about this box on output you ran here. Base every claim about a third-party system (Etsy API, ComfyUI, llama.cpp, systemd flags) on its primary docs. Never guess flags, paths, formats or URLs. Statements in this file about what is running or installed are claims from when they were written: check the box before relying on them, and check timers and GPU users before any long job.
2. Explain the reasoning, then get Hov's OK before any change that is hard to undo. That includes service units, timers, deleting files, Etsy writes and anything touching `.env`. Reading, listing and dry runs need no OK.
3. You (Claude) never open, print, copy, commit or archive `.env`; the agents' code may load it through its loader. Hov rotated the Etsy secret and re-ran auth 2026-11-03; `herald.py whoami` passed.
4. The `digital` flag is decided once, by SCOUT, and carried through. Never re-infer the product type downstream.
5. Docs and markdown you write get a date and time in the header. File names follow `name-rev{N}-{YYYY-MM-DD}`, except where a tool needs a fixed name, like this file.
6. Back up a file to `out/` before patching it. Patches are anchor-checked and idempotent, and the file must compile afterwards (`py_compile`). Restore from the backup on failure.
7. Be direct. Hov wants pushback and concrete alternatives, not praise. But "can't" is not the same as "don't": templates, cut files and planners are a vector line (code-authored SVG), not a no.
8. Legal risk (Hov, 2026-11-01): don't over-exclude. Only names used as such, full lyric or quote lines, and owners with documented enforcement (with a source) stay out; short common phrases and Hov's calls go in.
9. Git: `queue/` and `out/` are not tracked. Branch, then fast-forward main and delete the branch. Commit and push only when Hov asks.

## Pipeline (verify each against the code before relying on it)
- **SCOUT** `agents/scout.py` rev6: measures Etsy demand per keyword in `seeds/<niche>.txt`. The file name is the niche. Flags: `--dry-run`, `--expand N`. A merge keeps the existing niche, status and digital values. "Demand" is favorites/day, never sales. Digital is checked before `not_mine`.
- **WARDEN** `agents/warden.py` rev2: blocklist (brands, bands, teams). Flags only; never deletes.
- **FORGE** `agents/forge.py` rev17 (brief and render take only digital, non-pack concepts in active niches; `--concept` or `--all` skips that; a phrase can't repeat across variants; a concept's `phrases` override the bank, and `tools/set_card_phrases.py` sets them from bank lines only):
  - `brief` uses llama-server (Qwen3.6-35B-A3B, :8080). `render` uses ComfyUI (Qwen-Image 2512, :8188). The two never run resident at the same time.
  - `render` reads concept status when it starts: rejecting a briefed concept stops its render unless `--concept` or `--all` is used.
  - finish: `flat` if the keyword has svg, cricut, "cut file" or laser; otherwise `rich`.
  - Style bank: `prompts/styles.yaml` rev5, 84 styles. Usage is tracked in `out/style-usage-<date>.json`.
  - Packs: bundle, pack, clipart, elements, set or collection in the keyword gives `piece_NN` items. 16 pieces for clipart or elements, otherwise 10.
  - Text sources, in order: the concept's `phrases`, then `seeds/phrases/<niche>-phrases.txt`, then a model fallback. `FORGE_TEXT_FALLBACK=none` turns the fallback off.
  - Per-niche taste: `#@styles prefer:` and `#@styles avoid:` lines in the seed file. Check them with `python3 agents/forge.py styles-check`.
  - Phrase ranking (rev13): keyword words the whole niche shares don't rank; the model sees 24 phrases.
- **Niches** are built and pruned with the project skill `.claude/skills/elanel-niche-builder/`. Read-only checker: `tools/niche_check.py <niche>`. Moving concepts between niches: `tools/relabel_niche.py` (dry run unless `--apply`). Hov's phrases go above the `# --- mined` line.
  Seed files: 1980s, bachelorette, bridal-party, bride, christmas, dog-mom, groomsmen, hardgoods (no phrases or taste), mama, nurse, streetwear, teacher, wedding, western. `seeds/digital.txt` is gone, but 18 concepts still carry niche `digital`.
- **Laser investor log** `investor/laser-demand.csv`: run `tools/laser_log.py` after every SCOUT run; see `investor/README.md`. FOREMAN runs it after SCOUT.
- **LENS** `agents/lens.py` rev3: OCR and print gates.
- **STUDIO** `agents/studio.py` rev7: output files. Print PNGs carry no DPI metadata (found 2026-11-03).
- **SCRIBE** `agents/scribe.py` rev9: copy and attributes. The tags carry the keyword as sold and without its format word, where they fit 20 characters. The model writes only the opening; a fixed block adds files, measured sizes, delivery, usage and the AI line. Usage and AI wording approved by Hov 2026-11-03 (`USAGE`, `DISCLOSURE`). bundle/pack/set/collection, zip and vector are removed or refused. Pack pieces are held. `--attributes` fills records that have none without touching the copy. Generated copy still needs a person's review: typos, leaked prompt text and details not in the art have passed its checks.
- **HERALD** `agents/herald.py` rev15 (holds every listing that isn't digital; `publish --variant <id>` drafts one; buyer file names are the title's first phrase, before the format word): Etsy drafts; it never activates or deletes a listing. A listing whose design isn't approved is held. `stale` lists drafts for unapproved designs from local files only. Tags and materials go as one comma-separated value (a repeated form field kept only the last value). `attributes [variant_id] [--apply]` sets attributes on existing drafts, dry run unless `--apply`; `attr-cache` refreshes `catalog/etsy-properties-6844.json`.
- **FOREMAN** `agents/foreman.py` rev5 (runs `agents/selfcheck.py` first and `tools/laser_log.py` after SCOUT; cap 5 concepts a night): systemd timer, ON since Hov enabled it 2026-11-03 15:31 PST. `Persistent=true` fired a cycle the moment it was enabled, because runs had been missed while it was off; disabling and re-enabling later will do the same. Linger is off for `ewhov`: logging out stops the timer and kills a running cycle. Any `seeds/*.txt` change triggers a real SCOUT at the next cycle (measured 2026-11-02: 211 of 288 seed keywords would enter the queue).
- **BENCH** v2.12: FastAPI on :8000 (`bench/app.py`, `index.html`). It listens on 0.0.0.0 with no auth. Its reason panels claim to steer SCOUT and teach LENS, but no code reads those logs yet.
- Queue files:
  - `queue/01-concepts.json` holds `{queue:[...]}`
  - `queue/02-briefs.json` holds `{briefs:[...]}`
  - `queue/03-designs.json` holds `{designs:[...]}`
  - `queue/04-files.json` holds `{files:[...]}`
  - `queue/05-listings.json` holds `{listings:[...]}`
  - `queue/07-published.json` holds `{published:[...]}`. There is no 06.
  - 01, 02 and 03 are written through `agents/queuefile.py` (`update_json`, `DesignsWriter`). 04, 05 and 07 are single-writer files without the lock.
- ComfyUI runs as `~/.config/systemd/user/comfyui.service` with the known-good flags `--disable-mmap --gpu-only --bf16-vae --disable-dynamic-vram`. `--disable-dynamic-vram` fixed the per-image model reload. One full overnight run so far, 2026-11-01 22:03 to 11-02 02:02: 114 images, about 118 s each. The 66 s figure is two images in a hand test on 11-01, and no full night has reproduced it. That night ComfyUI logged a load of the 39 GB image model for every image (114 in 114); the hand test logged none after the first image. Cause not yet tested. Backups of the unit are in `out/units/`. The repo's `systemd/comfyui.service` lacks `--disable-dynamic-vram`: never reinstall from it until that is fixed.
- Catalog: `catalog/garments.yaml` rev2, `catalog/products.yaml` rev3, `catalog/etsy-properties-6844.json`.
  - The default front `max_in` on the hoodie is null until Hov gives the pocket measurement.
  - Youth print areas are provisional.
  - DTF goes to PillowLA: 22" wide, 12" steps at $5 each, 120" max, 300 dpi PNG, ordered by email.
- Etsy category 6844 (Clip Art & Image Files): Craft type is marked required and offers 4 values; SCRIBE sets Card making & stationery, Collage, Scrapbooking. Colors are measured by area, so a dark background can win. Canvas length and width stay unset.

## Etsy state, read 2026-11-03 (re-read before relying on it)
- Repaired drafts (new copy, 13 tags, attributes): 4607209231, 4607231574, 4607231700, 4607231796. No listing is active.
- 4607231394: draft for a rejected design, old copy, used for the tag and attribute tests. Keep or delete is Hov's call in Shop Manager.
- 4602172360 and 4600880016: gone from Etsy, but still recorded in `queue/07-published.json`. Hov chose to leave design `2026-10-21-001-wildcard-8618742002285739` out.
- 4453467546: t-shirt draft on Etsy, not in the factory's records. Created about Feb 2026.
- Buyer file names on the repaired drafts still say "png-bundle", and image alt text probably says "Bundle". Fixing file names means deleting and re-uploading them.
- The new-draft path ran live 2026-11-03 with HERALD rev14: draft `4609179394` matched on title, tags, materials, description, price, images, files and attributes.

## FIRST TASK: DONE 2026-11-01 (kept for the record)
All markers verified present: FORGE `def pick_styles(`, `def is_pack(`, `def text_options(`, `def niche_style_prefs(`; `-phrases.txt` in forge.py and `tools/phrase_miner.py`; `seeds/1980s.txt` has its taste lines; streetwear rebuilt 2026-11-01. The repo already had git; `.gitignore` extended; private remote `eyeswidehov/elanel-factory`. Do not repeat this task.
`tools/phrase_miner.py` rev2: do NOT run it (PARKED; it uses the GPU and the Etsy API). It ran once as `--dry-run --show` on 2026-11-01, before it was parked, and wrote nothing.

## GO-LIVE CRITICAL PATH. Nothing from PARKED until step 9 is done.
Shorter route (Hov 2026-11-03): the timer goes on after steps 3, 4, 8, 9 and 10. Steps 5, 5a, 5b, 6, 7 and 7b follow it, in order, while the factory runs. Until step 7, checkerboards are caught by Hov in BENCH.
"Up and running" = a nightly cycle completes unattended, Hov approves in BENCH, approved digital designs become Etsy drafts, Hov publishes.
1. DONE 2026-11-01. Install-state check + git.
2. DONE 2026-11-01 (`83b563c`). Merge-write helper: forge render, lens, studio re-read queue/03-designs.json right before writing and replace only their own records by variant_id. Lives in `agents/queuefile.py`.
3. DONE 2026-11-03 (FOREMAN rev3-5, unit rev2). TimeoutStartSec=8h; SIGTERM reaches `finally`; PID-aware lock; step status from the counts in each agent's "done" line (new status PARTIAL). Cap 5 concepts a night: 40 images, about 80 min at 118 s. The cap was 15 (Hov, 10-31), about 120 images; 5b replaces it with the derived number.
4. DONE 2026-11-03 (`agents/selfcheck.py`). Before each cycle: llama and ComfyUI answer; every concept has `digital`; every #@styles id exists; no other cycle holds the lock; Etsy accepts the token (one retry); 20 GB free. Approved concepts in inactive niches are noted, not failed (OPEN 3). Fail = cycle doesn't start, report says why. Writes out/status/selfcheck.json and heads the report.
5. NOT STARTED. Status file per agent: out/status/<agent>.json {factory: "elanel-etsy", agent, state, last_run, started, finished, seconds, gpu_seconds, accomplished, lacking, errors, needs_you}. FOREMAN report is built from these (the BENCH floor reads them later).
5a. PARTLY DONE: FOREMAN writes out/reports/foreman-<date>.md and latest.md from `finally`, including interrupted cycles. LEFT: Morning report: FOREMAN writes out/reports/report-<YYYY-MM-DD>.md at the end of EVERY cycle, including failed and killed ones
    (a `finally` + SIGTERM handler), built from out/status/*.json. BENCH home shows the latest report at the top, with "Needs you" first.
    Sections: Needs you; selfcheck; per agent accomplished/lacking/errors; GPU-seconds per approved design (7 nights); rules added/blocked; config used.
5b. NOT STARTED. Decision-log reducer first: last verdict per variant from out/design-decisions.jsonl (it holds ~5x autosave repeats; 4.84x measured 2026-11-03); every approve rate,
    pattern proposal and the renders-per-night formula read the reduced view, never the raw log.
    BENCH Control page + config/factory.yaml (the one file FOREMAN reads for every run setting; nothing hard-coded):
    MAIN SETTING: listings wanted per week (Hov: 70 = 10/day as of 2026-11-03), editable by Hov from the Control page at any time, takes effect
      the next cycle; split by type (digital 70 / physical 0 at go-live). FOREMAN derives renders per night
      = daily target / trailing approve rate (min 7-day window; floor/ceiling in config), selects concepts by their existing `digital` flag (never re-inferred);
    per niche: on/off, concepts per night, variants per concept, seeds per variant, packs on/off;
    schedule: start time, nights on/off; GPU budget (GPU-seconds per night);
    buttons: Run now (scout dry run / brief / render / lens / studio / herald), each taking the GPU lock and refusing politely if busy;
    live view: current step, queue counts, last report, selfcheck result. Every change writes config with who/when; FOREMAN logs the config it ran with.
    BENCH has no auth on 0.0.0.0 today (OPEN 5).
6. NOT STARTED. `digital` required (helper that raises; 30 `.get("digital", True)` sites as of 2026-11-03, re-grep to confirm; 0 of 151 concepts lack it). Fix cap: lineage depth >= 2 -> fix_exhausted, listed under "Needs you".
7. NOT STARTED. LENS inline in render; text fail -> one auto reseed_text; checkerboard background -> fail. BENCH hides renders without a LENS record.
7b. NOT STARTED. BENCH Delete (separate from Reject). Hov's reason must be enforced in code, never only fed to the model as text.
    - Delete removes the image files (render, press copy, STUDIO outputs) and the card from BENCH for good. A text tombstone stays in out/deleted.jsonl
      (variant_id, concept, niche, style_id, phrase, prompt, seed, reason, scope, who, when) so the lesson survives the file.
    - Delete takes an optional SCOPE (default: this design only):
        this design only        -> tombstone only
        this concept            -> concept status `deleted`; SCOUT KEEP_ON_MERGE keeps it, so it is never re-added
        this style in this niche-> add style_id to `#@styles avoid:` in seeds/<niche>.txt
        this phrase             -> add to a per-niche banned phrase list; text_options never offers it
        this subject/motif/word -> add to config/rules.yaml banned_terms (niche or global); FORGE's brief validator REJECTS any brief containing it
        other (free text)       -> stored in seeds/lessons/<niche>.txt, injected into every brief for that niche, AND listed in the morning report
                                   until Hov converts it to one of the enforceable scopes or dismisses it
    - BENCH shows the exact rule before Hov confirms. A Rules page lists every rule, its source deletes, and an undo.
    - Speed: Delete = one tap + a reason chip; scope is optional (default: this design). Judging must not slow down.
    - Pattern proposals (nightly, deterministic): >= 3 deletes sharing a style+niche, phrase, or term -> proposed rule in the morning report and BENCH,
      one tap to accept. Explicit scope at delete time is for when Hov already knows; patterns catch the rest.
    - banned_terms carry a synonym list (model-drafted once, Hov-approved): "skull" also blocks skeleton/cranium. Enforcement is on the brief and prompt;
      it cannot guarantee what the image model draws. Pixel-level checks wait for the taste pre-sort (CLIP).
    - VERIFIED 2026-11-03: no working negative prompt. The graph has a negative node (7, empty), but CFG is 1 and ComfyUI drops the negative at CFG 1
      (`comfy/samplers.py:610`), and the quality lock freezes CFG. Banned terms are enforced by the brief validator only.
    - Rule rot: report flags rules that blocked nothing in 60 days and rules blocking > 25% of a niche's briefs.
    - DECIDED by Hov 2026-11-03: keep a hidden 256 px thumbnail per deleted design in out/sorter/deleted/ (never shown in BENCH, never listed, never
      uploaded) as a negative example for the taste pre-sort. Everything else is deleted.
8. DONE 2026-11-03. Packs and physical stop at designs: FORGE rev16 doesn't brief or render them, SCRIBE rev7 holds pack pieces, HERALD rev13 holds anything not digital.
   Render queue read 2026-11-03: 68 unrendered ready briefs, 30 listable (120 variants; Christmas 15). Held: 26 physical, 6 pack, 13 inactive niche (a brief can have more than one reason).
   2 approved designs sit on physical concepts; they get files and copy but no draft.
9. MOSTLY DONE 2026-11-03, PNG-only (OPEN 2). Gated render, LENS, STUDIO, SCRIBE and HERALD all ran by hand. Draft `4609179394` (raccoon, Most Likely To Burn the Cookies) read back from Etsy and matched. NOT run: a real SCOUT; the first timer cycle does that.
   Before the timer goes on (Hov 2026-10-31): the pre-style-bank backlog and the 11 old fix re-briefs are set dormant, not rendered. DONE: the 11 are `dormant_prestyle`; 23 unstyled ready briefs were all already rendered, so they queue nothing.
   Timer on 2026-11-03 15:31 (Hov), first cycle started at once. Now 3 watched nights, then 14 unattended nights (OPEN 4).
10. DONE 2026-11-03 for the secret and tokens; see Owed by Hov for what's left. Publishing and go-live are Hov's decisions.

## OPEN: decisions for Hov (only items marked DECIDED are decided)
1. DECIDED by Hov 2026-11-03: render alarm at median > 150 s, chosen to catch the old slowdown if it returns (120 s and 180 s were considered the same day). The one full night so far ran about 118 s. For reference, before the --disable-dynamic-vram fix, 2048 px renders had medians of 175-194 s on their busiest days, and the chat's before/after measured 158-162 s. Still open: the 66 s came from two hand-test images, and that night logged a model load on every image, which the "any model reload" alarm would flag every time.
2. DECIDED 2026-11-03 with the shorter route: step 9 runs PNG-only and SVG moves to the vector line. Every trace so far ran 1938-2380 paths against a budget of 150.
3. DECIDED by Hov 2026-11-03: an active niche has both a seed file and a phrases file. 30 approved concepts fall outside that today (digital 16, default 6, hardgoods 6, car-culture 1, dark-aesthetic 1). What happens to those 30 is still open: relabel, reject, or give the niche its files. Until then the selfcheck lists them and FORGE doesn't render them; they don't stop the cycle.
4. DECIDED by Hov 2026-11-03: approved drafts may go live during the watched nights, but only once the listing data is tuned and each listing has more images (mock-ups on a t-shirt, mug, tumbler, a model wearing the shirt). How the mock-ups are made is still open. Context: 3 + 14 nights from a timer start a week from now ends about Nov 27; the seed file's note puts the end of digital buying about Dec 15.
5. DEFERRED by Hov 2026-11-03: no BENCH login for now; getting the factory running comes first. BENCH and llama-server stay open on the home network. Raise it again before Run now and permanent Delete are built (5b, 7b).
6. DECIDED 2026-11-03 with the shorter route: shared helpers stay in `agents/` (`queuefile.py`, `selfcheck.py`); no `lib/`. One `.env` loader is still owed: identical copies in forge, foreman, scribe and phrase_miner, plus separate code in scout, herald and color_probe.
7. DECIDED 2026-11-03 with the shorter route: `--expand` in dry runs only (as the niche-builder skill does); add good finds by hand. It never goes in a real run.

## EFFICIENCY (measure first; change nothing for speed without a before/after number)
- The KPI is GPU-seconds per APPROVED design (approved = Hov's BENCH verdict), not seconds per render.
- Baseline resets at FORGE rev11 (style bank + phrase banks + niche taste). Deduped log 2026-11-03, last verdict per variant: unstyled before 10-31 5.8% approved (13/225); styled from 10-31 45.7% (16/35). The old rate must not be used to judge the current pipeline.
- Seed/variant/style cuts need >= 20 deduped verdicts per style or niche before acting.
- Log per stage: wall time, GPU time, model load/unload time, tokens in/out (llama-server), renders, approvals. FOREMAN report shows last 7 nights.
- One text window and one image window per night, each model loaded once; never alternate models per concept.
- LENS is CPU work (10-31 audit); STUDIO's code shows no GPU use, but neither was measured: confirm before overlapping it. Run CPU work while ComfyUI renders, not after; measure render time before and after.
- Seeds per variant and variants per concept become numbers set from approve-rate data per style/niche, not fixed at 2 and 4.

- QUALITY LOCK: model, resolution (2048 / 1536x2048), sampler, steps, CFG and precision are frozen. A speed change that touches any of them needs a
  side-by-side A/B (same briefs, same seeds) judged by Hov before it is adopted. Speed work may only remove waste (reloads, idle time, wasted renders).
- Render-time alarm: every render logs seconds + whether the model was already loaded. Report shows median and slowest per night; median > 150 s
  (Hov 2026-11-03) or any model reload mid-window -> "Needs you".
- Pin the ComfyUI and comfy-aimdo versions (running 2026-11-03: ComfyUI 0.31.0, comfy-aimdo 0.4.13; not pinned); ComfyUI calls --disable-dynamic-vram a temporary workaround, so an update can bring the reload back.
  Re-measure after any update before the timer runs again.

## CAMPUS-READY CONVENTIONS (cheap now, expensive later; no directory moves)
- Every status record, report line and queue record written from now on carries `factory`.
- Shared helpers (merge_write, write_status, selfcheck, gpu lock) live in `agents/`, imported by agents. Never copy-paste a helper into a second agent. (OPEN 6)
- The GPU is taken through one lock/queue with an owner and a budget in GPU-seconds per night, not by "render window" timing. Later factories request time from it.
- Secrets only in `.env`, read through one loader; no agent reads another factory's keys. (OPEN 6)
- Do not build multi-factory scheduling, a campus UI or a second factory before step 9 passes.

## PARKED (do not start before step 9 passes)
FIRST AFTER GO-LIVE: premade DTF gang sheets as products (Hov 2026-11-03), built on the pack pipeline: a themed pack (12-16 pieces, ~11" each)
  laid out on one sheet by the gang-sheet builder below. FORGE makes 16 pieces only for clipart or elements, otherwise 10: resolve this when building.
  Two listing types, each decided by SCOUT's `digital` flag per keyword like everything else:
  - digital: the 300 dpi sheet PNG (22x60 = 6600x18000 px) sold as a download for buyers who order their own DTF prints. Demand UNMEASURED:
    Etsy page-1 checks 2026-11-03 found templates ($1.99) and build services, no clear premade PNG sheets. SCOUT dry run decides.
    HERALD skips files over 20 MB, and a sheet this size may exceed that (estimate, untested).
  - physical: the printed sheet shipped. Market 2026-11-03: themed 22x60 premade sheets $17-28 (Christmas, Halloween, fall, Christian, patriotic).
    MARGIN RISK: PillowLA at $5 per 12" = $25 for 22x60 before shipping and fees, at or above market price. Do not list physical sheets until
    unit cost (PillowLA quote or in-house printer) leaves a margin Hov approves.
DTF gang sheets (physical line; only needed once physical orders exist). Supplier PillowLA: 22" wide, 12" steps at $5, max 120", PNG 300 dpi, ordered by email.
  Builder: approved designs at their print size (catalog print areas) -> alpha halftone (tools: dtf_halftone.py, 35 lpi, 23.5 deg, round) -> pack onto 22" width,
  sheet length rounded up to the next 12" step, <= 120", fixed spacing -> sheet PNG 300 dpi + a cost line + an email draft to PillowLA that Hov sends.
  Verify PillowLA's current spacing/margin/file rules with them before building.
phrase miner rev2 (hand-written banks for now), BENCH phrases box, win-rate tracking, BENCH posting once per verdict (the reducer in 5b covers analysis), SCOUT --expand filter (just don't use --expand; OPEN 7), SCRIBE/STUDIO packs, DTF halftone, vector line, physical line, BENCH animated floor, other factories, spec rev7.
Also from the old ledger: phrase-list sections like `[bride]` with a fit rule, and a `# no-mining` opt-out.
From the cloud chat, missing from rev12 (added 2026-11-03):
- Custom listings, manual fulfillment (Hov): a `custom` flag carried like `digital`; HERALD adds personalization questions; Hov places the names himself. Etsy API: POST /shops/{shop_id}/listings/{listing_id}/personalization (re-verify before building). Keep a proof step for free-text orders. The chat proposed automating a template family above 15 orders a week for two weeks; Hov hasn't confirmed that number.
- Manual concept entry: `seeds/manual.txt` or an add-concept box on BENCH, for ideas with no search volume.
- Listing mock-ups: composites from photos of the actual blanks, using the catalog's placement numbers (blocked on the photos). Placeit by hand for top listings only: no API, and its terms bar robots and bulk-download scripts.
- Mock-up packs as a product (Hov: male and female models, his style numbers). Own photos or disclosed AI people; never Placeit mock-ups, whose license bars resale as stock.
- Vehicle names: original car art is fine; model names in titles and tags are the takedown risk. WARDEN flags them and Hov decides.

## Owed by Hov
- Hoodie pocket measurement
- Cap color combos
- Go-live decision
- Judging renders
- A phrase bank (seeds/phrases/<niche>-phrases.txt) for each niche that goes live, or an explicit OK for model text in that niche
- Etsy: delete the old shared secret if it's still listed. USPTO key: nothing in the code uses it; Hov is leaving it for now (2026-11-03).
- Draft 4607231394: delete or keep. Draft 4453467546: whose is it?
- Linger: `loginctl enable-linger ewhov`, so the timer survives logout and reboot
- `ETSY_TAXONOMY_PHYSICAL`: only when the physical line starts
