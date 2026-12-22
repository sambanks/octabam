| TREMOLO -- the clock publisher (20 Dec 2026).
|
| CLK locks TREMOLO's phase to the sequencer. Each frame, after the stock
| parameter builder, scenes and LFOs (and after EUCLID's publisher, which
| hands back to this very instruction), the place in a 48-beat window is
| written into the outgoing record of every track whose FX1 or FX2 is
| TREMOLO, in words the effect leaves blank:
|
|   byte 37 (FX1) / 49 (FX2), page-2 slot 7:   position bits 22-16
|   byte 39 (FX1) / 51 (FX2), page-2 slot 9:   position bits 15-9
|   byte 41 (FX1) / 53 (FX2), page-2 slot 11:  position bits 8-2
|
| The DSP reads them in bits 14-8 of r6+$c, $d and $e (tremolo.asm); bits
| 1-0 are dropped (a 2^-21 cycle step, 0.0002 of a cycle at 1/32). Seven
| bits a byte, as stock's page-2 values. 48 beats is the least window every
| CLK division divides, so the phase never steps at its wrap.
|
| The position comes from the firmware's frame clock 0x46104cf0, which
| advances by tempo24 * 16 a frame (one quarter note = 63,504,000): the
| frame's delta is accumulated, in units of 16, only while the transport
| plays (0x800065b8 == 1), so a stop holds the position and the DSP
| free-runs at the tempo. EVENTS' transport.start (a fresh PLAY) zeroes it
| and re-anchors to 0x4610757c, the clock's value at the first tick, as
| EUCLID's clock does.
|
| Position units: P in [0, W), W = 48 * 63,504,000 / 16 = 190,512,000.
| pos23 = P * 2^23 / W = P * 2^16 / 1,488,375, worked in three 32-bit
| divides (q, then two bytes of the remainder).

        .include "remix.inc"                    | TM_ID
        .set    FRAME_CLOCK, 0x46104cf0
        .set    PLAY_ANCHOR, 0x4610757c
        .set    TRANSPORT, 0x800065b8           | 1 while playing
        .set    PING, 0x800000e0                | the outgoing record's half
        .set    RECORDS, 0x80000110             | + ping * 512 + 64 * track
        .set    WINDOW, 190512000
        .set    DIVISOR, 1488375

        .text
        .balign 4
        .globl  tm_frame_hook, tm_seq_start

tm_frame_hook:
        lea     -36(%sp),%sp
        movem.l %d0-%d5/%a0-%a2,(%sp)
        lea     tm_ck(%pc),%a2                  | last, pos, init
| ---- the position ----------------------------------------------------------
        move.l  FRAME_CLOCK,%d0
        tst.l   8(%a2)
        bne.s   1f
        move.l  %d0,(%a2)                       | first frame: anchor, no delta
        moveq   #1,%d1
        move.l  %d1,8(%a2)
1:      move.l  %d0,%d1
        sub.l   (%a2),%d1                       | delta (the clock may wrap)
        move.l  %d0,(%a2)
        moveq   #1,%d2
        cmp.l   TRANSPORT,%d2
        bne.s   3f                              | stopped: hold the position
        asr.l   #4,%d1                          | in units of 16
        add.l   4(%a2),%d1
        bpl.s   2f
        add.l   #WINDOW,%d1                     | a small backwards correction
2:      cmp.l   #WINDOW,%d1
        bcs.s   2f
        sub.l   #WINDOW,%d1
        bra.s   2b
2:      move.l  %d1,4(%a2)
| ---- pos23 = P * 2^16 / DIVISOR ----------------------------------------------
3:      move.l  4(%a2),%d0                      | P
        move.l  #DIVISOR,%d1
        move.l  %d0,%d2
        divu.l  %d1,%d2                         | q, < 128
        remu.l  %d1,%d3:%d0                     | r
        lsl.l   #8,%d3
        move.l  %d3,%d0
        divu.l  %d1,%d0                         | a = (r << 8) / D, < 256
        remu.l  %d1,%d4:%d3                     | r2
        lsl.l   #8,%d4
        divu.l  %d1,%d4                         | b = (r2 << 8) / D, < 256
        swap    %d2
        clr.w   %d2                             | q << 16
        lsl.l   #8,%d0
        or.l    %d0,%d2
        or.l    %d4,%d2                         | pos23
| ---- publish -----------------------------------------------------------------
        moveq   #0x7f,%d0
        move.l  %d2,%d3
        swap    %d3
        and.l   %d0,%d3                         | bits 22-16
        move.l  %d2,%d4
        lsr.l   #8,%d4
        lsr.l   #1,%d4
        and.l   %d0,%d4                         | bits 15-9
        move.l  %d2,%d5
        lsr.l   #2,%d5
        and.l   %d0,%d5                         | bits 8-2
        move.l  PING,%d0
        moveq   #1,%d1
        and.l   %d1,%d0
        moveq   #9,%d1
        lsl.l   %d1,%d0
        add.l   #RECORDS,%d0
        move.l  %d0,%a0                         | track 1's outgoing record
        moveq   #8,%d2
4:      mvz.w   54(%a0),%d0                     | halfword 27: the FX1 id
        moveq   #TM_ID,%d1
        cmp.l   %d1,%d0
        bne.s   5f
        move.b  %d3,37(%a0)                     | FX1 page-2 slots 7, 9, 11
        move.b  %d4,39(%a0)
        move.b  %d5,41(%a0)
5:      mvz.w   56(%a0),%d0                     | halfword 28: the FX2 id
        cmp.l   %d1,%d0
        bne.s   6f
        move.b  %d3,49(%a0)                     | FX2 page-2 slots 7, 9, 11
        move.b  %d4,51(%a0)
        move.b  %d5,53(%a0)
6:      lea     64(%a0),%a0
        subq.l  #1,%d2
        bne.s   4b
        movem.l (%sp),%d0-%d5/%a0-%a2
        lea     36(%sp),%sp
        move.l  #0x75180000,%d0                 | displaced
        jmp     0x4000d56e

| EVENTS transport.start: a fresh PLAY zeroes the position at the anchor the
| stock transport sets for its first tick. The frame ISR reads tm_ck, so the
| interrupt mask is raised across the three writes and the saved SR (mask
| and CCR) restored, as EUCLID's eu_reset_clock does.
tm_seq_start:
        lea     -12(%sp),%sp
        movem.l %d0-%d1/%a0,(%sp)
        move.w  %sr,%d1
        move.w  #0x2700,%sr
        lea     tm_ck(%pc),%a0
        move.l  PLAY_ANCHOR,%d0
        move.l  %d0,(%a0)                       | last = the anchor
        clr.l   4(%a0)                          | pos = 0
        moveq   #1,%d0
        move.l  %d0,8(%a0)                      | anchored
        move.w  %d1,%sr
        movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        rts

| Loader-owned DRAM, explicitly initialized: last, pos, init.
        .balign 4
tm_ck:
        .zero   12
