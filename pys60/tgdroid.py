# RetroTele on touch phones (Nokia 808, Python for S60 2.0): the screens of
# Telegram for Android. The phone's 360 x 640 screen has Android's own unit
# (360 dp wide), so the sizes below are Telegram's.
#
# How it stays smooth: every chat row and every message is painted once into a
# picture of its own (a "strip"); scrolling only copies strips to the screen.
# Icons, circles and rounded corners are painted through touch.png, which holds
# how solid each pixel is (tools/touch/make_touch.py), so edges are smooth.
#
# draw() = something changed, look at the data again; render() = only the
# position changed. Python 2.2 syntax like the rest of the app.

import math
import os
import time
import appuifw
import e32
import graphics
import fileinfo
import gallery
import glview
import sound
import tgui
import tgqr
import videonote
import voice
from lang import tr
from tgui import (to_u, prep, has_emoji, fit, width, wrap, font, SENT, SafeDraw)

DARK = {
    "head": 0x242D39, "paper": 0x1D2733, "chat": 0x0E1621, "in": 0x212D3B, "out": 0x3E6A97,
    "accent": 0x5FA3DE, "badge": 0x4EA4F6, "muted": 0x3E5263, "title": 0xFFFFFF, "sub": 0x8A9AA9,
    "text": 0xF1F4F7, "name": 0xE9EEF4, "grey": 0x7D8E98, "line": 0x141D26, "press": 0xFFFFFF,
    "field": 0x1D2733, "menu": 0x253140, "intime": 0x71879A, "outtime": 0x9CC3E8,
    "outtext": 0xFFFFFF, "tick": 0x8FD0FF, "link": 0x6AB3F3, "outlink": 0xA9D6FF,
    "chip": 0x1E2B38, "tabon": 0x6AB3F3, "tab": 0x8A9AA9, "sender": 0x5FA8E6, "icon": 0x8596A5,
    "red": 0xEC5B5B, "green": 0x4DCD5E, "outacc": 0xFFFFFF, "inacc": 0x5FA3DE, "play": 0x3E6A97,
    "names": [0xF07F7F, 0xEFA35C, 0xB18FF0, 0x7BD07C, 0x5FC6CF, 0x6AB3F3, 0xE683B5],
    "drawer": 0x1D2733, "sec": 0x151E27, "photo": 0x2B3947}
LIGHT = {
    "head": 0x527DA3, "paper": 0xFFFFFF, "chat": 0xCBD9E5, "in": 0xFFFFFF, "out": 0xEFFFDE,
    "accent": 0x65A9E0, "badge": 0x4ECC5E, "muted": 0xC6C9CC, "title": 0xFFFFFF, "sub": 0xD0E2F2,
    "text": 0x1A1C1E, "name": 0x222222, "grey": 0x8B8E91, "line": 0xE6E8EA, "press": 0x000000,
    "field": 0xFFFFFF, "menu": 0xFFFFFF, "intime": 0xA0A6AB, "outtime": 0x6DB566,
    "outtext": 0x1A1C1E, "tick": 0x46AA36, "link": 0x2678B6, "outlink": 0x2678B6,
    "chip": 0x8AA5BC, "tabon": 0xFFFFFF, "tab": 0xC4DAEC, "sender": 0x3C7EB0, "icon": 0x8E959B,
    "red": 0xDD4B39, "green": 0x4DCD5E, "outacc": 0x55AB4F, "inacc": 0x65A9E0, "play": 0x65A9E0,
    "names": [0xCA5650, 0xD87B29, 0x8D62C4, 0x4E9A3C, 0x2E9AA3, 0x3D7FB5, 0xBD4F87],
    "drawer": 0xFFFFFF, "sec": 0xF0F0F0, "photo": 0xD5DEE6}
AVATARS = [0xE56555, 0xF28C48, 0x8E85EE, 0x76C84D, 0x5FBED5, 0x549CDD, 0xF2749A]
# install() puts this module's classes in the place of these
OldAvatars = tgui.Avatars
OldChatListView = tgui.ChatListView
OldChatView = tgui.ChatView
OldProfileView = tgui.ProfileView
OldMedia = tgui.Media
OldRecordView = tgui.RecordView
OldCallView = tgui.CallView

WHITE = 0xFFFFFF
KEYBOARD = 308          # height of Belle's split-screen keyboard, 360 x 640 upright


def pal():
    if tgui.DARK:
        return DARK
    return LIGHT


# ---------------------------------------------------------------- pictures

class Kit:
    """touch.png cut into parts, colour tiles and the emoji."""

    def __init__(self):
        self.sheet = None
        self.where = {}
        self.parts = {}
        self.tiles = {}
        self.veils = {}
        self.vorder = []
        self.emoji = {}
        self.wait = []

    def load(self, then):
        """then() once touch.png is there."""
        if self.sheet is not None:
            then()
            return
        self.wait.append(then)
        if len(self.wait) > 1:
            return
        d = tgui.ASSET_DIR[0]
        f = open(d + "touch.txt", "r")
        for line in f.read().split("\n"):
            v = line.split()
            if len(v) == 5:
                self.where[v[0]] = (int(v[1]), int(v[2]), int(v[3]), int(v[4]))
        f.close()

        def got(im, self=self):
            self.sheet = im
            w = self.wait
            self.wait = []
            for t in w:
                t()
        grey_image(d + "touch.png", got)

    def part(self, name):
        m = self.parts.get(name)
        if m is None:
            x, y, w, h = self.where[name]
            m = graphics.Image.new((w, h), "L")
            m.blit(self.sheet, target=(0, 0), source=((x, y), (x + w, y + h)))
            self.parts[name] = m
        return m

    def hole(self, name):
        """The part turned inside out: solid where it is empty."""
        k = "-" + name
        m = self.parts.get(k)
        if m is None:
            p = self.part(name)
            m = graphics.Image.new(p.size, "L")
            m.clear(0xFFFFFF)
            m.blit(self.tile(0, p.size[0], p.size[1]), target=(0, 0), source=((0, 0), p.size),
                   mask=p)
            self.parts[k] = m
        return m

    def tile(self, colour, w=60, h=60):
        """A picture of one colour, at least w x h."""
        big = (60, 60)
        if w > 360 or h > 640:
            big = (max(w, 360), max(h, 640))
        elif w > 120 or h > 120:
            big = (360, 640)
        elif w > 60 or h > 60:
            big = (120, 120)
        t = self.tiles.get((colour, big))
        if t is None:
            if len(self.tiles) > 40:
                self.tiles.clear()
            t = graphics.Image.new(big)
            t.clear(colour)
            t._flat = colour            # glview: no texture needed
            self.tiles[(colour, big)] = t
        return t

    def sheet_of(self, size):
        """(colours, how solid) of the emoji sheet with cells of size px, or None."""
        e = self.emoji.get(size)
        if e is None:
            e = [None, None]
            self.emoji[size] = e
            d = tgui.ASSET_DIR[0] + "emoji%d" % size

            def a(im, e=e, self=self):
                e[0] = im
                self.emoji_there(e)

            def b(im, e=e, self=self):
                e[1] = im
                self.emoji_there(e)
            tgui.load_image(d + ".png", a)
            grey_image(d + "m.png", b)
        if e[0] is None or e[1] is None:
            return None
        return e

    def emoji_there(self, e):
        if e[0] is not None and e[1] is not None:
            CACHE.clear()               # painted with gaps so far
            if tgui.REDRAW[0] is not None:
                tgui.REDRAW[0]()


def grey_image(path, done):
    """Like tgui.load_image, into an 8-bit picture (usable as a mask)."""
    try:
        im = graphics.Image.new(graphics.Image.inspect(path)["size"], "L")

        def loaded(err, im=im, done=done):
            if err:
                done(None)
            else:
                done(im)
        im.load(path, callback=loaded)
    except:
        done(None)


KIT = Kit()


class Cache:
    """Painted strips, the least used ones forgotten first."""
    LIMIT = 12000000         # bytes

    def __init__(self):
        self.clear()

    def clear(self):
        self.d = {}
        self.n = 0
        self.size = 0

    def has(self, k):
        return self.d.has_key(k)

    def get(self, k):
        e = self.d.get(k)
        if e is None:
            return None
        self.n = self.n + 1
        e[1] = self.n
        return e[0]

    def trim(self):
        """The half that was painted longest ago goes."""
        ages = []
        for q in self.d.keys():
            ages.append((self.d[q][1], q))
        ages.sort()
        for n, q in ages[:len(ages) / 2]:
            s = self.d[q][0].size
            self.size = self.size - s[0] * s[1] * 2
            del self.d[q]

    def put(self, k, im):
        self.n = self.n + 1
        old = self.d.get(k)
        if old is not None:
            self.size = self.size - old[0].size[0] * old[0].size[1] * 2
        self.d[k] = [im, self.n]
        self.size = self.size + im.size[0] * im.size[1] * 2
        if self.size > self.LIMIT:
            byage = []
            for q in self.d.keys():
                byage.append((self.d[q][1], q))
            byage.sort()
            for n, q in byage:
                if self.size < self.LIMIT * 3 / 4:
                    break
                s = self.d[q][0].size
                self.size = self.size - s[0] * s[1] * 2
                del self.d[q]


CACHE = Cache()
if glview.SMALL[0]:
    CACHE.LIMIT = 5000000
glview.STAGE.trims.append(CACHE.trim)
BEST = {}              # the same for rows with a picture: 1 its blurry preview, 2 the real one


# ---------------------------------------------------------------- painting

def stamp(g, name, x, y, colour):
    if getattr(g, "gl", 0):
        g.stamp(KIT.sheet, KIT.where[name], x, y, colour)
        return
    m = KIT.part(name)
    # a mask smaller than its picture repeats, so the size is always given
    g.blit(KIT.tile(colour, m.size[0], m.size[1]), target=(x, y), source=((0, 0), m.size), mask=m)


def icon(g, name, cx, cy, colour):
    w, h = KIT.where[name][2:]
    stamp(g, name, cx - w / 2, cy - h / 2, colour)


def corner(g, x, y, r, which, colour, hole=0):
    """A quarter circle of radius r; which: 0 top left, 1 top right, 2 bottom right, 3 bottom left."""
    n = "c%d" % (2 * r)
    if hole:
        m = KIT.hole(n)
    else:
        m = KIT.part(n)
    sx = 0
    sy = 0
    if which == 1 or which == 2:
        sx = r
    if which == 2 or which == 3:
        sy = r
    g.blit(KIT.tile(colour, 2 * r, 2 * r), target=(x, y),
           source=((sx, sy), (sx + r, sy + r)), mask=m)


def rr(g, x1, y1, x2, y2, r, fill):
    """A rounded box with smooth corners."""
    if getattr(g, "gl", 0):
        g.flat(x1, y1, x2 - x1, y2 - y1, fill, 1.0, r)
        return
    r = min(r, (y2 - y1) / 2, (x2 - x1) / 2, 24)
    if r < 2:
        g.rectangle((x1, y1, x2, y2), fill=fill)
        return
    if y2 - y1 > 2 * r:
        g.rectangle((x1, y1 + r, x2, y2 - r), fill=fill)
    if x2 - x1 > 2 * r:
        g.rectangle((x1 + r, y1, x2 - r, y1 + r), fill=fill)
        g.rectangle((x1 + r, y2 - r, x2 - r, y2), fill=fill)
    corner(g, x1, y1, r, 0, fill)
    corner(g, x2 - r, y1, r, 1, fill)
    corner(g, x2 - r, y2 - r, r, 2, fill)
    corner(g, x1, y2 - r, r, 3, fill)


def rr4(g, x1, y1, x2, y2, rs, fill, back):
    """A box with its own radius per corner, on the plain colour back."""
    g.rectangle((x1, y1, x2, y2), fill=fill)
    i = 0
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        r = min(rs[i], (y2 - y1) / 2)
        if r > 1:
            if i == 1 or i == 2:
                x = x - r
            if i > 1:
                y = y - r
            corner(g, x, y, r, i, back, 1)
        i = i + 1


def disc(g, x, y, d, colour):
    if getattr(g, "gl", 0):
        g.flat(x, y, d, d, colour, 1.0, d / 2.0)
        return
    stamp(g, "c%d" % d, x, y, colour)


def veil(g, x1, y1, x2, y2, r, colour, alpha):
    """A see-through rounded box; alpha 0..255."""
    w = x2 - x1
    h = y2 - y1
    if w < 1 or h < 1:
        return
    if getattr(g, "gl", 0):
        g.flat(x1, y1, w, h, colour, alpha / 255.0, r)
        return
    k = (w, h, r, alpha)
    m = KIT.veils.get(k)
    if m is None:
        m = graphics.Image.new((w, h), "L")
        m.clear(0)
        rr(m, 0, 0, w, h, r, alpha * 0x10101)
        KIT.veils[k] = m
        KIT.vorder.append(k)
        if len(KIT.vorder) > 24:
            del KIT.veils[KIT.vorder.pop(0)]
    g.blit(KIT.tile(colour, w, h), target=(x1, y1), source=((0, 0), (w, h)), mask=m)


def emoji(g, x, y, k, size=20):
    e = KIT.sheet_of(size)
    if e is None:
        return
    sx = (k % 20) * size
    sy = (k / 20) * size
    g.blit(e[0], target=(x, y), source=((sx, sy), (sx + size, sy + size)), mask=e[1])


def txt(g, x, y, t, fill, f, bg="w"):
    """tgui.txt for touch phones: bigger emoji, on any background."""
    if not has_emoji(t):
        g.text((x, y), t, fill=fill, font=font(f))
        return
    for is_e, v in tgui._split(t):
        if is_e:
            emoji(g, x + 1, y - 16, v)
            x = x + tgui.EMW
        else:
            g.text((x, y), v, fill=fill, font=font(f))
            x = x + tgui._plain_width(g, v, f)


def centred(g, x1, x2, y, t, fill, f):
    txt(g, x1 + (x2 - x1 - width(g, t, f)) / 2, y, t, fill, f)


LINKS = (u"http://", u"https://", u"www.", u"t.me/", u"@", u"#")


def is_link(w):
    low = w.lower()
    for p in LINKS:
        if low[:len(p)] == p and len(w) > len(p):
            return 1
    return 0


def rich(g, x, y, t, fill, link, f):
    """A line of message text with its links, names and tags coloured."""
    if t.find(u"@") < 0 and t.find(u"#") < 0 and t.find(u"://") < 0 and t.find(u".") < 0:
        txt(g, x, y, t, fill, f)
        return
    run = u""
    colour = fill
    for w in t.split(u" "):
        c = fill
        if is_link(w):
            c = link
        if c != colour:
            if run:
                txt(g, x, y, run, colour, f)
                x = x + width(g, run, f)
            run = u""
            colour = c
        run = run + w + u" "
    txt(g, x, y, run[:-1], colour, f)


def ticks(g, x, y, m, read, colour):
    if m.get("pending"):
        stamp(g, "clock", x + 1, y - 2, colour)
    elif read:
        stamp(g, "tick2", x, y, colour)
    else:
        stamp(g, "tick1", x + 3, y, colour)


# ---------------------------------------------------------------- avatars

class Avatars(OldAvatars):
    """The real profile pictures: downloaded once (160 px, kept with the chat pictures),
    one after another. Until then the small preview Telegram sends, or the initials."""
    LIMIT = 260

    def __init__(self, app, tmp_path):
        OldAvatars.__init__(self, app, tmp_path)
        self.q = {}            # (key, size, photo) -> 0 asked, 1 preview, 2 the picture
        self.bad = {}
        self.fetching = 0

    def state(self, key, photo_id, s):
        """Changes whenever draw() would paint something else."""
        return self.q.get((key, s, photo_id), 0)

    def draw(self, g, key, name, photo, x, y, s, special=None):
        d = s
        if not KIT.where.has_key("c%d" % d):
            d = s / 2 * 2
        if special == "saved" or special == "archived":
            c = AVATARS[5]
            ic = "bookmark"
            if special == "archived":
                c = pal()["muted"]
                ic = "archive"
            if s >= 50:
                ic = ic + "30"
            disc(g, x, y, d, c)
            icon(g, ic, x + s / 2, y + s / 2, WHITE)
            return
        p = self.app.client.peer(key)
        pid = p.get("photo_id") or 0
        k = (key, s, pid)
        img = self.images.get(k)
        if (pid or photo) and not self.q.has_key(k):
            self.q[k] = 0
            self.queue.append((k, photo))
            self.kick()
        if img is not None:
            try:
                g.blit(img, target=(x, y), mask=KIT.part("c%d" % d))
                return
            except:
                pass
        disc(g, x, y, d, tgui.colour_for(key, AVATARS))
        t = tgui.initials(name)
        f = "avatar"
        up = 7
        if s < 50:
            f = "name"
            up = 6
        if s > 80:
            f = "big"
            up = 10
        g.text((x + (s - width(g, t, f)) / 2, y + s / 2 + up), t, fill=WHITE, font=font(f))

    def kick(self):
        if not self.busy:
            self.busy = 1
            self.app.net.later(0.03, self.work)

    def work(self):
        """One picture per turn: the file if it is there, else preview, then download."""
        self.busy = 0
        if not self.queue:
            return
        self.busy = 1
        if glview.STAGE.moving():              # opening a picture stops everything for 50 ms
            self.app.net.later(0.15, self.work)
            return
        k, photo = self.queue.pop(0)
        key, s, pid = k
        try:
            import os
            info = None
            if pid and self.app.client is not None:
                info = self.app.client.profile_photo(key)
            path = None
            if info is not None:
                path = self.app.media.path(info)
                if os.path.exists(path):
                    self.decode(path, k, 2)
                    return
            if photo and len(photo) > 40 and self.q.get(k) == 0:
                import tgclient
                jpg = tgclient.stripped_to_jpeg(photo)
                if jpg:
                    if info is not None:
                        self.queue.append((k, photo))      # its turn to download comes later
                    f = open(self.tmp, "wb")
                    f.write(jpg)
                    f.close()
                    self.decode(self.tmp, k, 1)
                    return
            if info is not None and not self.bad.has_key(pid):
                if self.fetching or not self.app.is_online:
                    self.queue.append((k, photo))
                    self.app.net.later(0.4, self.work)
                    return
                self.fetching = 1

                def ok(p, self=self, k=k, photo=photo):
                    self.fetching = 0
                    self.queue.insert(0, (k, photo))
                    self.kick()

                def fail(e, self=self, pid=pid):
                    self.fetching = 0
                    self.bad[pid] = 1
                    self.app.log("avatar: " + str(e))
                self.app.client.download(info, path, ok, fail, lambda done: None)
        except:
            import sys
            self.fetching = 0
            self.app.log("avatar: " + str(sys.exc_info()[1]))
        self.app.net.later(0.03, self.work)

    def decode(self, path, k, q):
        """One picture; the phone never answers for some damaged ones, so the next one
        starts after 3 s in any case."""
        self.turn = self.turn + 1

        def done(im, self=self, k=k, q=q, n=self.turn):
            if n == self.turn:
                self.turn = n + 1
                self.got(k, im, q)

        def late(self=self, k=k, q=q, n=self.turn):
            if n == self.turn:
                self.turn = n + 1
                self.app.log("avatar: no answer for %s" % str(k))
                self.got(k, None, q)
        self.app.net.later(3, late)
        tgui.load_image(path, done, (k[1], k[1]))

    turn = 0

    def got(self, k, im, q):
        if im is not None:
            self.images[k] = im
            self.q[k] = q
            if k in self.order:
                self.order.remove(k)
            self.order.append(k)
            if len(self.order) > self.LIMIT:
                old = self.order.pop(0)
                del self.images[old]
                del self.q[old]
            self.app.avatar_ready()
        self.app.net.later(0.03, self.work)


# ---------------------------------------------------------------- base

BARS = [None]           # None: as Python for S60 left them, 0: softkeys hidden, 1: shown


def bars(keys):
    """Hides the softkey bar (the status bar stays) or brings it back. 0 when the phone
    can't (kf_tgbox.pyd missing)."""
    if BARS[0] == keys:
        return 1
    try:
        import tgbox
        appuifw.app.screen = "normal"
        tgbox.bars(keys)
        BARS[0] = keys
        return 1
    except:
        return 0


NOW = [None]            # the View on the screen

# menu line -> icon
ICONS = [(u"Gallery", "gallery"), (u"File", "file"), (u"Reply", "reply"), (u"Forward", "fwd"), (u"Copy text", "copy"), (u"Copy link", "link"), (u"Use this proxy", "link"), (u"Select", "check"),
         (u"Delete", "del"), (u"Edit", "pen"), (u"React", "smile"), (u"Save file", "save"),
         (u"Save video", "save"), (u"Save voice message", "save"), (u"Save audio", "save"),
         (u"Save picture (original)", "save"), (u"View picture", "photo"),
         (u"Open file", "file"), (u"Play video", "play"),
         (u"Play audio", "play"), (u"Play voice message", "play"), (u"Poll results", "eye"),
         (u"Vote in poll", "eye"), (u"Bot buttons", "apps"), (u"Search in chat", "search"),
         (u"Pinned message", "pin"), (u"Telegram call", "call"), (u"Video call", "video"),
         (u"View profile", "person"),
         (u"Text size", "size"), (u"Refresh", "refresh"), (u"Send", "send"),
         (u"Cancel", "close"), (u"Paste", "copy"), (u"Jump to latest", "down"),
         (u"Cancel upload", "close"), (u"Open chat", "text"), (u"Mute", "mute"),
         (u"Unmute", "bell"), (u"Send message", "text"), (u"Discard", "del"), (u"Listen", "play"),
         (u"Stop", "stop"), (u"Leave channel", "exit"), (u"Leave group", "exit"),
         (u"Photo or file", "photo"), (u"Voice file", "mic"),
         (u"Video message", "video"), (u"Sticker", "sticker"), (u"Join channel", "plus"), (u"Join group", "plus"),
         (u"Pin", "pin"), (u"Unpin", "pin"), (u"Archive", "archive"), (u"Unarchive", "unarch"),
         (u"Mark as read", "read"), (u"Mark as unread", "unread"), (u"Clear history", "broom"),
         (u"Delete chat", "del"), (u"Move up", "up"), (u"Move down", "down"),
         (u"Members", "group"), (u"Add members", "personadd"), (u"Invite link", "link"),
         (u"Add to contacts", "personadd"), (u"Edit contact", "pen"), (u"Delete contact", "del"),
         (u"Block", "block"), (u"Unblock", "person"), (u"Set photo", "camera"),
         (u"Shared media", "gallery"), (u"Add to favourites", "star"),
         (u"Remove from favourites", "star"), (u"View sticker pack", "sticker"),
         (u"Move to top", "up")]


# what a closed screen lets go of, and what stands there then
HEAVY = {"img": None, "last": None, "shown": None, "thumbs": None, "finder": None}


class View:
    """Mixed into the tgui screens: Telegram's action bar, menus and drawer.
    Subclasses paint in body(g, w, h) and move in body_scroll(d)."""
    itimer = None
    ptimer = None
    atimer = None
    pop = None            # the open menu, sheet or drawer
    under = None          # the screen below it, dimmed
    kbd = 0               # 1 while the phone's keyboard covers the lower half
    glow = 0              # 1 once a finger has rested: the pressed row shows

    GPU = 1               # 0: always painted into a picture (a camera picture lies on it)
    ROLL = None           # name of the scroll position the chip may move by itself
    ROLL_SIGN = 1         # -1: it grows towards the older end (a chat)
    rolled = None         # [scroll position, sideways] of the list on the chip
    span_px = (0, 0)      # scroll positions that list covers
    budget = 0            # rows this painting may still make
    more = 0              # 1: rows are missing in the list, paint again soon

    def show(self):
        NOW[0] = self
        self.pop = None
        self.kbd = 0
        if not bars(0):
            appuifw.app.screen = "normal"
        S = glview.STAGE
        if self.GPU and S.ready(self.app):
            self.rolled = None
            self.bind_keys(S.canvas)
            self.fresh_until = time.time() + 0.5
            S.enter(self, (self.__class__.__name__, getattr(self, "key_", None)))
            return
        S.leave()
        tgui.CanvasView.show(self)

    def let_go(self):
        """Not needed any more. A screen refers to itself (hits), so Python would keep it, and its
        pictures on the chip, for a long time."""
        self.hits = []
        self.near = {}
        for n in HEAVY:
            if hasattr(self, n):
                setattr(self, n, HEAVY[n])

    fresh_until = 0
    skip = 0

    def on_chip(self):
        S = glview.STAGE
        return S.lib is not None and S.view is self

    def size(self):
        if self.on_chip():
            return glview.STAGE.size
        return tgui.CanvasView.size(self)

    def draw(self):
        self.under = None
        if self.on_chip():
            self.sync()                      # fresh() may move the position on from there
            self.skip = 1
        if KIT.sheet is not None:
            self.app.safe(self.fresh)
        self.render()

    def fresh(self):
        pass

    def render(self):
        t = time.time()
        if self.on_chip():
            try:
                self.compose()
            except:
                self.chip_failed()
        else:
            tgui.CanvasView.draw(self)
        STATS[0] = STATS[0] + 1
        STATS[1] = STATS[1] + time.time() - t

    # ------------------------------------------------ with the graphics chip

    def chip_failed(self):
        import sys
        import traceback
        e = sys.exc_info()
        self.app.log("paint %s: %s" % (self.__class__.__name__, "".join(
            traceback.format_exception(e[0], e[1], e[2]))))
        S = glview.STAGE
        FAILS[0] = FAILS[0] + 1
        if S.lib is not None and (FAILS[0] > 5 or S.lib.stats()[6]):
            S.fail(str(e[1]))
            self.under = None
            tgui.CanvasView.show(self)

    def compose(self):
        """The screen as lists for the chip: the page, the open menu, the toast."""
        S = glview.STAGE
        lib = S.lib
        w, h = S.size
        n = S.depth()
        if not self.skip:
            self.sync()
        self.skip = 0
        self.last_draw = time.time()
        pop = self.pop
        if pop is None or self.under is None or KIT.sheet is None:
            self.hits = []
            self.more = 0
            self.budget = 3
            if self.fling is None and time.time() > self.fresh_until:
                self.budget = 6
            self.fast = 0
            if self.fling is not None and lib.moving(glview.ROLL + n):
                self.fast = cmp(self.fling[0], 0)
            g = glview.Rec(S)
            if KIT.sheet is None:
                P = pal()
                g.clear(P["paper"])
                g.rectangle((0, 0, w, 56), fill=P["head"])
                KIT.load(self.draw)
            else:
                self.body(g, w, h)
            lib.lock()
            try:
                S.commit(glview.PAGES[n], g)
                if self.ROLL is not None:
                    self.place(n)
            finally:
                lib.unlock()
            self.under = pop
        if self.more:
            self.later("mtimer", 0.02, self.render)
        if pop is not None:
            g = glview.Rec(S)
            box = (0, 0, w, h)
            g.moving(box, ((3, glview.POP, 1.0),))
            g.flat(0, 0, w, h, 0, pop.DIM / 255.0)
            one = glview.ONE
            if pop.ENTER == "side":
                g.moving(box, ((0, glview.POP, float(pop.W)), (0, one, -float(pop.W))))
            elif pop.ENTER == "up":
                g.moving(box, ((1, glview.POP, -400.0), (1, one, 400.0)))
            else:
                g.moving(box, ((3, glview.POP, 1.0), (1, glview.POP, 16.0), (1, one, -16.0)))
            self.hits = []
            self.hit(0, 0, w, h, self.close_pop)
            if self.kbd:
                h = h - KEYBOARD
            pop.paint(self, g, w, h)
            S.commit(glview.L_POP, g)
        up = S.toasts
        S.toasts = self.app.toast_text is not None or getattr(self.app, "vol_look", None) is not None
        if S.toasts:
            g = glview.Rec(S)
            self.toast(g, w, h)
            S.commit(glview.L_TOAST, g)
        S.order()

    mtimer = None
    fast = 0

    def roll_max(self):
        return self.max_px

    def place(self, n):
        """After painting: the list on the chip stands where the screen thinks it does."""
        lib = glview.STAGE.lib
        pos = getattr(self, self.ROLL)
        top = float(self.roll_max())
        v = glview.ROLL + n
        if self.fling is not None and lib.moving(v):
            by = pos - self.synced
            if by:
                lib.shift(v, by)             # rows came in above or below
            lib.bounds(v, 0.0, top)
        else:
            lib.set(v, float(pos))
        dx = float(getattr(self, "dx", 0))
        if not (dx and lib.moving(glview.SIDE + n)):
            lib.set(glview.SIDE + n, dx)
        self.rolled = [pos, dx]

    synced = 0

    def sync(self):
        """Takes over where the chip has moved the list to. 1 if it had moved."""
        S = glview.STAGE
        if self.ROLL is None or self.rolled is None:
            return 0
        n = S.depth()
        old = getattr(self, self.ROLL)
        if self.fling is not None:
            setattr(self, self.ROLL, type(old)(S.lib.get(glview.ROLL + n)))
        self.synced = getattr(self, self.ROLL)
        if getattr(self, "dx", 0) and S.lib.moving(glview.SIDE + n):
            self.dx = S.lib.get(glview.SIDE + n)
        return self.synced != self.rolled[0]

    def roll(self, g, top, bottom, side=0):
        """What body() paints next scrolls. Returns the stretch of the screen worth painting:
        with the chip more than shows, so that the list can move without Python."""
        if not g.gl:
            return top, bottom
        n = glview.STAGE.depth()
        s = self.ROLL_SIGN
        pos = int(getattr(self, self.ROLL))
        terms = ((1, glview.ROLL + n, -1.0 * s),)
        dx = 0
        if side:
            terms = terms + ((0, glview.SIDE + n, 1.0),)
            dx = -int(self.dx)
        g.moving((0, top, g.size[0], bottom), terms, dx, s * pos)
        up = down = glview.AHEAD
        if self.fast * s > 0:
            down = glview.FAST
        elif self.fast:
            up = glview.FAST
        self.see = (top, bottom)
        return top - up, bottom + down

    def still(self, g):
        """What body() paints next stays in its place again."""
        if g.gl:
            g.fixed()

    def may(self, g, y1, y2, made):
        """Paint the row at y1..y2? Ready ones always; new ones a few at a time, those on the
        screen first."""
        if not g.gl or made:
            return 1
        seen = y2 > self.see[0] and y1 < self.see[1]
        if self.budget > 0 or (seen and time.time() > self.fresh_until and self.fling is None):
            self.budget = self.budget - 1
            return 1
        self.more = 1
        return 0

    def frame(self):
        """The finger moved: the chip moves the list, Python paints only when it runs out."""
        if self.on_chip() and self.pop is None and self.ROLL is not None and \
                self.rolled is not None:
            pos = getattr(self, self.ROLL)
            dx = getattr(self, "dx", 0)
            if pos != self.sent[0] or dx != self.sent[1]:
                self.sent = (pos, dx)
                S = glview.STAGE
                n = S.depth()
                S.lib.set(glview.ROLL + n, float(pos))
                S.lib.set(glview.SIDE + n, float(dx))
                if abs(pos - self.rolled[0]) < glview.AHEAD * 0.6 and \
                        cmp(dx, 0) == cmp(self.rolled[1], 0):
                    return
        tgui.CanvasView.frame(self)

    sent = (0, 0)

    def glide(self):
        """A fling. The chip runs it; here only new rows are added on the way."""
        f = self.fling
        if not self.on_chip() or self.ROLL is None or self.pop is not None:
            tgui.CanvasView.glide(self)
            return
        if f is None or self.tp is not None:
            self.fling = None
            return
        lib = glview.STAGE.lib
        v = glview.ROLL + glview.STAGE.depth()
        if len(f) == 2:
            f.append(1)
            lib.fling(v, f[0] * self.ROLL_SIGN * 1.0, 0.0, float(self.roll_max()))
            self.render()
        elif not lib.moving(v):
            self.sync()
            self.fling = None
            glview.STAGE.tell("fling")
            self.render()
            return
        else:
            f[0] = f[0] * 0.86            # what is left of the speed, for a tap that stops it
            if abs(lib.get(v) - self.rolled[0]) > glview.AHEAD * 0.4:
                self.render()
        self.later("ftimer", 0.05, self.glide)

    def paint(self, g, w, h):
        if KIT.sheet is None:
            g.clear(pal()["paper"])
            g.rectangle((0, 0, w, 56), fill=pal()["head"])
            KIT.load(self.draw)
            return
        pop = self.pop             # it can close while this paints
        if pop is None:
            self.body(g, w, h)
            self.toast(g, w, h)
            return
        if self.under is None or self.under.size != (w, h):
            self.body(g, w, h)
            veil(g, 0, 0, w, h, 0, 0, pop.DIM)
            self.under = graphics.Image.new((w, h))
            self.under.blit(self.buf)
        else:
            g.blit(self.under)
        self.hits = []
        self.hit(0, 0, w, h, self.close_pop)
        if self.kbd:
            h = h - KEYBOARD
        pop.paint(self, g, w, h)
        self.toast(g, w, h)

    def toast(self, g, w, h):
        v = getattr(self.app, "vol_look", None)
        if v is not None:
            P = pal()
            rr(g, 40, 70, w - 40, 114, 22, P["menu"])
            icon(g, "loud", 64, 92, P["icon"])
            rr(g, 88, 90, w - 108, 94, 2, P["line"])
            if v:
                rr(g, 88, 90, 88 + max((w - 196) * v / 100, 4), 94, 2, P["accent"])
            centred(g, w - 104, w - 44, 98, u"%d%%" % v, P["text"], "small")
        t = self.app.toast_text
        if not t:
            return
        P = pal()
        y = 62
        rr(g, 8, y, w - 8, y + 56, 10, P["menu"])
        txt(g, 20, y + 23, fit(g, t[0], "name", w - 40), P["link"], "name")
        txt(g, 20, y + 45, fit(g, t[1], "small", w - 40), P["text"], "small")

    # ------------------------------------------------ lines to drag

    shows = (0, 0)           # the part of the screen where a line can be taken
    grab = None              # [id, x1, x2, 0..1000] while a finger holds one

    def seek_line(self, g, x1, x2, y, id, pos, total, back, front):
        """A line with a knob; the finger can take it. Returns the second to show."""
        if self.grab is not None and self.grab[0] == id:
            pos = total * self.grab[3] / 1000
        kx = x1
        if total:
            kx = x1 + int((x2 - x1 - 14) * float(min(pos, total)) / total)
        rr(g, x1, y - 2, x2, y + 2, 2, back)
        if kx > x1:
            rr(g, x1, y - 2, kx + 6, y + 2, 2, front)
        disc(g, kx, y - 7, 14, front)
        top, bottom = self.shows
        if top < y < bottom:
            self.hit(x1 - 14, max(y - 18, top), x2 + 8, min(y + 18, bottom), ("seek", id, x1, x2))
        return pos

    def seek_pointer(self, kind, x, y):
        """1 while a finger holds a seek line."""
        if self.grab is None:
            a = self.press
            if kind != "down" or type(a) is not type(()) or a[0] != "seek":
                return 0
            self.grab = [a[1], a[2], a[3], 0]
            self.stop_timer("ltimer")
            self.stop_timer("ptimer")
            self.tp = None
            self.press = None
        id, x1, x2, v = self.grab
        self.grab[3] = min(max((x - x1 - 7) * 1000 / (x2 - x1 - 14), 0), 1000)
        if kind == "up":
            v = self.grab[3]
            self.grab = None
            self.app.voice.seek(id, v)
            self.render()
        else:
            self.frame()
        return 1

    # ------------------------------------------------ finger

    def pressed(self, a):
        return self.glow and self.press is not None and self.press == a

    def pointer(self, kind, x, y):
        if self.grab is not None:
            self.seek_pointer(kind, x, y)
            return
        if kind == "down":
            if self.on_chip():
                if self.sync():
                    self.render()        # so that hits lie where the rows are now
                if self.ROLL is not None and self.rolled is not None:
                    S = glview.STAGE
                    S.lib.set(glview.ROLL + S.depth(), float(getattr(self, self.ROLL)))
            self.glow = 0
            self.later("ptimer", 0.09, self.glow_on)
        elif kind == "up":
            self.stop_timer("ptimer")
        elif self.tp is not None and self.tp["mode"] is not None:
            self.glow = 0
        tgui.CanvasView.pointer(self, kind, x, y)
        if kind == "down":
            self.seek_pointer(kind, x, y)

    def glow_on(self):
        if self.tp is not None and self.tp["mode"] is None and self.press is not None:
            self.glow = 1
            self.render()

    def scroll_by(self, d):
        if self.pop is not None:
            return self.pop.scroll_by(d)
        return self.body_scroll(d)

    def body_scroll(self, d):
        return 0

    def hscroll_by(self, x0, y0, d):
        S = glview.STAGE
        if self.pop is not None:
            if self.pop.SIDE and self.on_chip():       # the drawer follows the finger
                self.pulled = max(0.0, min(1.0, self.pulled - d / float(self.pop.W)))
                S.lib.set(glview.POP, self.pulled)
            self.pop.sideways(self, x0, y0, d)
            return 0
        if self.body_hscroll(x0, y0, d):
            return 1
        if self.on_chip() and self.back_swipe(x0, y0) and self.tp is not None:
            S.drag_page(self.tp["x"] - x0)
        return 0

    pulled = 1.0              # how far the drawer is out

    def back_swipe(self, x0, y0):
        """May a finger that started here push this page away?"""
        return 1

    def body_hscroll(self, x0, y0, d):
        return 0

    def speed(self, x, old, now):
        """px per second of the finger that just left, sideways."""
        if old and now - old[0][0] > 0.01:
            return (x - old[0][1]) / (now - old[0][0])
        return 0

    def hfling(self, tp, x, y, old, now):
        S = glview.STAGE
        if self.on_chip() and self.pop is None and S.slide == "drag":
            v = self.speed(x, old, now)
            go = v > 300 or (x - tp["x0"] > S.size[0] * 0.4 and v > -300)
            S.drop_page(go)
            if go:
                self.app.net.later(0, self.go_back)
            return 1
        if self.on_chip() and self.pop is not None and self.pop.SIDE:
            v = self.speed(x, old, now)
            if v < -300 or (self.pulled < 0.5 and v < 300):
                self.close_pop()
            else:
                S.lib.anim(glview.POP, 1.0, 150)
            self.pulled = 1.0
            return 1
        if self.pop is not None:
            if self.pop.SIDE and x < tp["x0"] - 40:
                self.close_pop()
            return 1
        return self.body_hfling(tp, x, y, old, now)

    def body_hfling(self, tp, x, y, old, now):
        return 0

    def long_press(self, x, y, a):
        if self.pop is None:
            self.body_long(x, y, a)
        else:
            self.pop.hold(self, x, y, a)

    def body_long(self, x, y, a):
        pass

    # ------------------------------------------------ menus

    def open_pop(self, p, follow=0):
        """follow: a finger pulls it in (the drawer)."""
        self.pop = p
        self.under = None
        self.pulled = 1.0 - follow
        p.opened(self)
        if self.on_chip():
            glview.STAGE.open_pop(follow)
        self.render()

    def close_pop(self):
        self.pop = None
        self.under = None
        if self.on_chip():
            glview.STAGE.close_pop()
        self.render()

    def go_back(self):
        if self.pop is not None:
            self.close_pop()
            return
        tgui.CanvasView.go_back(self)

    def choose(self, act):
        """A line of a menu was tapped."""
        self.close_pop()
        act()

    def overflow(self):
        """The three dots: what the phone's Options menu would hold."""
        items = []
        skip = self.hidden_items()
        for it in appuifw.app.menu:
            if len(it) == 2 and callable(it[1]) and not (it[0] in skip):
                items.append((it[0], it[1]))
        if items:
            self.open_pop(Menu(items, None))

    def hidden_items(self):
        return [tr(u"Back")]

    # ------------------------------------------------ action bar

    def bar(self, g, w, title, sub=None, right=(), back=1):
        """56 px: arrow, title (and a line below), icons on the right: [(icon, action)]."""
        P = pal()
        g.rectangle((0, 0, w, 56), fill=P["head"])
        x = 18
        if back:
            self.round_press(g, 27, 28, self.go_back)
            icon(g, "back", 27, 28, WHITE)
            self.hit(0, 0, 54, 56, self.go_back)
            x = 66
        rx = w
        for name, act in right:
            rx = rx - 48
            self.round_press(g, rx + 24, 28, act)
            icon(g, name, rx + 24, 28, WHITE)
            self.hit(rx, 0, rx + 48, 56, act)
        if self.app.busy and sub is not None:
            sub = self.app.busy
        if sub:
            txt(g, x, 25, fit(g, title, "head", rx - x - 6), P["title"], "head")
            txt(g, x, 45, fit(g, sub, "small", rx - x - 6), P["sub"], "small")
        else:
            txt(g, x, 35, fit(g, title, "title", rx - x - 6), P["title"], "title")

    def find_bar(self, g, w, text, back, again):
        """The bar while searching: an arrow, what was typed, the cursor."""
        P = pal()
        g.rectangle((0, 0, w, 56), fill=P["head"])
        icon(g, "back", 27, 28, WHITE)
        self.hit(0, 0, 54, 56, back)
        t = prep(text)
        if t:
            t = t[-60:]
            while width(g, t, "name") > w - 90:
                t = t[1:]
            txt(g, 66, 34, t, WHITE, "name")
        else:
            txt(g, 68, 34, tr(u"Search"), P["sub"], "name")
        x = 66 + width(g, t, "name")
        g.rectangle((x, 17, x + 2, 40), fill=WHITE)
        self.hit(54, 0, w, 56, again)

    def round_press(self, g, cx, cy, act):
        if self.pressed(act):
            veil(g, cx - 21, cy - 21, cx + 21, cy + 21, 21, WHITE, 36)

    def button(self, g, x1, y1, x2, y2, label, colour, act):
        rr(g, x1, y1, x2, y2, 22, colour)
        if self.pressed(act):
            veil(g, x1, y1, x2, y2, 22, WHITE, 40)
        centred(g, x1, x2, (y1 + y2) / 2 + 6, label, WHITE, "name")
        self.hit(x1, y1, x2, y2, act)

    def row_press(self, g, x1, y1, x2, y2, a):
        if self.pressed(a):
            veil(g, x1, y1, x2, y2, 0, pal()["press"], 22)


STATS = [0, 0.0]
FAILS = [0]             # paintings the graphics chip refused


class Pop:
    DIM = 90
    SIDE = 0
    ENTER = "fade"            # with the graphics chip: fade, up or side
    off = 0
    max_off = 0

    def opened(self, v):
        pass

    def hold(self, v, x, y, a):
        """A long press on a."""

    def sideways(self, v, x0, y0, d):
        """A finger that started there moves sideways."""

    def scroll_by(self, d):
        old = self.off
        self.off = int(max(0, min(self.off + d, self.max_off)))
        return self.off != old


class Menu(Pop):
    """Lines with icons: below the three dots (at None), near a point, or with quick
    reactions on top."""
    ROW = 48

    def __init__(self, items, at, react=None):
        self.items = items
        self.at = at
        self.react = react         # (emoticons, callback)
        self.map = {}
        for t, ic in ICONS:
            self.map[tr(t)] = ic

    def paint(self, v, g, w, h):
        P = pal()
        mw = 190
        for it in self.items:
            mw = max(mw, width(g, prep(it[0]), "text") + 78)
        mw = min(mw, w - 24)
        top = 6
        rh = 0
        if self.react is not None:
            rh = 58
        full = len(self.items) * self.ROW + 12
        mh = min(full, h - 12 - rh)
        self.max_off = full - mh
        if self.at is None:
            x = w - mw - 6
        else:
            x = max(8, min(self.at[0] - mw / 2, w - mw - 8))
            top = max(6, min(self.at[1] - 40, h - mh - rh - 6))
        if rh:
            n = len(self.react[0])
            rw = n * 46 + 10
            rx = max(6, min(x, w - rw - 6))
            rr(g, rx, top, rx + rw, top + 50, 24, P["menu"])
            i = 0
            for e in self.react[0]:
                a = ("quick", i)
                ex = rx + 5 + i * 46
                if v.pressed(a):
                    veil(g, ex + 1, top + 3, ex + 45, top + 47, 22, P["press"], 30)
                k = tgui.emoji_k(e)
                if k >= 0:
                    emoji(g, ex + 1, top + 3, k, 44)
                v.hit(ex, top, ex + 46, top + 50,
                      lambda v=v, e=e, f=self.react[1]: v.choose(lambda e=e, f=f: f(e)))
                i = i + 1
            top = top + rh
        rr(g, x, top, x + mw, top + mh, 10, P["menu"])
        i = self.off / self.ROW
        y = top + 6 - self.off % self.ROW
        while i < len(self.items) and y < top + mh - 6:
            label, act = self.items[i][:2]
            ic = self.map.get(label)
            c = P["text"]
            icc = P["icon"]
            if ic == "del" or ic == "exit":
                c = P["red"]
                icc = c
            if y >= top + 2 and y + self.ROW <= top + mh + 8:
                go = lambda v=v, act=act: v.choose(act)
                k = (self, i)
                v.hit(x, y, x + mw, y + self.ROW, Tap(k, go))
                if v.glow and isinstance(v.press, Tap) and v.press.k == k:
                    veil(g, x, y, x + mw, y + self.ROW, 0, P["press"], 22)
                tx = x + 20
                if ic is not None:
                    icon(g, ic, x + 28, y + 24, icc)
                    tx = x + 56
                txt(g, tx, y + 30, fit(g, label, "text", x + mw - tx - 10), c, "text")
            y = y + self.ROW
            i = i + 1


class Tap:
    """An action that keeps its identity from one painting to the next."""

    def __init__(self, k, act):
        self.k = k
        self.act = act

    def __call__(self):
        self.act()

    def __eq__(self, o):
        return isinstance(o, Tap) and o.k == self.k

    def __ne__(self, o):
        return not self.__eq__(o)


class Grid(Pop):
    """Emoji to pick from, in a sheet from the bottom. cells: [(emoticon, callback)]."""
    ENTER = "up"

    def __init__(self, title, cells, link=None):
        self.title = title
        self.cells = cells
        self.link = link           # (label, action) at the right of the title

    def paint(self, v, g, w, h):
        P = pal()
        N = w / 50
        rows = (len(self.cells) + N - 1) / N
        full = rows * 50 + 8
        view = min(full, 300, h - 110)
        self.max_off = full - view
        y0 = h - view - 46
        rr(g, 0, y0, w, h + 20, 14, P["menu"])
        txt(g, 18, y0 + 30, fit(g, self.title, "name", w - 36), P["link"], "name")
        if self.link is not None:
            t = self.link[0]
            tw = width(g, t, "name")
            txt(g, w - 18 - tw, y0 + 30, t, P["grey"], "name")
            v.hit(w - 36 - tw, y0, w, y0 + 44, Tap((self, "link"), lambda v=v, a=self.link[1]:
                                                   v.choose(a)))
        top = y0 + 44
        i = 0
        for e, act in self.cells:
            y = top + (i / N) * 50 - self.off
            x = 5 + (i % N) * 50
            if y > top - 25 and y < h - 10:
                if type(e) is type(0):
                    k = e
                else:
                    k = tgui.emoji_k(e)
                if y >= top - 2:
                    if k >= 0:
                        emoji(g, x + 3, y + 3, k, 44)
                    else:
                        centred(g, x, x + 50, y + 32, u"?", P["grey"], "title")
                    v.hit(x, y, x + 50, y + 50, lambda v=v, act=act: v.choose(act))
            i = i + 1


class ListPop(Pop):
    """A titled list to choose from, in the middle of the screen: [(label, callback)].
    on: the line that holds now, marked with a filled ring."""

    def __init__(self, title, items, on=None):
        self.title = title
        self.items = items
        self.on = on
        if on is not None and on > 4:
            self.off = (on - 4) * 48


    def paint(self, v, g, w, h):
        P = pal()
        full = len(self.items) * 48
        view = min(full, h - 170)
        self.max_off = full - view
        self.off = min(self.off, self.max_off)
        y0 = (h - view - 64) / 2
        rr(g, 20, y0, w - 20, y0 + view + 64, 12, P["menu"])
        txt(g, 40, y0 + 34, fit(g, self.title, "head", w - 80), P["text"], "head")
        top = y0 + 52
        i = 0
        for label, act in self.items:
            y = top + i * 48 - self.off
            if y >= top - 4 and y + 40 <= top + view:
                k = Tap((self, i), lambda v=v, act=act: v.choose(act))
                if v.pressed(k):
                    veil(g, 20, y, w - 20, y + 48, 0, P["press"], 22)
                x = 40
                if self.on is not None:
                    if i == self.on:
                        icon(g, "ron", 52, y + 24, P["link"])
                    else:
                        icon(g, "roff", 52, y + 24, P["icon"])
                    x = 78
                txt(g, x, y + 30, fit(g, label, "text", w - 40 - x), P["text"], "text")
                v.hit(20, y, w - 20, y + 48, k)
            i = i + 1


class Drawer(Pop):
    """Telegram's side menu; slides in."""
    SIDE = 1
    ENTER = "side"
    DIM = 100
    W = 292

    def __init__(self, app, items):
        self.app = app
        self.items = items
        self.img = None
        self.look = None           # what the picture shows
        self.x = -self.W
        self.t0 = None

    def opened(self, v):
        self.t0 = time.time()

    def paint(self, v, g, w, h):
        P = pal()
        cl = self.app.client
        me = "u%d" % (cl.me or 0)
        p = cl.peer(me)
        look = (h, self.app.avatars.state(me, p.get("photo_id") or 0, 60))
        if self.look != look:
            self.look = look
            im = graphics.Image.new((self.W, h))
            im.clear(P["drawer"])
            d = SafeDraw(im)
            d.rectangle((0, 0, self.W, 140), fill=P["head"])
            name = to_u(p.get("name") or cl.peer_name(me))
            sub = u""
            if p.get("phone"):
                sub = u"+" + to_u(p["phone"])
            elif p.get("username"):
                sub = u"@" + to_u(p["username"])
            self.app.avatars.draw(d, me, name, p.get("photo"), 16, 16, 60)
            txt(d, 17, 103, fit(d, name, "name", self.W - 34), WHITE, "name")
            txt(d, 17, 124, fit(d, sub, "small", self.W - 34), P["sub"], "small")
            y = 148
            for label, ic, act in self.items:
                if label is None:
                    d.rectangle((0, y + 3, self.W, y + 4), fill=P["line"])
                    y = y + 8
                    continue
                icon(d, ic, 30, y + 22, P["icon"])
                txt(d, 66, y + 28, fit(d, label, "name", self.W - 80), P["text"], "name")
                y = y + 44
            self.img = im
        f = 1.0                 # the graphics chip moves the whole menu
        if not g.gl:
            f = min(1.0, (time.time() - self.t0) / 0.2)
        x = int(-self.W * (1 - f) * (1 - f))
        g.blit(self.img, target=(x, 0))
        if f < 1.0:
            v.later("atimer", 0.01, v.render)
            return
        v.hit(0, 0, self.W, h, ("none",))
        y = 148
        for label, ic, act in self.items:
            if label is None:
                y = y + 8
                continue
            k = Tap((self, label), lambda v=v, act=act: v.choose(act))
            if v.pressed(k):
                veil(g, 0, y, self.W, y + 44, 0, P["press"], 22)
            v.hit(0, y, self.W, y + 44, k)
            y = y + 44


# ---------------------------------------------------------------- chat list

class ChatList(View, OldChatListView):
    ROLL = "px"
    HEADER_H = 56
    TABS_H = 44
    ROW_H = 72

    def __init__(self, app):
        OldChatListView.__init__(self, app)
        self.near = {}
        self.pos = {}            # scroll position per tab
        self.dx = 0.0            # the page follows the finger sideways
        self.slide = None        # [from, start time] while it settles
        self.find = None         # the search text while searching
        self.found = []

    def fresh(self):
        self.near = {}

    def rows_of(self, tab):
        if self.find is not None:
            return self.found
        if self.archived:
            return self.app.archived_rows()
        return self.app.tab_rows(tab)

    def top_h(self):
        if self.archived or self.find is not None:
            return 56
        return 56 + self.TABS_H

    # ------------------------------------------------ rows

    def row_strip(self, tab, i, r):
        n = self.near.get((tab, i))
        if n is not None:
            return n
        k = self.row_key(r)
        im = CACHE.get(k)
        if im is None:
            w = self.size()[0]
            im = graphics.Image.new((w, self.ROW_H))
            self.paint_strip(SafeDraw(im), w, r)
            CACHE.put(self.row_key(r), im)
        self.near[(tab, i)] = im
        return im

    def row_key(self, r):
        app = self.app
        if r.get("archived_row"):
            return ("arch", tgui.DARK, r["unread"], r["preview"])
        if r.get("look"):
            return ("look", tgui.DARK, r["look"])
        key = r["key"]
        cl = app.client
        p = cl.peer(key)
        return ("row", tgui.DARK, key, cl.peer_name(key), r.get("preview"), r.get("sender"),
                r.get("time"), r.get("unread"), r.get("mark"), r.get("muted"), r.get("out"),
                r.get("top", 0) <= (r.get("read_out") or 0), r.get("online"), r.get("pinned"),
                app.drafts.get(key), cl.typing_text(key) is not None,
                app.avatars.state(key, p.get("photo_id") or 0, 54))

    def paint_strip(self, g, w, r):
        P = pal()
        app = self.app
        cl = app.client
        g.clear(P["paper"])
        g.line((76, 71, w, 71), outline=P["line"])
        right = w - 14
        x = 76
        badge = u""
        if r.get("unread"):
            badge = unicode(str(r["unread"]))
        elif r.get("mark"):
            badge = u" "
        if r.get("look"):
            disc(g, 10, 9, 54, P["accent"])
            icon(g, "search", 37, 36, WHITE)
            txt(g, x, 30, fit(g, r["look"], "name", right - x), P["name"], "name")
            txt(g, x, 54, fit(g, tr(u"Look up on Telegram"), "prev", right - x), P["grey"], "prev")
        elif r.get("archived_row"):
            app.avatars.draw(g, "archived", u"", None, 10, 9, 54, "archived")
            txt(g, x, 30, tr(u"Archived chats"), P["name"], "name")
            txt(g, x, 54, fit(g, r["preview"], "prev", right - x - 60), P["grey"], "prev")
        else:
            key = r["key"]
            p = cl.peer(key)
            kind = p["kind"]
            name = cl.peer_name(key)
            special = None
            if kind == "self":
                special = "saved"
                name = tr(u"Saved Messages")
            app.avatars.draw(g, key, name, p.get("photo"), 10, 9, 54, special)
            if r.get("online") and not special:
                disc(g, 48, 47, 18, P["paper"])
                disc(g, 51, 50, 12, P["green"])
            rt = r.get("time", u"")
            tw = width(g, rt, "small")
            g.text((right - tw, 28), rt, fill=P["grey"], font=font("small"))
            nr = right - tw - 6
            if r.get("out") and r.get("read_out") is not None and not r.get("contact_row") and \
                    not special:
                ticks(g, nr - 18, 17, r, r["top"] <= r.get("read_out", 0), P["tick"])
                nr = nr - 24
            nx = x
            if not r.get("contact_row"):
                if kind == "channel":
                    stamp(g, "horn", nx, 15, P["name"])
                    nx = nx + 21
                elif kind in ("group", "supergroup"):
                    stamp(g, "group17", nx, 14, P["name"])
                    nx = nx + 21
            if r.get("muted"):
                nr = nr - 20
            name = fit(g, name, "name", nr - nx)
            txt(g, nx, 30, name, P["name"], "name")
            if r.get("muted"):
                stamp(g, "mute", nx + width(g, name, "name") + 4, 16, P["muted"])
            maxw = right - x
            if badge:
                maxw = maxw - max(width(g, badge, "smallb") + 14, 24) - 8
            elif r.get("pinned") and not r.get("contact_row"):
                stamp(g, "pin", right - 20, 39, P["muted"])
                maxw = maxw - 28
            y = 54
            draft = app.drafts.get(key)
            if draft:
                s = tr(u"Draft") + u": "
                g.text((x, y), s, fill=P["red"], font=font("prev"))
                sw = width(g, s, "prev")
                txt(g, x + sw, y, fit(g, draft, "prev", maxw - sw), P["grey"], "prev")
            elif cl.typing_text(key) is not None:
                txt(g, x, y, fit(g, r.get("preview", u""), "prev", maxw), P["link"], "prev")
            else:
                s = prep(r.get("sender", u""))
                if s and not special:
                    s = fit(g, s, "prev", maxw / 2) + u": "
                    sw = width(g, s, "prev")
                    txt(g, x, y, s, P["sender"], "prev")
                    x = x + sw
                    maxw = maxw - sw
                txt(g, x, y, fit(g, r.get("preview", u""), "prev", maxw), P["grey"], "prev")
        if badge:
            bw = max(width(g, badge, "smallb") + 14, 24)
            c = P["badge"]
            if r.get("muted") or r.get("archived_row"):
                c = P["muted"]
            rr(g, right - bw, 36, right, 60, 12, c)
            centred(g, right - bw, right, 53, badge, WHITE, "smallb")

    def page(self, g, w, h, tab, x0, px, hits):
        """The rows of one tab, moved x0 to the side and scrolled px down."""
        RH = self.ROW_H
        y0 = self.top_h()
        rows = self.rows_of(tab)
        lo, hi = y0, h
        if g.gl:
            if tab == self.tab:
                lo, hi = self.roll(g, y0, h, 1)
            else:                                 # the neighbour stands still, but for the side
                g.moving((0, y0, w, h), ((0, glview.SIDE + glview.STAGE.depth(), 1.0),),
                         -int(self.dx))
        i = max((int(px) + lo - y0) / RH, 0)
        y = y0 - int(px) + i * RH
        while i < len(rows) and y < hi:
            if self.may(g, y, y + RH, self.near.has_key((tab, i)) or
                        CACHE.has(self.row_key(rows[i]))):
                g.blit(self.row_strip(tab, i, rows[i]), target=(x0, y))
            if hits and y < h and y + RH > y0:
                self.hit(0, max(y, y0), w, min(y + RH, h), ("row", i))
                self.row_press(g, 0, max(y, y0), w, min(y + RH, h), ("row", i))
            y = y + RH
            i = i + 1
        if not rows:
            P = pal()
            if self.find is not None:
                msg = tr(u"No results")
                if not self.find:
                    msg = tr(u"Search chats and contacts")
            elif self.archived:
                msg = tr(u"No archived chats")
            else:
                msg = self.app.empty_text(tab)
            centred(g, x0, x0 + w, y0 + 120, msg, P["grey"], "text")

    def body(self, g, w, h):
        P = pal()
        y0 = self.top_h()
        g.rectangle((0, y0, w, h), fill=P["paper"])
        tabs = self.app.tabs()
        if self.tab >= len(tabs):
            self.tab = 0
        rows = self.rows_of(self.tab)
        self.max_px = max(len(rows) * self.ROW_H - (h - y0), 0)
        self.px = max(0.0, min(self.px, float(self.max_px)))
        plain = self.archived or self.find is not None
        if self.px > self.max_px - 4 * self.ROW_H and not plain and rows:
            self.app.near_end(self.tab)
        dx = int(self.dx)
        self.page(g, w, h, self.tab, dx, self.px, not dx)
        if dx and not plain:
            o = self.tab + 1
            x = dx + w
            if dx > 0:
                o = self.tab - 1
                x = dx - w
            if 0 <= o < len(tabs):
                self.page(g, w, h, o, x, self.pos.get(o, 0.0), 0)
        self.still(g)
        if not plain:
            if self.pressed(self.app.new_chat):
                c = tgui.mix(P["accent"], WHITE, 2, 10)
            else:
                c = P["accent"]
            stamp(g, "fab", w - 78, h - 76, 0)
            disc(g, w - 70, h - 70, 56, c)
            icon(g, "edit", w - 42, h - 42, WHITE)
            self.hit(w - 74, h - 74, w, h, self.app.new_chat)
        if self.find is not None:
            self.find_bar(g, w, self.find, self.go_back, self.refocus)
        elif self.archived:
            self.bar(g, w, tr(u"Archived chats"))
        else:
            self.list_bar(g, w, tabs)
        self.ahead_soon()

    def list_bar(self, g, w, tabs):
        P = pal()
        app = self.app
        title = u"RetroTele"
        if app.busy:
            title = app.busy
        elif not app.is_online:
            title = tr(u"Waiting for network...")
        g.rectangle((0, 0, w, 56 + self.TABS_H), fill=P["head"])
        self.round_press(g, 27, 28, self.drawer)
        icon(g, "menu", 27, 28, WHITE)
        self.hit(0, 0, 54, 56, self.drawer)
        title = fit(g, title, "title", w - 174)
        txt(g, 70, 35, title, P["title"], "title")
        x = 70 + width(g, title, "title") + 28         # sun or moon, right after the name
        self.round_press(g, x, 28, self.theme)
        icon(g, tgui.DARK and "sun" or "moon", x, 28, WHITE)
        self.hit(x - 24, 0, x + 24, 56, self.theme)
        self.round_press(g, w - 27, 28, self.search)
        icon(g, "search", w - 27, 28, WHITE)
        self.hit(w - 54, 0, w, 56, self.search)
        if self.near.get("tabs") is None:
            badges = app.tab_badges()
            xs = []
            x = 6
            i = 0
            for t in tabs:
                label = fit(g, t[0], "tab", 150)
                n = u""
                if badges[i]:
                    n = unicode(str(badges[i]))
                lw = width(g, label, "tab")
                tw = lw + 28
                if n:
                    tw = tw + max(width(g, n, "tiny") + 10, 20) + 6
                xs.append([x, tw, label, n, lw])
                x = x + tw
                i = i + 1
            if x < w - 6:
                extra = (w - 6 - x) / len(xs)
                i = 0
                for e in xs:
                    e[0] = e[0] + extra * i
                    e[1] = e[1] + extra
                    i = i + 1
                x = w
            self.near["tabs"] = xs
            self.tabs_w = x + 6
        xs = self.near["tabs"]
        x, tw = xs[self.tab][:2]
        if self.tab_follow:
            want = x + tw / 2 - w / 2
            self.tab_scroll = want
            self.tab_follow = 0
        self.tab_scroll = max(0, min(self.tab_scroll, max(self.tabs_w - w, 0)))
        i = 0
        for x, tw, label, n, lw in xs:
            xx = x - self.tab_scroll
            if xx + tw >= 0 and xx <= w:
                on = i == self.tab
                c = P["tab"]
                if on:
                    c = P["tabon"]
                iw = lw
                bw = 0
                if n:
                    bw = max(width(g, n, "tiny") + 10, 20)
                    iw = lw + 6 + bw
                lx = xx + (tw - iw) / 2
                if self.pressed(("tab", i)):
                    veil(g, xx + 2, 58, xx + tw - 2, 96, 8, WHITE, 26)
                txt(g, lx, 83, label, c, "tab")
                if n:
                    rr(g, lx + lw + 6, 68, lx + lw + 6 + bw, 88, 10, c)
                    centred(g, lx + lw + 6, lx + lw + 6 + bw, 83, n, P["head"], "tiny")
                if on:
                    # the underline moves with the page
                    ux = lx
                    uw = iw
                    if self.dx:
                        o = i + 1
                        f = -self.dx / w
                        if self.dx > 0:
                            o = i - 1
                            f = self.dx / w
                        if 0 <= o < len(xs):
                            ox, otw, ol, on2, olw = xs[o]
                            oiw = olw
                            if on2:
                                oiw = olw + 6 + max(width(g, on2, "tiny") + 10, 20)
                            olx = ox - self.tab_scroll + (otw - oiw) / 2
                            ux = int(ux + (olx - ux) * f)
                            uw = int(uw + (oiw - uw) * f)
                    if g.gl:
                        self.underline(g, w, xs, i, lx, iw, P)
                    else:
                        rr4(g, ux, 96, ux + uw, 100, (4, 4, 0, 0), P["tabon"], P["head"])
                self.hit(max(xx, 0), 56, min(xx + tw, w), 100, ("tab", i))
            i = i + 1

    def underline(self, g, w, xs, i, lx, iw, P):
        """On the chip: its place and width follow the page by themselves."""
        n = glview.SIDE + glview.STAGE.depth()
        terms = ()
        o = i + 1
        if self.dx > 0:
            o = i - 1
        if self.dx and 0 <= o < len(xs):
            ox, otw, ol, on2, olw = xs[o]
            oiw = olw
            if on2:
                oiw = olw + 6 + max(width(g, on2, "tiny") + 10, 20)
            f = -1.0 / w
            if self.dx > 0:
                f = 1.0 / w
            terms = ((0, n, (ox - self.tab_scroll + (otw - oiw) / 2 - lx) * f),
                     (2, n, (oiw - iw) * f))
        g.moving((0, 96, w, 100), terms)
        g.flat(lx, 96, iw, 8, P["tabon"], 1.0, 4)
        g.fixed()

    # ------------------------------------------------ rows made ahead of the finger

    def ahead_soon(self):
        if self.itimer is None and self.pop is None and not self.more:
            self.later("itimer", 0.08, self.ahead)

    def ahead(self):
        """Paints the rows just below and above the screen, one per turn."""
        if NOW[0] is not self or self.app.view is not self:
            return
        rows = self.rows_of(self.tab)
        first = int(self.px) / self.ROW_H
        for d in (9, 10, 11, 12, 13, 14, 15, 16, -1, -2, -3):
            i = first + d
            if 0 <= i < len(rows) and not self.near.has_key((self.tab, i)):
                self.row_strip(self.tab, i, rows[i])
                self.later("itimer", 0.02, self.ahead)
                return
        if self.on_chip() and not self.archived and self.find is None:
            for t in (self.tab + 1, self.tab - 1):         # a swipe shows them at once
                if 0 <= t < len(self.app.tabs()):
                    rows = self.rows_of(t)
                    first = int(self.pos.get(t, 0.0)) / self.ROW_H
                    for i in range(first, min(first + 9, len(rows))):
                        if not self.near.has_key((t, i)):
                            self.row_strip(t, i, rows[i])
                            self.later("itimer", 0.02, self.ahead)
                            return

    # ------------------------------------------------ moving

    def body_scroll(self, d):
        old = self.px
        self.px = max(0.0, min(self.px + d, float(self.max_px)))
        return self.px != old

    def body_hscroll(self, x0, y0, d):
        w = self.size()[0]
        if self.archived or self.find is not None:
            return 0
        if y0 < self.top_h():
            if y0 >= 56:
                self.tab_scroll = max(0, min(self.tab_scroll + int(d), max(self.tabs_w - w, 0)))
            return 1
        self.slide = None
        dx = self.dx - d
        n = len(self.app.tabs())
        if self.on_chip() and self.tab == 0 and dx > 0 and self.dx <= 0 and self.tp is not None \
                and self.tp["x"] - x0 > 0:
            self.dx = 0.0
            self.drawer(1)                    # nothing on that side but the menu
            return 1
        if (dx > 0 and self.tab == 0) or (dx < 0 and self.tab == n - 1):
            dx = 0.0
        self.dx = max(-w, min(w, dx))
        return 1

    def body_hfling(self, tp, x, y, old, now):
        if self.archived or self.find is not None:
            if x - tp["x0"] > 80:
                self.app.net.later(0, self.go_back)
            return 1
        if not self.dx:
            return 1
        w = self.size()[0]
        v = 0
        if old and now - old[0][0] > 0.01:
            v = (x - old[0][1]) / (now - old[0][0])
        go = abs(self.dx) > w * 0.4 or (abs(v) > 300 and (v > 0) == (self.dx > 0))
        if go:
            to = self.tab + 1
            nx = self.dx + w
            if self.dx > 0:
                to = self.tab - 1
                nx = self.dx - w
            self.switch(to)
            self.dx = nx
        self.slide = [self.dx, time.time()]
        self.settle()
        return 1

    def settle(self):
        s = self.slide
        if s is None:
            return
        if self.on_chip():
            S = glview.STAGE
            if len(s) == 2:                    # the chip does the way back
                s.append(1)
                self.render()
                S.lib.anim(glview.SIDE + S.depth(), 0.0, 200)
                self.later("atimer", 0.22, self.settle)
                return
            self.dx = 0.0
            self.slide = None
            S.tell("tabs")
            S.lib.set(glview.SIDE + S.depth(), 0.0)
            self.render()
            return
        f = min(1.0, (time.time() - s[1]) / 0.18)
        self.dx = s[0] * (1 - f) * (1 - f)
        if f >= 1.0:
            self.dx = 0.0
            self.slide = None
        else:
            self.later("atimer", 0.01, self.settle)
        self.render()

    def switch(self, to):
        self.pos[self.tab] = self.px
        self.tab = to
        self.cur = 0
        self.px = self.pos.get(to, 0.0)
        self.tab_follow = 1
        self.app.tab_changed(to)

    def touch_act(self, a):
        if a[0] == "row":
            rows = self.rows_of(self.tab)
            if a[1] < len(rows):
                self.cur = a[1]
                r = rows[a[1]]
                if self.find is not None:
                    self.end_search()
                if r.get("look"):
                    self.app.lookup(tgui_bytes(r["look"]))
                else:
                    self.app.open_row(r)
        elif a[0] == "tab" and a[1] != self.tab:
            w = self.size()[0]
            side = w
            if a[1] < self.tab:
                side = -w
            near = abs(a[1] - self.tab) == 1
            self.switch(a[1])
            if near:
                self.dx = float(side)
                self.slide = [self.dx, time.time()]
                self.settle()
            else:
                self.draw()

    def theme(self):
        self.app.set_dark(not tgui.DARK)

    def show_archived(self):
        self.pos["all"] = self.px
        OldChatListView.show_archived(self)

    def close_archived(self):
        self.archived = 0
        self.px = self.pos.get("all", 0.0)
        self.app.archived_closed()
        self.draw()

    def body_long(self, x, y, a):
        """Long press on a chat: what can be done with it."""
        if type(a) is not type(()) or a[0] != "row":
            return
        rows = self.rows_of(self.tab)
        if a[1] >= len(rows) or rows[a[1]].get("archived_row") or rows[a[1]].get("look"):
            return
        r = rows[a[1]]
        app = self.app
        key = r["key"]
        self.cur = a[1]
        import tgsets
        items = tgsets.chat_items(app, r)
        self.open_pop(Menu(items, (x, y)))

    # ------------------------------------------------ side menu

    def drawer(self, follow=0):
        import tgsets
        app = self.app
        me = "u%d" % (app.client.me or 0)
        items = [(tr(u"New group"), "group", lambda app=app: tgsets.new_group(app)),
                 (tr(u"New channel"), "horn24", lambda app=app: tgsets.new_channel(app)),
                 (tr(u"Contacts"), "person", self.contacts),
                 (tr(u"Saved Messages"), "bookmark", lambda app=app, me=me: app.open_chat(me)),
                 (tr(u"Archived chats"), "archive", self.show_archived),
                 (None, None, None),
                 (tr(u"Settings"), "gear", app.settings),
                 (tr(u"Mark all read"), "readall", app.mark_tab_read),
                 (tr(u"Refresh"), "refresh", app.refresh_all),
                 (tr(u"Exit"), "exit", app.exit)]
        self.open_pop(Drawer(app, items), follow)

    def contacts(self):
        n = len(self.app.tabs()) - 1
        if self.tab != n:
            self.switch(n)
            self.draw()

    # ------------------------------------------------ search in the action bar

    ed = None

    def search(self):
        self.find = u""
        self.found = []
        self.pos["find"] = self.px
        self.px = 0.0
        try:
            self.ed = Editor(u"")
        except:
            self.find = None
            self.app.search()
            return
        tgui.right_key(self.end_search)
        self.draw()
        self.look_search(self.ed)

    def look_search(self, ed):
        if self.ed is not ed:
            return
        if self.app.view is not self:
            self.end_search()
            return
        ed.poll(360, 614)
        self.app.net.later(ed.EVERY, lambda self=self, ed=ed: self.look_search(ed))

    kbd = 0
    cursor = 0

    def typed(self, kbd, cur, text):
        if text != self.find:
            self.find = text
            self.found = self.app.find_rows(text)
            self.px = 0.0
            self.draw()
        elif kbd != self.kbd or cur != self.cursor:
            self.kbd = kbd
            self.cursor = cur
            self.draw()

    def end_search(self):
        ed = self.ed
        self.ed = None
        self.find = None
        self.found = []
        self.kbd = 0
        if ed is not None:
            ed.close()
        self.px = self.pos.get("find", 0.0)
        tgui.right_key(self.app.exit, u"Exit")
        if self.app.view is self:
            self.draw()

    def refocus(self):
        """The keyboard was closed: open it again on the same text."""
        ed = self.ed
        if ed is not None and not self.kbd:
            t = ed.get()
            ed.close()
            self.ed = Editor(t)
            self.look_search(self.ed)


def tgui_bytes(t):
    return to_u(t).encode("utf-8")


# ---------------------------------------------------------------- typing

class Editor:
    """The phone's own text input for a field this module paints: tgbox.pyd's editor, one
    pixel small (see native/tgbox). Stands in for retrotele.InlineEditor."""
    EVERY = 0.1

    def __init__(self, text):
        import tgbox
        self.mod = tgbox
        self.view = NOW[0]
        t = to_u(text).replace(u"\n", u"\u2029")
        # 0x200000 split screen keyboard, 0x400000 open it at once
        self.box = tgbox.open(t, pal()["field"], pal()["field"], 17, 22, 5, 0x600000)
        self.placed = 0
        self.start = len(t)

    def poll(self, w, h):
        if not self.placed:
            self.placed = 1
            self.mod.poll(self.box, w - 2, 120, 240, 22)
            k = self.mod.look(self.box, self.start)
        else:
            k = self.mod.look(self.box)
        self.view.typed(k[0], k[1], k[2].replace(u"\u2029", u"\n"))
        return (1, 0)

    def get(self):
        return self.mod.look(self.box)[2].replace(u"\u2029", u"\n")

    def cursor(self, n):
        self.mod.look(self.box, n)

    def add(self, text):
        self.mod.add(self.box, to_u(text).replace(u"\n", u"\u2029"))

    def reset(self):
        """Empties the field and keeps the keyboard open."""
        self.mod.set(self.box, u"")

    def close(self):
        box = self.box
        self.box = None
        if box is not None:
            self.mod.close(box)


def wrap_at(g, t, f, maxw):
    """Like tgui.wrap, but [(start, end)] into t: t must hold no surrogate pairs."""
    out = []
    pos = 0
    for para in t.split(u"\n"):
        a = pos
        end = pos + len(para)
        while 1:
            rest = t[a:end]
            n = tgui._fit_count(g, rest, f, maxw)
            if n >= len(rest):
                out.append((a, end))
                break
            n = max(n, 1)
            cut = rest.rfind(u" ", 0, n + 1)
            if cut <= 0:
                out.append((a, a + n))
                a = a + n
            else:
                out.append((a, a + cut + 1))
                a = a + cut + 1
        pos = end + 1
    return out


# ---------------------------------------------------------------- chat

class Chat(View, OldChatView):
    ROLL = "up_px"
    ROLL_SIGN = -1

    def roll_max(self):
        return self.max_up

    HEADER_H = 56
    INPUT_H = 50
    PAD = 11
    R = 16

    def __init__(self, app, key):
        OldChatView.__init__(self, app, key)
        self.near = {}
        self.list = []           # from the newest: [kind, data, height, message index]
        self.lays = {}
        self.text = u""
        self.cursor = 0
        self.blink = 0
        self.flash = None        # message id shown brighter after a jump
        self.newest = None
        self.want = None         # a message index to bring on the screen
        self.marks = None        # {id: 1} while messages are being selected

    # ------------------------------------------------ data

    def fresh(self):
        self.near = {}
        app = self.app
        msgs = self.messages()
        cl = app.client
        group = cl.is_group(self.key_)
        w = self.size()[0]
        g = SafeDraw(MEASURE[0] or measure())
        out = []
        n = len(msgs)
        i = n - 1
        grown = 0
        after = 1
        while i >= 0:
            m = msgs[i]
            older = None
            newer = None
            if i > 0:
                older = msgs[i - 1]
            if i < n - 1:
                newer = msgs[i + 1]
            first = not self.together(older, m)
            last = not self.together(m, newer)
            lay = self.lay(g, m, w, group and not self.mine(m), first, last)
            gap = 2
            if first:
                gap = 7
            if self.newest is not None and after:
                if m["id"] == self.newest:
                    after = 0
                else:
                    grown = grown + lay["h"] + gap
            out.append(["msg", (m, lay), lay["h"] + gap, i])
            if older is None or self.day(older) != self.day(m):
                out.append(["day", tgui.day_label(m["date"], cl.server_time(), app.tz), 38, -1])
            i = i - 1
        if grown and not after and self.mine(msgs[-1]):
            self.up_px = 0.0                        # what you just sent comes into sight
            self.fling = None
        elif self.up_px > 30 and grown and not after:
            self.up_px = self.up_px + grown         # new messages do not move what you read
        if n:
            self.newest = msgs[-1]["id"]
        self.list = out
        self.total = 0
        for it in out:
            self.total = self.total + it[2]

    def mine(self, m):
        """On the right side? Telegram does not mark your own notes in Saved Messages."""
        if m["out"]:
            return 1
        me = "u%d" % (self.app.client.me or 0)
        return self.key_ == me and m.get("from_key") == me and not m.get("fwd")

    def day(self, m):
        return time.gmtime(m["date"] + self.app.tz)[:3]

    def together(self, a, b):
        """Do two neighbours belong to one block of messages?"""
        if a is None or b is None or a["service"] or b["service"]:
            return 0
        return (a.get("from_key") == b.get("from_key") and not a["out"] == (not b["out"]) and
                abs(b["date"] - a["date"]) < 900 and self.day(a) == self.day(b))

    def lay(self, g, m, w, face, first, last):
        """Size and lines of one message (cached). face: room for the sender's picture."""
        app = self.app
        size = app.text_size()
        rs = []
        for r in m.get("reactions") or []:
            rs.append((r["emoji"], r["count"], r.get("chosen", 0)))
        ps = None
        pol = m.get("poll")
        if pol is not None:
            ps = []
            for a in pol.get("answers", []):
                ps.append((a.get("voters", 0), a.get("chosen", 0)))
            ps = (pol.get("total", 0), tuple(ps))
        q = None
        if m.get("reply_to"):
            q = app.quote_for(self.key_, m["reply_to"])
        k = (m["id"], m["text"], m["media"], m.get("edited"), tuple(rs), ps, q, size, face,
             first, last, w, app.tz, self.mine(m), m.get("from"), app.shop() is not None)
        lay = self.lays.get(k)
        if lay is None:
            if len(self.lays) > 900:
                self.lays = {}
            lay = self.new_lay(g, m, w, face, first, last, rs, q, size)
            lay["k"] = k
            self.lays[k] = lay
        return lay

    def new_lay(self, g, m, w, face, first, last, rs, q, size):
        if m["service"]:
            lines = wrap(g, m["text"], "small", w - 90, 4)
            lw = 0
            for l in lines:
                lw = max(lw, width(g, l, "small"))
            return {"service": 1, "lines": lines, "w": lw + 24, "h": len(lines) * 18 + 10}
        P = self.PAD
        mf, lh, base = tgui.TEXT_SIZES[size][1:]
        room = w - 66
        if face:
            room = w - 54 - 34
        inner = room - 2 * P
        meta = self.app.hhmm(m["date"])
        if m.get("edited"):
            meta = tr(u"edited") + u" " + meta
        mw = width(g, meta, "tiny")
        if self.mine(m):
            mw = mw + 23
        parts = []         # (kind, height, width, data)
        st = None
        if self.app.shop() is not None:
            st = m.get("st")                 # its picture; else a sticker is its emoji
        if face and first and st is None:
            t = fit(g, m["from"], "smallb", inner)
            parts.append(("name", 20, width(g, t, "smallb"), t))
        if m.get("fwd"):
            t = fit(g, tr(u"Forwarded from %s") % to_u(m["fwd"]), "small", inner)
            parts.append(("fwd", 20, width(g, t, "small"), t))
        if q is not None:
            a = fit(g, q[0], "smallb", inner - 18)
            b = fit(g, q[1], "small", inner - 18)
            parts.append(("reply", 46, max(width(g, a, "smallb"), width(g, b, "small")) + 20,
                          (a, b)))
        big = None
        body = prep(m["text"])
        if st is not None:
            pass
        elif m.get("sticker") is not None:
            big = prep(m["sticker"])[:1]
        elif body and not m["media"] and len(body) <= 3:
            big = body
        if big:
            for c in big:
                if not SENT <= ord(c) <= tgui.SENT_END:
                    big = None
                    break
        if st is not None:
            big = u" "
            n = max(st["w"], st["h"], 1)
            parts.append(("stick", 176 * st["h"] / n, 176 * st["w"] / n, st))
        elif big:
            parts.append(("big", 50, len(big) * 48, big))
        elif self.app.tune(m) is not None:
            if self.app.tune(m).get("voice"):
                parts.append(("audio", 50, min(inner, 226), None))
            else:
                parts.append(("audio", 58, min(inner, 250), None))
        elif m.get("photo"):
            pi = m["photo"]
            pw = min(room - 6, 264)
            ph = 190
            if pi.get("w") and pi.get("h"):
                ph = pw * int(pi["h"]) / int(pi["w"])
            if ph > 330:
                pw = max(pw * 330 / ph, 120)
                ph = 330
            ph = max(ph, 70)
            if is_round(m):
                pw = ph = min(room - 6, 240)
            if m["text"] or parts:
                pw = max(pw, 180)
            parts.append(("photo", ph + 4, pw + 6 - 2 * P, (pw, ph)))
        elif m.get("audio"):
            parts.append(("audio", 50, min(inner, 210), None))
        elif m.get("poll") is not None:
            pol = m["poll"]
            for l in wrap(g, pol.get("question") or m["media"], "name", inner, 4):
                parts.append(("line", 23, width(g, l, "name"), (l, "name", 17)))
            parts.append(("small", 20, inner, tr(u"Poll")))
            for a in pol.get("answers", []):
                parts.append(("answer", 42, inner, a))
            if pol.get("total"):
                parts.append(("small", 20, 100, tr(u"%d votes") % pol["total"]))
        elif m.get("file"):
            f = m["file"]
            t = fit(g, to_u(f.get("name") or tr(u"File")), "name", inner - 58)
            s = tgui.file_meta(f)
            parts.append(("file", 52, max(width(g, t, "name"), width(g, s, "small")) + 58,
                          (t, s)))
        elif m["media"]:
            for l in wrap(g, m["media"], "text", inner, 3):
                parts.append(("line", 22, width(g, l, "text"), (l, "text", 16)))
        lastw = -1
        if m["text"] and not big:
            for l in wrap(g, m["text"], mf, inner, 4200):
                lastw = width(g, l, mf)
                parts.append(("text", lh, lastw, l))
        bw = 0
        h = 0
        for p in parts:
            bw = max(bw, p[2])
            h = h + p[1]
        top = 6
        if parts and parts[0][0] == "photo":
            top = 3
        over = 0                # the time lies on the picture
        own = 1
        if parts and parts[-1][0] in ("photo", "big", "stick") and not rs:
            over = 1
            own = 0
        elif parts and parts[-1][0] in ("audio", "file"):
            own = 0
            h = h + 4
            bw = max(bw, 58 + mw + 40)
        elif lastw >= 0 and not rs and lastw + mw + 12 <= inner:
            own = 0
            bw = max(bw, lastw + mw + 12)
        rows = []
        if rs:
            # reaction pills, as many rows as they need; the time after the last one
            x = 0
            row = []
            for e, n, mine in rs:
                t = unicode(str(n))
                pw = 36 + width(g, t, "smallb")
                if tgui.emoji_k(e) < 0:
                    continue
                if x and x + pw > inner:
                    rows.append(row)
                    row = []
                    x = 0
                row.append((x, pw, tgui.emoji_k(e), t, mine))
                x = x + pw + 5
                bw = max(bw, x)
            if row:
                rows.append(row)
            h = h + len(rows) * 31
            if parts and parts[-1][0] in ("audio", "file"):
                h = h - 4
            if row and x + mw + 6 <= inner:
                own = 0
                bw = max(bw, x + mw + 6)
        if own:
            h = h + 15
            bw = max(bw, mw)
        bottom = 7
        if over:
            bottom = 0
            if parts[-1][0] == "big":
                bottom = 20
        bare = is_round(m) and len(parts) == 1 and not rows      # a circle needs no bubble
        return {"service": 0, "bare": bare, "parts": parts, "w": min(bw + 2 * P, room), "h": top + h + bottom,
                "top": top, "meta": meta, "mw": mw, "over": over, "big": big, "rows": rows, "st": st,
                "face": face, "first": first, "last": last}

    # ------------------------------------------------ one message

    def strip(self, n):
        im = self.near.get(n)
        if im is not None:
            return im
        kind, data, h, idx = self.list[n]
        w = self.size()[0]
        bg = self.ground()
        if kind == "day":
            k = ("day", data, tgui.DARK, bg)
        else:
            m, lay = data
            read = 0
            if self.mine(m):
                read = not m["out"] or m["id"] <= self.app.read_out(self.key_)
            look = ""                    # only the state: the rest is painted over it, see now()
            v = self.app.voice
            if v is not None and v.state:
                for a in (m.get("audio"), m.get("file")):
                    if a and a["id"] == v.id:
                        look = v.state
            if self.coming(m) is not None:
                look = "load"
            face = None
            if lay.get("face") and lay["last"]:
                fk = m.get("from_key") or "u0"
                face = self.app.avatars.state(fk, self.app.client.peer(fk).get("photo_id") or 0,
                                              42)
            k = ("msg", self.key_, lay["k"], h, read, look, face, tgui.DARK, bg)
        im = CACHE.get(k)
        photo = None
        q = 0
        if kind == "msg" and data[0].get("photo") and not data[1]["service"]:
            for p in data[1]["parts"]:
                if p[0] == "photo":
                    photo = data[0]["photo"]
                    pw, ph = p[3]
        if photo is not None and (im is None or BEST.get(k, 0) < 2):
            self.app.media.image(photo, pw, ph)
            e = self.app.media.mem.get((photo["id"], pw, ph))
            if e is not None:
                q = e[1]
            if q > BEST.get(k, 0):
                im = None
        if im is None:
            im = graphics.Image.new((w, h))
            im.clear(bg)
            g = SafeDraw(im)
            if kind == "day":
                tw = width(g, data, "smallb") + 22
                rr(g, (w - tw) / 2, 7, (w + tw) / 2, 31, 12, pal()["chip"])
                centred(g, 0, w, 24, data, WHITE, "smallb")
            elif data[1]["service"]:
                self.paint_service(g, w, h, data[1])
            else:
                self.paint_message(g, w, h - data[1]["h"], data[0], data[1], read, look, bg)
            CACHE.put(k, im)
            if photo is not None:
                if len(BEST) > 300:
                    BEST.clear()
                BEST[k] = q
        self.near[n] = im
        return im

    def ground(self):
        n = self.app.chat_bg()
        if 0 < n < len(tgui.CHAT_BACKGROUNDS):
            return tgui.CHAT_BACKGROUNDS[n][1]
        return pal()["chat"]

    def paint_service(self, g, w, h, lay):
        y = h - lay["h"]
        bw = lay["w"]
        rr(g, (w - bw) / 2, y, (w + bw) / 2, h - 2, 13, pal()["chip"])
        y = y + 19
        for l in lay["lines"]:
            centred(g, 0, w, y, l, WHITE, "small")
            y = y + 18

    def paint_message(self, g, w, y, m, lay, read, look, bg):
        P = pal()
        pad = self.PAD
        bw = lay["w"]
        y2 = y + lay["h"]
        out = self.mine(m)
        if out:
            x1 = w - 10 - bw
            fill = P["out"]
            text = P["outtext"]
            grey = P["outtime"]
            acc = P["outacc"]
            link = P["outlink"]
        else:
            x1 = 10
            if lay["face"]:
                x1 = 56
            fill = P["in"]
            text = P["text"]
            grey = P["intime"]
            acc = P["inacc"]
            link = P["link"]
        x2 = x1 + bw
        if lay["face"] and lay["last"]:
            fk = m.get("from_key") or "u0"
            self.app.avatars.draw(g, fk, m["from"], self.app.client.peer(fk).get("photo"),
                                  6, y2 - 42, 42)
        if lay["bare"]:
            fill = bg
        elif not lay["big"] or len(lay["parts"]) > 1:
            R = self.R
            tl = tr_ = br = bl = R
            if out:
                if not lay["first"]:
                    tr_ = 6
                br = 6
                if lay["last"]:
                    br = 0
            else:
                if not lay["first"]:
                    tl = 6
                bl = 6
                if lay["last"]:
                    bl = 0
            rr4(g, x1, y, x2, y2, (tl, tr_, br, bl), fill, bg)
            if lay["last"]:
                if out:
                    stamp(g, "tailr", x2, y2 - 18, fill)
                else:
                    stamp(g, "taill", x1 - 8, y2 - 18, fill)
        x = x1 + pad
        ty = y + lay["top"]
        size = self.app.text_size()
        mf, lh, base = tgui.TEXT_SIZES[size][1:]
        for kind, ph, pw, d in lay["parts"]:
            if kind == "text":
                rich(g, x, ty + base, d, text, link, mf)
            elif kind == "name":
                txt(g, x, ty + 14, d,
                    tgui.colour_for(m.get("from_key") or "u0", P["names"]), "smallb")
            elif kind == "fwd":
                txt(g, x, ty + 14, d, acc, "small")
            elif kind == "reply":
                tint = tgui.mix(fill, acc, 14, 100)
                rr4(g, x, ty + 2, x2 - pad, ty + 41, (4, 4, 4, 4), tint, fill)
                rr4(g, x, ty + 2, x + 3, ty + 41, (0, 0, 0, 0), acc, tint)
                txt(g, x + 11, ty + 18, d[0], acc, "smallb")
                txt(g, x + 11, ty + 35, d[1], text, "small")
            elif kind == "line":
                txt(g, x, ty + d[2], d[0], text, d[1])
            elif kind == "small":
                txt(g, x, ty + 14, d, grey, "small")
            elif kind == "photo":
                self.paint_picture(g, x1 + 3, ty, d[0], d[1], m, fill, look)
            elif kind == "audio":
                self.paint_audio(g, x, ty, x2 - pad, m, look, acc, text, grey, fill)
            elif kind == "file":
                disc(g, x, ty + 3, 44, acc)
                icon(g, look and "close" or "file", x + 22, ty + 25, fill)
                txt(g, x + 55, ty + 22, d[0], text, "name")
                if not look:
                    txt(g, x + 55, ty + 42, d[1], grey, "small")
            elif kind == "answer":
                total = m["poll"].get("total") or 0
                pc = 0
                if total:
                    pc = int(d.get("voters", 0) * 100 / total)
                if total:
                    txt(g, x, ty + 16, u"%d%%" % pc, text, "smallb")
                elif d.get("chosen"):
                    stamp(g, "tick1", x + 8, ty + 6, acc)
                else:
                    disc(g, x + 6, ty + 3, 18, grey)
                    disc(g, x + 8, ty + 5, 14, fill)
                txt(g, x + 42, ty + 16, fit(g, to_u(d.get("text", "")), "text", x2 - pad - x - 44),
                    text, "text")
                bx = x + 42
                full = x2 - pad - bx
                rr(g, bx, ty + 26, bx + max(full * pc / 100, 6), ty + 32, 3, acc)
            elif kind == "big":
                i = 0
                for c in d:
                    emoji(g, x + i * 48, ty + 3, ord(c) - SENT, 44)
                    i = i + 1
            ty = ty + ph
        for row in lay["rows"]:
            for rx, rw, k, t, mine in row:
                c = tgui.mix(fill, acc, 22, 100)
                tc = acc
                if mine:
                    c = acc
                    tc = WHITE
                    if out and tgui.DARK:
                        tc = P["out"]
                rr(g, x + rx, ty + 3, x + rx + rw, ty + 29, 13, c)
                emoji(g, x + rx + 6, ty + 6, k)
                txt(g, x + rx + 29, ty + 21, t, tc, "smallb")
            ty = ty + 31
        if lay["st"] is None and not (lay["over"] and m.get("photo") and
                                      look in ("play", "pause")):      # clip() does
            self.paint_time(g, w, y2, m, lay)

    def paint_time(self, g, w, y2, m, lay):
        """The time and the ticks in the lower right corner."""
        P = pal()
        pad = self.PAD
        out = self.mine(m)
        x2 = 10 + lay["w"]
        grey = P["intime"]
        if out:
            x2 = w - 10
            grey = P["outtime"]
        elif lay["face"]:
            x2 = 56 + lay["w"]
        read = out and (not m["out"] or m["id"] <= self.app.read_out(self.key_))
        mw = lay["mw"]
        mx = x2 - pad - mw
        my = y2 - 7
        tick = P["tick"]
        if lay["over"]:
            mx = x2 - 13 - mw
            my = y2 - 12
            veil(g, mx - 7, my - 14, x2 - 7, my + 6, 10, 0, 110)
            grey = WHITE
            tick = WHITE
        g.text((mx, my), lay["meta"], fill=grey, font=font("tiny"))
        if out:
            ticks(g, x2 - pad - 18 - 2 * lay["over"], my - 10, m, read, tick)

    def paint_picture(self, g, x, y, pw, ph, m, fill, look=None):
        info = m["photo"]
        img = self.app.media.image(info, pw, ph)
        rnd = is_round(m)
        if rnd:
            if img is not None:
                g.blit(img, target=(x, y), mask=round_mask(pw))
            else:
                disc_big(g, x, y, pw, pal()["photo"])
        elif img is not None:
            g.blit(img, target=(x, y))
        else:
            g.rectangle((x, y, x + pw, y + ph), fill=pal()["photo"])
        for i in (not rnd and (0, 1, 2, 3)) or ():
            cx = x
            cy = y
            if i == 1 or i == 2:
                cx = x + pw - 13
            if i > 1:
                cy = y + ph - 13
            corner(g, cx, cy, 13, i, fill, 1)
        f = m.get("file")
        cx = x + pw / 2
        cy = y + ph / 2
        if f and look != "play":
            veil(g, cx - 24, cy - 24, cx + 24, cy + 24, 24, 0, 120)
            icon(g, look == "load" and "close" or "play", cx, cy, WHITE)
        elif img is None:
            icon(g, "photo", cx, cy, pal()["icon"])
        b = info.get("badge")
        if b:
            if look:
                return                         # clip() counts there
            if rnd:
                b = b.split(" ")[-1]           # its length, beside the circle
                y = y + ph - 33
            self.badge(g, x, y, fit(g, b, "tiny", pw - 24))

    def badge(self, g, x, y, b):
        bw = width(g, b, "tiny") + 12
        veil(g, x + 7, y + 7, x + 7 + bw, y + 26, 9, 0, 120)
        g.text((x + 13, y + 21), b, fill=WHITE, font=font("tiny"))

    def clip(self, g, w, y2, m, lay):
        """A round video that plays: the hole over its still picture once its own is out, and
        what lies on it."""
        y, part = self.above(lay, "photo")
        if part is None:
            return
        v = self.app.voice
        x = self.colours(m, lay, w)[0] + 3
        y = y2 - lay["h"] + y
        pw, ph = part[3]
        by = y + ph - 33
        if v.state == "load":
            self.badge(g, x, by, u"%d%%" % v.part())
            return
        c = v.clip(m["file"]["id"])
        if c is None:
            return
        if c.out:
            g.hole(x, y, pw, ph, pw / 2.0)
            g.ring(x + 2, y + 2, pw - 4, WHITE, 3.0)
        cx = x + pw / 2
        cy = y + ph / 2
        if not c.on:
            veil(g, cx - 24, cy - 24, cx + 24, cy + 24, 24, 0, 120)
            icon(g, "play", cx, cy, WHITE)
        if c.total():
            pos = c.pos() / 1000
            total = c.total() / 1000
            s = max(total - pos, 0)
            self.badge(g, x, by, u"%d:%02d" % (s / 60, s % 60))
        if lay["over"]:
            self.paint_time(g, w, y2, m, lay)

    def paint_audio(self, g, x, y, x2, m, look, acc, text, grey, fill):
        """look: "", "load", "play" or "pause"; the moving part is painted over it, see tune()."""
        au = self.app.tune(m) or m["audio"]
        disc(g, x, y + 3, 44, acc)
        ic = "play"
        if look == "play":
            ic = "pause"
        elif look == "load":
            ic = "close"
        icon(g, ic, x + 22, y + 25, fill)
        bx = x + 56
        ty = y + 42
        if au.get("voice"):
            if look:
                return
            rr(g, bx, y + 18, x2, y + 22, 2, tgui.mix(fill, acc, 35, 100))
            disc(g, bx, y + 14, 12, acc)
        else:
            up = 0
            if look:
                up = 7
            txt(g, bx, y + 24 - up, fit(g, to_u(au.get("title") or ""), "name", x2 - bx), text, "name")
            if look:
                return
            ty = y + 44
        t = u""
        total = int(au.get("duration", 0))
        if total:
            t = u"%d:%02d" % (total / 60, total % 60)
        else:
            t = fileinfo.human_size(au.get("size", 0))
        if au.get("performer") and not au.get("voice"):
            t = fit(g, to_u(au["performer"]), "small", x2 - bx - 60) + u"  " + t
        g.text((bx, ty), t, fill=grey, font=font("small"))

    def colours(self, m, lay, w):
        """Where the bubble starts, its colour, its strong colour, its grey."""
        P = pal()
        if self.mine(m):
            return w - 10 - lay["w"], P["out"], P["outacc"], P["outtime"]
        x = 10
        if lay["face"]:
            x = 56
        return x, P["in"], P["inacc"], P["intime"]

    def above(self, lay, what):
        """How far below the top of the message its part of that kind starts, and the part."""
        y = lay["top"]
        for p in lay["parts"]:
            if p[0] == what:
                return y, p
            y = y + p[1]
        return None, None

    def now(self, g, w, y2, m, lay):
        """What changes while a message plays, over its strip. y2: the message's lower end."""
        st = lay["st"]
        if st is not None:
            y, part = self.above(lay, "stick")
            x = self.colours(m, lay, w)[0] + self.PAD
            self.app.shop().paint(g, st, x - (176 - part[2]) / 2, y2 - lay["h"] + y -
                                  (176 - part[1]) / 2, 176, 1, self.app.auto_photos())
            self.paint_time(g, w, y2, m, lay)
            return
        v = self.app.voice
        fi = m.get("file")
        t = self.app.tune(m)
        d = self.coming(m)
        if d is not None:
            self.loading(g, w, y2, m, lay, d)
        elif t is not None and v.id == t["id"]:
            self.tune(g, w, y2, m, lay, t)
        elif fi and m.get("photo") and v.id == fi["id"]:
            self.clip(g, w, y2, m, lay)

    def coming(self, m):
        """The download of this message's file, None when it does not load."""
        have = self.app.downloads
        for a in (m.get("audio"), m.get("file")):
            if have and a and have.has_key(a["id"]):
                return have[a["id"]]
        return None

    def loading(self, g, w, y2, m, lay, d):
        """How much of a file is there; a tap on the message ends the download."""
        x, fill, acc, grey = self.colours(m, lay, w)
        n = int(min(d["done"] * 100.0 / max(d["size"], 1), 100))
        t = u"%d%%" % n
        if d["size"]:
            t = t + u" / " + fileinfo.human_size(d["size"])
        y, part = self.above(lay, "photo")
        if part is not None:
            y = y2 - lay["h"] + y
            pw, ph = part[3]
            bw = width(g, t, "tiny") + 12
            veil(g, x + 10, y + 7, x + 10 + bw, y + 26, 9, 0, 150)
            g.text((x + 16, y + 21), t, fill=WHITE, font=font("tiny"))
            cx = x + 3 + pw / 2
            cy = y + ph / 2 + 34
            rr(g, cx - 40, cy - 2, cx + 40, cy + 2, 2, 0x808080)
            if n > 4:
                rr(g, cx - 40, cy - 2, cx - 40 + 80 * n / 100, cy + 2, 2, WHITE)
            if lay["over"] and is_round(m):
                self.paint_time(g, w, y2, m, lay)
            return
        by = 31
        y, part = self.above(lay, "file")
        if part is None:
            y, part = self.above(lay, "audio")
            if part is None:
                return
            if (self.app.tune(m) or {}).get("voice"):
                by = 20
        y = y2 - lay["h"] + y + by
        bx = x + self.PAD + 56
        x2 = x + lay["w"] - self.PAD
        rr(g, bx, y - 2, x2, y + 2, 2, tgui.mix(fill, acc, 35, 100))
        if n > 2:
            rr(g, bx, y - 2, bx + (x2 - bx) * n / 100, y + 2, 2, acc)
        g.text((bx, y + 20), t, fill=grey, font=font("small"))

    def tune(self, g, w, y2, m, lay, t):
        x, fill, acc, grey = self.colours(m, lay, w)
        y, part = self.above(lay, "audio")
        if part is None:
            return
        y = y2 - lay["h"] + y
        x2 = x + lay["w"] - self.PAD
        bx = x + self.PAD + 56
        by = y + 20
        if not t.get("voice"):
            by = y + 31
        back = tgui.mix(fill, acc, 35, 100)
        v = self.app.voice
        if v.state == "load":
            n = v.part()
            rr(g, bx, by - 2, x2, by + 2, 2, back)
            if n > 2:
                rr(g, bx, by - 2, bx + (x2 - bx) * n / 100, by + 2, 2, acc)
            s = u"%d%%" % n
            if v.size:
                s = s + u" / " + fileinfo.human_size(v.size)
        else:
            state, pos, total = v.look(t["id"])
            total = int(total or t.get("duration", 0))
            pos = self.seek_line(g, bx, x2, by, t["id"], pos, total, back, acc)
            s = u"%d:%02d / %d:%02d" % (pos / 60, pos % 60, total / 60, total % 60)
        g.text((bx, by + 22), s, fill=grey, font=font("small"))

    # ------------------------------------------------ the screen

    # ------------------------------------------------ selecting messages

    def mark(self, m):
        """Selects a message or lets it go; the last one ends it."""
        if self.marks is None:
            if self.app.inline is not None:
                self.app.cancel_compose()           # the text stays as a draft
            if self.app.view is not self:
                return
            self.marks = {}
        k = m["id"]
        if self.marks.has_key(k):
            del self.marks[k]
        elif k > 0 and len(self.marks) < 100:       # Telegram's limit for one request
            self.marks[k] = 1
        if not self.marks:
            self.marks = None
        self.draw()

    def mark_end(self):
        self.marks = None
        self.draw()

    def marked(self):
        return filter(lambda m, d=self.marks or {}: d.has_key(m["id"]), self.messages())

    def mark_bar(self, g, w):
        P = pal()
        g.rectangle((0, 0, w, 56), fill=P["head"])
        self.round_press(g, 25, 28, self.mark_end)
        icon(g, "close", 25, 28, WHITE)
        self.hit(0, 0, w, 56, ("none",))
        self.hit(0, 0, 54, 56, self.mark_end)
        txt(g, 66, 34, str(len(self.marked())).decode("ascii"), WHITE, "head")
        self.round_press(g, w - 27, 28, self.mark_delete)
        icon(g, "del", w - 27, 28, WHITE)
        self.hit(w - 60, 0, w, 56, self.mark_delete)

    def mark_delete(self):
        self.app.delete_many(self.marked())

    def foot(self, g, w, h):
        """(top of the input bar, bottom of it)."""
        if self.marks is not None:
            return h, h
        bottom = h
        if self.edit_lines and self.kbd:
            bottom = h - KEYBOARD
        n = 1
        if self.edit_lines:
            n = max(1, min(len(self.field_lines(g, w)), 5))
        ih = self.INPUT_H + (n - 1) * 22
        if self.edit_lines and self.app.compose_title():
            ih = ih + 46
        return bottom - ih, bottom

    def body(self, g, w, h):
        app = self.app
        P = pal()
        top = 56
        pin = app.pinned_msg(self.key_)
        if pin is not None:
            top = top + 46
        ft, fb = self.foot(g, w, h)
        view = ft - top
        self.view_h = view
        g.rectangle((0, top, w, ft), fill=self.ground())
        self.max_up = max(self.total + 8 - view, 0)
        if self.want is not None:
            self.bring(self.want, view)
            self.want = None
        self.up_px = max(0.0, min(self.up_px, float(self.max_up)))
        if self.max_up - self.up_px < view and self.list:
            app.load_older()
        y = ft - 5 + int(self.up_px)
        n = 0
        first = last = None
        lo, hi = self.roll(g, top, ft)
        playing = (app.voice is not None and app.voice.state) or app.downloads
        late = []
        self.shows = (top, ft)
        for it in self.list:
            y = y - it[2]
            if y >= hi:
                n = n + 1
                continue
            if self.may(g, y, y + it[2], self.near.has_key(n)):
                g.blit(self.strip(n), target=(0, y))
                if it[0] == "msg" and (playing or it[1][1].get("st")):
                    late.append((y + it[2], it[1]))
            if y >= ft or y + it[2] <= top:
                n = n + 1
                if y <= lo:
                    break
                continue
            if first is None:
                first = n
            if it[0] == "msg":
                a = ("msg", it[3])
                y1 = max(y, top)
                y2 = min(y + it[2], ft)
                self.hit(0, y1, w, y2, a)
                self.row_press(g, 0, y1, w, y2, a)
                lay = it[1][1]
                if lay.get("face") and lay["last"]:
                    self.hit(0, max(y + it[2] - 50, y1), 54, y2, ("who", it[3]))
                if self.flash == it[1][0]["id"]:
                    veil(g, 0, y1, w, y2, 0, P["accent"], 60)
                if self.marks is not None and self.marks.has_key(it[1][0]["id"]):
                    veil(g, 0, y1, w, y2, 0, P["accent"], 90)
            last = n
            n = n + 1
            if y <= lo:
                break
        for y, (m, lay) in late:
            if not m["service"]:
                self.now(g, w, y, m, lay)
        self.still(g)
        self.span = (first or 0, last or 0)
        if not self.list:
            t = app.chat_empty_text()
            tw = width(g, t, "small") + 28
            cy = top + view / 2
            rr(g, (w - tw) / 2, cy - 14, (w + tw) / 2, cy + 14, 14, P["chip"])
            centred(g, 0, w, cy + 5, t, WHITE, "small")
        if self.up_px > 200:
            cx = w - 34
            cy = ft - 32
            disc(g, cx - 21, cy - 21, 42, P["head"])
            icon(g, "down", cx, cy + 1, WHITE)
            self.hit(cx - 28, cy - 28, w, cy + 26, self.to_newest)
        if fb < h:
            g.rectangle((0, fb, w, h), fill=0)
        if self.marks is None:
            self.input_bar(g, w, ft, fb)
        if pin is not None:
            self.pin_bar(g, w, pin)
        if self.marks is None:
            self.chat_bar(g, w)
        else:
            self.mark_bar(g, w)
        if self.itimer is None and self.pop is None and not g.gl:
            self.later("itimer", 0.08, self.ahead)

    def ahead(self):
        """Paints the messages just above and below the screen, one per turn."""
        if self.app.view is not self:
            return
        a, b = self.span
        for i in (b + 1, a - 1, b + 2, a - 2, b + 3, b + 4, b + 5, b + 6):
            if 0 <= i < len(self.list) and not self.near.has_key(i):
                self.strip(i)
                self.later("itimer", 0.02, self.ahead)
                return

    def chat_bar(self, g, w):
        app = self.app
        cl = app.client
        key = self.key_
        P = pal()
        p = cl.peer(key)
        special = None
        title = cl.peer_name(key)
        sub = cl.status_text(key)
        if p["kind"] == "self":
            special = "saved"
            title = tr(u"Saved Messages")
            sub = u""
        t = app.topic
        if t is not None and t.get("key") == key:
            title = t["title"]
            sub = cl.peer_name(key)
        g.rectangle((0, 0, w, 56), fill=P["head"])
        if self.pressed("right"):
            veil(g, 48, 4, w - 48, 52, 8, WHITE, 26)
        self.round_press(g, 25, 28, self.go_back)
        icon(g, "back", 25, 28, WHITE)
        app.avatars.draw(g, key, title, p.get("photo"), 50, 7, 42, special)
        rx = w - 44
        icon(g, "more", w - 22, 28, WHITE)
        self.round_press(g, w - 22, 28, self.overflow)
        self.hit(102, 0, rx, 56, "right")
        self.hit(48, 0, 102, 56, "right")
        self.hit(rx, 0, w, 56, self.overflow)
        self.hit(0, 0, 48, 56, self.go_back)
        if p["kind"] == "user":
            rx = rx - 44
            icon(g, "call", rx + 22, 28, WHITE)
            self.round_press(g, rx + 22, 28, self.call)
            self.hit(rx, 0, rx + 44, 56, self.call)
        c = P["sub"]
        if cl.typing_text(key) is not None or cl.is_online(key):
            c = P["tabon"]
        if app.busy:
            sub = app.busy
        elif not app.is_online:
            sub = tr(u"Waiting for network...")
        if sub:
            txt(g, 103, 25, fit(g, title, "head", rx - 107), WHITE, "head")
            txt(g, 103, 45, fit(g, sub, "small", rx - 107), c, "small")
        else:
            txt(g, 103, 34, fit(g, title, "head", rx - 107), WHITE, "head")

    def call(self):
        self.app.telegram_call(self.key_)

    def pin_bar(self, g, w, m):
        P = pal()
        g.rectangle((0, 56, w, 102), fill=P["head"])
        g.rectangle((0, 56, w, 57), fill=P["line"])
        if self.pressed(self.app.jump_pinned):
            veil(g, 0, 57, w, 102, 0, WHITE, 22)
        rr(g, 12, 62, 15, 96, 1, P["tabon"])
        txt(g, 24, 76, tr(u"Pinned message"), P["tabon"], "smallb")
        t = to_u(self.app.client.preview(m)) or u"..."
        txt(g, 24, 94, fit(g, t, "small", w - 40), P["title"], "small")
        self.hit(0, 56, w, 102, self.app.jump_pinned)

    # ------------------------------------------------ input bar

    def field_lines(self, g, w):
        """[(start, end)] of the typed text, and whether positions can be trusted."""
        t = prep(self.text)
        k = (t, w)
        if self.near.get("fk") != k:
            self.near["fk"] = k
            self.near["fl"] = wrap_at(g, t, "text", w - 150)
        return self.near["fl"]

    def input_bar(self, g, w, y1, y2):
        P = pal()
        app = self.app
        key = self.key_
        g.rectangle((0, y1, w, y2), fill=P["paper"])
        g.rectangle((0, y1, w, y1 + 1), fill=P["line"])
        self.hit(0, y1, w, y2, ("none",))
        if not app.client.can_write(key):
            label = tr(u"Mute")
            d = app.dialog_for(key)
            act = self.toggle_mute
            if key[0] == "h" and app.client.peer(key).get("left"):
                label = tr(u"Join")
                act = app.join_current
            elif d is not None and d.get("muted"):
                label = tr(u"Unmute")
            self.row_press(g, 0, y1, w, y2, act)
            centred(g, 0, w, y1 + 32, label.upper(), P["link"], "name")
            self.hit(0, y1, w, y2, act)
            return
        typing = self.edit_lines
        head = typing and app.compose_title()
        if head:
            ic = "reply"
            t = u""
            if app.editing is not None:
                ic = "pen"
                t = to_u(app.editing["text"])
            else:
                t = app.quote_for(key, app.reply_to)[1]
            icon(g, ic, 26, y1 + 24, P["link"])
            txt(g, 54, y1 + 20, fit(g, head, "smallb", w - 110), P["link"], "smallb")
            txt(g, 54, y1 + 38, fit(g, t, "small", w - 110), P["text"], "small")
            icon(g, "close", w - 26, y1 + 24, P["icon"])
            self.hit(w - 52, y1, w, y1 + 46, self.drop_head)
            y1 = y1 + 46
            g.rectangle((0, y1, w, y1 + 1), fill=P["line"])
        text = self.text
        if not typing:
            text = app.drafts.get(key) or u""
        by = y2 - 25
        self.round_press(g, 25, by, self.stickers)
        icon(g, "smile", 25, by, P["icon"])
        self.hit(0, y2 - 50, 48, y2, self.stickers)
        room = 100
        if not text.strip():
            room = 146
            self.round_press(g, w - 121, by, app.open_camera)
            icon(g, "camera", w - 121, by, P["icon"])
            self.hit(w - 146, y2 - 50, w - 98, y2, app.open_camera)
        self.hit(48, y1, w - room, y2, ("field",))
        if text.strip():
            self.round_press(g, w - 26, by, self.send)
            icon(g, "send", w - 26, by, P["link"])
            self.hit(w - 52, y2 - 50, w, y2, self.send)
        else:
            self.round_press(g, w - 26, by, self.mic)
            icon(g, "mic", w - 26, by, P["icon"])
            self.hit(w - 52, y2 - 50, w, y2, self.mic)
        self.round_press(g, w - 74, by, self.attach)
        icon(g, "clip", w - 74, by, P["icon"])
        self.hit(w - 98, y2 - 50, w - 52, y2, self.attach)
        if not text:
            txt(g, 53, y2 - 19, tr(u"Message"), P["grey"], "text")
            if typing and self.blink < 5:
                g.rectangle((52, y2 - 36, 54, y2 - 14), fill=P["link"])
            return
        if not typing:
            txt(g, 53, y2 - 19, fit(g, text, "text", w - 150), P["text"], "text")
            return
        t = prep(text)
        cur = self.cursor
        if len(t) != len(text):
            cur = len(t)
        lines = self.field_lines(g, w)
        at = 0
        i = 0
        for a, b in lines:
            if a <= cur and (cur <= b or i == len(lines) - 1):
                at = i
                if cur < b or t[b - 1:b] != u" ":
                    break
            i = i + 1
        shown = min(len(lines), 5)
        first = max(0, min(at - shown + 1, len(lines) - shown))
        if at - first >= shown:
            first = at - shown + 1
        self.first_line = first
        y = y2 - 19 - (shown - 1) * 22
        i = first
        while i < first + shown:
            a, b = lines[i]
            txt(g, 53, y, t[a:b], P["text"], "text")
            if i == at and self.blink < 5:
                x = 53 + width(g, t[a:min(cur, b)], "text")
                g.rectangle((x, y - 17, x + 2, y + 5), fill=P["link"])
            y = y + 22
            i = i + 1

    first_line = 0

    def tap_field(self, x, y):
        """Opens the keyboard, or moves the cursor to the finger."""
        app = self.app
        if app.inline is None:
            app.compose()
            return
        if not self.kbd:
            self.again()
            return
        g = SafeDraw(MEASURE[0] or measure())
        w, h = self.size()
        ft, fb = self.foot(g, w, h)
        t = prep(self.text)
        lines = self.field_lines(g, w)
        if len(t) != len(self.text) or not lines:
            return
        shown = min(len(lines), 5)
        i = self.first_line + shown - 1 - (fb - 14 - y) / 22
        i = max(0, min(i, len(lines) - 1))
        a, b = lines[i]
        n = tgui._fit_count(g, t[a:b], "text", max(x - 49, 1))
        app.inline.cursor(min(a + n, b))
        self.blink = 0

    def field_menu(self, x):
        """The message field was held: paste what was copied, here or in another app."""
        app = self.app
        t = app.clip_text()
        items = []
        if t:
            items.append((tr(u"Paste"), lambda self=self, t=t: self.paste(t)))
        if self.text.strip():
            items.append((tr(u"Copy text"), lambda app=app, t=self.text: app.put_clipboard(t)))
        if not items:
            app.show_toast(tr(u"Paste"), tr(u"Nothing has been copied yet."))
            return
        g = SafeDraw(MEASURE[0] or measure())
        w, h = self.size()
        self.open_pop(Menu(items, (x, self.foot(g, w, h)[0] - 20 - 48 * len(items))))

    def paste(self, t):
        if self.app.inline is None:
            self.app.compose()
        self.app.editor.add(t)

    def again(self):
        """The keyboard was put away while replying or editing: open it once more."""
        app = self.app
        old = app.inline
        if old is None:
            return
        t = old.get()
        old.close()
        ed = Editor(t)
        app.inline = ed
        app.editor = ed
        ed.poll(360, 614)
        app.net.later(0.1, lambda app=app, ed=ed: app.poll_inline(ed, 1))

    def typed(self, kbd, cur, text):
        """Ten times a second from Editor.poll."""
        was = self.kbd
        same = text == self.text and cur == self.cursor and kbd == was
        old = self.blink >= 5
        self.blink = (self.blink + 1) % 10
        if not same:
            self.blink = 0
        self.kbd = kbd
        self.cursor = cur
        self.text = text
        if was and not kbd and not self.app.compose_title():
            self.app.net.later(0, self.put_away)
        if not same or old != (self.blink >= 5):
            self.under = None
            if self.fling is None and self.tp is None:
                self.render()

    def put_away(self):
        """The phone's keyboard was closed: the text stays in the field."""
        if self.app.inline is not None and not self.kbd:
            self.app.cancel_compose()

    def drop_head(self):
        app = self.app
        if app.editing is not None:
            app.cancel_compose()
            return
        app.reply_to = 0
        self.draw()

    def send(self):
        app = self.app
        if app.inline is None:
            app.compose()
        app.send_now()

    def mic(self):
        if voice.native() is not None:
            self.app.record_voice()
        else:
            self.app.attach_file("voice")

    def attach(self):
        app = self.app
        items = [(tr(u"Camera"), app.open_camera), (tr(u"Gallery"), app.open_gallery), (tr(u"File"), app.attach_file),
                 (tr(u"Voice file"), lambda app=app: app.attach_file("voice")),
                 (tr(u"Video message"), app.record_video),
                 (tr(u"Sticker"), app.pick_sticker_pack)]
        h = self.size()[1]
        self.open_pop(Menu(items, (300, h)))

    def stickers(self, tab=None):
        """The smiley: emoji for the text, and the way to the sticker packs."""
        idx = tgui.emoji_index()
        by = []
        for cp in idx.keys():
            by.append((idx[cp], cp))
        by.sort()
        cells = []
        for k, cp in by:
            cells.append((k, lambda self=self, cp=cp: self.type_emoji(cp)))
        if self.app.shop() is not None:
            import stickers
            self.open_pop(stickers.Panel(self.app.shop(), cells,
                                         tab or self.app.cfg.get("smiley", "emoji")))
            return
        self.open_pop(Grid(tr(u"Emoji"), cells, (tr(u"Send sticker"),
                                                 self.app.pick_sticker_pack)))

    def type_emoji(self, cp):
        if cp > 65535:
            t = unichr(55296 + (cp - 65536) / 1024) + unichr(56320 + (cp - 65536) % 1024)
        else:
            t = unichr(cp)
        if self.app.inline is None:
            self.app.compose()
        self.app.editor.add(t)

    def toggle_mute(self):
        d = self.app.dialog_for(self.key_) or {}
        self.app.mute(self.key_, not d.get("muted"))

    # ------------------------------------------------ finger

    def body_scroll(self, d):
        old = self.up_px
        self.up_px = max(0.0, min(self.up_px - d, float(self.max_up)))
        return self.up_px != old

    def pointer(self, kind, x, y):
        self.last = (x, y)
        View.pointer(self, kind, x, y)

    def touch_act(self, a):
        if a[0] == "field":
            self.tap_field(self.last[0], self.last[1])
        elif a[0] in ("msg", "who"):
            msgs = self.messages()
            if a[1] < len(msgs):
                self.sel = a[1]
                if self.marks is not None:
                    self.mark(msgs[a[1]])
                elif a[0] == "who" and msgs[a[1]].get("from_key"):
                    m = msgs[a[1]]
                    self.app.view_profile(m["from_key"], (self.key_, m["id"]))
                else:
                    self.app.message_tap(msgs[a[1]])

    def body_long(self, x, y, a):
        if type(a) is type(()) and a[0] in ("msg", "who"):
            msgs = self.messages()
            if a[1] < len(msgs):
                self.sel = a[1]
                if self.marks is not None:
                    self.mark(msgs[a[1]])
                else:
                    self.app.message_menu(msgs[a[1]])
        elif type(a) is type(()) and a[0] == "field":
            self.field_menu(x)

    def swipe(self, to_left, x0, y0):
        """Right from the edge: back. Left on a message: reply to it."""
        if self.pop is not None:
            return
        if not to_left and x0 < 80:
            self.app.net.later(0, self.go_back)
        elif to_left and self.marks is None and self.app.client.can_write(self.key_):
            a = tgui.hit_find(self.hits, x0, y0)
            msgs = self.messages()
            if type(a) is type(()) and a[0] in ("msg", "who") and a[1] < len(msgs) and \
                    not msgs[a[1]]["service"]:
                self.app.net.later(0, lambda self=self, m=msgs[a[1]]: self.app.compose(m["id"]))

    def go_to(self, i, end=0):
        """Selects message i and brings it on the screen."""
        self.sel = i
        msgs = self.messages()
        if i >= len(msgs):
            self.up_px = 0.0
        else:
            self.want = i
            self.flash = msgs[i]["id"]

            def off(self=self, f=self.flash):
                if self.flash == f:
                    self.flash = None
                    if self.app.view is self:
                        self.render()
            self.app.net.later(1.2, off)

    def bring(self, i, view):
        y = 0
        for it in self.list:
            if it[3] == i and it[0] == "msg":
                self.up_px = float(max(0, y - max(view - it[2], 0) / 2))
                return
            y = y + it[2]

    def at_bottom(self):
        return self.up_px < 30

    def to_newest(self):
        self.up_px = 0.0
        self.sel = len(self.messages())
        self.draw()

    # ------------------------------------------------ menus of the app

    def open_sheet(self, items, acts):
        """The menu of one message, quick reactions on top."""
        lines = []
        react = None
        word = tr(u"React")
        i = 0
        for t in items:
            if t == word:
                m = self.selected()
                quick = []
                for e in self.app.reaction_list:
                    if tgui.emoji_k(e) >= 0 and len(quick) < 7:
                        quick.append(e)
                if m is not None and quick:
                    react = (quick, lambda e, self=self, m=m: self.app.send_reaction(m, e))
            lines.append((t, acts[i]))
            i = i + 1
        self.open_pop(Menu(lines, getattr(self, "last", (180, 300)), react))

    def close_sheet(self):
        self.close_pop()

    def react_grid(self, m):
        cells = []
        for e in self.app.reaction_list:
            if tgui.emoji_k(e) >= 0:
                cells.append((e, lambda self=self, m=m, e=e: self.app.send_reaction(m, e)))
        for r in m.get("reactions") or []:
            if r.get("chosen"):
                cells.insert(0, ("\xe2\x9d\x8c", lambda self=self, m=m: self.app.send_reaction(m, "")))
                break
        self.open_pop(Grid(tr(u"React"), cells))

    def sticker_grid(self, pack, stickers):
        cells = []
        for s in stickers:
            cells.append((s["emoji"], lambda self=self, s=s: self.app.send_sticker(s)))
        self.open_pop(Grid(to_u(pack["title"]), cells))

    def hidden_items(self):
        """What the screen itself offers needs no line in the menu."""
        return [tr(u"Write message"), tr(u"Reply to selected"), tr(u"Selected message"),
                tr(u"Read selected message"), tr(u"Attach file"), tr(u"Record voice message"),
                tr(u"Send voice note"), tr(u"Send video note"), tr(u"Send sticker"),
                tr(u"Back to chats"), tr(u"Back to topics"), tr(u"Load older messages"),
                tr(u"Jump to latest"), tr(u"Pinned message"), tr(u"Telegram call")]


MEASURE = [None]


def measure():
    """A small picture to measure text on."""
    MEASURE[0] = graphics.Image.new((8, 8))
    tgui.check_fonts(MEASURE[0])
    return MEASURE[0]


# ---------------------------------------------------------------- topics of a forum

class Topics(View, tgui.CanvasView):
    ROLL = "px"

    def __init__(self, app, key):
        tgui.CanvasView.__init__(self, app)
        self.key_ = key
        self.px = 0.0
        self.max_px = 0

    def body(self, g, w, h):
        P = pal()
        app = self.app
        rows = []
        if app.topic_rows and app.topic_rows[0].get("key") == self.key_:
            rows = app.topic_rows
        g.rectangle((0, 56, w, h), fill=P["paper"])
        self.max_px = max(len(rows) * 64 - (h - 56), 0)
        self.px = max(0.0, min(self.px, float(self.max_px)))
        y = 56 - int(self.px)
        i = 0
        lo, hi = self.roll(g, 56, h)
        for r in rows:
            if y + 64 > lo and y < hi:
                t = to_u(r["title"])
                a = ("topic", i)
                self.row_press(g, 0, max(y, 56), w, min(y + 64, h), a)
                disc(g, 14, y + 12, 40, tgui.colour_for("u%d" % r["id"], AVATARS))
                centred(g, 14, 54, y + 39, tgui.initials(t)[:1], WHITE, "name")
                right = w - 14
                if r.get("unread"):
                    n = unicode(str(r["unread"]))
                    bw = max(width(g, n, "smallb") + 14, 24)
                    rr(g, right - bw, y + 20, right, y + 44, 12, P["badge"])
                    centred(g, right - bw, right, y + 37, n, WHITE, "smallb")
                    right = right - bw - 8
                txt(g, 68, y + 27, fit(g, t, "name", right - 68), P["name"], "name")
                txt(g, 68, y + 49, fit(g, r.get("preview") or "", "small", right - 68), P["grey"],
                    "small")
                g.rectangle((68, y + 63, w, y + 64), fill=P["line"])
                self.hit(0, max(y, 56), w, min(y + 64, h), a)
            y = y + 64
            i = i + 1
        self.still(g)
        if not rows:
            centred(g, 0, w, 180, tr(u"Loading topics..."), P["grey"], "text")
        self.bar(g, w, app.client.peer_name(self.key_), tr(u"%d topics") % len(rows))

    def body_scroll(self, d):
        old = self.px
        self.px = max(0.0, min(self.px + d, float(self.max_px)))
        return self.px != old

    def touch_act(self, a):
        if a[0] == "topic" and a[1] < len(self.app.topic_rows):
            self.app.open_topic(self.app.topic_rows[a[1]])


# ---------------------------------------------------------------- profile

class Profile(View, OldProfileView):
    ROLL = "scroll"

    def roll_max(self):
        return max(self.total - self.size()[1] + 20, 0)

    def body(self, g, w, h):
        app = self.app
        cl = app.client
        key = self.key_
        P = pal()
        g.clear(P["sec"])
        y = 56 - self.scroll
        p = cl.peer(key)
        special = None
        name = cl.peer_name(key)
        if p["kind"] == "self":
            special = "saved"
            name = tr(u"Saved Messages")
        self.roll(g, 56, h)
        g.rectangle((0, y, w, y + 100), fill=P["head"])
        app.avatars.draw(g, key, name, p.get("photo"), 18, y + 8, 72, special)
        txt(g, 106, y + 40, fit(g, name, "title", w - 120), WHITE, "title")
        txt(g, 106, y + 64, fit(g, cl.status_text(key), "small", w - 120), P["sub"], "small")
        fy = y + 72
        y = y + 100
        top = y
        for label, value in self.rows():
            lines = wrap(g, value, "text", w - 40, 12)
            rh = len(lines) * 22 + 32
            if not label:
                rh = 44
            g.rectangle((0, y, w, y + rh), fill=P["paper"])
            ty = y + 27
            for l in lines:
                rich(g, 20, ty, l, P["text"], P["link"], "text")
                ty = ty + 22
            if label:
                txt(g, 20, ty - 1, label, P["grey"], "small")
            g.rectangle((20, y + rh - 1, w, y + rh), fill=P["line"])
            y = y + rh
        known = {}
        for t, ic in ICONS:
            known[tr(t)] = ic
        for label, act in appuifw.app.menu:
            if label == tr(u"Back") or label == tr(u"Send message"):
                continue
            if top is not None:
                y = y + 10
                top = None
            ic = known.get(label, "call")
            c = P["text"]
            if ic in ("del", "exit", "block"):
                c = P["red"]
            g.rectangle((0, y, w, y + 50), fill=P["paper"])
            self.row_press(g, 0, y, w, y + 50, act)
            icon(g, ic, 32, y + 25, P["icon"])
            txt(g, 66, y + 31, label, c, "text")
            self.hit(0, max(y, 56), w, y + 50, act)
            y = y + 50
        self.total = y + self.scroll
        if fy > 60:
            stamp(g, "fab", w - 78, fy - 6, 0)
            disc(g, w - 70, fy, 56, P["accent"])
            icon(g, "text", w - 42, fy + 28, WHITE)
            self.hit(w - 74, fy - 4, w, fy + 60, app.profile_write)
        self.still(g)
        self.bar(g, w, u"")

    def body_scroll(self, d):
        return OldProfileView.scroll_by(self, d)

    def swipe(self, to_left, x0, y0):
        if not to_left:
            self.app.net.later(0, self.go_back)


class About(View, tgui.CanvasView):
    """Name and version, who made it, where to support it (link and QR code)."""

    def __init__(self, app, title, link):
        tgui.CanvasView.__init__(self, app)
        self.title = title
        self.link = link
        rows = tgqr.make(link)
        n = len(rows)
        d = 6
        self.code = graphics.Image.new(((n + 8) * d, (n + 8) * d))     # 4 light modules around it
        self.code.clear(WHITE)
        for y in range(n):
            for x in range(n):
                if rows[y][x]:
                    self.code.rectangle(((x + 4) * d, (y + 4) * d, (x + 5) * d, (y + 5) * d), fill=0)

    def body(self, g, w, h):
        P = pal()
        g.clear(P["paper"])
        y = 96
        for t, f, c, step in ((self.title, "title", "text", 44), (u"Made by", "small", "grey", 24),
                              (u"Manoj Anasuri", "name", "text", 44),
                              (u"Free app. Support:", "small", "grey", 24)):
            centred(g, 0, w, y, t, P[c], f)
            y = y + step
        link = to_u(self.link)
        f = "small"
        if width(g, link, f) > w - 16:
            f = "tiny"
        centred(g, 0, w, y, link, P["link"], f)
        s = self.code.size[0]
        g.blit(self.code, target=((w - s) / 2, y + 24))
        self.bar(g, w, tr(u"About"))


# ---------------------------------------------------------------- the other full screen views

def scaled(g, img, x, y, w, h):
    if getattr(g, "gl", 0):
        g.scaled(img, x, y, w, h)
    else:
        g.blit(img, target=(int(x), int(y), int(x + w), int(y + h)), scale=1)


class Photo(View, tgui.CanvasView):
    """The pictures of a chat over the whole screen. Two fingers or a double tap make one bigger,
    sideways is the next one, up or down closes."""
    TWO = 1
    BIG = 5.0
    GAP = 16

    def __init__(self, app, m):
        tgui.CanvasView.__init__(self, app)
        self.ms = []
        for x in app.chat_messages(app.chat_key):
            f = x.get("file")
            if x.get("photo") and not (f and f.get("mime", "")[:6] == "video/"):
                self.ms.append(x)
        if m not in self.ms:
            self.ms = [m]
        self.at = self.ms.index(m)
        self.pics = {}             # index -> [Image or None, 1 small or 2 the original]
        self.fetching = {}
        self.now = [1.0, 0.0, 0.0, 0.0, 0.0]     # zoom, its middle x y, page x, page y
        self.to = None             # [start, seconds, from, to, then] while it moves by itself
        self.bars = 1
        self.fing = {}             # the fingers on the glass: 1 and 2 -> (x, y)
        self.mode = None           # "side", "close", "pan", "pinch"
        self.mine = 0              # 1: this touch is ours, not for a button
        self.tapped = 0

    # ------------------------------------------------ pictures

    def load(self, i):
        """The preview the chat has first, then the original."""
        if not 0 <= i < len(self.ms) or self.fetching.has_key(i):
            return
        have = self.pics.get(i)
        m = self.ms[i]
        app = self.app
        q = 1
        info = m["photo"]
        path = app.media.path(info)
        if have is not None:
            big = m.get("photo_file")
            f = m.get("file")
            if f and f.get("mime", "") in ("image/jpeg", "image/png"):
                big = f                          # a picture sent as a file
            if have[1] > 1 or i != self.at or not big or big["id"] == info["id"]:
                return
            q = 2
            info = big
            path = app.media_path(big)
        self.fetching[i] = 1

        def ready(img, self=self, i=i, q=q):
            if self.fetching.has_key(i):
                del self.fetching[i]
            if self.app.view is not self or abs(i - self.at) > 1:
                return
            if img is None and q > 1:
                self.pics[i][1] = 2              # it stays with the preview
                return
            self.pics[i] = [img, q]
            self.render()
            self.load(self.at)

        def there(path, info=info, ready=ready):
            size = None
            if max(info.get("w", 0), info.get("h", 0)) > 2048:      # the chip's largest
                size = (2048, 2048)
            tgui.load_image(path, ready, size, 1)

        def bad(e, ready=ready):
            ready(None)
        if os.path.exists(path):
            there(path)
        else:
            app.client.download(info, path, there, bad)

    def near_ones(self):
        for i in self.pics.keys():
            if abs(i - self.at) > 1:
                del self.pics[i]
        for i in (self.at, self.at + 1, self.at - 1):
            self.load(i)

    def let_go(self):
        View.let_go(self)
        self.pics = {}

    def show(self):
        View.show(self)
        self.near_ones()

    # ------------------------------------------------ painting

    def fits(self, i):
        """The size of picture i when it just fits, or None."""
        p = self.pics.get(i)
        if p is None or p[0] is None:
            return None
        w, h = self.size()
        iw, ih = p[0].size
        k = min(float(w) / iw, float(h) / ih)
        return iw * k, ih * k

    def body(self, g, w, h):
        g.rectangle((0, 0, w, h), fill=0)
        z, ox, oy, dx, dy = self.now
        for i in (self.at - 1, self.at + 1, self.at):
            at = dx + (i - self.at) * (w + self.GAP)
            if not 0 <= i < len(self.ms) or abs(at) >= w:
                continue
            s = self.fits(i)
            if s is None:
                t = tr(u"Downloading picture...")
                if self.pics.has_key(i):
                    t = tr(u"Could not load")
                centred(g, int(at), int(at) + w, h / 2, t, WHITE, "text")
                continue
            iw, ih = s
            x = w / 2.0 + at
            y = h / 2.0
            if i == self.at:
                iw = iw * z
                ih = ih * z
                x = x + ox
                y = y + oy + dy
            scaled(g, self.pics[i][0], x - iw / 2, y - ih / 2, iw, ih)
        if self.bars and self.mode != "close":
            self.paint_bars(g, w, h)

    def paint_bars(self, g, w, h):
        app = self.app
        m = self.ms[self.at]
        veil(g, 0, 0, w, 56, 0, 0, 120)
        self.round_press(g, 27, 28, self.go_back)
        icon(g, "back", 27, 28, WHITE)
        self.hit(0, 0, 54, 56, self.go_back)
        txt(g, 66, 25, fit(g, to_u(m["from"]), "head", w - 90), WHITE, "head", None)
        t = to_u(time.strftime("%d.%m.%Y ", time.gmtime(m["date"] + app.tz))) + app.hhmm(m["date"])
        if len(self.ms) > 1:
            t = tr(u"%d of %d") % (self.at + 1, len(self.ms)) + u"  " + t
        txt(g, 66, 45, t, 0xC8CDD2, "small", None)
        lines = []
        if m["text"]:
            lines = wrap(g, m["text"], "text", w - 32, 5)
        bh = 56
        if lines:
            bh = bh + len(lines) * 22 + 10
        veil(g, 0, h - bh, w, h, 0, 0, 120)
        y = h - bh + 24
        for l in lines:
            txt(g, 16, y, l, WHITE, "text", None)
            y = y + 22
        x = w / 6
        for ic, act in (("fwd", app.forward_message), ("save", app.save_photo),
                        ("del", self.delete)):
            k = Tap((self, ic), lambda act=act, m=m: act(m))
            self.round_press(g, x, h - 28, k)
            icon(g, ic, x, h - 28, WHITE)
            self.hit(x - w / 6, h - 56, x + w / 6, h, k)
            x = x + w / 3

    def delete(self, m):
        app = self.app
        app.back_to_chat()
        app.delete_message(m)

    # ------------------------------------------------ moving by itself

    def move(self, to, secs=0.2, then=None):
        self.to = [time.time(), secs, self.now, to, then]
        self.step()

    def step(self):
        t = self.to
        if t is None or self.app.view is not self:
            return
        f = min((time.time() - t[0]) / t[1], 1.0)
        k = 1 - (1 - f) ** 3
        self.now = map(lambda a, b, k=k: a + (b - a) * k, t[2], t[3])
        if f < 1:
            self.later("atimer", 0.01, self.step)
        else:
            self.to = None
            if t[4] is not None:
                t[4]()
        self.render()

    def inside(self, z, ox, oy):
        """The place next to that where the picture still covers the screen, or is centred."""
        w, h = self.size()
        s = self.fits(self.at) or (w, h)
        rx = max((s[0] * z - w) / 2, 0)
        ry = max((s[1] * z - h) / 2, 0)
        return [z, max(-rx, min(ox, rx)), max(-ry, min(oy, ry)), 0.0, 0.0]

    def turn_page(self, by):
        w = self.size()[0]

        def there(self=self, by=by):
            self.at = self.at + by
            self.now = [1.0, 0.0, 0.0, 0.0, 0.0]
            self.near_ones()
        self.move([1.0, 0.0, 0.0, -by * float(w + self.GAP), 0.0], 0.2, there)

    # ------------------------------------------------ fingers

    def pointer(self, kind, x, y):
        if kind == "down":
            self.mine = self.pop is None and tgui.hit_find(self.hits, x, y) is None
        if not self.mine:
            if kind[-1] != "2":
                View.pointer(self, kind, x, y)
            return
        n = 1
        if kind[-1] == "2":
            n = 2
            kind = kind[:-1]
        now = time.time()
        if kind == "down":
            if self.to is not None:              # stopped on its way
                if self.to[4] is not None:
                    self.now = self.to[3]
                    self.to[4]()
                self.to = None
            self.fing[n] = (x, y)
            if n == 1:
                self.mode = None
                self.t0 = now
            if len(self.fing) == 2:
                self.mode = "pinch"
            self.hold()
        elif kind == "drag" and self.fing.has_key(n):
            self.fing[n] = (x, y)
            self.drag(now)
            self.frame()
        elif kind == "up" and self.fing.has_key(n):
            del self.fing[n]
            if self.fing:                        # the other finger goes on alone
                self.mode = "pan"
                self.hold()
            else:
                self.lift(x, y, now)
                self.render()

    def hold(self):
        """Where fingers and picture are now: drag() counts from here."""
        self.f0 = self.fing.copy()
        self.n0 = self.now[:]
        self.trail = []

    def drag(self, now):
        w, h = self.size()
        z, ox, oy, dx, dy = self.n0
        if self.mode == "pinch":
            (ax, ay), (bx, by) = self.f0[1], self.f0[2]
            (cx, cy), (ex, ey) = self.fing[1], self.fing[2]
            d0 = max(math.sqrt((ax - bx) ** 2 + (ay - by) ** 2), 20.0)
            k = math.sqrt((cx - ex) ** 2 + (cy - ey) ** 2) / d0
            k = max(0.6 / z, min(k, self.BIG * 1.3 / z))
            # the point between the fingers stays between them
            mx = (ax + bx) / 2.0 - w / 2.0
            my = (ay + by) / 2.0 - h / 2.0
            self.now = [z * k, (cx + ex) / 2.0 - w / 2.0 - (mx - ox) * k,
                        (cy + ey) / 2.0 - h / 2.0 - (my - oy) * k, 0.0, 0.0]
            return
        n = self.fing.keys()[0]
        mx = self.fing[n][0] - self.f0[n][0]
        my = self.fing[n][1] - self.f0[n][1]
        if self.mode is None:
            if max(abs(mx), abs(my)) < tgui.TAP_SLOP:
                return
            if z > 1.01:
                self.mode = "pan"
            elif abs(mx) > abs(my):
                self.mode = "side"
            else:
                self.mode = "close"
        self.trail.append((now, mx, my))
        if len(self.trail) > 6:
            del self.trail[0]
        if self.mode == "pan":
            self.now = [z, ox + mx, oy + my, 0.0, 0.0]
        elif self.mode == "side":
            if (mx > 0 and self.at == 0) or (mx < 0 and self.at == len(self.ms) - 1):
                mx = mx / 3
            self.now = [z, ox, oy, float(mx), 0.0]
        else:
            self.now = [z, ox, oy, 0.0, float(my)]

    def lift(self, x, y, now):
        w, h = self.size()
        z, ox, oy, dx, dy = self.now
        vx = vy = 0
        if self.mode is not None and self.trail and now - self.trail[-1][0] < 0.1:
            a, b = self.trail[0], self.trail[-1]
            if b[0] - a[0] > 0.01:
                vx = (b[1] - a[1]) / (b[0] - a[0])
                vy = (b[2] - a[2]) / (b[0] - a[0])
        mode = self.mode
        self.mode = None
        if mode is None:
            if now - self.t0 < 0.4:
                self.tap(x, y, now)
            return
        if mode == "side":
            by = 0
            if (dx < -w * 0.3 or vx < -350) and dx < 0 and self.at < len(self.ms) - 1:
                by = 1
            elif (dx > w * 0.3 or vx > 350) and dx > 0 and self.at > 0:
                by = -1
            if by:
                self.turn_page(by)
                return
        elif mode == "close" and (abs(dy) > 110 or abs(vy) > 700):
            self.app.net.later(0, self.app.back_to_chat)
            return
        z = max(1.0, min(z, self.BIG))
        k = z / self.now[0]
        self.move(self.inside(z, ox * k + vx * 0.18, oy * k + vy * 0.18), 0.25)

    def tap(self, x, y, now):
        if now - self.tapped < 0.35:             # twice: bigger there, or back
            self.tapped = 0
            self.stop_timer("ptimer")
            z, ox, oy = self.now[:3]
            if z > 1.01:
                self.move([1.0, 0.0, 0.0, 0.0, 0.0])
            else:
                w, h = self.size()
                self.move(self.inside(2.5, (w / 2.0 - x) * 1.5, (h / 2.0 - y) * 1.5))
            return
        self.tapped = now

        def once(self=self):
            self.bars = not self.bars
            self.render()
        self.later("ptimer", 0.3, once)


class Film(View, tgui.CanvasView):
    """A video over the whole screen: a tap shows or hides what lies on it, two taps on a side
    jump 10 s, a swipe up or down closes it, the button on the right turns it."""
    WHOLE = 1
    turned = 0
    bars_on = 1
    went = 0
    btimer = None
    ttimer = None
    tries = 0
    then = None

    def __init__(self, app, m):
        tgui.CanvasView.__init__(self, app)
        self.m = m
        self.until = 0             # when the buttons go
        self.dy = 0                # how far a finger has pushed the picture
        self.tapped = (0, 0)
        self.last = (0, 0)

    def body(self, g, w, h):
        app = self.app
        v = app.voice
        m = self.m
        pi = m["photo"]
        g.clear(0)
        fw = w
        fh = w * int(pi.get("h") or 9) / int(pi.get("w") or 16)
        if fh > h:
            fw = h * fw / fh
            fh = h
        x = (w - fw) / 2
        y = (h - fh) / 2 + self.dy
        self.hits = []
        self.hit(0, 0, w, h, self.tap)
        c = v.clip(m["file"]["id"])
        if c is not None and c.out:
            g.hole(x, y, fw, fh, 0)
        else:
            img = app.media.image(pi, fw, fh)
            if img is not None:
                g.blit(img, target=(x, y))
        on = c is not None and c.on
        if on and not self.went:
            self.awake()                         # the 3 s start with the picture
        self.went = on
        if not v.state:
            self.bars_on = 1                     # it ended
        if on and self.bars_on and self.grab is None and time.time() > self.until:
            self.bars_on = 0
        if self.dy or not (self.bars_on or v.state == "load"):
            return
        # above
        veil(g, 0, 0, w, 62, 0, 0, 130)
        icon(g, "back", 27, 32, WHITE)
        self.hit(0, 0, 56, 64, self.go_back)
        icon(g, "turn", w - 74, 32, WHITE)
        self.hit(w - 100, 0, w - 48, 64, self.turn)
        icon(g, "more", w - 24, 32, WHITE)
        self.hit(w - 48, 0, w, 64, self.overflow)
        txt(g, 62, 28, fit(g, to_u(m.get("from") or u""), "name", w - 170), WHITE, "name")
        g.text((62, 49), app.hhmm(m["date"]), fill=0xC8C8C8, font=font("small"))
        # in the middle
        cx = w / 2
        cy = h / 2
        veil(g, cx - 34, cy - 34, cx + 34, cy + 34, 34, 0, 130)
        what = "play40"
        if on:
            what = "pause40"
        elif v.state == "load":
            what = "close"
        icon(g, what, cx, cy, WHITE)
        self.hit(cx - 44, cy - 44, cx + 44, cy + 44, self.toggle)
        # below
        top = h - 64
        veil(g, 0, top, w, h, 0, 0, 130)
        if v.state == "load":
            n = v.part()
            rr(g, 20, top + 18, w - 20, top + 22, 2, 0x707070)
            if n > 1:
                rr(g, 20, top + 18, 20 + (w - 40) * n / 100, top + 22, 2, WHITE)
            g.text((20, top + 48), u"%d%% / %s" % (n, fileinfo.human_size(v.size)), fill=WHITE,
                   font=font("small"))
            return
        if c is None or not c.total():
            return
        for name, bx, act in (("back10", cx - 100, self.back), ("on10", cx + 100, self.on)):
            veil(g, bx - 24, cy - 24, bx + 24, cy + 24, 24, 0, 110)
            icon(g, name, bx, cy, WHITE)
            self.hit(bx - 32, cy - 36, bx + 32, cy + 36, act)
        self.shows = (0, h)
        total = c.total() / 1000
        pos = self.seek_line(g, 20, w - 20, top + 20, m["file"]["id"], c.pos() / 1000.0, total,
                             0x8A8A8A, WHITE)
        pos = int(pos)
        g.text((20, top + 48), u"%d:%02d" % (pos / 60, pos % 60), fill=WHITE, font=font("small"))
        t = u"%d:%02d" % (total / 60, total % 60)
        g.text((w - 20 - width(g, t, "small"), top + 48), t, fill=WHITE, font=font("small"))
        if on:
            self.later("btimer", 0.25, self.render)      # the knob; and the end of the buttons

    def awake(self):
        self.bars_on = 1
        self.until = time.time() + 3

    def show(self):
        self.awake()
        View.show(self)

    def toggle(self):
        self.awake()
        self.app.play_here(self.m["file"])
        self.render()

    def jump(self, secs):
        c = self.app.voice.clip(self.m["file"]["id"])
        if c is not None and c.total():
            c.seek(c.pos() + secs * 1000)
        self.awake()
        self.render()

    def back(self):
        self.jump(-10)

    def on(self):
        self.jump(10)

    def tap(self):
        now = time.time()
        x = self.last[0]
        w = self.size()[0]
        side = 0
        if x < w / 3:
            side = -1
        elif x > w * 2 / 3:
            side = 1
        if side and self.tapped[1] == side and now - self.tapped[0] < 0.4:
            self.jump(10 * side)
            return
        self.tapped = (now, side)
        if self.bars_on:
            self.bars_on = 0
        else:
            self.awake()
        self.render()

    def turn(self, then=None):
        """Lies the screen down for a wide video, or stands it up; then() afterwards."""
        self.turned = not self.turned
        try:
            if not glview.WIDE[0]:
                appuifw.app.orientation = self.turned and "landscape" or "portrait"
        except:
            self.app.log("turn: not possible")
        self.awake()
        self.tries = (20, 0)[glview.WIDE[0]]
        self.then = then
        self.turning()

    def turning(self):
        """The phone turns in its own time: looks until the screen has the new shape."""
        S = glview.STAGE
        if not self.on_chip():
            return
        S.lib.lock()
        try:
            S.fit(1)
            self.draw()
        finally:
            S.lib.unlock()
        self.tries = self.tries - 1
        if (S.size[0] > S.size[1]) != self.turned and self.tries:
            self.later("ttimer", 0.05, self.turning)
        elif self.then is not None:
            self.app.net.later(0, self.then)

    # a finger that pushes it off
    def pointer(self, kind, x, y):
        self.last = (x, y)
        View.pointer(self, kind, x, y)
        if kind == "up" and self.dy:
            far = abs(self.dy) > 70
            self.dy = 0
            if far:
                self.go_back()
            else:
                self.render()

    def body_scroll(self, d):
        self.dy = self.dy - d
        return 1

    def glide(self):
        self.fling = None

    def back_swipe(self, x0, y0):
        return 0

    def swipe(self, to_left, x0, y0):
        pass

    def key(self, k):
        if k in ("select", "5"):
            self.toggle()


# ---------------------------------------------------------------- gallery

class Gallery(View, tgui.CanvasView):
    """The phone's photos and videos, newest first: tap to pick, then send."""
    ROLL = "px"
    SIDE = 118
    ONE = 0                    # 1: one tap on a photo is the answer (tgsets.PickPhoto)

    def __init__(self, app, key):
        tgui.CanvasView.__init__(self, app)
        self.key_ = key
        self.px = 0.0
        self.max_px = 0
        self.picked = []           # paths in the order they were tapped
        self.caption = u""
        self.finder = None
        self.thumbs = None

    def open(self):
        self.thumbs = gallery.Thumbs(self.app, self.SIDE, self.new)
        self.finder = gallery.Finder(self.app, self.new)

    def close(self):
        for x in (self.finder, self.thumbs):
            if x is not None:
                x.stop()

    def new(self):
        """More files or a small picture: painted at most ten times a second."""
        if self.app.view is self and self.dtimer is None:
            self.later("dtimer", 0.1, self.render)

    def body(self, g, w, h):
        P = pal()
        g.clear(P["paper"])
        S = self.SIDE
        rows = []
        if self.finder is not None:
            rows = self.finder.rows
            if self.ONE:
                rows = filter(lambda r: not r[2], rows)
        n = len(rows)
        foot = 0
        if self.picked:
            foot = 60
        self.max_px = max((n + 2) / 3 * (S + 3) + 60 - (h - 56) + foot, 0)
        self.px = max(0.0, min(self.px, float(self.max_px)))
        top = 59 - int(self.px)
        lo, hi = self.roll(g, 56, h)
        i = max((int(self.px) + lo - 56) / (S + 3), 0) * 3
        shown = []
        later = []
        while i < n:
            y = top + i / 3 * (S + 3)
            if y >= hi:
                break
            if y < h and y + S > 56:
                shown.append(rows[i])
            else:
                later.append(rows[i])
            self.cell(g, i % 3 * (S + 3), y, S, rows[i])
            i = i + 1
        self.still(g)
        if self.tp is None or self.fling is None:
            self.thumbs and self.thumbs.ask(shown + later)
        if not n:
            t = tr(u"No photos or videos on this phone.")
            if self.finder is None or self.finder.on:
                t = tr(u"Looking for photos...")
            centred(g, 0, w, 300, t, P["grey"], "text")
        if self.picked:
            y = h - 60
            g.rectangle((0, y, w, h), fill=P["head"])
            t = self.caption.replace(u"\n", u" ") or tr(u"Add a caption...")
            txt(g, 20, y + 36, fit(g, t, "text", w - 110), self.caption and WHITE or P["sub"], "text")
            self.hit(0, y, w - 84, h, self.write)
            disc(g, w - 68, y - 22, 56, P["accent"])
            icon(g, "send", w - 39, y + 6, WHITE)
            c = unicode(str(len(self.picked)))
            bw = max(width(g, c, "smallb") + 12, 22)
            rr(g, w - 12 - bw, y + 20, w - 12, y + 42, 11, WHITE)
            centred(g, w - 12 - bw, w - 12, y + 36, c, P["accent"], "smallb")
            self.hit(w - 84, y - 30, w, h, self.send)
        if self.ONE:
            self.bar(g, w, tr(u"Choose a photo"))
        else:
            self.bar(g, w, tr(u"Gallery"), n and tr(u"Photos and videos: %d") % n or None,
                     [("file", self.files)])

    def cell(self, g, x, y, S, row):
        P = pal()
        date, path, vid = row
        t = self.thumbs and self.thumbs.have.get(path)
        if t and t[0] is not None:
            g.blit(t[0], target=(x, y))
        else:
            g.rectangle((x, y, x + S, y + S), fill=P["sec"])
            icon(g, vid and "video" or "photo", x + S / 2, y + S / 2, P["muted"])
        if vid and t:
            tx = u"%d:%02d" % (t[1] / 60, t[1] % 60)
            tw = width(g, tx, "tiny")
            veil(g, x + 4, y + S - 22, x + tw + 30, y + S - 4, 9, 0, 130)
            icon(g, "play20", x + 14, y + S - 13, WHITE)
            txt(g, x + 24, y + S - 8, tx, WHITE, "tiny", None)
        if path in self.picked:
            g.rectangle((x, y, x + S, y + S), outline=P["accent"], width=6)
            disc(g, x + S - 30, y + 4, 26, P["accent"])
            centred(g, x + S - 30, x + S - 4, y + 22, unicode(str(self.picked.index(path) + 1)),
                    WHITE, "smallb")
        elif not self.ONE:
            glass(g, x + S - 30, y + 4, 26, 0, 70)
            icon(g, "ring", x + S - 17, y + 17, WHITE)
        if y + S > 56:
            self.hit(x, max(y, 56), x + S, y + S, ("pick", path))

    def touch_act(self, a):
        if a[0] == "pick":
            if a[1] in self.picked:
                self.picked.remove(a[1])
            elif len(self.picked) < 10:
                self.picked.append(a[1])
            else:
                self.app.show_toast(tr(u"Gallery"), tr(u"At most 10 at a time."))
            self.draw()

    def write(self):
        t = self.app.ask_text(tr(u"Caption"), self.caption)
        if t is not None:
            self.caption = t
        self.draw()

    def send(self):
        self.app.send_gallery(self.key_, self.picked, self.caption)

    def files(self):
        self.app.close_gallery()
        self.app.attach_file()

    def body_scroll(self, d):
        old = self.px
        self.px = max(0.0, min(self.px + d, float(self.max_px)))
        return self.px != old

    def swipe(self, to_left, x0, y0):
        if not to_left and x0 < 80:
            self.app.net.later(0, self.go_back)


# ---------------------------------------------------------------- video message

class VideoNote(View, tgui.CanvasView):
    """A round video: the camera first, a red button starts and ends the recording."""
    GPU = 0
    D = 300
    TOP = 90
    if glview.WIDE[0]:          # the E6's screen is less high
        D = 210
        TOP = 64

    def __init__(self, app, key):
        tgui.CanvasView.__init__(self, app)
        self.chat = key
        self.state = "ready"           # "ready", "rec", "work", "review"
        self.last = None               # the last picture, once the camera is off
        self.shown = None
        self.ms = 0
        self.gen = 0
        self.rec = videonote.Recorder(app.media.folder + "note_%d" % int(time.time()),
                                      self.new, app.log)
        self.rec.cam.set_self_box((self.D, self.D))

    def open(self):
        glview.STAGE.trim()
        self.rec.open()
        self.tick()

    def new(self):
        if self.rec.cam.refused == 1:
            self.rec.cam.refused = 2
            self.app.show_toast(tr(u"Switch camera"), tr(u"Another app is using that camera."))
        if self.app.view is self:
            self.render()

    def tick(self):
        if self.app.view is not self or self.state not in ("ready", "rec"):
            return
        try:
            e32.reset_inactivity()         # the light stays on
        except:
            pass
        if self.state == "rec" and self.rec.seconds() >= videonote.LONGEST:
            self.finish()
            return
        self.app.net.later(0.25, self.tick)

    def begin(self):
        if self.state == "ready" and self.rec.live():
            self.state = "rec"
            self.rec.start()
            self.draw()

    def finish(self):
        if self.state != "rec":
            return
        self.rec.stop()
        self.last = self.picture_now()
        self.state = "work"
        self.draw()
        self.app.net.later(0.1, lambda self=self: self.app.safe(self.make))

    def make(self):
        self.ms = self.rec.make()
        if self.app.view is not self:
            return
        if not self.ms:
            self.app.close_note()
            self.app.show_toast(tr(u"Video message"), tr(u"Too short, nothing was recorded."))
            return
        self.state = "review"
        if sound.clips():
            self.GPU = 1                # the camera is off: the chip may draw, and play it
            self.show()
        else:
            self.draw()

    def picture_now(self):
        f = self.rec.cam.frame()
        if f is not None and (f[1], f[2]) == (self.D, self.D):
            self.shown = f[0]
        return self.shown

    def flip(self):
        if not self.changing():
            self.rec.cam.switch_camera()
            self.draw()

    def changing(self):
        """The camera asked for has no picture yet: the old one stays, darker."""
        cam = self.rec.cam
        if not self.rec.live():
            return self.last is None and self.shown is not None and not self.rec.broken()
        return self.last is None and cam.img_cam not in (-1, cam.cam)

    # flash: for photos off, auto or on (kept until the app ends), for films the lamp
    mode = "video"
    lamp = 0
    PHOTO = [0]

    def flash_now(self):
        if self.mode == "photo":
            return self.PHOTO[0]
        return self.lamp and videonote.LIGHT

    def flash_next(self):
        if self.mode == "photo":
            self.PHOTO[0] = (self.PHOTO[0] + 1) % 3
        else:
            self.lamp = not self.lamp
        self.rec.cam.set_flash(self.flash_now())
        self.draw()

    def flash_part(self):
        """For the bar, where the camera has one."""
        cam = self.rec.cam
        need = videonote.LIGHT
        if self.mode == "photo":
            need = 3
        if self.state not in ("ready", "rec") or not self.rec.live() or cam.flashes & need != need:
            return []
        n = self.flash_now()
        return [((n == 0 and "flashoff") or (n == 1 and "flashauto") or "flash", self.flash_next)]

    def send(self):
        if self.state == "review":
            self.app.send_note(self, self.rec.path)

    def drop(self):
        self.app.close_note()

    def watch(self):
        if self.on_chip():
            self.app.voice.toggle({"id": "note"}, self.rec.path)
        else:
            self.app.open_in_phone(self.rec.path)

    def close(self, keep=0):
        self.gen = self.gen + 1
        self.rec.close(keep)

    def go_back(self):
        if self.pop is not None:
            self.close_pop()
        elif self.state != "work":
            self.drop()

    def body(self, g, w, h):
        P = pal()
        g.clear(P["chat"])
        D = self.D
        x = (w - D) / 2
        y = self.TOP
        im = self.last
        if im is None:
            im = self.picture_now()
        chip = getattr(g, "gl", 0)
        if chip:
            disc_big(g, x - 5, y - 5, D + 10, P["line"])        # it draws no empty circles
        if im is None:
            disc_big(g, x, y, D, P["sec"])
            t = tr(u"Starting the camera...")
            if self.rec.broken():
                t = tr(u"The camera is not available.")
            centred(g, x, x + D, y + D / 2 + 6, t, P["grey"], "small")
        else:
            g.blit(im, target=(x, y), mask=round_mask(D))
            if self.changing():
                veil(g, x, y, x + D, y + D, D / 2, 0, 140)
        if not chip:
            g.ellipse((x - 5, y - 5, x + D + 5, y + D + 5), outline=P["line"], width=4)
        secs = self.ms / 1000.0
        c = self.app.voice.clip("note")
        if c is not None:
            if c.out:
                g.hole(x, y, D, D, D / 2.0)
                g.ring(x + 2, y + 2, D - 4, WHITE, 3.0)
            secs = max(c.total() - c.pos(), 0) / 1000.0
        if self.state == "rec":
            secs = self.rec.seconds()
            part = min(secs / videonote.LONGEST, 1.0) * 2 * math.pi
            if part > 0.02:
                g.arc((x - 5, y - 5, x + D + 5, y + D + 5), math.pi / 2 - part, math.pi / 2,
                      outline=P["red"], width=5)
        by = h - 118
        if self.state != "ready":
            t = u"%d:%02d" % (int(secs) / 60, int(secs) % 60)
            tw = width(g, t, "title")
            if self.state == "rec":
                disc(g, w / 2 - tw / 2 - 20, y + D + 30, 12, P["red"])
            centred(g, 0, w, y + D + 43, t, P["text"], "title")
        else:
            centred(g, 0, w, y + D + 43, tr(u"Up to one minute"), P["grey"], "text")
        if self.state == "ready" or self.state == "rec":
            disc(g, w / 2 - 36, by, 72, WHITE)
            if self.state == "rec":
                rr(g, w / 2 - 14, by + 22, w / 2 + 14, by + 50, 5, P["red"])
                self.hit(w / 2 - 50, by - 14, w / 2 + 50, h, self.finish)
            else:
                disc(g, w / 2 - 30, by + 6, 60, self.rec.live() and P["red"] or P["muted"])
                self.hit(w / 2 - 50, by - 14, w / 2 + 50, h, self.begin)
            if self.rec.live():
                disc(g, w - 88, by + 12, 48, P["sec"])
                icon(g, "flip30", w - 64, by + 36, P["icon"])
                self.hit(w - 104, by - 10, w - 24, h - 20, self.flip)
        elif self.state == "work":
            centred(g, 0, w, h - 60, tr(u"Preparing..."), P["grey"], "text")
        else:
            if c is None or not c.on:
                glass(g, w / 2 - 36, y + D / 2 - 36, 72, 0, 110)
                icon(g, "play", w / 2, y + D / 2, WHITE)
            self.hit(x, y, x + D, y + D, self.watch)
            self.button(g, 24, h - 80, w / 2 - 10, h - 34, tr(u"Discard"), P["red"], self.drop)
            self.button(g, w / 2 + 10, h - 80, w - 24, h - 34, tr(u"Send"), P["accent"], self.send)
        right = []
        if self.state == "ready":
            right = [("file", self.app.video_from_file)]
        right = right + self.flash_part()
        self.bar(g, w, tr(u"Video message"), self.app.client.short_name(self.chat), right)


class CameraShot(VideoNote):
    """The camera of a chat: a photo or a video, looked at once and sent."""
    TOP = 56
    BOX = (360, 480)
    if glview.WIDE[0]:
        BOX = (360, 310)
    mode = "photo"                      # or "video"
    photo = None                        # the photo that waits to be sent
    caption = u""

    def __init__(self, app, key):
        VideoNote.__init__(self, app, key)
        cam = self.rec.cam
        cam.size = (640, 480)
        cam.kbps = 1000
        cam.set_self_box(self.BOX)

    def open(self):
        glview.STAGE.trim()
        self.rec.cam.flash = self.flash_now()
        self.rec.open(videonote.callvideo.CAM_REAR)
        self.tick()

    def picture_now(self):
        f = self.rec.cam.frame()
        if f is not None:
            self.shown = f[0]
        return self.shown

    def swap(self):
        if self.state == "ready":
            self.mode = self.mode == "photo" and "video" or "photo"
            self.rec.cam.set_flash(self.flash_now())
            self.draw()

    def begin(self):
        if self.mode == "video":
            VideoNote.begin(self)
        elif self.state == "ready" and self.rec.live():
            self.state = "work"
            self.gen = self.gen + 1
            self.rec.cam.shot = self.taken
            self.rec.cam.send("J " + self.rec.base + ".j")
            self.draw()
            self.app.net.later(15, lambda self=self, gen=self.gen: self.late(gen))

    def late(self, gen):
        if gen == self.gen and self.state == "work" and self.app.view is self:
            self.failed()

    def failed(self):
        self.gen = self.gen + 1
        self.rec.cam.shot = None
        self.state = "ready"
        self.app.show_toast(tr(u"Camera"), tr(u"The photo could not be taken."))
        self.draw()

    def taken(self, err, turn):
        """The helper has written the photo: upright and 1280 points long, then shown."""
        if self.state != "work" or self.app.view is not self:
            return
        if err:
            self.failed()
            return
        raw = to_u(self.rec.base + ".j")
        out = to_u(self.rec.base + ".jpg")
        gen = self.gen

        def made(ok, self=self, out=out, gen=gen):
            self.app.net.later(0, lambda self=self, ok=ok, out=out, gen=gen:
                               self.app.safe(self.look, ok, out, gen))
        exif = fileinfo.exif_turn(raw)
        self.app.log("photo: turned by %d (the file says %d)" % (exif or turn, exif))
        gallery.shrink(raw, out, 1280, made, 1, exif or turn)

    def look(self, ok, out, gen):
        if gen != self.gen or self.app.view is not self:
            return
        voice.remove(self.rec.base + ".j")
        if not ok:
            self.failed()
            return
        import tgplay

        def ready(err, w, h, self=self, gen=gen, tgplay=tgplay):
            if gen != self.gen or self.app.view is not self:
                return
            if not err:
                im = graphics.Image.new((w, h), "RGB16")
                tgplay.paint(im)
                self.last = im
            else:
                self.last = self.shown
            self.gen = gen + 1
            self.photo = out
            self.state = "review"
            # both together leave the phone's caption box no graphics memory: it hangs
            self.rec.cam.off()
            self.draw()
        side = self.BOX[1]
        if self.rec.cam.shape()[0] > self.rec.cam.shape()[1]:
            side = self.BOX[0]
        tgplay.thumb(out, side, 0, ready, 1)

    def drop(self):
        if self.photo is None:
            self.app.close_note()
            return
        self.photo = self.last = None
        self.rec.cam.start(self.rec.cam.cam)    # the next try
        self.caption = u""
        self.state = "ready"
        self.draw()

    def write(self):
        t = self.app.ask_text(tr(u"Caption"), self.caption)
        if t is not None:
            self.caption = t
        self.draw()

    def send(self):
        if self.state != "review":
            return
        if self.photo is not None:
            self.app.send_note(self, self.photo, tr(u"Photo"), None, self.caption)
        else:
            self.app.send_note(self, self.rec.path, tr(u"Video"), None, self.caption)

    def close(self, keep=0):
        VideoNote.close(self, keep)
        if keep and self.photo is not None:
            voice.remove(self.rec.path)

    def body(self, g, w, h):
        P = pal()
        g.clear(0)
        bw, bh = self.BOX
        im = self.last
        if im is None:
            im = self.picture_now()
        c = self.app.voice.clip("note")
        secs = self.ms / 1000.0
        if im is None:
            t = tr(u"Starting the camera...")
            if self.rec.broken():
                t = tr(u"The camera is not available.")
            centred(g, 0, w, self.TOP + bh / 2, t, P["grey"], "text")
        else:
            iw, ih = im.size
            x = (w - iw) / 2
            y = self.TOP + (bh - ih) / 2
            g.blit(im, target=(x, y))
            if self.changing():
                veil(g, x, y, x + iw, y + ih, 0, 0, 140)
            if c is not None and c.out:
                g.hole(x, y, iw, ih, 0)
        if c is not None:
            secs = max(c.total() - c.pos(), 0) / 1000.0
        if self.state == "rec":
            secs = self.rec.seconds()
        mid = (self.TOP + bh + h) / 2
        if self.state in ("ready", "rec"):
            live = self.rec.live()
            colour = self.mode == "video" and P["red"] or WHITE
            disc(g, w / 2 - 36, mid - 36, 72, WHITE)
            disc(g, w / 2 - 30, mid - 30, 60, 0)
            if self.state == "rec":
                rr(g, w / 2 - 13, mid - 13, w / 2 + 13, mid + 13, 5, P["red"])
                self.hit(w / 2 - 50, mid - 40, w / 2 + 50, h, self.finish)
            else:
                disc(g, w / 2 - 27, mid - 27, 54, live and colour or P["muted"])
                self.hit(w / 2 - 50, mid - 40, w / 2 + 50, h, self.begin)
                x = 12
                for m, t in (("photo", tr(u"Photo")), ("video", tr(u"Video"))):
                    on = m == self.mode
                    tw = width(g, t, "smallb")
                    if on:
                        rr(g, x, mid - 14, x + tw + 14, mid + 14, 14, P["sec"])
                    txt(g, x + 7, mid + 5, t, on and P["link"] or WHITE, "smallb")
                    x = x + tw + 14
                self.hit(0, mid - 40, w / 2 - 50, h, self.swap)
                if live:
                    icon(g, "flip30", w - 52, mid, WHITE)
                    self.hit(w - 100, mid - 40, w, h, self.flip)
        elif self.state == "work":
            centred(g, 0, w, mid + 6, tr(u"Preparing..."), P["grey"], "text")
        else:
            if self.photo is None:
                if c is None or not c.on:
                    glass(g, w / 2 - 36, self.TOP + bh / 2 - 36, 72, 0, 110)
                    icon(g, "play", w / 2, self.TOP + bh / 2, WHITE)
                self.hit(0, self.TOP, w, self.TOP + bh, self.watch)
            t = self.caption.replace(u"\n", u" ") or tr(u"Add a caption...")
            txt(g, 20, mid + 6, fit(g, t, "text", w - 110), self.caption and WHITE or P["grey"], "text")
            self.hit(0, self.TOP + bh, w - 84, h, self.write)
            disc(g, w - 68, mid - 28, 56, P["accent"])
            icon(g, "send", w - 39, mid, WHITE)
            self.hit(w - 84, mid - 34, w, h, self.send)
        sub = None
        if self.state == "rec" or (self.state == "review" and self.photo is None):
            sub = u"%d:%02d" % (int(secs) / 60, int(secs) % 60)
        elif self.mode == "video" and self.state == "ready":
            sub = tr(u"Up to one minute")
        right = []
        if self.state == "review" and self.photo is not None:
            right = [("del", self.drop)]
        right = right + self.flash_part()
        self.bar(g, w, self.app.client.short_name(self.chat), sub, right)


class Media(OldMedia):
    def work(self):
        if self.jobs and glview.STAGE.moving():     # looking at a picture's size alone takes 0.3 s
            self.app.net.later(0.15, self.work)
            return
        OldMedia.work(self)


def is_round(m):
    return bool(m.get("photo")) and m["media"][:13] == "Video message"


def round_mask(d):
    k = ("round", d)
    m = KIT.veils.get(k)
    if m is None:
        m = graphics.Image.new((d, d), "L")
        m.clear(0)
        m.ellipse((0, 0, d, d), fill=0xFFFFFF, outline=0xFFFFFF)
        KIT.veils[k] = m
        KIT.vorder.append(k)
    return m


def disc_big(g, x, y, d, colour):
    g.ellipse((x, y, x + d, y + d), fill=colour, outline=colour)


class Record(View, OldRecordView):
    """Voice message: red dot and time while recording, then listen, delete or send."""

    def body(self, g, w, h):
        P = pal()
        g.clear(P["chat"])
        cx = w / 2
        cy = h / 2 - 50
        now = self.app.voice.look("rec")
        secs = self.ms / 1000
        t = u"%d:%02d" % (secs / 60, secs % 60)
        if self.state == "rec":
            r = 60 + min(self.peak, 32767) * 28 / 32768        # follows your voice
            c = tgui.mix(P["chat"], P["accent"], 22, 100)
            g.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c, outline=c)
            disc(g, cx - 48, cy - 48, 96, P["accent"])
            icon(g, "mic", cx, cy, WHITE)
            disc(g, cx - 48, cy + 111, 12, P["red"])
            txt(g, cx - 26, cy + 124, t, P["text"], "title")
            self.button(g, w / 2 - 75, h - 80, w / 2 + 75, h - 34, tr(u"Stop"), P["accent"],
                        self.finish)
        else:
            disc(g, cx - 48, cy - 48, 96, P["accent"])
            ic = "play"
            if now is not None and now[0] == "play":
                ic = "pause"
            icon(g, ic, cx, cy, WHITE)
            self.hit(cx - 60, cy - 60, cx + 60, cy + 60, self.listen)
            back = tgui.mix(P["chat"], P["accent"], 35, 100)
            rr(g, 40, cy + 80, w - 40, cy + 84, 2, back)
            if now is not None and secs:
                rr(g, 40, cy + 80, 40 + max(int((w - 80) * min(now[1], secs) / secs), 6), cy + 84,
                   2, P["accent"])
                t = u"%d:%02d / " % (now[1] / 60, now[1] % 60) + t
            centred(g, 0, w, cy + 124, t, P["text"], "title")
            if self.state == "send":
                centred(g, 0, w, h - 50, tr(u"Preparing..."), P["grey"], "text")
            else:
                self.button(g, 24, h - 80, w / 2 - 10, h - 34, tr(u"Discard"), P["red"],
                            self.app.discard_recording)
                self.button(g, w / 2 + 10, h - 80, w - 24, h - 34, tr(u"Send"), P["accent"],
                            self.send)
        self.bar(g, w, tr(u"Voice message"), self.app.client.short_name(self.chat))


# ---------------------------------------------------------------- calls

CALL_BACKS = {"wait": (0x3F8BEA, 0x5F6CEC, 0x8A56DC), "talk": (0x17A3C4, 0x2F8FD8, 0x4576E9),
              "over": (0x3A4A5C, 0x2B3846, 0x1E2833)}


def glass(g, x, y, d, colour, alpha):
    """A see-through circle; alpha 0..255."""
    if getattr(g, "gl", 0):
        g.flat(x, y, d, d, colour, alpha / 255.0, d / 2.0)
        return
    k = ("glass", d, alpha)
    m = KIT.veils.get(k)
    if m is None:
        m = graphics.Image.new((d, d), "L")
        m.clear(0)
        disc(m, 0, 0, d, alpha * 0x10101)
        KIT.veils[k] = m
        KIT.vorder.append(k)
    g.blit(KIT.tile(colour, d, d), target=(x, y), source=((0, 0), (d, d)), mask=m)


SMALL = (120, 150)         # box of the small picture in a video call


class CallScreen(View, OldCallView):
    """Telegram for Android's call: coloured background, big picture, round buttons below.
    The other person's video fills the screen; a tap hides or shows the buttons."""
    GPU = 0

    def __init__(self, app):
        OldCallView.__init__(self, app)
        self.full = 0
        self.swap = 0            # our own picture fills the screen, the other one is small

    def ground(self, g, w, h, st):
        k = "talk"
        if st == "ended":
            k = "over"
        elif st != "connected":
            k = "wait"
        im = CACHE.get(("call", k, w, h))
        if im is None:
            im = graphics.Image.new((w, h))
            a, b, c = CALL_BACKS[k]
            half = h / 2
            for y in range(0, h, 4):
                if y < half:
                    col = tgui.mix(a, b, y, half)
                else:
                    col = tgui.mix(b, c, y - half, h - half)
                im.rectangle((0, y, w, y + 4), fill=col)
            CACHE.put(("call", k, w, h), im)
        g.blit(im)

    def round(self, g, cx, y, ic, label, act, on=0, colour=None):
        """A 60 px button with its name below; on: white with a dark icon."""
        if colour is not None:
            disc(g, cx - 30, y, 60, colour)
            fg = WHITE
        elif on:
            disc(g, cx - 30, y, 60, WHITE)
            fg = 0x2B4A66
        else:
            glass(g, cx - 30, y, 60, WHITE, 56)
            fg = WHITE
        if self.pressed(act):
            glass(g, cx - 30, y, 60, 0, 50)
        icon(g, ic, cx, y + 30, fg)
        centred(g, cx - 44, cx + 44, y + 80, fit(g, label, "small", 88), WHITE, "small")
        self.hit(cx - 42, y - 8, cx + 42, y + 90, act)

    def controls(self, g, w, y):
        app = self.app
        vid = app.call_video_on()
        out = []
        if vid:
            to = app.call_video_cam() and tr(u"Rear") or tr(u"Front")
            out.append(("flip30", to, app.call_switch_camera, 0, None))
        else:
            out.append(("speaker30", tr(u"Speaker"), app.call_cycle_route,
                        app.call_route() != 0, None))
        if app.call_video_ok():
            out.append((vid and "video30" or "videooff30", tr(u"Video"), app.call_toggle_video,
                        vid, None))
        muted = app.call_muted()
        out.append((muted and "micoff30" or "mic30", muted and tr(u"Unmute") or tr(u"Mute"),
                    app.call_toggle_mute, muted, None))
        out.append(("end30", tr(u"End"), app.call_hangup, 0, 0xF01D2C))
        n = len(out)
        for i in range(n):
            ic, label, act, on, col = out[i]
            self.round(g, w * (2 * i + 1) / (2 * n), y, ic, label, act, on, col)

    def flip(self):
        self.full = not self.full
        self.app.redraw()

    def go_back(self):
        """The arrow asks before it ends a call that is running."""
        st = (self.app.client.cs or {}).get("state")
        if self.pop is not None:
            self.close_pop()
        elif st == "ended":
            self.app.close_call()
        else:
            self.app.call_exit_key()

    def exchange(self):
        self.swap = not self.swap
        self.app.redraw()

    def picture(self, g, f, x, y, w, h):
        """One video picture, centred in its box (right aligned in the corner). Returns its place."""
        if f is None or f[1] > w or f[2] > h:        # none yet, or still the size it had before
            g.rectangle((x, y, x + w, y + h), fill=0x101820)
            centred(g, x, x + w, y + h / 2 + 5, u"...", WHITE, "small")
            return x, y, x + w, y + h
        if w == SMALL[0]:
            x = x + w - f[1]
        else:
            x = x + (w - f[1]) / 2
            y = y + (h - f[2]) / 2
        g.blit(f[0], target=(x, y))
        return x, y, x + f[1], y + f[2]

    def body(self, g, w, h):
        app = self.app
        cs = app.client.cs
        if cs is None:
            g.clear(CALL_BACKS["over"][1])
            return
        key = cs["key"]
        st = cs["state"]
        name = app.client.peer_name(key)
        status = self.state_text(cs)
        live = self.live()
        vid = live and app.call_video_on()
        by = h - 118
        vh = min(300, by - 130)             # less on the E6
        peer = None
        if live and app.call_peer_video():
            peer = app.call_peer_frame()
            swap = self.swap and vid
            for name_, box in (("set_peer_box", swap and SMALL or (w, h)),
                               ("set_self_box", peer is None and (w - 40, vh) or
                                swap and (w, h) or SMALL)):
                f = getattr(app.call_video, name_, None)
                if f is not None:
                    f(box)
        elif vid:
            app.call_video.set_self_box((w - 40, vh))
        if peer is not None:
            big, small = peer, None
            if vid:
                small = app.call_video.frame()
                if swap:
                    big, small = small, peer
            g.clear(0)
            self.picture(g, big, 0, 0, w, h)
            self.hit(0, 0, w, h, self.flip)
            if vid:
                x1, y1, x2, y2 = self.picture(g, small, w - 12 - SMALL[0], self.full and 12 or 66,
                                              SMALL[0], SMALL[1])
                g.rectangle((x1 - 1, y1 - 1, x2 + 1, y2 + 1), outline=WHITE)
                self.hit(x1 - 10, y1 - 10, w, y2 + 10, self.exchange)
            if self.full:
                return
            veil(g, 0, 0, w, 56, 0, 0, 90)
            veil(g, 0, by - 14, w, h, 0, 0, 90)
        else:
            self.ground(g, w, h, st)
        icon(g, "back", 27, 28, WHITE)
        self.hit(0, 0, 54, 56, self.go_back)
        if peer is not None:
            txt(g, 66, 25, fit(g, name, "head", w - 80), WHITE, "head")
            txt(g, 66, 45, fit(g, status, "small", w - 80), WHITE, "small")
        else:
            y = min(100, by - 296)
            if vid:
                self.picture(g, app.call_video.frame(), 20, 58, w - 40, vh)
                y = vh + 92
            else:
                glass(g, w / 2 - 84, y, 168, WHITE, 26)
                glass(g, w / 2 - 72, y + 12, 144, WHITE, 40)
                app.avatars.draw(g, key, name, app.client.peer(key).get("photo"), w / 2 - 60,
                                 y + 24, 120)
                y = y + 210
            centred(g, 0, w, y, fit(g, name, "big", w - 30), WHITE, "big")
            centred(g, 0, w, y + 28, fit(g, status, "text", w - 30), WHITE, "text")
            y = y + 54
            lines = []
            for n in self.notes(g, key, live):
                lines = lines + wrap(g, n, "small", w - 50, 3)
            if not lines and st == "connected" and cs["emoji"]:
                lines = [tr(u"Key:") + u" " + to_u(cs["emoji"])]
            for l in lines:
                if y < by - 14:
                    centred(g, 0, w, y, l, WHITE, "small")
                    y = y + 19
        if live:
            self.controls(g, w, by)
        elif st == "incoming":
            self.round(g, w / 4, by, "end30", tr(u"Decline"), app.call_hangup, 0, 0xF01D2C)
            self.round(g, w * 3 / 4, by, "call30", tr(u"Accept"), app.call_primary, 0, 0x3FC255)
        elif st == "ended":
            self.round(g, w / 2, by, "close", tr(u"Close"), app.close_call)
        else:
            self.round(g, w / 2, by, "end30", tr(u"End"), app.call_hangup, 0, 0xF01D2C)


# ---------------------------------------------------------------- switching it on

FONT_SIZES = {"title": (20, 1), "head": (18, 1), "name": (18, 1), "text": (18, 0),
              "prev": (17, 0), "small": (15, 0), "smallb": (15, 1), "tiny": (13, 0),
              "tab": (17, 1), "avatar": (21, 1), "big": (30, 1), "text_s": (16, 0),
              "text_t": (14, 0), "text_l": (20, 0), "text_x": (23, 0)}


def own_show(self, show=tgui.CanvasView.show):
    """The screens not made for this look (sign-in, calls) keep the softkeys."""
    if not isinstance(self, View):
        bars(1)
    show(self)


def install():
    """Makes tgui's screens these ones; tgui.init_touch() said yes."""
    aa = tgui._AA
    for k in FONT_SIZES.keys():
        s, bold = FONT_SIZES[k]
        tgui.FONTS[k] = (None, s, aa | (bold and tgui._BOLD))
        if not tgui.FALLBACK.has_key(k):
            tgui.FALLBACK[k] = "normal"
    tgui.TEXT_SIZES[:] = [(u"Normal", "text", 22, 17), (u"Small", "text_s", 20, 15),
                          (u"Tiny", "text_t", 17, 13), (u"Large", "text_l", 25, 19),
                          (u"Very large", "text_x", 28, 22)]
    tgui.EMW = 22
    tgui.txt = txt
    tgui.FRAME = 0.012
    tgui.AVATAR_COLOURS = AVATARS
    for theme, P in ((tgui.DARK_THEME, DARK), (tgui.LIGHT, LIGHT)):
        theme.update({"PAPER": P["paper"], "HEAD": P["head"], "TEXT": P["text"],
                      "GREY": P["grey"], "GREY_LIGHT": P["grey"], "LINE": P["line"],
                      "BLUE": P["accent"], "BLUE_DARK": P["link"], "BG_CHAT": P["chat"],
                      "HEADER_SUB": P["sub"], "MUTED": P["muted"], "CARD": P["sec"],
                      "FIELD": P["sec"]})
    tgui.DARK_THEME.update({"SEL": 0x2B3947, "PLAY_BG": 0x0E1621, "CHIP": 0x1E2B38})
    tgui.ChatListView = ChatList
    tgui.ChatView = Chat
    tgui.ProfileView = Profile
    tgui.RecordView = Record
    tgui.CallView = CallScreen
    import callvideo
    callvideo.upright()
    tgui.Avatars = Avatars
    tgui.Media = Media
    tgui.CanvasView.show = own_show
