#!/usr/bin/env python3
"""
patch_drops_requests-rev1-2026-11-28.py  (2026-11-28 PST)
Hov 2026-11-28: "yes build kittl generation into drops." DROPS rev6: candidate requests. On BENCH /drops Hov ticks references, gives the words
for the piece and what he wants, and asks for 1-4 candidates. The request waits in the drop's record: the box cannot reach Kittl (it is a
connector of Claude's sessions), so Claude makes the images in a session (`drops.py requests` lists what waits, `drops.py fill` adds the
results as pieces, source kittl, with the model, prompt and tokens spent). The words on a piece are only Hov's: an empty words field means a
picture with no words. Anchor-checked, idempotent, backups in out/patches/requests-<stamp>/, py_compile, restore on failure.
"""
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"requests-{datetime.now():%Y-%m-%d-%H%M}"

DROPS_FUNCS = r'''# ---------------------------------------------------------------- candidate requests (rev6): Hov asks on BENCH, Claude makes them through Kittl
def kittl_cfg() -> dict:
    K = cfg().get("kittl") or {}
    return {"max_per_request": int(K.get("max_per_request") or 4), "default_count": int(K.get("default_count") or 3),
            "tokens_per_image": int(K.get("tokens_per_image") or 0)}


def find_request(d: dict, req_id: str) -> dict:
    for q in d.get("requests") or []:
        if q["req_id"] == req_id:
            return q
    raise KeyError(f"no request {req_id} in {d['drop_id']}")


def request(drop_id: str, refs: list | None = None, words: str = "", ask: str = "", count: int | None = None, by: str = "cli") -> dict:
    """Hov asks for candidates made from references. Nothing is generated here: the request waits for a Claude session (`requests`, `fill`).
    `words` is the text on the piece, exactly as Hov gives it; empty means a picture with no words (Claude adds none of its own)."""
    K = kittl_cfg(); count = int(count or K["default_count"]); refs = list(dict.fromkeys(refs or []))
    if not 1 <= count <= K["max_per_request"]:
        raise ValueError(f"1 to {K['max_per_request']} candidates a request")
    if not refs and not ask.strip():
        raise ValueError("tick at least one reference, or say what you want")
    if len(words) > 600 or len(ask) > 2000:
        raise ValueError("words up to 600 characters, what you want up to 2000")
    out = {}
    def fn(d):
        if d.get("released_at"):
            raise ValueError(f"{drop_id} is released")
        for r in refs:
            find_ref(d, r)
        if not read_brief(d["niche"])["answered"]:
            raise ValueError(f"the {d['niche']} niche has no brief yet: answer at least one question under Niche briefs first")
        d["req_seq"] = int(d.get("req_seq") or 0) + 1                  # a counter, so a cancelled request's id is never reused
        q = {"req_id": f"q{d['req_seq']:02d}", "refs": refs, "words": words.strip(), "ask": ask.strip(), "count": count, "status": "open",
             "est_tokens": count * K["tokens_per_image"], "asked_at": now(), "asked_by": by, "pieces": []}
        d.setdefault("requests", []).append(q); out["q"] = q
    change(drop_id, fn)
    return out["q"]


def cancel_request(drop_id: str, req_id: str) -> dict:
    out = {}
    def fn(d):
        q = find_request(d, req_id)
        if q["status"] != "open":
            raise ValueError(f"{req_id} is {q['status']}, not waiting")
        q["status"] = "cancelled"; q["cancelled_at"] = now(); out["q"] = q
    change(drop_id, fn)
    return out["q"]


def fill_request(drop_id: str, req_id: str, images: list, model: str = "", tokens: int = 0, prompt: str = "") -> dict:
    """Claude's side: the images made for a request become pieces (source kittl) and the request is marked made, with what it cost."""
    q = find_request(find(read(), drop_id), req_id)
    if q["status"] != "open":
        raise ValueError(f"{req_id} is {q['status']}, not waiting")
    if not images:
        raise ValueError("no images")
    made = [add_piece(drop_id, Path(f), "kittl", "", [q["words"]] if q["words"] else [],
                      extra={"request": req_id, "kittl": {"model": model, "prompt": prompt}})["piece_id"] for f in images]
    out = {}
    def fn(d):
        r = find_request(d, req_id)
        r.update({"status": "made", "pieces": made, "model": model, "prompt": prompt, "tokens": int(tokens), "made_at": now()}); out["q"] = r
    change(drop_id, fn)
    return out["q"]


def requests_view(d: dict) -> list:
    """What BENCH shows: waiting and made requests (a cancelled one is gone from the page), newest first."""
    return [q for q in reversed(d.get("requests") or []) if q["status"] != "cancelled"]


def waiting() -> list:
    """Every waiting request with what Claude needs to make it: the references' files, notes and takes, the words, the niche brief."""
    out = []
    for d in read()["drops"]:
        for q in d.get("requests") or []:
            if q["status"] == "open":
                out.append({"drop_id": d["drop_id"], "title": d["title"], "niche": d["niche"], "story": d["story"], "words_file": d["words_file"],
                            "brief": read_brief(d["niche"])["fields"], "request": q, "refs": [r for r in d.get("refs") or [] if r["ref_id"] in q["refs"]]})
    return out


'''

DROPS_CLI = r'''        elif x.cmd == "request":
            q = request(x.drop, [t.strip() for t in x.refs.split(",") if t.strip()], x.words, x.ask, x.count)
            print(f"{q['req_id']}: {q['count']} candidates asked, about {q['est_tokens']} Kittl tokens. Waiting for a Claude session.")
        elif x.cmd == "requests":
            W = waiting()
            print(f"{len(W)} request(s) waiting") if W else print("no requests waiting")
            for w in W:
                q = w["request"]
                print(f"\n{w['drop_id']}  {q['req_id']}  {q['count']} candidates (about {q['est_tokens']} tokens)  asked {q['asked_at']}\n"
                      f"  drop: {w['title']} ({w['niche']}): {w['story']}\n  words on the piece: {q['words'] or '(none: a picture with no words)'}\n"
                      f"  what Hov wants: {q['ask'] or '-'}\n  words file: {w['words_file']}")
                for r in w["refs"]:
                    print(f"  {r['ref_id']}  {r['file']}  take: {', '.join(r.get('take') or []) or '-'}  note: {r.get('note') or '-'}")
                for k, v in w["brief"].items():
                    if v: print(f"  brief {k}: {v[:300]}")
        elif x.cmd == "fill":
            q = fill_request(x.drop, x.request, x.images, x.model, x.tokens, x.prompt)
            print(f"{q['req_id']} made: {', '.join(q['pieces'])} ({q['tokens']} tokens, {q['model'] or 'model not given'})")
        elif x.cmd == "cancel":
            cancel_request(x.drop, x.request); print(f"{x.request} cancelled")
'''

APP_ROUTES = r'''class DropRequest(BaseModel):
    drop: str
    refs: list[str] = []
    words: str = ""
    ask: str = ""
    count: int = 3


@app.post("/api/drops/request")
def drops_request(b: DropRequest):
    """v2.24: Hov asks for candidates made from references. Only records the request: Claude makes the images in a session (Kittl connector)."""
    import drops as D
    return {"request": _drops_call(D.request, b.drop, b.refs, b.words, b.ask, b.count, by="bench")}


class DropRequestOnly(BaseModel):
    drop: str
    request: str


@app.post("/api/drops/request/cancel")
def drops_request_cancel(b: DropRequestOnly):
    import drops as D
    return {"cancelled": _drops_call(D.cancel_request, b.drop, b.request)["req_id"]}


class DropVerdict(BaseModel):'''

HTML_ASK = r'''const ASK = {refs: [], words: '', ask: '', count: 0};
function askPanel(){
  const refs = D.refs || [], rq = D.requests || [], K = D.kittl || {max_per_request: 4, default_count: 3, tokens_per_image: 0};
  if(!ASK.count) ASK.count = K.default_count;
  ASK.refs = ASK.refs.filter(id => refs.some(r => r.ref_id === id));
  const open = rq.filter(q => q.status === 'open'), made = rq.filter(q => q.status === 'made');
  const line = q => `${esc(q.req_id)} · ${q.count} candidate${q.count > 1 ? 's' : ''}${q.refs.length ? ' from ' + q.refs.map(esc).join(', ') : ''} · ${q.words ? 'words: “' + esc(q.words) + '”' : 'no words'}${q.ask ? ' · ' + esc(q.ask) : ''}`;
  return `<section class="panel askbox">
    <h2>Ask for candidates</h2>
    <p class="quiet">Claude makes candidates through your Kittl account from the references you tick, your notes on them, the niche brief and your words. They arrive under Pieces for you to keep or kill. Pressing the button only saves the request: it is made when you next tell Claude to make it, because only a Claude session can reach Kittl.</p>
    <fieldset class="take"><legend>Made from these references</legend>${refs.map(r => `<label><input type="checkbox" data-askref value="${esc(r.ref_id)}" ${ASK.refs.includes(r.ref_id) ? 'checked' : ''}>${esc(r.ref_id)}${r.note ? '' : ' (no note yet)'}</label>`).join('') || '<span class="quiet">Pin a reference first.</span>'}</fieldset>
    <label class="bq"><b>Words on the piece</b><span class="quiet">Exactly as you want them. Claude adds none of its own. Leave empty for a picture with no words.</span><textarea data-ask="words" maxlength="600">${esc(ASK.words)}</textarea></label>
    <label class="bq"><b>What you want</b><span class="quiet">Anything the references and your notes on them don't already say.</span><textarea data-ask="ask" maxlength="2000">${esc(ASK.ask)}</textarea></label>
    <div class="row"><label class="quiet">How many <select data-ask="count">${Array.from({length: K.max_per_request}, (_, i) => `<option ${i + 1 === +ASK.count ? 'selected' : ''}>${i + 1}</option>`).join('')}</select></label>
      <span class="quiet" id="askcost">${K.tokens_per_image ? `about ${ASK.count * K.tokens_per_image} Kittl tokens` : ''}</span>
      <button class="act main" data-act="ask">Ask for candidates</button></div>
    ${open.map(q => `<div class="row req"><span class="tag">waiting for Claude</span><span>${line(q)}${q.est_tokens ? ` · about ${q.est_tokens} tokens` : ''}</span><span style="flex:1"></span><button class="act plain" data-act="cancelreq" data-q="${esc(q.req_id)}">Cancel</button></div>`).join('')}
    ${made.length ? `<details><summary>Made so far: ${made.length} request${made.length > 1 ? 's' : ''}, ${made.reduce((n, q) => n + (q.tokens || 0), 0)} tokens</summary>${made.map(q => `<div class="quiet" style="margin:6px 0">${line(q)} · made ${esc((q.made_at || '').replace('T', ' '))} · ${q.pieces.map(esc).join(', ')} · ${q.tokens || 0} tokens${q.model ? ' · ' + esc(q.model) : ''}</div>`).join('')}</details>` : ''}
  </section>`;
}
document.getElementById('drop').addEventListener('input', e => {
  const t = e.target;
  if(t.matches('[data-askref]')){ ASK.refs = [...document.querySelectorAll('[data-askref]:checked')].map(x => x.value); return; }
  if(!t.dataset.ask) return;
  ASK[t.dataset.ask] = t.dataset.ask === 'count' ? +t.value : t.value;
  const K = D.kittl || {}, c = document.getElementById('askcost'); if(c && K.tokens_per_image) c.textContent = `about ${ASK.count * K.tokens_per_image} Kittl tokens`;
});
function refCard(r){'''

HTML_ACTS = r'''    if(act === 'ask'){
      const j = await post('/api/drops/request', {drop: cur, refs: ASK.refs, words: ASK.words, ask: ASK.ask, count: +ASK.count});
      ASK.refs = []; ASK.words = ''; ASK.ask = ''; flash(`${j.request.req_id} saved. Tell Claude to make it.`, true); return load();
    }
    if(act === 'cancelreq'){ await post('/api/drops/request/cancel', {drop: cur, request: b.dataset.q}); flash('Request cancelled', true); return load(); }
    if(act === 'saveref'){'''

TESTS = r'''# ---- rev6: candidate requests (Hov asks, Claude fills them from Kittl)
qd = drops.new_drop("Ask Test", "source", "A drop for requests.")["drop_id"]
ra = drops.add_ref(qd, art("askref.png"), "the halftone", ["color"])["ref_id"]
refused("a request with no reference and nothing asked", lambda: drops.request(qd, [], "WORDS", ""), word="tick at least one")
refused("a request naming a reference the drop does not have", lambda: drops.request(qd, ["r99"]), exc=KeyError)
refused("five candidates in one request", lambda: drops.request(qd, [ra], count=5), word="1 to 4")
q = drops.request(qd, [ra, ra], "  Proof over propaganda ", "angel, redacted", 3)
check("a request is saved waiting, with Hov's words as given", q["status"] == "open" and q["words"] == "Proof over propaganda" and q["refs"] == [ra] and q["req_id"] == "q01")
check("it says about what it will cost", q["est_tokens"] == 3 * drops.kittl_cfg()["tokens_per_image"])
check("asking makes no piece", drops.find(drops.read(), qd)["pieces"] == [])
w = [x for x in drops.waiting() if x["drop_id"] == qd]
check("Claude's list carries the reference's file, note and take", len(w) == 1 and w[0]["refs"][0]["note"] == "the halftone" and w[0]["refs"][0]["take"] == ["color"])
drops.save_brief("empty-niche", {"means": "x"}); drops.save_brief("empty-niche", {"means": ""})
ed = drops.new_drop("No Brief", "empty-niche", "s")["drop_id"]
refused("a request for a niche with no brief", lambda: drops.request(ed, [], "", "anything"), word="no brief yet")
f = drops.fill_request(qd, "q01", [art("k1.png"), art("k2.png")], "MAI Image 2.7", 42, "the prompt")
pc = drops.find(drops.read(), qd)["pieces"]
check("filling adds the images as kittl pieces tied to the request", f["pieces"] == ["p01", "p02"] and all(p["source"] == "kittl" and p["request"] == "q01" and p["brand"] == "ewhaus" for p in pc))
check("the pieces carry Hov's words and the model and prompt", pc[0]["lines"] == ["Proof over propaganda"] and pc[0]["kittl"] == {"model": "MAI Image 2.7", "prompt": "the prompt"})
check("the request is marked made with what it cost", f["status"] == "made" and f["tokens"] == 42 and not [x for x in drops.waiting() if x["drop_id"] == qd])
refused("filling a request twice", lambda: drops.fill_request(qd, "q01", [art("k3.png")]), word="not waiting")
q2 = drops.request(qd, [], "", "a picture only", 1)
check("a request with no words is a picture with no words", q2["words"] == "" and q2["req_id"] == "q02")
drops.cancel_request(qd, "q02")
check("a cancelled request leaves the page and the waiting list", [x["req_id"] for x in drops.requests_view(drops.find(drops.read(), qd))] == ["q01"])
refused("cancelling it again", lambda: drops.cancel_request(qd, "q02"), word="not waiting")
check("a cancelled request's id is not reused", drops.request(qd, [ra])["req_id"] == "q03")
q4 = drops.request(qd, [ra], "boss babe", "")
f4 = drops.fill_request(qd, q4["req_id"], [art("k4.png")])
check("a piece whose asked words are on the never-list is held", "never says" in drops.piece_hold(drops.piece(drops.find(drops.read(), qd), f4["pieces"][0])))
j = A.drops_request(A.DropRequest(drop=qd, refs=[ra], words="Hi", ask="", count=2))["request"]
g = json.loads(A.drops_data(drop=qd).body)["drop"]
check("BENCH saves a request and lists it", j["status"] == "open" and g["requests"][0]["req_id"] == j["req_id"] and g["kittl"]["max_per_request"] == 4)
check("BENCH shows which request a piece came from", g["pieces"][0]["request"] == "q01")
check("BENCH cancels a request", A.drops_request_cancel(A.DropRequestOnly(drop=qd, request=j["req_id"]))["cancelled"] == j["req_id"])
try: A.drops_request(A.DropRequest(drop=qd, refs=["r99"])); check("BENCH: an unknown reference is a 404", False)
except Exception as e: check("BENCH: an unknown reference is a 404", getattr(e, "status_code", 0) == 404)
print("ALL PASS" if not fails else'''

EDITS = {
"agents/drops.py": ("def fill_request(", [
    ('drops-rev5-2026-11-27.py\n',
     'drops-rev6-2026-11-28.py\nrev6 2026-11-28 PST: candidate requests (Hov: "yes build kittl generation into drops"). Hov ticks references, gives the words and asks\n'
     '  for 1-4 candidates on BENCH; the request waits until a Claude session makes the images through the Kittl connector (the box cannot\n'
     '  reach Kittl) and adds them as pieces with `fill`. The words on a piece are only Hov\'s; no words given means a picture with none.\n'),
    ('  drops.py brief [niche]   ',
     '  drops.py request <drop> [--refs r01,r02] [--words W] [--ask A] [--count N]   rev6: ask for candidates (BENCH does this for Hov)\n'
     '  drops.py requests | fill <drop> <request> <image>... [--model M] [--tokens N] [--prompt P] | cancel <drop> <request>   rev6: Claude\'s side\n'
     '  drops.py brief [niche]   '),
    ('def add_piece(drop_id: str, src: Path, source: str = "hov", note: str = "", lines: list | None = None, name: str | None = None) -> dict:',
     'def add_piece(drop_id: str, src: Path, source: str = "hov", note: str = "", lines: list | None = None, name: str | None = None,\n'
     '              extra: dict | None = None) -> dict:'),
    ('        d["pieces"].append(p); made["p"] = p\n',
     '        p.update(extra or {}); d["pieces"].append(p); made["p"] = p\n'),
    ('def set_verdict(drop_id: str, piece_id: str, verdict: str | None, note: str = "") -> dict:',
     DROPS_FUNCS + 'def set_verdict(drop_id: str, piece_id: str, verdict: str | None, note: str = "") -> dict:'),
    ('            "to_judge": sum(not p.get("verdict") for p in ps),',
     '            "to_judge": sum(not p.get("verdict") for p in ps), "requests_open": sum(q["status"] == "open" for q in d.get("requests") or []),'),
    ('    a = sub.add_parser("toref"); a.add_argument("drop"); a.add_argument("piece")\n',
     '    a = sub.add_parser("toref"); a.add_argument("drop"); a.add_argument("piece")\n'
     '    a = sub.add_parser("request"); a.add_argument("drop"); a.add_argument("--refs", default=""); a.add_argument("--words", default="")\n'
     '    a.add_argument("--ask", default=""); a.add_argument("--count", type=int)\n'
     '    sub.add_parser("requests")\n'
     '    a = sub.add_parser("fill"); a.add_argument("drop"); a.add_argument("request"); a.add_argument("images", nargs="+")\n'
     '    a.add_argument("--model", default=""); a.add_argument("--tokens", type=int, default=0); a.add_argument("--prompt", default="")\n'
     '    a = sub.add_parser("cancel"); a.add_argument("drop"); a.add_argument("request")\n'),
    ('        elif x.cmd == "toref":\n', DROPS_CLI + '        elif x.cmd == "toref":\n'),
]),
"config/ewhaus.yaml": ("\nkittl:", [
    ('    profanity: [fuck,',
     '    profanity: [fuck,'),
]),
"bench/app.py": ("def drops_request(", [
    ('bench/app.py — BENCH v2.23 (',
     'bench/app.py — BENCH v2.24 (2026-11-28: "Ask for candidates" on /drops, requests Claude fills through Kittl; Hov: "yes build kittl generation into drops"). v2.23 ('),
    ('"takes": D.ref_takes()}', '"takes": D.ref_takes()}\n    kittl = D.kittl_cfg()                                                                     # v2.24'),
    ('        out["drop"] = {**D.summary(d), "words_file": d["words_file"],',
     '        out["drop"] = {**D.summary(d), "words_file": d["words_file"], "requests": D.requests_view(d), "kittl": kittl,'),
    ('"spec", "ocr_checked")}', '"spec", "ocr_checked", "request")}'),
    ('class DropVerdict(BaseModel):', APP_ROUTES),
]),
"bench/drops.html": ("function askPanel(", [
    ('<!-- bench/drops.html rev5 — 2026-11-27 PST — ',
     '<!-- bench/drops.html rev6 — 2026-11-28 PST — "Ask for candidates": tick references, give the words, ask for 1-4; the request waits for a Claude session, which makes them through Kittl and adds them as pieces (Hov: "yes build kittl generation into drops"). rev5 — 2026-11-27 PST — '),
    ('Tick what to take from each and say what you like about it. This is a pinboard for now: nothing is made from a reference yet.</p>',
     'Tick what to take from each and say what you like about it. Candidates are made from them with Ask for candidates, below the pinboard.</p>'),
    ("""<div class="grid rgrid">${refs.map(refCard).join('') || '<p class="quiet">No references yet.</p>'}</div>""",
     """<div class="grid rgrid">${refs.map(refCard).join('') || '<p class="quiet">No references yet.</p>'}</div>\n    ${askPanel()}"""),
    ("['Add designs', 'Pin references first if you like (never printed). Then upload finished designs with Add finished designs.'],",
     "['Add designs', 'Pin references (never printed), then Ask for candidates made from them, or upload finished designs yourself.'],"),
    ("""<span class="tag">${esc(p.source)}</span>""", """<span class="tag">${esc(p.source)}${p.request ? ' ' + esc(p.request) : ''}</span>"""),
    ('function refCard(r){', HTML_ASK),
    ("    if(act === 'saveref'){", HTML_ACTS),
    ('.act.plain{border-color:transparent;', '.req{border-top:1px solid var(--line);padding-top:8px;font-size:13px}\n  .act.plain{border-color:transparent;'),
]),
"tests/test_drops.py": ("drops.fill_request(", [
    ('print("ALL PASS" if not fails else', TESTS),
]),
}
YAML_ADD = ('\n# rev6 2026-11-28: candidate requests on /drops (Hov: "yes build kittl generation into drops"). Claude makes them in a session through the\n'
            '# Kittl connector; these only shape the request form and its cost line.\n'
            'kittl:\n  max_per_request: 4\n  default_count: 3\n'
            '  tokens_per_image: 21        # measured 2026-11-27: 3 images cost 63 tokens; it varies by model\n')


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
