| FRAME GUARD -- a frame interrupt that enters late waits out the window in
| which the DSP's frame exchange stalls.
|
| The frame interrupt (vector 0x41, handler 0x4000aad0) is raised by the DSP
| once a frame (362.8 us) and starts the transfer chain that sends the DSP
| its next frame. A long frame interrupt (475-585 us at START and at a
| program change, every image measured) makes the next one enter late.
| Measured on Sam's MKII, 12 Nov 2026, 33 logged first STARTs (octabam,
| USB capture open and closed): entered up to 149 us late, one back-to-back
| frame interrupt follows and the unit runs on (8); entered 155 us or more
| late, the DSP skips one frame and the unit runs on (23); the two that
| stalled entered 149 and 155 us late, were followed by two back-to-back
| frame interrupts, the second before its grid time, and then by none (the
| sequencer holds step 1 until a power-cycle). With the guard: 32 first
| STARTs and 192 program changes without a stall (20-channel USB capture),
| every guarded entry followed by the one skipped frame. README.md has the
| table and what the guard does not cover.
|
| fg_late is this entry's lateness against the DSP's frame grid: the
| previous lateness plus the interval between entries less a frame (TGRID,
| 0.5 us over the nominal so an error decays), floored at 0 and taken modulo
| a frame. An entry between LLO and LHI late waits until it is LHI late;
| one between LHI and LHI2 waits until it is LHI2 late. LHI2 is 330 us: a START frame of
| 570-615 us (octabam-verbs with OCTA303 or CX OSC) puts the next entry 210-250 us late,
| and an entry left there stopped the exchange four frames later (FG_LHI2 overrides it).
| LLO is 110 us. A build may define FG_LLO, in timer counts (132 a us), to move it: a lower edge
| waits on entries that would have run on, and each wait is a click; a higher one lets through an
| entry that stalls (an MKII's was 135.6 us late). See the README, "The lower edge".
| After a skipped frame the interval is two frames less the lateness, so the
| sum comes to one frame less TGRID's 0.5 us: lateness within 20 us of a
| whole frame is taken as that frame (TNEAR). Until 13 Nov 2026 the modulo
| was at TGRID exactly, the sum stayed 362.7 us and decayed 0.5 us a frame
| into the window 0.12 s later, and about 150 on-time entries in a row
| waited up to 80 us each; a stall was logged inside that run of waits
| (program-change bursts, Sam's MKII, 13 Nov 2026).
| Interrupts are masked at level 5 here, as in the rest of the handler.
| SPDX-License-Identifier: MIT

        .equ    DTCN3,  0xfc07c00c              | DMA timer 3's count, 132 MHz
        .equ    BODY,   0x4000aad8              | the handler after its displaced prologue
        .equ    TGRID,  47960                   | a frame + 0.5 us
        .equ    TNEAR,  TGRID-2640              | a frame less 20 us
        .equ    HBASE,  10560                   | FG_HIST: the histogram's first bin, 80 us
        .equ    HMIN,   1320                    | FG_HIST: the ring takes entries 10 us late or more
        .include "remix.inc"                    | HK_FRAME_ENTRY (modules/hooks)
        .ifndef FG_LLO
        .equ    FG_LLO, 14520                   | 110 us
        .endif
        .equ    LLO,    FG_LLO
        .ifndef FG_LHI
        .equ    FG_LHI, 25080                   | 190 us
        .endif
        .equ    LHI,    FG_LHI
        .ifndef FG_LHI2
        .equ    FG_LHI2, 43560                  | 330 us
        .endif
        .equ    LHI2,   FG_LHI2

        .text
        .globl  fg_in
fg_in:
        .if     HK_FRAME_ENTRY == 0             | bridged by HOOKS: it replays the prologue
        lea     %sp@(-252),%sp                  | displaced: lea %sp@(-252),%sp
        movem.l %d0-%d7/%a0-%a6,%sp@            | displaced: moveml %d0-%fp,%sp@
        .endif
        .ifdef  FG_ILOCK                        | diagnostic: lock stock's hot frame code in I-cache ways 0-1, once
        tst.l   fg_il_done
        bne.s   8f
        bsr.w   fg_ilock
8:
        .endif
        move.l  DTCN3,%d0                       | every register is saved
        move.l  %d0,%d1
        sub.l   fg_prev,%d1                     | the interval between entries
        move.l  %d0,fg_prev
        .ifdef  FG_HIST
        move.l  %d1,fg_ivl                      | the interval, for the ring below
        .endif
        cmp.l   #4*TGRID,%d1
        bcc.s   2f                              | the first frame, or a gap: on time
        add.l   fg_late,%d1
        sub.l   #TGRID,%d1
        bpl.s   3f
2:      moveq   #0,%d1
3:      cmp.l   #TNEAR,%d1                      | a whole frame, or within 20 us of one: the DSP
        bcs.s   4f                              | skipped that frame and this entry is on time
        sub.l   #TGRID,%d1
        bpl.s   3b
        moveq   #0,%d1
4:      .ifdef  FG_HIST                         | diagnostic, no change to what the guard does:
        move.l  fg_late,%d3                     | an entry 10 us late or more, and the one after it,
        move.l  %d1,fg_late                     | go into fg_ring as {interval, lateness}; fg_maxlate
        cmp.l   fg_maxlate,%d1                  | and fg_hist[32] (80 us and over, 3.88 us bins) count
        bls.s   9f
        move.l  %d1,fg_maxlate
9:      cmp.l   #HMIN,%d1
        bcc.s   13f
        cmp.l   #HMIN,%d3
        bcs.s   14f
13:     move.l  fg_rn,%d2
        moveq   #63,%d3
        and.l   %d3,%d2
        lea     fg_ring,%a0
        lsl.l   #3,%d2
        add.l   %d2,%a0
        move.l  fg_ivl,%d3
        move.l  %d3,%a0@
        move.l  %d1,%a0@(4)
        addq.l  #1,fg_rn
14:     move.l  %d1,%d2
        sub.l   #HBASE,%d2
        bmi.s   11f
        moveq   #9,%d3
        lsr.l   %d3,%d2
        moveq   #31,%d3
        cmp.l   %d3,%d2
        bls.s   10f
        move.l  %d3,%d2
10:     lea     fg_hist,%a0
        lsl.l   #2,%d2
        add.l   %d2,%a0
        addq.l  #1,%a0@
11:
        .else
        move.l  %d1,fg_late
        .endif
        cmp.l   #LLO,%d1
        bls.s   6f
        move.l  #LHI,%d2
        cmp.l   %d2,%d1
        bcs.s   7f                              | LLO..LHI: wait until LHI late
        move.l  #LHI2,%d2
        cmp.l   %d2,%d1
        bcc.s   6f                              | LHI2 or later: straight through
7:      sub.l   %d1,%d2                         | LHI..LHI2: wait until LHI2 late; d2 = counts to wait
5:      move.l  DTCN3,%d3
        sub.l   %d0,%d3
        cmp.l   %d2,%d3
        bcs.s   5b
        addq.l  #1,fg_waits
        .if     HK_FRAME_ENTRY
6:      rts                                     | HOOKS goes on to the next participant
        .else
6:      jmp     BODY
        .endif

        .ifdef  FG_ILOCK
| ---- diagnostic (FG_ILOCK): invalidate the I-cache, INTOUCH a list of stock's hottest frame-interrupt lines
| (at most two a set, first one of each set then the second), then set CACR IHLCK so ways 0-1 keep them. The
| task switcher's CACR write (0x40000596) carries IHLCK too (the manifest's poke). A line-F or illegal-opcode
| trap on INTOUCH sets fg_il_bad and steps over it. Runs once, at the first frame interrupt, at IPL 7.
        .globl  fg_il_done, fg_il_bad
fg_ilock:
        move.w  %sr,%d3
        move.w  #0x2700,%sr
        movea.l 0x400b9668,%a2                  | the vector table (VBR)
        move.l  0x10(%a2),%d4                   | vector 4, illegal instruction
        move.l  0x2c(%a2),%d5                   | vector 11, line F
        lea     fg_il_trap,%a0
        move.l  %a0,0x10(%a2)
        move.l  %a0,0x2c(%a2)
        bsr.w   fg_il_body
        move.l  %d4,0x10(%a2)
        move.l  %d5,0x2c(%a2)
        moveq   #1,%d0
        move.l  %d0,fg_il_done
        move.w  %d3,%sr
        rts
fg_il_trap:
        move.l  %d0,-(%sp)
        moveq   #1,%d0
        move.l  %d0,fg_il_bad
        move.l  (%sp)+,%d0
        addq.l  #2,4(%sp)
        rte
        .balign 16
fg_il_body:                                     | one or two lines: their sets keep one list line each
        move.l  #0xa40ce100,%d0                 | the task switcher's CACR + ICINVA
        movec   %d0,%cacr
        nop
        lea     fg_il_list,%a1
        move.l  #IL_N,%d1
1:      movea.l (%a1)+,%a0
        .word   0xf428                          | intouch (%a0)
        subq.l  #1,%d1
        bne.s   1b
        move.l  #0xa40ce800,%d0                 | + IHLCK
        movec   %d0,%cacr
        nop
        rts
        .endif

        .data
        .balign 4
        .ifdef  FG_ILOCK
fg_il_done: .long 0
fg_il_bad:  .long 0
fg_il_list: IL_LIST
        .endif
        .globl  fg_waits
fg_prev: .long  0                               | the previous entry's stamp
fg_late: .long  0                               | its lateness, timer counts
fg_waits: .long 0                               | entries that waited
        .ifdef  FG_HIST
        .globl  fg_maxlate, fg_hist, fg_ring, fg_rn
fg_ivl:     .long 0                             | this entry's interval, timer counts
fg_maxlate: .long 0                             | the latest entry since boot, timer counts
fg_rn:      .long 0                             | records written; the next goes at fg_rn mod 64
fg_hist:    .space 128                          | entries 80 us late or more, 3.88 us bins, the last open
fg_ring:    .space 512                          | 64 x {interval, lateness}, timer counts (132 a us)
        .endif
