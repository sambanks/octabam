/*
 * LOCK SKIP: a trig's parameter locks without a walk over the 32 parameters it does not lock.
 *
 * Every trig that starts a voice runs two loops in the frame ISR (docs/firmware/STEP_LOCKS.md section 5):
 * the restore, which walks the 32 bits of the track's mask (0x80001538 + 4t, read through sp@(184))
 * and puts the Part's byte back into the live lane for each lock the last trig applied, and the apply,
 * which walks the 32 bytes of the trig's lock record (0x80001558 + 32t) and applies each one that is
 * not 0xff. Both walk all 32 whether or not anything is locked. Here the restore goes from one set bit to
 * the next and the apply passes over the record four bytes at a time, with the same writes.
 *
 *   lskip_rest   0x4000c436  the restore, to the join at 0x4000c59e, where stock comes with the mask clear.
 *   lskip_apply  0x4000c5a4  the apply, to 0x4000c614. PLOCKS P2 (plk_apply, 0x4000c59e) jumps here for
 *                            the apply, as to stock.
 *
 * In: sp+114 the track, sp+184 the mask's address, sp+208 where the machine's setup byte goes, d6 the bank
 * and d7 the Part (the restore), a4 the trig's flags, kept. The track loop reads no other register after
 * either exit: each has another way in with other values in them.
 */
        .text
        .equ    PARTS, 0x40170f70       /* bank 0's Part 0 */
        .equ    LANE, 0x80000810        /* 72 bytes a track: the values, + 32 the setup bytes */
        .equ    WORDS, 0x80000a50       /* 64 bytes a track: the values as the high byte of a word */
        .equ    RECORD, 0x80001558      /* 32 bytes a track: the trig's locks */

/* a3 = the track's lane, a5 = its words, from the track in d3; d0 is scratch */
        .macro  LIVE
        move.l  %d3,%d0
        lsl.l   #3,%d0
        lea     LANE,%a3
        adda.l  %d0,%a3
        lsl.l   #3,%d0
        adda.l  %d0,%a3                 /* + 72 t */
        lea     WORDS,%a5
        adda.l  %d0,%a5                 /* + 64 t */
        .endm

        .global lskip_rest
lskip_rest:
        movea.l 184(%sp),%a0
        move.l  (%a0),%d5
        bne.s   1f
        jmp     0x4000c59e              /* the last trig locked nothing */
1:      clr.l   (%a0)
        move.l  #6322,%d0
        mulu.l  %d0,%d7
        move.l  #635712,%d0
        mulu.l  %d0,%d6
        add.l   %d7,%d6
        add.l   #PARTS,%d6
        movea.l %d6,%a0                 /* the Part */
        move.l  114(%sp),%d3            /* the track */
        move.l  %d5,%d7                 /* the mask, for its bit 31 */
        LIVE
        move.l  %d3,%d0
        lsl.l   #5,%d0
        sub.l   %d3,%d0
        sub.l   %d3,%d0
        mvs.b   0x12(%a0,%d3.l),%d2     /* the machine */
        lea     (%a0,%d0.l),%a1         /* + 30 t: the setup bytes of 6 up */
        move.l  %d2,%d0
        add.l   %d2,%d0
        add.l   %d2,%d0
        lea     (%a1,%d0.l*2),%a2       /* + 6 machines: values and setup bytes 0..5 */
        move.l  %d3,%d0
        add.l   %d3,%d0
        add.l   %d3,%d0
        lsl.l   #3,%d0
        adda.l  %d0,%a0                 /* + 24 t: the values of 6 up */
        moveq   #6,%d4
        moveq   #-1,%d1                 /* d1 = the parameter */
3:      addq.l  #1,%d1
        lsr.l   #1,%d5
        bcc.s   3b
        cmp.l   %d4,%d1
        bcc.s   4f
        lea     (%a2,%d1.l),%a6
        move.b  0x1a(%a6),%d0
        move.b  0x1ca(%a6),%d2
        bra.s   5f
4:      lea     (%a0,%d1.l),%a6
        move.b  0x104(%a6),%d0          /* 0x10a, from parameter 6 */
        lea     (%a1,%d1.l),%a6
        move.b  0x2dc(%a6),%d2          /* 0x2e2, from parameter 6 */
5:      move.b  %d0,(%a3,%d1.l)
        move.b  %d2,32(%a3,%d1.l)
        lsl.l   #8,%d0
        move.w  %d0,(%a5,%d1.l*2)
        tst.l   %d5
        bne.s   3b
        tst.l   %d7
        bpl.s   6f                      /* bit 31: the machine's setup byte, over the one just written */
        movea.l 208(%sp),%a6
        movea.l %d6,%a0
        mvs.b   0x12(%a0,%d3.l),%d2
        lea     (%a0,%d3.l*4),%a0
        adda.l  %d3,%a0
        adda.l  %d2,%a0
        move.b  0x2ba(%a0),(%a6)
6:      jmp     0x4000c59e

        .global lskip_apply
lskip_apply:
        move.l  114(%sp),%d3
        move.l  %d3,%d1
        lsl.l   #5,%d1
        movea.l %d1,%a1
        adda.l  #RECORD,%a1
        movea.l %a1,%a0
        moveq   #-1,%d6
        .rept   8
        cmp.l   (%a1)+,%d6
        bne.s   1f
        .endr
        jmp     0x4000c614              /* 32 bytes of 0xff */
1:      LIVE
        subq.l  #4,%a1
        move.l  %a1,%d1
        sub.l   %a0,%d1                 /* the first parameter of the long */
        movea.l 184(%sp),%a2
        move.l  (%a2),%d5
        moveq   #4,%d4                  /* flag 4: the record is kept */
        move.l  %a4,%d0
        and.l   %d0,%d4
        moveq   #32,%d7
2:      moveq   #4,%d3
3:      mvs.b   (%a1)+,%d0
        cmp.l   %d6,%d0
        beq.s   4f
        move.b  %d0,(%a3,%d1.l)
        lsl.l   #8,%d0
        move.w  %d0,(%a5,%d1.l*2)
        bset    %d1,%d5
        tst.l   %d4
        bne.s   4f
        move.b  %d6,-1(%a1)
4:      addq.l  #1,%d1
        subq.l  #1,%d3
        bne.s   3b
5:      cmp.l   %d7,%d1
        beq.s   6f
        cmp.l   (%a1),%d6
        bne.s   2b
        addq.l  #4,%a1
        addq.l  #4,%d1
        bra.s   5b
6:      move.l  %d5,(%a2)
        jmp     0x4000c614
