# tgpages.py - pages made of rows, like the settings pages of Telegram for Android: a list of
# rows with icons, switches, people and text fields. What stands on each page is in tgsets.py.
# Touch phones only. Python 2.2 syntax like the rest of the app.

import bisect
import appuifw
import tgui
import tgdroid as D
from lang import tr
from tgui import to_u, prep, fit, width, wrap

WHITE = 0xFFFFFF


class Row:
    """kind: head, note, row, person, field or card."""
    sub = icon = pic = value = hold = key = sw = on = tick = None
    red = blue = 0

    def __init__(self, kind, text, act=None, **k):
        self.kind = kind
        self.text = text
        self.act = act
        self.h = 0
        self.__dict__.update(k)


def head(text):
    return Row("head", text)


def note(text):
    return Row("note", text)


def row(text, act=None, **k):
    """sub: a line below; value: at the right; sw: a switch, 0 or 1; on: a round choice, 0 or 1;
    hold: what a long press does; pic(g, x, y, size): paints a picture in the icon's place."""
    return Row("row", text, act, **k)


def person(app, key, act, **k):
    """tick: 1 shows a check mark on the picture."""
    cl = app.client
    if not k.has_key("sub"):
        k["sub"] = to_u(cl.status_text(key))
    return Row("person", to_u(cl.peer_name(key)), act, key=key, **k)


def field(name, label, limit=64, many=0):
    """A text field; page.val[name] holds the text. many: 1 when Enter begins a new line."""
    return Row("field", label, None, name=name, limit=limit, lines_ok=many)


class Page(D.View, tgui.CanvasView):
    """build(page) gives the rows, asked again whenever something changed."""
    ROLL = "px"
    COUNT = [0]
    sub = None
    fab = None             # (icon, action) of the round button
    tools = ()             # icons at the right of the bar: (name, action)
    search = 0             # 1: a search icon; page.query() is what was typed
    empty = u""
    leave = None           # called when the page goes away for good
    find = None            # 1 while searching

    def __init__(self, app, title, build, **k):
        tgui.CanvasView.__init__(self, app)
        self.COUNT[0] = self.COUNT[0] + 1
        self.key_ = self.COUNT[0]
        self.title = title
        self.build = build
        self.px = 0.0
        self.max_px = 0
        self.val = {}
        self.data = {}
        self.at = None         # the field with the keyboard
        self.ed = None
        self.cursor = 0
        self.limit = 64
        self.reveal = 0
        self.rows = []
        self.ys = None
        self.seen = {}
        self.__dict__.update(k)

    def query(self):
        return self.val.get("find", u"").strip().lower()

    def text(self, name):
        return self.val.get(name, u"").strip()

    def fresh(self):
        self.rows = self.build(self)
        self.ys = None
        self.seen = {}

    # ------------------------------------------------ painting

    def lay(self, g, w):
        """The height of every row, once per fresh()."""
        self.ys = []
        y = 0
        for r in self.rows:
            k = r.kind
            if k == "head":
                r.h = 46
            elif k == "note":
                r.lines = wrap(g, r.text, "small", w - 40, 8)
                r.h = len(r.lines) * 18 + 18
            elif k == "row":
                r.h = 50
                if r.sub:
                    r.h = 60
            elif k == "person":
                r.h = 62
            elif k == "field":
                r.shown = prep(self.val.get(r.name, u""))
                r.lines = D.wrap_at(g, r.shown, "text", w - 40)
                r.h = 40 + 22 * len(r.lines)
            else:
                r.h = 104
            self.ys.append(y)
            y = y + r.h
        self.total = y

    def body(self, g, w, h):
        P = D.pal()
        g.clear(P["sec"])
        if self.ys is None:
            self.lay(g, w)
        low = h                       # above the keyboard
        if self.kbd:
            low = h - D.KEYBOARD
        foot = 16
        if self.fab is not None:
            foot = 84
        self.max_px = max(self.total + foot - (low - 56), 0)
        if self.reveal and self.kbd:
            self.reveal = 0
            for i in range(len(self.rows)):
                r = self.rows[i]
                if r.kind == "field" and r.name == self.at:
                    self.px = max(min(self.px, self.ys[i]), self.ys[i] + r.h - (low - 56) + 8)
        self.px = float(max(0, min(self.px, self.max_px)))
        lo, hi = self.roll(g, 56, h)
        base = 56 - int(self.px)
        i = max(bisect.bisect_right(self.ys, lo - base) - 1, 0)
        while i < len(self.rows):
            y = base + self.ys[i]
            if y >= hi:
                break
            r = self.rows[i]
            if self.may(g, y, y + r.h, self.seen.has_key(i)):
                self.seen[i] = 1
                getattr(self, "paint_" + r.kind)(g, w, y, r, i)
                if r.act is not None and y < low and y + r.h > 56:
                    self.hit(0, max(y, 56), w, min(y + r.h, low), self.tap(i, r))
            i = i + 1
        self.still(g)
        if not self.rows and self.empty:
            D.centred(g, 0, w, 200, self.empty, P["grey"], "text")
        if self.fab is not None:
            name, act = self.fab
            D.stamp(g, "fab", w - 78, low - 76, 0)
            D.disc(g, w - 70, low - 70, 56, P["accent"])
            if self.pressed(act):
                D.veil(g, w - 70, low - 70, w - 14, low - 14, 28, WHITE, 40)
            D.icon(g, name, w - 42, low - 42, WHITE)
            self.hit(w - 74, low - 74, w, low, act)
        if self.find:
            self.find_bar(g, w, self.val.get("find", u""), self.stop_find, self.refocus)
            return
        right = list(self.tools)
        if self.search:
            right.append(("search", self.start_find))
        self.bar(g, w, self.title, self.sub, right)

    def tap(self, i, r):
        t = D.Tap((self, i), r.act)
        t.hold = r.hold
        return t

    def under_line(self, g, w, y, r, i, x):
        """A thin line, unless the group ends here."""
        if i + 1 < len(self.rows) and self.rows[i + 1].kind in ("row", "person", "field"):
            g.rectangle((x, y + r.h - 1, w, y + r.h), fill=D.pal()["line"])

    def paper(self, g, w, y, r, i):
        g.rectangle((0, y, w, y + r.h), fill=D.pal()["paper"])
        if r.act is not None:
            self.row_press(g, 0, y, w, y + r.h, self.tap(i, r))

    def paint_head(self, g, w, y, r, i):
        P = D.pal()
        g.rectangle((0, y + 8, w, y + r.h), fill=P["paper"])
        D.txt(g, 20, y + 34, r.text, P["link"], "smallb")

    def paint_note(self, g, w, y, r, i):
        y = y + 22
        for l in r.lines:
            D.txt(g, 20, y, l, D.pal()["grey"], "small")
            y = y + 18

    def paint_row(self, g, w, y, r, i):
        P = D.pal()
        self.paper(g, w, y, r, i)
        c = P["text"]
        ic = P["icon"]
        if r.red:
            c = ic = P["red"]
        elif r.blue:
            c = ic = P["link"]
        x = 20
        my = y + r.h / 2
        name = r.icon
        if r.on is not None:
            name = "roff"
            if r.on:
                name = "ron"
                ic = P["link"]
        if name is not None:
            D.icon(g, name, 32, my, ic)
            x = 66
        if r.pic is not None:
            r.pic(g, 12, my - 20, 40)
            x = 66
        right = w - 16
        if r.sw is not None:
            t = P["muted"]
            kx = w - 52
            if r.sw:
                t = P["accent"]
                kx = w - 36
            D.rr(g, w - 48, my - 7, w - 18, my + 7, 7, t)
            D.disc(g, kx - 1, my - 11, 22, tgui.mix(P["paper"], 0, 25, 100))
            D.disc(g, kx, my - 10, 20, WHITE)
            right = w - 62
        elif r.value:
            v = fit(g, r.value, "text", (w - x) / 2)
            vw = width(g, v, "text")
            vy = my + 6
            if r.sub:
                vy = y + 27
            D.txt(g, right - vw, vy, v, P["link"], "text")
            right = right - vw - 10
        if r.sub:
            D.txt(g, x, y + 27, fit(g, r.text, "text", right - x), c, "text")
            if r.sw is None:
                right = w - 16
            D.txt(g, x, y + 47, fit(g, r.sub, "small", right - x), P["grey"], "small")
        else:
            D.txt(g, x, my + 6, fit(g, r.text, "text", right - x), c, "text")
        self.under_line(g, w, y, r, i, x)

    def paint_person(self, g, w, y, r, i):
        P = D.pal()
        self.paper(g, w, y, r, i)
        cl = self.app.client
        p = cl.peer(r.key)
        special = None
        if p["kind"] == "self":
            special = "saved"
        self.app.avatars.draw(g, r.key, r.text, p.get("photo"), 14, y + 9, 44, special)
        if r.tick:
            D.disc(g, 38, y + 33, 24, P["paper"])
            D.disc(g, 40, y + 35, 20, P["green"])
            D.icon(g, "check", 50, y + 45, WHITE)
        right = w - 16
        if r.value:
            vw = width(g, r.value, "small")
            D.txt(g, right - vw, y + 26, r.value, P["grey"], "small")
            right = right - vw - 8
        c = P["grey"]
        if cl.is_online(r.key):
            c = P["link"]
        D.txt(g, 72, y + 26, fit(g, r.text, "name", right - 72), P["name"], "name")
        D.txt(g, 72, y + 47, fit(g, r.sub, "small", w - 88), c, "small")
        self.under_line(g, w, y, r, i, 72)

    def paint_card(self, g, w, y, r, i):
        """Who this is, on the colour of the bar."""
        P = D.pal()
        g.rectangle((0, y, w, y + r.h), fill=P["head"])
        if r.act is not None:
            self.row_press(g, 0, y, w, y + r.h, self.tap(i, r))
        self.app.avatars.draw(g, r.key, r.text, self.app.client.peer(r.key).get("photo"),
                              18, y + 12, 72)
        D.txt(g, 106, y + 44, fit(g, r.text, "title", w - 120), WHITE, "title")
        D.txt(g, 106, y + 68, fit(g, r.sub or u"", "small", w - 120), P["sub"], "small")

    def paint_field(self, g, w, y, r, i):
        P = D.pal()
        g.rectangle((0, y, w, y + r.h), fill=P["paper"])
        here = self.at == r.name
        c = P["grey"]
        if here:
            c = P["link"]
            n = unicode(str(max(r.limit - len(self.val.get(r.name, u"")), 0)))
            D.txt(g, w - 20 - width(g, n, "small"), y + 20, n, P["grey"], "small")
        D.txt(g, 20, y + 20, fit(g, r.text, "small", w - 80), c, "small")
        ty = y + 44
        cur = self.cursor
        raw = len(self.val.get(r.name, u""))
        if len(r.shown) != raw or cur > raw:
            cur = len(r.shown)
        done = not here
        for a, b in r.lines:
            D.txt(g, 20, ty, r.shown[a:b], P["text"], "text")
            if not done and cur <= b:
                done = 1
                x = 20 + width(g, r.shown[a:cur], "text")
                g.rectangle((x, ty - 17, x + 2, ty + 5), fill=P["link"])
            ty = ty + 22
        self.hit(0, max(y, 56), w, max(y + r.h, 56), D.Tap((self, "f", i), lambda self=self, r=r:
                                                         self.focus(r)))
        if here:
            g.rectangle((20, y + r.h - 3, w - 20, y + r.h - 1), fill=P["link"])
        else:
            self.under_line(g, w, y, r, i, 20)

    # ------------------------------------------------ typing

    def focus(self, r):
        """The keyboard for a field."""
        if self.at == r.name and self.kbd:
            return
        self.edit(r.name, r.limit, r.lines_ok)

    many = 0               # 1: Enter begins a new line in this field

    def edit(self, name, limit, many=0):
        self.unfocus()
        self.many = many
        self.at = name
        self.limit = limit
        self.reveal = 1
        t = self.val.get(name, u"")
        self.cursor = len(t)
        try:
            self.ed = D.Editor(t)
        except:                              # no tgbox.pyd: the phone's own question
            t = appuifw.query(self.title, "text", t)
            if t is not None:
                self.val[name] = t[:limit]
            self.at = None
            self.draw()
            return
        self.draw()
        self.look(self.ed)

    def look(self, ed):
        if self.ed is not ed:
            return
        if self.app.view is not self:
            self.unfocus()
            return
        ed.poll(360, 614)
        self.app.net.later(ed.EVERY, lambda self=self, ed=ed: self.look(ed))

    def typed(self, kbd, cur, text):
        if not self.many:
            text = text.replace(u"\n", u" ")
        if len(text) > self.limit:
            text = text[:self.limit]
            self.ed.mod.set(self.ed.box, text)
        old = (self.kbd, self.cursor)
        self.kbd = kbd
        self.cursor = min(cur, len(text))
        if text != self.val.get(self.at, u""):
            self.val[self.at] = text
            if self.at == "find":
                self.px = 0.0
            else:
                self.reveal = 1
            self.draw()
        elif old != (self.kbd, self.cursor):
            self.render()

    def unfocus(self):
        ed = self.ed
        self.ed = None
        self.at = None
        self.kbd = 0
        if ed is not None:
            ed.close()

    # ------------------------------------------------ search in the bar

    def start_find(self):
        self.find = 1
        self.px = 0.0
        self.edit("find", 64)

    def stop_find(self):
        self.find = None
        self.unfocus()
        self.val["find"] = u""
        self.draw()

    def refocus(self):
        if not self.kbd:
            self.edit("find", 64)

    # ------------------------------------------------ moving, going back

    def body_scroll(self, d):
        old = self.px
        self.px = max(0.0, min(self.px + d, float(self.max_px)))
        return self.px != old

    def body_long(self, x, y, a):
        f = getattr(a, "hold", None)
        if f is not None:
            f(x, y)

    def swipe(self, to_left, x0, y0):
        if not to_left:
            self.app.net.later(0, self.go_back)

    def back(self):
        """Back was pressed: 1 if that only closed something on the page."""
        if self.find:
            self.stop_find()
            return 1
        return 0


class Ask(D.Pop):
    """A question in the middle of the screen: act(tick) when the answer is yes."""

    def __init__(self, title, text, yes, act, tick=None, red=1):
        self.title = title
        self.text = text
        self.yes = yes
        self.act = act
        self.tick = tick           # a line with a box to tick
        self.on = 0
        self.red = red

    def paint(self, v, g, w, h):
        P = D.pal()
        lines = wrap(g, self.text, "text", w - 88, 9)
        bh = len(lines) * 22 + 118
        if self.tick:
            bh = bh + 48
        y = (h - bh) / 2
        D.rr(g, 20, y, w - 20, y + bh, 12, P["menu"])
        v.hit(20, y, w - 20, y + bh, ("none",))
        D.txt(g, 44, y + 36, fit(g, self.title, "head", w - 88), P["text"], "head")
        y = y + 66
        for l in lines:
            D.txt(g, 44, y, l, P["text"], "text")
            y = y + 22
        if self.tick:
            name = "roff"
            c = P["icon"]
            if self.on:
                name = "ron"
                c = P["link"]
            D.icon(g, name, 56, y + 8, c)
            D.txt(g, 80, y + 14, fit(g, self.tick, "text", w - 124), P["text"], "text")
            v.hit(20, y - 14, w - 20, y + 32, D.Tap((self, "t"), lambda self=self, v=v: self.flip(v)))
            y = y + 48
        c = P["link"]
        if self.red:
            c = P["red"]
        x = w - 28
        n = 0
        for label, act, colour in ((self.yes, self.go, c), (tr(u"Cancel"), None, P["link"])):
            tw = width(g, label, "name")
            k = D.Tap((self, n), lambda v=v, act=act: v.choose(act or nothing))
            if v.pressed(k):
                D.veil(g, x - tw - 24, y, x, y + 40, 8, P["press"], 22)
            D.txt(g, x - tw - 12, y + 26, label, colour, "name")
            v.hit(x - tw - 24, y - 4, x, y + 46, k)
            x = x - tw - 32
            n = n + 1

    def flip(self, v):
        self.on = not self.on
        v.render()

    def go(self):
        self.act(self.on)


def nothing():
    pass


# ---------------------------------------------------------------- one page over the other

def push(app, page):
    """Opens a page over what shows now."""
    if app.screen != "page":
        app.pages = []
        app.page_from = app.screen
    else:
        rest(app)
    app.pages.append(page)
    show(app)


def rest(app):
    """The page on top goes under another one or away: the keyboard closes."""
    f = getattr(app.view, "unfocus", None)
    if f is not None:
        f()


def show(app):
    page = app.pages[-1]
    app.screen = "page"
    app.set_screen("large")
    app.view = page
    go = lambda app=app: back(app)
    appuifw.app.menu = [(tr(u"Back"), go)]
    tgui.right_key(go)
    page.show()


def back(app, n=1):
    """One page back, or n of them."""
    if app.screen != "page":
        return
    page = app.view
    if n == 1 and page.back():
        return
    rest(app)
    for page in app.pages[-n:]:
        if page.leave is not None:
            page.leave()
    del app.pages[-n:]
    if app.pages:
        show(app)
    else:
        home(app)


def home(app):
    """All pages go; what was there before them shows again."""
    was = app.page_from
    app.pages = []
    if app.client is None or app.client.me is None:
        app.show_welcome()
        tgui.right_key(app.exit, u"Exit")
    elif was == "profile" and app.chat_key is not None:
        app.view_profile(app.profile_key)
    elif was == "chat" and app.chat_key is not None:
        app.back_to_chat()
    else:
        app.show_chats()


def to_chat(app, key):
    rest(app)
    app.pages = []
    app.open_chat(key)
