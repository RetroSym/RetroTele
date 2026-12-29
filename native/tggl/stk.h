// stk: a sticker made ready by tgstick.exe (the file: see tgstick/core.h), a picture at a time.
#ifndef TGGL_STK_H
#define TGGL_STK_H
#include <e32base.h>
#include <f32file.h>

class CStk : public CBase
    {
public:
    static CStk* NewL(RFs& aFs, const TDesC& aPath);    // with its first picture
    ~CStk();
    TInt Next();                                        // the picture after it, the first after the last
    const TUint8* Pixels() const { return iPix; }       // R G B A, multiplied by A
    TInt iW, iH, iFrames, iMs;
    TUint32 iDue;                                       // when the next picture is to show
    TBool iSeen;                                        // drawn in this frame
private:
    CStk() {}
    void OpenL(RFs& aFs, const TDesC& aPath);
    TInt Load(TInt aFrame);
    RFile iFile;
    HBufC8* iAt;                                        // where the pictures begin
    HBufC8* iBuf;
    TUint8* iPix;
    TInt iFrame;
    };
#endif
