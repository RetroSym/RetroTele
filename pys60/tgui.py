# RetroTele screens drawn on a Canvas: chat list with tabs, chat view with
# bubbles, welcome screen. Telegram-like colours, round avatars (initials or
# the tiny photo thumbnail Telegram sends with every chat).
# Python 2.2 compatible: no conditional expressions, no sorted/enumerate.

import os
import time
import appuifw
import e32
import graphics
import key_codes
from lang import tr
import voice

# ---------------------------------------------------------------- touch
# On touch phones (Python for S60 2.0 on the Nokia 808) every screen also takes
# the finger: tap, drag to scroll (it keeps gliding after a flick), long press
# and a sideways swipe. Keypad phones (PyS60 1.4.5) never turn this on.

TOUCH = [0]
_PTR = {getattr(key_codes, "EButton1Down", 257): "down",
        getattr(key_codes, "EDrag", 263): "drag",
        getattr(key_codes, "EButton1Up", 258): "up"}
TAP_SLOP = 12          # px the finger may wander and still tap
LONG_PRESS = 0.55      # s
FRAME = 0.03           # s between drag/fling frames (about 30 per second)


def init_touch(force=None):
    """1 when the phone has a touch screen (call once at start)."""
    if force is not None:
        TOUCH[0] = force
    else:
        try:
            if appuifw.touch_enabled():
                TOUCH[0] = 1
        except:
            TOUCH[0] = 0
    if TOUCH[0]:
        # a finger needs bigger targets than a keypad: taller bars, rows and input line
        CanvasView.HEADER_H = 54
        ChatListView.ROW_H = 66
        ChatListView.TABS_H = 34
        ChatView.INPUT_H = 50
        ChatView.PAD = 9
        ChatView.RADIUS = 13
        ChatView.PIN_H = 30
    return TOUCH[0]


def hit_find(hits, x, y):
    i = len(hits) - 1
    while i >= 0:
        x1, y1, x2, y2, a = hits[i]
        if x1 <= x < x2 and y1 <= y < y2:
            return a
        i = i - 1
    return None


# ---------------------------------------------------------------- look

BLUE = 0x3390EC          # header, selection, badges
BLUE_DARK = 0x2A7BCB
BLUE_SOFT = 0xD6E8FB
WHITE = 0xFFFFFF
TEXT = 0x101418
GREY = 0x707579
GREY_LIGHT = 0xA7ABB0
LINE = 0xE7EAED
BG_CHAT = 0xC9DDEC       # chat background
# Settings > Chat background: (name, top colour, bottom colour); same = solid
CHAT_BACKGROUNDS = [(u"Telegram blue", BG_CHAT, BG_CHAT),
                    (u"Mint", 0xD8F0E0, 0xA8D8B9),
                    (u"Sunset", 0xFBE3C8, 0xE9A8B5),
                    (u"Lavender", 0xE6E0F8, 0xB9AEE6),
                    (u"Light grey", 0xE4E7EA, 0xE4E7EA),
                    (u"Night", 0x2B3A4A, 0x121A24)]


def mix(a, b, t, n):
    """Colour t/n of the way from a to b."""
    out = 0
    for m in (65536, 256, 1):
        x = (a / m) % 256
        y = (b / m) % 256
        out = out + (x + (y - x) * t / n) * m
    return out


def paint_background(g, w, h, preset):
    """Solid colour, or a top-to-bottom gradient in 24 bands (fast enough per frame)."""
    try:
        name, a, b = CHAT_BACKGROUNDS[preset]
    except:
        preset = 0
    if preset == 0:
        a = b = BG_CHAT          # follows the theme
    if a == b:
        g.clear(a)
        return
    n = 24
    i = 0
    while i < n:
        g.rectangle((0, h * i / n, w, h * (i + 1) / n + 1), fill=mix(a, b, i, n - 1))
        i = i + 1
BUBBLE_IN = 0xFFFFFF
BUBBLE_OUT = 0xE3FBC8
TIME_IN = 0x8D969C
TIME_OUT = 0x4FAE4E
SERVICE = 0x6F8BA1
MUTED = 0xC4C9CC
GREEN = 0x4DCD5E
HEADER_SUB = 0xD5E6FA

AVATAR_COLOURS = [0xFF516A, 0xFF885E, 0x665FFF, 0x54CB68, 0x28C9B7, 0x2A9EF1, 0xD669ED]
NAME_COLOURS = [0xE5464B, 0xE08A14, 0x8E59D8, 0x3BA83E, 0x1E9EA8, 0x2E86D6, 0xC2467F]

try:
    _AA = graphics.FONT_ANTIALIAS
    _BOLD = graphics.FONT_BOLD
except:
    _AA = 0
    _BOLD = 0

# Settings > Theme. The names above are the light theme; these are the colours by role, and what
# dark changes. "SHEET" maps the bg letter of txt() to the emoji sheet blended on that colour.
LIGHT = {"DARK": 0, "PAPER": WHITE, "HEAD": BLUE, "SEL": BLUE, "ON_SEL": WHITE, "SEL_SUB": WHITE,
         "FIELD": 0xF1F3F5, "CARD": 0xEDF1F5, "CHIP": 0x8FA9BE, "TICK": TIME_OUT,
         "VBAR_IN": 0xC9DCEB, "VBAR_OUT": 0xBFE3B0, "ON_OUT": WHITE, "SUB_OUT": GREY,
         "FWD_OUT": BLUE, "AUDIO_OUT": BLUE_DARK, "MEDIA_OUT": 0x3A8E3B, "REACT": 0xE8F1FC,
         "REACT_ON": 0xCFE3FA, "REACT_ON_T": BLUE_DARK, "PLAY_BG": 0x17212B, "BIG_SHEET": "40_c",
         "SHEET": {"w": "w", "i": "w", "h": "b", "s": "b", "b": "b", "o": "o", "r": "w", "t": "t"}}
for _k in ("TEXT", "GREY", "GREY_LIGHT", "LINE", "BLUE_DARK", "BLUE_SOFT", "BG_CHAT", "BUBBLE_IN",
           "BUBBLE_OUT", "TIME_IN", "TIME_OUT", "MUTED", "HEADER_SUB", "NAME_COLOURS"):
    LIGHT[_k] = globals()[_k]
DARK_THEME = {
    "DARK": 1, "PAPER": 0x101113, "HEAD": 0x101113, "SEL": 0x23272C, "ON_SEL": 0xF2F3F4,
    "SEL_SUB": 0x9AA1A8, "FIELD": 0x23272C, "CARD": 0x17191C, "CHIP": 0x23272C, "TICK": 0x5DB0FF,
    "VBAR_IN": 0x444B53, "VBAR_OUT": 0x4581BC, "ON_OUT": 0x1F5F9F, "SUB_OUT": 0xB5D6F5,
    "FWD_OUT": 0xD5E9FF, "AUDIO_OUT": WHITE, "MEDIA_OUT": 0xD5E9FF, "REACT": 0x101113,
    "REACT_ON": 0x1F5F9F, "REACT_ON_T": WHITE, "PLAY_BG": 0x101113, "BIG_SHEET": "40_d",
    "SHEET": {"w": "p", "i": "s", "h": "p", "s": "s", "b": "b", "o": "n", "r": "n", "t": "t"},
    "TEXT": 0xF2F3F4, "GREY": 0x9AA1A8, "GREY_LIGHT": 0x7B828A, "LINE": 0x24282D,
    "BLUE_DARK": 0x64B5FF, "BLUE_SOFT": 0x1E2E3F, "BG_CHAT": 0x0B0C0D, "BUBBLE_IN": 0x23272C,
    "BUBBLE_OUT": 0x1F5F9F, "TIME_IN": 0x9AA1A8, "TIME_OUT": 0xB5D6F5, "MUTED": 0x3A4047,
    "HEADER_SUB": 0x9AA1A8,
    "NAME_COLOURS": [0xFF7B80, 0xF0A94A, 0xB99AF2, 0x6CCB6E, 0x45C4CE, 0x64B5FF, 0xE57CAB]}


def set_theme(dark):
    globals().update((dark and DARK_THEME) or LIGHT)


set_theme(0)

FONTS = {
    "title": (None, 18, _BOLD | _AA),
    "name": (None, 15, _BOLD | _AA),
    "text": (None, 15, _AA),
    "text_s": (None, 13, _AA),
    "text_t": (None, 11, _AA),
    "text_9": (None, 9, _AA),
    "text_8": (None, 8, _AA),
    "small": (None, 12, _AA),
    "smallb": (None, 12, _BOLD | _AA),
    "tab": (None, 13, _BOLD | _AA),
    "avatar": (None, 15, _BOLD | _AA),
    "big": (None, 26, _BOLD | _AA),
}
FALLBACK = {"title": "title", "name": "title", "text": "normal", "small": "dense",
            "text_s": "dense", "text_t": "dense",
            "text_9": "dense", "text_8": "dense",
            "smallb": "dense", "tab": "dense", "avatar": "title", "big": "title"}
# Settings > Text size, for message text: (name, font, line height, baseline)
TEXT_SIZES = [(u"Normal", "text", 18, 14), (u"Small", "text_s", 15, 12), (u"Tiny", "text_t", 13, 10),
              (u"", "text_9", 11, 9), (u"", "text_8", 10, 8)]
_font_ok = [None]


def font(name):
    if _font_ok[0] == 0:
        return FALLBACK[name]
    return FONTS[name]


def check_fonts(img):
    """Scalable fonts given as (name, size, flags) need S60 3rd FP1+; fall back."""
    if _font_ok[0] is not None:
        return
    try:
        img.text((0, 10), u"x", fill=0, font=FONTS["text"])
        img.measure_text(u"x", font=FONTS["text"])
        _font_ok[0] = 1
    except:
        _font_ok[0] = 0


def to_u(s):
    if type(s) is type(u""):
        return s
    if s is None:
        return u""
    try:
        return unicode(s, "utf-8")
    except:
        return unicode(s, "latin-1")


# ---------------------------------------------------------------- emoji
# The phone's fonts have no emoji. Known emoji are swapped for a private-use
# character (U+E000 + sheet index) by prep(); width/fit/wrap count each one as
# EMW pixels and txt() draws it from a sprite sheet pre-blended on the
# background ("w" white, "o" outgoing green, "b" blue, "t" toast).

ASSET_DIR = [""]
EMW = 17          # emoji advance in text
_emoji = {"index": None, "sheets": {}}
SENT = 57344      # 0xE000
SENT_END = 57855


def set_asset_dir(d):
    ASSET_DIR[0] = d
    _emoji["index"] = None
    _emoji["sheets"] = {}


def emoji_index():
    idx = _emoji["index"]
    if idx is None:
        idx = {}
        n = 0
        try:
            f = open(ASSET_DIR[0] + "emoji.txt", "rb")
            for line in f.read().split("\n"):
                if line.strip():
                    idx[int(line.strip(), 16)] = n
                    n = n + 1
            f.close()
        except:
            pass
        _emoji["index"] = idx
    return idx


def load_image(path, done, size=None, keepaspect=0):
    """Decodes a picture in the background: done(Image) later, done(None) on
    error. Never graphics.Image.open: it waits on the active scheduler, and
    that wait inside a redraw, a socket callback or another wait kills the
    app on Python for S60 2.0 (Nokia 808)."""
    try:
        img = graphics.Image.new(graphics.Image.inspect(path)["size"])
    except:
        done(None)
        return

    def loaded(err, img=img, done=done, size=size, keepaspect=keepaspect):
        try:
            if err:
                done(None)
            elif size is None or tuple(size) == img.size:
                done(img)
            else:
                # a resize started inside this callback never finishes (seen on the
                # Nokia 808), so it starts right after it
                t = e32.Ao_timer()

                def scale(img=img, size=size, done=done, keepaspect=keepaspect, t=t):
                    def finished(new, img=img, done=done):     # keeps img until then
                        done(new)
                    try:
                        img.resize(size, callback=finished, keepaspect=keepaspect)
                    except:
                        done(None)
                t.after(0, scale)
        except:
            done(None)
    try:
        img.load(path, callback=loaded)
    except:
        done(None)


REDRAW = [None]       # app.redraw_soon, set by CanvasView


def emoji_sheet(name):
    """The sheet, or None while it loads (paint again when it is there)."""
    sh = _emoji["sheets"].get(name, 0)
    if sh == 0:
        _emoji["sheets"][name] = None

        def done(img, name=name, sheets=_emoji["sheets"]):
            sheets[name] = img
            if img is not None and REDRAW[0] is not None:
                REDRAW[0]()
        load_image(ASSET_DIR[0] + "emoji%s.png" % name, done)
        sh = _emoji["sheets"][name]
    return sh


def prep(text):
    """Unicode text with known emoji replaced by sheet characters."""
    t = to_u(text)
    if not t or max(t) < u"\u00a9":
        return t
    idx = emoji_index()
    out = []
    i = 0
    n = len(t)
    joined = 0
    while i < n:
        o = ord(t[i])
        step = 1
        cp = o
        if 55296 <= o <= 56319 and i + 1 < n:
            lo = ord(t[i + 1])
            if 56320 <= lo <= 57343:
                cp = 65536 + (o - 55296) * 1024 + (lo - 56320)
                step = 2
        i = i + step
        if cp == 65039 or (127995 <= cp <= 127999) or (917504 <= cp <= 917631):
            continue          # variation selector, skin tones, tags
        if cp == 8205:
            joined = 1        # zero width joiner: skip the next part
            continue
        if joined and (cp > 65535 or idx.has_key(cp)):
            joined = 0
            continue
        joined = 0
        k = idx.get(cp)
        if k is not None:
            out.append(unichr(SENT + k))
        elif cp > 65535:
            continue          # emoji we have no picture for
        elif SENT <= cp <= SENT_END:
            out.append(u" ")
        else:
            out.append(t[i - step:i])
    return u"".join(out)


def react_label(r):
    """The "<emoji> <count>" text a reaction chip shows (prepped, so the phone's
    font is never asked for an emoji glyph it does not have)."""
    return prep(r["emoji"]) + u" " + to_u("%d" % r["count"])


def has_emoji(t):
    return t and max(t) >= u"\ue000"


# ---------------------------------------------------------------- file cards
# A document (PDF, zip, APK, doc...) gets a card of its own in the bubble:
# coloured badge with the type, the file name and its size.

FILE_KINDS = {
    "pdf": (u"PDF", 0xD93025),
    "zip": (u"ZIP", 0x8A6D00), "rar": (u"RAR", 0x8A6D00), "7z": (u"7Z", 0x8A6D00),
    "gz": (u"GZ", 0x8A6D00), "tar": (u"TAR", 0x8A6D00),
    "apk": (u"APK", 0x2E7D32), "sis": (u"SIS", 0x2E7D32), "sisx": (u"SIS", 0x2E7D32),
    "jar": (u"JAR", 0x2E7D32), "jad": (u"JAD", 0x2E7D32),
    "doc": (u"DOC", 0x2F6FBF), "docx": (u"DOC", 0x2F6FBF),
    "odt": (u"ODT", 0x2F6FBF), "rtf": (u"RTF", 0x2F6FBF),
    "xls": (u"XLS", 0x1E7B4F), "xlsx": (u"XLS", 0x1E7B4F),
    "ods": (u"ODS", 0x1E7B4F), "csv": (u"CSV", 0x1E7B4F),
    "ppt": (u"PPT", 0xC05621), "pptx": (u"PPT", 0xC05621),
    "odp": (u"ODP", 0xC05621),
    "txt": (u"TXT", 0x607D8B), "log": (u"LOG", 0x607D8B),
    "json": (u"JSON", 0x607D8B), "xml": (u"XML", 0x607D8B),
    "mp3": (u"MP3", 0x7B4FB0), "mp4": (u"MP4", 0x7B4FB0),
    "3gp": (u"3GP", 0x7B4FB0), "mkv": (u"MKV", 0x7B4FB0),
    "jpg": (u"JPG", 0x3B7FA8), "png": (u"PNG", 0x3B7FA8),
}


def file_size(n):
    n = int(n or 0)
    if n >= 1048576:
        return u"%.1f MB" % (n / 1048576.0)
    if n >= 1024:
        return u"%d KB" % (n / 1024)
    return u"%d B" % n


def file_badge(f):
    """(text, colour) for the little square on the left of a file card."""
    e = to_u(f.get("ext", u"")).lower()
    k = FILE_KINDS.get(e)
    if k is not None:
        return k
    if e:
        return (e[:3].upper(), 0x607D8B)
    return (u"FILE", 0x607D8B)


def file_meta(f):
    """The second line of a file card: the type and the size."""
    b = file_badge(f)[0]
    return b + u" \xb7 " + file_size(f.get("size", 0))


def _split(t):
    """[(is_emoji, text or index)]"""
    runs = []
    cur = []
    for c in t:
        o = ord(c)
        if SENT <= o <= SENT_END:
            if cur:
                runs.append((0, u"".join(cur)))
                cur = []
            runs.append((1, o - SENT))
        else:
            cur.append(c)
    if cur:
        runs.append((0, u"".join(cur)))
    return runs


def right_key(handler, label=u"Back"):
    """Sets what the right softkey does and what it says. Python for S60 1.4.5 always
    writes Exit there, so the label needs tgbox.pyd."""
    appuifw.app.exit_key_handler = handler
    try:
        import tgbox
        tgbox.right_key(tr(label))
    except:
        pass


def text_line(l, size):
    """(height, baseline) of one line of message text: emoji are 16 px tall at every size."""
    lh, base = TEXT_SIZES[size][2:]
    if lh < 13 and has_emoji(l):
        return 16, 13
    return lh, base


def txt(g, x, y, t, fill, f, bg="w"):
    """Draws prepped text with emoji at baseline y."""
    if not has_emoji(t):
        g.text((x, y), t, fill=fill, font=font(f))
        return
    sheet = emoji_sheet("16_" + SHEET[bg])
    for is_e, v in _split(t):
        if is_e:
            if sheet is not None:
                sx = (v % 20) * 16
                sy = (v / 20) * 16
                try:
                    g.blit(sheet, target=(x, y - 13), source=((sx, sy), (sx + 16, sy + 16)))
                except:
                    pass
            x = x + EMW
        else:
            g.text((x, y), v, fill=fill, font=font(f))
            x = x + _plain_width(g, v, f)


def big_emoji(g, x, y, k):
    sheet = emoji_sheet(BIG_SHEET)
    if sheet is None:
        return 0
    sx = (k % 20) * 40
    sy = (k / 20) * 40
    try:
        g.blit(sheet, target=(x, y), source=((sx, sy), (sx + 40, sy + 40)))
        return 1
    except:
        return 0


_WCACHE = {}
_FCACHE = {}


def _plain_width(g, text, f):
    k = (text, f)
    v = _WCACHE.get(k)
    if v is not None:
        return v
    try:
        v = g.measure_text(text, font=font(f))[1]
    except:
        v = len(text) * 7
    if len(_WCACHE) > 600:
        _WCACHE.clear()
    _WCACHE[k] = v
    return v


def width(g, text, f):
    if has_emoji(text):
        w = 0
        for is_e, v in _split(text):
            if is_e:
                w = w + EMW
            else:
                w = w + _plain_width(g, v, f)
        return w
    return _plain_width(g, text, f)


def _fit_count(g, text, f, maxw):
    """How many characters of text fit in maxw pixels."""
    if not has_emoji(text):
        try:
            return g.measure_text(text, font=font(f), maxwidth=maxw)[2]
        except:
            return maxw / 7
    lo = 0
    hi = len(text)
    while lo < hi:
        mid = (lo + hi + 1) / 2
        if width(g, text[:mid], f) <= maxw:
            lo = mid
        else:
            hi = mid - 1
    return lo


def fit(g, text, f, maxw):
    """text (emoji prepared) shortened with an ellipsis to fit maxw pixels.
    Results are cached: the chat list redraws the same strings on every key."""
    k = (text, f, maxw)
    v = _FCACHE.get(k)
    if v is not None:
        return v
    v = _fit(g, text, f, maxw)
    if len(_FCACHE) > 400:
        _FCACHE.clear()
    _FCACHE[k] = v
    return v


def _fit(g, text, f, maxw):
    text = to_u(text)
    if len(text) > 160:
        text = text[:160]       # only the start can be shown on one line
    text = prep(text).replace(u"\n", u" ")
    if maxw <= 0:
        return u""
    n = _fit_count(g, text, f, maxw)
    if n >= len(text):
        return text
    if n < 2:
        return u""
    n = _fit_count(g, text, f, maxw - _plain_width(g, u"\u2026", f))
    return text[:n].rstrip() + u"\u2026"


def wrap(g, text, f, maxw, max_lines=200):
    """Word-wraps text (emoji prepared) into lines of at most maxw pixels."""
    out = []
    for para in prep(text).split(u"\n"):
        while 1:
            if len(out) >= max_lines:
                return out
            if not para:
                out.append(u"")
                break
            n = _fit_count(g, para, f, maxw)
            if n >= len(para):
                out.append(para)
                break
            if n < 1:
                n = 1
            cut = para.rfind(u" ", 0, n + 1)
            if cut <= 0:
                cut = n
                out.append(para[:cut])
                para = para[cut:]
            else:
                out.append(para[:cut])
                para = para[cut + 1:]
    return out


def rrect(g, x1, y1, x2, y2, r, fill):
    """Filled rounded rectangle."""
    if r * 2 > y2 - y1:
        r = (y2 - y1) / 2
    if r * 2 > x2 - x1:
        r = (x2 - x1) / 2
    if r < 1:
        g.rectangle((x1, y1, x2, y2), fill=fill)
        return
    d = r * 2
    g.rectangle((x1 + r, y1, x2 - r, y2), fill=fill)
    g.rectangle((x1, y1 + r, x2, y2 - r), fill=fill)
    g.ellipse((x1, y1, x1 + d, y1 + d), fill=fill)
    g.ellipse((x2 - d, y1, x2, y1 + d), fill=fill)
    g.ellipse((x1, y2 - d, x1 + d, y2), fill=fill)
    g.ellipse((x2 - d, y2 - d, x2, y2), fill=fill)


def tick(g, x, y, colour, double):
    """Sent (one tick) or read (two ticks) mark, 12x8 px from (x, y)."""
    g.line((x, y + 4, x + 3, y + 7), outline=colour, width=2)
    g.line((x + 3, y + 7, x + 8, y + 1), outline=colour, width=2)
    if double:
        g.line((x + 5, y + 6, x + 6, y + 7), outline=colour, width=2)
        g.line((x + 6, y + 7, x + 11, y + 1), outline=colour, width=2)


def back_arrow(g, x, cy, colour):
    """A thick "<" for the header (touch phones)."""
    for d in (0, 1, 2):
        g.line((x + d, cy, x + 9 + d, cy - 9), outline=colour)
        g.line((x + d, cy, x + 9 + d, cy + 9), outline=colour)


def magnifier(g, cx, cy, colour):
    """Search icon for the header (touch phones)."""
    g.ellipse((cx - 9, cy - 9, cx + 4, cy + 4), outline=colour, width=2)
    for d in (0, 1, 2):
        g.line((cx + 2 + d, cy + 3, cx + 8 + d, cy + 9), outline=colour)


def plus(g, cx, cy, colour):
    """A round "+" (attach a file) for the message bar."""
    g.ellipse((cx - 11, cy - 11, cx + 12, cy + 12), outline=colour, width=2)
    g.rectangle((cx - 5, cy, cx + 6, cy + 1), fill=colour)
    g.rectangle((cx, cy - 5, cx + 1, cy + 6), fill=colour)


def plane(g, cx, cy, s, colour):
    """A paper plane of size s centred at (cx, cy)."""
    g.polygon([(cx - s / 2, cy - s / 10), (cx + s / 2, cy - s / 2), (cx + s / 5, cy + s / 2),
               (cx, cy + s / 8)], fill=colour)
    g.polygon([(cx, cy + s / 8), (cx - s / 12, cy + s / 3), (cx + s / 10, cy + s / 5)],
              fill=colour)


def bookmark(g, cx, cy, s, colour):
    w = s * 2 / 5
    g.polygon([(cx - w / 2, cy - s / 2), (cx + w / 2, cy - s / 2), (cx + w / 2, cy + s / 2),
               (cx, cy + s / 4), (cx - w / 2, cy + s / 2)], fill=colour)


def initials(name):
    words = []
    for w in to_u(name).split(u" "):
        if w and (w[0].isalnum()):
            words.append(w)
    if not words:
        n = to_u(name).strip()
        if n:
            return n[0].upper()
        return u"?"
    s = words[0][0]
    if len(words) > 1:
        s = s + words[1][0]
    return s.upper()


def colour_for(key, palette):
    try:
        n = long(key[1:])
    except:
        n = 0
    return palette[int(n % len(palette))]


def short_time(ts, now, tz):
    """12:34 today, Mon this week, 21.11.24 older."""
    import time
    if not ts:
        return u""
    t = time.gmtime(ts + tz)
    n = time.gmtime(now + tz)
    if t[:3] == n[:3]:
        return unicode(time.strftime("%H:%M", t))
    if now - ts < 6 * 86400:
        return unicode(time.strftime("%a", t))
    # not strftime: the N79 gives "12" for %y whatever the year
    return u"%02d.%02d.%02d" % (t[2], t[1], t[0] % 100)


def day_label(ts, now, tz):
    import time
    t = time.gmtime(ts + tz)
    n = time.gmtime(now + tz)
    if t[:3] == n[:3]:
        return tr(u"Today")
    y = time.gmtime(now - 86400 + tz)
    if t[:3] == y[:3]:
        return tr(u"Yesterday")
    if t[0] == n[0]:
        return unicode(time.strftime("%d %B", t)).lstrip(u"0")
    return unicode(time.strftime("%d %B %Y", t)).lstrip(u"0")


# ---------------------------------------------------------------- avatars

class Avatars:
    """Round avatars: initials on a colour, replaced by the photo thumbnail
    once decoded. Thumbnails are decoded one per timer tick (keys stay
    responsive) and kept for at most LIMIT chats."""
    LIMIT = 60

    def __init__(self, app, tmp_path):
        self.app = app
        self.tmp = tmp_path
        self.images = {}       # (key, size) -> Image or None (no photo)
        self.order = []
        self.queue = []
        self.masks = {}
        self.busy = 0

    def mask(self, s):
        m = self.masks.get(s)
        if m is None:
            m = graphics.Image.new((s, s), "1")
            m.clear(0)
            m.ellipse((0, 0, s, s), fill=0xFFFFFF)
            self.masks[s] = m
        return m

    def draw(self, g, key, name, photo, x, y, s, special=None):
        img = self.images.get((key, s), 0)
        if img:
            try:
                g.blit(img, target=(x, y), mask=self.mask(s))
                return
            except:
                pass
        g.ellipse((x, y, x + s, y + s), fill=colour_for(key, AVATAR_COLOURS))
        if special == "saved":
            bookmark(g, x + s / 2, y + s / 2, s / 2, WHITE)
            return
        t = initials(name)
        f = "avatar"
        w = width(g, t, f)
        g.text((x + (s - w) / 2, y + s / 2 + 5), t, fill=WHITE, font=font(f))
        if img == 0 and photo:
            self.images[(key, s)] = None
            self.queue.append((key, s, photo))
            if not self.busy:
                self.busy = 1
                self.app.net.later(0.05, self.work)

    def work(self):
        if not self.queue:
            self.busy = 0
            return
        key, s, photo = self.queue.pop(0)
        try:
            import tgclient
            jpg = tgclient.stripped_to_jpeg(photo)
            if jpg:
                f = open(self.tmp, "wb")
                f.write(jpg)
                f.close()
                load_image(self.tmp, lambda img, self=self, key=key, s=s: self.loaded(key, s, img),
                           (s, s))
                return
        except:
            pass
        self.app.net.later(0.05, self.work)

    def loaded(self, key, s, img):
        if img is not None:
            self.images[(key, s)] = img
            self.order.append((key, s))
            if len(self.order) > self.LIMIT:
                old = self.order.pop(0)
                self.images[old] = None
            self.app.avatar_ready()
        self.app.net.later(0.05, self.work)     # the next one (avatar.jpg is free again)


# ---------------------------------------------------------------- safe drawing

def _ints(c):
    out = []
    for v in c:
        if type(v) is type(()) or type(v) is type([]):
            out.append(tuple(_ints(v)))
        else:
            out.append(int(v))
    return out


class SafeDraw:
    """Wraps an Image: PyS60 only accepts plain ints as coordinates, while
    the phone hands out longs (durations, file sizes, big ids)."""
    def __init__(self, img):
        self.img = img
        self.size = img.size

    def clear(self, *a, **k):
        return self.img.clear(*a, **k)

    def text(self, xy, t, **k):
        return self.img.text(tuple(_ints(xy)), t, **k)

    def measure_text(self, *a, **k):
        return self.img.measure_text(*a, **k)

    def rectangle(self, c, **k):
        return self.img.rectangle(tuple(_ints(c)), **k)

    def ellipse(self, c, **k):
        return self.img.ellipse(tuple(_ints(c)), **k)

    def line(self, c, **k):
        return self.img.line(tuple(_ints(c)), **k)

    def polygon(self, c, **k):
        return self.img.polygon(_ints(c), **k)

    def blit(self, img, **k):
        if k.has_key("target"):
            k["target"] = tuple(_ints(k["target"]))
        if k.has_key("source"):
            k["source"] = tuple(_ints(k["source"]))
        return self.img.blit(img, **k)


# ---------------------------------------------------------------- base view

class CanvasView:
    HEADER_H = 46
    BACK = 1               # touch: draw a back arrow in the header

    def __init__(self, app):
        self.app = app
        REDRAW[0] = getattr(app, "redraw_soon", None)
        self.canvas = None
        self.buf = None
        self.hits = []         # (x1, y1, x2, y2, action), filled by paint()
        self.press = None      # action under the finger (pressed look)
        self.tp = None         # the touch in progress
        self.fling = None      # [speed px/s, last time] while gliding
        self.ftimer = None
        self.ltimer = None
        self.dtimer = None
        self.last_draw = 0.0

    def show(self):
        if TOUCH[0]:
            self.canvas = appuifw.Canvas(redraw_callback=self.on_redraw,
                                         event_callback=self.on_event)
        else:
            self.canvas = appuifw.Canvas(redraw_callback=self.on_redraw)
        appuifw.app.body = self.canvas
        c = self.canvas
        c.bind(key_codes.EKeyUpArrow, lambda self=self: self.key("up"))
        c.bind(key_codes.EKeyDownArrow, lambda self=self: self.key("down"))
        c.bind(key_codes.EKeyLeftArrow, lambda self=self: self.key("left"))
        c.bind(key_codes.EKeyRightArrow, lambda self=self: self.key("right"))
        c.bind(key_codes.EKeySelect, lambda self=self: self.key("select"))
        for ch in "0123456789*#":
            try:
                c.bind(ord(ch), lambda self=self, ch=ch: self.key(ch))
            except:
                pass
        self.draw()

    def size(self):
        try:
            return self.canvas.size
        except:
            return (240, 292)

    def on_redraw(self, rect):
        # Never paint here: paint() may open images (emoji sheets, avatars) and
        # Image.open waits on the active scheduler; a wait inside the redraw
        # callback kills the app on Python for S60 2.0 (Nokia 808).
        if self.buf is not None:
            try:
                self.canvas.blit(self.buf)
            except:
                pass
        if (self.buf is None or self.buf.size != self.size()) and self.dtimer is None:
            self.later("dtimer", 0, self.draw)

    def draw(self):
        if self.canvas is None:
            return
        import time
        t0 = time.clock()
        w, h = self.size()
        if self.buf is None or self.buf.size != (w, h):
            self.buf = graphics.Image.new((w, h))
        g = SafeDraw(self.buf)
        check_fonts(self.buf)
        self.hits = []
        try:
            self.paint(g, w, h)
        except:
            import sys
            msg = str(sys.exc_info()[1])
            try:
                g.rectangle((0, h - 40, w, h), fill=0x7A1F1F)
                g.text((6, h - 24), tr(u"Display error, press Back"), fill=WHITE,
                       font=font("small"))
                g.text((6, h - 8), to_u(msg)[:40], fill=WHITE, font=font("small"))
            except:
                pass
            self.app.log("paint %s: %s" % (self.__class__.__name__, msg))
            try:
                import traceback
                self.app.log("".join(traceback.format_exception(
                    sys.exc_info()[0], sys.exc_info()[1], sys.exc_info()[2])))
            except:
                pass
        try:
            self.canvas.blit(self.buf)
        except:
            pass
        dt = time.clock() - t0
        self.last_draw = time.time()
        if dt > 0.4:
            self.app.log("slow paint %s %.2fs" % (self.__class__.__name__, dt))

    def render(self):
        """draw() when nothing but the position under the finger changed."""
        self.draw()

    def key(self, k):
        pass

    # ------------------------------------------------ touch input

    def hit(self, x1, y1, x2, y2, action):
        """Makes a box tappable: action is a key name for key(), a callable,
        or anything else for act()."""
        if TOUCH[0]:
            self.hits.append((x1, y1, x2, y2, action))

    def pressed(self, action):
        return TOUCH[0] and self.press is not None and self.press == action

    def on_event(self, ev):
        try:
            kind = _PTR.get(ev["type"])
            if kind is None:
                return
            x, y = ev["pos"]
        except:
            return
        self.app.safe(self.pointer, kind, int(x), int(y))

    def stop_timer(self, name):
        t = getattr(self, name)
        if t is not None:
            try:
                t.cancel()
            except:
                pass
        setattr(self, name, None)

    def later(self, name, secs, func):
        self.stop_timer(name)
        t = e32.Ao_timer()
        setattr(self, name, t)

        def fire(self=self, name=name, func=func):
            setattr(self, name, None)
            self.app.safe(func)
        t.after(secs, fire)

    def frame(self):
        """Draws now, or soon when the last frame was a moment ago (drags send
        events faster than a full screen can be painted)."""
        if time.time() - self.last_draw >= FRAME:
            self.stop_timer("dtimer")
            self.render()
        elif self.dtimer is None:
            self.later("dtimer", FRAME, self.render)

    def pointer(self, kind, x, y):
        now = time.time()
        if kind == "down":
            stopped = self.fling is not None and abs(self.fling[0]) > 150
            self.fling = None
            self.stop_timer("ftimer")
            self.tp = {"x0": x, "y0": y, "x": x, "y": y, "t0": now, "mode": None,
                       "trail": [(now, x, y)], "long": 0, "stopped": stopped}
            if stopped:
                self.press = None
            else:
                self.press = hit_find(self.hits, x, y)
                self.later("ltimer", LONG_PRESS, self.long_fire)
            self.render()
            return
        tp = self.tp
        if tp is None:
            return
        if kind == "drag":
            dx = x - tp["x"]
            dy = y - tp["y"]
            tp["x"] = x
            tp["y"] = y
            tp["trail"].append((now, x, y))
            if len(tp["trail"]) > 8:
                del tp["trail"][0]
            if tp["mode"] is None:
                ax = abs(x - tp["x0"])
                ay = abs(y - tp["y0"])
                if ax < TAP_SLOP and ay < TAP_SLOP:
                    return
                self.stop_timer("ltimer")
                self.press = None
                if ax > ay:
                    tp["mode"] = "h"
                    dx = x - tp["x0"]
                else:
                    tp["mode"] = "v"
                    dy = y - tp["y0"]
            if tp["mode"] == "v":
                self.scroll_by(-dy)
            else:
                self.hscroll_by(tp["x0"], tp["y0"], -dx)
            self.frame()
            return
        # up
        self.stop_timer("ltimer")
        self.tp = None
        a = self.press
        self.press = None
        if tp["long"]:
            return
        if tp["mode"] is None:
            self.render()
            if not tp["stopped"] and a is not None:
                # leave the touch event before opening menus or new screens
                self.app.net.later(0, lambda self=self, a=a: self.act(a))
            return
        old = []
        for e in tp["trail"]:
            if now - e[0] <= 0.12:
                old.append(e)
        if tp["mode"] == "h":
            if not self.hfling(tp, x, y, old, now):
                tw = x - tp["x0"]
                if abs(tw) > 60 and abs(tw) > 2 * abs(y - tp["y0"]):
                    self.swipe(tw < 0, tp["x0"], tp["y0"])
            self.render()
            return
        if old and now - old[0][0] >= 0.01:
            v = (old[0][2] - y) / (now - old[0][0])
            if abs(v) > 300:
                self.fling = [v, now]
                self.later("ftimer", FRAME, self.glide)
        self.render()

    def long_fire(self):
        tp = self.tp
        if tp is None or tp["mode"] is not None:
            return
        tp["long"] = 1
        a = self.press
        self.press = None
        self.render()
        self.long_press(tp["x0"], tp["y0"], a)

    def glide(self):
        f = self.fling
        if f is None or self.tp is not None:
            self.fling = None
            return
        now = time.time()
        dt = min(0.1, max(0.0, now - f[1]))
        f[1] = now
        moved = self.scroll_by(f[0] * dt)
        f[0] = f[0] * (0.04 ** dt)        # friction: 4% of the speed left after 1 s
        self.render()
        if not moved or abs(f[0]) < 40:
            self.fling = None
            return
        self.later("ftimer", FRAME, self.glide)

    def act(self, a):
        """A tap on something painted with hit()."""
        if a is None:
            return
        if type(a) is type(""):
            self.key(a)
        elif callable(a):
            a()
        else:
            self.touch_act(a)

    # views override these
    def touch_act(self, a):
        pass

    def long_press(self, x, y, a):
        if a is not None:
            self.act(a)

    def scroll_by(self, d):
        """d px towards the end (positive: the finger moved up). 1 if it moved."""
        return 0

    def hscroll_by(self, x0, y0, d):
        return 0

    def hfling(self, tp, x, y, old, now):
        return 0

    def swipe(self, to_left, x0, y0):
        pass

    def go_back(self):
        f = getattr(appuifw.app, "exit_key_handler", None)
        if f is not None:
            f()

    def paint(self, g, w, h):
        pass

    def header(self, g, w, title, sub, key=None, special=None, online=0):
        H = self.HEADER_H
        g.rectangle((0, 0, w, H), fill=HEAD)
        x = 10
        ax = 0                     # left edge of the avatar
        if TOUCH[0] and self.BACK:
            if self.pressed(self.go_back):
                g.rectangle((0, 0, 40, H), fill=BLUE_DARK)
            back_arrow(g, 14, H / 2, WHITE)
            self.hit(0, 0, 44, H, self.go_back)
            ax = 34
            x = 44
        if key is not None:
            AV = 32
            if TOUCH[0]:
                AV = 38
            ay = (H - AV) / 2
            self.app.avatars.draw(g, key, title, self.app.client.peer(key).get("photo"),
                                  ax + 8, ay, AV, special)
            if online:
                g.ellipse((ax + AV - 1, ay + AV - 10, ax + AV + 9, ay + AV), fill=HEAD)
                g.ellipse((ax + AV + 1, ay + AV - 8, ax + AV + 7, ay + AV - 2), fill=GREEN)
            x = ax + AV + 16
        busy = self.app.busy
        subc = HEADER_SUB
        if online:
            subc = 0xB9F2B9        # "online" in light green
        if busy:
            sub = busy
            subc = HEADER_SUB
        if sub:
            txt(g, x, H / 2 - 2, fit(g, title, "name", w - x - 8), WHITE, "name", "h")
            txt(g, x, H / 2 + 15, fit(g, sub, "small", w - x - 8), HEADER_SUB, "small", "h")
        else:
            txt(g, x, H / 2 + 7, fit(g, title, "title", w - x - 8), WHITE, "title", "h")

    def toast(self, g, w, h):
        t = self.app.toast_text
        if not t:
            return
        y = self.HEADER_H + 4
        rrect(g, 6, y, w - 6, y + 40, 8, 0x25303A)
        txt(g, 14, y + 17, fit(g, t[0], "smallb", w - 28), 0x8CC8FF, "smallb", "t")
        txt(g, 14, y + 34, fit(g, t[1], "small", w - 28), WHITE, "small", "t")

    def scrollbar(self, g, w, y1, y2, first, shown, total, colour=0xB9C3CC):
        if total <= shown or total <= 0:
            return
        span = y2 - y1
        th = max(span * shown / total, 12)
        ty = y1 + (span - th) * first / max(total - shown, 1)
        rrect(g, w - 4, ty, w - 1, ty + th, 1, colour)


# ---------------------------------------------------------------- chat list

class ChatListView(CanvasView):
    ROW_H = 54
    TABS_H = 30

    def __init__(self, app):
        CanvasView.__init__(self, app)
        self.tab = 0
        self.cur = 0
        self.top = 0
        self.tab_scroll = 0
        self.tab_follow = 1       # scroll the tab bar to the current tab
        self.tabs_w = 0
        self.archived = 0         # 1 while the archived chats are listed
        self.px = 0.0             # touch: pixel scroll of the rows
        self.max_px = 0

    def rows(self):
        if self.archived:
            return self.app.archived_rows()
        return self.app.tab_rows(self.tab)

    def show_archived(self):
        self.archived = 1
        self.cur = 0
        self.top = 0
        self.px = 0.0
        self.app.archived_opened()
        self.draw()

    def close_archived(self):
        self.archived = 0
        self.cur = 0
        self.top = 0
        self.px = 0.0
        self.app.archived_closed()
        self.draw()

    def key(self, k):
        if k == "search":           # the magnifier in the touch header
            self.app.search()
            return
        rows = self.rows()
        n = len(rows)
        if k == "up":
            if self.cur > 0:
                self.cur = self.cur - 1
            elif n:
                self.cur = n - 1
        elif k == "down":
            if self.cur < n - 1:
                self.cur = self.cur + 1
            else:
                self.cur = 0
            if self.cur >= n - 3:
                self.app.near_end(self.tab)
        elif k == "left" or k == "right":
            if self.archived:
                if k == "left":
                    self.close_archived()
                    return
            else:
                tabs = self.app.tabs()
                if k == "left":
                    self.tab = (self.tab - 1) % len(tabs)
                else:
                    self.tab = (self.tab + 1) % len(tabs)
                self.cur = 0
                self.top = 0
                self.px = 0.0
                self.tab_follow = 1
                self.app.tab_changed(self.tab)
        elif k == "select":
            if 0 <= self.cur < n:
                self.app.open_row(rows[self.cur])
            return
        elif k in ("2",):
            return self.key("up")
        elif k in ("8",):
            return self.key("down")
        elif k == "4":
            if self.archived:
                self.close_archived()
                return
            return self.key("left")
        elif k == "6":
            return self.key("right")
        elif k == "5":
            return self.key("select")
        self.draw()

    def current(self):
        rows = self.rows()
        if 0 <= self.cur < len(rows):
            return rows[self.cur]
        return None

    def paint(self, g, w, h):
        app = self.app
        g.clear(PAPER)
        if DARK:
            self.paint_dark(g, w, h)
            return
        sub = None
        if not app.is_online:
            sub = tr(u"Waiting for network...")
        # the tab names come from your folders and can carry emoji: swap them for
        # the phone's own pictures, otherwise S60 draws boxes ("[][]")
        tabs = app.tabs()
        self.BACK = self.archived
        if TOUCH[0]:
            y0 = self.HEADER_H
            if not self.archived:
                y0 = y0 + self.TABS_H
            self.paint_touch_rows(g, w, h, y0, self.rows())
        if self.archived:
            rows = self.rows()
            self.header(g, w, tr(u"Archived"), u"%d chats" % len(rows))
            y0 = self.HEADER_H
            if TOUCH[0]:
                self.toast(g, w, h)
                return
        else:
            self.header(g, w, u"RetroTele", sub)
            if TOUCH[0]:
                H = self.HEADER_H
                if self.pressed("search"):
                    g.rectangle((w - 48, 0, w, H), fill=BLUE_DARK)
                magnifier(g, w - 24, H / 2, WHITE)
                self.hit(w - 48, 0, w, H, "search")
            # tabs
            ty = self.HEADER_H
            g.rectangle((0, ty, w, ty + self.TABS_H), fill=BLUE)
            xs = []
            x = 0
            try:
                badges = app.tab_badges()
            except:
                badges = []
            i = 0
            for t in tabs:
                label = prep(to_u(t[0]))
                n = 0
                if i < len(badges):
                    n = badges[i]
                if n:
                    label = label + u" (%d)" % n
                label = fit(g, label, "tab", w - 20)     # one long folder name never fills the bar
                tw = width(g, label, "tab") + 20
                xs.append((x, tw, label, t))
                x = x + tw
                i = i + 1
            if self.tab >= len(xs):
                self.tab = 0
            sx, sw, sl, st = xs[self.tab]
            self.tabs_w = x
            if TOUCH[0] and x < w and xs:
                # few tabs: share the width out so each is easy to hit
                extra = (w - x) / len(xs)
                nxs = []
                xx = 0
                for x1, tw, label, t in xs:
                    nxs.append((xx, tw + extra, label, t))
                    xx = xx + tw + extra
                xs = nxs
                sx, sw, sl, st = xs[self.tab]
                self.tabs_w = w
            if not TOUCH[0] or self.tab_follow:
                if sx - self.tab_scroll < 0:
                    self.tab_scroll = sx
                if sx + sw - self.tab_scroll > w:
                    self.tab_scroll = sx + sw - w
                self.tab_follow = 0
            self.tab_scroll = max(0, min(self.tab_scroll, max(self.tabs_w - w, 0)))
            i = 0
            for x, tw, label, t in xs:
                xx = x - self.tab_scroll
                if xx + tw >= 0 and xx <= w:
                    colour = HEADER_SUB
                    if self.pressed(("tab", i)):
                        g.rectangle((xx, ty, xx + tw, ty + self.TABS_H), fill=BLUE_DARK)
                    if i == self.tab:
                        colour = WHITE
                        g.rectangle((xx + 6, ty + self.TABS_H - 3,
                                     xx + tw - 6, ty + self.TABS_H), fill=WHITE)
                    if TOUCH[0]:
                        lx = xx + (tw - width(g, label, "tab")) / 2
                    else:
                        lx = xx + 10
                    txt(g, lx, ty + 19, label, colour, "tab", "b")
                    self.hit(max(xx, 0), ty, min(xx + tw, w), ty + self.TABS_H, ("tab", i))
                i = i + 1
            y0 = ty + self.TABS_H
            rows = self.rows()
        if TOUCH[0]:
            # round "new chat" button over the list, bottom right (looks up a @username)
            cx = w - 38
            cy = h - 38
            c = BLUE
            if self.pressed(self.app.new_chat):
                c = BLUE_DARK
            g.ellipse((cx - 27, cy - 25, cx + 29, cy + 31), fill=0xC4CBD2)
            g.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=c)
            g.rectangle((cx - 11, cy - 1, cx + 12, cy + 1), fill=WHITE)
            g.rectangle((cx - 1, cy - 11, cx + 1, cy + 12), fill=WHITE)
            self.hit(cx - 32, cy - 32, cx + 32, cy + 32, self.app.new_chat)
            self.toast(g, w, h)
            return
        visible = max((h - y0) / self.ROW_H, 1)
        if self.cur >= len(rows):
            self.cur = max(len(rows) - 1, 0)
        if self.cur < self.top:
            self.top = self.cur
        if self.cur >= self.top + visible:
            self.top = self.cur - visible + 1
        if not rows:
            if self.archived:
                msg = tr(u"No archived chats")
            else:
                msg = app.empty_text(self.tab)
            g.text(((w - width(g, msg, "text")) / 2, y0 + 60), msg, fill=GREY,
                   font=font("text"))
        y = y0
        i = self.top
        while i < len(rows) and y < h:
            self.paint_row(g, w, y, rows[i], i == self.cur)
            y = y + self.ROW_H
            i = i + 1
        self.scrollbar(g, w, y0, h, self.top, visible, len(rows))
        self.toast(g, w, h)

    def paint_touch_rows(self, g, w, h, y0, rows):
        """Rows at a pixel offset: the finger moves them, they glide on. The
        header and tabs above stay put (painted again on top)."""
        RH = self.ROW_H
        view = h - y0
        total = len(rows) * RH
        self.max_px = max(total - view, 0)
        self.px = max(0.0, min(self.px, float(self.max_px)))
        if self.max_px and self.px > self.max_px - 3 * RH and not self.archived:
            self.app.near_end(self.tab)
        top = int(self.px)
        i = top / RH
        y = y0 - top % RH
        # painted before the header and tabs, which then cover the row cut at the top
        while i < len(rows) and y < h:
            r = rows[i]
            if self.pressed(("row", i)):
                g.rectangle((0, y, w, y + RH), fill=0xE9EEF3)
            self.paint_row(g, w, y, r, 0)
            self.hit(0, max(y, y0), w, min(y + RH, h), ("row", i))
            y = y + RH
            i = i + 1
        if not rows:
            if self.archived:
                msg = tr(u"No archived chats")
            else:
                msg = self.app.empty_text(self.tab)
            g.text(((w - width(g, msg, "text")) / 2, y0 + 60), msg, fill=GREY,
                   font=font("text"))
        self.scrollbar(g, w, y0, h, top, view, total)

    def scroll_by(self, d):
        old = self.px
        self.px = max(0.0, min(self.px + d, float(self.max_px)))
        return self.px != old

    def hscroll_by(self, x0, y0, d):
        if self.archived or not (self.HEADER_H <= y0 < self.HEADER_H + self.TABS_H):
            return 0
        old = self.tab_scroll
        self.tab_scroll = max(0, min(self.tab_scroll + int(d),
                                     max(self.tabs_w - self.size()[0], 0)))
        return self.tab_scroll != old

    def swipe(self, to_left, x0, y0):
        if y0 < self.HEADER_H + self.TABS_H:
            return
        if self.archived:
            if not to_left:
                self.close_archived()
            return
        if to_left:
            self.key("right")
        else:
            self.key("left")

    def touch_act(self, a):
        if a[0] == "row":
            rows = self.rows()
            if a[1] < len(rows):
                self.cur = a[1]
                self.app.open_row(rows[a[1]])
        elif a[0] == "tab":
            if a[1] != self.tab:
                self.tab = a[1]
                self.cur = 0
                self.top = 0
                self.px = 0.0
                self.tab_follow = 1
                self.app.tab_changed(self.tab)
                self.draw()

    def long_press(self, x, y, a):
        """Long press on a chat: select it and show the Options menu for it."""
        if a is None or type(a) is not type(()) or a[0] != "row":
            return
        rows = self.rows()
        if a[1] >= len(rows) or rows[a[1]].get("archived_row"):
            return
        self.cur = a[1]
        self.app.update_list_menu()
        self.app.net.later(0, self.app.list_row_menu)

    DARK_HEAD = 34
    DARK_TABS = 28
    DARK_ROW = 45

    def paint_dark(self, g, w, h):
        """The dark look: pill tabs, a rounded card on the selected row, no divider lines."""
        app = self.app
        rows = self.rows()
        if self.archived:
            title = tr(u"Archived")
            sub = u"%d chats" % len(rows)
        else:
            title = u"RetroTele"
            sub = u""
            if not app.is_online:
                sub = tr(u"Waiting for network...")
        sub = app.busy or sub
        g.text((12, 24), title, fill=TEXT, font=font("title"))
        if sub:
            tw = width(g, title, "title")
            sub = fit(g, sub, "small", w - tw - 32)
            g.text((w - 10 - width(g, sub, "small"), 23), sub, fill=GREY, font=font("small"))
        y0 = self.DARK_HEAD
        if not self.archived:
            self.paint_pills(g, w, y0)
            y0 = y0 + self.DARK_TABS
        visible = max((h - y0) / self.DARK_ROW, 1)
        if self.cur >= len(rows):
            self.cur = max(len(rows) - 1, 0)
        if self.cur < self.top:
            self.top = self.cur
        if self.cur >= self.top + visible:
            self.top = self.cur - visible + 1
        if not rows:
            msg = tr(u"No archived chats")
            if not self.archived:
                msg = app.empty_text(self.tab)
            g.text(((w - width(g, msg, "text")) / 2, y0 + 60), msg, fill=GREY, font=font("text"))
        y = y0
        i = self.top
        while i < len(rows) and y < h:
            self.paint_dark_row(g, w, y, rows[i], i == self.cur)
            y = y + self.DARK_ROW
            i = i + 1
        self.scrollbar(g, w, y0, h, self.top, visible, len(rows), MUTED)
        self.toast(g, w, h)

    def paint_pills(self, g, w, y):
        tabs = self.app.tabs()
        try:
            badges = self.app.tab_badges()
        except:
            badges = []
        if self.tab >= len(tabs):
            self.tab = 0
        pills = []
        x = 8
        for i in range(len(tabs)):
            label = prep(to_u(tabs[i][0]))
            if i < len(badges) and badges[i]:
                label = label + u" %d" % badges[i]
            label = fit(g, label, "smallb", w - 40)
            pw = width(g, label, "smallb") + 20
            pills.append((x, pw, label))
            x = x + pw + 5
        sx, sw = pills[self.tab][:2]
        if sx - 8 < self.tab_scroll:
            self.tab_scroll = sx - 8
        if sx + sw + 8 - self.tab_scroll > w:
            self.tab_scroll = sx + sw + 8 - w
        for i in range(len(pills)):
            x, pw, label = pills[i]
            x = x - self.tab_scroll
            if x + pw < 0 or x > w:
                continue
            if i == self.tab:
                rrect(g, x, y, x + pw, y + 22, 11, BLUE)
                txt(g, x + 10, y + 15, label, WHITE, "smallb", "b")
            else:
                rrect(g, x, y, x + pw, y + 22, 11, FIELD)
                txt(g, x + 10, y + 15, label, GREY, "smallb", "s")

    def paint_dark_row(self, g, w, y, r, sel):
        app = self.app
        cl = app.client
        bg = "w"
        paper = PAPER
        if sel:
            bg = "s"
            paper = SEL
            rrect(g, 5, y, w - 6, y + self.DARK_ROW - 1, 9, SEL)
        right = w - 13
        x = 56
        if r.get("archived_row"):
            rrect(g, 11, y + 4, 47, y + 40, 18, MUTED)
            g.rectangle((22, y + 18, 36, y + 29), outline=WHITE)
            g.line((20, y + 15, 38, y + 15), outline=WHITE)
            g.line((27, y + 22, 31, y + 22), outline=WHITE)
            name = tr(u"Archived")
            nr = right
            nx = x
        else:
            key = r["key"]
            p = cl.peer(key)
            name = cl.peer_name(key)
            special = None
            if p["kind"] == "self":
                special = "saved"
            app.avatars.draw(g, key, name, p.get("photo"), 11, y + 4, 36, special)
            if r.get("online"):
                g.ellipse((37, y + 30, 49, y + 42), fill=paper)
                g.ellipse((39, y + 32, 47, y + 40), fill=GREEN)
            rt = r.get("time", u"")
            tw = width(g, rt, "small")
            g.text((right - tw, y + 17), rt, fill=GREY, font=font("small"))
            nr = right - tw - 6
            if r.get("out") and r.get("read_out") is not None and not r.get("contact_row"):
                tick(g, nr - 12, y + 8, TICK, r["top"] <= r.get("read_out", 0))
                nr = nr - 18
            nx = x
            if p["kind"] in ("group", "supergroup", "channel") and not r.get("contact_row"):
                self.kind_mark(g, nx, y - 4, p["kind"], GREY)
                nx = nx + 13
        txt(g, nx, y + 18, fit(g, name, "name", nr - nx), TEXT, "name", bg)
        badge = u""
        if r.get("unread"):
            badge = unicode(str(r["unread"]))
        elif r.get("mark"):
            badge = u" "
        maxw = right - x
        if badge:
            bw = max(width(g, badge, "smallb") + 12, 20)
            bc = BLUE
            if r.get("muted"):
                bc = MUTED
            rrect(g, right - bw, y + 23, right, y + 40, 8, bc)
            g.text((right - bw + (bw - width(g, badge, "smallb")) / 2, y + 36), badge, fill=WHITE,
                   font=font("smallb"))
            maxw = maxw - bw - 6
        s = prep(r.get("sender", u""))
        if s:
            s = s + u": "
            sw = width(g, s, "text_s")
            if sw < maxw / 2:
                txt(g, x, y + 36, s, BLUE_DARK, "text_s", bg)
                x = x + sw
                maxw = maxw - sw
        txt(g, x, y + 36, fit(g, r.get("preview", u""), "text_s", maxw), GREY, "text_s", bg)

    def kind_mark(self, g, nx, y, kind, ic):
        """A small group / channel marker before the name."""
        if kind == "channel":
            g.polygon([(nx, y + 13), (nx + 4, y + 13), (nx + 9, y + 9), (nx + 9, y + 21),
                       (nx + 4, y + 17), (nx, y + 17)], fill=ic)
        else:
            g.ellipse((nx + 1, y + 9, nx + 6, y + 14), fill=ic)
            g.ellipse((nx, y + 15, nx + 7, y + 22), fill=ic)
            g.ellipse((nx + 6, y + 10, nx + 10, y + 14), fill=ic)

    def paint_row(self, g, w, y, r, sel):
        app = self.app
        cl = app.client
        key = r["key"]
        RH = self.ROW_H
        oy = y                       # top of the row; y moves down to centre the text
        y = y + (RH - 54) / 2
        AV = 40
        if TOUCH[0]:
            AV = 48
        X0 = 18 + AV                 # left edge of the text
        if r.get("archived_row"):
            # the Archived entry at the top of All chats, like the Telegram app
            if sel:
                g.rectangle((0, oy, w, oy + RH), fill=BLUE)
                c_name = WHITE
                c_sub = WHITE
            else:
                c_name = TEXT
                c_sub = GREY
            ay = oy + (RH - AV) / 2
            rrect(g, 8, ay, 8 + AV, ay + AV, 10, (sel and 0x8CBCF0) or 0xDDE3E8)
            gy = ay - 7 + (AV - 40) / 2
            ic = (sel and WHITE) or GREY
            gx = (AV - 40) / 2
            g.rectangle((20 + gx, gy + 22, 36 + gx, gy + 35), outline=ic)
            g.line((18 + gx, gy + 19, 38 + gx, gy + 19), outline=ic)
            g.line((26 + gx, gy + 27, 30 + gx, gy + 27), outline=ic)
            g.text((X0, y + 22), tr(u"Archived"), fill=c_name, font=font("name"))
            badge = u""
            if r.get("unread"):
                badge = unicode(str(r["unread"]))
            if r["unread"] > 999:
                badge = u"999+"
            bw = 0
            if badge:
                bw = max(width(g, badge, "smallb") + 12, 22)
                bc = BLUE
                fc = WHITE
                if sel:
                    bc = WHITE
                    fc = BLUE
                rrect(g, w - 8 - bw, y + 30, w - 8, y + 50, 10, bc)
                g.text((w - 8 - bw + (bw - width(g, badge, "smallb")) / 2, y + 45),
                       badge, fill=fc, font=font("smallb"))
                bw = bw + 6
            g.text((X0, y + 44),
                   fit(g, r.get("preview", u""), "text", w - X0 - 8 - bw), fill=c_sub,
                   font=font("text"))
            if not sel:
                g.line((X0, oy + RH - 1, w, oy + RH - 1), outline=LINE)
            return
        if sel:
            g.rectangle((0, oy, w, oy + RH), fill=BLUE)
            c_name = WHITE
            c_sub = WHITE
            c_time = WHITE
            c_sender = WHITE
        else:
            c_name = TEXT
            c_sub = GREY
            c_time = GREY
            c_sender = BLUE
        p = cl.peer(key)
        special = None
        name = cl.peer_name(key)
        if p["kind"] == "self":
            special = "saved"
        ay = oy + (RH - AV) / 2
        app.avatars.draw(g, key, name, p.get("photo"), 8, ay, AV, special)
        if r.get("online"):
            g.ellipse((AV - 3, ay + AV - 12, AV + 9, ay + AV), fill=(sel and BLUE) or WHITE)
            g.ellipse((AV - 1, ay + AV - 10, AV + 7, ay + AV - 2), fill=GREEN)
        x = X0
        # right column: time and ticks
        rt = r.get("time", u"")
        tw = width(g, rt, "small")
        g.text((w - 8 - tw, y + 20), rt, fill=c_time, font=font("small"))
        right = tw + 14
        if r.get("out") and r.get("read_out") is not None and not r.get("contact_row"):
            read = r["top"] <= r.get("read_out", 0)
            tc = TIME_OUT
            if sel:
                tc = WHITE
            tick(g, w - 8 - tw - 15, y + 11, tc, read)
            right = right + 16
        kind = p["kind"]
        nx = x
        if kind in ("group", "supergroup", "channel") and not r.get("contact_row"):
            # a small group / channel marker before the name
            ic = GREY
            if sel:
                ic = WHITE
            self.kind_mark(g, nx, y, kind, ic)
            nx = nx + 13
        bg = "w"
        if sel:
            bg = "b"
        txt(g, nx, y + 21, fit(g, name, "name", w - nx - right), c_name, "name", bg)
        # second line: sender, preview, unread badge
        badge = u""
        if r.get("unread"):
            badge = unicode(str(r["unread"]))
            if r["unread"] > 999:
                badge = u"999+"
        elif r.get("mark"):
            badge = u" "
        bw = 0
        if badge:
            bw = max(width(g, badge, "smallb") + 12, 22)
            bc = BLUE
            if r.get("muted"):
                bc = MUTED
            fc = WHITE
            if sel:
                bc = WHITE
                fc = BLUE
            rrect(g, w - 8 - bw, y + 30, w - 8, y + 50, 10, bc)
            g.text((w - 8 - bw + (bw - width(g, badge, "smallb")) / 2, y + 45), badge,
                   fill=fc, font=font("smallb"))
            bw = bw + 6
        px = x
        maxw = w - 8 - bw - px
        sender = prep(r.get("sender", u""))
        if sender:
            s = sender + u": "
            sw = width(g, s, "text")
            if sw < maxw / 2:
                txt(g, px, y + 44, s, c_sender, "text", bg)
                px = px + sw
                maxw = maxw - sw
        txt(g, px, y + 44, fit(g, r.get("preview", u""), "text", maxw), c_sub, "text", bg)
        if not sel:
            g.line((x, oy + RH - 1, w, oy + RH - 1), outline=LINE)


# ---------------------------------------------------------------- chat view

class ChatView(CanvasView):
    INPUT_H = 38
    VOICE_W = 110          # the position bar of a voice message
    PAD = 7
    RADIUS = 10

    def __init__(self, app, key):
        CanvasView.__init__(self, app)
        self.sheet = None         # (labels, actions) while the message menu is open
        self.key_ = key
        self.sel = -1          # index into messages; len(messages) = input bar
        self.layout_cache = {}  # (id, text, width) -> layout
        self.scroll_to_sel = 1
        self.up_px = 0.0        # touch: how far above the newest message
        self.max_up = 0
        self.scroll = 0         # pixels scrolled inside a selected message taller than the view
        self.scroll_id = None   # the message scroll and over belong to
        self.over = 0           # how far that message can scroll (set by paint)
        self.edit_lines = 0     # lines of the editor over the input bar, 0: not typing

    def messages(self):
        return self.app.chat_messages(self.key_)

    STEP = 54              # one up/down press inside a tall message: three lines

    def scroll_by(self, d):
        """Scrolls inside the selected message; 0 when it has no more that way."""
        if TOUCH[0]:                    # the finger moves the whole conversation
            old = self.up_px
            self.up_px = max(0.0, min(self.up_px - d, float(self.max_up)))
            return self.up_px != old
        m = self.selected()
        if not self.over or m is None or m["id"] != self.scroll_id:
            return 0
        to = max(0, min(self.scroll + d, self.over))
        if to == self.scroll:
            return 0
        self.scroll = to
        return 1

    def go_to(self, i, end=0):
        """Selects message i at its first line, or at its last one (end=1)."""
        msgs = self.messages()
        self.sel = max(0, min(i, len(msgs)))
        self.scroll = 0
        self.scroll_id = None
        if end and self.sel < len(msgs):
            self.scroll = 1000000       # paint cuts it to the message's end
            self.scroll_id = msgs[self.sel]["id"]

    SHEET_ROW = 26

    def open_sheet(self, items, acts):
        """A menu drawn over the chat: up/down and centre, or the number beside a row."""
        self.sheet = (items, acts)
        self.sheet_cur = 0
        self.sheet_top = 0
        self.draw()

    def close_sheet(self):
        self.sheet = None
        self.draw()

    def sheet_key(self, k):
        items, acts = self.sheet
        n = len(items)
        if k == "up":
            self.sheet_cur = (self.sheet_cur - 1) % n
        elif k == "down":
            self.sheet_cur = (self.sheet_cur + 1) % n
        elif k == "select" or (len(k) == 1 and k in "123456789" and int(k) <= n):
            i = self.sheet_cur
            if k != "select":
                i = int(k) - 1
            self.close_sheet()
            acts[i]()
            return
        else:
            return
        self.draw()

    def paint_sheet(self, g, w, h):
        items = self.sheet[0]
        n = len(items)
        rh = self.SHEET_ROW
        shown = min(n, (h - 24) / rh)
        if self.sheet_cur < self.sheet_top:
            self.sheet_top = self.sheet_cur
        if self.sheet_cur >= self.sheet_top + shown:
            self.sheet_top = self.sheet_cur - shown + 1
        y0 = h - 6 - shown * rh - 10
        rrect(g, 5, y0 - 1, w - 5, h - 5, 13, MUTED)
        rrect(g, 6, y0, w - 6, h - 6, 12, SEL)
        for i in range(shown):
            j = self.sheet_top + i
            y = y0 + 5 + i * rh
            c, bg, nc = TEXT, "s", GREY
            if j == self.sheet_cur:
                rrect(g, 11, y, w - 11, y + rh, 8, BLUE)
                c, bg, nc = WHITE, "b", WHITE
            txt(g, 20, y + 18, fit(g, items[j], "text", w - 60), c, "text", bg)
            if j < 9:
                g.text((w - 26, y + 18), unicode(str(j + 1)), fill=nc, font=font("small"))
        self.scrollbar(g, w - 6, y0 + 8, h - 14, self.sheet_top, shown, n, GREY)

    def key(self, k):
        if self.sheet is not None:
            self.sheet_key(k)
            return
        msgs = self.messages()
        n = len(msgs)
        if self.sel < 0 or self.sel > n:
            self.sel = n
        if k == "up" or k == "2":
            if not self.scroll_by(-self.STEP):
                if self.sel > 0:
                    self.go_to(self.sel - 1, 1)
                if self.sel < 3:
                    self.app.load_older()
        elif k == "down" or k == "8":
            if not self.scroll_by(self.STEP):
                self.go_to(self.sel + 1)
        elif k == "select" or k == "5":
            if self.sel >= n:
                self.app.compose()
            elif (msgs[self.sel].get("audio") or {}).get("voice"):
                self.app.play_voice(msgs[self.sel])     # its menu: Options > Selected message
                return
            else:
                self.app.message_menu(msgs[self.sel])
            return
        elif k == "left":
            self.go_to(self.sel - 1)
            if self.sel < 3:
                self.app.load_older()
        elif k == "right":
            if TOUCH[0]:
                self.app.view_profile()
                return
            self.go_to(self.sel + 1)
        elif k == "attach":
            self.app.attach_file()
            return
        elif k in "0134679*#":
            self.app.compose()
            return
        self.draw()

    def selected(self):
        msgs = self.messages()
        if 0 <= self.sel < len(msgs):
            return msgs[self.sel]
        return None

    def at_bottom(self):
        return self.sel < 0 or self.sel >= len(self.messages())

    def layout(self, g, m, maxw, group):
        """Lines and size of one bubble (cached)."""
        pol = m.get("poll")
        psig = None
        if pol is not None:
            votes = []
            for a in pol.get("answers", []):
                votes.append((a.get("voters", 0), a.get("chosen", 0)))
            psig = (pol.get("total", 0), tuple(votes))
        reacts = m.get("reactions") or []
        rsig = [(r["emoji"], r["count"]) for r in reacts]
        size = self.app.text_size()
        mf = TEXT_SIZES[size][1]
        ck = (m["id"], m["text"], m["media"], maxw, m.get("edited", 0), psig,
              tuple(rsig), self.app.tz, size)
        lay = self.layout_cache.get(ck)
        if lay is not None:
            return lay
        lines = []
        if m["service"]:
            lines = wrap(g, m["text"], "small", maxw - 16, 4)
            lw = 0
            for l in lines:
                lw = max(lw, width(g, l, "small"))
            lay = {"service": 1, "lines": lines, "w": lw + 16, "h": len(lines) * 15 + 8}
            self.layout_cache[ck] = lay
            return lay
        inner = maxw - 2 * self.PAD
        if m.get("sticker") is not None and not m.get("reply_to"):
            e = prep(m["sticker"])
            if e and has_emoji(e[:1]):
                meta = self.app.hhmm(m["date"])
                lay = {"service": 0, "sticker": ord(e[0]) - SENT, "w": 48, "h": 66,
                       "meta": meta, "mw": width(g, meta, "small") + 12}
                self.layout_cache[ck] = lay
                return lay
        head = []
        if group and not m["out"]:
            head.append(("name", fit(g, m["from"], "smallb", inner)))
        if m.get("fwd"):
            head.append(("fwd", fit(g, tr(u"Forwarded from %s") % to_u(m["fwd"]), "small", inner)))
        if m.get("reply_to"):
            q = self.app.quote_for(self.key_, m["reply_to"])
            head.append(("reply", (fit(g, q[0], "smallb", inner - 8),
                                   fit(g, q[1], "small", inner - 8))))
        body = []
        photo = None
        if m.get("photo"):
            pi = m["photo"]
            pw = min(maxw - 6, 180)
            ph = 120
            if pi.get("w") and pi.get("h"):
                ph = pw * pi["h"] / pi["w"]
            if ph > 200:
                pw = max(pw * 200 / ph, 60)
                ph = 200
            ph = max(ph, 50)
            photo = (pw, ph)
        elif m.get("audio"):
            au = m["audio"]
            d = au.get("duration", 0)
            sub = u"%d:%02d" % (d / 60, d % 60)
            if au.get("performer"):
                sub = to_u(au["performer"]) + u"  " + sub
            if au.get("voice"):
                body.append(("voice", u""))      # play button and position bar
            else:
                body.append(("audio", fit(g, au.get("title", ""), "text", inner - 36)))
            body.append(("audio2", fit(g, sub, "small", inner - 36)))
        elif pol is not None:
            for l in wrap(g, m["media"], "text", inner, 2):
                body.append(("media", l))
            total = pol.get("total", 0)
            for a in pol.get("answers", []):
                t = u"   " + to_u(a.get("text", ""))
                if a.get("chosen"):
                    t = u" * " + to_u(a.get("text", ""))
                if total:
                    t = t + u"  %d%%" % (a.get("voters", 0) * 100 / total)
                for l in wrap(g, t, mf, inner, 2):
                    body.append(("text", l))
            if total:
                body.append(("text", tr(u"%d votes") % total))
        elif m.get("file") and not m.get("photo"):
            f = m["file"]
            name = to_u(f.get("name") or tr(u"File"))
            cw = min(self.FILE_W, inner)
            body.append(("file", (fit(g, name, "smallb", cw - 48),
                                  file_meta(f), file_badge(f), cw)))
        elif m["media"]:
            for l in wrap(g, m["media"], "text", inner, 3):
                body.append(("media", l))
        if m["text"]:
            for l in wrap(g, m["text"], mf, inner, 4200):  # Telegram's limit is 4096 characters
                body.append(("text", l))
        meta = self.app.hhmm(m["date"])
        if m.get("edited"):
            meta = tr(u"edited") + u" " + meta
        mw = width(g, meta, "small") + 4
        if m["out"]:
            mw = mw + 16
        bw = mw
        for kind, l in head:
            if kind == "reply":
                bw = max(bw, max(width(g, l[0], "smallb"), width(g, l[1], "small")) + 8)
            else:
                bw = max(bw, width(g, l, "small"))
        last_w = 0
        for kind, l in body:
            if kind == "file":
                last_w = l[3]
            else:
                bf = "text"
                if kind == "text":
                    bf = mf
                last_w = width(g, l, bf)
                if kind == "voice":
                    last_w = self.VOICE_W
                if kind in ("audio", "audio2", "voice"):
                    last_w = last_w + 36
            bw = max(bw, last_w)
        h = self.PAD
        for kind, l in head:
            if kind == "reply":
                h = h + 34
            else:
                h = h + 15
        if photo is not None:
            bw = max(bw, photo[0] + 6 - 2 * self.PAD)
            h = h + photo[1] + 4
            if not head:
                h = h - self.PAD + 3
        for kind, l in body:
            if kind == "file":
                h = h + self.FILE_H
            elif kind == "text":
                h = h + text_line(l, size)[0]
            else:
                h = h + 18
        # time on the last line if it fits, else on its own line
        meta_own_line = 1
        if body and last_w + mw + 8 <= inner:
            meta_own_line = 0
            bw = max(bw, last_w + mw + 8)
        if meta_own_line:
            h = h + 15
        rh = 0
        if reacts:
            rw = 0
            k = 0
            for r in reacts:
                if k >= 3:
                    break
                lab = react_label(r)
                rw = rw + width(g, lab, "small") + 14
                k = k + 1
            bw = max(bw, rw)
            h = h + 20
            rh = 1
        h = h + 6
        lay = {"service": 0, "head": head, "body": body, "meta": meta, "mw": mw,
               "own": meta_own_line, "w": bw + 2 * self.PAD, "h": h, "photo": photo,
               "react": rh}
        self.layout_cache[ck] = lay
        return lay

    def items(self, g, w):
        """[(kind, data, height)] for the whole conversation."""
        app = self.app
        msgs = self.messages()
        maxw = w * 4 / 5
        if TOUCH[0]:
            maxw = w * 82 / 100
        group = app.client.is_group(self.key_)
        out = []
        last_day = None
        import time
        i = 0
        for m in msgs:
            day = time.gmtime(m["date"] + app.tz)[:3]
            if day != last_day:
                out.append(("day", day_label(m["date"], app.client.server_time(), app.tz),
                            30, -1))
                last_day = day
            lay = self.layout(g, m, maxw, group)
            out.append(("msg", (m, lay), lay["h"] + 6, i))
            i = i + 1
        return out

    def paint(self, g, w, h):
        app = self.app
        cl = app.client
        key = self.key_
        bg = 0
        if hasattr(app, "chat_bg"):
            bg = app.chat_bg()
        paint_background(g, w, h, bg)
        msgs = self.messages()
        n = len(msgs)
        if self.sel < 0 or self.sel > n:
            self.sel = n
        top = self.HEADER_H
        pin = None
        if hasattr(app, "pinned_msg"):
            pin = app.pinned_msg(key)
        if pin is not None:
            top = top + self.PIN_H
        bottom = h - self.INPUT_H - max(self.edit_lines - 1, 0) * 19
        items = self.items(g, w)
        # total height and position of the selected item
        total = 0
        sel_y = None
        sel_h = 0
        for kind, data, ih, idx in items:
            if idx == self.sel:
                sel_y = total
                sel_h = ih
            total = total + ih
        total = total + 6
        view = bottom - top
        # the end of the conversation sits at the bottom; scroll to keep the
        # selection visible
        self.over = 0
        if TOUCH[0]:
            # the finger scrolls: up_px counts from the newest message, so older
            # messages loaded above do not move what is on screen
            self.max_up = max(total - view, 0)
            self.up_px = max(0.0, min(self.up_px, float(self.max_up)))
            off = self.max_up - int(self.up_px)
            if self.max_up - self.up_px < view:
                self.app.load_older()
        elif sel_y is None:
            off = max(total - view, 0)
        else:
            off = max(total - view, 0)
            if sel_y < off:
                off = sel_y
            if sel_y + sel_h > off + view:
                off = sel_y + sel_h - view
            if sel_h > view:
                self.over = sel_h - view + 4
                if self.scroll_id != msgs[self.sel]["id"]:
                    self.scroll_id = msgs[self.sel]["id"]
                    self.scroll = 0
                self.scroll = max(0, min(self.scroll, self.over))
                off = sel_y + self.scroll
            off = max(min(off, max(total - view, 0)), 0)
        base = top + max(view - total, 0) - off
        y = base + 4
        for kind, data, ih, idx in items:
            if y + ih >= top and y <= bottom:
                if kind == "day":
                    tw = width(g, data, "smallb") + 20
                    rrect(g, (w - tw) / 2, y + 6, (w + tw) / 2, y + 24, 9, CHIP)
                    g.text(((w - tw) / 2 + 10, y + 20), data, fill=WHITE, font=font("smallb"))
                elif TOUCH[0]:
                    self.paint_msg(g, w, y, data[0], data[1], self.pressed(("msg", idx)))
                    self.hit(0, max(y, top), w, min(y + ih, bottom), ("msg", idx))
                else:
                    self.paint_msg(g, w, y, data[0], data[1], idx == self.sel)
            y = y + ih
        if self.over:
            self.scrollbar(g, w, top + 2, bottom - 2, self.scroll, view, view + self.over, BLUE)
        if not msgs:
            t = app.chat_empty_text()
            tw = width(g, t, "small") + 24
            rrect(g, (w - tw) / 2, top + 60, (w + tw) / 2, top + 84, 12, CHIP)
            g.text(((w - tw) / 2 + 12, top + 77), t, fill=WHITE, font=font("small"))
        # input bar
        g.rectangle((0, bottom, w, h), fill=PAPER)
        g.line((0, bottom, w, bottom), outline=LINE)
        focus = self.sel >= n or self.edit_lines
        if cl.can_write(key):
            fc = FIELD
            if focus:
                rrect(g, 5, bottom + 4, w - 5, h - 4, 15, BLUE)
                rrect(g, 7, bottom + 6, w - 7, h - 6, 13, PAPER)
            else:
                rrect(g, 6, bottom + 5, w - 6, h - 5, 14, fc)
            hint = app.draft_preview(key)
            colour = TEXT
            has_draft = hint
            if not hint:
                hint = tr(u"Message")
                colour = GREY_LIGHT
            if not self.edit_lines:
                txt(g, 18, bottom + 25, fit(g, hint, "text", w - 64), colour, "text",
                    (focus and "w") or "s")
            plane(g, w - 24, h - self.INPUT_H / 2, 16, (focus and BLUE) or GREY_LIGHT)
        else:
            t = tr(u"Only admins can post here")
            g.text(((w - width(g, t, "small")) / 2, bottom + 24), t, fill=GREY,
                   font=font("small"))
        # header last so it covers scrolled bubbles
        p = cl.peer(key)
        special = None
        if p["kind"] == "self":
            special = "saved"
        title = cl.peer_name(key)
        sub = cl.status_text(key)
        t = getattr(self.app, "topic", None)
        if t is not None and t.get("key") == key:
            title = t["title"]          # a forum topic: its name over the group's
            sub = cl.peer_name(key)
        if self.edit_lines:
            sub = app.compose_title() or sub
        if pin is not None:
            self.pin_banner(g, w, pin)
        self.header(g, w, title, sub, key, special, cl.is_online(key))
        self.hit(44, 0, w, self.HEADER_H, "right")      # name: chat info
        if TOUCH[0] and self.up_px > view:
            # a round "down" button back to the newest message
            cx = w - 30
            cy = bottom - 30
            g.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), fill=WHITE, outline=LINE)
            for d in (0, 1, 2):
                g.line((cx - 8, cy - 3 + d, cx, cy + 5 + d), outline=GREY)
                g.line((cx, cy + 5 + d, cx + 8, cy - 3 + d), outline=GREY)
            self.hit(cx - 24, cy - 24, cx + 24, cy + 24, self.to_newest)
        if self.sheet is not None:
            self.paint_sheet(g, w, h)
        self.toast(g, w, h)

    # ------------------------------------------------ touch

    def to_newest(self):
        self.up_px = 0.0
        self.draw()

    def touch_act(self, a):
        if a[0] == "mic":
            self.app.attach_file("voice")
        elif a[0] == "msg":
            msgs = self.messages()
            if a[1] < len(msgs):
                self.sel = a[1]
                self.app.message_tap(msgs[a[1]])

    def long_press(self, x, y, a):
        if type(a) is type(()) and a[0] == "msg":
            msgs = self.messages()
            if a[1] < len(msgs):
                self.sel = a[1]
                self.app.message_menu(msgs[a[1]])

    def swipe(self, to_left, x0, y0):
        if not to_left and x0 < 60:
            self.app.back_to_chats()        # from the left edge, like iOS

    PIN_H = 22

    def pin_banner(self, g, w, m):
        """One line under the header: the pinned message (Options > Pinned message jumps)."""
        y = self.HEADER_H
        g.rectangle((0, y, w, y + self.PIN_H), fill=PAPER)
        g.line((0, y + self.PIN_H - 1, w, y + self.PIN_H - 1), outline=LINE)
        g.rectangle((6, y + 4, 8, y + self.PIN_H - 5), fill=BLUE)
        lab = tr(u"Pinned") + u" "
        lw = width(g, lab, "smallb")
        by = y + self.PIN_H / 2 + 4
        txt(g, 14, by, lab, BLUE, "smallb", "w")
        t = to_u(self.app.client.preview(m)) or u"..."
        txt(g, 14 + lw, by, fit(g, t, "small", w - 20 - lw), TEXT, "small", "w")
        self.hit(0, y, w, y + self.PIN_H, self.app.jump_pinned)    # touch: tap jumps to it

    FILE_W = 190          # suggested width of a file card
    FILE_H = 48           # its height, room included

    def paint_file(self, g, x, y, card, bg):
        """The card inside a document bubble: coloured type badge, name, size."""
        name, meta, badge = card[0], card[1], card[2]
        label = badge[0]
        col = badge[1]
        cw = card[3]
        rrect(g, x, y + 2, x + cw, y + 44, 8, CARD)
        g.line((x + 1, y + 2, x + cw - 1, y + 2), outline=LINE)
        rrect(g, x + 6, y + 8, x + 36, y + 38, 5, col)
        lab = fit(g, label, "smallb", 26)
        g.text((x + 6 + (30 - width(g, lab, "smallb")) / 2, y + 29), lab, fill=WHITE,
               font=font("smallb"))
        txt(g, x + 42, y + 20, name, TEXT, "smallb", bg)
        txt(g, x + 42, y + 36, meta, GREY, "small", bg)

    def paint_msg(self, g, w, y, m, lay, sel):
        if lay["service"]:
            bw = lay["w"]
            x1 = (w - bw) / 2
            bg = CHIP
            if sel:
                bg = BLUE
            rrect(g, x1, y + 2, x1 + bw, y + 2 + lay["h"], 9, bg)
            ly = y + 17
            for l in lay["lines"]:
                g.text(((w - width(g, l, "small")) / 2, ly), l, fill=WHITE, font=font("small"))
                ly = ly + 15
            return
        bw = lay["w"]
        bh = lay["h"]
        if lay.get("sticker") is not None:
            self.paint_sticker(g, w, y, m, lay, sel)
            return
        bg = "i"
        grey = GREY
        if m["out"]:
            grey = SUB_OUT
            x1 = w - 8 - bw
            fill = BUBBLE_OUT
            bg = "o"
        else:
            x1 = 8
            fill = BUBBLE_IN
        x2 = x1 + bw
        y1 = y + 2
        y2 = y1 + bh
        if sel:
            rrect(g, x1 - 2, y1 - 2, x2 + 2, y2 + 2, 12, BLUE)
        # tail
        if m["out"]:
            g.polygon([(x2 - 6, y2 - 10), (x2 + 5, y2), (x2 - 8, y2)], fill=fill)
        else:
            g.polygon([(x1 + 6, y2 - 10), (x1 - 5, y2), (x1 + 8, y2)], fill=fill)
        if TOUCH[0]:
            rrect(g, x1, y1 + 1, x2, y2 + 1, self.RADIUS, 0xA9BFCF)     # soft shadow line
        rrect(g, x1, y1, x2, y2, self.RADIUS, fill)
        P = self.PAD
        ty = y1 + P
        for kind, l in lay["head"]:
            if kind == "name":
                txt(g, x1 + P, ty + 11, l, colour_for(m.get("from_key") or "u0", NAME_COLOURS),
                    "smallb", bg)
                ty = ty + 15
            elif kind == "fwd":
                txt(g, x1 + P, ty + 11, l, (m["out"] and FWD_OUT) or BLUE, "small", bg)
                ty = ty + 15
            else:
                qc = BLUE
                if m["out"]:
                    qc = TIME_OUT
                g.rectangle((x1 + P, ty + 2, x1 + P + 2, ty + 31), fill=qc)
                txt(g, x1 + P + 7, ty + 13, l[0], qc, "smallb", bg)
                txt(g, x1 + P + 7, ty + 28, l[1], grey, "small", bg)
                ty = ty + 34
        if lay.get("photo"):
            pw, ph = lay["photo"]
            if lay["head"]:
                self.paint_photo(g, x1 + 3, ty, pw, ph, m["photo"])
                ty = ty + ph + 4
            else:
                self.paint_photo(g, x1 + 3, ty - P + 3, pw, ph, m["photo"])
                ty = ty - P + 3 + ph + 4
        first_audio = 1
        voice = None
        vh = self.size()[1]
        size = self.app.text_size()
        for kind, l in lay["body"]:
            if kind == "file":
                self.paint_file(g, x1 + P, ty, l, bg)
                ty = ty + self.FILE_H
                continue
            if kind == "voice":
                voice = self.app.voice_look(m["audio"]["id"]) or ("", 0, 0)
                ac = BLUE
                back = VBAR_IN
                ink = WHITE
                if m["out"]:
                    ac = TIME_OUT
                    back = VBAR_OUT
                    ink = ON_OUT
                cx = x1 + P + 15
                cy = ty + 17
                g.ellipse((cx - 15, cy - 15, cx + 15, cy + 15), fill=ac)
                if voice[0] == "play":
                    g.rectangle((cx - 6, cy - 7, cx - 2, cy + 7), fill=ink)
                    g.rectangle((cx + 2, cy - 7, cx + 6, cy + 7), fill=ink)
                elif voice[0] == "load":
                    for d in (-7, 0, 7):
                        g.ellipse((cx + d - 2, cy - 2, cx + d + 2, cy + 2), fill=ink)
                else:
                    g.polygon([(cx - 4, cy - 8), (cx + 7, cy), (cx - 4, cy + 8)], fill=ink)
                bx = x1 + P + 36
                g.rectangle((bx, ty + 9, bx + self.VOICE_W, ty + 13), fill=back)
                total = voice[2] or m["audio"].get("duration", 0)
                if voice[1] and total:
                    g.rectangle((bx, ty + 9, bx + self.VOICE_W * min(voice[1], total) / total,
                                 ty + 13), fill=ac)
                ty = ty + 18
                continue
            if kind == "audio":
                if first_audio:
                    ac = BLUE
                    ink = WHITE
                    if m["out"]:
                        ac = TIME_OUT
                        ink = ON_OUT
                    g.ellipse((x1 + P, ty + 2, x1 + P + 30, ty + 32), fill=ac)
                    g.polygon([(x1 + P + 11, ty + 9), (x1 + P + 22, ty + 17),
                               (x1 + P + 11, ty + 25)], fill=ink)
                    first_audio = 0
                txt(g, x1 + P + 36, ty + 14, l, (m["out"] and AUDIO_OUT) or BLUE_DARK, "text", bg)
                ty = ty + 18
                continue
            if kind == "audio2":
                if voice is not None and voice[0] in ("play", "pause"):
                    l = u"%d:%02d" % (voice[1] / 60, voice[1] % 60)
                txt(g, x1 + P + 36, ty + 12, l, grey, "small", bg)
                ty = ty + 18
                continue
            colour = TEXT
            bf = TEXT_SIZES[size][1]
            lh, base = text_line(l, size)
            if kind == "media":
                bf, lh, base = "text", 18, 14
                colour = BLUE_DARK
                if m["out"]:
                    colour = MEDIA_OUT
            if ty > -18 and ty < vh:       # a long message is mostly off the screen
                txt(g, x1 + P, ty + base, l, colour, bf, bg)
            ty = ty + lh
        mc = TIME_IN
        if m["out"]:
            mc = TIME_OUT
        mx = x2 - P - lay["mw"]
        my = y2 - 6
        if lay.get("react"):
            my = y2 - 24
        g.text((mx, my), lay["meta"], fill=mc, font=font("small"))
        if m["out"]:
            read = m["id"] <= self.app.read_out(self.key_)
            tick(g, x2 - P - 13, my - 9, mc, read)
        if lay.get("react") and m.get("reactions"):
            rx = x1 + 5
            ry = y2 - 19
            k = 0
            for r in m["reactions"]:
                if k >= 3:
                    break
                lab = react_label(r)
                wd = width(g, lab, "small") + 10
                if rx + wd > x2 - 5:
                    break
                bg = REACT
                rc = BLUE_DARK
                sheet = "w"
                if r.get("chosen"):
                    bg = REACT_ON
                    rc = REACT_ON_T
                    sheet = "r"
                rrect(g, rx, ry, rx + wd, ry + 15, 7, bg)
                txt(g, rx + 5, ry + 11, lab, rc, "small", sheet)
                rx = rx + wd + 4
                k = k + 1


# ---------------------------------------------------------------- reactions


def emoji_k(e):
    """Emoji text or UTF-8 bytes -> its sprite sheet index, or -1 if there is no
    picture for it."""
    t = prep(e)
    if not t:
        return -1
    o = ord(t[0])
    if SENT <= o <= SENT_END:
        return o - SENT
    return -1


class ReactView(CanvasView):
    """The reaction bar: a strip of emoji to scroll left and right, then pick.
    app.reaction_list holds the emoticons Telegram accepts in this chat."""

    STEP = 50
    BOX = 40

    def __init__(self, app, key, msg):
        CanvasView.__init__(self, app)
        self.key_ = key
        self.msg = msg
        self.emojis = []
        for e in app.reaction_list:
            if emoji_k(e) >= 0:
                self.emojis.append(e)
        if not self.emojis:
            self.emojis = list(app.reaction_list)
        self.slots = len(self.emojis) + 1      # the last slot removes our reaction
        self.i = 0
        self.scroll = 0

    def count(self, e):
        n = 0
        for r in self.msg.get("reactions") or []:
            if r.get("emoji") == e:
                n = r.get("count", 0)
        return n

    def key(self, k):
        if k == "left" or k == "4":
            if self.i > 0:
                self.i = self.i - 1
            self.draw()
            return
        if k == "right" or k == "6":
            if self.i < self.slots - 1:
                self.i = self.i + 1
            self.draw()
            return
        if k == "select" or k == "5" or k == "0":
            self.choose()
            return
        self.draw()

    def touch_act(self, a):
        if a[0] == "slot":
            self.i = a[1]
            self.choose()

    def hscroll_by(self, x0, y0, d):
        old = self.scroll
        w = self.size()[0]
        self.scroll = int(max(0, min(self.scroll + d, max(self.slots * self.STEP - w, 0))))
        return self.scroll != old

    def choose(self):
        if self.i >= len(self.emojis):
            self.app.send_reaction(self.msg, "")
        else:
            self.app.send_reaction(self.msg, self.emojis[self.i])

    def paint(self, g, w, h):
        g.clear(PAPER)
        self.header(g, w, self.title(), self.app.client.peer_name(self.key_))
        y = self.HEADER_H + 20
        hint = tr(u"Left / right to scroll, Select to send")
        if TOUCH[0]:
            hint = tr(u"Tap one to send it, slide to see more")
        g.text((12, y), fit(g, hint, "small", w - 24), fill=GREY, font=font("small"))
        top = y + 12
        g.rectangle((0, top, w, top + 72), fill=((DARK and BG_CHAT) or FIELD))
        self.strip = (top, w)
        if not TOUCH[0]:
            want = self.i * self.STEP + self.STEP / 2 - w / 2
            self.scroll = max(0, min(want, max(self.slots * self.STEP - w, 0)))
        i = 0
        while i < self.slots:
            x = i * self.STEP - self.scroll + 5
            if x > -self.STEP and x < w:
                self.hit(max(x - 5, 0), top, min(x + self.STEP - 5, w), top + 72, ("slot", i))
                if (i == self.i and not TOUCH[0]) or self.pressed(("slot", i)):
                    rrect(g, x - 4, top + 8, x + self.BOX + 4, top + 64, 9, REACT_ON)
                if i < len(self.emojis):
                    k = emoji_k(self.emojis[i])
                    if k >= 0:
                        big_emoji(g, x, top + 14, k)
                    else:
                        g.text((x + 12, top + 40), u"?", fill=TEXT, font=font("title"))
                    n = self.count(self.emojis[i])
                    if n:
                        t = to_u("%d" % n)
                        g.text((x + self.BOX - width(g, t, "small"), top + 62), t,
                               fill=GREY, font=font("small"))
                else:
                    g.ellipse((x + 5, top + 17, x + 35, top + 47), fill=((DARK and MUTED) or 0xDDE3E8))
                    g.line((x + 14, top + 26, x + 26, top + 38), outline=((DARK and WHITE) or 0x6B7680))
                    g.line((x + 26, top + 26, x + 14, top + 38), outline=((DARK and WHITE) or 0x6B7680))
            i = i + 1
        ly = top + 98
        g.text((12, ly), fit(g, self.label(), "text", w - 24), fill=TEXT, font=font("text"))
        self.toast(g, w, h)

    def title(self):
        return tr(u"React")

    def label(self):
        if self.i >= len(self.emojis):
            return tr(u"No reaction (remove mine)")
        label = tr(u"Reaction %d of %d") % (self.i + 1, len(self.emojis))
        n = self.count(self.emojis[self.i])
        if n:
            label = label + u", " + tr(u"used %d times") % n
        return label


class StickerView(ReactView):
    """One sticker pack as a strip. Stickers are WebP / Lottie / WebM, which this
    phone cannot decode, so each one is shown as the emoji it stands for."""

    def __init__(self, app, key, pack, stickers):
        CanvasView.__init__(self, app)
        self.key_ = key
        self.msg = {}
        self.pack = pack
        self.stickers = stickers
        self.emojis = []
        for st in stickers:
            self.emojis.append(st["emoji"])
        self.slots = len(self.emojis)
        self.i = 0
        self.scroll = 0

    def choose(self):
        if 0 <= self.i < len(self.stickers):
            self.app.send_sticker(self.stickers[self.i])

    def title(self):
        return to_u(self.pack["title"])

    def label(self):
        return tr(u"Sticker") + u" %d / %d" % (self.i + 1, len(self.stickers))


# ---------------------------------------------------------------- photos

def _photo_methods():
    def paint_photo(self, g, x, y, pw, ph, info):
        img = self.app.media.image(info, pw, ph)
        if img is not None:
            g.blit(img, target=(x, y))
        else:
            g.rectangle((x, y, x + pw, y + ph), fill=0xB8C7D3)
            t = tr(u"Photo")
            if info.get("badge"):
                t = u""
            g.text((x + (pw - width(g, t, "small")) / 2, y + ph / 2 + 4), t, fill=WHITE,
                   font=font("small"))
        b = info.get("badge")
        if b:
            b = fit(g, b, "small", pw - 16)
            bw = width(g, b, "small") + 10
            rrect(g, x + 4, y + 4, x + 4 + bw, y + 21, 8, 0x404850)
            g.text((x + 9, y + 17), b, fill=WHITE, font=font("small"))

    def paint_sticker(self, g, w, y, m, lay, sel):
        if m["out"]:
            x = w - 12 - 44
        else:
            x = 12
        if sel:
            rrect(g, x - 4, y, x + 48, y + 48, 10, BLUE_SOFT)
        if not big_emoji(g, x + 2, y + 4, lay["sticker"]):
            g.text((x, y + 30), tr(u"Sticker"), fill=GREY, font=font("small"))
        meta = lay["meta"]
        mw = lay["mw"]
        rrect(g, x + 46 - mw, y + 48, x + 46, y + 63, 7, CHIP)
        g.text((x + 52 - mw, y + 60), meta, fill=WHITE, font=font("small"))

    ChatView.paint_photo = paint_photo
    ChatView.paint_sticker = paint_sticker


_photo_methods()


class Media:
    """Pictures in chats: the tiny preview Telegram sends inside the message
    is decoded at once (blurry), the real ~320 px picture is downloaded in the
    background (one at a time) and kept on the memory card."""
    LIMIT = 10

    def __init__(self, app, folder):
        self.app = app
        self.folder = folder
        self.mem = {}           # (id, w, h) -> (Image, quality)
        self.order = []
        self.jobs = []
        self.queued = {}
        self.running = 0
        self.downloading = 0
        self.failed = {}

    def path(self, info):
        return self.folder + info["id"] + ".jpg"

    def image(self, info, w, h):
        k = (info["id"], w, h)
        e = self.mem.get(k)
        if e is None or e[1] < 2:
            if not self.queued.has_key(k):
                self.queued[k] = 1
                if e is None and info.get("stripped"):
                    self.jobs.insert(0, ("strip", info, w, h))
                if not self.failed.has_key(info["id"]):
                    self.jobs.append(("full", info, w, h))
                self.kick()
        if e is None:
            return None
        return e[0]

    def kick(self):
        if not self.running:
            self.running = 1
            self.app.net.later(0.05, self.work)

    def store(self, k, img, q):
        self.mem[k] = (img, q)
        if k in self.order:
            self.order.remove(k)
        self.order.append(k)
        while len(self.order) > self.LIMIT:
            old = self.order.pop(0)
            if self.mem.has_key(old):
                del self.mem[old]
            if self.queued.has_key(old):
                del self.queued[old]
        self.app.redraw_soon()

    def work(self):
        self.running = 0
        if not self.jobs or self.downloading:
            return
        kind, info, w, h = self.jobs.pop(0)
        k = (info["id"], w, h)
        try:
            if kind == "strip":
                import tgclient
                jpg = tgclient.stripped_to_jpeg(info["stripped"])
                if jpg:
                    tmp = self.folder + "strip.jpg"
                    f = open(tmp, "wb")
                    f.write(jpg)
                    f.close()
                    self.load(k, tmp, 1)
                    return
            else:
                p = self.path(info)
                import os
                if os.path.exists(p):
                    self.load(k, p, 2)
                    return
                elif self.app.auto_photos():
                    self.downloading = 1
                    self.app.client.download(
                        info, p, lambda path, self=self, info=info, w=w, h=h: self.done(info, w, h),
                        lambda e, self=self, info=info: self.fail(info, e))
                    return
                else:
                    if self.queued.has_key(k):
                        del self.queued[k]
        except:
            import sys
            self.app.log("media: " + str(sys.exc_info()[1]))
        self.kick()

    def load(self, k, path, q):
        """Decodes in the background; no other job runs meanwhile (running stays 1)."""
        self.running = 1

        def done(img, self=self, k=k, q=q, path=path):
            self.running = 0
            self.downloading = 0
            if img is None:
                self.app.log("media open failed: " + path)
            else:
                self.store(k, img, q)
            self.kick()
        load_image(path, done, k[1:])

    def done(self, info, w, h):
        self.load((info["id"], w, h), self.path(info), 2)

    def fail(self, info, e):
        self.downloading = 0
        self.failed[info["id"]] = 1
        self.app.log("download failed: " + str(e))
        self.kick()

    def drop_jobs(self):
        """Leaving a chat: forget pending work for pictures no longer shown."""
        self.jobs = []
        self.queued = {}


class PhotoView(CanvasView):
    def __init__(self, app, info):
        CanvasView.__init__(self, app)
        self.info = info
        self.img = None

    def key(self, k):
        if k in ("select", "5", "left", "right"):
            self.app.back_to_chat()

    def paint(self, g, w, h):
        g.clear(0x101418)
        if self.img is None:
            import os
            p = self.app.media.path(self.info)
            if os.path.exists(p):
                self.img = 0        # loading

                def done(img, self=self):
                    self.img = img
                    if img is not None:
                        self.app.redraw_soon()
                load_image(p, done, (w, h), 1)
        self.hit(0, 0, w, h, "select")
        if self.img:
            iw, ih = self.img.size
            g.blit(self.img, target=((w - iw) / 2, (h - ih) / 2))
        else:
            t = tr(u"Downloading picture...")
            g.text(((w - width(g, t, "text")) / 2, h / 2), t, fill=WHITE, font=font("text"))


# ---------------------------------------------------------------- audio player

class PlayerView(CanvasView):
    """Now playing: title, a big play/pause button and the position."""

    def __init__(self, app, info, path):
        CanvasView.__init__(self, app)
        self.info = info
        self.path = path
        self.sound = None
        self.pos = 0          # microseconds, while paused
        self.error = u""
        self.ticking = 0
        self.track = (0, 1)   # (index, count) in the chat's audio playlist
        self.stopping = 0     # a stop of ours, not the end of the track

    def start(self):
        try:
            import audio
            self.sound = audio.Sound.open(to_u(self.path))
            self.sound.play(1, 0, self.on_state)
        except:
            import sys
            self.error = tr(u"Cannot play:") + u" " + to_u(str(sys.exc_info()[1]))
        self.tick()

    def on_state(self, prev, cur, err):
        try:
            import audio
            ended = prev == audio.EPlaying and cur == audio.EOpen
        except:
            ended = 0
        if ended and not self.stopping and self.sound is not None and not err:
            # the track played to its end: the next audio of the chat follows
            self.app.net.later(0.2, lambda self=self: self.app.view is self and
                               self.app.play_step(1, 1))
        self.app.redraw_soon()

    def playing(self):
        try:
            import audio
            return self.sound is not None and self.sound.state() == audio.EPlaying
        except:
            return 0

    def toggle(self):
        if self.sound is None:
            return
        try:
            if self.playing():
                try:
                    self.pos = self.sound.current_position()
                except:
                    self.pos = 0
                self.stopping = 1       # stays set while paused: the callback may come later
                self.sound.stop()
            else:
                self.stopping = 0
                self.sound.play(1, 0, self.on_state)
                if self.pos:
                    try:
                        self.sound.set_position(self.pos)
                    except:
                        pass
        except:
            import sys
            self.error = to_u(str(sys.exc_info()[1]))
        self.tick()

    def skip(self, seconds):
        if self.sound is None or not self.playing():
            return
        try:
            p = self.sound.current_position() + seconds * 1000000
            p = max(p, 0)
            self.sound.set_position(p)
        except:
            pass
        self.draw()

    def close(self):
        s = self.sound
        self.sound = None
        if s is not None:
            self.stopping = 1
            try:
                s.stop()
            except:
                pass
            try:
                s.close()
            except:
                pass

    def tick(self):
        self.draw()
        if self.sound is not None and self.playing() and not self.ticking:
            self.ticking = 1

            def again(self=self):
                self.ticking = 0
                if self.app.view is self:
                    self.tick()
            self.app.net.later(1, again)

    def key(self, k):
        if k in ("select", "5"):
            self.toggle()
        elif k in ("left", "4"):
            self.skip(-10)
        elif k in ("right", "6"):
            self.skip(10)
        elif k in ("up", "2"):
            self.app.play_step(-1)
        elif k in ("down", "8"):
            self.app.play_step(1)

    def paint(self, g, w, h):
        g.clear(PLAY_BG)
        info = self.info
        H = self.HEADER_H
        g.rectangle((0, 0, w, H), fill=HEAD)
        head = tr(u"Now playing")
        if self.track[1] > 1:
            head = head + u"  %d/%d" % (self.track[0] + 1, self.track[1])
        g.text((12, 30), head, fill=WHITE, font=font("title"))
        cx = w / 2
        cy = H + 70
        g.ellipse((cx - 44, cy - 44, cx + 44, cy + 44), fill=BLUE)
        if self.playing():
            g.rectangle((cx - 14, cy - 18, cx - 4, cy + 18), fill=WHITE)
            g.rectangle((cx + 4, cy - 18, cx + 14, cy + 18), fill=WHITE)
        else:
            g.polygon([(cx - 10, cy - 20), (cx + 20, cy), (cx - 10, cy + 20)], fill=WHITE)
        title = fit(g, info.get("title", u""), "name", w - 20)
        txt(g, (w - width(g, title, "name")) / 2, cy + 72, title, WHITE, "name", "t")
        perf = fit(g, info.get("performer", u""), "small", w - 20)
        if perf:
            txt(g, (w - width(g, perf, "small")) / 2, cy + 92, perf, 0x8CA2B5, "small", "t")
        # position bar
        total = 0
        cur = 0
        if self.sound is not None:
            try:
                total = int(self.sound.duration() / 1000000)
            except:
                total = 0
            try:
                if self.playing():
                    cur = int(self.sound.current_position() / 1000000)
                else:
                    cur = int(self.pos / 1000000)
            except:
                cur = 0
        if not total:
            total = int(info.get("duration", 0))
        by = cy + 112
        rrect(g, 20, by, w - 20, by + 5, 2, 0x3A4A5A)
        if total:
            fw = (w - 40) * min(cur, total) / max(total, 1)
            rrect(g, 20, by, 20 + fw, by + 5, 2, 0x5EB5F7)
        t1 = u"%d:%02d" % (cur / 60, cur % 60)
        t2 = u"%d:%02d" % (total / 60, total % 60)
        g.text((20, by + 22), t1, fill=0x8CA2B5, font=font("small"))
        g.text((w - 20 - width(g, t2, "small"), by + 22), t2, fill=0x8CA2B5, font=font("small"))
        hint = tr(u"Centre: play/pause   4/6: -10s/+10s")
        if self.track[1] > 1:
            hint = tr(u"5: pause  4/6: -10/+10s  2/8: prev/next")
        if TOUCH[0]:
            hint = tr(u"Tap: play/pause   left / right side: -10s / +10s")
            if self.track[1] > 1:
                hint = tr(u"Tap: pause, sides: -10/+10s, Options: next")
            self.hit(0, 0, w / 3, h, "left")
            self.hit(w / 3, 0, w - w / 3, h, "select")
            self.hit(w - w / 3, 0, w, h, "right")
        if self.error:
            hint = self.error
        g.text((max((w - width(g, hint, "small")) / 2, 4), h - 10), fit(g, hint, "small", w - 8),
               fill=0x8CA2B5, font=font("small"))


# ---------------------------------------------------------------- voice recorder

class RecordView(CanvasView):
    """Records a voice message, then lets you listen before it is sent."""

    def __init__(self, app, key):
        CanvasView.__init__(self, app)
        self.chat = key
        self.state = "rec"      # "rec", "review", "send" (still converting)
        self.rec = None
        self.ms = 0
        self.peak = 0
        self.ready = 0          # the .ogg is there
        self.open = 1
        base = app.media.folder + "rec_%d" % int(time.time())
        self.wav = base + ".wav"
        self.ogg = base + ".ogg"

    def start(self):
        """0 when the microphone does not open."""
        try:
            self.rec = voice.native().rec_start(to_u(self.wav), 16000)
        except:
            import sys
            self.app.log("record: " + str(sys.exc_info()[1]))
            return 0
        self.tick()
        return 1

    def tick(self):
        if self.rec is None:
            return
        state, self.ms, self.peak, err = voice.native().rec_stats(self.rec)
        if state == 3:
            self.app.log("record stopped by the phone: %d" % err)
            self.finish()
            return
        try:
            e32.reset_inactivity()      # the light stays on
        except:
            pass
        if self.app.view is self:
            self.draw()
        self.app.net.later(0.5, self.tick)

    def finish(self):
        """Stop recording and get it ready to send while you listen."""
        if self.rec is None:
            return
        state, self.ms, self.peak, err = voice.native().rec_stop(self.rec)
        self.rec = None
        if self.ms < 500:
            self.app.close_recorder()
            text = tr(u"Too short, nothing was recorded.")
            if err:
                text = tr(u"The microphone is not available.")
            self.app.show_toast(tr(u"Voice message"), text)
            return
        self.state = "review"

        def done(result, ms, self=self):
            if result:
                self.close()                # also when a call covers this screen
                self.app.close_recorder()
                self.app.show_toast(tr(u"Voice message"), tr(u"Could not prepare the recording."))
                return
            self.ready = 1
            if self.state == "send":
                self.app.send_voice(self)
        try:
            voice.convert(self.app, 1, self.wav, self.ogg, lambda self=self: self.open, done)
        except:
            import sys
            self.app.log("record: " + str(sys.exc_info()[1]))
            done(-1, 0)
            return
        self.app.record_menu()
        self.draw()

    def send(self):
        if self.state != "review":
            return
        self.app.voice.stop()
        self.state = "send"
        if self.ready:
            self.app.send_voice(self)
        else:
            self.draw()

    def listen(self):
        if self.state != "review":
            return
        p = self.app.voice
        if p.look("rec") is None:
            p.stop()
            p.open("rec", self.wav)
        elif p.state == "play":
            p.pause()
        else:
            p.play()
        self.draw()

    def close(self, keep=0):
        """Ends everything and removes the files; keep: the .ogg is being sent."""
        self.open = 0
        if self.rec is not None:
            voice.native().rec_stop(self.rec)
            self.rec = None
        if self.app.voice.id == "rec":
            self.app.voice.stop()
        voice.remove(self.wav)
        if not keep:
            voice.remove(self.ogg)

    def key(self, k):
        if k in ("select", "5"):
            if self.state == "rec":
                self.finish()
            else:
                self.send()
        elif k == "0":
            self.listen()

    def paint(self, g, w, h):
        g.clear(PLAY_BG)
        g.rectangle((0, 0, w, self.HEADER_H), fill=HEAD)
        cx = w / 2
        cy = self.HEADER_H + 70
        now = self.app.voice.look("rec")
        secs = self.ms / 1000
        keys = tr(u"Centre: stop   Exit: cancel")
        if self.state == "rec":
            head = tr(u"Recording")
            r = 46 + min(self.peak, 32767) * 14 / 32768     # follows your voice
            g.ellipse((cx - r, cy - r, cx + r, cy + r), fill=0x5A2A33)
            g.ellipse((cx - 44, cy - 44, cx + 44, cy + 44), fill=0xE5464B)
            rrect(g, cx - 8, cy - 24, cx + 8, cy + 6, 8, WHITE)
            g.rectangle((cx - 14, cy + 10, cx + 14, cy + 13), fill=WHITE)
            g.rectangle((cx - 2, cy + 13, cx + 2, cy + 20), fill=WHITE)
            g.rectangle((cx - 9, cy + 20, cx + 9, cy + 23), fill=WHITE)
        else:
            head = tr(u"Voice message to %s") % to_u(self.app.client.short_name(self.chat))
            g.ellipse((cx - 44, cy - 44, cx + 44, cy + 44), fill=BLUE)
            if now is not None and now[0] == "play":
                g.rectangle((cx - 14, cy - 18, cx - 4, cy + 18), fill=WHITE)
                g.rectangle((cx + 4, cy - 18, cx + 14, cy + 18), fill=WHITE)
            else:
                g.polygon([(cx - 10, cy - 20), (cx + 20, cy), (cx - 10, cy + 20)], fill=WHITE)
            keys = tr(u"Centre: send   0: listen")
            if self.state == "send":
                keys = tr(u"Preparing...")
            by = cy + 96
            rrect(g, 20, by, w - 20, by + 5, 2, 0x3A4A5A)
            if now is not None and secs:
                rrect(g, 20, by, 20 + (w - 40) * min(now[1], secs) / secs, by + 5, 2, 0x5EB5F7)
        g.text((12, 30), fit(g, head, "title", w - 24), fill=WHITE, font=font("title"))
        t = u"%d:%02d" % (secs / 60, secs % 60)
        if now is not None:
            t = u"%d:%02d / " % (now[1] / 60, now[1] % 60) + t
        g.text(((w - width(g, t, "title")) / 2, cy + 82), t, fill=WHITE, font=font("title"))
        y = h - 12
        if self.state == "review":
            t = tr(u"Exit: discard")
            g.text(((w - width(g, t, "small")) / 2, y), t, fill=0x8CA2B5, font=font("small"))
            y = y - 18
        keys = fit(g, keys, "small", w - 8)
        g.text(((w - width(g, keys, "small")) / 2, y), keys, fill=0x8CA2B5, font=font("small"))


# ---------------------------------------------------------------- call test

AUDIO_FACTORY = None     # tests put a fake CallAudio class here


class CallTestView(CanvasView):
    """Step 1 of Telegram calls: live microphone -> earpiece loopback with a
    delay, showing whether the phone keeps up (rates, gaps, errors)."""

    def __init__(self, app):
        CanvasView.__init__(self, app)
        self.running = 0
        self.stats = None
        self.prev = None
        self.rate_in = 0
        self.rate_out = 0
        self.ticks = 0
        self.error = u""
        self.lines = []          # extra result lines (benchmarks)
        self.ca = None

    def key(self, k):
        if k in ("select", "5"):
            self.toggle()

    def toggle(self):
        try:
            import tgcall
        except:
            self.error = u"tgcall module missing"
            self.draw()
            return
        if self.running:
            tgcall.stop()
            self.running = 0
            self.app.log("call test: stopped")
        else:
            try:
                tgcall.start(16000, 500, 70)
                self.running = 1
                self.prev = None
                self.app.log("call test: started 16 kHz, 500 ms delay")
                self.tick()
            except:
                import sys
                self.error = to_u(str(sys.exc_info()[1]))
        self.draw()

    def stop(self):
        if self.ca is not None:
            try:
                self.ca.stop()
            except:
                pass
            self.ca = None
        if self.running:
            try:
                import tgcall
                tgcall.stop()
            except:
                pass
            self.running = 0

    def voip_test(self):
        self.helper_test(u"tgvoiptest.exe", "retrotele_audiotest_voip.txt", u"VoIP")

    def echo_call_audio(self):
        """tgcallaudio.exe (VoIP + Opus) with every packet it sends sent
        straight back to it, for 20 s."""
        self.stop()
        try:
            if AUDIO_FACTORY is not None:
                ca = AUDIO_FACTORY()
            else:
                import callaudio
                ca = callaudio.CallAudio()
            self.ca = ca
            self.ca_echoed = 0
            self.ca_ticks = 0
            self.ca_last = 0
            for d in ["E:\\", "C:\\Data\\"]:
                try:
                    os.remove(d + "retrotele_callaudio.txt")
                except:
                    pass
            ca.start(self.echo_packet, 25)
        except:
            import sys
            self.error = u"Call audio failed: " + to_u(str(sys.exc_info()[1]))
            self.ca = None
            self.draw()
            return
        self.lines = [u"Call audio echo: speak for 20 s..."]
        self.draw()
        self.app.net.later(1, self.echo_tick)

    def echo_packet(self, data):
        ca = self.ca
        if ca is not None:
            ca.send(data)
            self.ca_echoed = self.ca_echoed + 1

    def echo_tick(self):
        ca = self.ca
        if ca is None or self.app.view is not self:
            return
        self.ca_ticks = self.ca_ticks + 1
        out = [u"Call audio echo (%d s)" % self.ca_ticks]
        out.append(u"Helper packets %d (%d/s), echoed %d" % (ca.rx, ca.rx - self.ca_last,
                   self.ca_echoed))
        self.ca_last = ca.rx
        if ca.errors:
            out.append(u"Errors %d: %s" % (ca.errors, ca.last_error))
        text = ""
        for p in ["E:\\retrotele_callaudio.txt", "C:\\Data\\retrotele_callaudio.txt"]:
            try:
                f = open(p, "rb")
                text = f.read()
                f.close()
                break
            except:
                pass
        last = ""
        for r in text.strip().split("\n"):
            if r[:2] == "t ":
                last = r
        if last:
            out.append(to_u(last[:200]))
        self.lines = out
        self.draw()
        if self.ca_ticks < 20:
            self.app.net.later(1, self.echo_tick)
        else:
            try:
                ca.stop()
            except:
                pass
            self.ca = None
            self.lines = out + [u"Done. Details are in the log."]
            self.draw()
            self.app.log("call audio echo: python rx %d, echoed %d, errors %d %s" %
                         (ca.rx, self.ca_echoed, ca.errors, ca.last_error))
            self.app.log("call audio echo helper log:\n" + text)

    def helper_test(self, exe=u"tgaudiotest.exe", fname="retrotele_audiotest.txt",
                    label=u"Helper"):
        """The same echo test run by tgaudiotest.exe, which has MultimediaDD
        (RetroTele-audiotest.sis, unlocked phones). Its numbers are read
        from the file it writes."""
        self.stop()
        try:
            self.helper_file = fname
            self.helper_label = label
            for d in ["E:\\", "C:\\Data\\"]:
                try:
                    os.remove(d + fname)
                except:
                    pass
            e32.start_exe(exe, u"20")
        except:
            import sys
            self.error = u"Helper not installed: " + to_u(str(sys.exc_info()[1]))
            self.draw()
            return
        self.lines = [label + u" echo test: speak for 20 s..."]
        self.helper_ticks = 0
        self.draw()
        self.app.net.later(1, self.helper_tick)

    def helper_tick(self):
        if self.app.view is not self:
            return
        self.helper_ticks = self.helper_ticks + 1
        text = ""
        for p in ["E:\\" + self.helper_file, "C:\\Data\\" + self.helper_file]:
            try:
                f = open(p, "rb")
                text = f.read()
                f.close()
                break
            except:
                pass
        rows = text.strip().split("\n")
        last = ""
        for r in rows:
            if r[:2] == "t ":
                last = r
        out = [self.helper_label + u" echo test (%d s)" % self.helper_ticks]
        if last:
            parts = last.split(" ")
            d = {}
            i = 0
            while i + 1 < len(parts):
                d[parts[i]] = parts[i + 1]
                i = i + 2
            out.append(u"Recorded %s B, played %s B" % (d.get("rec", d.get("up_bytes", "?")),
                       d.get("play", d.get("down_bytes", "?"))))
            out.append(u"Gaps %s, write errors %s, last %s" % (d.get("gaps", "?"),
                       d.get("werr", "?"), d.get("last", "?")))
            out.append(u"Levels: mic %s, speaker %s; route %s" % (d.get("in", "?"),
                       d.get("out", "?"), d.get("route", "?")))
        self.lines = out
        self.draw()
        if text.find(" end") < 0 and self.helper_ticks < 40:
            self.app.net.later(1, self.helper_tick)
        else:
            self.app.log("helper echo test result:\n" + text)

    def opus_test(self):
        """Can the phone compress voice fast enough? Times Opus encode+decode
        of 20 ms frames (16 kHz mono, 16 kbit/s, VoIP mode)."""
        try:
            import tgcall
        except:
            self.error = u"tgcall module missing"
            self.draw()
            return
        self.stop()
        self.lines = [u"Opus test running (about a minute)..."]
        self.draw()
        try:
            e32.ao_yield()
        except:
            pass
        out = []
        try:
            rc, ms = tgcall.opus_selftest()
            self.app.log("opus selftest rc %d, %d ms" % (rc, ms))
            if rc == 0:
                out.append(u"Self-test OK (%.1f s)" % (ms / 1000.0))
            else:
                out.append(u"Self-test FAILED (%d)" % rc)
            best = None
            for cx in (0, 2, 5):
                rc, enc, dec, wall = tgcall.opus_bench(16000, cx, 16000, 100)
                self.app.log("opus bench cx %d: rc %d enc %d us dec %d us wall %d ms" %
                             (cx, rc, enc, dec, wall))
                if rc != 0:
                    out.append(u"Effort %d: failed (%d)" % (cx, rc))
                    continue
                per = (wall * 1000) / 100      # wall clock per frame (us)
                out.append(u"Effort %d: %.1f ms per 20 ms frame" % (cx, per / 1000.0))
                if best is None or per < best:
                    best = per
            if best is not None:
                if best < 10000:
                    out.append(u"Verdict: fast enough for calls")
                elif best < 20000:
                    out.append(u"Verdict: just fits, no headroom")
                else:
                    out.append(u"Verdict: too slow for live calls")
        except:
            import sys
            out.append(u"Error: " + to_u(str(sys.exc_info()[1])))
            self.app.log("opus test error: " + str(sys.exc_info()[1]))
        self.lines = out
        self.draw()

    def tick(self):
        if not self.running or self.app.view is not self:
            return
        try:
            import tgcall
            st = tgcall.stats()
        except:
            st = None
        if st is not None:
            if self.prev is not None:
                self.rate_in = st[1] - self.prev[1]
                self.rate_out = st[2] - self.prev[2]
            self.prev = st
            self.stats = st
            self.ticks = self.ticks + 1
            self.app.log("call test: state %d rec %d play %d bufs %d gaps %d rerr %d "
                         "werr %d last %d first_rec %dms first_play %dms fifo %d peak %d "
                         "mic %d spk %d route %d in %d B/s out %d B/s" %
                         (tuple(st[:15]) + (self.rate_in, self.rate_out)))
        self.draw()
        self.app.net.later(1, self.tick)

    def paint(self, g, w, h):
        g.clear(PAPER)
        H = self.HEADER_H
        g.rectangle((0, 0, w, H), fill=HEAD)
        g.text((12, 30), u"Call test", fill=WHITE, font=font("title"))
        y = H + 22
        if not self.running and self.stats is None and not self.lines:
            intro = [u"Echo test: first a short beep, then you hear yourself half a "
                     u"second later, the way a call would.",
                     u"Centre key: start / stop. Options: Opus speed test, helper test."]
            for t in intro:
                for l in wrap(g, t, "text", w - 24, 6):
                    g.text((12, y), l, fill=TEXT, font=font("text"))
                    y = y + 19
        st = self.stats
        if st is not None:
            states = {0: u"opening audio...", 1: u"running", 2: u"stopped", 3: u"failed"}
            rows = [(u"Status", states.get(st[0], u"?")),
                    (u"Recording", u"%d B/s (want 32000)" % self.rate_in),
                    (u"Playing", u"%d B/s" % self.rate_out),
                    (u"Gaps", u"%d" % st[4]),
                    (u"Errors", u"read %d, write %d, last %d" % (st[5], st[6], st[7])),
                    (u"Start", u"mic %d ms, speaker %d ms" % (st[8], st[9]))]
            if len(st) >= 15:
                route = u"loudspeaker"
                if st[14] != 1:
                    route = u"default (%d)" % st[14]
                rows.append((u"Levels", u"mic %d, speaker %d" % (st[12], st[13])))
                rows.append((u"Output", route))
            for label, value in rows:
                g.text((12, y), label, fill=GREY, font=font("small"))
                g.text((90, y), value, fill=TEXT, font=font("small"))
                y = y + 17
            peak = st[11]
            if len(st) >= 15:
                peak = st[12]
            lvl = min(peak * (w - 24) / 32767, w - 24)
            rrect(g, 12, y, w - 12, y + 8, 3, LINE)
            rrect(g, 12, y, 12 + lvl, y + 8, 3, GREEN)
            y = y + 22
        for l in self.lines:
            g.text((12, y), l, fill=TEXT, font=font("small"))
            y = y + 17
        if self.error:
            g.text((12, h - 10), fit(g, self.error, "small", w - 24), fill=0xC0392B,
                   font=font("small"))


# ---------------------------------------------------------------- profile

class ProfileView(CanvasView):
    """Chat info: big photo, name, status, then label/value rows."""
    PHOTO = 84

    def __init__(self, app, key):
        CanvasView.__init__(self, app)
        self.key_ = key
        self.full = None
        self.scroll = 0
        self.total = 0

    def key(self, k):
        if k in ("up", "2"):
            self.scroll = max(self.scroll - 40, 0)
        elif k in ("down", "8"):
            self.scroll = self.scroll + 40
        elif k in ("select", "5", "left"):
            self.app.back_to_chat()
            return
        self.draw()

    def rows(self):
        cl = self.app.client
        key = self.key_
        p = cl.peer(key)
        out = []
        if p.get("phone"):
            out.append((tr(u"Mobile"), u"+" + to_u(p["phone"])))
        if p.get("username"):
            if key[0] == "u":
                out.append((tr(u"Username"), u"@" + to_u(p["username"])))
            else:
                out.append((tr(u"Link"), u"t.me/" + to_u(p["username"])))
        about = u""
        if self.full is not None:
            about = to_u(self.full.get("about", u""))
        if about:
            if key[0] == "u":
                out.append((tr(u"Bio"), about))
            else:
                out.append((tr(u"Description"), about))
        if key[0] != "u" and p.get("members"):
            label = tr(u"Members")
            if p["kind"] == "channel":
                label = tr(u"Subscribers")
            out.append((label, unicode(str(p["members"]))))
        kinds = {"user": tr(u"Personal chat"), "bot": tr(u"Bot"), "self": tr(u"your cloud storage"),
                 "group": tr(u"Group"), "supergroup": tr(u"Group"), "channel": tr(u"Channel")}
        out.append((tr(u"Type"), kinds.get(p["kind"], u"Chat")))
        d = self.app.dialog_for(key)
        if d is not None:
            if d.get("muted"):
                out.append((tr(u"Notifications"), u"Muted"))
            else:
                out.append((tr(u"Notifications"), u"On"))
        if self.full is None:
            out.append((u"", tr(u"Loading details...")))
        return out

    def paint(self, g, w, h):
        app = self.app
        cl = app.client
        key = self.key_
        g.clear(PAPER)
        H = self.HEADER_H
        # blue top area with the photo and name
        top = H + 8 - self.scroll
        PH = self.PHOTO
        g.rectangle((0, 0, w, top + PH + 58), fill=HEAD)
        info = cl.profile_photo(key)
        img = None
        if info is not None:
            img = app.media.image(info, PH, PH)
        x = (w - PH) / 2
        if img is not None:
            try:
                g.blit(img, target=(x, top), mask=app.avatars.mask(PH))
            except:
                img = None
        if img is None:
            special = None
            if cl.peer(key)["kind"] == "self":
                special = "saved"
            app.avatars.draw(g, key, cl.peer_name(key), cl.peer(key).get("photo"),
                             x, top, PH, special)
        name = fit(g, cl.peer_name(key), "title", w - 20)
        txt(g, (w - width(g, name, "title")) / 2, top + PH + 26, name, WHITE, "title", "h")
        sub = fit(g, cl.status_text(key), "small", w - 20)
        txt(g, (w - width(g, sub, "small")) / 2, top + PH + 46, sub, HEADER_SUB, "small", "h")
        y = top + PH + 66
        for label, value in self.rows():
            lines = wrap(g, value, "text", w - 28, 12)
            if label:
                g.text((14, y + 14), label, fill=BLUE, font=font("small"))
                y = y + 16
            for l in lines:
                txt(g, 14, y + 16, l, TEXT, "text", "w")
                y = y + 19
            y = y + 6
            g.line((14, y, w - 14, y), outline=LINE)
            y = y + 6
        self.total = y + self.scroll
        if self.scroll > 0 and y < h - 20:
            self.scroll = max(self.total - h + 20, 0)
        # fixed header bar
        g.rectangle((0, 0, w, H), fill=HEAD)
        lx = 12
        if TOUCH[0]:
            back_arrow(g, 14, H / 2, WHITE)
            self.hit(0, 0, 44, H, self.go_back)
            lx = 44
        g.text((lx, H / 2 + 7), tr(u"Info"), fill=WHITE, font=font("title"))

    def scroll_by(self, d):
        old = self.scroll
        self.scroll = int(max(0, min(self.scroll + d, max(self.total - self.size()[1] + 20, 0))))
        return self.scroll != old


# ---------------------------------------------------------------- settings (touch)


class SettingsView(CanvasView):
    """Touch phones: Settings as grouped rows with the current value under each
    title, a switch where it is on/off, and a short grey note under a group.
    items: ("h", heading) | ("r", title, value, index) | ("s", title, on, index) | ("n", note)."""
    ROW = 58

    def __init__(self, app, items):
        CanvasView.__init__(self, app)
        self.items = items
        self.scroll = 0
        self.total = 0

    def key(self, k):
        if k in ("up", "2"):
            self.scroll = max(self.scroll - 40, 0)
        elif k in ("down", "8"):
            self.scroll = self.scroll + 40
        elif k in ("left", "select", "5"):
            self.app.close_settings()
            return
        self.draw()

    def paint(self, g, w, h):
        g.clear(WHITE)
        H = self.HEADER_H
        y = H - self.scroll
        for it in self.items:
            kind = it[0]
            if kind == "h":
                y = y + 8
                txt(g, 16, y + 20, it[1], BLUE, "smallb", "w")
                y = y + 26
            elif kind == "n":
                lines = wrap(g, it[1], "small", w - 32, 4)
                y = y + 4
                for l in lines:
                    g.text((16, y + 14), l, fill=GREY, font=font("small"))
                    y = y + 16
                y = y + 8
            else:
                RH = self.ROW
                if y + RH > H and y < h:
                    if self.pressed(("set", it[3])):
                        g.rectangle((0, y, w, y + RH), fill=0xE9EEF3)
                    if kind == "s" or not it[2]:
                        ty = y + RH / 2 + 6
                    else:
                        ty = y + 24
                    right = 16
                    if kind == "s":
                        tx = w - 16 - 44
                        col = 0xC8CDD2
                        kx = tx + 3
                        if it[2]:
                            col = BLUE
                            kx = tx + 23
                        rrect(g, tx, y + RH / 2 - 12, tx + 44, y + RH / 2 + 12, 12, col)
                        g.ellipse((kx, y + RH / 2 - 9, kx + 18, y + RH / 2 + 9), fill=WHITE)
                        right = 70
                    txt(g, 16, ty, fit(g, it[1], "name", w - 16 - right), TEXT, "name", "w")
                    if kind == "r" and it[2]:
                        txt(g, 16, y + 43, fit(g, it[2], "small", w - 32), GREY, "small", "w")
                    g.line((16, y + RH - 1, w, y + RH - 1), outline=LINE)
                    self.hit(0, max(y, H), w, min(y + RH, h), ("set", it[3]))
                y = y + RH
        self.total = y + self.scroll + 10
        self.header(g, w, tr(u"Settings"), None)

    def scroll_by(self, d):
        old = self.scroll
        self.scroll = int(max(0, min(self.scroll + d, max(self.total - self.size()[1], 0))))
        return self.scroll != old

    def touch_act(self, a):
        if a[0] == "set":
            self.app.settings_tap(a[1])


# ---------------------------------------------------------------- connection

class ConnectionView(CanvasView):
    """Which network RetroTele uses; the rows and what they do are in the app."""
    ROW_H = 40

    def __init__(self, app):
        CanvasView.__init__(self, app)
        self.sel = 0
        self.rows = app.connection_rows()

    def key(self, k):
        n = len(self.rows)
        if k in ("up", "2"):
            self.sel = (self.sel + n - 1) % n
        elif k in ("down", "8"):
            self.sel = (self.sel + 1) % n
        elif k in ("select", "5"):
            self.choose()
            return
        self.draw()

    def choose(self):
        self.app.connection_pick(self.sel)
        self.rows = self.app.connection_rows()
        self.draw()

    def paint(self, g, w, h):
        g.clear(PAPER)
        y = self.HEADER_H + 3
        for i in range(len(self.rows)):
            c1, c2 = TEXT, GREY
            if i == self.sel:
                if DARK:
                    rrect(g, 5, y + 1, w - 5, y + self.ROW_H - 1, 9, SEL)
                else:
                    g.rectangle((0, y, w, y + self.ROW_H), fill=SEL)
                c1, c2 = ON_SEL, SEL_SUB
            txt(g, 12, y + 17, fit(g, self.rows[i][0], "text", w - 24), c1, "text", "w")
            txt(g, 12, y + 33, fit(g, self.rows[i][1], "small", w - 24), c2, "small", "w")
            y = y + self.ROW_H
            if not DARK:
                g.line((0, y, w, y), outline=LINE)
        self.header(g, w, tr(u"Connection"), u"")
        self.toast(g, w, h)


# ---------------------------------------------------------------- Telegram call

CALL_BG = 0x16283F
CALL_TOP = 0x1E3A5F


class CallView(CanvasView):
    """Call screen (240x~290). Top: contact circle, name, state and timer. In the middle the
    notes (video state, peer video that cannot be shown). Below, big buttons laid out like the
    phone keypad:
        [1 Mic] [2 Sound] [3 End]
        [4 Video]         [6 Camera]
    While our video is on, the picture of our camera (mirrored for the front camera) sits in
    the top right corner. Softkeys: left = Options menu, right = Hang up (also 3 and OK)."""
    BTN = 0x2A4A73
    BTN_DIM = 0x20344D
    BTN_ON = 0x2E9E48
    RED = 0xD32F2F
    AMBER = 0xFFC46B

    def __init__(self, app):
        CanvasView.__init__(self, app)
        self.full = 1          # the peer's picture fills the screen (8 shows the buttons)

    def live(self):
        cs = self.app.client.cs
        return (cs is not None and cs["state"] == "connected" and
                self.app.call_audio is not None)

    def key(self, k):
        if k == "8":
            self.full = not self.full
            self.app.redraw()
        elif k == "select" or k == "5":
            self.app.call_primary()
        elif k == "1" and self.live():
            self.app.call_toggle_mute()
        elif k == "2" and self.live():
            self.app.call_cycle_route()
        elif k == "3" and self.live():
            self.app.call_hangup()
        elif k == "4" and self.live() and self.app.call_video_ok():
            self.app.call_toggle_video()
        elif k == "6" and self.live() and self.app.call_video_on():
            self.app.call_switch_camera()
        elif k == "7" and self.live() and self.app.call_video_on():
            self.app.call_toggle_self()

    def elapsed(self):
        cs = self.app.client.cs
        if cs is None or not cs["start"]:
            return u"00:00"
        n = int(time.time() - cs["start"])
        if n < 0:
            n = 0
        return u"%02d:%02d" % (n / 60, n % 60)

    def state_text(self, cs):
        st = cs["state"]
        if st == "incoming":
            if cs.get("aa_left", 0) > 0:
                return tr(u"Auto-answering in %d s") % cs["aa_left"]
            return tr(u"Incoming Telegram call")
        if st == "ringing":
            return tr(u"Ringing...")
        if st == "calling" or st == "keys":
            return tr(u"Connecting...")
        if st == "connected":
            a = self.app.audio_state
            if a == "connected":
                return tr(u"Connected") + u" " + self.elapsed()
            if a == "reconnecting":
                return tr(u"Reconnecting...")
            if a == "failed" or a == "ended":
                return tr(u"Audio failed")
            return tr(u"Connecting audio...")
        return to_u(cs["text"])

    def button(self, g, x1, y1, x2, y2, label, main, col, dim=0):
        """Two lines: small function label with its key, then the state in the middle font."""
        if TOUCH[0] and label[:1] == u"[" and label.find(u"]") > 0:
            whole = label
            k = label[1:label.find(u"]")]
            label = label[label.find(u"]") + 1:].strip()
            if k == u"OK" or k.find(u"OK") == 0:
                a = "select"
            elif k == u"Right key" or whole == tr(u"[Right key]"):   # also translated
                a = self.go_back
            else:
                a = k.encode("utf-8")
            if not dim:
                self.hit(x1, y1, x2, y2, a)
                if self.pressed(a):
                    col = 0x3A5B85
            if not label:
                label = u" "
        rrect(g, x1, y1, x2, y2, 10, col)
        bw = x2 - x1 - 6
        lab = fit(g, label, "small", bw)
        fg = HEADER_SUB
        if dim:
            fg = GREY_LIGHT
        g.text((x1 + (x2 - x1 - width(g, lab, "small")) / 2, y1 + 15), lab, fill=fg,
               font=font("small"))
        m = fit(g, main, "name", bw)
        fg = WHITE
        if dim:
            fg = GREY_LIGHT
        g.text((x1 + (x2 - x1 - width(g, m, "name")) / 2, y2 - 9), m, fill=fg,
               font=font("name"))

    def paint_selfview(self, g, x1, y1, tw, th):
        """Our camera picture (decimated by the helper, mirrored for the front camera)."""
        cv = self.app.call_video
        f = None
        if cv is not None:
            sb = getattr(cv, "set_self_box", None)
            if sb is not None:
                sb((tw, th))
            f = cv.frame()
        g.rectangle((x1 - 1, y1 - 1, x1 + tw + 1, y1 + th + 1), outline=WHITE)
        if f is None:
            g.rectangle((x1, y1, x1 + tw, y1 + th), fill=0x0F1A2A)
            l = tr(u"Camera starting...")
            if cv is not None and not cv.active():
                l = tr(u"No picture")
            elif cv is not None and not getattr(cv, "show_self", 1):
                l = u"[7] " + tr(u"show me")
            l = fit(g, l, "small", tw - 6)
            g.text((x1 + (tw - width(g, l, "small")) / 2, y1 + th / 2 + 4), l,
                   fill=GREY_LIGHT, font=font("small"))
            return
        img, iw, ih = f
        try:
            if iw == tw and ih == th:
                g.blit(img, target=(x1, y1))           # rendered at this size by tgvdisp
            else:
                g.blit(img, target=(x1, y1, x1 + tw, y1 + th), scale=1)
        except:
            pass

    def notes(self, g, key, live):
        """Short lines about video that go under the state (list of unicode strings)."""
        app = self.app
        out = []
        cs = app.client.cs
        if cs is not None and cs.get("auto"):
            out.append(tr(u"Auto-answered"))
        if not live:
            return out
        if app.call_video_failed():
            out.append(app.call_video_text())
        if app.call_peer_asked():
            out.append(tr(u"%s asks you to turn video on (press 4)") % to_u(app.client.short_name(key)))
        if app.call_peer_video():
            ps = app.call_peer_status()
            if not ps or app.call_peer_failed():
                out.append(tr(u"%s's video is on (cannot be shown on this phone)") %
                           to_u(app.client.short_name(key)))
            if ps:
                out.append(ps)
        return out

    def paint_buttons(self, g, w, bt, vid, row2):
        app = self.app
        bw = (w - 20 - 12) / 3
        muted = app.call_muted()
        r = app.call_route()
        if muted:
            mc = self.RED
            ml = tr(u"Muted")
        else:
            mc = self.BTN
            ml = tr(u"On")
        f = getattr(self.app, "call_route_name", None)
        if f is not None:
            rl = f()
        elif r == 0:
            rl = tr(u"Earpiece")
        elif r == 2:
            rl = tr(u"Auto")
        else:
            rl = tr(u"Speaker")
        self.button(g, 10, bt, 10 + bw, bt + 46, u"[1] " + tr(u"Mic"), ml, mc)
        self.button(g, 16 + bw, bt, 16 + 2 * bw, bt + 46, u"[2] " + tr(u"Sound"), rl, self.BTN)
        self.button(g, 22 + 2 * bw, bt, w - 10, bt + 46, u"[3] " + tr(u"Call"), tr(u"End"), self.RED)
        if row2:
            y2 = bt + 52
            hw = (w - 26) / 2
            if vid:
                self.button(g, 10, y2, 10 + hw, y2 + 40, u"[4] " + tr(u"Video"), tr(u"On"), self.BTN_ON)
                cam = tr(u"Front")
                if app.call_video_cam() == 0:
                    cam = tr(u"Rear")
                self.button(g, w - 10 - hw, y2, w - 10, y2 + 40, u"[6] " + tr(u"Camera"), cam, self.BTN)
            else:
                self.button(g, 10, y2, 10 + hw, y2 + 40, u"[4] " + tr(u"Video"), tr(u"Off"), self.BTN)
                self.button(g, w - 10 - hw, y2, w - 10, y2 + 40, u"[6] " + tr(u"Camera"), u"-",
                            self.BTN_DIM, 1)

    def paint_peer(self, g, w, h, pf, status, name):
        """The peer's picture (fit, centred) with our own picture in the corner. Full screen:
        only a thin name/time bar on top and a hint line; otherwise the buttons stay below."""
        app = self.app
        vid = app.call_video_on()
        row2 = app.call_video_ok()
        top = h - 20
        if not self.full:
            top = h - 22 - 46 - 6 - 40
        if not row2:
            top = top + 46
        g.rectangle((0, 0, w, 20), fill=CALL_TOP)
        nm = fit(g, name, "name", w - 110)
        txt(g, 6, 15, nm, WHITE, "name", "b")
        sl = fit(g, status, "small", 100)
        g.text((w - 6 - width(g, sl, "small"), 14), sl, fill=HEADER_SUB, font=font("small"))
        ay = 20
        ah = top - ay
        g.rectangle((0, ay, w, ay + ah), fill=0x000000)
        img, iw, ih = pf
        cv = app.call_video
        pb = getattr(cv, "set_peer_box", None)
        if pb is not None:
            pb((w, ah))
        if iw <= w and ih <= ah and (iw >= w - 2 or ih >= ah - 2):
            # already rendered at the shown size (tgvdisp flag 8): plain blit, centred
            tw = iw
            th = ih
        else:
            tw = w
            th = tw * ih / iw
            if th > ah:
                th = ah
                tw = th * iw / ih
        x1 = (w - tw) / 2
        y1 = ay + (ah - th) / 2
        try:
            if tw == iw and th == ih:
                g.blit(img, target=(x1, y1))
            else:
                g.blit(img, target=(x1, y1, x1 + tw, y1 + th), scale=1)
        except:
            pass
        if vid:
            pw = 72
            ph = 54
            self.paint_selfview(g, w - pw - 6, ay + ah - ph - 6, pw, ph)
        if not self.full:
            self.paint_buttons(g, w, top + 4, vid, row2)
        hint = tr(u"8: show buttons") + u"    " + tr(u"Right: End call")
        if not self.full:
            hint = tr(u"8: full screen") + u"    " + tr(u"Right: End call")
        if self.full:
            g.rectangle((0, h - 20, w, h), fill=CALL_BG)
            hint = fit(g, hint, "small", w - 10)
            g.text(((w - width(g, hint, "small")) / 2, h - 6), hint, fill=GREY_LIGHT,
                   font=font("small"))
        else:
            hint = fit(g, hint, "small", w - 10)
            g.text(((w - width(g, hint, "small")) / 2, h - 6), hint, fill=GREY_LIGHT,
                   font=font("small"))

    def paint(self, g, w, h):
        app = self.app
        cl = app.client
        cs = cl.cs
        g.clear(CALL_BG)
        if cs is None:
            return
        st = cs["state"]
        key = cs["key"]
        live = self.live()
        if live:
            pf = app.call_peer_frame()
            if pf is not None and app.call_peer_video():
                self.paint_peer(g, w, h, pf, self.state_text(cs), cl.peer_name(key))
                return
        vid = live and app.call_video_on()
        name = cl.peer_name(key)
        status = self.state_text(cs)
        # ---- buttons first (they decide how much room the top part has)
        row2 = 0
        top = h - 22
        if live:
            row2 = app.call_video_ok()
            if row2:
                top = top - 40
            top = top - 46 - (row2 and 6)
        elif st != "ended":
            top = top - 52
        notes = self.notes(g, key, live)
        # ---- identity
        g.rectangle((0, 0, w, top - 6), fill=CALL_TOP)
        y = 0
        if vid:
            PH = 44
            g.ellipse((10 - 3, 8 - 3, 10 + PH + 3, 8 + PH + 3), fill=BLUE)
            app.avatars.draw(g, key, name, cl.peer(key).get("photo"), 10, 8, PH, None)
            nm = fit(g, name, "title", w - 70)
            txt(g, 62, 26, nm, WHITE, "title", "b")
            sl = fit(g, status, "text", w - 70)
            g.text((62, 47), sl, fill=HEADER_SUB, font=font("text"))
            y = 62
        else:
            PH = 64
            x = (w - PH) / 2
            y0 = 10
            if top < 230:
                PH = 52
            if notes:
                PH = 40
            x = (w - PH) / 2
            g.ellipse((x - 4, y0 - 4, x + PH + 4, y0 + PH + 4), fill=BLUE)
            app.avatars.draw(g, key, name, cl.peer(key).get("photo"), x, y0, PH, None)
            y = y0 + PH + 28
            nm = fit(g, name, "title", w - 20)
            txt(g, (w - width(g, nm, "title")) / 2, y, nm, WHITE, "title", "b")
            y = y + 24
            sl = fit(g, status, "text", w - 16)
            g.text(((w - width(g, sl, "text")) / 2, y), sl, fill=HEADER_SUB, font=font("text"))
            y = y + 6
        if vid:
            # our picture top right, notes and video state to its left
            tw = 112
            th = 84
            self.paint_selfview(g, w - tw - 10, y, tw, th)
            cw = w - tw - 30
            ly = y + 12
            vt = app.call_video_text()
            lines = []
            if vt:
                lines = wrap(g, vt, "small", cw, 3)
            for n in notes:
                if n != vt:
                    lines = lines + wrap(g, n, "small", cw, 4)
            if app.call_video_on():
                lines.append(u"[7] " + tr(u"hide/show my picture"))
            for l in lines[:7]:
                g.text((10, ly), l, fill=GREY_LIGHT, font=font("small"))
                ly = ly + 14
        else:
            if st == "connected" and cs["emoji"] and len(notes) <= (cs.get("auto") and 1 or 0):
                l = tr(u"Key:") + u" " + to_u(cs["emoji"])
                y = y + 14
                g.text(((w - width(g, l, "small")) / 2, y), l, fill=GREY_LIGHT, font=font("small"))
            for note in notes:
                for l in wrap(g, note, "small", w - 20, 2):
                    if y + 14 > top - 8:
                        break
                    y = y + 14
                    g.text(((w - width(g, l, "small")) / 2, y), l, fill=self.note_color(app, note),
                           font=font("small"))
        # ---- buttons
        bt = top
        if live:
            self.paint_buttons(g, w, bt, vid, row2)
        elif st == "incoming":
            hw = (w - 26) / 2
            self.button(g, 10, bt, 10 + hw, bt + 46, u"[OK] ", tr(u"Accept"), self.BTN_ON)
            self.button(g, w - 10 - hw, bt, w - 10, bt + 46, tr(u"[Right key]"), tr(u"Decline"), self.RED)
        elif st != "ended":
            self.button(g, 10, bt, w - 10, bt + 46, tr(u"[OK] or right key"), tr(u"Hang up"), self.RED)
        # ---- bottom line: what the softkeys do
        if app.busy:
            hint = app.busy
        elif st == "incoming":
            hint = tr(u"Left: Options") + u"     " + tr(u"Right: Decline")
        elif st == "ended":
            hint = tr(u"OK: Close")
            if TOUCH[0]:
                hint = tr(u"Tap to close")
                self.hit(0, self.HEADER_H, w, h, "select")
        else:
            hint = tr(u"Left: Options") + u"     " + tr(u"Right: End call")
        hint = fit(g, hint, "small", w - 10)
        g.text(((w - width(g, hint, "small")) / 2, h - 6), hint, fill=GREY_LIGHT,
               font=font("small"))

    def note_color(self, app, note):
        if app.call_video_failed() and note == app.call_video_text():
            return self.AMBER
        return GREY_LIGHT


# ---------------------------------------------------------------- welcome

class QrView(CanvasView):
    """Login QR code (rows from tgqr.make) with a short how-to under it."""
    def __init__(self, app):
        CanvasView.__init__(self, app)
        self.rows = None
        self.msg = tr(u"Getting the code...")

    def set_code(self, rows, msg):
        if rows is not None:
            self.rows = rows
        self.msg = msg
        self.draw()

    def key(self, k):
        if k == "select" or k == "5":
            self.app.login_phone()

    def paint(self, g, w, h):
        g.clear(WHITE)
        cx = w / 2
        t = tr(u"Scan to log in")
        g.text((cx - width(g, t, "big") / 2, 28), t, fill=0x101418, font=font("big"))
        y = 40
        if self.rows is not None:
            n = len(self.rows)
            cell = (min(w, h - 130) - 8) / (n + 2)
            if cell < 1:
                cell = 1
            x0 = cx - (n * cell) / 2
            g.rectangle((x0 - cell, y, x0 + (n + 1) * cell, y + (n + 2) * cell), fill=WHITE)
            for r in range(n):
                row = self.rows[r]
                c = 0
                while c < n:
                    if row[c]:
                        c2 = c
                        while c2 < n and row[c2]:
                            c2 = c2 + 1
                        g.rectangle((x0 + c * cell, y + (r + 1) * cell,
                                     x0 + c2 * cell, y + (r + 2) * cell), fill=0)
                        c = c2
                    else:
                        c = c + 1
            y = y + (n + 2) * cell + 8
        else:
            y = y + 60
        if self.msg:
            g.text((10, y + 12), self.msg, fill=0xCC0000, font=font("small"))
            y = y + 20
        for ll in wrap(g, tr(u"On your other device: Telegram > Settings > Devices > "
                          u"Link Desktop Device, then scan this code."), "small", w - 20, 4):
            if y > h - 8:
                break
            g.text((10, y + 12), ll, fill=0x707579, font=font("small"))
            y = y + 16
        if TOUCH[0]:
            lbl = u"Use phone number instead"
            bw = w - 40
            self.hit(cx - bw / 2, h - 48, cx + bw / 2, h, "select")
            bc = BLUE
            if self.pressed("select"):
                bc = BLUE_DARK
            rrect(g, cx - bw / 2, h - 40, cx + bw / 2, h - 8, 16, bc)
            g.text((cx - width(g, lbl, "name") / 2, h - 19), lbl, fill=WHITE, font=font("name"))


class WelcomeView(CanvasView):
    def __init__(self, app, lines):
        CanvasView.__init__(self, app)
        self.lines = lines

    def key(self, k):
        if k == "select" or k == "5":
            self.app.login_qr()

    def paint(self, g, w, h):
        g.clear(PAPER)
        cx = w / 2
        r = 36
        top = max((h - 250) / 2, 8)
        g.ellipse((cx - r, top, cx + r, top + 2 * r), fill=0x2AABEE)
        plane(g, cx - 2, top + r, 38, WHITE)
        t = u"RetroTele"
        y = top + 2 * r + 38
        g.text((cx - width(g, t, "big") / 2, y), t, fill=TEXT, font=font("big"))
        y = y + 26
        for l in self.lines:
            for ll in wrap(g, l, "text", w - 30, 3):
                if y > h - 64:
                    break
                g.text((cx - width(g, ll, "text") / 2, y), ll, fill=GREY, font=font("text"))
                y = y + 19
        if self.app.busy:
            b = self.app.busy
            g.text((cx - width(g, b, "small") / 2, h - 50), b, fill=BLUE, font=font("small"))
        lbl = tr(u"Start messaging")
        bw = width(g, lbl, "name") + 40
        if TOUCH[0]:
            bw = max(bw, w - 40)
        self.hit(cx - bw / 2, h - 48, cx + bw / 2, h, "select")
        bc = BLUE
        if self.pressed("select"):
            bc = BLUE_DARK
        rrect(g, cx - bw / 2, h - 40, cx + bw / 2, h - 8, 16, bc)
        g.text((cx - width(g, lbl, "name") / 2, h - 19), lbl, fill=WHITE, font=font("name"))
