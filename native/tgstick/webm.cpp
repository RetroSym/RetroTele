// Video stickers: VP9 in WebM, how solid each point is comes as a second VP9 picture beside it.
#include "core.h"
#include <string.h>
#include "vpx/vpx_decoder.h"
#include "vpx/vp8dx.h"

namespace {

struct Pic { const uint8_t* p; size_t n; const uint8_t* a; size_t an; int64_t ms; };

struct Reader
{
    const uint8_t* p;
    const uint8_t* end;
    // an EBML number; keep: with its length mark (ids)
    bool num(uint64_t& v, bool keep)
    {
        if (p >= end || !*p) return false;
        int n = 1;
        while (!(*p & (0x80 >> (n - 1)))) n++;
        if (end - p < n) return false;
        v = keep ? *p : *p & (0xff >> n);
        bool ones = (*p | (0xff << (8 - n) & 0xff)) == 0xff;
        for (int i = 1; i < n; i++) { v = v << 8 | p[i]; ones = ones && p[i] == 0xff; }
        if (!keep && ones) v = ~(uint64_t)0;    // length not told
        p += n;
        return true;
    }
};

struct Walk
{
    std::vector<Pic> pics;
    int64_t cluster, unit;
    Walk() : cluster(0), unit(1000000) {}

    void block(const uint8_t* p, size_t n)
    {
        Reader r = { p, p + n };
        uint64_t track;
        if (!r.num(track, false) || r.end - r.p < 3) return;
        int16_t t = (int16_t)(r.p[0] << 8 | r.p[1]);
        if (r.p[2] & 6) return;                 // laced: never for pictures
        Pic q = { r.p + 3, (size_t)(r.end - r.p - 3), 0, 0, (cluster + t) * unit / 1000000 };
        pics.push_back(q);
    }

    void go(const uint8_t* p, const uint8_t* end, int deep)
    {
        Reader r = { p, end };
        while (r.p < r.end && pics.size() < 400) {
            uint64_t id, n;
            if (!r.num(id, true) || !r.num(n, false)) return;
            if (n > (uint64_t)(r.end - r.p)) n = r.end - r.p;
            const uint8_t* q = r.p;
            uint64_t v = 0;
            if (n <= 8) for (uint64_t i = 0; i < n; i++) v = v << 8 | q[i];
            switch (id) {
            case 0x18538067: case 0x1549A966: case 0x1F43B675: case 0xA0: case 0x75A1: case 0xA6:
                if (deep < 8) go(q, q + n, deep + 1);
                break;
            case 0x2AD7B1: if (v) unit = v; break;
            case 0xE7: cluster = v; break;
            case 0xA3: case 0xA1: block(q, n); break;
            case 0xA5: if (!pics.empty()) { pics.back().a = q; pics.back().an = n; } break;
            }
            r.p = q + n;
        }
    }
};

struct Vp9
{
    vpx_codec_ctx_t c;
    bool on;
    Vp9() { memset(&c, 0, sizeof(c)); on = !vpx_codec_dec_init(&c, vpx_codec_vp9_dx(), 0, 0);
            if (on) vpx_codec_control(&c, VP9_SET_SKIP_LOOP_FILTER, 1); }    // shown at a third of its size
    ~Vp9() { if (on) vpx_codec_destroy(&c); }
    vpx_image_t* next(const uint8_t* p, size_t n)
    {
        if (!on || !n || vpx_codec_decode(&c, p, n, 0, 0)) return 0;
        vpx_codec_iter_t it = 0;
        vpx_image_t* m = vpx_codec_get_frame(&c, &it);
        return m && m->fmt == VPX_IMG_FMT_I420 && m->d_w <= 1024 && m->d_h <= 1024 ? m : 0;
    }
};

inline uint8_t clip(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }

// the average of the points of a plane that one point of the small picture stands for
void shrink(const uint8_t* s, int stride, int w, int h, uint8_t* o, int W, int H)
{
    for (int y = 0; y < H; y++) {
        int y1 = y * h / H, y2 = (y + 1) * h / H;
        if (y2 <= y1) y2 = y1 + 1;
        for (int x = 0; x < W; x++) {
            int x1 = x * w / W, x2 = (x + 1) * w / W, sum = 0;
            if (x2 <= x1) x2 = x1 + 1;
            for (int j = y1; j < y2; j++)
                for (int i = x1; i < x2; i++) sum += s[j * stride + i];
            *o++ = sum / ((y2 - y1) * (x2 - x1));
        }
    }
}

}

int webm(const Bytes& d, FILE* f, int size, bool still)
{
    Walk w;
    w.go(&d[0], &d[0] + d.size(), 0);
    if (w.pics.empty()) return -30;
    int all = w.pics.size(), W = 0, H = 0;
    int ms = all > 1 ? (int)((w.pics[all - 1].ms - w.pics[0].ms) / (all - 1)) : 33;
    if (ms < 10 || ms > 1000) ms = 33;
    int step = ms < 25 ? 2 : 1;                 // 30 a second are enough
    int frames = still ? 1 : (all + step - 1) / step;
    Vp9 col, alp;
    if (!col.on || !alp.on) return -31;
    Writer* o = 0;
    Bytes y, u, v, a, px;
    int e = 0;
    for (int i = 0; i < all && (i + step - 1) / step < frames; i++) {
        vpx_image_t* m = col.next(w.pics[i].p, w.pics[i].n);
        vpx_image_t* k = w.pics[i].a ? alp.next(w.pics[i].a, w.pics[i].an) : 0;
        if (i % step) continue;
        if (!o) {
            if (!m) { e = -32; break; }
            fitted(m->d_w, m->d_h, size, W, H);
            y.resize(W * H); u.resize(W * H); v.resize(W * H); a.assign(W * H, 255); px.resize(W * H * 4);
            o = new Writer(f, W, H, frames, ms * step);
        }
        if (m) {
            shrink(m->planes[0], m->stride[0], m->d_w, m->d_h, &y[0], W, H);
            shrink(m->planes[1], m->stride[1], (m->d_w + 1) / 2, (m->d_h + 1) / 2, &u[0], W, H);
            shrink(m->planes[2], m->stride[2], (m->d_w + 1) / 2, (m->d_h + 1) / 2, &v[0], W, H);
        }
        if (k) shrink(k->planes[0], k->stride[0], k->d_w, k->d_h, &a[0], W, H);
        for (int n = 0; n < W * H; n++) {
            int l = 298 * (y[n] - 16) + 128, cb = u[n] - 128, cr = v[n] - 128;
            uint8_t* q = &px[n * 4];
            q[0] = clip((l + 409 * cr) >> 8);
            q[1] = clip((l - 100 * cb - 208 * cr) >> 8);
            q[2] = clip((l + 516 * cb) >> 8);
            // brightness of the second picture runs from 16 to 235 or over all 256
            int s = a[n];
            if (k && k->range == VPX_CR_STUDIO_RANGE) s = clip(((s - 16) * 298 + 128) >> 8);
            q[3] = s < 6 ? 0 : s;
        }
        o->add(&px[0], false);
    }
    if (o && !e) e = o->finish() ? 0 : -3;
    delete o;
    return e;
}
