; ---------------------------------------------------------------------------
; DISTORX -- the BOSS SD-1 (1981) and the Pro Co RAT (1978) in one insert.
;
; GENERATED (do not edit) from distorx.tmpl.asm by generate_asm.py (every constant comes
; from manifest.py, which computes it from the pedals' part values). Edit the
; template, then: python3 modules/distorx/generate_asm.py
;
; Insert contract: frames in place at x:(r0)/x:(r0+n0), knobs from r6,
; state in this instance's r7 block ($00..$50; past $3f by pointer only).
; No bus, no buffers, no shared window.
;
; MODE (page 1, the sixth knob) picks the pedal: 0 OFF, 1 SD-1, 2 RAT, 3 TURBO.
; v8 (18 Oct 2026): OFF, the default, runs nothing (the frames pass untouched),
; so DISTORX can be put on a track live and faded in; the SD-1 at 1x like the
; RAT; a settled block (d = 0, MIX 127) writes the wet alone. All for core 1's
; budget on T1 (README "On the unit").
; The SD-1 path is the circuit of README "The SD-1" (manifest.py's constants).
; Shared callees carry its per-block decode (the knob stretch, the LN lookup,
; the TONE polynomials as a loop over a P table); the MODE fade multiplies MIX
; by (1 + d) and is MIX exactly when d = 0.
;
; ---- the MODE fade -----------------------------------------------------------
; d in [-1, 0] steps 1/128 a sample: towards -1 while the knob asks for
; another pedal, towards 0 otherwise. MIX x (1 + d) goes to the dry signal and
; back, 2.9 ms each way. At d = -1 with the knob on another pedal, the block
; zeroes every state slot ($12..$3c, $40..$50) and the new pedal starts from rest.
; $3b the pedal running (m << 16: 0 OFF, 1 SD-1, 2 RAT, 3 TURBO; init OFF)
; $30 v8: 1 = a settled block (d = 0, the knob's pedal on, MIX 127)   $3d d   $3e d's step this block   $3f the knob's
;
; ---- the r7 block since v11 (README "v11") ----------------------------------
; Both pedals keep their coefficients at $00.. in the order the sample loop reads
; them, so r1 walks them, and their state at $40.. in the order it is read and
; written, so r2 reads it and r3 writes it behind. Only one pedal runs at a time;
; a switch clears $12..$3c and $40..$50.
; SD-1  $00 Gi  $01 $02 HP 7.2 Hz c p  $03 $04 HP 88 Hz  $05 $06 HP 720 Hz
;   $07..$0b G C (48 bits) A B for z >= 0  $0c..$10 for z < 0  $11 $12 the rail, +-
;   $13 b1  $14 b0  $15 b2  $16 -a1  $17 -a2 (all /2)  $18 $19 the 1.59 kHz pole l p
;   $1a $1b the rail  $1c $1d HP 10.8 Hz 1-p, c/2  $1e LEVEL  $1f MIX
;   $20..$23 the knob cache  $32..$3a the decode's parking
;   state $40 vin1 $41 y1 $42 vp1 $43 h1 $44 $45 o1 (n-1, n-2) $46 $47 t (n-1, n-2)
;   $48 o2 $49 $4a the output HP (48 bits) $4b o2, clamped
; RAT   $00 Gi  $01 $02 the input HP 1-p, c  $03 r-1  $04 (1-th) r  $05 c5  $06 c6
;   $07 th W r/128  $08 $09 the slew +-SRT/8  $0a $0b the rails +-VSAT  $0c q  $0d W/128
;   $0e K5  $0f K6  $10 rho  $11 s8  $12 s9  $13 KX  $14 $15 C/2 (48 bits)  $16 $17 X/2's
;   limits  $18 8N  $19 N k/8  $1a aD  $1b a9  $1c a8  $1d 2 K7  $1e K9  $1f GR8
;   $20 $21 the output HP 1-p, c/2  $22 LEVEL  $23 MIX
;   $24..$27 the knob cache  $28..$2b the decode's parking
;   state $40 $41 the input HP $42 vin1 $43 vo $44 d1 $45 $46 vh5 $47 $48 vh6 $49 $4a vh7
;   $4b vh8 $4c $4d vh9 $4e $4f the output HP $50 g1
; both  $2f calm  $30 settled  $31 MIX  $3b $3d $3e $3f the fade (above)
;
; ---- the RAT, at the sample rate (twice it until 15 Oct 2026) ---------------
;   vp   = HP 7.2 Hz (in), 48-bit state         C1/R2, 1x
;   z    = 2x interpolation of vp               the SD-1's 11-tap halfband
;   the LM308 stage (dtx_rstage), volts/4; C4 left out (README):
;     c0 = c5 vh5 + c6 vh6                      so that v- = q vo + c0
;     vo = r vo1 + (1-th) r d1 + th W r (z - c0)  the integrator, implicit
;     vo within vo1 +- SRT (slew), then +-VSAT (the rails)
;     vm = q vo + c0;  d1 = W (z - vm) (a word: +-4 V, README)
;     vh5,6 += K5,6 (vm - vh5,6)                C5, C6 (48 bits)
;   the clipper node (dtx_rstage), volts/8:
;     vs = vo/2 - vh7                           C7's voltage out
;     u  = rho vs + s8 vh8 + s9 vh9             the node's drive (x Rp)
;     X/2 = |u| KX + C/2 = (U + 12)/256         U = u/N + k + ln k, -11..116
;     v  = u + sgn(u) (N k/8 - 16N omega(U)/128)   the diode law, exact
;     vh7 += K7 (vs - v);  vX = aD v + a8 vh8 + a9 vh9
;     vh8 = 2 vX - vh8;  g = GR8 (vX - vh9);  vh9 += K9 (vX - vh9)
;   out  = 2x decimation of g, HP 1.6 Hz (48-bit state), x LEVEL
;
; ---------------------------------------------------------------------------

init:
        move    #>$ffffff,m3            ; linear: the clear walks r3
        move    r7,r3
        clr     a
        do      #$51,>dxzinit           ; do, not rep: interrupts stay serviced (tools/build/norep.py)
        move    a,x:(r3)+               ; every slot $00..$50 (verify_dirtystate)
dxzinit:
        move    #$80,x0                  ; d = -1, the pedal OFF ($3b = 0 from the clear): (short immediate: bits 23-16)
                                        ; a pedal chosen later switches in and fades in
        move    x0,x:(r7+$3d)
        rts

proc:
        move    #>$ffffff,m3            ; linear: the callees walk r3, the
        move    #>$ffffff,m4            ; tables r4/r5
        move    #>$ffffff,m5
        move    #>$fab1e0,r4            ; the P table: WF LN EXP TAPER TP OM MK
; ===========================================================================
; PER BLOCK, every MODE
; ===========================================================================
; ---- MODE: the knob's pedal, and the switch at the bottom of the fade ------
        move    x:(r6+$5),a
        and     #>$7f0000,a
        move    #$03,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        tgt     x0,a                    ; anything past TURB is TURB
        move    a1,x:(r7+$3f)           ; the knob's pedal
        move    x:(r7+$3d),a            ; d, a clean load
        move    #$80,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        bne     dtx_keep                ; still sounding: no switch
        move    x:(r7+$3b),a
        move    x:(r7+$3f),x0
        cmp     x0,a
        beq     dtx_keep                ; silent, and already that pedal
        move    r7,r3                   ; the switch: every state slot to zero
        move    #$12,n3
        move    (r3)+n3
        clr     a
        do      #$2b,>dxzswap           ; do, not rep
        move    a,x:(r3)+               ; $12..$3c
dxzswap:
        move    (r3)+                   ; past $3d..$3f, the fade's own
        move    (r3)+
        move    (r3)+
        do      #$11,>dxzwalk
        move    a,x:(r3)+               ; $40..$50, the pedals' state
dxzwalk:
        move    x:(r7+$3f),x0
        move    x0,x:(r7+$3b)           ; the new pedal
dtx_keep:
        move    x:(r7+$3b),a
        move    x:(r7+$3f),x0
        cmp     x0,a
        move    #$ff,a                   ; -1/128 a sample: fading out ... (short immediate: bits 23-16)
        move    #$01,x0                  ; ... +1/128: the knob's pedal is on (short immediate: bits 23-16)
        teq     x0,a
        move    a,x:(r7+$3e)
; ---- v8: OFF -- nothing runs, the frames (in place) pass untouched ----------
        move    x:(r7+$3b),a
        tst     a
        bne     dtx_on
        rts
dtx_on:
; ---- IN -> Gi = 2^(-2 + 4w)/4 (EXP, interpolated) ----------------------------
        move    x:(r6+$3),a
        and     #>$7fffff,a
        move    a,x0
        move    #>$000132,b
        bsr     dtx_tab
        move    a,x:(r7+$00)            ; Gi
; ---- MIX: value/128, 127 pinned to full scale (transient's) -------------------
        move    x:(r6+$4),a
        and     #>$7f0000,a
        move    #$7f,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        move    #>$7fffff,x0
        teq     x0,a
        move    a,x:(r7+$31)
; ---- v8: a settled block -- d = 0, the knob's pedal on, MIX 127: dtx_out
; writes the wet alone (MIX x (1 + d) would be 1 - 2^-23).
; A calm block (d = 0 and the step up: d stays 0 through the block) needs no fade
; arithmetic at all: $2f; settled is calm with MIX 127: $30.
        move    a1,y1                   ; MIX
        move    #$00,b                   ; (short immediate: bits 23-16)
        move    b1,x:(r7+$30)
        move    b1,x:(r7+$2f)
        move    x:(r7+$3d),a
        tst     a                       ; d = 0?
        bne     dtx_nofast
        move    x:(r7+$3e),a
        move    #$01,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a                    ; the step up (the knob's pedal on)?
        bne     dtx_nofast
        move    #>$000001,b
        move    b1,x:(r7+$2f)           ; calm
        move    y1,a
        move    #>$7fffff,x0
        cmp     x0,a                    ; MIX 127?
        bne     dtx_nofast
        move    b1,x:(r7+$30)           ; settled
dtx_nofast:
        move    #$1,n0                  ; (short immediate, stock's own form)
        move    x:(r7+$3b),a
        move    #$01,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        bne     dtx_rat
; ===========================================================================
; MODE 1: THE SD-1 (its per-block decode, then its loop)
; ===========================================================================
; ---- v8: the knobs as last decoded ($20 LEVL $21 TONE $22 DRIV, $23 = 1 when
; valid; the init and every switch clear it): the same three words, the same
; decode -- skip it. The words compared whole, LFO fractions included.
        move    x:(r7+$23),a
        tst     a
        beq     sod_new
        move    x:(r6+$0),a
        move    x:(r7+$20),x0
        cmp     x0,a
        bne     sod_dec
        move    x:(r6+$1),a
        move    x:(r7+$21),x0
        cmp     x0,a
        bne     sod_dec
        move    x:(r6+$2),a
        move    x:(r7+$22),x0
        cmp     x0,a
        beq     sod_go
sod_new:                                ; the pedal just switched on: the walk's constants
        move    #>$7fef31,x0
        move    x0,x:(r7+$01)
        move    #>$7fde61,x0
        move    x0,x:(r7+$02)
        move    #>$7f32e4,x0
        move    x0,x:(r7+$03)
        move    #>$7e65c9,x0
        move    x0,x:(r7+$04)
        move    #>$79c044,x0
        move    x0,x:(r7+$05)
        move    #>$738087,x0
        move    x0,x:(r7+$06)
        move    #>$69999a,x0
        move    x0,x:(r7+$11)
        move    #>$966666,x0
        move    x0,x:(r7+$12)
        move    #>$0d08dd,x0
        move    x0,x:(r7+$18)
        move    #>$65ee46,x0
        move    x0,x:(r7+$19)
        move    #>$69999a,x0
        move    x0,x:(r7+$1a)
        move    #>$966666,x0
        move    x0,x:(r7+$1b)
        move    #>$003282,x0
        move    x0,x:(r7+$1c)
        move    #>$3ff35f,x0
        move    x0,x:(r7+$1d)
sod_dec:
        move    x:(r6+$0),x0
        move    x0,x:(r7+$20)
        move    x:(r6+$1),x0
        move    x0,x:(r7+$21)
        move    x:(r6+$2),x0
        move    x0,x:(r7+$22)
        move    #>$000001,x0
        move    x0,x:(r7+$23)
; ---- DRIV -> Rf/2^20 = R5 + x VR1 (x = knob * 128/127, capped at 1) ----------
        move    x:(r6+$2),a
        bsr     dtx_knob                ; x (limited below 1.0)
        move    #>$7a1200,y1
        move    #>$040740,a
        mac     x0,y1,a                 ; Rf_s
        move    a,x0
        move    x0,x:(r7+$39)
        move    #>$267b88,y1
        mpy     x0,y1,a                 ; G2 = Rf/R6 * 4/(N2 2^15)
        move    a,x:(r7+$07)
        asl     #$1,a,a
        move    a,x:(r7+$0c)            ; G1 = 2 G2 (N1 = N2/2)
        move    #>$03bbdb,y1
        mpy     x0,y1,a                 ; k2 = Is Rf / N2
        move    a,x:(r7+$3a)
; ---- ln k2 / 16 = ln(Is/N2)/16 + ln(Rf)/16 (clb, normf, LN) ------------------
        move    x0,a                    ; Rf_s, a clean load
        clb     a,b                     ; b1 = floor(log2 Rf_s) + 1
        normf   b1,a                    ; m in [0.5, 1)
        move    b1,x:(r7+$37)           ; the exponent, parked
        bsr     dtx_ln                  ; ln(m)/16
        move    a,x1
        move    x:(r7+$37),b            ; the exponent, a clean load
        asl     #$12,b,b                ; e/32
        move    b,x0
        move    #>$58b90c,y1
        mpy     x0,y1,b                 ; e ln2/32
        asl     #$1,b,b                 ; e ln2/16
        add     x1,b
        add     #>$e3b923,b                ; + (ln(Is/N2) + 20 ln2)/16
        move    b,x:(r7+$37)            ; ln k2 / 16
        move    x:(r7+$37),b
        add     #>$058b91,b            ; k1 = 2 k2
        move    b,x:(r7+$38)            ; ln k1 / 16
; ---- C = (k + ln k + 8)/2^15, 48 bits, per side -------------------------------
        move    x:(r7+$37),a
        asr     #$b,a,a                 ; 16 (ln k2/16) / 2^15
        move    x:(r7+$3a),b
        asr     #$f,b,b                 ; k2 / 2^15
        add     b,a
        add     #>$000800,a             ; + 8/2^15
        move    a1,x:(r7+$08)
        move    a0,x:(r7+$09)
        move    x:(r7+$38),a
        asr     #$b,a,a
        move    x:(r7+$3a),b
        asr     #$e,b,b                 ; k1 / 2^15 = 2 k2 / 2^15
        add     b,a
        add     #>$000800,a
        move    a1,x:(r7+$0d)
        move    a0,x:(r7+$0e)
; ---- A = 4N, B = -A ln(k)/16, per side ---------------------------------------
        move    #>$2e6136,y1
        move    y1,x:(r7+$0a)
        move    x:(r7+$37),x0
        mpy     -x0,y1,a
        move    a,x:(r7+$0b)
        move    #>$17309b,y1
        move    y1,x:(r7+$0f)
        move    x:(r7+$38),x0
        mpy     -x0,y1,a
        move    a,x:(r7+$10)
; ---- TONE -> t (the W taper) -> the biquad, exact ------------------------------
        move    x:(r6+$1),a
        bsr     dtx_knob                ; x
        move    x0,a                    ; a clean load
        sub     #>$400000,a             ; d = x - 1/2
        move    a,x0
        mpy     x0,x0,b                 ; d^2
        move    b,y1
        move    #>$666666,x0
        mpy     x0,y1,b                 ; 0.8 d^2
        add     #>$266666,b              ; + 0.3
        move    b,y1
        move    a,x0                    ; d
        mpy     x0,y1,b                 ; d (0.3 + 0.8 d^2)
        add     #>$200000,b             ; t/2 = 1/4 + d (0.3 + 0.8 d^2)
        asl     #$1,b,b
        move    b,y1                    ; t, limited below 1.0
; the six coefficients as quadratics in t (manifest TONE_POLY, the TP table):
; B0 B1 B2 A1 A2 A0, each /8, to $32..$37
        move    #>$000174,n5
        move    r4,r5
        move    (r5)+n5
        move    r7,r3
        move    #$32,n3
        move    (r3)+n3
        do      #$6,>dtx_tpe
        move    p:(r5)+,x0              ; P2
        mpy     x0,y1,a
        move    p:(r5)+,x0              ; P1
        add     x0,a
        move    a,x0
        mpy     x0,y1,a
        move    p:(r5)+,x0              ; P0
        add     x0,a
        move    a,x:(r3)+
dtx_tpe:
        move    x:(r7+$37),x0           ; A0/8, in 0.018 .. 0.125
        move    #$02,a                   ; (short immediate: bits 23-16)
        bsr     dtx_div                 ; q = 1/(8 A0)
        move    x:(r7+$32),x0
        mpy     x0,y1,a
        asl     #$5,a,a                 ; (B0/8)(1/(8 A0)) 32 = b0/2
        move    a,x:(r7+$14)
        move    x:(r7+$33),x0
        mpy     x0,y1,a
        asl     #$5,a,a
        move    a,x:(r7+$13)            ; b1/2
        move    x:(r7+$34),x0
        mpy     x0,y1,a
        asl     #$5,a,a
        move    a,x:(r7+$15)            ; b2/2
        move    x:(r7+$35),x0
        mpy     -x0,y1,a
        asl     #$5,a,a
        move    a,x:(r7+$16)            ; -a1/2
        move    x:(r7+$36),x0
        mpy     -x0,y1,a
        asl     #$5,a,a
        move    a,x:(r7+$17)            ; -a2/2
; ---- LEVL: linear, like VR2; x 0.68 (R10) x 1.41 (makeup) x 4 (V/4 -> 1 V) --
        move    x:(r6+$0),a
        bsr     dtx_knob
        move    #>$3d923a,y1
        mpy     x0,y1,a
        move    a,x:(r7+$1e)            ; the output gain / 8
; ===========================================================================
; THE SD-1 SAMPLE LOOPS: the fade (d moving), calm (d = 0), settled (wet alone)
; ===========================================================================
; ---- the loop's pointers -------------------------------------------------------
sod_go:
        move    x:(r7+$31),x0
        move    x0,x:(r7+$1f)           ; MIX, the walk's last word
        move    #>$ffffff,m1            ; r1 r2 r3 walk linear
        move    #>$ffffff,m2
        move    r7,r3
        move    #$7,n3
        move    #>$0000f0,n4            ; the loop's WF lookup: WF + 14 x 16, plus the 16 a signed 2m takes off
        move    (r3)+n3
        move    (r4)+n4
        move    r3,x0                   ; the clipper's words for z >= 0 (D5+D6), r7 + $07
        move    #$5,n3
        move    (r3)+n3
        move    r3,n4                   ; ... and for z < 0 (D4), r7 + $0c
        move    (r3)+n3
        move    r3,n6                   ; the walk after them, r7 + $11
        move    #>$00002f,n3
        move    (r3)+n3
        move    r3,n1                   ; the state's first word, r7 + $40
        move    x0,n3
        move    x:(r7+$30),a
        tst     a
        bne     sod_wet
        move    x:(r7+$2f),a
        tst     a
        bne     sod_calm
        do      n7,>sod_end
        bsr     sod_stage
        bsr     dtx_out                 ; the MODE fade, MIX, both channels
        nop                             ; LA: never a bsr (the chip decides the loop-back at LA;
                                        ; a call there ran one junk block now and then on the unit)
sod_end:
        move    #>$ffffff,m3
        rts
sod_calm:
        do      n7,>sod_cend
        bsr     sod_stage
        move    x:(r1)+,y1              ; MIX x (1 + d) with d = 0 is MIX
        move    x:(r0)+,x0              ; dry L
        tfr     y0,a    x:(r0)-,x1      ; dry R
        tfr     y0,b
        sub     x0,a
        sub     x1,b
        asr     a                       ; (wet - dry)/2, L
        asr     b                       ; R
        move    a,y0
        mpy     y1,y0,a b,y0
        mpy     y1,y0,b
        asl     a
        asl     b
        add     x0,a
        add     x1,b
        move    a,x:(r0)+
        move    b,x:(r0)+
sod_cend:
        move    #>$ffffff,m3
        rts
sod_wet:
        do      n7,>sod_wend
        bsr     sod_stage
        move    y0,x:(r0)+
        move    y0,x:(r0)+
        nop
sod_wend:
        move    #>$ffffff,m3
        rts

; ---------------------------------------------------------------------------
; sod_stage -- one sample of the SD-1 up to the wet in y0: the input, its three
; HPs, the clipper (F, inline), TONE, the 1.59 kHz pole, the output HP, LEVEL.
; Straight-line. r1 walks the coefficients $00..$1e in the order they are used
; (of the clipper's two sets of five it takes one, by the sign of z; left on MIX,
; $1f), r2 reads the state $40..$4b and r3 writes it behind; all three are rewound
; here. Uses a b x0 x1 y0 y1 r1 r2 r3 r5 n2 n5; reads r0 r4 r7, n1 n3 n4 n6.
; ---------------------------------------------------------------------------
sod_stage:
        move    r7,r1
        move    n1,r2
        move    n1,r3
        move    x:(r0)+,a
        move    x:(r0)-,x0
; ---- mono in, IN; HP 7.2 Hz: y = c (vin - vin[n-1]) + p y[n-1] --------------------
        add     x0,a    x:(r1)+,y1      ; Gi
        asr     a       x:(r2)+,x1      ; (L + R)/2; vin[n-1]
        move    x:(r1)+,y0              ; c
        move    a,x0
        mpy     x0,y1,a x:(r1)+,y1      ; vin; p
        move    x:(r2)+,x0              ; y[n-1]
        mpy     x0,y1,b a,x:(r3)+
        move    a,y1                    ; vin
        mac     y1,y0,b x:(r1)+,y1      ; HP 88 Hz's c
        mac     -x1,y0,b                ; y
; ---- HP 88 Hz: vp = c (y - y[n-1]) + p vp[n-1] ------------------------------------
        mpy     -x0,y1,a x:(r2)+,x1     ; vp[n-1]
        move    b,x:(r3)+       b,y0    ; y
        mac     y1,y0,a x:(r1)+,y1      ; p
        mac     y1,x1,a x:(r1)+,y1      ; vp; HP 720 Hz's c
; ---- HP 720 Hz: h = c (vp - vp[n-1]) + p h[n-1] -------------------------------------
        mpy     -y1,x1,b x:(r2)+,x0     ; h[n-1]
        move    a,x:(r3)+       a,y0    ; vp
        mac     y1,y0,b x:(r1)+,y1      ; p
        mac     x0,y1,b y0,x1           ; h (its sign picks the side); vp, kept in x1
; ---- vf = F(h): X = |z| G + C, 48 bits ----------------------------------------------
        move    n3,a
        move    n4,x0
        tmi     x0,a                    ; z < 0: D4's words
        move    b,x0                    ; z = h, the word
        move    a1,r1
        move    x0,a
        abs     a       x0,x:(r3)+
        move    x0,n2                   ; z, for the sign at the end
        move    a,x0                    ; |z|
        move    x:(r1)+,y1              ; G
        move    x:(r1)+,b               ; C, high word (b0 cleared)
        move    x:(r1)+,b0              ; C, low word
        mac     x0,y1,b r4,r5
        clb     b,a
        normf   a1,b                    ; m in [0.5, 1)
        asl     b                       ; 2m: bit 23 set, so the reload below is negative (16 less: WFP16 adds it)
        asl     #$4,a,a                 ; the octave x 16
        move    b1,x0
        move    x0,b
        asr     #$13,b,b                ; b1 = seg - 16, b0 = the fraction x 2
        add     b,a     b0,x0           ; a1 = the point (a0 was 0: no carry)
        move    a1,n5
        move    x0,b
        lsr     b
        move    (r5)+n5
        move    b1,x0                   ; frac
        move    p:(r5)+,y0              ; WF[i]
        move    p:(r5),b                ; WF[i+1]
        sub     y0,b
        tfr     y0,a
        move    b,y1
        mac     x0,y1,a x:(r1)+,y0      ; Wf/16; A
        move    x:(r1)+,b               ; B
        move    a,x0
        mac     y0,x0,b n2,a            ; v; z
        move    n6,r1                   ; the walk goes on past both sides
        neg     b       b,y0            ; -v; v, the word
        tst     a
        move    b,x0                    ; -v, the word
        move    y0,b
        tmi     x0,b                    ; z < 0: -v
; ---- o1 = clamp(vp + vf, rail): IC1a's output -----------------------------------
        add     x1,b    x:(r1)+,x0      ; the rail
        cmp     x0,b    x:(r1)+,y1      ; its negative
        tgt     x0,b
        cmp     y1,b    x:(r2)+,x0      ; o1[n-1]
        tlt     y1,b
; ---- TONE: t = b0 o1 + b1 o1[n-1] + b2 o1[n-2] - a1 t[n-1] - a2 t[n-2] -----------
        move    x:(r1)+,y1              ; b1
        mpy     x0,y1,a x:(r1)+,y1      ; b0
        move    b,x1                    ; o1
        mac     y1,x1,a x:(r2)+,y0      ; o1[n-2]
        move    x1,x:(r3)+
        move    x0,x:(r3)+
        move    x:(r1)+,y1              ; b2
        mac     y1,y0,a x:(r1)+,y1      ; -a1
        move    x:(r2)+,x0              ; t[n-1]
        mac     x0,y1,a x:(r1)+,y1      ; -a2
        move    x:(r2)+,y0              ; t[n-2]
        mac     y1,y0,a x:(r1)+,y1      ; l
        asl     a                       ; t (the coefficients are /2)
; ---- R9 || C6: o2 = l (t + t[n-1]) + p o2[n-1], then the rail -------------------
        mpy     x0,y1,b x:(r1)+,y0      ; p
        move    a,x1                    ; t, limited
        mac     y1,x1,b x:(r2)+,y1      ; o2[n-1]
        mac     y1,y0,b x1,x:(r3)+      ; o2
        move    x0,x:(r3)+
        move    x:(r1)+,x0              ; the rail
        cmp     x0,b    b,x:(r3)+       ; o2, before the rail
        move    x:(r1)+,y1              ; its negative
        tgt     x0,b
        cmp     y1,b    x:(r2)+,a       ; S, high word (a0 cleared)
        tlt     y1,b
; ---- HP 10.8 Hz, the output DC blocker, with a 48-bit state ----------------
        move    x:(r2)+,a0              ; S, low word
        move    b,x1                    ; o2, clamped
        move    a1,x0
        move    x:(r1)+,y1              ; 1 - p
        mac     -x0,y1,a x:(r1)+,y1     ; c/2
        mac     y1,x1,a x:(r2)+,x0      ; o2[n-1]
        mac     -x0,y1,a x:(r1)+,y1     ; S'; LEVEL
        move    a,x0                    ; o3/2, rounded
; ---- LEVEL --------------------------------------------------------------------------
        mpy     x0,y1,b a1,x:(r3)+
        asl     #$4,b,b
        move    a0,x:(r3)+
        move    x1,x:(r3)+
        move    b,y0                    ; wet, limited to full scale
        rts

; ===========================================================================
; MODES 2 AND 3: THE RAT -- per block
; ===========================================================================
dtx_rat:
; ---- v8: the knobs as last decoded ($24 LEVL $25 TONE $26 DRIV, $27 = 1 when
; valid; the init and every switch clear it): the same three words, the same
; decode -- skip it. The words compared whole, LFO fractions included.
        move    x:(r7+$27),a
        tst     a
        beq     rat_new
        move    x:(r6+$0),a
        move    x:(r7+$24),x0
        cmp     x0,a
        bne     rat_dec
        move    x:(r6+$1),a
        move    x:(r7+$25),x0
        cmp     x0,a
        bne     rat_dec
        move    x:(r6+$2),a
        move    x:(r7+$26),x0
        cmp     x0,a
        beq     dtx_rgo
rat_new:                                ; the pedal just switched on: the walk's constants
        move    #>$0021c2,x0
        move    x0,x:(r7+$01)
        move    #>$7fef1f,x0
        move    x0,x:(r7+$02)
        move    #>$6cd7f2,x0
        move    x0,x:(r7+$08)
        move    #>$93280e,x0
        move    x0,x:(r7+$09)
        move    #>$700000,x0
        move    x0,x:(r7+$0a)
        move    #>$900000,x0
        move    x0,x:(r7+$0b)
        move    #>$71fb0e,x0
        move    x0,x:(r7+$0d)
        move    #>$194bf7,x0
        move    x0,x:(r7+$0e)
        move    #>$011919,x0
        move    x0,x:(r7+$0f)
        move    #>$008000,x0
        move    x0,x:(r7+$16)
        move    #>$3fffff,x0
        move    x0,x:(r7+$17)
        move    #>$013b6d,x0
        move    x0,x:(r7+$1d)
        move    #>$0021c2,x0
        move    x0,x:(r7+$1e)
        move    #>$7fef1f,x0
        move    x0,x:(r7+$1f)
        move    #>$00076e,x0
        move    x0,x:(r7+$20)
        move    #>$3ffe25,x0
        move    x0,x:(r7+$21)
rat_dec:
        move    x:(r6+$0),x0
        move    x0,x:(r7+$24)
        move    x:(r6+$1),x0
        move    x0,x:(r7+$25)
        move    x:(r6+$2),x0
        move    x0,x:(r7+$26)
        move    #>$000001,x0
        move    x0,x:(r7+$27)
; ---- the pedal's six words, MK + 6 (MODE - 1): KX 8N CK KK NK0 MAKEUP --------
        move    x:(r7+$3b),a
        move    #$03,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        move    #>$0001f7,a
        move    #>$0001fd,x0
        teq     x0,a                    ; TURBO: the LEDs' words
        move    a1,n5
        move    r4,r5
        move    (r5)+n5
        move    p:(r5)+,y0
        move    y0,x:(r7+$13)           ; KX = 1/(32 N)
        move    p:(r5)+,y0
        move    y0,x:(r7+$18)           ; 8N
        move    p:(r5)+,y0
        move    y0,x:(r7+$2a)           ; (ln k0 + 12)/256, parked
        move    p:(r5)+,y0
        move    y0,x:(r7+$2b)           ; k0/256, parked
        move    p:(r5)+,y0
        move    y0,x:(r7+$19)           ; Is R6'/8 (x rho below: N k/8)
        move    p:(r5)+,y0
        move    y0,x:(r7+$22)           ; the make-up (x LEVEL below)
; ---- DISTORTION: Rd = 100k x A(x); P = 1 + Rd Gg, q = 1/P ----------------------
        move    x:(r6+$2),a
        bsr     dtx_knob                ; x
        move    #>$000153,b
        bsr     dtx_tab                 ; the A taper
        move    a,x0
        move    #>$4179c2,y1
        mpy     x0,y1,a
        add     #>$000800,a             ; P/4096
        move    a,x0
        move    x0,x:(r7+$28)           ; P/4096, parked
        move    #>$000400,a             ; 1/8192
        bsr     dtx_div                 ; q/2
        move    y1,x:(r7+$0c)
        move    x:(r7+$0c),a
        asl     #$1,a,a
        move    a,x:(r7+$0c)            ; q (limited: 1 at DISTORTION 0)
        move    #>$7fffff,a
        move    x:(r7+$0c),x0
        sub     x0,a
        move    a,x0                    ; 1 - q
        move    #>$75233a,y1
        mpy     x0,y1,a
        move    a,x:(r7+$05)            ; c5 = (1 - q) LAM
        move    #>$0adcc6,y1
        mpy     x0,y1,a
        move    a,x:(r7+$06)            ; c6 = (1 - q)(1 - LAM)
; ---- the integrator: theta = max(1/2, 1/1.3 - P/W), r = P/(P + theta W) -------
        move    x:(r7+$28),x0
        move    #>$23ef98,y1
        mpy     x0,y1,b
        asl     #$7,b,b                 ; P/W
        move    #>$627627,a
        sub     b,a
        move    #$40,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        tlt     x0,a                    ; theta
        move    a,x0
        move    x0,x:(r7+$29)           ; theta, parked
        move    #>$038fd8,y1
        mpy     x0,y1,a                 ; theta W/4096
        move    x:(r7+$28),x0
        add     x0,a                    ; (P + theta W)/4096
        move    a,x0                    ; the divisor
        move    x:(r7+$28),a            ; the dividend, P/4096
        bsr     dtx_div                 ; r
        move    y1,x:(r7+$03)           ; r, for now
        move    x:(r7+$29),x0           ; theta
        move    x:(r7+$03),a
        mac     -x0,y1,a
        move    a,x:(r7+$04)            ; (1 - theta) r
        move    #>$71fb0e,y1
        mpy     x0,y1,a                 ; theta W/128
        move    a,x0
        move    x:(r7+$03),y1
        mpy     x0,y1,a
        move    a,x:(r7+$07)            ; theta W r/128
        move    x:(r7+$03),a
        sub     #>$400000,a
        sub     #>$400000,a
        move    a,x:(r7+$03)            ; r - 1
; ---- FILTER: Rt' = R7 + 100k x A(1 - x); aD = 1/(1 + Rt' G8x) ------------------
        move    x:(r6+$1),a
        bsr     dtx_knob                ; x
        move    #>$7fffff,a
        sub     x0,a                    ; 1 - x: right is bright
        move    a,x0
        move    #>$000153,b
        bsr     dtx_tab
        move    a,x:(r7+$28)            ; the taper, parked
        move    x:(r7+$28),x0
        move    #>$3a6972,y1
        mpy     x0,y1,a
        add     #>$02e04d,a              ; (1 + Rt' G8x)/64
        move    a,x0
        move    #$02,a                   ; 1/64 (short immediate: bits 23-16)
        bsr     dtx_div
        move    y1,x:(r7+$1a)           ; aD
        move    x:(r7+$28),x0
        move    #>$0ccb1d,y1
        mpy     x0,y1,a
        add     #>$003120,a              ; Rt'/R89
        move    a,x0
        move    x:(r7+$1a),y1
        mpy     x0,y1,a
        move    a,x:(r7+$1b)            ; a9
        move    x:(r7+$28),x0
        move    #>$3a3646,y1
        mpy     x0,y1,a
        add     #>$00df89,a              ; Rt'/(64 Rc8)
        move    a,x0
        move    x:(r7+$1a),y1
        mpy     x0,y1,a
        asl     #$6,a,a
        move    a,x:(r7+$1c)            ; a8
; ---- rho = Rp/R6' = 1/(1 + R6' G8x aD) -----------------------------------------
        move    x:(r7+$1a),x0
        move    #>$12bca5,y1
        mpy     x0,y1,a
        add     #>$400000,a
        move    a,x0
        move    #$40,a                   ; (short immediate: bits 23-16)
        bsr     dtx_div
        move    y1,x:(r7+$10)           ; rho
        move    x:(r7+$1a),x0
        mpy     x0,y1,a                 ; rho aD
        move    a,x0
        move    #>$255876,y1
        mpy     x0,y1,a
        move    a,x:(r7+$11)            ; rho aD R6'/Rc8
        move    #>$0020d5,y1
        mpy     x0,y1,a
        move    a,x:(r7+$12)            ; rho aD R6'/R89
        move    x:(r7+$10),x0
        move    x:(r7+$19),y1
        mpy     x0,y1,a
        move    a,x:(r7+$19)            ; N k/8 = Is Rp/8
; ---- C/2 = (ln k + k + 12)/256, k = k0 rho, 48 bits ----------------------------
        move    x:(r7+$10),a
        bsr     dtx_ln                  ; ln(rho)/16
        move    a,x1
        move    x1,a                    ; a clean load
        asr     #$4,a,a                 ; ln(rho)/256
        move    x:(r7+$2a),x0
        add     x0,a                    ; + (ln k0 + 12)/256
        move    x:(r7+$10),x0
        move    x:(r7+$2b),y1
        mac     x0,y1,a                 ; + k0 rho/256
        move    a1,x:(r7+$14)
        move    a0,x:(r7+$15)
; ---- LEVEL: linear, x the pedal's make-up ---------------------------------------
        move    x:(r6+$0),a
        bsr     dtx_knob
        move    x:(r7+$22),y1
        mpy     x0,y1,a
        move    a,x:(r7+$22)            ; the output gain
; ---- the loop's pointers -------------------------------------------------------
dtx_rgo:
        move    x:(r7+$31),x0
        move    x0,x:(r7+$23)           ; MIX, the walk's last word
        move    #>$ffffff,m1            ; r1 r2 r3 walk linear
        move    #>$ffffff,m2
        move    r7,r3
        move    #>$000040,n3
        move    #>$000206,n4            ; the loop's OM lookup: OM + 7 x 16, plus the 16 a signed 2m takes off
        move    (r3)+n3
        move    (r4)+n4
        move    #$2,n2
        move    r3,n1                   ; the state's first word, for each sample's rewind
        move    x:(r7+$30),a
        tst     a
        bne     dtx_rwet
        move    x:(r7+$2f),a
        tst     a
        bne     dtx_rcalm
; ===========================================================================
; THE RAT SAMPLE LOOPS: the fade (d moving), calm (d = 0), settled (wet alone)
; ===========================================================================
        do      n7,>dtx_rend
        bsr     dtx_rstage
        bsr     dtx_out                 ; the MODE fade, MIX, both channels
        nop                             ; LA: never a bsr (the chip decides the loop-back at LA;
                                        ; a call there ran one junk block now and then on the unit)
dtx_rend:
        move    #>$ffffff,m3
        rts
dtx_rcalm:
        do      n7,>dtx_rcend
        bsr     dtx_rstage
        move    x:(r1)+,y1              ; MIX x (1 + d) with d = 0 is MIX
        move    x:(r0)+,x0              ; dry L
        tfr     y0,a    x:(r0)-,x1      ; dry R
        tfr     y0,b
        sub     x0,a
        sub     x1,b
        asr     a                       ; (wet - dry)/2, L
        asr     b                       ; R
        move    a,y0
        mpy     y1,y0,a b,y0
        mpy     y1,y0,b
        asl     a
        asl     b
        add     x0,a
        add     x1,b
        move    a,x:(r0)+
        move    b,x:(r0)+
dtx_rcend:
        move    #>$ffffff,m3
        rts
dtx_rwet:
        do      n7,>dtx_rwend
        bsr     dtx_rstage
        move    y0,x:(r0)+
        move    y0,x:(r0)+
dtx_rwend:
        move    #>$ffffff,m3
        rts

; ---------------------------------------------------------------------------
; dtx_rstage -- one sample of the RAT up to the wet in y0: the input, its HP,
; the LM308 stage and the clipper node, the output HP, LEVEL. Straight-line.
; r1 walks the coefficients $00..$22 in the order they are used (left on MIX,
; $23), r2 reads the state $40..$50 and r3 writes it one word behind; all three
; are rewound here. Uses a b x0 x1 y0 y1 r1 r2 r3 r5 n3 n5 n6; reads r0, n1 (the
; state's base), n2 = 2, r4 (OM's middle) and r7.
; ---------------------------------------------------------------------------
dtx_rstage:
        move    r7,r1
        move    n1,r2
        move    n1,r3
        move    x:(r0)+,a
        move    x:(r0)-,x0
; ---- mono in, IN; HP 7.2 Hz (C1, R2): S' = S - (1-p) hi(S) + c (vin - vin1) ------
        add     x0,a    x:(r1)+,y1      ; Gi
        asr     a       x:(r2)+,b       ; (L + R)/2; S, high word (b0 cleared)
        move    x:(r2)+,b0              ; S, low word
        move    a,x0
        mpy     x0,y1,a x:(r1)+,y1      ; vin; 1 - p
        move    b1,y0                   ; hi(S)
        mac     -y1,y0,b x:(r1)+,y0     ; c
        move    a,x1                    ; vin
        mac     x1,y0,b x:(r2)+,x0      ; vin[n-1]
        mac     -y0,x0,b x:(r1)+,y1     ; S'; r - 1
; ---- (r - 1) vo1 + (1 - th) r d1; c0 = c5 vh5 + c6 vh6 (v- = q vo + c0) ----------
        move    x:(r2)+,x0              ; vo1
        mpy     x0,y1,a b1,x:(r3)+
        move    x:(r1)+,y1              ; (1 - th) r
        move    x:(r2)+,x0              ; d1
        mac     x0,y1,a b0,x:(r3)+
        move    b,y0                    ; vp = z, kept in y0 through the op-amp
        move    x1,x:(r3)+              ; r3 is at vo
        move    x:(r1)+,y1              ; c5
        move    x:(r2)+n2,x0            ; vh5
        mpy     x0,y1,b x:(r1)+,y1      ; c6
        move    x:(r2)-n2,x0            ; vh6
        mac     x0,y1,b x:(r1)+,y1      ; th W r/128
        move    b1,x1                   ; c0 (|c0| < 1)
; ---- vo - vo1 = the two terms + th W r (z - c0) ---------------------------------
        move    y0,b
        sub     x1,b
        asr     b                       ; (z - c0)/2
        move    b,x0
        mpy     x0,y1,b
        asl     #$8,b,b
        add     a,b                     ; the step
; ---- the slew: the step within +-SRT; then the rails -------------------------------
        asr     b       x:(r1)+,x0      ; the step at volts/8 (SRT/4 is past a word at 1x); SRT/8
        cmp     x0,b    x:(r1)+,y1      ; -SRT/8
        tgt     x0,b
        cmp     y1,b    x:(r3),x0       ; vo1
        tlt     y1,b
        asl     b       x:(r1)+,y1      ; back to volts/4; VSAT
        add     x0,b    x:(r1)+,x0      ; vo1 + the step; -VSAT
        cmp     y1,b
        tgt     y1,b
        cmp     x0,b    x:(r1)+,y1      ; q
        tlt     x0,b
        move    b,x0                    ; vo
; ---- v- = q vo + c0;  d1 = W (z - v-) (a word: within +-4 V) ----------------------
        mpy     x0,y1,a x0,x:(r3)+
        add     x1,a    x:(r1)+,y1      ; W/128
        move    x0,n6                   ; vo, for the clipper
        move    a,x1                    ; v-
        tfr     y0,a    x:(r2)+,b       ; vh5, high word
        sub     x1,a    x:(r2)+,b0
        asr     a       b1,y0           ; vh5
        move    a,x0
        mpy     x0,y1,a x:(r1)+,y1      ; K5
        asl     #$8,a,a                 ; W (z - v-)
        tfr     x1,a    a,x:(r3)+       ; d1
; ---- C5, C6: vh += K (v- - vh), 48 bits -------------------------------------------
        sub     y0,a    x:(r1)+,y0      ; K6
        move    a,x0
        mac     x0,y1,b x:(r2)+,a       ; vh6, high word
        move    x:(r2)+,a0
        move    b1,x:(r3)+
        tfr     x1,b    b0,x:(r3)+
        move    a1,x0
        sub     x0,b    x:(r1)+,y1      ; rho
        move    b,x0
        mac     y0,x0,a n6,b            ; vo
; ---- the clipper node (volts/8): u = rho vs + s8 vh8 + s9 vh9 ---------------------
        asr     b       x:(r2)+n2,x0    ; vh7: C7
        sub     x0,b    a1,x:(r3)+
        move    a0,x:(r3)+
        move    b,x0                    ; vs
        mpy     x0,y1,a x:(r1)+,y1      ; s8
        move    x:(r2)+,x1              ; vh8
        mac     y1,x1,a x:(r1)+,y1      ; s9
        move    x:(r2),y0               ; vh9
        mac     y1,y0,a x:(r1)+,y1      ; u; KX
; ---- the diode law: X/2 = |u| KX + C/2 = (U + 12)/256, U clamped to -11 .. 116 ---
        move    x0,n6                   ; vs, to the C7 update
        move    a,n3                    ; u, for the sign at the end
        abs     a       x:(r1)+,b       ; C/2, high word (b0 cleared)
        move    x:(r1)+,b0
        move    a,x0                    ; |u|
        mac     x0,y1,b x:(r1)+,y0      ; $008000
        cmp     y0,b    x:(r1)+,y1      ; $3fffff
        tlt     y0,b
        cmp     y1,b    r4,r5
        tgt     y1,b
        clb     b,a
        normf   a1,b                    ; m in [0.5, 1)
        asl     b                       ; 2m: bit 23 set, so the reload below is negative (16 less: OMP16 adds it)
        asl     #$4,a,a                 ; the octave (-7..-1) x 16
        move    b1,x0
        move    x0,b
        asr     #$13,b,b                ; b1 = seg - 16, b0 = the fraction x 2
        add     b,a     b0,x0           ; a1 = the point (a0 was 0: no carry)
        move    a1,n5
        move    x0,b
        lsr     b       x:(r1)+,x1      ; 8N
        move    (r5)+n5
        move    b1,x0                   ; frac
        move    p:(r5)+,y0              ; OM[i]
        move    p:(r5),b                ; OM[i+1]
        sub     y0,b
        tfr     y0,a
        move    b,y1
        mac     x0,y1,a x:(r1)+,b       ; omega/128; N k/8
        move    a,x0
        mac     -x1,x0,b
        mac     -x1,x0,b                ; D = N k/8 - 2 (8N omega)
        move    n3,a                    ; u
        move    b,y0                    ; D
        neg     b                       ; -D
        tst     a       x:(r1)+,y1      ; aD
        tpl     y0,b                    ; sgn(u) D
        add     a,b     x:(r2)-,y0      ; v = u + sgn(u) D; vh9
; ---- vX = aD v + a9 vh9 + a8 vh8; C8: vh8 = 2 vX - vh8 -----------------------------
        move    x:(r2)+,x1              ; vh8
        move    b,x0                    ; v
        mpy     x0,y1,a x:(r1)+,y1      ; a9
        mac     y1,y0,a x:(r1)+,y1      ; a8
        mac     y1,x1,a n6,b            ; vX; vs
; ---- C7: vh7 += K7 (vs - v), 48 bits ------------------------------------------------
        sub     x0,b    x:(r1)+,y1      ; 2 K7
        asr     b       a,x0            ; (vs - v)/2; vX
        asl     a
        sub     x1,a    b,x1            ; vh8
        move    x:(r3)+,b               ; vh7, high word (r3 is still on it)
        move    x:(r3)-,b0
        mac     y1,x1,b x:(r1)+,y1      ; K9
        move    b1,x:(r3)+
        move    b0,x:(r3)+
; ---- C9 into R8: g = GR8 (vX - vh9); vh9 += K9 (vX - vh9) -------------------------
        tfr     x0,b    a,x:(r3)+
        sub     y0,b    x:(r2)+,a       ; vh9, high word
        move    x:(r2)+,a0
        move    b,x0                    ; vX - vh9
        mac     x0,y1,a x:(r1)+,y1      ; GR8
        mpy     x0,y1,b x:(r1)+,y1      ; g (volts/8); 1 - p
        move    a1,x:(r3)+
        move    a0,x:(r3)+
; ---- HP 1.6 Hz (C10 into VOLUME), 48-bit state: S = o/2 + 1/2 LSB ----------------
        move    x:(r2)+,a       b,y0    ; S, high word (a0 cleared); g
        move    x:(r2)+,a0
        move    a1,x0
        mac     -x0,y1,a x:(r1)+,x1     ; c/2
        mac     x1,y0,a x:(r2)+,x0      ; g[n-1]
        mac     -x1,x0,a x:(r1)+,y1     ; S'; LEVEL
        move    a,x0                    ; o/2 (volts/8), rounded
; ---- LEVEL: o (volts) x LEVEL x make-up ---------------------------------------
        mpy     x0,y1,b a1,x:(r3)+
        asl     #$4,b,b
        move    a0,x:(r3)+
        move    y0,x:(r3)+
        move    b,y0                    ; wet, limited to full scale
        rts

; ---------------------------------------------------------------------------
; dtx_out -- the MODE fade, then MIX: wet in y0, the frame at x:(r0), r0 on
; past it. MIX x (1 + d) (d = 0: MIX exactly), d one step on within [-1, 0].
; Uses a b x0 y1.
; ---------------------------------------------------------------------------
; v9: branch-free (cycle_count prices a bsr callee as inlined, label..rts, straight-line).
dtx_out:
        move    x:(r7+$31),y1           ; MIX
        move    x:(r7+$3d),x0           ; d
        move    y1,a
        mac     x0,y1,a                 ; MIX + d MIX
        move    a,y1                    ; MIX x (1 + d)
        move    x:(r7+$3d),a
        move    x:(r7+$3e),x0
        add     x0,a                    ; d + step
        move    #0,x0
        cmp     x0,a
        tgt     x0,a                    ; not above 0
        move    #$80,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        tlt     x0,a                    ; not below -1
        move    a,x:(r7+$3d)
        move    x:(r0),b                ; dry L
        move    y0,a
        sub     b,a
        asr     #$1,a,a                 ; (wet - dry)/2
        move    a,x0
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    x:(r7+$30),b            ; v8's settled block (d = 0, the pedal on, MIX 127):
        tst     b                       ; the wet alone, as v8's early return wrote it
        tne     y0,a                    ; (d's update above leaves 0 at 0 there)
        move    a,x:(r0)+
        move    x:(r0),b                ; dry R
        move    y0,a
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    x:(r7+$30),b
        tst     b
        tne     y0,a
        move    a,x:(r0)+
        rts

; ---------------------------------------------------------------------------
; dtx_knob -- a page-1 knob word in a -> x0 = knob x 128/127, limited below
; 1.0. Uses a x0 y1.
; ---------------------------------------------------------------------------
dtx_knob:
        and     #>$7fffff,a
        move    a,x0
        move    #>$010204,y1
        mac     x0,y1,a
        move    a,x0
        rts

; ---------------------------------------------------------------------------
; dtx_tab -- a 33-point P table at offset b, interpolated at x0 (0..1): a.
; (EXP for IN, TAPER for the pots.) Uses a b x0 x1 y0 y1 r5 n5.
; ---------------------------------------------------------------------------
dtx_tab:
        move    x0,a                    ; a clean load
        move    a1,x1
        asr     #$12,a,a                ; idx = bits 22..18
        add     b,a
        move    a1,n5
        move    x1,a
        and     #>$3ffff,a
        asl     #$5,a,a                 ; frac
        move    r4,r5
        move    (r5)+n5
        move    a,x0
        move    p:(r5)+,y0
        move    p:(r5),b
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        rts

; ---------------------------------------------------------------------------
; dtx_ln -- ln(m)/16 for m in [0.5, 1) in a (a clean load or a normf), from
; the LN table, interpolated. Uses a b x0 x1 y0 y1 r5 n5.
; ---------------------------------------------------------------------------
dtx_ln:
        sub     #>$400000,a
        asl     #$1,a,a                 ; u = 2 (m - 1/2)
        move    a1,x1
        asr     #$11,a,a                ; idx = bits 22..17
        add     #>$0000f1,a
        move    a1,n5
        move    x1,a
        and     #>$1ffff,a
        asl     #$6,a,a                 ; frac
        move    r4,r5
        move    (r5)+n5
        move    a,x0
        move    p:(r5)+,y0              ; LN[i]
        move    p:(r5),b                ; LN[i+1]
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a                    ; ln(m)/16
        rts

; ---------------------------------------------------------------------------
; dtx_div -- y1 = a1/x0 for 0 <= a1 < x0 (a0 clean), 24 quotient bits (the
; SD-1's TONE division).
; ---------------------------------------------------------------------------
dtx_div:
        andi    #$fe,ccr
        do      #$18,>dxdivlp           ; do, not rep
        div     x0,a
dxdivlp:
        move    a0,y1
        rts
