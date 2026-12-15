# Voice messages: oggopus.py (Ogg reader + WAV writer) with the desktop build of
# native/tgopusdec. Run with Python 2.7:
#   sh native/tgopusdec/host_build.sh   (makes /tmp/tgopusdec_host)
#   TGOPUSDEC_DIR=/tmp/tgopusdec_host python2 pys60/tests/test_oggopus.py
import os
import sys
import struct
import subprocess
import zlib

D = os.environ.get("TGOPUSDEC_DIR", "/tmp/tgopusdec_host")
sys.path.insert(0, D)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import oggopus

assert oggopus.available(), "tgopusdec not built"

# Ogg CRC: polynomial 0x04c11db7, no reflection
TABLE = []
for i in range(256):
    r = i << 24
    for _ in range(8):
        r = ((r << 1) ^ 0x04c11db7) if r & 0x80000000 else (r << 1)
    TABLE.append(r & 0xffffffff)


def crc(data):
    c = 0
    for ch in data:
        c = ((c << 8) & 0xffffffff) ^ TABLE[((c >> 24) & 0xff) ^ ord(ch)]
    return c


def page(packets, granule, seq, flags, serial=1234):
    lace = []
    for p in packets:
        n = len(p)
        while n >= 255:
            lace.append(255)
            n -= 255
        lace.append(n)
    hdr = "OggS" + struct.pack("<BBqIIIB", 0, flags, granule, serial, seq, 0, len(lace))
    body = "".join(chr(x) for x in lace) + "".join(packets)
    raw = hdr + body
    c = crc(raw)
    return raw[:22] + struct.pack("<I", c) + raw[26:]


def make_ogg(packets, pre_skip, samples):
    head = "OpusHead" + struct.pack("<BBHIhB", 1, 1, pre_skip, 48000, 0, 0)
    tags = "OpusTags" + struct.pack("<I", 4) + "test" + struct.pack("<I", 0)
    out = [page([head], 0, 0, 2), page([tags], 0, 1, 0)]
    seq = 2
    g = 0
    for i in range(0, len(packets), 25):          # 25 packets (0.5 s) per page
        chunk = packets[i:i + 25]
        g += 960 * len(chunk)
        last = i + 25 >= len(packets)
        gran = (pre_skip + samples) if last else g
        out.append(page(chunk, gran, seq, 4 if last else 0))
        seq += 1
    return "".join(out)


def tone(hz, secs):
    p = subprocess.Popen([os.path.join(D, "opus_rawenc"), str(hz), str(secs)],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = p.communicate()
    la = int(err.split()[-1])
    pk = []
    pos = 0
    while pos < len(out):
        n = struct.unpack(">H", out[pos:pos + 2])[0]
        pk.append(out[pos + 2:pos + 2 + n])
        pos += 2 + n
    return pk, la


def crossings(pcm):
    s = struct.unpack("<%dh" % (len(pcm) // 2), pcm)
    n = 0
    for i in range(1, len(s)):
        if (s[i - 1] < 0) != (s[i] < 0):
            n += 1
    return n


for rate in (16000, 24000, 48000):
    pk, la = tone(440, 3)
    data = make_ogg(pk, la, 3 * 48000)
    pcm, ch = oggopus.to_pcm(data, rate)
    assert ch == 1
    secs = len(pcm) / 2.0 / rate
    assert abs(secs - 3.0) < 0.01, secs
    # the middle second: 440 Hz has 880 zero crossings per second
    mid = pcm[rate * 2:rate * 4]
    c = crossings(mid)
    assert 860 <= c <= 900, (rate, c)
    print("rate %d: %.3f s, %d crossings in 1 s" % (rate, secs, c))

# a page split across Ogg segments of 255 bytes, and garbage before the first page
pk = ["x" * 600, "y" * 10]
raw = page(pk, 0, 0, 0)
got, g = oggopus.read_packets("junk" + raw)
assert got == pk, [len(x) for x in got]

# to_wav writes a playable file
pk, la = tone(300, 1)
src = "/tmp/oggopus_test.ogg"
open(src, "wb").write(make_ogg(pk, la, 48000))
secs = oggopus.to_wav(src, "/tmp/oggopus_test.wav")
w = open("/tmp/oggopus_test.wav", "rb").read()
assert w[:4] == "RIFF" and w[8:16] == "WAVEfmt "
assert struct.unpack("<I", w[40:44])[0] == len(w) - 44
assert abs(secs - 1.0) < 0.01
print("oggopus OK (%s)" % oggopus.tgopusdec.version())
