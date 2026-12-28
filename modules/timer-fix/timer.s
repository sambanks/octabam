| Stock's soft timers: 32 slots of 16 bytes {period, due, callback, next} at
| 0x460d5a28, linked from 0x460d1e08 in order of due time. TIMER 0x40031a0c
| takes the first slot whose callback is 0; UNTIMER 0x40031abc clears a slot's
| callback and unlinks it if the list holds it.
|
| Stock's tick (0x40031970) runs the head's callback while its slot is still
| linked, then reads that slot's next pointer as the new head. A callback that
| cancels its own timer has cleared that pointer, so every other timer is lost.
        .text
        .set    TICKS,      0x460d1e0c
        .set    HEAD,       0x460d1e08
        .set    TAP_SLOT,   0x400bb504          | tap tempo's timer slot, -1 for none
        .set    UNTIMER,    0x40031abc

| tf_tick: from 0x40031972, a2 already pushed. The due slot leaves the list
| before its callback runs, so the callback can cancel or start any timer. The
| slot goes back unless it was cancelled, or TIMER has already linked it again.
        .globl  tf_tick
tf_tick:
        addq.l  #1,TICKS                        | displaced
tf_next:
        move.l  HEAD,%a2
        tst.l   %a2
        beq.s   tf_done
        move.l  TICKS,%d0
        cmp.l   4(%a2),%d0
        bne.s   tf_done
        move.l  12(%a2),%d0
        move.l  %d0,HEAD
        clr.l   12(%a2)
        move.l  8(%a2),%a0
        tst.l   %a0
        beq.s   tf_next
        jsr     (%a0)
        tst.l   8(%a2)
        beq.s   tf_next                         | cancelled
        move.l  HEAD,%a0
tf_find:
        tst.l   %a0
        beq.s   tf_link
        cmp.l   %a0,%a2
        beq.s   tf_next                         | the callback started a timer in this slot
        move.l  12(%a0),%a0
        bra.s   tf_find
tf_link:
        move.l  (%a2),%d0
        add.l   %d0,4(%a2)
        move.l  4(%a2),%d0
        sub.l   %a1,%a1                         | a1 = the slot before, 0 at the head
        move.l  HEAD,%a0
tf_walk:
        tst.l   %a0
        beq.s   tf_put
        cmp.l   4(%a0),%d0
        bcs.s   tf_put                          | equal due times keep their order, as stock's
        move.l  %a0,%a1
        move.l  12(%a0),%a0
        bra.s   tf_walk
tf_put:
        move.l  %a0,12(%a2)
        tst.l   %a1
        beq.s   tf_head
        move.l  %a2,12(%a1)
        bra.w   tf_next
tf_head:
        move.l  %a2,HEAD
        bra.w   tf_next
tf_done:
        move.l  (%sp)+,%a2
        rts

| tf_tap: in place of the UNTIMER call at 0x400568be, where the tap tempo
| window closes. Stock keeps the freed slot's number, and the next tap cancels
| whichever timer has taken the slot since.
        .globl  tf_tap
tf_tap:
        moveq   #-1,%d0
        move.l  %d0,TAP_SLOT
        jmp     UNTIMER
