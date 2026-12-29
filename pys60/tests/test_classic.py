# RetroTele S^3 (Nokia 808): the Symbian Classic screens of tgclassic.py, on the PC with
# Python 2.7 and the fake S60 modules. No network.
# Run: ../tools/mamba/py27/bin/python2 tests/test_classic.py
import sys, os, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
TMP = tempfile.mkdtemp()
os.chdir(TMP)
shutil.copy(os.path.join(HERE, "..", "schema.txt"), TMP)
# the S^3 build writes edition.py next to the app
f = open(os.path.join(TMP, "edition.py"), "w")
f.write('CLASSIC = 1\nAPP = u"RetroTele S^3"\nVERSION = u"0.35.0 S^3"\n')
f.close()
sys.path.insert(0, TMP)

import appuifw
notes = []
popups = []          # answers for the next pop-ups, by index
popup_seen = []      # what each pop-up offered
answers = []
appuifw.note = lambda text, kind="info", *a: notes.append(text)
def query(label, kind, initial=None):
    if answers:
        return answers.pop(0)
    return None
appuifw.query = query
def popup_menu(items, title=None):
    popup_seen.append(list(items))
    if popups:
        return popups.pop(0)
    return None
appuifw.popup_menu = popup_menu
boxes = []
class Listbox:
    def __init__(self, rows, cb):
        assert rows, "a Listbox needs a row"
        self.rows = rows; self.cb = cb; self.cur = 0; self.sets = 0
        boxes.append(self)
    def set_list(self, rows, cur=0):
        assert rows
        shape = len(self.rows[0])
        for r in rows:
            assert len(r) == shape, "every row of a list has the same shape"
        self.rows = rows; self.cur = cur; self.sets = self.sets + 1
    def current(self):
        return self.cur
    def tap(self, i):            # the finger
        self.cur = i
        self.cb()
appuifw.Listbox = Listbox
class Icon:
    def __init__(self, f, a, b):
        self.args = (f, a, b)
appuifw.Icon = Icon
tabs = {"labels": None, "cb": None, "active": None}
def set_tabs(labels, cb):
    tabs["labels"] = labels; tabs["cb"] = cb
appuifw.app.set_tabs = set_tabs
def activate_tab(i):
    tabs["active"] = i
appuifw.app.activate_tab = activate_tab
class Text:
    color = None
    def __init__(self): self.t = u""
    def set(self, t): self.t = t
    def get(self): return self.t
    def add(self, t): self.t = self.t + t
appuifw.Text = Text
class Canvas:
    def __init__(self, redraw_callback=None, event_callback=None):
        self.size = (360, 520); self.keys = {}
    def bind(self, code, cb): self.keys[code] = cb
    def blit(self, img, **k): pass
appuifw.Canvas = Canvas

import tgclient, retrotele, tgui, tgclassic, lang

# install() ran on import: the app's screens are the classic ones
assert retrotele.CLASSIC == 1
assert tgui.ChatView is tgclassic.ChatView and tgui.ChatListView is tgclassic.ChatListView
assert tgui.PlayerView is tgclassic.PlayerView and tgui.RecordView is tgclassic.RecordView
assert retrotele.APP == u"RetroTele S^3" and retrotele.VERSION == u"0.35.0 S^3"
assert retrotele.App.open_inline.im_func is tgclassic.classic_open_inline

# ---- text for list rows
c = tgclassic.clean
assert c("hello\nworld") == u"hello world"
assert c(u"ok \U0001f44d".encode("utf-8")) == u"ok", c(u"ok \U0001f44d".encode("utf-8"))
assert c(u"\U0001f44d\U0001f525".encode("utf-8")) == u"(Like, Fire)"
assert c(u"\U0001f9ff".encode("utf-8")) == u"(Emoji)"
assert c(u"x" * 50, 10) == u"x" * 9 + u"\u2026"
assert tgclassic.emoji_name("\xe2\x9d\xa4") == u"Heart"
assert c(u"caf\xe9") == u"caf\xe9"

# ---- the app
class StubClient(tgclient.Client):
    def __init__(self):
        self.me = 7
        self.typing = {}
        self.topic_of = {}
        self.online_ = {}
        self.peers = {"u42": {"kind": "user", "name": "Alice", "can_write": 1},
                      "h50": {"kind": "supergroup", "name": "Friends", "hash": 3, "can_write": 1},
                      "h60": {"kind": "channel", "name": "News", "hash": 4, "can_write": 0},
                      "u7": {"kind": "self", "name": "Me"}}
        self.log = lambda m: None
        self.server_time = lambda: 1700000000
        self.sessions = {}
        self.cs = None
    def logged_in(self):
        return 1
    def is_online(self, k):
        return 0
    def call(self, f, ok, err, dc=None, tries=0):
        pass
    def get_history(self, *a, **k):
        pass
    def search_messages(self, *a, **k):
        pass
    def set_typing(self, *a, **k):
        pass

class StubNet:
    def later(self, secs, fn):
        pass

class StubApp(retrotele.App):
    def __init__(self):
        self.cfg = tgclient.Store(TMP + "/settings.txt")
        self.net = StubNet()
        self.client = StubClient()
        self.msgs = {}
        self.older = {}
        self.drafts = {}
        self.read_outs = {}
        self.rows_cache = {}
        self.dialogs = []
        self.archived = []
        self.filters = []
        self.contacts = None
        self.topic = None
        self.topic_rows = []
        self.pinned = {}
        self.view = None
        self.chat_view = None
        self.redraw_armed = 0
        self.busy = u""
        self.screen = None
        self.chat_key = None
        self.loading_older = 0
        self.loading_dialogs = 0
        self.more_dialogs = 0
        self.jump_mid = None
        self.upload = None
        self.clipboard = u""
        self.toast_text = None
        self.toast_gen = 0
        self.is_online = 1
        self.reply_to = 0
        self.editing = None
        self.inline = None
        self.tz = 0
        self.ap_id = None
        self.reaction_list = list(self.REACTION_FALLBACK)
        self.dir = TMP + os.sep
        self.log = lambda m: None
        self.voice = None
        self.media = type("M", (), {"drop_jobs": lambda s: None, "folder": TMP + os.sep})()
        self.list_view = tgui.ChatListView(self)
    def save_cache_soon(self):
        pass
    def load_older(self):
        self.older_asked = 1
    def ap_name(self, apid):
        return u"Wi-Fi Home"

def msg(mid, text, out=0, frm="Alice", key="u42", **extra):
    m = {"id": mid, "out": out, "date": 1700000000 - 600 + mid, "from": frm, "from_key": key,
         "text": text, "media": "", "service": 0}
    m.update(extra)
    return m

tgui.set_theme(1)
app = StubApp()
app.dialogs = [
    {"key": "u42", "date": 1700000000, "unread": 2, "sender": "", "preview": "Hi \xf0\x9f\x91\x8b",
     "top": 10, "out": 0},
    {"key": "h50", "date": 1699990000, "unread": 0, "sender": "Bob", "preview": "see you",
     "top": 5, "out": 0, "muted": 1},
    {"key": "h60", "date": 1699000000, "unread": 0, "sender": "", "preview": "headline", "top": 3,
     "out": 0},
]
app.archived = [{"key": "u99", "date": 1, "unread": 1, "preview": "old"}]
app.client.peers["u99"] = {"kind": "user", "name": "Old"}

# chat list: tabs in the status bar, rows with the kind of chat as a picture
app.show_chats()
lv = app.list_view
assert app.view is lv
box = boxes[-1]
assert tabs["labels"][0].startswith(u"All"), tabs["labels"]
assert u"Contacts" in tabs["labels"]
rows = box.rows
assert rows[0][0] == u"Archived (1)", rows[0]
assert rows[1][0] == u"Alice (2)" and rows[1][1].find(u"Hi") >= 0, rows[1]
assert rows[1][1].find(u"\ud83d") < 0                 # no emoji the phone can't draw
assert rows[2][1].find(u"Bob: see you") >= 0 and rows[2][1].find(u"Muted") >= 0, rows[2]
assert len(rows) == 4
assert appuifw.app.title == u"RetroTele S^3", appuifw.app.title
# a redraw with nothing new leaves the list alone (it doesn't jump under the finger)
n = box.sets
lv.draw()
assert box.sets == n and boxes[-1] is box
# the Channels tab
ti = tabs["labels"].index([l for l in tabs["labels"] if l.startswith(u"Channels")][0])
tabs["cb"](ti)
assert lv.tab == ti and tabs["active"] == ti
assert len(boxes[-1].rows) == 1 and boxes[-1].rows[0][0] == u"News"
tabs["cb"](0)
# archived chats: tap the first row
boxes[-1].tap(0)
assert lv.archived == 1 and tabs["labels"] == [], tabs
assert boxes[-1].rows[0][0] == u"Old (1)", boxes[-1].rows
assert appuifw.app.title == u"Archived"
lv.close_archived()
assert lv.archived == 0 and tabs["labels"][0].startswith(u"All")

# ---- a chat
key = "h50"
app.msgs[key] = [msg(1, "hello all", frm="Alice", key="u42"),
                 msg(2, "this is a long message that goes on and on past one line\nand more",
                     out=1, frm="Me", key="u7"),
                 msg(3, "", media="Photo", photo={"id": 1}, frm="Bob", key="u43"),
                 msg(4, "", media="Voice message 0:04", frm="Bob", key="u43",
                     audio={"voice": 1, "duration": 4, "id": 9, "ext": "ogg"}),
                 msg(5, "Bob joined the group", service=1)]
app.older[key] = 1
app.read_outs[key] = 2
lv.cur = 2
boxes[-1].cur = 2
boxes[-1].tap(2)                     # Friends
assert app.screen == "chat" and isinstance(app.view, tgclassic.ChatView)
assert tabs["labels"] == [] or tabs["labels"] is None
cv = app.view
rows = boxes[-1].rows
assert rows[0][0] == u"Load older messages"
assert rows[1][0].startswith(u"Alice") and rows[1][1] == u"hello all", rows[1]
assert rows[2][0].startswith(u"You") and rows[2][0].find(u"read") >= 0, rows[2]
assert rows[3][1] == u"[Photo]", rows[3]
assert rows[4][1].startswith(u"Voice message 0:04"), rows[4]
assert rows[5][0] == u"Bob joined the group"
assert rows[-1][0] == u"Write message"
assert boxes[-1].cur == len(rows) - 1          # opens at the newest, on Write message
assert appuifw.app.title == u"Friends", appuifw.app.title
# the finger picks the long message: its menu starts with Read full message
popups.append(None)
boxes[-1].tap(2)
assert cv.sel == 1
assert popup_seen[-1][0] == u"Read full message", popup_seen[-1]
# an item after it in the moved menu still runs that item
deleted = []
real_delete = app.delete_message
app.delete_message = lambda m: deleted.append(m["id"])
popups.append(popup_seen[-1].index(u"Delete"))
boxes[-1].tap(2)
assert deleted == [2], deleted
edits = []
app.compose = lambda reply_to=0, editing=None: edits.append((reply_to, editing and editing["id"]))
popups.append(popup_seen[-1].index(u"Reply"))
boxes[-1].tap(2)
assert edits == [(2, None)], edits
del app.compose
app.delete_message = real_delete
# choosing it shows the whole text
popups.append(0)
boxes[-1].tap(2)
assert app.screen == "text"
assert appuifw.app.body.get().find(u"and more") >= 0
assert appuifw.app.body.color == (255, 255, 255)        # dark theme: light text
app.back_to_chat()
cv = app.view
# a short message keeps the normal order (Reply first)
popups.append(None)
boxes[-1].tap(1)
assert popup_seen[-1][0] == u"Reply", popup_seen[-1]
# picking Delete from a reordered menu still runs Delete (index maps back)
items = popup_seen[-1]
assert app.selected_message()["id"] == 1
# Load older messages
boxes[-1].tap(0)
assert getattr(app, "older_asked", 0) == 1
# Write message opens the phone's editor, in the theme's text colour
boxes[-1].tap(len(boxes[-1].rows) - 1)
assert app.screen == "compose", app.screen
assert isinstance(appuifw.app.body, Text) and appuifw.app.body.color == (255, 255, 255)
app.editor.set(u"draft text")
app.cancel_compose()
assert app.screen == "chat"
assert boxes[-1].rows[-1][1] == u"Draft: draft text", boxes[-1].rows[-1]
# selection made by the finger is what Options > Selected message uses
boxes[-1].cur = 3
assert app.selected_message()["id"] == 3
# a new message while at the bottom: the list follows it
boxes[-1].cur = len(boxes[-1].rows) - 1
app.msgs[key].append(msg(6, "new one", frm="Alice", key="u42"))
cv.draw()
assert boxes[-1].rows[-2][1] == u"new one" and boxes[-1].cur == len(boxes[-1].rows) - 1
# a channel you can't write in has no Write row
app.back_to_chats()
app.msgs["h60"] = [msg(1, "headline", frm="News", key="h60")]
app.open_chat("h60")
assert boxes[-1].rows[-1][1] == u"headline" and boxes[-1].cur == 0

# ---- settings: a setting list; a tap runs the same choice as the old menu
app.back_to_chats()
app.settings()
sv = app.view
assert isinstance(sv, tgclassic.SettingsView)
names = [r[0] for r in boxes[-1].rows]
assert names[0] == u"Connection" and boxes[-1].rows[0][1] == u"Wi-Fi Home", boxes[-1].rows[0]
assert u"Text size" not in names and u"Chat background" not in names
ii = names.index(u"Auto-download pictures")
was = boxes[-1].rows[ii][1]
boxes[-1].tap(ii)
assert boxes[-1].rows[ii][1] != was, (was, boxes[-1].rows[ii])
ti = names.index(u"Theme")
popups.append(1)                     # Light
boxes[-1].tap(ti)
assert tgui.DARK == 0 and boxes[-1].rows[ti][1].startswith(u"Light"), boxes[-1].rows[ti]
popups.append(0)
boxes[-1].tap(ti)
assert tgui.DARK == 1
# Back goes to the chats
appuifw.app.exit_key_handler()
assert app.screen == "chats"

# ---- reactions by name
app.open_chat("u42")
app.msgs["u42"] = [msg(1, "hi", reactions=[{"emoji": "\xf0\x9f\x91\x8d", "count": 3, "chosen": 1}])]
app.view.draw()
assert boxes[-1].rows[0][1].find(u"3 reactions, yours") >= 0, boxes[-1].rows[0]
sent = []
app.send_reaction = lambda m, e: sent.append(e)
app.show_react_strip(app.msgs["u42"][0])
rv = app.view
assert isinstance(rv, tgclassic.ReactView)
assert boxes[-1].rows[0] == (u"Like", u"used 3 times, yours"), boxes[-1].rows[0]
assert boxes[-1].rows[-1][0] == u"No reaction (remove mine)"
boxes[-1].tap(1)
assert sent == ["\xe2\x9d\xa4"], sent

# ---- player: rows to tap instead of keys
class Snd:
    def __init__(self): self.st = 2; self.pos = 5000000
    def duration(self): return 65000000
    def current_position(self): return self.pos
    def state(self): return self.st
    def stop(self): self.st = 1
    def play(self, *a): self.st = 2
    def set_position(self, p): self.pos = p
    def close(self): pass
import audio
audio.EPlaying = 2
pv = tgui.PlayerView(app, {"title": "Song", "performer": "Band", "duration": 65}, "x.mp3")
app.view = pv
pv.sound = Snd()
pv.show()
r = boxes[-1].rows
assert r[0] == (u"Song", u"Band  0:05 / 1:05"), r[0]
assert r[1][0] == u"Pause"
boxes[-1].tap(3)                       # +10 s
assert pv.sound.pos == 15000000
boxes[-1].tap(1)                       # pause
assert boxes[-1].rows[1][0] == u"Play"

# ---- screens keep the status bar and softkeys
seen = []
appuifw.app.screen = "large"
app.set_screen("full")
assert appuifw.app.screen == "normal"

# ---- pictures in the chat list, and a phone that refuses them
tgclassic._icons["loaded"] = 1
tgclassic._icons["set"] = {}
for n in tgclassic.ICON_NAMES:
    tgclassic._icons["set"][n] = Icon("x.mif", 1, 2)
app.show_chats()
r = boxes[-1].rows
assert len(r[1]) == 3 and r[1][2] is tgclassic._icons["set"]["user"], r[1]
assert r[2][2] is tgclassic._icons["set"]["group"] and r[3][2] is tgclassic._icons["set"]["channel"]
assert r[0][2] is tgclassic._icons["set"]["archived"]
class PickyListbox(Listbox):
    def __init__(self, rows, cb):
        if len(rows[0]) == 3:
            raise SymbianError("no icons")
        Listbox.__init__(self, rows, cb)
class SymbianError(Exception):
    pass
appuifw.Listbox = PickyListbox
app.list_view.list.box = None
app.list_view.draw()
assert len(boxes[-1].rows[1]) == 2 and tgclassic._icons["set"] is None
appuifw.Listbox = Listbox

print("classic OK: chat list, tabs, chat rows, menus, compose, settings, reactions, player")
shutil.rmtree(TMP)
