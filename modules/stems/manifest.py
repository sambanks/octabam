"""STEM REC -- tracks to the card while the sequencer plays, streamed.

UP + REC opens STEMS (toggle), drawn as SYSTEM > PERSONALIZE; REC alone
stays stock. In STEMS, YES on STEM REC arms a recording, or starts one if
the sequencer is running; again, it stops it, and so does the sequencer
stopping or 60 minutes. On the main page a second YES within 0.5 s does
what STEM REC's YES does when no take runs (stock's ARM ALL still runs on
both). T1 to T8, MAIN, CUE and the pairs AB and CD turn sources on and off
(T1 alone at boot; locked during a take); a pair's STEREO (on at boot)
records it as one stereo file, or each of its inputs that's on as a mono
one (LEFT and RIGHT pick a checkbox on a pair's row); 24 BIT (on at boot)
records 24-bit files. Each take is a folder and each source a file in it,
<set>/AUDIO/!STEMS/YYMMDD-HHMM/YYMMDD-HHMM-<name>.wav: the tracks after the fader,
MAIN and CUE as mixed, the inputs raw; a second take in one minute is
YYMMDD-HHMM-2, and so on. stems_peak keeps the take's largest ring fill, for the
menu's PEAK row. Design:
git show 4d2d6456:docs/superpowers/specs/2026-09-22-stem-rec-streaming-design.md; the menu,
git show 4d2d6456:docs/superpowers/specs/2026-09-28-stem-rec-menu-design.md.
Every stock fact the unit uses: docs/firmware/STEM_REC.md.

HOW, in one breath: a detour at the per-frame routine's only call site
(0x40004b12) mirrors core 0's MAIN gains every frame and, while a take
runs, packs each source into its file's own ring in the 8 MiB ring region,
through the uncached alias, as the file's bytes: each track's read-back
block times its gain (its share of MAIN), MAIN and CUE as mixed, the
inputs raw; an RTOS task of the module's own streams each ring's whole
sectors to the card while the take runs, straight from the ring (zero
copy), through the file layer's raw sector routines (never the buffered
API or its shared staging buffer), then rewrites each file's header and
sets its length; the ring and the task's stack are DramRegions at the
free top of the platform reserve, so the module costs no sample memory
beyond what any DRAM remix already gives up. A third region, `stems_buf`,
holds fourteen 512-byte sector-0 copies (the header's fix).

Placement: UP + REC (detour on the REC press handler) opens STEMS as its
own WCREATE window (tuner-shaped), not a MAIN MENU row — stock PROJECT
and root stay stock so BRAIN can own the fifth root slot. Selection,
labels and values live on stems_list / stems_rows; the window draws them
itself, with MAIN MENU's and PERSONALIZE's calls (MAINMENU.md section 5).

On hardware: STEMS1 to STEMS3 on Yves's MKII (docs/firmware/STEM_REC.md
section 17) used the earlier root placement; the chord is port-gated.
"""

import pathlib

from remix.schema import Category, Detour, DramRegion, Gate, Kind, Linked, Module, Evidence, Level

# The per-frame routine's only call site, inside the audio interrupt at
# IPL 5: `jsr %pc@(0x400031a0)` then `move.w #0x2700,%sr` (cfprobe's site).
# The hook performs both, so a jsr + nop replaces them.
FRAME_SITE = 0x40004B12
FRAME_STOCK = bytes.fromhex("4ebae68c" "46fc2700")

# The stock PIO write routine (0x40014c48), right after its wait for DRQ:
# `movea.l 0x46c8c594,%a0`, the first sector's data. The stub streams the
# sector after advancing the handler's pointer and count, not before
# (docs/firmware/STEM_REC.md 11.7), and returns through stock's epilogue.
ATA_FIRST_SITE = 0x40014CFE
ATA_FIRST_STOCK = bytes.fromhex("207946c8c594")

# REC press handler (keymaps code 0x29, PANEL.md): `tst.l 8(sp); beq.w`.
# UP held opens STEMS instead; REC alone falls through to stock.
REC_SITE = 0x40048774
REC_STOCK = bytes.fromhex("4aaf0008" "670000c0")

# The UI task's loop, after its queue_receive returns: `movea.l %d0,%a0;
# addq.l #4,%sp; mvs.b (%a0),%d0`, no PC-relative operand. The stub replays
# them and redraws STEMS when its labels changed since the last draw (note 2
# of 26 Oct 2026). TUNER and SCOPE claim the loop's head, 0x40056c72.
UI_RECV_SITE = 0x40056C7C
UI_RECV_STOCK = bytes.fromhex("2040588f7110")

# The main page's YES handler (both keymaps send 0x31 here, on press and
# release; MAINMENU.md 6): `move.l 4(sp),d1; move.l 8(sp),d0`. The stub
# replays both and calls the rest as a subroutine; a second press within
# 0.5 s, with STEM REC idle, arms it (note 4 of 26 Oct 2026).
YES_SITE = 0x4005E4C8
YES_STOCK = bytes.fromhex("222f0004" "202f0008")

# Core 0's gain table (X:0x6c00, 258 words, 3 bytes each, little-endian)
# from the USER'S stock slice at build time: the OS reuses the RAM the
# image holds it in after the DSP upload (docs/firmware/STEM_REC.md 18.4),
# and the repository carries no Elektron byte.
STOCK_SLICE = pathlib.Path(__file__).resolve().parents[2] / "out/raw/section_3_MAIN_OS.bin"
GTAB_OFF, GTAB_LEN = 0x400EA18A - 0x40000400, 258 * 3
RECLAIMED_DELAY_RING = 0x47502C10


def gtab_inc(modules, remix):
    """remix.inc for stems.s: the label stems_gtab and the table's bytes."""
    return ("| remix.inc -- STEM REC's copy of core 0's gain table\n"
            "        .global stems_gtab\n"
            "stems_gtab:\n"
            f"        .incbin \"{STOCK_SLICE}\", {GTAB_OFF:#x}, {GTAB_LEN}\n")


def select_stems(keys):
    """When DELAY RING RECLAIM is in the remix, place the 8 MiB stems_ring in
    tracks 0..6's reclaimed ColdFire delay-ring SDRAM (0x47502c10..0x47e6eb10)
    and drop the 1,366-page arena DramRegion. When absent, change nothing."""
    if "DELAY RING RECLAIM" not in keys:
        return {}
    return {
        "linked": (Linked("stems", "modules/stems/stems.s", dram=True, include=gtab_inc,
                          defsyms=(("stems_ring", RECLAIMED_DELAY_RING),)),),
        "dram_regions": (DramRegion("stems_stack", 0x2000),
                         DramRegion("stems_buf", 14 * 512, align=512)),
    }


MODULE = Module(
    name="stems",
    key="STEM REC",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES, author="yvesrosius", author_url="https://github.com/yvesrosius",
    evidence=(Evidence(Level.UNIT, unit="MKII", who="Yves", date="2026-09-30",
        note="STEMS1 (30 Sep 2026), T1-T8 for about two minutes; STEMS3 (6 Oct 2026), T1-T8 after the fader, MAIN "
             "and AB at 16 and 24 bits"),
              Evidence(Level.UNIT, unit="MKII", who="Yves", date="2026-12-02",
        note="the author's report to Sam: stable on his MKII after his ColdFire changes, including a long jam "
             "recorded with STEM REC; the image and build were not stated"),),
    doc="Multitrack recording to the card: each track (after its fader), MAIN, CUE and the "
        "inputs as separate WAV files, 16 or 24 bits, up to 60 minutes. UP + REC opens STEMS.",
    linked=(Linked("stems", "modules/stems/stems.s", dram=True, include=gtab_inc),),
    select=select_stems,
    detours=(Detour(FRAME_SITE, FRAME_STOCK, "stems", "stems_frame_hook",
                    "per-frame tap: the enabled tracks into the ring, then the stock routine",
                    kind="jsr", pad_to=8),
             Detour(ATA_FIRST_SITE, ATA_FIRST_STOCK, "stems", "stems_ata_first",
                    "the PIO write's first sector, pointer and count advanced first",
                    kind="jmp"),
             Detour(REC_SITE, REC_STOCK, "stems", "stems_rec_key",
                    "REC press: UP held toggles STEMS; else stock grid recording",
                    kind="jmp", pad_to=8),
             Detour(UI_RECV_SITE, UI_RECV_STOCK, "stems", "stems_ui_tick",
                    "the UI task's next message: redraw STEMS when its labels moved",
                    kind="jmp"),
             Detour(YES_SITE, YES_STOCK, "stems", "stems_yes_key",
                    "the main page's YES: a double tap arms STEM REC, stock arms as before",
                    kind="jmp", pad_to=8),),
    requires=("MEMORY",),
    dram_regions=(DramRegion("stems_ring", 0x800000),
                  DramRegion("stems_stack", 0x2000),
                  DramRegion("stems_buf", 14 * 512, align=512),),
    # verify_stems builds its own stems image and its fixture cards (from the
    # project template STEMS_TEMPLATE names, default out/projects/Ultimate FX
    # 1.5.3; it SKIPs the port runs by name without one) and runs the takes
    # under the port. The card reader's round trip is remix-independent:
    # every take is read back through it. verify_stems_menu boots the image
    # twice (MKII, MKI) under `ot_emu --interactive` and presses UP+REC /
    # the STEMS keys; it SKIPs by name without the port or the template.
    gates=(Gate("tools/verify/verify_card_reader.py", remix_arg=False, venv=True),
           Gate("tools/verify/verify_stems.py", venv=True, project=True),
           Gate("tools/verify/verify_stems_menu.py", venv=True, project=True)),
)
