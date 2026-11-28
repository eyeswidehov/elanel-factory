#!/usr/bin/env python3
"""
patch_drops_refs-rev1-2026-11-27.py (Claude, 2026-11-27 PST). References on an ewhaus drop: a pinboard beside the pieces.
Hov 2026-11-27: "the 4 current reference images are asking for keep or kill and i am confused by what i am being asked to do";
"checkboxes plus a note, and yes build the pinboard now."
Patches agents/drops.py (rev4), bench/app.py (v2.22), bench/drops.html (rev5), config/ewhaus.yaml (ref_takes).
Anchor-checked and idempotent; backups to out/patches/refs-<date>/; the .py files must compile; everything is restored on failure.
"""
import py_compile
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"refs-{datetime.now():%Y-%m-%d-%H%M}"
FILES = {k: ROOT / k for k in ("agents/drops.py", "bench/app.py", "bench/drops.html", "config/ewhaus.yaml")}

# ------------------------------------------------------------------ agents/drops.py
DROPS = [
    ('drops-rev3-2026-11-15.py\n',
     'drops-rev4-2026-11-27.py\n'
     'rev4 2026-11-27 PST: references (Hov: "the 4 current reference images are asking for keep or kill and i am confused"). A drop has two\n'
     '  kinds of image: references (a pinboard: what inspires the drop, a note and what to take from each; never printed, never judged, not\n'
     '  counted in the 12) and pieces (designs that may be released). A piece added by mistake moves to the references with `toref`.\n'),
    ('  drops.py brief [niche]   ',
     '  drops.py ref <drop> <image>... [--note N] [--take layout,type]   rev4: add references (never printed; config ref_takes lists what can be taken)\n'
     '  drops.py toref <drop> <piece>                     rev4: a piece that was really a reference moves to the references\n'
     '  drops.py brief [niche]   '),
    ('def set_verdict(drop_id: str, piece_id: str, verdict: str | None, note: str = "") -> dict:',
     '''# ---------------------------------------------------------------- references (rev4): a pinboard, never printed, never judged
def ref_takes() -> list:
    return list(cfg().get("ref_takes") or [])


def _take(take) -> list:
    T = ref_takes(); bad = [t for t in take or [] if t not in T]
    if bad:
        raise ValueError(f"take is any of {', '.join(T)} (got {', '.join(bad)})")
    return [t for t in T if t in (take or [])]


def find_ref(d: dict, ref_id: str) -> dict:
    for r in d.get("refs") or []:
        if r["ref_id"] == ref_id:
            return r
    raise KeyError(f"no reference {ref_id} in {d['drop_id']}")


def _new_ref(d: dict, drop_id: str, stem: str, ext: str) -> tuple:
    d["ref_seq"] = int(d.get("ref_seq") or 0) + 1; rid = f"r{d['ref_seq']:02d}"       # a counter, so a removed reference's id is never reused
    dest = OUTDIR / drop_id / "refs" / f"{rid}-{slug(stem)}{ext}"; dest.parent.mkdir(parents=True, exist_ok=True)
    pv = OUTDIR / drop_id / "previews" / f"{rid}.png"; pv.parent.mkdir(parents=True, exist_ok=True)
    return rid, dest, pv


def add_ref(drop_id: str, src: Path, note: str = "", take: list | None = None, name: str | None = None) -> dict:
    src = Path(src); take = _take(take)
    if src.suffix.lower() not in IMAGE_EXT:
        raise ValueError(f"{src.name}: a reference is an image ({', '.join(sorted(IMAGE_EXT))})")
    with Image.open(src) as im:
        im.verify()
    with Image.open(src) as im:
        size = im.size
    made = {}
    def fn(d):
        rid, dest, pv = _new_ref(d, drop_id, Path(name or src.name).stem, src.suffix.lower())
        shutil.copy2(src, dest)
        with Image.open(dest) as im:
            im = im.convert("RGBA"); im.thumbnail((900, 900)); im.save(pv)
        r = {"factory": FACTORY, "brand": "ewhaus", "ref_id": rid, "file": str(dest.relative_to(ROOT)), "from": Path(name or src.name).name,
             "preview": str(pv.relative_to(ROOT)), "px": list(size), "note": note.strip(), "take": take, "added_at": now()}
        d.setdefault("refs", []).append(r); made["r"] = r
    change(drop_id, fn)
    return made["r"]


def set_ref(drop_id: str, ref_id: str, note: str | None = None, take: list | None = None) -> dict:
    """What Hov likes about a reference (note) and what to take from it (take). None leaves a field as it is."""
    tk = None if take is None else _take(take); out = {}
    def fn(d):
        r = find_ref(d, ref_id)
        if note is not None:
            r["note"] = note.strip()
        if tk is not None:
            r["take"] = tk
        r["updated_at"] = now(); out["r"] = r
    change(drop_id, fn)
    return out["r"]


def remove_ref(drop_id: str, ref_id: str) -> dict:
    """Takes a reference off the pinboard. Its files are moved to the drop's removed/ folder, never deleted."""
    out = {}
    def fn(d):
        r = find_ref(d, ref_id); gone = OUTDIR / drop_id / "removed"; gone.mkdir(parents=True, exist_ok=True)
        for k in ("file", "preview"):
            f = ROOT / r[k]
            if f.exists():
                shutil.move(str(f), str(gone / (f.name if k == "file" else f"{ref_id}-preview.png")))
        d["refs"] = [x for x in d["refs"] if x["ref_id"] != ref_id]; out["r"] = r
    change(drop_id, fn)
    return out["r"]


def piece_to_ref(drop_id: str, piece_id: str) -> dict:
    """A piece that was really a reference (added with the wrong button) becomes one. Refused for a kept piece or one with DTF files."""
    out = {}
    def fn(d):
        p = piece(d, piece_id)
        if p.get("verdict") == "keep" or p.get("dtf"):
            raise ValueError(f"{piece_id} is kept or has DTF files: clear its verdict first if it is really a reference")
        src = ROOT / p["file"]; rid, dest, pv = _new_ref(d, drop_id, re.sub(r"^p\\d+-", "", src.stem), src.suffix.lower())
        if src.exists():
            shutil.move(str(src), str(dest))
        old = ROOT / p["preview"]
        if old.exists():
            shutil.move(str(old), str(pv))
        r = {"factory": FACTORY, "brand": "ewhaus", "ref_id": rid, "file": str(dest.relative_to(ROOT)), "from": p.get("from") or src.name,
             "preview": str(pv.relative_to(ROOT)), "px": p.get("px"), "note": (p.get("note") or "").strip(), "take": [],
             "added_at": p.get("added_at") or now(), "was_piece": piece_id, "updated_at": now()}
        d.setdefault("refs", []).append(r); d["pieces"] = [x for x in d["pieces"] if x["piece_id"] != piece_id]; out["r"] = r
    change(drop_id, fn)
    return out["r"]


def set_verdict(drop_id: str, piece_id: str, verdict: str | None, note: str = "") -> dict:'''),
    ('            "pieces": len(ps), "kept": len(kept),',
     '            "refs": len(d.get("refs") or []), "pieces": len(ps), "kept": len(kept),'),
    ('    a = sub.add_parser("allow"); a.add_argument("drop"); a.add_argument("piece"); a.add_argument("term")\n',
     '    a = sub.add_parser("allow"); a.add_argument("drop"); a.add_argument("piece"); a.add_argument("term")\n'
     '    a = sub.add_parser("ref"); a.add_argument("drop"); a.add_argument("images", nargs="+"); a.add_argument("--note", default=""); a.add_argument("--take", default="")\n'
     '    a = sub.add_parser("toref"); a.add_argument("drop"); a.add_argument("piece")\n'),
    ('        elif x.cmd == "allow":\n',
     '        elif x.cmd == "ref":\n'
     '            for f in x.images:\n'
     '                r = add_ref(x.drop, Path(f), x.note, [t.strip() for t in x.take.split(",") if t.strip()]); print(f"  {r[\'ref_id\']}  {r[\'file\']}")\n'
     '        elif x.cmd == "toref":\n'
     '            r = piece_to_ref(x.drop, x.piece); print(f"{x.piece} is now reference {r[\'ref_id\']}: never printed, not counted in the 12")\n'
     '        elif x.cmd == "allow":\n'),
]

# ------------------------------------------------------------------ bench/app.py
APP = [
    ('bench/app.py — BENCH v2.21 (',
     'bench/app.py — BENCH v2.22 (2026-11-27: references on a drop, a pinboard beside the pieces; Hov: "checkboxes plus a note, and yes build the pinboard now"). v2.21 ('),
    ('           "questions": D.questions(), "briefs": {n: D.read_brief(n) for n in D.niches()}}   # v2.21\n',
     '           "questions": D.questions(), "briefs": {n: D.read_brief(n) for n in D.niches()},   # v2.21\n'
     '           "takes": D.ref_takes()}                                                            # v2.22\n'),
    ('        out["drop"] = {**D.summary(d), "words_file": d["words_file"], "pieces": [',
     '        out["drop"] = {**D.summary(d), "words_file": d["words_file"],\n'
     '                       "refs": [{**{k: r.get(k) for k in ("ref_id", "from", "px", "note", "take", "added_at")}, "img": _drop_url(r.get("preview"))}\n'
     '                                for r in d.get("refs") or []], "pieces": ['),
    ('async def drops_upload(request: Request, drop: str, name: str):\n'
     '    """The image is the raw request body (no form library needed). Saved to a temp file, then added like `drops.py add`."""',
     'async def drops_upload(request: Request, drop: str, name: str, kind: str = "piece"):\n'
     '    """The image is the raw request body (no form library needed). Saved to a temp file, then added like `drops.py add`\n'
     '    (kind=piece) or `drops.py ref` (kind=ref, v2.22: a reference, never printed or judged)."""\n'
     '    if kind not in ("piece", "ref"):\n'
     '        raise HTTPException(400, "kind is piece or ref")'),
    ('        p = _drops_call(D.add_piece, drop, f, "hov", "", None, name)\n',
     '        if kind == "ref":\n'
     '            return {"ref": _drops_call(D.add_ref, drop, f, "", None, name)["ref_id"]}\n'
     '        p = _drops_call(D.add_piece, drop, f, "hov", "", None, name)\n'),
    ('class DropBrief(BaseModel):',
     '''class DropRef(BaseModel):
    drop: str
    ref: str
    note: str | None = None
    take: list[str] | None = None


@app.post("/api/drops/ref")
def drops_ref(b: DropRef):
    """v2.22: what Hov likes about a reference, and what to take from it."""
    import drops as D
    r = _drops_call(D.set_ref, b.drop, b.ref, b.note, b.take)
    return {"ref": r["ref_id"], "note": r["note"], "take": r["take"]}


class DropRefOnly(BaseModel):
    drop: str
    ref: str


@app.post("/api/drops/ref/remove")
def drops_ref_remove(b: DropRefOnly):
    """v2.22: takes a reference off the pinboard (its files move to the drop's removed/ folder)."""
    import drops as D
    return {"removed": _drops_call(D.remove_ref, b.drop, b.ref)["ref_id"]}


class DropPiece(BaseModel):
    drop: str
    piece: str


@app.post("/api/drops/toref")
def drops_toref(b: DropPiece):
    """v2.22: a piece that was really a reference moves to the references."""
    import drops as D
    return {"ref": _drops_call(D.piece_to_ref, b.drop, b.piece)["ref_id"]}


class DropBrief(BaseModel):'''),
]

# ------------------------------------------------------------------ bench/drops.html
HTML = [
    ('<!-- bench/drops.html rev4 — 2026-11-15 PST — ',
     '<!-- bench/drops.html rev5 — 2026-11-27 PST — references: a pinboard on each drop, apart from the pieces (Hov: "the 4 current reference images are asking for keep or kill and i am confused by what i am being asked to do"; "checkboxes plus a note"). Two upload buttons, "Add references" and "Add finished designs"; a piece added by mistake moves with "This is a reference". rev4 — 2026-11-15 PST — '),
    ('  :focus-visible{outline:2px solid #fff;outline-offset:1px}\n',
     '  :focus-visible{outline:2px solid #fff;outline-offset:1px}\n'
     '  .sec{margin:22px 0 2px;font-size:18px} .sec small{color:var(--quiet);font-weight:400;font-size:13px;margin-left:6px}\n'
     '  .rgrid{grid-template-columns:repeat(auto-fill,minmax(min(100%,280px),1fr))} .rgrid .shot{background:#1b1817}\n'
     '  .rcard{border-style:dashed}\n'
     '  fieldset.take{border:0;padding:0;margin:8px 0 6px;min-width:0} fieldset.take legend{font-size:12px;color:var(--quiet);padding:0;margin-bottom:4px}\n'
     '  .take label{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:999px;padding:6px 12px 6px 9px;margin:0 6px 6px 0;font-size:13px;cursor:pointer;min-height:36px}\n'
     '  .take input{min-height:0;width:16px;height:16px;padding:0;accent-color:var(--peach)} .take label:has(:checked){border-color:var(--peach)}\n'
     '  .act.plain{border-color:transparent;color:var(--quiet);text-decoration:underline;padding-left:6px;padding-right:6px}\n'),
    ('  <p class="quiet">ewhaus drops: 12 pieces, one niche, one story, released together. Add candidates, keep or kill each with a note, give each kept piece its print spec, then make the DTF files for your press. Nothing here goes to Etsy or the nightly run, and ewhaus artwork is never sold as files.</p>',
     '  <p class="quiet">ewhaus drops: 12 pieces, one niche, one story, released together. A drop holds two kinds of image. References are what inspires it: you say what you like about each, and they are never printed. Pieces are finished designs: you keep or kill each, give each kept piece its print spec, then make the DTF files for your press. Nothing here goes to Etsy or the nightly run, and ewhaus artwork is never sold as files.</p>'),
    ("let cur = localGet('drops-drop') || '', show = localGet('drops-show') || 'all', bg = localGet('drops-bg') || 'dark', D = null, LOC = {}, BLANKS = [], Q = [], BR = {}, bn = localGet('drops-brief') || '', ivi = 0;",
     "let cur = localGet('drops-drop') || '', show = localGet('drops-show') || 'all', bg = localGet('drops-bg') || 'dark', D = null, LOC = {}, BLANKS = [], Q = [], BR = {}, bn = localGet('drops-brief') || '', ivi = 0, TAKES = [];"),
    ('  const d = await r.json(); LOC = d.locations; BLANKS = d.blanks;',
     '  const d = await r.json(); LOC = d.locations; BLANKS = d.blanks; TAKES = d.takes || [];'),
    ('''        <label class="act" style="display:inline-flex;align-items:center;cursor:pointer">Add images<input type="file" id="files" accept="image/png,image/jpeg,image/webp" multiple hidden></label>
        <button class="act" data-act="export-all"''',
     '''        <button class="act" data-act="export-all"'''),
    ('''      <div class="row quiet">Shirt behind the art:
        <button class="chip ${bg==='dark'?'on':''}" data-bg="dark">Washed black</button><button class="chip ${bg==='light'?'on':''}" data-bg="light">Light gray</button>
      </div>
      <div class="chips">${Object.entries(SHOWS).map(([k, v]) => `<button class="chip ${k===show?'on':''}" data-show="${k}">${v}</button>`).join('')}</div>
    </section>
    <div class="grid bg-${bg}">${ps.map(card).join('') || '<p class="quiet">Nothing here.</p>'}</div>`;
  document.getElementById('files').addEventListener('change', upload);''',
     '''    </section>
    <h2 class="sec">References<small>${refs.length} · what inspires this drop</small></h2>
    <p class="quiet">Never printed, never judged, and not counted in the 12. Tick what to take from each and say what you like about it. This is a pinboard for now: nothing is made from a reference yet.</p>
    <div class="row"><label class="act" style="display:inline-flex;align-items:center;cursor:pointer">Add references<input type="file" id="rfiles" accept="image/png,image/jpeg,image/webp" multiple hidden></label></div>
    <div class="grid rgrid">${refs.map(refCard).join('') || '<p class="quiet">No references yet.</p>'}</div>
    <h2 class="sec">Pieces<small>${D.pieces.length} · finished designs that may be released</small></h2>
    <p class="quiet">Keep or kill each one. 12 kept at most.</p>
    <div class="row"><label class="act" style="display:inline-flex;align-items:center;cursor:pointer">Add finished designs<input type="file" id="files" accept="image/png,image/jpeg,image/webp" multiple hidden></label></div>
    <div class="row quiet">Shirt behind the art:
      <button class="chip ${bg==='dark'?'on':''}" data-bg="dark">Washed black</button><button class="chip ${bg==='light'?'on':''}" data-bg="light">Light gray</button>
    </div>
    <div class="chips">${Object.entries(SHOWS).map(([k, v]) => `<button class="chip ${k===show?'on':''}" data-show="${k}">${v}</button>`).join('')}</div>
    <div class="grid bg-${bg}">${ps.map(card).join('') || '<p class="quiet">No pieces here.</p>'}</div>`;
  document.getElementById('files').addEventListener('change', e => upload(e, 'piece'));
  document.getElementById('rfiles').addEventListener('change', e => upload(e, 'ref'));'''),
    ("  const ps = D.pieces.filter(p => show === 'all' || (show === 'todo' ? !p.verdict : p.verdict === show));",
     "  const ps = D.pieces.filter(p => show === 'all' || (show === 'todo' ? !p.verdict : p.verdict === show)), refs = D.refs || [];"),
    ("  ['Add candidates', 'Upload images with Add images. Each shows on washed black or light gray.'],",
     "  ['Add designs', 'Pin references first if you like (never printed). Then upload finished designs with Add finished designs.'],"),
    ('function card(p){',
     '''function refCard(r){
  const i = D.refs.indexOf(r), take = r.take || [];
  return `<div class="card rcard" data-r="${i}">
    <div class="shot">${r.img ? `<img src="${esc(r.img)}" alt="Reference ${esc(r.ref_id)}, from ${esc(r.from)}" loading="lazy">` : '<span class="quiet">no preview</span>'}</div>
    <div class="meta"><span class="pid">${esc(r.ref_id)}</span><span class="tag">reference</span><span class="tag">${esc(r.from)}</span></div>
    <fieldset class="take"><legend>What to take from it</legend>${TAKES.map(t => `<label><input type="checkbox" value="${esc(t)}" ${take.includes(t) ? 'checked' : ''}>${esc(t)}</label>`).join('')}</fieldset>
    <textarea aria-label="What you like about reference ${esc(r.ref_id)}" placeholder="What do you like about it?">${esc(r.note)}</textarea>
    <div class="row"><button class="act main" data-act="saveref">Save</button><span style="flex:1"></span><button class="act plain" data-act="rmref">Remove</button></div>
  </div>`;
}
function card(p){'''),
    ('''      <button class="act kill ${p.verdict==='kill'?'on':''}" data-act="kill">Kill</button>
    </div>''',
     '''      <button class="act kill ${p.verdict==='kill'?'on':''}" data-act="kill">Kill</button>
      ${p.verdict === 'keep' ? '' : '<span style="flex:1"></span><button class="act plain" data-act="toref" title="Moves it to the references: never printed, not counted in the 12">This is a reference</button>'}
    </div>'''),
    ('''async function upload(e){
  const files = [...e.target.files]; let n = 0;''',
     '''async function upload(e, kind){
  const files = [...e.target.files]; let n = 0;'''),
    ("      const r = await fetch(`/api/drops/upload?drop=${encodeURIComponent(cur)}&name=${encodeURIComponent(f.name)}`, {method: 'POST',",
     "      const r = await fetch(`/api/drops/upload?drop=${encodeURIComponent(cur)}&name=${encodeURIComponent(f.name)}&kind=${kind}`, {method: 'POST',"),
    ("  if(n) flash(`${n} added`, true);",
     "  if(n) flash(kind === 'ref' ? `${n} reference${n > 1 ? 's' : ''} pinned` : `${n} added`, true);"),
    ("  const act = b.dataset.act, c = b.closest('.card'), p = c ? D.pieces[+c.dataset.i] : null;\n  try {",
     '''  const act = b.dataset.act, c = b.closest('.card'), p = c && c.dataset.i !== undefined ? D.pieces[+c.dataset.i] : null, rf = c && c.dataset.r !== undefined ? D.refs[+c.dataset.r] : null;
  try {
    if(act === 'saveref'){
      await post('/api/drops/ref', {drop: cur, ref: rf.ref_id, note: c.querySelector('textarea').value, take: [...c.querySelectorAll('.take input:checked')].map(x => x.value)});
      flash('Reference saved', true); return load();
    }
    if(act === 'rmref'){
      if(!confirm(`Remove reference ${rf.ref_id} from this drop? Its file is kept in the drop's removed folder.`)) return;
      await post('/api/drops/ref/remove', {drop: cur, ref: rf.ref_id}); flash('Reference removed', true); return load();
    }
    if(act === 'toref'){ const j = await post('/api/drops/toref', {drop: cur, piece: p.piece_id}); flash(`${p.piece_id} is now reference ${j.ref}`, true); return load(); }'''),
]

YAML_ANCHOR = "\n# Niche briefs (rev2, 2026-11-15)"
YAML_ADD = ('\n# References (rev4, 2026-11-27): a drop\'s pinboard. Each reference carries a note (what Hov likes about it) and any of these: what to take\n'
            '# from it. Hov: "checkboxes plus a note". Change the list here; a saved reference keeps the words it was saved with.\n'
            'ref_takes: [layout, type, color, picture style, mood]\n')


def apply(text: str, pairs: list, name: str) -> str:
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"{name}: anchor found {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new)
    return text


def main():
    src = {k: f.read_text() for k, f in FILES.items()}
    if "def add_ref" in src["agents/drops.py"]:
        sys.exit("already patched")
    new = {"agents/drops.py": apply(src["agents/drops.py"], DROPS, "drops.py"), "bench/app.py": apply(src["bench/app.py"], APP, "app.py"),
           "bench/drops.html": apply(src["bench/drops.html"], HTML, "drops.html")}
    if src["config/ewhaus.yaml"].count(YAML_ANCHOR) != 1:
        sys.exit("ewhaus.yaml: anchor not found once")
    new["config/ewhaus.yaml"] = src["config/ewhaus.yaml"].replace(YAML_ANCHOR, YAML_ADD + YAML_ANCHOR)
    BK.mkdir(parents=True, exist_ok=True)
    for k, f in FILES.items():
        shutil.copy2(f, BK / f.name)
    try:
        for k, f in FILES.items():
            f.write_text(new[k])
        for k in ("agents/drops.py", "bench/app.py"):
            py_compile.compile(str(FILES[k]), doraise=True)
        import yaml
        assert yaml.safe_load(FILES["config/ewhaus.yaml"].read_text())["ref_takes"]
    except Exception as e:
        for k, f in FILES.items():
            shutil.copy2(BK / f.name, f)
        sys.exit(f"failed, all four files restored: {e}")
    print(f"patched drops.py, app.py, drops.html, ewhaus.yaml; backups in {BK.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
