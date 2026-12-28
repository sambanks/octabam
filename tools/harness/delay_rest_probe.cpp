// DELAY REST: run the COMPLETE stock delay routine (0x400031a0, eight tracks, synchronous eDMA model) on the
// patched image and on the stock image, frame by frame on the same input, knobs and FX2, and compare.
//
//   none     no track on DELAY: audio, the ring words each frame writes and the 68-byte state records are
//            bit-identical to stock while the tracks rest, and the routine starts no tap or ring transfer
//   unfed    every track on DELAY, SEND 0 from the start: the same, bit-identical
//   fed      SEND open for a while, then shut with feedback: the tracks rest once their delay has died away;
//            audio within FLOOR of stock throughout (stock's residue below the floor is what a rest leaves out)
//   refed    the same until every track rests on its residue, then SEND opens on every track and shuts:
//            audio within FLOOR (the skipped taps read as silence in place of the residue)
//   reopen   tracks rest, then SEND opens and shuts on tracks at seeded random frames: audio within FLOOR of
//            stock, every track rests again
//   --cost   instructions and transfers a frame, the whole routine: stock, patched resting, patched not resting
//
// Arguments: PATCHED_IMAGE RUNTIME BASE STOCK_MAINOS STATE (STATE = drest_state's address, hex).
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <random>
#include <string>
#include <vector>
#include "machine.h"
#include "periph.h"
#include "mc68k/Musashi/m68k.h"
#include "mc68k/cpuState.h"

static constexpr uint32_t stack = 0x47100000, endpc = 0x47200000, STRIDE = 1411328, RING = 0x4f502c10;
static constexpr unsigned LAP = 11025;      // rest.s: frames in one ring lap
static constexpr long FLOOR = 2048;         // rest.s: silence is every word within this of zero
static uint32_t g_state = 0;                // drest_state

static std::vector<uint8_t> read(const char *p) {
    std::ifstream f(p, std::ios::binary);
    return {std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>()};
}
static uint64_t g_steps = 0;
static void run(ot::Machine& m, uint32_t pc, uint32_t until, unsigned max) {
    m68k_set_reg(m.getCpuState(), M68K_REG_PC, pc);
    unsigned n = 0;
    while (m.pc() != until && n++ < max) if (!m.step()) break;
    g_steps = n;
    if (m.pc() != until) { std::fprintf(stderr, "stopped at %08x, wanted %08x\n", m.pc(), until); std::exit(1); }
}
struct Rig {
    ot::Machine m; ot::Edma dma; uint64_t moves = 0;
    Rig(const std::vector<uint8_t>& image, const std::vector<uint8_t>* raw, uint32_t base) : m(image) {
        m.setPeripheralHandlers(
            [this](uint32_t a, uint8_t n, uint32_t& v) {
                if (a < ot::Edma::g_base || a >= ot::Edma::g_tcd + 512) return false;
                v = dma.read(a, n); return true;
            },
            [this](uint32_t a, uint8_t n, uint32_t v) {
                if (a >= ot::Edma::g_base && a < ot::Edma::g_tcd + 512) dma.write(a, n, v, false);
            });
        dma.setDataHooks({}, [this](uint32_t ch) {
            auto src = dma.tcdField(ch, 0, 4), dst = dma.tcdField(ch, 16, 4);
            auto size = dma.tcdField(ch, 8, 4) * dma.minorLoops(ch);
            if (size > 144) { std::fprintf(stderr, "bad delay DMA size %u\n", size); std::exit(1); }
            std::vector<uint8_t> b(size);
            for (unsigned i = 0; i < size; ++i) b[i] = m.read8(src + i);
            for (unsigned i = 0; i < size; ++i) m.write8(dst + i, b[i]);
            ++moves;
        });
        if (raw) for (unsigned i = 0; i < raw->size(); ++i) m.write8(base + i, (*raw)[i]);
        m68k_set_reg(m.getCpuState(), M68K_REG_SR, 0x2700);
        m68k_set_reg(m.getCpuState(), M68K_REG_SP, stack);
        m.write32(stack, endpc);
        run(m, 0x40002f44, endpc, 5000000);
    }
};
// One frame of the whole routine. id: every track's FX2; send[t]: the track's SEND knob (0..127).
static void frame(ot::Machine& m, unsigned f, unsigned id, const unsigned* send, unsigned fb) {
    unsigned slot = f & 3, audioSlot = f & 1;
    m.write32(0x800000e0, audioSlot); m.write32(0x80004804, slot);
    m.write32(0x8000181c, 120 * 24);
    for (unsigned t = 0; t < 8; ++t) {
        auto knobs = 0x80001a00 + slot * 96 + t * 12, setup = 0x80001b80 + slot * 64 + t * 8;
        for (unsigned i = 0; i < 8; ++i) m.write8(setup + i, 0);
        m.write8(setup + 2, 100); m.write8(setup + 7, id);         // DIR, the FX2 id
        m.write8(0x80000eb4 + audioSlot * 8 + t, 1);
        const unsigned k[6] = {(3 + 5 * t) % 64, fb, 110, 0, 127, send[t]};
        for (unsigned i = 0; i < 6; ++i) m.write16(knobs + 2 * i, k[i] << 8);
        for (unsigned i = 0; i < 32; ++i) {
            int32_t s = int32_t(std::sin((f * 16 + i / 2) * .0627 * (1 + t * .13) + (i & 1) * 1.3) * 0x20000000);
            m.write32(0x80003190 + audioSlot * 1024 + t * 128 + 4 * i, s);
        }
    }
    m68k_set_reg(m.getCpuState(), M68K_REG_SP, stack); m.write32(stack, endpc);
    run(m, 0x400031a0, endpc, 250000);
}
static uint32_t audio(ot::Machine& m, unsigned f, unsigned t, unsigned i) {
    return m.read32(0x80003190 + (f & 1) * 1024 + t * 128 + 4 * i);
}
static unsigned resting(ot::Machine& m) {
    unsigned n = 0;
    for (unsigned t = 0; t < 8; ++t) n += m.read8(g_state + t) != 0;
    return n;
}
struct Result { long audio = 0, ring = 0, state = 0; uint64_t energy = 0; unsigned rested = 0, maxRest = 0; };

// Patched against stock over `frames` frames. sendAt(f, t) gives the SEND knob. exact: every word equal.
template <class S>
static bool compare(const char* name, const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base,
                    const std::vector<uint8_t>& simg, unsigned id, unsigned fb, unsigned frames, S sendAt, bool exact,
                    unsigned wantRest, Result& r, unsigned wantPeak = 0) {
    Rig pat(pimg, &raw, base), stk(simg, nullptr, 0);
    unsigned send[8];
    for (unsigned f = 0; f < frames; ++f) {
        uint32_t wpos[8];
        for (unsigned t = 0; t < 8; ++t) { send[t] = sendAt(f, t); wpos[t] = stk.m.read32(0x80005f9c + 68 * t); }
        frame(pat.m, f, id, send, fb); frame(stk.m, f, id, send, fb);
        for (unsigned t = 0; t < 8; ++t) {
            for (unsigned i = 0; i < 32; ++i) {
                int32_t a = int32_t(audio(pat.m, f, t, i)), b = int32_t(audio(stk.m, f, t, i));
                r.audio = std::max(r.audio, labs(long(a) - b)); r.energy += (b >> 16) != 0;
                uint32_t ra = RING + t * STRIDE + wpos[t] + 4 * i;
                r.ring = std::max(r.ring, labs(long(int32_t(pat.m.read32(ra))) - long(int32_t(stk.m.read32(ra)))));
            }
            for (unsigned j = 0; j < 68; j += 4) {
                uint32_t a = pat.m.read32(0x80005f60 + t * 68 + j), b = stk.m.read32(0x80005f60 + t * 68 + j);
                if (j >= 28 && j < 44) r.state = std::max(r.state, labs(long(int32_t(a)) - long(int32_t(b))));
                else if (a != b) {
                    std::fprintf(stderr, "%s: frame %u track %u state +%u %08x/%08x\n", name, f, t, j, a, b); return false;
                }
            }
            if (exact && (r.audio || r.ring || r.state)) {
                std::fprintf(stderr, "%s: frame %u track %u differs (audio %ld, ring %ld, filter %ld)\n", name, f, t,
                             r.audio, r.ring, r.state);
                return false;
            }
        }
        unsigned n = resting(pat.m);
        r.maxRest = std::max(r.maxRest, n);
        if (f + 1 == frames) r.rested = n;
    }
    bool ok = r.energy && r.audio <= FLOOR && r.rested >= wantRest && r.maxRest >= wantPeak;
    std::printf("  [%s] %s: %u frames, audio %s%ld, ring %ld, filter state %ld; %u of 8 tracks rest at most, %u at the end\n",
                ok ? "PASS" : "FAIL", name, frames, exact ? "bit-identical, " : "within ", r.audio, r.ring, r.state,
                r.maxRest, r.rested);
    return ok;
}
static int cost(const std::vector<uint8_t>& pimg, const std::vector<uint8_t>& raw, uint32_t base, const std::vector<uint8_t>& simg) {
    unsigned shut[8] = {}, open[8] = {100, 100, 100, 100, 100, 100, 100, 100};
    auto measure = [&](const std::vector<uint8_t>& img, const std::vector<uint8_t>* rw, unsigned id, const unsigned* send,
                       double& ins, double& moves, double& initial) {
        Rig r(img, rw, base);
        uint64_t sum = 0, m0 = 0, first = 0;
        const unsigned start = 64, samples = 1000, from = LAP + start, to = from + samples;
        for (unsigned f = 0; f < to; ++f) {
            if (f == from) m0 = r.moves;
            frame(r.m, f, id, send, 60);
            if (f >= start && f < start + samples) first += g_steps;
            if (f >= from) sum += g_steps;
        }
        initial = double(first) / samples;
        ins = double(sum) / (to - from); moves = double(r.moves - m0) / (to - from);
    };
    struct C { const char* key; unsigned id; const unsigned* send; } cs[] = {
        {"none", 0, shut}, {"unfed", 8, shut}, {"open", 8, open}};
    std::printf("8 tracks, 1000-frame means: FIRST instructions during lap one, COST instructions and transfers after it\n");
    for (const C& c : cs) {
        double si, sm, pi, pm, sfirst, pfirst;
        measure(simg, nullptr, c.id, c.send, si, sm, sfirst);
        measure(pimg, &raw, c.id, c.send, pi, pm, pfirst);
        std::printf("FIRST %s %.0f %.0f\n", c.key, sfirst, pfirst);
        std::printf("COST %s %.0f %.0f %.1f %.1f\n", c.key, si, pi, sm, pm);
    }
    return 0;
}
int main(int argc, char** argv) {
    if (argc < 6) { std::fprintf(stderr, "probe PATCHED_IMAGE RUNTIME BASE STOCK_MAINOS STATE [--cost]\n"); return 2; }
    auto pimg = read(argv[1]), raw = read(argv[2]), simg = read(argv[4]);
    uint32_t base = std::strtoul(argv[3], nullptr, 16);
    g_state = std::strtoul(argv[5], nullptr, 16);
    if (argc == 7 && !std::strcmp(argv[6], "--cost")) return cost(pimg, raw, base, simg);
    bool ok = true;
    const unsigned N = LAP + 1500;
    {
        Result r;
        ok &= compare("no track on DELAY", pimg, raw, base, simg, 0, 60, N, [](unsigned, unsigned) { return 0u; }, true, 8, r);
    }
    {
        Result r;
        ok &= compare("DELAY on every track, SEND 0", pimg, raw, base, simg, 8, 90, N, [](unsigned, unsigned) { return 0u; },
                      true, 8, r);
    }
    {
        Result r;   // fed for 300 frames, a different SEND a track, then shut with feedback
        ok &= compare("DELAY fed, then SEND shut with feedback", pimg, raw, base, simg, 8, 30, 300 + 35000 + LAP,
                      [](unsigned f, unsigned t) { return f < 300 ? 20u + 13u * t : 0u; }, false, 8, r);
    }
    {
        Result r;   // as above until every track rests on its residue, then SEND opens on every track and shuts again
        const unsigned again = 300 + 35000 + LAP;
        ok &= compare("SEND reopened on tracks resting after a feed", pimg, raw, base, simg, 8, 30, again + 2000,
                      [=](unsigned f, unsigned t) {
                          return f < 300 ? 20u + 13u * t : (f >= again + 7 * t && f < again + 7 * t + 150) ? 90u : 0u;
                      }, false, 0, r, 8);
    }
    {
        Result r;   // all rest, then each track opens and shuts its SEND at seeded random frames, then all rest again
        std::vector<std::vector<unsigned>> s(8);
        std::mt19937 g(1401);
        const unsigned busyFrom = LAP + 200, busyTo = busyFrom + 3000, total = busyTo + 35000 + LAP;
        for (unsigned t = 0; t < 8; ++t) {
            s[t].assign(total, 0);
            for (unsigned f = busyFrom; f < busyTo;) {
                unsigned shut = 20 + g() % 300, open = 1 + g() % 120, level = 1 + g() % 127;
                f += shut;
                for (unsigned k = 0; k < open && f < busyTo; ++k, ++f) s[t][f] = level;
            }
        }
        ok &= compare("SEND opening and shutting while tracks rest", pimg, raw, base, simg, 8, 30, total,
                      [&](unsigned f, unsigned t) { return s[t][f]; }, false, 8, r);
    }
    std::puts(ok ? "\nOK" : "\nFAILED");
    return ok ? 0 : 1;
}
