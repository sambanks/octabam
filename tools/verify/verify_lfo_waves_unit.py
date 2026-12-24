#!/usr/bin/env python3
"""LFO WAVES's handlers alone, under Unicorn (no image, no port).

    python3 tools/verify/verify_lfo_waves_unit.py

modules/lfo-waves/unit.s is assembled and linked at 0x46000000, and each of
its twelve handlers is called as the LFO engines call one (a0 = a state
record, the phase at 0(a0), d0 = the restart flag). Checks:
  1. every handler's value at 4(a0) is the model's (`model` below) to the
     bit, over a sweep of phases, the two parked phases (0x400000 and
     0x800000) included;
  2. the random three follow the model through wraps, restarts and a record
     stock RND left behind, with the shared generator;
  3. each value is in range and on its side: -0x800000 .. 0x800000, `+`
     waveforms never below 0, `-` ones never above;
  4. SRND never jumps: over a cycle at the engine's fastest step its value
     moves less than any stock RND step does;
  5. every handler keeps d2-d7, a0 and a2-a6, the stack pointer and every
     record byte but +4, +12, +16 and +20 (the random ones only);
  6. each icon's bitmap is the picture drawn above it in unit.s.
The model is also the image gate's (`verify_lfo_waves.py`).
"""
import math
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
UNIT = ROOT / "modules/lfo-waves/unit.s"
FULL, HALF = 0x800000, 0x400000
TAG = 0x4C000000
C1, C3, C5 = 51472, 21024, 2320
SEED = 0x2545F491
M32 = 0xFFFFFFFF

# WAVE values 19..30, in the order of the tables
WAVES = ("SIN", "SRND", "+TRI", "-TRI", "+SIN", "-SIN", "+SAW", "-SAW", "+SQR", "-SQR", "+RND", "-RND")
SYMBOLS = ("lw_sin", "lw_srnd", "lw_utri", "lw_ntri", "lw_usin", "lw_nsin",
           "lw_usaw", "lw_nsaw", "lw_usqr", "lw_nsqr", "lw_urnd", "lw_nrnd")
RANDOM = {"SRND", "+RND", "-RND"}


def s32(v):
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


def sine(p):
    """unit.s lw_sine: sin(2 pi p / FULL) x FULL in integers."""
    p &= 0x7FFFFF
    q = p >> 21
    x = (p & 0x1FFFFF) >> 6
    if q & 1:
        x = 32768 - x
    x2 = (x * x) >> 15
    t = C3 - ((x2 * C5) >> 15)
    t = C1 - ((x2 * t) >> 15)
    y = ((x * t) >> 15) << 8
    return -y if q & 2 else y


class Model:
    """The handlers, with the generator's state and each record's random words."""

    def __init__(self, seed=SEED):
        self.seed = seed

    def draw(self):
        self.seed = (self.seed * 1664525 + 1013904223) & M32
        return (self.seed >> 8) - FULL

    def step(self, rec, phase, restart):
        seg = (phase >> 19) + TAG
        if rec[12] & 0xFF000000 != TAG:
            rec[20] = self.draw()
            restart = True
        if restart or rec[12] != seg:
            rec[12] = seg
            rec[16] = rec[20]
            rec[20] = self.draw()

    def value(self, wave, rec, phase, restart=False):
        """The handler's value; `rec` maps 12, 16, 20 to the record's words (signed)."""
        p = min(phase & M32, FULL)
        neg = wave.startswith("-")
        if wave == "SIN":
            return sine(phase)
        if wave in ("+SIN", "-SIN"):
            u = (FULL - sine(p + HALF // 2)) >> 1
        elif wave in ("+TRI", "-TRI"):
            u = 2 * (p if p <= HALF else FULL - p)
        elif wave in ("+SAW", "-SAW"):
            u = p
        elif wave in ("+SQR", "-SQR"):
            u = FULL if p < HALF else 0
        elif wave in ("+RND", "-RND"):
            self.step(rec, p, restart)
            u = (rec[20] + FULL) >> 1
        else:   # SRND
            self.step(rec, p, restart)
            f = (p & 0x7FFFF) >> 4
            s = ((((f * f) & M32) >> 15) * (3 * 32768 - 2 * f) & M32) >> 15
            d = s32(rec[20] - rec[16]) >> 9
            return s32(rec[16] + (s32(d * s) >> 6))
        return -u if neg else u


def icons_match():
    """[(name, ok)]: each `| NAME` picture in unit.s against the `.long` columns after it (bit 23 the top row)."""
    lines = UNIT.read_text().splitlines()
    out = []
    for i, line in enumerate(lines):
        if not line.startswith("lw_bm_"):
            continue
        art = [row[4:] for row in lines[i - 9:i]]
        name = lines[i - 10][2:]
        cols = []
        for row in lines[i + 1:i + 4]:
            cols += [int(v, 16) for v in row.split(".long")[1].split(",")]
        want = [sum(1 << (23 + r) for r in range(9) if art[r][c] == "#") for c in range(17)]
        out.append((name, cols == want and all(len(r) == 17 for r in art)))
    return out


def main():
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn import m68k_const as reg

    if not shutil.which("m68k-elf-as"):
        print("  [SKIP] verify_lfo_waves_unit: no m68k-elf toolchain (scripts/m68k-toolchain.sh)")
        return 0
    code, ram, stack, record = 0x46000000, 0x80000000, 0x80008000, 0x800010E8
    with tempfile.TemporaryDirectory() as tmp:
        obj, elf, binary = (pathlib.Path(tmp) / f for f in ("u.o", "u.elf", "u.bin"))
        subprocess.run(["m68k-elf-as", "-mcpu=5475", UNIT, "-o", obj], check=True)
        subprocess.run(["m68k-elf-ld", f"-Ttext={code:#x}", "-e", hex(code), "-o", elf, obj], check=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", elf, binary], check=True)
        image = binary.read_bytes()
        nm = subprocess.check_output(["m68k-elf-nm", "-g", "--defined-only", elf], text=True)
    sym = {name: int(addr, 16) for addr, _, name in map(str.split, nm.splitlines())}
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, reg.UC_CPU_M68K_CFV4E)
    cpu.mem_map(code, 0x10000)
    cpu.mem_map(ram, 0x10000)
    cpu.mem_write(code, image)
    D, A = reg.UC_M68K_REG_D0, reg.UC_M68K_REG_A0
    ret = code + 0xFFF0
    cpu.mem_write(ret, b"\x4e\x71")   # nop: the handler's return address

    fails = [0]

    def check(name, ok, detail=""):
        fails[0] += not ok
        if not ok or detail:
            print(f"  [{'PASS' if ok else 'FAIL'}] lfo-waves unit: {name}" + (f": {detail}" if detail else ""))

    rng = random.Random(7)
    keep = [rng.getrandbits(32) for _ in range(16)]

    def call(symbol, phase, restart):
        cpu.mem_write(record, (phase & M32).to_bytes(4, "big"))
        for r in range(8):
            cpu.reg_write(D + r, keep[r])
            cpu.reg_write(A + r, keep[8 + r])
        cpu.reg_write(D, 1 if restart else 0)
        cpu.reg_write(A, record)
        cpu.reg_write(A + 7, stack)
        cpu.mem_write(stack, ret.to_bytes(4, "big"))
        before = bytes(cpu.mem_read(record, 28))
        cpu.emu_start(sym[symbol], ret, count=4000)
        after = bytes(cpu.mem_read(record, 28))
        regs_ok = (all(cpu.reg_read(D + r) == keep[r] for r in range(2, 8))
                   and all(cpu.reg_read(A + r) == keep[8 + r] for r in range(2, 7))
                   and cpu.reg_read(A) == record and cpu.reg_read(A + 7) == stack + 4
                   and cpu.reg_read(reg.UC_M68K_REG_PC) == ret)
        free = (4, 12, 16, 20) if symbol in ("lw_srnd", "lw_urnd", "lw_nrnd") else (4,)
        rec_ok = all(before[i:i + 4] == after[i:i + 4] for i in range(0, 28, 4) if i not in free)
        return s32(int.from_bytes(after[4:8], "big")), regs_ok, rec_ok, after

    def words(raw):
        return {k: s32(int.from_bytes(raw[k:k + 4], "big")) for k in (12, 16, 20)}

    model = Model()
    cpu.mem_write(sym["lw_seed"], SEED.to_bytes(4, "big"))
    sweep = sorted({0, 1, HALF - 1, HALF, HALF + 1, FULL // 4, 3 * FULL // 4, FULL - 1, FULL}
                   | {rng.randrange(FULL) for _ in range(1500)})
    for wave, symbol in zip(WAVES, SYMBOLS):
        bad = range_bad = regs_bad = 0
        lo, hi = FULL, -FULL
        cpu.mem_write(record, bytes(28))
        cpu.mem_write(record + 24, keep[0].to_bytes(4, "big"))
        rec = {12: 0, 16: 0, 20: 0}
        phases = sweep if wave not in RANDOM else [(i * 0x9F3) % (FULL + 1) for i in range(1, 6000)]
        for i, phase in enumerate(phases):
            restart = wave in RANDOM and i % 997 == 500
            got, regs_ok, rec_ok, raw = call(symbol, phase, restart)
            want = model.value(wave, rec, phase, restart)
            bad += got != want
            regs_bad += not (regs_ok and rec_ok)
            lo, hi = min(lo, got), max(hi, got)
            range_bad += not -FULL <= got <= FULL
            if wave in RANDOM:
                w = words(raw)
                bad += any(w[k] != s32(rec[k]) for k in w)
        side = (lo >= 0) if wave.startswith("+") else (hi <= 0) if wave.startswith("-") else (lo < 0 < hi)
        check(f"{wave}: the model's value at {len(phases)} phases", bad == 0, f"{bad} differ" if bad else "")
        check(f"{wave}: in range and on its side", range_bad == 0 and side, f"{lo:#x} .. {hi:#x}")
        check(f"{wave}: keeps the registers, the stack and the record", regs_bad == 0,
              f"{regs_bad} calls" if regs_bad else "")
        print(f"  [{'PASS' if not (bad or range_bad or regs_bad) and side else 'FAIL'}] lfo-waves unit: {wave}"
              f" ({len(phases)} calls, {lo:#x} .. {hi:#x})")

    # A record stock RND left behind (its segment word untagged, its generator words raw): fresh values.
    cpu.mem_write(record + 12, (5).to_bytes(4, "big") + (0x7FFFFFFF).to_bytes(4, "big") * 2)
    rec = {12: 5, 16: 0x7FFFFFFF, 20: 0x7FFFFFFF}
    got, *_ = call("lw_srnd", 5 << 19, False)
    check("SRND after stock RND: starts from fresh values", got == model.value("SRND", rec, 5 << 19)
          and -FULL <= got <= FULL, f"{got:#x}")

    # SRND glides: a cycle in steps of 1/4096 never moves by a sixteenth of full scale.
    cpu.mem_write(record, bytes(28))
    rec, prev, worst, bad = {12: 0, 16: 0, 20: 0}, None, 0, 0
    for i in range(4097):
        got, *_ = call("lw_srnd", (i * FULL) // 4096, False)
        bad += got != model.value("SRND", rec, (i * FULL) // 4096)
        if prev is not None:   # a sixteenth starts where the one before ended
            worst = max(worst, abs(got - prev))
        prev = got
    check("SRND: a cycle in steps of 1/4096, the model's", bad == 0, f"{bad} differ" if bad else "")
    check("SRND: the largest move between steps of 1/4096 cycle", worst < FULL // 16, f"{worst:#x}")

    # The generator was stepped exactly as the model's.
    seed = int.from_bytes(cpu.mem_read(sym["lw_seed"], 4), "big")
    check("the shared generator", seed == model.seed, f"{seed:#x} vs {model.seed:#x}")
    pictures = icons_match()
    check(f"the {len(pictures)} icons are their pictures", len(pictures) == 12 and all(ok for _, ok in pictures),
          " ".join(n for n, ok in pictures if not ok))
    print(f"verify_lfo_waves_unit: {fails[0]} failed checks")
    return 1 if fails[0] else 0


if __name__ == "__main__":
    sys.exit(main())
