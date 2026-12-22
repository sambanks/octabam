| Stock has already loaded the upper halves of step and period in d2/d3
| and the 64-bit remainder in d0:d1. When step = period and the remainder
| is in [0,period), every subtraction borrows and one addition restores
| the remainder exactly. Limit this shortcut to unsigned 32-bit inputs.
| Rejoin at stock's counter decrement with 0 to get the same flags, d4
| and stores as the final iteration. Preserve the fractional path intact.
        .text
        .macro  ADVANCE name, op, resume
        .global \name
\name:
        move.l  %d2,%d4
        or.l    %d3,%d4
        or.l    %d0,%d4
        bne.s   1f
        move.l  140(%a2),%d4
        cmp.l   132(%a2),%d4
        bne.s   1f
        cmp.l   %d4,%d1
        bcc.s   1f
        move.l  20(%a6),%d4
        ble.s   2f
        \op     %d4,68(%a2)
        moveq   #0,%d4
        bra.s   2f
1:      move.l  20(%a6),%d4
2:      jmp     \resume
        .endm
        ADVANCE advance_fwd, add.l, 0x400088a4
        ADVANCE advance_rev, sub.l, 0x40008e7a
