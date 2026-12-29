#!/bin/sh
# Builds tgopus.lib (static). With GCC 14.2 (github.com/klaxons1/gcc-symbian; GCC14 = its gcc folder)
# Opus decodes about twice as fast; without it, the GnuPoc toolchain builds the plain version.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
S=${SYMBIAN_SDK:-$(cd "$HERE/../../.." && pwd)/symbian-sdk}
export EPOCROOT="$S/s60_32/"
export PATH="$S/gnupoc-bin:$S/csl-gcc/bin:$PATH"
# fetch the pristine Opus 1.3.1 source (BSD licence) when it isn't here
if [ ! -f "$HERE/src/include/opus.h" ]; then
  curl -sSfL -o "$HERE/opus-1.3.1.tar.gz" https://downloads.xiph.org/releases/opus/opus-1.3.1.tar.gz
  mkdir -p "$HERE/src" && tar xzf "$HERE/opus-1.3.1.tar.gz" -C "$HERE/src" --strip-components=1
  rm -f "$HERE/opus-1.3.1.tar.gz"
fi
GCC14=${GCC14:-$(cd "$HERE/../../.." && pwd)/gcc14-symbian/tc/gcc}
if [ -x "$GCC14/bin/arm-none-symbianelf-gcc" ]; then
  T=$GCC14/bin/arm-none-symbianelf-; INC=${EPOCROOT}epoc32/include; O=$HERE/out
  rm -rf "$O"; mkdir -p "$O"
  # ARMv5TE, not ARMv6: S60 3rd Edition phones with an ARM9 must run it too.
  # KISS_FFT_ARMv*_H leaves out Opus's FFT assembly (its ldrd reads data that is only 4-byte aligned).
  for f in $(awk '/^SOURCEPATH/ {gsub(/\\/, "/", $2); d = $2} /^SOURCE / {print d "/" $2}' "$HERE/group/opus.mmp"); do
    o=$O/$(echo "${f#../}" | tr / _).o
    "${T}gcc" -c "$HERE/group/$f" -o "$o" -std=gnu89 -O2 -fomit-frame-pointer -w \
      -march=armv5te -mtune=arm1136j-s -marm -mthumb-interwork -mfloat-abi=soft \
      -DOPUS_ARM_INLINE_ASM -DOPUS_ARM_INLINE_EDSP -DKISS_FFT_ARMv4_H -DKISS_FFT_ARMv5E_H \
      -DHAVE_CONFIG_H -DOPUS_BUILD -DFIXED_POINT -DDISABLE_FLOAT_API -DVAR_ARRAYS -DOPUS_EXPORT= \
      -nostdinc -include "$INC/gcce/gcce.h" "-D__PRODUCT_INCLUDE__=<variant/symbian_os_v9.3.hrh>" \
      -D__SYMBIAN32__ -D__GCCE__ -D__EPOC32__ -D__MARM__ -D__EABI__ -D__MARM_ARMV5__ -DNDEBUG -D_UNICODE \
      -I"$HERE/config" -I"$HERE/src/include" -I"$HERE/src/celt" -I"$HERE/src/silk" -I"$HERE/src/silk/fixed" -I"$HERE/src" -I"$HERE/bench" \
      -isystem "$INC/libc" -isystem "$INC" -isystem "$INC/variant" -isystem "$GCC14/lib/gcc/arm-none-symbianelf/14.2.0/include"
    # for the GCCE 3.4.3 linker used for the app: drop the sections it rejects, mark the file EABI 4 (was 5),
    # and divide with the divmod calls (same quotient register), the only ones drtaeabi.dso has
    "${T}objcopy" -R .ARM.attributes -R .comment -R .note.GNU-stack \
      --redefine-sym __aeabi_idiv=__aeabi_idivmod --redefine-sym __aeabi_uidiv=__aeabi_uidivmod "$o"
    printf '\004' | dd of="$o" bs=1 seek=39 conv=notrunc 2>/dev/null
  done
  L=${EPOCROOT}epoc32/release/armv5/urel/tgopus.lib
  rm -f "$L"; "${T}ar" rcs "$L" "$O"/*.o
  echo "tgopus.lib: GCC 14.2"; ls -la "$L"
  exit 0
fi
cd "$HERE/group"
bldmake bldfiles >/dev/null 2>&1
abld build gcce urel > "$HERE/build.log" 2>&1 || true
grep -iE "error" "$HERE/build.log" || echo "no errors"
ls -la "$EPOCROOT"epoc32/release/*/urel/tgopus.lib
