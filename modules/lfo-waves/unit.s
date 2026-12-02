| LFO WAVES -- twelve more LFO waveforms on the audio and MIDI tracks: SIN,
| SRND (a smooth random) and five shapes that stay on one side of zero,
| each as an up (+) and a down (-) value: TRI, SIN, SAW, SQR and RND.
|
| Both LFO engines pick a waveform's handler from a table of 32 pointers
| (audio 0x400d6210, MIDI 0x400d6290) of which stock fills 19. The manifest
| writes these handlers into entries 19..30 of both, raises both pages'
| WAVE count 19 -> 31, detours the WAVE formatter for the labels, and gives
| the WAVE knob's widget twelve more icons (the end of this file).
|
| A handler is called as stock's are: a0 = the LFO's state record, d0 not
| zero on the pass the LFO wrapped or was restarted by a trig. It reads the
| phase at (a0) and writes its output to 4(a0); it may change d0, d1, a0
| and a1 only. The phase runs 0..0x7fffff over a cycle and rests at
| 0x800000 (TRIG = ONE, done) or 0x400000 (HALF, done). The output is a
| signed long, full scale 0x800000. 12, 16 and 20(a0) are stock RND's: the
| step (phase >> 19, 16 to the cycle) it last drew on and its generator's
| last two words. SRND, +RND and -RND use them the same way, so an LFO
| moved between the four keeps one sequence.

        .text
        .global lw_sin, lw_srnd, lw_utri, lw_ntri, lw_usin, lw_nsin, lw_usaw, lw_nsaw
        .global lw_usqr, lw_nsqr, lw_urnd, lw_nrnd, lw_format, lw_icons

        .equ    SPRINTF, 0x40013a08
        .equ    FULL, 0x800000          | full scale, and the phase's cycle
        .equ    HALF, 0x400000
        .equ    FIRST, 19               | the first WAVE value that is ours
        .equ    WAVES, 12

| d0 = a half cycle's position, 0..HALF-1 -> d0 = that half of a sine,
| 0..FULL. The parabola 4u(H-u)/H^2, then 29/128 of the way from y to
| y^2, which follows the sine within 0.15 % of full scale. Changes d1 and
| a1.
lw_half:
        move.l  #HALF,%d1
        sub.l   %d0,%d1
        lsr.l   #7,%d0
        lsr.l   #7,%d1
        muls.l  %d1,%d0
        lsr.l   #5,%d0                  | y
        move.l  %d0,%a1
        move.l  %d0,%d1
        lsr.l   #8,%d1
        muls.l  %d1,%d1
        lsr.l   #7,%d1                  | y^2 / FULL
        sub.l   %d1,%d0                 | y - y^2, never negative
        move.l  %d0,%d1
        lsr.l   #2,%d1
        lsr.l   #5,%d0
        sub.l   %d0,%d1
        lsr.l   #2,%d0
        add.l   %d0,%d1                 | 1/4 - 1/32 + 1/128 of it
        move.l  %a1,%d0
        sub.l   %d1,%d0
        rts

| d0 = a phase, any long -> d0 = the sine of it, -FULL..FULL.
lw_sine:
        andi.l  #FULL-1,%d0
        cmpi.l  #HALF,%d0
        bcs.s   lw_half
        subi.l  #HALF,%d0
        jsr     (lw_half,%pc)
        neg.l   %d0
        rts

| SIN: a sine from 0, up first.
lw_sin:
        move.l  (%a0),%d0
        jsr     (lw_sine,%pc)
        move.l  %d0,4(%a0)
        rts

| The one-sided shapes as values: the phase at (a0) -> d0, 0..FULL. They
| keep a0.
|
| TRI: 0 up to FULL at mid cycle and back down to 0.
lw_vtri:
        move.l  (%a0),%d0
        cmpi.l  #HALF,%d0
        bls.s   1f
        move.l  #FULL,%d1
        sub.l   %d0,%d1
        move.l  %d1,%d0
1:      add.l   %d0,%d0
        rts

| SIN: the sine a quarter cycle late, lifted and halved: 0 at the start,
| FULL at mid cycle, 0 again at the end.
lw_vsin:
        move.l  (%a0),%d0
        subi.l  #HALF/2,%d0
        jsr     (lw_sine,%pc)
        addi.l  #FULL,%d0
        asr.l   #1,%d0
        rts

| SAW: the phase itself, 0 up to FULL over the cycle.
lw_vsaw:
        move.l  (%a0),%d0
        rts

| SQR: FULL for the first half of the cycle, 0 for the second and at rest.
lw_vsqr:
        moveq   #0,%d0
        move.l  (%a0),%d1
        cmpi.l  #HALF,%d1
        bcc.s   1f
        move.l  #FULL,%d0
1:      rts

| A shape's two handlers: + writes its value, - the value negated.
.macro  SIDES name
lw_u\name:
        jsr     (lw_v\name,%pc)
        move.l  %d0,4(%a0)
        rts
lw_n\name:
        jsr     (lw_v\name,%pc)
        neg.l   %d0
        move.l  %d0,4(%a0)
        rts
.endm
        SIDES   tri
        SIDES   sin
        SIDES   saw
        SIDES   sqr

| Stock RND's draw. a0 = the state, d0 = the engine's restart flag. On a
| new step, or a restart, the generator moves on one word (its last two
| added) and Z is clear; otherwise nothing changes and Z is set. Changes
| d0 and d1.
lw_draw:
        move.l  (%a0),%d1
        lsr.l   #8,%d1
        lsr.l   #8,%d1
        lsr.l   #3,%d1                  | the step
        tst.l   %d0
        bne.s   1f
        cmp.l   12(%a0),%d1
        beq.s   2f
1:      move.l  %d1,12(%a0)
        move.l  20(%a0),%d1
        add.l   16(%a0),%d1
        move.l  16(%a0),20(%a0)
        move.l  %d1,16(%a0)
        moveq   #1,%d0
2:      rts

| +RND and -RND: stock RND's steps, 0..FULL and 0..-FULL where RND is
| -FULL..FULL.
lw_urnd:
        jsr     (lw_draw,%pc)
        beq.s   lw_stand
        move.l  16(%a0),%d0
        andi.l  #0xffffff,%d0
        lsr.l   #1,%d0
        move.l  %d0,4(%a0)
        rts
lw_nrnd:
        jsr     (lw_draw,%pc)
        beq.s   lw_stand
        move.l  16(%a0),%d0
        andi.l  #0xffffff,%d0
        lsr.l   #1,%d0
        neg.l   %d0
        move.l  %d0,4(%a0)
        rts
| No draw this pass: the output stands, but at rest it is 0, as stock
| RND's is.
lw_stand:
        move.l  (%a0),%d0
        cmpi.l  #FULL,%d0
        beq.s   1f
        cmpi.l  #HALF,%d0
        bne.s   2f
1:      clr.l   4(%a0)
2:      rts

| SRND: a straight line from RND's last value to its next over each step,
| so the 16 random values of a cycle are joined instead of jumped between.
lw_srnd:
        jsr     (lw_draw,%pc)
        move.l  16(%a0),%d1
        andi.l  #0xffffff,%d1           | the value this step ends on
        move.l  20(%a0),%d0
        andi.l  #0xffffff,%d0           | the value it started from
        sub.l   %d0,%d1
        asr.l   #8,%d1
        asr.l   #1,%d1                  | their difference, 16 bits
        move.l  (%a0),%d0
        andi.l  #0x7ffff,%d0
        lsr.l   #4,%d0                  | how far through the step, 15 bits
        muls.l  %d0,%d1
        asr.l   #6,%d1
        move.l  20(%a0),%d0
        andi.l  #0xffffff,%d0
        add.l   %d1,%d0
        subi.l  #FULL,%d0
        move.l  %d0,4(%a0)
        rts

| The WAVE formatter (0x4003be4c, both pages): `f(char *out, int value)`.
| Stock turns a value past 18 into 0 and jumps to sprintf with the value's
| label as the format. Ours get their own label the same way; every other
| value replays the two displaced instructions.
lw_format:
        move.l  8(%sp),%d0
        subi.l  #FIRST,%d0
        cmpi.l  #WAVES,%d0
        bcs.s   1f
        move.l  8(%sp),%d0
        moveq   #19,%d1
        jmp     (0x4003be52).l
1:      lea     (lw_labels).l,%a0
        move.l  (%a0,%d0.l*4),%d0
        move.l  %d0,8(%sp)
        jmp     (SPRINTF).l

        .balign 4
lw_labels:
        .long   lw_s_sin, lw_s_srnd, lw_s_utri, lw_s_ntri, lw_s_usin, lw_s_nsin
        .long   lw_s_usaw, lw_s_nsaw, lw_s_usqr, lw_s_nsqr, lw_s_urnd, lw_s_nrnd
lw_s_sin:  .asciz "SIN"
lw_s_srnd: .asciz "SRND"
lw_s_utri: .asciz "+TRI"
lw_s_ntri: .asciz "-TRI"
lw_s_usin: .asciz "+SIN"
lw_s_nsin: .asciz "-SIN"
lw_s_usaw: .asciz "+SAW"
lw_s_nsaw: .asciz "-SAW"
lw_s_usqr: .asciz "+SQR"
lw_s_nsqr: .asciz "-SQR"
lw_s_urnd: .asciz "+RND"
lw_s_nrnd: .asciz "-RND"
        .balign 2

| The WAVE knob's picture. Stock's widget (0x400468e4, both pages) takes a
| pointer per value from a table of 19 icon records and blits it, and past
| value 19 draws nothing, the label included. The manifest raises that
| bound and points the widget's two `lea`s at lw_icons: stock's 19 records
| where they are, then ours. A record is width, height, 1, the columns,
| the mask; a column is a long, its top row bit 23 and its bottom row bit
| 31. The mask is the all-set one stock's designer icons share. A + shape
| is drawn in the top five rows, above the row SIN and SRND cross; its -
| twin is the same picture upside down in the bottom five. Each icon's
| picture is in the comment above its columns.
        .equ    STOCK_ICONS, 0x400bde5a  | TRI .. RND: 11 records of 20 bytes
        .equ    DESIGN_ICONS, 0x400bb9d0 | T1 .. T8: 8 more
        .equ    MASK, 0x400c5656

        .balign 4
lw_icons:
        .set    lw_n, 0
        .rept   11
        .long   STOCK_ICONS + 20 * lw_n
        .set    lw_n, lw_n + 1
        .endr
        .set    lw_n, 0
        .rept   8
        .long   DESIGN_ICONS + 20 * lw_n
        .set    lw_n, lw_n + 1
        .endr
        .long   lw_i_sin, lw_i_srnd, lw_i_utri, lw_i_ntri, lw_i_usin, lw_i_nsin
        .long   lw_i_usaw, lw_i_nsaw, lw_i_usqr, lw_i_nsqr, lw_i_urnd, lw_i_nrnd

.macro  ICON name
lw_i_\name:
        .long   17, 9, 1, lw_d_\name, MASK
.endm
        ICON    sin
        ICON    srnd
        ICON    utri
        ICON    ntri
        ICON    usin
        ICON    nsin
        ICON    usaw
        ICON    nsaw
        ICON    usqr
        ICON    nsqr
        ICON    urnd
        ICON    nrnd

|       ...###...........
|       ..#...#..........
|       .#.....#.........
|       .#.....#.........
|       #.......#.......#
|       .........#.....#.
|       .........#.....#.
|       ..........#...#..
|       ...........###...
lw_d_sin:
        .long   0x08000000, 0x06000000, 0x01000000, 0x00800000, 0x00800000, 0x00800000
        .long   0x01000000, 0x06000000, 0x08000000, 0x30000000, 0x40000000, 0x80000000
        .long   0x80000000, 0x80000000, 0x40000000, 0x30000000, 0x08000000

|       ...........#.....
|       ..........#.#....
|       ..##.....#...#...
|       .#..#....#....#..
|       #....#..#......#.
|       .....#..#.......#
|       ......#.#........
|       ......#.#........
|       .......#.........
lw_d_srnd:
        .long   0x08000000, 0x04000000, 0x02000000, 0x02000000, 0x04000000, 0x18000000
        .long   0x60000000, 0x80000000, 0x78000000, 0x06000000, 0x01000000, 0x00800000
        .long   0x01000000, 0x02000000, 0x04000000, 0x08000000, 0x10000000

|       ........#........
|       ......##.##......
|       ....##.....##....
|       ..##.........##..
|       ##.............##
|       .................
|       .................
|       .................
|       .................
lw_d_utri:
        .long   0x08000000, 0x08000000, 0x04000000, 0x04000000, 0x02000000, 0x02000000
        .long   0x01000000, 0x01000000, 0x00800000, 0x01000000, 0x01000000, 0x02000000
        .long   0x02000000, 0x04000000, 0x04000000, 0x08000000, 0x08000000

|       .................
|       .................
|       .................
|       .................
|       ##.............##
|       ..##.........##..
|       ....##.....##....
|       ......##.##......
|       ........#........
lw_d_ntri:
        .long   0x08000000, 0x08000000, 0x10000000, 0x10000000, 0x20000000, 0x20000000
        .long   0x40000000, 0x40000000, 0x80000000, 0x40000000, 0x40000000, 0x20000000
        .long   0x20000000, 0x10000000, 0x10000000, 0x08000000, 0x08000000

|       ......#####......
|       ....##.....##....
|       ...#.........#...
|       .##...........##.
|       #...............#
|       .................
|       .................
|       .................
|       .................
lw_d_usin:
        .long   0x08000000, 0x04000000, 0x04000000, 0x02000000, 0x01000000, 0x01000000
        .long   0x00800000, 0x00800000, 0x00800000, 0x00800000, 0x00800000, 0x01000000
        .long   0x01000000, 0x02000000, 0x04000000, 0x04000000, 0x08000000

|       .................
|       .................
|       .................
|       .................
|       #...............#
|       .##...........##.
|       ...#.........#...
|       ....##.....##....
|       ......#####......
lw_d_nsin:
        .long   0x08000000, 0x10000000, 0x10000000, 0x20000000, 0x40000000, 0x40000000
        .long   0x80000000, 0x80000000, 0x80000000, 0x80000000, 0x80000000, 0x40000000
        .long   0x40000000, 0x20000000, 0x10000000, 0x10000000, 0x08000000

|       ............#####
|       ........####....#
|       ....####........#
|       .###............#
|       #...............#
|       .................
|       .................
|       .................
|       .................
lw_d_usaw:
        .long   0x08000000, 0x04000000, 0x04000000, 0x04000000, 0x02000000, 0x02000000
        .long   0x02000000, 0x02000000, 0x01000000, 0x01000000, 0x01000000, 0x01000000
        .long   0x00800000, 0x00800000, 0x00800000, 0x00800000, 0x0f800000

|       .................
|       .................
|       .................
|       .................
|       #...............#
|       .###............#
|       ....####........#
|       ........####....#
|       ............#####
lw_d_nsaw:
        .long   0x08000000, 0x10000000, 0x10000000, 0x10000000, 0x20000000, 0x20000000
        .long   0x20000000, 0x20000000, 0x40000000, 0x40000000, 0x40000000, 0x40000000
        .long   0x80000000, 0x80000000, 0x80000000, 0x80000000, 0xf8000000

|       #########........
|       #.......#........
|       #.......#........
|       #.......#........
|       #.......#########
|       .................
|       .................
|       .................
|       .................
lw_d_usqr:
        .long   0x0f800000, 0x00800000, 0x00800000, 0x00800000, 0x00800000, 0x00800000
        .long   0x00800000, 0x00800000, 0x0f800000, 0x08000000, 0x08000000, 0x08000000
        .long   0x08000000, 0x08000000, 0x08000000, 0x08000000, 0x08000000

|       .................
|       .................
|       .................
|       .................
|       #.......#########
|       #.......#........
|       #.......#........
|       #.......#........
|       #########........
lw_d_nsqr:
        .long   0xf8000000, 0x80000000, 0x80000000, 0x80000000, 0x80000000, 0x80000000
        .long   0x80000000, 0x80000000, 0xf8000000, 0x08000000, 0x08000000, 0x08000000
        .long   0x08000000, 0x08000000, 0x08000000, 0x08000000, 0x08000000

|       ....###......###.
|       ....#.#......#.#.
|       .###..#..###.#.#.
|       .#....#..#.#.#.##
|       ##....####.###...
|       .................
|       .................
|       .................
|       .................
lw_d_urnd:
        .long   0x08000000, 0x0e000000, 0x02000000, 0x02000000, 0x01800000, 0x00800000
        .long   0x0f800000, 0x08000000, 0x08000000, 0x0e000000, 0x02000000, 0x0e000000
        .long   0x08000000, 0x0f800000, 0x00800000, 0x07800000, 0x04000000

|       .................
|       .................
|       .................
|       .................
|       ##....####.###...
|       .#....#..#.#.#.##
|       .###..#..###.#.#.
|       ....#.#......#.#.
|       ....###......###.
lw_d_nrnd:
        .long   0x08000000, 0x38000000, 0x20000000, 0x20000000, 0xc0000000, 0x80000000
        .long   0xf8000000, 0x08000000, 0x08000000, 0x38000000, 0x20000000, 0x38000000
        .long   0x08000000, 0xf8000000, 0x80000000, 0xf0000000, 0x10000000

