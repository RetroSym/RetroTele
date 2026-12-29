# The Telegram for Android screens of touch phones (tgdroid.py), painted without a phone.
# Run: ../tools/mamba/py27/bin/python2 tests/test_droid.py
import sys, os, struct, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
import appuifw, graphics, e32

# the fakes know JPEG pictures only, and masks as big as the picture
Image = graphics.Image


def inspect(path):
    d = open(path, "rb").read(24)
    if d[1:4] == "PNG":
        return {"size": struct.unpack(">II", d[16:24])}
    return {"size": (8, 8)}


def load(self, path, callback=None):
    callback(0)


def blit(self, img, target=(0, 0), source=None, mask=None, scale=0):
    if mask is not None:
        if source is None:                 # a smaller mask would repeat on the phone
            assert mask.size == img.size, (mask.size, img.size)
        else:
            w, h = source[1][0] - source[0][0], source[1][1] - source[0][1]
            assert w <= mask.size[0] and h <= mask.size[1], (mask.size, source)
Image.inspect = staticmethod(inspect)
Image.load = load
Image.blit = blit

import tgbox
tgbox.bars = lambda keys, lay=0: (0, 26, 360, 614)
kbd = [1]
tgbox.look = lambda box, cur=None: (kbd[0], len(box["t"]), box["t"])
tgbox.set = lambda box, t: box.update({"t": t})
tgbox.open = lambda *a: {"t": a[0]}
import retrotele, tgui, tgclient
tgui.set_asset_dir(os.path.join(HERE, "..", "assets") + os.sep)
tgui.init_touch(1)
import tgdroid as D
D.install()
retrotele.DROID[0] = D
retrotele.InlineEditor = D.Editor
tgui.CanvasView.size = lambda self: (360, 614)
errors = []

NOW = int(time.time())


class Net:
    def __init__(self): self.q = []
    def later(self, sec, f): self.q.append(f)
    def run(self):
        q, self.q = self.q, []
        for f in q: f()


class Client:
    me = 7
    peers = {"u7": ("Me", "self"), "u1": ("Sam Fox", "user"), "u2": (u"Zo\xeb".encode("utf-8"), "user"),
             "h5": ("A long name of a group nobody can read", "supergroup"), "h6": ("News", "channel")}
    busy = 0
    def __init__(self): self.sent = []; self.topic_of = {}
    def peer(self, k):
        n = self.peers[k]
        return {"name": n[0], "first": n[0], "kind": n[1], "photo": None, "photo_id": 0, "phone": "123"}
    def peer_name(self, k): return self.peers[k][0].decode("utf-8")
    short_name = peer_name
    def is_group(self, k): return self.peers[k][1] == "supergroup"
    def is_online(self, k): return k == "u1"
    def typing_text(self, k): return None
    def status_text(self, k): return u"online"
    def can_write(self, k): return k != "h6"
    def server_time(self): return NOW
    def set_typing(self, k, stop=0): pass
    def preview(self, m): return m["text"]
    def call_busy(self): return 0
    def in_filter(self, f, r): return 1
    def profile_photo(self, k): return None
    def send_text(self, key, text, ok, err, reply): self.sent.append((key, text, reply))


def msg(i, text, **k):
    m = {"id": i, "key": "h5", "out": 0, "from": u"Sam", "from_key": "u1", "text": text, "media": u"",
         "date": NOW - 4000 + i * 10, "reply_to": 0, "edited": 0, "fwd": "", "service": 0,
         "photo": None, "sticker": None, "audio": None, "file": None, "poll": None, "buttons": None,
         "reactions": []}
    m.update(k)
    return m


app = retrotele.App()
app.net = Net(); app.dir = tempfile.mkdtemp() + os.sep
app.cfg = tgclient.Store(app.dir + "settings.txt")
app.log = lambda t: errors.append(t)
app.client = Client(); app.is_online = 1
app.media.app = app.avatars.app = app
app.dialogs = [{"key": k, "unread": u, "mark": 0, "preview": "Hi \xf0\x9f\x98\x81 there", "sender": "Sam", "date": NOW,
                "top": 5, "out": u == 0, "pinned": 1, "muted": u > 9, "read_out": 9}
               for k, u in (("u1", 0), ("h5", 120), ("h6", 3), ("u7", 0), ("u2", 1))] * 6
app.contacts = ["u1", "u2"]


def bad():
    """Painting swallows its errors into the log; none may be there."""
    out = [e for e in errors if e.find("paint") >= 0 or e.find("error") >= 0 or e.find("Error") >= 0]
    assert not out, "\n".join(out)

for dark in (1, 0):
    tgui.set_theme(dark)
    v = app.list_view
    app.show_chats()
    assert isinstance(v, D.ChatList) and v.max_px == 30 * 72 - 514
    bad()
    # the finger: a drag down the list scrolls it, a tap opens the row under it
    v.pointer("down", 180, 500); v.pointer("drag", 180, 480); v.pointer("drag", 180, 300)
    assert v.px == 200.0, v.px
    v.pointer("up", 180, 300)
    v.fling = None
    v.px = 0.0; v.draw()
    a = tgui.hit_find(v.hits, 180, 110 + 72)
    assert a == ("row", 1), a
    # sideways: the next tab comes along and stays
    t0 = v.tab
    v.hscroll_by(300, 300, 200)
    assert v.dx == -200
    v.hfling({"x0": 300, "y0": 300}, 100, 300, [], time.time())
    assert v.tab == t0 + 1
    v.slide = None; v.dx = 0.0; v.switch(t0); v.draw()
    v.drawer(); v.pop.t0 = 0; v.render()
    assert tgui.hit_find(v.hits, 100, 160).k[1] == u"New chat"
    v.close_pop()
    v.search(); v.typed(1, 1, u"z")
    assert [r["key"] for r in v.found] == ["u2", "look"], v.found
    v.end_search()
    app.dialogs[0]["folder"] = 1; app.dialogs_changed()       # archived: not under All
    assert len(app.tab_rows(0)) == 24 and app.tab_badges()[0] == 18
    app.dialogs[0]["folder"] = 0; app.dialogs_changed()
    app.got_archived([{"key": "u1", "folder": 0}, {"key": "u2", "folder": 1}], 0)
    assert [r["key"] for r in app.archived] == ["u2"]
    app.archived = None; app.dialogs_changed()
    bad()

    app.msgs["h5"] = [
        msg(1, u"First with a link https://example.com and @name, long enough for two lines"),
        msg(2, u"Reply", reply_to=1, out=1, from_key="u7"),
        msg(3, u"Joined", service=1),
        msg(4, u"Caption", photo={"id": "p1", "w": 1280, "h": 720, "stripped": None, "badge": "0:12"}),
        msg(5, u"", media=u"Voice", audio={"id": "a1", "duration": 5, "voice": 1, "title": "", "size": 9}),
        msg(6, u"", media=u"Song", audio={"id": "a2", "duration": 65, "voice": 0, "title": "Song", "performer": "X"}),
        msg(7, u"", media=u"doc", file={"id": "f1", "name": "a.txt", "size": 2048, "mime": "text/plain"}),
        msg(8, u"", media=u"Poll", poll={"question": "Yes?", "total": 3, "closed": 0,
                                         "answers": [{"text": "Yes", "voters": 2, "chosen": 1}, {"text": "No", "voters": 1}]}),
        msg(9, u"\u2764", reactions=[{"emoji": "\xf0\x9f\x91\x8d", "count": 4, "chosen": 1}]),
        msg(10, u"Forwarded", fwd="Bob", edited=1)] + [msg(i, u"line %d" % i) for i in range(11, 60)]
    app.chat_key = "h5"; app.screen = "chat"
    app.pinned["h5/0"] = app.msgs["h5"][0]
    app.load_older = lambda: None
    c = app.view = app.chat_view = D.Chat(app, "h5")
    c.show()
    bad()
    assert c.at_bottom()
    # through the whole chat and back
    n = 0
    while c.scroll_by(-300):
        c.render(); n = n + 1
    assert n > 3 and not c.at_bottom()
    bad()
    c.go_to(3); c.draw()                     # a jump puts the message on the screen
    seen = [a[1] for x1, y1, x2, y2, a in c.hits if type(a) is tuple and a[0] == "msg"]
    assert 3 in seen, seen
    c.last = (100, 300)
    app.message_menu(app.msgs["h5"][3])
    assert c.pop is not None and c.pop.react is not None
    c.go_back(); assert c.pop is None and app.screen == "chat"
    c.stickers(); c.attach(); c.close_pop()
    c.to_newest(); bad()

    # new messages do not move the page while older ones are read
    c.scroll_by(-500); c.render(); was = c.up_px
    app.msgs["h5"].append(msg(60, u"new")); c.draw()
    assert c.up_px > was
    c.to_newest()

    # typing: the text shows in the bar, Send keeps the keyboard, putting it away keeps a draft
    app.compose()
    assert app.inline is not None and app.screen == "compose", app.screen
    app.editor.box["t"] = u"hello world " * 12
    app.poll_inline(app.inline, 1)
    assert c.kbd and c.text[:5] == u"hello" and c.foot(tgui.SafeDraw(c.buf), 360, 614)[1] == 306
    c.render(); bad()
    c.send()
    assert app.client.sent[-1][1][:5] == u"hello" and app.inline is not None and app.inline.get() == u""
    app.editor.add(u"later")
    app.poll_inline(app.inline, 1)
    kbd[0] = 0; app.poll_inline(app.inline, 1); app.net.run(); kbd[0] = 1
    assert app.inline is None and app.drafts["h5"] == u"later", app.drafts
    del app.drafts["h5"]
    bad()

    for view in (D.Profile(app, "h5"), D.Topics(app, "h5"), D.Photo(app, {"id": "x"}), D.Record(app, "h5")):
        app.view = view
        app.topic_rows = [{"key": "h5", "id": 1, "title": "General", "unread": 2, "preview": "x"}]
        view.show(); bad()
    app.show_settings(); app.view.scroll_by(200); app.view.render(); bad()
    app.close_settings()

# lines of the message box join up to the text again
g = tgui.SafeDraw(Image.new((8, 8)))
t = u"one two three four five\n\nsix sevensevensevensevenseven"
ln = D.wrap_at(g, t, "text", 80)
assert u"".join([t[a:b] for a, b in ln]) == t.replace(u"\n", u"") and len(ln) > 5
# the strips stay below their limit
c = D.Cache(); c.LIMIT = 100000
for i in range(50):
    c.put(i, Image.new((100, 100)))
assert c.size <= c.LIMIT and c.get(49) is not None and c.get(0) is None
print "touch screens OK"
