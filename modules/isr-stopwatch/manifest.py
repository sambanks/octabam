"""ISR STOPWATCH -- measurement only, never in a user remix: the frame interrupt's time, split at 31 sites (gen.py).

gen.py writes stopwatch.s and, after the build, points the interrupt's existing jmp/jsr sites at the stubs.
"""
from remix.schema import Category, Detour, Evidence, Kind, Level, Linked, Module

H = bytes.fromhex
U = "isrsw"
SITES = {4: (0x4000AF6C, "42b946c7fa80"), 5: (0x4000B1CA, "123946c7ff40"), 6: (0x4000B1DC, "71b980006904"),
         8: (0x4000B472, "41f9800049d8"), 15: (0x4000C87C, "41f946104d26"), 22: (0x4000D0EA, "203980004800"),
         24: (0x4000D3F6, "4bf98000014c"), 25: (0x4000D440, "4fef001070ff"), 27: (0x4000D52E, "1012780fc084"),
         28: (0x4000D562, "43f9800000f0"), 29: (0x4000D94E, "4ab946104d08")}

MODULE = Module(
    name="isr-stopwatch", key="ISR STOPWATCH", kind=Kind.CF_PATCH,
    category=Category.REFERENCE, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="measurement only, never shipped"),),
    doc="Times 31 parts of the frame interrupt on the unit, read with REMOTE's PEEK (measurement only).",
    linked=(Linked(U, "modules/isr-stopwatch/stopwatch.s", cpu="5475", dram=True),),
    detours=tuple(Detour(a, H(h), U, f"is_p{k}", f"timestamp {k}") for k, (a, h) in SITES.items()),
)
