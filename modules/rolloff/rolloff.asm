; ---------------------------------------------------------------------------
; ROLLOFF -- a cut-only highpass and lowpass, made for a track that
; records itself. Proven against modules/rolloff/rolloff_ref.py
; (verify_rolloff.py), which mirrors this file's integers block by block
; and says why no setting and no modulation can make the loop grow.
;
; Insert contract (frames in place at x:(r0), knobs from r6, state in the r7
; block). No buffer: FX1 or FX2.
;
; Record words (k << 16 | LFO fraction << 8):
;   r6+$0 LP  r6+$1 LDEP  r6+$2 LSLP  r6+$3 HP  r6+$4 HDEP  r6+$5 HSLP
;   r6+$c LINK (bits 22-16)
;
; The r7 block ($00..$39, all zeroed at init):
;   $00 HP's gliding knob, $01 its slope last block   $02 $03  LP's
;   $04 $38 $39  the last r, and the b and target it came from; $05 $0f $37  the
;     last mu, its slope and m: a second section moving with the first reuses both
;   $06 the slope of m (LP: of c)   $07 mu   $08 1 when no knob is gliding
;   $09 the slope (6 or 12 dB) of the filter whose targets are being made
;   $0a the frames' start   $0c the edge: steps from OFF   $0d scratch
;   $0e 1 while an LP runs
;   $10 $18 $20 $28  four sections: HP, HP's second, LP, LP's second:
;     HP +2 +1 L's state, high and low, +0 +3 R's (the order its loop reads
;     them in)   LP +0 L's, +1 R's
;     +4 m, the depth, running   +5 b, the corner   +6 m's target   +7 b's
;   $30 .. $36  the record words the targets were made from
;
; Targets are worked out only on a block whose record words moved or while a
; knob glides; a still block reuses them.
;
; No backward branch or bsr (every callee sits below its callers), no rep.
; AND and the shifts leave A2 stale: such a value leaves via a1.
; ---------------------------------------------------------------------------

init:
; ---- every slot to zero (verify_dirty_state). r5, never r1 (verify_init_regs)
        clr     a
        move    r7,r5
        move    #>$ffffff,m5
        do      #$3a,>lfinz
        move    a,x:(r5)+
lfinz:
        nop
        rts

; ===========================================================================
proc:
; ===========================================================================
        move    #>$ffffff,x0            ; every modifier linear
        move    x0,m1
        move    x0,m2
        move    x0,m3
        move    x0,m4
        move    x0,m5
        move    r0,x:(r7+$0a)
; ---- have the words moved, or was a knob still gliding? --------------------
        lua     (r6+$0),r3
        lua     (r7+$30),r4
        move    #>$1,x1
        move    x:(r7+$08),a
        clr     b
        tst     a
        teq     x1,b                    ; gliding (or the first block)
        do      #$6,>lfwdz
        move    x:(r3)+,x0
        move    x:(r4),a
        cmp     x0,a
        tne     x1,b
        move    x0,x:(r4)+
lfwdz:
        nop
        move    x:(r6+$c),x0
        move    x:(r4),a
        cmp     x0,a
        tne     x1,b
        move    x0,x:(r4)
        tst     b
        beq     ro_sectz
        move    x1,x:(r7+$08)
        move    #>$fab1e0,r2            ; the table's base, placed by the build
        lua     (r2+$3f),r2             ; base + 63: HP6 -63, HP12 -30, LP6 +3, LP12 +36,
                                        ; CUT6 +69, CUT12 +102 (lua reaches 63 at a time)
; ---- the HP -----------------------------------------------------------------
        move    x:(r6+$5),a
        and     #>$7f0000,a
        move    a1,x:(r7+$09)           ; HSLP
        move    x:(r6+$3),a
        and     #>$7fff00,a
        move    a1,x:(r7+$0c)           ; the edge: steps up from OFF
        lua     (r7+$00),r1
        lua     (r7+$10),r4
        lua     (r2-$3f),r3             ; HP6
        lua     (r2-$1e),r5             ; HP12
        move    #>$07a12d,y1            ; a slope's corner shift, 7.63 semitones
        bsr     ro_cor
        move    x:(r6+$4),a             ; HDEP
        bsr     ro_dep
; ---- the LP: LINK makes its knob the distance from the HP ------------------
        move    x:(r6+$2),a
        and     #>$7f0000,a
        move    a1,x:(r7+$09)           ; LSLP
        move    x:(r6+$0),a
        and     #>$7fff00,a
        move    a1,x1
        move    x:(r6+$3),a
        and     #>$7fff00,a
        move    a1,x0                   ; HP
        move    x:(r6+$c),a
        and     #>$7f0000,a             ; LINK
        move    #$0,b                   ; (a plain move keeps the flags)
        tne     x0,b
        add     x1,b
        move    #>$7f0000,x0
        cmp     x0,b
        tgt     x0,b
        move    b1,x1
        move    x0,a
        sub     x1,a
        move    a1,x:(r7+$0c)           ; the edge: steps down from OFF
        move    x1,a
        lua     (r7+$02),r1
        lua     (r7+$20),r4
        lua     (r2+$3),r3              ; LP6
        lua     (r2+$24),r5             ; LP12
        move    #>$f85ed3,y1
        bsr     ro_cor
        move    x:(r6+$1),a             ; LDEP
        bsr     ro_dep
ro_sectz:
; ---- the four sections, each a pass over the block; an idle one costs its test
        move    #$0,x0
        move    x0,x:(r7+$0e)
        move    #$3,m1                  ; an HP's state is a ring of four words
        move    #$3,m3
        lua     (r7+$10),r4
        bsr     ro_hpsec
        lua     (r7+$18),r4
        bsr     ro_hpsec
        move    #>$1,x0
        move    x0,x:(r7+$0e)
        move    x0,m1                   ; an LP's, of two
        move    x0,m3
        lua     (r7+$20),r4
        bsr     ro_lpsec
        lua     (r7+$28),r4
        bsr     ro_lpsec
        move    x:(r7+$0a),a            ; r0 past the block, whatever ran
        move    n7,x0
        add     x0,a
        add     x0,a
        move    a1,r0
        move    #>$ffffff,x0            ; the rings undone
        move    x0,m1
        move    x0,m3
        rts

; ---------------------------------------------------------------------------
; ro_hpsec, ro_lpsec -- one section over the block. r4 -> the section.
; Still: m and the corner fixed. Moving: m steps each sample, and the state
; first loses mu of itself for the rise. The state is read by one pointer and
; written by another, each on a ring of the section's words; a still loop reads
; the next channel's while this one's sums run. n1 only holds a number.
; ---------------------------------------------------------------------------
ro_hpsec:
        bsr     ro_prep
        tst     a
        beq     ro_houtz              ; off: nothing to do
        move    x:(r7+$0a),r0
        lua     (r4+$1),r3              ; writes; the still loop reads by r1
        move    x:(r4+$5),x0            ; G
        move    x:(r4+$4),x1            ; m
        cmp     #$2,a
        beq     ro_hmovz
        lua     (r4+$0),r1
        move    x:(r4+$2),a             ; L's state, high
        do      n7,>lfhsz
        move    x:(r0),b                ; L, its state's high word in a
        sub     a,b             x:(r1)+,y1 ; the other channel's, for its turn
        move    x:(r1)+,a0              ; this one's low word
        move    b,y0                    ; d = x - s
        mac     y0,x0,a                 ; low = s + G d
        move    x:(r0),b
        mac     y0,x0,a         a,y0    ; s' = low + G d
        mac     -x1,y0,b                ; x - m low
        rnd     b
        move    a0,x:(r3)+
        tfr     y1,a            a,x:(r3)+ a,y1
        move    b,x:(r0)+
        move    x:(r0),b                ; R, its state's high word in a
        sub     a,b             x:(r1)+,y1 ; the other channel's, for its turn
        move    x:(r1)+,a0              ; this one's low word
        move    b,y0                    ; d = x - s
        mac     y0,x0,a                 ; low = s + G d
        move    x:(r0),b
        mac     y0,x0,a         a,y0    ; s' = low + G d
        mac     -x1,y0,b                ; x - m low
        rnd     b
        move    a0,x:(r3)+
        tfr     y1,a            a,x:(r3)+ a,y1
        move    b,x:(r0)+
lfhsz:
        nop
ro_houtz:
        rts
ro_hmovz:
        lua     (r4+$2),r1
        move    x:(r7+$06),x0
        move    x0,n1                   ; m's slope
        move    x:(r7+$07),y1           ; mu
        move    x:(r4+$5),x0
        do      n7,>lfhmz
        move    x1,b
        move    n1,y0
        add     y0,b                    ; m steps
        move    x:(r1)-,a                ; L: its state, high
        move    b1,x1
        move    x:(r1)+,a0               ; ... and low
        move    a,y0
        move    x:(r0),b
        mac     -y1,y0,a                ; the rise in m paid for
        sub     a,b
        move    b,y0                    ; d = x - s
        mac     y0,x0,a                 ; low = s + G d
        move    x:(r0),b
        mac     y0,x0,a         a,y0    ; s' = low + G d
        mac     -x1,y0,b                ; x - m low
        rnd     b
        move    a0,x:(r3)+
        move    a,x:(r3)+
        move    b,x:(r0)+
        move    x:(r4),a                 ; R: its state, high
        move    x:(r1+$1),a0             ; ... and low
        move    a,y0
        move    x:(r0),b
        mac     -y1,y0,a                ; the rise in m paid for
        sub     a,b
        move    b,y0                    ; d = x - s
        mac     y0,x0,a                 ; low = s + G d
        move    x:(r0),b
        mac     y0,x0,a         a,y0    ; s' = low + G d
        mac     -x1,y0,b                ; x - m low
        rnd     b
        move    a0,x:(r3)+
        move    a,x:(r3)+
        move    b,x:(r0)+
lfhmz:
        nop
        move    x1,x:(r4+$4)
        rts

ro_lpsec:
        bsr     ro_prep
        tst     a
        beq     ro_loutz              ; off: nothing to do
        move    x:(r7+$0a),r0
        lua     (r4+$0),r1              ; writes
        move    x:(r4+$5),x1            ; b
        move    #>$7fffff,b
        sub     x1,b
        move    x:(r4+$4),y1            ; m
        move    b,x0
        mpy     x0,y1,b                 ; c = (1 - b) m
        cmp     #$2,a
        beq     ro_lmovz
        lua     (r4+$1),r3
        move    b1,y1
        move    x:(r4),b                ; L's state
        do      n7,>lflsz
        move    x:(r0),a                ; L, its state in b
        sub     b,a             x:(r3)+,x0 ; the other channel's, for its turn
        move    x:(r0),a        a,y0    ; d = x - s
        mac     x1,y0,b                 ; s' = s + b d
        mac     -y1,y0,a                ; x - c d
        rnd     b
        rnd     a
        tfr     x0,b            b,x:(r1)+
        move    a,x:(r0)+
        move    x:(r0),a                ; R, its state in b
        sub     b,a             x:(r3)+,x0 ; the other channel's, for its turn
        move    x:(r0),a        a,y0    ; d = x - s
        mac     x1,y0,b                 ; s' = s + b d
        mac     -y1,y0,a                ; x - c d
        rnd     b
        rnd     a
        tfr     x0,b            b,x:(r1)+
        move    a,x:(r0)+
lflsz:
        nop
ro_loutz:
        rts
ro_lmovz:
        lua     (r4+$0),r3
        move    y1,a                    ; m, stepped over the block
        move    x:(r7+$06),y1
        do      n7,>lflmsz
        add     y1,a
lflmsz:
        nop
        move    a1,x:(r4+$4)
        mpy     x0,y1,a
        move    a1,x:(r7+$06)
        move    a1,n1                   ; c's slope
        move    b1,y1
        move    x:(r7+$07),x0           ; mu
        do      n7,>lflmz
        move    n1,y0
        move    y1,a
        add     y0,a                    ; c steps
        move    x:(r3)+,b               ; L: s
        move    a1,y1
        move    x:(r0),a
        move    b,y0
        mac     -y0,x0,b                ; the rise in m paid for
        sub     b,a
        move    x:(r0),a        a,y0    ; d = x - s
        mac     x1,y0,b                 ; s' = s + b d
        mac     -y1,y0,a                ; x - c d
        rnd     b
        rnd     a
        move    b,x:(r1)+
        move    a,x:(r0)+
        move    x:(r3)+,b               ; R: s
        move    x:(r0),a
        move    b,y0
        mac     -y0,x0,b                ; the rise in m paid for
        sub     b,a
        move    x:(r0),a        a,y0    ; d = x - s
        mac     x1,y0,b                 ; s' = s + b d
        mac     -y1,y0,a                ; x - c d
        rnd     b
        rnd     a
        move    b,x:(r1)+
        move    a,x:(r0)+
lflmz:
        nop
        rts

; ---------------------------------------------------------------------------
; ro_cor -- a1 = the corner's target knob, r1 -> its gliding knob and last
; slope, r4 -> the pair of sections, r3 -> the table for 6 dB, r5 -> for 12, y1
; = the shift: both sections get the corner's target (+7, +7 of the second).
; The knob goes an eighth of the way a block, snapped when close, straight
; there while the filter is off; $08 is cleared while it glides. The two slopes'
; tables are one curve 7.63 semitones apart, so on a change of slope the
; gliding knob steps by that much the other way: the corner carries on from
; where it was and glides to its new place, and nothing jumps.
; ---------------------------------------------------------------------------
ro_cor:
        move    a1,x:(r7+$0d)
        move    x:(r1),a                ; the gliding knob
        move    x:(r7+$09),x0
        move    x:(r1+$1),b
        move    x0,x:(r1+$1)
        cmp     x0,b
        beq     ro_cosmz                ; the same slope
        tst     b
        beq     ro_couzz                ; 6 to 12: the shift
        sub     y1,a                    ; 12 to 6: back
        bra     ro_coclz
ro_couzz:
        add     y1,a
ro_coclz:
        move    #$0,x0
        tst     a
        tlt     x0,a
        move    #>$7f0000,x0
        cmp     x0,a
        tgt     x0,a
ro_cosmz:
        move    a1,y0
        move    x:(r7+$0d),x1
        move    x1,a
        sub     y0,a
        move    a,b
        abs     b
        move    #>$100,x0
        cmp     x0,b
        blt     ro_costz
        move    x:(r4+$4),b             ; m: 0 while the filter is off
        tst     b
        beq     ro_costz
        asr     #$3,a,a
        move    a1,x0
        move    y0,a
        add     x0,a
        move    #$0,x0
        move    x0,x:(r7+$08)           ; gliding
        bra     ro_cogdz
ro_costz:
        move    x1,a
ro_cogdz:
        move    a1,x0
        move    x0,x:(r1)
        move    x:(r7+$09),b
        tst     b
        bne     ro_cotwz
        move    r3,r5
ro_cotwz:
        bsr     ro_tab
        move    a1,x:(r4+$7)
        move    a1,x:(r4+$f)
        rts

; ---------------------------------------------------------------------------
; ro_dep -- a = a depth's knob word, r4 -> its pair: the m targets. FULL at
; 127; faded out over the corner's last step before OFF.
; ---------------------------------------------------------------------------
ro_dep:
        and     #>$7fff00,a
        move    a1,x0
        move    x0,a                    ; clean
        lua     (r2+$3f),r5
        lua     (r5+$6),r5              ; CUT6
        move    x:(r7+$09),b
        tst     b
        beq     ro_deonz
        lua     (r5+$21),r5             ; CUT12
ro_deonz:
        move    #>$7f0000,x0
        cmp     x0,a
        bge     ro_defuz
        bsr     ro_tab
        bra     ro_deedz
ro_defuz:
        move    #>$7fffff,a
ro_deedz:
        move    x:(r7+$0c),b            ; the edge
        move    #>$010000,x0
        cmp     x0,b
        bge     ro_destz
        asl     #$7,b,b
        move    b1,y1
        move    a1,x0
        mpy     x0,y1,a
ro_destz:
        move    a1,x:(r4+$6)
        move    a1,x1
        move    x:(r7+$09),b
        tst     b
        tne     x1,b                    ; two sections: the second the same
        move    b,x:(r4+$e)             ; else 0 (b is the slope, 0)
        rts

; ---------------------------------------------------------------------------
; ro_prep -- r4 -> a section -> a = 0 off, 1 still, 2 moving, with this
; block's slope and mu at $06 and $07. Uses a b x0 x1 y0 y1.
; ---------------------------------------------------------------------------
ro_prep:
        move    x:(r4+$4),b             ; m
        move    x:(r4+$6),x0            ; its target
        move    b,a
        add     x0,b                    ; (neither is negative)
        beq     ro_poffz                ; off, and staying off
        cmp     x0,a
        bne     ro_pgoz
        move    x:(r4+$5),b
        move    x:(r4+$7),x1
        cmp     x1,b
        beq     ro_pstlz                ; settled: nothing to work out
ro_pgoz:
        move    #$0,x1
        move    x1,x:(r7+$06)
        move    x1,x:(r7+$07)
        move    #>$4000,y0
        cmp     y0,a
        bge     ro_prunz
        cmp     x0,a
        bge     ro_prunz
        move    x0,a                    ; from (next to) nothing: a clean start
        cmp     y0,a
        tgt     y0,a
        move    a,x:(r4+$4)
        clr     a
        move    a,x:(r4)
        move    a,x:(r4+$1)
        move    a,x:(r4+$2)
        move    a,x:(r4+$3)
        move    x:(r4+$7),x0
        move    x0,x:(r4+$5)
ro_prunz:
        move    x:(r4+$7),y1            ; b's target
        move    x:(r4+$5),x0            ; b
        move    y1,a
        cmp     x0,a
        bge     ro_pcorz
; ---- the corner fell: the states times r. With q = W before / W after, r is
; 2 q / (1 + q), which is just under the square root that would pay exactly
        move    x:(r7+$38),a
        cmp     x0,a
        bne     ro_prnwz
        move    x:(r7+$39),a
        sub     y1,a
        bne     ro_prnwz
        move    x:(r7+$04),y1           ; the section before made the same move
        bra     ro_prscz
ro_prnwz:
        move    x0,x:(r7+$38)
        move    y1,x:(r7+$39)
        move    #>$7fffff,a
        sub     x0,a
        move    a,x0
        mpy     x0,y1,a                 ; (1 - b) b'
        move    a1,x1
        move    #>$7fffff,a
        sub     y1,a
        move    a,x0
        move    x:(r4+$5),y1
        mpy     x0,y1,a                 ; (1 - b') b
        add     x1,a
        asr     #$1,a,a
        add     #$1,a                   ; their mean, rounded up
        move    a1,x0
        move    x1,a
        andi    #$fe,ccr
        do      #$18,>lfpraz            ; do, not rep
        div     x0,a
lfpraz:
        nop
        move    a0,x:(r7+$04)
        move    a0,y1                   ; r
ro_prscz:
        move    x:(r4),x0
        mpy     x0,y1,a
        move    a,x:(r4)
        move    x:(r7+$0e),b
        tst     b
        bne     ro_plpsz
        move    a0,x:(r4+$3)            ; (an HP's R)
        move    x:(r4+$2),x0
        mpy     x0,y1,a
        move    a1,x:(r4+$2)
        move    a0,x:(r4+$1)
        bra     ro_pcorz
ro_plpsz:
        move    x:(r4+$1),x0            ; an LP's R
        mpy     x0,y1,a
        move    a1,x:(r4+$1)
ro_pcorz:
        move    x:(r4+$7),x0
        move    x0,x:(r4+$5)
; ---- m: an eighth of the way a block, a straight line over its samples
        move    x:(r4+$6),a
        move    x:(r4+$4),x0
        sub     x0,a
        move    a,b
        abs     b
        cmp     #$10,b
        blt     ro_psnaz
        tst     a
        bmi     ro_pfalz
        asr     #$7,a,a
        add     #$1,a
        move    a1,x1
        move    x0,b
        asr     #$3,b,b                 ; a rise is at most an eighth of m a sample
        move    b1,y0
        move    x1,a
        cmp     y0,a
        tgt     y0,a
        move    a1,x:(r7+$06)
        move    a1,x1
        move    x:(r7+$0f),a
        cmp     x1,a
        bne     ro_pmnwz
        move    x:(r7+$37),a
        cmp     x0,a
        bne     ro_pmnwz
        move    x:(r7+$05),x1
        move    x1,x:(r7+$07)
        bra     ro_pmovz
ro_pmnwz:
        move    x1,x:(r7+$0f)
        move    x0,x:(r7+$37)
        move    x1,a
        andi    #$fe,ccr
        do      #$18,>lfpmuz            ; mu = slope / 2 m, rounded up
        div     x0,a
lfpmuz:
        nop
        move    a0,x1
        move    x1,a
        asr     #$1,a,a
        add     #$1,a
        move    a1,x:(r7+$05)
        move    a1,x:(r7+$07)
        bra     ro_pmovz
ro_pfalz:
        asr     #$7,a,a
        move    a1,x:(r7+$06)
ro_pmovz:
        move    #>$2,a
        rts
ro_psnaz:
        move    x:(r4+$6),x0
        move    x0,x:(r4+$4)
        move    x0,a
        tst     a
        beq     ro_poffz
ro_pstlz:
        move    #>$1,a
        rts
ro_poffz:
        clr     a
        rts

; ---------------------------------------------------------------------------
; ro_tab -- a = a knob word, r5 -> a 33-word P table -> a1 = T[i] +
; f (T[i+1] - T[i]), floored; i = bits 22-18, f = bits 17-8. Uses x0 x1 y0 y1
; b n5; r5 moves. (VIBRATO's vb_tab.)
; ---------------------------------------------------------------------------
ro_tab:
        and     #>$7fff00,a
        move    a1,x1                   ; u
        lsr     #$12,a                  ; (a1 only)
        move    a1,n5                   ; i
        move    x1,a
        and     #>$03ff00,a
        asl     #$5,a,a
        move    a1,x0                   ; f
        move    (r5)+n5
        move    p:(r5)+,y0              ; T[i]
        move    p:(r5),b                ; T[i+1]
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a                 ; f (T[i+1] - T[i])
        add     y0,a
        rts
