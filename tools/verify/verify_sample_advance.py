"""Compare forward and reverse position updates with stock at the loop exit."""
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A2, UC_M68K_REG_A6,
                                UC_M68K_REG_D0, UC_M68K_REG_PC, UC_M68K_REG_SR)

ROOT = Path(__file__).resolve().parents[2]
PATCH, VOICE, FRAME = 0x42000000, 0x80001000, 0x80002000


def assemble(tmp):
    src = ROOT / 'modules/sample-advance/advance.s'
    obj, binary = tmp / 'advance.o', tmp / 'advance.bin'
    subprocess.run(['m68k-elf-as', '-mcpu=5475', '-o', obj, src], check=True)
    subprocess.run(['m68k-elf-objcopy', '-O', 'binary', obj, binary], check=True)
    nm = subprocess.check_output(['m68k-elf-nm', obj], text=True)
    return binary.read_bytes(), {f[2]: PATCH + int(f[0], 16) for line in nm.splitlines()
                                 if len(f := line.split()) == 3}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        code, symbols = assemble(Path(tmp))
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    cpu.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    cpu.mem_map(0x40000000, 0x100000)
    cpu.mem_map(PATCH, 4096)
    cpu.mem_map(VOICE, 8192)
    cpu.mem_write(0x40000400, (ROOT / 'out/raw/section_3_MAIN_OS.bin').read_bytes()[:0xffc00])
    cpu.mem_write(PATCH, code)
    rng = random.Random(752)
    cases = 0
    for name, entry, end in [('advance_fwd', 0x4000888a, 0x400088b0),
                             ('advance_rev', 0x40008e60, 0x40008e86)]:
        for period in [1, 127, 0x80000000, 0xffffffff, 1 << 32, 1 << 40]:
            for step in (period, period - 1, period + 1):
                for rem in (0, period - 1, period, -1):
                    for count in (-1, 0, 1, 7, 16, 32, 64):
                        pos = rng.choice([0, 0xffffffff, rng.getrandbits(32)])
                        state = bytearray(rng.randbytes(168))
                        struct.pack_into('>I', state, 68, pos)
                        struct.pack_into('>qQQ', state, 120, rem, step, period)
                        cpu.mem_write(FRAME + 20, struct.pack('>i', count))

                        def run(pc):
                            cpu.reg_write(UC_M68K_REG_SR, 0x2700)
                            cpu.reg_write(UC_M68K_REG_A2, VOICE)
                            cpu.reg_write(UC_M68K_REG_A6, FRAME)
                            cpu.mem_write(VOICE, bytes(state))
                            for i, val in enumerate((rem >> 32, rem, step >> 32, period >> 32, 99)):
                                cpu.reg_write(UC_M68K_REG_D0 + i, val & 0xffffffff)
                            cpu.emu_start(pc, end, count=3000)
                            assert cpu.reg_read(UC_M68K_REG_PC) == end
                            return cpu.mem_read(VOICE, 168), [cpu.reg_read(UC_M68K_REG_D0 + i) for i in range(5)]

                        assert run(entry) == run(symbols[name]), (name, period, step, rem, count)
                        cases += 1
    print(f'PASS sample advance: {cases} stock comparisons')


if __name__ == '__main__':
    main()
