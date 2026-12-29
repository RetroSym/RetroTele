"""Fake tgcall (native live-audio module) for PC tests."""
_state = {"on": 0, "n": 0}


def start(rate=16000, delay=500, volume=60):
    _state["on"] = 1


def stop():
    _state["on"] = 0


def stats():
    if not _state["on"]:
        return None
    _state["n"] = _state["n"] + 1
    n = _state["n"]
    return (1, 32000 * n, 31000 * n, 50 * n, 0, 0, 0, 0, 120, 640, 16000, 9000, 5000, 4800, 1)


def opus_selftest():
    return (0, 4200)


def opus_bench(rate=16000, cx=0, br=16000, frames=200):
    return (0, 3000 + cx * 1000, 900, frames * (4 + cx))


# ---- voice messages (0.29.0)
jobs = []            # [encode, source, target, polls left, result]
recs = []
next_result = [0]


def voice_start(encode, src, dst):
    assert type(src) is str and type(dst) is str
    open(src, "rb").close()
    open(dst, "wb").write(open(src, "rb").read() or "x")
    jobs.append([encode, src, dst, 2, next_result[0]])
    return jobs[-1]


def voice_poll(job):
    job[3] = job[3] - 1
    return (job[3] > 0, job[4], 500, 1000)


def rec_start(path, rate=16000):
    assert isinstance(path, unicode)
    open(path, "wb").write("wav")
    recs.append({"path": path, "ms": 0, "state": 1, "err": 0})
    return recs[-1]


def rec_stats(r):
    if r["state"] == 1:
        r["ms"] = r["ms"] + 500
    return (r["state"], r["ms"], 9000, r["err"])


def rec_stop(r):
    if r["state"] == 1:
        r["state"] = 2
    return (r["state"], r["ms"], 0, r["err"])
