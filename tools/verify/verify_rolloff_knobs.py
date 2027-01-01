#!/usr/bin/env python3
"""ROLLOFF's FUNC-stop knob handlers (func_stops.s) and its readouts
(readouts.s) under Unicorn: assembled alone, no firmware image, the globals
they read planted in mapped RAM. verify_tremolo_knobs.py's form. Checked:

1. FUNC held: every entry walks its table both ways, one stop a detent; a
   value between stops lands on the nearest stop in the turn's direction.
2. FUNC not held: one unit a detent; x7 with the entry's own encoder pushed.
3. LP's table follows LINK in the open page's page-2 lane (FX1 +0x32, FX2
   +0x38, byte +0) of the current track: whole octaves of width, or corners.
4. The readouts print rolloff_ref.py's laws at every value, in at most
   five characters; with LINK, LP prints octaves and names itself WDTH.
5. d2-d4 and the stack survive.

    python3 tools/verify/verify_rolloff_knobs.py
"""
from __future__ import annotations

import math
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_MEM_UNMAPPED
from unicorn.m68k_const import (
    UC_CPU_M68K_CFV4E,
    UC_M68K_REG_A7,
    UC_M68K_REG_D0,
    UC_M68K_REG_D2,
    UC_M68K_REG_D3,
    UC_M68K_REG_D4,
    UC_M68K_REG_PC,
    UC_M68K_REG_SR,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "modules/rolloff/func_stops.s"
sys.path.insert(0, str(ROOT / "modules/rolloff"))
import rolloff_ref as REF  # noqa: E402

CODE = 0x40200000          # where the unit is loaded (position-independent)
STOP = 0x40300000          # return address; emulation ends here
STACK = 0x46e00000
FUNC_HELD = 0x46c7dd26
FUNC_ENC_OFF = 0x800000a0
KEY_HELD = 0x46c7d8de + 0x10
PUSH_CODE = 0x38
CUR_TRACK = 0x80000000
CUR_PAGE = 0x460d1684
LIVE_LANE = 0x80000810

CLONE = 0x40250000          # where the module's descriptor clone is, for the readouts
BUF = 0x40251000

# The tables the README promises (raw values): entry -> (slot = encoder, stops).
OCT = [7, 19, 31, 43, 55, 67, 79, 91, 103, 115]              # 19.5 Hz .. 10 kHz
DEP = [0, 8, 13, 18, 26, 36, 45, 63, 89, 126, 127]           # 0 0.1 0.25 0.5 1 2 3 6 12 24 dB, FULL
WID = list(range(0, 121, 12)) + [127]                        # whole octaves, open
TABLES = {
    "ro_knob_hp": (3, [0] + OCT + [127]),
    "ro_knob_lp": (0, OCT + [127]),                          # LINK off (the lane all zero)
    "ro_knob_hdep": (4, DEP),
    "ro_knob_ldep": (1, DEP),
}

FAILS = 0


def die(msg):
    print(f"  [FAIL] verify_rolloff_knobs: {msg}", file=sys.stderr)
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


def assemble(src=SRC):
    with tempfile.TemporaryDirectory() as tmp:
        obj = pathlib.Path(tmp) / "func_stops.o"
        binf = pathlib.Path(tmp) / "func_stops.bin"
        subprocess.run([tool("as"), "-mcpu=5407", "--defsym", f"CLONE_ROLLOFF={CLONE:#x}",
                        "-o", str(obj), str(src)], check=True)
        subprocess.run([tool("objcopy"), "-O", "binary", "-j", ".text", str(obj), str(binf)], check=True)
        syms = {}
        for line in subprocess.check_output([tool("nm"), str(obj)], text=True).splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[1] in "Tt":
                syms[parts[2]] = int(parts[0], 16)
        return binf.read_bytes(), syms


class Machine:
    def __init__(self, code, syms):
        self.syms = syms
        uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
        uc.mem_map(CODE, 0x10000)
        uc.mem_map(CLONE, 0x2000)
        uc.mem_write(CODE, code)
        uc.mem_map(STOP, 0x1000)
        uc.mem_map(STACK - 0x10000, 0x20000)
        for base in (FUNC_HELD & ~0xfff, KEY_HELD & ~0xfff, CUR_PAGE & ~0xfff, 0x80000000):
            try:
                uc.mem_map(base, 0x2000)
            except Exception:
                pass

        def on_unmap(_uc, _access, address, _size, _value, _data):
            die(f"unmapped access at {address:#x} (pc {_uc.reg_read(UC_M68K_REG_PC):#x})")

        uc.hook_add(UC_HOOK_MEM_UNMAPPED, on_unmap)
        self.uc = uc
        self.state(func=False)

    def state(self, func=False, enc_off=False, pushed=None, track=0, page=4, lane=None):
        uc = self.uc
        uc.mem_write(FUNC_HELD, struct.pack(">I", 1 if func else 0))
        uc.mem_write(FUNC_ENC_OFF, struct.pack(">I", 1 if enc_off else 0))
        for enc in range(6):
            uc.mem_write(KEY_HELD + (PUSH_CODE + enc) * 0x18,
                         struct.pack(">I", 1 if pushed == enc else 0))
        uc.mem_write(CUR_TRACK, bytes([track]))
        uc.mem_write(CUR_PAGE, struct.pack(">I", page))
        uc.mem_write(LIVE_LANE, bytes(72 * 8))
        for (t, off), raw in (lane or {}).items():
            uc.mem_write(LIVE_LANE + 72 * t + off, bytes(raw))

    def call(self, entry, slot, detents, value):
        uc = self.uc
        sp = STACK - 0x100
        uc.mem_write(sp, struct.pack(">Iiii", STOP, slot, detents, value))
        uc.reg_write(UC_M68K_REG_SR, 0x2000)   # supervisor first: SR selects the stack pointer
        uc.reg_write(UC_M68K_REG_A7, sp)
        for reg, val in ((UC_M68K_REG_D2, 0x22222222), (UC_M68K_REG_D3, 0x33333333),
                         (UC_M68K_REG_D4, 0x44444444)):
            uc.reg_write(reg, val)
        uc.emu_start(CODE + self.syms[entry], STOP, count=20000)
        if uc.reg_read(UC_M68K_REG_PC) != STOP:
            die(f"{entry} did not return")
        saved = (uc.reg_read(UC_M68K_REG_D2), uc.reg_read(UC_M68K_REG_D3), uc.reg_read(UC_M68K_REG_D4))
        if saved != (0x22222222, 0x33333333, 0x44444444) or uc.reg_read(UC_M68K_REG_A7) != sp + 4:
            die(f"{entry} clobbered d2-d4 or the stack")
        return struct.unpack(">i", struct.pack(">I", uc.reg_read(UC_M68K_REG_D0)))[0]


def walk(m, entry, slot, table):
    """FUNC held: up from 0 and down from 127, one detent at a time."""
    up, v = [0], 0
    for _ in range(len(table) + 1):
        v = m.call(entry, slot, 1, v)
        up.append(v)
    down, v = [127], 127
    for _ in range(len(table) + 1):
        v = m.call(entry, slot, -1, v)
        down.append(v)
    want_up, v = [0], 0
    for _ in range(len(table) + 1):
        v = nearest_dir(table, v, 1)
        want_up.append(v)
    want_down, v = [127], 127
    for _ in range(len(table) + 1):
        v = nearest_dir(table, v, -1)
        want_down.append(v)
    return up == want_up, down == want_down, up, down


def nearest_dir(table, v, d):
    above = [s for s in table if s > v]
    below = [s for s in table if s < v]
    if d > 0:
        return above[0] if above else v
    return below[-1] if below else v


def main():
    if not SRC.exists():
        die(f"{SRC} missing")
    code, syms = assemble()
    m = Machine(code, syms)

    # 1. FUNC held: each table, both directions, between-stop values, multi-detent turns.
    m.state(func=True)
    for entry, (slot, table) in TABLES.items():
        ok_up, ok_dn, up, dn = walk(m, entry, slot, table)
        check(f"{entry}: FUNC walks {table} up and down", ok_up and ok_dn,
              "" if ok_up and ok_dn else f"up {up} down {dn}")
        bad = [(v, d) for v in range(128) for d in (1, -1)
               if m.call(entry, slot, d, v) != nearest_dir(table, v, d)]
        check(f"{entry}: every value moves to the next stop in the turn's direction", not bad,
              f"{len(bad)} wrong, first {bad[:3]}" if bad else "")
        bad = []
        for v in (0, 50, 127):
            for d in (2, 3, -2, -3):
                single = v
                for _ in range(abs(d)):
                    single = nearest_dir(table, single, d)
                got = m.call(entry, slot, d, v)
                if got != single:
                    bad.append((v, d, got, single))
        check(f"{entry}: a {{2,3}}-detent turn equals single steps", not bad, str(bad[:2]) if bad else "")
        check(f"{entry}: zero detents leave the value", m.call(entry, slot, 0, 50) == 50)

    # 2. FUNC not held: one unit a detent, x7 on the entry's own push only; PERSONALIZE off.
    for entry, (slot, table) in TABLES.items():
        enc = slot
        m.state(func=False)
        plain = [m.call(entry, slot, d, 60) for d in (1, -1, 3)]
        m.state(func=False, pushed=enc)
        pushed = [m.call(entry, slot, d, 60) for d in (1, -1, 2)]
        m.state(func=False, pushed=(enc + 1) % 6)
        other = m.call(entry, slot, 1, 60)
        m.state(func=True, enc_off=True)
        off = m.call(entry, slot, 1, 60)
        check(f"{entry}: plain +1/-1/+3 -> {plain}; own push x7 -> {pushed}; another push and "
              f"PERSONALIZE-off FUNC plain",
              plain == [61, 59, 63] and pushed == [67, 53, 74] and other == 61 and off == 61,
              f"other push {other}, FUNC with FUNCTION+ENCODER off {off}")

    # 3. LP: the table follows LINK in the open page's lane on the current track.
    def lanes(track, off, link):
        other_off = 0x38 if off == 0x32 else 0x32
        other_track = 3 if track != 3 else 4
        return {(track, off): [link, 0, 0, 0, 0, 0],
                # the other page and another track say the opposite: a wrong offset shows
                (track, other_off): [1 - link, 1 - link, 1 - link, 0, 0, 0],
                (other_track, off): [1 - link, 1 - link, 1 - link, 0, 0, 0]}

    where = [(t, p, o, k) for t in (0, 7) for p, o in ((3, 0x32), (4, 0x38)) for k in (0, 1)]
    for track, page, off, link in where:
        m.state(func=True, track=track, page=page, lane=lanes(track, off, link))
        ok_up, ok_dn, up, dn = walk(m, "ro_knob_lp", 0, WID if link else TABLES["ro_knob_lp"][1])
        check(f"ro_knob_lp: track {track + 1} {'FX1' if page == 3 else 'FX2'} LINK {link} walks "
              f"{'whole octaves of width' if link else 'the corners'}", ok_up and ok_dn,
              "" if ok_up and ok_dn else f"up {up} down {dn}")

    # 4. The readouts: every value of every knob, against the reference's laws.
    r = Machine(*assemble(ROOT / "modules/rolloff/readouts.s"))

    def text(entry, value):
        r.uc.mem_write(BUF, b"\xaa" * 16)
        r.call(entry, BUF, value, 0)
        raw = bytes(r.uc.mem_read(BUF, 16))
        s = raw.split(b"\0")[0].decode()
        if len(s) > 5 or any(b != 0xaa for b in raw[8:]):
            die(f"{entry}({value}) wrote {raw!r}: over five characters or past the buffer")
        return s

    def hz(k):
        f = REF.corner_hz(k)
        return f"{f:.1f}" if f < 99.95 else f"{f:.0f}" if f < 999.5 else f"{f / 1000:.2f}k" if f < 9995 else f"{f / 1000:.1f}k"

    def db(v):
        return "FULL" if v is None else "0" if v == 0 else "<.01" if v < 0.005 else f"{v:.2f}" if v < 9.995 else f"{v:.1f}"

    r.state()
    laws = {"ro_fmt_hp": lambda k: hz(k) if k else "OFF", "ro_fmt_lp": lambda k: hz(k) if k < 127 else "OFF",
            "ro_fmt_dep": lambda k: db(REF.depth_db(k))}
    for entry, law in laws.items():
        bad = [(k, text(entry, k), law(k)) for k in range(128) if text(entry, k) != law(k)]
        check(f"{entry}: all 128 values", not bad, f"first wrong {bad[0]}" if bad else
              " ".join(text(entry, k) for k in (0, 7, 26, 63, 100, 127)))
    for track, page, off, link in where:
        r.state(track=track, page=page, lane=lanes(track, off, link))
        want = [("OFF" if k == 127 else f"{math.floor(k * 10 / 12 + 0.5) / 10:.1f}" if link else hz(k)) for k in range(128)]
        got = [text("ro_fmt_lp", k) for k in range(128)]
        name = bytes(r.uc.mem_read(CLONE + 0x16, 6)).rstrip(b"\0").decode()
        check(f"ro_fmt_lp: track {track + 1} {'FX1' if page == 3 else 'FX2'} LINK {link} prints "
              f"{'octaves' if link else 'Hz'} and names the knob {'WDTH' if link else 'LP'}",
              got == want and name == ("WDTH" if link else "LP"),
              next((f"{k}: {g} for {w}" for k, (g, w) in enumerate(zip(got, want)) if g != w), name))

    for v, word, want in ((1, "ON", "WDTH"), (0, "OFF", "LP")):
        got = text("ro_fmt_link", v), bytes(r.uc.mem_read(CLONE + 0x16, 6)).rstrip(b"\0").decode()
        check(f"ro_fmt_link({v}): prints {word}, names the LP knob {want}", got == (word, want), str(got))

    if FAILS:
        die(f"{FAILS} check(s) failed")
    print("verify_rolloff_knobs: OK")


if __name__ == "__main__":
    main()
