"""REC CROSS-TRACK FIX -- 0x40005f54(rec) reads recorder `rec` instead of UI_TRACK (0x100b14cc).

Stock OS 1.40C's active-recorder frame query 0x40005f54(uint32_t rec) loads its
recorder argument `rec` (0..7, for pool slots 128..135) from 16(%sp) into %a1 at
0x40005f5c and uses %a1 at 0x40005fb6 and 0x40005fca, but at 0x40005f66
(`mvz.b 0x100b14cc,%d1`) mistakenly indexes the recorder state array 0x80004f1c
and bank bitmask 0x80004f18 by UI_TRACK (0x100b14cc, the track currently selected
on the panel) instead of `rec`.

Whenever one track records a fresh take into R1..R8 (prev_len == 0) while a
different track is selected on the panel (UI_TRACK != rec), 0x40005f54(rec)
reads an idle recorder slot and returns 0 available frames: the page-aware
FLEX pool reader 0x4009499c (used by SAVE THIS RECORDING, Audio Editor preview
and peak rendering, and custom pool readers such as GRANULAR) and the Audio
Editor's live buffer bounds helpers (0x4006e3f2, 0x4008e434, 0x4008e51e,
0x400959c6) all see an empty buffer as soon as the musician selects another
track.

Replacing the 6-byte `mvz.b 0x100b14cc,%d1` at 0x40005f66 with
`move.l %a1,%d1 ; moveq #7,%d0 ; and.l %d0,%d1` (%d0 is immediately overwritten
by `move.l 0x80004f18,%d0` at 0x40005f6c) indexes the active recorder state by
`rec & 7` in place, costing zero ROM cave, DRAM, or DSP words.
"""
from remix.schema import Category, Evidence, Gate, Kind, Level, Module, Poke

H = bytes.fromhex

MODULE = Module(
    name="rec-crosstrack-fix",
    key="REC CROSS-TRACK FIX",
    kind=Kind.CF_PATCH,
    category=Category.FIXES,
    author="TWildberger",
    author_url="https://github.com/TWildberger",
    evidence=(
        Evidence(
            Level.EMULATOR,
            ref="tools/verify/verify_rec_crosstrack_fix.py",
            note=(
                "64-pair (rec 0..7 x UI_TRACK 0..7) Unicorn active-recorder matrix across both "
                "ping-pong recorder banks and Pass-1/overdub states, plus live DSP Pass-1 R1 "
                "recording and cross-track 0x4009499c pool-read audio verification across T1..T8 under the port."
            ),
        ),
    ),
    doc=(
        "Fixes cross-track pool reads, SAVE THIS RECORDING, GRANULAR live-buffer playback, and "
        "Audio Editor inspection of an actively recording R1-R8 buffer when another track is selected."
    ),
    pokes=(
        Poke(
            0x40005F66,
            H("73b9100b14cc"),
            H("22097007c280"),
            "0x40005f54(rec): index 0x80004f18/0x80004f1c by rec (%a1 & 7) instead of UI_TRACK (0x100b14cc)",
        ),
    ),
    gates=(Gate("tools/verify/verify_rec_crosstrack_fix.py", stage="image", venv=True),),
)
