#!/usr/bin/env python3
# patch_typeset_layouts.py rev1 - 2026-11-06 13:20 PST
# TYPESET rev3: layouts are files (Hov 2026-11-06: "ok lets do piece 1 now"). The five layouts that were Python functions in typeset.py
#   (tpl_sign, tpl_crest, tpl_poster, tpl_frame, tpl_stack) are now layouts/<name>.yaml, read at start and drawn by one interpreter
#   (`draw`). Everything that named a layout in code (brief, check, needed, cut, queue) reads the file's fields instead: `words`
#   (parts or lines), `pictures` (icons or art), `on_request`, `prints_est`, `finish`, `brief`, `sells_as`. Adding a layout is adding a
#   file; `typeset.py check` validates them. The drawing is the same: every past design rebuilt from its spec gives the same SVG.
#   One change in behavior: `needed` lists the pictures a layout actually places, so a crest no longer renders four icons it never shows.
# Anchors must occur exactly once; backup to out/; idempotent; --dry-run prints the diff and writes nothing.
import sys, shutil, time, py_compile, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TS = ROOT / "agents" / "typeset.py"
if "typeset-rev3-2026-11-06.py" in TS.read_text():
    print("typeset.py already has rev3; nothing to do"); sys.exit(0)
DRY = "--dry-run" in sys.argv

INTERPRETER = r'''# ---------------------------------------------------------------- layouts: files in layouts/, drawn by one interpreter (rev3)
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}


def ev(x, ns):
    """A number from a layout file: a number as it is, or a small arithmetic expression over the names set so far (+ - * / min max abs)."""
    if isinstance(x, (int, float)): return x
    def go(n):
        if isinstance(n, ast.Expression): return go(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.Name): return ns[n.id]
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name): return ns[f"{n.value.id}.{n.attr}"]
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS: return _OPS[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS: return _OPS[type(n.op)](go(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("min", "max", "abs") and not n.keywords:
            return {"min": min, "max": max, "abs": abs}[n.func.id](*(go(a) for a in n.args))
        raise ValueError(f"not allowed in a layout expression: {x!r}")
    try:
        return go(ast.parse(str(x), mode="eval"))
    except KeyError as e:
        raise ValueError(f"unknown name {e} in {x!r}")


def caps(text):
    """Capitals, but a year keeps its small s: 90's, not 90'S."""
    return re.sub(r"(\d)['’]S\b", r"\1's", text.upper())


def words_of(d, st):
    """The text a step sets: a literal, or one of the design's lines, in the step's case."""
    if "literal" in st: t = str(st["literal"])
    else:
        src = st["text"]; m = re.fullmatch(r"lines\[(\d)\]", src)
        t = d["lines"][int(m.group(1))] if m else d[src]
    return {"upper": t.upper(), "caps": caps(t)}.get(st.get("case"), t)


def picture_name(d, src):
    """The icon or illustration a step places: hero_icon, side_icon, small_icons[i] or third."""
    if src == "third": return third(d)
    m = re.fullmatch(r"small_icons\[(\d)\]", src)
    return d["small_icons"][int(m.group(1)) % len(d["small_icons"])] if m else d[src]


def step_names(d, st):
    """Every picture name one step places, in order."""
    k = st["kind"]
    if k in ("icon", "art"): return [picture_name(d, st["name"])]
    if k == "icon_row": names = d[st["names"]]; return (names[st["start"]:] + names)[:st["count"]]
    if k == "garland": return (d[st["names"]] * 3)[:st["count"]]
    return []


def pictures_of(d):
    """[(kind, palette, name)] the design's layout places, in order; art when the layout or the design asks for full-color pictures."""
    lay = LAYOUTS[d["template"]]; art_ = lay["pictures"] == "art" or bool(d.get("art_style"))
    names = [n for st in lay["steps"] for n in step_names(d, st)]
    return [("art", art_key(d), n) if art_ else ("icon", "", n) for n in names]


def third(d):
    """The stack layout's third illustration: the first small icon that isn't already the first or second."""
    return next((x for x in d["small_icons"] if slug(x) not in (slug(d["hero_icon"]), slug(d["side_icon"]))), d["small_icons"][0])


def lights(p0, c0, p1, c1, p2, ink, n=4, width=13):
    """A string of colored bulbs along two sagging curves."""
    out = [f'<path d="M {p0[0]} {p0[1]} Q {c0[0]} {c0[1]} {p1[0]} {p1[1]} Q {c1[0]} {c1[1]} {p2[0]} {p2[1]}" fill="none" stroke="{ink}" stroke-width="{lw(width)}" stroke-linecap="round"/>']
    k = 0
    for a, c, b in ((p0, c0, p1), (p1, c1, p2)):
        for i in range(n):
            t = (i + 0.6) / n
            x = (1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0]
            y = (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1]
            ang = math.degrees(math.atan2(2 * (1 - t) * (c[1] - a[1]) + 2 * t * (b[1] - c[1]), 2 * (1 - t) * (c[0] - a[0]) + 2 * t * (b[0] - c[0]))) + (22 if k % 2 else -22)
            out.append(f'<g transform="translate({x:.1f},{y:.1f}) rotate({ang:.1f})"><rect x="-28" y="-8" width="56" height="52" rx="9" fill="{ink}"/>'
                       f'<path d="M -46 44 C -64 118 -32 200 0 226 C 32 200 64 118 46 44 Z" fill="{LIGHTS[k % len(LIGHTS)]}"/></g>')
            k += 1
    return "".join(out)


def border(m, r, sw, H, color):
    """A line frame with notched corners."""
    x0, y0, x1, y1 = m, m, W - m, H - m
    return (f'<path d="M {x0 + r} {y0} L {x1 - r} {y0} A {r} {r} 0 0 0 {x1} {y0 + r} L {x1} {y1 - r} A {r} {r} 0 0 0 {x1 - r} {y1} '
            f'L {x0 + r} {y1} A {r} {r} 0 0 0 {x0} {y1 - r} L {x0} {y0 + r} A {r} {r} 0 0 0 {x0 + r} {y0} Z" fill="none" stroke="{color}" stroke-width="{lw(sw)}"/>')


STEP_KINDS = ("set", "text", "text_rows", "arc", "arc_dots", "icon", "art", "icon_row", "garland", "snowflakes", "stars_beside", "rules_beside", "border", "lights")


def draw(lay, d, pal):
    """(svg body, height): the design `d` drawn by the layout file `lay` in the color set `pal`. Steps run in order; a step with an id
    exposes its numbers (y, size, w, cap, top, ...) to the expressions of later steps."""
    cx = W / 2; ns = {"W": W, "cx": cx}; p = []
    color = lambda v: pal[v] if v in pal else v
    E = lambda x: ev(x, ns)
    def expose(sid, **vals):
        if sid:
            for k, v in vals.items(): ns[f"{sid}.{k}"] = v
    for st in lay["steps"]:
        k = st["kind"]
        if k == "set":
            for name, expr in st.items():
                if name != "kind": ns[name] = E(expr)
        elif k == "text":
            f = face(st["face"]); t = words_of(d, st); sp, sx = st.get("spacing", 0.0), st.get("sx", 1.0)
            size = f.fit(t, E(st["max_w"]), E(st["size"]), sp, sx) if "max_w" in st else E(st["size"])
            ns["size"], ns["cap"] = size, f.cap * size
            x = E(st.get("cx", "cx")); y = E(st["y"]) if "y" in st else E(st["top"]) + f.cap * size
            w = f.width(t, size, sp, sx); fill = color(st["fill"])
            if "pill" in st:
                pad, ph = st["pill"]["pad"], size * st["pill"]["height"]
                p.append(f'<rect x="{x - w / 2 - pad:.1f}" y="{y - f.cap * size / 2 - ph / 2:.1f}" width="{w + 2 * pad:.1f}" height="{ph:.1f}" rx="{ph / 2:.1f}" fill="none" stroke="{color(st["pill"].get("fill", "ink"))}" stroke-width="{lw(st["pill"]["width"])}"/>')
                expose(st.get("id"), pill_h=ph)
            p.append(f.line(t, x, y, size, fill, sp, sx, over=bool(st.get("over"))))
            if "bars" in st:
                b = st["bars"]; top = y - f.cap * size; half = w / 2
                for side in (-1, 1):
                    xa, xb = x + side * (half + b["gap"]), x + side * (W / 2 - b["reach"])
                    if abs(xb - xa) > b["min"]:
                        for kk in b["at"]:
                            p.append(f'<rect x="{min(xa, xb):.1f}" y="{top + f.cap * size * kk - b["h"] / 2:.1f}" width="{abs(xb - xa):.1f}" height="{b["h"]}" fill="{color(b["fill"])}"/>')
            expose(st.get("id"), y=y, size=size, w=w, cap=f.cap * size, top=y - f.cap * size)
        elif k == "text_rows":
            f = face(st["face"]); t = words_of(d, st); words = t.split(); x = E(st.get("cx", "cx")); y = E(st["y"])
            cut_at = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:])))) if len(t) > st["split_at"] and len(words) > 1 else len(words)
            rows = [" ".join(words[:cut_at])] + ([" ".join(words[cut_at:])] if cut_at < len(words) else [])
            bs = min(f.fit(r, E(st["max_w"]), E(st["size"])) for r in rows)
            for i, r in enumerate(rows):
                p.append(f.line(r, x, y + i * bs * st["gap"] - (len(rows) - 1) * bs * st["shift"], bs, color(st["fill"])))
            expose(st.get("id"), y=y, size=bs, rows=len(rows))
        elif k == "arc":
            f = face(st["face"]); t = words_of(d, st); sp = st.get("spacing", 0.0)
            if "max_w" in st:                                            # same_size_as: one size for this line and those others
                others = [words_of(d, {**st, "text": o}) for o in st.get("same_size_as", [])]
                size = min(f.fit(x, E(st["max_w"]), E(st["size"]), sp) for x in [t, *others])
            else:
                size = E(st["size"])
            ns["size"], ns["cap"] = size, f.cap * size
            path, span = f.arc(t, E(st.get("cx", "cx")), E(st["cy"]), E(st["r"]), size, color(st["fill"]), sp, top=bool(st.get("top", True)))
            p.append(path); expose(st.get("id"), size=size, cap=f.cap * size, span=span, r=E(st["r"]))
        elif k == "arc_dots":
            sp = ns[f"{st['arc']}.span"]; rr = E(st["rr"]); x0, y0 = E(st.get("cx", "cx")), E(st["cy"])
            for side in (-1, 1):
                t = side * (sp / 2 + st["extra"])
                p.append(f'<circle cx="{x0 + rr * math.sin(t):.1f}" cy="{y0 + st["sign"] * rr * math.cos(t):.1f}" r="{st["r"]}" fill="{color(st["fill"])}"/>')
        elif k == "icon":
            p.append(place(picture_name(d, st["name"]), pal, E(st.get("cx", "cx")), E(st["top"]), E(st["height"]), E(st["max_w"]) if "max_w" in st else None))
        elif k == "art":
            p.append(place_art(picture_name(d, st["name"]), art_key(d), pal, E(st.get("cx", "cx")), E(st["cy"]), E(st["w"]), E(st["h"])))
        elif k == "icon_row":
            names = step_names(d, st); y = E(st["y"]); n = len(names)
            for i, name in enumerate(names):
                p.append(place(name, pal, E(st.get("cx", "cx")) + (i - (st["count"] - 1) / 2) * st["step"], y, E(st["height"]), E(st["max_w"]) if "max_w" in st else None))
            expose(st.get("id"), y=y, height=E(st["height"]), count=n)
        elif k == "garland":
            x0, x1, y0, sag = E(st["x0"]), E(st["x1"]), E(st["y0"]), E(st["sag"]); x_ = E(st.get("cx", "cx"))
            p.append(f'<path d="M {x0} {y0} Q {x_} {y0 + 2 * sag} {x1} {y0}" fill="none" stroke="{color(st.get("fill", "ink"))}" stroke-width="{lw(st["width"])}" stroke-linecap="round"/>')
            hang = step_names(d, st)
            for i, name in enumerate(hang):
                q = st["q0"] + i * (st["span"] / (len(hang) - 1))
                x = (1 - q) ** 2 * x0 + 2 * q * (1 - q) * x_ + q ** 2 * x1
                y = (1 - q) ** 2 * y0 + 2 * q * (1 - q) * (y0 + 2 * sag) + q ** 2 * y0
                p.append(place(name, pal, x, y + st["dy"], E(st["height"]), E(st["max_w"]) if "max_w" in st else None))
            expose(st.get("id"), y0=y0, sag=sag, height=E(st["height"]))
        elif k == "snowflakes":
            for entry in st["at"]:
                dx, y, r = (E(v) for v in entry[:3])
                p.append(snowflake(cx + dx, y, r, color(entry[3] if len(entry) > 3 else st["fill"])))
        elif k == "stars_beside":
            r_ = st["ref"]; half = ns[f"{r_}.w"] / 2; yb = ns[f"{r_}.y"]
            for kk in range(1, st["n"] + 1):
                x = half + st["gap"] + (kk - 1) * st["step"]
                if cx + x < W - st["margin"]:
                    p += [star(cx - x, yb + st["dy"], st["r"], color(st["fill"])), star(cx + x, yb + st["dy"], st["r"], color(st["fill"]))]
        elif k == "rules_beside":
            r_ = st["ref"]; tw = ns[f"{r_}.w"]; y = ns[f"{r_}.y"] - ns[f"{r_}.cap"] / 2; c = color(st["fill"])
            for side in (-1, 1):
                xa, xb = cx + side * (tw / 2 + st["gap"]), cx + side * st["reach"]
                p.append(f'<line x1="{xa:.1f}" y1="{y:.1f}" x2="{xb:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="{lw(st["width"])}" stroke-linecap="round"/>')
                p.append(star(xb + side * st["star_gap"], y, st["star_r"], c))
        elif k == "border":
            p.append(border(st["margin"], st["r"], st["width"], E(st["H"]), color(st["fill"])))
        elif k == "lights":
            pts = [(E(a), E(b)) for a, b in st["points"]]
            p.append(lights(*pts, color(st.get("fill", "ink")), n=st.get("n", 4), width=st.get("width", 13)))
        else:
            raise ValueError(f"layout {lay['name']}: unknown step kind {k!r}")
    return "\n".join(p), ev(lay["height"], ns)


def layout_errs(lay) -> list[str]:
    """What is wrong with a layout file; [] when it can be used."""
    errs = []
    for key in ("name", "brief", "sells_as", "words", "pictures", "height", "steps"):
        if key not in lay: errs.append(f"missing {key!r}")
    if lay.get("words") not in ("parts", "lines"): errs.append(f"words must be parts or lines, not {lay.get('words')!r}")
    if lay.get("pictures") not in ("icons", "art"): errs.append(f"pictures must be icons or art, not {lay.get('pictures')!r}")
    for i, st in enumerate(lay.get("steps") or []):
        if not isinstance(st, dict) or st.get("kind") not in STEP_KINDS: errs.append(f"step {i + 1}: unknown kind {getattr(st, 'get', lambda k: st)('kind')!r}")
        elif st["kind"] in ("text", "text_rows", "arc") and st.get("face") not in FACES: errs.append(f"step {i + 1}: unknown face {st.get('face')!r}")
    if not errs:
        sample = {"top": "Sample Top Line", "part1": "Sample", "part2": "Design", "bottom": "A Sample Bottom Line", "lines": ["Sample", "Big", "And", "Huge"],
                  "main": "Sample Design", "hero_icon": "star", "side_icon": "star", "small_icons": ["star"] * 5, "template": lay["name"], "palette": "gingerbread"}
        try:
            global _cur; _cur = sample; draw(lay, sample, PALETTES["gingerbread"])
        except Exception as e:
            errs.append(f"does not draw: {type(e).__name__}: {str(e)[:160]}")
        finally:
            _cur = None
    return errs


def load_layouts() -> dict:
    """{name: layout} from layouts/*.yaml. A file with a problem is left out and named on stderr, so one bad file does not stop the rest."""
    out = {}
    for f in sorted(LAYOUT_DIR.glob("*.yaml")):
        try:
            lay = yaml.safe_load(f.read_text()); lay.setdefault("name", f.stem)
        except Exception as e:
            print(f"layouts/{f.name}: cannot read: {e}", file=sys.stderr); continue
        out[lay["name"]] = lay
    return out


LAYOUTS = load_layouts()
TEMPLATES = {n: l.get("brief", "") for n, l in LAYOUTS.items()}        # what the text model is told about each layout
STYLE_NAMES = {n: l.get("sells_as", n) for n, l in LAYOUTS.items()}     # the style name on the BENCH card and in the copy
def is_lines(t): return LAYOUTS.get(t, {}).get("words") == "lines"      # the stack kind: four rows instead of top/part1/part2/bottom
def is_art(t): return LAYOUTS.get(t, {}).get("pictures") == "art"       # full-color illustrations: PNG only, no cut files
'''


def between(src, start, end):
    i, j = src.find(start), src.find(end)
    if src.count(start) != 1 or src.count(end) != 1 or j < i:
        sys.exit(f"typeset.py: block markers not found exactly once: {start[:50]!r} .. {end[:50]!r}")
    return i, j + len(end)


src = TS.read_text(); out = src
# 1. the five template functions (and the helpers between them) -> the interpreter
i, j = between(out, "# ---------------------------------------------------------------- templates: (svg body, height)\n", 'TPL = {"sign": tpl_sign, "crest": tpl_crest, "poster": tpl_poster, "frame": tpl_frame, "stack": tpl_stack}\n')
out = out[:i] + INTERPRETER + out[j:]
# 2. the TEMPLATES dict and STYLE_NAMES -> derived from the files (defined in the interpreter block)
i, j = between(out, "TEMPLATES = {\n", '"lines\\" (see STACK LAYOUT); three large illustrations sit between rows 3 and 4",\n}\n')
out = out[:i] + "LAYOUT_DIR = ROOT / \"layouts\"                                        # rev3: one file per layout; read at start (LAYOUTS, below)\n" + out[j:]
EDITS = [
    ("typeset-rev2-2026-11-06.py\n", "typeset-rev3-2026-11-06.py\n"),
    ("rev2 2026-11-06 08:49 PST — wired into the factory (Hov):",
     "rev3 2026-11-06 PST — layouts are files (Hov: piece 1 of \"the factory reads the references\"): layouts/<name>.yaml, read at start and drawn by\n"
     "  one interpreter (`draw`), with small expressions for the positions that depend on fitted sizes. brief, check, needed, cut and queue read the\n"
     "  file's fields (words, pictures, on_request, prints_est, finish, brief, sells_as). `check` validates the files. Same drawing as rev2.\n"
     "rev2 2026-11-06 08:49 PST — wired into the factory (Hov):"),
    ("  layout   templates in this file (sign, crest, poster): fixed slots, each line fitted to its slot from the real letter widths",
     "  layout   files in layouts/<name>.yaml (sign, crest, poster, frame, stack): fixed slots, each line fitted to its slot from the real letter widths"),
    ("import argparse\nimport io\n", "import argparse\nimport ast\nimport io\n"),
    ("import math\nimport re\n", "import math\nimport operator\nimport re\n"),
    ("from pathlib import Path\n\nROOT = Path(__file__).resolve().parent.parent\nsys.path.insert(0, str(ROOT / \"agents\"))\n",
     "from pathlib import Path\n\nimport yaml\n\nROOT = Path(__file__).resolve().parent.parent\nsys.path.insert(0, str(ROOT / \"agents\"))\n"),
    ('''STYLE_NAMES = {"sign": "vintage sign lettering with small icons", "crest": "round crest lettering with small icons", "poster": "bold poster lettering with small icons",
               "frame": "framed card lettering with five illustrations", "stack": "stacked slab lettering with illustrations and string lights"}
''', ''),
    ("        body, h = TPL[d[\"template\"]](d, aged(PALETTES[d[\"palette\"]]) if old else PALETTES[d[\"palette\"]])\n",
     "        body, h = draw(LAYOUTS[d[\"template\"]], d, aged(PALETTES[d[\"palette\"]]) if old else PALETTES[d[\"palette\"]])   # rev3\n"),
    ('    if template == "stack": return check_stack(x, bank, used_main, entries, four, icons)\n',
     '    if is_lines(template): return check_stack(x, bank, used_main, entries, four, icons)   # rev3\n'),
    ('                elif template in ("sign", "crest") and DATED.match(x[k].strip()):',
     '                elif LAYOUTS.get(template, {}).get("prints_est") and DATED.match(x[k].strip()):'),
    ('    tnames, pnames = ([args.layout] if args.layout else [t for t in TEMPLATES if t not in ("frame", "stack")]), list(PALETTES)\n'
     '    system = SYSTEM_HEAD + (SYSTEM_THEMED if support else SYSTEM_PLAIN) + (SYSTEM_STACK if "stack" in tnames else "") + SYSTEM_ICONS + (SYSTEM_LISTS if icons else "")\n',
     '    tnames, pnames = ([args.layout] if args.layout else [t for t in LAYOUTS if not LAYOUTS[t].get("on_request")]), list(PALETTES)   # rev3\n'
     '    rows = any(is_lines(t) for t in tnames)\n'
     '    system = SYSTEM_HEAD + (SYSTEM_THEMED if support else SYSTEM_PLAIN) + (SYSTEM_STACK if rows else "") + SYSTEM_ICONS + (SYSTEM_LISTS if icons else "")\n'),
    ('**({"STACKS": [" / ".join(f) for f in four]} if four and "stack" in tnames else {})', '**({"STACKS": [" / ".join(f) for f in four]} if four and rows else {})'),
    ('''                mainx = " ".join((" ".join(x["lines"]) if p["template"] == "stack" else f"{x['part1']} {x['part2']}").lower().split())''',
     '''                mainx = " ".join((" ".join(x["lines"]) if is_lines(p["template"]) else f"{x['part1']} {x['part2']}").lower().split())'''),
    ('''            words = ({"lines": [l.strip() for l in x["lines"]], "main": " ".join(l.strip() for l in x["lines"]), "finish": "worn"} if p["template"] == "stack" else
                     {"top": x["top"].strip(), "part1": x["part1"].strip(), "part2": x["part2"].strip(), "bottom": x["bottom"].strip(), "main": f"{x['part1'].strip()} {x['part2'].strip()}"})
''', '''            words = ({"lines": [l.strip() for l in x["lines"]], "main": " ".join(l.strip() for l in x["lines"])} if is_lines(p["template"]) else
                     {"top": x["top"].strip(), "part1": x["part1"].strip(), "part2": x["part2"].strip(), "bottom": x["bottom"].strip(), "main": f"{x['part1'].strip()} {x['part2'].strip()}"})
            if LAYOUTS[p["template"]].get("finish"): words["finish"] = LAYOUTS[p["template"]]["finish"]   # rev3: the layout's finish (stack: worn)
'''),
    ('''            style = args.art or (THEME_ART.get(theme, "") if p["template"] in ("frame", "stack") else "")''',
     '''            style = args.art or (THEME_ART.get(theme, "") if is_art(p["template"]) else "")'''),
    ('''    out = []
    for d in specs:
        if d["template"] == "frame": out += [("art", art_key(d), n) for n in [d["hero_icon"], d["side_icon"], *d["small_icons"][:3]]]
        elif d["template"] == "stack": out += [("art", art_key(d), n) for n in [d["hero_icon"], d["side_icon"], third(d)]]
        elif d.get("art_style"): out += [("art", art_key(d), n) for n in [d["hero_icon"], d["side_icon"], *d["small_icons"]]]   # a flat layout drawn with pictures
        else: out += [("icon", "", n) for n in [d["hero_icon"], d["side_icon"], *d["small_icons"]]]
    return list(dict.fromkeys(out))
''', '''    out = []
    for d in specs:
        out += pictures_of(d)                                            # rev3: what the layout file places, nothing it never shows
    return list(dict.fromkeys(out))
'''),
    ('''        if d["template"] in ("frame", "stack") or d.get("art_style"):
            log(f"  {stem}  skipped: this design has full-color pictures, which can't be cut"); continue
''', '''        if is_art(d["template"]) or d.get("art_style"):
            log(f"  {stem}  skipped: this design has full-color pictures, which can't be cut"); continue
'''),
    ('''    fmts = ("png",) if d["template"] in ("frame", "stack") else ("svg", "png")   # a flat design ships both an SVG and a PNG''',
     '''    fmts = ("png",) if is_art(d["template"]) else ("svg", "png")   # a flat design ships both an SVG and a PNG'''),
    ('''    bank = phrases(args.niche); support, mains = wordfile(args.niche)
    roles = {"small line": ("caps", "slab", "sans"), "part1": ("serif", "poster", "script"), "part2": ("script", "serif")}
''', '''    bank = phrases(args.niche); support, mains = wordfile(args.niche)
    bad = 0
    for f in sorted(LAYOUT_DIR.glob("*.yaml")):                        # rev3: the layout files
        if f.stem not in LAYOUTS: bad += 1; print(f"  PROBLEM  layouts/{f.name}: cannot be read")
        for e in layout_errs(LAYOUTS.get(f.stem, {})): bad += 1; print(f"  PROBLEM  layouts/{f.name}: {e}")
    print(f"layouts: {len(LAYOUTS)} ({', '.join(LAYOUTS)})")
    roles = {"small line": ("caps", "slab", "sans"), "part1": ("serif", "poster", "script"), "part2": ("script", "serif")}
'''),
    ('''        return sorted({ch for r in roles[kind] for t in (text, text.upper()) for ch in t if ch != " " and ord(ch) not in face(r).tt.getBestCmap()})
    bad = 0
''', '''        return sorted({ch for r in roles[kind] for t in (text, text.upper()) for ch in t if ch != " " and ord(ch) not in face(r).tt.getBestCmap()})
'''),
    ('    b.add_argument("--layout", default="", choices=["", *TEMPLATES], help="only this layout (frame and stack are only made when asked for)")',
     '    b.add_argument("--layout", default="", choices=["", *LAYOUTS], help="only this layout (a layout marked on_request is only made when asked for)")'),
]
for old, new in EDITS:
    n = out.count(old)
    if n != 1:
        sys.exit(f"typeset.py: anchor found {n} times, expected 1:\n{old[:200]}")
    out = out.replace(old, new)
if DRY:
    sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), out.splitlines(True), "a/typeset.py", "b/typeset.py"))
    sys.exit(0)
bak = ROOT / "out" / f"typeset.py.bak-{time.strftime('%Y-%m-%d-%H%M%S')}-pre-layouts"
shutil.copy2(TS, bak); print(f"backup {bak}")
try:
    TS.write_text(out); py_compile.compile(str(TS), doraise=True)
except Exception as e:
    shutil.copy2(bak, TS)
    sys.exit(f"FAILED, restored from backup: {e}")
print("typeset.py rev3 applied; compiles")
