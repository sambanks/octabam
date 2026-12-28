"""LFO REST -- a track LFO at depth 0 leaves out its waveform and its write to the destination.

The frame builder runs all 24 track LFOs every frame (docs/firmware/LFO.md), whatever their depth. At DEP 0
the write gives the destination its own value back. rest.s keeps the phase advancing and leaves out the
rest of the LFO's frame when nothing later would read what it left out: a live TRIG mode, not RND, and a
destination below CX OSC's private ones. README.md says what it changes for a musician.
"""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Linked, Module, Level

H = bytes.fromhex
U = "lfrest"

MODULE = Module(
    name="lfo-rest", key="LFO REST", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, note="frames under the port, destinations against stock's"),),
    doc="Track LFOs at depth 0 skip their waveform and destination write: less ColdFire time every frame.",
    linked=(Linked(U, "modules/lfo-rest/rest.s", cpu="5475", dram=True),),
    gates=(Gate("tools/verify/verify_frame_shortcuts.py", venv=True, once=True),),
    detours=(
        Detour(0x4000d014, H("22717c008083"), U, "lfo_rest",
               "the LFO's waveform dispatch, after its phase store: an LFO at depth 0 goes to the loop's tail"),
    ),
)
