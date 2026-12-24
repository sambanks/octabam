#!/usr/bin/env python3
"""Build the ColdFire unit `lps_unit.s` from page.c + engine.s + hooks.s,
or --check that the checked-in copy is current, or --dry to compile only.

Needs m68k-elf-gcc. Reads no firmware.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools/build"))
import c_unit  # noqa: E402  (tools/build/c_unit.py: compile, checks, --check / --dry)

# Stock targets besides the unit's own labels: STORE's context readers and
# file calls; page.c's window, layer and drawing (ot_stock.h), in hex as GCC
# prints them in decimal (the scan reads both).
STOCK_CALLS = {'store_part_ui_context', 'store_part_audio_context', 'store_part_midi_context',
               'store_path', 'store_fopen', 'store_fread', 'store_fwrite', 'store_fclose', 'store_crc32',
               'store_refuse',
               '0x4005829c', '0x40055db4', '0x40031494', '0x4003146c', '0x40012bd8', '0x40012f30',
               '0x40012254', '0x40016388',
               # engine.s: where the hooks resume in the engines
               '0x4000d024', '0x4000d05a', '0x40003f60', '0x40003fac',
               # hooks.s: where the Part hooks resume
               '0x4004ab70', '0x40029334', '0x400292a8', '0x40029a8a'}

UNIT = c_unit.Unit(HERE, 'lps_unit.s', ('page.c',), asm=('engine.s', 'hooks.s'), stock_calls=STOCK_CALLS,
                   remix_inc='.set LPS_CLIENT, 16\n')

if __name__ == '__main__':
    c_unit.main(UNIT)
