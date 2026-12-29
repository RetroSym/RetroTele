# Proxies (proxy.py): links, secrets, and whole connections of mtproto.Session through
# stand-in servers in this process. They play the proxy and Telegram; nothing leaves the PC.
import sys, os, struct, time, hashlib, hmac
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]
import pcnet, proxy, mtproto, tgcrypto
from tgcrypto import AES256

KEY = "0123456789abcdef0123456789abcdef"
DOMAIN = "www.example.com"
EE = "ee" + KEY + DOMAIN.encode("hex")


def bad(f, *a):
    try:
        f(*a)
    except proxy.Bad:
        return 1
    return 0


# ---- what the user enters
import base64
assert proxy.read_secret(KEY) == KEY.decode("hex")
assert proxy.read_secret(" DD" + KEY.upper()) == "\xdd" + KEY.decode("hex")
assert proxy.read_secret(EE) == EE.decode("hex")
for enc in (base64.b64encode, base64.urlsafe_b64encode):
    t = enc(EE.decode("hex"))
    assert proxy.read_secret(t) == proxy.read_secret(t.rstrip("=")) == EE.decode("hex")
for t in ("", "abc", KEY[:-2], "aa" + KEY, "ee" + KEY, KEY + "\xc3\xa9", "\xd0\xb0" * 16):
    assert bad(proxy.read_secret, t), t
for a in (("", 443), ("host", "x"), ("host", 0), ("host", 70000), ("::1", 443), ("http://a", 443)):
    assert bad(proxy.Proxy, proxy.MT, a[0], a[1], KEY), a

L = proxy.read_link
want = {"kind": "mtproto", "host": "a.b.org", "port": "443", "secret": EE, "user": "", "password": ""}
for t in ("tg://proxy?server=a.b.org&port=443&secret=" + EE,
          "https://t.me/proxy?server=a.b.org&port=443&secret=" + EE,
          " T.me/proxy/?port=443&server=a.b.org&secret=" + EE + "#x"):
    assert L(t) == want, (t, L(t))
assert L("tg://proxy?server=a&port=1&secret=7g+/A%3D%3D")["secret"] == "7g+/A=="
s = L("https://t.me/socks?server=1.2.3.4&port=1080&user=me%40x&pass=p%26q")
assert (s["kind"], s["user"], s["password"]) == ("socks5", "me@x", "p&q")
for t in ("t.me/durov", "tg://resolve?domain=proxy", "https://example.com/proxy?server=a", "proxy", "t.me/proxy"):
    assert L(t) is None, t

# ---- counter mode: NIST SP 800-38A F.5.5, in odd pieces, and the counter running over
k = "603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4".decode("hex")
iv = "f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff".decode("hex")
plain = ("6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51"
         "30c81c46a35ce411e5fbc1191a0a52eff69f2445df4f9b17ad2b417be66c3710").decode("hex")
ct = ("601ec313775789a5b7a7f504bbf3d228f443e3ca4d62b59aca84e990cacaf5c5"
      "2b0930daa23de94ce87017ba2d84988ddfc9c58db67aada613c2dd08457941a6").decode("hex")
c = tgcrypto.Ctr(k, iv)
assert "".join([c(plain[:5]), c(plain[5:5]), c(plain[5:16]), c(plain[16:47]), c(plain[47:])]) == ct
c = tgcrypto.Ctr(k, "\xff" * 16)
assert tgcrypto._ctr_ref("\x00" * 32, k, "\xff" * 16, 0) == c("\x00" * 20) + c("\x00" * 12)
assert tgcrypto.hmac_sha256("k" * 16, "abc") == hmac.new("k" * 16, "abc", hashlib.sha256).digest()

# ---- fake TLS: the proxy looks for exactly 517 bytes with these at the start
for i in range(40):
    h, mac = proxy.client_hello("s" * 16, DOMAIN, 1767000000)
    assert len(h) == 517 and h[:11] == "\x16\x03\x01\x02\x00\x01\x00\x01\xfc\x03\x03", len(h)
    p = 44 + 32
    p = p + 2 + struct.unpack(">H", h[p:p + 2])[0] + 2
    assert struct.unpack(">H", h[p:p + 2])[0] == len(h) - p - 2
    p = p + 2
    kinds = []
    while p < len(h):
        t, n = struct.unpack(">HH", h[p:p + 4])
        assert t not in kinds
        kinds.append(t)
        if t == 0:
            assert h[p + 9:p + 4 + n] == DOMAIN
        p = p + 4 + n
    assert p == len(h) and 43 in kinds and 51 in kinds
assert proxy.hello_length("") == proxy.hello_length("\x16\x03") == 0
assert proxy.hello_length("HTTP/1.1") == proxy.hello_length("\x15\x03\x03") == -1


# ---- the servers

class Reader(object):
    """Runs a generator that yields how many bytes it needs next (0: whatever comes)."""

    def __init__(self, conn, play, *a):
        self.conn, self.buf, self.out, self.busy = conn, "", [], 0
        self.g = play(self, *a)
        self.need = self.g.next()
        conn.recv(self.got)

    def got(self, d):
        if not d:
            return
        self.buf += d
        try:
            while self.buf and len(self.buf) >= self.need:
                n = self.need or len(self.buf)
                d, self.buf = self.buf[:n], self.buf[n:]
                self.need = self.g.send(d)
        except StopIteration:
            NET.later(0.1, self.conn.close)
            return
        self.conn.recv(self.got)

    def send(self, d):
        self.out.append(d)
        self.pump()

    def pump(self):
        if self.out and not self.busy:
            self.busy = 1
            d, self.out = "".join(self.out), []
            self.conn.send(d, self.sent, lambda e: None)

    def sent(self):
        self.busy = 0
        self.pump()


def telegram(r, tag, read, write):
    """Every packet comes back, in the same format."""
    buf = ""
    while 1:
        while len(buf) >= 4 and len(buf) >= 4 + struct.unpack("<I", buf[:4])[0]:
            n = struct.unpack("<I", buf[:4])[0]
            GOT.append(buf[4:4 + n])
            back = GOT[-1]
            if tag == "\xdd" * 4:
                back = mtproto.unpad(back) + "p" * 13
            write(struct.pack("<I", len(back)) + back)
            buf = buf[4 + n:]
        buf += read((yield 0))


def chain(first, *a):
    """A player that ends with a generator: goes on as that one."""
    def play(r):
        g = first(r, *a)
        v = g.next()
        while 1:
            if type(v) is not int:
                g = v
                v = g.next()
            d = yield v
            v = g.send(d)
    return play


def socks(r, user, password):
    v, n = map(ord, (yield 2))
    ways = yield n
    assert v == 5
    if user:
        if "\x02" not in ways:
            r.send("\x05\xff")
            return
        r.send("\x05\x02")
        n = ord((yield 2)[1])
        u = yield n
        n = ord((yield 1))
        p = yield n
        r.send("\x01" + chr((u, p) != (user, password)))
    else:
        r.send("\x05\x00")
    d = yield 10
    assert d == "\x05\x01\x00\x01" + "\x95\x9a\xa7\x33" + "\x01\xbb", repr(d)
    r.send("\x05\x00\x00\x03\x04host\x00\x50")
    tag = yield 4
    assert tag == "\xee" * 4
    yield telegram(r, tag, lambda d: d, r.send)


def scrambled(r, dc, want):
    d = yield 64
    yield behind(r, d, dc, want, lambda x: x, r.send)


def behind(r, d, dc, want, read, write):
    key = KEY.decode("hex")
    b = d[::-1]
    down = tgcrypto.Ctr(hashlib.sha256(d[8:40] + key).digest(), d[40:56])
    up = tgcrypto.Ctr(hashlib.sha256(b[8:40] + key).digest(), b[40:56])
    x = down(d)
    assert x[56:60] == want and struct.unpack("<h", x[60:62])[0] == dc, repr(x[56:])
    return telegram(r, want, lambda s: down(read(s)), lambda s: write(up(s)))


def tls(r, right):
    h = yield 517
    key = KEY.decode("hex")
    mac = hmac.new(key, h[:11] + "\0" * 32 + h[43:], hashlib.sha256).digest()
    assert mac[:28] == h[11:39]
    t = struct.unpack("<I", "".join([chr(ord(a) ^ ord(b)) for a, b in zip(mac[28:], h[39:43])]))[0]
    assert abs(t - time.time()) < 5, t
    a = ("\x16\x03\x03\x00\x7a\x02\x00\x00\x76\x03\x03" + "\0" * 32 + "x" * 84 +
         "\x14\x03\x03\x00\x01\x01" + "\x17\x03\x03\x09\x00" + "y" * 0x900)
    mac = hmac.new(key, h[11:43] + a, hashlib.sha256).digest()
    if not right:
        mac = mac[::-1]
    a = a[:11] + mac + a[43:]
    r.send(a[:50])                      # comes in pieces
    NET.later(0.05, lambda: r.send(a[50:]))
    d = yield 6
    assert d == "\x14\x03\x03\x00\x01\x01"
    st = {"b": ""}

    def read(s):
        st["b"] += s
        o = ""
        while len(st["b"]) >= 5:
            assert st["b"][:3] == "\x17\x03\x03"
            n = struct.unpack(">H", st["b"][3:5])[0]
            assert n <= 2878
            if len(st["b"]) < 5 + n:
                break
            o += st["b"][5:5 + n]
            st["b"] = st["b"][5 + n:]
        return o

    def write(s):
        for i in range(0, len(s), 1000):
            r.send("\x17\x03\x03" + struct.pack(">H", len(s[i:i + 1000])) + s[i:i + 1000])
    first = ""
    while len(first) < 64:
        first += read((yield 0))
    g = behind(r, first[:64], 2, "\xdd" * 4, lambda s: s, write)

    def rest():
        g.next()
        if first[64:]:
            g.send(first[64:])
        while 1:
            g.send(read((yield 0)))
    yield rest()


def silent(r):
    while 1:
        yield 0


def rude(r):
    yield 1
    r.send("HTTP/1.1 400 Bad Request\r\n\r\n")


class Events(object):
    def log(self, m):
        pass
    status = saved = update = connected = log

    def disconnected(self, s, why):
        LOST.append(why)


def go(play, p, dc=2, secs=8, size=20000):
    """One Session through p to a server that plays play. Returns the packets that came back."""
    global GOT, SEEN, LOST, NET
    GOT, SEEN, LOST, back = [], [], [], []
    NET = pcnet.SelectNet()
    port = 18765
    keep = []
    sock = NET.listen(port, lambda c, a=None: keep.append(Reader(c, play)))
    proxy.USE[0] = p
    proxy.SEEN[0] = lambda ok, why: (SEEN.append((ok, why)), ok or NET.stop())
    s = mtproto.Session(NET, None, Events(), dc, "K" * 256)
    sent = ["\x01" * 24 + "a" * 32, "\x02" * 24 + "b" * size, "\x00" * 16 + "\x05\0\0\0hello"]

    def got(pkt):
        back.append(pkt)
        if len(back) == len(sent):
            NET.stop()
    s.packet = got
    ready = s.on_connect

    def on(conn, gen):
        ready(conn, gen)
        map(s.send_packet, sent)
    s.on_connect = on
    s.start()
    NET.later(secs, NET.stop)
    NET.run()
    s.close()
    NET.unlisten(sock)
    proxy.USE[0] = proxy.SEEN[0] = None
    return back == sent


H = "127.0.0.1"
P = proxy.Proxy
MT, SO = proxy.MT, proxy.SOCKS
assert go(chain(socks, "", ""), P(SO, H, 18765)) and SEEN == [(1, u"")], (SEEN, LOST)
assert go(chain(socks, "me", "pw"), P(SO, H, 18765, "", "me", "pw"))
assert not go(chain(socks, "me", "pw"), P(SO, H, 18765, "", "me", "no")) and not SEEN[0][0]
assert SEEN[0][1] == u"wrong user name or password"
assert not go(chain(socks, "me", "pw"), P(SO, H, 18765)) and SEEN[0][1] == u"wrong user name or password"
assert go(chain(scrambled, 2, "\xee" * 4), P(MT, H, 18765, KEY))
assert go(chain(scrambled, 5, "\xdd" * 4), P(MT, H, 18765, "dd" + KEY), 5)
assert go(chain(tls, 1), P(MT, H, 18765, EE)) and SEEN == [(1, u"")], (SEEN, LOST)
assert not go(chain(tls, 0), P(MT, H, 18765, EE)) and SEEN[0][1].find(u"wrong secret") == 0, SEEN
for p in (P(SO, H, 18765), P(MT, H, 18765, EE)):
    assert not go(rude, p) and not SEEN[0][0], SEEN
proxy.WAIT = 0.5                         # nobody answers: given up, never stuck
for p in (P(SO, H, 18765), P(MT, H, 18765, EE), P(MT, H, 18765, KEY)):
    t = time.time()
    assert not go(silent, p) and SEEN[0] == (0, u"no answer") and time.time() - t < 3, SEEN
assert not go(silent, P(SO, H, 18764)) and not SEEN[0][0]       # nothing listens there
print "proxy OK"
