"""PART SRAM -- the frame interrupt's per-track recorder call reads the current Part from on-chip SRAM
instead of CS1.

Stock 0x400068e4 runs twice a track, 16 times a frame, from the frame interrupt (0x4000d2a0..).
Its first load is the current Part, `mvz.b 0x100b14cf,%d0`: a CS1 read, slow. Stock keeps the
same byte at 0x80000003 in SRAM and stores the two together: 0x40062142/48, 0x400621e2/e8 and
0x40087ea6/ac store one register to SRAM and then to CS1, and boot (0x4001fb3c) and the reset
(0x40025ada) copy CS1 0x100b14cc..e1 to SRAM 0x80000000 as one block. One poke changes the
operand: the same instruction, the same flags, one CS1 read fewer per call. README.md has the
writers and the one case where the two can differ.
"""
from remix.schema import Category, Evidence, Gate, Kind, Level, Module, Poke

H = bytes.fromhex

MODULE = Module(
    name="part-sram", key="PART SRAM", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_part_sram.py",
        note="every stock store to either copy of the Part byte, read from the image; the port boots the remix"),),
    doc="The frame interrupt's 16 per-track recorder calls read the current Part from SRAM, not CS1: less "
        "ColdFire time every frame.",
    pokes=(
        Poke(0x400068f0, H("71b9100b14cf"), H("71b980000003"),
             "0x400068e4's Part load: mvz.b 0x100b14cf (CS1) becomes mvz.b 0x80000003 (SRAM)"),
    ),
    gates=(Gate("tools/verify/verify_part_sram.py", remix_arg=False, stage="image"),),
)
