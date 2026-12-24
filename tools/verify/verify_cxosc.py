#!/usr/bin/env python3
"""CX OSC gates under Unicorn: voice knobs + routing + page widgets.

1. Voice: FOLD / FDBK / RATO / DEC / MIX / SYMM move the output; FINE
   (PLAYBACK D / RATE) shifts pitch; extremes stay bounded.
2. Routing: S_FB ← SETUP E; sy_cxparm FOLD←RTRG SYMM←SETUP D; MIX←RTIM;
   page names FINE/FOLD/MIX; SETUP DEC decay icon.
3. AMP 2.20: DSP-record ATK shapes attack via `po_amp_snap`.

ColdFire, not dsp_host. Instruction counts are diagnostics, not hardware cycles.

    python3 tools/verify/verify_cxosc.py          # after make bus REMIX=cxosc
    make check REMIX=cxosc                        # Gate on the module
"""
from __future__ import annotations

import math
import pathlib
import struct
import subprocess
import sys

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
from unicorn.m68k_const import (
    UC_CPU_M68K_CFV4E,
    UC_M68K_REG_A0,
    UC_M68K_REG_A2,
    UC_M68K_REG_A3,
    UC_M68K_REG_A4,
    UC_M68K_REG_A7,
    UC_M68K_REG_D0,
    UC_M68K_REG_D2,
    UC_M68K_REG_D3,
    UC_M68K_REG_PC,
    UC_M68K_REG_SR,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "out/platform/runtime"
OS_BIN = ROOT / "out/raw/section_3_MAIN_OS.bin"

# Addresses from modules/cxosc/poly.s
VOICE_BASE, VOICE_STRIDE = 0x800049D8, 0xA8
CURSOR_AT, FP_PTR_AT, RS_PTR_AT = 0x80001C80, 0x800062A8, 0x800062A4
PART_PTR_AT, PART_IDX_AT = 0x46C82456, 0x100B14CF
NIBBLE, PING_AT = 0x46104D0C, 0x800000E0
STOCK_RENDER, PITCH_TAB = 0x40004008, 0x400AA294
KEYS_AT, GLIDE_AT = 0x400D2CB0, 0x100B14ED
MACH_OFF, SIG_OFF = 0x8EDA2, 0x8EDBC
CURVALS = 0x80000810
DSP_REC = 0x80000110

BANK = 0x42000000
HEADER = 0x80010000
FP_REC = 0x80011000
RS_REC = 0x80012000
STOP, STACK = 0x10000, 0x20000

Q14_PEAK = 0x4000
RAIL = 0x7FFFF0  # top-24 sample near full scale
FB_SCALE = 2064  # poly.s: 1.0 cycle / 127 * 2^16
def die(msg):
    print(f"  [FAIL] verify_cxosc: {msg}", file=sys.stderr)
    sys.exit(1)


def check(label, ok, detail=""):
    if not ok:
        die(f"{label}" + (f" ({detail})" if detail else ""))
    print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))


def map_page(uc, addr, size=0x1000):
    base = addr & ~0xFFF
    end = (addr + size + 0xFFF) & ~0xFFF
    try:
        uc.mem_map(base, end - base)
    except Exception:
        pass


def map_range(uc, addr, size):
    base = addr & ~0xFFF
    end = (addr + size + 0xFFF) & ~0xFFF
    cur = base
    while cur < end:
        try:
            uc.mem_map(cur, 0x1000)
        except Exception:
            pass
        cur += 0x1000


def load_runtime():
    if not (RUNTIME / "runtime.bin").is_file():
        print("  [SKIP] verify_cxosc: no out/platform/runtime (build the remix first)")
        return None
    if not OS_BIN.is_file():
        print("  [SKIP] verify_cxosc: no stock MAIN OS (make os && make recon)")
        return None
    nm = subprocess.check_output(["m68k-elf-nm", str(RUNTIME / "runtime.elf")], text=True)
    symbols = {f[2]: int(f[0], 16) for f in (line.split() for line in nm.splitlines()) if len(f) == 3}
    if "sy_render" not in symbols:
        die("sy_render missing from runtime.elf")
    headers = subprocess.check_output(
        ["m68k-elf-objdump", "-h", str(RUNTIME / "runtime.elf")], text=True
    )
    base = int(
        next(
            line.split()[3]
            for line in headers.splitlines()
            if len(line.split()) > 3 and line.split()[1] == ".text"
        ),
        16,
    )
    data = (RUNTIME / "runtime.bin").read_bytes()
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    mapped = base & ~4095
    uc.mem_map(mapped, (base - mapped + len(data) + 4095) & ~4095)
    uc.mem_write(base, data)

    # Stock ROM: pitch table + stub STOCK_RENDER (rts) + KEYS_AT page
    os_bytes = OS_BIN.read_bytes()
    map_range(uc, 0x40000000, 0x100000)
    uc.mem_write(0x40000000, os_bytes[:0x100000])
    uc.mem_write(STOCK_RENDER, bytes.fromhex("4e75"))  # rts
    # Unicorn's ColdFire EMAC path faults on stock po_rate (macl). Stub it:
    # always C4_INC — pitch is fixed; FOLD/SYMM/RATO/DEC still run in sy_loop.
    if "po_rate" in symbols:
        # move.l #25480119,%d0; rts  (C4_INC — Unicorn EMAC faults on the real curve)
        uc.mem_write(symbols["po_rate"], bytes.fromhex("203c0184cbb74e75"))

    map_range(uc, 0x10000, 0x20000)
    map_range(uc, 0x10000000, 0x200000)  # PART_SHADOW (0x1001614e) + nearby battery RAM
    map_range(uc, 0x100B0000, 0x2000)
    map_range(uc, 0x42000000, 0xA0000)  # Part blob through SIG_OFF (~0x8edbc) + stride
    map_range(uc, 0x46000000, 0x2000)
    map_range(uc, 0x46104000, 0x2000)
    map_range(uc, 0x46C82000, 0x2000)
    map_range(uc, 0x80000000, 0x20000)

    def on_unmap(uc_, access, address, size, value, data):
        print(f"  [FAIL] unmapped access {access} @ {address:#x} size {size}", file=sys.stderr)
        return False

    uc.hook_add(UC_HOOK_MEM_UNMAPPED, on_unmap)
    uc.reg_write(UC_M68K_REG_SR, 0x2000)
    return uc, symbols, base


def plant_part(uc, track=0):
    """FLEX + signature CX\\x01 on `track` in part 0."""
    uc.mem_write(PART_PTR_AT, struct.pack(">I", BANK))
    uc.mem_write(PART_IDX_AT, b"\x00")
    uc.mem_write(BANK + MACH_OFF + track, b"\x01")  # FLEX
    uc.mem_write(BANK + SIG_OFF + 30 * track, b"CX\x01")


def plant_fp(uc, ptch=64, rato=32, indx=40, fine=64, fold=0, mix=0,
             dec=127, symm=64, fdbk=40, cmor=0, mmor=0, pwm=64, track=0):
    """PLAYBACK: PTCH RATO INDX FINE FOLD MIX; SETUP: CMOR MMOR DEC SYMM FDBK PWM."""
    words = [ptch, rato, indx, fine, fold, mix]
    blob = b"".join(struct.pack(">H", (v & 0xFF) << 8) for v in words)
    uc.mem_write(FP_REC, blob + bytes(64))
    uc.mem_write(FP_PTR_AT, struct.pack(">I", FP_REC))
    uc.mem_write(RS_REC, bytes(64))
    uc.mem_write(RS_PTR_AT, struct.pack(">I", RS_REC))
    lane = CURVALS + 72 * track + 32  # CV_SETUP
    uc.mem_write(lane, bytes([
        cmor & 0xFF, mmor & 0xFF, dec & 0xFF, symm & 0xFF, fdbk & 0xFF, pwm & 0xFF,
    ]))


def plant_amp(uc, track=0, atk=0, hold=127, rel=64, dsp_atk=None, dsp_hold=None, dsp_rel=None):
    """Live-lane AMP bytes + optional DSP voice-record halfwords (value << 8).

    Tim 2.20: scenes/LFOs write the DSP record; po_amp_snap reads it before
    sy_ison overrides. Re-plant the DSP halfwords every frame in the harness
    (no frame builder). Defaults: DSP mirrors the live lane.
    """
    lane = CURVALS + 72 * track
    uc.mem_write(lane + 12, bytes([atk & 0xFF, hold & 0xFF, rel & 0xFF]))
    uc.mem_write(PING_AT, b"\x00")
    da = atk if dsp_atk is None else dsp_atk
    dh = hold if dsp_hold is None else dsp_hold
    dr = rel if dsp_rel is None else dsp_rel
    # ping 0, track t: DSP_REC + 64*t; halfwords 0/1/2 = ATK/HOLD/REL
    base = DSP_REC + 64 * track
    uc.mem_write(
        base,
        struct.pack(
            ">HHH",
            (da & 0xFF) << 8,
            (dh & 0xFF) << 8,
            (dr & 0xFF) << 8,
        ),
    )


def plant_voice(uc, track=0, active=True, **amp):
    uc.mem_write(VOICE_BASE + VOICE_STRIDE * track, b"\xff" if active else b"\x00")
    plant_amp(uc, track, **amp)


def render_frames(uc, symbols, knobs, frames=64, track=0, amp=None, state_probe=None):
    """Cold-start then run `frames` second-calls; return interleaved L samples (signed 24)."""
    amp = dict(amp or {})
    plant_part(uc, track)
    plant_fp(uc, track=track, **knobs)
    plant_voice(uc, track, True, **amp)
    uc.mem_write(HEADER, bytes(16 + 16 * 8 * 2))  # header + stereo pairs
    uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER))
    uc.mem_write(GLIDE_AT, b"\x00")
    uc.mem_write(KEYS_AT + track, b"\x00")
    # Start bit on the second-call path
    uc.mem_write(NIBBLE + track, bytes([0x10]))

    samples = []
    insn = [0]

    def count(_uc, _a, _s, _d):
        insn[0] += 1

    hook = uc.hook_add(UC_HOOK_CODE, count)
    sy = symbols["sy_render"]

    def call_render(start, end):
        # Frame builder stand-in: effective AMP in the DSP record before snap.
        plant_amp(uc, track, **amp)
        uc.reg_write(UC_M68K_REG_A7, STACK)
        # sy_render frame: return, then d2-d7/a2-a6 park is inside the routine;
        # ABI args after the 48-byte frame: track, ping, start, end at 52..64
        # Call convention here: push args then jsr — mirror verify_analog_bassdrum_cf
        # which puts stop + args on stack and starts at symbol (callee sees args at 4(sp)+).
        # sy_render does lea -48(sp) then movem, so args land at 52(sp)=track when
        # called with (track, ping, start, end) above the return address.
        uc.mem_write(
            STACK,
            struct.pack(">IIIII", STOP, track, 0, start, end),
        )
        insn[0] = 0
        try:
            uc.emu_start(sy, STOP, count=500_000)
        except Exception as e:
            pc = uc.reg_read(UC_M68K_REG_PC)
            die(f"sy_render fault at pc={pc:#x}: {e}")
        if uc.reg_read(UC_M68K_REG_PC) != STOP:
            die(f"sy_render did not return (pc={uc.reg_read(UC_M68K_REG_PC):#x})")
        return insn[0]

    # Frame 0: cold start (end==16, start bit set)
    cost0 = call_render(0, 16)
    if state_probe is not None:
        state_probe(uc, 0)
    uc.mem_write(NIBBLE + track, bytes([0x00]))  # no further starts

    costs = [cost0]
    for frame in range(1, frames + 1):
        uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER))
        uc.mem_write(HEADER, bytes(16 + 16 * 8))
        costs.append(call_render(0, 16))
        if state_probe is not None:
            state_probe(uc, frame)
        # 16 stereo pairs at HEADER+16; take L (every other long)
        raw = bytes(uc.mem_read(HEADER + 16, 16 * 8))
        for i in range(16):
            word = struct.unpack_from(">I", raw, i * 8)[0]
            # sample << 16 in the long; top 24 bits are the DSP word
            s24 = word >> 8
            if s24 >= 0x800000:
                s24 -= 0x1000000
            samples.append(s24)

    uc.hook_del(hook)
    return samples, costs


def render_one_call(uc, symbols, start, end, track=0, trig=False):
    uc.mem_write(NIBBLE + track, bytes([0x10 if trig else 0]))
    uc.reg_write(UC_M68K_REG_A7, STACK)
    uc.mem_write(STACK, struct.pack(">IIIII", STOP, track, 0, start, end))
    try:
        uc.emu_start(symbols["sy_render"], STOP, count=500_000)
    except Exception as e:
        die(f"FOLD split-frame render fault: {e}")
    if uc.reg_read(UC_M68K_REG_PC) != STOP:
        die("FOLD split-frame render did not return")


def read_frame_headers(uc):
    """Read the one or two source headers emitted for a simulated frame."""
    samples = []
    pos = HEADER
    limit = HEADER + 0x1000
    while pos + 16 <= limit:
        count = struct.unpack(">I", bytes(uc.mem_read(pos, 4)))[0]
        if count == 0 or count > 16 or pos + 16 + count * 8 > limit:
            break
        raw = bytes(uc.mem_read(pos + 16, count * 8))
        for i in range(count):
            word = struct.unpack_from(">I", raw, i * 8)[0] >> 8
            samples.append(word - 0x1000000 if word >= 0x800000 else word)
        pos += 16 + count * 8
    return samples


def render_dynamic_fold(uc, symbols, with_trigs):
    """Ramp FOLD at DEC=INF, optionally using frame-aligned sequencer trigs."""
    if "sy_state" in symbols:
        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
    knobs = dict(ptch=64, rato=32, indx=48, fine=64, fold=0, mix=0,
                 dec=127, symm=64, fdbk=40)
    amp = dict(atk=0, hold=127, rel=64)
    render_frames(uc, symbols, knobs, frames=64, amp=amp)
    if "sy_state" in symbols:
        gain = struct.unpack(">I", bytes(uc.mem_read(symbols["sy_state"] + 24, 4)))[0]
        if gain != 32768:
            die(f"FOLD ramp probe did not reach AMP sustain: gain={gain}")
    output = []
    states = []
    trig_frames = {3, 7, 11, 15}
    for frame in range(16):
        knobs["fold"] = min(127, frame * 8)
        plant_part(uc)
        plant_fp(uc, **knobs)
        # Mirror the DSP record's low-byte interpolation fraction used by
        # LFO/scene modulation; a hand knob alone leaves these bits at zero.
        fold_fraction = (frame * 53) & 0xFF
        uc.mem_write(FP_REC + 8, struct.pack(">H", (knobs["fold"] << 8) | fold_fraction))
        plant_voice(uc, 0, True, **amp)
        trig = with_trigs and frame in trig_frames
        uc.mem_write(HEADER, bytes(16 + 16 * 8))
        uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER))
        render_one_call(uc, symbols, 0, 16, trig=trig)
        samples = read_frame_headers(uc)
        if len(samples) != 16:
            die(f"FOLD ramp frame {frame} produced {len(samples)} samples, wanted 16")
        output.extend(samples)
        state = symbols["sy_state"]
        states.append((
            struct.unpack(">I", bytes(uc.mem_read(state + 0, 4)))[0],
            struct.unpack(">I", bytes(uc.mem_read(state + 4, 4)))[0],
            struct.unpack(">I", bytes(uc.mem_read(state + 8, 4)))[0],
            struct.unpack(">I", bytes(uc.mem_read(state + 20, 4)))[0],
            struct.unpack(">I", bytes(uc.mem_read(state + 24, 4)))[0],
            struct.unpack(">H", bytes(uc.mem_read(state + 38, 2)))[0],
            struct.unpack(">I", bytes(uc.mem_read(state + 32, 4)))[0],
            struct.unpack(">I", bytes(uc.mem_read(symbols["sy_foldq"], 4)))[0],
        ))
    return output, states


def fold_subraw_converges(uc, symbols):
    """Prove the Q18 FOLD smoother moves through the old Q8 dead zone."""
    knobs = dict(ptch=64, rato=32, indx=48, fine=64, fold=100, mix=0,
                 dec=127, symm=64, fdbk=40)
    amp = dict(atk=0, hold=127, rel=64)
    render_frames(uc, symbols, knobs, frames=64, amp=amp)
    target = 100 << 18
    start = target - (3 << 18)  # three panel units: old Q8 /1024 slew froze here
    uc.mem_write(symbols["sy_foldq"], struct.pack(">I", start))
    plant_part(uc)
    plant_fp(uc, **knobs)
    plant_voice(uc, 0, True, **amp)
    uc.mem_write(FP_REC + 8, struct.pack(">H", 100 << 8))
    uc.mem_write(HEADER, bytes(16 + 16 * 8))
    uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER))
    render_one_call(uc, symbols, 0, 16, trig=False)
    after = struct.unpack(">I", bytes(uc.mem_read(symbols["sy_foldq"], 4)))[0]
    return start, target, after


def rms(xs):
    return math.sqrt(sum(x * x for x in xs) / max(len(xs), 1))


def check_sample_start(uc, symbols):
    """A split START back on FLEX must leave one intact call for stock."""
    # SAWWW, when installed, follows the three renderers under test.
    target = symbols.get("sw_render", STOCK_RENDER)
    # A previously latched OCTA303 reads DMA timer 3 on full render entry.
    map_range(uc, 0xFC07C000, 4096)
    machines = {name: dorm for name, dorm in (("o3_state", 496), ("wc_state", 508))
                if name in symbols}
    for track in (0, 7):
        for previous in [None, *machines]:
            plant_part(uc, track)
            uc.mem_write(BANK + SIG_OFF + 30 * track, bytes(3))
            plant_fp(uc, ptch=81, track=track)
            uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER))
            uc.mem_write(NIBBLE + track, b"\x10")
            uc.mem_write(GLIDE_AT, b"\x7f")
            uc.mem_write(KEYS_AT + track, b"\x42")
            state = symbols["sy_state"] + 128 * track
            uc.mem_write(state + 36, b"\x01")  # S_ON
            for name, dorm in machines.items():
                for offset in (0, dorm):  # latch and dormancy
                    uc.mem_write(symbols[name] + 512 * track + offset, struct.pack(">I", int(previous == name)))
            args = struct.pack(">5I", STOP, track, 0, 3, 16)
            uc.mem_write(STACK, args)
            uc.reg_write(UC_M68K_REG_A7, STACK)
            uc.emu_start(symbols["sy_render"], target, count=2000)
            assert uc.reg_read(UC_M68K_REG_PC) == target, (track, previous)
            assert uc.reg_read(UC_M68K_REG_A7) == STACK and uc.mem_read(STACK, len(args)) == args
            assert uc.mem_read(state + 36, 1) == bytes(1)
            assert uc.mem_read(state + 40, 4) == struct.pack(">I", 81 << 20)  # PTCH in Q12
            assert uc.mem_read(KEYS_AT + track, 1) == bytes(1)
            for name, dorm in machines.items():
                for offset in (0, dorm):
                    assert uc.mem_read(symbols[name] + 512 * track + offset, 4) == bytes(4)

        # Once the sample is running, both render calls pass the original
        # stack through. Only the last call applies the new pitch.
        uc.mem_write(NIBBLE + track, bytes(1))
        uc.mem_write(GLIDE_AT, bytes(1))
        plant_fp(uc, ptch=78, track=track)
        for start, end, pitch in ((0, 3, 81), (3, 16, 78)):
            args = struct.pack(">5I", STOP, track, 0, start, end)
            uc.mem_write(STACK, args)
            uc.reg_write(UC_M68K_REG_A7, STACK)
            uc.emu_start(symbols["sy_render"], target, count=2000)
            assert uc.reg_read(UC_M68K_REG_PC) == target, (track, start, end)
            assert uc.reg_read(UC_M68K_REG_A7) == STACK and uc.mem_read(STACK, len(args)) == args
            assert uc.mem_read(state + 40, 4) == struct.pack(">I", pitch << 20)
    print("  [PASS] FLEX START and continued playback through the render chain")


def main():
    loaded = load_runtime()
    if loaded is None:
        return 0
    uc, symbols, _base = loaded

    limit = uc.mem_read(symbols["ml_limits"], 1)[0]
    limit_msg = bytes(uc.mem_read(symbols["ml_msg_fm"], 13)).split(b"\0", 1)[0]
    check("CX OSC selection limit is six",
          limit == 6 and limit_msg == b"MACHINE LIMIT",
          f"limit={limit}, message={limit_msg!r}")

    # The first source call already used the rewritten START nibble. The
    # supplier detour must reload that byte for the second call too.
    stock_resume = 0x4000D51C
    stop = 0x4000D522
    rom_base = 0x40000400
    uc.mem_write(stock_resume, OS_BIN.read_bytes()[stock_resume - rom_base:stop - rom_base])
    plant_part(uc)
    uc.mem_write(NIBBLE, b"\x30")
    uc.mem_write(RS_REC, struct.pack(">I", STOCK_RENDER))
    uc.reg_write(UC_M68K_REG_A2, NIBBLE)
    uc.reg_write(UC_M68K_REG_A3, HEADER)
    uc.reg_write(UC_M68K_REG_A4, RS_REC)
    uc.reg_write(UC_M68K_REG_A7, STACK)
    uc.reg_write(UC_M68K_REG_D0, 10)  # stale subframe offset before the detour
    uc.reg_write(UC_M68K_REG_D3, 0)
    uc.emu_start(symbols["po_fmsource"], stop, count=500)
    offset = uc.reg_read(UC_M68K_REG_D2)
    check("CX source supplier reloads the adjusted START offset",
          uc.reg_read(UC_M68K_REG_PC) == stop and offset == 0,
          f"second render starts at sample {offset}, expected 0")

    # PLAYBACK: E=FOLD icon, F=plain MIX; names FINE/FOLD/MIX.
    for sym in ("pg_wids_b", "pg_wid_plain", "pg_wid_fold", "pg_names"):
        if sym not in symbols:
            die(f"{sym} missing from runtime.elf")
    w4, w5 = struct.unpack(">II", uc.mem_read(symbols["pg_wids_b"], 8))
    check("PLAYBACK E widget = FOLD icon", w4 == symbols["pg_wid_fold"], f"{w4:#x}")
    check("PLAYBACK F widget = plain MIX dial", w5 == symbols["pg_wid_plain"], f"{w5:#x}")
    names = bytes(uc.mem_read(symbols["pg_names"], 30))
    check("page names include FINE", b"FINE" in names, names[:24].decode("ascii", "replace"))
    check("page names include FOLD", b"FOLD" in names, names[:24].decode("ascii", "replace"))
    check("page names include MIX", b"MIX" in names, names[:24].decode("ascii", "replace"))

    # SETUP: CMOR MMOR DEC SYMM FDBK PWM; nibbles C/D/E/F=1; DEC decay widget.
    if "po_setup_cx" in symbols:
        flex_p, flex_len, setup_buf = 0x400D31AE, 0x192, 0x80013000
        map_range(uc, setup_buf, 0x200)
        uc.mem_write(setup_buf, bytes(uc.mem_read(flex_p, flex_len)))
        uc.reg_write(UC_M68K_REG_A7, STACK)
        uc.mem_write(STACK, struct.pack(">I", STOP))
        uc.reg_write(UC_M68K_REG_A0, setup_buf)
        try:
            uc.emu_start(symbols["po_setup_cx"], STOP, count=50_000)
        except Exception as e:
            die(f"po_setup_cx fault: {e}")
        n18a = struct.unpack(">I", bytes(uc.mem_read(setup_buf + 0x18A, 4)))[0]
        check(
            "SETUP nibbles: C/D/E/F=1",
            (n18a & 0xFFFF) == 0x1111,
            f"0x18a low={n18a & 0xFFFF:#06x} (want 0x1111)",
        )
        car_nm = bytes(uc.mem_read(setup_buf + 0x3A, 4))
        mod_nm = bytes(uc.mem_read(setup_buf + 0x40, 4))
        dec_nm = bytes(uc.mem_read(setup_buf + 0x46, 4))
        symm_nm = bytes(uc.mem_read(setup_buf + 0x4C, 4))
        fdbk_nm = bytes(uc.mem_read(setup_buf + 0x52, 4))
        pwm_nm = bytes(uc.mem_read(setup_buf + 0x58, 6))
        check("SETUP A named CAR", car_nm.rstrip(b"\0") == b"CAR", car_nm)
        check("SETUP B named MOD", mod_nm.rstrip(b"\0") == b"MOD", mod_nm)
        check("SETUP C named DEC", dec_nm.rstrip(b"\0") == b"DEC", dec_nm)
        check("SETUP D named SYMM", symm_nm == b"SYMM", symm_nm)
        check("SETUP E named FDBK", fdbk_nm == b"FDBK", fdbk_nm)
        check("SETUP F named PWM", pwm_nm.rstrip(b"\0") == b"PWM", pwm_nm)
        if "pg_wid_decay" in symbols:
            w_dec = struct.unpack(">I", bytes(uc.mem_read(setup_buf + 0xFA + 32, 4)))[0]
            check("SETUP DEC widget = decay icon", w_dec == symbols["pg_wid_decay"], f"{w_dec:#x}")
        if "pg_wid_morph" in symbols:
            w_cmor = struct.unpack(">I", bytes(uc.mem_read(setup_buf + 0xFA + 24, 4)))[0]
            w_mmor = struct.unpack(">I", bytes(uc.mem_read(setup_buf + 0xFA + 28, 4)))[0]
            check("SETUP CAR widget = morph icon", w_cmor == symbols["pg_wid_morph"], f"{w_cmor:#x}")
            check("SETUP MOD widget = morph icon", w_mmor == symbols["pg_wid_morph"], f"{w_mmor:#x}")
        if "pg_fmt_ptch" in symbols:
            fmt_w = struct.unpack(">I", bytes(uc.mem_read(setup_buf + 0xCA + 44, 4)))[0]
            check("SETUP PWM formatter = bipolar signed", fmt_w == symbols["pg_fmt_ptch"], f"{fmt_w:#x}")

    base = dict(ptch=64, rato=32, indx=48, fine=64, fold=0, mix=0, dec=127, symm=64, fdbk=40)
    variants = {
        "base": base,
        "fold": {**base, "fold": 96},
        "fdbk": {**base, "fold": 96, "fdbk": 100},
        "symm": {**base, "fold": 96, "symm": 20},
        "mix": {**base, "fold": 64, "mix": 96, "indx": 0},
        "fine": {**base, "fine": 96},
        "rato": {**base, "rato": 96},
        "dec": {**base, "dec": 32},
        "rails": {**base, "fold": 127, "fdbk": 127, "mix": 127, "indx": 127},
    }

    outs = {}
    costs = {}
    for name, knobs in variants.items():
        # Fresh sy_state: zero the BSS-ish records by re-loading is heavy;
        # clear sy_state via symbol if present.
        if "sy_state" in symbols:
            uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        samples, frame_costs = render_frames(uc, symbols, knobs, frames=48)
        outs[name] = samples
        costs[name] = frame_costs
        peak = max(abs(x) for x in samples) if samples else 0
        check(f"{name}: produces audio", peak > 100, f"peak={peak}")

    # Each knob must change the waveform vs the baseline it shares.
    def differ(a, b, label, min_frac=0.02):
        n = min(len(a), len(b))
        diff = sum(1 for i in range(n) if a[i] != b[i]) / max(n, 1)
        check(label, diff >= min_frac, f"{diff * 100:.1f}% samples differ")

    differ(outs["base"], outs["fold"], "FOLD changes the output")
    differ(outs["fold"], outs["fdbk"], "FDBK (SETUP E) changes the output")
    differ(outs["fold"], outs["symm"], "SYMM (SETUP D) changes the output")
    differ(outs["base"], outs["mix"], "MIX changes the output")
    if outs["base"] != outs["fine"]:
        differ(outs["base"], outs["fine"], "FINE (PLAYBACK D) changes the pitch/output")
    else:
        print("  [INFO] FINE: no audio delta under stubbed po_rate (unexpected with RATE FINE)")
    differ(outs["base"], outs["rato"], "RATO changes the output")
    differ(outs["base"], outs["dec"], "DEC (not HOLD) changes the output")

    # INDX must phase-modulate every carrier shape. The saw morph must use
    # the FM-modulated carrier phase, or INDX has no effect on saw and square.
    for label, cmor in (("sine", 0), ("saw", 64), ("square", 127)):
        index_outputs = []
        for indx in (0, 96):
            if "sy_state" in symbols:
                uc.mem_write(symbols["sy_state"], bytes(128 * 8))
            audio, _ = render_frames(
                uc, symbols,
                {**base, "indx": indx, "cmor": cmor, "mmor": 0,
                 "mix": 0, "fold": 0, "fdbk": 0, "pwm": 64},
                frames=32,
            )
            index_outputs.append(audio)
        differ(index_outputs[0], index_outputs[1], f"INDX changes {label} carrier")

    # PWM must change audio at sine (CMOR 0) and saw (CMOR 64), not only square.
    for label, cmor in (("sine", 0), ("saw", 64), ("square", 127)):
        if "sy_state" in symbols:
            uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        mid, _ = render_frames(
            uc, symbols, {**base, "cmor": cmor, "pwm": 64, "fold": 0, "indx": 0}, frames=32
        )
        if "sy_state" in symbols:
            uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        lean, _ = render_frames(
            uc, symbols, {**base, "cmor": cmor, "pwm": 16, "fold": 0, "indx": 0}, frames=32
        )
        differ(mid, lean, f"PWM changes output at CMOR={cmor} ({label})")

    # At MIX 0 and neutral PWM, CAR square must be driven by carrier phase,
    # independent of modulator phase. A mistaken φm read can nearly cancel it.
    square_knobs = {**base, "cmor": 127, "mix": 0, "pwm": 64,
                    "fold": 0, "indx": 0, "fdbk": 0}
    for ptch, label in ((64, "C4"), (52, "C3")):
        if "sy_state" in symbols:
            uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        square, _ = render_frames(uc, symbols, {**square_knobs, "ptch": ptch}, frames=32)
        check(f"CAR square MIX 0 sounds at {label}", rms(square) > 4000,
              f"rms={rms(square):.1f}")

    # MIX 127 solos the heard MMOR morph (not the clean FDBK sine).
    for label, mmor in (("sine", 0), ("saw", 64), ("square", 127)):
        if "sy_state" in symbols:
            uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        pure, _ = render_frames(
            uc,
            symbols,
            {**base, "mix": 127, "indx": 0, "fold": 0, "cmor": 0, "mmor": mmor},
            frames=32,
        )
        if label == "sine":
            mix_sine = pure
            continue
        differ(mix_sine, pure, f"MIX=127 hears MMOR={mmor} ({label})")

    # Prove knob → engine maps.
    if "sy_state" in symbols and "sy_cxparm" in symbols and "sy_cxmix" in symbols:
        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        uc.mem_write(symbols["sy_cxmix"], bytes(8))
        render_frames(
            uc, symbols, {**base, "fold": 96, "symm": 30, "fdbk": 100, "mix": 55}, frames=4
        )
        sfb = struct.unpack(">I", bytes(uc.mem_read(symbols["sy_state"] + 28, 4)))[0]
        # byte→word (<<8) then * SCALE >> 8 == raw * SCALE (Tim RTRG path)
        want_fb = FB_SCALE * 100
        check("S_FB tracks SETUP E / FDBK", sfb == want_fb, f"got {sfb} want {want_fb}")
        cx = bytes(uc.mem_read(symbols["sy_cxparm"], 4))
        check("sy_cxparm FOLD from RTRG", cx[0] == 96, cx.hex())
        check("sy_cxparm SYMM from SETUP D", cx[1] == 30, cx.hex())
        mix_b = uc.mem_read(symbols["sy_cxmix"], 1)[0]
        check("sy_cxmix tracks PLAYBACK F / RTIM", mix_b == 55, f"mix={mix_b}")

    # Boundedness at full FOLD/FDBK/DEC HOLD: count samples at both rails.
    rails = outs["rails"]
    pos = sum(1 for x in rails if x >= RAIL)
    neg = sum(1 for x in rails if x <= -RAIL - 1)
    frac = (pos + neg) / max(len(rails), 1)
    peak = max(abs(x) for x in rails)
    check(
        "FOLD=FDBK=MIX=127 stays bounded (not stuck on the rails)",
        frac < 0.25 and peak <= 0x7FFFFF,
        f"rail {frac * 100:.2f}% ({pos}+/{neg}-), peak={peak:#x}",
    )
    # Non-silent at the extreme
    check("extreme settings still sound", rms(rails) > 100, f"rms={rms(rails):.1f}")

    # Tim 2.20 AMP path: live lane ATK stays 0; DSP record carries the effective ATK.
    # A slow DSP ATK must change early frames vs a fast DSP ATK (snap, not CURVALS).
    if "sy_state" in symbols:
        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
    if "po_amp" in symbols:
        uc.mem_write(symbols["po_amp"], bytes(8 * 4))
    fast, _ = render_frames(
        uc,
        symbols,
        base,
        frames=24,
        amp=dict(atk=0, hold=127, rel=64, dsp_atk=0),
    )
    if "sy_state" in symbols:
        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
    if "po_amp" in symbols:
        uc.mem_write(symbols["po_amp"], bytes(8 * 4))
    slow, _ = render_frames(
        uc,
        symbols,
        base,
        frames=24,
        amp=dict(atk=0, hold=127, rel=64, dsp_atk=100),
    )
    early = 16 * 8  # first ~8 steady frames after cold start
    differ(fast[:early], slow[:early], "DSP-record ATK (2.20 snap) shapes the attack", min_frac=0.05)
    if "po_amp" in symbols:
        # After the last slow frame, snap kept DSP ATK=100 in po_amp[0]
        snap = bytes(uc.mem_read(symbols["po_amp"], 4))
        check("po_amp snapshot holds DSP ATK", snap[0] == 100, f"po_amp={snap.hex()}")

    # DEC holds the full index through the cold trig frame, then begins its
    # decay. A warm retrigger preserves the running envelope rather than
    # resetting it to full and creating a timbral bloom.
    if "sy_state" in symbols:
        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        cold_env = []

        def probe_cold(machine, frame):
            env = struct.unpack(">I", machine.mem_read(symbols["sy_state"] + 8, 4))[0]
            ieff = struct.unpack(">I", machine.mem_read(symbols["sy_state"] + 20, 4))[0]
            gain = struct.unpack(">I", machine.mem_read(symbols["sy_state"] + 24, 4))[0]
            gain_prev = struct.unpack(">H", machine.mem_read(symbols["sy_state"] + 38, 2))[0]
            cold_env.append((frame, env, ieff, gain, gain_prev))

        render_frames(
            uc, symbols, {**base, "indx": 100, "dec": 0}, frames=1,
            amp=dict(atk=0, hold=127, rel=64), state_probe=probe_cold,
        )
        full_index = 100 * 2628
        check("DEC starts at full index on the trig frame",
              cold_env[0][1] == 0x01000000 and cold_env[0][2] == full_index,
              f"env={cold_env[0][1]:#x}, ieff={cold_env[0][2]}")
        check("AMP ATK 0 keeps its short click-controlled onset",
              0 < cold_env[0][3] < 32768 and cold_env[0][4] == cold_env[0][3],
              f"gain after first frame={cold_env[0][3]}, last-sample gain={cold_env[0][4]}")
        check("DEC begins after the trig frame",
              cold_env[1][1] == 0 and cold_env[1][2] == 0,
              f"frame0={cold_env[0][1]:#x}/{cold_env[0][2]}, frame1={cold_env[1][1]:#x}/{cold_env[1][2]}")

        # A cold saw starts at its zero crossing; the move toward square starts
        # on a stable pulse plateau. Confirm phase selection survives the first
        # rendered frame, while the index itself is already at full strength.
        for mmor in (0, 64, 127):
            uc.mem_write(symbols["sy_state"], bytes(128 * 8))
            start_shape = {}

            def probe_shape(machine, frame):
                if frame == 0:
                    state = symbols["sy_state"]
                    start_shape["phase"] = struct.unpack(
                        ">I", machine.mem_read(state + 4, 4)
                    )[0]
                    start_shape["increment"] = struct.unpack(
                        ">I", machine.mem_read(state + 16, 4)
                    )[0]
                    start_shape["index"] = struct.unpack(
                        ">I", machine.mem_read(state + 20, 4)
                    )[0]

            render_frames(
                uc, symbols,
                {**base, "indx": 100, "dec": 127, "fdbk": 0, "mmor": mmor},
                frames=0, amp=dict(atk=0, hold=127, rel=64), state_probe=probe_shape,
            )
            phase0 = (mmor << 25) if mmor <= 64 else (
                0x80000000 - (mmor - 64) * 34087042
            ) & 0xFFFFFFFF
            phase_end = (phase0 + 16 * start_shape["increment"]) & 0xFFFFFFFF
            check(f"MOD {mmor} starts from its phase-aligned point",
                  start_shape["phase"] == phase_end,
                  f"phase={start_shape['phase']:#x}, expected={phase_end:#x}")
            check(f"MOD {mmor} does not ramp the index on startup",
                  start_shape["index"] == full_index,
                  f"index={start_shape['index']}, expected={full_index}")

        for cmor in (0, 64, 127):
            uc.mem_write(symbols["sy_state"], bytes(128 * 8))
            start_car = {}

            def probe_car(machine, frame):
                if frame == 0:
                    state = symbols["sy_state"]
                    start_car["phase"] = struct.unpack(
                        ">I", machine.mem_read(state, 4)
                    )[0]
                    start_car["increment"] = struct.unpack(
                        ">I", machine.mem_read(state + 12, 4)
                    )[0]

            render_frames(
                uc, symbols,
                {**base, "indx": 0, "dec": 127, "fdbk": 0, "cmor": cmor},
                frames=0, amp=dict(atk=0, hold=127, rel=64), state_probe=probe_car,
            )
            phase0 = (cmor << 25) if cmor <= 64 else (
                0x80000000 - (cmor - 64) * 34087042
            ) & 0xFFFFFFFF
            phase_end = (phase0 + 16 * start_car["increment"]) & 0xFFFFFFFF
            check(f"CAR {cmor} starts from its phase-aligned point",
                  start_car["phase"] == phase_end,
                  f"phase={start_car['phase']:#x}, expected={phase_end:#x}")

        # DEC 32 is a 32 ms time constant. At one time constant, the
        # envelope's distance above its floor should be about 1/e of full.
        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        tau_env = {}

        def probe_tau(machine, frame):
            if frame in (0, 88):
                tau_env[frame] = struct.unpack(
                    ">I", machine.mem_read(symbols["sy_state"] + 8, 4)
                )[0]

        render_frames(
            uc, symbols, {**base, "indx": 100, "dec": 32}, frames=88,
            amp=dict(atk=0, hold=127, rel=64), state_probe=probe_tau,
        )
        env_ratio = tau_env[88] / tau_env[0]
        check("DEC 32 has the measured 32 ms time constant",
              0.32 <= env_ratio <= 0.42,
              f"one-tau remaining envelope={env_ratio:.3f} (expected about 0.368)")

        # The upper end must remain long after adding low-end resolution.
        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        high_tau_env = {}

        def probe_high_tau(machine, frame):
            if frame in (0, 2000):
                high_tau_env[frame] = struct.unpack(
                    ">I", machine.mem_read(symbols["sy_state"] + 8, 4)
                )[0]

        render_frames(
            uc, symbols, {**base, "indx": 100, "dec": 126}, frames=2000,
            amp=dict(atk=0, hold=127, rel=64), state_probe=probe_high_tau,
        )
        high_ratio = high_tau_env[2000] / high_tau_env[0]
        high_tau_ms = -2000 / math.log(high_ratio) * 32 / 88
        check("DEC 126 retains a 5 second time constant",
              4800 <= high_tau_ms <= 5400,
              f"measured time constant={high_tau_ms:.0f} ms")

        # The lower settings must make distinct, ordered changes rather than
        # collapsing into one coarse short-decay region.
        low_levels = []
        for dec in range(1, 7):
            uc.mem_write(symbols["sy_state"], bytes(128 * 8))
            level = []

            def probe_low(machine, frame):
                if frame == 8:
                    level.append(struct.unpack(
                        ">I", machine.mem_read(symbols["sy_state"] + 8, 4)
                    )[0])

            render_frames(
                uc, symbols, {**base, "indx": 100, "dec": dec}, frames=8,
                amp=dict(atk=0, hold=127, rel=64), state_probe=probe_low,
            )
            low_levels.append(level[0])
        check("DEC 1–6 have distinct, progressively longer low-end decays",
              all(a < b for a, b in zip(low_levels, low_levels[1:])),
              "remaining envelopes=" + ",".join(f"{v:#x}" for v in low_levels))

        # A long single note must decay to exact zero. Raising INDX after the
        # tail must not reveal a residual index envelope.
        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        tail_env = {}

        def probe_tail(machine, frame):
            if frame == 16000:
                tail_env[frame] = struct.unpack(
                    ">4I", machine.mem_read(symbols["sy_state"] + 8, 16)
                )
                plant_fp(uc, **{**base, "indx": 127, "dec": 32})
            elif frame == 16001:
                tail_env[frame] = struct.unpack(
                    ">4I", machine.mem_read(symbols["sy_state"] + 8, 16)
                )

        render_frames(
            uc, symbols, {**base, "indx": 100, "dec": 32}, frames=16001,
            amp=dict(atk=0, hold=127, rel=64), state_probe=probe_tail,
        )
        check("DEC reaches zero and changing INDX cannot expose a stale tail",
              tail_env[16000][0] == 0 and tail_env[16001][0] == 0
              and tail_env[16001][3] == 0,
              f"env={tail_env[16000][0]:#x}->{tail_env[16001][0]:#x}, ieff={tail_env[16001][3]}")

        uc.mem_write(symbols["sy_state"], bytes(128 * 8))
        warm_env = []

        def probe_warm(machine, frame):
            env = struct.unpack(">I", machine.mem_read(symbols["sy_state"] + 8, 4))[0]
            ieff = struct.unpack(">I", machine.mem_read(symbols["sy_state"] + 20, 4))[0]
            warm_env.append((frame, env, ieff))

        render_frames(
            uc, symbols, {**base, "indx": 100, "dec": 32}, frames=1,
            amp=dict(atk=0, hold=127, rel=64), state_probe=probe_warm,
        )
        state = symbols["sy_state"]
        # Re-run one frame with START asserted against the still-sounding state.
        plant_part(uc)
        plant_fp(uc, **{**base, "indx": 100, "dec": 32})
        plant_amp(uc, 0, atk=0, hold=127, rel=64)
        before_env = struct.unpack(">I", uc.mem_read(state + 8, 4))[0]
        before_ieff = struct.unpack(">I", uc.mem_read(state + 20, 4))[0]
        uc.mem_write(NIBBLE, b"\x10")
        uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER))
        uc.mem_write(HEADER, bytes(16 + 16 * 8))
        uc.reg_write(UC_M68K_REG_A7, STACK)
        uc.mem_write(STACK, struct.pack(">IIIII", STOP, 0, 0, 0, 16))
        try:
            uc.emu_start(symbols["sy_render"], STOP, count=500_000)
        except Exception as e:
            die(f"warm retrigger probe fault: {e}")
        after_env = struct.unpack(">I", uc.mem_read(state + 8, 4))[0]
        after_ieff = struct.unpack(">I", uc.mem_read(state + 20, 4))[0]
        check("sequencer retrigger restarts DEC at full INDX",
              after_env == 0x01000000 and after_ieff == full_index,
              f"env={before_env:#x}->{after_env:#x}, ieff={before_ieff}->{after_ieff}")

        # Issue #1236: FOLD moves under automation while warm sequencer trigs
        # are active. The retrig hook aligns an ongoing synth START to sample 0;
        # exercise that real frame-aligned path, not a synthetic split call.
        plain_fold, plain_states = render_dynamic_fold(uc, symbols, with_trigs=False)
        trig_fold, trig_states = render_dynamic_fold(uc, symbols, with_trigs=True)
        trig_diffs = []
        frame_peaks = []
        for frame in (3, 7, 11, 15):
            start = frame * 16
            diffs = [
                abs(a - b)
                for a, b in zip(plain_fold[start:start + 16], trig_fold[start:start + 16])
            ]
            trig_diffs.extend(diffs)
            frame_peaks.append((frame, max(diffs), diffs.index(max(diffs))))
        peak_diff = max(trig_diffs)
        state_diffs = []
        for frame in (3, 7, 11, 15):
            state_diffs.append((frame, [i for i, (a, b) in enumerate(
                zip(plain_states[frame], trig_states[frame])) if a != b]))
        foldq_steps = [abs(b[7] - a[7]) for a, b in zip(plain_states, plain_states[1:])]
        max_foldq_step = max(foldq_steps)
        check("DEC=INF FOLD automation advances gradually",
              max_foldq_step <= 128 * 1024,
              f"largest frame-to-frame slew={max_foldq_step} Q18 (limit {128 * 1024})")
        fold_start, fold_target, fold_after = fold_subraw_converges(uc, symbols)
        check("DEC=INF FOLD slew crosses sub-raw changes",
              fold_start < fold_after < fold_target,
              f"three-unit residual moved by {fold_after - fold_start} Q18")
        check("DEC=INF FOLD ramp is stable across frame-aligned trigs",
              peak_diff <= 150_000,
              f"peak same-phase difference={peak_diff}; peaks={frame_peaks}; state fields differ={state_diffs}")

    # Cost: mean instructions of steady frames (skip cold start).
    steady = costs["base"][1:]
    mean = sum(steady) / len(steady)
    peak_c = max(steady)
    # ColdFire frame is 16 samples; headroom vs a naive 132e6/44100≈2993 insn/sample
    # budget is not claimed — report instructions/frame only.
    per_sample = mean / 16
    print(
        f"  [INFO] CX OSC sy_render cost (Unicorn insn, mono, base knobs): "
        f"mean {mean:.0f}/frame ({per_sample:.1f}/sample), peak {peak_c}/frame"
    )
    (ROOT / "out/cxosc").mkdir(parents=True, exist_ok=True)
    (ROOT / "out/cxosc/cost.txt").write_text(
        f"mean_insn_per_frame={mean:.1f}\n"
        f"peak_insn_per_frame={peak_c}\n"
        f"mean_insn_per_sample={per_sample:.2f}\n"
        f"frames={len(steady)}\n"
        f"note=Unicorn executed instructions, not hardware cycles\n"
    )
    check("cost measured", mean > 100, f"{mean:.0f} insn/frame")
    check_sample_start(uc, symbols)
    print("  [PASS] verify_cxosc")
    return 0


if __name__ == "__main__":
    sys.exit(main())
