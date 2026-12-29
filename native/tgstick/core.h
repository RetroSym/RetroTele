// Turns any Telegram sticker (WebP picture, .tgs drawing, VP9 .webm clip) into one file of ready
// pictures that tggl.pyd plays. Plain C++, the same on the PC (tests) and on the phone.
//
// The file: "STK1", then little-endian uint16 width, height, pictures, ms per picture, then
// uint32 where each picture begins and where the last one ends, then the pictures. A picture is
// a list of (uint16 skip, uint16 count): leave skip pixels as they were, then count new ones
// follow, four bytes R G B A each, the colours multiplied by A; with bit 15 of count set one pixel follows, for all of them.
// Skip and count are at most 32767. The first picture is told against an empty one.
#ifndef TGSTICK_CORE_H
#define TGSTICK_CORE_H
#include <stdint.h>
#include <stdio.h>
#include <vector>

typedef std::vector<uint8_t> Bytes;

class Writer
{
public:
    Writer(FILE* f, int w, int h, int frames, int ms);
    void add(const uint8_t* rgba, bool times);  // w * h * 4; times: multiplied by A already
    bool finish();
private:
    FILE* f_;
    int w_, h_, n_;
    std::vector<uint32_t> old_, at_;
    Bytes out_;
};

// size: the longer side; still: the first picture only. 0, or a negative number that says why not
int convert(const char* in, const char* out, int size, bool still);

int webm(const Bytes& d, FILE* f, int size, bool still);
void fitted(int w, int h, int size, int& W, int& H);
#endif
