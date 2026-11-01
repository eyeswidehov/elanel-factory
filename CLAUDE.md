# CLAUDE.md: Elanel Factory (~/elanel-factory on the GMKtec EVO-X2)
# rev2, 2026-11-01 13:20 PST. rev1 was the handoff from the cloud planning chat; rev2 records what the first local session did.
# Keep the file name CLAUDE.md: Claude Code only loads it under that name. Rev and date are tracked in this header.

## Who and what
- Owner: Hov (Erik Hover), Elanel Make & Motion LLC. Ubuntu 26.04, user `ewhov`, repo root `~/elanel-factory`.
- The factory sells digital designs (SVG, PNG, DTF PNG) on Etsy. In-house pressed physical goods come later.
- Goal: run as autonomously as possible, with Hov approving in BENCH only where he chooses to.

## Hard rules (Hov's standing instructions)
1. Verify before stating anything. Base every claim about this box on output you ran here. Base every claim about a third-party system (Etsy API, ComfyUI, llama.cpp, systemd flags) on its primary docs. Never guess flags, paths, formats or URLs.
2. Explain the reasoning, then get Hov's OK before any change that is hard to undo. That includes service units, timers, deleting files, Etsy writes and anything touching `.env`. Reading, listing and dry runs need no OK.
3. Never read, print, copy, commit or archive `.env`. The Etsy keys in it still need rotating; that is owed.
4. The `digital` flag is decided once, by SCOUT, and carried through. Never re-infer the product type downstream.
5. Docs and markdown you write get a date and time in the header. File names follow `name-rev{N}-{YYYY-MM-DD}`, except where a tool needs a fixed name, like this file.
6. Back up a file to `out/` before patching it. Patches are anchor-checked and idempotent, and the file must compile afterwards (`py_compile`). Restore from the backup on failure.
7. Be direct. Hov wants pushback and concrete alternatives, not praise. But "can't" is not the same as "don't": templates, cut files and planners are a vector line (code-authored SVG), not a no.

## Pipeline (verify each against the code before relying on it)
- **SCOUT** `agents/scout.py`: measures Etsy demand per keyword in `seeds/<niche>.txt`. The file name is the niche. Flags: `--dry-run`, `--expand N`. A merge keeps the existing niche, status and digital values.
- **WARDEN** `agents/warden.py`: blocklist (brands, bands, teams). Flags only; never deletes.
- **FORGE** `agents/forge.py`, rev13 (verified 2026-11-01; the cloud patches' rev8–10 never wrote header entries, and rev10/11
  were each used twice, so trust the header from rev11 up):
  - `brief` uses llama-server (Qwen3.6-35B-A3B, :8080). `render` uses ComfyUI (Qwen-Image 2512, :8188). The two never run resident at the same time.
  - finish: `flat` if the keyword has svg, cricut, "cut file" or laser; otherwise `rich`.
  - Style bank: `prompts/styles.yaml` rev5, 84 styles. Usage is tracked in `out/style-usage-<date>.json`.
  - Packs: bundle, pack, clipart, elements, set or collection in the keyword gives `piece_NN` items. 16 pieces for clipart or elements, otherwise 10.
  - Text sources, in order: the concept's `phrases`, then `seeds/phrases/<niche>-phrases.txt`, then a model fallback. `FORGE_TEXT_FALLBACK=none` turns the fallback off.
  - Per-niche taste: `#@styles prefer:` and `#@styles avoid:` lines in the seed file (rev12). Check them with `python3 agents/forge.py styles-check`.
  - Phrase ranking (rev13): keyword words the whole niche shares don't rank; the model sees 24 phrases.
- **Niches** are built and pruned with the project skill `.claude/skills/elanel-niche-builder/`. Read-only checker:
  `tools/niche_check.py <niche>`. Moving concepts between niches: `tools/relabel_niche.py` (dry run unless `--apply`).
  Built 2026-11-01: 1980s, bride, bridal-party, bachelorette, groomsmen, wedding (couple + signage), christmas.
  Still without phrases or taste: digital, hardgoods (both mixed themes: split them), streetwear.
- **Laser investor log** `investor/laser-demand.csv` (`tools/laser_log.py` after every SCOUT run; see `investor/README.md`).
  SCOUT "demand" is favorites/day, never sales.
- **LENS**: OCR and print gates. **STUDIO**: output files. **SCRIBE**: copy. **HERALD**: Etsy drafts.
- **FOREMAN**: systemd timer, currently OFF. **BENCH**: FastAPI on :8000 (`bench/app.py`, `index.html`).
- Queue files:
  - `queue/01-concepts.json` holds `{queue:[...]}`
  - `queue/02-briefs.json` holds `{briefs:[...]}`
  - `queue/03-designs.json` holds `{designs:[...]}`
- ComfyUI runs as `~/.config/systemd/user/comfyui.service` with the known-good flags `--disable-mmap --gpu-only --bf16-vae --disable-dynamic-vram`. `--disable-dynamic-vram` fixed the per-image model reload; it now takes about 66 s per image. Backups of the unit are in `out/units/`.
- Catalog: `catalog/garments.yaml` rev2, `catalog/products.yaml` rev3.
  - The default front `max_in` on the hoodie is null until Hov gives the pocket measurement.
  - Youth print areas are provisional.
  - DTF goes to PillowLA: 22" wide, 12" steps at $5 each, 120" max, 300 dpi PNG, ordered by email.

## FIRST TASK: DONE 2026-11-01 (kept for the record). The repo already had git; .gitignore was extended. Baseline committed 2026-11-01.
Legal-risk rule (Hov, 2026-11-01): don't over-exclude. Only names used as such, full lyric or quote lines, and owners with
documented enforcement (with a source) stay out; short common phrases and Hov's calls go in.
Patches written in the cloud chat, which may or may not be installed. Find each patch file on disk; don't assume where it lives:
- `patch_forge_text.py`: FORGE rev10. Marker: `def text_options(`
- `patch_phrase_names.py`: phrase banks named `<niche>-phrases.txt`. Marker: `-phrases.txt` in forge.py and in `tools/phrase_miner.py`
- `patch_forge_niche_styles.py`: FORGE rev11. Marker: `def niche_style_prefs(`
- `seeds/1980s.txt` rev2: has the `#@styles prefer:` and `#@styles avoid:` lines
- `seeds/phrases/1980s-phrases.txt`: the starter phrase list
- `streetwear.txt`: its 80s lines should be commented out, and those concepts relabelled to niche `1980s`
- `tools/phrase_miner.py` rev2: untested. Dry-run it with `--show` and let Hov judge the output before anything is written.

Then propose `git init` with a `.gitignore` containing `.env`, `out/`, model files, `*.png` renders and `queue/*.lock`, so every later change is a reviewable diff. Do it only with Hov's OK.

## Open ledger, in proposed order. Read the real source before writing any fix.
1. BENCH overwrite race: forge, lens and studio write whole queue files. Switch them to merge-writes.
2. FOREMAN:
   - `TimeoutStartSec=4h`
   - SIGTERM handling
   - stale-lock cleanup
   - a nightly render cap
   - then turn the timer back on, with Hov's OK
3. LENS inline after render. Fail any image with a checkerboard background.
4. `digital` required on every concept. Make the fix cap explicit. Dedupe the decision log.
5. SCOUT `--expand` junk filter: generic terms like svg and "digital download", plus brand terms. (Until then: expand only
   in dry runs; add good finds by hand.)
   Also: SCOUT and WARDEN write 01-concepts.json without the queuefile lock (part of item 1).
6. BENCH:
   - a phrases box on the concept card
   - win-rate tracking per phrase and per style
7. Packs downstream: SCRIBE "bundle" copy, STUDIO pack assembly, contact sheet, ZIP splitting.
8. STUDIO alpha halftone for DTF: 35 lpi, 23.5°, round dot.
9. Phrase lists:
   - sections like `[bride]` and `[groomsmen]` inside a list, with a fit rule
   - a `# no-mining` opt-out
10. Vector line: code-authored SVG templates.
11. Spec rev7, written after the items above land.

## Owed by Hov
- Hoodie pocket measurement
- Cap color combos
- Go-live decision
- Judging renders
- Rotating the Etsy keys
