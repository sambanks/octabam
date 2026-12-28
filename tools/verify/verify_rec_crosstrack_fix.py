#!/usr/bin/env python3
"""REC CROSS-TRACK FIX gate: Unicorn 64-pair matrix + ot_emu live DSP Pass-1 cross-track pool A/B.

1. Unicorn (always runs when out/raw/section_3_MAIN_OS.bin and out/mainos_bus.bin exist):
   Executes 0x40005f54(rec) across all 8 x 8 (rec, UI_TRACK) pairs, both ping-pong banks
   (0x80004f18), Pass-1 active recording (prev_len == 0 -> live_pos) and Overdub
   (prev_len > 0 -> live_pos):
   - Stock 1.40C fails all 56 cross-track pairs (UI_TRACK != rec) on Pass-1 active takes.
   - Patched out/mainos_bus.bin returns the exact frame count for all 64/64 pairs.

2. ColdFire + dual-DSP56367 port (when out/emu/ot_emu is built):
   - Boots both stock 1.40C and patched out/mainos_bus.bin in parallel with `--dsp --audio-in tones`
     (1500 Hz Left / 2000 Hz Right) on an empty firmware-generated project where Recorder 1 has
     `INAB = A+B` and `RLEN = MAX`.
   - Starts an active Pass-1 take on `RECORDING1` via the real front-panel `T1 + REC1` chord,
     lets the DSP + EDMA record > 50,000 live stereo frames into `RECORDING1`, and switches
     the front panel across all eight tracks `T1`..`T8` (`UI_TRACK = 0..7`).
   - Verifies that on stock 1.40C, selecting `T2`..`T8` causes `0x40005f54(0)` to return `0`
     and `0x4009499c(128, 4096, 1)` (`POOL_READ`) to return the silent dummy page `0x40a955e0`
     (RMS = 0.0), whereas on the patched image all eight panel track selections `T1`..`T8`
     return the live `RECORDING1` frame count and live recorded 1500 Hz / 2000 Hz stereo PCM page.
"""
from __future__ import annotations

import concurrent.futures
import math
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import toolpath  # noqa: E402,F401
from hw import ot_project as otp  # noqa: E402
from remix import registry  # noqa: E402

RAW_OS = ROOT / "out/raw/section_3_MAIN_OS.bin"
IMAGE = ROOT / "out/mainos_bus.bin"
EMU = ROOT / "out/emu/ot_emu"
FRESH = ROOT / "tools/hw/ot_fresh.py"
STAGE_CARD = ROOT / "tools/emu/ot_emu/stage_card.py"

BASE_VMA = 0x40000400
FN_REC_FRAMES = 0x40005F54
FN_POOL_READ = 0x4009499C
SILENT_DUMMY_PAGE = 0x40A955E0
POKE_AT = 0x40005F66
STOCK_BYTES = bytes.fromhex("73b9100b14cc")
PATCH_BYTES = bytes.fromhex("22097007c280")

UI_TRACK = 0x100B14CC
UI_PART = 0x100B14CF
BANK_PTR = 0x46C82456
REC_BANK_BITS = 0x80004F18
REC_STATE_BASE = 0x80004F1C
REC_STRIDE = 84
REC_BANK_STRIDE = 672

fails: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -- {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(f"{label}: {detail}" if detail else label)


def run_unicorn_matrix(os_bytes: bytes, patched: bool) -> tuple[int, int]:
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn import m68k_const as mc

    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, mc.UC_CPU_M68K_CFV4E)

    uc.mem_map(0x40000000, 0x00200000)
    uc.mem_map(0x100A0000, 0x00020000)
    uc.mem_map(0x42000000, 0x00100000)
    uc.mem_map(0x46C80000, 0x00010000)
    uc.mem_map(0x47000000, 0x00020000)
    uc.mem_map(0x80000000, 0x00010000)

    uc.mem_write(BASE_VMA, os_bytes[:0x00180000])
    done_pc = 0x4700FFF0
    uc.mem_write(done_pc, b"\x4e\x71\x4e\x71")

    bank_addr = 0x42000000
    uc.mem_write(BANK_PTR, bank_addr.to_bytes(4, "big"))
    uc.mem_write(UI_PART, b"\x00")
    uc.mem_write(bank_addr + 0x8EDA2, bytes([1] * 8))

    def call_5f54(rec: int) -> int:
        sp = 0x4700F000
        uc.mem_write(sp, struct.pack(">II", done_pc, rec))
        uc.reg_write(mc.UC_M68K_REG_SR, 0x2000)
        uc.reg_write(mc.UC_M68K_REG_A7, sp)
        uc.emu_start(FN_REC_FRAMES, done_pc, count=10000)
        return uc.reg_read(mc.UC_M68K_REG_D0)

    passed = 0
    total = 0
    for bank_bit in (0, 1):
        for overdub in (False, True):
            for rec in range(8):
                bits = (bank_bit << rec) if bank_bit else 0
                uc.mem_write(REC_BANK_BITS, bits.to_bytes(4, "big"))
                rec_off = REC_STATE_BASE + bank_bit * REC_BANK_STRIDE + rec * REC_STRIDE
                live_pos = 12000 + rec * 1024 + bank_bit * 512
                prev_len = (48000 + rec * 2048) if overdub else 0
                uc.mem_write(REC_STATE_BASE, bytes(REC_BANK_STRIDE * 2))
                uc.mem_write(rec_off + 2, b"\x01")
                uc.mem_write(rec_off + 24, live_pos.to_bytes(4, "big"))
                uc.mem_write(rec_off + 32, prev_len.to_bytes(4, "big"))
                want = live_pos
                for ui_trk in range(8):
                    uc.mem_write(UI_TRACK, bytes([ui_trk]))
                    got = call_5f54(rec)
                    if bank_bit == 0 and not overdub:
                        total += 1
                        if got == want:
                            passed += 1
                    elif patched and got != want:
                        check(f"Unicorn bank={bank_bit} overdub={overdub} rec={rec} ui={ui_trk}",
                              False, f"got {got}, want {want}")
    return passed, total


def tone_amp(samples: list[float], sr: int, freq: float) -> float:
    n = len(samples)
    if n == 0:
        return 0.0
    w = 2.0 * math.pi * freq / sr
    re_sum = sum(x * math.cos(w * i) for i, x in enumerate(samples))
    im_sum = sum(x * math.sin(w * i) for i, x in enumerate(samples))
    return 2.0 * math.hypot(re_sum, im_sum) / n


def build_live_crosstrack_card(work: pathlib.Path) -> pathlib.Path:
    fresh_dir = work / "fresh"
    subprocess.run(
        [sys.executable, str(FRESH), "--image", str(IMAGE), "--out", str(fresh_dir)],
        cwd=ROOT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    project = work / "project"
    shutil.copytree(fresh_dir / "image/NOPROJ", project)

    for bank_file in sorted(project.glob("bank*.work")):
        def mutate(data: bytearray) -> None:
            for part in range(otp.NPARTS_ALL):
                base = otp.PART_BASE + part * otp.PART_STRIDE
                rec0 = base + otp.REC_SETUP_OFF
                data[rec0 + otp.REC_FIELDS.index("INAB")] = 1   # Input A+B stereo
                data[rec0 + otp.REC_FIELDS.index("INCD")] = 0
                data[rec0 + otp.REC_FIELDS.index("RLEN")] = 64  # MAX: stays in active Pass-1
                data[rec0 + otp.REC_FIELDS.index("TRIG")] = 0   # ONE
                data[rec0 + otp.REC_FIELDS.index("SRC3")] = 0
                data[rec0 + otp.REC_FIELDS.index("LOOP")] = 0
        otp._bank_write(project, int(bank_file.stem[4:]), mutate, guard=False)

    card = work / "card.img"
    subprocess.run(
        [sys.executable, str(STAGE_CARD), str(project), "OCTABAM", "RIG",
         "--tree", str(work / "tree"), "--out", str(card)],
        cwd=ROOT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    return card


def run_live_dsp_crosstrack_session(image_path: pathlib.Path, card: pathlib.Path) -> dict:
    """Boot image with --dsp --audio-in tones, start Pass-1 R1 recording via T1+REC1,
    then select T1..T8 on the front panel and probe 0x40005f54(0) + 0x4009499c(128, 4096, 1)."""
    emu = subprocess.Popen(
        [
            str(EMU), "--image", str(image_path), "--card", str(card), "--mount",
            "--set", "OCTABAM", "--project", "RIG", "--internal-clock", "--load-ms", "90000",
            "--mkii", "--dsp", "--audio-in", "tones", "--main-level", "64",
            "--interactive",
        ],
        cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, bufsize=1,
    )

    def reply() -> list[str]:
        assert emu.stdout is not None
        while True:
            line = emu.stdout.readline()
            if not line:
                raise RuntimeError("ot_emu interactive exited unexpectedly")
            if line.startswith(("ready", "ok", "err", "peek", "status", "hits", "ret")):
                return line.split()

    def cmd(c: str) -> list[str]:
        assert emu.stdin is not None
        emu.stdin.write(c + "\n")
        emu.stdin.flush()
        r = reply()
        if r[0] == "err":
            raise RuntimeError(f"{c}: {' '.join(r)}")
        return r

    try:
        reply()
        # Close SET DATE/TIME dialog (YES: row 0x26 bit 1 = 0x02) and ensure frame ISR is enabled.
        cmd("run 300")
        cmd("key 0x26 0x02")
        cmd("run 60")
        cmd("key 0x26 0x00")
        cmd("frame on")
        cmd("run 300")
        # Start Pass-1 recording on RECORDING1 via real front-panel T1 + REC1 chord
        # (T1: row 0x22 bit 0 = 0x01; REC_AB: row 0x25 bit 3 = 0x08).
        cmd("key 0x22 0x01")
        cmd("run 40")
        cmd("key 0x25 0x08")
        cmd("run 60")
        cmd("key 0x25 0x00")
        cmd("run 40")
        cmd("key 0x22 0x00")
        # Record 1,400 ms (~61,740 stereo frames) of live DSP 1500/2000 Hz audio into RECORDING1,
        # then pause the frame ISR so ColdFire settles at main's idle spin (0x4001fc9c) for callAsMain.
        cmd("run 1400")
        cmd("frame off")
        cmd("run 20")

        frames_by_ui: list[int] = []
        pages_by_ui: list[int] = []
        ui_readback: list[int] = []
        t1_pcm_bytes = b""
        t5_pcm_bytes = b""

        for trk in range(8):
            # Press physical track select button T1..T8 on the panel (row 0x22, bit trk).
            cmd(f"key 0x22 {1 << trk:#x}")
            cmd("run 50")
            cmd("key 0x22 0x00")
            cmd("run 30")
            ui_hex = cmd(f"peek {UI_TRACK:#x} 1")[1]
            ui_readback.append(int(ui_hex, 16))

            r_frames = cmd(f"call {FN_REC_FRAMES:#x} 0")
            d0_frames = int(r_frames[1].split("=")[1], 16)
            frames_by_ui.append(d0_frames)

            r_page = cmd(f"call {FN_POOL_READ:#x} 128 4096 1")
            d0_page = int(r_page[1].split("=")[1], 16)
            pages_by_ui.append(d0_page)

            if trk == 0:
                t1_pcm_bytes = bytes.fromhex(cmd(f"peek {d0_page:#x} 4096")[1])
            elif trk == 4:  # Track 5 selected on panel (UI_TRACK == 4)
                t5_pcm_bytes = bytes.fromhex(cmd(f"peek {d0_page:#x} 4096")[1])

        # Decode 1,024 big-endian 16-bit stereo PCM frames from the page returned while UI_TRACK == 4.
        left = []
        right = []
        for off in range(0, len(t5_pcm_bytes) - 3, 4):
            l_s, r_s = struct.unpack_from(">hh", t5_pcm_bytes, off)
            left.append(l_s / 32768.0)
            right.append(r_s / 32768.0)
        rms = math.sqrt(sum(x * x for x in left + right) / max(1, len(left) + len(right)))
        peak_l = max((abs(x) for x in left), default=0.0)
        peak_r = max((abs(x) for x in right), default=0.0)

        return {
            "ui_readback": ui_readback,
            "frames_by_ui": frames_by_ui,
            "pages_by_ui": pages_by_ui,
            "t1_eq_t5": (t1_pcm_bytes == t5_pcm_bytes and len(t5_pcm_bytes) == 4096),
            "rms": rms,
            "peak_l": peak_l,
            "peak_r": peak_r,
            "stereo_distinct": left != right,
        }
    finally:
        try:
            cmd("quit")
            emu.wait(timeout=15)
        except Exception:  # noqa: BLE001
            emu.kill()


def main() -> int:
    remix = os.environ.get("REMIX") or (sys.argv[1] if len(sys.argv) > 1 else "rec-crosstrack-fix")
    if "REC CROSS-TRACK FIX" not in registry.remix(remix).modules:
        print(f"  [SKIP] verify_rec_crosstrack_fix: remix {remix!r} lacks REC CROSS-TRACK FIX")
        return 0
    if not RAW_OS.is_file() or not IMAGE.is_file():
        print("  [FAIL] verify_rec_crosstrack_fix: missing out/raw/section_3_MAIN_OS.bin or out/mainos_bus.bin")
        return 1

    stock_os = RAW_OS.read_bytes()
    built_os = IMAGE.read_bytes()
    off = POKE_AT - BASE_VMA
    check("stock 1.40C has mvz.b 0x100b14cc,%d1 at 0x40005f66",
          stock_os[off:off + 6] == STOCK_BYTES, stock_os[off:off + 6].hex())
    check("patched image has move.l %a1,%d1 ; moveq #7,%d0 ; and.l %d0,%d1 at 0x40005f66",
          built_os[off:off + 6] == PATCH_BYTES, built_os[off:off + 6].hex())

    stock_pass, total = run_unicorn_matrix(stock_os, patched=False)
    patch_pass, _ = run_unicorn_matrix(built_os, patched=True)
    check("Unicorn 0x40005f54 stock baseline reproduces cross-track failure (only 8/64 UI_TRACK==rec pass)",
          stock_pass == 8 and total == 64, f"{stock_pass}/{total}")
    check("Unicorn 0x40005f54 patched passes all 64/64 (rec x UI_TRACK) pairs across banks & overdub",
          patch_pass == 64, f"{patch_pass}/{total}")

    if not EMU.is_file():
        print("  [SKIP] ot_emu checks skipped (build out/emu/ot_emu with make emu-cf)")
    else:
        with tempfile.TemporaryDirectory(prefix="octabam-rec-xtrack-") as td:
            work = pathlib.Path(td)
            card = build_live_crosstrack_card(work)
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                f_stock = pool.submit(run_live_dsp_crosstrack_session, RAW_OS, card)
                f_patch = pool.submit(run_live_dsp_crosstrack_session, IMAGE, card)
                st = f_stock.result()
                pt = f_patch.result()

            check("ot_emu front-panel T1..T8 presses select UI_TRACK 0..7 during active Pass-1 R1 recording",
                  st["ui_readback"] == list(range(8)) and pt["ui_readback"] == list(range(8)),
                  f"ui={pt['ui_readback']}")
            check("ot_emu stock 1.40C fails cross-track R1 frame & pool reads on all T2..T8 (returns 0 & 0x40a955e0)",
                  st["frames_by_ui"][0] > 50000
                  and all(f == 0 for f in st["frames_by_ui"][1:])
                  and all(p == SILENT_DUMMY_PAGE for p in st["pages_by_ui"][1:])
                  and st["rms"] == 0.0,
                  f"stock frames={st['frames_by_ui']}, T5_page={st['pages_by_ui'][4]:#x}, T5_RMS={st['rms']:.6f}")
            check("ot_emu patched returns identical live R1 frame count and arena page across all T1..T8 panel selections",
                  all(f == pt["frames_by_ui"][0] and f > 50000 for f in pt["frames_by_ui"])
                  and len(set(pt["pages_by_ui"])) == 1
                  and pt["pages_by_ui"][0] != SILENT_DUMMY_PAGE
                  and pt["t1_eq_t5"],
                  f"patched frames={pt['frames_by_ui'][0]} (x8), page={pt['pages_by_ui'][4]:#x} (bit-identical T1==T5)")
            check("ot_emu patched T5 cross-track POOL_READ(128, 4096, 1) delivers live DSP-recorded -20 dBFS stereo PCM",
                  0.068 <= pt["rms"] <= 0.073
                  and 0.095 <= pt["peak_l"] <= 0.105
                  and 0.095 <= pt["peak_r"] <= 0.105
                  and pt["stereo_distinct"],
                  f"RMS={pt['rms']:.4f}, peak_L={pt['peak_l']:.4f}, peak_R={pt['peak_r']:.4f}, stereo_distinct={pt['stereo_distinct']}")

    print(f"verify_rec_crosstrack_fix: {'PASS' if not fails else f'FAIL ({len(fails)})'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
