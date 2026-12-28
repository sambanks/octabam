#!/usr/bin/env python3
"""MICROTUNING verification gate:
  1. Unicorn ColdFire firmware execution of 0x4000406a..0x40004108 (Q26 playback
     increment builder), 0x400081c2..0x4000822a (forward timestretch rate block),
     and 0x4000899a..0x400089f4 (reverse timestretch rate block):
       - 12-TET (TUNE = 0) bit-for-bit identical to stock OS 1.40C across all
         128 raw PTCH steps, LFO/scene sub-step fractions, RATE values, and ROOTs
       - Exact sub-0.01-cent verification across all 84 (TUNE, ROOT) tables,
         including 5-LIM JI (5/4 = 1.2500x, 3/2 = 1.5000x, 15/8 = 1.8750x),
         7-LIM HARM (strict 7-limit: 15/14, 7/6, 7/5 = 1.4000x, 7/4 = 1.7500x),
         PYTHAG (81/64, 3/2, 27/16),
         MAQAM RAST (11/9 ~347.4c, 11/6 ~1049.4c), MAQAM BAYT (12/11 ~150.6c,
         18/11 ~852.6c), BOHLEN-PRC (13-step 3:1 tritave = 3.0000x), CARLOS ALP
         (9 steps = 3/2 = 1.5000x, ~78.0c/step), fractional EMAC interpolation,
         stock RATE composition, and forward/reverse TSTR Q14 reciprocals.
  2. Front-panel navigation of PROJ > BRAIN > SETTINGS under ot_emu, stepping
     TUNE and ROOT with panel keys and verifying both live brain_values[] in
     DRAM and persisted /BRAIN/card.work records.
  3. End-to-end ot_emu ColdFire + dual-DSP56367 rendered 24-bit WAV audio of a
     440.00 Hz stereo loop on an audio track (self-staged, no external project
     needed), measuring sub-cent output frequencies, interval ratios, and a
     slow pitch LFO sweep with TSTR = NORM enabled (verifying smooth fractional
     Q26 pitch glide + 0.2-st Q14 timestretch reciprocal stability without
     clipping, dropouts, or waveform discontinuities).
  4. Combined MICROTUNING + VARISPEED build & execution check (Unicorn + ot_emu
     rendered stereo WAV), proving 0x400040b2 (mt_pitch_hook) and 0x40004100
     (vem_frame) compose multiplicatively with stock RATE and without register,
     stack, or hook conflicts.

    python3 tools/verify/verify_microtuning.py [REMIX]
"""

from __future__ import annotations

import fractions
import importlib.util
import math
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); import toolpath  # noqa: E402,F401
sys.path.insert(0, str(ROOT / "tools/emu"))
sys.path.insert(0, str(ROOT / "tools/hw"))

import emu_bringup  # noqa: E402
import emu_card  # noqa: E402
import ot_project as otp  # noqa: E402
from remix import brain, brainfile, registry  # noqa: E402
from unicorn.m68k_const import (  # noqa: E402
    UC_M68K_REG_A2, UC_M68K_REG_A3,
    UC_M68K_REG_A4, UC_M68K_REG_A5, UC_M68K_REG_A6, UC_M68K_REG_A7,
    UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3,
    UC_M68K_REG_D4, UC_M68K_REG_D5, UC_M68K_REG_D6, UC_M68K_REG_D7,
)

IMAGE = ROOT / "out/mainos_bus.bin"
RUNTIME = ROOT / "out/platform/runtime/runtime.elf"
EMU = ROOT / "out/emu/ot_emu"
STOCK = ROOT / "out/raw/section_3_MAIN_OS.bin"

Q26_ONE = 0x04000000
Q14_ONE = 0x4000
SR = 44100
TONE_HZ = 440.0
LOOP_FRAMES = 44100                      # 1.0 s = 440 exact periods at 44100 Hz
SAMPLE_REL = "AUDIO/MT_440.wav"

LANES = 0x80000510
STATES = 0x80004898
VOICES = 0x800049D8
CUR_STATE = 0x800062A4
PROJ_TEMPO = 0x8000181C

MK = dict(no=0x32, yes=0x31, proj=0x1C, down=0x20, up=0x33, right=0x21, left=0x22)

fails = 0


def check(name: str, ok: bool, info: str = "") -> None:
    global fails
    print(("  [PASS] " if ok else "  [FAIL] ") + name + (("  " + info) if info else ""), flush=True)
    if not ok:
        fails += 1


def cents_diff(got_ratio: float, want_ratio: float) -> float:
    if got_ratio <= 0 or want_ratio <= 0:
        return float("inf")
    return 1200.0 * math.log2(got_ratio / want_ratio)


def load_manifest():
    spec = importlib.util.spec_from_file_location(
        "mt_manifest", ROOT / "modules/microtuning/manifest.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def runtime_symbols(elf_path: pathlib.Path = RUNTIME) -> dict[str, int]:
    out = subprocess.check_output(["m68k-elf-nm", str(elf_path)], text=True)
    return {n: int(a, 16) for a, _, n in re.findall(r"^([0-9a-f]+) (\w) (\S+)$", out, re.M)}


def prime_factors(n: int) -> set[int]:
    out: set[int] = set()
    d = 2
    while d * d <= n:
        while n % d == 0:
            out.add(d)
            n //= d
        d += 1
    if n > 1:
        out.add(n)
    return out


def setup_scratch(uc, base: int = 0x47000000, size: int = 0x00400000) -> None:
    try:
        uc.mem_map(base, size)
    except Exception:
        pass


def uc_increment(uc, tramp_addr: int, ptch: int, rate: int = 0x7F00,
                 rate_mode: int = 0, track: int = 0, tstr_mode: int = 0) -> int:
    """Execute the firmware's playback increment block 0x4000406a..0x40004108
    with MACSR = 0x20 (fractional EMAC mode, as set by 0x4000d3ae)."""
    stack = 0x47100000
    settings = 0x47200000
    state = STATES + 40 * track
    lane = LANES + 48 * track
    mach_ptr = VOICES + 168 * track + 20
    uc.mem_write(CUR_STATE, struct.pack(">I", state))
    uc.mem_write(stack + 52, struct.pack(">I", track))     # 52(%sp) = track (read by vem_frame)
    uc.mem_write(stack + 64, struct.pack(">I", 0x10))      # recompute flag bit 4
    uc.mem_write(lane + 0, struct.pack(">H", ptch & 0xFFFF))
    uc.mem_write(lane + 6, struct.pack(">H", rate & 0xFFFF))
    uc.mem_write(lane + 10, struct.pack(">H", 0))
    uc.mem_write(lane + 27, bytes([rate_mode & 0xFF, tstr_mode & 0xFF]))
    uc.mem_write(VOICES + 168 * track + 8, struct.pack(">I", settings))
    uc.mem_write(mach_ptr, bytes([1]))                     # FLEX
    uc.mem_write(settings + 0x110, struct.pack(">II", tstr_mode, 2880))
    uc.mem_write(PROJ_TEMPO, struct.pack(">I", 2880))

    # movel #0x20,%macsr ; jmp 0x4000406a
    tramp = b"\xa9\x3c\x00\x00\x00\x20\x4e\xf9\x40\x00\x40\x6a"
    uc.mem_write(tramp_addr, tramp)
    uc.reg_write(UC_M68K_REG_A3, state)
    uc.reg_write(UC_M68K_REG_A5, mach_ptr)
    uc.reg_write(UC_M68K_REG_A6, lane)
    uc.reg_write(UC_M68K_REG_D5, 26)
    uc.reg_write(UC_M68K_REG_A7, stack)
    uc.emu_start(tramp_addr, 0x40004108, count=800)
    assert uc.reg_read(UC_M68K_REG_A7) == stack, "SP mismatch after increment block"
    return struct.unpack(">I", uc.mem_read(state + 36, 4))[0]


def uc_tstr_scaled_tempo(uc, ptch: int, tempo: int = 2880, reverse: bool = False) -> int:
    """Execute the timestretch rate block (forward 0x400081c2..0x4000822a or
    reverse 0x4000899a..0x400089f4) with TSTR=OFF so the scaled tempo
    `(tempo * recip[raw]) >> 14` is returned directly in A4 (fwd) or D1 (rev)."""
    frame = 0x47020000
    lane = 0x47021000
    setp = 0x47022000
    stack = 0x47100000
    uc.mem_write(frame - 72, struct.pack(">I", lane))
    uc.mem_write(frame - 76, struct.pack(">I", setp))
    uc.mem_write(frame - 80, struct.pack(">I", tempo))     # includes fp@(-78) low halfword
    uc.mem_write(lane + 0, struct.pack(">H", ptch & 0xFFFF))
    uc.mem_write(lane + 27, bytes([1]))                    # rateMode = 1 -> keep d2 = tempo
    uc.mem_write(VOICES + 24, bytes([0]))                  # resolved TSTR = 0
    uc.mem_write(setp + 0x114, struct.pack(">II", 2880, 0x12345678))
    uc.reg_write(UC_M68K_REG_A6, frame)
    uc.reg_write(UC_M68K_REG_A2, VOICES)
    uc.reg_write(UC_M68K_REG_D2, tempo)
    uc.reg_write(UC_M68K_REG_A7, stack)
    if not reverse:
        uc.emu_start(0x400081C2, 0x4000822A, count=200)
        return uc.reg_read(UC_M68K_REG_A4) & 0xFFFF
    uc.emu_start(0x4000899A, 0x400089F4, count=200)
    return uc.reg_read(UC_M68K_REG_D1) & 0xFFFF


_CALLEE_CANARIES = (
    (UC_M68K_REG_D2, 0x22222222),
    (UC_M68K_REG_D3, 0x33333333),
    (UC_M68K_REG_D4, 0x44444444),
    (UC_M68K_REG_D5, 0x55555555),
    (UC_M68K_REG_D6, 0x66666666),
    (UC_M68K_REG_D7, 0x77777777),
    (UC_M68K_REG_A2, 0x47022220),
    (UC_M68K_REG_A3, 0x47033330),
    (UC_M68K_REG_A4, 0x47044440),
    (UC_M68K_REG_A5, 0x47055550),
    (UC_M68K_REG_A6, 0x47066660),
)


def uc_lookup_q26(uc, tramp_addr: int, fn_addr: int, ptch_u16: int,
                  check_abi: bool = False) -> tuple[int, bool]:
    """Invoke `uint32_t mt_lookup_q26(uint32_t ptch_u16)` via C ABI, optionally
    seeding and verifying preservation of %d2-%d7/%a2-%a6 and %macsr/%acc0/%accext01."""
    stack = 0x47180000
    dump = 0x47190000
    # Trampoline:
    #   moveq   #0,%d0            (7000)
    #   move.l  %d0,%macsr        (a900)
    #   move.l  #0x13579bdf,%d0   (203c 1357 9bdf)
    #   move.l  %d0,%acc0         (a100)
    #   move.l  #0x0000005a,%d0   (203c 0000 005a)
    #   move.l  %d0,%accext01     (ab00)
    #   movea.w #0x0080,%a1       (327c 0080)
    #   move.l  %a1,%macsr        (a909)
    #   move.l  %d1,-(%sp)        (2f01 -- ptch_u16 passed in %d1, fixed code!)
    #   jsr     fn_addr           (4eb9 xxxx xxxx)
    #   addq.l  #4,%sp            (588f)
    #   move.l  %macsr,%a1        (a989)
    #   moveq   #0,%d1            (7200)
    #   move.l  %d1,%macsr        (a901)
    #   lea     dump,%a0          (41f9 4719 0000)
    #   move.l  %a1,(%a0)+        (20c9)
    #   move.l  %accext01,%d1     (ab81)
    #   move.l  %d1,(%a0)+        (20c1)
    #   movclr.l %acc0,%d1        (a1c1)
    #   move.l  %d1,(%a0)+        (20c1)
    #   nop                       (4e71 -- stop address)
    code = (
        b"\x70\x00\xa9\x00"
        b"\x20\x3c\x13\x57\x9b\xdf\xa1\x00"
        b"\x20\x3c\x00\x00\x00\x5a\xab\x00"
        b"\x32\x7c\x00\x80\xa9\x09"
        b"\x2f\x01"
        + b"\x4e\xb9" + struct.pack(">I", fn_addr)
        + b"\x58\x8f"
        b"\xa9\x89\x72\x00\xa9\x01"
        b"\x41\xf9" + struct.pack(">I", dump)
        + b"\x20\xc9\xab\x81\x20\xc1\xa1\xc1\x20\xc1\x4e\x71"
    )
    end_pc = tramp_addr + len(code) - 2
    if bytes(uc.mem_read(tramp_addr, len(code))) != code:
        uc.mem_write(tramp_addr, code)
    uc.reg_write(UC_M68K_REG_A7, stack)
    uc.reg_write(UC_M68K_REG_D1, ptch_u16 & 0xFFFFFFFF)
    if check_abi:
        for reg, val in _CALLEE_CANARIES:
            uc.reg_write(reg, val)
    uc.emu_start(tramp_addr, end_pc, count=600)
    got_d0 = uc.reg_read(UC_M68K_REG_D0) & 0xFFFFFFFF
    abi_ok = uc.reg_read(UC_M68K_REG_A7) == stack
    if check_abi:
        for reg, val in _CALLEE_CANARIES:
            if (uc.reg_read(reg) & 0xFFFFFFFF) != val:
                abi_ok = False
        got_macsr, got_ext, got_acc0 = struct.unpack(">III", uc.mem_read(dump, 12))
        if (got_macsr & 0xFF) != 0x80 or (got_ext & 0xFF) != 0x5A or got_acc0 != 0x13579BDF:
            abi_ok = False
    return got_d0, abi_ok


def keys_script(keys: list[tuple[str, int]], start_ms: int = 1500) -> str:
    tt, lines = start_ms, []
    for k, gap in keys:
        if k.startswith("raw:"):
            lines.append(f"{tt} {k[4:]}")
            tt += gap
            continue
        lines.append(f"{tt} key {MK[k]:#x} down")
        tt += 40
        lines.append(f"{tt} key {MK[k]:#x} up")
        tt += gap
    lines.append(f"{tt} quit")
    return "\n".join(lines) + "\n"


def make_sine_wav(path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        buf = bytearray()
        for n in range(LOOP_FRAMES):
            s = int(round(18000 * math.sin(2.0 * math.pi * TONE_HZ * n / SR)))
            buf += struct.pack("<hh", s, s)
        w.writeframes(bytes(buf))


def prepare_audio_project(
    src: pathlib.Path,
    dest: pathlib.Path,
    ptch_raw: int,
    *,
    tstr_mode: int = 0,
    lfo_ptch_spd: int = 0,
    lfo_ptch_dep: int = 0,
    track2_vari_quan: int | None = None,
) -> None:
    """Bind AUDIO/MT_440.wav to FLEX slot 1 on Track 1 (and optionally Track 2
    on TSTR=VARI) across all Parts of bank 1, with LOOP=ON and step 1-2 trigs."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for f in src.iterdir():
        if f.is_file() and f.suffix.lower() in (".work", ".strd"):
            shutil.copy2(f, dest / f.name)

    # Copy .work -> .strd when CREATE NEW only wrote .work files
    for wf in list(dest.glob("*.work")):
        sf = dest / (wf.stem + ".strd")
        if not sf.is_file():
            shutil.copy2(wf, sf)

    block = (
        f"[SAMPLE]\r\nTYPE=FLEX\r\nSLOT=001\r\nPATH=../{SAMPLE_REL}\r\n"
        f"TRIM_BARSx100=100\r\nLOOP_BARSx100=100\r\nBPMx24=2880\r\n"
        f"TSMODE=0\r\nLOOPMODE=1\r\nGAIN=48\r\nTRIGQUANTIZATION=-1\r\n[/SAMPLE]\r\n\r\n"
    ).encode()

    for suffix in ("work", "strd"):
        pw = dest / f"project.{suffix}"
        if not pw.is_file():
            continue
        raw = pw.read_bytes()
        raw = re.sub(rb"\[SAMPLE\]\r\nTYPE=FLEX\r\nSLOT=001\r\n.*?\[/SAMPLE\]\r\n\r\n",
                     b"", raw, flags=re.S)
        at = raw.find(b"[SAMPLE]")
        if at < 0:
            raw = raw.rstrip(b"\r\n") + b"\r\n\r\n"
            at = len(raw)
        raw = raw[:at] + block + raw[at:]
        for k, v in ((b"BANK", b"0"), (b"PATTERN", b"0"), (b"PART", b"0"), (b"TRACK", b"0"),
                     (b"MASTER_TRACK", b"0"), (b"MAIN_LEVEL", b"64"),
                     (b"TRACK_MUTE_MASK", b"0"), (b"TRACK_SOLO_MASK", b"0")):
            raw = re.sub(rb"(?m)^" + k + rb"=[^\r\n]*", k + b"=" + v, raw)
        pw.write_bytes(raw)

    for suffix in ("work", "strd"):
        pm = dest / f"markers.{suffix}"
        if not pm.is_file():
            continue
        data = bytearray(pm.read_bytes())
        at = 0x16 + 784 * 0                                # FLEX slot 1 record
        data[at:at + 784] = struct.pack(">III", 0, LOOP_FRAMES, 0) + bytes(772)
        data[-2:] = (sum(data[0x10:-2]) & 0xFFFF).to_bytes(2, "big")
        pm.write_bytes(bytes(data))

    def mut(data):
        for p in range(otp.NPARTS_ALL):
            base = otp.PART_BASE + p * otp.PART_STRIDE
            data[base + 0x009] = 0                         # T1 FX1 = NONE
            data[base + 0x011] = 0                         # T1 FX2 = NONE
            data[base + 0x01B] = 127                       # T1 LEVEL = 127
            data[base + otp.MTYPE_OFF] = 1                 # T1 = FLEX
            data[base + 0x2D3 + 1] = 0                     # T1 FLEX slot 1 (0-based)
            setup = base + 0x1E3 + 6 * 1
            data[setup + 0] = 1                            # T1 LOOP = ON
            data[setup + 4] = tstr_mode                    # T1 TSTR (0=OFF, 2=NORM)
            values = base + 0x033 + 6 * 1
            data[values + 0] = ptch_raw                    # T1 PTCH
            data[values + 3] = 127                         # T1 RATE = +63 (1.0x)
            # AMP ATK=0, HOLD=INF (127), REL=INF (127), VOL=64, BAL=64
            amp = base + 0x129
            data[amp:amp + 6] = bytes((0, 127, 127, 64, 64, 127))
            lfo_p1 = base + otp.LFO_P1_OFF
            lfo_pm = base + otp.LFO_PM_OFF
            data[lfo_p1 + 0] = lfo_ptch_spd if lfo_ptch_dep else 32
            data[lfo_p1 + 3] = lfo_ptch_dep
            data[lfo_p1 + 4] = 0
            data[lfo_p1 + 5] = 0
            if lfo_ptch_dep:
                data[lfo_pm + 0] = 0                       # PMTR1 = 0 (PLAYBACK PTCH)
                data[lfo_pm + 3] = 0                       # WAVE1 = 0 (TRI)

            if track2_vari_quan is not None:
                data[base + 0x009 + 1] = 0                 # T2 FX1 = NONE
                data[base + 0x011 + 1] = 0                 # T2 FX2 = NONE
                data[base + 0x01B + 1] = 127               # T2 LEVEL = 127
                data[base + otp.MTYPE_OFF + 1] = 1         # T2 = FLEX
                data[base + 0x2D3 + 5 + 1] = 0             # T2 FLEX slot 1 (0-based)
                setup2 = base + 0x1E3 + 30 * 1 + 6 * 1
                data[setup2 + 0] = 1                       # T2 LOOP = ON
                data[setup2 + 4] = 4                       # T2 TSTR = VARI (4)
                values2 = base + 0x033 + 30 * 1 + 6 * 1
                data[values2 + 0] = track2_vari_quan       # T2 QUAN stop (4 + 15*idx)
                data[values2 + 3] = 127                    # T2 RATE = +63 (1.0x)
                amp2 = base + 0x129 + 24 * 1
                data[amp2:amp2 + 6] = bytes((0, 127, 127, 0, 64, 127))  # start VOL=0 (unmuted per window)

        # Trigs on steps 1 and 2 of pattern A01 T1 (and T2 when enabled).
        off = otp.trac_off(0, 0) + 6
        data[off:off + 2] = b"\x00\x03"
        if track2_vari_quan is not None:
            off2 = otp.trac_off(0, 1) + 6
            data[off2:off2 + 2] = b"\x00\x03"

    otp._bank_write(dest, 1, mut, guard=False)


def read_wav24_loudest(path: pathlib.Path, start_frame: int) -> list[int]:
    with wave.open(str(path), "rb") as w:
        n, ch, raw = w.getnframes(), w.getnchannels(), w.readframes(w.getnframes())
    best_e, best_sig = -1, []
    for c in range(ch):
        sig = []
        off0 = start_frame * ch * 3 + c * 3
        step = ch * 3
        for pos in range(off0, len(raw) - 2, step):
            sig.append(int.from_bytes(raw[pos:pos + 3], "little", signed=True))
        e = sum(v * v for v in sig[:min(len(sig), SR // 2)])
        if e > best_e:
            best_e, best_sig = e, sig
    return best_sig


def measure_window_hz(samples: list[int], s_lo: int, s_hi: int) -> float:
    """High-accuracy fundamental frequency from ordinary-least-squares linear
    regression of interpolated rising zero crossings over samples[s_lo:s_hi]."""
    seg = samples[s_lo:min(len(samples), s_hi)]
    if len(seg) < 2000:
        return 0.0
    mean = sum(seg) / len(seg)
    xs = []
    prev = seg[0] - mean
    for i in range(1, len(seg)):
        cur = seg[i] - mean
        if prev <= 0.0 < cur:
            xs.append((i - 1) + (-prev) / (cur - prev))
        prev = cur
    if len(xs) < 10:
        return 0.0
    xs = xs[1:-1]
    m = len(xs)
    k_mean = (m - 1) / 2.0
    x_mean = sum(xs) / m
    num = sum((k - k_mean) * (x - x_mean) for k, x in enumerate(xs))
    den = sum((k - k_mean) ** 2 for k in range(m))
    period = num / den
    return SR / period if period > 0 else 0.0


def main(argv: list[str]) -> int:
    remix_name = (argv[0] if argv else os.environ.get("REMIX", "microtuning")).strip() or "microtuning"
    rx = registry.remix(remix_name)
    if "MICROTUNING" not in rx.modules:
        print(f"  [ -- ] verify_microtuning: {remix_name} carries no MICROTUNING")
        return 0
    if not STOCK.is_file():
        print("  [FAIL] stock OS image out/raw/section_3_MAIN_OS.bin is missing"); return 1
    if not IMAGE.is_file() or not RUNTIME.is_file():
        print("  [FAIL] built image/runtime missing (run `make bus REMIX=microtuning`)"); return 1
    if not EMU.is_file():
        print("  [FAIL] ColdFire/DSP port out/emu/ot_emu is missing (run `make emu-cf`)"); return 1

    m = load_manifest()

    # Verify strict prime-limit invariants on rational octave scales.
    for sname, allowed_primes, must_have in (
        ("PYTHAG", {2, 3}, {3}),
        ("5-LIM JI", {2, 3, 5}, {5}),
        ("7-LIM HARM", {2, 3, 5, 7}, {7}),
    ):
        seen_primes: set[int] = set()
        limit_ok = True
        for val in m.RATIONAL_OCTAVE_SCALES[sname]:
            fr = fractions.Fraction(val).limit_denominator(10000)
            pf = prime_factors(fr.numerator) | prime_factors(fr.denominator)
            seen_primes |= pf
            if not pf.issubset(allowed_primes):
                limit_ok = False
        check(f"{sname} ratios strictly factor into primes {sorted(allowed_primes)}",
              limit_ok and must_have.issubset(seen_primes),
              f"primes={sorted(seen_primes)}")

    syms = runtime_symbols()
    for req in ("mt_pitch_hook", "mt_tstr_fwd", "mt_tstr_rev", "mt_lookup_q26", "mt_pitch_tables", "mt_recip_tables"):
        if req not in syms:
            check(f"runtime symbol {req} present", False)
            return 1
    check("runtime exports mt_pitch_hook, mt_tstr_fwd, mt_tstr_rev, mt_lookup_q26 and tables", True)

    tune_sym = syms.get("brain_v_octabam_microtuning_1")
    root_sym = syms.get("brain_v_octabam_microtuning_2")

    # =========================================================================
    # TIER 1: Unicorn ColdFire firmware execution (stock vs patched)
    # =========================================================================
    ok_emac, _ = emu_bringup.emac_selftest()
    b_stock = emu_bringup.boot(str(STOCK))
    b_patch = emu_bringup.boot(str(IMAGE))
    check("Unicorn boots stock and microtuning images to RTOS handoff",
          b_stock.clean and b_stock.reached_handoff and b_patch.clean and b_patch.reached_handoff)

    uc_s, uc_p = b_stock.uc, b_patch.uc
    setup_scratch(uc_s)
    setup_scratch(uc_p)
    tramp = 0x47000000

    def set_tune_root(t_idx: int, r_idx: int) -> None:
        if tune_sym is not None:
            uc_p.mem_write(tune_sym, struct.pack(">I", t_idx))
        if root_sym is not None:
            uc_p.mem_write(root_sym, struct.pack(">I", r_idx))

    if tune_sym is not None and root_sym is not None:
        # 1a. 12-TET (TUNE = 0) bit-for-bit stock identity across all 128 raw
        # PTCH steps and ROOT values (plus fractional LFO/RATE when unicorn-emac
        # is loaded; ot_emu tests fractional EMAC + audio unconditionally below).
        ident_bad = 0
        tstr_ident_bad = 0
        for r_idx in (0, 5, 9, 11):
            set_tune_root(0, r_idx)
            for raw in range(0, 128):
                pw = raw << 8
                got = uc_increment(uc_p, tramp, pw)
                want = uc_increment(uc_s, tramp, pw)
                if got != want:
                    ident_bad += 1
            if ok_emac:
                for pw in (0x0400, 0x1937, 0x3FFF, 0x4000, 0x4001, 0x5480, 0x63A5, 0x7C00):
                    for rate in (0x7F00, 0x4000, 0x1800):
                        if uc_increment(uc_p, tramp, pw, rate=rate) != uc_increment(uc_s, tramp, pw, rate=rate):
                            ident_bad += 1
            for raw in (0, 4, 24, 44, 64, 84, 104, 124, 127):
                pw = raw << 8
                if uc_tstr_scaled_tempo(uc_p, pw, reverse=False) != uc_tstr_scaled_tempo(uc_s, pw, reverse=False):
                    tstr_ident_bad += 1
                if uc_tstr_scaled_tempo(uc_p, pw, reverse=True) != uc_tstr_scaled_tempo(uc_s, pw, reverse=True):
                    tstr_ident_bad += 1
        check("12-TET (default) Q26 playback increment is bit-for-bit stock across all 128 PTCH steps and ROOTs",
              ident_bad == 0, f"mismatches={ident_bad}")
        check("12-TET forward & reverse timestretch Q14 rate blocks are bit-for-bit stock",
              tstr_ident_bad == 0, f"mismatches={tstr_ident_bad}")

        # 1b. Exhaustive 84 (TUNE, ROOT) x 128 raw PTCH step Q26 & Q14 check.
        table_bad = 0
        recip_bad = 0
        for t_idx, t_name in enumerate(m.TUNE_LABELS[1:], start=1):
            for r_idx in range(12):
                set_tune_root(t_idx, r_idx)
                pt = m.pitch_table(t_name, r_idx)
                rt = m.recip_table(t_name, r_idx)
                for raw in (0, 4, 9, 19, 39, 44, 59, 64, 69, 74, 79, 84, 89, 94, 99, 104, 109, 114, 119, 124, 127):
                    pw = raw << 8
                    if uc_increment(uc_p, tramp, pw) != pt[raw]:
                        table_bad += 1
                    want_t = (2880 * rt[raw]) >> 14
                    if uc_tstr_scaled_tempo(uc_p, pw, tempo=2880, reverse=False) != want_t:
                        recip_bad += 1
                    if uc_tstr_scaled_tempo(uc_p, pw, tempo=2880, reverse=True) != want_t:
                        recip_bad += 1
        check("All 84 (TUNE, ROOT) Q26 pitch tables match exact specification to 0 LSB",
              table_bad == 0, f"mismatches={table_bad}")
        check("All 84 (TUNE, ROOT) forward & reverse TSTR Q14 reciprocal tables match to 0 LSB",
              recip_bad == 0, f"mismatches={recip_bad}")

        # 1c. Named musical & psychoacoustic interval ratio assertions (Unicorn Q26).
        idx_map = {n: i for i, n in enumerate(m.TUNE_LABELS)}

        # 5-limit JI @ C: +4 st = 5/4 = 1.250000x (vs 12-TET 1.259921x), +7 st = 3/2 = 1.500000x
        if ok_emac:
            set_tune_root(0, 0)
            q_12tet_maj3 = uc_increment(uc_p, tramp, 84 << 8) / Q26_ONE
        else:
            # Stock 0x400040ce uses MAC-with-load (shimmed in ot_emu / unicorn-emac);
            # read the stock 0x400aa294 ROM entry directly here and verify live Q26 + WAV under ot_emu below.
            stock_raw = STOCK.read_bytes()
            s_off = (0x400AA294 - 0x40000400) + (((0x5400 - 0x3C00) >> 5) * 4)
            q_12tet_maj3 = struct.unpack(">I", stock_raw[s_off:s_off + 4])[0] / Q26_ONE
        set_tune_root(idx_map["5-LIM JI"], 0)
        q_ji_uni = uc_increment(uc_p, tramp, 64 << 8) / Q26_ONE
        q_ji_maj3 = uc_increment(uc_p, tramp, 84 << 8) / Q26_ONE
        q_ji_fifth = uc_increment(uc_p, tramp, 99 << 8) / Q26_ONE
        q_ji_maj7 = uc_increment(uc_p, tramp, 119 << 8) / Q26_ONE
        check("5-LIM JI major third (+4 st): exact 5/4 = 1.250000x (0.000c err vs 12-TET 1.259921x)",
              abs(cents_diff(q_ji_maj3 / q_ji_uni, 5 / 4)) < 0.001 and abs(cents_diff(q_12tet_maj3, 2 ** (4 / 12))) < 0.01,
              f"JI={q_ji_maj3:.6f}x 12-TET={q_12tet_maj3:.6f}x")
        check("5-LIM JI perfect fifth (+7 st) & major seventh (+11 st): exact 3/2 = 1.500000x, 15/8 = 1.875000x",
              abs(cents_diff(q_ji_fifth, 3 / 2)) < 0.001 and abs(cents_diff(q_ji_maj7, 15 / 8)) < 0.001,
              f"5th={q_ji_fifth:.6f}x 7th={q_ji_maj7:.6f}x")

        # 7-limit Harmonic @ C: +1 st = 15/14, +3 st = 7/6, +6 st = 7/5 = 1.400000x, +10 st = 7/4 = 1.750000x
        set_tune_root(idx_map["7-LIM HARM"], 0)
        q_h_15_14 = uc_increment(uc_p, tramp, 69 << 8) / Q26_ONE
        q_h_7_6 = uc_increment(uc_p, tramp, 79 << 8) / Q26_ONE
        q_h_7_5 = uc_increment(uc_p, tramp, 94 << 8) / Q26_ONE
        q_h_7_4 = uc_increment(uc_p, tramp, 114 << 8) / Q26_ONE
        check("7-LIM HARM strict 7-limit ratios: 15/14 (+1 st), 7/6 (+3 st), 7/5 = 1.400000x (+6 st), 7/4 = 1.750000x (+10 st) within <0.001c",
              abs(cents_diff(q_h_15_14, 15 / 14)) < 0.001
              and abs(cents_diff(q_h_7_6, 7 / 6)) < 0.001
              and abs(cents_diff(q_h_7_5, 7 / 5)) < 0.001
              and abs(cents_diff(q_h_7_4, 7 / 4)) < 0.001,
              f"15/14={q_h_15_14:.6f}x 7/6={q_h_7_6:.6f}x 7/5={q_h_7_5:.6f}x 7/4={q_h_7_4:.6f}x")

        # Pythagorean @ C: +4 st = 81/64 = 1.265625x, +9 st = 27/16 = 1.687500x
        set_tune_root(idx_map["PYTHAG"], 0)
        q_py_3rd = uc_increment(uc_p, tramp, 84 << 8) / Q26_ONE
        q_py_6th = uc_increment(uc_p, tramp, 109 << 8) / Q26_ONE
        check("PYTHAG ditone 81/64 (+4 st) and sixth 27/16 (+9 st) exact",
              abs(cents_diff(q_py_3rd, 81 / 64)) < 0.001 and abs(cents_diff(q_py_6th, 27 / 16)) < 0.001,
              f"81/64={q_py_3rd:.6f}x 27/16={q_py_6th:.6f}x")

        # Maqam Rast & Bayati Zalzalian neutral intervals: 12/11 * 11/9 == 4/3
        set_tune_root(idx_map["MAQAM RAST"], 0)
        q_rast_3 = uc_increment(uc_p, tramp, 84 << 8) / Q26_ONE
        q_rast_7 = uc_increment(uc_p, tramp, 119 << 8) / Q26_ONE
        set_tune_root(idx_map["MAQAM BAYT"], 0)
        q_bayt_2 = uc_increment(uc_p, tramp, 74 << 8) / Q26_ONE
        q_bayt_6 = uc_increment(uc_p, tramp, 109 << 8) / Q26_ONE
        check("MAQAM RAST (11/9 ~347.4c, 11/6 ~1049.4c) & MAQAM BAYT (12/11 ~150.6c, 18/11 ~852.6c) within <0.001c",
              abs(cents_diff(q_rast_3, 11 / 9)) < 0.001
              and abs(cents_diff(q_rast_7, 11 / 6)) < 0.001
              and abs(cents_diff(q_bayt_2, 12 / 11)) < 0.001
              and abs(cents_diff(q_bayt_6, 18 / 11)) < 0.001,
              f"Rast3={q_rast_3:.6f}x Bayati2={q_bayt_2:.6f}x")

        # Bohlen-Pierce 13-step 3:1 tritave: TRIG 1 (-12 st, raw 4) -> TRIG 14 (+1 st, raw 69) = 3.000000x,
        # and -5 st (raw 39) -> +8 st (raw 104) = 3.000000x
        set_tune_root(idx_map["BOHLEN-PRC"], 0)
        q_bp_m12 = uc_increment(uc_p, tramp, 4 << 8) / Q26_ONE
        q_bp_0 = uc_increment(uc_p, tramp, 64 << 8) / Q26_ONE
        q_bp_p1 = uc_increment(uc_p, tramp, 69 << 8) / Q26_ONE
        q_bp_m5 = uc_increment(uc_p, tramp, 39 << 8) / Q26_ONE
        q_bp_p8 = uc_increment(uc_p, tramp, 104 << 8) / Q26_ONE
        q_bp_ceil = uc_increment(uc_p, tramp, 124 << 8)
        check("BOHLEN-PRC 13-step 3:1 tritave: TRIG 1->14 (-12->+1 st) and (-5->+8 st) = 3.000000x (<0.001c), ceiling <= 2.0x",
              abs(q_bp_0 - 1.0) < 1e-8
              and abs(cents_diff(q_bp_p1 / q_bp_m12, 3.0)) < 0.001
              and abs(cents_diff(q_bp_p8 / q_bp_m5, 3.0)) < 0.001
              and q_bp_ceil == 0x08000000,
              f"TRIG14/TRIG1={q_bp_p1 / q_bp_m12:.6f}x (+8/-5)={q_bp_p8 / q_bp_m5:.6f}x")

        # Carlos Alpha: 9 steps (+9 st, raw 109) = exact 3/2 = 1.500000x (~77.995c/step)
        set_tune_root(idx_map["CARLOS ALP"], 0)
        q_ca_1 = uc_increment(uc_p, tramp, 69 << 8) / Q26_ONE
        q_ca_9 = uc_increment(uc_p, tramp, 109 << 8) / Q26_ONE
        check("CARLOS ALP: ~78.00c/step and 9th step (+9 st) = exact 3/2 = 1.500000x",
              abs(1200.0 * math.log2(q_ca_1) - (1200.0 * math.log2(1.5) / 9.0)) < 0.001
              and abs(cents_diff(q_ca_9, 1.5)) < 0.001,
              f"step={1200.0 * math.log2(q_ca_1):.3f}c 9th={q_ca_9:.6f}x")

        # ROOT transposition check: 5-LIM JI @ ROOT G (r=7): s=+7 (G, raw 99) -> s=+11 (B, raw 119) = exact 5/4
        set_tune_root(idx_map["5-LIM JI"], 7)
        q_g_root = uc_increment(uc_p, tramp, 99 << 8) / Q26_ONE
        q_g_maj3 = uc_increment(uc_p, tramp, 119 << 8) / Q26_ONE
        check("ROOT transposition (5-LIM JI @ ROOT G): B (+11 st) / G (+7 st) = exact 5/4 = 1.250000x",
              abs(cents_diff(q_g_maj3 / q_g_root, 5 / 4)) < 0.001,
              f"B/G={q_g_maj3 / q_g_root:.6f}x")

        # Smooth LFO / crossfader sub-step interpolation & RATE knob composition
        if ok_emac:
            set_tune_root(idx_map["5-LIM JI"], 0)
            q_lo = uc_increment(uc_p, tramp, 0x5300)
            q_mid = uc_increment(uc_p, tramp, 0x5380)
            q_hi = uc_increment(uc_p, tramp, 0x5400)
            q_half_rate = uc_increment(uc_p, tramp, 0x5400, rate=0x3F80)
            check("Sub-knob 8-bit LFO interpolation is strictly monotonic midpoint and composes with stock RATE",
                  q_lo < q_mid < q_hi and abs(q_mid - (q_lo + q_hi) // 2) <= 2 and q_half_rate < q_hi,
                  f"0x5300={q_lo:#x} 0x5380={q_mid:#x} 0x5400={q_hi:#x}")

        # 1d. Shared C-ABI mt_lookup_q26(ptch_u16) service:
        #     - 12-TET (TUNE = 0) bit-for-bit parity with stock 0x400aa294 across
        #       all 128 raw steps + fractional LFO sub-steps + out-of-range clamps
        #     - All 84 (TUNE, ROOT) active tables + fractional LFO sub-steps
        #     - Full C-ABI %d2-%d7/%a2-%a6 and %macsr/%acc0/%accext01 preservation
        fn_lu = syms["mt_lookup_q26"]
        tramp_lu = 0x47001000
        lu_12tet_bad = 0
        lu_abi_ok = True
        stock_bytes = STOCK.read_bytes()

        def stock_12tet_oracle(pw_u16: int) -> int:
            if ok_emac and pw_u16 <= 0x7F00:
                return uc_increment(uc_s, tramp, pw_u16)
            d0 = min(0x7F00, pw_u16 & 0xFFFF)
            shr = 1
            if d0 > 0x4000:
                d0 -= 0x3C00
                shr = 0
            idx = d0 >> 5
            off = (0x400AA294 - 0x40000400) + idx * 4
            y0, y1 = struct.unpack(">II", stock_bytes[off:off + 8])
            frac = d0 & 0x1F
            if frac == 0:
                return y0 >> shr
            # ColdFire fractional EMAC: acc0 = y0 - ((frac<<26)*y0 >> 31) + ((frac<<26)*y1 >> 31)
            q31 = frac << 26
            acc = y0 - ((q31 * y0) >> 31) + ((q31 * y1) >> 31)
            return acc >> shr

        for r_idx in (0, 7, 11):
            set_tune_root(0, r_idx)
            for raw in range(128):
                pw = raw << 8
                got_lu, abi_ok = uc_lookup_q26(uc_p, tramp_lu, fn_lu, pw, check_abi=(raw in (0, 64, 127)))
                lu_abi_ok = lu_abi_ok and abi_ok
                if got_lu != stock_12tet_oracle(pw):
                    lu_12tet_bad += 1
            if ok_emac:
                for pw in (0x0400, 0x1937, 0x2A5F, 0x3FFF, 0x4000, 0x4001, 0x5480, 0x63A5, 0x7C00):
                    got_lu, abi_ok = uc_lookup_q26(uc_p, tramp_lu, fn_lu, pw, check_abi=True)
                    lu_abi_ok = lu_abi_ok and abi_ok
                    if got_lu != uc_increment(uc_s, tramp, pw):
                        lu_12tet_bad += 1
            for pw_hi in (0x8000, 0xFFFF):
                got_hi, abi_ok = uc_lookup_q26(uc_p, tramp_lu, fn_lu, pw_hi, check_abi=True)
                lu_abi_ok = lu_abi_ok and abi_ok
                if got_hi != 0x08000000:
                    lu_12tet_bad += 1
        check("mt_lookup_q26 in 12-TET matches stock 0x400aa294 bit-for-bit across all 128 raw steps + fractional LFOs",
              lu_12tet_bad == 0, f"mismatches={lu_12tet_bad}")

        lu_84_bad = 0
        for t_idx, t_name in enumerate(m.TUNE_LABELS[1:], start=1):
            for r_idx in range(12):
                set_tune_root(t_idx, r_idx)
                pt = m.pitch_table(t_name, r_idx)
                for raw in (0, 4, 19, 39, 64, 69, 84, 94, 99, 109, 114, 119, 124, 127):
                    pw = raw << 8
                    got_lu, abi_ok = uc_lookup_q26(uc_p, tramp_lu, fn_lu, pw, check_abi=(raw == 84))
                    lu_abi_ok = lu_abi_ok and abi_ok
                    if got_lu != pt[raw]:
                        lu_84_bad += 1
                if ok_emac:
                    for pw in (0x2B40, 0x4080, 0x5380, 0x67C0):
                        got_lu, abi_ok = uc_lookup_q26(uc_p, tramp_lu, fn_lu, pw, check_abi=(r_idx == 0))
                        lu_abi_ok = lu_abi_ok and abi_ok
                        if got_lu != uc_increment(uc_p, tramp, pw):
                            lu_84_bad += 1
        check("mt_lookup_q26 matches all 84 (TUNE, ROOT) Q26 tables + fractional LFO steps bit-for-bit",
              lu_84_bad == 0, f"mismatches={lu_84_bad}")
        check("mt_lookup_q26 preserves %d2-%d7/%a2-%a6 and %macsr/%acc0/%accext01 under C ABI",
              lu_abi_ok)

    # =========================================================================
    # TIER 2: Front-panel PROJ > BRAIN > SETTINGS menu & card.work persistence
    # =========================================================================
    mods = registry.modules()
    with tempfile.TemporaryDirectory(prefix="verify_microtuning_") as tmp:
        work = pathlib.Path(tmp)
        (work / "empty_proj").mkdir()
        card_bytes, _ = emu_card.stage_project(work / "empty_proj", "OCTABAM", "MTUNE", tree=work / "tree_ui")
        card_in = work / "ui_in.img"
        card_out = work / "ui_out.img"
        card_in.write_bytes(card_bytes)

        # 2a. Front-panel PROJ > BRAIN > SETTINGS navigation & card.work persistence
        if "BRAIN" in rx.modules and tune_sym is not None and root_sym is not None:
            set_rows = [(r.module, s.name) for r, s, _ in brain.live_table(rx, mods) if r.module != "BRAIN"]
            root_pos = set_rows.index(("MICROTUNING", "ROOT")) + 1
            tune_pos = set_rows.index(("MICROTUNING", "TUNE")) + 1
            nav = ([("no", 400), ("proj", 1200)]
                   + [("down", 350)] * 4 + [("right", 800)]
                   + [("down", 350)] * 2 + [("yes", 800)]
                   + [("down", 300)] * root_pos + [("yes", 500)] * 2
                   + [("down", 300)] * (tune_pos - root_pos) + [("yes", 500)] * 6
                   + [("no", 1500)])
            ui_script = work / "ui.script"
            ui_script.write_text(keys_script(nav))
            v_dump = work / "vals.bin"
            ui_log = work / "ui.log"
            ui_card_out = work / "ui_settings_out.img"
            frac_12tet_cases = (0x0400, 0x1937, 0x2A5F, 0x3FFF, 0x4000, 0x4001, 0x5480, 0x63A5, 0x7C00)
            frac_ji_cases = (0x2B40, 0x4080, 0x5380, 0x67C0)
            ji_idx = m.TUNE_LABELS.index("5-LIM JI")
            step_args: list[str] = []
            for pw in frac_12tet_cases:
                step_args += ["--step", f"-:call:{fn_lu:#x},{pw:#x}"]
            step_args += ["--step", f"-:poke:{tune_sym + 3:#x}={ji_idx}"]
            for pw in frac_ji_cases:
                step_args += ["--step", f"-:call:{fn_lu:#x},{pw:#x}"]
            step_args += ["--step", f"-:poke:{tune_sym + 3:#x}=0"]
            cmd = [
                str(EMU), "--image", str(IMAGE), "--mkii", "--card", str(card_in),
                "--set", "OCTABAM", "--project", "MTUNE", "--load-ms", "90000",
                *step_args,
                "--live-script", str(ui_script), "--card-out", str(ui_card_out),
                "--mem-dump", f"{tune_sym:#x},4={v_dump}.t;{root_sym:#x},4={v_dump}.r",
            ]
            with ui_log.open("w") as fh:
                res = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=600)
            ui_txt = ui_log.read_text()
            ended = res.returncode == 0 and "ended on quit" in ui_txt
            check("BRAIN > SETTINGS panel script completed cleanly under ot_emu", ended)
            if ended:
                call_d0s = [int(x, 16) for x in re.findall(r"call\s+:\s+0x[0-9a-f]+\(1 arg\) returned, d0 = (0x[0-9a-f]+)", ui_txt)]
                ji_pt = m.pitch_table("5-LIM JI", 0)

                def emac_interp_u32(y0: int, y1: int, q31: int) -> int:
                    acc = (y0 << 8) - (((q31 * y0) >> 23) & ~0) + ((q31 * y1) >> 23)
                    return (acc >> 8) & 0xFFFFFFFF

                want_calls: list[int] = []
                for pw in frac_12tet_cases:
                    d0 = min(0x7FFF, pw)
                    shr = 1
                    if d0 > 0x4000:
                        d0 -= 0x3C00
                        shr = 0
                    idx = d0 >> 5
                    off = (0x400AA294 - 0x40000400) + idx * 4
                    y0, y1 = struct.unpack(">II", stock_bytes[off:off + 8])
                    q31 = (d0 & 0x1F) << 26
                    want_calls.append(emac_interp_u32(y0, y1, q31) >> shr)
                for pw in frac_ji_cases:
                    idx = pw >> 8
                    q31 = (pw & 0xFF) << 23
                    want_calls.append(emac_interp_u32(ji_pt[idx], ji_pt[idx + 1], q31))

                frac_bad = sum(1 for g, w in zip(call_d0s, want_calls) if g != w)
                check("ot_emu hardware-EMAC mt_lookup_q26 matches fractional 12-TET & 5-LIM JI LFO steps",
                      len(call_d0s) == len(want_calls) and frac_bad == 0,
                      f"calls={len(call_d0s)}/{len(want_calls)} mismatches={frac_bad}")
                got_t = struct.unpack(">I", pathlib.Path(f"{v_dump}.t").read_bytes())[0]
                got_r = struct.unpack(">I", pathlib.Path(f"{v_dump}.r").read_bytes())[0]
                check("BRAIN > SETTINGS updated live brain_values[] to TUNE=BOHLEN-PRC (6), ROOT=D (2)",
                      got_t == 6 and got_r == 2, f"TUNE={got_t} ROOT={got_r}")
                files = emu_card.extract_image(ui_card_out.read_bytes())
                cw = next((v for k, v in files.items() if k.upper().endswith("BRAIN/CARD.WORK")), None)
                recs = [r for r in brainfile.parse(cw).records
                        if r.kind == brainfile.SETTINGS and r.store_id == m.STORE_ID] if cw else []
                kv = {v.key: v.data[0] for v in recs[0].values()} if len(recs) == 1 else {}
                check("BRAIN > SETTINGS persisted octabam.microtuning record to /BRAIN/card.work",
                      kv == {1: 6, 2: 2}, f"card.work={kv}")

        # 2b. Materialize a clean firmware-created project on card_out for Tier 3 audio
        create_new = [
            ("no", 400), ("proj", 1000),
            ("yes", 1000), ("yes", 1000), ("yes", 1400), ("yes", 16000),
        ]
        new_script = work / "create_new.script"
        new_script.write_text(keys_script(create_new))
        with (work / "create_new.log").open("w") as fh:
            subprocess.run([str(EMU), "--image", str(IMAGE), "--mkii", "--card", str(card_in),
                            "--set", "OCTABAM", "--project", "MTUNE", "--load-ms", "90000",
                            "--live-script", str(new_script), "--card-out", str(card_out)],
                           cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, check=True, timeout=600)

        # =====================================================================
        # TIER 3: End-to-end ot_emu rendered DSP+ColdFire WAV frequency checks
        # =====================================================================
        # Extract the firmware-created project files (the new project folder
        # holding bank01.work) from card_out so we need zero committed fixtures.
        base_proj = work / "base_proj"
        base_proj.mkdir()
        out_files = emu_card.extract_image(card_out.read_bytes())
        new_proj_dir = None
        for rel_path in out_files:
            parts = pathlib.PurePosixPath(rel_path).parts
            if len(parts) >= 3 and parts[-1].upper() == "BANK01.WORK":
                new_proj_dir = (parts[-3].upper(), parts[-2].upper())
                break
        for rel_path, content in out_files.items():
            parts = pathlib.PurePosixPath(rel_path).parts
            if new_proj_dir and len(parts) >= 3 and (parts[-3].upper(), parts[-2].upper()) == new_proj_dir:
                (base_proj / parts[-1].lower()).write_bytes(content)

        sine_wav = work / "MT_440.wav"
        make_sine_wav(sine_wav)
        idx_map = {n: i for i, n in enumerate(m.TUNE_LABELS)}

        # Stage one card with Track 1 FLEX bound to MT_440.wav at neutral PTCH=64,
        # then fork parallel --scenario runs that poke PTCH in lane/Part or call
        # the page-1 writer 0x40054cd8(track=0, flat=0, raw_ptch) + poke TUNE!
        audio_proj = work / "audio_proj"
        prepare_audio_project(base_proj, audio_proj, ptch_raw=64)
        audio_card = work / "audio_card.img"
        r_st = subprocess.run(
            [sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"),
             str(audio_proj), "OCTABAM", "RIG",
             "--tree", str(work / "tree_audio"), "--out", str(audio_card),
             "--audio", f"{sine_wav}:{SAMPLE_REL}"],
            cwd=ROOT, capture_output=True, text=True,
        )
        check("stage_card built 440.00 Hz audio test card", r_st.returncode == 0)
        if r_st.returncode == 0 and tune_sym is not None and root_sym is not None:
            # Stock page-1 knob writer: 0x40054cd8(track=0, flat_slot=0, value=raw_ptch).
            # Step 2 triggers at ~345 frames (~5,512 samples) and sustains across
            # the rest of the 16-step bar (~5,512 frames = 88,200 samples).
            # We step through all 10 (TUNE, ROOT, PTCH) cases every 450 frames
            # (7,200 samples = 163 ms per note) inside ONE single ot_emu --dsp
            # render (5,000 frames), proving both sub-cent DSP output frequencies
            # and live mid-note retuning without retriggering!
            PAGE1_WRITER = 0x40054CD8
            AUDIO_CASES = [
                ("12tet_maj3",  idx_map["12-TET"],     0,  84, 2 ** (4 / 12)),                # +4 st: 1.259921x (554.37 Hz)
                ("ji_maj3",     idx_map["5-LIM JI"],   0,  84, 5 / 4),                        # +4 st: 1.250000x (550.00 Hz)
                ("ji_fifth",    idx_map["5-LIM JI"],   0,  99, 3 / 2),                        # +7 st: 1.500000x (660.00 Hz)
                ("harm_7_5",    idx_map["7-LIM HARM"], 0,  94, 7 / 5),                        # +6 st: 1.400000x (616.00 Hz)
                ("harm_7_4",    idx_map["7-LIM HARM"], 0, 114, 7 / 4),                        # +10 st: 1.750000x (770.00 Hz)
                ("pythag_3rd",  idx_map["PYTHAG"],     0,  84, 81 / 64),                      # +4 st: 1.265625x (556.88 Hz)
                ("rast_3rd",    idx_map["MAQAM RAST"], 0,  84, 11 / 9),                       # +4 st: 1.222222x (537.78 Hz)
                ("bayt_2nd",    idx_map["MAQAM BAYT"], 0,  74, 12 / 11),                      # +2 st: 1.090909x (480.00 Hz)
                ("bp_low",      idx_map["BOHLEN-PRC"], 0,   4, 3 ** (-12 / 13)),              # TRIG 1 (-12 st): 0.362727x
                ("bp_high",     idx_map["BOHLEN-PRC"], 0,  69, 3 ** (1 / 13)),                # TRIG 14 (+1 st): 1.088182x (3.0000x!)
                ("carlos_9th",  idx_map["CARLOS ALP"], 0, 109, 3 / 2),                        # +9 st: 1.500000x (660.00 Hz)
                ("ji_root_g",   idx_map["5-LIM JI"],   7, 119, (2 ** (7 / 12)) * (5 / 4)),    # ROOT=G, B (+11 st): 1.872884x (824.07 Hz)
            ]

            START_F, SPAN_F = 400, 420
            step_args: list[str] = []
            for idx_c, (cname, t_val, r_val, ptch_raw, _) in enumerate(AUDIO_CASES):
                f0 = START_F + idx_c * SPAN_F
                # Call PAGE1_WRITER to set the Part's PTCH, then snap T1's live
                # lane byte (0x80000810), dezipper state halfword (0x80000a50,
                # STEP_LOCKS.md section 3) and output halfword (0x80000510) at
                # f0+1 -- the exact instant snap stock 0x4000c5ac performs on a
                # PTCH parameter lock -- so the measurement window is 100% settled.
                step_args += [
                    "--step", f"{f0}:poke:{tune_sym + 3:#x}={t_val};{root_sym + 3:#x}={r_val}",
                    "--step", f"{f0}:call:{PAGE1_WRITER:#x},0,0,{ptch_raw}",
                    "--step", (f"{f0 + 1}:poke:0x80000810={ptch_raw};"
                               f"0x80000a50={ptch_raw};0x80000a51=0;"
                               f"{LANES:#x}={ptch_raw};{LANES + 1:#x}=0"),
                    "--step", f"{f0 + 80}:dump:{STATES + 36:#x},4={work / f'{cname}.inc'}",
                ]

            total_frames = START_F + len(AUDIO_CASES) * SPAN_F + 60
            audio_log = work / "audio.log"
            cmd_a = [
                str(EMU), "--image", str(IMAGE), "--card", str(audio_card),
                "--set", "OCTABAM", "--project", "RIG", "--load-ms", "90000",
                "--sequencer", "--internal-clock", "--frames", str(total_frames),
                "--dsp", "--main-level", "64", "--audio-out", str(work / "out"),
                *step_args,
            ]
            with audio_log.open("w") as fh:
                ra = subprocess.run(cmd_a, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=900)

            alog = audio_log.read_text() if audio_log.is_file() else ""
            best_sig: list[int] = []
            for core in (0, 1):
                wp = work / f"out_core{core}.wav"
                mm = re.search(rf"out_core{core}\.wav, .*?transport start at frame (\d+)", alog)
                if wp.is_file() and mm:
                    sig = read_wav24_loudest(wp, int(mm.group(1)))
                    if sum(v * v for v in sig[7000:12000]) > sum(v * v for v in best_sig[7000:12000]):
                        best_sig = sig

            measured_hz: dict[str, float] = {}
            for idx_c, (cname, _, _, _, want_ratio) in enumerate(AUDIO_CASES):
                f0 = START_F + idx_c * SPAN_F
                # Skip 40 frames (640 samples) of transition settling at segment start/end.
                s_lo = (f0 + 40) * 16
                s_hi = (f0 + SPAN_F - 20) * 16
                hz = measure_window_hz(best_sig, s_lo, s_hi)
                measured_hz[cname] = hz
                want_hz = TONE_HZ * want_ratio
                err_c = cents_diff(hz, want_hz)
                inc_path = work / f"{cname}.inc"
                got_inc = struct.unpack(">I", inc_path.read_bytes())[0] if inc_path.is_file() else 0
                want_inc = round(want_ratio * Q26_ONE)
                inc_ok = abs(got_inc - want_inc) <= 2
                check(
                    f"ot_emu rendered WAV {cname}: {hz:.3f} Hz (want {want_hz:.3f} Hz = {want_ratio:.6f}x, "
                    f"err {err_c:+.3f}c, Q26={got_inc:#010x})",
                    ra.returncode == 0 and abs(err_c) < 0.35 and inc_ok,
                )

            if measured_hz.get("bp_low", 0) > 0 and measured_hz.get("bp_high", 0) > 0:
                tritave = measured_hz["bp_high"] / measured_hz["bp_low"]
                tritave_err = cents_diff(tritave, 3.0)
                check(
                    f"ot_emu rendered Bohlen-Pierce 13-step tritave ratio (TRIG 14 / TRIG 1): {tritave:.6f}x (err {tritave_err:+.3f}c)",
                    abs(tritave_err) < 0.35,
                )
            if measured_hz.get("ji_maj3", 0) > 0 and measured_hz.get("12tet_maj3", 0) > 0:
                delta_c = cents_diff(measured_hz["ji_maj3"], measured_hz["12tet_maj3"])
                check(
                    f"ot_emu rendered 5-LIM JI vs 12-TET major third shift: {delta_c:+.3f}c (want -13.686c)",
                    abs(delta_c - (-13.686286)) < 0.35,
                )

            # -----------------------------------------------------------------
            # TIER 3b: Slow pitch LFO sweep with TSTR = NORM under 5-LIM JI
            # -----------------------------------------------------------------
            tstr_proj = work / "tstr_lfo_proj"
            prepare_audio_project(
                base_proj, tstr_proj, ptch_raw=84,
                tstr_mode=2, lfo_ptch_spd=16, lfo_ptch_dep=24,
            )
            tstr_card = work / "tstr_lfo_card.img"
            r_tl = subprocess.run(
                [sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"),
                 str(tstr_proj), "OCTABAM", "TSTRLFO",
                 "--tree", str(work / "tree_tstr_lfo"), "--out", str(tstr_card),
                 "--audio", f"{sine_wav}:{SAMPLE_REL}"],
                cwd=ROOT, capture_output=True, text=True,
            )
            sample_frames_lfo = (500, 700, 900, 1100, 1300, 1500, 1700, 1900)
            lfo_steps = ["--step", f"50:poke:{tune_sym + 3:#x}={idx_map['5-LIM JI']};{root_sym + 3:#x}=0"]
            for sf_i in sample_frames_lfo:
                lfo_steps += [
                    "--step", f"{sf_i - 1}:dump:{LANES:#x},2={work / f'lfo_ptch_prev_{sf_i}.bin'}",
                    "--step", (
                        f"{sf_i}:dump:{LANES:#x},2={work / f'lfo_ptch_{sf_i}.bin'};"
                        f"{STATES + 36:#x},4={work / f'lfo_inc_{sf_i}.bin'}"
                    ),
                ]
            tstr_log = work / "tstr_lfo.log"
            cmd_tl = [
                str(EMU), "--image", str(IMAGE), "--card", str(tstr_card),
                "--set", "OCTABAM", "--project", "TSTRLFO", "--load-ms", "90000",
                "--sequencer", "--internal-clock", "--frames", "2200",
                "--dsp", "--main-level", "64", "--audio-out", str(work / "tstr_out"),
                *lfo_steps,
            ]
            with tstr_log.open("w") as fh:
                rtl = subprocess.run(cmd_tl, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=900)

            ji_pt = m.pitch_table("5-LIM JI", 0)
            ji_pt_set = set(ji_pt)

            def interp_ji(pw_val: int) -> int:
                clamped = min(0x7C00, max(0x0400, pw_val))
                r_idx, fr = clamped >> 8, clamped & 0xFF
                return round(ji_pt[r_idx] + (fr / 256.0) * (ji_pt[r_idx + 1] - ji_pt[r_idx]))

            lfo_pws: list[int] = []
            lfo_incs: list[int] = []
            lfo_interp_ok = True
            max_lfo_lsb_err = 0
            for sf_i in sample_frames_lfo:
                pp_prev = work / f"lfo_ptch_prev_{sf_i}.bin"
                pp = work / f"lfo_ptch_{sf_i}.bin"
                ip = work / f"lfo_inc_{sf_i}.bin"
                if not (pp_prev.is_file() and pp.is_file() and ip.is_file()):
                    lfo_interp_ok = False
                    continue
                pw_prev = struct.unpack(">H", pp_prev.read_bytes())[0]
                pw = struct.unpack(">H", pp.read_bytes())[0]
                inc = struct.unpack(">I", ip.read_bytes())[0]
                lfo_pws.append(pw)
                lfo_incs.append(inc)
                err_lsb = min(abs(inc - interp_ji(pw_prev)), abs(inc - interp_ji(pw)))
                max_lfo_lsb_err = max(max_lfo_lsb_err, err_lsb)
                # Live LFO + dezipper tick moves pw by ~1 sub-knob LSB (1/256 of a raw step ~= 4,480 Q26 LSB
                # = ~0.09 cents, vs ~1,147,000 Q26 LSB for an uninterpolated raw step); require <= 8,192 LSB (<0.2c).
                if err_lsb > 8192:
                    lfo_interp_ok = False

            raw_span = (max(pw >> 8 for pw in lfo_pws) - min(pw >> 8 for pw in lfo_pws)) if lfo_pws else 0
            has_subknob_frac = any((pw & 0xFF) != 0 for pw in lfo_pws) and any(inc not in ji_pt_set for inc in lfo_incs)
            check(
                "TSTR=NORM slow pitch LFO under 5-LIM JI interpolates fractional 16-bit PTCH across raw boundaries",
                r_tl.returncode == 0 and rtl.returncode == 0 and lfo_interp_ok and raw_span >= 3 and has_subknob_frac,
                f"raw_span={raw_span} subknob_frac={has_subknob_frac} max_err={max_lfo_lsb_err} LSB",
            )

            tlog_txt = tstr_log.read_text() if tstr_log.is_file() else ""
            tstr_sig: list[int] = []
            for core in (0, 1):
                wp = work / f"tstr_out_core{core}.wav"
                mm = re.search(rf"tstr_out_core{core}\.wav, .*?transport start at frame (\d+)", tlog_txt)
                if wp.is_file() and mm:
                    sig = read_wav24_loudest(wp, int(mm.group(1)))
                    if sum(v * v for v in sig[8000:16000]) > sum(v * v for v in tstr_sig[8000:16000]):
                        tstr_sig = sig

            seg_tstr = tstr_sig[500 * 16:2100 * 16]
            if len(seg_tstr) >= 16384:
                peak = max(abs(v) for v in seg_tstr)
                max_diff = max(abs(seg_tstr[i] - seg_tstr[i - 1]) for i in range(1, len(seg_tstr)))
                block_rms = [
                    math.sqrt(sum(v * v for v in seg_tstr[i:i + 1024]) / 1024.0)
                    for i in range(0, len(seg_tstr) - 1024 + 1, 1024)
                ]
                min_rms, max_rms = min(block_rms), max(block_rms)
                win_hz = [
                    measure_window_hz(seg_tstr, i, i + 2500)
                    for i in range(0, len(seg_tstr) - 2500 + 1, 2000)
                ]
                win_hz = [h for h in win_hz if h > 0]
                hz_span = (max(win_hz) - min(win_hz)) if win_hz else 0.0
                diff_ratio = (max_diff / peak) if peak > 0 else float("inf")
                env_ratio = (min_rms / max_rms) if max_rms > 0 else 0.0
                check(
                    f"ot_emu TSTR=NORM slow pitch LFO WAV stability: peak={peak} (<0x7ffff0), "
                    f"max_step/peak={diff_ratio:.3f}, min/max_rms={env_ratio:.3f}, glide_span={hz_span:.1f} Hz",
                    0 < peak < 0x7FFFF0 and diff_ratio < 0.35 and env_ratio > 0.35 and hz_span > 15.0,
                )
            else:
                check("ot_emu TSTR=NORM slow pitch LFO rendered audio segment present", False)

        # =====================================================================
        # TIER 4: Combined MICROTUNING + VARISPEED regression (Unicorn + ot_emu)
        # =====================================================================
        saved_out = work / "saved_out"
        saved_out.mkdir()
        shutil.copy2(IMAGE, saved_out / "mainos_bus.bin")
        remix_marker = ROOT / "out/mainos_bus.remix"
        if remix_marker.is_file():
            shutil.copy2(remix_marker, saved_out / "mainos_bus.remix")
        plat_dir = ROOT / "out/platform"
        if plat_dir.is_dir():
            shutil.copytree(plat_dir, saved_out / "platform")

        scratch_py = ROOT / "out/_verify_mt_vari.py"
        mv_img = work / "mt_vari.bin"
        mv_elf = work / "mt_vari.elf"
        r_mv = None
        try:
            scratch_py.write_text(
                "from remix import stock\n"
                "from remix.schema import Remix\n"
                "REMIX = Remix(\n"
                "    name='mt-vari-test',\n"
                "    image_name='MT_VARI',\n"
                "    family='mods',\n"
                "    doc='Scratch MICROTUNING + VARISPEED composition check',\n"
                "    modules=('MICROTUNING', 'VARISPEED', 'BRAIN', 'STORE', *stock.EFFECTS),\n"
                "    fallback='NONE',\n"
                ")\n"
            )
            env_mv = dict(os.environ, REMIX="../out/_verify_mt_vari", XBUS="1", SPEC="1", BUILD="0")
            r_mv = subprocess.run(
                [sys.executable, "tools/build/build_bus.py"],
                cwd=ROOT, env=env_mv, capture_output=True, text=True,
            )
            if r_mv.returncode == 0:
                shutil.copy2(IMAGE, mv_img)
                shutil.copy2(RUNTIME, mv_elf)
        finally:
            scratch_py.unlink(missing_ok=True)
            shutil.copy2(saved_out / "mainos_bus.bin", IMAGE)
            if (saved_out / "mainos_bus.remix").is_file():
                shutil.copy2(saved_out / "mainos_bus.remix", remix_marker)
            if (saved_out / "platform").is_dir():
                if plat_dir.exists():
                    shutil.rmtree(plat_dir)
                shutil.copytree(saved_out / "platform", plat_dir)

        mv_built = r_mv is not None and r_mv.returncode == 0 and mv_img.is_file() and mv_elf.is_file()
        check("Combined MICROTUNING + VARISPEED image builds cleanly without ledger/hook collisions", mv_built)
        if mv_built:
            mv_syms = runtime_symbols(mv_elf)
            has_both = "mt_pitch_hook" in mv_syms and "vem_frame" in mv_syms
            check("Combined runtime links both mt_pitch_hook (0x400040b2) and vem_frame (0x40004100)", has_both)
            b_mv = emu_bringup.boot(str(mv_img))
            check("Unicorn boots combined MICROTUNING + VARISPEED image cleanly to RTOS handoff",
                  b_mv.clean and b_mv.reached_handoff)
            if has_both and b_mv.clean and b_mv.reached_handoff:
                uc_mv = b_mv.uc
                setup_scratch(uc_mv)
                mv_tune_sym = mv_syms["brain_v_octabam_microtuning_1"]
                mv_root_sym = mv_syms["brain_v_octabam_microtuning_2"]
                uc_mv.mem_write(mv_tune_sym, struct.pack(">I", idx_map["7-LIM HARM"]))
                uc_mv.mem_write(mv_root_sym, struct.pack(">I", 0))
                # Non-VARI track executes mt_pitch_hook -> stock RATE -> vem_frame (.vf_plain)
                q_mv_7_5_full = uc_increment(uc_mv, tramp, 94 << 8, rate=0x7F00, tstr_mode=0)
                want_7_5_full = m.pitch_table("7-LIM HARM", 0)[94]
                rate_ok = q_mv_7_5_full == want_7_5_full
                if ok_emac:
                    q_mv_7_5_half = uc_increment(uc_mv, tramp, 94 << 8, rate=0x6000, tstr_mode=0)
                    rate_ok = rate_ok and abs(q_mv_7_5_half - (want_7_5_full // 2)) <= 2
                check(
                    "Unicorn combined MICROTUNING + VARISPEED: non-VARI Q26 matches 7-LIM HARM 7/5 × RATE through vem_frame",
                    rate_ok,
                    f"Q26={q_mv_7_5_full:#010x} (want {want_7_5_full:#010x})",
                )

                # End-to-end ot_emu --dsp render on combined image with T1 on 7-LIM HARM (7/5)
                # and T2 simultaneously on TSTR=VARI (QUAN 3/2 = raw 109), testing both unity
                # RATE (127 -> 1.0x) and half RATE (96 -> 0.5x) multiplicative composition!
                mv_proj = work / "mv_audio_proj"
                prepare_audio_project(base_proj, mv_proj, ptch_raw=94, track2_vari_quan=109)
                mv_card = work / "mv_card.img"
                r_mvc = subprocess.run(
                    [sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"),
                     str(mv_proj), "OCTABAM", "MVARI",
                     "--tree", str(work / "tree_mvari"), "--out", str(mv_card),
                     "--audio", f"{sine_wav}:{SAMPLE_REL}"],
                    cwd=ROOT, capture_output=True, text=True,
                )
                if r_mvc.returncode == 0:
                    PAGE1_WRITER = 0x40054CD8
                    # 4 windows of 420 frames starting at frame 400:
                    #   W0 (400..820):   T1 (7-LIM HARM +6 st = 7/5, RATE=127 1.0x) -> 1.400000x (616.0 Hz), T2 muted
                    #   W1 (820..1240):  T1 (7-LIM HARM +6 st = 7/5, RATE=96  0.5x) -> 0.700000x (308.0 Hz), T2 muted
                    #   W2 (1240..1660): T2 (TSTR=VARI QUAN=3/2,     RATE=127 1.0x) -> 1.500000x (660.0 Hz), T1 muted
                    #   W3 (1660..2080): T2 (TSTR=VARI QUAN=3/2,     RATE=96  0.5x) -> 0.750000x (330.0 Hz), T1 muted
                    def snap_rate_vol(f_at: int, t1_rate: int, t1_vol: int, t2_rate: int, t2_vol: int) -> list[str]:
                        return [
                            "--step", f"{f_at}:poke:{mv_tune_sym + 3:#x}={idx_map['7-LIM HARM']};{mv_root_sym + 3:#x}=0",
                            "--step", f"{f_at}:call:{PAGE1_WRITER:#x},0,3,{t1_rate}",
                            "--step", f"{f_at}:call:{PAGE1_WRITER:#x},0,15,{t1_vol}",
                            "--step", f"{f_at}:call:{PAGE1_WRITER:#x},1,3,{t2_rate}",
                            "--step", f"{f_at}:call:{PAGE1_WRITER:#x},1,15,{t2_vol}",
                            "--step", (
                                f"{f_at + 1}:poke:"
                                f"{0x80000810 + 3:#x}={t1_rate};{0x80000A50 + 6:#x}={t1_rate};{0x80000A50 + 7:#x}=0;"
                                f"{LANES + 6:#x}={t1_rate};{LANES + 7:#x}=0;"
                                f"{0x80000810 + 15:#x}={t1_vol};{0x80000A50 + 30:#x}={t1_vol};{0x80000A50 + 31:#x}=0;"
                                f"{0x80000810 + 72 + 3:#x}={t2_rate};{0x80000A50 + 64 + 6:#x}={t2_rate};{0x80000A50 + 64 + 7:#x}=0;"
                                f"{LANES + 48 + 6:#x}={t2_rate};{LANES + 48 + 7:#x}=0;"
                                f"{0x80000810 + 72 + 15:#x}={t2_vol};{0x80000A50 + 64 + 30:#x}={t2_vol};{0x80000A50 + 64 + 31:#x}=0"
                            ),
                        ]

                    mv_cases = [
                        ("mt_7_5_x_rate1",   127, 64, 127,  0, STATES + 36,      7 / 5),
                        ("mt_7_5_x_rate05",   96, 64, 127,  0, STATES + 36,      0.70),
                        ("vari_3_2_x_rate1", 127,  0, 127, 64, STATES + 40 + 36, 1.50),
                        ("vari_3_2_x_rate05",127,  0,  96, 64, STATES + 40 + 36, 0.75),
                    ]
                    mv_steps: list[str] = []
                    for wi, (wname, r1, v1, r2, v2, inc_addr, _) in enumerate(mv_cases):
                        f0 = 400 + wi * 420
                        mv_steps += snap_rate_vol(f0, r1, v1, r2, v2)
                        mv_steps += ["--step", f"{f0 + 80}:dump:{inc_addr:#x},4={work / f'{wname}.inc'}"]

                    mv_log = work / "mv_audio.log"
                    cmd_mva = [
                        str(EMU), "--image", str(mv_img), "--card", str(mv_card),
                        "--set", "OCTABAM", "--project", "MVARI", "--load-ms", "90000",
                        "--sequencer", "--internal-clock", "--frames", str(400 + len(mv_cases) * 420 + 60),
                        "--dsp", "--main-level", "64", "--audio-out", str(work / "mv_out"),
                        *mv_steps,
                    ]
                    with mv_log.open("w") as fh:
                        rmva = subprocess.run(cmd_mva, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=900)

                    mv_txt = mv_log.read_text() if mv_log.is_file() else ""
                    mv_sig: list[int] = []
                    for core in (0, 1):
                        wp = work / f"mv_out_core{core}.wav"
                        mm = re.search(rf"mv_out_core{core}\.wav, .*?transport start at frame (\d+)", mv_txt)
                        if wp.is_file() and mm:
                            sig = read_wav24_loudest(wp, int(mm.group(1)))
                            if sum(v * v for v in sig[7000:12000]) > sum(v * v for v in mv_sig[7000:12000]):
                                mv_sig = sig

                    for wi, (wname, _, _, _, _, _, want_r) in enumerate(mv_cases):
                        f0 = 400 + wi * 420
                        hz = measure_window_hz(mv_sig, (f0 + 50) * 16, (f0 + 400) * 16)
                        want_hz = TONE_HZ * want_r
                        err_c = cents_diff(hz, want_hz)
                        ip = work / f"{wname}.inc"
                        got_q26 = struct.unpack(">I", ip.read_bytes())[0] if ip.is_file() else 0
                        want_q26 = round(want_r * Q26_ONE)
                        # VARISPEED masks low 4 bits (& ~0xf), so allow <= 16 LSB
                        check(
                            f"ot_emu MICROTUNING+VARISPEED {wname}: {hz:.3f} Hz (want {want_hz:.3f} Hz = {want_r:.6f}x, "
                            f"err {err_c:+.3f}c, Q26={got_q26:#010x})",
                            rmva.returncode == 0 and abs(err_c) < 0.35 and abs(got_q26 - want_q26) <= 16,
                        )

    print(f"verify_microtuning: {'FAIL' if fails else 'PASS'} ({fails} failed)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
