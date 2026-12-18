#!/usr/bin/env python3
"""Build the ColdFire unit `pickup_xfade_unit.s` from pickup_xfade.c + hooks.s,
or --check that the checked-in copy is current, or --dry to compile only.

Needs m68k-elf-gcc. Reads no firmware.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools/build"))
import c_unit  # noqa: E402

SOURCES = ("pickup_xfade.c",)
STOCK_CALLS = {
    "0x40005e48",
    "0x400069d2",
    "0x40006f96",
    "0x40006fb0",
    "0x400070e0",
    "0x400078cc",
    "0x40007920",
    "0x40007954",
}

UNIT = c_unit.Unit(
    HERE,
    "pickup_xfade_unit.s",
    SOURCES,
    asm=("hooks.s",),
    stock_calls=STOCK_CALLS,
    defsyms=(("ARENA_BASE", 0x40A955E0),),
)

if __name__ == "__main__":
    c_unit.main(UNIT)
