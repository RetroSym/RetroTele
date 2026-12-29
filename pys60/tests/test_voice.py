# Voice messages: the player in the chat, the recorder, sending (0.29.0).
import os, sys, tempfile, struct
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "fake_s60")); sys.path.insert(0, os.path.join(here, ".."))
import appuifw, audio, tgcall
import retrotele, tgui, voice, fileinfo, sound
ours = sound.engine
sound.engine = lambda: None              # first without tgplay, as on S60 3rd Edition

tgui.CanvasView.size = lambda self: (240, 292)
TMP = tempfile.mkdtemp() + os.sep
class Net:
    def __init__(self): self.q = []
    def later(self, s, f): self.q.append((s, f))
    def run(self, longest=0.3, n=50):
        """Runs what is due soon; the once-a-second ticks stay in the queue."""
        while n:
            due = [x for x in self.q if x[0] <= longest]
            if not due: return
            self.q.remove(due[0]); due[0][1](); n = n - 1
class Client:
    cs = None
    def __init__(self): self.down = []; self.sent = []
    def can_write(self, k): return 1
    def short_name(self, k): return "v"
    def download(self, info, path, ok, fail, progress): self.down.append((info, path, ok, fail))
    def send_file(self, *a): self.sent.append(a); return None
class App(retrotele.App):
    def __init__(self):
        self.net = Net(); self.client = Client(); self.view = None; self.screen = "chat"
        self.chat_key = "u1"; self.upload = None; self.queue = None; self.busy = u""; self.focused = 1
        self.media = type("M", (), {"folder": TMP})(); self.voice = voice.Player(self)
        self.toasts = []; self.downloads = {}; self.logs = []; self.call_timer = 0; self.call_gen = 0
    def log(self, m): self.logs.append(m)
    def redraw(self): pass
    def set_screen(self, m): pass
    def show_toast(self, a, b): self.toasts.append(b)
    def back_to_chat(self): self.screen = "chat"; self.view = "chat"
    def back_to_chats(self): self.stop_voice(); self.screen = "chats"
    def update_menu_for_upload(self): pass
    def done_wait(self): self.busy = u""
    def keep_awake(self): pass
    def call_menu(self): pass
    def load_failed(self, e): self.toasts.append(u"failed")
app = App(); p = app.voice; net = app.net
def msg(i, ext="ogg"):
    return {"id": i, "audio": {"id": "f%d" % i, "ext": ext, "voice": 1, "duration": 9, "size": 3}}
files = lambda: [f for f in sorted(os.listdir(TMP))]

# download, convert, play
app.play_voice(msg(1))
assert p.look("f1")[0] == "load" and len(app.client.down) == 1
info, path, ok, fail = app.client.down[0]
open(path, "wb").write("ogg"); ok(path); net.run()
assert p.look("f1") == ("play", 42, 185) and audio.played[-1].endswith(u"f1.wav"), p.look("f1")
assert p.look("f2") is None and files() == ["f1.ogg", "f1.wav"], files()
app.play_voice(msg(1)); assert p.state == "pause" and p.look("f1")[1] == 42
app.play_voice(msg(1)); assert p.state == "play"
# another one: the first stops and its WAV goes
open(TMP + "f2.ogg", "wb").write("ogg")
app.play_voice(msg(2)); net.run()
assert p.look("f1") is None and p.look("f2")[0] == "play" and files() == ["f1.ogg", "f2.ogg", "f2.wav"], files()
# the end of the message; the callback of an older play does nothing
cbs = []
class S2(audio.Sound):
    def play(self, t=1, i=0, cb=None): cbs.append(cb); self.st = audio.EPlaying
real = audio.Sound.open
audio.Sound.open = staticmethod(lambda n: [setattr(s, "st", 1) or s for s in [S2()]][0])
app.play_voice(msg(2)); p.stop(); app.play_voice(msg(2)); app.play_voice(msg(2)); app.play_voice(msg(2)); net.run()
assert len(cbs) == 2 and p.state == "play"
cbs[0](audio.EPlaying, audio.EOpen, 0); net.run(); assert p.state == "play"
cbs[1](audio.EPlaying, audio.EOpen, 0); net.run(); assert p.state == "" and p.sound is None
audio.Sound.open = staticmethod(real)
# pressing again while it loads cancels; a late download then stays quiet
app.play_voice(msg(3)); app.play_voice(msg(3)); assert p.state == ""
n = len(audio.played); i, path, ok, fail = app.client.down[-1]
open(path, "wb").write("o"); ok(path); net.run(); assert len(audio.played) == n and not app.downloads
app.play_voice(msg(3)); app.back_to_chats(); net.run()
assert p.state == "" and not [f for f in files() if f.endswith(".part")], files()
# a damaged one says so; an mp3 needs no converting; no converter: the phone's own app
tgcall.next_result[0] = -2
app.play_voice(msg(3)); net.run(); assert app.toasts[-1] == u"This voice message cannot be played."
tgcall.next_result[0] = 0
open(TMP + "f4.mp3", "wb").write("m"); app.play_voice(msg(4, "mp3")); net.run()
assert p.state == "play" and audio.played[-1].endswith(u"f4.mp3")
f = tgcall.voice_start; del tgcall.voice_start; opened = []
app.open_media = opened.append; app.play_voice(msg(1)); assert opened; tgcall.voice_start = f
app.play_voice(msg(7)); app.client.down[-1][3]("x"); assert p.state == "" and app.toasts[-1] == u"failed"

# record, listen, send
def rec():
    app.screen = "chat"; app.record_voice(); assert app.screen == "record", app.toasts
    net.run(0.5, 3); return app.view
open(TMP + "f1.wav", "wb").close()
app.play_voice(msg(1)); net.run(); v = rec()
assert p.state == "" and v.state == "rec" and v.ms >= 1000 and appuifw.app.menu[0][0] == u"Stop"
v.key("select"); assert v.state == "review" and not v.ready
v.key("0"); assert p.look("rec")[0] == "play"
v.key("0"); assert p.state == "pause"
v.key("select"); assert v.state == "send" and not app.client.sent       # waits for the converter
net.run(); assert len(app.client.sent) == 1 and app.screen == "chat"
key, path, cap, rep, prog, ok, fail, note = app.client.sent[0]
assert key == "u1" and note == "voice" and path == v.ogg and os.path.exists(v.ogg) and not os.path.exists(v.wav)
app.record_voice(); assert app.screen == "chat"                        # one upload at a time
# refused: ask, send again; then done, and the file goes
ans = []; appuifw.query = lambda *a: ans.pop(0)
ans[:] = [1]; fail("no"); assert len(app.client.sent) == 2 and os.path.exists(v.ogg)
app.client.sent[1][5](None); assert not os.path.exists(v.ogg) and app.upload is None and app.queue is None
# discard: asks first; while recording it does not
v = rec(); v.finish(); net.run()
ans[:] = [0]; app.discard_recording(); assert app.view is v
ans[:] = [1]; app.discard_recording(); assert app.screen == "chat" and not os.path.exists(v.ogg)
v = rec(); app.discard_recording(); assert app.screen == "chat" and tgcall.recs[-1]["state"] == 2
assert not [f for f in files() if f.startswith("rec_")], files()
# too short; the microphone refused; the phone took it away in the middle
app.record_voice(); v = app.view; v.ms = 0; tgcall.recs[-1]["ms"] = 200; v.finish()
assert app.screen == "chat" and app.toasts[-1].startswith(u"Too short")
f = tgcall.rec_start
def no(*a): raise RuntimeError("record -21")
tgcall.rec_start = no; app.record_voice(); tgcall.rec_start = f
assert app.screen == "chat" and app.toasts[-1].startswith(u"The microphone")
v = rec(); tgcall.recs[-1].update({"state": 3, "err": -3}); net.run(0.5, 4); assert v.state == "review"
app.close_recorder(); net.q = []
# a Telegram call comes in: the recording waits for its end
tgui.CallView = lambda a: type("V", (), {"show": lambda s: None})()
v = rec(); app.client.cs = {"state": "calling"}; app.call_changed()
assert app.screen == "call" and v.state == "review" and tgcall.recs[-1]["state"] == 2
net.run(); app.client.cs = None; app.close_call()
assert app.view is v and app.screen == "record" and v.ready
v.key("select"); assert app.client.sent[-1][1] == v.ogg

assert not [m for m in app.logs if m.startswith("paint")], app.logs

# the length sent with it
q = TMP + "d.ogg"
open(q, "wb").write("OggS" + "\0" * 24 + "OpusHead" + "\1\1" + struct.pack("<H", 312) + "\0" * 40 +
                    "OggS\0\4" + struct.pack("<q", 48000 * 7 + 312) + "\0" * 30)
assert fileinfo.ogg_duration(q) == 7.0 and fileinfo.media_info("d.ogg", q)["duration"] == 7
open(q, "wb").write("OggS" + "\0" * 24 + "\1vorbis" + "\0" * 4 + "\2" + struct.pack("<I", 44100) + "\0" * 40 +
                    "OggS\0\4" + struct.pack("<q", 44100 * 9) + "\0" * 30)
assert fileinfo.media_info("d.ogg", q)["duration"] == 9
open(q, "wb").write("RIFF\0\0\0\0WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16) +
                    "data\0\0\0\0" + "\0" * 48000)
assert fileinfo.media_info("d.wav", q)["duration"] == 3
open(q, "wb").write("\0" * 30 + "a1dcab8c47a9cf118ee400c00c205365".decode("hex") + "\0" * 48 +
                    struct.pack("<QQQ", 5 * 10 ** 7, 0, 1000))
assert fileinfo.media_info("d.wma", q)["duration"] == 4
open(q, "wb").write("junk"); assert fileinfo.media_info("d.ogg", q)["duration"] == 0

# with tgplay (Nokia 808) the Ogg file plays as it is, no WAV
import tgplay
sound.engine = ours
p.stop(); app.screen = "chat"; app.play_voice(msg(1)); net.run()
assert tgplay.calls[-1] == ("open", unicode(TMP + "f1.ogg")) and p.look("f1") == ("play", 0, 0), tgplay.calls[-3:]
tgplay.cb["open"]("open", 0, 9000); assert p.look("f1")[0] == "play" and ("play",) in tgplay.calls
app.play_voice(msg(1)); assert p.state == "pause" and tgplay.calls[-1] == ("pause",)
app.play_voice(msg(1)); assert tgplay.calls[-3:-1] == [("seek", 4000), ("play",)]
tgplay.cb["open"]("end", 0, 0); net.run(); assert p.state == "" and tgplay.calls[-1] == ("close",)
print "voice OK"
