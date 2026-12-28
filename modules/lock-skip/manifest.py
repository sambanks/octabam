"""LOCK SKIP -- a trig's lock restore and apply visit only the parameters that are locked.

Every trig runs two loops in the frame ISR: the restore walks the 32 bits of the track's lock mask and the
apply the 32 bytes of the trig's lock record (docs/firmware/STEP_LOCKS.md section 5), locked or not. skip.s
makes the same writes from the mask's set bits and the record's bytes that are not 0xff. README.md says what
it changes for a musician.
"""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex
U = "lskip"

MODULE = Module(
    name="lock-skip", key="LOCK SKIP", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="trig frames under the port, against stock's loops"),),
    doc="A trig handles only the parameters it locks: less ColdFire time in every frame a note starts.",
    linked=(Linked(U, "modules/lock-skip/skip.s", cpu="5475", dram=True),),
    gates=(Gate("tools/verify/verify_frame_shortcuts.py", venv=True, once=True),),
    detours=(
        Detour(0x4000c436, H("263c000018b2"), U, "lskip_rest",
               "the lock restore: from one set bit of the mask to the next"),
        Detour(0x4000c5a4, H("222f0072eb89"), U, "lskip_apply",
               "the lock apply: only the record's locks"),
    ),
)
