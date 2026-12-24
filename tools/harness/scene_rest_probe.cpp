// Run the frame builder's whole scene morph (0x4000cc62..0x4000cf40) against the linked SCENE REST detour.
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

// What the morph must keep: all of SRAM, the stack and the registers the code after it reads.
static Result run(ot::Machine& m, unsigned test) {
    constexpr uint32_t stack = 0x47001000;
    auto cpu = m.getCpuState();
    std::mt19937 rng(test);
    for (unsigned i = 0; i < 0x7000; i += 4) m.write32(0x80000000 + i, rng());
    for (unsigned i = 0; i < 16; ++i) m68k_set_reg(cpu, static_cast<m68k_register_t>(M68K_REG_D0 + i), rng());
    m68k_set_reg(cpu, M68K_REG_SR, 0x2700);
    m68k_set_reg(cpu, M68K_REG_A7, stack);
    for (unsigned i = 0; i < 256; i += 4) m.write32(stack + i, rng());
    // Both ping halves: the playback record strides 48 bytes a track, the DSP record 64.
    unsigned ping = (test / 16) & 1;
    m.write32(stack + 60, 0x80000490 + ping * 384);
    m.write32(stack + 136, 0x80000090 + ping * 512);
    m.write8(0x80000006, test / 8 % 3 == 1);    // scene A muted
    m.write8(0x80000007, test / 8 % 3 == 2);    // scene B muted
    for (unsigned t = 0; t < 8; ++t) {
        // The weights: the crossfader's for a random position, its two ends, or 0 (no crossfader message yet).
        unsigned xf = test % 16 == 7 ? 0 : test % 16 == 8 ? 127 : rng() % 128;
        uint16_t w = m.read16(0x400bcd90 + 2 * xf);
        m.write32(0x80003c60 + 4 * t, test % 5 == 4 ? 0 : (uint32_t(w) << 16) | uint16_t(0x8000 - w));
        // Per case: no locks, every parameter locked on both sides, one side of one parameter, or a random share.
        for (unsigned j = 0; j < 64; ++j) {
            bool lock = false;
            switch (test % 8) {
                case 0: break;
                case 1: lock = true; break;
                case 2: lock = j == (test / 8 + 7 * t) % 60; break;
                default: lock = rng() % 8 < test % 8 - 2; break;
            }
            m.write8(0x80000ed4 + 64 * t + j, lock ? rng() % 128 : 255);
        }
    }
    m68k_set_reg(cpu, M68K_REG_PC, 0x4000cc62); // MACSR, then lea 12(sp)
    m68k_set_reg(cpu, M68K_REG_A7, stack - 12);
    Result r{};
    while (m.pc() != 0x4000cc6c) if (!m.step()) std::exit(1);
    while (m.pc() != 0x4000cf40) {
        if (++r.instructions > 9000 || !m.step()) {
            std::fprintf(stderr, "case %u stopped at %08x\n", test, m.pc());
            std::exit(1);
        }
    }
    for (unsigned i = 0; i < 0x7000; i += 4) r.words.push_back(m.read32(0x80000000 + i));
    for (unsigned i = 0; i < 256; i += 4) r.words.push_back(m.read32(stack + i));
    r.words.push_back(m68k_get_reg(cpu, M68K_REG_D7));
    r.words.push_back(m68k_get_reg(cpu, M68K_REG_A7));
    return r;
}

// A track's first trig in a new Part: 0x4000c0b4 up to the end of the scene rows' copy.
static Result part(ot::Machine& m, unsigned test) {
    constexpr uint32_t stack = 0x47001000, parts = 0x40170f70;
    auto cpu = m.getCpuState();
    std::mt19937 rng(test);
    unsigned track = test % 8, bank = rng() % 2, index = rng() % 4;
    for (unsigned i = 0; i < 0x7000; i += 4) m.write32(0x80000000 + i, rng());
    for (unsigned i = 0; i < 256; i += 4) m.write32(stack + i, rng());
    uint32_t base = parts + bank * 635712 + index * 6322;
    for (unsigned i = 0; i < 6322; ++i) m.write8(base + i, rng());
    m.write8(base, rng() % 16);                 // the scenes
    m.write8(base + 1, rng() % 16);
    m.write8(base + 0x12 + track, rng() % 5);   // the machine
    for (unsigned i = 0; i < 16; ++i) m68k_set_reg(cpu, static_cast<m68k_register_t>(M68K_REG_D0 + i), rng());
    m68k_set_reg(cpu, M68K_REG_D6, bank);
    m68k_set_reg(cpu, M68K_REG_D7, index);
    m68k_set_reg(cpu, M68K_REG_SR, 0x2700);
    m68k_set_reg(cpu, M68K_REG_A7, stack);
    m.write32(stack + 114, track);
    m.write32(stack + 208, 0x8000082f + 72 * track);
    m68k_set_reg(cpu, M68K_REG_PC, 0x4000c0b4);
    Result r{};
    while (m.pc() != 0x4000c28e) {
        if (++r.instructions > 3000 || !m.step()) {
            std::fprintf(stderr, "part case %u stopped at %08x\n", test, m.pc());
            std::exit(1);
        }
    }
    for (unsigned i = 0; i < 0x7000; i += 4) r.words.push_back(m.read32(0x80000000 + i));
    for (unsigned i = 0; i < 256; i += 4) r.words.push_back(m.read32(stack + i));
    for (auto reg : {M68K_REG_D2, M68K_REG_D3, M68K_REG_D6, M68K_REG_D7, M68K_REG_A4, M68K_REG_A7})
        r.words.push_back(m68k_get_reg(cpu, reg));
    return r;
}

int main(int argc, char** argv) {
    if (argc != 5) return 2;
    constexpr unsigned cases = 512, parts = 64;
    std::vector<Result> refs, partRefs;
    {
        auto stock = load(argv[1]);
        ot::Machine m(stock);
        for (unsigned i = 0; i < cases; ++i) refs.push_back(run(m, i));
        for (unsigned i = 0; i < parts; ++i) partRefs.push_back(part(m, i));
    }
    auto image = load(argv[2]), runtime = load(argv[3]);
    ot::Machine m(image);
    uint32_t base = std::strtoul(argv[4], nullptr, 16);
    for (unsigned i = 0; i < runtime.size(); ++i) m.write8(base + i, runtime[i]);
    // A case is wrong if any word differs, or if it does not save the instructions it should.
    auto check = [](const char* what, unsigned i, const Result& ref, const Result& got, int saving) {
        if (got.words == ref.words && int(got.instructions) + saving <= int(ref.instructions)) return;
        std::fprintf(stderr, "%s case %u: state equal %d, stock %u patched %u\n",
                     what, i, int(got.words == ref.words), ref.instructions, got.instructions);
        std::exit(1);
    };
    for (unsigned i = 0; i < cases; ++i) {
        auto got = run(m, i);
        // Tracks without a lock rest, and locking everything costs less than stock, as does anything with a scene
        // muted. Locks scattered at random with both scenes on may cost more; by how much is bounded.
        const int muted = i / 8 % 3 != 0;
        check("morph", i, refs[i], got, i % 8 == 0 ? 1400 : i % 8 == 1 ? 150 : muted ? -100 : -1000);
        if (i < 24) std::printf("morph case %u: stock %u patched %u\n", i, refs[i].instructions, got.instructions);
    }
    for (unsigned i = 0; i < parts; ++i) {
        auto got = part(m, i);
        check("part", i, partRefs[i], got, 700);
        if (i < 2) std::printf("part case %u: stock %u patched %u\n", i, partRefs[i].instructions, got.instructions);
    }
    std::printf("PASS scene rest: %u morphs, %u Part copies\n", cases, parts);
}
