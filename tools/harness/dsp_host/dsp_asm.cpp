// Minimal DSP56300 assembler driver.
//
// dsp56kEmu's Assembler handles one instruction at a time and knows nothing about
// labels, so this adds a two-pass wrapper: pass 1 sizes every instruction and
// records label addresses, pass 2 assembles with labels resolved as P symbols.
//
// Output is a module blob in the same 24-bit little-endian packing the Octatrack
// payloads use, ready to be inserted by tools/dsp_patch.py.
//
//   dsp_asm -in src.asm -org <hex> [-out blob.bin] [-list] [-short]
//
// A relative branch to a label (bra/bsr/bcc) takes the displacement from its
// own address, forward or backward; the assembler emits the two-word form.
// -short: a branch to a label whose displacement fits -256..255 is emitted in
// the chip's one-word form instead. Without it every word is as before.
//
// Source syntax: one instruction per line, ';' comments, "label:" on its own line
// or leading a line. Blank lines ignored.
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "dsp56kEmu/assembler.h"
#include "dsp56kEmu/disasm.h"
#include "dsp56kEmu/opcodes.h"

using namespace dsp56k;

namespace {

std::string trim(std::string s) {
    const auto c = s.find(';');
    if (c != std::string::npos) s = s.substr(0, c);
    while (!s.empty() && isspace(static_cast<unsigned char>(s.front()))) s.erase(s.begin());
    while (!s.empty() && isspace(static_cast<unsigned char>(s.back()))) s.pop_back();
    return s;
}

const char* errName(AssembleError e) {
    switch (e) {
    case AssembleError::OK: return "OK";
    case AssembleError::InvalidInstruction: return "InvalidInstruction";
    case AssembleError::InvalidRegister: return "InvalidRegister";
    case AssembleError::InvalidAddressingMode: return "InvalidAddressingMode";
    case AssembleError::InvalidAddress: return "InvalidAddress";
    case AssembleError::ValueOutOfRange: return "ValueOutOfRange";
    case AssembleError::InvalidBitNumber: return "InvalidBitNumber";
    case AssembleError::InvalidConditionCode: return "InvalidConditionCode";
    case AssembleError::InvalidMemoryArea: return "InvalidMemoryArea";
    case AssembleError::InvalidImmediate: return "InvalidImmediate";
    case AssembleError::InvalidOperandCount: return "InvalidOperandCount";
    case AssembleError::InvalidSyntax: return "InvalidSyntax";
    case AssembleError::AmbiguousInstruction: return "AmbiguousInstruction";
    default: return "InternalError";
    }
}

} // namespace

int main(int argc, char** argv) {
    std::string in, out, sym;
    TWord org = 0;
    bool list = false, shortBranches = false;
    for (int i = 1; i < argc; ++i) {
        std::string k = argv[i];
        if (k == "-in" && i + 1 < argc) in = argv[++i];
        else if (k == "-out" && i + 1 < argc) out = argv[++i];
        else if (k == "-org" && i + 1 < argc) org = strtoul(argv[++i], nullptr, 16);
        else if (k == "-list") list = true;
        else if (k == "-short") shortBranches = true;
        else if (k == "-sym" && i + 1 < argc) sym = argv[++i];
    }
    if (in.empty()) { std::cerr << "usage: dsp_asm -in src.asm -org <hex> [-out blob] [-list] [-short]\n"; return 2; }

    std::ifstream f(in);
    if (!f.is_open()) { std::cerr << "cannot open " << in << "\n"; return 1; }
    std::vector<std::pair<int, std::string>> lines;   // (source line no, text)
    std::string l;
    for (int n = 1; std::getline(f, l); ++n) {
        auto t = trim(l);
        if (!t.empty()) lines.emplace_back(n, t);
    }

    Assembler asmb;
    std::map<std::string, TWord> labels;

    // Pre-scan label names. The assembler's symbol table does not resolve these
    // in operands, so labels are substituted textually as $hex instead.
    for (auto& [n, text] : lines) {
        const auto colon = text.find(':');
        if (colon != std::string::npos && text.find(',') == std::string::npos)
            labels[text.substr(0, colon)] = 0;
    }

    // The assembler implements only the RELATIVE b-forms (bra/bsr/bcc); jmp and
    // jcc are not supported. So a branch operand is a DISPLACEMENT from the
    // instruction's own address, while everything else (do, immediates, memory
    // references) takes the label's absolute value. Getting this wrong is silent:
    // "beq $201f" at pc 0x200e branches to 0x402d, not 0x201f.
    auto isRelative = [](const std::string& t) {
        static const char* rel[] = {"bra","bsr","beq","bne","bcc","bcs","bhs","blo",
                                    "bgt","blt","bge","ble","bmi","bpl","bvc","bvs"};
        std::string m = t.substr(0, t.find_first_of(" \t"));
        for (auto& c : m) c = static_cast<char>(tolower(c));
        for (auto* r : rel) if (m == r) return true;
        return false;
    };

    auto substitute = [&](std::string t, bool real, TWord here) {
        const bool relative = isRelative(t);
        for (auto& [name, addr] : labels) {
            char buf[32];
            if (!real) {
                // pass 1: a high dummy so the LONG form is sized, matching pass 2
                std::snprintf(buf, sizeof buf, "$%x", 0x7ff000);
            } else if (relative) {
                // a backward displacement as its 24-bit two's complement: the
                // assembler reads no sign ("bra -$51" is InvalidInstruction)
                const int32_t disp = static_cast<int32_t>(addr) - static_cast<int32_t>(here);
                std::snprintf(buf, sizeof buf, "$%x", static_cast<TWord>(disp) & 0xffffff);
            } else {
                std::snprintf(buf, sizeof buf, "$%x", addr);
            }
            for (auto p2 = t.find(name); p2 != std::string::npos; p2 = t.find(name, p2 + 1))
                t.replace(p2, name.size(), buf);
        }
        return t;
    };

    // A line that is exactly "<branch> <label>": the label, else empty. Only
    // these may take the one-word form (-short).
    auto branchLabel = [&](const std::string& t) -> std::string {
        if (!isRelative(t)) return {};
        std::istringstream ss(t);
        std::string op, target, rest;
        ss >> op >> target;
        if (ss >> rest) return {};
        return labels.count(target) ? target : std::string();
    };

    // ---- pass 1: size instructions, fix label addresses -----------------------
    // `shortLines` holds the code lines (by index) sized as one word.
    std::vector<std::pair<int, std::string>> code;
    std::vector<TWord> sized;   // pass-1 address of each code line
    std::vector<bool> shortLine;
    auto sizeAll = [&]() {
        TWord at = org;
        code.clear();
        sized.clear();
        for (auto& [n, text] : lines) {
            auto t = text;
            const auto colon = t.find(':');
            if (colon != std::string::npos && t.find(',') == std::string::npos) {
                labels[t.substr(0, colon)] = at;
                t = trim(t.substr(colon + 1));
                if (t.empty()) continue;
            }
            const size_t i = code.size();
            code.emplace_back(n, t);
            sized.push_back(at);
            if (i < shortLine.size() && shortLine[i]) { at += 1; continue; }
            const auto r = asmb.assemble(substitute(t, false, at).c_str());
            at += r.success() ? r.wordCount : 1;
        }
    };
    sizeAll();
    if (shortBranches) {
        // Every branch long gave the distances. Shrinking a branch only
        // shortens the distances across it, so each branch chosen here still
        // fits once the others have shrunk too.
        shortLine.assign(code.size(), false);
        for (size_t i = 0; i < code.size(); ++i) {
            const auto target = branchLabel(code[i].second);
            if (target.empty()) continue;
            std::string op = code[i].second.substr(0, code[i].second.find_first_of(" \t"));
            for (auto& c : op) c = static_cast<char>(tolower(c));
            if (op == "bvc" || op == "bvs") continue;   // no such condition on the 56300
            const int32_t disp = static_cast<int32_t>(labels[target]) - static_cast<int32_t>(sized[i]);
            shortLine[i] = disp >= -256 && disp <= 255;
        }
        sizeAll();
    }

    // The chip's one-word branch: 0000 0101 CCCC 01aa aa0a aaaa (Bcc), with
    // CCCC = 0000 and 11 (BRA) or 10 (BSR) in place of 01; aaaa aaaaa are bits
    // 8-5 and 4-0 of the 9-bit displacement.
    auto shortWord = [](std::string op, int32_t disp) -> TWord {
        for (auto& c : op) c = static_cast<char>(tolower(c));
        static const std::map<std::string, TWord> cc = {
            {"cc", 0x0}, {"hs", 0x0}, {"ge", 0x1}, {"ne", 0x2}, {"pl", 0x3}, {"gt", 0x7},
            {"cs", 0x8}, {"lo", 0x8}, {"lt", 0x9}, {"eq", 0xa}, {"mi", 0xb}, {"le", 0xf}};
        const TWord d = static_cast<TWord>(disp) & 0x1ff;
        TWord base;
        if (op == "bra") base = 0x050c00;
        else if (op == "bsr") base = 0x050800;
        else base = 0x050400 | cc.at(op.substr(1)) << 12;
        return base | (d >> 5) << 6 | (d & 0x1f);
    };
    Opcodes opcodes;
    Disassembler disasm(opcodes);

    // ---- pass 2: assemble with real addresses ---------------------------------
    std::vector<TWord> outWords;
    TWord pc = org;
    int errors = 0;
    for (size_t i = 0; i < code.size(); ++i) {
        const auto& [n, text] = code[i];
        // The pass-1 dummy sizes every label operand as the LONG form. Since
        // 14 Sep 2026 the assembler picks the one-word displaced move when the
        // displacement fits -64..63, so a label used as a displacement would
        // size differently in the two passes and every label after it would
        // be off. Refuse rather than emit code whose labels are wrong.
        if (sized[i] != pc) {
            std::fprintf(stderr, "%s:%d: pass-1 sizing drift -- pass 1 placed this line at "
                         "P:0x%05x, pass 2 at P:0x%05x (a label resolved to a size "
                         "the dummy did not; spell the operand as a number)\n",
                         in.c_str(), n, sized[i], pc);
            return 1;
        }
        const auto resolved = substitute(text, true, pc);
        if (i < shortLine.size() && shortLine[i]) {
            const auto target = branchLabel(text);
            const int32_t disp = static_cast<int32_t>(labels[target]) - static_cast<int32_t>(pc);
            const std::string op = text.substr(0, text.find_first_of(" \t"));
            const TWord w = shortWord(op, disp);
            // the one-word form decodes as the instruction the assembler's own
            // two-word form of it does, at the same address
            const auto r = asmb.assemble(resolved.c_str());
            std::string a, b;
            if (r.success()) {
                disasm.disassemble(a, w, 0, 0, 0, pc);
                disasm.disassemble(b, r.word[0], r.word[1], 0, 0, pc);
            }
            if (!r.success() || a.empty() || a != b) {
                std::fprintf(stderr, "%s:%d: one-word form %06x of \"%s\" decodes as \"%s\", the "
                             "two-word form as \"%s\"\n", in.c_str(), n, w, resolved.c_str(),
                             a.c_str(), b.c_str());
                ++errors;
                pc += 1;
                continue;
            }
            if (list) std::printf("%06x: %-38s ; %06x\n", pc, resolved.c_str(), w);
            outWords.push_back(w);
            pc += 1;
            continue;
        }
        const auto r = asmb.assemble(resolved.c_str());
        if (!r.success()) {
            std::fprintf(stderr, "%s:%d: %s -- \"%s\"\n", in.c_str(), n, errName(r.error), resolved.c_str());
            ++errors;
            continue;
        }
        if (list) {
            std::printf("%06x: %-38s ; %06x", pc, resolved.c_str(), r.word[0]);
            if (r.wordCount > 1) std::printf(" %06x", r.word[1]);
            std::printf("\n");
        }
        for (uint32_t i = 0; i < r.wordCount; ++i) outWords.push_back(r.word[i]);
        pc += r.wordCount;
    }
    if (errors) { std::fprintf(stderr, "%d error(s)\n", errors); return 1; }

    std::printf("assembled %zu words, P:0x%05x..0x%05x\n", outWords.size(), org, pc - 1);
    if (!sym.empty()) {
        // emit the label map so callers never hardcode an entry point -- a stale
        // one silently dispatches into the middle of a routine
        std::ofstream sf(sym);
        for (auto& [name, addr] : labels) sf << name << " " << std::hex << addr << "\n";
        std::printf("wrote %s (%zu symbols)\n", sym.c_str(), labels.size());
    }
    if (!out.empty()) {
        std::ofstream o(out, std::ios::binary);
        for (auto w : outWords) {
            const uint8_t b[3] = {static_cast<uint8_t>(w & 0xff),
                                  static_cast<uint8_t>((w >> 8) & 0xff),
                                  static_cast<uint8_t>((w >> 16) & 0xff)};
            o.write(reinterpret_cast<const char*>(b), 3);   // 24-bit little-endian
        }
        std::printf("wrote %s\n", out.c_str());
    }
    return 0;
}
