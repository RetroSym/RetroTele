/*
 * tglang.pyd: the writing language (T9 / multi-tap) of S60 3rd Edition.
 *
 *   languages() -> [(code, name), ...] the input languages installed on this phone
 *   get()       -> code of the current one
 *   set(code)   -> None; phone-wide, open text editors follow at once
 *
 * Errors raise RuntimeError(<Symbian error>).
 */
#include <e32std.h>
#include <centralrepository.h>
#include <ptiengine.h>
#include "Python.h"

// aknfepinternalcrkeys.h, not in the public SDK; readable and writable without capabilities
const TUid KCRUidAknFep = {0x101F876D};
const TUint32 KAknFepInputTxtLang = 0x00000005;

static PyObject* Fail(TInt aErr)
{
    PyObject* v = Py_BuildValue("i", aErr);
    PyErr_SetObject(PyExc_RuntimeError, v);
    Py_XDECREF(v);
    return NULL;
}

static void GetL(TInt& aCode)
{
    CRepository* r = CRepository::NewLC(KCRUidAknFep);
    User::LeaveIfError(r->Get(KAknFepInputTxtLang, aCode));
    CleanupStack::PopAndDestroy(r);
}

static void SetL(TInt aCode)
{
    CRepository* r = CRepository::NewLC(KCRUidAknFep);
    User::LeaveIfError(r->Set(KAknFepInputTxtLang, aCode));
    CleanupStack::PopAndDestroy(r);
}

static void ListL(PyObject* aList)
{
    CPtiEngine* e = CPtiEngine::NewL();
    CleanupStack::PushL(e);
    RArray<TInt> codes;
    CleanupClosePushL(codes);
    e->GetAvailableLanguagesL(codes);
    for (TInt i = 0; i < codes.Count(); i++) {
        TBuf<64> name;
        e->GetLocalizedLanguageName(codes[i], name);
        PyObject* t = Py_BuildValue("(iu#)", codes[i], name.Ptr(), name.Length());
        if (!t) User::Leave(KErrNoMemory);
        TInt bad = PyList_Append(aList, t);
        Py_DECREF(t);
        if (bad) User::Leave(KErrNoMemory);
    }
    CleanupStack::PopAndDestroy(2, e);
}

static PyObject* tl_languages(PyObject* /*self*/, PyObject* /*args*/)
{
    PyObject* l = PyList_New(0);
    if (!l) return NULL;
    TRAPD(err, ListL(l));
    if (err) {
        Py_DECREF(l);
        return Fail(err);
    }
    return l;
}

static PyObject* tl_get(PyObject* /*self*/, PyObject* /*args*/)
{
    TInt code = 0;
    TRAPD(err, GetL(code));
    if (err) return Fail(err);
    return Py_BuildValue("i", code);
}

static PyObject* tl_set(PyObject* /*self*/, PyObject* args)
{
    int code;
    if (!PyArg_ParseTuple(args, "i", &code)) return NULL;
    TRAPD(err, SetL(code));
    if (err) return Fail(err);
    Py_INCREF(Py_None);
    return Py_None;
}

static const PyMethodDef tl_methods[] = {
    {"languages", (PyCFunction)tl_languages, METH_VARARGS, NULL},
    {"get", (PyCFunction)tl_get, METH_VARARGS, NULL},
    {"set", (PyCFunction)tl_set, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

extern "C" {
DL_EXPORT(void) inittglang(void)
{
    Py_InitModule("tglang", (PyMethodDef*)tl_methods);
}
}
