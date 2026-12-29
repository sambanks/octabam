"""CHORDS FACTORY -- a bank of chord progressions, voiced by voice leading.

Sixteen chord slots per bank, one per trig key, played in order as a
progression. A chord is built (root, type, inversion, spread, octave), typed
on the trig keys (FUNC held: a chromatic keyboard), or -- after a slot that
holds one -- voiced from it: the module offers the voicings that move the
voices least (common notes kept, no crossing), best first, and any voice can
then be moved by hand. At most four voices: one MIDI trig's NOTE and NOT2-4.
The editor is MIDI NOTE SETUP's (FUNC + SRC), laid out like LFO SETUP: rows
TRACK (stock's setup), CHORD and VOICES chosen with UP / DOWN; on WAVE tracks
it is a page of its own (PAGES: SRC again). A held trig key sounds its slot on
the track's MIDI channel. The
slots are saved with the project in chords.work (a STORE client).

CHORDS is also a trig mode of the MIDI tracks (FUNC + DOWN: TRACKS,
CHROMATIC, CHORDS, QUICK MUTE; mode 2, SLOTS on the audio tracks): the trig
keys play the bank's slots, green when they hold a chord, yellow while held,
through stock's CHROMATIC note -- the arpeggiator and the KEY take the
chord's notes as keys held. A chord goes on a trig by live recording (one
trig, NOTE and NOT2-4) or, in GRID RECORDING, with trigs held and UP: a
chooser of MAIN MENU's size lists the bank's chords (UP / DOWN, heard; YES
places it). Beside SCALES a chord step plays as built (SCALES' HAVE_CHORDS),
and with FUNC held on the page the trig keys light as the keyboard they type
on (SCALES' sc_keyboard, the chord green; C major without SCALES). The engine
is C (chords.c, host-tested by verify.py);
generate.py builds chords_unit.s from it, adapter.c and hooks.s.
"""

import runpy
from pathlib import Path

from remix.schema import Category, Claims, Detour, Gate, Kind, Linked, Module, Poke, Evidence, Level, SymbolRef

H = bytes.fromhex
MIDI_MODES = 0x400A74C0                 # stock's MIDI trig modes: 0, 1, 4 (TRACKS, CHROMATIC, QUICK MUTE)


def _inc(modules, _remix):
    """remix.inc: whether SCALES answers ch_scale, whether SCALES' HARM answers
    ch_harm_key, and the module's number in STORE's refusal registry."""
    ids = runpy.run_path(str(Path(__file__).parents[1] / "store/manifest.py"))["CLIENT_IDS"]
    return (f".set HAVE_SCALES, {int('SCALES' in modules)}\n"
            f".set HAVE_HARM, {int('SCALES' in modules)}\n.set CH_CLIENT, {ids['CHORDS FACTORY']}\n"
            f".set HAVE_ARP, {int('MACHINE ARP' in modules)}\n"
            f".set HAVE_SCALE_QUANTIZER, {int('SCALE QUANTIZER' in modules)}\n")


MODULE = Module(
    name="chords",
    key="CHORDS FACTORY",
    kind=Kind.CF_PATCH,
    category=Category.MIDI_USB,
    author="djib",
    author_url="https://github.com/Djibdjib",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="djib", image="OCTABAM36", date="2026-11-05",
        note="-43 (3-5 Nov 2026, the live-djib rig, with SCALES): the page, the slots, voice leading, the trig "
             "mode, live recording, TRIG + UP, the FUNC keyboard; verify_chords (the port), verify.py (the engine)"),),
    doc="Chord progressions for a MIDI track: sixteen slots per bank on the trig keys, each chord "
        "built (root, type, inversion, spread, octave), typed on the trig keys (FUNC) or voiced from "
        "the slot before by voice leading (the smoothest first, then the next ones); a voice moved by "
        "hand (VX1-4); the bass free or the root; the scale's chords from SCALES (DEGR). "
        "Heard on the track's channel while a trig key is held. Saved in chords.work (a STORE client). "
        "Edited in MIDI NOTE SETUP's CHORD and VOICES rows (UP / DOWN, as LFO SETUP's list). CHORDS is also a MIDI trig mode (FUNC + DOWN): "
        "the trig keys play the slots, green, through stock's CHROMATIC note (the arpeggiator follows); "
        "live recording or TRIG + UP (a chooser window) puts a chord on a trig.",
    linked=(Linked("ch", "modules/chords/chords_unit.s", cpu="5475", dram=True, include=_inc),),
    detours=(
        Detour(0x400359FA, H("2c3c400beb72"), "ch", "ch_lbl_list",
               "the trig modes' list: mode 2 named CHORDS in MIDI mode"),
        Detour(0x40036046, H("41f9400beb72"), "ch", "ch_lbl_bar",
               "the trig mode's name on the screen: CHORDS in MIDI mode"),
        Detour(0x40050294, H("2f022039460d16f8"), "ch", "ch_mode_key",
               "the trig key handler's mode 2: a slot's chord in MIDI mode, SLOTS in audio", pad_to=8),
        Detour(0x400441F6, H("71b9100b14cc"), "ch", "ch_mode_led",
               "the trig LED pass's mode 2: the slots' LEDs in MIDI mode, SLOTS' in audio"),
        Detour(0x40035F92, H("2039460d16f8"), "ch", "ch_box_head",
               "the trig mode box's header for mode 2: the slots holding a chord, n/16, in MIDI mode"),
        Detour(0x400458B0, H("7001b0b9460d16f066000082"), "ch", "ch_oct_l",
               "FUNC + LEFT's trig mode test (the CHROMATIC octave): also CHORDS on a WAVE track", pad_to=12),
        Detour(0x400458E4, H("7001b0b9460d16f0664e"), "ch", "ch_oct_r",
               "FUNC + RIGHT's trig mode test: also CHORDS on a WAVE track", pad_to=10),
        Detour(0x40044B74, H("4878000a4878003d"), "ch", "ch_box_pic",
               "the trig mode box's picture for mode 2: CHROMATIC's octave column and the chord last played's name "
               "(GRID RECORDING: the held step's), on a MIDI or WAVE track",
               pad_to=8),
        Detour(0x40044006, H("2039460d16f0"), "ch", "ch_kbd_pass",
               "the trig LED pass's trig mode test: the keyboard while CHORDS' page types notes (FUNC held)"),
        Detour(0x40059948, H("2079400bc6e4"), "ch", "ch_ns_open_hook",
               "MIDI NOTE SETUP opened: the row list's UP / DOWN, and a chord row's knobs and trig keys, on top"),
        Detour(0x40056808, H("4ab9400bc6c0"), "ch", "ch_ns_close_hook",
               "MIDI NOTE SETUP closed: the row list's layers popped"),
        Detour(0x40036548, H("4fefffcc48d77cfc"), "ch", "ch_ns_draw_hook",
               "MIDI NOTE SETUP drawn: the row list, the slot's chord and the slots on the left; a chord row's cells",
               pad_to=8),
        Detour(0x40045502, H("4878000148780009"), "ch", "ch_box_bar",
               "the trig mode box's sample bar for modes 2 / 3: none in MIDI mode (CHORDS plays no sample)",
               pad_to=8),
    ),
    pokes=(Poke(0x4005872E, H("7003"), H("7004"), "the MIDI trig modes' list has four rows"),),
    symbol_refs=tuple(SymbolRef(a, MIDI_MODES, "ch", "ch_midimodes", "the MIDI trig modes: 0, 1, 2 (CHORDS), 4")
                      for a in (0x40035A24, 0x40051EFC, 0x40051F6C)),
    claims=Claims(sram=((0x100F859C, 4, "CHORDS FACTORY: MIDI's trig mode is CHORDS, over a power cycle"),)),
    requires=("STORE", "PAGES"),
    gates=(Gate("modules/chords/verify.py", remix_arg=False),
           Gate("tools/verify/verify_chords.py", venv=True, stage="image"),
           Gate("tools/verify/verify_c_units.py", remix_arg=False)),
)
