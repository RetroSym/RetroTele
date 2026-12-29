# Voice messages (Python 2.2 / PyS60 1.4.5 compatible).
# Telegram's are Ogg Opus, which the phone cannot play: tgcall.pyd turns them
# into WAV (and a recording into Ogg Opus) on a thread of its own.

import os
import sys
import time
import fileinfo
import sound
from lang import tr


def native():
    """tgcall.pyd with the voice functions, or None (missing or older)."""
    try:
        import tgcall
        tgcall.voice_start
        return tgcall
    except:
        return None


def remove(path):
    try:
        os.remove(path)
    except:
        pass


def convert(app, encode, src, dst, wanted, done):
    """src -> dst in the background. done(result, ms) follows, 0 is good.
    Stops by itself once wanted() is false."""
    lib = native()
    part = dst + ".part"
    job = [lib.voice_start(encode, src, part)]

    def look():
        if not wanted():
            job[0] = None            # stops the thread and closes its files
            remove(part)
            return
        running, result, permille, ms = lib.voice_poll(job[0])
        if running:
            app.net.later(0.2, look)
            return
        job[0] = None
        if result == 0:
            try:
                remove(dst)
                os.rename(part, dst)
            except:
                result = -4
        if result != 0:
            remove(part)
            app.log("voice convert %d: %d" % (encode, result))
        done(result, ms)
    app.net.later(0.1, look)


class Player:
    """Plays one voice message, song or video while its chat stays on the screen."""

    def __init__(self, app):
        self.app = app
        self.id = None        # the message being played (its audio id)
        self.state = ""       # "", "load" (download, convert), "play", "pause"
        self.sound = None
        self.temp = None      # the WAV made for playing, removed before the next one
        self.gen = 0          # one more for every start and stop: old callbacks do nothing

    def toggle(self, info, path):
        """Select on a voice message: play, pause, go on. path: its cached download."""
        if self.id == info["id"] and self.state:
            if self.state == "load":
                self.stop()
            elif self.state == "play":
                self.pause()
            else:
                self.play()
            return
        self.stop()
        self.id = info["id"]
        self.state = "load"
        self.done = 0         # bytes of the download, and all of them
        self.size = info.get("size", 0)
        self.asked = 0
        if os.path.exists(path):
            self.prepare(path)
        else:
            self.app.fetch_voice(info, path)
        self.app.redraw()

    def fetched(self, info, path):
        """The download is there; it may have been started for an earlier press."""
        if self.id == info["id"] and self.state == "load" and self.sound is None:
            self.prepare(path)

    def got(self, id, done):
        """More of the download is there."""
        if self.id == id and self.state == "load":
            self.done = done
            if time.time() - self.asked > 0.4:
                self.asked = time.time()
                self.show()

    def part(self):
        """0..100, how much of the download is there."""
        return int(min(self.done * 100.0 / max(self.size, 1), 100))

    def seek(self, id, permille):
        if self.id == id and self.sound is not None:
            self.sound.seek(int(self.sound.total() * float(permille) / 1000))
            self.show()

    def prepare(self, path):
        ext = fileinfo.ext_of(path)
        if fileinfo.is_video(path):
            self.open(self.id, path, sound.Clip)
            return
        if ext not in ("ogg", "oga", "opus") or sound.ours(ext):
            self.open(self.id, path)         # as it is
            return
        wav = path[:path.rfind(".")] + ".wav"
        if self.temp == wav and os.path.exists(wav):
            self.open(self.id, wav)          # the same one again
            return
        self.forget()
        gen = self.gen

        def done(result, ms, self=self, wav=wav):
            if result:
                self.fail(tr(u"This voice message cannot be played."))
                return
            self.temp = wav
            self.open(self.id, wav)
        try:
            convert(self.app, 0, path, wav, lambda self=self, gen=gen: self.gen == gen, done)
        except:
            self.app.log("voice: " + str(sys.exc_info()[1]))
            self.fail(tr(u"This voice message cannot be played."))

    def open(self, id, path, kind=sound.Track):
        """Play a file sound.Track knows, or a round video."""
        self.close_sound()
        self.id = id
        try:
            self.sound = kind(self.app, path, self.ended)
        except:
            self.app.log("voice: " + str(sys.exc_info()[1]))
            self.fail(tr(u"This voice message cannot be played."))
            return
        self.play()

    def ended(self, err):
        if err:
            self.app.log("voice: error %d" % err)
            self.fail(tr(u"This voice message cannot be played."))
        else:
            id = self.id
            self.stop()
            self.app.sound_over(id)

    def play(self):
        self.gen = self.gen + 1
        try:
            self.sound.play()
        except:
            self.app.log("voice: " + str(sys.exc_info()[1]))
            self.fail(tr(u"This voice message cannot be played."))
            return
        self.state = "play"
        self.tick(self.gen)

    def tick(self, gen):
        if self.gen != gen or self.state != "play":
            return
        self.show()
        self.app.net.later(1, lambda self=self, gen=gen: self.tick(gen))

    def show(self):
        if self.app.screen in ("chat", "record", "film", "videonote"):
            self.app.redraw()

    def pause(self):
        self.gen = self.gen + 1
        self.state = "pause"
        self.sound.pause()
        self.show()

    def close_sound(self):
        s = self.sound
        self.sound = None
        if s is not None:
            s.close()

    def stop(self):
        self.gen = self.gen + 1
        was = self.state
        self.state = ""
        self.id = None
        self.close_sound()
        if was:
            self.app.drop_keys()
            self.show()

    def forget(self):
        """Removes the WAV made for the last message (2 MB a minute)."""
        if self.temp is not None:
            remove(self.temp)
            self.temp = None

    def fail(self, text):
        title = tr(u"Voice message")
        if isinstance(self.sound, sound.Clip):
            title = tr(u"Video")
            text = tr(u"This video cannot be played.")
        self.stop()
        self.app.show_toast(title, text)

    def clip(self, id):
        """The video of that message while it plays or waits, else None."""
        s = self.sound
        if self.id == id and isinstance(s, sound.Clip):
            return s
        return None

    def look(self, id):
        """(state, seconds played, seconds in all or 0) of a message, None if not this one."""
        if not self.state or self.id != id:
            return None
        if self.sound is None:
            return self.state, 0, 0
        return self.state, int(self.sound.pos() / 1000), int(self.sound.total() / 1000)
