# Stickers as pictures (stickers.py): fetching, tgstick.exe, chat, panel, packs, settings.
# Run: ../tools/mamba/py27/bin/python2 tests/test_stickers.py
import sys, os, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "test_droid.py")).read()
exec(src[:src.index("for dark in (1, 0):")])           # the phone without a phone
import tggl, stickers, tgpages, tgsets, fileinfo
glview = D.glview
TS = {"_": "inputStickerSetID", "id": 70, "access_hash": 1}


def doc(i, mime="application/x-tgsticker", thumb=1, w=512, h=512):
    d = {"_": "document", "id": i, "access_hash": 5, "file_reference": "r", "mime_type": mime, "dc_id": 4,
         "attributes": [{"_": "documentAttributeImageSize", "w": w, "h": h},
                        {"_": "documentAttributeSticker", "alt": "\xf0\x9f\x98\x81", "stickerset": TS}]}
    if thumb:
        d["thumbs"] = [{"_": "photoPathSize", "type": "j", "bytes": "x"},
                       {"_": "photoSize", "type": "m", "w": 128, "h": 128, "size": 9}]
    return d

# ---------------------------------------------------------------- the client
calls, answers = [], {}
class Net2(tgclient.Client):
    def __init__(self): pass
    def call(self, f, ok, err=None, *a, **k):
        calls.append(f); ok(answers.get(f["_"], True))
    def input_peer(self, k): return k
    def reply_obj(self, k, r): return r or None
    def handle_updates(self, r): pass
real = Net2()
st = tgclient.sticker_info(doc(1))
assert st["emoji"] and st["set"] is TS and st["thumb"]["loc"]["thumb_size"] == "m" and not st["still"]
assert st["loc"]["thumb_size"] == "" and tgclient.sticker_info({"_": "documentEmpty", "id": 1}) is None
v = doc(3, "video/webm"); v["attributes"].insert(0, {"_": "documentAttributeVideo", "duration": 1, "w": 512, "h": 512})
assert tgclient.doc_label(v)[:7] == "Sticker", tgclient.doc_label(v)
webp = tgclient.sticker_info(doc(2, "image/webp", 0, 512, 256)); assert webp["still"] and webp["thumb"] is None
S1 = {"_": "stickerSet", "id": 70, "access_hash": 1, "title": "Cats", "short_name": "cats", "count": 2, "installed_date": 1}
S2 = dict(S1, id=71, title="Dogs", installed_date=None)
got = []
answers["messages.getFeaturedStickers"] = {"_": "x", "sets": [{"_": "stickerSetCovered", "set": S2, "cover": doc(9)},
    {"_": "stickerSetMultiCovered", "set": dict(S1, emojis=1), "covers": []}, {"_": "stickerSetNoCovered", "set": S1}]}
real.other_packs("trending", got.append, got.append)
assert [(p["id"], p["on"]) for p in got[0]] == [(71, 0), (70, 1)] and got[0][0]["cover"]["id"] == "9", got
answers["messages.searchStickerSets"] = answers["messages.getArchivedStickers"] = answers["messages.getFeaturedStickers"]
answers["messages.getRecentStickers"] = {"_": "messages.recentStickers", "stickers": [doc(1), {"_": "documentEmpty", "id": 3}]}
real.some_stickers("Recent", got.append, got.append); assert [s["id"] for s in got[1]] == ["1"]
real.archive_pack(got[0][0], got.append, got.append); assert calls[-1]["archive"] and calls[-1]["stickersets"][0]["id"] == 71
# every request fits the schema
import tl
sch = tl.Schema(os.path.join(HERE, "..", "schema.txt"))
real.install_pack(got[0][0], 1, got.append, got.append); real.install_pack(got[0][0], 0, got.append, got.append)
real.fave_sticker(st, 1, got.append, got.append); real.order_packs([71, 70], got.append, got.append)
real.forget_recent(got.append, got.append); real.other_packs("find", got.append, got.append, "cat")
real.other_packs("archived", got.append, got.append)
for f in calls:
    tl.Writer(sch).obj(f)
f = [f for f in calls if f["_"] == "messages.faveSticker"][0]; assert f["unfave"] == False

# ---------------------------------------------------------------- the app
downs = []; exe = []; crash = [None]
PACK = {"id": 70, "hash": 1, "title": "Cats", "count": 7, "name": "cats", "cover": None, "on": 1, "archived": 0}
DOGS = {"id": 71, "hash": 2, "title": "Dogs", "count": 1, "name": "dogs", "cover": None, "on": 0, "archived": 0}
CATS = [tgclient.sticker_info(doc(i)) for i in range(20, 60)]


class C2(Client):
    faved = []
    def download(self, info, path, ok, err, more=None):
        downs.append(info); open(path, "wb").write("raw"); ok(path); return {}
    def some_stickers(self, what, ok, err): ok(what == "Recent" and [st] or [])
    def get_sticker_sets(self, ok, err): ok([PACK])
    def get_sticker_set(self, where, ok, err, whole=None):
        if whole: whole(dict(PACK))
        ok(CATS)
    def fave_sticker(self, s, on, ok, err): self.faved.append((s["id"], on)); ok(1)
    def install_pack(self, p, on, ok, err): self.sent.append(("pack", p["id"], on)); ok(1)
    def order_packs(self, ids, ok, err): self.sent.append(("order", ids)); ok(1)
    def archive_pack(self, p, ok, err): self.sent.append(("archive", p["id"])); ok(1)
    def forget_recent(self, ok, err): ok(1)
    def other_packs(self, what, ok, err, q=""): self.sent.append((what, q)); ok([DOGS])
    def send_sticker(self, key, s, reply, ok, err): self.sent.append((key, s["id"], reply)); ok(1)
app.client = C2(); app.client.coming = []; app.client.came = 0


def program(name, folder):
    """tgstick.exe"""
    assert name == u"tgstick.exe" and type(folder) is unicode
    exe.append(1)
    for n in sorted(os.listdir(folder)):
        if n.endswith(".job"):
            raw, out, size, still = open(folder + n).read().split("\n")[:4]
            os.remove(folder + n)
            assert os.path.exists(raw)
            if crash[0] and n.startswith(crash[0]):
                open(out + ".bad", "w").write("-99\n")
                return
            open(out, "w").write("%s %s %d" % (size, size, still == "0" and 30 or 1))
e32.start_exe = program


real_time = time.time; skew = [0]
time.time = lambda: real_time() + skew[0]


def turn(n=8):
    for i in range(n):
        skew[0] += 1.0
        tick(); glview.STAGE.fading = 0          # no page or menu moves any more
        app.net.run()

app.set_screen = lambda m: None; app.update_chat_menu = lambda: None; app.jump_latest = lambda: None
app.load_older = lambda: None
stickers.Shop.look_ = stickers.Shop.look
app.show_chats()
shop = app.shop(); assert shop is not None and shop is app.shop()
shop.dir = tempfile.mkdtemp() + os.sep
open(shop.dir + "77b.stk.bad", "w").write("-9"); open(shop.dir + "5b.raw", "w").close(); open(shop.dir + "p70s.stk", "w").write("96 96 1")

app.msgs["h5"] = [msg(1, u"hi"), msg(2, u"", media=u"Sticker", sticker=st["emoji"], st=st),
                  msg(3, u"", media=u"Sticker", sticker=st["emoji"], st=webp, reply_to=1),
                  msg(4, u"", media=u"Sticker", sticker=st["emoji"], st=dict(st, id="77"), out=1, from_key="u7")]
app.chat_key = "h5"; app.screen = "chat"
c = app.view = app.chat_view = D.Chat(app, "h5"); c.show(); bad()
page = lambda: [q for g in tggl.state["layer"][glview.PAGES[glview.STAGE.depth()]] for q in g[4]]
pop = lambda: [q for g in tggl.state["layer"][glview.L_POP] for q in g[4]]
big = lambda qs, s=176: [q for q in qs if q[3] == s and q[0] in tggl.names and tggl.names[q[0]][1] in (176, 96)]
assert not big(page())                                    # the emoji stands there first
assert not os.path.exists(shop.dir + "5b.raw")
app.client.coming.append({"offset": 0}); had = len(downs); turn(5); assert len(downs) == had and shop.want     # a photo is still coming: stickers wait
turn(8); assert len(downs) > had                          # it hangs: they go on
app.client.coming[:] = []
turn(); c.render(); bad()
assert len(big(page())) == 3, (big(page()), errors, shop.bad, shop.jobs)      # 77: its big one is bad, the small one shows
assert sorted([tggl.names[q[0]][1] for q in big(page())]) == [96, 176, 176]
assert not shop.jobs and not [n for n in os.listdir(shop.dir) if n[-4:] in (".raw", ".job")]
assert downs[0]["loc"]["thumb_size"] in ("", "m")
n = len(downs); c.draw(); turn(); assert len(downs) == n   # nothing is fetched twice
lay = c.list[1][1][1]; assert lay["st"] is webp and [p[:3] for p in lay["parts"]][-1] == ("stick", 88, 176)
# a tap opens its pack, a hold the menu with the new lines
app.message_tap(app.msgs["h5"][1]); turn(); assert isinstance(c.pop, stickers.PackPop) and len(c.pop.list) == 40; bad()
taps = [a for x1, y1, x2, y2, a in c.hits if getattr(a, "st", None)]; assert 15 <= len(taps) <= 30, len(taps)
taps[0](); assert isinstance(c.pop, stickers.Look); bad(); c.close_pop()
app.message_menu(app.msgs["h5"][1]); labels = [i[0] for i in c.pop.items]
assert u"View sticker pack" in labels and u"Add to favourites" in labels, labels; c.close_pop()

# the panel
c.stickers(); assert isinstance(c.pop, stickers.Panel) and c.pop.tab == "emoji"; bad()
c.pop.show(c, "stickers"); turn(); bad(); p = c.pop
assert p.at == "Recent" and app.cfg.get("smiley") == "stickers"
find = lambda k: [a for x1, y1, x2, y2, a in c.hits if isinstance(a, D.Tap) and a.k[1:] == k]
find(("p", 70))[0](); turn(20); c.render(); bad(); assert p.at["id"] == 70
assert len(big(pop(), 62)) >= 20, len(big(pop(), 62))
c.scroll_by(200); c.render(); assert p.off == 200; bad()
c.hscroll_by(100, 280, 30); c.hscroll_by(100, 280, -500); assert p.side == 0      # too few packs to move
a = [a for x1, y1, x2, y2, a in c.hits if getattr(a, "st", None)][0]
c.long_press(100, 500, a); assert isinstance(c.pop, stickers.Look) and c.pop.items[0][0] == u"Send"; turn(); bad()
fav = [i for i in c.pop.items if i[0] == u"Add to favourites"][0]; c.choose(fav[1]); assert app.client.faved == [(a.st["id"], 1)] and shop.is_faved(a.st)
c.stickers("stickers"); a(); assert app.client.sent[-1] == ("h5", a.st["id"], 0), app.client.sent
assert shop.lists["Recent"][0] is a.st and len(shop.lists["Recent"]) == 2
app.stick.stale("Recent"); assert not shop.lists.has_key("Recent")
app.lookup(u"https://t.me/addstickers/cats"); assert isinstance(c.pop, stickers.PackPop); c.close_pop()

# the program dies at one sticker: that one is left out, the rest goes on
crash[0] = "300"; D.CACHE.clear()
two = [tgclient.sticker_info(doc(i, "image/webp", 0)) for i in (300, 301)]
for s in two: shop.picture(s, 1)
for i in range(12):
    skew[0] += 5; turn(1)
assert shop.bad.has_key("300b") and shop.have.has_key("301b") and not shop.jobs, (shop.bad, shop.jobs)
crash[0] = None

# pages
stickers.settings(app); turn(3); bad(); g = app.view; labels = [r.text for r in g.rows]
assert labels[-2] == u"Cats" and g.rows[-2].sub == u"7 stickers", labels
app.client.sent[:] = []; g.rows[0].act(); turn(3); bad(); t = app.view
assert [r.text for r in t.rows] == [u"Dogs"] and app.client.sent == [("trending", "")], app.client.sent
t.val["find"] = u"dog"; t.draw(); turn(); assert ("find", "dog") in app.client.sent and len(t.rows) == 1; bad()
t.rows[0].act(); turn(3); assert isinstance(t.pop, stickers.PackPop); t.close_pop()
shop.install(DOGS, 1); assert [p_["id"] for p_ in app.sticker_sets] == [71, 70]; t.draw(); assert t.rows[0].value == u"Added"
shop.move(app.sticker_sets[1], -9999); assert app.client.sent[-1] == ("order", [70, 71])
shop.archive(DOGS); assert len(app.sticker_sets) == 1; stickers.archived(app); turn(3); assert app.view.rows[0].text == u"Dogs"; bad()
shop.install(PACK, 0); assert app.sticker_sets == [] and app.client.sent[-1] == ("pack", 70, 0)

# the cache: counted, cleared, not above its size
assert [f for f in app.cache_files() if f.endswith(".stk")]
stickers.KEEP = 20; shop.have = {"a": 1, "b": 1}
for n, t0 in (("a", 100), ("b", 200)):
    open(shop.dir + n + ".stk", "w").write("x" * 15); os.utime(shop.dir + n + ".stk", (t0, t0))
shop.weigh(["a.stk", "b.stk"], []); assert shop.have == {"b": 1} and not os.path.exists(shop.dir + "a.stk")
app.wipe_cache(app.cache_files()); assert os.listdir(shop.dir) == [] and shop.have is None
# the chip is full: old pictures go and it is tried once more
S = glview.STAGE; full = [1]; n0 = len(tggl.names)
def once(*a):
    if full: full.pop(); raise RuntimeError(-4)
    return 77
S.words["old"] = [None, 0, 0, S.turn - 9]; S.words["new"] = [None, 0, 0, S.turn]; shop.tex["1s"] = [None, 1, 1, S.turn - 9]
D.CACHE.clear(); D.CACHE.put("a", Image.new((10, 10))); D.CACHE.put("b", Image.new((10, 10))); D.CACHE.get("a")
assert S.make(once) == 77 and S.words.has_key("new") and not S.words.has_key("old") and not shop.tex.has_key("1s")
assert D.CACHE.has("a") and not D.CACHE.has("b") and D.CACHE.size == 200
# three slow movements in a row: painted without the chip from then on
app.cfg.save = lambda: None; real_stats = tggl.stats; gone = []; S.too_slow = lambda: gone.append(1)
for ms in (900, 900, 200, 900, 900, 900):
    tggl.stats = lambda ms=ms: (5, ms, 0, 0, 0, 0, 0, "", 0); S.tell("page"); turn()
assert gone == [1] and app.cfg.get("gpu") == "slow " + app.VERSION, (gone, app.cfg.get("gpu"))
tggl.stats = real_stats; del S.too_slow; app.cfg.set("gpu", "")
# without the chip a sticker is its emoji again
glview.STAGE.fail("test"); assert app.shop() is None and D.Chat(app, "h5").lay(D.SafeDraw(D.measure()), app.msgs["h5"][1], 360, 1, 1, 1)["st"] is None
print "stickers OK"
