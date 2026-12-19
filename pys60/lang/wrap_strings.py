"""One-off: wraps u"English" literals that have a translation in tr(...)
inside functions of the given files. Skips comparisons and module-level lines."""
import re, sys, os
here = os.path.dirname(os.path.abspath(__file__))
keys = [l.split("\t")[0] for l in open(os.path.join(here, "strings.tsv"), encoding="utf8") if l.strip()]
ks = set(keys)
pat = re.compile(r'(?<![\w.])u"((?:[^"\\]|\\.)*)"')
total = 0
for f in sys.argv[1:]:
    out = []
    for line in open(f, encoding="utf8").read().split("\n"):
        skip = (not line.startswith((" ", "\t"))) or re.search(r'==|!=|has_key|\bin \(|\bin \[|tr\(u"', line)
        if not skip:
            def sub(m):
                global total
                if m.group(1) in ks:
                    total += 1
                    return 'tr(' + m.group(0) + ')'
                return m.group(0)
            line = pat.sub(sub, line)
        out.append(line)
    open(f, "w", encoding="utf8").write("\n".join(out))
print(total, "wrapped")
