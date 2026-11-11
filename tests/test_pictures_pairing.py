#!/usr/bin/env python3
# test_pictures_pairing-rev1-2026-11-11.py, 2026-11-11 05:10 PST. PICSET rev2 (approve sets, keeps), PAIRING (moods) and TYPESET rev4r
# (headline: a kept picture that shares a mood, the colorway nearest the picture). Works on scratch copies; the real picks file is not touched.
import json, random, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agents"))
import picset, pairing, typeset as T
from PIL import Image

ok = bad = 0
def check(name, cond):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    print(("  ok    " if cond else "  FAIL  ") + name)

tmp = Path(tempfile.mkdtemp(prefix="picpair-"))
# 1. subjects in both forms
s = {"subjects": ["a plain one", {"what": "a rose", "moods": ["love", "pain"]}]}
check("subjects() reads plain and {what, moods}", picset.subjects(s) == [("a plain one", []), ("a rose", ["love", "pain"])])

# 2. keeps on a scratch art folder and picks file
picset.ART = tmp / "art"; picset.PICKS = tmp / "picks.json"; T.ART_DIR = picset.ART
d = picset.ART / "test_set/street"; d.mkdir(parents=True)
for stem in ("a-rose", "a-crown", "a-phone"): Image.new("RGB", (40, 40), "white").save(d / f"{stem}.png")
st = {"name": "test set", "niche": "streetwear", "art": "test_set/street", "approve": True,
      "subjects": [{"what": "a rose", "moods": ["love"]}, {"what": "a crown", "moods": ["power", "hustle"]}, {"what": "a phone", "moods": ["tech"]}]}
picset.load = lambda: {"sets": [st], "per_set_per_night": 6, "min_new_for_bundle": 8}
picset.earlier_bundles = lambda s: (0, set())
check("nothing kept -> no pictures for designs", picset.kept_pictures("streetwear") == [])
check("3 waiting for Hov", picset.waiting_keeps() == 3)
picset.save_pick("test_set/street/a-rose", True); picset.save_pick("test_set/street/a-crown", True); picset.save_pick("test_set/street/a-phone", False)
kept = picset.kept_pictures("streetwear")
check("kept pictures are the two kept", sorted(p["stem"] for p in kept) == ["a-crown", "a-rose"])
check("bundle pool takes only kept", sorted(picset.pool(st)) == ["a-crown", "a-rose"])
check("nothing waiting after judging", picset.waiting_keeps() == 0)
try: picset.save_pick("test_set/street/nope", True); check("unknown picture refused", False)
except KeyError: check("unknown picture refused", True)
picset.save_pick("test_set/street/a-phone", None)
check("undo puts it back to judge", picset.waiting_keeps() == 1)

# 3. pairing by mood
pairing.MOODS_FILE = tmp / "moods.yaml"
pairing.write_moods({pairing.key("No Days Off."): ["hustle"], pairing.key("Good Vibes Only."): ["chill", "love"], pairing.key("Error 404."): ["tech"]})
rnd = random.Random(1)
check("hustle statement gets the crown", pairing.pick("No Days Off.", kept, {}, rnd)["stem"] == "a-crown")
check("love statement gets the rose", pairing.pick("Good Vibes Only.", kept, {}, rnd)["stem"] == "a-rose")
check("tech statement with no kept tech picture -> None", pairing.pick("Error 404.", kept, {}, rnd) is None)
check("untagged statement -> None", pairing.pick("Never Seen.", kept, {}, rnd) is None)
two = kept + [{"art": "test_set/street", "stem": "a-crown-2", "what": "a second crown", "moods": ["hustle"], "set": "t"}]
check("least used picture goes first", pairing.pick("No Days Off.", two, {"test_set/street/a-crown": 3}, rnd)["stem"] == "a-crown-2")

# 4. the colorway nearest the picture
red = tmp / "red.png"; Image.new("RGB", (64, 64), (200, 30, 40)).save(red)
grey = tmp / "grey.png"; Image.new("RGB", (64, 64), (120, 120, 120)).save(grey)
names = ["street_mono", "street_rust", "faith_blue"] + [n for n in T.GENERATED.get("streetwear", []) if n.endswith(("_cherry", "_teal", "_sky"))]
pick = T.colorway_for_picture(red, names, random.Random(3))
import colorsys
h = colorsys.rgb_to_hsv(*(int(T.PALETTES[pick]["pop"][i:i + 2], 16) / 255 for i in (1, 3, 5)))[0]
check(f"a red picture gets a red-to-orange accent ({pick})", min(h, 1 - h) < 0.08)
check("a grey picture may take any colorway", T.colorway_for_picture(grey, names, random.Random(3)) in names)

# 5. the layout and the folder
lay = T.LAYOUTS.get("headline") or {}
check("headline layout is paired, art, color from picture", lay.get("picture") == "paired" and lay.get("pictures") == "art" and lay.get("color_from_picture"))
check("art_dir wins in art_key", T.art_key({"art_dir": "street_airbrush/street", "palette": "street_mono", "art_style": "x"}) == "street_airbrush/street")
check("old designs keep their art_key", T.art_key({"palette": "chrome_light", "art_style": "chrome"}) == "chrome/chrome_light")

print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
