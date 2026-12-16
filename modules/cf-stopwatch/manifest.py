"""CF STOPWATCH -- measurement only, never shipped in a user remix.

One DRAM unit (stopwatch.s) wraps five calls the frame interrupt makes and keeps {count, sum, max} of each
call's duration on DMA timer 3, read over USB as DLPUMP's diagnostic block (tools/hw/cf_stopwatch.py). It
answers where a sounding FLEX voice's frame-interrupt time goes on a unit, which the port does not show.
"""

from remix.schema import Category, Kind, Linked, Module, Evidence, Level, SymbolRef

U = "stopwatch"

MODULE = Module(
    name="cf-stopwatch",
    key="CF STOPWATCH",
    kind=Kind.CF_PATCH,
    category=Category.REFERENCE, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="measurement only, never shipped"),),
    doc="Times five calls of the frame interrupt on the unit, read over USB (measurement only).",
    linked=(Linked(U, "modules/cf-stopwatch/stopwatch.s", dram=True),),
    conflicts=(("DLPUMP", "both export DL_DIAG, USB block 3"),),
    symbol_refs=(
        SymbolRef(0x400D6438, 0x40004008, U, "sw_w0", "kind table FLEX renderer -> sw_w0 (timed)"),
        SymbolRef(0x4000AB0A, 0x4001C9B0, U, "sw_w1", "frame interrupt's jsr 0x4001c9b0 -> sw_w1 (timed)"),
        SymbolRef(0x4000CAE4, 0x400208D4, U, "sw_w2", "frame interrupt's jsr 0x400208d4 -> sw_w2 (timed)"),
        SymbolRef(0x4000D0E0, 0x40004DB8, U, "sw_w3", "frame interrupt's jsr 0x40004db8 -> sw_w3 (timed)"),
        SymbolRef(0x4000D0E6, 0x40004BD4, U, "sw_w4", "frame interrupt's jsr 0x40004bd4 -> sw_w4 (timed)"),
    ),
)
