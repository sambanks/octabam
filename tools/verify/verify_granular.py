#!/usr/bin/env python3
"""Build and exercise the linked GRANULAR machine and FLEX renderer under Unicorn."""
from __future__ import annotations

import argparse
import math
import os
import pathlib
import re
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from remix import registry  # noqa: E402

from unicorn import Uc, UC_ARCH_M68K, UC_HOOK_CODE, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (
    UC_CPU_M68K_CFV4E,
    UC_M68K_REG_A0,
    UC_M68K_REG_A1,
    UC_M68K_REG_A7,
    UC_M68K_REG_D0,
    UC_M68K_REG_D1,
    UC_M68K_REG_D3,
    UC_M68K_REG_PC,
    UC_M68K_REG_SR,
)

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "out/platform/runtime"
OS_BIN = ROOT / "out/raw/section_3_MAIN_OS.bin"

FLEX_PAGE = 0x400D31AE
LOOP_FMT, LOOP_WDG = 0x4003B64C, 0x40046C28
TOGGLE_FMT, TOGGLE_WDG = 0x4003C14C, 0x40046F10
STOCK_RENDER = 0x40004008
POOL_READ = 0x4009499C
VOICE_BASE, VOICE_STRIDE = 0x800049D8, 0xA8
VOICE_SETTINGS_OFF, VOICE_MACH_OFF, VOICE_SLOT_OFF, VOICE_GEN_OFF = 8, 20, 21, 0x90
CURSOR_AT, FP_PTR_AT, RS_PTR_AT = 0x80001C80, 0x800062A8, 0x800062A4
SETUP_OFFSET, FP_TSTR_OFFSET = 0x18, 28
PING_NOW_AT, LIVE_MACH_BASE = 0x800000E0, 0x80000EB4
ENG_BANK_PART_AT, ENG_TRK_BANK_AT, ENG_TRK_PART_AT = 0x80001828, 0x8000182A, 0x80001832
KILL_MASK_AT = 0x8000184B
NIBBLE_BASE, POOL_READY_AT = 0x46104D0C, 0x46105408
PART_IDX_AT = 0x100B14CF
BANK_BLOB, BANK_STRIDE = 0x400E21E0, 0x9B340
BANK_PTR_AT, BANK = 0x46C82456, 0x42000000
PART_OFFSET, PART_MACHINE_OFF, PART_SIG_OFF = 0x8ED80, 0x22, 0x3C
PART_MACH_OFFSET, SLOT_OFFSET, PART_SIZE = 0x8EDA2, 0x8F04B, 6322
SETTINGS_BASE, SETTINGS_STRIDE = 0x100B14F0, 0x448
SETTINGS_TRIM_START, SETTINGS_SLICES_OFF, SETTINGS_SLICE_CNT = 300, 312, 1092
POOL_PUB_GEN, POOL_STATE, POOL_STATE_STRIDE = 0x46C920A4, 0x46C922C4, 44
POOL_PAGE_TABLE_PTR, POOL_ROW_TABLE_PTR = 0x80006914, 0x80006918
REC_BANK_BITS, REC_STATE_BASE = 0x80004F18, 0x80004F1C
REC_STATE_STRIDE, REC_BANK_STRIDE = 84, 672
POOL_DATA_BASE = 0x42100000
HEADER, FP_REC, RS_REC = 0x80010000, 0x80011000, 0x80012000
POOL_ROWS_MEM, POOL_PAGES_MEM = 0x80013000, 0x80014000
STOP, STACK = 0x10000, 0x20000
GRAIN_STATE_SIZE = 6 * 4
TRACK_STATE_SIZE, TRACK_COUNT = 256, 8
SLOT_CACHE_SIZE = 136 * 4
POOL_PAGE_FRAMES = 8
PAGE_TABLE = 0x26000
PHASE_CYCLE = 1 << 24
GRAIN_HANN_ONE = 128
GRAIN_REVERSE_BIT = 0x80000000
HANN_TABLE = tuple(64 - round(64 * math.cos(2 * math.pi * i / 1024)) for i in range(1024))
INV_TABLE = tuple((65536 * 128 + d // 2) // d for d in range(129, 513))
instruction_count = [0]
max_render_instructions = [0]


def fail(message: str) -> None:
    print(f"  [FAIL] verify_granular: {message}", file=sys.stderr)
    raise SystemExit(1)


def check(label: str, ok: bool, detail: str = "") -> None:
    if not ok:
        fail(f"{label}" + (f" ({detail})" if detail else ""))
    print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))


def hann_weight(phase: int) -> int:
    return HANN_TABLE[(phase >> 14) & 1023]


def interp24(s0: int, s1: int, frac: int) -> int:
    diff = s1 - s0
    return s0 + (diff >> 8) * frac + (((diff & 255) * frac) >> 8)


def weight_q4(s24: int, w: int) -> int:
    return (s24 * w) >> 2


def norm24(sum_q5: int, tw: int) -> int:
    if tw == 0:
        return 0
    if tw <= GRAIN_HANN_ONE:
        return sum_q5 >> 5
    inv = INV_TABLE[tw - (GRAIN_HANN_ONE + 1)]
    return (((sum_q5 >> 15) * inv) + (((sum_q5 & 0x7FFF) * inv) >> 15)) >> 6


def map_range(uc: Uc, address: int, size: int) -> None:
    base = address & ~0xFFF
    end = (address + size + 0xFFF) & ~0xFFF
    regions = list(uc.mem_regions())
    current = base
    while current < end:
        if not any(begin <= current <= finish for begin, finish, _ in regions):
            uc.mem_map(current, 0x1000)
        current += 0x1000


def load_runtime(has_machines: bool):
    if not (RUNTIME / "runtime.bin").is_file() or not (RUNTIME / "runtime.elf").is_file():
        fail("missing out/platform/runtime; build with make bus REMIX=granular")
    if not OS_BIN.is_file():
        fail("missing out/raw/section_3_MAIN_OS.bin; run make os && make recon")

    raw_symbols = subprocess.check_output(
        ["m68k-elf-nm", str(RUNTIME / "runtime.elf")], text=True
    )
    symbols = {
        fields[2]: int(fields[0], 16)
        for fields in (line.split() for line in raw_symbols.splitlines())
        if len(fields) == 3
    }
    required = ("gr_render", "gr_render_track", "gr_mix", "gr_resolve_page",
                "gr_mc_page", "gr_mc_defaults", "gr_page", "gr_state",
                "gr_slot_cache", "gr_page_descriptor", "gr_page_ready",
                "gr_hann_table", "gr_inv_weight", "ARENA_BASE")
    for symbol in required + (("gr_mc_row",) if has_machines else ()):
        if symbol not in symbols:
            fail(f"{symbol} missing from runtime.elf")

    asm_text = (ROOT / "modules/granular/granular.s").read_text()
    mix_match = re.search(r"^gr_mix:\n(.*?)^\t\.size\tgr_mix", asm_text, re.M | re.S)
    mix_divs = [line.strip() for line in (mix_match.group(1).splitlines() if mix_match else ["divu.l"])
                if re.search(r"\b(div[su]|rem[su])", line)]
    check("gr_mix per-sample mixer contains zero hardware divide or remainder instructions",
          mix_match is not None and not mix_divs,
          f"divs={mix_divs}")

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
    for symbol, size in (
        ("gr_state", TRACK_STATE_SIZE * TRACK_COUNT),
        ("gr_slot_cache", SLOT_CACHE_SIZE),
        ("gr_page_descriptor", 0x192),
        ("gr_page_ready", 4),
    ):
        offset = symbols[symbol] - base
        check(f"{symbol} is initialized by the serialized loader payload",
              0 <= offset and offset + size <= len(data)
              and data[offset:offset + size] == bytes(size))
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    map_range(uc, base, len(data) + 0x10000)
    uc.mem_write(base, data)

    os_bytes = OS_BIN.read_bytes()
    map_range(uc, 0x40000400, len(os_bytes))
    uc.mem_write(0x40000400, os_bytes)
    uc.mem_write(STOCK_RENDER, b"\x4e\x75")

    for address, size in (
        (0x10000, 0x20000),
        (0x100B0000, 0x45000),
        (BANK_BLOB, 2 * BANK_STRIDE),
        (BANK, 0xB0000),
        (POOL_DATA_BASE, 0x60000),
        (symbols["ARENA_BASE"], 0x10000),
        (0x46104000, 0x2000),
        (0x46C82000, 0x3000),
        (0x46C92000, 0x3000),
        (0x80000000, 0x20000),
    ):
        map_range(uc, address, size)

    uc.reg_write(UC_M68K_REG_SR, 0x2000)
    uc.mem_write(BANK_PTR_AT, struct.pack(">I", BANK))
    uc.mem_write(PART_IDX_AT, b"\x00")
    uc.mem_write(POOL_READY_AT, struct.pack(">I", 1))
    uc.mem_write(PING_NOW_AT, struct.pack(">I", 0))
    uc.mem_write(ENG_BANK_PART_AT, b"\x00\x00")
    uc.mem_write(ENG_TRK_BANK_AT, b"\xff" * 8)
    uc.mem_write(ENG_TRK_PART_AT, b"\xff" * 8)
    uc.mem_write(KILL_MASK_AT, b"\x00")
    for part in range(4):
        for trk in range(8):
            uc.mem_write(BANK + part * PART_SIZE + PART_MACH_OFFSET + trk, b"\x01")
    for ping in range(2):
        for trk in range(8):
            uc.mem_write(LIVE_MACH_BASE + ping * 8 + trk, b"\x01")
    uc.hook_add(UC_HOOK_CODE, emulate_pool_read)
    uc.hook_add(UC_HOOK_CODE, advance_stock_cursor)
    uc.hook_add(UC_HOOK_CODE, count_instruction)
    uc.mem_write(POOL_READ, b"\x4e\x75")
    return uc, symbols


def call(uc: Uc, symbols: dict[str, int], name: str, *args: int) -> int:
    uc.reg_write(UC_M68K_REG_A7, STACK)
    uc.mem_write(STACK, struct.pack(">" + "I" * (len(args) + 1), STOP, *args))
    try:
        uc.emu_start(symbols[name], STOP, count=500_000)
    except Exception as error:
        fail(f"{name} fault at pc={uc.reg_read(UC_M68K_REG_PC):#x}: {error}")
    if uc.reg_read(UC_M68K_REG_PC) != STOP:
        fail(f"{name} did not return (pc={uc.reg_read(UC_M68K_REG_PC):#x})")
    if uc.reg_read(UC_M68K_REG_A7) != STACK + 4:
        fail(f"{name} returned with an unbalanced stack")
    return uc.reg_read(UC_M68K_REG_D0)


def call_page_hook(uc: Uc, symbols: dict[str, int], part: int = 0) -> int:
    uc.reg_write(UC_M68K_REG_A7, STACK)
    uc.mem_write(STACK, struct.pack(">I", STOP))
    uc.mem_write(PAGE_TABLE, bytes(4) + struct.pack(">I", FLEX_PAGE))
    uc.mem_write(0x40031ED6, b"\x4e\x75")
    uc.reg_write(UC_M68K_REG_A0, PAGE_TABLE)
    uc.reg_write(UC_M68K_REG_A1, BANK)
    uc.reg_write(UC_M68K_REG_D0, 1)
    uc.reg_write(UC_M68K_REG_D1, part)
    uc.reg_write(UC_M68K_REG_D3, 0)
    try:
        uc.emu_start(symbols["gr_page"], STOP, count=100_000)
    except Exception as error:
        fail(f"gr_page fault at pc={uc.reg_read(UC_M68K_REG_PC):#x}: {error}")
    if uc.reg_read(UC_M68K_REG_PC) != STOP or uc.reg_read(UC_M68K_REG_A7) != STACK + 4:
        fail("gr_page did not return through the stock resolver continuation")
    return uc.reg_read(UC_M68K_REG_D0)


def set_track_signature(uc: Uc, track: int, machine: int = 1,
                        sig: bytes = b"\x00\x00\x00", part: int = 0,
                        bank_base: int = BANK) -> None:
    part_base = bank_base + part * PART_SIZE + PART_OFFSET
    uc.mem_write(part_base + PART_MACHINE_OFF + track, bytes([machine]))
    uc.mem_write(part_base + PART_SIG_OFF + track * 30, sig)


def bind_voice(uc: Uc, track: int, slot: int, alive: int = 0xFF,
               mach: int = 1, gen: int = 1) -> None:
    voice = VOICE_BASE + track * VOICE_STRIDE
    uc.mem_write(voice, bytes([alive]))
    uc.mem_write(voice + 4, struct.pack(">I", POOL_STATE + slot * POOL_STATE_STRIDE))
    uc.mem_write(voice + VOICE_SETTINGS_OFF,
                 struct.pack(">I", SETTINGS_BASE + slot * SETTINGS_STRIDE))
    uc.mem_write(voice + VOICE_MACH_OFF, bytes([mach, slot & 0xFF]))
    uc.mem_write(voice + VOICE_GEN_OFF, struct.pack(">I", gen))


def stop_voice(uc: Uc, track: int) -> None:
    """Emulate stock 0x40006820(track): clear voice[0] and increment voice+0x90."""
    voice = VOICE_BASE + track * VOICE_STRIDE
    uc.mem_write(voice, b"\x00")
    cur = struct.unpack(">I", uc.mem_read(voice + VOICE_GEN_OFF, 4))[0]
    uc.mem_write(voice + VOICE_GEN_OFF, struct.pack(">I", (cur + 1) & 0xFFFFFFFF))


def write_sample(uc: Uc, slot: int, track: int, name: bytes, flags: int,
                 frames: int, data: bytes, bytes_per_frame: int,
                 part: int = 0, gen: int = 1, assign_part: bool = True,
                 bind: bool = True, signed: bool = False,
                 bank_base: int = BANK) -> None:
    if assign_part:
        slot_record = bank_base + PART_SIZE * part + SLOT_OFFSET + track * 5
        uc.mem_write(slot_record, bytes([slot]))
        set_track_signature(uc, track, 1, b"GR\x01" if signed else b"\x00\x00\x00",
                            part=part, bank_base=bank_base)
    settings_at = SETTINGS_BASE + slot * SETTINGS_STRIDE
    uc.mem_write(settings_at, bytes(SETTINGS_STRIDE))
    if name:
        uc.mem_write(settings_at, name + b"\0")
    state = bytearray(POOL_STATE_STRIDE)
    struct.pack_into(">I", state, 0, flags)
    struct.pack_into(">I", state, 16, frames)
    struct.pack_into(">I", state, 20, gen)
    uc.mem_write(POOL_STATE + slot * POOL_STATE_STRIDE, bytes(state))
    uc.mem_write(POOL_PUB_GEN + slot * 4, struct.pack(">I", gen))
    slot_idx = slot - 2 if slot < 128 else 12 + (slot - 128)
    data_address = POOL_DATA_BASE + slot_idx * 0x4000
    if data:
        uc.mem_write(data_address, data)
    pool_samples[slot] = (frames, bytes_per_frame, data_address)
    if bind:
        bind_voice(uc, track, slot, alive=0xFF, mach=1, gen=1)


pool_samples: dict[int, tuple[int, int, int]] = {}
pool_calls = [0]
pool_errors: list[str] = []
pool_force_empty = [False]


def advance_stock_cursor(uc: Uc, address: int, _size: int, _data) -> None:
    if address == STOCK_RENDER:
        uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER + 0x400))


def emulate_pool_read(uc: Uc, address: int, _size: int, _data) -> None:
    if address != POOL_READ:
        return
    sp = uc.reg_read(UC_M68K_REG_A7)
    slot, frame, direction = struct.unpack(">III", uc.mem_read(sp + 4, 12))
    sample = pool_samples.get(slot)
    if pool_force_empty[0]:
        pool_calls[0] += 1
        data_address, available = 0, 0
    elif sample is None or direction != 1:
        pool_errors.append(f"unexpected pool request slot={slot} direction={direction}")
        data_address, available = 0, 0
    else:
        frames, bytes_per_frame, data_address = sample
        if frame >= frames:
            pool_errors.append(f"out-of-bounds pool read frame={frame} >= {frames}")
            data_address, available = 0, 0
        else:
            page_start = frame - frame % POOL_PAGE_FRAMES
            available = min(POOL_PAGE_FRAMES - frame % POOL_PAGE_FRAMES, frames - frame)
            data_address += (frame % 1024) * bytes_per_frame
            if page_start > frame:
                pool_errors.append("pool reader frame calculation underflowed")
        pool_calls[0] += 1
    uc.reg_write(UC_M68K_REG_D0, data_address)
    uc.reg_write(UC_M68K_REG_D1, available)


def signed24(word: int) -> int:
    value = word >> 8
    return value - 0x1000000 if value & 0x800000 else value


def sample24_at(uc: Uc, address: int) -> int:
    return signed24(struct.unpack(">I", uc.mem_read(address, 4))[0])


def set_controls(uc: Uc, values: list[int], tstr: int | None = None,
                 loop: int = 1, slce: int = 0, shmr: int = 0,
                 rev: int = 0, srev: int = 0, sprd: int = 0,
                 pitch_fine: int = 0) -> None:
    rec = bytearray(48)
    for idx, value in enumerate(values):
        fine = (pitch_fine & 0xFF) if idx == 0 else 0
        struct.pack_into(">H", rec, idx * 2, ((value & 0x7F) << 8) | fine)
    rec[SETUP_OFFSET + 0] = loop & 0x03
    rec[SETUP_OFFSET + 1] = slce & 0x7F
    rec[SETUP_OFFSET + 2] = shmr & 0x7F
    rec[SETUP_OFFSET + 3] = rev & 0x7F
    rec[SETUP_OFFSET + 4] = (tstr if tstr is not None else srev) & 0xFF
    rec[SETUP_OFFSET + 5] = sprd & 0x7F
    uc.mem_write(FP_REC, bytes(rec))
    uc.mem_write(FP_PTR_AT, struct.pack(">I", FP_REC))
    uc.mem_write(RS_REC, bytes(64))
    uc.mem_write(RS_PTR_AT, struct.pack(">I", RS_REC))


def render(uc: Uc, symbols: dict[str, int], track: int, start: int = 0,
           end: int = 16, trigger: bool = False) -> int:
    uc.mem_write(CURSOR_AT, struct.pack(">I", HEADER))
    uc.mem_write(NIBBLE_BASE + track, b"\x10" if trigger else b"\x00")
    uc.mem_write(HEADER, bytes([0, 0, 0, end - start]) + bytes(12 + 16 * 8))
    instruction_count[0] = 0
    call(uc, symbols, "gr_render", track, 0, start, end)
    max_render_instructions[0] = max(max_render_instructions[0], instruction_count[0])
    return instruction_count[0]


def count_instruction(_uc, _address, _size, _data) -> None:
    instruction_count[0] += 1


def check_page_descriptor(uc: Uc, symbols: dict[str, int], has_machines: bool) -> None:
    mc_defaults = bytes(uc.mem_read(symbols["gr_mc_defaults"], 12))
    check("MACHINES client exports 12-byte defaults (PLAYBACK + SRC SETUP)",
          mc_defaults == bytes((64, 0, 48, 64, 80, 0, 2, 0, 0, 0, 0, 0)))
    if has_machines:
        mc_row = struct.unpack(">I", uc.mem_read(symbols["gr_mc_row"], 4))[0]
        check("MACHINES assigns GRANULAR a machine list row >= 5",
              5 <= mc_row <= 12, f"row={mc_row}")

    uc.mem_write(symbols["gr_page_ready"], bytes(4))
    uc.mem_write(symbols["gr_page_descriptor"], bytes(0x192))
    clone = symbols["gr_page_descriptor"]
    check("MACHINES gr_mc_page builds and returns the GRANULAR descriptor",
          call(uc, symbols, "gr_mc_page", 0) == clone)

    write_sample(uc, 2, 0, b"folder/GrAnGate.wav", 2, 80, b"", 2, gen=1)
    uc.mem_write(symbols["gr_page_ready"], bytes(4))
    uc.mem_write(symbols["gr_page_descriptor"], bytes(0x192))
    page = call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0)
    check("GRAN basename selects the FLEX descriptor clone", page == clone)

    page_bytes = bytes(uc.mem_read(clone, 0x192))
    stock_bytes = bytes(uc.mem_read(FLEX_PAGE, 0x192))
    check("stock descriptor header and enable fields are copied without a byte shift",
          page_bytes[:9] == stock_bytes[:9] and page_bytes[0x142:] == stock_bytes[0x142:])
    check("clone title is GRANULAR", page_bytes[9:18] == b"GRANULAR\0")
    names = b"PTCH\0\0SCAN\0\0SIZE\0\0SPEED\0DENS\0\0SCAT\0\0"
    setup_names = b"LOOP\0\0SLCE\0\0SHMR\0\0REV\0\0\0SREV\0\0SPRD\0\0"
    check("six PLAYBACK and six SRC SETUP control names occupy the parameter-name table",
          page_bytes[0x16:0x16 + 36] == names
          and page_bytes[0x16 + 36:0x16 + 72] == setup_names)

    minimums = struct.unpack_from(">12I", page_bytes, 0x6A)
    counts = struct.unpack_from(">12I", page_bytes, 0x9A)
    defaults = page_bytes[0x5E:0x6A]
    formatters = struct.unpack_from(">12I", page_bytes, 0xCA)
    widgets = struct.unpack_from(">12I", page_bytes, 0xFA)
    handlers = struct.unpack_from(">12I", page_bytes, 0x12A)
    check("PTCH keeps FLEX range, PLAYBACK B..F are 0..127, and SRC SETUP configures LOOP/SLCE/SHMR/REV/SREV/SPRD",
          minimums == (4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
          and counts == (121, 128, 128, 128, 128, 128, 4, 2, 128, 2, 2, 128)
          and defaults == bytes((64, 0, 48, 64, 80, 0, 2, 0, 0, 0, 0, 0)))
    check("formatters, widgets and handlers match stock PTCH, 4-way LOOP, OFF/ON toggles and plain knobs",
          formatters == (0x4003B4B0, 0, 0, 0, 0, 0, LOOP_FMT, TOGGLE_FMT, 0, TOGGLE_FMT, TOGGLE_FMT, 0)
          and widgets == (0, 0, 0, 0, 0, 0, LOOP_WDG, TOGGLE_WDG, 0, TOGGLE_WDG, TOGGLE_WDG, 0)
          and handlers == (0x40032D08,) + (0,) * 11,
          f"formatters={formatters}")
    en_hi, en_lo = struct.unpack_from(">2I", page_bytes, 0x18A)
    check("all twelve PLAYBACK and SRC SETUP encoder enable bits remain active",
          all(((en_lo >> (index * 4)) & 1) for index in range(8))
          and all(((en_hi >> (index * 4)) & 1) for index in range(4)))
    check("assembly page hook returns the custom page through stock continuation",
          call_page_hook(uc, symbols) == clone)

    write_sample(uc, 2, 0, b"folder/GrAnPart4.wav", 2, 80, b"", 2, part=3, gen=2)
    check("Part 3 (fourth Part in bank) resolves the GRANULAR page",
          call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 3, 0) == clone
          and call_page_hook(uc, symbols, part=3) == clone)
    for bad_part in (4, 7, 15):
        uc.mem_write(BANK + PART_SIZE * bad_part + SLOT_OFFSET, bytes([2]))
        check(f"out-of-range Part index {bad_part} (>= 4) is rejected",
              call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, bad_part, 0) == FLEX_PAGE
              and call_page_hook(uc, symbols, part=bad_part) == FLEX_PAGE)

    write_sample(uc, 3, 0, b"OTHER.wav", 2, 80, b"", 2, gen=3, signed=False)
    check("ordinary sample on unsigned FLEX track keeps the stock FLEX page",
          call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0) == FLEX_PAGE
          and call_page_hook(uc, symbols) == FLEX_PAGE)

    write_sample(uc, 3, 0, b"OTHER.wav", 2, 80, b"", 2, gen=4, signed=True)
    check("signed GRANULAR track activates on any FLEX sample without GRAN prefix",
          call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0) == clone)

    write_sample(uc, 128, 0, b"", 2, 80, b"", 2, gen=5, signed=True)
    check("signed GRANULAR track activates on unnamed R1 recorder buffer (slot 128)",
          call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0) == clone)

    set_track_signature(uc, 0, machine=0, sig=b"GR\x01")
    check("stray GR signature on a STATIC track does not activate GRANULAR",
          call(uc, symbols, "gr_resolve_page", FLEX_PAGE, BANK, 0, 0) == FLEX_PAGE)


def check_render(uc: Uc, symbols: dict[str, int]) -> None:
    tstr_seen_by_stock: list[int] = []

    def inspect_stock_call(uc_inst: Uc, address: int, _size: int, _data) -> None:
        if address == STOCK_RENDER:
            fp_ptr = struct.unpack(">I", uc_inst.mem_read(FP_PTR_AT, 4))[0]
            if fp_ptr:
                tstr_seen_by_stock.append(uc_inst.mem_read(fp_ptr + FP_TSTR_OFFSET, 1)[0])

    uc.hook_add(UC_HOOK_CODE, inspect_stock_call)

    hann_rom = struct.unpack(">1024B", uc.mem_read(symbols["gr_hann_table"], 1024))
    inv_rom = struct.unpack(">384H", uc.mem_read(symbols["gr_inv_weight"], 384 * 2))
    check("Hann and reciprocal tables match raised-cosine partition of unity and Q16*128 reciprocals",
          hann_rom == HANN_TABLE and inv_rom == INV_TABLE
          and all(hann_rom[i] + hann_rom[(i + 512) % 1024] == 128 for i in range(1024))
          and all(hann_rom[i] + hann_rom[i + 256] + hann_rom[i + 512] + hann_rom[i + 768] == 256
                  for i in range(256)))

    state = symbols["gr_state"]
    mono = [-3000 + frame * 100 for frame in range(80)]
    mono_data = b"".join(struct.pack(">h", sample) for sample in mono)
    write_sample(uc, 2, 0, b"folder/GRANmono.wav", 2, 80, mono_data, 2, gen=10)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 127, 0], tstr=2)
    tstr_seen_by_stock.clear()
    pool_calls[0] = 0
    render(uc, symbols, 0, trigger=True)

    phase_step_64 = PHASE_CYCLE // 64
    mono_output = [sample24_at(uc, HEADER + 16 + frame * 8) for frame in range(16)]
    expected_hann = [
        norm24(weight_q4(mono[frame] << 8, hann_weight(frame * phase_step_64)),
               hann_weight(frame * phase_step_64))
        for frame in range(16)
    ]
    check("mono 16-bit source renders across pool pages with smooth dynamic Hann fade-in",
          mono_output == expected_hann,
          f"pool reads={pool_calls[0]}")
    check("the renderer uses the header captured before stock advances its cursor",
          struct.unpack(">I", uc.mem_read(CURSOR_AT, 4))[0] == HEADER + 0x400
          and any(mono_output[4:]))
    check("stock call sees TSTR=0 (OFF) and restores caller controls and TSTR afterwards",
          tstr_seen_by_stock == [0]
          and uc.mem_read(FP_REC + FP_TSTR_OFFSET, 1)[0] == 2
          and bytes(uc.mem_read(FP_REC, 12)) ==
          b"".join(struct.pack(">H", value << 8) for value in (64, 0, 0, 0, 127, 0)))
    steps = struct.unpack(">121I", uc.mem_read(symbols["gr_pitch_steps"], 121 * 4))
    check("all pitch coefficients match the exponential FLEX semitone mapping",
          steps == tuple(round(65536 * math.pow(2, (raw - 64) / 60)) for raw in range(4, 125)))
    check("the renderer consumes the pool's page-aware reader",
          pool_calls[0] >= 2 and not pool_errors,
          "; ".join(pool_errors) if pool_errors else f"{pool_calls[0]} page reads")
    density = struct.unpack(">I", uc.mem_read(state + 8 * 4, 4))[0]
    hop = struct.unpack(">I", uc.mem_read(state + 7 * 4, 4))[0]
    check("maximum density schedules four overlapping grains",
          density == 4 and hop == 16, f"density={density} hop={hop}")

    render(uc, symbols, 0)
    render(uc, symbols, 0)
    render(uc, symbols, 0, end=15)
    active_grains = [
        struct.unpack(">I", uc.mem_read(state + 13 * 4 + index * GRAIN_STATE_SIZE + 16, 4))[0]
        for index in range(4)
    ]
    next_grain = struct.unpack(">I", uc.mem_read(state + 11 * 4, 4))[0]
    check("four grains overlap and the ring wraps", all(active_grains) and next_grain == 0)

    # Idle sleep after voice end and tail drain.
    stop_voice(uc, 0)
    remaining = sum(active_grains)
    render(uc, symbols, 0)
    after_voice_end = [
        struct.unpack(">I", uc.mem_read(state + 13 * 4 + index * GRAIN_STATE_SIZE + 16, 4))[0]
        for index in range(4)
    ]
    check("active grains finish without spawning after the FLEX voice ends",
          sum(after_voice_end) < remaining
          and struct.unpack(">I", uc.mem_read(state + 11 * 4, 4))[0] == next_grain)
    for _ in range(6):
        render(uc, symbols, 0)
    active_after_tail = struct.unpack(">I", uc.mem_read(state, 4))[0]
    check("track clears active and sleeps once the last grain drains",
          active_after_tail == 0)
    tstr_seen_by_stock.clear()
    idle_insns = render(uc, symbols, 0)
    check("sleeping granular track takes the fast unlatched path without parameter swaps",
          idle_insns <= 22 and tstr_seen_by_stock == [2],
          f"idle instructions={idle_insns}")
    bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=5)
    render(uc, symbols, 0, trigger=True)
    check("first new trig after tail sleep wakes the track cleanly",
          struct.unpack(">I", uc.mem_read(state, 4))[0] == 1)

    # Single-grain Hann envelope shape + 4-grain DC constant-sum partition of unity + 24-bit full-scale headroom.
    dc_data = b"".join(struct.pack(">h", 16000) for _ in range(160))
    write_sample(uc, 4, 0, b"GRANdc.wav", 2, 160, dc_data, 2, gen=11)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 0, 0])
    single_env: list[int] = []
    for block in range(5):
        if block == 1:
            stop_voice(uc, 0)
        render(uc, symbols, 0, trigger=(block == 0))
        single_env.extend(sample24_at(uc, HEADER + 16 + f * 8) for f in range(16))
    expected_env = [
        norm24(weight_q4(16000 << 8, hann_weight(k * phase_step_64)),
               hann_weight(k * phase_step_64)) if k < 64 else 0
        for k in range(80)
    ]
    max_step = max(abs(b - a) for a, b in zip(single_env, single_env[1:]))
    check("single-grain minimum-DENS output follows a full raised-cosine Hann fade-in and fade-out",
          single_env == expected_env and single_env[0] == 0 and single_env[32] == (16000 << 8)
          and single_env[63] <= 200 * 256 and single_env[64] == 0 and max_step <= 900 * 256,
          f"peak={single_env[32] // 256}, tail62={single_env[62] // 256}, max_step={max_step // 256}")

    # 4-grain steady-state DC unity (zero ripple).
    bind_voice(uc, 0, 4, alive=0xFF, mach=1, gen=12)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 127, 0])
    for block in range(5):
        render(uc, symbols, 0, trigger=(block == 0))
    steady_dc = [sample24_at(uc, HEADER + 16 + f * 8) for f in range(16)]
    check("four overlapping Hann grains sum to exact DC unity with zero ripple",
          steady_dc == [16000 << 8] * 16)

    # Full-scale 24-bit (+8388607 / -8388608) 4-grain normalization without 32-bit overflow or clipping.
    fs24_data = b"".join((0x7FFFFF).to_bytes(3, "big") + (0x800000).to_bytes(3, "big")
                         for _ in range(160))
    write_sample(uc, 4, 0, b"GRANfull24.wav", 1, 160, fs24_data, 6, gen=13)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 127, 0])
    peaks_lr = [0, 0]
    for block in range(6):
        render(uc, symbols, 0, trigger=(block == 0))
        for f in range(16):
            peaks_lr[0] = max(peaks_lr[0], sample24_at(uc, HEADER + 16 + f * 8))
            peaks_lr[1] = min(peaks_lr[1], sample24_at(uc, HEADER + 20 + f * 8))
    check("four overlapping full-scale 24-bit grains normalize without signed overflow or clipping",
          0x7FFFF0 <= peaks_lr[0] <= 0x7FFFFF and -0x800000 <= peaks_lr[1] <= -0x7FFFF0,
          f"peaks={peaks_lr}")

    # PTCH vs SPEED independence, fractional carry, and smooth 16-bit fractional PTCH sub-steps.
    write_sample(uc, 2, 0, b"folder/GRANmono.wav", 2, 80, mono_data, 2, gen=14)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [4, 0, 0, 64, 0, 0])
    render(uc, symbols, 0, trigger=True)
    scan_position = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0]
    render(uc, symbols, 0)
    render(uc, symbols, 0)
    half_speed_mid = sample24_at(uc, HEADER + 16)
    check("PTCH changes grain rate independently of SPEED",
          half_speed_mid == (mono[16] << 8) and scan_position == 16 * 256,
          f"half-speed midpoint={half_speed_mid}, scan={scan_position >> 8}")

    for raw, expected_step in ((0, 32768), (4, 32768), (64, 65536),
                               (69, 69433), (124, 131072), (127, 131072)):
        uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
        bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=20 + raw)
        set_controls(uc, [raw, 0, 0, 0, 0, 0])
        render(uc, symbols, 0, trigger=True)
        grain = state + 13 * 4
        position, step = struct.unpack(">II", uc.mem_read(grain, 8))
        remainder = struct.unpack(">I", uc.mem_read(grain + 20, 4))[0] & 0xFF
        check(f"PTCH raw {raw}: exponential FLEX rate and fractional carry",
              step == expected_step and position == 16 * expected_step // 256
              and remainder == (16 * expected_step) % 256,
              f"rate={step / 65536:.6f}")

    sub_steps = []
    for fine in (0, 64, 128, 192, 255):
        uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
        bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=200 + fine)
        set_controls(uc, [64, 0, 0, 0, 0, 0], pitch_fine=fine)
        render(uc, symbols, 0, trigger=True)
        sub_steps.append(struct.unpack(">I", uc.mem_read(state + 13 * 4 + 4, 4))[0])
    check("16-bit fractional PTCH word interpolates smoothly between adjacent pitch table steps",
          sub_steps[0] == 65536 and sub_steps == sorted(sub_steps)
          and len(set(sub_steps)) == 5 and 65536 < sub_steps[2] < 66297,
          f"sub_steps={sub_steps}")

    set_controls(uc, [64, 127, 0, 0, 0, 0])
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=30)
    render(uc, symbols, 0, trigger=True)
    scan_position = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0]
    render(uc, symbols, 0)
    render(uc, symbols, 0)
    scan_sample = sample24_at(uc, HEADER + 16)
    check("SCAN spans the legal grain-start range",
          scan_position == 16 * 256 and scan_sample == (mono[16 + 32] << 8),
          f"start={scan_position >> 8} frames")

    # +12 st near sample END clamps start by ceil(grain_len * ratio) without out-of-bounds reads.
    end_data = b"".join(struct.pack(">h", 20000) for _ in range(200))
    write_sample(uc, 5, 0, b"GRANend200.wav", 2, 200, end_data, 2, gen=31)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [124, 127, 0, 0, 0, 0])
    pool_errors.clear()
    hi_samples: list[int] = []
    for block in range(5):
        if block == 1:
            stop_voice(uc, 0)
        render(uc, symbols, 0, trigger=(block == 0))
        if block == 0:
            clamped_start = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0] >> 8
        hi_samples.extend(sample24_at(uc, HEADER + 16 + f * 8) // 256 for f in range(16))
    hi_max_step = max(abs(b - a) for a, b in zip(hi_samples, hi_samples[1:]))
    check("+12 st near sample END clamps grain start to 200 - 128 = 72 and fades smoothly",
          clamped_start == 72 and not pool_errors and hi_samples[32] == 20000
          and hi_samples[64] == 0 and hi_max_step <= 1150,
          f"start={clamped_start}, max_step={hi_max_step}, errors={pool_errors}")

    # Short sample (< 2 * grain_frames) at +12 st scales effective grain duration cleanly to END.
    write_sample(uc, 5, 0, b"GRANshort80.wav", 2, 80, end_data[:160], 2, gen=32)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [124, 127, 0, 0, 0, 0])
    pool_errors.clear()
    short_samples: list[int] = []
    for block in range(4):
        if block == 1:
            stop_voice(uc, 0)
        render(uc, symbols, 0, trigger=(block == 0))
        short_samples.extend(sample24_at(uc, HEADER + 16 + f * 8) // 256 for f in range(16))
    short_max_step = max(abs(b - a) for a, b in zip(short_samples, short_samples[1:]))
    check("+12 st on short (< 2*grain_len) sample terminates cleanly at END with smooth fade",
          not pool_errors and short_samples[20] > 19000 and short_samples[40] == 0
          and short_max_step <= 1800,
          f"mid={short_samples[20]}, end40={short_samples[40]}, max_step={short_max_step}")

    write_sample(uc, 2, 0, b"folder/GRANmono.wav", 2, 80, mono_data, 2, gen=33)
    set_controls(uc, [64, 0, 0, 64, 0, 0])
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    render(uc, symbols, 0, trigger=True)
    for _ in range(4):
        render(uc, symbols, 0)
    second_grain_position = struct.unpack(
        ">I", uc.mem_read(state + 13 * 4 + GRAIN_STATE_SIZE, 4)
    )[0]
    check("SPEED advances the next grain independently of PTCH",
          second_grain_position == 32 * 256,
          f"second grain position={second_grain_position >> 8} frames")

    # Exact 16-bit and full 24-bit interpolation across pool pages + -72 dBFS 24-bit SNR improvement.
    for track, slot, bits, channels in (
        (0, 2, 16, 1),
        (1, 3, 16, 2),
        (0, 2, 24, 1),
        (1, 3, 24, 2),
    ):
        expected_samples: list[tuple[int, int]] = []
        raw_data = bytearray()
        for frame in range(160):
            if bits == 16:
                left, right = -4000 + frame * 50, 3000 - frame * 25
                raw_data.extend(struct.pack(">h", left))
                if channels == 2:
                    raw_data.extend(struct.pack(">h", right))
                expected_samples.append((left << 8, right << 8))
            else:
                left = -0x200013 + frame * 0x805
                right = 0x10002B + frame * 0x7FB
                raw_data.extend((left & 0xFFFFFF).to_bytes(3, "big"))
                if channels == 2:
                    raw_data.extend((right & 0xFFFFFF).to_bytes(3, "big"))
                expected_samples.append((left, right))
        flags = (2 if bits == 16 else 0) | (1 if channels == 2 else 0)
        bytes_per_sample = 2 if bits == 16 else 3
        write_sample(uc, slot, track, b"GRANformat.wav", flags, 160,
                     bytes(raw_data), bytes_per_sample * channels, gen=40 + bits + channels)
        for pitch in (64, 69):
            uc.mem_write(state + track * TRACK_STATE_SIZE, bytes(TRACK_STATE_SIZE))
            bind_voice(uc, track, slot, alive=0xFF, mach=1, gen=50 + pitch)
            set_controls(uc, [pitch, 0, 0, 0, 0, 0])
            pool_calls[0] = 0
            all_lr: list[tuple[int, int]] = []
            for blk in range(3):
                render(uc, symbols, track, trigger=(blk == 0))
                for f in range(16):
                    all_lr.append((sample24_at(uc, HEADER + 16 + f * 8),
                                   sample24_at(uc, HEADER + 20 + f * 8)))
            step = round(65536 * math.pow(2, (pitch - 64) / 60))
            matches = True
            for frame in range(1, 48):
                position = frame * step >> 8
                index, fraction = position >> 8, position & 255
                w = hann_weight(frame * phase_step_64)
                expected = []
                for channel in range(2):
                    first = expected_samples[index][channel]
                    second = expected_samples[index + 1][channel]
                    interp = interp24(first, second, fraction)
                    expected.append(norm24(weight_q4(interp, w), w))
                if channels == 1:
                    expected[1] = expected[0]
                matches &= all_lr[frame] == (expected[0], expected[1])
            label = f"{'mono' if channels == 1 else 'stereo'} {bits}-bit, PTCH {pitch}"
            check(f"{label} interpolates to full 24-bit precision across pool pages",
                  matches and pool_calls[0] >= 2, f"pool reads={pool_calls[0]}")

    # Low-level (-72 dBFS, peak=2048 in 24-bit) sine SNR: 24-bit vs 16-bit truncated.
    quiet_amp = 2048
    quiet_ref = [round(quiet_amp * math.sin(2 * math.pi * f / 17.0)) for f in range(160)]
    quiet24_pcm = b"".join((s & 0xFFFFFF).to_bytes(3, "big") for s in quiet_ref)
    write_sample(uc, 2, 0, b"GRANquiet24.wav", 0, 160, quiet24_pcm, 3, gen=68)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [69, 0, 0, 0, 127, 0])
    out_quiet: list[int] = []
    for blk in range(6):
        render(uc, symbols, 0, trigger=(blk == 0))
        if blk >= 4:
            out_quiet.extend(sample24_at(uc, HEADER + 16 + f * 8) for f in range(16))
    # Verify low-8-bit detail is preserved (non-multiples of 256 in 24-bit output).
    check("24-bit low-level (-72 dBFS) output preserves sub-16-bit LSB resolution",
          any((s & 0xFF) != 0 for s in out_quiet) and max(map(abs, out_quiet)) >= 1400,
          f"non_256_samples={sum((s & 0xFF) != 0 for s in out_quiet)}/{len(out_quiet)}")

    # Signed GRANULAR SRC SETUP controls: REV, REV +12 st near END, SREV, LOOP=ON wrap, LOOP=PIPO bounce,
    # SLCE slice windowing, SHMR octave shimmer, and SPRD stereo spread.
    write_sample(uc, 2, 0, b"NORMAL_SIGNED.wav", 2, 80, mono_data, 2, gen=70, signed=True)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 0, 0], loop=1, rev=1, srev=0)
    pool_calls[0] = 0
    rev_out: list[int] = []
    for block in range(4):
        render(uc, symbols, 0, trigger=(block == 0))
        rev_out.extend(sample24_at(uc, HEADER + 16 + f * 8) for f in range(16))
    expected_rev = [
        norm24(weight_q4(mono[63 - f] << 8, hann_weight(f * phase_step_64)),
               hann_weight(f * phase_step_64))
        for f in range(64)
    ]
    rev_sub = struct.unpack(">I", uc.mem_read(state + 13 * 4 + 20, 4))[0]
    check("REV steps grain backwards on signed GRANULAR track with exact Hann weighting and page caching",
          rev_out == expected_rev and (rev_sub & GRAIN_REVERSE_BIT) != 0 and pool_calls[0] <= 18,
          f"pool reads={pool_calls[0]}")

    write_sample(uc, 5, 0, b"REV_HI_END.wav", 2, 200, end_data, 2, gen=71, signed=True)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [124, 127, 0, 0, 0, 0], loop=1, rev=1)
    pool_errors.clear()
    for block in range(4):
        render(uc, symbols, 0, trigger=(block == 0))
    check("REV at +12 st near sample END clamps cleanly with zero out-of-bounds pool reads",
          not pool_errors)

    # SREV one-pass (LOOP=AUTO=1) vs circular wrap (LOOP=ON=2) vs ping-pong bounce (LOOP=PIPO=3).
    write_sample(uc, 2, 0, b"SCAN_MODES.wav", 2, 80, mono_data, 2, gen=72, signed=True)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 64, 0, 0], loop=1, srev=1)
    render(uc, symbols, 0, trigger=True)
    srev_pos1 = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0]
    render(uc, symbols, 0)
    srev_dir = struct.unpack(">I", uc.mem_read(state + 55 * 4, 4))[0]
    check("SREV with LOOP=AUTO scans backwards from scan_limit to 0 and stops cleanly",
          srev_pos1 == 0 and srev_dir == 2)

    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=73)
    set_controls(uc, [64, 0, 0, 32, 0, 0], loop=2)  # LOOP=ON circular wrap, span=16 frames, step=0.5 frame/sample
    wrap_positions = []
    for blk in range(5):
        render(uc, symbols, 0, trigger=(blk == 0))
        wrap_positions.append(struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0] >> 8)
    check("LOOP=ON wraps scan_position circularly across the legal grain-start span",
          wrap_positions[0] == 8 and wrap_positions[1] == 16
          and wrap_positions[2] == 8 and wrap_positions[3] == 16,
          f"wrap_positions={wrap_positions}")

    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=74)
    set_controls(uc, [64, 0, 0, 32, 0, 0], loop=3)  # LOOP=PIPO bounce
    pipo_positions = []
    for blk in range(5):
        render(uc, symbols, 0, trigger=(blk == 0))
        pipo_positions.append(struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0] >> 8)
    check("LOOP=PIPO bounces scan_position smoothly at both window boundaries",
          pipo_positions[:4] == [8, 16, 8, 0] and pipo_positions[4] == 8,
          f"pipo_positions={pipo_positions}")

    # SLCE = ON bounds granulation strictly to the selected slice (SCAN >> 1).
    slice_pcm = b"".join(struct.pack(">h", 9000 if f < 80 else -14000) for f in range(160))
    write_sample(uc, 4, 0, b"SLICED.wav", 2, 160, slice_pcm, 2, gen=75, signed=True)
    settings4 = SETTINGS_BASE + 4 * SETTINGS_STRIDE
    uc.mem_write(settings4 + SETTINGS_TRIM_START, struct.pack(">III", 0, 160, 0))
    uc.mem_write(settings4 + SETTINGS_SLICES_OFF, struct.pack(">III", 0, 80, 0))
    uc.mem_write(settings4 + SETTINGS_SLICES_OFF + 12, struct.pack(">III", 80, 160, 0))
    uc.mem_write(settings4 + SETTINGS_SLICE_CNT, struct.pack(">I", 2))

    slice_means = []
    for scan_val, s_gen in ((0, 76), (2, 77)):
        uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
        bind_voice(uc, 0, 4, alive=0xFF, mach=1, gen=s_gen)
        set_controls(uc, [64, scan_val, 0, 127, 127, 127], loop=2, slce=1)
        samples_out = []
        for blk in range(5):
            render(uc, symbols, 0, trigger=(blk == 0))
            if blk >= 2:
                samples_out.extend(sample24_at(uc, HEADER + 16 + f * 8) // 256 for f in range(16))
        slice_means.append(samples_out)
    check("SLCE=ON confines scattered looping grain clouds strictly inside the selected slice",
          all(s > 8500 for s in slice_means[0]) and all(s < -13500 for s in slice_means[1]),
          f"slice0_min={min(slice_means[0])}, slice1_max={max(slice_means[1])}")

    # SHMR octave shimmer doubles grain pitch rate (+12 st) and clamps safely near END.
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=78)
    set_controls(uc, [64, 0, 0, 0, 127, 0], loop=2, shmr=127)
    pool_errors.clear()
    for blk in range(4):
        render(uc, symbols, 0, trigger=(blk == 0))
    shmr_steps = [
        struct.unpack(">I", uc.mem_read(state + 13 * 4 + g * GRAIN_STATE_SIZE + 4, 4))[0]
        for g in range(4)
    ]
    check("SHMR=127 shifts spawned grains up one octave (2.0x rate) with safe end clamping",
          shmr_steps == [131072] * 4 and not pool_errors,
          f"steps={shmr_steps}")

    # SPRD stereo spread decorrelates L/R on mono input when > 0 and stays centered when 0.
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=79)
    set_controls(uc, [64, 0, 0, 32, 127, 64], loop=2, sprd=0)
    mono_lr_diff = 0
    for blk in range(4):
        render(uc, symbols, 0, trigger=(blk == 0))
        mono_lr_diff += sum(abs(sample24_at(uc, HEADER + 16 + f * 8) -
                                sample24_at(uc, HEADER + 20 + f * 8)) for f in range(16))
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    bind_voice(uc, 0, 2, alive=0xFF, mach=1, gen=80)
    set_controls(uc, [64, 0, 0, 32, 127, 64], loop=2, sprd=127)
    spread_lr_diff = 0
    for blk in range(4):
        render(uc, symbols, 0, trigger=(blk == 0))
        spread_lr_diff += sum(abs(sample24_at(uc, HEADER + 16 + f * 8) -
                                  sample24_at(uc, HEADER + 20 + f * 8)) for f in range(16))
    check("SPRD=0 keeps mono L==R while SPRD=127 pans alternating grains into a wide stereo cloud",
          mono_lr_diff == 0 and spread_lr_diff > 500_000,
          f"diff_0={mono_lr_diff}, diff_127={spread_lr_diff}")

    # Per-track audio engine latch (0x8000182a/0x80001832) stays independent of UI BANK_POINTER/PART_INDEX.
    uc.mem_write(BANK_PTR_AT, struct.pack(">I", BANK_BLOB + BANK_STRIDE))  # UI viewing Bank 1 Part 2
    uc.mem_write(PART_IDX_AT, b"\x02")
    uc.mem_write(ENG_TRK_BANK_AT, b"\x00" + b"\xff" * 7)                   # Audio engine T1 latched on Bank 0 Part 1
    uc.mem_write(ENG_TRK_PART_AT, b"\x01" + b"\xff" * 7)
    write_sample(uc, 2, 0, b"LATCHED_B0P1.wav", 2, 80, mono_data, 2,
                 part=1, gen=81, signed=True, bank_base=BANK_BLOB)
    uc.mem_write(BANK_BLOB + BANK_STRIDE + 2 * PART_SIZE + PART_MACH_OFFSET, b"\x00")  # UI Part is STATIC/unsigned!
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 0, 0], loop=2)
    render(uc, symbols, 0, trigger=True)
    latched_active, _, _, _, _ = struct.unpack(">5I", uc.mem_read(state, 20))
    latched_bank, latched_part = struct.unpack(">II", uc.mem_read(state + 42 * 4, 8))
    check("per-track audio engine latch (0x8000182a/1832) resolves playing Bank/Part independently of UI",
          latched_active == 1 and latched_bank == BANK_BLOB and latched_part == 1)
    # Restore standalone Unicorn BANK_POINTER.
    uc.mem_write(BANK_PTR_AT, struct.pack(">I", BANK))
    uc.mem_write(PART_IDX_AT, b"\x00")
    uc.mem_write(ENG_TRK_BANK_AT, b"\xff" * 8)
    uc.mem_write(ENG_TRK_PART_AT, b"\xff" * 8)

    # Live Recorder Buffer R1 (slot 128) Pass-1 growth, cross-track ARENA_BASE fallback, and SCAN=127 write-head follow.
    rec_samples = [1000 + f * 30 for f in range(160)]
    rec_pcm = b"".join(struct.pack(">hh", s, -s) for s in rec_samples)
    write_sample(uc, 128, 0, b"", 3, 512, rec_pcm, 4, gen=82, signed=True)
    uc.mem_write(REC_BANK_BITS, struct.pack(">I", 1))
    rec0_base = REC_STATE_BASE + REC_BANK_STRIDE
    uc.mem_write(rec0_base + 2, b"\x02")
    uc.mem_write(rec0_base + 24, struct.pack(">I", 68))
    uc.mem_write(rec0_base + 32, struct.pack(">I", 0))
    arena_block_1 = symbols["ARENA_BASE"] + 6144
    uc.mem_write(arena_block_1, rec_pcm)
    uc.mem_write(POOL_ROW_TABLE_PTR, struct.pack(">I", POOL_ROWS_MEM))
    uc.mem_write(POOL_PAGE_TABLE_PTR, struct.pack(">I", POOL_PAGES_MEM))
    uc.mem_write(POOL_ROWS_MEM + 128 * 4, struct.pack(">I", 10))
    uc.mem_write(POOL_PAGES_MEM + 10 * 2, struct.pack(">H", 1))

    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 0, 0], loop=2)
    pool_force_empty[0] = True
    render(uc, symbols, 0, trigger=True)
    live_frames_1 = struct.unpack(">I", uc.mem_read(state + 2 * 4, 4))[0]
    uc.mem_write(rec0_base + 24, struct.pack(">I", 96))
    render(uc, symbols, 0)
    render(uc, symbols, 0)
    live_frames_2 = struct.unpack(">I", uc.mem_read(state + 2 * 4, 4))[0]
    r1_mid_l = sample24_at(uc, HEADER + 16)
    r1_mid_r = sample24_at(uc, HEADER + 20)
    # Now enable SCAN=127 live write-head follow as live_pos advances to 160!
    set_controls(uc, [64, 127, 0, 0, 0, 0], loop=2)
    uc.mem_write(rec0_base + 24, struct.pack(">I", 160))
    render(uc, symbols, 0)
    followed_scan = struct.unpack(">I", uc.mem_read(state + 4 * 4, 4))[0] >> 8
    pool_force_empty[0] = False
    uc.mem_write(rec0_base + 2, b"\x00")
    check("live R1 recorder buffer tracks growing head, cross-track arena pages, and SCAN=127 write-head follow",
          live_frames_1 == 68 and live_frames_2 == 96
          and r1_mid_l == (rec_samples[32] << 8) and r1_mid_r == (-rec_samples[32] << 8)
          and followed_scan == 160 - 80,
          f"frames {live_frames_1}->{live_frames_2}, follow_scan={followed_scan}")

    # Longest supported sample guard (0xFFFFFF frames) without position wrap.
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    write_sample(uc, 2, 0, b"GRANmax.wav", 2, 0xFFFFFF, mono_data, 2, gen=83)
    set_controls(uc, [124, 0, 0, 0, 0, 0])
    render(uc, symbols, 0, trigger=True)
    stop_voice(uc, 0)
    grain0 = state + 13 * 4
    uc.mem_write(grain0, struct.pack(">IIIIII", 0xFFFFFE00, 131072, PHASE_CYCLE // 2, PHASE_CYCLE // 64, 2, 0))
    uc.mem_write(state + 13 * 4 + GRAIN_STATE_SIZE + 16, struct.pack(">I", 0))
    pool_samples[2] = (0xFFFFFF, 2, POOL_DATA_BASE)
    render(uc, symbols, 0, end=1)
    position = struct.unpack(">I", uc.mem_read(grain0, 4))[0]
    remaining = struct.unpack(">I", uc.mem_read(grain0 + 16, 4))[0]
    check("the longest supported sample ends without a fixed-point position wrap",
          position == 0xFFFFFE00 and remaining == 0)

    # Per-trig sample locks via voice+8 (ordinary -> GRAN A -> GRAN B -> ordinary) on unsigned FLEX track.
    gran_a = b"".join(struct.pack(">h", 9000) for _ in range(160))
    gran_b = b"".join(struct.pack(">h", -14000) for _ in range(160))
    ord_c = b"".join(struct.pack(">h", 25000) for _ in range(160))
    write_sample(uc, 6, 0, b"ORDINARY_BASE.wav", 2, 160, ord_c, 2, gen=84, assign_part=True, bind=True)
    write_sample(uc, 7, 0, b"GRAN_LOCK_A.wav", 2, 160, gran_a, 2, gen=85, assign_part=False, bind=False)
    write_sample(uc, 8, 0, b"GRAN_LOCK_B.wav", 2, 160, gran_b, 2, gen=86, assign_part=False, bind=False)
    uc.mem_write(state, bytes(TRACK_STATE_SIZE * TRACK_COUNT))
    set_controls(uc, [64, 0, 0, 0, 0, 0])
    render(uc, symbols, 0, trigger=True)
    check("unlocked ordinary base slot stays on stock FLEX",
          struct.unpack(">I", uc.mem_read(state, 4))[0] == 0)
    bind_voice(uc, 0, 7, alive=0xFF, mach=1, gen=87)
    render(uc, symbols, 0, trigger=True)
    render(uc, symbols, 0)
    out_a = sample24_at(uc, HEADER + 16 + 15 * 8) // 256
    check("ordinary -> GRAN trig lock activates GRANULAR on the locked slot",
          struct.unpack(">II", uc.mem_read(state, 8)) == (1, 7) and out_a > 8000,
          f"slot=7 sample={out_a}")
    bind_voice(uc, 0, 8, alive=0xFF, mach=1, gen=88)
    render(uc, symbols, 0, trigger=True)
    render(uc, symbols, 0)
    out_b = sample24_at(uc, HEADER + 16 + 15 * 8) // 256
    check("GRAN A -> GRAN B trig lock rebinds cleanly to GRAN B",
          struct.unpack(">II", uc.mem_read(state, 8)) == (1, 8) and out_b < -12000,
          f"slot=8 sample={out_b}")
    bind_voice(uc, 0, 6, alive=0xFF, mach=1, gen=89)
    tstr_seen_by_stock.clear()
    render(uc, symbols, 0, trigger=True)
    check("GRAN B -> ordinary trig releases GRANULAR takeover and leaves FLEX params intact",
          struct.unpack(">I", uc.mem_read(state, 4))[0] == 0 and tstr_seen_by_stock == [0])

    # Ordinary FLEX fast-path instruction count with a 245-byte nested path.
    long_path = (b"AUDIO/" + b"SUBDIR1234/" * 21 + b"ORDINARY_LONG.WAV")[:250]
    write_sample(uc, 9, 1, long_path, 3, 160, dc_data, 4, gen=90)
    uc.mem_write(state + TRACK_STATE_SIZE, bytes(TRACK_STATE_SIZE))
    start_first = render(uc, symbols, 1, trigger=True)
    start_cached = render(uc, symbols, 1, trigger=True)
    fast_call1 = render(uc, symbols, 1, start=0, end=0, trigger=False)
    fast_call2 = render(uc, symbols, 1, start=0, end=16, trigger=False)
    check("ordinary FLEX unlatched calls bypass path scanning in <= 22 instructions",
          fast_call1 <= 18 and fast_call2 <= 22 and start_cached < start_first,
          f"call1={fast_call1}, call2={fast_call2}, start_cold={start_first}, start_cached={start_cached}")

    # Pool lifetime & invalidation mid-tail.
    def arm_tail(gen_seed: int) -> None:
        uc.mem_write(PART_IDX_AT, b"\x00")
        uc.mem_write(ENG_BANK_PART_AT, b"\x00\x00")
        uc.mem_write(POOL_READY_AT, struct.pack(">I", 1))
        uc.mem_write(BANK + PART_MACH_OFFSET, b"\x01")
        uc.mem_write(LIVE_MACH_BASE, b"\x01")
        write_sample(uc, 10, 0, b"GRAN_TAIL.wav", 2, 160, gran_a, 2, gen=gen_seed)
        uc.mem_write(state, bytes(TRACK_STATE_SIZE))
        set_controls(uc, [64, 0, 0, 0, 127, 0])
        render(uc, symbols, 0, trigger=True)
        render(uc, symbols, 0)
        stop_voice(uc, 0)
        assert struct.unpack(">I", uc.mem_read(state, 4))[0] == 1

    arm_tail(100)
    pool_calls[0] = 0
    uc.mem_write(POOL_STATE + 10 * POOL_STATE_STRIDE + 20, struct.pack(">I", 101))
    uc.mem_write(POOL_PUB_GEN + 10 * 4, struct.pack(">I", 101))
    render(uc, symbols, 0)
    check("sample replacement mid-tail invalidates grains before any pool read",
          struct.unpack(">I", uc.mem_read(state, 4))[0] == 0 and pool_calls[0] == 0)

    arm_tail(110)
    pool_calls[0] = 0
    uc.mem_write(POOL_READY_AT, struct.pack(">I", 0))
    render(uc, symbols, 0)
    check("project reload teardown mid-tail invalidates grains without reading pool",
          struct.unpack(">I", uc.mem_read(state, 4))[0] == 0 and pool_calls[0] == 0)

    arm_tail(120)
    pool_calls[0] = 0
    uc.mem_write(PART_IDX_AT, b"\x01")
    uc.mem_write(ENG_BANK_PART_AT, b"\x00\x01")
    render(uc, symbols, 0)
    check("Part change mid-tail invalidates active granular state",
          struct.unpack(">I", uc.mem_read(state, 4))[0] == 0 and pool_calls[0] == 0)

    arm_tail(130)
    stop_voice(uc, 0)
    pool_calls[0] = 0
    render(uc, symbols, 0)
    check("FLEX -> THRU -> FLEX mid-tail kills stale tail and never resumes old voice",
          struct.unpack(">I", uc.mem_read(state, 4))[0] == 0 and pool_calls[0] == 0
          and bytes(uc.mem_read(HEADER + 16, 16 * 8)) == bytes(16 * 8))

    print(f"  [INFO] max observed renderer cost: {max_render_instructions[0]} "
          "Unicorn instructions per call (not ColdFire cycles)")


def main() -> None:
    global pool_samples
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("remix", nargs="?", default=os.environ.get("REMIX") or registry.fixture("GRANULAR"))
    args = parser.parse_args()
    rmx = registry.remix(args.remix)
    if "GRANULAR" not in rmx.modules:
        fail(f"{args.remix} carries no GRANULAR")
    result = subprocess.run([sys.executable, str(ROOT / "modules/granular/generate.py"), "--check"],
                            capture_output=True, text=True)
    if result.returncode:
        fail(((result.stdout + result.stderr).strip().splitlines() or ["?"])[-1])
    print("  [PASS] granular.s is what generate.py makes from granular.c")
    env = dict(os.environ, REMIX=args.remix, XBUS="1", SPEC="1")
    env.setdefault("BUILD", "0")
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools/build/build_bus.py")],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )
    if result.returncode:
        fail(f"building {args.remix} failed:\n{result.stdout}{result.stderr}")
    print(f"  [INFO] linked runtime freshly built for {args.remix}")
    has_machines = "MACHINES" in rmx.modules
    uc, symbols = load_runtime(has_machines)
    pool_samples = {}
    check_page_descriptor(uc, symbols, has_machines)
    check_render(uc, symbols)


if __name__ == "__main__":
    main()
