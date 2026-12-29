# The photos and videos of the phone, newest first, and small pictures of them
# (Nokia 808; Python 2.2 compatible).

import os
import sys
import time
import fileinfo
import filepick
import voice

FOLDERS = ["Images", "Videos", "DCIM", "Pictures", "Movies", "Download", "Downloads",
           "Data\\Images", "Data\\Videos"]
SLICE = 0.05               # seconds of looking through folders at a time
KEEP = 150                 # small pictures in memory, 28 KB each


def taken(name, date):
    """When a picture was made. The 808 can put a new date on a photo that is only read, so
    the names of its camera ("2026-12-28-1089.jpg": day and running number) come first."""
    p = fileinfo.base_name(name).split(".")[0].split("-")
    try:
        if len(p) == 4 and len(p[0]) == 4:
            y, m, d, n = [int(x) for x in p]
            # noon of that day by hand: time.mktime crashes the app on the 808
            if m < 3:
                y = y - 1
                m = m + 12
            days = 365 * y + y / 4 - y / 100 + y / 400 + (153 * m - 457) / 5 + d - 719469
            return days * 86400.0 + 43200 + n / 1000.0
    except:
        pass
    return date


class Finder:
    """rows: [(date, path, video)]. changed() after every folder that had something."""

    def __init__(self, app, changed):
        self.app = app
        self.changed = changed
        self.rows = []
        self.todo = []
        self.files = None          # (folder, names not looked at yet)
        self.on = 1
        for d in filepick.drives():
            d = d.upper()
            if d not in (u"D:", u"Z:"):
                for f in FOLDERS:
                    self.todo.append((d + filepick.SEP + f, 0))
        self.todo.reverse()        # taken from the end
        self.step()

    def step(self):
        if not self.on:
            return
        t = time.time()
        while time.time() - t < SLICE:
            if self.files is None:
                if not self.todo:
                    self.on = 0
                    self.changed()
                    return
                path, depth = self.todo.pop()
                try:
                    self.files = [path, os.listdir(path), depth, len(self.rows)]
                except:
                    continue
            path, names, depth, had = self.files
            if not names:
                self.files = None
                if len(self.rows) > had:
                    self.rows.sort()
                    self.rows.reverse()
                    self.changed()
                continue
            n = names.pop()
            vid = fileinfo.is_video(n)
            try:
                full = filepick.join(path, n)
                if vid or fileinfo.is_image(n):
                    self.rows.append((taken(n, os.path.getmtime(full)), full, vid))
                elif n.find(".") < 0 and depth < 5:
                    self.todo.append((full, depth + 1))       # a file without a dot fails later
            except:
                pass
        self.app.net.later(0.02, self.step)

    def stop(self):
        self.on = 0


class Thumbs:
    """Squares of side pixels, made one after the other."""

    def __init__(self, app, side, changed):
        self.app = app
        self.side = side
        self.changed = changed
        self.have = {}             # path -> (Image or None, seconds of a video)
        self.order = []
        self.want = []
        self.busy = None
        self.on = 1
        self.temp = app.media.folder + "thumb.jpg"

    def ask(self, rows):
        """What the screen shows now: those come first, others are forgotten."""
        self.want = [r for r in rows if not self.have.has_key(r[1])]
        if self.busy is None and self.want:
            self.next()

    def next(self):
        self.busy = None
        if not self.on or not self.want:
            return
        date, path, vid = self.want.pop(0)
        self.busy = path
        if vid:
            self.put(None, fileinfo.media_info(path, path)["duration"])
            return
        src = path
        turn = fileinfo.exif_turn(path)
        small = fileinfo.exif_thumb(path)      # the camera's own preview: ten times faster
        if small:
            try:
                f = open(self.temp, "wb")
                f.write(small)
                f.close()
                src = unicode(self.temp, "utf-8")
            except:
                small = None
        self.make(src, turn, path, small is not None)

    def make(self, src, turn, path, again):
        import tgplay

        def done(err, w, h, self=self, path=path, turn=turn, again=again):
            if not self.on or self.busy != path:
                return
            if err and again:
                self.app.net.later(0, lambda self=self, path=path, turn=turn:
                                   self.make(path, turn, path, 0))
                return
            im = None
            if not err:
                try:
                    import graphics
                    im = graphics.Image.new((w, h), "RGB16")
                    tgplay.paint(im)
                except:
                    im = None
            self.put(im, 0)
        try:
            tgplay.thumb(src, self.side, turn, done)
        except:
            if again:
                self.make(path, turn, path, 0)
            else:
                self.put(None, 0)          # broken, or a kind the phone does not know

    def put(self, im, secs):
        self.have[self.busy] = (im, secs)
        self.order.append(self.busy)
        if len(self.order) > KEEP:
            del self.have[self.order.pop(0)]
        self.busy = None
        self.changed()
        self.app.net.later(0, self.next)

    def stop(self):
        self.on = 0
        try:
            import tgplay
            tgplay.thumb_stop()
        except:
            pass
        voice.remove(self.temp)


def shrink(path, out, longest, done, whole=1, turn=None):
    """A JPEG of path, upright and with no side longer than that (whole=0: the square in the middle). done(1), or done(0) when it
    cannot be made (then the photo goes as it is)."""
    import tgplay
    import graphics
    if turn is None:
        turn = fileinfo.exif_turn(path)

    def ready(err, w, h, out=out, done=done, tgplay=tgplay, graphics=graphics):
        if err:
            done(0)
            return
        try:
            im = graphics.Image.new((w, h), "RGB")
            tgplay.paint(im)

            def saved(err, im=im, done=done):          # keeps im until then
                done(not err)
            im.save(out, saved, "JPEG", 87)
        except:
            done(0)
    try:
        tgplay.thumb(path, longest, turn, ready, whole)
    except:
        done(0)
