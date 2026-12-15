/*
 * tgopusdec: plays Telegram voice messages (Ogg Opus) on phones that have no Opus decoder.
 * The Ogg pages are read in Python (pys60/oggopus.py); this module only runs the decoder.
 *
 *   decode(packets, rate, channels) -> str
 *       packets: the Opus packets of one stream, each as a 2-byte big-endian length followed
 *       by the packet. rate: 8000, 12000, 16000, 24000 or 48000. channels: 1 or 2.
 *       Returns signed 16-bit little-endian PCM for all of them (pre-skip not removed).
 *       A damaged packet is replaced by packet loss concealment.
 *   version() -> str
 *
 * Opus 1.3.1 fixed point (native/opus, BSD). No writable static data. The same file builds
 * as a desktop Python 2.7 extension for the PC tests (tests/test_oggopus.py).
 */
#include "Python.h"
#include <string.h>
#include "opus.h"

#define MAX_FRAME 5760          /* 120 ms at 48 kHz: the most one packet can hold */

static int nb_samples(const unsigned char* p, int len, int rate)
{
    int n;
    if (len <= 0) return 0;
    n = opus_packet_get_nb_samples(p, len, rate);
    if (n < 0 || n > MAX_FRAME) return 0;
    return n;
}

static PyObject* tg_decode(PyObject* self, PyObject* args)
{
    const unsigned char* buf;
    int blen, rate, channels, err, pos, total, out, len, n;
    OpusDecoder* dec;
    PyObject* res;
    opus_int16* pcm;
    if (!PyArg_ParseTuple(args, "s#ii", (char**)&buf, &blen, &rate, &channels))
        return NULL;
    if (channels != 1 && channels != 2) {
        PyErr_SetString(PyExc_ValueError, "channels must be 1 or 2");
        return NULL;
    }
    /* first pass: how many samples, so the result is allocated once */
    total = 0;
    pos = 0;
    while (pos + 2 <= blen) {
        len = (buf[pos] << 8) | buf[pos + 1];
        pos += 2;
        if (pos + len > blen) break;
        n = nb_samples(buf + pos, len, rate);
        total += n ? n : rate / 50;       /* a damaged packet: 20 ms of concealment */
        pos += len;
    }
    dec = opus_decoder_create(rate, channels, &err);
    if (dec == NULL || err != OPUS_OK) {
        PyErr_SetString(PyExc_ValueError, "bad rate or channels");
        return NULL;
    }
    res = PyString_FromStringAndSize(NULL, total * channels * 2);
    if (res == NULL) {
        opus_decoder_destroy(dec);
        return NULL;
    }
    pcm = (opus_int16*)PyString_AS_STRING(res);
    out = 0;
    pos = 0;
    while (pos + 2 <= blen && out < total) {
        len = (buf[pos] << 8) | buf[pos + 1];
        pos += 2;
        if (pos + len > blen) break;
        n = nb_samples(buf + pos, len, rate);
        if (n == 0) n = rate / 50;
        if (out + n > total) n = total - out;
        if (nb_samples(buf + pos, len, rate))
            err = opus_decode(dec, buf + pos, len, pcm + out * channels, n, 0);
        else
            err = -1;
        if (err < 0)
            err = opus_decode(dec, NULL, 0, pcm + out * channels, n, 0);
        if (err < 0) {
            memset(pcm + out * channels, 0, n * channels * 2);
            err = n;
        }
        out += err;
        pos += len;
    }
    opus_decoder_destroy(dec);
    /* the phone is little-endian like the desktop, so opus_int16 is already s16le */
    if (out < total)
        _PyString_Resize(&res, out * channels * 2);
    return res;
}

static PyObject* tg_version(PyObject* self, PyObject* args)
{
    if (!PyArg_ParseTuple(args, ""))
        return NULL;
    return PyString_FromString(opus_get_version_string());
}

static const PyMethodDef tg_methods[] = {
    {"decode", (PyCFunction)tg_decode, METH_VARARGS, NULL},
    {"version", (PyCFunction)tg_version, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

#ifdef __SYMBIAN32__
#define TG_EXPORT DL_EXPORT(void)   /* EXPORT_C: Python looks it up as ordinal 1 */
#else
#define TG_EXPORT PyMODINIT_FUNC
#endif

TG_EXPORT inittgopusdec(void)
{
    Py_InitModule("tgopusdec", (PyMethodDef *)tg_methods);
}
