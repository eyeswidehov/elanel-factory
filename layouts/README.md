# Typeset layouts (`layouts/<name>.yaml`)
rev1, 2026-11-06 13:17 PST. Piece 1 of "the factory reads the references" (Hov 2026-11-06): a layout is a file, not a function in typeset.py.

A layout file is a recipe for one page: where the words and the pictures go. `agents/typeset.py` reads every `*.yaml` here at start
and draws a design by running the file's `steps` in order. Adding a layout = adding a file. `python3 agents/typeset.py check` validates them.

## Top level
- `name`: the layout's name (the file name without .yaml). It is what a design's `template` says.
- `from`: the reference it was taken from.
- `brief`: what the text model is told about how the words are set (it picks words to suit).
- `sells_as`: the style name on the BENCH card and in the listing copy.
- `words`: `parts` (top, part1, part2, bottom) or `lines` (four rows; the stack layout).
- `pictures`: `icons` (flat two-color icons from out/icons; cut files possible) or `art` (full-color illustrations from out/art; PNG only).
- `niches`: optional list of niches the layout may be used in (e.g. `[1980s]`); without it, any niche. `brief` refuses a layout outside its niches (2026-11-09).
- `on_request`: true when the layout is only made with `brief --layout <name>` (frame, stack).
- `prints_est`: true when the page already prints "EST. 2026", so a small line starting "Est." or "Since" is refused.
- `finish`: `worn` gives the design the antique finish.
- `height`: the page height, an expression (the width is always 3600).
- `steps`: the drawing, in order. Later steps may use the names earlier ones set.

## Expressions
Any number in a step may be an expression: `1290`, `cx - 640`, `h.y + 0.8 * size`, `min(a, b)`. Names: `W` (3600), `cx` (1800),
anything a `set` step defined, and what earlier steps with an `id` expose: `<id>.y` (baseline), `<id>.size`, `<id>.w` (width),
`<id>.cap` (cap height in px), `<id>.top`, `<id>.span` (arc), `<id>.y0 .sag .height` (garland), `<id>.height` (icon_row).
Inside a text or arc step, `size` and `cap` are the step's own, once fitted. Fills are `ink`, `pop`, `paper` (the color set) or a hex color.

## Words and pictures
Text sources: `top`, `part1`, `part2`, `bottom`, `lines[0]`..`lines[3]`, or `literal: "EST."`. `case`: `upper`, `caps` (upper, but 90's keeps its s) or none.
Picture names: `hero_icon`, `side_icon`, `small_icons[i]`, `third` (the first small icon that is not the hero or the side one).

## Step kinds
- `set`: define names: `{kind: set, R: 1500, cy: 1750}`.
- `text`: one line. `text`/`literal`, `case`, `face`, `size` (largest), `max_w` (shrinks to fit), `spacing`, `sx` (narrowing), `fill`, `cx`,
  and `y` (baseline) or `top` (the cap height's top edge), `over` (sits on another line: the cut file keeps a gap), optional
  `pill: {pad, height, width}` (an outlined pill around it) or `bars: {gap, reach, min, at, h, fill}` (bars on each side, the stack rows).
- `text_rows`: a line that breaks into two rows when longer than `split_at` characters (`y`, `gap`, `shift`).
- `arc`: a line on a circle: `cx`, `cy`, `r`, `top` (true = over the top, false = under the bottom), `same_size_as` (other text sources it shares a size with).
- `arc_dots`: a dot at each end of an arc: `arc` (its id), `rr`, `sign`, `extra`, `r`, `fill`.
- `icon`: a flat icon hanging from `top`, `height` tall, narrowed to `max_w` (a full-color picture when the design has an art style).
- `art`: a full-color illustration fitted in a box: `cx`, `cy`, `w`, `h`.
- `icon_row`: `count` icons `step` apart, taken from `names` starting at `start` and wrapping.
- `garland`: a sagging line from `x0` to `x1` at `y0` with `count` icons hung along it.
- `snowflakes`: `at: [[dx from cx, y, r], ...]`, an optional fill per entry, else `fill`.
- `stars_beside`: stars left and right of a text line where there is room.
- `rules_beside`: a rule and a star on each side of a text line.
- `border`: a line frame with notched corners (`margin`, `r`, `width`, `H`).
- `lights`: a string of colored bulbs along two sagging curves through five `points`.
- `warp` (rev4u, 2026-11-12): one word stretched to fill a shape, the letters still vector outlines (agents/textwarp.py). `text`/`literal`, `case`,
  `face`, `fill`, the box `x0`, `x1`, `top`, `bottom` (expressions), `shape` (wedge, perspective, arch, valley, bulge, squeeze, flag, rise),
  `amount` (0 to 0.95, how strong; default 0.6), `flip` (mirror left and right), `spacing`, optional `block: {fill, pad}` (the shape itself filled
  behind the word, e.g. the white wedge of the rebel-angel reference). The word always fills the box's width, so a long word gets narrow letters
  and a short one wide letters. Exposes `top`, `bottom`, `left`, `right`, `w`, `h`.
  Example: `{kind: warp, text: part2, case: upper, face: metal, fill: ink, x0: 1500, x1: 3400, top: 3600, bottom: 4400, shape: wedge, amount: 0.85, block: {fill: paper, pad: 40}}`
