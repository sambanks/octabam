#!/usr/bin/env python3
"""A project where FLEX voices play on every step, for a load measurement (CF CALIB FLEX, LOAD METER).

    python3 tools/hw/cf_flex_fixture.py SRC OUT [--tracks 8] [--samples-from PROJECT]
    python3 tools/hw/ot_card.py load OUT/project --name CALF --audio OUT/AUDIO

SRC is a fresh project for the image under test (tools/hw/ot_fresh.py --remix <remix>: a project another image
saved can stall the sequencer, docs/contributing/TRAPS.md#trap-part-layout). Tracks 1..N become FLEX, track t on
slot t, in every part of every bank, with a trig on all 16 steps of every pattern, so whichever bank the unit
is on plays. The samples are ours (scripts/make_test_audio.py), written to OUT/AUDIO as s1.wav..sN.wav for the
set's AUDIO folder (`ot_card.py load --audio`). With --samples-from, the FLEX slots and the files of a project
known to play on the unit are used instead: its [SAMPLE] FLEX blocks, renumbered 1..N in turn, and the files
they name inside its own folder, copied beside ours. Other tracks are left as SRC has them.
Written by Claude (Anthropic).
"""
import argparse
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/hw"))
sys.path.insert(0, str(ROOT / "tools/verify"))
import toolpath  # noqa: E402,F401
import ot_project as op  # noqa: E402
import stems_fixture as sf  # noqa: E402

SOUNDS = ("pad", "bass", "melody", "loop")
FLEX = 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--tracks", type=int, default=8)
    ap.add_argument("--samples-from", default="", help="a project whose FLEX samples play on the unit")
    a = ap.parse_args()
    n = a.tracks
    src, out = pathlib.Path(a.src), pathlib.Path(a.out)
    proj = out / "project"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(src, proj)
    for bank in range(1, 17):
        def mut(data):
            for part in range(1, op.NPARTS_ALL + 1):
                base = op.PART_BASE + (part - 1) * op.PART_STRIDE
                for t in range(1, n + 1):
                    data[base + op.MTYPE_OFF + (t - 1)] = FLEX
                    data[base + 0x2d3 + (t - 1) * 5 + op.SLOT_KIND["flex"]] = t - 1
            for pat in range(16):
                for t in range(n):
                    off = op.trac_off(pat, t)
                    data[off + 6] = 0xff        # steps 9-16
                    data[off + 7] = 0xff        # steps 1-8
        op._bank_write(proj, bank, mut, guard=False)
    if a.samples_from:
        donor = pathlib.Path(a.samples_from)
        raw = (donor / "project.work").read_bytes()
        blocks = [b"[SAMPLE]" + x.split(b"[/SAMPLE]")[0] + b"[/SAMPLE]\r\n" for x in raw.split(b"[SAMPLE]")[1:]]
        flex = [b for b in blocks if b"TYPE=FLEX" in b and b"PATH=" in b and b"PATH=\r\n" not in b]
        if not flex:
            sys.exit(f"{donor}/project.work has no FLEX sample")
        entry = b""
        for t in range(1, n + 1):
            b = flex[(t - 1) % len(flex)]
            head, _, rest = b.partition(b"SLOT=")
            entry += head + f"SLOT={t:03d}".encode() + rest[3:] + b"\r\n"
            path = b.split(b"PATH=")[1].split(b"\r\n")[0].decode("latin1")
            if "/" not in path:
                shutil.copy(donor / path, proj / path)
        pw = proj / "project.work"
        old = pw.read_bytes()
        idx = old.find(b"[SAMPLE]")
        idx = len(old) if idx < 0 else idx
        pw.write_bytes(old[:idx] + entry + old[idx:])
        print(f"{proj}: FLEX on T1-T{n}, every step; samples from {donor} ({len(flex)} FLEX slots)")
        return
    for t in reversed(range(1, n + 1)):
        sf._add_sample_slot(proj / "project.work", t, f"s{t}")
    subprocess.run([sys.executable, str(ROOT / "scripts/make_test_audio.py"), *SOUNDS], check=True, cwd=ROOT,
                   capture_output=True)
    (out / "AUDIO").mkdir()
    for t in range(1, n + 1):
        shutil.copy(ROOT / "out/test_audio" / f"{SOUNDS[(t - 1) % len(SOUNDS)]}.wav", out / "AUDIO" / f"s{t}.wav")
    print(f"{proj}: FLEX on T1-T{n}, every step; samples in {out / 'AUDIO'}")


if __name__ == "__main__":
    main()
