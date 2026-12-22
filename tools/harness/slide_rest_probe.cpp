// Run the complete stock interpolation loop, including its EMAC setup and
// the per-track ramp update, against the linked SLIDE REST detour.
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
static Bytes load(const char* file) {
    std::ifstream in(file, std::ios::binary);
    if (!in) { std::perror(file); std::exit(1); }
    return Bytes(std::istreambuf_iterator<char>(in), {});
}

struct Result {
    unsigned instructions;
    std::vector<uint32_t> words;
};

static Result run(ot::Machine& m, unsigned test) {
    constexpr uint32_t stack = 0x47001000;
    auto cpu = m.getCpuState();
    std::mt19937 rng(test);
    for (unsigned i = 0; i < 0x2000; i += 4) m.write32(0x80000000 + i, rng());
    for (unsigned i = 0; i < 16; ++i) m68k_set_reg(cpu, static_cast<m68k_register_t>(M68K_REG_D0 + i), rng());
    m68k_set_reg(cpu, M68K_REG_SR, 0x2700);
    m68k_set_reg(cpu, M68K_REG_A7, stack);
    // Both ping halves. The two destinations stride 48 and 64 bytes per track.
    m.write32(stack + 140, ((test / 4) & 1) * 384);
    m.write32(stack + 106, ((test / 4) & 1) * 512);
    for (unsigned t = 0; t < 8; ++t) {
        uint32_t record = 0x80001658 + t * 32;
        // All empty, all active, alternating and a single nonzero byte.
        if (test % 4 == 1 || (test % 4 == 2 && t % 2)) continue;
        for (unsigned j = 0; j < 32; j += 4) m.write32(record + j, 0);
        if (test % 4 == 3) m.write8(record + (test / 8 + t) % 32, 0x80);
    }
    m68k_set_reg(cpu, M68K_REG_PC, 0x4000cb9a);
    Result r{};
    while (m.pc() != 0x4000cc62) {
        if (++r.instructions > 4000 || !m.step()) {
            std::fprintf(stderr, "case %u stopped at %08x\n", test, m.pc());
            std::exit(1);
        }
    }
    for (unsigned i = 0; i < 0x2000; i += 4) r.words.push_back(m.read32(0x80000000 + i));
    for (unsigned i = 0; i < 16; ++i)
        r.words.push_back(m68k_get_reg(cpu, static_cast<m68k_register_t>(M68K_REG_D0 + i)));
    return r;
}

int main(int argc, char** argv) {
    if (argc != 5) return 2;
    constexpr unsigned cases = 512;
    std::vector<Result> refs;
    {
        auto stock = load(argv[1]);
        ot::Machine m(stock);
        for (unsigned i = 0; i < cases; ++i) refs.push_back(run(m, i));
    }
    auto image = load(argv[2]), runtime = load(argv[3]);
    ot::Machine m(image);
    uint32_t base = std::strtoul(argv[4], nullptr, 16);
    for (unsigned i = 0; i < runtime.size(); ++i) m.write8(base + i, runtime[i]);
    for (unsigned i = 0; i < cases; ++i) {
        auto got = run(m, i);
        const auto& ref = refs[i];
        if (got.words != ref.words || (i % 4 == 0 && got.instructions + 1400 > ref.instructions)
            || got.instructions > ref.instructions + 96) {
            std::fprintf(stderr, "case %u: state equal %d, stock %u patched %u\n",
                         i, int(got.words == ref.words), ref.instructions, got.instructions);
            return 1;
        }
        if (i < 4) std::printf("case %u: stock %u patched %u\n", i, ref.instructions, got.instructions);
    }
    std::printf("PASS slide rest: %u comparisons\n", cases);
}
