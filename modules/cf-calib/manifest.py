"""CF CALIB -- measurement only, never shipped in a user remix.

One DRAM unit (calib.s) runs one of ten small kernels in every frame interrupt and keeps the sum and the
minimum of each kernel's time on DMA timer 3, read over USB as DLPUMP's diagnostic block
(tools/hw/cf_calib.py). Each kernel is 32 operations of one memory or instruction class: register adds,
taken branches, cache hits, cache misses, copyback stores, uncached loads and stores, on-chip SRAM. The
port charges one step per instruction, so the unit's time per kernel against the port's is the unit's
price of that class, the calibration a port cost model needs.
"""

from remix.schema import Category, Kind, Linked, Module, Evidence, Level, SymbolRef

U = "calib"

MODULE = Module(
    name="cf-calib",
    key="CF CALIB",
    kind=Kind.CF_PATCH,
    category=Category.REFERENCE, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="measurement only, never shipped"),),
    doc="Times ten ColdFire kernels (ALU, branch, cache hit/miss, uncached, SRAM) on the unit, read over USB "
        "(measurement only).",
    linked=(Linked(U, "modules/cf-calib/calib.s", dram=True),),
    conflicts=(("DLPUMP", "both export DL_DIAG, USB block 3"),),
    symbol_refs=(
        SymbolRef(0x4000D0E6, 0x40004BD4, U, "cal_w", "frame interrupt's jsr 0x40004bd4 -> cal_w (one kernel, then on)"),
    ),
)
