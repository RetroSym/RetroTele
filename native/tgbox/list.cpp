/*
 * The phone's own lists, questions and pop-up notes for Python (kf_tgbox.pyd, touch phones only).
 * appuifw.Listbox wants two taps on a line, knows no long press and takes pictures only from
 * .mif files; its text question stops at 80 characters.
 *
 *   list_new(style, cb) -> list    style 0: label and value (setting list), 1: picture and two lines
 *                     cb(what, line): 1 tapped, 2 held, 3 swiped (line 1 to the left, -1 to the
 *                     right). It is called from inside the list: do the work a moment later
 *   list_api(list) -> what appuifw.app.body wants as _uicontrolapi
 *   list_icons(list, [(Image, mask Image), ...]) -> 1, or 0 like list_rows; numbered from 0 in
 *                     the lines, which must follow at once
 *   list_rows(list, [unicode, ...], empty) -> 1, or 0 while a finger is on it: ask again.
 *                     The place in the list stays
 *   list_look(list[, top]) -> (top, bottom, current, picture w, h, text colour); goes to line top
 *   list_free(list)                 not while it is the body
 *   ask(label, text, max) -> unicode, None: cancelled
 *   popup(title, text) -> 1, or 0 when this phone has none
 */
#include <e32std.h>
#include <coecntrl.h>
#include <coemain.h>
#include <eikenv.h>
#include <eikappui.h>
#include <eiklbo.h>
#include <eiklbx.h>
#include <eiklbv.h>
#include <eiklbi.h>
#include <eiklbm.h>
#include <eikfrlb.h>
#include <eikfrlbd.h>
#include <aknlists.h>
#include <gulicon.h>
#include <badesca.h>
#include <fbs.h>
#include <aknsbasicbackgroundcontrolcontext.h>
#include <aknsdrawutils.h>
#include <aknsutils.h>
#include <aknsconstants.h>
#include <aknquerydialog.h>
#include <avkon.rsg>
#include "Python.h"

const TInt KHoldUs = 700000;
const TInt KMove = 14;                  // pixels a finger may tremble
const TInt KSwipe = 110;

class CList : public CCoeControl, public MEikListBoxObserver
{
public:
    static CList* NewL(CCoeControl* aParent, TInt aStyle, PyObject* aCb);
    ~CList();
    TInt RowsL(PyObject* aRows, const TDesC& aEmpty);
    TInt IconsL(PyObject* aIcons);
    TSize Cell();
    CEikListBox* iBox;
    void MakeVisible(TBool aVisible);
    void SetNoFocusMark(TBool aOff);
private:
    void ConstructL(CCoeControl* aParent, PyObject* aCb);
    void HandleListBoxEventL(CEikListBox*, TListBoxEvent aEvent);
    void HandlePointerEventL(const TPointerEvent& aEvent);
    TKeyResponse OfferKeyEventL(const TKeyEvent& aKey, TEventCode aType);
    TInt CountComponentControls() const { return iBox ? 1 : 0; }
    CCoeControl* ComponentControl(TInt) const { return iBox; }
    void SizeChanged();
    void PositionChanged();
    void FocusChanged(TDrawNow aDraw) { if (iBox) iBox->SetFocus(IsFocused(), aDraw); }
    void Draw(const TRect& aRect) const;
    TTypeUid::Ptr MopSupplyObject(TTypeUid aId);
    static TInt Held(TAny* aSelf);
    void Tell(TInt aWhat, TInt aLine);
    void ArrayL(CArrayPtr<CGulIcon>* aNew);
    CArrayPtr<CGulIcon>* Array();
    TInt iStyle;
    PyObject* iCb;
    CAknsBasicBackgroundControlContext* iBg;
    CPeriodic* iHold;
    TPoint iFrom;
    TBool iDown;
    TBool iDone;                        // this touch has had its answer
    TBool iKeys;                        // moved with keys: the current line stays marked
};

// what appuifw.app.body looks at: PyS60 2.0's struct _control_object
struct TBody {
    PyObject_VAR_HEAD
    CCoeControl* iControl;
    void* iBindings;
    int iName;
};

static CCoeControl* gParent = NULL;     // appuifw's window

CList* CList::NewL(CCoeControl* aParent, TInt aStyle, PyObject* aCb)
{
    CList* l = new (ELeave) CList;
    CleanupStack::PushL(l);
    l->iStyle = aStyle;
    l->ConstructL(aParent, aCb);
    CleanupStack::Pop(l);
    return l;
}

void CList::ConstructL(CCoeControl* aParent, PyObject* aCb)
{
    SetContainerWindowL(*aParent);
    SetMopParent(aParent);
    iBg = CAknsBasicBackgroundControlContext::NewL(KAknsIIDQsnBgAreaMain, aParent->Rect(), EFalse);
    iHold = CPeriodic::NewL(CActive::EPriorityStandard);
    if (iStyle) {
        CAknDoubleLargeStyleListBox* b = new (ELeave) CAknDoubleLargeStyleListBox;
        iBox = b;
        b->SetContainerWindowL(*this);
        b->SetMopParent(this);
        b->ConstructL(this, EAknListBoxSelectionList);
    } else {
        CAknSettingStyleListBox* b = new (ELeave) CAknSettingStyleListBox;
        iBox = b;
        b->SetContainerWindowL(*this);
        b->SetMopParent(this);
        b->ConstructL(this, EAknListBoxSelectionList);
    }
    iBox->SetListBoxObserver(this);
    iBox->CreateScrollBarFrameL(ETrue);
    iBox->ScrollBarFrame()->SetScrollBarVisibilityL(CEikScrollBarFrame::EOff,
                                                    CEikScrollBarFrame::EAuto);
    iCb = aCb;
    Py_INCREF(iCb);
    MakeVisible(EFalse);
    SetRect(aParent->Rect());
    SetNoFocusMark(ETrue);
    ActivateL();
}

CList::~CList()
{
    if (iHold)
        iHold->Cancel();
    delete iHold;
    delete iBox;
    delete iBg;
    Py_XDECREF(iCb);
}

void CList::MakeVisible(TBool aVisible)
{
    CCoeControl::MakeVisible(aVisible);
    if (!iBox)
        return;
    iBox->MakeVisible(aVisible);
    CEikScrollBarFrame* f = iBox->ScrollBarFrame();         // the bar has a window of its own
    CEikScrollBar* bar = f ? f->GetScrollBarHandle(CEikScrollBar::EVertical) : NULL;
    if (bar)
        bar->MakeVisible(aVisible);
    if (!aVisible) {
        iHold->Cancel();
        iDown = EFalse;
    }
}

void CList::SizeChanged()
{
    if (iBg) {
        iBg->SetRect(Rect());
        iBg->SetParentPos(PositionRelativeToScreen());
    }
    if (iBox)
        iBox->SetRect(Rect());
}

void CList::PositionChanged()
{
    if (iBg)
        iBg->SetParentPos(PositionRelativeToScreen());
}

void CList::Draw(const TRect& aRect) const
{
    CWindowGc& gc = SystemGc();
    if (!AknsDrawUtils::Background(AknsUtils::SkinInstance(), iBg, this, gc, aRect))
        gc.Clear(aRect);
}

TTypeUid::Ptr CList::MopSupplyObject(TTypeUid aId)
{
    if (iBg && aId.iUid == MAknsControlContext::ETypeId)
        return MAknsControlContext::SupplyMopObject(aId, iBg);
    return CCoeControl::MopSupplyObject(aId);
}

// Belle marks a line only under the finger; an application of this kind would keep one marked
void CList::SetNoFocusMark(TBool aOff)
{
    CListItemDrawer* d = iBox->View()->ItemDrawer();
    if (aOff)
        d->SetFlags(CListItemDrawer::EDisableHighlight);
    else
        d->ClearFlags(CListItemDrawer::EDisableHighlight);
}

void CList::Tell(TInt aWhat, TInt aLine)
{
    PyGILState_STATE s = PyGILState_Ensure();
    PyObject* cb = iCb;
    Py_INCREF(cb);
    PyObject* r = PyObject_CallFunction(cb, (char*)"ii", aWhat, aLine);
    if (!r)
        PyErr_Print();
    Py_XDECREF(r);
    Py_DECREF(cb);
    PyGILState_Release(s);
}

TInt CList::Held(TAny* aSelf)
{
    CList* l = (CList*)aSelf;
    l->iHold->Cancel();
    if (l->iDown && !l->iDone) {
        TInt i;
        TPoint p = l->iFrom;
        if (l->iBox->View()->XYPosToItemIndex(p, i)) {
            l->iDone = ETrue;
            l->iDown = EFalse;              // a menu may open now and take the rest of the touch
            l->Tell(2, i);
        }
    }
    return 0;
}

// The numbers above 7 are Belle's own; the headers of the 3.2 SDK end there.
void CList::HandleListBoxEventL(CEikListBox* aBox, TListBoxEvent aEvent)
{
    TInt e = aEvent;
    if (e == 8 || e == 10 || e == 7)                        // panning, flick, dragged to another
        iHold->Cancel();
    if (e == EEventEnterKeyPressed || e == EEventItemClicked || e == EEventItemDoubleClicked ||
        e == 12) {
        if (iDone && e != EEventEnterKeyPressed)
            return;
        iDone = ETrue;
        TInt i = aBox->CurrentItemIndex();
        if (i >= 0)
            Tell(1, i);
    }
}

void CList::HandlePointerEventL(const TPointerEvent& aEvent)
{
    TPoint d = aEvent.iPosition - iFrom;
    TInt side = 0;
    if (aEvent.iType == TPointerEvent::EButton1Down) {
        iFrom = aEvent.iPosition;
        iDown = ETrue;
        iDone = EFalse;
        iKeys = EFalse;
        iHold->Cancel();
        iHold->Start(KHoldUs, KHoldUs, TCallBack(Held, this));
        SetNoFocusMark(EFalse);
    } else if (aEvent.iType == TPointerEvent::EDrag) {
        if (Abs(d.iX) > KMove || Abs(d.iY) > KMove) {
            iHold->Cancel();
            SetNoFocusMark(ETrue);
        }
    } else if (aEvent.iType == TPointerEvent::EButton1Up) {
        iHold->Cancel();
        if (!iDone && Abs(d.iX) > KSwipe && Abs(d.iY) * 2 < Abs(d.iX)) {
            iDone = ETrue;
            side = d.iX < 0 ? 1 : -1;
        }
        iDown = EFalse;
    }
    CCoeControl::HandlePointerEventL(aEvent);
    if (aEvent.iType == TPointerEvent::EButton1Up) {
        SetNoFocusMark(ETrue);
        iBox->DrawDeferred();
        if (side)
            Tell(3, side);
    }
}

TKeyResponse CList::OfferKeyEventL(const TKeyEvent& aKey, TEventCode aType)
{
    if (aType == EEventKey && !iKeys &&
        (aKey.iCode == EKeyUpArrow || aKey.iCode == EKeyDownArrow)) {   // phones with a keyboard
        iKeys = ETrue;
        SetNoFocusMark(EFalse);
        iBox->DrawDeferred();
    }
    return iBox->OfferKeyEventL(aKey, aType);
}

CArrayPtr<CGulIcon>* CList::Array()
{
    if (iStyle)
        return ((CEikFormattedCellListBox*)iBox)->ItemDrawer()->FormattedCellData()->IconArray();
    return ((CEikSettingsListBox*)iBox)->ItemDrawer()->FormattedCellData()->IconArray();
}

void CList::ArrayL(CArrayPtr<CGulIcon>* aNew)
{
    CArrayPtr<CGulIcon>* old = Array();
    if (iStyle)
        ((CEikFormattedCellListBox*)iBox)->ItemDrawer()->FormattedCellData()->SetIconArrayL(aNew);
    else
        ((CEikSettingsListBox*)iBox)->ItemDrawer()->FormattedCellData()->SetIconArrayL(aNew);
    if (old) {
        old->ResetAndDestroy();
        delete old;
    }
}

TSize CList::Cell()
{
    if (iStyle)
        return ((CEikFormattedCellListBox*)iBox)->ItemDrawer()->FormattedCellData()->SubCellSize(0);
    return TSize(0, 0);
}

// the picture inside a graphics.Image, by reference: the Image may go
static CFbsBitmap* CopyLC(PyObject* aImage)
{
    PyObject* o = PyObject_CallMethod(aImage, (char*)"_bitmapapi", NULL);
    CFbsBitmap* from = o && PyCObject_Check(o) ? (CFbsBitmap*)PyCObject_AsVoidPtr(o) : NULL;
    TInt h = from ? from->Handle() : 0;
    Py_XDECREF(o);
    if (!h) {
        PyErr_Clear();
        User::Leave(KErrArgument);
    }
    CFbsBitmap* b = new (ELeave) CFbsBitmap;
    CleanupStack::PushL(b);
    User::LeaveIfError(b->Duplicate(h));
    return b;
}

static void DropIcons(TAny* aArray)
{
    CArrayPtr<CGulIcon>* a = (CArrayPtr<CGulIcon>*)aArray;
    a->ResetAndDestroy();
    delete a;
}

TInt CList::IconsL(PyObject* aIcons)
{
    if (iDown)                          // the old lines may still be drawn: they need the old ones
        return 0;
    CArrayPtr<CGulIcon>* a = new (ELeave) CArrayPtrFlat<CGulIcon>(8);
    CleanupStack::PushL(TCleanupItem(DropIcons, a));
    TInt n = PyList_Size(aIcons);
    for (TInt i = 0; i < n; i++) {
        PyObject* t = PyList_GetItem(aIcons, i);
        if (!PyTuple_Check(t) || PyTuple_Size(t) != 2)
            User::Leave(KErrArgument);
        CFbsBitmap* b = CopyLC(PyTuple_GetItem(t, 0));
        CFbsBitmap* m = CopyLC(PyTuple_GetItem(t, 1));
        CGulIcon* ic = CGulIcon::NewL(b, m);                // owns both
        CleanupStack::Pop(2, b);
        CleanupStack::PushL(ic);
        a->AppendL(ic);
        CleanupStack::Pop(ic);
    }
    ArrayL(a);
    CleanupStack::Pop();
    return 1;
}

TInt CList::RowsL(PyObject* aRows, const TDesC& aEmpty)
{
    if (iDown)
        return 0;
    TInt n = PyList_Size(aRows);
    CDesCArrayFlat* a = new (ELeave) CDesCArrayFlat(16);
    CleanupStack::PushL(a);
    for (TInt i = 0; i < n; i++) {
        PyObject* s = PyList_GetItem(aRows, i);
        if (!PyUnicode_Check(s))
            User::Leave(KErrArgument);
        a->AppendL(TPtrC((const TUint16*)PyUnicode_AS_UNICODE(s), PyUnicode_GET_SIZE(s)));
    }
    CTextListBoxModel* model = iStyle ? ((CEikFormattedCellListBox*)iBox)->Model() :
                                        ((CEikSettingsListBox*)iBox)->Model();
    TInt was = model->NumberOfItems();
    TInt top = iBox->TopItemIndex();
    TInt cur = iBox->CurrentItemIndex();
    iBox->View()->SetListEmptyTextL(aEmpty);
    CleanupStack::Pop(a);
    model->SetItemTextArray(a);                             // the model owns it, the old one goes
    model->SetOwnershipType(ELbmOwnsItemArray);
    if (n != was) {
        if (n > was)
            iBox->HandleItemAdditionL();
        else
            iBox->HandleItemRemovalL();
        if (n) {
            iBox->SetCurrentItemIndex(Max(0, Min(cur, n - 1)));
            iBox->SetTopItemIndex(Max(0, Min(top, n - 1)));
        }
        iBox->UpdateScrollBarsL();
    }
    iBox->DrawDeferred();
    return 1;
}

// ---------------------------------------------------------------- Python

static PyObject* Fail(TInt aErr)
{
    PyObject* v = Py_BuildValue("i", aErr);
    PyErr_SetObject(PyExc_RuntimeError, v);
    Py_XDECREF(v);
    return NULL;
}

static CList* TheList(PyObject* aObj)
{
    return (CList*)PyCObject_AsVoidPtr(aObj);
}

PyObject* tl_new(PyObject*, PyObject* aArgs)
{
    int style;
    PyObject* cb;
    if (!PyArg_ParseTuple(aArgs, "iO", &style, &cb))
        return NULL;
    CEikonEnv* env = CEikonEnv::Static();
    if (!gParent && env && env->EikAppUi())
        gParent = env->EikAppUi()->TopFocusedControl();
    if (!gParent)
        return Fail(KErrNotReady);
    CList* l = NULL;
    TRAPD(err, l = CList::NewL(gParent, style, cb));
    if (err)
        return Fail(err);
    PyObject* o = PyCObject_FromVoidPtr(l, NULL);
    if (!o)
        delete l;
    return o;
}

static void DropBody(void* aBody)
{
    delete (TBody*)aBody;
}

PyObject* tl_api(PyObject*, PyObject* aArgs)
{
    PyObject* o;
    if (!PyArg_ParseTuple(aArgs, "O", &o))
        return NULL;
    CList* l = TheList(o);
    if (!l)
        return NULL;
    TBody* b = new TBody;
    if (!b)
        return PyErr_NoMemory();
    Mem::FillZ(b, sizeof(TBody));
    b->iControl = l;
    b->iName = 1;                       // "text": the container then asks nothing special of it
    PyObject* r = PyCObject_FromVoidPtr(b, DropBody);
    if (!r)
        delete b;
    return r;
}

PyObject* tl_icons(PyObject*, PyObject* aArgs)
{
    PyObject* o;
    PyObject* icons;
    if (!PyArg_ParseTuple(aArgs, "OO!", &o, &PyList_Type, &icons))
        return NULL;
    CList* l = TheList(o);
    if (!l)
        return NULL;
    TInt done = 0;
    TRAPD(err, done = l->IconsL(icons));
    if (err)
        return Fail(err);
    return Py_BuildValue("i", done);
}

PyObject* tl_rows(PyObject*, PyObject* aArgs)
{
    PyObject* o;
    PyObject* rows;
    Py_UNICODE* s;
    int n;
    if (!PyArg_ParseTuple(aArgs, "OO!u#", &o, &PyList_Type, &rows, &s, &n))
        return NULL;
    CList* l = TheList(o);
    if (!l)
        return NULL;
    TInt done = 0;
    TPtrC empty((const TUint16*)s, n);
    TRAPD(err, done = l->RowsL(rows, empty));
    if (err)
        return Fail(err);
    return Py_BuildValue("i", done);
}

PyObject* tl_look(PyObject*, PyObject* aArgs)
{
    PyObject* o;
    int top = -1;
    if (!PyArg_ParseTuple(aArgs, "O|i", &o, &top))
        return NULL;
    CList* l = TheList(o);
    if (!l)
        return NULL;
    TInt n = l->iBox->Model()->NumberOfItems();
    if (top >= 0 && n) {
        l->iBox->SetTopItemIndex(Min(top, n - 1));
        l->iBox->SetCurrentItemIndex(Min(top, n - 1));
        l->iBox->DrawDeferred();
    }
    TRgb c(0);
    AknsUtils::GetCachedColor(AknsUtils::SkinInstance(), c, KAknsIIDQsnTextColors,
                              EAknsCIQsnTextColorsCG6);
    TSize cell = l->Cell();
    return Py_BuildValue("(iiiiii)", l->iBox->TopItemIndex(), l->iBox->BottomItemIndex(),
                         l->iBox->CurrentItemIndex(), cell.iWidth, cell.iHeight,
                         (c.Red() << 16) | (c.Green() << 8) | c.Blue());
}

PyObject* tl_free(PyObject*, PyObject* aArgs)
{
    PyObject* o;
    if (!PyArg_ParseTuple(aArgs, "O", &o))
        return NULL;
    CList* l = TheList(o);
    if (!l)
        return NULL;
    delete l;
    Py_INCREF(Py_None);
    return Py_None;
}

static TInt AskL(const TDesC& aLabel, TDes& aText, TInt aMax)
{
    CAknTextQueryDialog* d = CAknTextQueryDialog::NewL(aText);
    CleanupStack::PushL(d);
    d->SetPromptL(aLabel);
    d->SetPredictiveTextInputPermitted(ETrue);
    d->SetMaxLength(aMax);
    CleanupStack::Pop(d);
    return d->ExecuteLD(R_AVKON_DIALOG_QUERY_VALUE_TEXT);
}

PyObject* tl_ask(PyObject*, PyObject* aArgs)
{
    Py_UNICODE* s;
    Py_UNICODE* t;
    int sn, tn, max;
    if (!PyArg_ParseTuple(aArgs, "u#u#i", &s, &sn, &t, &tn, &max))
        return NULL;
    HBufC* label = TPtrC((const TUint16*)s, sn).Alloc();
    HBufC* text = HBufC::New(max + 1);
    if (!label || !text) {
        delete label;
        delete text;
        return PyErr_NoMemory();
    }
    TPtr p(text->Des());
    p.Copy(TPtrC((const TUint16*)t, Min(tn, max)));
    TInt ok = 0;
    TInt err = KErrNone;
    Py_BEGIN_ALLOW_THREADS                      // the app goes on behind the question
    TRAP(err, ok = AskL(*label, p, max));
    Py_END_ALLOW_THREADS
    PyObject* r = NULL;
    if (err)
        Fail(err);
    else if (ok)
        r = Py_BuildValue("u#", p.Ptr(), p.Length());
    else {
        r = Py_None;
        Py_INCREF(r);
    }
    delete label;
    delete text;
    return r;
}

// Symbian^3's small note in the corner, CAknDiscreetPopup::ShowLocalPopupL: ordinal 4553 of
// avkon.dll in the Belle SDK. The 3.2 SDK has no name for it.
typedef TInt (*TPopup)(const TDesC&, const TDesC&, CGulIcon*, const TAknsItemID&, const TDesC&,
                       TInt, TInt, TInt, TInt, MEikCommandObserver*);

PyObject* tl_popup(PyObject*, PyObject* aArgs)
{
    Py_UNICODE* s;
    Py_UNICODE* t;
    int sn, tn;
    if (!PyArg_ParseTuple(aArgs, "u#u#", &s, &sn, &t, &tn))
        return NULL;
    static RLibrary lib;
    static TPopup show = NULL;
    static TBool asked = EFalse;
    if (!asked) {
        asked = ETrue;
        if (lib.Load(_L("avkon.dll")) == KErrNone)
            show = (TPopup)lib.Lookup(4553);
    }
    if (!show)
        return Py_BuildValue("i", 0);
    TPtrC title((const TUint16*)s, sn);
    TPtrC text((const TUint16*)t, tn);
    TRAPD(err, show(title, text, NULL, KAknsIIDNone, KNullDesC, 0, 0, 0, 0, NULL));
    return Py_BuildValue("i", err == KErrNone);
}
