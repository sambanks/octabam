#!/usr/bin/env python3
"""WAVE (modules/wavecf) through the real sequencer under the port: a signed track plays the engine.

Track 1 is WAVE (signature 'W','V',1, PLAYBACK TUNE FRAM CHRD VOIC ATK REL), a trig on steps 1 5 9 13 of every
pattern, the AMP stock; the port runs the sequencer and writes the main output. Each variant's audio is checked
by spectrum: the pitch of TUNE (raw 64 = C3), the chord's notes for CHRD / VOIC, the frame's harmonics for FRAM.

    OT_PROJECT=<a stock project fixture> WCF_IMAGE=out/mainos_bus.bin python3 tools/verify/verify_wavecf_port.py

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

OUT = pathlib.Path(os.environ.get("WCF_OUT", ROOT / "out/wavecf/port-gate")).resolve()
C3 = 130.8127826502993
# name, PLAYBACK bytes (TUNE FRAM CHRD VOIC SPRD GLID), expected semitones above C3 of the strongest peaks (all must sound),
# the track's AMP bytes (ATK HOLD REL) or None for the stock page, whether to check the tone ends before the next trig,
# the SETUP bytes (VIBR VRAT OCT DETN COMP MODE) or None for the defaults, TUNE locks {step index: raw} or None, the
# trig mask (bit k = step k + 1). The sequencer is audible for about 1.1 s of the capture: trigs every 4 steps give 3.
VARIANTS = (
    ("sine-c3", (64, 0, 0, 0, 0, 0), (0,), None, False, None, None, 0x1111),
    ("sine-e3", (68, 0, 0, 0, 0, 0), (4,), None, False, None, None, 0x1111),
    ("major-c3", (64, 0, 3, 2, 0, 0), (0, 4, 7), None, False, None, None, 0x1111),
    ("gated-c3", (64, 0, 0, 0, 0, 0), (0,), (0, 20, 40), True, None, None, 0x1111),
    ("gated-atk40", (64, 0, 0, 0, 0, 0), (0,), (40, 20, 40), True, None, None, 0x1111),    # a slow attack
    ("retrig-steady", (64, 0, 0, 0, 0, 0), (0,), None, False, None, None, 0x5555),        # one note re-pressed every 2 steps, the stock AMP
    ("retrig-finite", (64, 0, 3, 2, 0, 0), (0, 4, 7), (0, 40, 56), False, None, None, 0x5555),   # a chord re-pressed, HOLD 40 REL 56
    ("oct-up", (64, 0, 0, 0, 0, 0), (12,), None, False, (0, 40, 2, 0, 0, 0), None, 0x1111),
    ("comp-harmonics", (64, 0, 0, 0, 0, 0), (0, 19.02), None, False, (0, 40, 1, 0, 100, 0), None, 0x1111),
    ("poly-chord", (64, 0, 0, 3, 0, 0), (0, 4, 7, 12), None, False, (0, 40, 1, 0, 0, 1), {0: 64, 1: 68, 2: 71, 3: 76}, 0x000F),
)
FRAMES = int(os.environ.get("WCF_FRAMES", "3000"))


def peaks(x, sr, n=4):
    x = x - x.mean()
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    freqs = np.fft.rfftfreq(len(x), 1.0 / sr)
    out = []
    for _ in range(n):
        k = int(np.argmax(spec))
        out.append((freqs[k], spec[k]))
        spec[max(0, k - 20):k + 20] = 0
    return out


def run(name, play, fixture_src, amp=None, setup=None, locks=None, mask=0x1111, script=None, pokes=None):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    fixture = prepare(fixture_src, d / "project")
    for bank in fixture.glob("bank*.work"):
        def mutate(data):
            for pi in range(8):
                base = otp.PART_BASE + pi * otp.PART_STRIDE + 9
                data[base + 0x22] = 1
                data[base + 60:base + 63] = b"WV\x01"
                data[base + 0x30:base + 0x36] = bytes(play)
                if amp:
                    data[base + 0x120:base + 0x123] = bytes(amp)       # AMP ATK HOLD REL, track 1
                data[base + 0x1E0:base + 0x1E6] = bytes(setup or (0, 40, 1, 0, 0, 0))     # SETUP
            for pattern in range(16):
                at = otp.trac_off(pattern, 0)
                data[at:at + 8] = mask.to_bytes(8, "big")
                for step, raw in (locks or {}).items():
                    data[at + 0x59 + step * 32] = raw                  # a TUNE lock on that step
        otp._bank_write(fixture, int(bank.stem[4:]), mutate, guard=False)
    card = d / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(fixture), "OCTABAM", "RIG",
                    "--tree", str(d / "tree"), "--out", str(card)], check=True, cwd=ROOT)
    image = d / "image.bin"
    shutil.copy2(os.environ.get("WCF_IMAGE", ROOT / "out/mainos_bus.bin"), image)
    emu = os.environ.get("WCF_EMU", str(ROOT / "out/emu/ot_emu"))
    wav = d / "audio"
    cmd = [emu, "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG", "--load-ms", "20000",
           "--sequencer", "--internal-clock", "--bank", "0", "--frames", str(FRAMES), "--dsp", "--main-level", "64",
           "--audio-out", str(wav)]
    if pokes:       # after the load, before the transport
        cmd += ["--step", "-:poke:" + ";".join(f"{a:#x}={v}" for a, v in pokes.items())]
    if script:      # panel keys at emulated ms (--live-script runs the transport from the PLAY key, not --sequencer)
        for flag in ("--sequencer", "--internal-clock"):
            cmd.remove(flag)
        i = cmd.index("--frames")
        del cmd[i:i + 2]
        (d / "keys.script").write_text("\n".join(script) + "\n")
        cmd += ["--live-script", str(d / "keys.script")]
    with (d / "port.log").open("w") as log:
        log.write(" ".join(cmd) + "\n")
        log.flush()
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, check=True, timeout=900)
    log = (d / "port.log").read_text()
    assert "ILLEGAL" not in log, f"{name}: an illegal instruction ({d / 'port.log'})"
    files = sorted(d.glob("audio*.wav"))
    assert files, (name, "no audio written", log[-1500:])
    return files[0]


PLAY, STOP = 0x28, 0x27
STOP_SCRIPT = [f"1500 key {PLAY:#x} down", f"1540 key {PLAY:#x} up", f"5000 key {STOP:#x} down", f"5040 key {STOP:#x} up",
               f"8000 key {PLAY:#x} down", f"8040 key {PLAY:#x} up", "12000 quit"]


def windows(path):
    """rms(a0, a1): the loudest channel's level a0..a1 s after its first sound."""
    with wave.open(str(path)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = a[:, :, 0] | (a[:, :, 1] << 8) | (a[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    x = v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))]
    t0 = int(np.nonzero(np.abs(x) > 1e-4)[0][0])
    def rms(a0, a1):
        seg = x[t0 + int(a0 * sr):t0 + int(a1 * sr)]
        return float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
    return rms


def stop_check(src):
    """STOP ends a WAVE track's voices (the DSP is held at HOLD INF / REL INF, so only the engine can) and PLAY restarts it.
    Windows of the loudest channel, from the first sound: sounding before STOP, silent 1-2 s after it, sounding after PLAY."""
    rms = windows(run("stop", (52, 0, 2, 0, 0, 0), src, amp=(0, 127, 127), script=STOP_SCRIPT))
    before, after_stop, after_play = rms(1.0, 3.0), rms(4.5, 5.5), rms(8.0, 9.0)
    ok = before > 1e-2 and after_stop < 1e-4 and after_play > 1e-2
    print(("PASS " if ok else "FAIL ") + f"stop: rms {before:.4f} playing, {after_stop:.5f} 1-2 s after STOP, {after_play:.4f} after PLAY again")
    return 0 if ok else 1


# A note played from trig 1 while the sequencer is stopped (FUNC + DOWN twice: CHROMATIC; SLOTS, a third DOWN, is
# CHORDS on a WAVE track beside CHORDS FACTORY; HOLD INF / REL INF): the transport never changes, so only STOP STOP can end it, through stock's kill mask 0x8000184b
# (stop-and-rewind sets all eight bits, a trig clears its own). A MIDI note on T1's channel plays nothing under the port.
FUNC, DOWN, TRIG1 = 0x2D, 0x20, 0x00
STOPSTOP_SCRIPT = ([f"1000 key {FUNC:#x} down"] + [f"{t} key {DOWN:#x} {e}" for t0 in (1200, 1500)
                                                   for t, e in ((t0, "down"), (t0 + 60, "up"))]
                   + [f"2300 key {FUNC:#x} up", f"2800 key {TRIG1:#x} down", f"2900 key {TRIG1:#x} up",
                      f"4800 key {STOP:#x} down", f"4840 key {STOP:#x} up", f"4950 key {STOP:#x} down", f"4990 key {STOP:#x} up",
                      f"7300 key {TRIG1:#x} down", f"7400 key {TRIG1:#x} up", "10300 quit"])


def stopstop_check(src):
    """STOP STOP ends a WAVE note played while stopped, and the next note sounds. From the first note: sounding 0.5-1.5 s,
    silent 3-4 s (1 s after STOP STOP), sounding again 5.5-6.5 s (1 s after the second note)."""
    path = run("stopstop", (52, 0, 2, 0, 0, 0), src, amp=(0, 127, 127), mask=0, script=STOPSTOP_SCRIPT)
    rms = windows(path)
    before, after_stop, again = rms(0.5, 1.5), rms(3.0, 4.0), rms(5.5, 6.5)
    ok = before > 1e-2 and after_stop < 1e-4 and again > 1e-2
    print(("PASS " if ok else "FAIL ") + f"stopstop: rms {before:.4f} sounding, {after_stop:.5f} 1 s after STOP STOP, "
          f"{again:.4f} after the next note")
    return 0 if ok else 1


# The CHROMATIC keys play from TUNE (raw = TUNE + key - 12): TUNE G3, CHROMATIC (FUNC + DOWN twice), TRIG 13 plays G3,
# TRIG 1 G2; FUNC + RIGHT (stock's octave word, or SCALE QUANTIZER's octave beside it) and TRIG 1 plays G3. HOLD INF /
# REL INF: each press replaces the last note. Emulated ms from the load's end; windows from the first sound.
TRIG13, RIGHT = 0x0C, 0x21
KEYS_TUNE_SCRIPT = ([f"1000 key {FUNC:#x} down"] + [f"{t} key {DOWN:#x} {e}" for t0 in (1200, 1500)
                                                    for t, e in ((t0, "down"), (t0 + 60, "up"))]
                    + [f"2300 key {FUNC:#x} up", f"3000 key {TRIG13:#x} down", f"4000 key {TRIG13:#x} up",
                       f"4500 key {TRIG1:#x} down", f"5500 key {TRIG1:#x} up",
                       f"6000 key {FUNC:#x} down", f"6100 key {RIGHT:#x} down", f"6160 key {RIGHT:#x} up",
                       f"6300 key {FUNC:#x} up", f"6800 key {TRIG1:#x} down", f"7800 key {TRIG1:#x} up", "8300 quit"])


def keys_check(src):
    path = run("keys", (71, 0, 0, 0, 0, 0), src, amp=(0, 127, 127), mask=0, script=KEYS_TUNE_SCRIPT)
    with wave.open(str(path)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = a[:, :, 0] | (a[:, :, 1] << 8) | (a[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    x = v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))]
    act = np.nonzero(np.abs(x) > 1e-4)[0]
    if not len(act):
        print("FAIL keys: no sound")
        return 1
    t0, fails = int(act[0]), 0
    for what, (w0, w1), semis in (("TRIG 13: G3 (TUNE)", (0.2, 0.9), 7), ("TRIG 1: G2", (1.7, 2.4), -5),
                                  ("FUNC + RIGHT, TRIG 1: G3", (4.0, 4.7), 7)):
        seg = x[t0 + int(w0 * sr):t0 + int(w1 * sr)]
        f = float(peaks(seg, sr, 1)[0][0]) if len(seg) else 0.0
        want = C3 * 2 ** (semis / 12.0)
        ok = abs(f - want) < 2.0 + 0.02 * want
        print(("PASS " if ok else "FAIL ") + f"keys: TUNE G3, CHROMATIC {what}: {f:.1f} Hz, want {want:.1f}")
        fails += not ok
    return fails


def runtime_symbols():
    nm = subprocess.run(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], capture_output=True, text=True)
    return {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [A-Za-z] (\w+)$", nm.stdout, re.M)}


# Beside CHORDS FACTORY (its ch_bank and WAVE's wcf_chords_api in the runtime), CHRD 32 is SL1: slot 1 of CHORDS' bank,
# its notes as intervals above TUNE, on as many voices as it has (VOIC and SPRD play no part). Slot 1 poked to Dm7 as
# built (D3 F3 A3 C4: 0, 3, 7, 10 above its bass) with TUNE C3: Cm7. VOIC 1 would give one note of WAVE's own chord.
CH_SLOT_B = 14                                  # chords.h ChSlot: ChVoicing (n, four notes), then nine bytes


def spectrum_ok(path, semis):
    with wave.open(str(path)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = a[:, :, 0] | (a[:, :, 1] << 8) | (a[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    x = v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))]
    act = np.nonzero(np.abs(x) > 1e-4)[0]
    x = x[act[0]:act[0] + 3 * sr] if len(act) else x
    top = [f for f, _ in peaks(x, sr)]
    ok = len(act) > sr // 2 and all(any(abs(f - C3 * 2 ** (s / 12.0)) < 3.0 + 0.02 * C3 * 2 ** (s / 12.0) for f in top)
                                    for s in semis)
    return ok, f"peaks {[round(float(f), 1) for f in top]} Hz, want {[round(C3 * 2 ** (s / 12.0), 1) for s in semis]}"


# CHORDS' trig mode on a WAVE track: FUNC + DOWN three times (trig mode 2, CHORDS there in place of SLOTS), then trig 1
# held plays slot 1's chord as built at the keys' octave at power-up (D3 F3 A3 C4), whatever TUNE says. Emulated ms
# from the load's end.
KEYS_SCRIPT = ([f"2600 key {0x2D:#x} down"] + [f"{2900 + 300 * k + d} key {0x20:#x} {e}" for k in range(3)
                                              for d, e in ((0, "down"), (60, "up"))]
               + [f"3900 key {0x2D:#x} up", f"4500 key {0x00:#x} down", f"7500 key {0x00:#x} up", "7900 quit"])


def chords_check(src):
    sym = runtime_symbols()
    if "ch_bank" not in sym or "wcf_chords_api" not in sym:
        print("[ -- ] chords: the image has no CHORDS FACTORY")
        return 0
    slot = bytes([4, 50, 53, 57, 60])
    pokes = {sym["ch_bank"] + i: b for i, b in enumerate(slot)}
    pokes[sym["ch_ready"]] = 1
    ok, what = spectrum_ok(run("chords-sl1", (64, 0, 32, 0, 0, 0), src, pokes=pokes), (0, 3, 7, 10))
    print(("PASS " if ok else "FAIL ") + f"chords-sl1: CHRD SL1 (Dm7 as built) on TUNE C3: Cm7, {what}")
    fails = 0 if ok else 1
    ok, what = spectrum_ok(run("chords-key", (76, 0, 0, 0, 0, 0), src, amp=(0, 127, 127), mask=0, script=KEYS_SCRIPT,
                               pokes=pokes), (2, 5, 9, 12))
    print(("PASS " if ok else "FAIL ") + f"chords-key: CHORDS' trig mode, trig 1 held on TUNE C4: slot 1 as built, {what}")
    return fails + (0 if ok else 1)


def main():
    src = os.environ.get("OT_PROJECT")
    if not src:
        print("[SKIP] WAVE port: set OT_PROJECT to a stock project fixture")
        return 0
    if not pathlib.Path(os.environ.get("WCF_EMU", ROOT / "out/emu/ot_emu")).exists():
        print("[SKIP] WAVE port: no port (make emu-cf)")
        return 0
    fails = 0
    only = set(filter(None, os.environ.get("WCF_ONLY", "").split(",")))        # WCF_ONLY=name,name runs a subset
    for name, play, semis, amp, gated, setup, locks, mask in VARIANTS:
        if only and name not in only:
            continue
        path = run(name, play, src, amp, setup, locks, mask)
        with wave.open(str(path)) as w:
            sr, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
            assert width == 3, (name, "expected 24-bit core audio", width)
            a = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
        v = a[:, :, 0] | (a[:, :, 1] << 8) | (a[:, :, 2] << 16)
        v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
        x = v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))]       # the core's loudest channel (the track's L)
        act = np.nonzero(np.abs(x) > 1e-4)[0]
        assert len(act) > (0.1 if gated else 1.0) * sr, (name, "too little sound", len(act))
        x = x[act[0]:act[0] + 3 * sr]
        rms = float(np.sqrt(np.mean(x ** 2)))
        pk = peaks(x, sr)
        top = [f for f, _ in pk]
        ok = rms > 1e-3 and all(any(abs(f - C3 * 2 ** (s / 12.0)) < 3.0 + 0.02 * C3 * 2 ** (s / 12.0) for f in top) for s in semis)
        print(("PASS " if ok else "FAIL ") + f"{name}: rms {rms:.4f}, peaks {[round(f, 1) for f in top]} Hz, want "
              f"{[round(C3 * 2 ** (s / 12.0), 1) for s in semis]}")
        fails += not ok
        if name.startswith("retrig"):
            # re-pressing must not step the tone: the DSP's AMP restarts from zero at each START, so it is held at ATK 0 / HOLD INF /
            # REL INF and the engine applies the AMP page (an ATK of 10 forced in the DSP stepped the output to 0 at every START)
            d2 = np.abs(x[2:] - 2 * x[1:-1] + x[:-2])
            clean = float(np.max(np.abs(x))) * (2 * np.pi * 261.6 / sr) ** 2
            ok4 = d2.max() < 25 * clean
            print(("PASS " if ok4 else "FAIL ") + f"{name}: no step when the note is re-pressed (largest second difference {d2.max() / clean:.1f}x a clean sine's)")
            fails += not ok4
        if gated:
            # trigs every 4 steps (1/4 note); the loudest 20 ms window of each period against the quietest
            win = int(sr * 0.02)
            env = np.sqrt(np.convolve(x ** 2, np.ones(win) / win, mode="valid"))
            lo, hi = float(np.percentile(env, 5)), float(env.max())
            ok2 = hi > 1e-3 and lo < 0.05 * hi
            print(("PASS " if ok2 else "FAIL ") + f"{name}: the tone ends between trigs (quietest 5 % of the envelope {lo:.5f}, "
                  f"loudest {hi:.4f})")
            fails += not ok2
            # every trig's note ends before the next trig, not only some: a note after a silent stretch read HOLD as INF
            # (the silent path wrote HOLD INF into the record before the START frame's last call read it) and held until
            # the next trig, so every other note held while the 5 % test above still passed on the notes between
            # (that note's trig and the next sounded as one onset). The capture holds three trigs: three onsets, each note
            # gone before the next.
            up = list(np.nonzero((env[1:] >= 0.5 * hi) & (env[:-1] < 0.5 * hi))[0] + 1)
            if env[0] >= 0.5 * hi:
                up.insert(0, 0)                 # the first note, from the capture's first sound
            gaps = [float(env[a:b].min()) for a, b in zip(up, up[1:])]
            ok5 = len(up) >= 3 and all(g < 0.05 * hi for g in gaps)
            print(("PASS " if ok5 else "FAIL ") + f"{name}: {len(up)} notes (3 trigs), each gone before the next (quietest "
                  f"between onsets {[round(g / hi, 3) for g in gaps]} of the loudest)")
            fails += not ok5
            # and it comes back without a step: an AMP ATK of 0 stepped the tone 900x a clean sine's second difference
            d2 = np.abs(x[2:] - 2 * x[1:-1] + x[:-2])
            clean = float(np.max(np.abs(x))) * (2 * np.pi * 130.8 / sr) ** 2
            ok3 = d2.max() < 25 * clean       # a step was 680-900x; the linear attack's corner at full is up to ~13x at this level
            print(("PASS " if ok3 else "FAIL ") + f"{name}: no step when the AMP reopens (largest second difference {d2.max() / clean:.1f}x a clean sine's)")
            fails += not ok3
    if not only or "chords" in only:
        fails += chords_check(src)
    if not only or "keys" in only:
        fails += keys_check(src)
    if not only or "stop" in only:
        fails += stop_check(src)
    if not only or "stopstop" in only:
        fails += stopstop_check(src)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
