#!/usr/bin/env python3
"""A project where FLEX voices play on every step, for a load measurement (CF CALIB FLEX, LOAD METER).

    python3 tools/hw/cf_flex_fixture.py SRC OUT [--tracks 8] [--samples-from PROJECT] [--same-sample]
    python3 tools/hw/ot_card.py load OUT/project --name CALF

SRC is a fresh project for the image under test (tools/hw/ot_fresh.py --remix <remix>: a project another image
saved can stall the sequencer, docs/contributing/TRAPS.md#trap-part-layout). Tracks 1..N become FLEX, track t on
slot t, in every part of every bank, with a trig on all 16 steps of every pattern, so whichever bank the unit
is on plays, and MIDI transport receive is on. Each slot gets what the unit needs to play it
(ot_sampleslot.add_flex_sample: the [SAMPLE] block, the markers.work trim record, the file in the project's
folder, the .strd twins); without the trim record a FLEX voice starts and sounds nothing. The samples are ours
(scripts/make_test_audio.py), or with --samples-from the FLEX files of another project, in turn.
Written by Claude (Anthropic).
"""
import argparse
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/hw"))
sys.path.insert(0, str(ROOT / "tools/verify"))
import toolpath  # noqa: E402,F401
import ot_project as op  # noqa: E402
import ot_sampleslot as ss  # noqa: E402

SOUNDS = ("pad", "bass", "melody", "loop")

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--tracks", type=int, default=8)
    ap.add_argument("--same-sample", action="store_true", help="every track plays the first sample (shared cache lines)")
    ap.add_argument("--samples-from", default="", help="a project whose FLEX samples play on the unit")
    a = ap.parse_args()
    n = a.tracks
    src, out = pathlib.Path(a.src), pathlib.Path(a.out)
    proj = out / "project"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(src, proj)
    wavs = []
    if a.samples_from:
        donor = pathlib.Path(a.samples_from)
        raw = (donor / "project.work").read_bytes()
        paths = [m.decode("latin1") for m in re.findall(rb"TYPE=FLEX\r?\nSLOT=\d+\r?\nPATH=([^\r\n/]+)\r?\n", raw)]
        paths = [x for x in paths if (donor / x).is_file()]
        if not paths:
            sys.exit(f"{donor}/project.work has no FLEX sample inside its folder")
        wavs = [donor / paths[(t - 1) % len(paths)] for t in range(1, n + 1)]
    else:
        subprocess.run([sys.executable, str(ROOT / "scripts/make_test_audio.py"), *SOUNDS], check=True, cwd=ROOT,
                       capture_output=True)
        (out / "AUDIO").mkdir()
        for t in range(1, n + 1):
            w = out / "AUDIO" / f"s{t}.wav"
            shutil.copy(ROOT / "out/test_audio" / f"{SOUNDS[(t - 1) % len(SOUNDS)]}.wav", w)
            wavs.append(w)
    if a.same_sample:
        wavs = [wavs[0]] * n
    for t in range(1, n + 1):
        # the [SAMPLE] block, the markers.work trim record and the machine + slot in every part of every bank
        ss.add_flex_sample(proj, wavs[t - 1], track=t, slot=t, transport_receive=True)

    def trigs(data):
        for pat in range(16):
            for t in range(n):
                off = op.trac_off(pat, t)
                data[off + 6] = 0xff        # steps 9-16
                data[off + 7] = 0xff        # steps 1-8
    for bank in range(1, 17):
        op._bank_write(proj, bank, trigs, guard=False)
    op.write_stored(proj)
    print(f"{proj}: FLEX on T1-T{n}, every step of every pattern; MIDI transport receive on")


if __name__ == "__main__":
    main()
