"""Fake graphics chip module for PC tests: checks arguments, keeps the lists."""
import graphics

LAYERS = 8
VARS = 24
size = (360, 614)
state = {}
names = {}          # live textures: number -> (kind, w, h)


def _reset():
    state.clear()
    state.update({"cb": None, "var": [0.0] * VARS, "move": {}, "rec": None, "layer": {},
                  "order": (), "shown": 0, "hold": 0, "frames": 0, "next": 0})
    names.clear()


_reset()


def _terms(t):
    assert type(t) is tuple and len(t) <= 4, t
    for a, v, k in t:
        assert a in (0, 1, 2, 3) and 0 <= v < VARS
        float(k)


def open(cb):
    assert state["cb"] is None
    state["cb"] = cb
    return size


def close():
    _reset()


def show(on):
    state["shown"] = on


def pause(on):
    pass


def tex(img, kind, x=0, y=0, w=0, h=0, mask=None, mx=0, my=0):
    assert isinstance(img, graphics.Image)
    w = w or img.size[0] - x
    h = h or img.size[1] - y
    assert 0 < w <= 2048 and 0 < h <= 2048, (w, h)
    assert x >= 0 and y >= 0 and x + w <= img.size[0] and y + h <= img.size[1], (img.size, x, y, w, h)
    assert (img.mode == "L") == (kind == 1), (img.mode, kind)
    if kind == 2:
        assert mask.mode == "L" and mx + w <= mask.size[0] and my + h <= mask.size[1]
    state["next"] += 1
    names[state["next"]] = (kind, w, h)
    assert len(names) < 1200, "too many textures"
    return state["next"]


def sticker(path):
    """A file made by tgstick.exe; the tests write "w h frames"."""
    assert type(path) is unicode
    w, h, n = map(int, file(path).read().split())
    state["next"] += 1
    names[state["next"]] = (0, w, h)
    return state["next"], w, h, n


def free(n):
    names.pop(n, None)


def begin():
    state["rec"] = []


def group(x1, y1, x2, y2, alpha, terms):
    _terms(terms)
    state["rec"].append(["group", (x1, y1, x2, y2), alpha, terms, []])
    assert len(state["rec"]) <= 48


def quad(n, x, y, w, h, u, v, uw, vh, colour, alpha, radius):
    assert n in (-1, -2, -3) or n in names, "quad with a freed texture"
    assert type(colour) is int
    state["rec"][-1][4].append((n, x, y, w, h, u, v, uw, vh, colour, alpha, radius))
    assert sum([len(g[4]) for g in state["rec"]]) <= 900


def end(layer):
    assert 0 <= layer < LAYERS
    state["layer"][layer] = state["rec"]
    state["rec"] = []


def order(l):
    assert type(l) is tuple and len(l) <= LAYERS
    state["order"] = l
    for n in l:
        for g in state["layer"].get(n, []):
            for q in g[4]:
                assert q[0] < 0 or q[0] in names, "layer %d shows a freed texture" % n


def move(layer, alpha, terms):
    _terms(terms)
    state["move"][layer] = terms


def lock():
    state["hold"] += 1


def unlock():
    state["hold"] -= 1
    assert state["hold"] >= 0


def set(v, x):
    state["var"][v] = float(x)


def get(v):
    return state["var"][v]


def shift(v, by):
    state["var"][v] += by


def anim(v, to, ms, kind=1):
    state["var"][v] = float(to)


def fling(v, speed, lo, hi):
    state["var"][v] = max(lo, min(hi, state["var"][v] + speed * 0.2))


def bounds(v, lo, hi):
    pass


def moving(v):
    return 0


def stats():
    return (0, 0, 0, 0, 0, len(names), 0, "", 0)


def memory():
    return (0, 0)


def clip_open(path, cb):
    assert type(path) is unicode
    state["clip"] = [cb, 0, 1000]


def clip_play():
    state["clip"][1] = 1


def clip_pause():
    state["clip"][1] = 0


def clip_volume(n):
    assert 0 <= n <= 100


def clip_look():
    return state["clip"][2], 16000


def clip_close():
    state["clip"] = None


def clip_seek(ms):
    assert type(ms) is int
    state["clip"][2] = ms


def fit(whole):
    assert state["hold"], "between lock and unlock"
    state["whole"] = whole
    if not whole:
        return size
    import appuifw
    if getattr(appuifw.app, "orientation", "portrait") == "landscape":
        return 640, 360
    return 360, 640
