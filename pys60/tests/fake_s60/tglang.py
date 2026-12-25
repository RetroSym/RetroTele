"""Fake tglang (the phone's writing language) for PC tests."""
state = {"code": 1}


def languages():
    return [(1, u"English"), (16, u"Russian")]


def get():
    return state["code"]


def set(code):
    state["code"] = code
