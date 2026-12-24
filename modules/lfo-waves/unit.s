| LFO WAVES -- twelve more LFO waveforms on the audio and MIDI tracks.
|
| The LFO engines pick a waveform handler from a table of 32 pointers,
| indexed by the WAVE byte with no bound: the audio table 0x400d6210 and
| the MIDI table 0x400d6290 (docs/firmware/LFO.md section 4). Stock fills
| 0..18 (TRI .. RND, T1 .. T8) and pads 19..31 with SAW's handler. The
| manifest points 19..30 of both at the handlers below, grows WAVE's label
| and icon tables to 31 entries, and raises the counts and bounds that
| stop at 19. Neither engine is detoured.
|
| A handler is called with a0 = the LFO's state record (28 bytes), its
| phase at 0(a0) and d0 non-zero when the LFO restarts (a trig, or a wrap
| in a mode that restarts). One cycle is 0x800000 phase units; a ONE or
| HALF mode parks the phase at 0x800000 or 0x400000. The handler writes
| its value to 4(a0), -0x800000 .. +0x800000, and may change d0, d1 and a1
| only, as stock's handlers do.
|
| The random waveforms keep their state where stock RND keeps its own,
| in the record's 12(a0), 16(a0) and 20(a0): the segment drawn for (with
| LW_TAG in the top byte, so a record stock RND left behind is taken as a
| restart), the value before and the value now. Values are drawn from one
| generator for every LFO, so no two LFOs follow the same sequence.

        .text
        .global lw_sin, lw_srnd, lw_utri, lw_ntri, lw_usin, lw_nsin
        .global lw_usaw, lw_nsaw, lw_usqr, lw_nsqr, lw_urnd, lw_nrnd
        .global lw_lbl_sin, lw_lbl_srnd, lw_lbl_utri, lw_lbl_ntri, lw_lbl_usin, lw_lbl_nsin, lw_lbl_usaw, lw_lbl_nsaw, lw_lbl_usqr, lw_lbl_nsqr, lw_lbl_urnd, lw_lbl_nrnd
        .global lw_ic_sin, lw_ic_srnd, lw_ic_utri, lw_ic_ntri, lw_ic_usin, lw_ic_nsin, lw_ic_usaw, lw_ic_nsaw, lw_ic_usqr, lw_ic_nsqr, lw_ic_urnd, lw_ic_nrnd
        .global lw_sine, lw_seed, lw_labels, lw_icons

        .equ    FULL, 0x800000          | one cycle of phase; full scale of a value
        .equ    HALF, 0x400000
        .equ    LW_TAG, 0x4c000000      | 'L' in a segment word this module wrote
        | sin(pi/2 x) ~ x (C1 - x^2 (C3 - x^2 C5)), x in Q15: C1 = pi/2, and C3, C5
        | chosen so the quarter ends at exactly 1 with a flat top. Error under
        | 0.05 % of full scale.
        .equ    C1, 51472
        .equ    C3, 21024
        .equ    C5, 2320

| Save and restore d2-d4 (the lea-framed form: TRAPS.md trap-cf-frame).
.macro  SAVE
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
.endm
.macro  RESTORE
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
.endm

| d1 = the phase, clamped to 0 .. FULL. Uses d0.
.macro  PHASE
        move.l  (%a0),%d1
        move.l  #FULL,%d0
        cmp.l   %d0,%d1
        bls.s   .Lph\@
        move.l  %d0,%d1
.Lph\@:
.endm

| 4(a0) = d1, or -d1 for a negative one-sided waveform (\neg = 1).
.macro  STORE neg
.if \neg
        neg.l   %d1
.endif
        move.l  %d1,4(%a0)
.endm

| lw_sine: d1 = a phase (taken modulo FULL) -> d1 = sin(2 pi phase / FULL) x FULL.
| Uses d0 and d2-d4; the caller saves d2-d4.
lw_sine:
        andi.l  #0x7fffff,%d1
        move.l  %d1,%d2
        moveq   #21,%d0
        lsr.l   %d0,%d2                 | quadrant 0..3
        andi.l  #0x1fffff,%d1
        lsr.l   #6,%d1                  | x, Q15
        btst    #0,%d2
        beq.s   1f
        neg.l   %d1
        addi.l  #32768,%d1              | a falling quadrant reads 1 - x
1:      moveq   #15,%d4
        move.l  %d1,%d3
        muls.l  %d1,%d3
        asr.l   %d4,%d3                 | x^2
        move.l  #C5,%d0
        muls.l  %d3,%d0
        asr.l   %d4,%d0
        neg.l   %d0
        addi.l  #C3,%d0                 | C3 - x^2 C5
        muls.l  %d3,%d0
        asr.l   %d4,%d0
        neg.l   %d0
        addi.l  #C1,%d0                 | C1 - x^2 (C3 - x^2 C5)
        muls.l  %d1,%d0
        asr.l   %d4,%d0                 | sin(pi/2 x), Q15
        lsl.l   #8,%d0                  | x FULL
        btst    #1,%d2
        beq.s   2f
        neg.l   %d0                     | the second half cycle is below
2:      move.l  %d0,%d1
        rts

| SIN: a sine, from the knob's value upwards first.
lw_sin:
        SAVE
        move.l  (%a0),%d1
        jsr     (lw_sine).l
        STORE   0
        RESTORE
        rts

| +SIN / -SIN: (1 - cos) / 2, from the knob's value to full depth at the
| middle of the cycle and back.
.macro  USIN neg
        SAVE
        PHASE
        addi.l  #HALF/2,%d1             | cos(x) = sin(x + a quarter)
        jsr     (lw_sine).l
        neg.l   %d1
        addi.l  #FULL,%d1
        asr.l   #1,%d1
        STORE   \neg
        RESTORE
        rts
.endm
lw_usin:        USIN 0
lw_nsin:        USIN 1

| +TRI / -TRI: a straight line to full depth at the middle and back.
.macro  UTRI neg
        PHASE
        cmpi.l  #HALF,%d1
        bls.s   1f
        neg.l   %d1
        addi.l  #FULL,%d1               | the second half falls
1:      add.l   %d1,%d1
        STORE   \neg
        rts
.endm
lw_utri:        UTRI 0
lw_ntri:        UTRI 1

| +SAW / -SAW: a straight line from the knob's value to full depth over the
| cycle, then back at once.
.macro  USAW neg
        PHASE
        STORE   \neg
        rts
.endm
lw_usaw:        USAW 0
lw_nsaw:        USAW 1

| +SQR / -SQR: full depth for the first half of the cycle, the knob's value
| for the second.
.macro  USQR neg
        PHASE
        cmpi.l  #HALF,%d1
        bcs.s   1f
        moveq   #0,%d1
        bra.s   2f
1:      move.l  #FULL,%d1
2:      STORE   \neg
        rts
.endm
lw_usqr:        USQR 0
lw_nsqr:        USQR 1

| lw_step: draws a new value at each sixteenth of the cycle, as stock RND
| does, and at a restart (d4 non-zero). Leaves 16(a0) the value before,
| 20(a0) the value now, d1 the phase. Uses d0, d2, d3 and a1; the caller
| saves d2-d4.
lw_step:
        PHASE
        move.l  %d1,%d2
        moveq   #19,%d3
        lsr.l   %d3,%d2
        addi.l  #LW_TAG,%d2             | the segment, tagged
        move.l  12(%a0),%d3
        andi.l  #0xff000000,%d3
        cmpi.l  #LW_TAG,%d3
        beq.s   1f
        jsr     (lw_draw).l                 | not ours (stock RND's, or new): two fresh values
        move.l  %d3,20(%a0)
        bra.s   2f
1:      tst.l   %d4
        bne.s   2f
        cmp.l   12(%a0),%d2
        beq.s   3f                      | the same sixteenth
2:      move.l  %d2,12(%a0)
        move.l  20(%a0),16(%a0)
        jsr     (lw_draw).l
        move.l  %d3,20(%a0)
3:      rts

| lw_draw: d3 = the next value of the shared generator, -FULL .. FULL - 1.
| Uses d0, d3 and a1.
lw_draw:
        lea     lw_seed,%a1
        move.l  (%a1),%d3
        move.l  #1664525,%d0
        muls.l  %d0,%d3
        addi.l  #1013904223,%d3
        move.l  %d3,(%a1)
        lsr.l   #8,%d3
        subi.l  #FULL,%d3
        rts

| +RND / -RND: stock RND's steps, one-sided.
.macro  URND neg
        SAVE
        move.l  %d0,%d4                 | the restart flag
        jsr     (lw_step).l
        move.l  20(%a0),%d1
        addi.l  #FULL,%d1
        asr.l   #1,%d1
        STORE   \neg
        RESTORE
        rts
.endm
lw_urnd:        URND 0
lw_nrnd:        URND 1

| SRND: a smooth random. It glides from the value before to the value now
| over each sixteenth of the cycle, along a smoothstep, so it never jumps.
lw_srnd:
        SAVE
        move.l  %d0,%d4                 | the restart flag
        jsr     (lw_step).l
        andi.l  #0x7ffff,%d1            | where in the sixteenth
        lsr.l   #4,%d1                  | f, Q15
        move.l  %d1,%d2
        mulu.l  %d1,%d2
        moveq   #15,%d3
        lsr.l   %d3,%d2                 | f^2
        add.l   %d1,%d1
        neg.l   %d1
        addi.l  #3*32768,%d1            | 3 - 2 f
        mulu.l  %d2,%d1
        lsr.l   %d3,%d1                 | s = f^2 (3 - 2 f), Q15
        move.l  20(%a0),%d0
        move.l  16(%a0),%d2
        sub.l   %d2,%d0                 | now - before
        moveq   #9,%d3
        asr.l   %d3,%d0
        muls.l  %d1,%d0
        moveq   #6,%d3
        asr.l   %d3,%d0
        add.l   %d2,%d0                 | before + (now - before) s
        move.l  %d0,4(%a0)
        RESTORE
        rts

| WAVE's label and icon tables, 31 entries each: stock's 19 (their stock
| addresses, the gates compare them with the image's) and this module's 12.
| The formatter's and the widget's `lea`s are pointed here.
        .balign 4
lw_labels:
        .long   0x400a73f0, 0x400b4f2f, 0x400a73f5, 0x400b4f34   | TRI ITRI SAW ISAW
        .long   0x400a73fa, 0x400b4f39, 0x400a73ff, 0x400b4f3e   | SQR ISQR EXP IEXP
        .long   0x400a7404, 0x400b4f43, 0x400a7409, 0x400a740e   | RMP IRMP RND T1
        .long   0x400a7413, 0x400a7418, 0x400a741d, 0x400a7422   | T2 T3 T4 T5
        .long   0x400a7427, 0x400a742c, 0x400a7431   | T6 T7 T8
        .long   lw_lbl_sin, lw_lbl_srnd, lw_lbl_utri, lw_lbl_ntri, lw_lbl_usin, lw_lbl_nsin
        .long   lw_lbl_usaw, lw_lbl_nsaw, lw_lbl_usqr, lw_lbl_nsqr, lw_lbl_urnd, lw_lbl_nrnd
lw_icons:
        .long   0x400bde5a, 0x400bde6e, 0x400bde82, 0x400bde96   | TRI ITRI SAW ISAW
        .long   0x400bdeaa, 0x400bdebe, 0x400bded2, 0x400bdee6   | SQR ISQR EXP IEXP
        .long   0x400bdefa, 0x400bdf0e, 0x400bdf22, 0x400bb9d0   | RMP IRMP RND T1
        .long   0x400bb9e4, 0x400bb9f8, 0x400bba0c, 0x400bba20   | T2 T3 T4 T5
        .long   0x400bba34, 0x400bba48, 0x400bba5c   | T6 T7 T8
        .long   lw_ic_sin, lw_ic_srnd, lw_ic_utri, lw_ic_ntri, lw_ic_usin, lw_ic_nsin
        .long   lw_ic_usaw, lw_ic_nsaw, lw_ic_usqr, lw_ic_nsqr, lw_ic_urnd, lw_ic_nrnd

| WAVE 19..30's labels.
lw_lbl_sin:
        .asciz  "SIN"
lw_lbl_srnd:
        .asciz  "SRND"
lw_lbl_utri:
        .asciz  "+TRI"
lw_lbl_ntri:
        .asciz  "-TRI"
lw_lbl_usin:
        .asciz  "+SIN"
lw_lbl_nsin:
        .asciz  "-SIN"
lw_lbl_usaw:
        .asciz  "+SAW"
lw_lbl_nsaw:
        .asciz  "-SAW"
lw_lbl_usqr:
        .asciz  "+SQR"
lw_lbl_nsqr:
        .asciz  "-SQR"
lw_lbl_urnd:
        .asciz  "+RND"
lw_lbl_nrnd:
        .asciz  "-RND"

        .balign 4
| WAVE 19..30's icon records for the WAVE widget (0x400468e4), as
| stock's: width 17, height 9, 1, the bitmap, the mask. A bitmap is 17 columns
| of one long each, bit 23 the top row and bit 31 the bottom (TRAPS.md trap-icon-bit31).
lw_ic_sin:
        .long   17, 9, 1, lw_bm_sin, lw_mask
lw_ic_srnd:
        .long   17, 9, 1, lw_bm_srnd, lw_mask
lw_ic_utri:
        .long   17, 9, 1, lw_bm_utri, lw_mask
lw_ic_ntri:
        .long   17, 9, 1, lw_bm_ntri, lw_mask
lw_ic_usin:
        .long   17, 9, 1, lw_bm_usin, lw_mask
lw_ic_nsin:
        .long   17, 9, 1, lw_bm_nsin, lw_mask
lw_ic_usaw:
        .long   17, 9, 1, lw_bm_usaw, lw_mask
lw_ic_nsaw:
        .long   17, 9, 1, lw_bm_nsaw, lw_mask
lw_ic_usqr:
        .long   17, 9, 1, lw_bm_usqr, lw_mask
lw_ic_nsqr:
        .long   17, 9, 1, lw_bm_nsqr, lw_mask
lw_ic_urnd:
        .long   17, 9, 1, lw_bm_urnd, lw_mask
lw_ic_nrnd:
        .long   17, 9, 1, lw_bm_nrnd, lw_mask
lw_mask:
        .rept   17
        .long   0xff800000
        .endr

| SIN
|   ...###...........
|   ..#...#..........
|   .#.....#.........
|   .#......#........
|   #.......#.......#
|   .........#......#
|   .........#.....#.
|   ..........#...#..
|   ...........###...
lw_bm_sin:
        .long   0x08000000, 0x06000000, 0x01000000, 0x00800000, 0x00800000, 0x00800000
        .long   0x01000000, 0x02000000, 0x0c000000, 0x30000000, 0x40000000, 0x80000000
        .long   0x80000000, 0x80000000, 0x40000000, 0x20000000, 0x18000000
| SRND
|   .................
|   ...............##
|   ...###........#..
|   ..#...#.......#..
|   .#.....#.....#...
|   #.......#...#....
|   .........###.....
|   .................
|   .................
lw_bm_srnd:
        .long   0x10000000, 0x08000000, 0x04000000, 0x02000000, 0x02000000, 0x02000000
        .long   0x04000000, 0x08000000, 0x10000000, 0x20000000, 0x20000000, 0x20000000
        .long   0x10000000, 0x08000000, 0x06000000, 0x01000000, 0x01000000
| +TRI
|   ........#........
|   .......#.#.......
|   ......#...#......
|   .....#.....#.....
|   ....#.......#....
|   ...#.........#...
|   ..#...........#..
|   .#.............#.
|   #...............#
lw_bm_utri:
        .long   0x80000000, 0x40000000, 0x20000000, 0x10000000, 0x08000000, 0x04000000
        .long   0x02000000, 0x01000000, 0x00800000, 0x01000000, 0x02000000, 0x04000000
        .long   0x08000000, 0x10000000, 0x20000000, 0x40000000, 0x80000000
| -TRI
|   #...............#
|   .#.............#.
|   ..#...........#..
|   ...#.........#...
|   ....#.......#....
|   .....#.....#.....
|   ......#...#......
|   .......#.#.......
|   ........#........
lw_bm_ntri:
        .long   0x00800000, 0x01000000, 0x02000000, 0x04000000, 0x08000000, 0x10000000
        .long   0x20000000, 0x40000000, 0x80000000, 0x40000000, 0x20000000, 0x10000000
        .long   0x08000000, 0x04000000, 0x02000000, 0x01000000, 0x00800000
| +SIN
|   .......###.......
|   ......#...#......
|   .....#.....#.....
|   .....#......#....
|   ....#.......#....
|   ....#........#...
|   ...#.........#...
|   ..#...........#..
|   ##.............##
lw_bm_usin:
        .long   0x80000000, 0x80000000, 0x40000000, 0x20000000, 0x18000000, 0x06000000
        .long   0x01000000, 0x00800000, 0x00800000, 0x00800000, 0x01000000, 0x02000000
        .long   0x0c000000, 0x30000000, 0x40000000, 0x80000000, 0x80000000
| -SIN
|   ##.............##
|   ..#...........#..
|   ...#.........#...
|   ....#........#...
|   ....#.......#....
|   .....#......#....
|   .....#.....#.....
|   ......#...#......
|   .......###.......
lw_bm_nsin:
        .long   0x00800000, 0x00800000, 0x01000000, 0x02000000, 0x0c000000, 0x30000000
        .long   0x40000000, 0x80000000, 0x80000000, 0x80000000, 0x40000000, 0x20000000
        .long   0x18000000, 0x06000000, 0x01000000, 0x00800000, 0x00800000
| +SAW
|   ...............##
|   .............##.#
|   ...........##...#
|   .........##.....#
|   .......##.......#
|   .....##.........#
|   ...##...........#
|   .##.............#
|   #...............#
lw_bm_usaw:
        .long   0x80000000, 0x40000000, 0x40000000, 0x20000000, 0x20000000, 0x10000000
        .long   0x10000000, 0x08000000, 0x08000000, 0x04000000, 0x04000000, 0x02000000
        .long   0x02000000, 0x01000000, 0x01000000, 0x00800000, 0xff800000
| -SAW
|   #...............#
|   .##.............#
|   ...##...........#
|   .....##.........#
|   .......##.......#
|   .........##.....#
|   ...........##...#
|   .............##.#
|   ...............##
lw_bm_nsaw:
        .long   0x00800000, 0x01000000, 0x01000000, 0x02000000, 0x02000000, 0x04000000
        .long   0x04000000, 0x08000000, 0x08000000, 0x10000000, 0x10000000, 0x20000000
        .long   0x20000000, 0x40000000, 0x40000000, 0x80000000, 0xff800000
| +SQR
|   .#########.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   ##.......########
lw_bm_usqr:
        .long   0x80000000, 0xff800000, 0x00800000, 0x00800000, 0x00800000, 0x00800000
        .long   0x00800000, 0x00800000, 0x00800000, 0xff800000, 0x80000000, 0x80000000
        .long   0x80000000, 0x80000000, 0x80000000, 0x80000000, 0x80000000
| -SQR
|   ##.......########
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#.......#.......
|   .#########.......
lw_bm_nsqr:
        .long   0x00800000, 0xff800000, 0x80000000, 0x80000000, 0x80000000, 0x80000000
        .long   0x80000000, 0x80000000, 0x80000000, 0xff800000, 0x00800000, 0x00800000
        .long   0x00800000, 0x00800000, 0x00800000, 0x00800000, 0x00800000
| +RND
|   ........#####....
|   ........#...#....
|   .#####..#...#....
|   .#...#..#...#....
|   .#...#..#...####.
|   .#...#..#......#.
|   .#...####......#.
|   .#.............##
|   ##...............
lw_bm_urnd:
        .long   0x80000000, 0xfe000000, 0x02000000, 0x02000000, 0x02000000, 0x3e000000
        .long   0x20000000, 0x20000000, 0x3f800000, 0x00800000, 0x00800000, 0x00800000
        .long   0x0f800000, 0x08000000, 0x08000000, 0x78000000, 0x40000000
| -RND
|   ##...............
|   .#.............##
|   .#...####......#.
|   .#...#..#......#.
|   .#...#..#...####.
|   .#...#..#...#....
|   .#####..#...#....
|   ........#...#....
|   ........#####....
lw_bm_nrnd:
        .long   0x00800000, 0x3f800000, 0x20000000, 0x20000000, 0x20000000, 0x3e000000
        .long   0x02000000, 0x02000000, 0xfe000000, 0x80000000, 0x80000000, 0x80000000
        .long   0xf8000000, 0x08000000, 0x08000000, 0x0f000000, 0x01000000

        .data
        .balign 4
lw_seed:
        .long   0x2545f491              | the generator's state
