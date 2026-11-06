# CLAUDE.md: Elanel Factory (~/elanel-factory on the GMKtec EVO-X2)
# rev37, 2026-11-06 12:37 PST. The 18 held designs remade (Hov): 15 pass, 3 keep a backdrop; HERALD rev19 holds a listing whose files are newer than its copy.
# rev36, 2026-11-06 12:25 PST. Dark-background check (Hov): agents/darkcheck.py, STUDIO rev11, HERALD rev18, FOREMAN rev10, BENCH card; 18 older designs held.
# rev35, 2026-11-06 12:04 PST. All 37 approved typeset designs are on Etsy and Hov is publishing them; SCRIBE rev13 title capitals rule.
# rev34, 2026-11-06 11:55 PST. STUDIO rev10: background removal that takes the paper grain with it (Hov found white haze on a dark listing photo).
# rev33, 2026-11-06 11:34 PST. First bundle drafted on Etsy and read back: draft 4611454854, 10 photos, one 8.5 MB zip.
# rev32, 2026-11-06 11:30 PST. First typeset listing drafted on Etsy and read back: draft 4611433923, zip accepted. Hov approved the 5 bundles.
# rev31, 2026-11-06 10:37 PST. Bundles (typeset bundle, SCRIBE rev12, HERALD rev17, FOREMAN rev9); SVG files now go to Etsy inside a zip.
# rev30, 2026-11-06 10:26 PST. FOREMAN rev8 guard against a hung llama-server; Hov approved 32 of 33 typeset cards; bridal reference folders created.
# rev29, 2026-11-06 10:23 PST. TYPESET art styles (doodle, midcentury, kitsch) and the atomic color set, from Hov's 10 newer references.
# rev28, 2026-11-06 10:12 PST. Five more typeset themes and a 12-design batch queued in BENCH; the llama-server hang and out-of-memory incident; FOREMAN guard still owed.
# rev27, 2026-11-06 08:49 PST. TYPESET wired into the factory: BENCH cards, files, copy and draft hand-off, FOREMAN rev7 nightly steps (Hov).
# rev26, 2026-11-06 08:44 PST. Snapshot check (Hov): SCOUT is rev7, BENCH is running older code than disk, rev header times corrected to the real clock.
# rev25, 2026-11-06 08:29 PST. Audit: the timer is OFF (the file said ON); the two Christmas test results and their open decisions written in.
# rev24, 2026-11-06 08:02 PST. TYPESET: cut files, icon lists, frame and stack layouts, antique worn finish (Hov).
# rev23, 2026-11-06 07:00 PST. TYPESET rev1 (Hov): layout designs with words set in real fonts; word file seeds/typeset/christmas.txt; first batch built.
# rev22, 2026-11-06 03:55 PST. Mock-ups decided (Hov): preview card + composites on his own shirt photos; card + shirt is enough to go live.
# rev21, 2026-11-06 03:19 PST. A/B judged blind by Hov; recommendation: keep the 4-step setting (Hov to confirm).
# rev20, 2026-11-06 03:08 PST (fix the same hour: full-color SVGs, 1 color never preferred). Cut files off, print SVGs on (Hov): FORGE rev20, STUDIO rev8, SCRIBE rev10.
# rev19, 2026-11-06 02:15 PST. FOREMAN rev6: render-time and reload alarm in "Needs you" (Hov).
# rev18, 2026-11-06 00:35 PST. ComfyUI `--cache-classic` (Hov): the per-image model reload is fixed, measured 191 s first image, then 45-65 s.
# rev17, 2026-11-05 21:10 PST. FORGE rev19 + selfcheck rev4: `#@styles house:` (one look per concept, four ideas); Christmas house = mid_century_flat, chalk_hand_lettered (Hov).
# rev16, 2026-11-03 22:10 PST. `#@styles strict` turned on for Christmas (Hov).
# rev15, 2026-11-03 17:05 PST. FORGE rev18: `#@styles strict` (Hov chose strict lists over locked recipes).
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
- **SCOUT** `agents/scout.py` rev7 (rev7: a merge keeps a concept's card `phrases`): measures Etsy demand per keyword in `seeds/<niche>.txt`. The file name is the niche. Flags: `--dry-run`, `--expand N`. A merge keeps the existing niche, status and digital values. "Demand" is favorites/day, never sales. Digital is checked before `not_mine`.
- **WARDEN** `agents/warden.py` rev2: blocklist (brands, bands, teams). Flags only; never deletes.
- **FORGE** `agents/forge.py` rev21 (rev21: a typeset design marked Fix is not FORGE's; brief and render take only digital, non-pack concepts in active niches; `--concept` or `--all` skips that; a phrase can't repeat across variants; a concept's `phrases` override the bank, and `tools/set_card_phrases.py` sets them from bank lines only):
  - `brief` uses llama-server (Qwen3.6-35B-A3B, :8080). `render` uses ComfyUI (Qwen-Image 2512, :8188). The two never run resident at the same time.
  - `render` reads concept status when it starts: rejecting a briefed concept stops its render unless `--concept` or `--all` is used.
  - finish: always `rich` while cut files are off (rev20, Hov 2026-11-06). `FORGE_CUT_FILES=on` brings back rev19: `flat` for svg, cricut, "cut file" or laser keywords.
  - Cut files off (rev20): keywords asking for a cut file (cricut, silhouette, laser, dxf, cut file, cutting) are held (`cut file (off)`); waiting flat briefs are held and re-briefed at the next brief step (24 held 2026-11-06); the needs_svg / wrong_finish Fix chips reseed instead of re-rendering flat. Hov wants cut files possible later, not now.
  - Style bank: `prompts/styles.yaml` rev5, 84 styles. Usage is tracked in `out/style-usage-<date>.json`.
  - Packs: bundle, pack, clipart, elements, set or collection in the keyword gives `piece_NN` items. 16 pieces for clipart or elements, otherwise 10.
  - Text sources, in order: the concept's `phrases`, then `seeds/phrases/<niche>-phrases.txt`, then a model fallback. `FORGE_TEXT_FALLBACK=none` turns the fallback off.
  - Per-niche taste: `#@styles prefer:` and `#@styles avoid:` lines in the seed file. Check them with `python3 agents/forge.py styles-check`.
  - A `#@styles strict` line limits the niche to its prefer list in every slot, wildcard included; 4 known styles minimum (selfcheck fails below that). Waiting briefs with a style off the list are held at render and re-briefed at the next brief step if none of them has rendered. A list with one emblem style puts it in every concept; with none, the emblem slot still asks for a badge in another style. Strict is on for: christmas (Hov 2026-11-03 22:09), 9 styles.
  - rev19: a `#@styles house: a, b` line (1 or 2 styles) gives the niche a house look and overrides prefer/strict: each concept is drawn in ONE house style, the least used tonight for that niche and finish, so two styles alternate; its 4 variants are `words`, `subject`, `scene`, `free` (4 ideas, one look, no forced emblem; `HOUSE_SYSTEM_SUFFIX`). The house list is the niche's strict list, so other-style briefs are held and re-briefed. selfcheck fails a house line that isn't 1-2 known styles. Christmas (Hov 2026-11-05): mid_century_flat, chalk_hand_lettered; chalk is rich-only, so every SVG concept gets mid_century_flat. Patch: `tools/patch_forge_house.py`.
  - Phrase ranking (rev13): keyword words the whole niche shares don't rank; the model sees 24 phrases.
- **Christmas picture tests, 2026-11-05 and 11-06 (Hov's verdicts on 40-image runs; the bar was 20 of 40):**
  - House test (FORGE rev19): 21 of 40 approved. PNG keywords 18 of 24; SVG keywords in the old flat look 3 of 16.
  - SVG re-test in the full-color look (FORGE rev20): 14 of 40. By concept: retro christmas svg 7/8, funny 3/8, merry christmas 2/8, christmas ornament 1/8, santa tray 1/8. Reject reasons: lettering 11 of 26; santa tray is a laser-cut product, not a picture (Hov's notes); stray objects 4.
  - Across both tests: chalk_hand_lettered 23 of 40, mid_century_flat 12 of 40.
  - OPEN, never answered: Hov chose to replace mid_century_flat as the second Christmas house style but did not pick one (sample sheet `out/style-pick/christmas-second-style-2026-11-06.jpg`); whether to hold `santa tray svg` and `cookie tray svg` as cut-file products. `seeds/christmas.txt` still says `house: mid_century_flat, chalk_hand_lettered`, so a nightly cycle would still draw mid-century.
  - Hov then said to scrap this render-and-judge process (2026-11-06) and the work moved to TYPESET. Records at that point: 100 designs approved (69 Christmas), 519 rejected, 54 listings ready, 36 drafts on record, none live.
  - Queue read 2026-11-06 08:43: Hov kept judging in BENCH during the night (323 verdict rows after 05:00, the last at 07:54). Designs: 111 approved (52 with files, 59 without), 532 rejected, 5 fix, 10 not yet judged. Listings: 54 ready, 6 needs_copy. Drafts on record: 36. So the first cycle after the timer goes on would make files and copy for 59 designs and send about 77 drafts to Etsy (18 ready listings with no draft, plus the 59).
- **TYPESET** `agents/typeset.py` rev2 (Hov 2026-11-06; wired into the factory the same day, see "Wired in" below): layout designs. Code sets the words in real fonts and converts them to outlines; the image model only draws single flat icons; the text model picks words and icon subjects and code checks them. Built because lettering was the top reject reason and Hov's references (`refs/christmas/`, kept out of git) are layouts, not pictures.
  - Commands: `brief --n 12 [--niche christmas]` (llama-server; writes `out/typeset/<date-time>/specs.json`), `icons` (ComfyUI; renders what the library lacks), `build` (CPU; `.svg` outlined, `.png` transparent 3600 px, `sheet.jpg`), `check` (read-only; every line fits its slot and every font has its letters).
  - Words: main phrases come from `seeds/phrases/<niche>-phrases.txt` (typeset splits them) and from the `[main]` lines of Hov's word file `seeds/typeset/<niche>.txt` (split marked ` / `). A design's two small lines come from ONE `[support: theme]` group in that file. Limits: part1 12 characters, part2 16, small lines 26. FORGE never reads `seeds/typeset/`.
  - 3 layouts (sign, crest, poster), 3 color sets (gingerbread, retro, evergreen), 6 fonts in `fonts/` (SIL OFL 1.1, license file beside each; the OFL FAQ allows selling designs made with them). "EST. 2026" is fixed in the sign and crest layouts.
  - Icon library `out/icons/<slug>.png`: one render per subject at 1328 px (about 26 s), reused by every later design; recolored to the palette and traced. 51 icons on 2026-11-06. A render that isn't a clean single object after 2 seeds is renamed `.rejected.png` and a star stands in.
  - Deps added to the venv 2026-11-06: fonttools 4.68.0, uharfbuzz 0.57.0.
  - First batch 2026-11-06 (`out/typeset/2026-11-06-0655/`): 10 of 12 designs built; the 2 failures were the text model using small lines as main phrases, caught by the checks. Hov has not judged it yet.
  - Added later on 2026-11-06 (all by Hov's request, in this order):
    - `cut` command: per design `<stem>-cut.svg` (a layer per color, nothing overlapping, no strokes) and `<stem>-cut-1color.svg` (one welded shape; light icon details are holes; a gap is cut around a line that sits on another). Traced from a 2x render with lines thickened to 16 px (1.35 mm at 12 in). NOT tested in cutting software; 4-16% of each 1-color design is thinner than that minimum (serif hairlines, fine icon details). Hov wants the cut-file product on; this is how typeset does it. The frame and stack layouts are skipped (shaded art).
    - `[icons: theme]` lists in the word file: when present, a design draws only icons on its theme's list (18 each for baking, santa, cozy, family, funny, nostalgia; drafted by Claude for Hov to edit).
    - `frame` layout (from Hov's framed-bakery reference): notched border, script line, heavy capitals, script word, five large full-color illustrations, a script line low in the middle. Illustrations are a second library, `out/art/<palette>/<slug>.png`, full color and shaded, traced in up to 32 colors (SVGs 7-11 MB). The first wording said "storybook illustration" and 9 of 20 came out as literal books; reworded.
    - `stack` layout (from Hov's 90's reference): four rows small / BIG / small / HUGE in Rokkitt 800 and Alfa Slab One, bars beside the small rows, three illustrations, a string of colored lights, and the worn finish. Its words are four-part `[main]` lines `a / b / c / d` (limits 16, 12, 14, 10); the text model cannot cut phrases into four rows itself (it pads with invented words; the checks reject them). Rows 2 and 4 may not be link words.
    - Worn finish (`"finish": "worn"`, stack only so far): Hov 2026-11-06: "the distress is too much, needs to be more antique". Now soft blurred fade patches, light fine grain, hairline scratches, colors pulled 16% toward warm brown. APPROVED by Hov 2026-11-06 ("Yes, that's it"): keep these numbers as the antique finish.
    - `brief --layout <name>` and `--palette <name>`; frame and stack are only made when asked for. 4th color set `classic` (red and green). Fonts added: Alfa Slab One, Rokkitt (8 fonts now).
    - Hov's references so far (10 in `refs/christmas/`): bakery sign -> sign; sweatshirt -> crest; framed bakery -> frame; 90's -> stack. Not used yet: the "Christmas Nostalgia" sheet (ornate fonts and lettering warped around one big illustration: needs a warp effect), the icon-style sheets (icing, retro two-color, doodle), the laser ornament.
  - Hov's verdicts so far: loved the first sign sample; called the frame/stack first passes ugly, then said the images look good and the distress was the problem.
  - Wired in 2026-11-06 08:49 (Hov: "Yes, wire it in"; `tools/patch_typeset_handoff.py`):
    - `typeset.py queue [--all] [--dry-run]`: each built design becomes a BENCH card (`made_by: typeset`, status pending_lens) under an approved digital keyword of its niche. The keyword's `digital` flag is SCOUT's and is carried. Frame and stack go under png keywords; flat layouts under svg or png keywords (they ship both files), svg first when two fit equally. A keyword fits when every word of its own is in the design's main phrase, theme, layout or main icon (not the small lines or small icons); the most specific fit wins, then a fit on the design's theme, then the keyword with the fewest typeset designs, then SCOUT's opportunity.
    - The card image is a copy in `out/designs/<concept>/`; the finished files are copied to `out/files/<concept>/<variant>/` (design.svg, design-3600.png, preview.jpg, and for flat layouts design-cut.svg and design-cut-1color.svg) and recorded on the card and in queue/04-files.json. So STUDIO has nothing to do, and after Hov approves a card SCRIBE writes its copy and HERALD drafts it like any design. Flat designs carry `svg_kind: typeset`, so their copy may say cut file; frame and stack carry `print`.
    - FOREMAN rev7 cycle: `typeset brief` after forge brief; `typeset icons` after forge render (the image window also opens when only typeset needs art); then `typeset build`, `cut`, `queue`. One niche a night: the first with a `seeds/typeset/<niche>.txt`.
    - Done 2026-11-06 08:49: the 18 designs built that day were queued (christmas svg 4, christmas shirt svg 3, christmas sign svg 3, christmas png 3, retro christmas png 4, santa png 1). BENCH serves all 18; 74 image and file links checked, none broken.
    - Checked without the text model or Etsy: STUDIO picks up 0 typeset designs; SCRIBE's files block, format words and subject line; HERALD's upload list and file sizes (all under 20 MB); FORGE's fix list; FOREMAN's counts.
    - NOT yet run for real: a nightly cycle with typeset in it; SCRIBE's written copy for a typeset design; a real Etsy draft of one. Watch the first of each.
    - Limits: Fix on a typeset card does nothing (FOREMAN lists it under Needs you); typeset icons and build work on the newest batch only; BENCH shows the card on white, not the transparent file; no preview card or shirt mock-up yet (OPEN 4).
  - Later on 2026-11-06 (word file rev4, recorded 2026-11-06 10:12):
    - Hov pasted five themes: cookie tray, western, kitsch mid century, coquette, mama (25 small lines, 15 main phrases). The word file now has 10 themes, 53 small lines, 30 main phrases with fixed splits, 7 four-row phrases and 11 icon lists (Claude drafted the icon lists for the five new themes).
    - `brief --themes "a,b"` offers only those themes. A theme can carry its own color set (`THEME_PALETTE`: coquette -> the new pink `blush`, western and cookie tray -> gingerbread, kitsch mid century -> retro, nostalgia -> classic). 5 color sets now.
    - Batch `out/typeset/2026-11-06-0903/`: 12 of 12 filled, built, cut and queued with no hand placement: santa tray svg 1, cookie tray svg 3, mid century christmas png 2, coquette christmas png 2, christmas mama png 2, western christmas png 2. BENCH holds 30 typeset cards, all waiting for Hov's verdict.
    - The text model pairs a main phrase with a theme loosely (Chief Elf under mama, Holiday Instigator under cookie tray): main phrases are not tied to themes in the word file.
    - INCIDENT 09:05-09:37: `systemctl --user stop llama-server` reported stopped, but the llama-server process had hung (it ignored SIGTERM; `kill -9` ended it) and kept about 35 GB. ComfyUI then loaded beside it and the kernel OOM-killed ComfyUI twice (09:06, 09:37). Typeset waited 30 minutes on the dead job. 1 of 7 stops that day hung. Fixed in typeset: `icons` refuses to start while a `llama-server -m` process exists, and waits 420 s per icon, not 1800. Fixed in FOREMAN rev8 (2026-11-06 10:26, Hov: "Yes, add it"): after the stop it looks for the process by name (`pgrep -x llama-server`), force-stops one that is still there, and does not open the image window if it will not exit; a forced stop is listed under Needs you. Tested with a stand-in process that ignores SIGTERM: force-stopped, window opened, report line present; and with nothing hung: no forced stop.
    - Hov added 10 more references at 10:09 (`refs/christmas/IMG_5196.jpg` to `IMG_5205.jpg`); 20 in the folder.
  - Art styles, added 2026-11-06 10:23 from Hov's 10 newer references (IMG_5196-5205: nine clip-art sets and a tree of stacked tapes, no word layouts):
    - `ART_STYLES`: `painted` (the first one), `doodle` (black marker outline, flat fills; IMG_5196-5199), `midcentury` (flat atomic-age shapes; IMG_5201), `kitsch` (painted 1950s; IMG_5202, 5203, 5205). A design names its style in `art_style`; the library is `out/art/<style>/<palette>/` (painted stays at `out/art/<palette>/`).
    - `brief --art <style>` draws every picture of the batch in that style, in any layout; a flat layout drawn this way has full-color pictures and gets no cut files. By default only frame and stack use a theme's style (`THEME_ART`: nostalgia -> doodle, kitsch mid century -> kitsch).
    - 6th color set `atomic` (pink, turquoise, cherry red), now the kitsch mid century theme's color set.
    - Test batch `out/typeset/2026-11-06-1016/` (three earlier designs redrawn, picked by hand): 15 of 15 illustrations usable; the designs are queued (BENCH holds 33 typeset cards). Seen on the sheet: the doodle pictures carry a white sticker border, and "vhs tape" came out as a second cassette. Hov has not judged them.
    - The typeset guard against a live text model now matches the process by name (`pgrep -x llama-server`); the `-f` form also matched any shell whose command line mentioned it.
    - Not built from these references: clip-art sets as a product (would serve the held keywords christmas clipart, christmas clipart bundle, christmas png bundle; needs zipped multi-file listings), gift tags (IMG_5204), the stacked-tape tree (IMG_5200; its movie titles are names the phrase list keeps out).
  - HOV'S VERDICTS ON TYPESET, read 2026-11-06 10:26: he judged all 33 cards in BENCH by 10:24. 32 approved, 1 rejected ("Sweet Tooth Season", crest, retro; no reason given). By layout: sign 7/7, poster 7/7, frame 5/5, stack 5/5, crest 8/9. Every color set and theme was approved except that one card. For comparison the picture designs stand at about 1 in 6 approved. The 32 have their files, so the next SCRIBE and HERALD run will write copy for them and draft them.
  - Bridal next (Hov 2026-11-06 10:26): reference folders `refs/bride/`, `refs/bridal-party/`, `refs/wedding/`, `refs/bachelorette/` created, empty. Each niche needs its own `seeds/typeset/<niche>.txt` (phrase lists exist in `seeds/phrases/`). Approved digital keywords today: bachelorette 9, wedding 6, bridal-party 3, bride 1 (and that one is a bundle keyword, which typeset cannot file under). WATCH OUT: FOREMAN's `typeset_niche()` takes the FIRST word file by name, so adding `bride.txt` or `bachelorette.txt` would switch the nightly typeset run away from christmas. Make it rotate or read a setting before a second word file is added.
  - Bundles and zips, built 2026-11-06 10:37 (Hov: "Yes, build bundles"; `tools/patch_bundles.py`):
    - ETSY'S LIMITS, from help.etsy.com/hc/en-us/articles/115015628347 and /115015628707, read 2026-11-06: 5 digital files per listing, 20 MB each; `.zip` is an accepted type and `.svg` is NOT on the accepted list; file names up to 70 letters, digits, periods, underscores or hyphens; up to 20 photos per listing. The API reference pages did not load for the reader, so uploadListingFile's own field rules are unconfirmed.
    - So no loose .svg is uploaded any more. HERALD rev17 zips a listing's SVG files (svg, cut_svg, cut_1color_svg) with a copy of the PNG when the draft is made (`out/listing-files/<variant>/<name>.zip`) and uploads the PNG loose as well. SCRIBE rev12 describes them as one ZIP file. This also covers STUDIO's print SVGs. HERALD had never uploaded an SVG before, so this was caught before it failed.
    - `typeset.py bundle [--niche christmas] [--theme x] [--min 4] [--min-all 8] [--grow 5] [--dry-run]`: approved typeset designs -> bundles, each one BENCH card (`name: typeset-bundle`, `files.bundle`). A bundle is made for all approved flat designs of the niche (8 or more) and for each theme with 4 or more approved designs; a group gets another bundle only after it grows by 5. Each design sits in its own folder in the zip: flat designs as PNG, SVG and two cut files; frame and stack designs as PNG only. Zips are packed to 19 MB and at most 5. The collage (`bundle-3000.png`, transparent, with a banner) is the listing photo; up to 8 member designs are added as extra photos.
    - A bundle is filed under the niche's plain bundle keyword (christmas: `christmas png bundle`; `christmas clipart bundle` is left for picture sets). Its `digital` flag is SCOUT's. A design can be sold alone and in bundles.
    - Built 2026-11-06 10:37 from the 32 approved designs: Christmas 21 designs (8.5 MB), Santa 6 (9.7 MB), Cozy 5 (6.2 MB), Baking 4 (6.7 MB), Cookie Tray 4 (1.6 MB), one zip each. BENCH serves the 5 cards; Hov has not judged them.
    - Checked without the text model or Etsy: zip contents intact (84 files in 21 folders for the big one); SCRIBE's files block, allowed words and rule line for a full bundle, a mixed bundle and a single design; HERALD's upload names, photo list and the single-design zips (a framed design's zip is 6.7 MB). NOT yet run for real: SCRIBE's written copy for a bundle, and any Etsy draft with a zip.
    - Pack keywords that are not plain bundle keywords stay held (christmas clipart, christmas clipart bundle): they want sets of pictures, which is a separate product not built.
  - FIRST REAL TYPESET LISTING, 2026-11-06 11:30 (Hov: "Yes, test one"): "Powered By Cookies" (poster, variant `2026-11-01-027-typeset-2026-11-06-0655-06`, keyword christmas shirt svg). SCRIBE rev12 wrote the copy in about 10 s; HERALD rev17 created draft `4611433923`. Read back from Etsy: title, description, 13 tags, materials, price 2.99, taxonomy 6844, 2 photos, 5 attributes all match, and both files arrived: `powered-by-cookies-christmas.zip` (0.4 MB: the SVG, both cut files and a copy of the PNG) and the loose PNG. So Etsy's API accepts the zip.
  - FIRST REAL BUNDLE LISTING, 2026-11-06 11:34 (Hov: "Yes, test a bundle"): the 21-design Christmas bundle, draft `4611454854`, keyword christmas png bundle, price 5.00. Title "Christmas Bundle 21 SVG PNG | Retro Claus Merry Mama Holiday Text". Read back from Etsy: title, description, 13 tags, materials and price match; 10 photos (the collage on white and on charcoal, then 8 member designs); 5 attributes; one file, `christmas-bundle-21-designs.zip`, 8,882,590 bytes on Etsy and on disk. The whole typeset path, single and bundle, has now run end to end.
  - Hov approved all 5 bundle cards at 11:19. Waiting for copy and drafts after the two tests: 31 single typeset designs and 4 bundles (Santa, Cozy, Baking, Cookie Tray). Hov added western references (`refs/western/`).
  - The text model hung on stop a second time at 11:28 (2 of 9 stops that day); it was force-stopped by hand. FOREMAN rev8 does this itself in a cycle.
  - ALL 37 APPROVED TYPESET DESIGNS ARE ON ETSY, 2026-11-06 12:04 (Hov: "create the 35 etsy drafts"): 32 single designs and 5 bundles. Copy for the 35 took 7 minutes; the uploads 6. Read back from Etsy: title, description, tags, file count, a zip on every listing and the photos all match (67 files, 99 photos across the first 36).
    - One was refused at first: Etsy's title rule, "more than 3 start with 2 sequential capital letters" (create failed 400, type all_caps). The title had SVG four times. SCRIBE rev13 (`tools/patch_scribe_caps.py`) keeps a repeated capital word once; the stored title was repaired and the draft went through (`4611456679`).
    - HERALD created every one as a draft. HOV IS PUBLISHING THEM HIMSELF from Shop Manager: read at 2026-11-06 12:04, states were {'active': 15, 'draft': 22}. These are the shop's first live listings.
  - Still not built: icon approval, warp lettering, more niches' word files. `out/` is not in git and has no backup: the designs and both libraries exist only on this disk.
- **Niches** are built and pruned with the project skill `.claude/skills/elanel-niche-builder/`. Read-only checker: `tools/niche_check.py <niche>`. Moving concepts between niches: `tools/relabel_niche.py` (dry run unless `--apply`). Hov's phrases go above the `# --- mined` line.
  Seed files: 1980s, bachelorette, bridal-party, bride, christmas, dog-mom, groomsmen, hardgoods (no phrases or taste), mama, nurse, streetwear, teacher, wedding, western. `seeds/digital.txt` is gone, but 18 concepts still carry niche `digital`.
- **Laser investor log** `investor/laser-demand.csv`: run `tools/laser_log.py` after every SCOUT run; see `investor/README.md`. FOREMAN runs it after SCOUT.
- **LENS** `agents/lens.py` rev3: OCR and print gates.
- **STUDIO** `agents/studio.py` rev11 (rev11: the dark-background check, see below; rev10: `remove_paper`, see below; rev9: skips designs made by typeset, also with --redo): output files. Print PNGs carry no DPI metadata (found 2026-11-03).
  - rev10 background removal (2026-11-06 11:55, Hov: "Yes, use it in STUDIO", `tools/patch_studio_paper.py`). Hov found white haze around "Running on Cookies" on the charcoal listing photo and said the background is supposed to be transparent. Cause: the image model draws on cream paper with grain (about 242, 241, 228), not pure white; the old corner flood fill (tolerance 28, sum of channel differences) left the grain behind. The file still passed as transparent, because SCRIBE only asks whether any pixel is clear, and BENCH shows designs on white, where haze is invisible.
  - `remove_paper`: the paper color is the median of the 12 px edge ring; pixels within `PAPER_TOL` 24 of it (largest channel difference) and connected to the edge are cleared, then paper-colored specks; ink is never dropped; enclosed light fills stay. An edge ring that is not one even color (a full-bleed picture) keeps the old method.
  - Measured on 24 of the 115 approved picture designs: dust (small isolated opaque bits) 0.54% of the canvas -> 0.14%. Before, 3 of the 6 most affected carried large white clouds. Designs now trim tight (Running on Cookies: 2048 x 2048 -> 1846 x 1304), so they fill more of the print file.
  - Known cost: a white outline or light streak that touches the background is cleared with it (a crayon design lost its white sticker border). `PAPER_TOL` 16 keeps those but left a paper patch on 2 of the 6 worst; an edge-band rule that steps 16 -> 24 was tried and misjudged both ways, so the tolerance is fixed at 24.
  - NOT done: the 52 picture designs that already have files were made the old way, and their sizes will change when remade, so their listing copy (which states pixel sizes) and any Etsy drafts are then stale. No check yet that a finished file is clean on a dark color; proposed to Hov.
  - rev8 print SVG (Hov 2026-11-06): every rich design also gets `design.svg` (`svg_kind: print`) traced in FULL color (up to 48) to match the art; fidelity < 0.975 -> PNG only, reason on the card. Art that is black or white gets a 1-color file (pure #000000 / #FFFFFF) only when that is as faithful as the full trace (within 0.01): Hov wants 1 color allowed, never preferred, and SVGs NOT reduced to the fewest colors.
  - Measured 2026-11-06: today's 6-color cut trace and 16 colors shifted colors on shaded art. Full color: santa tray words 48 fills 536 KB, snowman 47 fills 468 KB, cocoa Santa 48 fills 4.7 MB (fidelity 0.986-0.995); black lettering 1 fill; red lettering keeps its red. The fidelity score is a 256 px pixel match; plain red lettering scores 0.978, so 0.975 has little margin.
  - The cut trace (PATH_BUDGET 150, a made-up number for cut files, not an SVG standard) only runs for flat designs, so only with FORGE_CUT_FILES=on. Approved designs that already have files keep their old records until `studio.py files --redo`.
- **Dark-background check** `agents/darkcheck.py` rev1 (Hov 2026-11-06 "Yes, add the check"; `tools/patch_dark_check.py`): a transparent file that would show white on a dark shirt cannot reach Etsy unseen. BENCH shows cards on white, so this is the only place it is caught.
  - Two measures on the file: `specks` (share of the canvas in light specks, limit 0.30%) and `backdrop` (share of the design's outer edge that is opaque and light, limit 15%). Light = darkest channel above 170.
  - Measured 2026-11-06 on all 84 approved designs with files. Picture designs: the 52 old files, 18 over a limit (specks up to 2.93%). The same 52 through STUDIO rev10: 49 clean (specks at most 0.20%, backdrop at most 9.9%); 3 keep a whole light backdrop that `remove_paper` does not clear (a portrait, a pixel reindeer, a snowman: backdrop 21-50%). Typeset: specks at most 0.05%, backdrop at most 0.4%.
  - STUDIO rev11 measures every file it makes and writes `dark_check` {specks, backdrop, ok, why, preview} on the card's `files` and the 04 record; a failed file gets `on-dark.jpg` beside it. `studio.py dark-check [--apply] [--all] [--variant id]` measures designs that already have files (read-only without `--apply`). `studio.py dark-ok <variant_id> [--undo]` is Hov's release (`ok_by`); remaking the file starts the check again.
  - HERALD rev18 holds a failed, unreleased design at publish, before any call to Etsy (tested with `publish --variant` on a held design: refused, nothing sent). FOREMAN rev10 lists the count under Needs you. BENCH's card says HELD in red with a "see it on dark" link (index.html only; the running BENCH picked it up without a restart).
  - State 2026-11-06 12:25: `dark-check --apply` recorded all 84; 18 held, all picture designs with old-method files. 5 of the 18 already have an Etsy listing on record made from those files: 4609709107 NEON NIGHTS, 4609709455 Bride To Be, 4609710817 (snowman), 4609710893 Running on Cookies, 4609732070 Merry Christmas. The check does not touch listings that already exist. OPEN: remake the old files (`studio.py files --redo`; about 15 of the 18 would pass, the copy and Etsy files would then be stale) and what to do with those 5 listings.
  - REMAKE 2026-11-06 12:37 PST (Hov: "Yes, remake them"): the 18 held designs went through `studio.py files --redo --variant`, one by one, about 30 s each; their old folders and the queue files are in `out/files-backup-2026-11-06-122830-pre-remake/`. Result: 15 pass (specks 0.00-0.15%, edge at most 4%); 3 still held, the ones whose whole light backdrop `remove_paper` does not clear (pixel reindeer piece_07, the portrait piece_01, the snowman 4609710817). Every remade design now has a print SVG where the trace was faithful; the old `design-press-<W>px.png` stays in 14 folders under its old name (backed up, not deleted).
  - Seen on the remade sheet but passed by the check: NEON NIGHTS, the pixel wreath and one pixel tree keep a pale paper shadow along one edge (not speckled, does not reach the bounding box). Hov has not looked.
  - Stale after the remake: 10 of the 18 have listings (8 ready, 2 needs_copy); their saved files and copy sizes are now out of date, so HERALD rev19 holds them until `scribe.py --redo --variant <id>` (text model). 5 of them are on Etsy with the OLD files: 4609709107 NEON NIGHTS, 4609709455 Bride To Be, 4609710893 Running on Cookies, 4609732070 Merry Christmas (remade, pass) and 4609710817 snowman (still held). Replacing their files and descriptions is an Etsy write: Hov's OK needed. The 8 pack pieces have no listing.
  - It cannot see: light haze that is not speckled and does not reach the design's edge; colored leftovers. A design with real white art at its edge will be held and needs `dark-ok`.
- **SCRIBE** `agents/scribe.py` rev13 (rev13: a title may have at most 3 words in capitals, Etsy's rule, `fix_caps`; rev12: bundles may say bundle and zip, and a single design's SVG files are described as one ZIP; rev11: the files block lists a typeset design's two cut files): copy and attributes. rev10: a print SVG is described as a full-color print file, and cut-file words (cut file, cricut, silhouette, dxf, cutting, vinyl) never appear with it; "cricut svg" sells as "svg". The tags carry the keyword as sold and without its format word, where they fit 20 characters. The model writes only the opening; a fixed block adds files, measured sizes, delivery, usage and the AI line. Usage and AI wording approved by Hov 2026-11-03 (`USAGE`, `DISCLOSURE`). bundle/pack/set/collection, zip and vector are removed or refused. Pack pieces are held. `--attributes` fills records that have none without touching the copy. Generated copy still needs a person's review: typos, leaked prompt text and details not in the art have passed its checks.
- **HERALD** `agents/herald.py` rev19 (rev19: holds a listing whose saved files differ from the card's, i.e. remade after SCRIBE wrote the copy, until `scribe.py --redo --variant`; HERALD uploads the listing's saved paths, `tools/patch_herald_stale_files.py`; rev18: holds a listing whose design fails the dark-background check and is not released, measuring the file itself when the card has no check; rev17: SVG files are uploaded inside a zip, never loose; a bundle uploads its zip(s) and extra photos; rev16: a typeset design's two cut files; holds every listing that isn't digital; `publish --variant <id>` drafts one; buyer file names are the title's first phrase, before the format word): Etsy drafts; it never activates or deletes a listing. A listing whose design isn't approved is held. `stale` lists drafts for unapproved designs from local files only. Tags and materials go as one comma-separated value (a repeated form field kept only the last value). `attributes [variant_id] [--apply]` sets attributes on existing drafts, dry run unless `--apply`; `attr-cache` refreshes `catalog/etsy-properties-6844.json`.
- **FOREMAN** `agents/foreman.py` rev10 (rev10: designs held by the dark-background check are counted and listed under Needs you; rev9: `typeset bundle` after `typeset queue`; rev8: the image window checks llama-server is really gone and force-stops a hung one, `tools/patch_foreman_llama_guard.py`; rev7: typeset in the cycle, `--typeset N` designs a night, default 6, 0 = off; runs `agents/selfcheck.py` first and `tools/laser_log.py` after SCOUT; cap 5 concepts a night; rev6 render alarm, see EFFICIENCY): systemd timer. OFF and disabled since 2026-11-05 (Hov, so the Christmas tests could run; Hov turns it back on himself: `systemctl --user enable --now foreman.timer`). It was on from 2026-11-03 15:31 PST. `Persistent=true` fired a cycle the moment it was enabled, because runs had been missed while it was off; disabling and re-enabling later will do the same. Linger is off for `ewhov`: logging out stops the timer and kills a running cycle. Any `seeds/*.txt` change triggers a real SCOUT at the next cycle (measured 2026-11-02: 211 of 288 seed keywords would enter the queue).
- **BENCH** v2.12: FastAPI on :8000 (`bench/app.py`, `index.html`). The running process started 2026-11-02 23:11 and `app.py` was last changed 11-03 02:53 (5 lines, the Floor fix), so the running BENCH has not loaded that change; a restart of `bench.service` would (seen 2026-11-06 08:43, not restarted). It listens on 0.0.0.0 with no auth. Its reason panels claim to steer SCOUT and teach LENS, but no code reads those logs yet.
- Queue files:
  - `queue/01-concepts.json` holds `{queue:[...]}`
  - `queue/02-briefs.json` holds `{briefs:[...]}`
  - `queue/03-designs.json` holds `{designs:[...]}`
  - `queue/04-files.json` holds `{files:[...]}`
  - `queue/05-listings.json` holds `{listings:[...]}`
  - `queue/07-published.json` holds `{published:[...]}`. There is no 06.
  - 01, 02 and 03 are written through `agents/queuefile.py` (`update_json`, `DesignsWriter`). 04, 05 and 07 are single-writer files without the lock.
- ComfyUI runs as `~/.config/systemd/user/comfyui.service` with the flags `--disable-mmap --gpu-only --bf16-vae --disable-dynamic-vram --cache-classic` (Hov 2026-11-06 00:23). The repo's `systemd/comfyui.service` matches it again. Backups of the unit are in `out/units/`.
  - Per-image reload, found and fixed 2026-11-06: ComfyUI 0.31.0's default RAM-pressure cache evicts everything, models in use included, when available RAM drops below 10 GB after a node. A 2048 render always dips that low, so the 39 GB image model and the 8 GB text model reloaded for every image. That happened on every night since 11-01, and the 11-01 "fix" by `--disable-dynamic-vram` never held: the house test 2026-11-05 logged 40 loads in 40 images, median 185 s.
  - `--cache-classic` (no RAM-release callback), measured 2026-11-06, 6 renders back to back: one load of each model. Times were 191 s for the first image (includes the loads), 45 s for a new seed of the same prompt, and 65 s for a new prompt (the text encoder runs again). FOREMAN's `POST /free` still releases the memory (available 35 -> 107 GB).
  - Fallback if RAM ever runs short: `--cache-ram` with a lower headroom.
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
- 2026-11-06: drafts `4611433923` (typeset, "Powered By Cookies") and `4611454854` (the 21-design Christmas bundle) created by HERALD rev17 and read back: everything matched, including the zip files.
- 2026-11-06 12:04: 37 typeset listings exist; Hov has started publishing them himself (states read then: {'active': 15, 'draft': 22}). The statement "no listing is active" is no longer true. Re-read Etsy before relying on any count here.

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
   Timer on 2026-11-03 15:31 (Hov), first cycle started at once. Timer OFF again since 2026-11-05 (Hov): the watched nights are paused, not finished.
10. DONE 2026-11-03 for the secret and tokens; see Owed by Hov for what's left. Publishing and go-live are Hov's decisions.

## OPEN: decisions for Hov (only items marked DECIDED are decided)
1. DECIDED by Hov 2026-11-03: render alarm at median > 150 s, chosen to catch the old slowdown if it returns (120 s and 180 s were considered the same day). The one full night so far ran about 118 s. For reference, before the --disable-dynamic-vram fix, 2048 px renders had medians of 175-194 s on their busiest days, and the chat's before/after measured 158-162 s. Still open: the 66 s came from two hand-test images, and that night logged a model load on every image, which the "any model reload" alarm would flag every time.
2. DECIDED 2026-11-03 with the shorter route: step 9 runs PNG-only and SVG moves to the vector line. Every trace so far ran 1938-2380 paths against a budget of 150.
   CHANGED by Hov 2026-11-06: no cut files for now; every design gets a print SVG (STUDIO rev8). Cut files stay possible later (FORGE_CUT_FILES).
3. DECIDED by Hov 2026-11-03: an active niche has both a seed file and a phrases file. 30 approved concepts fall outside that today (digital 16, default 6, hardgoods 6, car-culture 1, dark-aesthetic 1). What happens to those 30 is still open: relabel, reject, or give the niche its files. Until then the selfcheck lists them and FORGE doesn't render them; they don't stop the cycle.
4. DECIDED by Hov 2026-11-03: approved drafts may go live during the watched nights, but only once the listing data is tuned and each listing has more images (mock-ups on a t-shirt, mug, tumbler, a model wearing the shirt). How the mock-ups are made is still open. Context: 3 + 14 nights from a timer start a week from now ends about Nov 27; the seed file's note puts the end of digital buying about Dec 15.
   DECIDED by Hov 2026-11-06 (mock-ups): image 1 is a preview card (the design on a plain background, formats, "instant download"); the mock-ups are composites on Hov's own photos of his shirt blanks, placed at the catalog's print size. Card + shirt is enough to go live; mug, tumbler and model images come later. Photos go in `catalog/blanks/` named `<style>-<color>-<view>.jpg` (e.g. `CC1717-ivory-front.jpg`): flat or on a hanger, straight on, even light, a tape measure across the chest in one shot. NOT BUILT: nothing makes the card or the composites yet (stage 2). Owed by Hov: the photos.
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

- QUALITY LOCK: model, resolution (2048 / 1536x2048), sampler, steps, CFG and precision are frozen.
  A/B 2026-11-06 (`tools/ab_render.py`, out/ab/2026-11-06/, 3 briefs x 2 seeds, judged blind by Hov): A = today (Lightning 4-step LoRA, 4 steps, CFG 1, median 81 s),
  B = Lightning 8-step (8 steps, 140 s), C = no LoRA, model card (50 steps, CFG 4, Chinese negative, 1,523 s). Picks: A 3, C 3 (one only if the text were on one line), B 1;
  both Merry Christmas svg sheets: none acceptable in any setting. Recommended (awaiting Hov): keep A. C costs about 19x the GPU time for no more picks; the svg sheets' problem is the brief/style, not the sampler. A speed change that touches any of them needs a
  side-by-side A/B (same briefs, same seeds) judged by Hov before it is adopted. Speed work may only remove waste (reloads, idle time, wasted renders).
- Render-time alarm: BUILT 2026-11-06 (FOREMAN rev6, `tools/patch_foreman_render_alarm.py`). After the image window FOREMAN reads ComfyUI's journal for that window:
  images, median and slowest seconds, image-model loads. Median > 150 s (Hov 2026-11-03) or more than one load of the image model -> "Needs you".
  One line per window in out/status/render-nights.jsonl; the report shows the last 7. By hand: `python3 agents/foreman.py render-check --since "YYYY-MM-DD HH:MM" [--until ...]`.
  Tested on past windows: 11-01 night (114 loads, median 117 s) and the 11-05 house test (40 loads, 185 s) both alarm; the 11-06 check (1 load, 65 s) passes.
  The median alone would have missed 11-01; the load count is the check that matters.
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
- Bridal reference images in `refs/bride/` (and the other three bridal folders), and a look at the drafted bridal word file when it exists
- Cut files: typeset's flat designs now carry two cut files each (Hov wanted the cut-file product on). Owed: open one in Cricut Design Space before any is sold. FORGE_CUT_FILES stays off (it brings back the flat look that went 3 of 16)
- Photos of the shirt blanks for mock-ups (`catalog/blanks/`, see OPEN 4), best-selling colors first
- Hoodie pocket measurement
- Cap color combos
- Go-live decision
- Judging renders
- A phrase bank (seeds/phrases/<niche>-phrases.txt) for each niche that goes live, or an explicit OK for model text in that niche
- Etsy: delete the old shared secret if it's still listed. USPTO key: nothing in the code uses it; Hov is leaving it for now (2026-11-03).
- Draft 4607231394: delete or keep. Draft 4453467546: whose is it?
- Linger: `loginctl enable-linger ewhov`, so the timer survives logout and reboot
- `ETSY_TAXONOMY_PHYSICAL`: only when the physical line starts
