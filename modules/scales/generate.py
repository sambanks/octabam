#!/usr/bin/env python3
"""Build the ColdFire unit `harmony_unit.s` from harmony.c + harmony_hooks.s,
or --check that the checked-in copy is current, or --dry to compile only.

Needs m68k-elf-gcc. Reads no firmware.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools/build"))
import c_unit  # noqa: E402

# SCALES' and STORE's services; stock's sprintf and its NOTE and NOT2-4 formatters.
STOCK_CALLS = {'sc_track', 'sc_track_ctx', 'sc_mask', 'store_part_midi_context',
               '0x40013a08', '0x4003b9c4', '0x4003ba68', '0x4009fa30'}

UNIT = c_unit.Unit(HERE, 'harmony_unit.s', ('harmony.c',), asm=('harmony_hooks.s',), stock_calls=STOCK_CALLS)

if __name__ == '__main__':
    c_unit.main(UNIT)
