/*
 * tgplay: music and volume keys for RetroTele (Python for S60 2.0, Nokia 808).
 *
 * The sound engine is RetroYTM's (github.com/RetroSym/RetroYTM: FLAC, MP3, Ogg
 * Vorbis and Opus decoded in the app, played through CMMFDevSound); build.sh
 * copies its sources here.
 *
 *   tgplay.open(path, callback)   path unicode; callback("open", error, length ms)
 *                                 once, then callback("end", error, 0) at the end
 *   tgplay.play() pause() close() seek(ms) volume(0..1000)
 *   tgplay.look() -> (position ms, length ms)
 *   tgplay.keys(callback)         callback(1 / -1) for every press of a volume key,
 *                                 callback(10 + n) for a headset key: 1 play, 2 pause,
 *                                 3 stop, 4 next, 5 previous, 6 play/pause.
 *                                 Again after a sound starts: the newest listener gets
 *                                 the keys. keys(None) stops.
 *
 *   tgplay.rec_start(path, code="AAC ", rate=48000, stereo=0)   see record.h
 *   tgplay.rec_look() -> (state, error, buffers, bytes, what the encoder can: rates,
 *                         encodings, channels, buffer size)
 *   tgplay.rec_stop() -> the same, once the file is complete
 *   tgplay.rec_codes() -> formats the phone records in
 *   tgplay.now() -> the clock of the recordings, ms
 *
 *   tgplay.thumb(path, side, turn, callback, whole=0)   the middle as a square, or the whole
 *                        picture with no side longer than that; callback(error, w, h)
 *   tgplay.paint(image)  then: into an RGB16 or RGB Image of that size
 *   tgplay.thumb_stop()
 *
 * One sound at a time. Callbacks run on Python's main thread. They must not
 * call close() or keys(): do that a moment later.
 */
#include "Python.h"
#include <e32base.h>
#include <f32file.h>
#include "pcm_audio.h"
#include "volkeys.h"
#include "record.h"
#include "thumb.h"

const size_t yt::Str::npos = (size_t)-1;     // RetroYTM has it in its JSON reader

static void Call(PyObject* aCb, PyObject* aArgs)
{
    PyObject* r = aArgs ? PyObject_CallObject(aCb, aArgs) : NULL;
    if (!r)
        PyErr_Print();
    Py_XDECREF(r);
    Py_XDECREF(aArgs);
}

class CPlay : public CBase, public MPcmAudioObserver, public MVolKeyObserver, public MThumbObserver
{
public:
    ~CPlay() { delete iPcm; delete iKeys; delete iRec; delete iThumb; iFs.Close(); }
    void PcmOpened(TInt aError, TInt aMs) { Tell("open", aError, aMs); }
    void PcmCompleted(TInt aError) { Tell("end", aError, 0); }
    void VolumeKey(TInt aDir) { Key(aDir); }
    void MediaKey(TInt aCmd) { Key(10 + aCmd); }

    void ThumbDone(TInt aError)
    {
        PyGILState_STATE s = PyGILState_Ensure();
        PyObject* cb = iThumbCb;           // once
        iThumbCb = NULL;
        if (cb) {
            TSize z = iThumb->Size();
            Call(cb, Py_BuildValue("(iii)", aError, z.iWidth, z.iHeight));
            Py_DECREF(cb);
        }
        PyGILState_Release(s);
    }
    void Tell(const char* aWhat, TInt aError, TInt aMs)
    {
        PyGILState_STATE s = PyGILState_Ensure();
        PyObject* cb = iCb;
        if (cb) {
            Py_INCREF(cb);
            Call(cb, Py_BuildValue("(sii)", aWhat, aError, aMs));
            Py_DECREF(cb);
        }
        PyGILState_Release(s);
    }
    void Key(TInt aKey)
    {
        PyGILState_STATE s = PyGILState_Ensure();
        PyObject* cb = iKeyCb;
        if (cb) {
            Py_INCREF(cb);
            Call(cb, Py_BuildValue("(i)", aKey));
            Py_DECREF(cb);
        }
        PyGILState_Release(s);
    }

    RFs iFs;
    CPcmAudio* iPcm;
    CVolKeys* iKeys;
    CSoundRec* iRec;
    CThumb* iThumb;
    PyObject* iCb;
    PyObject* iKeyCb;
    PyObject* iThumbCb;
};

static CPlay* gPlay = NULL;

static PyObject* SymErr(TInt aErr)
{
    PyErr_Format(PyExc_RuntimeError, "sound error %d", aErr);
    return NULL;
}

static CPlay* Get()
{
    if (!gPlay) {
        CPlay* p = new CPlay;
        if (!p)
            return (CPlay*)SymErr(KErrNoMemory);
        TInt e = p->iFs.Connect();
        if (e != KErrNone) {
            delete p;
            return (CPlay*)SymErr(e);
        }
        gPlay = p;
    }
    return gPlay;
}

static void DropSound(CPlay* p)
{
    CPcmAudio* a = p->iPcm;
    p->iPcm = NULL;
    delete a;
    PyObject* cb = p->iCb;
    p->iCb = NULL;
    Py_XDECREF(cb);
}

static PyObject* None()
{
    Py_INCREF(Py_None);
    return Py_None;
}

static PyObject* DoOpen(PyObject*, PyObject* aArgs)
{
    Py_UNICODE* path;
    int len;
    PyObject* cb;
    if (!PyArg_ParseTuple(aArgs, "u#O", &path, &len, &cb))
        return NULL;
    if (!PyCallable_Check(cb)) {
        PyErr_SetString(PyExc_TypeError, "callback expected");
        return NULL;
    }
    CPlay* p = Get();
    if (!p)
        return NULL;
    DropSound(p);
    TRAPD(e, p->iPcm = CPcmAudio::NewL(*p, p->iFs));
    if (e != KErrNone)
        return SymErr(e);
    Py_INCREF(cb);
    p->iCb = cb;
    p->iPcm->Open(TPtrC((const TUint16*)path, len));
    return None();
}

static PyObject* DoClose(PyObject*, PyObject*)
{
    if (gPlay)
        DropSound(gPlay);
    return None();
}

static PyObject* DoPlay(PyObject*, PyObject*)
{
    if (gPlay && gPlay->iPcm)
        gPlay->iPcm->Play();
    return None();
}

static PyObject* DoPause(PyObject*, PyObject*)
{
    if (gPlay && gPlay->iPcm)
        gPlay->iPcm->Pause();
    return None();
}

static PyObject* DoSeek(PyObject*, PyObject* aArgs)
{
    int ms;
    if (!PyArg_ParseTuple(aArgs, "i", &ms))
        return NULL;
    if (gPlay && gPlay->iPcm)
        gPlay->iPcm->SetPositionMs(ms);
    return None();
}

static PyObject* DoVolume(PyObject*, PyObject* aArgs)
{
    int pm;
    if (!PyArg_ParseTuple(aArgs, "i", &pm))
        return NULL;
    if (gPlay && gPlay->iPcm)
        gPlay->iPcm->SetVolumePm(pm);
    return None();
}

static PyObject* DoLook(PyObject*, PyObject*)
{
    int pos = 0, len = 0;
    if (gPlay && gPlay->iPcm) {
        pos = gPlay->iPcm->PositionMs();
        len = gPlay->iPcm->DurationMs();
    }
    return Py_BuildValue("(ii)", pos, len);
}

static PyObject* DoKeys(PyObject*, PyObject* aArgs)
{
    PyObject* cb;
    if (!PyArg_ParseTuple(aArgs, "O", &cb))
        return NULL;
    CPlay* p = Get();
    if (!p)
        return NULL;
    PyObject* old = p->iKeyCb;
    p->iKeyCb = NULL;
    Py_XDECREF(old);
    if (cb == Py_None) {
        if (p->iKeys)
            p->iKeys->Stop();
        return None();
    }
    TInt e = KErrNone;
    if (!p->iKeys)
        TRAP(e, p->iKeys = CVolKeys::NewL(*p));
    if (e == KErrNone)
        e = p->iKeys->Start();
    if (e != KErrNone)
        return SymErr(e);
    Py_INCREF(cb);
    p->iKeyCb = cb;
    return None();
}

static PyObject* RecLook(CSoundRec* r)
{
    return Py_BuildValue("(iiiiiiii)", r->iState, r->iError, r->iBuffers, r->iBytes,
                         r->iCanRate, r->iCanEnc, r->iCanCh, r->iSize);
}

static PyObject* DoRecStart(PyObject*, PyObject* aArgs)
{
    Py_UNICODE* path;
    int len, codeLen, rate = 48000, stereo = 0;
    const char* code;
    if (!PyArg_ParseTuple(aArgs, "u#s#|ii", &path, &len, &code, &codeLen, &rate, &stereo))
        return NULL;
    if (codeLen != 4) {
        PyErr_SetString(PyExc_ValueError, "four letters expected");
        return NULL;
    }
    CPlay* p = Get();
    if (!p)
        return NULL;
    delete p->iRec;
    p->iRec = NULL;
    const TUint8* c = (const TUint8*)code;
    TUint cc = c[0] | (c[1] << 8) | (c[2] << 16) | ((TUint)c[3] << 24);
    TRAPD(e, p->iRec = CSoundRec::NewL(TPtrC((const TUint16*)path, len), cc, rate, stereo));
    if (e != KErrNone)
        return SymErr(e);
    return None();
}

static PyObject* DoRecLook(PyObject*, PyObject*)
{
    if (!gPlay || !gPlay->iRec)
        return SymErr(KErrNotReady);
    return RecLook(gPlay->iRec);
}

static PyObject* DoRecStop(PyObject*, PyObject*)
{
    if (!gPlay || !gPlay->iRec)
        return SymErr(KErrNotReady);
    CSoundRec* r = gPlay->iRec;
    r->Stop();
    PyObject* o = RecLook(r);
    gPlay->iRec = NULL;
    delete r;
    return o;
}

class TNoSound : public MDevSoundObserver
{
    void InitializeComplete(TInt) {}
    void ToneFinished(TInt) {}
    void BufferToBeFilled(CMMFBuffer*) {}
    void PlayError(TInt) {}
    void BufferToBeEmptied(CMMFBuffer*) {}
    void RecordError(TInt) {}
    void ConvertError(TInt) {}
    void DeviceMessage(TUid, const TDesC8&) {}
};

static void CodesL(TDes8& aOut)
{
    TNoSound obs;
    CMMFDevSound* ds = CMMFDevSound::NewL();
    CleanupStack::PushL(ds);
    ds->InitializeL(obs, EMMFStateRecording);
    RArray<TFourCC> l;
    CleanupClosePushL(l);
    TMMFPrioritySettings pr;
    pr.iState = EMMFStateRecording;
    ds->GetSupportedInputDataTypesL(l, pr);
    for (TInt i = 0; i < l.Count() && aOut.Length() + 4 <= aOut.MaxLength(); i++) {
        TUint v = l[i].FourCC();
        aOut.Append(TPtrC8((const TUint8*)&v, 4));
    }
    CleanupStack::PopAndDestroy(2);
}

static PyObject* DoRecCodes(PyObject*, PyObject*)
{
    TBuf8<256> b;
    TRAPD(e, CodesL(b));
    if (e != KErrNone)
        return SymErr(e);
    return Py_BuildValue("s#", b.Ptr(), b.Length());
}

static PyObject* DoNow(PyObject*, PyObject*)
{
    return Py_BuildValue("i", (int)(User::NTickCount() & 0x7fffffff));
}

static void StopThumb(CPlay* p)
{
    if (p->iThumb)
        p->iThumb->Stop();
    PyObject* old = p->iThumbCb;
    p->iThumbCb = NULL;
    Py_XDECREF(old);
}

static PyObject* DoThumb(PyObject*, PyObject* aArgs)
{
    Py_UNICODE* path;
    int len, side, turn, whole = 0;
    PyObject* cb;
    if (!PyArg_ParseTuple(aArgs, "u#iiO|i", &path, &len, &side, &turn, &cb, &whole))
        return NULL;
    CPlay* p = Get();
    if (!p)
        return NULL;
    StopThumb(p);
    TInt e = KErrNone;
    if (!p->iThumb)
        TRAP(e, p->iThumb = CThumb::NewL(*p, p->iFs));
    if (e == KErrNone)
        TRAP(e, p->iThumb->StartL(TPtrC((const TUint16*)path, len), side, turn, whole));
    if (e != KErrNone)
        return SymErr(e);
    Py_INCREF(cb);
    p->iThumbCb = cb;
    return None();
}

static PyObject* DoThumbStop(PyObject*, PyObject*)
{
    if (gPlay)
        StopThumb(gPlay);
    return None();
}

static PyObject* DoPaint(PyObject*, PyObject* aArgs)
{
    PyObject* img;
    if (!PyArg_ParseTuple(aArgs, "O", &img))
        return NULL;
    PyObject* f = PyObject_CallMethod(img, (char*)"_bitmapapi", NULL);
    if (!f)
        return NULL;
    TInt e = KErrArgument;
    if (PyCObject_Check(f) && gPlay && gPlay->iThumb)
        e = gPlay->iThumb->Paint(*(CFbsBitmap*)PyCObject_AsVoidPtr(f));
    Py_DECREF(f);
    if (e != KErrNone)
        return SymErr(e);
    return None();
}

static const PyMethodDef KMethods[] = {
    {"rec_start", (PyCFunction)DoRecStart, METH_VARARGS, NULL},
    {"rec_look", (PyCFunction)DoRecLook, METH_NOARGS, NULL},
    {"rec_stop", (PyCFunction)DoRecStop, METH_NOARGS, NULL},
    {"rec_codes", (PyCFunction)DoRecCodes, METH_NOARGS, NULL},
    {"now", (PyCFunction)DoNow, METH_NOARGS, NULL},
    {"thumb", (PyCFunction)DoThumb, METH_VARARGS, NULL},
    {"thumb_stop", (PyCFunction)DoThumbStop, METH_NOARGS, NULL},
    {"paint", (PyCFunction)DoPaint, METH_VARARGS, NULL},
    {"open", (PyCFunction)DoOpen, METH_VARARGS, NULL},
    {"close", (PyCFunction)DoClose, METH_NOARGS, NULL},
    {"play", (PyCFunction)DoPlay, METH_NOARGS, NULL},
    {"pause", (PyCFunction)DoPause, METH_NOARGS, NULL},
    {"seek", (PyCFunction)DoSeek, METH_VARARGS, NULL},
    {"volume", (PyCFunction)DoVolume, METH_VARARGS, NULL},
    {"look", (PyCFunction)DoLook, METH_NOARGS, NULL},
    {"keys", (PyCFunction)DoKeys, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

extern "C" {
DL_EXPORT(void) inittgplay(void)
{
    Py_InitModule("tgplay", (PyMethodDef*)KMethods);
}
}
