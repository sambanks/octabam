/*
 * DELAY REST: a track whose delay is silent leaves out the stock delay routine's transfers.
 *
 * Stock's frame routine (0x400031a0, docs/firmware/COLDFIRE_DELAY.md) runs all eight tracks every
 * frame, whatever their FX2: for each it starts an eDMA read of the ring's two taps into a scratch
 * buffer (one track ahead), waits for it, filters the taps, mixes, and starts an eDMA write of 16
 * stereo words back into the ring. The transfers and the waits on them are most of its time.
 *
 * A track can REST when nothing it would do changes anything: its SEND gain is 0 at both ends of the
 * frame (nothing enters the ring), and its taps and its filter state are silent (nothing comes out).
 * Silent is every word within FLOOR of zero: stock's filter never returns to exact zero once a delay
 * has been fed, it settles a few 24-bit steps away. Such a frame writes the ring with silence (send 0,
 * the feedback scaled from silent taps). After LAP of them in a row, one whole lap of the ring, every
 * ring word has been written silent, so nothing the taps could read is above the floor any more.
 *
 * Resting, a track's frame skips its tap read, its filter (the state stays as it is) and its ring
 * write. Its wet buffer is zeroed and stock's own mix loop runs on it, so the dry level, the gain
 * ramps and the four gains stored for the next frame are stock's. The read for the next track is
 * started at this track's frame, so `drest_rest` is the decision and `drest_skip` what was done.
 *
 * A rest ends the frame SEND opens. That frame's taps were not read: the ring is silent, so the
 * buffer is zeroed in their place and stock's path runs from there. The count starts again.
 *
 * Four detours in the routine, in the order it reaches them:
 *   drest_first  0x4000332a  the prologue's read of track 0's taps
 *   drest_next   0x400035b2  the read of the next track's taps, started at this track
 *   drest_seam   0x4000362a  after the scratch toggle, before the filter: count, rest or run stock
 *   drest_write  0x4000377a  the ring write after the mix
 *
 * A skipped read leaves its channel's DONE bit as the last finished transfer left it, so stock's
 * wait for it (0x400035a8) and for the ring write (0x40003780) pass at once.
 */
        .equ    LAP, 11025              /* frames in one lap of a ring: 1,411,200 bytes, 128 a frame */
        .equ    FLOOR, 2048             /* 8 steps of a 24-bit sample in the 32-bit words: -120 dBFS */
        .equ    TRACK, 112              /* the routine's frame: the track, 0..7 */
        .equ    SEND_WAS, 60            /* the SEND gain the last frame left (the ramp's start) */
        .equ    FILTER, 0x80006180      /* the routine's pointer to this track's filter record */
        .equ    SCRATCH, 0x800000e8     /* the routine's scratch buffer pointer */
        .equ    REST, 0                 /* drest_state + REST + track: the track rests */
        .equ    SKIP, 8                 /*   + SKIP + track: this frame's tap read was left out */
        .equ    TOOK, 16                /*   + TOOK + track: this frame took the rest path */
        .equ    COUNT, 24               /*   + COUNT + 4 x track: silent frames in a row */

        .data
        .balign 4
        .global drest_state
drest_state:
        .byte   0, 0, 0, 0, 0, 0, 0, 0
        .byte   0, 0, 0, 0, 0, 0, 0, 0
        .byte   0, 0, 0, 0, 0, 0, 0, 0
        .long   0, 0, 0, 0, 0, 0, 0, 0

        .text

/*
 * 0x4000332a, the prologue's loop at track 0 only: `move.l 0x80005f90,%d0`, the first tap's address,
 * then the two channel setups and their start (to 0x40003382). Free: d0, a0. Kept: d2 (the second
 * tap's address), d6 (0 here).
 */
        .global drest_first
drest_first:
        lea     drest_state,%a0
        tst.b   REST(%a0)
        beq.s   1f
        moveq   #1,%d0
        move.b  %d0,SKIP(%a0)
        jmp     0x40003382              /* past the read's start */
1:      clr.b   SKIP(%a0)
        move.l  0x80005f90,%d0
        jmp     0x40003330

/*
 * 0x400035b2: `moveq #7,%d2 / cmp.l 112(%sp),%d2 / beq.s 0x4000361a`, after the wait for this track's
 * taps. Stock starts the next track's read here unless this is track 7. Free: d0-d3, a0, a1.
 */
        .global drest_next
drest_next:
        move.l  TRACK(%sp),%d0
        moveq   #7,%d1
        cmp.l   %d1,%d0
        beq.s   9f                      /* track 7: no next read */
        lea     drest_state+1,%a0       /* + track: the next track's bytes */
        tst.b   REST(%a0,%d0.l)
        beq.s   1f
        moveq   #1,%d1
        move.b  %d1,SKIP(%a0,%d0.l)
9:      jmp     0x4000361a
1:      clr.b   SKIP(%a0,%d0.l)
        jmp     0x400035ba              /* stock starts the read */

/*
 * 0x4000362a: `movea.l 0x80006180,%a4`. Here d0 is this track's scratch buffer (the toggle done, not
 * yet stored to 0x800000e8), a5 its setup bytes, d6 this frame's SEND gain, d7 and fp the dry and
 * level gains. Kept: d0, d6, d7, fp, a5. Free: d1-d5, a0-a4 (the filter loads them).
 */
        .global drest_seam
drest_seam:
        move.l  TRACK(%sp),%d1
        lea     drest_state,%a1
        clr.b   TOOK(%a1,%d1.l)
        lea     COUNT(%a1),%a3
        lea     (%a3,%d1.l*4),%a3       /* this track's count */
        tst.l   %d6
        bne.s   .Lopen
        tst.l   SEND_WAS(%sp)
        bne.s   .Lopen
        tst.b   REST(%a1,%d1.l)
        bne.w   .Lrest
        movea.l FILTER,%a2              /* SEND shut: is the frame silent? */
        lea     28(%a2),%a2             /* the filter's four state words */
        moveq   #4,%d2
        bsr.w   .Lsilent
        bne.s   .Lloud
        movea.l %d0,%a2                 /* the first tap, 16 stereo words */
        moveq   #32,%d2
        bsr.w   .Lsilent
        bne.s   .Lloud
        movea.l %d0,%a2
        lea     160(%a2),%a2            /* the second tap */
        moveq   #32,%d2
        bsr.w   .Lsilent
        bne.s   .Lloud
        move.l  (%a3),%d2
        addq.l  #1,%d2
        move.l  %d2,(%a3)
        cmpi.l  #LAP,%d2
        bcs.s   .Lstock
        moveq   #1,%d2
        move.b  %d2,REST(%a1,%d1.l)     /* from the next frame */
        bra.s   .Lstock
.Lloud:
        clr.l   (%a3)
        bra.s   .Lstock
.Lopen:
        clr.l   (%a3)
        tst.b   REST(%a1,%d1.l)
        beq.s   .Lstock
        clr.b   REST(%a1,%d1.l)
        tst.b   SKIP(%a1,%d1.l)
        beq.s   .Lstock
        movea.l %d0,%a2                 /* the taps were not read: the ring is silent, read silence */
        moveq   #32,%d2
1:      clr.l   160(%a2)
        clr.l   (%a2)+
        subq.l  #1,%d2
        bne.s   1b
.Lstock:
        movea.l FILTER,%a4
        jmp     0x40003630
.Lrest:
        moveq   #1,%d2
        move.b  %d2,TOOK(%a1,%d1.l)
        move.l  %d0,SCRATCH             /* stock's own store at 0x40003640 */
        movea.l FILTER,%a2              /* the next track's filter record; this one keeps its state */
        lea     68(%a2),%a2
        move.l  %a2,FILTER
/*
 * The dry half of stock's mix loop (0x40003704..0x40003778), which is all a resting track's mix is.
 * Stock's loop sums, per sample and channel, the dry word times the dry gain and the wet word times
 * the level gain into the output accumulator (acc2 left, acc3 right), and the ring's input into acc0
 * and acc1. Resting, the wet words are zero and nothing is written to the ring, so the output is the
 * first product alone: the same `mac.l` of the dry word by d3 into the same accumulator, cleared by
 * the same `movclr.l`, at the same MACSR, with the dry gain d3 stepped by the same (target - start)
 * >> 4 after each sample. Each pass takes two samples, four words, with one movem in and one out. The
 * other three gains, the wet buffer and acc0/acc1 are not read or written; every accumulator is zero
 * on the way in and out, as each of stock's loops leaves it. The ring write is skipped as before
 * (drest_write's TOOK branch), so the loop rejoins at the track loop's tail.
 */
        movea.l 96(%sp),%a1             /* the track's read-back block, 16 stereo words, out in place */
        move.l  56(%sp),%d3             /* the dry gain the last frame left: the ramp's start */
        sub.l   %d3,%d7
        asr.l   #4,%d7                  /* its step a sample, as stock's 0x40003724/0x4000372c */
        moveq   #8,%d2                  /* two samples a pass: one movem in, one out */
1:      movem.l (%a1),%d0/%d1/%d4/%d5   /* left and right of sample n, then of n + 1 */
        .word   0xa003, 0x0810          /* mac.l %d3,%d0,%acc2 -- stock's 0x40003738 */
        .word   0xa283, 0x0810          /* mac.l %d3,%d1,%acc3 -- stock's 0x4000374a */
        .word   0xa5c0                  /* movclr.l %acc2,%d0 */
        .word   0xa7c1                  /* movclr.l %acc3,%d1 */
        add.l   %d7,%d3
        .word   0xa803, 0x0810          /* mac.l %d3,%d4,%acc2 */
        .word   0xaa83, 0x0810          /* mac.l %d3,%d5,%acc3 */
        .word   0xa5c4                  /* movclr.l %acc2,%d4 */
        .word   0xa7c5                  /* movclr.l %acc3,%d5 */
        add.l   %d7,%d3
        movem.l %d0/%d1/%d4/%d5,(%a1)
        lea     16(%a1),%a1
        subq.l  #1,%d2
        bne.s   1b
        jmp     0x400037e0              /* the loop's tail: the ring write is left out */

/* a2 = words, d2 = how many. Returns Z set when every word lies within FLOOR of zero. Uses d2, d3, a2. */
/* The filter has four words and each tap has 32. Skip groups of
 * four exact zeros. On any nonzero word use the original inclusive
 * threshold for the whole remaining span, including the group. */
.Lsilent:
        move.l  (%a2)+,%d3
        or.l    (%a2)+,%d3
        or.l    (%a2)+,%d3
        or.l    (%a2)+,%d3
        bne.s   .Lcheck_group
        subq.l  #4,%d2
        bne.s   .Lsilent
        rts
.Lcheck_group:
        lea     -16(%a2),%a2
.Lcheck_word:
        move.l  (%a2)+,%d3
        addi.l  #FLOOR,%d3
        cmpi.l  #2*FLOOR,%d3
        bhi.s   9f
        subq.l  #1,%d2
        bne.s   .Lcheck_word
9:      rts

/*
 * 0x4000377a: `tst.l 112(%sp) / beq.s 0x4000378a`, after the mix: stock waits for the last track's
 * ring write (not at track 0), then starts this track's. A track that took the rest path writes
 * nothing. Free: d0, a0.
 */
        .global drest_write
drest_write:
        move.l  TRACK(%sp),%d0
        lea     drest_state+TOOK,%a0
        tst.b   (%a0,%d0.l)
        bne.s   1f
        tst.l   %d0
        beq.s   2f
        jmp     0x40003780              /* stock: wait for the last write, then start this one */
2:      jmp     0x4000378a              /* track 0: start it */
1:      jmp     0x400037e0              /* the loop's tail */
