# tglist.py - the phone's own controls in place of drawn screens: lists, setting lists, tabs,
# Options menus, pop-up menus, questions and notes. The chat, pictures, stickers, calls and QR
# codes stay drawn (tgdroid.py). Needs list_new in kf_tgbox.pyd; without it, or after a crash
# while the first list opened, everything is drawn as before. Touch phones only.
# Python 2.2 syntax like the rest of the app.

import appuifw
import graphics
import tgui
import tgdroid as D
import tgpages as T
from lang import tr
from tgui import to_u, prep

STATE = [None]           # None: not asked yet, 0: drawn screens, 1: the phone's own
MODAL = [0]              # 1 while a menu or question waits: a second one inside it ends the app
TABS = [None]            # names of the tabs that show
TITLE = [None]
KEEP = [0]               # 1: the next screen has tabs as well
BOX = {}                 # style -> Box
SMILES = {0x1F602: u":'D", 0x1F600: u":D", 0x1F601: u":D", 0x1F603: u":D", 0x1F604: u":D",
          0x1F605: u":D", 0x1F606: u"xD", 0x1F923: u":'D", 0x1F60A: u":)", 0x1F642: u":)",
          0x1F609: u";)", 0x1F61C: u";P", 0x1F61B: u":P", 0x1F60B: u":P", 0x1F618: u":*",
          0x1F617: u":*", 0x1F60D: u"<3", 0x1F970: u"<3", 0x2764: u"<3", 0x1F44D: u"(y)",
          0x1F44E: u"(n)", 0x1F622: u":'(", 0x1F62D: u":'(", 0x1F641: u":(", 0x2639: u":(",
          0x1F614: u":(", 0x1F61E: u":(", 0x1F62E: u":O", 0x1F632: u":O", 0x1F60E: u"8)",
          0x1F620: u">:(", 0x1F621: u">:("}
WORDS = {"done": u"Done", "edit": u"Edit", "plus": u"Add"}


def ready(app):
    """Can this phone do it? A crash while the first list opens would come back at every start:
    a note in the settings lets the run after it do without."""
    if STATE[0] is not None:
        return STATE[0]
    STATE[0] = 0
    try:
        import tgbox
        tgbox.list_new
    except:
        app.log("own lists: not in this build")
        return 0
    cfg = app.cfg
    off = "off " + app.VERSION
    if cfg.get("native") == "try":
        cfg.set("native", off)
        cfg.save()
        app.log("own lists: off, the last run ended while opening one")
    if cfg.get("native") == off:
        return 0
    cfg.set("native", "try")
    cfg.save()
    STATE[0] = 1

    def fine(cfg=cfg):
        if cfg.get("native") == "try":
            cfg.set("native", "")
            cfg.save()
    app.net.later(4, fine)
    return 1


def on(view):
    return getattr(view, "native", 0)


# ---------------------------------------------------------------- text and pictures

def plain(t, most=90):
    """A line for the phone's font, which has no emoji."""
    t = to_u(t)
    if t and max(t) >= u"\u00a9":
        out = []
        i = 0
        lost = 0
        while i < len(t):
            o = ord(t[i])
            i = i + 1
            if 55296 <= o <= 56319 and i < len(t):
                o = 65536 + (o - 55296) * 1024 + (ord(t[i]) - 56320)
                i = i + 1
            if SMILES.has_key(o):
                out.append(SMILES[o] + u" ")
            elif o > 65535 or o in (65039, 8205) or prep(unichr(o)) != unichr(o):
                lost = 1
            else:
                out.append(unichr(o))
        t = u"".join(out)
        if lost and not t.strip():
            t = u"[" + tr(u"Emoji") + u"]"
    t = u" ".join(t.split())
    if len(t) > most:
        t = t[:most - 1] + u"\u2026"
    return t


TILES = {}


def coloured(mask, colour):
    """A mask painted in one colour: what a list wants for a picture."""
    k = (mask.size, colour)
    im = TILES.get(k)
    if im is None:
        im = graphics.Image.new(mask.size)
        im.clear(colour)
        TILES[k] = im
    return im, mask


def disc_size(n):
    """The biggest round mask that fits into n pixels."""
    n = min(n, 60)
    while n > 22 and not D.KIT.where.has_key("c%d" % n):
        n = n - 1
    return n


def on_disc(s, colour, paint):
    im = graphics.Image.new((s, s))
    im.clear(colour)
    paint(tgui.SafeDraw(im), s)
    return im, D.KIT.part("c%d" % s)


def symbol(name, colour):
    """A white sign on a coloured disc."""
    return (name, colour), lambda s, name=name, c=colour: on_disc(
        s, c, lambda g, s, name=name: D.icon(g, name, s / 2, s / 2, D.WHITE))


def letters(key, name):
    """The initials of somebody whose picture is not on the screen yet."""
    def paint(g, s, name=name):
        t = tgui.initials(name)
        g.text(((s - D.width(g, t, "name")) / 2, s / 2 + 6), t, fill=D.WHITE, font=D.font("name"))
    c = tgui.colour_for(key, D.AVATARS)
    return ("i", key, name), lambda s, c=c, p=paint: on_disc(s, c, p)


def face(app, key, name, special=None, near=1, online=0, tick=0):
    """The picture of a person or chat; near: it is on the screen, so the real one is wanted."""
    if not near and special is None and not tick:
        return letters(key, name)
    p = {}
    if special != "archived":
        p = app.client.peer(key)

    def make(s, app=app, key=key, name=name, special=special, p=p, online=online, tick=tick):
        def paint(g, s, app=app, key=key, name=name, special=special, p=p):
            app.avatars.draw(g, key, name, p.get("photo"), 0, 0, s, special)
        im, m = on_disc(s, 0, paint)
        if online or tick:
            g = tgui.SafeDraw(im)
            r = s / 3 / 2 * 2
            x = s - r - 1
            whole = graphics.Image.new((s, s), "L")
            whole.blit(m, target=(0, 0), source=((0, 0), (s, s)))
            tgui.SafeDraw(whole).ellipse((x, x, s, s), fill=0xFFFFFF)
            m = whole
            g.ellipse((x, x, s, s), fill=D.LIGHT["green"])
            if tick:
                D.icon(g, "check", x + r / 2, x + r / 2, D.WHITE)
        return im, m
    state = 0
    if special is None:
        s = BOX[1].size
        # draw() asks for the picture itself with the size it will have
        state = app.avatars.state(key, p.get("photo_id") or 0, s)
    return ("p", key, name, special, state, online, tick), make


def badge(text, muted=0):
    """The number of unread messages."""
    def make(s, text=text, muted=muted):
        c = D.LIGHT["badge"]
        if muted:
            c = D.LIGHT["muted"]
        w = max(D.width(tgui.SafeDraw(coloured(D.KIT.part("c22"), c)[0]), text, "smallb") + 10, 22)
        im = graphics.Image.new((w, 22))
        im.clear(c)
        D.centred(tgui.SafeDraw(im), 0, w, 16, text, D.WHITE, "smallb")
        m = graphics.Image.new((w, 22), "L")
        m.clear(0)
        g = tgui.SafeDraw(m)
        g.ellipse((0, 0, 22, 22), fill=0xFFFFFF)
        g.ellipse((w - 22, 0, w, 22), fill=0xFFFFFF)
        g.rectangle((11, 0, w - 11, 22), fill=0xFFFFFF)
        return im, m
    return ("b", text, muted), make


def small(name, colour):
    """A sign without a disc, for the right end of a line."""
    return ("s", name, colour), lambda s, name=name, c=colour: coloured(D.KIT.part(name), c)


# ---------------------------------------------------------------- one list of the phone

class Box:
    """One Avkon list, used by one screen after the other. style 0: label and value, 1: a
    picture and two lines."""
    MOST = 400               # pictures

    def __init__(self, style):
        import tgbox
        self.style = style
        self.owner = None
        self.h = tgbox.list_new(style, self.heard)
        self._uicontrolapi = tgbox.list_api(self.h)
        self.last = None
        self.pics = []
        self.nums = {}
        self.dirty = 0
        self.size = 54
        self.measure()

    def measure(self):
        w, h = self.look()[3:5]
        if min(w, h) >= 22:
            self.size = min(w, h)
        if D.KIT.sheet is not None:
            self.size = disc_size(self.size)

    def heard(self, what, line):
        """A tap; called from inside the list, so nothing may happen here."""
        v = self.owner
        if v is not None:
            v.app.net.later(0, lambda self=self, v=v, w=what, i=line: self.pass_on(v, w, i))

    def pass_on(self, v, what, i):
        if self.owner is v and v.app.view is v and not MODAL[0]:
            if what == 3:
                v.side(i)
            elif 0 <= i < len(v.acts):
                act = v.acts[i][what - 1]
                if act is not None:
                    act()

    def look(self, top=-1):
        import tgbox
        if top >= 0:
            return tgbox.list_look(self.h, top)
        return tgbox.list_look(self.h)

    def number(self, spec):
        """The place of a picture in the list's collection."""
        if spec is None or D.KIT.sheet is None:
            return u""
        k, make = spec
        n = self.nums.get(k)
        if n is None:
            n = len(self.pics)
            self.pics.append(make(self.size))
            self.nums[k] = n
            self.dirty = 1
        return unicode(str(n))

    def forget(self):
        self.pics = []
        self.nums = {}
        self.last = None

    def put(self, lines, empty):
        """1 when the list shows these lines: (text, second text, picture, sign at the right)."""
        import tgbox
        if len(self.pics) > self.MOST:
            self.forget()
        out = []
        for a, b, left, right in lines:
            if self.style:
                t = self.number(left) + u"\t" + a + u"\t" + b
                r = self.number(right)
                if r:
                    t = t + u"\t" + r
            else:
                t = u"\t" + a + u"\t\t" + b
            out.append(t)
        if self.last == (out, empty) and not self.dirty:
            return 1
        if self.dirty:
            if not tgbox.list_icons(self.h, self.pics):      # before the lines that name them
                return 0
            self.dirty = 0
        if not tgbox.list_rows(self.h, out, empty):
            return 0                                 # a finger is on it
        self.last = (out, empty)
        return 1


def tabs(names, at=0, act=None):
    """The tabs above a list; none: they go."""
    if not names:
        names = None
    if names != TABS[0]:
        TABS[0] = names
        if names is None:
            appuifw.app.set_tabs([], None)
            return
        appuifw.app.set_tabs(names, act)
        if at:
            appuifw.app.activate_tab(at)
    elif names is not None:
        appuifw.app.activate_tab(at)


def tabs_away():
    """Any screen that opens: only the chat list has tabs."""
    if TABS[0] is not None and not KEEP[0]:
        tabs(None)
    KEEP[0] = 0


def title(t):
    if TITLE[0] != t:
        TITLE[0] = t
        appuifw.app.title = t


# ---------------------------------------------------------------- menus, questions, notes

def choose(p):
    """Shows a menu or question and waits; the action chosen, or None."""
    if isinstance(p, T.Ask):
        t = plain(p.title, 60)
        if p.text and p.text != p.title:
            t = t + u"\n" + plain(p.text, 400)
        if not appuifw.query(t, "query"):
            return None
        both = 0
        if p.tick and appuifw.query(plain(p.tick, 100) + u"?", "query"):
            both = 1
        return lambda p=p, both=both: p.act(both)
    names = []
    now = getattr(p, "on", None)
    for i in range(len(p.items)):
        t = plain(p.items[i][0], 60) or u" "
        if i == now:
            t = u"\u2022 " + t
        names.append(t)
    if len(names) > 40:
        i = appuifw.selection_list(names, 1)
    elif getattr(p, "title", None):
        i = appuifw.popup_menu(names, plain(p.title, 60))
    else:
        i = appuifw.popup_menu(names)
    if i is None or i < 0:
        return None
    return p.items[i][1]


def run_pop(v, p):
    if MODAL[0]:
        v.app.net.later(0.3, lambda v=v, p=p: run_pop(v, p))
        return
    MODAL[0] = 1
    try:
        act = choose(p)
    finally:
        MODAL[0] = 0
    if act is not None and v.app.view is v:
        act()


def plain_pop(p):
    """Is this one the phone has a control for?"""
    return isinstance(p, T.Ask) or isinstance(p, D.Menu) or isinstance(p, D.ListPop)


def open_pop(self, p, follow=0, old=D.View.open_pop):
    """In place of View.open_pop: the drawn screens use the phone's menus as well."""
    if STATE[0] and plain_pop(p):
        self.app.net.later(0, lambda self=self, p=p: run_pop(self, p))
        return
    old(self, p, follow)


def ask(label, text, limit, app=None):
    """One line of text; None: cancelled."""
    if MODAL[0]:
        return None
    MODAL[0] = 1
    try:
        try:
            import tgbox
            t = tgbox.ask(plain(label, 100), to_u(text)[:limit], limit)
        except:
            t = appuifw.query(plain(label, 100), "text", to_u(text))
    finally:
        MODAL[0] = 0
    if t is None:
        return None
    return to_u(t).replace(u"\u2029", u" ").replace(u"\n", u" ")[:limit]


def tell(text):
    """The whole of a long text, until a key is pressed."""
    if not MODAL[0]:
        MODAL[0] = 1
        try:
            appuifw.query(plain(text, 1000), "query")
        finally:
            MODAL[0] = 0


def popup(head, text):
    """The small note in the corner; 0 when this phone has none."""
    try:
        import tgbox
        return tgbox.popup(plain(head, 60), plain(text, 120))
    except:
        return 0


# ---------------------------------------------------------------- screens

class Native:
    """Mixed in before a drawn screen (BASE): the same rows and actions in the phone's list.
    list_lines() gives [(text, second text, picture, sign, tap, hold)]; is_near(i): line i is on
    the screen."""
    native = 0
    style = 1
    acts = ()                # [(tap, hold)] of the lines the list has
    tabbed = 0
    top_line = 0                # the line on top
    span = (0, 0)
    labels = None
    empty = u""
    EVERY = 0.5

    def show(self):
        app = self.app
        if not ready(app):
            self.native = 0
            self.BASE.show(self)
            return
        self.native = 1
        D.NOW[0] = self
        self.pop = None
        self.kbd = 0
        self.canvas = None
        self.labels = None
        KEEP[0] = self.tabbed
        try:
            D.bars(1)
            if D.KIT.sheet is None:
                D.KIT.load(self.draw)
            if not BOX.has_key(self.style):
                BOX[self.style] = Box(self.style)
            b = BOX[self.style]
            fresh = b.owner is not self
            b.owner = self
            if fresh:
                self.span = (self.top_line, self.top_line + 9)
            self.draw()
            if self.native:
                if fresh:
                    b.look(self.top_line)
                appuifw.app.body = b
                D.glview.STAGE.leave()
        except:
            self.give_up()
            return
        if self.native:
            self.beat = getattr(self, "beat", 0) + 1
            app.net.later(self.EVERY, lambda self=self, n=self.beat: self.watch(n))

    def give_up(self):
        """Something of it does not work on this phone: drawn screens for the rest of the run."""
        import sys
        import traceback
        e = sys.exc_info()
        self.app.log("own lists: given up, " + "".join(traceback.format_exception(
            e[0], e[1], e[2])))
        STATE[0] = 0
        self.native = 0
        if self.app.view is self:
            self.BASE.show(self)

    def watch(self, n):
        """Pictures only for what is on the screen: look where that is now and then."""
        b = BOX.get(self.style)
        if n != self.beat or not self.native or self.app.view is not self or b.owner is not self:
            return
        try:
            top, low = b.look()[:2]
        except:
            self.give_up()
            return
        self.top_line = max(top, 0)
        if (top, low) != self.span:
            self.span = (top, low)
            if low >= len(self.acts) - 5:
                self.end_near()
            self.draw()
        self.app.net.later(self.EVERY, lambda self=self, n=n: self.watch(n))

    def end_near(self):
        pass

    def is_near(self, i):
        return self.span[0] - 3 <= i <= self.span[1] + 5

    def draw(self):
        if not self.native:
            self.BASE.draw(self)
            return
        b = BOX.get(self.style)
        if b is None or b.owner is not self or self.app.view is not self:
            return
        try:
            self.fill(b)
        except:
            self.give_up()

    def render(self):
        if self.native:
            self.draw()
        else:
            self.BASE.render(self)

    def fill(self, b):
        if D.KIT.sheet is not None and b.size != disc_size(b.size):
            b.measure()
        rows = self.list_lines()
        if b.put(map(lambda r: r[:4], rows), plain(self.empty)):
            self.acts = map(lambda r: r[4:], rows)
        else:
            self.app.net.later(0.3, self.draw)
        title(plain(self.app.busy or self.heading(), 60))
        m = self.options()
        labels = map(lambda x: x[0], m)
        if labels != self.labels:
            self.labels = labels
            appuifw.app.menu = m[:30]

    def side(self, way):
        """A swipe: 1 to the left, -1 to the right."""
        if way < 0:
            appuifw.app.exit_key_handler()

    def open_pop(self, p, follow=0):
        if not self.native:
            self.BASE.open_pop(self, p, follow)
        elif plain_pop(p):
            self.app.net.later(0, lambda self=self, p=p: run_pop(self, p))
        else:                                    # stickers: they need a screen that draws
            host = Host(self.app, self.heading(), lambda page: [])
            T.push(self.app, host)
            host.open_pop(p)

    def close_pop(self):
        if not self.native:
            self.BASE.close_pop(self)

    def size(self):
        if self.native:
            return (360, 614)
        return self.BASE.size(self)


class Host(T.Page):
    """An empty drawn page under a sheet of stickers; it goes with the sheet."""
    was = 0

    def show(self):
        T_PAGE.show(self)
        if self.was:
            self.app.net.later(0, self.over)

    def open_pop(self, p, follow=0):
        self.was = 1
        T_PAGE.open_pop(self, p, follow)

    def close_pop(self):
        T_PAGE.close_pop(self)
        self.app.net.later(0.25, self.over)

    def over(self):
        if self.app.view is self and self.pop is None:
            T.back(self.app)


T_PAGE = T.Page


class Page(Native, T.Page):
    BASE = T.Page
    style = 0
    sure = 0                 # 1: nothing to ask about when it closes
    first = None

    def fresh(self):
        T_PAGE.fresh(self)
        self.style = 0
        for r in self.rows:
            if r.kind in ("person", "card") or r.icon or r.on is not None:
                self.style = 1

    def show(self):
        if self.drawn:                   # stickers live on the graphics chip
            self.native = 0
            T_PAGE.show(self)
            return
        if ready(self.app):
            self.fresh()                 # which of the two lists?
        Native.show(self)
        if self.first is None:
            self.first = self.filled()

    def draw(self):
        if self.native and self.app.view is self:
            old = self.style
            self.fresh()
            if self.style != old and BOX.get(old) is not None and BOX[old].owner is self:
                BOX[old].owner = None
                self.show()              # the rows came late and have pictures
                return
        Native.draw(self)

    def heading(self):
        if self.find:
            return self.title + u": " + self.val.get("find", u"")
        if self.sub:
            return self.title + u" - " + self.sub
        return self.title

    def list_lines(self):
        out = []
        n = 0
        for r in self.rows:
            l = self.line(r, self.is_near(n), n)
            if l is not None:
                out.append(l)
                n = n + 1
        return out

    def line(self, r, near, n):
        app = self.app
        k = r.kind
        P = D.LIGHT
        left = right = act = None
        if r.act is not None:
            act = lambda self=self, r=r: self.touch(r)
        hold = None
        if r.hold is not None:
            hold = lambda r=r: r.hold(180, 300)
        a = plain(r.text)
        if k == "head":
            if n == 0 and len(a) < 24 or r.text == self.title:
                return None              # the title says it
            return (a.rstrip(u":") + u":", u"", None, None, None, None)
        if k == "note":
            if not a:
                return None
            t = plain(r.text, 400)
            cut = t
            rest = u""
            if len(t) > 34:
                i = t.rfind(u" ", 0, 34)
                if i > 0:
                    cut = t[:i]
                    rest = plain(t[i + 1:], 60)
            return (cut, rest, None, None, lambda t=t: tell(t), None)
        if k == "field":
            b = plain(self.val.get(r.name, u"")) or tr(u"None")
            return (a, b, None, None, lambda self=self, r=r: self.focus(r), None)
        b = plain(r.sub or u"")
        v = plain(r.value or u"")
        if r.sw is not None:
            v = tr(u"Off")
            if r.sw:
                v = tr(u"On")
        if v and b:
            b = v + u", " + b
        else:
            b = v or b
        if k in ("person", "card"):
            special = None
            if app.client.peer(r.key)["kind"] == "self" and k == "person":
                special = "saved"
            left = face(app, r.key, r.text, special, near, 0, r.tick or 0)
        elif r.on is not None:
            c = P["muted"]
            name = "roff"
            if r.on:
                name = "ron"
                c = P["accent"]
            left = symbol(name, c)
        elif r.icon:
            c = P["accent"]
            if r.red:
                c = P["red"]
            left = symbol(r.icon, c)
        return (a, b, left, right, act, hold)

    def touch(self, r):
        self.sure = 0
        r.act()

    # what the round button and the bar of the drawn page do

    def tool(self, act):
        self.sure = 1
        act()

    def options(self):
        out = []
        for t in [self.fab] + list(self.tools):
            if t is not None:
                out.append((tr(WORDS.get(t[0], u"Done")), lambda self=self, a=t[1]: self.tool(a)))
        if self.search:
            out.append((tr(u"Search"), self.start_find))
        out.append((tr(u"Back"), self.away))
        return out

    def away(self):
        self.sure = 1
        T.back(self.app)

    def saver(self):
        for t in [self.fab] + list(self.tools):
            if t is not None and t[0] == "done":
                return t[1]
        return None

    def filled(self):
        d = []
        for k in self.data.keys():
            if k not in ("fab", "step"):
                d.append((k, self.data[k]))
        d.sort()
        v = []
        for k in self.val.keys():
            if k != "find":
                v.append((k, self.val[k]))
        v.sort()
        return repr((d, v))

    def back(self):
        if not self.native:
            return T_PAGE.back(self)
        if self.find:
            self.stop_find()
            return 1
        go = self.saver()
        if go is None or self.sure or self.filled() == self.first or MODAL[0]:
            return 0
        MODAL[0] = 1
        try:
            yes = appuifw.query(tr(u"Save the changes?"), "query")
        finally:
            MODAL[0] = 0
        if yes:
            self.app.net.later(0, lambda self=self, go=go: self.tool(go))
            return 1
        return 0

    def edit(self, name, limit):
        if not self.native:
            T_PAGE.edit(self, name, limit)
            return
        label = self.title
        for r in self.rows:
            if r.kind == "field" and r.name == name:
                label = r.text
        if name == "find":
            label = tr(u"Search")
        t = ask(label, self.val.get(name, u""), limit)
        if self.app.view is not self:
            return
        if t is not None:
            self.sure = 0
            self.val[name] = t
        if name == "find":
            self.find = self.val.get("find", u"").strip() and 1 or None
            self.top_line = 0
        self.draw()


class Chats(Native, D.ChatList):
    """The chat list: folders are the phone's tabs, the side menu is the Options menu."""
    BASE = D.ChatList
    tabbed = 1

    def heading(self):
        if self.find is not None:
            return tr(u"Search") + u": " + self.find
        if self.archived:
            return tr(u"Archived chats")
        t = self.app.tabs()
        if 0 < self.tab < len(t):
            return t[self.tab][0]
        return u"RetroTele"

    def fill(self, b):
        names = None
        if self.find is None and not self.archived:
            names = map(lambda t: plain(t[0], 20) or tr(u"Folder"), self.app.tabs())
        if self.tab >= len(self.app.tabs()):
            self.tab = 0
        if names != TABS[0]:
            tabs(names, self.tab, self.tab_tap)
        self.empty = tr(u"No chats here")
        if self.app.busy:
            self.empty = self.app.busy
        Native.fill(self, b)

    def list_lines(self):
        out = []
        rows = self.rows_of(self.tab)
        for i in range(len(rows)):
            r = rows[i]
            near = self.is_near(i)
            l = r.get("_line")
            if near or l is None:
                l = self.line(r, near)
                r["_line"] = l
            out.append(l + (lambda self=self, i=i: self.touch_act(("row", i)),
                            lambda self=self, i=i: self.body_long(0, 0, ("row", i))))
        return out

    def line(self, r, near):
        app = self.app
        cl = app.client
        P = D.LIGHT
        if r.get("look"):
            return (plain(r["look"]), tr(u"Look up on Telegram"), symbol("search", P["accent"]), None)
        right = None
        if r.get("unread"):
            right = badge(unicode(str(r["unread"])), r.get("muted") or r.get("archived_row"))
        elif r.get("mark"):
            right = badge(u"  ")
        if r.get("archived_row"):
            return (tr(u"Archived chats"), plain(r["preview"]), symbol("archive", P["muted"]), right)
        key = r["key"]
        special = None
        name = cl.peer_name(key)
        if cl.peer(key)["kind"] == "self":
            special = "saved"
            name = tr(u"Saved Messages")
        if right is None and not r.get("contact_row"):
            if r.get("out") and r.get("read_out") is not None and not special:
                right = small(r["top"] <= r.get("read_out", 0) and "tick2" or "tick1", P["tick"])
            elif r.get("pinned"):
                right = small("pin", P["muted"])
            elif r.get("muted"):
                right = small("mute", P["muted"])
        t = to_u(r.get("preview", u""))
        draft = app.drafts.get(key)
        if draft:
            t = tr(u"Draft") + u": " + to_u(draft)
        elif cl.typing_text(key) is None and r.get("sender") and not special:
            t = to_u(r["sender"]) + u": " + t
        if r.get("time"):
            t = r["time"] + u"  " + t
        return (plain(name, 60), plain(t), face(app, key, to_u(name), special, near,
                                                r.get("online") and not special), right)

    def options(self):
        import tgsets
        app = self.app
        me = "u%d" % (app.client.me or 0)
        if self.find is not None:
            return [(tr(u"Search"), self.search), (tr(u"Back"), self.end_search)]
        out = [(tr(u"New message"), app.new_chat), (tr(u"Search"), self.search)]
        if app.upload is not None:
            out.append((tr(u"Cancel upload"), app.cancel_upload))
        if self.archived:
            return out + [(tr(u"Refresh"), app.refresh_all), (tr(u"Back"), self.close_archived)]
        return out + [
            (tr(u"Saved Messages"), lambda app=app, me=me: app.open_chat(me)),
            (tr(u"Chat folders"), self.pick_tab),
            (tr(u"Archived chats"), self.show_archived),
            (tr(u"New group"), lambda app=app: tgsets.new_group(app)),
            (tr(u"New channel"), lambda app=app: tgsets.new_channel(app)),
            (tr(u"Mark all read"), app.mark_tab_read),
            (tr(u"Refresh"), app.refresh_all),
            (tr(u"Settings"), app.settings),
            (tr(u"About"), app.about),
            (tr(u"Exit"), app.exit)]

    def pick_tab(self):
        items = []
        t = self.app.tabs()
        for i in range(len(t)):
            items.append((t[i][0], lambda self=self, i=i: self.go_tab(i)))
        self.open_pop(D.ListPop(tr(u"Chat folders"), items, self.tab))

    def tab_tap(self, i):
        self.app.net.later(0, lambda self=self, i=i: self.go_tab(i, 0))

    def go_tab(self, i, show=1):
        if self.app.view is not self or i == self.tab or not 0 <= i < len(self.app.tabs()):
            return
        self.tops[self.tab] = self.top_line
        self.tab = i
        self.cur = 0
        if show:
            tabs(TABS[0], i)
        self.jump(self.tops.get(i, 0))
        self.app.tab_changed(i)

    tops = {}

    def show(self):
        if self.was and not self.archived:
            self.top_line = self.tops.get("all", 0)
        self.was = self.archived
        Native.show(self)

    was = 0

    def jump(self, line):
        """Other rows from here on, line on top."""
        self.top_line = line
        self.span = (line, line + 9)
        self.draw()
        if self.native:
            BOX[1].look(line)

    def side(self, way):
        if self.find is not None or self.archived:
            Native.side(self, way)
        else:
            self.go_tab(self.tab + way)

    def end_near(self):
        if self.find is None and not self.archived:
            self.app.near_end(self.tab)

    def show_archived(self):
        if self.native:
            self.tops["all"] = self.top_line
            self.top_line = 0
            self.span = (0, 9)
            self.was = 1
        D.ChatList.show_archived(self)
        if self.native:
            BOX[1].look(0)

    def close_archived(self):
        self.was = 0
        D.ChatList.close_archived(self)
        if self.native:
            self.jump(self.tops.get("all", 0))

    def search(self):
        if not self.native:
            D.ChatList.search(self)
            return
        t = ask(tr(u"Search chats and contacts"), self.find or u"", 64)
        if not t or self.app.view is not self:
            return
        if self.find is None:
            self.tops["find"] = self.top_line
        self.find = t
        self.found = self.app.find_rows(t)
        tgui.right_key(self.end_search)
        self.jump(0)

    def end_search(self):
        was = self.find
        D.ChatList.end_search(self)
        if self.native and was is not None and self.app.view is self:
            if self.archived:
                tgui.right_key(self.close_archived)
            self.jump(self.tops.get("find", 0))


class Topics(Native, D.Topics):
    BASE = D.Topics

    def heading(self):
        return self.app.client.peer_name(self.key_)

    def rows(self):
        t = self.app.topic_rows
        if t and t[0].get("key") == self.key_:
            return t
        return []

    def list_lines(self):
        out = []
        self.empty = tr(u"Loading topics...")
        for r in self.rows():
            t = to_u(r["title"])
            right = None
            if r.get("unread"):
                right = badge(unicode(str(r["unread"])))
            out.append((plain(t), plain(r.get("preview") or u""), letters("u%d" % r["id"], t[:1]),
                        right, lambda self=self, r=r: self.app.open_topic(r), None))
        return out

    def options(self):
        app = self.app
        return [(tr(u"Refresh"), lambda app=app, k=self.key_: app.show_topics(k)),
                (tr(u"Back to chats"), app.back_to_chats)]


class Profile(Native, D.Profile):
    BASE = D.Profile
    SIGNS = {u"Mobile": "call", u"Username": "at", u"Link": "link", u"Members": "group",
             u"Subscribers": "group", u"Notifications": "bell"}

    def heading(self):
        return tr(u"View profile")

    def options(self):
        return appuifw.app.menu           # retrotele.profile_menu made it

    def list_lines(self):
        app = self.app
        cl = app.client
        key = self.key_
        P = D.LIGHT
        name = cl.peer_name(key)
        special = None
        if cl.peer(key)["kind"] == "self":
            special = "saved"
            name = tr(u"Saved Messages")
        out = [(plain(name, 60), plain(cl.status_text(key)), face(app, key, to_u(name), special),
                None, app.back_to_chat, None)]
        signs = {}
        for k in self.SIGNS.keys():
            signs[tr(k)] = self.SIGNS[k]
        for label, value in self.rows():
            if not label:
                out.append((plain(value), u"", None, None, None, None))
                continue
            out.append((plain(label), plain(value), symbol(signs.get(label, "info"), P["muted"]), None,
                        lambda self=self, v=value: self.value_tap(v), None))
        known = {}
        for t, ic in D.ICONS:
            known[tr(t)] = ic
        for label, act in appuifw.app.menu:
            if label == tr(u"Back"):
                continue
            ic = known.get(label, "call")
            c = P["accent"]
            if ic in ("del", "exit", "block"):
                c = P["red"]
            out.append((plain(label), u"", symbol(ic, c), None, act, None))
        return out

    def value_tap(self, value):
        """All of it, and the way to copy it."""
        self.open_pop(D.ListPop(plain(value, 60), [
            (tr(u"Copy text"), lambda self=self, v=value: self.app.put_clipboard(v)),
            (tr(u"Read full message"), lambda v=value: tell(v))]))


# ---------------------------------------------------------------- the file list

def files(view):
    """The file picker (filepick.py) in the phone's list."""
    base = view.__class__

    class Files(Native, base):
        BASE = base
        KIND = {"drive": "disk", "dir": "folder", "file": "file"}

        def heading(self):
            if self.marks:
                return tr(u"%d selected") % len(self.marks)
            return self.title()

        def show(self):
            Native.show(self)
            if self.native:
                tgui.right_key(self.up)

        def options(self):
            self.set_menu()
            return appuifw.app.menu

        def toast_msg(self, t):
            if self.native:
                self.app.show_toast(self.title(), t)
            else:
                base.toast_msg(self, t)

        def enter(self, path, select=u""):
            ok = base.enter(self, path, select)
            if ok and self.native:
                self.top_line = 0
                for i in range(len(self.entries)):
                    if select and self.entries[i][2] == select:
                        self.top_line = max(i - 2, 0)
                BOX[1].look(self.top_line)
            return ok

        def list_lines(self):
            import fileinfo
            import filepick
            out = []
            self.empty = tr(u"Empty folder")
            P = D.LIGHT
            for i in range(len(self.entries)):
                kind, name, full = self.entries[i]
                right = None
                sub = u""
                if kind == "file":
                    if self.is_near(i):
                        size, when = self.stat(full)
                        sub = fileinfo.human_size(size) + u"  " + filepick.fmt_date(when)
                    if self.marks.has_key(full):
                        right = small("check", P["green"])
                elif kind == "dir":
                    sub = tr(u"Folder")
                else:
                    name = name.upper()
                    sub = filepick.drive_label(name)
                    if self.free.has_key(name):
                        sub = sub + u" " + tr(u"%s free") % fileinfo.human_size(self.free[name])
                out.append((plain(name), plain(sub), symbol(self.KIND.get(kind, "disk"), P["accent"]),
                            right, lambda self=self, i=i: self.tap(i), None))
            return out

        def tap(self, i):
            self.cur = i
            self.open_cur()

    view.__class__ = Files
    return view


def install():
    """After tgdroid.install()."""
    D.View.open_pop = open_pop
    D.TABS_AWAY[0] = tabs_away
    T.Page = Page
    D.Topics = Topics
    tgui.ChatListView = Chats
    tgui.ProfileView = Profile
