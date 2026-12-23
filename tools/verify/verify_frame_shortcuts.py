"""Compare LOCK SKIP and LFO REST with the stock ColdFire loops."""
import pathlib
import subprocess
import tempfile

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn import m68k_const as reg

ROOT = pathlib.Path(__file__).resolve().parents[2]
CODE, RAM, STACK = 0x46000000, 0x80000000, 0x80008000
A, D = reg.UC_M68K_REG_A0, reg.UC_M68K_REG_D0


def machine(source):
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, reg.UC_CPU_M68K_CFV4E)
    cpu.mem_map(0x40000000, 0x200000)
    cpu.mem_write(0x40000400, (ROOT / "out/raw/section_3_MAIN_OS.bin").read_bytes())
    cpu.mem_map(RAM, 0x10000)
    cpu.mem_map(CODE, 0x1000)
    with tempfile.TemporaryDirectory() as tmp:
        obj, elf, binary = (pathlib.Path(tmp) / f for f in ("code.o", "code.elf", "code.bin"))
        subprocess.run(["m68k-elf-as", "-mcpu=5475", ROOT / "modules" / source, "-o", obj], check=True)
        subprocess.run(["m68k-elf-ld", "-Ttext=0x46000000", "-e", hex(CODE), "-o", elf, obj], check=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", elf, binary], check=True)
        cpu.mem_write(CODE, binary.read_bytes())
        symbols = subprocess.check_output(["m68k-elf-nm", "-g", "--defined-only", elf], text=True)
    return cpu, {name: int(addr, 16) for addr, kind, name in map(str.split, symbols.splitlines())}


def run(cpu, start, end):
    cpu.emu_start(start, end, count=2000)
    assert cpu.reg_read(reg.UC_M68K_REG_PC) == end, hex(start)


def locks():
    cpu, sym = machine("lock-skip/skip.s")
    cpu.mem_write(0x40171252, bytes(range(1, 27)))

    def execute(track, slot, retain, patched):
        for r in range(A, D + 8):
            cpu.reg_write(r, 0)
        cpu.mem_write(RAM, bytes(0x10000))
        cpu.reg_write(A + 7, STACK)
        cpu.reg_write(A + 4, retain)
        mask = RAM + 0x1538 + 4 * track
        cpu.mem_write(STACK + 184, mask.to_bytes(4, "big"))
        cpu.mem_write(STACK + 114, track.to_bytes(4, "big"))
        record = RAM + 0x1558 + 32 * track
        cpu.mem_write(record, b"\xff" * 32)
        if slot >= 0:
            cpu.mem_write(record + slot, b"\0")
        run(cpu, sym["lskip_apply"] if patched else 0x4000c5a4, 0x4000c614)
        assert int.from_bytes(cpu.mem_read(mask, 4), "big") == (0 if slot < 0 else 1 << slot)
        applied = cpu.mem_read(RAM, 0x1700), [cpu.reg_read(r) for r in range(A, D + 8)]
        # Stock's second restore loop starts at parameter 6.
        cpu.reg_write(A, 0)
        cpu.reg_write(A + 1, RAM + 0x810 + 72 * track + 6)
        cpu.reg_write(A + 2, RAM + 0x2000)
        cpu.mem_write(RAM + 0x2000, bytes(range(20, 46)))
        cpu.reg_write(D + 2, RAM + 0xa50 + 64 * track + 12)
        cpu.reg_write(D + 5, 6)
        run(cpu, sym["lskip_rest"] if patched else 0x4000c52e, 0x4000c562)
        return applied, cpu.mem_read(RAM, 0x1700), [cpu.reg_read(r) for r in range(A, D + 8)]

    for track in range(8):
        for slot in range(-1, 32):
            for retain in (0, 4):
                args = track, slot, retain
                assert execute(*args, False) == execute(*args, True), args
    print("LOCK SKIP passed 528 stock comparisons")


def lfos():
    cpu, sym = machine("lfo-rest/rest.s")
    page, state, trig = RAM + 0x3000, RAM + 0x10e8, RAM + 0x6184
    cpu.reg_write(A + 7, STACK)
    cpu.mem_write(trig + 12, b"\x08")
    cpu.mem_write(trig + 128 + 12, b"\x08")

    def sequence(patched, index):
        cpu.mem_write(state, bytes(28))
        for frame, depth in enumerate((50, 0, 0, 0, 50)):
            # Stock has already advanced phase at the detour. Use a SAW
            # and compare the live modulation value before the EMAC.
            phase = (frame + 1) << 27
            cpu.mem_write(state, phase.to_bytes(4, "big"))
            cpu.mem_write(state + 24, (frame * 101).to_bytes(4, "big"))
            cpu.mem_write(page + 18 + 2 * index, bytes((depth, 0)))
            for r, v in enumerate((0, 0x400d6210, page, state, 0, page, trig)):
                cpu.reg_write(A + r, v)
            for r, v in enumerate((0, phase, index, 0, 0, 0, 0, 2)):
                cpu.reg_write(D + r, v)
            resting = patched and not depth
            run(cpu, sym["lfo_rest"] if patched else 0x4000d014, 0x4000d07c if resting else 0x4000d05e)
            assert int.from_bytes(cpu.mem_read(state, 4), "big") == phase
            assert int.from_bytes(cpu.mem_read(state + 24, 4), "big") == frame * 101
            if depth:
                yield cpu.reg_read(D + 1)
    for index in range(3):
        expected = list(sequence(False, index))
        assert expected[0] != expected[1] and list(sequence(True, index)) == expected
    # Each exception must reach the original dispatch even at zero depth.
    cpu, sym = machine("lfo-rest/rest.s")
    cpu.reg_write(A + 2, page)
    cpu.reg_write(D + 2, 2)
    for wave, dest, live, triggered in ((10, 0, 8, 8), (2, 30, 8, 8), (2, 0, 4, 8), (2, 0, 8, 4)):
        cpu.reg_write(A + 1, 0x400d6210)
        cpu.reg_write(D + 7, wave)
        cpu.mem_write(page + 32, bytes([dest]))
        cpu.mem_write(trig + 12, bytes([live]))
        cpu.mem_write(trig + 140, bytes([triggered]))
        run(cpu, sym["lfo_rest"], 0x4000d01a)
    print("LFO REST passed depth recovery on three LFOs and four stock fallbacks")


if __name__ == "__main__":
    locks()
    lfos()
