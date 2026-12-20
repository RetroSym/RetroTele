"""Fake tgedit (native pencil-key edit menu for the message box) for PC tests."""
_state = {"enable": 0, "show": 0, "shown": 1}


def enable():
    _state["enable"] = _state["enable"] + 1
    return 1


def show():
    _state["show"] = _state["show"] + 1
    return _state["shown"]
