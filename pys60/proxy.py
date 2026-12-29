# proxy.py - Telegram through a proxy: MTProxy (plain, dd and ee secrets) or SOCKS5.
#
# mtproto.Session opens every connection (login, chats, downloads, uploads) with connect()
# below. With a proxy on, what it gets is a Pipe: it has recv(), send() and close() like the
# phone's own connections and does the proxy's part in between.
# Calls do not come this way: they use UDP.
# Formats: core.telegram.org/mtproto/mtproto-transports, RFC 1928 and 1929, and for fake TLS
# what Telegram's own library sends. Python 2.2 syntax like the rest of the app.

import struct
import sys
import tgcrypto
from tgcrypto import random_bytes, sha256, hmac_sha256

SOCKS = "socks5"
MT = "mtproto"
WAIT = 20               # seconds for the first answer that shows the proxy works
RECORD = 2878           # bytes in one TLS record, as Telegram sends them
P25519 = pow(2 + 0 * tgcrypto.M32, 255) - 19

USE = [None]            # the Proxy in use, None: straight to Telegram
SEEN = [None]           # called with (1, "") when a proxy works, (0, why) when it does not


class Bad(Exception):
    """What was typed or received is not usable; the text says why."""


# ---------------------------------------------------------------- what the user enters

HEX = "0123456789abcdef"


def read_secret(t):
    """The bytes of a secret written in hex or base64 (both kinds of alphabet)."""
    t = "".join(t.split())
    low = t.lower()
    if len(low) >= 32 and len(low) % 2 == 0 and not filter(lambda c: c not in HEX, low):
        out = []
        for i in range(0, len(low), 2):
            out.append(chr(HEX.find(low[i]) * 16 + HEX.find(low[i + 1])))
        s = "".join(out)
    else:
        t = t.replace("-", "+").replace("_", "/")
        while t[-1:] == "=":
            t = t[:-1]
        import binascii
        if filter(lambda c: not (c.isalnum() or c in "+/"), t):
            raise Bad(u"The secret is not right.")
        try:
            s = binascii.a2b_base64(t + "=" * (-len(t) % 4))
        except:
            raise Bad(u"The secret is not right.")
    if len(s) == 16 or (len(s) == 17 and s[0] == "\xdd") or \
            (18 <= len(s) <= 17 + 182 and s[0] == "\xee"):
        return s
    raise Bad(u"The secret is not right.")


class Proxy:
    def __init__(self, kind, host, port, secret="", user="", password=""):
        self.kind = kind
        self.host = "".join(host.split())
        try:
            self.port = int(port)
        except:
            self.port = 0
        if not self.host or self.host.find(":") >= 0 or self.host.find("/") >= 0:
            raise Bad(u"The server name is not right.")
        if not 0 < self.port < 65536:
            raise Bad(u"The port is not right.")
        self.user = user
        self.password = password
        self.key = None
        self.padded = 0
        self.domain = None
        if kind == MT:
            s = read_secret(secret)
            self.key = s
            if len(s) > 16:
                self.key = s[1:17]
                self.padded = 1
                if s[0] == "\xee":
                    self.domain = s[17:]
        elif len(user) > 255 or len(password) > 255:
            raise Bad(u"The user name or password is too long.")


def unquote(t):
    parts = t.replace("+", " ").split("%")
    out = [parts[0]]
    for p in parts[1:]:
        try:
            out.append(chr(int(p[:2], 16)) + p[2:])
        except:
            out.append("%" + p)
    return "".join(out)


def read_link(t):
    """{"kind", "host", "port", "secret", "user", "password"} of a tg://proxy, tg://socks or
    t.me/proxy, t.me/socks link; None for anything else."""
    t = t.strip()
    low = t.lower()
    for pre in ("https://", "http://"):
        if low[:len(pre)] == pre:
            t = t[len(pre):]
            low = t.lower()
    for pre in ("tg://", "tg:", "t.me/", "telegram.me/", "telegram.dog/"):
        if low[:len(pre)] == pre:
            t = t[len(pre):]
            break
    else:
        return None
    i = t.find("?")
    if i < 0:
        return None
    what = t[:i].lower()
    if what[-1:] == "/":
        what = what[:-1]
    if what == "proxy":
        kind = MT
    elif what == "socks":
        kind = SOCKS
    else:
        return None
    d = {}
    for p in t[i + 1:].split("#")[0].split("&"):
        j = p.find("=")
        if j > 0:
            v = p[j + 1:]
            if p[:j] == "secret":
                v = v.replace("+", "%2B")          # base64, not a space
            d[p[:j].lower()] = unquote(v)
    return {"kind": kind, "host": d.get("server", ""), "port": d.get("port", ""),
            "secret": d.get("secret", ""), "user": d.get("user", ""),
            "password": d.get("pass", "")}


# ---------------------------------------------------------------- fake TLS (ee secrets)

def u16(n):
    return struct.pack(">H", n)


def ext(kind, body):
    return u16(kind) + u16(len(body)) + body


def share():
    """32 bytes that are a real point of Curve25519, like a browser's: a filter can tell."""
    while 1:
        k = random_bytes(31) + chr(ord(random_bytes(1)) & 127)
        b = list(k)
        b.reverse()
        x = tgcrypto.bytes_to_long("".join(b))
        y2 = (x * x * x + 486662 * x * x + x) % P25519
        if tgcrypto.powmod(y2, (P25519 - 1) / 2, P25519) == 1:
            return k


def client_hello(key, domain, now):
    """(517 bytes that look like a browser opening an https page, the 32 bytes the proxy
    knows us by)"""
    g = []
    for c in random_bytes(4):
        g.append(chr((ord(c) & 240) | 10) * 2)
    if g[3] == g[2]:                      # two extensions must not have the same number
        g[3] = chr(ord(g[3][0]) ^ 16) * 2
    suites = g[0] + ("\x13\x01\x13\x02\x13\x03\xc0\x2b\xc0\x2f\xc0\x2c\xc0\x30\xcc\xa9\xcc\xa8"
                     "\xc0\x13\xc0\x14\x00\x9c\x00\x9d\x00\x2f\x00\x35")
    name = "\x00" + u16(len(domain)) + domain
    keys = g[1] + "\x00\x01\x00" + "\x00\x1d\x00\x20" + share()
    algs = "\x04\x03\x08\x04\x04\x01\x05\x03\x08\x05\x05\x01\x08\x06\x06\x01"
    e = (g[2] + "\x00\x00" + ext(0, u16(len(name)) + name) + ext(23, "") + ext(65281, "\x00") +
         ext(10, "\x00\x08" + g[1] + "\x00\x1d\x00\x17\x00\x18") + ext(11, "\x01\x00") +
         ext(35, "") + ext(16, "\x00\x0c\x02h2\x08http/1.1") + ext(5, "\x01\x00\x00\x00\x00") +
         ext(13, u16(len(algs)) + algs) + ext(18, "") + ext(51, u16(len(keys)) + keys) +
         ext(45, "\x01\x01") + ext(43, "\x06" + g[0] + "\x03\x04\x03\x03") +
         ext(27, "\x02\x00\x02") + g[3] + "\x00\x01\x00")
    head = "\x20" + random_bytes(32) + u16(len(suites)) + suites + "\x01\x00"
    # 517 in all, the length proxies look for: 5 + 4 + version 2 + random 32 + head + 2 + e
    e = e + ext(21, "\x00" * max(517 - 45 - len(head) - len(e) - 4, 0))
    body = head + u16(len(e)) + e
    n = len(body) + 34
    start = "\x16\x03\x01" + u16(n + 4) + "\x01\x00" + u16(n) + "\x03\x03"
    mac = hmac_sha256(key, start + "\x00" * 32 + body)
    t = struct.unpack("<I", mac[28:])[0] ^ (long(now) & tgcrypto.M32)
    mac = mac[:28] + struct.pack("<I", t)
    return start + mac + body, mac


def hello_length(d):
    """How much of d is the proxy's answer to client_hello(): 0 when more must come, -1 when
    it is something else (the proxy sends strangers on to the real web page)."""
    p = 0
    for start in ("\x16\x03\x03", "\x14\x03\x03\x00\x01\x01\x17\x03\x03"):
        if d[p:p + len(start)] != start[:len(d) - p]:
            return -1
        p = p + len(start)
        if len(d) < p + 2:
            return 0
        p = p + 2 + struct.unpack(">H", d[p:p + 2])[0]
        if len(d) < p:
            return 0
    return p


# ---------------------------------------------------------------- the connection

def connect(net, host, port, dc, now, on_ok, on_err):
    """Like net.connect(host, port, on_ok, on_err), through the proxy when one is on."""
    p = USE[0]
    if p is None:
        net.connect(host, port, on_ok, on_err)
        return
    Pipe(p, net, host, port, dc, now, on_ok, on_err)


class Pipe:
    """tagged: the bytes that name the packet format are sent already.
    padded: every packet carries up to 15 bytes more than it needs."""
    tagged = 0
    padded = 0

    def __init__(self, p, net, host, port, dc, now, on_ok, on_err):
        self.p = p
        self.net = net
        self.goal = (host, port, dc)
        self.now = now
        self.on_ok = on_ok
        self.on_err = on_err
        self.conn = None
        self.buf = ""              # received, not yet understood
        self.step = None           # what to do with it until the way is free
        self.on_data = None
        self.over = 0              # failed or closed
        self.works = 0             # Telegram's first bytes came through
        self.enc = None
        self.dec = None
        self.tls = 0
        self.first = 1
        self.asked = 0
        net.later(WAIT, lambda self=self: self.on_ok is None or self.fail(u"no answer"))
        net.connect(p.host, p.port, self.opened, self.fail)

    def late(self):
        """Telegram did not answer the first thing that was sent."""
        if not self.works:
            self.fail(u"no answer")

    def fail(self, why):
        if self.over:
            return
        was = self.works
        self.shut()
        if not was and SEEN[0] is not None and USE[0] is self.p:
            SEEN[0](0, why)
        if self.on_ok is not None:
            f = self.on_err
            self.on_ok = self.on_err = None
            f(why)
        elif self.on_data is not None:
            f = self.on_data
            self.on_data = None
            f("")

    def shut(self):
        self.over = 1
        c = self.conn
        self.conn = None
        if c is not None:
            c.close()

    def opened(self, conn):
        if self.over:
            conn.close()
            return
        self.conn = conn
        if self.p.kind == SOCKS:
            self.step = self.socks_way
            if self.p.user:
                self.put("\x05\x02\x00\x02")
            else:
                self.put("\x05\x01\x00")
        elif self.p.domain is not None:
            self.step = self.tls_answer
            hello, self.mac = client_hello(self.p.key, self.p.domain, self.now)
            self.put(hello)
        else:
            self.free()
            return
        self.read()

    def put(self, data):
        self.conn.send(data, lambda: None, self.fail)

    def read(self):
        self.conn.recv(self.got)

    def got(self, data):
        if self.over:
            return
        if not data:
            self.fail(u"closed by the proxy")
            return
        if self.step is not None:
            self.buf = self.buf + data
            try:
                while self.step is not None and self.step():
                    pass
            except Bad:
                self.fail(sys.exc_info()[1].args[0])
                return
            if self.step is not None and not self.over:
                self.read()
            return
        self.give(data)

    def take(self, n):
        """The next n bytes, None when they are not there yet."""
        if len(self.buf) < n:
            return None
        d = self.buf[:n]
        self.buf = self.buf[n:]
        return d

    # ------------------------------------------------ SOCKS5

    def socks_way(self):
        d = self.take(2)
        if d is None:
            return 0
        if d == "\x05\x02" and self.p.user:
            self.step = self.socks_login
            self.put("\x01" + chr(len(self.p.user)) + self.p.user +
                     chr(len(self.p.password)) + self.p.password)
        elif d == "\x05\x00":
            self.socks_ask()
        elif d == "\x05\xff":
            raise Bad(u"wrong user name or password")
        else:
            raise Bad(u"this is not a SOCKS5 proxy")
        return 1

    def socks_login(self):
        d = self.take(2)
        if d is None:
            return 0
        if d[1] != "\x00":
            raise Bad(u"wrong user name or password")
        self.socks_ask()
        return 1

    def socks_ask(self):
        self.step = self.socks_answer
        host, port, dc = self.goal
        ip = "".join(map(lambda n: chr(int(n)), host.split(".")))
        self.put("\x05\x01\x00\x01" + ip + u16(port))

    def socks_answer(self):
        if len(self.buf) < 5:
            return 0
        if self.buf[1] != "\x00":
            raise Bad(u"the proxy cannot reach Telegram")
        n = {"\x01": 4, "\x04": 16, "\x03": 1 + ord(self.buf[4])}.get(self.buf[3])
        if n is None:
            raise Bad(u"this is not a SOCKS5 proxy")
        if self.take(6 + n) is None:
            return 0
        self.step = None
        self.free()
        return 0

    # ------------------------------------------------ MTProxy

    def tls_answer(self):
        n = hello_length(self.buf)
        if n == 0:
            return 0
        if n > 0:
            d = self.take(n)
            if hmac_sha256(self.p.key, self.mac + d[:11] + "\x00" * 32 + d[43:]) == d[11:43]:
                self.step = None
                self.tls = 1
                self.free()
                return 0
        # proxies also answer like this when the phone's clock is minutes off
        raise Bad(u"wrong secret, or the phone's date and time are wrong")

    def scramble(self):
        """The first 64 bytes: keys for both directions, the packet format, the data centre."""
        while 1:
            d = random_bytes(56)
            if d[0] != "\xef" and d[4:8] != "\x00" * 4 and d[:4] not in (
                    "HEAD", "POST", "GET ", "OPTI", "\xee" * 4, "\xdd" * 4, "\x16\x03\x01\x02"):
                break
        tag = "\xee"
        if self.p.padded:
            tag = "\xdd"
            self.padded = 1
        d = d + tag * 4 + struct.pack("<h", self.goal[2]) + random_bytes(2)
        back = list(d)
        back.reverse()
        back = "".join(back)
        self.enc = tgcrypto.Ctr(sha256(d[8:40] + self.p.key), d[40:56])
        self.dec = tgcrypto.Ctr(sha256(back[8:40] + self.p.key), back[40:56])
        self.tagged = 1
        return d[:56] + self.enc(d)[56:]

    def free(self):
        """The way to Telegram is open."""
        if self.p.kind == MT:
            self.hold = self.scramble()        # goes out with the first packet
        f = self.on_ok
        self.on_ok = self.on_err = None
        f(self)

    hold = ""

    # ------------------------------------------------ what Session uses

    def send(self, data, on_done, on_err):
        if self.over:
            self.net.later(0, lambda f=on_err: f("closed"))
            return
        if not self.asked:
            self.asked = 1
            self.net.later(WAIT, self.late)
        if self.enc is not None:
            data = self.hold + self.enc(data)
            self.hold = ""
        if self.tls:
            out = []
            if self.first:
                out.append("\x14\x03\x03\x00\x01\x01")
                self.first = 0
            for i in range(0, len(data), RECORD):
                d = data[i:i + RECORD]
                out.append("\x17\x03\x03" + u16(len(d)) + d)
            data = "".join(out)
        self.conn.send(data, on_done, on_err)

    def recv(self, on_data):
        if self.over:
            self.net.later(0, lambda f=on_data: f(""))
            return
        self.on_data = on_data
        if self.buf and self.first_rest:
            self.first_rest = 0                # came together with the end of the handshake
            d = self.buf
            self.buf = ""
            self.net.later(0, lambda self=self, d=d: self.over or self.give(d))
            return
        self.read()

    first_rest = 1

    def give(self, data):
        if self.tls:
            self.buf = self.buf + data
            out = []
            p = 0
            while len(self.buf) >= p + 5:
                kind = self.buf[p]
                n = struct.unpack(">H", self.buf[p + 3:p + 5])[0]
                if kind not in "\x14\x17" or self.buf[p + 1:p + 3] != "\x03\x03":
                    self.fail(u"the proxy sent something unknown")
                    return
                if len(self.buf) < p + 5 + n:
                    break
                if kind == "\x17":
                    out.append(self.buf[p + 5:p + 5 + n])
                p = p + 5 + n
            self.buf = self.buf[p:]
            data = "".join(out)
            if not data:
                self.read()
                return
        if self.dec is not None:
            data = self.dec(data)
        if not self.works:
            self.works = 1
            if SEEN[0] is not None and USE[0] is self.p:
                SEEN[0](1, u"")
        f = self.on_data
        self.on_data = None
        f(data)

    def close(self):
        """Session has had enough; that says nothing about the proxy."""
        self.on_ok = self.on_err = self.on_data = None
        if not self.over:
            self.shut()
