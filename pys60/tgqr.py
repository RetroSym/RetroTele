# Tiny QR encoder for the login screen: byte mode, error level L, version 4
# only (33x33, up to 78 bytes). Python 2.2 safe. make(text) returns 33 lists
# of 0/1 (1 = dark); tests/test_qr.py checks it against the "qrcode" package.

N = 33
DATA_CW = 80
EC_CW = 20

# GF(256) with polynomial 0x11D
EXP = [0] * 512
LOG = [0] * 256


def _init_gf():
    x = 1
    for i in range(255):
        EXP[i] = x
        LOG[x] = i
        x = x * 2
        if x > 255:
            x = x ^ 0x11D
    for i in range(255, 512):
        EXP[i] = EXP[i - 255]


_init_gf()


def _gen_poly(n):
    g = [1]
    for i in range(n):
        ng = [0] * (len(g) + 1)
        for j in range(len(g)):
            ng[j] = ng[j] ^ g[j]
            ng[j + 1] = ng[j + 1] ^ gmul(g[j], EXP[i])
        g = ng
    return g


def gmul(a, b):
    if a == 0 or b == 0:
        return 0
    return EXP[LOG[a] + LOG[b]]


def _ec(data):
    g = _gen_poly(EC_CW)
    rem = [0] * EC_CW
    for d in data:
        f = d ^ rem[0]
        rem = rem[1:] + [0]
        if f:
            for i in range(EC_CW):
                rem[i] = rem[i] ^ gmul(g[i + 1], f)
    return rem


def _codewords(text):
    n = len(text)
    if n > 78:
        raise ValueError("QR text too long")
    bits = [0, 1, 0, 0]
    for i in range(7, -1, -1):
        bits.append((n >> i) & 1)
    for ch in text:
        c = ord(ch)
        for i in range(7, -1, -1):
            bits.append((c >> i) & 1)
    cap = DATA_CW * 8
    t = cap - len(bits)
    if t > 4:
        t = 4
    bits = bits + [0] * t
    while len(bits) % 8:
        bits.append(0)
    cw = []
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i + 8]:
            v = v * 2 + b
        cw.append(v)
    pad = [0xEC, 0x11]
    k = 0
    while len(cw) < DATA_CW:
        cw.append(pad[k % 2])
        k = k + 1
    return cw + _ec(cw)


def _bch(fmt):
    v = fmt * 1024
    for i in range(14, 9, -1):
        if (v >> i) & 1:
            v = v ^ (0x537 * (2 ** (i - 10)))
    return (fmt * 1024 + v) ^ 0x5412


def _mask_fn(m, r, c):
    if m == 0:
        return (r + c) % 2 == 0
    if m == 1:
        return r % 2 == 0
    if m == 2:
        return c % 3 == 0
    if m == 3:
        return (r + c) % 3 == 0
    if m == 4:
        return (r // 2 + c // 3) % 2 == 0
    if m == 5:
        return (r * c) % 2 + (r * c) % 3 == 0
    if m == 6:
        return ((r * c) % 2 + (r * c) % 3) % 2 == 0
    return ((r + c) % 2 + (r * c) % 3) % 2 == 0


def _base():
    """Matrix with the fixed patterns; res marks the reserved cells."""
    m = []
    res = []
    for i in range(N):
        m.append([0] * N)
        res.append([0] * N)

    def put(r, c, v):
        m[r][c] = v
        res[r][c] = 1

    for (r0, c0) in ((0, 0), (0, N - 7), (N - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr = r0 + r
                cc = c0 + c
                if rr < 0 or cc < 0 or rr >= N or cc >= N:
                    continue
                v = 0
                if 0 <= r <= 6 and 0 <= c <= 6:
                    if r == 0 or r == 6 or c == 0 or c == 6:
                        v = 1
                    elif 2 <= r <= 4 and 2 <= c <= 4:
                        v = 1
                put(rr, cc, v)
    for i in range(8, N - 8):
        put(6, i, (i + 1) % 2)
        put(i, 6, (i + 1) % 2)
    for r in range(-2, 3):          # alignment pattern centred on (26, 26)
        for c in range(-2, 3):
            v = 0
            if r == -2 or r == 2 or c == -2 or c == 2 or (r == 0 and c == 0):
                v = 1
            put(26 + r, 26 + c, v)
    put(N - 8, 8, 1)                # the always-dark module
    for i in range(9):
        res[8][i] = 1
        res[i][8] = 1
    for i in range(8):
        res[8][N - 1 - i] = 1
        res[N - 1 - i][8] = 1
    return m, res


def _place(m, res, cw, mask):
    bits = []
    for v in cw:
        for i in range(7, -1, -1):
            bits.append((v >> i) & 1)
    k = 0
    up = 1
    c = N - 1
    while c > 0:
        if c == 6:
            c = c - 1
        for step in range(N):
            r = step
            if up:
                r = N - 1 - step
            for cc in (c, c - 1):
                if not res[r][cc]:
                    b = 0
                    if k < len(bits):
                        b = bits[k]
                    k = k + 1
                    if _mask_fn(mask, r, cc):
                        b = b ^ 1
                    m[r][cc] = b
        up = 1 - up
        c = c - 2


def _format(m, mask):
    f = _bch(8 + mask)       # error level L is 01
    for i in range(15):
        b = (f >> i) & 1
        if i < 6:
            m[i][8] = b
        elif i < 8:
            m[i + 1][8] = b
        else:
            m[N - 15 + i][8] = b
        if i < 8:
            m[8][N - 1 - i] = b
        elif i < 9:
            m[8][7] = b
        else:
            m[8][14 - i] = b


def _penalty(m):
    p = 0
    for line in (m, [[m[r][c] for r in range(N)] for c in range(N)]):
        for row in line:
            run = 1
            for i in range(1, N):
                if row[i] == row[i - 1]:
                    run = run + 1
                else:
                    if run >= 5:
                        p = p + run - 2
                    run = 1
            if run >= 5:
                p = p + run - 2
            s = "".join([str(x) for x in row])
            for pat in ("10111010000", "00001011101"):
                i = s.find(pat)
                while i >= 0:
                    p = p + 40
                    i = s.find(pat, i + 1)
    for r in range(N - 1):
        for c in range(N - 1):
            if m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                p = p + 3
    dark = 0
    for row in m:
        for x in row:
            dark = dark + x
    k = abs(dark * 100 // (N * N) - 50) // 5
    return p + k * 10


def make(text, mask=None):
    """Returns the QR matrix of text (a byte string) as N lists of 0/1."""
    cw = _codewords(text)
    best = None
    masks = range(8)
    if mask is not None:
        masks = [mask]
    for mk in masks:
        m, res = _base()
        _place(m, res, cw, mk)
        _format(m, mk)
        p = 0
        if mask is None:
            p = _penalty(m)
        if best is None or p < best[0]:
            best = (p, m)
    return best[1]


_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"


def b64url(s):
    """URL-safe base64 without padding (the login token goes into tg://login?token=)."""
    out = []
    for i in range(0, len(s), 3):
        chunk = s[i:i + 3]
        v = 0
        for ch in chunk:
            v = v * 256 + ord(ch)
        v = v * (256 ** (3 - len(chunk)))
        part = [_B64[(v >> 18) & 63], _B64[(v >> 12) & 63], _B64[(v >> 6) & 63], _B64[v & 63]]
        out.append("".join(part[:len(chunk) + 1]))
    return "".join(out)
