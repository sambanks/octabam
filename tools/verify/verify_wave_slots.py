#!/usr/bin/env python3
"""WAVE's CHRD 32..47 beside CHORDS FACTORY under the port: a WAVE track plays the bank's chord slots.

Track 1 is WAVE (signature 'W','V',1) with a trig on steps 1 5 9 13 of every pattern. CHORDS FACTORY's bank 1 slots
are written after the load (ch_bank: per slot n, four notes, nine parameters). Each case sets the Part's TUNE, CHRD
and VOIC and checks the main output's strongest peaks:

    slot-c3      CHRD SL1 = C3 E3 G3 (48 52 55), TUNE C3   -> C3 E3 G3
    slot-tuned   the same slot, TUNE D3 (+2)               -> D3 F#3 A3 (TUNE moves the slot)
    slot-four    SL2 = C3 E3 G3 B3, VOIC 1                 -> all four notes (VOIC does not cap a slot)
    slot-empty   SL3, an empty slot                        -> silence
    shape-maj    CHRD 3 (MAJ), the control: a shape plays as before

Beside MACHINE NOTES (mn_slot in the image) the CHORDS trig mode plays a WAVE track from the trig keys, with no trig
on the track (FUNC + DOWN: mode 2, SLOTS on other machines):

    key          trig 1 held 2 s, then let go               -> C3 E3 G3 while held, silence 1 s after
    pick         GRID RECORDING, trig 2 held, UP, DOWN, YES -> step 2's CHRD lock is SL2 (raw 33), in RAM and CS1

    OT_PROJECT=<a project fixture> python3 tools/verify/verify_wave_slots.py wave-chords

Skips without OT_PROJECT, the port (make emu-cf), or WAVE beside CHORDS FACTORY in the image."""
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

OUT = pathlib.Path(os.environ.get("WS_OUT", ROOT / "out/wave-slots/port-gate")).resolve()
EMU = pathlib.Path(os.environ.get("WS_EMU", ROOT / "out/emu/ot_emu"))
IMAGE = pathlib.Path(os.environ.get("WS_IMAGE", ROOT / "out/mainos_bus.bin"))
ELF = pathlib.Path(os.environ.get("WS_RUNTIME_ELF", ROOT / "out/platform/runtime/runtime.elf"))
SLOT_B = 14                         # ChSlot: n, four notes, nine parameters (chords.h)
SLOTS = {0: (48, 52, 55), 1: (48, 52, 55, 59)}      # bank 1's SL1, SL2; SL3 left empty
C3 = 130.8127826502993
# name, PLAYBACK (TUNE FRAM CHRD VOIC SPRD GLID), the semitones above C3 that must sound (none: silence)
CASES = (
    ("slot-c3", (64, 0, 32, 2, 0, 0), (0, 4, 7)),
    ("slot-tuned", (66, 0, 32, 2, 0, 0), (2, 6, 9)),
    ("slot-four", (64, 0, 33, 0, 0, 0), (0, 4, 7, 11)),
    ("slot-empty", (64, 0, 34, 2, 0, 0), ()),
    ("shape-maj", (64, 0, 3, 2, 0, 0), (0, 4, 7)),
)
FRAMES = 3000

failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")
    if not ok:
        failures.append(name)


def symbols():
    nm = shutil.which("m68k-elf-nm") or "m68k-elf-nm"
    out = subprocess.check_output([nm, str(ELF)], text=True)
    return {l.split()[-1]: int(l.split()[0], 16) for l in out.splitlines() if len(l.split()) == 3}


FUNC, DOWN, UP, YES, REC = 0x2D, 0x20, 0x33, 0x31, 0x29
# FUNC + DOWN: the first DOWN opens the list on the mode, each next one moves it a row: TRACKS -> SLOTS
MODE2 = ["1000 key 0x2d down", "1200 key 0x20 down", "1260 key 0x20 up", "1500 key 0x20 down", "1560 key 0x20 up",
         "1800 key 0x20 down", "1860 key 0x20 up", "2100 key 0x2d up"]
KEY_SCRIPT = MODE2 + ["2800 key 0x0 down", "4800 key 0x0 up", "7800 quit"]
PICK_SCRIPT = MODE2 + ["2400 key 0x29 down", "2440 key 0x29 up", "3000 key 0x1 down", "3400 key 0x33 down",
                       "3440 key 0x33 up", "3900 key 0x20 down", "3940 key 0x20 up", "4400 key 0x31 down",
                       "4440 key 0x31 up", "5000 key 0x1 up", "6500 quit"]
LOCK = 0x400e21e0 + 0x59 + 1 * 32 + 2           # bank 1, pattern 1, track 1, step 2: PLAYBACK's third lock, CHRD
CS1_LOCK = 0x1001614e + 0x59 + 1 * 32 + 2       # its battery-backed copy


def run(name, play, src, bank_addr, script=None, mask=0x1111, dumps=()):
    d = OUT / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    project = prepare(src, d / "project")
    for bank in project.glob("bank*.work"):
        def mutate(data):
            for pi in range(8):
                base = otp.PART_BASE + pi * otp.PART_STRIDE + 9
                data[base + 0x22] = 1
                data[base + 0x3C:base + 0x3F] = b"WV\x01"
                data[base + 0x30:base + 0x36] = bytes(play)
                data[base + 0x1E0:base + 0x1E6] = bytes((0, 40, 1, 0, 0, 0))      # SETUP: OCT 0, MODE CHORD
                if script:
                    data[base + 0x120:base + 0x123] = bytes((0, 127, 24))     # AMP ATK HOLD REL: the note's length
            for pattern in range(16):
                at = otp.trac_off(pattern, 0)
                data[at:at + 8] = mask.to_bytes(8, "big")
        otp._bank_write(project, int(bank.stem[4:]), mutate, guard=False)
    card = d / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(project), "OCTABAM", "RIG",
                    "--tree", str(d / "tree"), "--out", str(card)], check=True, cwd=ROOT)
    pokes = []
    for slot in range(3):
        notes = SLOTS.get(slot, ())
        at = bank_addr + slot * SLOT_B
        pokes += [f"{at:#x}={len(notes)}"] + [f"{at + 1 + i:#x}={notes[i] if i < len(notes) else 0}" for i in range(4)]
    image = d / "image.bin"
    shutil.copy2(IMAGE, image)
    cmd = [str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
           "--load-ms", "20000", "--sequencer", "--internal-clock", "--bank", "0", "--frames", str(FRAMES),
           "--dsp", "--main-level", "64", "--audio-out", str(d / "audio"), "--poke", ";".join(pokes)]
    if script:      # panel keys at emulated ms; no sequencer, so only the keys sound the track
        for flag in ("--sequencer", "--internal-clock"):
            cmd.remove(flag)
        i = cmd.index("--frames")
        del cmd[i:i + 2]
        (d / "keys.script").write_text("\n".join(script) + "\n")
        cmd += ["--live-script", str(d / "keys.script")]
    if dumps:
        cmd += ["--mem-dump", ";".join(f"{a:#x},{n}={d / f}" for a, n, f in dumps)]
    with (d / "port.log").open("w") as log:
        log.write(" ".join(cmd) + "\n")
        log.flush()
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, check=True, timeout=900)
    log = (d / "port.log").read_text()
    assert "ILLEGAL" not in log, f"{name}: an illegal instruction ({d / 'port.log'})"
    files = sorted(d.glob("audio*.wav"))
    assert files, (name, "no audio written")
    with wave.open(str(files[0])) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        raw = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = raw[:, :, 0] | (raw[:, :, 1] << 8) | (raw[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    return v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))], sr


def peaks(x, sr, n):
    """The n strongest peaks 50..1500 Hz, zero-padded and interpolated, each clearing 6 Hz around it, low to high."""
    x = (x - x.mean()) * np.hanning(len(x))
    size = 1 << int(np.ceil(np.log2(len(x) * 8)))
    spec = np.abs(np.fft.rfft(x, size))
    hz = sr / size
    spec[:int(50 / hz)] = 0
    spec[int(1500 / hz):] = 0
    out = []
    for _ in range(n):
        k = int(np.argmax(spec))
        a, b, c = spec[k - 1], spec[k], spec[k + 1]
        off = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) else 0.0
        out.append((k + off) * hz)
        w = int(6 / hz)
        spec[max(0, k - w):k + w + 1] = 0
    return sorted(out)


def keys(src, sym):
    """The trig keys in CHORDS on a WAVE track (no trigs): a held key sounds its slot until let go; TRIG + UP places one."""
    x, sr = run("key", (64, 0, 3, 2, 0, 0), src, sym["ch_bank"], script=KEY_SCRIPT, mask=0,
                dumps=((0x460d16f0, 4, "trigmode"),))
    mode = int.from_bytes((OUT / "key" / "trigmode").read_bytes(), "big")
    check("key: the trig mode is 2", mode == 2, f"{mode}")
    loud = np.nonzero(np.abs(x) > 1e-3)[0]
    check("key: sounds", len(loud) > 0)
    if len(loud):
        t0 = loud[0]
        got = peaks(x[t0 + int(0.1 * sr):t0 + int(1.5 * sr)], sr, 3)
        exp = [C3 * 2 ** (s / 12) for s in (0, 4, 7)]
        check("key: SL1's notes while held", all(abs(g / e - 1) < 0.01 for g, e in zip(got, exp)),
              " ".join(f"{g:.1f}" for g in got) + " Hz")
        held = float(np.sqrt(np.mean(x[t0 + int(0.5 * sr):t0 + int(1.5 * sr)] ** 2)))
        after = x[t0 + int(3.0 * sr):t0 + int(4.0 * sr)]
        rest = float(np.sqrt(np.mean(after ** 2))) if len(after) else 0.0
        check("key: released with the key", rest < held / 100, f"rms {held:.4f} held, {rest:.6f} 1 s after")
    run("pick", (64, 0, 3, 2, 0, 0), src, sym["ch_bank"], script=PICK_SCRIPT, mask=0,
        dumps=((LOCK, 1, "lock"), (CS1_LOCK, 1, "cs1")))
    ram, cs1 = (OUT / "pick" / "lock").read_bytes()[0], (OUT / "pick" / "cs1").read_bytes()[0]
    check("pick: step 2's CHRD is SL2 (33), RAM and CS1", ram == 33 and cs1 == 33, f"RAM {ram}, CS1 {cs1}")


def main():
    src = os.environ.get("OT_PROJECT")
    if not src or not EMU.exists() or not IMAGE.exists() or not ELF.exists():
        print("SKIP verify_wave_slots: needs OT_PROJECT, the port (make emu-cf) and the image (make bus)")
        return 0
    sym = symbols()
    if "ch_slot_notes" not in sym or "wcf_notes" not in sym:
        print("SKIP verify_wave_slots: the image does not carry WAVE beside CHORDS FACTORY")
        return 0
    only = set(filter(None, os.environ.get("WS_ONLY", "").split(",")))       # WS_ONLY=key,pick runs a subset
    for name, play, want in CASES:
        if only and name not in only:
            continue
        x, sr = run(name, play, src, sym["ch_bank"])
        loud = np.nonzero(np.abs(x) > 1e-3)[0]
        if not want:
            check(f"{name}: silence", len(loud) == 0, f"{len(loud)} samples above -60 dBFS")
            continue
        check(f"{name}: sounds", len(loud) > 0)
        if not len(loud):
            continue
        seg = x[loud[0] + int(0.05 * sr):loud[0] + int(0.45 * sr)]
        got = peaks(seg, sr, len(want))
        exp = [C3 * 2 ** (s / 12) for s in want]
        ok = all(abs(g / e - 1) < 0.01 for g, e in zip(got, exp))
        check(f"{name}: the notes", ok, " ".join(f"{g:.1f}" for g in got) + " Hz (want " +
              " ".join(f"{e:.1f}" for e in exp) + ")")
    if "mn_slot" not in sym:
        print("SKIP the CHORDS trig mode on WAVE: the image does not carry MACHINE NOTES")
    elif not only or only & {"key", "pick"}:
        keys(src, sym)
    if failures:
        print(f"FAIL verify_wave_slots: {len(failures)} check(s): {', '.join(failures)}")
        return 1
    print("PASS verify_wave_slots")
    return 0


if __name__ == "__main__":
    sys.exit(main())
