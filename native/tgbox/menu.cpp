/*
 * The phone's own pop-up menu for Python (kf_tgbox.pyd, touch phones only): appuifw.popup_menu
 * wants a second tap or OK.
 *
 *   menu(title, [unicode, ...]) -> the line chosen, or -1
 *
 *   ask(title, text, limit) -> unicode or None: the phone's own text question, but of several
 *                     lines: Enter begins a new one. Lines are parted by U+2029
 *
 * Errors raise RuntimeError(<Symbian error>).
 */
#include <e32std.h>
#include <coecntrl.h>
#include <eiklbx.h>
#include <eiklbm.h>
#include <aknlists.h>
#include <aknpopup.h>
#include <aknquerydialog.h>
#include <aknquerycontrol.h>
#include <eikedwin.h>
#include <badesca.h>
#include <avkon.rsg>
#include "Python.h"

const TInt KMove = 14;                  // pixels a finger may tremble

static PyObject* Fail(TInt aErr)
{
    PyObject* v = Py_BuildValue("i", aErr);
    PyErr_SetObject(PyExc_RuntimeError, v);
    Py_XDECREF(v);
    return NULL;
}

// Avkon's pop-up menu, but one tap chooses, as everywhere else in Belle: in an application of
// this kind the first tap only marks the line.
class CMenu : public CAknPopupList
{
public:
    static CMenu* NewL(CEikListBox* aBox)
    {
        CMenu* m = new (ELeave) CMenu;
        CleanupStack::PushL(m);
        m->ConstructL(aBox, R_AVKON_SOFTKEYS_CANCEL, AknPopupLayouts::EMenuWindow);
        CleanupStack::Pop(m);
        return m;
    }
    void HandlePointerEventL(const TPointerEvent& aEvent)
    {
        TPoint d = aEvent.iPosition - iFrom;
        if (aEvent.iType == TPointerEvent::EButton1Down) {
            iFrom = aEvent.iPosition;
            iMoved = EFalse;
        } else if (Abs(d.iX) > KMove || Abs(d.iY) > KMove)
            iMoved = ETrue;
        CAknPopupList::HandlePointerEventL(aEvent);
    }
protected:
    void HandleListBoxEventL(CEikListBox* aBox, TListBoxEvent aEvent)
    {
        TInt e = aEvent;
        if (e == EEventItemClicked || e == EEventItemDoubleClicked || e == 12) {
            if (!iMoved && !iGone) {
                iGone = ETrue;
                AttemptExitL(ETrue);
            }
        } else if (!iGone)
            CAknPopupList::HandleListBoxEventL(aBox, aEvent);
    }
private:
    TPoint iFrom;
    TBool iMoved;
    TBool iGone;
};

static TInt MenuL(const TDesC& aTitle, CDesCArray* aLines)      // takes aLines
{
    CleanupStack::PushL(aLines);
    CAknSinglePopupMenuStyleListBox* b = new (ELeave) CAknSinglePopupMenuStyleListBox;
    CleanupStack::PushL(b);
    CMenu* m = CMenu::NewL(b);
    CleanupStack::PushL(m);
    b->ConstructL(m, CEikListBox::ELeftDownInViewRect);
    b->CreateScrollBarFrameL(ETrue);
    b->ScrollBarFrame()->SetScrollBarVisibilityL(CEikScrollBarFrame::EOff,
                                                 CEikScrollBarFrame::EAuto);
    b->Model()->SetItemTextArray(aLines);
    b->Model()->SetOwnershipType(ELbmDoesNotOwnItemArray);
    if (aTitle.Length())
        m->SetTitleL(aTitle);
    CleanupStack::Pop(m);
    TInt i = m->ExecuteLD() ? b->CurrentItemIndex() : -1;
    CleanupStack::PopAndDestroy(2, aLines);
    return i;
}

static CDesCArray* LinesL(PyObject* aList)
{
    CDesCArrayFlat* a = new (ELeave) CDesCArrayFlat(8);
    CleanupStack::PushL(a);
    for (TInt i = 0; i < PyList_Size(aList); i++) {
        PyObject* s = PyList_GetItem(aList, i);
        if (!PyUnicode_Check(s))
            User::Leave(KErrArgument);
        a->AppendL(TPtrC((const TUint16*)PyUnicode_AS_UNICODE(s), PyUnicode_GET_SIZE(s)));
    }
    CleanupStack::Pop(a);
    return a;
}

PyObject* tl_menu(PyObject*, PyObject* aArgs)
{
    Py_UNICODE* s;
    int n;
    PyObject* list;
    if (!PyArg_ParseTuple(aArgs, "u#O!", &s, &n, &PyList_Type, &list))
        return NULL;
    CDesCArray* lines = NULL;
    TRAPD(err, lines = LinesL(list));
    if (err)
        return Fail(err);
    HBufC* title = TPtrC((const TUint16*)s, n).Alloc();
    if (!title) {
        delete lines;
        return PyErr_NoMemory();
    }
    TInt i = -1;
    Py_BEGIN_ALLOW_THREADS                      // the app goes on behind the menu
    TRAP(err, i = MenuL(*title, lines));
    Py_END_ALLOW_THREADS
    delete title;
    if (err)
        return Fail(err);
    return Py_BuildValue("i", i);
}

const TInt KAskLines = 5;

class CAskText : public CAknTextQueryDialog
{
public:
    CAskText(TDes& aText) : CAknTextQueryDialog(aText, ENoTone) {}
    void PreLayoutDynInitL()
    {
        CAknTextQueryDialog::PreLayoutDynInitL();
        CAknQueryControl* q = QueryControl();
        if (!q) return;
        iEd = (CEikEdwin*)q->ControlByLayoutOrNull(EDataLayout);
        if (!iEd) return;
        iEd->RemoveFlagFromUserFlags(CEikEdwin::ENoLineOrParaBreaks);
        iEd->AddFlagToUserFlags(CEikEdwin::EResizable);         // the box grows with the text
        iEd->SetMaximumHeightInLines(KAskLines);
    }
    TKeyResponse OfferKeyEventL(const TKeyEvent& aKey, TEventCode aType)
    {
        if (iEd && aKey.iCode == EKeyEnter)         // else it means OK
            return iEd->OfferKeyEventL(aKey, aType);
        return CAknTextQueryDialog::OfferKeyEventL(aKey, aType);
    }
private:
    CEikEdwin* iEd;
};

static TInt AskL(const TDesC& aTitle, TDes& aText)
{
    CAskText* d = new (ELeave) CAskText(aText);
    CleanupStack::PushL(d);
    d->SetPromptL(aTitle);
    CleanupStack::Pop(d);
    d->SetPredictiveTextInputPermitted(ETrue);
    d->PrepareLC(R_AVKON_DIALOG_QUERY_VALUE_TEXT);
    d->SetMaxLength(aText.MaxLength());
    return d->RunLD();
}

PyObject* tl_ask(PyObject*, PyObject* aArgs)
{
    Py_UNICODE *s, *t;
    int n, tn, limit;
    if (!PyArg_ParseTuple(aArgs, "u#u#i", &s, &n, &t, &tn, &limit))
        return NULL;
    limit = Max(1, Min(limit, 4096));
    HBufC* title = TPtrC((const TUint16*)s, n).Alloc();
    HBufC* text = HBufC::New(limit);
    if (!title || !text) {
        delete title;
        delete text;
        return PyErr_NoMemory();
    }
    TPtr p(text->Des());
    p.Copy(TPtrC((const TUint16*)t, Min(tn, limit)));
    TInt ok = 0;
    TInt err;
    Py_BEGIN_ALLOW_THREADS
    TRAP(err, ok = AskL(*title, p));
    Py_END_ALLOW_THREADS
    PyObject* r;
    if (err)
        r = Fail(err);
    else if (ok)
        r = Py_BuildValue("u#", p.Ptr(), p.Length());
    else {
        Py_INCREF(Py_None);
        r = Py_None;
    }
    delete title;
    delete text;
    return r;
}
