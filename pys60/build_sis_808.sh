#!/bin/sh
# Builds RetroTele for Symbian^3, Anna and Belle touch phones (tested on the Nokia 808) on
# Python for S60 2.0.0. The N79 build (build_sis.sh, Python for S60 1.4.5) is unchanged.
#
#   dist/RetroTele-808.sis        ONE package with everything: the app, its compiled crypto
#                                 and the helpers (tgcallaudio.exe, tgbtroute.exe,
#                                 tgvideo.exe, tgstick.exe for stickers). The helpers need MultimediaDD, ReadDeviceData
#                                 and WriteDeviceData, so the package installs only on a
#                                 hacked phone (Open4All on), like the N79 build (see README).
#
# Install on the phone first: pips.sis, then Python_2.0.0.sis (Python for S60 2.0.0).
# The package uses UID 0xE7A3D5B8, so they can sit next to an N79-style install.
#
# Needs an Ensymble that packages for Python for S60 2.0 (made from the PyS60 2.0.0
# source with symbiolink's scripts/ensymble20.py) in $ENS20, and Python 2.7 in $PY.
set -e
cd "$(dirname "$0")"
PY=${PY:-$(pwd)/../tools/mamba/py27/bin/python2}
ENS20=${ENS20:-$(pwd)/../tools/ensymble20}
[ -f "$ENS20/ensymble.py" ] || { echo "set ENS20 to the Python for S60 2.0 Ensymble folder"; exit 1; }
VERSION=$(sed -n 's/^VERSION = u"\([0-9.]*\)".*/\1/p' retrotele.py)
[ -n "$VERSION" ] || { echo "VERSION not found in retrotele.py"; exit 1; }
APPUID=0xE7A3D5B8
echo "building RetroTele $VERSION for the Nokia 808"
mkdir -p build dist cert

if [ ! -f cert/retrotele_key.pem ]; then
  openssl req -x509 -newkey rsa:1024 -sha1 -nodes \
    -not_before 20080101000000Z -not_after 20371231000000Z \
    -subj "/CN=RetroTele/O=RetroTele" \
    -keyout cert/retrotele_key.pem -out cert/retrotele_cert.pem 2>/dev/null ||
  openssl req -x509 -newkey rsa:1024 -sha1 -nodes -days 7300 \
    -subj "/CN=RetroTele/O=RetroTele" \
    -keyout cert/retrotele_key.pem -out cert/retrotele_cert.pem   # older openssl: no -not_before
  openssl rsa -in cert/retrotele_key.pem -traditional -out cert/retrotele_key.pem
fi

MODULES="tgcrypto.py tl.py mtproto.py proxy.py fileinfo.py sound.py voice.py tgclient.py tgmore.py tgsrp.py tgui.py tgdroid.py tgpages.py tgsets.py tglist.py tgproxy.py stickers.py glview.py tgqr.py lang.py lang_ru.py lang_uk.py lang_de.py lang_es.py lang_fr.py lang_pt.py lang_tr.py callaudio.py callvideo.py filepick.py gallery.py videonote.py mp4mux.py v7probe.py oggopus.py"
# built-in api_id/api_hash (git-ignored apikey.py; without it users enter their own key)
[ -f apikey.py ] && MODULES="$MODULES apikey.py"
for f in retrotele.py launcher.py $MODULES; do python3 tools/check_py22.py "$f" >/dev/null; done
python3 tools/check_ints.py retrotele.py launcher.py $MODULES

make_app() {   # $1 = build folder, $2 = 1 to include the call helpers
  D=$1
  rm -rf "$D" && mkdir -p "$D/extras/sys/bin"
  cp launcher.py "$D/default.py"
  cp retrotele.py "$D/rt_app.py"
  cp $MODULES schema.txt "$D/"
  cp assets/* "$D/"
  # the same modules as .pym: default.py copies them to mods\ once per build so the phone
  # keeps their compiled form (see _unpack808 in launcher.py); lib.zip is the fallback
  cp retrotele.py "$D/rt_app.pym"
  for m in $MODULES; do cp "$m" "$D/${m%.py}.pym"; done
  echo "$VERSION $(date -u +%Y%m%d%H%M%S)" > "$D/build808.txt"
  # compiled crypto and the video self-view, built for Python 2.5 (native/build_native.sh).
  # Ensymble renames them kf_<name>_<uid>.pyd and gives them the app's capabilities.
  cp native/kf_tgnative.pyd "$D/extras/sys/bin/"
  [ -f native/kf_tgvdisp.pyd ] && cp native/kf_tgvdisp.pyd "$D/extras/sys/bin/"
  cp native/kf_tgopusdec.pyd "$D/extras/sys/bin/"      # plays voice messages (oggopus.py)
  cp native/kf_tgbox.pyd "$D/extras/sys/bin/"          # typing inside the chat, softkey bar
  cp native/kf_tgplay.pyd "$D/extras/sys/bin/"         # music, volume keys (sound.py)
  cp native/kf_tggl.pyd "$D/extras/sys/bin/"          # screens drawn by the graphics chip (glview.py)
  cp native/kf_tgcall.pyd "$D/extras/sys/bin/"         # records and plays voice messages (voice.py)
  if [ "$2" = 1 ]; then
    cp native/tgcallaudio.exe native/tgbtroute.exe native/tgvideo.exe native/tgstick.exe "$D/extras/sys/bin/"
  fi
}

ABS=$(pwd)
# Ensymble for 2.0 gives every E32Image the app's capabilities. That is right for the .pyd
# modules but would strip MultimediaDD and the device-data capabilities from the call helpers,
# so a patched copy changes only the .pyd files.
rm -rf build/ens20 && cp -r "$ENS20/" build/ens20
sed -i 's/if filecapmask != capmask:/if filecapmask != capmask and srcfile.lower().endswith(".pyd"):/' \
  build/ens20/cmd_py2sis.py
grep -q 'endswith(".pyd"):' build/ens20/cmd_py2sis.py || { echo "could not patch Ensymble"; exit 1; }
ENS20="$ABS/build/ens20"
OPTS="--uid=$APPUID --appname=RetroTele --version=$VERSION \
  --caption=RetroTele --shortcaption=RetroTele --vendor=RetroTele --icon=$ABS/icon.svg \
  --caps=NetworkServices+LocalServices+ReadUserData+WriteUserData+UserEnvironment \
  --heapsize=4k,32M --mode=pys60 --sourcecode --ignore-missing-deps \
  --platform-uid=0x101f7961,0x1028315F,0x20022E6D \
  --cert=$ABS/cert/retrotele_cert.pem --privkey=$ABS/cert/retrotele_key.pem --extrasdir=extras"

# one package with everything: the app, its compiled crypto and the call helpers
make_app "$ABS/build/app808" 1
SRC="$ABS/build/app808"; OUT="$ABS/dist/RetroTele-808.sis"
rm -f "$OUT" "$ABS/dist/RetroTele-808-calls.sis"
# Ensymble for 2.0 reads its templates and module repository from its own folder
(cd "$ENS20" && "$PY" ensymble.py py2sis $OPTS "$SRC" "$OUT" </dev/null > "$ABS/build/py2sis808.log" 2>&1) ||
  { cat "$ABS/build/py2sis808.log"; exit 1; }
echo "built $OUT"
ls -la dist/RetroTele-808*.sis
