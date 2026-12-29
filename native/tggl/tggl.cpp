/*
 * tggl: the screens of RetroTele drawn by the phone's graphics chip (OpenGL ES 2.0),
 * for Python for S60 2.0 on the Nokia 808. Phones without the chip library cannot import it.
 * While something moves, Python's own hook for profilers lets a frame through between two
 * function calls, so painting a row or reading a message does not stop the movement.
 *
 *   open(callback) -> (w, h)       a window over the app's canvas;
 *                                  callback(kind, x, y): 1 finger down, 2 drag, 3 up; 11, 12, 13
 *                                  the same for a second finger, where the phone tells them apart
 *   show(on)                       on: in front of the canvas, drawing; 0: hidden, idle
 *   fit(whole) -> (w, h)           the whole screen, as it is turned now, or the app's part of it;
 *                                  between lock() and unlock(), with new lists for the new size
 *   close()
 *   tex(image, kind[, x, y, w, h[, mask, mx, my]]) -> number
 *                                  a copy of (part of) an Image: kind 0 colours, 1 an "L"
 *                                  image as "how solid", 2 colours with an "L" mask
 *   memory() -> (KB, KB)           the chip's own memory in use: by all programs, by this one
 *   sticker(path) -> (number, w, h, pictures)   a file made by tgstick.exe; one with more pictures
 *                                  than one plays, over and over, wherever it shows
 *   free(number)
 *   group(x1, y1, x2, y2, alpha, terms)   what follows is cut to that box and moved:
 *                                  terms ((axis, var, factor), ...), axis 0 x, 1 y, 2 width, 3 alpha
 *   quad(tex, x, y, w, h, u, v, uw, vh, colour, alpha, radius)   tex -1: plain colour
 *   end(layer)                     the quads since the last end() are now that layer
 *   order(layers)                  which layers show, from the back
 *   move(layer, alpha, terms)      moves a whole layer
 *   lock() unlock()                changes in between reach the screen together
 *   set(var, value)  get(var)  shift(var, by)  moving(var)
 *   anim(var, to, ms[, kind])      1 slowing down, 3 even speed
 *   fling(var, speed, low, high)   px per second;  bounds(var, low, high) changes them
 *   quad: tex -2 is a round hole to the clip behind the window, -3 a ring (radius: how thick)
 *                                  as long as the part of the clip that has played
 *   clip_open(path, callback)      callback(what, error, ms): 0 open, 1 first picture, 2 ended
 *   clip_play() clip_pause() clip_volume(0..100) clip_seek(ms) clip_close()   clip_look() -> (ms, length)
 *   stats() -> (frames, ms, longest gap, gaps over 25 ms, bytes, textures, error,
 *                                  longest call meanwhile, its ms)
 */
#include "Python.h"
#include "frameobject.h"
#include "draw.h"
#include "clip.h"
#include <coecntrl.h>
#include <coemain.h>
#include <eikenv.h>
#include <eikappui.h>

static PyObject* None()
{
    Py_INCREF(Py_None);
    return Py_None;
}

static PyObject* SymErr(TInt aErr)
{
    PyErr_Format(PyExc_RuntimeError, "graphics error %d", aErr);
    return NULL;
}

class CGlWin : public CCoeControl, public MHole, public MClipObserver
{
public:
    void ConstructL(PyObject* aCb)
    {
        CEikAppUi* ui = CEikonEnv::Static() ? CEikonEnv::Static()->EikAppUi() : NULL;
        if (!ui)
            User::Leave(KErrNotReady);
        CreateWindowL();
        Window().SetRequiredDisplayMode(EColor16MU);
        SetRect(ui->ClientRect());
        MakeVisible(EFalse);
        TwoFingers();
        ActivateL();
        iDraw = CDraw::NewL(Window(), Size());
        Py_INCREF(aCb);
        iCb = aCb;
    }
    ~CGlWin()
    {
        CloseClip();
        delete iDraw;
        Py_XDECREF(iCb);
        iWs.Close();
    }
    // RWindowBase::EnableAdvancedPointers, Symbian^3 only like the next one; must come before
    // the window is activated. Without it there is one finger.
    void TwoFingers()
    {
        if (iWs.Load(_L("ws32.dll")) != KErrNone)
            return;
        typedef void (*TEnable)(RWindowBase*);
        TEnable f = (TEnable)iWs.Lookup(609);
        if (f && iWs.Lookup(650))
            f(&Window());
    }
    // Which finger: TAdvancedPointerEvent keeps its number behind the fields of TPointerEvent.
    static TInt Finger(const TPointerEvent& aEvent)
    {
        const TUint KAdvanced = 0x10000000;             // EModifierAdvancedPointerEvent
        if (!(aEvent.iModifiers & KAdvanced))
            return 0;
        return ((const TUint8*)&aEvent)[sizeof(TPointerEvent) + 4];
    }
    // The alpha of this window lets what is behind it show. RWindowBase::SetSurfaceTransparency
    // is Symbian^3: the 3.2 SDK's ws32.lib has no name for it.
    void SeeThroughL(TBool aOn)
    {
        if (!iWs.Handle())
            User::LeaveIfError(iWs.Load(_L("ws32.dll")));
        typedef void (*TSeeThrough)(RWindowBase*, TBool);
        TSeeThrough f = (TSeeThrough)iWs.Lookup(650);
        if (!f)
            User::Leave(KErrNotSupported);
        f(&Window(), aOn);
    }
    void OpenClipL(const TDesC& aPath, PyObject* aCb)
    {
        CloseClip();
        SeeThroughL(ETrue);
        iClip = CClip::NewL(aPath, *this);
        Py_INCREF(aCb);
        iClipCb = aCb;
        iDraw->SetVar(KClipVar, 0);
        iDraw->Watch(this);
    }
    void CloseClip()
    {
        if (iDraw)
            iDraw->Watch(NULL);
        if (iClip) {
            delete iClip;
            iClip = NULL;
            TRAP_IGNORE(SeeThroughL(EFalse));
        }
        PyObject* cb = iClipCb;
        iClipCb = NULL;
        Py_XDECREF(cb);
    }
    void HoleAt(const TRect& aRect)
    {
        TRect r(aRect);
        r.Move(Position());
        if (iClip)
            iClip->Place(r);
    }
    void ClipEvent(TInt aWhat, TInt aErr, TInt aMs)
    {
        TInt len = iClip ? iClip->LengthMs() : 0;
        if (len > 0 && (aWhat == 1 || aWhat == 3))
            iDraw->SetVar(KClipVar, Min(1.0f, (TReal32)aMs / len));
        if (aWhat == 3 || !iClipCb)
            return;
        PyGILState_STATE s = PyGILState_Ensure();
        PyObject* cb = iClipCb;
        Py_INCREF(cb);
        PyObject* r = PyObject_CallFunction(cb, (char*)"iii", aWhat, aErr, aMs);
        if (!r)
            PyErr_Print();
        Py_XDECREF(r);
        Py_DECREF(cb);
        PyGILState_Release(s);
    }
    void HandlePointerEventL(const TPointerEvent& aEvent)
    {
        TInt k = aEvent.iType == TPointerEvent::EButton1Down ? 1 : aEvent.iType == TPointerEvent::EDrag ? 2 :
                 aEvent.iType == TPointerEvent::EButton1Up ? 3 : 0;
        if (!k)
            return;
        TInt n = Finger(aEvent);
        if (k == 1 && iFirst < 0)
            iFirst = n;
        TBool second = n != iFirst;
        if (k == 3 && !second)
            iFirst = -1;
        if (second)
            k += 10;
        if (k == 1) {
            Window().SetPointerGrab(ETrue);
            Window().PointerFilter(EPointerFilterDrag, 0);
        }
        PyGILState_STATE s = PyGILState_Ensure();
        PyObject* cb = iCb;
        Py_INCREF(cb);
        PyObject* r = PyObject_CallFunction(cb, (char*)"iii", k, aEvent.iPosition.iX, aEvent.iPosition.iY);
        if (!r)
            PyErr_Print();
        Py_XDECREF(r);
        Py_DECREF(cb);
        PyGILState_Release(s);
    }
    void Show(TBool aOn)
    {
        MakeVisible(aOn);
        if (iClip && !aOn)
            iClip->MakeVisible(EFalse);         // it would cover the canvas
        if (aOn)
            Window().SetOrdinalPosition(0);     // a new canvas opens in front of it
    }
    TInt Fit(TBool aWhole)
    {
        TRect r = aWhole ? TRect(iCoeEnv->ScreenDevice()->SizeInPixels()) : CEikonEnv::Static()->EikAppUi()->ClientRect();
        if (r == Rect() && Position() == r.iTl)
            return KErrNone;
        SetRect(r);
        Window().SetOrdinalPosition(0);
        return iDraw->Resize(Window(), Size());
    }
    CGlWin() : iFirst(-1) {}
    CDraw* iDraw;
    CClip* iClip;
private:
    void Draw(const TRect&) const {}
    PyObject* iCb;
    PyObject* iClipCb;
    RLibrary iWs;
    TInt iFirst;                // the finger that came first, -1: none
};

static CGlWin* gWin = NULL;

// the longest call while something moved, for stats(): nothing can be drawn during one
static char gLong[48];
static TInt gLongMs = 0;
static TUint32 gSeen = 0;

static int Between(PyObject*, PyFrameObject* aFrame, int, PyObject* aArg)
{
    if (!gWin)
        return 0;
    CDraw* d = gWin->iDraw;
    if (d->Busy()) {
        TInt ms = CDraw::Ms() - gSeen;
        if (gSeen && ms > gLongMs) {
            gLongMs = ms;
            const char* c = aArg && PyCFunction_Check(aArg) ? ((PyCFunctionObject*)aArg)->m_ml->ml_name : "";
            PyOS_snprintf(gLong, sizeof(gLong), "%.20s %.20s", PyString_AsString(aFrame->f_code->co_name), c);
        }
        d->Pump();
        gSeen = CDraw::Ms();
    } else {
        gSeen = 0;
        d->Pump();
    }
    return 0;
}

static CDraw* D()
{
    if (!gWin)
        SymErr(KErrNotReady);
    return gWin ? gWin->iDraw : NULL;
}

#define DRAW CDraw* d = D(); if (!d) return NULL

static PyObject* DoOpen(PyObject*, PyObject* aArgs)
{
    PyObject* cb;
    if (!PyArg_ParseTuple(aArgs, "O", &cb))
        return NULL;
    if (gWin)
        return SymErr(KErrAlreadyExists);
    CGlWin* w = new CGlWin;
    if (!w)
        return SymErr(KErrNoMemory);
    TRAPD(e, w->ConstructL(cb));
    if (e != KErrNone) {
        delete w;
        return SymErr(e);
    }
    gWin = w;
    PyEval_SetProfile(Between, NULL);
    return Py_BuildValue("(ii)", w->Size().iWidth, w->Size().iHeight);
}

static PyObject* DoClose(PyObject*, PyObject*)
{
    PyEval_SetProfile(NULL, NULL);
    delete gWin;
    gWin = NULL;
    return None();
}

static PyObject* DoShow(PyObject*, PyObject* aArgs)
{
    int on;
    if (!PyArg_ParseTuple(aArgs, "i", &on))
        return NULL;
    DRAW;
    gWin->Show(on);
    d->Pause(!on);
    return None();
}

static PyObject* DoFit(PyObject*, PyObject* aArgs)
{
    int on;
    if (!PyArg_ParseTuple(aArgs, "i", &on))
        return NULL;
    DRAW;
    TInt e = gWin->Fit(on);
    return e ? SymErr(e) : Py_BuildValue("(ii)", gWin->Size().iWidth, gWin->Size().iHeight);
}

static PyObject* DoPause(PyObject*, PyObject* aArgs)
{
    int on;
    if (!PyArg_ParseTuple(aArgs, "i", &on))
        return NULL;
    DRAW;
    d->Pause(on);
    return None();
}

// the picture inside a graphics.Image; NULL with the error set
static CFbsBitmap* Bitmap(PyObject* aImage)
{
    PyObject* f = PyObject_CallMethod(aImage, (char*)"_bitmapapi", NULL);
    if (!f)
        return NULL;
    CFbsBitmap* b = PyCObject_Check(f) ? (CFbsBitmap*)PyCObject_AsVoidPtr(f) : NULL;
    Py_DECREF(f);           // the Image keeps it
    if (!b)
        SymErr(KErrArgument);
    return b;
}

static PyObject* DoTex(PyObject*, PyObject* aArgs)
{
    PyObject* img;
    PyObject* mask = NULL;
    int kind, x = 0, y = 0, w = 0, h = 0, mx = 0, my = 0;
    if (!PyArg_ParseTuple(aArgs, "Oi|iiiiOii", &img, &kind, &x, &y, &w, &h, &mask, &mx, &my))
        return NULL;
    DRAW;
    CFbsBitmap* b = Bitmap(img);
    if (!b)
        return NULL;
    CFbsBitmap* m = NULL;
    if (kind == ETexRgba) {
        if (!mask)
            return SymErr(KErrArgument);
        m = Bitmap(mask);
        if (!m)
            return NULL;
    }
    if (!w)
        w = b->SizeInPixels().iWidth - x;
    if (!h)
        h = b->SizeInPixels().iHeight - y;
    TInt n = d->Texture(*b, TRect(TPoint(x, y), TSize(w, h)), kind, m, TPoint(mx, my));
    return n < 0 ? SymErr(n) : Py_BuildValue("i", n);
}

static PyObject* DoSticker(PyObject*, PyObject* aArgs)
{
    PyObject* path;
    if (!PyArg_ParseTuple(aArgs, "U", &path))
        return NULL;
    DRAW;
    TPtrC p((const TUint16*)PyUnicode_AsUnicode(path), PyUnicode_GetSize(path));
    CStk* s = NULL;
    TRAPD(e, s = CStk::NewL(CCoeEnv::Static()->FsSession(), p));
    if (e)
        return SymErr(e);
    TInt w = s->iW, h = s->iH, n = s->iFrames, t = d->Sticker(s);
    if (t < 0 || n == 1)
        delete s;
    return t < 0 ? SymErr(t) : Py_BuildValue("(iiii)", t, w, h, n);
}

static PyObject* DoFree(PyObject*, PyObject* aArgs)
{
    int n;
    if (!PyArg_ParseTuple(aArgs, "i", &n))
        return NULL;
    if (gWin)
        gWin->iDraw->Free(n);
    return None();
}

static bool Move(PyObject* aTerms, float aAlpha, TMove& aOut)
{
    aOut.iAlpha = aAlpha;
    aOut.iN = 0;
    int n = PyTuple_Check(aTerms) ? PyTuple_Size(aTerms) : -1;
    if (n < 0 || n > KTerms) {
        SymErr(KErrArgument);
        return false;
    }
    for (int i = 0; i < n; i++) {
        TTerm& t = aOut.iTerm[i];
        if (!PyArg_ParseTuple(PyTuple_GetItem(aTerms, i), "iif", &t.iAxis, &t.iVar, &t.iK))
            return false;
        if (t.iVar < 0 || t.iVar >= KVars) {
            SymErr(KErrArgument);
            return false;
        }
    }
    aOut.iN = n;
    return true;
}

static PyObject* DoGroup(PyObject*, PyObject* aArgs)
{
    TGroup g;
    float a;
    PyObject* t;
    if (!PyArg_ParseTuple(aArgs, "fffffO", &g.iClip[0], &g.iClip[1], &g.iClip[2], &g.iClip[3], &a, &t) ||
        !Move(t, a, g.iMove))
        return NULL;
    DRAW;
    TInt e = d->Group(g);
    return e ? SymErr(e) : None();
}

static PyObject* DoQuad(PyObject*, PyObject* aArgs)
{
    TQuad q;
    int c;
    if (!PyArg_ParseTuple(aArgs, "iffffffffiff", &q.iTex, &q.iX, &q.iY, &q.iW, &q.iH, &q.iU, &q.iV,
                          &q.iUw, &q.iVh, &c, &q.iAlpha, &q.iR))
        return NULL;
    if (q.iTex >= KSlots)
        return SymErr(KErrArgument);
    q.iRgb = c;
    DRAW;
    TInt e = d->Quad(q);
    return e ? SymErr(e) : None();
}

static PyObject* DoBegin(PyObject*, PyObject*)
{
    DRAW;
    d->Begin();
    return None();
}

static PyObject* DoEnd(PyObject*, PyObject* aArgs)
{
    int l;
    if (!PyArg_ParseTuple(aArgs, "i", &l))
        return NULL;
    if (l < 0 || l >= KLayers)
        return SymErr(KErrArgument);
    DRAW;
    d->End(l);
    return None();
}

static PyObject* DoOrder(PyObject*, PyObject* aArgs)
{
    PyObject* t;
    if (!PyArg_ParseTuple(aArgs, "O!", &PyTuple_Type, &t))
        return NULL;
    TInt l[KLayers];
    int n = PyTuple_Size(t);
    if (n > KLayers)
        return SymErr(KErrArgument);
    for (int i = 0; i < n; i++) {
        l[i] = PyInt_AsLong(PyTuple_GetItem(t, i));
        if (l[i] < 0 || l[i] >= KLayers)
            return SymErr(KErrArgument);
    }
    DRAW;
    d->Order(l, n);
    return None();
}

static PyObject* DoMove(PyObject*, PyObject* aArgs)
{
    int l;
    float a;
    PyObject* t;
    TMove m;
    if (!PyArg_ParseTuple(aArgs, "ifO", &l, &a, &t) || !Move(t, a, m))
        return NULL;
    if (l < 0 || l >= KLayers)
        return SymErr(KErrArgument);
    DRAW;
    d->LayerMove(l, m);
    return None();
}

static PyObject* DoLock(PyObject*, PyObject*)
{
    DRAW;
    d->Hold(ETrue);
    return None();
}

static PyObject* DoUnlock(PyObject*, PyObject*)
{
    DRAW;
    d->Hold(EFalse);
    return None();
}

enum { ESet, EShift, EAnim, EFling, EBounds, EGet, EMoving };

static PyObject* Var(int aWhat, PyObject* aArgs)
{
    int v, kind = 1;
    float a = 0, b = 0, c = 0;
    int ok = aWhat == ESet || aWhat == EShift ? PyArg_ParseTuple(aArgs, "if", &v, &a) :
             aWhat == EAnim ? PyArg_ParseTuple(aArgs, "iff|i", &v, &a, &b, &kind) :
             aWhat == EBounds ? PyArg_ParseTuple(aArgs, "iff", &v, &a, &b) :
             aWhat == EFling ? PyArg_ParseTuple(aArgs, "ifff", &v, &a, &b, &c) :
             PyArg_ParseTuple(aArgs, "i", &v);
    if (!ok)
        return NULL;
    if (v < 0 || v >= KVars || (kind != 1 && kind != 3))
        return SymErr(KErrArgument);
    DRAW;
    float r = 0;
    if (aWhat == ESet) d->SetVar(v, a);
    else if (aWhat == EShift) d->Shift(v, a);
    else if (aWhat == EAnim) d->Anim(v, a, (TInt)b, kind);
    else if (aWhat == EFling) d->Fling(v, a, b, c);
    else if (aWhat == EBounds) d->Bounds(v, a, b);
    else if (aWhat == EGet) r = d->Now(v);
    else r = d->Moving(v);
    if (aWhat == EGet)
        return Py_BuildValue("f", r);
    if (aWhat == EMoving)
        return Py_BuildValue("i", (int)r);
    return None();
}

static PyObject* DoSet(PyObject*, PyObject* a) { return Var(ESet, a); }
static PyObject* DoShift(PyObject*, PyObject* a) { return Var(EShift, a); }
static PyObject* DoAnim(PyObject*, PyObject* a) { return Var(EAnim, a); }
static PyObject* DoFling(PyObject*, PyObject* a) { return Var(EFling, a); }
static PyObject* DoBounds(PyObject*, PyObject* a) { return Var(EBounds, a); }
static PyObject* DoGet(PyObject*, PyObject* a) { return Var(EGet, a); }
static PyObject* DoMoving(PyObject*, PyObject* a) { return Var(EMoving, a); }

static PyObject* DoStats(PyObject*, PyObject*)
{
    DRAW;
    TStats s;
    d->Stats(s);
    PyObject* r = Py_BuildValue("(iiiiiiisi)", s.iFrames, s.iBusyMs, s.iWorst, s.iSlow, s.iBytes, s.iTextures, s.iError,
                                gLong, gLongMs);
    gLongMs = 0;
    gLong[0] = 0;
    return r;
}

static PyObject* DoMemory(PyObject*, PyObject*)
{
    DRAW;
    TInt used, own;
    d->Memory(used, own);
    return Py_BuildValue("(ii)", used, own);
}

static PyObject* DoClipOpen(PyObject*, PyObject* aArgs)
{
    PyObject* path;
    PyObject* cb;
    if (!PyArg_ParseTuple(aArgs, "UO", &path, &cb))
        return NULL;
    DRAW;
    TPtrC p((const TUint16*)PyUnicode_AS_UNICODE(path), PyUnicode_GET_SIZE(path));
    TRAPD(e, gWin->OpenClipL(p, cb));
    if (e != KErrNone) {
        gWin->CloseClip();
        return SymErr(e);
    }
    return None();
}

static PyObject* DoClipClose(PyObject*, PyObject*)
{
    if (gWin)
        gWin->CloseClip();
    return None();
}

#define CLIP CClip* c = gWin ? gWin->iClip : NULL; if (!c) return SymErr(KErrNotReady)

static PyObject* DoClipPlay(PyObject*, PyObject*)
{
    CLIP;
    c->Play();
    return None();
}

static PyObject* DoClipPause(PyObject*, PyObject*)
{
    CLIP;
    c->Pause();
    return None();
}

static PyObject* DoClipVolume(PyObject*, PyObject* aArgs)
{
    int v;
    if (!PyArg_ParseTuple(aArgs, "i", &v))
        return NULL;
    CLIP;
    c->Volume(v);
    return None();
}

static PyObject* DoClipSeek(PyObject*, PyObject* aArgs)
{
    int ms;
    if (!PyArg_ParseTuple(aArgs, "i", &ms))
        return NULL;
    CLIP;
    c->Seek(ms);
    return None();
}

static PyObject* DoClipLook(PyObject*, PyObject*)
{
    CLIP;
    return Py_BuildValue("(ii)", c->PosMs(), c->LengthMs());
}

static const PyMethodDef KMethods[] = {
    {"clip_open", (PyCFunction)DoClipOpen, METH_VARARGS, NULL},
    {"clip_close", (PyCFunction)DoClipClose, METH_NOARGS, NULL},
    {"memory", (PyCFunction)DoMemory, METH_NOARGS, NULL},
    {"clip_play", (PyCFunction)DoClipPlay, METH_NOARGS, NULL},
    {"clip_pause", (PyCFunction)DoClipPause, METH_NOARGS, NULL},
    {"clip_volume", (PyCFunction)DoClipVolume, METH_VARARGS, NULL},
    {"clip_seek", (PyCFunction)DoClipSeek, METH_VARARGS, NULL},
    {"clip_look", (PyCFunction)DoClipLook, METH_NOARGS, NULL},
    {"open", (PyCFunction)DoOpen, METH_VARARGS, NULL},
    {"close", (PyCFunction)DoClose, METH_NOARGS, NULL},
    {"show", (PyCFunction)DoShow, METH_VARARGS, NULL},
    {"fit", (PyCFunction)DoFit, METH_VARARGS, NULL},
    {"pause", (PyCFunction)DoPause, METH_VARARGS, NULL},
    {"tex", (PyCFunction)DoTex, METH_VARARGS, NULL},
    {"sticker", (PyCFunction)DoSticker, METH_VARARGS, NULL},
    {"free", (PyCFunction)DoFree, METH_VARARGS, NULL},
    {"group", (PyCFunction)DoGroup, METH_VARARGS, NULL},
    {"quad", (PyCFunction)DoQuad, METH_VARARGS, NULL},
    {"begin", (PyCFunction)DoBegin, METH_NOARGS, NULL},
    {"end", (PyCFunction)DoEnd, METH_VARARGS, NULL},
    {"order", (PyCFunction)DoOrder, METH_VARARGS, NULL},
    {"move", (PyCFunction)DoMove, METH_VARARGS, NULL},
    {"lock", (PyCFunction)DoLock, METH_NOARGS, NULL},
    {"unlock", (PyCFunction)DoUnlock, METH_NOARGS, NULL},
    {"set", (PyCFunction)DoSet, METH_VARARGS, NULL},
    {"shift", (PyCFunction)DoShift, METH_VARARGS, NULL},
    {"anim", (PyCFunction)DoAnim, METH_VARARGS, NULL},
    {"fling", (PyCFunction)DoFling, METH_VARARGS, NULL},
    {"bounds", (PyCFunction)DoBounds, METH_VARARGS, NULL},
    {"get", (PyCFunction)DoGet, METH_VARARGS, NULL},
    {"moving", (PyCFunction)DoMoving, METH_VARARGS, NULL},
    {"stats", (PyCFunction)DoStats, METH_NOARGS, NULL},
    {NULL, NULL, 0, NULL}
};

extern "C" {
DL_EXPORT(void) inittggl(void)
{
    Py_InitModule("tggl", (PyMethodDef*)KMethods);
}
}
