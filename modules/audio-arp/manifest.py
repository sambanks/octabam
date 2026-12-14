"""AUDIO ARP -- an arpeggiator on an OCTA-303, CX OSC or WAVE track, without MIDI LOOPBACK.

The notes held on a machine track (CHORDS FACTORY's trig keys in CHORDS: a
slot's chord) are played one at a time, at the arp's speed on the
sequencer's tempo and its steps, through MACHINE NOTES. Per audio track: on,
MODE (UP, DOWN, UP-DOWN, RANDOM), SPEED (1/64 .. 1/1), RANGE (1..4 octaves),
LEN (the note's length, sixteenths of the arp's step), on a page of their
own (SRC again on a machine track, a PAGES client) and saved with the
project in arp.work (a STORE client). The engine runs once
a frame from the frame interrupt's epilogue, alone or in HOOKS' frame_tail
bridge (sambanks/octabam#1363).
"""

import runpy
from pathlib import Path

from remix.schema import Category, Detour, Gate, Kind, Linked, Module

H = bytes.fromhex


def _inc(modules, _remix):
    """remix.inc: HK_FRAME_TAIL, 1 when HOOKS' frame_tail bridge calls ar_tail (it then returns); the
    module's number in STORE's refusal registry."""
    from remix import hooks_flags
    ids = runpy.run_path(str(Path(__file__).parents[1] / "store/manifest.py"))["CLIENT_IDS"]
    return hooks_flags.inc("AUDIO ARP", modules) + f".set AR_CLIENT, {ids['AUDIO ARP']}\n"


MODULE = Module(
    name="audio-arp",
    key="AUDIO ARP",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="Sam Banks",
    author_url="https://github.com/sambanks",
    doc="An arpeggiator on OCTA-303, CX OSC and WAVE tracks, without MIDI: the chord held on CHORDS "
        "FACTORY's trig keys played one note at a time, UP / DOWN / UP-DOWN / RANDOM over 1-4 octaves, "
        "1/64 to 1/1, on the sequencer's tempo and steps. Its page: SRC again on a machine track (a PAGES "
        "client). Saved in arp.work (a STORE client).",
    linked=(Linked("ar", "modules/audio-arp/arp_unit.s", cpu="5475", dram=True, include=_inc),),
    detours=(
        Detour(0x4000D9A6, H("4cd77fff4fef00fc4e73"), "ar", "ar_tail",
               "the frame interrupt's epilogue, every exit path: the arp's frame", pad_to=10),
    ),
    requires=("MACHINE NOTES", "STORE"),
    gates=(Gate("tools/verify/verify_audio_arp.py", venv=True, stage="image", project=True),),
)
