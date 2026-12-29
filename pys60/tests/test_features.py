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
def selection_list(items, search_field=0):
    if sel:
        return sel.pop(0)
    return None
appuifw.selection_list = selection_list
class Listbox:
    def __init__(self, rows, cb):
        self.rows = rows; self.cb = cb; self.cur = 0
    def set_list(self, rows, cur=0):
        self.rows = rows; self.cur = cur
    def current(self):
        return self.cur
appuifw.Listbox = Listbox
class Canvas:
    def __init__(self, redraw_callback=None, event_callback=None):
        self.size = (240, 292); self.keys = {}
    def bind(self, code, cb): self.keys[code] = cb
    def blit(self, img, **k): pass
appuifw.Canvas = Canvas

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
        self.pinned = {}
        self.view = None
        self.chat_view = None
        self.list_view = StubView()
        self.redraw_armed = 0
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

# ================================================================ 2. message link, clear cache
replies["channels.exportMessageLink"] = {"_": "exportedMessageLink", "link": "https://t.me/c/50/11", "html": ""}
app = StubApp()
app.chat_key = "h50"
app.copy_link({"id": 11})
f = calls[-1]
assert f["_"] == "channels.exportMessageLink" and f["id"] == 11 and f["channel"]["access_hash"] == 3, f
assert app.clipboard == u"https://t.me/c/50/11"
# the menu offers it only in channels / supergroups
items = []
appuifw.popup_menu = lambda it, title=None: (items.append(list(it)), None)[1]
m = {"id": 11, "key": "h50", "out": 0, "text": "hi", "media": "", "service": 0, "from_key": "u42",
     "photo": None, "audio": None, "file": None, "poll": None, "buttons": None, "photo_file": None}
app.message_menu(m)
assert u"Copy link" in items[-1], items[-1]
app.chat_key = "u42"
app.message_menu(dict(m, key="u42"))
assert u"Copy link" not in items[-1]
assert u"React" in items[-1], items[-1]
# Saved Messages: reactions are Premium-only tags, so React shows for Premium accounts only
old_me = app.client.me
app.client.me = 77
app.chat_key = "u77"
for prem in (0, 1):
    app.client.add_user({"_": "user", "id": 77, "self": True, "first_name": "Me", "premium": prem})
    app.message_menu(dict(m, key="u77"))
    assert (u"React" in items[-1]) == prem, (prem, items[-1])
app.client.me = old_me
app.chat_key = "u42"
assert retrotele.err_msg(retrotele.RpcError(403, "PREMIUM_ACCOUNT_REQUIRED")) == \
    u"This needs Telegram Premium."
appuifw.popup_menu = popup_menu

md = os.path.join(TMP, "media") + os.sep
os.mkdir(md); os.mkdir(md + "Pictures")
open(md + "p1m.jpg", "wb").write("x" * 3000)
open(md + "77.mp3", "wb").write("x" * 2000)
open(md + "Pictures" + os.sep + "kept.jpg", "wb").write("x" * 10)
app.media.folder = md
del notes[:]
answers[:] = [1]
app.clear_cache()
assert notes[-1] == u"Cache cleared: 4 KB freed.", notes
assert sorted(os.listdir(md)) == ["Pictures"] and os.listdir(md + "Pictures") == ["kept.jpg"]
app.clear_cache()
assert notes[-1] == u"The cache is empty."
print "link + cache OK"

# ================================================================ 3. stickers
replies["messages.getAllStickers"] = {"_": "messages.allStickers", "hash": 0, "sets": [
    {"_": "stickerSet", "id": 100, "access_hash": 8, "title": "Cats", "short_name": "cats",
     "count": 2, "hash": 0},
    {"_": "stickerSet", "id": 101, "access_hash": 9, "title": "Old", "short_name": "o",
     "count": 1, "hash": 0, "archived": 1}]}
replies["messages.getStickerSet"] = {"_": "messages.stickerSet", "packs": [], "keywords": [],
    "set": {}, "documents": [
    {"_": "document", "id": 501, "access_hash": 5, "file_reference": "fr", "date": 0,
     "mime_type": "image/webp", "size": 1, "dc_id": 2, "attributes": [
        {"_": "documentAttributeSticker", "alt": "\xf0\x9f\x98\xba",
         "stickerset": {"_": "inputStickerSetID", "id": 100, "access_hash": 8}}]},
    {"_": "document", "id": 502, "access_hash": 6, "file_reference": "fr2", "date": 0,
     "mime_type": "application/x-tgsticker", "size": 1, "dc_id": 2, "attributes": []}]}
replies["messages.sendMedia"] = {"_": "updates", "users": [], "chats": [], "date": 0, "seq": 0,
                                 "updates": []}
app = StubApp()
app.sticker_sets = None
app.chat_key = "u42"; app.screen = "chat"
app.set_screen = lambda mode: None
later = []
app.net.later = lambda secs, fn: later.append(fn)
sel[:] = [0]
app.pick_sticker_pack()
assert len(app.sticker_sets) == 1 and app.sticker_sets[0]["title"] == "Cats"
gs = calls[-1]
assert gs["_"] == "messages.getStickerSet" and gs["stickerset"]["id"] == 100, gs
later.pop(0)()
assert app.screen == "stickers" and isinstance(app.view, tgui.StickerView)
v = app.view
assert v.emojis == ["\xf0\x9f\x98\xba", ""] and v.slots == 2
v.key("right"); v.key("right")
assert v.i == 1
assert v.label() == u"Sticker 2 / 2"
import graphics
del graphics.drawn[:]
v.draw()
drawn = u" | ".join([t[2] for t in graphics.drawn])
assert drawn.find(u"Cats") >= 0 and drawn.find(u"Sticker 2 / 2") >= 0, drawn
app.back_to_chat = lambda: app.shown.append("back")
app.jump_latest = lambda: None
v.choose()
sm = calls[-1]
assert sm["_"] == "messages.sendMedia" and sm["media"]["id"]["id"] == 502, sm
assert sm["media"]["id"]["file_reference"] == "fr2" and sm["peer"]["_"] == "inputPeerUser"
assert app.shown[-1] == "back"
# packs are fetched once per run
n = len(calls); app.screen = "chat"; sel[:] = []
app.pick_sticker_pack()
assert len(calls) == n
print "stickers OK"

# ================================================================ 4. chat background
assert tgui.mix(0x000000, 0xFFFFFF, 0, 4) == 0 and tgui.mix(0x000000, 0xFFFFFF, 4, 4) == 0xFFFFFF
assert tgui.mix(0x102030, 0x304050, 1, 2) == 0x203040
class G:
    def __init__(self): self.ops = []
    def clear(self, c): self.ops.append(("clear", c))
    def rectangle(self, r, fill=None): self.ops.append(("rect", r, fill))
gg = G(); tgui.paint_background(gg, 240, 320, 0)
assert gg.ops == [("clear", tgui.BG_CHAT)]
gg = G(); tgui.paint_background(gg, 240, 320, 1)
assert len(gg.ops) == 24 and gg.ops[0][2] == 0xD8F0E0 and gg.ops[-1][2] == 0xA8D8B9
assert gg.ops[-1][1][3] >= 320
gg = G(); tgui.paint_background(gg, 240, 320, 99)   # unknown preset: the default
assert gg.ops == [("clear", tgui.BG_CHAT)]
app = StubApp()
assert app.chat_bg() == 0
popups[:] = [5]
app.pick_background()
assert app.chat_bg() == 5 and app.cfg.get("chat_bg") == "5"
print "background OK"

# ================================================================ text size
assert app.text_size() == 0
popups[:] = [2]
app.pick_text_size()
assert app.text_size() == 2 and app.cfg.get("text_size") == "2"
popups[:] = [None]
app.pick_text_size()
assert app.text_size() == 2                          # cancelled: unchanged
assert app.text_size_name(0) == u"15 (Normal)" and app.text_size_name(4) == u"8"
assert tgui.text_line(u"abc", 4) == (10, 8)
assert tgui.text_line(u"a " + unichr(tgui.SENT), 4) == (16, 13)     # room for the emoji
for bad in ("9", "-1", "x"):
    app.cfg.set("text_size", bad)
    assert app.text_size() == 0
print "text size OK"

# ================================================================ 5. audio playlist
import audio
app = StubApp()
app.set_screen = lambda mode: None
md = os.path.join(TMP, "music") + os.sep
os.mkdir(md)
app.media.folder = md
later = []
app.net.later = lambda secs, fn: later.append(fn)
def track(mid, aid, ext="mp3", voice=0):
    open(md + aid + "." + ext, "wb").write("x")
    return {"id": mid, "out": 0, "text": "", "media": "Audio", "service": 0,
            "audio": {"id": aid, "ext": ext, "title": "T" + aid, "voice": voice, "size": 1}}
app.msgs["u42"] = [track(1, "a1"), {"id": 2, "text": "hi", "audio": None},
                   track(3, "v1", "ogg", 1), track(4, "a2"), track(5, "a3")]
app.chat_key = "u42"; app.screen = "chat"
app.back_to_chat = lambda: setattr(app, "screen", "chat")
assert [m["id"] for m in app.playlist()] == [1, 4, 5]
del audio.played[:]
app.play_audio(app.msgs["u42"][0])
v = app.view
assert isinstance(v, tgui.PlayerView) and v.track == (0, 3), v.track
assert [x[0] for x in appuifw.app.menu][1:3] == [u"Next track", u"Previous track"]
v.key("down")
assert app.view.track == (1, 3) and audio.played[-1].endswith(u"a2.mp3"), audio.played
app.view.key("up")
assert app.view.track == (0, 3)
# pausing is not the end of the track
def advances():
    out = [f for f in later if f.__name__ == "<lambda>"]
    del later[:]
    return out
v = app.view
old = audio.states[-1]
v.toggle()
assert not v.playing()
advances()
old(audio.EPlaying, audio.EOpen, 0)
assert not later
v.toggle()
assert v.playing()
# a track that ends by itself goes on to the next one
del later[:]
audio.states[-1](audio.EPlaying, audio.EOpen, 0); later[0]()
assert app.view.track == (1, 3)
app.play_step(1)
assert app.view.track == (2, 3)
advances()
audio.states[-1](audio.EPlaying, audio.EOpen, 0); later[0]()       # the last one: nothing more, no toast
assert app.view.track == (2, 3) and not [x for x in app.shown if x[0] == "toast"]
app.play_step(1)
assert app.shown[-1][0] == "toast"
print "playlist OK"

# ================================================================ 6. malformed replies
# A reply with missing fields must end in on_err (status cleared, a toast), never
# in an exception inside the network callback (which also drops the other replies
# of the same packet).
from mtproto import RpcError
bad = {}
class GuardClient(StubClient):
    call = tgclient.Client.__dict__["call"]       # the real one, with its guard
    main_dc = 2
    def session(self, dc=None):
        class S:
            def invoke(s, f, ok, err):
                r = bad.get(f["_"])
                if callable(r):
                    r = r(f)
                ok(r)
        return S()
gc = GuardClient()
got = []
gc.call({"_": "help.getConfig"}, lambda res: got.append(res["missing"]), lambda e: got.append(e))
assert isinstance(got[-1], RpcError) and got[-1].message == "BAD_REPLY", got
assert retrotele.err_msg(got[-1]).find(u"could not read") >= 0
# one broken topic, pack or sticker is skipped, the rest still shows
bad["messages.getForumTopics"] = {"_": "messages.forumTopics", "topics": [
    {"_": "forumTopic", "title": "no id"}, {"_": "forumTopicDeleted", "id": 3},
    {"_": "forumTopic", "id": 7, "top_message": 99}], "messages": None}
gc.get_topics("h50", got.append, got.append)
assert [r["id"] for r in got[-1]] == [7] and got[-1][0]["title"] == "General", got[-1]
bad["messages.getForumTopics"] = {"_": "messages.forumTopics", "topics": [
    {"_": "forumTopic", "id": 8, "title": "T", "top_message": 4}],
    "messages": [{"_": "messageEmpty", "id": 4}]}
gc.get_topics("h50", got.append, got.append)
assert got[-1][0]["id"] == 8 and got[-1][0]["preview"] == "", got[-1]
bad["messages.getAllStickers"] = {"_": "messages.allStickers", "sets": [
    {"_": "stickerSet", "title": "no id"}, {"_": "stickerSet", "id": 5, "access_hash": 1}]}
gc.get_sticker_sets(got.append, got.append)
assert [st["id"] for st in got[-1]] == [5] and got[-1][0]["title"] == "?", got[-1]
bad["messages.getAllStickers"] = {"_": "messages.allStickersNotModified"}
gc.get_sticker_sets(got.append, got.append)
assert got[-1] == []
bad["messages.getStickerSet"] = {"_": "messages.stickerSet", "documents": [
    {"_": "document", "id": 1}, {"_": "documentEmpty", "id": 2},
    {"_": "document", "id": 3, "access_hash": 4, "attributes": None}]}
gc.get_sticker_set({"id": 5, "hash": 1}, got.append, got.append)
assert [x["doc"]["id"] for x in got[-1]] == [3] and got[-1][0]["emoji"] == "", got[-1]
bad["channels.exportMessageLink"] = {"_": "exportedMessageLink"}
gc.message_link("h50", 3, got.append, got.append)
assert got[-1] == ""
app = StubApp(); app.client = gc; app.chat_key = "h50"
app.copy_link({"id": 3})
assert app.shown[-1] == ("toast", u"Copy link", u"Could not load"), app.shown
# the app side: a failed load clears "Loading..." and says why
app = StubApp()
app.client = gc
app.done_wait = lambda: setattr(app, "busy", u"")
app.status = lambda t: setattr(app, "busy", t)
bad["messages.getForumTopics"] = lambda f: None          # not even a dict
app.open_chat("h50")
assert app.busy == u"" and app.shown[-1][0] == "toast", app.shown
assert app.shown[-1][2].find(u"could not read") >= 0, app.shown[-1]
bad["messages.getAllStickers"] = {"_": "messages.allStickers", "sets": [{"_": "stickerSet"}]}
app.sticker_sets = None; app.screen = "chat"; app.chat_key = "u42"; del notes[:]
app.pick_sticker_pack()
assert app.busy == u"" and notes[-1].find(u"No sticker packs") >= 0, notes
print "malformed replies OK"

# ================================================================ 7. pinned message banner
replies["messages.getHistory"] = {"_": "messages.messages", "users": [], "chats": [], "messages": []}
replies["messages.search"] = {"_": "messages.messages", "users": [], "chats": [],
                              "messages": [msg_in(33, 50, None, "rules: be nice")]}
app = StubApp()
app.redraw = lambda: None
app.set_screen = lambda mode: None
app.avatars = type("A", (), {"draw": lambda *a: None})()
app.hhmm = lambda d: u"12:00"
app.chat_empty_text = lambda: u"empty"
app.draft_preview = lambda k: u""
app.toast_text = None
retrotele.App.open_chat_view(app, "h60")           # the real one: it asks for the pin
f = calls[-1]
assert f["_"] == "messages.search" and f["filter"]["_"] == "inputMessagesFilterPinned", f
assert f["limit"] == 1 and f["q"] == ""
assert app.pinned_msg("h60")["id"] == 33
app.screen = "chat"; app.update_chat_menu()
assert u"Pinned message" in [x[0] for x in appuifw.app.menu]
jumped = []
app.jump_to_message = lambda k, mid: jumped.append((k, mid))
app.jump_pinned()
assert jumped == [("h60", 33)]
# opening the chat again does not ask again; a pin update does
n = len(calls)
app.load_pinned("h60")
assert len(calls) == n
replies["messages.search"] = {"_": "messages.messages", "users": [], "chats": [], "messages": []}
c2 = StubClient(); c2.ui = app
c2.one_update({"_": "updatePinnedChannelMessages", "channel_id": 60, "messages": [33],
               "pts": 0, "pts_count": 0})
assert len(calls) == n + 1 and app.pinned_msg("h60") is None
app.update_chat_menu()
assert u"Pinned message" not in [x[0] for x in appuifw.app.menu]
# a chat without pins draws no banner; one with a pin draws it under the header
import graphics
app.pinned["h60/0"] = app.client.norm_message(msg_in(33, 50, None, "rules: be nice"))
v = tgui.ChatView(app, "h60")
app.log = lambda m: sys.stderr.write(m + "\n")
del graphics.drawn[:]
v.show()
drawn = u" | ".join([x[2] for x in graphics.drawn])
assert drawn.find(u"rules: be nice") >= 0 and drawn.find(u"Pinned") >= 0, repr(drawn)
print "pinned OK"

# ================================================================ 8. mark all read (confirm, one call at a time)
replies["messages.readHistory"] = {"_": "messages.affectedMessages", "pts": 0, "pts_count": 0}
replies["channels.readHistory"] = {"_": "boolTrue"}
app = StubApp()
app.save_cache_soon = lambda: None
app.redraw = lambda: None
app.dialogs = [{"key": "u42", "unread": 2, "top": 9, "mark": 0},
               {"key": "h50", "unread": 0, "top": 4, "mark": 0},
               {"key": "h60", "unread": 5, "top": 70, "mark": 1}]
app.list_view.rows = lambda: app.dialogs + [{"key": "archived", "archived_row": 1, "unread": 3}]
later = []
app.net.later = lambda secs, fn: later.append((secs, fn))
n = len(calls)
answers[:] = [0]                       # "No": nothing happens
app.mark_tab_read()
assert len(calls) == n and app.dialogs[0]["unread"] == 2 and not later
answers[:] = [1]
app.mark_tab_read()
assert app.dialogs[0]["unread"] == 0 and app.dialogs[2]["unread"] == 0 and app.dialogs[2]["mark"] == 0
assert len(calls) == n + 1 and calls[-1]["_"] == "messages.readHistory" and calls[-1]["max_id"] == 9
assert len(later) == 1 and later[0][0] >= 0.3          # the next one waits
later.pop(0)[1]()
assert calls[-1]["_"] == "channels.readHistory" and calls[-1]["max_id"] == 70, calls[-1]
later.pop(0)[1]()
assert not later and app.shown[-1] == ("toast", u"Done", u"2 chats marked as read"), app.shown
app.mark_tab_read()                    # nothing unread: no question, a toast
assert app.shown[-1] == ("toast", u"Mark all read", u"All caught up!")
print "mark all read OK"

# ================================================================ every call serializes
import tl
W = tl.Writer(tl.Schema(os.path.join(HERE, "..", "schema.txt")))
for f in calls:
    W.obj(f)
print "serialize OK (%d calls)" % len(calls)

# ================================================================ every tr() string is translated
import re, glob
have = {}
for l in open(os.path.join(HERE, "..", "lang", "strings.tsv")).read().split("\n"):
    if l.strip():
        have[l.split("\t")[0].decode("utf-8")] = 1
for fn in glob.glob(os.path.join(HERE, "..", "*.py")):
    if os.path.basename(fn).startswith("lang"):
        continue
    for lit in re.findall(r'tr\(((?:u"(?:[^"\\]|\\.)*"\s*)+)\)', open(fn).read()):
        s = eval("".join(re.findall(r'u"(?:[^"\\]|\\.)*"', lit)).replace('"u"', ''))
        assert have.has_key(s), (os.path.basename(fn), s)
for s in retrotele.ERRORS.values():      # err_msg() translates these
    assert have.has_key(s), s
print "strings OK"
shutil.rmtree(TMP)
