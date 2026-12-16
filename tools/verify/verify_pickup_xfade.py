#!/usr/bin/env python3
"""Verify PICKUP XFADE (modules/pickup-xfade):

  1. Runtime symbols, build-resolved ARENA_BASE, and zero ledger collisions
     beside RECORDER LOOP FIX, octabam, octabam-verbs, and octabam-bus.
  2. Unicorn MCF5475 instruction-level unit suite executing the compiled
     ColdFire runtime across 16-bit and 24-bit multi-page arena buffers:
       - non-period-aligned initial take -> play crossfade (>65 dB HF click drop)
       - exact-period loop identity (<=1 LSB deviation)
       - mid-frame END clamp at 0x40006f90 (non-multiple-of-16 tail protection)
       - initial take -> overdub wrap (REC1 -> REC1) keep-gain fade-in
       - 20-pass overdub zero-gain-accumulation & C^2 seam-guard idempotence
       - strict non-Pickup machine isolation (STATIC/FLEX/THRU/NEIGHBOR untouched)
  3. Full-firmware ot_emu A/B port test (stock 1.40C vs built remix):
       - records a non-period-aligned 437.3 Hz stereo tone into a T1 Pickup
         Machine (REC1 -> REC2 play, plus REC1 -> REC1 overdub -> REC2 play)
       - measures loop-wrap sample jump, 4th-difference HF click transient in
         both the DRAM recorder arena and DSP56367 MAIN L/R output, and loop RMS.

    python3 tools/verify/verify_pickup_xfade.py [REMIX] [--keep]
"""
from __future__ import annotations

import argparse
import concurrent.futures
import math
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import toolpath  # noqa: E402,F401
from remix import arena, ledger, registry  # noqa: E402
sys.path.insert(0, str(ROOT / "tools/hw"))
import ot_project as op  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
STOCK_OS = ROOT / "out/raw/section_3_MAIN_OS.bin"
RUNTIME_ELF = ROOT / "out/platform/runtime/runtime.elf"
PY = ROOT / ".venv/bin/python3"
if not PY.is_file():
    PY = pathlib.Path(sys.executable)

OUT = ROOT / "out/verify_pickup_xfade"

NEED_SYMS = (
    "pxf_arm_stub",
    "pxf_idle_stub",
    "pxf_clamp_stub",
    "pxf_odub_wrap_stub",
    "pxf_frame_stub",
    "pxf_end_stub",
    "pxf_on_start",
    "pxf_on_odub_wrap",
    "pxf_on_punch_in_frame",
    "pxf_on_stop",
    "pxf_on_idle",
    "pxf_seam_guard",
    "pxf_arena_base",
    "pxf_any_active",
    "pxf_any_punch_in",
    "pxf_tracks",
)

# Stock 1.40C addresses used by 0x400068e4 and pickup_xfade.c
BANK_PTR       = 0x46C82456
UI_PART        = 0x100B14CF
REC_SETUP_SRAM = 0x80000CF4
INPUT_RING     = 0x80005660
INPUT_CURSOR   = 0x46104D00
POOL_CTL_BASE  = 0x46C922C4
PAGE_MAP_BASE  = 0x46C2E9C0
PAGE_STRIDE    = 14602
PAGE_BYTES     = 6144
REC_UNPACK_BUF = 0x8000644C
REC_MIX_BUF    = 0x800062CC
REC_FMT_24BIT  = 0x80000053


class Checker:
    def __init__(self):
        self.fails = 0

    def check(self, label: str, ok: bool, detail: str = "") -> bool:
        if not ok:
            self.fails += 1
        tag = "PASS" if ok else "FAIL"
        suffix = f" -- {detail}" if detail else ""
        print(f"  [{tag}] verify_pickup_xfade: {label}{suffix}", flush=True)
        return bool(ok)


def load_elf_sections_and_syms(elf_path: pathlib.Path):
    nm = subprocess.run(
        ["m68k-elf-nm", str(elf_path)], capture_output=True, text=True, cwd=ROOT, check=True
    ).stdout
    syms = {}
    for line in nm.splitlines():
        parts = line.split()
        if len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16)

    # Extract loadable section bytes via objcopy -O binary + readelf / objdump -h
    hdr = subprocess.run(
        ["m68k-elf-objdump", "-h", str(elf_path)], capture_output=True, text=True, cwd=ROOT, check=True
    ).stdout
    secs = []
    for line in hdr.splitlines():
        p = line.split()
        if len(p) >= 7 and p[0].isdigit():
            size = int(p[2], 16)
            vma = int(p[3], 16)
            if size > 0 and vma >= 0x40000000:
                secs.append((p[1], vma, size))
    blob_path = OUT / "_runtime.bin"
    subprocess.run(
        ["m68k-elf-objcopy", "-O", "binary", str(elf_path), str(blob_path)],
        cwd=ROOT, check=True,
    )
    base_vma = min(v for _, v, _ in secs)
    return syms, base_vma, blob_path.read_bytes()


def seam_metrics(samples: np.ndarray, window: int = 32):
    """Return (seam_jump, body_max_step, d4_seam, d4_body, spike_db) on a 1D loop."""
    n = len(samples)
    x = samples.astype(np.float64)
    seam_jump = abs(float(x[0] - x[-1]))
    ring = np.concatenate([x[-window:], x[:window]])
    d4_seam = float(np.max(np.abs(np.diff(ring[window - 8 : window + 8], n=4))))
    body = x[min(512, n // 4) : max(min(512, n // 4) + 512, (3 * n) // 4)]
    body_step = float(np.max(np.abs(np.diff(body))))
    d4_body = float(np.max(np.abs(np.diff(body, n=4))))
    spike_db = 20.0 * math.log10(max(d4_seam, 1e-9) / max(d4_body, 1e-9))
    return seam_jump, body_step, d4_seam, d4_body, spike_db


def run_unicorn_suite(chk: Checker, syms: dict[str, int], rt_base: int, rt_blob: bytes):
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn.m68k_const import (
        UC_CPU_M68K_CFV4E,
        UC_M68K_REG_A6,
        UC_M68K_REG_A7,
        UC_M68K_REG_D0,
        UC_M68K_REG_D4,
        UC_M68K_REG_PC,
    )

    arena_base = struct.unpack_from(">I", rt_blob, syms["pxf_arena_base"] - rt_base)[0]

    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    if hasattr(uc, "ctl_set_cpu_model"):
        uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)

    # Map regions needed by the unit and stubs:
    #   0x100b0000 (64 KB)  : CS1 UI_PART
    #   0x40000000 (1 MB)   : stock OS return sentinels
    #   0x400e0000 (1 MB)   : bank / Part machine bytes
    #   0x40a90000 (2 MB)   : runtime unit + test arena pages (blocks 1..120)
    #   0x46100000 (64 KB)  : INPUT_CURSOR
    #   0x46c20000 (1 MB)   : PAGE_MAP_BASE + BANK_PTR + POOL_CTL_BASE
    #   0x80000000 (128 KB) : on-chip SRAM + stack
    MAPS = (
        (0x100B0000, 0x10000),
        (0x40000000, 0x7000000),
        (0x80000000, 0x20000),
    )
    for maddr, msize in MAPS:
        uc.mem_map(maddr, msize)

    uc.mem_write(rt_base, rt_blob)

    SENTINEL = 0x4000FE00
    uc.mem_write(SENTINEL, b"\x4e\x71\x4e\x75")  # nop ; rts

    BANK0 = 0x400E21E0
    uc.mem_write(BANK_PTR, struct.pack(">I", BANK0))
    uc.mem_write(UI_PART, b"\x00")
    STACK_TOP = 0x8001F000

    def set_machine(track: int, mtype: int, part: int = 0):
        uc.mem_write(UI_PART, bytes([part & 3]))
        uc.mem_write(BANK0 + (part & 3) * 0x18B2 + 0x8EDA2 + track, bytes([mtype]))

    def set_rec_setup(track: int, fin: int = 0, fout: int = 0, part: int = 0):
        addr = REC_SETUP_SRAM + (part & 3) * 96 + track * 12
        buf = bytearray(12)
        buf[0] = 1  # INAB = A B
        buf[6] = fin
        buf[7] = fout
        uc.mem_write(addr, bytes(buf))

    def call_c(fn_addr: int, *args: int) -> int:
        sp = STACK_TOP
        for val in reversed(args):
            sp -= 4
            uc.mem_write(sp, struct.pack(">I", val & 0xFFFFFFFF))
        sp -= 4
        uc.mem_write(sp, struct.pack(">I", SENTINEL))
        uc.reg_write(UC_M68K_REG_A7, sp)
        uc.emu_start(fn_addr, SENTINEL, count=500000)
        return uc.reg_read(UC_M68K_REG_D0)

    def setup_arena_buffer(track: int, left: np.ndarray, right: np.ndarray, is16: bool, first_blk: int = 16):
        n = len(left)
        ctl = POOL_CTL_BASE + (128 + track) * 44
        flags = 0x00000003 if is16 else 0x00000001
        uc.mem_write(ctl, struct.pack(">5I", flags, 0, 0, 0, n))
        uc.mem_write(REC_FMT_24BIT, b"\x00" if is16 else b"\x01")
        fpp = 1536 if is16 else 1024
        npages = (n + fpp - 1) // fpp
        pmap_addr = PAGE_MAP_BASE + (track + 2) * PAGE_STRIDE * 2
        blks = [first_blk + p for p in range(npages)]
        uc.mem_write(pmap_addr, struct.pack(f">{npages}H", *blks))

        for p, blk in enumerate(blks):
            i0 = p * fpp
            i1 = min(n, i0 + fpp)
            page_buf = bytearray(PAGE_BYTES)
            if is16:
                for k, idx in enumerate(range(i0, i1)):
                    struct.pack_into(">hh", page_buf, k * 4, int(left[idx]), int(right[idx]))
            else:
                for k, idx in enumerate(range(i0, i1)):
                    lv = int(left[idx]) & 0xFFFFFF
                    rv = int(right[idx]) & 0xFFFFFF
                    page_buf[k * 6 : k * 6 + 3] = lv.to_bytes(3, "big")
                    page_buf[k * 6 + 3 : k * 6 + 6] = rv.to_bytes(3, "big")
            uc.mem_write(arena_base + blk * PAGE_BYTES, bytes(page_buf))
        return blks

    def read_arena_buffer(track: int, n: int, is16: bool):
        fpp = 1536 if is16 else 1024
        npages = (n + fpp - 1) // fpp
        pmap_addr = PAGE_MAP_BASE + (track + 2) * PAGE_STRIDE * 2
        blks = struct.unpack(f">{npages}H", bytes(uc.mem_read(pmap_addr, npages * 2)))
        out_l = np.zeros(n, dtype=np.int32)
        out_r = np.zeros(n, dtype=np.int32)
        for p, blk in enumerate(blks):
            raw = bytes(uc.mem_read(arena_base + blk * PAGE_BYTES, PAGE_BYTES))
            i0 = p * fpp
            i1 = min(n, i0 + fpp)
            if is16:
                for k, idx in enumerate(range(i0, i1)):
                    l, r = struct.unpack_from(">hh", raw, k * 4)
                    out_l[idx] = l
                    out_r[idx] = r
            else:
                for k, idx in enumerate(range(i0, i1)):
                    out_l[idx] = int.from_bytes(raw[k * 6 : k * 6 + 3], "big", signed=True)
                    out_r[idx] = int.from_bytes(raw[k * 6 + 3 : k * 6 + 6], "big", signed=True)
        return out_l, out_r

    def write_ring_block(blk: int, ab_l24: np.ndarray, ab_r24: np.ndarray):
        buf = bytearray(128)
        for i in range(16):
            struct.pack_into(">ii", buf, i * 8, int(ab_l24[i]) << 8, int(ab_r24[i]) << 8)
        uc.mem_write(INPUT_RING + ((blk & 7) << 8) + 128, bytes(buf))

    def make_rec_record(addr: int, initial: int = 1, wpos: int = 0, keep: int = 0,
                        inab_off: int = 16, incd_off: int = 0, src3: int = -1,
                        mask: int = 1, lat: int = 64, dir_rev: int = 0):
        rec = bytearray(84)
        rec[1] = dir_rev & 0xFF
        rec[2] = 1
        rec[3] = initial
        rec[4] = 1
        rec[8] = inab_off
        rec[9] = incd_off
        rec[10] = src3 & 0xFF
        struct.pack_into(">I", rec, 12, mask)
        struct.pack_into(">i", rec, 20, lat)
        struct.pack_into(">i", rec, 24, wpos)
        struct.pack_into(">i", rec, 64, keep)
        uc.mem_write(addr, bytes(rec))

    REC_ADDR = 0x80004F1C

    # ---- Test 2.1: 16-bit Multi-Page Non-Period-Aligned Take -> Play ----
    sr = 44100.0
    end_n = 4000  # spans 3 pages (1536, 1536, 928)
    freq = 437.3
    t_all = np.arange(end_n + 300, dtype=np.float64) / sr
    s16_l = np.round(20000.0 * np.sin(2.0 * np.pi * freq * t_all)).astype(np.int32)
    s16_r = np.round(20000.0 * np.cos(2.0 * np.pi * freq * t_all)).astype(np.int32)

    raw_j, body_step16, raw_d4, body_d4, raw_spike_db = seam_metrics(s16_l[:end_n])
    set_machine(0, 4)
    set_rec_setup(0, fin=0, fout=0)
    setup_arena_buffer(0, s16_l[:end_n], s16_r[:end_n], is16=True)
    make_rec_record(REC_ADDR, initial=1, wpos=0, keep=0, mask=1, lat=64)
    call_c(syms["pxf_on_start"], 0, REC_ADDR, 0)

    # Seed ring cursor = 4 so blocks 1, 2, 3, 4 hold post-roll samples END..END+63
    cur = 4
    uc.mem_write(INPUT_CURSOR, struct.pack(">I", cur))
    for b in range(4):
        s0 = end_n + b * 16
        write_ring_block((cur - 3 + b) & 7, s16_l[s0 : s0 + 16] << 8, s16_r[s0 : s0 + 16] << 8)
    call_c(syms["pxf_on_stop"], 0, end_n, 0, 0, 16, 0)

    # Stream remaining 12 frames (192 samples) via pxf_on_idle
    for f in range(12):
        cur = (cur + 1) & 7
        uc.mem_write(INPUT_CURSOR, struct.pack(">I", cur))
        s0 = end_n + 64 + f * 16
        write_ring_block(cur, s16_l[s0 : s0 + 16] << 8, s16_r[s0 : s0 + 16] << 8)
        call_c(syms["pxf_on_idle"], 0, 0, 16)

    got16_l, got16_r = read_arena_buffer(0, end_n, is16=True)
    xf_j, _, xf_d4, _, xf_spike_db = seam_metrics(got16_l)
    drop16_db = 20.0 * math.log10(raw_d4 / max(xf_d4, 1.0))
    chk.check(
        "Unicorn 16-bit multi-page initial take crossfade",
        xf_j <= body_step16 * 1.05 and drop16_db >= 65.0,
        f"jump {raw_j:.0f} -> {xf_j:.0f} LSB (body max {body_step16:.0f}), 4th-diff {raw_d4:.1f} -> {xf_d4:.1f} (-{drop16_db:.1f} dB)",
    )

    # ---- Test 2.2: 24-bit Multi-Page Non-Period-Aligned Take -> Play ----
    s24_l = np.round(5000000.0 * np.sin(2.0 * np.pi * freq * t_all)).astype(np.int32)
    s24_r = np.round(5000000.0 * np.cos(2.0 * np.pi * freq * t_all)).astype(np.int32)
    raw24_j, body_step24, raw24_d4, _, _ = seam_metrics(s24_l[:end_n])
    setup_arena_buffer(0, s24_l[:end_n], s24_r[:end_n], is16=False, first_blk=40)
    make_rec_record(REC_ADDR, initial=1, wpos=0, keep=0, mask=1, lat=64)
    call_c(syms["pxf_on_start"], 0, REC_ADDR, 0)
    cur = 4
    uc.mem_write(INPUT_CURSOR, struct.pack(">I", cur))
    for b in range(4):
        s0 = end_n + b * 16
        write_ring_block((cur - 3 + b) & 7, s24_l[s0 : s0 + 16], s24_r[s0 : s0 + 16])
    call_c(syms["pxf_on_stop"], 0, end_n, 0, 0, 16, 0)
    for f in range(12):
        cur = (cur + 1) & 7
        uc.mem_write(INPUT_CURSOR, struct.pack(">I", cur))
        s0 = end_n + 64 + f * 16
        write_ring_block(cur, s24_l[s0 : s0 + 16], s24_r[s0 : s0 + 16])
        call_c(syms["pxf_on_idle"], 0, 0, 16)
    got24_l, _ = read_arena_buffer(0, end_n, is16=False)
    xf24_j, _, xf24_d4, _, _ = seam_metrics(got24_l)
    drop24_db = 20.0 * math.log10(raw24_d4 / max(xf24_d4, 1.0))
    chk.check(
        "Unicorn 24-bit multi-page initial take crossfade",
        xf24_j <= body_step24 * 1.05 and drop24_db >= 75.0,
        f"jump {raw24_j:.0f} -> {xf24_j:.0f} LSB, 4th-diff {raw24_d4:.1f} -> {xf24_d4:.1f} (-{drop24_db:.1f} dB)",
    )

    # ---- Test 2.3: Exact-Period 441.0 Hz Loop Identity (<= 1 LSB) ----
    p_freq = 441.0  # 100 samples/period -> 4000 samples = exact 40 periods
    p_l = np.round(20000.0 * np.sin(2.0 * np.pi * p_freq * t_all)).astype(np.int32)
    p_r = np.round(20000.0 * np.cos(2.0 * np.pi * p_freq * t_all)).astype(np.int32)
    setup_arena_buffer(0, p_l[:end_n], p_r[:end_n], is16=True)
    make_rec_record(REC_ADDR, initial=1, wpos=0, keep=0, mask=1, lat=64)
    call_c(syms["pxf_on_start"], 0, REC_ADDR, 0)
    cur = 4
    uc.mem_write(INPUT_CURSOR, struct.pack(">I", cur))
    for b in range(4):
        s0 = end_n + b * 16
        write_ring_block((cur - 3 + b) & 7, p_l[s0 : s0 + 16] << 8, p_r[s0 : s0 + 16] << 8)
    call_c(syms["pxf_on_stop"], 0, end_n, 0, 0, 16, 0)
    for f in range(12):
        cur = (cur + 1) & 7
        uc.mem_write(INPUT_CURSOR, struct.pack(">I", cur))
        s0 = end_n + 64 + f * 16
        write_ring_block(cur, p_l[s0 : s0 + 16] << 8, p_r[s0 : s0 + 16] << 8)
        call_c(syms["pxf_on_idle"], 0, 0, 16)
    id_l, id_r = read_arena_buffer(0, end_n, is16=True)
    max_id_err = max(int(np.max(np.abs(id_l - p_l[:end_n]))), int(np.max(np.abs(id_r - p_r[:end_n]))))
    chk.check(
        "Unicorn exact-period loop bit-exact identity",
        max_id_err <= 1,
        f"max sample difference across {end_n} frames = {max_id_err} LSB",
    )

    # ---- Test 2.4: Mid-Frame END Clamp Stub (0x40006f90, 82,687 samples @ 128 BPM) ----
    uc.mem_write(0x40006FB0, b"\x4e\x71")
    uc.mem_write(0x40006F96, b"\x4e\x71")
    sp_test = STACK_TOP - 256
    fp_test = REC_ADDR
    rec_mid = bytearray(84)
    rec_mid[3] = 1  # initial take
    rec_mid[4] = 1  # ending into PLAY
    struct.pack_into(">i", rec_mid, 24, 82672)  # write_pos
    struct.pack_into(">i", rec_mid, 32, 82687)  # END = 82672 + 15
    uc.mem_write(fp_test, bytes(rec_mid))
    uc.mem_write(sp_test + 128, struct.pack(">i", -1))  # is_pickup = -1
    uc.mem_write(sp_test + 48, struct.pack(">i", 16))   # count = 16
    uc.reg_write(UC_M68K_REG_A7, sp_test)
    uc.reg_write(UC_M68K_REG_A6, fp_test)
    uc.emu_start(syms["pxf_clamp_stub"], 0x40006FB0, count=200)
    clamped_cnt = struct.unpack(">i", bytes(uc.mem_read(sp_test + 48, 4)))[0]

    # Non-Pickup at 0x40006f90 must jump to 0x40006f96 with sp@(48) untouched
    uc.mem_write(sp_test + 128, struct.pack(">i", 0))
    uc.mem_write(sp_test + 48, struct.pack(">i", 16))
    uc.emu_start(syms["pxf_clamp_stub"], 0x40006F96, count=200)
    non_pkp_cnt = struct.unpack(">i", bytes(uc.mem_read(sp_test + 48, 4)))[0]
    chk.check(
        "Unicorn mid-frame END clamp stub (0x40006f90)",
        clamped_cnt == 15 and non_pkp_cnt == 16 and uc.reg_read(UC_M68K_REG_PC) == 0x40006F96,
        f"Pickup 82672..82687 clamped count 16 -> {clamped_cnt}; non-Pickup stayed {non_pkp_cnt} -> 0x40006f96",
    )

    # ---- Test 2.5: Initial Take -> Overdub Wrap (REC1 -> REC1 at 0x400070da) ----
    uc.mem_write(0x400070E0, b"\x4e\x71")
    set_machine(0, 4)
    setup_arena_buffer(0, s16_l[:end_n], s16_r[:end_n], is16=True)
    make_rec_record(REC_ADDR, initial=1, wpos=0, keep=0, mask=1, lat=64)
    call_c(syms["pxf_on_start"], 0, REC_ADDR, 0)

    uc.mem_write(sp_test + 136, struct.pack(">I", 0))  # track 0
    uc.reg_write(UC_M68K_REG_A7, sp_test)
    uc.reg_write(UC_M68K_REG_A6, REC_ADDR)
    uc.reg_write(UC_M68K_REG_D4, end_n)
    uc.emu_start(syms["pxf_odub_wrap_stub"], 0x400070E0, count=200000)

    faded_l, _ = read_arena_buffer(0, end_n, is16=True)
    # Stock subsequently adds live overdub u(END + k) to buf[0..255]:
    stock_odub = s16_l[:end_n].copy()
    stock_odub[:256] = np.clip(stock_odub[:256] + s16_l[end_n : end_n + 256], -32768, 32767)
    pxf_odub = faded_l.copy()
    pxf_odub[:256] = np.clip(pxf_odub[:256] + s16_l[end_n : end_n + 256], -32768, 32767)
    _, _, st_od_d4, _, _ = seam_metrics(stock_odub)
    od_j, _, pxf_od_d4, _, _ = seam_metrics(pxf_odub)
    od_drop_db = 20.0 * math.log10(st_od_d4 / max(pxf_od_d4, 1.0))
    chk.check(
        "Unicorn initial-take -> overdub wrap (0x400070da)",
        od_j <= body_step16 * 1.05 and od_drop_db >= 55.0,
        f"overdub wrap 4th-diff {st_od_d4:.1f} -> {pxf_od_d4:.1f} (-{od_drop_db:.1f} dB), jump={od_j:.0f} LSB",
    )

    # ---- Test 2.6: 20-Pass Overdub Zero-Gain-Accumulation & Seam-Guard Idempotence ----
    base_loop = p_l[:end_n].copy()
    setup_arena_buffer(0, base_loop, base_loop, is16=True)
    # (a) 20 overdub punch-in / punch-out cycles with silent live input: 0 LSB drift
    uc.mem_write(INPUT_RING, bytes(2048))
    seg_addr = 0x8001A000
    for _ in range(20):
        make_rec_record(REC_ADDR, initial=0, wpos=0, keep=-0x20000000, mask=1, lat=64)
        call_c(syms["pxf_on_start"], 0, REC_ADDR, 0)
        for f in range(16):
            idx0 = f * 16
            # Unpack existing 16 samples to REC_UNPACK_BUF & REC_MIX_BUF (silent input: mixed == orig)
            cur_l, cur_r = read_arena_buffer(0, end_n, is16=True)
            ubuf = bytearray(128)
            for i in range(16):
                struct.pack_into(">ii", ubuf, i * 8, int(cur_l[idx0 + i]) << 16, int(cur_r[idx0 + i]) << 16)
            uc.mem_write(REC_UNPACK_BUF, bytes(ubuf))
            uc.mem_write(REC_MIX_BUF, bytes(ubuf))
            blk0 = 16 + ((idx0) // 1536)
            off0 = (idx0 % 1536) * 4
            uc.mem_write(seg_addr, struct.pack(">Ii", arena_base + blk0 * PAGE_BYTES + off0, 16))
            call_c(syms["pxf_on_punch_in_frame"], 0, 1, seg_addr)
        call_c(syms["pxf_on_stop"], 0, 0, 0, 0, 16, 0)
        for _ in range(12):
            call_c(syms["pxf_on_idle"], 0, 0, 16)

    after20_silent_l, _ = read_arena_buffer(0, end_n, is16=True)
    silent_drift = int(np.max(np.abs(after20_silent_l - base_loop)))

    # (b) 1 full-loop periodic overdub pass: punch-in alpha_k + punch-out (1 - alpha_k) == 1.000000
    layer = (p_l[: end_n + 300] // 4).astype(np.int32)  # 5000 peak so base + layer = 25000 (no clip)
    setup_arena_buffer(0, base_loop, base_loop, is16=True)
    make_rec_record(REC_ADDR, initial=0, wpos=0, keep=-0x20000000, mask=1, lat=64)
    call_c(syms["pxf_on_start"], 0, REC_ADDR, 0)
    # Simulate stock writing base + layer across 0..end_n-1, with punch-in tapering first 256 frames
    full_sum = base_loop + layer[:end_n]
    setup_arena_buffer(0, full_sum, full_sum, is16=True)
    for f in range(16):
        idx0 = f * 16
        ubuf = bytearray(128)
        mbuf = bytearray(128)
        for i in range(16):
            struct.pack_into(">ii", ubuf, i * 8, int(base_loop[idx0 + i]) << 16, int(base_loop[idx0 + i]) << 16)
            struct.pack_into(">ii", mbuf, i * 8, int(full_sum[idx0 + i]) << 16, int(full_sum[idx0 + i]) << 16)
        uc.mem_write(REC_UNPACK_BUF, bytes(ubuf))
        uc.mem_write(REC_MIX_BUF, bytes(mbuf))
        blk0 = 16 + (idx0 // 1536)
        off0 = (idx0 % 1536) * 4
        uc.mem_write(seg_addr, struct.pack(">Ii", arena_base + blk0 * PAGE_BYTES + off0, 16))
        call_c(syms["pxf_on_punch_in_frame"], 0, 1, seg_addr)
    # Now punch out at wpos = 0 (END -> 0) with live continuation layer[end_n..end_n+255]
    cur = 4
    uc.mem_write(INPUT_CURSOR, struct.pack(">I", cur))
    for b in range(4):
        s0 = end_n + b * 16
        write_ring_block((cur - 3 + b) & 7, layer[s0 : s0 + 16] << 8, layer[s0 : s0 + 16] << 8)
    call_c(syms["pxf_on_stop"], 0, 0, 0, 0, 16, 0)
    for f in range(12):
        cur = (cur + 1) & 7
        uc.mem_write(INPUT_CURSOR, struct.pack(">I", cur))
        s0 = end_n + 64 + f * 16
        write_ring_block(cur, layer[s0 : s0 + 16] << 8, layer[s0 : s0 + 16] << 8)
        call_c(syms["pxf_on_idle"], 0, 0, 16)
    unity_odub_l, _ = read_arena_buffer(0, end_n, is16=True)
    unity_err = int(np.max(np.abs(unity_odub_l - full_sum)))

    # (c) 20-pass pxf_seam_guard idempotence on a hard step buffer
    setup_arena_buffer(0, s16_l[:end_n], s16_r[:end_n], is16=True)
    call_c(syms["pxf_seam_guard"], 0)
    guard_pass1_l, guard_pass1_r = read_arena_buffer(0, end_n, is16=True)
    _, _, g1_d4, _, _ = seam_metrics(guard_pass1_l)
    guard_drop_db = 20.0 * math.log10(raw_d4 / max(g1_d4, 1.0))
    for _ in range(19):
        call_c(syms["pxf_seam_guard"], 0)
    guard_pass20_l, guard_pass20_r = read_arena_buffer(0, end_n, is16=True)
    guard_idemp_diff = max(
        int(np.max(np.abs(guard_pass20_l - guard_pass1_l))),
        int(np.max(np.abs(guard_pass20_r - guard_pass1_r))),
    )
    chk.check(
        "Unicorn 20-pass overdub unity gain & C^2 seam-guard idempotence",
        silent_drift == 0 and unity_err <= 1 and guard_drop_db >= 45.0 and guard_idemp_diff == 0,
        f"20-pass silent drift={silent_drift} LSB, partition-of-unity err={unity_err} LSB, guard -{guard_drop_db:.1f} dB (passes 2..20 diff={guard_idemp_diff} LSB)",
    )

    # ---- Test 2.7: Strict Non-Pickup Isolation (STATIC=0, FLEX=1, THRU=2, NEIGHBOR=3) ----
    non_pickup_diffs = 0
    for mtype in (0, 1, 2, 3):
        set_machine(0, mtype)
        setup_arena_buffer(0, s16_l[:end_n], s16_r[:end_n], is16=True)
        make_rec_record(REC_ADDR, initial=1, wpos=0, keep=0, mask=1, lat=64)
        call_c(syms["pxf_on_start"], 0, REC_ADDR, 0)
        call_c(syms["pxf_on_odub_wrap"], 0, end_n)
        call_c(syms["pxf_on_stop"], 0, end_n, 0, 0, 16, 0)
        call_c(syms["pxf_on_idle"], 0, 0, 16)
        call_c(syms["pxf_seam_guard"], 0)
        chk_l, chk_r = read_arena_buffer(0, end_n, is16=True)
        non_pickup_diffs += int(np.max(np.abs(chk_l - s16_l[:end_n])))
        non_pickup_diffs += int(np.max(np.abs(chk_r - s16_r[:end_n])))
    chk.check(
        "Unicorn non-Pickup isolation (STATIC, FLEX, THRU, NEIGHBOR)",
        non_pickup_diffs == 0,
        f"max modified sample across all 4 non-Pickup machine types = {non_pickup_diffs} LSB",
    )


def stage_pickup_card(image: pathlib.Path, work: pathlib.Path) -> pathlib.Path:
    fresh = work / "_fresh"
    r = subprocess.run(
        [str(PY), str(ROOT / "tools/hw/ot_fresh.py"), "--image", str(image), "--out", str(fresh)],
        cwd=ROOT, capture_output=True, text=True,
    )
    if r.returncode:
        sys.exit(f"verify_pickup_xfade: ot_fresh failed:\n{(r.stdout + r.stderr)[-1500:]}")
    proj = work / "PROJ"
    shutil.copytree(fresh / "image/NOPROJ", proj)

    def edit_bank(data):
        for p in range(op.NPARTS_ALL):
            part = op.PART_BASE + p * op.PART_STRIDE
            # T1 = PICKUP (4) assigned to recorder buffer R1 (slot 128), T2 = FLEX (1, control)
            data[part + op.MTYPE_OFF + 0] = 4
            data[part + 0x2D3 + 0 * 5 + op.SLOT_KIND["pickup"]] = 0x80 + 0
            data[part + op.MTYPE_OFF + 1] = 1
            rec = part + op.REC_SETUP_OFF + 0 * 12
            data[rec + op.REC_FIELDS.index("INAB")] = 1   # A B stereo
            data[rec + op.REC_FIELDS.index("INCD")] = 0
            data[rec + op.REC_FIELDS.index("SRC3")] = 0
            data[rec + op.REC_FIELDS.index("RLEN")] = 64  # MAX
            data[rec + op.REC_FIELDS.index("TRIG")] = 1   # ONE2 (Pickup default)
            data[rec + op.REC_FIELDS.index("LOOP")] = 1
            data[rec + op.REC_FIELDS.index("FIN")] = 0
            data[rec + op.REC_FIELDS.index("FOUT")] = 0

    for b in (1, 2):
        op._bank_write(proj, b, edit_bank, guard=False)

    for suf in ("work", "strd"):
        pf = proj / f"project.{suf}"
        if pf.is_file():
            raw = pf.read_bytes().replace(b"MIDI_CLOCK_RECEIVE=1", b"MIDI_CLOCK_RECEIVE=0")
            pf.write_bytes(raw)

    card = work / "card.img"
    r = subprocess.run(
        [str(PY), str(ROOT / "tools/emu/ot_emu/stage_card.py"),
         str(proj), "OCTABAM", "PKP", "--tree", str(work / "tree"), "--out", str(card)],
        cwd=ROOT, capture_output=True, text=True,
    )
    if r.returncode:
        sys.exit(f"verify_pickup_xfade: stage_card failed:\n{(r.stdout + r.stderr)[-1500:]}")
    return card


def write_test_input_wav(path: pathlib.Path, sr: int = 44100, seconds: int = 8):
    nframes = sr * seconds
    t = np.arange(nframes, dtype=np.float64) / sr
    # Non-period-aligned 437.3 Hz sine on A (L) and 311.7 Hz sine on B (R) at -6 dBFS
    sig_a = np.round(16384.0 * np.sin(2.0 * np.pi * 437.3 * t)).astype(np.int16)
    sig_b = np.round(16384.0 * np.sin(2.0 * np.pi * 311.7 * t)).astype(np.int16)
    inter = np.zeros((nframes, 4), dtype=np.int16)
    inter[:, 2] = sig_a  # Input A
    inter[:, 3] = sig_b  # Input B
    with wave.open(str(path), "wb") as w:
        w.setnchannels(4)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(inter.tobytes())


def run_emu_case(tag: str, image: pathlib.Path, card: pathlib.Path, in_wav: pathlib.Path,
                 arena_base: int, page_count: int, script_lines: list[str], work: pathlib.Path):
    cdir = work / tag
    cdir.mkdir(parents=True, exist_ok=True)
    script = cdir / "run.script"
    script.write_text("\n".join(script_lines) + "\n")

    ctl1 = POOL_CTL_BASE + 128 * 44
    pmap1 = PAGE_MAP_BASE + (0 + 2) * PAGE_STRIDE * 2
    n_blks = 88
    first_blk = page_count - n_blks + 1

    dumps = {
        "ctl": (ctl1, 44),
        "pmap": (pmap1, 256),
        "arena_top": (arena_base + first_blk * PAGE_BYTES, n_blks * PAGE_BYTES),
    }
    dump_arg = ";".join(f"{a:#x},{n}={cdir / (k + '.bin')}" for k, (a, n) in dumps.items())
    cmd = [
        str(EMU),
        "--audio-out", str(cdir / "aud"),
        "--audio-in", str(in_wav),
        "--image", str(image),
        "--card", str(card),
        "--set", "OCTABAM", "--project", "PKP",
        "--load-ms", "90000", "--mkii", "--dsp", "--internal-clock", "--main-level", "64",
        "--live-script", str(script),
        "--mem-dump", dump_arg,
    ]
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    (cdir / "emu.log").write_text(res.stdout + res.stderr)
    if res.returncode != 0:
        sys.exit(f"verify_pickup_xfade: ot_emu {tag} failed (rc={res.returncode}):\n{(res.stdout + res.stderr)[-1500:]}")

    ctl = (cdir / "ctl.bin").read_bytes()
    flags, _, _, _, length = struct.unpack_from(">5I", ctl, 0)
    pmap = struct.unpack_from(">64H", (cdir / "pmap.bin").read_bytes(), 0)
    arena_top = (cdir / "arena_top.bin").read_bytes()
    is16 = bool(flags & 2)
    fpp = 1536 if is16 else 1024
    bpf = 4 if is16 else 6

    buf_l = np.zeros(length, dtype=np.int32)
    buf_r = np.zeros(length, dtype=np.int32)
    for idx in range(length):
        pg, off = divmod(idx, fpp)
        blk = pmap[pg]
        boff = (blk - first_blk) * PAGE_BYTES + off * bpf
        if is16:
            l, r = struct.unpack_from(">hh", arena_top, boff)
        else:
            l = int.from_bytes(arena_top[boff : boff + 3], "big", signed=True)
            r = int.from_bytes(arena_top[boff + 3 : boff + 6], "big", signed=True)
        buf_l[idx] = l
        buf_r[idx] = r

    # Read DSP core 0 MAIN L/R (ring words 2 and 3)
    with wave.open(str(cdir / "aud_core0.wav"), "rb") as w:
        nf, nc = w.getnframes(), w.getnchannels()
        raw = w.readframes(nf)
    arr = np.frombuffer(raw, dtype=np.uint8).reshape(nf, nc, 3)
    main_l = (arr[:, 2, 0].astype(np.int32)
              | (arr[:, 2, 1].astype(np.int32) << 8)
              | (arr[:, 2, 2].astype(np.int32) << 16))
    main_l = np.where(main_l >= 0x800000, main_l - 0x1000000, main_l)
    return length, buf_l, buf_r, main_l


def run_port_ab(chk: Checker, built_image: pathlib.Path, moved_arena_base: int):
    if not EMU.is_file() or not STOCK_OS.is_file():
        print("  [SKIP] verify_pickup_xfade: no ot_emu or stock image for port A/B")
        return

    moved_pages = arena.PAGES - (moved_arena_base - arena.BASE) // PAGE_BYTES
    in_wav = OUT / "in4.wav"
    write_test_input_wav(in_wav)

    # Stage cards for stock and remix
    card_stock = stage_pickup_card(STOCK_OS, OUT / "card_stock")
    card_pxf   = stage_pickup_card(built_image, OUT / "card_pxf")

    # Under --live-script (without --sequencer), ot_emu skips setMainLevelLive(64),
    # leaving 0x80003c60..0x80003c87 zeroed; seed stock level-64 main gain words (0xbf7fc081).
    gain_poke = ";".join(f"{0x80003C60 + i:#x}={b:#x}" for i, b in enumerate(b"\xbf\x7f\xc0\x81" * 10))

    # Scenario 1: Dismiss clock dialog (YES 0x31 @ 120ms), seed main gain (200ms), start transport
    # (PLAY 0x3f @ 280ms), record Pickup initial take REC1 (0x2b @ 500ms) -> close into looping
    # playback REC2 (0x2c @ 1537ms -> ~1.037s loop, wraps 3x by 4900ms).
    take_play_script = [
        "120 key 0x31 down",
        "180 key 0x31 up",
        f"200 poke {gain_poke}",
        "280 key 0x3f down",
        "340 key 0x3f up",
        "500 key 0x2b down",
        "560 key 0x2b up",
        "1537 key 0x2c down",
        "1597 key 0x2c up",
        "4900 quit",
    ]

    # Scenario 2: Initial take REC1 @ 500ms -> Overdub REC1 @ 1537ms -> Play REC2 @ 2950ms -> quit @ 5200ms
    take_odub_script = [
        "120 key 0x31 down",
        "180 key 0x31 up",
        f"200 poke {gain_poke}",
        "280 key 0x3f down",
        "340 key 0x3f up",
        "500 key 0x2b down",
        "560 key 0x2b up",
        "1537 key 0x2b down",
        "1597 key 0x2b up",
        "2950 key 0x2c down",
        "3010 key 0x2c up",
        "5200 quit",
    ]

    jobs = [
        ("stock_play", STOCK_OS,    card_stock, arena.BASE,       arena.PAGES, take_play_script),
        ("pxf_play",   built_image, card_pxf,   moved_arena_base, moved_pages, take_play_script),
        ("pxf_odub",   built_image, card_pxf,   moved_arena_base, moved_pages, take_odub_script),
    ]
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futs = {
            tag: pool.submit(run_emu_case, tag, img, crd, in_wav, abase, pcnt, scr, OUT)
            for tag, img, crd, abase, pcnt, scr in jobs
        }
        for tag, fut in futs.items():
            results[tag] = fut.result()

    len_st, st_l, st_r, main_st = results["stock_play"]
    len_px, px_l, px_r, main_px = results["pxf_play"]

    st_j_l, st_bstep_l, st_d4_l, st_bd4_l, _ = seam_metrics(st_l)
    px_j_l, px_bstep_l, px_d4_l, px_bd4_l, _ = seam_metrics(px_l)
    st_j_r, st_bstep_r, st_d4_r, _, _        = seam_metrics(st_r)
    px_j_r, px_bstep_r, px_d4_r, _, _        = seam_metrics(px_r)

    drop_l_db = 20.0 * math.log10(st_d4_l / max(px_d4_l, 1.0))
    drop_r_db = 20.0 * math.log10(st_d4_r / max(px_d4_r, 1.0))

    rms_st = float(np.sqrt(np.mean(st_l.astype(np.float64) ** 2)))
    rms_px = float(np.sqrt(np.mean(px_l.astype(np.float64) ** 2)))
    rms_diff_db = abs(20.0 * math.log10(max(rms_px, 1e-9) / max(rms_st, 1e-9)))

    chk.check(
        "ot_emu Pickup take->play loop length & RMS integrity",
        len_st == len_px and len_px > 40000 and rms_diff_db < 0.1,
        f"length stock={len_st} vs pxf={len_px} frames, RMS diff={rms_diff_db:.4f} dB",
    )
    chk.check(
        "ot_emu Pickup take->play seam click suppression (L: 437.3 Hz, R: 311.7 Hz)",
        (st_j_l > 15000 and px_j_l <= px_bstep_l * 1.05 and drop_l_db >= 50.0
         and px_j_r <= px_bstep_r * 1.05 and drop_r_db >= 50.0),
        f"L jump {st_j_l:.0f}->{px_j_l:.0f} LSB (-{drop_l_db:.1f} dB 4th-diff: {st_d4_l:.0f}->{px_d4_l:.1f}); "
        f"R jump {st_j_r:.0f}->{px_j_r:.0f} LSB (-{drop_r_db:.1f} dB: {st_d4_r:.0f}->{px_d4_r:.1f})",
    )

    # Check DSP56367 MAIN L audio-out playback after take closes (skipping first 1.8 s of recording/arming)
    nz_st = np.flatnonzero(np.abs(main_st) > 200)
    nz_px = np.flatnonzero(np.abs(main_px) > 200)
    if len(nz_st) > 10000 and len(nz_px) > 10000:
        p0 = max(int(nz_st[0]), int(nz_px[0])) + 22050
        d4_main_st = float(np.max(np.abs(np.diff(main_st[p0:].astype(np.float64), n=4))))
        d4_main_px = float(np.max(np.abs(np.diff(main_px[p0:].astype(np.float64), n=4))))
        main_drop_db = 20.0 * math.log10(max(d4_main_st, 1.0) / max(d4_main_px, 1.0))
        chk.check(
            "ot_emu DSP56367 MAIN L rendered loop-wrap click reduction",
            main_drop_db >= 20.0,
            f"MAIN L steady-loop max 4th-diff stock={d4_main_st:.0f} -> pxf={d4_main_px:.0f} (-{main_drop_db:.1f} dB)",
        )

    # Scenario 2 check: initial take (500..1537ms) -> overdub (1537..2950ms = ~1.363 loops) -> play:
    #   - Samples ~0..16511 accumulate 3 passes (vector gain |1 + e^{j*phi} + e^{j*2*phi}|)
    #   - Mid-loop REC2 punch-out around ~16512 tapers cleanly into 2-pass body (~16768..len_od-1,
    #     vector gain |1 + e^{j*phi}|) with zero 16-sample muted gap or click anywhere in the buffer.
    len_od, od_l, od_r, _ = results["pxf_odub"]
    od_j_l, od_bstep_l, od_d4_l, od_bd4_l, od_spike_l = seam_metrics(od_l)
    max_body_d4 = float(np.max(np.abs(np.diff(od_l.astype(np.float64), n=4))))
    phase_shift = 2.0 * math.pi * 437.3 * len_od / 44100.0
    z1 = complex(math.cos(phase_shift), math.sin(phase_shift))
    exp_rms_3p = rms_px * abs(1.0 + z1 + z1 * z1)
    exp_rms_2p = rms_px * abs(1.0 + z1)
    rms_3p = float(np.sqrt(np.mean(od_l[1024:15000].astype(np.float64) ** 2)))
    rms_2p = float(np.sqrt(np.mean(od_l[18000 : len_od - 1024].astype(np.float64) ** 2)))
    err_3p_db = abs(20.0 * math.log10(max(rms_3p, 1e-9) / max(exp_rms_3p, 1e-9)))
    err_2p_db = abs(20.0 * math.log10(max(rms_2p, 1e-9) / max(exp_rms_2p, 1e-9)))
    chk.check(
        "ot_emu Pickup REC1->REC1 overdub->REC2 play seam, mid-loop punch-out & unity-gain accuracy",
        (len_od > 40000 and od_j_l <= od_bstep_l * 1.15 and od_spike_l <= 12.0
         and max_body_d4 <= 600.0 and err_3p_db <= 0.35 and err_2p_db <= 0.35),
        f"length={len_od}, wrap jump={od_j_l:.0f} LSB, full-buffer max d4={max_body_d4:.1f} LSB, "
        f"3-pass err={err_3p_db:.2f} dB, 2-pass err={err_2p_db:.2f} dB",
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "pickup-xfade"))
    ap.add_argument("--keep", action="store_true", help="reuse out/mainos_bus.bin as built")
    args = ap.parse_args(argv)

    remix = registry.remix(args.remix)
    if "PICKUP XFADE" not in remix.modules:
        print(f"  [ -- ] verify_pickup_xfade: {args.remix} carries no PICKUP XFADE")
        return 0

    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True, exist_ok=True)

    if not args.keep or not (ROOT / "out/mainos_bus.bin").is_file() or not RUNTIME_ELF.is_file():
        env = dict(os.environ, REMIX=args.remix, XBUS="1", SPEC="1")
        env.setdefault("BUILD", "0")
        r = subprocess.run(
            [sys.executable, str(ROOT / "tools/build/build_bus.py")],
            env=env, capture_output=True, text=True, cwd=ROOT,
        )
        if r.returncode:
            sys.exit(f"verify_pickup_xfade: building {args.remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")

    built_image = OUT / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", built_image)

    chk = Checker()

    # 1. Symbols, ARENA_BASE, and ledger compatibility
    syms, rt_base, rt_blob = load_elf_sections_and_syms(RUNTIME_ELF)
    missing = [s for s in NEED_SYMS if s not in syms]
    chk.check("runtime exports all PICKUP XFADE symbols", not missing,
              "OK" if not missing else f"missing {missing}")

    pxf_abase = struct.unpack_from(">I", rt_blob, syms["pxf_arena_base"] - rt_base)[0]
    img_bytes = built_image.read_bytes()
    # Compare with stock 0x400072a8 operand (one of arena.BASE_SITES + 2)
    os_abase = struct.unpack_from(">I", img_bytes, (0x400072A6 + 2) - 0x40000400)[0]
    chk.check("pxf_arena_base matches moved OS arena base", pxf_abase == os_abase and pxf_abase > arena.BASE,
              f"pxf_arena_base=0x{pxf_abase:08x}, OS 0x400072a8=0x{os_abase:08x}")

    mods = registry.modules()
    pxf_mod = mods["PICKUP XFADE"]
    compat_bad = []
    if ledger.check([mods["RECORDER LOOP FIX"], pxf_mod]):
        compat_bad.append("RECORDER LOOP FIX")
    for rname in ("octabam", "octabam-verbs", "octabam-bus"):
        sel = registry.selected(registry.remix(rname))
        if pxf_mod not in sel and ledger.check([*sel, pxf_mod]):
            compat_bad.append(rname)
    chk.check("zero ledger collisions with RECORDER LOOP FIX & flagship remixes",
              not compat_bad,
              "clean across RECORDER LOOP FIX, octabam, octabam-verbs, octabam-bus"
              if not compat_bad else f"collisions in {compat_bad}")

    # 2. Unicorn ColdFire unit test matrix
    run_unicorn_suite(chk, syms, rt_base, rt_blob)

    # 3. Full-firmware ot_emu A/B test
    run_port_ab(chk, built_image, pxf_abase)

    return 1 if chk.fails else 0


if __name__ == "__main__":
    sys.exit(main())
