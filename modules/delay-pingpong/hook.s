/*
 * DELAY PINGPONG: X is one stored byte, shown as a signed knob -64..+63
 * (modules/delay-pingpong/x_curve.py is the definition):
 *
 *   stored 0       shown 0      stock OFF (no cross)
 *   stored 1       shown 1      stock ON (full cross): a stock project's ON
 *   stored 2..63   shown 2..63  full cross, and the input written into the ring slides to a mono
 *                               sum on the right only: s = (v-1)/62, in'_L = (1-s) L,
 *                               in'_R = R + s (L-R)/2. The dry output keeps the unslid input.
 *   stored 64..127 shown -64..-1 cross blend: out_L = (1-b) L + b R, out_R = (1-b) R + b L,
 *                               b from dpp_curve (index 127 - v), straight taps
 *
 * The routine reads X & 127 (bytes 128..255 are past the knob: a poke or a corrupt project).
 *
 * Three seams in the stock routine, in the order it reaches them for each track:
 *   dpp_xtest  stock's X test: stored 1..63 takes stock's own swapped tap loop, 0 and 64..127
 *              the straight one, so ON and the slide cost what stock ON costs.
 *   dpp_hook   after the tap loop and its state save: blends the wet buffer at
 *              [0x800000e8] (16 stereo frames, L then R, 32-bit) for stored 64..127.
 *   dpp_hook2  the mix/feedback loop: for stored 2..63 a copy of stock's loop with the
 *              slide folded into three SEND gain ramps.
 * And three descriptor words for X's slot (the panel): dpp_xfmt prints the signed value,
 * dpp_xwidget draws the dial from it, dpp_xknob turns it in shown order.
 */
        .text

/*
 * Replaces `tst.b (a5)` / `lea 160(a0),a5` / `beq.s straight` at 0x4000365c.
 * a5 points at this track's setup bytes; byte 0 is X. Stored 1..63 (bit 6 clear, not 0)
 * takes the swapped tap loop; 0 and 64..127 the straight one. No register is touched.
 */
        .global dpp_xtest
dpp_xtest:
        tst.b   (%a5)
        beq.s   1f
        btst    #6,(%a5)
        bne.s   1f
        lea     160(%a0),%a5
        jmp     0x40003664              /* stock's swapped tap loop */
1:      lea     160(%a0),%a5
        jmp     0x400036aa              /* stock's straight tap loop */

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
        moveq   #127,%d1
        and.l   %d1,%d0                 /* X & 127 */
        moveq   #64,%d1
        cmp.l   %d1,%d0
        bcs.w   dpp_done                /* 0..63: stock OFF, ON or the slide */
        moveq   #127,%d1
        sub.l   %d0,%d1                 /* index = 127 - v, 0..63 */
        lea     dpp_curve(%pc),%a1
        move.l  (%a1,%d1.l*4),%d3       /* cB = b, Q31 */
        move.l  0x800000e8,%a1
        moveq   #16,%d4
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
 * The mix/feedback loop for stored 2..63, after the stock setup (a1 = input block,
 * d3 DIR gain, a2 SEND gain, a3 FB gain, a4 VOL gain, d7/d6/d4/d5 their per-sample steps).
 * Stock's loop is out = DIR in + VOL wet, ring = SEND in - FB wet. The slide is fixed
 * for the block, so it folds into the SEND ramp:
 *   ring_L = SEND (1-s) L               - FB wetL
 *   ring_R = SEND (1-s/2) R + SEND s/2 L - FB wetR
 * Each scaled gain and its step are worked out once (gL, gRR, gRL), and ramp as SEND does.
 * The next track writes a2 and d6 before it reads them; a5 is restored.
 * Anything else (not DELAY, X & 127 of 0, 1 or 64..127) replays the displaced load and rejoins stock.
 */
        .global dpp_hook2
dpp_hook2:
        move.l  92(%sp),%a0
        mvz.b   7(%a0),%d0
        moveq   #8,%d1
        cmp.l   %d0,%d1
        bne.w   dpp2_stock
        mvz.b   (%a0),%d0               /* X */
        moveq   #127,%d1
        and.l   %d1,%d0                 /* X & 127 */
        moveq   #2,%d1
        cmp.l   %d1,%d0
        bcs.w   dpp2_stock              /* 0, 1: stock loop */
        moveq   #64,%d1
        cmp.l   %d1,%d0
        bcc.w   dpp2_stock              /* 64..127: the blend, stock loop */
        subq.l  #1,%d0                  /* t = v - 1, 1..62 */
        move.l  #34636833,%d1           /* floor(2^31 / 62) */
        mulu.l  %d0,%d1                 /* d1 = s = t/62 as Q31 (max 0x7ffffffe) */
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

/*
 * X's descriptor words (the panel). The FX SETUP loop and the editors pass the stored byte.
 *
 * dpp_xfmt: formatter A, fmt(buf, value): prints the shown value, "%d" of v or v - 128.
 * dpp_xfmt64: the formatter dpp_xwidget hands the knob widget, whose value is shown + 64: "%d" of v - 64.
 */
        .global dpp_xfmt
dpp_xfmt:
        move.l  8(%sp),%d0
        moveq   #64,%d1
        cmp.l   %d1,%d0
        bcs.s   dpp_xprint
        subi.l  #128,%d0                /* 64..127 -> -64..-1 */
        bra.s   dpp_xprint
        .global dpp_xfmt64
dpp_xfmt64:
        move.l  8(%sp),%d0
        moveq   #64,%d1
        sub.l   %d1,%d0                 /* shown + 64 -> shown */
dpp_xprint:
        move.l  %d0,-(%sp)
        pea     0x400b465d              /* "%d" */
        move.l  12(%sp),-(%sp)          /* buf */
        jsr     0x40013a08              /* sprintf */
        lea     12(%sp),%sp
        rts

/*
 * dpp_xwidget: widget B, called by the FX SETUP loop (0x40037878) with seven arguments:
 * (where, row, slot, value, flags, formatter A, ...). Stock's knob widget draws the value 0..127
 * across the dial and prints it through the formatter it is given. It is handed shown + 64, so
 * -64 sits at the left, 0 in the middle and 63 at the right, and dpp_xfmt64 to print it, so the
 * number matches. Both arguments are rewritten in the caller's frame, which discards them on
 * return (as modules/varispeed's mon_widget rewrites the value).
 */
        .global dpp_xwidget
dpp_xwidget:
        move.l  16(%sp),%d0
        moveq   #64,%d1
        eor.l   %d1,%d0                 /* 0..63 -> 64..127, 64..127 -> 0..63 */
        move.l  %d0,16(%sp)
        lea     dpp_xfmt64(%pc),%a0
        move.l  %a0,24(%sp)             /* the formatter the widget prints with */
        jmp     0x400479b4              /* stock's knob widget */

/*
 * dpp_xknob: the turn handler (descriptor P+0x12a), handler(enc, delta, value) -> d0, which the
 * caller clamps to 0..127. delta is the turn in detents, signed. The stored value is turned as
 * the shown one and stored back:
 *   FUNC held (and PERSONALIZE's DISABLE FUNCTION + ENCODER off): one stop of dpp_xstops a
 *   detent, strictly past the value; past the last stop the value stays (as modules/lofi2's
 *   FUNC stops). x_curve.py's STOPS are the same values.
 *   Otherwise stock's generic handler (0x4003240c: one step a detent, x7 with the encoder
 *   pushed) turns the shown value, held to -64..63.
 * d0/d1/a0/a1 and d2, which is saved.
 */
        .set    FUNC_HELD, 0x46c7dd26           /* nonzero while [FUNCTION] is down */
        .set    FUNC_ENC_OFF, 0x800000a0        /* PERSONALIZE: DISABLE FUNCTION + ENCODER */
        .global dpp_xknob
dpp_xknob:
        move.l  12(%sp),%d0             /* stored */
        moveq   #64,%d1
        cmp.l   %d1,%d0
        bcs.s   1f
        subi.l  #128,%d0                /* shown */
1:      tst.l   FUNC_HELD
        beq.s   dpp_xk_plain
        tst.l   FUNC_ENC_OFF
        bne.s   dpp_xk_plain
        move.l  8(%sp),%d1              /* detents */
        beq.s   dpp_xk_store
        lea     -4(%sp),%sp
        move.l  %d2,(%sp)
        tst.l   %d1
        bmi.s   dpp_xk_down
dpp_xk_up:                              /* the first stop above the value */
        lea     dpp_xstops(%pc),%a0
        moveq   #DPP_NSTOPS,%d2
2:      cmp.l   (%a0),%d0
        blt.s   3f                      /* value < stop: take it */
        addq.l  #4,%a0
        subq.l  #1,%d2
        bne.s   2b
        bra.s   dpp_xk_fdone            /* none above: stay */
3:      move.l  (%a0),%d0
        subq.l  #1,%d1
        bne.s   dpp_xk_up
        bra.s   dpp_xk_fdone
dpp_xk_down:                            /* the last stop below the value */
        lea     dpp_xstops_end(%pc),%a0
        moveq   #DPP_NSTOPS,%d2
4:      cmp.l   -(%a0),%d0
        bgt.s   5f                      /* value > stop: take it */
        subq.l  #1,%d2
        bne.s   4b
        bra.s   dpp_xk_fdone            /* none below: stay */
5:      move.l  (%a0),%d0
        addq.l  #1,%d1
        bne.s   dpp_xk_down
dpp_xk_fdone:
        move.l  (%sp),%d2
        lea     4(%sp),%sp
        bra.s   dpp_xk_store
dpp_xk_plain:
        move.l  %d0,-(%sp)              /* value */
        move.l  12(%sp),-(%sp)          /* delta */
        move.l  12(%sp),-(%sp)          /* enc */
        jsr     0x4003240c
        lea     12(%sp),%sp
        moveq   #-64,%d1
        cmp.l   %d1,%d0
        bge.s   6f
        move.l  %d1,%d0
6:      moveq   #63,%d1
        cmp.l   %d1,%d0
        ble.s   dpp_xk_store
        move.l  %d1,%d0
dpp_xk_store:
        tst.l   %d0
        bpl.s   7f
        addi.l  #128,%d0                /* -64..-1 -> 64..127 */
7:      rts

/*
 * FUNC + turn stops, shown values, ascending (x_curve.py's STOPS).
 */
        .balign 4
        .set    DPP_NSTOPS, 12
dpp_xstops:
        .long   -64, -42, -36, -32, -28, -22, 0, 1, 16, 32, 48, 63
dpp_xstops_end:

/*
 * The blend gains, cB = b as Q31, index 127 - stored (shown -1 first, shown -64 last).
 */
        .balign 4
dpp_curve:
/* x_curve table begin */
/* generated: python3 modules/delay-pingpong/x_curve.py --write */
        .long   0x02000000              /* shown  -1: b 0.015625 */
        .long   0x02206b43              /* shown  -2: b 0.016614 */
        .long   0x0242da97              /* shown  -3: b 0.017665 */
        .long   0x02676cda              /* shown  -4: b 0.018781 */
        .long   0x028e429a              /* shown  -5: b 0.019966 */
        .long   0x02b77e27              /* shown  -6: b 0.021225 */
        .long   0x02e343aa              /* shown  -7: b 0.022561 */
        .long   0x0311b936              /* shown  -8: b 0.023978 */
        .long   0x034306e6              /* shown  -9: b 0.025483 */
        .long   0x037756ef              /* shown -10: b 0.027079 */
        .long   0x03aed5d1              /* shown -11: b 0.028773 */
        .long   0x03e9b289              /* shown -12: b 0.030569 */
        .long   0x04281ef5              /* shown -13: b 0.032474 */
        .long   0x046a5078              /* shown -14: b 0.034494 */
        .long   0x04b08138              /* shown -15: b 0.036636 */
        .long   0x04faf26d              /* shown -16: b 0.038908 */
        .long   0x0549f0d4              /* shown -17: b 0.041319 */
        .long   0x059ddd4b              /* shown -18: b 0.043880 */
        .long   0x05f73d6b              /* shown -19: b 0.046608 */
        .long   0x0656dbc8              /* shown -20: b 0.049526 */
        .long   0x06be0684              /* shown -21: b 0.052674 */
        .long   0x072f092b              /* shown -22: b 0.056123 */
        .long   0x07ae1b1f              /* shown -23: b 0.060001 */
        .long   0x08433620              /* shown -24: b 0.064551 */
        .long   0x08fdc43d              /* shown -25: b 0.070244 */
        .long   0x09fc279e              /* shown -26: b 0.078008 */
        .long   0x0b7b9385              /* shown -27: b 0.089709 */
        .long   0x0dfa0e3d              /* shown -28: b 0.109194 */
        .long   0x127c7950              /* shown -29: b 0.144424 */
        .long   0x1af96746              /* shown -30: b 0.210736 */
        .long   0x2a222b52              /* shown -31: b 0.329168 */
        .long   0x40000000              /* shown -32: b 0.500000 */
        .long   0x554489e0              /* shown -33: b 0.666154 */
        .long   0x644cb708              /* shown -34: b 0.783591 */
        .long   0x6ced470d              /* shown -35: b 0.850991 */
        .long   0x71996395              /* shown -36: b 0.887494 */
        .long   0x74360a1e              /* shown -37: b 0.907899 */
        .long   0x75c86820              /* shown -38: b 0.920178 */
        .long   0x76d1e011              /* shown -39: b 0.928280 */
        .long   0x7792827d              /* shown -40: b 0.934159 */
        .long   0x782aab42              /* shown -41: b 0.938802 */
        .long   0x78ab0ab3              /* shown -42: b 0.942720 */
        .long   0x791c65c6              /* shown -43: b 0.946179 */
        .long   0x79836ee7              /* shown -44: b 0.949324 */
        .long   0x79e2b9fa              /* shown -45: b 0.952232 */
        .long   0x7a3bbe3b              /* shown -46: b 0.954948 */
        .long   0x7a8f5c7c              /* shown -47: b 0.957500 */
        .long   0x7ade2576              /* shown -48: b 0.959904 */
        .long   0x7b287eb3              /* shown -49: b 0.962173 */
        .long   0x7b6eb5fe              /* shown -50: b 0.964316 */
        .long   0x7bb10ba4              /* shown -51: b 0.966340 */
        .long   0x7befb7d8              /* shown -52: b 0.968253 */
        .long   0x7c2aed96              /* shown -53: b 0.970060 */
        .long   0x7c62dc28              /* shown -54: b 0.971767 */
        .long   0x7c97aff9              /* shown -55: b 0.973379 */
        .long   0x7cc9930f              /* shown -56: b 0.974902 */
        .long   0x7cf8ad4c              /* shown -57: b 0.976339 */
        .long   0x7d25249b              /* shown -58: b 0.977696 */
        .long   0x7d4f1d0f              /* shown -59: b 0.978977 */
        .long   0x7d76b8f7              /* shown -60: b 0.980186 */
        .long   0x7d9c18f6              /* shown -61: b 0.981326 */
        .long   0x7dbf5c10              /* shown -62: b 0.982402 */
        .long   0x7de09fbf              /* shown -63: b 0.983417 */
        .long   0x7e000000              /* shown -64: b 0.984375 */
/* x_curve table end */
