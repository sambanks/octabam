#!/usr/bin/env python3
"""CHORDS FACTORY on a WAVE track under the port (remixes/test/wavecf-chords).

    OT_PROJECT=<a stock project fixture> python3 tools/verify/verify_chords_wave.py

Builds the test remix, then runs verify_wavecf_port's fixture (track 1 WAVE, PLAYBACK TUNE C3, CHRD
UNI, VOIC 1; AMP ATK 0 HOLD 127 REL 60) with CHORDS' bank poked after the load: slot 1 Dm7 as
50 53 57 60, slot 2 G as 43 47 50 (EDIT). Each run is a timed panel script; the main output's
spectrum is read in windows from the first sound (energy at each wanted frequency, against the
window's strongest bin), the step locks and CHORDS' state from memory dumps.

- seq: the sequencer, CHRD SL1 (32), TUNE C3: slot 1's intervals on C3 (C Eb G Bb).
- keys: CHORDS (FUNC + DOWN x3), SCALE QUANTIZER's octave poked to 3: trig 1 Dm7 as built (D3 F3 A3
  C4), trig 2 G as built (G2 B2 D3), octave 4: Dm7 an octave up -- the progression keeps its spacing.
- pick: CHORDS, GRID RECORDING, trig 3 held, UP, YES: step 3's TUNE lock 66 (D3), CHRD 32 (SL1).
- liverec: CHORDS, octave 3, REC + PLAY, trig 1: one step locks TUNE 66 and CHRD 32, and the next
  passes play Dm7 on their own.
- page: SRC on WAVE's page opens CHORDS' page; B +1 turns slot 1 (heard through WAVE, as built:
  C Eb G, Cm); SRC again closes it.
- page10: the page open, trig 10 (slot 10, empty): the page stays open, closes and opens again
  (the band's "CHORDS 10/16" once wrote past its buffer and closed it).

Skips without OT_PROJECT or the port (make emu-cf).
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1].parent
sys.path.insert(0, str(ROOT / "tools/verify"))
OUT = ROOT / "out/chords-wave"
REMIX = "test/wavecf-chords"
FUNC, DOWN, RIGHT, UP, YES, NO, SRC, REC, PLAY = 0x2D, 0x20, 0x21, 0x33, 0x31, 0x32, 0x22, 0x29, 0x28
QZ_OCT = 0x400D2CDC                 # SCALE QUANTIZER's octave (its keys.s, pinned): the WAVE keys' -4..+4
BANK_RAM = 0x400E21E0               # bank 1 in RAM: pattern 1, track 1's record at +0; its step locks at +0x59
DM7, G = (50, 53, 57, 60), (43, 47, 50)
NEED = 0.5                          # an energy share every wanted frequency must reach


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def chords_mode(t0=2000):
    return ([f"{t0} key {FUNC:#x} down"] + [f"{t} key {DOWN:#x} {e}" for t1 in (t0 + 200, t0 + 500, t0 + 800)
                                             for t, e in ((t1, "down"), (t1 + 60, "up"))] + [f"{t0 + 1100} key {FUNC:#x} up"])


def tap(t, code, hold=40):
    return [f"{t} key {code:#x} down", f"{t + hold} key {code:#x} up"]


def energy(path, a0, a1, freqs):
    with wave.open(str(path)) as f:
        sr, ch, n = f.getframerate(), f.getnchannels(), f.getnframes()
        a = np.frombuffer(f.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = a[:, :, 0] | (a[:, :, 1] << 8) | (a[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    x = v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))]
    act = np.nonzero(np.abs(x) > 1e-4)[0]
    if not len(act):
        return None
    seg = x[act[0] + int(a0 * sr):act[0] + int(a1 * sr)]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    fr = np.fft.rfftfreq(len(seg), 1 / sr)
    return [float(spec[(fr > f * 0.985) & (fr < f * 1.015)].max() / spec.max()) for f in freqs]


def heard(path, a0, a1, notes):
    e = energy(path, a0, a1, [hz(n) for n in notes])
    return e is not None and min(e) >= NEED, e


def main():
    src = os.environ.get("OT_PROJECT")
    emu = pathlib.Path(os.environ.get("WCF_EMU", ROOT / "out/emu/ot_emu"))
    if not src:
        print("[SKIP] verify_chords_wave: set OT_PROJECT to a stock project fixture")
        return 0
    if not emu.exists():
        print("[SKIP] verify_chords_wave: no port (make emu-cf)")
        return 0
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    env = dict(os.environ, REMIX=REMIX, XBUS="1", SPEC="1")
    subprocess.run([sys.executable, "tools/build/build_bus.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, check=True)
    image = OUT / "image.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    nm = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    sym = {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) \w (ch_\w+)$", nm, re.M)}
    b = sym["ch_bank"]
    poke = ";".join([f"{b:#x}=4"] + [f"{b + 1 + i:#x}={n}" for i, n in enumerate(DM7)] + [f"{b + 11:#x}=2"]
                    + [f"{b + 14:#x}=3"] + [f"{b + 15 + i:#x}={n}" for i, n in enumerate(G)] + [f"{b + 25:#x}=2"])
    os.environ["WCF_IMAGE"], os.environ["WCF_OUT"], os.environ["WCF_EMU"] = str(image), str(OUT), str(emu)
    import verify_wavecf_port as port
    dumps = {}
    real = subprocess.run

    def run(name, play, script=None, mask=0, extra=()):
        def patched(cmd, *a, **k):
            if isinstance(cmd, list) and cmd and str(cmd[0]).endswith("ot_emu"):
                cmd = cmd + ["--poke", poke, *extra]
            return real(cmd, *a, **k)
        port.subprocess.run = patched
        try:
            return port.run(name, play, src, (0, 127, 60), None, None, mask, script)
        finally:
            port.subprocess.run = real

    def dump(name, spans):
        d = OUT / name
        d.mkdir(parents=True, exist_ok=True)
        dumps[name] = d
        return ("--mem-dump", ";".join(f"{a:#x},{n}={d}/{f}" for f, (a, n) in spans.items()))

    fails = 0

    def check(name, ok, detail):
        nonlocal fails
        print(f"  [{'PASS' if ok else 'FAIL'}] verify_chords_wave: {name} -- {detail}")
        fails += not ok

    head = ["1500 key 0x32 down", "1540 key 0x32 up"]
    # seq: CHRD SL1 on the sequencer's trigs, TUNE C3
    path = run("seq", (64, 0, 32, 0, 0, 0), mask=0x1111)
    ok, e = heard(path, 0.1, 0.8, (48, 51, 55, 58))
    check("seq", ok, f"CHRD SL1, TUNE C3: C Eb G Bb {e}")

    # keys: CHORDS, octave 3 then 4
    script = (head + [f"1600 poke {QZ_OCT:#x}=3"] + chords_mode() + tap(3500, 0x00, 800) + tap(4500, 0x01, 800)
              + [f"5500 poke {QZ_OCT:#x}=4"] + tap(6500, 0x00, 800) + ["8000 quit"])
    extra = dump("keys", {"mode": (0x460D16F0, 4)})
    path = run("keys", (64, 0, 0, 0, 0, 0), script, extra=extra)
    mode = int.from_bytes((dumps["keys"] / "mode").read_bytes(), "big")
    k1, e1 = heard(path, 0.1, 0.7, DM7)
    k2, e2 = heard(path, 1.1, 1.7, G)
    k3, e3 = heard(path, 3.1, 3.7, tuple(n + 12 for n in DM7))
    check("keys", mode == 2 and k1 and k2 and k3, f"trig mode {mode}; octave 3: Dm7 {e1}, G {e2}; octave 4: Dm7 {e3}")

    # pick: the chooser on step 3
    script = (head + chords_mode() + tap(3500, REC) + [f"4000 key 0x02 down"] + tap(4400, UP) + tap(5000, YES)
              + ["5600 key 0x02 up", "6400 quit"])
    extra = dump("pick", {"trk": (BANK_RAM, 0x91A)})
    run("pick", (64, 0, 0, 0, 0, 0), script, extra=extra)
    trk = (dumps["pick"] / "trk").read_bytes()
    lk = (trk[0x59 + 2 * 32], trk[0x59 + 2 * 32 + 2])
    check("pick", lk == (66, 32), f"step 3 TUNE, CHRD {lk}; want (66, 32)")

    # liverec: REC + PLAY, trig 1 at octave 3
    script = (head + [f"1600 poke {QZ_OCT:#x}=3"] + chords_mode() + [f"3600 key {REC:#x} down"] + tap(3800, PLAY)
              + [f"4100 key {REC:#x} up"] + tap(4700, 0x00, 300) + ["14000 quit"])
    extra = dump("liverec", {"trk": (BANK_RAM, 0x91A)})
    path = run("liverec", (64, 0, 0, 0, 0, 0), script, extra=extra)
    trk = (dumps["liverec"] / "trk").read_bytes()
    steps = [(s, trk[0x59 + 32 * s], trk[0x59 + 32 * s + 2]) for s in range(64) if trk[0x59 + 32 * s + 2] != 0xFF]
    rp, er = heard(path, 6.0, 8.0, DM7)
    check("liverec", len(steps) == 1 and steps[0][1:] == (66, 32) and rp,
          f"locked steps (step, TUNE, CHRD) {steps}; the replays: Dm7 {er}")

    # page: open, B +1 (heard as built), close
    win = sym["ch_win"]
    script = head + tap(2200, SRC) + ["3000 enc 1 1"] + tap(4600, SRC) + ["5400 quit"]
    extra = dump("page", {"win": (win, 4), "slot": (b, 14)})
    path = run("page", (64, 0, 0, 0, 0, 0), script, extra=extra)
    sl = list((dumps["page"] / "slot").read_bytes()[:5])
    closed = (dumps["page"] / "win").read_bytes() == bytes(4)
    pg, ep = heard(path, 0.05, 0.5, sl[1:1 + sl[0]])
    check("page", sl[0] and sl[1:4] == [48, 51, 55] and pg and closed,
          f"slot 1 {sl}, heard {ep}, the page closed again {closed}")

    # page10: trig 10 on the page, then SRC twice: open at the end
    script = head + chords_mode() + tap(2800, SRC) + tap(3400, 0x09, 400) + tap(4400, SRC) + tap(5200, SRC) + ["6400 quit"]
    extra = dump("page10", {"win": (win, 4)})
    run("page10", (64, 0, 0, 0, 0, 0), script, extra=extra)
    shown = (dumps["page10"] / "win").read_bytes() != bytes(4)
    check("page10", shown, f"after trig 10, SRC, SRC: the page open {shown}")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
