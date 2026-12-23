# Language tables and the big-download loop (Python 2.7, no network).
# Run: ../tools/mamba/py27/bin/python2 tests/test_lang.py
import sys, os, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_s60"))
sys.path.insert(0, os.path.join(HERE, ".."))
import lang

# every language has every key, none is empty, format markers match
en = lang.table_of("ru").keys()
for c in lang.CODES[1:]:
    t = lang.table_of(c)
    assert len(t) == len(en), (c, len(t), len(en))
    for k in en:
        assert t[k].strip(), (c, k)
        assert k.count("%") == t[k].count("%"), (c, k)
# every tr(u"literal") in the app has a row in lang/strings.tsv (a typo would stay English)
import re, glob
for f in glob.glob(os.path.join(HERE, "..", "*.py")):
    if os.path.basename(f).startswith("lang"):
        continue
    for m in re.finditer(r'tr\(((?:u"(?:[^"\\]|\\.)*"\s*)+)\)', open(f).read()):
        s = eval("".join(re.findall(r'u"(?:[^"\\]|\\.)*"', m.group(1))).replace('"u"', ''))
        assert s in en, (os.path.basename(f), s)
lang.load("de")
assert lang.tr(u"Settings") == u"Einstellungen"
assert lang.tr(u"no such string") == u"no such string"
lang.load("en")
assert lang.tr(u"Settings") == u"Settings"
lang.load("zz")
assert lang.current == "en"
# without a graphics module that can test glyphs, only Latin languages are offered
off = lang.offered()
assert "en" in off and "de" in off and "ru" not in off, off

# downloads are no longer cut at 1600 pieces (50 MB)
import tgclient
CH = 32768
PIECES = 1700
class C(tgclient.Client):
    def __init__(self):
        self.n = 0
        self.q = []
    def file_call(self, dc, func, on_ok, on_err, tries=0):
        assert func["offset"] == self.n * CH and func["limit"] == CH
        assert func["offset"] % 4096 == 0 and 1048576 % func["limit"] == 0
        self.n = self.n + 1
        if self.n <= PIECES:
            self.q.append((on_ok, {"bytes": "x" * CH}))
        else:
            self.q.append((on_ok, {"bytes": "y" * 100}))
tmp = tempfile.mkdtemp()
done = []
c = C()
c.download({"dc": 2, "loc": {}}, os.path.join(tmp, "big.bin"), done.append,
           lambda e: done.append(e))
while c.q:                      # the real replies arrive later, one at a time
    f, r = c.q.pop(0)
    f(r)
assert done == [os.path.join(tmp, "big.bin")], done
assert os.path.getsize(done[0]) == PIECES * CH + 100, os.path.getsize(done[0])
shutil.rmtree(tmp)
print("lang + big download OK")
