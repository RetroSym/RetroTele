#!/bin/sh
# Builds tgstick.exe (stickers: rlottie, libvpx, libwebp) into pys60/native. Needs the Symbian^3
# toolchain (github.com/RetroSym/symbian3-toolchain-linux) beside this repo, or in S3.
# HOST=1 builds the PC program build/host for the tests instead.
set -e
cd "$(dirname "$0")"; N=$(pwd); S3=${S3:-$(cd ../../.. && pwd)/symbian3-toolchain-linux}
get() { # name url commit
  [ -d "src/$1/.git" ] || { mkdir -p "src/$1"; git -C "src/$1" init -q; git -C "src/$1" fetch -q --depth 1 "$2" "$3"; git -C "src/$1" checkout -q FETCH_HEAD; }
}
get rlottie https://github.com/Samsung/rlottie ea06d2f29ba01b8d06c00a838d107f5e484ae59b
get libvpx https://github.com/webmproject/libvpx 10b9492dcf05b652e2e4b370e205bd605d421972
R=$N/src/rlottie; V=$N/src/libvpx; C=$N/build/vpx
mkdir -p build/vpx build/inc; : > build/inc/config.h
[ -f build/vpx/vpx_config.h ] || (cd build/vpx && "$V/configure" --target=generic-gnu --disable-vp8 --disable-vp9-encoder \
  --disable-examples --disable-tools --disable-docs --disable-unit-tests --disable-multithread --disable-webm-io \
  --disable-libyuv --size-limit=1024x1024 --disable-runtime-cpu-detect > /dev/null && make -n V=1 > make.txt)
# the headers that its make writes
[ -f build/vpx/vp9_rtcd.h ] || (cd build/vpx && make vp9_rtcd.h vpx_dsp_rtcd.h vpx_scale_rtcd.h vpx_version.h > /dev/null)
if [ "$HOST" = 1 ]; then
  O=$N/build/host.o; CC="gcc -O2 -U__SSE2__ -U__SSE4_1__"; CXX="g++ -std=c++17 -O2"
else
  . "$S3/env.sh"; O=$N/build/arm; P=arm-none-symbianelf; E=${EPOCROOT}epoc32/include
  F="-O2 -mcpu=arm1136jf-s -mfpu=vfp -mfloat-abi=softfp -mno-unaligned-access -marm -mthumb-interwork -fexceptions -fvisibility=hidden \
    -D__SYMBIAN32__ -D__GCCE__ -D__EPOC32__ -D__MARM__ -D__EABI__ -D__MARM_ARMV5__ -D__SUPPORT_CPP_EXCEPTIONS__ \
    -D__SYMBIAN_STDCPP_SUPPORT__ -D__SYMBIAN_LIBSTDCXX__ -DNDEBUG -D_UNICODE -D__PRODUCT_INCLUDE__=\\\"$E/variant/symbian_os.hrh\\\" -include $E/gcce/gcce.h"
  L=$E/libstdcxx; T="-isystem $E/stdapis -isystem $E -isystem $E/variant"
  CC="$P-gcc $F $T"; CXX="$P-g++ -std=gnu++17 $F -isystem $L -isystem $L/arm-none-symbianelf -isystem $L/symbian $T"
fi
mkdir -p "$O"; : > "$O/jobs"
job() { [ "$O/$1.o" -nt "$2" ] || echo "$3 -w -c $2 -o $O/$1.o || echo FAILED $2" >> "$O/jobs"; }
I="-I$N/build/inc -I$R/inc -I$R/src/vector -I$R/src/vector/freetype -I$R/src/lottie -I$R/src/vector/stb"
for f in "$R"/src/lottie/*.cpp "$R"/src/lottie/zip/zip.cpp "$R"/src/vector/*.cpp "$R"/src/vector/freetype/*.cpp "$R"/src/vector/stb/stb_image.cpp; do
  b=$(basename "$f" .cpp); case $b in vdebug|vdrawhelper_neon) continue;; esac
  job "r_$b" "$f" "$CXX -DPATH_MAX=512 $I"
done
for f in webp/src/*/*.c; do job "w_$(basename "$f" .c)" "$N/$f" "$CC -I$N/webp"; done
for f in $(grep -oE '[^ ]+libvpx/[^ ]+\.c$|^[^#]*-c -o [^ ]+ [^ ]+\.c' build/vpx/make.txt | grep -oE '[^ ]+\.c$' | sort -u); do
  case $f in /*) p=$f;; *) p=$C/$f;; esac
  job "v_$(echo "${f#"$V"/}" | tr '/.' '__')" "$p" "$CC -std=gnu99 -I$C -I$V"
done
for b in core webm; do job "a_$b" "$N/$b.cpp" "$CXX -I$N -I$R/inc -I$N/webp/src -I$N/webp -I$V -I$C"; done
xargs -P"${JOBS:-3}" -d '\n' -I{} sh -c "{}" < "$O/jobs" > "$O/log" 2>&1 || true
if grep -E "FAILED|rror:" "$O/log" | head -20 | grep .; then exit 1; fi
if [ "$HOST" = 1 ]; then g++ -O2 -std=c++17 -I"$N" host.cpp "$O"/*.o -no-pie -o build/host; exit; fi
rm -f "$O/tgstickcore.lib"; $P-ar rcs "$O/tgstickcore.lib" "$O"/*.o
cp "$O/tgstickcore.lib" "${EPOCROOT}epoc32/release/armv5/urel/"
cd group; o=${EPOCROOT}epoc32/release/gcce/urel/tgstick.exe; rm -f "$o"
bldmake bldfiles > ../build/abld.log 2>&1; abld build gcce urel >> ../build/abld.log 2>&1 || true
[ -f "$o" ] || { grep -E 'rror|undefined|\*\*\*' ../build/abld.log | head -20; exit 1; }
cp "$o" ../../../pys60/native/; ls -l ../../../pys60/native/tgstick.exe
