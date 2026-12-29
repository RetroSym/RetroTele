# Makes retrotele_s3_icons.mif: the pictures of the chat list in RetroTele S^3 (the 808's
# Symbian Classic interface), one SVG-T drawing each, in the order of tgclassic.ICON_NAMES.
# SVG Tiny 1.1 only (no opacity). Coloured discs with a white sign, so they read on a dark and on a light phone theme.
#
# Usage: python2 make_s3_icons.py ENSYMBLE_SRC_DIR OUT.mif
import sys

sys.path.insert(0, sys.argv[1] + "/ensymble")
from utils import miffile

HEAD = '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" baseProfile="tiny" ' \
       'width="88" height="88" viewBox="0 0 88 88">'


def disc(colour, inner):
    return HEAD + '<circle cx="44" cy="44" r="42" fill="%s"/>%s</svg>' % (colour, inner)


PERSON = ('<circle cx="44" cy="33" r="13" fill="#ffffff"/>'
          '<path d="M20 70 C20 55 31 49 44 49 C57 49 68 55 68 70 Z" fill="#ffffff"/>')
GROUP = ('<circle cx="56" cy="31" r="10" fill="#c9edd5"/>'
         '<path d="M44 64 C44 53 50 46 58 46 C67 46 74 52 74 64 Z" fill="#c9edd5"/>'
         '<circle cx="37" cy="36" r="12" fill="#ffffff"/>'
         '<path d="M15 70 C15 57 25 51 37 51 C49 51 59 57 59 70 Z" fill="#ffffff"/>')
CHANNEL = ('<polygon points="22,37 42,37 64,23 64,65 42,51 22,51" fill="#ffffff"/>'
           '<polygon points="30,51 40,51 44,68 34,68" fill="#ffffff"/>')
BOT = ('<rect x="22" y="30" width="44" height="34" rx="10" ry="10" fill="#ffffff"/>'
       '<rect x="41" y="18" width="6" height="12" fill="#ffffff"/>'
       '<circle cx="44" cy="17" r="5" fill="#ffffff"/>'
       '<circle cx="35" cy="45" r="5" fill="#8e6fd8"/><circle cx="53" cy="45" r="5" fill="#8e6fd8"/>'
       '<rect x="34" y="55" width="20" height="3" fill="#8e6fd8"/>')
SAVED = '<path d="M30 21 L58 21 L58 69 L44 57 L30 69 Z" fill="#ffffff"/>'
ARCHIVED = ('<rect x="22" y="24" width="44" height="12" fill="#ffffff"/>'
            '<rect x="26" y="38" width="36" height="28" fill="#ffffff"/>'
            '<rect x="37" y="44" width="14" height="5" fill="#8a97a5"/>')

ICONS = [
    ("user", disc("#2aabee", PERSON)),
    ("group", disc("#3fb26b", GROUP)),
    ("channel", disc("#f0952e", CHANNEL)),
    ("bot", disc("#8e6fd8", BOT)),
    ("saved", disc("#3390ec", SAVED)),
    ("archived", disc("#8a97a5", ARCHIVED)),
    ("contact", disc("#e0637a", PERSON)),
    ("unread", disc("#3390ec", "")),
    ("blank", HEAD + '<rect x="0" y="0" width="1" height="1" fill="none"/></svg>'),
]


def main():
    mw = miffile.MIFWriter()
    for name, svg in ICONS:
        mw.addfile(svg)
    f = open(sys.argv[2], "wb")
    f.write(mw.tostring())
    f.close()
    print "%s: %d pictures" % (sys.argv[2], len(ICONS))


main()
