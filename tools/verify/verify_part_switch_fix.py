#!/usr/bin/env python3
"""Run the stock and linked switch ticks with a frame consuming the change mid-switch."""

import json
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_M68K, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A1, UC_M68K_REG_A3,
                                UC_M68K_REG_A7, UC_M68K_REG_D6, UC_M68K_REG_PC)

OUT = Path(__file__).resolve().parents[2] / "out"
FLAGS, BANK, PART = 0x46C7FA80, 0x46C7FF40, 0x46C7FF62
BEGIN, INTERRUPT, END = 0x400A45A8, 0x400A4648, 0x400A469A


def machine(stock):
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    cpu.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    layout = json.loads((OUT / "platform/layout.json").read_text())
    end = max(0x41000000, layout["runtime_end"])
    dram_size = (end - 0x40000000 + 4095) & ~4095
    for base, size in ((0x40000000, dram_size), (0x46100000, 0x10000),
                       (0x46C70000, 0x20000), (0x80000000, 0x10000)):
        cpu.mem_map(base, size)
    image = "raw/section_3_MAIN_OS.bin" if stock else "mainos_bus.bin"
    cpu.mem_write(0x40000400, (OUT / image).read_bytes())
    if not stock:
        cpu.mem_write(layout["base"], (OUT / "platform/runtime/runtime.bin").read_bytes())
    return cpu


def run(cpu, bank, pattern, part, mode, default, interrupt):
    # The audio pass uses bits 8..15. Tracks 1/4/7 follow the project,
    # 2/5/8 force silence and 3/6 keep playing.
    offset = bank * 0x9B340 + pattern * 0x8ED8
    for t, override in enumerate([255, 1, 0, 255, 1, 0, 255, 1]):
        cpu.mem_write(0x400DD963 + offset + (8 + t) * 0x91A,
                      bytes([override]))
    cpu.mem_write(0x400EB037 + offset, bytes([part]))
    cpu.mem_write(0x800065BD, bytes([bank, pattern]))
    cpu.mem_write(0x8000004F, bytes([default]))
    cpu.mem_write(FLAGS, bytes(4))
    cpu.mem_write(BANK, b"\x00")
    cpu.mem_write(PART, b"\x00")
    cpu.reg_write(UC_M68K_REG_A1, 0x12345678)
    cpu.reg_write(UC_M68K_REG_A3, 0)
    cpu.reg_write(UC_M68K_REG_A7, 0x40FF0000)
    cpu.reg_write(UC_M68K_REG_D6, mode)
    consumed = []
    writes = []

    # Model the read and clear at 0x4000af24..0x4000af6c. Take the
    # interrupt after the track loop and again after the tick. Any
    # nonzero intermediate publication can steal the change.
    def consume(uc, *args):
        mask = int.from_bytes(uc.mem_read(FLAGS, 4), "big")
        if mask:
            consumed.append((mask, uc.mem_read(BANK, 1)[0], uc.mem_read(PART, 1)[0]))
            uc.mem_write(FLAGS, bytes(4))

    def store(uc, access, addr, size, value, data):
        if addr in (FLAGS, BANK, PART):
            writes.append((addr, size))

    hooks = [cpu.hook_add(UC_HOOK_MEM_WRITE, store)]
    if interrupt:
        hooks.append(cpu.hook_add(UC_HOOK_CODE, consume, begin=INTERRUPT, end=INTERRUPT))
    try:
        cpu.emu_start(BEGIN, END, count=600)
        assert cpu.reg_read(UC_M68K_REG_PC) == END
        assert cpu.reg_read(UC_M68K_REG_A7) == 0x40FF0010
        consume(cpu)
        return consumed, writes
    finally:
        for hook in hooks:
            cpu.hook_del(hook)


def main():
    stock, fixed = machine(True), machine(False)
    for bank, pattern, part in ((0, 1, 1), (2, 15, 3)):
        for mode, default, mask in ((0, 0, 1), (0, 1, 1), (1, 0, 0x9203), (1, 1, 0xDB03)):
            case = bank, pattern, part, mode, default
            expected, _ = run(stock, *case, False)
            missed, _ = run(stock, *case, True)
            assert expected == [(mask, bank, part)], expected
            assert missed == [(mask, 0, 0)], missed
            for interrupt in (False, True):
                actual, writes = run(fixed, *case, interrupt)
                assert actual == expected, (case, interrupt, actual, expected)
                assert writes == [(BANK, 1), (PART, 1), (FLAGS, 4)], writes
    print("PASS", sys.argv[1], "stock race reproduced, complete audio mask published after bank and Part")


if __name__ == "__main__":
    main()
