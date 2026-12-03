#!/usr/bin/env python3
"""
patch_drops_truesize-rev1-2026-11-28.py  (2026-11-28 PST)
Hov 2026-11-28: "is there any reason why i should need the ability to reposition the designs when i select a garment in the pieces
section?"; "ok build the true-size preview". DROPS rev9: a piece is drawn on the garment photo at the size its print spec says, in the place
the print location says, on the front or back photo as the location needs. Nothing is dragged: size comes from the spec, place from config
`placement:`, scale from the blank's body length for the size shown (the 1301GD photos are on a body form, so the visible width is not the
laid-flat chest; the length from the top of the shoulder to the hem is what the photo keeps). `drops.py measure` finds the shirt in each
garment photo and the art's edges in each piece. Anchor-checked, idempotent, backups in out/patches/truesize-<stamp>/, py_compile, restore.
"""
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"truesize-{datetime.now():%Y-%m-%d-%H%M}"

FUNCS = r'''# ---------------------------------------------------------------- true-size preview (rev9): where the shirt is in a photo, where the art is in a piece
def art_box(path: Path) -> list:
    """The art's edges inside an image, as fractions [left, top, right, bottom] (what export trims to). No transparency: the whole image."""
    with Image.open(path) as im:
        if not ("A" in im.getbands() or "transparency" in im.info):
            return [0.0, 0.0, 1.0, 1.0]
        a = im.convert("RGBA").getchannel("A").point(lambda v: 255 if v > 8 else 0); w, h = a.size; b = a.getbbox()
    return [round(b[0] / w, 4), round(b[1] / h, 4), round(b[2] / w, 4), round(b[3] / h, 4)] if b else [0.0, 0.0, 1.0, 1.0]


def shirt_fit(path: Path) -> dict | None:
    """Where the shirt is in a garment photo on a plain background, as fractions of the image: top (highest point of the shoulders), bottom
    (the hem), and the left and right edges of the body below the sleeves. None when no shirt stands out from the background."""
    from PIL import ImageChops
    with Image.open(path) as im:
        im = im.convert("RGB"); im.thumbnail((500, 500)); w, h = im.size
    diff = ImageChops.difference(im, Image.new("RGB", im.size, im.getpixel((2, 2)))).convert("L").point(lambda v: 255 if v > 8 else 0)
    px = diff.load(); rows = []
    for y in range(h):
        xs = [x for x in range(w) if px[x, y]]
        rows.append((xs[0], xs[-1]) if len(xs) > w * 0.02 else None)
    ys = [y for y, r in enumerate(rows) if r]
    if len(ys) < h * 0.2:
        return None
    top, bot = ys[0], ys[-1]; H = bot - top
    band = [rows[y] for y in range(top + int(H * 0.55), top + int(H * 0.85)) if rows[y]]
    if not band:
        return None
    L = sorted(r[0] for r in band)[len(band) // 2]; R = sorted(r[1] for r in band)[len(band) // 2]
    return {"top": round(top / h, 4), "bottom": round((bot + 1) / h, 4), "left": round(L / w, 4), "right": round((R + 1) / w, 4), "from": "photo"}


def _fit_ok(f: dict | None) -> bool:
    return bool(f) and 0.25 < f["right"] - f["left"] < 0.95 and f["bottom"] - f["top"] > 0.3


def measure() -> dict:
    """Finds the shirt in every garment photo and the art in every piece, and saves both. A photo whose body width is far from the others
    of its blank and side (a pale shirt on a white background) takes their middle values instead. Run again after any change to the photos."""
    out = {"garments": 0, "borrowed": [], "unmeasured": [], "pieces": 0}
    def mutate(data):
        G = data.get("garments") or []
        for g in G:
            f = ROOT / g["preview"]; g["fit"] = shirt_fit(f) if f.exists() else None
        for g in G:
            mates = [m["fit"] for m in G if m is not g and m["blank"] == g["blank"] and m["side"] == g["side"] and _fit_ok(m.get("fit")) and m["fit"]["from"] == "photo"]
            mid = (lambda k: sorted(m[k] for m in mates)[len(mates) // 2]) if mates else None
            f = g.get("fit")
            if mid and (not _fit_ok(f) or abs((f["right"] - f["left"]) - (mid("right") - mid("left"))) > 0.08):
                g["fit"] = {k: mid(k) for k in ("top", "bottom", "left", "right")} | {"from": "others"}; out["borrowed"].append(g["garment_id"])
            elif not _fit_ok(f):
                g["fit"] = None; out["unmeasured"].append(g["garment_id"])
            out["garments"] += 1
        for d in data.get("drops") or []:
            for p in d.get("pieces") or []:
                f = ROOT / p["preview"]
                if f.exists():
                    p["bbox"] = art_box(f); out["pieces"] += 1
    update_json(DROPS, EMPTY, mutate)
    return out


def placement() -> dict:
    """config `placement:`: for each print location, the photo side it shows on and where the print's top sits (inches below the top of the
    shoulders, or above the hem), and how far off center. A location with no entry, or side null, is not drawn."""
    return cfg().get("placement") or {}


def blank_sizes() -> dict:
    return {k: {"sizes": v.get("sizes") or [], "length_in": v.get("length_in") or {}, "chest_in": v.get("chest_in") or {}} for k, v in cfg()["blanks"].items()}


'''

YAML_ADD = '''
# True-size preview (rev9, 2026-11-28; Hov: "ok build the true-size preview"). A piece is drawn on the garment photo at the size its print
# spec says. These say WHERE each location's print sits; the numbers are Claude's starting values from common practice, not measured from
# Hov's pressings: change them to match how he places a transfer. side: which photo shows it (null = not drawn). top_in: inches from the
# top of the shoulders (the highest point of the shirt in the photo) down to the top of the print. from_hem_in: inches from the hem up to
# the bottom of the print. x_in: inches right of center as you look at the photo. preview_size: the size the page shows first.
preview_size: L
placement:
  front_chest:  {side: front, top_in: 6.5, x_in: 0}
  full_front:   {side: front, top_in: 6.5, x_in: 0}
  back:         {side: back, top_in: 4.5, x_in: 0}
  back_neck:    {side: back, top_in: 2.5, x_in: 0}
  hem:          {side: front, from_hem_in: 2, x_in: 0}
  left_sleeve:  {side: null}
  right_sleeve: {side: null}
'''


def edits_drops():
    return [
        ('"""\ndrops-rev8-2026-11-28.py\n',
         '"""\ndrops-rev9-2026-11-28.py\nrev9 2026-11-28 PST: true-size preview (Hov: "ok build the true-size preview"): `measure` finds the shirt in each garment photo\n'
         '  (`fit`) and the art in each piece (`bbox`); config `placement:` says where each print location sits. BENCH draws the piece at its spec\'s size.\n'),
        ('  drops.py brief [niche]                            rev2:',
         '  drops.py measure                                  rev9: find the shirt in each garment photo and the art in each piece (for the true-size preview)\n'
         '  drops.py brief [niche]                            rev2:'),
        ('# ---------------------------------------------------------------- garments (rev7)', FUNCS + '# ---------------------------------------------------------------- garments (rev7)'),
        ('"verdict": None, "note": note, "notes": [{"at": now(), "text": note}] if note else [], "spec": None, "dtf": [], "added_at": now()}',
         '"verdict": None, "note": note, "notes": [{"at": now(), "text": note}] if note else [], "spec": None, "dtf": [], "added_at": now(),\n'
         '             "bbox": art_box(pv)}'),
        ('"tone": "dark" if mid < 110 else "light", "added_at": now()}', '"tone": "dark" if mid < 110 else "light", "added_at": now(), "fit": (lambda f: f if _fit_ok(f) else None)(shirt_fit(pv))}'),
        ('    sub.add_parser("garments"); sub.add_parser("ungarment").add_argument("garment")\n',
         '    sub.add_parser("garments"); sub.add_parser("ungarment").add_argument("garment"); sub.add_parser("measure")\n'),
        ('        elif x.cmd == "garments":\n',
         '        elif x.cmd == "measure":\n            m = measure()\n'
         '            print(f"{m[\'garments\']} garment photo(s) and {m[\'pieces\']} piece(s) measured"\n'
         '                  + (f"; took the others\' values for {\', \'.join(m[\'borrowed\'])}" if m["borrowed"] else "")\n'
         '                  + (f"; no shirt found in {\', \'.join(m[\'unmeasured\'])} (shown by eye)" if m["unmeasured"] else ""))\n'
         '        elif x.cmd == "garments":\n'),
    ]


def edits_app():
    return [
        ('bench/app.py — BENCH v2.26 (',
         'bench/app.py — BENCH v2.27 (2026-11-28: true-size preview on /drops, a piece drawn on the garment at its print spec\'s size; Hov: "ok build the true-size preview"). v2.26 ('),
        ('"garments": [{**{k: g.get(k) for k in ("garment_id", "color", "side", "blank", "from", "px", "tone")}, "img": _drop_url(g.get("preview"))}\n'
         '                        for g in data.get("garments") or []]}                               # v2.25\n',
         '"garments": [{**{k: g.get(k) for k in ("garment_id", "color", "side", "blank", "from", "px", "tone", "fit")}, "img": _drop_url(g.get("preview"))}\n'
         '                        for g in data.get("garments") or []],                               # v2.25\n'
         '           "placement": D.placement(), "blank_sizes": D.blank_sizes(), "preview_size": C.get("preview_size") or ""}   # v2.27\n'),
        ('("piece_id", "source", "from", "px", "transparent", "verdict", "note", "notes", "spec", "ocr_checked", "request")',
         '("piece_id", "source", "from", "px", "transparent", "verdict", "note", "notes", "spec", "ocr_checked", "request", "bbox")'),
    ]


HTML_JS = r'''const colorKey = g => g.blank + '|' + g.color;
function colorGroups(){                                             // one swatch a color: its front and back photos together
  const m = new Map();
  for(const g of G){ if(!g.color) continue; const k = colorKey(g); if(!m.has(k)) m.set(k, {key: k, color: g.color, blank: g.blank}); if(!m.get(k)[g.side]) m.get(k)[g.side] = g; }
  return [...m.values()];
}
function sizesFor(blank){ const b = BS[blank]; return b ? b.sizes.filter(s => b.length_in[s]) : []; }
function trueShot(p, grp){
  // The piece on the garment photo at the size its print spec says. Scale: the blank's body length for the size shown, over the shirt's
  // height in the photo (top of the shoulders to the hem). Place: config placement, per print location. Nothing is dragged.
  const sizes = sizesFor(grp.blank), sz = sizes.includes(psize) ? psize : (sizes.includes(PSIZE0) ? PSIZE0 : sizes[0]);
  const prints = (p.spec && p.spec.prints) || [], notes = [], shots = [];
  const guess = !prints.length || !sz;
  const sides = guess ? ['front'] : [...new Set(prints.map(x => (PL[x.location] || {}).side).filter(Boolean))].sort((a, b) => a === 'front' ? -1 : 1);
  for(const x of prints) if(!(PL[x.location] || {}).side) notes.push(`${LOC[x.location] || x.location} is not drawn`);
  for(const side of sides){
    const g = grp[side] || (guess ? grp.back : null);
    if(!g){ notes.push(`no ${side} photo of ${grp.color}`); continue; }
    const f = g.fit, ar = g.px ? g.px[1] / g.px[0] : 1.25, bb = p.bbox || [0, 0, 1, 1], pw = p.px ? p.px[0] : 1, ph = p.px ? p.px[1] : 1;
    const a = ((bb[2] - bb[0]) * pw) / ((bb[3] - bb[1]) * ph);     // the trimmed art's width over its height
    let imgs = '';
    if(guess || !f){
      const w = 34, cx = f ? (f.left + f.right) / 2 * 100 : 50, top = f ? (f.top + (f.bottom - f.top) * 0.22) * 100 : 27, iw = w / (bb[2] - bb[0]);
      imgs = `<img src="${esc(p.img)}" alt="" style="left:${cx - w / 2 - bb[0] * iw}%;top:${top - bb[1] * (iw / (pw / ph)) / ar}%;width:${iw}%">`;
      if(!guess) notes.push('the shirt could not be measured in this photo, so the size is a guess');
    } else {
      const hin = (f.bottom - f.top) / BS[g.blank].length_in[sz];  // image heights per inch
      const win = hin * ar * 100;                                  // % of the photo's width per inch
      for(const x of prints.filter(x => (PL[x.location] || {}).side === side)){
        const P = PL[x.location], aw = Math.min(x.w_in, x.h_in * a), ah = aw / a;          // the art fitted inside the print box, in inches
        const iw = aw / (bb[2] - bb[0]), ih = ah / (bb[3] - bb[1]);                       // the whole preview image, in inches
        const topIn = P.from_hem_in != null ? (f.bottom - f.top) / hin - P.from_hem_in - ah : (P.top_in || 0);
        const left = (f.left + f.right) / 2 * 100 + ((P.x_in || 0) - aw / 2 - bb[0] * iw) * win;
        const top = (f.top + (topIn - bb[1] * ih) * hin) * 100;
        imgs += `<img src="${esc(p.img)}" alt="" style="left:${left.toFixed(2)}%;top:${top.toFixed(2)}%;width:${(iw * win).toFixed(2)}%">`;
      }
    }
    shots.push(`<div class="gshot" style="aspect-ratio:${g.px ? g.px[0] + '/' + g.px[1] : '4/5'};background-image:url('${esc(g.img)}')" role="img" aria-label="Piece ${esc(p.piece_id)} on the ${esc(side)} of ${esc(grp.color)}">${imgs}</div>`);
  }
  const cap = guess ? (sz ? 'No print spec yet: size and place are a guess. Save a print spec to see it at true size.' : 'This blank has no lengths on file, so the size is a guess.')
    : `True size on a ${esc(sz)}: ` + prints.filter(x => (PL[x.location] || {}).side).map(x => `${esc(LOC[x.location] || x.location)} ${x.w_in}×${x.h_in} in`).join(' · ');
  return `<div class="gshots n${shots.length}">${shots.join('') || '<div class="shot"><span class="quiet">nothing to draw</span></div>'}</div><div class="quiet cap">${cap}${notes.length ? ' · ' + notes.map(esc).join(' · ') : ''}</div>`;
}
function shirtPicker(){
  if(!D.pieces.length) return '';                                  // nothing to show a shirt behind yet
  const GR = colorGroups(), grp = GR.find(x => x.key === bg), sizes = grp ? sizesFor(grp.blank) : [];
  const cur = sizes.includes(psize) ? psize : (sizes.includes(PSIZE0) ? PSIZE0 : sizes[0]);
  return `<div class="row quiet">Shirt behind the art:
      ${GR.map(x => `<button class="chip sw ${bg === x.key ? 'on' : ''}" data-bg="${esc(x.key)}" aria-pressed="${bg === x.key}">${(x.front || x.back).img ? `<img src="${esc((x.front || x.back).img)}" alt="">` : ''}${esc(x.color)}</button>`).join('')}
      <button class="chip sw ${bg === 'dark' ? 'on' : ''}" data-bg="dark" aria-pressed="${bg === 'dark'}"><i style="background:#2a2a2c"></i>Plain dark</button><button class="chip sw ${bg === 'light' ? 'on' : ''}" data-bg="light" aria-pressed="${bg === 'light'}"><i style="background:#c9c7c3"></i>Plain light</button>
    </div>
    ${grp && sizes.length ? `<div class="row quiet">Shown on size: ${sizes.map(s => `<button class="chip ${s === cur ? 'on' : ''}" data-psize="${esc(s)}" aria-pressed="${s === cur}">${esc(s)}</button>`).join('')}</div>
      <p class="quiet">A piece with a print spec is drawn at that size, where that print location sits. The photos are of a shirt on a form, so read it as right to within about an inch.</p>` : (GR.length ? '' : '<p class="quiet">Plain colors until you add a garment photo and name its color.</p>')}`;
}
'''


def edits_html():
    return [
        ('<!-- bench/drops.html rev10 — 2026-11-28 PST — ',
         '<!-- bench/drops.html rev11 — 2026-11-28 PST — true-size preview: pick a shirt color and a size, and a piece with a print spec is drawn on the front or back photo at that size, where its print location sits; one swatch a color (Hov: "ok build the true-size preview"). rev10 — 2026-11-28 PST — '),
        ("  .bg-garment .shot{background:#1b1817 var(--gimg) center/cover no-repeat;align-items:flex-start} .bg-garment .shot img{max-width:36%;max-height:38%;margin-top:27%}\n",
         "  .gshots{display:grid;gap:6px} .gshots.n2{grid-template-columns:1fr 1fr}\n"
         "  .gshot{position:relative;overflow:hidden;border-radius:8px;background:#1b1817 center/100% 100% no-repeat;width:100%} .gshot img{position:absolute;height:auto;max-width:none;display:block}\n"
         "  .cap{margin-top:6px}\n"),
        ("BLANKS = [], G = [], Q = [],", "BLANKS = [], G = [], PL = {}, BS = {}, PSIZE0 = '', psize = localGet('drops-size') || '', Q = [],"),
        ("G = d.garments || []; if(bg !== 'dark' && bg !== 'light' && !G.some(g => g.garment_id === bg)) bg = 'dark';",
         "G = d.garments || []; PL = d.placement || {}; BS = d.blank_sizes || {}; PSIZE0 = d.preview_size || ''; if(bg !== 'dark' && bg !== 'light' && !G.some(g => g.color && colorKey(g) === bg)) bg = 'dark';"),
        ("  const gbg = G.find(g => g.garment_id === bg);\n", "  const gbg = colorGroups().find(x => x.key === bg); GBG = gbg || null;\n"),
        ("""    <div class="grid bg-${gbg ? 'garment' : bg}" ${gbg && gbg.img ? `style="--gimg:url('${esc(gbg.img)}')"` : ''}>${ps.map(card).join('')""",
         """    <div class="grid bg-${gbg ? 'garment' : bg}">${ps.map(card).join('')"""),
        ("""    <div class="shot">${p.img ? `<img src="${esc(p.img)}" alt="Piece ${esc(p.piece_id)}, from ${esc(p.from)}" loading="lazy">` : '<span class="quiet">no preview</span>'}</div>\n    <div class="meta"><span class="pid">${esc(p.piece_id)}</span><span class="tag">${esc(p.source)}""",
         """    ${GBG && p.img ? trueShot(p, GBG) : `<div class="shot">${p.img ? `<img src="${esc(p.img)}" alt="Piece ${esc(p.piece_id)}, from ${esc(p.from)}" loading="lazy">` : '<span class="quiet">no preview</span>'}</div>`}\n    <div class="meta"><span class="pid">${esc(p.piece_id)}</span><span class="tag">${esc(p.source)}"""),
        ("function gName(g){", "let GBG = null;\nfunction gName(g){"),
        ("function shirtPicker(){\n  if(!D.pieces.length) return '';                                  // nothing to show a shirt behind yet\n  const g = G.find(x => x.garment_id === bg);\n",
         HTML_JS.lstrip("\n") + "function shirtPickerOld(){\n  if(!D.pieces.length) return '';\n  const g = G.find(x => x.garment_id === bg);\n"),
        ("  const b = e.target.closest('[data-act],[data-show],[data-bg]'); if(!b) return;\n",
         "  const b = e.target.closest('[data-act],[data-show],[data-bg],[data-psize]'); if(!b) return;\n"
         "  if(b.dataset.psize){ psize = b.dataset.psize; localSet('drops-size', psize); return render(); }\n"),
        ("if(bg === c.dataset.g){ bg = 'dark'; localSet('drops-bg', bg); } flash('Garment removed', true);", "flash('Garment removed', true);"),
    ]


TESTS = r'''
# ---- rev9: true-size preview (where the shirt is in a garment photo, where the art is in a piece)
def tee(name, shade, bg=255):
    im = Image.new("RGB", (800, 1000), (bg, bg, bg)); dr = ImageDraw.Draw(im)
    dr.rectangle([200, 100, 599, 899], fill=(shade,) * 3); dr.rectangle([60, 100, 739, 340], fill=(shade,) * 3)   # body 400 px wide, sleeves wider, 800 px tall
    p = T / name; im.save(p); return p
sf = drops.shirt_fit(tee("fit-dark.png", 40))
check("the shirt is found in a photo: top, hem and the body below the sleeves", sf and abs(sf["top"] - 0.1) < 0.01 and abs(sf["bottom"] - 0.9) < 0.01 and abs(sf["left"] - 0.25) < 0.01 and abs(sf["right"] - 0.75) < 0.01, sf)
check("a blank photo gives no measurement", drops.shirt_fit(tee("fit-none.png", 255)) is None)
ab = drops.art_box(art("box.png", 1000, 800))
check("the art's edges are found inside a cut-out image", ab == [0.1, 0.125, 0.9, 0.875], ab)
check("an image with no transparency is all art", drops.art_box(art("box.jpg", 600, 400, alpha=False)) == [0.0, 0.0, 1.0, 1.0])
gt = drops.add_garment(tee("tee-fit-front.png", 40), "fit black", "front")
check("a new garment photo is measured when it is added", gt["fit"] and gt["fit"]["from"] == "photo" and abs(gt["fit"]["right"] - gt["fit"]["left"] - 0.5) < 0.02)
pt = drops.add_piece(qd, art("ts.png", 1000, 800))
check("a new piece knows where its art is", pt["bbox"] == [0.1, 0.125, 0.9, 0.875], pt.get("bbox"))
for nm in ("m1", "m2", "m3"):
    drops.add_garment(tee(f"tee-{nm}-back.png", 40), nm, "back")
pale = drops.add_garment(tee("tee-pale-back.png", 251), "pale", "back")
mm = drops.measure()
pg = drops.find_garment(drops.read(), pale["garment_id"])
check("a pale shirt the photo can't measure takes the others' values", pale["garment_id"] in mm["borrowed"] and pg["fit"]["from"] == "others" and abs(pg["fit"]["right"] - pg["fit"]["left"] - 0.5) < 0.02, pg.get("fit"))
check("measuring covers every garment and piece", mm["garments"] == len(drops.garments()) and mm["pieces"] >= 1)
PLc = drops.placement()
check("config says where each location sits and which photo shows it", PLc["back"]["side"] == "back" and PLc["front_chest"]["side"] == "front" and PLc["left_sleeve"]["side"] is None and all(k in PLc for k in drops.cfg()["locations"]))
bs = drops.blank_sizes()
check("the standard blank has a body length for every size", all(bs["american-apparel-1301gd"]["length_in"].get(s) for s in bs["american-apparel-1301gd"]["sizes"]))
gj = json.loads(A.drops_data(drop=qd).body)
check("BENCH sends the fit, the art box, the placements and the lengths", gj["garments"][-1]["fit"] and gj["placement"]["back"]["top_in"] > 0 and gj["blank_sizes"]["american-apparel-1301gd"]["length_in"]["L"] == 30.5
      and gj["preview_size"] == "L" and any(p.get("bbox") for p in gj["drop"]["pieces"]))
'''
TEST_END = 'print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)'

EDITS = {
    "agents/drops.py": ("def shirt_fit(", edits_drops()),
    "bench/app.py": ('"placement": D.placement()', edits_app()),
    "bench/drops.html": ("function trueShot(", edits_html()),
    "tests/test_drops.py": ("# ---- rev9: true-size preview", [(TEST_END, TESTS.lstrip("\n") + TEST_END)]),
    "config/ewhaus.yaml": ("\nplacement:\n", []),
}


def main() -> int:
    plan = {}
    for rel, (marker, edits) in EDITS.items():
        s = (ROOT / rel).read_text()
        if marker in s:
            print(f"{rel}: already patched"); continue
        for old, new in edits:
            if s.count(old) != 1:
                print(f"{rel}: anchor found {s.count(old)} times, nothing changed anywhere: {old[:70]!r}"); return 1
            s = s.replace(old, new)
        if rel == "config/ewhaus.yaml":
            s = s.rstrip("\n") + "\n" + YAML_ADD
        plan[rel] = s
    if not plan:
        return 0
    BK.mkdir(parents=True, exist_ok=True)
    for rel in plan:
        shutil.copy2(ROOT / rel, BK / rel.replace("/", "__"))
    try:
        for rel, s in plan.items():
            (ROOT / rel).write_text(s)
            if rel.endswith(".py"):
                py_compile.compile(str(ROOT / rel), doraise=True)
            print(f"{rel}: patched")
    except Exception as e:
        for rel in plan:
            shutil.copy2(BK / rel.replace("/", "__"), ROOT / rel)
        print(f"FAILED, every file restored: {e}"); return 1
    print(f"backups: {BK.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
