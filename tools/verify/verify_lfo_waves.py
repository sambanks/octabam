#!/usr/bin/env python3
"""LFO WAVES in the built image under the ColdFire port: on audio and MIDI
tracks WAVE 19..30 reach their twelve handlers and stock's TRI is still
TRI, the WAVE formatter in place prints the twelve labels, and a project load keeps
a stored new value. The handlers' arithmetic itself is
verify_lfo_waves_unit's, on the unit alone.

    python3 tools/verify/verify_lfo_waves.py REMIX --project DIR

Stages the project on a card (`stage_card.py`) and boots the remix's built
image (`out/mainos_bus.bin`); two runs fork from that one load (`ot_emu
--scenario`):
  1. Handlers, sequencer on the internal clock: LFO i of the audio tracks
     (track i / 3, LFO i % 3) and of the MIDI tracks has WAVE 19 + i poked
     in its live lane for i = 0..11, LFO 12 WAVE 0 (TRI), all thirteen MULT
     4 (16X). Every 25 frames from 100 to 2100 each LFO's state is read:
     phase, output, and RND's generator words. At every reading the output
     must be what the value's waveform owes for that phase and those words
     (modules/lfo-waves/lfo_waves_ref.py), to the bit, and over the run each
     must cover more than half of its range (an LFO that stands still, or a
     poke that missed, fails here).
  2. Labels: the WAVE formatter (0x4003be4c) called with 0..31 into a zeroed
     buffer must write stock's TRI, RND and T8 for 0, 10 and 18, the twelve
     labels for 19..30, and stock's TRI for 31, past the count.
A second card holds a copy of the project with WAVE 19, 25, 30 stored for
track 1's three LFOs, audio and MIDI, in every Part of every bank:
  3. Load: after the project load both tracks' live WAVE bytes must read
     19, 25, 30 (stock's load clamps a stored WAVE to the page's count).

SKIPs without a project (OT_PROJECT / --project), without the port or the
image, and for a remix without LFO WAVES. What it cannot see: the LFO's
effect on a parameter or on the sound, the WAVE knob's icon and label as
the page draws them, a TRIG mode other than FREE, a Part the unit saved.
"""
import argparse
import os
import pathlib
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)
import gatekit  # noqa: E402
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "modules/lfo-waves"))
import lfo_waves_ref as ref  # noqa: E402
from lfo_waves_ref import FIRST, FULL, WAVES  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/lfo-waves"
IMAGE_BASE = 0x40000400
FORMATTER = 0x4003be4c
# an engine's live lanes (base, bytes per track, WAVE's and MULT's offsets) and LFO states (28 bytes each)
ENGINES = {"audio": (0x80000810, 72, 0x29, 0x3e, 0x800010e8), "MIDI": (0x46c76dc0, 68, 41, 62, 0x46c770e0)}
PART_WAVE = {"audio": 0x2f2 + 3, "MIDI": 0x4e8 + 3}     # track 1's WAVE x 3 in a Part (ot_project: the file is + 9)
STOCK_LABELS = {0: "TRI", 10: "RND", 18: "T8"}
STORED = (19, 25, 30)
FRAMES = range(100, 2101, 25)
LFOS = len(WAVES) + 1                                   # the twelve and TRI

GATE = gatekit.Gate()
check = GATE.check


def zero_buffer(image):
    """16 zero bytes in the image's free ROM run for the formatter to write into."""
    raw = image.read_bytes()
    for at in range(0x400d4600, 0x400e0000, 16):
        if raw[at - IMAGE_BASE:at - IMAGE_BASE + 16] == bytes(16):
            return at
    sys.exit(f"verify_lfo_waves: no 16 zero bytes in {image} for the formatter's output")


def stage(project, name):
    card = OUT / f"{name}.img"
    r = subprocess.run([str(PY if PY.is_file() else sys.executable), str(ROOT / "tools/emu/ot_emu/stage_card.py"),
                        str(project), "OCTABAM", "WAVES", "--tree", str(OUT / "tree"), "--out", str(card)],
                       cwd=ROOT, capture_output=True, text=True)
    shutil.rmtree(OUT / "tree", ignore_errors=True)
    if r.returncode:
        sys.exit(f"verify_lfo_waves: stage_card failed:\n{r.stdout[-1000:]}{r.stderr[-1000:]}")
    return card


def stored_project(project):
    """A copy of the project with STORED as track 1's WAVEs, audio and MIDI, in every Part of every bank."""
    import ot_project as P
    dest = OUT / "stored"
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(project, dest)

    def mut(data):
        for p in range(P.NPARTS_ALL):
            for at in PART_WAVE.values():
                off = P.PART_BASE + p * P.PART_STRIDE + 9 + at
                data[off:off + 3] = bytes(STORED)
    for bank in sorted(dest.glob("bank*.work")):
        P._bank_write(dest, int(bank.name[4:6]), mut, guard=False)
    return dest


def handler_run():
    """The scenario's arguments: the thirteen LFOs set on both engines, every state at each of FRAMES."""
    steps = []
    for name, (lane, stride, wave, mult, state) in ENGINES.items():
        for i in range(LFOS):
            at = lane + stride * (i // 3) + i % 3
            steps += [f"--step -:poke:{at + wave:#x}={FIRST + i if i < len(WAVES) else 0}", f"--step -:poke:{at + mult:#x}=4"]
        steps += [f"--step {f}:dump:{state:#x},{28 * LFOS}={OUT / f'{name}.{f}'}" for f in FRAMES]
    return f"{OUT / 'handlers.log'} --sequencer --internal-clock --frames {FRAMES[-1] + 10} " + " ".join(steps)


def signed(v):
    return v - (1 << 32) if v & 0x80000000 else v


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "lfo-waves"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--image", default=str(ROOT / "out/mainos_bus.bin"))
    a = ap.parse_args()
    if "LFO WAVES" not in registry.remix(a.remix).modules:
        GATE.na("verify_lfo_waves", f"{a.remix} carries no LFO WAVES")
        return 0
    if not a.project:
        GATE.skip("verify_lfo_waves", "no project (OT_PROJECT=<dir> or --project)")
        return 0
    image = pathlib.Path(a.image)
    if not EMU.is_file() or not image.is_file():
        GATE.skip("verify_lfo_waves", f"needs the port ({EMU.relative_to(ROOT)}, make emu-cf) and {image}")
        return 0
    project = pathlib.Path(a.project).expanduser()
    if not (project / "project.work").is_file():
        sys.exit(f"verify_lfo_waves: {project} is not a project")

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.[0-9]*"):
        old.unlink()

    def emu(card, *args):
        return subprocess.run([str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM",
                               "--project", "WAVES", "--load-ms", "20000", *args],
                              cwd=ROOT, capture_output=True, text=True, timeout=900)

    buf = zero_buffer(image)
    values = range(FIRST + len(WAVES) + 1)
    labels = " ".join(f"--step -:call:{FORMATTER:#x},{buf:#x},{v} --step -:dump:{buf:#x},8={OUT / f'label.{v}'}" for v in values)
    emu(stage(project, "card"), "--scenario", handler_run(),
        "--scenario", f"{OUT / 'label.log'} --sequencer --internal-clock --frames 5 {labels}")

    for engine in ENGINES:
        files = [OUT / f"{engine}.{f}" for f in FRAMES]
        if not all(p.is_file() for p in files):
            check(f"{engine} LFOs: the state dumps", False, "the run wrote none")
            continue
        dumps = [p.read_bytes() for p in files]
        for i, name in enumerate(WAVES + ("TRI",)):
            # a state: phase, output, the value in use, RND's step, the generator's last word and the one before
            rows = [struct.unpack_from(">6I", d, 28 * i) for d in dumps]
            rows = [(p, signed(out), ref.owed(name, p, last, before)) for p, out, _used, _step, last, before in rows]
            wrong = [(f, p, out, want) for f, (p, out, want) in zip(FRAMES, rows) if out != want]
            what = "stock's" if name == "TRI" else f"WAVE {FIRST + i}"
            check(f"{engine} {name} ({what}) is its waveform at {len(rows)} readings", not wrong,
                  "; ".join(f"frame {f}: phase {p:#x} gives {out:#x}, want {w:#x}" for f, p, out, w in wrong[:3]))
            outs = [out for _p, out, _w in rows]
            low, span = {1: (0, FULL), -1: (-FULL, FULL), 0: (-FULL, 2 * FULL)}[ref.side(name) if name != "TRI" else 0]
            check(f"{engine} {name} moves over its range", max(outs) - min(outs) > span // 2,
                  f"{min(outs):#x}..{max(outs):#x} of {low:#x}..{low + span:#x}")

    for v in values:
        out = OUT / f"label.{v}"
        got = out.read_bytes().split(b"\0")[0].decode("latin1") if out.is_file() else None
        if FIRST <= v < FIRST + len(WAVES):
            check(f"the formatter prints WAVE {v}", got == WAVES[v - FIRST], f"{got!r}, want {WAVES[v - FIRST]!r}")
        elif v in STOCK_LABELS or v == values[-1]:
            label = STOCK_LABELS.get(v, STOCK_LABELS[0])
            check(f"the formatter prints WAVE {v} as stock does", got == label, f"{got!r}, want {label!r}")

    frame = FRAMES[0]
    dumps = {name: OUT / f"stored_{name}.{frame}" for name in ENGINES}
    emu(stage(stored_project(project), "stored_card"), "--sequencer", "--internal-clock", "--frames", str(frame + 10),
        *(arg for name, (lane, stride, wave, mult, state) in ENGINES.items()
          for arg in ("--step", f"{frame}:dump:{lane + wave:#x},3={dumps[name]}")))
    for name, path in dumps.items():
        got = tuple(path.read_bytes()) if path.is_file() else None
        check(f"a project load keeps {name} track 1's stored WAVEs", got == STORED, f"{got}, stored {STORED}")
    shutil.rmtree(OUT / "stored", ignore_errors=True)
    print(f"verify_lfo_waves: {len(GATE.fails)} failed of {GATE.checks} checks")
    return GATE.exit_code()


if __name__ == "__main__":
    sys.exit(main())
