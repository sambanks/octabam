"""Keep the screen's soft timers running when a timer's callback cancels itself."""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex

MODULE = Module(
    name="timer-fix", key="TIMER FIX", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_timer_fix.py"),),
    doc="Keep screens and pop-ups redrawing after a tap tempo with FUNC held.",
    linked=(Linked("timer_fix", "modules/timer-fix/timer.s", dram=True),),
    detours=(
        Detour(0x40031972, H("52b9460d1e0c"), "timer_fix", "tf_tick",
               "the soft timers' tick: the due slot leaves the list before its callback runs"),
        Detour(0x400568be, H("4eb940031abc"), "timer_fix", "tf_tap",
               "the tap tempo window's close: forget the freed timer slot", kind="jsr"),
    ),
    gates=(Gate("tools/verify/verify_timer_fix.py", stage="image"),),
)
