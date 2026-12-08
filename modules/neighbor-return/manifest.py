"""NEIGHBOR RETURN -- a NEIGHBOR chain plays out of its source track: the
source's level, mute, solo, cue and crossfader govern the chain, and the
NEIGHBOR tracks only lend it their effects.

Stock: the frame builder 0x40004db8 writes each track's gain record (cue,
MAIN, XLV, split) into the mixer page core 0 mixes from ([0x80003c10]),
then its last loop (0x40004e22..0x40004ed6) zeroes the MAIN of every track
whose right-hand neighbour is a NEIGHBOR machine. The chain is heard from
its last track under that track's own record. One jmp detour replaces the
loop with nr_route (route.s), which moves the source's record onto the
chain's last track and silences the rest of the chain's cue and MAIN.
docs/firmware/LEVEL_LAW.md "NEIGHBOR chains at the mixer" has the reading.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex

MODULE = Module(
    name="neighbor-return", key="NEIGHBOR RETURN", kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="Slingdinger", author_url="https://github.com/Slingdinger",
    evidence=(Evidence(Level.EMULATOR, ref="verify_neighbor_return",
                       note="T1 THRU, T2 NEIGHBOR: MAIN follows T1's level and mute, not T2's, under the port"),),
    doc="A NEIGHBOR chain plays out of its source track, under the source's level, mute, solo, cue "
        "and crossfader; the NEIGHBOR tracks add only their effects.",
    linked=(Linked("route", "modules/neighbor-return/route.s", cpu="5475", dram=True),),
    detours=(
        Detour(0x40004E22, H("2239800000e0"), "route", "nr_route",
               "the frame builder's NEIGHBOR loop (move.l 0x800000e0,%d1): replaced by nr_route, "
               "which leaves at the epilogue 0x40004ed8"),
    ),
    gates=(Gate("tools/verify/verify_neighbor_return.py", venv=True, stage="image", project=True),),
)
