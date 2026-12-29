# RetroTele S^3: the Symbian Classic interface for the Nokia 808 (Symbian^3 / Belle).
#
# The same app as RetroTele for S60 3rd Edition, but its screens are made of the phone's
# own controls, the way RetroYTM's "Symbian Classic" interface is: lists with the
# phone's theme and finger scrolling, tabs in the status bar, the Options menu, pop-up
# menus and setting lists. Nothing is drawn by hand except the screens that have to be
# pictures: the QR login code, a photo, the call screen and the call test.
#
# The canvas screens of tgui.py only take keys, and the 808 has none, so every action
# here is a row to tap, a pop-up menu or an Options item.
#
# Only the S^3 build ships this file (with edition.py); retrotele.py calls install()
# then. The S60 3rd Edition build is not touched by anything here.
#
# Python 2.2 compatible: no conditional expressions, no sorted/enumerate, no generators.

import os
import appuifw
import e32
from lang import tr
import lang
import tgui

# the drawn screens this file builds on, kept before install() swaps the names in tgui
_DrawnProfile = tgui.ProfileView
_DrawnPlayer = tgui.PlayerView
_DrawnRecord = tgui.RecordView

ICON_FILE = u"retrotele_s3_icons.mif"
# the order of the pictures in the .mif (tools/make_s3_icons.py)
ICON_NAMES = ["user", "group", "channel", "bot", "saved", "archived", "contact", "unread",
              "blank"]

_icons = {"loaded": 0, "set": None}


def icons():
    """{name: appuifw.Icon} from the .mif in \\resource\\apps\\, or None (lists without
    pictures) when the file or the phone's icon support is missing."""
    if _icons["loaded"]:
        return _icons["set"]
    _icons["loaded"] = 1
    path = None
    for d in ["C", "E", "F", "Z"]:
        p = d + u":\\resource\\apps\\" + ICON_FILE
        try:
            if os.path.exists(p):
                path = p
                break
        except:
            pass
    if path is None:
        return None
    try:
        out = {}
        i = 0
        for n in ICON_NAMES:
            out[n] = appuifw.Icon(path, 16384 + 2 * i, 16384 + 2 * i + 1)
            i = i + 1
        _icons["set"] = out
    except:
        _icons["set"] = None
    return _icons["set"]


# ---------------------------------------------------------------- text for the lists

def to_u(s):
    return tgui.to_u(s)


# emoji the phone's font can't draw are left out of list text; a message of emoji only
# says their names (reactions use the same names)
EMOJI_NAMES = {
    0x1f44d: u"Like", 0x1f44e: u"Dislike", 0x2764: u"Heart", 0x1f525: u"Fire",
    0x1f970: u"In love", 0x1f44f: u"Clap", 0x1f601: u"Grin", 0x1f914: u"Thinking",
    0x1f92f: u"Mind blown", 0x1f631: u"Scream", 0x1f92c: u"Swearing", 0x1f622: u"Crying",
    0x1f60d: u"Heart eyes", 0x1f929: u"Star-struck", 0x1f62e: u"Wow", 0x1f621: u"Angry",
    0x1f605: u"Sweat smile", 0x1f923: u"Laughing", 0x1f972: u"Smile with tear",
    0x1f917: u"Hug", 0x1f4a9: u"Poo", 0x1f389: u"Party", 0x1f64f: u"Thanks",
    0x1f44c: u"OK", 0x1f54a: u"Dove", 0x1f921: u"Clown", 0x1f971: u"Yawn",
    0x1f974: u"Woozy", 0x1f610: u"Neutral", 0x1f353: u"Strawberry", 0x1f37e: u"Champagne",
    0x1f48b: u"Kiss", 0x1f608: u"Devil", 0x1f634: u"Sleeping", 0x1f62d: u"Sobbing",
    0x1f913: u"Nerd", 0x1f47b: u"Ghost", 0x1f440: u"Eyes", 0x1f383: u"Pumpkin",
    0x1f648: u"See no evil", 0x1f607: u"Angel", 0x1f628: u"Fearful", 0x1f91d: u"Handshake",
    0x270d: u"Writing", 0x1fae1: u"Salute", 0x1f385: u"Santa", 0x1f384: u"Christmas tree",
    0x2603: u"Snowman", 0x1f485: u"Nail polish", 0x1f92a: u"Zany", 0x1f5ff: u"Moai",
    0x1f192: u"Cool", 0x1f498: u"Cupid", 0x1f649: u"Hear no evil", 0x1f984: u"Unicorn",
    0x1f618: u"Blowing a kiss", 0x1f48a: u"Pill", 0x1f64a: u"Speak no evil",
    0x1f60e: u"Sunglasses", 0x1f47e: u"Alien", 0x1f937: u"Shrug", 0x1f602: u"Tears of joy",
    0x1f600: u"Smile", 0x1f642: u"Slight smile", 0x1f60a: u"Blush", 0x1f609: u"Wink",
    0x1f60b: u"Yum", 0x1f61c: u"Tongue out", 0x1f612: u"Unamused", 0x1f644: u"Eye roll",
    0x1f494: u"Broken heart", 0x1f4af: u"Hundred", 0x2705: u"Done", 0x1f680: u"Rocket",
    0x1f4aa: u"Strong", 0x1f64c: u"Raised hands", 0x1f44b: u"Wave", 0x1f973: u"Party face",
    0x1f97a: u"Pleading", 0x1f633: u"Flushed", 0x1f62c: u"Grimace", 0x1f624: u"Huff",
    0x1f61e: u"Disappointed", 0x1f614: u"Pensive", 0x1f60f: u"Smirk", 0x1f643: u"Upside down",
    0x1f496: u"Sparkling heart", 0x1f495: u"Two hearts", 0x1f49c: u"Purple heart",
    0x1f499: u"Blue heart", 0x1f49a: u"Green heart", 0x1f49b: u"Yellow heart",
    0x1f5a4: u"Black heart", 0x1f90d: u"White heart", 0x2b50: u"Star", 0x1f31f: u"Glowing star",
    0x1f381: u"Gift", 0x1f382: u"Cake", 0x1f60c: u"Relieved", 0x1f62a: u"Sleepy",
}


def codepoints(t):
    """[(code point, the characters)] of a unicode string; Python 2.2 keeps an emoji
    as two surrogates."""
    out = []
    i = 0
    n = len(t)
    while i < n:
        o = ord(t[i])
        if 55296 <= o <= 56319 and i + 1 < n:
            lo = ord(t[i + 1])
            if 56320 <= lo <= 57343:
                out.append((65536 + (o - 55296) * 1024 + (lo - 56320), t[i:i + 2]))
                i = i + 2
                continue
        out.append((o, t[i]))
        i = i + 1
    return out


def emoji_name(s):
    """The name of the first emoji in s (UTF-8 or unicode), or u""."""
    for cp, ch in codepoints(to_u(s)):
        n = EMOJI_NAMES.get(cp)
        if n:
            return tr(n)
    return u""


def clean(text, limit=0):
    """One line of text for a list row: line breaks become spaces, and emoji the phone
    can't draw are left out (their names stand in when nothing else is left)."""
    t = to_u(text)
    if not t:
        return u""
    out = []
    names = []
    for cp, ch in codepoints(t):
        if cp in (10, 13, 0x2029, 0x2028, 9):
            out.append(u" ")
        elif cp == 0xfe0f or cp == 0x200d or 0x1f3fb <= cp <= 0x1f3ff or 0xe0000 <= cp <= 0xe007f:
            continue
        elif cp > 0xffff or (0x2190 <= cp <= 0x2bff and not lang.font_has(ch)):
            n = EMOJI_NAMES.get(cp)
            if n:
                names.append(tr(n))
            continue
        elif 0xe000 <= cp <= 0xf8ff:
            continue          # private use: never a letter on the phone
        else:
            out.append(ch)
    s = u"".join(out)
    while s.find(u"  ") >= 0:
        s = s.replace(u"  ", u" ")
    s = s.strip()
    if not s and names:
        s = u"(" + u", ".join(names[:4]) + u")"
    elif not s and t.strip():
        s = u"(" + tr(u"Emoji") + u")"
    if limit and len(s) > limit:
        s = s[:limit - 1] + u"\u2026"
    return s


def mmss(s):
    s = int(s)
    return u"%d:%02d" % (s / 60, s % 60)


# ---------------------------------------------------------------- a native list

class NativeList:
    """An appuifw.Listbox that only changes when its rows do, so a redraw never moves
    the list under the finger. Rows are (first line, second line[, icon]); every row
    of one list has the same shape. A list always has a row (Listbox needs one)."""

    def __init__(self, on_tap):
        self.box = None
        self.items = None
        self.shape = None
        self.on_tap = on_tap
        self.set_at = -1            # the row we highlighted last

    def shape_of(self, items):
        r = items[0]
        if type(r) is type(()):
            return len(r)
        return 1

    def fill(self, items, cur=-1):
        if not items:
            items = [(u"", u"")]
        if cur < 0 or cur >= len(items):
            cur = 0
        if _icons["set"] is None and self.shape_of(items) == 3:
            items = no_pictures(items)      # the pictures failed once: lists without them
        shape = self.shape_of(items)
        fresh = 0
        if self.box is None or shape != self.shape:
            try:
                self.box = appuifw.Listbox(items, self.tapped)
            except:
                if shape != 3:
                    raise
                _icons["set"] = None        # this phone takes no pictures from the .mif
                items = no_pictures(items)
                shape = 2
                self.box = appuifw.Listbox(items, self.tapped)
            self.shape = shape
            fresh = 1
            if cur:
                try:
                    self.box.set_list(items, cur)
                except:
                    pass
        elif items != self.items or cur != self.current():
            try:
                self.box.set_list(items, cur)
            except:
                self.box = appuifw.Listbox(items, self.tapped)
                fresh = 1
        self.items = items
        self.set_at = cur
        return fresh

    def current(self):
        if self.box is None:
            return -1
        try:
            return self.box.current()
        except:
            return -1

    def moved(self):
        """1 when the finger (or a key) moved the highlight since we set it."""
        c = self.current()
        return c >= 0 and c != self.set_at

    def tapped(self):
        self.set_at = self.current()
        self.on_tap(self.set_at)


def no_pictures(items):
    out = []
    for r in items:
        out.append((r[0], r[1]))
    return out


def show_body(lst):
    try:
        if appuifw.app.body is not lst.box:
            appuifw.app.body = lst.box
    except:
        appuifw.app.body = lst.box


_tabs = {"on": None}


def set_tabs(labels, cb, active):
    """Tabs in the status bar, set again only when the labels change."""
    key = tuple(labels)
    try:
        if _tabs["on"] != key:
            appuifw.app.set_tabs(labels, cb)
            _tabs["on"] = key
        if labels:
            appuifw.app.activate_tab(active)
    except:
        pass


def no_tabs():
    if _tabs["on"]:
        try:
            appuifw.app.set_tabs([], None)
        except:
            pass
    _tabs["on"] = None


def set_title(t):
    t = clean(t, 40)
    try:
        if appuifw.app.title != t:
            appuifw.app.title = t
    except:
        pass


def busy_title(app, normal):
    """The title of a screen: a short banner first, then what the app is busy with."""
    t = app.toast_text
    if t:
        if t[1]:
            return to_u(t[0]) + u": " + to_u(t[1])
        return to_u(t[0])
    if app.busy:
        return app.busy
    return normal


# ---------------------------------------------------------------- base of the list screens

class ListScreen:
    """What the app expects of a screen (show, draw, key, size) for one made of a list."""

    def __init__(self, app):
        self.app = app
        self.list = NativeList(self.tap)
        self.canvas = None
        self.buf = None

    def show(self):
        no_tabs()
        self.list.box = None
        self.draw()

    def draw(self):
        if self.app.view is not self:
            return
        try:
            self.list.fill(self.rows_now(), self.cur_row())
            show_body(self.list)
            set_title(busy_title(self.app, self.title()))
        except:
            self.app.log("classic %s: %s" % (self.__class__.__name__, tgui_err()))

    def size(self):
        return (360, 520)

    def key(self, k):
        pass

    def title(self):
        return u"RetroTele"

    def rows_now(self):
        return [(u"", u"")]

    def cur_row(self):
        return self.list.current()

    def tap(self, i):
        pass


def tgui_err():
    import sys
    return str(sys.exc_info()[1])


# ---------------------------------------------------------------- chat list

class ChatListView(ListScreen):
    """Tabs (All, your folders, Unread, Personal, Groups, Channels, Contacts) in the
    status bar and the chats as a list with a picture for the kind of chat."""

    def __init__(self, app):
        ListScreen.__init__(self, app)
        self.tab = 0
        self.cur = 0
        self.top = 0
        self.archived = 0
        self.shown = []

    def rows(self):
        if self.archived:
            return self.app.archived_rows()
        return self.app.tab_rows(self.tab)

    def show(self):
        self.list.box = None
        self.draw()

    def show_archived(self):
        self.archived = 1
        self.cur = 0
        self.app.archived_opened()
        self.draw()

    def close_archived(self):
        self.archived = 0
        self.cur = 0
        self.app.archived_closed()
        self.draw()

    def tab_tapped(self, i):
        tabs = self.app.tabs()
        if i < 0 or i >= len(tabs) or i == self.tab:
            return
        self.tab = i
        self.cur = 0
        self.list.box = None        # a new tab starts at its top
        self.app.tab_changed(self.tab)
        self.draw()

    def current(self):
        rows = self.shown
        if self.list.box is not None:
            c = self.list.current()
            if c >= 0:
                self.cur = c
        if 0 <= self.cur < len(rows):
            return rows[self.cur]
        return None

    def key(self, k):
        pass

    def tap(self, i):
        rows = self.shown
        self.cur = i
        if 0 <= i < len(rows):
            if i >= len(rows) - 3:
                self.app.near_end(self.tab)
            self.app.open_row(rows[i])
        self.app.update_list_menu()

    def title(self):
        if self.archived:
            return tr(u"Archived")
        if not self.app.is_online and self.app.client is not None:
            return tr(u"Waiting for network...")
        return tgui_app_name(self.app)

    def row_of(self, r, ic):
        app = self.app
        cl = app.client
        if r.get("archived_row"):
            line1 = tr(u"Archived")
            if r.get("unread"):
                line1 = line1 + u" (%d)" % r["unread"]
            return self.with_icon((line1, clean(r.get("preview", u""))), ic, "archived")
        key = r["key"]
        p = cl.peer(key)
        name = clean(cl.peer_name(key), 60)
        if not name:
            name = u"?"
        if r.get("unread"):
            name = name + u" (%d)" % r["unread"]
        elif r.get("mark"):
            name = name + u" (" + tr(u"unread") + u")"
        parts = []
        if r.get("time"):
            parts.append(to_u(r["time"]))
        sender = clean(r.get("sender", u""), 24)
        prev = clean(r.get("preview", u""), 80)
        if r.get("contact_row"):
            prev = clean(r.get("preview", u""), 80)
        elif sender:
            prev = sender + u": " + prev
        if r.get("muted"):
            parts.append(tr(u"Muted"))
        if prev:
            parts.append(prev)
        line2 = u"  ".join(parts)
        kind = p["kind"]
        icon = "user"
        if r.get("contact_row"):
            icon = "contact"
        elif kind == "self":
            icon = "saved"
        elif kind in ("group", "supergroup"):
            icon = "group"
        elif kind == "channel":
            icon = "channel"
        elif kind == "bot":
            icon = "bot"
        if r.get("unread") and not r.get("muted"):
            icon = icon      # the count in the name says it; the picture stays the kind
        return self.with_icon((name, line2), ic, icon)

    def with_icon(self, row, ic, name):
        if ic is None:
            return row
        return (row[0], row[1], ic.get(name, ic["blank"]))

    def rows_now(self):
        ic = icons()
        rows = self.rows()
        self.shown = rows
        out = []
        for r in rows:
            out.append(self.row_of(r, ic))
        if not out:
            if self.archived:
                msg = tr(u"No archived chats")
            else:
                msg = self.app.empty_text(self.tab)
            out.append(self.with_icon((msg, u""), ic, "blank"))
        return out

    def cur_row(self):
        return self.cur

    def draw(self):
        app = self.app
        if app.view is not self:
            return
        try:
            if self.list.moved():
                self.cur = self.list.current()
            if self.archived:
                no_tabs()
            else:
                labels = []
                badges = []
                try:
                    badges = app.tab_badges()
                except:
                    pass
                i = 0
                for t in app.tabs():
                    label = clean(t[0], 18)
                    if not label:
                        label = tr(u"Folder")
                    if i < len(badges) and badges[i]:
                        label = label + u" (%d)" % badges[i]
                    labels.append(label)
                    i = i + 1
                if self.tab >= len(labels):
                    self.tab = 0
                set_tabs(labels, self.tab_tapped, self.tab)
            rows = self.rows_now()
            if self.cur >= len(rows):
                self.cur = max(len(rows) - 1, 0)
            self.list.fill(rows, self.cur)
            show_body(self.list)
            set_title(busy_title(app, self.title()))
        except:
            app.log("classic chat list: " + tgui_err())


def tgui_app_name(app):
    try:
        import edition
        return edition.APP
    except:
        return u"RetroTele"


# ---------------------------------------------------------------- one chat

class ChatView(ListScreen):
    """The conversation as a list, oldest at the top: one row per message (who and
    when, then the text), "Load older messages" first and "Write message" last.
    Tapping a message opens its menu; a long one is read in full from there."""

    LONG = 44              # longer than this: the menu starts with Read full message

    def __init__(self, app, key):
        ListScreen.__init__(self, app)
        self.key_ = key
        self.sheet = None
        self.sel = -1           # message index; len(messages) = the Write row
        self.edit_lines = 0
        self.map = []           # what each row is: ("older",), ("msg", i), ("write",)
        self.cache = {}

    def messages(self):
        return self.app.chat_messages(self.key_)

    def show(self):
        no_tabs()
        self.list.box = None
        self.draw()

    def sync(self):
        """Takes the highlight the finger moved as the selected message."""
        if not self.list.moved():
            return
        c = self.list.current()
        if 0 <= c < len(self.map):
            r = self.map[c]
            n = len(self.messages())
            if r[0] == "msg":
                self.sel = r[1]
            elif r[0] == "write":
                self.sel = n
            else:
                self.sel = 0
        self.list.set_at = c

    def selected(self):
        self.sync()
        msgs = self.messages()
        if 0 <= self.sel < len(msgs):
            return msgs[self.sel]
        return None

    def at_bottom(self):
        self.sync()
        return self.sel < 0 or self.sel >= len(self.messages())

    def go_to(self, i, end=0):
        self.sel = max(0, min(i, len(self.messages())))

    def scroll_by(self, d):
        return 0

    def open_sheet(self, items, acts):
        """The message menu: the phone's own pop-up."""
        i = appuifw.popup_menu(items)
        if i is not None and 0 <= i < len(acts):
            acts[i]()

    def close_sheet(self):
        self.sheet = None

    def key(self, k):
        pass

    def tap(self, i):
        if not (0 <= i < len(self.map)):
            return
        r = self.map[i]
        msgs = self.messages()
        app = self.app
        if r[0] == "older":
            self.sel = 0
            app.load_older()
            return
        if r[0] == "write":
            self.sel = len(msgs)
            app.compose()
            return
        self.sel = r[1]
        if not (0 <= self.sel < len(msgs)):
            return
        m = msgs[self.sel]
        if (m.get("audio") or {}).get("voice"):
            app.play_voice(m)         # its menu: Options > Selected message
            return
        app.message_menu(m)

    def title(self):
        app = self.app
        name = app.client.peer_name(self.key_)
        if app.topic is not None:
            name = to_u(app.topic.get("title", u"")) + u" - " + to_u(name)
        t = app.client.typing_text(self.key_)
        if t is not None:
            return to_u(t)
        return name

    def header(self, m, prev, group, read_upto):
        """First line: who and when (the day too when it changes), edited, read."""
        app = self.app
        now = app.now()
        who = u""
        if m["out"]:
            who = tr(u"You")
        elif group or m.get("from_key") != self.key_:
            who = clean(m.get("from", u""), 30)
        if not who:
            who = clean(app.client.short_name(self.key_), 30)
        when = app.hhmm(m["date"])
        if prev is None or day_of(prev["date"], app.tz) != day_of(m["date"], app.tz):
            day = tgui.day_label(m["date"], now, app.tz)
            when = to_u(day) + u", " + when
        parts = [who, when]
        if m.get("edited"):
            parts.append(tr(u"edited"))
        if m["out"] and m["id"] > 0 and read_upto:
            if m["id"] <= read_upto:
                parts.append(tr(u"read"))
        return u"  ".join(parts)

    def body(self, m):
        """Second line: reply, forward, media and the text (the list cuts it)."""
        app = self.app
        parts = []
        if m.get("fwd"):
            parts.append(tr(u"Forwarded from %s") % clean(m["fwd"], 24) + u":")
        if m.get("reply_to"):
            q = app.quote_for(self.key_, m["reply_to"])
            parts.append(u"[" + clean(q[0], 20) + u": " + clean(q[1], 24) + u"]")
        au = m.get("audio")
        if au and au.get("voice"):
            look = app.voice_look(au.get("id"))
            d = au.get("duration", 0)
            label = tr(u"Voice message") + u" " + mmss(d)
            if look is not None:
                st, cur, total = look
                if not total:
                    total = d
                if st == "play":
                    label = tr(u"Playing") + u" " + mmss(cur) + u" / " + mmss(total)
                elif st == "load":
                    label = tr(u"Loading...")
                else:
                    label = tr(u"Paused") + u" " + mmss(cur) + u" / " + mmss(total)
            parts.append(label)
        elif m.get("sticker") is not None:
            n = emoji_name(m["sticker"])
            if n:
                parts.append(tr(u"Sticker") + u" (" + n + u")")
            else:
                parts.append(tr(u"Sticker"))
        elif m.get("media"):
            parts.append(u"[" + clean(m["media"], 60) + u"]")
        if m.get("text"):
            parts.append(clean(m["text"], 300))
        rs = m.get("reactions") or []
        if rs:
            n = 0
            mine = 0
            for r in rs:
                n = n + r.get("count", 0)
                if r.get("chosen"):
                    mine = 1
            label = tr(u"%d reactions") % n
            if n == 1:
                label = tr(u"1 reaction")
            if mine:
                label = label + u", " + tr(u"yours")
            parts.append(u"(" + label + u")")
        return u" ".join(parts)

    def long_text(self, m):
        t = to_u(m.get("text") or u"")
        return len(t) > self.LONG or t.find(u"\n") >= 0

    def rows_now(self):
        app = self.app
        msgs = self.messages()
        n = len(msgs)
        key = self.key_
        group = app.client.is_group(key)
        read_upto = app.read_out(key)
        rows = []
        self.map = []
        if app.older.get(key) and n:
            rows.append((tr(u"Load older messages"), u""))
            self.map.append(("older",))
        prev = None
        i = 0
        cache = self.cache
        fresh = {}
        for m in msgs:
            # a row is made again only when what it shows changed (redraws come often)
            newday = prev is None or day_of(prev["date"], app.tz) != day_of(m["date"], app.tz)
            rs = []
            for r in m.get("reactions") or []:
                rs.append((r.get("emoji"), r.get("count"), r.get("chosen")))
            au = m.get("audio") or {}
            look = None
            if au.get("voice"):
                look = app.voice_look(au.get("id"))
            ck = (m["id"], m["text"], m["media"], m.get("edited", 0), tuple(rs), newday,
                  m["out"] and m["id"] <= read_upto, look, m.get("reply_to"), app.tz)
            row = cache.get(ck)
            if row is None:
                if m["service"]:
                    row = (clean(m["text"], 120), app.hhmm(m["date"]))
                else:
                    row = (self.header(m, prev, group, read_upto), self.body(m))
            fresh[ck] = row
            rows.append(row)
            self.map.append(("msg", i))
            prev = m
            i = i + 1
        self.cache = fresh
        if not msgs:
            rows.append((app.chat_empty_text(), u""))
            self.map.append(("older",))
        if app.client.can_write(key):
            d = app.draft_preview(key)
            sub = u""
            if d:
                sub = tr(u"Draft") + u": " + clean(d, 60)
            rows.append((tr(u"Write message"), sub))
            self.map.append(("write",))
        return rows

    def cur_row(self):
        n = len(self.messages())
        if self.sel < 0 or self.sel > n:
            self.sel = n
        want = None
        if self.sel >= n:
            want = ("write",)
        else:
            want = ("msg", self.sel)
        i = 0
        for r in self.map:
            if r == want:
                return i
            i = i + 1
        # no Write row (a channel you can't post in): the last message
        return max(len(self.map) - 1, 0)

    def draw(self):
        app = self.app
        if app.view is not self:
            return
        try:
            self.sync()
            rows = self.rows_now()
            self.list.fill(rows, self.cur_row())
            show_body(self.list)
            set_title(busy_title(app, self.title()))
        except:
            app.log("classic chat: " + tgui_err())


def day_of(ts, tz):
    import time
    return time.gmtime(ts + tz)[:3]


# ---------------------------------------------------------------- welcome

class WelcomeView(ListScreen):
    def __init__(self, app, lines):
        ListScreen.__init__(self, app)
        self.lines = lines

    def can_log_in(self):
        c = self.app.client
        return c is not None and not c.logged_in()

    def rows_now(self):
        if not self.can_log_in():
            t = u""
            if self.lines:
                t = to_u(self.lines[0])
            return [(self.app.busy or t or tr(u"Starting..."), u"")]
        return [(tr(u"Log in with QR code"),
                 tr(u"Scan it with Telegram on your other phone")),
                (tr(u"Log in with phone number"), tr(u"Telegram sends you a code")),
                (tr(u"Settings"), tr(u"Language and connection"))]

    def title(self):
        return tgui_app_name(self.app)

    def tap(self, i):
        if not self.can_log_in():
            return
        if i == 0:
            self.app.login_qr()
        elif i == 1:
            self.app.login_phone()
        elif i == 2:
            self.app.settings()

    def cur_row(self):
        c = self.list.current()
        if c < 0:
            return 0
        return c


# ---------------------------------------------------------------- connection, chat info

class ConnectionView(ListScreen):
    def __init__(self, app):
        ListScreen.__init__(self, app)
        self.sel = 0
        self.rows = app.connection_rows()

    def rows_now(self):
        out = []
        for a, b in self.rows:
            out.append((to_u(a), to_u(b)))
        return out

    def title(self):
        return tr(u"Connection")

    def choose(self):
        c = self.list.current()
        if c >= 0:
            self.sel = c
        self.app.connection_pick(self.sel)
        self.rows = self.app.connection_rows()
        self.draw()

    def tap(self, i):
        self.sel = i
        self.choose()


class ProfileView(ListScreen):
    """Chat info: the name and status, then label / value rows (tap one to read it all)."""

    def __init__(self, app, key):
        ListScreen.__init__(self, app)
        self.key_ = key
        self.full = None
        self.info = []

    def rows_now(self):
        cl = self.app.client
        key = self.key_
        out = [(clean(cl.peer_name(key), 60), clean(cl.status_text(key), 60))]
        self.info = [None]
        for label, value in _DrawnProfile.rows.im_func(self):
            out.append((to_u(label) or u" ", clean(value, 120)))
            self.info.append((label, value))
        return out

    def title(self):
        return tr(u"Info")

    def tap(self, i):
        if 0 < i < len(self.info) and self.info[i] is not None:
            label, value = self.info[i]
            v = to_u(value)
            if len(v) > 30:
                try:
                    appuifw.query(to_u(label), "text", v)
                except:
                    pass

    def cur_row(self):
        c = self.list.current()
        if c < 0:
            return 0
        return c


# ---------------------------------------------------------------- reactions and stickers

class ReactView(ListScreen):
    """The reactions Telegram allows in this chat, by name, with how often each is used."""

    def __init__(self, app, key, msg):
        ListScreen.__init__(self, app)
        self.key_ = key
        self.msg = msg
        self.emojis = list(app.reaction_list)
        self.slots = len(self.emojis) + 1
        self.i = 0

    def count(self, e):
        n = 0
        for r in self.msg.get("reactions") or []:
            if r.get("emoji") == e:
                n = r.get("count", 0)
        return n

    def mine(self, e):
        for r in self.msg.get("reactions") or []:
            if r.get("emoji") == e and r.get("chosen"):
                return 1
        return 0

    def rows_now(self):
        out = []
        i = 0
        for e in self.emojis:
            name = emoji_name(e)
            if not name:
                shown = clean(e)
                if shown and shown[:1] != u"(":
                    name = shown
                else:
                    name = tr(u"Reaction %d of %d") % (i + 1, len(self.emojis))
            sub = u""
            n = self.count(e)
            if n:
                sub = tr(u"used %d times") % n
            if self.mine(e):
                sub = (sub and sub + u", " or u"") + tr(u"yours")
            out.append((name, sub))
            i = i + 1
        out.append((tr(u"No reaction (remove mine)"), u""))
        return out

    def title(self):
        return tr(u"React")

    def cur_row(self):
        return self.i

    def choose(self):
        c = self.list.current()
        if c >= 0:
            self.i = c
        if self.i >= len(self.emojis):
            self.app.send_reaction(self.msg, "")
        else:
            self.app.send_reaction(self.msg, self.emojis[self.i])

    def tap(self, i):
        self.i = i
        self.choose()


class StickerView(ReactView):
    """One sticker pack as a list; each sticker goes by the emoji it stands for (the phone
    can't draw WebP, Lottie or WebM stickers)."""

    def __init__(self, app, key, pack, stickers):
        ListScreen.__init__(self, app)
        self.key_ = key
        self.msg = {}
        self.pack = pack
        self.stickers = stickers
        self.emojis = []
        for st in stickers:
            self.emojis.append(st["emoji"])
        self.slots = len(self.emojis)
        self.i = 0

    def rows_now(self):
        out = []
        i = 0
        for e in self.emojis:
            name = emoji_name(e) or clean(e)
            out.append((tr(u"Sticker") + u" %d" % (i + 1), name))
            i = i + 1
        if not out:
            out.append((tr(u"Sticker"), u""))
        return out

    def title(self):
        return clean(self.pack["title"], 40)

    def choose(self):
        c = self.list.current()
        if c >= 0:
            self.i = c
        if 0 <= self.i < len(self.stickers):
            self.app.send_sticker(self.stickers[self.i])


# ---------------------------------------------------------------- music player

class PlayerView(_DrawnPlayer):
    """Now playing as a list: the track with its position, then a row per action."""

    def __init__(self, app, info, path):
        _DrawnPlayer.__init__(self, app, info, path)
        self.list = NativeList(self.tap)
        self.acts = []

    def show(self):
        no_tabs()
        self.list.box = None
        self.draw()

    def draw(self):
        app = self.app
        if app.view is not self:
            return
        try:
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
                total = int(self.info.get("duration", 0))
            info = self.info
            title = clean(info.get("title", u""), 60) or tr(u"Audio")
            sub = mmss(cur) + u" / " + mmss(total)
            if info.get("performer"):
                sub = clean(info["performer"], 40) + u"  " + sub
            if self.error:
                sub = self.error
            rows = [(title, sub)]
            self.acts = [self.toggle]
            if self.playing():
                rows.append((tr(u"Pause"), u""))
            else:
                rows.append((tr(u"Play"), u""))
            self.acts.append(self.toggle)
            rows.append((u"-10 s", u""))
            self.acts.append(lambda self=self: self.skip(-10))
            rows.append((u"+10 s", u""))
            self.acts.append(lambda self=self: self.skip(10))
            if self.track[1] > 1:
                rows.append((tr(u"Next track"), u"%d / %d" % (self.track[0] + 1, self.track[1])))
                self.acts.append(lambda self=self: self.app.play_step(1))
                rows.append((tr(u"Previous track"), u""))
                self.acts.append(lambda self=self: self.app.play_step(-1))
            c = self.list.current()
            if c < 0:
                c = 1
            self.list.fill(rows, c)
            show_body(self.list)
            head = tr(u"Now playing")
            set_title(busy_title(app, head))
        except:
            app.log("classic player: " + tgui_err())

    def tap(self, i):
        if 0 <= i < len(self.acts):
            self.acts[i]()


# ---------------------------------------------------------------- voice recorder

class RecordView(_DrawnRecord):
    """Recording a voice message, then Send, Listen or Discard, as rows."""

    def __init__(self, app, key):
        _DrawnRecord.__init__(self, app, key)
        self.list = NativeList(self.tap)
        self.acts = []

    def show(self):
        no_tabs()
        self.list.box = None
        self.draw()

    def draw(self):
        app = self.app
        if app.view is not self:
            return
        try:
            secs = self.ms / 1000
            now = app.voice.look("rec")
            if self.state == "rec":
                rows = [(tr(u"Recording"), mmss(secs)), (tr(u"Stop"), u""), (tr(u"Cancel"), u"")]
                self.acts = [self.finish, self.finish, app.close_recorder]
                head = tr(u"Recording")
            else:
                t = mmss(secs)
                if now is not None:
                    t = mmss(now[1]) + u" / " + t
                if self.state == "send":
                    rows = [(tr(u"Preparing..."), t)]
                    self.acts = [lambda: None]
                else:
                    listen = tr(u"Listen")
                    if now is not None and now[0] == "play":
                        listen = tr(u"Pause")
                    rows = [(tr(u"Send"), t), (listen, u""), (tr(u"Discard"), u"")]
                    self.acts = [self.send, self.listen, app.discard_recording]
                head = tr(u"Voice message to %s") % clean(app.client.short_name(self.chat), 24)
            c = self.list.current()
            if c < 0:
                c = 0
            self.list.fill(rows, c)
            show_body(self.list)
            set_title(busy_title(app, head))
        except:
            app.log("classic recorder: " + tgui_err())

    def tap(self, i):
        if 0 <= i < len(self.acts):
            self.acts[i]()


# ---------------------------------------------------------------- settings

class SettingsView(ListScreen):
    """Settings as a setting list: the name, and under it what it is set to. Tapping a
    row opens the same choice as the S60 3rd Edition app's Settings menu."""

    def rows_now(self):
        app = self.app
        self.order = []
        out = []
        for i, name, value in settings_rows(app):
            out.append((name, value))
            self.order.append(i)
        return out

    def title(self):
        return tr(u"Settings")

    def tap(self, i):
        if not (0 <= i < len(self.order)):
            return
        app = self.app
        pick_setting(app, self.order[i])
        if app.view is self:
            self.draw()              # the values changed

    def cur_row(self):
        c = self.list.current()
        if c < 0:
            return 0
        return c


# what the S60 3rd Edition Settings menu lists, by its index there (0..13); Chat background
# (10) and Text size (12) are for the drawn chat and have no place in lists
SETTING_ORDER = [0, 7, 8, 13, 4, 11, 6, 5, 1, 9, 3, 2]


def settings_rows(app):
    """[(index in the original menu, name, value)] in the order shown here."""
    ap = tr(u"Auto-download pictures: on")
    if not app.auto_photos():
        ap = tr(u"Auto-download pictures: off")
    import tgcrypto
    default = "0"
    if tgcrypto.NATIVE:
        default = "1"
    fm = u"Fast mode: on"
    if app.cfg.get("verify", default) == "1":
        fm = u"Fast mode: off (full check)"
    mb = [u"Mic boost in calls: off", u"Mic boost in calls: normal",
          u"Mic boost in calls: high"][app.mic_boost()]
    nm = [tr(u"Notifications: off"), tr(u"Notifications: banner"),
          tr(u"Notifications: system popup")][app.notify_mode()]
    theme = tr(u"Theme") + u": " + tr((tgui.DARK and u"Dark") or u"Light")
    labels = {0: tr(u"Connection"), 1: tr(u"Telegram API key"), 2: tr(u"Log out"),
              3: tr(u"Show data folder"), 4: ap, 5: fm, 6: mb, 7: nm, 8: tr(u"Language"),
              9: tr(u"Clear cache"), 11: tr(u"Auto-answer calls"), 13: theme}
    values = {}
    try:
        values[0] = to_u(app.ap_name(app.ap_get("apid")))
    except:
        pass
    values[8] = lang.NAMES.get(lang.current, u"English")
    values[13] = tr(u"Also the text colour when typing")
    out = []
    for i in SETTING_ORDER:
        if i == 2 and (app.client is None or not app.client.logged_in()):
            continue
        t = to_u(labels[i])
        name = t
        value = values.get(i, u"")
        k = t.find(u": ")
        if k > 0:
            name = t[:k]
            v = t[k + 2:]
            if value:
                value = v + u", " + value
            else:
                value = v
        out.append((i, name, value))
    return out


def pick_setting(app, index):
    """Runs the original Settings menu's entry: its first pop-up answers index."""
    real = appuifw.popup_menu
    first = [1]

    def answer(items, title=None, real=real, first=first, index=index):
        if first:
            first.pop()
            return index
        if title is None:
            return real(items)
        return real(items, title)
    appuifw.popup_menu = answer
    try:
        _orig["settings"](app)
    finally:
        appuifw.popup_menu = real


# ---------------------------------------------------------------- the app's side

_orig = {}


def classic_set_screen(self, mode):
    """Every screen keeps the status bar (title, tabs) and the softkeys: the 808 has no
    keys, so the softkeys are how you go back."""
    no_tabs()
    _orig["set_screen"](self, "normal")


def classic_open_inline(self, text):
    return 0            # the message box is the phone's own full-screen editor


def editor_colour(self):
    """Text colour of the phone's editors: the theme in Settings says if the phone's
    theme is dark or light."""
    try:
        if tgui.DARK:
            return (255, 255, 255)
        return (16, 20, 24)
    except:
        return (16, 20, 24)


def classic_compose(self, reply_to=0, editing=None):
    _orig["compose"](self, reply_to, editing)
    ed = getattr(self, "editor", None)
    if self.screen == "compose" and ed is not None:
        try:
            ed.color = editor_colour(self)
        except:
            pass


def classic_show_text(self, m):
    _orig["show_text"](self, m)
    try:
        appuifw.app.body.color = editor_colour(self)
        appuifw.app.body.set(appuifw.app.body.get())   # repaint in the new colour
    except:
        pass


def classic_message_menu(self, m):
    """The message menu, with Read full message first when the row cuts the text."""
    real = appuifw.popup_menu
    long_ = 0
    cv = self.view
    if isinstance(cv, ChatView):
        long_ = cv.long_text(m)

    def menu(items, title=None, real=real, long_=long_):
        rd = tr(u"Read full message")
        if long_ and rd in items and items[0] != rd:
            j = items.index(rd)
            moved = [rd] + items[:j] + items[j + 1:]
            if title is None:
                k = real(moved)
            else:
                k = real(moved, title)
            if k is None:
                return None
            if k == 0:
                return j
            if k <= j:
                return k - 1
            return k
        if title is None:
            return real(items)
        return real(items, title)
    appuifw.popup_menu = menu
    try:
        _orig["message_menu"](self, m)
    finally:
        appuifw.popup_menu = real


def classic_settings(self):
    """Settings is a screen of its own here; Back returns to the chats (or the start)."""
    self.screen = "settings"
    self.set_screen("normal")
    v = SettingsView(self)
    self.view = v
    v.show()

    def back(self=self):
        if self.client is not None and self.client.logged_in():
            self.show_chats()
        else:
            self.show_welcome()
    appuifw.app.menu = [(tr(u"Change"), lambda v=v: v.tap(v.list.current())),
                        (tr(u"Back"), back)]
    tgui.right_key(back)


def classic_update_list_menu(self):
    _orig["update_list_menu"](self)
    if self.screen != "chats":
        return
    m = list(appuifw.app.menu)
    if self.list_view.archived:
        m.insert(1, (tr(u"Back to chats"), self.list_view.close_archived))
    appuifw.app.menu = m


def install(g):
    """Makes the app in retrotele.py (its globals g) use these screens."""
    import edition
    App = g["App"]
    g["APP"] = edition.APP
    g["VERSION"] = edition.VERSION
    try:
        g["boot_log"]("edition: %s %s, Symbian Classic screens" % (
            edition.APP.encode("utf-8"), edition.VERSION.encode("utf-8")))
    except:
        pass
    for name in ("set_screen", "open_inline", "compose", "show_text", "message_menu",
                 "settings", "update_list_menu"):
        _orig[name] = getattr(App, name).im_func
    App.set_screen = classic_set_screen
    App.open_inline = classic_open_inline
    App.compose = classic_compose
    App.show_text = classic_show_text
    App.message_menu = classic_message_menu
    App.settings = classic_settings
    App.update_list_menu = classic_update_list_menu
    # the screens; the photo, QR code, call and call test stay pictures
    tgui.ChatListView = ChatListView
    tgui.ChatView = ChatView
    tgui.WelcomeView = WelcomeView
    tgui.ConnectionView = ConnectionView
    tgui.ProfileView = ProfileView
    tgui.ReactView = ReactView
    tgui.StickerView = StickerView
    tgui.PlayerView = PlayerView
    tgui.RecordView = RecordView
