# test_pages.py once more, with the phone's own lists, menus and questions (tglist.py) in place
# of the drawn pages; then the chat list, tabs, the way back to drawn screens, and the proxy pages.
# Run: ../tools/mamba/py27/bin/python2 tests/test_native_ui.py
import os
where = os.path.dirname(os.path.abspath(__file__))
pages = open(os.path.join(where, "test_pages.py")).read()
i = pages.index("\nW = tl.Writer")
exec pages[:i]
import tglist as L

lists = {}


class List:
    def __init__(self, style, cb): self.style = style; self.cb = cb; self.icons = []; self.rows = []; self.top = 0


def list_new(style, cb):
    lists[style] = List(style, cb)
    return lists[style]


def list_icons(l, icons):
    for im, mask in icons:
        assert im.size == mask.size, (im.size, mask.size)
    l.icons = list(icons)
    return 1


def list_rows(l, rows, empty):
    assert type(empty) is unicode
    for r in rows:
        assert type(r) is unicode, r
        p = r.split(u"\t")
        if l.style:
            assert 3 <= len(p) <= 4 and int(p[0] or 0) < max(len(l.icons), 1), r
            assert len(p) < 4 or int(p[3]) < len(l.icons), r
        else:
            assert len(p) == 4 and p[0] == p[2] == u"", r
    l.rows = rows
    return 1


def list_look(l, top=None):
    if top is not None: l.top = top
    return (l.top, min(l.top + 9, len(l.rows) - 1), 0, 54, 54, 0)

typed = []
tgbox.list_new = list_new
tgbox.list_api = lambda l: l
tgbox.list_icons = list_icons
tgbox.list_rows = list_rows
tgbox.list_look = list_look
tgbox.ask = lambda label, text, most: typed and typed.pop(0) or None
popups = []
tgbox.popup = lambda a, b: popups.append((a, b)) or 1
L.install()
app.list_view = tgui.ChatListView(app)
j = pages.index("\nfor dark in (1, 0):")
exec pages[i:j]


waits = []               # menus and questions that opened; the phone waits inside them
run_pop = L.run_pop
L.run_pop = lambda v, p: waits.append((v, p))


def answered(*q):
    q = list(q)
    run()
    appuifw.popup_menu = appuifw.selection_list = appuifw.query = lambda *a: q.pop(0)
    apply(run_pop, waits.pop())
    appuifw.popup_menu = appuifw.selection_list = appuifw.query = lambda *a: None
    assert not q, q
    run()


def pop(i): answered(i)


def yes(t=0):
    run()
    if waits[-1][1].tick: answered(1, t)
    else: answered(1)


def look():
    v = app.view
    v.draw(); v.render(); bad()
    if getattr(v, "drawn", 0): return
    assert v.native and appuifw.app.body is L.BOX[v.style] and len(v.acts) == len(lists[v.style].rows)
    assert appuifw.app.title and len(appuifw.app.menu) > 0
    v.watch(v.beat)

rest = pages[j:]
for a, b in (('app.view.start_find(); app.view.typed(1, 2, u"zo")', 'typed.append(u"zo"); app.view.start_find()'),
             ('app.view.focus(app.view.rows[0]); app.view.typed(1, 200, u"x" * 200)',
              'typed.append(u"x" * 200); app.view.focus(app.view.rows[0])'),
             ('v.draw(); a = tgui.hit_find(v.hits, 70', 'pass; 0 and tgui.hit_find(v.hits, 70')):
    assert rest.count(a) == 1, a
    if b[:4] == "pass":
        k = rest.index(a); rest = rest[:k] + rest[rest.index("\n", k) + 1:]
    else:
        rest = rest.replace(a, b)
exec rest

# the chat list: a tap and a long press come from the control, folders are tabs
app.client.me = 7; app.pages = []; app.show_chats(); run()
v = app.view; l = lists[1]
assert v.native and v is app.list_view and len(l.rows) == len(app.tab_rows(0))
opened[:] = []; l.cb(1, 1); run(); assert len(opened) == 1, opened
del waits[:]; l.cb(2, 1); run(); assert len(waits.pop()[1].items) > 3 and not waits
app.show_chats(); t = v.tab
assert len(L.TABS[0]) == len(app.tabs()) > 1, L.TABS
l.cb(3, 1); run(); assert v.tab == t + 1; l.cb(3, -1); run(); assert v.tab == t
typed.append(u"zo"); v.search(); assert [r["key"] for r in v.found] == ["u2", "look"] and len(l.rows) == 2; look()
back(); assert v.find is None and app.screen == "chats"
app.settings(); run(); assert L.TABS[0] is None; look(); back(); assert L.TABS[0]
# leaving a page with changes asks once
S.new_contact(app); run(); look(); app.view.val["first"] = u"X"; asked = []
appuifw.query = lambda *a: asked.append(a); back(); assert len(asked) == 1 and app.screen == "chats"
S.new_contact(app); run(); back(); assert len(asked) == 1
bad()
# the file list, and the topics of a forum
import filepick
E = [("dir", u"Music", u"E:\\Music"), ("file", u"a.txt", u"E:\\a.txt")]
app.screen = "filepick"; picked = []
app.view = L.files(filepick.FilePickView(app, u"", picked.append, lambda *a: None)); app.view.show(); run()
app.view.entries = E; app.view.stat = lambda f, c=1: (2048, 0); app.view.draw(); look()
assert len(lists[1].rows) == 2 and lists[1].rows[1].find(u"a.txt") > 0
app.topic_rows = [{"key": "h5", "id": 1, "title": "General", "unread": 3, "preview": "hi"}]
app.view = L.Topics(app, "h5"); app.view.show(); run(); assert len(lists[1].rows) == 1; look()
app.show_chats(); run(); bad()

# ---------------------------------------------------------------- the proxy
import proxy, tgproxy as X
class Sess:
    state = "ready"; backoff = 9; n = 0
    def drop(self, why): self.n += 1; self.state = "idle"; app.online(0)
    def start(self): self.state = "connecting"
app.client.session = lambda *a: s
s = Sess(); s.time_offset = 0; app.client.sessions = {2: s}
app.client.call_busy = lambda: 0
aps = []; app.ap_failed = lambda: aps.append(1)
X.begin(app); assert proxy.USE[0] is None
app.settings(); run(); tap(u"Connection"); look()
tap(u"Use a proxy"); look(); assert app.view.title == u"Proxy server"           # none yet: type it in
app.view.val["host"] = u"bad host/"; app.view.fab[1](); run(); assert popups[-1][1].find(u"server name") >= 0 and proxy.USE[0] is None
tap(u"Type"); pop(1); look(); assert [r.name for r in app.view.rows if r.kind == "field"] == ["host", "port", "user", "password"]
app.view.val.update({"host": u"10.0.0.1", "port": u"1080", "user": u"Zo\xeb", "password": u"p=w"}); app.view.fab[1](); run(); look()
p = proxy.USE[0]; assert (p.kind, p.host, p.port, p.user, p.password) == ("socks5", "10.0.0.1", 1080, "Zo\xc3\xab", "p=w")
assert s.n == 1 and app.view.title == u"Connection" and find(u"Use a proxy").sw
app.cfg.save(); app.cfg = tgclient.Store(app.cfg.path); X.begin(app); p = proxy.USE[0]; assert p.password == "p=w"
# it works, then it is lost: 3 failures, on without it, and first it again when that is lost
proxy.SEEN[0](1, u""); run(); assert popups[-1][1] == u"Connected through the proxy."
s.state = "ready"
for k in range(3):
    assert proxy.USE[0] is p; proxy.SEEN[0](0, u"(-34, 'refused')")
run(); assert proxy.USE[0] is None and s.n == 2, s.n
app.online(1); run(); assert popups[-1] == (u"Connected without the proxy", u"The proxy cannot be reached."), popups[-1]
app.reconnect("network changed", 0); assert proxy.USE[0] is None       # our own doing
app.online(0); assert proxy.USE[0] is not None
# no use trying again
proxy.SEEN[0](0, u"wrong user name or password"); run(); assert proxy.USE[0] is None
app.online(1); app.online(0)
# never without it: the other network instead
find(u"Connect directly if it fails").act(); run(); p = proxy.USE[0]
proxy.SEEN[0](0, u"no answer"); run(); assert proxy.USE[0] is p and aps == [1]; look()
app.net_fails = 0; app.net_result(0); assert app.net_fails == 0
find(u"Connect directly if it fails").act(); run()
find(u"Use a proxy").act(); run(); assert proxy.USE[0] is None and not find(u"Use a proxy").sw; back(); back()
# links: in a text, behind words, on a button, typed into the search
sec = "dd" + "0123456789abcdef" * 2
link = "https://t.me/proxy?server=px.example.org&port=443&secret=" + sec
m = {"text": u"try (" + link.decode("ascii") + u") now", "urls": ["tg://socks?server=1.2.3.4&port=99", "https://example.com"]}
assert X.links(m) == [link, "tg://socks?server=1.2.3.4&port=99"], X.links(m)
app.lookup(link); yes(); p = proxy.USE[0]; assert p.host == "px.example.org" and p.padded, p
app.lookup("tg://socks?server=1.2.3.4&port=99"); run(); assert proxy.USE[0] is p               # said no
assert app.client.norm_message({"_": "message", "id": 1, "peer_id": {"_": "peerUser", "user_id": 1}, "message": "here",
    "entities": [{"_": "messageEntityTextUrl", "offset": 0, "length": 4, "url": link}]})["urls"] == [link]
app.client.call_busy = lambda: 1; assert not X.use(app, proxy.read_link(link)); app.client.call_busy = lambda: 0
assert not [e for e in errors if e.find(sec) >= 0 or e.find("p=w") >= 0]          # no secret in the log
proxy.USE[0] = None; bad()
import lang_ru, re                                 # every reason is translated
for t in re.findall(r'(?:Bad|fail)\(u"([^"]*)"', open(os.path.join(HERE, "..", "proxy.py")).read()):
    assert lang_ru.T.has_key(t.decode('ascii')), t

# a phone where a list fails goes on with the drawn screens
def broken(*a): raise SystemError(-5)
tgbox.list_rows = broken; app.dialogs[0]["preview"] = "new"; v.draw(); app.dialogs_changed(); app.show_chats()
assert L.STATE[0] == 0 and not app.view.native and app.view.canvas is not None
del errors[:]; app.settings(); app.view.draw(); app.view.body_scroll(50); app.view.render(); bad(); back()
# and so does the run after one that ended while the first list opened
L.STATE[0] = None; app.cfg.set("native", "try"); assert not L.ready(app)
L.STATE[0] = None; assert not L.ready(app)
print "native lists + proxy pages OK"
