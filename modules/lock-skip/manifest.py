"""LOCK SKIP -- a trig with no parameter locks leaves out stock's lock restore and apply loops.

Every trig runs two loops in the frame ISR: the restore walks the 32 bits of the track's lock mask and the
apply the 32 bytes of the trig's lock record (docs/firmware/STEP_LOCKS.md section 5). With no lock on this
trig or the last one they read 64 times and write nothing. skip.s checks the mask and the record in a few
instructions and, when there is nothing to do, jumps past each loop with the registers the loop would have
left. A trig with locks runs stock's loops. README.md says what it changes for a musician.
"""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex
U = "lskip"

MODULE = Module(
    name="lock-skip", key="LOCK SKIP", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="trig frames under the port, against stock's loops"),),
    doc="A trig with no parameter locks skips stock's lock loops: less ColdFire time in every frame a note starts.",
    linked=(Linked(U, "modules/lock-skip/skip.s", cpu="5475", dram=True),),
    gates=(Gate("tools/verify/verify_frame_shortcuts.py", venv=True, once=True),),
    detours=(
        Detour(0x4000c52e, H("d1fc40171252"), U, "lskip_rest",
               "the lock restore's second loop: left out when the mask has none of its bits"),
        Detour(0x4000c5a4, H("222f0072eb89"), U, "lskip_apply",
               "the lock apply loop: left out when the trig's record holds no lock"),
    ),
)
