#!/usr/bin/env python3
"""Run stock's lost-clock count and the linked one: a burst of late ticks no longer reads as a stopped clock."""

import json
import random
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_M68K, UC_HOOK_CODE, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A3, UC_M68K_REG_A4, UC_M68K_REG_A7,
                                UC_M68K_REG_PC)

OUT = Path(__file__).resolve().parents[2] / "out"
TICK, AFTER = 0x40056C92, 0x40056D38            # the system task's count, for one tick message
POST, PLAYING, PAUSE = 0x40000C3C, 0x4009B290, 0x4009F5BC
FOLLOWING, COUNT = 0x46104CA8, 0x46104CAC
CLOCK_RECEIVE, TRANSPORT = 0x80000028, 0x800065B8
CLK_T, DTCN0, HZ = 0x46C8345A, 0xFC07000C, 11_289_600
PERIOD = HZ // 60
STACK = 0x46F0F000


def word(n):
    return (n & 0xFFFFFFFF).to_bytes(4, "big")


class Machine:
    def __init__(self, stock, start=0):
        self.cpu = cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        cpu.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
        layout = json.loads((OUT / "platform/layout.json").read_text())
        end = max(0x41000000, layout["runtime_end"])
        for base, size in ((0x40000000, (end - 0x40000000 + 4095) & ~4095), (0x46000000, 0x1000000),
                           (0x80000000, 0x10000), (0x100B1000, 0x1000), (0xFC070000, 0x1000)):
            cpu.mem_map(base, size)
        image = "raw/section_3_MAIN_OS.bin" if stock else "mainos_bus.bin"
        cpu.mem_write(0x40000400, (OUT / image).read_bytes())
        if not stock:
            cpu.mem_write(layout["base"], (OUT / "platform/runtime/runtime.bin").read_bytes())
        for routine in (POST, PAUSE):
            cpu.mem_write(routine, b"\x4e\x75")
        self.now, self.pauses = start, 0
        cpu.hook_add(UC_HOOK_CODE, self.pause, begin=PAUSE, end=PAUSE)
        cpu.mem_write(CLOCK_RECEIVE, b"\x01")
        cpu.mem_write(TRANSPORT, word(1))
        self.clock()

    def pause(self, cpu, address, size, data):
        self.pauses += 1

    def arrive(self):
        """A clock byte's stamp, written by the DIN and USB interrupts (0x4001071e)."""
        self.cpu.mem_write(CLK_T, word(self.now))

    def clock(self):
        """A clock byte that the MIDI task handles at once (0x40005a66, 0x40005c66)."""
        self.arrive()
        self.cpu.mem_write(FOLLOWING, word(1))
        self.cpu.mem_write(COUNT, word(7))

    def tick(self, after):
        self.now += after
        self.cpu.mem_write(DTCN0, word(self.now))
        self.cpu.reg_write(UC_M68K_REG_A7, STACK)
        self.cpu.reg_write(UC_M68K_REG_A3, PLAYING)
        self.cpu.reg_write(UC_M68K_REG_A4, POST)
        self.cpu.emu_start(TICK, AFTER, count=10000)
        assert self.cpu.reg_read(UC_M68K_REG_PC) == AFTER, "did not reach the task's next step"
        assert self.cpu.reg_read(UC_M68K_REG_A7) == STACK, "stack"
        return self.pauses

    def count(self):
        return int.from_bytes(self.cpu.mem_read(COUNT, 4), "big")


def ticks_to_pause(m, gaps):
    for n, gap in enumerate(gaps, 1):
        if m.tick(gap):
            return n
    return None


def on_time(stock, seed):
    """Ticks and clocks at their usual rate, the clock stopping at a random tick: every count and pause."""
    rnd = random.Random(seed)
    m, stop, seen = Machine(stock, rnd.getrandbits(32)), rnd.randrange(5, 60), []
    for n in range(80):
        if n < stop and rnd.random() < 0.8:
            m.clock()
        m.tick(PERIOD + rnd.randrange(-PERIOD // 16, PERIOD // 16))
        seen.append((m.count(), m.pauses))
    assert seen[-1][0] == 0 and seen[-1][1], "a stopped clock did not pause playback"
    return seen


def main():
    late = PERIOD // 40                 # waiting ticks, handled 0.4 ms apart
    assert ticks_to_pause(Machine(True), [late] * 40) == 7, "stock no longer pauses on a burst: retire this module"
    for start in (0, 0xFFFFFF00, 0xFFFFFFFF - 3 * PERIOD):              # the timer wraps every 380 s
        m = Machine(False, start)
        for _ in range(20):             # bursts of up to 40 ticks, with the clock arriving between them
            assert ticks_to_pause(m, [late] * 40) is None, "paused on a burst"
            m.clock()
        # the clock stops at the head of a burst: the pause comes once 5.5 ticks of time have passed
        assert ticks_to_pause(m, [late] * 20 + [PERIOD] * 20) == 25, "a clock lost in a burst"

    # the clock keeps arriving, but the MIDI task handles none of it for 3 s while the system task runs
    for stock in (True, False):
        m, paused = Machine(stock), None
        for n in range(1, 181):
            m.arrive()
            if m.tick(PERIOD) and paused is None:
                paused = n
        assert paused == (7 if stock else None), paused

    for seed in range(40):
        assert on_time(True, seed) == on_time(False, seed), f"seed {seed}: differs from stock"
    # the first clock's longer wait (0x4000a22e) runs down as in stock
    waits = []
    for stock in (True, False):
        m = Machine(stock)
        m.cpu.mem_write(COUNT, word(961))
        waits.append(ticks_to_pause(m, [PERIOD] * 1000))
    assert waits == [961, 961], waits
    print("PASS", sys.argv[1], "a burst of late ticks keeps playing; a stopped clock pauses on stock's tick")


if __name__ == "__main__":
    main()
