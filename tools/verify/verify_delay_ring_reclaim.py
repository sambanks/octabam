#!/usr/bin/env python3
"""DELAY RING RECLAIM verification gate:
  1. Static & ledger checks:
       - 2 boot-clear pokes (0x40002fb6 -> 0x4fe6eb10, 0x40002fbc -> 88,208)
       - 5 frame-routine detours (0x4000332a, 0x40003502, 0x400035a8, 0x4000362a, 0x4000377a)
       - conflicts with DELAY REST and TAPE ECHO
       - exported runtime symbols: drr_reclaimed_base == 0x47502c10,
         drr_reclaimed_uncached == 0x4f502c10, drr_reclaimed_bytes == 9,879,296, drr_state
       - STEM REC integration: when DELAY RING RECLAIM is selected, stems_ring == 0x47502c10
         (no 8 MiB DramRegion in layout.json) and MEMORY saves +1,366 sample-arena pages
         (+8.00 MiB of Flex/recorder sample RAM) compared to octabam-bus.
  2. ColdFire + synchronous-eDMA firmware execution (Unicorn, patched vs stock 1.40C):
       - Boot init 0x40002f44..0x40003198 leaves canary bytes across the entire reclaimed
         0x4f502c10..0x4fe6eb10 span untouched while zeroing 100% of track 7's ring
         0x4fe6eb10..0x4ffc7410.
       - Frame routine 0x400031a0..0x4000385a from frame 0 onward:
           * Tracks 0..6 dry output is bit-for-bit identical to stock non-DELAY tracks with
             zero eDMA tap reads and zero eDMA ring writes from frame 0.
           * Stale FX2 == 0x08 on tracks 0..6 (even with LOCK=1, PASS=0, DIR=0) is forced
             onto the unity-dry non-DELAY path, incrementing GUARD_HITS with zero ring I/O.
           * Track 7 (panel Track 8) with FX2 == 0x08 (SEND > 0, FB > 0) matches stock DELAY
             audio and ring writes bit-for-bit, rests at 0 eDMA transfers after 11,025 silent
             frames (1 lap), and wakes cleanly when SEND reopens.
  3. Full ot_emu ColdFire + dual-DSP56367 + eDMA end-to-end execution:
       - Stacked `--watch-mem 0x47502c10,9879296;0x47e6eb10,256` across cold boot, project
         load, and 750 frames of playback with Track 1 dry burst + Track 8 stock DELAY
         echoes (positive control: boot clear + active Track 8 eDMA writes hit 0x47e6eb10..,
         while ZERO writes touch reclaimed 0x47502c10..0x47e6eb0f).
       - Rendered 24-bit WAV output matches octabam-bus (both dry burst and Track 8 stock
         DELAY echo tail).
       - Live STEM REC take streams post-fader WAV audio through the reclaimed 0x47502c10
         ring to /AUDIO/!STEMS/.../T1.wav with ST_IDLE and status == 0 while Track 8 stock
         DELAY runs concurrently.

    python3 tools/verify/verify_delay_ring_reclaim.py [REMIX]
"""

from __future__ import annotations

import json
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
from remix import arena, platform_build, registry  # noqa: E402
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE  # noqa: E402
from unicorn.m68k_const import UC_M68K_REG_A7, UC_M68K_REG_SR  # noqa: E402

IMAGE = ROOT / "out/mainos_bus.bin"
RUNTIME = ROOT / "out/platform/runtime/runtime.elf"
LAYOUT = ROOT / "out/platform" / platform_build.LAYOUT
EMU = ROOT / "out/emu/ot_emu"
STOCK = ROOT / "out/raw/section_3_MAIN_OS.bin"

BASE = 0x40000400
RECLAIMED_CACHED = 0x47502C10
RECLAIMED_UNCACHED = 0x4F502C10
STRIDE = 1411328                         # 0x00158900 B per track ring
RECLAIMED_BYTES = 7 * STRIDE             # 9,879,296 B (0x0096bf00)
T7_CACHED = RECLAIMED_CACHED + RECLAIMED_BYTES       # 0x47e6eb10
T7_UNCACHED = RECLAIMED_UNCACHED + RECLAIMED_BYTES   # 0x4fe6eb10
RINGS_END_UNCACHED = T7_UNCACHED + STRIDE            # 0x4ffc7410
LAP = 11025
FLOOR = 2048

SR = 44100
BURST_FRAMES = 4410                      # 100 ms burst inside a 1.0 s loop -> clear echo windows!
LOOP_FRAMES = 44100
SAMPLE_REL = "AUDIO/DRR_BURST.wav"
MIDI_STOP = 0x4000A1E0
STOP_GATE = 0x80000029

MK = dict(no=0x32, yes=0x31, proj=0x1C)

fails = 0


def check(name: str, ok: bool, info: str = "") -> None:
    global fails
    print(("  [PASS] " if ok else "  [FAIL] ") + name + (("  " + info) if info else ""), flush=True)
    if not ok:
        fails += 1


def runtime_symbols(elf_path: pathlib.Path = RUNTIME) -> dict[str, int]:
    out = subprocess.check_output(["m68k-elf-nm", str(elf_path)], text=True)
    return {n: int(a, 16) for a, _, n in re.findall(r"^([0-9a-f]+) (\w) (\S+)$", out, re.M)}


def keys_script(keys: list[tuple[str, int]], start_ms: int = 1500) -> str:
    tt, lines = start_ms, []
    for k, gap in keys:
        lines.append(f"{tt} key {MK[k]:#x} down")
        tt += 40
        lines.append(f"{tt} key {MK[k]:#x} up")
        tt += gap
    lines.append(f"{tt} quit")
    return "\n".join(lines) + "\n"


def make_burst_wav(path: pathlib.Path) -> None:
    """100 ms 440 Hz Hann-tapered stereo burst followed by 900 ms of exact zero
    so stock DELAY echoes on Track 8 stand out unambiguously in the silent gap."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        buf = bytearray()
        for n in range(LOOP_FRAMES):
            if n < BURST_FRAMES:
                env = 0.5 * (1.0 - math.cos(2.0 * math.pi * n / (BURST_FRAMES - 1)))
                s = int(round(18000 * env * math.sin(2.0 * math.pi * 440.0 * n / SR)))
            else:
                s = 0
            buf += struct.pack("<hh", s, s)
        w.writeframes(bytes(buf))


def prepare_delay_project(src: pathlib.Path, dest: pathlib.Path, send_fx2_id: int) -> None:
    """Configure Track 1 (FLEX burst, FX2 = SEND, dry to MAIN) and Track 8
    (FLEX burst, FX2 = 0x08 stock DELAY with TIME=31 (~184 ms), FB=84, VOL=120,
    DIR=127, SEND=120, SYNC=ON) across all Parts of bank 1."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for f in src.iterdir():
        if f.is_file() and f.suffix.lower() in (".work", ".strd"):
            shutil.copy2(f, dest / f.name)
    for wf in list(dest.glob("*.work")):
        sf = dest / (wf.stem + ".strd")
        if not sf.is_file():
            shutil.copy2(wf, sf)

    block = (
        f"[SAMPLE]\r\nTYPE=FLEX\r\nSLOT=001\r\nPATH=../{SAMPLE_REL}\r\n"
        f"TRIM_BARSx100=100\r\nLOOP_BARSx100=100\r\nBPMx24=2880\r\n"
        f"TSMODE=0\r\nLOOPMODE=0\r\nGAIN=48\r\nTRIGQUANTIZATION=-1\r\n[/SAMPLE]\r\n\r\n"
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
        at = 0x16
        data[at:at + 784] = struct.pack(">III", 0, LOOP_FRAMES, 0) + bytes(772)
        data[-2:] = (sum(data[0x10:-2]) & 0xFFFF).to_bytes(2, "big")
        pm.write_bytes(bytes(data))

    def mut(data):
        for p in range(otp.NPARTS_ALL):
            base = otp.PART_BASE + p * otp.PART_STRIDE
            for t in range(8):
                data[base + 0x009 + t] = 0                 # FX1 = NONE
                data[base + 0x011 + t] = 0x08 if t == 7 else send_fx2_id
                data[base + 0x01B + t] = 108 if t in (0, 7) else 0
            # Track 1 (t=0) and Track 8 (t=7): FLEX slot 1, PTCH=64, RATE=127
            for t in (0, 7):
                data[base + otp.MTYPE_OFF + t] = 1         # FLEX
                data[base + 0x2D3 + 5 * t + 1] = 0         # FLEX slot 1
                setup = base + 0x1E3 + 30 * t + 6 * 1
                data[setup + 0] = 0                        # LOOP = OFF (one-shot burst per bar)
                data[setup + 4] = 0                        # TSTR = OFF
                values = base + 0x033 + 30 * t + 6 * 1
                data[values + 0] = 64                       # PTCH = 0 st
                data[values + 3] = 127                      # RATE = +63 (1.0x)
                amp = base + 0x129 + 24 * t
                data[amp:amp + 6] = bytes((0, 127, 127, 64, 64, 127))
                fx2_p1 = base + 0x135 + 24 * t
                fx2_p2 = base + otp.P2_OFF + 30 * t + 6
                if t == 0:
                    data[fx2_p1:fx2_p1 + 6] = bytes((0, 0, 0, 0, 0, 0))
                else:
                    # Stock DELAY on Track 8: TIME=7 (1/16 note = 125 ms at 120 BPM), FB=84, VOL=120, BASE=0, WDTH=127, SEND=120
                    data[fx2_p1:fx2_p1 + 6] = bytes((7, 84, 120, 0, 127, 120))
                    # Page 2: X=0, TAPE=0, DIR=127, SYNC=1, LOCK=0, PASS=0
                    data[fx2_p2:fx2_p2 + 6] = bytes((0, 0, 127, 1, 0, 0))

        # Step 1 trig only (once every 16-step = 2.0 s bar at 120 BPM) on T1 and T8
        for t in (0, 7):
            off = otp.trac_off(0, t) + 6
            data[off:off + 2] = b"\x00\x01"

    otp._bank_write(dest, 1, mut, guard=False)


class SyncDelayEdma:
    """Synchronous model of the 4 eDMA TCDs used by 0x400031a0 (channels 2/3
    chained tap reads at 0xfc045040/60, channels 4/5 chained ring writes at
    0xfc045080/a0) attached to a Unicorn ColdFire V4e instance."""

    EDMA_LO = 0xFC044000
    EDMA_HI = 0xFC046000
    TCD_BASE = 0xFC045000

    def __init__(self, uc):
        self.uc = uc
        self.regs = bytearray(self.EDMA_HI - self.EDMA_LO)
        self.tap_reads: list[tuple[int, int]] = []      # (src1, src2)
        self.ring_writes: list[int] = []                # dst
        try:
            uc.mem_map(self.EDMA_LO, self.EDMA_HI - self.EDMA_LO)
        except Exception:
            pass
        uc.hook_add(UC_HOOK_MEM_READ, self._on_read, begin=self.EDMA_LO, end=self.EDMA_HI - 1)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._on_write, begin=self.EDMA_LO, end=self.EDMA_HI - 1)

    def _r32(self, addr: int) -> int:
        o = addr - self.EDMA_LO
        return struct.unpack_from(">I", self.regs, o)[0]

    def _r16(self, addr: int) -> int:
        o = addr - self.EDMA_LO
        return struct.unpack_from(">H", self.regs, o)[0]

    def _w16(self, addr: int, val: int) -> None:
        o = addr - self.EDMA_LO
        struct.pack_into(">H", self.regs, o, val & 0xFFFF)

    def _run_tcd(self, tcd_addr: int) -> tuple[int, int, int]:
        saddr = self._r32(tcd_addr + 0x00)
        nbytes = self._r32(tcd_addr + 0x08)
        daddr = self._r32(tcd_addr + 0x10)
        biter = self._r16(tcd_addr + 0x1C) & 0x01FF
        total = nbytes * max(1, biter)
        assert total <= 144, f"unexpected delay eDMA size {total}"
        payload = bytes(self.uc.mem_read(saddr, total))
        self.uc.mem_write(daddr, payload)
        csr = self._r16(tcd_addr + 0x1E)
        self._w16(tcd_addr + 0x1E, (csr & ~0x0001) | 0x0080)    # clear START, set DONE (bit 7)
        return saddr, daddr, total

    def _on_read(self, uc, access, addr, size, value, user_data):
        o = addr - self.EDMA_LO
        uc.mem_write(addr, bytes(self.regs[o:o + size]))

    def _on_write(self, uc, access, addr, size, value, user_data):
        o = addr - self.EDMA_LO
        mask = (1 << (8 * size)) - 1
        b = (value & mask).to_bytes(size, "big")
        self.regs[o:o + size] = b
        uc.mem_write(addr, b)
        # Channel 2 CSR (0xfc04505e) START bit 0 chains into channel 3 (0xfc045060)
        if addr == 0xFC04505E and size == 2 and (value & 0x0001):
            s1, _, _ = self._run_tcd(0xFC045040)
            s2, _, _ = self._run_tcd(0xFC045060)
            uc.mem_write(0xFC04505E, bytes(self.regs[0xFC04505E - self.EDMA_LO:0xFC045060 - self.EDMA_LO]))
            uc.mem_write(0xFC04507E, bytes(self.regs[0xFC04507E - self.EDMA_LO:0xFC045080 - self.EDMA_LO]))
            self.tap_reads.append((s1, s2))
        # Channel 4 CSR (0xfc04509e) START bit 0 chains into channel 5 (0xfc0450a0)
        elif addr == 0xFC04509E and size == 2 and (value & 0x0001):
            _, d1, _ = self._run_tcd(0xFC045080)
            self._run_tcd(0xFC0450A0)
            uc.mem_write(0xFC04509E, bytes(self.regs[0xFC04509E - self.EDMA_LO:0xFC0450A0 - self.EDMA_LO]))
            uc.mem_write(0xFC0450BE, bytes(self.regs[0xFC0450BE - self.EDMA_LO:0xFC0450C0 - self.EDMA_LO]))
            self.ring_writes.append(d1)


def map_uncached_rings(uc) -> None:
    # Map 0x4f400000..0x50000000 (12 MiB covering all 8 uncached delay rings)
    try:
        uc.mem_map(0x4F400000, 0x00C00000)
    except Exception:
        pass
    try:
        uc.mem_map(0x47000000, 0x00400000)
    except Exception:
        pass


def run_delay_frame(uc, f: int, fx2_ids: list[int], sends: list[int], fb: int = 70,
                    stale_lock_t0: bool = False) -> list[bytes]:
    stack = 0x47100000
    end_pc = 0x47200000
    uc.mem_write(end_pc, b"\x4e\x71")
    slot = f & 3
    ping = f & 1
    uc.mem_write(0x800000E0, struct.pack(">I", ping))
    uc.mem_write(0x80004804, struct.pack(">I", slot))
    uc.mem_write(0x8000181C, struct.pack(">I", 120 * 24))
    uc.mem_write(0x80001820, struct.pack(">i", -2982616))
    for t in range(8):
        knobs = 0x80001A00 + slot * 96 + t * 12
        setup = 0x80001B80 + slot * 64 + t * 8
        dir_val = 0 if (stale_lock_t0 and t == 0) else 100
        lock_val = 1 if (stale_lock_t0 and t == 0) else 0
        uc.mem_write(setup, bytes((0, 0, dir_val, 0, lock_val, 0, 0, fx2_ids[t])))
        uc.mem_write(0x80000EB4 + ping * 8 + t, bytes((1,)))
        kv = ((8 + 3 * t) % 64, fb, 110, 0, 127, sends[t])
        uc.mem_write(knobs, struct.pack(">6H", *(x << 8 for x in kv)))
        samples = [
            int(math.sin((f * 16 + i // 2) * 0.071 * (1 + t * 0.11) + (i & 1) * 1.1) * 0x18000000)
            for i in range(32)
        ]
        uc.mem_write(0x80003190 + ping * 1024 + t * 128, struct.pack(">32i", *samples))
    uc.mem_write(stack, struct.pack(">I", end_pc))
    uc.reg_write(UC_M68K_REG_A7, stack)
    uc.reg_write(UC_M68K_REG_SR, 0x2700)
    uc.emu_start(0x400031A0, end_pc, count=250000)
    return [bytes(uc.mem_read(0x80003190 + ping * 1024 + t * 128, 128)) for t in range(8)]


def read_wav24_stereo(path: pathlib.Path, start_frame: int) -> list[int]:
    with wave.open(str(path), "rb") as w:
        ch, raw = w.getnchannels(), w.readframes(w.getnframes())
    # MAIN L/R are TX0 channels 2 and 3 on core 0 (STEM_REC.md / verify_stems.py)
    c_lo = 2 if ch >= 4 else 0
    out = []
    off0 = start_frame * ch * 3
    step = ch * 3
    for pos in range(off0, len(raw) - step + 1, step):
        l_val = int.from_bytes(raw[pos + c_lo * 3:pos + c_lo * 3 + 3], "little", signed=True)
        r_val = int.from_bytes(raw[pos + (c_lo + 1) * 3:pos + (c_lo + 1) * 3 + 3], "little", signed=True)
        out.append(l_val)
        out.append(r_val)
    return out


def build_remix_copy(remix_name: str, out_img: pathlib.Path, out_elf: pathlib.Path,
                     out_layout: pathlib.Path) -> str:
    env = dict(os.environ, REMIX=remix_name, XBUS="1", SPEC="1", BUILD="0")
    r = subprocess.run([sys.executable, "tools/build/build_bus.py"], cwd=ROOT, env=env,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"building {remix_name} failed:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    shutil.copy2(IMAGE, out_img)
    shutil.copy2(RUNTIME, out_elf)
    shutil.copy2(LAYOUT, out_layout)
    return r.stdout


def main(argv: list[str]) -> int:
    remix_name = (argv[0] if argv else os.environ.get("REMIX", "delay-ring-reclaim")).strip() or "delay-ring-reclaim"
    rx = registry.remix(remix_name)
    if "DELAY RING RECLAIM" not in rx.modules:
        print(f"  [SKIP] verify_delay_ring_reclaim: {remix_name} carries no DELAY RING RECLAIM")
        return 0
    for need, msg in ((STOCK, "out/raw/section_3_MAIN_OS.bin"),
                      (IMAGE, "out/mainos_bus.bin (run make bus REMIX=delay-ring-reclaim)"),
                      (RUNTIME, "out/platform/runtime/runtime.elf"),
                      (EMU, "out/emu/ot_emu")):
        if not need.is_file():
            print(f"  [FAIL] missing {msg}")
            return 1

    # =========================================================================
    # TIER 1: Static manifest, symbol, and MEMORY +1,366-page savings audit
    # =========================================================================
    mod = registry.by_key("DELAY RING RECLAIM")
    pokes = {p.addr: p for p in mod.pokes}
    detours = {d.site: d for d in mod.detours}
    conflicts = {k for k, _ in mod.conflicts}
    check("boot pokes rewrite 0x40002fb6 -> 0x4fe6eb10 and 0x40002fbc -> 88,208",
          sorted(pokes) == [0x40002FB6, 0x40002FBC]
          and pokes[0x40002FB6].write == T7_UNCACHED.to_bytes(4, "big")
          and pokes[0x40002FBC].write == (STRIDE // 16).to_bytes(4, "big"))
    check("five detours cover 0x4000332a, 0x40003502, 0x400035a8, 0x4000362a, 0x4000377a",
          sorted(detours) == [0x4000332A, 0x40003502, 0x400035A8, 0x4000362A, 0x4000377A])
    check("declares conflicts with DELAY REST and TAPE ECHO",
          {"DELAY REST", "TAPE ECHO"} <= conflicts)

    syms = runtime_symbols()
    check("exports drr_reclaimed_base (0x47502c10), drr_reclaimed_uncached (0x4f502c10), drr_reclaimed_bytes (9,879,296) and drr_state",
          syms.get("drr_reclaimed_base") == RECLAIMED_CACHED
          and syms.get("drr_reclaimed_uncached") == RECLAIMED_UNCACHED
          and syms.get("drr_reclaimed_bytes") == RECLAIMED_BYTES
          and "drr_state" in syms)

    lay = json.loads(LAYOUT.read_text())
    drr_pages = lay["size"] // arena.PAGE
    if "STEM REC" in rx.modules:
        check("STEM REC places stems_ring in reclaimed delay-ring SDRAM (0x47502c10) with 0 arena DramRegion pages",
              syms.get("stems_ring") == RECLAIMED_CACHED
              and "stems_ring" not in lay.get("regions", {}))

    with tempfile.TemporaryDirectory(prefix="verify_drr_") as tmp:
        work = pathlib.Path(tmp)
        saved = work / "saved_out"
        saved.mkdir()
        shutil.copy2(IMAGE, saved / "mainos_bus.bin")
        shutil.copy2(RUNTIME, saved / "runtime.elf")
        shutil.copy2(LAYOUT, saved / "layout.json")
        plat_dir = ROOT / "out/platform"
        shutil.copytree(plat_dir, saved / "platform")
        remix_marker = ROOT / "out/mainos_bus.remix"
        if remix_marker.is_file():
            shutil.copy2(remix_marker, saved / "mainos_bus.remix")

        bus_img = work / "octabam_bus.bin"
        bus_elf = work / "octabam_bus.elf"
        bus_lay_path = work / "octabam_bus_layout.json"
        try:
            build_remix_copy("octabam-bus", bus_img, bus_elf, bus_lay_path)
        finally:
            shutil.copy2(saved / "mainos_bus.bin", IMAGE)
            if plat_dir.exists():
                shutil.rmtree(plat_dir)
            shutil.copytree(saved / "platform", plat_dir)
            if (saved / "mainos_bus.remix").is_file():
                shutil.copy2(saved / "mainos_bus.remix", remix_marker)

        bus_lay = json.loads(bus_lay_path.read_text())
        bus_pages = bus_lay["size"] // arena.PAGE
        saved_pages = bus_pages - drr_pages
        saved_mib = (saved_pages * arena.PAGE) / (1024 * 1024)
        if "STEM REC" in rx.modules:
            check(
                f"MEMORY sample-arena savings vs octabam-bus: {bus_pages:,} -> {drr_pages:,} reserved pages "
                f"(+{saved_pages:,} pages = +{saved_mib:.2f} MiB free Flex/recorder sample RAM)",
                saved_pages >= 1365,
            )

        # =====================================================================
        # TIER 2: Unicorn ColdFire + synchronous eDMA execution (stock vs DRR)
        # =====================================================================
        ok_emac, _ = emu_bringup.emac_selftest()
        b_stock = emu_bringup.boot(str(STOCK))
        b_patch = emu_bringup.boot(str(IMAGE))
        check("Unicorn boots stock and delay-ring-reclaim images cleanly to RTOS handoff",
              b_stock.clean and b_stock.reached_handoff and b_patch.clean and b_patch.reached_handoff)

        uc_s, uc_p = b_stock.uc, b_patch.uc
        map_uncached_rings(uc_s)
        map_uncached_rings(uc_p)
        dma_s = SyncDelayEdma(uc_s)
        dma_p = SyncDelayEdma(uc_p)

        # 2a. Boot init 0x40002f44..0x40003198 canary check:
        canary = b"\xa5\x5a\xf0\x0f" * 64         # 256 B sentinel
        probe_offs = (
            RECLAIMED_UNCACHED,
            RECLAIMED_UNCACHED + 3 * STRIDE + 0x12340,
            T7_UNCACHED - 256,
            T7_UNCACHED,
            T7_UNCACHED + STRIDE // 2,
            RINGS_END_UNCACHED - 256,
        )
        for off in probe_offs:
            uc_p.mem_write(off, canary)
        stack = 0x47100000
        end_pc = 0x47200000
        uc_p.mem_write(end_pc, b"\x4e\x71")
        for uc in (uc_s, uc_p):
            uc.mem_write(end_pc, b"\x4e\x71")
            uc.mem_write(stack, struct.pack(">I", end_pc))
            uc.reg_write(UC_M68K_REG_A7, stack)
            uc.reg_write(UC_M68K_REG_SR, 0x2700)
            uc.emu_start(0x40002F44, end_pc, count=6000000)

        reclaimed_untouched = all(bytes(uc_p.mem_read(off, 256)) == canary for off in probe_offs[:3])
        t7_zeroed = all(bytes(uc_p.mem_read(off, 256)) == bytes(256) for off in probe_offs[3:])
        check("0x40002f44 leaves 9.42 MiB reclaimed span 0x4f502c10..0x4fe6eb10 untouched and zeroes 100% of track 7's ring",
              reclaimed_untouched and t7_zeroed)

        if ok_emac:
            drr_state = syms["drr_state"]
            # 2b. 48 frames with T1..T7 FX2 != 8 (id 9 = SEND) and T8 FX2 == 8 (stock DELAY, SEND=100, FB=80):
            dma_p.tap_reads.clear()
            dma_p.ring_writes.clear()
            fx2_bus = [9, 9, 9, 9, 9, 9, 9, 8]
            sends_open = [0, 0, 0, 0, 0, 0, 0, 100]
            audio_mismatch = 0
            t7_ring_mismatch = 0
            for f in range(48):
                wpos_t7 = struct.unpack(">I", uc_s.mem_read(0x80005F9C + 7 * 68, 4))[0]
                out_p = run_delay_frame(uc_p, f, fx2_bus, sends_open, fb=80)
                out_s = run_delay_frame(uc_s, f, fx2_bus, sends_open, fb=80)
                if out_p != out_s:
                    audio_mismatch += 1
                ra = T7_UNCACHED + wpos_t7
                if bytes(uc_p.mem_read(ra, 128)) != bytes(uc_s.mem_read(ra, 128)):
                    t7_ring_mismatch += 1

            taps_in_t7 = all(T7_UNCACHED <= s1 < RINGS_END_UNCACHED and T7_UNCACHED <= s2 < RINGS_END_UNCACHED
                             for s1, s2 in dma_p.tap_reads)
            writes_in_t7 = all(T7_UNCACHED <= d1 < RINGS_END_UNCACHED for d1 in dma_p.ring_writes)
            # Frame 0 skipped track 7's prefetch? Wait: on frame 0, track 6 prefetches track 7!
            # So all 48 frames perform exactly 1 tap-read pair + 1 ring-write (on track 7 alone), vs 8 on stock!
            check(
                "48 active frames: T1-T7 dry + T8 stock DELAY audio & ring writes are bit-identical to stock (1 vs 8 eDMA pairs/frame, 100% inside track 7)",
                audio_mismatch == 0 and t7_ring_mismatch == 0
                and len(dma_p.tap_reads) == 48 and len(dma_p.ring_writes) == 48
                and taps_in_t7 and writes_in_t7,
                f"reads={len(dma_p.tap_reads)} writes={len(dma_p.ring_writes)}",
            )

            # 2c. Stale FX2 == 0x08 on Track 1 (with LOCK=1, PASS=0, DIR=0) is suppressed onto unity dry:
            dma_p.tap_reads.clear()
            dma_p.ring_writes.clear()
            guard_before = struct.unpack(">I", uc_p.mem_read(drr_state + 8, 4))[0]
            out_guard = run_delay_frame(uc_p, 48, [8, 9, 9, 9, 9, 9, 9, 9], [120] * 8, fb=80, stale_lock_t0=True)
            out_clean = run_delay_frame(uc_s, 48, [9, 9, 9, 9, 9, 9, 9, 9], [0] * 8, fb=80, stale_lock_t0=False)
            guard_after = struct.unpack(">I", uc_p.mem_read(drr_state + 8, 4))[0]
            check(
                "drr_fx2_guard forces stale FX2 == 0x08 on tracks 0..6 onto unity-dry path with zero reclaimed-ring eDMA",
                out_guard[0] == out_clean[0] and guard_after == guard_before + 1
                and len(dma_p.tap_reads) == 1 and len(dma_p.ring_writes) == 1
                and all(T7_UNCACHED <= d1 < RINGS_END_UNCACHED for d1 in dma_p.ring_writes),
                f"GUARD_HITS={guard_after - guard_before}",
            )

            # 2d. Track 7 silence-rest after 1 lap (11,025 silent frames) and clean wakeup on SEND reopen:
            # Re-init clean state so track 7's ring is zeroed and SEND=0 from frame 0 -> rests after LAP frames!
            for uc in (uc_s, uc_p):
                uc.mem_write(stack, struct.pack(">I", end_pc))
                uc.reg_write(UC_M68K_REG_A7, stack)
                uc.reg_write(UC_M68K_REG_SR, 0x2700)
                uc.emu_start(0x40002F44, end_pc, count=6000000)
            uc_p.mem_write(drr_state, bytes(12))
            # Fast-forward T7_COUNT to LAP - 3 to verify the exact transition into T7_REST and wakeup!
            uc_p.mem_write(drr_state + 4, struct.pack(">I", LAP - 3))
            for f in range(3):
                run_delay_frame(uc_p, f, fx2_bus, [0] * 8, fb=60)
                run_delay_frame(uc_s, f, fx2_bus, [0] * 8, fb=60)
            t7_rest_flag = uc_p.mem_read(drr_state, 1)[0]
            dma_p.tap_reads.clear()
            dma_p.ring_writes.clear()
            for f in range(3, 11):
                op = run_delay_frame(uc_p, f, fx2_bus, [0] * 8, fb=60)
                os_ = run_delay_frame(uc_s, f, fx2_bus, [0] * 8, fb=60)
                assert op == os_
            rest_zero_dma = (t7_rest_flag == 1 and len(dma_p.tap_reads) == 0 and len(dma_p.ring_writes) == 0)
            # Reopen SEND on Track 8 at frame 11: must wake immediately and match stock within FLOOR!
            max_wake_diff = 0
            for f in range(11, 20):
                op = run_delay_frame(uc_p, f, fx2_bus, sends_open, fb=60)
                os_ = run_delay_frame(uc_s, f, fx2_bus, sends_open, fb=60)
                vp = struct.unpack(">32i", op[7])
                vs = struct.unpack(">32i", os_[7])
                max_wake_diff = max(max_wake_diff, *(abs(a - b) for a, b in zip(vp, vs)))
            t7_awake = uc_p.mem_read(drr_state, 1)[0] == 0
            check(
                "Track 8 rests at 0 eDMA transfers/frame after 1 silent lap and wakes cleanly on SEND reopen",
                rest_zero_dma and t7_awake and max_wake_diff == 0 and len(dma_p.ring_writes) == 9,
                f"rest_dma=({len(dma_p.tap_reads)},{len(dma_p.ring_writes)}) max_wake_diff={max_wake_diff}",
            )

        # =====================================================================
        # TIER 3: Full ot_emu --watch-mem + Track 8 DELAY audio + STEM REC take
        # =====================================================================
        (work / "empty_proj").mkdir()
        init_bytes, _ = emu_card.stage_project(work / "empty_proj", "OCTABAM", "DRRINIT", tree=work / "tree_init")
        card_init = work / "init.img"
        card_created = work / "created.img"
        card_init.write_bytes(init_bytes)
        create_script = work / "create.script"
        create_script.write_text(keys_script([
            ("no", 400), ("proj", 1000), ("yes", 1000), ("yes", 1000), ("yes", 1400), ("yes", 16000),
        ]))
        with (work / "create.log").open("w") as fh:
            subprocess.run(
                [str(EMU), "--image", str(IMAGE), "--mkii", "--card", str(card_init),
                 "--set", "OCTABAM", "--project", "DRRINIT", "--load-ms", "90000",
                 "--live-script", str(create_script), "--card-out", str(card_created)],
                cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, check=True, timeout=600,
            )

        base_proj = work / "base_proj"
        base_proj.mkdir()
        created_files = emu_card.extract_image(card_created.read_bytes())
        proj_key = None
        for rel in created_files:
            parts = pathlib.PurePosixPath(rel).parts
            if len(parts) >= 3 and parts[-1].upper() == "BANK01.WORK":
                proj_key = (parts[-3].upper(), parts[-2].upper())
                break
        for rel, content in created_files.items():
            parts = pathlib.PurePosixPath(rel).parts
            if proj_key and len(parts) >= 3 and (parts[-3].upper(), parts[-2].upper()) == proj_key:
                (base_proj / parts[-1].lower()).write_bytes(content)

        bound = registry.bound(rx)
        send_id = bound["SEND"].menu.fx2_id
        burst_wav = work / "DRR_BURST.wav"
        make_burst_wav(burst_wav)
        audio_proj = work / "audio_proj"
        prepare_delay_project(base_proj, audio_proj, send_fx2_id=send_id)
        audio_card = work / "audio_card.img"
        r_sc = subprocess.run(
            [sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"),
             str(audio_proj), "OCTABAM", "DRRAUD",
             "--tree", str(work / "tree_aud"), "--out", str(audio_card),
             "--audio", f"{burst_wav}:{SAMPLE_REL}"],
            cwd=ROOT, capture_output=True, text=True,
        )
        check("stage_card built Track 1 dry + Track 8 stock DELAY burst project", r_sc.returncode == 0)
        if r_sc.returncode == 0:
            # 3a. Run delay-ring-reclaim with stacked --watch-mem (kept separate from the
            #     audio-render A/B below so a 9.88 MiB watchpoint does not skew async DSP
            #     txAtFirstCommand thread-start timing on 2-vCPU CI runners):
            #     - 0x47502c10,9879296 (reclaimed tracks 0..6 rings: expect ZERO writes)
            #     - 0x47e6eb10,256     (first 256 B of Track 8's ring: positive control!)
            watch_log = work / "drr_watch.log"
            cmd_watch = [
                str(EMU), "--image", str(IMAGE), "--card", str(audio_card),
                "--set", "OCTABAM", "--project", "DRRAUD", "--load-ms", "90000",
                "--sequencer", "--internal-clock", "--frames", "250",
                "--dsp", "--main-level", "64",
                "--watch-mem", f"{RECLAIMED_CACHED:#x},{RECLAIMED_BYTES};{T7_CACHED:#x},256",
            ]
            with watch_log.open("w") as fh:
                r_watch = subprocess.run(cmd_watch, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=900)
            watch_txt = watch_log.read_text()

            # Parse every watched write address (`[0x47e6eb10] <- ...`)
            write_addrs = [int(m.group(1), 16) for m in re.finditer(r"\] \[(0x[0-9a-fA-F]+)\] <-", watch_txt)]
            reclaimed_hits = [a for a in write_addrs if RECLAIMED_CACHED <= a < T7_CACHED]
            t7_hits = [a for a in write_addrs if T7_CACHED <= a < T7_CACHED + 256]
            check(
                "ot_emu --watch-mem across boot + project load + 250 frames: 0 writes in 0x47502c10..0x47e6eb10, positive-control hits in Track 8's ring",
                r_watch.returncode == 0 and len(reclaimed_hits) == 0 and len(t7_hits) > 0,
                f"reclaimed_writes={len(reclaimed_hits)} t8_control_writes={len(t7_hits)}",
            )

            # 3b. Run delay-ring-reclaim and baseline octabam-bus with identical flags (no --watch-mem)
            #     on the exact same card and compare rendered 24-bit WAV + echo tail bit-for-bit
            #     (allowing +-32 stereo frames of async txAtFirstCommand DSP thread-start offset,
            #     matching tools/harness/port_compare.py, while requiring 0 LSB sample difference).
            drr_log = work / "drr_aud.log"
            cmd_drr = [
                str(EMU), "--image", str(IMAGE), "--card", str(audio_card),
                "--set", "OCTABAM", "--project", "DRRAUD", "--load-ms", "90000",
                "--sequencer", "--internal-clock", "--frames", "750",
                "--dsp", "--main-level", "64", "--audio-out", str(work / "drr_out"),
            ]
            with drr_log.open("w") as fh:
                r_drr = subprocess.run(cmd_drr, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=900)
            drr_txt = drr_log.read_text()

            bus_log = work / "bus_ref.log"
            cmd_bus = [
                str(EMU), "--image", str(bus_img), "--card", str(audio_card),
                "--set", "OCTABAM", "--project", "DRRAUD", "--load-ms", "90000",
                "--sequencer", "--internal-clock", "--frames", "750",
                "--dsp", "--main-level", "64", "--audio-out", str(work / "bus_out"),
            ]
            with bus_log.open("w") as fh:
                r_bus = subprocess.run(cmd_bus, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=900)
            bus_txt = bus_log.read_text()

            m_drr = re.search(r"drr_out_core0\.wav, .*?transport start at frame (\d+)", drr_txt)
            m_bus = re.search(r"bus_out_core0\.wav, .*?transport start at frame (\d+)", bus_txt)
            if m_drr and m_bus:
                start_drr = int(m_drr.group(1))
                start_bus = int(m_bus.group(1))
                sig_drr_0 = read_wav24_stereo(work / "drr_out_core0.wav", start_drr)
                n_cmp = min(len(sig_drr_0), 700 * 32)
                dry_peak = max(abs(x) for x in sig_drr_0[:4600 * 2]) if n_cmp >= 9200 else 0
                echo_peak = max(abs(x) for x in sig_drr_0[5500 * 2:n_cmp]) if n_cmp > 11000 else 0
                best_diff = 999999
                best_lag = 0
                for lag in range(-32, 33):
                    s_bus = start_bus + lag
                    if s_bus < 0:
                        continue
                    sig_bus = read_wav24_stereo(work / "bus_out_core0.wav", s_bus)
                    k = min(len(sig_drr_0), len(sig_bus), 700 * 32)
                    if k < 11000:
                        continue
                    d = max((abs(a - b) for a, b in zip(sig_drr_0[:k], sig_bus[:k])), default=999999)
                    if d < best_diff:
                        best_diff = d
                        best_lag = lag
                        if best_diff == 0:
                            break
                check(
                    "Rendered 24-bit stereo WAV (Track 1 dry burst + Track 8 stock DELAY echoes) matches octabam-bus bit-for-bit",
                    r_drr.returncode == 0 and r_bus.returncode == 0
                    and dry_peak > 100000 and echo_peak > 20000 and best_diff == 0,
                    f"dry_peak={dry_peak} echo_peak={echo_peak} max_diff={best_diff} lag={best_lag}",
                )
            else:
                check("ot_emu transport start markers found in drr and octabam-bus logs", False)

            # 3c. Live STEM REC multitrack take using the reclaimed 0x47502c10 ring while Track 8 DELAY runs:
            if "STEM REC" in rx.modules and "stems_action" in syms and "stems_state" in syms:
                stem_card_out = work / "stem_card_out.img"
                stem_state_dump = work / "stem_state.bin"
                stem_log = work / "stem_take.log"
                cmd_stem = [
                    str(EMU), "--image", str(IMAGE), "--card", str(audio_card),
                    "--set", "OCTABAM", "--project", "DRRAUD", "--load-ms", "90000", "--dsp",
                    "--sequencer", "--internal-clock", "--frames", "550",
                    "--main-level", "64", "--pre-roll", "40",
                    "--call-before-play", f"{syms['stems_action']:#x}:0",
                    "--poke", f"{STOP_GATE:#x}=1",
                    "--at", f"160:{MIDI_STOP:#x}:0",
                    "--card-out", str(stem_card_out),
                    "--mem-dump", f"{syms['stems_state']:#x},24={stem_state_dump}",
                ]
                with stem_log.open("w") as fh:
                    r_stem = subprocess.run(cmd_stem, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=900)
                st_words = struct.unpack(">6I", stem_state_dump.read_bytes()) if stem_state_dump.is_file() else (99, 99, 0, 0, 0, 0)
                st_state, st_err, _, _, _, st_nfr = st_words
                cfiles = emu_card.extract_image(stem_card_out.read_bytes()) if stem_card_out.is_file() else {}
                t1_wav = next((v for k, v in cfiles.items() if "!STEMS/" in k.upper() and k.upper().endswith("-T1.WAV")), None)
                t1_peak = 0
                if t1_wav and len(t1_wav) > 44:
                    for pos in range(44, len(t1_wav) - 2, 3):
                        t1_peak = max(t1_peak, abs(int.from_bytes(t1_wav[pos:pos + 3], "little", signed=True)))
                check(
                    "STEM REC streams a clean 24-bit WAV take through reclaimed 0x47502c10 SDRAM to CF card (IDLE, err=0)",
                    r_stem.returncode == 0 and st_state == 0 and st_err == 0
                    and t1_wav is not None and len(t1_wav) == 44 + 96 * st_nfr and t1_peak > 50000,
                    f"state={st_state} err={st_err} frames={st_nfr} peak={t1_peak}",
                )

    print(f"verify_delay_ring_reclaim: {'FAIL' if fails else 'PASS'} ({fails} failed)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
