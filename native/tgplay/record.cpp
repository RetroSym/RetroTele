// record.cpp: see record.h
#include "record.h"
#include <mmf/server/mmfdatabuffer.h>

static TInt RateBit(TInt aRate)
{
    switch (aRate) {
    case 8000: return EMMFSampleRate8000Hz;
    case 16000: return EMMFSampleRate16000Hz;
    case 24000: return EMMFSampleRate24000Hz;
    case 32000: return EMMFSampleRate32000Hz;
    case 44100: return EMMFSampleRate44100Hz;
    default: return EMMFSampleRate48000Hz;
    }
}

CSoundRec* CSoundRec::NewL(const TDesC& aFile, TUint aCode, TInt aRate, TBool aStereo)
{
    CSoundRec* r = new (ELeave) CSoundRec;
    CleanupStack::PushL(r);
    r->iRate = RateBit(aRate);
    r->iChannels = aStereo ? EMMFStereo : EMMFMono;
    r->ConstructL(aFile, aCode);
    CleanupStack::Pop(r);
    return r;
}

void CSoundRec::ConstructL(const TDesC& aFile, TUint aCode)
{
    User::LeaveIfError(iFs.Connect());
    User::LeaveIfError(iFile.Replace(iFs, aFile, EFileWrite));
    iDs = CMMFDevSound::NewL();
    iDs->InitializeL(*this, TFourCC(aCode), EMMFStateRecording);
}

CSoundRec::~CSoundRec()
{
    Stop();
    delete iDs;
    iFile.Close();
    iFs.Close();
}

void CSoundRec::Stop()
{
    if (iState >= 2)
        return;
    iState = 2;                 // first: Stop() may call back
    if (iDs)
        iDs->Stop();
    iFile.Close();
}

void CSoundRec::Fail(TInt aError)
{
    if (iState >= 2)
        return;
    iError = aError;
    Stop();
    iState = 3;
}

void CSoundRec::InitializeComplete(TInt aError)
{
    if (iState != 0)
        return;
    if (aError != KErrNone) {
        Fail(aError);
        return;
    }
    TMMFCapabilities can = iDs->Capabilities();
    iCanRate = can.iRate;
    iCanEnc = can.iEncoding;
    iCanCh = can.iChannels;
    iSize = can.iBufferSize;
    TMMFCapabilities c = iDs->Config();
    c.iRate = iRate;
    c.iChannels = iChannels;
    TRAPD(e, iDs->SetConfigL(c));
    if (e == KErrNone) {
        iDs->SetGain(iDs->MaxGain());
        TRAP(e, iDs->RecordInitL());
    }
    if (e != KErrNone)
        Fail(e);
    else
        iState = 1;
}

void CSoundRec::BufferToBeEmptied(CMMFBuffer* aBuffer)
{
    if (iState != 1)
        return;
    const TDesC8& d = static_cast<CMMFDataBuffer*>(aBuffer)->Data();
    if (d.Length()) {
        TUint32 head[2];
        head[0] = User::NTickCount();
        head[1] = d.Length();
        TInt e = iFile.Write(TPtrC8((const TUint8*)head, 8));
        if (e == KErrNone)
            e = iFile.Write(d);
        if (e != KErrNone) {
            Fail(e);
            return;
        }
        iBuffers++;
        iBytes += d.Length();
    }
    iDs->RecordData();
}

void CSoundRec::RecordError(TInt aError)
{
    Fail(aError == KErrNone ? KErrGeneral : aError);
}
