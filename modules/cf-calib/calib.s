| CF CALIB (measurement only, never shipped): time ten small kernels on DMA timer 3, one kernel a frame.
|
| Each kernel is 32 operations of one kind, straight-line, timed between two reads of DTCN3 (132 MHz)
| with the interrupt mask at 7, so nothing nests inside a timing. The same image runs under the port, where
| every instruction is one step, and on a unit, where the kernels' memory classes cost what they cost: the
| ratio per kernel is the unit's price of that class against the port's.
|
| Kernels (k): 0 EMPTY two timer reads and nothing between (the overhead every other kernel includes);
| 1 ALU register adds; 2 BRANCH taken forward branches (statically predicted not taken); 3 HIT loads from
| a line just read; 4 MISS loads one per 16-byte line, every line pushed out of the data cache first;
| 5 MSEQ loads every 4 bytes over 8 such lines (one fill, three hits); 6 MST stores one per pushed line
| (copyback); 7 UNC loads through the uncached alias; 8 UNCST stores through it; 9 SRAM loads from the
| on-chip SRAM at 0x80000000.
|
| Reported in DL_DIAG (USB 0xc0/0x57 block 3, 16 longs; DLPUMP's block, so never beside DLPUMP):
| longs 0-9 the sum of kernel k's ticks; longs 10-14 the minimum of kernels 2j (high word) and 2j+1 (low
| word); long 15 the rounds completed, written last (one round = ten frames, one kernel each).
|
| Reached from the frame interrupt's jsr 0x40004bd4 (0x4000d0e4): the wrapper runs one kernel, puts every
| register back, and jumps on to 0x40004bd4 with the caller's return address still on the stack.

        .set    DTCN3,    0xfc07c00c
        .set    UNCACHED, 0x08000000
        .set    SRAM,     0x80000000
        .set    NK,       10

        .macro  T0                              | start a timing: mask 7, read the counter
        move.w  #0x2700,%sr
        move.l  DTCN3,%d6
        .endm

        .macro  T1                              | end it: d6 = ticks
        move.l  DTCN3,%d0
        sub.l   %d6,%d0
        move.l  %d0,%d6
        .endm

        .text
| CF CALIB FLEX's two entries: the frame interrupt's jsr only arms (cal_e); the first FLEX renderer call
| after it runs the kernel (cal_f, the kind table's renderer entry), so the kernels time while voices play.
        .globl  cal_e, cal_f
cal_e:
        move.l  %d0,-(%sp)
        moveq   #1,%d0
        move.l  %d0,cal_arm
        move.l  (%sp)+,%d0
        jmp     0x40004bd4
cal_f:
        tst.l   cal_arm
        beq.s   9f
        clr.l   cal_arm
        pea     0x40004008                      | cal_run returns into the renderer, arguments untouched
        bra.s   cal_run
9:      jmp     0x40004008

        .globl  cal_w
cal_w:
        pea     0x40004bd4                      | cal_run returns into the stock routine
cal_run:
        lea     -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        move.w  %sr,%d7                         | the caller's mask, put back after the timing
        move.l  cal_k,%d0
        lsl.l   #2,%d0
        lea     cal_tab,%a0
        move.l  (%a0,%d0.l),%a0
        jsr     (%a0)                           | the kernel; returns ticks in d6, mask restored
        move.l  cal_k,%d0                       | sum
        lea     DL_DIAG,%a1
        move.l  %d0,%d1
        lsl.l   #2,%d1
        add.l   %d6,(%a1,%d1.l)
        move.l  %d0,%d1                         | minimum: long 10 + k/2, high word for even k
        lsr.l   #1,%d1
        add.l   #10,%d1
        lsl.l   #2,%d1
        lea     (%a1,%d1.l),%a2
        btst    #0,%d0
        bne.s   1f
        moveq   #0,%d2
        move.w  (%a2),%d2
        cmp.l   %d2,%d6
        bcc.s   2f
        move.w  %d6,(%a2)
        bra.s   2f
1:      moveq   #0,%d2
        move.w  2(%a2),%d2
        cmp.l   %d2,%d6
        bcc.s   2f
        move.w  %d6,2(%a2)
2:      addq.l  #1,%d0                          | next kernel; a round ends after the last
        moveq   #NK,%d1
        cmp.l   %d1,%d0
        bne.s   3f
        moveq   #0,%d0
        addq.l  #1,60(%a1)
        move.l  cal_off,%d1                     | the next window of the cold buffer
        add.l   #512,%d1
        and.l   #4095,%d1
        move.l  %d1,cal_off
3:      move.l  %d0,cal_k
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea     60(%sp),%sp
        rts                                     | into the routine pushed above, with the caller's return beneath

| ---- the kernels: d7 holds the caller's sr; each ends with d6 = ticks and sr = d7 ----

k_empty:
        T0
        T1
        move.w  %d7,%sr
        rts

k_alu:
        moveq   #1,%d1
        T0
        .rept   32
        add.l   %d1,%d2
        .endr
        T1
        move.w  %d7,%sr
        rts

k_branch:
        moveq   #1,%d1                          | Z clear: every bne is taken
        T0
        .rept   32
        bne.s   .+2+2
        nop                                     | jumped over
        .endr
        T1
        move.w  %d7,%sr
        rts

k_hit:
        lea     cal_hot,%a0
        moveq   #8,%d2                          | warm the eight lines (untimed)
4:      move.l  (%a0),%d1
        lea     16(%a0),%a0
        subq.l  #1,%d2
        bne.s   4b
        lea     cal_hot,%a0
        T0
        .rept   32
        move.l  (%a0)+,%d1
        .endr
        T1
        move.w  %d7,%sr
        rts

| a0 = this round's 512-byte window of the cold buffer, its 32 lines pushed out of the data cache
cold:
        lea     cal_cold,%a0
        add.l   cal_off,%a0
        move.l  %a0,%a1
        moveq   #32,%d2
5:      cpushl  %dc,(%a1)
        lea     16(%a1),%a1
        subq.l  #1,%d2
        bne.s   5b
        rts

k_miss:
        bsr     cold
        T0
        .set    o, 0
        .rept   32
        move.l  o(%a0),%d1
        .set    o, o + 16
        .endr
        T1
        move.w  %d7,%sr
        rts

k_mseq:
        bsr     cold
        T0
        .rept   32
        move.l  (%a0)+,%d1
        .endr
        T1
        move.w  %d7,%sr
        rts

k_mst:
        bsr     cold
        T0
        .set    o, 0
        .rept   32
        move.l  %d1,o(%a0)
        .set    o, o + 16
        .endr
        T1
        move.w  %d7,%sr
        rts

k_unc:
        lea     cal_cold+UNCACHED,%a0
        add.l   cal_off,%a0
        T0
        .set    o, 0
        .rept   32
        move.l  o(%a0),%d1
        .set    o, o + 16
        .endr
        T1
        move.w  %d7,%sr
        rts

k_uncst:
        lea     cal_cold+UNCACHED,%a0
        add.l   cal_off,%a0
        T0
        .set    o, 0
        .rept   32
        move.l  %d1,o(%a0)
        .set    o, o + 16
        .endr
        T1
        move.w  %d7,%sr
        rts

k_sram:
        lea     SRAM,%a0
        T0
        .rept   32
        move.l  (%a0)+,%d1
        .endr
        T1
        move.w  %d7,%sr
        rts

        .data
        .balign 4
cal_tab:
        .long   k_empty, k_alu, k_branch, k_hit, k_miss, k_mseq, k_mst, k_unc, k_uncst, k_sram
        .globl  DL_DIAG
DL_DIAG:
        .fill   10, 4, 0                        | sums
        .fill   5, 4, 0xffffffff                | minimums, two to a long
        .long   0                               | rounds
cal_k:  .long   0
cal_arm: .long  0
cal_off: .long  0
cal_hot: .fill  32, 4, 0

        .bss
        .balign 16
cal_cold:
        .skip   4096
