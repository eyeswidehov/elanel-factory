#!/usr/bin/env python3
# patch_report_honest-rev1-2026-11-09.py
# Created 2026-11-09 PST (Hov: "Yes, fix it"; pipeline audit High 4). FOREMAN rev22: failed steps head Needs you; "ready to draft" counts what is really waiting; a dry run keeps out of latest.md;
# a rules check that crashes says so; a status check with Etsy errors is PARTIAL. listing_rules rev4b: held_count counts only approved designs.
# Anchor-checked and idempotent; backs up to out/; restores on a compile failure.
import py_compile, shutil, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; TS = datetime.now().strftime("%Y-%m-%d-%H%M%S")
Fs = {"f": ROOT / "agents/foreman.py", "l": ROOT / "agents/listing_rules.py"}; S = {k: p.read_text() for k, p in Fs.items()}
if "listings_waiting" in S["f"]: print("already patched"); sys.exit(0)
def line(k, prefix):
    hits = [x for x in S[k].split("\n") if x.startswith(prefix)]
    if len(hits) != 1: sys.exit(f"{k}: line found {len(hits)} times, nothing changed: {prefix[:60]!r}")
    return hits[0]
drafts = line("f", '    L.append(f"- **{after[\'drafts_on_etsy\']} drafts** on Etsy wait for you')
concepts = line("f", '    L.append(f"- **{after[\'concepts_pending\']} concepts** to approve on BENCH')
designs = line("f", '    L.append(f"- **{after[\'designs_pending\']} designs** to judge')
rules_if = '    if after.get("rules_held"):                                                  # rev12\n'
rules = line("f", '        L.append(f"- **{after[\'rules_held\']} ready listing(s) held from Etsy by the listing rules**')
P = {"f": [
 ('foreman-rev21-2026-11-09.py\n', 'foreman-rev22-2026-11-09.py\n'),
 ('rev21 2026-11-09 PST — config nightly.picture_line', 'rev22 2026-11-09 PST — the report: failed and partial steps head Needs you, empty items are left out, "ready to draft" means approved and not on Etsy, a dry run writes dry-<date>.md and leaves latest.md alone, a failed rules check is reported. `tools/patch_report_honest.py`.\nrev21 2026-11-09 PST — config nightly.picture_line'),
 ('        "listings_ready": sum(1 for l in listings if l.get("status") == "ready" and l.get("variant_id")),\n',
  '        "listings_ready": sum(1 for l in listings if l.get("status") == "ready" and l.get("variant_id")),\n        "listings_waiting": sum(1 for l in listings if l.get("status") == "ready" and l.get("variant_id") and l.get("files") and l["variant_id"] not in {p.get("variant_id") for p in published if p.get("complete") and p.get("listing_id")}\n                                and l["variant_id"] in {v.get("variant_id") for v in variants if v.get("status") in ("approved", "hov_star")}),   # rev22\n'),
 ('    L.append("## Needs you")\n', '    L.append("## Needs you")\n    n_needs = len(L)                                                            # rev22\n    for name, status, secs, tail in self.steps:\n        if status in ("FAILED", "PARTIAL"):\n            L.append(f"- **STEP {status}: `{name}`**" + (f": {tail}" if tail else ""))\n'),
 (concepts + "\n", "    if after['concepts_pending']:\n    " + concepts + "\n"),
 (designs + "\n", "    if after['designs_pending']:\n    " + designs + "\n"),
 (drafts + "\n", "    if after['drafts_on_etsy']:\n    " + drafts + "\n"),
 (rules_if + rules + "\n", '    if isinstance(after.get("rules_held"), str):                                 # rev22: the check itself failed\n        L.append(f"- **The listing rules could not be checked:** {after[\'rules_held\']}")\n    elif after.get("rules_held"):                                                # rev12\n        L.append(f"- **{after[\'rules_held\']} approved listing(s) held from Etsy by the listing rules** (title, price, section, duplicate, claims): `python3 agents/listing_rules.py` names each rule")\n    if after.get("listings_waiting") and not nightly("auto_draft"):              # rev22\n        L.append(f"- {after[\'listings_waiting\']} approved listing(s) written and not on Etsy yet; automatic drafting is off. To send some: `python3 agents/herald.py publish --max N`")\n'),
 ('    L.extend(backup_lines())                                                    # rev17\n', '    L.extend(backup_lines())                                                    # rev17\n    if len(L) == n_needs:                                                        # rev22\n        L.append("Nothing needs you.")\n'),
 ('("listings_ready", "listings ready to draft")]', '("listings_waiting", "listings ready to draft (approved, not on Etsy)")]'),
 ('    p = REPORTS / f"foreman-{self.started:%Y-%m-%d-%H%M}.md"\n    p.write_text(text + f"\\n\\n_generated {datetime.now():%Y-%m-%d %H:%M} PDT by FOREMAN rev18_\\n")\n    (REPORTS / "latest.md").write_text(p.read_text())\n',
  '    p = REPORTS / (f"dry-{self.started:%Y-%m-%d-%H%M}.md" if self.dry else f"foreman-{self.started:%Y-%m-%d-%H%M}.md")   # rev22: a dry run never replaces the real report\n    p.write_text(text + f"\\n\\n_generated {datetime.now():%Y-%m-%d %H:%M} PST by FOREMAN rev22_\\n")\n    if not self.dry:\n        (REPORTS / "latest.md").write_text(p.read_text())\n'),
 ('    if name == "scout" and "queue:" not in out: return "FAILED"\n', '    if name == "scout" and "queue:" not in out: return "FAILED"\n    if name == "herald" and re.search(r"checked on Etsy: .*HTTP \\d+", out): return "PARTIAL"   # rev22: `states` prints no done line\n'),
 ],
 "l": [('def held_count() -> int:\n    """For FOREMAN: how many pending listings the rules would hold."""\n    try:\n        ctx = Context()\n        return sum(1 for l in ctx.pending() if ctx.validate(l))\n    except Exception:\n        return 0\n',
        'def held_count():\n    """For FOREMAN: how many APPROVED pending listings the rules would hold (HERALD already refuses unapproved designs). A string means the check itself failed. rev4b"""\n    try:\n        ctx = Context()\n        return sum(1 for l in ctx.pending() if ctx.card(l).get("status") in ("approved", "hov_star") and ctx.validate(l))\n    except Exception as e:\n        return f"{type(e).__name__}: {str(e)[:160]}"\n')],
}
for k, L in P.items():
    for a, _ in L:
        if S[k].count(a) != 1: sys.exit(f"{k}: anchor found {S[k].count(a)} times, nothing changed: {a[:70]!r}")
for k, p in Fs.items(): shutil.copy2(p, ROOT / "out" / f"{p.name}.bak-{TS}-patch-report")
for k, L in P.items():
    for a, b in L: S[k] = S[k].replace(a, b, 1)
for k, p in Fs.items(): p.write_text(S[k])
try:
    for p in Fs.values(): py_compile.compile(str(p), doraise=True)
except py_compile.PyCompileError as e:
    for k, p in Fs.items(): shutil.copy2(ROOT / "out" / f"{p.name}.bak-{TS}-patch-report", p)
    sys.exit(f"compile failed, restored: {e}")
print("patched")
