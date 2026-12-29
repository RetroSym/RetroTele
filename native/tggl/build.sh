#!/bin/sh
# Builds kf_tggl.pyd. The OpenGL ES 2.0 headers and link libraries come from the Belle SDK
# (the S60 3.2 SDK has none; the libraries are added under new names, nothing is replaced).
set -e
cd "$(dirname "$0")"
NOKIA=$(cd ../../.. && pwd)
SDK=${SDK:-$NOKIA/symbian-sdk}
BELLE=${BELLE:-$NOKIA/symbian-s60v3-toolchain/belle_sdk/epoc32}
rm -rf gl; mkdir gl
cp -r "$BELLE/include/egl" gl/EGL
cp -r "$BELLE/include/gles2" gl/GLES2
[ -d "$BELLE/include/khr" ] && cp -r "$BELLE/include/khr" gl/KHR
cp "$BELLE/include/khronos_types.h" gl/
export EPOCROOT="$SDK/s60_32/"
export PATH="$SDK/gnupoc-bin:$SDK/csl-gcc/bin:$PATH"
for l in libegl:libegl libGLESv2:libglesv2; do
  for v in "" "{000a0000}"; do
    d="${EPOCROOT}epoc32/release/armv5/lib/${l#*:}$v.dso"
    [ -f "$d" ] || cp "$BELLE/release/armv5/lib/${l%:*}$v.dso" "$d"
  done
done
out="${EPOCROOT}epoc32/release/gcce/urel/kf_tggl.pyd"
rm -f "$out"
cd group25
flock /tmp/symbian-build.lock sh -c 'bldmake bldfiles && abld build -k gcce urel' >../build.log 2>&1 || true
[ -f "$out" ] || { grep -E "\*\*\*|rror|ndefined" ../build.log | head -40; exit 1; }
cp "$out" ../../../pys60/native/
ls -la "$out"
