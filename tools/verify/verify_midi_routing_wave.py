#!/usr/bin/env python3
"""MIDI ROUTING into WAVE under the port: routed notes play as sent, a chord's notes together.

A MIDI track on CHAN T1 plays audio track 1, a WAVE track with no trigs of its own. Stock plays one held note on an
audio track, so a chord's notes reach WAVE's START one after another, and WAVE used to snap each START to the Part
scale and build its own CHRD shape on it. WAVE now keeps the routed notes held (wc_routed, called from lb_next) and
plays them all at the START they cause, as sent (wcf_routed_chord, wcf_note_iv): no snap, no shape of its own.

Three runs on a fresh project, each read from the main output's spectrum:
  snap:  the Part scale C major (SCALE QUANTIZER's SCALE 1, no scales.work), M1's KEY D minor; M1 plays Bb (94).
         WAVE (CHRD UNI, VOIC 1) must sound Bb3, not the A3 a second snap to C major gives.
  chord: M1 plays C E G (NOTE 84, NOT2 +4, NOT3 +7), KEY OFF. WAVE at its defaults (CHRD MAJ, VOIC 3, MODE CHORD)
         must sound C3, E3 and G3, and nothing of a triad built on G (B3, D4).
  poly:  the same chord, WAVE MODE POLY VOIC 4: C3, E3 and G3.

    OT_PROJECT=<a fresh project> python3 tools/verify/verify_midi_routing_wave.py

Skips without OT_PROJECT, the port, or a remix with both MIDI ROUTING and WAVE CF."""
import concurrent.futures
import os
import pathlib
import re
import subprocess
import sys
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/hw"), str(ROOT / "tools/harness")]
import toolpath  # noqa: E402,F401
import ot_project as otp  # noqa: E402
from ab_fixture import prepare  # noqa: E402
import emu_card  # noqa: E402

OUT = ROOT / "out/midi-routing-wave"
C3 = 130.8127826502993
# a MIDI track's NOTE page: NOTE 84, VEL 100, LEN, NOT2..NOT4 none, as a fresh project's otherwise
NOTE_PAGE = bytes.fromhex("54 64 7f 40 40 40 20 20 20 00 00 00 40 00 00 05 00 06 40 00 46 00 00 40 00 00 00 00 00 00 04 00")
# name: (M1's note, its NOT2..NOT4, M1's KEY, the Part scale (SCALE QUANTIZER's SCALE, ROOT C), WAVE's PLAYBACK
# TUNE FRAM CHRD VOIC SPRD GLID, WAVE's MODE (0 CHORD, 1 POLY), the semitones above C3 that must sound, that must not)
RUNS = {
    "snap": (94, (64, 64, 64), 6, 1, (64, 0, 0, 0, 0, 0), 0, (10,), (9,)),
    "chord": (84, (68, 71, 64), 0, 0, (64, 0, 3, 2, 0, 0), 0, (0, 4, 7), (11, 14)),
    "poly": (84, (68, 71, 64), 0, 0, (64, 0, 0, 3, 0, 0), 1, (0, 4, 7), (11, 14)),
}


def remix_modules():
    from remix import registry
    side = ROOT / "out/mainos_bus.remix"
    name = os.environ.get("REMIX") or (side.read_text().split()[0] if side.exists() else "")
    return {m.key for m in registry.selected(registry.remix(name))} if name else set()


def fixture(src, d, note, nots, key, scale, play, mode):
    proj = prepare(src, d / "project")
    for f in proj.glob("scales.*"):
        f.unlink()                                      # the Part scale from SCALE QUANTIZER's SCALE / ROOT
    for bank in proj.glob("bank*.work"):
        def mutate(data):
            for part in range(8):
                base = otp.PART_BASE + part * otp.PART_STRIDE + 9
                data[base + 0x22] = 1                                   # T1 FLEX, signed WAVE
                data[base + 0x3c:base + 0x3f] = b"WV\x01"
                data[base + 0x30:base + 0x36] = bytes(play)
                data[base + 0x1e0:base + 0x1e6] = bytes((0, 40, 1, 0, 0, mode))    # SETUP: VIBR VRAT OCT DETN COMP MODE
                for t in range(8):
                    page = bytearray(NOTE_PAGE)
                    if t == 0:
                        page[3:6] = bytes(nots)
                    data[base + 0x3e2 + 32 * t:base + 0x3e2 + 32 * t + 32] = page
                    at = base + 0x4e2 + 36 * t
                    data[at] = 0                                        # CHAN OFF
                    data[at + 2] = 128                                  # no program change
                    data[at + 12] = 0x10 if t == 0 else 0               # M1 -> T1
                    data[at + 0x11] = key if t == 0 else 0              # KEY
            for p in range(16):
                end = 0x16 + (p + 1) * 0x8eec
                data[end - 11:end - 6] = bytes((16, 2, 64, 2, 0))
                for t in range(8):
                    at = 0x492e + p * 0x8eec + t * 0x8b9
                    assert data[at:at + 4] == b"MTRA"
                    data[at + 9:at + 33] = bytes(24)
                    data[at + 0x39:at + 0x839] = b"\xff" * 2048
                    data[at + 0x31:at + 0x33] = bytes((16, 2))
                    if t == 0:
                        data[at + 9:at + 17] = (1).to_bytes(8, "big")  # M1: a note on step 1
                        data[at + 0x39:at + 0x3c] = bytes((note, 100, 0x7f))
                    a = otp.trac_off(p, t)
                    data[a:a + 8] = bytes(8)                            # no audio trigs
        otp._bank_write(proj, int(bank.stem[4:]), mutate, guard=False)
    values = dict(TRACK=0, MIDI_MODE=0, MIDI_AUTO_CHANNEL=-1, MIDI_AUDIO_TRK_CC_IN=0, MIDI_AUDIO_TRK_NOTE_IN=0,
                  MIDI_CLOCK_RECEIVE=0, MIDI_TRANSPORT_RECEIVE=0, PATTERN_TEMPO_ENABLED=0, TEMPOx24=2880)
    values.update({f"MIDI_TRIG_CH{i + 1}": -1 for i in range(8)})
    for path in proj.glob("project.*"):
        raw = re.sub(rb"\[SAMPLE\].*?\[/SAMPLE\]\r?\n", b"", path.read_bytes(), flags=re.S)
        for k, v in values.items():
            raw, n = re.subn(rb"(?m)^" + k.encode() + rb"=[^\r\n]*", k.encode() + b"=" + str(v).encode(), raw)
            assert n == 1, k
        raw, n1 = re.subn(rb"#SEQUENCER_SCALE=\d+", b"#SEQUENCER_SCALE=%d" % scale, raw)
        raw, n2 = re.subn(rb"#SEQUENCER_ROOT=\d+", b"#SEQUENCER_ROOT=0", raw)
        assert path.suffix != ".work" or (n1, n2) == (1, 1), (path, n1, n2)
        path.write_bytes(raw)
    card, _ = emu_card.stage_project(proj, "OCTABAM", "RTW", tree=d / "tree")
    (d / "card.img").write_bytes(card)


def spectrum(path):
    with wave.open(str(path)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(-1, ch, 3).astype(np.int32)
    v = a[:, :, 0] | (a[:, :, 1] << 8) | (a[:, :, 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v) / float(1 << 23)
    x = v[:, int(np.argmax(np.sqrt((v ** 2).mean(axis=0))))]
    nz = np.nonzero(np.abs(x) > 1e-4)[0]
    assert len(nz), f"{path}: silent"
    seg = x[nz[0] + int(0.15 * sr):nz[0] + int(0.65 * sr)]
    seg = seg - seg.mean()
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    freqs = np.fft.rfftfreq(len(seg), 1.0 / sr)
    return freqs, spec / spec.max()


def level(freqs, spec, semis):
    """The spectrum's height within a quarter tone of C3 + semis, 0..1 of the strongest peak."""
    f = C3 * 2 ** (semis / 12)
    band = (freqs > f * 2 ** (-0.25 / 12)) & (freqs < f * 2 ** (0.25 / 12))
    return float(spec[band].max())


def run(src, name):
    note, nots, key, scale, play, mode, want, never = RUNS[name]
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    fixture(src, d, note, nots, key, scale, play, mode)
    cmd = [str(ROOT / "out/emu/ot_emu"), "--image", str(ROOT / "out/mainos_bus.bin"), "--card", str(d / "card.img"),
           "--set", "OCTABAM", "--project", "RTW", "--load-ms", "90000", "--sequencer", "--internal-clock",
           "--bank", "0", "--frames", "3000", "--dsp", "--main-level", "64", "--audio-out", str(d / "audio")]
    with (d / "port.log").open("w") as log:
        r = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=1500)
    text = (d / "port.log").read_text()
    assert r.returncode == 0 and "ILLEGAL" not in text, f"{name}: the port run failed ({d / 'port.log'})"
    files = sorted(d.glob("audio*.wav"))
    assert files, f"{name}: no audio ({d / 'port.log'})"
    freqs, spec = spectrum(files[0])
    on = {s: level(freqs, spec, s) for s in want}
    off = {s: level(freqs, spec, s) for s in never}
    ok = all(v > 0.3 for v in on.values()) and all(v < 0.1 for v in off.values())
    fmt = lambda m: ", ".join(f"{s:+d} st {v:.2f}" for s, v in m.items())  # noqa: E731
    return ok, f"{name}: sounding {fmt(on)}; absent {fmt(off)}"


def main():
    src = os.environ.get("OT_PROJECT")
    if not src:
        print("[SKIP] MIDI ROUTING into WAVE: set OT_PROJECT to a fresh project")
        return 0
    if not (ROOT / "out/emu/ot_emu").exists():
        print("[SKIP] MIDI ROUTING into WAVE: no port (make emu-cf)")
        return 0
    have = remix_modules()
    if not {"MIDI ROUTING", "WAVE CF"} <= have:
        print("[SKIP] MIDI ROUTING into WAVE: the remix lacks MIDI ROUTING or WAVE CF")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda n: run(pathlib.Path(src), n), RUNS))
    for ok, line in results:
        print(("PASS " if ok else "FAIL ") + line)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
