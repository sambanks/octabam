#!/usr/bin/env python3
"""Build the ColdFire unit `arp_unit.s` from arp.c + hooks.s, or --check that the checked-in copy is current, or
--dry to compile only. Needs m68k-elf-gcc. Reads no firmware."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools/build"))
import c_unit  # noqa: E402  (tools/build/c_unit.py)

# Besides the unit's own labels: WAVE's chord and HOLD tables, CHORDS FACTORY's slots, STORE's Part context,
# SCALES' Part scale and catalogue.
STOCK_CALLS = {'wcf_chord', 'wcf_amp_hold', 'ch_bank', 'store_part_audio_context', 'sc_part', 'sc_mask'}

UNIT = c_unit.Unit(HERE, 'arp_unit.s', ('arp.c',), asm=('hooks.s',), stock_calls=STOCK_CALLS)

if __name__ == '__main__':
    c_unit.main(UNIT)
