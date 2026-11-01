# investor/ — laser engraver (xTool) evidence log
rev1 — 2026-11-01 12:55 PST. Fixed file names (the log is appended to; the name never changes).

`laser-demand.csv` collects Etsy market data on laser-producible products **as the factory comes across it**. Every row comes
from a SCOUT run already saved in `out/demand-*.json`; nothing here is a separate scrape. Rebuild or extend with
`python3 tools/laser_log.py` (no args = every saved run; it never duplicates a keyword+run row).

## What each number is (and is not)
Source: Etsy Open API v3 `listings/active`, top 100 listings by relevance per keyword, via `agents/scout.py`.

| column | meaning |
|---|---|
| supply | live Etsy listings matching the keyword (competition) |
| price_median_usd | median price of the sampled top listings |
| fav_velocity | median favorites per day across the top listings |
| demand | top-quartile favorites per day × 1000: how fast the *winning* listings collect favorites |
| opportunity | fav_velocity × 1000 / ln(supply): demand per unit of competition |
| digital_share | share of the top listings that are digital downloads (≥0.6 = "file for laser owners") |
| laser_titles_in_sample | of the up-to-5 sample listings SCOUT saved, how many titles name a laser material or process (acrylic, engraved, laser, wood, leather patch ...) |
| how_matched | `keyword` = the search term names a laser product; `listing titles` = 2+ sample titles do |

**Favorites are not sales.** Etsy's public API does not expose sales or revenue per listing. Favorites per day is a demand
proxy; present it as "buyer interest", never as units sold. Price × an assumed conversion rate is an estimate and must be
labelled as one.

## How to read it for the pitch
- *physical laser product*: what the machine would make and sell (acrylic cake toppers, engraved leather patches on the
  Richardson 112 / hats Hov already presses, proposal boxes).
- *file for laser owners*: SVG files bought by people who own lasers. Shows the size of the laser-owner market; it is a
  digital product, not machine output.
- One keyword appears once per run, so repeated rows are a time series (stability of demand across days).
