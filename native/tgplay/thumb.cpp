// thumb.cpp: see thumb.h
#include "thumb.h"

CThumb::CThumb(MThumbObserver& aObs, RFs& aFs) : CActive(EPriorityLow), iObs(aObs), iFs(aFs)
{
    CActiveScheduler::Add(this);
}

CThumb* CThumb::NewL(MThumbObserver& aObs, RFs& aFs)
{
    return new (ELeave) CThumb(aObs, aFs);
}

CThumb::~CThumb()
{
    Stop();
}

void CThumb::Stop()
{
    Cancel();
    delete iDec;
    iDec = NULL;
    delete iBmp;
    iBmp = NULL;
}

void CThumb::StartL(const TDesC& aPath, TInt aSide, TInt aTurn, TBool aWhole)
{
    Stop();
    iTurn = aTurn;
    iDec = CImageDecoder::FileNewL(iFs, aPath, CImageDecoder::EOptionAlwaysThread);
    TSize sz;
    TInt e = KErrNotFound;
    if (!aWhole) {
        // the small picture cameras put into their photos, where there is one
        TRAP(e, iDec->SetImageTypeL(CImageDecoder::EImageTypeThumbnail));
        if (e == KErrNone) {
            e = KErrNotFound;
            if (iDec->FrameCount() > 0) {
                sz = iDec->FrameInfo(0).iOverallSizeInPixels;
                if (Min(sz.iWidth, sz.iHeight) >= aSide * 3 / 4)
                    e = KErrNone;
            }
        }
    }
    TInt div = 1;
    if (e != KErrNone) {
        iDec->SetImageTypeL(CImageDecoder::EImageTypeMain);
        sz = iDec->FrameInfo(0).iOverallSizeInPixels;
        TInt side = aWhole ? Max(sz.iWidth, sz.iHeight) : Min(sz.iWidth, sz.iHeight);
        while (div < 8 && side / (div * 2) >= aSide)
            div *= 2;
    }
    TSize small((sz.iWidth + div - 1) / div, (sz.iHeight + div - 1) / div);
    if (small.iWidth < 1 || small.iHeight < 1 || small.iWidth > 8000 || small.iHeight > 8000 ||
        small.iWidth * small.iHeight > 4000000)
        User::Leave(KErrTooBig);
    if (aWhole) {
        iCut = small;
        TInt side = Max(small.iWidth, small.iHeight);
        iOut = small;
        if (side > aSide)
            iOut = TSize(Max(small.iWidth * aSide / side, 1), Max(small.iHeight * aSide / side, 1));
    } else {
        TInt cut = Min(small.iWidth, small.iHeight);
        iCut = TSize(cut, cut);
        iOut = TSize(aSide, aSide);
    }
    if (aTurn == 90 || aTurn == 270)
        iOut = TSize(iOut.iHeight, iOut.iWidth);
    iBmp = new (ELeave) CFbsBitmap;
    User::LeaveIfError(iBmp->Create(small, EColor16MU));
    iDec->Convert(&iStatus, *iBmp, 0);
    SetActive();
}

void CThumb::RunL()
{
    TInt e = iStatus.Int();
    delete iDec;
    iDec = NULL;
    iObs.ThumbDone(e);
}

void CThumb::DoCancel()
{
    if (iDec)
        iDec->Cancel();
}

TInt CThumb::Paint(CFbsBitmap& aTo)
{
    if (!iBmp || IsActive())
        return KErrNotReady;
    TDisplayMode mode = aTo.DisplayMode();
    if ((mode != EColor64K && mode != EColor16M) || aTo.SizeInPixels() != iOut)
        return KErrArgument;
    TSize s = iBmp->SizeInPixels();
    TBool side = iTurn == 90 || iTurn == 270;
    TInt w = side ? iOut.iHeight : iOut.iWidth, h = side ? iOut.iWidth : iOut.iHeight;   // before turning
    TInt x0 = (s.iWidth - iCut.iWidth) / 2, y0 = (s.iHeight - iCut.iHeight) / 2;
    TInt from = CFbsBitmap::ScanLineLength(s.iWidth, EColor16MU);
    TInt to = CFbsBitmap::ScanLineLength(iOut.iWidth, mode);
    TInt stepX = (iCut.iWidth << 8) / w, stepY = (iCut.iHeight << 8) / h;       // 24.8
    TInt halfX = stepX > 256 ? stepX / 2 : 0, halfY = stepY > 256 ? stepY / 2 : 0;
    iBmp->LockHeap();
    const TUint8* src = (const TUint8*)iBmp->DataAddress();
    TUint8* dst = (TUint8*)aTo.DataAddress();
    for (TInt y = 0; y < iOut.iHeight; y++) {
        TUint8* d = dst + y * to;
        for (TInt x = 0; x < iOut.iWidth; x++) {
            TInt a = x, b = y;
            if (iTurn == 90) { a = y; b = h - 1 - x; }
            else if (iTurn == 180) { a = w - 1 - x; b = h - 1 - y; }
            else if (iTurn == 270) { a = w - 1 - y; b = x; }
            TInt u = a * stepX, v = b * stepY;
            TInt cr = 0, cg = 0, cb = 0;
            for (TInt k = 0; k < 4; k++) {               // the mean of four points
                TInt px = x0 + Min((u + (k & 1) * halfX) >> 8, iCut.iWidth - 1);
                TInt py = y0 + Min((v + (k >> 1) * halfY) >> 8, iCut.iHeight - 1);
                TUint32 p = ((const TUint32*)(src + py * from))[px];
                cr += (p >> 16) & 255;
                cg += (p >> 8) & 255;
                cb += p & 255;
            }
            if (mode == EColor64K) {
                *(TUint16*)d = (TUint16)(((cr >> 5) << 11) | ((cg >> 4) << 5) | (cb >> 5));
                d += 2;
            } else {
                d[0] = (TUint8)(cb >> 2);
                d[1] = (TUint8)(cg >> 2);
                d[2] = (TUint8)(cr >> 2);
                d += 3;
            }
        }
    }
    iBmp->UnlockHeap();
    delete iBmp;
    iBmp = NULL;
    return KErrNone;
}
