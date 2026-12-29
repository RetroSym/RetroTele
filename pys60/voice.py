# Voice messages (Python 2.2 / PyS60 1.4.5 compatible).
# Telegram's are Ogg Opus, which the phone cannot play: tgcall.pyd turns them
# into WAV (and a recording into Ogg Opus) on a thread of its own.

import os
import sys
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
    """Plays one voice message while its chat stays on the screen."""

    def __init__(self, app):
        self.app = app
        self.id = None        # the message being played (its audio id)
        self.state = ""       # "", "load" (download, convert), "play", "pause"
        self.sound = None
        self.pos = 0          # microseconds, while paused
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
        if os.path.exists(path):
            self.prepare(path)
        else:
            self.app.fetch_voice(info, path)
        self.app.redraw()

    def fetched(self, info, path):
        """The download is there; it may have been started for an earlier press."""
        if self.id == info["id"] and self.state == "load" and self.sound is None:
            self.prepare(path)

    def prepare(self, path):
        if path[-4:].lower() not in (".ogg", ".oga") and path[-5:].lower() != ".opus":
            self.open(self.id, path)         # an mp3 or amr sent as a voice message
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

    def open(self, id, path):
        """Play a file the phone knows."""
        self.close_sound()
        self.id = id
        self.pos = 0
        try:
            import audio
            if type(path) is not type(u""):
                path = unicode(path, "utf-8")
            self.sound = audio.Sound.open(path)
        except:
            self.app.log("voice: " + str(sys.exc_info()[1]))
            self.fail(tr(u"This voice message cannot be played."))
            return
        self.play()

    def play(self):
        self.gen = self.gen + 1
        gen = self.gen

        def on_state(prev, cur, err, self=self, gen=gen):
            import audio
            if prev == audio.EPlaying and cur == audio.EOpen and self.gen == gen:
                # its end; the sound cannot be closed inside its own callback
                self.app.net.later(0, lambda self=self, gen=gen:
                                   self.gen == gen and self.stop())
        try:
            self.sound.play(1, 0, on_state)
            self.state = "play"
            if self.pos:
                self.sound.set_position(self.pos)
        except:
            self.app.log("voice: " + str(sys.exc_info()[1]))
            self.fail(tr(u"This voice message cannot be played."))
            return
        self.tick(gen)

    def tick(self, gen):
        if self.gen != gen or self.state != "play":
            return
        self.show()
        self.app.net.later(1, lambda self=self, gen=gen: self.tick(gen))

    def show(self):
        if self.app.screen in ("chat", "record"):
            self.app.redraw()

    def pause(self):
        try:
            self.pos = self.sound.current_position()
        except:
            self.pos = 0
        self.gen = self.gen + 1          # the callback of this stop is not the end
        self.state = "pause"
        try:
            self.sound.stop()
        except:
            pass
        self.show()

    def close_sound(self):
        s = self.sound
        self.sound = None
        if s is not None:
            try:
                s.stop()
            except:
                pass
            try:
                s.close()
            except:
                pass

    def stop(self):
        self.gen = self.gen + 1
        was = self.state
        self.state = ""
        self.id = None
        self.pos = 0
        self.close_sound()
        if was:
            self.show()

    def forget(self):
        """Removes the WAV made for the last message (2 MB a minute)."""
        if self.temp is not None:
            remove(self.temp)
            self.temp = None

    def fail(self, text):
        self.stop()
        self.app.show_toast(tr(u"Voice message"), text)

    def look(self, id):
        """(state, seconds played, seconds in all or 0) of a message, None if not this one."""
        if not self.state or self.id != id:
            return None
        cur = self.pos
        total = 0
        if self.sound is not None:
            try:
                if self.state == "play":
                    cur = self.sound.current_position()
                total = int(self.sound.duration() / 1000000)
            except:
                pass
        return self.state, int(cur / 1000000), total
