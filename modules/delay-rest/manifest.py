"""DELAY REST -- a track whose stock delay is silent leaves out the delay routine's ring transfers.

Stock's per-frame delay routine (0x400031a0, docs/firmware/COLDFIRE_DELAY.md) reads two taps from each
of the eight tracks' rings by eDMA, waits for them, filters, mixes and writes the ring back, every frame,
whatever the track's FX2. A track whose SEND is shut and whose taps and filter have stayed silent for one
lap of its ring (4 s) rests: no read, no filter, no write; its dry output and its gains run through stock's
own mix loop on a zeroed wet buffer. The frame SEND opens, it runs stock's path again. rest.s has the rule
and the four detours; README.md what it changes for a musician.
"""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex
U = "drest"

MODULE = Module(
    name="delay-rest", key="DELAY REST", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_delay_rest.py",
        note="the complete stock routine over eight tracks, patched against stock, under the port's CPU and eDMA "
             "model"),),
    doc="Tracks whose stock DELAY is silent skip the delay's ring transfers: less ColdFire time every frame.",
    linked=(Linked(U, "modules/delay-rest/rest.s", cpu="5475", dram=True),),
    detours=(
        Detour(0x4000332a, H("203980005f90"), U, "drest_first",
               "the prologue's read of track 0's taps: left out while track 0 rests"),
        Detour(0x400035b2, H("7407b4af00706760"), U, "drest_next",
               "the read of the next track's taps: left out while that track rests", pad_to=8),
        Detour(0x4000362a, H("287980006180"), U, "drest_seam",
               "before the filter: count silent frames, rest, or run stock's path"),
        Detour(0x4000377a, H("4aaf0070670a"), U, "drest_write",
               "the ring write after the mix: left out for a track that rested this frame"),
    ),
    conflicts=(("TAPE ECHO", "it takes the routine at 0x4000361a and writes the ring itself: a ring DELAY REST "
                             "counts as silent can be written behind its back"),),
    gates=(Gate("tools/verify/verify_delay_rest.py", remix_arg=False, venv=True, stage="image"),),
)
