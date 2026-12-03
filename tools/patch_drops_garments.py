#!/usr/bin/env python3
"""
patch_drops_garments-rev1-2026-11-28.py  (2026-11-28 PST)
Hov 2026-11-28: "should this be a situation where i upload the blank garment mockup? ... i am trying to give to the most information possible
for the best possible outcome"; "build garments". DROPS rev7: garments. A garment is a photo or mock-up of a blank ewhaus prints on, with the
color as Hov calls it, the side (front or back) and the blank it is. Garments belong to the brand, not to one drop (queue/20-drops.json
`garments`, files under out/ewhaus/drops/_garments/). On BENCH /drops: a Garments section (upload, name the color, side, remove), "Shirt behind
the art" offers the real garments (shown only when the drop has pieces), and "Ask for candidates" can name the shirt a candidate is made for.
Anchor-checked, idempotent, backups in out/patches/garments-<stamp>/, py_compile, restore on failure.
"""
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"garments-{datetime.now():%Y-%m-%d-%H%M}"

GARMENT_FUNCS = r'''# ---------------------------------------------------------------- garments (rev7): the blanks ewhaus prints on, as photos; brand-wide, not per drop
GDIR = "_garments"               # under OUTDIR, so BENCH's /files/drops serves them; a drop id never starts with an underscore
SIDES = ("front", "back")


def garments() -> list:
    return list(read().get("garments") or [])


def find_garment(data: dict, garment_id: str) -> dict:
    for g in data.get("garments") or []:
        if g["garment_id"] == garment_id:
            return g
    raise KeyError(f"no garment {garment_id}")


def _gcheck(side, blank) -> None:
    if side is not None and side not in SIDES:
        raise ValueError(f"side is one of {', '.join(SIDES)}")
    if blank is not None and blank not in cfg()["blanks"]:
        raise ValueError(f"blank must be one of {', '.join(cfg()['blanks'])}")


def add_garment(src: Path, color: str = "", side: str = "front", blank: str | None = None, name: str | None = None) -> dict:
    """A photo or mock-up of a blank. `color` is the color as Hov calls it (he may name it after the upload). Never printed, never a piece."""
    src = Path(src); blank = blank or next(iter(cfg()["blanks"])); _gcheck(side, blank)
    if src.suffix.lower() not in IMAGE_EXT:
        raise ValueError(f"{src.name}: a garment photo is an image ({', '.join(sorted(IMAGE_EXT))})")
    with Image.open(src) as im:
        im.verify()
    with Image.open(src) as im:
        size = im.size; w, h = size
        mid = im.convert("L").crop((w // 3, h // 3, 2 * w // 3, 2 * h // 3)).resize((1, 1)).getpixel((0, 0))   # the middle of the shirt
    made = {}
    def mutate(data):
        data.setdefault("drops", [])
        data["garment_seq"] = int(data.get("garment_seq") or 0) + 1; gid = f"g{data['garment_seq']:02d}"   # a counter: a removed id is never reused
        dest = OUTDIR / GDIR / f"{gid}-{slug(Path(name or src.name).stem)}{src.suffix.lower()}"; dest.parent.mkdir(parents=True, exist_ok=True)
        pv = OUTDIR / GDIR / "previews" / f"{gid}.png"; pv.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        with Image.open(dest) as im:
            im = im.convert("RGBA"); im.thumbnail((1200, 1200)); im.save(pv)
        g = {"factory": FACTORY, "brand": "ewhaus", "garment_id": gid, "blank": blank, "color": color.strip()[:60], "side": side,
             "file": str(dest.relative_to(ROOT)), "preview": str(pv.relative_to(ROOT)), "from": Path(name or src.name).name, "px": list(size),
             "tone": "dark" if mid < 110 else "light", "added_at": now()}
        data.setdefault("garments", []).append(g); made["g"] = g
    update_json(DROPS, EMPTY, mutate)
    return made["g"]


def set_garment(garment_id: str, color: str | None = None, side: str | None = None, blank: str | None = None) -> dict:
    """None leaves a field as it is."""
    _gcheck(side, blank); out = {}
    def mutate(data):
        g = find_garment(data, garment_id)
        if color is not None:
            g["color"] = color.strip()[:60]
        if side is not None:
            g["side"] = side
        if blank is not None:
            g["blank"] = blank
        g["updated_at"] = now(); out["g"] = g
    update_json(DROPS, EMPTY, mutate)
    return out["g"]


def remove_garment(garment_id: str) -> dict:
    """Takes a garment off every page. Its files move to _garments/removed/, never deleted. A request that named it keeps the id only."""
    out = {}
    def mutate(data):
        g = find_garment(data, garment_id); gone = OUTDIR / GDIR / "removed"; gone.mkdir(parents=True, exist_ok=True)
        for k in ("file", "preview"):
            f = ROOT / g[k]
            if f.exists():
                shutil.move(str(f), str(gone / (f.name if k == "file" else f"{garment_id}-preview.png")))
        data["garments"] = [x for x in data["garments"] if x["garment_id"] != garment_id]; out["g"] = g
    update_json(DROPS, EMPTY, mutate)
    return out["g"]


'''

WAITING_OLD = '''    out = []
    for d in read()["drops"]:
        for q in d.get("requests") or []:
            if q["status"] == "open":
                out.append({"drop_id": d["drop_id"], "title": d["title"], "niche": d["niche"], "story": d["story"], "words_file": d["words_file"],
                            "brief": read_brief(d["niche"])["fields"], "request": q, "refs": [r for r in d.get("refs") or [] if r["ref_id"] in q["refs"]]})
    return out
'''
WAITING_NEW = '''    out = []; data = read(); G = {g["garment_id"]: g for g in data.get("garments") or []}
    for d in data["drops"]:
        for q in d.get("requests") or []:
            if q["status"] == "open":
                out.append({"drop_id": d["drop_id"], "title": d["title"], "niche": d["niche"], "story": d["story"], "words_file": d["words_file"],
                            "brief": read_brief(d["niche"])["fields"], "request": q, "refs": [r for r in d.get("refs") or [] if r["ref_id"] in q["refs"]],
                            "garment": G.get(q.get("garment") or "")})       # rev7: the shirt it is made for (None: not chosen, or removed since)
    return out
'''

APP_ROUTES = r'''class DropGarment(BaseModel):
    garment: str
    color: str | None = None
    side: str | None = None
    blank: str | None = None


@app.post("/api/drops/garment")
def drops_garment(b: DropGarment):
    """v2.25: the color (as Hov calls it), side and blank of a garment photo."""
    import drops as D
    g = _drops_call(D.set_garment, b.garment, b.color, b.side, b.blank)
    return {"garment": g["garment_id"], "color": g["color"], "side": g["side"], "blank": g["blank"]}


class DropGarmentOnly(BaseModel):
    garment: str


@app.post("/api/drops/garment/remove")
def drops_garment_remove(b: DropGarmentOnly):
    """v2.25: takes a garment off every page (its files move to _garments/removed/)."""
    import drops as D
    return {"removed": _drops_call(D.remove_garment, b.garment)["garment_id"]}


class DropRequest(BaseModel):
'''

HTML_GARMENT_JS = r'''function gName(g){ return `${g.color || 'color not named'} · ${g.side}`; }
function garmentCard(g){
  return `<div class="card rcard" data-g="${esc(g.garment_id)}">
    <div class="shot">${g.img ? `<img src="${esc(g.img)}" alt="Garment ${esc(g.garment_id)}: ${esc(gName(g))}" loading="lazy">` : '<span class="quiet">no preview</span>'}</div>
    <div class="meta"><span class="pid">${esc(g.garment_id)}</span><span class="tag">garment</span><span class="tag">${esc(g.from)}</span></div>
    ${g.color ? '' : '<div class="warn">Name its color so you can pick it by name.</div>'}
    <div class="row"><input class="gcolor" aria-label="Color of garment ${esc(g.garment_id)}" placeholder="Color, as you call it" maxlength="60" value="${esc(g.color)}">
      <select class="gside" aria-label="Side">${['front', 'back'].map(s => `<option ${g.side === s ? 'selected' : ''}>${s}</option>`).join('')}</select></div>
    <div class="row"><select class="gblank" aria-label="Blank">${BLANKS.map(b => `<option ${g.blank === b ? 'selected' : ''}>${esc(b)}</option>`).join('')}</select></div>
    <div class="row"><button class="act main" data-act="savegarment">Save</button><span style="flex:1"></span><button class="act plain" data-act="rmgarment">Remove</button></div>
  </div>`;
}
function garmentsSection(){
  return `<h2 class="sec">Garments<small>${G.length} · the blanks ewhaus prints on · shared by every drop</small></h2>
    <p class="quiet">A flat photo or mock-up of each blank, front and back, in each color you print on. Never printed and not a piece. Your pieces are shown on them, and a candidate can be made for the shirt you choose.</p>
    <div class="row"><label class="act" style="display:inline-flex;align-items:center;cursor:pointer">Add garment photos<input type="file" id="gfiles" accept="image/png,image/jpeg,image/webp" multiple hidden></label></div>
    <div class="grid rgrid">${G.map(garmentCard).join('') || '<p class="quiet">No garments yet.</p>'}</div>`;
}
function shirtPicker(){
  if(!D.pieces.length) return '';                                  // nothing to show a shirt behind yet
  const g = G.find(x => x.garment_id === bg);
  return `<div class="row quiet">Shirt behind the art:
      ${G.map(x => `<button class="chip sw ${bg === x.garment_id ? 'on' : ''}" data-bg="${esc(x.garment_id)}" aria-pressed="${bg === x.garment_id}">${x.img ? `<img src="${esc(x.img)}" alt="">` : ''}${esc(gName(x))}</button>`).join('')}
      <button class="chip sw ${bg === 'dark' ? 'on' : ''}" data-bg="dark" aria-pressed="${bg === 'dark'}"><i style="background:#2a2a2c"></i>Plain dark</button><button class="chip sw ${bg === 'light' ? 'on' : ''}" data-bg="light" aria-pressed="${bg === 'light'}"><i style="background:#c9c7c3"></i>Plain light</button>
    </div>${g ? '<p class="quiet">A rough look only: the art is placed on the photo by eye, not to your print spec.</p>' : (G.length ? '' : '<p class="quiet">Plain colors until you add a garment photo above.</p>')}`;
}
const ASK = {refs: [], words: '', ask: '', count: 0, garment: ''};'''


def edits_drops():
    return [
        ('"""\ndrops-rev6-2026-11-28.py\n',
         '"""\ndrops-rev7-2026-11-28.py\nrev7 2026-11-28 PST: garments (Hov: "build garments"): a photo or mock-up of each blank ewhaus prints on, with its color, side and blank.\n'
         '  Brand-wide, not per drop. BENCH shows pieces on them, and a candidate request can name the shirt it is made for.\n'),
        ('  drops.py brief [niche]                            rev2:',
         '  drops.py garments | garment <image>... [--color C] [--side front|back] [--blank B] | ungarment <garment>   rev7: the blanks, as photos\n'
         '  drops.py brief [niche]                            rev2:'),
        ('# ---------------------------------------------------------------- candidate requests (rev6)',
         GARMENT_FUNCS + '# ---------------------------------------------------------------- candidate requests (rev6)'),
        ('count: int | None = None, by: str = "cli") -> dict:\n    """Hov asks for candidates',
         'count: int | None = None, by: str = "cli", garment: str = "") -> dict:\n    """Hov asks for candidates'),
        ('    out = {}\n    def fn(d):\n        if d.get("released_at"):\n            raise ValueError(f"{drop_id} is released")\n        for r in refs:',
         '    garment = (garment or "").strip()\n    if garment:\n        find_garment(read(), garment)                                  # rev7: the shirt it is made for\n'
         '    out = {}\n    def fn(d):\n        if d.get("released_at"):\n            raise ValueError(f"{drop_id} is released")\n        for r in refs:'),
        ('"asked_by": by, "pieces": []}', '"asked_by": by, "pieces": [], "garment": garment}'),
        (WAITING_OLD, WAITING_NEW),
        ('    a.add_argument("--ask", default=""); a.add_argument("--count", type=int)\n',
         '    a.add_argument("--ask", default=""); a.add_argument("--count", type=int); a.add_argument("--garment", default="")\n'
         '    sub.add_parser("garments"); sub.add_parser("ungarment").add_argument("garment")\n'
         '    a = sub.add_parser("garment"); a.add_argument("images", nargs="+"); a.add_argument("--color", default=""); a.add_argument("--side", default="front"); a.add_argument("--blank")\n'),
        ('x.words, x.ask, x.count)\n', 'x.words, x.ask, x.count, garment=x.garment)\n'),
        ('                for r in w["refs"]:\n',
         '                if w["garment"]:\n                    g = w["garment"]; print(f"  made for garment {g[\'garment_id\']}: {g[\'color\'] or \'color not named\'}, {g[\'side\']}, {g[\'tone\']}, {g[\'blank\']}  {g[\'file\']}")\n'
         '                for r in w["refs"]:\n'),
        ('        elif x.cmd == "fill":\n',
         '        elif x.cmd == "garments":\n            for g in garments():\n                print(f"  {g[\'garment_id\']}  {g[\'color\'] or \'(color not named)\'}  {g[\'side\']}  {g[\'tone\']}  {g[\'blank\']}  {g[\'file\']}")\n'
         '            garments() or print("no garments yet")\n'
         '        elif x.cmd == "garment":\n            for f in x.images:\n                g = add_garment(Path(f), x.color, x.side, x.blank); print(f"  {g[\'garment_id\']}  {g[\'file\']}")\n'
         '        elif x.cmd == "ungarment":\n            remove_garment(x.garment); print(f"{x.garment} removed (its files are in _garments/removed)")\n'
         '        elif x.cmd == "fill":\n'),
    ]


def edits_app():
    return [
        ('bench/app.py — BENCH v2.24 (',
         'bench/app.py — BENCH v2.25 (2026-11-28: garments on /drops, photos of the blanks ewhaus prints on; Hov: "build garments"). v2.24 ('),
        ('           "takes": D.ref_takes()}\n',
         '           "takes": D.ref_takes(),\n'
         '           "garments": [{**{k: g.get(k) for k in ("garment_id", "color", "side", "blank", "from", "px", "tone")}, "img": _drop_url(g.get("preview"))}\n'
         '                        for g in data.get("garments") or []]}                               # v2.25\n'),
        ('    if kind not in ("piece", "ref"):\n        raise HTTPException(400, "kind is piece or ref")\n',
         '    if kind not in ("piece", "ref", "garment"):\n        raise HTTPException(400, "kind is piece, ref or garment")\n'),
        ('        if kind == "ref":\n            return {"ref":',
         '        if kind == "garment":                                    # v2.25: brand-wide, the drop is not used\n'
         '            return {"garment": _drops_call(D.add_garment, f, "", "front", None, name)["garment_id"]}\n'
         '        if kind == "ref":\n            return {"ref":'),
        ('class DropRequest(BaseModel):\n', APP_ROUTES),
        ('    count: int = 3\n\n\n@app.post("/api/drops/request")', '    count: int = 3\n    garment: str = ""\n\n\n@app.post("/api/drops/request")'),
        ('b.words, b.ask, b.count, by="bench")}', 'b.words, b.ask, b.count, by="bench", garment=b.garment)}'),
    ]


def edits_html():
    return [
        ('<!-- bench/drops.html rev7 — 2026-11-28 PST — ',
         '<!-- bench/drops.html rev8 — 2026-11-28 PST — Garments: photos of the blanks ewhaus prints on (Hov: "build garments"); "Shirt behind the art" offers them, is drawn as swatches and shows only when the drop has pieces (Hov: "why do i not have options to select?"); a candidate request can name its shirt. rev7 — 2026-11-28 PST — '),
        ("  .bg-dark .shot{background:#2a2a2c} .bg-light .shot{background:#c9c7c3}\n",
         "  .bg-dark .shot{background:#2a2a2c} .bg-light .shot{background:#c9c7c3}\n"
         "  .bg-garment .shot{background:#1b1817 var(--gimg) center/cover no-repeat;align-items:flex-start} .bg-garment .shot img{max-width:36%;max-height:38%;margin-top:27%}\n"
         "  .chip.sw{display:inline-flex;align-items:center;gap:8px;padding:4px 12px 4px 5px;min-height:40px} .chip.sw img,.chip.sw i{width:28px;height:28px;border-radius:50%;object-fit:cover;display:block;border:1px solid var(--line)}\n"
         "  .chip.sw.on{background:var(--peach);border-color:var(--peach);color:#000;font-weight:600}\n"),
        ("BLANKS = [], Q = [],", "BLANKS = [], G = [], Q = [],"),
        ("BLANKS = d.blanks; TAKES = d.takes || [];", "BLANKS = d.blanks; TAKES = d.takes || []; G = d.garments || []; if(bg !== 'dark' && bg !== 'light' && !G.some(g => g.garment_id === bg)) bg = 'dark';"),
        ("    ${askPanel()}\n", "    ${garmentsSection()}\n    ${askPanel()}\n"),
        ("""    <div class="row quiet">Shirt behind the art:
      <button class="chip ${bg==='dark'?'on':''}" data-bg="dark">Washed black</button><button class="chip ${bg==='light'?'on':''}" data-bg="light">Light gray</button>
    </div>
""", "    ${shirtPicker()}\n"),
        ("""    <div class="grid bg-${bg}">${ps.map(card).join('')""",
         """    <div class="grid bg-${gbg ? 'garment' : bg}" ${gbg && gbg.img ? `style="--gimg:url('${esc(gbg.img)}')"` : ''}>${ps.map(card).join('')"""),
        ("  const ps = D.pieces.filter(", "  const gbg = G.find(g => g.garment_id === bg);\n  const ps = D.pieces.filter("),
        ("  document.getElementById('rfiles').addEventListener('change', e => upload(e, 'ref'));\n",
         "  document.getElementById('rfiles').addEventListener('change', e => upload(e, 'ref'));\n  document.getElementById('gfiles').addEventListener('change', e => upload(e, 'garment'));\n"),
        ("const ASK = {refs: [], words: '', ask: '', count: 0};", HTML_GARMENT_JS),
        ("  ASK.refs = ASK.refs.filter(id => refs.some(r => r.ref_id === id));\n",
         "  ASK.refs = ASK.refs.filter(id => refs.some(r => r.ref_id === id)); if(!G.some(g => g.garment_id === ASK.garment)) ASK.garment = '';\n"
         "  const gOf = id => { const g = G.find(x => x.garment_id === id); return g ? gName(g) : id + ' (removed)'; };\n"),
        ("${q.ask ? ' · ' + esc(q.ask) : ''}`;\n", "${q.ask ? ' · ' + esc(q.ask) : ''}${q.garment ? ' · for ' + esc(gOf(q.garment)) : ''}`;\n"),
        ("""    <div class="row"><label class="quiet">How many <select data-ask="count">""",
         """    ${G.length ? `<label class="bq"><b>For which shirt</b><span class="quiet">The candidate is made to sit on this garment and color.</span><select data-ask="garment"><option value="">Not chosen</option>${G.map(g => `<option value="${esc(g.garment_id)}" ${ASK.garment === g.garment_id ? 'selected' : ''}>${esc(gName(g))}</option>`).join('')}</select></label>` : ''}
    <div class="row"><label class="quiet">How many <select data-ask="count">"""),
        ("words: ASK.words, ask: ASK.ask, count: +ASK.count});\n      ASK.refs = []; ASK.words = ''; ASK.ask = '';",
         "words: ASK.words, ask: ASK.ask, count: +ASK.count, garment: ASK.garment});\n      ASK.refs = []; ASK.words = ''; ASK.ask = '';"),
        ("    if(act === 'cancelreq'){",
         """    if(act === 'savegarment'){
      await post('/api/drops/garment', {garment: c.dataset.g, color: c.querySelector('.gcolor').value, side: c.querySelector('.gside').value, blank: c.querySelector('.gblank').value});
      flash('Garment saved', true); return load();
    }
    if(act === 'rmgarment'){
      if(!confirm(`Remove garment ${c.dataset.g} from every drop? Its file is kept in the garments' removed folder.`)) return;
      await post('/api/drops/garment/remove', {garment: c.dataset.g}); if(bg === c.dataset.g){ bg = 'dark'; localSet('drops-bg', bg); } flash('Garment removed', true); return load();
    }
    if(act === 'cancelreq'){"""),
        ("  if(n) flash(kind === 'ref' ? `${n} reference${n > 1 ? 's' : ''} pinned` : `${n} added`, true);",
         "  if(n) flash(kind === 'ref' ? `${n} reference${n > 1 ? 's' : ''} pinned` : kind === 'garment' ? `${n} garment photo${n > 1 ? 's' : ''} added. Name the color on each.` : `${n} added`, true);"),
    ]


TESTS = r'''
# ---- rev7: garments (the blanks ewhaus prints on, as photos; brand-wide)
def photo(name, shade):
    p = T / name; Image.new("RGB", (900, 1100), (shade, shade, shade)).save(p); return p
g1 = drops.add_garment(photo("tee-black-front.jpg", 30), "washed black", "front")
check("a garment is stamped ewhaus and takes the first blank", g1["brand"] == "ewhaus" and g1["garment_id"] == "g01" and g1["blank"] == next(iter(drops.cfg()["blanks"])))
check("its files sit under _garments, apart from every drop", g1["file"].startswith("out/ewhaus/drops/_garments/") and (T / g1["file"]).exists() and (T / g1["preview"]).exists())
check("a dark shirt reads dark and a light one light", g1["tone"] == "dark" and drops.add_garment(photo("tee-bone-back.jpg", 220), "", "back")["tone"] == "light")
refused("a garment with a side that is not front or back", lambda: drops.add_garment(photo("x.jpg", 9), "c", "sleeve"), word="side is one of")
refused("a garment on a blank ewhaus doesn't have", lambda: drops.add_garment(photo("y.jpg", 9), "c", "front", "gildan-5000"), word="blank must be one of")
refused("a garment that is not an image", lambda: drops.add_garment(T / "ewhaus" / "words" / "nope.txt"), word="is an image")
g2 = drops.set_garment("g02", "bone")
check("naming the color leaves the side as it was", g2["color"] == "bone" and g2["side"] == "back")
check("adding garments makes no piece and no reference", all(len(x["pieces"]) + len(x.get("refs") or []) == n for x, n in [(drops.find(drops.read(), qd), len(drops.find(drops.read(), qd)["pieces"]) + len(drops.find(drops.read(), qd).get("refs") or []))]) and len(drops.garments()) == 2)
qg = drops.request(qd, [ra], "", "", 1, garment="g01")
wg = [x for x in drops.waiting() if x["request"]["req_id"] == qg["req_id"]][0]
check("a request can name its shirt and Claude's list carries the garment's file and color", qg["garment"] == "g01" and wg["garment"]["color"] == "washed black" and wg["garment"]["file"] == g1["file"])
refused("a request for a garment that does not exist", lambda: drops.request(qd, [ra], "", "", 1, garment="g77"), exc=KeyError, word="no garment")
check("a request with no shirt chosen still works", drops.request(qd, [ra], "", "", 1)["garment"] == "")
gone = drops.remove_garment("g01")
check("a removed garment leaves the list and its file is kept in removed/", [g["garment_id"] for g in drops.garments()] == ["g02"] and not (T / gone["file"]).exists() and any((drops.OUTDIR / "_garments" / "removed").iterdir()))
check("a waiting request for a removed garment still lists, with no garment", [x for x in drops.waiting() if x["request"]["req_id"] == qg["req_id"]][0]["garment"] is None)
check("a removed garment's id is not reused", drops.add_garment(photo("tee-black-back.jpg", 28), "washed black", "back")["garment_id"] == "g03")
class _Req:
    def __init__(self, b): self._b = b
    async def body(self): return self._b
up = asyncio.run(A.drops_upload(_Req(photo("up.jpg", 40).read_bytes()), drop=qd, name="up.jpg", kind="garment"))
gd = json.loads(A.drops_data(drop=qd).body)
check("BENCH adds a garment photo and lists it with a picture", up["garment"] == "g04" and [g["garment_id"] for g in gd["garments"]] == ["g02", "g03", "g04"] and gd["garments"][2]["img"].startswith("/files/drops/_garments/previews/"))
sv = A.drops_garment(A.DropGarment(garment="g04", color="sand", side="back"))
check("BENCH saves a garment's color and side", sv["color"] == "sand" and sv["side"] == "back")
jr = A.drops_request(A.DropRequest(drop=qd, refs=[ra], count=1, garment="g04"))["request"]
check("BENCH saves the shirt on a request", jr["garment"] == "g04")
check("BENCH removes a garment", A.drops_garment_remove(A.DropGarmentOnly(garment="g04"))["removed"] == "g04" and len(json.loads(A.drops_data().body)["garments"]) == 2)
try: A.drops_garment(A.DropGarment(garment="g99", color="x")); check("BENCH: an unknown garment is a 404", False)
except Exception as e: check("BENCH: an unknown garment is a 404", getattr(e, "status_code", 0) == 404)
'''
TEST_END = 'print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)'

EDITS = {
    "agents/drops.py": ("def add_garment(", edits_drops()),
    "bench/app.py": ("class DropGarment(", edits_app()),
    "bench/drops.html": ("function garmentsSection(", edits_html()),
    "tests/test_drops.py": ("# ---- rev7: garments", [(TEST_END, TESTS.lstrip("\n") + TEST_END)]),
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
