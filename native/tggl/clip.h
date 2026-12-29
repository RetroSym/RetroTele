// clip: a video that plays behind the chip's window, which leaves a hole for it. The window
// follows the hole on every frame.
#ifndef TGGL_CLIP_H
#define TGGL_CLIP_H
#include <coecntrl.h>
#include <videoplayer.h>

class MClipObserver
    {
public:
    // 0 open (aMs: its length), 1 the first picture is out, 2 ended or failed,
    // 3 every 100 ms: where it is
    virtual void ClipEvent(TInt aWhat, TInt aErr, TInt aMs) = 0;
    };

class CClip : public CCoeControl, public MVideoPlayerUtilityObserver
    {
public:
    static CClip* NewL(const TDesC& aPath, MClipObserver& aObs);
    ~CClip();
    void Play();
    void Pause();
    void Seek(TInt aMs);
    void Volume(TInt aPercent);
    void Place(const TRect& aScreen);       // on every frame that shows the hole
    TInt PosMs();
    TInt LengthMs() const { return iMs; }
private:
    CClip(MClipObserver& aObs) : iObs(aObs) {}
    void ConstructL(const TDesC& aPath);
    void Draw(const TRect& aRect) const;
    void Fit();
    void Fail(TInt aErr);
    static TInt Tick(TAny* aSelf);
    void MvpuoOpenComplete(TInt aError);
    void MvpuoPrepareComplete(TInt aError);
    void MvpuoFrameReady(CFbsBitmap&, TInt) {}
    void MvpuoPlayComplete(TInt aError);
    void MvpuoEvent(const TMMFEvent&) {}

    MClipObserver& iObs;
    CVideoPlayerUtility* iVp;
    CPeriodic* iTick;
    TInt iMs, iPos, iTicks;
    TBool iReady, iOn, iOut;
    TRect iAt;
    };
#endif
