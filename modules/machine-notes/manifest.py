"""MACHINE NOTES -- play a note on an OCTA-303, WAVE or CX OSC track from code, without MIDI.

Stock plays a MIDI note on an audio track by writing that track's lock block
(the pitch in byte 0) and its voice command (0x1d start, 0x40 release); the
frame path copies the block and starts or releases the voice
(docs/firmware/MIDI.md, Appendix B section 2). MACHINE NOTES makes the same
writes from no MIDI message, in the pitch law of the track's machine (raw 64
+ semitones), so CHORDS FACTORY's trig mode and the audio arpeggiator can
play a machine track (sambanks/octabam#1363). A service: no detour, no poke,
no stock site; one DRAM unit. It reads the machine byte and the signature of
the Part the audio engine plays through STORE.
"""

from remix.schema import Category, Gate, Kind, Linked, Module

_MACHINES = (("OCTA303", "MN_HAVE_303"), ("CX OSC", "MN_HAVE_CX"), ("WAVE CF", "MN_HAVE_WAVE"))


def _inc(modules, _remix):
    """remix.inc: which machines this remix carries; a signature of one it lacks plays as FLEX."""
    return "".join(f".set {flag}, {int(key in modules)}\n" for key, flag in _MACHINES)


MODULE = Module(
    name="machine-notes",
    key="MACHINE NOTES",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="Sam Banks",
    author_url="https://github.com/sambanks",
    doc="Platform service: a note started or released on an OCTA-303, WAVE or CX OSC track from code "
        "(mn_kind, mn_on, mn_off), as stock plays a MIDI note on an audio track, without MIDI. "
        "For CHORDS FACTORY's trig mode and the audio arpeggiator on machine tracks.",
    linked=(Linked("mn", "modules/machine-notes/notes.s", dram=True, include=_inc),),
    requires=("STORE",),
    gates=(Gate("tools/verify/verify_machine_notes.py", venv=True, stage="image", project=True),),
)
