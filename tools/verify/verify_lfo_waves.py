#!/usr/bin/env python3
"""LFO WAVES in a built image, under the ColdFire port.

    python3 tools/verify/verify_lfo_waves.py REMIX --project DIR

Stages the project on a card (`stage_card.py`) and boots the remix's built
image (`out/mainos_bus.bin`) with the sequencer on the internal clock:
  1. The engine: track 1's LFO 1 is given WAVE 0 (stock TRI), then each of
     19..30 in turn, in its live lane (0x80000810 + 0x29), with DEP 1 at
     127 (lane byte 9) so LFO REST does not rest it. Before each read the
     LFO's phase is moved on a sixth of a cycle, so the reads cover one. At frames after each
     change the LFO's state record (0x800010e8: the phase at +0, the
     handler's value at +4) must hold the model's value for that phase
     (`verify_lfo_waves_unit.Model`; stock TRI for 0); the random three
     must stay in range and on their side, and change.
  2. The labels: the WAVE formatter (0x4003be4c) called with 0, 18 and
     19..30 into a zeroed buffer must write TRI, T8 and the twelve names.
  3. The icons: the widget's two icon-table references (0x400469ec,
     0x40046a56) must name one table whose first 19 entries are stock's
     and whose last 12 are twelve records of width 17 and height 9.
SKIPs without a project (OT_PROJECT / --project), without the port or the
image, and for a remix without LFO WAVES. What it cannot see: the MIDI
engine (the staged project plays no MIDI track), the page as drawn and the
LFO as heard.
"""
import argparse
import os
import pathlib
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402
from verify_lfo_waves_unit import FULL, WAVES, Model, s32  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/lfo-waves"
STOCK = ROOT / "out/raw/section_3_MAIN_OS.bin"
IMAGE_BASE = 0x40000400
LANE = 0x80000810
LANE_WAVE, LANE_DEP = LANE + 0x29, LANE + 9
RECORD = 0x800010E8
FORMATTER = 0x4003BE4C
ICON_REFS, ICONS = (0x400469EC, 0x40046A56), 0x400BDF36
FIRST, SPAN = 100, 130       # frames before the first change, frames per waveform
READS = (20, 41, 62, 83, 104, 125)
FAILS = 0


def check(name, ok, detail=""):
    global FAILS
    FAILS += not ok
    print(f"  [{'PASS' if ok else 'FAIL'}] lfo-waves: {name}" + (f": {detail}" if detail else ""))


def tri(p):
    """Stock TRI (0x4000385c)."""
    if p <= 0x1FFFFF:
        return s32(p << 2)
    if p > 0x5FFFFF:
        return s32((p << 2) + 0xFE000000)
    return s32((0x400000 - p) << 2)


def zero_buffer(raw):
    for at in range(0x400d4600, 0x400e0000, 16):
        if raw[at - IMAGE_BASE:at - IMAGE_BASE + 16] == bytes(16):
            return at
    sys.exit("verify_lfo_waves: no 16 zero bytes in the image for the formatter's output")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "lfo-waves"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--image", default=str(ROOT / "out/mainos_bus.bin"))
    a = ap.parse_args()
    if "LFO WAVES" not in registry.remix(a.remix).modules:
        print(f"  [ -- ] verify_lfo_waves: {a.remix} carries no LFO WAVES")
        return 0
    if not a.project:
        print("  [SKIP] verify_lfo_waves: no project (OT_PROJECT=<dir> or --project)")
        return 0
    image = pathlib.Path(a.image)
    if not EMU.is_file() or not image.is_file():
        print(f"  [SKIP] verify_lfo_waves: needs the port ({EMU.relative_to(ROOT)}, make emu-cf) and {image}")
        return 0
    project = pathlib.Path(a.project).expanduser()
    if not (project / "project.work").is_file():
        sys.exit(f"verify_lfo_waves: {project} is not a project")

    OUT.mkdir(parents=True, exist_ok=True)
    card = OUT / "card.img"
    r = subprocess.run([str(PY if PY.is_file() else sys.executable), str(ROOT / "tools/emu/ot_emu/stage_card.py"),
                        str(project), "OCTABAM", "WAVES", "--tree", str(OUT / "tree"), "--out", str(card)],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"verify_lfo_waves: stage_card failed:\n{r.stdout[-1000:]}{r.stderr[-1000:]}")

    def emu(*args):
        return subprocess.run([str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM",
                               "--project", "WAVES", "--load-ms", "20000", "--sequencer", "--internal-clock", *args],
                              cwd=ROOT, capture_output=True, text=True, timeout=900)

    # 1. the engine
    values = (0,) + tuple(range(19, 31))
    steps = ["--step", f"-:poke:{LANE_DEP:#x}=127"]
    dumps = {}
    for k, wave in enumerate(values):
        at = FIRST + SPAN * k
        for f in (at, at + 10):   # again after a trig may have reloaded the lane
            steps += ["--step", f"{f}:poke:{LANE_WAVE:#x}={wave};{LANE_DEP:#x}=127"]
        for i, d in enumerate(READS):
            # the LFO takes thousands of frames a cycle: move its phase on to a sixth of the cycle further
            phase = (0x800000 * i) // len(READS) + 0x1234
            steps += ["--step", f"{at + d - 1}:poke:" + ";".join(
                f"{RECORD + j:#x}={b}" for j, b in enumerate(phase.to_bytes(4, "big")))]
            out = OUT / f"rec{wave}.{d}"
            out.unlink(missing_ok=True)
            dumps[(wave, d)] = out
            steps += ["--step", f"{at + d}:dump:{RECORD:#x},8={out}"]
    emu("--frames", str(FIRST + SPAN * len(values) + 10), *steps)
    model = Model()
    for wave in values:
        name = "TRI" if wave == 0 else WAVES[wave - 19]
        reads = [struct.unpack(">Ii", dumps[(wave, d)].read_bytes()) for d in READS if dumps[(wave, d)].is_file()]
        if len(reads) != len(READS):
            check(f"WAVE {wave} ({name}): the record dumps", False, f"{len(reads)} of {len(READS)} written")
            continue
        got = [v for _, v in reads]
        if name in ("SRND", "+RND", "-RND"):
            side = all(v >= 0 for v in got) if name[0] == "+" else all(v <= 0 for v in got) if name[0] == "-" else True
            ok = all(-FULL <= v <= FULL for v in got) and side and len(set(got)) > 1
            check(f"WAVE {wave} ({name}): in range, on its side, moving", ok, " ".join(f"{v:#x}" for v in got))
            continue
        want = [tri(p) if wave == 0 else model.value(name, {}, p) for p, _ in reads]
        check(f"WAVE {wave} ({name}): the handler's value at {len(reads)} frames", got == want and len(set(got)) > 1,
              "" if got == want else " ".join(f"{p:#x}:{v:#x}/{w:#x}" for (p, v), w in zip(reads, want)))

    # 2. the labels
    raw = image.read_bytes()
    buf = zero_buffer(raw)
    steps = []
    labels = {0: "TRI", 18: "T8", **{19 + i: w for i, w in enumerate(WAVES)}}
    for v in labels:
        out = OUT / f"label{v}"
        out.unlink(missing_ok=True)
        steps += ["--step", f"-:call:{FORMATTER:#x},{buf:#x},{v}", "--step", f"-:dump:{buf:#x},8={out}"]

    # 3. the icons: the widget's two `lea`s name the unit's table, in the runtime
    table = {struct.unpack(">I", raw[ref - IMAGE_BASE:ref - IMAGE_BASE + 4])[0] for ref in ICON_REFS}
    check("both icon references name one table", len(table) == 1, " ".join(f"{t:#x}" for t in table))
    table = table.pop()
    icon_table = OUT / "icons"
    icon_table.unlink(missing_ok=True)
    steps += ["--step", f"-:dump:{table:#x},124={icon_table}"]
    emu("--frames", "5", *steps)
    for v, want in labels.items():
        out = OUT / f"label{v}"
        got = out.read_bytes().split(b"\0")[0].decode("latin1") if out.is_file() else None
        check(f"the formatter prints WAVE {v}", got == want, f"{got!r}, want {want!r}")
    entries = struct.unpack(">31I", icon_table.read_bytes()) if icon_table.is_file() else (0,) * 31
    stock = STOCK.read_bytes() if STOCK.is_file() else None
    if stock:
        check("icon entries 0..18 are stock's", entries[:19] == struct.unpack(
            ">19I", stock[ICONS - IMAGE_BASE:ICONS - IMAGE_BASE + 76]))
    steps = []
    for i, e in enumerate(entries[19:]):
        rec = OUT / f"icon{i}"
        rec.unlink(missing_ok=True)
        steps += ["--step", f"-:dump:{e:#x},20={rec}"]
    emu("--frames", "2", *steps)
    shapes = []
    for i in range(12):
        out = OUT / f"icon{i}"
        rec = struct.unpack(">5I", out.read_bytes()) if out.is_file() else None
        ok = rec is not None and rec[:3] == (17, 9, 1)
        shapes.append(rec and rec[3])
        check(f"icon {19 + i} ({WAVES[i]}): a 17 x 9 record", ok, "" if ok else f"{rec}")
    check("the twelve icons are twelve bitmaps", len(set(shapes)) == 12)
    shutil.rmtree(OUT / "tree", ignore_errors=True)
    print(f"verify_lfo_waves: {FAILS} failed checks")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
