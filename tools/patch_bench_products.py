#!/usr/bin/env python3
# patch_bench_products.py rev1 - 2026-10-30 20:40 PDT
# BENCH v2.11 / rev16: product badge from SCOUT rev5 products[] + "hide not-mine" filter chip (on by default).
# Edits bench/index.html only. Every anchor must occur exactly once or nothing is written. Backup to out/.
import sys, shutil, difflib, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "bench" / "index.html"
src = HTML.read_text()
if "hideNotMine" in src:
    print("index.html already patched; nothing to do"); sys.exit(0)

edits = [
    # version comment
    ("<!-- BENCH v2.10 — rev15 — 2026-10-24 14:30 PDT",
     "<!-- BENCH v2.11 — rev16 — 2026-10-30 20:40 PDT — product badge from catalog (SCOUT rev5 products[]); not-mine cards hidden by default, chip toggles. rev15 — 2026-10-24 14:30 PDT"),
    # css
    (".card.flagged{border-color:var(--red)}",
     ".card.flagged{border-color:var(--red)}\n"
     ".pbadge{font-size:11px;padding:1px 6px;border-radius:4px;border:1px solid var(--quiet);cursor:help}\n"
     ".pb-no{border-color:var(--red);color:var(--red);font-weight:bold}\n"
     ".pb-unk{opacity:.6}"),
    # state
    ("let CREASONS = {}, SCALE = null;",
     "let CREASONS = {}, SCALE = null;\n"
     "let hideNotMine = true;   // rev16: not_mine concepts (catalog says Hov can't make it) hidden unless toggled\n"
     "function ptext(c){ const p = c.products || []; const h = p[0];\n"
     "  if (!h || h === 'no_catalog') return 'no catalog'; if (h === 'not_mine') return 'NOT MINE'; if (h === 'unclassified') return 'unclassified';\n"
     "  return p.length + (p.length === 1 ? ' product' : ' products'); }\n"
     "function pclass(c){ const h = (c.products || [])[0]; return h === 'not_mine' ? 'pb-no' : (!h || h === 'unclassified' || h === 'no_catalog') ? 'pb-unk' : 'pb-ok'; }\n"
     "function ptitle(c){ const p = c.products || []; return p.length && !['not_mine','unclassified','no_catalog'].includes(p[0]) ? p.join(', ') : 'from catalog/products.yaml keyword_classes'; }\n"
     "function toggleNotMine(){ hideNotMine = !hideNotMine; sel = 0; applyFilter(); renderApprove(); }"),
    # filter chip, placed before the "N of M shown" label
    ("    <span class=\"lbl\" style=\"margin-left:auto\">${onChange==='setFilter' ? items.length : dflat.length} of ${list.length} shown</span></div>`;",
     "    ${onChange==='setFilter' ? `<span class=\"lbl\" style=\"margin-left:12px\">catalog</span><span class=\"fchip ${hideNotMine?'on':''}\" onclick=\"toggleNotMine()\">hide not-mine</span>` : ''}\n"
     "    <span class=\"lbl\" style=\"margin-left:auto\">${onChange==='setFilter' ? items.length : dflat.length} of ${list.length} shown</span></div>`;"),
    # filter logic
    ("(statusOk(cstatus(c)) || c._panel));",
     "(statusOk(cstatus(c)) || c._panel) && (!hideNotMine || (c.products||[])[0] !== 'not_mine'));"),
    # badge on the card row
    ("<span>${c.digital ? 'digital' : 'physical'}</span>",
     "<span>${c.digital ? 'digital' : 'physical'}</span><span class=\"pbadge ${pclass(c)}\" title=\"${esc(ptitle(c))}\">${ptext(c)}</span>"),
]
for old, _ in edits:
    n = src.count(old)
    if n != 1:
        print(f"anchor found {n} times, expected 1 -- not patching:\n  {old[:110]}"); sys.exit(1)

patched = src
for old, new in edits:
    patched = patched.replace(old, new)

bak = ROOT / "out" / f"index.html.bak-{time.strftime('%Y-%m-%d-%H%M')}"
shutil.copy(HTML, bak)
HTML.write_text(patched)
print(f"backup: {bak}")
print("".join(difflib.unified_diff(src.splitlines(True), patched.splitlines(True), "index.html (before)", "index.html (after)", n=0)))
print("\nnext: restart BENCH (systemctl --user restart <bench unit>) and reload http://localhost:8000")
