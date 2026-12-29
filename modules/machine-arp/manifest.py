"""MACHINE ARP -- NOTE SETUP for WAVE, CX OSC and OCTA-303 tracks (page.c): a scale and an arpeggiator of their own.

A START of the track starts the arp; it runs for the track's AMP HOLD on
the sequencer's tempo. Its hook sits between the frame builder and the
packer: a note is the START bit the machines read (0x46104d0c) and an offset
on the track's PTCH word, so nothing passes stock's trig path and the
step's sound locks stay for the run.
"""

import runpy
from pathlib import Path

from remix.schema import Category, Detour, Gate, Kind, Linked, Module

H = bytes.fromhex
IDS = runpy.run_path(str(Path(__file__).parents[1] / "store/manifest.py"))["CLIENT_IDS"]


def _inc(modules, remix=None):
    return f".set AR_CLIENT, {IDS['MACHINE ARP']}\n"


MODULE = Module(
    name="machine-arp",
    key="MACHINE ARP",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="Sam Banks",
    author_url="https://github.com/sambanks",
    doc="NOTE SETUP for WAVE, CX OSC and OCTA-303 tracks (SRC pressed again): the track's own scale, the bank's chord "
        "slots, and an arpeggiator the track's own trigs and keys start, over 1-4 octaves of a chord, 1/64 to 1/1.",
    linked=(Linked("ar", "modules/machine-arp/arp_unit.s", cpu="5475", dram=True, include=_inc),),
    detours=(
        Detour(0x4000D0AE, H("d1fc80000110"), "ar", "ar_hook",
               "between the frame builder and the packer: the arp's frame", kind="jsr"),
    ),
    requires=("STORE", "PAGES", "WAVE CF", "CHORDS FACTORY", "SCALES"),
    gates=(Gate("tools/verify/verify_machine_arp.py", venv=True, stage="image", project=True),
           Gate("tools/verify/verify_machine_arp_page.py", venv=True, stage="image", project=True),
           Gate("tools/verify/verify_machine_arp_file.py", venv=True, stage="image", project=True),
           Gate("tools/verify/verify_c_units.py", remix_arg=False)),
)
