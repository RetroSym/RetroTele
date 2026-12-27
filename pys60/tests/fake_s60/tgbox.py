"""Fake tgbox (the editor over the chat's message bar) for PC tests."""
state = {"open": 0, "send": 0, "fail": 0, "place": None}


def open(text, paper=0xFFFFFF, ink=0x101418):
    if state["fail"]:
        raise RuntimeError(-5)
    state["open"] = state["open"] + 1
    return {"t": text}


def poll(box, left, bottom, width, line_h):
    state["place"] = (left, bottom, width, line_h)
    s = state["send"]
    state["send"] = 0
    return min(3, 1 + len(box["t"]) // 30), s


def get(box):
    return box["t"]


def add(box, text):
    box["t"] = box["t"] + text


def close(box):
    state["open"] = state["open"] - 1


def right_key(text):
    state["right"] = text
