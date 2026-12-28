"""Publish the audio pattern switch after the bank and Part are ready."""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, Poke

H = bytes.fromhex


def flags(site, old, new, reason):
    # Replace one six-byte absolute move with its register form, preserving
    # every branch target in the track loop.
    return Poke(site, H(old + "46c7fa80"), H(new + "4e714e71"), reason)


MODULE = Module(
    name="part-switch-fix", key="PART SWITCH FIX", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.EMULATOR, ref="tools/verify/verify_part_switch_fix.py"),),
    doc="Keep audio trigs playing when a pattern change selects a different Part.",
    linked=(Linked("part_switch_fix", "modules/part-switch-fix/publish.s", dram=True),),
    pokes=(
        flags(0x400a45aa, "23c4", "2244", "begin the audio change in a1"),
        flags(0x400a45ba, "2039", "2009", "read a1 for the silence option"),
        flags(0x400a45c4, "23c0", "2240", "keep the silence option in a1"),
        flags(0x400a460e, "2039", "2009", "read a1 for a track override"),
        flags(0x400a4618, "23c1", "2241", "include the track override in a1"),
        flags(0x400a462e, "2239", "2209", "read a1 for a track following the project"),
        flags(0x400a463a, "23c0", "2240", "include the project default in a1"),
    ),
    detours=(Detour(0x400a468c, H("13c046c7ff62"), "part_switch_fix", "psf_publish",
                    "write the Part byte before publishing the audio change flags"),),
    gates=(Gate("tools/verify/verify_part_switch_fix.py", stage="image"),),
)
