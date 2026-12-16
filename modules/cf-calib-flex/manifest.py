"""CF CALIB FLEX -- measurement only, never shipped in a user remix.

CF CALIB's ten kernels (modules/cf-calib/calib.s), timed at the first FLEX renderer call of each frame instead
of at the frame interrupt's end: the same prices while FLEX voices play. Read with tools/hw/cf_calib.py. Set
against CF CALIB's own table, a class that costs more here is paying for what the voices do to the bus.
"""

from remix.schema import Category, Kind, Linked, Module, Evidence, Level, SymbolRef

U = "calibf"

MODULE = Module(
    name="cf-calib-flex",
    key="CF CALIB FLEX",
    kind=Kind.CF_PATCH,
    category=Category.REFERENCE, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="measurement only, never shipped"),),
    doc="CF CALIB's kernels timed inside the FLEX renderer's first call each frame, read over USB "
        "(measurement only).",
    linked=(Linked(U, "modules/cf-calib/calib.s", dram=True),),
    conflicts=(("DLPUMP", "both export DL_DIAG, USB block 3"), ("CF CALIB", "the same unit and DL_DIAG")),
    symbol_refs=(
        SymbolRef(0x4000D0E6, 0x40004BD4, U, "cal_e", "frame interrupt's jsr 0x40004bd4 -> cal_e (arms one kernel)"),
        SymbolRef(0x400D6438, 0x40004008, U, "cal_f", "kind table FLEX renderer -> cal_f (the armed kernel, then on)"),
    ),
)
