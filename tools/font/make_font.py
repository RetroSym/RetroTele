"""Roboto (Google, Apache License 2.0, see LICENSE.Roboto.txt) cut down to the letters of the
app's languages, under names of its own. The two fonts in pys60/assets were made with
  uvx --from fonttools python make_font.py Roboto-Regular.ttf ../../pys60/assets/rt_text.ttf "RT Roboto"
  uvx --from fonttools python make_font.py Roboto-Medium.ttf ../../pys60/assets/rt_bold.ttf "RT Roboto Medium"
from https://github.com/googlefonts/roboto-2/releases/tag/v2.138 (roboto-android.zip)."""
import sys
from fontTools import subset
from fontTools.ttLib import TTFont
U = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x18F, 0x259, *range(0x1A0, 0x1B1), *range(0x218, 0x21C),
     *range(0x2C6, 0x2DE), *range(0x384, 0x3CF), *range(0x400, 0x530), *range(0x1E80, 0x1E86), *range(0x1EA0, 0x1EFA),
     *range(0x2010, 0x2028), *range(0x2030, 0x203B), 0x2044, *range(0x20A0, 0x20C0), 0x2116, 0x2122, 0x2212, 0x2248, 0x2260, 0x2264, 0x2265]
src, out, name = sys.argv[1:]
f = TTFont(src)
o = subset.Options(); o.hinting = False; o.layout_features = []; o.name_IDs = ["*"]; o.notdef_outline = True
s = subset.Subsetter(o); s.populate(unicodes=U); s.subset(f)
for r in list(f["name"].names):
    if r.nameID in (1, 4, 6, 16): f["name"].setName(name.replace(" ", "" if r.nameID == 6 else " "), r.nameID, r.platformID, r.platEncID, r.langID)
    if r.nameID in (2, 17): f["name"].setName("Regular", r.nameID, r.platformID, r.platEncID, r.langID)
f["OS/2"].usWeightClass = 400; f["OS/2"].fsSelection = 0x40; f["head"].macStyle = 0
f.save(out)
c = sorted(f.getBestCmap()); print(out, len(c), "letters")
# the ranges the app may draw with it
r = []; a = p = None
for x in c:
    if p is None or x != p + 1:
        if a is not None: r.append((a, p))
        a = x
    p = x
r.append((a, p)); print([("%x" % a, "%x" % b) for a, b in r if b - a > 20])
