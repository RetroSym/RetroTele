// clip: see clip.h
#include "clip.h"
#include <coemain.h>
#include <w32std.h>

const TInt KTickUs = 100000;

CClip* CClip::NewL(const TDesC& aPath, MClipObserver& aObs)
    {
    CClip* s = new (ELeave) CClip(aObs);
    CleanupStack::PushL(s);
    s->ConstructL(aPath);
    CleanupStack::Pop(s);
    return s;
    }

void CClip::ConstructL(const TDesC& aPath)
    {
    CreateWindowL();
    Window().SetBackgroundColor(KRgbBlack);
    iAt = TRect(TPoint(0, 0), TSize(240, 240));
    SetRect(iAt);
    MakeVisible(EFalse);                    // until there is a hole to look through
    ActivateL();
    iTick = CPeriodic::NewL(CActive::EPriorityStandard);
    iVp = CVideoPlayerUtility::NewL(*this, EMdaPriorityNormal, EMdaPriorityPreferenceTimeAndQuality,
                                    iCoeEnv->WsSession(), *iCoeEnv->ScreenDevice(), Window(), iAt, iAt);
    iVp->OpenFileL(aPath);
    }

CClip::~CClip()
    {
    delete iTick;
    if (iVp)
        {
        iVp->Stop();
        iVp->Close();
        delete iVp;
        }
    }

void CClip::Draw(const TRect&) const
    {
    CWindowGc& gc = SystemGc();
    gc.SetBrushColor(KRgbBlack);
    gc.Clear();
    }

void CClip::Fit()
    {
    if (!iReady) return;
    TSize f;
    CCoeEnv* env = iCoeEnv;
    TRAP_IGNORE(
        iVp->SetDisplayWindowL(env->WsSession(), *env->ScreenDevice(), Window(), iAt, iAt);
        iVp->VideoFrameSizeL(f);
        if (f.iWidth > 0 && f.iHeight > 0)
            {
            // fills the circle: what is wider than the square is cut off
            TReal32 k = Max(100.0f * iAt.Width() / f.iWidth, 100.0f * iAt.Height() / f.iHeight);
            iVp->SetScaleFactorL(k, k, ETrue);
            });
    }

void CClip::Place(const TRect& aScreen)
    {
    TBool first = !IsVisible();
    if (aScreen == iAt && !first) return;
    TBool size = aScreen.Size() != iAt.Size();
    iAt = aScreen;
    SetRect(iAt);
    if (first)
        {
        Window().SetOrdinalPosition(1);     // behind the chip's window, before the app's canvas
        MakeVisible(ETrue);
        DrawNow();
        }
    if (first || size) Fit();
    iCoeEnv->WsSession().Flush();
    }

void CClip::Volume(TInt aPercent)
    {
    if (iReady) TRAP_IGNORE(iVp->SetVolumeL(iVp->MaxVolume() * aPercent / 100));
    }

TInt CClip::PosMs()
    {
    if (iReady && iOn) TRAP_IGNORE(iPos = (TInt)(iVp->PositionL().Int64() / 1000));
    return iPos;
    }

void CClip::Play()
    {
    if (!iReady || iOn) return;
    iVp->Play();
    iOn = ETrue;
    iTick->Cancel();
    iTick->Start(KTickUs, KTickUs, TCallBack(Tick, this));
    }

void CClip::Pause()
    {
    if (!iOn) return;
    PosMs();
    iOn = EFalse;
    iTick->Cancel();
    TRAP_IGNORE(iVp->PauseL());
    }

void CClip::Seek(TInt aMs)
    {
    if (!iReady) return;
    if (iOn) TRAP_IGNORE(iVp->PauseL());        // the 808 seeks only while it stands still
    TRAP_IGNORE(iVp->SetPositionL(TTimeIntervalMicroSeconds((TInt64)aMs * 1000)));
    iPos = aMs;
    if (iOn) iVp->Play();
    }

TInt CClip::Tick(TAny* aSelf)
    {
    CClip* s = static_cast<CClip*>(aSelf);
    TInt ms = s->PosMs();
    if (++s->iTicks % 20 == 0) User::ResetInactivityTime();        // the light stays on
    if (!s->iOut && ms > 0)
        {
        s->iOut = ETrue;
        s->iObs.ClipEvent(1, KErrNone, ms);
        }
    else s->iObs.ClipEvent(3, KErrNone, ms);
    return 1;
    }

void CClip::Fail(TInt aErr)
    {
    iOn = EFalse;
    iTick->Cancel();
    iObs.ClipEvent(2, aErr, 0);
    }

void CClip::MvpuoOpenComplete(TInt aError)
    {
    if (aError != KErrNone) Fail(aError);
    else iVp->Prepare();
    }

void CClip::MvpuoPrepareComplete(TInt aError)
    {
    if (aError != KErrNone) { Fail(aError); return; }
    iReady = ETrue;
    TRAP_IGNORE(iMs = (TInt)(iVp->DurationL().Int64() / 1000));
    Fit();
    iObs.ClipEvent(0, KErrNone, iMs);
    }

void CClip::MvpuoPlayComplete(TInt aError) { Fail(aError); }
