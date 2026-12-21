"""SAMPLE ADVANCE batches the stock 1:1 sample position update."""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

MODULE = Module(
    name="sample-advance", key="SAMPLE ADVANCE", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    doc="Advance sample positions in one operation at a 1:1 ratio.",
    evidence=(Evidence(Level.UNIT_MEASURED, unit="MKII", who="sambanks", ref="verify_sample_advance",
                       note="Eight FLEX voices, timestretch off: 3.1 us less mean interrupt time per frame. Forward and reverse positions compared with stock."),),
    linked=(Linked("advance", "modules/sample-advance/advance.s", cpu="5475", dram=True),),
    gates=(Gate("tools/verify/verify_sample_advance.py", venv=True, once=True),),
    detours=tuple(Detour(addr, bytes.fromhex("282e00146014"), "advance", symbol,
                         "advance a 1:1 chunk", kind="jmp")
                  for addr, symbol in ((0x4000888a, "advance_fwd"), (0x40008e60, "advance_rev"))),
)
