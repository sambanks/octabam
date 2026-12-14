#!/usr/bin/env python3
"""Build the ColdFire unit `arp_unit.s` from arp.c + hooks.s, or --check that the checked-in copy is current, or
--dry to compile only. Needs m68k-elf-gcc. Reads no firmware."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools/build"))
import c_unit  # noqa: E402  (tools/build/c_unit.py)

# The unit's targets besides its own labels: MACHINE NOTES' C entries; STORE's file calls and the stock file
# copy; the page's window, layer and drawing
# calls (ot_stock.h; GCC prints them in decimal: the scan reads both).
STOCK_CALLS = {'mn_kind_c', 'mn_on_c', 'mn_off_c',
               'store_path', 'store_fopen', 'store_fread', 'store_fwrite', 'store_fclose', 'store_crc32',
               'store_refuse', '0x40016388',
               '0x4005829c', '0x40055db4', '0x40057c84', '0x400356a8', '0x40031494', '0x4003146c',
               '0x40012bd8', '0x40012f30'}

UNIT = c_unit.Unit(HERE, 'arp_unit.s', ('arp.c',), asm=('hooks.s',), stock_calls=STOCK_CALLS,
                   remix_inc='.set HK_FRAME_TAIL, 0\n.set AR_CLIENT, 12\n')

if __name__ == '__main__':
    c_unit.main(UNIT)
