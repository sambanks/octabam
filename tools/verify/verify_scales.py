#!/usr/bin/env python3
"""SCALES: the catalogue, the chooser, ARP SETUP's KEY, the snapped notes and
the CHROMATIC trig keys.

The model here is built from music, not from the module's tables: each
family's modes are the rotations of its parent scale's semitones (MAJOR,
MELODIC MINOR, HARMONIC MINOR, HARMONIC MAJOR, DOUBLE HARMONIC, PENTATONIC),
the others are their semitone lists; SCALE QUANTIZER's 24 scales are the
lists of its README. The KEY values are stock's (1..24: tonic (v-1)/2,
Minor when v is even) and MIDI SCALES' (25..84: DOR PHR LYD MIX LOC per
tonic).

1. The linked code (unicorn, the image's own bytes): every ID's mask,
   family, names; sc_snap for every ID x tonic x note (nearest, ties
   downward); sc_track for every KEY x sc_lib ID (an ID holds while the
   KEY is OFF or the Major / Minor that stands for it); the installed output
   detour on eight tracks; the installed encoder's change for every KEY x
   ID x movement; the formatter's two strings.
2. Under the port, MKI and MKII:
   - the trig LEDs (panel stream) for every KEY 0..84, every ID 8..52 on a
     tonic, SCALE QUANTIZER's SCALE / ROOT on an audio track when the remix
     has it, a KEY / ROOT turned while CHROMATIC is shown;
   - the chooser from ARP SETUP's keys: encoder F pushed opens its window on
     the families, DOWN / YES pick each of the 52 scales, RIGHT enters a
     family and LEFT goes back; the KEY in the Part, the CS1 mirror and
     the live copy, the ID in sc_lib, the setup record's +0x12 untouched;
     reopened, YES YES keeps the scale; NO keeps it; F turned while pushed
     opens nothing; CTRL1 SETUP's YES keeps the scale. The Part's window on FUNC + F, or with MACHINE ARP (whose
     EDIT KIT sets the Part's scale) no window there.
   - scales.work (MKII): a scale picked and SAVE PROJECT write scales.work
     and scales.strd (header, CRC-32, the ID in bank 1 Part 1 track 1); the
     saved card booted again gives the ID back; a run with no save, as long
     as the save, writes no scales.strd, and the scales.work the bank writer
     leaves holds the ID.

`--section mki|mkii[,..]` runs one half (the CI units, reach.SPLIT_GATE_SECTIONS): `mki` is the linked code and the
MKI port runs, `mkii` the MKII port runs and scales.work; none runs both.
"""
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "panel"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402
from panel_link import PanelLink  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIVE = 0x46c76de0                         # MIDI track t's live setup record: + 68 * t
STEP_REC = 0x46c76dc0                     # stock's output a5 for MIDI track t: + 32 * t
KEY, EXT = 0x11, 0x12                     # EXT: a native byte SCALES must leave alone (radiohagen's MIDI Harmony's)
BANK0 = 0x400e21e0
PART_SETUP = 0x400e21e0 + 0x8f262         # bank 1, Part 1, track 1's setup record
CS1_SETUP = 0x100a53b0
NV_SCALE, NV_ROOT = 0x100b14ec, 0x100b14ee  # SCALE QUANTIZER's SCALE (0 OFF, 1..24) and ROOT (0..11)
QZ_SCALES = ((0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 9, 10), (0, 1, 3, 5, 7, 8, 10),
             (0, 2, 4, 6, 7, 9, 11), (0, 2, 4, 5, 7, 9, 10), (0, 2, 3, 5, 7, 8, 10),
             (0, 1, 3, 5, 6, 8, 10), (0, 3, 5, 7, 10), (0, 2, 4, 7, 9), (0, 2, 3, 5, 7, 9, 11),
             (0, 2, 3, 5, 7, 8, 11), (0, 2, 4, 6, 8, 10), (0, 3, 5, 6, 7, 10),
             (0, 1, 4, 5, 7, 8, 10), (0, 2, 3, 5, 6, 8, 9, 11), (0, 1, 3, 4, 6, 7, 9, 10),
             (0, 2, 3, 6, 7, 8, 11), (0, 2, 3, 7, 8), (0, 1, 5, 7, 10), (0, 1, 5, 6, 10),
             (0, 1, 3, 7, 8), (0, 1, 4, 5, 7, 8, 11), (0, 1, 3, 4, 6, 8, 10),
             (0, 2, 4, 6, 7, 9, 10))       # SCALE 1..24, upstream/quantizer/README.md's table


def qz_id(sc):
    """SCALE QUANTIZER's SCALE 0..24 -> the catalogue's ID (0 OFF)."""
    if not sc:
        return 0
    return next(i for i, v in CATALOGUE.items() if v[4] == tuple(QZ_SCALES[sc - 1]))


def modes(parent, names):
    """A parent scale's modes: mode k starts on its k-th degree."""
    return [(name, short, tuple(sorted((p - parent[k]) % 12 for p in parent)))
            for k, (name, short) in enumerate(names)]


FAMILIES = (
    ("MAJOR", modes((0, 2, 4, 5, 7, 9, 11), (
        ("IONIAN (MAJOR)", "MAJ"), ("DORIAN", "DOR"), ("PHRYGIAN", "PHR"), ("LYDIAN", "LYD"),
        ("MIXOLYDIAN", "MIX"), ("AEOLIAN (MINOR)", "MIN"), ("LOCRIAN", "LOC")))),
    ("MELODIC MINOR", modes((0, 2, 3, 5, 7, 9, 11), (
        ("MELODIC MINOR", "MMIN"), ("DORIAN b2", "DOb2"), ("LYDIAN AUGMENTED", "LYD+"),
        ("LYDIAN DOMINANT", "LYDD"), ("MIXOLYDIAN b6", "MXb6"), ("LOCRIAN #2", "LC#2"),
        ("SUPERLOCRIAN", "ALT")))),
    ("HARMONIC MINOR", modes((0, 2, 3, 5, 7, 8, 11), (
        ("HARMONIC MINOR", "HMIN"), ("LOCRIAN #6", "LC#6"), ("IONIAN #5", "IO#5"),
        ("DORIAN #4", "DO#4"), ("PHRYGIAN DOMINANT", "PHRD"), ("LYDIAN #2", "LY#2"),
        ("ALTERED bb7", "ALT7")))),
    ("HARMONIC MAJOR", modes((0, 2, 4, 5, 7, 8, 11), (
        ("HARMONIC MAJOR", "HMAJ"), ("DORIAN b5", "DOb5"), ("PHRYGIAN b4", "PHb4"),
        ("LYDIAN b3", "LYb3"), ("MIXOLYDIAN b2", "MXb2"), ("LYDIAN AUG #2", "LA#2"),
        ("LOCRIAN bb7", "LCb7")))),
    ("DOUBLE HARMONIC", modes((0, 1, 4, 5, 7, 8, 11), (
        ("DOUBLE HARMONIC", "DHAR"), ("LYDIAN #2 #6", "L#26"), ("ULTRAPHRYGIAN", "UPHR"),
        ("HUNGARIAN MINOR", "HUNG"), ("ORIENTAL", "ORNT"), ("IONIAN #2 #5", "I#25"),
        ("LOCRIAN bb3 bb7", "LC37")))),
    ("PENTATONIC", modes((0, 2, 4, 7, 9), (
        ("MAJOR PENTATONIC", "PMAJ"), ("EGYPTIAN", "EGYP"), ("MAN GONG", "MGNG"),
        ("RITUSEN", "RITU"), ("MINOR PENTATONIC", "PMIN")))),
    ("BLUES", [("BLUES", "BLUS", (0, 3, 5, 6, 7, 10)), ("MAJOR BLUES", "BMAJ", (0, 2, 3, 4, 7, 9))]),
    ("JAPANESE", [("HIRAJOSHI", "HIRA", (0, 2, 3, 7, 8)), ("IN-SEN", "INSN", (0, 1, 5, 7, 10)),
                  ("IWATO", "IWAT", (0, 1, 5, 6, 10)), ("KUMOI", "KUMO", (0, 2, 3, 7, 9)),
                  ("PELOG", "PELG", (0, 1, 3, 7, 8))]),
    ("SYMMETRIC", [("WHOLE TONE", "WHOL", (0, 2, 4, 6, 8, 10)),
                   ("DIMINISHED W-H", "DWH", (0, 2, 3, 5, 6, 8, 9, 11)),
                   ("DIMINISHED H-W", "DHW", (0, 1, 3, 4, 6, 7, 9, 10)),
                   ("AUGMENTED", "AUG", (0, 3, 4, 7, 8, 11)),
                   ("CHROMATIC", "CHRM", tuple(range(12)))]),
)
# ID -> (family index, row, name, short, semitones); IDs from 1 in the chooser's order
CATALOGUE = {}
for _f, (_fam, _rows) in enumerate(FAMILIES):
    for _r, (_name, _short, _notes) in enumerate(_rows):
        CATALOGUE[len(CATALOGUE) + 1] = (_f, _r, _name, _short, _notes)
DIATONIC = {"MAJ": 0, "DOR": 1, "PHR": 2, "LYD": 3, "MIX": 4, "MIN": 5, "LOC": 6}
ADDED = ("DOR", "PHR", "LYD", "MIX", "LOC")
TONICS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def mask(notes):
    return sum(1 << p for p in notes)


def decode(key):
    """KEY -> (tonic, ID of its own mode); None for OFF or past 84."""
    if key == 0 or key > 84:
        return None
    if key <= 24:
        return (key - 1) // 2, (1, 6)[(key - 1) % 2]
    return (key - 25) // 5, DIATONIC[ADDED[(key - 25) % 5]] + 1


def encode(tonic, ident):
    """(tonic, ID) -> the KEY the module writes: the ID's own mode for 1..7,
    else Minor when the scale has a minor third and no major one, else Major."""
    if ident > 7:
        notes = CATALOGUE[ident][4]
        ident = 6 if 3 in notes and 4 not in notes else 1
    m = ident - 1
    if m in (0, 5):
        return 1 + 2 * tonic + (m == 5)
    return 25 + 5 * tonic + (1, 2, 3, 4, 6).index(m)


def stands(ident):
    """The KEY mode's ID that stands for a scale past the seven: Minor (6) for a
    minor third and no major one, else Major (1)."""
    notes = CATALOGUE[ident][4]
    return 6 if 3 in notes and 4 not in notes else 1


def holds(key, ext):
    """An ID in sc_lib holds while the KEY is OFF or the mode that stands for it."""
    if not 8 <= ext <= len(CATALOGUE):
        return False
    d = decode(key)
    return key == 0 or (d is not None and d[1] == stands(ext))


def track_scale(key, ext):
    """What a MIDI track plays: (tonic, ID) or None."""
    d = decode(key)
    if d is None:
        return None
    return d[0], ext if holds(key, ext) else d[1]


def snap(note, tonic, ident):
    notes = CATALOGUE[ident][4]
    inside = [n for n in range(128) if (n - tonic) % 12 in notes]
    return min(inside, key=lambda n: (abs(n - note), n))


# ---- 1. the linked code ------------------------------------------------------

def machine_gate(remix):
    import midi_scales_machine as h
    from unicorn.m68k_const import UC_M68K_REG_A0, UC_M68K_REG_D5, UC_M68K_REG_D7, UC_M68K_REG_A2
    from unicorn.m68k_const import UC_M68K_REG_A5, UC_M68K_REG_A6, UC_M68K_REG_A7

    def symbols():
        raw = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")],
                                      text=True)
        return {n: int(a, 16) for a, n in re.findall(r"^([0-9a-f]+) [TtBbDd] ((?:sc|kl)_\w+)$", raw, re.M)}

    m = h.Machine(symbol_loader=symbols)
    u = m.uc
    bad = []
    # bank 1, Part 1 for the UI and both engines (STORE's contexts 0); a track's
    # KEY in the native Part (STORE reads it) and the live copy, its ID in sc_lib.
    u.mem_write(0x46c82456, BANK0.to_bytes(4, "big"))
    u.mem_write(0x100b14cf, b"\0")
    u.mem_write(0x80000002, b"\0")
    u.mem_write(0x80001828, b"\0\0")
    u.mem_write(0x8000666e, b"\xff" * 16)
    lib = m.sym["sc_lib"]

    def set_track(track, key, ext):
        m.set_key(track, key)
        u.mem_write(BANK0 + 0x8f262 + 36 * track + KEY, bytes((key,)))
        u.mem_write(lib + track, bytes((ext,)))
    for site, name in ((0x4007a3e2, "sc_encoder"), (0x4009fb58, "sc_output"),
                       (0x400442e2, "kl_chromatic"), (0x40056ab8, "kl_tick")):
        if bytes(u.mem_read(site, 6)) != b"\x4e\xf9" + m.sym[name].to_bytes(4, "big"):
            bad.append(f"{site:#x} is not jmp {name}")
    if int.from_bytes(u.mem_read(0x400d40c6, 4), "big") != m.sym["sc_format"]:
        bad.append("the KEY formatter is not sc_format")
    if int.from_bytes(u.mem_read(0x400d4096, 4), "big") != 85:
        bad.append("the KEY count is not 85")
    if m.call("sc_count") != len(CATALOGUE):
        bad.append(f"sc_count {m.call('sc_count')} != {len(CATALOGUE)}")

    def text(addr, n=24):
        raw = bytes(u.mem_read(addr, n))
        return raw.split(b"\0")[0].decode()

    for ident, (fam, _row, name, short, notes) in CATALOGUE.items():
        if m.call("sc_mask", ident) != mask(notes):
            bad.append(f"ID {ident} {name}: mask {m.call('sc_mask', ident):#05x} != {mask(notes):#05x}")
        if m.call("sc_family", ident) != fam:
            bad.append(f"ID {ident}: family")
        m.call("sc_name", ident)
        if text(u.reg_read(UC_M68K_REG_A0)) != name:
            bad.append(f"ID {ident}: name {text(u.reg_read(UC_M68K_REG_A0))!r}")
        m.call("sc_short", ident)
        if text(u.reg_read(UC_M68K_REG_A0), 4) != short:
            bad.append(f"ID {ident}: short {text(u.reg_read(UC_M68K_REG_A0), 4)!r}")
    for ident in (0, len(CATALOGUE) + 1, 127, 255, 0xffffffff):
        if m.call("sc_mask", ident) != 0 or m.call("sc_family", ident) != 0xffffffff:
            bad.append(f"ID {ident:#x} is not refused")
        if m.call("sc_name", ident) != 0:
            bad.append(f"sc_name {ident:#x} is not refused")
    if set(map(tuple, QZ_SCALES)) - {v[4] for v in CATALOGUE.values()}:
        bad.append("a SCALE QUANTIZER scale is missing from the catalogue")
    order = sorted(CATALOGUE, key=lambda i: CATALOGUE[i][:2])
    if list(u.mem_read(m.sym["sc_order"], len(order))) != order:
        bad.append("sc_order is not the model's chooser order")
    print(f"  [{'FAIL' if bad else 'ok'}] catalogue: {len(CATALOGUE)} IDs in {len(FAMILIES)} families, "
          f"masks, families, names, refusals, the chooser's order; SCALE QUANTIZER's 24 included")

    # The audio scale: sc_alib holds (ID, tonic) a bank and Part; sc_audio, sc_audio_mask and
    # sc_audio_set are its service (README "Service"). The mask is the scale on its tonic.
    n_bad = len(bad)
    alib, dirty = m.sym["sc_alib"], m.sym["sc_dirty"]
    off = 0xffffffff
    for ctx in (0, 5, 63):
        for ident in (1, 6, 19, 52):
            for tonic in (0, 3, 11):
                u.mem_write(alib + 2 * ctx, bytes((ident, tonic)))
                mk = mask(CATALOGUE[ident][4])
                want = ((mk << tonic) | (mk >> (12 - tonic))) & 0xfff
                if m.call("sc_audio", d1=ctx) != (ident << 4 | tonic):
                    bad.append(f"sc_audio ctx {ctx} ID {ident} tonic {tonic}: {m.call('sc_audio', d1=ctx):#x}")
                if m.call("sc_audio_mask", d1=ctx) != want:
                    bad.append(f"sc_audio_mask ctx {ctx} ID {ident} tonic {tonic}: "
                               f"{m.call('sc_audio_mask', d1=ctx):#05x}, want {want:#05x}")
    for entry in ((0, 0), (0, 5), (len(CATALOGUE) + 1, 0), (255, 0), (4, 12), (4, 255)):
        u.mem_write(alib + 2, bytes(entry))
        if m.call("sc_audio", d1=1) != off or m.call("sc_audio_mask", d1=1) != 0:
            bad.append(f"sc_alib entry {entry} is not OFF")
    u.mem_write(alib + 2 * 7, bytes((9, 2)))
    u.mem_write(alib + 2 * 8, bytes((9, 2)))
    for ctx, value, ok in ((7, 52 << 4 | 11, True), (7, off, True), (7, 1 << 4 | 0, True),
                           (7, 0 << 4 | 4, False), (7, 53 << 4 | 0, False), (7, 4 << 4 | 12, False),
                           (64, 1 << 4, False)):
        u.mem_write(dirty, b"\0\0\0\0")
        before = bytes(u.mem_read(alib, 128))
        got = m.call("sc_audio_set", d0=value, d1=ctx)
        after = bytes(u.mem_read(alib, 128))
        want = bytes((52, 11)) if value == 52 << 4 | 11 else bytes((0, 0)) if value == off else bytes((1, 0))
        if ok and (got != 0 or after[2 * ctx:2 * ctx + 2] != want or int.from_bytes(u.mem_read(dirty, 4), "big") != 1):
            bad.append(f"sc_audio_set ctx {ctx} {value:#x}: d0 {got:#x}, entry {after[2 * ctx:2 * ctx + 2].hex()}, "
                       f"dirty {int.from_bytes(u.mem_read(dirty, 4), 'big')}")
        if not ok and (got != off or after != before or int.from_bytes(u.mem_read(dirty, 4), "big")):
            bad.append(f"sc_audio_set ctx {ctx} {value:#x} is not refused cleanly (d0 {got:#x})")
    if bytes(u.mem_read(alib + 16, 2)) != bytes((9, 2)):
        bad.append("sc_audio_set wrote another Part's entry")
    for ctx in range(64):
        u.mem_write(alib + 2 * ctx, b"\0\0")
    print(f"  [{'FAIL' if len(bad) > n_bad else 'ok'}] audio scale: sc_audio / sc_audio_mask on every ID class and "
          f"tonic class, OFF and bad entries, sc_audio_set and its refusals")

    # The chooser's rows come from sc_order, not from the IDs: with every
    # family's IDs reversed in it, entering a family finds the shown ID on its
    # reversed row and YES gives that row's ID (no window: sc_draw draws nothing).
    n_bad = len(bad)
    rev = []
    for f in range(len(FAMILIES)):
        rev += reversed([i for i in order if CATALOGUE[i][0] == f])
    u.mem_write(m.sym["sc_order"], bytes(rev))
    got = m.scratch + 0x410                                   # the client stores the ID there
    u.mem_write(m.scratch + 0x400, b"\x23\xc0" + got.to_bytes(4, "big") + b"\x4e\x75")
    def put(name, v):
        u.mem_write(m.sym[name], (v & 0xffffffff).to_bytes(4, "big"))
    def get(name):
        return int.from_bytes(u.mem_read(m.sym[name], 4), "big")
    put("sc_win", 0)
    for ident, (fam, row, *_rest) in CATALOGUE.items():
        size = sum(1 for v in CATALOGUE.values() if v[0] == fam)
        put("sc_level", 0); put("sc_sel", fam); put("sc_top", 0); put("sc_shown", ident)
        m.call("sc_enter")
        if get("sc_level") != 1 or get("sc_fam") != fam or get("sc_sel") != size - 1 - row:
            bad.append(f"ID {ident}: entered on row {get('sc_sel')}, not {size - 1 - row}")
        put("sc_client", m.scratch + 0x400); put("sc_sel", row); u.mem_write(got, bytes(4))
        m.call("sc_key_yes")
        want = rev[sum(1 for v in CATALOGUE.values() if v[0] < fam) + row]
        if int.from_bytes(u.mem_read(got, 4), "big") != want:
            bad.append(f"family {fam} row {row}: YES gave {int.from_bytes(u.mem_read(got, 4), 'big')}, not {want}")
    put("sc_shown", 0)                                        # an ID in no family: the first row
    put("sc_level", 0); put("sc_sel", 0); m.call("sc_enter")
    if get("sc_sel") != 0:
        bad.append("an ID in no family does not open on the first row")
    u.mem_write(m.sym["sc_order"], bytes(order))
    put("sc_client", 0); put("sc_level", 0); put("sc_sel", 0); put("sc_top", 0)
    print(f"  [{'FAIL' if len(bad) > n_bad else 'ok'}] chooser order: every family reversed in "
          f"sc_order, each ID entered on its reversed row and picked back by YES")

    snaps = 0
    for ident in CATALOGUE:
        for tonic in range(12):
            for note in range(128):
                got = m.call("sc_snap", note, (ident << 4) | tonic)
                if got != snap(note, tonic, ident):
                    bad.append(f"sc_snap {note} in {TONICS[tonic]} ID {ident}: {got}")
                snaps += 1
    print(f"  [{'FAIL' if bad else 'ok'}] sc_snap: {snaps} notes (every ID x tonic x note)")

    for key in range(256):
        for ext in (0, 1, 7, 8, 19, 52, 53, 127, 255):
            set_track(2, key, ext)
            got = m.call("sc_track", 2)
            want = track_scale(key, ext)
            want = 0xffffffff if want is None else (want[1] << 4) | want[0]
            if got != want:
                bad.append(f"sc_track KEY {key} ID {ext}: {got:#x} != {want:#x}")

    # Beside CHORDS FACTORY a chord step (its NOT2-4, a5 + 547..549, not all
    # 64) plays as written, on any KEY; without it SCALES snaps it as any step.
    # a5 is stock's own: STEP_REC + 32 * track (set at 0x4009f9b8, stepped at
    # 0x4009fffe), the record stock reads NOTE (544) and NOT2-4 from at 0x4009f9f2.
    beside_chords = "CHORDS FACTORY" in registry.remix(remix).modules
    CHORDLESS = (64, 64, 64)
    CHORDS = ((67, 71, 74), (64, 64, 63), (64, 76, 64), (40, 64, 64))
    installed = 0
    for track in range(8):
        for key in (0, 1, 2, 24, 25, 30, 84, 85):
            for ext in (0, 8, 41, 47, 53):
                set_track(track, key, ext)
                for note in (0, 37, 60, 61, 66, 127):
                    stock = key == 0 or key > 84 or not holds(key, ext) and key <= 24
                    for flag, nots in ((0, CHORDLESS), (1, CHORDLESS)) + tuple((1, c) for c in CHORDS):
                        u.mem_write(m.scratch - 1, bytes((0xa5, note, 0xa5)))           # snapped in place: again
                        u.mem_write(m.scratch + 0x100 - 64, flag.to_bytes(4, "big"))   # stock's -64(fp): a KEY to quantize
                        u.mem_write(STEP_REC + 32 * track + 547, bytes(nots))          # a5: the step's NOT2-4
                        chord = beside_chords and nots != CHORDLESS
                        # KEY 0 in a context saved before sc_own: the track follows the Part
                        # scale (OFF here: no SCALE QUANTIZER scale), which leaves stock's out.
                        dest = (0x4009fb5e if flag else 0x4009fb80) if stock and not chord and key else 0x4009fb80
                        m.call("sc_output", 0x12345678, 0xabcdef01, stop=dest,
                               regs={UC_M68K_REG_D7: track, UC_M68K_REG_A2: m.scratch,
                                     UC_M68K_REG_A6: m.scratch + 0x100, UC_M68K_REG_A5: STEP_REC + 32 * track})
                        ts = track_scale(key, ext)
                        want = note if stock or ts is None or chord else snap(note, *ts)
                        if bytes(u.mem_read(m.scratch - 1, 3)) != bytes((0xa5, want, 0xa5)):
                            bad.append(f"output t{track} KEY {key} ID {ext} note {note} NOT2-4 {nots}")
                        if m.uc.reg_read(h.UC_M68K_REG_D0) != 0x12345678:
                            bad.append("output: d0 not kept")
                        installed += 1
    print(f"  [{'FAIL' if bad else 'ok'}] sc_track: 256 KEY x 9 IDs; output: {installed} notes on 8 tracks "
          f"(a chord step {'as written: CHORDS FACTORY beside' if beside_chords else 'snapped: no CHORDS FACTORY'})")

    # sc_keyboard(track, first note, green mask): SET_LEVEL / LED_ON stood in for,
    # each key's red and green levels read back against the model.
    levels = {}

    def stand_in(uc, record):
        sp = uc.reg_read(UC_M68K_REG_A7)
        ret, led, level = struct.unpack(">III", bytes(uc.mem_read(sp, 12)))
        if record:
            levels[led] = level
        uc.reg_write(UC_M68K_REG_A7, sp + 4)
        uc.reg_write(h.UC_M68K_REG_PC, ret)
    hooks = [u.hook_add(h.UC_HOOK_CODE, lambda uc, a, n, x: stand_in(uc, True), begin=0x400135b0, end=0x400135b0),
             u.hook_add(h.UC_HOOK_CODE, lambda uc, a, n, x: stand_in(uc, False), begin=0x400131a0, end=0x400131a0)]
    drawn = 0
    for key in (0, 1, 2, 13, 25, 30, 84):
        for ext in (0, 8, 41):
            set_track(3, key, ext)
            for first, green in ((48, 0), (60, 0b1001_0001), (55, 0xffff), (0, 0b10), (112, 0x8000)):
                levels.clear()
                u.mem_write(m.stack + 4, struct.pack(">III", 3, first, green))
                got = m.call("sc_keyboard")
                ts = track_scale(key, ext)
                if ts is None:
                    if got != 0 or levels:
                        bad.append(f"sc_keyboard KEY {key}: drew on KEY OFF")
                    continue
                tonic, ident = ts
                want = {}
                for k in range(16):
                    deg = (first + k - tonic) % 12
                    inside = deg in CATALOGUE[ident][4]
                    g = green >> k & 1
                    want[2 * k] = 0 if g else 15 if inside else 0
                    want[2 * k + 1] = 15 if g or (inside and deg == 0) else 0
                if got != 1 or levels != want:
                    bad.append(f"sc_keyboard KEY {key} ID {ext} from {first} green {green:#x}: {got} {levels}")
                drawn += 1
    for hk in hooks:
        u.hook_del(hk)
    print(f"  [{'FAIL' if bad else 'ok'}] sc_keyboard: {drawn} keyboards (KEY x ID x first note x green), KEY OFF draws nothing")

    turns = 0
    for key in range(85):
        for ext in (0, 8, 15, 36, 41):
            for move in (-12, -4, -1, 0, 1, 4, 12):
                u.mem_write(0x100b14cc, b"\0")
                set_track(0, key, ext)
                u.mem_write(0x46c7d244 + 5 * 20, bytes(4))      # the accumulator's state
                m.call("sc_encoder", 5, stop=0x4007a3ea,
                                regs={UC_M68K_REG_D5: move & 0xffffffff})
                change = u.reg_read(UC_M68K_REG_D5)
                change = change - (1 << 32) if change & 0x80000000 else change
                d = decode(key)
                step = (move >= 4) - (move <= -4)
                new = max(0, min(12, (0 if d is None else d[0] + 1) + step))
                if new == 0:
                    want = 0
                elif d is not None:
                    want = encode(new - 1, d[1])                      # the KEY's mode kept
                else:
                    want = encode(new - 1, ext if holds(0, ext) else 1)  # from OFF: sc_lib's scale
                if key + change != want:
                    bad.append(f"encoder KEY {key} ID {ext} move {move}: {key + change} != {want}")
                turns += 1
    for slot in range(5):
        m.call("sc_encoder", slot, stop=0x4007a4cc)
    print(f"  [{'FAIL' if bad else 'ok'}] encoder F: {turns} turns (KEY x ID x movement), "
          f"the other encoders stock's")

    buf = m.scratch + 0x200
    for key in (0, 1, 2, 23, 25, 84):
        for ext in (0, 8, 47, 52):
            u.mem_write(0x100b14cc, b"\3")
            set_track(3, key, ext)
            u.mem_write(buf - 4, b"\xa5" * 18)
            u.mem_write(m.stack + 4, buf.to_bytes(4, "big"))
            m.call("sc_format")
            raw = bytes(u.mem_read(buf - 4, 18))
            ts = track_scale(key, ext)
            want = (b"OFF\0\0", b"\0" * 5) if ts is None else (
                TONICS[ts[0]].encode().ljust(5, b"\0"), CATALOGUE[ts[1]][3].encode().ljust(5, b"\0"))
            if raw[:4] != b"\xa5" * 4 or raw[14:] != b"\xa5" * 4 or (raw[4:9], raw[9:14]) != want:
                bad.append(f"formatter KEY {key} ID {ext}: {raw.hex()}")
    print(f"  [{'FAIL' if bad else 'ok'}] formatter: tonic and short name, bounded to 10 bytes")

    # The Part scale (context 0 here). sc_own[ctx]: bit t a MIDI track's own scale, bit 15 the
    # tracks decided, bit 14 the Part scale set; without bit 14 the Part scale is SCALE
    # QUANTIZER's SCALE on its ROOT (OFF without it); without bit 15 a track with a KEY has its own.
    n_bad = len(bad)
    own, alib = m.sym["sc_own"], m.sym["sc_alib"]
    quantizer = "SCALE QUANTIZER" in registry.remix(remix).modules

    def put_own(ctx, word):
        u.mem_write(own + 2 * ctx, word.to_bytes(2, "big"))

    def get_own(ctx):
        return int.from_bytes(u.mem_read(own + 2 * ctx, 2), "big")

    def nv(sc, root):
        u.mem_write(NV_SCALE, bytes((sc,)))
        u.mem_write(NV_ROOT, bytes((root,)))

    def rot(ident, tonic):
        mk = mask(CATALOGUE[ident][4])
        return ((mk << tonic) | (mk >> (12 - tonic))) & 0xfff

    for sc, root in ((0, 0), (6, 9), (14, 2), (24, 11), (25, 0)):
        nv(sc, root)
        put_own(0, 0)
        u.mem_write(alib, bytes((19, 4)))
        want = (qz_id(sc) << 4 | root) if quantizer and 0 < sc <= 24 else off
        if m.call("sc_part", d1=0) != want:
            bad.append(f"sc_part, no Part scale yet, SCALE {sc} ROOT {root}: {m.call('sc_part', d1=0):#x}, want {want:#x}")
        put_own(0, 0x4000)
        if m.call("sc_part", d1=0) != (19 << 4 | 4):
            bad.append(f"sc_part, the Part scale set: {m.call('sc_part', d1=0):#x}")
    nv(0, 0)
    for ident, tonic in ((0, 3), (1, 0), (19, 4), (43, 11), (52, 7)):
        u.mem_write(alib, bytes((ident, tonic)))
        put_own(0, 0x4000)
        want = rot(ident, tonic) if ident else 0
        for sc in (0, 3):
            u.mem_write(NV_SCALE, bytes((sc,)))
            for d1, a1 in ((0x11111111, 0x22222222),):
                regs = {h.UC_M68K_REG_A1: a1}
                got = m.call("sc_part_mask", d1=d1, regs=regs)
                w = want if want or not (quantizer and sc) else 0xfff
                if got != w or u.reg_read(h.UC_M68K_REG_D1) != d1 or u.reg_read(h.UC_M68K_REG_A1) != a1:
                    bad.append(f"sc_part_mask ID {ident} on {tonic}, SCALE byte {sc}: {got:#05x}, want {w:#05x}, "
                               f"or d1 / a1 not kept")
    nv(0, 0)
    for word, key, follows in ((0x0000, 0, 1), (0x0000, 6, 0), (0x8000, 6, 1), (0x8004, 0, 0),
                               (0x8004, 6, 0), (0xc000, 0, 1), (0x80fb, 0, 1)):
        put_own(0, word)
        set_track(2, key, 0)
        got = m.call("sc_follows", 2, 0)
        if got != follows or u.reg_read(h.UC_M68K_REG_D1) != 0:
            bad.append(f"sc_follows track 3, sc_own {word:#06x}, KEY {key}: {got}, want {follows}")
    if m.call("sc_follows", 2, 0xffffffff) != 0:
        bad.append("sc_follows without a context is not 0")
    # A following track plays the Part scale: sc_track, the output's snap, the formatter's PART.
    put_own(0, 0xc000)
    u.mem_write(alib, bytes((19, 2)))
    set_track(2, 6, 0)
    if m.call("sc_track", 2) != (19 << 4 | 2):
        bad.append(f"sc_track, following: {m.call('sc_track', 2):#x}")
    for note in (0, 61, 66, 127):
        for ident in (19, 0):
            u.mem_write(alib, bytes((ident, 2)))
            u.mem_write(m.scratch - 1, bytes((0xa5, note, 0xa5)))
            u.mem_write(m.scratch + 0x100 - 64, (1).to_bytes(4, "big"))
            u.mem_write(STEP_REC + 32 * 2 + 547, bytes((64, 64, 64)))
            m.call("sc_output", 0x12345678, 0xabcdef01, stop=0x4009fb80,
                   regs={UC_M68K_REG_D7: 2, UC_M68K_REG_A2: m.scratch,
                         UC_M68K_REG_A6: m.scratch + 0x100, UC_M68K_REG_A5: STEP_REC + 32 * 2})
            want = snap(note, 2, ident) if ident else note
            if bytes(u.mem_read(m.scratch - 1, 3)) != bytes((0xa5, want, 0xa5)):
                bad.append(f"output, following ID {ident} on D: note {note} -> "
                           f"{u.mem_read(m.scratch, 1)[0]}, want {want}")
    u.mem_write(0x100b14cc, b"\2")
    u.mem_write(buf - 4, b"\xa5" * 18)
    u.mem_write(m.stack + 4, buf.to_bytes(4, "big"))
    m.call("sc_format")
    if bytes(u.mem_read(buf, 10)) != b"PART\0" + b"\0" * 5:
        bad.append(f"formatter, following: {bytes(u.mem_read(buf, 10))!r}")
    # sc_own_set: a context without bit 15 takes each track's state from its KEY first.
    for t in range(8):
        set_track(t, 6 if t in (1, 4) else 0, 0)
    put_own(0, 0x4000)
    m.call("sc_own_set", 2, 0, regs={h.UC_M68K_REG_D2: 1})
    if get_own(0) != 0xc000 | 0b10110:
        bad.append(f"sc_own_set track 3 own, from KEYs: {get_own(0):#06x}, want {0xc000 | 0b10110:#06x}")
    m.call("sc_own_set", 4, 0, regs={h.UC_M68K_REG_D2: 0})
    if get_own(0) != 0xc000 | 0b00110:
        bad.append(f"sc_own_set track 5 following: {get_own(0):#06x}")
    # sc_part_set keeps the tonic with ID 0; sc_migrate fills the contexts without a Part scale.
    m.call("sc_part_set", 0 << 4 | 7, 5)
    if bytes(u.mem_read(alib + 10, 2)) != bytes((0, 7)) or not get_own(5) & 0x4000:
        bad.append(f"sc_part_set OFF on G: {bytes(u.mem_read(alib + 10, 2)).hex()}, sc_own {get_own(5):#06x}")
    for ctx in range(64):
        put_own(ctx, 0x4000 if ctx == 9 else 0x8000 if ctx == 10 else 0)
        u.mem_write(alib + 2 * ctx, bytes((52, 1)) if ctx == 9 else b"\0\0")
    nv(14, 9)
    m.call("sc_migrate")
    for ctx in range(64):
        want = bytes((52, 1)) if ctx == 9 else bytes((qz_id(14), 9)) if quantizer else bytes((0, 0))
        if bytes(u.mem_read(alib + 2 * ctx, 2)) != want or not get_own(ctx) & 0x4000 \
                or (get_own(ctx) & 0x8000) != (0x8000 if ctx == 10 else 0):
            bad.append(f"sc_migrate ctx {ctx}: {bytes(u.mem_read(alib + 2 * ctx, 2)).hex()} {get_own(ctx):#06x}")
            break
    # sc_part_set on one context first fixes every other unset context on SCALE QUANTIZER's scale.
    for ctx in range(64):
        put_own(ctx, 0)
        u.mem_write(alib + 2 * ctx, b"\0\0")
    m.call("sc_part_set", 52 << 4 | 1, 3)
    for ctx in range(64):
        want = bytes((52, 1)) if ctx == 3 else bytes((qz_id(14), 9)) if quantizer else bytes((0, 0))
        if bytes(u.mem_read(alib + 2 * ctx, 2)) != want or not get_own(ctx) & 0x4000:
            bad.append(f"sc_part_set ctx 3, ctx {ctx}: {bytes(u.mem_read(alib + 2 * ctx, 2)).hex()} {get_own(ctx):#06x}")
            break
    nv(0, 0)
    for ctx in range(64):
        put_own(ctx, 0)
        u.mem_write(alib + 2 * ctx, b"\0\0")
    for t in range(8):
        set_track(t, 0, 0)
    print(f"  [{'FAIL' if len(bad) > n_bad else 'ok'}] Part scale: sc_part (set / SCALE QUANTIZER's), "
          f"sc_part_mask (registers kept, the SCALE byte's lag), sc_follows, a following track's "
          f"sc_track / output / PART, sc_own_set, sc_part_set (the others migrated first), sc_migrate")
    for line in bad[:12]:
        print(f"      {line}")
    return bool(bad)


# ---- 2. under the port -------------------------------------------------------

def keyboard(tonic, notes, key1):
    """Key k sounds pitch class key1 + k: the tonic yellow, the scale red, the rest dark."""
    out = ""
    for k in range(16):
        degree = (key1 + k - tonic) % 12
        out += "Y" if degree == 0 else "R" if degree in notes else "."
    return out


def expected_midi(key, ext):
    ts = track_scale(key, ext)
    if ts is None:
        return keyboard(0, CATALOGUE[1][4], 0)          # OFF: stock's C major
    return keyboard(ts[0], CATALOGUE[ts[1]][4], 0)      # key 1 = C on a MIDI track


def expected_audio(qz_scale, root):
    if not qz_scale:
        return keyboard(0, CATALOGUE[1][4], 0)          # SCALE OFF: stock
    return keyboard(root, set(QZ_SCALES[qz_scale - 1]), root)


def expected_audio_part(ident, tonic):
    """An audio Part's own scale (no SCALE QUANTIZER): key 1 sounds its tonic."""
    if not ident:
        return keyboard(0, CATALOGUE[1][4], 0)
    return keyboard(tonic, CATALOGUE[ident][4], tonic)


def shown(stream):
    link = PanelLink()
    link.feed(stream.read_bytes())
    colours = {(15, 15): "Y", (15, 0): "R", (0, 0): ".", (0, 15): "G"}
    return "".join(colours.get((link.leds.get(2 * k, 0), link.leds.get(2 * k + 1, 0)), "?")
                   for k in range(16))


# The runtime's addresses of SCALES' own state (main fills it from runtime.elf before a script is written), and the
# stock state its tick reads (scales.s's equates).
SYM = {}
# ms from the end of the load (LOAD PROJECT handled, the engine idle) to a script's first line. 1500 until 16 Nov
# 2026; at 100 every memory dump and LED state of the gate's 500 port sessions was byte-identical to 1500's
# (verify_scales.py octabam, both models).
START_MS = 100
AFTER_CAP = 100                           # ms: a press's further conditions, after its first has held
MIDI_MODE, TRIG_MODE, ARP_WINDOW = 0x80000012, 0x460d16f0, 0x400cfebe


def long_hex(v):
    return f"{v & 0xffffffff:08x}"


class Script:
    """A panel script at emulated times (ot_emu --live-script). A press waits for what it causes (`until`): ot_emu's
    `wait` line runs until the bytes hold, capped at the press's gap, and pulls every later line forward by the time
    it saved. The caps are the fixed gaps the script had until 16 Nov 2026: a press whose effect never comes takes
    its whole gap (and AFTER_CAP for each further condition), so a failing check sees the state no earlier than it
    did, and a script whose every wait times out runs about a tenth longer than the fixed-gap one did."""

    def __init__(self):
        self.lines, self.t = [], START_MS

    def send(self, text, gap=150):
        self.lines.append(f"{self.t} {text}")
        self.t += gap

    def until(self, addr, value, op, cap):
        """Run until the bytes at `addr` are (eq) or are not (ne) the hex `value`, or differ from what they were
        when the wait began (chg), at most `cap` ms."""
        self.lines.append(f"{self.t} wait {addr:#x} {value} {op} {cap}")
        self.t += cap

    def tap(self, key, gap=300, until=()):
        """A key pressed and released; `until`: the (addr, hex, op) the press causes, waited for in turn. The first
        is capped at `gap`; the others are the same handler's writes and are capped at AFTER_CAP, so a press whose
        effect never comes costs its gap and AFTER_CAP for each further condition."""
        self.send(f"key {key:#x} down", 40)
        self.send(f"key {key:#x} up", 0 if until else gap)
        for i, (addr, value, op) in enumerate(until):
            self.until(addr, value, op, gap if i == 0 else AFTER_CAP)

    def write(self, path):
        self.send("quit")
        path.write_text("\n".join(self.lines) + "\n")


LED_TAIL = 300                            # ms after kl_shown is recorded: the LED bytes reach the panel stream


def chromatic(midi, later=()):
    s = Script()
    s.tap(0x32)
    if midi:
        s.tap(0x35, until=((MIDI_MODE, "00000000", "ne"),))       # MIDI mode
    s.send("key 0x2d down")
    s.tap(0x20)                           # the trig-mode list
    s.tap(0x20)                           # CHROMATIC
    # CHROMATIC drawn: the trig mode is 1 and kl_chromatic has recorded the answer it drew (-2 outside it)
    s.send("key 0x2d up", 0)
    s.until(TRIG_MODE, "00000001", "eq", 1500)
    s.until(SYM["kl_shown"], long_hex(-2), "ne", 1500)
    s.t += LED_TAIL
    for line in later:                    # after CHROMATIC is drawn, no key after it: the tick draws the change
        s.send(line, 0)
        s.until(SYM["kl_shown"], long_hex(0), "chg", 2000)
        s.t += LED_TAIL
    return s


def arp(s):
    s.tap(0x32)
    s.tap(0x35, until=((MIDI_MODE, "00000000", "ne"),))           # MIDI mode
    s.send("key 0x2d down")
    s.tap(0x23, until=((ARP_WINDOW, "00000000", "ne"),))          # FUNC + AMP: ARP SETUP
    s.send("key 0x2d up", 0)
    s.until(ARP_WINDOW, "00000000", "ne", 800)


class Chooser:
    """The chooser as sc_pick and its keys set it (scales.s), so that each press waits for its own effect in
    sc_win, sc_level, sc_fam and sc_sel, and a pick for the KEY and the ID it writes. `shown`: the ID the
    window opens on (0: none, or the extra row). `extra`: the families page has a first row (FOLLOW PART in
    a track's window, OFF in the Part's) that gives the client ID 0."""

    def __init__(self, s, shown=0, extra=1):
        self.s, self.shown, self.level, self.fam, self.sel = s, shown, 0, 0, 0
        self.extra = extra

    def at(self, name, value):
        return SYM[name], long_hex(value), "eq"

    def rows(self):
        return len(FAMILIES) + self.extra if self.level == 0 else len(FAMILIES[self.fam][1])

    def open(self, gap=600, func=False):
        """Encoder F pushed and released (FUNC held: the Part's window): the window, on the shown ID's
        family."""
        self.level = 0
        self.sel = CATALOGUE[self.shown][0] + self.extra if self.shown in CATALOGUE else 0
        if func:
            self.s.send("key 0x2d down")
        self.s.tap(0x3d, 0 if func else gap)
        if func:
            self.s.send("key 0x2d up", 0)
        self.s.until(SYM["sc_win"], "00000000", "ne", gap)
        for name, v in (("sc_level", 0), ("sc_sel", self.sel), ("sc_mode", 1 if func else 2)):
            self.s.until(*self.at(name, v)[:2], "eq", AFTER_CAP)

    def up(self):
        if self.sel == 0:
            self.s.tap(0x33)
            return
        self.sel -= 1
        self.s.tap(0x33, 300, (self.at("sc_sel", self.sel),))

    def down(self):
        if self.sel + 1 >= self.rows():
            self.s.tap(0x20)              # the last row: DOWN changes nothing to wait for
            return
        self.sel += 1
        self.s.tap(0x20, 300, (self.at("sc_sel", self.sel),))

    def enter(self, key=0x31, gap=600):
        """YES or RIGHT on a family: its scales, on the shown ID's row when it is one of them."""
        self.fam, self.level = self.sel - self.extra, 1
        shown = CATALOGUE.get(self.shown)
        self.sel = shown[1] if shown and shown[0] == self.fam else 0
        self.s.tap(key, gap, (self.at("sc_level", 1), self.at("sc_fam", self.fam), self.at("sc_sel", self.sel)))

    def left(self, gap=600):
        self.level, self.sel = 0, self.fam + self.extra
        self.s.tap(0x34, gap, (self.at("sc_level", 0), self.at("sc_sel", self.sel)))

    def pick(self, gap=800, part=False):
        """YES on a scale: the window closed; a track's KEY in the live copy, the Part and the CS1 mirror,
        the ID in sc_lib; or the Part scale's ID in sc_alib."""
        ident = next(i for i, c in CATALOGUE.items() if c[:2] == (self.fam, self.sel))
        if part:
            self.s.tap(0x31, gap, ((SYM["sc_win"], "00000000", "eq"), (SYM["sc_alib"], f"{ident:02x}", "eq")))
        else:
            key, ext = encode(0, ident), 0 if ident <= 7 else ident
            self.s.tap(0x31, gap, ((SYM["sc_win"], "00000000", "eq"),
                                   *((a + KEY, f"{key:02x}", "eq") for a in (LIVE, PART_SETUP, CS1_SETUP)),
                                   (SYM["sc_lib"], f"{ext:02x}", "eq")))
        self.shown = ident
        return ident

    def give_extra(self, gap=800):
        """YES on the extra row: the window closed."""
        assert self.level == 0 and self.sel == 0 and self.extra
        self.s.tap(0x31, gap, ((SYM["sc_win"], "00000000", "eq"),))
        self.shown = 0

    def close(self, gap=800):
        """NO: the window closed, nothing written."""
        self.s.tap(0x32, gap, ((SYM["sc_win"], "00000000", "eq"),))


def choose(s, ident, shown=0, part=False):
    """F pushed (with FUNC: the Part's window), the family's row, YES, the scale's row, YES (the lists open
    on the extra row from OFF or a following track). -> the Chooser."""
    c = Chooser(s, shown)
    c.open(func=part)
    fam, row = CATALOGUE[ident][:2]
    for _ in range(fam + c.extra - c.sel):
        c.down()
    c.enter()
    for _ in range(row - c.sel):
        c.down()
    assert c.pick(part=part) == ident
    return c


def chooser_runs(out, kit_scale=False):
    """(tag, script, want (KEY, sc_lib's ID), want the list open)."""
    runs = []
    for ident in CATALOGUE:
        s = Script()
        arp(s)
        choose(s, ident)
        s.write(out / f"choose-{ident}.script")
        runs.append((f"choose-{ident}", (encode(0, ident), 0 if ident <= 7 else ident), False))
    s = Script()                          # reopened on the scale: YES YES keeps it
    arp(s)
    c = choose(s, 32)
    c.open()
    c.enter()
    assert c.pick() == 32
    s.write(out / "reopen.script")
    runs.append(("reopen", (encode(0, 32), 32), False))
    s = Script()                          # NO closes, nothing written
    arp(s)
    c = choose(s, 41)
    c.open()
    c.down()
    c.close()
    s.write(out / "no.script")
    runs.append(("no", (encode(0, 41), 41), False))
    s = Script()                          # F turned while pushed: a quick edit, no list
    arp(s)
    s.send("key 0x3d down", 300)
    s.send("enc 5 4", 300)
    s.send("key 0x3d up", 800)
    s.write(out / "turned.script")
    runs.append(("turned", (1, 0), False))
    s = Script()                          # the window stays open after a plain push
    arp(s)
    s.tap(0x3d, 800)
    s.write(out / "open.script")
    runs.append(("open", (0, 0), True))
    s = Script()                          # RIGHT enters a family, LEFT goes back on it
    arp(s)
    c = Chooser(s)
    c.open()                              # on FOLLOW PART: the track follows the Part scale
    for _ in range(3):
        c.down()
    c.enter(0x21)                         # HARMONIC MINOR's scales
    c.down()
    c.left()                              # back on HARMONIC MINOR
    for _ in range(3):
        c.down()                          # PENTATONIC
    c.enter(0x21)
    for _ in range(4):
        c.down()                          # MINOR PENTATONIC
    assert c.pick() == 40
    s.write(out / "rightleft.script")
    runs.append(("rightleft", (encode(0, 40), 40), False))
    s = Script()                          # CTRL1 SETUP's YES (its commit-all writes +0x12..+0x17)
    arp(s)
    choose(s, 47)
    s.send("key 0x2d down")
    s.tap(0x23)                           # close ARP SETUP
    s.send("key 0x2d up", 600)
    s.send("key 0x2d down")
    s.tap(0x25)                           # FUNC + FX1: CTRL1 SETUP
    s.send("key 0x2d up", 800)
    s.tap(0x31, 800)
    s.write(out / "ctrl1.script")
    runs.append(("ctrl1", (encode(0, 47), 47), False))
    # FOLLOW PART: a track given its own scale, then put back on the Part's (sc_own bit 0 clear again).
    s = Script()
    arp(s)
    c = choose(s, 19)
    c.open()
    for _ in range(c.sel):
        c.up()
    c.give_extra()
    s.write(out / "follow.script")
    runs.append(("follow", (encode(0, 19), 19), False, {"own": "8000"}))   # no Part scale written: bit 14 clear
    s = Script()                          # the track's own scale: bit 0
    arp(s)
    choose(s, 19)
    s.write(out / "own.script")
    runs.append(("own", (encode(0, 19), 19), False, {"own": "8001"}))
    if kit_scale:                         # MACHINE ARP: the Part's scale is EDIT KIT's, FUNC + F pushed opens nothing
        for tag, first in (("func-f-audio", lambda s: s.tap(0x32)), ("func-f-midi", arp)):
            s = Script()
            first(s)
            s.send("key 0x2d down", 200)
            s.tap(0x3d, 600)
            s.send("key 0x2d up", 600)
            s.write(out / f"{tag}.script")
            runs.append((tag, (0, 0), False, {"alib": "0000"}))
        return runs
    # The Part's window, FUNC + F pushed on an audio track: F turned twice (C -> D), then PHRYGIAN
    # DOMINANT; SCALE QUANTIZER's SCALE / ROOT follow (14, D). A MIDI track's KEY stays OFF.
    s = Script()
    s.tap(0x32)
    c = Chooser(s)
    c.open(func=True)
    for _ in range(2):
        s.send("enc 5 4", 300)
    s.until(SYM["sc_alib"] + 1, "02", "eq", 0)
    fam, row = CATALOGUE[19][:2]
    for _ in range(fam + 1):
        c.down()
    c.enter()
    for _ in range(row):
        c.down()
    c.pick(part=True)
    s.until(NV_SCALE, "0e", "eq", 300)
    s.write(out / "part.script")
    runs.append(("part", (0, 0), False, {"alib": "1302", "own": "4000", "nv": "0e0002"}))
    # The Part's window from ARP SETUP on a MIDI track (FUNC held at the push), the scale picked, then
    # OFF from the extra row: the tonic kept, SCALE OFF.
    s = Script()
    arp(s)
    choose(s, 41, part=True)
    c = Chooser(s, 41)
    c.open(func=True)
    for _ in range(c.sel):
        c.up()
    c.give_extra()
    s.write(out / "part-off.script")
    runs.append(("part-off", (0, 0), False, {"alib": "0000", "own": "4000", "nv": "00"}))
    return runs


SECTIONS = ("mki", "mkii")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("remix")
    ap.add_argument("--section", default="", help="mki, mkii or both, comma-separated; none runs both")
    a = ap.parse_args()
    sections = [x for x in a.section.split(",") if x] or list(SECTIONS)
    if set(sections) - set(SECTIONS):
        ap.error(f"--section takes {', '.join(SECTIONS)}")
    remix = a.remix
    mods = registry.remix(remix).modules
    if "SCALES" not in mods:
        return 0
    quantizer = "SCALE QUANTIZER" in mods
    out = ROOT / "out/scales"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1")
    subprocess.run([sys.executable, "tools/build/build_bus.py"], cwd=ROOT, env=env,
                   stdout=subprocess.DEVNULL, check=True)
    fails = machine_gate(remix) if "mki" in sections else 0

    image = out / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    empty = out / "empty-project"
    empty.mkdir()
    card = out / "card.img"
    subprocess.run([str(ROOT / ".venv/bin/python3"), "tools/emu/ot_emu/stage_card.py",
                    str(empty), "SCSET", "SCPRJ", "--out", str(card)], cwd=ROOT,
                   stdout=subprocess.DEVNULL, check=True)
    nm = subprocess.check_output(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], text=True)
    for name in ("sc_win", "sc_level", "sc_fam", "sc_sel", "kl_shown", "sc_lib", "sc_alib", "sc_mode", "sc_own"):
        SYM[name] = int(re.search(rf"^([0-9a-f]+) [BbDd] {name}$", nm, re.M).group(1), 16)
    chromatic(True).write(out / "midi.script")
    chromatic(False).write(out / "audio.script")
    chromatic(True, (f"poke {LIVE + KEY:#x}=6;{PART_SETUP + KEY:#x}=6",)).write(out / "midi-later.script")  # C MAJ -> D MIN
    alib0 = SYM["sc_alib"]
    chromatic(False, (f"poke {alib0 + 1:#x}=9",)).write(out / "audio-later.script")      # the Part's MINOR on C -> on A
    modes = "0x80000012=00;0x80000013=00;0x80000014=00;0x80000015=00"
    lib, alib = SYM["sc_lib"], SYM["sc_alib"]
    part_set = f"{SYM['sc_own']:#x}=64"       # sc_own[0] = 0x4000: context 0's Part scale is set (no migration)

    def lane(key, ext):
        """Track 1's KEY (the live copy and the native Part, which STORE reads) and its ID."""
        return f"{LIVE + KEY:#x}={key};{PART_SETUP + KEY:#x}={key};{lib:#x}={ext}"

    leds = [(f"midi-{k}", "midi", (k, 0), lane(k, 0)) for k in range(85)]
    leds += [(f"midi-id{i}", "midi", (encode(i % 12, i), i), lane(encode(i % 12, i), i))
             for i in CATALOGUE if i > 7]
    if quantizer:
        # the UI Part's scale (context 0) as each SCALE QUANTIZER scale on a ROOT: the keyboard
        # is that scale, and SCALES keeps the quantizer's SCALE / ROOT equal to it
        audio = sorted({(sc, r) for sc in range(25) for r in (0, 9)} | {(6, r) for r in range(12)})
        leds += [(f"audio-{sc}-{r}", "audio", (sc, r),
                  f"{alib:#x}={qz_id(sc)};{alib + 1:#x}={r};{part_set}") for sc, r in audio]
    else:
        leds.append(("audio", "audio", (0, 0), lane(6, 0)))   # no audio scale: stock
        # the UI Part's audio scale (bank 1 Part 1, context 0): the keyboard is the scale, key 1 its tonic
        leds += [(f"audio-{ident}-{tonic}", "audio", (ident, tonic),
                  f"{alib:#x}={ident};{alib + 1:#x}={tonic};{part_set}")
                 for ident, tonic in ((1, 0), (6, 9), (19, 4), (36, 11), (41, 6), (52, 3))]
    leds.append(("refresh-midi", "midi-later", (6, 0), lane(1, 0)))
    if quantizer:
        leds.append(("refresh-audio", "audio-later", (6, 9), f"{alib:#x}={qz_id(6)};{alib + 1:#x}=0;{part_set}"))
    chooser = [r if len(r) > 3 else (*r, {}) for r in chooser_runs(out, "MACHINE ARP" in mods)]
    window = SYM["sc_win"]
    dumps = (f"{LIVE:#x},{0x24}", f"{PART_SETUP:#x},{0x24}", f"{CS1_SETUP:#x},{0x24}",
             f"{window:#x},4", "0x46c82456,4", "0x100b14cf,1", f"{lib:#x},1",
             f"{alib:#x},2", f"{SYM['sc_own']:#x},2", f"{NV_SCALE:#x},3")
    extras = {"alib": 7, "own": 8, "nv": 9}     # a run's further wants: the dump starts with the hex
    for model in sections:
        cmd = [str(ROOT / "out/emu/ot_emu"), "--image", str(image), "--card", str(card),
               "--set", "SCSET", "--project", "SCPRJ", "--load-ms", "90000",
               "--scenario-jobs", str(os.cpu_count() or 4)]
        if model == "mkii":
            cmd.append("--mkii")
        for tag, kind, _want, poke in leds:
            base = out / f"{model}-{tag}"
            cmd += ["--scenario", f"{base}.log --live-script {out / kind}.script --serial-out {base} "
                    f"--poke {modes};{poke} --mem-dump {NV_SCALE:#x},3={base}.nv"]
        for tag, _want, _open, _more in chooser:
            base = out / f"{model}-{tag}"
            mem = ";".join(f"{d}={base}.m{i}" for i, d in enumerate(dumps))
            cmd += ["--scenario", f"{base}.log --live-script {out / tag}.script --poke {modes} "
                    f"--mem-dump {mem}"]
        with (out / f"{model}.log").open("w") as f:
            subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, check=True)
        bad = []
        for tag, kind, spec, _poke in leds:
            base = out / f"{model}-{tag}"
            want = (expected_midi(*spec) if kind.startswith("midi")
                    else expected_audio(*spec) if quantizer else expected_audio_part(*spec))
            got = shown(base.with_suffix(".a")) if base.with_suffix(".a").exists() else "(no stream)"
            ended = "ended on quit" in base.with_suffix(".log").read_text()
            if got != want or not ended:
                bad.append(f"{tag}: want {want} got {got}{'' if ended else ' (the script did not end)'}")
            if quantizer and kind.startswith("audio"):
                sc, r = spec
                nv = base.with_suffix(".nv").read_bytes() if base.with_suffix(".nv").exists() else b""
                if nv[:1] != bytes((sc,)) or (sc and nv[2:3] != bytes((r,))):
                    bad.append(f"{tag}: SCALE / ROOT {nv[:1].hex()} / {nv[2:3].hex()}, want {sc} / {r}")
        untouched = None                  # +0x12 as the project left it: HARMONY's byte, never SCALES'
        for tag, (key, ext), is_open, more in chooser:
            base = out / f"{model}-{tag}"
            log = base.with_suffix(".log").read_text()
            try:
                live, part, cs1, lst, bank, p, slot, *rest = (pathlib.Path(f"{base}.m{i}").read_bytes()
                                                             for i in range(len(dumps)))
            except FileNotFoundError:
                bad.append(f"{tag}: no memory dump")
                continue
            for name, want_hex in more.items():
                got_hex = rest[extras[name] - 7].hex()
                if not got_hex.startswith(want_hex):
                    bad.append(f"{tag}: {name} {got_hex}, want {want_hex}")
            if bank != (0x400e21e0).to_bytes(4, "big") or p != b"\0":
                bad.append(f"{tag}: not bank 1 / Part 1 ({bank.hex()} {p.hex()})")
            for where, rec in (("live", live), ("Part", part), ("CS1", cs1)):
                untouched = rec[EXT] if untouched is None else untouched
                if (rec[KEY], rec[EXT]) != (key, untouched):
                    bad.append(f"{tag}: {where} KEY / +0x12 {rec[KEY]} / {rec[EXT]}, want {key} / {untouched}")
            if slot[0] != ext:
                bad.append(f"{tag}: sc_lib holds {slot[0]}, want {ext}")
            if bool(int.from_bytes(lst, "big")) != is_open:
                bad.append(f"{tag}: the window is {'closed' if is_open else 'open'}")
            if "ended on quit" not in log:
                bad.append(f"{tag}: the script did not end")
        print(f"  [{'FAIL' if bad else 'PASS'}] verify_scales: {model}, {len(leds)} LED runs, "
              f"{len(chooser)} chooser runs (every ID picked from ARP SETUP; reopen, NO, turned, "
              f"RIGHT / LEFT, CTRL1 commit)")
        for line in bad[:10]:
            print(f"      {line}")
        fails += bool(bad)
    if "mkii" in sections:
        fails += persist(out, image, card, lib, alib)
    return int(bool(fails))


SAVE_GAPS = (1000, 700, 500, 1100, 30000)  # PROJ, the SAVE PROJECT row, YES, and the save itself


def persist(out, image, card, lib, alib):
    """scales.work under the port, MKII: written by SAVE PROJECT, read at the next boot; a version 1
    file (before the audio scales) reads with every audio scale OFF."""
    import struct
    import zlib
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0, str(ROOT / "tools/emu"))
    import emu_card
    d = out / "persist"
    d.mkdir()
    ident = 47
    for tag, save in (("saved", True), ("unsaved", False)):
        s = Script()
        arp(s)
        choose(s, ident)
        if save:                          # PROJ: SAVE PROJECT
            for key, gap in zip((0x1c, 0x21, 0x20, 0x31, 0x31), SAVE_GAPS):
                s.tap(key, gap)
        else:
            # No keys for as long as the save's take: the firmware writes the bank .work files in the background for
            # seconds after the load (32 on this card 9.3 s in, 17 at 1.2 s; 16 Nov 2026), so a run that ends early
            # would see "no scales.work" from a writer that had not reached it yet.
            s.t += sum(gap + 40 for gap in SAVE_GAPS)
        s.write(d / f"{tag}.script")
    s = Script()
    s.tap(0x32, 400)
    s.write(d / "idle.script")
    s = Script()
    s.tap(0x32, 400)
    for key, gap in zip((0x1c, 0x21, 0x20, 0x31, 0x31), SAVE_GAPS):
        s.tap(key, gap)
    s.write(d / "idlesave.script")
    modes = "0x80000012=00;0x80000013=00;0x80000014=00;0x80000015=00"

    audio = (36, 7)                       # bank 1 Part 1's audio scale, written with the pick

    own = SYM["sc_own"]

    def boot(tag, card_, script, card_out, extra="", watch=""):
        cmd = [ROOT / "out/emu/ot_emu", "--image", image, "--card", card_, "--set", "SCSET",
               "--project", "SCPRJ", "--load-ms", "90000", "--mkii", "--live-script", script,
               "--poke", modes + extra, *(["--watch-mem", watch] if watch else []), "--mem-dump",
               f"{lib:#x},{0x200}={d / (tag + '.lib')};{LIVE:#x},{0x24}={d / (tag + '.live')};"
               f"{alib:#x},{128}={d / (tag + '.alib')};{own:#x},{128}={d / (tag + '.own')};"
               f"{NV_SCALE:#x},3={d / (tag + '.nv')}"]
        if card_out:
            cmd += ["--card-out", d / f"{tag}.img"]
        with open(d / f"{tag}.txt", "w") as f:
            return subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode

    bad = []
    with ThreadPoolExecutor(2) as ex:
        # every Part scale set (as after a pick through sc_part_set), context 0's the audio scale
        poke = f";{alib:#x}={audio[0]};{alib + 1:#x}={audio[1]};" + ";".join(f"{own + 2 * k:#x}=64" for k in range(64))
        rc = list(ex.map(lambda j: boot(*j), (("saved", card, d / "saved.script", True, poke),
                                              ("unsaved", card, d / "unsaved.script", True, poke))))
    if rc != [0, 0]:
        bad.append(f"the save and the unsaved run exited {rc}")
    files = emu_card.extract_image((d / "saved.img").read_bytes())
    # sc_own after the pick: bank 1 Part 1 with its tracks decided and track 1's own scale, every
    # context's Part scale set (poked)
    owned = bytes.fromhex("c001") + bytes.fromhex("4000") * 63

    def holds_ident(f):
        return (len(f) == 16 + 768 and f[:12] == b"SCLS\0\0\0\3\0\0\3\0"
                and struct.unpack(">I", f[12:16])[0] == zlib.crc32(f[16:])
                and f[16] == ident and not any(f[17:16 + 512])
                and f[16 + 512:16 + 514] == bytes(audio) and not any(f[16 + 514:16 + 640])
                and f[16 + 640:] == owned)

    def card_file(fs, ext):
        return next((v for k, v in fs.items() if k.lower().endswith(f"/scprj/scales.{ext}")), None)

    for ext in ("work", "strd"):
        f = card_file(files, ext) or b""
        if not holds_ident(f):
            bad.append(f"scales.{ext}: {len(f)} B {f[:16].hex()} ID {f[16] if len(f) > 16 else None}")
    # No save, no scales.strd (the project store's copy). scales.work is the bank writer's (README: written by
    # the bank writer and before the project store): stock's background writer of the .work files writes it with
    # no save, seconds after the pick. Until 16 Nov 2026 this checked "no scales.work", and passed only because
    # the run ended 9.3 s in, before the writer reached it; run as long as the save, it found a valid one.
    uf = emu_card.extract_image((d / "unsaved.img").read_bytes())
    if card_file(uf, "strd") is not None:
        bad.append("the unsaved run wrote scales.strd")
    uw = card_file(uf, "work")
    if uw is not None and not holds_ident(uw):
        bad.append(f"the unsaved run's scales.work (the bank writer's): {len(uw)} B {uw[:16].hex()}")
    rc = boot("reboot", d / "saved.img", d / "idle.script", False)
    lib_b, live = (d / "reboot.lib").read_bytes(), (d / "reboot.live").read_bytes()
    if rc or lib_b[0] != ident or live[KEY] != encode(0, ident):
        bad.append(f"reboot: exited {rc}, sc_lib {lib_b[0]}, KEY {live[KEY]} (want {ident}, {encode(0, ident)})")
    if (d / "reboot.alib").read_bytes()[:2] != bytes(audio) or any((d / "reboot.alib").read_bytes()[2:]):
        bad.append(f"reboot: sc_alib {(d / 'reboot.alib').read_bytes()[:4].hex()}, want {bytes(audio).hex()} then zeros")
    if (d / "reboot.own").read_bytes() != owned:
        bad.append(f"reboot: sc_own {(d / 'reboot.own').read_bytes()[:6].hex()}..., want {owned[:6].hex()}...")
    if (d / "reboot.nv").read_bytes()[:1] != bytes((next(q for q in range(1, 25) if qz_id(q) == audio[0]),)) \
            or (d / "reboot.nv").read_bytes()[2:3] != bytes((audio[1],)):
        bad.append(f"reboot: SCALE QUANTIZER's SCALE / ROOT {(d / 'reboot.nv').read_bytes().hex()}, "
                   f"want the Part scale's")
    # a version 1 file: what a card written before the audio scales holds
    v1 = out / "v1-project"
    v1.mkdir()
    body = bytearray(512)
    body[0], body[40] = 47, 5
    (v1 / "scales.work").write_bytes(b"SCLS\0\0\0\1\0\0\2\0" + struct.pack(">I", zlib.crc32(bytes(body))) + bytes(body))
    card1 = out / "card-v1.img"
    subprocess.run([str(ROOT / ".venv/bin/python3"), "tools/emu/ot_emu/stage_card.py", str(v1), "SCSET", "SCPRJ",
                    "--out", str(card1), "--tree", str(out / "v1-tree")], cwd=ROOT,
                   stdout=subprocess.DEVNULL, check=True)
    # The poke options all land after the load, so a poked sc_alib cannot show the read clearing it:
    # the watch shows the load itself writing zeros into the first entry (the bank copy), and it ends zero.
    rc = boot("v1", card1, d / "idle.script", False, watch=f"{alib:#x},2")
    v1_lib, v1_alib = (d / "v1.lib").read_bytes(), (d / "v1.alib").read_bytes()
    wrote = re.findall(rf"\[{alib:#x}\] <- 0 \(4\) at pc", (d / "v1.txt").read_text())
    if rc or v1_lib[0] != 47 or v1_lib[40] != 5 or any(v1_alib) or not wrote:
        bad.append(f"version 1 file: exited {rc}, sc_lib[0] {v1_lib[0]} (47), sc_lib[40] {v1_lib[40]} (5), "
                   f"sc_alib {v1_alib[:4].hex()} (zeros), {len(wrote)} load writes to sc_alib (want some)")
    if any((d / "v1.own").read_bytes()):
        bad.append(f"version 1 file: sc_own {(d / 'v1.own').read_bytes()[:4].hex()}..., want zeros "
                   f"(the Part scales SCALE QUANTIZER's until one is written, the tracks from their KEYs)")
    # A project saved before the Part scale: no scales.work, SCALE QUANTIZER's SCALE / ROOT in project.work.
    # The load keeps SCALE / ROOT and leaves every Part scale unset (each answers them); SAVE PROJECT writes
    # that scale (PHRYGIAN DOMINANT, the quantizer's 14, on D) into every Part.
    pre = out / "pre-project"
    pre.mkdir()
    for k, v in files.items():
        name = k.rsplit("/", 1)[-1]
        if "/scprj/" in k.lower() and not name.lower().startswith("scales."):
            (pre / name).write_bytes(v)
    work = (pre / "project.work").read_text(errors="replace")
    work, n1 = re.subn(r"#SEQUENCER_SCALE=\d+", "#SEQUENCER_SCALE=14", work)
    work, n2 = re.subn(r"#SEQUENCER_ROOT=\d+", "#SEQUENCER_ROOT=2", work)
    (pre / "project.work").write_text(work)
    card_pre = out / "card-pre.img"
    subprocess.run([str(ROOT / ".venv/bin/python3"), "tools/emu/ot_emu/stage_card.py", str(pre), "SCSET", "SCPRJ",
                    "--out", str(card_pre), "--tree", str(out / "pre-tree")], cwd=ROOT,
                   stdout=subprocess.DEVNULL, check=True)
    rc = boot("pre", card_pre, d / "idlesave.script", True)
    pre_nv = (d / "pre.nv").read_bytes()
    pw = card_file(emu_card.extract_image((d / "pre.img").read_bytes()), "work") or b""
    if rc or (n1, n2) != (1, 1) or len(pw) != 16 + 768 or pw[16 + 512:16 + 640] != bytes((19, 2)) * 64 \
            or pw[16 + 640:] != bytes.fromhex("4000") * 64 or pre_nv[:1] != b"\x0e" or pre_nv[2:3] != b"\x02":
        bad.append(f"SCALE 14 ROOT 2 in project.work, no scales.work, saved: exited {rc}, lines {n1} {n2}, "
                   f"scales.work {len(pw)} B, sc_alib {pw[16 + 512:16 + 516].hex()}... (1302 each), "
                   f"sc_own {pw[16 + 640:16 + 644].hex()}... (4000 each), SCALE / ROOT {pre_nv.hex()}")
    print(f"  [{'FAIL' if bad else 'PASS'}] verify_scales: scales.work, MKII (SAVE PROJECT writes version 3 "
          f".work and .strd with the ID, the Part scale and sc_own; the saved card boots them back, SCALE / ROOT "
          f"following; a version 1 file reads with the Part scales on SCALE QUANTIZER's; a project with only SCALE "
          f"QUANTIZER's SCALE / ROOT keeps them and saves them as every Part's scale; no save, no .strd)")
    for line in bad:
        print(f"      {line}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
