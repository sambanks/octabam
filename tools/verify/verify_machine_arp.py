#!/usr/bin/env python3
"""MACHINE ARP (modules/machine-arp) under the port: a machine track's own trigs start its arp.

Track 1 is signed with the machine (every Part of every bank), AMP ATK 0, a HOLD of eight steps, REL short, and
trigs where the case puts them; its arp, its chord and the Part's scale are written after the load (ar_set, sc_alib).
The sequencer runs and the main output is checked: the pitch of each sixteenth, the silence after the run, a step's
TUNE lock kept through its whole run, and a trig inside a run starting the arp over at its own pitch. A placed note
under a scale: OCTA-303's and CX OSC's stay, WAVE's go to the scale unless the track leaves them put or is off it.

    OT_PROJECT=<a project fixture> python3 tools/verify/verify_machine_arp.py machine-arp

Skips without OT_PROJECT, the port (make emu-cf) or the image (make bus). MA_ONLY=<case,...> runs some."""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/hw"), str(ROOT / "tools/harness")]
import ot_project as otp  # noqa: E402
from ab_fixture import prepare  # noqa: E402

OUT = pathlib.Path(os.environ.get("MA_OUT", ROOT / "out/machine-arp/port-gate")).resolve()
EMU = pathlib.Path(os.environ.get("MA_EMU", ROOT / "out/emu/ot_emu"))
IMAGE = pathlib.Path(os.environ.get("MA_IMAGE", ROOT / "out/mainos_bus.bin"))
ELF = pathlib.Path(os.environ.get("MA_RUNTIME_ELF", ROOT / "out/platform/runtime/runtime.elf"))
FRAMES = int(os.environ.get("MA_FRAMES", "6200"))       # 2.25 s at 2,756 a second: the 16-step pattern at 120 BPM
OFF, UP, DOWN, CYCL, RND = range(5)
S16, MAJ = 2, 3                                         # speed 1/16; WAVE's chord 3, 0 4 7 12
TB = (b"TB\x01", (64, 127, 0, 0, 127, 0), None)
CX = (b"CX\x01", (64, 25, 0, 64, 0, 0), (0, 0, 127, 64, 0, 64))
WV = (b"WV\x01", (64, 0, MAJ, 2, 0, 0), (0, 40, 1, 0, 0, 0))

WV1 = (b"WV\x01", (64, 0, 0, 0, 0, 0), WV[2])
WVT = (b"WV\x01", (64, 0, 48, 0, 0, 0), WV[2])          # CHRD TRCK: the track's CHORD
MAJOR, MINOR = 1, 2                                     # SCALES' IDs
S135, TMAJ = 1, 10                                      # SHPE: 135, the scale's; a major triad
F_OFF, F_STAY = 1, 2                                    # not in the scale; its placed notes stay
PART_B = 324                                            # sizeof(ArPart)
KEYS, IN_D = {0: 64, 2: 65, 4: 67, 6: 69}, (-1, -1, 1, 1, 2, 2, 4)      # C C# D# F; in D major B C# D E
PLAIN = (0, 0, 1, 1, 3, 3, 5)

# name, the machine, the settings (mode speed range nlen SHPE voice flags), {step: TUNE lock or None}, the semitones over C3
# (the first note's, for CX OSC and OCTA-303) of the sixteenths from the first trig, None = not checked, HOLD,
# the Part's scale and tonic
CASES = (
    ("wave-up", WV, (UP, S16, 1, 8), {0: None}, (0, 4, 7, 0, 4, 7, 0), 64),
    ("wave-trck", WVT, (UP, S16, 1, 8, TMAJ), {0: None}, (0, 4, 7, 0, 4, 7, 0), 64),
    ("cx-down", CX, (DOWN, S16, 2, 8, TMAJ), {0: None}, (0, -3, -7, -12, -15, -19, 0), 64),
    ("303-cycle", TB, (CYCL, S16, 1, 8, TMAJ), {0: None}, (0, 4, 7, 4, 0, 4, 7), 64),
    ("wave-lock", WV, (UP, S16, 1, 8), {0: 69, 6: None}, (5, 9, 12, 5, 9, 12, 0, 4, 7), 64),
    ("303-scale", TB, (UP, S16, 1, 8, S135), {0: None}, (0, 3, 7, 0, 3, 7), 64, MINOR, 0),
    ("303-tran", TB, (UP, S16, 1, 8, S135, 0, 0, 4), {0: None}, (3, 7, 10, 3, 7, 10), 64, MINOR, 0),      # E, on the scale Eb
    ("cx-tran", CX, (UP, S16, 1, 8, TMAJ, 0, 0, 0x100 - 5), {0: None}, (-5, -1, 2, -5, -1, 2), 64),
    ("303-stays", TB, (OFF, S16, 1, 8), KEYS, PLAIN, 64, MAJOR, 2),
    ("cx-stays", CX, (OFF, S16, 1, 8), KEYS, PLAIN, 64, MAJOR, 2),
    ("wave-key", WV1, (OFF, S16, 1, 8), KEYS, IN_D, 64, MAJOR, 2),
    ("wave-stays", WV1, (OFF, S16, 1, 8, 0, 0, F_STAY), KEYS, PLAIN, 64, MAJOR, 2),
    ("wave-off-scale", WV1, (OFF, S16, 1, 8, 0, 0, F_OFF), KEYS, PLAIN, 64, MAJOR, 2),
    ("wave-off", WV, (OFF, S16, 1, 8), {0: None}, None, 64),
)
failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}", flush=True)
    if not ok:
        failures.append(name)


def symbols():
    nm = shutil.which("m68k-elf-nm") or "m68k-elf-nm"
    out = subprocess.check_output([nm, str(ELF)], text=True)
    return {l.split()[-1]: int(l.split()[0], 16) for l in out.splitlines() if len(l.split()) == 3}


def stage(d, src, machine, trigs, hold):
    sig, play, setup = machine
    project = prepare(src, d / "project")
    mask = sum(1 << s for s in trigs)
    for bank in project.glob("bank*.work"):
        def mutate(data):
            for pi in range(8):
                base = otp.PART_BASE + pi * otp.PART_STRIDE + 9
                data[base + 0x22] = 1
                data[base + 0x3C:base + 0x3F] = sig
                data[base + 0x30:base + 0x36] = bytes(play)
                if setup:
                    data[base + 0x1E0:base + 0x1E6] = bytes(setup)
                data[base + 0x120:base + 0x123] = bytes((0, hold, 24))
            for pattern in range(16):
                at = otp.trac_off(pattern, 0)
                data[at:at + 8] = mask.to_bytes(8, "big")
                for step, raw in trigs.items():
                    if raw is not None:
                        data[at + 0x59 + step * 32] = raw
        otp._bank_write(project, int(bank.stem[4:]), mutate, guard=False)
    card = d / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(project), "OCTABAM", "RIG",
                    "--tree", str(d / "tree"), "--out", str(card)], check=True, cwd=ROOT, stdout=subprocess.DEVNULL)
    return card


def pokes_of(arp, scale, sym):
    """Every bank and Part: the loaded pattern's is the fixture's business."""
    out = [f"{sym['ar_set'] + c * PART_B + i:#x}={v}" for c in range(64) for i, v in enumerate(arp)]
    out += [f"{sym['sc_alib'] + c * 2 + i:#x}={v}" for c in range(64) for i, v in enumerate(scale)]
    return ";".join([*out, f"{sym['ar_any']:#x}=1"])


def run(name, src, machine, arp, trigs, hold, scale, sym):
    d = OUT / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    card = stage(d, src, machine, trigs, hold)
    image = d / "image.bin"
    shutil.copy2(IMAGE, image)
    cmd = [str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
           "--load-ms", "20000", "--sequencer", "--internal-clock", "--bank", "0", "--frames", str(FRAMES), "--dsp",
           "--main-level", "64", "--audio-out", str(d / "audio"), "--step", "-:poke:" + pokes_of(arp, scale, sym)]
    with (d / "port.log").open("w") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, check=True, timeout=1800)
    assert "ILLEGAL" not in (d / "port.log").read_text(), f"{name}: an illegal instruction ({d / 'port.log'})"
    with wave.open(str(sorted(d.glob("audio*.wav"))[0])) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = a[:, :, 0] | (a[:, :, 1] << 8) | (a[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    return v[:, int(np.argmax((v ** 2).mean(axis=0)))], sr


def every_step(src, sym):
    """A trig on every step with a 1/16 arp: one START a step. The arp's own note, due with the trig, never comes first."""
    d = OUT / "every-step"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    card = stage(d, src, TB, {s: None for s in range(16)}, 127)
    image = d / "image.bin"
    shutil.copy2(IMAGE, image)
    with (d / "port.log").open("w") as log:
        subprocess.run([str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
                        "--load-ms", "20000", "--sequencer", "--internal-clock", "--bank", "0", "--frames", "5000",
                        "--step", "-:poke:" + pokes_of((UP, S16, 1, 8, TMAJ), (), sym), "--watch-mem", "0x46104d0c,1"],
                       stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, check=True, timeout=1800)
    writes = re.findall(r"\[\s*([\d.]+)\] \[0x46104d0c\] <- (?:0x)?([0-9a-f]+) ", (d / "port.log").read_text())
    at = [float(t) for t, v in writes if int(v, 16) & 0x10]
    gaps = [b - a for a, b in zip(at, at[1:])]              # 16 units a frame, 5,512 a step at 120 BPM
    check("every-step: one START a step", len(at) >= 12 and min(gaps) > 5000, f"{len(at)}, {min(gaps or [0]):.0f} apart")


def f0(x, sr):
    """The fundamental by autocorrelation, 50 Hz .. 1.5 kHz; 1 for silence."""
    if len(x) < sr // 40 or np.abs(x).max() < 1e-4:
        return 1.0
    x = (x - x.mean()) * np.hanning(len(x))
    n = 1 << (len(x) * 4 - 1).bit_length()
    r = np.fft.irfft(np.abs(np.fft.rfft(x, n)) ** 2)[:len(x)]
    w = np.hanning(len(x))
    r = r / (np.fft.irfft(np.abs(np.fft.rfft(w, n)) ** 2)[:len(x)] + 1e-9)      # the window's own fall
    lo, hi = int(sr / 1500), min(int(sr / 50), len(r) // 2)
    peaks = [k for k in range(lo + 1, hi) if r[k] >= r[k - 1] and r[k] >= r[k + 1]]
    if not peaks:
        return 1.0
    top = max(r[k] for k in peaks)
    k = next(k for k in peaks if r[k] > 0.9 * top)
    a, b, c = r[k - 1], r[k], r[k + 1]
    return sr / (k + 0.5 * (a - c) / (a - 2 * b + c + 1e-30))


def main():
    src = os.environ.get("OT_PROJECT")
    if not src or not EMU.exists() or not IMAGE.exists() or not ELF.exists():
        print("[SKIP] verify_machine_arp: needs OT_PROJECT, the port (make emu-cf) and the image (make bus)")
        return 0
    sym = symbols()
    if "ar_set" not in sym:
        print("[SKIP] verify_machine_arp: the image does not carry MACHINE ARP")
        return 0
    only = set(filter(None, os.environ.get("MA_ONLY", "").split(",")))
    cases = [c for c in CASES if not only or c[0] in only]
    with ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        steps = pool.submit(every_step, src, sym) if not only or "every-step" in only else None
        runs = [pool.submit(run, name, src, machine, arp, trigs, hold, scale, sym)
                for name, machine, arp, trigs, _want, hold, *scale in cases]
    for (name, _machine, _arp, _trigs, want, *_), done in zip(cases, runs):
        x, sr = done.result()
        loud = np.nonzero(np.abs(x) > 1e-3)[0]
        check(f"{name}: sounds", len(loud) > 0)
        if not len(loud):
            continue
        t0, step = loud[0], int(0.125 * sr)
        span = lambda i, a, b: x[t0 + int((i + a) * step):t0 + int((i + b) * step)]  # noqa: E731
        if want is None:
            ps = [f0(span(i, 0.1, 0.9), sr) for i in range(6)]
            check(f"{name}: one held note", max(ps) / min(ps) < 1.02, " ".join(f"{p:.1f}" for p in ps))
            continue
        ps = [f0(span(i, 0.05, 0.45), sr) for i in range(len(want))]
        got = [12 * np.log2(p / ps[0]) + want[0] for p in ps]
        check(f"{name}: the notes, a sixteenth apart", all(abs(g - w) < 0.4 for g, w in zip(got, want)),
              " ".join(f"{g:.2f}" for g in got) + "  want " + " ".join(map(str, want)))
        level = [float(np.sqrt(np.mean(span(i, 0.05, 0.95) ** 2))) for i in range(16) if t0 + (i + 1) * step < len(x)]
        print("  levels", " ".join(f"{v:.4f}" for v in level))
    if steps:
        steps.result()
    print(f"{'FAIL' if failures else 'PASS'} verify_machine_arp" + (": " + ", ".join(failures) if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
