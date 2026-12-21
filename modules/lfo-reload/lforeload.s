| LFO RELOAD: the stock LFO reload of the pattern-change Part apply, the same writes in fewer instructions.
|
| 0x40009e00(bank, p) applies a pattern's Part (docs/firmware/PARTS.md). With LFO AUTO CHANGE on (0x80000050) it
| reloads each track's three LFOs from the Part: for every LFO whose TRIG byte is 0, the speed and depth bytes,
| the wave, the multiplier and the start phase, a cleared phase long and, for a designed wave (wave > 10), the
| design's 16 steps and its word. Stock does that in a loop the compiler left recomputing every address each
| pass (~1,930 instructions for 16 tracks); this one walks pointers and writes the same bytes in the same places
| (~1,000). On a pattern loop it runs inside the frame interrupt, on step 1's frame, the frame that comes in late.
|
| The working Part: B = bank*0x9b340 + p*0x18b2 from 0x400e21e0 (the stock arithmetic, base folded into the
| constants below). Every address and stride is the stock routine's own; the comments name the stock register
| each pointer replaces.

        .text
        .globl  lr_reload

| One audio LFO l of the track at a0-a4 (d1 = 10).
        .macro  lfo_a l
        tst.b   \l(%a1)
        bne.s   9f
        move.b  \l(%a0),%d0
        move.b  %d0,\l(%a2)
        lsl.l   #8,%d0
        move.w  %d0,2*\l(%a3)
        move.b  \l+3(%a0),%d0
        move.b  %d0,\l+3(%a2)
        lsl.l   #8,%d0
        move.w  %d0,2*\l+6(%a3)
        .if \l < 2                             | stock clears 0x80000db8+32t for LFO 1 and 2, +4 for LFO 3,
        clr.l   (%a4)                           | then +4 for every LFO
        .endif
        clr.l   4(%a4)
        move.b  \l-27(%a1),\l+32(%a2)
        move.b  \l-3(%a1),\l+56(%a2)
        clr.b   \l+59(%a2)
        mvs.b   \l-24(%a1),%d0
        move.b  %d0,\l+35(%a2)
        cmp.l   %d0,%d1
        bge.s   9f
        moveq   #\l,%d2
        bsr     lr_aslow
9:
        .endm

| One MIDI LFO l of the track at a0-a2 (d1 = 10).
        .macro  lfo_m l
        tst.b   \l(%a1)
        bne.s   9f
        move.b  \l(%a0),\l(%a2)
        move.b  \l+3(%a0),\l+3(%a2)
        move.b  \l-27(%a1),\l+32(%a2)
        move.b  \l-3(%a1),\l+56(%a2)
        clr.b   \l+59(%a2)
        mvs.b   \l-24(%a1),%d0
        move.b  %d0,\l+35(%a2)
        cmp.l   %d0,%d1
        bge.s   9f
        moveq   #\l,%d2
        bsr     lr_mslow
9:
        .endm


| 0x40009ec8 in 0x40009e00, reached only with LFO AUTO CHANGE on (stock's `tst.b 0x80000050` / `beq.w 0x4000a138`
| just before): d6 = bank, d5 = p (kept: 0x4000a138 reads both); displaced `lea 0x80000dbc,%a0` (the stock loop's
| own setup, not needed). Every other register is restored by the stock epilogue.
lr_reload:
        move.l  #0x9b340,%d7
        muls.l  %d6,%d7
        move.l  #0x18b2,%d0
        muls.l  %d5,%d0
        add.l   %d0,%d7                         | d7 = B
        movea.l %d7,%a0
        adda.l  #0x4017107a,%a0                 | values, +24 a track
        movea.l %d7,%a1
        adda.l  #0x4017126d,%a1                 | TRIG bytes, +30 a track
        lea     0x80000816,%a2                  | bytes, +72 a track
        lea     0x80000a5c,%a3                  | words, +64 a track
        lea     0x80000db8,%a4                  | phase longs, +32 a track
        moveq   #0,%d4                          | 3t
        moveq   #8,%d3                          | tracks to go
        moveq   #10,%d1
lr_at:  lfo_a   0
        lfo_a   1
        lfo_a   2
        lea     24(%a0),%a0
        lea     30(%a1),%a1
        lea     72(%a2),%a2
        lea     64(%a3),%a3
        lea     32(%a4),%a4
        addq.l  #3,%d4
        subq.l  #1,%d3
        bne     lr_at

        movea.l %d7,%a0
        adda.l  #0x40171348,%a0                 | values, +32 a track
        movea.l %d7,%a1
        adda.l  #0x40171463,%a1                 | TRIG bytes, +36 a track
        lea     0x46c76dc6,%a2                  | bytes, +68 a track
        moveq   #0,%d4
        moveq   #8,%d3
lr_mt:  lfo_m   0
        lfo_m   1
        lfo_m   2
        lea     32(%a0),%a0
        lea     36(%a1),%a1
        lea     68(%a2),%a2
        addq.l  #3,%d4
        subq.l  #1,%d3
        bne     lr_mt
        jmp     0x4000a138

| A designed wave (wave > 10), d0 = the wave, d2 = l, d4 = 3t, d7 = B: k = wave - 11, g = 3t + l. Audio: the word
| at B+2k+0x401726e2 to 0x80001508+2g, 16 bytes from B+16k+0x40172662 to 0x80001388+16g. MIDI (lr_mslow): the word
| at B+2k+0x40172772 to 0x46c7750c+2g, 16 bytes from B+16k+0x401726f2 to 0x46c7738c+16g. Keeps every register but
| d0, d2, a5 and a6.
lr_aslow:
        lea     lr_atab,%a6
        bra.s   lr_slow
lr_mslow:
        lea     lr_mtab,%a6
lr_slow:
        move.l  %d3,-(%sp)
        add.l   %d4,%d2                         | g
        sub.l   #11,%d0                         | k
        move.l  %d0,%d3
        add.l   %d3,%d3
        add.l   %d7,%d3
        add.l   (%a6)+,%d3
        movea.l %d3,%a5
        move.w  (%a5),%d3                       | the design's word
        movea.l %d2,%a5
        adda.l  %a5,%a5
        adda.l  (%a6)+,%a5
        move.w  %d3,(%a5)
        lsl.l   #4,%d0
        add.l   %d7,%d0
        add.l   (%a6)+,%d0
        movea.l %d0,%a5                         | the design's 16 steps
        lsl.l   #4,%d2
        add.l   (%a6),%d2
        movea.l %d2,%a6
        moveq   #16,%d0
1:      move.b  (%a5)+,(%a6)+
        subq.l  #1,%d0
        bne.s   1b
        move.l  (%sp)+,%d3
        rts

        .align  2
lr_atab: .long  0x401726e2, 0x80001508, 0x40172662, 0x80001388
lr_mtab: .long  0x40172772, 0x46c7750c, 0x401726f2, 0x46c7738c
