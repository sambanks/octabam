"""USB RESET FIX -- stock's bus-reset and SET_CONFIGURATION handlers clear the
mass-storage Bulk-IN ring's dTD tokens for slots 4..14 and stop one short, so
a transfer the host had not read when it reset the unit keeps slot 15 ACTIVE.
Eleven sends later the next sender spins on that slot in the USB interrupt
(level 4) for good: the UI, the tasks, the DIN clock and STATIC playback stop
(the unit hangs after a Mac wakes). Both loops' bound goes from 15 to 16.

Found, measured and fixed by xynta (sambanks/octabam#1307); README.md has the
disassembly.
"""
from remix.schema import Category, Evidence, Gate, Kind, Level, Module, Poke

H = bytes.fromhex

MODULE = Module(
    name="usb-reset-fix", key="USB RESET FIX", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="xynta", author_url="https://github.com/xynta",
    evidence=(Evidence(Level.UNIT, unit="MKI", who="xynta", ref="#1307",
        note="the two pokes on their own remix: the forced slot-15 reset 4 times and 6 Mac sleeps with no hang"),),
    doc="Fixes stock's USB bus reset leaving the last mass-storage transfer slot active, which hung the unit when a "
        "computer reset it with a reply unread (a Mac waking from sleep).",
    pokes=(
        Poke(0x4001d70a, H("700fb081"), H("7010b081"),
             "bus reset (0x4001d6b8): clear the Bulk-IN ring's tokens for slots 4..15, not 4..14"),
        Poke(0x4001d960, H("700fb081"), H("7010b081"),
             "SET_CONFIGURATION (0x4001d936): the same loop, the same bound"),
    ),
    gates=(Gate("tools/verify/verify_usb_reset.py", stage="image"),),
)
