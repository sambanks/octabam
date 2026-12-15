#!/usr/bin/env python3
"""CX OSC (modules/cxosc) played from a CHROMATIC key under the port: the AMP page ends the note.

Track 1 is CX OSC (signature 'C','X',1, a plain sine: INDX 0, FOLD 0, MIX 0), no trigs, the transport stopped. The
script puts the trig keys in CHROMATIC (FUNC + DOWN twice) and plays one key. Each variant gives the track's AMP
(ATK HOLD REL) and how long the key is held, and checks the main output in windows from the note's first sound:
sounding while it should, silent once the AMP page has ended it.

  held-past-hold  HOLD 16 (~0.14 s), the key held 2 s: sounds while the key is down, silent 0.6 s after it is up.
                  A key held past its HOLD cancelled the release every frame and left no HOLD timer to start it
                  again once the key was up, so the note sounded until the next note or STOP.
  tap-hold        HOLD 64 (~0.56 s), the key tapped: the note keeps its HOLD after the key is up, then releases.

    OT_PROJECT=<a fresh project> CXP_IMAGE=out/mainos_bus.bin python3 tools/verify/verify_cxosc_port.py

Skips without OT_PROJECT or the port (make emu-cf)."""
import os
import pathlib
import shutil
import subprocess
import sys
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/hw"), str(ROOT / "tools/harness")]
import ot_project as otp  # noqa: E402
from ab_fixture import prepare  # noqa: E402

OUT = pathlib.Path(os.environ.get("CXP_OUT", ROOT / "out/cxosc/port-gate")).resolve()
PLAYBACK = (64, 32, 0, 64, 0, 0)          # PTCH RATO INDX FINE FOLD MIX: a plain sine at C
SETUP = (0, 0, 127, 64, 0, 64)            # CAR MOD DEC SYMM FDBK PWM
FUNC, DOWN, NO, KEY = 0x2D, 0x20, 0x32, 0x08
DOWN_AT = 3000                            # ms: the chromatic key goes down
# name, AMP (ATK HOLD REL), ms the key is held, the windows (s from the first sound) that must sound and must be silent
VARIANTS = (
    ("held-past-hold", (0, 16, 20), 2000, (0.5, 1.8), (2.6, 3.6)),
    ("tap-hold", (0, 64, 20), 100, (0.2, 0.45), (1.3, 2.3)),
)
SOUND, SILENT = 1e-2, 1e-4


def script(held):
    lines = [f"1000 key {NO:#x} down", f"1040 key {NO:#x} up", f"1200 key {FUNC:#x} down"]
    for t in (1400, 1700):                # FUNC + DOWN twice: CHROMATIC
        lines += [f"{t} key {DOWN:#x} down", f"{t + 60} key {DOWN:#x} up"]
    lines += [f"2100 key {FUNC:#x} up", f"{DOWN_AT} key {KEY:#x} down", f"{DOWN_AT + held} key {KEY:#x} up",
              f"{DOWN_AT + held + 4000} quit"]
    return lines


def run(name, amp, held, fixture_src):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    fixture = prepare(fixture_src, d / "project")
    for bank in fixture.glob("bank*.work"):
        def mutate(data):
            for pi in range(8):
                base = otp.PART_BASE + pi * otp.PART_STRIDE + 9
                data[base + 0x22] = 1                              # FLEX, signed CX OSC
                data[base + 60:base + 63] = b"CX\x01"
                data[base + 0x30:base + 0x36] = bytes(PLAYBACK)
                data[base + 0x120:base + 0x123] = bytes(amp)       # AMP ATK HOLD REL, track 1
                data[base + 0x1E0:base + 0x1E6] = bytes(SETUP)
            for pattern in range(16):
                at = otp.trac_off(pattern, 0)
                data[at:at + 8] = bytes(8)                         # no trigs: only the key plays
        otp._bank_write(fixture, int(bank.stem[4:]), mutate, guard=False)
    card = d / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(fixture), "OCTABAM", "RIG",
                    "--tree", str(d / "tree"), "--out", str(card)], check=True, cwd=ROOT)
    image = d / "image.bin"
    shutil.copy2(os.environ.get("CXP_IMAGE", ROOT / "out/mainos_bus.bin"), image)
    emu = os.environ.get("CXP_EMU", str(ROOT / "out/emu/ot_emu"))
    (d / "keys.script").write_text("\n".join(script(held)) + "\n")
    cmd = [emu, "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG", "--load-ms", "20000",
           "--bank", "0", "--dsp", "--main-level", "64", "--audio-out", str(d / "audio"),
           "--live-script", str(d / "keys.script")]
    with (d / "port.log").open("w") as log:
        log.write(" ".join(cmd) + "\n")
        log.flush()
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, check=True, timeout=900)
    log = (d / "port.log").read_text()
    assert "ILLEGAL" not in log, f"{name}: an illegal instruction ({d / 'port.log'})"
    files = sorted(d.glob("audio*.wav"))
    assert files, (name, "no audio written", log[-1500:])
    return files[0]


def windows(path):
    """rms(a0, a1) of the loudest channel a0..a1 s after its first sound, or None when nothing sounded."""
    with wave.open(str(path)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = a[:, :, 0] | (a[:, :, 1] << 8) | (a[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    x = v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))]
    act = np.nonzero(np.abs(x) > 1e-4)[0]
    if not len(act):
        return None
    t0 = int(act[0])

    def rms(a0, a1):
        seg = x[t0 + int(a0 * sr):t0 + int(a1 * sr)]
        return float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
    return rms


def main():
    src = os.environ.get("OT_PROJECT")
    if not src:
        print("[SKIP] CX OSC port: set OT_PROJECT to a fresh project")
        return 0
    if not pathlib.Path(os.environ.get("CXP_EMU", ROOT / "out/emu/ot_emu")).exists():
        print("[SKIP] CX OSC port: no port (make emu-cf)")
        return 0
    only = set(filter(None, os.environ.get("CXP_ONLY", "").split(",")))
    fails = 0
    for name, amp, held, loud, quiet in VARIANTS:
        if only and name not in only:
            continue
        rms = windows(run(name, amp, held, src))
        if rms is None:
            print(f"FAIL {name}: the chromatic key played nothing")
            fails += 1
            continue
        on, off = rms(*loud), rms(*quiet)
        ok = on > SOUND and off < SILENT
        print(("PASS " if ok else "FAIL ") + f"{name}: AMP {amp}, key held {held} ms: rms {on:.4f} at {loud} s, "
              f"{off:.6f} at {quiet} s (want > {SOUND} then < {SILENT})")
        fails += not ok
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
