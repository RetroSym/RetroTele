/*
 * tgcall: live audio for RetroTele call experiments (Python for S60 1.4.5).
 *
 * Step 1 of Telegram calls: can the N79 record and play 16-bit PCM in small
 * chunks while Python keeps running? This module records from the
 * microphone (CMdaAudioInputStream) into a FIFO and plays it back
 * (CMdaAudioOutputStream) after a chosen delay: a loopback "echo test".
 *
 *   tgcall.start(sample_rate=16000, delay_ms=500, volume_percent=60)
 *   tgcall.stop()
 *   tgcall.stats() -> (state, recorded_bytes, played_bytes, record_buffers,
 *                      silence_frames, read_errors, write_errors, last_error,
 *                      first_record_ms, first_play_ms, fifo_bytes, max_level)
 *
 * Voice messages (0.29.0). The handles stop their work when Python drops them.
 *   job = tgcall.voice_start(encode, source, target)   Ogg Opus <-> WAV files
 *   tgcall.voice_poll(job) -> (running, result, permille, ms)
 *   rec = tgcall.rec_start(path, rate=16000)           microphone -> WAV
 *   tgcall.rec_stats(rec) -> (state, ms, peak, error)
 *   tgcall.rec_stop(rec) -> the same, once the file is complete
 *
 * The engine object lives in thread-local storage (Dll::Tls), so the DLL has
 * no writable static data. All callbacks run on Python's main thread through
 * its active scheduler (the same one appuifw and e32 use).
 */
#include "Python.h"
#include <e32base.h>
#include <e32std.h>
#include "loopback.h"
#if PY_VERSION_HEX < 0x02050000
#include <libc/sys/reent.h>
#else                               // Open C (kf_tgcall.pyd) cleans up a thread by itself
#define CloseSTDLIB()
#endif
#include "tgopus_bench.h"
#include "voicefile.h"
#include "voicerec.h"

/* ------------------------------------------------------------------ Opus */
/* Opus needs ~16-32 KB of stack (C99 arrays), more than the Python thread
   may have, so the benchmark runs on its own thread with 64 KB and the
   caller waits for it. */

struct TBench {
    TInt iSelfTest;
    TInt iRate, iComplexity, iBitrate, iFrames;
    TInt iEncUs, iDecUs, iRc;
    TInt iWallMs;
};

static TInt BenchThread(TAny* aArg)
{
    TBench* b = (TBench*)aArg;
    TTime t0;
    t0.HomeTime();
    int enc = 0, dec = 0;
    if (b->iSelfTest)
        b->iRc = tgopus_selftest();
    else
        b->iRc = tgopus_bench(b->iRate, b->iComplexity, b->iBitrate, b->iFrames, &enc, &dec);
    b->iEncUs = enc;
    b->iDecUs = dec;
    TTime t1;
    t1.HomeTime();
    b->iWallMs = (TInt)(t1.MicroSecondsFrom(t0).Int64() / 1000);
    CloseSTDLIB();
    return KErrNone;
}

static TInt RunBench(TBench& aBench)
{
    RThread t;
    TName name;
    name.Format(_L("tgopus%x"), User::NTickCount());
    TInt err = t.Create(name, BenchThread, 0x10000, NULL, &aBench);
    if (err != KErrNone)
        return err;
    TRequestStatus st;
    t.Logon(st);
    t.Resume();
    User::WaitForRequest(st);
    TInt reason = t.ExitReason();
    TExitType type = t.ExitType();
    t.Close();
    if (type == EExitPanic)
        return KErrDied;
    return reason;
}

/* ------------------------------------------------------------------ Python */

static CLoopback* Engine()
{
    return (CLoopback*)Dll::Tls();
}

static void StopEngine()
{
    CLoopback* e = Engine();
    if (e) {
        Dll::SetTls(NULL);
        delete e;
    }
}

extern "C" {

static PyObject* tg_start(PyObject* /*self*/, PyObject* args)
{
    int rate = 16000, delay = 500, volume = 60;
    if (!PyArg_ParseTuple(args, "|iii", &rate, &delay, &volume))
        return NULL;
    StopEngine();
    CLoopback* e = NULL;
    TRAPD(err, e = CLoopback::NewL(rate, delay, volume));
    if (err != KErrNone) {
        PyErr_SetString(PyExc_RuntimeError, "audio start failed");
        return NULL;
    }
    Dll::SetTls(e);
    Py_INCREF(Py_None);
    return Py_None;
}

static PyObject* tg_stop(PyObject* /*self*/, PyObject* /*args*/)
{
    CLoopback* e = Engine();
    if (e)
        e->Stop();
    StopEngine();
    Py_INCREF(Py_None);
    return Py_None;
}

static PyObject* tg_stats(PyObject* /*self*/, PyObject* /*args*/)
{
    CLoopback* e = Engine();
    if (!e) {
        Py_INCREF(Py_None);
        return Py_None;
    }
    PyObject* r = Py_BuildValue("(iiiiiiiiiiiiiii)", e->iState, e->iRecorded, e->iPlayed,
                         e->iRecordBuffers, e->iSilence, e->iReadErrors,
                         e->iWriteErrors, e->iLastError, e->iFirstRecordMs,
                         e->iFirstPlayMs, e->FifoBytes(), e->iMaxLevel,
                         e->iPeakIn, e->iPeakOut, e->iRouted);
    e->iPeakIn = 0;                  /* per-call (per-second) peaks */
    e->iPeakOut = 0;
    return r;
}

/* opus_bench(rate, complexity, bitrate, frames) ->
       (rc, enc_us_per_frame, dec_us_per_frame, wall_ms) */
static PyObject* tg_opus_bench(PyObject* /*self*/, PyObject* args)
{
    TBench b;
    Mem::FillZ(&b, sizeof(b));
    b.iRate = 16000; b.iComplexity = 0; b.iBitrate = 16000; b.iFrames = 200;
    if (!PyArg_ParseTuple(args, "|iiii", &b.iRate, &b.iComplexity, &b.iBitrate, &b.iFrames))
        return NULL;
    TInt err;
    Py_BEGIN_ALLOW_THREADS
    err = RunBench(b);
    Py_END_ALLOW_THREADS
    if (err != KErrNone)
        b.iRc = err;
    return Py_BuildValue("(iiii)", b.iRc, b.iEncUs, b.iDecUs, b.iWallMs);
}

/* opus_selftest() -> (rc, wall_ms): encode + decode 1 s and check the output */
static PyObject* tg_opus_selftest(PyObject* /*self*/, PyObject* /*args*/)
{
    TBench b;
    Mem::FillZ(&b, sizeof(b));
    b.iSelfTest = 1;
    TInt err;
    Py_BEGIN_ALLOW_THREADS
    err = RunBench(b);
    Py_END_ALLOW_THREADS
    if (err != KErrNone)
        b.iRc = err;
    return Py_BuildValue("(ii)", b.iRc, b.iWallMs);
}

/* A conversion on its own thread: Opus needs the 64 KB stack, and the thread
   has its own heap, so Python's is never shared. */
struct TVoiceJob {
    vf_job iJob;
    TInt iEncode;
    TInt iRc;
    char iFrom[256], iTo[256];
    RThread iThread;
};

static TInt VoiceThread(TAny* aArg)
{
    TVoiceJob* v = (TVoiceJob*)aArg;
    v->iRc = v->iEncode ? vf_encode(v->iFrom, v->iTo, &v->iJob)
                        : vf_decode(v->iFrom, v->iTo, &v->iJob);
    CloseSTDLIB();
    return KErrNone;
}

static void VoiceFree(void* aPtr)
{
    TVoiceJob* v = (TVoiceJob*)aPtr;
    v->iJob.cancel = 1;
    TRequestStatus st;
    v->iThread.Logon(st);
    User::WaitForRequest(st);        /* one 20 ms frame at most; also when it has ended */
    v->iThread.Close();
    delete v;
}

static PyObject* tg_voice_start(PyObject* /*self*/, PyObject* args)
{
    int encode, nf, nt;
    char *from, *to;
    if (!PyArg_ParseTuple(args, "is#s#", &encode, &from, &nf, &to, &nt))
        return NULL;
    if (nf > 255 || nt > 255) {
        PyErr_SetString(PyExc_ValueError, "path too long");
        return NULL;
    }
    TVoiceJob* v = new TVoiceJob;
    if (!v)
        return PyErr_NoMemory();
    Mem::FillZ(&v->iJob, sizeof(v->iJob));
    v->iEncode = encode;
    v->iRc = VF_ERR_CODEC;           /* stays when the thread dies */
    Mem::Copy(v->iFrom, from, nf); v->iFrom[nf] = 0;
    Mem::Copy(v->iTo, to, nt); v->iTo[nt] = 0;
    TName name;
    name.Format(_L("tgvoice%x"), User::NTickCount());
    TInt err = v->iThread.Create(name, VoiceThread, 0x10000, 0x4000, 0x100000, v);
    if (err != KErrNone) {
        delete v;
        return PyErr_Format(PyExc_RuntimeError, "voice thread %d", err);
    }
    v->iThread.SetPriority(EPriorityLess);
    v->iThread.Resume();
    PyObject* r = PyCObject_FromVoidPtr(v, VoiceFree);
    if (!r)
        VoiceFree(v);
    return r;
}

static void* Handle(PyObject* args)
{
    PyObject* o;
    if (!PyArg_ParseTuple(args, "O!", &PyCObject_Type, &o))
        return NULL;
    return PyCObject_AsVoidPtr(o);
}

static PyObject* tg_voice_poll(PyObject* /*self*/, PyObject* args)
{
    TVoiceJob* v = (TVoiceJob*)Handle(args);
    if (!v)
        return NULL;
    int running = v->iThread.ExitType() == EExitPending;
    return Py_BuildValue("(iiii)", running, v->iRc, v->iJob.permille, v->iJob.ms);
}

static void RecFree(void* aPtr)
{
    delete (CVoiceRec*)aPtr;
}

static PyObject* RecStats(CVoiceRec* aRec)
{
    PyObject* r = Py_BuildValue("(iiii)", aRec->iState, aRec->Ms(), aRec->iPeak, aRec->iError);
    aRec->iPeak = 0;
    return r;
}

static PyObject* tg_rec_start(PyObject* /*self*/, PyObject* args)
{
    PyObject* path;
    int rate = 16000;
    if (!PyArg_ParseTuple(args, "U|i", &path, &rate))
        return NULL;
    TPtrC file((TUint16*)PyUnicode_AS_UNICODE(path), PyUnicode_GET_SIZE(path));
    CVoiceRec* rec = NULL;
    TRAPD(err, rec = CVoiceRec::NewL(file, rate));
    if (err != KErrNone)
        return PyErr_Format(PyExc_RuntimeError, "record %d", err);
    PyObject* r = PyCObject_FromVoidPtr(rec, RecFree);
    if (!r)
        delete rec;
    return r;
}

static PyObject* tg_rec_stats(PyObject* /*self*/, PyObject* args)
{
    CVoiceRec* rec = (CVoiceRec*)Handle(args);
    return rec ? RecStats(rec) : NULL;
}

static PyObject* tg_rec_stop(PyObject* /*self*/, PyObject* args)
{
    CVoiceRec* rec = (CVoiceRec*)Handle(args);
    if (!rec)
        return NULL;
    rec->Stop();
    return RecStats(rec);
}

static const PyMethodDef tgcall_methods[] = {
    {"voice_start", (PyCFunction)tg_voice_start, METH_VARARGS, NULL},
    {"voice_poll", (PyCFunction)tg_voice_poll, METH_VARARGS, NULL},
    {"rec_start", (PyCFunction)tg_rec_start, METH_VARARGS, NULL},
    {"rec_stats", (PyCFunction)tg_rec_stats, METH_VARARGS, NULL},
    {"rec_stop", (PyCFunction)tg_rec_stop, METH_VARARGS, NULL},
    {"opus_bench", (PyCFunction)tg_opus_bench, METH_VARARGS, NULL},
    {"opus_selftest", (PyCFunction)tg_opus_selftest, METH_VARARGS, NULL},
    {"start", (PyCFunction)tg_start, METH_VARARGS, NULL},
    {"stop", (PyCFunction)tg_stop, METH_VARARGS, NULL},
    {"stats", (PyCFunction)tg_stats, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

DL_EXPORT(void) inittgcall(void)
{
    Py_InitModule("tgcall", (PyMethodDef*)tgcall_methods);
}

} /* extern "C" */
