| LFO PHASE SMOOTH LOCKS: stock's step builder tells LFO PHASE SMOOTH each
| step a track builds (its page.c, lp_lk_built, which hands the step built
| before to PAGES' locks: a step starts as the tick builds the next one).
|
| 0x4009d1e8(track, bank, pattern, step, n), the builder's entry, reached
| from the sequencer tick's audio pass and from the rebuild. Displaced:
| lea -104(%sp),%sp ; moveml %d2-%d7/%a2-%fp,%sp@ (8). The builder is entered
| with every register as its caller left it.
        .text
        .globl  lpl_built
lpl_built:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  36(%sp),-(%sp)          | the builder's arguments are at 20(%sp): n (-1 from the rebuild),
        move.l  36(%sp),-(%sp)          | step,
        move.l  36(%sp),-(%sp)          | pattern,
        move.l  36(%sp),-(%sp)          | bank,
        move.l  36(%sp),-(%sp)          | track
        jsr     lp_lk_built             | (track, bank, pattern, step, n)
        lea     20(%sp),%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        lea     -104(%sp),%sp           | displaced
        movem.l %d2-%d7/%a2-%fp,(%sp)
        jmp     0x4009d1f0
