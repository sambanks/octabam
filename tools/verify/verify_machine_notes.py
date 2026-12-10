#!/usr/bin/env python3
"""MACHINE NOTES (modules/machine-notes) under the port: mn_on / mn_off play each machine's track from code.

For each of OCTA-303, WAVE and CX OSC, track 1 is signed with the machine (every Part of every bank), has no trig,
and AMP ATK 0, HOLD INF, a short REL; track 2 is plain FLEX. With the transport running, the port calls, as main:

    mn_kind_c(0)          -> the machine's kind (1 OCTA-303, 2 CX OSC, 3 WAVE)
    mn_kind_c(1)          -> 0: FLEX
    mn_on_c(1, 0)         -> 0: nothing played on a FLEX track
    mn_on_c(0, 0)         the first note
    mn_on_c(0, 7)         a fifth above, without a release between
    mn_off_c(0)           the release

The main output must sound the first note, then the fifth (2^(7/12) of its pitch, and on WAVE, whose raw 64 is C3,
C3 then G3), then fall silent. A last run on WAVE plays mn_on_c(0, 40): the copied pitch is clamped to TUNE's
highest raw, 88: C5.

    OT_PROJECT=<a project fixture> python3 tools/verify/verify_machine_notes.py machine-notes

Skips without OT_PROJECT or the port (make emu-cf)."""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/hw"), str(ROOT / "tools/harness")]
import ot_project as otp  # noqa: E402
from ab_fixture import prepare  # noqa: E402

OUT = pathlib.Path(os.environ.get("MN_OUT", ROOT / "out/machine-notes/port-gate")).resolve()
EMU = pathlib.Path(os.environ.get("MN_EMU", ROOT / "out/emu/ot_emu"))
IMAGE = pathlib.Path(os.environ.get("MN_IMAGE", ROOT / "out/mainos_bus.bin"))
ELF = pathlib.Path(os.environ.get("MN_RUNTIME_ELF", ROOT / "out/platform/runtime/runtime.elf"))
SR_FRAME = 16                       # samples a frame
C3 = 130.8127826502993
FIFTH = 2 ** (7 / 12)

# name, signature, kind, PLAYBACK (6 bytes), SETUP (6 bytes) or None for what the Part holds
MACHINES = (
    ("octa303", b"TB\x01", 1, (64, 127, 0, 0, 127, 0), None),
    ("cxosc", b"CX\x01", 2, (64, 25, 0, 64, 0, 0), (0, 0, 127, 64, 0, 64)),
    ("wave", b"WV\x01", 3, (64, 0, 0, 0, 0, 0), (0, 40, 1, 0, 0, 0)),
)
AMP = (0, 127, 24)                  # ATK 0, HOLD INF, REL short
ON1, ON2, OFF, END = 300, 1500, 2700, 4600   # frames after the transport start

failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")
    if not ok:
        failures.append(name)


def symbols():
    nm = shutil.which("m68k-elf-nm") or "m68k-elf-nm"
    out = subprocess.check_output([nm, str(ELF)], text=True)
    return {l.split()[-1]: int(l.split()[0], 16) for l in out.splitlines() if len(l.split()) == 3}


def fixture(src, d, sig, play, setup):
    project = prepare(src, d / "project")
    for bank in project.glob("bank*.work"):
        def mutate(data):
            for pi in range(8):
                base = otp.PART_BASE + pi * otp.PART_STRIDE + 9
                data[base + 0x22] = 1                               # T1 FLEX ...
                data[base + 0x3C:base + 0x3F] = sig                 # ... signed
                data[base + 0x30:base + 0x36] = bytes(play)
                if setup:
                    data[base + 0x1E0:base + 0x1E6] = bytes(setup)
                data[base + 0x120:base + 0x123] = bytes(AMP)
                data[base + 0x22 + 1] = 1                           # T2 FLEX, unsigned
                data[base + 0x3C + 30:base + 0x3F + 30] = bytes(3)
            for pattern in range(16):
                for track in (0, 1):
                    at = otp.trac_off(pattern, track)
                    data[at:at + 8] = bytes(8)                      # no trig
        otp._bank_write(project, int(bank.stem[4:]), mutate, guard=False)
    card = d / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(project), "OCTABAM", "RIG",
                    "--tree", str(d / "tree"), "--out", str(card)], check=True, cwd=ROOT)
    return card


def port(d, card, calls, frames, dump=None):
    image = d / "image.bin"
    shutil.copy2(IMAGE, image)
    cmd = [str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
           "--load-ms", "20000", "--sequencer", "--internal-clock", "--bank", "0", "--frames", str(frames),
           "--dsp", "--main-level", "64", "--audio-out", str(d / "audio"),
           "--at", ",".join(f"{f}:{a:#x}" + "".join(f":{x}" for x in args) for f, a, *args in calls)]
    if dump:
        cmd += ["--mem-dump", dump]
    with (d / "port.log").open("w") as log:
        log.write(" ".join(cmd) + "\n")
        log.flush()
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, check=True, timeout=900)
    log = (d / "port.log").read_text()
    assert "ILLEGAL" not in log, f"{d.name}: an illegal instruction ({d / 'port.log'})"
    returns = [(int(m[1], 16), int(m[3], 16)) for m in re.finditer(r"call\s+: (0x[0-9a-f]+)\(.*?\) at frame (\d+) -> returned, d0 (0x[0-9a-f]+|0)\b", log)]
    return log, returns


def audio(d):
    files = sorted(d.glob("audio*.wav"))
    assert files, (d.name, "no audio written")
    with wave.open(str(files[0])) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        raw = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = raw[:, :, 0] | (raw[:, :, 1] << 8) | (raw[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    return v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))], sr


def f0(x, sr):
    """The fundamental of a segment: the strongest peak 40..1200 Hz (parabolic interpolation), or a third or a half
    of it where the spectrum holds a peak there of at least a quarter of its height (a saw's or a fold's harmonics)."""
    x = (x - x.mean()) * np.hanning(len(x))
    n = 1 << int(np.ceil(np.log2(len(x) * 8)))
    spec = np.abs(np.fft.rfft(x, n))
    hz = sr / n
    lo, hi = int(40 / hz), int(1200 / hz)
    k = lo + int(np.argmax(spec[lo:hi]))
    for d in (3, 2):
        j = int(round(k / d))
        w = max(2, int(3 / hz))
        if j - w > lo:
            m = j - w + int(np.argmax(spec[j - w:j + w + 1]))
            if spec[m] >= 0.25 * spec[k]:
                k = m
                break
    a, b, c = spec[k - 1], spec[k], spec[k + 1]
    off = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) else 0.0
    return float((k + off) * hz)


def rms(x):
    return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0


def main():
    src = os.environ.get("OT_PROJECT")
    if not src or not EMU.exists() or not IMAGE.exists():
        print("SKIP verify_machine_notes: needs OT_PROJECT, the port (make emu-cf) and the image (make bus)")
        return 0
    sym = symbols()
    kind_c, on_c, off_c = sym["mn_kind_c"], sym["mn_on_c"], sym["mn_off_c"]
    for name, sig, kind, play, setup in MACHINES:
        d = OUT / name
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        card = fixture(src, d, sig, play, setup)
        calls = [(ON1 - 20, kind_c, 0), (ON1 - 15, kind_c, 1), (ON1 - 10, on_c, 1, 0),
                 (ON1, on_c, 0, 0), (ON2, on_c, 0, 7), (OFF, off_c, 0)]
        log, returns = port(d, card, calls, END)
        got = [r for _, r in returns]
        check(f"{name}: every call returned", len(got) == len(calls), f"{len(got)} of {len(calls)}")
        if len(got) == len(calls):
            check(f"{name}: mn_kind(T1) is the machine's", got[0] == kind, f"{got[0]} (want {kind})")
            check(f"{name}: mn_kind(T2 FLEX) is none", got[1] == 0, str(got[1]))
            check(f"{name}: mn_on on a FLEX track plays nothing", got[2] == 0, str(got[2]))
            check(f"{name}: mn_on / mn_off on the machine track answer 1", got[3:] == [1, 1, 1], str(got[3:]))
        x, sr = audio(d)
        loud = np.nonzero(np.abs(x) > 1e-3)[0]
        check(f"{name}: the notes sound", len(loud) > 0)
        if not len(loud):
            continue
        t0 = loud[0]
        span = lambda a, b: x[t0 + (a - ON1) * SR_FRAME:t0 + (b - ON1) * SR_FRAME]
        first = span(ON1 + 150, ON2 - 100)
        second = span(ON2 + 150, OFF - 100)
        after = span(OFF + 1200, END - 100)
        p1, p2 = f0(first, sr), f0(second, sr)
        ratio = p2 / p1 if p1 else 0
        check(f"{name}: mn_on(+7) sounds a fifth above mn_on(0)", abs(ratio / FIFTH - 1) < 0.01,
              f"{p1:.1f} Hz -> {p2:.1f} Hz, ratio {ratio:.4f} (want {FIFTH:.4f})")
        if name == "wave":
            check("wave: mn_on(0) is C3 (raw 64)", abs(p1 / C3 - 1) < 0.01, f"{p1:.1f} Hz (want {C3:.1f})")
        level = rms(second)
        check(f"{name}: mn_off releases the voice", rms(after) < level / 30,
              f"{20 * np.log10(max(rms(after), 1e-9) / max(level, 1e-9)):.1f} dB after the release")
    # the clamp: raw 64 + 40 is past TUNE's C5 (88) on WAVE
    d = OUT / "wave-clamp"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    card = fixture(src, d, MACHINES[2][1], MACHINES[2][3], MACHINES[2][4])
    port(d, card, [(ON1, on_c, 0, 40)], ON1 + 1200)
    x, sr = audio(d)
    loud = np.nonzero(np.abs(x) > 1e-3)[0]
    p = f0(x[loud[0] + 150 * SR_FRAME:loud[0] + 1000 * SR_FRAME], sr) if len(loud) else 0.0
    check("wave: mn_on(+40) plays TUNE's highest note, C5", abs(p / (4 * C3) - 1) < 0.01,
          f"{p:.1f} Hz (want {4 * C3:.1f})")
    if failures:
        print(f"FAIL verify_machine_notes: {len(failures)} check(s): {', '.join(failures)}")
        return 1
    print("PASS verify_machine_notes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
