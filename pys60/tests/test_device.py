"""The name in Telegram's list of devices comes from the phone, not a fixed one."""
import os, sys, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
import tl, tgclient
schema = tl.Schema(os.path.join(HERE, "..", "schema.txt"))
class UI:
    def __getattr__(self, n): return lambda *a, **k: None
class Net: pass
for sw, want in ((u"V 10.045\n30-04-09\nRM-348\n(c) Nokia", "Nokia N79"),
                 (u"V 35.0.002 17-11-09 RM-313", "Nokia N82"),
                 (u"V 113.010.1508 RM-807", "Nokia 808 PureView"),
                 (u"V 1.0 RM-99999 x", "Nokia RM-99999"), (u"V 1.0 RM-", "Symbian phone"),
                 (u"", "Symbian phone")):
    m = types.ModuleType("sysinfo")
    m.sw_version = lambda sw=sw: sw
    sys.modules["sysinfo"] = m
    assert tgclient.phone_model() == want, (sw, tgclient.phone_model())
    q = tgclient.Client(Net(), schema, UI(), tgclient.Store("nonexistent"), 12345, "0" * 32, "t").init_query(tl.Writer(schema).obj({"_": "help.getConfig"}))
    assert want in q, want
print "device name OK"
