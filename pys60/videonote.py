# Records a round video message (Nokia 808; Python 2.2 compatible): tgvideo.exe films and
# codes a square, tgplay records the sound as AAC, mp4mux.py makes one file of both.

import os
import sys
import time
import callvideo
import mp4mux
import voice

SIDE = 384                 # what Telegram's own apps send
KBPS = 480
LIGHT = 128
LONGEST = 60               # seconds
RATE = 48000


class Cam(callvideo.CallVideo):
    """The camera part of a video call, without the call."""
    size = (SIDE, SIDE)        # of the front camera; the rear one stands (tgvideo.exe, U 1)
    kbps = KBPS
    pause = 0.02               # no call goes on: the picture may be shown more often
    rest = 0.5
    flash = 0                  # wanted: 0 none, 1 auto, 2 always, LIGHT the lamp for filming
    flashes = 0                # what the camera in use has of these
    shot = None                # called with (error, degrees to turn) once a photo is written

    def on_status(self, data):
        if data[:2] == "J ":
            f = self.shot
            self.shot = None
            self.log("photo: " + data[:40])
            if f is not None:
                part = data.split()
                f(int(part[1]), int(part[2]))
            return
        part = data.split()
        if len(part) > 14 and part[14].isdigit():
            self.flashes = int(part[14])
        callvideo.CallVideo.on_status(self, data)

    def set_flash(self, n):
        self.flash = n
        self.send("X %d" % n)

    def shape(self):
        """(width, height) of what is filmed."""
        if self.cam == callvideo.CAM_FRONT:
            return self.size
        return (self.size[1], self.size[0])

    def params(self):
        return "S %d %d 15 %d %d 0 70 %d" % (self.size[0], self.size[1], self.kbps, self.cam,
                                              callvideo.REAR_ROTATION_DEG)

    def off(self):
        """The camera off, its program stays: start() brings it back quickly."""
        if self.state == callvideo.S_RUNNING:
            self.send("T")
            self.want_send = 0
            self.state = callvideo.S_RXIDLE

    def judge(self, sts):
        pass                               # nothing is sent while filming: one quality

    def send(self, data):
        if data == "E 1":
            return 1                       # no call engine to give the pictures to
        if data == "U 1":
            data = "U 2"                   # filmed to a file: full pictures often
        if data[:2] == "S ":
            callvideo.CallVideo.send(self, "X %d" % self.flash)
        return callvideo.CallVideo.send(self, data)


class Recorder:
    def __init__(self, base, changed, log):
        self.base = base
        self.path = base + ".mp4"
        self.log = log
        self.t0 = 0
        self.secs = 0
        self.mic = 0
        self.cam = Cam(None, changed, log)
        self.cam.show_self = 1

    def open(self, cam=callvideo.CAM_FRONT):
        # a sent file can still be held by the phone when it is deleted: gone the next time
        folder = os.path.dirname(self.base)
        try:
            for n in os.listdir(folder):
                if n[:5] == "note_":
                    voice.remove(os.path.join(folder, n))
        except:
            pass
        return self.cam.start(cam)

    def live(self):
        return self.cam.state == callvideo.S_RUNNING

    def broken(self):
        return self.cam.state == callvideo.S_FAILED

    def start(self):
        import tgplay
        try:
            tgplay.rec_start(unicode(self.base + ".a", "utf-8"), " AAC", RATE, 0)
            self.mic = 1
        except:
            self.log("video message: no sound: " + str(sys.exc_info()[1]))
        self.cam.send("F " + self.base + ".v")
        self.t0 = time.time()

    def seconds(self):
        if self.t0:
            return time.time() - self.t0
        return self.secs

    def stop(self):
        """Ends the recording; make() afterwards."""
        self.secs = self.seconds()
        self.t0 = 0
        self.cam.send("F")
        if self.mic:
            import tgplay
            self.mic = 0
            r = tgplay.rec_stop()
            self.log("video message: %.1f s, sound %s" % (self.secs, str(r)))

    def make(self):
        """The camera off and the file made. Its length in ms, 0 when it is too short."""
        self.cam.stop()
        ms = 0
        try:
            snd = self.base + ".a"
            if not os.path.exists(snd):
                snd = None
            t = time.time()
            w, h = self.cam.shape()
            ms = mp4mux.make(self.base + ".v", snd, self.path, w, h, RATE)
            self.log("video message: %d ms, %d KB, made in %.1f s" % (
                ms, os.path.getsize(self.path) / 1024, time.time() - t))
        except:
            self.log("video message: " + str(sys.exc_info()[1]))
        self.tidy()
        if ms < 700:
            voice.remove(self.path)
            return 0
        return ms

    def tidy(self):
        voice.remove(self.base + ".v")
        voice.remove(self.base + ".a")
        voice.remove(self.base + ".j")

    def close(self, keep=0):
        if self.t0:
            self.stop()
        self.cam.stop()
        self.tidy()
        if not keep:
            voice.remove(self.path)
            voice.remove(self.base + ".jpg")
