# Language support. tr(u"English text") returns the text in the chosen language,
# or the English text when there is no translation. Tables are lang_xx.py files
# (made by lang/make_lang.py from lang/strings.tsv); only the chosen one is loaded.
import sys

CODES = ["en", "ru", "uk", "de", "es", "fr", "pt", "tr"]
NAMES = {"en": u"English", "ru": u"\u0420\u0443\u0441\u0441\u043a\u0438\u0439",
         "uk": u"\u0423\u043a\u0440\u0430\u0457\u043d\u0441\u044c\u043a\u0430",
         "de": u"Deutsch", "es": u"Espa\u00f1ol", "fr": u"Fran\u00e7ais",
         "pt": u"Portugu\u00eas", "tr": u"T\u00fcrk\u00e7e"}

current = "en"
table = {}


def tr(s):
    return table.get(s, s)


def load(code):
    """Makes code the current language. Returns 1 if it loaded, else 0 (English)."""
    global current, table
    if code == "en" or code not in CODES:
        current = "en"
        table = {}
        return code == "en"
    try:
        mod = __import__("lang_" + code)
        table = mod.T
        current = code
        return 1
    except:
        current = "en"
        table = {}
        return 0


def table_of(code):
    try:
        return __import__("lang_" + code).T
    except:
        return {}


def _glyph_pixels(graphics, ch):
    img = graphics.Image.new((24, 24))
    img.clear(0xffffff)
    img.text((2, 20), ch, fill=0)
    pts = []
    for y in range(0, 24, 2):
        for x in range(0, 24, 2):
            pts.append((x, y))
    return img.getpixel(pts)


_have = {}


def font_has(ch):
    """1 if the phone's font draws ch as a real letter. A character with no glyph
    is drawn the same as U+E0FF (private use, never a letter): compare the pixels."""
    if ord(ch) < 0x250:
        return 1                    # Latin: always there on an S60 phone
    if _have.has_key(ch):
        return _have[ch]
    ok = 0
    try:
        import graphics
        if not _have.has_key("ref"):
            _have["ref"] = _glyph_pixels(graphics, u"\ue0ff")
        ok = _glyph_pixels(graphics, ch) != _have["ref"]
    except:
        ok = 0
    _have[ch] = ok
    return ok


def usable(code):
    """True when the phone can show every letter this language needs. English and
    languages in Latin letters (those fit the built-in font) always pass; the
    others are tested glyph by glyph, so the menu never offers a language that
    would show as boxes."""
    if code == "en":
        return 1
    chars = {}
    t = table_of(code)
    for k in t.keys():
        for ch in t[k]:
            if ord(ch) > 0x24f:
                chars[ch] = 1
    for ch in chars.keys():
        if not font_has(ch):
            return 0
    return 1


def offered():
    """Language codes to show in Settings > Language."""
    out = []
    for c in CODES:
        if usable(c):
            out.append(c)
    return out
