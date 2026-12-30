# The phone's own questions and "pick one" lists over the drawn pages (tgask.py), and the proxy
# pages. Run: ../tools/mamba/py27/bin/python2 tests/test_proxy_pages.py
import os
where = os.path.dirname(os.path.abspath(__file__))
pages = open(os.path.join(where, "test_pages.py")).read()
exec pages[:pages.index("\nfor dark in (1, 0):")]
import tgask as L
L.install()
D.View.open_pop = L.open_pop

asked = []
answers = []
tgbox.menu = lambda title, names: asked.append((title, names)) or answers.pop(0)
appuifw.query = lambda t, kind, *a: asked.append((t, kind)) or answers.pop(0)
toasts = []
app.show_toast = lambda a, b, *c: toasts.append((a, b))


def pop(i):
    answers.append(i); run(); assert not answers, answers


def yes(t=0):
    pop(1)

# a question, its second one, a list with the current line marked, and a cancelled one
done = []
app.settings(); run()
app.view.open_pop(L.T.Ask(u"Delete?", u"x \U0001f600", u"Yes", done.append, tick=u"For both")); answers[:] = [1, 0]; run()
assert done == [0] and asked[-2][0] == u"Delete?\nx :D" and asked[-1][0] == u"For both?", asked
S.choose(app, u"Size", [u"a", u"b"], 1, done.append); pop(0); assert done == [0, 0] and asked[-1] == (u"Size", [u"a", u"\u2022 b"])
S.choose(app, u"Size", [u"a", u"b"], 1, done.append); pop(-1); assert done == [0, 0]
assert app.view.pop is None and not L.MODAL[0]; bad(); back()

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
app.view.val["host"] = u"bad host/"; app.view.fab[1](); run(); assert toasts[-1][1].find(u"server name") >= 0 and proxy.USE[0] is None
answers.append(1); tap(u"Type"); look(); assert [r.name for r in app.view.rows if r.kind == "field"] == ["host", "port", "user", "password"]
app.view.val.update({"host": u"10.0.0.1", "port": u"1080", "user": u"Zo\xeb", "password": u"p=w"}); app.view.fab[1](); run(); look()
p = proxy.USE[0]; assert (p.kind, p.host, p.port, p.user, p.password) == ("socks5", "10.0.0.1", 1080, "Zo\xc3\xab", "p=w")
assert s.n == 1 and app.view.title == u"Connection" and find(u"Use a proxy").sw
app.cfg.save(); app.cfg = tgclient.Store(app.cfg.path); X.begin(app); p = proxy.USE[0]; assert p.password == "p=w"
# it works, then it is lost: 3 failures, on without it, and first it again when that is lost
proxy.SEEN[0](1, u""); run(); assert toasts[-1][1] == u"Connected through the proxy."
s.state = "ready"
for k in range(3):
    assert proxy.USE[0] is p; proxy.SEEN[0](0, u"(-34, 'refused')")
run(); assert proxy.USE[0] is None and s.n == 2, s.n
app.online(1); run(); assert toasts[-1] == (u"Connected without the proxy", u"The proxy cannot be reached."), toasts[-1]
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
answers.append(0); app.lookup("tg://socks?server=1.2.3.4&port=99"); run(); assert proxy.USE[0] is p               # said no
assert app.client.norm_message({"_": "message", "id": 1, "peer_id": {"_": "peerUser", "user_id": 1}, "message": "here",
    "entities": [{"_": "messageEntityTextUrl", "offset": 0, "length": 4, "url": link}]})["urls"] == [link]
app.client.call_busy = lambda: 1; assert not X.use(app, proxy.read_link(link)); app.client.call_busy = lambda: 0
assert not [e for e in errors if e.find(sec) >= 0 or e.find("p=w") >= 0]          # no secret in the log
proxy.USE[0] = None; bad()
import lang_ru, re                                 # every reason is translated
for t in re.findall(r'(?:Bad|fail)\(u"([^"]*)"', open(os.path.join(HERE, "..", "proxy.py")).read()):
    assert lang_ru.T.has_key(t.decode('ascii')), t

print "questions + proxy pages OK"
# text of several lines: the phone's own editor parts them its own way
import tgbox
was = []
tgbox.ask = lambda title, t, limit: was.append((title, t, limit)) or u" one\u2029two\u2028three "
assert L.text(u"Caption", u"a\nb", 1000) == u"one\ntwo\nthree" and was == [(u"Caption", u"a\u2029b", 1000)]
tgbox.ask = lambda *a: None
assert L.text(u"Caption") is None
print "several lines OK"
