# tgask.py - yes/no questions and "pick one" lists as the phone's own pop-ups, over the drawn
# Telegram screens. Everything else stays drawn (tgdroid.py). Touch phones only.
# Python 2.2 syntax like the rest of the app.

import appuifw
import tgdroid as D
import tgpages as T
from lang import tr
from tgui import to_u, prep

MODAL = [0]              # 1 while a question waits: a second one inside it ends the app
SMILES = {0x1F602: u":'D", 0x1F600: u":D", 0x1F601: u":D", 0x1F603: u":D", 0x1F604: u":D",
          0x1F605: u":D", 0x1F606: u"xD", 0x1F923: u":'D", 0x1F60A: u":)", 0x1F642: u":)",
          0x1F609: u";)", 0x1F61C: u";P", 0x1F61B: u":P", 0x1F60B: u":P", 0x1F618: u":*",
          0x1F617: u":*", 0x1F60D: u"<3", 0x1F970: u"<3", 0x2764: u"<3", 0x1F44D: u"(y)",
          0x1F44E: u"(n)", 0x1F622: u":'(", 0x1F62D: u":'(", 0x1F641: u":(", 0x2639: u":(",
          0x1F614: u":(", 0x1F61E: u":(", 0x1F62E: u":O", 0x1F632: u":O", 0x1F60E: u"8)",
          0x1F620: u">:(", 0x1F621: u">:("}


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


def menu(names, label=u"", old=appuifw.popup_menu):
    """appuifw.popup_menu where one tap is enough."""
    try:
        import tgbox
        i = tgbox.menu(label or u"", list(names))
    except:
        return old(names, label or u"")
    if i < 0:
        return None
    return i


def text(title, t=u"", limit=1024):
    """The phone's own text question with several lines; None when it was cancelled."""
    try:
        import tgbox
        t = tgbox.ask(to_u(title), to_u(t).replace(u"\n", u"\u2029"), limit)
    except:
        t = appuifw.query(title, "text", t)
    if t is None:
        return None
    return t.replace(u"\u2029", u"\n").replace(u"\u2028", u"\n").strip()[:limit]


def choose(p):
    """Shows a question or list and waits; the action chosen, or None."""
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
    for i in range(len(p.items)):
        t = plain(p.items[i][0], 60) or u" "
        if i == p.on:
            t = u"\u2022 " + t
        names.append(t)
    i = appuifw.popup_menu(names, plain(p.title, 60))
    if i is None:
        return None
    return p.items[i][1]


def run_pop(v, p):
    if v.app.view is not v:
        return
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


def open_pop(self, p, follow=0, old=D.View.open_pop):
    """In place of View.open_pop."""
    if isinstance(p, T.Ask) or isinstance(p, D.ListPop) and len(p.items) <= 40:
        # never inside a redraw or a socket's answer: a wait there ends the app
        self.app.net.later(0, lambda self=self, p=p: run_pop(self, p))
        return
    old(self, p, follow)


def install():
    """After tgdroid.install()."""
    D.View.open_pop = open_pop
    appuifw.popup_menu = menu
