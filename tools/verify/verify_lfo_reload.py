#!/usr/bin/env python3
"""LFO RELOAD: the module's reload writes exactly what stock's loop writes.

    python3 tools/verify/verify_lfo_reload.py <remix>

Runs stock's LFO reload (0x40009ec8 .. 0x4000a138 in the pattern-change Part apply 0x40009e00) and the module's
lr_reload, each from the same randomised memory, in Unicorn's ColdFire V4e, and compares every byte of the OS
image's address range, the Part banks, 0x46c00000..0x46cc0000 and SRAM afterwards. 80 cases: every bank and Part
(0..15 x 0..3), then random ones, with the TRIG bytes mostly 0 and a designed wave (wave > 10) on about half the
LFOs, so both of the module's paths run. Also checks that d5 and d6 (the Part and bank, read at 0x4000a138) come
back unchanged, and prints both routines' mean instruction counts.

The module's source is assembled with m68k-elf-as and linked at 0x46000000, outside every range compared; stock's
loop reads its two locals from the stack, set as at 0x40009ebe (d1 = Part * 0x18b2, d2 = bank * 0x9b340).
SKIPs when the remix does not carry LFO RELOAD, or without the stock image (make os recon) or the m68k-elf tools.
"""
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

STOCK = ROOT / "out/raw/section_3_MAIN_OS.bin"
SRC = ROOT / "modules/lfo-reload/lforeload.s"
CODE = 0x46000000
STACK = 0x46d00000
ENTRY, BACK = 0x40009ec8, 0x4000a138
MAPS = ((0x40000000, 0x00c00000), (CODE, 0x00e00000), (0x80000000, 0x10000))
COMPARED = ((0x40000000, 0x00c00000), (0x46c00000, 0xc0000), (0x80000000, 0x10000))


def assemble():
    tool = lambda n: shutil.which(f"m68k-elf-{n}")              # noqa: E731
    if not all(tool(n) for n in ("as", "ld", "objcopy")):
        return None
    with tempfile.TemporaryDirectory() as d:
        o, e, b = (pathlib.Path(d) / x for x in ("lr.o", "lr.elf", "lr.bin"))
        subprocess.run([tool("as"), "-mcpu=5475", str(SRC), "-o", str(o)], check=True)
        subprocess.run([tool("ld"), f"-Ttext={CODE:#x}", "-e", f"{CODE:#x}", "-o", str(e), str(o)], check=True)
        subprocess.run([tool("objcopy"), "-O", "binary", str(e), str(b)], check=True)
        return b.read_bytes()


def run(os_bytes, code, entry, bank, part, seed):
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
    from unicorn.m68k_const import UC_CPU_M68K_CFV4E, UC_M68K_REG_A7, UC_M68K_REG_D1, UC_M68K_REG_D2, \
        UC_M68K_REG_D5, UC_M68K_REG_D6, UC_M68K_REG_PC
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_CPU_M68K_CFV4E)
    r = random.Random(seed)
    for a, s in MAPS:
        uc.mem_map(a, s)
        if a != CODE:
            uc.mem_write(a, r.randbytes(s))
    uc.mem_write(0x46c70000, r.randbytes(0x20000))
    base = bank * 0x9b340 + part * 0x18b2
    for t in range(8):
        for lfo in range(3):
            for trig in (0x4017126d + 30 * t, 0x40171463 + 36 * t):       # audio, MIDI TRIG bytes
                uc.mem_write(base + trig + lfo, bytes([0 if r.random() < 0.7 else r.randrange(256)]))
                if r.random() < 0.5:
                    uc.mem_write(base + trig + lfo - 24, bytes([r.randrange(24)]))   # the wave
    uc.mem_write(0x40000400, os_bytes)
    uc.mem_write(CODE, code)
    uc.reg_write(UC_M68K_REG_A7, STACK)
    uc.reg_write(UC_M68K_REG_D5, part)
    uc.reg_write(UC_M68K_REG_D6, bank)
    uc.reg_write(UC_M68K_REG_D1, 0x18b2 * part)
    uc.reg_write(UC_M68K_REG_D2, 0x9b340 * bank)
    n = [0]
    uc.hook_add(UC_HOOK_CODE, lambda *_: n.__setitem__(0, n[0] + 1))
    uc.emu_start(entry, BACK, count=200000)
    ok = (uc.reg_read(UC_M68K_REG_PC) == BACK and uc.reg_read(UC_M68K_REG_D5) == part
          and uc.reg_read(UC_M68K_REG_D6) == bank)
    return ok, n[0], b"".join(bytes(uc.mem_read(a, s)) for a, s in COMPARED)


def main():
    remix = sys.argv[1] if len(sys.argv) > 1 else "octabam"
    if "LFO RELOAD" not in registry.remix(remix).modules:
        print(f"  [SKIP] verify_lfo_reload: {remix} does not carry LFO RELOAD")
        return 0
    if not STOCK.is_file():
        print("  [SKIP] verify_lfo_reload: no stock image (make os recon)")
        return 0
    code = assemble()
    if code is None:
        print("  [SKIP] verify_lfo_reload: no m68k-elf tools on PATH")
        return 0
    os_bytes = STOCK.read_bytes()
    rng = random.Random(1)
    totals = [0, 0]
    for i in range(80):
        bank, part = (i % 16, i // 16 % 4) if i < 64 else (rng.randrange(16), rng.randrange(4))
        ok_a, n_a, mem_a = run(os_bytes, code, ENTRY, bank, part, i)
        ok_b, n_b, mem_b = run(os_bytes, code, CODE, bank, part, i)
        if not (ok_a and ok_b) or mem_a != mem_b:
            diff = next((k for k in range(len(mem_a)) if mem_a[k] != mem_b[k]), None)
            print(f"  [FAIL] verify_lfo_reload: case {i} (bank {bank}, Part {part}): stock ok {ok_a}, module ok {ok_b}, "
                  f"first differing byte at compare offset {diff}")
            return 1
        totals[0] += n_a
        totals[1] += n_b
    print(f"  [PASS] verify_lfo_reload: 80 cases, every compared byte identical; mean instructions stock "
          f"{totals[0] / 80:.0f}, module {totals[1] / 80:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
