; VERBERATION: the reverb of Mutable Instruments Clouds (clouds/dsp/fx/reverb.h,
; MIT, Copyright 2014 Emilie Gillet), a Griesinger/Dattorro plate: four input
; allpasses, then two halves of two allpasses and a delay, with a smeared first
; allpass and a modulated second delay. Port, not a copy: fixed point, the delay
; lengths scaled by 0.9682 and the six tank lines by a further 0.9 (6 Nov 2026),
; 14,366 words in one ring: it ends at slot offset 0x381D, below 0x3820, where
; octabam's demand-loaded window code starts on T3, T4, T7 and T8 (and below
; DLCOPY, LOAD METER, SIDECHAIN_COMPRESSOR's window and the mailbox above it),
; 24-bit buffer words instead of Clouds' 12-bit (a value is held as value/8, so
; the buffer's range matches Clouds' +-8), parabolic LFOs updated once a block. A gate on the wet output
; (p2 GATE): hold 2048 + 256 k samples after the input falls under a threshold, then a
; desk gate's release (-60 dB in about 320 ms); once the gate is shut the tank's loop gain is 0,
; so the tank empties and the next hit starts from silence.
;
; Layout (cell k of line j is y:(r5 - base_j - k), r5 the write pointer, modulo 14366):
;   ap1    base     0 length  109
;   ap2    base   110 length  157
;   ap3    base   268 length  233
;   ap4    base   502 length  386
;   dap1a  base   889 length 1440
;   dap1b  base  2330 length 1776
;   del1   base  4107 length 2973
;   dap2a  base  7081 length 1667
;   dap2b  base  8749 length 1449
;   del2   base 10199 length 4167
;
; Scalars at x:(r7+n). The one-word slots ($20..$3f) hold what the sample loop reads: $20 ring base,
; $21 write pointer, $22 1.0 and $23 2^-11 (the gate's constants), $24 $26 the damping states, $25 GC (input
; gain/4), $27 $3b HP's states, $28 KLP, $29 $2a LFO phases, $2c $2d the smear and delay fractions, $2e $2f
; the smear and delay offsets, $30 ROOM's early-reflection gain, $31 80S's transient key (1 in 80S), $32 apout,
; $33 input envelope, $34 hold counter, $35 gate gain, $36 hold length (0x7fffff = gate off), $37 $38 the loop
; gain and allpass coefficient in use (KRT and KAP, or 0 under a shut gate), $39 HP's coefficient, $3a delay
; 1's fraction (HALL), $3c SIZE's f, $3d the long delay's swing, $3e $3f MIX's wet gain and dry cut. Two-word
; slots: $40..$44 the tank's read offsets, $45 the long delay's centre, $46 MOD's smoothed offset, $47 $48 the
; predelay's write and read offsets, $49 the predelay smoothed (1/256 samples), $4c the room past the long
; delay's tap, $4d the predelay in samples, $4e $4f the LFO steps, $5a delay 1's read offset, $5b the long
; delay's LFO, $60 AMT, $61 KRT, $62 KAP (smoothed), $63 clear calls left, $64 clear pointer.
; The stop kill: TYPE's field at 127 (kill.s) clears the state and the ring again (proc's head).
; Knobs: p0 TIME reverb time, p1 DIFF diffusion, p2 GATE hold (0 off), p3 HP the tank's
; high-pass, p4 LP damping, p5 MIX amount; page 2: TYPE, SIZE, PRE, MOD, RATE, GAIN input gain
; (slots 6-11).

init:
        move    #>$ffffff,m4
        move    r7,r4
        move    #>$20,n4
        move    (r4)+n4
        clr     a
        do      #69,>gv_zero
        move    a,x:(r4)+
gv_zero:
        nop
        move    x:>$213,r4
        move    x:(r4),a
        move    a,x:(r7+$20)
        move    a,x:(r7+$21)
        move    a,x:(r7+$64)
        move    #>22,a
        move    a,x:(r7+$63)
        move    #>$7fffff,a
        move    a,x:(r7+$22)
        move    #>$001000,a
        move    a,x:(r7+$23)
        rts

proc:
; The stop kill (kill.s): STOP, STOP sets TYPE's knob field (slot 6, x:(r6+$c) bits 16-23) to 127, which
; the panel never sends (TYPE has four values). While it holds: start init's clear again (the state
; zeroed, the ring cleared 653 words a call, the output dry), so nothing rings on when the track plays.
        move    x:(r6+$c),a
        and     #>$7f0000,a
        move    #>$7f0000,x0
        cmp     x0,a
        bne     gv_live
        move    x:(r7+$63),a
        tst     a
        bne     gv_live
        move    #>$ffffff,m4
        move    r7,r4
        move    #>$24,n4
        move    (r4)+n4
        clr     a
        do      #65,>gv_kzero
        move    a,x:(r4)+
gv_kzero:
        nop
        move    x:(r7+$20),a
        move    a,x:(r7+$21)
        move    a,x:(r7+$64)
        move    #>22,a
        move    a,x:(r7+$63)
gv_live:
; Bounded clearing: 653 words a call, 22 calls (exactly the ring), the output dry until it is clean.
        move    x:(r7+$63),a
        tst     a
        beq     gv_ready
        sub     #$1,a                    ; (6-bit immediate)
        move    a,x:(r7+$63)
        move    x:(r7+$64),r4
        move    #>$ffffff,m4
        clr     a
        do      #>653,>gv_clear
        move    a,y:(r4)+
gv_clear:
        nop
        move    r4,x:(r7+$64)
        rts
gv_ready:
; Knob words carry a non-zero low byte under an LFO: masked before any use.
; MIX (slot 5).
        move    x:(r6+$5),a
        and     #>$7f0000,a
        move    a1,x0
        move    x0,a
        move    x:(r7+$60),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a,x:(r7+$60)
        move    x:(r7+$60),a
; MIX's law: to 64 the wet rises to full over the whole dry (W = 2a, K = 0); from 64 to 127 the dry
; fades out (W = 1, K = (a - 1/2) 128/63, 1 at 127). a is MIX/128, smoothed; 0 is exactly dry.
        move    a,b
        asl     #$1,a,a
        move    a,x:(r7+$3e)
        move    #$40,x0                  ; (short immediate: bits 23-16)
        sub     x0,b
        move    #0,x0
        tst     b
        tmi     x0,b
        move    b1,x0
        move    #>$410410,y1
        mpy     x0,y1,b
        asl     #$2,b,b
        move    b,x:(r7+$3f)
; GAIN (slot 11, x:(r6+$e)'s companion, bits 8-15): (GAIN << 16)/8, as GC
        move    x:(r6+$e),a
        and     #>$007f00,a
        move    a1,x0
        move    x0,a
        asl     #$5,a,a
        move    x:(r7+$25),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a,x:(r7+$25)
; TIME (slot 0)
        move    x:(r6+$0),a
        and     #>$7f0000,a
        move    a1,x0
        move    #>$50a3d7,y1
        mpy     x0,y1,a
        move    #>$2ccccd,x1
        add     x1,a
        move    x:(r7+$61),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a,x:(r7+$61)
; DIFF (slot 1)
        move    x:(r6+$1),a
        and     #>$7f0000,a
        move    a1,x0
        move    #>$666666,y1
        mpy     x0,y1,a
        move    x:(r7+$62),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a,x:(r7+$62)
; LP (slot 4): the damping low-pass
        move    x:(r6+$4),a
        and     #>$7f0000,a
        move    a1,x0
        move    #>$79999a,y1
        mpy     x0,y1,a
        move    #>$066666,x1
        add     x1,a
        move    x:(r7+$28),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a,x:(r7+$28)
; Page 2 (5 Nov 2026). At their defaults (SIZE 127, HP 0, MOD 64, RATE 64) every value below is
; the one the code had as a constant before, exactly.
; Page 2 is three words of two controls (docs/firmware/PARAM_PAGES.md): slot 6 is x:(r6+$c)'s
; knob field (bits 16-23), slot 7 its companion (bits 8-15); slots 8 and 9 the same in x:(r6+$d), 10 and
; 11 in x:(r6+$e).
; TYPE (slot 6, x:(r6+$c)'s knob field) is the algorithm, read below; turning it also lands the other knobs
; on its voicing (MODE DEFAULTS, the manifest's mode_views).
; SIZE (slot 7, x:(r6+$c)'s companion): f = 0.8 (127 - SIZE)/127, smoothed; the tank's read taps move in by f
; of each length.
        move    x:(r6+$c),a
        and     #>$007f00,a
        asl     #$8,a,a
        move    a1,x0
        move    #$7f,a                   ; (short immediate: bits 23-16)
        sub     x0,a
        move    a1,x0
        move    #>$6734ee,y1
        mpy     x0,y1,a
        move    a1,x0
        move    x0,a
        move    x:(r7+$3c),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a,x:(r7+$3c)
        move    x:(r7+$3c),y1
        move    #>1440,x0
        mpy     x0,y1,a
        move    #>$fff6e8,x1
        add     x1,a
        move    a1,x:(r7+$40)
        move    #>1776,x0
        mpy     x0,y1,a
        move    #>$ffeff7,x1
        add     x1,a
        move    a1,x:(r7+$41)
        move    #>2973,x0
        mpy     x0,y1,a
        move    #>$ffe459,x1
        add     x1,a
        move    a1,x:(r7+$42)
        move    #>1667,x0
        mpy     x0,y1,a
        move    #>$ffddd5,x1
        add     x1,a
        move    a1,x:(r7+$43)
        move    #>1449,x0
        mpy     x0,y1,a
        move    #>$ffd82b,x1
        add     x1,a
        move    a1,x:(r7+$44)
; MOD (slot 9, x:(r6+$d)'s companion): the long delay's swing, 4 dS h with dS its depth after SIZE and h = 1/4 + s, s smoothed
; from 0 toward t - 1/4, t = MOD/256 + max(0, MOD - 64)/128: 0 static, 64 the original (h = 1/4), 127 about
; four times it (h = 0.99).
        move    x:(r6+$d),a
        and     #>$007f00,a
        asl     #$8,a,a
        move    a1,x1
        move    x1,b
        move    #$40,x0                  ; (short immediate: bits 23-16)
        sub     x0,b
        move    #0,x0
        tst     b
        tmi     x0,b
        move    x1,a
        asr     #$1,a,a
        add     b,a
        move    #$20,x1                  ; (short immediate: bits 23-16)
        sub     x1,a
        move    x:(r7+$46),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a,x:(r7+$46)
        move    #$20,x1                  ; (short immediate: bits 23-16)
        add     x1,a
        move    a1,y0
        move    #>$061000,x0
        mpy     x0,y1,a
        move    a1,x1
        move    #>$061000,a
        sub     x1,a
        asl     #$2,a,a
        move    a1,x0
        mpy     y0,x0,a
        move    a1,x:(r7+$3d)
; PRE (slot 8, x:(r6+$d)'s knob field, beside SIZE): a predelay of 24 PRE samples (0 to 69 ms) on the mono
; input, smoothed (in 1/256 samples, rounded), held in the far end of the long delay past its tap. Its room is
; m = 4167 f words, what SIZE leaves unread; a predelay longer than m - 2 takes the rest from the long delay,
; whose tap moves in to leave pd + 2 (at SIZE 127 and PRE 127 its tap reads 1,115 words in, not 4,165).
; m' (x:(r7+$4c)) is that room; pd (x:(r7+$4d)) the predelay in samples. With PRE 0, m' = m.
        move    x:(r6+$d),a
        and     #>$7f0000,a
        asr     #$b,a,a
        move    a1,x1
        asr     #$2,a,a
        move    a1,x0
        move    x1,a
        sub     x0,a
        asl     #$8,a,a
        move    x:(r7+$49),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a1,x:(r7+$49)
        move    #>$80,x0
        add     x0,a
        asr     #$8,a,a
        move    a1,x:(r7+$4d)
; TYPE (slot 6, x:(r6+$c)'s knob field, 0 ROOM 1 PLATE 2 HALL 3 80S). ROOM: early reflections, the input
; diffuser's output (apout, diffused input from the first milliseconds) straight into the wet, + left and - right,
; twice x:(r7+$30) its gain. HALL: delay 1 swung too (at the LFOs, below). 80S: the gate keyed on transients (x:(r7+$31) 1).
        move    x:(r6+$c),b
        and     #>$7f0000,b
        move    #0,x0
        move    #>$500000,a
        tst     b
        tne     x0,a
        move    a1,x:(r7+$30)
        move    #>$030000,x0
        sub     x0,b
        move    #>$7fffff,a
        move    #0,x0
        tst     b
        tne     x0,a
        move    a1,x:(r7+$31)
        move    #>4167,x0
        mpy     x0,y1,a
        move    a1,x1
        move    x:(r7+$4d),a
        move    #>2,x0
        add     x0,a
        move    x:(r7+$4d),b
        move    #0,x0
        tst     b
        teq     x0,a
        move    a1,x0
        move    x1,a
        move    x1,b
        sub     x0,b
        tmi     x0,a
        move    a1,x:(r7+$4c)
; the long delay's centre: its length after SIZE and PRE, less 2, less the swing, so the tap stays inside it
        move    x:(r7+$4c),x1
        move    #>4165,a
        sub     x1,a
        move    x:(r7+$3d),b
        asr     #$c,b,b
        move    b1,x1
        sub     x1,a
        move    a1,x:(r7+$45)
; the predelay's write cell, just past the tap (4168 - m' into the line), and its read cell pd further.
; With no predelay both offsets are 0: ap1's write cell, which ap1 overwrites later in the sample, so the
; input passes untouched and the ring is not disturbed.
        move    x:(r7+$4c),x1
        move    #>$ffc7e1,a
        add     x1,a
        move    a1,x:(r7+$47)
        move    x:(r7+$4d),x1
        sub     x1,a
        move    x:(r7+$4d),b
        move    #0,x0
        tst     b
        teq     x0,a
        move    a1,x:(r7+$48)
        move    x:(r7+$47),a
        tst     b
        teq     x0,a
        move    a1,x:(r7+$47)
; RATE (slot 10, x:(r6+$e)'s knob field): both LFOs' steps, h = RATE/256 + max(0, RATE - 64)/128 times
; four times the original: 0 frozen, 64 the original (0.5 and 0.3 Hz), 127 about four times it (2 and 1.2 Hz)
        move    x:(r6+$e),a
        and     #>$7f0000,a
        move    a1,x1
        move    x1,b
        move    #$40,x0                  ; (short immediate: bits 23-16)
        sub     x0,b
        move    #0,x0
        tst     b
        tmi     x0,b
        move    x1,a
        asr     #$1,a,a
        add     b,a
        move    a1,y0
        move    #>760,x0
        mpy     y0,x0,a
        move    a1,x:(r7+$4e)
        move    #>456,x0
        mpy     y0,x0,a
        move    a1,x:(r7+$4f)
; HP (slot 3): a one-pole high-pass in each half of the tank, c = 0.1447 HP^2, smoothed (about
; 1 kHz at 127, 250 Hz at 64; 0 passes the tank untouched)
        move    x:(r6+$3),a
        and     #>$7f0000,a
        move    a1,x0
        move    a1,y1
        mpy     x0,y1,a
        move    a1,x0
        move    #>$12866a,y1
        mpy     x0,y1,a
        move    a1,x0
        move    x0,a
        move    x:(r7+$39),b
        sub     b,a
        asr     #$4,a,a
        add     b,a
        move    a,x:(r7+$39)
; GATE (slot 2): 0 is off (hold length at maximum); k > 0 holds 2048 + 256 k samples.
        move    x:(r6+$2),a
        and     #>$7f0000,a
        move    a1,x0
        move    x0,a
        asr     #$10,a,a
        tst     a
        bne     gv_gon
        move    #>$7fffff,a
        move    a1,x:(r7+$34)
        bra     gv_gdone
gv_gon:
        asl     #$8,a,a
        add     #>2048,a
gv_gdone:
        move    a1,x:(r7+$36)
; LFO phases advance a block at a time; the parabola 4x(1-|x|) stands for the cosine.
        move    x:(r7+$29),a
        move    x:(r7+$4e),x1
        do      n7,>gv_p29
        add     x1,a
gv_p29:
        nop
        move    a1,x:(r7+$29)
        move    x:(r7+$2a),a
        move    x:(r7+$4f),x1
        do      n7,>gv_p2a
        add     x1,a
gv_p2a:
        nop
        move    a1,x:(r7+$2a)
        move    x:(r7+$29),a
        abs     a
        move    a,x0
        move    #>$7fffff,b
        sub     x0,b
        move    b,x0
        move    x:(r7+$29),y1
        mpy     x0,y1,a
        asl     #$2,a,a
        move    a,x0
; unipolar, as Clouds' LFO (0..1): (lfo1 + 1)/2. Bipolar, the reads reached 50 samples behind
; line 0 into the last tank line and fed it back to the input: the tail grew from TIME 94 up.
        move    x0,a
        asr     #$1,a,a
        add     #>$400000,a
        move    a,x0
; smear: offset 10 + 60 * lfo1 samples in Q12; whole part and fraction.
        move    #>$03c000,y1
        mpy     x0,y1,a
        add     #>$00a000,a
        move    a1,x0
        move    x0,a
        asr     #$c,a,b
        move    b1,x1
        and     #>$000fff,a
        asl     #$b,a,a
        move    a1,x:(r7+$2c)
        clr     a
        sub     x1,a
        move    a1,x:(r7+$2e)
        move    x:(r7+$2a),a
        abs     a
        move    a,x0
        move    #>$7fffff,b
        sub     x0,b
        move    b,x0
        move    x:(r7+$2a),y1
        mpy     x0,y1,a
        asl     #$2,a,a
        move    a,x0
        move    x0,x:(r7+$5b)
; delay 2: offset centre + swing * lfo2 samples (4068 + 97 at the defaults).
        move    x:(r7+$3d),y1
        mpy     x0,y1,a
        move    a1,x0
        move    x0,a
        asr     #$c,a,b
        move    b1,x1
        move    x:(r7+$45),b
        add     x1,b
        move    b1,x1
        and     #>$000fff,a
        asl     #$b,a,a
        move    a1,x:(r7+$2d)
        move    #>$ffd829,a
        sub     x1,a
        move    a1,x:(r7+$2f)
; HALL: delay 1's tap swung as delay 2's is, in antiphase: k = ln6 - 2 - s + t, t = -s lfo2, s the long delay's
; swing (whole part s). In the other modes s and t are 0 and the tap sits at ln6 - 2. x:(r7+$3a) the fraction,
; $5a the read offset.
        move    x:(r7+$5b),x0
        move    x:(r7+$3d),y1
        mpy     -x0,y1,a
        move    x:(r6+$c),b
        and     #>$7f0000,b
        move    #>$020000,x0
        sub     x0,b
        move    #0,x0
        tst     b
        tne     x0,a
        move    a1,x1
        move    x1,a
        asr     #$c,a,b
        and     #>$000fff,a
        asl     #$b,a,a
        move    a1,x:(r7+$3a)
        move    b1,x1
        move    x:(r7+$3d),a
        asr     #$c,a,a
        move    x:(r6+$c),b
        and     #>$7f0000,b
        move    #>$020000,x0
        sub     x0,b
        move    #0,x0
        tst     b
        tne     x0,a
        move    x:(r7+$42),x0
        add     x0,a
        sub     x1,a
        move    #>1,x0
        add     x0,a
        move    a1,x:(r7+$5a)
; the loop gain and the allpass coefficient this block: KRT and KAP, or 0 while the gate's gain
; is 0 (shut). With both 0 every line is a plain delay fed only by the (quiet) input, so the tank
; drains in one pass of its longest line and the next hit starts from silence.
        move    x:(r7+$61),a
        move    x:(r7+$35),b
        move    #0,x0
        tst     b
        teq     x0,a
        move    a1,x:(r7+$37)
        move    x:(r7+$62),a
        tst     b
        teq     x0,a
        move    a1,x:(r7+$38)
; block setup
        move    #>$1,n0
        move    #>14365,m4
        move    #>14365,m5
        move    x:(r7+$21),r5
        do      n7,>gv_end
; smear: the first allpass line read at 10 + 60 lfo1, written back at 100
        move    x:(r7+$2e),n5
        lua     (r5+n5),r4
        move    #>$ffff9c,n5
        move    y:(r4)-,b
        move    y:(r4),a
        sub     b,a
        move    a,x0
        move    x:(r7+$2c),y0
        mpy     y0,x0,a
        add     b,a
        move    a,y:(r5+n5)
        move    x:(r7+$47),n5
; input: (L + R)/2 times the gain
        move    x:(r0),a
        move    x:(r0+n0),x0
        add     x0,a
        asr     #$1,a,a
        move    a,y0
        abs     a
        move    a,x1
; gate: input envelope (instant attack, 1/512 release), hold counter, smoothed gain
        move    x:(r7+$33),a
        asr     #$9,a,b
        sub     b,a
        move    a1,x0
        move    x1,a
        cmp     x0,a
        tlt     x0,a
        move    a1,x:(r7+$33)
; 80S keys the hold on a transient: the envelope over twice what it had decayed to (env - 2 env2)
        move    x:(r7+$31),y1
        mac     -x0,y1,a
        mac     -x0,y1,a
        move    x:(r7+$34),b
        sub     #$1,b                    ; (6-bit immediate; it sets N, so no tst)
        move    #0,x0
        tmi     x0,b
        sub     #>$010000,a
        move    x:(r7+$36),x1
        tst     a
        tgt     x1,b
        move    b1,x:(r7+$34)
; a desk gate: open (hold left), the gain rises 1/32 of the way a sample (y1); shut, it falls
; 1/2048 a sample, a straight line in dB (-60 in about 320 ms), and below 2^-11 it is 0 (a); the
; hold picks one. Straight-line, for the pricer. A shut gate empties the tank: x:(r7+$37), $38.
        move    x:(r7+$35),x1
        move    x:(r7+$22),a
        sub     x1,a
        asr     #$5,a,a
        add     x1,a
        move    a1,y1
        move    x1,a
        asr     #$b,a,b
        sub     b,a
        move    a,b
        move    x:(r7+$23),x0
        sub     x0,b
        move    #0,x0
        tmi     x0,a
        move    x:(r7+$34),b
        tst     b
        tne     y1,a
        move    a,x:(r7+$35)
        move    y0,y:(r5+n5)
        move    x:(r7+$48),n5
        move    y:(r5+n5),x0
        move    #>$ffff94,n5
        move    x:(r7+$25),y1
        mpy     x0,y1,a
; four input allpasses
        move    x:(r7+$38),y1
        move    y:(r5+n5),x0
        mac     x0,y1,a
        move    x0,b
        move    a,y:(r5)                ; offset 0: no n5
        move    #>$fffef6,n5
        move    a,x0
        move    b,a
        mac     -x0,y1,a
        move    y:(r5+n5),x0
        move    #>$ffff92,n5
        mac     x0,y1,a
        move    x0,b
        move    a,y:(r5+n5)
        move    #>$fffe0c,n5
        move    a,x0
        move    b,a
        mac     -x0,y1,a
        move    y:(r5+n5),x0
        move    #>$fffef4,n5
        mac     x0,y1,a
        move    x0,b
        move    a,y:(r5+n5)
        move    #>$fffc89,n5
        move    a,x0
        move    b,a
        mac     -x0,y1,a
        move    y:(r5+n5),x0
        move    #>$fffe0a,n5
        mac     x0,y1,a
        move    x0,b
        move    a,y:(r5+n5)
        move    x:(r7+$2f),n5
        move    a,x0
        move    b,a
        mac     -x0,y1,a
        move    a,x:(r7+$32)
; loop, first half: delay 2 (modulated) -> damping -> dap1a -> dap1b -> delay 1; left out
        lua     (r5+n5),r4
        move    x:(r7+$40),n5
        move    y:(r4)-,b
        move    y:(r4),a
        sub     b,a
        move    a,x0
        move    x:(r7+$2d),y0
        mpy     y0,x0,a
        add     b,a
        move    a,x0
        move    x:(r7+$37),y1
        mpy     x0,y1,a
        move    x:(r7+$32),x0
        add     x0,a
        move    x:(r7+$24),b
        sub     b,a
        move    a,x0
        move    x:(r7+$28),y1
        mpy     x0,y1,a
        add     b,a
        move    a,x:(r7+$24)
        move    x:(r7+$27),b
        sub     b,a
        move    a,x0
        move    x:(r7+$39),y1
        mac     -x0,y1,a
        mac     x0,y1,b
        move    b,x:(r7+$27)
        move    x:(r7+$38),y1
        move    y:(r5+n5),x0
        move    #>$fffc87,n5
        mac     -x0,y1,a
        move    x0,b
        move    a,y:(r5+n5)
        move    x:(r7+$41),n5
        move    a,x0
        move    b,a
        mac     x0,y1,a
        move    y:(r5+n5),x0
        move    #>$fff6e6,n5
        mac     x0,y1,a
        move    x0,b
        move    a,y:(r5+n5)
        move    #>$ffeff5,n5
        move    a,x0
        move    b,a
        mac     -x0,y1,a
        move    a,y:(r5+n5)
        move    x:(r7+$30),y1
        move    x:(r7+$32),x0
        mac     x0,y1,a
        mac     x0,y1,a
        asl     #$1,a,a
        move    a,x0
        move    x:(r7+$35),y1
        mpy     x0,y1,a
        move    a,x0
        move    x:(r7+$3e),y1
        mpy     x0,y1,b
        asl     #$3,b,b
        move    x:(r0),x0
        add     x0,b
        move    x:(r7+$3f),y1
        mac     -x0,y1,b
        move    b,x:(r0)+
; second half: delay 1 tail -> damping -> dap2a -> dap2b -> delay 2; right out
        move    x:(r7+$5a),n5
        lua     (r5+n5),r4
        move    x:(r7+$3a),y0
        move    y:(r4)-,b
        move    y:(r4),a
        sub     b,a
        move    a,x0
        mpy     y0,x0,a
        add     b,a
        move    a,x0
        move    x:(r7+$32),a
        move    x:(r7+$43),n5
        move    x:(r7+$37),y1
        mac     x0,y1,a
        move    x:(r7+$26),b
        sub     b,a
        move    a,x0
        move    x:(r7+$28),y1
        mpy     x0,y1,a
        add     b,a
        move    a,x:(r7+$26)
        move    x:(r7+$3b),b
        sub     b,a
        move    a,x0
        move    x:(r7+$39),y1
        mac     -x0,y1,a
        mac     x0,y1,b
        move    b,x:(r7+$3b)
        move    x:(r7+$38),y1
        move    y:(r5+n5),x0
        move    #>$ffe457,n5
        mac     x0,y1,a
        move    x0,b
        move    a,y:(r5+n5)
        move    x:(r7+$44),n5
        move    a,x0
        move    b,a
        mac     -x0,y1,a
        move    y:(r5+n5),x0
        move    #>$ffddd3,n5
        mac     -x0,y1,a
        move    x0,b
        move    a,y:(r5+n5)
        move    #>$ffd829,n5
        move    a,x0
        move    b,a
        mac     x0,y1,a
        move    a,y:(r5+n5)
        move    x:(r7+$30),y1
        move    x:(r7+$32),x0
        mac     -x0,y1,a
        mac     -x0,y1,a
        asl     #$1,a,a
        move    a,x0
        move    x:(r7+$35),y1
        mpy     x0,y1,a
        move    a,x0
        move    x:(r7+$3e),y1
        mpy     x0,y1,b
        asl     #$3,b,b
        move    x:(r0),x0
        add     x0,b
        move    x:(r7+$3f),y1
        mac     -x0,y1,b
        move    b,x:(r0)+
        move    (r5)+
gv_end:
        nop
        move    r5,x:(r7+$21)
        move    #>$ffffff,m4
        move    #>$ffffff,m5
        rts
