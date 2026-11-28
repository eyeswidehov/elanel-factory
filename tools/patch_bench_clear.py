#!/usr/bin/env python3
"""
patch_bench_clear-rev1-2026-11-27.py  (2026-11-27 22:30 PST)
Hov: "i do not want pictures to stay if i don't want them to stay, i wan't zero clutter. if i want something to disappear i want it gone
from everywhere"; "we should build a way for me to see enlarged versions of pictures. and reject or keep them if necessary"; "i do not
want the SHIRTS section filled of with designs that i do not want to make physical items out of".
  PICSET rev4: remove(key) renames the picture <stem>.rejected.png (the mark every reader already skips: Pictures, Spots, bundles,
    pairing, clip art, and the nightly draw does not redraw it), drops its keep and its paper taps, and logs it; restore(key) undoes it.
  DEFRINGE: forget(art, stem) takes a removed picture out of the Spots cache without re-preparing the folder.
  HARDGOODS rev2: clear(variant, on) hides an unpicked design from /shirts; the design itself is untouched.
  BENCH v2.23: /api/pictures/remove, /api/pictures/remove-dropped, /api/shirts/clear, /files/art; pictures.html rev2 (enlarged view,
    Remove with Undo), spots.html (Remove), shirts.html rev2 (Clear, Cleared tab, Put back).
Anchor-checked, idempotent, backups in out/patches/clear-<stamp>/, py_compile, restore on failure.
"""
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"clear-{datetime.now():%Y-%m-%d-%H%M}"

PICSET = '''

# ---------------------------------------------------------------- rev4: Hov removes a picture (gone from every page)
REMOVED_LOG = ROOT / "out" / "picset" / "removed.jsonl"


def _art_key(key):
    art, _, stem = str(key).rpartition("/")
    if not art or not stem or ".." in key or key.startswith("/") or not (ART / art).is_dir(): raise KeyError(key)
    return art, stem


def remove(key, by="bench"):
    """rev4 (Hov 2026-11-27: "if i want something to disappear i want it gone from everywhere"). '<art>/<stem>' is renamed
    <stem>.rejected.png, the mark every reader skips (Pictures, Spots, bundles, pairing, clip art; the nightly draw counts it as tried and
    does not redraw it). Its keep and its paper taps go too. Nothing is deleted: restore(key) brings it back. A bundle already built keeps
    its own copy."""
    from queuefile import update_json
    from datetime import datetime
    art, stem = _art_key(key); f = ART / art / f"{stem}.png"
    if not f.exists(): raise KeyError(key)
    old = {"pick": read_picks().get(key), "paper": picks({"art": art}).get(stem)}
    f.rename(f.with_suffix(".rejected.png"))
    if old["pick"] is not None: update_json(PICKS, {}, lambda d: (d.pop(key, None), None)[1])
    if old["paper"] is not None: update_json(ART / art / "paper-picks.json", {}, lambda d: (d.pop(stem, None), None)[1])
    try:
        import defringe; defringe.forget(art, stem)
    except Exception as e:                                               # the Spots cache only; it re-prepares itself
        print(f"  spots cache not updated for {key}: {e}", file=sys.stderr)
    REMOVED_LOG.parent.mkdir(parents=True, exist_ok=True)
    with REMOVED_LOG.open("a") as fh:
        fh.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "key": key, "by": by, **old}) + "\\n")
    return {"removed": key}


def restore(key):
    """Undo of remove(): the picture, its keep and its paper taps come back (Spots prepares the folder again by itself)."""
    from queuefile import update_json
    art, stem = _art_key(key); f = ART / art / f"{stem}.png"; r = f.with_suffix(".rejected.png")
    rows = [json.loads(x) for x in REMOVED_LOG.read_text().splitlines() if x.strip()] if REMOVED_LOG.exists() else []
    last = next((x for x in reversed(rows) if x["key"] == key), None)
    if last is None or not r.exists() or f.exists(): raise KeyError(key)
    r.rename(f)
    if last.get("pick") is not None: update_json(PICKS, {}, lambda d: d.__setitem__(key, last["pick"]))
    if last.get("paper") is not None: update_json(ART / art / "paper-picks.json", {}, lambda d: d.__setitem__(stem, last["paper"]))
    return {"restored": key}


def remove_dropped(set_name):
    """Every picture of an approve set that Hov dropped (keep false) is removed."""
    s = next((x for x in approval_sets() if x["name"] == set_name), None)
    if s is None: raise KeyError(set_name)
    k = read_picks(); keys = [f"{s['art']}/{st}" for st, _, _ in drawn(s) if (k.get(f"{s['art']}/{st}") or {}).get("keep") is False]
    for key in keys: remove(key)
    return {"removed": len(keys)}


def waiting_taps():'''

DEFRINGE = '''def forget(art, stem):
    """A picture Hov removed (picset.remove) leaves the Spots cache at once, so the folder is not prepared again for it."""
    from queuefile import write_json_atomic
    m = manifest(art)
    if not m: return
    m["sources"].pop(stem, None); m["pictures"] = [p for p in m["pictures"] if p["stem"] != stem]
    write_json_atomic(CACHE / art_slug(art) / "manifest.json", m)


def is_fresh(art, m):'''

HARDGOODS = '''def clear(variant_id: str, on: bool = True) -> dict:
    """rev2 (Hov 2026-11-27: "we need to figure out a way for me to clear designs from the queue"): a design Hov does not want as a shirt
    leaves BENCH /shirts. Only the shirts list changes; the design, its files and its listings are untouched. on=False puts it back."""
    if not any(v["variant_id"] == variant_id for _, v in designs()):
        raise KeyError(variant_id)
    if on and any((read_picks().get(variant_id) or {}).get(k) for k in cfg()["products"]):
        raise ValueError("this design is picked as a shirt: unpick it first")
    def mutate(p):
        row = p.setdefault(variant_id, {})
        row["cleared"] = bool(on); row["at"] = now()
    return queuefile.update_json(PICKS, {}, mutate)[variant_id]


def read_listings() -> list:'''

APP_PIC = '''class PictureRemove(BaseModel):
    key: str
    undo: bool = False


def _picture_art_ok(key: str) -> bool:
    import picset, defringe
    arts = {s["art"] for s in picset.approval_sets()} | set(defringe.art_folders())
    return ".." not in key and key.rpartition("/")[0] in arts


@app.post("/api/pictures/remove")
def pictures_remove(d: PictureRemove):
    """v2.23: a picture Hov does not want leaves every page (picset.remove renames it .rejected.png); undo brings it back."""
    import picset
    if not _picture_art_ok(d.key): raise HTTPException(404, "picture not found")
    try:
        return picset.restore(d.key) if d.undo else picset.remove(d.key)
    except KeyError:
        raise HTTPException(404, "picture not found")


class PictureSet(BaseModel):
    set: str


@app.post("/api/pictures/remove-dropped")
def pictures_remove_dropped(d: PictureSet):
    """v2.23: every dropped picture of one set is removed."""
    import picset
    try:
        return picset.remove_dropped(d.set)
    except KeyError:
        raise HTTPException(404, "no such picture set")


# ---------------------------------------------------------------- Fonts (v2.16, 2026-11-11: agents/fontsort.py)'''

APP_SHIRT = '''class ShirtClear(BaseModel):
    variant_id: str
    on: bool = True


@app.post("/api/shirts/clear")
def shirts_clear(d: ShirtClear):
    """v2.23: a design Hov does not want as a shirt leaves the list (hardgoods.clear); on=false puts it back."""
    import hardgoods
    try:
        return {"saved": hardgoods.clear(d.variant_id, d.on)}
    except KeyError:
        raise HTTPException(404, "not an approved single design")
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------------------------------------------------------------- Videos, Social, Outlets, Run (v2.19, 2026-11-12: bench/hub.py)'''

PIC_CSS = '''  .shot{display:block;width:100%;padding:0;border:0;background:none;cursor:zoom-in} .bulk{margin:10px 0 0}
  dialog{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:12px;padding:12px;width:min(96vw,1500px);max-height:96vh;box-sizing:border-box}
  dialog::backdrop{background:rgba(0,0,0,.85)} .bigtop{display:flex;gap:10px;align-items:center;margin:0 0 8px} .bigtop .what{flex:1}
  #bigimg{width:100%;max-height:74vh;object-fit:contain;display:block;border-radius:6px;background:#222} .bigrow{margin-top:10px;justify-content:center}
  a.act{font-size:13px;color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:7px 14px;text-decoration:none;min-height:36px;box-sizing:border-box;display:inline-flex;align-items:center}
  #msg button{font:inherit;margin-left:10px;background:#fff;color:#000;border:0;border-radius:6px;padding:4px 10px;cursor:pointer}
</style>'''

PIC_JS = r'''function render(){
  const list = document.getElementById('list');
  document.getElementById('bulk').innerHTML = show === 'dropped' && pics.length ? `<button class="act drop" id="rmall">Remove all ${pics.length} dropped</button>` : '';
  if(!pics.length){ list.innerHTML = '<p class="quiet">Nothing here.</p>'; return; }
  list.innerHTML = pics.map((p, i) => `
    <div class="card ${p.keep===true?'keep':p.keep===false?'drop':''}" data-i="${i}">
      ${p.img ? `<button class="shot" data-act="open" aria-label="Enlarge ${esc(p.what)}"><img src="${esc(p.img)}" alt="${esc(p.what)}, cut out, on a light and a dark shirt color" loading="lazy"></button>` : '<div class="noimg">Preview not made yet: it is made in the nightly run (picset prepare).</div>'}
      <div class="meta"><span class="what">${esc(p.what)}</span>${p.moods.map(m => `<span class="tag">${esc(m)}</span>`).join('')}</div>
      <div class="row">
        <button class="act keep ${p.keep===true?'on':''}" data-act="keep">Keep</button>
        <button class="act drop" data-act="remove">Remove</button>
        <button class="act" data-act="open">Enlarge</button>
      </div>
    </div>`).join('');
}
async function save(i, keep){
  const p = pics[i], before = p.keep; p.keep = keep; render(); showBig();
  const r = await fetch('/api/pictures/pick', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({key: p.key, keep})});
  if(!r.ok){ p.keep = before; render(); showBig(); flash('Not saved. Try again.'); }
}
let undoTimer = null;
async function removePic(i){
  const p = pics[i];
  const r = await fetch('/api/pictures/remove', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({key: p.key})});
  if(!r.ok){ flash('Not removed. Try again.'); return; }
  pics.splice(i, 1); render();
  if(big.open){ if(!pics.length) big.close(); else { cur = Math.min(cur, pics.length - 1); showBig(); } }
  const m = document.getElementById('msg'); m.innerHTML = `Removed ${esc(p.what)}. <button id="undo">Undo</button>`; m.style.display = 'block';
  clearTimeout(undoTimer); undoTimer = setTimeout(() => { m.style.display = 'none'; load(); }, 7000);
  document.getElementById('undo').onclick = async () => {
    clearTimeout(undoTimer); m.style.display = 'none';
    const u = await fetch('/api/pictures/remove', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({key: p.key, undo: true})});
    if(!u.ok) flash('Could not bring it back.');
    load();
  };
}
const big = document.getElementById('big'); let cur = 0;
function showBig(){
  if(!big.open || !pics[cur]) return;
  const p = pics[cur];
  document.getElementById('bigimg').src = p.img || p.full; document.getElementById('bigimg').alt = p.what + ', enlarged';
  document.getElementById('bigwhat').textContent = p.what; document.getElementById('bigpos').textContent = `${cur + 1} of ${pics.length}`;
  document.getElementById('bigfull').href = p.full;
  const k = big.querySelector('[data-big=keep]'); k.classList.toggle('on', p.keep === true); k.setAttribute('aria-pressed', p.keep === true);
}
function openBig(i){ cur = i; big.showModal(); showBig(); }
function step(d){ if(pics.length){ cur = (cur + d + pics.length) % pics.length; showBig(); } }
big.addEventListener('click', e => {
  if(e.target === big){ big.close(); return; }
  const b = e.target.closest('[data-big]'); if(!b) return;
  const a = b.dataset.big;
  if(a === 'close') big.close(); else if(a === 'prev') step(-1); else if(a === 'next') step(1);
  else if(a === 'keep') save(cur, pics[cur].keep === true ? null : true); else if(a === 'remove') removePic(cur);
});
big.addEventListener('keydown', e => { if(e.key === 'ArrowLeft') step(-1); else if(e.key === 'ArrowRight') step(1); });
document.getElementById('list').addEventListener('click', e => {
  const b = e.target.closest('[data-act]'), card = e.target.closest('.card'); if(!card || !b) return;
  const act = b.dataset.act, i = +card.dataset.i, p = pics[i];
  if(act === 'open') openBig(i);
  else if(act === 'keep') save(i, p.keep === true ? null : true);
  else if(act === 'remove') removePic(i);
});
document.getElementById('bulk').addEventListener('click', async e => {
  if(e.target.id !== 'rmall' || !confirm(`Remove all ${pics.length} dropped pictures of this set from every page?`)) return;
  const r = await fetch('/api/pictures/remove-dropped', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({set})});
  if(!r.ok) flash('Not removed. Try again.');
  load();
});
'''

PIC_DIALOG = '''<div id="msg" role="status"></div>
<dialog id="big" aria-label="Enlarged picture">
  <div class="bigtop"><span class="what" id="bigwhat"></span><span class="quiet" id="bigpos"></span><button class="act" data-big="close">Close</button></div>
  <img id="bigimg" alt="">
  <div class="row bigrow"><button class="act" data-big="prev">← Previous</button><button class="act keep" data-big="keep">Keep</button><button class="act drop" data-big="remove">Remove</button><a class="act" id="bigfull" target="_blank" rel="noopener">Open the full-size file</a><button class="act" data-big="next">Next →</button></div>
</dialog>
<script>'''

SHIRT_JS_RENDER_OLD = '''      ${data.products.map(p => { const i = d.items[p.key]; return `'''
SHIRT_JS_RENDER_NEW = '''      ${d.cleared ? '<div class="prod"><button class="act" data-clear="0">Put back</button></div>' : ''}
      ${d.cleared ? '' : data.products.map(p => { const i = d.items[p.key]; return `'''

# file -> (already-patched marker, [(old, new)], [(start marker, end marker, new text)])
EDITS = {
"agents/picset.py": ("def remove(key", [
    ("\n\ndef waiting_taps():", PICSET),
], []),
"agents/defringe.py": ("def forget(", [("def is_fresh(art, m):", DEFRINGE)], []),
"agents/hardgoods.py": ("def clear(", [("def read_listings() -> list:", HARDGOODS)], []),
"bench/app.py": ("/api/pictures/remove", [
    ('app.mount("/files/picpreviews", StaticFiles(directory=OUT / "picset" / "previews"), name="picpreviews")   # v2.17',
     'app.mount("/files/picpreviews", StaticFiles(directory=OUT / "picset" / "previews"), name="picpreviews")   # v2.17\n'
     '(OUT / "art").mkdir(parents=True, exist_ok=True)\n'
     'app.mount("/files/art", StaticFiles(directory=OUT / "art"), name="art")   # v2.23: the full-size picture behind /pictures\' enlarged view'),
    ('bench/app.py — BENCH v2.22 (', 'bench/app.py — BENCH v2.23 (2026-11-27: Remove on /pictures and /spots, the enlarged picture view, Clear on /shirts; Hov: "if i want something to disappear i want it gone from everywhere"). v2.22 ('),
    ('''out["pictures"].append({"key": k, "what": what, "moods": moods, "keep": keep,''', '''out["pictures"].append({"key": k, "what": what, "moods": moods, "keep": keep, "full": f"/files/art/{k}.png",'''),
    ("# ---------------------------------------------------------------- Fonts (v2.16, 2026-11-11: agents/fontsort.py)", APP_PIC),
    ('if show not in ("all", "picked", "todo"): raise HTTPException(400, "show is all, picked or todo")',
     'if show not in ("all", "picked", "todo", "cleared"): raise HTTPException(400, "show is all, picked, todo or cleared")'),
    ('''picked = any(row.get(k) for k in C["products"])\n        niches[n]''',
     '''picked = any(row.get(k) for k in C["products"])\n        cleared = bool(row.get("cleared")) and not picked                # v2.23: cleared designs show only under Cleared\n        if cleared != (show == "cleared"): continue\n        niches[n]'''),
    ('''"niche": n, "pair": hardgoods.is_pair(v["files"]),''', '''"niche": n, "pair": hardgoods.is_pair(v["files"]), "cleared": cleared,'''),
    ("# ---------------------------------------------------------------- Videos, Social, Outlets, Run (v2.19, 2026-11-12: bench/hub.py)", APP_SHIRT),
], []),
"bench/pictures.html": ('id="big"', [
    ("</style>", PIC_CSS),
    ('<div id="msg" role="status"></div>\n<script>', PIC_DIALOG),
    ('<div class="chips" id="shows"></div>', '<div class="chips" id="shows"></div>\n  <div class="bulk" id="bulk"></div>'),
    ("Keep the pictures you want on designs; drop the ones you don't.", "Keep the pictures you want on designs. Remove takes a picture off every page (Pictures, Spots, bundles) and it is not drawn again. Tap a picture to see it large."),
    ("const SHOWS = {todo: 'To judge', kept: 'Kept', dropped: 'Dropped', all: 'All'};", "const SHOWS = {todo: 'To judge', kept: 'Kept', dropped: 'Dropped earlier', all: 'All'};"),
], [("function render(){", "document.getElementById('sets').addEventListener", PIC_JS)]),
"bench/spots.html": ("data-remove", [
    ('''<button class="act" data-boxmode aria-pressed="false">Box</button>''', '''<button class="act" data-remove>Remove</button><button class="act" data-boxmode aria-pressed="false">Box</button>'''),
    ('''  const done = e.target.closest('[data-done]');''',
     '''  const rm = e.target.closest('[data-remove]');
  if(rm){ const [f, p] = at(rm); if(!confirm(`Remove ${nice(p.stem)} from every page? It will not be drawn again.`)) return;
    fetch('/api/pictures/remove', {method:'POST', headers:{'content-type':'application/json'}, body: JSON.stringify({key: `${f.art}/${p.stem}`})}).then(async res => { if(!res.ok) alert('Could not remove: ' + await res.text()); load(); }); return; }
  const done = e.target.closest('[data-done]');'''),
    ("Changes save as you go and apply the next time the bundle is built.", "Changes save as you go and apply the next time the bundle is built. Remove takes a picture off every page for good."),
], []),
"bench/shirts.html": ("data-clear", [
    ("const SHOWS = {all: 'All', picked: 'Picked', todo: 'Not picked'};", "const SHOWS = {all: 'All', picked: 'Picked', todo: 'Not picked', cleared: 'Cleared'};"),
    (SHIRT_JS_RENDER_OLD, SHIRT_JS_RENDER_NEW),
    ('''        </div>`; }).join('')}\n    </div>`).join('');''',
     '''        </div>`; }).join('')}\n      ${!d.cleared && !Object.values(d.items).some(i => i.on) ? '<div class="prod"><button class="act" data-clear="1">Clear from Shirts</button></div>' : ''}\n    </div>`).join('');'''),
    ('''  const b = e.target.closest('button[data-product]'), card = e.target.closest('.card'); if(!b || !card || b.disabled) return;''',
     '''  const c = e.target.closest('button[data-clear]');
  if(c){ const d = data.designs[+c.closest('.card').dataset.n];
    fetch('/api/shirts/clear', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({variant_id: d.variant_id, on: c.dataset.clear === '1'})}).then(r => { if(!r.ok) flash('Not saved. Try again.'); load(); }); return; }
  const b = e.target.closest('button[data-product]'), card = e.target.closest('.card'); if(!b || !card || b.disabled) return;'''),
    ("Pick the approved designs you want to sell as pressed shirts. A pick builds the listing and its mock-ups here; nothing goes to Etsy from this page.'\n",
     "Pick the approved designs you want to sell as pressed shirts. A pick builds the listing and its mock-ups here; nothing goes to Etsy from this page. Clear takes a design you do not want as a shirt off this list; the design itself is not touched.'\n"),
], []),
}


def main() -> int:
    plan = {}
    for rel, (marker, edits, spans) in EDITS.items():
        s = (ROOT / rel).read_text()
        if marker in s:
            print(f"{rel}: already patched"); continue
        for old, new in edits:
            if s.count(old) != 1:
                print(f"{rel}: anchor found {s.count(old)} times, nothing changed anywhere: {old[:80]!r}"); return 1
            s = s.replace(old, new)
        for a, b, new in spans:
            if s.count(a) != 1 or s.count(b) != 1 or s.index(a) > s.index(b):
                print(f"{rel}: span markers not found once each, nothing changed anywhere: {a[:40]!r} .. {b[:40]!r}"); return 1
            s = s[:s.index(a)] + new + s[s.index(b):]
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
