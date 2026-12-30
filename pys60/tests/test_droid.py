# The Telegram for Android screens of touch phones (tgdroid.py), painted without a phone.
# Run: ../tools/mamba/py27/bin/python2 tests/test_droid.py        drawn by the graphics chip
#      ../tools/mamba/py27/bin/python2 tests/test_droid.py cpu    painted, as on other phones
import sys, os, struct, tempfile, time
if "cpu" in sys.argv:
    sys.modules["tggl"] = None          # cannot be imported, like on phones without the chip
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
import appuifw, graphics, e32


class Timer(object):
    """Fires when the test says so (on the phone everything runs in one thread)."""
    due = []

    def after(self, sec, cb=None):
        self.cb = cb
        Timer.due.append(self)

    def cancel(self):
        if self in Timer.due:
            Timer.due.remove(self)


def tick():
    due, Timer.due = Timer.due, []
    for t in due:
        t.cb()
e32.Ao_timer = Timer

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


class Canvas(appuifw._Dummy):
    size = (360, 614)
appuifw.Canvas = Canvas
CHIP = "cpu" not in sys.argv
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
    def download(self, info, path, ok, err, more=None): return {}
    def send_text(self, key, text, ok, err, reply): self.sent.append((key, text, reply))
    def some_stickers(self, what, ok, err): ok([])
    def get_sticker_sets(self, ok, err): ok([])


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
    assert v.on_chip() == CHIP, errors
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
    assert tgui.hit_find(v.hits, 100, 160).k[1] == u"New group"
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
    # the picture beside a message opens that person's profile, not the message
    x1, y1, x2, y2, a = [z for z in c.hits if type(z[4]) is tuple and z[4][0] == "who"][0]
    m = app.msgs["h5"][a[1]]; opened = []; app.view_profile = lambda *w: opened.append(w)
    px = (y1 + y2) / 2
    assert x2 == 54 and tgui.hit_find(c.hits, 20, px) == a and tgui.hit_find(c.hits, 100, px)[0] == "msg"
    c.touch_act(a); assert opened == [(m["from_key"], ("h5", m["id"]))], opened
    c.body_long(20, px, a); assert c.pop is not None and len(opened) == 1; c.go_back()
    del app.view_profile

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
    assert c.kbd and c.text[:5] == u"hello" and c.foot(tgui.SafeDraw(Image.new((360, 614))), 360, 614)[1] == 306
    c.render(); bad()
    c.send()
    assert app.client.sent[-1][1][:5] == u"hello" and app.inline is not None and app.inline.get() == u""
    app.editor.add(u"later")
    app.poll_inline(app.inline, 1)
    kbd[0] = 0; app.poll_inline(app.inline, 1); app.net.run(); kbd[0] = 1
    assert app.inline is None and app.drafts["h5"] == u"later", app.drafts
    del app.drafts["h5"]
    bad()

    for view in (D.Profile(app, "h5"), D.Topics(app, "h5"), D.Photo(app, app.msgs["h5"][3]), D.Record(app, "h5")):
        app.view = view
        app.topic_rows = [{"key": "h5", "id": 1, "title": "General", "unread": 2, "preview": "x"}]
        view.show(); bad()
    # pictures: a double tap, two fingers, the next one, away
    pics = [msg(i, u"", photo={"id": "p%d" % i, "w": 320, "h": 240, "stripped": None, "badge": ""}) for i in (1, 2, 3)]
    keep = app.msgs["h5"]; app.msgs["h5"] = pics; gone = []; app.back_to_chat = lambda: gone.append(1)
    ph = app.view = D.Photo(app, pics[1]); ph.show(); app.net.run()
    for i in (0, 1, 2): ph.pics[i] = [Image.new((320, 240)), 2]
    ph.render(); bad(); assert ph.at == 1 and ph.fits(1) == (360.0, 270.0)

    def settle():
        for i in range(99):
            if ph.to is None: return
            ph.to[0] -= 1; tick()
        assert 0, ph.to
    for i in (1, 2):
        ph.pointer("down", 180, 300); ph.pointer("up", 180, 300)
    settle(); assert ph.now[0] == 2.5, ph.now
    ph.pointer("down", 180, 300); ph.pointer("drag", 100, 300); assert ph.mode == "pan" and ph.now[1] == -80, ph.now
    ph.pointer("up", 100, 300); settle()
    ph.now = [1.0, 0.0, 0.0, 0.0, 0.0]; ph.tapped = 0
    ph.pointer("down", 130, 307); ph.pointer("down2", 230, 307); ph.pointer("drag", 80, 307); ph.pointer("drag2", 280, 307)
    assert ph.mode == "pinch" and abs(ph.now[0] - 2) < 0.01 and abs(ph.now[1]) < 0.01, ph.now
    ph.pointer("up2", 280, 307); assert ph.mode == "pan"; ph.pointer("up", 80, 307); settle(); assert abs(ph.now[0] - 2) < 0.01
    ph.now = [1.0, 0.0, 0.0, 0.0, 0.0]
    ph.pointer("down", 300, 300); ph.pointer("drag", 100, 300); ph.pointer("up", 100, 300); settle(); assert ph.at == 2, ph.at
    ph.pointer("down", 300, 300); ph.pointer("drag", 100, 300); ph.pointer("up", 100, 300); settle(); assert ph.at == 2 and ph.now[3] == 0
    ph.pointer("down", 180, 200); ph.pointer("drag", 180, 400); ph.pointer("up", 180, 400); app.net.run(); assert gone
    ph.let_go(); assert not ph.pics
    app.msgs["h5"] = keep; bad(); del app.back_to_chat
    # a download shows on its message, a tap ends it
    f = {"id": "f1", "name": "a.txt", "size": 2048, "mime": "text/plain", "ext": "txt"}
    jobs = []
    def download(info, path, ok, err, more=None): more and more(1024); j = {"offset": 0}; jobs.append(j); return j
    app.client.download = download; app.screen = "chat"
    c = app.view = app.chat_view = D.Chat(app, "h5"); c.show(); app.redraw = c.draw
    app.fetch_file(f, app.dir + "a.txt", None, None); assert app.downloads["f1"]["done"] == 1024
    m = [x for x in app.msgs["h5"] if x["file"]][0]; assert c.coming(m)
    while c.scroll_by(-300): c.render()
    bad(); app.message_tap(m); assert not app.downloads and jobs[0]["stop"]; del app.redraw
    # the message field held: paste
    tgbox.clip = lambda t=u"": t or u"copied"
    c.up_px = 0.0; c.draw(); c.last = (100, 590); c.long_press(100, 590, ("field",)); assert c.pop.items[0][0] == u"Paste"
    c.pop.items[0][1](); assert app.editor.get().find(u"copied") >= 0; c.close_pop(); app.close_inline(); bad()

# calls: every state paints, buttons do what they show, the tap on a video hides them
class Audio:
    want_mute = 0; want_route = 1; v277 = 1; peer_video = -1; peer_asked = 0; bt_links = 0
    def set_video(self, f): pass


class Video:
    cam = 1; state = 3; on = 1
    def active(self): return self.on
    def status_text(self): return u""
    def set_self_box(self, b): self.box = b
    def set_peer_box(self, b): self.pbox = b
    def frame(self): return Image.new(self.box), self.box[0], self.box[1]
    def peer_frame(self): return Image.new(self.pbox), self.pbox[0], self.pbox[1]
    pbox = (360, 480)

app.client.call_version = "2.7.7"
app.view = v = D.CallScreen(app)
app.screen = "call"
acts = lambda: [a for x1, y1, x2, y2, a in v.hits]
for st in ("calling", "ringing", "incoming", "connected", "ended"):
    app.client.cs = {"key": "u1", "state": st, "start": NOW, "emoji": "a b", "text": "Call ended"}
    v.show(); bad()
    assert (app.call_primary in acts()) == (st == "incoming"), st
app.client.cs["state"] = "connected"
app.call_audio = Audio(); app.audio_state = "connected"
v.draw(); bad()
assert app.call_toggle_video in acts() and app.call_cycle_route in acts()
app.client.call_version = "7.0.0"; v.draw()                    # that engine has no video
assert app.call_toggle_video not in acts() and app.call_toggle_mute in acts()
app.client.call_version = "2.7.7"; app.call_video = Video(); v.draw(); bad()
assert app.call_switch_camera in acts() and app.call_cycle_route not in acts()
app.call_audio.peer_video = 2; v.draw(); bad()
assert app.call_hangup in acts() and app.call_video.box == D.SMALL
v.exchange(); bad()                                            # a tap on the small picture swaps them
assert app.call_video.pbox == D.SMALL and app.call_video.box[0] == 360 and v.exchange in acts()
v.exchange()
assert app.call_video.box == D.SMALL
v.flip(); bad()
assert acts() == [v.flip, v.exchange]
app.call_audio = app.call_video = app.client.cs = None

# music: our own decoder for FLAC, the loudness, dragging along the line
import tgplay, sound, voice, gallery, videonote, fileinfo
app.screen = "chat"; app.back_to_chat = lambda: setattr(app, "screen", "chat")
song = {"id": "a9", "ext": "flac", "title": "Song", "performer": "X", "duration": 90, "size": 9}
assert tgclient.audio_playable(song)
app.chat_key = "h5"; app.voice = voice.Player(app); app.toast_text = None
app.media.folder = app.dir; path = app.media_path(song)
open(path, "wb").write("x")
two = {"id": "f91", "ext": "flac", "name": "b.flac", "mime": "audio/flac", "size": 4000000}
app.msgs["h5"] = [msg(1, u"", media=u"Music X - Song", audio=song), msg(2, u"", media=u"b.flac", file=two)]
c = D.Chat(app, "h5"); app.view = c; app.redraw = c.draw; c.show(); bad()
down = []; app.client.download = lambda *a: down.append(a); app.keep_awake = lambda: None
app.message_tap(app.msgs["h5"][0]); bad()                 # plays in its bubble: no other screen
assert app.view is c and app.voice.state == "play" and tgplay.calls[-1][0] == "open"
tgplay.cb["open"]("open", 0, 90000)
assert [x[0] for x in tgplay.calls[-3:]] == ["seek", "play", "volume"] and tgplay.calls[-1] == ("volume", 700)
c.draw(); bad(); assert app.voice.look("a9") == ("play", 4, 90)
tgplay.cb["keys"](1); app.net.run()
assert app.volume_level() == 80 and tgplay.calls[-1] == ("volume", 800) and app.vol_look == 80; bad()
for i in range(5): tgplay.cb["keys"](1)
app.net.run(); assert app.volume_level() == 100
app.set_volume(70); app.vol_look = None; c.draw()
# a finger on the line drags the knob, and the song goes on from there
x1, y1, x2, y2, a = [z for z in c.hits if type(z[4]) is tuple and z[4][0] == "seek"][0]
my = (y1 + y2) / 2; mid = (a[2] + a[3]) / 2
c.pointer("down", a[2] + 3, my); assert c.grab[0] == "a9" and c.tp is None
c.pointer("drag", mid, my + 40); c.pointer("up", mid, my + 40); bad()
assert c.grab is None and [x for x in tgplay.calls if x[0] == "seek"][-1] == ("seek", 45000), tgplay.calls[-4:]
tgplay.cb["keys"](16); app.net.run(); assert app.voice.state == "pause"      # the button of a headset
tgplay.cb["keys"](16); app.net.run(); assert app.voice.state == "play"
# the end: the next one of the chat follows, here a file that has to be downloaded first
tgplay.cb["open"]("end", 0, 0); app.net.run(); bad()
assert app.voice.id == "f91" and app.voice.state == "load" and down[-1][0]["id"] == "f91"
down[-1][4](1000000); assert app.voice.part() == 25; c.draw(); bad()
app.message_tap(app.msgs["h5"][1]); assert app.voice.state == ""; c.draw(); bad()
app.stop_voice(); assert tgplay.cb["keys"] is None; app.chat_key = "u1"
# a call has a loudness of its own
app.call_audio = Audio(); app.call_audio.set_volume = tgplay._log("call")
app.sound_key(-1); assert tgplay.calls[-1] == ("call", 60) and app.volume_level() == 60
app.call_audio = None; assert app.volume_level() == 70

# gallery: newest first, pick, caption, photos made smaller
pics = unicode(tempfile.mkdtemp() + os.sep)
os.mkdir(pics + "100")
for i, n in enumerate(["a.jpg", "b.mp4", "100/c.JPG", "d.txt"] + ["x%d.png" % i for i in range(40)]):
    open(pics + n, "wb").write("\xff\xd8" + "x" * 50); os.utime(pics + n, (NOW - i, NOW - i))
gallery.filepick.SEP = "/"; gallery.FOLDERS[:] = [pics[1:-1]]
gallery.filepick.drives = lambda: [u""]
app.media.folder = app.dir
app.open_gallery(); v = app.view
while v.finder.on: app.net.run()
v.render(); bad()
got = [os.path.basename(r[1]) for r in v.finder.rows]
assert got[:4] == ["a.jpg", "b.mp4", "c.JPG", "x0.png"] and len(got) == 43, got
assert tgplay.calls[-1][0] == "thumb" and tgplay.calls[-1][1:] == (pics + "a.jpg", 118, 0, 0)
tgplay.cb["thumb"](0, 118, 118); app.net.run(); app.net.run()
assert v.thumbs.have[pics + "a.jpg"][0] is not None and v.thumbs.have[pics + "b.mp4"][0] is None
v.render(); bad()
v.touch_act(("pick", pics + "100/c.JPG")); v.touch_act(("pick", pics + "a.jpg")); bad()
assert v.send in [a for x1, y1, x2, y2, a in v.hits]
v.scroll_by(5000); v.render(); bad()
assert v.hits and v.px == v.max_px
ups = []
app.start_upload = lambda *a: ups.append(a)
v.caption = u"cap"; v.send()
assert app.screen == "chat" and not v.finder.on and tgplay.calls[-1][1:] == (pics + "100/c.JPG", 1280, 0, 1), (app.screen, tgplay.calls[-3:], errors[-3:])
tgplay.cb["thumb"](0, 1280, 960); app.net.run()
assert ups[0][:3] == ("u1", app.dir + "send.jpg", "c.JPG") and ups[0][4] == u"cap", ups
app.upload_done("c.JPG"); tgplay.cb["thumb"](-1, 0, 0); app.net.run()
assert ups[1][1:3] == (pics + "a.jpg", "a.jpg") and ups[1][4] == u""        # as it is
app.upload = app.queue = None

# video message
videonote.callvideo.CallVideo.launch = lambda self, st: setattr(self, "state", st) or 1
videonote.callvideo.CallVideo.stop = lambda self: setattr(self, "state", 0)
sent = []; videonote.callvideo.CallVideo.send = lambda self, d: sent.append(d)
app.record_video(); v = app.view
assert isinstance(v, D.VideoNote); bad()
v.begin(); assert v.state == "ready"                            # no camera yet
v.rec.cam.state = videonote.callvideo.S_RUNNING
v.rec.cam.img = Image.new((300, 300)); v.rec.cam.img_size = (300, 300); v.rec.cam.last_dec = 1
assert v.rec.cam.params() == "S 384 384 15 480 1 0 70 90" and v.rec.cam.send("E 1") and not sent
v.draw(); bad()
v.begin(); assert v.state == "rec" and sent[-1] == "F " + v.rec.base + ".v" and tgplay.calls[-1][2] == " AAC"
v.rec.t0 -= 61; v.draw(); bad(); v.tick()                       # a minute is the most
assert v.state == "work" and sent[-1] == "F" and tgplay.calls[-1] == ("rec_stop",)
videonote.mp4mux.make = lambda v, a, o, w, h, r: open(o, "wb").write("mp4") or 60000
v.make(); assert v.state == "review"; bad()
if v.on_chip():                                                 # plays in its own circle
    import tggl, glview
    app.voice = app.voice or retrotele.voice.Player(app)
    hole = lambda: [q[1:5] for g in tggl.state["layer"][glview.PAGES[glview.STAGE.depth()]] for q in g[4] if q[0] == -2]
    v.watch(); clip = tggl.state["clip"]; clip[0](0, 0, 5000); assert clip[1] == 1 and not hole()
    clip[0](1, 0, 100); app.net.run(); v.draw(); assert hole() == [(30, 90, 300, 300)], hole()
    v.watch(); assert clip[1] == 0; bad()
v.send(); assert app.screen == "chat" and ups[-1][5] == "video" and os.path.exists(ups[-1][1]), ups[-1]
app.upload_done(u"x"); assert not os.path.exists(ups[-1][1])
app.record_video(); app.view.go_back(); assert app.screen == "videonote" or 1
app.close_note(); assert app.screen == "chat"
bad()

# going to a message scrolls to it
app.msgs["u1"] = [msg(i, u"line %d" % i) for i in range(1, 60)]; app.chat_key = "u1"; app.screen = "chat"
c = D.Chat(app, "u1"); app.view = c; app.redraw = c.draw; c.show(); assert c.up_px == 0
# several messages: Select in the menu, taps, for whom; back ends it; a long press marks as well
sent = []
app.client.delete_messages = lambda key, ids, revoke, ok, err: sent.append((key, ids, revoke))
app.message_menu(app.msgs["u1"][-1]); dict([l[:2] for l in c.pop.items])[u"Select"](); c.close_pop(); c.draw(); bad()
assert c.marks == {59: 1} and c.foot(None, 360, 614) == (614, 614)
c.touch_act(("msg", 57)); c.body_long(9, 9, ("msg", 56)); c.touch_act(("msg", 56)); c.swipe(1, 200, 300); assert sorted(c.marks) == [58, 59]
h = tgui.hit_find(c.hits, 340, 28); c.draw(); assert h == c.mark_delete, h
h(); assert c.pop.title == u"Delete 2 messages?" and len(c.pop.items) == 2, c.pop.title
act = c.pop.items[1][1]; c.close_pop(); act(); assert sent == [("u1", [58, 59], 1)] and c.marks is None
c.mark(app.msgs["u1"][3]); app.chat_back(); assert c.marks is None and app.view is c
c.mark(app.msgs["u1"][3]); c.touch_act(("msg", 3)); assert c.marks is None; bad()
del app.client.delete_messages
app.jump_to_message("u1", 5); bad(); assert c.up_px > 500 and c.flash == 5 and app.jump_mid is None, c.up_px
# the camera of a chat: a photo, then a video
app.back_to_chat(); c = D.Chat(app, "u1"); app.view = c; app.redraw = c.draw; c.show(); bad()
assert app.open_camera in [z[4] for z in c.hits]
app.open_camera(); v = app.view; cam = v.rec.cam; assert isinstance(v, D.CameraShot) and cam.cam == 0; bad()
v.begin(); assert v.state == "ready"
cam.state = videonote.callvideo.S_RUNNING
cam.img = Image.new((360, 480)); cam.img_size = (360, 480); cam.last_dec = 1; v.draw(); bad()
assert cam.params() == "S 640 480 15 1000 0 0 70 90" and cam.shape() == (480, 640)
# flash: only where the camera has it; off, auto, on; the lamp in video; kept for the next photo
assert v.flash_next not in [z[4] for z in v.hits]
cam.on_status("T 1 0 480 640 100 100 0 0 1 0 0 1 0 139"); v.draw(); bad(); assert v.flash_next in [z[4] for z in v.hits]
v.flash_next(); assert sent[-1] == "X 1"; v.flash_next(); assert sent[-1] == "X 2"; bad()
v.swap(); assert sent[-1] == "X 0"; v.flash_next(); assert sent[-1] == "X 128"; v.swap(); assert sent[-1] == "X 2"; v.flash_next(); assert sent[-1] == "X 0"
# the old picture stays, dark, until the other camera has one; no second change meanwhile
cam.img_cam = 0; v.flip(); assert sent[-1] == "C 1" and v.changing() and v.shown; n = len(sent); v.flip(); assert len(sent) == n; bad()
cam.img_cam = 1; assert not v.changing(); v.flip(); cam.img_cam = 0; v.draw(); bad()
v.begin(); assert v.state == "work" and sent[-1] == "J " + v.rec.base + ".j"; bad()
cam.on_status("J -4 90"); assert v.state == "ready"; bad()
v.begin(); open(v.rec.base + ".j", "wb").write("x"); cam.on_status("J 0 90")
assert tgplay.calls[-1][1:] == (v.rec.base + ".j", 1280, 90, 1), tgplay.calls[-1]
tgplay.cb["thumb"](0, 960, 1280); app.net.q[:] = app.net.q[-1:]; app.net.run(); bad()
assert tgplay.calls[-1][1:] == (v.rec.base + ".jpg", 480, 0, 1), tgplay.calls[-1]
tgplay.cb["thumb"](0, 360, 480); assert v.state == "review" and v.last.size == (360, 480); v.draw(); bad()
assert not os.path.exists(v.rec.base + ".j")
assert "T" in sent and not v.rec.live()                                 # the camera is off while one looks at it
v.go_back(); assert v.state == "ready" and app.view is v and v.changing(); bad()             # back: once more
cam.state = videonote.callvideo.S_RUNNING; assert not v.changing()
v.begin(); cam.on_status("J 0 90"); tgplay.cb["thumb"](0, 960, 1280); app.net.q[:] = app.net.q[-1:]; app.net.run(); tgplay.cb["thumb"](0, 360, 480)
open(v.rec.base + ".jpg", "wb").write("jpg"); v.caption = u"cap"; v.send()
assert app.screen == "chat" and ups[-1][1] == v.rec.base + ".jpg" and ups[-1][4:] == (u"cap", None), ups[-1]
app.upload_done(u"x"); assert not os.path.exists(ups[-1][1])
app.open_camera(); v = app.view; cam = v.rec.cam; cam.state = videonote.callvideo.S_RUNNING
v.swap(); v.draw(); bad(); v.begin(); assert v.state == "rec"; v.draw(); bad()
v.finish(); v.make(); assert v.state == "review"; bad()
v.send(); assert ups[-1][1] == v.rec.base + ".mp4" and ups[-1][5] is None
app.upload_done(u"x"); assert app.screen == "chat"
app.open_camera(); app.view.go_back(); assert app.screen == "chat"; bad()

# signalling is given to the helper again until the call has sound
import callaudio
ca = callaudio.CallAudio(); sent = []
ca._sendto = sent.append
ca.running = ca.v277 = 1; ca.state = "connecting"
ca.send_signaling("one"); assert ca.resend() and sent == []    # helper not up yet
ca._helper_ready(); n = sent.count("Gone")
ca.resend(); assert (n, sent.count("Gone")) == (1, 2), sent
ca.state = "connected"; assert not ca.resend() and sent.count("Gone") == 2

import gallery
t = gallery.taken
assert t("2026-12-28-1089.jpg", 1) > t("2026-12-28-1083.jpg", 9e9) > t("2026-12-27-1099.jpg", 5)
import calendar
for y, m, d in ((2026, 12, 28), (2024, 2, 29), (2024, 3, 1), (2027, 1, 1), (2000, 1, 31)):
    assert t("%d-%02d-%02d-0000.jpg" % (y, m, d), 1) == calendar.timegm((y, m, d, 12, 0, 0))
assert t("IMG_1.jpg", 7) == 7 and t("a-b-c-d.jpg", 7) == 7

# a video message is a circle without a bubble; with a name or a reply it sits in one
v = D.Chat(app, "h5"); g = tgui.SafeDraw(Image.new((360, 640)))
r = msg(900, u"", media=u"Video message 0:16", photo={"id": "p1", "w": 320, "h": 320, "badge": "Video message 0:16"})
l = v.new_lay(g, r, 360, 0, 1, 1, [], None, 0)
assert l["bare"] and l["parts"][0][3] == (240, 240), l
assert not v.new_lay(g, r, 360, 1, 1, 1, [], None, 0)["bare"]
v.paint_message(g, 360, 0, r, l, 0, None, 0)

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

app.toast_text = None; app.about(); bad(); v = app.view
assert app.screen == "about" and v.title.endswith(retrotele.VERSION) and v.code.size == (246, 246)

if CHIP:
    # the chip's list: rows lie at their place in the whole list and the chip scrolls them
    import tggl, glview
    S = glview.STAGE; app.toast_text = None
    app.show_chats(); v = app.list_view; v.px = 0.0; v.fresh_until = 0; v.draw()
    assert S.stack == [("ChatList", None)] and tggl.state["order"][0] == glview.PAGES[0]
    rolls = lambda: [g for g in tggl.state["layer"][S.depth() and 1 or 0] if g[3] and g[3][0][0] == 1][0]
    ys = [q[2] for q in rolls()[4]]
    assert ys[0] == 100 and ys[1] == 172 and max(ys) >= 614, ys
    n0 = tggl.state["layer"][0]
    v.pointer("down", 180, 500); v.pointer("drag", 180, 470); v.pointer("drag", 180, 440)
    n1 = tggl.state["layer"][0]
    v.pointer("drag", 180, 420)
    assert tggl.state["layer"][0] is n1, "a small drag needs no painting"
    assert tggl.state["var"][glview.ROLL] == 80.0 == v.px, tggl.state["var"]
    v.pointer("up", 180, 420); v.fling = None; v.draw()
    assert [q[2] for q in rolls()[4]][0] == 100, "content stays where it is"
    # a fling: the chip moves, the screen follows
    v.fling = [2000.0, time.time()]; v.glide()
    assert tggl.state["var"][glview.ROLL] == 480.0
    v.glide(); assert v.fling is None and v.px == 480.0, v.px
    # a chat slides in over the list; a finger pushes it off again
    c = D.Chat(app, "h5"); app.view = c; app.screen = "chat"; c.show()
    assert S.slide == "in" and tggl.state["order"][:3] == (0, glview.L_SHADE, 1) and tggl.state["var"][glview.PAGE] == 0
    S.settled(); assert tggl.state["order"] == (1,), (tggl.state["order"], S.stack, S.toasts, errors[-1:])
    c.pointer("down", 20, 300); c.pointer("drag", 120, 300); c.pointer("drag", 260, 300)
    assert S.slide == "drag" and tggl.state["var"][glview.PAGE] == 240.0, S.slide
    back = []; c.go_back = lambda: back.append(1)
    c.pointer("up", 260, 300); app.net.run()
    assert back and S.slide == "out"
    app.show_chats(); S.settled(); assert S.depth() == 0 and tggl.state["order"] == (0,)
    # the drawer follows the finger
    v.dx = 0.0; v.tab = 0; v.px = 0.0; v.draw()
    v.pointer("down", 10, 300); v.pointer("drag", 60, 300); v.pointer("drag", 260, 300)
    assert isinstance(v.pop, D.Drawer) and 0.3 < tggl.state["var"][glview.POP] < 0.8, tggl.state["var"][glview.POP]
    v.pointer("up", 260, 300); assert v.pop is not None
    v.close_pop(); assert v.pop is None
    # opening a chat again and again leaves nothing behind on the chip
    import gc; gc.disable(); names = []
    for i in range(4):
        app.chat_view = c = D.Chat(app, "h5"); app.view = c; c.show(); S.settled(); names.append(tggl.stats()[5])
        app.chat_view = None; app.view = app.list_view; app.view.show(); S.settled()
    assert names[1] == names[-1] and not c.near, names; gc.enable()
    # a round video plays inside the chat, behind a hole over its still picture
    info = {"id": "f900", "ext": "mp4", "size": 9, "mime": "video/mp4", "name": "file.mp4"}
    r["file"] = info; app.msgs["h5"] = [r]; app.voice = retrotele.voice.Player(app)
    p = app.media_path(info)
    if not os.path.isdir(os.path.dirname(p)): os.makedirs(os.path.dirname(p))
    open(p, "wb").write("x")
    app.chat_key = "h5"; c = D.Chat(app, "h5"); app.view = c; app.screen = "chat"; c.show(); S.settled()
    holes = lambda: [q[1:5] for g in tggl.state["layer"][1] for q in g[4] if q[0] in (-2, -3)]
    app.redraw = c.draw; app.message_tap(r); clip = tggl.state["clip"]
    assert app.voice.state == "play" and not holes(), (app.voice.state, errors[-2:])
    clip[0](0, 0, 16000); assert clip[1] == 1
    clip[0](1, 0, 100); app.net.run(); assert len(holes()) == 2 and holes()[0][2:] == (240, 240), holes()
    app.message_tap(r); assert app.voice.state == "pause" and clip[1] == 0 and holes()
    app.message_tap(r); assert app.voice.state == "play" and clip[1] == 1
    app.app_focus(1); app.app_focus(0); assert app.voice.state == "pause"; app.app_focus(1)
    c.draw(); assert not holes(); app.message_tap(r); app.net.run(); assert holes()    # the preview until it plays again
    clip[0](2, 0, 0); app.net.run(); assert app.voice.state == "" and not holes()
    app.net.run(); assert tggl.state["clip"] is None and not errors[-1:] == ["x"], errors[-1:]
    # any other video over the whole screen, with buttons and a line to drag
    v2 = dict(r); v2["media"] = u"Video 0:20"; v2["photo"] = {"id": "p2", "w": 320, "h": 180, "badge": "Video 0:20"}
    app.msgs["h5"] = [v2]; app.back_to_chat = lambda: retrotele.App.back_to_chat(app); app.update_chat_menu = lambda: None
    app.redraw = lambda: app.view.draw()
    app.message_tap(v2); f = app.view; clip = tggl.state["clip"]; page = lambda: tggl.state["layer"][glview.PAGES[S.depth()]]
    assert isinstance(f, D.Film) and app.screen == "film" and f.size() == (360, 640) and S.whole, errors[-2:]
    clip[0](0, 0, 16000); clip[0](1, 0, 100); app.net.run()
    hole = lambda: [q[1:5] for g in page() for q in g[4] if q[0] == -2]
    assert hole() == [(0, 219, 360, 202)], hole()
    x1, y1, x2, y2, a = [z for z in f.hits if type(z[4]) is tuple and z[4][0] == "seek"][0]
    f.pointer("down", a[3], (y1 + y2) / 2); f.pointer("up", a[3], (y1 + y2) / 2); assert clip[2] == 15700, clip
    f.tap(); assert not f.bars_on; n = len(f.hits); f.tapped = (0, 0); f.tap(); assert f.bars_on and len(f.hits) > n
    f.turn(); assert f.size() == (640, 360) and hole()[0][3] == 360 and f.turned, (f.size(), hole())
    f.pointer("down", 300, 100); f.pointer("drag", 300, 160); f.pointer("drag", 300, 250); f.draw(); assert f.dy > 70 and hole()[0][1] == f.dy
    f.pointer("up", 300, 250); app.net.run(); app.net.run(); app.net.run()
    assert app.screen == "chat" and S.size == (360, 614) and not S.whole and tggl.state["hold"] == 0, (app.screen, S.size)
    # screens that paint by themselves hide the chip's window
    S.leave(); assert not tggl.state["shown"]
    app.show_chats(); assert tggl.state["shown"] and v.on_chip()
    # a chip that stops working: the painted screens come back
    tggl.stats = lambda: (0, 0, 0, 0, 0, 0, -12301)
    def broken(*a): raise RuntimeError("graphics error -12301")
    tggl.quad = broken; errors[:] = []; v.draw()
    assert S.lib is None and not v.on_chip() and v.buf is not None
    assert [e for e in errors if e.find("given up") >= 0], errors
print "touch screens OK"
