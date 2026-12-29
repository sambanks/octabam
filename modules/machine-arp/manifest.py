"""MACHINE ARP -- an arpeggiator of their own for WAVE, CX OSC and OCTA-303 tracks.

A START of the track starts the arp; it runs for the track's AMP HOLD on
the sequencer's tempo. Its hook sits between the frame builder and the
packer: a note is the START bit the machines read (0x46104d0c) and an offset
on the track's PTCH word, so nothing passes stock's trig path and the
step's sound locks stay for the run.
"""

from remix.schema import Category, Detour, Kind, Linked, Module

H = bytes.fromhex

MODULE = Module(
    name="machine-arp",
    key="MACHINE ARP",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="Sam Banks",
    author_url="https://github.com/sambanks",
    doc="An arpeggiator for WAVE, CX OSC and OCTA-303 tracks, started by the track's own trigs and keys: UP, DOWN, "
        "CYCLE or RANDOM over 1-4 octaves of a chord, 1/64 to 1/1.",
    linked=(Linked("ar", "modules/machine-arp/arp_unit.s", cpu="5475", dram=True),),
    detours=(
        Detour(0x4000D0AE, H("d1fc80000110"), "ar", "ar_hook",
               "between the frame builder and the packer: the arp's frame", kind="jsr"),
    ),
    requires=("STORE", "WAVE CF", "CHORDS FACTORY", "SCALES"),
)
