# Sound of the player and the voice messages (Python 2.2 / PyS60 1.4.5 compatible).
# tgplay (the engine of RetroYTM, Nokia 808 only) decodes FLAC, Ogg Vorbis, Opus and
# MP3 and brings the volume keys; the phone's own player does the other formats.

import fileinfo

OURS = ("flac", "ogg", "oga", "opus")
OWNER = [None]             # the Track tgplay plays: it knows one at a time


def engine():
    """tgplay, or None on phones without it."""
    try:
        import tgplay
        return tgplay
    except:
        return None


def ours(ext):
    return ext in OURS and engine() is not None


def clips():
    """tggl while it draws the screens: it can play a video inside a chat. None otherwise."""
    try:
        import glview
        return glview.STAGE.lib
    except:
        return None


class Clip:
    """A video in the chat, behind a hole the chip leaves for it. As a Track."""

    def __init__(self, app, path, ended):
        self.app = app
        self.ended = ended
        self.lib = clips()
        self.ready = 0
        self.on = 0
        self.out = 0               # its picture is there: the hole may open
        self.hidden = 0
        self.length = 0
        if type(path) is not type(u""):
            path = unicode(path, "utf-8")
        CLIP[0] = self
        self.lib.clip_open(path, self.event)

    def event(self, what, err, ms):
        """From tggl, which must not close the clip before this returns."""
        if CLIP[0] is not self:
            return
        if what == 0:
            self.ready = 1
            self.length = ms
            if self.on:
                self.go()
        elif what == 1:
            self.out = 1
            self.app.net.later(0, self.app.redraw)
        else:
            self.on = 0
            self.app.net.later(0, lambda self=self, err=err: self.over(err))

    def over(self, err):
        if CLIP[0] is self:
            self.ended(err)

    def play(self):
        self.on = 1
        if self.ready:
            self.go()

    def go(self):
        self.volume(self.app.volume_level())
        self.lib.clip_play()
        self.app.volume_keys()
        if self.hidden:
            self.hidden = 0
            self.app.net.later(0.6, self.shown)

    def hide(self):
        """The app went behind another: the phone throws the picture away, and has a new one
        only a moment after play(). The preview stands there until then."""
        if self.out:
            self.out = 0
            self.hidden = 1

    def shown(self):
        if CLIP[0] is self and self.on:
            self.out = 1
            self.app.redraw()
        elif CLIP[0] is self:
            self.hidden = 1            # paused again before that: the next play() shows it

    def pause(self):
        self.on = 0
        if self.ready and CLIP[0] is self:
            self.lib.clip_pause()

    def pos(self):
        if self.ready and CLIP[0] is self:
            return self.lib.clip_look()[0]
        return 0

    def total(self):
        return self.length

    def seek(self, ms):
        if self.ready and CLIP[0] is self:
            self.lib.clip_seek(int(max(0, min(ms, self.length - 300))))

    def volume(self, level):
        if self.ready and CLIP[0] is self:
            self.lib.clip_volume(level)

    def close(self):
        """Quiet at once; the phone's player takes most of a second to go, so that waits until
        the screen has changed."""
        if CLIP[0] is not self:
            return
        self.pause()
        self.out = 0
        CLIP[0] = None

        def gone(lib=self.lib):
            if CLIP[0] is None and clips() is lib:
                lib.clip_close()
        self.app.net.later(0.4, gone)


CLIP = [None]              # the Clip tggl plays: one at a time


class Track:
    """One sound, ready to play(). ended(error) once: at its end (0) or when it cannot go on."""

    def __init__(self, app, path, ended):
        self.app = app
        self.ended = ended
        self.phone = None          # audio.Sound
        self.lib = None            # tgplay
        self.on = 0                # playing, or going to as soon as it is open
        self.ready = 0
        self.at = 0                # ms, while not playing
        self.length = 0            # ms
        self.gen = 0               # one more for every start and stop: old callbacks do nothing
        if type(path) is not type(u""):
            path = unicode(path, "utf-8")
        ext = fileinfo.ext_of(path)
        if ours(ext):
            self.open_ours(path)
            return
        try:
            import audio
            self.phone = audio.Sound.open(path)
            self.ready = 1
        except:
            if ext != "mp3" or engine() is None:
                raise
            self.open_ours(path)

    def open_ours(self, path):
        self.lib = engine()
        OWNER[0] = self
        self.lib.open(path, self.event)

    def event(self, what, err, ms):
        """From tgplay, which must not be closed before this returns."""
        if OWNER[0] is not self:
            return
        if what == "open" and not err:
            self.ready = 1
            self.length = ms
            if self.on:
                self.go()
            return
        self.on = 0
        self.finish(err)

    def finish(self, err):
        gen = self.gen

        def later(self=self, err=err, gen=gen):
            if self.gen == gen:
                self.on = 0
                self.at = 0
                self.ended(err)
        self.app.net.later(0, later)

    def play(self):
        self.on = 1
        self.gen = self.gen + 1
        if self.ready:
            self.go()

    def go(self):
        if self.lib is not None:
            self.lib.seek(self.at)
            self.lib.play()
        else:
            import audio
            gen = self.gen

            def state(prev, cur, err, self=self, gen=gen, audio=audio):
                if self.gen == gen and prev == audio.EPlaying and cur == audio.EOpen:
                    self.finish(err)
            self.phone.play(1, 0, state)
            if self.at:
                self.phone.set_position(self.at * 1000)
        self.volume(self.app.volume_level())
        self.app.volume_keys()

    def pause(self):
        self.at = self.pos()
        self.on = 0
        self.gen = self.gen + 1
        if not self.ready:
            return
        if self.lib is not None:
            if OWNER[0] is self:
                self.lib.pause()
        else:
            self.phone.stop()

    def pos(self):
        """ms from the start."""
        if self.on and self.ready:
            try:
                if self.lib is not None:
                    return self.lib.look()[0]
                return int(self.phone.current_position() / 1000)
            except:
                pass
        return self.at

    def total(self):
        """ms, 0 when it is not known."""
        if self.lib is None and not self.length:
            try:
                self.length = int(self.phone.duration() / 1000)
            except:
                pass
        return self.length

    def seek(self, ms):
        ms = max(ms, 0)
        if self.total():
            ms = min(ms, self.total())
        self.at = ms
        if not self.on or not self.ready:
            return
        try:
            if self.lib is not None:
                self.lib.seek(ms)
            else:
                self.phone.set_position(ms * 1000)
        except:
            pass

    def volume(self, level):
        """0..100"""
        try:
            if self.lib is not None:
                if OWNER[0] is self:
                    self.lib.volume(level * 10)
            else:
                self.phone.set_volume(int(self.phone.max_volume() * level / 100))
        except:
            pass

    def close(self):
        self.gen = self.gen + 1
        self.on = 0
        if self.lib is not None:
            if OWNER[0] is self:
                OWNER[0] = None
                self.lib.close()
        elif self.phone is not None:
            for f in (self.phone.stop, self.phone.close):
                try:
                    f()
                except:
                    pass
