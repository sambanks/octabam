#!/usr/bin/env python3
"""CHORDS FACTORY under the ColdFire port: the saved chords, the tracks' chords, the trig mode.

    python3 tools/verify/verify_chords.py <remix>

A fresh project made by the image gets midi_fixture's MIDI tracks (track 1
on channel 1). Each run is a timed panel script from a fresh boot (MIDI,
then the keys below); the saved chords, the rows' state and the MIDI OUT are
read back at the end. The scale is OFF unless a run says so.

The saved chords' editor is EDIT KIT's CHORD FACTORY (FUNC + PART, RIGHT) in a remix
with MACHINE ARP, else MIDI NOTE SETUP's CHORD 01 row (FUNC + SRC, DOWN; again
past SCALE). Its knobs: SHPE STYL BASS ROOT (DEGR in a scale) OCT.

- src: SRC pressed again twice on MIDI NOTE: no page opens (stock's).
- setup / back / close: the editor open: its layer (the knobs, the trig keys,
  YES) pushed; back: UP to TRACK, A +4 (one step) and YES: CHAN applied as
  stock does (1 -> 2), the layer popped (with MACHINE ARP: LEFT, back on the
  scale); close: NO, every layer popped.
- build: SHPE five on (MIN7), ROOT two (D): chord 1 is Dm7 (50 53 57 60);
  trig 2, SHPE three (7), ROOT seven (G), STYL one (CNTR), BASS one (-1); then
  trig 2 held 1.5 s: that chord's four notes on channel 1 while held, off when
  let go; every note-on matched by its note-off.
- fill: YES with all sixteen empty: C major's triads in the first eight, its
  sevenths after; YES again changes nothing.
- keys: FUNC held, trigs 1, 5, 8: chord 1 is C major; STYL one on (CNTR): 43 48 52.
- trigs: in GRID RECORDING (REC), the bank's RAM after trigs 1-16 tapped in
  the editor is the RAM of the editor opened alone: the trig keys edit no step
  under it; control: the same taps with no page do change it (the measurement
  sees a trig edit).
- hold: one edit alone sounds for about a second.
- scale (SCALES, no MACHINE ARP): the SCALE row, A +1 (the Part's tonic, C#),
  B +1 (its scale, MAJOR), F +1 (HARM ON), then UP and YES on TRACK: they stay.
- scalepart (SCALES): the Part scale D Minor and the track following it, SCAL
  to the left: the track's KEY is OFF and its own.
- track (MACHINE ARP): NOTE SETUP's CHORD row, SHPE two on (MIN without a
  scale), CHROMATIC, trig 1 held and let go: three notes on, C minor, and
  their three note-offs; trackscale: under D Minor, SHPE one on (135), trig 5
  (E): E G Bb; off it (F#, trig 7): F A C, the scale's nearest note.
- keep (MACHINE ARP): then FUNC + YES in CHORD FACTORY: chord 1 is it, and sounds.

The rest have Dm7 and G7 (50 53 57 60, 50 53 55 59) in chords 1 and 2:

- mode: CHORDS chosen in FUNC + DOWN's list (DOWN three times): the trig mode
  is 2; trig 1 tapped sends Dm7's four notes on channel 1 and their four
  note-offs (stock's CHROMATIC note, once a voice); trig 2 held to the end
  sends G7's and leaves them on; the trig LEDs: 1 green, 2 yellow, the rest
  dark.
- collide: chord 2 holds D#m7 as 42 49 58 63 (F#3 and A#4, 16 apart: stock's
  CHROMATIC note keeps both in one cell, note % 16), CHORDS, trig 2 tapped:
  four note-ons and four note-offs, 42's included.
- leave: trig 1 held (Dm7) while FUNC + DOWN's list moves to CHROMATIC: the
  chord's four note-offs are sent (the release no longer reaches CHORDS).
- live: CHORDS, live recording (REC held, PLAY), trig 1 played on bar 1: the
  pattern's next passes play D F A C at that step on their own; the step's
  locks are NOTE 50, NOT2-4 64 + 3 / 7 / 10 (stock's recorder fed one event
  per voice, from a record of its own).
- pick: GRID RECORDING, trig 3 held, UP: the chooser opens (its window and
  layer); DOWN, YES: step 3's locks are G7's (NOTE 50, NOT2-4 67 69 73), in the
  bank's RAM and in its battery-backed copy; VEL and LEN as placing the trig
  left them (stock locks VEL 90, LEN none); the chooser closed, both layers
  popped once the trig is let go. Then trig 3 held and UP again: the window
  opens with G7 marked (the step's chord), and NO leaves the locks as they were.
- box / boxnone: CHORDS chosen, trig 1 played (Dm7, the chord last played),
  GRID RECORDING; with the chooser G7 on step 3, then Dm7 on step 1; then box
  holds trig 3: the CHORDS box on the screen shows step 3's chord, a name drawn
  right of the octave column; boxnone holds trig 2 (a step with no chord): no
  name.
- octave: CHORDS, FUNC + RIGHT (the keys' octave, as CHROMATIC's), trig 1: Dm7
  an octave above as built, 62 65 69 72.
- power: the mode run's CS1 holds "CHRD" (leave's, ending on CHROMATIC, zeros);
  booted again with that CS1 and the firmware's own power-up load (a power
  cycle), the trig mode is CHORDS (2) again: stock keeps it in DRAM and comes
  back in TRACKS.
- arp: CHORDS, ARP MODE turned on (encoder C on the ARP page), trig 1 held 3 s
  with the sequencer stopped: the arpeggiator plays the chord's notes one at a
  time (at least eight note-ons, only D F A C, not four at once): stock's
  arpeggiator takes the chord as keys held.
- harmpick, harmlive (with SCALES' HARM): pick's and live's scripts on a card
  whose MIDI track 1 has HARM ON and KEY D minor. The track plays keys in C, so
  the chooser writes the keys that play its chords (Dm7: NOTE 48, NOT2-4 68 71
  75; G7: NOTE 48, NOT2-4 68 69 73, its B on D minor's nearest, Bb) and live
  recording records them (Dm7 again); the recorded step replays D F A, and no
  key is heard as a pitch.

chords.work (STORE client 8): chord 1 of bank 1 as built, then SAVE PROJECT:
chords.work and chords.strd hold 'CHRD' version 1, 3584 bytes, their CRC-32 and
that chord; the saved card booted again has it back. The same with no save
writes no file. (With MACHINE ARP a Part's own chords are in arp.work:
verify_machine_arp_file.)

The engine's arithmetic is modules/chords/verify.py's (host tests).
"""
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/verify"))
sys.path.insert(0, str(ROOT / "tools/emu"))
sys.path.insert(0, str(ROOT / "tools/panel"))
from remix import registry  # noqa: E402
import emu_card  # noqa: E402
import midi_fixture  # noqa: E402
import page_port as vt  # noqa: E402
from panel_link import PanelLink  # noqa: E402
import lcd_view  # noqa: E402

FUNC, SRC, REC = 0x2d, 0x22, 0x29
PROJECT = "CHORDS"                         # the card's project
SLOT = 14                                   # sizeof(ChSlot): n, notes[4], root type inv spread oct lead mode degree flags
SLOTS = 16
BANK_RAM, BANK_SIZE = 0x400e21e0, 0x9b340   # bank 1's RAM (MIDI_TRACKS.md: B)
MODE_NOTES = 2
TWO = ((50, 53, 57, 60), (50, 53, 55, 59))   # Dm7, G7
HOLD_FRAMES_WANT = (0.7, 1.5)               # seconds an edit sounds: the calibration's window


def tap(t, code):
    return vt.tap(t, code)


def enc(t, n, d):
    return [(t, f"enc {n} {d & 0xff}")]


UP, DOWN, YES, NO = 0x33, 0x20, 0x31, 0x32


SCALE_ROW = [0]     # 1 when NOTE SETUP's SCALE row sits between TRACK and CHORD 01 (SCALES, no MACHINE ARP: main)
ARP = [0]           # 1 with MACHINE ARP: the editor is EDIT KIT's CHORD FACTORY
PART, LEFT, RIGHT = 0x1d, 0x34, 0x21


def setup(t0=2200):
    """MIDI NOTE SETUP opened (FUNC + SRC), its second row chosen."""
    return ([(t0, f"key {FUNC:#x} down")] + tap(t0 + 100, SRC) + [(t0 + 300, f"key {FUNC:#x} up")] + tap(t0 + 600, DOWN))


def chords(t0=2200):
    """The saved chords' editor opened."""
    return ([(t0, f"key {FUNC:#x} down")] + tap(t0 + 100, PART) + [(t0 + 300, f"key {FUNC:#x} up")]
            + tap(t0 + 700, RIGHT)) if ARP[0] else setup(t0) + [(t0 + 850, "scale-row down")]


def turn(t, n, d):
    """d detents of encoder n, 60 ms apart."""
    return [(t + 60 * k, f"enc {n} {4 if d > 0 else 0xfc}") for k in range(abs(d))]


def mode_keys(t0, downs=3):
    """FUNC + DOWN's list, `downs` down: CHORDS (2, CHROMATIC)."""
    return ([(t0, f"key {FUNC:#x} down")] + [x for k in range(downs) for x in tap(t0 + 200 + 300 * k, DOWN)]
            + [(t0 + 1200, f"key {FUNC:#x} up")])


def scale_rows(lines):
    """The "scale-row" lines: an UP or DOWN tap past the SCALE row when the remix has one, else nothing."""
    out = []
    for t, x in lines:
        if x.startswith("scale-row "):
            if SCALE_ROW[0]:
                out += tap(t, UP if x.endswith("up") else DOWN)
        else:
            out.append((t, x))
    return out


RUNS = {}


def runs(scales):
    build = turn(3400, 0, 5) + turn(3800, 3, 2)                                     # MIN7 on D
    RUNS.update({
        "src": tap(2200, SRC) + tap(2700, SRC),
        "setup": chords(),
        "back": chords() + (tap(3400, LEFT) if ARP[0] else
                            tap(3400, UP) + [(3550, "scale-row up")] + enc(3700, 0, 4) + tap(4000, YES)),
        "close": chords() + tap(3400, NO),
        "build": chords() + build + tap(4200, 0x01) + turn(4600, 0, 3) + turn(4900, 3, 7) + turn(5400, 1, 1)
        + turn(5500, 2, 1) + [(7000, "key 0x01 down"), (8500, "key 0x01 up")],
        "fill": chords() + tap(3400, YES) + tap(3800, YES),
        "keys": chords() + [(3400, f"key {FUNC:#x} down")] + tap(3600, 0x00) + tap(3900, 0x04) + tap(4200, 0x07)
        + [(4400, f"key {FUNC:#x} up")] + turn(4700, 1, 1),
        "open": tap(2100, REC) + chords(),
        "trigs": tap(2100, REC) + chords() + [x for k in range(16) for x in tap(3400 + 200 * k, k)],
        "control": tap(2100, REC) + [x for k in range(16) for x in tap(3400 + 200 * k, k)],
        "hold": chords() + enc(3400, 0, 4) + [(8000, "wait")],
    })
    if scales and not ARP[0]:
        RUNS["scale"] = (setup() + turn(3200, 0, 1) + turn(3500, 1, 1) + turn(3800, 5, 1) + tap(4100, UP) + tap(4400, YES))
    if scales:
        RUNS["scalepart"] = setup() + turn(3500, 3 if ARP[0] else 2, -1)
    if ARP[0]:
        note = tap(4000, NO) + mode_keys(4500, 2)
        RUNS["track"] = setup() + turn(3400, 0, 2) + note + tap(6500, 0x00) + [(7500, "wait")]
        RUNS["trackscale"] = setup() + turn(3400, 0, 1) + note + tap(6500, 0x04) + tap(7000, 0x06) + [(8000, "wait")]
        RUNS["keep"] = (setup() + turn(3400, 0, 2) + note + tap(6500, 0x00) + chords(7000)
                        + [(8200, f"key {FUNC:#x} down")] + tap(8400, YES) + [(8700, f"key {FUNC:#x} up")])
    RUNS["mode"] = (mode_keys(2600) + tap(5000, 0x00) + [(6000, "key 0x01 down"), (7400, "wait")])
    RUNS["arp"] = (mode_keys(2600) + tap(4200, 0x23) + enc(4600, 2, 8) + enc(4900, 2, 8)
                   + [(6400, "key 0x00 down"), (9400, "key 0x00 up")])
    # trig 1 held while FUNC + UP leaves CHORDS for CHROMATIC: Dm7's notes end there, not at the release
    RUNS["leave"] = (mode_keys(2600) + [(4400, "key 0x00 down"), (5000, f"key {FUNC:#x} down")] + tap(5200, 0x20)
                     + tap(5500, 0x33) + [(5900, f"key {FUNC:#x} up"), (6900, "key 0x00 up")])
    RUNS["collide"] = mode_keys(2600) + [(5000, "key 0x01 down"), (6000, "key 0x01 up")]


POKED = ("mode", "arp", "leave", "live", "octave", "pick", "harmpick", "harmlive", "box", "boxnone")   # Dm7, G7


COLLIDE = [42, 49, 58, 63]
LATER = {}


LATER["live"] = ([(2600, f"key {FUNC:#x} down")] + tap(2800, 0x20) + tap(3100, 0x20) + tap(3400, 0x20)
                + [(3800, f"key {FUNC:#x} up"), (4500, "key 0x29 down")] + tap(4700, 0x28)
                + [(5000, "key 0x29 up"), (5600, "key 0x00 down"), (5900, "key 0x00 up"), (16000, "wait")])
# CHORDS, FUNC + RIGHT (the MIDI keys' octave 4 -> 5), trig 1: Dm7 an octave up
LATER["octave"] = ([(2600, f"key {FUNC:#x} down")] + tap(2800, 0x20) + tap(3100, 0x20) + tap(3400, 0x20)
                  + [(3800, f"key {FUNC:#x} up"), (4400, f"key {FUNC:#x} down")] + tap(4600, 0x21)
                  + [(4900, f"key {FUNC:#x} up")] + tap(5600, 0x00) + [(6600, "wait")])
MIDI_TRACK1 = BANK_RAM + 0x48d0                    # pattern 1's MIDI track 1 (STEP_LOCKS.md)
CS1_TRACK1 = 0x1001614e + 0x48d0                   # its battery-backed copy
LATER["pick"] = (tap(2600, 0x29) + [(3200, "key 0x02 down")] + tap(3600, 0x33) + tap(4200, 0x20) + tap(4600, 0x31)
                + [(5200, "key 0x02 up"), (6000, "key 0x02 down")] + tap(6400, 0x33) + tap(6900, 0x32)
                + [(7400, "key 0x02 up")])
BOX = ([(2600, f"key {FUNC:#x} down")] + tap(2800, 0x20) + tap(3100, 0x20) + tap(3400, 0x20)
       + [(3800, f"key {FUNC:#x} up")] + tap(4200, 0x00) + tap(4800, REC)
       + [(5400, "key 0x02 down")] + tap(5800, 0x33) + tap(6300, 0x20) + tap(6700, 0x31) + [(7300, "key 0x02 up")]
       + [(8000, "key 0x00 down")] + tap(8400, 0x33) + tap(8900, 0x33) + tap(9300, 0x31) + [(9900, "key 0x00 up")])
LATER["box"] = BOX + [(10600, "key 0x02 down"), (12000, "wait")]      # step 3: G7
LATER["boxnone"] = BOX + [(10600, "key 0x01 down"), (12000, "wait")]  # step 2: no chord
EXTRA = {"mode": ("--serial-out", "mode-panel")}
TRIG_MODE = 0x460d16f0
PARTS_CS1, PARTS_CS1_SIZE = 0x100a4ece, 25288   # the working Parts' battery-backed copy (PARTS.md 1)
M1_CHAN = 0x4e2                                 # Part 1's MIDI track 1 CHAN in it
CS1_MODE = 0x100f859c                       # adapter.c: "CHRD" while MIDI's trig mode is CHORDS


def run(out, image, sym, name, script_lines, card=None, extra=()):
    script = out / f"{name}.script"
    script_lines = scale_rows(script_lines)
    lines = [x for x in script_lines if x[1] != "wait"] + [x for x in script_lines if x[1] == "wait"][:0]
    last = max(t for t, _x in script_lines)
    lines.append((last, "key 0x32 up"))     # a harmless line at the end time (the script quits 1.5 s after)
    vt.page_script(script, sorted(lines))
    dumps = [f"{sym['ch_bank']:#x},{SLOT * SLOTS * 16}={out}/{name}.bank",
             f"{sym['ch_ns_on']:#x},4={out}/{name}.nson", f"{sym['ch_ns_pushed']:#x},1={out}/{name}.nspushed",
             f"{sym['ch_ns_row']:#x},1={out}/{name}.nsrow"]
    if ARP[0]:
        dumps.append(f"{sym['ar_set']:#x},324={out}/{name}.arset")
    if name in ("scalepart", "trackscale"):         # bank 1 Part 1: D Minor (ID 6), every track following it
        extra = ("--poke", f"{sym['sc_alib']:#x}=6;{sym['sc_alib'] + 1:#x}=2;{sym['sc_own']:#x}=0xc0;"
                           f"{sym['sc_own'] + 1:#x}=0"
                 + (f";{sym['ar_set'] + 66:#x}=2" if ARP[0] else ""))         # as on a new track: AR_F_STAY
    if name in ("scale", "scalepart"):
        dumps.append(f"{sym['sc_alib']:#x},2={out}/{name}.alib")
        dumps.append(f"{sym['sc_own']:#x},2={out}/{name}.own")
    if name in ("back", "scale", "scalepart"):
        dumps.append(f"{PARTS_CS1:#x},{PARTS_CS1_SIZE}={out}/{name}.parts")
    if name == "mode":
        dumps.append(f"{TRIG_MODE:#x},4={out}/{name}.trigmode")
        dumps.append(f"0x10000000,0x100000={out}/{name}.cs1all")      # the power cycle's CS1 (power())
    if name == "leave":
        dumps.append(f"{CS1_MODE:#x},4={out}/{name}.cs1mode")
    if name.startswith("harm"):
        card = out / "harm.img"
    if name in POKED:
        extra = ("--poke", ";".join(f"{sym['ch_bank'] + SLOT * i + k:#x}={v}" for i, notes in enumerate(TWO)
                                    for k, v in enumerate((4, *notes))))
    if name in ("pick", "harmpick") or name.startswith("box"):
        dumps.append(f"{MIDI_TRACK1:#x},{0x30 + 64 * 32}={out}/{name}.trk")
        dumps.append(f"{CS1_TRACK1:#x},{0x30 + 64 * 32}={out}/{name}.cs1")
        if "pick" not in name:
            extra += ("--lcd", str(out / f"{name}.lcd"))
        for k in ("ch_pk_win", "ch_up_pushed", "ch_pk_pushed"):
            dumps.append(f"{sym[k]:#x},1={out}/{name}.{k}")
    if name in ("live", "octave", "harmlive"):
        dumps.append(f"{MIDI_TRACK1:#x},{0x30 + 64 * 32}={out}/{name}.trk")
    if name == "collide":
        b = sym["ch_bank"] + SLOT                   # slot 2 of bank 1: n, the notes, mode EDIT
        extra = ("--poke", ";".join([f"{b:#x}=4"] + [f"{b + 1 + i:#x}={n}" for i, n in enumerate(COLLIDE)]
                                    + [f"{b + 11:#x}={MODE_NOTES}"]))
    if name in ("open", "trigs", "control"):
        dumps.append(f"{BANK_RAM:#x},{BANK_SIZE}={out}/{name}.ram")
    cmd = [str(ROOT / "out/emu/ot_emu"), "--image", str(image), "--card", str(card or out / "card.img"),
           "--set", "OCTABAM", "--project", PROJECT, "--load-ms", "90000", "--mkii",
           "--live-script", str(script), "--mem-dump", ";".join(dumps), "--midi-out", str(out / f"{name}.midi"),
           *[str(out / x) if x.endswith("-panel") else x for x in (*EXTRA.get(name, ()), *extra)]]
    with (out / f"{name}.log").open("w") as f:
        rc = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
    return rc


def harm_fixture(source, dest):
    """The project with MIDI track 1 on HARM ON (setup record +5) and KEY D minor (+0x11) in every Part."""
    from hw import ot_project as otp
    shutil.copytree(source, dest)
    for path in dest.glob("bank*.work"):
        def mutate(data):
            for part in range(otp.NPARTS_ALL):
                setup = otp.PART_BASE + part * otp.PART_STRIDE + 9 + 0x4E2
                data[setup + 5] = 1
                data[setup + 0x11] = 6
        otp._bank_write(dest, int(path.stem[4:]), mutate, guard=False)


def slot(bank, i, b=0):
    s = bank[(b * SLOTS + i) * SLOT:(b * SLOTS + i + 1) * SLOT]
    return {"notes": list(s[1:1 + s[0]]), "root": s[5], "type": s[6], "inv": s[7], "spread": s[8], "oct": s[9],
            "lead": s[10], "mode": s[11], "degree": s[12], "flags": s[13]}


def frames(path):
    """[(frame, byte)] from ot_emu's .frames file."""
    out = []
    for line in path.read_text().split("\n"):
        if line.strip():
            f, b = line.split()
            out.append((int(f), int(b, 16)))
    return out


def timed_notes(path):
    """[(frame, kind, ch, note)] from the bytes and their frames (no running status from stock's sender
    in a 3-byte send; status bytes restart a message)."""
    out, status, data, at = [], None, [], 0
    for f, b in frames(path):
        if b >= 0xf8:
            continue
        if b & 0x80:
            status, data, at = b, [], f
            continue
        if status is None:
            continue
        data.append(b)
        if len(data) == 2:
            if status & 0xf0 in (0x80, 0x90):
                out.append((at, "on" if status & 0xf0 == 0x90 and data[1] else "off", (status & 15) + 1, data[0]))
            data = []
    return out


def step_frames(out, image, sym):
    """Frames per sequencer step at 120 BPM: a plain run (page_port.play), track 1's trigs on
    steps 2 and 4."""
    vt.play(out, image, "clock", "", PROJECT)
    ons = [f for f, kind, ch, _n in timed_notes(out / "clock.midi.frames") if kind == "on" and ch == 1]
    firsts = []
    for f in ons:                           # a trig's voices go out together: keep each trig's first
        if not firsts or f - firsts[-1] > 50:
            firsts.append(f)
    return (firsts[1] - firsts[0]) / 2 if len(firsts) >= 2 else None


def persist(out, image, sym):
    d = out / "persist"
    d.mkdir()
    edits = scale_rows(chords()) + turn(3400, 0, 5) + turn(3800, 3, 2) + tap(4200, NO)      # closed before the save
    save, t = [], 4600
    for key, gap in ((0x1c, 1000), (0x21, 700), (0x20, 500), (0x31, 1100), (0x31, 30000)):
        save += tap(t, key)
        t += 40 + gap
    save += tap(t, 0x32)
    want = {"notes": [50, 53, 57, 60], "root": 2, "type": 4, "mode": MODE_NOTES}

    def boot(tag, card, lines, keep):
        script = d / f"{tag}.script"
        vt.page_script(script, lines)
        cmd = [ROOT / "out/emu/ot_emu", "--image", image, "--card", card, "--set", "OCTABAM", "--project", PROJECT,
               "--load-ms", "90000", "--mkii", "--live-script", script,
               "--mem-dump", f"{sym['ch_bank']:#x},{SLOT * SLOTS * 16}={d / (tag + '.bank')}"]
        if keep:
            cmd += ["--card-out", d / f"{tag}.img"]
        with open(d / f"{tag}.log", "w") as f:
            return subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode

    bad = []
    with ThreadPoolExecutor(2) as pool:
        rc = list(pool.map(lambda a: boot(*a), (("saved", out / "card.img", edits + save, True),
                                                ("unsaved", out / "card.img", edits, True))))
    if rc != [0, 0]:
        bad.append(f"the save and the unsaved run exited {rc}")
    files = emu_card.extract_image((d / "saved.img").read_bytes())
    for ext in ("work", "strd"):
        f = next((v for k, v in files.items() if k.lower().endswith(f"/{PROJECT.lower()}/chords.{ext}")), b"")
        pay = f[16:]
        ok = (len(f) == 16 + 3584 and f[:12] == b"CHRD\0\0\0\1\0\0\x0e\0"
              and struct.unpack(">I", f[12:16])[0] == zlib.crc32(pay)
              and list(pay[0:5]) == [4, 50, 53, 57, 60] and pay[5] == 2 and pay[6] == 4)
        if not ok:
            bad.append(f"chords.{ext}: {len(f)} B {f[:16].hex()} slot 1 {list(pay[:SLOT])}")
    uf = emu_card.extract_image((d / "unsaved.img").read_bytes())
    if any(k.lower().endswith(f"/{PROJECT.lower()}/chords.work") for k in uf):
        bad.append("the unsaved run wrote chords.work")
    rc = boot("reboot", d / "saved.img", [(2200, "key 0x32 down"), (2240, "key 0x32 up")], False)
    s = slot((d / "reboot.bank").read_bytes(), 0)
    if rc or any(s[k] != v for k, v in want.items()):
        bad.append(f"reboot: exited {rc}, slot 1 {s}")
    print(f"  [{'FAIL' if bad else 'PASS'}] verify_chords: chords.work (SAVE PROJECT writes .work and .strd; "
          f"the saved card boots it back; no save, no file)")
    for line in bad:
        print(f"      {line}")
    return bool(bad)


def power(out, image):
    """A power cycle after the mode run: its CS1, the firmware's own power-up
    load. Stock keeps the trig mode in DRAM (TRACKS after a power-up); CHORDS
    comes back from its CS1 bytes."""
    bad = []
    cs1 = (out / "mode.cs1all").read_bytes()
    if cs1[CS1_MODE - 0x10000000:CS1_MODE - 0x10000000 + 4] != b"CHRD":
        bad.append(f"mode: CS1 {CS1_MODE:#x} holds {cs1[CS1_MODE - 0x10000000:][:4].hex()}, want CHRD")
    if (out / "leave.cs1mode").read_bytes() != bytes(4):
        bad.append(f"leave (CHROMATIC): CS1 {CS1_MODE:#x} holds {(out / 'leave.cs1mode').read_bytes().hex()}, want 0")
    script = out / "power.script"
    vt.page_script(script, [(4000, "key 0x32 down"), (4040, "key 0x32 up")], midi=False)   # MIDI mode comes back from CS1
    cmd = [str(ROOT / "out/emu/ot_emu"), "--image", str(image), "--card", str(out / "card.img"),
           "--set", "OCTABAM", "--project", PROJECT, "--load-ms", "90000", "--mkii", "--boot-load",
           "--cs1-in", str(out / "mode.cs1all"), "--live-script", str(script),
           "--mem-dump", f"{TRIG_MODE:#x},4={out}/power.trigmode;0x80000012,4={out}/power.midimode"]
    with (out / "power.log").open("w") as f:
        rc = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
    mode = int.from_bytes((out / "power.trigmode").read_bytes(), "big") if (out / "power.trigmode").exists() else -1
    midi = int.from_bytes((out / "power.midimode").read_bytes(), "big") if (out / "power.midimode").exists() else -1
    if rc or mode != 2 or not midi:
        bad.append(f"power: exited {rc}, MIDI mode {midi}, trig mode {mode}; want MIDI, 2 (CHORDS)")
    print(f"  [{'FAIL' if bad else 'PASS'}] verify_chords: power (CHORDS kept over a power cycle, CS1)")
    for line in bad:
        print(f"      {line}")
    return bool(bad)


def main():
    remix, only = sys.argv[1], sys.argv[2:]                # further arguments: only those runs
    mods = registry.remix(remix).modules
    ARP[0] = int("MACHINE ARP" in mods)
    SCALE_ROW[0] = int("SCALES" in mods and not ARP[0])
    runs("SCALES" in mods)
    RUNS.update(LATER)
    if "CHORDS FACTORY" not in mods:
        return 0
    out = ROOT / "out/chords"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1")
    subprocess.run([sys.executable, "tools/build/build_bus.py"], cwd=ROOT, env=env,
                   stdout=subprocess.DEVNULL, check=True)
    image = out / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    nm = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    sym = {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [A-Za-z] ((?:ch|sc|ar)_\w+)$", nm, re.M)}
    midi_fixture.fixture(vt.fresh(out, image), out / "project")
    card, _ = emu_card.stage_project(out / "project", "OCTABAM", PROJECT, tree=out / "tree")
    (out / "card.img").write_bytes(card)
    if "SCALES" in mods:
        harm_fixture(out / "project", out / "harm")
        card, _ = emu_card.stage_project(out / "harm", "OCTABAM", PROJECT, tree=out / "harmtree")
        (out / "harm.img").write_bytes(card)
        RUNS.update(harmpick=RUNS["pick"], harmlive=RUNS["live"])

    for name in [x for x in RUNS if only and x not in only]:
        del RUNS[name]
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        rcs = dict(zip(RUNS, pool.map(lambda kv: run(out, image, sym, *kv), RUNS.items())))
        clock = pool.submit(step_frames, out, image, sym)
        step = clock.result()

    fails = 0
    for name in RUNS:
        bad = [] if rcs[name] == 0 and "ended on quit" in (out / f"{name}.log").read_text() else [
            f"the run exited {rcs[name]} or the script did not end"]
        bank = (out / f"{name}.bank").read_bytes()
        if ARP[0]:
            own = (out / f"{name}.arset").read_bytes()
            if own[96]:
                bank = own[100:]                    # the Part's own sixteen
        nson = int.from_bytes((out / f"{name}.nson").read_bytes(), "big")
        nspushed, nsrow = (out / f"{name}.nspushed").read_bytes()[0], (out / f"{name}.nsrow").read_bytes()[0]
        notes = timed_notes(out / f"{name}.midi.frames") if (out / f"{name}.midi.frames").exists() else []
        if name == "src" and nspushed:
            bad.append("SRC again on MIDI NOTE opened NOTE SETUP's list")
        if name == "setup" and (not nson or (not ARP[0] and (nspushed != 1 or nsrow != 1 + SCALE_ROW[0]))):
            bad.append(f"the editor: ch_ns_on {nson}, NOTE SETUP's list {nspushed}, row {nsrow}")
        if name == "back" and ARP[0] and nson:
            bad.append("LEFT: the editor still has the keys")
        if name == "back" and not ARP[0]:
            chan = (out / "back.parts").read_bytes()[M1_CHAN]
            if nson or nspushed != 1 or nsrow != 0 or chan != 2:
                bad.append(f"TRACK row: ch_ns_on {nson}, list pushed {nspushed}, row {nsrow}, M1 CHAN {chan}; "
                           "want 0, 1, 0, 2 (channel 1 -> 2: A turned and YES, as stock)")
        if name == "scale":
            rec = (out / "scale.parts").read_bytes()[M1_CHAN:M1_CHAN + 0x12]
            alib = (out / "scale.alib").read_bytes()
            if nspushed != 1 or nsrow != 0 or alib != b"\1\1" or rec[5] != 1:
                bad.append(f"SCALE row: list pushed {nspushed}, row {nsrow}, the Part scale {alib.hex()} HARM {rec[5]}; "
                           "want 1, 0, 0101 (MAJOR on C#), HARM 1 kept through YES")
        if name == "scalepart":
            key = (out / "scalepart.parts").read_bytes()[M1_CHAN + 0x11]
            own, alib = (out / "scalepart.own").read_bytes(), (out / "scalepart.alib").read_bytes()
            if key or not own[1] & 1 or alib != b"\6\2":
                bad.append(f"SCAL OFF: M1 KEY {key}, own {own.hex()}, the Part scale {alib.hex()}; want 0, bit 0, 0602")
        if name in ("track", "trackscale", "keep"):
            ons = [n for _f, k, c, n in notes if k == "on" and c == 1]
            offs = [n for _f, k, c, n in notes if k == "off" and c == 1]
            want = [52, 55, 58, 53, 57, 60] if name == "trackscale" else [48, 51, 55] * (2 if name == "keep" else 1)
            if [n % 12 for n in ons] != [n % 12 for n in want] or sorted(ons) != sorted(offs) or ons != sorted(ons[:3]) + sorted(ons[3:]):
                bad.append(f"the CHROMATIC keys sent {ons}, off {offs}; want {want}, by octaves")
            if name == "keep" and slot(bank, 0)["notes"] != ons[:3]:
                bad.append(f"FUNC + YES: chord 1 {slot(bank, 0)}; want {ons[:3]}")
        if name == "fill":
            got = [slot(bank, i)["notes"] for i in range(16)]
            want = [[48, 52, 55], [50, 53, 57], [52, 55, 59], [53, 57, 60], [55, 59, 62], [57, 60, 64], [59, 62, 65],
                    [60, 64, 67]]
            if got[:8] != want or [len(n) for n in got[8:]] != [4] * 8 or got[8] != [48, 52, 55, 59]:
                bad.append(f"YES filled {got}")
        if name == "close" and (nson or nspushed):
            bad.append(f"NO: ch_ns_on {nson}, list pushed {nspushed}; want every layer popped")
        if name == "build":
            s1, s2 = slot(bank, 0), slot(bank, 1)
            if s1["notes"] != [50, 53, 57, 60] or (s1["root"], s1["type"], s1["mode"]) != (2, 4, MODE_NOTES):
                bad.append(f"chord 1 {s1}; want Dm7 50 53 57 60")
            if {n % 12 for n in s2["notes"]} != {7, 11, 2, 5} or len(s2["notes"]) != 4 or s2["root"] != 7:
                bad.append(f"chord 2 {s2}; want G7 in four notes")
            held = [x for x in notes if x[0] >= 0]
            # the last four note-ons are the held trig's, on channel 1, and each is let go after
            ons = [x for x in held if x[1] == "on"]
            last = ons[-4:]
            if sorted(n for _f, _k, _c, n in last) != s2["notes"] or any(c != 1 for _f, _k, c, _n in last):
                bad.append(f"the held trig sent {last}; want chord 2 on ch 1")
            open_ = {}
            for f, kind, ch, n in held:
                if kind == "on":
                    if (ch, n) in open_:
                        bad.append(f"ch {ch} note {n} on twice")
                    open_[ch, n] = f
                elif open_.pop((ch, n), None) is None:
                    bad.append(f"ch {ch} note-off {n} with no note-on")
            if open_:
                bad.append(f"notes left on: {sorted(open_)}")
            if last and step:
                offs = [f for f, k, c, n in held if k == "off" and n == last[0][3] and f > last[0][0]]
                if offs:
                    secs = (offs[0] - last[0][0]) / step * 0.125
                    if not 1.2 <= secs <= 1.8:
                        bad.append(f"the trig held 1.5 s sounded {secs:.2f} s")
        if name == "keys":
            s1 = slot(bank, 0)
            if s1["notes"] != [43, 48, 52]:
                bad.append(f"chord 1 {s1}; want 43 48 52")
        if name == "trigs":
            a, b = (out / "open.ram").read_bytes(), (out / "trigs.ram").read_bytes()
            diff = [i for i in range(len(a)) if a[i] != b[i]]
            if diff:
                bad.append(f"{len(diff)} bank bytes differ after the trig keys, first at {BANK_RAM + diff[0]:#x}")
        if name == "control":
            a, b = (out / "open.ram").read_bytes(), (out / "control.ram").read_bytes()
            if a == b:
                bad.append("the trig keys tapped in GRID RECORDING with no page changed no bank byte")
        if name == "hold":
            ons = [x for x in notes if x[1] == "on"]
            offs = [x for x in notes if x[1] == "off"]
            if len(ons) != 3 or len(offs) != 3 or not step:
                bad.append(f"the edit sent {notes}; want a triad on, then off")
            else:
                secs = (offs[0][0] - ons[0][0]) / step * 0.125
                print(f"      hold: {offs[0][0] - ons[0][0]} frames, a step {step:.0f}: {secs:.2f} s")
                if not HOLD_FRAMES_WANT[0] <= secs <= HOLD_FRAMES_WANT[1]:
                    bad.append(f"an edit sounds {secs:.2f} s; want {HOLD_FRAMES_WANT}")
        if name == "mode":
            mode = int.from_bytes((out / "mode.trigmode").read_bytes(), "big")
            if mode != 2:
                bad.append(f"the trig mode is {mode}, want 2 (CHORDS)")
            tail = [(k, c, n) for _f, k, c, n in notes][-12:]
            dm7, g7 = [50, 53, 57, 60], [50, 53, 55, 59]
            want = ([("on", 1, n) for n in dm7], [("off", 1, n) for n in dm7], [("on", 1, n) for n in g7])
            got = (sorted(tail[0:4]), sorted(tail[4:8]), sorted(tail[8:12]))
            if got != want:
                bad.append(f"the trig keys sent {tail}; want Dm7 on, off, then G7 on")
            link = PanelLink()
            stream = out / "mode-panel.a"
            if stream.exists():
                link.feed(stream.read_bytes())
            colours = {(15, 15): "Y", (15, 0): "R", (0, 0): ".", (0, 15): "G"}
            leds = "".join(colours.get((link.leds.get(2 * k, 0), link.leds.get(2 * k + 1, 0)), "?")
                           for k in range(16))
            if leds != "GY" + "." * 14:
                bad.append(f"the trig LEDs {leds}; want GY then dark")
        if name == "pick":
            for tag in ("trk", "cs1"):
                trk = (out / f"pick.{tag}").read_bytes()
                lk = list(trk[0x30 + 32 * 2:0x30 + 32 * 2 + 6])
                if lk[0] != 50 or lk[3:6] != [67, 69, 73] or lk[1:3] != [90, 0xff]:
                    bad.append(f"step 3's locks ({tag}) {lk}; want NOTE 50, NOT2-4 67 69 73 (G7)")
            heard = sorted(n for _f, k, c, n in notes if k == "on" and c == 1)
            if heard != [50, 53, 55, 59]:
                bad.append(f"DOWN in the chooser sounded {heard}; want G7 (50 53 55 59) once")
            left = {k: (out / f"pick.{k}").read_bytes()[0] for k in ("ch_pk_win", "ch_up_pushed", "ch_pk_pushed")}
            if any(left.values()):
                bad.append(f"after the trig was let go: {left}; want the chooser closed and both layers popped")
        if name == "harmpick":
            trk = (out / "harmpick.trk").read_bytes()
            lk = list(trk[0x30 + 32 * 2:0x30 + 32 * 2 + 6])
            if lk[0] != 48 or lk[3:6] != [68, 69, 73]:
                bad.append(f"HARM ON, D minor: step 3's locks {lk}; want NOTE 48, NOT2-4 68 69 73 (G7's keys)")
        if name == "harmlive":
            trk = (out / "harmlive.trk").read_bytes()
            steps = [s for s in range(64) if trk[0x30 + 32 * s] == 48]
            locks = [list(trk[0x30 + 32 * s:0x30 + 32 * s + 6]) for s in steps]
            bars = {}
            for f, k, c, n in notes:
                if k == "on" and c == 1:
                    bars.setdefault(f, set()).add(n)
            replays = [f for f, ns in bars.items() if {50, 53, 57} <= ns]
            stray = sorted({n for ns in bars.values() for n in ns} & {48, 52, 55, 59})     # Dm7's keys as pitches
            if len(steps) != 1 or locks[0][3:6] != [68, 71, 75]:
                bad.append(f"HARM ON: the recorded steps {steps}, locks {locks}; want one step NOTE 48, "
                           f"NOT2-4 68 71 75 (Dm7's keys)")
            if len(replays) < 2 or stray:
                bad.append(f"HARM ON: D F A heard together {len(replays)} time(s), other notes {stray}; want the "
                           f"played one and a replay, no key heard as a pitch")
        if name.startswith("box"):
            trk = (out / f"{name}.trk").read_bytes()
            locks = [[trk[0x30 + 32 * s]] + list(trk[0x30 + 32 * s + 3:0x30 + 32 * s + 6]) for s in (0, 2)]
            if locks != [[50, 67, 71, 74], [50, 67, 69, 73]]:
                bad.append(f"steps 1 and 3 locks (NOTE, NOT2-4) {locks}; want Dm7 then G7 placed by the chooser")
            rows = lcd_view.screen((out / f"{name}.lcd").read_bytes())
            named = any(rows[y][x] for y in range(63 - 20, 63 - 9) for x in range(80, 117))   # right of the octave column
            if named != (name == "box"):
                bad.append(f"the box: a chord name drawn {named}; want {name == 'box'} (the held step's chord, "
                           f"not the last played)")
        if name == "live":
            trk = (out / "live.trk").read_bytes()
            steps = [s for s in range(64) if trk[0x30 + 32 * s] == 50]
            locks = [list(trk[0x30 + 32 * s:0x30 + 32 * s + 6]) for s in steps]
            bars = {}
            for f, k, c, n in notes:
                if k == "on" and c == 1 and n in (50, 53, 57):
                    bars.setdefault(f, set()).add(n)
            replays = [f for f, ns in bars.items() if ns == {50, 53, 57}]
            if len(steps) != 1 or locks[0][3:6] != [67, 71, 74]:
                bad.append(f"the recorded steps {steps}, locks {locks}; want one step NOTE 50, NOT2-4 67 71 74")
            if len(replays) < 2:
                bad.append(f"D F A heard together {len(replays)} time(s); want the played one and a replay")
        if name == "octave":
            ons = sorted(n for _f, k, c, n in notes if k == "on" and c == 1)
            if ons != [62, 65, 69, 72]:
                bad.append(f"trig 1 after FUNC + RIGHT sent {ons}; want Dm7 an octave up, 62 65 69 72")
        if name == "collide":
            ons = sorted(n for _f, k, c, n in notes if k == "on" and c == 1)
            offs = sorted(n for _f, k, c, n in notes if k == "off" and c == 1)
            if ons != COLLIDE or offs != COLLIDE:
                bad.append(f"trig 2 sent on {ons}, off {offs}; want {COLLIDE} both")
        if name == "leave":
            tail = [(k, n) for _f, k, c, n in notes if c == 1][-8:]
            if sorted(tail[:4]) != [("on", n) for n in (50, 53, 57, 60)] or \
                    sorted(tail[4:]) != [("off", n) for n in (50, 53, 57, 60)]:
                bad.append(f"the held chord as the mode changed: {tail}; want Dm7 on then off")
        if name == "arp":
            ons = [n for _f, k, _c, n in notes if k == "on"]
            tail = ons[-16:]
            moves = {(b > a) - (b < a) for a, b in zip(tail, tail[1:])}
            if len(ons) < 12 or set(tail) != {50, 53, 57, 60} or moves != {1, -1}:
                bad.append(f"the held chord under ARP sent {ons[-16:]}; want D F A C one at a time")
        if name == "control" and nson:
            bad.append("the editor opened by itself")
        if name == "open" and not nson:
            bad.append("the editor did not take the keys")
        print(f"  [{'FAIL' if bad else 'PASS'}] verify_chords {remix}: {name}")
        for line in bad[:8]:
            print(f"      {line}")
        fails += bool(bad)
    fails += 0 if ARP[0] or only else persist(out, image, sym)
    fails += 0 if only else power(out, image)
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
