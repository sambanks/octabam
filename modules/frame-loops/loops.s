        .text
        .global fl_copy, fl_count, fl_stereo, fl_slew, fl_next

| All four calls pass 24 bytes. The destinations are the two 24-byte
| locals at fp-48 and fp-24, so no Part publication is needed. Keep
| memcpy's forward order, return value and final cursors.
fl_copy:
        movea.l 4(%sp),%a1
        movea.l 8(%sp),%a0
        move.l  %a1,%d0
        .rept   6
        move.l  (%a0)+,(%a1)+
        .endr
        moveq   #16,%d1
        rts

| Stock has computed d6 = count * d5. With repeats disabled there
| is no truncation. The bounds keep the product positive and signed,
| so exactly count subtractions reach zero. A repeat can shorten the
| chunk and needs the original counter update and rounding loop.
fl_count:
        tst.l   4(%a3)
        bne.s   .Lrepeat
        tst.l   %d6
        ble.s   .Lcount
        cmpi.l  #0x07ffffff,%d5
        bhi.s   .Lcount
        movea.l 44(%sp),%a0
        cmpa.l  #16,%a0
        bhi.s   .Lcount
        sub.l   %d6,%d6
        jmp     0x40004172
.Lrepeat:
        jmp     0x40004140
.Lcount:
        jmp     0x40004168

| Dispatch entry 3 branches directly to the old loop test. Each
| halfword becomes the upper half of one sample. Keep word access
| for odd stereo frame offsets and do no lookahead at the end.
        .macro  STEREO
        move.w  (%a0)+,(%a3)+
        clr.w   (%a3)+
        move.w  (%a0)+,(%a3)+
        clr.w   (%a3)+
        .endm
fl_stereo:
        subq.l  #4,%d0
        blt.s   .Ltail
.Lfour:
        .rept   4
        STEREO
        .endr
        subq.l  #4,%d0
        bge.s   .Lfour
.Ltail:
        addq.l  #4,%d0
        bra.s   .Ltest
.Lone:
        STEREO
.Ltest:
        subq.l  #1,%d0
        bge.s   .Lone
        jmp     0x4000879a

| Test once per track. AND retains the sign bit only if all eight
| counters are negative. On a miss let the entire stock group loop
| run, including its decrement, interpolation and final lane copy.
fl_slew:
        move.l  #0xff00ff00,%d4
        moveq   #8,%d6
        bra.s   .Ltrack
fl_next:
.Ladvance:
        lea     40(%a0),%a0
        subq.l  #1,%d6
        beq.s   .Ldone
.Ltrack:
        move.l  (%a2),%d5
        .irp    off,4,8,12,16,20,24,28
        and.l   \off(%a2),%d5
        .endr
        bpl.s   .Lactive
        lea     32(%a0),%a0
        lea     64(%a1),%a1
        lea     32(%a2),%a2
        moveq   #0,%d5
        bra.s   .Ladvance
.Lactive:
        jmp     0x4000d65c
.Ldone:
        jmp     0x4000d6ce
