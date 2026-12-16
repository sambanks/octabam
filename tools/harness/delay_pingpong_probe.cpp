// DELAY PINGPONG: run the COMPLETE stock delay routine (0x400031a0, eight tracks,
// synchronous eDMA model) on the patched image and on the stock image, and compare.
// X is the stored byte (modules/delay-pingpong/x_curve.py): 0 OFF, 1 ON, 2..63 the slide, 64..127 the blend
// (shown -64..-1) on x_curve.py's curve.
//   stored 0, 1                               : audio, ring and 68-byte state bit-identical to stock OFF, ON
//   stored 64..127                            : audio = cross blend of stock OFF audio (wet only), b from the curve
//   stored 2..63                              : dry identical to stock ON; ring = stock fed the slid input
// --cost: instructions per frame (the whole routine, eight tracks), patched against stock, for each X range.
// --mixed: eight tracks at eight X values at once, each bit-identical to a run with every track at its X.
// --robust: X = 128..255, bytes past the knob's range: each finishes, none reaches full scale or 1.5x the
//   peak of X & 127.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include "machine.h"
#include "periph.h"
#include "mc68k/Musashi/m68k.h"
#include "mc68k/cpuState.h"

static constexpr uint32_t stack = 0x47100000, endpc = 0x47200000, STRIDE = 1411328;
static constexpr unsigned FRAMES = 900;

static std::vector<uint8_t> read(const char *p) {
    std::ifstream f(p, std::ios::binary);
    return {std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>()};
}
static uint64_t g_steps = 0;    // instructions the last run() executed
static void run(ot::Machine& m, uint32_t pc, uint32_t until, unsigned max) {
    m68k_set_reg(m.getCpuState(), M68K_REG_PC, pc);
    unsigned n = 0;
    while (m.pc() != until && n++ < max) if (!m.step()) break;
    g_steps = n;
    if (m.pc() != until) { std::fprintf(stderr, "stopped at %08x, wanted %08x\n", m.pc(), until); std::exit(1); }
}
static void init(ot::Machine& m) {
    m68k_set_reg(m.getCpuState(), M68K_REG_SR, 0x2700);
    m68k_set_reg(m.getCpuState(), M68K_REG_SP, stack);
    m.write32(stack, endpc);
    run(m, 0x40002f44, endpc, 5000000);
}
static void dma_model(ot::Machine& m, ot::Edma& dma) {
    m.setPeripheralHandlers(
        [&](uint32_t a, uint8_t n, uint32_t& v) {
            if (a < ot::Edma::g_base || a >= ot::Edma::g_tcd + 512) return false;
            v = dma.read(a, n); return true;
        },
        [&](uint32_t a, uint8_t n, uint32_t v) {
            if (a >= ot::Edma::g_base && a < ot::Edma::g_tcd + 512) dma.write(a, n, v, false);
        });
    dma.setDataHooks({}, [&](uint32_t ch) {
        auto src = dma.tcdField(ch, 0, 4), dst = dma.tcdField(ch, 16, 4);
        auto size = dma.tcdField(ch, 8, 4) * dma.minorLoops(ch);
        if (size > 144) { std::fprintf(stderr, "bad delay DMA size %u\n", size); std::exit(1); }
        std::vector<uint8_t> b(size);
        for (unsigned i = 0; i < size; ++i) b[i] = m.read8(src + i);
        for (unsigned i = 0; i < size; ++i) m.write8(dst + i, b[i]);
    });
}
struct P { unsigned fb, dir, vol, send; };
// Audition mode: track 0 alone is DELAY (beat sync, TIME 64 = one beat), fed g_in; the others pass dry.
static const std::vector<int32_t>* g_in = nullptr;
static unsigned g_tempo = 0;
static unsigned g_id = 8;       // the FX2 id every track gets (8 = DELAY)
static const unsigned* g_xs = nullptr;   // per-track X (mixed mode); null: every track gets frame()'s x

// One frame of the whole routine, every track on DELAY (id 8) with this X.
static void frame(ot::Machine& m, unsigned f, unsigned x, const P& p, unsigned slide = 0) {
    unsigned slot = f & 3, audioSlot = f & 1;
    m.write32(0x800000e0, audioSlot); m.write32(0x80004804, slot);
    m.write32(0x8000181c, g_in ? g_tempo * 24 : (30 + (f / 8) % 271) * 24);
    for (unsigned t = 0; t < 8; ++t) {
        auto knobs = 0x80001a00 + slot * 96 + t * 12, setup = 0x80001b80 + slot * 64 + t * 8;
        for (unsigned i = 0; i < 8; ++i) m.write8(setup + i, 0);
        m.write8(setup + 0, g_xs ? g_xs[t] : x); m.write8(setup + 2, p.dir); m.write8(setup + 7, (g_in && t) ? 0 : g_id);
        if (g_in) m.write8(setup + 3, 1);          /* SYNC on */
        m.write8(0x80000eb4 + audioSlot * 8 + t, 1);
        const unsigned k[6] = {g_in ? 64u : (1 + t + f / 64) % 12, p.fb, p.vol, 0, 127, p.send};
        for (unsigned i = 0; i < 6; ++i) m.write16(knobs + 2 * i, k[i] << 8);
        for (unsigned i = 0; i < 32; ++i) {
            int32_t s = int32_t(std::sin((f * 16 + i / 2) * .0627 + t + (i & 1) * 1.3) * 0x20000000);
            m.write32(0x80003190 + audioSlot * 1024 + t * 128 + 4 * i, s);
        }
        if (g_in && t == 0)
            for (unsigned i = 0; i < 32; ++i)
                m.write32(0x80003190 + audioSlot * 1024 + 4 * i, uint32_t((*g_in)[f * 32 + i]));
        if (slide) {                               // host model of the slid input: the stock routine is fed in'
            int64_t cs = int64_t(slide) * 34636833;    // t = stored - 1, floor(2^31 / 62)
            for (unsigned i = 0; i < 32; i += 2) {
                auto a = 0x80003190 + audioSlot * 1024 + t * 128 + 4 * i;
                int32_t L = int32_t(m.read32(a)), R = int32_t(m.read32(a + 4));
                int32_t h = (L >> 1) - (R >> 1);
                m.write32(a, uint32_t(L - int32_t((cs * L) >> 31)));
                m.write32(a + 4, uint32_t(R + int32_t((cs * h) >> 31)));
            }
        }
    }
    m68k_set_reg(m.getCpuState(), M68K_REG_SP, stack); m.write32(stack, endpc);
    run(m, 0x400031a0, endpc, 250000);
}
struct Rig {
    ot::Machine m; ot::Edma dma;
    Rig(const std::vector<uint8_t>& image, const std::vector<uint8_t>* raw, uint32_t base) : m(image) {
        dma_model(m, dma);
        if (raw) for (unsigned i = 0; i < raw->size(); ++i) m.write8(base + i, (*raw)[i]);
        init(m);
    }
};
static uint32_t audio(ot::Machine& m, unsigned f, unsigned t, unsigned i) {
    return m.read32(0x80003190 + (f & 1) * 1024 + t * 128 + 4 * i);
}
static bool exact(const char* name, const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base,
                  const std::vector<uint8_t>& simg, unsigned px, unsigned sx, const P& p) {
    Rig pat(pimg, &raw, base), stk(simg, nullptr, 0);
    uint64_t energy = 0;
    for (unsigned f = 0; f < FRAMES; ++f) {
        frame(pat.m, f, px, p); frame(stk.m, f, sx, p);
        for (unsigned t = 0; t < 8; ++t) {
            for (unsigned i = 0; i < 32; ++i) {
                uint32_t a = audio(pat.m, f, t, i), b = audio(stk.m, f, t, i);
                energy += (b >> 16) != 0;
                if (a != b) { std::fprintf(stderr, "%s: audio frame %u track %u word %u: %08x/%08x\n", name, f, t, i, a, b); return false; }
                uint32_t ra = 0x4f502c10 + t * STRIDE + f * 128 + i * 4;
                if (pat.m.read32(ra) != stk.m.read32(ra)) { std::fprintf(stderr, "%s: ring frame %u track %u word %u\n", name, f, t, i); return false; }
            }
            for (unsigned j = 0; j < 68; j += 4)
                if (pat.m.read32(0x80005f60 + t * 68 + j) != stk.m.read32(0x80005f60 + t * 68 + j)) {
                    std::fprintf(stderr, "%s: state frame %u track %u +%u\n", name, f, t, j); return false;
                }
        }
    }
    if (!energy) { std::fprintf(stderr, "%s: silent, test is vacuous\n", name); return false; }
    std::printf("  [PASS] %s: audio, rings and state records bit-identical to stock over %u frames x 8 tracks\n", name, FRAMES);
    return true;
}
// Stored 2..63, SEND into the delay, no dry: the patched routine on the raw input must agree with the STOCK
// routine (X = 1, ON) fed the slid input, rings included, within rounding.
static bool slide(const char* name, const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base,
                  const std::vector<uint8_t>& simg, unsigned v, const P& p) {
    Rig pat(pimg, &raw, base), stk(simg, nullptr, 0);
    long worst = 0, wring = 0; uint64_t energy = 0;
    for (unsigned f = 0; f < FRAMES; ++f) {
        frame(pat.m, f, v, p); frame(stk.m, f, 1, p, v - 1);
        for (unsigned t = 0; t < 8; ++t)
            for (unsigned i = 0; i < 32; ++i) {
                int32_t a = int32_t(audio(pat.m, f, t, i)), b = int32_t(audio(stk.m, f, t, i));
                worst = std::max(worst, labs(long(a) - b)); energy += (b >> 16) != 0;
                uint32_t ra = 0x4f502c10 + t * STRIDE + f * 128 + i * 4;
                wring = std::max(wring, labs(long(int32_t(pat.m.read32(ra))) - long(int32_t(stk.m.read32(ra)))));
            }
    }
    if (worst > 64 || wring > 64 || !energy) {
        std::fprintf(stderr, "%s: audio error %ld, ring error %ld LSB, energy %llu\n", name, worst, wring, (unsigned long long)energy);
        return false;
    }
    std::printf("  [PASS] %s: ring and wet output match stock fed the slid input (audio %ld, ring %ld LSB)\n", name, worst, wring);
    return true;
}
static int32_t frac(int32_t a, int32_t b) { return int32_t((int64_t(a) * b) >> 31); }
// The blend curve, as x_curve.py defines it: b for shown -k, k = 1..64, as the table's Q31 entry.
static double cdb(double x) { return 20 * std::log10(x / (64 - x)); }
static int32_t curve_q31(unsigned k) {
    const double slope = 0.542, width = 3.30, end = -cdb(1);
    const double d = (end - slope * 31) / std::tanh(31 / width);
    const double u = k <= 32 ? 32.0 - k : -(k - 32.0) * 31 / 32;
    const double bal = slope * u + d * std::tanh(u / width);
    return int32_t(std::llround(std::pow(10, -bal / 20) / (1 + std::pow(10, -bal / 20)) * 2147483648.0));
}
static bool blend(const char* name, const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base,
                  const std::vector<uint8_t>& simg, unsigned v) {
    // SEND only, no feedback, no dry: the ring is the same for every X, the output is the wet buffer.
    const P p{0, 0, 127, 127};
    Rig pat(pimg, &raw, base), stk(simg, nullptr, 0);
    int32_t cb = curve_q31(128 - v), ca = int32_t(0x80000000u - uint32_t(cb));
    long worst = 0, moved = 0;
    for (unsigned f = 0; f < FRAMES; ++f) {
        frame(pat.m, f, v, p); frame(stk.m, f, 0, p);
        if (f < 64) continue;                      // let the ramped gains settle
        for (unsigned t = 0; t < 8; ++t)
            for (unsigned i = 0; i < 32; i += 2) {
                int32_t l0 = audio(stk.m, f, t, i), r0 = audio(stk.m, f, t, i + 1);
                int32_t el = frac(ca, l0) + frac(cb, r0), er = frac(ca, r0) + frac(cb, l0);
                long dl = labs(long(int32_t(audio(pat.m, f, t, i))) - el), dr = labs(long(int32_t(audio(pat.m, f, t, i + 1))) - er);
                worst = std::max(worst, std::max(dl, dr));
                moved = std::max(moved, labs(long(int32_t(audio(pat.m, f, t, i))) - l0));
            }
    }
    if (worst > 64 || moved < 100000) {
        std::fprintf(stderr, "%s: worst error %ld LSB, largest change from uncrossed %ld%s\n", name, worst, moved,
                     moved ? "" : " (wet output silent or uncrossed)"); return false;
    }
    std::printf("  [PASS] %s: wet output is the cross blend of stock OFF, b %.4f, within %ld LSB (changes up to %ld from uncrossed)\n",
                name, cb / 2147483648.0, worst, moved);
    return true;
}
static void wav16(const std::string& path, const std::vector<int16_t>& d) {
    std::ofstream o(path, std::ios::binary);
    auto w32 = [&](uint32_t v) { o.write(reinterpret_cast<const char*>(&v), 4); };
    auto w16 = [&](uint16_t v) { o.write(reinterpret_cast<const char*>(&v), 2); };
    o.write("RIFF", 4); w32(36 + d.size() * 2); o.write("WAVEfmt ", 8); w32(16); w16(1); w16(2); w32(44100); w32(44100 * 4); w16(4); w16(16);
    o.write("data", 4); w32(d.size() * 2); o.write(reinterpret_cast<const char*>(d.data()), d.size() * 2);
}
static int audition(const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base, const std::string& dir) {
    const unsigned secs = 7, nframes = secs * 44100 / 16;
    g_tempo = 120;
    for (int left_only = 0; left_only < 2; ++left_only) {
        std::vector<int32_t> in(nframes * 32, 0);
        for (unsigned n = 0; n < nframes * 16; ++n) {   // 330 Hz burst, 120 ms, every 2 s
            unsigned pos = n % 88200;
            if (pos < 5292) {
                int32_t v = int32_t(std::sin(2 * M_PI * 330 * pos / 44100.0) * std::exp(-double(pos) / 1500.0) * 0x30000000);
                in[2 * n] = v; in[2 * n + 1] = left_only ? 0 : v;
            }
        }
        g_in = &in;
        for (unsigned x : {0u, 1u, 32u, 63u, 64u, 96u, 127u}) {
            Rig pat(pimg, &raw, base);
            std::vector<int16_t> out;
            const P p{80, 100, 100, 127};
            for (unsigned f = 0; f < nframes; ++f) {
                frame(pat.m, f, x, p);
                for (unsigned i = 0; i < 32; ++i) out.push_back(int16_t(int32_t(audio(pat.m, f, 0, i)) >> 16));
            }
            char name[96];
            std::snprintf(name, sizeof name, "%s/%s-X%03u.wav", dir.c_str(), left_only ? "left" : "mono", x);
            wav16(name, out);
            std::printf("  [WAV] %s\n", name);
        }
    }
    g_in = nullptr;
    return 0;
}
// Mean and max instructions per frame of the whole routine (eight tracks) over FRAMES frames, after 64 to settle.
static void cost_of(const std::vector<uint8_t>& img, const std::vector<uint8_t>* raw, uint32_t base, unsigned x, double& mean, uint64_t& mx) {
    Rig r(img, raw, base);
    const P p{90, 100, 100, 100};
    uint64_t sum = 0; mx = 0;
    for (unsigned f = 0; f < FRAMES; ++f) {
        frame(r.m, f, x, p);
        if (f < 64) continue;
        sum += g_steps; mx = std::max<uint64_t>(mx, g_steps);
    }
    mean = double(sum) / (FRAMES - 64);
}
static int cost(const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base, const std::vector<uint8_t>& simg) {
    double sm, pm; uint64_t sx, px;
    std::printf("instructions per frame, whole routine, 8 tracks (mean / max over %u frames)\n", FRAMES - 64);
    std::printf("%-28s %10s %10s %10s %8s %10s\n", "case", "stock", "patched", "extra", "extra%", "per track");
    struct C { const char* key; const char* name; unsigned id, px, sx; } cs[] = {
        {"none", "no DELAY on any track", 0, 0, 0},
        {"x0", "X=0 (stock OFF)", 8, 0, 0},
        {"blend", "shown -1 blend", 8, 127, 0},
        {"blend", "shown -32 blend", 8, 96, 0},
        {"blend", "shown -64 blend", 8, 64, 0},
        {"on", "X=1 (stock ON)", 8, 1, 1},
        {"slide", "X=2 slide", 8, 2, 1},
        {"slide", "X=32 slide", 8, 32, 1},
        {"slide", "X=63 slide", 8, 63, 1},
    };
    for (auto& c : cs) {
        g_id = c.id;
        cost_of(simg, nullptr, 0, c.sx, sm, sx);
        cost_of(pimg, &raw, base, c.px, pm, px);
        std::printf("%-28s %10.0f %10.0f %+10.0f %7.1f%% %+10.0f   (max %llu / %llu)\n", c.name, sm, pm, pm - sm,
                    100.0 * (pm - sm) / sm, (pm - sm) / 8, (unsigned long long)sx, (unsigned long long)px);
        std::printf("COST %s %llu %llu\n", c.key, (unsigned long long)sx, (unsigned long long)px);
    }
    g_id = 8;
    return 0;
}
// Mixed X: eight tracks at eight X values at once; each track must equal, bit for bit, the same track in a
// run where every track has that X (tracks are independent).
static bool mixed(const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base, const P& p) {
    static const unsigned xs[8] = {0, 1, 2, 32, 63, 64, 96, 127};   // stored: OFF, ON, slide x3, blend x3
    Rig mix(pimg, &raw, base);
    std::vector<Rig*> one;
    for (unsigned t = 0; t < 8; ++t) one.push_back(new Rig(pimg, &raw, base));
    bool ok = true; unsigned bad[8] = {0};
    for (unsigned f = 0; f < FRAMES; ++f) {
        g_xs = xs; frame(mix.m, f, 0, p); g_xs = nullptr;
        for (unsigned t = 0; t < 8; ++t) frame(one[t]->m, f, xs[t], p);
        for (unsigned t = 0; t < 8; ++t) {
            ot::Machine& a = mix.m; ot::Machine& b = one[t]->m;
            for (unsigned i = 0; i < 32; ++i) {
                if (audio(a, f, t, i) != audio(b, f, t, i)) ++bad[t];
                uint32_t ra = 0x4f502c10 + t * STRIDE + f * 128 + i * 4;
                if (a.read32(ra) != b.read32(ra)) ++bad[t];
            }
            for (unsigned j = 0; j < 68; j += 4)
                if (a.read32(0x80005f60 + t * 68 + j) != b.read32(0x80005f60 + t * 68 + j)) ++bad[t];
        }
    }
    for (unsigned t = 0; t < 8; ++t) {
        std::printf("  [%s] mixed X (fb %u): track %u at X=%u vs every track at X=%u: %u differing words over %u frames\n",
                    bad[t] ? "FAIL" : "PASS", p.fb, t + 1, xs[t], xs[t], bad[t], FRAMES);
        ok &= !bad[t];
    }
    for (auto r : one) delete r;
    return ok;
}
// Out-of-range X: every byte the hooks can read past the knob's 0..127 (X is one byte, read with mvz.b, so
// 128..255 is the whole set). Per value: the routine must finish, no output sample may sit at full scale, and
// the peak is compared with the same run at X & 127. Prints one line per value and a summary.
static bool robust(const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base) {
    const P p{90, 100, 127, 127};
    long worst_peak = 0, worst_ratio_x = 0; double worst_ratio = 0; unsigned full_total = 0, near = 0;
    for (unsigned x = 128; x <= 255; ++x) {
        Rig hi(pimg, &raw, base), lo(pimg, &raw, base);
        long peak = 0, rpeak = 0, lopeak = 0, diff = 0; unsigned full = 0;
        for (unsigned f = 0; f < FRAMES; ++f) {
            frame(hi.m, f, x, p); frame(lo.m, f, x & 127, p);
            for (unsigned t = 0; t < 8; ++t)
                for (unsigned i = 0; i < 32; ++i) {
                    int32_t a = int32_t(audio(hi.m, f, t, i)), b = int32_t(audio(lo.m, f, t, i));
                    peak = std::max(peak, labs(long(a))); lopeak = std::max(lopeak, labs(long(b)));
                    full += (a == INT32_MAX || a == INT32_MIN);
                    diff = std::max(diff, labs(long(a) - long(b)));
                    uint32_t ra = 0x4f502c10 + t * STRIDE + f * 128 + i * 4;
                    rpeak = std::max(rpeak, labs(long(int32_t(hi.m.read32(ra)))));
                }
        }
        double ratio = lopeak ? double(peak) / lopeak : 0;
        std::printf("  X=%3u: output peak %.3f FS (X=%3u: %.3f), ring peak %.3f, full-scale %u, diff from X=%u %.3f FS\n",
                    x, peak / 2147483648.0, x & 127, lopeak / 2147483648.0, rpeak / 2147483648.0, full, x & 127,
                    diff / 2147483648.0);
        worst_peak = std::max(worst_peak, peak); full_total += full; near += diff < 0.01 * 2147483648.0;
        if (ratio > worst_ratio) { worst_ratio = ratio; worst_ratio_x = x; }
    }
    std::printf("\n  summary over X=128..255: all 128 finished %u frames; highest output peak %.3f FS; "
                "samples at full scale %u; largest peak vs X & 127: %.2fx (X=%ld); within 0.01 FS of X & 127: %u of 128\n",
                FRAMES, worst_peak / 2147483648.0, full_total, worst_ratio, worst_ratio_x, near);
    return full_total == 0 && worst_ratio <= 1.5;
}
int main(int argc, char** argv) {
    if (argc == 6 && !std::strcmp(argv[5], "--mixed")) {
        auto pimg = read(argv[1]), raw = read(argv[2]);
        uint32_t base = std::strtoul(argv[3], nullptr, 16);
        bool ok = true;
        for (const P& p : {P{64, 100, 100, 100}, P{120, 127, 127, 60}}) ok &= mixed(pimg, raw, base, p);
        std::puts(ok ? "\nOK" : "\nFAILED");
        return ok ? 0 : 1;
    }
    if (argc == 6 && !std::strcmp(argv[5], "--robust")) {
        bool ok = robust(read(argv[1]), read(argv[2]), std::strtoul(argv[3], nullptr, 16));
        std::puts(ok ? "\nOK" : "\nFAILED");
        return ok ? 0 : 1;
    }
    if (argc == 6 && !std::strcmp(argv[5], "--cost"))
        return cost(read(argv[1]), read(argv[2]), std::strtoul(argv[3], nullptr, 16), read(argv[4]));
    if (argc == 7 && !std::strcmp(argv[5], "--wav"))
        return audition(read(argv[1]), read(argv[2]), std::strtoul(argv[3], nullptr, 16), argv[6]);
    if (argc != 5) { std::fprintf(stderr, "probe PATCHED_IMAGE RUNTIME BASE STOCK_MAINOS\n"); return 2; }
    auto pimg = read(argv[1]), raw = read(argv[2]), simg = read(argv[4]);
    uint32_t base = std::strtoul(argv[3], nullptr, 16);
    bool ok = true;
    const P mix{64, 100, 100, 100}, wetonly{90, 0, 127, 127}, fbhi{120, 127, 127, 60};
    for (const P* p : {&mix, &wetonly, &fbhi}) {
        char n[64];
        std::snprintf(n, sizeof n, "X=0 vs stock OFF (fb %u)", p->fb);       ok &= exact(n, pimg, raw, base, simg, 0, 0, *p);
        std::snprintf(n, sizeof n, "X=1 vs stock ON (fb %u)", p->fb);        ok &= exact(n, pimg, raw, base, simg, 1, 1, *p);
        if (!p->send) { std::snprintf(n, sizeof n, "X=63 dry vs stock ON (fb %u)", p->fb); ok &= exact(n, pimg, raw, base, simg, 63, 1, *p); }
    }
    g_id = 0;
    for (unsigned v : {0u, 32u, 100u}) {
        char n[48];
        std::snprintf(n, sizeof n, "not DELAY, byte 0 = %u, vs stock", v); ok &= exact(n, pimg, raw, base, simg, v, v, mix);
    }
    g_id = 8;
    const P nosend{64, 100, 100, 0}, slid{0, 0, 127, 127}, slidfb{90, 0, 127, 100};
    for (unsigned v : {2u, 32u, 63u}) {
        char n[48];
        std::snprintf(n, sizeof n, "X=%u dry (SEND 0) vs stock ON", v);  ok &= exact(n, pimg, raw, base, simg, v, 1, nosend);
        std::snprintf(n, sizeof n, "X=%u slide", v);                      ok &= slide(n, pimg, raw, base, simg, v, slid);
        std::snprintf(n, sizeof n, "X=%u slide with feedback", v);        ok &= slide(n, pimg, raw, base, simg, v, slidfb);
    }
    for (unsigned v : {127u, 126u, 102u, 101u, 100u, 97u, 96u, 95u, 92u, 91u, 90u, 65u, 64u}) {
        char n[40]; std::snprintf(n, sizeof n, "shown %d (stored %u) blend", int(v) - 128, v); ok &= blend(n, pimg, raw, base, simg, v);
    }
    std::puts(ok ? "\nOK" : "\nFAILED");
    return ok ? 0 : 1;
}
