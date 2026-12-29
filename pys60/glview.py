# glview.py - the touch screens drawn by the phone's graphics chip (OpenGL ES 2.0).
#
# The screens paint as before, but into a Rec instead of a picture: every row, icon and line of
# text becomes a texture on the chip and a place in a list. tggl.pyd draws that list 60 times a
# second and moves parts of it by itself, so a fling, a sliding page or a fading menu does not
# wait for Python. Phones without tggl.pyd or without the chip keep painting into a picture.
#
# Python 2.2 syntax only.

import time
import appuifw
import e32
import graphics
import sound
import tgui
import voice

# numbers that move (tggl vars)
PAGE = 4                # the upper page's distance from its place, px
POP = 5                 # menu, sheet or drawer: 0 closed .. 1 open
SHADE = 6               # how dark the lower page is, 0 .. 1
ONE = 7                 # always 1: a fixed distance in a term
ROLL = 8                # + depth: scroll position of that page
SIDE = 16               # + depth: how far its tabs are pushed sideways

# layers: a page per depth (chat list, chat, profile, ...), then what lies above them
PAGES = (0, 1, 5, 6, 7)
L_POP = 2
L_TOAST = 3
L_SHADE = 4

AHEAD = 420             # px painted above and below the screen
FAST = 1100             # the same in the direction of a fling
SLIDE_MS = 230
COUNT = 0
SLOW = 12               # pictures a second: worse than this three times in a row is no real chip


def small_phone():
    """256 MB phones (N8, C7, E7, 500 ...): less is kept painted than on those with 512 MB."""
    try:
        import sysinfo
        return sysinfo.total_ram() < 320 * 1048576
    except:
        return 0


def wide_phone():
    """The Nokia E6: its screen lies, 640 x 480, and is not turned."""
    try:
        import sysinfo
        return tuple(sysinfo.display_pixels()) == (640, 480)
    except:
        return 0


SMALL = [small_phone()]
WIDE = [wide_phone()]
SLAB = 1024             # taller pictures go up in pieces


class Tex:
    """A picture on the chip; it goes when nothing uses it any more."""

    def __init__(self, lib, n, size, also=None):
        self.lib = lib
        self.n = n
        self.size = size
        self.also = also             # a mask it was made with: keeps its id() taken

    def __del__(self):
        try:
            self.lib.free(self.n)
        except:
            pass


class Rec:
    """Takes the calls of graphics.Image that the screens use and makes a tggl list of them."""
    gl = 1

    def __init__(self, stage):
        self.st = stage
        self.lib = stage.lib
        self.size = stage.size
        self.keep = []
        self.lib.begin()
        self.fixed()

    def fixed(self):
        """What follows stays where it is."""
        w, h = self.size
        self.lib.group(0, 0, w, h, 1.0, ())
        self.dx = 0
        self.dy = 0

    def moving(self, box, terms, dx=0, dy=0, alpha=1.0):
        """What follows is cut to box and moves by terms; (dx, dy) takes out how far it has
        moved already."""
        self.lib.group(box[0], box[1], box[2], box[3], alpha, terms)
        self.dx = dx
        self.dy = dy

    def flat(self, x, y, w, h, colour, alpha=1.0, r=0):
        if w > 0 and h > 0:
            self.lib.quad(-1, x + self.dx, y + self.dy, w, h, 0, 0, 1, 1, colour, alpha, r)

    def hole(self, x, y, w, h, r):
        """An opening, r its corners, through which the clip behind the window shows (sound.Clip)."""
        self.lib.quad(-2, x + self.dx, y + self.dy, w, h, 0, 0, 1, 1, 0, 1.0, r)

    def ring(self, x, y, d, colour, thick):
        """Around it, as long as what has played."""
        self.lib.quad(-3, x + self.dx, y + self.dy, d, d, 0, 0, 1, 1, colour, 1.0, thick)

    def part(self, t, x, y, w, h, u, v, colour=0xFFFFFF):
        self.keep.append(t)
        self.lib.quad(t.n, x + self.dx, y + self.dy, w, h, u, v, w, h, colour, 1.0, 0)

    def scaled(self, img, x, y, w, h):
        """A whole picture, as big as that."""
        W, H = img.size
        t = self.st.tex(img, 0, (0, 0, W, H))
        self.keep.append(t)
        self.lib.quad(t.n, x + self.dx, y + self.dy, w, h, 0, 0, W, H, 0xFFFFFF, 1.0, 0)

    def whole(self, t, x, y, w, h):
        """The same for a texture made elsewhere."""
        self.keep.append(t)
        W, H = t.size
        self.lib.quad(t.n, x + self.dx, y + self.dy, w, h, 0, 0, W, H, 0xFFFFFF, 1.0, 0)

    # ------------------------------------------------ as graphics.Image

    def clear(self, colour=0xFFFFFF):
        self.flat(0, 0, self.size[0], self.size[1], colour)

    def rectangle(self, c, fill=None, outline=None, width=1):
        x1, y1, x2, y2 = c
        if fill is not None:
            self.flat(x1, y1, x2 - x1, y2 - y1, fill)
        if outline is not None:
            self.flat(x1, y1, x2 - x1, width, outline)
            self.flat(x1, y2 - width, x2 - x1, width, outline)
            self.flat(x1, y1, width, y2 - y1, outline)
            self.flat(x2 - width, y1, width, y2 - y1, outline)

    def line(self, c, outline=0, width=1):
        x1, y1, x2, y2 = c           # level or upright only
        self.flat(min(x1, x2), min(y1, y2), max(abs(x2 - x1), width), max(abs(y2 - y1), width),
                  outline)

    def ellipse(self, c, fill=None, outline=None, width=1):
        x1, y1, x2, y2 = c
        if fill is None:
            fill = outline
        self.flat(x1, y1, x2 - x1, y2 - y1, fill, 1.0, (x2 - x1) / 2.0)

    def blit(self, img, target=(0, 0), source=None, mask=None):
        x, y = target[:2]
        w, h = img.size
        u = v = 0
        if source is not None:
            (u, v), (x2, y2) = source
            w = x2 - u
            h = y2 - v
        if mask is not None:
            if source is None:
                w = min(w, mask.size[0])
                h = min(h, mask.size[1])
            c = getattr(img, "_flat", None)
            if c is not None:                  # one colour through a mask
                self.part(self.st.tex(mask, 1, (u, v, w, h)), x, y, w, h, 0, 0, c)
            else:
                self.part(self.st.tex(img, 2, (u, v, w, h), mask), x, y, w, h, 0, 0)
            return
        W, H = img.size
        if H <= SLAB * 2:
            self.part(self.st.tex(img, 0, (0, 0, W, H)), x, y, w, h, u, v)
            return
        at = 0
        while at < H:
            n = min(SLAB, H - at)
            self.part(self.st.tex(img, 0, (0, at, W, n)), x, y + at, W, n, 0, 0)
            at = at + n

    def text(self, xy, t, fill=0, font=None):
        if t:
            tex, ox, oy = self.st.word(t, font)
            w, h = tex.size
            self.part(tex, int(xy[0]) - ox, int(xy[1]) - oy, w, h, 0, 0, fill)

    def measure_text(self, *a, **k):
        if k.has_key("font"):
            k["font"] = tgui.face_for(a[0], k["font"])
        return self.st.ruler.measure_text(*a, **k)

    # ------------------------------------------------ as tgdroid's helpers

    def stamp(self, sheet, where, x, y, colour):
        W, H = sheet.size
        u, v, w, h = where
        self.part(self.st.tex(sheet, 1, (0, 0, W, H)), x, y, w, h, u, v, colour)


class Stage:
    """The window of the chip and what is on it."""

    def __init__(self):
        self.lib = None
        self.off = 0             # given up on this phone, or for this run
        self.size = (0, 0)
        self.canvas = None
        self.ruler = None
        self.view = None
        self.shown = 0
        self.whole = 0           # 1: over the status bar too
        self.words = {}
        self.turn = 0
        self.held = {}
        self.stack = []          # who is on which page, from the chat list
        self.slide = None        # None, "in", "out" or "drag"
        self.upper = 0           # depth of the page on top while two show
        self.lower = 0
        self.popup = 0           # 1 while the menu layer shows
        self.fades = 0
        self.fading = 0          # a menu comes or goes until then
        self.toasts = 0
        self.busy = 0            # a new page is being painted
        self.t = {}
        self.trims = []          # functions that forget pictures nobody looks at
        self.slow = 0

    # ------------------------------------------------ on and off

    def ready(self, app):
        """Can this phone do it? Asked before every screen; opens the window the first time.
        A crash while it opens would come back at every start: a note in the settings lets the
        run after it do without the chip."""
        if self.off:
            return 0
        if self.lib is not None:
            return 1
        try:
            import tggl
        except:
            self.off = 1
            app.log("graphics chip: not used on this phone")
            return 0
        cfg = app.cfg
        if cfg.get("gpu") == "slow " + app.VERSION:
            self.off = 1
            app.log("graphics chip: slower than painting on this phone")
            return 0
        if cfg.get("gpu") == "try":
            self.off = 1
            cfg.set("gpu", "")
            cfg.save()
            app.log("graphics chip: off, the last run ended while starting it")
            return 0
        cfg.set("gpu", "try")
        cfg.save()
        try:
            self.canvas = appuifw.Canvas(redraw_callback=self.on_redraw)
            appuifw.app.body = self.canvas
            size = tggl.open(self.on_touch)
            if tuple(size) != tuple(self.canvas.size):
                tggl.close()
                raise RuntimeError("window %s, canvas %s" % (size, self.canvas.size))
        except:
            import sys
            self.off = 1
            self.canvas = None
            app.log("graphics chip: " + str(sys.exc_info()[1]))
            cfg.set("gpu", "")
            cfg.save()
            return 0
        self.lib = tggl
        self.app = app
        self.size = tuple(size)
        self.ruler = graphics.Image.new((8, 8))
        tggl.set(ONE, 1.0)
        self.shade()
        app.log("graphics chip: on, %dx%d" % size)
        # loading it takes 0.2 s: not in the middle of the first chat's slide
        app.net.later(2, voice.native)
        return 1

    def shade(self):
        w, h = self.size
        g = Rec(self)
        g.moving((0, 0, w, h), ((3, SHADE, 1.0),))
        g.flat(0, 0, w, h, 0, 0.4)
        self.commit(L_SHADE, g)

    def fit(self, whole):
        """The whole screen (a video), or the part under the status bar again. The caller paints
        the lists for the new size before the next unlock()."""
        self.whole = whole
        self.size = tuple(self.lib.fit(whole))
        self.shade()

    def fail(self, why):
        """The chip stopped working: back to pictures for the rest of the run."""
        lib = self.lib
        self.off = 1
        self.lib = None
        self.shown = 0
        self.app.log("graphics chip: given up, " + why)
        self.held = {}
        self.words = {}
        try:
            lib.close()
        except:
            pass

    def leave(self):
        """A screen that paints by itself comes: calls, sign-in, the file list."""
        if self.lib is not None and sound.CLIP[0] is not None:
            self.app.stop_voice()
        if self.lib is not None and self.whole:
            self.lib.lock()
            self.fit(0)
            self.lib.unlock()
        if self.lib is not None and self.shown:
            self.lib.show(0)
            self.shown = 0
            self.trim()
        self.dropped(None)
        self.view = None
        self.slide = None
        self.stack = []

    def dropped(self, new):
        v = self.view
        if v is not None and v is not new and v is not self.app.list_view and \
                v is not self.app.chat_view:
            v.let_go()

    def focus(self, fg):
        if self.lib is not None and self.shown:
            self.lib.pause(not fg)

    def on_redraw(self, rect):
        pass                    # the chip's window covers the canvas

    def on_touch(self, kind, x, y):
        v = self.view
        if v is None or not self.shown:
            return
        name = ("down", "drag", "up")[kind % 10 - 1]
        if kind < 10:
            v.app.safe(v.pointer, name, x, y)
        elif getattr(v, "TWO", 0):           # a second finger, for the screens that want it
            v.app.safe(v.pointer, name + "2", x, y)

    def later(self, name, secs, func):
        t = self.t.get(name)
        if t is not None:
            t.cancel()
        t = e32.Ao_timer()
        self.t[name] = t

        def fire(self=self, func=func):
            if self.lib is not None:
                self.app.safe(func)
        t.after(secs, fire)

    # ------------------------------------------------ textures

    def tex(self, img, kind, box, mask=None):
        """The texture of a part of a picture, made once per picture. Painting on the picture
        again (tgui.SafeDraw) forgets it."""
        d = getattr(img, "_gl", None)
        if d is None:
            d = {}
            img._gl = d
        k = (kind, box, id(mask))
        t = d.get(k)
        if t is None:
            x, y, w, h = box
            if mask is None:
                n = self.make(self.lib.tex, img, kind, x, y, w, h)
            else:
                n = self.make(self.lib.tex, img, kind, x, y, w, h, mask, x, y)
            t = Tex(self.lib, n, (w, h), mask)
            d[k] = t
        return t

    def make(self, func, *args):
        """A new texture. The chip's memory is shared by all programs: when it is full, what is
        not on the screen goes and it is tried once more."""
        try:
            return func(*args)
        except:
            self.trim()
            self.app.log("graphics chip full: made room, %d KB in %d left" % (
                self.lib.stats()[4] / 1024, self.lib.stats()[5]))
            return func(*args)

    def trim(self):
        """Also before the camera starts: that needs much of the chip's memory."""
        for q in self.words.keys():
            if self.words[q][3] < self.turn - 1:
                del self.words[q]
        for f in self.trims:
            f()

    def word(self, t, font):
        """(texture, left, up): a piece of text, white on nothing."""
        k = (t, font)
        e = self.words.get(k)
        if e is None:
            font = tgui.face_for(t, font)
            (x1, y1, x2, y2), adv = self.ruler.measure_text(t, font=font)[:2]
            left = 2 + max(0, -x1)
            up = 2 + max(0, -y1)
            w = (left + max(x2, adv) + 6) / 4 * 4
            h = up + max(0, y2) + 2
            w = min(w, 2048)
            m = graphics.Image.new((w, h), "L")
            m.clear(0)
            m.text((left, up), t, fill=0xFFFFFF, font=font)
            e = [Tex(self.lib, self.make(self.lib.tex, m, 1), (w, h)), left, up, 0]
            if len(self.words) > (320, 160)[SMALL[0]]:
                for q in self.words.keys():
                    if self.words[q][3] < self.turn - 12:
                        del self.words[q]
            self.words[k] = e
        e[3] = self.turn
        return e[:3]

    def commit(self, layer, g):
        self.lib.end(layer)
        self.held[layer] = g.keep
        self.turn = self.turn + 1

    # ------------------------------------------------ pages

    def depth(self):
        return max(len(self.stack) - 1, 0)

    def order(self):
        if self.busy:
            return
        lay = []
        if self.slide is not None:
            lay = [PAGES[self.lower], L_SHADE, PAGES[self.upper]]
        else:
            lay = [PAGES[self.depth()]]
        if self.popup:
            lay.append(L_POP)
        if self.toasts:
            lay.append(L_TOAST)
        self.lib.order(tuple(lay))

    def places(self):
        """Tells the chip which page slides over which."""
        w = float(self.size[0])
        for l in PAGES:
            self.lib.move(l, 1.0, ())
        if self.slide is not None:
            self.lib.move(PAGES[self.upper], 1.0, ((0, PAGE, 1.0),))
            self.lib.move(PAGES[self.lower], 1.0, ((0, PAGE, 0.3), (0, ONE, -0.3 * w)))

    def enter(self, view, key):
        """A new screen: finds its page and slides it in, or the old one out."""
        lib = self.lib
        w = float(self.size[0])
        was = self.depth()
        old = self.stack[:]
        swiped = self.slide == "out"
        if key[0] == "ChatList":
            self.stack = [key]
        elif key in self.stack:
            self.stack = self.stack[:self.stack.index(key) + 1]
        elif len(self.stack) < len(PAGES):
            self.stack = (self.stack or [("ChatList", None)]) + [key]
        else:
            self.stack[-1] = key
        now = self.depth()
        moves = self.shown and old and now != was
        if self.whole or getattr(view, "WHOLE", 0):
            moves = 0                    # another size: nothing slides
        if appuifw.app.body is not self.canvas:
            appuifw.app.body = self.canvas
        view.canvas = self.canvas
        self.dropped(view)
        self.view = view
        self.slide = None
        if moves:
            self.upper = max(was, now)
            self.lower = min(was, now)
            if now > was:
                self.slide = "in"
            else:
                self.slide = "out"
        # painted while the old page still shows or slides; then everything changes at once
        fit = self.whole != getattr(view, "WHOLE", 0)
        if fit:
            lib.lock()                   # counted: compose() has its own inside
        try:
            if fit:
                self.fit(not self.whole)
            self.busy = 1
            try:
                view.draw()
            finally:
                self.busy = 0
            if self.lib is None:
                return
            lib.lock()
            try:
                self.popup = 0
                if self.slide == "in":
                    lib.set(PAGE, w)
                    lib.set(SHADE, 0.0)
                elif self.slide == "out" and not swiped:
                    lib.set(PAGE, 0.0)
                    lib.set(SHADE, 1.0)
                self.places()
                self.order()
                if not self.shown:
                    self.shown = 1
                    lib.show(1)
            finally:
                lib.unlock()
        finally:
            if fit and self.lib is not None:
                lib.unlock()
        if self.slide == "in":
            lib.anim(PAGE, 0.0, SLIDE_MS)
            lib.anim(SHADE, 1.0, SLIDE_MS)
        elif self.slide == "out":
            lib.anim(PAGE, w, SLIDE_MS)
            lib.anim(SHADE, 0.0, SLIDE_MS)
        self.later("slide", SLIDE_MS / 1000.0 + 0.03, self.settled)
        if self.app.cfg.get("gpu"):
            self.later("fine", 1, self.fine)

    def moving(self):
        """Is something gliding or under a finger? Then slow work waits."""
        v = self.view
        if self.lib is None or v is None:
            return 0
        return v.fling is not None or v.tp is not None or self.slide is not None or \
            time.time() < self.fading

    def tell(self, what):
        """After every movement: is there a real chip? The Nokia 500 may only pretend. For tests
        on the phone: COUNT = 1 writes the frame rate."""
        n, ms, worst, slow, size, tex, err, call, cms = self.lib.stats()
        if n > 2 or ms > 500:
            self.slow = (n * 1000 / max(ms, 1) < SLOW) and self.slow + 1
            if self.slow == 3:
                self.app.cfg.set("gpu", "slow " + self.app.VERSION)
                self.app.cfg.save()
                self.app.net.later(0, self.too_slow)
        if COUNT:
            if n > 3:
                self.app.log("frames: %s %d in %d ms, %d/s, longest %d ms, over 25 ms: %d, %d KB in %d; "
                             "%s took %d; chip memory %d KB, ours %d" % (
                                 (what, n, ms, n * 1000 / max(ms, 1), worst, slow, size / 1024, tex,
                                  call, cms) + self.lib.memory()))

    def too_slow(self):
        v = self.app.view
        if self.lib is not None and v is not None and v.on_chip():
            self.fail("%d pictures a second at most" % SLOW)
            v.under = None
            v.show()

    def fine(self):
        self.app.cfg.set("gpu", "")
        self.app.cfg.save()

    def settled(self):
        if self.slide == "drag":
            return
        self.tell("page")
        self.slide = None
        self.places()
        self.order()

    def drag_page(self, x):
        """A finger pushes the page off to the right; the one below comes into sight."""
        w = self.size[0]
        n = self.depth()
        if n < 1 or not self.held.has_key(PAGES[n - 1]):
            return 0
        first = self.slide != "drag"
        if first and x <= 0:
            return 0
        x = float(max(0, min(x, w)))
        self.lib.lock()
        self.lib.set(PAGE, x)
        self.lib.set(SHADE, 1.0 - x / w)
        if first:
            self.slide = "drag"
            self.upper = n
            self.lower = n - 1
            self.places()
            self.order()
        self.lib.unlock()
        return 1

    def drop_page(self, go):
        """The finger let go: off the screen (go), or back to its place."""
        w = float(self.size[0])
        if go:
            self.slide = "out"
            self.lib.anim(PAGE, w, 180)
            self.lib.anim(SHADE, 0.0, 180)
            self.later("slide", 1.5, self.unsure)
        else:
            self.slide = "in"
            self.lib.anim(PAGE, 0.0, 180)
            self.lib.anim(SHADE, 1.0, 180)
            self.later("slide", 0.21, self.settled)

    def unsure(self):
        """The swipe should have opened the page below, but the screen stayed."""
        self.settled()

    # ------------------------------------------------ menus

    def open_pop(self, follow=0):
        self.popup = 1
        self.fades = self.fades + 1
        self.fading = time.time() + 0.2
        self.lib.set(POP, 0.0)
        if not follow:
            self.lib.anim(POP, 1.0, 170)

    def close_pop(self):
        if not self.popup:
            return
        self.fades = self.fades + 1
        self.fading = time.time() + 0.2
        self.lib.anim(POP, 0.0, 130)

        def gone(self=self, n=self.fades):
            if n == self.fades:
                self.tell("menu")
                self.popup = 0
                self.order()
        self.later("pop", 0.15, gone)


STAGE = Stage()
