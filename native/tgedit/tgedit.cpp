/*
 * tgedit.pyd: gives the PyS60 1.4.5 appuifw.Text editor the system edit menu
 * (pencil key: Special characters, Dictionary, Number mode, Input language).
 *
 * Why it is missing: PyS60's top-level container (CAmarettoContainer, Container.cpp)
 * never calls SetMopParent(appUi), so the editor's CAknEdwinState finds no CEikMenuBar
 * through the object-provider chain and the FEP has no menu bar to open the edit menu in.
 *
 *   enable() -> 1 the editor now has the menu bar (the pencil key works),
 *               0 the app body is not a text editor, negative: Symbian error
 *   show()   -> 1 the edit menu is on screen, 0 it is not (simulated short pencil key
 *               press, in-process, no capability), negative: Symbian error
 */
#include <e32std.h>
#include <e32keys.h>
#include <eikenv.h>
#include <eikappui.h>
#include <eikmenub.h>
#include <coeinput.h>
#include <fepbase.h>
#include <aknedsts.h>
#include "Python.h"

static TInt EnableL(CAknEdwinState*& aSt)   // no writable static data: aSt returns the state
{
    aSt = NULL;
    CEikonEnv* env = CEikonEnv::Static();
    CEikAppUi* ui = env ? env->EikAppUi() : NULL;
    if (!ui) return KErrNotReady;
    CCoeControl* top = ui->TopFocusedControl();      // PyS60's container (the only control it stacks)
    if (!top || top->Parent() || top->CountComponentControls() < 1) return 0;
    CCoeControl* body = top->ComponentControl(0);      // appuifw.app.body
    if (!body) return 0;
    MCoeFepAwareTextEditor* ed = body->InputCapabilities().FepAwareTextEditor();
    MCoeFepAwareTextEditor_Extension1* ext = ed ? ed->Extension1() : NULL;
    CAknEdwinState* st = ext ? static_cast<CAknEdwinState*>(ext->State(KNullUid)) : NULL;
    if (!st) return 0;
    top->SetMopParent(ui);        // the documented rule for top-level controls
    body->SetMopParent(top);
    if (!st->ObjectProvider()) st->SetObjectProvider(body);
    st->SetMenu();                // look the menu bar up again, now that the chain reaches the app UI
    if (!st->MenuBar()) return 0;
    aSt = st;
    return 1;
}

static TInt ShowL()
{
    CAknEdwinState* st;
    TInt r = EnableL(st);
    if (r <= 0) return r;
    CEikMenuBar* mb = st->MenuBar();
    if (mb->IsDisplayed()) return 0;
    CEikonEnv* env = CEikonEnv::Static();
    TKeyEvent k;
    k.iCode = 0;
    k.iScanCode = EStdKeyLeftShift;                   // the pencil key (key_codes.EScancodeEdit)
    k.iModifiers = EModifierLeftShift | EModifierShift;
    k.iRepeats = 0;
    env->SimulateKeyEventL(k, EEventKeyDown);         // goes through HandleWsEventL, FEP first
    k.iCode = EKeyLeftShift;                          // key_codes.EKeyEdit
    env->SimulateKeyEventL(k, EEventKey);
    k.iCode = 0;
    k.iModifiers = 0;
    env->SimulateKeyEventL(k, EEventKeyUp);
    return mb->IsDisplayed() ? 1 : 0;
}

static PyObject* te_enable(PyObject* /*self*/, PyObject* /*args*/)
{
    TInt r = 0;
    CAknEdwinState* st;
    TRAPD(err, r = EnableL(st));
    return Py_BuildValue("i", err ? err : r);
}

static PyObject* te_show(PyObject* /*self*/, PyObject* /*args*/)
{
    TInt r = 0;
    TRAPD(err, r = ShowL());
    return Py_BuildValue("i", err ? err : r);
}

static const PyMethodDef te_methods[] = {
    {"enable", (PyCFunction)te_enable, METH_VARARGS, NULL},
    {"show", (PyCFunction)te_show, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

extern "C" {
DL_EXPORT(void) inittgedit(void)
{
    Py_InitModule("tgedit", (PyMethodDef*)te_methods);
}
}
