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
STOCK_CALLS = {'wcf_chord', 'wcf_amp_hold', 'ch_bank', 'store_part_audio_context', 'store_part_ui_context',
               'sc_part', 'sc_mask', 'store_path', 'store_fopen', 'store_fread', 'store_fwrite', 'store_fclose',
               'store_crc32', 'store_refuse', 'ch_wlive', 'ch_played', 'wc_fmt_chrd',
               # CHORDS FACTORY's engine and rows
               'ch_shape', 'ch_snap', 'ch_toggle', 'ch_identify', 'ch_slot_clear', 'ch_sc_detents',
               'ch_host_row', 'ch_row_draw', 'ch_cell', 'ch_chord_label',
               '0x4004fc8e', '0x4004fd3e', '0x40059d7e', '0x4006d75a', 'ch_km_closed', '0x40056886', '0x4003679c', '0x40036794',
               '0x40031494', '0x4003146c', '0x40012bd8', '0x40012254', '0x40016388', r'\fn'}  # (hooks.s AR_EV1, AR_EV2)

UNIT = c_unit.Unit(HERE, 'arp_unit.s', ('arp.c', 'file.c', 'page.c'), asm=('hooks.s',), stock_calls=STOCK_CALLS,
                   remix_inc='.set AR_CLIENT, 17\n')

if __name__ == '__main__':
    c_unit.main(UNIT)
