"""FILLER -- choose, per pattern, which tracks play FILL.

Stock's trig condition test 0x400a5164(track, step, condition, first)
answers 1 = skip. Its FILL case (condition 1, 0x400a5224) and NOT FILL case
(condition 2, 0x400a523e) read the global FILL byte 0x46107958 first (UP +
PAGE, a latched FILL, ONEHANDFILL: every track) and then the track's own byte
0x46107959[t] (DOWN + PAGE). Both open with the six-byte
`tst.b 0x46107958`, detoured to flr_fill / flr_nfill: a track the playing
pattern's mask leaves out answers as with FILL off (its NOT FILL trigs play),
whatever FILL mode is on; with every mask 0 the answer is stock's.

The mask is chosen in a window: in GRID RECORDING, PAGE held ~1 s (stock's
PAGE-held layer push and pop, 0x4004ffe2 / 0x4004fff4, start and stop a soft
timer; at the time it sets NO_FLIP 0x460d1754, so the release keeps the page,
and opens the window). TRACK 1..8 toggles a track of the shown pattern (MIDI
tracks in MIDI mode), YES or NO closes it. A short PAGE is stock's: the page
changes at the release, as it always did.

The masks are a STORE client (id 13, filler.work, 2 bytes per pattern of
every bank), written at the window's close after an edit, at the bank write
and the project store; no CS1 copy (stock's free range is claimed): the
power-up reads the current bank from the file, as AUDIOMIDIOUT does.
README.md says what is measured and what is not.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module

H = bytes.fromhex

MODULE = Module(
    name="filler", key="FILLER", kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="braikomarko-hub",
    author_url="https://github.com/braikomarko-hub",
    evidence=(Evidence(Level.EMULATOR, ref="verify_filler",
                       note="under the port: FILL / NOT FILL trigs on a left-out track play as with FILL off, "
                            "on the others as stock, for UP + PAGE, DOWN + PAGE and ONEHANDFILL; the long PAGE "
                            "in GRID RECORDING opens the window and keeps the page, a short one pages; TRACK "
                            "toggles, YES / NO close; on a card: filler.work over a save, a reload and a power cycle, "
                            "a refused file, a failed write and a failed backup, the window closed by another"),
              Evidence(Level.UNIT, unit="MKI", who="braikomarko-hub", date="2026-12-16",
                       note="in aCiDwAvE with ONEHANDFILL: FILL on every track as stock; the window (GRID "
                            "RECORDING, PAGE held), only T1 and T5 in, PAGE alone fills those two while the "
                            "others play their NOT FILL trigs; the choice kept over SAVE PROJECT and a reload"),),
    doc="In GRID RECORDING hold PAGE ~1 s: a window of the eight tracks; TRACK 1-8 chooses which play FILL in "
        "this pattern (the others carry on, NOT FILL trigs included). Saved per pattern in filler.work.",
    requires=("STORE",),
    linked=(Linked("flr", "modules/filler/filler.s", cpu="54455", dram=True),),
    detours=(
        Detour(0x400A5224, H("4a3946107958"), "flr", "flr_fill",
               "the trig condition FILL (tst.b of the global FILL byte): the pattern's mask leaves the track "
               "out, or the global / track FILL byte as stock reads them", kind="jmp"),
        Detour(0x400A523E, H("4a3946107958"), "flr", "flr_nfill",
               "the trig condition NOT FILL (tst.b of the global FILL byte): the same test, the other answer",
               kind="jmp"),
        Detour(0x4004FFE2, H("4879400beef0"), "flr", "flr_press",
               "GRID RECORDING, PAGE pressed (pea of the PAGE-held layer): the long press's timer starts",
               kind="jmp"),
        Detour(0x4004FFF4, H("4879400beef0"), "flr", "flr_release",
               "GRID RECORDING, PAGE released (pea of the PAGE-held layer): a long press not yet due stops",
               kind="jmp"),
    ),
    gates=(Gate("tools/verify/verify_filler.py", stage="image", venv=True, project=True),),
)
