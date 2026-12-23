; CYCLES_SEQUENTIAL_LOOPS
; ---------------------------------------------------------------------------
; RESONATOR -- 4-band Chamberlin SVF filter bank (FX1 station).
;
; S-4 RING style: wet = live input through four bandpasses. NOT a modal body.
;
; Per band (Chamberlin):
;   low  += f * band
;   high  = x - low - damp * band
;   band += f * high
;   y     = g_i * band
;
; P table (build rewrites the one table-base literal below), 99 words:
;   +0  F   33  Chamberlin f = 2*sin(pi*fc/fs), fc 40..4000
;   +33 DAMP 33  damp; squared spacing, index 0 = most resonant, 32 = widest
;   +66 SCAL 33 Q23 gain factors, 0 = mute, 127 = former SCAL 70
;
; Knobs: r6+0..3 = PIT1..PIT4, r6+4 = DECY, r6+5 = MIX
;        page 2: r6+$c/$d = GN1|GN2, GN3|GN4; r6+$e = SCAL|LIM
; REPLACE: out = lim(dry + MIX*(wet-dry)); MIX 127 forces wet only.
; wet = sum(g*band)*4. g = (GN/128)*SCAL_FACTOR*32.
; DECY high → low damp.
;
; LIM: shared current-block stereo peak limiter, one div outside sample DO.
; Ceiling = 0.75 - LIM*0.65/128 (LIM 0 bypass), near -2.5..-20 dBFS.
; Unity below ceiling, no makeup gain; approximately 63 ms block release.
; The second pass controls the first transient without nested DO/div.
; SCAL can overload the 24-bit band sum before this output limiter; LIM cannot
; undo distortion created earlier in the chain. RESONATOR's LIM reaches 0.1 FS.
;
; r7: $00..$0f L 4*(low,band), $10..$1f R same,
;     $20 fx2-dry  $21 MIX  $22 damp  $23 exc
;     $25/$26 prev L/R
;     $29 lim thresh (0 = off)  $2a lim level_s  $2b lim gain
;     $2e block peak  $2f block start
;     $30..$33 f0..f3  $34..$37 g0..g3  $38 SCAL Q23  $40..$43 pit<<16
;     $4b i  $5a P-base
;
; CYCLES_FORWARD_BRANCHES -- LIM 0 skips the envelope/GR path after MIX
; ---------------------------------------------------------------------------

init:
        move    x:>$213,r4
        move    #>$ffffff,m4
        move    x:(r4),x0
        move    x0,a
        move    #>$4000,x0
        sub     x0,a
        clr     b
        move    #>$1,x0
        tst     a
        tpl     x0,b
        move    b,x:(r7+$20)
        clr     a
        move    r7,r4
        move    #>$ffffff,m4
        do      #<$20,>rs_iz
        move    a,x:(r4)+
rs_iz:
        move    a,x:(r7+$25)
        move    a,x:(r7+$26)
        move    a,x:(r7+$29)            ; lim thresh (0 = off)
        move    a,x:(r7+$2a)            ; lim level_s
        move    #>$7fffff,a
        move    a,x:(r7+$2b)            ; lim gain starts at unity
        clr     a
        move    a,x:(r7+$38)
        rts

proc:
        move    x:(r7+$20),a
        tst     a
        bne     rs_end
        move    #>$fab1e0,r5
        move    r5,x:(r7+$5a)
; MIX
        move    x:(r6+$5),a
        and     #>$7f0000,a
        move    #$7f,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        move    #>$7fffff,x0
        teq     x0,a
        move    a,x:(r7+$21)
; DECY -> damp (high DECY = low damp index) + exc gain
        move    x:(r6+$4),a
        and     #>$7f0000,a
        move    a,x:(r7+$4c)
        move    #$7f,x0                  ; (short immediate: bits 23-16)
        move    x0,b
        sub     a,b
        move    b,a
        move    x:(r7+$5a),r5
        move    #$21,n5
        move    (r5)+n5
        move    a,x1
        and     #>$7fffff,a
        asr     #$12,a,a
        move    a1,n5
        move    x1,a
        and     #>$3ffff,a
        asl     #$5,a,a
        move    (r5)+n5
        move    a,x0
        move    p:(r5)+,y0
        move    p:(r5),b
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        move    a,x:(r7+$22)
; exc = 1 - u; DECY 127 → force 0 (less dry feed into the BPs)
        move    x:(r7+$4c),a
        move    #>$7fffff,x0
        move    x0,b
        sub     a,b
        move    #$7f,x0                  ; (short immediate: bits 23-16)
        move    x:(r7+$4c),a
        cmp     x0,a
        move    #$00,a                  ; 0, one word (a move: the flags stay the cmp's)
        teq     a,b
        move    b,x:(r7+$23)
; page-2 GN1..4 → $34..$37 as kn/128
        move    x:(r6+$c),a
        and     #>$7f0000,a
        move    a,x:(r7+$34)
        move    x:(r6+$c),a
        and     #>$00ff00,a
        asl     #$8,a,a
        move    a,x:(r7+$35)
        move    x:(r6+$d),a
        and     #>$7f0000,a
        move    a,x:(r7+$36)
        move    x:(r6+$d),a
        and     #>$00ff00,a
        asl     #$8,a,a
        move    a,x:(r7+$37)
; PIT1..4 → $40..$43 as <<16
        move    x:(r6),a
        and     #>$7f0000,a
        move    a,x:(r7+$40)
        move    x:(r6+$1),a
        and     #>$7f0000,a
        move    a,x:(r7+$41)
        move    x:(r6+$2),a
        and     #>$7f0000,a
        move    a,x:(r7+$42)
        move    x:(r6+$3),a
        and     #>$7f0000,a
        move    a,x:(r7+$43)
; SCAL table lookup, same Q23 interpolation as F/DAMP.
        move    x:(r6+$e),a
        and     #>$7f0000,a
        move    a,x1
        asr     #$12,a,a
        move    a1,n5
        move    x:(r7+$5a),r5
        move    #>$ffffff,m5
        move    #$42,n5
        move    (r5)+n5
        move    x1,a
        asr     #$12,a,a
        move    a1,n5
        move    (r5)+n5
        move    x1,a
        and     #>$3ffff,a
        asl     #$5,a,a
        move    a,x0
        move    p:(r5)+,y0
        move    p:(r5),b
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        move    a,x:(r7+$38)
; LIMIT_THRESHOLD
; f0..f3 from parked pits
        clr     a
        move    a,x:(r7+$4b)
        move    r7,r1
        move    #$30,n1
        move    (r1)+n1
        do      #4,>rs_fbd
        bsr     rs_flook
        move    x:(r7+$4b),a
        add     #$1,a                    ; (6-bit immediate)
        move    a,x:(r7+$4b)
rs_fbd:
; samples. Held across the loop: n0 = 0, n2 = SCAL's factor, n3 = 0.05, n5 = 0.02, r5 = $7fffff.
; None of them addresses memory. r1 holds the band sum, n1 the block's peak.
        move    #<$0,n0
        move    x:(r7+$38),n2
        move    #>$066666,n3
        move    #>$028f5c,n5
        move    #>$7fffff,r5
        move    n0,n1                   ; the block peak
; LIMIT_PREPARE
        do      n7,>rs_sz
; left: the drive. x while the previous sample is under 0.05 and this one over
; 0.02 (an edge), else exc*x.
        move    x:(r0),x1
        move    x:(r7+$23),y0
        mpy     x1,y0,b x1,a
        abs     a       n3,x0           ; |x|; 0.05
        move    b,y1                    ; exc*x, limited
        move    x:(r7+$25),b
        abs     b       n0,y0           ; |previous x|; 0
        cmp     x0,b    n5,x0           ; 0.02
        tge     y0,a
        cmp     x0,a    y1,b
        tgt     x1,b
        move    x1,x:(r7+$25)
        move    r7,r4
        move    b,x1                    ; the drive
        lua     (r7+$30),r3             ; the coefficients
        lua     (r7+$34),r2             ; the gains
        move    x:(r7+$22),y1           ; damp
        move    n0,r1                   ; the sum
        move    x:(r3),y0
        move    x:(r4)+,a
; one Chamberlin band a pass. In: a = low, y0 = f, r4 -> band. The next pass's two reads
; fill this one's waits.
        do      #<$4,>rs_bl
        move    x:(r4)-,x0              ; band
        mac     y0,x0,a x1,b            ; low += f*band
        mac     -x0,y1,b                ; high = drive - damp*band ...
        move    a,x:(r4)+ a,y0
        sub     y0,b    x:(r3)+,y0      ; ... - low; f again
        move    x:(r4),a
        move    b,x0
        mac     y0,x0,a x:(r2)+,x0      ; band += f*high; the gain
        move    r1,b
        move    a,x:(r4)+ a,y0
        mpy     y0,x0,a n2,y0           ; band*GN/128; SCAL's factor
        move    a,x0
        mpy     y0,x0,a
        asl     #$5,a,a                 ; x32
        add     a,b     x:(r3),y0
        move    x:(r4)+,a
        move    b,r1                    ; the sum, limited
rs_bl:
; dry + MIX*(wet - dry); MIX 127 is the wet alone
        move    r1,a
        asl     #$2,a,a
        move    x:(r0),x0
        move    a,y1                    ; wet
        move    y1,b
        sub     x0,b    x0,a
        move    x:(r7+$21),y0
        move    b,x0
        mac     y0,x0,a r5,x0
        move    y0,b
        cmp     x0,b
        teq     y1,a
        move    n1,b                    ; the block's peak, for LIM
        move    a,x:(r0)+ a,y0
        move    y0,a
        abs     a
        cmp     b,a
        tlt     b,a
        move    a,n1
; right, as the left
        move    x:(r0),x1
        move    x:(r7+$23),y0
        mpy     x1,y0,b x1,a
        abs     a       n3,x0           ; |x|; 0.05
        move    b,y1                    ; exc*x, limited
        move    x:(r7+$26),b
        abs     b       n0,y0           ; |previous x|; 0
        cmp     x0,b    n5,x0           ; 0.02
        tge     y0,a
        cmp     x0,a    y1,b
        tgt     x1,b
        move    x1,x:(r7+$26)
        lua     (r7+$10),r4             ; the second bank's states
        move    b,x1                    ; the drive
        lua     (r7+$30),r3             ; the coefficients
        lua     (r7+$34),r2             ; the gains
        move    x:(r7+$22),y1           ; damp
        move    n0,r1                   ; the sum
        move    x:(r3),y0
        move    x:(r4)+,a
        do      #<$4,>rs_br
        move    x:(r4)-,x0              ; band
        mac     y0,x0,a x1,b            ; low += f*band
        mac     -x0,y1,b                ; high = drive - damp*band ...
        move    a,x:(r4)+ a,y0
        sub     y0,b    x:(r3)+,y0      ; ... - low; f again
        move    x:(r4),a
        move    b,x0
        mac     y0,x0,a x:(r2)+,x0      ; band += f*high; the gain
        move    r1,b
        move    a,x:(r4)+ a,y0
        mpy     y0,x0,a n2,y0           ; band*GN/128; SCAL's factor
        move    a,x0
        mpy     y0,x0,a
        asl     #$5,a,a                 ; x32
        add     a,b     x:(r3),y0
        move    x:(r4)+,a
        move    b,r1                    ; the sum, limited
rs_br:
        move    r1,a
        asl     #$2,a,a
        move    x:(r0),x0
        move    a,y1                    ; wet
        move    y1,b
        sub     x0,b    x0,a
        move    x:(r7+$21),y0
        move    b,x0
        mac     y0,x0,a r5,x0
        move    y0,b
        cmp     x0,b
        teq     y1,a
        move    n1,b                    ; the block's peak, for LIM
        move    a,x:(r0)+ a,y0
        move    y0,a
        abs     a
        cmp     b,a
        tlt     b,a
        move    a,n1
rs_sz:
        nop
        move    n1,x:(r7+$2e)
; LIMIT_FINISH
rs_end:
        rts

; Look up f for pit word at $40+$4b into (r1)+
rs_flook:
        move    r7,r5
        move    #$40,n5
        move    (r5)+n5
        move    x:(r7+$4b),a
        move    a1,n5
        move    (r5)+n5
        move    x:(r5),a
        and     #>$7f0000,a
        move    a,x1
        move    x:(r7+$5a),r5
        move    #>$ffffff,m5
        asr     #$12,a,a
        move    a1,n5
        move    x1,a
        and     #>$3ffff,a
        asl     #$5,a,a
        move    (r5)+n5
        move    a,x0
        move    p:(r5)+,y0
        move    p:(r5),b
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        move    a,x:(r1)+
        rts
