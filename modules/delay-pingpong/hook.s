/*
 * DELAY PINGPONG: X is a 0..127 knob.
 *
 *   0       stock OFF (no cross)
 *   1..63   cross blend: out_L = (1-b) L + b R, out_R = (1-b) R + b L, b = v/64
 *   64      stock ON (full cross). A stored 1 is a 1/64 blend, so a stock
 *           project saved with X ON plays nearly straight until X is set to 64.
 *   65..127 full cross, and the input written into the ring slides to a mono sum on the
 *           right only: s = (v-64)/63, in'_L = (1-s) L, in'_R = R + s (L-R)/2.
 *           The dry output keeps the unslid input (dpp_hook2).
 *
 * Three seams, in the order the routine reaches them for each track:
 *   dpp_xtest  stock's X test: X >= 64 takes stock's own swapped tap loop, X < 64 the
 *              straight one, so the full cross costs what stock ON costs.
 *   dpp_hook   after the tap loop and its state save: blends the wet buffer at
 *              [0x800000e8] (16 stereo frames, L then R, 32-bit) for X 1..63.
 *   dpp_hook2  the mix/feedback loop: for X > 64 a copy of stock's loop with the
 *              slide folded into three SEND gain ramps.
 */
        .text

/*
 * Replaces `tst.b (a5)` / `lea 160(a0),a5` / `beq.s straight` at 0x4000365c.
 * a5 points at this track's setup bytes; byte 0 is X, 0..127 (the Part validator
 * clamps it to the descriptor's count), so X >= 64 is bit 6.
 */
        .global dpp_xtest
dpp_xtest:
        btst    #6,(%a5)
        lea     160(%a0),%a5
        beq.w   1f
        jmp     0x40003664              /* stock's swapped tap loop */
1:      jmp     0x400036aa              /* stock's straight tap loop */

/*
 * After the tap loop. Free here: d0-d5, a0-a5. Live: d6, d7, fp. Accumulators empty.
 */
        .global dpp_hook
dpp_hook:
        move.l  92(%sp),%a0             /* this track's setup bytes */
        mvz.b   7(%a0),%d0              /* FX2 id */
        moveq   #8,%d1
        cmp.l   %d0,%d1
        bne.w   dpp_done                /* not DELAY: stock path */
        mvz.b   (%a0),%d0               /* X */
        tst.l   %d0
        beq.w   dpp_done                /* 0: stock OFF, untouched */
        moveq   #64,%d1
        cmp.l   %d1,%d0
        bcc.w   dpp_done                /* >= 64: the swapped tap loop did it */
        move.l  0x800000e8,%a1
        moveq   #16,%d4
        move.l  %d0,%d3
        moveq   #25,%d1
        lsl.l   %d1,%d3                 /* cB = v << 25 */
        move.l  #0x80000000,%d2
        sub.l   %d3,%d2                 /* cA = 1.0 - cB */
/*
 * acc0's store goes between the two read-outs, so acc1 is read two instructions after
 * its last mac, not one (a movclr right behind a mac into the same accumulator waits
 * for it; stock never does that).
 */
dpp_blend:
        move.l  (%a1),%d0
        move.l  4(%a1),%d1
        mac.l   %d2,%d0,%acc0
        mac.l   %d3,%d1,%acc0
        mac.l   %d2,%d1,%acc1
        mac.l   %d3,%d0,%acc1
        movclr.l %acc0,%d0
        move.l  %d0,(%a1)+
        movclr.l %acc1,%d1
        move.l  %d1,(%a1)+
        subq.l  #1,%d4
        bne.s   dpp_blend
dpp_done:
        move.l  96(%sp),%a1             /* displaced */
        move.l  52(%sp),%d4
        jmp     0x4000370c

/*
 * The mix/feedback loop for X > 64, after the stock setup (a1 = input block,
 * d3 DIR gain, a2 SEND gain, a3 FB gain, a4 VOL gain, d7/d6/d4/d5 their per-sample steps).
 * Stock's loop is out = DIR in + VOL wet, ring = SEND in - FB wet. The slide is fixed
 * for the block, so it folds into the SEND ramp:
 *   ring_L = SEND (1-s) L               - FB wetL
 *   ring_R = SEND (1-s/2) R + SEND s/2 L - FB wetR
 * Each scaled gain and its step are worked out once (gL, gRR, gRL), and ramp as SEND does.
 * The next track writes a2 and d6 before it reads them; a5 is restored.
 * Anything else (not DELAY, X <= 64) replays the displaced load and rejoins stock.
 */
        .global dpp_hook2
dpp_hook2:
        move.l  92(%sp),%a0
        mvz.b   7(%a0),%d0
        moveq   #8,%d1
        cmp.l   %d0,%d1
        bne.w   dpp2_stock
        mvz.b   (%a0),%d0               /* X */
        moveq   #64,%d1
        cmp.l   %d1,%d0
        bls.w   dpp2_stock              /* v <= 64: stock loop */
        sub.l   %d1,%d0                 /* t = v - 64, 1..63 */
        move.l  #34087042,%d1           /* 2^31 / 63 */
        mulu.l  %d0,%d1                 /* d1 = s = t/63 as Q31 (max 0x7ffffffe) */
        lea     -24(%sp),%sp
        move.l  %a5,(%sp)
        move.l  %d4,4(%sp)              /* FB step */
        move.l  %d5,8(%sp)              /* VOL step */
        move.l  %d1,%d0
        lsr.l   #1,%d0                  /* cH  = s/2 */
        move.l  #0x80000000,%d5
        sub.l   %d1,%d5                 /* cL  = 1 - s */
        move.l  #0x80000000,%d1
        sub.l   %d0,%d1                 /* cRR = 1 - s/2 */
        mac.l   %d5,%d6,%acc0
        mac.l   %d1,%d6,%acc1
        mac.l   %d0,%d6,%acc2
        movclr.l %acc0,%d4
        move.l  %d4,12(%sp)             /* gL step  */
        movclr.l %acc1,%d4
        move.l  %d4,16(%sp)             /* gRR step */
        movclr.l %acc2,%d4
        move.l  %d4,20(%sp)             /* gRL step */
        mac.l   %d5,%a2,%acc0
        mac.l   %d1,%a2,%acc1
        mac.l   %d0,%a2,%acc2
        movclr.l %acc0,%d4
        move.l  %d4,%a2                 /* gL  = SEND (1-s)   */
        movclr.l %acc1,%d4
        move.l  %d4,%a5                 /* gRR = SEND (1-s/2) */
        movclr.l %acc2,%d6              /* gRL = SEND s/2     */
        move.l  0x800000e8,%a0
        moveq   #16,%d2
dpp2_loop:
        move.l  (%a1),%d0               /* L */
        move.l  4(%a1),%d1              /* R */
        move.l  (%a0),%d4               /* wet L */
        move.l  4(%a0),%d5              /* wet R */
        mac.l   %d3,%d0,%acc2           /* DIR L */
        mac.l   %d3,%d1,%acc3           /* DIR R */
        mac.l   %a4,%d4,%acc2           /* + VOL wetL */
        mac.l   %a4,%d5,%acc3           /* + VOL wetR */
        mac.l   %a2,%d0,%acc0           /* gL L */
        mac.l   %a5,%d1,%acc1           /* gRR R */
        mac.l   %d6,%d0,%acc1           /* + gRL L */
        msac.l  %a3,%d4,%acc0           /* - FB wetL */
        msac.l  %a3,%d5,%acc1           /* - FB wetR */
        movclr.l %acc2,%d0
        move.l  %d0,(%a1)+
        movclr.l %acc3,%d0
        move.l  %d0,(%a1)+
        movclr.l %acc0,%d0
        move.l  %d0,(%a0)+
        movclr.l %acc1,%d0
        move.l  %d0,(%a0)+
        add.l   %d7,%d3                 /* DIR ramp */
        adda.l  4(%sp),%a3              /* FB ramp */
        adda.l  8(%sp),%a4              /* VOL ramp */
        adda.l  12(%sp),%a2             /* gL ramp */
        adda.l  16(%sp),%a5             /* gRR ramp */
        add.l   20(%sp),%d6             /* gRL ramp */
        subq.l  #1,%d2
        bne.w   dpp2_loop
        move.l  (%sp),%a5
        lea     24(%sp),%sp
        jmp     0x4000377a
dpp2_stock:
        move.l  0x800000e8,%a0          /* displaced */
        jmp     0x40003734
