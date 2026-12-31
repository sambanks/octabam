| LOFI2 -- the knobs' values in the units they set: fmt(buf, value),
| P+0x0ca formatters (docs/firmware/PARAM_PAGES.md section 7), at most five
| characters. On a FUNC stop (func_stops.s) the stop's name: 12BIT, 8k, C4;
| between stops the value itself, three digits: 10.5 bits, 9.45k, 262 Hz.
|
| FREQ and FDBK / GAIN follow MODE and RANGE of the FX page that is open, on
| the current track, by func_stops.s's lookup: FREQ has one table per base
| (RING HIGH 60 Hz, SHIFT HIGH 31.25 Hz, LOW 2 Hz); GAIN prints dB in RING,
| FDBK its raw 0..127 in DOWN and UP. MIX is not here: the panel's own number.
|
| A value is a word: bits 9-0 three digits, 11-10 how many follow the point,
| 12 a "k", 13 a "+", 15 a "-"; bit 14 a string, bits 4-0 which.
| verify_lofi2_knobs.py compares every entry with the engine's own laws.
|
| Clobbers d0/d1/a0/a1 (C scratch); d2-d4 saved. No sprintf.

        .set    CUR_TRACK, 0x80000000           | byte: the current track (MIDI.md)
        .set    CUR_PAGE, 0x460d1684            | long: the page, 3 FX1, 4 FX2 (STEP_LOCKS.md)
        .set    LIVE_LANE, 0x80000810           | + 72 * track (PARAM_PAGES.md 5a', 5c)
        .set    LANE_FX1P2, 0x32                | FX1 page 2's six bytes in the lane
        .set    LANE_FX2P2, 0x38                | FX2 page 2's: RANGE +0, MODE +2

        .text
        .globl  lf_fmt_freq, lf_fmt_gain, lf_fmt_srr, lf_fmt_brr, lf_fmt_lpf, lf_fmt_amph

lf_fmt_srr:
        lea     lf_t_srr(%pc),%a0
        bra     lf_word
lf_fmt_brr:
        lea     lf_t_brr(%pc),%a0
        bra     lf_word
lf_fmt_lpf:
        lea     lf_t_lpf(%pc),%a0
        bra     lf_word
lf_fmt_amph:
        lea     lf_t_amph(%pc),%a0
        bra     lf_word

lf_fmt_gain:
        bsr     lf_page2
        lea     lf_t_gain(%pc),%a0
        tst.b   2(%a1)                          | MODE: 0 = RING
        beq     lf_word
        moveq   #127,%d0                        | FDBK: the raw value
        and.l   8(%sp),%d0
        bra     lf_print

lf_fmt_freq:
        bsr     lf_page2
        lea     lf_t_flow(%pc),%a0
        tst.b   (%a1)                           | RANGE: 0 = LOW, 2 Hz in every MODE
        beq     lf_word
        lea     lf_t_fring(%pc),%a0
        tst.b   2(%a1)                          | MODE: 0 = RING
        beq     lf_word
        lea     lf_t_fshift(%pc),%a0
|       fall through

lf_word:                                        | a0 = the knob's 128 words
        moveq   #127,%d1
        and.l   8(%sp),%d1
        mvz.w   (%a0,%d1.l*2),%d0
|       fall through

| ---- lf_print: d0 = the value word, 4(sp) = buf ---------------------------
lf_print:
        move.l  4(%sp),%a0
        btst    #14,%d0
        beq.s   lf_num
        moveq   #31,%d1
        and.l   %d1,%d0
        lea     lf_strings(%pc),%a1
        lsl.l   #3,%d0
        adda.l  %d0,%a1
1:      move.b  (%a1)+,%d0
        move.b  %d0,(%a0)+
        bne.s   1b
        rts
lf_num:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  %d0,%d2                         | the word
        btst    #13,%d2
        beq.s   1f
        move.b  #0x2b,(%a0)+                    | "+"
1:      btst    #15,%d2
        beq.s   1f
        move.b  #0x2d,(%a0)+                    | "-"
1:      move.l  %d2,%d1
        andi.l  #0x3ff,%d1                      | the three digits
        move.l  %d2,%d3
        lsr.l   #8,%d3
        lsr.l   #2,%d3
        moveq   #3,%d0
        and.l   %d0,%d3                         | digits after the point
        moveq   #0,%d4                          | nonzero once a digit is out
        moveq   #0x30,%d0
2:      cmpi.l  #100,%d1
        bcs.s   3f
        subi.l  #100,%d1
        addq.l  #1,%d0
        moveq   #1,%d4
        bra.s   2b
3:      tst.l   %d4
        beq.s   5f                              | a leading zero is dropped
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
        btst    #12,%d2
        beq.s   1f
        move.b  #0x6b,(%a0)+                    | "k"
1:      clr.b   (%a0)
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| ---- lf_page2: a1 = the open FX page's page-2 bytes (d0, d1 scratch) ------
lf_page2:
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
lf_strings:                                     | eight bytes each
        .asciz  "OFF\0\0\0\0"
        .asciz  "24BIT\0\0"
        .asciz  "16BIT\0\0"
        .asciz  "12BIT\0\0"
        .asciz  "10BIT\0\0"
        .asciz  "8BIT\0\0\0"
        .asciz  "6BIT\0\0\0"
        .asciz  "4BIT\0\0\0"
        .asciz  "C2\0\0\0\0\0"
        .asciz  "C3\0\0\0\0\0"
        .asciz  "C4\0\0\0\0\0"
        .asciz  "C5\0\0\0\0\0"
        .asciz  "C6\0\0\0\0\0"
        .asciz  "C7\0\0\0\0\0"
        .asciz  "0dB\0\0\0\0"
        .asciz  "+3dB\0\0\0"
        .asciz  "+6dB\0\0\0"
        .asciz  "+9dB\0\0\0"
        .asciz  "+12dB\0\0"
lf_t_srr:                                       | SRR: the rate, 44.1 kHz * SRR_INC
        .word   0x15b9, 0x15b9, 0x15b9, 0x15b9, 0x15b9, 0x15b9, 0x15b9, 0x15b9  | 44.1k 44.1k 44.1k 44.1k 44.1k 44.1k 44.1k 44.1k
        .word   0x15b2, 0x1597, 0x1580, 0x156a, 0x1557, 0x1546, 0x1536, 0x1527  | 43.4k 40.7k 38.4k 36.2k 34.3k 32.6k 31.0k 29.5k
        .word   0x151a, 0x150e, 0x1503, 0x14f8, 0x14ef, 0x14e6, 0x1016, 0x14d5  | 28.2k 27.0k 25.9k 24.8k 23.9k 23.0k 22k 21.3k
        .word   0x14ce, 0x14c7, 0x14c1, 0x14ba, 0x14b5, 0x14af, 0x14aa, 0x14a5  | 20.6k 19.9k 19.3k 18.6k 18.1k 17.5k 17.0k 16.5k
        .word   0x1010, 0x149c, 0x1498, 0x1494, 0x1490, 0x148c, 0x1489, 0x1485  | 16k 15.6k 15.2k 14.8k 14.4k 14.0k 13.7k 13.3k
        .word   0x1482, 0x147f, 0x147c, 0x1479, 0x1476, 0x1474, 0x1471, 0x100b  | 13.0k 12.7k 12.4k 12.1k 11.8k 11.6k 11.3k 11k
        .word   0x146d, 0x146a, 0x1468, 0x1466, 0x1464, 0x1bd4, 0x1bc1, 0x1baf  | 10.9k 10.6k 10.4k 10.2k 10.0k 9.80k 9.61k 9.43k
        .word   0x1b9d, 0x1b8c, 0x1b7c, 0x1b6b, 0x1b5c, 0x1b4d, 0x1b3e, 0x1b30  | 9.25k 9.08k 8.92k 8.75k 8.60k 8.45k 8.30k 8.16k
        .word   0x1008, 0x1b14, 0x1b07, 0x1afb, 0x1aee, 0x1ae2, 0x1ad6, 0x1acb  | 8k 7.88k 7.75k 7.63k 7.50k 7.38k 7.26k 7.15k
        .word   0x1ac0, 0x1ab5, 0x1aaa, 0x1aa0, 0x1a96, 0x1a8c, 0x1a83, 0x1a7a  | 7.04k 6.93k 6.82k 6.72k 6.62k 6.52k 6.43k 6.34k
        .word   0x1a70, 0x1a68, 0x1a5f, 0x1a56, 0x1a4e, 0x1a46, 0x1a3e, 0x1a36  | 6.24k 6.16k 6.07k 5.98k 5.90k 5.82k 5.74k 5.66k
        .word   0x1a2f, 0x1437, 0x1a20, 0x1a19, 0x1a12, 0x1a0b, 0x1a05, 0x19fe  | 5.59k 5.5k 5.44k 5.37k 5.30k 5.23k 5.17k 5.10k
        .word   0x19f8, 0x19f2, 0x19ec, 0x19e6, 0x19e0, 0x19da, 0x19d4, 0x19cf  | 5.04k 4.98k 4.92k 4.86k 4.80k 4.74k 4.68k 4.63k
        .word   0x19c9, 0x19c4, 0x19bf, 0x19ba, 0x19b5, 0x19b0, 0x19ab, 0x19a6  | 4.57k 4.52k 4.47k 4.42k 4.37k 4.32k 4.27k 4.22k
        .word   0x19a2, 0x199d, 0x1998, 0x1994, 0x1004, 0x198b, 0x1987, 0x1983  | 4.18k 4.13k 4.08k 4.04k 4k 3.95k 3.91k 3.87k
        .word   0x197f, 0x197b, 0x1977, 0x1973, 0x196f, 0x196c, 0x1968, 0x1964  | 3.83k 3.79k 3.75k 3.71k 3.67k 3.64k 3.60k 3.56k
lf_t_brr:                                       | BRR: 24 - BRR_E, bits
        .word   0x4001, 0x04f0, 0x04f0, 0x04f0, 0x04ef, 0x04ec, 0x04e9, 0x04e7  | 24BIT 24.0 24.0 24.0 23.9 23.6 23.3 23.1
        .word   0x04e4, 0x04e1, 0x04df, 0x04dc, 0x04da, 0x04d7, 0x04d4, 0x04d2  | 22.8 22.5 22.3 22.0 21.8 21.5 21.2 21.0
        .word   0x04cf, 0x04cd, 0x04ca, 0x04c8, 0x04c5, 0x04c3, 0x04c0, 0x04be  | 20.7 20.5 20.2 20.0 19.7 19.5 19.2 19.0
        .word   0x04bc, 0x04b9, 0x04b7, 0x04b4, 0x04b2, 0x04b0, 0x04ad, 0x04ab  | 18.8 18.5 18.3 18.0 17.8 17.6 17.3 17.1
        .word   0x04a9, 0x04a7, 0x04a4, 0x04a2, 0x4002, 0x049e, 0x049c, 0x049a  | 16.9 16.7 16.4 16.2 16BIT 15.8 15.6 15.4
        .word   0x0497, 0x0495, 0x0493, 0x0491, 0x048f, 0x048d, 0x048b, 0x0489  | 15.1 14.9 14.7 14.5 14.3 14.1 13.9 13.7
        .word   0x0487, 0x0485, 0x0483, 0x0481, 0x047f, 0x047d, 0x047b, 0x0479  | 13.5 13.3 13.1 12.9 12.7 12.5 12.3 12.1
        .word   0x4003, 0x0476, 0x0474, 0x0472, 0x0470, 0x046f, 0x046d, 0x046b  | 12BIT 11.8 11.6 11.4 11.2 11.1 10.9 10.7
        .word   0x0469, 0x0468, 0x0466, 0x4004, 0x0463, 0x0461, 0x045f, 0x045e  | 10.5 10.4 10.2 10BIT 9.9 9.7 9.5 9.4
        .word   0x045c, 0x045b, 0x0459, 0x0458, 0x0456, 0x0455, 0x0453, 0x0452  | 9.2 9.1 8.9 8.8 8.6 8.5 8.3 8.2
        .word   0x4005, 0x044f, 0x044d, 0x044c, 0x044b, 0x0449, 0x0448, 0x0447  | 8BIT 7.9 7.7 7.6 7.5 7.3 7.2 7.1
        .word   0x0445, 0x0444, 0x0443, 0x0441, 0x0440, 0x043f, 0x043e, 0x043d  | 6.9 6.8 6.7 6.5 6.4 6.3 6.2 6.1
        .word   0x4006, 0x043a, 0x0439, 0x0438, 0x0437, 0x0436, 0x0435, 0x0434  | 6BIT 5.8 5.7 5.6 5.5 5.4 5.3 5.2
        .word   0x0433, 0x0432, 0x0431, 0x0430, 0x042f, 0x042e, 0x042d, 0x042c  | 5.1 5.0 4.9 4.8 4.7 4.6 4.5 4.4
        .word   0x042b, 0x042a, 0x0429, 0x0428, 0x4007, 0x0427, 0x0426, 0x0425  | 4.3 4.2 4.1 4.0 4BIT 3.9 3.8 3.7
        .word   0x0424, 0x0424, 0x0423, 0x0422, 0x0422, 0x0421, 0x0420, 0x0420  | 3.6 3.6 3.5 3.4 3.4 3.3 3.2 3.2
lf_t_lpf:                                       | LPF: the corner, 100 Hz * 160^(k / 126)
        .word   0x0064, 0x0068, 0x006c, 0x0071, 0x0075, 0x007a, 0x007f, 0x0085  | 100 104 108 113 117 122 127 133
        .word   0x008a, 0x0090, 0x0096, 0x009c, 0x00a2, 0x00a9, 0x00b0, 0x00b7  | 138 144 150 156 162 169 176 183
        .word   0x00be, 0x00c6, 0x00ce, 0x00d7, 0x00e0, 0x00e9, 0x00f3, 0x00fa  | 190 198 206 215 224 233 243 250
        .word   0x0107, 0x0112, 0x011d, 0x0129, 0x0135, 0x0142, 0x014f, 0x015d  | 263 274 285 297 309 322 335 349
        .word   0x016b, 0x017a, 0x0189, 0x019a, 0x01aa, 0x01bc, 0x01ce, 0x01e1  | 363 378 393 410 426 444 462 481
        .word   0x01f4, 0x0209, 0x021f, 0x0235, 0x024c, 0x0265, 0x027e, 0x0298  | 500 521 543 565 588 613 638 664
        .word   0x02b3, 0x02d0, 0x02ed, 0x030c, 0x032c, 0x034e, 0x0370, 0x0394  | 691 720 749 780 812 846 880 916
        .word   0x03ba, 0x1001, 0x1867, 0x186c, 0x1870, 0x1875, 0x1879, 0x187e  | 954 1k 1.03k 1.08k 1.12k 1.17k 1.21k 1.26k
        .word   0x1884, 0x1889, 0x188f, 0x1895, 0x189b, 0x18a1, 0x18a8, 0x18af  | 1.32k 1.37k 1.43k 1.49k 1.55k 1.61k 1.68k 1.75k
        .word   0x18b6, 0x18bd, 0x1002, 0x18cd, 0x18d6, 0x18de, 0x18e7, 0x18f1  | 1.82k 1.89k 2k 2.05k 2.14k 2.22k 2.31k 2.41k
        .word   0x18fb, 0x1905, 0x1910, 0x191b, 0x1927, 0x1933, 0x193f, 0x194d  | 2.51k 2.61k 2.72k 2.83k 2.95k 3.07k 3.19k 3.33k
        .word   0x195a, 0x1968, 0x1977, 0x1987, 0x1004, 0x19a7, 0x19b9, 0x19cb  | 3.46k 3.60k 3.75k 3.91k 4k 4.23k 4.41k 4.59k
        .word   0x19de, 0x19f2, 0x1a06, 0x1a1b, 0x1a31, 0x1a49, 0x1a61, 0x1a7a  | 4.78k 4.98k 5.18k 5.39k 5.61k 5.85k 6.09k 6.34k
        .word   0x1a94, 0x1aaf, 0x1acb, 0x1ae8, 0x1b07, 0x1008, 0x1b48, 0x1b6a  | 6.60k 6.87k 7.15k 7.44k 7.75k 8k 8.40k 8.74k
        .word   0x1b8e, 0x1bb4, 0x1bdb, 0x1467, 0x146b, 0x146f, 0x1474, 0x1479  | 9.10k 9.48k 9.87k 10.3k 10.7k 11.1k 11.6k 12.1k
        .word   0x147e, 0x1483, 0x1488, 0x148e, 0x1494, 0x149a, 0x14a0, 0x4000  | 12.6k 13.1k 13.6k 14.2k 14.8k 15.4k 16.0k OFF
lf_t_gain:                                      | GAIN: k / 64 octaves, in dB
        .word   0x400e, 0x2401, 0x2402, 0x2403, 0x2404, 0x2405, 0x2406, 0x2407  | 0dB +0.1 +0.2 +0.3 +0.4 +0.5 +0.6 +0.7
        .word   0x2408, 0x2408, 0x2409, 0x240a, 0x240b, 0x240c, 0x240d, 0x240e  | +0.8 +0.8 +0.9 +1.0 +1.1 +1.2 +1.3 +1.4
        .word   0x240f, 0x2410, 0x2411, 0x2412, 0x2413, 0x2414, 0x2415, 0x2416  | +1.5 +1.6 +1.7 +1.8 +1.9 +2.0 +2.1 +2.2
        .word   0x2417, 0x2418, 0x2418, 0x2419, 0x241a, 0x241b, 0x241c, 0x241d  | +2.3 +2.4 +2.4 +2.5 +2.6 +2.7 +2.8 +2.9
        .word   0x400f, 0x241f, 0x2420, 0x2421, 0x2422, 0x2423, 0x2424, 0x2425  | +3dB +3.1 +3.2 +3.3 +3.4 +3.5 +3.6 +3.7
        .word   0x2426, 0x2427, 0x2428, 0x2428, 0x2429, 0x242a, 0x242b, 0x242c  | +3.8 +3.9 +4.0 +4.0 +4.1 +4.2 +4.3 +4.4
        .word   0x242d, 0x242e, 0x242f, 0x2430, 0x2431, 0x2432, 0x2433, 0x2434  | +4.5 +4.6 +4.7 +4.8 +4.9 +5.0 +5.1 +5.2
        .word   0x2435, 0x2436, 0x2437, 0x2438, 0x2438, 0x2439, 0x243a, 0x243b  | +5.3 +5.4 +5.5 +5.6 +5.6 +5.7 +5.8 +5.9
        .word   0x4010, 0x243d, 0x243e, 0x243f, 0x2440, 0x2441, 0x2442, 0x2443  | +6dB +6.1 +6.2 +6.3 +6.4 +6.5 +6.6 +6.7
        .word   0x2444, 0x2445, 0x2446, 0x2447, 0x2447, 0x2448, 0x2449, 0x244a  | +6.8 +6.9 +7.0 +7.1 +7.1 +7.2 +7.3 +7.4
        .word   0x244b, 0x244c, 0x244d, 0x244e, 0x244f, 0x2450, 0x2451, 0x2452  | +7.5 +7.6 +7.7 +7.8 +7.9 +8.0 +8.1 +8.2
        .word   0x2453, 0x2454, 0x2455, 0x2456, 0x2457, 0x2457, 0x2458, 0x2459  | +8.3 +8.4 +8.5 +8.6 +8.7 +8.7 +8.8 +8.9
        .word   0x4011, 0x245b, 0x245c, 0x245d, 0x245e, 0x245f, 0x2460, 0x2461  | +9dB +9.1 +9.2 +9.3 +9.4 +9.5 +9.6 +9.7
        .word   0x2462, 0x2463, 0x2464, 0x2465, 0x2466, 0x2467, 0x2467, 0x2468  | +9.8 +9.9 +10.0 +10.1 +10.2 +10.3 +10.3 +10.4
        .word   0x2469, 0x246a, 0x246b, 0x246c, 0x246d, 0x246e, 0x246f, 0x2470  | +10.5 +10.6 +10.7 +10.8 +10.9 +11.0 +11.1 +11.2
        .word   0x2471, 0x2472, 0x2473, 0x2474, 0x2475, 0x2476, 0x2477, 0x4012  | +11.3 +11.4 +11.5 +11.6 +11.7 +11.8 +11.9 +12dB
lf_t_amph:                                      | AMPH: (k - 64) * 90 / 64 degrees
        .word   0x805a, 0x8059, 0x8057, 0x8056, 0x8054, 0x8053, 0x8052, 0x8050  | -90 -89 -87 -86 -84 -83 -82 -80
        .word   0x804f, 0x804d, 0x804c, 0x804b, 0x8049, 0x8048, 0x8046, 0x8045  | -79 -77 -76 -75 -73 -72 -70 -69
        .word   0x8044, 0x8042, 0x8041, 0x803f, 0x803e, 0x803c, 0x803b, 0x803a  | -68 -66 -65 -63 -62 -60 -59 -58
        .word   0x8038, 0x8037, 0x8035, 0x8034, 0x8033, 0x8031, 0x8030, 0x802e  | -56 -55 -53 -52 -51 -49 -48 -46
        .word   0x802d, 0x802c, 0x802a, 0x8029, 0x8027, 0x8026, 0x8025, 0x8023  | -45 -44 -42 -41 -39 -38 -37 -35
        .word   0x8022, 0x8020, 0x801f, 0x801e, 0x801c, 0x801b, 0x8019, 0x8018  | -34 -32 -31 -30 -28 -27 -25 -24
        .word   0x8017, 0x8015, 0x8014, 0x8012, 0x8011, 0x800f, 0x800e, 0x800d  | -23 -21 -20 -18 -17 -15 -14 -13
        .word   0x800b, 0x800a, 0x8008, 0x8007, 0x8006, 0x8004, 0x8003, 0x8001  | -11 -10 -8 -7 -6 -4 -3 -1
        .word   0x0000, 0x2001, 0x2003, 0x2004, 0x2006, 0x2007, 0x2008, 0x200a  | 0 +1 +3 +4 +6 +7 +8 +10
        .word   0x200b, 0x200d, 0x200e, 0x200f, 0x2011, 0x2012, 0x2014, 0x2015  | +11 +13 +14 +15 +17 +18 +20 +21
        .word   0x2017, 0x2018, 0x2019, 0x201b, 0x201c, 0x201e, 0x201f, 0x2020  | +23 +24 +25 +27 +28 +30 +31 +32
        .word   0x2022, 0x2023, 0x2025, 0x2026, 0x2027, 0x2029, 0x202a, 0x202c  | +34 +35 +37 +38 +39 +41 +42 +44
        .word   0x202d, 0x202e, 0x2030, 0x2031, 0x2033, 0x2034, 0x2035, 0x2037  | +45 +46 +48 +49 +51 +52 +53 +55
        .word   0x2038, 0x203a, 0x203b, 0x203c, 0x203e, 0x203f, 0x2041, 0x2042  | +56 +58 +59 +60 +62 +63 +65 +66
        .word   0x2044, 0x2045, 0x2046, 0x2048, 0x2049, 0x204b, 0x204c, 0x204d  | +68 +69 +70 +72 +73 +75 +76 +77
        .word   0x204f, 0x2050, 0x2052, 0x2053, 0x2054, 0x2056, 0x2057, 0x2059  | +79 +80 +82 +83 +84 +86 +87 +89
lf_t_flow:                                      | FREQ, LOW: 2 Hz up
        .word   0x08c8, 0x08ce, 0x08d5, 0x08dc, 0x08e3, 0x08eb, 0x08f2, 0x08fb  | 2.00 2.06 2.13 2.20 2.27 2.35 2.42 2.51
        .word   0x0903, 0x090c, 0x0915, 0x091e, 0x0928, 0x0932, 0x093c, 0x0946  | 2.59 2.68 2.77 2.86 2.96 3.06 3.16 3.26
        .word   0x0951, 0x095c, 0x0968, 0x0973, 0x0980, 0x098c, 0x0998, 0x09a5  | 3.37 3.48 3.60 3.71 3.84 3.96 4.08 4.21
        .word   0x09b3, 0x09c1, 0x09d0, 0x09e0, 0x09f0, 0x0a00, 0x0a11, 0x0a23  | 4.35 4.49 4.64 4.80 4.96 5.12 5.29 5.47
        .word   0x0a36, 0x0a49, 0x0a5c, 0x0a71, 0x0a86, 0x0a9b, 0x0ab1, 0x0ac8  | 5.66 5.85 6.04 6.25 6.46 6.67 6.89 7.12
        .word   0x0adf, 0x0af7, 0x0b0f, 0x0b28, 0x0b42, 0x0b5d, 0x0b79, 0x0b96  | 7.35 7.59 7.83 8.08 8.34 8.61 8.89 9.18
        .word   0x0bb5, 0x0bd4, 0x0465, 0x0469, 0x046c, 0x0470, 0x0474, 0x0478  | 9.49 9.80 10.1 10.5 10.8 11.2 11.6 12.0
        .word   0x047c, 0x0480, 0x0484, 0x0488, 0x048d, 0x0491, 0x0496, 0x049b  | 12.4 12.8 13.2 13.6 14.1 14.5 15.0 15.5
        .word   0x04a0, 0x04a5, 0x04aa, 0x04b0, 0x04b6, 0x04bc, 0x04c2, 0x04c8  | 16.0 16.5 17.0 17.6 18.2 18.8 19.4 20.0
        .word   0x04cf, 0x04d6, 0x04dd, 0x04e5, 0x04ed, 0x04f4, 0x04fd, 0x0505  | 20.7 21.4 22.1 22.9 23.7 24.4 25.3 26.1
        .word   0x050e, 0x0517, 0x0520, 0x0529, 0x0533, 0x053d, 0x0547, 0x0551  | 27.0 27.9 28.8 29.7 30.7 31.7 32.7 33.7
        .word   0x055c, 0x0567, 0x0573, 0x0580, 0x058c, 0x059a, 0x05a8, 0x05b6  | 34.8 35.9 37.1 38.4 39.6 41.0 42.4 43.8
        .word   0x05c5, 0x05d4, 0x05e4, 0x05f4, 0x0604, 0x0616, 0x0627, 0x0639  | 45.3 46.8 48.4 50.0 51.6 53.4 55.1 56.9
        .word   0x064c, 0x065f, 0x0673, 0x0687, 0x069b, 0x06b1, 0x06c7, 0x06df  | 58.8 60.7 62.7 64.7 66.7 68.9 71.1 73.5
        .word   0x06f7, 0x0710, 0x072b, 0x0746, 0x0762, 0x077f, 0x079d, 0x07bd  | 75.9 78.4 81.1 83.8 86.6 89.5 92.5 95.7
        .word   0x07dd, 0x0066, 0x006a, 0x006d, 0x0071, 0x0074, 0x0078, 0x007c  | 98.9 102 106 109 113 116 120 124
lf_t_fring:                                     | FREQ, RING HIGH: 60 Hz up
        .word   0x0658, 0x066b, 0x067f, 0x4008, 0x06aa, 0x06c0, 0x06d8, 0x06f0  | 60.0 61.9 63.9 C2 68.2 70.4 72.8 75.2
        .word   0x0709, 0x0723, 0x073f, 0x075b, 0x0777, 0x0795, 0x07b4, 0x07d4  | 77.7 80.3 83.1 85.9 88.7 91.7 94.8 98.0
        .word   0x0065, 0x0069, 0x006c, 0x0070, 0x0073, 0x0077, 0x007b, 0x007f  | 101 105 108 112 115 119 123 127
        .word   0x4009, 0x0087, 0x008b, 0x0090, 0x0095, 0x009a, 0x009f, 0x00a4  | C3 135 139 144 149 154 159 164
        .word   0x00aa, 0x00b0, 0x00b5, 0x00bc, 0x00c2, 0x00c8, 0x00cf, 0x00d6  | 170 176 181 188 194 200 207 214
        .word   0x00dd, 0x00e4, 0x00eb, 0x00f3, 0x00fa, 0x400a, 0x010b, 0x0114  | 221 228 235 243 250 C4 267 276
        .word   0x011d, 0x0126, 0x0130, 0x013a, 0x0145, 0x0150, 0x015b, 0x0167  | 285 294 304 314 325 336 347 359
        .word   0x0173, 0x017f, 0x018c, 0x0199, 0x01a7, 0x01b5, 0x01c3, 0x01d1  | 371 383 396 409 423 437 451 465
        .word   0x01e0, 0x01f0, 0x01ff, 0x400b, 0x0221, 0x0233, 0x0246, 0x025a  | 480 496 511 C5 545 563 582 602
        .word   0x026e, 0x0283, 0x0298, 0x02af, 0x02c6, 0x02de, 0x02f6, 0x0310  | 622 643 664 687 710 734 758 784
        .word   0x032a, 0x0344, 0x0360, 0x037c, 0x0399, 0x03b7, 0x03d5, 0x1865  | 810 836 864 892 921 951 981 1.01k
        .word   0x400c, 0x186c, 0x186f, 0x1873, 0x1877, 0x187b, 0x187f, 0x1883  | C6 1.08k 1.11k 1.15k 1.19k 1.23k 1.27k 1.31k
        .word   0x1888, 0x188c, 0x1891, 0x1896, 0x189b, 0x18a0, 0x18a5, 0x18ab  | 1.36k 1.40k 1.45k 1.50k 1.55k 1.60k 1.65k 1.71k
        .word   0x18b1, 0x18b6, 0x18bc, 0x18c2, 0x18c8, 0x400d, 0x18d5, 0x18dc  | 1.77k 1.82k 1.88k 1.94k 2.00k C7 2.13k 2.20k
        .word   0x18e4, 0x18eb, 0x18f3, 0x18fb, 0x1904, 0x190d, 0x1916, 0x191f  | 2.28k 2.35k 2.43k 2.51k 2.60k 2.69k 2.78k 2.87k
        .word   0x1929, 0x1933, 0x193d, 0x1947, 0x1952, 0x195d, 0x1969, 0x1974  | 2.97k 3.07k 3.17k 3.27k 3.38k 3.49k 3.61k 3.72k
lf_t_fshift:                                    | FREQ, DOWN and UP HIGH: 31.25 Hz up
        .word   0x0539, 0x0542, 0x054d, 0x0557, 0x0563, 0x056e, 0x057b, 0x0587  | 31.3 32.2 33.3 34.3 35.5 36.6 37.9 39.1
        .word   0x0595, 0x05a2, 0x05b0, 0x05bf, 0x05ce, 0x05dd, 0x05ed, 0x05fe  | 40.5 41.8 43.2 44.7 46.2 47.7 49.3 51.0
        .word   0x060f, 0x0620, 0x0632, 0x0644, 0x0657, 0x066a, 0x067e, 0x0692  | 52.7 54.4 56.2 58.0 59.9 61.8 63.8 65.8
        .word   0x06a8, 0x06be, 0x06d5, 0x06ed, 0x0706, 0x0720, 0x073b, 0x0757  | 68.0 70.2 72.5 74.9 77.4 80.0 82.7 85.5
        .word   0x0774, 0x0792, 0x07b0, 0x07d0, 0x0065, 0x0068, 0x006c, 0x006f  | 88.4 91.4 94.4 97.6 101 104 108 111
        .word   0x0073, 0x0077, 0x007a, 0x007e, 0x0082, 0x0086, 0x008b, 0x008f  | 115 119 122 126 130 134 139 143
        .word   0x0094, 0x0099, 0x009e, 0x00a4, 0x00a9, 0x00af, 0x00b5, 0x00bb  | 148 153 158 164 169 175 181 187
        .word   0x00c1, 0x00c8, 0x00ce, 0x00d5, 0x00dc, 0x00e3, 0x00eb, 0x00f2  | 193 200 206 213 220 227 235 242
        .word   0x00fa, 0x0102, 0x010a, 0x0113, 0x011c, 0x0125, 0x012f, 0x0139  | 250 258 266 275 284 293 303 313
        .word   0x0144, 0x014f, 0x015a, 0x0165, 0x0171, 0x017e, 0x018b, 0x0198  | 324 335 346 357 369 382 395 408
        .word   0x01a5, 0x01b3, 0x01c2, 0x01d0, 0x01df, 0x01ef, 0x01fe, 0x020f  | 421 435 450 464 479 495 510 527
        .word   0x0220, 0x0231, 0x0244, 0x0257, 0x026b, 0x0280, 0x0296, 0x02ac  | 544 561 580 599 619 640 662 684
        .word   0x02c3, 0x02db, 0x02f3, 0x030d, 0x0327, 0x0342, 0x035d, 0x037a  | 707 731 755 781 807 834 861 890
        .word   0x0397, 0x03b5, 0x03d3, 0x1865, 0x1868, 0x186c, 0x186f, 0x1873  | 919 949 979 1.01k 1.04k 1.08k 1.11k 1.15k
        .word   0x1877, 0x187b, 0x187f, 0x1883, 0x1887, 0x188c, 0x1891, 0x1895  | 1.19k 1.23k 1.27k 1.31k 1.35k 1.40k 1.45k 1.49k
        .word   0x189a, 0x18a0, 0x18a5, 0x18aa, 0x18b0, 0x18b6, 0x18bc, 0x18c2  | 1.54k 1.60k 1.65k 1.70k 1.76k 1.82k 1.88k 1.94k
