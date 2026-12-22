| Stock packs six pairs at a4, then nine at a5. A zero delta
| leaves the corresponding halfword unchanged. Run the last pair
| through stock so the exit registers, lookahead read and ramp
| update match. d0 counts groups, d1 pairs, a3 the 32-byte record.
        .text
        .global sl_entry
sl_entry:
        move.l  %a4,%a1
        move.l  (%a3),%d1
        or.l    4(%a3),%d1
        or.l    8(%a3),%d1
        or.l    12(%a3),%d1
        or.l    16(%a3),%d1
        or.l    20(%a3),%d1
        or.l    24(%a3),%d1
        or.l    28(%a3),%d1
        bne.s   1f
        lea     28(%a3),%a3
        lea     32(%a5),%a1
        mvz.w   (%a3)+,%d4
        subq.l  #1,%d0
        moveq   #1,%d1
        jmp     0x4000cc02
1:      mvz.w   (%a3)+,%d4
        moveq   #6,%d1
        jmp     0x4000cc02
