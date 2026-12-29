// Photos made smaller: squares for the gallery, whole ones for sending. Decoded at an
// eighth to full size on a thread of the phone.
#ifndef RT_THUMB_H
#define RT_THUMB_H
#include <e32base.h>
#include <f32file.h>
#include <fbs.h>
#include <imageconversion.h>

class MThumbObserver
{
public:
    virtual void ThumbDone(TInt aError) = 0;
};

class CThumb : public CActive
{
public:
    static CThumb* NewL(MThumbObserver& aObs, RFs& aFs);
    ~CThumb();
    // aSide: pixels of the square, or with aWhole the longest side the picture may have;
    // aTurn: 0, 90, 180, 270 clockwise
    void StartL(const TDesC& aPath, TInt aSide, TInt aTurn, TBool aWhole);
    void Stop();
    TSize Size() const { return iOut; }      // of the bitmap for Paint, 64K or 16M colours
    TInt Paint(CFbsBitmap& aTo);

private:
    CThumb(MThumbObserver& aObs, RFs& aFs);
    virtual void RunL();
    virtual void DoCancel();
    MThumbObserver& iObs;
    RFs& iFs;
    CImageDecoder* iDec;
    CFbsBitmap* iBmp;
    TInt iTurn;
    TSize iOut, iCut;       // the size wanted, and the part of the decoded picture for it
};
#endif
