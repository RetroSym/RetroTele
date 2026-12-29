#include "stk.h"

static TUint U16(const TUint8* p) { return p[0] | p[1] << 8; }
static TUint U32(const TUint8* p) { return U16(p) | U16(p + 2) << 16; }

CStk* CStk::NewL(RFs& aFs, const TDesC& aPath)
    {
    CStk* s = new (ELeave) CStk;
    CleanupStack::PushL(s);
    s->OpenL(aFs, aPath);
    CleanupStack::Pop();
    return s;
    }

CStk::~CStk()
    {
    iFile.Close();
    delete iAt;
    delete iBuf;
    User::Free(iPix);
    }

void CStk::OpenL(RFs& aFs, const TDesC& aPath)
    {
    User::LeaveIfError(iFile.Open(aFs, aPath, EFileRead | EFileShareReadersOnly));
    TBuf8<12> h;
    User::LeaveIfError(iFile.Read(h));
    if (h.Length() < 12 || h.Left(4) != _L8("STK1")) User::Leave(KErrCorrupt);
    iW = U16(h.Ptr() + 4); iH = U16(h.Ptr() + 6); iFrames = U16(h.Ptr() + 8); iMs = U16(h.Ptr() + 10);
    if (iW < 1 || iH < 1 || iW > 512 || iH > 512 || iFrames < 1 || iFrames > 400) User::Leave(KErrCorrupt);
    TInt n = (iFrames + 1) * 4, size = 0, most = 0;
    User::LeaveIfError(iFile.Size(size));
    iAt = HBufC8::NewL(n);
    TPtr8 at = iAt->Des();
    User::LeaveIfError(iFile.Read(at, n));
    if (at.Length() < n) User::Leave(KErrCorrupt);
    for (TInt i = 0; i < iFrames; i++)
        {
        TUint a = U32(iAt->Ptr() + i * 4), b = U32(iAt->Ptr() + i * 4 + 4);
        if (b < a || b > (TUint)size) User::Leave(KErrCorrupt);
        most = Max(most, (TInt)(b - a));
        }
    iBuf = HBufC8::NewL(most + 4);
    iPix = (TUint8*)User::AllocL(iW * iH * 4);
    User::LeaveIfError(Load(0));
    if (iFrames == 1) iFile.Close();
    }

TInt CStk::Next()
    {
    iFrame = iFrame + 1 < iFrames ? iFrame + 1 : 0;
    return Load(iFrame);
    }

TInt CStk::Load(TInt aFrame)
    {
    TInt from = U32(iAt->Ptr() + aFrame * 4), n = U32(iAt->Ptr() + aFrame * 4 + 4) - from;
    TPtr8 d = iBuf->Des();
    d.Zero();
    if (n)
        {
        TInt e = iFile.Read(from, d, n);
        if (e || d.Length() != n) return e ? e : KErrCorrupt;
        }
    if (!aFrame) Mem::FillZ(iPix, iW * iH * 4);
    const TUint8* p = d.Ptr();
    const TUint8* end = p + n;
    TUint32* o = (TUint32*)iPix;
    TUint32* stop = o + iW * iH;
    while (end - p >= 4)
        {
        TInt skip = U16(p), c = U16(p + 2);
        p += 4;
        TBool same = c & 0x8000;
        c &= 0x7FFF;
        if (skip + c > stop - o || end - p < (same ? 4 : c * 4)) return KErrCorrupt;
        o += skip;
        if (same)
            {
            TUint32 v = U32(p);
            p += 4;
            while (c--) *o++ = v;
            }
        else
            {
            Mem::Copy(o, p, c * 4);
            p += c * 4;
            o += c;
            }
        }
    return KErrNone;
    }
