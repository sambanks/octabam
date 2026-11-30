#!/usr/bin/env python3
"""LFO PHASE SMOOTH heard: under the ColdFire port with both DSP cores running,
PHS moves an LFO's sweep of a rendered tone's pitch earlier by that share of
its cycle, and SMT turns a square's jumps into glides of SMT's length.

    python3 tools/verify/verify_lfo_phase_smooth_audio.py [REMIX] --project DIR [--always] [--image FILE]

RUNS ONLY WHEN THE MODULE IS MODIFIED: unless a path under
modules/lfo-phase-smooth/ or this script differs from the merge-base with
origin/main (BASE=<ref> for another base), it reports N/A and exits 0.
`--always` runs it regardless. It renders about half a minute of audio over
eight boots.

Builds the remix into its own scratch image (or takes `--image`). Each case
is a copy of the project with one sample on T1 (verify_repitch's fixture: a
looping 440 Hz sine, FLEX, timestretch off) and LFO 1 on T1's PTCH at DEP
32, SPD 32, 16X (a cycle of 0.5 s at 120 BPM); PHS or SMT is poked into the
unit's table for that LFO in the bank's four Parts after the load (the page
that sets them is verify_lfo_phase_smooth's). The port plays it with
`--dsp`; the tone's pitch is read cycle by cycle from its zero crossings
and turned into PTCH knob steps from the unmodulated tone.
  1. The instrument: with DEP 0 the tone is 440 Hz and stays there; with
     PTCH 32 steps up it gives the size of a knob step (0.2 semitones).
  2. PHS on TRI: at PHS 32 and 64 the pitch is what it was at PHS 0 a
     quarter and a half of a cycle later, within 1.5 steps for 97 % of the
     tone's cycles. The control: it is not what it was at the same moment.
  3. SMT on SQR: at SMT 0 the pitch jumps between -32 and +32 steps. At SMT
     56 and 64 each jump becomes a glide that has covered 63 % of its way
     after 2^(SMT / 8) passes of the engine (46 ms and 93 ms), within 15 %.
The tone's cycles at a bar line are left out: the pattern's trig restarts
the sample there, which is a jump in phase and reads as a jump in pitch.

SKIPs without a project (OT_PROJECT / --project), the port or the m68k
toolchain. What it cannot see: a destination other than PTCH, a TRIG mode
other than FREE, the MIDI tracks (verify_lfo_phase_smooth reads what they
play).
"""
import argparse
import bisect
import concurrent.futures
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)
import gatekit  # noqa: E402
import ot_project as otp  # noqa: E402
import verify_repitch as fixture  # noqa: E402
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
OUT = ROOT / "out/lfo-phase-smooth-audio"
OWN = ("modules/lfo-phase-smooth", "tools/verify/verify_lfo_phase_smooth_audio.py")   # what "the module is modified" means
SR, FPS = 44100, 44100 / 16
BAR = 2.0                                   # seconds a bar at 120 BPM: the pattern's trig restarts the sample there
DEP, SPD, CYCLE = 32, 32, 0.5               # the LFO's depth and SPD, and the seconds its cycle takes at 16X
P1, PM, MT = 0x123, 0x2fb, 0x313            # in a bank file's Part: T1's SPDx3 DEPx3 / PMTRx3 WAVEx3 / MULTx3 TRIGx3
TRI, SQR = 0, 4
# case: (WAVE, depth, PTCH, PHS, SMT)
CASES = {
    "flat": (TRI, 0, 64, 0, 0), "flat +32": (TRI, 0, 96, 0, 0),
    "PHS 0": (TRI, DEP, 64, 0, 0), "PHS 32": (TRI, DEP, 64, 32, 0), "PHS 64": (TRI, DEP, 64, 64, 0),
    "SMT 0": (SQR, DEP, 64, 0, 0), "SMT 56": (SQR, DEP, 64, 0, 56), "SMT 64": (SQR, DEP, 64, 0, 64),
}
SECONDS = 3.4

GATE = gatekit.Gate()
check = GATE.check


def modified():
    """Whether anything of OWN differs from the merge-base with BASE. True when git cannot tell."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    base = git("merge-base", os.environ.get("BASE", "origin/main"), "HEAD")
    if base.returncode:
        return True
    return bool(git("diff", "--name-only", base.stdout.strip(), "--", *OWN).stdout.split()
                or git("ls-files", "--others", "--exclude-standard", "--", *OWN).stdout.split())


def build_image(remix):
    env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1"); env.setdefault("BUILD", "0")
    r = subprocess.run([sys.executable, str(ROOT / "tools/build/build_bus.py")], env=env, capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        sys.exit(f"verify_lfo_phase_smooth_audio: building {remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")
    shutil.copy2(ROOT / "out/mainos_bus.bin", OUT / "image.bin")
    return OUT / "image.bin"


def render(case, project, image, parts):
    """One case's project, card and port run -> the loudest channel from the transport start, or None."""
    wave, depth, ptch, phs, smt = CASES[case]
    work = OUT / case.lower().replace("+", "u").replace(" ", "_")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    tone = OUT / "tone440.wav"
    fixture.build_project(project, work / "project", 0, 2, 120.0, ptch, 127, "flex")

    def mut(data):
        for p in range(otp.NPARTS_ALL):
            base = otp.PART_BASE + p * otp.PART_STRIDE
            data[base + P1:base + P1 + 6] = bytes([SPD, 0, 0, depth, 0, 0])
            data[base + PM:base + PM + 6] = bytes([0, 0, 0, wave, 0, 0])     # LFO 1 -> PTCH
            data[base + MT:base + MT + 6] = bytes([4, 0, 0, 0, 0, 0])        # 16X, TRIG FREE
    otp._bank_write(work / "project", 1, mut, guard=False)
    card = work / "card.img"
    fixture.stage(work / "project", card, tone)
    shutil.rmtree(work / "tree", ignore_errors=True)
    # T1's LFO 1 in each Part of bank 1: PHS is the Part's first byte, SMT its 25th (96 bytes a Part)
    pokes = [arg for part in range(4) for at, v in ((0, phs), (24, smt)) if v
             for arg in ("--step", f"-:poke:{parts + 96 * part + at:#x}={v}")]
    log = work / "port.txt"
    with open(log, "w") as f:
        subprocess.run([str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
                        "--sequencer", "--internal-clock", "--frames", str(int((SECONDS + 0.4) * FPS)), "--load-ms", "90000",
                        "--dsp", "--main-level", "64", "--audio-out", str(work / "port"), *pokes],
                       cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    card.unlink(missing_ok=True)
    text, best = log.read_text(errors="replace"), None
    for core in (0, 1):
        m = re.search(rf"port_core{core}\.wav, .*?transport start at frame (\d+)", text)
        if not m or not (work / f"port_core{core}.wav").is_file():
            continue
        for x in fixture.read_wav24(work / f"port_core{core}.wav"):
            x = x[int(m.group(1)):]
            energy = sum(v * v for v in x[SR // 4:SR // 2])
            if best is None or energy > best[0]:
                best = (energy, x)
    return best[1] if best and best[0] else None


def pitch_track(x):
    """[(seconds, Hz)] for each cycle of the tone, from its rising zero crossings, bar lines left out."""
    zs = []
    for i in range(int(0.35 * SR) + 1, len(x)):
        a, b = x[i - 1], x[i]
        if a <= 0 < b:
            zs.append(i - 1 + (-a) / (b - a))
    track = [((a + b) / 2 / SR, SR / (b - a)) for a, b in zip(zs, zs[1:])]
    return [(t, f) for t, f in track if abs((t + BAR / 2) % BAR - BAR / 2) > 0.012]


def at(ts, ks, t):
    """The pitch at time t, between the two readings round it; None outside the readings or across a bar line."""
    i = bisect.bisect_right(ts, t)
    if not 0 < i < len(ts) or ts[i] - ts[i - 1] > 0.01:
        return None
    return ks[i - 1] + (ks[i] - ks[i - 1]) * (t - ts[i - 1]) / (ts[i] - ts[i - 1])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "lfo-phase-smooth"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--image", default="", help="a built image of the remix instead of building it (its runtime map must be out/platform's)")
    ap.add_argument("--always", action="store_true", help="run even when the module is not modified")
    a = ap.parse_args()
    if "LFO PHASE SMOOTH" not in registry.remix(a.remix).modules:
        GATE.na("verify_lfo_phase_smooth_audio", f"{a.remix} carries no LFO PHASE SMOOTH")
        return 0
    if not a.always and not modified():
        GATE.na("verify_lfo_phase_smooth_audio", f"{OWN[0]} is as on {os.environ.get('BASE', 'origin/main')}: the render runs when the module changes (--always)")
        return 0
    if not a.project:
        GATE.skip("verify_lfo_phase_smooth_audio", "no project (OT_PROJECT=<dir> or --project)")
        return 0
    if not EMU.is_file() or not shutil.which("m68k-elf-as"):
        GATE.skip("verify_lfo_phase_smooth_audio", f"needs the port ({EMU.relative_to(ROOT)}, make emu-cf) and the m68k toolchain")
        return 0
    project = pathlib.Path(a.project).expanduser()
    if not (project / "project.work").is_file():
        sys.exit(f"verify_lfo_phase_smooth_audio: {project} is not a project")

    OUT.mkdir(parents=True, exist_ok=True)
    image = pathlib.Path(a.image).resolve() if a.image else build_image(a.remix)
    parts = gatekit.runtime_symbol("lp_parts", "verify_lfo_phase_smooth_audio")
    fixture.make_loop(OUT / "tone440.wav")
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        audio = dict(zip(CASES, pool.map(lambda c: render(c, project, image, parts), CASES)))
    silent = [c for c, x in audio.items() if x is None]
    if not check(f"all {len(CASES)} cases rendered a tone", not silent, f"none from {', '.join(silent)} -- {OUT}" if silent else ""):
        return GATE.exit_code()

    flat = [f for _t, f in pitch_track(audio["flat"])]
    f0 = sorted(flat)[len(flat) // 2]
    up = sorted(f for _t, f in pitch_track(audio["flat +32"]))
    step = 12 * math.log2(up[len(up) // 2] / f0) / 32                         # semitones a PTCH knob step
    check("the tone alone is 440 Hz and steady", abs(f0 - 440) < 0.5 and max(flat) - min(flat) < 0.1,
          f"{f0:.2f} Hz, {min(flat):.2f}..{max(flat):.2f} over {len(flat)} cycles")
    if not check("PTCH 32 steps up raises it by 0.2 semitones a step", abs(step - 0.2) < 0.01, f"{step:.4f}"):
        return GATE.exit_code()

    def steps(case):
        track = pitch_track(audio[case])
        return [t for t, _f in track], [12 * math.log2(f / f0) / step for _t, f in track]

    ts0, ks0 = steps("PHS 0")
    check("TRI at PHS 0 sweeps the pitch -32 to +32 steps", abs(min(ks0) + DEP) <= 1 and abs(max(ks0) - DEP) <= 1, f"{min(ks0):+.1f} .. {max(ks0):+.1f}")
    for phs in (32, 64):
        ts, ks = steps(f"PHS {phs}")
        ahead = [(k, at(ts0, ks0, t + CYCLE * phs / 128), at(ts0, ks0, t)) for t, k in zip(ts, ks)]
        ahead = [(k, a, b) for k, a, b in ahead if a is not None and b is not None]
        moved = sum(abs(k - a) <= 1.5 for k, a, _b in ahead) / len(ahead)
        same = sum(abs(k - b) <= 1.5 for k, _a, b in ahead) / len(ahead)
        check(f"at PHS {phs} the pitch is what PHS 0's is {phs}/128 of a cycle later", moved >= 0.97, f"{100 * moved:.1f} % of {len(ahead)} cycles within 1.5 steps")
        check(f"control: at PHS {phs} it is not what PHS 0's is at the same moment", same < 0.5, f"{100 * same:.1f} % within 1.5 steps")

    ts0, ks0 = steps("SMT 0")
    edges = [(ts0[i - 1] + ts0[i]) / 2 for i in range(1, len(ks0)) if (ks0[i - 1] > 0) != (ks0[i] > 0) and ts0[i] - ts0[i - 1] < 0.01]
    jump = max(abs(b - a) for a, b in zip(ks0, ks0[1:]))
    check("SQR at SMT 0 jumps the pitch between -32 and +32 steps", abs(min(ks0) + DEP) <= 1 and abs(max(ks0) - DEP) <= 1 and jump > DEP and len(edges) >= 4,
          f"{min(ks0):+.1f} .. {max(ks0):+.1f}, largest move {jump:.1f}, {len(edges)} jumps")
    for smt in (56, 64):
        ts, ks = steps(f"SMT {smt}")
        tau = 2 ** (smt / 8) / FPS                                           # seconds
        covered = []
        for e in edges:
            before, after, target = at(ts, ks, e - 0.004), at(ts, ks, e + tau), at(ts0, ks0, e + 0.02)
            if None not in (before, after, target) and abs(target - before) > DEP / 2:
                covered.append((after - before) / (target - before))
        mean = sum(covered) / len(covered) if covered else 0
        glide = max(abs(b - a) for (ta, a), (tb, b) in zip(zip(ts, ks), zip(ts[1:], ks[1:])) if tb - ta < 0.01)
        check(f"at SMT {smt} a jump is a glide: no move over 8 steps between two cycles of the tone", glide <= 8, f"largest move {glide:.1f} steps")
        check(f"at SMT {smt} the glide has covered 63 % of its way after {1000 * tau:.0f} ms", bool(covered) and abs(mean / 0.632 - 1) <= 0.15,
              f"{100 * mean:.1f} % over {len(covered)} jumps")

    print(f"verify_lfo_phase_smooth_audio: {len(GATE.fails)} failed of {GATE.checks} checks")
    return GATE.exit_code()


if __name__ == "__main__":
    sys.exit(main())
