| TREMOLO -- the knobs' values in the units they set: fmt(buf, value),
| P+0x0ca formatters (docs/firmware/PARAM_PAGES.md section 7), at most five
| characters. On a FUNC stop (func_stops.s) the stop's name; between stops the
| value itself. LOFI2's form (modules/lofi2/readouts.s).
|
| SPD reads Hz in FREE and TRIG and the division (1/8T) in CLK and CTRG, by
| func_stops.s's lookup of SYNC on the open FX page of the current track. DEP
| is the dip in dB, WID and SPH degrees (WID raw on RND, where it is no phase),
| SKEW the fall's share of the cycle in %, SQR's duty. SLEW is not here: the
| panel's own number.
|
| A value is a word: bits 9-0 the digits, 11-10 how many follow the point,
| 15 a "-", 15 and 13 a "%" after it;
| bit 14 a string, bits 5-0 which. verify_tremolo_knobs.py compares every
| entry with the engine's own laws.
|
| Clobbers d0/d1/a0/a1 (C scratch); d2-d4 saved. No sprintf.

        .set    CUR_TRACK, 0x80000000           | byte: the current track (MIDI.md)
        .set    CUR_PAGE, 0x460d1684            | long: the page, 3 FX1, 4 FX2 (STEP_LOCKS.md)
        .set    LIVE_LANE, 0x80000810           | + 72 * track (PARAM_PAGES.md 5a', 5c)
        .set    LANE_FX1P2, 0x32                | FX1 page 2's six bytes in the lane
        .set    LANE_FX2P2, 0x38                | FX2 page 2's: SHP +0, SYNC +2

        .text
        .globl  tm_fmt_spd, tm_fmt_dep, tm_fmt_wid, tm_fmt_skew, tm_fmt_sph

tm_fmt_dep:
        lea     tm_t_dep(%pc),%a0
        bra     tm_word
tm_fmt_skew:
        lea     tm_t_skew(%pc),%a0
        bra     tm_word
tm_fmt_sph:
        lea     tm_t_sph(%pc),%a0
        bra     tm_word

tm_fmt_wid:
        bsr     tm_page2
        lea     tm_t_wid(%pc),%a0
        moveq   #3,%d1
        cmp.b   (%a1),%d1                       | SHP: 3 = RND
        bne     tm_word
        moveq   #127,%d0                        | no phase there: the raw value
        and.l   8(%sp),%d0
        bra     tm_print

tm_fmt_spd:
        bsr     tm_page2
        lea     tm_t_hz(%pc),%a0
        moveq   #2,%d1
        cmp.b   2(%a1),%d1                      | SYNC: 2 CLK, 3 CTRG
        bgt     tm_word
        lea     tm_t_div(%pc),%a0
|       fall through

tm_word:                                         | a0 = the knob's 128 words
        moveq   #127,%d1
        and.l   8(%sp),%d1
        mvz.w   (%a0,%d1.l*2),%d0
|       fall through

| ---- tm_print: d0 = the value word, 4(sp) = buf ---------------------------
tm_print:
        move.l  4(%sp),%a0
        btst    #14,%d0
        beq.s   tm_num
        moveq   #63,%d1
        and.l   %d1,%d0
        lea     tm_strings(%pc),%a1
        lsl.l   #3,%d0
        adda.l  %d0,%a1
1:      move.b  (%a1)+,%d0
        move.b  %d0,(%a0)+
        bne.s   1b
        rts
tm_num:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  %d0,%d2                         | the word
        btst    #15,%d2
        beq.s   1f
        btst    #13,%d2
        bne.s   1f
        move.b  #0x2d,(%a0)+                    | "-"
1:      move.l  %d2,%d1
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
        btst    #13,%d2
        beq.s   1f
        move.b  #0x25,(%a0)+                    | "%"
1:      clr.b   (%a0)
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| ---- tm_page2: a1 = the open FX page's page-2 bytes (d0, d1 scratch) ------
tm_page2:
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
tm_strings:                                     | eight bytes each
        .asciz  "0.25\0\0\0"
        .asciz  "0.5\0\0\0\0"
        .asciz  "1Hz\0\0\0\0"
        .asciz  "2Hz\0\0\0\0"
        .asciz  "4Hz\0\0\0\0"
        .asciz  "8Hz\0\0\0\0"
        .asciz  "16Hz\0\0\0"
        .asciz  "4BAR\0\0\0"
        .asciz  "2BAR\0\0\0"
        .asciz  "1BAR\0\0\0"
        .asciz  "1/2\0\0\0\0"
        .asciz  "1/4.\0\0\0"
        .asciz  "1/4\0\0\0\0"
        .asciz  "1/8.\0\0\0"
        .asciz  "1/4T\0\0\0"
        .asciz  "1/8\0\0\0\0"
        .asciz  "1/16.\0\0"
        .asciz  "1/8T\0\0\0"
        .asciz  "1/16\0\0\0"
        .asciz  "1/16T\0\0"
        .asciz  "1/32\0\0\0"
        .asciz  "0dB\0\0\0\0"
        .asciz  "-1dB\0\0\0"
        .asciz  "-3dB\0\0\0"
        .asciz  "-6dB\0\0\0"
        .asciz  "-12dB\0\0"
        .asciz  "-24dB\0\0"
        .asciz  "FULL\0\0\0"
tm_t_hz:                                        | SPD: 0.125 Hz * 2^(7k / 127)
        .word   0x0c7d, 0x0c82, 0x0c87, 0x0c8c, 0x0c92, 0x0c97, 0x0c9d, 0x0ca3  | 0.125 0.130 0.135 0.140 0.146 0.151 0.157 0.163
        .word   0x0caa, 0x0cb0, 0x0cb7, 0x0cbe, 0x0cc6, 0x0ccd, 0x0cd5, 0x0cde  | 0.170 0.176 0.183 0.190 0.198 0.205 0.213 0.222
        .word   0x0ce6, 0x0cef, 0x4000, 0x0d02, 0x0d0c, 0x0d17, 0x0d22, 0x0d2d  | 0.230 0.239 0.25 0.258 0.268 0.279 0.290 0.301
        .word   0x0d39, 0x0d45, 0x0d52, 0x0d5f, 0x0d6c, 0x0d7b, 0x0d89, 0x0d99  | 0.313 0.325 0.338 0.351 0.364 0.379 0.393 0.409
        .word   0x0da8, 0x0db9, 0x0dca, 0x0ddc, 0x4001, 0x0e02, 0x0e16, 0x0e2b  | 0.424 0.441 0.458 0.476 0.5 0.514 0.534 0.555
        .word   0x0e40, 0x0e57, 0x0e6e, 0x0e86, 0x0e9f, 0x0eba, 0x0ed5, 0x0ef1  | 0.576 0.599 0.622 0.646 0.671 0.698 0.725 0.753
        .word   0x0f0e, 0x0f2d, 0x0f4c, 0x0f6d, 0x0f8f, 0x0fb3, 0x4002, 0x0866  | 0.782 0.813 0.844 0.877 0.911 0.947 1Hz 1.02
        .word   0x086a, 0x086e, 0x0873, 0x0877, 0x087c, 0x0881, 0x0886, 0x088b  | 1.06 1.10 1.15 1.19 1.24 1.29 1.34 1.39
        .word   0x0890, 0x0896, 0x089c, 0x08a2, 0x08a8, 0x08ae, 0x08b5, 0x08bc  | 1.44 1.50 1.56 1.62 1.68 1.74 1.81 1.88
        .word   0x08c4, 0x4003, 0x08d3, 0x08db, 0x08e4, 0x08ed, 0x08f6, 0x0900  | 1.96 2Hz 2.11 2.19 2.28 2.37 2.46 2.56
        .word   0x090a, 0x0914, 0x091f, 0x092a, 0x0935, 0x0942, 0x094e, 0x095b  | 2.66 2.76 2.87 2.98 3.09 3.22 3.34 3.47
        .word   0x0969, 0x0977, 0x0985, 0x4004, 0x09a4, 0x09b5, 0x09c5, 0x09d7  | 3.61 3.75 3.89 4Hz 4.20 4.37 4.53 4.71
        .word   0x09ea, 0x09fd, 0x0a10, 0x0a25, 0x0a3a, 0x0a51, 0x0a68, 0x0a80  | 4.90 5.09 5.28 5.49 5.70 5.93 6.16 6.40
        .word   0x0a99, 0x0ab2, 0x0acd, 0x0ae9, 0x0b06, 0x4005, 0x0b44, 0x0b64  | 6.65 6.90 7.17 7.45 7.74 8Hz 8.36 8.68
        .word   0x0b86, 0x0ba9, 0x0bce, 0x0465, 0x0469, 0x046d, 0x0471, 0x0476  | 9.02 9.37 9.74 10.1 10.5 10.9 11.3 11.8
        .word   0x047a, 0x047f, 0x0484, 0x0489, 0x048f, 0x0494, 0x049a, 0x4006  | 12.2 12.7 13.2 13.7 14.3 14.8 15.4 16Hz
tm_t_div:                                       | SPD synced: floor(14k / 128)
        .word   0x4007, 0x4007, 0x4007, 0x4007, 0x4007, 0x4007, 0x4007, 0x4007  | 4BAR 4BAR 4BAR 4BAR 4BAR 4BAR 4BAR 4BAR
        .word   0x4007, 0x4007, 0x4008, 0x4008, 0x4008, 0x4008, 0x4008, 0x4008  | 4BAR 4BAR 2BAR 2BAR 2BAR 2BAR 2BAR 2BAR
        .word   0x4008, 0x4008, 0x4008, 0x4009, 0x4009, 0x4009, 0x4009, 0x4009  | 2BAR 2BAR 2BAR 1BAR 1BAR 1BAR 1BAR 1BAR
        .word   0x4009, 0x4009, 0x4009, 0x4009, 0x400a, 0x400a, 0x400a, 0x400a  | 1BAR 1BAR 1BAR 1BAR 1/2 1/2 1/2 1/2
        .word   0x400a, 0x400a, 0x400a, 0x400a, 0x400a, 0x400b, 0x400b, 0x400b  | 1/2 1/2 1/2 1/2 1/2 1/4. 1/4. 1/4.
        .word   0x400b, 0x400b, 0x400b, 0x400b, 0x400b, 0x400b, 0x400c, 0x400c  | 1/4. 1/4. 1/4. 1/4. 1/4. 1/4. 1/4 1/4
        .word   0x400c, 0x400c, 0x400c, 0x400c, 0x400c, 0x400c, 0x400c, 0x400d  | 1/4 1/4 1/4 1/4 1/4 1/4 1/4 1/8.
        .word   0x400d, 0x400d, 0x400d, 0x400d, 0x400d, 0x400d, 0x400d, 0x400d  | 1/8. 1/8. 1/8. 1/8. 1/8. 1/8. 1/8. 1/8.
        .word   0x400e, 0x400e, 0x400e, 0x400e, 0x400e, 0x400e, 0x400e, 0x400e  | 1/4T 1/4T 1/4T 1/4T 1/4T 1/4T 1/4T 1/4T
        .word   0x400e, 0x400e, 0x400f, 0x400f, 0x400f, 0x400f, 0x400f, 0x400f  | 1/4T 1/4T 1/8 1/8 1/8 1/8 1/8 1/8
        .word   0x400f, 0x400f, 0x400f, 0x4010, 0x4010, 0x4010, 0x4010, 0x4010  | 1/8 1/8 1/8 1/16. 1/16. 1/16. 1/16. 1/16.
        .word   0x4010, 0x4010, 0x4010, 0x4010, 0x4011, 0x4011, 0x4011, 0x4011  | 1/16. 1/16. 1/16. 1/16. 1/8T 1/8T 1/8T 1/8T
        .word   0x4011, 0x4011, 0x4011, 0x4011, 0x4011, 0x4012, 0x4012, 0x4012  | 1/8T 1/8T 1/8T 1/8T 1/8T 1/16 1/16 1/16
        .word   0x4012, 0x4012, 0x4012, 0x4012, 0x4012, 0x4012, 0x4013, 0x4013  | 1/16 1/16 1/16 1/16 1/16 1/16 1/16T 1/16T
        .word   0x4013, 0x4013, 0x4013, 0x4013, 0x4013, 0x4013, 0x4013, 0x4014  | 1/16T 1/16T 1/16T 1/16T 1/16T 1/16T 1/16T 1/32
        .word   0x4014, 0x4014, 0x4014, 0x4014, 0x4014, 0x4014, 0x4014, 0x4014  | 1/32 1/32 1/32 1/32 1/32 1/32 1/32 1/32
tm_t_dep:                                       | DEP: 20 log10 cos(pi/2 k / 127)
        .word   0x4015, 0x0400, 0x0400, 0x0400, 0x0400, 0x0400, 0x0400, 0x0400  | 0dB 0.0 0.0 0.0 0.0 0.0 0.0 0.0
        .word   0x0400, 0x8401, 0x8401, 0x8401, 0x8401, 0x8401, 0x8401, 0x8402  | 0.0 -0.1 -0.1 -0.1 -0.1 -0.1 -0.1 -0.2
        .word   0x8402, 0x8402, 0x8402, 0x8402, 0x8403, 0x8403, 0x8403, 0x8404  | -0.2 -0.2 -0.2 -0.2 -0.3 -0.3 -0.3 -0.4
        .word   0x8404, 0x8404, 0x8405, 0x8405, 0x8405, 0x8406, 0x8406, 0x8407  | -0.4 -0.4 -0.5 -0.5 -0.5 -0.6 -0.6 -0.7
        .word   0x8407, 0x8407, 0x8408, 0x8408, 0x8409, 0x8409, 0x4016, 0x840b  | -0.7 -0.7 -0.8 -0.8 -0.9 -0.9 -1dB -1.1
        .word   0x840b, 0x840c, 0x840c, 0x840d, 0x840e, 0x840e, 0x840f, 0x8410  | -1.1 -1.2 -1.2 -1.3 -1.4 -1.4 -1.5 -1.6
        .word   0x8410, 0x8411, 0x8412, 0x8413, 0x8413, 0x8414, 0x8415, 0x8416  | -1.6 -1.7 -1.8 -1.9 -1.9 -2.0 -2.1 -2.2
        .word   0x8417, 0x8418, 0x8419, 0x841a, 0x841b, 0x841b, 0x841d, 0x4017  | -2.3 -2.4 -2.5 -2.6 -2.7 -2.7 -2.9 -3dB
        .word   0x841f, 0x8420, 0x8421, 0x8422, 0x8423, 0x8424, 0x8426, 0x8427  | -3.1 -3.2 -3.3 -3.4 -3.5 -3.6 -3.8 -3.9
        .word   0x8428, 0x842a, 0x842b, 0x842c, 0x842e, 0x842f, 0x8431, 0x8432  | -4.0 -4.2 -4.3 -4.4 -4.6 -4.7 -4.9 -5.0
        .word   0x8434, 0x8436, 0x8437, 0x8439, 0x843b, 0x4018, 0x843f, 0x8441  | -5.2 -5.4 -5.5 -5.7 -5.9 -6dB -6.3 -6.5
        .word   0x8443, 0x8445, 0x8447, 0x8449, 0x844b, 0x844e, 0x8450, 0x8453  | -6.7 -6.9 -7.1 -7.3 -7.5 -7.8 -8.0 -8.3
        .word   0x8455, 0x8458, 0x845b, 0x845e, 0x8461, 0x8464, 0x8467, 0x846b  | -8.5 -8.8 -9.1 -9.4 -9.7 -10.0 -10.3 -10.7
        .word   0x846e, 0x8472, 0x4019, 0x847a, 0x847f, 0x8483, 0x8488, 0x848d  | -11.0 -11.4 -12dB -12.2 -12.7 -13.1 -13.6 -14.1
        .word   0x8493, 0x8499, 0x849f, 0x84a6, 0x84ae, 0x84b6, 0x84bf, 0x84c9  | -14.7 -15.3 -15.9 -16.6 -17.4 -18.2 -19.1 -20.1
        .word   0x84d5, 0x84e2, 0x401a, 0x8505, 0x851e, 0x8541, 0x857e, 0x401b  | -21.3 -22.6 -24dB -26.1 -28.6 -32.1 -38.2 FULL
tm_t_wid:                                       | WID: 180 k / 127 degrees
        .word   0x0000, 0x0001, 0x0003, 0x0004, 0x0006, 0x0007, 0x0009, 0x000a  | 0 1 3 4 6 7 9 10
        .word   0x000b, 0x000d, 0x000e, 0x0010, 0x0011, 0x0012, 0x0014, 0x0015  | 11 13 14 16 17 18 20 21
        .word   0x0017, 0x0018, 0x001a, 0x001b, 0x001c, 0x001e, 0x001f, 0x0021  | 23 24 26 27 28 30 31 33
        .word   0x0022, 0x0023, 0x0025, 0x0026, 0x0028, 0x0029, 0x002b, 0x002c  | 34 35 37 38 40 41 43 44
        .word   0x002d, 0x002f, 0x0030, 0x0032, 0x0033, 0x0034, 0x0036, 0x0037  | 45 47 48 50 51 52 54 55
        .word   0x0039, 0x003a, 0x003c, 0x003d, 0x003e, 0x0040, 0x0041, 0x0043  | 57 58 60 61 62 64 65 67
        .word   0x0044, 0x0045, 0x0047, 0x0048, 0x004a, 0x004b, 0x004d, 0x004e  | 68 69 71 72 74 75 77 78
        .word   0x004f, 0x0051, 0x0052, 0x0054, 0x0055, 0x0056, 0x0058, 0x0059  | 79 81 82 84 85 86 88 89
        .word   0x005b, 0x005c, 0x005e, 0x005f, 0x0060, 0x0062, 0x0063, 0x0065  | 91 92 94 95 96 98 99 101
        .word   0x0066, 0x0067, 0x0069, 0x006a, 0x006c, 0x006d, 0x006f, 0x0070  | 102 103 105 106 108 109 111 112
        .word   0x0071, 0x0073, 0x0074, 0x0076, 0x0077, 0x0078, 0x007a, 0x007b  | 113 115 116 118 119 120 122 123
        .word   0x007d, 0x007e, 0x0080, 0x0081, 0x0082, 0x0084, 0x0085, 0x0087  | 125 126 128 129 130 132 133 135
        .word   0x0088, 0x0089, 0x008b, 0x008c, 0x008e, 0x008f, 0x0091, 0x0092  | 136 137 139 140 142 143 145 146
        .word   0x0093, 0x0095, 0x0096, 0x0098, 0x0099, 0x009a, 0x009c, 0x009d  | 147 149 150 152 153 154 156 157
        .word   0x009f, 0x00a0, 0x00a2, 0x00a3, 0x00a4, 0x00a6, 0x00a7, 0x00a9  | 159 160 162 163 164 166 167 169
        .word   0x00aa, 0x00ab, 0x00ad, 0x00ae, 0x00b0, 0x00b1, 0x00b3, 0x00b4  | 170 171 173 174 176 177 179 180
tm_t_skew:                                      | SKEW: k / 128
        .word   0xa000, 0xa001, 0xa002, 0xa002, 0xa003, 0xa004, 0xa005, 0xa005  | 0% 1% 2% 2% 3% 4% 5% 5%
        .word   0xa006, 0xa007, 0xa008, 0xa009, 0xa009, 0xa00a, 0xa00b, 0xa00c  | 6% 7% 8% 9% 9% 10% 11% 12%
        .word   0xa00d, 0xa00d, 0xa00e, 0xa00f, 0xa010, 0xa010, 0xa011, 0xa012  | 13% 13% 14% 15% 16% 16% 17% 18%
        .word   0xa013, 0xa014, 0xa014, 0xa015, 0xa016, 0xa017, 0xa017, 0xa018  | 19% 20% 20% 21% 22% 23% 23% 24%
        .word   0xa019, 0xa01a, 0xa01b, 0xa01b, 0xa01c, 0xa01d, 0xa01e, 0xa01e  | 25% 26% 27% 27% 28% 29% 30% 30%
        .word   0xa01f, 0xa020, 0xa021, 0xa022, 0xa022, 0xa023, 0xa024, 0xa025  | 31% 32% 33% 34% 34% 35% 36% 37%
        .word   0xa026, 0xa026, 0xa027, 0xa028, 0xa029, 0xa029, 0xa02a, 0xa02b  | 38% 38% 39% 40% 41% 41% 42% 43%
        .word   0xa02c, 0xa02d, 0xa02d, 0xa02e, 0xa02f, 0xa030, 0xa030, 0xa031  | 44% 45% 45% 46% 47% 48% 48% 49%
        .word   0xa032, 0xa033, 0xa034, 0xa034, 0xa035, 0xa036, 0xa037, 0xa037  | 50% 51% 52% 52% 53% 54% 55% 55%
        .word   0xa038, 0xa039, 0xa03a, 0xa03b, 0xa03b, 0xa03c, 0xa03d, 0xa03e  | 56% 57% 58% 59% 59% 60% 61% 62%
        .word   0xa03f, 0xa03f, 0xa040, 0xa041, 0xa042, 0xa042, 0xa043, 0xa044  | 63% 63% 64% 65% 66% 66% 67% 68%
        .word   0xa045, 0xa046, 0xa046, 0xa047, 0xa048, 0xa049, 0xa049, 0xa04a  | 69% 70% 70% 71% 72% 73% 73% 74%
        .word   0xa04b, 0xa04c, 0xa04d, 0xa04d, 0xa04e, 0xa04f, 0xa050, 0xa050  | 75% 76% 77% 77% 78% 79% 80% 80%
        .word   0xa051, 0xa052, 0xa053, 0xa054, 0xa054, 0xa055, 0xa056, 0xa057  | 81% 82% 83% 84% 84% 85% 86% 87%
        .word   0xa058, 0xa058, 0xa059, 0xa05a, 0xa05b, 0xa05b, 0xa05c, 0xa05d  | 88% 88% 89% 90% 91% 91% 92% 93%
        .word   0xa05e, 0xa05f, 0xa05f, 0xa060, 0xa061, 0xa062, 0xa062, 0xa063  | 94% 95% 95% 96% 97% 98% 98% 99%
tm_t_sph:                                       | SPH: 360 k / 128 degrees
        .word   0x0000, 0x0003, 0x0006, 0x0008, 0x000b, 0x000e, 0x0011, 0x0014  | 0 3 6 8 11 14 17 20
        .word   0x0017, 0x0019, 0x001c, 0x001f, 0x0022, 0x0025, 0x0027, 0x002a  | 23 25 28 31 34 37 39 42
        .word   0x002d, 0x0030, 0x0033, 0x0035, 0x0038, 0x003b, 0x003e, 0x0041  | 45 48 51 53 56 59 62 65
        .word   0x0044, 0x0046, 0x0049, 0x004c, 0x004f, 0x0052, 0x0054, 0x0057  | 68 70 73 76 79 82 84 87
        .word   0x005a, 0x005d, 0x0060, 0x0062, 0x0065, 0x0068, 0x006b, 0x006e  | 90 93 96 98 101 104 107 110
        .word   0x0071, 0x0073, 0x0076, 0x0079, 0x007c, 0x007f, 0x0081, 0x0084  | 113 115 118 121 124 127 129 132
        .word   0x0087, 0x008a, 0x008d, 0x008f, 0x0092, 0x0095, 0x0098, 0x009b  | 135 138 141 143 146 149 152 155
        .word   0x009e, 0x00a0, 0x00a3, 0x00a6, 0x00a9, 0x00ac, 0x00ae, 0x00b1  | 158 160 163 166 169 172 174 177
        .word   0x00b4, 0x00b7, 0x00ba, 0x00bc, 0x00bf, 0x00c2, 0x00c5, 0x00c8  | 180 183 186 188 191 194 197 200
        .word   0x00cb, 0x00cd, 0x00d0, 0x00d3, 0x00d6, 0x00d9, 0x00db, 0x00de  | 203 205 208 211 214 217 219 222
        .word   0x00e1, 0x00e4, 0x00e7, 0x00e9, 0x00ec, 0x00ef, 0x00f2, 0x00f5  | 225 228 231 233 236 239 242 245
        .word   0x00f8, 0x00fa, 0x00fd, 0x0100, 0x0103, 0x0106, 0x0108, 0x010b  | 248 250 253 256 259 262 264 267
        .word   0x010e, 0x0111, 0x0114, 0x0116, 0x0119, 0x011c, 0x011f, 0x0122  | 270 273 276 278 281 284 287 290
        .word   0x0125, 0x0127, 0x012a, 0x012d, 0x0130, 0x0133, 0x0135, 0x0138  | 293 295 298 301 304 307 309 312
        .word   0x013b, 0x013e, 0x0141, 0x0143, 0x0146, 0x0149, 0x014c, 0x014f  | 315 318 321 323 326 329 332 335
        .word   0x0152, 0x0154, 0x0157, 0x015a, 0x015d, 0x0160, 0x0162, 0x0165  | 338 340 343 346 349 352 354 357
