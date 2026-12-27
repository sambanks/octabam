#!/usr/bin/env python3
"""MIDI notes into machine tracks under the port: WAVE and OCTA-303 play them in semitones, as CX OSC does.

A note on an audio track's channel reaches the stock note-on 0x4000e018. Its chromatic block posts a START and a
PTCH lock byte the frame builder applies, 64 + 5 * (note - 84): a sample's 5 raw units a semitone. CX OSC's MIDI IN
(modules/cxosc/poly.s po_mon, po_mgate, po_mogate) maps a CX track's note to semitones and takes every note on its
channel, not only 72..96. With WAVE CF or OCTA303 in the remix it does the same for their tracks (po_semi): the
TUNE lock is the track's TUNE + note - 84, folded by octaves into 40..88.

The fixture: T1 WAVE (TUNE C3), T2 OCTA-303 (TUNE raw 60), T3 CX OSC (the control), each on channels 1..3, no trigs.
UART MIDI plays 84, 88, 48 and 100 on each channel, each released before the next. The gate reads the lock byte each
START applies (0x80001558 + 32 * track) and the held-note bytes after the last note-off (0xff: released).

    OT_PROJECT=<a fresh project> python3 tools/verify/verify_machine_midi.py

Skips without OT_PROJECT, the port, or a remix with CX OSC beside WAVE CF or OCTA303."""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/hw"), str(ROOT / "tools/harness")]
import toolpath  # noqa: E402,F401
import ot_project as otp  # noqa: E402
from ab_fixture import prepare  # noqa: E402
import emu_card  # noqa: E402

OUT = ROOT / "out/machine-midi"
LOCKS = 0x80001558                 # the applied lock block, 32 bytes a track; byte 0 = PTCH / TUNE
HELD = 0x400d64c2                  # stock's held chromatic note, a byte a track (0xff: none)
NOTES = (84, 88, 48, 100)
# track: (signature, TUNE, the module it needs)
TRACKS = {0: (b"WV\x01", 64, "WAVE CF"), 1: (b"TB\x01", 60, "OCTA303"), 2: (b"CX\x01", 64, "CX OSC")}


def remix_modules():
    from remix import registry
    side = ROOT / "out/mainos_bus.remix"
    name = os.environ.get("REMIX") or (side.read_text().split()[0] if side.exists() else "")
    return {m.key for m in registry.selected(registry.remix(name))} if name else set()


def want(track, note):
    sig, tune, _ = TRACKS[track]
    if sig == b"CX\x01":
        return max(note - 20, 0)               # CX OSC's own law: 84 = its PTCH 0
    raw = tune + note - 84
    while raw < 40:
        raw += 12
    while raw > 88:
        raw -= 12
    return raw


def fixture(src, dest, tracks):
    proj = prepare(src, dest)
    for bank in proj.glob("bank*.work"):
        def mutate(data):
            for part in range(8):
                base = otp.PART_BASE + part * otp.PART_STRIDE + 9
                for t in tracks:
                    sig, tune, _ = TRACKS[t]
                    data[base + 0x22 + t] = 1                                  # FLEX, signed
                    data[base + 0x3c + 30 * t:base + 0x3f + 30 * t] = sig
                    data[base + 0x30 + 30 * t] = tune                          # PTCH / TUNE
            for p in range(16):
                for t in range(8):
                    at = otp.trac_off(p, t)
                    data[at:at + 8] = bytes(8)                                 # no trigs: only MIDI plays
        otp._bank_write(proj, int(bank.stem[4:]), mutate, guard=False)
    values = dict(MIDI_AUDIO_TRK_NOTE_IN=1, MIDI_AUTO_CHANNEL=10, MIDI_CLOCK_RECEIVE=0, MIDI_TRANSPORT_RECEIVE=0,
                  PATTERN_TEMPO_ENABLED=0, TEMPOx24=2880)
    values.update({f"MIDI_TRIG_CH{i + 1}": i for i in range(8)})
    for path in proj.glob("project.*"):
        raw = re.sub(rb"\[SAMPLE\].*?\[/SAMPLE\]\r?\n", b"", path.read_bytes(), flags=re.S)
        for key, value in values.items():
            raw, n = re.subn(rb"(?m)^" + key.encode() + rb"=[^\r\n]*", key.encode() + b"=" + str(value).encode(), raw)
            assert n == 1, key
        path.write_bytes(raw)
    return proj


def main():
    src = os.environ.get("OT_PROJECT")
    emu = ROOT / "out/emu/ot_emu"
    if not src:
        print("[SKIP] machine MIDI: set OT_PROJECT to a fresh project")
        return 0
    if not emu.exists():
        print("[SKIP] machine MIDI: no port (make emu-cf)")
        return 0
    have = remix_modules()
    if "CX OSC" not in have or not have & {"WAVE CF", "OCTA303"}:
        print("[SKIP] machine MIDI: the remix has no CX OSC beside WAVE CF or OCTA303")
        return 0
    tracks = [t for t, (_, _, key) in TRACKS.items() if key in have]
    OUT.mkdir(parents=True, exist_ok=True)
    proj = fixture(pathlib.Path(src), OUT / "project", tracks)
    card, _ = emu_card.stage_project(proj, "OCTABAM", "MIDI", tree=OUT / "tree")
    (OUT / "card.img").write_bytes(card)
    lines, at = [], 60
    for t in tracks:
        for note in NOTES:
            lines += [f"{at} {0x90 | t:02x} {note:02x} 64", f"{at + 40} {0x80 | t:02x} {note:02x} 00"]
            at += 80
    (OUT / "notes.midi").write_text("\n".join(lines) + "\n")
    watch = ";".join(f"{LOCKS + 32 * t:#x},1" for t in tracks)
    cmd = [str(emu), "--image", str(ROOT / "out/mainos_bus.bin"), "--card", str(OUT / "card.img"), "--set", "OCTABAM",
           "--project", "MIDI", "--sequencer", "--internal-clock", "--frames", str(at + 100), "--load-ms", "90000",
           "--midi", str(OUT / "notes.midi"), "--watch-mem", watch, "--mem-dump", f"{HELD:#x},8={OUT / 'held.bin'}"]
    with (OUT / "port.log").open("w") as log:
        r = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=900)
    text = (OUT / "port.log").read_text()
    assert r.returncode == 0 and "ILLEGAL" not in text, f"the port run failed ({OUT / 'port.log'})"
    fails = 0
    for t in tracks:
        got = [int(v[:2], 16) for v in re.findall(rf"\[{LOCKS + 32 * t:#x}\] <- 0x([0-9a-f]{{8}})", text)]
        exp = [want(t, n) for n in NOTES]
        ok = got == exp
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"T{t + 1} {TRACKS[t][2]}: notes {list(NOTES)} -> TUNE locks {got} "
              f"(want {exp})")
    held = (OUT / "held.bin").read_bytes()
    ok = all(held[t] == 0xFF for t in tracks)
    fails += not ok
    print(("PASS " if ok else "FAIL ") + f"every note released: held bytes {held[:3].hex()}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
