/*
 * LOCK SKIP: a trig with no parameter locks leaves out stock's lock loops.
 *
 * Every trig that starts a voice runs two loops in the frame ISR (docs/firmware/STEP_LOCKS.md section 5):
 * the restore, which walks the 32 bits of the track's mask (0x80001538 + 4t, read through sp@(184))
 * and puts the Part's byte back into the live lane for each lock the last trig applied, and the apply,
 * which walks the 32 bytes of the trig's lock record (0x80001558 + 32t) and applies each one that is
 * not 0xff. A trig with no locks after one with no locks finds a zero mask and 32 bytes of 0xff: the
 * loops read 64 times and write nothing. Here they are left out when that is so.
 *
 * Each loop's exit is reproduced: the registers it leaves are set to what it would have left with no
 * write, so the code after it runs from the same state as stock. A loop with anything to do runs as
 * stock's, from the instruction this module displaced.
 *
 *   lskip_rest   0x4000c52e  the restore's second loop (bits 6..31), after its setup: a mask with none
 *                            of those bits goes to 0x4000c562. Its first loop (bits 0..5) runs as stock's;
 *                            its branch target 0x4000c4ac would sit inside a detour on its head.
 *   lskip_apply  0x4000c5a4  the apply loop's setup: a record of 32 bytes of 0xff goes to 0x4000c614.
 *                            PLOCKS P2 (plk_apply, 0x4000c59e) jumps here for the apply, as to stock.
 */
        .text

/*
 * 0x4000c52e: `adda.l #0x40171252,%a0`, the last of the second loop's setup. Here d5 = 6 (the first
 * loop's count), a0/a1/a2/d2 its four pointers. The loop (0x4000c534..0x4000c560) runs d5 = 6..31,
 * each pass: d1 = 1, d0 = 1 << d5, a3 = sp@(184), d0 &= mask; a write when set; then a2, a1, a0 += 1,
 * d2 += 2. It ends with d0 = 32 (`moveq #32` before its compare), d5 = 32 and Z set.
 */
        .global lskip_rest
lskip_rest:
        adda.l  #0x40171252,%a0         /* displaced */
        movea.l 184(%sp),%a3
        move.l  (%a3),%d0
        andi.l  #0xffffffc0,%d0
        bne.s   1f
        moveq   #26,%d0                 /* the 26 passes, none of them writing */
        adda.l  %d0,%a2
        adda.l  %d0,%a1
        adda.l  %d0,%a0
        add.l   %d0,%d2
        add.l   %d0,%d2
        moveq   #32,%d5
        moveq   #1,%d1
        moveq   #32,%d0
        jmp     0x4000c562
1:      jmp     0x4000c534

/*
 * 0x4000c5a4: `move.l 114(%sp),%d1 / lsl.l #5,%d1`, the apply's first two instructions (sp@(114) is
 * the track). The loop (0x4000c5e0..0x4000c612) with every byte 0xff writes nothing and leaves:
 * a1 = record + 32, d3 = 0x80000a50 + 64t + 64, a0 = 0x80000810 + 72t + 32, d2 = 32, d0 = 32,
 * d6 = -1, d5 = 1, d4 = a4 & 4, and d1 = t << 3 with its low byte the last record byte (0xff; t < 8,
 * so d1 = 0xff). a2 and a3 are written only by a lock.
 */
        .global lskip_apply
lskip_apply:
        move.l  114(%sp),%d1            /* displaced */
        lsl.l   #5,%d1                  /* displaced */
        movea.l %d1,%a1
        adda.l  #0x80001558,%a1
        moveq   #-1,%d0
        cmp.l   (%a1)+,%d0
        bne.s   9f
        cmp.l   (%a1)+,%d0
        bne.s   9f
        cmp.l   (%a1)+,%d0
        bne.s   9f
        cmp.l   (%a1)+,%d0
        bne.s   9f
        cmp.l   (%a1)+,%d0
        bne.s   9f
        cmp.l   (%a1)+,%d0
        bne.s   9f
        cmp.l   (%a1)+,%d0
        bne.s   9f
        cmp.l   (%a1)+,%d0
        bne.s   9f
        move.l  114(%sp),%d1            /* t */
        move.l  %d1,%d3
        lsl.l   #6,%d3
        movea.l %d3,%a0                 /* 64t */
        addi.l  #0x80000a90,%d3         /* 0x80000a50 + 64t + 64 */
        lsl.l   #3,%d1
        adda.l  %d1,%a0                 /* 72t */
        adda.l  #0x80000830,%a0         /* 0x80000810 + 72t + 32 */
        move.l  %a4,%d4
        moveq   #4,%d5
        and.l   %d5,%d4
        moveq   #1,%d5
        moveq   #-1,%d6
        move.l  #0xff,%d1
        moveq   #32,%d2
        moveq   #32,%d0
        jmp     0x4000c614
9:      jmp     0x4000c5aa              /* stock's loop, d1 = t << 5 */
