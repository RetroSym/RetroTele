#!/usr/bin/env python3
"""Makes the pictures of the touch interface (pys60/tgdroid.py):

  touch.png   one grey picture: how solid each pixel is (icons, circles, bubble tails).
              The app cuts it up and paints any colour through it, so edges are smooth
              on every background.
  touch.txt   name x y w h, one per line
  emoji20.png, emoji20m.png, emoji44.png, emoji44m.png
              emoji colours and how solid they are, cells in the order of emoji.txt

Icons: Material icons by Google (Apache License 2.0), svg/ holds the ones used.
Emoji: Twemoji (CC-BY 4.0), through ../emoji/make_emoji.py's cache.
Needs Pillow and rsvg-convert.
"""
import io
import os
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "pys60", "assets")
sys.path.insert(0, os.path.join(HERE, "..", "emoji"))
import make_emoji  # noqa: E402

SS = 8      # shapes are drawn this much bigger, then shrunk

# name: (svg, size)
ICONS = {
    "menu": ("menu", 26), "search": ("search", 26), "back": ("arrow_back", 26),
    "more": ("more_vert", 26), "edit": ("edit", 26), "clip": ("attach_file", 27),
    "mic": ("mic", 27), "send": ("send", 27), "down": ("expand_more", 30),
    "play": ("play_arrow", 30), "pause": ("pause", 30), "stop": ("stop", 30),
    "file": ("insert_drive_file", 26), "close": ("close", 26), "smile": ("emoji_emotions", 27),
    "reply": ("reply", 24), "fwd": ("forward", 24), "copy": ("content_copy", 24),
    "del": ("delete", 24), "save": ("file_download", 24), "link": ("link", 24),
    "gear": ("settings", 24), "person": ("person", 24), "group": ("group", 24),
    "bookmark": ("bookmark", 24), "bookmark30": ("bookmark", 30), "archive": ("archive", 24),
    "archive30": ("archive", 28), "info": ("info", 24), "exit": ("exit_to_app", 24),
    "wifi": ("wifi", 24), "call": ("call", 24), "video": ("videocam", 24),
    "readall": ("done_all", 24), "photo": ("image", 24), "camera": ("photo_camera", 24),
    "music": ("music_note", 24), "pin": ("push_pin", 20), "clock": ("schedule", 15),
    "mute": ("volume_off", 16), "pen": ("edit", 24), "eye": ("visibility", 24),
    "lang": ("translate", 24), "size": ("format_size", 24), "refresh": ("refresh", 24),
    "palette": ("palette", 24), "bell": ("notifications", 24), "lock": ("lock", 24),
    "apps": ("apps", 24), "text": ("chat", 24), "plus": ("add", 26),
    "group17": ("people", 17), "getdown": ("file_download", 28), "sticker": ("emoji_emotions", 24),
    "tag": ("local_offer", 24),
    "speaker30": ("volume_up", 30), "mic30": ("mic", 30), "micoff30": ("mic_off", 30),
    "video30": ("videocam", 30), "videooff30": ("videocam_off", 30), "call30": ("call", 32),
    "end30": ("call_end", 32), "flip30": ("flip_camera_ios", 30),
    "back10": ("replay_10", 30),
    "on10": ("forward_10", 30), "loud": ("volume_up", 22), "gallery": ("photo_library", 24),
    "turn": ("fullscreen", 30), "play40": ("play_arrow", 40), "pause40": ("pause", 40), "check": ("check", 18), "play20": ("play_arrow", 20), "video20": ("videocam", 20),
    "up": ("expand_less", 30), "sun": ("wb_sunny", 24), "moon": ("nights_stay", 24), "groupadd": ("group_add", 24),
    "personadd": ("person_add", 24), "horn24": ("campaign", 24), "devices": ("devices", 24),
    "phone": ("smartphone", 24), "pc": ("computer", 24), "folder": ("folder", 24),
    "disk": ("storage", 24), "key": ("vpn_key", 24), "block": ("block", 24),
    "at": ("alternate_email", 24), "cake": ("cake", 24), "timer": ("timer", 24),
    "share": ("share", 24), "newfolder": ("create_new_folder", 24),
    "addphoto": ("add_a_photo", 26), "broom": ("delete_sweep", 24),
    "unread": ("mark_chat_unread", 24), "read": ("mark_chat_read", 24),
    "unarch": ("unarchive", 24), "logout": ("logout", 24), "minus": ("remove_circle_outline", 24),
    "ron": ("radio_button_checked", 24), "roff": ("radio_button_unchecked", 24),
    "star": ("star", 24), "history": ("history", 24), "trend": ("trending_up", 24),
    "flash": ("flash_on", 26), "flashoff": ("flash_off", 26), "flashauto": ("flash_auto", 26), "done": ("check", 28), "camera30": ("photo_camera", 30),
}


def svg(name, size):
    p = os.path.join(HERE, "svg", name + ".svg")
    data = subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), p],
                          check=True, capture_output=True).stdout
    return Image.open(io.BytesIO(data)).convert("RGBA").getchannel("A")


def shape(w, h, draw):
    im = Image.new("L", (w * SS, h * SS), 0)
    draw(ImageDraw.Draw(im))
    return im.resize((w, h), Image.LANCZOS)


def circle(d):
    return shape(d, d, lambda g: g.ellipse((0, 0, d * SS - 1, d * SS - 1), fill=255))


def curve(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append(tuple((u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d) * SS
                         for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def tail():
    """Right-hand bubble tail, 8 x 18: grows out of the bubble's right side."""
    pts = [(0, 0)] + curve((0, 2), (0.4, 9), (3, 14), (8, 17.2)) + curve(
        (8, 17.2), (5, 18.3), (2, 18), (0, 17)) + [(0, 17 * SS)]
    return shape(8, 18, lambda g: g.polygon(pts, fill=255))


def ticks(double):
    def draw(g):
        s = SS
        g.line((1.5 * s, 6 * s, 5 * s, 9.6 * s, 12 * s, 1.8 * s), fill=255, width=int(1.55 * s),
               joint="curve")
        if double:
            g.line((8.6 * s, 8.4 * s, 9.8 * s, 9.6 * s, 16.8 * s, 1.8 * s), fill=255,
                   width=int(1.55 * s), joint="curve")
    return shape(18, 12, draw)


def megaphone():
    s = SS

    def draw(g):
        g.polygon([(1 * s, 6 * s), (5 * s, 6 * s), (12 * s, 1.5 * s), (12 * s, 14.5 * s),
                   (5 * s, 10 * s), (1 * s, 10 * s)], fill=255)
        g.rectangle((3 * s, 10 * s, 5.6 * s, 14 * s), fill=255)
        g.arc((9.5 * s, 4 * s, 16 * s, 12 * s), -60, 60, fill=255, width=int(1.5 * s))
    return shape(17, 16, draw)


def shadow(d, blur):
    """Soft round shadow under the floating button."""
    n = d + 4 * blur
    im = Image.new("L", (n, n), 0)
    ImageDraw.Draw(im).ellipse((2 * blur, 2 * blur, n - 2 * blur, n - 2 * blur), fill=110)
    return im.filter(ImageFilter.GaussianBlur(blur))


def fade(w, h):
    """A vertical fade (shadow under a bar)."""
    im = Image.new("L", (w, h))
    for y in range(h):
        im.paste(int(70 * (1 - y / h) ** 2), (0, y, w, y + 1))
    return im


def pack(parts):
    W = 480
    x = y = row = 0
    place = []
    for name, im in sorted(parts, key=lambda p: -p[1].size[1]):
        w, h = im.size
        if x + w > W:
            x, y, row = 0, y + row, 0
        place.append((name, x, y, im))
        x += w
        row = max(row, h)
    sheet = Image.new("L", (W, y + row), 0)
    for name, px, py, im in place:
        sheet.paste(im, (px, py))
    return sheet, ["%s %d %d %d %d" % (n, px, py, im.size[0], im.size[1])
                   for n, px, py, im in place]


def emoji():
    cps = [int(v, 16) for v in open(os.path.join(OUT, "emoji.txt")).read().split()]
    cols = make_emoji.COLS
    for s in (20, 44):
        rows = (len(cps) + cols - 1) // cols
        rgb = Image.new("RGB", (cols * s, rows * s), (128, 128, 128))
        alpha = Image.new("L", rgb.size, 0)
        for i, cp in enumerate(cps):
            im = make_emoji.fetch(cp)
            # colours spread under the see-through pixels, so no dark rim appears
            solid = Image.new("RGBA", im.size)
            for r in (6, 3, 1):
                solid.alpha_composite(im.filter(ImageFilter.GaussianBlur(r)))
            solid.alpha_composite(im)
            pm = im.convert("RGBa").resize((s, s), Image.LANCZOS)
            pm = pm.convert("RGBA")
            a = pm.getchannel("A")
            c = pm.convert("RGB")
            back = solid.convert("RGBa").resize((s, s), Image.LANCZOS).convert("RGBA").convert("RGB")
            c = Image.composite(c, back, a.point(lambda v: 255 if v > 24 else 0))
            at = ((i % cols) * s, (i // cols) * s)
            rgb.paste(c, at)
            alpha.paste(a, at)
        rgb.quantize(256, dither=Image.NONE).save(os.path.join(OUT, "emoji%d.png" % s), optimize=True)
        alpha.save(os.path.join(OUT, "emoji%dm.png" % s), optimize=True)


def main():
    parts = [("c%d" % d, circle(d)) for d in
             list(range(4, 50, 2)) + [54, 56, 60, 72, 96, 120, 144, 168]]
    parts += [(n, svg(f, s)) for n, (f, s) in ICONS.items()]
    t = tail()
    parts += [("tailr", t), ("taill", t.transpose(Image.FLIP_LEFT_RIGHT)),
              ("tick1", ticks(0)), ("tick2", ticks(1)), ("horn", megaphone()),
              ("ring", shape(24, 24, lambda g: g.ellipse(
                  (SS, SS, 23 * SS - 1, 23 * SS - 1), outline=255, width=2 * SS))),
              ("fab", shadow(56, 4)), ("fade", fade(120, 5))]
    sheet, index = pack(parts)
    sheet.save(os.path.join(OUT, "touch.png"), optimize=True)
    with open(os.path.join(OUT, "touch.txt"), "w") as f:
        f.write("\n".join(index) + "\n")
    print("touch.png", sheet.size, len(index), "parts")
    emoji()


if __name__ == "__main__":
    main()
