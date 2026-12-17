#!/usr/bin/env python3
"""LFO WAVES heard: under the ColdFire port with both DSP cores running, each
of the twelve waveforms bends a rendered tone's pitch by its own shape, on
its own side, at the LFO's rate.

    python3 tools/verify/verify_lfo_waves_audio.py [REMIX] --project DIR [--always] [--image FILE]

RUNS ONLY WHEN THE MODULE IS MODIFIED: unless a path under modules/lfo-waves/
or this script differs from the merge-base with origin/main (BASE=<ref> for
another base), it reports N/A and exits 0. `--always` runs it regardless. It
renders about a minute of audio over fifteen boots, which is worth paying
when the waveforms change and not otherwise.

Builds the remix into its own scratch image (or takes `--image`). Each case
is a copy of the project with one sample on T1 (verify_repitch's fixture: a
looping 440 Hz sine, FLEX, timestretch off), LFO 1 on T1's PTCH at DEP 32,
SPD 32, and one WAVE; the port plays it with `--dsp` and writes the cores'
output. The tone's pitch is read cycle by cycle from its zero crossings and
turned into PTCH knob steps from the unmodulated tone.
  1. The instrument: with DEP 0 the tone is 440 Hz and stays there; with
     PTCH 32 steps up it gives the size of a knob step (0.2 semitones).
  2. SIN and the + and - of TRI, SIN, SAW and SQR, at 16X (a cycle of 0.5 s
     at 120 BPM): the pitch repeats at that period within 1 %; its lowest
     and highest are the waveform's ends (-32 and +32 for SIN, 0 and +32 for
     a + shape, -32 and 0 for a - shape) within a step; and 97 % of the
     tone's cycles are within a step of the model
     (modules/lfo-waves/lfo_waves_ref.py) at the best phase. The rest are
     the cycles that straddle an edge of SAW or SQR.
  3. +RND, -RND and SRND at 4X, with stock's RND beside them: +RND and -RND
     keep to their side and, like RND, hold still for most of the tone's
     cycles and jump several times an LFO cycle; SRND goes both ways, never
     moves more than 3 steps between two cycles of the tone, and is moving
     for a good share of them.
The tone's cycles at a bar line are left out: the pattern's trig restarts
the sample there, which is a jump in phase and reads as a jump in pitch.

SKIPs without a project (OT_PROJECT / --project), the port or the m68k
toolchain. What it cannot see: a MIDI track (it has no sound of its own), a
destination other than PTCH, a TRIG mode other than FREE, the page.
"""
import argparse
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
sys.path.insert(0, str(ROOT / "modules/lfo-waves"))
import lfo_waves_ref as ref  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
OUT = ROOT / "out/lfo-waves-audio"
OWN = ("modules/lfo-waves", "tools/verify/verify_lfo_waves_audio.py")     # what "the module is modified" means
SR, FPS = 44100, 44100 / 16
BAR = 2.0                                   # seconds a bar at 120 BPM: the pattern's trig restarts the sample there
DEP, SPD = 32, 32
P1, PM, MT = 0x123, 0x2fb, 0x313            # in a bank file's Part: T1's SPDx3 DEPx3 / PMTRx3 WAVEx3 / MULTx3 TRIGx3
RND = 10                                    # stock's WAVE value for RND
# case: (WAVE, MULT, depth, PTCH, seconds rendered)
CASES = {"flat": (0, 4, 0, 64, 2.0), "flat +32": (0, 4, 0, 96, 2.0), "RND": (RND, 2, DEP, 64, 4.4)}
CASES.update({name: (ref.FIRST + i, 2 if name in ref.RANDOM else 4, DEP, 64, 4.4 if name in ref.RANDOM else 3.4)
              for i, name in enumerate(ref.WAVES)})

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
        sys.exit(f"verify_lfo_waves_audio: building {remix} failed:\n{(r.stdout + r.stderr)[-1500:]}")
    shutil.copy2(ROOT / "out/mainos_bus.bin", OUT / "image.bin")
    return OUT / "image.bin"


def render(case, project, image):
    """One case's project, card and port run -> the loudest channel from the transport start, or None."""
    wave, mult, depth, ptch, seconds = CASES[case]
    work = OUT / case.lower().replace("+", "u").replace("-", "n").replace(" ", "_")    # +TRI and -TRI apart
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    tone = OUT / "tone440.wav"
    fixture.build_project(project, work / "project", 0, 2, 120.0, ptch, 127, "flex")

    def mut(data):
        for p in range(otp.NPARTS_ALL):
            base = otp.PART_BASE + p * otp.PART_STRIDE
            data[base + P1:base + P1 + 6] = bytes([SPD, 0, 0, depth, 0, 0])
            data[base + PM:base + PM + 6] = bytes([0, 0, 0, wave, 0, 0])     # LFO 1 -> PTCH
            data[base + MT:base + MT + 6] = bytes([mult, 0, 0, 0, 0, 0])     # TRIG FREE
    otp._bank_write(work / "project", 1, mut, guard=False)
    card = work / "card.img"
    fixture.stage(work / "project", card, tone)
    shutil.rmtree(work / "tree", ignore_errors=True)
    log = work / "port.txt"
    with open(log, "w") as f:
        subprocess.run([str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
                        "--sequencer", "--internal-clock", "--frames", str(int((seconds + 0.4) * FPS)), "--load-ms", "90000",
                        "--dsp", "--main-level", "64", "--audio-out", str(work / "port")],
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


def fit(ts, ks, period, name, bins):
    """The share of readings within a step of the model, at the phase that makes their rms error least."""
    best = None
    for shift in range(bins):
        err = [k - DEP * ref.shape(name, int((t / period + shift / bins) * ref.FULL) % ref.FULL) / ref.FULL for t, k in zip(ts, ks)]
        rms = math.sqrt(sum(e * e for e in err) / len(err))
        if best is None or rms < best[0]:
            best = (rms, sum(abs(e) <= 1 for e in err) / len(err))
    return best


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "lfo-waves"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--image", default="", help="a built image of the remix instead of building it")
    ap.add_argument("--always", action="store_true", help="run even when the module is not modified")
    a = ap.parse_args()
    if "LFO WAVES" not in registry.remix(a.remix).modules:
        GATE.na("verify_lfo_waves_audio", f"{a.remix} carries no LFO WAVES")
        return 0
    if not a.always and not modified():
        GATE.na("verify_lfo_waves_audio", f"{OWN[0]} is as on {os.environ.get('BASE', 'origin/main')}: the render runs when the module changes (--always)")
        return 0
    if not a.project:
        GATE.skip("verify_lfo_waves_audio", "no project (OT_PROJECT=<dir> or --project)")
        return 0
    if not EMU.is_file() or not shutil.which("m68k-elf-as"):
        GATE.skip("verify_lfo_waves_audio", f"needs the port ({EMU.relative_to(ROOT)}, make emu-cf) and the m68k toolchain")
        return 0
    project = pathlib.Path(a.project).expanduser()
    if not (project / "project.work").is_file():
        sys.exit(f"verify_lfo_waves_audio: {project} is not a project")

    OUT.mkdir(parents=True, exist_ok=True)
    image = pathlib.Path(a.image).resolve() if a.image else build_image(a.remix)
    fixture.make_loop(OUT / "tone440.wav")
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        audio = dict(zip(CASES, pool.map(lambda c: render(c, project, image), CASES)))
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

    for name in (n for n in ref.WAVES if n not in ref.RANDOM):
        ts, ks = steps(name)
        want = {1: (0, DEP), -1: (-DEP, 0), 0: (-DEP, DEP)}[ref.side(name)]
        check(f"{name} runs {want[0]:+d} to {want[1]:+d} steps", abs(min(ks) - want[0]) <= 1 and abs(max(ks) - want[1]) <= 1,
              f"{min(ks):+.1f} .. {max(ks):+.1f}")
        expect = 256 / (SPD * 16)                                              # SPD x MULT = 128 is a cycle a bar
        period = min((expect * (1 + d / 400) for d in range(-12, 13)), key=lambda p: fit(ts, ks, p, name, 48)[0])
        _rms, within = fit(ts, ks, period, name, 96)
        check(f"{name} repeats every {expect:.3f} s", abs(period / expect - 1) <= 0.01, f"{period:.3f} s")
        check(f"{name} is its model within a step for 97 % of the tone's cycles", within >= 0.97, f"{100 * within:.1f} %")

    for name in ("RND", *ref.RANDOM):
        ts, ks = steps(name)
        moves = [abs(b - a) for (ta, a), (tb, b) in zip(zip(ts, ks), zip(ts[1:], ks[1:])) if tb - ta < 0.01]
        cycles = (ts[-1] - ts[0]) / (256 / (SPD * 4))
        jumps, still = sum(m > 3 for m in moves) / cycles, sum(m < 0.3 for m in moves) / len(moves)
        seen = f"{min(ks):+.1f} .. {max(ks):+.1f} steps, {jumps:.1f} jumps an LFO cycle, still for {100 * still:.0f} %, largest move {max(moves):.1f}"
        if name == "SRND":
            check("SRND goes both ways and glides: no jump, and moving for a fifth of the tone's cycles or more",
                  min(ks) < -DEP / 2 and max(ks) > DEP / 2 and max(moves) <= 3 and still <= 0.8, seen)
        else:
            low, high = {1: (0, DEP), -1: (-DEP, 0), 0: (-DEP, DEP)}[ref.side(name) if name != "RND" else 0]
            check(f"{name} keeps to {low:+d} .. {high:+d} steps and steps: jumps, then holds",
                  low - 1 <= min(ks) and max(ks) <= high + 1 and jumps >= 8 and still >= 0.85, seen)

    print(f"verify_lfo_waves_audio: {len(GATE.fails)} failed of {GATE.checks} checks")
    return GATE.exit_code()


if __name__ == "__main__":
    sys.exit(main())
