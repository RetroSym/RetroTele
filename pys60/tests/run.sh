#!/bin/sh
# Python 2.2 checks, then the PC tests with Python 2.7. LIVE=1 also talks to Telegram.
set -e
cd "$(dirname "$0")/.."
PY2=../tools/mamba/py27/bin/python2
for f in retrotele.py launcher.py tgcrypto.py tl.py mtproto.py proxy.py tgclient.py tgmore.py tgsrp.py sound.py tgui.py tgdroid.py tgpages.py tgsets.py tgask.py tgproxy.py stickers.py glview.py tgqr.py lang.py lang_ru.py lang_uk.py lang_de.py lang_es.py lang_fr.py lang_pt.py lang_tr.py callaudio.py callvideo.py fileinfo.py voice.py filepick.py gallery.py videonote.py mp4mux.py videomirror.py v7probe.py oggopus.py; do
  python3 tools/check_py22.py "$f"
done
python3 tools/check_ints.py *.py
"$PY2" tests/test_crypto.py
"$PY2" tests/test_tl.py
"$PY2" tests/test_flow.py
"$PY2" tests/test_device.py
"$PY2" tests/test_right_key.py
"$PY2" tests/test_inline_ap.py
"$PY2" tests/test_lang.py
"$PY2" tests/test_theme.py
"$PY2" tests/test_droid.py
"$PY2" tests/test_droid.py cpu
"$PY2" tests/test_pages.py
"$PY2" tests/test_pages.py cpu
"$PY2" tests/test_proxy_pages.py
"$PY2" tests/test_proxy.py
"$PY2" tests/test_stickers.py
"$PY2" tests/test_features.py
"$PY2" tests/test_voice.py
"$PY2" tests/test_mp4mux.py
"$PY2" tests/test_matrix.py
"$PY2" tests/test_videomirror.py
"$PY2" tests/test_callvideo.py
"$PY2" tests/test_v7probe.py
# voice messages: needs the Opus source (native/opus/build_opus.sh fetches it)
if [ -f ../native/opus/src/include/opus.h ]; then
  OUT=/tmp/tgopusdec_host PY27="$PY2" sh ../native/tgopusdec/host_build.sh >/dev/null
  TGOPUSDEC_DIR=/tmp/tgopusdec_host "$PY2" tests/test_oggopus.py
fi
sh tests/voicefile/run.sh
if [ "$LIVE" = 1 ]; then
  "$PY2" -u tests/live_dh.py
  FUNC=help.getConfig "$PY2" -u tests/live_dh.py | tail -1 | cut -c1-200
fi
