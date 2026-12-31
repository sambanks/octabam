| VIBRATO -- the knobs' values in the units they set: fmt(buf, value),
| P+0x0ca formatters (docs/firmware/PARAM_PAGES.md section 7), at most five
| characters. On a FUNC stop (func_stops.s) the stop's name; between stops the
| value itself. LOFI2's form (modules/lofi2/readouts.s).
|
| SPD reads Hz, DEP cents, WID degrees (raw on RND, where it is no phase: SHP is
| looked up on the open FX page of the current track). SLEW and MIX are not
| here: the panel's own number.
|
| A value is a word: bits 9-0 the digits, 11-10 how many follow the point;
| bit 14 a string, bits 5-0 which. verify_vibrato_knobs.py compares every
| entry with the engine's own laws.
|
| Clobbers d0/d1/a0/a1 (C scratch); d2-d4 saved. No sprintf.

        .set    CUR_TRACK, 0x80000000           | byte: the current track (MIDI.md)
        .set    CUR_PAGE, 0x460d1684            | long: the page, 3 FX1, 4 FX2 (STEP_LOCKS.md)
        .set    LIVE_LANE, 0x80000810           | + 72 * track (PARAM_PAGES.md 5a', 5c)
        .set    LANE_FX1P2, 0x32                | FX1 page 2's six bytes in the lane
        .set    LANE_FX2P2, 0x38                | FX2 page 2's: SHP +0

        .text
        .globl  vb_fmt_spd, vb_fmt_dep, vb_fmt_wid

vb_fmt_spd:
        lea     vb_t_spd(%pc),%a0
        bra     vb_word
vb_fmt_dep:
        lea     vb_t_dep(%pc),%a0
        bra     vb_word

vb_fmt_wid:
        bsr     vb_page2
        lea     vb_t_wid(%pc),%a0
        moveq   #3,%d1
        cmp.b   (%a1),%d1                       | SHP: 3 = RND
        bne     vb_word
        moveq   #127,%d0                        | no phase there: the raw value
        and.l   8(%sp),%d0
        bra     vb_print

vb_word:                                         | a0 = the knob's 128 words
        moveq   #127,%d1
        and.l   8(%sp),%d1
        mvz.w   (%a0,%d1.l*2),%d0
|       fall through

| ---- vb_print: d0 = the value word, 4(sp) = buf ---------------------------
vb_print:
        move.l  4(%sp),%a0
        btst    #14,%d0
        beq.s   vb_num
        moveq   #63,%d1
        and.l   %d1,%d0
        lea     vb_strings(%pc),%a1
        lsl.l   #3,%d0
        adda.l  %d0,%a1
1:      move.b  (%a1)+,%d0
        move.b  %d0,(%a0)+
        bne.s   1b
        rts
vb_num:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  %d0,%d2                         | the word
        move.l  %d2,%d1
        andi.l  #0x3ff,%d1                      | the digits' number, 0..1023
        move.l  %d2,%d3
        lsr.l   #8,%d3
        lsr.l   #2,%d3
        moveq   #3,%d0
        and.l   %d0,%d3                         | digits after the point
        cmpi.l  #3,%d3
        bne.s   1f
        move.b  #0x30,(%a0)+                    | three after it: 0.xyz
        move.b  #0x2e,(%a0)+
1:      moveq   #0,%d4                          | nonzero once a digit is out
        moveq   #0x30,%d0
2:      cmpi.l  #100,%d1
        bcs.s   3f
        subi.l  #100,%d1
        addq.l  #1,%d0
        bra.s   2b
3:      cmpi.l  #0x30,%d0
        bne.s   4f
        cmpi.l  #2,%d3
        bcs.s   5f                              | a leading zero is dropped, unless a point needs it
4:      moveq   #1,%d4
        move.b  %d0,(%a0)+
        cmpi.l  #2,%d3
        bne.s   5f
        move.b  #0x2e,(%a0)+
5:      moveq   #0x30,%d0
6:      cmpi.l  #10,%d1
        bcs.s   7f
        subi.l  #10,%d1
        addq.l  #1,%d0
        moveq   #1,%d4
        bra.s   6b
7:      cmpi.l  #1,%d3
        beq.s   8f                              | 0.x keeps its zero
        tst.l   %d4
        beq.s   9f
8:      move.b  %d0,(%a0)+
        cmpi.l  #1,%d3
        bne.s   9f
        move.b  #0x2e,(%a0)+
9:      addi.l  #0x30,%d1
        move.b  %d1,(%a0)+
        clr.b   (%a0)
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| ---- vb_page2: a1 = the open FX page's page-2 bytes (d0, d1 scratch) ------
vb_page2:
        mvz.b   CUR_TRACK,%d0                   | the track, 0..7
        move.l  %d0,%d1
        lsl.l   #3,%d0
        add.l   %d1,%d0                         | * 9 ...
        lsl.l   #3,%d0                          | * 8 = t * 72
        lea     LIVE_LANE,%a1
        adda.l  %d0,%a1                         | the track's live lane
        lea     LANE_FX2P2(%a1),%a1             | FX2 page 2 ...
        moveq   #3,%d1
        cmp.l   CUR_PAGE,%d1
        bne.s   1f
        lea     LANE_FX1P2-LANE_FX2P2(%a1),%a1  | ... or FX1's
1:      rts

        .align  4
vb_strings:                                     | eight bytes each
        .asciz  "0.25\0\0\0"
        .asciz  "0.5\0\0\0\0"
        .asciz  "1Hz\0\0\0\0"
        .asciz  "2Hz\0\0\0\0"
        .asciz  "4Hz\0\0\0\0"
        .asciz  "8Hz\0\0\0\0"
        .asciz  "0c\0\0\0\0\0"
        .asciz  "1c\0\0\0\0\0"
        .asciz  "5c\0\0\0\0\0"
        .asciz  "10c\0\0\0\0"
        .asciz  "25c\0\0\0\0"
        .asciz  "50c\0\0\0\0"
        .asciz  "75c\0\0\0\0"
        .asciz  "100c\0\0\0"
vb_t_spd:                                       | SPD: 0.25 Hz * 2^(3k / 64)
        .word   0x4000, 0x0d02, 0x0d0b, 0x0d14, 0x0d1d, 0x0d26, 0x0d30, 0x0d3a  | 0.25 0.258 0.267 0.276 0.285 0.294 0.304 0.314
        .word   0x0d44, 0x0d4f, 0x0d5a, 0x0d65, 0x0d71, 0x0d7d, 0x0d8a, 0x0d97  | 0.324 0.335 0.346 0.357 0.369 0.381 0.394 0.407
        .word   0x0da4, 0x0db2, 0x0dc1, 0x0dcf, 0x0ddf, 0x4001, 0x0dff, 0x0e10  | 0.420 0.434 0.449 0.463 0.479 0.5 0.511 0.528
        .word   0x0e21, 0x0e33, 0x0e46, 0x0e59, 0x0e6d, 0x0e81, 0x0e97, 0x0ead  | 0.545 0.563 0.582 0.601 0.621 0.641 0.663 0.685
        .word   0x0ec3, 0x0eda, 0x0ef3, 0x0f0c, 0x0f25, 0x0f40, 0x0f5b, 0x0f78  | 0.707 0.730 0.755 0.780 0.805 0.832 0.859 0.888
        .word   0x0f95, 0x0fb3, 0x0fd3, 0x4002, 0x0868, 0x086c, 0x086f, 0x0873  | 0.917 0.947 0.979 1Hz 1.04 1.08 1.11 1.15
        .word   0x0877, 0x087b, 0x087f, 0x0883, 0x0887, 0x088c, 0x0891, 0x0895  | 1.19 1.23 1.27 1.31 1.35 1.40 1.45 1.49
        .word   0x089a, 0x089f, 0x08a5, 0x08aa, 0x08b0, 0x08b5, 0x08bb, 0x08c2  | 1.54 1.59 1.65 1.70 1.76 1.81 1.87 1.94
        .word   0x4003, 0x08cf, 0x08d5, 0x08dc, 0x08e4, 0x08eb, 0x08f3, 0x08fb  | 2Hz 2.07 2.13 2.20 2.28 2.35 2.43 2.51
        .word   0x0903, 0x090c, 0x0915, 0x091e, 0x0927, 0x0931, 0x093b, 0x0946  | 2.59 2.68 2.77 2.86 2.95 3.05 3.15 3.26
        .word   0x0950, 0x095b, 0x0967, 0x0973, 0x097f, 0x4004, 0x0999, 0x09a6  | 3.36 3.47 3.59 3.71 3.83 4Hz 4.09 4.22
        .word   0x09b4, 0x09c3, 0x09d1, 0x09e1, 0x09f1, 0x0a01, 0x0a12, 0x0a24  | 4.36 4.51 4.65 4.81 4.97 5.13 5.30 5.48
        .word   0x0a36, 0x0a48, 0x0a5c, 0x0a70, 0x0a84, 0x0a99, 0x0aaf, 0x0ac6  | 5.66 5.84 6.04 6.24 6.44 6.65 6.87 7.10
        .word   0x0ade, 0x0af6, 0x0b0f, 0x4005, 0x0b43, 0x0b5f, 0x0b7c, 0x0b99  | 7.34 7.58 7.83 8Hz 8.35 8.63 8.92 9.21
        .word   0x0bb7, 0x0bd7, 0x0466, 0x0469, 0x046c, 0x0470, 0x0474, 0x0477  | 9.51 9.83 10.2 10.5 10.8 11.2 11.6 11.9
        .word   0x047b, 0x047f, 0x0484, 0x0488, 0x048d, 0x0491, 0x0496, 0x049b  | 12.3 12.7 13.2 13.6 14.1 14.5 15.0 15.5
vb_t_dep:                                       | DEP: 100 (k / 127)^2 cents
        .word   0x4006, 0x0400, 0x0400, 0x0401, 0x0401, 0x0402, 0x0402, 0x0403  | 0c 0.0 0.0 0.1 0.1 0.2 0.2 0.3
        .word   0x0404, 0x0405, 0x0406, 0x0408, 0x0409, 0x040a, 0x4007, 0x040e  | 0.4 0.5 0.6 0.8 0.9 1.0 1c 1.4
        .word   0x0410, 0x0412, 0x0414, 0x0416, 0x0419, 0x041b, 0x041e, 0x0421  | 1.6 1.8 2.0 2.2 2.5 2.7 3.0 3.3
        .word   0x0424, 0x0427, 0x042a, 0x042d, 0x4008, 0x0434, 0x0438, 0x043c  | 3.6 3.9 4.2 4.5 5c 5.2 5.6 6.0
        .word   0x043f, 0x0444, 0x0448, 0x044c, 0x0450, 0x0455, 0x045a, 0x045e  | 6.3 6.8 7.2 7.6 8.0 8.5 9.0 9.4
        .word   0x4009, 0x0468, 0x046d, 0x0473, 0x0478, 0x047e, 0x0483, 0x0489  | 10c 10.4 10.9 11.5 12.0 12.6 13.1 13.7
        .word   0x048f, 0x0495, 0x049b, 0x04a1, 0x04a8, 0x04ae, 0x04b5, 0x04bc  | 14.3 14.9 15.5 16.1 16.8 17.4 18.1 18.8
        .word   0x04c2, 0x04c9, 0x04d1, 0x04d8, 0x04df, 0x04e7, 0x04ee, 0x04f6  | 19.4 20.1 20.9 21.6 22.3 23.1 23.8 24.6
        .word   0x400a, 0x0506, 0x050e, 0x0516, 0x051f, 0x0527, 0x0530, 0x0539  | 25c 26.2 27.0 27.8 28.7 29.5 30.4 31.3
        .word   0x0541, 0x054a, 0x0554, 0x055d, 0x0566, 0x0570, 0x0579, 0x0583  | 32.1 33.0 34.0 34.9 35.8 36.8 37.7 38.7
        .word   0x058d, 0x0597, 0x05a1, 0x05ab, 0x05b5, 0x05c0, 0x05cb, 0x05d5  | 39.7 40.7 41.7 42.7 43.7 44.8 45.9 46.9
        .word   0x05e0, 0x05eb, 0x400b, 0x0601, 0x060d, 0x0618, 0x0624, 0x0630  | 48.0 49.1 50c 51.3 52.5 53.6 54.8 56.0
        .word   0x063b, 0x0647, 0x0653, 0x0660, 0x066c, 0x0678, 0x0685, 0x0692  | 57.1 58.3 59.5 60.8 62.0 63.2 64.5 65.8
        .word   0x069f, 0x06ac, 0x06b9, 0x06c6, 0x06d3, 0x06e1, 0x400c, 0x06fc  | 67.1 68.4 69.7 71.0 72.3 73.7 75c 76.4
        .word   0x070a, 0x0718, 0x0726, 0x0734, 0x0742, 0x0751, 0x075f, 0x076e  | 77.8 79.2 80.6 82.0 83.4 84.9 86.3 87.8
        .word   0x077d, 0x078c, 0x079b, 0x07aa, 0x07b9, 0x07c9, 0x07d8, 0x400d  | 89.3 90.8 92.3 93.8 95.3 96.9 98.4 100c
vb_t_wid:                                       | WID: 180 k / 128 degrees
        .word   0x0000, 0x0001, 0x0003, 0x0004, 0x0006, 0x0007, 0x0008, 0x000a  | 0 1 3 4 6 7 8 10
        .word   0x000b, 0x000d, 0x000e, 0x000f, 0x0011, 0x0012, 0x0014, 0x0015  | 11 13 14 15 17 18 20 21
        .word   0x0017, 0x0018, 0x0019, 0x001b, 0x001c, 0x001e, 0x001f, 0x0020  | 23 24 25 27 28 30 31 32
        .word   0x0022, 0x0023, 0x0025, 0x0026, 0x0027, 0x0029, 0x002a, 0x002c  | 34 35 37 38 39 41 42 44
        .word   0x002d, 0x002e, 0x0030, 0x0031, 0x0033, 0x0034, 0x0035, 0x0037  | 45 46 48 49 51 52 53 55
        .word   0x0038, 0x003a, 0x003b, 0x003c, 0x003e, 0x003f, 0x0041, 0x0042  | 56 58 59 60 62 63 65 66
        .word   0x0044, 0x0045, 0x0046, 0x0048, 0x0049, 0x004b, 0x004c, 0x004d  | 68 69 70 72 73 75 76 77
        .word   0x004f, 0x0050, 0x0052, 0x0053, 0x0054, 0x0056, 0x0057, 0x0059  | 79 80 82 83 84 86 87 89
        .word   0x005a, 0x005b, 0x005d, 0x005e, 0x0060, 0x0061, 0x0062, 0x0064  | 90 91 93 94 96 97 98 100
        .word   0x0065, 0x0067, 0x0068, 0x0069, 0x006b, 0x006c, 0x006e, 0x006f  | 101 103 104 105 107 108 110 111
        .word   0x0071, 0x0072, 0x0073, 0x0075, 0x0076, 0x0078, 0x0079, 0x007a  | 113 114 115 117 118 120 121 122
        .word   0x007c, 0x007d, 0x007f, 0x0080, 0x0081, 0x0083, 0x0084, 0x0086  | 124 125 127 128 129 131 132 134
        .word   0x0087, 0x0088, 0x008a, 0x008b, 0x008d, 0x008e, 0x008f, 0x0091  | 135 136 138 139 141 142 143 145
        .word   0x0092, 0x0094, 0x0095, 0x0096, 0x0098, 0x0099, 0x009b, 0x009c  | 146 148 149 150 152 153 155 156
        .word   0x009e, 0x009f, 0x00a0, 0x00a2, 0x00a3, 0x00a5, 0x00a6, 0x00a7  | 158 159 160 162 163 165 166 167
        .word   0x00a9, 0x00aa, 0x00ac, 0x00ad, 0x00ae, 0x00b0, 0x00b1, 0x00b3  | 169 170 172 173 174 176 177 179
