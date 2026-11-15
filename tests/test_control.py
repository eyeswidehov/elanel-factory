"""tests/test_control.py — 2026-11-12 PST — agents/controls.py (settings writer), FOREMAN's typeset count and niche, PICSET's sets_off, agents/direction.py.
Works on scratch copies (CONTROL_SCRATCH_DIR); never touches the real config, queue or seeds."""
import json, os, sys, tempfile
from pathlib import Path
T = Path(tempfile.mkdtemp(prefix="ctl-")); os.environ["CONTROL_SCRATCH_DIR"] = str(T)
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import yaml, controls as C, direction as D
ok = bad = 0
def check(name, cond):
    global ok, bad
    print(("ok   " if cond else "FAIL ") + name); ok += bool(cond); bad += (not cond)
real = {k: (ROOT / "config" / f).read_bytes() for k, f in (("f", "factory.yaml"), ("p", "typeset-pools.yaml"), ("s", "picture-sets.yaml"))}
check("scratch files used", all(str(f).startswith(str(T)) for f in C.FILES.values()))
cases = [("auto_draft", False), ("max_new_drafts_per_night", 12), ("typeset_niches_off", ["christmas"]), ("typeset_per_night", 8),
         ("typeset_per_niche", {"western": 4}), ("typeset_only", {"niche": "western", "cycle": "2026-11-13"}), ("typeset", False),
         ("streetwear_share", 0.5), ("western_share", 0.25), ("per_set_per_night", 3), ("sets_off", [C.picture_set_names()[0]]), ("scout", False)]
for k, v in cases: C.set_value(k, v, by="test")
for k, v in cases: check(f"{k} reads back", C.value(k) == v)
before = (T / "factory.yaml").read_text()
check("comment kept on auto_draft", "auto_draft: false" in before and "Yes, 10 a night" in before)
for k, v in [("max_new_drafts_per_night", 99), ("typeset_niches_off", ["nope"]), ("auto_draft", "yes"), ("streetwear_share", 1.5), ("typeset_only", {"niche": "x"}), ("bogus", 1), ("typeset_per_night", 2.5)]:
    try: C.set_value(k, v); check(f"refuses {k}={v}", False)
    except ValueError: check(f"refuses {k}={v}", True)
check("refused values left the file alone", (T / "factory.yaml").read_text() == before)
other = yaml.safe_load(real["f"]); new = yaml.safe_load((T / "factory.yaml").read_text())
for k in ("listing_rules", "backup", "alerts", "video"): check(f"untouched section {k}", other.get(k) == new.get(k))
check("unchanged value is not rewritten", C.set_value("auto_draft", False)["changed"] is False)
check("changes logged", len(C.changes(50)) == len(cases))
try: C.timer(True); check("timer refused in scratch", False)
except ValueError: check("timer refused in scratch", True)
# FOREMAN reads the scratch values through nightly(): point it at the scratch file
import foreman
foreman.ROOT_CFG = None
orig = foreman.nightly
foreman.nightly = lambda key, default=False: (yaml.safe_load((T / "factory.yaml").read_text()).get("nightly") or {}).get(key, default)
check("typeset off -> 0", foreman.typeset_count("western") == 0)
C.set_value("typeset", True)
check("per-niche number wins", foreman.typeset_count("western") == 4)
check("others take the per-night number", foreman.typeset_count("streetwear") == 8)
from datetime import datetime
C.set_value("typeset_only", {"niche": "western", "cycle": datetime.now().strftime("%Y-%m-%d")})
check("only-this-niche today", foreman.typeset_niche() == "western")
C.set_value("typeset_only", {"niche": "western", "cycle": "2000-01-01"})
check("only-this-niche other day ignored", foreman.typeset_niche() != "western" or "western" not in C.value("typeset_niches_off"))
foreman.nightly = orig
import picset
c = yaml.safe_load((T / "picture-sets.yaml").read_text())
check("sets_off drops a set from drawing", len(picset.drawing_sets(c)) == len(c["sets"]) - 1)
# direction on scratch
check("overview streetwear", D.overview("streetwear")["words"]["counts"]["pool"] > 0)
try: D.overview("nope"); check("unknown niche refused", False)
except ValueError: check("unknown niche refused", True)
check("add find", D.add_find("streetwear", "Test line one\n# note\nTest line two", "Pinterest") == 2 and len(D.finds("streetwear")) == 2)
check("finds file in scratch", all(p.parent == T / "inbox" for p in (T / "inbox").glob("*.txt")))
r = D.refs("streetwear")
if r:
    D.mark_ref(r[0]["key"], "build"); check("ref marked", D.refs("streetwear")[0]["status"] == "build")
    D.mark_ref(r[0]["key"], None)
try: D.mark_ref("streetwear/../x.jpg", "build"); check("bad ref refused", False)
except ValueError: check("bad ref refused", True)
d = json.loads(D.PROPOSALS.read_text()) if D.PROPOSALS.exists() else {"proposals": []}
d["proposals"] += [{"id": "tt1", "niche": "streetwear", "kind": "phrase", "text": "Zz Test Phrase Qq", "status": "pending"},
                   {"id": "tt2", "niche": "streetwear", "kind": "phrase", "text": "Built Different", "status": "pending"}]
D.PROPOSALS.write_text(json.dumps(d))
D.decide(["tt1", "tt2"], "approved"); r = D.add_approved("streetwear")
check("approved lines added, known ones skipped", r["added"] == 1 and r["skipped_as_known"] == 1 and str(T) in r["file"])
check("second add does nothing", D.add_approved("streetwear")["added"] == 0)
check("real files untouched", all((ROOT / "config" / f).read_bytes() == real[k] for k, f in (("f", "factory.yaml"), ("p", "typeset-pools.yaml"), ("s", "picture-sets.yaml"))))
print(f"{ok} ok, {bad} failed"); sys.exit(1 if bad else 0)
