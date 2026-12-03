#!/usr/bin/env python3
"""
patch_drops_words-rev1-2026-11-28.py  (2026-11-28 PST)
Hov 2026-11-28, after four candidates all carried one line: "is there a reason why 'not everything is as it seems' is the only language
being used? Where do i give new and original language for this type of run in the future?"; "yes build the words box". DROPS rev8: a drop's
words (ewhaus/words/<drop>.txt, one phrase a line) are read and saved from BENCH /drops ("Words for this drop"), and a candidate request can
take several of them: a different line on each candidate, or all of them together on every candidate. The words stay only Hov's: a request's
lines must be in the drop's words, or typed by him for that request. Every save keeps the earlier file in the drop's words-history/ folder.
Anchor-checked, idempotent, backups in out/patches/words-<stamp>/, py_compile, restore on failure.
"""
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "out" / "patches" / f"words-{datetime.now():%Y-%m-%d-%H%M}"

WORDS_FUNCS = r'''# ---------------------------------------------------------------- a drop's words (rev8): Hov's phrases, one a line, edited on BENCH
MAX_WORD_LINES = 200


def text_never(text: str) -> list:
    """Banned words and phrases (config never:) in a line of text, as never_hits gives them for a piece."""
    return never_hits({"lines": [text]})


def drop_words(d: dict) -> list:
    """The drop's phrases: every line of its words file that is not empty and not a # note, in order."""
    f = ROOT / d["words_file"]
    return [l.strip() for l in f.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")] if f.exists() else []


def set_words(drop_id: str, lines: list) -> list:
    """Replace the drop's phrases with these (one phrase each; empty ones dropped, repeats kept once). The file's # notes stay at the top.
    The file as it was is copied to the drop's words-history/ folder first, so no line of Hov's is ever lost."""
    d = find(read(), drop_id)
    if brand.of(d) != "ewhaus":
        raise ValueError(f"{drop_id} is not an ewhaus record")
    keep = list(dict.fromkeys(" ".join(str(l).split()) for l in lines if str(l).strip()))
    if any(l.startswith("#") for l in keep):
        raise ValueError("a phrase can't start with #: that marks a note in the words file")
    if len(keep) > MAX_WORD_LINES or any(len(l) > 600 for l in keep):
        raise ValueError(f"up to {MAX_WORD_LINES} phrases, each up to 600 characters")
    f = ROOT / d["words_file"]; f.parent.mkdir(parents=True, exist_ok=True)
    old = f.read_text() if f.exists() else ""
    notes = [l for l in old.splitlines() if l.lstrip().startswith("#")]
    new = "\n".join(notes + keep) + "\n"
    if new != old:
        if old:
            h = OUTDIR / drop_id / "words-history"; h.mkdir(parents=True, exist_ok=True)
            (h / f"{datetime.now():%Y-%m-%d-%H%M%S}.txt").write_text(old)
        f.write_text(new)
    return keep


def request_lines(q: dict, i: int = 0) -> list:
    """The words that go on candidate number i (from 0) of a request: none, the same for all, or one line each in turn."""
    L = q.get("word_lines") or ([q["words"]] if q.get("words") else [])
    return [L[i % len(L)]] if len(L) > 1 and q.get("words_mode") == "each" else list(L)


'''


def edits_drops():
    return [
        ('"""\ndrops-rev7-2026-11-28.py\n',
         '"""\ndrops-rev8-2026-11-28.py\nrev8 2026-11-28 PST: a drop\'s words on BENCH (Hov: "Where do i give new and original language?"; "yes build the words box"):\n'
         '  `drop_words`, `set_words` (the earlier file is kept in the drop\'s words-history/), and a request may carry several lines, one on each\n'
         '  candidate in turn or all together (`request(lines=, mode=)`, `request_lines`).\n'),
        ('  drop.py brief [niche]', '  drop.py brief [niche]') if False else
        ('  drops.py brief [niche]                            rev2:',
         '  drops.py words <drop> [--add "a phrase"]...       rev8: the drop\'s phrases (Hov\'s; edited on BENCH /drops, "Words for this drop")\n'
         '  drops.py brief [niche]                            rev2:'),
        ('# ---------------------------------------------------------------- garments (rev7)', WORDS_FUNCS + '# ---------------------------------------------------------------- garments (rev7)'),
        ('count: int | None = None, by: str = "cli", garment: str = "") -> dict:\n    """Hov asks for candidates',
         'count: int | None = None, by: str = "cli", garment: str = "",\n            lines: list | None = None, mode: str = "each") -> dict:\n    """Hov asks for candidates'),
        ('    if len(words) > 600 or len(ask) > 2000:\n        raise ValueError("words up to 600 characters, what you want up to 2000")\n',
         '    if len(words) > 600 or len(ask) > 2000:\n        raise ValueError("words up to 600 characters, what you want up to 2000")\n'
         '    if mode not in ("each", "together"):\n        raise ValueError("mode is each (a different line on each candidate) or together (all lines on every candidate)")\n'
         '    lines = list(dict.fromkeys(" ".join(str(l).split()) for l in (lines or []) if str(l).strip()))   # rev8: phrases ticked from the drop\'s words\n'),
        ('        for r in refs:\n            find_ref(d, r)\n        if not read_brief(d["niche"])["answered"]:',
         '        for r in refs:\n            find_ref(d, r)\n'
         '        have = set(drop_words(d)); stray = [l for l in lines if l not in have]\n'
         '        if stray:\n            raise ValueError(f"not in this drop\'s words: {stray[0][:60]!r}. Add it under Words for this drop first, or type it in the words box")\n'
         '        if not read_brief(d["niche"])["answered"]:'),
        ('"refs": refs, "words": words.strip(), "ask": ask.strip(),',
         '"refs": refs, "words": " | ".join(L) if lines else words.strip(), "word_lines": L, "words_mode": mode if len(L) > 1 else "each", "ask": ask.strip(),'),
        ('        d["req_seq"] = int(d.get("req_seq") or 0) + 1 ',
         '        L = lines + ([words.strip()] if words.strip() and words.strip() not in lines else [])\n        d["req_seq"] = int(d.get("req_seq") or 0) + 1 '),
        ('    made = [add_piece(drop_id, Path(f), "kittl", "", [q["words"]] if q["words"] else [],\n'
         '                      extra={"request": req_id, "kittl": {"model": model, "prompt": prompt}})["piece_id"] for f in images]',
         '    made = [add_piece(drop_id, Path(f), "kittl", "", request_lines(q, i),\n'
         '                      extra={"request": req_id, "kittl": {"model": model, "prompt": prompt}})["piece_id"] for i, f in enumerate(images)]'),
        ('    a.add_argument("--ask", default=""); a.add_argument("--count", type=int); a.add_argument("--garment", default="")\n',
         '    a.add_argument("--ask", default=""); a.add_argument("--count", type=int); a.add_argument("--garment", default="")\n'
         '    a.add_argument("--line", dest="lines", action="append", default=[]); a.add_argument("--mode", default="each")\n'
         '    a = sub.add_parser("words"); a.add_argument("drop"); a.add_argument("--add", action="append", default=[])\n'),
        ('x.words, x.ask, x.count, garment=x.garment)\n', 'x.words, x.ask, x.count, garment=x.garment, lines=x.lines, mode=x.mode)\n'),
        ("f\"  drop: {w['title']} ({w['niche']}): {w['story']}\\n  words on the piece: {q['words'] or '(none: a picture with no words)'}\\n\"",
         "f\"  drop: {w['title']} ({w['niche']}): {w['story']}\\n  words on the piece: \" + (\"(none: a picture with no words)\" if not request_lines(q) else \"; \".join(\n"
         "                          f\"candidate {i + 1}: {' + '.join(request_lines(q, i))}\" for i in range(q['count'])) if len(q.get('word_lines') or []) > 1 and q.get('words_mode') == 'each'\n"
         "                          else ' + '.join(request_lines(q))) + \"\\n\""),
        ('        elif x.cmd == "garments":\n',
         '        elif x.cmd == "words":\n            d = find(read(), x.drop)\n            L = set_words(x.drop, drop_words(d) + x.add) if x.add else drop_words(d)\n'
         '            print(f"{len(L)} phrase(s) in {d[\'words_file\']}"); [print(f"  {l}") for l in L]\n'
         '        elif x.cmd == "garments":\n'),
    ]


APP_ROUTE = r'''class DropWords(BaseModel):
    drop: str
    lines: list[str]


@app.post("/api/drops/words")
def drops_words(b: DropWords):
    """v2.26: Hov's phrases for a drop, one a line (ewhaus/words/<drop>.txt; the earlier file is kept in the drop's words-history/)."""
    import drops as D
    L = _drops_call(D.set_words, b.drop, b.lines)
    return {"words": [{"text": l, "never": [t for t, _ in D.text_never(l)]} for l in L]}


class DropGarment(BaseModel):
'''


def edits_app():
    return [
        ('bench/app.py — BENCH v2.25 (',
         'bench/app.py — BENCH v2.26 (2026-11-28: "Words for this drop" on /drops and several lines on a candidate request; Hov: "yes build the words box"). v2.25 ('),
        ('"words_file": d["words_file"], "requests": D.requests_view(d), "kittl": kittl,',
         '"words_file": d["words_file"], "requests": D.requests_view(d), "kittl": kittl,\n'
         '                       "words": [{"text": l, "never": [t for t, _ in D.text_never(l)]} for l in D.drop_words(d)],   # v2.26'),
        ('class DropGarment(BaseModel):\n', APP_ROUTE),
        ('    count: int = 3\n    garment: str = ""\n', '    count: int = 3\n    garment: str = ""\n    lines: list[str] = []\n    mode: str = "each"\n'),
        ('by="bench", garment=b.garment)}', 'by="bench", garment=b.garment, lines=b.lines, mode=b.mode)}'),
    ]


HTML_WORDS_JS = r'''let WD = null;                                                     // the words box while it has unsaved typing
function wordsSection(){
  const W = D.words || [], bad = W.filter(w => w.never && w.never.length);
  return `<section class="panel"><h2>Words for this drop</h2>
    <p class="quiet">Your phrases for this drop, one per row. They are the only words a candidate may carry: Claude adds none of its own. Tick the ones to use under Ask for candidates. Add to them any time.</p>
    <textarea id="wbox" rows="${Math.max(4, Math.min(14, W.length + 2))}" aria-label="Words for this drop, one phrase per row" placeholder="One phrase per row">${esc(WD !== null ? WD : W.map(w => w.text).join('\n'))}</textarea>
    <div class="row"><button class="act main" data-act="savewords">Save words</button><span class="quiet">${W.length} phrase${W.length === 1 ? '' : 's'} saved${WD !== null ? ' · you have unsaved typing' : ''}</span></div>
    ${bad.map(w => `<div class="warn">“${esc(w.text.slice(0, 80))}” carries ${w.never.map(t => '“' + esc(t) + '”').join(', ')}, which ewhaus never says: a piece with it will be held.</div>`).join('')}
  </section>`;
}
const ASK = {refs: [], words: '', ask: '', count: 0, garment: '', lines: [], mode: 'each'};'''


def edits_html():
    return [
        ('<!-- bench/drops.html rev9 — 2026-11-28 PST — ',
         '<!-- bench/drops.html rev10 — 2026-11-28 PST — "Words for this drop": the drop\'s phrases, one per row, saved from the page; Ask for candidates ticks which to use, a different line on each candidate or all together (Hov: "Where do i give new and original language for this type of run in the future?"). rev9 — 2026-11-28 PST — '),
        ("    ${garmentsSection()}\n    ${askPanel()}\n", "    ${garmentsSection()}\n    ${wordsSection()}\n    ${askPanel()}\n"),
        ("const ASK = {refs: [], words: '', ask: '', count: 0, garment: ''};", HTML_WORDS_JS),
        ("if(!G.some(g => g.garment_id === ASK.garment)) ASK.garment = '';\n",
         "if(!G.some(g => g.garment_id === ASK.garment)) ASK.garment = '';\n"
         "  const W = D.words || []; ASK.lines = ASK.lines.filter(l => W.some(w => w.text === l));\n"),
        ("""    <label class="bq"><b>Words on the piece</b><span class="quiet">Exactly as you want them. Claude adds none of its own. Leave empty for a picture with no words.</span><textarea data-ask="words" maxlength="600">${esc(ASK.words)}</textarea></label>\n""",
         """    <fieldset class="take wl"><legend>Words on the piece: tick from this drop's words</legend>${W.map((w, i) => `<label><input type="checkbox" data-askline="${i}" ${ASK.lines.includes(w.text) ? 'checked' : ''}>${esc(w.text.length > 90 ? w.text.slice(0, 90) + '…' : w.text)}</label>`).join('') || '<span class="quiet">No phrases saved yet. Add them under Words for this drop, above.</span>'}</fieldset>
    <label class="bq"><b>Or words just for this request</b><span class="quiet">Exactly as you want them. Claude adds none of its own. Nothing ticked and nothing typed means a picture with no words.</span><textarea data-ask="words" maxlength="600">${esc(ASK.words)}</textarea></label>
    <label class="bq"><b>When there is more than one line</b><select data-ask="mode"><option value="each" ${ASK.mode === 'each' ? 'selected' : ''}>A different line on each candidate</option><option value="together" ${ASK.mode === 'together' ? 'selected' : ''}>All the lines together on every candidate</option></select></label>\n"""),
        ("  if(t.matches('[data-askref]')){ ASK.refs = [...document.querySelectorAll('[data-askref]:checked')].map(x => x.value); return; }\n",
         "  if(t.matches('[data-askref]')){ ASK.refs = [...document.querySelectorAll('[data-askref]:checked')].map(x => x.value); return; }\n"
         "  if(t.matches('[data-askline]')){ ASK.lines = [...document.querySelectorAll('[data-askline]:checked')].map(x => D.words[+x.dataset.askline].text); return; }\n"
         "  if(t.id === 'wbox'){ WD = t.value; return; }\n"),
        ("count: +ASK.count, garment: ASK.garment});\n      ASK.refs = []; ASK.words = ''; ASK.ask = '';",
         "count: +ASK.count, garment: ASK.garment, lines: ASK.lines, mode: ASK.mode});\n      ASK.refs = []; ASK.words = ''; ASK.ask = ''; ASK.lines = [];"),
        ("    if(act === 'savegarment'){",
         "    if(act === 'savewords'){\n      const j = await post('/api/drops/words', {drop: cur, lines: document.getElementById('wbox').value.split('\\n')});\n"
         "      WD = null; flash(`${j.words.length} phrase${j.words.length === 1 ? '' : 's'} saved`, true); return load();\n    }\n"
         "    if(act === 'savegarment'){"),
        ("  .waitbox{", "  .wl label{border-radius:10px;align-items:flex-start;max-width:100%} .wl input{flex:none;margin-top:2px}\n  .waitbox{"),
    ]


TESTS = r'''
# ---- rev8: a drop's words (Hov's phrases, one a line) and several lines on a request
wd = drops.find(drops.read(), qd)
check("a new drop's words file gives no phrases, only its notes", drops.drop_words(wd) == [])
sw = drops.set_words(qd, ["Proof over propaganda", "  Seek   resonance ", "", "Proof over propaganda", "Question narratives"])
check("saving words drops empty rows, tidies spaces and keeps a repeat once", sw == ["Proof over propaganda", "Seek resonance", "Question narratives"])
wf = (T / wd["words_file"]).read_text()
check("the file keeps its # notes above the phrases", wf.startswith("# ") and wf.rstrip().endswith("Question narratives") and drops.drop_words(wd) == sw)
check("the earlier file is kept in words-history", len(list((drops.OUTDIR / qd / "words-history").iterdir())) == 1)
drops.set_words(qd, sw)
check("saving the same words again writes no new history file", len(list((drops.OUTDIR / qd / "words-history").iterdir())) == 1)
refused("a phrase that starts with #", lambda: drops.set_words(qd, ["# a note"]), word="can't start with #")
qe = drops.request(qd, [ra], "", "", 3, lines=["Proof over propaganda", "Question narratives"])
check("a request with two lines gives each candidate one in turn", [drops.request_lines(qe, i) for i in range(3)] == [["Proof over propaganda"], ["Question narratives"], ["Proof over propaganda"]])
qt = drops.request(qd, [ra], "", "", 2, lines=["Proof over propaganda", "Seek resonance"], mode="together")
check("together puts every line on every candidate", drops.request_lines(qt, 0) == drops.request_lines(qt, 1) == ["Proof over propaganda", "Seek resonance"])
qm = drops.request(qd, [ra], "Typed here", "", 2, lines=["Seek resonance"])
check("a ticked line and typed words are both used", qm["word_lines"] == ["Seek resonance", "Typed here"])
refused("a line that is not in the drop's words", lambda: drops.request(qd, [ra], "", "", 1, lines=["Claude made this up"]), word="not in this drop's words")
refused("a mode that is neither each nor together", lambda: drops.request(qd, [ra], "", "", 1, lines=["Seek resonance"], mode="mix"), word="mode is each")
fe = drops.fill_request(qd, qe["req_id"], [art("w1.png"), art("w2.png"), art("w3.png")])
pl = [drops.piece(drops.find(drops.read(), qd), p)["lines"] for p in fe["pieces"]]
check("filling gives each piece its own line", pl == [["Proof over propaganda"], ["Question narratives"], ["Proof over propaganda"]])
check("an older request with only words still gives those words", drops.request_lines({"words": "Old line"}) == ["Old line"] and drops.request_lines({"words": ""}) == [])
check("a banned phrase in the words is flagged", [t for t, _ in drops.text_never("boss babe energy")] == ["boss babe"])
jw = A.drops_words(A.DropWords(drop=qd, lines=sw + ["Good vibes only"]))["words"]
gw = json.loads(A.drops_data(drop=qd).body)["drop"]["words"]
check("BENCH saves the words and lists them with never-list flags", [w["text"] for w in gw] == sw + ["Good vibes only"] and gw[3]["never"] == ["good vibes only"] and jw == gw)
jq = A.drops_request(A.DropRequest(drop=qd, refs=[ra], count=2, lines=["Seek resonance", "Question narratives"], mode="each"))["request"]
check("BENCH saves the ticked lines on a request", jq["word_lines"] == ["Seek resonance", "Question narratives"] and jq["words_mode"] == "each")
'''
TEST_END = 'print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)'

EDITS = {
    "agents/drops.py": ("def set_words(", edits_drops()),
    "bench/app.py": ("class DropWords(", edits_app()),
    "bench/drops.html": ("function wordsSection(", edits_html()),
    "tests/test_drops.py": ("# ---- rev8: a drop's words", [(TEST_END, TESTS.lstrip("\n") + TEST_END)]),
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
