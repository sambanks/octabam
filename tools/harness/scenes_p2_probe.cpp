// Run SCENES P2's frame pass (detour at 0x4000cf40, back at 0x4000cf4a) on random Parts, scenes and crossfader
// positions, and compare every voice record byte with the formula: (A*wA + B*wB + 0x4000) >> 15 for a locked
// slot, a select taking one side whole, everything else as it was.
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

constexpr uint32_t blob = 0x400e21e0, stack = 0x47001000, sram = 0x80000000, sramSize = 0x7000;
static uint32_t part(unsigned bank, unsigned index) { return blob + bank * 0x9b340 + index * 0x18b2; }

int main(int argc, char** argv) {
    if (argc != 5) return 2;
    auto image = load(argv[1]), runtime = load(argv[2]);
    const uint32_t base = std::strtoul(argv[3], nullptr, 16), desc2 = std::strtoul(argv[4], nullptr, 16);
    constexpr uint32_t desc1 = 0x400d5f58;
    constexpr unsigned cases = 2048, banks = 2;
    ot::Machine m(image);
    for (unsigned i = 0; i < runtime.size(); ++i) m.write8(base + i, runtime[i]);
    auto cpu = m.getCpuState();
    std::mt19937 rng(1);

    // Parts 0..3: scenes without a lock, with one a scene, with about half their cells, with all eight.
    for (unsigned b = 0; b < banks; ++b) for (unsigned p = 0; p < 4; ++p) {
        const uint32_t at = part(b, p);
        for (unsigned t = 0; t < 8; ++t) {
            m.write8(at + 0x8ed80 + t, rng() % 32);     // the FX1 and FX2 ids
            m.write8(at + 0x8ed88 + t, rng() % 32);
        }
        for (unsigned s = 0; s < 16; ++s) for (unsigned c = 0; c < 8; ++c) {
            const bool lock = p == 1 ? c == s % 8 : p == 2 ? rng() % 2 : p == 3;
            const uint32_t cell = at + 0x8f400 + s * 256 + c * 32;
            m.write8(cell, lock ? (rng() % 8 << 4) | (rng() % 2 << 3) | rng() % 6 : 255);
            m.write8(cell + 1, rng() % 128);
        }
    }

    unsigned long total[4] = {}, count[4] = {};
    unsigned locked = 0, selects = 0;
    for (unsigned test = 0; test < cases; ++test) {
        for (unsigned i = 0; i < sramSize; i += 4) m.write32(sram + i, rng());
        const unsigned kind = test / 8 % 4;             // the Part every track plays; the bank and scenes vary
        const uint32_t records = sram + 0x90 + (test & 1) * 512;
        const bool offA = test % 7 == 3 || test % 7 == 5, offB = test % 7 == 4 || test % 7 == 5;
        m.write8(sram + 6, offA);
        m.write8(sram + 7, offB);
        for (unsigned b = 0; b < banks; ++b) {
            // Selectors stay for some cases, so rows are used again; 255 is no scene.
            if (test % 3) break;
            m.write8(part(b, kind) + 0x8ed90, rng() % 9 ? rng() % 16 : 255);
            m.write8(part(b, kind) + 0x8ed91, rng() % 9 ? rng() % 16 : 255);
        }
        std::vector<int32_t> weights(8);
        for (unsigned t = 0; t < 8; ++t) {
            m.write8(sram + 0x182a + t, rng() % 16 ? rng() % banks : 255);
            m.write8(sram + 0x1832 + t, kind);
            const unsigned xf = test % 16 == 7 ? 0 : test % 16 == 8 ? 127 : rng() % 128;
            weights[t] = xf == 127 ? 0x8000 : xf * 258;
            m.write32(sram + 0x3c60 + 4 * t, (uint32_t(uint16_t(-weights[t])) << 16) | uint16_t(weights[t] - 0x8000));
        }
        std::vector<uint8_t> want;
        for (unsigned i = 0; i < sramSize; ++i) want.push_back(m.read8(sram + i));
        for (unsigned t = 0; t < 8 && !(offA && offB); ++t) {
            const unsigned bank = m.read8(sram + 0x182a + t);
            if (bank == 255) continue;
            const uint32_t at = part(bank, kind);
            int lock[2][2][6];
            for (auto& side : lock) for (auto& fx : side) for (int& v : fx) v = -1;
            for (unsigned side = 0; side < 2; ++side) {
                const unsigned scene = m.read8(at + 0x8ed90 + side);
                if (scene > 15 || (side ? offB : offA)) continue;
                for (unsigned c = 0; c < 8; ++c) {
                    const uint32_t cell = at + 0x8f400 + scene * 256 + c * 32;
                    const unsigned key = m.read8(cell);
                    if (key < 128 && key >> 4 == t) lock[side][key >> 3 & 1][key & 7] = m.read8(cell + 1);
                }
            }
            for (unsigned fx1 = 0; fx1 < 2; ++fx1) for (unsigned k = 0; k < 6; ++k) {
                int a = lock[0][fx1][k], b = lock[1][fx1][k];
                if (a < 0 && b < 0) continue;
                uint8_t& out = want[records - sram + 64 * t + (fx1 ? 36 : 48) + k];
                if (a < 0) a = out;
                if (b < 0) b = out;
                const unsigned id = m.read8(at + (fx1 ? 0x8ed80 : 0x8ed88) + t);
                const uint32_t desc = m.read32((fx1 ? desc1 : desc2) + 4 * id);
                const bool select = desc && int32_t(m.read32(desc + 0x9a + 4 * (6 + k))) < 128;
                const int wA = weights[t];
                out = select ? (wA >= 0x4000 ? a : b) : (a * wA + b * (0x8000 - wA) + 0x4000) >> 15;
                ++locked;
                selects += select;
            }
        }
        for (unsigned i = 0; i < 16; ++i) m68k_set_reg(cpu, static_cast<m68k_register_t>(M68K_REG_D0 + i), rng());
        m68k_set_reg(cpu, M68K_REG_SR, 0x2700);
        m68k_set_reg(cpu, M68K_REG_A7, stack);
        m.write32(stack + 128, 0x1000);
        m.write32(stack + 136, records);
        m68k_set_reg(cpu, M68K_REG_PC, 0x4000cf40);
        unsigned steps = 0;
        while (m.pc() != 0x4000cf4a)
            if (++steps > 20000 || !m.step()) {
                std::fprintf(stderr, "case %u stopped at %08x\n", test, m.pc());
                return 1;
            }
        total[kind] += steps;
        ++count[kind];
        for (unsigned i = 0; i < sramSize; ++i) if (m.read8(sram + i) != want[i]) {
            std::fprintf(stderr, "case %u: %08x is %02x, want %02x\n", test, sram + i, m.read8(sram + i), want[i]);
            return 1;
        }
        if (m68k_get_reg(cpu, M68K_REG_A7) != stack || m68k_get_reg(cpu, M68K_REG_A2) != 0x80001660) {
            std::fprintf(stderr, "case %u: a7 or a2 is wrong on the way out\n", test);
            return 1;
        }
    }
    if (locked < 5000 || selects < 500 || selects > locked - 500) {
        std::fprintf(stderr, "the cases reach too little: %u locked slots, %u selects\n", locked, selects);
        return 1;
    }
    const char* what[4] = {"no locks", "one lock a scene", "half the cells", "all eight cells"};
    for (unsigned k = 0; k < 4; ++k) std::printf("%s: %lu instructions a frame\n", what[k], total[k] / count[k]);
    std::printf("PASS scenes p2 frame pass: %u frames, %u locked slots, %u of them selects\n", cases, locked, selects);
}
