// draw: see draw.h
#include "draw.h"
#include <math.h>

static const char KVs[] =
    "attribute vec2 a_pos; attribute vec2 a_uv; attribute vec4 a_col;"
    "uniform vec4 u_crop;"
    "varying vec2 v_uv; varying vec2 v_tex; varying vec4 v_col;"
    "void main() { gl_Position = vec4(a_pos, 0.0, 1.0); v_uv = a_uv;"
    "  v_tex = a_uv * u_crop.xy + u_crop.zw; v_col = a_col; }";
// colours are premultiplied; u_mode 1: the texture holds only how solid each pixel is
static const char KFsPlain[] =
    "precision mediump float;"
    "uniform sampler2D u_tex; uniform float u_mode;"
    "varying vec2 v_uv; varying vec2 v_tex; varying vec4 v_col;"
    "void main() { vec4 t = texture2D(u_tex, v_tex); gl_FragColor = mix(t, vec4(t.a), u_mode) * v_col; }";
static const char KFsRound[] =
    "precision mediump float;"
    "uniform sampler2D u_tex; uniform float u_mode; uniform vec4 u_box;"
    "varying vec2 v_uv; varying vec2 v_tex; varying vec4 v_col;"
    "void main() {"
    "  vec2 q = abs(v_uv - 0.5) * u_box.xy - (0.5 * u_box.xy - u_box.z);"
    "  float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - u_box.z;"
    "  vec4 t = texture2D(u_tex, v_tex);"
    "  gl_FragColor = mix(t, vec4(t.a), u_mode) * v_col * clamp(0.5 - d, 0.0, 1.0);"
    "}";

// u_box: size, how much of the ring (0..1), how thick
static const char KFsRing[] =
    "precision mediump float;"
    "uniform sampler2D u_tex; uniform float u_mode; uniform vec4 u_box;"
    "varying vec2 v_uv; varying vec2 v_tex; varying vec4 v_col;"
    "void main() {"
    "  vec2 p = (v_uv - 0.5) * u_box.xy;"
    "  float d = abs(length(p) - 0.5 * (u_box.x - u_box.w) + 1.0) - 0.5 * u_box.w;"
    "  float a = atan(p.x, -p.y) / 6.28318;"
    "  if (a < 0.0) a += 1.0;"
    "  gl_FragColor = v_col * clamp(0.5 - d, 0.0, 1.0) * step(a, u_box.z);"
    "}";

const TReal32 KFriction = 3.2189f;      // speed left after 1 s: 4 %, as in tgui.glide

const TInt KFrameMs = 12;         // the swap waits for the screen, 16.7 ms

CDraw* CDraw::NewL(RWindow& aWin, const TSize& aSize)
    {
    CDraw* s = new (ELeave) CDraw(aSize);
    CleanupStack::PushL(s);
    s->ConstructL(aWin);
    CleanupStack::Pop(s);
    return s;
    }

void CDraw::ConstructL(RWindow& aWin)
    {
    for (TInt i = 0; i < KLayers; i++)
        {
        iLayer[i] = new (ELeave) TLayer;
        iLayer[i]->iQuads = iLayer[i]->iGroups = 0;
        iMove[i].iAlpha = 1;
        }
    iRec = new (ELeave) TLayer;
    Begin();
    User::LeaveIfError(iTimer.CreateLocal());
    iDpy = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    if (iDpy == EGL_NO_DISPLAY || !eglInitialize(iDpy, NULL, NULL)) User::Leave(KErrNotSupported);
    eglBindAPI(EGL_OPENGL_ES_API);
    const EGLint attr[] = { EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
        EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE };
    EGLint n = 0;
    if (!eglChooseConfig(iDpy, attr, &iCfg, 1, &n) || n < 1) User::Leave(KErrNotSupported);
    iSurf = eglCreateWindowSurface(iDpy, iCfg, &aWin, NULL);
    if (iSurf == EGL_NO_SURFACE) User::Leave(KErrNotSupported);
    User::LeaveIfError(SetUpGl());
    }

CDraw::~CDraw()
    {
    Cancel();
    iTimer.Close();
    if (iDpy != EGL_NO_DISPLAY)
        {
        eglMakeCurrent(iDpy, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        if (iCtx != EGL_NO_CONTEXT) eglDestroyContext(iDpy, iCtx);
        if (iSurf != EGL_NO_SURFACE) eglDestroySurface(iDpy, iSurf);
        eglTerminate(iDpy);
        }
    for (TInt i = 0; i < KSlots; i++) if (iSlot[i].iUsed) delete iSlot[i].iStk;
    for (TInt i = 0; i < KLayers; i++) delete iLayer[i];
    delete iRec;
    }

TInt CDraw::Resize(RWindow& aWin, const TSize& aSize)
    {
    eglMakeCurrent(iDpy, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroySurface(iDpy, iSurf);
    iSurf = eglCreateWindowSurface(iDpy, iCfg, &aWin, NULL);
    if (iSurf == EGL_NO_SURFACE || !eglMakeCurrent(iDpy, iSurf, iSurf, iCtx)) return iError = -(TInt)eglGetError();
    eglSwapInterval(iDpy, 1);
    iSize = aSize;
    glViewport(0, 0, iSize.iWidth, iSize.iHeight);
    return KErrNone;
    }

// ------------------------------------------------------------------ textures and lists

static void Smooth()
    {
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    }

static void Row565(const TUint8* aSrc, TDisplayMode aMode, TInt aX, TInt aW, TUint16* aOut)
    {
    if (aMode == EColor64K) { Mem::Copy(aOut, aSrc + aX * 2, aW * 2); return; }
    TInt step = aMode == EColor16M ? 3 : 4;
    const TUint8* p = aSrc + aX * step;
    for (TInt i = 0; i < aW; i++, p += step) aOut[i] = (TUint16)(((p[2] >> 3) << 11) | ((p[1] >> 2) << 5) | (p[0] >> 3));
    }

TInt CDraw::Slot()
    {
    for (TInt i = 0; i < KSlots; i++) { TInt k = (iNext + i) % KSlots; if (!iSlot[k].iUsed) return k; }
    return KErrNoMemory;
    }

TInt CDraw::Sticker(CStk* aStk)
    {
    if (iError) return iError;
    TInt at = Slot();
    if (at < 0) return at;
    TSlot& s = iSlot[at];
    glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
    glGenTextures(1, &s.iName);
    glBindTexture(GL_TEXTURE_2D, s.iName);
    Smooth();
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, aStk->iW, aStk->iH, 0, GL_RGBA, GL_UNSIGNED_BYTE, aStk->Pixels());
    if (glGetError() != GL_NO_ERROR) { glDeleteTextures(1, &s.iName); return KErrNoMemory; }
    s.iKind = ETexRgba; s.iW = aStk->iW; s.iH = aStk->iH;
    s.iUsed = ETrue;
    s.iStk = NULL;
    if (aStk->iFrames > 1) { s.iStk = aStk; iMoving++; }
    iStats.iBytes += s.iW * s.iH * 4;
    iStats.iTextures++;
    iNext = at + 1;
    return at;
    }

// the stickers that were on the screen in the last frame go on
void CDraw::Play(TUint32 aNow)
    {
    for (TInt i = 0; i < KSlots && iMoving; i++)
        {
        CStk* k = iSlot[i].iUsed ? iSlot[i].iStk : NULL;
        if (!k || !k->iSeen) continue;
        k->iSeen = EFalse;
        if ((TInt)(aNow - k->iDue) < 0) continue;
        // late ones do not hurry
        k->iDue = (TInt)(aNow - k->iDue) > k->iMs ? aNow + k->iMs : k->iDue + k->iMs;
        if (k->Next()) { delete k; iSlot[i].iStk = NULL; iMoving--; continue; }      // stands still from now on
        glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
        glBindTexture(GL_TEXTURE_2D, iSlot[i].iName);
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, k->iW, k->iH, GL_RGBA, GL_UNSIGNED_BYTE, k->Pixels());
        }
    }

TInt CDraw::Texture(const CFbsBitmap& aBmp, const TRect& aPart, TInt aKind, const CFbsBitmap* aMask, const TPoint& aMaskAt)
    {
    TSize bs = aBmp.SizeInPixels();
    TInt w = aPart.Width(), h = aPart.Height();
    TDisplayMode m = aBmp.DisplayMode();
    if (w < 1 || h < 1 || w > 2048 || h > 2048 || aPart.iTl.iX < 0 || aPart.iTl.iY < 0 ||
        aPart.iBr.iX > bs.iWidth || aPart.iBr.iY > bs.iHeight) return KErrArgument;
    if (aKind == ETexAlpha ? m != EGray256 : (m != EColor64K && m != EColor16M && m != EColor16MU && m != EColor16MA && m != EColor16MAP))
        return KErrNotSupported;
    if (aMask)
        {
        TSize ms = aMask->SizeInPixels();
        if (aMask->DisplayMode() != EGray256 || aMaskAt.iX < 0 || aMaskAt.iY < 0 || aMaskAt.iX + w > ms.iWidth || aMaskAt.iY + h > ms.iHeight)
            return KErrNotSupported;
        }
    if (iError) return iError;
    TInt at = Slot();
    if (at < 0) return KErrNoMemory;
    TInt bpp = aKind == ETexAlpha ? 1 : aKind == ETexRgb ? 2 : 4;
    TInt stride = aBmp.DataStride();
    // rows that lie in the bitmap as the chip wants them go up without a copy
    TBool plain = !aPart.iTl.iX && ((aKind == ETexRgb && m == EColor64K && stride == ((w * 2 + 3) & ~3)) ||
                                    (aKind == ETexAlpha && stride == ((w + 3) & ~3)));
    TUint8* bits = NULL;
    if (!plain)
        {
        bits = (TUint8*)User::Alloc(w * h * bpp);
        if (!bits) return KErrNoMemory;
        }
    aBmp.LockHeap();
    const TUint8* src = (const TUint8*)aBmp.DataAddress();
    const TUint8* ma = aMask ? (const TUint8*)aMask->DataAddress() : NULL;
    TInt ms = aMask ? aMask->DataStride() : 0;
    for (TInt y = 0; y < h && !plain; y++)
        {
        const TUint8* s = src + (aPart.iTl.iY + y) * stride;
        TUint8* d = bits + y * w * bpp;
        if (aKind == ETexAlpha) Mem::Copy(d, s + aPart.iTl.iX, w);
        else if (aKind == ETexRgb) Row565(s, m, aPart.iTl.iX, w, (TUint16*)d);
        else
            {
            const TUint8* a = ma + (aMaskAt.iY + y) * ms + aMaskAt.iX;
            TInt step = m == EColor64K ? 2 : m == EColor16M ? 3 : 4;
            const TUint8* p = s + aPart.iTl.iX * step;
            for (TInt x = 0; x < w; x++, p += step, d += 4)
                {
                TUint r, g, b, q = a[x];
                if (step == 2)
                    {
                    TUint c = *(const TUint16*)p;
                    r = (c >> 11) & 31; g = (c >> 5) & 63; b = c & 31;
                    r = (r << 3) | (r >> 2); g = (g << 2) | (g >> 4); b = (b << 3) | (b >> 2);
                    }
                else { r = p[2]; g = p[1]; b = p[0]; }
                d[0] = (TUint8)(r * q / 255); d[1] = (TUint8)(g * q / 255); d[2] = (TUint8)(b * q / 255); d[3] = (TUint8)q;
                }
            }
        }
    TSlot& s = iSlot[at];
    const TAny* px = plain ? src + aPart.iTl.iY * stride : bits;
    glPixelStorei(GL_UNPACK_ALIGNMENT, plain ? 4 : 1);
    glGenTextures(1, &s.iName);
    glBindTexture(GL_TEXTURE_2D, s.iName);
    Smooth();
    if (aKind == ETexAlpha) glTexImage2D(GL_TEXTURE_2D, 0, GL_ALPHA, w, h, 0, GL_ALPHA, GL_UNSIGNED_BYTE, px);
    else if (aKind == ETexRgb) glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, w, h, 0, GL_RGB, GL_UNSIGNED_SHORT_5_6_5, px);
    else glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, px);
    aBmp.UnlockHeap();
    User::Free(bits);
    if (glGetError() != GL_NO_ERROR) { glDeleteTextures(1, &s.iName); return KErrNoMemory; }
    s.iKind = aKind; s.iW = w; s.iH = h;
    s.iStk = NULL;
    s.iUsed = ETrue;
    iStats.iBytes += w * h * bpp;
    iStats.iTextures++;
    iNext = at + 1;
    return at;
    }

void CDraw::Free(TInt aSlot)
    {
    if (aSlot < 0 || aSlot >= KSlots || !iSlot[aSlot].iUsed) return;
    TSlot& s = iSlot[aSlot];
    glDeleteTextures(1, &s.iName);
    s.iUsed = EFalse;
    if (s.iStk) { delete s.iStk; s.iStk = NULL; iMoving--; }
    iStats.iBytes -= s.iW * s.iH * (s.iKind == ETexAlpha ? 1 : s.iKind == ETexRgb ? 2 : 4);
    iStats.iTextures--;
    }

TInt CDraw::Group(const TGroup& aGroup)
    {
    if (iRec->iGroups >= KGroups) return KErrOverflow;
    iRec->iG[iRec->iGroups++] = aGroup;
    return KErrNone;
    }

TInt CDraw::Quad(const TQuad& aQuad)
    {
    if (iRec->iQuads >= KQuads || !iRec->iGroups) return KErrOverflow;
    TQuad& q = iRec->iQ[iRec->iQuads++];
    q = aQuad;
    q.iGroup = iRec->iGroups - 1;
    return KErrNone;
    }

void CDraw::End(TInt aLayer)
    {
    TLayer* l = iLayer[aLayer];
    iLayer[aLayer] = iRec;
    iRec = l;
    Begin();
    Kick();
    }

void CDraw::Order(const TInt* aLayers, TInt aCount)
    {
    for (TInt i = 0; i < aCount; i++) iOrder[i] = aLayers[i];
    iOrders = aCount;
    Kick();
    }

// ------------------------------------------------------------------ movements

void CDraw::SetVar(TInt aVar, TReal32 aTo) { iVar[aVar].iKind = 0; iVar[aVar].iAt = aTo; Kick(); }

void CDraw::Shift(TInt aVar, TReal32 aBy)
    {
    TVar& v = iVar[aVar];
    v.iAt += aBy; v.iFrom += aBy; v.iTo += aBy;
    Kick();
    }

void CDraw::Anim(TInt aVar, TReal32 aTo, TInt aMs, TInt aKind)
    {
    TVar& v = iVar[aVar];
    v.iFrom = Now(aVar);
    v.iTo = aTo;
    v.iMs = Max(1, aMs);
    v.iKind = aKind;
    v.iT0 = Ms();
    Kick();
    }

void CDraw::Fling(TInt aVar, TReal32 aSpeed, TReal32 aLo, TReal32 aHi)
    {
    TVar& v = iVar[aVar];
    v.iFrom = Now(aVar);
    v.iSpeed = aSpeed;
    v.iLo = aLo; v.iHi = aHi;
    v.iKind = 2;
    v.iT0 = Ms();
    Kick();
    }

TReal32 CDraw::At(TVar& v, TUint32 aNow)
    {
    if (!v.iKind) return v.iAt;
    TReal32 t = (TReal32)(TInt)(aNow - v.iT0);
    if (t < 0) t = 0;
    if (v.iKind == 2)
        {
        TReal32 left = expf(-KFriction * t / 1000);
        v.iAt = v.iFrom + v.iSpeed * (1 - left) / KFriction;
        TReal32 sp = v.iSpeed * left;
        if (v.iAt <= v.iLo && sp <= 0) { v.iAt = v.iLo; v.iKind = 0; }
        else if (v.iAt >= v.iHi && sp >= 0) { v.iAt = v.iHi; v.iKind = 0; }
        else if (sp < 20 && sp > -20) v.iKind = 0;
        return v.iAt;
        }
    TReal32 f = t / v.iMs;
    if (f >= 1) { v.iAt = v.iTo; v.iKind = 0; return v.iAt; }
    TReal32 r = 1 - f;
    TReal32 e = v.iKind == 3 ? f : 1 - r * r * r;
    v.iAt = v.iFrom + (v.iTo - v.iFrom) * e;
    return v.iAt;
    }

// ------------------------------------------------------------------ frames

void CDraw::Kick()
    {
    iDirty = ETrue;
    if (IsActive() && iLazy) Cancel();
    iLazy = EFalse;
    if (IsActive() || iPaused || iHold || iInside) return;
    TInt wait = KFrameMs - (TInt)(Ms() - iLast);
    iTimer.HighRes(iStatus, wait > 0 && wait <= KFrameMs ? wait * 1000 : 100);
    SetActive();
    }

void CDraw::RunL() { if (!iPaused && !iHold) Frame(); }

void CDraw::Pump()
    {
    if (iInside || iPaused || iHold || (!iBusy && !iDirty) || (TInt)(Ms() - iLast) < KFrameMs) return;
    Frame();
    }

void CDraw::Frame()
    {
    if (iError) return;
    iInside = ETrue;
    TUint32 now = Ms();
    TBool was = iBusy;
    iBusy = EFalse;
    for (TInt i = 0; i < KVars; i++) { At(iVar[i], now); if (iVar[i].iKind) iBusy = ETrue; }
    iDirty = EFalse;
    if (iMoving) Play(now);
    Paint();
    if (!eglSwapBuffers(iDpy, iSurf)) iError = -(TInt)eglGetError();      // the app goes back to its own painting
    TUint32 end = Ms();
    if (was)
        {
        TInt gap = end - iLast;
        iStats.iFrames++;
        iStats.iBusyMs += gap;
        iStats.iWorst = Max(iStats.iWorst, gap);
        if (gap > 25) iStats.iSlow++;
        }
    iLast = end;
    iInside = EFalse;
    if (iBusy) { Kick(); return; }
    TInt wait = KMaxTInt;
    for (TInt i = 0; i < KSlots && iMoving; i++)
        if (iSlot[i].iUsed && iSlot[i].iStk && iSlot[i].iStk->iSeen) wait = Min(wait, (TInt)(iSlot[i].iStk->iDue - end));
    if (wait == KMaxTInt || IsActive() || iPaused || iHold) return;
    iLazy = ETrue;
    iTimer.HighRes(iStatus, Max(KFrameMs, wait) * 1000);
    SetActive();
    }

TBool CDraw::Memory(TInt& aUsed, TInt& aOwn)
    {
    typedef EGLBoolean (*TQuery)(EGLDisplay, EGLint, EGLint*, EGLint, EGLint*);
    const TInt KMax = 1024;
    aUsed = aOwn = 0;
    TQuery q = (TQuery)eglGetProcAddress("eglQueryProfilingDataNOK");
    EGLint* d = q ? new EGLint[KMax] : NULL;
    if (!d) return EFalse;
    EGLint n = 0;
    if (!q(iDpy, 3, d, KMax, &n)) n = 0;
    TUint32 me = (TUint32)RProcess().Id().Id(), id = 0;
    for (TInt i = 0; i + 1 < Min((TInt)n, KMax); i += 2)
        {
        if (d[i] == 0x3071) aUsed = d[i + 1] / 1024;
        else if (d[i] == 0x3072) { id = d[i + 1]; i++; }                 // a 64-bit id: one more number
        else if ((d[i] == 0x3073 || d[i] == 0x3074) && id == me) aOwn += d[i + 1] / 1024;
        }
    delete[] d;
    return n > 0;
    }

void CDraw::Stats(TStats& aOut)
    {
    aOut = iStats;
    aOut.iError = iError;
    iStats.iFrames = iStats.iBusyMs = iStats.iWorst = iStats.iSlow = 0;
    }

void CDraw::Apply(const TMove& aMove, TReal32& aX, TReal32& aY, TReal32& aW, TReal32& aAlpha)
    {
    aAlpha *= aMove.iAlpha;
    for (TInt i = 0; i < aMove.iN; i++)
        {
        const TTerm& t = aMove.iTerm[i];
        TReal32 d = t.iK * iVar[t.iVar].iAt;
        if (t.iAxis == EAxisX) aX += d;
        else if (t.iAxis == EAxisY) aY += d;
        else if (t.iAxis == EAxisW) aW += d;
        else aAlpha *= Max(0.0f, Min(1.0f, d));
        }
    }

GLuint CDraw::Shader(GLenum aType, const char* aSrc)
    {
    GLuint sh = glCreateShader(aType);
    glShaderSource(sh, 1, &aSrc, NULL);
    glCompileShader(sh);
    GLint ok = 0;
    glGetShaderiv(sh, GL_COMPILE_STATUS, &ok);
    return ok ? sh : 0;
    }

TInt CDraw::SetUpGl()
    {
    const EGLint ca[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
    iCtx = eglCreateContext(iDpy, iCfg, EGL_NO_CONTEXT, ca);
    if (iCtx == EGL_NO_CONTEXT || !eglMakeCurrent(iDpy, iSurf, iSurf, iCtx)) return -(TInt)eglGetError();
    eglSwapInterval(iDpy, 1);
    GLuint vs = Shader(GL_VERTEX_SHADER, KVs);
    for (TInt i = 0; i < 3; i++)
        {
        GLuint fs = Shader(GL_FRAGMENT_SHADER, i == 2 ? KFsRing : i ? KFsRound : KFsPlain);
        if (!vs || !fs) return KErrGeneral;
        GLuint p = glCreateProgram();
        glAttachShader(p, vs);
        glAttachShader(p, fs);
        glBindAttribLocation(p, 0, "a_pos");
        glBindAttribLocation(p, 1, "a_uv");
        glBindAttribLocation(p, 2, "a_col");
        glLinkProgram(p);
        GLint ok = 0;
        glGetProgramiv(p, GL_LINK_STATUS, &ok);
        if (!ok) return KErrGeneral;
        iProg[i] = p;
        iUCrop[i] = glGetUniformLocation(p, "u_crop");
        iUMode[i] = glGetUniformLocation(p, "u_mode");
        iUBox[i] = glGetUniformLocation(p, "u_box");
        }
    for (TInt i = 0; i < 3; i++) glEnableVertexAttribArray(i);
    glEnable(GL_BLEND);
    glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    const TUint16 white[4] = { 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF };
    glGenTextures(1, &iWhite);
    glBindTexture(GL_TEXTURE_2D, iWhite);
    Smooth();
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, 2, 2, 0, GL_RGB, GL_UNSIGNED_SHORT_5_6_5, white);
    glViewport(0, 0, iSize.iWidth, iSize.iHeight);
    glClearColor(0, 0, 0, 1);
    glClear(GL_COLOR_BUFFER_BIT);
    iPaused = ETrue;            // until the window is in front
    return KErrNone;
    }

void CDraw::Paint()
    {
    TReal32 sw = iSize.iWidth, sh = iSize.iHeight;
    glDisable(GL_SCISSOR_TEST);
    glClear(GL_COLOR_BUFFER_BIT);
    glEnable(GL_SCISSOR_TEST);
    TInt prog = -1;
    for (TInt o = 0; o < iOrders; o++)
        {
        const TLayer& l = *iLayer[iOrder[o]];
        TReal32 lx = 0, ly = 0, lw = 0, la = 1;
        Apply(iMove[iOrder[o]], lx, ly, lw, la);
        lx = floorf(lx + 0.5f); ly = floorf(ly + 0.5f);
        TInt g = -1;
        TReal32 gx = 0, gy = 0, gw = 0, ga = 1;
        TBool seen = EFalse;
        TReal32 c[4] = { 0, 0, 0, 0 };
        for (TInt i = 0; i < l.iQuads; i++)
            {
            const TQuad& q = l.iQ[i];
            if (q.iGroup != g)
                {
                g = q.iGroup;
                const TGroup& gr = l.iG[g];
                gx = gy = gw = 0; ga = la;
                Apply(gr.iMove, gx, gy, gw, ga);
                gx = floorf(gx + 0.5f) + lx; gy = floorf(gy + 0.5f) + ly;
                c[0] = Max(0.0f, gr.iClip[0] + lx); c[1] = Max(0.0f, gr.iClip[1] + ly);
                c[2] = Min(sw, gr.iClip[2] + lx); c[3] = Min(sh, gr.iClip[3] + ly);
                seen = c[2] > c[0] && c[3] > c[1] && ga > 0.003f;
                if (seen) glScissor((TInt)c[0], (TInt)(sh - c[3]), (TInt)(c[2] - c[0]), (TInt)(c[3] - c[1]));
                }
            if (!seen) continue;
            TReal32 x = q.iX + gx, y = q.iY + gy, w = q.iW + gw, h = q.iH;
            if (x >= c[2] || y >= c[3] || x + w <= c[0] || y + h <= c[1] || w <= 0) continue;
            TReal32 su = 1, sv = 1, ou = 0, ov = 0, mode = 0;
            TInt rn = q.iTex == KTexRing ? 2 : q.iR > 0 ? 1 : 0;
            if (q.iTex >= 0)
                {
                const TSlot& s = iSlot[q.iTex];
                if (!s.iUsed) continue;
                if (s.iStk) s.iStk->iSeen = ETrue;
                su = q.iUw / s.iW; sv = q.iVh / s.iH; ou = q.iU / s.iW; ov = q.iV / s.iH;
                mode = s.iKind == ETexAlpha ? 1 : 0;
                glBindTexture(GL_TEXTURE_2D, s.iName);
                }
            else glBindTexture(GL_TEXTURE_2D, iWhite);
            if (prog != rn) { prog = rn; glUseProgram(iProg[rn]); }
            glUniform4f(iUCrop[rn], su, sv, ou, ov);
            glUniform1f(iUMode[rn], mode);
            if (rn == 2) glUniform4f(iUBox[2], w, h, iVar[KClipVar].iAt, q.iR);
            else if (rn) glUniform4f(iUBox[1], w, h, Min(q.iR, Min(w, h) / 2), 0);
            if (q.iTex == KTexHole)
                {
                if (!iHole) continue;
                iHole->HoleAt(TRect(TPoint((TInt)x, (TInt)y), TSize((TInt)w, (TInt)h)));
                glBlendFunc(GL_ZERO, GL_ONE_MINUS_SRC_ALPHA);
                }
            TReal32 a = q.iAlpha * ga;
            GLfloat r = ((q.iRgb >> 16) & 255) * a / 255, gn = ((q.iRgb >> 8) & 255) * a / 255, b = (q.iRgb & 255) * a / 255;
            GLfloat x1 = x * 2 / sw - 1, x2 = (x + w) * 2 / sw - 1, y1 = 1 - y * 2 / sh, y2 = 1 - (y + h) * 2 / sh;
            const GLfloat v[32] = {
                x1, y1, 0, 0, r, gn, b, a,  x2, y1, 1, 0, r, gn, b, a,
                x1, y2, 0, 1, r, gn, b, a,  x2, y2, 1, 1, r, gn, b, a };
            glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 32, v);
            glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 32, v + 2);
            glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, 32, v + 4);
            glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
            if (q.iTex == KTexHole) glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
            }
        }
    }
