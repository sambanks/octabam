; ---------------------------------------------------------------------------
; FORM PROBE -- does the chip run an instruction form as the manual says?
; (modules/formprobe/README.md: what it proves, how to run it, how to read it.
; This file is written by gen_formprobe.py from forms.py: edit those.)
;
; An insert that replaces its track's audio with a report. While GO is on it
; goes round 99 rungs, one instruction each. A rung is run once for each of
; 8 vectors: load every register and the scratch memory, run the one
; instruction, store every register and the condition codes, send all of it.
; Nothing is judged here; decode.py compares it with the manual's answer.
;
; ---- what each frame carries ------------------------------------------------
; Thirty-two bits, one per sample slot: L sample j = bit j, R sample j = bit
; 16 + j; a one is +0.5, a zero -0.5. Only the sign is read.
;   00 iiiiii + 24     $2a: GO is off   $15: a pass is complete; the image id
;   01 rung:10 vector:4 pass:8 id:8    an ANNOUNCEMENT, before the rung runs
;   10 index:6 + 24    word `index` of the result; 60 is their sum
; An announcement is held 128 frames (46 ms) before a rung's first vector and 24
; before the others, so a form that stops the core leaves its number in the
; audio. A block split in two by a trig carries its 32 bits all the same.
;
; ---- r7 slots ----------------------------------------------------------------
;   $00 phase: 0 announce, 1 run, 2 send, 3 done    $01 rung   $02 vector
;   $03 frames left in this phase   $04 result index   $05 sum   $06 pass
;   $07/$08 the L and R words being sent   $09 samples left of them   $0a GO
;   $0b the P table   $0c the line in Y   $0d the rung's word   $0e r0, kept
;   $0f an FX2 slot: silent
;   $10..$28 the result: a2 a1 a0 b2 b1 b0 x0 x1 y0 y1 ccr r0..r6 n0..n6
;   $29 r7   $2a the P table   $2b the line in Y    (what the pointers are relative to)
;   $30..$36 r0..r6 for the test
;   $40..$67 the scratch (40 words, 32 of them sent)
; ---------------------------------------------------------------------------

init:
        clr     a
        move    r7,r5
        move    #>$ffffff,m5
        do      #$38,>fpi_z
        move    a,x:(r5)+
fpi_z:
        nop
        move    #>128,x0
        move    x0,x:(r7+$03)
; the line in Y: this instance's own buffer (X:$213, valid at init only)
        move    x:>$213,r4
        move    #>$ffffff,m4
        move    x:(r4),x0
        move    x0,x:(r7+$0c)
        move    x0,x:(r7+$2b)
; a base of $4000 or more is an FX2 slot, whose memory is not ours to use
        move    x0,a
        move    #>$4000,x0
        sub     x0,a
        clr     b
        move    #>$1,x0
        tst     a
        tpl     x0,b
        move    b1,x:(r7+$0f)
        move    r7,x0
        move    x0,x:(r7+$29)
        rts

proc:
        move    x:(r7+$0f),a
        tst     a
        bne     fp_out
        move    #>$ffffff,m0
        move    #>$ffffff,m1
        move    #>$ffffff,m2
        move    #>$ffffff,m5
        move    #>$fab1e0,r5            ; the P table, placed by the build
        move    r5,x:(r7+$0b)
        move    r5,x:(r7+$2a)
        move    x:(r6+$0),a             ; GO, slot 0: the value in bits 22..16
        and     #>$7f0000,a
        move    a1,x0
        move    x0,x:(r7+$0a)
; the next 32 bits, when the last are out. A frame is one call, or two when a
; trig splits it, and the first of the two starts it: only a call can.
        move    x:(r7+$09),a
        tst     a
        bgt     fp_more
        move    r0,x:(r7+$0e)
        bsr     fp_next
        move    x:(r7+$0e),r0
fp_more:
        do      n7,>fp_z
        move    x:(r7+$09),a
        sub     #>$1,a
        move    a1,x:(r7+$09)
        move    #>$400000,x1
        move    x:(r7+$07),a
        and     #>$1,a
        move    #>$c00000,b
        tne     x1,b
        move    b,x:(r0)+
        move    x:(r7+$08),a
        and     #>$1,a
        move    #>$c00000,b
        tne     x1,b
        move    b,x:(r0)+
        move    x:(r7+$07),a
        asr     #$1,a,a
        move    a1,x:(r7+$07)
        move    x:(r7+$08),a
        asr     #$1,a,a
        move    a1,x:(r7+$08)
fp_z:
        nop
fp_out:
        rts

; ---------------------------------------------------------------------------
; fp_next -- one frame's words into $07 and $08, and the machine a step on.
; ---------------------------------------------------------------------------
fp_next:
        move    #>$10,x0
        move    x0,x:(r7+$09)
        move    x:(r7+$0a),a
        tst     a
        bne     fp_go
        clr     a                       ; GO off: from the first rung at the next GO
        move    a,x:(r7+$00)
        move    a,x:(r7+$01)
        move    a,x:(r7+$02)
        move    #>128,x0
        move    x0,x:(r7+$03)
        move    #>$2a00,x1
        bra     fp_id
fp_go:
        move    x:(r7+$00),a
        tst     a
        beq     fp_ann
        sub     #>$1,a
        beq     fp_exec
        sub     #>$1,a
        beq     fp_send
; ---- done: 64 frames, then round again
        move    x:(r7+$03),a
        sub     #>$1,a
        move    a1,x:(r7+$03)
        bne     fp_done
        clr     a
        move    a,x:(r7+$00)
        move    a,x:(r7+$01)
        move    a,x:(r7+$02)
        move    #>128,x0
        move    x0,x:(r7+$03)
        move    x:(r7+$06),a
        add     #>$1,a
        and     #>$ff,a
        move    a1,x:(r7+$06)
fp_done:
        move    #>$1500,x1
fp_id:
        move    #>$cda9,x0
        move    x0,x:(r7+$07)
        move    #>$ea,a
        or      x1,a
        move    a1,x:(r7+$08)
        rts
; ---- announce
fp_ann:
        move    x:(r7+$03),a
        sub     #>$1,a
        move    a1,x:(r7+$03)
        bne     fp_wann
        move    #>$1,x0
        move    x0,x:(r7+$00)
fp_wann:
        move    x:(r7+$01),a            ; R: 01, the rung, the vector
        asl     #$4,a,a
        move    x:(r7+$02),x0
        or      x0,a
        or      #>$4000,a
        move    a1,x:(r7+$08)
        move    x:(r7+$06),a            ; L: the pass, the image id's low byte
        asl     #$8,a,a
        or      #>$a9,a
        move    a1,x:(r7+$07)
        rts
; ---- run
fp_exec:
        move    x:(r7+$01),a            ; the rung's code: fp_rungs + 6 k
        asl     #$1,a,a
        move    a1,x0
        asl     #$1,a,a
        add     x0,a
        move    a1,n2
        move    #>fp_rungs,r2
        nop
        nop
        nop
        move    (r2)+n2
        nop
        nop
        nop
        jsr     (r2)
        clr     a
        move    a,x:(r7+$04)
        move    a,x:(r7+$05)
        move    #>$2,x0
        move    x0,x:(r7+$00)
; ---- send word $04 of the result
fp_send:
        move    #>$ffffff,m5
        move    x:(r7+$04),a
        cmp     #>60,a
        beq     fp_sum
        move    #>$10,x0
        cmp     #>28,a
        blt     fp_sreg
        move    #>36,x0
fp_sreg:
        add     x0,a
        move    a1,n5
        move    r7,r5
        nop
        nop
        nop
        move    (r5)+n5
        nop
        nop
        nop
        move    x:(r5),x1
        move    x:(r7+$05),a
        add     x1,a
        move    a1,x:(r7+$05)
        bra     fp_word
fp_sum:
        move    x:(r7+$05),x1
fp_word:
        move    x1,x0                   ; L: the word's low 16 bits
        move    x0,x:(r7+$07)
        move    x1,a                    ; R: 10, the index, its high 8
        asr     #$10,a,a
        and     #>$ff,a
        move    x:(r7+$04),b
        asl     #$8,b,b
        move    b1,x0
        or      x0,a
        or      #>$8000,a
        move    a1,x:(r7+$08)
        move    x:(r7+$04),a
        add     #>$1,a
        move    a1,x:(r7+$04)
        cmp     #>61,a
        bne     fp_ret
; the next vector, the next rung, or done
        clr     b
        move    b,x:(r7+$00)
        move    #>24,x0
        move    x0,x:(r7+$03)
        move    x:(r7+$02),a
        add     #>$1,a
        move    a1,x:(r7+$02)
        cmp     #>8,a
        bne     fp_ret
        move    b,x:(r7+$02)
        move    #>128,x0
        move    x0,x:(r7+$03)
        move    x:(r7+$01),a
        add     #>$1,a
        move    a1,x:(r7+$01)
        cmp     #>99,a
        bne     fp_ret
        move    b,x:(r7+$01)
        move    #>$3,x0
        move    x0,x:(r7+$00)
        move    #>64,x0
        move    x0,x:(r7+$03)
fp_ret:
        rts

; ---------------------------------------------------------------------------
; The rungs, 6 words each: load, the form, store (which returns for us).
; ---------------------------------------------------------------------------
fp_rungs:
; 0: control
        bsr     fp_load
        move    x0,a
        bra     fp_save
        nop
; 1: control, the wrong answer expected
        bsr     fp_load
        move    x0,a
        bra     fp_save
        nop
; 2: LOFI2
        bsr     fp_load
        abs     a b,y0
        bra     fp_save
        nop
; 3: LOFI2
        bsr     fp_load
        abs     b (r4)+n4
        bra     fp_save
        nop
; 4: LOFI2
        bsr     fp_load
        abs     b (r5)+n5
        bra     fp_save
        nop
; 5: LOFI2
        bsr     fp_load
        add     x0,a x:(r0)+,y1
        bra     fp_save
        nop
; 6: LOFI2
        bsr     fp_load
        add     x0,b a,x:(r4)
        bra     fp_save
        nop
; 7: LOFI2
        bsr     fp_load
        add     x1,b b,x:(r5)+n5
        bra     fp_save
        nop
; 8: LOFI2
        bsr     fp_load
        add     x1,b r3,y1
        bra     fp_save
        nop
; 9: LOFI2
        bsr     fp_load
        add     y1,a x:(r2)+,x0
        bra     fp_save
        nop
; 10: LOFI2
        bsr     fp_load
        and     y1,a b,r3
        bra     fp_save
        nop
; 11: LOFI2
        bsr     fp_load
        asl     a b,x0
        bra     fp_save
        nop
; 12: LOFI2
        bsr     fp_load
        asl     b n3,y1
        bra     fp_save
        nop
; 13: LOFI2
        bsr     fp_load
        asl     b x:(r4)+,a
        bra     fp_save
        nop
; 14: LOFI2
        bsr     fp_load
        asl     x0,b,b
        bra     fp_save
        nop
; 15: LOFI2
        bsr     fp_load
        asr     a x:(r0+n0),b
        bra     fp_save
        nop
; 16: LOFI2
        bsr     fp_load
        asr     a x:(r5)+,x1
        bra     fp_save
        nop
; 17: LOFI2
        bsr     fp_load
        asr     b r3,y0
        bra     fp_save
        nop
; 18: LOFI2
        bsr     fp_load
        asr     b x:(r4)+,x0
        bra     fp_save
        nop
; 19: LOFI2
        bsr     fp_load
        asr     x0,a,a
        bra     fp_save
        nop
; 20: LOFI2
        bsr     fp_load
        asr     x0,b,b
        bra     fp_save
        nop
; 21: LOFI2
        bsr     fp_load
        cmp     x1,b x0,x:(r0)+
        bra     fp_save
        nop
; 22: LOFI2
        bsr     fp_load
        mac     -x0,y1,a (r4)+n4
        bra     fp_save
        nop
; 23: LOFI2
        bsr     fp_load
        mac     -y0,x0,a
        bra     fp_save
        nop
; 24: LOFI2
        bsr     fp_load
        mac     -y1,x1,b r5,y1
        bra     fp_save
        nop
; 25: LOFI2
        bsr     fp_load
        mac     x1,x0,a
        bra     fp_save
        nop
; 26: LOFI2
        bsr     fp_load
        mac     x1,x0,a b,x:(r4)- b,y0
        bra     fp_save
        nop
; 27: LOFI2
        bsr     fp_load
        mac     x1,x0,a x:(r0)-,y1
        bra     fp_save
        nop
; 28: LOFI2
        bsr     fp_load
        mac     x1,x0,b
        bra     fp_save
        nop
; 29: LOFI2
        bsr     fp_load
        mac     x1,x0,b x:(r0+n0),a
        bra     fp_save
        nop
; 30: LOFI2
        bsr     fp_load
        mac     x1,y0,b y0,x:(r1)+
        bra     fp_save
        nop
; 31: LOFI2
        bsr     fp_load
        mac     x1,y0,b y0,x:(r1)+n1
        bra     fp_save
        nop
; 32: LOFI2
        bsr     fp_load
        mac     y0,x0,a x:(r0),x1
        bra     fp_save
        nop
; 33: LOFI2
        bsr     fp_load
        mac     y0,x0,a x:(r4)+,x0
        bra     fp_save
        nop
; 34: LOFI2
        bsr     fp_load
        mac     y0,x0,b x:(r1)+,x0
        bra     fp_save
        nop
; 35: LOFI2
        bsr     fp_load
        mac     y1,x1,a y1,x:(r1)+
        bra     fp_save
        nop
; 36: LOFI2
        bsr     fp_load
        mac     y1,y0,a (r5)+n5
        bra     fp_save
        nop
; 37: LOFI2
        bsr     fp_load
        mac     y1,y0,b r4,n5
        bra     fp_save
        nop
; 38: LOFI2
        bsr     fp_load
        maci    #>$633333,x0,a
        bra     fp_save
; 39: LOFI2
        bsr     fp_load
        maci    #>$633333,y1,b
        bra     fp_save
; 40: LOFI2
        bsr     fp_load
        move    a,x:(r5)+n5
        bra     fp_save
        nop
; 41: LOFI2
        bsr     fp_load
        move    x0,x:(r5)+
        bra     fp_save
        nop
; 42: LOFI2
        bsr     fp_load
        move    x1,x:(r1)+n1
        bra     fp_save
        nop
; 43: LOFI2
        bsr     fp_load
        move    x:(r2)+,x0 a,y1
        bra     fp_save
        nop
; 44: LOFI2
        bsr     fp_load
        move    x:(r3),a0
        bra     fp_save
        nop
; 45: LOFI2
        bsr     fp_load
        move    x:(r4)+,x1
        bra     fp_save
        nop
; 46: LOFI2
        bsr     fp_load
        move    x:(r5)+,x1
        bra     fp_save
        nop
; 47: LOFI2
        bsr     fp_load
        mpy     x1,x0,a b,y1
        bra     fp_save
        nop
; 48: LOFI2
        bsr     fp_load
        mpy     x1,x0,a x:(r1)-n1,x0
        bra     fp_save
        nop
; 49: LOFI2
        bsr     fp_load
        mpy     x1,x0,a x:(r1)-n1,x0 a,y1
        bra     fp_save
        nop
; 50: LOFI2
        bsr     fp_load
        mpy     x1,x0,a x:(r2)+n2,x0 b,y0
        bra     fp_save
        nop
; 51: LOFI2
        bsr     fp_load
        mpy     x1,x0,b x:(r1),x0
        bra     fp_save
        nop
; 52: LOFI2
        bsr     fp_load
        mpy     x1,x0,b x:(r1),x0 b,y0
        bra     fp_save
        nop
; 53: LOFI2
        bsr     fp_load
        mpy     x1,x0,b x:(r5)+,x1
        bra     fp_save
        nop
; 54: LOFI2
        bsr     fp_load
        mpy     x1,y0,a x:(r0)-,x1
        bra     fp_save
        nop
; 55: LOFI2
        bsr     fp_load
        mpy     x1,y0,b (r4)-n4
        bra     fp_save
        nop
; 56: LOFI2
        bsr     fp_load
        mpy     x1,y0,b b1,x0
        bra     fp_save
        nop
; 57: LOFI2
        bsr     fp_load
        mpy     y1,x1,a a,x0
        bra     fp_save
        nop
; 58: LOFI2
        bsr     fp_load
        mpy     y1,x1,b r2,x0
        bra     fp_save
        nop
; 59: LOFI2
        bsr     fp_load
        mpy     y1,y0,b a,x1
        bra     fp_save
        nop
; 60: LOFI2
        bsr     fp_load
        mpyi    #>$600000,x0,a
        bra     fp_save
; 61: LOFI2
        bsr     fp_load
        mpyi    #>$039052,x1,a
        bra     fp_save
; 62: LOFI2
        bsr     fp_load
        mpyi    #>$1ccccd,y0,b
        bra     fp_save
; 63: LOFI2
        bsr     fp_load
        neg     a b1,y1
        bra     fp_save
        nop
; 64: LOFI2
        bsr     fp_load
        neg     b a,x0
        bra     fp_save
        nop
; 65: LOFI2
        bsr     fp_load
        rnd     a n2,y0
        bra     fp_save
        nop
; 66: LOFI2
        bsr     fp_load
        rnd     b (r4)+n4
        bra     fp_save
        nop
; 67: LOFI2
        bsr     fp_load
        sub     b,a x:(r0)+,x1
        bra     fp_save
        nop
; 68: LOFI2
        bsr     fp_load
        sub     x0,a x:(r1),x0
        bra     fp_save
        nop
; 69: LOFI2
        bsr     fp_load
        sub     x0,b a,x:(r1)+
        bra     fp_save
        nop
; 70: LOFI2
        bsr     fp_load
        sub     x0,b x:(r1)+,x0
        bra     fp_save
        nop
; 71: LOFI2
        bsr     fp_load
        sub     x1,a x:(r2)+n2,y1
        bra     fp_save
        nop
; 72: LOFI2
        bsr     fp_load
        sub     y0,b a0,x:(r3)
        bra     fp_save
        nop
; 73: LOFI2
        bsr     fp_load
        sub     y1,b a,x:(r0)+
        bra     fp_save
        nop
; 74: LOFI2
        bsr     fp_load
        tfr     x0,a a,y0
        bra     fp_save
        nop
; 75: LOFI2
        bsr     fp_load
        tfr     x0,a b,y0
        bra     fp_save
        nop
; 76: LOFI2
        bsr     fp_load
        tfr     x0,a r3,b
        bra     fp_save
        nop
; 77: LOFI2
        bsr     fp_load
        tfr     x0,a x:(r0)+n0,x0
        bra     fp_save
        nop
; 78: LOFI2
        bsr     fp_load
        tfr     x0,b b,x1
        bra     fp_save
        nop
; 79: LOFI2
        bsr     fp_load
        tfr     x0,b r4,y1
        bra     fp_save
        nop
; 80: LOFI2
        bsr     fp_load
        tfr     y0,b (r3)+n3
        bra     fp_save
        nop
; 81: LOFI2
        bsr     fp_load
        tfr     y1,a a,x0
        bra     fp_save
        nop
; 82: LOFI2
        bsr     fp_load
        tfr     y1,b a,x1
        bra     fp_save
        nop
; 83: LOFI2
        bsr     fp_load
        tfr     y1,b b,x0
        bra     fp_save
        nop
; 84: LOFI2
        bsr     fp_load
        move    p:(r4),y1
        bra     fp_save
        nop
; 85: LOFI2
        bsr     fp_load
        move    p:(r5+n5),y0
        bra     fp_save
        nop
; 86: LOFI2
        bsr     fp_load
        move    x:(r1-$c),y1
        bra     fp_save
        nop
; 87: LOFI2
        bsr     fp_load
        move    x:(r1-$b),y0
        bra     fp_save
        nop
; 88: LOFI2
        bsr     fp_load
        tst a
        tge     r1,r2
        bra     fp_save
; 89: modulo
        bsr     fp_load
        move    x:-(r2),x0
        bra     fp_save
        nop
; 90: modulo
        bsr     fp_load
        move    x:-(r2),x0
        bra     fp_save
        nop
; 91: modulo
        bsr     fp_load
        sub     x0,a x:(r1)+,x0
        bra     fp_save
        nop
; 92: modulo
        bsr     fp_load
        mpy     y1,y0,a y0,x:(r2)+
        bra     fp_save
        nop
; 93: modulo
        bsr     fp_load
        move    x:(r2+n2),x0
        bra     fp_save
        nop
; 94: modulo
        bsr     fp_load
        mpy     x1,x0,a x:(r1)-n1,x0 a,y1
        bra     fp_save
        nop
; 95: modulo
        bsr     fp_load
        mac     x1,y0,b y0,x:(r1)+n1
        bra     fp_save
        nop
; 96: modulo
        bsr     fp_load
        move    x:(r1-$c),y1
        bra     fp_save
        nop
; 97: Y memory
        bsr     fp_load
        move    a,y:(r3)+
        bra     fp_save
        nop
; 98: Y memory
        bsr     fp_load
        move    a,y:(r3+$1)
        bra     fp_save
        nop

; ---------------------------------------------------------------------------
; fp_load -- the scratch, the pointers, then every data register, and the
; condition codes clear: the caller's next instruction is the form.
; ---------------------------------------------------------------------------
fp_load:
        move    #>$ffffff,m1
        move    #>$ffffff,m5
        move    x:(r7+$0b),a            ; the rung's word
        move    x:(r7+$01),x0
        add     x0,a
        move    a1,r5
        nop
        nop
        nop
        move    p:(r5),x0
        move    x0,x:(r7+$0d)
; the scratch in X
        move    x:(r7+$0b),a
        add     #>179,a
        move    a1,r5
        move    #>$40,n1
        move    r7,r1
        nop
        nop
        nop
        move    (r1)+n1
        nop
        nop
        do      #40,>fpl_x
        move    p:(r5)+,x0
        move    x0,x:(r1)+
fpl_x:
        nop
; ... and in Y, for a rung that asks
        move    x:(r7+$0d),a
        and     #>$20000,a
        beq     fpl_noy
        move    x:(r7+$0b),a
        add     #>179,a
        move    a1,r5
        move    x:(r7+$0c),r1
        nop
        nop
        do      #40,>fpl_y
        move    p:(r5)+,x0
        move    x0,y:(r1)+
fpl_y:
        nop
fpl_noy:
; r0..r6 = base + start + step i
        move    x:(r7+$0d),a
        and     #>$20000,a
        beq     fpl_bx
        move    x:(r7+$0c),b
        bra     fpl_base
fpl_bx:
        move    x:(r7+$0d),a
        clr     b
        and     #>$80000,a
        bne     fpl_base                ; from address 0
        move    r7,b
        add     #>$40,b
fpl_base:
        move    x:(r7+$0d),a
        and     #>$3f,a
        move    a1,x0
        add     x0,b
        move    x:(r7+$0d),a
        asr     #$6,a,a
        and     #>$7,a
        move    a1,x0                   ; the step
        move    #>$30,n1
        move    r7,r1
        nop
        nop
        nop
        move    (r1)+n1
        nop
        nop
        do      #7,>fpl_r
        move    b1,x:(r1)+
        add     x0,b
        nop
fpl_r:
        nop
        move    x:(r7+$0d),a            ; a p: rung's r4 and r5
        and     #>$40000,a
        beq     fpl_nop
        move    x:(r7+$0b),a
        add     #>221,a
        move    a1,x:(r7+$34)
        move    a1,x:(r7+$35)
fpl_nop:
; the M registers: linear for 0
        move    x:(r7+$0d),a
        asr     #$9,a,a
        and     #>$ff,a
        move    a1,x0
        move    x0,a
        move    #>$ffffff,x1
        tst     a
        teq     x1,a
        move    a1,x1
; the vector: 10 words at the table + 99 + 10 v
        move    x:(r7+$02),b
        asl     #$1,b,b
        move    b1,x0
        asl     #$2,b,b
        add     x0,b
        add     #>99,b
        move    x:(r7+$0b),x0
        add     x0,b
        move    b1,r5
        andi    #$0,ccr                 ; nothing below is arithmetic
        nop
        nop
        move    p:(r5)+,x0
        move    x0,a2
        move    p:(r5)+,x0
        move    x0,a1
        move    p:(r5)+,x0
        move    x0,a0
        move    p:(r5)+,x0
        move    x0,b2
        move    p:(r5)+,x0
        move    x0,b1
        move    p:(r5)+,x0
        move    x0,b0
        move    x1,m0
        move    x1,m1
        move    x1,m2
        move    x1,m3
        move    x1,m4
        move    x1,m6
        move    x1,y1                   ; m5 once r5 is done
        move    p:(r5)+,x0
        move    p:(r5)+,x1
        move    p:(r5)+,y0
        move    p:(r5)+,n5
        move    y1,m5
        move    n5,y1
        move    #>$1,n0
        move    #>$2,n1
        move    #>$3,n2
        move    #>$1,n3
        move    #>$2,n4
        move    #>$3,n5
        move    #>$1,n6
        move    x:(r7+$30),r0
        move    x:(r7+$31),r1
        move    x:(r7+$32),r2
        move    x:(r7+$33),r3
        move    x:(r7+$34),r4
        move    x:(r7+$35),r5
        move    x:(r7+$36),r6
        nop
        nop
        nop
        rts

; ---------------------------------------------------------------------------
; fp_save -- every register as the form left it. Moves of a part of an
; accumulator pass no limiter and change no condition code.
; ---------------------------------------------------------------------------
fp_save:
        move    a2,x:(r7+$10)
        move    a1,x:(r7+$11)
        move    a0,x:(r7+$12)
        move    b2,x:(r7+$13)
        move    b1,x:(r7+$14)
        move    b0,x:(r7+$15)
        move    x0,x:(r7+$16)
        move    x1,x:(r7+$17)
        move    y0,x:(r7+$18)
        move    y1,x:(r7+$19)
        move    sr,x0
        move    r0,x:(r7+$1b)
        move    r1,x:(r7+$1c)
        move    r2,x:(r7+$1d)
        move    r3,x:(r7+$1e)
        move    r4,x:(r7+$1f)
        move    r5,x:(r7+$20)
        move    r6,x:(r7+$21)
        move    n0,x:(r7+$22)
        move    n1,x:(r7+$23)
        move    n2,x:(r7+$24)
        move    n3,x:(r7+$25)
        move    n4,x:(r7+$26)
        move    n5,x:(r7+$27)
        move    n6,x:(r7+$28)
        move    x0,a
        and     #>$ff,a
        move    a1,x:(r7+$1a)
        move    #>$ffffff,m0
        move    #>$ffffff,m1
        move    #>$ffffff,m2
        move    #>$ffffff,m3
        move    #>$ffffff,m4
        move    #>$ffffff,m5
        move    #>$ffffff,m6
; a Y rung's memory is sent from the scratch in X
        move    x:(r7+$0d),a
        and     #>$20000,a
        beq     fps_z
        move    x:(r7+$0c),r5
        move    #>$40,n1
        move    r7,r1
        nop
        nop
        nop
        move    (r1)+n1
        nop
        nop
        do      #32,>fps_y
        move    y:(r5)+,x0
        move    x0,x:(r1)+
fps_y:
        nop
fps_z:
        rts
