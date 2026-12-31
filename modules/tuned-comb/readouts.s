| TUNED COMB -- the knobs' values in the units they set: fmt(buf, value),
| P+0x0ca formatters (docs/firmware/PARAM_PAGES.md section 7), at most five
| characters. On a FUNC stop (func_stops.s) the stop's name; between stops the
| value itself. LOFI2's form (modules/lofi2/readouts.s).
|
| FINE reads cents, LP the corner in Hz, FB the decay time (T60) in seconds, "-"
| below 64, where the polarity flips and the note drops an octave. PTCH (stock's
| note names) and MIX are not here.
|
| A value is a word: bits 9-0 the digits, 11-10 how many follow the point,
| 12 a "k", 13 a "+", 15 a "-";
| bit 14 a string, bits 5-0 which. verify_tuned_comb_knobs.py compares every
| entry with the engine's own laws.
|
| Clobbers d0/d1/a0/a1 (C scratch); d2-d4 saved. No sprintf.

        .text
        .globl  tc_fmt_fine, tc_fmt_lp, tc_fmt_fb

tc_fmt_fine:
        lea     tc_t_fine(%pc),%a0
        bra     tc_word
tc_fmt_lp:
        lea     tc_t_lp(%pc),%a0
        bra     tc_word
tc_fmt_fb:
        lea     tc_t_fb(%pc),%a0
|       fall through

tc_word:                                         | a0 = the knob's 128 words
        moveq   #127,%d1
        and.l   8(%sp),%d1
        mvz.w   (%a0,%d1.l*2),%d0
|       fall through

| ---- tc_print: d0 = the value word, 4(sp) = buf ---------------------------
tc_print:
        move.l  4(%sp),%a0
        btst    #14,%d0
        beq.s   tc_num
        moveq   #63,%d1
        and.l   %d1,%d0
        lea     tc_strings(%pc),%a1
        lsl.l   #3,%d0
        adda.l  %d0,%a1
1:      move.b  (%a1)+,%d0
        move.b  %d0,(%a0)+
        bne.s   1b
        rts
tc_num:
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
        andi.l  #0x3ff,%d1                      | the digits' number, 0..1023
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
        btst    #12,%d2
        beq.s   1f
        move.b  #0x6b,(%a0)+                    | "k"
1:      clr.b   (%a0)
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

        .align  4
tc_strings:                                     | eight bytes each
        .asciz  "-100c\0\0"
        .asciz  "-50c\0\0\0"
        .asciz  "0c\0\0\0\0\0"
        .asciz  "+50c\0\0\0"
        .asciz  "+98c\0\0\0"
        .asciz  "125\0\0\0\0"
        .asciz  "250\0\0\0\0"
        .asciz  "500\0\0\0\0"
        .asciz  "1k\0\0\0\0\0"
        .asciz  "2k\0\0\0\0\0"
        .asciz  "4k\0\0\0\0\0"
        .asciz  "8k\0\0\0\0\0"
        .asciz  "OFF\0\0\0\0"
        .asciz  "-30s\0\0\0"
        .asciz  "-10s\0\0\0"
        .asciz  "-5s\0\0\0\0"
        .asciz  "-2s\0\0\0\0"
        .asciz  "-1s\0\0\0\0"
        .asciz  "-0.5s\0\0"
        .asciz  "0.5s\0\0\0"
        .asciz  "1s\0\0\0\0\0"
        .asciz  "2s\0\0\0\0\0"
        .asciz  "5s\0\0\0\0\0"
        .asciz  "10s\0\0\0\0"
        .asciz  "30s\0\0\0\0"
tc_t_fine:                                      | FINE: 100 (k - 64) / 64 cents
        .word   0x4000, 0x8062, 0x8061, 0x805f, 0x805e, 0x805c, 0x805b, 0x8059  | -100c -98 -97 -95 -94 -92 -91 -89
        .word   0x8058, 0x8056, 0x8054, 0x8053, 0x8051, 0x8050, 0x804e, 0x804d  | -88 -86 -84 -83 -81 -80 -78 -77
        .word   0x804b, 0x8049, 0x8048, 0x8046, 0x8045, 0x8043, 0x8042, 0x8040  | -75 -73 -72 -70 -69 -67 -66 -64
        .word   0x803f, 0x803d, 0x803b, 0x803a, 0x8038, 0x8037, 0x8035, 0x8034  | -63 -61 -59 -58 -56 -55 -53 -52
        .word   0x4001, 0x8030, 0x802f, 0x802d, 0x802c, 0x802a, 0x8029, 0x8027  | -50c -48 -47 -45 -44 -42 -41 -39
        .word   0x8026, 0x8024, 0x8022, 0x8021, 0x801f, 0x801e, 0x801c, 0x801b  | -38 -36 -34 -33 -31 -30 -28 -27
        .word   0x8019, 0x8017, 0x8016, 0x8014, 0x8013, 0x8011, 0x8010, 0x800e  | -25 -23 -22 -20 -19 -17 -16 -14
        .word   0x800d, 0x800b, 0x8009, 0x8008, 0x8006, 0x8005, 0x8003, 0x8002  | -13 -11 -9 -8 -6 -5 -3 -2
        .word   0x4002, 0x2002, 0x2003, 0x2005, 0x2006, 0x2008, 0x2009, 0x200b  | 0c +2 +3 +5 +6 +8 +9 +11
        .word   0x200d, 0x200e, 0x2010, 0x2011, 0x2013, 0x2014, 0x2016, 0x2017  | +13 +14 +16 +17 +19 +20 +22 +23
        .word   0x2019, 0x201b, 0x201c, 0x201e, 0x201f, 0x2021, 0x2022, 0x2024  | +25 +27 +28 +30 +31 +33 +34 +36
        .word   0x2026, 0x2027, 0x2029, 0x202a, 0x202c, 0x202d, 0x202f, 0x2030  | +38 +39 +41 +42 +44 +45 +47 +48
        .word   0x4003, 0x2034, 0x2035, 0x2037, 0x2038, 0x203a, 0x203b, 0x203d  | +50c +52 +53 +55 +56 +58 +59 +61
        .word   0x203f, 0x2040, 0x2042, 0x2043, 0x2045, 0x2046, 0x2048, 0x2049  | +63 +64 +66 +67 +69 +70 +72 +73
        .word   0x204b, 0x204d, 0x204e, 0x2050, 0x2051, 0x2053, 0x2054, 0x2056  | +75 +77 +78 +80 +81 +83 +84 +86
        .word   0x2058, 0x2059, 0x205b, 0x205c, 0x205e, 0x205f, 0x2061, 0x4004  | +88 +89 +91 +92 +94 +95 +97 +98c
tc_t_lp:                                        | LP: 20 kHz * 2^((k - 127) / 16)
        .word   0x0730, 0x0754, 0x077a, 0x07a1, 0x07ca, 0x0065, 0x006a, 0x006e  | 81.6 85.2 89.0 92.9 97.0 101 106 110
        .word   0x0073, 0x0078, 0x4005, 0x0083, 0x0089, 0x008f, 0x0096, 0x009c  | 115 120 125 131 137 143 150 156
        .word   0x00a3, 0x00aa, 0x00b2, 0x00ba, 0x00c2, 0x00cb, 0x00d4, 0x00dd  | 163 170 178 186 194 203 212 221
        .word   0x00e7, 0x00f1, 0x4006, 0x0107, 0x0112, 0x011f, 0x012b, 0x0139  | 231 241 250 263 274 287 299 313
        .word   0x0146, 0x0155, 0x0164, 0x0174, 0x0184, 0x0195, 0x01a7, 0x01ba  | 326 341 356 372 388 405 423 442
        .word   0x01ce, 0x01e2, 0x4007, 0x020e, 0x0225, 0x023d, 0x0257, 0x0271  | 462 482 500 526 549 573 599 625
        .word   0x028d, 0x02aa, 0x02c8, 0x02e7, 0x0308, 0x032b, 0x034e, 0x0374  | 653 682 712 743 776 811 846 884
        .word   0x039b, 0x03c4, 0x4008, 0x1869, 0x186e, 0x1873, 0x1878, 0x187d  | 923 964 1k 1.05k 1.10k 1.15k 1.20k 1.25k
        .word   0x1883, 0x1888, 0x188e, 0x1895, 0x189b, 0x18a2, 0x18a9, 0x18b1  | 1.31k 1.36k 1.42k 1.49k 1.55k 1.62k 1.69k 1.77k
        .word   0x18b9, 0x18c1, 0x4009, 0x18d2, 0x18dc, 0x18e5, 0x18ef, 0x18fa  | 1.85k 1.93k 2k 2.10k 2.20k 2.29k 2.39k 2.50k
        .word   0x1905, 0x1911, 0x191d, 0x1929, 0x1936, 0x1944, 0x1953, 0x1962  | 2.61k 2.73k 2.85k 2.97k 3.10k 3.24k 3.39k 3.54k
        .word   0x1971, 0x1982, 0x400a, 0x19a4, 0x19b7, 0x19cb, 0x19df, 0x19f4  | 3.69k 3.86k 4k 4.20k 4.39k 4.59k 4.79k 5.00k
        .word   0x1a0a, 0x1a21, 0x1a39, 0x1a53, 0x1a6d, 0x1a88, 0x1aa5, 0x1ac3  | 5.22k 5.45k 5.69k 5.95k 6.21k 6.48k 6.77k 7.07k
        .word   0x1ae2, 0x1b03, 0x400b, 0x1b49, 0x1b6e, 0x1b95, 0x1bbe, 0x1464  | 7.38k 7.71k 8k 8.41k 8.78k 9.17k 9.58k 10.0k
        .word   0x1468, 0x146d, 0x1472, 0x1477, 0x147c, 0x1482, 0x1487, 0x148d  | 10.4k 10.9k 11.4k 11.9k 12.4k 13.0k 13.5k 14.1k
        .word   0x1494, 0x149a, 0x14a1, 0x14a8, 0x14b0, 0x14b7, 0x14c0, 0x400c  | 14.8k 15.4k 16.1k 16.8k 17.6k 18.3k 19.2k OFF
tc_t_fb:                                        | FB: 0.05 s * 600^(|k - 64| / 63)
        .word   0x400d, 0x852c, 0x850f, 0x84f5, 0x84dd, 0x84c8, 0x84b5, 0x84a3  | -30s -30.0 -27.1 -24.5 -22.1 -20.0 -18.1 -16.3
        .word   0x8493, 0x8485, 0x8478, 0x846d, 0x400e, 0x8b77, 0x8b21, 0x8ad4  | -14.7 -13.3 -12.0 -10.9 -10s -8.87 -8.01 -7.24
        .word   0x8a8e, 0x8a4f, 0x8a16, 0x400f, 0x89b4, 0x898a, 0x8964, 0x8941  | -6.54 -5.91 -5.34 -5s -4.36 -3.94 -3.56 -3.21
        .word   0x8922, 0x8906, 0x88ed, 0x88d6, 0x4010, 0x88af, 0x889e, 0x888f  | -2.90 -2.62 -2.37 -2.14 -2s -1.75 -1.58 -1.43
        .word   0x8881, 0x8874, 0x4011, 0x885f, 0x8856, 0x884e, 0x8846, 0x883f  | -1.29 -1.16 -1s -0.95 -0.86 -0.78 -0.70 -0.63
        .word   0x8839, 0x4012, 0x882f, 0x882a, 0x8826, 0x8822, 0x881f, 0x881c  | -0.57 -0.5s -0.47 -0.42 -0.38 -0.34 -0.31 -0.28
        .word   0x8819, 0x8817, 0x8815, 0x8813, 0x8811, 0x880f, 0x880e, 0x880c  | -0.25 -0.23 -0.21 -0.19 -0.17 -0.15 -0.14 -0.12
        .word   0x880b, 0x880a, 0x8809, 0x8808, 0x8808, 0x8807, 0x8806, 0x8806  | -0.11 -0.10 -0.09 -0.08 -0.08 -0.07 -0.06 -0.06
        .word   0x400c, 0x0806, 0x0806, 0x0807, 0x0808, 0x0808, 0x0809, 0x080a  | OFF 0.06 0.06 0.07 0.08 0.08 0.09 0.10
        .word   0x080b, 0x080c, 0x080e, 0x080f, 0x0811, 0x0813, 0x0815, 0x0817  | 0.11 0.12 0.14 0.15 0.17 0.19 0.21 0.23
        .word   0x0819, 0x081c, 0x081f, 0x0822, 0x0826, 0x082a, 0x082f, 0x4013  | 0.25 0.28 0.31 0.34 0.38 0.42 0.47 0.5s
        .word   0x0839, 0x083f, 0x0846, 0x084e, 0x0856, 0x085f, 0x4014, 0x0874  | 0.57 0.63 0.70 0.78 0.86 0.95 1s 1.16
        .word   0x0881, 0x088f, 0x089e, 0x08af, 0x4015, 0x08d6, 0x08ed, 0x0906  | 1.29 1.43 1.58 1.75 2s 2.14 2.37 2.62
        .word   0x0922, 0x0941, 0x0964, 0x098a, 0x09b4, 0x4016, 0x0a16, 0x0a4f  | 2.90 3.21 3.56 3.94 4.36 5s 5.34 5.91
        .word   0x0a8e, 0x0ad4, 0x0b21, 0x0b77, 0x4017, 0x046d, 0x0478, 0x0485  | 6.54 7.24 8.01 8.87 10s 10.9 12.0 13.3
        .word   0x0493, 0x04a3, 0x04b5, 0x04c8, 0x04dd, 0x04f5, 0x050f, 0x4018  | 14.7 16.3 18.1 20.0 22.1 24.5 27.1 30s
