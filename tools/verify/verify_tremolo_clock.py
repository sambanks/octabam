#!/usr/bin/env python3
"""TREMOLO's clock publisher (modules/tremolo/clock.s) under Unicorn.

The unit is assembled on its own (m68k-elf-as, -mcpu=5475) with a remix.inc
that sets TM_ID, and run as the frame calls it: tm_frame_hook entered from
the detour at 0x4000d568, ending at its jump back to 0x4000d56e; tm_seq_start
called as EVENTS' transport.start callback. No firmware image: the frame
clock, the transport word, the ping word and the outgoing records are planted
in mapped RAM. Checked:

1. The position: over thousands of frames at several tempos, the published
   23-bit position equals the model's (frame deltas accumulated in units of
   16 while playing, modulo the 48-beat window, scaled to 2^23) exactly,
   through the clock's own 32-bit wrap, and at 300 BPM through the window's
   wrap twice.
2. A stop holds the position; a fresh start (tm_seq_start) re-anchors it to
   0x4610757c and zeroes it.
3. Publishing: only tracks whose FX1 (halfword 27) or FX2 (halfword 28) id is
   TREMOLO's get bytes 37/39/41 (FX1) or 49/51/53 (FX2), page-2 slots 7, 9
   and 11, written (position bits 22-16, 15-9, 8-2), in the outgoing half
   the ping word names; every other byte of all sixteen records is untouched.
4. The displaced instruction is replayed (d0 = 0x75180000), d1-d5/a0-a2 and
   the stack survive, and tm_seq_start restores the status register.

    python3 tools/verify/verify_tremolo_clock.py
"""
from __future__ import annotations

import pathlib
import random
import shutil
import struct
import subprocess
import sys
import tempfile

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_MEM_UNMAPPED
from unicorn.m68k_const import (
    UC_CPU_M68K_CFV4E, UC_M68K_REG_A0, UC_M68K_REG_A1, UC_M68K_REG_A2, UC_M68K_REG_A7,
    UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3, UC_M68K_REG_D4, UC_M68K_REG_D5,
    UC_M68K_REG_PC, UC_M68K_REG_SR,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "modules/tremolo/clock.s"
TM_ID = 0x17

CODE = 0x40200000
BACK = 0x4000d56e           # the hook's jump back
STOP = 0x40300000           # tm_seq_start's return address
STACK = 0x46e00000
FRAME_CLOCK = 0x46104cf0
PLAY_ANCHOR = 0x4610757c
TRANSPORT = 0x800065b8
PING = 0x800000e0
RECORDS = 0x80000110
QUARTER = 63504000
WINDOW = 48 * QUARTER // 16

FAILS = 0


def die(msg):
    print(f"  [FAIL] verify_tremolo_clock: {msg}", file=sys.stderr)
    sys.exit(1)


def check(label, ok, detail=""):
    global FAILS
    if not ok:
        FAILS += 1
        print(f"  [FAIL] {label}" + (f" ({detail})" if detail else ""), file=sys.stderr)
    else:
        print(f"  [PASS] {label}" + (f" -- {detail}" if detail else ""))


def tool(name):
    for prefix in ("m68k-elf-", "m68k-linux-gnu-"):
        path = shutil.which(prefix + name)
        if path:
            return path
    die(f"no m68k {name} on PATH (make setup)")


def assemble():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / "remix.inc").write_text(f"        .set    TM_ID, {TM_ID}\n")
        obj, binf = tmp / "clock.o", tmp / "clock.bin"
        subprocess.run([tool("as"), "-mcpu=5475", "-I", str(tmp), "-o", str(obj), str(SRC)], check=True)
        subprocess.run([tool("objcopy"), "-O", "binary", "-j", ".text", str(obj), str(binf)], check=True)
        syms = {}
        for line in subprocess.check_output([tool("nm"), str(obj)], text=True).splitlines():
            parts = line.split()
            if len(parts) == 3:
                syms[parts[2]] = int(parts[0], 16)
        return binf.read_bytes(), syms


class Machine:
    def __init__(self, code, syms):
        self.syms = syms
        uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
        uc.mem_map(CODE, 0x10000)
        uc.mem_write(CODE, code)
        uc.mem_map(BACK & ~0xfff, 0x1000)
        uc.mem_map(STOP, 0x1000)
        uc.mem_map(STACK - 0x10000, 0x20000)
        uc.mem_map(0x46104000, 0x4000)
        uc.mem_map(0x80000000, 0x8000)

        def on_unmap(_uc, _access, address, _size, _value, _data):
            die(f"unmapped access at {address:#x} (pc {_uc.reg_read(UC_M68K_REG_PC):#x})")

        uc.hook_add(UC_HOOK_MEM_UNMAPPED, on_unmap)
        self.uc = uc

    def u32(self, addr, v=None):
        if v is None:
            return struct.unpack(">I", self.uc.mem_read(addr, 4))[0]
        self.uc.mem_write(addr, struct.pack(">I", v & 0xFFFFFFFF))

    def frame(self):
        uc = self.uc
        sp = STACK - 0x100
        uc.reg_write(UC_M68K_REG_SR, 0x2000)
        uc.reg_write(UC_M68K_REG_A7, sp)
        regs = ((UC_M68K_REG_D1, 0x11111111), (UC_M68K_REG_D2, 0x22222222), (UC_M68K_REG_D3, 0x33333333),
                (UC_M68K_REG_D4, 0x44444444), (UC_M68K_REG_D5, 0x55555555), (UC_M68K_REG_A0, 0x50000000), (UC_M68K_REG_A1, 0x51111110),
                (UC_M68K_REG_A2, 0x52222220))
        for reg, val in regs:
            uc.reg_write(reg, val)
        uc.emu_start(CODE + self.syms["tm_frame_hook"], BACK, count=20000)
        if uc.reg_read(UC_M68K_REG_PC) != BACK:
            die("tm_frame_hook did not reach its jump back")
        kept = all(uc.reg_read(r) == v for r, v in regs) and uc.reg_read(UC_M68K_REG_A7) == sp
        return kept, uc.reg_read(UC_M68K_REG_D0)

    def start(self):
        uc = self.uc
        sp = STACK - 0x100
        uc.mem_write(sp, struct.pack(">I", STOP))
        uc.reg_write(UC_M68K_REG_SR, 0x2004)     # a CCR bit and mask 0 to come back
        uc.reg_write(UC_M68K_REG_A7, sp)
        uc.emu_start(CODE + self.syms["tm_seq_start"], STOP, count=2000)
        return uc.reg_read(UC_M68K_REG_SR) & 0xFFFF, uc.reg_read(UC_M68K_REG_A7) == sp + 4


def pos23(p):
    """the position as published: 23 bits, bits 1-0 dropped"""
    return (p * (1 << 16) // 1488375) & ~3


BYTES = ((37, 39, 41), (49, 51, 53))    # FX1, FX2: page-2 slots 7, 9, 11


def published(m, ping):
    base = RECORDS + ping * 512
    out = {}
    for t in range(8):
        rec = base + 64 * t
        for fx, (a, b, c) in enumerate(BYTES):
            hi, mid, lo = (m.uc.mem_read(rec + o, 1)[0] for o in (a, b, c))
            out[t, fx] = (hi << 16) | (mid << 9) | (lo << 2) if max(hi, mid, lo) < 128 else -1
    return out


def main():
    if not SRC.exists():
        die(f"{SRC} missing")
    code, syms = assemble()
    m = Machine(code, syms)
    rng = random.Random(7)

    # The records: TREMOLO on track 2 FX1, track 5 FX2, track 8 both; other ids elsewhere.
    ids = {(1, 0): TM_ID, (4, 1): TM_ID, (7, 0): TM_ID, (7, 1): TM_ID, (0, 0): 0x04, (2, 1): 0x1d, (3, 0): TM_ID + 1}
    fill = bytes(rng.randrange(256) for _ in range(1024))
    m.uc.mem_write(RECORDS, fill)
    for ping in (0, 1):
        for (t, fx), i in ids.items():
            m.uc.mem_write(RECORDS + ping * 512 + 64 * t + 54 + 2 * fx, struct.pack(">H", i))
    before = bytes(m.uc.mem_read(RECORDS, 1024))

    # 1-2. The position against the model, through stops, starts and wraps.
    m.u32(TRANSPORT, 0)
    clock = 0xFFF00000                  # near the 32-bit wrap
    m.u32(FRAME_CLOCK, clock)
    m.u32(PLAY_ANCHOR, clock)
    sr, sp_ok = m.start()
    check("tm_seq_start restores SR (mask and CCR) and returns", sr == 0x2004 and sp_ok, f"SR {sr:#06x}")
    m.u32(TRANSPORT, 1)
    model, ping, bad, kept_all, d0_all, n = 0, 0, [], True, True, 0
    for tempo in (120.0, 97.3, 300.0, 30.0, 128.0):
        step = int(round(tempo * 24)) * 16
        for f in range(2500):
            if f == 1700:
                m.u32(TRANSPORT, 0)          # stop: the position holds
            if f == 2100:
                m.u32(TRANSPORT, 1)
            clock = (clock + step) & 0xFFFFFFFF
            m.u32(FRAME_CLOCK, clock)
            ping ^= 1
            m.u32(PING, ping)
            if m.u32(TRANSPORT) == 1:
                model = (model + step // 16) % WINDOW
            kept, d0 = m.frame()
            kept_all &= kept
            d0_all &= d0 == 0x75180000
            got = published(m, ping)
            want = pos23(model)
            for key in ((1, 0), (4, 1), (7, 0), (7, 1)):
                if got[key] != want:
                    bad.append((tempo, f, key, got[key], want))
            n += 1
    check(f"{n} frames at 120, 97.3, 300, 30 and 128 BPM: the published position is the model's, "
          f"through stops and the clock's 32-bit wrap", not bad, str(bad[:3]) if bad else "")
    # the window's wrap: 300 BPM until the model has wrapped twice
    step, wraps, bad = 300 * 24 * 16, 0, []
    while wraps < 2:
        clock = (clock + step) & 0xFFFFFFFF
        m.u32(FRAME_CLOCK, clock)
        ping ^= 1
        m.u32(PING, ping)
        nxt = (model + step // 16) % WINDOW
        wraps += nxt < model
        model = nxt
        m.frame()
        got = published(m, ping)[7, 1]
        if got != pos23(model):
            bad.append((model, got, pos23(model)))
    check("300 BPM through the 48-beat window's wrap, twice: the position is the model's", not bad,
          str(bad[:3]) if bad else "")
    check("the displaced instruction replayed (d0 = 0x75180000); d1-d5, a0-a2 and the stack kept",
          kept_all and d0_all)

    # a fresh start zeroes and re-anchors
    m.u32(PLAY_ANCHOR, clock)
    m.start()
    step = 120 * 24 * 16
    clock = (clock + step) & 0xFFFFFFFF
    m.u32(FRAME_CLOCK, clock)
    ping ^= 1
    m.u32(PING, ping)
    m.frame()
    got = published(m, ping)[1, 0]
    check("tm_seq_start: the next frame publishes one frame past zero", got == pos23(step // 16),
          f"{got} vs {pos23(step // 16)}")

    # 3. Only TREMOLO's slots and bytes change, in both halves.
    after = bytes(m.uc.mem_read(RECORDS, 1024))
    touched = set()
    for p in (0, 1):
        for (t, fx), i in ids.items():
            if i == TM_ID:
                rec = p * 512 + 64 * t
                touched |= {rec + o for o in BYTES[fx]}
    stray = [i for i in range(1024) if after[i] != before[i] and i not in touched]
    check("only TREMOLO's three bytes change, in both halves of the outgoing records", not stray,
          f"{len(stray)} stray bytes, first at record offset {stray[0]:#x}" if stray else "")

    if FAILS:
        die(f"{FAILS} check(s) failed")
    print("verify_tremolo_clock: OK")


if __name__ == "__main__":
    main()
