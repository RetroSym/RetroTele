/*
 * The phone's own pop-up menu for Python (kf_tgbox.pyd, touch phones only): appuifw.popup_menu
 * wants a second tap or OK.
 *
 *   menu(title, [unicode, ...]) -> the line chosen, or -1
 *
 * Errors raise RuntimeError(<Symbian error>).
 */
#include <e32std.h>
#include <coecntrl.h>
#include <eiklbx.h>
#include <eiklbm.h>
#include <aknlists.h>
#include <aknpopup.h>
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
