"""Compare LOCK SKIP and LFO REST with the stock ColdFire loops."""
import pathlib
import random
import subprocess
import tempfile

from unicorn import Uc, UC_ARCH_M68K, UC_HOOK_CODE, UC_MODE_BIG_ENDIAN
from unicorn import m68k_const as reg

ROOT = pathlib.Path(__file__).resolve().parents[2]
CODE, RAM, STACK = 0x46000000, 0x80000000, 0x80008000
A, D = reg.UC_M68K_REG_A0, reg.UC_M68K_REG_D0


def machine(source):
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, reg.UC_CPU_M68K_CFV4E)
    cpu.mem_map(0x40000000, 0x400000)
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
    """The restore (0x4000c436..0x4000c59e) and the apply (0x4000c5a4..0x4000c614) against stock's: every byte of SRAM
    and of the stack, and a4, which the code after them reads. Its other registers are loaded again."""
    cpu, sym = machine("lock-skip/skip.s")
    rng = random.Random(1)
    parts = 0x40170f70
    cpu.mem_write(parts, rng.randbytes(635712 + 4 * 6322))
    steps = [0]
    cpu.hook_add(UC_HOOK_CODE, lambda *_: steps.__setitem__(0, steps[0] + 1), begin=0x40000000, end=0x7fffffff)

    def execute(case, patched):
        mask, record, track, bank, part, flags, live = case
        cpu.mem_write(RAM, live)
        for r in range(8):
            cpu.reg_write(A + r, 0x80007000)
            cpu.reg_write(D + r, 0x5a5a5a5a)
        cpu.reg_write(A + 7, STACK)
        cpu.reg_write(A + 4, flags)
        cpu.reg_write(D + 6, bank)
        cpu.reg_write(D + 7, part)
        where = RAM + 0x1538 + 4 * track
        for at, value in ((STACK + 114, track), (STACK + 184, where), (STACK + 208, RAM + 0x82f + 72 * track),
                          (where, mask)):
            cpu.mem_write(at, value.to_bytes(4, "big"))
        cpu.mem_write(RAM + 0x1558 + 32 * track, record)
        out = []
        for start, end in (("lskip_rest", 0x4000c59e), ("lskip_apply", 0x4000c614)):
            steps[0] = 0
            stock = {"lskip_rest": 0x4000c436, "lskip_apply": 0x4000c5a4}[start]
            run(cpu, sym[start] if patched else stock, end)
            out.append((cpu.mem_read(RAM, 0x10000), cpu.reg_read(A + 4), cpu.reg_read(A + 7)))
            count[patched][start] = steps[0]
            if start == "lskip_rest":
                cpu.mem_write(where, before.to_bytes(4, "big"))   # the apply adds to a mask it finds
        return out

    count = {False: {}, True: {}}
    for n in range(1024):
        share = (0, 1, 3, 8, 32)[n % 5]
        locked = set(rng.sample(range(32), share))
        mask = sum(1 << i for i in locked)
        record = bytes(rng.randrange(128) if i in locked else 255 for i in range(32))
        bank, part, track = rng.randrange(2), rng.randrange(4), n % 8
        cpu.mem_write(parts + bank * 635712 + part * 6322 + 0x12 + track, bytes([rng.randrange(5)]))
        before = rng.choice((0, rng.getrandbits(32)))
        case = mask, record, track, bank, part, rng.choice((0, 4, 0x23, 0x27)), rng.randbytes(0x10000)
        assert execute(case, False) == execute(case, True), case[:6]
        for loop in count[True]:
            saved = count[False][loop] - count[True][loop]
            assert saved > (0 if share == 32 else 100), (loop, share, count)
        if n < 5:
            print(f"  {share} locks: stock {sum(count[False].values())} instructions, LOCK SKIP {sum(count[True].values())}")
    print("LOCK SKIP passed 1024 stock comparisons")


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
