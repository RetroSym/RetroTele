// draw: the screens as lists of quads. Python fills a list (Begin, Group, Quad, End) and starts
// movements (Set, Anim, Fling); a timer draws the frames. While something moves, Pump() is also
// called between Python's function calls (see tggl.cpp), so a fling keeps its rate while Python
// is busy. A second thread can draw but not show a frame: the 808 ends it (KERN-EXEC 0) in
// eglSwapBuffers, because the window belongs to the main thread.
#ifndef TGGL_DRAW_H
#define TGGL_DRAW_H
#include <e32base.h>
#include <e32std.h>
#include <w32std.h>
#include <fbs.h>
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include "stk.h"

const TInt KVars = 24;          // numbers that move: scroll position, page, menu...
const TInt KLayers = 8;
const TInt KQuads = 900;        // per layer
const TInt KGroups = 48;        // per layer
const TInt KTerms = 4;          // per group
const TInt KSlots = 1200;       // textures
const TInt KClipVar = KVars - 1; // how much of the clip has played, 0..1
const TInt KTexHole = -2;       // a round hole: the clip behind the window shows
const TInt KTexRing = -3;       // a ring along the edge of the box, as long as KClipVar says

enum TAxis { EAxisX, EAxisY, EAxisW, EAxisAlpha };
enum TTexKind { ETexRgb, ETexAlpha, ETexRgba };

struct TTerm { TInt iAxis, iVar; TReal32 iK; };         // axis += k * var

struct TMove
    {
    TInt iN;
    TReal32 iAlpha;
    TTerm iTerm[KTerms];
    };

struct TGroup
    {
    TReal32 iClip[4];           // x1 y1 x2 y2, moves with the layer only
    TMove iMove;
    };

struct TQuad
    {
    TInt iTex, iGroup;          // iTex -1: plain colour
    TReal32 iX, iY, iW, iH;
    TReal32 iU, iV, iUw, iVh;   // part of the texture, pixels
    TUint32 iRgb;
    TReal32 iAlpha, iR;
    };

struct TLayer
    {
    TInt iQuads, iGroups;
    TQuad iQ[KQuads];
    TGroup iG[KGroups];
    };

struct TVar
    {
    TReal32 iAt;
    TInt iKind;                 // 0 still, 1 slowing down to iTo, 2 fling, 3 even speed to iTo
    TReal32 iFrom, iTo, iSpeed, iLo, iHi, iMs;
    TUint32 iT0;
    };

struct TSlot
    {
    TBool iUsed;
    TInt iKind, iW, iH;
    GLuint iName;
    CStk* iStk;                 // a sticker that moves by itself
    };

struct TStats { TInt iFrames, iBusyMs, iWorst, iSlow, iBytes, iTextures, iError; };

class MHole { public: virtual void HoleAt(const TRect& aRect) = 0; };

class CDraw : public CActive
    {
public:
    static CDraw* NewL(RWindow& aWin, const TSize& aSize);
    ~CDraw();
    void Kick();                                        // a frame soon
    void Pump();                                        // a frame now, if one is due
    TBool Memory(TInt& aUsed, TInt& aOwn);              // KB of the chip's own memory: all programs, this one
    TBool Busy() const { return iBusy; }                // something moves
    void Hold(TBool aOn) { iHold += aOn ? 1 : -1; if (!iHold) Kick(); }     // counted
    TInt Texture(const CFbsBitmap& aBmp, const TRect& aPart, TInt aKind, const CFbsBitmap* aMask,
                 const TPoint& aMaskAt);                // slot number or an error
    TInt Sticker(CStk* aStk);                           // the same; takes a sticker that moves, copies another
    void Free(TInt aSlot);
    void Begin() { iRec->iQuads = iRec->iGroups = 0; }
    TInt Group(const TGroup& aGroup);
    TInt Quad(const TQuad& aQuad);
    void End(TInt aLayer);
    void Order(const TInt* aLayers, TInt aCount);
    void LayerMove(TInt aLayer, const TMove& aMove) { iMove[aLayer] = aMove; Kick(); }
    TReal32 Now(TInt aVar) { return At(iVar[aVar], Ms()); }
    void SetVar(TInt aVar, TReal32 aTo);
    void Shift(TInt aVar, TReal32 aBy);
    void Bounds(TInt aVar, TReal32 aLo, TReal32 aHi) { iVar[aVar].iLo = aLo; iVar[aVar].iHi = aHi; }
    void Anim(TInt aVar, TReal32 aTo, TInt aMs, TInt aKind);
    void Fling(TInt aVar, TReal32 aSpeed, TReal32 aLo, TReal32 aHi);
    TBool Moving(TInt aVar) { Now(aVar); return iVar[aVar].iKind != 0; }
    TInt Resize(RWindow& aWin, const TSize& aSize);     // the textures stay
    void Pause(TBool aOn) { iPaused = aOn; if (!aOn) Kick(); }
    void Watch(MHole* aHole) { iHole = aHole; Kick(); }    // told where the hole is, every frame
    void Stats(TStats& aOut);
    static TUint32 Ms() { return User::NTickCount(); }  // 1 ms on the phones with this chip
private:
    CDraw(const TSize& aSize) : CActive(EPriorityHigh), iSize(aSize) { CActiveScheduler::Add(this); }
    void ConstructL(RWindow& aWin);
    void RunL();
    void DoCancel() { iTimer.Cancel(); }
    TInt SetUpGl();
    GLuint Shader(GLenum aType, const char* aSrc);
    TReal32 At(TVar& aVar, TUint32 aNow);
    void Frame();
    void Paint();
    TInt Slot();
    void Play(TUint32 aNow);
    void Apply(const TMove& aMove, TReal32& aX, TReal32& aY, TReal32& aW, TReal32& aAlpha);

    TSize iSize;
    RTimer iTimer;
    TBool iDirty, iPaused, iBusy, iInside;
    TBool iLazy;                                        // waits for the next picture of a sticker only
    TInt iMoving;                                       // stickers that do
    TInt iHold;
    TInt iError;
    EGLDisplay iDpy;
    EGLSurface iSurf;
    EGLContext iCtx;
    EGLConfig iCfg;
    GLuint iProg[3];                                    // plain, round corners, ring
    GLint iUBox[3], iUCrop[3], iUMode[3];
    MHole* iHole;
    GLuint iWhite;
    TLayer* iLayer[KLayers];
    TLayer* iRec;
    TMove iMove[KLayers];
    TInt iOrder[KLayers], iOrders;
    TVar iVar[KVars];
    TSlot iSlot[KSlots];
    TInt iNext;
    TStats iStats;
    TUint32 iLast;                                      // when the last frame was handed over
    };
#endif
