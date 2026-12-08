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
"""

import runpy
from pathlib import Path

from remix.schema import Category, Detour, Gate, Kind, Linked, Module, Poke, Evidence, Level, SymbolRef


_SCALE_AT = Detour(0x400D2CA8, bytes(6), "sc", "sc_part_mask",
                   "SCALE QUANTIZER's scale accessor (its scale.s stub, left out): the Part scale")


def _select(keys):
    """Beside SCALE QUANTIZER: its accessor answers the Part scale."""
    if "SCALE QUANTIZER" not in keys:
        return {}
    return {"detours": _DETOURS + (_SCALE_AT,)}


def _sources(modules, _remix):
    """remix.inc: which modules answer kl_source on the audio side (README "Sources"),
    whether CHORDS FACTORY is beside it (a chord step plays as written), and SCALES'
    number in STORE's refusal registry."""
    ids = runpy.run_path(str(Path(__file__).parents[1] / "store/manifest.py"))["CLIENT_IDS"]
    return (f".set HAVE_SCALE_QUANTIZER, {int('SCALE QUANTIZER' in modules)}\n"
            f".set HAVE_CHORDS, {int('CHORDS FACTORY' in modules)}\n"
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
)


MODULE = Module(
    name="scales",
    key="SCALES",
    kind=Kind.CF_PATCH,
    category=Category.MIDI_USB,
    author="djib",
    author_url="https://github.com/Djibdjib",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="djib", image="OCTABAM26", date="2026-10-31",
        note="(live-djib, BUILD 26), 31 Oct 2026: the chooser, the snapped notes and LEDs, scales.work across SAVE"
             " PROJECT and a power cycle; verify_scales on MKI and MKII"),),
    doc="One catalogue of 52 scales in 9 families; a scale per Part (FUNC + push encoder F) that "
        "every track follows -- SCALE QUANTIZER's snaps, the MIDI tracks, CHORDS FACTORY; a MIDI "
        "track's own scale on ARP SETUP's KEY (turn: the tonic; push: the chooser, FOLLOW PART "
        "puts it back); the CHROMATIC trig keys light the scale.",
    linked=(Linked("sc", "modules/scales/scales.s", dram=True, include=_sources),),
    pokes=(Poke(0x400D4096, bytes.fromhex("00000019"), bytes.fromhex("00000055"),
                "ARP SETUP KEY: 85 values, stock's 25 and MIDI SCALES' modes"),),
    symbol_refs=(SymbolRef(0x400D40C6, 0x4003B790, "sc", "sc_format",
                           "ARP SETUP KEY formatter: the tonic and the scale's short name"),),
    detours=_DETOURS,
    select=_select,
    conflicts=(("MIDI SCALES", "both own ARP SETUP's KEY; SCALES reads MIDI SCALES' KEY values "
                               "and plays its modes"),),
    requires=("STORE",),
    gates=(Gate("tools/verify/verify_scales.py", venv=True),),
)
