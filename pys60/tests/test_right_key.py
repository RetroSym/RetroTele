# The right softkey: Exit only where it closes the app; the app works without tgbox.right_key.
import sys, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
import appuifw, tgbox, tgui

def h(): pass
tgui.right_key(h)
assert appuifw.app.exit_key_handler is h and tgbox.state["right"] == u"Back"
tgui.right_key(h, u"Exit")
assert tgbox.state["right"] == u"Exit"
del tgbox.right_key                         # an older tgbox.pyd
appuifw.app.exit_key_handler = None
tgui.right_key(h)
assert appuifw.app.exit_key_handler is h

src = open(os.path.join(HERE, "..", "retrotele.py")).read()
assert "exit_key_handler = self." not in src    # every screen goes through right_key
for name, label in re.findall(r'tgui\.right_key\(self\.([\w.]+)(?:, u"([^"]*)")?\)', src):
    assert (label == "Exit") == (name == "exit"), (name, label)
menu = src[src.index("def update_chat_menu"):src.index("def reload_chat")]
assert 'tr(u"Text size"), self.pick_text_size' in menu
assert "Made by\\nManoj Anasuri\\n" in src[src.index("def about"):src.index("def exit(self)")]
print "right key OK"
