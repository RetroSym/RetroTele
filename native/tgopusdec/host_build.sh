#!/bin/sh
# Desktop build for the PC test (pys60/tests/test_oggopus.py): tgopusdec.so for Python 2.7 and
# opus_rawenc, which encodes a test tone into length-prefixed Opus packets.
#   PY27=<python2.7>  sh host_build.sh  -> $OUT (default /tmp/tgopusdec_host)
set -e
H=$(cd "$(dirname "$0")" && pwd)
O=${OUT:-/tmp/tgopusdec_host}; mkdir -p "$O"
OP="$H/../opus"
SRC=$(sed "s#^#$OP/src/#" "$OP/sources.txt")
PY27=${PY27:-python2}
INC=$("$PY27" -c "import sysconfig; print(sysconfig.get_paths()['include'])")
CF="-O2 -w -std=gnu99 -fPIC -DHAVE_CONFIG_H -DOPUS_BUILD -DFIXED_POINT -DDISABLE_FLOAT_API -DVAR_ARRAYS \
 -I$OP/config -I$OP/src/include -I$OP/src/celt -I$OP/src/silk -I$OP/src/silk/fixed -I$OP/src"
gcc $CF -shared -I"$INC" $SRC "$H/tgopusdec.c" -lm -o "$O/tgopusdec.so"
cat > "$O/rawenc.c" <<'EOM'
#include <stdio.h>
#include <math.h>
#include "opus.h"
/* opus_rawenc HZ SECONDS: a mono tone at 48 kHz, 20 ms frames, written as 2-byte BE length + packet */
int main(int argc, char** argv){
  int hz = atoi(argv[1]), secs = atoi(argv[2]), err, i, f, n;
  opus_int16 pcm[960]; unsigned char out[1500];
  OpusEncoder* e = opus_encoder_create(48000, 1, OPUS_APPLICATION_VOIP, &err);
  opus_encoder_ctl(e, OPUS_SET_BITRATE(24000));
  fprintf(stderr, "lookahead");
  { opus_int32 la; opus_encoder_ctl(e, OPUS_GET_LOOKAHEAD(&la)); fprintf(stderr, " %d\n", (int)la); }
  for (f = 0; f < secs * 50; f++) {
    for (i = 0; i < 960; i++) pcm[i] = (opus_int16)(8000.0 * sin(2 * M_PI * hz * (f * 960 + i) / 48000.0));
    n = opus_encode(e, pcm, 960, out, sizeof out);
    putchar(n >> 8); putchar(n & 255); fwrite(out, 1, n, stdout);
  }
  return 0; }
EOM
gcc $CF -include stdlib.h $SRC "$O/rawenc.c" -lm -o "$O/opus_rawenc"
ls -la "$O"
