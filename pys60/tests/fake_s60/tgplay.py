"""Fake tgplay (sound engine, volume keys, AAC recorder, small pictures) for PC tests."""
calls = []
cb = {}


def _log(name):
    def f(*a):
        calls.append((name,) + a)
    return f


for _n in ("play", "pause", "close", "seek", "volume", "rec_start", "paint", "thumb_stop"):
    globals()[_n] = _log(_n)


def open(path, func):
    assert isinstance(path, unicode)
    calls.append(("open", path))
    cb["open"] = func


def look():
    return (4000, 90000)


def keys(func):
    cb["keys"] = func


def rec_stop():
    calls.append(("rec_stop",))
    return (2, 0, 1, 1, 0, 0, 0, 0)


def thumb(path, side, turn, func, whole=0):
    assert isinstance(path, unicode)
    calls.append(("thumb", path, side, turn, whole))
    cb["thumb"] = func
