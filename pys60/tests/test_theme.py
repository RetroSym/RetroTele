# Theme switch and the message menu drawn in the dark theme (Python 2.7, no network).
# Run: ../tools/mamba/py27/bin/python2 tests/test_theme.py
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
import retrotele, tgui

# both themes set the same names, and light comes back exactly
light, dark = tgui.LIGHT.keys(), tgui.DARK_THEME.keys()
light.sort(); dark.sort()
assert light == dark
tgui.set_theme(1)
assert tgui.DARK == 1 and tgui.PAPER == 0x101113 and tgui.TEXT == 0xF2F3F4
tgui.set_theme(0)
for k in light:
    assert getattr(tgui, k) == tgui.LIGHT[k], k
# every emoji sheet a theme names is shipped
for t in (tgui.LIGHT, tgui.DARK_THEME):
    for s in ["16_" + c for c in t["SHEET"].values()] + [t["BIG_SHEET"]]:
        assert os.path.exists(os.path.join(HERE, "..", "assets", "emoji%s.png" % s)), s

# the message menu
tgui.ChatView.draw = lambda self: None
app = retrotele.App()
v = app.view = tgui.ChatView(app, "u1")
ran = []
acts = [lambda i=i: ran.append(i) for i in range(12)]
v.open_sheet([u"item"] * 12, acts)
for k in ("left", "right", "0", "*", "#"):
    v.key(k)
assert v.sheet is not None and ran == []
v.key("up"); assert v.sheet_cur == 11            # wraps
v.key("down"); v.key("down"); v.key("select")
assert ran == [1] and v.sheet is None
v.open_sheet([u"a", u"b"], acts); v.key("3"); assert v.sheet is not None   # no third row
v.key("2"); assert ran == [1, 1] and v.sheet is None
# the right key closes the menu first, then leaves the chat
left = []
app.back_to_chats = lambda: left.append(1)
v.open_sheet([u"a"], acts)
app.chat_back(); assert v.sheet is None and not left
app.chat_back(); assert left == [1]
print "theme tests ok"
