---
name: elanel-niche-builder
description: "Build or prune one Elanel niche on the EVO-X2: research it, write seeds/<niche>.txt (keywords plus #@styles taste) and seeds/phrases/<niche>-phrases.txt, check both with tools/niche_check.py, run the SCOUT dry run here, and prune from the real numbers. Use when Hov says 'build the <x> niche', 'prune <x>', asks for a seed or phrase file, or wants a niche's keywords or style taste changed."
---

# Elanel niche builder (local, rev2, 2026-11-01 12:10 PST)

rev2: runs on the box. Writes the files in place, validates them with `tools/niche_check.py` (FORGE's and WARDEN's own rules,
imported), runs the SCOUT dry run itself, and reads the style bank from `prompts/styles.yaml`. rev1 (the claude.ai copy) handed
Hov commands and a style-bank snapshot because the cloud can't reach Etsy.

Every niche is a pair, joined only by the name:

```
seeds/<niche>.txt                  keywords SCOUT searches on Etsy; #@styles taste FORGE reads
seeds/phrases/<niche>-phrases.txt  the only words FORGE may print on a <niche> design
```

CLAUDE.md's hard rules apply. In particular: verify every claim against output from this box; back up a file to `out/` before
changing it; never touch `.env`. Reading, the checker and SCOUT `--dry-run` need no OK. **The real SCOUT run and WARDEN write the
queue: ask Hov first, every time.**

## 0. Settle the inputs

- **Niche name:** letters, numbers and dashes, no spaces (`1980s`, `dog-mom`, `groomsmen`). It becomes the `niche` on every
  concept, so propose one if Hov gives a theme. `ls seeds/` first: an existing niche means pruning or extending, not starting over.
- **One theme per niche.** Every phrase in a list is offered to every concept in that niche. If the theme spans several ("wedding"
  = bride, groomsmen, bachelorette), say so and propose separate niches.
- **Digital, physical or both:** ask only if it changes the keywords. Physical = what Hov presses: tees (CC 1717, Gildan
  64000/5000), crews (CC 1566, Gildan 18000), hoodie (Gildan 18500), youth tee and crew, caps (Richardson 112, Otto 39-165). Never
  seed products he doesn't make (mugs, tumblers, totes, signs, cowgirl or felt hats, robes, boxes). Check `catalog/products.yaml`
  if unsure.
- **Hov's own phrases or angle:** use them, marked as his.

## 1. Research (WebSearch / WebFetch, several searches in one turn)

1. **Buyer language:** forum, Reddit and social threads (group names, in-jokes, slang, rituals, milestones). The main source for phrases.
2. **Search and product language:** POD and Etsy trend posts from this year. Hypotheses only, never data.
3. **Seasonality:** when demand peaks and how far ahead listings must be live.
4. **Legal risk, calibrated (Hov, 2026-11-01: don't over-exclude).** Keep out only what has real exposure:
   - brand, team, band, character and product names used as such (Atari, Stranger Things, Ring Pop);
   - long or distinctive lyrics and quotes (a full line, not a 2–3 word fragment);
   - names whose owner is documented enforcing against lookalikes. Verify with a search before claiming it, and cite it
     (e.g. Goldenvoice v. Filmchella, Hoodchella, Moechella, Afrochella for "-chella").
   Short common phrases are NOT out just because a song, show or celebrity used them: three-word phrases aren't
   copyrightable, and a mark only matters if it is live (check: a cancelled or abandoned registration is not a risk).
   Pun-on-a-celebrity lines (Feyonce) and trend echoes (In My Bride Era) are Hov's call: include them and say so.
   Never state a legal risk as fact without a source found this run. A risky term can still be a search keyword (the
   keyword is never printed) but not a phrase; say which you did. Test doubtful ones: `python3 agents/warden.py --test "<text>"` (read-only).

No scraping of Etsy or Amazon pages. No single seller's original slogan. Keep a short source list for the reply.

## 2. Write `seeds/<niche>.txt`

If the file exists, copy it to `out/<niche>.txt.bak-<YYYY-MM-DD-HHMM>` first, and keep Hov's lines.

- **Keywords are what a buyer types**, 2 to 5 words: `80s mom shirt`, `bride squad svg`; not
  `funny retro vintage 80s mom shirt gift for her`. Longer is fine only once the dry run shows buyers.
- SCOUT searches every line that doesn't start with `#`. Since 2026-11-01 it drops a trailing ` # ...`, so an uncommented
  BORDERLINE or DEAD line (`kw   # opp ...`) searches just the keyword. In the PHRASE file there is no such rule: a trailing
  `#` would be printed, so phrase notes stay on their own line.
- Hov's new phrases go ABOVE the `# --- mined` line: the miner rewrites everything below it on every run.
- What words in a keyword do downstream (from `agents/forge.py`; the checker prints it per line):
  - **flat finish** (cuttable, solid colors, flat-capable styles only): svg, cut file(s), cricut, silhouette, laser, dxf, cut-ready, cutting.
  - **pack** (10 pieces; 16 if clipart / clip art / elements): bundle, pack, clipart, clip art, elements, set, collection.
  - `svg`/`png` lean digital, `shirt`/`sweatshirt`/`hat` lean physical. SCOUT measures the digital share; never decide it here.
- 15 to 30 anchors: a few broad (`<niche> png`, `<niche> svg`), most specific, 2 to 4 physical if Hov presses this niche.

**Style taste.** Read `prompts/styles.yaml` (each style has `id`, `lead` = lettering / illustration / emblem, `finish`, `themes`,
`art_direction`). Pick from the real ids only.

```
#@styles prefer: id, id, ...    8x weight in the themed slots; 8 to 16 ids covering lettering, illustration AND emblem
#@styles avoid:  id, id, ...    never used for this niche, wildcard slot included
```

If the niche has flat keywords, at least 4 preferred ids must include `flat` in their finish, or svg concepts get no preferred
style. Put a comment above the lines saying the look in plain words and naming the flat-capable picks.

Layout:

```
# seeds/<niche>.txt — SCOUT seeds, niche "<niche>" — rev1 — YYYY-MM-DD HH:MM PT
# One keyword per line, the way a BUYER types it into Etsy search. Lines starting with # are ignored.
# Text on these designs comes from seeds/phrases/<niche>-phrases.txt.
# Kept out (legal risk): <list>
# Peak season: <when>; listings live by <date>.

# ---------------------------------------------- STYLE TASTE
# <the look in plain words; flat-capable picks>
#@styles prefer: ...
#@styles avoid: ...

# ---------------------------------------------- MEASURED (dry run YYYY-MM-DD)
# ---------------------------------------------- BORDERLINE (commented; uncomment to try)
# ---------------------------------------------- TO TEST (unmeasured)
# ---------------------------------------------- HOV'S
# ---------------------------------------------- DEAD (commented, with the number that killed it)
```

## 3. Write `seeds/phrases/<niche>-phrases.txt`

Back it up first if it exists. These are the only words FORGE may print, verbatim.

- One phrase per line, exactly as printed. 48 characters max; each printed line is 24 characters max, so no word over 24.
- No commas or periods; apostrophes and & are fine.
- FORGE drops any phrase containing: hat(s), cap(s), shirt(s), tee(s), t-shirt, sweatshirt(s), hoodie(s), crewneck, svg, png,
  dtf, pdf, jpg, bundle(s), pack, clipart, design(s), custom, personalized/personalised, template, file(s), sublimation, cricut,
  cut, printable, digital, download, transfer, mockup. Also leave out "gift".
- No song titles or lyrics, movie or TV quotes, ad slogans, brands, or one seller's original line.
- **Order matters.** FORGE puts phrases that share a word with the concept's keyword first, keeps file order otherwise, and
  shows the model only the first 24. Since FORGE rev13, words the whole niche shares (in the niche name, or in 20%+ of the
  bank, like "christmas" or "80s") don't count. Put the strongest, broadest lines at the top. Sub-theme lines surface only
  if they contain a keyword word (Teacher of Little Elves for `christmas teacher shirt`); lines that can't (a "funny" set
  with no word "funny") must sit in the first 24 by position or they are never offered. Check with `niche_check.py --keyword`.
- 30 to 60 phrases, every one fitting THIS niche only. Mix 1–2 word punches and 3–5 word sayings. Turn slogan-like keywords
  into phrases without the product word (`totally rad svg` -> `Totally Rad`).
- Last line, exactly: `# --- mined (the phrase miner writes below this line)`. `tools/phrase_miner.py` never touches anything
  above it, but when it rewrites the file it drops blank lines from that part, so separate groups with `#` comment lines, not
  blank lines.

```
# seeds/phrases/<niche>-phrases.txt — FORGE text bank — niche "<niche>" — rev1 — YYYY-MM-DD HH:MM PT
# One phrase per line, exactly as printed. 48 chars max. No commas or periods. Product words are rejected.
# Everything above the "# --- mined" line is Hov's and is never changed by the phrase miner.
# FORGE shows the brief model the first 24 (keyword matches first): best lines go at the top.
# Kept out on purpose: <risky phrases and why>
# ---------------------------------------------- from Hov
# ---------------------------------------------- buyer language (research)
# ---------------------------------------------- identity / milestone
# ---------------------------------------------- original (drafts: Hov keeps or cuts)
# --- mined (the phrase miner writes below this line)
```

## 4. Check, then dry run (both read-only; no OK needed)

```bash
python3 tools/niche_check.py <niche> --keyword "<a typical keyword>"
python3 agents/scout.py --seeds seeds/<niche>.txt --expand 2 --dry-run
```

- The checker must end with `0 problem(s)`. It also prints the exact 24 phrases FORGE would offer for each `--keyword`; read them.
  If it says the phrase file looks like a seed file, the two files were swapped or mis-copied.
- The dry run takes a few minutes (Etsy GETs only). It writes `out/demand-<date>-<hhmm>.csv/.json` and leaves the queue alone.
  Run it in the background and read the result lines (`opp ... demand ... supply= ... digital= ... <keyword>`, `skip`).

After every dry run, also run `python3 tools/laser_log.py out/demand-<date>-<hhmm>.json` (reads the saved run only, no Etsy
calls). It appends laser-producible keywords to `investor/laser-demand.csv` for Hov's laser-engraver investment case.

## 5. Prune from the numbers

- **Keep:** opp ≥ 1.5 with demand ≥ 100, OR demand ≥ 300 even if crowded (physical lines usually have opp near 0; judge them on demand).
- **Dead, commented with the number:** demand < 100 and opp < 1, or supply over ~300k with low opp (a search term, not a concept),
  or a legal risk however good the numbers. Form: `# <keyword>   # dry run YYYY-MM-DD: opp X demand Y supply Z`.
- **Borderline** (everything between keep and dead, e.g. opp 1.2 demand 150): comment it into a BORDERLINE section with its
  numbers; Hov uncomments what he wants to try.
- **`skip ... below floor 20`:** no market. Dead, with the supply.
- **Measuring a few new keywords** without re-running the whole file: write them to a scratch file named `<niche>.txt` (SCOUT
  takes the niche from the file name) and dry-run that file.
- **Expand (round 2):** never let expand into the real run. It adds generic and brand terms (`svg`, `digital download`, `80s`,
  `80's`, artist and song names, other niches' keywords). Add the good finds by hand under TO TEST or MEASURED, marked
  `from expand`, and list the junk with a one-line reason.
- Move kept lines into MEASURED, each followed by its own comment line `# opp X demand Y supply Z` (never on the keyword line).
  Bump the rev in the header. `seeds/1980s.txt` rev3 is the worked example of the full layout.
- Show Hov the keep / cut / add lists before writing them; this is his taste call.
- Re-run the checker after editing.

## 6. Real run (ask Hov first)

The real run merges into `queue/01-concepts.json`, and WARDEN rewrites that file. Neither takes the lock BENCH uses (open
ledger item 1), so ask Hov to hold off on BENCH while it runs.

```bash
python3 agents/scout.py --seeds seeds/<niche>.txt --expand 0 2>&1 | tail -4
python3 agents/warden.py 2>&1 | tail -2
```

SCOUT's merge keeps an existing concept's niche. `niche_check.py` lists concepts from this seed file that sit under another
niche and prints the exact `tools/relabel_niche.py` command; dry-run it, then `--apply` with Hov's OK, BENCH idle.

## Splitting a broad niche

Worked example: `wedding` -> bride, bridal-party, bachelorette, groomsmen, wedding (2026-11-01).

1. Propose the sub-niches with one line of scope each and get Hov's pick (AskUserQuestion). Name the old niche's leftover
   theme with the old name, so its concepts don't all need relabelling.
2. Back up the old seed file, then build each pair (steps 1–4). Every keyword and dead line of the old file goes to exactly
   one new file, with its old numbers.
3. One dry run covers all of them: copy the new seed files to a scratch folder and run `scout.py --seeds <folder> --dry-run`.
4. Relabel: `niche_check.py` prints the command for concepts whose keyword is an ACTIVE line of the new file. Concepts whose
   keyword is commented out or came from expand are not listed: find them with a query on `queue/01-concepts.json` for the
   old niche, and assign each by hand (or mark it junk for Hov to reject in BENCH, e.g. `gift for him`).

## 7. Later: mined phrases

Once Hov has approved concepts in the niche, `python3 tools/phrase_miner.py --niche <niche> --dry-run --show` proposes common
phrases from live listing titles (it needs llama-server up). Hov judges the output before any real run. Known bug: `--dry-run`
still renames an old `seeds/phrases/<niche>.txt` to `<niche>-phrases.txt`.

## Reply

Direct and analytical: say when a niche is thin, seasonal, risky or too broad. Report what was written (paths, rev), the checker
result, the dry-run table sorted into keep / cut / add, the legal kept-out list, peak season and sources. End with the one
decision Hov has to make.
