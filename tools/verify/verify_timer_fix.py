#!/usr/bin/env python3
"""Run stock's soft timers and the linked ones: a callback that cancels or restarts its own timer keeps the others."""

import json
import random
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_M68K, UC_HOOK_CODE, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A2, UC_M68K_REG_A7, UC_M68K_REG_D0,
                                UC_M68K_REG_PC)

OUT = Path(__file__).resolve().parents[2] / "out"
TICK, TIMER, UNTIMER = 0x40031970, 0x40031A0C, 0x40031ABC
TICKS, HEAD, SLOTS = 0x460D1E0C, 0x460D1E08, 0x460D5A28
TAP_SLOT, TAP_WINDOW, TAP_CLOSE, WDESTROY = 0x400BB504, 0x460D16C4, 0x400568A8, 0x40055DB4
CODE, STACK, DONE = 0x46F00000, 0x46F0F000, 0x46F0FF00     # scratch the test maps for itself


def word(n):
    return n.to_bytes(4, "big")


class Machine:
    def __init__(self, stock):
        self.cpu = cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        cpu.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
        layout = json.loads((OUT / "platform/layout.json").read_text())
        end = max(0x41000000, layout["runtime_end"])
        cpu.mem_map(0x40000000, (end - 0x40000000 + 4095) & ~4095)
        cpu.mem_map(0x460D0000, 0x10000)
        cpu.mem_map(CODE, 0x10000)
        image = "raw/section_3_MAIN_OS.bin" if stock else "mainos_bus.bin"
        cpu.mem_write(0x40000400, (OUT / image).read_bytes())
        if not stock:
            cpu.mem_write(layout["base"], (OUT / "platform/runtime/runtime.bin").read_bytes())
        self.fired = []
        self.names = {}
        cpu.hook_add(UC_HOOK_CODE, self.enter, begin=CODE, end=CODE + 0xFFF)

    def enter(self, cpu, address, size, data):
        if address in self.names:
            self.fired.append((self.read(TICKS), self.names[address]))

    def read(self, address):
        return int.from_bytes(self.cpu.mem_read(address, 4), "big")

    def callback(self, name, body=b""):
        address = CODE + 64 * len(self.names)
        self.cpu.mem_write(address, body + b"\x4e\x75")
        self.names[address] = name
        return address

    def call(self, address, *args):
        sp = STACK - 4 * len(args) - 4
        self.cpu.mem_write(sp, word(DONE) + b"".join(map(word, args)))
        self.cpu.reg_write(UC_M68K_REG_A7, sp)
        self.cpu.reg_write(UC_M68K_REG_A2, 0x12345678)
        self.cpu.emu_start(address, DONE, count=200000)
        assert self.cpu.reg_read(UC_M68K_REG_PC) == DONE, "did not return"
        assert self.cpu.reg_read(UC_M68K_REG_A7) == sp + 4, "stack"
        assert self.cpu.reg_read(UC_M68K_REG_A2) == 0x12345678, "a2"
        return self.cpu.reg_read(UC_M68K_REG_D0)

    def linked(self):
        slots, node = [], self.read(HEAD)
        while node:
            slot = (node - SLOTS) // 16
            assert slot not in slots, "the list loops"
            slots.append(slot)
            node = self.read(node + 12)
        return sorted(slots)

    def live(self):
        return [i for i in range(32) if self.read(SLOTS + 16 * i + 8)]


def cancels_itself(stock):
    """Stock's tap tempo timeout: UNTIMER on its own slot, between two running timers."""
    m = Machine(stock)
    a = m.call(TIMER, 5, m.callback("a"))
    cell = CODE + 0x2000
    once = m.callback("once", b"\x2f\x39" + word(cell) + b"\x4e\xb9" + word(UNTIMER) + b"\x58\x8f")
    m.cpu.mem_write(cell, word(m.call(TIMER, 12, once)))
    b = m.call(TIMER, 7, m.callback("b"))
    for _ in range(40):
        m.call(TICK)
    return m, [a, b], [t for t, n in m.fired if n == "a"], [t for t, n in m.fired if n == "b"]


def restarts_in_its_slot(stock):
    """A callback that frees its own slot, then starts a timer, which takes the same slot."""
    m = Machine(stock)
    new = m.callback("new")
    first = m.callback("first", b"\x42\xb9" + word(SLOTS + 8) + b"\x48\x79" + word(new) +
                       b"\x48\x78\x00\x14\x4e\xb9" + word(TIMER) + b"\x50\x8f")
    assert m.call(TIMER, 4, first) == 0
    m.call(TIMER, 5, m.callback("a"))
    m.call(TIMER, 30, m.callback("b"))
    for _ in range(64):
        m.call(TICK)
    return m


def plain(stock, seed):
    """Timers started and cancelled from outside callbacks only: the module changes nothing."""
    m, rnd = Machine(stock), random.Random(seed)
    for step in range(120):
        action = rnd.random()
        if action < 0.15:
            m.call(TIMER, rnd.randrange(1, 40), m.callback(step))
        elif action < 0.22 and m.live():
            m.call(UNTIMER, rnd.choice(m.live()))
        m.call(TICK)
    return m.fired, bytes(m.cpu.mem_read(SLOTS, 512)), m.read(HEAD)


def tap_close(stock):
    """The tap tempo window closes with its timer still pending."""
    m = Machine(stock)
    m.cpu.mem_write(WDESTROY, b"\x4e\x75")
    slot = m.call(TIMER, 150, m.callback("tap"))
    m.cpu.mem_write(TAP_SLOT, word(slot))
    m.cpu.mem_write(TAP_WINDOW, word(1))
    m.call(TAP_CLOSE)
    assert m.live() == m.linked() == []
    return m.read(TAP_SLOT)


def main():
    m, _, a, b = cancels_itself(True)
    assert m.linked() == [] and a[-1] < 15, "stock no longer loses its timers: retire this module"
    m, slots, a, b = cancels_itself(False)
    assert m.linked() == m.live() == slots, (m.linked(), m.live())
    assert a == list(range(5, 41, 5)) and b == list(range(7, 41, 7)), (a, b)

    assert restarts_in_its_slot(True).linked() != [0, 1, 2]
    m = restarts_in_its_slot(False)
    assert m.linked() == m.live() == [0, 1, 2], (m.linked(), m.live())
    assert [t for t, n in m.fired if n == "a"] == list(range(5, 65, 5))
    assert [t for t, n in m.fired if n == "b"] == [30, 60]
    assert [t for t, n in m.fired if n == "new"] == [24, 44, 64]

    for seed in range(12):
        assert plain(True, seed) == plain(False, seed), f"seed {seed}: differs from stock"

    assert tap_close(True) == 0 and tap_close(False) == 0xFFFFFFFF
    print("PASS", sys.argv[1], "a timer that cancels or restarts itself keeps the others; otherwise as stock")


if __name__ == "__main__":
    main()
