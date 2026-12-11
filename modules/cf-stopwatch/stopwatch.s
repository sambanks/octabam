| CF STOPWATCH (measurement only, never shipped): time five calls the frame interrupt makes, on the unit.
|
| Each wrapped call keeps {count, sum, max} of its duration on DMA timer 3 (132 MHz, the counter LOAD METER
| reads), in DL_DIAG (USB 0xc0/0x57 block 3, 16 longs; DLPUMP's block, so never beside DLPUMP).
| Slots: 0 the FLEX renderer (kind table 0x400d6438), 1 jsr 0x4001c9b0 (0x4000ab08, the interrupt's
| first call), 2 jsr 0x400208d4 (0x4000cae2), 3 jsr 0x40004db8 (0x4000d0de), 4 jsr 0x40004bd4 (0x4000d0e4).
| Long 15 counts the reads' torn guard: it is the sum of slot 0's count, written last.
|
| A wrapper pops the caller's return into its own cell, so the callee finds its stack arguments where the
| caller left them, and every register as the caller set it. d0/d1 are kept across the timing. The callee's
| condition codes are not kept: none of the five sites reads them (each is followed by a move or tst).
| Not reentrant per slot: the frame interrupt does not nest in itself.

        .set    DTCN3,  0xfc07c00c

        .macro  WRAP n, target
        .globl  sw_w\n
sw_w\n:
        move.l  (%sp)+,sw_ret+4*\n
        move.l  %d0,sw_sv0
        move.l  DTCN3,%d0
        move.l  %d0,sw_t0+4*\n
        move.l  sw_sv0,%d0
        jsr     \target
        move.l  %d1,sw_sv1
        move.l  DTCN3,%d1
        sub.l   sw_t0+4*\n,%d1
        add.l   %d1,DL_DIAG+12*\n+4
        cmp.l   DL_DIAG+12*\n+8,%d1
        bls.s   1f
        move.l  %d1,DL_DIAG+12*\n+8
1:      addq.l  #1,DL_DIAG+12*\n
        move.l  sw_sv1,%d1
        move.l  sw_ret+4*\n,-(%sp)
        rts
        .endm

        .text
        WRAP    0, 0x40004008
        WRAP    1, 0x4001c9b0
        WRAP    2, 0x400208d4
        WRAP    3, 0x40004db8
        WRAP    4, 0x40004bd4

        .data
        .balign 4
        .globl  DL_DIAG
DL_DIAG:
        .fill   16, 4, 0
sw_ret: .fill   5, 4, 0
sw_t0:  .fill   5, 4, 0
sw_sv0: .long   0
sw_sv1: .long   0
