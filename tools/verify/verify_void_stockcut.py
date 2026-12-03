#!/usr/bin/env python3
"""Run VOID's actual ColdFire mute detour against frame-record fixtures."""

import json
import os
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
os.environ.setdefault("LIBUNICORN_PATH", str(ROOT / ".venv/lib/unicorn-emac"))
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_MEM_WRITE_UNMAPPED
from unicorn.m68k_const import (
    UC_CPU_M68K_CFV4E, UC_M68K_REG_A0, UC_M68K_REG_A7,
    UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2,
    UC_M68K_REG_D3, UC_M68K_REG_D5, UC_M68K_REG_SR,
)

layout = json.loads((ROOT / "out/platform/layout.json").read_text())
nm = subprocess.check_output(
    ["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True
)
syms = {name: int(addr, 16) for addr, name in
        re.findall(r"^([0-9a-f]+) \w (\w+)$", nm, re.M)}
entry = syms["void_mute_back"]
u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
for base, size in ((layout["base"] & ~4095, 0x1000000),
                   (0x80000000, 4096), (0x47000000, 65536)):
    u.mem_map(base, size)
u.mem_write(layout["base"], (ROOT / "out/platform/runtime/runtime.bin").read_bytes())
def bad_write(uc, access, address, size, value, user):
    raise AssertionError(f"unmapped write at {address:#x}, size {size}, value {value:#x}")
u.hook_add(UC_HOOK_MEM_WRITE_UNMAPPED, bad_write)
tail = bytes.fromhex("4a39800000374ef940004dd2")
blob = (ROOT / "out/platform/runtime/runtime.bin").read_bytes()
assert blob.find(tail, entry - layout["base"], entry - layout["base"] + 128) >= 0, "stock tst/jmp tail changed"
regs = (UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2,
        UC_M68K_REG_D3, UC_M68K_REG_A0)

def case(label, mute, fx1=0, fx2=0, d5=0, solo=0, want=0):
    records = bytearray(8 * 64)
    records[4 * 64 + 55] = fx1
    records[4 * 64 + 57] = fx2
    u.mem_write(0x80000110, bytes(records))
    u.mem_write(0x80000008, (mute << 8).to_bytes(4, "big"))
    u.mem_write(0x80000037, bytes([solo]))
    for i, reg in enumerate(regs):
        u.reg_write(reg, 0x12340000 + i)
    u.reg_write(UC_M68K_REG_D5, d5)
    u.reg_write(UC_M68K_REG_SR, 0x2700)
    u.reg_write(UC_M68K_REG_A7, 0x47008000)
    u.emu_start(entry, 0x40004DD2, count=2000)
    assert u.reg_read(UC_M68K_REG_D5) == want, label
    assert u.reg_read(UC_M68K_REG_A7) == 0x47008000, label + " stack"
    assert [u.reg_read(r) for r in regs] == [0x12340000 + i for i in range(5)], label + " regs"
    print("PASS", label)

_VOID_ID = 0x0f

case("OTFX T5 muted, FX1 VOID", 0x10, fx1=_VOID_ID, want=0x1000)
case("OTFX T5 muted, FX2 VOID", 0x10, fx2=_VOID_ID, want=0x1000)
case("OTFX T5 muted, no VOID", 0x10)
case("OTFX T5 open, FX1 VOID", 0, fx1=_VOID_ID)
case("OTFX T1 muted, T5 VOID", 1, fx1=_VOID_ID)
case("OT already cuts T5", 0x10, fx1=_VOID_ID, d5=0x1000, want=0x1000)
case("cue and solo preserved", 0x10, fx1=_VOID_ID, d5=0x50000, solo=1, want=0x51000)
print("verify_void_stockcut: PASS")
