"""PICKUP WINDOW -- Live non-destructive Pickup loop divider (Encoder C: DIV)
and loop-window start scanner (Encoder D: SHFT) on Pickup's SRC page.

Repurposes Pickup's unused Master/Slave LEN knob (Encoder C) into an 18-step
musical + granular loop-window divider (1/1, 3/4, 2/3, 5/8, 1/2, 3/8, 1/3, 1/4,
3/16, 1/5, 1/6, 1/8, 1/12, 1/16, 1/32, 1/64, 1/128) with native [FUNC]+turn
snapping across even power-of-2 divisions (1/1..1/128), and unlocks empty
Encoder D as SHFT (0..127) to slide the active window smoothly across the
recorded buffer (P-Lock, Scene, and LFO compatible; automatically bypasses
during overdub so recording stays safe).
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, Poke, SymbolRef

H = bytes.fromhex

MODULE = Module(
    name="pickup-window",
    key="PICKUP WINDOW",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="8thmyth",
    author_url="https://github.com/8thmyth",
    evidence=(
        Evidence(Level.EMULATOR, ref="verify_pickup_window",
                 note="18-step DIV + [FUNC]+DIV even snap + SHFT 0..127 + 1/1 restore + overdub bypass verified in ot_emu"),
        Evidence(Level.UNIT_MEASURED, ref="MKI hardware", unit="MKI", who="8thmyth", date="2026-12-17",
                 note="Verified on Octatrack MKI: 18-step DIV, [FUNC]+DIV even snap, centered labels, SHFT 0..127 scan, 1/1 restore"),
    ),
    doc="Repurposes Pickup SRC Encoder C as DIV (18-step 1/1..1/128 live loop divider with [FUNC] even snap) and unlocks Encoder D as SHFT (0..127 window scanner).",
    linked=(Linked("pw", "modules/pickup-window/pw.s", dram=True),),
    pokes=(
        # Param 2 (Encoder C): "LEN" -> "DIV", keep default 1 (1/1, saved-project compatible), count 5 -> 18, widget -> 0 (plain dial)
        Poke(0x400d3686, H("4c454e000000"), H("444956000000"), "Pickup SRC param 2 name: LEN -> DIV"),
        Poke(0x400d3706, H("00000005"), H("00000012"), "Pickup SRC param 2 count: 5 -> 18 (0..17)"),
        Poke(0x400d3766, H("40047254"), H("00000000"), "Pickup SRC param 2 widget: 5-tick -> plain dial"),
        # Param 3 (Encoder D): "RATE" -> "SHFT", default 127 -> 0, fmtA -> 0 (%d), enable nibble 0 -> 1
        Poke(0x400d368c, H("524154450000"), H("534846540000"), "Pickup SRC param 3 name: RATE -> SHFT"),
        Poke(0x400d36c5, H("7f"), H("00"), "Pickup SRC param 3 default: 127 -> 0"),
        Poke(0x400d373a, H("4003c7a0"), H("00000000"), "Pickup SRC param 3 formatter: signed -> plain 0..127"),
        Poke(0x400d37f4, H("01"), H("11"), "Pickup SRC param 3 enable nibble: 0 -> 1"),
    ),
    symbol_refs=(
        SymbolRef(0x400d3736, 0x4003b1d4, "pw", "pw_div_fmt", "Pickup SRC param 2 formatter -> pw_div_fmt"),
        SymbolRef(0x400d3796, 0x00000000, "pw", "pw_div_func_snap", "Pickup SRC param 2 [FUNC]+turn snap -> pw_div_func_snap"),
    ),
    detours=(
        Detour(0x400040d6, H("73ae001b662473ee00060c417f006c1a"), "pw", "pw_rate_skip",
               "increment builder 0x40004008: skip RATE scaling on Pickup so SHFT=0 plays at 1.0x", pad_to=16),
        Detour(0x40006378, H("75a800047004b0826c027404"), "pw", "pw_len_skip",
               "Pickup arm 0x40005ff0: keep fixed 1x length multiplier instead of reading DIV", pad_to=12),
        Detour(0x40007ed8, H("223980004f184a2a0018661e"), "pw", "pw_window",
               "voice renderer 0x40007960: dynamic DIV/SHFT loop windowing & 1/1 restore on Pickup (bypassed on overdub)", pad_to=12),
    ),
    gates=(Gate("tools/verify/verify_pickup_window.py", venv=True, stage="image"),),
)
