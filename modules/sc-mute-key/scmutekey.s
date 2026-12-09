| SC MUTE KEY: a muted KEY track stops keying SIDECHAIN_COMPRESSOR.
|
| Stock mutes a track by cutting its level words after the FX, so the key the
| compressor taps before the FX keeps flowing. When the setting is on, this runs
| once a frame, after the frame builder's record writer (0x40004bd4) has put
| this frame's FX ids into the DSP voice records, and before the transfer sends
| them: for every COMPRESSOR slot whose KEY track is silenced, it sets bit 7 of
| the KGN byte. SIDECHAIN_COMPRESSOR's scdet then reads a zero KEY GAIN and the
| key glides to silence (its README, "A silenced key").
|
| Silenced is stock's own rule for the main level cut (0x40004db8): a track not
| soloed is silenced when it is muted, or when any track is soloed.
|
| The voice record of track t is 0x80000110 + ping*0x200 + t*64, the ping
| from 0x800000e0 as 0x40004bd4 computes it. FX1 id +55, FX2 id +57; the KEY
| byte of FX1 is +38 and its KGN +39 (x:(r6+$d) bits 16-23 and 8-15), FX2's
| +50 and +51. The copy loop at 0x4000cb2a rewrites the record every frame, so
| the bit lasts one frame.

        .include "remix.inc"                   | get_on (the setting), COMP_ID
        .equ    MUTE_STATE, 0x80000008             | bits 0..7 SOLO, 8..15 MUTE
        .equ    PING,       0x800000e0
        .equ    RECORDS,    0x80000110
        .equ    WRITER,     0x40004bd4
        .equ    BACK,       0x4000d0ea

        .text
        .balign 2
        .globl  smk_back
smk_back:
        jsr     WRITER                          | displaced stock call: the FX ids
        lea     -20(%sp),%sp
        movem.l %d0-%d3/%a0,(%sp)
        get_on  %d0
        tst.l   %d0
        beq.s   smk_out
        move.l  MUTE_STATE,%d1
        move.l  %d1,%d2
        andi.l  #0xff,%d2                       | d2 = solo bits
        lsr.l   #8,%d1                          | d1 = mute bits (low byte)
        tst.l   %d2
        beq.s   smk_nosolo
        moveq   #-1,%d1                         | a solo: every other track is cut
smk_nosolo:
        not.l   %d2
        and.l   %d2,%d1
        andi.l  #0xff,%d1                       | d1 = the silenced tracks
        beq.s   smk_out
        move.l  PING,%d0
        moveq   #9,%d2
        lsl.l   %d2,%d0
        movea.l %d0,%a0
        adda.l  #RECORDS,%a0                    | track 0's voice record, this ping
        moveq   #8,%d3
smk_loop:
        move.b  55(%a0),%d0                     | FX1 id
        cmpi.b  #COMP_ID,%d0
        bne.s   smk_fx2
        mvz.b   38(%a0),%d0                     | its KEY: 0 OFF, 1..8 T1..T8
        subq.l  #1,%d0
        moveq   #7,%d2
        cmp.l   %d2,%d0
        bhi.s   smk_fx2                         | OFF (now -1) or not a key
        btst    %d0,%d1
        beq.s   smk_fx2
        bset    #7,39(%a0)                      | KGN bit 7: the key is silenced
smk_fx2:
        move.b  57(%a0),%d0                     | FX2 id
        cmpi.b  #COMP_ID,%d0
        bne.s   smk_next
        mvz.b   50(%a0),%d0
        subq.l  #1,%d0
        moveq   #7,%d2
        cmp.l   %d2,%d0
        bhi.s   smk_next
        btst    %d0,%d1
        beq.s   smk_next
        bset    #7,51(%a0)
smk_next:
        lea     64(%a0),%a0
        subq.l  #1,%d3
        bne.s   smk_loop
smk_out:
        movem.l (%sp),%d0-%d3/%a0
        lea     20(%sp),%sp
        jmp     BACK
