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
 * Touch phones with split-screen input (Belle, kf_tgbox.pyd):
 *   open(text, paper, ink, font_px, line_px, lines, flags)   flags: CEikEdwin editor flags
 *   look(box[, cursor]) -> (keyboard, cursor, text): keyboard is 1 while the phone's keyboard
 *                     covers the lower part of the screen. Belle paints every editor white, so the
 *                     app shows this one 1 pixel small and draws the text
 *   bars(softkeys[, status_layout]) -> (x, y, w, h): shows or hides the softkey bar, gives the
 *                     app's canvas the room, returns where it is on the screen
 *   font_add(path) -> id              a font file for this phone's programs, font_drop(id) ends it.
 *                     The file stays open until then: not one an installer may want to replace
 *   clip([text]) -> text              the phone's clipboard, after putting text there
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
#include <eikspane.h>
#include <avkon.hrh>
#include <frmtlay.h>
#include <txtfrmat.h>
#include <gdi.h>
#include <w32std.h>
#include <baclipb.h>
#include <txtetext.h>
#include "Python.h"

const TInt KMaxLines = 3;
const TInt KTextLimit = 4096;      // Telegram's limit for one message
const TInt KFontPixels = 15;       // tgui.FONTS["text"]
const TInt KLinePixels = 19;

class CBox : public CCoeControl
{
public:
    void ConstructL(CEikAppUi* aUi, const TDesC& aText, TRgb aPaper, TRgb aInk);
    void HandleResourceChange(TInt aType);
    ~CBox();
    TInt PlaceL(TInt aLeft, TInt aBottom, TInt aWidth, TInt aLineH);
    TKeyResponse OfferKeyEventL(const TKeyEvent& aKey, TEventCode aType);
    TInt CountComponentControls() const { return iEdwin ? 1 : 0; }
    CCoeControl* ComponentControl(TInt) const { return iEdwin; }
    CEikEdwin* iEdwin;
    TInt iSend;
    TInt iKbd;
    TInt iFontPx, iLinePx, iLines, iFlags;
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
                       EEikEdwinInclusiveSizeFixed, 0, KTextLimit, iLines);
    iEdwin->SetBackgroundColorL(iPaper);
    iEdwin->SetAknEditorAllowedInputModes(EAknEditorAllInputModes);
    iEdwin->SetAknEditorCase(EAknEditorTextCase);
    if (iFlags) iEdwin->SetAknEditorFlags(iFlags);

    CGraphicsDevice* dev = iCoeEnv->ScreenDevice();
    TCharFormat cf;
    TCharFormatMask cm;
    cf.iFontSpec = CEikonEnv::Static()->NormalFont()->FontSpecInTwips();
    cf.iFontSpec.iHeight = dev->VerticalPixelsToTwips(iFontPx);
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
    pf->iLineSpacingInTwips = dev->VerticalPixelsToTwips(iLinePx);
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

// Belle: the split keyboard opened (0x2001E2C0) or closed (0x2001E2C1)
void CBox::HandleResourceChange(TInt aType)
{
    CCoeControl::HandleResourceChange(aType);
    if (aType == 0x2001E2C0 || aType == 0x2001E2C2) iKbd = 1;
    else if (aType == 0x2001E2C1 || aType == 0x2001E2C3) iKbd = 0;
}

// The editor always has the height of KMaxLines and the window shows its first lines, so a
// text of up to KMaxLines lines never scrolls when the window grows.
TInt CBox::PlaceL(TInt aLeft, TInt aBottom, TInt aWidth, TInt aLineH)
{
    TRect ed(TPoint(0, 0), TSize(aWidth, aLineH * iLines));
    if (iEdwin->Rect() != ed) {
        iEdwin->SetRect(ed);
        iEdwin->SetCursorPosL(iEdwin->TextLength(), EFalse);
    }
    TInt n = iEdwin->TextLayout()->NumFormattedLines();
    n = Max(1, Min(n, iLines));
    TPoint org = iUi->ClientRect().iTl;     // the canvas starts at the client area
    TRect r(org + TPoint(aLeft, aBottom - n * aLineH), TSize(aWidth, n * aLineH));
    if (iFlags) r.SetSize(TSize(1, 1));      // touch phones: see look()
    if (TRect(PositionRelativeToScreen(), Size()) != r) SetRect(r);
    if (!iStacked) {
        iEdwin->SetCursorPosL(iEdwin->TextLength(), EFalse);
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

static CBox* NewBoxL(const TDesC& aText, TRgb aPaper, TRgb aInk, TInt aFont, TInt aLine,
                     TInt aLines, TInt aFlags)
{
    CEikonEnv* env = CEikonEnv::Static();
    if (!env || !env->EikAppUi()) User::Leave(KErrNotReady);
    CBox* b = new (ELeave) CBox;
    CleanupStack::PushL(b);
    b->iFontPx = aFont;
    b->iLinePx = aLine;
    b->iLines = aLines;
    b->iFlags = aFlags;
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
    int n, paper = 0xFFFFFF, ink = 0x101418, fp = KFontPixels, lp = KLinePixels, ml = KMaxLines;
    int flags = 0;
    if (!PyArg_ParseTuple(args, "u#|iiiiii", &s, &n, &paper, &ink, &fp, &lp, &ml, &flags)) return NULL;
    CBox* b = NULL;
    TPtrC text((const TUint16*)s, n);
    TRAPD(err, b = NewBoxL(text, Rgb(paper), Rgb(ink), fp, lp, ml, flags));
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

// set(box, text): replaces everything; the keyboard stays open
static PyObject* tb_set(PyObject* /*self*/, PyObject* args)
{
    PyObject* o;
    Py_UNICODE* s;
    int n;
    if (!PyArg_ParseTuple(args, "Ou#", &o, &s, &n)) return NULL;
    CBox* b = Box(o);
    if (!b) return NULL;
    TPtrC text((const TUint16*)s, Min(n, KTextLimit));
    TRAPD(err, b->iEdwin->SelectAllL(); b->iEdwin->ClearSelectionL();
          b->iEdwin->SetTextL(&text); b->iEdwin->HandleTextChangedL();
          b->iEdwin->SetCursorPosL(text.Length(), EFalse));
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

static PyObject* tb_look(PyObject* /*self*/, PyObject* args)
{
    PyObject* o;
    int cur = -1;
    if (!PyArg_ParseTuple(args, "O|i", &o, &cur)) return NULL;
    CBox* b = Box(o);
    if (!b) return NULL;
    HBufC* t = NULL;
    TInt err = KErrNone;
    if (cur >= 0) {
        TRAP(err, b->iEdwin->SetCursorPosL(Min(cur, b->iEdwin->TextLength()), EFalse));
    }
    if (!err) {
        TRAP(err, t = b->iEdwin->GetTextInHBufL());
    }
    if (err) return Fail(err);
    PyObject* r = Py_BuildValue("(iiu#)", b->iKbd, b->iEdwin->CursorPos(),
                                t ? t->Ptr() : (const TUint16*)L"", t ? t->Length() : 0);
    delete t;
    return r;
}

static void BarsL(TBool aKeys, TInt aLayout, TRect& aRect)
{
    CEikonEnv* env = CEikonEnv::Static();
    if (!env || !env->AppUiFactory() || !env->EikAppUi()) User::Leave(KErrNotReady);
    if (aLayout && env->AppUiFactory()->StatusPane())
        env->AppUiFactory()->StatusPane()->SwitchLayoutL(aLayout);
    CEikButtonGroupContainer* cba = env->AppUiFactory()->Cba();
    if (cba) cba->MakeVisible(aKeys);
    aRect = env->EikAppUi()->ClientRect();
    CCoeControl* body = env->EikAppUi()->TopFocusedControl();    // appuifw's container
    if (body) body->SetRect(aRect);
}

static PyObject* tb_bars(PyObject* /*self*/, PyObject* args)
{
    int keys, layout = 0;
    if (!PyArg_ParseTuple(args, "i|i", &keys, &layout)) return NULL;
    TRect r;
    TRAPD(err, BarsL(keys, layout, r));
    if (err) return Fail(err);
    return Py_BuildValue("(iiii)", r.iTl.iX, r.iTl.iY, r.Width(), r.Height());
}

static void CopyL(const TDesC& aText)
{
    CClipboard* cb = CClipboard::NewForWritingLC(CCoeEnv::Static()->FsSession());
    CPlainText* t = CPlainText::NewL();
    CleanupStack::PushL(t);
    t->InsertL(0, aText);
    t->CopyToStoreL(cb->Store(), cb->StreamDictionary(), 0, aText.Length());
    cb->CommitL();
    CleanupStack::PopAndDestroy(2);
}

static HBufC* PasteL()
{
    CClipboard* cb = CClipboard::NewForReadingLC(CCoeEnv::Static()->FsSession());
    CPlainText* t = CPlainText::NewL();
    CleanupStack::PushL(t);
    t->PasteFromStoreL(cb->Store(), cb->StreamDictionary(), 0);
    TInt n = Min(((CEditableText*)t)->DocumentLength(), KTextLimit);
    HBufC* r = HBufC::NewL(n);
    TPtr p(r->Des());
    t->Extract(p, 0, n);
    CleanupStack::PopAndDestroy(2);
    return r;
}

static PyObject* tb_clip(PyObject* /*self*/, PyObject* args)
{
    Py_UNICODE* s = NULL;
    int n = 0;
    if (!PyArg_ParseTuple(args, "|u#", &s, &n)) return NULL;
    TInt err = KErrNone;
    if (s) {
        TPtrC text((const TUint16*)s, n);
        TRAP(err, CopyL(text));
        if (err) return Fail(err);
    }
    HBufC* t = NULL;
    TRAP(err, t = PasteL());                // leaves when the clipboard is empty or holds no text
    PyObject* r = Py_BuildValue("u#", t ? t->Ptr() : (const TUint16*)L"", t ? t->Length() : 0);
    delete t;
    return r;
}

static PyObject* tb_font_add(PyObject* /*self*/, PyObject* args)
{
    Py_UNICODE* s;
    int n;
    if (!PyArg_ParseTuple(args, "u#", &s, &n)) return NULL;
    TInt id = 0;
    TInt err = CCoeEnv::Static()->ScreenDevice()->AddFile(TPtrC((const TUint16*)s, n), id);
    if (err) return Fail(err);
    return Py_BuildValue("i", id);
}

static PyObject* tb_font_drop(PyObject* /*self*/, PyObject* args)
{
    int id;
    if (!PyArg_ParseTuple(args, "i", &id)) return NULL;
    if (id) CCoeEnv::Static()->ScreenDevice()->RemoveFile(id);      // 0 would drop every font
    return None();
}

#ifdef TGBOX_LISTS                      // list.cpp: touch phones only
PyObject* tl_new(PyObject*, PyObject*);
PyObject* tl_api(PyObject*, PyObject*);
PyObject* tl_icons(PyObject*, PyObject*);
PyObject* tl_rows(PyObject*, PyObject*);
PyObject* tl_look(PyObject*, PyObject*);
PyObject* tl_free(PyObject*, PyObject*);
PyObject* tl_ask(PyObject*, PyObject*);
PyObject* tl_popup(PyObject*, PyObject*);
#endif

static const PyMethodDef tb_methods[] = {
#ifdef TGBOX_LISTS
    {"list_new", (PyCFunction)tl_new, METH_VARARGS, NULL},
    {"list_api", (PyCFunction)tl_api, METH_VARARGS, NULL},
    {"list_icons", (PyCFunction)tl_icons, METH_VARARGS, NULL},
    {"list_rows", (PyCFunction)tl_rows, METH_VARARGS, NULL},
    {"list_look", (PyCFunction)tl_look, METH_VARARGS, NULL},
    {"list_free", (PyCFunction)tl_free, METH_VARARGS, NULL},
    {"ask", (PyCFunction)tl_ask, METH_VARARGS, NULL},
    {"popup", (PyCFunction)tl_popup, METH_VARARGS, NULL},
#endif
    {"font_add", (PyCFunction)tb_font_add, METH_VARARGS, NULL},
    {"font_drop", (PyCFunction)tb_font_drop, METH_VARARGS, NULL},
    {"clip", (PyCFunction)tb_clip, METH_VARARGS, NULL},
    {"look", (PyCFunction)tb_look, METH_VARARGS, NULL},
    {"bars", (PyCFunction)tb_bars, METH_VARARGS, NULL},
    {"right_key", (PyCFunction)tb_right_key, METH_VARARGS, NULL},
    {"open", (PyCFunction)tb_open, METH_VARARGS, NULL},
    {"poll", (PyCFunction)tb_poll, METH_VARARGS, NULL},
    {"get", (PyCFunction)tb_get, METH_VARARGS, NULL},
    {"add", (PyCFunction)tb_add, METH_VARARGS, NULL},
    {"set", (PyCFunction)tb_set, METH_VARARGS, NULL},
    {"close", (PyCFunction)tb_close, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

extern "C" {
DL_EXPORT(void) inittgbox(void)
{
    Py_InitModule("tgbox", (PyMethodDef*)tb_methods);
}
}
