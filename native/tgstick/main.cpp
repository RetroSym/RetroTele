// tgstick.exe: makes stickers ready for the graphics chip, one after the other, in a process of
// its own (a broken file can end this program, not RetroTele).
//
// The command line is a folder. Every NAME.job in it has four lines: the sticker, the file to
// write (see core.h), the longer side in pixels, 1 for the first picture only. The job file goes when it is taken.
// Then either the file is there or a file of the same name with ".bad" behind it. Three
// seconds without a job end the program.
#include <e32base.h>
#include <e32std.h>
#include <f32file.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <exception>
#include <string>
#include "core.h"

static std::string gDir;
static const int KStack = 0x80000;             // the VP9 decoder has frames of up to 50 KB

static std::string narrow(const TDesC& aText)
{
    TBuf8<256> b;
    b.Copy(aText);
    return std::string((const char*)b.Ptr(), b.Length());
}

static bool line(FILE* f, std::string& s)
{
    char b[300];
    if (!fgets(b, sizeof(b), f)) return false;
    s = b;
    while (!s.empty() && (s[s.size() - 1] == '\n' || s[s.size() - 1] == '\r')) s.erase(s.size() - 1);
    return !s.empty();
}

static void note(const std::string& path, int e)
{
    FILE* f = fopen(path.c_str(), "wb");
    if (f) { fprintf(f, "%d\n", e); fclose(f); }
}

static void job(const std::string& path)
{
    std::string in, out, size, still;
    FILE* f = fopen(path.c_str(), "rb");
    bool ok = f && line(f, in) && line(f, out) && line(f, size) && line(f, still);
    if (f) fclose(f);
    remove(path.c_str());
    if (!ok) return;
    std::string bad = out + ".bad";
    note(bad, -99);                             // stays if this program dies now
    TUint32 t = User::NTickCount();
    int e;
    try {
        e = convert(in.c_str(), out.c_str(), atoi(size.c_str()), still == "1");
    } catch (const std::exception&) {
        e = -98;
        remove((out + ".part").c_str());
    }
    if (e) note(bad, e); else remove(bad.c_str());
    f = fopen((gDir + "tgstick.log").c_str(), "ab");
    if (f) {
        if (ftell(f) > 60000) { fclose(f); f = fopen((gDir + "tgstick.log").c_str(), "wb"); }
        if (f) { fprintf(f, "%s %s %d ms, %d\n", in.c_str(), size.c_str(), (int)(User::NTickCount() - t), e); fclose(f); }
    }
}

static void* work(void*)
{
    RFs fs;
    if (fs.Connect()) return NULL;
    TFileName mask;
    mask.Copy(TPtrC8((const TUint8*)gDir.c_str(), gDir.size()));
    mask.Append(_L("*.job"));
    for (int idle = 0; idle < 30;) {
        CDir* list = NULL;
        std::string name;
        if (!fs.GetDir(mask, KEntryAttNormal, ESortByName, list) && list && list->Count())
            name = narrow((*list)[0].iName);
        delete list;
        if (name.empty()) { idle++; User::After(100000); continue; }
        idle = 0;
        job(gDir + name);
    }
    fs.Close();
    return NULL;
}

GLDEF_C TInt E32Main()
{
    RMutex one;
    if (one.CreateGlobal(_L("tgstick_one"), EOwnerProcess) != KErrNone) return 0;    // one is running
    RProcess().SetPriority(EPriorityBackground);
    TFileName dir;
    if (User::CommandLineLength() > dir.MaxLength()) return 1;
    User::CommandLine(dir);
    dir.Trim();
    if (!dir.Length()) return 1;
    gDir = narrow(dir);
    pthread_attr_t a;
    pthread_t t;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, KStack);
    if (pthread_create(&t, &a, work, NULL)) return 2;
    pthread_join(t, NULL);
    one.Close();
    return 0;
}
