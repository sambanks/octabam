#!/usr/bin/env python3
"""GRANULAR through real FLEX pool reads, the sequencer, both DSPs and MAIN.

The default fixture is made by the firmware itself; no card or hardware is
needed. All images, projects, generated samples, audio and logs stay in out/.
This measures emulator instructions, not hardware cycles or deadlines.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import wave

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import toolpath  # noqa: E402,F401
import blockdump  # noqa: E402
import cf_frames  # noqa: E402
import ot_bank as ob  # noqa: E402
import ot_project as otp  # noqa: E402
import recloop  # noqa: E402
import verify_repitch as source  # noqa: E402
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
SR = 44100
FRAMES = 2 * SR
DENSE_SOURCE_FRAMES = 4 * SR
TAIL_SOURCE_FRAMES = SR // 4
BASE = 0x40000400
POOL = 0x46C922C4
POOL_STRIDE = 44
STATE_SIZE = 256
GRAIN_SIZE = 6 * 4
DEFAULTS = (64, 0, 48, 64, 80, 0)
STOCK_DEFAULTS = (64, 0, 0, 127, 0, 79)
STOP_FRAME = 1600
SLEEP_DUMP_FRAME = 2500
RESTART_FRAME = 3200
TAIL_SWITCH_FRAME = 800
TAIL_RETURN_FRAME = 1000
BANK0_T1_MACH = 0x40170F82


@dataclass(frozen=True)
class Case:
    name: str
    controls: tuple[int, ...] = DEFAULTS
    bits: int = 16
    channels: int = 2
    frames: int = 2000
    tracks: tuple[tuple[int, bool], ...] = ((0, True),)
    effect_load: bool = False
    source_frames: int = FRAMES
    loop: int = 1
    tstr: int = 0
    tempo: int = 120
    frame_profile: bool = False
    signed: bool = False
    recorder_live: bool = False
    slce: int = 0
    shmr: int = 0
    rev: int = 0
    srev: int = 0
    sprd: int = 0


CASES = {
    c.name: c for c in (
        Case("passthrough", STOCK_DEFAULTS, tracks=((0, False),)),
        Case("eight-stock-longpath", STOCK_DEFAULTS, frames=2500,
             tracks=tuple((t, False) for t in range(8)), frame_profile=True),
        Case("scan", frames=5000),
        Case("pitch-down", (4, 0, 127, 0, 0, 0)),
        Case("pitch-unity", (64, 0, 127, 0, 0, 0)),
        Case("pitch-up", (124, 0, 127, 0, 0, 0)),
        Case("pitch-up-end", (124, 127, 127, 0, 0, 0)),
        Case("pitch-semitone", (69, 0, 127, 0, 0, 0)),
        Case("scan-position", (64, 127, 127, 0, 0, 0)),
        Case("mono16", (64, 0, 127, 0, 0, 0), channels=1),
        Case("mono24", (64, 0, 127, 0, 0, 0), bits=24, channels=1),
        Case("stereo24", (64, 0, 127, 0, 0, 0), bits=24),
        Case("density-one", (64, 0, 48, 0, 0, 0), frames=3000),
        Case("density", (64, 0, 48, 0, 127, 0)),
        Case("size", (64, 0, 0, 0, 127, 0)),
        Case("scatter", (64, 0, 48, 64, 80, 40)),
        Case("scan-end", (64, 0, 48, 127, 80, 0), frames=5000),
        Case("loop-wrap", (64, 0, 127, 127, 0, 0), frames=5000, signed=True, loop=2),
        Case("loop-pipo", (64, 0, 127, 127, 0, 0), frames=4900, signed=True, loop=3),
        Case("slice-window", (64, 0, 127, 127, 0, 40), frames=5200, signed=True, loop=2, slce=1),
        Case("shimmer", (64, 0, 127, 0, 0, 0), signed=True, loop=2, shmr=127),
        Case("grain-reverse", (64, 0, 127, 0, 0, 0), signed=True, rev=1),
        Case("scan-reverse", (64, 0, 127, 64, 0, 0), frames=5000, signed=True, srev=1),
        Case("stereo-spread", (64, 0, 127, 64, 127, 40), channels=1, signed=True, loop=2, sprd=127),
        Case("machine-signed", (4, 0, 127, 0, 0, 0), signed=True),
        Case("recorder-live", (4, 0, 127, 0, 0, 0), frames=4000,
             tracks=((4, True),), signed=True, loop=2, recorder_live=True),
        Case("recorder-follow", (4, 127, 127, 0, 0, 0), frames=4000,
             tracks=((4, True),), signed=True, loop=2, recorder_live=True),
        Case("retrigger", frames=9000),
        Case("stop", frames=5000, source_frames=SR // 2, loop=0, frame_profile=True),
        Case("locks", (64, 0, 127, 0, 0, 0), frames=4000),
        Case("sample-locks", STOCK_DEFAULTS, frames=8500, tracks=((0, False),)),
        Case("scenes", (64, 0, 48, 0, 0, 0), frames=4000),
        Case("lfo", (64, 0, 48, 0, 127, 0), frames=4000),
        Case("thru-tail", (64, 0, 127, 0, 127, 0), frames=1600,
             source_frames=TAIL_SOURCE_FRAMES, loop=0),
        Case("part-tail", (64, 0, 127, 0, 127, 0), frames=1600,
             source_frames=TAIL_SOURCE_FRAMES, loop=0),
        Case("slot-clear-tail", (64, 0, 127, 0, 127, 0), frames=1600,
             source_frames=TAIL_SOURCE_FRAMES, loop=0),
        Case("reload-tail", (64, 0, 127, 0, 127, 0), frames=2000,
             source_frames=TAIL_SOURCE_FRAMES, loop=0),
        Case("mixed", tracks=((0, True), (4, False))),
        Case("two-tracks", frames=4000, tracks=((0, True), (4, True)), frame_profile=True),
        Case("tstr-off", frames=3000, tracks=((0, True), (4, True)),
             tstr=0, tempo=96, frame_profile=True),
        Case("tstr-norm", frames=3000, tracks=((0, True), (4, True)),
             tstr=2, tempo=96, frame_profile=True),
        Case("one-dense", (69, 0, 0, 127, 127, 127), frames=4000,
             tracks=((0, True),), source_frames=DENSE_SOURCE_FRAMES, frame_profile=True),
        Case("two-dense", (69, 0, 0, 127, 127, 127), frames=4000,
             tracks=((0, True), (4, True)), source_frames=DENSE_SOURCE_FRAMES, frame_profile=True),
        Case("three-dense", (69, 0, 0, 127, 127, 127), frames=4000,
             tracks=((0, True), (1, True), (4, True)),
             source_frames=DENSE_SOURCE_FRAMES, frame_profile=True),
        Case("four-dense", (69, 0, 0, 127, 127, 127), frames=4000,
             tracks=((0, True), (1, True), (4, True), (5, True)),
             source_frames=DENSE_SOURCE_FRAMES, frame_profile=True),
        Case("four-stock", STOCK_DEFAULTS,
             tracks=((0, False), (1, False), (4, False), (5, False))),
        Case("four-tracks", tracks=((0, True), (1, True), (4, True), (5, True)),
             frame_profile=True),
        Case("bus-sends", frames=4000, tracks=((0, True), (4, True)), effect_load=True),
        Case("effects-stock", frames=4000, tracks=((0, True), (4, True)), effect_load=True),
        Case("effects", frames=4000, tracks=((0, True), (4, True)), effect_load=True),
    )
}


def require(label: str, ok: bool, detail: str = "") -> None:
    if not ok:
        raise RuntimeError(f"{label}: {detail}")
    print(f"  [PASS] {label}" + (f" -- {detail}" if detail else ""), flush=True)


def run(command: list[str], log: pathlib.Path, timeout: int = 600) -> str:
    with log.open("w") as stream:
        stream.write(" ".join(command) + "\n")
        stream.flush()
        result = subprocess.run(command, cwd=ROOT, stdout=stream,
                                stderr=subprocess.STDOUT, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"exit {result.returncode}: {log}")
    return log.read_text()


def make_sample(path: pathlib.Path, bits: int, channels: int,
                normal: bool = False, total_frames: int = FRAMES,
                base_hz: float | None = None, segmented: bool = True) -> None:
    width = bits // 8
    amplitude = round(0.45 * (1 << (bits - 1)))
    fund = base_hz if base_hz is not None else (660.0 if normal else 300.0)
    raw = bytearray()
    for frame in range(total_frames):
        segment = (frame // SR) if segmented else 0
        time = (frame % SR) / SR if segmented else frame / SR
        for channel in range(channels):
            frequency = fund * (segment + 1)
            if channel:
                frequency *= 1.5
            value = round(amplitude * math.sin(2 * math.pi * frequency * time))
            raw.extend(value.to_bytes(width, "little", signed=True))
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(SR)
        wav.writeframes(raw)


def build_case_samples(directory: pathlib.Path, case: Case) -> list[tuple[pathlib.Path, str]]:
    """Return [(local_wav_path, card_relative_path)] for every slot in the fixture."""
    if case.name == "sample-locks":
        specs = [
            ("NORMAL_BASE.wav", 660.0, False),
            ("GRAN_A.wav", 300.0, False),
            ("NORMAL_LOCK.wav", 520.0, False),
            ("GRAN_B.wav", 400.0, False),
        ]
        out = []
        for filename, hz, seg in specs:
            p = directory / filename
            make_sample(p, case.bits, case.channels, base_hz=hz, segmented=seg)
            out.append((p, f"AUDIO/{filename}"))
        return out

    if case.name == "eight-stock-longpath":
        nested = (
            "AUDIO/LONG_FOLDER_ALPHA_0123456789/LONG_FOLDER_BRAVO_0123456789/"
            "LONG_FOLDER_CHARLIE_0123456789/LONG_FOLDER_DELTA_0123456789"
        )
        shared = directory / "ORDINARY_LONG.wav"
        make_sample(shared, case.bits, case.channels, normal=True)
        return [(shared, f"{nested}/ORDINARY_TRACK_{t + 1}_LONG_SAMPLE.WAV") for t in range(8)]

    use_normal = (not case.tracks[0][1]) or case.name == "machine-signed"
    first = directory / ("NORMAL.wav" if use_normal else "GRAN_SOURCE.wav")
    make_sample(first, case.bits, case.channels, use_normal,
                total_frames=case.source_frames,
                segmented=(case.source_frames == FRAMES))
    out = [(first, f"AUDIO/{first.name}")]
    if any(not granular for _, granular in case.tracks) and case.tracks[0][1]:
        second = directory / "NORMAL.wav"
        make_sample(second, case.bits, case.channels, True,
                    total_frames=case.source_frames,
                    segmented=(case.source_frames == FRAMES))
        out.append((second, f"AUDIO/{second.name}"))
    return out


def prepare_project(template: pathlib.Path, dest: pathlib.Path, case: Case,
                    samples: list[tuple[pathlib.Path, str]]) -> None:
    source.SAMPLE_REL = samples[0][1]
    source.build_project(template, dest, case.tstr, 2, case.tempo, 64, 127)
    loopmode = 1 if case.loop else 0
    for project in dest.glob("project.*"):
        if project.suffix not in (".work", ".strd"):
            continue
        raw = project.read_bytes()
        raw = re.sub(rb"(?m)^LOOPMODE=\d+", f"LOOPMODE={loopmode}".encode(), raw)
        settings = {
            "SCENE_A_MUTE": 0 if case.name == "scenes" else 1,
            "SCENE_B_MUTE": 0 if case.name == "scenes" else 1,
            "LOAD_24BIT_FLEX": int(case.bits == 24),
        }
        for key, value in settings.items():
            raw, count = re.subn(rb"(?m)^" + key.encode() + rb"=[^\r\n]*",
                                 key.encode() + b"=" + str(value).encode(), raw)
            if not count:
                raise RuntimeError(f"{project}: missing {key}")
        for slot, (_, rel_path) in enumerate(samples[1:], 2):
            raw += (
                f"\r\n[SAMPLE]\r\nTYPE=FLEX\r\nSLOT={slot:03d}\r\n"
                f"PATH=../{rel_path}\r\nTRIM_BARSx100=100\r\n"
                f"LOOP_BARSx100=100\r\nBPMx24=2880\r\nTSMODE=2\r\n"
                f"LOOPMODE={loopmode}\r\nGAIN=48\r\nTRIGQUANTIZATION=-1\r\n"
                "[/SAMPLE]\r\n\r\n"
            ).encode()
        project.write_bytes(raw)
    for markers in dest.glob("markers.*"):
        if markers.suffix not in (".work", ".strd"):
            continue
        raw = bytearray(markers.read_bytes())
        for slot in range(len(samples)):
            at = 0x16 + 784 * slot
            rec = bytearray(784)
            struct.pack_into(">III", rec, 0, 0, case.source_frames, 0)
            if case.name == "slice-window" and slot == 0:
                struct.pack_into(">III", rec, 12, 0, SR, 0)
                struct.pack_into(">III", rec, 24, SR, 2 * SR, 0)
                struct.pack_into(">I", rec, 780, 2)
            raw[at:at + 784] = rec
        raw[-2:] = (sum(raw[0x10:-2]) & 0xFFFF).to_bytes(2, "big")
        markers.write_bytes(raw)
    for bank in dest.glob("bank*.work"):
        def mutate(data: bytearray) -> None:
            for part in range(otp.NPARTS_ALL):
                base = otp.PART_BASE + part * otp.PART_STRIDE
                for track in range(8):
                    data[base + otp.MTYPE_OFF + track] = 2 if (case.name == "part-tail" and part in (1, 5)) else 0
                    data[base + otp.FX1_OFF + track] = 0
                    data[base + otp.FX2_OFF + track] = 0
                    page = base + 9 + 0x11A + track * 24
                    data[page:page + 6] = bytes((32, 32, 32, 0, 0, 0))
                    data[page + 6:page + 12] = bytes((0, 127, 127, 64, 64, 127))
                if case.name == "part-tail" and part in (1, 5):
                    continue
                for track, granular in case.tracks:
                    data[base + otp.MTYPE_OFF + track] = 1
                    if case.recorder_live:
                        slot = 128
                    elif case.name == "eight-stock-longpath":
                        slot = track
                    elif case.name == "sample-locks":
                        slot = 0
                    else:
                        slot = 0 if granular or len(samples) == 1 else 1
                    data[base + 0x2D4 + track * 5] = slot
                    controls = case.controls if (granular or case.name == "sample-locks") else STOCK_DEFAULTS
                    at = base + source.VALUES_OFF + track * 30 + 6
                    data[at:at + 6] = bytes(controls)
                    sig_at = base + 9 + 0x3C + track * 30
                    data[sig_at:sig_at + 3] = (
                        b"GR\x01" if (granular and case.signed) else b"\x00\x00\x00"
                    )
                    setup = base + source.SETUP_OFF + track * 30 + 6
                    data[setup + 0] = case.loop if granular else (1 if case.loop else 0)
                    if granular and case.signed:
                        data[setup + 1] = case.slce
                        data[setup + 2] = case.shmr
                        data[setup + 3] = case.rev
                        data[setup + 4] = case.srev
                        data[setup + 5] = case.sprd
                    else:
                        data[setup + 4] = case.tstr
                if case.recorder_live:
                    rec0 = base + otp.REC_SETUP_OFF
                    data[rec0 + 0] = 1   # INAB = A B
                    data[rec0 + 1] = 0   # INCD = -
                    data[rec0 + 2] = 15  # RLEN = 16 steps
                    data[rec0 + 3] = 1   # TRIG = ONE2
                    data[rec0 + 4] = 0   # SRC3 = -
                    data[rec0 + 5] = 0   # LOOP = OFF
                if case.name == "lfo":
                    page = base + 9 + 0x11A
                    data[page] = 48
                    data[page + 3] = 24
                    setup = base + 9 + 0x2F2
                    data[setup] = 0
                    data[setup + 3] = 1
                if case.name == "scenes":
                    data[base + 9 + 0x10:base + 9 + 0x12] = bytes((0, 1))
                    for scene, pitch in ((0, 64), (1, 124)):
                        at = base + 9 + 0x662 + scene * 8 * 32
                        data[at:at + 32] = b"\xff" * 32
                        data[at] = pitch
            pat_len = (
                24 if case.name == "sample-locks"
                else (64 if (case.name.endswith("-tail") or case.name in ("loop-wrap", "loop-pipo")) else 16)
            )
            for pattern in range(16):
                tail = otp.PTRN0 + (pattern + 1) * otp.PTRN_FSTRIDE - 11
                data[tail + 2:tail + 4] = bytes((pat_len, 2))
                for track in range(8):
                    at = otp.trac_off(pattern, track)
                    data[at:at + 64] = bytes(64)
                    data[at + ob.TRK_LENGTH] = pat_len
                    data[at + 0x59:at + 0x59 + 64 * 32] = b"\xff" * (64 * 32)
                for track, _ in case.tracks:
                    at = otp.trac_off(pattern, track)
                    if case.recorder_live:
                        data[at + 7] = 1 << 2  # PLAY trig on step 3 (after R1 records 2 steps)
                    else:
                        data[at + 7] = 1
                    if case.name == "eight-stock-longpath":
                        data[at:at + 8] = ((1 << 0) | (1 << 8)).to_bytes(8, "big")
                    elif case.name == "locks":
                        data[at:at + 8] = ((1 << 0) | (1 << 4) | (1 << 8)).to_bytes(8, "big")
                        data[at + 0x59 + 4 * 32] = 124
                    elif case.name == "slice-window":
                        data[at:at + 8] = ((1 << 0) | (1 << 8)).to_bytes(8, "big")
                        data[at + 0x59 + 0 * 32 + 1] = 0
                        data[at + 0x59 + 8 * 32 + 1] = 2
                    elif case.name == "sample-locks":
                        # Steps 0 (unlocked base 660Hz), 4 (GRAN_A 300Hz), 8 (NORMAL_LOCK 520Hz),
                        # 12 (GRAN_A 300Hz), 16 (GRAN_B 400Hz), 20 (unlocked base 660Hz).
                        mask = (1 << 0) | (1 << 4) | (1 << 8) | (1 << 12) | (1 << 16) | (1 << 20)
                        data[at:at + 8] = mask.to_bytes(8, "big")
                        for step, locked_slot in ((4, 1), (8, 2), (12, 1), (16, 3)):
                            lock_at = at + 0x59 + step * 32
                            data[lock_at + 31] = locked_slot
                            if locked_slot in (1, 3):
                                # Lock GRANULAR SIZE=48, SPEED=64, DENS=80, SCAT=0 while keeping
                                # the Part's base controls at stock FLEX neutral (RATE=127, RTRG=0).
                                data[lock_at + 2] = 48
                                data[lock_at + 3] = 64
                                data[lock_at + 4] = 80
                                data[lock_at + 5] = 0
                if case.recorder_live:
                    rec_trac = otp.trac_off(pattern, 0)
                    data[rec_trac + 0x20 + 7] = 1  # T1 REC1 (INAB) trig on step 1
        otp._bank_write(dest, int(bank.stem[4:]), mutate, guard=False)


def effect_layout(project: pathlib.Path, remix: str, case: Case) -> None:
    selected = registry.remix(remix)
    modules = registry.bound(selected)
    aux_frame = "AUX FRAME" in selected.modules
    if "SEND" in selected.modules:
        otp.host_rig(project, remix, guard=False)
        for track in range(1, 9):
            otp.set_fx(project, "fx1", track, 0, guard=False)
            if track == 8:
                otp.set_fx(project, "fx2", track, "DELAY",
                           page=[48, 32, 0, 64, 0, 0], guard=False)
                continue
            key = ("SEND" if aux_frame
                   else {1: "DELAY SERVER", 5: "REVERB SERVER"}.get(track, "SEND"))
            module = modules[key]
            controls = otp.module_defaults(module, {"DEL": 0, "REV": 0})
            otp.set_fx(project, "fx2", track, module.menu.fx2_id,
                       page=controls[:6], page2=controls[6:], guard=False)
    if not case.effect_load:
        return
    if "SEND" in selected.modules:
        if case.name != "bus-sends":
            for track, _ in case.tracks:
                module = modules["CHARACTER"]
                controls = otp.module_defaults(module, {"DRV": 32, "MIX": 80})
                otp.set_fx(project, "fx1", track + 1, module.menu.fx2_id,
                           page=controls[:6], page2=controls[6:], guard=False)
        for track, effect in ((1, "DELAY SERVER"), (5, "REVERB SERVER")):
            key = "SEND" if aux_frame else effect
            module = modules[key]
            controls = otp.module_defaults(module, {"DEL": 50, "REV": 50})
            otp.set_fx(project, "fx2", track, module.menu.fx2_id,
                       page=controls[:6], page2=controls[6:], guard=False)
    elif "MODULATION" in selected.modules:
        if case.name != "effects-stock":
            for track, effect in ((1, "MODULATION"), (5, "SPECTRUM")):
                module = modules[effect]
                knobs = ({"MODE": 1, "MIX": 80} if effect == "MODULATION"
                         else {"MODE": 1, "FREQ": 80, "RES": 40})
                controls = otp.module_defaults(module, knobs)
                otp.set_fx(project, "fx1", track, module.menu.fx2_id, page=controls[:6],
                           page2=controls[6:], guard=False)
        otp.set_fx(project, "fx2", 1, "DELAY", page=[48, 32, 80, 64, 0, 0], guard=False)
        otp.set_fx(project, "fx2", 5, "DARK REV", page=[64, 64, 32, 64, 64, 80], guard=False)
    else:
        if case.name != "effects-stock":
            otp.set_fx(project, "fx1", 1, "FILTER", page=[64, 64, 16, 0, 0, 0], guard=False)
            otp.set_fx(project, "fx1", 5, "CHORUS", page=[64, 64, 64, 0, 64, 80], guard=False)
        otp.set_fx(project, "fx2", 1, "DELAY", page=[48, 32, 80, 64, 0, 0], guard=False)
        otp.set_fx(project, "fx2", 5, "DARK REV", page=[64, 64, 32, 64, 64, 80], guard=False)


def fader(xf: int) -> str:
    weight = (((-258 * xf) & 0xFFFF) << 16) | ((0x8000 + 258 * xf) & 0xFFFF)
    values = [(0x80003C60 + track * 4, weight.to_bytes(4, "big")) for track in range(10)]
    values.append((0x460D16C8, xf.to_bytes(4, "big")))
    return ";".join(f"{address + index:#x}={value:#x}"
                    for address, data in values for index, value in enumerate(data))


def summarize_profile(path: pathlib.Path, transport_start_samples: int,
                      total_frames: int) -> dict:
    ips, rows = cf_frames.load(path)
    budget = ips * 16.0
    # Align to the final `total_frames` rows corresponding to active transport frames.
    play_rows = rows[-total_frames:] if len(rows) >= total_frames else rows
    isr = [r["isr"] for r in play_rows]
    step1_isr = max(isr[:24]) if isr else 0
    settled = isr[32:] if len(isr) > 32 else isr
    return {
        "budget_instructions": round(budget),
        "frames_profiled": len(play_rows),
        "isr_mean_instructions": round(statistics.fmean(isr), 1) if isr else 0.0,
        "isr_settled_mean_instructions": round(statistics.fmean(settled), 1) if settled else 0.0,
        "isr_median_instructions": round(statistics.median(isr), 1) if isr else 0.0,
        "isr_max_instructions": max(isr, default=0),
        "isr_step1_peak_instructions": step1_isr,
        "isr_mean_pct": round(statistics.fmean(isr) * 100.0 / budget, 2) if isr else 0.0,
        "isr_max_pct": round(max(isr, default=0) * 100.0 / budget, 2),
        "late_frames": sum(1 for r in play_rows if r["total"] > budget * 1.005),
        "rows": play_rows,
    }


def measure(case: Case, work: pathlib.Path, image: pathlib.Path,
            symbols: dict[str, int], card: pathlib.Path, demand: list[dict],
            stock_control: bool = False, aux_frame: bool = False) -> dict:
    bank = (card.parent / "project/bank01.work").read_bytes()
    expected = (bank[otp.PART_BASE + otp.FX1_OFF:otp.PART_BASE + otp.FX1_OFF + 8]
                + bank[otp.PART_BASE + otp.FX2_OFF:otp.PART_BASE + otp.FX2_OFF + 8])
    used_demand = [
        record for record in demand
        if case.effect_load and (
            record["id"] in expected
            or (aux_frame and record["key"] in ("DELAY SERVER", "REVERB SERVER"))
        )
    ]
    pool_dump_base = POOL + (128 * POOL_STRIDE if case.recorder_live else 0)
    dumps = [
        f"{symbols['gr_state']:#x},{STATE_SIZE * 8}={work / 'gr_state.bin'}",
        f"{symbols['gr_page_descriptor']:#x},402={work / 'descriptor.bin'}",
        f"{pool_dump_base:#x},{POOL_STRIDE * (2 if case.recorder_live else 8)}={work / 'pool.bin'}",
        f"0x80000810,576={work / 'lanes.bin'}",
        f"0x80000ec4,16={work / 'ids.bin'}",
    ]
    command = [
        str(EMU), "--image", str(image), "--card", str(card),
        "--set", "OCTABAM", "--project", "RIG", "--sequencer", "--internal-clock",
        "--frames", str(case.frames), "--load-ms", "90000", "--dsp",
        "--main-level", "64", "--audio-out", str(work / "port"),
        "--mem-dump", ";".join(dumps),
    ]
    if case.recorder_live:
        command += ["--audio-in", "tones"]
    if case.frame_profile:
        command += ["--frame-profile", str(work / "frames.tsv")]
    if not stock_control and any(granular for _, granular in case.tracks):
        first_track = case.tracks[0][0]
        command += ["--step", f"-:call:{symbols['gr_resolve_page']:#x},0x400d31ae,0x400e21e0,0,{first_track}"]
    need_blocks = (
        (len(case.tracks) > 1 and case.name != "eight-stock-longpath")
        or case.name == "passthrough"
    )
    if need_blocks:
        command += ["--block-dump", str(work / "blocks.bin")]
    if case.name == "stop":
        midi = work / "stop.mid"
        midi.write_text(f"{STOP_FRAME} fc\n{RESTART_FRAME} fa\n")
        command += [
            "--midi", str(midi),
            "--step", f"{SLEEP_DUMP_FRAME}:dump:{symbols['gr_state']:#x},4={work / 'sleep_active.bin'}",
            "--step", f"{RESTART_FRAME + 400}:dump:{symbols['gr_state']:#x},4={work / 'wake_active.bin'}",
        ]
    if case.name == "thru-tail":
        command += [
            "--step", f"{TAIL_SWITCH_FRAME}:poke:{BANK0_T1_MACH:#x}=2",
            "--step", f"{TAIL_SWITCH_FRAME}:call:0x40009094,0,0",
            "--step", f"{TAIL_SWITCH_FRAME + 120}:dump:{symbols['gr_state']:#x},4={work / 'mid_thru.bin'}",
            "--step", f"{TAIL_RETURN_FRAME}:poke:{BANK0_T1_MACH:#x}=1",
            "--step", f"{TAIL_RETURN_FRAME}:call:0x40009094,0,0",
        ]
    elif case.name == "part-tail":
        command += ["--step", f"{TAIL_SWITCH_FRAME}:call:0x4004a8a4,1"]
    elif case.name == "slot-clear-tail":
        command += ["--step", f"{TAIL_SWITCH_FRAME}:call:0x40025288,1,0"]
    elif case.name == "reload-tail":
        command += [
            "--step", f"{TAIL_SWITCH_FRAME}:call:0x40096f24",
            "--step", f"{TAIL_SWITCH_FRAME + 100}:call:0x400909d8",
        ]
    if case.name == "scenes":
        # Sequencer setup reapplies the Part after the '-' steps; seed A afterwards.
        command += ["--poke", fader(127), "--step", f"2000:poke:{fader(0)}"]
    if case.name == "lfo":
        command += ["--watch-mem", f"{symbols['gr_state'] + 13 * 4 + 4:#x},4"]
    if used_demand:
        peeks = {}
        for record in used_demand:
            for core in (0, 1):
                peeks[core, "X", 0x33DA3 + 8 * record["index"]] = 8
                for home in record["homes"]:
                    key = core, "P", home["addr"]
                    peeks[key] = max(peeks.get(key, 0), len(home["words"]))
        command += ["--dsp-peek", ";".join(
            f"{core}:{space}:{address:x},{length}"
            for (core, space, address), length in peeks.items())]
    text = run(command, work / "port.log")
    require(f"{case.name}: firmware completed every requested frame",
            bool(re.search(rf"frames run : {case.frames}\b.*run ended REACHED", text)))
    marker = re.search(r"port_core0\.wav, .*?transport start at frame (\d+)", text)
    if marker is None:
        raise RuntimeError(f"missing MAIN transport marker: {work / 'port.log'}")
    channels = source.read_wav24(work / "port_core0.wav")
    if len(channels) < 4:
        raise RuntimeError(f"no MAIN L/R slots: {work / 'port_core0.wav'}")
    start = int(marker.group(1))
    audio = [channel[start:] for channel in channels[2:4]]
    require(f"{case.name}: MAIN L/R carry audio",
            all(len(channel) >= case.frames * 16 - 64 and
                max(map(abs, channel), default=0) > 1000 for channel in audio))
    with wave.open(str(work / "main.wav"), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(3)
        wav.setframerate(SR)
        wav.writeframes(b"".join(sample.to_bytes(3, "little", signed=True)
                                for pair in zip(*audio) for sample in pair))
    meter = re.search(r"^cpu .*?(\d+) per frame", text, re.M)
    if meter is None:
        raise RuntimeError(f"missing ColdFire instruction measurement: {work / 'port.log'}")
    state = (work / "gr_state.bin").read_bytes()
    pools = (work / "pool.bin").read_bytes()
    ids = (work / "ids.bin").read_bytes()
    if case.name not in ("part-tail", "reload-tail"):
        require(f"{case.name}: live FX ids equal the staged project", ids == expected,
                f"live={ids.hex()}, expected={expected.hex()}")
    if not stock_control and any(granular for _, granular in case.tracks) and not case.name.endswith("-tail"):
        descriptor = (work / "descriptor.bin").read_bytes()
        stock = (ROOT / "out/raw/section_3_MAIN_OS.bin").read_bytes()
        original = stock[0x400D31AE - BASE:0x400D31AE - BASE + 402]
        require(f"{case.name}: real-port descriptor retains stock header and enables",
                descriptor[:9] == original[:9] and descriptor[0x142:] == original[0x142:]
                and descriptor[9:18] == b"GRANULAR\0")
        flags, count = struct.unpack_from(">I", pools)[0], struct.unpack_from(">I", pools, 16)[0]
        if case.recorder_live:
            require(f"{case.name}: R1 pool buffer captured live stereo frames",
                    (flags & 1) == 1 and count >= 32000,
                    f"flags={flags:#x}, frames={count}")
        else:
            require(f"{case.name}: firmware loaded the requested sample format",
                    (flags & 3) == ((2 if case.bits == 16 else 0) | (case.channels - 1))
                    and count == case.source_frames, f"flags={flags:#x}, frames={count}")
    if case.name == "eight-stock-longpath" and not stock_control:
        for track in range(8):
            active = struct.unpack_from(">I", state, track * STATE_SIZE)[0]
            require(f"eight-stock-longpath: T{track + 1} stays unlatched on stock FLEX",
                    active == 0)
    track_audio = {}
    if need_blocks:
        classes = blockdump.classes(blockdump.read(work / "blocks.bin"))
        for track, granular in case.tracks:
            source_audio = [recloop.track_audio(classes, track + 1, right)
                            for right in (False, True)]
            chain_audio = [recloop.readback_audio(classes, track + 1, right)
                           for right in (False, True)]
            require(f"{case.name}: T{track + 1} source reaches its DSP chain",
                    all(max(map(abs, channel), default=0) > 1000 for channel in source_audio)
                    and all(max(map(abs, channel), default=0) > 100 for channel in chain_audio))
            if not stock_control:
                active = struct.unpack_from(">I", state, track * STATE_SIZE)[0]
                require(f"{case.name}: T{track + 1} selects {'GRANULAR' if granular else 'stock FLEX'}",
                        bool(active) == granular)
            track_audio[track] = {"source": source_audio, "chain": chain_audio}
    profile = None
    if case.frame_profile and (work / "frames.tsv").is_file():
        profile = summarize_profile(work / "frames.tsv", start, case.frames)
    return {"audio": audio, "state": state, "log": text, "work": work,
            "tracks": track_audio, "cpu_per_frame": int(meter.group(1)),
            "demand": used_demand, "profile": profile}


def tone(result: dict, expected: float, start: float = 0.25,
         end: float = 0.55, channel: int = 0) -> float:
    values = result["audio"][channel][round(start * SR):round(end * SR)]
    frequency = source.pitch(values)
    cents = 1200 * math.log2(frequency / expected) if frequency > 0 else float("inf")
    require("MAIN pitch matches the requested musical ratio", abs(cents) <= 1,
            f"{frequency:.4f} Hz, target {expected:.4f} Hz, {cents:.3f} cents")
    return frequency


def tone_residual(result: dict, frequency: float, channel: int) -> float:
    values = result["audio"][channel][round(0.25 * SR):round(0.55 * SR)]
    basis = [(math.sin(2 * math.pi * frequency * index / SR),
              math.cos(2 * math.pi * frequency * index / SR))
             for index in range(len(values))]
    offset = sum(values) / len(values)
    sine = 2 * sum(value * pair[0] for value, pair in zip(values, basis)) / len(values)
    cosine = 2 * sum(value * pair[1] for value, pair in zip(values, basis)) / len(values)
    error = sum((value - offset - sine * pair[0] - cosine * pair[1]) ** 2
                for value, pair in zip(values, basis))
    residual = math.sqrt(error / sum(value * value for value in values))
    require(f"MAIN {'LR'[channel]} preserves the unscattered source tone",
            residual <= 0.01, f"relative RMS residual {residual:.6f} <= 0.01")
    return residual


def comparisons(bus: bool) -> dict[str, str]:
    return {"density": "density-one", "size": "density", "scatter": "scan",
            "grain-reverse": "pitch-unity",
            "tstr-norm": "tstr-off",
            "bus-sends": "two-tracks", "effects-stock": "two-tracks",
            "effects": "bus-sends" if bus else "effects-stock"}


def validate(case: Case, result: dict, prior: dict[str, dict]) -> dict:
    metrics = {
        "cpu_instructions_per_frame": result["cpu_per_frame"],
        "main_peak_24bit": [max(map(abs, channel)) for channel in result["audio"]],
        "main_rms_24bit": [math.sqrt(sum(value * value for value in channel) / len(channel))
                          for channel in result["audio"]],
        "main_clipped_samples": [sum(abs(value) >= 0x7FFFFE for value in channel)
                                 for channel in result["audio"]],
    }
    if result["profile"] is not None:
        prof = {k: v for k, v in result["profile"].items() if k != "rows"}
        metrics["frame_profile"] = prof
    if not case.effect_load and case.name not in ("eight-stock-longpath", "four-dense"):
        require(f"{case.name}: the dry fixture does not clip MAIN",
                not any(metrics["main_clipped_samples"]),
                f"L/R clipped samples {metrics['main_clipped_samples']}")
    if case.name in ("two-tracks", "four-tracks", "four-stock", "eight-stock-longpath"):
        frequencies = (660, 990) if case.name in ("four-stock", "eight-stock-longpath") else (300, 450)
        if case.name != "eight-stock-longpath":
            metrics["tone_residual_rms"] = [
                tone_residual(result, frequency, channel)
                for channel, frequency in enumerate(frequencies)]
        for channel, frequency in enumerate(frequencies):
            tone(result, frequency, channel=channel)
    if case.name == "pitch-up-end":
        # SCAN=127 near END of the 2-second segmented file (second half is 600 Hz L / 900 Hz R),
        # pitched up +12 st (2.0x) -> 1200 Hz L / 1800 Hz R with full clamped grain span.
        metrics["pitch_hz"] = tone(result, 1200)
        tone(result, 1800, channel=1)
    elif case.name.startswith("pitch-"):
        ratio = 2 ** ((case.controls[0] - 64) / 60)
        metrics["pitch_hz"] = tone(result, 300 * ratio)
    elif case.name in ("mono16", "mono24", "stereo24"):
        metrics["pitch_hz"] = tone(result, 300)
        tone(result, 300 if case.channels == 1 else 450, channel=1)
    elif case.name == "scan-position":
        metrics["pitch_hz"] = tone(result, 600)
    elif case.name in ("scan", "retrigger"):
        tone(result, 300)
        tone(result, 600, 1.15, 1.45)
        if case.name == "retrigger":
            tone(result, 300, 2.25, 2.55)
    elif case.name == "scan-end":
        end = round(1.4 * SR)
        require("scan-end: audio becomes exactly silent after the bounded grain tail",
                all(channel[end:] and not any(channel[end:]) for channel in result["audio"]))
        position = struct.unpack_from(">I", result["state"], 16)[0]
        require("scan-end: scan saturates at the sample end", position == FRAMES * 256)
    elif case.name == "loop-wrap":
        tone(result, 300, 0.15, 0.40, channel=0)
        tone(result, 600, 0.60, 0.85, channel=0)
        tone(result, 300, 1.20, 1.45, channel=0)
        active = struct.unpack_from(">I", result["state"], 0)[0]
        require("loop-wrap: LOOP=ON wraps circularly back to the start without retriggering",
                active == 1)
    elif case.name == "loop-pipo":
        tone(result, 300, 0.15, 0.40, channel=0)
        tone(result, 600, 0.65, 0.90, channel=0)
        tone(result, 600, 1.05, 1.30, channel=0)
        tone(result, 300, 1.50, 1.74, channel=0)
        active = struct.unpack_from(">I", result["state"], 0)[0]
        scan_dir = struct.unpack_from(">I", result["state"], 55 * 4)[0]
        require("loop-pipo: LOOP=PIPO reflects smoothly at the end back toward the start",
                active == 1 and scan_dir == 1, f"active={active}, scan_dir={scan_dir}")
    elif case.name == "slice-window":
        tone(result, 300, 0.20, 0.85, channel=0)
        tone(result, 450, 0.20, 0.85, channel=1)
        tone(result, 600, 1.20, 1.85, channel=0)
        tone(result, 900, 1.20, 1.85, channel=1)
    elif case.name == "shimmer":
        metrics["pitch_hz"] = [tone(result, 600, channel=0),
                               tone(result, 900, channel=1)]
    elif case.name == "grain-reverse":
        metrics["pitch_hz"] = [tone(result, 300, channel=0),
                               tone(result, 450, channel=1)]
        scatter_flags = struct.unpack_from(">I", result["state"], 9 * 4)[0]
        require("grain-reverse: renderer latched REV flag",
                (scatter_flags & 0x100) != 0, f"scatter_flags={scatter_flags:#x}")
    elif case.name == "scan-reverse":
        tone(result, 600, 0.25, 0.55, channel=0)
        tone(result, 900, 0.25, 0.55, channel=1)
        tone(result, 300, 1.15, 1.45, channel=0)
        tone(result, 450, 1.15, 1.45, channel=1)
        scatter_flags = struct.unpack_from(">I", result["state"], 9 * 4)[0]
        require("scan-reverse: renderer latched SREV flag",
                (scatter_flags & 0x200) != 0, f"scatter_flags={scatter_flags:#x}")
    elif case.name == "stereo-spread":
        seg_l = result["audio"][0][SR // 4:SR // 2]
        seg_r = result["audio"][1][SR // 4:SR // 2]
        diff_sq = sum((a - b) ** 2 for a, b in zip(seg_l, seg_r))
        sig_sq = sum(a * a for a in seg_l)
        sig_r_sq = sum(b * b for b in seg_r)
        require("stereo-spread: SPRD=127 decorrelates MAIN L and MAIN R on a mono sample with balanced energy",
                diff_sq > 0.05 * sig_sq and 0.25 * sig_sq <= sig_r_sq <= 4.0 * sig_sq,
                f"lr_diff_ratio={diff_sq / max(sig_sq, 1):.4f}, r_l_energy={sig_r_sq / max(sig_sq, 1):.4f}")
        metrics["stereo_lr_diff_ratio"] = round(diff_sq / max(sig_sq, 1), 5)
    elif case.name == "machine-signed":
        metrics["pitch_hz"] = [tone(result, 330, channel=0),
                               tone(result, 495, channel=1)]
        active, slot = struct.unpack_from(">II", result["state"], 0)
        require("machine-signed: signed GR track plays non-GRAN FLEX sample",
                active == 1 and slot == 0, f"active={active}, slot={slot}")
    elif case.name in ("recorder-live", "recorder-follow"):
        metrics["pitch_hz"] = [tone(result, 750, 0.55, 0.95, channel=0),
                               tone(result, 1000, 0.55, 0.95, channel=1)]
        active, slot, rec_frames, _, scan_pos = struct.unpack_from(">5I", result["state"], 4 * STATE_SIZE)
        require(f"{case.name}: T5 granulates live R1 buffer (slot 128) across cores",
                active == 1 and slot == 128 and rec_frames >= 32000,
                f"active={active}, slot={slot}, sample_frames={rec_frames}, scan={scan_pos // 256}")
        if case.name == "recorder-follow":
            require("recorder-follow: SCAN=127 advances scan_position along the live R1 write head",
                    scan_pos // 256 >= 16000, f"scan_frame={scan_pos // 256}")
    elif case.name == "stop":
        # Item 3: MIDI Stop -> bounded grain tail -> track sleeps (active == 0, silence, lower ISR) ->
        # MIDI Start wakes track on Step 1 with clean 300/450 Hz output.
        sleep_start = STOP_FRAME * 16 + 8192 + 512
        sleep_end = (RESTART_FRAME - 32) * 16
        require("MIDI Stop: exact silence after the grain tail before restart",
                all(channel[sleep_start:sleep_end]
                    and not any(channel[sleep_start:sleep_end]) for channel in result["audio"]))
        sleep_active = struct.unpack(">I", (result["work"] / "sleep_active.bin").read_bytes())[0]
        wake_active = struct.unpack(">I", (result["work"] / "wake_active.bin").read_bytes())[0]
        end_active = struct.unpack_from(">I", result["state"], 0)[0]
        require("MIDI Stop: track sleeps (active == 0) after tail and wakes (active == 1) on new trig",
                sleep_active == 0 and wake_active == 1 and end_active == 0,
                f"sleep_active={sleep_active}, wake_active={wake_active}, second_sleep={end_active}")
        restart_sec = RESTART_FRAME * 16 / SR
        tone(result, 300, restart_sec + 0.12, restart_sec + 0.42, channel=0)
        tone(result, 450, restart_sec + 0.12, restart_sec + 0.42, channel=1)
        if result["profile"] is not None:
            rows = result["profile"]["rows"]
            play_isr = statistics.fmean(r["isr"] for r in rows[200:1200])
            idle_isr = statistics.fmean(r["isr"] for r in rows[2000:RESTART_FRAME - 100])
            require("MIDI Stop: sleeping track drops ColdFire frame ISR load",
                    idle_isr < play_isr - 3000,
                    f"playing={play_isr:.0f}, sleeping={idle_isr:.0f} insns/frame")
            metrics["playing_isr_insns"] = round(play_isr, 1)
            metrics["sleeping_isr_insns"] = round(idle_isr, 1)
    elif case.name == "locks":
        tone(result, 300, 0.15, 0.4)
        tone(result, 600, 0.65, 0.9)
        tone(result, 300, 1.15, 1.4)
    elif case.name == "sample-locks":
        # Item 1: ordinary (660/990) -> GRAN_A (300/450) -> ordinary (520/780) ->
        # GRAN_A (300/450) -> GRAN_B (400/600) -> unlocked base note (660/990) on one track.
        schedule = (
            ("unlocked base ordinary", 0.10, 0.40, 660.0, 990.0),
            ("ordinary -> GRAN A", 0.60, 0.90, 300.0, 450.0),
            ("GRAN A -> locked ordinary", 1.10, 1.40, 520.0, 780.0),
            ("ordinary -> GRAN A", 1.60, 1.90, 300.0, 450.0),
            ("GRAN A -> GRAN B", 2.10, 2.40, 400.0, 600.0),
            ("GRAN B -> unlocked base ordinary", 2.60, 2.90, 660.0, 990.0),
        )
        measured_steps = []
        for label, t0, t1, hz_l, hz_r in schedule:
            fl = tone(result, hz_l, t0, t1, channel=0)
            fr = tone(result, hz_r, t0, t1, channel=1)
            measured_steps.append({"step": label, "left_hz": round(fl, 3), "right_hz": round(fr, 3)})
        metrics["sample_lock_transitions"] = measured_steps
    elif case.name.endswith("-tail"):
        # Item 4: carrier finishes around frame 689 (11,025 samples); tail sounds in frames 705..775
        # (and would continue to ~frame 1,201), then invalidation fires at frame 800 and must
        # immediately silence the tail and never resume on FLEX return.
        pre_tail = [ch[705 * 16:775 * 16] for ch in result["audio"]]
        post_cut = [ch[(TAIL_SWITCH_FRAME + 64) * 16:] for ch in result["audio"]]
        require(f"{case.name}: grain tail is actively sounding before invalidation",
                all(max(map(abs, seg), default=0) > 2000 for seg in pre_tail))
        require(f"{case.name}: mid-tail invalidation silences output with no stale reads or resumed voice",
                all(seg and max(map(abs, seg)) == 0 for seg in post_cut),
                f"post-invalidation max={[max(map(abs, seg), default=0) for seg in post_cut]}")
        end_active = struct.unpack_from(">I", result["state"], 0)[0]
        require(f"{case.name}: granular state is cleared (active == 0)", end_active == 0)
        if case.name == "reload-tail":
            pool_frames = struct.unpack_from(">I", (result["work"] / "pool.bin").read_bytes(), 16)[0]
            require("reload-tail: project reload teardown unloaded pool slot 1 frames", pool_frames == 0)
        if case.name == "thru-tail":
            mid_active = struct.unpack(">I", (result["work"] / "mid_thru.bin").read_bytes())[0]
            require("thru-tail: active cleared immediately on FLEX -> THRU and stayed 0 on THRU -> FLEX",
                    mid_active == 0 and end_active == 0)
    elif case.name == "scenes":
        tone(result, 300, 0.15, 0.4)
        tone(result, 600, 1.05, 1.35)
    elif case.name == "lfo":
        address = re.escape(f"{prior['symbols']['gr_state'] + 13 * 4 + 4:#x}")
        values = [int(value, 16) for value in re.findall(
            rf"\[{address}\] <- (0x[0-9a-f]+)", result["log"])]
        require("LFO: published pitch changes the rates of newly spawned grains",
                len(set(values)) > 2 and all(32768 <= value <= 131072 for value in values),
                f"{len(set(values))} distinct Q16 rates")
        metrics["distinct_pitch_rates"] = len(set(values))
    if case.name == "density-one":
        # Further check #3: verify single-grain triangle fade-in/fade-out is preserved (not flat rectangular).
        seg = result["audio"][0][round(0.10 * SR):round(0.90 * SR)]
        win = 160  # ~3.6 ms RMS window across 3,136-sample (~71 ms) grains
        sq = [v * v for v in seg]
        prefix = [0]
        for s in sq:
            prefix.append(prefix[-1] + s)
        rms_env = [math.sqrt((prefix[i + win] - prefix[i]) / win)
                   for i in range(0, len(seg) - win, 32)]
        hi_env, lo_env = max(rms_env), min(rms_env)
        d1_max = max(abs(seg[i + 1] - seg[i]) for i in range(len(seg) - 1))
        sine_d1 = max(map(abs, seg)) * (2 * math.pi * 300.0 / SR)
        require("density-one: lone grain preserves smooth Hann fade-in and fade-out",
                hi_env > 1000 and lo_env < 0.12 * hi_env and d1_max < 2.5 * sine_d1,
                f"env_min/max={lo_env / hi_env:.4f}, max_step={d1_max / sine_d1:.2f}x sine")
        metrics["single_grain_env_min_ratio"] = round(lo_env / hi_env, 5)
    if case.name in ("size", "density", "density-one"):
        length, hop, density = struct.unpack_from(">III", result["state"], 24)
        expected_density = 1 + case.controls[4] * 4 // 128
        require(f"{case.name}: SIZE and DENS reach the real renderer",
                length == 64 * (case.controls[2] + 1)
                and density == expected_density and hop == length // expected_density,
                f"length={length}, density={density}, hop={hop}")
        active = sum(struct.unpack_from(">I", result["state"], 13 * 4 + g * GRAIN_SIZE + 16)[0] > 0
                     for g in range(4))
        require(f"{case.name}: real grains follow the requested overlap",
                active == 1 if density == 1 else 3 <= active <= 4,
                f"{active} live grains")
        metrics.update(grain_samples=length, hop_samples=hop, density=density,
                       live_grains=active)
    if case.name in ("one-dense", "two-dense", "three-dense", "four-dense"):
        # Further check #5: verify sustained 4-grain load never exhausted source mid-capture.
        for track, _ in case.tracks:
            off = track * STATE_SIZE
            active, _, sample_frames, _, scan_pos = struct.unpack_from(">5I", result["state"], off)
            live = sum(struct.unpack_from(">I", result["state"], off + 13 * 4 + g * GRAIN_SIZE + 16)[0] > 0
                       for g in range(4))
            require(f"{case.name}: T{track + 1} sustained dense cloud remained active through frame {case.frames}",
                    active == 1 and scan_pos < sample_frames * 256 and live >= 3,
                    f"scan={scan_pos // 256}/{sample_frames}, live_grains={live}")
        if case.name in ("one-dense", "two-dense") or (case.name == "three-dense" and result["profile"]):
            if case.name != "four-dense" and result["profile"]:
                require(f"{case.name}: sustained dense cloud stays within the 16-sample frame budget",
                        result["profile"]["late_frames"] == 0,
                        f"settled={result['profile']['isr_settled_mean_instructions']:.0f}, "
                        f"peak={result['profile']['isr_max_instructions']}, "
                        f"late={result['profile']['late_frames']}")
    if case.name == "tstr-norm":
        base_res = prior["tstr-off"]
        for track, _ in case.tracks:
            require(f"tstr-norm: T{track + 1} source audio is bit-identical to TSTR=OFF",
                    result["tracks"][track]["source"] == base_res["tracks"][track]["source"])
        if result["profile"] and base_res["profile"]:
            norm_isr = result["profile"]["isr_settled_mean_instructions"]
            off_isr = base_res["profile"]["isr_settled_mean_instructions"]
            delta = abs(norm_isr - off_isr)
            require("tstr-norm: neutralizing TSTR prevents unused stock timestretch CPU cost",
                    delta <= max(400.0, 0.03 * off_isr),
                    f"TSTR=NORM {norm_isr:.0f} vs TSTR=OFF {off_isr:.0f} insns/frame")
            metrics["tstr_isr_delta_instructions"] = round(norm_isr - off_isr, 1)
    reference_case = prior["references"].get(case.name)
    if reference_case is not None and case.name != "tstr-norm":
        left, reference = result["audio"][0], prior[reference_case]["audio"][0]
        difference = sum((a - b) ** 2 for a, b in zip(left[SR // 4:SR // 2],
                                                       reference[SR // 4:SR // 2]))
        require(f"{case.name}: MAIN changes relative to {reference_case}", difference > 0)
        metrics["audio_difference_squared"] = difference
    if case.effect_load:
        baseline = prior[reference_case]
        for track, _ in case.tracks:
            if case.name != "effects-stock" and not (case.name == "bus-sends" and prior.get("aux_frame")):
                require(f"{case.name}: T{track + 1} post-FX differs from {reference_case}",
                        result["tracks"][track]["chain"] != baseline["tracks"][track]["chain"])
            require(f"{case.name}: T{track + 1} source remains bit-identical",
                    result["tracks"][track]["source"] == baseline["tracks"][track]["source"])
        peeks = {(int(core), space, int(address, 16)):
                 [int(word, 16) for word in words.split()]
                 for core, space, address, words in re.findall(
                     r"core ([01]) ([XP]):0x([0-9a-f]+):([^\n]*)", result["log"])}
        published = {}
        for record in result["demand"]:
            published[record["key"]] = {}
            for core in (0, 1):
                entry = peeks.get((core, "X", 0x33DA3 + 8 * record["index"]), [])
                require(f"{record['key']}: core {core} has a checksum-published entry",
                        len(entry) == 8 and entry[0] == 0xB0A5ED and entry[7] > 0,
                        f"entry={entry}")
                home = next((home for home in record["homes"] if home["addr"] == entry[3]), None)
                if home is None:
                    raise RuntimeError(f"{record['key']}: unknown published home {entry[3]:#x}")
                words = home["words"]
                require(f"{record['key']}: core {core} binds the built init/proc/span",
                        entry[:5] == [0xB0A5ED, home["init"], home["proc"],
                                      home["addr"], home["addr"] + len(words)])
                code = peeks.get((core, "P", home["addr"]), [])
                end = max((index for index, word in enumerate(words) if word), default=-1) + 1
                require(f"{record['key']}: core {core} contains every built code word",
                        len(code) >= len(words) and code[:end] == words[:end])
                published[record["key"]][core] = {
                    "home": home["addr"], "received": entry[5],
                    "refused": entry[6], "published": entry[7]}
        if published:
            metrics["demand_publication"] = published
    return metrics


def generated_project(root: pathlib.Path) -> pathlib.Path:
    projects = [path.parent for path in root.glob("*/project.work")
                if (path.parent / "bank01.work").is_file()]
    # ot_fresh can retain the NOPROJ placeholder beside the project its panel script created.
    created = [path for path in projects if path.name != "NOPROJ"]
    candidates = created or projects
    if len(candidates) != 1:
        raise RuntimeError(f"expected one firmware-generated project, found {projects}")
    print(f"  [INFO] firmware-generated project: {candidates[0]}", flush=True)
    return candidates[0]


def make_stock_control(image: pathlib.Path, work: pathlib.Path) -> pathlib.Path:
    path = work / "stock-control.bin"
    if not path.is_file():
        stock = (ROOT / "out/raw/section_3_MAIN_OS.bin").read_bytes()
        control = bytearray(image.read_bytes())
        for address, size in ((0x400D6438, 4), (0x40031ECE, 6)):
            offset = address - BASE
            control[offset:offset + size] = stock[offset:offset + size]
        path.write_bytes(control)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "granular"))
    ap.add_argument("--image", type=pathlib.Path, default=ROOT / "out/mainos_bus.bin")
    ap.add_argument("--project", type=pathlib.Path, help="optional private template; default: firmware-generated")
    ap.add_argument("--case", action="append", choices=sorted(CASES))
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "out/granular/port-gate")
    args = ap.parse_args()
    args.image = args.image.resolve()
    args.out = args.out.resolve()
    if args.project is not None:
        args.project = args.project.resolve()
    selected = registry.remix(args.remix)
    if "GRANULAR" not in selected.modules:
        print(f"  [N/A] {args.remix} carries no GRANULAR")
        return 0
    if not EMU.is_file() or not args.image.is_file():
        raise RuntimeError("build the image and port: make bus REMIX=granular; make emu-cf")
    args.out.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(tempfile.mkdtemp(prefix="run-", dir=args.out))
    print(f"  [INFO] private GRANULAR port outputs: {work}", flush=True)
    image = work / "image.bin"
    shutil.copy2(args.image, image)
    text = subprocess.check_output(
        ["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    symbols = {fields[2]: int(fields[0], 16) for fields in
               (line.split() for line in text.splitlines()) if len(fields) == 3}
    flex_entry = struct.unpack_from(">I", image.read_bytes(), 0x400D6438 - BASE)[0]
    rt_bytes = (ROOT / "out/platform/runtime/runtime.bin").read_bytes()
    require("built image and symbol table reach the linked GRANULAR renderer",
            flex_entry == symbols["gr_render"]
            or (flex_entry in symbols.values()
                and b"\x4e\xf9" + symbols["gr_render"].to_bytes(4, "big") in rt_bytes))
    template = args.project
    if template is None:
        run([sys.executable, str(ROOT / "tools/hw/ot_fresh.py"), "--image", str(image),
             "--out", str(work / "fresh")], work / "fresh.log")
        template = generated_project(work / "fresh/image")
    if not (template / "project.work").is_file():
        raise RuntimeError(f"no firmware-generated project: {template}")
    upstream = subprocess.check_output(
        ["git", "merge-base", "HEAD", "origin/main"], cwd=ROOT, text=True).strip()
    report = {"remix": args.remix, "upstream_revision": upstream,
              "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
              "fixture": "firmware-generated" if args.project is None else "private template",
              "instrument": "ColdFire port; not hardware timing", "cases": {}}
    bus = "SEND" in selected.modules
    aux_frame = "AUX FRAME" in selected.modules
    references = comparisons(bus)
    prior = {"symbols": symbols, "references": references, "aux_frame": aux_frame}
    demand = []
    if selected.window_demand:
        path = ROOT / "out/dsp/demand_records.json"
        if not path.is_file():
            raise RuntimeError(f"missing built demand records: {path}")
        records = json.loads(path.read_text())
        demand = [dict(records[key], key=key, index=index)
                  for index, key in enumerate(selected.window_demand)]
    names = []

    def include(name: str) -> None:
        if name in names:
            return
        if name in references:
            include(references[name])
        names.append(name)

    requested = args.case or [name for name in CASES
                             if name != "four-dense"
                             and (name != "three-dense" or args.remix == "granular")
                             and (name != "bus-sends" or bus)
                             and (name != "effects-stock" or not bus)]
    if "bus-sends" in requested and not bus:
        raise RuntimeError(f"bus-sends requires a bus remix, not {args.remix}")
    if "effects-stock" in requested and bus:
        raise RuntimeError("a bus remix uses bus-sends, not effects-stock, as its FX1 comparison")
    for name in requested:
        include(name)
    for name in names:
        case = CASES[name]
        directory = work / name
        directory.mkdir()
        samples = build_case_samples(directory, case)
        project = directory / "project"
        prepare_project(template, project, case, samples)
        effect_layout(project, args.remix, case)
        card = directory / "card.img"
        command = [sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"),
                   str(project), "OCTABAM", "RIG", "--tree", str(directory / "tree"),
                   "--out", str(card)]
        for local_wav, card_rel in samples:
            command += ["--audio", f"{local_wav}:{card_rel}"]
        run(command, directory / "stage.log")
        result = measure(case, directory, image, symbols, card, demand, aux_frame=aux_frame)
        if name == "passthrough":
            path = make_stock_control(image, work)
            comparison = directory / "stock"
            comparison.mkdir()
            baseline = measure(case, comparison, path, symbols, card, demand, stock_control=True)
            require("ordinary stereo FLEX source and post-FX audio are bit-identical to stock",
                    result["tracks"] == baseline["tracks"])
            for channel, expected_hz in enumerate((660, 990)):
                tone(result, expected_hz, channel=channel)
                tone(baseline, expected_hz, channel=channel)
            report["stock_cpu_instructions_per_frame"] = baseline["cpu_per_frame"]
            report["passthrough_main_capture_identical"] = result["audio"] == baseline["audio"]
        elif name == "eight-stock-longpath":
            path = make_stock_control(image, work)
            comparison = directory / "stock"
            comparison.mkdir()
            baseline = measure(case, comparison, path, symbols, card, demand, stock_control=True)
            prof_g = result["profile"]
            prof_s = baseline["profile"]
            settled_delta = prof_g["isr_settled_mean_instructions"] - prof_s["isr_settled_mean_instructions"]
            step1_delta = prof_g["isr_step1_peak_instructions"] - prof_s["isr_step1_peak_instructions"]
            require("eight-stock-longpath: settled 8-track ordinary FLEX fast-path overhead <= 600 insns/frame",
                    settled_delta <= 600.0 and prof_g["late_frames"] == 0,
                    f"granular={prof_g['isr_settled_mean_instructions']:.0f} vs "
                    f"stock={prof_s['isr_settled_mean_instructions']:.0f} "
                    f"(delta {settled_delta:+.1f} insns/frame)")
            require("eight-stock-longpath: peak step-1 8-track START overhead stays bounded with 0 late frames",
                    step1_delta <= 9500 and prof_g["late_frames"] == 0,
                    f"granular={prof_g['isr_step1_peak_instructions']} vs "
                    f"stock={prof_s['isr_step1_peak_instructions']} "
                    f"(delta {step1_delta:+d} insns)")
            report["eight_stock_longpath_comparison"] = {
                "granular": {k: v for k, v in prof_g.items() if k != "rows"},
                "stock": {k: v for k, v in prof_s.items() if k != "rows"},
                "settled_isr_delta_instructions": round(settled_delta, 1),
                "step1_peak_isr_delta_instructions": step1_delta,
                "main_capture_identical": result["audio"] == baseline["audio"],
            }
        report["cases"][name] = validate(case, result, prior)
        prior[name] = result
        (work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"  [PASS] GRANULAR real-firmware gate: {len(report['cases'])} cases; {work}", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        print(f"  [FAIL] verify_granular_port: {error}", file=sys.stderr)
        raise SystemExit(1)
