#include "core.h"
#include <string.h>
#include <stdlib.h>
#include <string>
#include <rlottie.h>
#include "webp/decode.h"

extern "C" char* stbi_zlib_decode_noheader_malloc(char const* buffer, int len, int* outlen);

Writer::Writer(FILE* f, int w, int h, int frames, int ms) : f_(f), w_(w), h_(h), n_(frames), old_(w * h, 0)
{
    uint16_t head[4] = { (uint16_t)w, (uint16_t)h, (uint16_t)frames, (uint16_t)ms };
    fwrite("STK1", 1, 4, f_);
    fwrite(head, 2, 4, f_);
    at_.push_back(12 + 4 * (frames + 1));
    std::vector<uint32_t> none(frames + 1, 0);
    fwrite(&none[0], 4, frames + 1, f_);        // filled in by finish()
}

static void put16(Bytes& o, int v) { o.push_back(v & 255); o.push_back(v >> 8); }

static void put(Bytes& o, const uint32_t* p, int n)
{
    const uint8_t* b = (const uint8_t*)p;
    o.insert(o.end(), b, b + n * 4);
}

void Writer::add(const uint8_t* rgba, bool times)
{
    if ((int)at_.size() > n_)
        return;
    const int all = w_ * h_, most = 32767;
    std::vector<uint32_t> now(all);
    memcpy(&now[0], rgba, all * 4);
    uint8_t* q = (uint8_t*)&now[0];
    for (int i = 0; i < all && !times; i++, q += 4)
        for (int c = 0; c < 3; c++) q[c] = (q[c] * q[3] + 127) / 255;
    out_.clear();
    int i = 0;
    while (i < all) {
        int a = i;
        while (i < all && now[i] == old_[i] && i - a < most) i++;
        int skip = i - a;
        if (i == all) break;                    // nothing more changes
        if (skip == most) { put16(out_, skip); put16(out_, 0); continue; }
        int run = 1;
        while (i + run < all && now[i + run] == now[i] && run < most) run++;
        put16(out_, skip);
        if (run >= 3) {
            put16(out_, run | 0x8000);
            put(out_, &now[i], 1);
            i += run;
            continue;
        }
        // up to the next run of three alike, or three that did not change
        int b = i;
        while (i < all && i - b < most) {
            if (i + 2 < all && now[i] == now[i + 1] && now[i] == now[i + 2]) break;
            if (i + 2 < all && now[i] == old_[i] && now[i + 1] == old_[i + 1] && now[i + 2] == old_[i + 2]) break;
            i++;
        }
        put16(out_, i - b);
        put(out_, &now[b], i - b);
    }
    if (!out_.empty()) fwrite(&out_[0], 1, out_.size(), f_);
    at_.push_back(at_.back() + out_.size());
    old_.swap(now);
}

bool Writer::finish()
{
    if ((int)at_.size() != n_ + 1) return false;
    fseek(f_, 12, SEEK_SET);
    fwrite(&at_[0], 4, at_.size(), f_);
    return !ferror(f_);
}

void fitted(int w, int h, int size, int& W, int& H)
{
    if (w >= h) { W = size; H = (h * size + w / 2) / w; }
    else { H = size; W = (w * size + h / 2) / h; }
    if (W < 1) W = 1;
    if (H < 1) H = 1;
}

static int webp(const Bytes& d, FILE* f, int size)
{
    WebPDecoderConfig c;
    if (!WebPInitDecoderConfig(&c) || WebPGetFeatures(&d[0], d.size(), &c.input) != VP8_STATUS_OK) return -20;
    int w = c.input.width, h = c.input.height;
    if (w < 1 || h < 1 || w > 4096 || h > 4096) return -21;
    int W, H;
    fitted(w, h, size, W, H);
    c.options.use_scaling = 1;
    c.options.scaled_width = W;
    c.options.scaled_height = H;
    c.output.colorspace = MODE_RGBA;
    if (WebPDecode(&d[0], d.size(), &c) != VP8_STATUS_OK) return -22;
    Bytes px(W * H * 4);
    for (int y = 0; y < H; y++)
        memcpy(&px[y * W * 4], c.output.u.RGBA.rgba + y * c.output.u.RGBA.stride, W * 4);
    WebPFreeDecBuffer(&c.output);
    Writer o(f, W, H, 1, 0);
    o.add(&px[0], false);
    return o.finish() ? 0 : -3;
}

static int tgs(const Bytes& d, FILE* f, int size, bool still)
{
    // the gzip head
    if (d.size() < 20 || d[2] != 8) return -10;
    size_t p = 10;
    if (d[3] & 4) p += 2 + d[p] + d[p + 1] * 256;
    if (d[3] & 8) { while (p < d.size() && d[p]) p++; p++; }
    if (d[3] & 16) { while (p < d.size() && d[p]) p++; p++; }
    if (d[3] & 2) p += 2;
    if (p + 8 >= d.size()) return -10;
    const uint8_t* t = &d[d.size() - 4];
    if ((t[0] | t[1] << 8 | t[2] << 16 | (uint32_t)t[3] << 24) > 8u << 20) return -11;     // says its length
    int n = 0;
    char* js = stbi_zlib_decode_noheader_malloc((const char*)&d[p], d.size() - p - 8, &n);
    if (!js) return -11;
    std::string json(js, n);
    free(js);
    std::unique_ptr<rlottie::Animation> an = rlottie::Animation::loadFromData(std::move(json), "", "", false);
    if (!an) return -12;
    size_t w = 512, h = 512;
    an->size(w, h);
    if (!w || !h) return -12;
    int W, H;
    fitted(w, h, size, W, H);
    int all = an->totalFrame();
    double rate = an->frameRate();
    if (all < 1 || rate < 1) return -12;
    // 60 a second in the file, 30 on the phone
    int step = rate > 45 ? 2 : 1;
    int frames = still ? 1 : (all + step - 1) / step;
    if (frames > 300) frames = 300;
    Writer o(f, W, H, frames, (int)(step * 1000 / rate + 0.5));
    std::vector<uint32_t> px(W * H);
    Bytes out(W * H * 4);
    for (int i = 0; i < frames; i++) {
        memset(&px[0], 0, W * H * 4);
        rlottie::Surface s(&px[0], W, H, W * 4);
        an->renderSync(i * step, s);
        for (int k = 0; k < W * H; k++) {       // B G R A to R G B A
            uint32_t v = px[k];
            uint8_t* q = &out[k * 4];
            q[0] = v >> 16; q[1] = v >> 8; q[2] = v; q[3] = v >> 24;
        }
        o.add(&out[0], true);
    }
    return o.finish() ? 0 : -3;
}

int convert(const char* in, const char* out, int size, bool still)
{
    FILE* f = fopen(in, "rb");
    if (!f) return -1;
    Bytes d;
    uint8_t buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0 && d.size() < (4u << 20)) d.insert(d.end(), buf, buf + n);
    fclose(f);
    if (d.size() < 16 || size < 8 || size > 512) return -2;
    std::string part = std::string(out) + ".part";
    f = fopen(part.c_str(), "wb");
    if (!f) return -3;
    int e;
    if (d[0] == 0x1f && d[1] == 0x8b) e = tgs(d, f, size, still);
    else if (!memcmp(&d[0], "RIFF", 4)) e = webp(d, f, size);
    else if (!memcmp(&d[0], "\x1a\x45\xdf\xa3", 4)) e = webm(d, f, size, still);
    else e = -4;
    if (fclose(f) && !e) e = -3;
    remove(out);
    if (!e && rename(part.c_str(), out)) e = -5;
    if (e) remove(part.c_str());
    return e;
}
