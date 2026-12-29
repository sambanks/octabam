"""SCALES -- one catalogue of scales for every module, a chooser, and the
CHROMATIC trig keys lit with the scale.

The catalogue: 52 scales in 9 families (MAJOR and its seven modes,
MELODIC MINOR, HARMONIC MINOR, HARMONIC MAJOR, DOUBLE HARMONIC, PENTATONIC,
BLUES, JAPANESE, SYMMETRIC), each a 12-bit mask over the semitones above
its tonic (IONIAN = 1010 1101 0101), named by an ID that never changes.
Other modules ask it (sc_mask, sc_name, sc_snap, ...) and open its chooser
(sc_pick) rather than carry their own tables: README "Service".

The Part scale: one scale and tonic per bank and Part, set with FUNC +
encoder F pushed from any track (the chooser with an OFF row; encoder F
turns the tonic). Every track follows it: SCALE QUANTIZER's snaps (its
SCALE_AT accessor answers the Part scale, and its SCALE / ROOT bytes are
kept equal to it), the MIDI tracks' notes, CHORDS FACTORY.

A MIDI track's ARP SETUP KEY gives the track a scale of its own: turned,
the tonic; pressed, the chooser, with a FOLLOW PART row that puts the track
back on the Part scale. KEY reads PART while the track follows. The KEY
keeps stock's and MIDI SCALES' values for their scales; the others keep
their ID in scales.work (a STORE client), no native byte.

The CHROMATIC keys light the scale (the tonic yellow, the scale red, the
rest dark). OFF: stock's C major.

Beside CHORDS FACTORY, NOTE SETUP has a SCALE row (its adapter.c draws it):
KEY, the same setting as ARP SETUP's, SCAL and HARM.

HARM (a MIDI track's NOTE SETUP: encoder C on the SCALE row, encoder F
without CHORDS FACTORY; after an idea by radiohagen, #1019): ON makes every note the track plays follow its scale. HARM is the
setup record's byte +5, a slot stock leaves empty, which stock already saves
with the Part, copies with it and applies to the live record. ON reads every
note (NOTE, and NOTE plus each NOT2-4 offset) as a key in C major: its white
key is a degree and plays that degree of the track's scale. A scale of seven
notes plays degree for degree; any other plays the note it has closest to
the key's place in C major, in the key's own octave. Stock data changed for
it: NOTE SETUP slot F's name, count, widget, formatter and enable bit; the
formatters of NOTE and NOT2-4. The trig's detour (0x4009fa2a) rewrites the
four notes stock built before they reach the arpeggiator. harmony.c has the
musical rules, harmony_hooks.s the stock-facing entries; generate.py builds
harmony_unit.s from both.
"""

import runpy
from pathlib import Path

from remix.schema import Category, Detour, Gate, Kind, Linked, Module, Poke, Evidence, Level, SymbolRef

HM = "harmony"                  # HARM's unit
NOTE_PAGE = 0x400D3E06          # the MIDI NOTE page's descriptor entry (E, PARAM_PAGES.md section 2)
SLOT_F = 11                     # NOTE SETUP's encoder F: page 2's sixth slot
STOCK_NOTE_FMT, STOCK_NOT_FMT = 0x4003B9C4, 0x4003BA68
SWITCH_WIDGET = 0x400477D4      # stock's boolean (DELAY's switches)


def _field(offset, slot):
    return NOTE_PAGE + offset + 4 * slot



_SCALE_AT = Detour(0x400D2CA8, bytes(6), "sc", "sc_part_mask",
                   "SCALE QUANTIZER's scale accessor (its scale.s stub, left out): the Part scale")


def _select(keys):
    """Beside SCALE QUANTIZER: its accessor answers the Part scale. Beside CHORDS
    FACTORY, HARM is on NOTE SETUP's SCALE row (CHORDS FACTORY draws it there with
    the KEY and the scales), so the TRACK row's encoder F stays off, as stock's."""
    over = {}
    if "SCALE QUANTIZER" in keys:
        over["detours"] = _DETOURS + (_SCALE_AT,)
    if "CHORDS FACTORY" in keys:
        over["pokes"] = tuple(p for p in _POKES if p is not _HARM_ON)
    return over


def _sources(modules, _remix):
    """remix.inc: which modules answer kl_source on the audio side (README "Sources"),
    whether CHORDS FACTORY is beside it (a chord step plays as written), and SCALES'
    number in STORE's refusal registry."""
    ids = runpy.run_path(str(Path(__file__).parents[1] / "store/manifest.py"))["CLIENT_IDS"]
    return (f".set HAVE_SCALE_QUANTIZER, {int('SCALE QUANTIZER' in modules)}\n"
            f".set HAVE_CHORDS, {int('CHORDS FACTORY' in modules)}\n"
            f".set HAVE_ARP, {int('MACHINE ARP' in modules)}\n"
            f".set SC_CLIENT, {ids['SCALES']}\n")


_DETOURS = (
    Detour(0x400442E2, bytes.fromhex("42854284428647f9400135b0"), "sc", "kl_chromatic",
           "trig-LED pass, CHROMATIC branch: the track's scale instead of C major",
           pad_to=12),
    Detour(0x40056AB8, bytes.fromhex("4ab9460d1e4c"), "sc", "kl_tick",
           "UI task's per-tick routine: FUNC + encoder F pushed opens the Part scale's chooser, "
           "encoder F pushed in ARP SETUP the track's; SCALE QUANTIZER's SCALE / ROOT follow "
           "the Part scale; a scale changed while in CHROMATIC asks for the trig LEDs"),
    Detour(0x4007A3E2, bytes.fromhex("7205b280660000e4"), "sc", "sc_encoder",
           "ARP SETUP's encoder F: the tonic, the scale kept", pad_to=8),
    Detour(0x4009FB58, bytes.fromhex("4aaeffc06f22"), "sc", "sc_output",
           "stock's output quantization: the notes snap to a scale stock does not play"),
    Detour(0x4009FA2A, bytes.fromhex("240e59822f02"), HM, "hm_seq",
           "a MIDI trig's four notes, built from NOTE and NOT2-4, before the arpeggiator: HARM's"),
)


_HARM_ON = Poke(NOTE_PAGE + 0x1C4, b"\x01", b"\x11", "NOTE SETUP's enable bits: F on beside SBNK")
_POKES = (Poke(0x400D4096, bytes.fromhex("00000019"), bytes.fromhex("00000055"),
                "ARP SETUP KEY: 85 values, stock's 25 and MIDI SCALES' modes"),
           Poke(NOTE_PAGE + 0x4E + 6 * SLOT_F, b"----\0\0", b"HARM\0\0", "NOTE SETUP F's name"),
           Poke(_field(0xD2, SLOT_F), (128).to_bytes(4, "big"), (2).to_bytes(4, "big"),
                "NOTE SETUP F: two values, OFF ON"),
           Poke(_field(0x132, SLOT_F), bytes(4), SWITCH_WIDGET.to_bytes(4, "big"),
                "NOTE SETUP F's widget: stock's boolean"),
           _HARM_ON)


MODULE = Module(
    name="scales",
    key="SCALES",
    kind=Kind.CF_PATCH,
    category=Category.MIDI_USB,
    author="djib",
    author_url="https://github.com/Djibdjib",
    coauthors=(("sambanks", "https://github.com/sambanks"),),
    evidence=(Evidence(Level.UNIT, unit="MKII", who="djib", image="OCTABAM26", date="2026-10-31",
        note="(live-djib, BUILD 26), 31 Oct 2026: the chooser, the snapped notes and LEDs, scales.work across SAVE"
             " PROJECT and a power cycle; verify_scales on MKI and MKII"),),
    doc="One catalogue of 52 scales in 9 families; a scale per Part (FUNC + push encoder F) that "
        "every track follows -- SCALE QUANTIZER's snaps, the MIDI tracks, CHORDS FACTORY; a MIDI "
        "track's own scale on ARP SETUP's KEY (turn: the tonic; push: the chooser, FOLLOW PART "
        "puts it back), the same setting as KEY on NOTE SETUP's SCALE row; the CHROMATIC trig keys light the scale; HARM on a MIDI track's NOTE SETUP "
        "makes every note it plays follow its scale, read as a degree from its white key (after an "
        "idea by radiohagen).",
    linked=(Linked("sc", "modules/scales/scales.s", dram=True, include=_sources),
            Linked(HM, "modules/scales/harmony_unit.s", cpu="5475", dram=True)),
    pokes=_POKES,
    symbol_refs=(SymbolRef(0x400D40C6, 0x4003B790, "sc", "sc_format",
                           "ARP SETUP KEY formatter: the tonic and the scale's short name"),
                 SymbolRef(_field(0x102, SLOT_F), 0, HM, "hm_harm_fmt", "NOTE SETUP F's formatter: OFF ON"),
                 SymbolRef(_field(0x102, 0), STOCK_NOTE_FMT, HM, "hm_note_fmt",
                           "NOTE's formatter: the degree under HARM"),
                 *(SymbolRef(_field(0x102, slot), STOCK_NOT_FMT, HM, "hm_not_fmt",
                             f"NOT{slot - 1}'s formatter: the note it plays under HARM") for slot in (3, 4, 5))),
    detours=_DETOURS,
    select=_select,
    conflicts=(("MIDI SCALES", "both own ARP SETUP's KEY; SCALES reads MIDI SCALES' KEY values "
                               "and plays its modes"),),
    requires=("STORE",),
    gates=(Gate("tools/verify/verify_scales.py", venv=True),
           Gate("tools/verify/verify_scales_harm.py", venv=True, stage="image")),
)
