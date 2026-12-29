#!/usr/bin/env python3
"""SIDECHAIN_COMPRESSOR's MUTE STOPS: run its DRAM unit sc_mk against voice-record fixtures.

The detour at 0x4000d0e4 must jump to `sc_mutekey`. `sc_mutekey` replays the stock call of the
voice-record writer (here a stub `rts`), then, with the setting on, writes the KGN byte as 0x80
for every COMPRESSOR slot whose KEY track is silenced: muted, or cut by another track's solo
(stock's own rule at 0x40004db8), unless that slot's MON is ON (byte 3), so MON keeps a muted key
audible. It touches no other byte, returns to 0x4000d0ea with every
register it saved restored, and with the setting off changes nothing. Without BRAIN the setting
is the remix's constant, and the cases for the other value are skipped.

Run by `make check` on a remix with SIDECHAIN_COMPRESSOR (an image gate: out/mainos_bus.bin and
out/platform are that remix's).
"""

import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
os.environ.setdefault("LIBUNICORN_PATH", str(ROOT / ".venv/lib/unicorn-emac"))
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_MEM_WRITE_UNMAPPED  # noqa: E402
from unicorn.m68k_const import (  # noqa: E402
    UC_CPU_M68K_CFV4E, UC_M68K_REG_A0, UC_M68K_REG_A7, UC_M68K_REG_D0, UC_M68K_REG_D1,
    UC_M68K_REG_D2, UC_M68K_REG_D3, UC_M68K_REG_PC, UC_M68K_REG_SR,
)

sys.path.insert(0, str(ROOT / "tools"))
from remix import brain  # noqa: E402

SITE, BACK, WRITER = 0x4000D0E4, 0x4000D0EA, 0x40004BD4
MUTE_STATE, PING, RECORDS = 0x80000008, 0x800000E0, 0x80000110
COMP = 0x18
STORE_ID = "octabam.sidechain-compressor"

layout = json.loads((ROOT / "out/platform/layout.json").read_text())
nm = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
syms = {name: int(addr, 16) for addr, name in re.findall(r"^([0-9a-f]+) \w (\w+)$", nm, re.M)}
if "sc_mutekey" not in syms:
    sys.exit("verify_sc_mute_key: sc_mutekey is not in out/platform's runtime (SIDECHAIN_COMPRESSOR not in this image?)")
entry = syms["sc_mutekey"]
flag = syms.get(brain.value_symbol(STORE_ID, 3))   # BRAIN's live value; None: a constant in the code

# the detour in the image the remix built
image = (ROOT / "out/mainos_bus.bin").read_bytes()
at = SITE - 0x40000400
op, dest = image[at:at + 2], int.from_bytes(image[at + 2:at + 6], "big")
assert op == bytes.fromhex("4ef9") and dest == entry, \
    f"0x{SITE:08x}: {image[at:at + 6].hex()} is not jmp sc_mutekey (0x{entry:08x})"
print(f"PASS detour 0x{SITE:08x} -> sc_mutekey 0x{entry:08x}")

u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
blob = (ROOT / "out/platform/runtime/runtime.bin").read_bytes()
base = layout["base"]
lo, hi = base & ~0xFFF, (base + len(blob) + 0xFFFF) & ~0xFFF
for b, size in ((0x40000000, 0x10000), (lo, max(hi - lo, 0x1000000)),
                (0x80000000, 0x8000), (0x47000000, 0x10000)):
    u.mem_map(b, size)
u.mem_write(base, blob)
u.mem_write(WRITER, bytes.fromhex("4e75"))           # the stock writer: a stub rts here


def bad_write(uc, access, address, size, value, user):
    raise AssertionError(f"unmapped write at {address:#x}, size {size}, value {value:#x}")


u.hook_add(UC_HOOK_MEM_WRITE_UNMAPPED, bad_write)
REGS = (UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3, UC_M68K_REG_A0)
SP = 0x47008000


def records(slots):
    """64-byte voice records for 8 tracks; slots {track: ((fx1 id, key, kgn[, mon]), (fx2 ...))}.

    MON is byte +37 (FX1) / +49 (FX2), 3 = ON; left out, it keeps the filler, which is never 3."""
    r = bytearray((0xA5 + i) & 0xFF for i in range(8 * 64))   # every other byte non-zero, to see strays
    for t in range(8):
        s1, s2 = slots.get(t, ((0, 0, 64), (0, 0, 64)))
        o = t * 64
        for (fid, key, kgn, *mon), at in ((s1, 0), (s2, 12)):
            r[o + 55 + at // 6], r[o + 38 + at], r[o + 39 + at] = fid, key, kgn
            if mon:
                r[o + 37 + at] = mon[0]
    return r


def case(label, slots, mute=0, solo=0, on=1, ping=0, want=()):
    """`want`: the (track, 1 or 2) slots whose KGN must read 0x80; every other byte unchanged."""
    if flag is None and on != (1 if brain_const else 0):
        print(f"[SKIP] {label} (the setting is a constant {brain_const} in this image)")
        return
    if flag is not None:
        u.mem_write(flag, on.to_bytes(4, "big"))
    rec = records(slots)
    other = RECORDS + (1 - ping) * 0x200
    u.mem_write(RECORDS, bytes(0x400))
    u.mem_write(RECORDS + ping * 0x200, bytes(rec))
    u.mem_write(other, bytes(rec))
    u.mem_write(PING, ping.to_bytes(4, "big"))
    u.mem_write(MUTE_STATE, ((mute << 8) | solo | 0x00AB0000).to_bytes(4, "big"))   # cue bits ignored
    for i, reg in enumerate(REGS):
        u.reg_write(reg, 0x12340000 + i)
    u.reg_write(UC_M68K_REG_SR, 0x2700)
    u.reg_write(UC_M68K_REG_A7, SP)
    u.emu_start(entry, BACK, count=4000)
    assert u.reg_read(UC_M68K_REG_PC) == BACK, f"{label}: stopped at {u.reg_read(UC_M68K_REG_PC):#x}"
    assert u.reg_read(UC_M68K_REG_A7) == SP, label + ": stack"
    assert [u.reg_read(r) for r in REGS] == [0x12340000 + i for i in range(5)], label + ": registers"
    exp = bytearray(rec)
    for t, slot in want:
        exp[t * 64 + (39 if slot == 1 else 51)] = 0x80
    got = u.mem_read(RECORDS + ping * 0x200, 0x200)
    assert got == exp, f"{label}: " + ", ".join(
        f"+{i:#x} {exp[i]:#04x}->{got[i]:#04x}" for i in range(0x200) if got[i] != exp[i])
    assert u.mem_read(other, 0x200) == rec, label + ": the other ping's records changed"
    print("PASS", label)


brain_const = None
if flag is None:
    from remix import registry
    r = registry.remix(os.environ.get("REMIX"))
    brain_const = int(brain.value(r, registry.modules(), STORE_ID, "MUTE STOPS") or 0)
    print(f"no BRAIN in {r.name}: the setting is the constant {brain_const}")

C = COMP
case("T5 COMPRESSOR keyed by T1, T1 muted", {4: ((C, 1, 64), (0, 0, 64))}, mute=0x01, want=((4, 1),))
case("... setting off: nothing", {4: ((C, 1, 64), (0, 0, 64))}, mute=0x01, on=0)
case("... T1 open: nothing", {4: ((C, 1, 64), (0, 0, 64))}, mute=0x00)
case("... another track muted: nothing", {4: ((C, 1, 64), (0, 0, 64))}, mute=0x02)
case("FX2 COMPRESSOR keyed by T8, T8 muted, ping 1", {0: ((0, 0, 64), (C, 8, 127))}, mute=0x80, ping=1,
     want=((0, 2),))
case("KEY OFF never marked", {4: ((C, 0, 64), (C, 0, 64))}, mute=0xFF)
case("not a key (KEY 9) never marked", {4: ((C, 9, 64), (0, 9, 64))}, mute=0xFF)
case("another effect's slot 8 never marked", {4: ((0x05, 1, 64), (0x14, 1, 64))}, mute=0x01)
case("T1 soloed: T2's key is cut, T1's is not", {4: ((C, 2, 0), (C, 1, 0))}, solo=0x01, want=((4, 1),))
case("T1 soloed and muted: solo wins, as stock", {4: ((C, 1, 64), (0, 0, 64))}, mute=0x01, solo=0x01)
case("two COMPRESSORs, one key each", {2: ((C, 1, 64), (0, 0, 64)), 6: ((0, 0, 64), (C, 3, 10))},
     mute=0x05, want=((2, 1), (6, 2)))
case("MON ON keeps a muted key (FX1)", {4: ((C, 1, 64, 3), (0, 0, 64))}, mute=0x01)
case("MON ON keeps a muted key (FX2, ping 1)", {0: ((0, 0, 64), (C, 8, 127, 3))}, mute=0x80, ping=1)
case("MON ON on one slot, OFF on the other: only the OFF one cut",
     {2: ((C, 1, 64, 3), (0, 0, 64)), 6: ((0, 0, 64), (C, 1, 10, 2))}, mute=0x01, want=((6, 2),))
case("MON other than 3 (0, 1, 2, 0x83) still cut",
     {t: ((C, 8, 64, m), (0, 0, 64)) for t, m in enumerate((0, 1, 2, 0x83))}, mute=0x80,
     want=tuple((t, 1) for t in range(4)))
case("T1 soloed: T2's key with MON ON is kept", {4: ((C, 2, 0, 3), (C, 1, 0))}, solo=0x01)
print("verify_sc_mute_key: PASS")
