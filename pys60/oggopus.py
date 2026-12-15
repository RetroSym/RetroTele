# oggopus.py: turns a Telegram voice message (Ogg Opus) into a WAV file the phone can
# play. The Ogg pages are read here; the Opus decoding is native/tgopusdec (C, Opus 1.3.1).
# Python 2.2 compatible (N79) and Python 2.5 (Nokia 808).
import struct

try:
    import tgopusdec
except:
    tgopusdec = None


def available():
    return tgopusdec is not None


class OggError(Exception):
    pass


def read_packets(data):
    """Ogg pages -> (list of packets of the first stream, granule of its last page)."""
    packets = []
    cur = []
    pos = 0
    serial = None
    granule = -1
    n = len(data)
    while pos + 27 <= n:
        if data[pos:pos + 4] != "OggS":
            # resync on the next page (a damaged file)
            nxt = data.find("OggS", pos + 1)
            if nxt < 0:
                break
            pos = nxt
            continue
        nseg = ord(data[pos + 26])
        if pos + 27 + nseg > n:
            break
        sn = struct.unpack("<I", data[pos + 14:pos + 18])[0]
        lace = data[pos + 27:pos + 27 + nseg]
        body = pos + 27 + nseg
        size = 0
        i = 0
        while i < nseg:
            size = size + ord(lace[i])
            i = i + 1
        if serial is None:
            serial = sn
        if sn != serial:
            pos = body + size         # another stream: skip
            continue
        if data[pos + 6:pos + 14] != "\xff" * 8:      # -1: no packet ends on this page
            g = struct.unpack("<II", data[pos + 6:pos + 14])
            granule = long(g[0]) + long(g[1]) * long(65536) * long(65536)
        p = body
        i = 0
        while i < nseg:
            s = ord(lace[i])
            cur.append(data[p:p + s])
            p = p + s
            if s < 255:
                packets.append("".join(cur))
                cur = []
            i = i + 1
        pos = body + size
    return packets, granule


def parse(data):
    """-> (channels, pre_skip, audio packets, total samples at 48 kHz or -1)."""
    packets, granule = read_packets(data)
    if len(packets) < 2 or packets[0][:8] != "OpusHead":
        raise OggError("not an Ogg Opus file")
    head = packets[0]
    channels = ord(head[9])
    pre_skip = struct.unpack("<H", head[10:12])[0]
    if channels < 1:
        raise OggError("bad channel count")
    total = -1
    if granule >= 0:
        total = granule - pre_skip
    return channels, pre_skip, packets[2:], total


def wav_header(nbytes, rate, channels):
    return ("RIFF" + struct.pack("<I", 36 + nbytes) + "WAVEfmt " +
            struct.pack("<IHHIIHH", 16, 1, channels, rate, rate * channels * 2,
                        channels * 2, 16) +
            "data" + struct.pack("<I", nbytes))


def to_pcm(data, rate=16000):
    """Ogg Opus bytes -> (16-bit PCM, channels). Voice messages are mono."""
    if tgopusdec is None:
        raise OggError("no Opus decoder (tgopusdec module missing)")
    channels, pre_skip, packets, total = parse(data)
    out_ch = 1
    if channels >= 2:
        out_ch = 2
    buf = []
    for p in packets:
        if len(p) > 0xFFFF:
            continue
        buf.append(struct.pack(">H", len(p)) + p)
    pcm = tgopusdec.decode("".join(buf), rate, out_ch)
    # Opus works at 48 kHz: drop the encoder's pre-skip, then the padding past the end
    skip = int(pre_skip * float(rate) / 48000) * 2 * out_ch
    pcm = pcm[skip:]
    if total >= 0:
        keep = int(total * float(rate) / 48000) * 2 * out_ch
        if keep < len(pcm):
            pcm = pcm[:keep]
    return pcm, out_ch


def to_wav(src, dst, rate=16000):
    """Decode the Ogg Opus file src into the WAV file dst. -> length in seconds."""
    f = open(src, "rb")
    data = f.read()
    f.close()
    pcm, ch = to_pcm(data, rate)
    tmp = dst + ".tmp"
    f = open(tmp, "wb")
    f.write(wav_header(len(pcm), rate, ch))
    f.write(pcm)
    f.close()
    try:
        import os
        try:
            os.remove(dst)
        except:
            pass
        os.rename(tmp, dst)
    except:
        raise
    return len(pcm) / float(2 * ch * rate)
