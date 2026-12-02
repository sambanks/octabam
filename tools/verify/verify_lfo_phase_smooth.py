#!/usr/bin/env python3
"""LFO PHASE SMOOTH in the built image under the ColdFire port: both engines,
the page and the file. The arithmetic for every input, and the page and
file code line by line, are verify_lfo_phase_smooth_unit's, on the unit
alone.

    python3 tools/verify/verify_lfo_phase_smooth.py REMIX --project DIR

Stages the project on a card (`stage_card.py`) and boots the remix's built
image (`out/mainos_bus.bin`).

The engines: ten runs fork from one load (`ot_emu --scenario`), sequencer on
the internal clock. PHS and SMT are poked into the Part the tracks play
(lp_parts: the runtime map has it); the module's own tick hands them to the
engines. For the audio and for the MIDI tracks:
  1. Base: LFOs 0..5 (track i / 3, LFO i % 3) on stock's TRI, ITRI, SAW,
     ISAW, SQR and ISQR at MULT 4 (16X), PHS 0. Every 25 frames from 400 to
     2400 each output must be its waveform at the LFO's phase: stock, with
     the hooks in place.
  2. PHS: the same with PHS 32, 64, 96, 1, 64 and 32. Each LFO's phase
     must be what it was in the base run at every reading, and its output
     its waveform at that phase moved on by PHS / 128 of a cycle
     (modules/lfo-phase-smooth/lfo_phase_smooth_ref.py), to the bit.
  3. SMT, audio: LFOs 0..2 on SQR at 64X (a swing every 172 frames) with
     SMT 16, 40 and 64, LFO 3 on SQR with SMT 0; the LFOs' values and the
     unit's held values are read every frame from 400 to 800. Each held
     value must be the model's step from the frame before towards the
     LFO's value, and LFO 3's the LFO's own.
  4. SMT, MIDI, at 120, 90 and 180 BPM (the tempo poked where it is set):
     LFOs 0..3 on SQR at 8X with SMT 64, 72, 20 and 0, read every 6 frames
     (the MIDI engine passes 96 times a quarter note, each pass alone
     between two readings). The engine must be given SMT less the tempo's
     share (none for 20: under a pass); every move of a held value must be
     the model's step by that; and a swing must be 63 % covered in the time
     the audio engine takes for the same SMT (93 and 186 ms), within 15 %,
     at each tempo.
  5. What a MIDI track plays: LFO 1 of MIDI track 1 on SQR with DEP on the
     track's NOTE. With no SMT the NOTE played jumps between its ends; at
     SMT 72 it is stock's scaling of the held value at every reading and
     moves by 8 at most between passes.

The page and the file: each run is a timed panel script from a fresh boot;
the unit's table, its window and the engines' tables are read at the end.
  6. stock, stockmidi: on the stock OS, LFO pressed again on the LFO page,
     in audio and in MIDI mode, reaches the page key's opener once, with
     the LFO key and mode 1, and opens nothing. That press is the one PAGES
     gives this module.
  7. open, cycle, away, midi: LFO again opens the page; LFO once more
     closes it; another page key closes it; so does MIDI mode. On the
     screen the panel is sent (its serial stream, decoded) the page differs
     from stock's LFO page inside the six knobs' cells only. scene, trig:
     a scene held, or a trig held in GRID RECORDING, closes it too, and a
     turn made meanwhile is stock's lock on stock's page, no PHS. In a
     remix with LFO PHASE SMOOTH LOCKS the page stays open instead, and
     the turn is no PHS of the Part's (verify_lfo_phase_smooth_locks
     reads the lock it makes).
  8. midiopen, midicycle, midiback, miditurn: the same page in MIDI mode,
     over the MIDI LFO page's knobs; audio mode closes it; its encoders
     turn the MIDI track's values, and the MIDI engine's tables follow.
  9. turn: on the page A-F turn PHS 1-3 and SMT 1-3 of track 1 in Part 1,
     a turn past either end stops there, the engine's tables follow, and
     track 1's LFO page parameters are as with no turn. under (control):
     the same encoder turned on stock's LFO page does change them.
 10. track: with track 3 chosen the turn is track 3's. part: PHS 1 turned
     in Part 1, Part 2 chosen in the Part menu, turned again: each Part has
     its own, and the engine plays Part 2's.
 11. saved, unsaved, reboot: after SAVE PROJECT the card has lfophs.work
     and lfophs.strd ('LFPS', 1, 12288, the CRC-32 of the table, the table
     with the turned values); with no save it has neither; the saved card
     boots with the values in the table and in the engine's.
 12. The current bank in battery RAM (CS1). unsaved: the turns are in the
     unit's 784 bytes there ('LPCS', the bank, the sum, the bank's four
     Parts and their saved copies), and there the bank is marked edited
     and the Part not saved; open (control): no turn, a copy at 0, nothing
     marked. power: the unsaved card and that run's CS1
     (`--cs1-in`), powered up with the firmware's own load (`--no-post`),
     have the values; powerblank (control): the same with the unit's 784
     bytes blank has none. flashed: the saved card and CS1 without the
     copy read the current bank from lfophs.work with the others. bank:
     turns, then bank B chosen with nothing saved: stock writes the bank
     left, lfophs.work is on the card with the turns, and CS1 holds bank
     B's Parts. powerbank: the same bank change made after the power cut
     writes the values CS1 brought back.
 13. PART SAVE and RELOAD. psave: PHS 1 turned to 32, PART SAVE made in
     the Part menu (FUNC + PART), the page opened again and PHS 1 turned
     on to 52: the saved copy holds 32 and the Part is marked not saved.
     preload: FUNC + CUE, stock's reload of the current Part, then puts 32
     back in the table and in the engine's. nosaved (control): with no
     PART SAVE made FUNC + CUE changes nothing. powerreload: psave's card
     and CS1 powered up, then FUNC + CUE: 32 again, from the saved copy
     CS1 brought back.
 14. A Part copied. pcopy: PHS 1 of Part 1 turned to 32, then in the PART
     window FUNC + REC on Part 1 (copy), RIGHT, FUNC + STOP on Part 2
     (paste) and YES: Part 2 has PHS 1 at 32, in the table and in the
     engine's. pundo: the same with FUNC + STOP pressed again before YES
     (stock's undo): Part 2 is at 0 again.
 15. A bank saved and reloaded on its own (PROJECT > BANKS). bsave: PHS 1
     turned to 32, then SAVE CUR BANK with the project never saved:
     lfophs.strd is on the card with that bank's values and the other
     banks at 0. bleft (control): PHS 1 turned on to 52 after that, then
     bank B and bank A again, which makes stock write the bank left: the
     table and lfophs.work have 52. breload: RELOAD CUR BANK after that
     puts 32 back in the table and in the engine's. bnever: RELOAD CUR
     BANK on a bank never saved, which stock refuses, leaves the turned
     value. projreload: the saved card booted, PHS 1 turned on to 52, then
     RELOAD PROJECT, which copies every bank's file back: the stored
     values again.
 16. refused, kept: a card whose lfophs.work has a wrong CRC. STORE lists
     the file as client 12's, its prompt at the first encoder turn names
     LFO PHASE SMOOTH, every Part is at 0, and after SAVE PROJECT the
     file is as it was, with no lfophs.strd beside it.

Control: in run 2 an output must differ from its waveform at the unmoved
phase at more than a fifth of the readings (a poke that missed fails
here), and in run 3 the square each held value follows must swing.

SKIPs without a project (OT_PROJECT / --project), without the port or the
image, and for a remix without LFO PHASE SMOOTH. What it cannot see: the
sound (verify_lfo_phase_smooth_audio), the bytes on MIDI OUT, a TRIG mode
other than FREE, what the page's own pixels read, the undo
of a Part Clear, RELOAD in the Part menu (the same stock routine as FUNC + CUE's), that
CS1 holds with the power off on a unit (stock's own bank relies on it).
"""
import argparse
import os
import re
import pathlib
import shutil
import struct
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401  (every tools/ dir on sys.path)
import emu_card  # noqa: E402
import gatekit  # noqa: E402
import page_port as pp  # noqa: E402
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "modules/lfo-phase-smooth"))
import lfo_phase_smooth_ref as ref  # noqa: E402
sys.path.insert(0, str(ROOT / "tools/panel"))
from panel_link import PanelLink  # noqa: E402

EMU = ROOT / "out/emu/ot_emu"
PY = ROOT / ".venv/bin/python3"
OUT = ROOT / "out/lfo-phase-smooth"
REL = OUT.relative_to(ROOT)                 # a scenario is one argument: its dumps' paths are kept short
KIND_B = 2 * ref.LFOS                       # an engine's bytes in a Part: 24 PHS, 24 SMT
# an engine: its tracks' live lanes, a track's bytes, WAVE x 3 and MULT x 3 in them, the LFO states, its bytes in a
# Part, the unit's held values, and where in a state the engine reads the LFO's value (TRIG at FREE)
ENGINES = {"audio": dict(lane=0x80000810, stride=72, wave=0x29, mult=0x3e, state=0x800010e8, part=0, held="lp_held", value=8),
           "MIDI": dict(lane=0x46c76dc0, stride=68, wave=41, mult=62, state=0x46c770e0, part=KIND_B, held="lp_mheld", value=4)}
TEMPO, TEMPO_PLAYED = 0x80001814, 0x8000181c    # BPM x 24: where the tempo is set, and the one played
FS, H = ref.CYCLE, ref.CYCLE // 2
# stock's waveforms that are a function of the phase: (name, WAVE value, the handler's arithmetic)
SHAPES = (
    ("TRI", 0, lambda p: p << 2 if p <= 0x1fffff else (H - p) << 2 if p <= 0x5fffff else (p << 2) - 0x2000000),
    ("ITRI", 1, lambda p: -(p << 2) if p <= 0x1fffff else (p << 2) - 0x1000000 if p <= 0x5fffff else (FS - p) << 2),
    ("SAW", 2, lambda p: 2 * p - FS),
    ("ISAW", 3, lambda p: 2 * (H - p)),
    ("SQR", 4, lambda p: FS if p <= 0x3fffff else 0 if p in (FS, H) else -FS),
    ("ISQR", 5, lambda p: -FS if p <= 0x3fffff else 0 if p in (FS, H) else FS),
)
PHS = (32, 64, 96, 1, 64, 32)
SMT = (16, 40, 64, 0)
FRAMES = range(400, 2401, 25)
EVERY = range(400, 801)
# the MIDI engine passes every 9.6 frames at 180 BPM and slower below: a reading every 6 frames sees each pass alone
MSMT = (64, 72, 20, 0)
MEVERY = range(400, 3406, 6)                # a square at 8X swings at least once in it, with time left to follow
MTEMPOS = (2880, 2160, 4320)                # 120, 90 and 180 BPM
MIDI_NOW, DEP, NOTE = 0x46c76fe0, 9, 48     # a MIDI track's 32 values as played, an LFO's DEP in its lane, a new track's NOTE
OUT_SMT, OUT_DEP = 72, 64

# ---- the panel
STOCK = ROOT / "out/raw/section_3_MAIN_OS.bin"
IMAGE_BASE = 0x40000400
OPENER, SETUP = 0x400322f0, 0x400bcd14      # the page key's opener (code, mode); -> the setup window's record, +8 nonzero while open
PAGE, CUR_PART, DIALOG = 0x460d1684, 0x100b14cf, 0x460e5cd0
PLAYS, APPLIED = 0x8000182a, 0x80001828     # each track's bank then each track's Part (0xff: none of its own); the engine's bank, Part
MPLAYS = 0x8000666e                         # the same of the MIDI tracks
T1_PAGES, T1_PAGES_B = 0x80000510, 48       # track 1's page parameters, the LFO page's among them
LFO, AMP, MIDI, PART, RIGHT, YES, NO, T3, SCENE_A, REC, TRIG1 = 0x24, 0x23, 0x35, 0x1d, 0x21, 0x31, 0x32, 0x12, 0x19, 0x29, 0x00
BANK, TRIG2, FUNC, DOWN, CUE, STOP = 0x2f, 0x01, 0x2d, 0x20, 0x2a, 0x27
FILE_B, PART_B = 12288, 96                  # the table: 16 banks; a Part is an audio and a MIDI engine's bytes
SAVED_B = 4 * PART_B                        # a bank: its four Parts, then the copy PART SAVE made of each
BANK_B = 2 * SAVED_B
SRAM, SRAM_B = 0x10000000, 0x100000         # CS1, the memory that holds with the power off: --cs1-in takes a dump of it
CS1, CS1_B, EDITED = 0x100fbab0, 16 + BANK_B, 0x100f8598     # the unit's copy of the current bank there; stock's copy of the bank's edited flag
NOT_SAVED = 0x100b145e                      # stock's byte there: bit p, Part p of the current bank was edited since its PART SAVE
CUR_BANK = 0x80000002
TURNS = (32, 64, 127, 16, 40, 100)          # A-F on the page


def keys(*codes, at=2200, gap=800):
    """Taps `gap` ms apart (a second tap within about 300 ms is a double press) -> (the lines, the time after)."""
    out = []
    for c in codes:
        out += pp.tap(at, c)
        at += gap
    return out, at


def turns(values, at, gap=300):
    return [(at + gap * i, f"enc {i} {v & 0xff}") for i, v in enumerate(values) if v], at + gap * len(values) + 400


def scripts():
    """name -> the panel lines of its run."""
    out = {}
    out["stock"], _t = keys(LFO, LFO)
    out["open"], t = keys(LFO, LFO)
    out["cycle"], _t = keys(LFO, LFO, LFO)
    out["away"], _t = keys(LFO, LFO, AMP)
    out["midi"], _t = keys(LFO, LFO, MIDI)
    out["stockmidi"], _t = keys(MIDI, LFO, LFO)
    out["midiopen"], tm = keys(MIDI, LFO, LFO)
    out["midicycle"], _t = keys(MIDI, LFO, LFO, LFO)
    out["midiback"], _t = keys(MIDI, LFO, LFO, MIDI)
    out["miditurn"] = out["midiopen"] + [(tm, "enc 0 32"), (tm + 300, "enc 4 40"), (tm + 600, "enc 5 20")]
    out["scene"] = out["open"] + [(t, f"key {SCENE_A:#x} down"), (t + 400, "enc 0 10"), (t + 800, f"key {SCENE_A:#x} up")]
    trig, t2 = keys(REC, LFO, LFO)                                    # GRID RECORDING, where a held trig takes locks
    out["trig"] = trig + [(t2, f"key {TRIG1:#x} down"), (t2 + 400, "enc 0 10"), (t2 + 800, f"key {TRIG1:#x} up")]
    turn, t2 = turns(TURNS, t)
    out["turn"] = out["open"] + turn + [(t2, "enc 1 100"), (t2 + 300, f"enc 3 {-100 & 0xff}")]     # B past the top, D past the bottom
    under, t2 = keys(LFO)
    out["under"] = under + [(t2, "enc 0 32")]
    track, t2 = keys(LFO, LFO, T3)
    out["track"] = track + [(t2, "enc 0 5")]
    part, t2 = keys(PART, RIGHT, YES, LFO, at=t + 700)                # LFO is already the page: one press opens it again
    out["part"] = out["open"] + [(t, "enc 0 32")] + part + [(t2, "enc 0 9")]
    out["unsaved"] = out["open"] + [(t, "enc 0 32"), (t + 300, "enc 4 40")]
    save, t2 = [], t + 1200
    for key, gap in ((0x1c, 1000), (RIGHT, 700), (0x20, 500), (YES, 1100), (YES, 30000)):          # PROJECT, SAVE: verify_chords'
        save += pp.tap(t2, key)
        t2 += 40 + gap
    out["saved"] = out["unsaved"] + save + pp.tap(t2, NO)
    # BANK held and trig 2, then trig 1: bank B's first pattern, which makes stock write the bank left if it was edited
    def bank_b(at, trig=TRIG2):
        return [(at, f"key {BANK:#x} down"), (at + 300, f"key {trig:#x} down"), (at + 450, f"key {trig:#x} up"),
                (at + 700, f"key {BANK:#x} up"), *pp.tap(at + 1200, TRIG1), (at + 6500, "enc 6 0")]
    out["bank"] = out["unsaved"] + bank_b(t + 1500)
    out["powerbank"] = bank_b(2200)
    # PART SAVE in the Part menu (FUNC + PART: RENAME, RELOAD, SAVE, SAVE ALL), the page again and PHS 1 turned on;
    # FUNC + CUE is stock's reload of the current Part
    def chord(at, held, key):
        return [(at, f"key {held:#x} down"), (at + 300, f"key {key:#x} down"), (at + 450, f"key {key:#x} up"), (at + 700, f"key {held:#x} up")]
    menu, t2 = keys(DOWN, DOWN, YES, at=t + 2300, gap=600)
    again, t3 = keys(LFO, at=t2 + 1100)
    out["psave"] = out["open"] + [(t, "enc 0 32")] + chord(t + 800, FUNC, PART) + menu + again + [(t3, "enc 0 20")]
    out["preload"] = out["psave"] + chord(t3 + 800, FUNC, CUE)
    out["nosaved"] = out["open"] + [(t, "enc 0 32")] + chord(t + 800, FUNC, CUE)
    out["powerreload"] = chord(2200, FUNC, CUE)
    # the PART window: FUNC + REC copies the Part under the cursor, RIGHT is Part 2, FUNC + STOP pastes over it and,
    # pressed again, undoes that; YES makes Part 2 the Part played
    window, t2 = keys(PART, at=t + 800)
    pasted = out["open"] + [(t, "enc 0 32")] + window + chord(t2, FUNC, REC) + pp.tap(t2 + 1200, RIGHT) + chord(t2 + 2000, FUNC, STOP)
    out["pcopy"] = pasted + pp.tap(t2 + 3200, YES)
    out["pundo"] = pasted + chord(t2 + 3200, FUNC, STOP) + pp.tap(t2 + 4400, YES)
    # PROJECT's list ends with BANKS: SAVE CUR BANK is its tenth entry and RELOAD CUR BANK the last; each asks, YES
    def project(at, downs):
        entry, at = keys(0x1c, RIGHT, *[DOWN] * downs, YES, at=at, gap=500)
        return entry + pp.tap(at + 1000, YES), at + 1000
    stored, t2 = project(t + 800, 9)
    out["bsave"] = out["open"] + [(t, "enc 0 32")] + stored + [(t2 + 7000, "enc 6 0")]
    again, t3 = keys(LFO, at=t2 + 7000)
    # PHS 1 turned on to 52, then bank B and bank A again: stock writes the bank left, so lfophs.work has the 52
    out["bleft"] = out["open"] + [(t, "enc 0 32")] + stored + again + [(t3, "enc 0 20")] + bank_b(t3 + 800) + bank_b(t3 + 8000, TRIG1)
    back, t4 = project(t3 + 15500, 12)
    out["breload"] = out["bleft"] + back + [(t4 + 12000, "enc 6 0")]
    never, t2 = project(t + 800, 12)                                  # a bank never saved: stock reloads nothing
    out["bnever"] = out["open"] + [(t, "enc 0 32")] + never + [(t2 + 9000, "enc 6 0")]
    # on the saved card: PHS 1 turned on by 20, then RELOAD, PROJECT's third entry, which copies every bank's file back
    entry, t2 = keys(0x1c, RIGHT, DOWN, DOWN, YES, at=t + 800, gap=500)
    out["projreload"] = out["open"] + [(t, "enc 0 20")] + entry + pp.tap(t2 + 1000, YES) + [(t2 + 32000, "enc 6 0")]
    out["reboot"] = pp.tap(2200, NO)
    out["refused"] = [(2200, "enc 1 1"), (3000, "enc 6 0")]          # the first turn after the load: STORE's prompt
    out["kept"] = [(t - 1200 + at, x) for at, x in save] + pp.tap(t2, NO)
    return out


def panel(image, card, bad_card, sym, pointer):
    """Every panel run -> name -> {what was read: bytes}, with 'rc', and 'log' for stock."""
    work = OUT / "panel"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    reads = {"parts": (sym["lp_parts"], FILE_B), "win": (sym["lp_win"], 4), "phase": (sym["lp_phase"], ref.LFOS),
             "smooth": (sym["lp_smooth"], ref.LFOS), "page": (PAGE, 4), "setup": (pointer + 8, 4), "curpart": (CUR_PART, 1),
             "plays": (PLAYS, 16), "applied": (APPLIED, 2), "t1": (T1_PAGES, T1_PAGES_B),
             "mphase": (sym["lp_mphase"], ref.LFOS), "msmooth": (sym["lp_msmooth"], ref.LFOS), "mplays": (MPLAYS, 16),
             "tempo": (TEMPO_PLAYED, 4),
             "npend": (sym["store_npend"], 4), "pend": (sym["store_pend"], 32), "prompt": (sym["store_info_lines"], 4),
             "dialog": (DIALOG, 4), "cs1": (CS1, CS1_B), "edited": (EDITED, 4), "bank": (CUR_BANK, 1), "notsaved": (NOT_SAVED, 1)}

    def boot(name, lines, use=None, keep=False, sram=None):
        """`keep`: the card and CS1 as the run leaves them. `sram`: a power-up on that CS1, with the firmware's own load."""
        stock = name.startswith("stock")
        script = work / f"{name}.script"
        pp.page_script(script, sorted(lines), midi=False)
        dumps = [f"{at:#x},{n}={work / f'{name}.{what}'}" for what, (at, n) in reads.items() if not stock or what in ("page", "setup")]
        cmd = [EMU, "--image", STOCK if stock else image, "--card", use or card, "--set", "OCTABAM", "--project", "PHASE",
               "--load-ms", "90000", "--mkii", "--live-script", script, "--mem-dump", ";".join(dumps),
               "--serial-out", work / name]                 # <name>.a: the panel's stream, the screen itself (TRAPS trap-page-plane)
        cmd += ["--watch-pc", hex(OPENER)] if stock else []
        if keep:
            cmd[cmd.index("--mem-dump") + 1] += f";{SRAM:#x},{SRAM_B:#x}={work / f'{name}.sram'}"
            cmd += ["--card-out", work / f"{name}.img"]
        cmd += ["--cs1-in", sram, "--no-post"] if sram else []
        with open(work / f"{name}.log", "w") as f:
            rc = subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
        got = {what: (work / f"{name}.{what}").read_bytes() for what in reads if (work / f"{name}.{what}").is_file()}
        link = PanelLink()
        link.feed((work / f"{name}.a").read_bytes() if (work / f"{name}.a").is_file() else b"")
        got["screen"] = [[1 if v else 0 for v in row] for row in link.lcd_rows()]
        return name, {**got, "rc": rc, "log": (work / f"{name}.log").read_text(errors="replace") if stock else ""}

    def without(name):
        """That run's CS1 with the unit's copy blank, as an image without the copy leaves it."""
        raw = bytearray((work / f"{name}.sram").read_bytes() if (work / f"{name}.sram").is_file() else SRAM_B)
        raw[CS1 - SRAM:CS1 - SRAM + CS1_B] = bytes(CS1_B)
        (work / f"{name}_blank.sram").write_bytes(raw)
        return work / f"{name}_blank.sram"

    runs = scripts()
    idle, leave, reload, again = runs.pop("reboot"), runs.pop("powerbank"), runs.pop("powerreload"), runs.pop("projreload")
    with ThreadPoolExecutor(min(8, os.cpu_count() or 2)) as pool:
        out = dict(pool.map(lambda kv: boot(kv[0], kv[1], use=bad_card if kv[0] in ("refused", "kept") else None,
                                            keep=kv[0] in ("saved", "unsaved", "kept", "bank", "psave", "bsave", "bleft")), runs.items()))
        later = (("reboot", "saved.img", None, idle), ("power", "unsaved.img", work / "unsaved.sram", idle),
                 ("powerblank", "unsaved.img", without("unsaved"), idle), ("flashed", "saved.img", without("saved"), idle),
                 ("powerbank", "unsaved.img", work / "unsaved.sram", leave), ("powerreload", "psave.img", work / "psave.sram", reload),
                 ("projreload", "saved.img", None, again))
        out.update(pool.map(lambda j: boot(j[0], j[3], use=work / j[1], sram=j[2], keep=j[3] is leave), later))
    for name in ("saved", "unsaved", "kept", "bank", "powerbank", "bsave", "bleft"):
        img = work / f"{name}.img"
        out[name]["files"] = {k.lower(): v for k, v in emu_card.extract_image(img.read_bytes()).items()} if img.is_file() else {}
    return out


def page_checks(r, sym, bad, locks):
    done = [n for n, v in r.items() if v["rc"] == 0 and all(k in v for k in (("page", "setup") if n.startswith("stock") else ("parts", "win", "phase", "smooth", "mphase", "msmooth", "t1")))]
    if not check(f"all {len(r)} panel runs ended and wrote their reads", len(done) == len(r), f"missing: {sorted(set(r) - set(done))}"):
        return
    long = lambda b: struct.unpack(">I", b)[0]                                  # noqa: E731
    # what the table and the engine's tables must hold: {offset in lp_parts: value}
    def holds(name, want):
        v, table = r[name], bytearray(FILE_B)
        for at, value in want.items():
            table[at] = value

        def played(plays):                              # where track 1's Part starts: its own bank and Part, or the engine's
            bank, part = v[plays][0], v[plays][8]
            if bank > 15 or part > 3:
                bank, part = v["applied"]
            return bank * BANK_B + part * PART_B
        a, m = played("plays"), played("mplays") + KIND_B
        n = bytes(ref.midi_n(smt, long(v["tempo"])) for smt in table[m + ref.LFOS:m + KIND_B])
        return (v["parts"] == bytes(table) and v["phase"] == bytes(table[a:a + ref.LFOS]) and v["smooth"] == bytes(table[a + ref.LFOS:a + KIND_B])
                and v["mphase"] == bytes(table[m:m + ref.LFOS]) and v["msmooth"] == n)

    def told(name):
        v = r[name]
        on = {i: b for i, b in enumerate(v["parts"]) if b}
        return (f"table {on}, audio engine PHS {v['phase'][:9].hex()} SMT {v['smooth'][:9].hex()}, MIDI engine PHS {v['mphase'][:6].hex()} "
                f"n {v['msmooth'][:6].hex()}, window {long(v['win']):#x}, page {long(v['page'])}")

    calls = list(re.finditer(r"at 0x400322f0 [^\[\n]*\[sp 0x[0-9a-f]+: 0x[0-9a-f]+ (0x[0-9a-f]+|0) (0x[0-9a-f]+|0)", r["stock"]["log"]))
    check("stock: LFO pressed again on the LFO page reaches the page key's opener once, as (the LFO key, mode 1), and opens nothing",
          [(int(m.group(1), 16), int(m.group(2), 16)) for m in calls] == [(LFO, 1)] and long(r["stock"]["page"]) == 1 and long(r["stock"]["setup"]) == 0,
          f"opener calls {[(m.group(1), m.group(2)) for m in calls]}, page {long(r['stock']['page'])}, setup window {long(r['stock']['setup'])}")
    calls = list(re.finditer(r"at 0x400322f0 [^\[\n]*\[sp 0x[0-9a-f]+: 0x[0-9a-f]+ (0x[0-9a-f]+|0) (0x[0-9a-f]+|0)", r["stockmidi"]["log"]))
    check("stock, MIDI mode: LFO pressed again on the LFO page reaches the opener once, as (the LFO key, mode 1), and opens nothing",
          [(int(m.group(1), 16), int(m.group(2), 16)) for m in calls] == [(LFO, 1)] and long(r["stockmidi"]["page"]) == 1 and long(r["stockmidi"]["setup"]) == 0,
          f"opener calls {[(m.group(1), m.group(2)) for m in calls]}, page {long(r['stockmidi']['page'])}, setup window {long(r['stockmidi']['setup'])}")
    check("LFO again on the LFO page opens the page, and turns nothing", long(r["open"]["win"]) != 0 and long(r["open"]["page"]) == 1 and holds("open", {}),
          told("open"))
    check("LFO once more closes it: stock's LFO page again", long(r["cycle"]["win"]) == 0 and long(r["cycle"]["page"]) == 1, told("cycle"))
    # the screen the panel was sent: the page against stock's LFO page. Inside the six cells (x 60..118, y 1..56) it is
    # another page; everything else, the frame's top and right lines included, is stock's to the pixel.
    ours, stocks = r["open"]["screen"], r["cycle"]["screen"]
    moved = [(x, y) for y in range(64) for x in range(128) if ours[y][x] != stocks[y][x]]
    out = [(x, y) for x, y in moved if not (60 <= x <= 118 and 1 <= y <= 56)]
    check("on the screen the page takes the place of the LFO page's six knobs and no other pixel",
          len(moved) > 200 and not out and sum(map(sum, stocks)) > 500,
          f"{len(moved)} pixels differ from stock's LFO page, {len(out)} of them outside the knobs' cells {out[:4]}")
    check("another page key closes it", long(r["away"]["win"]) == 0 and long(r["away"]["page"]) == 2, told("away"))
    check("MIDI mode closes it", long(r["midi"]["win"]) == 0, told("midi"))
    # the MIDI tracks' page
    ours, stocks = r["midiopen"]["screen"], r["midicycle"]["screen"]
    moved = [(x, y) for y in range(64) for x in range(128) if ours[y][x] != stocks[y][x]]
    out = [(x, y) for x, y in moved if not (60 <= x <= 118 and 1 <= y <= 56)]
    check("in MIDI mode LFO again opens the page, over the MIDI LFO page's six knobs and no other pixel; LFO once more closes it",
          long(r["midiopen"]["win"]) != 0 and long(r["midicycle"]["win"]) == 0 and len(moved) > 200 and not out and holds("midiopen", {}),
          f"{len(moved)} pixels differ from stock's page, {len(out)} of them outside the knobs' cells {out[:4]}; {told('midiopen')}")
    check("audio mode closes it", long(r["midiback"]["win"]) == 0, told("midiback"))
    check("there A, E and F turn PHS 1, SMT 2 and SMT 3 of MIDI track 1 and no audio track's; the MIDI engine gets PHS as it is and SMT "
          "less the tempo's shift, none under a pass",
          holds("miditurn", {KIND_B: 32, KIND_B + ref.LFOS + 1: 40, KIND_B + ref.LFOS + 2: 20})
          and list(r["miditurn"]["msmooth"][:3]) == [0, 40 - ref.midi_shift(2880), 0] and long(r["miditurn"]["tempo"]) == 2880, told("miditurn"))
    for name, what in (("scene", "a scene"), ("trig", "a trig, in GRID RECORDING,")):
        if locks:                                       # the page takes the lock: verify_lfo_phase_smooth_locks reads it
            check(f"{what} held leaves it open, with LFO PHASE SMOOTH LOCKS, and the turn made meanwhile is no PHS of the Part's",
                  long(r[name]["win"]) != 0 and r[name]["parts"] == bytes(FILE_B), told(name))
            continue
        check(f"{what} held closes it, and the turn made meanwhile is no PHS: stock's lock, on stock's page",
              long(r[name]["win"]) == 0 and long(r[name]["page"]) == 1 and holds(name, {}), told(name))
    want = {0: 32, 1: 127, 2: 127, ref.LFOS: 0, ref.LFOS + 1: 40, ref.LFOS + 2: 100}
    check("A-F turn PHS 1-3 and SMT 1-3 of track 1 in Part 1, a turn past either end stops there, and the engine's tables follow",
          holds("turn", want) and long(r["turn"]["win"]) != 0, told("turn"))
    check("track 1's LFO page parameters are as with no turn", r["turn"]["t1"] == r["open"]["t1"])
    check("control: the same encoder on stock's LFO page changes them, and no PHS", r["under"]["t1"] != r["open"]["t1"] and holds("under", {}),
          told("under"))
    check("with track 3 chosen the turn is track 3's", holds("track", {3 * 2: 5}) and long(r["track"]["win"]) != 0, told("track"))
    check("each Part has its own: PHS 1 at 32 in Part 1 and at 9 in Part 2, chosen in the Part menu, and the engine plays Part 2's",
          r["part"]["curpart"] == b"\1" and r["part"]["plays"][8:] == bytes([1] * 8) and holds("part", {0: 32, PART_B: 9}),
          told("part") + f", the pages' Part {r['part']['curpart'].hex()}, the tracks' {r['part']['plays'][8:].hex()}")

    want = bytearray(FILE_B)
    want[0], want[ref.LFOS + 1] = 32, 40
    head = b"LFPS" + struct.pack(">3I", 1, FILE_B, zlib.crc32(bytes(want)))
    found = {e: next((v for k, v in r["saved"]["files"].items() if k.endswith(f"/phase/lfophs.{e}")), None) for e in ("work", "strd")}
    check("SAVE PROJECT writes lfophs.work and lfophs.strd: 'LFPS', 1, 12288, the CRC-32 of the table, the table with the turned values",
          all(f == head + bytes(want) for f in found.values()),
          "; ".join(f"lfophs.{e}: " + ("none" if f is None else f"{len(f)} B, head {f[:16].hex()}, want {head.hex()}") for e, f in found.items()))
    stray = [k for k in r["unsaved"]["files"] if "lfophs" in k]
    check("with no save the card has neither", not stray and holds("unsaved", {0: 32, ref.LFOS + 1: 40}), f"{stray}; {told('unsaved')}")
    check("the saved card boots with the values in the table and in the engine's tables", holds("reboot", {0: 32, ref.LFOS + 1: 40}), told("reboot"))

    # the current bank in battery RAM
    def copy(name):                                     # -> (magic, bank, the sum holds, {offset in the bank: value})
        c = r[name]["cs1"]
        bank, total = struct.unpack_from(">2I", c, 4)
        return (c[:4], bank, total == (bank + sum(struct.unpack(f">{BANK_B // 4}I", c[16:]))) & 0xffffffff, {i: b for i, b in enumerate(c[16:]) if b})

    turned = {0: 32, ref.LFOS + 1: 40}
    marked = lambda name: (long(r[name]["edited"]), r[name]["notsaved"][0] & 1)                # noqa: E731  (the bank edited, Part 1 not saved)
    check("the turns are in CS1 as they are made: 'LPCS', the bank, its sum, the bank's Parts with the turned values and their saved copies; "
          "and there the bank is marked edited and the Part not saved. Control: with no turn the copy is of a bank at 0 and nothing is marked",
          copy("unsaved") == (b"LPCS", 0, True, turned) and marked("unsaved") == (1, 1)
          and copy("open") == (b"LPCS", 0, True, {}) and marked("open") == (0, 0),
          f"turned: {copy('unsaved')}, marks {marked('unsaved')}; not turned: {copy('open')}, marks {marked('open')}")
    check("power cut with nothing saved: the unsaved card and CS1 as that run left them, powered up with the firmware's own load, have the "
          "values in the table and in the engine's tables", holds("power", turned), told("power"))
    check("control: the same power-up with the unit's 784 bytes of CS1 blank has none", holds("powerblank", {}), told("powerblank"))
    check("with no copy in CS1 (an image without one ran last) the power-up reads the current bank from lfophs.work with the others",
          holds("flashed", turned), told("flashed"))
    files = {k.rsplit("/", 1)[-1]: f for k, f in r["bank"]["files"].items() if "lfophs" in k}
    check("a bank change with nothing saved: stock writes the bank left and lfophs.work goes with it, the turned values in it; CS1 then "
          "holds the new bank's Parts",
          r["bank"]["bank"] == b"\1" and files == {"lfophs.work": head + bytes(want)} and copy("bank") == (b"LPCS", 1, True, {}),
          f"bank {r['bank']['bank'].hex()}, on the card { {k: len(f) for k, f in files.items()} }, CS1 {copy('bank')}")
    files = {k.rsplit("/", 1)[-1]: f for k, f in r["powerbank"]["files"].items() if "lfophs" in k}
    check("the same bank change made after the power cut, on the values CS1 brought back: lfophs.work is written with them",
          r["powerbank"]["bank"] == b"\1" and files == {"lfophs.work": head + bytes(want)} and holds("powerbank", turned),
          f"bank {r['powerbank']['bank'].hex()}, on the card { {k: len(f) for k, f in files.items()} }; {told('powerbank')}")

    # PART SAVE and RELOAD
    check("PART SAVE in the Part menu copies the Part's values to its saved copy, and a turn made after it moves the Part's alone: PHS 1 at "
          "52 over a saved 32, the Part marked not saved",
          holds("psave", {0: 52, SAVED_B: 32}) and marked("psave")[1] == 1, told("psave") + f", marks {marked('psave')}")
    check("FUNC + CUE, stock's reload of the current Part, then puts the saved values back in the table and in the engine's: PHS 1 at 32, "
          "the Part no longer marked", holds("preload", {0: 32, SAVED_B: 32}) and marked("preload")[1] == 0,
          told("preload") + f", marks {marked('preload')}")
    check("control: with no PART SAVE made stock reloads nothing, and FUNC + CUE leaves the turned value", holds("nosaved", {0: 32}),
          told("nosaved"))
    check("power cut after that PART SAVE and turn, with nothing on the card: the power-up has the Part and its saved copy from CS1, and "
          "FUNC + CUE puts PHS 1 back at 32", holds("powerreload", {0: 32, SAVED_B: 32}), told("powerreload"))

    # a Part copied, pasted and undone
    two = lambda name: r[name]["curpart"] == b"\1" and r[name]["plays"][8:] == bytes([1] * 8)   # noqa: E731  (Part 2 chosen and played)
    check("a Part copied and pasted in the PART window (FUNC + REC on Part 1, FUNC + STOP on Part 2) takes PHS and SMT along: Part 2 has "
          "Part 1's PHS 1 at 32, in the table and, Part 2 chosen, in the engine's", two("pcopy") and holds("pcopy", {0: 32, PART_B: 32}),
          told("pcopy"))
    check("FUNC + STOP pressed again undoes the paste: Part 2's PHS 1 is its own 0 again", two("pundo") and holds("pundo", {0: 32}),
          told("pundo"))

    # a bank saved and reloaded on its own (PROJECT > BANKS)
    on_card = lambda name, e: next((f for k, f in r[name]["files"].items() if k.endswith(f"/phase/lfophs.{e}")), None)   # noqa: E731
    want = bytearray(FILE_B)
    want[0] = 32
    found = on_card("bsave", "strd")
    check("SAVE CUR BANK, the project never saved: lfophs.strd is on the card with the bank's values, PHS 1 at 32, and every other bank at 0",
          found == b"LFPS" + struct.pack(">3I", 1, FILE_B, zlib.crc32(bytes(want))) + bytes(want) and holds("bsave", {0: 32}),
          ("no lfophs.strd" if found is None else f"{len(found)} B, PHS 1 {found[16] if len(found) > 16 else '?'}") + f"; {told('bsave')}")
    found = on_card("bleft", "work")
    check("control: PHS 1 turned on to 52 after that save, then bank B and bank A again: the table and lfophs.work have 52",
          holds("bleft", {0: 52}) and found is not None and found[16:17] == b"\x34" and r["bleft"]["bank"] == b"\0",
          ("no lfophs.work" if found is None else f"lfophs.work PHS 1 {found[16]}") + f", bank {r['bleft']['bank'].hex()}; {told('bleft')}")
    check("RELOAD CUR BANK then puts the bank's stored values back: PHS 1 at 32 again, in the table and in the engine's",
          holds("breload", {0: 32}) and r["breload"]["bank"] == b"\0", f"bank {r['breload']['bank'].hex()}; {told('breload')}")
    check("RELOAD CUR BANK on a bank never saved, which stock refuses, leaves the turned value", holds("bnever", {0: 32}), told("bnever"))
    check("RELOAD PROJECT on the saved card, after PHS 1 turned on to 52, puts the project's stored values back in every bank",
          holds("projreload", {0: 32, ref.LFOS + 1: 40}), told("projreload"))

    v = r["refused"]
    listed = [(v["pend"][2 * i], v["pend"][2 * i + 1]) for i in range(min(long(v["npend"]), 16))]
    check("a lfophs.work with a wrong CRC: STORE lists it as client 12's, its prompt names LFO PHASE SMOOTH, and every Part is at 0",
          listed == [(12, 0)] and long(v["prompt"]) == sym["store_info_lp"] and long(v["dialog"]) != 0 and holds("refused", {}),
          f"listed {listed}, the prompt's line at {long(v['prompt']):#x} (LFO PHASE SMOOTH's is {sym['store_info_lp']:#x}), "
          f"dialog {long(v['dialog']):#x}; {told('refused')}")
    files = {k.rsplit("/", 1)[-1]: f for k, f in r["kept"]["files"].items() if "lfophs" in k}
    check("after SAVE PROJECT that file is as it was, with no lfophs.strd beside it", files == {"lfophs.work": bad},
          f"{ {k: len(f) for k, f in files.items()} }")


GATE = gatekit.Gate()
check = GATE.check


def signed(v):
    return v - (1 << 32) if v & 0x80000000 else v


def stage(project, extra=None):
    """A card with the project on it; with `extra` {name: bytes}, a copy of the project with those files beside its own."""
    card = OUT / ("card_extra.img" if extra else "card.img")
    if extra:
        shutil.rmtree(OUT / "project_extra", ignore_errors=True)
        project = shutil.copytree(project, OUT / "project_extra")
        for name, data in extra.items():
            (project / name).write_bytes(data)
    r = subprocess.run([str(PY if PY.is_file() else sys.executable), str(ROOT / "tools/emu/ot_emu/stage_card.py"),
                        str(project), "OCTABAM", "PHASE", "--tree", str(OUT / "tree"), "--out", str(card)],
                       cwd=ROOT, capture_output=True, text=True)
    shutil.rmtree(OUT / "tree", ignore_errors=True)
    if r.returncode:
        sys.exit(f"verify_lfo_phase_smooth: stage_card failed:\n{r.stdout[-1000:]}{r.stderr[-1000:]}")
    return card


def lfo(e, i, wave, mult=4):
    """The pokes that put LFO i of an engine's tracks on `wave` at 16X, or at another MULT."""
    at = e["lane"] + e["stride"] * (i // 3) + i % 3
    return [f"--step -:poke:{at + e['wave']:#x}={wave}", f"--step -:poke:{at + e['mult']:#x}={mult}"]


def shape_run(kind, tag, parts, phs):
    e = ENGINES[kind]
    steps = [s for i, (_n, wave, _f) in enumerate(SHAPES) for s in lfo(e, i, wave)]
    steps += [f"--step -:poke:{parts + e['part'] + i:#x}={v}" for i, v in enumerate(phs) if v]
    steps += [f"--step {f}:dump:{e['state']:#x},{28 * len(SHAPES)}={REL / f'{tag}.{f}'}" for f in FRAMES]
    return f"{REL / (tag + '.log')} --sequencer --internal-clock --frames {FRAMES[-1] + 10} " + " ".join(steps)


def smooth_run(kind, tag, sym, smts, frames, mult, tempo24=0):
    e = ENGINES[kind]
    steps = [s for i in range(len(smts)) for s in lfo(e, i, 4, mult)]
    steps += [f"--step -:poke:{sym['lp_parts'] + e['part'] + ref.LFOS + i:#x}={v}" for i, v in enumerate(smts) if v]
    steps += [f"--step -:poke:{TEMPO + k:#x}={b}" for k, b in enumerate(tempo24.to_bytes(4, "big"))] if tempo24 else []
    for f in frames:
        steps += [f"--step {f}:dump:{e['state']:#x},{28 * len(smts)}={REL / f'{tag}_state.{f}'}",
                  f"--step {f}:dump:{sym[e['held']]:#x},{4 * len(smts)}={REL / f'{tag}_held.{f}'}"]
    if kind == "MIDI":
        steps += [f"--step {frames[-1]}:dump:{sym['lp_msmooth']:#x},{len(smts)}={REL / f'{tag}_n'}",
                  f"--step {frames[-1]}:dump:{TEMPO_PLAYED:#x},4={REL / f'{tag}_tempo'}"]
    return f"{REL / (tag + '.log')} --sequencer --internal-clock --frames {frames[-1] + 10} " + " ".join(steps)


def readings(tag):
    """[[(phase, output) of LFO i at each of FRAMES]], or None when a dump is missing."""
    files = [OUT / f"{tag}.{f}" for f in FRAMES]
    if not all(p.is_file() for p in files):
        return None
    data = [p.read_bytes() for p in files]
    return [[(struct.unpack_from(">I", d, 28 * i)[0], signed(struct.unpack_from(">I", d, 28 * i + 4)[0])) for d in data]
            for i in range(len(SHAPES))]


def series(kind, tag, frames, count):
    """([the value the engine reads of LFO i at each frame], [its held value]), or None when a dump is missing."""
    files = [(OUT / f"{tag}_state.{f}", OUT / f"{tag}_held.{f}") for f in frames]
    if not all(s.is_file() and h.is_file() for s, h in files):
        return None
    at = ENGINES[kind]["value"]
    data = [(s.read_bytes(), h.read_bytes()) for s, h in files]
    return ([[signed(struct.unpack_from(">I", s, 28 * i + at)[0]) for s, _h in data] for i in range(count)],
            [[signed(struct.unpack_from(">I", h, 4 * i)[0]) for _s, h in data] for i in range(count)])


def out_run(tag, sym, smt):
    """MIDI track 1's LFO 1, a square at 8X with DEP on NOTE (a new track's PMTR): the NOTE as played and the held value."""
    e = ENGINES["MIDI"]
    steps = lfo(e, 0, 4, 3) + [f"--step -:poke:{e['lane'] + DEP:#x}={OUT_DEP}"]
    steps += [f"--step -:poke:{sym['lp_parts'] + e['part'] + ref.LFOS:#x}={smt}"] if smt else []
    for f in MEVERY:
        steps += [f"--step {f}:dump:{MIDI_NOW:#x},1={REL / f'{tag}_note.{f}'}", f"--step {f}:dump:{sym['lp_mheld']:#x},4={REL / f'{tag}_held.{f}'}"]
    return f"{REL / (tag + '.log')} --sequencer --internal-clock --frames {MEVERY[-1] + 10} " + " ".join(steps)


def out_checks():
    """What the MIDI track plays: stock's own scaling of what the hook hands it (0x40003fa6 on: the value's top 16 bits
    times DEP, 15 bits down, on the Part's value, kept to 0..127)."""
    got = {}
    for tag in ("midi_out0", "midi_out"):
        files = [(OUT / f"{tag}_note.{f}", OUT / f"{tag}_held.{f}") for f in MEVERY]
        if not check(f"MIDI: the {tag} run wrote its dumps", all(a.is_file() and b.is_file() for a, b in files)):
            return
        got[tag] = [(a.read_bytes()[0], signed(struct.unpack(">I", b.read_bytes())[0])) for a, b in files]
    plain, smooth = ([n for n, _h in got[t]] for t in ("midi_out0", "midi_out"))
    check("MIDI: with no SMT a square with DEP on a track's NOTE jumps it between its ends",
          {0, 112} <= set(plain) and len(set(plain)) <= 3, f"it takes {sorted(set(plain))}")
    wrong = [(f, n, h) for f, (n, h) in zip(MEVERY, got["midi_out"]) if n != min(127, max(0, NOTE + (((h >> 8) * OUT_DEP) >> 15)))]
    step = max(abs(b - a) for a, b in zip(smooth, smooth[1:]))
    check(f"MIDI: at SMT {OUT_SMT} the NOTE played is stock's scaling of the held value at every reading, and glides: no move over 8 between passes",
          not wrong and len(set(smooth)) > 30 and step <= 8,
          f"{len(wrong)} readings off {wrong[:2]}; {len(set(smooth))} values {min(smooth)}..{max(smooth)}, largest move {step}")


def phase_checks(kind):
    tag = kind.lower()
    base, moved = readings(f"{tag}_base"), readings(f"{tag}_phs")
    if not check(f"{kind}: the base and PHS runs wrote their dumps", bool(base and moved)):
        return
    for i, (name, _wave, shape) in enumerate(SHAPES):
        wrong = [(f, p, out) for f, (p, out) in zip(FRAMES, base[i]) if out != shape(p)]
        check(f"{kind}: {name} at PHS 0 is stock's waveform at its phase, {len(base[i])} readings", not wrong,
              "; ".join(f"frame {f}: phase {p:#x} gives {out:#x}" for f, p, out in wrong[:3]))
        check(f"{kind}: {name} at PHS {PHS[i]} runs its phase as at PHS 0", [p for p, _o in moved[i]] == [p for p, _o in base[i]])
        wrong = [(f, p, out, shape(ref.seen(p, PHS[i]))) for f, (p, out) in zip(FRAMES, moved[i]) if out != shape(ref.seen(p, PHS[i]))]
        check(f"{kind}: {name} at PHS {PHS[i]} is its waveform {PHS[i]} / 128 of a cycle ahead", not wrong,
              "; ".join(f"frame {f}: phase {p:#x} gives {out:#x}, want {w:#x}" for f, p, out, w in wrong[:3]))
        apart = sum(out != shape(p) for p, out in moved[i])
        check(f"control: {kind}: {name} at PHS {PHS[i]} is not its waveform at the unmoved phase", apart > len(FRAMES) // 5,
              f"{apart} of {len(FRAMES)} readings differ")


def audio_smooth_checks():
    got = series("audio", "audio_smt", EVERY, len(SMT))
    if not check("audio: the SMT run wrote its dumps", bool(got)):
        return
    values, helds = got
    for i, smt in enumerate(SMT):
        if not smt:
            check(f"audio: LFO {i} at SMT 0: the held value is the LFO's own, where smoothing would start",
                  set(helds[i]) <= set(values[i]) and len(set(values[i])) > 1,
                  f"held {sorted(set(helds[i]))[:3]}, the LFO's value takes {len(set(values[i]))} values")
            continue
        wrong = [(f, h1, ref.smooth(h0, x, smt)[1]) for f, h0, h1, x in zip(EVERY[1:], helds[i], helds[i][1:], values[i][1:])
                 if h1 != ref.smooth(h0, x, smt)[1]]
        check(f"audio: LFO {i} at SMT {smt}: the held value is the model's step every frame, {len(EVERY) - 1} frames", not wrong,
              "; ".join(f"frame {f}: {h:#x}, want {w:#x}" for f, h, w in wrong[:3]))
        check(f"audio: LFO {i} at SMT {smt}: the square swings, and the held value moves less a frame than it does",
              len(set(values[i])) > 1 and len(set(helds[i])) > 10 and max(abs(b - a) for a, b in zip(helds[i], helds[i][1:])) < 2 * FS,
              f"{len(set(helds[i]))} values, largest step {max(abs(b - a) for a, b in zip(helds[i], helds[i][1:])):#x}")


def midi_smooth_checks(tempo24):
    bpm, tag = tempo24 // 24, f"midi_smt{tempo24}"
    got = series("MIDI", tag, MEVERY, len(MSMT))
    if not check(f"MIDI at {bpm} BPM: the SMT run wrote its dumps", bool(got) and (OUT / f"{tag}_n").is_file()):
        return
    values, helds = got
    ns, want = list((OUT / f"{tag}_n").read_bytes()), [ref.midi_n(smt, tempo24) for smt in MSMT]
    played = struct.unpack(">I", (OUT / f"{tag}_tempo").read_bytes())[0]
    check(f"MIDI at {bpm} BPM: the tempo is played, and for SMT {MSMT} the engine smooths by {want}", played == tempo24 and ns == want,
          f"tempo x 24 {played}, n {ns}")
    step = MEVERY[1] - MEVERY[0]
    for i, smt in enumerate(MSMT):
        n, x, h = want[i], values[i], helds[i]
        if not n:
            check(f"MIDI at {bpm} BPM: LFO {i} at SMT {smt}, under a pass: the held value is the LFO's own", set(h) <= set(x) and len(set(x)) > 1,
                  f"held {sorted(set(h))[:3]}, the LFO's value takes {len(set(x))} values")
            continue
        moves = [(MEVERY[k], h[k - 1], h[k], x[k]) for k in range(1, len(h)) if h[k] != h[k - 1]]
        wrong = [(f, h1, ref.smooth(h0, v, n)[1]) for f, h0, h1, v in moves if h1 != ref.smooth(h0, v, n)[1]]
        check(f"MIDI at {bpm} BPM: LFO {i} at SMT {smt}: every move of the held value is the model's step by {n}, {len(moves)} passes",
              len(moves) > 40 and not wrong, "; ".join(f"frame {f}: {a:#x}, want {w:#x}" for f, a, w in wrong[:3]))
        # the time: from each swing of the square to the reading where the held value has covered 63.2 % of the way
        # (a square whose phase lands on the half reads 0 for one pass on its way across: the swing starts there)
        took, flips, side = [], [], 0
        for k, v in enumerate(x):
            if v and side and (v > 0) != (side > 0):
                first = k
                while first > 1 and x[first - 1] == 0:
                    first -= 1
                flips.append((first, v))
            side = v or side
        for (k, target), nxt in zip(flips, [f for f, _v in flips[1:]] + [len(x)]):
            start = h[k - 1]
            there = next((j for j in range(k, nxt) if abs(h[j] - start) >= 0.632 * abs(target - start)), None)
            if there is not None and abs(target - start) > FS // 2:
                took.append((there - k) * step)
        mean, audio = (sum(took) / len(took) if took else 0), ref.passes(smt)
        check(f"MIDI at {bpm} BPM: LFO {i} at SMT {smt} covers 63 % of a swing in the audio engine's time, {1000 * audio / ref.AUDIO_PASSES:.0f} ms, within 15 %",
              bool(took) and abs(mean / audio - 1) <= 0.15, f"{1000 * mean / ref.AUDIO_PASSES:.0f} ms over {len(took)} swings")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("remix", nargs="?", default=os.environ.get("REMIX", "lfo-phase-smooth"))
    ap.add_argument("--project", default=os.environ.get("OT_PROJECT", ""))
    ap.add_argument("--image", default=str(ROOT / "out/mainos_bus.bin"))
    a = ap.parse_args()
    if "LFO PHASE SMOOTH" not in registry.remix(a.remix).modules:
        GATE.na("verify_lfo_phase_smooth", f"{a.remix} carries no LFO PHASE SMOOTH")
        return 0
    if not a.project:
        GATE.skip("verify_lfo_phase_smooth", "no project (OT_PROJECT=<dir> or --project)")
        return 0
    image = pathlib.Path(a.image)
    if not EMU.is_file() or not image.is_file():
        GATE.skip("verify_lfo_phase_smooth", f"needs the port ({EMU.relative_to(ROOT)}, make emu-cf) and {image}")
        return 0
    project = pathlib.Path(a.project).expanduser()
    if not (project / "project.work").is_file():
        sys.exit(f"verify_lfo_phase_smooth: {project} is not a project")
    sym = {n: gatekit.runtime_symbol(n, "verify_lfo_phase_smooth", hint=": the map is the last build's, make bus REMIX=<this remix> first")
           for n in ("lp_parts", "lp_held", "lp_phase", "lp_smooth", "lp_mheld", "lp_mphase", "lp_msmooth", "lp_win")}

    OUT.mkdir(parents=True, exist_ok=True)
    for old in [*OUT.glob("*.[0-9]*"), *OUT.glob("*_n"), *OUT.glob("*_tempo")]:
        old.unlink()
    card = stage(project)
    runs = [shape_run(kind, f"{kind.lower()}_{tag}", sym["lp_parts"], phs)
            for kind in ENGINES for tag, phs in (("base", [0] * len(SHAPES)), ("phs", PHS))]
    runs += [smooth_run("audio", "audio_smt", sym, SMT, EVERY, 6)]
    runs += [smooth_run("MIDI", f"midi_smt{t}", sym, MSMT, MEVERY, 3, 0 if t == 2880 else t) for t in MTEMPOS]
    runs += [out_run("midi_out0", sym, 0), out_run("midi_out", sym, OUT_SMT)]
    subprocess.run([str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "PHASE", "--load-ms", "20000",
                    *[arg for run in runs for arg in ("--scenario", run)]], cwd=ROOT, capture_output=True, text=True, timeout=1800)
    for kind in ENGINES:
        phase_checks(kind)
    audio_smooth_checks()
    for t in MTEMPOS:
        midi_smooth_checks(t)
    out_checks()

    if STOCK.is_file():
        nm = subprocess.run(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], capture_output=True, text=True).stdout
        sym.update({f[2]: int(f[0], 16) for f in (ln.split() for ln in nm.splitlines())
                    if len(f) == 3 and f[2] in ("store_npend", "store_pend", "store_info_lines", "store_info_lp")})
        table = bytes([77]) + bytes(FILE_B - 1)
        bad = b"LFPS" + struct.pack(">3I", 1, FILE_B, zlib.crc32(table) ^ 1) + table
        pointer = struct.unpack_from(">I", STOCK.read_bytes(), SETUP - IMAGE_BASE)[0]
        page_checks(panel(image, card, stage(project, {"lfophs.work": bad}), sym, pointer), sym, bad,
                    "LFO PHASE SMOOTH LOCKS" in registry.remix(a.remix).modules)
    else:
        GATE.skip("verify_lfo_phase_smooth: the page and the file", f"needs the stock OS for its LFO key ({STOCK.relative_to(ROOT)}, make os && make recon)")

    print(f"verify_lfo_phase_smooth: {len(GATE.fails)} failed of {GATE.checks} checks")
    return GATE.exit_code()


if __name__ == "__main__":
    sys.exit(main())
