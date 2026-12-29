/*
 * tgbox.pyd: a system text editor (T9, pencil key, QWERTY) in a small window over the
 * chat's message bar, so the chat stays visible while typing. appuifw.Text can only fill
 * the whole app body.
 *
 *   open(text[, paper, ink])               -> box; colours are 0xRRGGBB
 *   poll(box, left, bottom, width, line_h) -> (lines, send): places the box (canvas pixels,
 *                     at most 3 lines, grows upwards); send is 1 once after the centre key
 *   right_key(text)                        -> the label of the app's right softkey
 *   get(box) -> text     add(box, text) at the cursor     close(box): box is invalid afterwards
 *
 * Paragraphs are separated by U+2029. Errors raise RuntimeError(<Symbian error>).
 */
#include <e32std.h>
#include <coecntrl.h>
#include <eikenv.h>
#include <eikappui.h>
#include <eikedwin.h>
#include <eikon.hrh>
#include <eikbtgpc.h>
#include <eikaufty.h>
#include <avkon.hrh>
#include <frmtlay.h>
#include <txtfrmat.h>
#include <gdi.h>
#include <w32std.h>
#include "Python.h"

const TInt KMaxLines = 3;
const TInt KTextLimit = 4096;      // Telegram's limit for one message
const TInt KFontPixels = 15;       // tgui.FONTS["text"]
const TInt KLinePixels = 19;

class CBox : public CCoeControl
{
public:
    void ConstructL(CEikAppUi* aUi, const TDesC& aText, TRgb aPaper, TRgb aInk);
    ~CBox();
    TInt PlaceL(TInt aLeft, TInt aBottom, TInt aWidth, TInt aLineH);
    TKeyResponse OfferKeyEventL(const TKeyEvent& aKey, TEventCode aType);
    TInt CountComponentControls() const { return iEdwin ? 1 : 0; }
    CCoeControl* ComponentControl(TInt) const { return iEdwin; }
    CEikEdwin* iEdwin;
    TInt iSend;
private:
    void FocusChanged(TDrawNow aDraw) { if (iEdwin) iEdwin->SetFocus(IsFocused(), aDraw); }
    void Draw(const TRect&) const;
    CEikAppUi* iUi;
    TBool iStacked;
    TRgb iPaper;
};

void CBox::ConstructL(CEikAppUi* aUi, const TDesC& aText, TRgb aPaper, TRgb aInk)
{
    iPaper = aPaper;
    iUi = aUi;
    CreateWindowL();
    SetMopParent(aUi);              // without it the pencil key finds no menu bar
    iEdwin = new (ELeave) CEikEdwin;
    iEdwin->SetContainerWindowL(*this);
    iEdwin->SetMopParent(this);
    iEdwin->ConstructL(EEikEdwinNoHorizScrolling | EEikEdwinNoAutoSelection |
                       EEikEdwinInclusiveSizeFixed, 0, KTextLimit, KMaxLines);
    iEdwin->SetBackgroundColorL(iPaper);
    iEdwin->SetAknEditorAllowedInputModes(EAknEditorAllInputModes);
    iEdwin->SetAknEditorCase(EAknEditorTextCase);

    CGraphicsDevice* dev = iCoeEnv->ScreenDevice();
    TCharFormat cf;
    TCharFormatMask cm;
    cf.iFontSpec = CEikonEnv::Static()->NormalFont()->FontSpecInTwips();
    cf.iFontSpec.iHeight = dev->VerticalPixelsToTwips(KFontPixels);
    cf.iFontSpec.iFontStyle.SetStrokeWeight(EStrokeWeightNormal);
    cf.iFontPresentation.iTextColor = aInk;
    cm.SetAttrib(EAttFontHeight);
    cm.SetAttrib(EAttFontStrokeWeight);
    cm.SetAttrib(EAttColor);
    CCharFormatLayer* cl = CCharFormatLayer::NewL(cf, cm);
    iEdwin->SetCharFormatLayer(cl);         // takes ownership
    CParaFormat* pf = CParaFormat::NewLC();
    TParaFormatMask pm;
    pf->iLineSpacingControl = CParaFormat::ELineSpacingExactlyInTwips;
    pf->iLineSpacingInTwips = dev->VerticalPixelsToTwips(KLinePixels);
    pm.SetAttrib(EAttLineSpacing);
    pm.SetAttrib(EAttLineSpacingControl);
    CParaFormatLayer* pl = CParaFormatLayer::NewL(pf, pm);
    CleanupStack::PopAndDestroy(pf);
    iEdwin->SetParaFormatLayer(pl);         // takes ownership

    iEdwin->SetTextL(&aText);
    SetExtent(TPoint(0, 0), TSize(1, 1));   // PlaceL gives the real place
}

CBox::~CBox()
{
    if (iStacked) iUi->RemoveFromStack(this);
    delete iEdwin;
}

void CBox::Draw(const TRect&) const
{
    CWindowGc& gc = SystemGc();
    gc.SetPenStyle(CGraphicsContext::ENullPen);
    gc.SetBrushStyle(CGraphicsContext::ESolidBrush);
    gc.SetBrushColor(iPaper);
    gc.DrawRect(Rect());
}

// The editor always has the height of KMaxLines and the window shows its first lines, so a
// text of up to KMaxLines lines never scrolls when the window grows.
TInt CBox::PlaceL(TInt aLeft, TInt aBottom, TInt aWidth, TInt aLineH)
{
    TRect ed(TPoint(0, 0), TSize(aWidth, aLineH * KMaxLines));
    if (iEdwin->Rect() != ed) {
        iEdwin->SetRect(ed);
        iEdwin->SetCursorPosL(iEdwin->TextLength(), EFalse);
    }
    TInt n = iEdwin->TextLayout()->NumFormattedLines();
    n = Max(1, Min(n, KMaxLines));
    TPoint org = iUi->ClientRect().iTl;     // the canvas starts at the client area
    TRect r(org + TPoint(aLeft, aBottom - n * aLineH), TSize(aWidth, n * aLineH));
    if (TRect(PositionRelativeToScreen(), Size()) != r) SetRect(r);
    if (!iStacked) {
        ActivateL();
        iUi->AddToStackL(this);
        iStacked = ETrue;
        DrawNow();
    }
    return n;
}

TKeyResponse CBox::OfferKeyEventL(const TKeyEvent& aKey, TEventCode aType)
{
    if (aType == EEventKey && aKey.iCode == EKeyDevice3) {      // centre key
        iSend = 1;
        return EKeyWasConsumed;
    }
    return iEdwin->OfferKeyEventL(aKey, aType);
}

static PyObject* Fail(TInt aErr)
{
    PyObject* v = Py_BuildValue("i", aErr);
    PyErr_SetObject(PyExc_RuntimeError, v);
    Py_XDECREF(v);
    return NULL;
}

static PyObject* None()
{
    Py_INCREF(Py_None);
    return Py_None;
}

static CBox* NewBoxL(const TDesC& aText, TRgb aPaper, TRgb aInk)
{
    CEikonEnv* env = CEikonEnv::Static();
    if (!env || !env->EikAppUi()) User::Leave(KErrNotReady);
    CBox* b = new (ELeave) CBox;
    CleanupStack::PushL(b);
    b->ConstructL(env->EikAppUi(), aText, aPaper, aInk);
    CleanupStack::Pop(b);
    return b;
}

static void AddL(CEikEdwin* aEd, const TDesC& aText)
{
    TInt pos = aEd->CursorPos();
    aEd->Text()->InsertL(pos, aText);
    aEd->HandleTextChangedL();
    aEd->SetCursorPosL(pos + aText.Length(), EFalse);
}

static TRgb Rgb(int c)            // TRgb's own one-number form is 0xBBGGRR
{
    return TRgb((c >> 16) & 255, (c >> 8) & 255, c & 255);
}

static PyObject* tb_open(PyObject* /*self*/, PyObject* args)
{
    Py_UNICODE* s;
    int n, paper = 0xFFFFFF, ink = 0x101418;
    if (!PyArg_ParseTuple(args, "u#|ii", &s, &n, &paper, &ink)) return NULL;
    CBox* b = NULL;
    TPtrC text((const TUint16*)s, n);
    TRAPD(err, b = NewBoxL(text, Rgb(paper), Rgb(ink)));
    if (err) return Fail(err);
    PyObject* o = PyCObject_FromVoidPtr(b, NULL);
    if (!o) delete b;
    return o;
}

static CBox* Box(PyObject* aObj)
{
    return (CBox*)PyCObject_AsVoidPtr(aObj);        // sets TypeError when it is something else
}

static PyObject* tb_poll(PyObject* /*self*/, PyObject* args)
{
    PyObject* o;
    int left, bottom, width, lineh;
    if (!PyArg_ParseTuple(args, "Oiiii", &o, &left, &bottom, &width, &lineh)) return NULL;
    CBox* b = Box(o);
    if (!b) return NULL;
    TInt n = 1;
    TRAPD(err, n = b->PlaceL(left, bottom, width, lineh));
    if (err) return Fail(err);
    TInt send = b->iSend;
    b->iSend = 0;
    return Py_BuildValue("(ii)", n, send);
}

static PyObject* tb_get(PyObject* /*self*/, PyObject* args)
{
    PyObject* o;
    if (!PyArg_ParseTuple(args, "O", &o)) return NULL;
    CBox* b = Box(o);
    if (!b) return NULL;
    HBufC* t = NULL;
    TRAPD(err, t = b->iEdwin->GetTextInHBufL());    // NULL when empty
    if (err) return Fail(err);
    PyObject* r = Py_BuildValue("u#", t ? t->Ptr() : (const TUint16*)L"", t ? t->Length() : 0);
    delete t;
    return r;
}

static PyObject* tb_add(PyObject* /*self*/, PyObject* args)
{
    PyObject* o;
    Py_UNICODE* s;
    int n;
    if (!PyArg_ParseTuple(args, "Ou#", &o, &s, &n)) return NULL;
    CBox* b = Box(o);
    if (!b) return NULL;
    TPtrC text((const TUint16*)s, Min(n, KTextLimit - b->iEdwin->TextLength()));
    TRAPD(err, AddL(b->iEdwin, text));
    if (err) return Fail(err);
    return None();
}

static PyObject* tb_close(PyObject* /*self*/, PyObject* args)
{
    PyObject* o;
    if (!PyArg_ParseTuple(args, "O", &o)) return NULL;
    CBox* b = Box(o);
    if (!b) return NULL;
    delete b;
    return None();
}

// The app's own softkeys (popups bring their own on top). The command stays the one that
// appuifw turns into exit_key_handler, only the text changes.
static void RightKeyL(const TDesC& aText)
{
    CEikonEnv* env = CEikonEnv::Static();
    if (!env || !env->AppUiFactory()) User::Leave(KErrNotReady);
    CEikButtonGroupContainer* cba = env->AppUiFactory()->Cba();
    if (!cba) User::Leave(KErrNotReady);
    TInt pos = cba->PositionById(EAknSoftkeyExit);
    if (pos < 0) User::Leave(KErrNotFound);
    cba->SetCommandL(pos, EAknSoftkeyExit, aText);
    cba->DrawDeferred();
}

static PyObject* tb_right_key(PyObject* /*self*/, PyObject* args)
{
    Py_UNICODE* s;
    int n;
    if (!PyArg_ParseTuple(args, "u#", &s, &n)) return NULL;
    TPtrC text((const TUint16*)s, n);
    TRAPD(err, RightKeyL(text));
    if (err) return Fail(err);
    return None();
}

static const PyMethodDef tb_methods[] = {
    {"right_key", (PyCFunction)tb_right_key, METH_VARARGS, NULL},
    {"open", (PyCFunction)tb_open, METH_VARARGS, NULL},
    {"poll", (PyCFunction)tb_poll, METH_VARARGS, NULL},
    {"get", (PyCFunction)tb_get, METH_VARARGS, NULL},
    {"add", (PyCFunction)tb_add, METH_VARARGS, NULL},
    {"close", (PyCFunction)tb_close, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

extern "C" {
DL_EXPORT(void) inittgbox(void)
{
    Py_InitModule("tgbox", (PyMethodDef*)tb_methods);
}
}
