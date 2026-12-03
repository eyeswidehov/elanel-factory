# Elanel Factory

An unattended AI production pipeline for a one-person print-on-demand business. It researches demand, generates designs, gates them through checks that are written in code, assembles listings, and drafts them to Etsy every night — then stops and waits for a human to approve.

Designed, directed and operated by Erik Hover ([erikhover.com](https://erikhover.com)). Code built AI-assisted with Claude Code under his direction; the rules, the judgment calls and every approval are his. One operator, one machine, no cloud.

*Last updated 2026-12-03 03:00 PST. This file describes the system for readers; the operating document the system actually runs on is `CLAUDE.md`.*

---

## Status (3 Dec 2026)

| | |
|---|---|
| Commits | 68+, Oct 22 – Dec 2, 2026 |
| Tracked files | 344 (189 Python modules, tests, systemd units, config, layouts) |
| Designs generated | 840 — 219 approved, 579 rejected by the operator |
| Listings published | 194 (91 live) |
| Concepts held for trademark review | 112 |
| Nightly run | `foreman.timer`, 02:00, up to 10 new drafts a night |

This is a working system, not a packaged product. It runs on one specific machine for one specific shop; it is public so the design can be read, not so it can be installed.

---

## What happens every night

`agents/foreman.py` runs the cycle on a systemd timer. Every setting is read from `config/factory.yaml`.

1. **Self-check** — services, GPU, Etsy token, stale briefs.
2. **Text window** — load the text model once: SCOUT (if due), WARDEN, briefs.
3. **Image window** — unload text, load the image model once: picture renders, icons, picture sets.
4. **Gates** — LENS (OCR and print gates), dark-garment check, VISION read-back, spell check.
5. **Assembly** — typeset build, cut files, bundles; MOCKUP card, mock-up decks.
6. **Listing** — SCRIBE writes copy; HERALD reconciles Etsy state and drafts up to *N* new listings.
7. **Backup** — restic snapshot to an external SSD, also after any failed step.

Each step has a time limit. A step that overruns is stopped and reported `FAILED`; the night continues. The morning report (`out/reports/latest.md`, also on BENCH) lists **Needs you** first. A phone alert goes out after every real cycle and when one dies.

Only one model is resident at a time. The efficiency measure is GPU-seconds per *approved* design.

---

## The agents

| Agent | Role |
|---|---|
| **FOREMAN** | Orchestrates the nightly cycle; step limits; report; backup |
| **SCOUT** | Etsy demand per keyword, per niche seed file; feeds concepts |
| **WARDEN** | Blocklist (brands, bands, teams); flags, never deletes |
| **TYPESET** | The main design line: words set in real fonts as vector outlines, 18 layout types |
| **FORGE** | Picture designs: brief by the text model, render by ComfyUI; quality settings frozen |
| **PICSET** | Nightly picture sets and bundles; operator keeps or removes on BENCH |
| **LENS / STUDIO** | OCR and print gates; print-ready files (300 DPI, SVG) |
| **VISION** | Multimodal read-back of every design; a missing or repeated word holds it |
| **MOCKUP / MOCKDECK / PRINTDECK** | Listing photo 1, shirt mock-ups from the operator's PSDs, printed-goods decks |
| **SCRIBE** | Listing copy: title rules, tag rules, files block, credit line |
| **HERALD** | Etsy Open API v3: drafts, states, attributes, photos. Never activates, never deletes |
| **Listing rules** | Twelve rules enforced in code: title shape, price ladder, near-duplicate, section, promise words, spelling |
| **Brand boundary** | Two brands, one hard line, enforced in `agents/brand.py` with tests |
| **DROPS** | The second brand's drop line: operator-curated, candidates filled through an MCP connector |
| **REEL / SOCIAL / OUTLETS / HARDGOODS** | Listing videos, post kits, outlet packs, physical listings — built, not yet in the nightly cycle |
| **COMPASS / ALMANAC / MUSE** | Research agents; nothing reaches a word file without operator approval |
| **OFFICE** | Business inbox triage; Gmail drafts only, never sends |
| **JOBS / CONTROLS / DIRECTION / FONTSORT** | BENCH's job runner, switch writer, "what to make" view, font catalog |

---

## Human in the loop

**BENCH** (`bench/`, FastAPI, HTTP Basic auth, home network only) is the operator's control surface: approve / fix / reject with a stated reason, run switches, pictures, spots, fonts, shirts, drops, videos, social, outlets, a floor report and a control page.

Three standing principles:

- **The system drafts.** Nothing activates, deletes, sends or spends without the operator.
- **A reason is code.** When the operator rejects something for a reason, that reason becomes a rule in config or code — never only text handed to the model.
- **The flag is set once.** Product type (`digital`) and brand are decided where a record is born and carried through; no downstream agent re-infers them.

---

## Guardrails that are code, not prompts

- VISION read-back holds any design where a word is missing or printed twice.
- LENS OCR and print gates; dark-garment check for white-on-dark failures; spell check with an operator-edited allow list.
- WARDEN blocklist; a per-brand never-list; trademark holds for operator review.
- Twelve listing rules, including near-duplicate detection against live listings and a fixed price ladder.
- Brand boundary module with tests: the premium brand's artwork is never sold as files; neither brand name appears on a digital design.
- Etsy reached only through the Open API, inside its daily call budget. No scraping — a rule written after scripted page reads tripped bot detection.
- Quality settings for the image model are frozen; a speed change requires a blind A/B judged by the operator.

---

## Stack

| | |
|---|---|
| Machine | GMKtec EVO-X2 — AMD Ryzen AI Max+ 395, 128 GB unified memory, Ubuntu 26.04 |
| Text model | Qwen3.6-35B-A3B (Q8) under `llama-server` (llama.cpp), with a vision projector for read-back |
| Image model | Qwen-Image under ComfyUI, in a container, ROCm |
| Services | systemd user units: `llama-server`, `comfyui`, `bench`, `foreman` (+ timer), `foreman-alert` |
| Backend | Python; FastAPI for BENCH; JSON queue files with locks and crash-safe writes |
| Config | YAML — factory, listing rules, layouts, picture sets, brands, outlets |
| Integrations | Etsy Open API v3 · Kittl (MCP connector) · ntfy · Google OAuth (drafts only) |
| Backup | restic to an external SSD after every cycle; container images and models on schedule |

---

## Operations discipline

- Secrets live in `.env`, loaded through one loader. The AI assistant never opens, prints, copies or commits it; the same for the restic password and OAuth client files. `.env` has never been in this repository's history.
- Every patch is anchor-checked and idempotent, backs up the file first, and must compile afterwards.
- Every record carries its factory and brand. Shared helpers are imported, never copied.
- `CLAUDE.md` is the operating constitution: twelve hard rules, dated decisions with the operator's words, rev-numbered files, and a history archive in `docs/history/`.

---

## Repository map

```
agents/        the agents (one file each) and shared helpers
bench/         BENCH control surface: FastAPI app, auth, pages
config/        factory.yaml, listing rules, brands, picture sets, outlets, typeset pools
layouts/       TYPESET layout definitions (YAML) and their README
seeds/         niche seed keywords and phrase files (the operator's words first, mined second)
fonts/         the typefaces TYPESET sets, one folder each, open licences
catalog/       mock-up scenes and blanks
tools/         operator utilities: backup, password, niche check, patching
systemd/       service and timer units
tests/         test suite
docs/history/  archived CLAUDE.md revisions and earlier roadmaps
CLAUDE.md      the live operating document
```

Not tracked: `.env`, `out/` (renders, reports, backups), `queue/` (records), `refs/` (reference images), model weights, the loose font library.

---

## Before this: Noia (2026)

The factory's predecessor was a 39-module local-first business-operations system — FastAPI, Next.js, PostgreSQL, Telegram capture with local Whisper transcription, Tailscale remote access, nightly encrypted database and repository bundles. Its first phases ran in daily use through summer 2026. The factory replaced it with a narrower goal and a stricter rule set; the specs are archived separately.

---

## Licence

No licence is granted. The code is public to be read. All rights reserved by Erik Hover / Elanel Make & Motion LLC.

---

Erik Hover · [erikhover.com](https://erikhover.com) · erik@erikhover.com
