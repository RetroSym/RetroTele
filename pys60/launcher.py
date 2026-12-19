# RetroTele starter (installed as default.py by build_sis.sh).
# Kept tiny on purpose: it imports the real app (rt_app.py, shipped next to
# it) so that any error while loading -- out of memory, a missing module, a
# syntax error -- is shown on screen and logged instead of the app silently
# not opening. Python 2.2 compatible.
import sys
import os
import appuifw
import e32

UID = "e7a3d5c2"


def _log(msg):
    for d in ["E:\\", "C:\\Data\\", "C:\\"]:
        try:
            f = open(d + "retrotele_log.txt", "a")
            f.write(msg + "\n")
            f.close()
            return
        except:
            pass


_log("")
_log("== starter running, python " + sys.version.split(" ")[0])

def _unpack808():
    """Python for S60 2.0 (Nokia 808, build_sis_808.sh): the modules come as *.pym files
    next to this one (the packager would otherwise only put them in lib.zip, where the
    phone compiles them again at every start). Copy them once per build into mods\\ as
    .py files, so Python keeps the compiled .pyc files there. lib.zip still has the
    same modules if mods\\ can't be written."""
    here = os.getcwd()
    if here[-1:] != "\\":
        here = here + "\\"
    try:
        f = open(here + "build808.txt", "r")
        stamp = f.read()
        f.close()
    except:
        return
    mods = here + "mods\\"
    old = ""
    try:
        f = open(mods + "build808.txt", "r")
        old = f.read()
        f.close()
    except:
        pass
    try:
        if old != stamp:
            _log("starter: unpacking modules for build " + stamp.strip())
            if not os.path.exists(mods):
                os.mkdir(mods)
            for n in os.listdir(here):
                if n[-4:] != ".pym":
                    continue
                f = open(here + n, "rb")
                data = f.read()
                f.close()
                for ext in (".pyc", ".pyo"):
                    try:
                        os.remove(mods + n[:-4] + ext)
                    except:
                        pass
                f = open(mods + n[:-4] + ".py", "wb")
                f.write(data)
                f.close()
            f = open(mods + "build808.txt", "w")
            f.write(stamp)
            f.close()
        sys.path.insert(0, mods)
        _log("starter: modules from " + mods)
    except:
        _log("starter: no mods folder (" + str(sys.exc_info()[1]) + "), using lib.zip")


if sys.version[:3] >= "2.5":
    _unpack808()

_here = None
for _drive in ["C", "E"]:
    _p = _drive + ":\\private\\" + UID + "\\"
    if os.path.exists(_p + "rt_app.py"):
        _here = _p
        if _p not in sys.path:
            sys.path.insert(0, _p)
_log("starter: app folder " + str(_here))


def _fail(where):
    _t = str(sys.exc_info()[1])
    try:
        import traceback
        _t = "".join(apply(traceback.format_exception, sys.exc_info()))
    except:
        pass
    _log("LAUNCH ERROR in " + where + ":\n" + _t)
    try:
        appuifw.note(unicode("RetroTele could not start (" + where + "): " +
                             str(sys.exc_info()[1]), "latin-1"), "error")
        appuifw.query(u"Error details (also in retrotele_log.txt)", "text",
                      unicode(_t, "latin-1"))
    except:
        pass


_ok = 1
# load the helper modules one by one, so the log shows which one fails
for _m in ["tgcrypto", "tl", "mtproto", "fileinfo", "tgclient", "tgsrp", "lang", "tgui", "callaudio", "filepick", "oggopus"]:
    if _ok:
        _log("starter: loading " + _m)
        try:
            __import__(_m)
            _log("starter: " + _m + " ok")
        except:
            _fail(_m)
            _ok = 0

if _ok:
    _log("starter: loading rt_app")
    try:
        import rt_app  # runs the app
    except:
        _fail("rt_app")
