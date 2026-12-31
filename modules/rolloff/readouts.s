| ROLLOFF -- the knobs' values in the units they set: fmt(buf, value),
| P+0x0ca formatters (docs/firmware/PARAM_PAGES.md section 7), at most five
| characters. HP and LP print Hz, HDEP and LDEP dB. With LINK
| on (the current track's live lane, page-2 slot 6 of the FX page that is
| open) LP is the distance above HP: it prints octaves, and ro_fmt_lp names
| the knob WDTH in the module's own descriptor clone, LP again without; so
| does LINK's own readout, as it is turned. The panel prints a value only while
| its knob turns, and the clone is shared by every track: after a move to a
| track with the other LINK, the name is right once LP or LINK is turned.
|
| A value is a word: bits 9-0 three digits, 11-10 how many follow the point,
| 12 a "k"; bit 14 a string, bits 2-0 which. The tables are rolloff_ref.py's
| laws (verify_rolloff_knobs.py compares every one).
|
| Clobbers d0/d1/a0/a1 (C scratch); d2-d3 saved. No sprintf.

        .set    CUR_TRACK, 0x80000000           | byte: the current track (MIDI.md)
        .set    CUR_PAGE, 0x460d1684            | long: the page, 3 FX1, 4 FX2 (STEP_LOCKS.md)
        .set    LIVE_LANE, 0x80000810           | + 72 * track (PARAM_PAGES.md 5a', 5c)
        .set    LANE_FX1P2, 0x32                | FX1 page 2's six bytes in the lane
        .set    LANE_FX2P2, 0x38                | FX2 page 2's
        .set    NAME_LP, CLONE_ROLLOFF+0x16 | slot 0's name, six bytes

        .text
        .globl  ro_fmt_hp, ro_fmt_lp, ro_fmt_dep, ro_fmt_link

ro_fmt_hp:
        move.l  8(%sp),%d1
        bne     ro_corner
        move.w  #0x4000,%d0                     | 0: OFF
        bra     ro_print
ro_corner:
        lea     ro_t_corner(%pc),%a0
        bra.s   ro_word
ro_fmt_dep:
        move.l  8(%sp),%d1
        lea     ro_t_dep(%pc),%a0
ro_word:
        mvz.w   (%a0,%d1.l*2),%d0
        bra     ro_print

ro_fmt_link:
        move.l  #0x4c500000,%d0                 | "LP"
        move.l  8(%sp),%d1
        beq.s   1f
        move.l  #0x57445448,%d0                 | "WDTH"
1:      move.l  %d0,NAME_LP
        move.w  #0x4000,%d0                     | OFF
        tst.l   %d1
        beq     ro_print
        move.w  #0x4004,%d0                     | ON
        bra     ro_print

ro_fmt_lp:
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
1:      move.l  8(%sp),%d1
        tst.b   (%a1)                           | LINK (slot 6)
        bne.s   2f
        move.l  #0x4c500000,%d0                 | "LP"
        move.l  %d0,NAME_LP
        moveq   #127,%d0
        cmp.l   %d0,%d1
        bne     ro_corner
        bra.s   3f
2:      move.l  #0x57445448,%d0                 | "WDTH" (the field's last two bytes stay 0)
        move.l  %d0,NAME_LP
        moveq   #127,%d0
        cmp.l   %d0,%d1
        beq.s   3f
        move.l  %d1,%d0                         | octaves to a tenth: (value * 10 + 6) / 12
        lsl.l   #2,%d0
        add.l   %d1,%d0
        add.l   %d0,%d0
        addq.l  #6,%d0
        moveq   #12,%d1
        divu.l  %d1,%d0
        ori.l   #0x0400,%d0                     | one digit after the point
        bra     ro_print
3:      move.w  #0x4000,%d0                     | 127: OFF
|       fall through

| ---- ro_print: d0.w = the value word, 4(sp) = buf --------------------------
ro_print:
        move.l  4(%sp),%a0
        btst    #14,%d0
        beq.s   ro_num
        moveq   #7,%d1
        and.l   %d1,%d0
        lea     ro_strings(%pc),%a1
        lsl.l   #3,%d0
        adda.l  %d0,%a1
1:      move.b  (%a1)+,%d0
        move.b  %d0,(%a0)+
        bne.s   1b
        rts
ro_num:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        mvz.w   %d0,%d2                         | the word
        move.l  %d2,%d1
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
        bne.s   4f
        cmpi.l  #2,%d3
        bne.s   5f                              | a leading zero is dropped ...
        moveq   #1,%d4                          | ... unless the point follows it
4:      move.b  %d0,(%a0)+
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
        beq.s   8f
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

        .align  4
ro_strings:                                     | eight bytes each
        .asciz  "OFF\0\0\0\0"
        .asciz  "FULL\0\0\0"
        .asciz  "<.01\0\0\0"
        .asciz  "0\0\0\0\0\0\0"
        .asciz  "ON\0\0\0\0\0"
ro_t_corner:                                    | 20 kHz * 2^((k - 127) / 12)
        .word   0x0482, 0x048a, 0x0492, 0x049b, 0x04a4, 0x04ae, 0x04b8, 0x04c3  | 13.0 13.8 14.6 15.5 16.4 17.4 18.4 19.5
        .word   0x04cf, 0x04db, 0x04e8, 0x04f6, 0x0505, 0x0514, 0x0525, 0x0536  | 20.7 21.9 23.2 24.6 26.1 27.6 29.3 31.0
        .word   0x0548, 0x055c, 0x0571, 0x0587, 0x059e, 0x05b6, 0x05d1, 0x05ec  | 32.8 34.8 36.9 39.1 41.4 43.8 46.5 49.2
        .word   0x0609, 0x0628, 0x0649, 0x066c, 0x0691, 0x06b8, 0x06e1, 0x070d  | 52.1 55.2 58.5 62.0 65.7 69.6 73.7 78.1
        .word   0x073c, 0x076d, 0x07a1, 0x07d8, 0x0068, 0x006e, 0x0075, 0x007c  | 82.8 87.7 92.9 98.4 104 110 117 124
        .word   0x0083, 0x008b, 0x0093, 0x009c, 0x00a6, 0x00af, 0x00ba, 0x00c5  | 131 139 147 156 166 175 186 197
        .word   0x00d1, 0x00dd, 0x00ea, 0x00f8, 0x0107, 0x0116, 0x0127, 0x0138  | 209 221 234 248 263 278 295 312
        .word   0x014b, 0x015f, 0x0174, 0x018a, 0x01a1, 0x01ba, 0x01d4, 0x01f0  | 331 351 372 394 417 442 468 496
        .word   0x020e, 0x022d, 0x024e, 0x0271, 0x0296, 0x02be, 0x02e7, 0x0313  | 526 557 590 625 662 702 743 787
        .word   0x0342, 0x0374, 0x03a8, 0x03e0, 0x1869, 0x186f, 0x1876, 0x187d  | 834 884 936 992 1.05k 1.11k 1.18k 1.25k
        .word   0x1884, 0x188c, 0x1895, 0x189d, 0x18a7, 0x18b1, 0x18bb, 0x18c6  | 1.32k 1.40k 1.49k 1.57k 1.67k 1.77k 1.87k 1.98k
        .word   0x18d2, 0x18df, 0x18ec, 0x18fa, 0x1909, 0x1919, 0x1929, 0x193b  | 2.10k 2.23k 2.36k 2.50k 2.65k 2.81k 2.97k 3.15k
        .word   0x194e, 0x1962, 0x1977, 0x198d, 0x19a4, 0x19bd, 0x19d8, 0x19f4  | 3.34k 3.54k 3.75k 3.97k 4.20k 4.45k 4.72k 5.00k
        .word   0x1a12, 0x1a31, 0x1a53, 0x1a76, 0x1a9b, 0x1ac3, 0x1aed, 0x1b1a  | 5.30k 5.61k 5.95k 6.30k 6.67k 7.07k 7.49k 7.94k
        .word   0x1b49, 0x1b7b, 0x1bb0, 0x1464, 0x146a, 0x1470, 0x1477, 0x147e  | 8.41k 8.91k 9.44k 10.0k 10.6k 11.2k 11.9k 12.6k
        .word   0x1485, 0x148d, 0x1496, 0x149f, 0x14a8, 0x14b2, 0x14bd, 0x14c8  | 13.3k 14.1k 15.0k 15.9k 16.8k 17.8k 18.9k 20.0k
ro_t_dep:                                       | 24 dB * (k / 126)^2, FULL
        .word   0x4003, 0x4002, 0x0801, 0x0801, 0x0802, 0x0804, 0x0805, 0x0807  | 0 <.01 0.01 0.01 0.02 0.04 0.05 0.07
        .word   0x080a, 0x080c, 0x080f, 0x0812, 0x0816, 0x081a, 0x081e, 0x0822  | 0.10 0.12 0.15 0.18 0.22 0.26 0.30 0.34
        .word   0x0827, 0x082c, 0x0831, 0x0837, 0x083c, 0x0843, 0x0849, 0x0850  | 0.39 0.44 0.49 0.55 0.60 0.67 0.73 0.80
        .word   0x0857, 0x085e, 0x0866, 0x086e, 0x0877, 0x087f, 0x0888, 0x0891  | 0.87 0.94 1.02 1.10 1.19 1.27 1.36 1.45
        .word   0x089b, 0x08a5, 0x08af, 0x08b9, 0x08c4, 0x08cf, 0x08da, 0x08e6  | 1.55 1.65 1.75 1.85 1.96 2.07 2.18 2.30
        .word   0x08f2, 0x08fe, 0x090b, 0x0918, 0x0925, 0x0932, 0x0940, 0x094e  | 2.42 2.54 2.67 2.80 2.93 3.06 3.20 3.34
        .word   0x095c, 0x096b, 0x097a, 0x0989, 0x0999, 0x09a9, 0x09b9, 0x09c9  | 3.48 3.63 3.78 3.93 4.09 4.25 4.41 4.57
        .word   0x09da, 0x09eb, 0x09fd, 0x0a0e, 0x0a20, 0x0a33, 0x0a45, 0x0a58  | 4.74 4.91 5.09 5.26 5.44 5.63 5.81 6.00
        .word   0x0a6b, 0x0a7f, 0x0a93, 0x0aa7, 0x0abb, 0x0ad0, 0x0ae5, 0x0afa  | 6.19 6.39 6.59 6.79 6.99 7.20 7.41 7.62
        .word   0x0b10, 0x0b26, 0x0b3c, 0x0b52, 0x0b69, 0x0b80, 0x0b98, 0x0baf  | 7.84 8.06 8.28 8.50 8.73 8.96 9.20 9.43
        .word   0x0bc7, 0x0be0, 0x0466, 0x0468, 0x046b, 0x046d, 0x0470, 0x0472  | 9.67 9.92 10.2 10.4 10.7 10.9 11.2 11.4
        .word   0x0475, 0x0478, 0x047a, 0x047d, 0x0480, 0x0483, 0x0486, 0x0488  | 11.7 12.0 12.2 12.5 12.8 13.1 13.4 13.6
        .word   0x048b, 0x048e, 0x0491, 0x0494, 0x0497, 0x049a, 0x049d, 0x04a0  | 13.9 14.2 14.5 14.8 15.1 15.4 15.7 16.0
        .word   0x04a4, 0x04a7, 0x04aa, 0x04ad, 0x04b0, 0x04b4, 0x04b7, 0x04ba  | 16.4 16.7 17.0 17.3 17.6 18.0 18.3 18.6
        .word   0x04be, 0x04c1, 0x04c4, 0x04c8, 0x04cb, 0x04cf, 0x04d2, 0x04d6  | 19.0 19.3 19.6 20.0 20.3 20.7 21.0 21.4
        .word   0x04da, 0x04dd, 0x04e1, 0x04e5, 0x04e8, 0x04ec, 0x04f0, 0x4001  | 21.8 22.1 22.5 22.9 23.2 23.6 24.0 FULL
