// Records sound in a coded format (AAC for video notes) straight from the phone's encoder.
// File: for every buffer a 32-bit time (ms, User::NTickCount), a 32-bit length and the data.
#ifndef RT_RECORD_H
#define RT_RECORD_H
#include <e32base.h>
#include <f32file.h>
#include <mmf/server/sounddevice.h>

class CSoundRec : public CBase, public MDevSoundObserver
{
public:
    static CSoundRec* NewL(const TDesC& aFile, TUint aCode, TInt aRate, TBool aStereo);
    ~CSoundRec();
    void Stop();

    TInt iState;            // 0 opening, 1 recording, 2 stopped, 3 failed
    TInt iError, iBuffers, iBytes, iRate, iChannels, iCanRate, iCanEnc, iCanCh, iSize;

private:
    void ConstructL(const TDesC& aFile, TUint aCode);
    void Fail(TInt aError);
    virtual void InitializeComplete(TInt aError);
    virtual void ToneFinished(TInt) {}
    virtual void BufferToBeFilled(CMMFBuffer*) {}
    virtual void PlayError(TInt) {}
    virtual void BufferToBeEmptied(CMMFBuffer* aBuffer);
    virtual void RecordError(TInt aError);
    virtual void ConvertError(TInt) {}
    virtual void DeviceMessage(TUid, const TDesC8&) {}

    CMMFDevSound* iDs;
    RFs iFs;
    RFile iFile;
};
#endif
