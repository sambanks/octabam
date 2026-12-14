"""ONEHANDFILL -- PAGE alone holds FILL, as UP + PAGE does, where stock's PAGE alone does nothing.

Stock's PAGE handler 0x4004ffc4 (key, pressed) reads UP held (0x46c7ddb6)
into d2 and DOWN held (0x46c7dbee) into d4 at 0x40050002 / 0x40050008, and
with either set it is the FILL key:

  UP + PAGE          FILL on (0x400a53fc), 0x460d1a8c = 1; PAGE's release
                     turns it off (0x400a5408): momentary
  DOWN + PAGE        0x400a5460: FILL from the next cycle (now, when stopped)
  UP + DOWN + PAGE   FILL on with 0x460d1a8c = 0: latched until UP + PAGE
  neither            the trig mode's PAGE (0x4004fd74), or GRID RECORDING's
                     page change (0x40048890) when 0x460d1736 is set

In the trig modes TRACKS (0) and QUICK MUTE (4) the PAGE that 0x4004fd74
runs does nothing (0x4004ffba, its return); in CHROMATIC (1) it is the
chromatic keyboard's page step, which this module gives up. In those three,
with GRID RECORDING off and no FUNC, UP or DOWN held, the detour at 0x40050002 reads UP as held for the
press and for that press's release, so stock's own UP + PAGE path runs.
FUNC + PAGE never reaches 0x4004ffc4 (FUNC's key layer takes it), and
TRACK + PAGE is SEQ's (its detour at the entry, ahead of this one); the check
on FUNC is a guard only. README.md says what is measured.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex

MODULE = Module(
    name="onehandfill", key="ONEHANDFILL", kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="24piccolidemoni",
    author_url="https://github.com/24piccolidemoni",
    evidence=(Evidence(Level.EMULATOR, ref="verify_onehandfill",
                       note="under the port: PAGE alone holds FILL in TRACKS, CHROMATIC and QUICK MUTE and releases it; "
                            "UP / DOWN / UP + DOWN + PAGE, GRID RECORDING, FUNC + PAGE and the trig modes "
                            "whose PAGE pages are stock's"),),
    doc="PAGE alone holds FILL while pressed (as UP + PAGE), in the TRACKS, CHROMATIC and QUICK MUTE trig modes "
        "outside GRID RECORDING; every other PAGE gesture is stock's.",
    linked=(Linked("ohf", "modules/onehandfill/ohf.s", cpu="54455", dram=True),),
    detours=(
        Detour(0x40050002, H("243946c7ddb6"), "ohf", "ohf_up",
               "PAGE's read of UP held (move.l 0x46c7ddb6,%d2): PAGE alone, where it does nothing, reads UP "
               "as held, so stock's UP + PAGE (momentary FILL) runs", kind="jmp"),
    ),
    gates=(Gate("tools/verify/verify_onehandfill.py", stage="image", venv=True),),
)
