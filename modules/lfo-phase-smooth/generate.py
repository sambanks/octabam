#!/usr/bin/env python3
"""Build the ColdFire unit `lfo_phase_smooth_unit.s` from page.c, unit.s and
hooks.s, or --check that the checked-in copy is current, or --dry to compile
only. The page and the file are C; the engines' four hooks stay assembly.

Needs m68k-elf-gcc. Reads no firmware.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools/build"))
import c_unit  # noqa: E402  (tools/build/c_unit.py: compile, checks, --check / --dry)

# Stock targets the unit may reach besides its own labels: STORE's file calls
# and page.c's window, layer, drawing and file-copy calls (its enum; GCC
# prints those in decimal, the scan reads both), and the four addresses
# unit.s's hooks return to.
STOCK_CALLS = {'store_path', 'store_fopen', 'store_fread', 'store_fwrite', 'store_fclose', 'store_crc32',
               'store_refuse',
               'pg_lk_step', 'pg_lk_value', 'pg_lk_shown',    # PAGES' locks: hooks.s reaches them only with LP_LOCKS
               '0x4005829c', '0x40055db4', '0x40031494', '0x4003146c', '0x40035624', '0x40012bd8',
               '0x40012f30', '0x40012254', '0x40016388',
               '0x4000d024', '0x4000d05a', '0x40003f60', '0x40003fac'}

UNIT = c_unit.Unit(HERE, 'lfo_phase_smooth_unit.s', ('page.c',), asm=('unit.s', 'hooks.s'), stock_calls=STOCK_CALLS,
                   remix_inc='.set LP_CLIENT, 12\n.set LP_LOCKS, 0\n')   # the build's remix.inc: its number in STORE's refusal registry, no locks

if __name__ == '__main__':
    c_unit.main(UNIT)
