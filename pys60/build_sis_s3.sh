#!/bin/sh
# Builds RetroTele S^3, the Nokia 808 (Symbian^3 / Belle) edition with the Symbian Classic
# interface: the same app as build_sis.sh, plus tgclassic.py, edition.py and the list
# pictures, under the name "RetroTele S^3". Run ../tools/setup.sh once first.
#
#   dist/RetroTele-S3-<version>.sis   needs Python for S60 1.4.5 on the phone, like the
#                                     S60 3rd Edition build. Same UID (0xE7A3D5C2) as that
#                                     build, so it replaces it on a phone that has it, and
#                                     the chats, login and settings carry over.
#
# Nokia's VoIP Audio Services is not merged in: Symbian^3 has its own in the phone's ROM,
# and a package may not put a copy over a ROM file.
set -e
cd "$(dirname "$0")"
PY=../tools/mamba/py27/bin/python2
ENS=../tools/ensymble/src/ensymble.py
# the S^3 edition's own version; bump it for every S^3 release
VERSION=0.35.0
APPNAME="RetroTele S^3"
echo "building $APPNAME $VERSION"
mkdir -p build dist cert

if [ ! -f cert/retrotele_key.pem ]; then
  openssl req -x509 -newkey rsa:1024 -sha1 -nodes \
    -not_before 20080101000000Z -not_after 20371231000000Z \
    -subj "/CN=RetroTele/O=RetroTele" \
    -keyout cert/retrotele_key.pem -out cert/retrotele_cert.pem 2>/dev/null ||
  openssl req -x509 -newkey rsa:1024 -sha1 -nodes -days 7300 \
    -subj "/CN=RetroTele/O=RetroTele" \
    -keyout cert/retrotele_key.pem -out cert/retrotele_cert.pem   # openssl without -not_before
  openssl rsa -in cert/retrotele_key.pem -traditional -out cert/retrotele_key.pem
fi

MODULES="tgcrypto.py tl.py mtproto.py fileinfo.py voice.py tgclient.py tgsrp.py tgui.py tgclassic.py tgqr.py lang.py lang_ru.py lang_uk.py lang_de.py lang_es.py lang_fr.py lang_pt.py lang_tr.py callaudio.py callvideo.py filepick.py v7probe.py"
[ -f apikey.py ] && MODULES="$MODULES apikey.py"
for f in retrotele.py launcher.py $MODULES; do python3 tools/check_py22.py "$f" >/dev/null; done
python3 tools/check_ints.py retrotele.py launcher.py $MODULES

D=build/app_s3
rm -rf $D && mkdir -p $D/extras/sys/bin $D/extras/resource/apps $D/extras/resource/retrotele
cp launcher.py $D/default.py
cp retrotele.py $D/rt_app.py
cp $MODULES schema.txt $D/
cp assets/* $D/
cat > $D/edition.py <<EOF
# written by build_sis_s3.sh: this is RetroTele S^3, the Symbian Classic interface
CLASSIC = 1
APP = u"$APPNAME"
VERSION = u"$VERSION S^3"
EOF
# the chat list's pictures (SVG in a .mif), read from \resource\apps\ by tgclassic.py
$PY tools/make_s3_icons.py ../tools/ensymble/src $D/extras/resource/apps/retrotele_s3_icons.mif
# the same native parts as the S60 3rd Edition package (see build_sis.sh for each one)
for f in tgnative.pyd tglang.pyd tgbox.pyd tgcall.pyd tgcallaudio.exe tgbtroute.exe \
         tgvideo.exe tgvdisp.pyd retrotele_rscfix.exe; do
  [ -f native/$f ] && cp native/$f $D/extras/sys/bin/ && echo "including native/$f"
done
cp rscfix/appuifwmodule.rsc $D/extras/resource/retrotele/

OUT=dist/RetroTele-S3-$VERSION.sis
rm -f "$OUT"
$PY tools/py2sis_rscfix.py "$(dirname $ENS)" --uid=0xE7A3D5C2 --appname=RetroTele \
  --version=$VERSION --caption="$APPNAME" --shortcaption="$APPNAME" --vendor=RetroTele \
  --icon=icon.svg \
  --caps=NetworkServices+LocalServices+ReadUserData+WriteUserData+UserEnvironment \
  --heapsize=4k,24M --cert=cert/retrotele_cert.pem --privkey=cert/retrotele_key.pem \
  --extrasdir=extras --drive=any $D "$OUT" </dev/null >build/py2sis_s3.log
grep "rscfix" build/py2sis_s3.log || true
echo "built $OUT (needs Python for S60 1.4.5 installed)"
$PY ../tools/sisinfo.py "$OUT"
