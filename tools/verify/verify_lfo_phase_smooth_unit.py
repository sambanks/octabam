#!/usr/bin/env python3
"""LFO PHASE SMOOTH's engine hooks alone, under Unicorn (no image, no port).

    python3 tools/verify/verify_lfo_phase_smooth_unit.py

modules/lfo-phase-smooth/engine.s is linked at 0x46000000 with a probe
handler, and each hook is entered as its engine reaches it:
  1. the waveform calls (audio 0x4000d01e, MIDI 0x40003f5a): the handler
     sees the LFO's phase plus PHS x 0x10000 modulo one cycle, the restart
     flag and its stack arguments as stock passes them; the record's phase
     is the engine's again after the call; with PHS 0 the call is stock's;
  2. the value reads (audio 0x4000d054, MIDI 0x40003fa6): with k 0 the value
     is stock's and the glide follows it; with k set the value is the
     model's (`glide` below) pass after pass, reaches the target and never
     overshoots it; the MIDI hook finds its LFO from the record's address;
  3. every hook resumes where stock continues and keeps every register
     stock's code there still needs, and the stack.
"""
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
UNIT = ROOT / "modules/lfo-phase-smooth/engine.s"
M32 = 0xFFFFFFFF
MIDI_RECS = 0x46C77100
PROBE = """
        .text
        .global probe
| a handler: notes its phase, d0, and its two stack arguments, and writes a value
probe:  move.l  (%a0),0x80000f00
        move.l  %d0,0x80000f04
        move.l  4(%sp),%d0
        move.l  %d0,0x80000f08
        move.l  8(%sp),%d0
        move.l  %d0,0x80000f0c
        move.l  #0x123456,%d0
        move.l  %d0,4(%a0)
        moveq   #-1,%d0
        moveq   #-1,%d1
        rts
"""


def s32(v):
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


def glide(y, v, k):
    """engine.s GLIDE: the glided value (and the new y)."""
    if not k:
        return v
    d = s32(v - y)
    if not d:
        return y
    step = ((abs(d) >> 9) * k & M32) >> 6
    return v if step == 0 else s32(y + (step if d > 0 else -step))


def main():
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn import m68k_const as reg

    if not shutil.which("m68k-elf-as"):
        print("  [SKIP] verify_lfo_phase_smooth_unit: no m68k-elf toolchain")
        return 0
    code = 0x46000000
    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)
        (t / "probe.s").write_text(PROBE)
        subprocess.run(["m68k-elf-as", "-mcpu=5475", UNIT, "-o", t / "e.o"], check=True)
        subprocess.run(["m68k-elf-as", "-mcpu=5475", t / "probe.s", "-o", t / "p.o"], check=True)
        subprocess.run(["m68k-elf-ld", f"-Ttext={code:#x}", "-e", hex(code), "-o", t / "u.elf", t / "e.o", t / "p.o"],
                       check=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", t / "u.elf", t / "u.bin"], check=True)
        image = (t / "u.bin").read_bytes()
        nm = subprocess.check_output(["m68k-elf-nm", "--defined-only", t / "u.elf"], text=True)
    sym = {name: int(addr, 16) for addr, _, name in map(str.split, nm.splitlines())}
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, reg.UC_CPU_M68K_CFV4E)
    cpu.mem_map(code, 0x10000)
    cpu.mem_map(0x80000000, 0x10000)
    cpu.mem_map(0x40000000, 0x10000)          # the resume addresses
    cpu.mem_map(MIDI_RECS & ~0xFFF, 0x2000)
    cpu.mem_write(code, image)
    D, A = reg.UC_M68K_REG_D0, reg.UC_M68K_REG_A0
    stack = 0x80008000
    fails = [0]
    rng = random.Random(3)

    def check(name, ok, detail=""):
        fails[0] += not ok
        print(f"  [{'PASS' if ok else 'FAIL'}] lfo-phase-smooth unit: {name}" + (f": {detail}" if detail else ""))

    def rd(at):
        return int.from_bytes(cpu.mem_read(at, 4), "big")

    def wr(at, v):
        cpu.mem_write(at, (v & M32).to_bytes(4, "big"))

    def set_tables(index, phs=0, k=0, y=0):
        cpu.mem_write(sym["lps_phs"] + index, bytes([phs]))
        cpu.mem_write(sym["lps_k"] + 2 * index, k.to_bytes(2, "big"))
        wr(sym["lps_y"] + 4 * index, y)

    def enter(start, end, regs, frame):
        """Run a hook with `regs` (d0..d7, a0..a6) and the stack words `frame` at sp; the registers and stack after."""
        for r, v in enumerate(regs):
            cpu.reg_write((D if r < 8 else A) + r % 8, v)
        cpu.reg_write(A + 7, stack)
        for i, v in enumerate(frame):
            wr(stack + 4 * i, v)
        cpu.emu_start(start, end, count=2000)
        ok = cpu.reg_read(reg.UC_M68K_REG_PC) == end
        out = [cpu.reg_read((D if r < 8 else A) + r % 8) for r in range(15)]
        return ok, out, cpu.reg_read(A + 7)

    # 1. the waveform calls
    rec = 0x80001200
    for engine, start, resume in (("audio", "lps_call_audio", 0x4000D024), ("MIDI", "lps_call_midi", 0x40003F60)):
        bad = 0
        for n in range(300):
            index = rng.randrange(24)
            phs = 0 if n % 5 == 0 else rng.randrange(1, 128)
            phase = rng.choice((0, 0x400000, 0x800000, rng.randrange(0x800000)))
            set_tables(index + (24 if engine == "MIDI" else 0), phs=phs)
            wr(rec, phase)
            regs = [rng.getrandbits(32) for _ in range(15)]
            regs[0] = rng.choice((0, 1))            # the restart flag (audio: d0 & d3)
            if engine == "audio":
                regs[3] = 0xFFFFFFFF
                regs[8 + 3] = rec                   # a3
                regs[8 + 1] = sym["probe"]          # a1
                frame = [0x5555, index]             # 0(sp) the step, 4(sp) the counter
            else:
                regs[8 + 1] = sym["probe"]
                frame = [0x5555, index] + [0] * 15 + [rec]   # 68(sp) the record
            ok, out, sp = enter(sym[start], resume, regs, frame)
            seen = [rd(0x80000F00 + 4 * i) for i in range(4)]
            want_phase = phase if phs == 0 else (phase + (phs << 16)) & 0x7FFFFF
            keep = (2, 4, 5, 6, 7, 8 + 2, 8 + 3, 8 + 4, 8 + 5, 8 + 6) if engine == "audio" else \
                   (2, 3, 4, 5, 6, 7, 8 + 2, 8 + 3, 8 + 4, 8 + 5, 8 + 6)
            good = (ok and sp == stack and seen[0] == want_phase and seen[1] == regs[0]
                    and seen[2] == 0x5555 and seen[3] == index and rd(rec) == phase
                    and rd(rec + 4) == 0x123456 and all(out[r] == regs[r] for r in keep))
            bad += not good
            if not good and bad < 3:
                print(f"    {engine} index {index} phs {phs} phase {phase:#x}: saw {[hex(v) for v in seen]}, "
                      f"record {rd(rec):#x}, pc ok {ok}, sp {sp:#x}")
        check(f"{engine} waveform call: the handler reads PHS on, the engine keeps its phase (300 calls)", bad == 0)

    # 2. the value reads
    for engine, start, resume in (("audio", "lps_value_audio", 0x4000D05A), ("MIDI", "lps_value_midi", 0x40003FAC)):
        bad = over = 0
        for trial in range(40):
            index = rng.randrange(24)
            k = 0 if trial % 4 == 0 else rng.choice((1, 37, 500, 4096, 32768))
            y = s32(rng.randrange(-0x800000, 0x800000))
            slot = index + (24 if engine == "MIDI" else 0)
            set_tables(slot, k=k, y=y)
            target = s32(rng.randrange(-0x800000, 0x800000))
            for _ in range(60):
                regs = [rng.getrandbits(32) for _ in range(15)]
                if engine == "audio":
                    r_rec = 0x80001300
                    wr(r_rec + 8, target)
                    regs[8 + 3] = r_rec
                    frame = [0, index]
                    ok, out, sp = enter(sym[start], resume, regs, frame)
                    got = s32(out[1])
                    keep = (0, 2, 4, 5, 6, 7, 8 + 1, 8 + 2, 8 + 3, 8 + 4, 8 + 5, 8 + 6)
                    want_regs = list(regs)
                    want_regs[0] = (regs[0] + regs[4]) & M32
                    stock_ok = all(out[r] == want_regs[r] for r in keep)
                else:
                    regs[0] = target & M32
                    regs[8 + 2] = MIDI_RECS + 28 * index    # a2
                    ok, out, sp = enter(sym[start], resume, regs, [0])
                    got = None
                    want_v = glide(y, target, k)
                    want_d0 = s32(want_v) >> 8
                    want_d1 = s32(s32(regs[1]) * want_d0)
                    keep = (2, 3, 4, 5, 6, 7, 8 + 0, 8 + 1, 8 + 2, 8 + 3, 8 + 4, 8 + 5, 8 + 6)
                    stock_ok = (all(out[r] == regs[r] for r in keep) and s32(out[0]) == want_d0
                                and s32(out[1]) == want_d1)
                    got = want_v if stock_ok else None
                want = glide(y, target, k)
                y_now = s32(rd(sym["lps_y"] + 4 * slot))
                good = ok and sp == stack and stock_ok and got == want and y_now == want
                bad += not good
                over += (y - target) * (want - target) < 0      # crossed the target
                y = want
                if not good and bad < 3:
                    print(f"    {engine} k {k}: got {got}, want {want}, y {y_now}, regs ok {stock_ok}, pc ok {ok}")
            bad += k == 32768 and y != target     # all the way in one pass
        check(f"{engine} value read: stock's with k 0, the model's glide with k (40 runs of 60 passes)", bad == 0)
        check(f"{engine} value read: a glide never overshoots", over == 0)
    print(f"verify_lfo_phase_smooth_unit: {fails[0]} failed checks")
    return 1 if fails[0] else 0


if __name__ == "__main__":
    sys.exit(main())
