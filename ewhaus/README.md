# ewhaus: the drop line
2026-11-27 19:20 PST, Claude. rev2 (references added; rev1 2026-11-15).

ewhaus is Hov's premium hardgoods brand. "Unhinged Luxury" is its tagline. It is kept apart from EwDsgnCo by a hard boundary:
config/brands.yaml and agents/brand.py.

## The rules
- ewhaus works in drops. Each drop is 12 pieces, one niche and one story, released together.
- Niches: festival, western-glam, source, action-sports, conviction. ("source" was "spiritual" until 2026-11-15; ewhaus is not a faith brand.)
- The nightly cycle never makes ewhaus work, and never reads these files.
- ewhaus artwork is never sold as files and never listed in the EwDsgnCo shop. HERALD, SCRIBE, OUTLETS, SOCIAL and HARDGOODS refuse it.
- "EwDsgnCo" never appears on an ewhaus piece. A piece whose OCR reads that name is held.

## How a drop is made
- Hov designs; the factory is the studio crew.
- Hov is the one who writes the brief (title, niche, story), the words and the cut.
- The factory keeps the records, the notes and the specs, and makes the DTF files.
- Hov presses DTF transfers himself, on Tapstitch R00037 blanks, and relabels them.

## Where things are
| What | Where |
|---|---|
| Hov's words for a drop | `ewhaus/words/<drop_id>.txt`, one phrase a line |
| References | `refs/ewhaus/` |
| Drop records | `queue/20-drops.json` |
| References (a pinboard: never printed, never judged), candidates, previews, DTF files | `out/ewhaus/drops/<drop_id>/` |
| Settings | `config/ewhaus.yaml`: pieces per drop, niches, print locations and their largest sizes, largest transfer, blanks |
| Screen | BENCH `/drops` |
| Command line | `agents/drops.py` (its header lists the commands) |

## Not built yet
These wait on Hov:
- **What the factory makes on its own for a drop.** This depends on point 6, what makes ewhaus recognizable.
- **The print sizes per location and the largest transfer.** To be discussed; the settings fields exist and are empty.
- **Marketing per drop:** video (cinematic, sketch-style, UGC), social posts and copy.
- **The ewhaus shop:** one Etsy shop or two.
