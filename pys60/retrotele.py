# RetroTele: a small Telegram client for Python for S60 1.4.5 (Nokia N79 and
# other S60 3rd Edition phones). Talks MTProto 2.0 directly to Telegram's
# servers, no PC or proxy needed: chats, folders, contacts, read and write.
#
# Written for Python 2.2: no enumerate/sorted/sets/generators, no
# conditional expressions, no "with", no "except X as e", and substring
# tests use find(). The file also parses as Python 3 so it can be checked on
# a PC (tools/check_py22.py).

import sys
import appuifw
import e32

VERSION = u"0.39.2"  # single source of truth: build_sis.sh reads this
SUPPORT = "https://github.com/RetroSym/RetroTele#support"      # shown in About, also as a QR code
APP = u"RetroTele"

_LOGFILE = None
_FLUSH = e32.Ao_timer()
DROID = [None]             # tgdroid once the touch look is on
for _d in ["E:\\", "C:\\Data\\", "C:\\"]:
    try:
        _name = _d + "retrotele_log.txt"
        _mode = "a"
        try:
            import os as _os
            if _os.path.getsize(_name) > 60000:
                _mode = "w"
        except:
            pass
        _LOGFILE = open(_name, _mode)
        break
    except:
        pass


def boot_log(msg):
    if _LOGFILE is not None:
        try:
            try:
                import time as _t
                msg = _t.strftime("%H:%M:%S ") + msg
            except:
                pass
            _LOGFILE.write(msg + "\n")
            # the memory card takes up to 0.09 s: not while a page slides
            if DROID[0] is not None and DROID[0].glview.STAGE.moving() and msg.find("CRASH") < 0:
                _FLUSH.cancel()
                _FLUSH.after(0.6, _LOGFILE.flush)
            else:
                _LOGFILE.flush()
        except:
            pass


def show_crash(where):
    try:
        import traceback
        text = "".join(traceback.format_exception(sys.exc_info()[0], sys.exc_info()[1],
                                                  sys.exc_info()[2]))
    except:
        text = str(sys.exc_info()[1])
    boot_log("CRASH in " + where + ":\n" + text)
    try:
        appuifw.note(unicode("RetroTele error (" + where + "): " + str(sys.exc_info()[1]),
                             "latin-1"), "error")
        appuifw.query(u"Error details (also in retrotele_log.txt)", "text",
                      unicode(text, "latin-1"))
    except:
        pass


boot_log("")
boot_log("========== RetroTele started " + str(VERSION) + ", python " + sys.version.split(" ")[0])
try:
    import sysinfo
    boot_log("device: sw %s, screen %s" % (sysinfo.sw_version(), sysinfo.display_pixels()))
except:
    boot_log("device: sysinfo unavailable")

import os
import time
import types
try:
    # Python for S60 2.0: the phone's own sockets (with callbacks and access
    # points) are btsocket; "socket" there is the blocking Open C one
    import btsocket as socket
except ImportError:
    import socket

import tgcrypto
import tl
import tgclient
import tgsrp
import tgqr
import proxy
import lang
from lang import tr
import tgui
import fileinfo
import filepick
import gallery
import sound
import voice
try:
    import apikey       # built-in api_id/api_hash (not in git; see build_sis.sh)
except ImportError:
    apikey = None
from mtproto import RpcError

UID = "e7a3d5c2"


def err_text():
    try:
        return unicode(str(sys.exc_info()[1]), "utf-8", "replace")
    except:
        return u"error"


def to_u(s):
    if type(s) is types.UnicodeType:
        return s
    if s is None:
        return u""
    try:
        return unicode(s, "utf-8")
    except:
        return unicode(s, "latin-1")


def to_b(s):
    if type(s) is types.UnicodeType:
        return s.encode("utf-8")
    return str(s)


def one_line(s, n=80):
    s = to_u(s).replace(u"\r", u" ").replace(u"\n", u" ").replace(u"\t", u" ")
    if len(s) > n:
        s = s[:n - 1] + u"\u2026"
    return s


def find_dir(name):
    for d in ["E:\\", "C:\\Data\\", "C:\\"]:
        if os.path.isdir(d):
            p = d + name + "\\"
            try:
                if not os.path.isdir(p):
                    os.mkdir(p)
                return p
            except:
                pass
    return ""


def find_schema():
    cands = []
    try:
        # Python for S60 2.0 starts the app in its own private folder
        cands.append(os.path.join(os.getcwd(), "schema.txt"))
    except:
        pass
    for drive in ["C", "E"]:
        cands.append(drive + ":\\private\\" + UID + "\\schema.txt")
    try:
        cands.append(os.path.join(os.path.dirname(__file__), "schema.txt"))
    except:
        pass
    cands.append("schema.txt")
    for c in cands:
        if os.path.exists(c):
            return c
    raise IOError("schema.txt not found")


ERRORS = {
    "REACTION_INVALID": u"This chat does not allow that reaction.",
    "FILE_PARTS_INVALID": u"The file could not be split for upload. Try again.",
    "FILE_PART_INVALID": u"Telegram rejected a part of the file. Try again.",
    "FILE_PART_TOO_BIG": u"Telegram rejected a part of the file as too big.",
    "FILE_PART_EMPTY": u"Telegram received an empty part of the file.",
    "FILE_PART_SIZE_INVALID": u"Telegram rejected the upload part size.",
    "FILE_PART_SIZE_CHANGED": u"The file changed while uploading. Try again.",
    "FILE_PART_LENGTH_INVALID": u"Telegram rejected the upload part length.",
    "FILE_EMPTY": u"The file is empty.",
    "FILE_TOO_BIG": u"The file is too big (2000 MB at most).",
    "PHOTO_INVALID_DIMENSIONS": u"This picture has unsupported dimensions.",
    "PHOTO_SAVE_FILE_INVALID": u"Telegram could not use this picture.",
    "PHOTO_EXT_INVALID": u"This picture type is not supported.",
    "IMAGE_PROCESS_FAILED": u"Telegram could not process this picture.",
    "MEDIA_EMPTY": u"Telegram says the file is empty.",
    "MEDIA_INVALID": u"Telegram does not accept this file.",
    "MEDIA_CAPTION_TOO_LONG": u"The caption is too long.",
    "CHAT_SEND_MEDIA_FORBIDDEN": u"You cannot send files in this chat.",
    "CHAT_SEND_DOCS_FORBIDDEN": u"You cannot send files in this chat.",
    "CHAT_SEND_PHOTOS_FORBIDDEN": u"You cannot send photos in this chat.",
    "PHONE_NUMBER_INVALID": u"That phone number is not valid. Use the +country code format.",
    "PHONE_CODE_INVALID": u"Wrong code. Try again.",
    "PHONE_CODE_EXPIRED": u"The code has expired. Ask for a new one.",
    "PASSWORD_HASH_INVALID": u"Wrong two-step verification password.",
    "API_ID_INVALID": u"api_id/api_hash are wrong. Fix them in Options > Settings.",
    "API_ID_PUBLISHED_FLOOD": u"This api_id is blocked. Create your own at my.telegram.org.",
    "PHONE_NUMBER_BANNED": u"This phone number is banned by Telegram.",
    "SIGN_UP_REQUIRED": u"This number has no Telegram account. Sign up in an official app first.",
    "PHONE_NUMBER_UNOCCUPIED": u"This number has no Telegram account. Sign up in an official app first.",
    "PEER_ID_INVALID": u"Telegram does not know this chat (open the chat list again).",
    "CHAT_WRITE_FORBIDDEN": u"You cannot write in this chat.",
    "USERNAME_NOT_OCCUPIED": u"No one has this username.",
    "USERNAME_INVALID": u"That username is not valid.",
    "BAD_REPLY": u"Telegram sent a reply RetroTele could not read. Try again.",
    "CLOSED": u"The connection was lost. Try again.",
    "CHANNEL_PRIVATE": u"This chat is private, or you were removed from it.",
    "CHAT_ADMIN_REQUIRED": u"Only admins can do that here.",
    "MESSAGE_NOT_MODIFIED": u"The message did not change.",
    "MESSAGE_ID_INVALID": u"That message is not available any more.",
    "USER_IS_BLOCKED": u"You cannot write to this person.",
    "USER_PRIVACY_RESTRICTED": u"This person's privacy settings do not allow that.",
    "TOPIC_CLOSED": u"This topic is closed.",
    "USERNAME_OCCUPIED": u"That name is taken. Try another one.",
    "USERNAME_PURCHASE_AVAILABLE": u"That name is taken. Try another one.",
    "FRESH_RESET_AUTHORISATION_FORBIDDEN": u"This phone logged in less than 24 hours ago. Telegram does not let it end other sessions yet.",
    "CHANNELS_TOO_MUCH": u"You are in too many groups and channels. Leave one first.",
    "CHANNELS_ADMIN_PUBLIC_TOO_MUCH": u"You have too many public channels already.",
    "FILTERS_TOO_MUCH": u"You cannot have more folders.",
    "PINNED_DIALOGS_TOO_MUCH": u"You cannot pin more chats.",
    "FIRSTNAME_INVALID": u"That name is not valid.",
    "USERS_TOO_FEW": u"Choose at least one person.",
    "USER_ALREADY_PARTICIPANT": u"This person is in the group already.",
    "PHOTO_CROP_SIZE_SMALL": u"The picture is too small.",
    "PREMIUM_ACCOUNT_REQUIRED": u"This needs Telegram Premium.",
}


def err_msg(e):
    if isinstance(e, RpcError):
        m = e.message
        if m[:11] == "FLOOD_WAIT_":
            return tr(u"Telegram asks to wait %s seconds before trying again.") % m[11:]
        if e.code == -3:
            m = "BAD_REPLY"             # mtproto could not parse it (details in the log)
        if ERRORS.has_key(m):
            return tr(ERRORS[m])
        if m[:10] == "FILE_PART_" and m[-8:] == "_MISSING":
            return tr(u"Telegram lost part of the file. Try again.")
        if m == "cannot read file":
            return tr(u"Cannot read the file.")
        if m[:13] == "cannot write " or m[:12] == "cannot save ":
            return tr(u"Cannot save the file. Is the memory full?")
        return to_u("%s (%d)" % (m, e.code))
    return to_u(str(e))


def is_err(res):
    return (type(res) is types.TupleType and len(res) == 2 and
            type(res[0]) in (types.ClassType, types.TypeType))


def raw(sock):
    return getattr(sock, "_sock", sock)


# IMPORTANT (PyS60 e32socket, see RetroSend's docs/PYS60-NOTES.md):
# socket.close() also stops the network connection for every socket, so
# sockets are never close()d while the app runs; they get shutdown(2) and
# are then dropped.

class PhoneConn:
    def __init__(self, sock, app):
        self.sock = sock
        self.app = app

    def recv(self, on_data):
        def cb(res, on_data=on_data, app=self.app):
            if is_err(res) or res is None:
                res = ""
            app.safe(on_data, res)
        try:
            if self.sock is None:
                raise IOError("closed")
            self.sock.recv(16384, 0, cb)
        except:
            self.app.net.later(0, lambda on_data=on_data: on_data(""))

    def send(self, data, on_done, on_err):
        state = {"data": data}

        def cb(res, self=self, state=state, on_done=on_done, on_err=on_err):
            if is_err(res):
                self.app.safe(on_err, str(res[1]))
                return
            n = len(state["data"])
            try:
                if type(res) in (types.IntType, types.LongType) and 0 < res < n:
                    n = int(res)
            except:
                pass
            state["data"] = state["data"][n:]
            if state["data"]:
                go()
            else:
                self.app.safe(on_done)

        def go(self=self, state=state, cb=cb, on_err=on_err):
            try:
                if self.sock is None:
                    raise IOError("closed")
                self.sock.send(state["data"], 0, cb)
            except:
                self.app.safe(on_err, str(sys.exc_info()[1]))
        go()

    def close(self):
        s = self.sock
        self.sock = None
        if s is not None:
            try:
                s.shutdown(2)
            except:
                pass

    def hard_close(self):
        """Only when the app exits: really close (also ends pending reads)."""
        s = self.sock
        self.sock = None
        if s is not None:
            try:
                s.close()
            except:
                pass


class PhoneNet:
    """Callback-based sockets and timers on the main thread."""
    def __init__(self, app):
        self.app = app
        self.timers = []
        self.socks = []

    def later(self, seconds, func):
        t = e32.Ao_timer()
        box = [t]

        def fire(self=self, box=box, func=func):
            try:
                self.timers.remove(box[0])
            except:
                pass
            self.app.safe(func)
        self.timers.append(t)
        t.after(seconds, fire)

    def connect(self, host, port, on_ok, on_err):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        except:
            msg = err_text()
            self.app.net_result(0)
            self.later(0, lambda on_err=on_err, msg=msg: on_err(msg))
            return
        self.socks.append(s)
        if len(self.socks) > 8:
            del self.socks[0]

        def cb(res, self=self, s=s, on_ok=on_ok, on_err=on_err):
            self.app.net_result(not is_err(res))
            if is_err(res):
                self.app.safe(on_err, to_u(str(res[1])))
                return
            self.app.safe(on_ok, PhoneConn(raw(s), self.app))
        try:
            raw(s).connect((host, port), cb)
        except:
            msg = err_text()
            self.app.net_result(0)
            self.later(0, lambda on_err=on_err, msg=msg: on_err(msg))

    def close_all(self):
        """App exit: close every socket so no read is left pending."""
        for s in self.socks:
            try:
                s.close()
            except:
                pass
        self.socks = []

    def cancel_all(self):
        for t in self.timers:
            try:
                t.cancel()
            except:
                pass
        self.timers = []


def timegm(tt):
    """calendar.timegm (on Python for S60 2.0 "calendar" is the phone's agenda)."""
    y, m, d = tt[0], tt[1], tt[2]
    if m <= 2:
        y = y - 1
        m = m + 12
    days = 365 * y + y / 4 - y / 100 + y / 400 + (153 * (m - 3) + 2) / 5 + d - 719469
    return ((days * 24 + tt[3]) * 60 + tt[4]) * 60 + tt[5]


class InlineEditor:
    """The message box inside the chat: tgbox.pyd's editor over ChatView's bar, with the
    methods of appuifw.Text that the message box uses."""
    LINE_H = 19

    def __init__(self, text):
        import tgbox
        self.mod = tgbox
        self.box = tgbox.open(to_u(text).replace(u"\n", u"\u2029"), tgui.PAPER, tgui.TEXT)

    def poll(self, w, h):
        """Places the box on a w x h canvas: (text lines shown, centre key pressed)."""
        return self.mod.poll(self.box, 16, h - 10, w - 60, self.LINE_H)

    def get(self):
        return self.mod.get(self.box)

    def add(self, text):
        self.mod.add(self.box, to_u(text).replace(u"\n", u"\u2029"))

    def close(self):
        box = self.box
        self.box = None
        if box is not None:
            self.mod.close(box)


def local_offset(server_now):
    """Seconds to add to a UTC timestamp to get the phone's wall clock.

    The phone's own clock is the authority: localtime() and gmtime() of the same
    instant differ by exactly the zone offset (+19800 in India), so the chat
    times follow the phone even when time.time() is UTC. time.timezone is the
    fallback (Symbian usually leaves it at 0), and the server time is the last
    resort.
    """
    try:
        t = time.time()
        off = int(round((timegm(time.localtime(t)) -
                         timegm(time.gmtime(t))) / 900.0)) * 900
        if off:
            return off
    except:
        pass
    try:
        tz = time.timezone
        if time.daylight and time.localtime(time.time())[8]:
            tz = time.altzone
        if tz:
            return int(round(-tz / 900.0)) * 900
    except:
        pass
    try:
        wall = timegm(time.localtime(time.time()))
        return int(round((wall - server_now) / 900.0)) * 900
    except:
        return 0


BUILTIN_TABS = [(u"All", "all"), (u"Unread", "unread"), (u"Personal", "personal"),
                (u"Groups", "groups"), (u"Channels", "channels")]




class App:
    VERSION = str(VERSION)
    topic = None                   # forum topic open in the chat view (see open_topic)

    def __init__(self):
        self.lock = e32.Ao_lock()
        self.net = PhoneNet(self)
        self.dir = find_dir("RetroTele")
        tgcrypto.load_seed(self.dir + "seed.bin")
        self.cfg = tgclient.Store(self.dir + "settings.txt")
        lang.load(self.cfg.get("lang", "en"))
        tgui.set_theme(self.cfg.get("theme", "dark") != "light")
        self.store = tgclient.Store(self.dir + "session.txt")
        self.schema = None
        self.client = None
        self.qr_gen = 0
        self.screen = None          # "welcome", "chats", "chat", "compose", "text"
        self.dialogs = []           # chat list rows (tgclient.dialog_row)
        self.more_dialogs = 0
        self.loading_dialogs = 0
        self.archived = None
        self.filters = []
        self.contacts = None
        self.msgs = {}              # key -> [message] (oldest first)
        self.older = {}             # key -> 1 while older messages may exist
        self.loading_older = 0
        self.drafts = {}
        self.read_outs = {}
        self.rows_cache = {}
        self.chat_key = None
        self.reply_to = 0
        self.editing = None
        self.upload = None
        self.downloads = {}         # file id -> {"done", "size", "path", "job"} (see fetch_file)
        self.queue = None
        self.picker = None
        self.is_online = 0
        self.busy = u""
        self.apo = None
        self.ap_id = None         # access point in use
        self.net_fails = 0        # connects failed in a row, see net_result
        self.tz = local_offset(time.time())   # India: +19800, from the phone's clock
        self.note_mode = None     # None, "voice" or "video": the next pick is a note
        self.clipboard = u""        # last text copied (PyS60 has no system clipboard)
        self.reaction_list = list(self.REACTION_FALLBACK)
        self.hash_job = None
        self.toast_text = None
        self.toast_gen = 0
        self.call_gen = 0
        self.profile_key = None     # whose profile was opened last
        self.call_timer = 0
        self.call_audio = None
        self.call_video = None
        self.call_show_self = DROID[0] and 1 or 0    # own picture in calls: hidden until key 7 (kept for this run only)
        self.call_video_sig = None
        self.pending_sig = []
        self.audio_state = ""
        self.call_return = "chats"
        self.redraw_armed = 0
        self.cache_armed = 0
        self.focused = 1           # 0 while RetroTele is in the background
        self.jump_mid = None       # (chat, message id) to scroll to after loading
        self.my = None             # my bio and birthday, once asked for
        self.pages = []            # open pages of tgpages.py, the top one last
        self.poll_msg = None       # message whose poll the "poll" screen shows
        self.topic = None          # forum topic open in the chat view (row of get_topics)
        self.topic_rows = []
        self.sticker_sets = None   # installed sticker packs, loaded once per run
        self.pinned = {}           # "key/topic" -> newest pinned message (None: none)
        self.avatars = tgui.Avatars(self, self.dir + "avatar.jpg")
        mdir = self.dir + "media\\"
        try:
            if not os.path.isdir(mdir):
                os.mkdir(mdir)
        except:
            mdir = self.dir
        self.media = tgui.Media(self, mdir)
        self.voice = voice.Player(self)
        self.chat_view = None
        self.list_view = tgui.ChatListView(self)
        self.view = None

    # ---------------------------------------------------------- helpers

    def safe(self, func, *args):
        try:
            apply(func, args)
        except:
            self.log("error: " + str(sys.exc_info()[1]))
            try:
                import traceback
                boot_log("".join(traceback.format_exception(sys.exc_info()[0],
                                                            sys.exc_info()[1],
                                                            sys.exc_info()[2])))
            except:
                pass

    def log(self, msg):
        boot_log(to_b(msg))

    def status(self, text):
        if getattr(self, "is_online", 0) and text[:19] == u"Creating secure key":
            return          # a second connection, for pictures: nothing to wait for
        self.busy = to_u(text)
        self.redraw()
        try:
            e32.ao_yield()
        except:
            pass

    def done_wait(self):
        self.busy = u""
        self.redraw()

    def redraw(self):
        if self.view is not None:
            self.view.draw()

    def redraw_soon(self):
        if self.redraw_armed:
            return
        self.redraw_armed = 1

        def fire(self=self):
            self.redraw_armed = 0
            self.redraw()
        self.net.later(0.3, fire)

    def avatar_ready(self):
        self.redraw_soon()

    def online(self, flag):
        self.is_online = flag
        if DROID[0] is not None:
            px().online(self, flag)
        if flag:
            self.busy = u""
            s = self.client.session()
            self.tz = local_offset(time.time() + s.time_offset)
            self.log("timezone offset %d s" % self.tz)
        self.redraw()

    def now(self):
        if self.client is None:
            return int(time.time())
        return self.client.server_time()
    def hhmm(self, ts):
        if not ts:
            return u""
        return to_u(time.strftime("%H:%M", time.gmtime(ts + self.tz)))

    def show_toast(self, title, text):
        self.toast_text = (one_line(title, 60), one_line(text, 100))
        self.toast_gen = self.toast_gen + 1
        gen = self.toast_gen

        def clear(self=self, gen=gen):
            if self.toast_gen == gen:
                self.toast_text = None
                self.redraw()
        self.net.later(3.5, clear)
        self.redraw()

    def app_focus(self, fg):
        """appuifw.app.focus: 1 = in front, 0 = background. Notifications for new messages
        switch to a system popup while RetroTele is in the background."""
        now = 0
        if fg:
            now = 1
        if now != self.focused:
            # this line in E:\retrotele_log.txt is the proof the handler runs
            boot_log("focus: %d (screen %s, notify %d)" % (
                now, getattr(self, "screen", "?"), self.notify_mode()))
        self.focused = now
        if DROID[0] is not None:
            DROID[0].glview.STAGE.focus(now)
        if not now and self.voice is not None and self.voice.state == "play" and \
                isinstance(self.voice.sound, sound.Clip):
            self.voice.pause()           # nobody sees it
        if not now and sound.CLIP[0] is not None:
            sound.CLIP[0].hide()

    def notify_mode(self):
        """0 off, 1 in-app banner, 2 system popup (Settings > Notifications)."""
        try:
            m = int(self.cfg.get("notify", "1"))
        except:
            m = 1
        if m < 0 or m > 2:
            m = 1
        return m

    def set_screen(self, mode):
        self.close_inline(1)        # another screen (a call, say) took over: keep the text
        boot_log("screen %s (%s)" % (self.screen, mode))
        if DROID[0] is not None:
            if mode == "normal":
                DROID[0].bars(1)    # a screen of the phone's own: it needs the softkeys
            return                  # the others choose for themselves in show()
        try:
            appuifw.app.screen = mode
        except:
            pass

    # ---------------------------------------------------------- cache
    # The chat list, names and folders are kept in cache.bin so the app
    # shows your chats instantly at start, then refreshes them.

    def load_cache(self):
        try:
            import marshal
            f = open(self.dir + "cache.bin", "rb")
            d = marshal.loads(f.read())
            f.close()
            if d.get("me") != self.client.me:
                return
            self.client.peers = d.get("peers", {})
            self.dialogs = d.get("dialogs", [])
            self.filters = d.get("filters", [])
            self.rows_cache = {}
        except:
            pass

    def save_cache(self):
        self.cache_armed = 0
        if self.client is None or self.client.me is None:
            return
        try:
            import marshal
            keep = {}
            for r in self.dialogs:
                p = self.client.peers.get(r["key"])
                if p is not None:
                    keep[r["key"]] = p
            for r in self.dialogs:
                s = r.get("sender_key")
                if s and self.client.peers.has_key(s):
                    keep[s] = self.client.peers[s]
            data = marshal.dumps({"me": self.client.me, "peers": keep,
                                  "dialogs": self.dialogs[:150], "filters": self.filters})
            f = open(self.dir + "cache.bin", "wb")
            f.write(data)
            f.close()
        except:
            self.log("cache: " + str(sys.exc_info()[1]))

    def save_cache_soon(self):
        if not self.cache_armed:
            self.cache_armed = 1
            self.net.later(8, self.save_cache)

    # ---------------------------------------------------------- start-up

    def ap_names(self):
        """{access point id: name} of the phone's access points."""
        out = {}
        try:
            for a in socket.access_points():
                out[int(a["iapid"])] = to_u(a["name"])
        except:
            self.log("access points: " + str(sys.exc_info()[1]))
        return out

    def ap_name(self, apid):
        if apid is None:
            return tr(u"None")
        return self.ap_names().get(apid) or u"?"

    def ap_get(self, name):
        """Access point stored as "apid" (first choice) or "apid2" (backup), or None."""
        try:
            return int(self.cfg.get(name))
        except:
            return None

    def ap_set(self, name, apid):
        self.cfg.set(name, apid)
        self.cfg.save()

    def pick_ap(self):
        try:
            apid = socket.select_access_point()
        except:
            apid = None
        if apid is None:
            return None
        return int(apid)

    def setup_ap(self):
        """At start: the first choice, or the backup when that one does not start."""
        first = self.ap_get("apid")
        names = self.ap_names()
        if first is not None and names and not names.has_key(first):
            first = None                    # it was deleted on the phone
        if first is None:
            first = self.pick_ap()
            if first is None:
                return 0
            self.ap_set("apid", first)
            if self.ap_get("apid2") is None and appuifw.query(
                    tr(u"Add a backup network for when the first one fails?"), "query"):
                self.ap_set("apid2", self.pick_ap())
        elif self.cfg.get("ap_ask") == "1":
            first = self.pick_ap() or first
        if self.start_ap(first):
            return 1
        other = self.ap_other(first)
        if other is not None:
            self.start_ap(other)
        return self.apo is not None         # connecting is tried again later either way

    def ap_other(self, apid):
        """The access point to try after apid failed, None without a backup."""
        for name in ("apid", "apid2"):
            other = self.ap_get(name)
            if other is not None and other != apid:
                if name == "apid" and self.ap_get("apid2") is None:
                    return None             # one network only: never leave it by itself
                return other
        return None

    def start_ap(self, apid):
        """Makes apid the network of all new sockets; 1 when it started (blocks 1-2 s)."""
        try:
            apo = socket.access_point(apid)
            socket.set_default_access_point(apo)
        except:
            self.log("access point: " + str(sys.exc_info()[1]))
            return 0
        self.apo = apo
        self.ap_id = apid
        self.net_fails = 0
        try:
            apo.start()
        except:
            boot_log("ap %d start: %s" % (apid, sys.exc_info()[1]))
            return 0
        boot_log("ap %d started" % apid)
        return 1

    def switch_ap(self, apid):
        """Moves the running app to another access point, no restart needed."""
        if self.client is not None and self.client.call_busy():
            return 0
        old = self.apo
        self.reconnect("network changed", 0)
        if old is not None:
            try:
                old.stop()
            except:
                boot_log("ap stop: " + str(sys.exc_info()[1]))
        ok = self.start_ap(apid)
        if ok:
            self.show_toast(tr(u"Connection"), tr(u"Now on: %s") % self.ap_name(apid))
        return ok

    moving = 0

    def reconnect(self, why, idle):
        """Every open connection is dropped and connects again by itself in 1 s; idle: those
        that wait for their next try do it now."""
        if self.client is None:
            return
        self.moving = 1
        try:
            for sess in self.client.sessions.values():
                if sess.state in ("connecting", "dh", "ready"):
                    sess.backoff = 1
                    sess.drop(why)
                elif idle and sess.state == "idle":
                    sess.backoff = 1
                    sess.start()
        finally:
            self.moving = 0

    def net_result(self, ok):
        """Every connect reports here: after 3 failures in a row the other access point
        (first choice or backup) is used."""
        if ok:
            self.net_fails = 0
            return
        if proxy.USE[0] is not None:
            return                          # the proxy may be down, tgproxy.py counts
        self.net_fails = self.net_fails + 1
        if self.net_fails == 3:
            self.net.later(0, self.ap_failed)

    def ap_failed(self):
        self.net_fails = 0
        other = self.ap_other(self.ap_id)
        if other is not None:
            self.log("network: ap %s fails, trying ap %d" % (self.ap_id, other))
            self.switch_ap(other)

    def connection(self):
        """Options > Connection: first choice, backup, ask at start, switch now."""
        if DROID[0] is not None:
            px().connection(self)
            return
        self.screen = "connection"
        self.set_screen("large")
        self.view = tgui.ConnectionView(self)
        self.view.show()
        appuifw.app.menu = [(tr(u"Change"), self.view.choose), (tr(u"Back"), self.close_connection)]
        tgui.right_key(self.close_connection)

    def close_connection(self):
        if self.pages:
            sets().T.show(self)
            return
        if self.client is not None and self.client.logged_in():
            self.show_chats()
        else:
            self.show_welcome()

    def connection_rows(self):
        ask = tr(u"Off")
        if self.cfg.get("ap_ask") == "1":
            ask = tr(u"On")
        return [(tr(u"First choice"), self.ap_name(self.ap_get("apid"))),
                (tr(u"Backup"), self.ap_name(self.ap_get("apid2"))),
                (tr(u"Ask every time"), ask),
                (tr(u"Connect now with..."), tr(u"Now on: %s") % self.ap_name(self.ap_id))]

    def connection_pick(self, i):
        if i == 2:
            if self.cfg.get("ap_ask") == "1":
                self.ap_set("ap_ask", "0")
            else:
                self.ap_set("ap_ask", "1")
            return
        if i == 1 and self.ap_get("apid2") is not None:
            j = appuifw.popup_menu([tr(u"Change"), tr(u"None")], tr(u"Backup"))
            if j == 1:
                self.ap_set("apid2", None)
            if j != 0:
                return
        apid = self.pick_ap()
        if apid is None:
            return
        if i == 1:
            self.ap_set("apid2", apid)
            return
        if i == 0:
            self.ap_set("apid", apid)
        if apid == self.ap_id:
            return
        if self.client is not None and self.client.call_busy():
            appuifw.note(tr(u"End the call first."), "info")
        elif not self.switch_ap(apid):
            appuifw.note(tr(u"Could not connect with this network."), "error")

    def api_key(self):
        """(api_id, api_hash): your own key from Settings, else the built-in one."""
        if self.cfg.get("api_id") and self.cfg.get("api_hash"):
            return self.cfg.get("api_id"), self.cfg.get("api_hash")
        if apikey is not None:
            return apikey.API_ID, apikey.API_HASH
        return None, None

    def ask_api(self):
        appuifw.note(u"RetroTele needs your own Telegram API key. On a computer, "
                     u"open my.telegram.org > API development tools and create an app. "
                     u"Then enter api_id and api_hash here.", "info")
        api_id = appuifw.query(u"api_id (a number)", "number")
        if not api_id:
            return 0
        api_hash = appuifw.query(u"api_hash (32 letters and digits)", "text")
        if not api_hash:
            return 0
        api_hash = to_b(api_hash).strip().lower()
        if len(api_hash) != 32:
            appuifw.note(u"api_hash should be 32 characters long.", "error")
            return 0
        self.cfg.set("api_id", int(api_id))
        self.cfg.set("api_hash", api_hash)
        self.cfg.save()
        return 1

    def start(self):
        try:
            sp = find_schema()
            self.schema = tl.Schema(sp)
            d = os.path.dirname(sp)
            if d:
                d = d + os.sep
            if os.path.exists(d + "emoji.txt"):
                tgui.set_asset_dir(d)
                if DROID[0] is not None:
                    try:
                        tgui.load_faces(self.dir)
                    except:
                        self.log("font: " + str(sys.exc_info()[1]))
        except:
            show_crash("schema")
            self.exit()
            return
        boot_log("schema layer %d" % self.schema.layer)
        boot_log("timezone offset %d s" % self.tz)
        try:
            # 1 in front, 0 in the background: without this the app never knows
            # it is behind another application, so no global note was shown
            appuifw.app.focus = self.app_focus
            boot_log("focus: handler installed")
        except:
            self.log("focus handler: " + str(sys.exc_info()[1]))
        if self.cfg.get("inline") == "try":
            self.log("inline editor: the last run ended while opening it, using the old box")
            self.cfg.set("inline", "off")
            self.cfg.save()
        while not self.api_key()[0]:
            if not self.ask_api():
                if appuifw.query(u"RetroTele cannot work without api_id. Exit?", "query"):
                    self.exit()
                    return
        self.status(tr(u"Connecting to the network..."))
        if not self.setup_ap():
            appuifw.note(u"No access point chosen. Options > Settings > Connection.",
                         "error")
        self.client = tgclient.Client(self.net, self.schema, self, self.store,
                                      self.api_key()[0], self.api_key()[1], to_b(VERSION))
        # the integrity check is cheap with the compiled crypto module, so it
        # is on by default then; without it fast mode skips it
        default = "0"
        if tgcrypto.NATIVE:
            default = "1"
        self.client.verify = self.cfg.get("verify", default) == "1"
        self.client.set_call_version("auto")       # 7.0.0 or 2.7.7, whichever the server picks
        for k in self.cfg.get("no_277", "").split():
            self.client.no_277[k] = 1
        if os.path.exists(self.client.V7_FLAG):
            self.client.set_call_version("7.0.0")  # test: offer 7.0.0 only
        boot_log("call version %s" % self.client.call_mode)
        boot_log("native crypto: %d, full check: %d" % (tgcrypto.NATIVE, self.client.verify))
        try:
            import oggopus
            tgclient.OPUS_OK[0] = oggopus.available() or sound.engine() is not None
        except:
            pass
        boot_log("opus decoder: %d" % tgclient.OPUS_OK[0])
        self.status(tr(u"Connecting..."))
        if DROID[0] is not None:
            px().begin(self)
        self.client.start()
        if self.client.logged_in():
            self.load_cache()
            self.show_chats()
            self.load_dialogs()
        else:
            self.show_welcome()

    # ---------------------------------------------------------- login

    def show_welcome(self):
        self.screen = "welcome"
        self.set_screen("large")
        self.qr_gen = self.qr_gen + 1       # stops any QR polling
        self.view = tgui.WelcomeView(self, [
            tr(u"Telegram for your Nokia."),
            (tgui.TOUCH[0] and u"Tap the button below to log in.") or
            tr(u"Press the centre key to log in.")])
        self.view.show()
        appuifw.app.menu = [(tr(u"Log in with QR code"), self.login_qr),
                            (tr(u"Log in with phone number"), self.login_phone),
                            (tr(u"Settings"), self.settings),
                            (tr(u"Exit"), self.exit)]
        tgui.right_key(self.exit, u"Exit")
        self.done_wait()

    def login_qr(self):
        """Shows a QR code; scan it in the official app: Settings > Devices >
        Link Desktop Device. No code to type, but the 2FA password is still asked."""
        if not self.may_log_in():
            return
        self.qr_gen = self.qr_gen + 1
        self.screen = "qr"
        self.set_screen("large")
        self.view = tgui.QrView(self)
        self.view.show()
        appuifw.app.menu = [(tr(u"Log in with phone number"), self.login_phone),
                            (tr(u"Back"), self.show_welcome)]
        tgui.right_key(self.show_welcome)
        self.qr_fetch()

    def qr_fetch(self):
        self.client.export_login_token(self.qr_got, self.qr_failed)

    def qr_next(self, seconds):
        gen = self.qr_gen
        self.net.later(seconds, lambda self=self, gen=gen: self.qr_poll(gen))

    def qr_poll(self, gen):
        if self.screen == "qr" and gen == self.qr_gen:
            self.qr_fetch()

    def login_token_scanned(self):
        # updateLoginToken: the scan happened, ask for the result now
        if self.screen == "qr":
            self.qr_fetch()

    def qr_got(self, res):
        if self.screen != "qr":
            return
        n = res["_"]
        if n == "auth.loginToken":
            url = "tg://login?token=" + tgqr.b64url(res["token"])
            self.view.set_code(tgqr.make(url), u"")
            self.qr_next(3)
        elif n == "auth.loginTokenMigrateTo":
            self.client.import_login_token(res["dc_id"], res["token"], self.qr_got,
                                           self.qr_failed)
        elif n == "auth.loginTokenSuccess":
            self.qr_gen = self.qr_gen + 1
            self.logged_in()

    def qr_failed(self, e):
        if self.screen != "qr":
            return
        if isinstance(e, RpcError) and e.message == "SESSION_PASSWORD_NEEDED":
            self.qr_gen = self.qr_gen + 1
            self.net.later(0.2, self.two_step)
            return
        self.view.set_code(None, err_msg(e))
        self.qr_next(5)

    def may_log_in(self):
        """Not while starting (the start screen takes keys too) and not when logged in:
        Telegram drops the session of a phone that asks for a new login."""
        return self.client is not None and not self.client.logged_in()

    def login_phone(self):
        if not self.may_log_in():
            return
        self.qr_gen = self.qr_gen + 1
        self.screen = "login"
        phone = appuifw.query(tr(u"Phone number with country code"), "text",
                              to_u(self.store.get("phone", "+")))
        if not phone:
            return
        phone = to_b(phone).replace(" ", "").replace("-", "")
        self.store.set("phone", phone)
        self.store.save()
        self.phone = phone
        self.status(tr(u"Sending code..."))
        self.client.send_code(phone, self.code_sent, self.login_failed)

    def code_sent(self, sent):
        self.done_wait()
        if sent["_"] == "auth.sentCodeSuccess":
            self.client.authorized(sent["authorization"])
            self.logged_in()
            return
        self.code_hash = sent["phone_code_hash"]
        self.next_type = (sent.get("next_type") or {}).get("_", "")
        where = sent.get("type", {}).get("_", "")
        msg = tr(u"Code sent")
        if where == "auth.sentCodeTypeApp":
            msg = u"Code sent to your Telegram app on another device (chat 'Telegram')"
        elif where == "auth.sentCodeTypeSms":
            msg = u"Code sent by SMS"
        elif where == "auth.sentCodeTypeCall":
            msg = u"Telegram is calling you with the code"
        elif where == "auth.sentCodeTypeFlashCall" or where == "auth.sentCodeTypeMissedCall":
            msg = u"Telegram is calling you: the code is the end of the number"
        elif where == "auth.sentCodeTypeSetUpEmailRequired":
            appuifw.note(u"Telegram wants an e-mail set up for this account first. "
                         u"Log in once with an official app, then try again.", "error")
            return
        self.net.later(0.2, lambda self=self, msg=msg: self.ask_code(msg))

    def ask_text(self, title, t=u"", limit=1000):
        """Text of several lines where the phone can; None when cancelled."""
        if DROID[0] is not None:
            import tgask
            return tgask.text(title, t, limit)
        t = appuifw.query(title, "text", t)
        if t is not None:
            t = t.strip()[:limit]
        return t

    def ask_code(self, msg):
        code = appuifw.query(msg + u". Enter it:", "text")
        if not code:
            opts = [tr(u"Enter the code")]
            how = {"auth.codeTypeSms": u"Send the code by SMS",
                   "auth.codeTypeCall": u"Get the code by phone call",
                   "auth.codeTypeFlashCall": u"Get the code by flash call",
                   "auth.codeTypeMissedCall": u"Get the code by missed call"}
            if how.has_key(self.next_type):
                opts.append(how[self.next_type])
            else:
                opts.append(tr(u"Send the code again"))
            opts.append(u"Log in with QR code instead")
            j = appuifw.popup_menu(opts, tr(u"Code not arrived?"))
            if j == 0:
                self.net.later(0.2, lambda self=self, msg=msg: self.ask_code(msg))
            elif j == 1:
                self.status(tr(u"Sending code..."))
                self.client.resend_code(self.phone, self.code_hash, self.code_sent,
                                        self.login_failed)
            elif j == 2:
                self.login_qr()
            return
        self.status(tr(u"Checking code..."))
        self.client.sign_in(self.phone, self.code_hash, to_b(code).strip(),
                            lambda r, self=self: self.logged_in(), self.code_failed)

    def code_failed(self, e):
        self.done_wait()
        if isinstance(e, RpcError) and e.message == "SESSION_PASSWORD_NEEDED":
            self.net.later(0.2, self.two_step)
            return
        appuifw.note(err_msg(e), "error")
        if isinstance(e, RpcError) and e.message == "PHONE_CODE_INVALID":
            self.net.later(0.2, lambda self=self: self.ask_code(tr(u"Code")))

    def login_failed(self, e):
        self.done_wait()
        appuifw.note(err_msg(e), "error")

    def two_step(self):
        self.status(u"Two-step verification...")
        self.client.get_password(self.got_password_info, self.login_failed)

    def got_password_info(self, pw):
        self.done_wait()
        algo = pw.get("current_algo") or {}
        if algo.get("_") != "passwordKdfAlgoSHA256SHA256PBKDF2HMACSHA512iter100000SHA256ModPow":
            appuifw.note(u"Unsupported password type: " + to_u(algo.get("_", "?")), "error")
            return
        hint = to_u(pw.get("hint") or "")
        slow = u"Enter password (phone, about 1 hour)"
        if tgcrypto.NATIVE:
            slow = u"Enter password"
        choice = appuifw.popup_menu([slow,
                                     u"Use hash from PC helper"],
                                    tr(u"Two-step verification"))
        if choice is None:
            return
        if choice == 1:
            self.pc_helper(algo)
            return
        label = tr(u"Password")
        if hint:
            label = u"Password (hint: " + hint + u")"
        pw_text = appuifw.query(label, "code")
        if not pw_text:
            return
        if not tgcrypto.NATIVE:
            appuifw.note(u"Computing the password key. This takes a long time on the "
                         u"phone: keep RetroTele open and the phone charging.", "info")
        self.hash_job = tgsrp.PasswordHash(to_b(pw_text), algo["salt1"], algo["salt2"])
        self.hash_t0 = time.time()
        self.net.later(0.05, self.hash_tick)

    def hash_tick(self):
        job = self.hash_job
        if job is None:
            return
        if job.step(40):
            self.hash_job = None
            self.status(tr(u"Checking password..."))
            self.finish_srp(job.result)
            return
        pct = job.done_n * 100 / job.total
        el = time.time() - self.hash_t0
        left = u""
        if job.done_n > 200:
            rest = el * (job.total - job.done_n) / job.done_n
            left = u", ~%d min left" % int(rest / 60 + 1)
        self.status(u"Password %d%%%s" % (pct, left))
        self.net.later(0.01, self.hash_tick)

    def pc_helper(self, algo):
        path = self.dir + "2fa_salts.txt"
        try:
            f = open(path, "wb")
            f.write("salt1=" + tgclient.hexs(algo["salt1"]) + "\n")
            f.write("salt2=" + tgclient.hexs(algo["salt2"]) + "\n")
            f.close()
        except:
            appuifw.note(u"Cannot write " + to_u(path), "error")
            return
        appuifw.note(u"Saved " + to_u(path) + u". Connect the phone to a PC (mass storage), "
                     u"run: python3 tg2fa.py <card>/RetroTele, then come back and "
                     u"select Continue.", "info")
        appuifw.app.menu = [(u"Continue (read hash from PC)", self.pc_helper_done),
                            (tr(u"Log in"), self.login_phone), (tr(u"Exit"), self.exit)]

    def pc_helper_done(self):
        path = self.dir + "2fa_hash.txt"
        try:
            f = open(path, "rb")
            x = tgclient.unhex(f.read().strip())
            f.close()
        except:
            appuifw.note(u"No hash yet in " + to_u(path), "error")
            return
        try:
            os.remove(path)
        except:
            pass
        self.status(tr(u"Checking password..."))
        self.finish_srp(x)

    def finish_srp(self, x):
        def got(pw, self=self, x=x):
            try:
                ans = tgclient.srp_answer(pw, x)
            except:
                self.login_failed(err_text())
                return
            self.client.check_password(ans, lambda r, self=self: self.logged_in(),
                                       self.password_failed)
        self.client.get_password(got, self.login_failed)

    def password_failed(self, e):
        self.done_wait()
        appuifw.note(err_msg(e), "error")
        self.show_welcome()

    def logged_in(self):
        self.done_wait()
        try:
            os.remove(self.dir + "2fa_salts.txt")
        except:
            pass
        self.show_chats()
        self.load_dialogs()

    def logged_out(self):
        self.my = None
        self.contacts = None
        self.dialogs = []
        self.msgs = {}
        self.rows_cache = {}
        try:
            os.remove(self.dir + "cache.bin")
        except:
            pass
        appuifw.note(tr(u"You were logged out of Telegram."), "error")
        self.show_welcome()

    # ---------------------------------------------------------- chat list data

    def tabs(self):
        """The tab bar, in the order the Telegram app on the phone shows them:
        All first, then your folders in the server's order, then our own tabs.
        Archived is not a tab: it is the first row of All chats."""
        tabs = [(tr(u"All"), "all")]
        have = {"all": 1}
        for f in self.filters:
            title = to_u(f["title"]).strip()
            if not title:
                title = tr(u"Folder")
            if have.has_key(title.lower()):
                continue
            have[title.lower()] = 1
            if not tgui.prep(title).strip():     # only emoji we have no picture for
                title = tr(u"Folder")
            tabs.append((title, ("folder", f)))
        for t in BUILTIN_TABS:
            if not have.has_key(t[0].lower()):
                tabs.append((tr(t[0]), t[1]))
        tabs.append((tr(u"Contacts"), "contacts"))
        return tabs

    def decorate(self, r):
        """Adds what the chat list draws (time text, online dot)."""
        d = {}
        d.update(r)
        d["time"] = tgui.short_time(r.get("date", 0), self.now(), self.tz)
        d["online"] = r["key"][0] == "u" and self.client.is_online(r["key"])
        d["sender"] = to_u(r.get("sender", ""))
        d["preview"] = to_u(r.get("preview", ""))
        t = self.client.typing_text(r["key"])
        if t is not None:
            d["preview"] = to_u(t)
        return d

    def tab_match(self, spec, r):
        """Does this chat belong in this tab? (the badges count kinds directly)"""
        if r.get("folder") == 1 and type(spec) is not types.TupleType and spec != "archived":
            return 0                # archived: only under Archived and in your own folders
        if spec == "all" or spec == "archived":
            return 1
        if spec == "unread":
            return bool(r.get("unread") or r.get("mark"))
        if spec == "personal" or spec == "groups" or spec == "channels":
            kind = self.client.peer(r["key"])["kind"]
            if spec == "personal":
                return kind in ("user", "bot", "self")
            if spec == "groups":
                return kind in ("group", "supergroup")
            return kind == "channel"
        if type(spec) is types.TupleType:
            return self.client.in_filter(spec[1], r)
        return 1

    def tab_badges(self):
        """Unread chats per folder tab, in one pass over the chats.

        The tab bar asks for all of them once per repaint: asking per tab walked
        the chat list once per folder, which is slow on the N79.
        """
        tabs = self.tabs()
        cl = self.client
        need_kind = 0
        fidx = []
        i = 0
        for t in tabs:
            spec = t[1]
            if spec == "personal" or spec == "groups" or spec == "channels":
                need_kind = 1
            elif type(spec) is types.TupleType:
                fidx.append(i)
            i = i + 1
        by_kind = {}
        hits = {}
        n_all = 0
        for r in self.dialogs or []:
            if not (r.get("unread") or r.get("mark")):
                continue
            away = r.get("folder") == 1
            if not away:
                n_all = n_all + 1
            if need_kind and not away:
                kind = cl.peer(r["key"])["kind"]
                by_kind[kind] = by_kind.get(kind, 0) + 1
            for i in fidx:
                if cl.in_filter(tabs[i][1][1], r):
                    hits[i] = hits.get(i, 0) + 1
        out = []
        i = 0
        for t in tabs:
            spec = t[1]
            n = 0
            if spec == "all" or spec == "unread":
                n = n_all
            elif spec == "personal":
                n = by_kind.get("user", 0) + by_kind.get("bot", 0) + by_kind.get("self", 0)
            elif spec == "groups":
                n = by_kind.get("group", 0) + by_kind.get("supergroup", 0)
            elif spec == "channels":
                n = by_kind.get("channel", 0)
            elif type(spec) is types.TupleType:
                n = hits.get(i, 0)
            elif spec == "archived":
                # archived chats are not in self.dialogs
                for r in self.archived or []:
                    if r.get("unread"):
                        n = n + 1
            out.append(n)
            i = i + 1
        return out

    def tab_rows(self, i):
        tabs = self.tabs()
        if i >= len(tabs):
            i = 0
        spec = tabs[i][1]
        ck = (i, len(tabs))
        rows = self.rows_cache.get(ck)
        if rows is not None:
            return rows
        cl = self.client
        src = self.dialogs
        rows = []
        if spec == "contacts":
            if self.contacts is not None:
                keys = list(self.contacts)
                online = []
                rest = []
                for k in keys:
                    if cl.is_online(k):
                        online.append(k)
                    else:
                        rest.append(k)
                for k in online + rest:
                    rows.append({"key": k, "preview": to_u(cl.status_text(k)), "sender": u"",
                                 "time": u"", "online": cl.is_online(k), "contact_row": 1,
                                 "unread": 0, "top": 0})
            self.rows_cache[ck] = rows
            return rows
        if spec == "all":
            ar = self.archived_row()
            if ar is not None:
                rows.append(ar)
        for r in src:
            if self.tab_match(spec, r):
                rows.append(self.decorate(r))
        self.rows_cache[ck] = rows
        return rows

    def archived_row(self):
        """The Archived entry at the top of All chats (None when nothing is archived)."""
        rows = self.archived or []
        if not rows:
            return None
        n = 0
        for r in rows:
            n = n + (r.get("unread") or 0)
        label = tr(u"%d chats") % len(rows)
        if len(rows) == 1:
            label = tr(u"1 chat")
        return {"archived_row": 1, "key": "archived", "unread": n, "mark": 0,
                "preview": label, "sender": u"", "time": u"", "top": 0, "out": 0,
                "muted": 0, "read_out": 0}

    def archived_rows(self):
        rows = []
        for r in self.archived or []:
            rows.append(self.decorate(r))
        return rows

    def archived_opened(self):
        self.update_list_menu()
        tgui.right_key(self.list_view.close_archived)
        if self.archived is None:
            self.client.get_dialogs(self.got_archived, self.load_failed, 25, None, 1)

    def archived_closed(self):
        self.update_list_menu()
        tgui.right_key(self.exit, u"Exit")

    def dialogs_changed(self):
        self.rows_cache = {}
        self.save_cache_soon()

    def empty_text(self, tab):
        spec = self.tabs()[tab][1]
        if spec == "contacts" and self.contacts is None:
            return tr(u"Loading contacts...")
        if not self.dialogs and self.busy:
            return tr(u"Loading chats...")
        if spec == "unread":
            return tr(u"All caught up!")
        return tr(u"No chats here")

    def tab_changed(self, tab):
        spec = self.tabs()[tab][1]
        if spec == "contacts" and self.contacts is None:
            self.client.get_contacts(self.got_contacts, self.load_failed)
        elif spec != "all" and spec != "contacts" and len(self.dialogs) < 60:
            self.load_more_dialogs()
        self.update_list_menu()

    def got_contacts(self, keys):
        self.contacts = keys
        self.rows_cache = {}
        self.redraw()

    def got_archived(self, rows, more):
        # the answer starts with the pinned chats of the main list
        self.archived = [r for r in rows if r.get("folder", 1) == 1]
        self.rows_cache = {}
        if self.screen == "chats":
            self.redraw()

    def near_end(self, tab):
        spec = self.tabs()[tab][1]
        if spec != "contacts" and self.more_dialogs:
            self.load_more_dialogs()

    def load_dialogs(self):
        self.status(tr(u"Updating..."))
        self.loading_dialogs = 1
        self.client.get_dialogs(self.got_dialogs, self.load_failed, 20)
        self.client.get_filters(self.got_filters, lambda e: None)
        if self.archived is None:
            # needed for the Archived row at the top of All chats
            self.client.get_dialogs(self.got_archived, lambda e: None, 20, None, 1)

    def got_dialogs(self, rows, more):
        self.loading_dialogs = 0
        self.dialogs_time = time.time()
        self.done_wait()
        have = {}
        for r in rows:
            have[r["key"]] = 1
        for r in self.dialogs[len(rows):]:
            if not have.has_key(r["key"]):
                rows.append(r)   # keep chats from pages loaded earlier
        self.dialogs = rows
        self.more_dialogs = more
        self.dialogs_changed()
        self.redraw()

    def load_more_dialogs(self):
        if self.loading_dialogs or not self.more_dialogs or not self.dialogs:
            return
        self.loading_dialogs = 1
        self.status(tr(u"Loading more chats..."))
        self.client.get_dialogs(self.got_more_dialogs, self.load_failed, 25, self.dialogs[-1])

    def got_more_dialogs(self, rows, more):
        self.loading_dialogs = 0
        self.busy = u""
        have = {}
        for r in self.dialogs:
            have[r["key"]] = 1
        for r in rows:
            if not have.has_key(r["key"]):
                self.dialogs.append(r)
        self.more_dialogs = more and len(self.dialogs) < 400
        self.dialogs_changed()
        self.redraw()

    def got_filters(self, filters):
        self.filters = filters
        self.dialogs_changed()
        self.redraw()

    def load_failed(self, e):
        self.loading_dialogs = 0
        self.loading_older = 0
        self.done_wait()
        self.log("load failed: " + to_b(err_msg(e)))
        self.show_toast(tr(u"Could not load"), err_msg(e))

    def dialog_for(self, key):
        for d in self.dialogs:
            if d["key"] == key:
                return d
        return None

    # ---------------------------------------------------------- chat list screen

    def show_chats(self):
        self.pages = []
        self.screen = "chats"
        self.chat_key = None
        self.list_view.archived = 0
        self.set_screen("large")
        self.view = self.list_view
        self.view.show()
        self.update_list_menu()
        tgui.right_key(self.exit, u"Exit")

    def update_list_menu(self):
        if self.screen != "chats":
            return
        m = [(tr(u"Open chat"), self.open_selected),
             (tr(u"Search chats"), self.search),
             (tr(u"New chat (@username)"), self.new_chat)]
        r = self.list_view.current()
        if r is not None and not r.get("archived_row") and self.can_phone(r["key"]):
            m.append((tr(u"Call %s") % one_line(self.client.short_name(r["key"]), 20),
                      lambda self=self, k=r["key"]: self.call_peer(k)))
        if self.upload is not None:
            m.append((tr(u"Cancel upload"), self.cancel_upload))
        m = m + [(tr(u"Mark all read"), self.mark_tab_read),
                 (tr(u"Refresh"), self.refresh_all),
                 (tr(u"Connection"), self.connection),
                 (tr(u"Settings"), self.settings),
                 (tr(u"About"), self.about),
                 (tr(u"Exit"), self.exit)]
        appuifw.app.menu = m

    def open_selected(self):
        r = self.list_view.current()
        if r is not None:
            self.open_row(r)

    def open_row(self, r):
        if r.get("archived_row"):
            self.list_view.show_archived()
            return
        self.open_chat(r["key"])

    def refresh_all(self):
        self.contacts = None
        self.archived = None
        self.load_dialogs()

    def search(self):
        q = appuifw.query(tr(u"Search chats and contacts"), "text")
        if not q:
            return
        q0 = to_u(q).strip()
        q = q0.lower()
        found = []
        seen = {}
        for r in self.dialogs + (self.archived or []):
            if to_u(self.client.peer_name(r["key"])).lower().find(q) >= 0:
                found.append(r["key"])
                seen[r["key"]] = 1
        for k in (self.contacts or []):
            if not seen.has_key(k) and to_u(self.client.peer_name(k)).lower().find(q) >= 0:
                found.append(k)
        if not found:
            if appuifw.query(u"No chat found. Look up " + q0 + u" on Telegram?", "query"):
                self.lookup(to_b(q0))
            return
        names = []
        for k in found:
            names.append(one_line(self.client.peer_name(k), 40))
        i = appuifw.selection_list(names, 1)
        if i is not None:
            self.open_chat(found[i])

    def find_rows(self, text):
        """Touch search: list rows of the chats and contacts whose name holds text."""
        q0 = to_u(text).strip()
        q = q0.lower()
        if not q:
            return []
        cl = self.client
        rows = []
        seen = {}
        for r in self.dialogs + (self.archived or []):
            k = r["key"]
            if not seen.has_key(k) and to_u(cl.peer_name(k)).lower().find(q) >= 0:
                seen[k] = 1
                rows.append(self.decorate(r))
        for k in self.contacts or []:
            if not seen.has_key(k) and to_u(cl.peer_name(k)).lower().find(q) >= 0:
                rows.append({"key": k, "preview": to_u(cl.status_text(k)), "sender": u"",
                             "time": u"", "online": cl.is_online(k), "contact_row": 1,
                             "unread": 0, "top": 0})
        rows.append({"key": "look", "look": q0})
        return rows

    def new_chat(self):
        if DROID[0] is not None:
            sets().new_message(self)
            return
        name = appuifw.query(tr(u"Username or t.me link"), "text")
        if name:
            self.lookup(to_b(name).strip())

    def lookup(self, name):
        """@name, name, or a t.me link: t.me/name opens it, t.me/+HASH or
        t.me/joinchat/HASH asks to join a private group or channel."""
        name = name.strip()
        if DROID[0] is not None and px().offer(self, name):
            return
        low = name.lower()
        for pre in ("https://", "http://"):
            if low[:len(pre)] == pre:
                name = name[len(pre):]
                low = low[len(pre):]
        for pre in ("t.me/", "telegram.me/", "telegram.dog/"):
            if low[:len(pre)] == pre:
                name = name[len(pre):]
                low = low[len(pre):]
                break
        h = None
        if name[:1] == "+":
            h = name[1:]
        elif low[:9] == "joinchat/":
            h = name[9:]
        if h is not None:
            h = h.split("/")[0].split("?")[0]
            if h and appuifw.query(u"Join this group or channel by its invite link?", "query"):
                self.join_link(h)
            return
        if low[:12] == "addstickers/" and self.shop() is not None:
            self.shop().open_pack({"_": "inputStickerSetShortName",
                                   "short_name": name[12:].split("/")[0].split("?")[0]})
            return
        name = name.split("/")[0].split("?")[0]
        self.status(tr(u"Looking up..."))
        self.client.resolve_username(name, lambda key, self=self: (self.done_wait(),
                                                                   self.open_chat(key)),
                                     self.load_failed)

    def join_link(self, link_hash):
        self.status(u"Joining...")

        def ok(key, self=self):
            self.done_wait()
            self.refresh_needed()
            if key is None:
                self.show_toast(u"Request sent", u"The admins will let you in")
            else:
                self.open_chat(key)

        def fail(e, self=self):
            self.done_wait()
            t = str(e)
            if t.find("INVITE_REQUEST_SENT") >= 0:
                self.show_toast(u"Request sent", u"The admins will let you in")
            elif t.find("USER_ALREADY_PARTICIPANT") >= 0:
                appuifw.note(u"You're already in this chat.", "info")
            elif t.find("INVITE_HASH") >= 0:
                appuifw.note(u"This invite link is expired or wrong.", "error")
            else:
                self.load_failed(e)
        self.client.join_invite(link_hash, ok, fail)

    def mark_one(self, r):
        """Marks one chat of the list as read."""
        d = self.dialog_for(r["key"])
        if d is not None:
            d["unread"] = 0
            d["mark"] = 0
        self.dialogs_changed()
        self.redraw()
        self.client.mark_read(r["key"], r.get("top", 0))

    MARK_GAP = 0.4        # seconds between readHistory calls (no flood wait on a big folder)

    def mark_tab_read(self):
        """Options > Mark all read: every unread chat of the open tab (or Archived)."""
        todo = []
        for r in self.list_view.rows():
            if r.get("unread") and not r.get("contact_row") and not r.get("archived_row"):
                todo.append((r["key"], r.get("top", 0)))
        if not todo:
            self.show_toast(tr(u"Mark all read"), tr(u"All caught up!"))
            return
        if not appuifw.query(tr(u"Mark %d chats as read?") % len(todo), "query"):
            return
        for key, top in todo:
            d = self.dialog_for(key)
            if d is not None:
                d["unread"] = 0
                d["mark"] = 0
        self.dialogs_changed()
        self.redraw()
        self.mark_next(todo, len(todo))

    def mark_next(self, todo, n):
        if not todo:
            self.show_toast(tr(u"Done"), tr(u"%d chats marked as read") % n)
            return
        key, top = todo[0]
        self.client.mark_read(key, top)
        self.net.later(self.MARK_GAP, lambda self=self, rest=todo[1:], n=n: self.mark_next(rest, n))

    def can_phone(self, key):
        """A person with a visible number, and not yourself (Saved Messages)."""
        if key[0] != "u":
            return 0
        p = self.client.peer(key)
        return p.get("kind") != "self" and bool(p.get("phone"))

    def call_peer(self, key):
        p = self.client.peer(key)
        phone = p.get("phone")
        if not phone:
            appuifw.note(u"This person doesn't share a phone number with you. "
                         u"Telegram voice calls aren't possible on this phone.", "info")
            return
        num = u"+" + to_u(phone)
        if appuifw.query(u"Call " + to_u(p["name"]) + u" at " + num +
                         u" (normal phone call)?", "query"):
            try:
                import telephone
                telephone.dial(num)
            except:
                appuifw.note(u"Cannot dial: " + err_text(), "error")

    # ---------------------------------------------------------- one chat

    def chat_messages(self, key):
        return self.msgs.get(key, [])

    def read_out(self, key):
        d = self.dialog_for(key)
        v = self.read_outs.get(key, 0)
        if d is not None:
            v = max(v, d.get("read_out", 0))
        return v

    def quote_for(self, key, mid):
        for m in self.msgs.get(key, []):
            if m["id"] == mid:
                t = m["text"]
                if m["media"]:
                    t = m["media"]
                return (to_u(m["from"]), to_u(t))
        return (tr(u"Reply"), u"to an earlier message")

    def draft_preview(self, key):
        d = self.drafts.get(key)
        if d:
            return one_line(d, 80)
        return u""

    def chat_empty_text(self):
        if self.busy:
            return tr(u"Loading messages...")
        return tr(u"No messages here yet")

    def open_chat(self, key):
        if key is None:
            return
        if self.client.peer(key).get("forum"):
            self.show_topics(key)
            return
        self.open_chat_view(key)

    # ---------------------------------------------------------- forum topics

    def show_topics(self, key):
        """A forum group opens on its list of topics; a topic opens as a chat."""
        self.leave_topic()
        self.chat_key = key
        self.screen = "topics"
        if DROID[0] is None:
            self.set_screen("normal")
        else:
            self.topics_listbox()
        appuifw.app.title = to_u(self.client.peer_name(key))
        appuifw.app.menu = [(tr(u"Open topic"), self.open_topic_selected),
                            (tr(u"Refresh"), lambda self=self, k=key: self.show_topics(k)),
                            (tr(u"Back to chats"), self.back_to_chats)]
        tgui.right_key(self.back_to_chats)
        if self.topic_rows and self.topic_rows[0].get("key") == key:
            self.topics_listbox()
        self.status(tr(u"Loading topics..."))
        self.client.get_topics(key, lambda rows, self=self, key=key: self.got_topics(key, rows),
                               self.load_failed)

    def got_topics(self, key, rows):
        self.done_wait()
        if not rows:
            rows = [{"id": 1, "title": "General", "unread": 0, "top": 0, "preview": "",
                     "date": 0, "closed": 0, "pinned": 0}]
        for r in rows:
            r["key"] = key
        self.topic_rows = rows
        if self.screen == "topics" and self.chat_key == key:
            self.topics_listbox()

    def topic_lines(self, r):
        title = to_u(r["title"])
        if r.get("closed"):
            title = title + u" (" + tr(u"closed") + u")"
        sub = to_u(r.get("preview") or "")
        if r.get("unread"):
            sub = u"(%d) " % r["unread"] + sub
        return (one_line(title, 40), one_line(sub, 60))

    def topics_listbox(self):
        if DROID[0] is not None:
            v = self.view
            if not isinstance(v, DROID[0].Topics) or v.key_ != self.chat_key:
                self.view = DROID[0].Topics(self, self.chat_key)
                self.view.show()
            else:
                v.draw()
            return
        items = []
        for r in self.topic_rows:
            items.append(self.topic_lines(r))
        self.topic_box = appuifw.Listbox(items, self.open_topic_selected)
        appuifw.app.body = self.topic_box

    def open_topic_selected(self):
        box = getattr(self, "topic_box", None)
        if box is None or not self.topic_rows or self.screen != "topics":
            return
        i = box.current()
        if 0 <= i < len(self.topic_rows):
            self.open_topic(self.topic_rows[i])

    def open_topic(self, r):
        key = r["key"]
        self.leave_topic()
        self.topic = r
        self.client.topic_of[key] = r["id"]
        self.msgs[key] = []          # one topic's messages at a time
        self.older[key] = 1
        self.open_chat_view(key)

    def leave_topic(self):
        t = self.topic
        if t is None:
            return
        self.topic = None
        if self.client.topic_of.has_key(t["key"]):
            del self.client.topic_of[t["key"]]
        if self.msgs.has_key(t["key"]):
            del self.msgs[t["key"]]

    def open_chat_view(self, key):
        self.chat_key = key
        self.screen = "chat"
        self.set_screen("large")
        self.view = tgui.ChatView(self, key)
        self.chat_view = self.view
        self.view.show()
        self.update_chat_menu()
        tgui.right_key(self.chat_back)
        self.reload_chat()
        self.load_pinned(key)

    # ---------------------------------------------------------- pinned message

    def pinned_slot(self, key):
        return "%s/%d" % (key, self.client.topic_of.get(key, 0))

    def pinned_msg(self, key):
        """The chat's newest pinned message for the banner, or None (also while unknown)."""
        return self.pinned.get(self.pinned_slot(key))

    def load_pinned(self, key):
        """One messages.search (filter Pinned, limit 1) the first time a chat opens."""
        slot = self.pinned_slot(key)
        if self.pinned.has_key(slot):
            return

        def ok(msgs, self=self, key=key, slot=slot):
            m = None
            if msgs:
                m = msgs[0]
            self.pinned[slot] = m
            if self.screen == "chat" and self.chat_key == key and self.pinned_slot(key) == slot:
                self.update_chat_menu()
                self.redraw()

        def err(e, self=self):
            self.log("pinned: " + to_b(err_msg(e)))   # no banner; not worth a toast
        self.client.search_messages(key, "", ok, err, 1, 0, "inputMessagesFilterPinned")

    def pinned_changed(self, key):
        """A message was pinned or unpinned in key: fetch the banner again."""
        for slot in self.pinned.keys():
            if slot.split("/")[0] == key:
                del self.pinned[slot]
        if self.screen == "chat" and self.chat_key == key:
            self.load_pinned(key)

    def pin_message(self, m, on):
        self.client.set_pinned_message(self.chat_key, m["id"], on, lambda self=self,
                                       k=self.chat_key: self.pinned_changed(k), self.load_failed)

    def jump_pinned(self):
        m = self.pinned_msg(self.chat_key)
        if m is not None:
            self.jump_to_message(self.chat_key, m["id"])

    def update_chat_menu(self):
        key = self.chat_key
        m = []
        if self.client.can_write(key):
            m.append((tr(u"Write message"), self.compose))
        m.append((tr(u"Reply to selected"), self.reply_selected))
        m.append((tr(u"Selected message"), self.selected_menu))
        m.append((tr(u"Read selected message"), self.read_selected))
        m.append((tr(u"Search in chat"), self.search_chat))
        if self.pinned_msg(key) is not None:
            m.append((tr(u"Pinned message"), self.jump_pinned))
        if key[0] == "u" and self.client.peer(key)["kind"] == "user":
            m.append((tr(u"Telegram call"), lambda self=self, k=key: self.telegram_call(k)))
            m.append((tr(u"Video call"), lambda self=self, k=key: self.telegram_call(k, 1)))
        if self.can_phone(key):
            m.append((tr(u"Call %s") % one_line(self.client.short_name(key), 20),
                      lambda self=self, k=key: self.call_peer(k)))
        if self.upload is not None:
            m.append((tr(u"Cancel upload"), self.cancel_upload))
        elif self.client.can_write(key):
            m.append((tr(u"Attach file"), self.attach_file))
            if voice.native() is not None:
                m.append((tr(u"Record voice message"), self.record_voice))
            m.append((tr(u"Send voice note"), lambda self=self: self.attach_file("voice")))
            m.append((tr(u"Send video note"), lambda self=self: self.attach_file("video")))
            m.append((tr(u"Send sticker"), self.pick_sticker_pack))
        m = m + [(tr(u"Load older messages"), self.load_older),
                 (tr(u"Jump to latest"), self.jump_latest),
                 (tr(u"View profile"), self.view_profile),
                 (tr(u"Text size"), self.pick_text_size),
                 (tr(u"Refresh"), self.reload_chat)]
        if DROID[0] is not None:
            m = m + sets().clear_items(self, key)
        p = self.client.peer(key)
        if key[0] == "h" and p.get("left"):
            m.append((u"Join " + self.kind_word(key), self.join_current))
        elif key[0] in ("h", "c") and not p.get("left"):
            m.append((u"Leave " + self.kind_word(key), self.leave_current))
        if self.topic is not None:
            m.append((tr(u"Back to topics"), self.back_to_chats))
        else:
            m.append((tr(u"Back to chats"), self.back_to_chats))
        appuifw.app.menu = m

    def kind_word(self, key):
        if self.client.peer(key).get("kind") == "channel":
            return u"channel"
        return u"group"

    def join_current(self):
        key = self.chat_key
        self.status(u"Joining...")

        def ok(res, self=self, key=key):
            self.done_wait()
            self.show_toast(u"Joined", to_u(self.client.peer_name(key)))
            self.refresh_needed()
            if self.screen == "chat" and self.chat_key == key:
                self.update_chat_menu()
        self.client.join_chat(key, ok, self.load_failed)

    def leave_current(self):
        key = self.chat_key
        if DROID[0] is not None:
            sets().leave_chat(self, key)
            return
        if not appuifw.query(u"Leave " + to_u(one_line(self.client.peer_name(key), 30)) +
                             u"?", "query"):
            return
        self.status(u"Leaving...")

        def ok(res, self=self, key=key):
            self.done_wait()
            self.show_toast(u"Left", to_u(self.client.peer_name(key)))
            self.refresh_needed()
            if self.screen == "chat" and self.chat_key == key:
                self.back_to_chats()
        self.client.leave_chat(key, ok, self.load_failed)

    def reload_chat(self):
        key = self.chat_key
        if not self.msgs.get(key):
            self.status(tr(u"Loading messages..."))
        self.client.get_history(key, lambda msgs, self=self, key=key,
                                t=self.client.topic_of.get(key, 0):
                                self.got_page(key, t, msgs, 0), self.load_failed)

    def got_page(self, key, topic, msgs, older):
        """got_history, unless the forum topic changed while the page was loading."""
        if self.client.topic_of.get(key, 0) != topic:
            self.done_wait()
            self.loading_older = 0
            return
        self.got_history(key, msgs, older)

    def load_older(self):
        key = self.chat_key
        msgs = self.msgs.get(key, [])
        if self.loading_older or not msgs or not self.older.get(key, 1):
            return
        self.loading_older = 1
        self.status(tr(u"Loading older..."))
        self.client.get_history(key, lambda m, self=self, key=key,
                                t=self.client.topic_of.get(key, 0):
                                self.got_page(key, t, m, 1), self.load_failed,
                                offset_id=msgs[0]["id"])

    def got_history(self, key, msgs, older):
        self.done_wait()
        self.loading_older = 0
        old = self.msgs.get(key, [])
        view = self.view
        if older:
            self.older[key] = len(msgs) >= 20
            self.msgs[key] = msgs + old
            if isinstance(view, tgui.ChatView) and view.key_ == key and view.sel >= 0:
                view.sel = view.sel + len(msgs)
        else:
            if not old:
                self.older[key] = len(msgs) >= 20
            # keep older pages already loaded
            if old and msgs:
                first = msgs[0]["id"]
                keep = []
                for m in old:
                    if m["id"] < first:
                        keep.append(m)
                msgs = keep + msgs
            at_end = not isinstance(view, tgui.ChatView) or view.at_bottom()
            self.msgs[key] = msgs
            if isinstance(view, tgui.ChatView) and view.key_ == key and at_end:
                view.sel = len(msgs)
        # keep at most 12 chats in memory
        if len(self.msgs) > 12:
            for k in self.msgs.keys():
                if k != key and len(self.msgs) > 12:
                    del self.msgs[k]
        if key == self.chat_key:
            self.redraw()
            jm = self.jump_mid
            if jm is not None and jm[0] == key:
                if not self.focus_message(key, jm[1]):
                    self.fetch_around(key, jm[1])
            if msgs and not older:
                d = self.dialog_for(key)
                if d is None or d.get("unread") or d.get("mark"):
                    self.client.mark_read(key, msgs[-1]["id"])
                if d is not None and (d.get("unread") or d.get("mark")):
                    d["unread"] = 0
                    d["mark"] = 0
                    self.dialogs_changed()

    # ---------------------------------------------------------- search in a chat

    def search_chat(self):
        key = self.chat_key
        if key is None:
            return
        q = appuifw.query(tr(u"Search messages in this chat"), "text")
        if not q:
            return
        q = to_u(q).strip()
        if not q:
            return
        self.status(tr(u"Searching..."))
        self.client.search_messages(key, q, lambda msgs, self=self, key=key:
                                    self.got_search(key, msgs), self.load_failed)

    def got_search(self, key, msgs):
        self.done_wait()
        if key != self.chat_key:
            return
        if not msgs:
            appuifw.note(tr(u"No message found."), "info")
            return
        names = []
        for m in msgs:
            t = to_u(self.client.preview(m))
            if not t:
                t = tr(u"(no text)")
            head = self.hhmm(m["date"])
            if self.client.is_group(key) and m.get("from_key") and not m["out"]:
                head = head + u" " + to_u(self.client.short_name(m["from_key"]))
            names.append(one_line(head + u"  " + t, 70))
        i = appuifw.selection_list(names, 1)
        if i is not None:
            self.jump_to_message(key, msgs[i]["id"])

    def jump_to_message(self, key, mid):
        """Show a message in its chat, loading the page around it when needed."""
        self.jump_mid = (key, mid)
        if self.screen != "chat" or self.chat_key != key:
            self.open_chat(key)
            return
        if self.focus_message(key, mid):
            return
        self.fetch_around(key, mid)

    def focus_message(self, key, mid):
        view = self.view
        if not isinstance(view, tgui.ChatView) or view.key_ != key:
            return 0
        msgs = self.msgs.get(key, [])
        for i in range(len(msgs)):
            if msgs[i]["id"] == mid:
                self.jump_mid = None
                if DROID[0] is not None:
                    view.go_to(i)            # scrolls there and lights it up
                else:
                    view.sel = i
                view.draw()
                return 1
        return 0

    def fetch_around(self, key, mid):
        self.status(tr(u"Finding message..."))
        self.client.get_history(key, lambda msgs, self=self, key=key:
                                self.got_around(key, msgs), self.load_failed,
                                offset_id=mid + 1)

    def got_around(self, key, msgs):
        self.done_wait()
        byid = {}
        for m in self.msgs.get(key, []):
            byid[m["id"]] = m
        for m in msgs:
            byid[m["id"]] = m
        ids = byid.keys()
        ids.sort()
        merged = []
        for i in ids:
            merged.append(byid[i])
        self.msgs[key] = merged
        jm = self.jump_mid
        self.jump_mid = None
        if jm is not None and jm[0] == key and not self.focus_message(key, jm[1]):
            appuifw.note(tr(u"That message is not available any more."), "info")
        if key == self.chat_key:
            self.redraw()

    def jump_latest(self):
        if isinstance(self.view, tgui.ChatView):
            self.view.sel = len(self.chat_messages(self.chat_key))
            self.view.up_px = 0.0
            self.view.draw()

    def selected_message(self):
        if isinstance(self.view, tgui.ChatView):
            return self.view.selected()
        return None

    def reply_selected(self):
        m = self.selected_message()
        if m is None:
            appuifw.note(tr(u"Select a message with up/down first."), "info")
            return
        self.compose(m["id"])

    def read_selected(self):
        m = self.selected_message()
        if m is None:
            appuifw.note(tr(u"Select a message with up/down first."), "info")
            return
        self.show_text(m)

    def message_tap(self, m):
        """Touch: a tap on a message opens what it holds (picture, voice, file),
        otherwise the same menu as a long press."""
        fi = m.get("file")
        au = m.get("audio")
        video = bool(fi and fi.get("mime", "")[:6] == "video/")
        tune = self.tune(m)
        for x in (au, fi):
            if x and self.cancel_download(x["id"]):
                return
        if tune is not None:
            self.play_here(tune)
        elif m.get("st") and m["st"]["set"] is not None and self.shop() is not None:
            self.shop().open_pack(m["st"]["set"])
        elif m.get("photo") and not video:
            self.view_photo(m)
        elif self.plays_here(m):
            self.play_video(m)
        elif au and au.get("voice") and voice.native() is not None:
            self.play_voice(m)      # inside the chat
        elif au and tgclient.audio_playable(au):
            self.play_audio(m)
        elif not au and fi and fileinfo.is_audio(fi["name"]) and tgclient.audio_playable(fi):
            f = dict(fi)                 # music sent as a file
            f["title"] = to_u(fi["name"])
            self.play_audio({"id": m["id"], "audio": f})
        elif au or video or fi:
            self.open_media(m)
        else:
            self.message_menu(m)

    def list_row_menu(self):
        """Touch: long press on a chat shows the Options menu for it."""
        if self.screen != "chats":
            return
        m = appuifw.app.menu
        items = []
        acts = []
        for it in m:
            if len(it) == 2 and callable(it[1]):
                items.append(it[0])
                acts.append(it[1])
        if not items:
            return
        i = appuifw.popup_menu(items)
        if i is not None:
            acts[i]()

    def selected_menu(self):
        m = self.selected_message()
        if m is None:
            appuifw.note(tr(u"Select a message with up/down first."), "info")
            return
        self.message_menu(m)

    def message_menu(self, m):
        items = []
        acts = []
        if self.client.can_write(self.chat_key) and not m["service"]:
            items.append(tr(u"Reply"))
            acts.append(lambda self=self, m=m: self.compose(m["id"]))
        # media first: play or open in the phone's own player / reader
        au = m.get("audio")
        fi = m.get("file")
        video = bool(fi and fi.get("mime", "")[:6] == "video/")
        tune = self.tune(m)
        if tune is not None:
            items.insert(0, tr(u"Play audio"))
            acts.insert(0, lambda self=self, t=tune: self.play_here(t))
        elif au and tgclient.audio_playable(au) and not (au.get("voice") and
                                                       voice.native() is not None):
            items.insert(0, tr(u"Play audio"))
            acts.insert(0, lambda self=self, m=m: self.play_audio(m))
        elif au and au.get("voice"):
            items.insert(0, tr(u"Play voice message"))
            acts.insert(0, lambda self=self, m=m: self.play_voice(m))
        elif au or video:
            label = tr(u"Play voice message")
            if video:
                label = tr(u"Play video")
            items.insert(0, label)
            if self.plays_here(m):
                acts.insert(0, lambda self=self, m=m: self.play_video(m))
            else:
                acts.insert(0, lambda self=self, m=m: self.open_media(m))
        elif fi:
            items.insert(0, tr(u"Open file"))
            acts.insert(0, lambda self=self, m=m: self.open_media(m))
        if m.get("st") and self.shop() is not None:
            import stickers
            for label, act in stickers.sticker_lines(self.shop(), m["st"]):
                items.append(label)
                acts.append(act)
        if m.get("poll"):
            items.append(tr(u"Poll results"))
            acts.append(lambda self=self, m=m: self.show_poll(m))
            if not m["poll"].get("closed") and self.client.can_write(self.chat_key):
                items.append(tr(u"Vote in poll"))
                acts.append(lambda self=self, m=m: self.vote_poll(m))
        if DROID[0] is not None:
            for link in px().links(m)[:3]:
                items.insert(0, tr(u"Use this proxy"))
                acts.insert(0, lambda self=self, l=link: px().offer(self, l))
        if m.get("buttons"):
            items.append(tr(u"Bot buttons"))
            acts.append(lambda self=self, m=m: self.bot_buttons(m))
        if not m["service"]:
            items.append(tr(u"Forward"))
            acts.append(lambda self=self, m=m: self.forward_message(m))
        if m.get("photo") and not video:
            items.append(tr(u"View picture"))
            acts.append(lambda self=self, m=m: self.view_photo(m))
        if m.get("photo_file"):
            items.append(tr(u"Save picture (original)"))
            acts.append(lambda self=self, m=m: self.save_photo(m))
        if au and tgclient.audio_playable(au):
            items.append(tr(u"Save audio"))
            acts.append(lambda self=self, m=m: self.save_audio(m))
        elif fi:
            label = tr(u"Save file")
            if au:
                label = tr(u"Save voice message")
            elif video:
                label = tr(u"Save video")
            items.append(label)
            acts.append(lambda self=self, m=m: self.save_file(m))
        if DROID[0] is None:                 # the touch chat shows every message in full
            items.append(tr(u"Read full message"))
            acts.append(lambda self=self, m=m: self.show_text(m))
        # Telegram does not mark your own notes in Saved Messages as outgoing
        me = "u%d" % (self.client.me or 0)
        mine = m["out"] or (self.chat_key == me and m.get("from_key") == me and not m.get("fwd"))
        if mine and not m["service"] and not m["media"] and m["text"]:
            items.append(tr(u"Edit"))
            acts.append(lambda self=self, m=m: self.compose(0, m))
        if not m["service"] or m["out"]:
            items.append(tr(u"Delete"))
            acts.append(lambda self=self, m=m: self.delete_message(m))
            if DROID[0] is not None and m["id"] > 0:
                items.append(tr(u"Select"))
                acts.append(lambda self=self, m=m: self.view.mark(m))
        if m.get("from_key") and m["from_key"] != self.chat_key and not m["out"] and \
                m["from_key"][0] == "u":
            items.append(tr(u"Message %s") % to_u(self.client.short_name(m["from_key"])))
            acts.append(lambda self=self, k=m["from_key"]: self.open_chat(k))
        if DROID[0] is not None and m["id"] > 0 and not m["service"] and \
                (self.client.can_write(self.chat_key) or self.client.peer(self.chat_key).get("admin")):
            old = self.pinned_msg(self.chat_key)
            on = old is None or old["id"] != m["id"]
            items.append(tr(on and u"Pin" or u"Unpin"))
            acts.append(lambda self=self, m=m, on=on: self.pin_message(m, on))
        if m["text"] and not m["service"]:
            items.append(tr(u"Copy text"))
            acts.append(lambda self=self, m=m: self.copy_text(m))
        if self.chat_key and self.chat_key[0] == "h" and m["id"] > 0 and not m["service"]:
            items.append(tr(u"Copy link"))
            acts.append(lambda self=self, m=m: self.copy_link(m))
        # reactions in Saved Messages are tags, which only Premium accounts can add
        if m["id"] and not m["service"] and (self.chat_key != me or
                                             self.client.peer(me).get("premium")):
            items.append(tr(u"React"))
            acts.append(lambda self=self, m=m: self.react(m))
        if (tgui.DARK or DROID[0] is not None) and isinstance(self.view, tgui.ChatView):
            self.view.open_sheet(items, acts)
            return
        i = appuifw.popup_menu(items)
        if i is not None:
            acts[i]()

    def copy_text(self, m):
        """Copy into RetroTele's own clipboard: PyS60 1.4.5 has no system one, so
        Copy here and Paste in the message box."""
        text = m.get("text") or u""
        if not text:
            appuifw.note(tr(u"Nothing to copy."), "info")
            return
        self.put_clipboard(text)

    def put_clipboard(self, text):
        self.clipboard = to_u(text)
        try:
            import tgbox
            tgbox.clip(self.clipboard)
        except:
            pass                   # no system clipboard on this build
        if DROID[0] is not None:
            self.show_toast(tr(u"Copied"), tr(u"Hold the message field to paste it."))
            return
        self.show_toast(tr(u"Copied"), u"Paste it with Options > Paste while writing")

    def clip_text(self):
        """What can be pasted: the phone's clipboard, else what was copied in RetroTele."""
        try:
            import tgbox
            return tgbox.clip() or self.clipboard
        except:
            return self.clipboard

    def copy_link(self, m):
        """t.me link of a message in a channel or supergroup (channels.exportMessageLink)."""
        key = self.chat_key
        self.status(tr(u"Getting link..."))

        def ok(link, self=self):
            self.done_wait()
            if link:
                self.put_clipboard(link)
            else:
                self.show_toast(tr(u"Copy link"), tr(u"Could not load"))
        self.client.message_link(key, m["id"], ok, self.load_failed)

    def cache_files(self):
        """Thumbnails and playback copies: the files right in the media folder.
        Saved files live in its subfolders (Pictures, Sounds...) and are kept."""
        out = []
        base = self.media.folder
        try:
            names = os.listdir(base)
        except:
            names = []
        for n in names:
            p = base + n
            if os.path.isfile(p):
                out.append(p)
        if self.shop() is not None:
            out = out + self.stick.files()
        return out

    def clear_cache(self):
        files = self.cache_files()
        size = 0
        for p in files:
            try:
                size = size + os.path.getsize(p)
            except:
                pass
        if not files:
            if DROID[0] is not None:
                self.show_toast(tr(u"Clear cache"), tr(u"The cache is empty."))
            else:
                appuifw.note(tr(u"The cache is empty."), "info")
            return
        text = tr(u"Delete cached pictures and audio (%s)? Saved files stay.") % tgui.file_size(size)
        if DROID[0] is not None:
            sets().ask(self, tr(u"Clear cache"), text, tr(u"Delete"),
                       lambda tick, self=self, files=files: self.wipe_cache(files))
        elif appuifw.query(text, "query"):
            self.wipe_cache(files)

    def wipe_cache(self, files):
        self.media.drop_jobs()
        if self.stick is not None:
            self.stick.forget()
        freed = 0
        for p in files:
            try:
                n = os.path.getsize(p)
                os.remove(p)
                freed = freed + n
            except:
                pass             # in use (a playing track): left for next time
        text = tr(u"Cache cleared: %s freed.") % tgui.file_size(freed)
        if DROID[0] is not None:
            self.show_toast(tr(u"Clear cache"), text)
            self.redraw()
        else:
            appuifw.note(text, "info")

    # Telegram's default reactions as UTF-8 bytes: the phone's unicode type is
    # UCS-2, so an astral emoji decoded here would be two bogus code points
    REACTION_FALLBACK = ("\xf0\x9f\x91\x8d", "\xe2\x9d\xa4", "\xf0\x9f\x94\xa5",
                         "\xf0\x9f\xa5\xb0", "\xf0\x9f\x91\x8f", "\xf0\x9f\x98\x81",
                         "\xf0\x9f\xa4\x94", "\xf0\x9f\xa4\xaf", "\xf0\x9f\x98\xb1",
                         "\xf0\x9f\xa4\xac", "\xf0\x9f\x98\xa2", "\xf0\x9f\x98\x8d",
                         "\xf0\x9f\xa4\xa9", "\xf0\x9f\x98\xae", "\xf0\x9f\x98\xa1",
                         "\xf0\x9f\x98\x85", "\xf0\x9f\xa4\xa3", "\xf0\x9f\xa5\xb2",
                         "\xf0\x9f\xa4\x97", "\xf0\x9f\x92\xa9")

    def react(self, m):
        """Open the reaction strip for this message. Replacing the app body while a
        popup menu is still closing crashes S60, so it is queued just after it."""
        if DROID[0] is not None and isinstance(self.view, tgui.ChatView):
            self.view.react_grid(m)
            return
        self.log("react: opening strip, chat %s message %s" % (self.chat_key, m["id"]))
        self.net.later(0.25, lambda self=self, m=m: self.show_react_strip(m))

    def show_react_strip(self, m):
        try:
            self.screen = "react"
            self.set_screen("large")
            v = tgui.ReactView(self, self.chat_key, m)
            self.view = v
            v.show()
            appuifw.app.menu = [(u"Send reaction", v.choose), (tr(u"Back"), self.close_react)]
            tgui.right_key(self.close_react)
            self.log("react: strip shown, %d emoji" % len(v.emojis))
        except:
            self.log("react: " + err_text())
            self.back_to_chat()
            self.show_toast(tr(u"React"), u"Could not open the reaction bar")

    stick = None               # stickers.Shop, see shop()

    def shop(self):
        """Stickers as pictures (stickers.py): touch phones with a graphics chip, else None."""
        if DROID[0] is None or DROID[0].glview.STAGE.lib is None:
            return None
        if self.stick is None:
            import stickers
            self.stick = stickers.Shop(self)
        return self.stick

    def stickers_changed(self, what):
        """Another device changed "sets", "Recent" or "Faved"."""
        if self.stick is not None:
            self.stick.stale(what)
        elif what == "sets":
            self.sticker_sets = None

    def pick_sticker_pack(self):
        """Your installed sticker packs, then one pack as a strip to send from."""
        if self.shop() is not None and isinstance(self.view, tgui.ChatView):
            self.view.stickers("stickers")
            return
        if self.sticker_sets is not None:
            self.got_sticker_sets(self.sticker_sets)
            return
        self.status(tr(u"Loading stickers..."))
        self.client.get_sticker_sets(self.got_sticker_sets, self.load_failed)

    def got_sticker_sets(self, sets):
        self.done_wait()
        self.sticker_sets = sets
        if self.screen != "chat":
            return
        if not sets:
            appuifw.note(tr(u"No sticker packs installed. Add some in another Telegram app."), "info")
            return
        names = []
        for st in sets:
            names.append(one_line(to_u(st["title"]), 30) + u" (%d)" % st["count"])
        if DROID[0] is not None:
            items = []
            for i in range(len(sets)):
                items.append((names[i], lambda self=self, p=sets[i]: self.load_pack(p)))
            self.view.open_pop(DROID[0].ListPop(tr(u"Send sticker"), items))
            return
        i = appuifw.selection_list(names, 1)
        if i is None:
            return
        self.load_pack(sets[i])

    def load_pack(self, pack):
        self.status(tr(u"Loading stickers..."))
        self.client.get_sticker_set(pack, lambda stickers, self=self, pack=pack:
                                    self.net.later(0.25, lambda self=self, p=pack, s=stickers:
                                                   self.show_stickers(p, s)),
                                    self.load_failed)

    def show_stickers(self, pack, stickers):
        self.done_wait()
        if self.screen != "chat" or not stickers:
            return
        if DROID[0] is not None:
            self.view.sticker_grid(pack, stickers)
            return
        self.screen = "stickers"
        self.set_screen("large")
        v = tgui.StickerView(self, self.chat_key, pack, stickers)
        self.view = v
        v.show()
        appuifw.app.menu = [(tr(u"Send sticker"), v.choose), (tr(u"Back"), self.close_react)]
        tgui.right_key(self.close_react)

    def send_sticker(self, sticker):
        key = self.chat_key
        self.back_to_chat()
        self.jump_latest()
        self.status(tr(u"Sending..."))
        reply_to = 0
        if self.inline is not None and self.editing is None:     # its head shows above the field
            reply_to = self.reply_to
            self.reply_to = 0

        def ok(res, self=self, st=sticker):
            self.done_wait()
            if self.stick is not None:
                self.stick.used(st)
        self.client.send_sticker(key, sticker, reply_to, ok, self.send_failed)

    def close_react(self):
        self.log("react: closed without sending")
        self.back_to_chat()

    def apply_reaction(self, m, emoji):
        """Show the reaction in the bubble at once; the server's update follows a
        moment later and replaces these counts with the real ones."""
        old = None
        for r in m.get("reactions") or []:
            if r.get("chosen"):
                old = r
        rs = []
        for r in m.get("reactions") or []:
            if r is not old:
                rs.append(r)
        if emoji:
            hit = None
            for r in rs:
                if r.get("emoji") == emoji:
                    hit = r
            if hit is None:
                rs.append({"emoji": emoji, "count": 1, "chosen": 1})
            else:
                hit["chosen"] = 1
        m["reactions"] = rs

    def send_reaction(self, m, emoji):
        """Send one reaction (or remove ours, with an empty emoji)."""
        key = self.chat_key
        mid = m["id"]
        if emoji:
            self.log("react: picked %s for message %s" % (emoji, mid))
        else:
            self.log("react: picked remove for message %s" % mid)
        before = [r.copy() for r in m.get("reactions") or []]
        self.apply_reaction(m, emoji)
        shown = m["reactions"]

        def failed(e, self=self, m=m, before=before, shown=shown):
            if m.get("reactions") is shown:     # not replaced by a server update since
                m["reactions"] = before
            self.back_to_chat()
            self.send_failed(e)

        def ok(res, self=self, m=m):
            self.done_wait()
            self.log("react: sent, bubble now has %d reactions" %
                     len(m.get("reactions") or []))
            self.back_to_chat()
        self.status(tr(u"Reacting..."))
        self.client.send_reaction(key, mid, emoji, ok, failed)

    def typing_changed(self, key):
        """Show the typing line at once, then redraw when it expires.
        The chat list caches its rows, so the cache is dropped too."""
        self.rows_cache = {}
        self.log("typing: %s -> %s (screen %s, chat %s)" % (
            key, self.client.typing_text(key), getattr(self, "screen", "?"), self.chat_key))
        self.redraw_soon()
        self.net.later(7, self.typing_expired)

    def typing_expired(self):
        self.rows_cache = {}
        self.log("typing: cleared")
        self.redraw_soon()

    def reactions_changed(self, key, mid, rs):
        n = -1
        for m in self.msgs.get(key, []):
            if m["id"] == mid:
                n = len(rs)
                m["reactions"] = rs
        self.log("react: update %s message %s -> %d reactions (screen %s)" % (
            key, mid, n, getattr(self, "screen", "?")))
        if key == self.chat_key:
            self.redraw_soon()

    def media_path(self, info):
        """Playback cache inside the media folder; saving uses save_path()."""
        return self.media.folder + info["id"] + "." + info["ext"]

    SAVE_FOLDERS = {"image": u"Pictures", "video": u"Videos", "audio": u"Sounds"}

    def save_folder(self, kind):
        """The folder chosen in Settings, or Pictures / Videos / Sounds / Files inside the
        media folder, made on demand."""
        d = self.cfg.get("save_dir")
        if d:
            try:
                if not os.path.isdir(d[:-1]):
                    os.mkdir(d[:-1])
                return d
            except:                           # that memory card is not in the phone
                self.log("save folder: " + str(sys.exc_info()[1]))
        name = tr(self.SAVE_FOLDERS.get(kind, tr(u"Files")))
        base = self.media.folder + name.encode("utf-8")
        try:
            if not os.path.isdir(base):
                os.mkdir(base)
        except:
            self.log("save folder: " + str(sys.exc_info()[1]))
            return self.media.folder
        return base + os.sep

    def save_name(self, name, fallback):
        """The sender's own file name, made safe for a memory card."""
        if not name:
            name = fallback
        name = to_u(name)
        try:
            name = fileinfo.base_name(name)
        except:
            pass
        out = []
        for c in name:
            if c in u"\\/:*?\"<>|" or ord(c) < 32:
                out.append(u"_")
            else:
                out.append(c)
        name = u"".join(out).strip()
        if not name:
            name = to_u(fallback)
        try:
            return name.encode("utf-8")
        except:
            return name

    def save_path(self, info, kind, fallback):
        """Where a saved file goes: Media/Pictures, Videos, Sounds or Files, with
        the name it had. Returns (path, already_saved)."""
        folder = self.save_folder(kind)
        base = self.save_name(info.get("name") or "", fallback)
        path = folder + base
        n = 2
        while os.path.exists(path):
            if os.path.getsize(path) == info.get("size", 0):
                return path, 1
            dot = base.rfind(".")
            if dot > 0:
                path = folder + base[:dot] + " (" + str(n) + ")" + base[dot:]
            else:
                path = folder + base + " (" + str(n) + ")"
            n = n + 1
        return path, 0

    def file_target(self, info):
        """save_path() for a video, document or voice note."""
        name = to_u(info.get("name") or "")
        kind = "file"
        if info.get("voice") or fileinfo.is_audio(name):
            kind = "audio"
        elif fileinfo.is_video(name):
            kind = "video"
        elif fileinfo.is_image(name):
            kind = "image"
        fallback = "file_" + str(info.get("id")) + "." + (info.get("ext") or "bin")
        return self.save_path(info, kind, fallback)

    def save_file(self, m):
        """Save a video, document or voice note to Pictures/Videos/Sounds/Files."""
        info = m.get("file")
        if not info:
            appuifw.note(tr(u"This message has no file to save."), "info")
            return
        path, saved = self.file_target(info)
        if saved:
            self.already(path)
            return
        self.download_to(info, path, tr(u"Saved"))

    def already(self, path):
        if DROID[0] is not None:
            self.show_toast(tr(u"Already saved:"), to_u(path))
        else:
            appuifw.note(tr(u"Already saved:") + u"\n" + to_u(path), "info")

    def save_photo(self, m):
        """Save the original-size photo, not the small preview the chat shows."""
        info = m.get("photo_file")
        if not info:
            appuifw.note(tr(u"This message has no picture to save."), "info")
            return
        if (info.get("name") or "") == "photo.jpg":
            # Telegram's generic photo name: number them so two do not collide
            info = dict(info)
            info["name"] = ""
        path, saved = self.save_path(info, "image",
                                     time.strftime("photo_%Y-%m-%d_%H-%M-%S.jpg",
                                                   time.gmtime(m["date"] + self.tz)))
        if saved:
            self.already(path)
            return
        self.download_to(info, path, tr(u"Picture saved"))

    def save_audio(self, m):
        """Save a music file to Media/Sounds with its own name."""
        info = m.get("audio")
        if not info:
            appuifw.note(tr(u"This message has no audio to save."), "info")
            return
        fallback = to_u(info.get("title") or "audio") + u"." + (info.get("ext") or "mp3")
        path, saved = self.save_path(info, "audio", fallback)
        if saved:
            self.already(path)
            return
        self.download_to(info, path, tr(u"Audio saved"))

    def open_media(self, m):
        """Open a video, voice note or document with the phone's own application:
        its video or music player, PDF reader or zip manager."""
        info = m.get("file") or m.get("audio")
        if not info:
            appuifw.note(tr(u"This message has nothing to open."), "info")
            return
        path, saved = self.file_target(info)
        if saved:
            self.open_in_phone(path)
            return
        self.download_to(info, path, tr(u"Saved"), self.open_in_phone)

    def open_in_phone(self, path):
        """Hand a saved file to the app the phone has registered for it."""
        try:
            lock = e32.Ao_lock()
            h = appuifw.Content_handler(lambda: lock.signal())
            try:
                h.open_standalone(to_u(path))
            except AttributeError:
                h.open(to_u(path))
            return
        except:
            self.log("open %s: %s" % (path, str(sys.exc_info()[1])))
        appuifw.note(u"No app on this phone opens that file.\nIt is saved in:\n" +
                     to_u(path), "info")

    def fetch_file(self, info, path, ok, fail, progress=None):
        """client.download() with a line in self.downloads: the chat shows how far it is, and
        cancel_download() ends it."""
        id = info["id"]
        d = {"done": 0, "size": info.get("size", 0), "path": path, "job": {}, "shown": 0}
        self.downloads[id] = d
        self.keep_awake()

        def over(self=self, id=id, d=d):
            if self.downloads.get(id) is d:
                del self.downloads[id]

        def got(p, ok=ok, over=over):
            over()
            ok(p)

        def bad(e, fail=fail, over=over):
            over()
            fail(e)

        def more(done, self=self, d=d, progress=progress):
            d["done"] = done
            if progress is not None:
                progress(done)
            if DROID[0] is not None and self.screen == "chat" and time.time() - d["shown"] > 0.3:
                d["shown"] = time.time()
                self.redraw()
        d["job"] = self.client.download(info, path, got, bad, more) or {}
        if DROID[0] is not None:
            self.redraw()

    def cancel_download(self, id):
        """1 if there was one."""
        d = self.downloads.get(id)
        if d is None:
            return 0
        d["job"]["stop"] = 1
        del self.downloads[id]
        voice.remove(d["path"] + ".part")
        self.done_wait()
        if self.voice is not None and self.voice.id == id:
            self.voice.stop()
        self.redraw()
        return 1

    def download_to(self, info, path, title, then=None):
        """Download one file to path, with progress and a guard against saving it twice.
        The big-download warning is the same one play_audio uses on pure-Python crypto."""
        if self.downloads.has_key(info["id"]):
            appuifw.note(tr(u"Still downloading. It finishes in the background; select the "
                            u"message again after that."), "info")
            return
        size = max(info.get("size", 0), 1)
        if not tgcrypto.NATIVE and size > 524288:
            mb = size / 1048576.0
            mins = int(size / 5000 / 60) + 1
            if not appuifw.query(u"Save %.1f MB? On this phone that takes about %d min. "
                                 u"It continues in the background and resumes if you "
                                 u"exit." % (mb, mins), "query"):
                return
        have = 0
        try:
            have = os.path.getsize(path + ".part")
        except:
            pass
        t0 = time.time()

        def progress(done, self=self, size=size, t0=t0, have=have):
            if DROID[0] is not None:
                return                        # the message itself shows it
            el = time.time() - t0
            left = u""
            if el > 5 and done > have:
                rate = (done - have) / el
                left = u", %d min left" % (int((size - done) / max(rate, 1) / 60) + 1)
            self.status(u"Saving %d%% (%.1f/%.1f MB%s)" % (
                min(done * 100 / size, 99), done / 1048576.0, size / 1048576.0, left))

        def ok(p, self=self, info=info, title=title, then=then):
            self.done_wait()
            name = info.get("name") or u""
            if DROID[0] is not None:
                self.show_toast(to_u(title) + u" " + to_u(name), to_u(p))
            else:
                if name:
                    title = title + u" " + to_u(name)
                appuifw.note(to_u(title) + u":\n" + to_u(p), "info")
            if then is not None:
                then(p)

        if DROID[0] is None:
            self.status(tr(u"Saving..."))
        self.fetch_file(info, path, ok, self.load_failed, progress)

    def wav_for(self, info, path):
        """Voice notes are Ogg Opus, which the phone can't play: decode them once into a
        WAV file next to the download (oggopus.py + tgopusdec). None if that fails."""
        if not tgclient.is_opus(info) or sound.ours(fileinfo.ext_of(path)):
            return path
        wav = path + ".wav"
        if os.path.exists(wav):
            return wav
        self.status(u"Decoding voice message...")
        try:
            import oggopus
            t0 = time.time()
            secs = oggopus.to_wav(path, wav)
            self.log("opus: %.1f s decoded in %.1f s" % (secs, time.time() - t0))
        except:
            self.log("opus decode failed: " + str(sys.exc_info()[1]))
            self.done_wait()
            appuifw.note(u"Could not decode this voice message: " +
                         to_u(str(sys.exc_info()[1])), "error")
            return None
        self.done_wait()
        return wav

    # ---------------------------------------------------------- loudness

    vol_look = None          # the level on the screen for a moment after a volume key
    vol_gen = 0

    def volume_name(self):
        """Calls have a level of their own."""
        if self.call_audio is not None:
            return "call_volume"
        return "volume"

    def volume_level(self):
        """0..100"""
        try:
            return min(max(int(self.cfg.get(self.volume_name(), 70)), 0), 100)
        except:
            return 70

    def set_volume(self, level):
        level = min(max(int(level), 0), 100)
        self.cfg.set(self.volume_name(), level)
        if self.call_audio is not None:
            self.call_audio.set_volume(level)
            return
        for t in (self.voice and self.voice.sound,
                  isinstance(self.view, tgui.PlayerView) and self.view.sound):
            if t:
                t.volume(level)

    def volume_keys(self):
        """The volume keys come to the program that asked last: again after every start of a
        sound, and a moment later, because the phone's own player asks too."""
        if sound.engine() is None:
            return
        self.take_keys()
        self.net.later(0.7, self.take_keys)

    def take_keys(self):
        try:
            sound.engine().keys(self.volume_key)
        except:
            self.log("volume keys: " + err_text())

    def drop_keys(self):
        """Nothing sounds any more: the keys belong to the phone again."""
        if sound.engine() is not None:
            try:
                sound.engine().keys(None)
            except:
                pass

    def volume_key(self, k):
        self.net.later(0, lambda self=self, k=k: self.safe(self.sound_key, k))

    def sound_key(self, k):
        """1 louder, -1 quieter; 11.. the buttons of a headset."""
        if k < 10:
            self.set_volume(self.volume_level() + 10 * k)
            self.show_volume()
        elif isinstance(self.view, tgui.PlayerView):
            if k == 14:
                self.play_step(1)
            elif k == 15:
                self.play_step(-1)
            elif k == 16 or (k == 11) != self.view.playing():
                self.view.toggle()
        elif self.voice is not None and self.voice.state in ("play", "pause"):
            v = self.voice
            if k == 14 or k == 15:
                self.sound_over(v.id, 29 - 2 * k)        # 1 next, -1 previous
            elif k == 16 or (k == 11) != (v.state == "play"):
                if v.state == "play":
                    v.pause()
                else:
                    v.play()

    def show_volume(self):
        self.vol_look = self.volume_level()
        self.vol_gen = self.vol_gen + 1
        gen = self.vol_gen

        def clear(self=self, gen=gen):
            if self.vol_gen == gen:
                self.vol_look = None
                self.cfg.save()
                self.redraw()
        self.net.later(1.5, clear)
        self.redraw()

    # ---------------------------------------------------------- voice messages

    voice = None

    def voice_look(self, id):
        if self.voice is None:
            return None
        return self.voice.look(id)

    def stop_voice(self):
        if self.voice is not None:
            self.voice.stop()

    def play_voice(self, m):
        """Play, pause or go on with a voice message, inside the chat."""
        info = m["audio"]
        if voice.native() is None and info["ext"] in ("ogg", "opus", "oga"):
            self.open_media(m)           # no decoder: the phone may have a player for it
            return
        self.voice.toggle(info, self.media_path(info))

    def plays_here(self, m):
        """A video, on a phone that can show it inside RetroTele."""
        fi = m.get("file")
        return bool(fi and m.get("photo") and fi.get("mime", "")[:6] == "video/" and
                    sound.clips())

    def play_video(self, m):
        """Round ones play inside the chat, the others over the whole screen (tgdroid.Film)."""
        if m["media"][:13] == "Video message":
            self.play_here(m["file"])
            return
        self.stop_voice()
        self.screen = "film"
        self.set_screen("full")
        v = self.view = DROID[0].Film(self, m)
        v.show()
        appuifw.app.menu = [(tr(u"Save video"), lambda self=self, m=m: self.save_file(m)),
                            (tr(u"Open file"), lambda self=self, m=m: self.open_media(m)),
                            (tr(u"Back"), self.close_film)]
        tgui.right_key(self.close_film)
        self.play_here(m["file"])

    def close_film(self):
        """Back to the chat, upright first: the phone needs a moment to turn."""
        v = self.view
        if self.screen != "film":
            return
        self.stop_voice()
        if v.turned:
            v.turn(self.close_film)
            return
        self.back_to_chat()

    def tune(self, m):
        """The sound of a message that plays inside the chat, with a line to drag through it
        (the touch look): music, voice, music sent as a file. None for the rest."""
        if DROID[0] is None:
            return None
        au = m.get("audio")
        fi = m.get("file")
        if not au and fi and fileinfo.is_audio(fi["name"]):
            au = dict(fi)
            au["title"] = to_u(fi["name"])
        if not au or not tgclient.audio_playable(au):
            return None
        if tgclient.is_opus(au) and voice.native() is None and not sound.ours(au["ext"]):
            return None
        return au

    def play_here(self, info):
        """Play, pause or go on, inside the chat."""
        self.voice.toggle(info, self.media_path(info))

    def sound_over(self, id, step=1):
        """A song ended: the next one of the chat follows (step -1: the one before)."""
        if DROID[0] is None or self.chat_key is None:
            return
        songs = []
        for m in self.chat_messages(self.chat_key):
            t = self.tune(m)
            if t is not None and not t.get("voice"):
                songs.append(t)
        for i in range(len(songs)):
            if songs[i]["id"] == id and 0 <= i + step < len(songs):
                self.play_here(songs[i + step])
                return

    def fetch_voice(self, info, path):
        """Download for the voice player."""
        if self.downloads.has_key(info["id"]):
            return                       # on its way since an earlier press

        def ok(p, self=self, info=info):
            self.voice.fetched(info, p)

        def fail(e, self=self, info=info):
            if self.voice.id == info["id"]:
                self.voice.stop()
            self.load_failed(e)
        self.fetch_file(info, path, ok, fail,
                        lambda done, self=self, id=info["id"]: self.voice.got(id, done))

    def record_voice(self):
        key = self.chat_key
        if key is None or not self.client.can_write(key):
            return
        if self.upload is not None:
            appuifw.note(tr(u"An upload is already running."), "info")
            return
        self.stop_voice()
        v = tgui.RecordView(self, key)
        if not v.start():
            v.close()
            self.show_toast(tr(u"Voice message"), tr(u"The microphone is not available."))
            return
        self.show_recorder(v)

    recorder = None              # a recording a call interrupted

    def show_recorder(self, v):
        self.recorder = None
        if v.state == "send":
            v.state = "review"           # a call came first: ask again
        self.screen = "record"
        self.set_screen("large")
        self.view = v
        v.show()
        tgui.right_key(self.discard_recording, u"Discard")
        self.record_menu()

    def record_menu(self):
        v = self.view
        if not isinstance(v, tgui.RecordView):
            return
        if v.state == "rec":
            appuifw.app.menu = [(tr(u"Stop"), v.finish), (tr(u"Cancel"), self.close_recorder)]
        else:
            appuifw.app.menu = [(tr(u"Send"), v.send), (tr(u"Listen"), v.listen),
                                (tr(u"Discard"), self.discard_recording)]

    def discard_recording(self):
        v = self.view
        if (isinstance(v, tgui.RecordView) and v.state != "rec" and
                not appuifw.query(tr(u"Discard this voice message?"), "query")):
            return
        if self.view is v:               # it may have been sent while the question was open
            self.close_recorder()

    def close_recorder(self, keep=0):
        v = self.view
        if isinstance(v, tgui.RecordView):
            v.close(keep)
            self.back_to_chat()

    def send_voice(self, v):
        """The recording is ready: back to the chat, it uploads from there."""
        if self.view is not v:
            return
        self.close_recorder(1)
        name = tr(u"Voice message")
        size = int(os.path.getsize(v.ogg))
        self.queue = {"items": [(to_u(v.ogg), name, size)], "i": 0, "caption": u"",
                      "key": v.chat, "sent": 0, "note": "voice", "temp": v.ogg}
        self.next_upload()

    # ---------------------------------------------------------- video messages, gallery

    def open_camera(self):
        """A photo or a video for this chat, taken here (tgdroid.CameraShot)."""
        self.record_video(DROID[0].CameraShot)

    def record_video(self, kind=None):
        """A round video message: camera, record, send (tgdroid.VideoNote)."""
        key = self.chat_key
        if key is None or not self.client.can_write(key):
            return
        if self.upload is not None:
            appuifw.note(tr(u"An upload is already running."), "info")
            return
        self.stop_voice()
        self.screen = "videonote"
        self.set_screen("large")
        self.view = (kind or DROID[0].VideoNote)(self, key)
        self.view.show()
        appuifw.app.menu = [(tr(u"Cancel"), self.close_note)]
        if kind is None:
            appuifw.app.menu = [(tr(u"Video from a file"), self.video_from_file)] + appuifw.app.menu
        tgui.right_key(self.close_note, u"Cancel")
        self.view.open()

    def video_from_file(self):
        self.close_note()
        self.attach_file("video")

    def close_note(self, keep=0):
        v = self.view
        if self.screen == "videonote":
            self.stop_voice()
            DROID[0].glview.STAGE.leave()
            self.back_to_chat()
            v.close(keep)

    def send_note(self, v, path, name=None, note="video", caption=u""):
        """The video message, or what the camera took, is ready and wanted."""
        self.close_note(1)
        self.queue = {"items": [(to_u(path), name or tr(u"Video message"), int(os.path.getsize(path)))],
                      "i": 0, "caption": caption, "key": v.chat, "sent": 0, "note": note,
                      "temp": path}
        self.next_upload()

    def open_gallery(self):
        """The phone's photos and videos as a grid, to pick some and send them."""
        key = self.chat_key
        if key is None or not self.client.can_write(key):
            return
        if self.upload is not None:
            appuifw.note(tr(u"An upload is already running."), "info")
            return
        self.screen = "gallery"
        self.set_screen("large")
        self.view = DROID[0].Gallery(self, key)
        self.view.show()
        appuifw.app.menu = [(tr(u"Back"), self.close_gallery)]
        tgui.right_key(self.close_gallery)
        self.view.open()

    def close_gallery(self):
        v = self.view
        if self.screen == "gallery":
            v.close()
            self.back_to_chat()

    def send_gallery(self, key, paths, caption):
        self.close_gallery()
        items = []
        for p in paths:
            try:
                size = int(os.path.getsize(p))
            except:
                size = 0
            if size > 0:
                items.append((p, fileinfo.base_name(p), size))
        if items:
            self.queue = {"items": items, "i": 0, "caption": caption, "key": key, "sent": 0,
                          "note": None, "shrink": 1}
            self.next_upload()

    def play_audio(self, m):
        info = m["audio"]
        self.stop_voice()
        if not tgclient.audio_playable(info):
            appuifw.note(u"This is an Opus/OGG recording, and the Opus decoder "
                         u"(tgopusdec) isn't installed. You can still save it to the "
                         u"phone: Options > Save voice message.", "info")
            return
        path = self.media_path(info)
        if os.path.exists(path):
            wav = self.wav_for(info, path)
            if wav:
                self.open_player(info, wav)
            return
        if self.downloads.has_key(info["id"]):
            appuifw.note(u"Still downloading. You can use other chats meanwhile; "
                         u"it plays when you select it again after it's done.", "info")
            return
        mb = info.get("size", 0) / 1048576.0
        have = 0
        try:
            have = os.path.getsize(path + ".part")
        except:
            pass
        if not tgcrypto.NATIVE and mb > 0.5:
            mins = int((info.get("size", 0) - have) / 5000 / 60) + 1
            if not appuifw.query(u"Download %.1f MB? On this phone that takes about %d min. "
                                 u"It continues in the background and resumes if you "
                                 u"exit." % (mb, mins), "query"):
                return
        size = max(info.get("size", 0), 1)
        key = self.chat_key
        t0 = time.time()
        title = to_u(info.get("title", u"Audio"))

        def progress(done, self=self, size=size, t0=t0, have=have):
            el = time.time() - t0
            left = u""
            if el > 5 and done > have:
                rate = (done - have) / el
                left = u", %d min left" % (int((size - done) / max(rate, 1) / 60) + 1)
            self.status(u"Downloading %d%% (%.1f/%.1f MB%s)" % (
                min(done * 100 / size, 99), done / 1048576.0, size / 1048576.0, left))

        def ok(p, self=self, info=info, key=key, title=title):
            self.done_wait()
            if self.screen == "chat" and self.chat_key == key:
                wav = self.wav_for(info, p)
                if wav:
                    self.open_player(info, wav)
            else:
                self.show_toast(tr(u"Downloaded"), title + u": " + tr(u"select it to play"))

        self.status(tr(u"Downloading..."))
        self.fetch_file(info, path, ok, self.load_failed, progress)

    def open_player(self, info, path):
        self.screen = "player"
        self.set_screen("large")
        v = tgui.PlayerView(self, info, path)
        tracks = self.playlist()
        for i in range(len(tracks)):
            if tracks[i]["audio"].get("id") == info.get("id"):
                v.track = (i, len(tracks))
        self.view = v
        v.show()
        menu = [(tr(u"Play / pause"), v.toggle)]
        if v.track[1] > 1:
            menu = menu + [(tr(u"Next track"), lambda self=self: self.play_step(1)),
                           (tr(u"Previous track"), lambda self=self: self.play_step(-1))]
        appuifw.app.menu = menu + [(tr(u"Back"), self.close_player)]
        tgui.right_key(self.close_player)
        v.start()

    def playlist(self):
        """The chat's playable audio messages, oldest first: the player's playlist."""
        out = []
        for m in self.chat_messages(self.chat_key):
            au = m.get("audio")
            if au and tgclient.audio_playable(au):
                out.append(m)
        return out

    def play_step(self, step, auto=0):
        """Previous / next audio of the chat; auto: the last one ended by itself."""
        v = self.view
        if not isinstance(v, tgui.PlayerView):
            return
        i, n = v.track
        j = i + step
        tracks = self.playlist()
        if n < 2 or j < 0 or j >= len(tracks):
            if not auto:
                self.show_toast(tr(u"Music"), tr(u"No more tracks in this chat"))
            return
        self.close_player()
        self.play_audio(tracks[j])

    def close_player(self):
        v = self.view
        if isinstance(v, tgui.PlayerView):
            v.close()
            self.drop_keys()
        self.back_to_chat()

    def view_photo(self, m):
        info = m["photo"]
        self.screen = "photo"
        self.set_screen("full")
        if DROID[0] is not None:
            self.view = DROID[0].Photo(self, m)
            appuifw.app.menu = [(tr(u"Back"), self.back_to_chat)]
            tgui.right_key(self.back_to_chat)
            self.view.show()
            return
        self.view = tgui.PhotoView(self, info)
        self.view.show()
        appuifw.app.menu = [(tr(u"Back"), self.back_to_chat)]
        tgui.right_key(self.back_to_chat)
        if not os.path.exists(self.media.path(info)):
            def ok(path, self=self, info=info):
                v = self.view
                if isinstance(v, tgui.PhotoView) and v.info is info:
                    v.img = None
                    v.draw()
            self.client.download(info, self.media.path(info), ok, self.load_failed)

    def keep_awake(self):
        """While a file transfers, reset the phone's inactivity timer every
        10 s so the backlight and screen saver stay off. Always on."""
        if getattr(self, "awake_on", 0):
            return
        self.awake_on = 1
        self.awake_tick()

    def awake_tick(self):
        if getattr(self, "downloads", None) or self.upload is not None:
            try:
                e32.reset_inactivity()
            except:
                pass
            self.net.later(10, self.awake_tick)
        else:
            self.awake_on = 0

    def auto_photos(self):
        return self.cfg.get("auto_photos", "1") == "1"

    def show_text(self, m):
        self.screen = "text"
        self.set_screen("normal")
        t = appuifw.Text()
        head = to_u(m["from"]) + u", " + to_u(time.strftime(
            "%d.%m.%Y %H:%M", time.gmtime(m["date"] + self.tz)))
        body = to_u(m["text"])
        if m["media"]:
            body = u"[" + to_u(m["media"]) + u"]\n" + body
        if m.get("fwd"):
            body = tr(u"Forwarded from %s") % to_u(m["fwd"]) + u"\n" + body
        t.set(head + u"\n\n" + body)
        appuifw.app.body = t
        appuifw.app.title = to_u(self.client.peer_name(self.chat_key))
        menu = []
        if self.client.can_write(self.chat_key):
            menu.append((tr(u"Reply"), lambda self=self, m=m: self.compose(m["id"])))
        menu.append((tr(u"Back"), self.back_to_chat))
        appuifw.app.menu = menu
        tgui.right_key(self.back_to_chat)

    # ---------------------------------------------------------- polls and bot buttons

    def poll_text(self, m):
        p = m["poll"]
        total = p.get("total", 0)
        lines = [to_u(p.get("question") or tr(u"Poll"))]
        if total:
            lines.append(u"%d votes" % total)
        lines.append(u"")
        for a in p.get("answers", []):
            t = u"   " + to_u(a.get("text", ""))
            if a.get("chosen"):
                t = u" * " + to_u(a.get("text", ""))
            if total:
                t = t + u"  %d%% (%d)" % (a.get("voters", 0) * 100 / total,
                                          a.get("voters", 0))
            lines.append(t)
        notes = []
        if p.get("multiple"):
            notes.append(tr(u"multiple choice"))
        if p.get("quiz"):
            notes.append(tr(u"quiz"))
        if p.get("closed"):
            notes.append(u"closed")
        if notes:
            lines.append(u"")
            lines.append(u", ".join(notes))
        if p.get("chosen"):
            lines.append(tr(u"* is your vote"))
        return u"\n".join(lines)

    def show_poll(self, m):
        if m is None or m.get("poll") is None:
            return
        self.poll_msg = m
        self.screen = "poll"
        self.set_screen("normal")
        t = appuifw.Text()
        t.set(self.poll_text(m))
        appuifw.app.body = t
        appuifw.app.title = tr(u"Poll")
        menu = []
        if not m["poll"].get("closed") and self.client.can_write(self.chat_key):
            menu.append((tr(u"Vote"), lambda self=self, m=m: self.vote_poll(m)))
        menu.append((tr(u"Back"), self.back_to_chat))
        appuifw.app.menu = menu
        tgui.right_key(self.back_to_chat)

    def vote_poll(self, m):
        p = m["poll"]
        names = []
        options = []
        for a in p.get("answers", []):
            t = to_u(a.get("text", ""))
            if p.get("multiple") and a.get("chosen"):
                t = u"[x] " + t
            names.append(one_line(t, 60))
            options.append(a.get("option"))
        if not names:
            return
        i = appuifw.selection_list(names, 1)
        if i is None:
            return
        opt = options[i]
        chosen = []
        if p.get("multiple"):
            for a in p.get("answers", []):
                if a.get("chosen") and a.get("option") != opt:
                    chosen.append(a.get("option"))
            if not (opt in chosen):
                chosen.append(opt)
        else:
            chosen.append(opt)
        self.status(tr(u"Voting..."))

        def ok(res, self=self, m=m, chosen=chosen):
            self.done_wait()
            self.voted_locally(m["poll"], chosen)
            self.show_poll(m)
        self.client.send_vote(self.chat_key, m["id"], chosen, ok, self.send_failed)

    def voted_locally(self, p, chosen):
        """Show the vote at once; the server's updateMessagePoll follows a moment later."""
        total = p.get("total", 0)
        for a in p.get("answers", []):
            was = a.get("chosen", 0)
            now = 0
            if a.get("option") in chosen:
                now = 1
            if now and not was:
                a["voters"] = a.get("voters", 0) + 1
                total = total + 1
            elif was and not now:
                a["voters"] = max(a.get("voters", 1) - 1, 0)
                total = max(total - 1, 0)
            a["chosen"] = now
        p["chosen"] = chosen
        p["total"] = total

    def poll_changed(self, poll_id, results):
        hit = 0
        for k in self.msgs.keys():
            for m in self.msgs[k]:
                p = m.get("poll")
                if p is not None and p.get("id") == poll_id:
                    tgclient.apply_poll_results(p, results)
                    self.poll_msg = m
                    hit = 1
        if not hit:
            return
        if self.screen == "poll":
            self.show_poll(self.poll_msg)
        self.redraw_soon()

    def bot_buttons(self, m):
        btns = m.get("buttons") or []
        if not btns:
            return
        names = []
        for b in btns:
            names.append(one_line(to_u(b.get("text", "")), 60))
        i = appuifw.selection_list(names, 1)
        if i is None:
            return
        b = btns[i]
        key = self.chat_key
        if b.get("kind") == "callback":
            self.status(tr(u"Sending..."))

            def reload(self=self, key=key):
                if self.screen == "chat" and self.chat_key == key:
                    self.reload_chat()

            def ok(res, self=self, reload=reload):
                self.done_wait()
                t = to_u(res.get("message") or "")
                link = to_u(res.get("url") or "")
                if t:
                    appuifw.note(t, "info")
                elif link:
                    appuifw.note(u"Link:\n" + link, "info")
                # the bot's reply is a separate update: load it in a moment
                self.net.later(1, reload)
            self.client.bot_callback(key, m["id"], b.get("data", ""), ok, self.send_failed)
        elif DROID[0] is None or not px().offer(self, b.get("url", "")):
            appuifw.note(u"Link:\n" + to_u(b.get("url", "")), "info")

    def view_profile(self, key=None, via=None):
        """The open chat's profile, or that of somebody who wrote in it (via: see get_profile)."""
        key = key or self.chat_key
        if key is None:
            return
        self.profile_key = key
        self.screen = "profile"
        self.set_screen("large")
        v = tgui.ProfileView(self, key)
        self.view = v
        self.profile_menu(v)                # the native list shows its lines
        v.show()
        tgui.right_key(self.back_to_chat)

        def got(full, self=self, v=v):
            v.full = full
            if self.view is v:
                self.profile_menu(v)
                v.draw()

        self.client.get_profile(key, got, self.load_failed, via)

    def profile_write(self):
        """Send message in a profile: back to its chat, or to the person's own chat."""
        key = self.view.key_
        if key == self.chat_key:
            self.back_to_chat()
            return
        self.leave_topic()
        self.open_chat(key)

    def profile_menu(self, v):
        key = v.key_
        menu = [(tr(u"Send message"), self.profile_write)]
        if key[0] == "u" and self.client.peer(key)["kind"] == "user":
            menu.append((tr(u"Telegram call"), lambda self=self, k=key: self.telegram_call(k)))
            menu.append((tr(u"Video call"), lambda self=self, k=key: self.telegram_call(k, 1)))
        if self.can_phone(key):
            menu.append((tr(u"Call %s") % one_line(self.client.short_name(key), 20),
                         lambda self=self, k=key: self.call_peer(k)))
        d = self.dialog_for(key)
        if d is not None and self.client.peer(key)["kind"] != "self":
            if d.get("muted"):
                menu.append((tr(u"Unmute"), lambda self=self, k=key: self.mute(k, 0)))
            else:
                menu.append((tr(u"Mute"), lambda self=self, k=key: self.mute(k, 1)))
        if DROID[0] is not None:
            menu = menu + sets().profile_items(self, key, v.full)
        menu.append((tr(u"Back"), self.back_to_chat))
        appuifw.app.menu = menu
        tgui.right_key(self.back_to_chat)

    def mute(self, key, flag):
        def ok(res, self=self, key=key, flag=flag):
            d = self.dialog_for(key)
            if d is not None:
                d["muted"] = flag
                self.dialogs_changed()
            if flag:
                self.show_toast(tr(u"Muted"), to_u(self.client.peer_name(key)))
            else:
                self.show_toast(tr(u"Unmuted"), to_u(self.client.peer_name(key)))
            if self.screen == "profile":
                self.view_profile(self.profile_key)
        self.client.set_mute(key, flag, ok, self.load_failed)

    def chat_info(self):
        key = self.chat_key
        p = self.client.peer(key)
        lines = [to_u(self.client.peer_name(key)), to_u(self.client.status_text(key))]
        if p.get("username"):
            lines.append(u"@" + to_u(p["username"]))
        if p.get("phone"):
            lines.append(u"+" + to_u(p["phone"]))
        appuifw.note(u"\n".join(lines), "info")

    def back_to_chat(self):
        if self.chat_key is None:
            self.show_chats()
            return
        self.screen = "chat"
        self.set_screen("large")
        cv = self.chat_view
        if cv is None or cv.key_ != self.chat_key:
            cv = tgui.ChatView(self, self.chat_key)
            self.chat_view = cv
        cv.sheet = None
        self.view = cv
        self.view.show()
        self.update_chat_menu()
        tgui.right_key(self.chat_back)

    def chat_back(self):
        """The right key in a chat: closes the message menu first."""
        if getattr(self.view, "marks", None) is not None:
            self.view.mark_end()
            return
        if isinstance(self.view, tgui.ChatView) and self.view.sheet is not None:
            self.view.close_sheet()
            return
        self.back_to_chats()

    def back_to_chats(self):
        self.media.drop_jobs()
        self.stop_voice()
        self.chat_view = None
        if self.topic is not None and self.screen != "topics":
            self.show_topics(self.topic["key"])     # a topic goes back to its list
            return
        self.leave_topic()
        self.show_chats()
        self.list_view.draw()

    def compose(self, reply_to=0, editing=None):
        key = self.chat_key
        if key is None or not self.client.can_write(key):
            return
        self.close_inline(1)        # touch: Reply was chosen while typing
        self.reply_to = reply_to
        self.editing = editing
        self.screen = "compose"
        text = self.drafts.get(key, u"")
        if editing is not None:
            text = to_u(editing["text"])
        if self.open_inline(text):
            return
        self.set_screen("normal")
        title = u"To " + one_line(self.client.short_name(key), 24)
        if reply_to:
            q = self.quote_for(key, reply_to)
            title = tr(u"Reply to %s") % one_line(q[0], 20)
        appuifw.app.title = title
        self.editor = appuifw.Text()
        try:
            self.editor.color = (16, 20, 24)
        except:
            pass
        if editing is not None:
            title = tr(u"Edit message")
            appuifw.app.title = title
            self.editor.set(to_u(editing["text"]))
        else:
            self.editor.set(self.drafts.get(key, u""))
        appuifw.app.body = self.editor
        if not editing:
            self.client.set_typing(key)
            self.net.later(4, self.keep_typing)
        self.compose_menu()
        tgui.right_key(self.cancel_compose)

    inline = None        # InlineEditor while typing inside the chat

    def open_inline(self, text):
        """Types inside the chat; 0 when tgbox.pyd is missing or does not work here."""
        cv = self.view
        if not isinstance(cv, tgui.ChatView) or self.cfg.get("inline") == "off":
            return 0
        self.set_screen("large")
        proven = self.cfg.get("inline") == "ok"
        if not proven:
            self.cfg.set("inline", "try")   # still "try" at the next start: it crashed
            self.cfg.save()
        ed = None
        try:
            ed = InlineEditor(text)
            w, h = cv.size()
            cv.edit_lines = ed.poll(w, h)[0]
        except:
            self.log("inline editor: " + err_text())
            cv.edit_lines = 0
            if ed is not None:
                ed.close()
            self.cfg.set("inline", None)
            self.cfg.save()
            return 0
        self.inline = ed
        self.editor = ed
        cv.draw()
        if self.editing is None:
            self.client.set_typing(self.chat_key)
            self.net.later(4, self.keep_typing)
        self.compose_menu()
        tgui.right_key(self.cancel_compose)
        self.net.later(0.2, lambda self=self, ed=ed, p=proven: self.poll_inline(ed, p))
        return 1

    def poll_inline(self, ed, proven):
        """Five times a second while typing: grows the bar and sees the centre key."""
        if self.inline is not ed:
            return
        cv = self.view
        w, h = cv.size()
        lines, send = ed.poll(w, h)
        if not proven:
            self.cfg.set("inline", "ok")
            self.cfg.save()
        if lines != cv.edit_lines:
            cv.edit_lines = lines
            cv.draw()
        self.net.later(getattr(ed, "EVERY", 0.2), lambda self=self, ed=ed: self.poll_inline(ed, 1))
        if send:
            self.send_now()

    def close_inline(self, keep=0):
        """Removes the box from the chat; keep=1 stores an unsent text as the draft."""
        ed = self.inline
        if ed is None:
            return
        self.inline = None
        if keep and self.editing is None and self.chat_key is not None:
            text = ed.get().strip()
            if text:
                self.drafts[self.chat_key] = text
        if self.chat_view is not None:
            self.chat_view.edit_lines = 0
        if self.view is not None:
            self.view.edit_lines = 0
        ed.close()

    def compose_title(self):
        """What the chat header says under the name while typing, u"" for nothing special."""
        if self.editing is not None:
            return tr(u"Edit message")
        if self.reply_to:
            q = self.quote_for(self.chat_key, self.reply_to)
            return tr(u"Reply to %s") % one_line(q[0], 20)
        return u""

    def compose_menu(self):
        menu = [(tr(u"Send"), self.send_now), (tr(u"Cancel"), self.cancel_compose)]
        if not tgui.TOUCH[0]:                # a touch keyboard has its own language key
            il = (tr(u"Input language (pencil key)"), self.typing_language)
            cur = self.input_language()
            if cur is not None:
                il = (tr(u"Input language") + u": " + cur, self.pick_input_language)
            menu.insert(1, il)
        if self.clipboard:
            menu.insert(0, (tr(u"Paste"), self.paste))
        appuifw.app.menu = menu

    input_langs = None

    def input_language(self):
        """Name of the phone's writing language, None without tglang.pyd (native)."""
        try:
            import tglang
            if self.input_langs is None:
                self.input_langs = tglang.languages()
            code = tglang.get()
        except:
            self.log("input language: " + err_text())
            return None
        for c, name in self.input_langs:
            if c == code:
                return name
        return u"?"

    def pick_input_language(self):
        """The input languages installed on the phone. Picking one is phone-wide, like
        the pencil key's Input language; the message box follows at once."""
        import tglang
        names = []
        for c, name in self.input_langs:
            names.append(name)
        i = appuifw.popup_menu(names, tr(u"Input language"))
        if i is not None and i >= 0:
            try:
                tglang.set(self.input_langs[i][0])
            except:
                self.log("input language: " + err_text())
                appuifw.note(tr(u"Could not change the input language."), "error")
        if self.inline is None:
            appuifw.app.body = self.editor   # the list can leave the editor unfocused
        self.compose_menu()

    def keep_typing(self):
        """messages.setTyping runs out after a few seconds, so renew it while the
        message box stays open with text in it."""
        if self.screen != "compose" or self.chat_key is None:
            return
        try:
            text = self.editor.get().strip()
        except:
            text = u""
        if text:
            self.client.set_typing(self.chat_key)
        self.net.later(4, self.keep_typing)

    def paste(self):
        if not self.clipboard:
            appuifw.note(tr(u"Nothing has been copied yet."), "info")
            return
        try:
            cur = self.editor.get()
        except:
            cur = u""
        if self.inline is not None:
            self.editor.add(self.clipboard)
            return
        self.editor.set(cur + self.clipboard)

    def typing_language(self):
        """The message box has no pencil-key menu (Python for S60 gives it no edit menu),
        but the system text dialog does. The writing language is a phone-wide setting,
        so a language picked there also applies to the message box afterwards. Text typed
        in the dialog (max 80 chars, the dialog's limit) is added at the cursor on OK."""
        try:
            got = appuifw.query(tr(u"Pencil key > Input language. Text typed here is added to the message."),
                                "text", u"")
        except:
            got = None
        if got:
            try:
                self.editor.add(to_u(got))
            except:
                pass
        try:
            if self.inline is None:
                appuifw.app.body = self.editor   # the dialog can leave the editor unfocused
        except:
            pass

    def cancel_compose(self):
        if self.chat_key is not None:
            self.client.set_typing(self.chat_key, 1)
        text = self.editor.get().strip()
        self.close_inline()
        if getattr(self, "editing", None) is not None:
            self.editing = None
            self.back_to_chat()
            return
        if text:
            self.drafts[self.chat_key] = text
        elif self.drafts.has_key(self.chat_key):
            del self.drafts[self.chat_key]
        self.back_to_chat()

    def send_now(self):
        text = self.editor.get().replace(u"\u2029", u"\n").strip()
        if self.chat_key is not None:
            self.client.set_typing(self.chat_key, 1)
        if not text:
            appuifw.note(tr(u"Type a message first."), "info")
            return
        key = self.chat_key
        reply_to = self.reply_to
        editing = getattr(self, "editing", None)
        stay = 0
        if DROID[0] is not None and editing is None and self.inline is not None:
            stay = self.view.kbd    # like Telegram, the keyboard stays for the next message
        if stay:
            self.inline.reset()
            self.reply_to = 0
        else:
            self.close_inline()
        if editing is not None:
            self.editing = None
            self.back_to_chat()
            if text == to_u(editing["text"]).strip():
                return
            self.status(tr(u"Saving..."))
            self.client.edit_text(key, editing["id"], text,
                                  lambda r, self=self: self.done_wait(), self.send_failed)
            return
        if self.drafts.has_key(key):
            del self.drafts[key]
        if not stay:
            self.back_to_chat()
        self.jump_latest()
        self.status(tr(u"Sending..."))
        self.client.send_text(key, text, lambda m, self=self, key=key, text=text:
                              self.sent(key, m, text), self.send_failed, reply_to)

    def sent(self, key, msg, text):
        self.done_wait()
        if msg is not None:
            self.add_message(key, msg)
        d = self.dialog_for(key)
        if d is not None:
            d["preview"] = to_b(text)
            d["sender"] = tgclient.you()
            d["out"] = 1
            d["date"] = self.now()
            if msg is not None:
                d["top"] = msg["id"]
            self.move_to_top(d)
            self.dialogs_changed()
        self.redraw()


    # ---------------------------------------------------------- attach file

    def attach_file(self, mode=None):
        """Pick a file and send it. mode "voice" / "video" sends it as a voice
        note or a round video note instead of a normal file."""
        key = self.chat_key
        if key is None or not self.client.can_write(key):
            return
        if self.upload is not None:
            appuifw.note(tr(u"An upload is already running."), "info")
            return
        self.note_mode = mode
        start = self.cfg.get("last_dir") or ""
        try:
            start = unicode(start, "utf-8")
        except:
            start = u""
        self.screen = "filepick"
        self.set_screen("normal")
        self.picker = filepick.FilePickView(self, start, self.file_picked,
                                            self.pick_cancelled, self.remember_dir)
        self.view = self.picker
        self.picker.show()

    def remember_dir(self, path):
        try:
            p = path.encode("utf-8")
        except:
            return
        if self.cfg.get("last_dir") != p:
            self.cfg.set("last_dir", p)
            self.cfg.save()

    def pick_cancelled(self):
        self.picker = None
        self.note_mode = None
        self.back_to_chat()

    def file_picked(self, paths):
        self.picker = None
        self.back_to_chat()
        mode = self.note_mode
        self.note_mode = None
        if type(paths) is not type([]):
            paths = [paths]
        items = []
        total = 0
        for path in paths:
            try:
                size = int(os.path.getsize(path))
            except:
                appuifw.note(tr(u"Cannot read the file."), "error")
                continue
            name = fileinfo.base_name(path)
            if size <= 0:
                appuifw.note(tr(u"The file is empty."), "error")
                continue
            if size > 2000 * 1024 * 1024:
                appuifw.note(u"Telegram accepts files up to 2000 MB.", "error")
                continue
            items.append((path, name, size))
            total = total + size
        if not items:
            return
        if mode is not None and len(items) == 1:
            name0 = items[0][1]
            if mode == "voice" and not fileinfo.is_audio(name0):
                appuifw.note(u"Pick a recording (mp3, wav, amr or ogg) to send as a "
                             u"voice note.", "info")
                return
            if mode == "video" and not fileinfo.is_video(name0):
                appuifw.note(u"Pick a video (mp4 or 3gp) to send as a video note.", "info")
                return
        elif mode is not None:
            mode = None          # several files: send them as ordinary files
        title = one_line(items[0][1], 30)
        if len(items) > 1:
            title = u"%d files" % len(items)
        c = appuifw.popup_menu([tr(u"Send"), tr(u"Add caption and send"), tr(u"Cancel")], title)
        if c is None or c == 2:
            return
        caption = u""
        if c == 1:
            caption = self.ask_text(tr(u"Caption")) or u""
        if len(items) == 1:
            q = u"Send " + one_line(items[0][1], 40) + u" (" + fileinfo.human_size(total) + u")?"
        else:
            q = u"Send %d files (%s)?" % (len(items), fileinfo.human_size(total))
        if not appuifw.query(q, "query"):
            return
        if total > 20 * 1024 * 1024:
            minutes = int((total / 102400 + 59) / 60)
            if minutes < 1:
                minutes = 1
            if not appuifw.query(u"This phone uploads slowly: about %d minutes?" % minutes,
                                 "query"):
                return
        self.queue = {"items": items, "i": 0, "caption": caption, "key": self.chat_key,
                      "sent": 0, "note": mode}
        self.next_upload()

    def next_upload(self):
        q = self.queue
        path, name, size = q["items"][q["i"]]
        caption = u""
        if q["i"] == 0:
            caption = q["caption"]
        if q.get("shrink") and fileinfo.is_image(name):
            self.shrink_upload(q, path, name, size, caption)
            return
        self.start_upload(q["key"], path, name, size, caption, q.get("note"))

    def shrink_upload(self, q, path, name, size, caption):
        """Photos from the gallery are sent with 1280 pixels, like Telegram's own apps do."""
        out = self.media.folder + "send.jpg"
        self.upload = {"name": name, "size": size, "pct": 0, "key": q["key"], "h": None}
        self.busy = tr(u"Preparing...")
        self.redraw()

        def ready(ok, self=self, q=q, path=path, name=name, size=size, caption=caption, out=out):
            if self.queue is not q:          # cancelled meanwhile
                return
            use = path
            if ok:
                small = int(os.path.getsize(out))
                if small > 0:
                    use, size = to_u(out), small
            self.start_upload(q["key"], use, name, size, caption)

        def done(ok, self=self, ready=ready):
            self.net.later(0, lambda self=self, ready=ready, ok=ok: self.safe(ready, ok))
        gallery.shrink(path, to_u(out), 1280, done)

    def start_upload(self, key, path, name, size, caption, note=None):
        self.upload = {"name": name, "size": size, "pct": -1, "key": key, "h": None}
        self.keep_awake()
        self.upload_progress(0, size)
        reply_to = 0
        h = self.client.send_file(
            key, path, caption, reply_to,
            self.upload_progress,
            lambda r, self=self, name=name: self.upload_done(name),
            self.upload_failed, note)
        if self.upload is not None:
            self.upload["h"] = h
        self.update_menu_for_upload()

    def update_menu_for_upload(self):
        if self.screen == "chat":
            self.update_chat_menu()
        elif self.screen == "chats":
            self.update_list_menu()

    def upload_progress(self, done, total):
        u = self.upload
        if u is None:
            return
        pct = int(done * 100 / total)
        if pct == u["pct"]:
            return
        u["pct"] = pct
        q = self.queue
        pre = u"Uploading "
        if q is not None and len(q["items"]) > 1:
            pre = u"Uploading %d/%d " % (q["i"] + 1, len(q["items"]))
        self.busy = pre + one_line(u["name"], 24) + u" %d%% (%s)" % (
            pct, fileinfo.progress_sizes(done, total))
        self.redraw()

    def upload_done(self, name):
        self.upload = None
        q = self.queue
        if q is not None:
            q["sent"] = q["sent"] + 1
            q["i"] = q["i"] + 1
            if q["i"] < len(q["items"]):
                self.next_upload()
                return
        self.queue = None
        self.drop_recording(q)
        self.done_wait()
        if q is not None and q["sent"] > 1:
            self.show_toast(u"Sent %d files" % q["sent"], u"")
        else:
            self.show_toast(tr(u"Sent"), one_line(name, 40))
        self.update_menu_for_upload()

    def drop_recording(self, q):
        """The file of a recorded voice message is not needed after its upload."""
        if q is not None and q.get("temp"):
            voice.remove(q["temp"])

    def upload_failed(self, e):
        self.upload = None
        q = self.queue
        self.done_wait()
        if q is not None and q["i"] + 1 < len(q["items"]):
            q["i"] = q["i"] + 1
            if appuifw.query(tr(u"Not sent:") + u" " + err_msg(e) + u" " + tr(u"Continue with the rest?"), "query"):
                self.next_upload()
                return
            self.queue = None
        elif q is not None and q.get("temp"):
            # a recording exists nowhere else: offer it again before it is gone
            if appuifw.query(tr(u"Not sent:") + u" " + err_msg(e) + u" " + tr(u"Try again?"), "query"):
                self.next_upload()
                return
            self.queue = None
            self.drop_recording(q)
        else:
            self.queue = None
            appuifw.note(tr(u"Not sent:") + u" " + err_msg(e), "error")
        self.update_menu_for_upload()

    def cancel_upload(self):
        u = self.upload
        if u is None:
            return
        if u["h"] is not None:
            u["h"].cancel()
        self.upload = None
        self.drop_recording(self.queue)
        self.queue = None
        self.done_wait()
        self.show_toast(tr(u"Upload cancelled"), one_line(u["name"], 40))
        self.update_menu_for_upload()


    def send_failed(self, e):
        self.done_wait()
        appuifw.note(tr(u"Not sent:") + u" " + err_msg(e), "error")

    def add_message(self, key, msg):
        msgs = self.msgs.get(key)
        if msgs is None:
            return
        if self.client.peer(key).get("forum"):
            t = self.client.topic_of.get(key)
            if not t or (msg.get("topic") or 1) != t:
                return           # another topic of this forum
        for m in msgs:
            if m["id"] == msg["id"]:
                return
        view = self.view
        at_end = isinstance(view, tgui.ChatView) and view.key_ == key and view.at_bottom()
        msgs.append(msg)
        if at_end:
            view.sel = len(msgs)

    def move_to_top(self, d):
        try:
            self.dialogs.remove(d)
        except:
            pass
        if d.get("pinned"):
            self.dialogs.insert(0, d)
            return
        i = 0
        while i < len(self.dialogs) and self.dialogs[i].get("pinned"):
            i = i + 1
        self.dialogs.insert(i, d)

    def forward_message(self, m):
        if DROID[0] is not None:
            sets().forward(self, m)
            return
        keys = []
        names = []
        me = "u%d" % (self.client.me or 0)
        keys.append(me)
        names.append(tr(u"Saved Messages"))
        for r in self.dialogs:
            if r["key"] != me and self.client.can_write(r["key"]):
                keys.append(r["key"])
                names.append(one_line(self.client.peer_name(r["key"]), 40))
        i = appuifw.selection_list(names, 1)
        if i is None:
            return
        self.forward_to(self.chat_key, m, keys[i])

    def forward_to(self, key, m, to):
        self.status(tr(u"Forwarding..."))

        def ok(res, self=self, to=to):
            self.done_wait()
            self.show_toast(tr(u"Forwarded"), u"to " + to_u(self.client.peer_name(to)))
        self.client.forward(key, [m["id"]], to, ok, self.send_failed)

    def delete_message(self, m):
        self.delete_many([m])

    def delete_many(self, ms):
        """Asks for whom, then deletes these messages of the open chat."""
        if not ms:
            return
        key = self.chat_key
        title = tr(u"Delete message?")
        if len(ms) > 1:
            title = tr(u"Delete %d messages?") % len(ms)
        choices = [tr(u"Delete for me")]
        revokes = [0]
        if key[0] == "h":
            choices = [tr(u"Delete for everyone")]
            revokes = [1]
        elif key[0] == "c":
            choices.append(tr(u"Delete for everyone"))
            revokes.append(1)
        elif key != "u%d" % (self.client.me or 0):
            choices.append(tr(u"Delete for me and %s") % to_u(self.client.short_name(key)))
            revokes.append(1)
        ids = map(lambda m: m["id"], ms)
        if DROID[0] is not None:
            if len(choices) > 1:
                sets().choose(self, title, choices, None,
                              lambda i, self=self, k=key, ids=ids, r=revokes: self.delete_now(k, ids, r[i]))
            else:
                sets().ask(self, title, choices[0], tr(u"Delete"),
                           lambda t, self=self, k=key, ids=ids, r=revokes: self.delete_now(k, ids, r[0]))
            return
        i = appuifw.popup_menu(choices, title)
        if i is not None:
            self.delete_now(key, ids, revokes[i])

    def delete_now(self, key, ids, revoke):
        self.status(tr(u"Deleting..."))
        v = self.view
        if getattr(v, "marks", None) is not None:
            v.mark_end()

        def ok(res, self=self, key=key, ids=ids):
            self.done_wait()
            self.messages_deleted(key, ids)
        self.client.delete_messages(key, ids, revoke, ok, self.send_failed)

    def messages_deleted(self, key, ids):
        gone = {}
        for i in ids:
            gone[i] = 1
        changed = 0
        for k in self.msgs.keys():
            if key is not None and k != key:
                continue
            if key is None and k[0] == "h":
                continue   # channel ids are separate; those come with the key
            old = self.msgs[k]
            new = []
            for m in old:
                if not gone.has_key(m["id"]):
                    new.append(m)
            if len(new) != len(old):
                self.msgs[k] = new
                changed = 1
                v = self.view
                if isinstance(v, tgui.ChatView) and v.key_ == k and v.sel > len(new):
                    v.sel = len(new)
        if changed:
            self.redraw_soon()

    # ---------------------------------------------------------- Telegram calls

    def telegram_call(self, key, video=0):
        """Start an outgoing Telegram call; video: our camera goes on once it is connected."""
        if self.client.call_busy():
            appuifw.note(tr(u"You are already in a call."), "info")
            return
        self.client.start_call(key, video)

    def call_yield(self):
        try:
            self.redraw()
            e32.ao_yield()
        except:
            pass

    def call_ready(self, cs):
        """Call reached 'connected': start the relay audio helper."""
        self.stop_call_audio()
        if self.client.call_version == "mimic":
            # probe mode: signalling only, the media protocol isn't built yet
            self.audio_state = "failed"
            self.log("call 2.7.7 probe: connected at the servers, no audio helper")
            self.call_changed()
            return
        try:
            if tgui.AUDIO_FACTORY is not None:
                ca = tgui.AUDIO_FACTORY()
            else:
                import callaudio
                ca = callaudio.CallAudio()
        except:
            self.audio_state = "failed"
            return
        self.call_audio = ca
        self.audio_state = "connecting"
        early = self.pending_sig
        self.pending_sig = []
        iap = 0
        try:
            iap = int(self.ap_id or self.cfg.get("apid") or 0)
        except:
            iap = 0
        if self.client.call_version == "7.0.0":
            # docs/CALL-V7-SPEC.md: the helper does JSON signalling, ICE, DTLS and SRTP itself
            self.log("call 7.0.0: starting the helper in v7 mode (out=%d, %d connections)" % (
                cs["out"], len(cs["conns"])))
            ok = ca.start_relay_v7(cs["kb"], cs["out"], cs["conns"], self.audio_changed, iap,
                                   self.audio_signal)
            ca.on_event = self.audio_event
        elif self.client.call_version == "2.7.7":
            ok = ca.start_relay277(cs["kb"], cs["out"], cs["conns"], self.audio_changed, iap,
                                   self.audio_signal)
        else:
            ok = ca.start_relay(cs["kb"], cs["out"], cs["conns"], self.audio_changed, iap)
        ca.on_info = self.audio_info
        ca.set_volume(self.volume_level())
        self.volume_keys()
        self.call_alive(ca)
        try:
            ca.set_agc(self.mic_boost())
            ca.set_btexp(self.bt_experimental())
            ca.set_btmode(self.bt_mode())
        except:
            self.log("mic boost / bt mode: " + err_text())
        if self.client.call_version == "2.7.7" and self.cfg.get("video_rx") != "0":
            try:
                # receive the peer's video (on by default since 0.15.0: software H.264 decoder in
                # tgvideo.exe; config video_rx = 0 turns it off). The decoder helper only starts
                # when the peer's video is actually on.
                ca.set_rx(1)
            except:
                self.log("set_rx: " + err_text())
        if self.client.call_version in ("2.7.7", "7.0.0"):
            if early:
                self.log("call: %d early signalling blob(s) handed to the helper" % len(early))
            for sid, d in early:
                if sid == cs["id"]:
                    ca.send_signaling(d)
        self.log("call audio helper %s %s" % (ok and "started" or "NOT started",
                                              to_b(getattr(ca, "last_error", u""))))
        if cs.get("auto"):
            self.call_set_route(self.aa_route())     # Settings > Auto-answer calls > Sound
        if self.client.call_version in ("2.7.7", "7.0.0"):
            def again(self=self, ca=ca):
                if self.call_audio is ca and ca.resend():
                    self.net.later(1, again)
            self.net.later(1, again)
        self.call_changed()

    def audio_signal(self, data):
        """The 2.7.7 / 7.0.0 helper has a signalling blob for the peer."""
        cs = self.client.cs
        if cs is not None and cs["state"] != "ended":
            if self.client.call_version == "7.0.0" and cs.get("kb"):
                try:
                    import v7probe
                    self.log("sent " + v7probe.describe(cs["kb"], data))
                except:
                    self.log("v7 signal out: decode failed " + err_text())
            self.client.send_signaling(cs, data)

    def audio_event(self, text):
        """A 7.0.0 session event from the helper (signalling, ICE, DTLS, SRTP)."""
        self.log("v7: " + text)

    def call_signaling(self, data):
        """updatePhoneCallSignalingData for the current call."""
        ca = self.call_audio
        if ca is not None and hasattr(ca, "send_signaling"):
            ca.send_signaling(data)
        else:
            # the helper isn't up yet (call not connected): keep it for call_ready
            cs = self.client.cs
            if cs is not None and len(self.pending_sig) < 64:
                self.pending_sig.append((cs["id"], data))

    def audio_changed(self, name):
        if self.call_audio is None:
            return
        self.audio_state = name
        if name == "failed" or name == "ended":
            self.stop_call_video()
        cs = self.client.cs
        if name == "connected" and cs is not None and cs.get("video") and self.call_video_ok():
            cs["video"] = 0
            self.call_toggle_video()
        if cs is not None and cs["state"] != "ended":
            self.redraw()

    def call_peer_video_check(self):
        """The peer turned its video on: start the helper that decodes and shows it."""
        ca = self.call_audio
        if ca is None or not getattr(ca, "want_rx", 0) or not self.call_peer_video():
            return
        cv = self.call_video
        if cv is not None and getattr(cv, "rx_on", 0) and cv.helper_up():
            return                      # already showing (or waiting for) the peer's picture
        if cv is not None and getattr(cv, "rx_tried", 0) >= 3:
            return                      # the helper failed for the peer's picture 3 times this call
        try:
            import callvideo
            if cv is None:
                cv = callvideo.CallVideo(ca, self.call_video_changed, self.log)
                cv.show_self = self.call_show_self
                self.call_video = cv
            # also when our camera video already runs in the helper (0.15.0 bug: the peer's video
            # was never switched on in that order)
            cv.rx_tried = getattr(cv, "rx_tried", 0) + 1
            cv.start_rx()
        except:
            self.log("peer video helper: " + err_text())

    def audio_info(self):
        if self.call_audio is None:
            return
        try:
            self.call_peer_video_check()
        except:
            self.log("peer video check: " + err_text())
        ca = self.call_audio
        bt = getattr(ca, "bt_links", -1)
        if bt != getattr(self, "call_bt_seen", -1):
            self.call_bt_seen = bt
            self.log("bluetooth links %d, sound output %d (chosen by user: %d)" % (
                bt, getattr(ca, "want_route", -1), getattr(ca, "route_user", 0)))
            # 0.16.1: headsets are ignored (the helper keeps the phone's speaker/earpiece and
            # mic through tgbtroute); only the experimental mode reacts to them
            if (bt > 0 and self.bt_experimental() and self.cfg.get("bt_mode") is not None and
                    not getattr(ca, "route_user", 0) and getattr(ca, "want_route", 2) != 2):
                # experimental only, and only with a combination the user verified in the test
                self.call_set_route(2)
                try:
                    self.show_toast(u"Sound output", u"Bluetooth headset")
                except:
                    pass
            try:
                if self.screen == "call":
                    self.call_menu()
            except:
                pass
        rf = getattr(ca, "route_failed", -1)
        if rf >= 0:
            ca.route_failed = -1
            name = [u"Earpiece", u"Speaker", u"Bluetooth / auto"][rf % 3]
            self.log("sound output %d failed in the helper, previous route kept" % rf)
            try:
                self.show_toast(u"Sound output", name + u" not available, kept the previous output")
            except:
                pass
        cs = self.client.cs
        if cs is not None and cs["state"] != "ended" and self.screen == "call":
            self.redraw()

    def call_muted(self):
        ca = self.call_audio
        if ca is None:
            return 0
        return ca.want_mute

    def call_route(self):
        ca = self.call_audio
        if ca is None:
            return 1
        return ca.want_route

    def call_toggle_mute(self):
        ca = self.call_audio
        if ca is None:
            return
        ca.set_mute(not ca.want_mute)
        self.call_menu()
        self.redraw()

    def bt_experimental(self):
        """Experimental Bluetooth headset routing in calls (config bt_experimental = 1, off by
        default and not in Settings; see docs/CALL-277-SPEC.md). Off: headsets are not used,
        the sound stays on the phone speaker/earpiece and the phone microphone."""
        return self.cfg.get("bt_experimental") == "1"

    def call_bt(self):
        """A Bluetooth device is connected (the helper reads the phone's Bluetooth link count)."""
        ca = self.call_audio
        return ca is not None and getattr(ca, "bt_links", -1) > 0

    def call_route_name(self):
        """What the [2] Sound button and the menu show: the current output."""
        r = self.call_route()
        if r == 0:
            return tr(u"Earpiece")
        if r == 1:
            return tr(u"Speaker")
        if self.call_bt() and self.bt_experimental():
            ca = self.call_audio
            to = getattr(ca, "tel_out", -1)
            if to == 5 or to == -1:
                return u"Bluetooth"
            return u"Bluetooth?"            # asked for, not (yet) confirmed by the phone
        return tr(u"Auto")

    def call_pick_route(self, n):
        """Sound output chosen by the user (no automatic Bluetooth switch after that)."""
        ca = self.call_audio
        if ca is not None:
            ca.route_user = 1
        self.call_set_route(n)
        try:
            self.call_menu()
        except:
            pass

    def call_set_route(self, n):
        """Sound output. Whatever goes wrong here never ends the call (0.15.1)."""
        ca = self.call_audio
        if ca is None:
            return
        try:
            ca.set_route(n)
        except:
            self.log("route %d: %s" % (n, err_text()))
            try:
                self.show_toast(u"Sound output", u"Could not switch the sound output")
            except:
                pass
        try:
            self.redraw()
        except:
            pass

    def call_cycle_route(self):
        ca = self.call_audio
        if ca is None:
            return
        ca.route_user = 1
        if self.bt_experimental():
            self.call_set_route((ca.want_route + 1) % 3)
        elif ca.want_route == 1:
            self.call_set_route(0)            # key 2: speaker <-> phone earpiece
        else:
            self.call_set_route(1)

    # ---------------------------------------------------------- send-only video (2.7.7 calls)

    def call_video_ok(self):
        """Video can be turned on: a connected 2.7.7 call with a running audio helper."""
        cs = self.client.cs
        ca = self.call_audio
        return (cs is not None and cs["state"] == "connected" and ca is not None and
                self.client.call_version == "2.7.7" and getattr(ca, "v277", 0) and
                hasattr(ca, "set_video"))

    def no_277_changed(self):
        self.cfg.set("no_277", " ".join(self.client.no_277.keys()))

    def call_video_on(self):
        cv = self.call_video
        return cv is not None and cv.active()

    def call_video_text(self):
        """Our video state for the call screen: u"Video on - front camera", the failure text,
        or u"" when video is not in use."""
        cv = self.call_video
        if cv is not None:
            return cv.status_text()
        return u""

    def call_video_failed(self):
        cv = self.call_video
        return cv is not None and not cv.active() and cv.status_text() != u""

    def call_video_cam(self):
        """0 rear, 1 front (the camera video would use / uses)."""
        cv = self.call_video
        if cv is not None:
            return cv.cam
        return 1

    def call_peer_asked(self):
        ca = self.call_audio
        return ca is not None and getattr(ca, "peer_asked", 0) and not self.call_video_on()

    def call_peer_video(self):
        """1 when the peer's own video is on (we cannot show it on this phone)."""
        ca = self.call_audio
        return ca is not None and getattr(ca, "peer_video", -1) == 2

    def call_peer_frame(self):
        cv = self.call_video
        f = getattr(cv, "peer_frame", None)
        if f is None:
            return None
        return f()

    def call_peer_status(self):
        cv = self.call_video
        f = getattr(cv, "peer_status", None)
        if f is None:
            return u""
        return f()

    def call_peer_failed(self):
        cv = self.call_video
        f = getattr(cv, "peer_failed", None)
        return f is not None and f()

    def call_toggle_video(self):
        if self.call_video_on():
            cv = self.call_video
            f = getattr(cv, "stop_send", None)
            if f is not None:
                try:
                    f()
                except:
                    self.log("video off: " + err_text())
            else:
                self.stop_call_video()
        elif self.call_video_ok():
            try:
                import callvideo
                cv = self.call_video
                if cv is None:
                    cv = callvideo.CallVideo(self.call_audio, self.call_video_changed, self.log)
                    cv.show_self = self.call_show_self
                self.call_video = cv
                if getattr(self.call_audio, "peer_asked", 0):
                    self.call_audio.peer_asked = 0
                cv.start(callvideo.CAM_FRONT)
            except:
                self.call_video = None
                self.log("video start failed: " + err_text())
                appuifw.note(u"Video is not available: " + err_text(), "error")
        self.call_menu()
        self.redraw()

    def call_toggle_self(self):
        cv = self.call_video
        f = getattr(cv, "toggle_self", None)
        if f is not None and cv.active():
            f()
            self.call_show_self = getattr(cv, "show_self", 0) and 1 or 0
        self.call_menu()
        self.redraw()

    def call_self_shown(self):
        cv = self.call_video
        if cv is None:
            return self.call_show_self
        return getattr(cv, "show_self", 0)

    def call_switch_camera(self):
        cv = self.call_video
        if cv is not None and cv.active():
            cv.switch_camera()
        self.redraw()

    def call_video_changed(self):
        if self.screen == "call":
            cv = self.call_video
            if cv is not None and cv.refused == 1:
                cv.refused = 2
                self.show_toast(tr(u"Switch camera"), tr(u"Another app is using that camera."))
            sig = None
            if cv is not None:
                sig = (cv.state, cv.cam, cv.status_text(), self.call_peer_status(),
                       self.call_peer_frame() is not None)
            if sig != self.call_video_sig:
                self.call_video_sig = sig
                try:
                    self.call_menu()
                except:
                    pass
            self.redraw()

    def stop_call_video(self):
        cv = self.call_video
        if cv is None:
            return
        try:
            cv.stop()
        except:
            self.log("video stop: " + err_text())
        if self.screen == "call" and self.client.cs is not None:
            try:
                self.call_menu()
            except:
                pass

    def call_alive(self, ca):
        """The sound helper ends by itself, and frees the microphone, once this stops."""
        if self.call_audio is ca:
            ca.alive()
            self.net.later(5, lambda self=self, ca=ca: self.call_alive(ca))

    def stop_call_audio(self):
        if self.call_audio is not None:
            self.drop_keys()
        self.stop_call_video()
        self.call_video = None
        ca = self.call_audio
        self.call_audio = None
        self.audio_state = ""
        if ca is not None:
            try:
                ca.stop()
            except:
                pass

    def call_changed(self):
        cs = self.client.cs
        if cs is None:
            return
        if cs["state"] == "ended":
            self.stop_call_audio()
        if self.screen != "call":
            if isinstance(self.view, tgui.PlayerView):
                self.view.close()
            self.stop_voice()
            self.close_note()                # the call needs the camera
            self.close_gallery()
            self.call_return = self.screen
            if isinstance(self.view, tgui.RecordView):
                self.recorder = self.view        # the call needs the microphone; the
                self.recorder.finish()           # recording waits until it is over
                self.call_return = "record"
            self.screen = "call"
            self.set_screen("large")
            self.view = tgui.CallView(self)
            self.view.show()
        self.call_menu()
        self.redraw()
        st = cs["state"]
        if st == "incoming" and not cs.has_key("aa_left"):
            self.aa_arm(cs)
        if st == "connected" and not self.call_timer:
            self.call_timer = 1
            self.net.later(1, self.call_tick)
        elif st == "ended":
            self.call_gen = self.call_gen + 1
            gen = self.call_gen

            def close(self=self, gen=gen):
                if self.call_gen == gen:
                    self.close_call()
            self.net.later(2, close)

    def call_tick(self):
        cs = self.client.cs
        if cs is not None and cs["state"] == "connected" and self.screen == "call":
            self.redraw()
            self.net.later(1, self.call_tick)
        else:
            self.call_timer = 0

    def call_menu(self):
        cs = self.client.cs
        st = cs["state"]
        if st == "incoming":
            appuifw.app.menu = [(tr(u"Accept"), self.call_primary), (tr(u"Decline"), self.call_hangup)]
            tgui.right_key(self.call_hangup, u"Decline")
        elif st == "ended":
            appuifw.app.menu = [(tr(u"Close"), self.close_call)]
            tgui.right_key(self.close_call)
        else:
            m = []
            if st == "connected" and self.call_audio is not None:
                if self.call_muted():
                    m.append((tr(u"Unmute microphone"), self.call_toggle_mute))
                else:
                    m.append((tr(u"Mute microphone"), self.call_toggle_mute))
                if self.call_bt() and self.bt_experimental():
                    # experimental: a Bluetooth headset is connected
                    m.append((tr(u"Sound") + u": " + self.call_route_name(), (
                        (tr(u"Bluetooth headset"), lambda self=self: self.call_pick_route(2)),
                        (tr(u"Speaker"), lambda self=self: self.call_pick_route(1)),
                        (tr(u"Phone earpiece"), lambda self=self: self.call_pick_route(0)))))
                else:
                    m.append((tr(u"Sound") + u": " + self.call_route_name(), (
                        (tr(u"Speaker"), lambda self=self: self.call_pick_route(1)),
                        (tr(u"Phone earpiece"), lambda self=self: self.call_pick_route(0)))))
                if self.call_bt() and self.bt_experimental():
                    m.append((u"Bluetooth test", self.call_bt_test))
                if self.call_video_ok():
                    if self.call_video_on():
                        m.append((tr(u"Turn video off"), self.call_toggle_video))
                        m.append((tr(u"Switch camera"), self.call_switch_camera))
                        if self.call_self_shown():
                            m.append((tr(u"Hide my picture"), self.call_toggle_self))
                        else:
                            m.append((tr(u"Show my picture"), self.call_toggle_self))
                    else:
                        m.append((tr(u"Turn video on"), self.call_toggle_video))
            m.append((tr(u"Hang up"), self.call_hangup))
            appuifw.app.menu = m
            tgui.right_key(self.call_exit_key, u"Hang up")

    def call_exit_key(self):
        """Right softkey during a connected call. On some S60 builds it also fires when Cancel/Back
        closes the Options menu or a submenu, which must not end the call: ask first."""
        cs = self.client.cs
        if cs is None:
            return
        if cs["state"] == "connected":
            try:
                ok = appuifw.query(tr(u"End the call?"), "query")
            except:
                ok = None
            if not ok:
                self.redraw()
                return
            if self.client.cs is None or self.client.cs["state"] == "ended":
                return
        self.call_hangup()

    def call_primary(self):
        cs = self.client.cs
        if cs is None:
            return
        st = cs["state"]
        if st == "incoming":
            cs["aa_left"] = 0                 # answered by hand: no auto-answer countdown
            self.client.accept_call()
        elif st == "ended":
            self.close_call()
        else:
            self.call_hangup()

    # ---------------------------------------------------------- auto-answer (0.27.0)
    # Settings > Auto-answer calls: only voice calls from the chosen contacts, after a delay
    # in which the owner can still answer or decline; the call screen always shows it.

    AA_DELAYS = (5, 10, 20)

    def aa_ids(self):
        """User ids whose calls are auto-answered (config aa_ids, comma separated)."""
        out = []
        for s in (self.cfg.get("aa_ids") or "").split(","):
            s = s.strip()
            if s and s.isdigit():
                out.append(s)
        return out

    def aa_delay(self):
        try:
            d = int(self.cfg.get("aa_delay", "5"))
        except:
            d = 5
        if d not in self.AA_DELAYS:
            d = 5
        return d

    def aa_route(self):
        """Sound output of an auto-answered call: 1 speaker (default), 0 earpiece."""
        if self.cfg.get("aa_route") == "0":
            return 0
        return 1

    def aa_wanted(self, key):
        return (self.cfg.get("aa") == "1" and key is not None and key[:1] == "u" and
                key[1:] in self.aa_ids())

    def aa_arm(self, cs):
        """A new incoming call: start the countdown if its caller is a chosen contact."""
        cs["aa_left"] = 0
        if not self.aa_wanted(cs["key"]):
            return
        n = self.aa_delay()
        cs["aa_left"] = n
        self.log("auto-answer: call from %s, answering in %d s" % (cs["key"], n))
        self.show_toast(tr(u"Auto-answer"), tr(u"Auto-answering in %d s") % n)
        self.net.later(1, lambda self=self, cs=cs: self.aa_tick(cs))

    def aa_tick(self, cs):
        c = self.client
        # answered or declined by hand, ended by the caller, or another call by now
        if (c is None or c.cs is not cs or cs["state"] != "incoming" or cs.get("accepting") or
                cs.get("aa_left", 0) <= 0):
            return
        cs["aa_left"] = cs["aa_left"] - 1
        if cs["aa_left"] > 0:
            self.redraw()
            self.net.later(1, lambda self=self, cs=cs: self.aa_tick(cs))
            return
        cs["auto"] = 1
        self.log("auto-answer: answered call from %s at %s" % (
            cs["key"], time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time()))))
        c.accept_call()
        self.redraw()

    def aa_settings(self):
        """Settings > Auto-answer calls."""
        on = self.cfg.get("aa") == "1"
        st = tr(u"Off")
        if on:
            st = tr(u"Chosen contacts")
        items = [tr(u"Auto-answer") + u": " + st,
                 tr(u"Choose contacts") + u" (%d)" % len(self.aa_ids()),
                 tr(u"Delay") + u": %d s" % self.aa_delay(),
                 tr(u"Sound") + u": " + [tr(u"Earpiece"), tr(u"Speaker")][self.aa_route()]]
        i = appuifw.popup_menu(items, tr(u"Auto-answer calls"))
        if i == 0:
            j = appuifw.popup_menu([tr(u"Off"), tr(u"Chosen contacts")], tr(u"Auto-answer"))
            if j is not None and j >= 0:
                self.cfg.set("aa", str(j))
                if j == 1 and not self.aa_ids():
                    self.aa_choose()
        elif i == 1:
            self.aa_choose()
        elif i == 2:
            j = appuifw.popup_menu([u"5 s", u"10 s", u"20 s"], tr(u"Delay"))
            if j is not None and j >= 0:
                self.cfg.set("aa_delay", str(self.AA_DELAYS[j]))
        elif i == 3:
            j = appuifw.popup_menu([tr(u"Speaker"), tr(u"Earpiece")], tr(u"Sound"))
            if j is not None and j >= 0:
                self.cfg.set("aa_route", str(1 - j))
        self.cfg.save()

    def aa_people(self):
        """Users from the contacts, then the chat list (not me)."""
        me = "u%d" % (self.client.me or 0)
        keys = []
        seen = {}
        rows = []
        for r in (self.dialogs or []) + (self.archived or []):
            rows.append(r["key"])
        for k in list(self.contacts or []) + rows:
            if k[:1] == "u" and k != me and not seen.has_key(k):
                seen[k] = 1
                keys.append(k)
        return keys

    def aa_choose(self):
        """Add or remove chosen contacts (PyS60 lists cannot start with ticks set)."""
        ids = self.aa_ids()
        j = appuifw.popup_menu([tr(u"Add contacts"), tr(u"Remove contacts")], tr(u"Choose contacts"))
        if j == 0:
            keys = []
            for k in self.aa_people():
                if k[1:] not in ids:
                    keys.append(k)
        elif j == 1:
            keys = []
            for i in ids:
                keys.append("u" + i)
        else:
            return
        if not keys:
            appuifw.note(tr(u"No contacts"), "info")
            return
        names = []
        for k in keys:
            names.append(one_line(self.client.peer_name(k), 40))
        picked = appuifw.multi_selection_list(names, "checkbox", 1)
        if not picked:
            return
        for n in picked:
            i = keys[n][1:]
            if j == 0:
                ids.append(i)
            else:
                ids.remove(i)
        self.cfg.set("aa_ids", ",".join(ids))
        self.cfg.save()

    def call_hangup(self):
        cs = self.client.cs
        if cs is None:
            return
        if cs["state"] == "ended":
            self.close_call()
        else:
            self.client.hang_up()

    def close_call(self):
        self.call_gen = self.call_gen + 1
        if self.client.cs is not None and self.client.cs["state"] == "ended":
            self.stop_call_audio()
        if self.screen != "call":
            return
        self.call_timer = 0
        ret = self.call_return
        if ret == "record" and self.recorder is not None and self.recorder.open:
            self.show_recorder(self.recorder)
        elif ret in ("chat", "record", "compose", "film") and self.chat_key is not None:
            self.back_to_chat()
        elif ret == "profile" and self.chat_key is not None:
            self.view_profile(self.profile_key)
        elif ret == "page" and self.pages:
            sets().T.show(self)
        else:
            self.back_to_chats()

    # ---------------------------------------------------------- live updates

    def new_message(self, key, msg):
        self.add_message(key, msg)
        # only a chat on screen in front counts as read: in the background the message
        # stays unread and its notification is shown
        viewing = (self.focused and key == self.chat_key and
                   self.screen in ("chat", "text", "compose", "filepick", "poll", "record", "videonote", "gallery"))
        if viewing and not msg["out"]:
            self.client.mark_read(key, msg["id"])
        d = self.dialog_for(key)
        if d is None:
            d = {"key": key, "unread": 0, "mark": 0, "preview": "", "sender": "",
                 "date": 0, "top": 0, "out": 0, "pinned": 0, "muted": 0, "read_out": 0,
                 "read_in": 0, "folder": 0}
        d["preview"] = self.client.preview(msg)
        if msg["service"]:
            d["preview"] = msg["text"]
        d["sender"] = ""
        if msg["out"]:
            d["sender"] = tgclient.you()
        elif self.client.is_group(key) and msg.get("from_key"):
            d["sender"] = self.client.short_name(msg["from_key"])
        d["date"] = msg["date"]
        d["top"] = msg["id"]
        d["out"] = msg["out"]
        if not msg["out"] and not viewing:
            d["unread"] = d.get("unread", 0) + 1
        self.move_to_top(d)
        self.dialogs_changed()
        if not msg["out"] and not viewing and not d.get("muted") and self.notify_mode():
            who = to_u(self.client.peer_name(key))
            text = to_u(self.client.preview(msg))
            if self.client.is_group(key) and msg.get("from_key"):
                text = to_u(self.client.short_name(msg["from_key"])) + u": " + text
            self.log("notify: %s focused=%d mode=%d" % (key, self.focused,
                                                       self.notify_mode()))
            if self.notify_mode() == 2 or not self.focused:
                # a global note (third argument) is shown by S60 even when RetroTele is
                # in the background, over whatever application is in front
                try:
                    appuifw.note(who + u"\n" + text, "info", 1)
                except TypeError:
                    try:
                        appuifw.note(who + u"\n" + text, "info")
                    except:
                        self.show_toast(who, text)
                except:
                    self.show_toast(who, text)
            else:
                self.show_toast(who, text)
        else:
            self.redraw_soon()

    def message_edited(self, key, msg):
        for m in self.msgs.get(key, []):
            if m["id"] == msg["id"]:
                m.update(msg)
                self.redraw_soon()
                return

    def read_changed(self, key, which, max_id, still):
        if key is None:
            return
        d = self.dialog_for(key)
        if which == "out":
            self.read_outs[key] = max(self.read_outs.get(key, 0), max_id)
            if d is not None:
                d["read_out"] = max(d.get("read_out", 0), max_id)
        elif d is not None and still >= 0:
            d["unread"] = still
            if not still:
                d["mark"] = 0
        self.dialogs_changed()
        self.redraw_soon()

    def peer_changed(self, key):
        if self.screen == "chats" or key == self.chat_key:
            self.rows_cache = {}
            self.redraw_soon()

    def refresh_needed(self):
        if self.loading_dialogs or time.time() - getattr(self, "dialogs_time", 0) < 60:
            return      # just loaded (a new session is announced right after start)
        if self.screen in ("chat", "text", "compose") and self.chat_key:
            self.reload_chat()
        self.client.get_dialogs(self.got_dialogs, self.load_failed, 20)

    # ---------------------------------------------------------- menus

    def bt_mode(self):
        """Bluetooth headset combination found by the in-call Bluetooth test (default 1)."""
        try:
            m = int(self.cfg.get("bt_mode", "1"))
        except:
            m = 1
        if m < 0 or m > 7:
            m = 1
        return m

    BT_COMBOS = [u"Bluetooth output only (0.15.2 way)",
                 u"Bluetooth output, then audio restarted",
                 u"Bluetooth (no device preference), audio restarted",
                 u"Bluetooth (loudspeaker device), audio restarted",
                 u"Bluetooth output, audio paused and resumed",
                 u"earpiece, then Bluetooth, audio restarted",
                 u"audio closed, Bluetooth output, audio opened",
                 u"audio closed, Bluetooth (no preference), audio opened"]

    def call_bt_test(self):
        """Guided test during a call with a Bluetooth headset: tries the 8 ways of moving the call
        audio to the headset, asks after each one, keeps the best for the next calls (bt_mode).
        Answers go to E:\\retrotele_btsweep.txt and into the call log with the audio levels."""
        ca = self.call_audio
        if ca is None or not self.call_bt():
            appuifw.note(u"No Bluetooth headset connected", "info")
            return
        if not appuifw.query(u"Bluetooth test: 8 short steps of about 8 s. In each, talk and "
                             u"listen, then answer. The call goes on. Start?", "query"):
            return
        answers = []
        best = -1
        ca.route_user = 1
        self.call_set_route(2)
        i = 0
        while i < len(self.BT_COMBOS):
            try:
                ca.set_btmode(i)
            except:
                self.log("bt test: " + err_text())
            self.show_toast(u"Bluetooth test %d/8" % (i + 1), self.BT_COMBOS[i])
            try:
                e32.ao_sleep(8)
            except:
                pass
            if self.call_audio is not ca:
                return                          # the call ended
            j = appuifw.popup_menu([u"Yes: I hear them and they hear me",
                                    u"I hear them, they don't hear me",
                                    u"They hear me, I don't hear them",
                                    u"No sound at all",
                                    u"Stop the test"],
                                   u"Test %d/8: works?" % (i + 1))
            if j is None or j == 4:
                break
            word = ["yes", "spk-only", "mic-only", "none"][j]
            answers.append((i, word))
            try:
                ca.bt_answer("%d %s" % (i, word))
            except:
                pass
            self.bt_sweep_log("combination %d (%s): %s" % (i, to_b(self.BT_COMBOS[i]), word))
            if j == 0 and best < 0:
                best = i
            i = i + 1
        if best >= 0:
            self.cfg.set("bt_mode", str(best))
            self.cfg.save()
            try:
                ca.set_btmode(best)
            except:
                pass
            self.bt_sweep_log("chosen: combination %d" % best)
            appuifw.note(u"Bluetooth: using way %d for calls from now on" % (best + 1), "info")
        else:
            try:
                ca.set_btmode(self.bt_mode())
            except:
                pass
            self.bt_sweep_log("no combination worked (answers %s)" % str(answers))
            appuifw.note(u"No way worked. Please send E:\\retrotele_callaudio.txt and "
                         u"E:\\retrotele_btsweep.txt", "info")

    def bt_sweep_log(self, line):
        self.log("bt test: " + line)
        for p in ("E:\\retrotele_btsweep.txt", "C:\\Data\\retrotele_btsweep.txt"):
            try:
                f = open(p, "a")
                f.write(time.strftime("%H:%M:%S ") + line + "\n")
                f.close()
                return
            except:
                pass

    def mic_boost(self):
        """0 off, 1 normal (default), 2 high: the digital mic gain in calls (tgcallaudio's AGC)."""
        try:
            m = int(self.cfg.get("mic_boost", "1"))
        except:
            m = 1
        if m < 0 or m > 2:
            m = 1
        return m

    def full_check(self):
        """1: the SHA-256 of everything received is checked (the default with native crypto)."""
        default = "0"
        if tgcrypto.NATIVE:
            default = "1"
        return self.cfg.get("verify", default) == "1"

    def set_full_check(self, on):
        self.cfg.set("verify", on and "1" or "0")
        self.cfg.save()
        if self.client is not None:
            self.client.verify = on
            for sess in self.client.sessions.values():
                sess.verify = on
        self.redraw()

    def set_dark(self, on):
        self.cfg.set("theme", on and "dark" or "light")
        self.cfg.save()
        tgui.set_theme(on)
        self.redraw()

    def settings_items(self):
        """The Settings lines, in the order settings_do() expects (index = line)."""
        ap = tr(u"Auto-download pictures: on")
        if not self.auto_photos():
            ap = tr(u"Auto-download pictures: off")
        fm = u"Fast mode: on"
        if self.full_check():
            fm = u"Fast mode: off (full check)"
        mb = [u"Mic boost in calls: off", u"Mic boost in calls: normal", u"Mic boost in calls: high"][self.mic_boost()]
        nm = [tr(u"Notifications: off"), tr(u"Notifications: banner"),
              tr(u"Notifications: system popup")][self.notify_mode()]
        items = [tr(u"Connection"), tr(u"Telegram API key"), tr(u"Log out"), tr(u"Show data folder"), ap, fm, mb,
                 nm, tr(u"Language"), tr(u"Clear cache"), tr(u"Chat background"),
                 tr(u"Auto-answer calls"),
                 tr(u"Text size") + u": " + self.text_size_name(self.text_size()),
                 tr(u"Theme") + u": " + tr((tgui.DARK and u"Dark") or u"Light")]
        return items

    def settings(self):
        if DROID[0] is not None:
            sets().settings(self)
            return
        items = self.settings_items()
        i = appuifw.popup_menu(items, tr(u"Settings"))
        self.settings_do(i)

    def settings_do(self, i):
        if i == 0:
            self.connection()
        elif i == 1:
            j = 0
            if apikey is not None:
                j = appuifw.popup_menu([u"Enter my own key", u"Use the built-in key"],
                                       tr(u"Telegram API key"))
            if j == 0 and self.ask_api():
                appuifw.note(u"Saved. Restart RetroTele to use the new key.", "info")
            elif j == 1:
                self.cfg.set("api_id", None)
                self.cfg.set("api_hash", None)
                self.cfg.save()
                appuifw.note(u"Restart RetroTele to use the built-in key.", "info")
        elif i == 2:
            if self.client is not None and appuifw.query(tr(u"Log out of Telegram?"), "query"):
                self.status(tr(u"Logging out..."))
                self.client.logout(lambda self=self: (self.done_wait(), self.logged_out()))
        elif i == 3:
            appuifw.note(u"Log: E:\\retrotele_log.txt, data: " + to_u(self.dir), "info")
        elif i == 5:
            full = not self.full_check()
            self.set_full_check(full)
            if full:
                appuifw.note(u"Full check on: every received message is verified (slower).",
                             "info")
            else:
                appuifw.note(u"Fast mode on: received data is decrypted but its SHA-256 "
                             u"integrity hash is not checked (2-3x faster).", "info")
        elif i == 6:
            j = appuifw.popup_menu([tr(u"Off"), u"Normal (automatic level)", u"High (quiet microphone)"],
                                   u"Mic boost in calls")
            if j is not None and j >= 0:
                self.cfg.set("mic_boost", str(j))
                self.cfg.save()
                ca = self.call_audio
                if ca is not None:
                    try:
                        ca.set_agc(j)
                    except:
                        pass
        elif i == 7:
            j = appuifw.popup_menu([tr(u"Off"), tr(u"In-app banner"),
                                    tr(u"Popup for every message")], tr(u"Notifications"))
            if j is not None and j >= 0:
                self.cfg.set("notify", str(j))
                self.cfg.save()
                appuifw.note([u"Notifications off.",
                              u"Small banner inside RetroTele, and a small note when it is "
                              u"in the background.",
                              u"A small note for every new message, in front or in the "
                              u"background."][j], "info")
        elif i == 8:
            self.pick_language()
        elif i == 9:
            self.clear_cache()
        elif i == 10:
            self.pick_background()
        elif i == 11:
            self.aa_settings()
        elif i == 12:
            self.pick_text_size()
        elif i == 13:
            j = appuifw.popup_menu([tr(u"Dark"), tr(u"Light")], tr(u"Theme"))
            if j is not None and j >= 0:
                self.set_dark(j == 0)
        elif i == 4:
            if self.auto_photos():
                self.cfg.set("auto_photos", "0")
            else:
                self.cfg.set("auto_photos", "1")
            self.cfg.save()
            self.redraw()

    def chat_bg(self):
        try:
            return int(self.cfg.get("chat_bg", "0"))
        except:
            return 0

    def pick_background(self):
        names = []
        for b in tgui.CHAT_BACKGROUNDS:
            names.append(tr(b[0]))
        if tgui.DARK:
            names[0] = tr(u"Dark")
        j = appuifw.popup_menu(names, tr(u"Chat background"))
        if j is not None and j >= 0:
            self.cfg.set("chat_bg", str(j))
            self.cfg.save()
            self.redraw()

    def text_size(self):
        """Index into tgui.TEXT_SIZES; anything unknown is Normal."""
        try:
            n = int(self.cfg.get("text_size", "0"))
        except:
            return 0
        if 0 <= n < len(tgui.TEXT_SIZES):
            return n
        return 0

    def text_size_name(self, i):
        """"15 (Normal)", or only the number for the smallest sizes."""
        name, f = tgui.TEXT_SIZES[i][:2]
        n = u"%d" % tgui.FONTS[f][1]
        if name:
            n = n + u" (" + tr(name) + u")"
        return n

    def pick_text_size(self):
        names = []
        for i in range(len(tgui.TEXT_SIZES)):
            names.append(self.text_size_name(i))
        j = appuifw.popup_menu(names, tr(u"Text size"))
        if j is not None and j >= 0:
            self.cfg.set("text_size", str(j))
            self.cfg.save()
            self.redraw()

    def pick_language(self):
        """Settings > Language: only languages whose letters the phone can draw."""
        codes = lang.offered()
        names = []
        for c in codes:
            names.append(lang.NAMES[c])
        j = appuifw.popup_menu(names, tr(u"Language"))
        if j is None or j < 0:
            return
        lang.load(codes[j])
        self.cfg.set("lang", codes[j])
        self.cfg.save()
        if self.client is not None and self.client.me is not None:
            self.show_chats()
        else:
            self.show_welcome()

    def close_settings(self):
        if self.pages:                       # it was opened from the settings pages
            sets().T.show(self)
            return
        if self.client is not None and self.client.me is not None:
            self.show_chats()
        else:
            self.show_welcome()
            tgui.right_key(self.exit, u"Exit")

    def call_test(self):
        self.screen = "calltest"
        self.set_screen("large")
        v = tgui.CallTestView(self)
        self.view = v
        v.show()
        appuifw.app.menu = [(u"Start / stop echo test", v.toggle),
                            (u"Opus speed test", v.opus_test),
                            (u"Echo test via helper (unlocked phones)", v.helper_test),
                            (u"Echo test via VoIP (unlocked phones)", v.voip_test),
                            (u"Echo via call audio", v.echo_call_audio),
                            (tr(u"Back"), self.close_call_test)]
        tgui.right_key(self.close_call_test)

    def close_call_test(self):
        v = self.view
        if isinstance(v, tgui.CallTestView):
            v.stop()
        self.show_chats()

    def about(self):
        if DROID[0] is not None:
            self.screen = "about"
            self.view = DROID[0].About(self, u"RetroTele " + VERSION, SUPPORT)
            self.view.show()
            appuifw.app.menu = [(tr(u"Back"), self.close_settings)]
            tgui.right_key(self.close_settings)
            return
        # a query stays until a key is pressed; its icon leaves no room for "Made by" + the name
        appuifw.query(u"RetroTele " + VERSION + u"\nMade by\nManoj Anasuri\n"
                      u"Free app. Support:\n" + to_u(SUPPORT), "query")

    def exit(self):
        boot_log("exit requested")
        self.close_inline()
        if self.upload is not None:
            if not appuifw.query(tr(u"Cancel the upload and exit?"), "query"):
                return
            self.cancel_upload()
        self.hash_job = None
        if isinstance(self.view, tgui.PlayerView):
            self.view.close()
        if isinstance(self.view, tgui.RecordView) or self.screen in ("videonote", "gallery"):
            self.view.close()
        self.stop_voice()
        if self.voice is not None:
            self.voice.forget()
        if isinstance(self.view, tgui.CallTestView):
            self.view.stop()
        if self.client is not None and self.client.call_busy():
            self.client.hang_up()
        self.stop_call_audio()
        self.drop_keys()
        if self.client is not None and self.client.me is not None:
            self.save_cache()
        self.net.cancel_all()
        # close the Telegram connections now: a socket with a pending read
        # keeps the app from closing (it stayed on a white screen)
        if self.client is not None:
            for sess in self.client.sessions.values():
                sess.state = "closed"
                sess.gen = sess.gen + 1
                c = getattr(sess, "conn", None)
                sess.conn = None
                if c is not None:
                    try:
                        c.hard_close()
                    except:
                        pass
        try:
            self.net.close_all()
        except:
            pass
        self.lock.signal()

    def run(self):
        appuifw.app.title = APP
        tgui.right_key(self.exit, u"Exit")
        if tgui.TOUCH[0] or tgui.init_touch():
            # Nokia 808 and other touch phones: no on-screen arrow pad, portrait
            boot_log("touch screen")
            try:
                appuifw.app.directional_pad = False
            except:
                pass
            try:
                import glview
                if not glview.WIDE[0]:
                    appuifw.app.orientation = "portrait"
            except:
                pass
        try:
            appuifw.app.focus = self.app_focus
        except:
            pass
        self.set_screen("large")
        self.view = tgui.WelcomeView(self, [u"Starting..."], 1)
        self.view.show()
        appuifw.app.menu = [(tr(u"Exit"), self.exit)]
        self.net.later(0.3, self.start)
        self.lock.wait()
        self.net.cancel_all()
        appuifw.app.menu = []
        appuifw.app.body = None
        if tgui.FACE:
            tgui.drop_faces()
        boot_log("closing")
        try:
            appuifw.app.set_exit()   # end the app process when the script returns
        except:
            pass


def sets():
    """The pages of touch phones: settings, new chats, my profile."""
    import tgsets
    return tgsets


def px():
    """The proxy: its settings and links (touch phones)."""
    import tgproxy
    return tgproxy


def touch_screens():
    """Touch phones get the screens of Telegram for Android (tgdroid.py)."""
    global InlineEditor
    if not tgui.init_touch():
        return
    import tgdroid
    tgdroid.install()
    InlineEditor = tgdroid.Editor
    import tgask
    tgask.install()                      # questions and "pick one" lists are the phone's own
    DROID[0] = tgdroid


def main():
    try:
        touch_screens()
        app = App()
        app.run()
        boot_log("app ended normally")
    except:
        show_crash("main")


if not getattr(appuifw, "FAKE", 0):
    main()
