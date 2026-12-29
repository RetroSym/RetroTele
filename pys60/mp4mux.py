# Makes the MP4 of a video note from what the phone's encoders wrote (Python 2.2 compatible).
# Both inputs are records: time in ms (32-bit, little endian), length, data. Video data is
# H.264 Annex B (tgvideo.exe, command F), sound data is one or more raw AAC frames a record
# (record.cpp of tgplay). The index goes in front, so the note plays while it downloads.

import struct
from struct import pack

RATES = [96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000]


def records(path):
    f = open(path, "rb")
    out = []
    while 1:
        h = f.read(8)
        if len(h) < 8:
            break
        ms, n = struct.unpack("<ii", h)
        d = f.read(max(n, 0))
        if len(d) != n:
            break                          # the last one was not finished
        out.append((ms, d))
    f.close()
    return out


def nals(d):
    """The units of an Annex B buffer."""
    out = []
    i = d.find("\x00\x00\x01")
    while i >= 0:
        j = d.find("\x00\x00\x01", i + 3)
        if j < 0:
            u = d[i + 3:]
        else:
            u = d[i + 3:j]
            if u[-1:] == "\x00":
                u = u[:-1]                 # the next one has a four-byte start code
        if u:
            out.append(u)
        i = j
    return out


def video_samples(recs):
    """(sps, pps, [(ms, data, key)]), starting with a key picture."""
    sps = pps = None
    out = []
    recs.reverse()
    while recs:
        ms, d = recs.pop()                 # a minute is 4 MB: not twice in memory
        s = ""
        key = 0
        for u in nals(d):
            t = ord(u[0]) & 31
            if t == 7:
                sps = sps or u
            elif t == 8:
                pps = pps or u
            elif t == 1 or t == 5:
                s = s + pack(">I", len(u)) + u
                if t == 5:
                    key = 1
        if s and (out or key):
            if out and ms <= out[-1][0]:
                ms = out[-1][0] + 1
            out.append((ms, s, key))
    return sps, pps, out


def box(name, *parts):
    d = "".join(parts)
    return pack(">I", len(d) + 8) + name + d


def full(name, flags, *parts):
    return box(name, pack(">I", flags), *parts)


def runs(vals):
    """[(count, value)] of equal neighbours."""
    out = []
    for v in vals:
        if out and out[-1][1] == v:
            out[-1][0] = out[-1][0] + 1
        else:
            out.append([1, v])
    return out


MATRIX = pack(">9I", 65536, 0, 0, 0, 65536, 0, 0, 0, 1073741824)


def descr(tag, d):
    return chr(tag) + chr(len(d)) + d


def track(num, kind, scale, durs, sizes, keys, chunks, entry, ms, w=0, h=0):
    """chunks: [(offset, samples)]"""
    total = 0
    for d in durs:
        total = total + d
    if kind == "vide":
        head = full("vmhd", 1, "\x00" * 8)
        vol = 0
    else:
        head = full("smhd", 0, "\x00" * 4)
        vol = 256
    stts = ""
    r = runs(durs)
    for n, v in r:
        stts = stts + pack(">II", n, v)
    stsc = ""
    ns = 0
    i = 0
    last = None
    for off, n in chunks:
        i = i + 1
        if n != last:
            stsc = stsc + pack(">III", i, n, 1)
            ns = ns + 1
            last = n
    tables = [full("stsd", 0, pack(">I", 1), entry),
              full("stts", 0, pack(">I", len(r)), stts)]
    if keys is not None:
        k = "".join([pack(">I", x) for x in keys])
        tables.append(full("stss", 0, pack(">I", len(keys)), k))
    tables = tables + [
        full("stsc", 0, pack(">I", ns), stsc),
        full("stsz", 0, pack(">II", 0, len(sizes)), "".join([pack(">I", x) for x in sizes])),
        full("stco", 0, pack(">I", len(chunks)), "".join([pack(">I", c[0]) for c in chunks]))]
    return box("trak",
               full("tkhd", 3, pack(">5I", 0, 0, num, 0, ms), "\x00" * 8,
                    pack(">4H", 0, 0, vol, 0), MATRIX, pack(">2I", w * 65536, h * 65536)),
               box("mdia",
                   full("mdhd", 0, pack(">4I2H", 0, 0, scale, total, 0x55C4, 0)),
                   full("hdlr", 0, "\x00" * 4, kind, "\x00" * 13),
                   box("minf", head,
                       box("dinf", full("dref", 0, pack(">I", 1), full("url ", 1))),
                       box("stbl", *tables))))


def make(video, sound, out, w, h, rate=48000, channels=1):
    """Writes out; returns its length in ms. sound may be None."""
    sps, pps, vs = video_samples(records(video))
    if sps is None or pps is None or len(vs) < 2:
        raise ValueError("no pictures")
    t0 = vs[0][0]
    vd = []
    for i in range(1, len(vs)):
        vd.append(vs[i][0] - vs[i - 1][0])
    vd.append(vd[-1])
    ms = vs[-1][0] - t0 + vd[-1]
    au = []
    if sound is not None:
        # the time of a record is when it was complete at the earliest: some come in groups
        recs = records(sound)
        if recs:
            begin = min([recs[i][0] - (i + 1) * 1024000.0 / rate for i in range(len(recs))])
            i = 0
            for t, d in recs:
                at = begin + i * 1024 * 1000.0 / rate - t0
                if at >= 0 and at < ms:
                    au.append(d)
                i = i + 1
    avc = box("avc1", "\x00" * 6, pack(">H", 1), "\x00" * 16, pack(">2H", w, h),
              pack(">3IH", 72 * 65536, 72 * 65536, 0, 1), "\x00" * 32, pack(">2H", 24, 65535),
              box("avcC", "\x01" + sps[1:4] + "\xff\xe1" + pack(">H", len(sps)) + sps +
                  "\x01" + pack(">H", len(pps)) + pps))
    asc = 2 * 2048 + RATES.index(rate) * 128 + channels * 8
    esds = descr(3, "\x00\x02\x00" + descr(4, "\x40\x15" + "\x00" * 11 + descr(5, pack(">H", asc))) +
                 descr(6, "\x02"))
    aac = box("mp4a", "\x00" * 6, pack(">H", 1), "\x00" * 8,
              pack(">6H", channels, 16, 0, 0, rate, 0),
              full("esds", 0, esds))
    # half a second of pictures, then the sound that belongs to it
    order = []
    vi = ai = 0
    end = 500
    while vi < len(vs) or ai < len(au):
        n = vi
        while n < len(vs) and (vs[n][0] - t0 < end or end >= ms):
            n = n + 1
        if n > vi:
            order.append(("v", vi, n))
        vi = n
        n = ai
        while n < len(au) and (n * 1024000.0 / rate < end or end >= ms):
            n = n + 1
        if n > ai:
            order.append(("a", ai, n))
        ai = n
        end = end + 500
    ftyp = box("ftyp", "isom", pack(">I", 512), "isomiso2avc1mp41")

    def moov(at):
        vc = []
        ac = []
        for k, a, b in order:
            if k == "v":
                vc.append((at, b - a))
                for i in range(a, b):
                    at = at + len(vs[i][1])
            else:
                ac.append((at, b - a))
                for i in range(a, b):
                    at = at + len(au[i])
        keys = []
        for i in range(len(vs)):
            if vs[i][2]:
                keys.append(i + 1)
        t = [track(1, "vide", 1000, vd, [len(x[1]) for x in vs], keys, vc, avc, ms, w, h)]
        if au:
            t.append(track(2, "soun", rate, [1024] * len(au), [len(x) for x in au], None, ac, aac, ms))
        return box("moov", full("mvhd", 0, pack(">5IH", 0, 0, 1000, ms, 65536, 256),
                                "\x00" * 10, MATRIX, "\x00" * 24, pack(">I", 3)), *t), at
    size = len(moov(0)[0])
    head, stop = moov(len(ftyp) + size + 8)
    f = open(out, "wb")
    f.write(ftyp + head + pack(">I", stop - len(ftyp) - size) + "mdat")
    for k, a, b in order:
        for i in range(a, b):
            if k == "v":
                f.write(vs[i][1])
            else:
                f.write(au[i])
    f.close()
    return ms
