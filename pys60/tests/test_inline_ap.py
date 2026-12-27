# Typing inside the chat (tgbox) and the first choice / backup network (Python 2.7, no network).
# Run: ../tools/mamba/py27/bin/python2 tests/test_inline_ap.py
import sys, os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
import appuifw, socket, tgbox
import retrotele, tgclient, tgui

TMP = tempfile.mkdtemp() + os.sep
notes = []
appuifw.note = lambda text, *a: notes.append(text)


class Net:
    def __init__(self): self.q = []
    def later(self, sec, f): self.q.append(f)
    def run(self):
        q, self.q = self.q, []
        for f in q: f()


class Client:
    busy = 0
    def __init__(self): self.sessions = {}; self.sent = []; self.edits = []
    def can_write(self, k): return 1
    def set_typing(self, k, stop=0): pass
    def short_name(self, k): return "Sam"
    def call_busy(self): return self.busy
    def logged_in(self): return 1
    def send_text(self, key, text, ok, err, reply): self.sent.append((key, text, reply))
    def edit_text(self, key, mid, text, ok, err): self.edits.append((mid, text))


def make():
    app = retrotele.App()
    app.net = Net(); app.dir = TMP
    app.cfg = tgclient.Store(TMP + "settings.txt")
    app.client = Client()
    app.chat_key = "u1"; app.screen = "chat"
    app.msgs = {"u1": []}
    tgui.ChatView.draw = lambda self: None
    tgui.ChatView.show = lambda self: None
    tgui.ChatView.size = lambda self: (320, 212)
    app.update_chat_menu = lambda: None
    app.chat_view = app.view = tgui.ChatView(app, "u1")
    return app


# ---- typing inside the chat
app = make()
app.compose()
assert app.inline is not None and app.screen == "compose" and tgbox.state["open"] == 1
assert app.view is app.chat_view and app.view.edit_lines == 1
assert tgbox.state["place"] == (16, 202, 260, 19)
assert app.cfg.get("inline") == "try"
app.editor.add("x" * 40)
app.net.run()
assert app.view.edit_lines == 2 and app.cfg.get("inline") == "ok"
app.editor.add("\nend")
tgbox.state["send"] = 1                       # centre key
app.net.run()
assert app.client.sent == [("u1", u"x" * 40 + u"\nend", 0)], app.client.sent
assert app.inline is None and tgbox.state["open"] == 0 and app.screen == "chat"
assert app.view.edit_lines == 0 and not app.drafts
app.net.run(); app.net.run()                  # stale polls do nothing
assert len(app.client.sent) == 1

app.compose()                                 # empty: a note, and typing goes on
tgbox.state["send"] = 1; app.net.run()
assert notes and app.inline is not None and app.net.q
app.editor.add("half")
app.set_screen("large")                       # a call takes the screen: the text is kept
assert app.inline is None and app.drafts["u1"] == u"half" and tgbox.state["open"] == 0
app.screen = "chat"; app.compose()
assert app.editor.get() == u"half"
app.cancel_compose()
assert app.drafts["u1"] == u"half" and tgbox.state["open"] == 0

app.compose(0, {"id": 7, "text": "a\nb"})     # editing: never becomes the draft
assert app.editor.get() == u"a\u2029b" and app.compose_title() == u"Edit message"
app.set_screen("large")
assert app.drafts["u1"] == u"half"
app.screen = "chat"; app.compose(0, {"id": 7, "text": "a\nb"}); app.editor.add("c"); app.send_now()
assert app.client.edits == [(7, u"a\nbc")] and app.drafts["u1"] == u"half"

tgbox.state["fail"] = 1                       # the module does not work: old box
app.compose()
assert app.inline is None and app.screen == "compose" and app.cfg.get("inline") is None
tgbox.state["fail"] = 0
app.screen = "chat"; app.cfg.set("inline", "off")
app.compose()
assert app.inline is None and tgbox.state["open"] == 0

# ---- networks
log = []
bad = {}
picks = []
class Apo:
    def __init__(self, i): self.i = i
    def start(self):
        log.append(("start", self.i))
        if bad.has_key(self.i): raise IOError(-3)
    def stop(self): log.append(("stop", self.i))
socket.access_point = Apo
socket.set_default_access_point = lambda a: log.append(("default", a.i))
socket.access_points = lambda: [{"iapid": 1, "name": u"Wi-Fi"}, {"iapid": 2, "name": u"SIM"}, {"iapid": 3, "name": u"Office"}]
socket.select_access_point = lambda: picks.pop(0)
yes = [1]
appuifw.query = lambda *a: yes[0]

class Sess:
    def __init__(self, state): self.state = state; self.drops = 0; self.backoff = 8
    def drop(self, why): self.drops += 1; self.state = "idle"

app = make()
picks[:] = [1, 2]                             # first run: first choice, then the backup
assert app.setup_ap() and app.ap_id == 1
assert (app.ap_get("apid"), app.ap_get("apid2")) == (1, 2)
bad[1] = 1
assert app.setup_ap() and app.ap_id == 2      # Wi-Fi not there: SIM
del bad[1]
assert app.setup_ap() and app.ap_id == 1      # next start tries Wi-Fi first again

s1, s2 = Sess("ready"), Sess("idle")
app.client.sessions = {1: s1, 2: s2}
app.net_result(0); app.net_result(0); app.net_result(1); app.net_result(0); app.net_result(0)
app.net.run()
assert app.ap_id == 1                         # not 3 in a row
app.net_result(0); del log[:]; app.net.run()
assert app.ap_id == 2 and log == [("stop", 1), ("default", 2), ("start", 2)], log
assert s1.drops == 1 and s2.drops == 0 and s1.backoff == 1
app.client.busy = 1                           # never during a call
for i in range(3): app.net_result(0)
app.net.run()
assert app.ap_id == 2
app.client.busy = 0

picks[:] = [3]                                # Connect now with...: this run only
app.connection_pick(3)
assert app.ap_id == 3 and app.ap_get("apid") == 1
app.connection_pick(2)
assert app.cfg.get("ap_ask") == "1"
picks[:] = [2]
assert app.setup_ap() and app.ap_id == 2
picks[:] = [None]                             # cancelled: the first choice
assert app.setup_ap() and app.ap_id == 1
appuifw.popup_menu = lambda *a: 1             # Backup > None
app.connection_pick(1)
assert app.ap_get("apid2") is None and app.ap_other(1) is None and app.ap_other(3) is None
app.connection_pick(2)
app.ap_set("apid", 9); picks[:] = [1]; yes[0] = 0    # deleted on the phone: asked again
assert app.setup_ap() and app.ap_get("apid") == 1
assert [r[1] for r in app.connection_rows()] == [u"Wi-Fi", u"None", u"Off", u"Now on: Wi-Fi"]
print("typing inside the chat + networks OK")
