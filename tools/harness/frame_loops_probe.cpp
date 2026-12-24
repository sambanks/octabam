// Exercise each entry in the linked image, including the indirect copy,
// the stereo dispatch table and the EMAC path on an active slew counter.
#include "machine.h"
#include "mc68k/Musashi/m68k.h"
#include "mc68k/cpuState.h"
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <random>
#include <vector>

using Bytes = std::vector<uint8_t>;
static Bytes load(const char* path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) { std::perror(path); std::exit(1); }
    return Bytes(std::istreambuf_iterator<char>(in), {});
}

enum Loop { Copy, Count, Stereo, Slew };
struct Result {
    unsigned instructions = 0;
    std::vector<uint32_t> state;
};

static Result run(ot::Machine& m, Loop loop, unsigned n) {
    constexpr uint32_t ram = 0x80000000, fp = ram + 0x1800, sp = fp - 256;
    auto cpu = m.getCpuState();
    auto set = [&](m68k_register_t reg, uint32_t value) { m68k_set_reg(cpu, reg, value); };
    std::mt19937 rng(n);
    for (unsigned i = 0; i < 0x2000; i += 4) m.write32(ram + i, rng());
    set(M68K_REG_SR, 0x2700);
    for (unsigned i = 0; i < 16; ++i) set(static_cast<m68k_register_t>(M68K_REG_D0 + i), rng());
    set(M68K_REG_A7, sp);
    set(M68K_REG_A6, fp);
    uint32_t start = 0, end = 0;
    switch (loop) {
    case Copy:
        set(M68K_REG_A2, ram + 0x200);
        m.write8(ram + 0x200 + 31, n % 4);
        switch (n % 4) {
        case 0: start = 0x40007b92; end = 0x40007bc6; break;
        case 1: start = 0x40007b92; end = 0x40007d60; break;
        case 2: start = 0x40007d4e; end = 0x40007d6c; break;
        case 3: start = 0x40007dc8; end = 0x40007dee; break;
        }
        break;
    case Count: {
        constexpr uint32_t steps[] = {1, 127, 0x04000000, 0x07ffffff, 0x08000000, 0x10000000};
        unsigned count = n % 18, step = steps[n / 18 % 6], mode = n / 108;
        set(M68K_REG_A3, ram);
        m.write32(sp + 44, count);
        m.write32(ram + 28, step);
        m.write32(ram + 4, mode != 0);
        m.write32(ram + 8, 2);
        m.write32(ram + 12, 0);
        m.write32(ram + 24, mode == 1 ? 0x7fffffffu : step + step / 2);
        m.write8(fp + 8, mode == 2 ? 3 : 127);
        start = 0x40004126; end = 0x40004172;
        break;
    }
    case Stereo:
        set(M68K_REG_A0, ram + 2 * (n & 1));
        set(M68K_REG_A3, ram + 0x400);
        set(M68K_REG_D0, n / 2);
        set(M68K_REG_D1, 3);
        start = 0x4000874e; end = 0x4000879a;
        break;
    case Slew:
        for (unsigned i = 0; i < 64; ++i) {
            // Idle, all smoothing, alternating, then each group alone
            // at zero (take the lane), one and a longer ramp.
            uint32_t value = rng() | 0x80000000u;
            if (n == 1 || (n == 2 && i % 2)) value = 160;
            if (n >= 3 && (n - 3) % 64 == i) value = (n - 3) / 64;
            m.write32(ram + 0xdb4 + 4 * i, value);
        }
        start = 0x4000d636; end = 0x4000d6ce;
        break;
    }
    set(M68K_REG_PC, start);
    Result r;
    while (m.pc() != end) {
        if (++r.instructions > 4000 || !m.step()) {
            std::fprintf(stderr, "loop %d case %u stopped at %08x\n", loop, n, m.pc());
            std::exit(1);
        }
    }
    for (unsigned i = 0; i < 16; ++i) {
        auto reg = static_cast<m68k_register_t>(M68K_REG_D0 + i);
        // The indirect call leaves its own function pointer in a3.
        if (loop == Copy && n % 4 < 2 && reg == M68K_REG_A3) continue;
        r.state.push_back(m68k_get_reg(cpu, reg));
    }
    for (unsigned i = 0; i < 0x2000; i += 4) {
        // Ignore dead stack below SP (memcpy's private register save).
        if (loop == Copy && ram + i < sp && ram + i >= sp - 32) continue;
        r.state.push_back(m.read32(ram + i));
    }
    return r;
}

int main(int argc, char** argv) {
    if (argc != 5) return 2;
    constexpr unsigned cases[] = {64, 432, 130, 195};
    std::vector<Result> refs;
    {
        auto stock = load(argv[1]);
        ot::Machine m(stock);
        for (Loop loop : {Copy, Count, Stereo, Slew})
            for (unsigned n = 0; n < cases[loop]; ++n) refs.push_back(run(m, loop, n));
    }
    auto image = load(argv[2]), runtime = load(argv[3]);
    ot::Machine m(image);
    uint32_t base = std::strtoul(argv[4], nullptr, 16);
    for (unsigned i = 0; i < runtime.size(); ++i) m.write8(base + i, runtime[i]);
    constexpr const char* names[] = {"copy", "chunk count", "stereo", "slew"};
    unsigned index = 0;
    for (Loop loop : {Copy, Count, Stereo, Slew}) {
        for (unsigned n = 0; n < cases[loop]; ++n) {
            auto got = run(m, loop, n);
            const auto& ref = refs[index++];
            bool common = loop == Copy || (loop == Count && n == 16) ||
                          (loop == Stereo && n == 32) || (loop == Slew && n == 0);
            // Bound the extra work even when all tracks are smoothing.
            if (got.state != ref.state || (common && got.instructions >= ref.instructions)
                || (loop == Slew && got.instructions > ref.instructions + 104)) {
                std::fprintf(stderr, "%s case %u: state equal %d, stock %u patched %u\n",
                             names[loop], n, int(got.state == ref.state), ref.instructions, got.instructions);
                return 1;
            }
            if (n == 0 || (common && loop != Copy) || (loop == Slew && n <= 2))
                std::printf("%s case %u: stock %u patched %u\n", names[loop], n, ref.instructions, got.instructions);
        }
    }
    std::printf("PASS frame loops: %u comparisons\n", index);
}
