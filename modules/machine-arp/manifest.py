"""MACHINE ARP -- a chord and an arpeggiator for WAVE, CX OSC and OCTA-303 tracks.

AMP SETUP (FUNC + AMP) gets a list where it had a picture, as MIDI NOTE
SETUP's: AMP, CHORD, ARP; on a FLEX or STATIC track AMP, SCALE. The chord is
built from the Part's scale while the track follows it. A START of the track
starts the arp; it runs for the track's AMP HOLD on the sequencer's tempo.
Its hook sits between the frame builder and the packer: a note is the START
bit the machines read (0x46104d0c) and an offset on the track's PTCH word,
so nothing passes stock's trig path and the step's sound locks stay for the
run. The Part's settings and its sixteen saved chords are arp.work's, and a
Kit's (KITS).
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
    doc="A chord and an arpeggiator for WAVE, CX OSC and OCTA-303 tracks, in AMP SETUP (FUNC + AMP), UP / DOWN: the "
        "chord every key and trig plays, built from the Kit's scale while the track follows it, and an arp over 1-4 "
        "octaves of it, 1/64 to 1/1, that a held key or a trig runs and LTCH keeps going. The Kit's scale and its "
        "sixteen saved chords are in LOAD KIT (KITS). Saved with the project and with a Kit.",
    linked=(Linked("ar", "modules/machine-arp/arp_unit.s", cpu="5475", dram=True, include=_inc),),
    detours=(
        Detour(0x4000D0AE, H("d1fc80000110"), "ar", "ar_hook",
               "between the frame builder and the packer: the arp's frame", kind="jsr"),
        Detour(0x4004FC84, H("2002eb8841f946c7dfda"), "ar", "ar_key_hook",
               "a CHROMATIC key on an audio track: onto the scale, or the end of a latched arp", pad_to=10),
        Detour(0x4006D754, H("4ab9460e5e30"), "ar", "ar_km_close_hook",
               "a stock list closed: LOAD KIT's scale and chords (CHORDS FACTORY) let go of the keys"),
        Detour(0x40059D78, H("2079400bb9a0"), "ar", "ar_amp_open_hook",
               "AMP SETUP opened: the list's UP / DOWN and the row's knobs on top"),
        Detour(0x40056880, H("4ab9400bb97c"), "ar", "ar_amp_close_hook",
               "AMP SETUP closed: the list's layers popped"),
        Detour(0x40036794, H("4fefffd448d77cfc"), "ar", "ar_amp_draw_hook",
               "AMP SETUP drawn: the list over its picture, a row's cells", pad_to=8),
    ),
    requires=("STORE", "PAGES", "WAVE CF", "CHORDS FACTORY", "SCALES", "KITS"),
    gates=(Gate("tools/verify/verify_machine_arp.py", venv=True, stage="image", project=True),
           Gate("tools/verify/verify_machine_arp_page.py", venv=True, stage="image", project=True),
           Gate("tools/verify/verify_machine_arp_file.py", venv=True, stage="image", project=True),
           Gate("tools/verify/verify_c_units.py", remix_arg=False)),
)
