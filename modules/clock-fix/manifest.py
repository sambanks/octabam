"""Pause for a lost MIDI clock only when the clock has really stopped."""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

MODULE = Module(
    name="clock-fix", key="CLOCK FIX", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_clock_fix.py"),),
    doc="Keep playing to an external MIDI clock when the unit is very busy.",
    linked=(Linked("clock_fix", "modules/clock-fix/clock.s", dram=True),),
    detours=(
        Detour(0x40056CB6, bytes.fromhex("23c046104cac"), "clock_fix", "clk_tick",
               "the lost-clock count: it runs out only when no clock byte has arrived for 92 ms", kind="jsr"),
    ),
    gates=(Gate("tools/verify/verify_clock_fix.py", stage="image"),),
)
