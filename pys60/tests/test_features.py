# 0.25.0 features without a network (Python 2.7): forum topics, message links,
# clear cache, stickers, chat background, audio playlist.
# Run: ../tools/mamba/py27/bin/python2 tests/test_features.py
import sys, os, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
TMP = tempfile.mkdtemp()
os.chdir(TMP)
shutil.copy(os.path.join(HERE, "..", "schema.txt"), TMP)

import appuifw
notes = []
answers = []
popups = []
appuifw.note = lambda text, kind="info", *a: notes.append(text)
def query(label, kind, initial=None):
    if answers:
        return answers.pop(0)
    return None
appuifw.query = query
def popup_menu(items, title=None):
    if popups:
        return popups.pop(0)
    return None
appuifw.popup_menu = popup_menu
sel = []
appuifw.selection_list = lambda items, search_field=0: (sel and sel.pop(0)) or None
class Listbox:
    def __init__(self, rows, cb):
        self.rows = rows; self.cb = cb; self.cur = 0
    def set_list(self, rows, cur=0):
        self.rows = rows; self.cur = cur
    def current(self):
        return self.cur
appuifw.Listbox = Listbox

import tgclient, retrotele, tgui

calls = []
replies = {}
class StubClient(tgclient.Client):
    def __init__(self):
        self.me = 7
        self.typing = {}
        self.topic_of = {}
        self.peers = {"u42": {"kind": "user", "name": "Alice"},
                      "h50": {"kind": "supergroup", "name": "Forum", "forum": 1, "hash": 3,
                              "can_write": 1},
                      "h60": {"kind": "channel", "name": "News", "hash": 4, "can_write": 0}}
        self.log = lambda m: None
        self.server_time = lambda: 1700000000
    def call(self, f, ok, err, dc=None, tries=0):
        calls.append(f)
        r = replies.get(f["_"])
        if callable(r):
            r = r(f)
        ok(r)

class StubNet:
    def later(self, secs, fn):
        pass

class StubView:
    key_ = None
    def show(self): pass
    def draw(self): pass
    def at_bottom(self): return 1

class StubApp(retrotele.App):
    def __init__(self):
        self.cfg = tgclient.Store(TMP + "/settings.txt")
        self.net = StubNet()
        self.client = StubClient()
        self.msgs = {}
        self.older = {}
        self.drafts = {}
        self.dialogs = []
        self.topic = None
        self.topic_rows = []
        self.view = None
        self.chat_view = None
        self.list_view = StubView()
        self.busy = u""
        self.screen = "chats"
        self.chat_key = None
        self.loading_older = 0
        self.jump_mid = None
        self.upload = None
        self.clipboard = u""
        self.dir = TMP + os.sep
        self.log = lambda m: None
        self.shown = []
        self.media = type("M", (), {"drop_jobs": lambda s: None, "folder": TMP + os.sep})()
    def show_chats(self):
        self.screen = "chats"; self.chat_key = None; self.shown.append("chats")
    def open_chat_view(self, key):
        self.chat_key = key; self.screen = "chat"; self.shown.append(("chat", key))
        self.view = StubView(); self.view.key_ = key
        self.reload_chat()
    def show_toast(self, a, b):
        self.shown.append(("toast", a, b))

def msg_in(mid, peer, reply_to=None, text="x"):
    m = {"_": "message", "id": mid, "peer_id": {"_": "peerChannel", "channel_id": 50},
         "from_id": {"_": "peerUser", "user_id": 42}, "date": 1700000000, "message": text}
    if reply_to is not None:
        m["reply_to"] = reply_to
    return m

# ================================================================ 1. forum topics
c = StubClient()
# a message straight in topic 5, a reply inside topic 5, one in General
a = c.norm_message(msg_in(10, 50, {"_": "messageReplyHeader", "forum_topic": 1, "reply_to_msg_id": 5}))
assert a["topic"] == 5 and a["reply_to"] == 0, a
b = c.norm_message(msg_in(11, 50, {"_": "messageReplyHeader", "forum_topic": 1,
                                   "reply_to_msg_id": 10, "reply_to_top_id": 5}))
assert b["topic"] == 5 and b["reply_to"] == 10, b
g = c.norm_message(msg_in(12, 50))
assert g["topic"] == 0
t = c.norm_message({"_": "messageService", "id": 5, "peer_id": {"_": "peerChannel", "channel_id": 50},
                    "date": 0, "action": {"_": "messageActionTopicCreate", "title": "T"}})
assert t["topic"] == 5
# add_chat keeps the forum flag
c.add_chat({"_": "channel", "id": 70, "title": "F2", "megagroup": 1, "forum": 1, "access_hash": 1})
assert c.peer("h70")["forum"] == 1

# reply_to objects
assert c.reply_obj("h50", 0) is None
assert c.reply_obj("h50", 9) == {"_": "inputReplyToMessage", "reply_to_msg_id": 9}
c.topic_of["h50"] = 5
assert c.reply_obj("h50", 0) == {"_": "inputReplyToMessage", "reply_to_msg_id": 5}
assert c.reply_obj("h50", 9) == {"_": "inputReplyToMessage", "reply_to_msg_id": 9, "top_msg_id": 5}
c.topic_of["h50"] = 1
assert c.reply_obj("h50", 0) is None
del c.topic_of["h50"]

# the app: open a forum -> topics list -> topic -> history via getReplies -> send -> back
replies["messages.getForumTopics"] = {"_": "messages.forumTopics", "count": 2, "pts": 0,
    "topics": [{"_": "forumTopic", "id": 1, "title": "General", "top_message": 12,
                "unread_count": 0, "date": 0},
               {"_": "forumTopic", "id": 5, "title": "Trains", "top_message": 11,
                "unread_count": 3, "date": 0, "closed": 1}],
    "messages": [msg_in(12, 50, None, "hi all"),
                 msg_in(11, 50, {"_": "messageReplyHeader", "forum_topic": 1,
                                 "reply_to_msg_id": 10, "reply_to_top_id": 5}, "choo")],
    "chats": [], "users": []}
replies["messages.getReplies"] = {"_": "messages.messages", "users": [], "chats": [], "messages": [
    msg_in(11, 50, {"_": "messageReplyHeader", "forum_topic": 1, "reply_to_msg_id": 10,
                    "reply_to_top_id": 5}, "choo"),
    msg_in(10, 50, {"_": "messageReplyHeader", "forum_topic": 1, "reply_to_msg_id": 5}, "first")]}
replies["messages.readDiscussion"] = 1
replies["messages.sendMessage"] = {"_": "updateShortSentMessage", "id": 13, "date": 1, "out": 1}
app = StubApp()
app.open_chat("h50")
assert app.screen == "topics" and len(app.topic_rows) == 2, app.screen
rows = app.topic_box.rows
assert rows[1][0] == u"Trains (closed)" and rows[1][1] == u"(3) Alice: choo", rows
assert rows[0][1] == u"Alice: hi all", rows
app.topic_box.cur = 1
app.open_topic_selected()
assert app.topic["id"] == 5 and app.client.topic_of["h50"] == 5
f = [x for x in calls if x["_"] == "messages.getReplies"][-1]
assert f["msg_id"] == 5 and f["peer"]["_"] == "inputPeerChannel", f
assert [m["id"] for m in app.msgs["h50"]] == [10, 11]
rd = [x for x in calls if x["_"] == "messages.readDiscussion"][-1]
assert rd["msg_id"] == 5 and rd["read_max_id"] == 11, rd
# a live message of another topic stays out, one of this topic comes in
app.add_message("h50", g)
assert len(app.msgs["h50"]) == 2
app.add_message("h50", dict(a, id=14))
assert len(app.msgs["h50"]) == 3
# sending goes into the topic and the sent message is shown
app.client.send_text("h50", u"yo", lambda m: app.add_message("h50", m), None)
s = calls[-1]
assert s["_"] == "messages.sendMessage" and s["reply_to"]["reply_to_msg_id"] == 5, s
assert app.msgs["h50"][-1]["id"] == 13
# a page that arrives after switching topic is dropped
app.got_page("h50", 1, [g], 0)
assert app.msgs["h50"][-1]["id"] == 13
# back: topic -> topic list -> chats; the topic's messages are dropped
app.update_chat_menu()
assert appuifw.app.menu[-1][0] == u"Back to topics", appuifw.app.menu[-1]
app.back_to_chats()
assert app.screen == "topics" and app.topic is None and not app.client.topic_of
assert not app.msgs.has_key("h50")
app.back_to_chats()
assert app.shown[-1] == "chats"
# a normal chat still opens directly
replies["messages.getHistory"] = {"_": "messages.messages", "users": [], "chats": [], "messages": []}
app.open_chat("u42")
assert app.shown[-1] == ("chat", "u42")
print "forum topics OK"

# ================================================================ every call serializes
import tl
W = tl.Writer(tl.Schema(os.path.join(HERE, "..", "schema.txt")))
for f in calls:
    W.obj(f)
print "serialize OK (%d calls)" % len(calls)

# ================================================================ every tr() string is translated
import re
have = {}
for l in open(os.path.join(HERE, "..", "lang", "strings.tsv")).read().split("\n"):
    if l.strip():
        have[l.split("\t")[0]] = 1
for fn in ("retrotele.py", "tgui.py"):
    src = open(os.path.join(HERE, "..", fn)).read()
    for s in re.findall(r'tr\(u"((?:[^"\\]|\\.)*)"\)', src):
        assert have.has_key(s), (fn, s)
print "strings OK"
shutil.rmtree(TMP)
