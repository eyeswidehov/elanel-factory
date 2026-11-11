#!/usr/bin/env python3
# test_defringe-rev1-2026-11-10.py. Offline, drawn pictures only: a pale rim goes, ink and color stay, bone walled in by ink stays, paper beside the subject goes, picks work.
# Run: .venv/bin/python tests/test_defringe.py
import json, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "agents"))
import defringe as D
fails = []
def check(n, c, got=""):
    print(("PASS " if c else "FAIL ") + n + (f"   got {got!r}" if not c and got != "" else "")); c or fails.append(n)

PAPER = np.array([250., 250., 245.]); PALE = (246, 246, 240, 255)
im = Image.new("RGBA", (600, 600), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
d.rectangle((200, 200, 400, 400), fill=(25, 25, 25, 255)); d.rectangle((260, 260, 340, 340), fill=PALE)   # subject, with pale bone walled in by ink
d.rectangle((401, 260, 460, 340), fill=PALE)                                 # a paper patch beside the subject
d.ellipse((92, 92, 108, 108), fill=PALE); d.ellipse((95, 95, 105, 105), fill=(15, 15, 15, 255))   # a black speck with a pale rim
d.ellipse((90, 490, 110, 510), fill=(170, 20, 30, 255))                      # a red speck
new, body = D.defringe(im, PAPER); a = np.asarray(new); o = np.asarray(im)
check("pale rim of a speck goes transparent", a[100, 93, 3] < 30, int(a[100, 93, 3]))
check("the speck's black ink stays", a[100, 100, 3] > 240 and a[100, 100, :3].max() < 40, a[100, 100].tolist())
check("a red speck stays red", a[500, 100, 3] > 240 and a[500, 100, 0] > 150 and a[500, 100, 1] < 60, a[500, 100].tolist())
check("bone walled in by ink is untouched", (a[300, 300] == o[300, 300]).all(), a[300, 300].tolist())
check("the subject's ink is untouched", (a[230, 300] == o[230, 300]).all(), a[230, 300].tolist())
check("a paper patch beside the subject goes", a[300, 440, 3] < 30, int(a[300, 440, 3]))
check("nothing is added: alpha never rises", (a[..., 3].astype(int) <= o[..., 3].astype(int)).all())
s = D.pale_spots(im, new, PAPER)
check("the walled-in bone is numbered for the hand pass", len(s) == 1 and abs(s[0][1] - 300) < 5 and abs(s[0][2] - 300) < 5, s)
c = D.clear_picks(im, new, PAPER, {"spots": [1]})
check("a picked patch is cleared", np.asarray(c)[300, 300, 3] == 0, int(np.asarray(c)[300, 300, 3]))
check("a pick leaves the subject's ink", (np.asarray(c)[230, 300] == a[230, 300]).all())
try:
    D.clear_picks(im, new, PAPER, {"spots": [9]}); check("a wrong number is refused", False)
except ValueError:
    check("a wrong number is refused", True)
c = D.clear_picks(im, new, PAPER, {"boxes": [[.4, .4, .6, .6]]})
check("a box clears paper color inside it", np.asarray(c)[300, 300, 3] == 0)
check("no picks: unchanged", D.clear_picks(im, new, PAPER, {}) is new)
tmp = Path(tempfile.mkdtemp()); check("no picks file: no picks", D.picks_for(tmp, "x") == {})
(tmp / "paper-picks.json").write_text(json.dumps({"x": {"spots": [1]}})); check("picks read by picture", D.picks_for(tmp, "x") == {"spots": [1]} and D.picks_for(tmp, "y") == {})
r = subprocess.run([sys.executable, str(ROOT / "agents/typeset.py"), "clipart", "--niche", "western", "--keyword", "western png", "--defringe", "--dry-run"], capture_output=True, text=True)
check("--defringe without --art stops", r.returncode != 0 and "--art" in r.stderr, r.stderr[-200:])
print("ALL PASS" if not fails else f"{len(fails)} FAILED: {fails}"); sys.exit(1 if fails else 0)
