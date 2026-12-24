"""Shorten the sample renderer and skip tracks with no active parameter smoothing."""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex
U = "frameloops"

MODULE = Module(
    name="frame-loops", key="FRAME LOOPS", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    doc="Reduce ColdFire work during sample playback and on tracks with no active parameter smoothing.",
    evidence=(Evidence(Level.EMULATOR, ref="verify_frame_loops", note="Linked frame loops compared with stock."),),
    linked=(Linked(U, "modules/frame-loops/loops.s", cpu="5475", dram=True),),
    gates=(Gate("tools/verify/verify_frame_loops.py", stage="image"),),
    detours=(
        Detour(0x40007ba4, H("47f940020898"), U, "fl_copy", "voice to stack and alternate stack copy", kind="lea"),
        Detour(0x40007d5a, H("4eb940020898"), U, "fl_copy", "copy voice fields to scratch", kind="jsr"),
        Detour(0x40007dd4, H("4eb940020898"), U, "fl_copy", "copy updated fields back", kind="jsr"),
        Detour(0x4000413a, H("4aab00046728"), U, "fl_count", "count unrestricted chunks"),
        Detour(0x40008770, H("53806cf46024"), U, "fl_stereo", "unpack forward stereo 16-bit samples"),
        Detour(0x4000d654, H("283cff00ff00"), U, "fl_slew", "check the first track for inactive counters"),
        Detour(0x4000d6c6, H("41e800285386"), U, "fl_next", "check subsequent tracks for inactive counters"),
    ),
)
