#!/bin/sh
# Adds what a Python for S60 2.0 (Python 2.5) extension needs to the GnuPoc S60 3.2 SDK, so
# build_native.sh can build kf_tgnative.pyd and kf_tgvdisp.pyd for the Nokia 808.
# Nokia's SDK plugin for 2.0 isn't needed: everything comes from the PyS60 2.0.0 source.
#   PYS60_SRC   the PyS60 2.0.0 source tree (has newcore/ and ext/), e.g. a checkout of
#               the "pys60" source release
#   SYMBIAN_SDK the GnuPoc setup (default: ../../symbian-sdk next to the repo)
# It installs:
#   \epoc32\include\python25\   Python 2.5 headers + the Symbian pyconfig.h / buildconfig.h
#   \epoc32\release\armv5\lib\python25.dso   import library made from python25U.DEF
#     (930 exports, the same ordinals as Python25.dll in Python_2.0.0.sis, which is
#     UID3 0x20022ee8, version 10.0)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
S=${SYMBIAN_SDK:-$(cd "$HERE/../.." && pwd)/symbian-sdk}
[ -n "$PYS60_SRC" ] || { echo "set PYS60_SRC to the PyS60 2.0.0 source (src/ folder)"; exit 1; }
N="$PYS60_SRC/newcore"
E="$S/s60_32/epoc32"
mkdir -p "$E/include/python25"
cp "$N"/Include/*.h "$N"/Symbian/inc/*.h "$E/include/python25/"
sed -e 's/\${{PYS60_VERSION_MAJOR}}/2/;s/\${{PYS60_VERSION_MINOR}}/0/' \
    -e 's/\${{PYS60_VERSION_MICRO}}/0/g;s/\${{PYS60_VERSION_TAG}}/final/g' \
    -e 's/\${{PYS60_VERSION_SERIAL}}/0/;s/\${{S60_VERSION}}/32/g;s/\${{OMAP2420}}/0/' \
    "$N/Symbian/inc/buildconfig.h.in" > "$E/include/python25/buildconfig.h"
T=$(mktemp -d)
cp "$N/Symbian/eabi/python25U.DEF" "$T/"
(cd "$T" && "$S/csl-gcc/bin/elf2e32" --definput=python25U.DEF --dso=python25.dso \
   "--linkas=python25{000a0000}[20022ee8].dll")
cp "$T/python25.dso" "$E/release/armv5/lib/python25.dso"
cp "$T/python25.dso" "$E/release/armv5/lib/python25{000a0000}.dso"
rm -r "$T"
# GnuPoc puts \epoc32\tools ahead of /usr/bin, and that folder has a "perl" directory that
# stops make from finding perl. A perl link in the compiler folder comes first.
[ -e "$S/csl-gcc/bin/perl" ] || ln -s "$(command -v perl)" "$S/csl-gcc/bin/perl"
echo "Python 2.5 headers and python25.dso installed in $E"
