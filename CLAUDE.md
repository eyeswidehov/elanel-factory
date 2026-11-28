# CLAUDE.md: Elanel Factory (~/elanel-factory on the GMKtec EVO-X2)
# rev154, 2026-11-12 23:00 PST. Rewritten as CURRENT STATE ONLY (Hov: "yes rewrite it"). Everything before this, with every dated decision,
# Hov's quotes and the reasons, is in docs/history/claude-md-rev153-2026-11-12.md (the old file, whole). Look there for "why"; trust this file
# and the box for "what is". New entries: change the section they belong to; put one dated line in "Recent changes"; move lines older than
# about two weeks to the history file. Keep the file name CLAUDE.md: Claude Code only loads it under that name.

## Who and what
- Owner: Hov (Erik Hover), Elanel Make & Motion LLC. Ubuntu 26.04, user `ewhov`, repo root `~/elanel-factory`. Shop name on listings: EwDsgnCo.
- The factory sells digital designs (SVG, PNG, DTF PNG) on Etsy; made-to-order shirts (hardgoods) are being built. Goal: run unattended,
  Hov approving in BENCH only where he chooses.
- DIRECTION (Hov 2026-11-11): "I also want this to be something that can create really amazing, viral and noteworthy designs for any niche.
  my style is streetwear, so even if the niche is valentines day, i still kind of want a streetwear look to it. and that does not need to be
  taken as the end all be all either." A niche gives the words and subjects; the look is a separate choice, streetwear by default.
- REFERENCES (Hov 2026-11-11: "i feel like you have been stuck on the ones you like and then blow off the rest of them"): every image in refs/
  is looked at and either built from or skipped with Hov's OK, said out loud. The register is config/reference-register.json (Build/Skip on
  BENCH /control). Hov finds Claude-invented layouts and phrases sub-par: work from his references and his words.
- Hov 2026-11-11: "i am not here to watch you optimize a feature": fix what blocks the unattended nightly run before polishing.

## Hard rules (Hov's standing instructions)
1. Verify before stating anything. Base every claim about this box on output you ran here, and every claim about a third-party system
   (Etsy API, ComfyUI, llama.cpp, systemd) on its primary docs. Never guess flags, paths, formats or URLs. Statements in this file are
   claims from when they were written: check the box before relying on them, and check timers and GPU users before any long job.
2. Explain the reasoning, then get Hov's OK before any change that is hard to undo: service units, timers, deleting files, Etsy writes,
   anything touching `.env`. Reading, listing and dry runs need no OK. (2026-11-12: `herald.py publish` has NO dry run; it refuses the flag
   since rev34. Know a command's dry-run flag exists before using it.)
3. You (Claude) never open, print, copy, commit or archive `.env`; the agents' code may load it through its loader. Same for
   ~/.config/restic/elanel-factory.pass, ~/.config/elanel-factory/bench-auth, google-client.json and google-<account>.json.
4. The `digital` flag is decided once, by SCOUT, and carried through. Never re-infer the product type downstream.
5. Docs and markdown you write get a date and time in the header. File names follow `name-rev{N}-{YYYY-MM-DD}`, except where a tool needs
   a fixed name.
6. Back up a file to `out/` before patching it. Patches are anchor-checked and idempotent, and the file must compile afterwards
   (`py_compile`). Restore from the backup on failure.
7. Be direct. Hov wants pushback and concrete alternatives, not praise. "Can't" is not "don't": templates, cut files and planners are a
   vector line (code-authored SVG), not a no.
8. Legal risk (Hov 2026-11-01, loosened 2026-11-05): don't over-exclude and stop raising copyright caveats. Only names used as such, full
   lyric or quote lines, and owners with documented enforcement (with a source) stay out. Any font may be used.
9. Git: `queue/` and `out/` are not tracked. Branch, then fast-forward main and delete the branch. Commit and push only when Hov asks.
10. Never scrape etsy.com pages: no fetch, requests or curl loops over listing or shop pages, by hand or in code. Etsy is reached only
    through the Open API v3 with the shop's token. (2026-11-06 scripted page reads tripped Etsy's bot detection.) www.etsy.com answers 403
    to Claude's built-in browser, so Hov reads Etsy pages himself; openapi.etsy.com works. Reddit is blocked in the browser pane.
11. Claude may browse the web with Hov's permission (Hov 2026-11-09: "don't ever forget"; "the guessing thing that you do is
    unacceptable"). Before stating what a page or outside system says, open it and read it. If a fetch fails, open it in the built-in
    browser before saying it can't be read. If it truly can't be checked, say "I don't know". One page at a time by hand is within rule 10.
12. Never publish to the Kittl community (publishing assigns all rights to Kittl).

## Machine and services (check with systemctl before relying on this)
- GPU work: one model resident at a time. Text: llama-server (Qwen3.6-35B-A3B Q8_0, 127.0.0.1:8080, with the vision projector
  ~/models/mmproj-Qwen3.6-35B-A3B-F16.gguf; unit systemd/llama-server.service rev3). Image: ComfyUI 0.31.0 (Qwen-Image 2512, :8188; unit
  rev4, flags `--disable-mmap --gpu-only --bf16-vae --disable-dynamic-vram --cache-classic`, env HSA_TOOLS_DISABLE_REGISTER=1 against an
  idle CPU spin). Both units stop the server inside its container (TERM, 30 s, KILL). Unit backups in out/units/.
- FOREMAN's image window frees the text model first and force-stops a hung llama-server (`pgrep -x llama-server`); typeset `icons` refuses
  to start while one runs. Never load both models together (2026-11-06 the kernel OOM-killed ComfyUI).
- BENCH: FastAPI on :8000 (bench/app.py v2.24, bench/hub.py rev2), every route but /api/health behind HTTP Basic (bench/auth.py; Hov sets
  the password with tools/bench_password.py; plain HTTP, home network only). Restart `bench.service` after changing app.py or hub.py;
  static .html changes are live.
- foreman.timer: ON, nightly 02:00 (RandomizedDelaySec), Persistent=true (re-enabling fires a missed cycle at once). Linger is OFF: logging
  out stops the timer; Hov runs `sudo loginctl enable-linger ewhov` to change that.
- Phone alerts: agents/notify.py to ntfy after every real cycle and when one dies (foreman-alert.service); counts and step names only.
- Etsy API: 10,000 calls a day for the shop (a read-back costs about 3 calls a listing). The token has no `listings_d` scope, so deleting a
  listing is Hov's job in Shop Manager. "How is this digital content created?" (With an AI generator) has no API field: Hov sets it by hand
  on every draft before publishing; FOREMAN's report lists the drafts.

## The nightly cycle (agents/foreman.py rev31; every setting is read from config/factory.yaml `nightly:`)
Order: selfcheck; text window (SCOUT if due, WARDEN, FORGE brief if picture_line, typeset brief); image window (FORGE render if
picture_line, typeset icons, PICSET render); LENS; STUDIO files if picture_line; typeset build, cut, queue, bundle; PICSET prepare and
build; MOCKUP card; MOCKDECK deck; PRINTDECK deck; VISION check (new reads of pending and approved designs); SCRIBE; HERALD states; HERALD
publish --max N if auto_draft; stats on Sundays; backup at the end (`tools/backup.py run --auto`, also after a failed step).
Each step has a time limit (`step_limit_minutes`); a step over it is stopped and reported FAILED, the night goes on.
Report: out/reports/latest.md and BENCH /floor, "Needs you" first. A dry run (`foreman.py run --dry-run`) writes dry-<date>.md.
Settings as of 2026-11-12 (Hov changes them on BENCH /control):
- `picture_line` false (no FORGE pictures, no STUDIO files); `picture_sets` true (PICSET draws for the sets not in `sets_off`);
- typeset: `typeset` on, `typeset_per_night` 6 (per-niche counts in `typeset_per_niche`), `typeset_niches_off` [christmas, valentines,
  western], so streetwear only; `typeset_only {niche, cycle}` forces one niche for one night; the rotation otherwise takes the niche whose
  newest batch is oldest;
- `vision` true; `auto_draft` true with `max_new_drafts_per_night` 10 (oldest ready approved listing first);
- `scout.enabled` true (released 2026-11-12, Hov: "turn scout on the next run"; a seed-file change makes it due).
- `research.enabled` false and `assistants.enabled` false (nothing of COMPASS/ALMANAC/MUSE or OFFICE runs at night).

## Agents (rev = what the file says; read its header for detail)
- SCOUT agents/scout.py rev8: Etsy demand per keyword in seeds/<niche>.txt (the file name is the niche); "demand" is favorites a day,
  never sales. A full run reads every seed keyword against the shared daily limit, and the same API key runs HERALD: an Etsy objection
  would put the whole connection at stake (Claude's warning, given). Run tools/laser_log.py after every SCOUT run (FOREMAN does).
  Seed files: 1980s, bachelorette, bridal-party, bride, christmas, dog-mom, groomsmen, hardgoods, mama, nurse, streetwear, teacher, wedding,
  western. Niches are built and pruned with the project skill .claude/skills/elanel-niche-builder/ (tools/niche_check.py). Hov's phrases go
  above the `# --- mined` line.
- WARDEN agents/warden.py rev2: blocklist (brands, bands, teams); flags only.
- FORGE agents/forge.py rev22: picture designs (brief by the text model, render by ComfyUI, style bank prompts/styles.yaml). OFF at night
  (picture_line false). Quality lock: model, resolution, sampler, steps, CFG and precision are frozen (Lightning 4-step, CFG 1); a speed
  change needs a blind A/B judged by Hov. CFG 1 means no negative prompt works. Cut files off (`FORGE_CUT_FILES=on` brings back flat).
- TYPESET agents/typeset.py rev4u: the main design line. Code sets words in real fonts as outlines; the image model draws only single
  pictures. Layouts are files in layouts/*.yaml (format and step kinds in layouts/README.md; `typeset.py check` validates them). Layouts:
  sign, crest, poster, frame, stack, hero, statement, overlap, gothic, wordmark, headline (on request, `nightly: false`), bubble, echo,
  neon (1980s), poster_brush, varsity, varsity_worn, tallbubble. Commands: brief, icons, build, cut, check, queue, bundle, sets, clipart.
  Word files seeds/typeset/<niche>.txt (christmas, western, valentines: themes; streetwear: pools of statements, sublines, micro text,
  titles); config/typeset-pools.yaml holds the open streetwear colorways (Hov's 5 picks plus generated ones that clear a contrast bar) and
  `look:` (theme niches get a streetwear share; western 0). Text warp (rev4u, agents/textwarp.py): the `warp` step stretches one word to
  fill a shape (wedge, perspective, arch, valley, bulge, squeeze, flag, rise), still vector; no layout uses it yet.
  Streetwear designs are six files (back print, front chest print, each also in the dark-shirt ink). Frame designs are sets (design + 5
  illustrations). Fonts: FACES in typeset.py, each in its own folder under fonts/ with its licence.
- PICSET agents/picset.py rev4 (rev4: `remove(key)` / `restore(key)`: a picture Hov removes on BENCH /pictures or /spots is renamed .rejected.png, so it leaves Pictures, Spots, bundles and pairing and is not redrawn; log out/picset/removed.jsonl) + config/picture-sets.yaml: nightly pictures per set (6 a set), bundles of 8 new pictures; sets with
  `approve: true` are used only after Hov keeps a picture on BENCH /pictures (config/picture-picks.json). agents/pairing.py pairs kept
  pictures with statements by mood (config/statement-moods.yaml). agents/defringe.py cleans splatter art; Hov's hand taps on BENCH /spots.
- LENS agents/lens.py rev3: OCR and print gates. STUDIO agents/studio.py rev13: files for picture designs (remove_paper, print SVG, 300 DPI).
- Dark-background check agents/darkcheck.py rev2: a file that would show white on a dark shirt is held until `studio.py dark-ok`.
- VISION agents/vision.py rev3 + agents/visionhold.py: the text model reads each design back; FAIL (a word missing or repeated) is held
  from new drafts until `vision.py ok <variant>`. Spell check agents/spellcheck.py (+ config/spell-allow.txt, Hov edits) is listing rule
  R12 and MUSE's filter.
- MOCKUP agents/mockup.py rev7: the preview card (listing photo 1, safe zone for Etsy's crops). MOCKDECK agents/mockdeck.py rev4: shirt
  mock-ups from Hov's PSDs and photos (catalog/blanks/, mock_scenes.yaml), color chosen by a contrast check. PRINTDECK rev3: printed-goods
  mock-ups for sets and bundles ("digital files only, nothing shipped"). Bare-design photos carry the protective band.
- SCRIBE agents/scribe.py rev21: listing copy. Titles from agents/titlerules.py, tags from agents/tagrules.py (config/tag-phrases.yaml), a
  fixed files block from the measured files, the credit line from config. A model error skips that listing.
- HERALD agents/herald.py rev35: Etsy drafts; never activates or deletes. Holds: not approved, not digital, the listing rules, dark check,
  vision FAIL, files newer than the copy. Commands: publish [--variant] [--max], states, update, attributes, sections, live-photos,
  band-photos, whoami, auth, stats. `publish` refuses --dry-run (it has none).
- Listing rules agents/listing_rules.py rev6, config `listing_rules:` (credit, title limits, price ladder, sections, promise words): R1
  format word, R2 title shape, R3 ladder, R5 credit, R6 what-you-get, R7 near-duplicate of a live listing, R8 section, R9 promises,
  R12 spelling. Ladder: 1 design 3.50, 2-3 6.00, 4-6 8.00, 7-12 11.00, 13-25 15.00, 26-150 25.00.
- REEL agents/reel.py rev1: listing videos (square and vertical) from the design's own files; `reel.py etsy --apply` is written, never run.
- SOCIAL agents/social.py rev1: post kits for active listings in queue/12-social.json; publishes nothing (no platform connected).
- OUTLETS agents/outlets.py rev1 + config/outlets.yaml (56 marketplaces, Claude's verdicts from research): upload packs for outlets Hov
  marks Want; only Etsy is live.
- HARDGOODS agents/hardgoods.py rev2 + config/hardgoods.yaml: Hov picks Crewneck or Tee on BENCH /shirts (rev2: Clear takes an unpicked design off the list, `cleared` in config/hardgoods-picks.json; Cleared tab puts it back); builds a physical listing record
  in queue/12-hardgoods.json (crewneck 39.99 free shipping; tee 25.99 + 5.50 shipping). Etsy needs a real photo of a made item first
  (`needs_photo`). Not sent to Etsy: HERALD does not handle these yet.
- Research: COMPASS (brief, rank), ALMANAC (Wikipedia + pageviews, Hov's finds in research/inbox/<niche>-*.txt), MUSE (ideas in word-file
  shapes; nothing reaches a word file until Hov approves). agents/ideas.py: the "Turn finds into ideas" job. No Etsy calls.
- OFFICE agents/office.py rev2 + desk.py + google_auth.py: business inbox triage and Gmail DRAFTS only (never sends). Waits on Hov's
  Google setup. AIDE (personal) not built.
- DROPS agents/drops.py rev6 + config/ewhaus.yaml + BENCH /drops (ewhaus palette) + ewhaus/README.md: the ewhaus drop line. A drop = 12 pieces, one
  niche (festival, western-glam, source, action-sports, conviction), one story. Hov adds candidates (CLI or upload), keeps/kills with notes (12 kept at
  most), sets each kept piece's print spec (location + inches), and `export` makes DTF PNGs (trimmed, 300 DPI, transparent; flags soft sources).
  Records queue/20-drops.json, files out/ewhaus/drops/, words ewhaus/words/<drop>.txt. Every record `brand: ewhaus`; a piece whose OCR reads
  EwDsgnCo is held. Not in the nightly cycle, no Etsy, no GPU. `release` only marks a date. Candidates (rev6, 2026-11-28): Hov asks on /drops ("Ask for candidates": ticked references, his words, what he wants, 1-4); the request waits in the drop's record until a Claude session makes the images through the Kittl connector (the box cannot reach Kittl) and adds them as pieces: `drops.py requests` (what waits, with reference files, notes, takes, brief), `drops.py fill <drop> <request> <images> --model --tokens --prompt`, `cancel`. Words on a piece are only Hov's (empty = a picture with no words). Tell Hov the token cost before generating; no print size limit (Hov 2026-11-27: "it really does not matter because i can do multiple pressings"); config keeps the facts: press 15.5 x 23.5 in, DTF film 22 in wide, any length; per-location max sizes are null. rev5: `production(print)` says when a print takes more than one pressing or transfer (shown beside the spec on /drops and in the CLI; information only, never a hold).
  Never-list (rev3): config `never:` holds Hov-approved rules and banned words; a piece whose words or OCR carry one is held until `drops.py allow`.
  References (rev4, 2026-11-27): a pinboard on each drop, apart from the pieces: an image, a note (what Hov likes) and checkboxes for what to take
  (config `ref_takes`: layout, type, color, picture style, mood). Never printed, judged, held or counted in the 12; nothing is made from them yet.
  `drops.py ref`, `toref` (a piece that was really a reference); removed references move to the drop's removed/ folder.
  Niche briefs (rev2): what each niche means in Hov's words, ewhaus/niches/<niche>.json, 8 fields from `brief_questions` in config/ewhaus.yaml;
  a form and an Interview button (fixed script, no model) on /drops; a new niche is made by its first brief. Claude never writes a brief's
  content: it interviews Hov and saves his answers. Conviction is 4 of 8 answered; the other four are empty (2026-11-15). First drop (2026-11-16): 2026-11-16-not-everything-is-as-it-seems, conviction, 0 pieces, 4 references.
- JOBS agents/jobs.py rev2: named jobs BENCH can start, stop, halt; one at a time; never beside a nightly cycle. "Run a cycle now" starts
  foreman.service on demand (refused while a cycle or job runs).
- CONTROLS agents/controls.py rev1 + DIRECTION agents/direction.py rev1: BENCH /control writes only the listed switches (line edit keeps
  comments, backups in out/control/backups/, log out/control/changes.jsonl) and the timer; "What to make" shows words, refs, finds, ideas,
  shop numbers per niche.
- FONTSORT agents/fontsort.py rev1 + BENCH /fonts: since 2026-11-12 only Hov's 27 kept loose font families remain (catalog
  out/fonts/catalog.json); layouts do not draw from them yet (font pairings proposed, not built).
- KITTL: connected as a Claude connector (workspace "Ew Gross"), a token budget, not unlimited. Owned outright on paid plans for AI images;
  Kittl's own templates, fonts and illustrations may not be resold as downloads.

## Standing decisions and principles (still in force; the reasons are in the history file)
- Delete with a reason (step 7b, Hov 2026-11-03, not built): a reason Hov gives must be enforced in code (a banned term, an avoided style,
  a banned phrase), never only fed to the model as text. Keep a hidden 256 px thumbnail of a deleted design as a negative example.
- Efficiency: the measure is GPU-seconds per APPROVED design. One text window and one image window a night, each model loaded once. Render
  alarm (Hov): median over 150 s, or more than one image-model load in a window, goes to Needs you (`foreman.py render-check`). Act on
  approve rates only with 20 or more verdicts. Re-measure after any ComfyUI, ROCm or PyTorch update.
- Campus-ready: every record carries `factory`; shared helpers live in agents/ and are imported, never copied; GPU time should go through
  one lock with a budget (not built); secrets only in .env through one loader.
- Do NOT run tools/phrase_miner.py (parked; it uses the GPU and the Etsy API).
- Parked by Hov, first after go-live: premade DTF gang sheets (digital sheet PNG and printed sheet; PillowLA 22 in wide, $5 per 12 in, so
  check the margin first). Also parked: custom/personalized listings, a manual concept entry box, mock-up packs as a product.
- STATEMENT GRAPHICS (Hov 2026-11-12: "i am trying to make designs that are artistic and graphical (text and graphics working together to make a
  statement)"): a third line beside lettered designs and pictures, designed with Hov, not built yet. Decided by Hov: "no shop name" on designs
  (label blocks carry generic text or part of the statement), and "draw pictures for each statement" (the subject comes from the words; Hov
  judges the whole design). Claude's recommendations, standing unless Hov changes them: words from the word files split into a loud word and a
  punch word; picture style tied to the layout; PNG and DTF PNG only (no SVG, no cut files); variety within a layout (warp shape, block side,
  colorway, font pairing, word behind or in front). First reference: refs/streetwear/rebel-angel-reference-2026-11-11.webp (marked Build).
- TWO BRANDS, HARD BOUNDARY (Hov 2026-11-13: "We definitely need to create a hard boundary between ewdsgnco and ewhaus"). EwDsgnCo:
  digital files for crafters plus occasion/niche shirts (bachelorette, nurse, teacher, holidays) at current prices, run by the nightly
  factory. ewhaus ("unhinged luxury"): the premium hardgoods brand (tees, sweatshirts, tumblers, decor), fewer pieces, its own voice, the
  current focus. Both are to thrive; EwDsgnCo is not set aside. ewhaus artwork is never sold as files. Neither name ever appears on a
  digital design; ewhaus hardgoods carry the ewhaus brand. One Etsy shop or two: open (Claude leans two; Etsy's multi-shop rules not yet
  read). Customer and detail: Claude's memory ewhaus-brand. Enforcement in code (rev158): agents/brand.py + config/brands.yaml. A record's
  `brand` is set once where it is born (no field = ewdsgnco; only the ewhaus drop tool, not built, may write ewhaus) and never re-inferred.
  HERALD (publish, update), SCRIBE, OUTLETS, SOCIAL and HARDGOODS hold: ewhaus as files, any brand but EwDsgnCo in HERALD's shop, records
  that disagree, and a banned brand name in a design's words or read-back (VISION, LENS OCR). `brand.py check` lists holds; tests/test_brand.py.
- Framed designs and bundles are sold as sets/bundles (Bundles section, ladder price). Cut files stay as they are (Hov 2026-11-10: "they
  are fine"). Mock-ups: never Placeit images for resale; never stock images.

## Records and queue files
- queue/01-concepts, 02-briefs, 03-designs (through agents/queuefile.py `update_json` / DesignsWriter, with `files_update=` merging only
  changed keys), 04-files (no lock), 05-listings and 07-published (one lock for a writer's whole run, `queuefile.hold_records`; crash-safe
  save with a .prev copy; any new tool that writes 05 or 07 must use these), 08-proposals, 12-social, 12-hardgoods (10-desk and 11-office-inbox appear when OFFICE first runs).
- A command that changes the real 05/07 starts a factory backup as it exits (outside a cycle).
- Design decisions log: out/design-decisions.jsonl (autosave repeats: reduce to the last verdict per variant before counting).

## Backup
- restic 0.18.1 to the Samsung T7 SSD `ElanelBackups` (/run/media/ewhov/ElanelBackups/restic-elanel-factory). tools/backup.py rev2:
  `factory` set (repo minus .env, .venv, caches; plus systemd user units and Claude's memory) every run; `models` weekly; `images` saves the
  two container images. Password file read by restic only. No retention set (deleting snapshots waits for Hov's policy); no offsite copy.
- Restore: `RESTIC_REPOSITORY=<repo> RESTIC_PASSWORD_FILE=~/.config/restic/elanel-factory.pass restic restore <snapshot> --target <dir> [--include <path>]`.

## Etsy facts that keep mattering (re-read the source before building on them)
- 5 digital files per listing, 20 MB each; .zip accepted, .svg is NOT (HERALD zips SVGs); file names up to 70 letters; 20 photos and
  video per listing. Photo 1 landscape or square, at least 2000 px; transparent PNG photos not supported.
- Digital downloads with a visual component should "include a preview of the actual content buyers will receive" (help 44297885802647);
  made-to-order physical items need real photos of a finished item, at least one unedited.
- Category: Clip Art & Image Files (6844). Physical: T-shirts 482, Sweatshirts 2202. DTF and HTV live in tags and copy, not attributes.
- Shop sections (config listing_rules.sections): Christmas, Western Glam, Wedding & Bachelorette, Streetwear (61328266), Everyday Shirts
  (61401482: default, 1980s, nurse, teacher, mama, dog-mom), Bundles (any listing with more than one design).
- API terms (updated 2026-11-05, read in the browser) bar using API content for analytics without written OK; Hov emailed Etsy 2026-11-09,
  no answer, released SCOUT anyway 2026-11-12. If Etsy objects, set scout.enabled false. Competitor reads are off (config etsy_reads).

## Open and owed by Hov (current)
- 26 Etsy drafts created 2026-11-12 01:25-01:40 by Claude's mistaken "dry run" (approved designs, rules passed, drafts only): keep or review.
- Delete in Shop Manager: 4607231394, the 9 pulled retro picture drafts, the deactivated Merry and Bright 4613570130 and Tis the Season
  4613570276 (token has no delete scope).
- Verdicts waiting on BENCH: 12 videos, 6 post kits, statue and airbrush pictures not yet kept, bundles and designs in pending.
- Which outlets to open, which social accounts to connect, the first Etsy video upload, whether videos and posts join the nightly cycle.
- Google setup for OFFICE (Cloud project, consent In Production, client file), then `google_auth.py signin business`.
- Linger (`sudo loginctl enable-linger ewhov`); a backup retention policy and an offsite copy; the restic password and .env gpg copy kept
  in a password manager (done 2026-11-07; a fresh .env copy whenever Etsy keys change).
- Photo-1 test (tools/leadtest.py, 15 test / 15 control Christmas listings): read weekly, judge around 2026-12-07.
- Christmas picture line: the second house style was never picked; `seeds/christmas.txt` still says mid_century_flat, chalk_hand_lettered.
- Ladder prices are set up to 150 designs; a listing over 150 has no price and is held.
- 30 approved concepts sit in niches with no seed or phrase file (digital, default, hardgoods, car-culture, dark-aesthetic): relabel, reject or give the niche its files (OPEN 3 since 2026-11-03).
- Main phrases are not tied to themes in the word files, so a Valentine's phrase can draw the Cowgirl Gal theme's western small lines; proposed `[main: theme]` tags (2026-11-11). Whether streetwear words skip the old centered layouts (sign, crest, poster).
- Hoodie pocket measurement, cap color combos, bridal reference images (refs/bride/ and the other three bridal folders), photos of the CC 1717 tee blanks.
- ewhaus: Hov's answer to point 6 (what makes it recognizable; Claude's answer: two voices, his handwriting, peach, the XO mark, one picture
  language); (print sizes settled 2026-11-27: no limit, multiple pressings); where ewhaus sells (a separate Etsy shop if Etsy at all; Hov doubts Etsy fits); video (cinematic, sketch, UGC) and marketing per drop.
- Kittl app access (2026-11-16): Hov requested app-creation access (Kittl dev contact cleared it); expected by end of 2026-11-17; still not granted 2026-11-27, Hov follows up 2026-11-30. A Kittl app (SDK @kittl/sdk) could read, edit and export his saved projects; the connector cannot. Node is installed system-wide by Hov (2026-11-16, `sudo apt install nodejs npm`, Ubuntu package).
- Not built: ewhaus marketing kits, an unattended way to fill candidate requests (they need a Claude session), font pairings, a rebel-angel layout, the hardgoods publish path and 5.50 shipping profile on Etsy, BENCH release buttons for
  vision/dark holds, a GPU lock with a budget, the Synapse-style map UI (refs/ui/), AIDE.

## Recent changes (one line each; move older ones to docs/history)
- 2026-11-28 01:10 rev170: Kittl generation in Drops (Hov: "yes build kittl generation into drops"; the separate Creative page was dropped as a copy of /drops): drops.py rev6 (request, cancel_request, fill_request, waiting, requests_view), BENCH v2.24 (/api/drops/request, /request/cancel), drops.html rev6 ("Ask for candidates"), config/ewhaus.yaml `kittl:` (max 4 a request, 21 tokens an image as measured), tools/patch_drops_requests.py; test_drops.py passes; clicked through on a scratch BENCH (port 8011), not on the real one; BENCH restarted. No request exists on the real drop and no tokens were spent. test_streetlook.py "top line and italic line differ" failed once in a full run and passed 4 reruns (random draw). Owed next (Hov): a discussion on how EwDsgnCo goods get made: "focus more on what physical goods sell and add a pod print service for the items that i cannot yet produce inhouse". Not committed.
- 2026-11-27 22:40 rev169: zero clutter on BENCH (Hov: "if i want something to disappear i want it gone from everywhere"; "a way for me to see enlarged versions of pictures. and reject or keep them"; "a way for me to clear designs from the queue"): PICSET rev4 remove/restore, defringe.forget, HARDGOODS rev2 clear/clear_many, BENCH v2.23 (/api/pictures/remove, remove-dropped, /api/shirts/clear, clear-many, /files/art), pictures.html (enlarged view with Keep, Remove, Previous/Next; Remove with Undo; "Remove all dropped"), spots.html (Remove), shirts.html (Clear, "Clear all shown", Cleared tab). tools/patch_bench_clear.py (clear-many added after it by hand); tests/test_remove_clear.py. Clicked through on a scratch BENCH (port 8012), not on the real one. Not committed.
- 2026-11-27 22:00: the nightly runs since 2026-11-18 made nothing: `typeset: false` and all four niches off (BENCH /control, 2026-11-17 16:36) and every picture-set subject already drawn (picset.missing() = 0). Not a failure; nothing changed. Hov (2026-11-27): the focus moves to physical goods ("i think i am ready to sell physical goods"; "i want to focus on physical goods instead of digital or both if we see fit"); Christmas stays as it is.
- 2026-11-27 21:15 rev168: pressings and transfers note (Hov: "i want the tool to tell me when a print needs more than one pressing or more than one transfer. this is not a negative issue"): drops.py rev5 `production()`, bench/app.py (`production` on each piece), drops.html, tools/patch_drops_pressings.py; test_drops.py 103 checks; BENCH restarted; not clicked through in a browser. 33 of 34 test files pass: test_control.py "changes logged" fails only because the live config already has `typeset: false` (the test counts a change that is no change); not fixed. Box state seen 2026-11-27: `typeset: false` and streetwear in `typeset_niches_off` (not what "Settings as of 2026-11-12" says; not changed by Claude). Committed with rev160-167 at Hov's word ("commit").
- 2026-11-27 20:45 rev167: ewhaus press and film sizes (Hov: "my heat press has a press area of 15.5" X 23.5" at its very largest. my dtf transfer size is 22" X however many inches in length necessary"): config/ewhaus.yaml `max_transfer_in: [15.5, 23.5]`, `press_in`, `film_width_in: 22`; first enforced as a limit, then lifted minutes later (Hov: multiple pressings, "it really does not matter"): `max_transfer_in: null`, nothing refused for size. test_drops.py passes. Not committed.
- 2026-11-27 19:35 rev166: Kittl connector test from a pinned reference (r02): 3 images, 63 tokens, out/ewhaus/kittl-tests/2026-11-27/; text came out right on all three; about 864x1152 px, not print files. Not added to the drop. Hov's verdict (2026-11-27): "i like C" (MAI Image 2.7); he does not like the "look again" line (Claude's phrase); blur is no problem ("it will get halftone screen manipulation before the transfer gets printed"). Hov: replace the line with the ewhaus logo; done locally, no tokens (c-with-ewhaus-logo.png: script painted out, the real logo from ewhaus-logomark-final.ai pasted in).
- 2026-11-27 19:20 rev165: References on a drop (Hov: "the 4 current reference images are asking for keep or kill and i am confused"; "checkboxes plus a note, and yes build the pinboard now"): drops.py rev4, BENCH v2.22, drops.html rev5, config `ref_takes`, tools/patch_drops_refs.py; two upload buttons ("Add references", "Add finished designs") and "This is a reference" on a piece. Hov's 4 uploads moved from pieces to references r01-r04. test_drops.py 97 checks; BENCH restarted; clicked through on a scratch BENCH (port 8011), not on the real one. Kittl connector can generate from a reference image (tokens: 6,400 available 2026-11-27); not wired in. Not committed.
- 2026-11-16 00:05 rev164: first real ewhaus drop made: 2026-11-16-not-everything-is-as-it-seems (conviction; Hov: "yes, conviction with not everything is as it seems"); 0 pieces. Its words file holds the small text Hov wants to test on Proof Over Propaganda. The 12 pieces are made after the details are hashed out (Hov). Not committed (queue/ and out/ are untracked; ewhaus/words is tracked).
- 2026-11-15 rev163: ewhaus (Hov): no single layout or format for every piece ("i really do not want every piece to have the same layout or look"; a drop is cohesive but spans "a spectrum of taste"); he wants art-led pieces like the angel illustration (not finalized); if ewhaus is on Etsy it is a separate shop, and he doubts Etsy fits luxury streetwear. never-rule fixed: small text elaborates, marketing and copy never explain. Conviction brief 4 of 8. Not committed.
- 2026-11-15 rev162: ewhaus never-list (Hov: "all of the never examples are good", "no profanity unless i ask for it", "do not give specifics for institutions", "All symbols are good with me"): config/ewhaus.yaml `never:` (rules + banned words), drops.py rev3 holds a piece carrying a banned word until `drops.py allow <drop> <piece> "<term>"` (CLI only, no BENCH button); `drops.py never` prints it. test_drops.py 77 checks. BENCH restarted. Not committed.
- 2026-11-15 rev161: ewhaus niche "spiritual" renamed "source" and "conviction" added (Hov: not a faith brand; "God" lines are open to the wearer; unhinged = "coming unhooked from the script and programming"; a scene drop is the "ewhaus message dressed western"). config/ewhaus.yaml, README, test_drops.py. Not committed.
- 2026-11-15 03:35 rev160: niche briefs and the Interview button (drops.py rev2, BENCH v2.21, drops.html rev4: steps always shown, kept piece's spec open); test_drops.py 64 checks; BENCH restarted; checked on a scratch BENCH. Not committed.
- 2026-11-15 02:55 rev159: DROPS (agents/drops.py rev1, config/ewhaus.yaml, BENCH v2.20 /drops in the ewhaus palette, ewhaus/README.md); tests/test_drops.py (51 checks); 34 test files pass; BENCH restarted. Page clicked through on a scratch BENCH (port 8011, no login), not on the real one. No real drop exists yet.
- 2026-11-15 02:40 rev158: brand boundary in code (agents/brand.py, config/brands.yaml; HERALD rev35, SCRIBE rev21, OUTLETS, SOCIAL, HARDGOODS); all 827 designs read EwDsgnCo, 0 held; tests/test_brand.py; 33 test files pass. Patched after the 02:08 cycle ended. Backups out/patches/brand-2026-11-15-0223/.
- 2026-11-13 rev157: two brands with a hard boundary (EwDsgnCo and ewhaus) recorded under Standing decisions; nothing in code yet.
- 2026-11-12 23:55 rev156: "Text + graphic" tag on the References grid (BENCH /control, What to make; direction.py rev2 `mark_kind`, `graphic_refs()` = build order by tag time; register field `kind: graphic`, independent of Build/Skip). tests/test_ref_kind.py; 32 test files pass; BENCH restarted. Not clicked through in a browser.
- 2026-11-12 23:40 rev155: "Run a cycle now" on BENCH /run (jobs.py rev2 `start_cycle` / `jobs.py cycle`, POST /api/hub/cycle/start): starts foreman.service at once; refused while a cycle or a job runs and on a scratch BENCH; the confirm lists what it will make (and a due SCOUT). tests/test_cycle_start.py; 31 test files pass; BENCH restarted. Guide: claude.ai/artifact/XCu2TJayTcKBx648eYckZn (out/guides/bench-control-guide.html).
- 2026-11-12 23:00 rev154: this file rewritten as current state; the old one is docs/history/claude-md-rev153-2026-11-12.md.
- 2026-11-12 22:20 rev153: loose fonts pruned to Hov's 27 kept families (snapshot dad952d5 first; 7,168 files deleted; list
  out/fonts/delete-list-2026-11-12-2218.txt).
- 2026-11-12 rev152: text warp (agents/textwarp.py, TYPESET rev4u `warp` step), tests/test_warp.py; samples out/looks/2026-11-12/.
- 2026-11-12 09:35 rev151: BENCH /control (switches, timer, SCOUT, What to make); FOREMAN rev31, PICSET rev3, ALMANAC reads only its
  niche's inbox files, ideas_from_finds job; trend sources out/research/trend-sources-rev1-2026-11-12.md.
- 2026-11-12 03:40 rev150: SCOUT released. 03:10 rev149: the 26 accidental real drafts; HERALD rev34 refuses a dry-run flag.
- 2026-11-12 01:45 rev148: out/ cleaned (2.26 GB; snapshot bd2a9036 first; out/cleanup/applied-2026-11-12-0124.jsonl).
- 2026-11-11: REEL, SOCIAL, OUTLETS, JOBS, HARDGOODS step 1, streetwear look across niches, open colorways, pictures paired with words,
  FONTSORT, auto-draft on (10 a night), Everyday Shirts section. Committed locally through c3172be; later work NOT committed.
- Tests: `for t in tests/test_*.py; do .venv/bin/python $t; done` (35 files; 2026-11-27: all pass but test_control.py "changes logged", which fails while the live config has `typeset: false`).
