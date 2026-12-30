# stickers.py - stickers like in Telegram for Android: pictures that move in the chat, the panel
# behind the smiley, packs to look at, add and remove. Touch phones with a graphics chip only;
# elsewhere a sticker is its emoji. Python 2.2 syntax.
#
# tgstick.exe (native/tgstick) turns the files Telegram sends into pictures for the chip, in a
# process of its own; here are the queues before it, the files on the disk and the screens.

import os
import time
import e32
import tgui
import glview
import tgdroid as D
import tgpages as T
import tgsets
from lang import tr
from tgui import to_u, fit

BIG = 176               # px of the longer side in a chat
SMALL = 96              # in the panel, and until the big one is there
KEEP = 40000000         # bytes of ready stickers kept on the disk
WHITE = 0xFFFFFF


class Shop:
    """All stickers of the run: files, textures, packs."""
    KEPT = {1: 16, 0: 110}         # textures: big ones, small ones
    if glview.SMALL[0]:
        KEPT = {1: 8, 0: 50}

    def __init__(self, app):
        self.app = app
        self.dir = app.media.folder + "stickers\\"
        self.have = None           # names of the files that are ready
        self.tex = {}              # name -> [glview.Tex, w, h, turn it was used in]
        self.bad = {}
        self.want = {}             # name -> [info, big, turn, number in it]
        self.loads = {}
        self.jobs = {}             # name -> 1 once tgstick.exe has begun it
        self.n = 0
        self.began = 0.0
        self.moved = 0.0           # when a job last came to an end
        self.armed = 0
        self.dirty = 0
        self.made = (0, 0)
        self.lists = {}            # pack id, "Recent", "Faved" -> stickers; None while loading
        self.asks = []             # packs whose first sticker is needed
        glview.STAGE.trims.append(self.trim)

    # ------------------------------------------------ files

    def look(self):
        self.have = {}
        try:
            if not os.path.isdir(self.dir):
                os.mkdir(self.dir)
            names = os.listdir(self.dir)
        except:
            names = []
        old = []
        for n in names:
            if n[-4:] == ".stk":
                self.have[n[:-4]] = 1
                old.append(n)
            elif n[-4:] == ".bad":
                self.bad[n[:-8]] = 1
            elif n != "tgstick.log":            # left from a run that ended in the middle
                try:
                    os.remove(self.dir + n)
                except:
                    pass
        self.app.net.later(20, lambda self=self, old=old: self.weigh(old, []))

    def weigh(self, names, sizes):
        """A few files at a time: how big they are together; the oldest go."""
        for n in names[:20]:
            try:
                s = os.stat(self.dir + n)
                sizes.append((s[8], s[6], n))
            except:
                pass
        if len(names) > 20:
            self.app.net.later(0.2, lambda self=self, a=names[20:], b=sizes: self.weigh(a, b))
            return
        sizes.sort()
        total = 0
        for t, size, n in sizes:
            total = total + size
        for t, size, n in sizes:
            if total <= KEEP:
                return
            total = total - size
            try:
                os.remove(self.dir + n)
                del self.have[n[:-4]]
            except:
                pass

    def files(self):
        """For Clear cache."""
        out = []
        try:
            for n in os.listdir(self.dir):
                out.append(self.dir + n)
        except:
            pass
        return out

    def forget(self):
        """The cache was cleared."""
        self.have = None
        self.bad = {}
        self.jobs = {}
        self.want = {}
        for p in self.app.sticker_sets or []:
            c = p.get("cover")
            if c is not None and not c.has_key("loc"):      # it was known by its file only
                p["cover"] = None

    # ------------------------------------------------ pictures

    def picture(self, info, big, fetch=1):
        """[Tex, w, h, turn] or None while there is none yet; asks for it."""
        S = glview.STAGE
        if S.lib is None:
            return None
        name = info["id"] + (big and "b" or "s")
        e = self.tex.get(name)
        if e is not None:
            e[3] = S.turn
            return e
        if self.have is None:
            self.look()
        if self.bad.has_key(name):
            return None
        if self.have.has_key(name):
            most = 4
            if S.moving():
                most = S.slide is None
            if self.made[0] != S.turn:
                self.made = (S.turn, 0)
            if self.made[1] >= most:
                self.changed()                  # the rest in the next picture: they take time
                return None
            self.made = (S.turn, self.made[1] + 1)
            try:
                n, w, h, frames = S.make(S.lib.sticker, to_u(self.dir + name + ".stk"))
            except:
                del self.have[name]
                self.bad[name] = 1
                self.app.log("sticker " + name + ": cannot show")
                return None
            e = [glview.Tex(S.lib, n, (w, h)), w, h, S.turn]
            self.tex[name] = e
            self.drop_old(name[-1])
            return e
        if fetch and not self.loads.has_key(name) and not self.jobs.has_key(name):
            self.n = self.n + 1
            self.want[name] = [info, big, S.turn, self.n]
            self.arm(0.05)
        return None

    def trim(self):
        for k in self.tex.keys():
            if self.tex[k][3] < glview.STAGE.turn - 1:
                del self.tex[k]

    def drop_old(self, kind):
        ages = []
        for k in self.tex.keys():
            if k[-1] == kind:
                ages.append((self.tex[k][3], k))
        n = len(ages) - self.KEPT[kind == "b"]
        if n > 0:
            ages.sort()
            for t, k in ages[:n]:
                if t < glview.STAGE.turn - 1:
                    del self.tex[k]

    def arm(self, secs):
        if not self.armed:
            self.armed = 1
            self.app.net.later(secs, self.work)

    def last(self):
        """In a chat stickers come after everything else: 1 while others still load. Where nothing
        moves for 10 s they go on."""
        a = self.app
        v = a.view
        busy = 0
        if a.screen == "chat" and getattr(v, "pop", None) is None:
            busy = a.loading_older or a.media.jobs or a.media.running or a.avatars.queue
            for d in a.client.coming:
                if not d.get("sticker") and not d.get("stop"):
                    busy = 1
        now = time.time()
        if not busy:
            self.since = 0
            return 0
        if not self.since:
            self.since = now
        return now - max(self.since, a.client.came) < 10

    since = 0

    def work(self):
        self.armed = 0
        if glview.STAGE.moving():
            self.arm(0.15)
            return
        if self.jobs:
            self.check()
        if self.want and self.last():
            self.arm(0.3)
            return
        while self.want and len(self.loads) < 3:
            best = None                         # what was painted last, from its top
            for k in self.want.keys():
                q = self.want[k]
                a = (-q[2], q[3], k)
                if best is None or a < best:
                    best = a
            k = best[2]
            info, big = self.want[k][:2]
            del self.want[k]
            self.fetch(k, info, big)
        if self.jobs:
            self.arm(0.25)

    def fetch(self, name, info, big):
        src = info
        if not big and info.get("thumb") is not None:
            src = info["thumb"]
        raw = self.dir + name + ".raw"
        still = info["still"] or not big

        def ok(path, self=self, name=name, big=big, still=still):
            if self.loads.has_key(name):
                del self.loads[name]
            self.order(name, path, big, still)

        def fail(e, self=self, name=name):
            if self.loads.has_key(name):
                del self.loads[name]
            self.bad[name] = 1
            self.app.log("sticker %s: %s" % (name, e))
            if str(e).find("FILE_REFERENCE") >= 0:
                self.lists = {}                 # asked again when the panel opens
            self.arm(0.1)
        self.loads[name] = 1
        self.app.client.download(src, raw, ok, fail)["sticker"] = 1

    # ------------------------------------------------ tgstick.exe

    def again(self, a):
        if self.loads.has_key(a[0]):
            del self.loads[a[0]]
        self.order(*a)

    def order(self, name, raw, big, still, tries=2):
        size = SMALL
        if big:
            size = BIG
        job = self.dir + name + ".job"
        try:
            f = open(job + "w", "wb")           # seen only when it is whole
            f.write("%s\n%s\n%d\n%d\n" % (raw, self.dir + name + ".stk", size, still and 1 or 0))
            f.close()
            if os.path.exists(job):
                os.remove(job)
            os.rename(job + "w", job)
        except:
            import sys
            self.app.log("sticker %s: cannot write: %s" % (name, sys.exc_info()[1]))
            if tries:                   # the phone can hold a file for a moment
                self.loads[name] = 1
                self.app.net.later(1, lambda self=self, a=(name, raw, big, still, tries - 1):
                                   self.again(a))
            else:
                self.bad[name] = 1
            return
        if not self.jobs:
            self.moved = time.time()
        self.jobs[name] = 0
        self.start(0)
        self.arm(0.2)

    def start(self, wait):
        """One is enough: a second one ends at once. It ends by itself when there is no work."""
        now = time.time()
        if now - self.began < wait or (not wait and now - self.began < 2):
            return
        self.began = now
        try:
            e32.start_exe(u"tgstick.exe", to_u(self.dir))
        except:
            import sys
            self.app.log("tgstick: " + str(sys.exc_info()[1]))

    def check(self):
        now = time.time()
        busy = []
        for k in self.jobs.keys():
            out = self.dir + k + ".stk"
            if os.path.exists(out + ".bad"):
                try:
                    f = open(out + ".bad", "rb")
                    t = f.read().strip()
                    f.close()
                except:
                    continue                    # it writes it now
                if t == "-99" or not t:         # it is at it, or it died there
                    if not self.jobs[k]:
                        self.jobs[k] = now
                    busy.append((self.jobs[k], k))
                else:
                    self.over(k, 0, t)
            elif os.path.exists(out):
                self.over(k, 1)
        busy.sort()
        if busy and self.moved > busy[-1][0] + 1.5:
            busy.append(None)                   # another one was done since: it is not at it
        for t, k in busy[:-1]:                  # one after the other: these are not going on
            self.over(k, 0, "ended the program")
        busy = busy[-1:]
        if busy == [None]:
            busy = []
        if busy:
            if now - self.moved > 240:
                self.over(busy[0][1], 0, "takes too long")
            self.start(10)
        elif self.jobs:
            self.start(4)
            if now - self.moved > 60:
                for k in self.jobs.keys():
                    self.over(k, 0, "tgstick.exe does not run")

    def over(self, name, ok, why=""):
        if self.jobs.has_key(name):
            del self.jobs[name]
        self.moved = time.time()
        try:
            os.remove(self.dir + name + ".raw")
        except:
            pass
        if ok:
            self.have[name] = 1
            self.changed()
        else:
            self.bad[name] = 1
            self.app.log("sticker %s: %s" % (name, why))

    def changed(self):
        """Something new to show: paint, but not for each one."""
        if self.dirty:
            return
        self.dirty = 1

        def go(self=self):
            self.dirty = 0
            v = self.app.view
            if glview.STAGE.moving():
                self.changed()
            elif isinstance(v, D.View) and v.on_chip():
                v.render()                      # the page below a menu: when that closes
        self.app.net.later(0.12, go)

    # ------------------------------------------------ drawing

    def paint(self, g, info, x, y, box, big, fetch=1, bg=None):
        """In the middle of a square. Until the big one is there the small one, then its emoji."""
        e = self.picture(info, big, fetch)
        if e is None and big and info.get("thumb") is not None:
            e = self.picture(info, 0, fetch)
        if e is None:
            s = D.prep(info["emoji"])[:1]
            k = -1
            if s:
                k = ord(s) - D.SENT
            if 0 <= k <= tgui.SENT_END - D.SENT:
                d = 44
                if box < 60:
                    d = 20
                D.emoji(g, x + (box - d) / 2, y + (box - d) / 2, k, d)
            return
        t, w, h = e[:3]
        m = float(max(w, h, 1))
        w = int(w * box / m)
        h = int(h * box / m)
        g.whole(t, x + (box - w) / 2, y + (box - h) / 2, w, h)

    def cover(self, g, pack, x, y, box):
        """The picture of a pack: its own, or its first sticker."""
        c = pack.get("cover")
        if c is None:
            first = self.lists.get(pack["id"])
            if first:
                c = first[0]
                pack["cover"] = c
            else:
                k = "p%ds" % pack["id"]
                if self.have is None:
                    self.look()
                if self.have.has_key(k):        # from an earlier run
                    c = pack["cover"] = {"id": k[:-1], "emoji": "", "thumb": None, "still": 1}
                elif not self.lists.has_key(pack["id"]) and not (pack in self.asks):
                    self.asks.append(pack)
                    if len(self.asks) == 1:
                        self.app.net.later(0.4, self.ask)
        if c is None:
            D.icon(g, "sticker", x + box / 2, y + box / 2, D.pal()["grey"])
            return
        if c["id"][:1] != "p":                  # under the name of the pack, for the next run
            c = c.copy()
            c["id"] = "p%d" % pack["id"]
            pack["cover"] = c
        self.paint(g, c, x, y, box, 0)

    def ask(self):
        """One pack after the other: reading an answer takes a while."""
        if not self.asks:
            return
        if glview.STAGE.moving():
            self.app.net.later(0.3, self.ask)
            return
        pack = self.asks[0]

        def next(x, self=self, pack=pack):
            if pack in self.asks:
                self.asks.remove(pack)
            self.app.net.later(0.3, self.ask)
        self.load(pack, next)

    # ------------------------------------------------ packs

    def load(self, pack, then=None):
        """Stickers of a pack, or of "Recent" and "Faved"; self.lists has them afterwards."""
        k = pack
        if type(pack) is type({}):
            k = pack["id"]
        self.lists[k] = None

        def ok(got, self=self, k=k, then=then):
            self.lists[k] = got
            self.changed()
            if then is not None:
                then(got)

        def fail(e, self=self, k=k, then=then):
            self.lists[k] = []
            self.app.log("sticker pack: " + str(e))
            self.changed()
            if then is not None:
                then([])
        if k is pack:
            self.app.client.some_stickers(pack, ok, fail)
        else:
            self.app.client.get_sticker_set(pack, ok, fail)

    def packs(self):
        """The installed ones, None while they load."""
        app = self.app
        if app.sticker_sets is None and not self.lists.has_key("sets"):
            self.lists["sets"] = None

            def ok(sets, self=self, app=app):
                app.sticker_sets = sets
                del self.lists["sets"]
                self.changed()
                if app.screen == "page":
                    app.redraw()

            def fail(e, self=self, app=app):
                app.load_failed(e)

                def again(self=self):
                    if self.lists.has_key("sets"):
                        del self.lists["sets"]
                app.net.later(5, again)
            app.client.get_sticker_sets(ok, fail)
        return app.sticker_sets

    def stale(self, what):
        """Telegram says that something changed, here or on another device."""
        if what == "sets":
            self.app.sticker_sets = None
        for k in ("Recent", "Faved"):
            if what == k and self.lists.get(k) is not None:
                del self.lists[k]

    def installed(self, pack):
        for p in self.packs() or []:
            if p["id"] == pack["id"]:
                return 1
        return 0

    def used(self, st):
        """It was sent: first among the recent ones."""
        old = self.lists.get("Recent")
        if old is not None:
            self.lists["Recent"] = [st] + filter(lambda s, st=st: s["id"] != st["id"], old)

    def is_faved(self, st):
        for s in self.lists.get("Faved") or []:
            if s["id"] == st["id"]:
                return 1
        return 0

    def fave(self, st):
        app = self.app
        on = not self.is_faved(st)
        old = self.lists.get("Faved") or []

        def ok(res, self=self, st=st, on=on, old=old):
            new = filter(lambda s, st=st: s["id"] != st["id"], old)
            if on:
                new.insert(0, st)
            self.lists["Faved"] = new
            text = tr(u"Removed from favourites")
            if on:
                text = tr(u"Added to favourites")
            self.app.show_toast(tr(u"Stickers"), text)
        app.client.fave_sticker(st, on, ok, app.load_failed)

    def install(self, pack, on):
        app = self.app

        def ok(res, self=self, pack=pack, on=on):
            app = self.app
            app.sticker_sets = filter(lambda p, k=pack["id"]: p["id"] != k, app.sticker_sets or [])
            pack["on"] = on
            if on:
                app.sticker_sets.insert(0, pack)
            text = tr(u"Stickers removed")
            if on:
                text = tr(u"Stickers added")
            app.show_toast(to_u(pack["title"]), text)
            app.redraw()
        app.client.install_pack(pack, on, ok, app.load_failed)

    def archive(self, pack):
        def ok(res, self=self, pack=pack):
            app = self.app
            app.sticker_sets = filter(lambda p, k=pack["id"]: p["id"] != k, app.sticker_sets or [])
            app.redraw()
        self.app.client.archive_pack(pack, ok, self.app.load_failed)

    def move(self, pack, by):
        packs = self.app.sticker_sets
        i = packs.index(pack)
        packs.remove(pack)
        packs.insert(max(i + by, 0), pack)
        self.app.redraw()
        self.app.client.order_packs(map(lambda p: p["id"], packs), lambda res: None,
                                    self.app.load_failed)

    # ------------------------------------------------ opening

    def open_pack(self, where):
        """The sheet of a pack; where: a pack, or the "set" of a sticker."""
        app = self.app
        box = PackPop(self)
        app.view.open_pop(box)

        def whole(p, box=box):
            box.pack = p

        def ok(got, self=self, box=box):
            box.list = got
            if box.pack is not None:
                self.lists[box.pack["id"]] = got
            self.changed()

        def fail(e, app=app, box=box):
            if app.view.pop is box:
                app.view.close_pop()
            app.load_failed(e)
        app.client.get_sticker_set(where, ok, fail, whole)


# ---------------------------------------------------------------- sheets

def nothing():
    pass


class Cells(D.Pop):
    """Rows of stickers, five on an upright screen, with a head above them."""
    ENTER = "up"
    N = 5
    CELL = 72

    def __init__(self, shop):
        self.shop = shop

    def cells(self, v, g, w, top, end, rows, tap):
        """rows: stickers. Cut to top..end; follows self.off."""
        self.N = max(5, w / self.CELL)
        n = (len(rows) + self.N - 1) / self.N
        S = self.CELL
        self.max_off = max(n * S + 8 - (end - top), 0)
        self.off = max(0, min(self.off, self.max_off))
        one = glview.ONE
        up = ((1, glview.POP, -400.0), (1, one, 400.0))
        g.moving((0, top, w, end), up)
        i = (self.off / S) * self.N
        while i < len(rows):
            x = (i % self.N) * S
            y = top + 4 + (i / self.N) * S - self.off
            if y >= end:
                break
            st = rows[i]
            a = D.Tap((self, "s", st["id"]), lambda tap=tap, st=st: tap(st))
            a.st = st
            if v.pressed(a):
                D.veil(g, x + 2, y + 2, x + S - 2, y + S - 2, 8, D.pal()["press"], 22)
            self.shop.paint(g, st, x + 5, y + 5, S - 10, 0)
            v.hit(x, max(y, top), x + S, min(y + S, end), a)
            i = i + 1
        g.moving((0, 0, w, g.size[1]), up)

    def hold(self, v, x, y, a):
        st = getattr(a, "st", None)
        if st is not None:
            v.open_pop(Look(self.shop, st, v))


class Panel(Cells):
    """What the smiley opens: emoji and stickers."""
    PACK = 50              # px of a pack in the strip

    def __init__(self, shop, emoji, tab):
        Cells.__init__(self, shop)
        self.emoji = emoji         # [(number, callback)]
        self.tab = tab
        self.side = 0              # px the strip is moved
        self.max_side = 0
        self.at = None             # "Recent", "Faved" or a pack

    def opened(self, v):
        shop = self.shop
        for k in ("Recent", "Faved"):
            if not shop.lists.has_key(k):
                shop.load(k)
        shop.packs()

    def show(self, v, tab):
        self.shop.app.cfg.set("smiley", tab)
        self.tab = tab
        self.off = 0
        v.render()

    def go(self, v, at):
        self.at = at
        self.off = 0
        v.render()

    def leave(self, v, act):
        v.close_pop()
        act()

    def paint(self, v, g, w, h):
        P = D.pal()
        y0 = h - min(374, h - 40)
        D.rr(g, 0, y0, w, h + 20, 14, P["menu"])
        v.hit(0, y0, w, h, nothing)
        low = h - 46
        if self.tab == "emoji":
            self.smileys(v, g, w, y0 + 8, low)
        else:
            self.strip(v, g, w, y0)
            self.page(v, g, w, y0 + 48, low)
        g.rectangle((0, low, w, h), fill=P["menu"])
        g.rectangle((0, low, w, low + 1), fill=P["line"])
        app = self.shop.app
        for x, name, act in ((26, "search", lambda app=app: trending(app, 1)),
                             (w - 26, "gear", lambda app=app: settings(app))):
            if self.tab == "emoji":
                break
            t = D.Tap((self, name), lambda self=self, v=v, act=act: self.leave(v, act))
            D.icon(g, name, x, low + 24, P["icon"])
            v.hit(x - 26, low, x + 26, h, t)
        x = w / 2 - 105
        for tab, label in (("emoji", tr(u"Emoji")), ("stickers", tr(u"Stickers"))):
            c = P["grey"]
            if tab == self.tab:
                c = P["link"]
                D.veil(g, x + 2, low + 8, x + 103, low + 40, 16, P["link"], 36)
            D.centred(g, x, x + 105, low + 30, fit(g, label, "name", 96), c, "name")
            v.hit(x, low, x + 105, h, D.Tap((self, tab), lambda self=self, v=v, tab=tab:
                                            self.show(v, tab)))
            x = x + 105

    def smileys(self, v, g, w, top, end):
        N = w / 50
        n = (len(self.emoji) + N - 1) / N
        self.max_off = max(n * 50 + 8 - (end - top), 0)
        self.off = max(0, min(self.off, self.max_off))
        up = ((1, glview.POP, -400.0), (1, glview.ONE, 400.0))
        g.moving((0, top, w, end), up)
        i = (self.off / 50) * N
        while i < len(self.emoji):
            x = 5 + (i % N) * 50
            y = top + (i / N) * 50 - self.off
            if y >= end:
                break
            k, act = self.emoji[i]
            D.emoji(g, x + 3, y + 3, k, 44)
            v.hit(x, max(y, top), x + 50, min(y + 50, end), lambda v=v, act=act: v.choose(act))
            i = i + 1
        g.moving((0, 0, w, g.size[1]), up)

    def strip(self, v, g, w, y):
        """Recent, favourites, the packs."""
        P = D.pal()
        S = self.PACK
        packs = self.shop.packs() or []
        self.max_side = max((len(packs) + 3) * S - w, 0)
        self.side = max(0, min(self.side, self.max_side))
        if self.at is None:
            self.at = "Recent"
            if self.shop.lists.get("Recent") == [] and packs:
                self.at = packs[0]
        up = ((1, glview.POP, -400.0), (1, glview.ONE, 400.0))
        g.moving((0, y, w, y + 48), up)
        rows = ["Recent", "Faved"] + packs + ["add"]
        for i in range(len(rows)):
            x = i * S - self.side
            if x <= -S or x >= w:
                continue
            r = rows[i]
            act = lambda self=self, v=v, r=r: self.go(v, r)
            if r == self.at:
                D.veil(g, x + 5, y + 4, x + S - 5, y + 44, 8, P["press"], 30)
            if type(r) is type({}):
                self.shop.cover(g, r, x + 9, y + 8, 32)
            elif r == "add":
                app = self.shop.app
                act = lambda self=self, v=v, app=app: self.leave(v, lambda app=app: trending(app))
                D.icon(g, "plus", x + S / 2, y + 24, P["icon"])
            else:
                D.icon(g, r == "Recent" and "history" or "star", x + S / 2, y + 24, P["icon"])
            key = r
            if type(r) is type({}):
                key = r["id"]
            v.hit(max(x, 0), y, min(x + S, w), y + 48, D.Tap((self, "p", key), act))
        g.moving((0, 0, w, g.size[1]), up)
        g.rectangle((0, y + 47, w, y + 48), fill=P["line"])

    def page(self, v, g, w, top, end):
        P = D.pal()
        shop = self.shop
        at = self.at
        k = at
        if type(at) is type({}):
            k = at["id"]
        rows = shop.lists.get(k)
        if rows is None and not shop.lists.has_key(k):
            shop.load(at)
        if rows:
            self.cells(v, g, w, top, end, rows, lambda st, self=self, v=v: self.send(v, st))
            return
        self.max_off = 0
        text = tr(u"Loading stickers...")
        if rows is not None:
            text = tr(u"No stickers here yet.")
            if at == "Recent":
                text = tr(u"Stickers you send show up here.")
            elif at == "Faved":
                text = tr(u"Hold a sticker to add it to your favourites.")
        D.centred(g, 0, w, (top + end) / 2, fit(g, text, "small", w - 20), P["grey"], "small")

    def send(self, v, st):
        v.close_pop()
        self.shop.app.send_sticker(st)

    def sideways(self, v, x0, y0, d):
        """The strip follows the finger."""
        if self.tab == "stickers" and y0 < v.size()[1] - 300:
            self.side = int(max(0, min(self.side + d, self.max_side)))


class PackPop(Cells):
    """One pack: its stickers, Add or Remove."""
    pack = None
    list = None

    def paint(self, v, g, w, h):
        P = D.pal()
        rows = self.list or []
        n = max((len(rows) + self.N - 1) / self.N, 2)
        y0 = h - min(n * self.CELL + 8 + 52 + 64, h - 60, 400)
        D.rr(g, 0, y0, w, h + 20, 14, P["menu"])
        v.hit(0, y0, w, h, nothing)
        if self.list is None:
            D.centred(g, 0, w, (y0 + h) / 2, tr(u"Loading stickers..."), P["grey"], "small")
            return
        p = self.pack
        title = tr(u"Stickers")
        if p is not None:
            title = to_u(p["title"])
            if p["name"]:
                D.icon(g, "link", w - 30, y0 + 26, P["icon"])
                v.hit(w - 56, y0, w, y0 + 50, lambda self=self, v=v: v.choose(
                    lambda self=self: self.shop.app.put_clipboard(
                        u"https://t.me/addstickers/" + to_u(self.pack["name"]))))
        D.txt(g, 18, y0 + 33, fit(g, title, "head", w - 80), P["text"], "head")
        low = h
        if p is not None:
            low = h - 64
        self.cells(v, g, w, y0 + 50, low, rows, lambda st, self=self, v=v: v.open_pop(
            Look(self.shop, st, v, 0)))
        if p is None:
            return
        on = self.shop.installed(p)
        colour = P["accent"]
        label = tr(u"Add stickers") + u" (%d)" % len(rows)
        if on:
            colour = P["red"]
            label = tr(u"Remove stickers")
        v.button(g, 18, h - 54, w - 18, h - 10, fit(g, label, "name", w - 60), colour,
                 D.Tap((self, "do", on), lambda self=self, v=v, on=on: v.choose(
                     lambda self=self, on=on: self.shop.install(self.pack, not on))))


class Look(D.Menu):
    """A sticker big, and what can be done with it."""
    DIM = 170

    def __init__(self, shop, st, v, pack=1):
        self.shop = shop
        self.st = st
        app = shop.app
        items = []
        if isinstance(v, D.Chat) and app.client.can_write(v.key_):
            items.append((tr(u"Send"), lambda app=app, st=st: app.send_sticker(st)))
        items = items + sticker_lines(shop, st, pack)
        D.Menu.__init__(self, items, (180, 380))

    def paint(self, v, g, w, h):
        D.Menu.paint(self, v, g, w, h)
        room = min(max(6, h - len(self.items) * self.ROW - 18), 340)
        s = min(room - 40, BIG * 5 / 4)
        if s > 60:
            self.shop.paint(g, self.st, (w - s) / 2, (room - s) / 2, s, 1)


def sticker_lines(shop, st, pack=1):
    """For the menu of a sticker: [(label, action)]."""
    if not shop.lists.has_key("Faved"):
        shop.load("Faved")
    label = tr(u"Add to favourites")
    if shop.is_faved(st):
        label = tr(u"Remove from favourites")
    items = [(label, lambda shop=shop, st=st: shop.fave(st))]
    if pack and st.get("set") is not None:
        items.append((tr(u"View sticker pack"), lambda shop=shop, st=st: shop.open_pack(st["set"])))
    return items


# ---------------------------------------------------------------- pages

def pack_row(app, p, act, **k):
    n = tr(u"%d stickers") % p["count"]
    r = T.row(to_u(p["title"]), act, sub=n, **k)
    r.pic = lambda g, x, y, s, shop=app.shop(), p=p: shop.cover(g, p, x, y, s)
    return r


def other_packs(app, page, what, q=""):
    """Fills page.data[what]."""
    if not page.data.has_key(what):
        page.data[what] = None

        def ok(got, page=page, what=what):
            page.data[what] = got
            if page.app.view is page:
                page.draw()

        def fail(e, page=page, what=what):
            page.data[what] = []
            page.app.load_failed(e)
            page.app.redraw()
        app.client.other_packs(what[:4] == "find" and "find" or what, ok, fail, q)
    return page.data[what]


def trending(app, find=0):
    """Packs to add; the search looks through all of Telegram."""
    shop = app.shop()

    def build(page, shop=shop):
        app = page.app
        q = page.query()
        what = "trending"
        if q:
            what = "find" + q.encode("utf-8")
            if len(q) < 2:
                return []
            if not page.data.has_key(what):
                page.empty = tr(u"Searching...")

                def go(page=page, q=q, what=what):          # when the typing rests
                    if page.query() == q and page.app.view is page:
                        other_packs(page.app, page, what, q.encode("utf-8"))
                app.net.later(0.6, go)
                return []
        got = other_packs(app, page, what)
        page.empty = tr(u"Loading stickers...")
        if got is not None:
            page.empty = tr(u"No results")
        rows = []
        for p in got or []:
            k = {}
            if shop.installed(p):
                k["value"] = tr(u"Added")
            rows.append(pack_row(app, p, lambda shop=shop, p=p: shop.open_pack(p), **k))
        return rows
    page = T.Page(app, tr(u"Trending stickers"), build, search=1)
    T.push(app, page)
    if find:
        app.net.later(0.35, page.start_find)


def archived(app):
    def build(page, shop=app.shop()):
        got = other_packs(page.app, page, "archived")
        page.empty = tr(u"Loading stickers...")
        if got is not None:
            page.empty = tr(u"No archived stickers")
        rows = []
        for p in got or []:
            if not shop.installed(p):
                rows.append(pack_row(page.app, p, lambda shop=shop, p=p: shop.open_pack(p)))
        return rows
    T.push(app, T.Page(app, tr(u"Archived stickers"), build))


def settings(app):
    def build(page, shop=app.shop()):
        app = page.app
        rows = [T.row(tr(u"Trending stickers"), lambda app=app: trending(app), icon="trend"),
                T.row(tr(u"Archived stickers"), lambda app=app: archived(app), icon="archive"),
                T.row(tr(u"Clear recent stickers"), lambda shop=shop: clear_recent(shop),
                      icon="history"),
                T.head(tr(u"My stickers"))]
        packs = shop.packs()
        if packs is None:
            rows.append(T.note(tr(u"Loading stickers...")))
        elif not packs:
            rows.append(T.note(tr(u"No stickers here yet.")))
        for p in packs or []:
            rows.append(pack_row(app, p, lambda shop=shop, p=p: shop.open_pack(p),
                                 hold=lambda x, y, page=page, p=p: pack_menu(page, p, x, y)))
        if packs:
            rows.append(T.note(tr(u"Hold a pack to move, archive or remove it.")))
        return rows
    T.push(app, T.Page(app, tr(u"Stickers"), build))


def clear_recent(shop):
    app = shop.app

    def go(tick, shop=shop):
        def ok(res, shop=shop):
            shop.lists["Recent"] = []
        shop.app.client.forget_recent(ok, shop.app.load_failed)
    tgsets.ask(app, tr(u"Clear recent stickers"), tr(u"Clear the list of recent stickers?"),
               tr(u"Delete"), go)


def pack_menu(page, p, x, y):
    shop = page.app.shop()
    packs = shop.packs() or []
    if not (p in packs):
        return
    i = packs.index(p)
    items = []
    if i > 0:
        items.append((tr(u"Move up"), lambda shop=shop, p=p: shop.move(p, -1)))
        items.append((tr(u"Move to top"), lambda shop=shop, p=p: shop.move(p, -9999)))
    if i < len(packs) - 1:
        items.append((tr(u"Move down"), lambda shop=shop, p=p: shop.move(p, 1)))
    items.append((tr(u"Archive"), lambda shop=shop, p=p: shop.archive(p)))
    items.append((tr(u"Delete"), lambda shop=shop, p=p: shop.install(p, 0)))
    page.open_pop(D.Menu(items, (x, y)))
