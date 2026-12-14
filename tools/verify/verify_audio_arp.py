#!/usr/bin/env python3
"""AUDIO ARP (modules/audio-arp) under the port: the chord held on CHORDS FACTORY's trig keys, arpeggiated on a
machine track through MACHINE NOTES.

Track 1 is signed with the machine (every Part of every bank), AMP ATK 0, HOLD INF, a short REL, and has no trig.
CHORDS FACTORY's bank 1 slot 1 is C3 E3 G3 (48 52 55), written after the load, as are the arp's settings for track 1
(ar_set: on, MODE, SPEED, RANGE, LEN). The keys: FUNC + DOWN to mode 2 (CHORDS on a machine track), trig 1 held
2 s, then let go. The transport is stopped: the arp runs on the tempo alone.

    303-up      OCTA-303, UP, 1/16, 1 octave         -> C E G C E G ..., a 1/16 apart (pitch ratios to the first)
    cx-down     CX OSC, DOWN, 1/16, 2 octaves        -> G4 E4 C4 G3 E3 C3 ...
    wave-up     WAVE (the Part's CHRD MAJ), UP, 1/16 -> C3 E3 G3 ..., one note each (MACHINE NOTES' UNI lock)
    303-off     OCTA-303, the arp off                -> the chord's bass alone, C3 held (no arpeggio)

Each: silence a second after the key is let go.

    OT_PROJECT=<a project fixture> python3 tools/verify/verify_audio_arp.py audio-arp

Skips without OT_PROJECT, the port (make emu-cf) or the image (make bus)."""
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/hw"), str(ROOT / "tools/harness"), str(ROOT / "tools/verify")]
import ot_project as otp  # noqa: E402
from ab_fixture import prepare  # noqa: E402
from verify_machine_notes import audio, f0, rms  # noqa: E402

OUT = pathlib.Path(os.environ.get("AR_OUT", ROOT / "out/audio-arp/port-gate")).resolve()
EMU = pathlib.Path(os.environ.get("AR_EMU", ROOT / "out/emu/ot_emu"))
IMAGE = pathlib.Path(os.environ.get("AR_IMAGE", ROOT / "out/mainos_bus.bin"))
ELF = pathlib.Path(os.environ.get("AR_RUNTIME_ELF", ROOT / "out/platform/runtime/runtime.elf"))
C3 = 130.8127826502993
SLOT_B = 14                         # ChSlot: n, four notes, nine parameters (chords.h)
CHORD = (48, 52, 55)
AMP = (0, 127, 24)
TEMPO_NOW = 0x8000181c              # BPM * 24, the tempo the frame plays at
UP, DOWN = 0, 1
# FUNC + DOWN: the first DOWN opens the list on the mode, each next one moves it a row: TRACKS -> mode 2
KEYS = ["1000 key 0x2d down", "1200 key 0x20 down", "1260 key 0x20 up", "1500 key 0x20 down", "1560 key 0x20 up",
        "1800 key 0x20 down", "1860 key 0x20 up", "2100 key 0x2d up", "2800 key 0x0 down", "4800 key 0x0 up",
        "7300 quit"]
HELD_S = 2.0

# name, signature, PLAYBACK, SETUP or None, the arp (on, mode, speed, range, len), the semitones over the first
# note the first notes play (relative: each machine's raw 64 is its own C3) or None for one note held, absolute C3
CASES = (
    ("303-up", b"TB\x01", (64, 127, 0, 0, 127, 0), None, (1, UP, 2, 1, 8), (0, 4, 7, 0, 4, 7), False),
    ("cx-down", b"CX\x01", (64, 25, 0, 64, 0, 0), (0, 0, 127, 64, 0, 64), (1, DOWN, 2, 2, 8),
     (0, -3, -7, -12, -15, -19, 0), False),
    ("wave-up", b"WV\x01", (64, 0, 3, 2, 0, 0), (0, 40, 1, 0, 0, 0), (1, UP, 2, 1, 8), (0, 4, 7, 0, 4, 7), True),
    ("303-off", b"TB\x01", (64, 127, 0, 0, 127, 0), None, (0, UP, 2, 1, 8), None, False),
)

failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")
    if not ok:
        failures.append(name)


def symbols():
    nm = shutil.which("m68k-elf-nm") or "m68k-elf-nm"
    out = subprocess.check_output([nm, str(ELF)], text=True)
    return {l.split()[-1]: int(l.split()[0], 16) for l in out.splitlines() if len(l.split()) == 3}


def run(name, sig, play, setup, arp, src, sym):
    d = OUT / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    project = prepare(src, d / "project")
    for bank in project.glob("bank*.work"):
        def mutate(data):
            for pi in range(8):
                base = otp.PART_BASE + pi * otp.PART_STRIDE + 9
                data[base + 0x22] = 1
                data[base + 0x3C:base + 0x3F] = sig
                data[base + 0x30:base + 0x36] = bytes(play)
                if setup:
                    data[base + 0x1E0:base + 0x1E6] = bytes(setup)
                data[base + 0x120:base + 0x123] = bytes(AMP)
            for pattern in range(16):
                at = otp.trac_off(pattern, 0)
                data[at:at + 8] = bytes(8)
        otp._bank_write(project, int(bank.stem[4:]), mutate, guard=False)
    card = d / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(project), "OCTABAM", "RIG",
                    "--tree", str(d / "tree"), "--out", str(card)], check=True, cwd=ROOT)
    b = sym["ch_bank"]
    pokes = [f"{b:#x}={len(CHORD)}"] + [f"{b + 1 + i:#x}={n}" for i, n in enumerate(CHORD)]
    pokes += [f"{sym['ar_set'] + i:#x}={v}" for i, v in enumerate(arp)]
    image = d / "image.bin"
    shutil.copy2(IMAGE, image)
    (d / "keys.script").write_text("\n".join(KEYS) + "\n")
    cmd = [str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
           "--load-ms", "20000", "--bank", "0", "--dsp", "--main-level", "64", "--audio-out", str(d / "audio"),
           "--poke", ";".join(pokes), "--live-script", str(d / "keys.script"),
           "--mem-dump", f"{TEMPO_NOW:#x},4={d / 'tempo'}"]
    with (d / "port.log").open("w") as log:
        log.write(" ".join(cmd) + "\n")
        log.flush()
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, check=True, timeout=900)
    assert "ILLEGAL" not in (d / "port.log").read_text(), f"{name}: an illegal instruction ({d / 'port.log'})"
    tempo24 = int.from_bytes((d / "tempo").read_bytes(), "big")
    x, sr = audio(d)
    return x, sr, tempo24


def main():
    src = os.environ.get("OT_PROJECT")
    if not src or not EMU.exists() or not IMAGE.exists() or not ELF.exists():
        print("SKIP verify_audio_arp: needs OT_PROJECT, the port (make emu-cf) and the image (make bus)")
        return 0
    sym = symbols()
    if "ar_set" not in sym or "ch_bank" not in sym:
        print("SKIP verify_audio_arp: the image does not carry AUDIO ARP beside CHORDS FACTORY")
        return 0
    only = set(filter(None, os.environ.get("AR_ONLY", "").split(",")))
    for name, sig, play, setup, arp, want, absolute in CASES:
        if only and name not in only:
            continue
        x, sr, tempo24 = run(name, sig, play, setup, arp, src, sym)
        loud = np.nonzero(np.abs(x) > 1e-3)[0]
        check(f"{name}: sounds", len(loud) > 0)
        if not len(loud):
            continue
        t0 = loud[0]
        step = 16 * 992250 / tempo24 if tempo24 else 0.125 * sr     # a sequencer step (1/16), in samples
        if want is None:                    # the arp off: the bass held, one pitch the whole time
            ps = [f0(x[t0 + int(a * sr):t0 + int((a + 0.3) * sr)], sr) for a in (0.2, 0.9, 1.5)]
            check(f"{name}: the bass alone, held", all(abs(p / C3 - 1) < 0.02 for p in ps),
                  " ".join(f"{p:.1f}" for p in ps) + f" Hz (want {C3:.1f})")
        else:
            ps = [f0(x[t0 + int(i * step + 0.004 * sr):t0 + int(i * step + 0.4 * step)], sr) for i in range(len(want))]
            ref = C3 if absolute else ps[0]
            exp = [ref * 2 ** (s / 12) for s in want]
            ok = all(abs(p / e - 1) < 0.02 for p, e in zip(ps, exp))
            check(f"{name}: the notes, a 1/16 apart", ok, " ".join(f"{p:.1f}" for p in ps) + " Hz (want " +
                  " ".join(f"{e:.1f}" for e in exp) + ")")
        held = rms(x[t0 + int(0.2 * sr):t0 + int(1.8 * sr)])
        after = rms(x[t0 + int((HELD_S + 1.0) * sr):t0 + int((HELD_S + 2.0) * sr)])
        check(f"{name}: silent after the key", after < held / 100, f"rms {held:.4f} held, {after:.6f} 1 s after")
    if failures:
        print(f"FAIL verify_audio_arp: {len(failures)} check(s): {', '.join(failures)}")
        return 1
    print("PASS verify_audio_arp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
