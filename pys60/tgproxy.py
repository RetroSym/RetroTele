# tgproxy.py - which proxy RetroTele uses and when: the settings, the pages under
# Settings > Connection, t.me/proxy links, and going on without a proxy that does not answer.
# The proxies themselves are in proxy.py. Touch phones only. Python 2.2 syntax.

import sys
import proxy
import tgpages as T
import tgsets as S
from lang import tr
from tgpages import head, note, row, field, push
from tgui import to_u

NAMES = {proxy.MT: u"MTProto", proxy.SOCKS: u"SOCKS5"}
PARTS = ("host", "port", "secret", "user", "password")
FAILS = 3                # failures in a row before RetroTele goes on without the proxy
# trying again does not help with these
FINAL = (u"wrong user name or password", u"this is not a SOCKS5 proxy",
         u"the proxy cannot reach Telegram",
         u"wrong secret, or the phone's date and time are wrong")


class State:
    fails = 0
    works = 0            # it has worked since it was set
    told = 0             # the note that it works was shown
    direct = 0           # 1: connected without it because it failed
    why = u""


NOW = State()


def utf8(t):
    if type(t) is type(u""):
        return t.encode("utf-8")
    return t


def stored(app):
    """The proxy in the settings as the fields of read_link(); None without one."""
    d = {"kind": app.cfg.get("px_kind", proxy.MT)}
    for k in PARTS:
        d[k] = app.cfg.get("px_" + k, "")
    if not d["host"]:
        return None
    return d


def make(d):
    return apply(proxy.Proxy, (d["kind"],) + tuple(map(lambda k, d=d: d[k], PARTS)))


def is_on(app):
    return app.cfg.get("px_on") == "1"


def wanted(app):
    d = stored(app)
    if d is None or not is_on(app):
        return None
    try:
        return make(d)
    except proxy.Bad:
        return None


def begin(app):
    """At start and after every change of the settings."""
    NOW.__dict__.clear()             # back to the values of the class
    proxy.USE[0] = wanted(app)
    proxy.SEEN[0] = lambda ok, why, app=app: seen(app, ok, why)


def again(app):
    """The settings changed: every connection is made anew."""
    begin(app)
    app.reconnect("proxy changed", 1)


def seen(app, ok, why):
    """A proxy brought the first answer from Telegram, or failed."""
    if ok:
        NOW.fails = 0
        NOW.works = 1
        NOW.why = u""
        if NOW.told != 1:
            NOW.told = 1
            app.net.later(0, lambda app=app: app.show_toast(tr(u"Proxy"),
                                                           tr(u"Connected through the proxy.")))
        return
    why = to_u(why)
    NOW.why = why
    NOW.fails = NOW.fails + 1
    app.log("proxy: failure %d" % NOW.fails)
    if NOW.fails >= FAILS or why in FINAL or (why == u"no answer" and not NOW.works):
        NOW.fails = 0
        app.net.later(0, lambda app=app, p=proxy.USE[0]: give_up(app, p))


def give_up(app, p):
    if p is None or proxy.USE[0] is not p:
        return                       # settled already
    if app.cfg.get("px_strict") == "1":
        if not NOW.direct:
            NOW.direct = -1          # say it once
            app.show_toast(tr(u"Proxy"), reason())
        app.ap_failed()
        return
    app.log("proxy: going on without it")
    NOW.direct = 1
    proxy.USE[0] = None
    app.reconnect("proxy failed", 1)


def online(app, flag):
    """The main connection is up or lost. Without the proxy that is wanted: say so when it is
    up, and try the proxy first when it is lost."""
    if NOW.direct != 1:
        if flag:
            NOW.direct = 0
        return
    if flag:
        if NOW.told != -1:
            NOW.told = -1
            app.net.later(0, lambda app=app: app.show_toast(
                tr(u"Connected without the proxy"), reason()))
    elif not app.moving:
        p = wanted(app)
        if p is not None:
            NOW.direct = 0
            NOW.fails = 0
            proxy.USE[0] = p


def reason():
    if NOW.why in FINAL or NOW.why in (u"no answer", u"closed by the proxy",
                                       u"the proxy sent something unknown"):
        return tr(u"The proxy failed") + u": " + tr(NOW.why)
    return tr(u"The proxy cannot be reached.")


def status(app):
    if not is_on(app):
        return tr(u"Off")
    if NOW.direct:
        return reason()
    if NOW.works:
        return tr(u"Connected through the proxy.")
    return tr(u"Connecting...")


# ---------------------------------------------------------------- the pages

def connection(app):
    def build(page):
        app = page.app
        rows = [head(tr(u"Network"))]
        lines = app.connection_rows()
        for i in range(len(lines)):
            act = lambda app=app, i=i: app.net.later(0, lambda app=app, i=i: network(app, i))
            if i == 2:
                rows.append(row(lines[i][0], act, sw=app.cfg.get("ap_ask") == "1"))
            else:
                rows.append(row(lines[i][0], act, sub=lines[i][1]))
        d = stored(app)
        rows.append(head(tr(u"Proxy")))
        rows.append(row(tr(u"Use a proxy"), lambda app=app: flip(app), sw=is_on(app),
                        sub=status(app)))
        name = tr(u"None")
        if d is not None:
            name = NAMES[d["kind"]] + u", " + to_u(d["host"])
        rows.append(row(tr(u"Proxy server"), lambda app=app: details(app), sub=name))
        rows.append(row(tr(u"Connect directly if it fails"), lambda app=app: strict(app),
                        sw=app.cfg.get("px_strict") != "1"))
        rows.append(note(tr(u"Calls do not go through the proxy.")))
        return rows
    push(app, T.Page(app, tr(u"Connection"), build))


def network(app, i):
    app.connection_pick(i)
    app.redraw()


def strict(app):
    S.switch(app, "px_strict", app.cfg.get("px_strict") != "1")
    again(app)


def busy(app):
    """A change would end the call."""
    if app.client is not None and app.client.call_busy():
        app.show_toast(tr(u"Proxy"), tr(u"End the call first."))
        return 1
    return 0


def flip(app):
    if stored(app) is None:
        details(app)
    elif not busy(app):
        S.switch(app, "px_on", not is_on(app))
        again(app)
        app.redraw()


def details(app):
    def build(page):
        rows = [row(tr(u"Type"), lambda page=page: kind(page), value=NAMES[page.data["kind"]]),
                field("host", tr(u"Server"), 500), field("port", tr(u"Port"), 5)]
        if page.data["kind"] == proxy.MT:
            rows.append(field("secret", tr(u"Secret"), 450))
        else:
            rows.append(field("user", tr(u"User name (if needed)"), 255))
            rows.append(field("password", tr(u"Password (if needed)"), 255))
        rows.append(note(tr(u"You can also enter a whole t.me/proxy link as the server.")))
        return rows

    def save(app=app):
        page = app.view
        d = {"kind": page.data["kind"]}
        for k in PARTS:
            d[k] = utf8(page.text(k))
        link = proxy.read_link(d["host"])
        if use(app, link or d):
            T.back(app)
    page = T.Page(app, tr(u"Proxy server"), build, fab=("done", save))
    d = stored(app) or {"kind": proxy.MT, "port": "443"}
    page.data["kind"] = d["kind"]
    for k in PARTS:
        page.val[k] = to_u(d.get(k, ""))
    push(app, page)


def kind(page):
    order = [proxy.MT, proxy.SOCKS]
    S.choose(page.app, tr(u"Type"), map(lambda k: NAMES[k], order),
             order.index(page.data["kind"]),
             lambda i, page=page, order=order: S.put(page, "kind", order[i]))


def use(app, d):
    """Checks a proxy, stores it and connects through it; 0 when something is wrong with it."""
    if busy(app):
        return 0
    for k in PARTS:
        # one setting is one line of the file
        d[k] = "".join(utf8(d[k]).split("\n")).replace("\r", "").strip()
    try:
        make(d)
    except proxy.Bad:
        app.show_toast(tr(u"Proxy"), tr(sys.exc_info()[1].args[0]))
        return 0
    app.cfg.set("px_kind", d["kind"])
    for k in PARTS:
        app.cfg.set("px_" + k, d[k])
    app.cfg.set("px_on", "1")
    app.cfg.save()
    again(app)
    return 1


# ---------------------------------------------------------------- links

def links(m):
    """The proxy links of a message: in its text and behind words of it."""
    out = []
    for t in to_u(m.get("text") or u"").split() + list(m.get("urls") or []):
        t = utf8(t)
        while t[-1:] in (")", "]", ">", ",", ".", "\"", "'") and t:
            t = t[:-1]
        while t[:1] in ("(", "[", "<", "\"", "'") and t:
            t = t[1:]
        if t not in out and proxy.read_link(t) is not None:
            out.append(t)
    return out


def offer(app, link):
    """Asks before a link changes the connection; 0: it is no proxy link."""
    d = proxy.read_link(utf8(link))
    if d is None:
        return 0
    text = NAMES[d["kind"]] + u"\n" + to_u(d["host"]) + u":" + to_u(d["port"])
    app.view.open_pop(T.Ask(tr(u"Use this proxy?"), text, tr(u"Use"),
                            lambda tick, app=app, d=d: use(app, d) and app.redraw(), red=0))
    return 1
