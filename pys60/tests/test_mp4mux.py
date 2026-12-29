# The MP4 of a video note, checked with ffprobe / ffmpeg (skipped without them).
import os, sys, struct, tempfile, subprocess, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import mp4mux
T = tempfile.mkdtemp() + os.sep
def sh(*a): return subprocess.Popen(a, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).communicate()[0]
try:
    sh("ffmpeg", "-version")
except OSError:
    print "mp4mux skipped, no ffmpeg"; sys.exit(0)
sh("ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=s=384x384:r=15:d=4", "-c:v", "libx264", "-profile:v", "baseline",
   "-pix_fmt", "yuv420p", "-g", "30", "-x264-params", "slices=1:aud=1", "-bsf:v", "h264_mp4toannexb", "-f", "h264", T + "v.h264")
sh("ffmpeg", "-y", "-f", "lavfi", "-i", "sine=f=440:r=48000:d=5", "-ac", "1", "-c:a", "aac", "-f", "adts", T + "a.aac")
# pictures as the helper writes them: parameter sets alone, one unit a picture, first a lost start
f = open(T + "v", "wb"); ms = 10400; pics = 0; pre = ""
rec = lambda f, ms, d: f.write(struct.pack("<ii", ms, len(d)) + d)
us = mp4mux.nals(open(T + "v.h264", "rb").read())
rec(f, ms - 60, "\0\0\0\1\x41abc")                    # not a key picture: must go
for u in us:
    t = ord(u[0]) & 31
    if t in (7, 8): rec(f, ms, "\0\0\0\1" + u)
    elif t in (1, 5): rec(f, ms, "\0\0\0\1" + u); ms += pics % 3 and 67 or 66; pics += 1
f.write(struct.pack("<ii", ms, 5000) + "cut"); f.close()
d = open(T + "a.aac", "rb").read(); f = open(T + "a", "wb"); i = 0; ms = 10021
while i < len(d):
    n = (ord(d[i + 3]) & 3) * 2048 + ord(d[i + 4]) * 8 + (ord(d[i + 5]) >> 5)
    rec(f, int(ms), d[i + 7:i + n]); i += n; ms += 1024 / 48.0
f.close()
got = mp4mux.make(T + "v", T + "a", T + "o.mp4", 384, 384)
assert pics == 60 and 3950 < got < 4050, (pics, got)
j = json.loads(sh("ffprobe", "-v", "error", "-show_streams", "-show_format", "-count_frames", "-of", "json", T + "o.mp4"))
v, a = j["streams"]
assert (v["codec_name"], v["width"], v["height"], v["nb_read_frames"]) == ("h264", 384, 384, "60"), v
assert a["codec_name"] == "aac" and a["sample_rate"] == "48000" and a["channels"] == 1, a
assert abs(float(a["duration"]) - 4) < .05 and abs(float(j["format"]["duration"]) - 4) < .05, j
assert sh("ffmpeg", "-v", "error", "-i", T + "o.mp4", "-f", "null", "-") == ""
o = open(T + "o.mp4", "rb").read()
assert 0 < o.find("moov") < o.find("mdat")
mp4mux.make(T + "v", None, T + "o.mp4", 384, 384)      # no microphone: silent
assert len(json.loads(sh("ffprobe", "-v", "error", "-show_streams", "-of", "json", T + "o.mp4"))["streams"]) == 1
print "mp4mux OK"
