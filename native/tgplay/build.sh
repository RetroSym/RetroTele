#!/bin/sh
# Builds kf_tgplay.pyd. The decoders and the player come from RetroYTM
# (github.com/RetroSym/RetroYTM), checked out next to this repo; run its
# build.sh once first: it leaves mp3vfp.lib and opusdec.lib in the SDK.
set -e
cd "$(dirname "$0")"
NOKIA=$(cd ../../.. && pwd)
SDK=${SDK:-$NOKIA/symbian-sdk}
YTM=${YTM:-$NOKIA/retroytm/native-app}
rm -rf ytm; mkdir ytm
for f in pcm_audio.cpp pcm_audio.h flac_file.h volkeys.cpp volkeys.h; do cp "$YTM/symbian/$f" ytm/; done
for f in flac resample omtp mp3dec vorbisdec opusdec id3; do cp "$YTM/core/$f.cpp" "$YTM/core/$f.h" ytm/; done
cp "$YTM/core/ytstr.h" ytm/
cp -r "$YTM/core/mp3" "$YTM/core/vorbis" ytm/
mkdir ytm/opus; cp -r "$YTM/core/opus/include" ytm/opus/
export EPOCROOT="$SDK/s60_32/"
export PATH="$SDK/gnupoc-bin:$SDK/csl-gcc/bin:$PATH"
out="${EPOCROOT}epoc32/release/gcce/urel/kf_tgplay.pyd"
rm -f "$out"
cd group25
flock /tmp/symbian-build.lock sh -c 'bldmake bldfiles && abld build -k gcce urel' >../build.log 2>&1 || true
[ -f "$out" ] || { grep -E "\*\*\*|rror|ndefined" ../build.log | head -40; exit 1; }
cp "$out" ../../../pys60/native/
ls -la "$out"
