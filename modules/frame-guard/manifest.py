"""FRAME GUARD -- a frame interrupt that enters 110-190 us late waits until
it is 190 us late, so the DSP skips one frame instead of stalling.

One detour on the frame interrupt's entry 0x4000aad0 (LOAD METER's and BOOT
TRACE's site: beside either, HOOKS owns it and calls fg_in built to return,
before LOAD METER's entry so the demand loader's pump keeps its place after
the wait). guard.s has the measurements and the arithmetic.
"""

from remix.schema import Category, Detour, Poke, Gate, Kind, Linked, Module, Evidence, Level

H = bytes.fromhex


def _hooks_inc(modules, remix):
    """HOOKS's flags (modules/hooks): beside another module on the frame
    interrupt's entry, the routine returns and HOOKS replays the prologue."""
    import os
    from remix import hooks_flags
    inc = hooks_flags.inc("FRAME GUARD", modules)
    llo = os.environ.get("FG_LLO")       # the lower edge in timer counts (132 a us) for a test build; unset: guard.s's 110 us
    lhi2 = os.environ.get("FG_LHI2")     # the second band's edge; unset: guard.s's 330 us
    lhi = os.environ.get("FG_LHI")       # the upper edge, the same way; unset: guard.s's 190 us
    if os.environ.get("FG_HIST"):        # diagnostic: entry lateness, read with REMOTE's PEEK (guard.s, FG_HIST)
        inc += "        .set    FG_HIST, 1\n"
    il = os.environ.get("FG_ILOCK")      # diagnostic: a file of line addresses to lock in the I-cache
    if il:
        adr = [int(t, 16) for t in open(il).read().split()]
        inc += f"        .set    FG_ILOCK, 1\n        .set    IL_N, {len(adr)}\n        .macro  IL_LIST\n"
        inc += "".join(f"        .long   0x{a:08x}\n" for a in adr) + "        .endm\n"
    return (inc + (f"        .set    FG_LLO, {int(llo, 0)}\n" if llo else "")
            + (f"        .set    FG_LHI, {int(lhi, 0)}\n" if lhi else "")
            + (f"        .set    FG_LHI2, {int(lhi2, 0)}\n" if lhi2 else ""))


MODULE = Module(
    name="frame-guard", key="FRAME GUARD", kind=Kind.CF_PATCH,
    category=Category.FIXES, author="sambanks", author_url="https://github.com/sambanks",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="sambanks", date="2026-11-12",
        note="octabam with a 20-channel USB capture open: 16 first STARTs and 96 program changes without a stall "
             "(1 in 8 and 1 in 27 without it); as test code inside LOAD METER's entry"),),
    doc="A late frame interrupt waits out the window in which the DSP's frame exchange stalls at START "
        "and at a program change.",
    linked=(Linked("frameguard", "modules/frame-guard/guard.s", cpu="5475", dram=True, include=_hooks_inc),),
    detours=(
        Detour(0x4000AAD0, H("4fefff0448d77fff"), "frameguard", "fg_in",
               "the frame interrupt's entry: its prologue replayed, then the wait when it entered late", pad_to=8),
    ),
    pokes=((Poke(0x40000598, H("a40ce000"), H("a40ce800"), "the task switcher's CACR: + IHLCK (FG_ILOCK diagnostic)"),)
           if __import__("os").environ.get("FG_ILOCK") else ()),
    gates=(Gate("tools/verify/verify_frame_guard.py", remix_arg=False, venv=True),),
)
