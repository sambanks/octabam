; ---------------------------------------------------------------------------
; MODULATION -- a modulation pedal: JUNO, DIM, FLNG, COMB, PHSR, each a
; transcription of the source modules/modulation/modulation_ref.py names
; (modules/modulation/README.md "Sources"), proven against that float reference. Three sample
; loops, one chosen per block: LINE (JUNO, DIM and FLNG differ in five
; per-block mix weights bl bd ff kc kb, and in which of the fixed taps and
; the highpass and lift they run), PHSR, COMB. Insert contract
; (frames in place, knobs from r6, state in the r7 block). FX1 only: init reads the allocator base
; (X:0x213 -> this instance's entry, valid at init and nowhere else); a base
; >= 0x4000 is an FX2 slot and proc runs the dry path, which writes nothing
; to Y. Two 1,024-word lines (L, R) out of the FX1 slot's 3,072, each a
; modulo-1024 ring in the loops (m5 = $3ff). MIX 0 is an exact passthrough;
; a change of MODE clears the walk, $23..$3f ($20, $21, $41 and the lines
; persist).
;
; The r7 block:
;   $00..$0b   per block: MIX, LFO inc, DLY centre, DPTH, FDBK, TONE c, WDTH,
;              then $07 unused (bl is an immediate), bd ff kc kb (the LINE
;              weights)
;   $0d        the FX2 flag (init); $0e the line base (init); $0f the P
;              table base
;   $10..$1e   PHSR per block: u, bm run/dbm/bf run/dbf L ($11..$14) and R
;              ($15..$18), fb $1a, w2 w4 w6 w8 $1b..$1e;
;              COMB per block: gain $1a, h0 $1b, h1 $1c, polarity $1d,
;              period $1e
;   $20        the line write phase (persistent)
;   $21        the LFO phase (persistent)
;   $22        MIX's run value between blocks (26 Sep 2026)
;   $23..$3f   the per-sample walk on r3, cleared on a MODE change: LINE
;              $23..$2d, PHSR $25..$3f (y previous L/R at $23/$24, the ramps'
;              block copies at $25/$26 and $33/$34), COMB $23..$2b
;   $40        the last block's MODE select word (the dispatch reads it)
;   $41        the LOFI hold counter (persistent)
;   $42        the LOFI hold length; $45 its mask; $46 the TONE knob word
;   $43        1 once the run values started at their targets (0 at init and
;              on a MODE change; mo_rset)
;   $44        the stop kill's clear: the blocks left of it (0 none; 8 a start)
;   $48..$60   the block's constant stream on r4/r1: LINE 25 words, PHSR 19,
;              COMB 17 (each loop's header lists the order); each ends in
;              MIX's run value and step, then the mode's other steps
;   free       $07, $0c, $19, $1f, $47, $61..$83
; init zeroes $11..$46 and, on FX1, the lines.
; ---------------------------------------------------------------------------

init:
; ---- the allocator base, and the FX1/FX2 decision ------------------------
        move    x:>$213,r4
        move    #>$ffffff,m4
        move    x:(r4),x0
        move    x0,x:(r7+$0e)           ; the line base
; sub/tst rather than cmp: the cmp-encodes-as-max family (AGENTS.md).
        move    x0,a
        move    #>$4000,x0
        sub     x0,a                    ; base - 0x4000
        clr     b                       ; b = 0 BEFORE the tst (the flag trap)
        move    #>$1,x0
        tst     a
        tpl     x0,b                    ; base >= 0x4000: an FX2 slot
        move    b,x:(r7+$0d)
        tst     b
        bne     monoclr                 ; FX2: never touch the buffer at all
; ---- clear both lines, once, at instantiation ----------------------------
        move    x:(r7+$0e),r5
        move    #>$ffffff,m5
        clr    a
        do      #2048,>moclrz
        move    a,y:(r5)+
moclrz:
        nop
monoclr:
; ---- every persistent slot to zero (verify_dirty_state) -------------------
        clr     a
        move    r7,r5
        move    #>$ffffff,m5
        move    #$11,n5
        move    (r5)+n5                 ; $11 .. $46
        do      #54,>moiclz
        move    a,x:(r5)+
moiclz:
        nop
        rts

; ===========================================================================
proc:
; ===========================================================================
; PER-BLOCK KNOB DECODE
; ===========================================================================
        move    #>$ffffff,m5
; MIX (page-1 slot 5, bottom right on every effect); 127 = 1.0, the wet
; outright (the through-zero null is exact)
        move    x:(r6+$5),a
        move    #$7f,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a                    ; k - 127
        move    #>$7fffff,x0
        tge     x0,a
        move    a,x:(r7+$00)
; LFO increment: RATE^2 * $780 + $10 per sample (~0.08 .. 10 Hz)
        move    x:(r6+$0),x0
        move    x:(r6+$0),y1
        mpy     x0,y1,a
        move    a,x0
        move    #>$780,y1
        mpy     x0,y1,a
        add     #$10,a                   ; (6-bit immediate)
        move    a,x:(r7+$01)
; WDTH (page-2 slot 8, $d's knob field, bits 16-23) -> the right channel's
; LFO phase offset, 0 .. half a cycle
        move    x:(r6+$d),a             ; a knob word: bit 23 clear, so a2 = 0
        and     #>$7f0000,a             ; ... and stays 0 through the and
        asr     #$1,a,a
        move    a,x:(r7+$06)
; TONE (page-2 slot 7, $c's companion field, bits 8-15) -> the one-pole
; coefficient 0.25 + 0.75 * k/128; 127 = 1.0, an exact bypass (the
; flanger's through-zero null needs the blend and the wet alike). The knob
; word is parked in $46 (COMB's FIR reads it below).
; TONE GLIDES (26 Sep 2026): the parked word moves 1/128 of the way to
; the knob per block and snaps to it when the step rounds to nothing
; (mo_glide), so c and COMB's FIR glide with it
; (tools/verify/verify_knob_clicks.py); the first block after init ($43 =
; 0) starts it at the knob.
        move    x:(r7+$43),b            ; 0 until the first block is done
        move    x:(r6+$c),a
        and     #>$7f00,a
        asl     #$8,a,a
        move    a1,y1                   ; TONE << 16, the knob
        move    r7,r5                   ; ($46 is past lua's +-63 displacement:
        move    #$46,n5                 ; the assembler wraps it, AGENTS.md)
        move    (r5)+n5
        bsr     mo_glide                ; TONE << 16, glided (in a and $46)
        move    a,x0
        move    #$60,y1                 ; 0.75 (short immediate: bits 23-16)
        mpy     x0,y1,a
        add     #>$200000,a             ; + 0.25
        move    x0,b                    ; the glided word, as $46 holds it
        move    #$7f,x0                  ; (short immediate: bits 23-16)
        cmp     x0,b                    ; k - 127
        move    #>$7fffff,x0
        tge     x0,a                    ; k >= 127: open
        move    a,x:(r7+$05)
; FDBK (page-1 slot 3) -> bipolar, (k - 64)/64: -1 .. +0.984, glided as
; TONE is, 1/128 per block ($04 is the glide)
        move    x:(r6+$3),a
        sub     #>$400000,a             ; k/128 - 0.5
        asl     #$1,a,a
        move    a,y1
        move    x:(r7+$43),b
        lua     (r7+$4),r5
        bsr     mo_glide
; DLY (page-1 slot 2) -> the centre delay in Q11.12 samples, 8 .. 1,000
        move    x:(r6+$2),a
        and     #>$7f0000,a
        move    a1,x0                   ; (a knob word, non-negative)
; $3e0000 IS 992*4096, so the product already lands in Q11.12 (no shift)
        move    #$3e,y1                 ; 992 samples, pre-scaled to Q11.12
        mpy     x0,y1,a
        add     #>$8000,a               ; + 8 samples of floor
        move    #>$3e8000,x0            ; 1,000 samples
        cmp     x0,a
        tgt     x0,a
        move    a,x:(r7+$02)
; DPTH -> the sweep depth in Q11.12 samples, clamped so the read stays inside
; the line: <= centre - 8 and <= 1,015 - centre
        move    a,b
        move    #>$8000,x0
        sub     x0,b                    ; centre - 8
        move    b,x1
        move    #>$3f7000,b             ; 1,015 samples
        sub     a,b                     ; 1,015 - centre
        move    x:(r6+$1),x0
        move    #$1e,y1                 ; 480 samples, pre-scaled to Q11.12
        mpy     x0,y1,a
        cmp     x1,a
        tgt     x1,a                    ; depth <= centre - 8
        move    b,x1
        cmp     x1,a                    ; nothing between: the flag trap
        tgt     x1,a                    ; depth <= 1,015 - centre
        move    a,x:(r7+$03)
; the P table base (rewritten by build_bus.py; the literal appears ONCE)
        move    #>$fab1e0,r5
        move    r5,x:(r7+$0f)
; LOFI (page-1 slot 4): the hold length 1 + 64 (k/128)^2
; samples (an integer in $42; 17 at 64, 64 at 127) and the bit mask from the
; 16-word table at P + 132 on k >> 3 ($45); k = 0 is hold 1 and a full
; mask: bit-exact (verify_modulation)
        move    x:(r6+$4),a
        and     #>$7f0000,a
        move    a1,x0
        move    a1,y1
        mpy     x0,y1,a                 ; (k/128)^2, Q23
        asr     #$11,a,a                ; x 64: an integer 0..63
        add     #$1,a                    ; (6-bit immediate)
        move    a1,x:(r7+$42)
        move    x0,a                    ; k again (the mpy left x0 as it was)
        asr     #$13,a,a                ; k >> 3: 0..15
        move    #$84,n5                 ; 4 x 33 words in front of the masks (r5 = P)
        move    (r5)+n5
        move    a1,n5
        move    (r5)+n5
        move    p:(r5),x0
        move    x0,x:(r7+$45)
; ---- MODE (slot 6 select of r6+$c, the knob field) ------------------------
; A change of mode clears the walk $23..$3f: a state that meant something
; else in the last mode is garbage in this one.
        move    x:(r6+$c),a
        and     #>$ff0000,a
        move    x:(r7+$40),x0           ; the last block's select ($40: above
        move    a1,x:(r7+$40)           ; the loops' slots, per block only)
        sub     x0,a                    ; (a2 = 0: both positive)
        beq     mo_msame
        clr     a
        lua     (r7+$23),r5
        do      #29,>mo_mclr
        move    a,x:(r5)+
mo_mclr:
        nop
        move    a,x:(r7+$43)            ; the new mode's run words at their targets
mo_msame:
; ---- the dry path: an FX2 slot, or MIX at zero ---------------------------
        move    x:(r7+$0d),a            ; the FX2 flag from init
        tst     a
        bne     mo_dry
; ---- the stop kill (kill.s) ------------------------------------------------
; STOP, STOP sets MODE's knob field (slot 6, x:(r6+$c) bits 16-23) to 127,
; which the panel never sends (MODE has five values), so the select word in
; $40 reads $7f0000. While it holds the output is dry and the lines are
; cleared, 256 words a block: $44 counts the blocks left of a clear (8 for the
; 2,048 words), and a new clear starts when one ends. A clear running when the
; mark lifts finishes, dry, before the loops run again. The walk is cleared by
; the MODE change into and out of 127 (above).
        move    x:(r7+$40),a
        move    #>$7f0000,x0
        cmp     x0,a
        bne     mokrun
        move    x:(r7+$44),a
        tst     a
        bne     mokrun
        move    #>$8,a
        move    a,x:(r7+$44)
mokrun:
        move    x:(r7+$44),a
        tst     a
        beq     mokdone
        sub     #$1,a                    ; (6-bit immediate)
        move    a,x:(r7+$44)
        asl     #$8,a,a                 ; the block's 256 words (a2 = 0: 0..7)
        move    x:(r7+$0e),x0           ; the lines' base
        add     x0,a
        move    a1,r5                   ; m5 is linear (proc's head)
        clr     a
        do      #256,>mokclr
        move    a,y:(r5)+
mokclr:
        nop
        bra     mo_dry
mokdone:
; MIX RAMPS (26 Sep 2026): the loops mix at a run value stepped once per
; sample 1/1024 of the way to MIX (mo_rset), kept in each stream after its
; last word and in $22 between blocks, so the dry path waits for the run to
; land on 0
        move    x:(r7+$00),a
        move    x:(r7+$22),x0
        or      x0,a                    ; MIX 0 and the run on it
        beq     mo_dry
; ---- the loops' common registers ------------------------------------------
; The block's constant stream at $48 on r4 ($48 is past lua's +-63
; displacement), m1, m3 and m4 linear, n0 = 1 (a frame's R word).
        move    #$1,n0                  ; (short immediate, stock's own form)
        move    r7,r4
        move    #$48,n4
        move    (r4)+n4
        move    #>$ffffff,m4
        move    #>$ffffff,m1
        move    #>$ffffff,m3
; ---- dispatch, once per block, on the select word ($40) -------------------
        move    x:(r7+$40),a
        asr     #$10,a,a                ; the mode (the low 16 bits are 0: a0 = 0)
        cmp     #$1,a                    ; (6-bit immediate)
        beq     mo_bdim
        cmp     #$2,a                    ; (6-bit immediate)
        beq     mo_bflng
        cmp     #$3,a                    ; (6-bit immediate)
        beq     mo_bcomb
        cmp     #$4,a                    ; (6-bit immediate)
        beq     mo_bphsr
; JUNO (and any stored value past 4): bl 0, bd 0, ff 1, kc 0, kb 0 (the loop
; reads bl, kc and kb in FLNG and DIM only: only bd and ff are written here).
; n4 is the LINE loop's arm flag: + FLNG (the fixed taps), - DIM (the
; highpass and the lift), 0 neither.
        clr     a
        move    #>$7fffff,x0
        move    a,x:(r7+$08)
        move    x0,x:(r7+$09)
        move    #$0,n4
        bra     mo_line
mo_bdim:
; DIM: bl 0, bd 1, ff 0.25, kc -1, kb 0.5 (OURS: the SDD-320's amounts are
; unpublished; the highpass and the lift's lowpass are one-poles at 200 Hz),
; all x 0.398: the -8 dB trim that levels it with JUNO at the views
        move    #>$32f52d,x0            ; 0.398
        move    x0,x:(r7+$08)
        move    #>$0cbd4b,x0            ; 0.0995
        move    x0,x:(r7+$09)
        move    #>$cd0ad3,x0            ; -0.398
        move    x0,x:(r7+$0a)
        move    #>$197a96,x0            ; 0.199
        move    x0,x:(r7+$0b)
        move    #>$ffffff,n4            ; the arm flag: -1
        bra     mo_line
mo_bflng:
; FLNG: bl 0.7071, bd 0, ff -0.7071, kc 0, kb 0 (Dattorro Table 6); bl and
; ff x 0.447, the -7 dB trim (the feedback is FDBK's, untrimmed); bl is an
; immediate in the loop
        clr     a
        move    a,x:(r7+$08)
        move    #>$d7923a,x0            ; -0.7071 x 0.447
        move    x0,x:(r7+$09)
        move    #$1,n4                  ; the arm flag: +1
        bra     mo_line

; ===========================================================================
; THE LINE LOOP -- JUNO, DIM, FLNG: two lines, one triangle LFO
;   wet_L = bl*fixed_L + bd*dry_L + ff*LPo(tap_L) + kc*HP(LPo(tap_R)) + kb*LPb(dry_L)
;   line_L <- LPi(dry_L) + fb*tap_L ; R mirrored.
; ===========================================================================
mo_line:
; Pointer-addressed (22 Sep 2026). The block's constants in a stream at $48
; (r4), in the order the sample reads them: the fixed taps' step and delay |
; L's slope and delay | c c' fb hold mask c c' | R's slope and delay |
; c c' fb mask c c' | bd ff (both channels read them) | MIX's run and step |
; the run words of wid and depth ($48..$60). kc and kb are read from the r7
; block where only DIM uses them; bl and the 200 Hz one-poles' c and c' are
; immediates. The states walk from $23 on r3: lpi L, latch L, lpo L, lpi R,
; latch R, lpo R, hp L, lpb L, wet L, hp R, lpb R. r2/r6 = the lines' bases,
; y0 = the write phase, n1 = the LOFI counter, n4 = the arm flag (the
; dispatch's). r6 (the page pointer) is not read past here: the dispatcher
; reloads it.
; The centre is a RUN value moved 1/1024 of the way to this block's DLY per
; sample (26 Sep 2026): the fixed taps' delay, stepped in the loop's head.
; The swept taps' delays are not computed per sample: each block sets a
; straight line from where the last one ended to the delay the LFO, WDTH,
; DPTH and DLY give n7 samples on (mo_knot), and the loop adds the slope. wid
; and depth glide per block (mo_glide).
        lua     (r4+$1),r1
        move    r4,r3
        move    x:(r7+$02),y1
        bsr     mo_rset                 ; centre: step, then delay
        lua     (r4+$4),r1              ; L's slope and delay are set below
; every one-pole is s' = c x + c' s with c' = 1 - c (27 Sep 2026: two
; products, no halving; c' streamed after each c; the pair sums to
; 1 - 2^-23, a bias under 1 LSB per sample). Each word is loaded once: c in
; y0, c' in x1, fb in y1, the mask in x0 (none is read again before the knots)
        move    x:(r7+$05),y0
        move    #>$7fffff,a
        sub     y0,a
        move    a,x1                    ; c'
        move    y0,x:(r1)+              ; c (lpi L)
        move    x1,x:(r1)+
        move    x:(r7+$04),y1
        move    y1,x:(r1)+              ; fb
        move    x:(r7+$42),a
        move    a,x:(r1)+               ; hold
        move    x:(r7+$45),x0
        move    x0,x:(r1)+              ; mask
        move    y0,x:(r1)+              ; c (lpo L)
        move    x1,x:(r1)+
        lua     (r1+$2),r1              ; R's slope and delay
        move    y0,x:(r1)+              ; c (lpi R)
        move    x1,x:(r1)+
        move    y1,x:(r1)+              ; fb
        move    x0,x:(r1)+              ; mask
        move    y0,x:(r1)+              ; c (lpo R)
        move    x1,x:(r1)+
        move    x:(r7+$08),x0
        move    x0,x:(r1)+              ; bd
        move    x:(r7+$09),x0
        move    x0,x:(r1)+              ; ff
        bsr     mo_mset                 ; MIX's run and step
; ---- the block's knots ---------------------------------------------------
; The LFO's phase moves n7 inc (n7 is 16 on the unit, 15 in the gates), and
; the swept delays walk to what they are there, n7 samples on.
        move    x:(r7+$01),a            ; inc
        asl     #$8,a,a
        move    a,x0                    ; inc << 8
        move    n7,a
        asl     #$f,a,a
        move    a,y1                    ; n7 << 15
        mpy     x0,y1,a                 ; inc * n7, an integer in a1
        move    x:(r7+$21),b
        add     b,a
        and     #>$7fffff,a
        move    a1,x:(r7+$21)           ; the phase n7 on
        lua     (r4+$17),r5             ; the run words: wid, depth glide per block
        move    x:(r7+$43),b
        move    x:(r7+$06),y1
        bsr     mo_glide                ; wid
        move    (r5)+
        move    x:(r7+$03),y1
        bsr     mo_glide                ; depth
        move    a,y1
        move    x:(r4+$17),x1
        move    x:(r4+$1),y0            ; the centre
        move    x:(r7+$21),a
        bsr     mo_dly                  ; L's delay n7 on
        lua     (r4+$2),r1
        bsr     mo_knot
        move    x:(r7+$21),a
        add     x1,a                    ; R's phase: WID further round
        and     #>$7fffff,a
        bsr     mo_dly
        lua     (r4+$b),r1
        bsr     mo_knot
        move    #>$1,x0
        move    x0,x:(r7+$43)           ; primed
        move    x:(r7+$0e),r2
        move    #>$ffffff,m2
        move    x:(r7+$0e),r6
        move    #>$400,n6
        move    (r6)+n6
        move    #>$ffffff,m6
        move    x:(r7+$20),y0
        move    x:(r7+$41),a
        move    a1,n1
        move    #>$3ff,m5               ; the lines are modulo-1024 rings: every
                                        ; FX1 base is 1024-aligned (DSP.md's table)
        do      n7,>molinz
        move    r4,r1
        lua     (r7+$23),r3
; ---- advance the write phase ----------------------------------------------
        move    y0,a                    ; 0..1023, so phase + 1 is 1..1024: a2 = 0
        add     #$1,a                    ; (6-bit immediate)
        and     #>$3ff,a
        move    a1,y0                   ; a1 straight over: no limiter
; ---- the delays: each is a word and its step, stepped here ---------------
; The fixed taps' delay (the centre) first, then L's swept tap: the block's
; knots (mo_knot) set the slope; R's pair is in the stream below.
        move    x:(r1)+,x0              ; the centre's step
        move    x:(r1),a
        add     x0,a
        move    a,x:(r1)+               ; the fixed taps' delay
; ---- L: the swept tap ----------------------------------------------------
        move    x:(r1)+,x0              ; L's slope
        move    x:(r1),a
        add     x0,a
        move    a,x:(r1)+               ; L's delay, Q11.12
        move    r2,r5                   ; line L
        bsr     mo_tap
        move    a,n2                    ; tap L
        move    y0,n5                   ; the write address, loaded early: nothing
        move    r2,r5                   ; below reads r5 before the step
; ---- the line write L: LPi(dry) + fb*tap, a LIMITING store -----------------
        move    x:(r0),x0               ; dry L
        move    x:(r1)+,y1              ; c
        mpy     x0,y1,a x:(r3),x0       ; c dry, and lpi L
        move    x:(r1)+,y1              ; c'
        mac     x0,y1,a                 ; + c' lpi
        move    a,x:(r3)+
        move    a,b                     ; (limited: an accumulator-to-accumulator
                                        ; MOVE goes through the limiter; TFR would not)
        move    n2,x0                   ; tap L
        move    x:(r1)+,y1              ; fb
        mpy     x0,y1,a
        add     b,a
        move    (r5)+n5                 ; line L at the write phase (in add's gap)
        move    a,x0                    ; LIMITING: the loop cannot rail
; ---- mo_lofl, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    x0,y1                   ; the limited value
        move    n1,a
        move    x:(r1)+,x0              ; the hold length
        add     #$1,a                    ; (6-bit immediate)
        cmp     x0,a        #$0,x0     ; the cmp reads the old x0, the move then zeroes it
        tge     x0,a
        move    a1,n1
        move    x:(r3),a
        tge     y1,a
        move    a,x:(r3)+
        move    x:(r1)+,x0              ; the mask
        and     x0,a
        move    a,y:(r5)                ; write line L
; ---- LPo L: wo L ---------------------------------------------------------
        move    n2,x0                   ; tap L
        move    x:(r1)+,y1              ; c
        mpy     x0,y1,a x:(r3),x0       ; c tap, and lpo L
        move    x:(r1)+,y1              ; c'
        mac     x0,y1,a
        move    a,x:(r3)+
        move    a,n2                    ; wo L
; ---- R: the swept tap ----------------------------------------------------
        move    x:(r1)+,x0              ; R's slope
        move    x:(r1),a
        add     x0,a
        move    a,x:(r1)+               ; R's delay, Q11.12
        move    r6,r5                   ; line R
        bsr     mo_tap
        move    a,n6                    ; tap R
        move    y0,n5                   ; the write address, loaded early (as L)
        move    r6,r5
; ---- the line write R: LPi(dry) + fb*tap, a LIMITING store -----------------
        move    x:(r0+n0),x0            ; dry R
        move    x:(r1)+,y1              ; c
        mpy     x0,y1,a x:(r3),x0       ; c dry, and lpi R
        move    x:(r1)+,y1              ; c'
        mac     x0,y1,a
        move    a,x:(r3)+
        move    a,b                     ; (limited: an accumulator-to-accumulator
                                        ; MOVE goes through the limiter; TFR would not)
        move    n6,x0                   ; tap R
        move    x:(r1)+,y1              ; fb
        mpy     x0,y1,a
        add     b,a
        move    (r5)+n5                 ; line R at the write phase (in add's gap)
        move    a,x0                    ; LIMITING: the loop cannot rail
; ---- mo_lofr, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    x0,y1                   ; the limited value
        move    n1,a
        tst     a
        move    x:(r3),a
        teq     y1,a
        move    a,x:(r3)+
        move    x:(r1)+,x0
        and     x0,a
        move    a,y:(r5)                ; write line R
; ---- LPo R: wo R ---------------------------------------------------------
        move    n6,x0                   ; tap R
        move    x:(r1)+,y1              ; c
        mpy     x0,y1,a x:(r3),x0       ; c tap, and lpo R
        move    x:(r1)+,y1              ; c'
        mac     x0,y1,a
        move    a,x:(r3)+
        move    a,n6                    ; wo R
; ---- wet L = bl*fixed + bd*dry + ff*wo + kc*HP(wo of the other side) + kb*LPb(dry)
; both fixed taps read the centre's run value (after this sample's write:
; a delay >= 8 never sees it), so L's mo_tap splits it into i and f once
; and R reuses f (kept in n3, free until the MIX below) and L's offset in n5
; n4 = the arm flag: only FLNG (+) reads the fixed taps (bl), only DIM (-)
; the highpass and the lift's lowpass (kc, kb); the others branch past them
; and their states
; MODEARM_BEGIN FIXED
        move    n4,a
        tst     a                       ; + FLNG
        ble     mo_nfl
        move    x:(r4+$1),a             ; the fixed taps' delay (a0 = 0)
        move    r2,r5
        bsr     mo_tap                  ; leaves f in y1
        move    y1,n3                   ; f, kept for R
        move    a,x0                    ; fixed L
        move    #>$286dc6,y1            ; bl = 0.7071 x 0.447, the -7 dB trim
        mpy     x0,y1,a x:(r0),x0       ; dry L
        bra     mo_fjl
mo_nfl:
        clr     a       x:(r0),x0       ; dry L
mo_fjl:
; MODEARM_END
        move    x:(r1)+,y1              ; bd
        mac     x0,y1,a
        move    n2,x0                   ; wo L
        move    x:(r1)+,y1              ; ff
        mac     x0,y1,a
        move    a,x1                    ; the sum so far (limited)
; MODEARM_BEGIN HP
        move    n4,b
        tst     b                       ; - DIM
        bge     mo_nhl
; HP(wo of the other side): s' = c200 x + c200' s; hp = x - s'
        move    n6,x0
        move    #>$039912,y1            ; c200 = 0.0281
        mpy     x0,y1,a x:(r3),x0       ; and s
        move    #>$7c66ed,y1            ; c200' = 1 - c200
        mac     x0,y1,a
        move    a,x:(r3)+
        move    n6,b
        sub     a,b                     ; hp
        move    b,x0
        move    x:(r7+$0a),y1           ; kc
        mpy     x0,y1,a
        add     x1,a
        move    a,x1
; LPb(dry)
        move    x:(r0),x0
        move    #>$039912,y1
        mpy     x0,y1,a x:(r3),x0
        move    #>$7c66ed,y1
        mac     x0,y1,a
        move    a,x:(r3)+
        move    a,x0
        move    x:(r7+$0b),y1           ; kb
        mpy     x0,y1,a
        add     x1,a
        bra     mo_whl
mo_nhl:
        lua     (r3+$2),r3              ; hp, lpb
mo_whl:
; MODEARM_END
        move    a,x:(r3)+               ; wet L (limited)
; ---- wet R = bl*fixed + bd*dry + ff*wo + kc*HP(wo of the other side) + kb*LPb(dry)
        lua     (r1-$2),r1              ; bd and ff again
; MODEARM_BEGIN FIXED
        move    n4,a
        tst     a                       ; + FLNG
        ble     mo_nfr
        move    n3,y1                   ; the fixed tap: f from L's split, n5 still L's address
        move    r6,r5
        move    (r5)+n5
        bsr     mo_itrd
        move    a,x0                    ; fixed R
        move    #>$286dc6,y1            ; bl
        mpy     x0,y1,a x:(r0+n0),x0    ; dry R
        bra     mo_fjr
mo_nfr:
        clr     a       x:(r0+n0),x0    ; dry R
mo_fjr:
; MODEARM_END
        move    x:(r1)+,y1              ; bd
        mac     x0,y1,a
        move    n6,x0                   ; wo R
        move    x:(r1)+,y1              ; ff
        mac     x0,y1,a
        move    a,x1                    ; the sum so far (limited)
; MODEARM_BEGIN HP
        move    n4,b
        tst     b                       ; - DIM
        bge     mo_nhr
; HP(wo of the other side): s' = c200 x + c200' s; hp = x - s'
        move    n2,x0
        move    #>$039912,y1            ; c200 = 0.0281
        mpy     x0,y1,a x:(r3),x0       ; and s
        move    #>$7c66ed,y1            ; c200'
        mac     x0,y1,a
        move    a,x:(r3)+
        move    n2,b
        sub     a,b                     ; hp
        move    b,x0
        move    x:(r7+$0a),y1           ; kc
        mpy     x0,y1,a
        add     x1,a
        move    a,x1
; LPb(dry)
        move    x:(r0+n0),x0
        move    #>$039912,y1
        mpy     x0,y1,a x:(r3),x0
        move    #>$7c66ed,y1
        mac     x0,y1,a
        move    a,x:(r3)+
        move    a,x0
        move    x:(r7+$0b),y1           ; kb
        mpy     x0,y1,a
        add     x1,a
        bra     mo_whr
mo_nhr:
        lua     (r3+$2),r3
mo_whr:
; MODEARM_END
        move    #$3,n3                  ; wet L is three back from the cursor
; ---- momixs, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    a,x1                    ; wet R (limited)
        move    (r3)-n3
        move    x:(r3),a                ; wet L
        move    x:(r0),b
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        move    x:(r1)+,a               ; m, the run value
        move    x:(r1)-,y1              ; its step
        add     y1,a
        move    a,x:(r1)
        move    a,y1
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+               ; L out; r0 steps to R (the frame advance, 1 of 2)
        move    x1,a
        move    x:(r0),b                ; dry R
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        mpy     x0,y1,a                 ; (y1 = m still)
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+               ; R out; r0 steps to the next frame (2 of 2)
molinz:
        nop
        move    #>$ffffff,m5
        move    x:(r4+$15),x0           ; MIX's run value, for the next block
        move    x0,x:(r7+$22)
        move    y0,a
        move    a1,x:(r7+$20)           ; the write phase
        move    n1,a
        move    a1,x:(r7+$41)           ; the LOFI counter
        rts

; ===========================================================================
; PHSR -- ChowPhaser: the per-block LFO and tables, then the loop
; ===========================================================================
mo_bphsr:
; the LFO advances a block at a time here (15 inc); L and R from the
; parabola, each channel's coefficient ramps from it (mo_pco)
        move    x:(r7+$21),a
        move    x:(r7+$01),x0
        do      #15,>mo_padv
        add     x0,a
mo_padv:
        nop
        and     #>$7fffff,a
        move    a1,x:(r7+$21)
        bsr     mo_para
        lua     (r7+$11),r3             ; L's ramps: bm run, dbm, bf run, dbf
        bsr     mo_pco
        move    x:(r7+$21),a
        move    x:(r7+$06),x0
        add     x0,a                    ; R's phase: WDTH further round
        and     #>$7fffff,a
        bsr     mo_para
        bsr     mo_pco                  ; R's ramps, $15 .. $18
; the feedback, clamped to +-0.95
        move    x:(r7+$04),a
        move    #>$79999a,x0            ; 0.95
        cmp     x0,a
        tgt     x0,a
        move    #>$866666,x0            ; -0.95
        cmp     x0,a
        tlt     x0,a
        move    a,x:(r7+$1a)
; STGS on DLY: the tap weights for 2 / 4 / 6 / 8 stages by quarters. Only one
; is set (0.794, the trim); the loop sums all four (branch-free). $1b w2  $1c w4  $1d w6  $1e w8
        clr     a
        move    a,x:(r7+$1b)
        move    a,x:(r7+$1c)
        move    a,x:(r7+$1d)
        move    a,x:(r7+$1e)
        move    x:(r6+$2),a             ; DLY (page-1 slot 2)
        and    #>$7f0000,a
        asr     #$15,a,a                ; DLY >> 5: 0..3
        move    a1,n5
        lua     (r7+$1b),r5
        move    (r5)+n5
        move    #>$65ac8c,x0            ; 0.794: the -2 dB trim
        move    x0,x:(r5)
; ---- the loop --------------------------------------------------------------
; Pointer-addressed (22 Sep 2026). The stream at $48 (r4): dbm dbf fb w2 w4
; w6 w8 hold mask | dbm dbf fb w2 w4 w6 w8 mask | MIX's run and step. The
; walk from $25 on
; r3, per channel: bm bf, the two feedback stages, the eight mod stages, the
; LOFI latch, then (L only) the wet. The ramps' states are copied into the
; walk for the block and back after it; y previous in n2/n6 (their slots
; $23/$24), the LOFI counter in n1. fb waits in y1 and the mask in y0 for
; R's copies (mo_mset is the first to touch either).
        move    r4,r1
        move    x:(r7+$12),x0
        move    x0,x:(r1)+              ; dbm L
        move    x:(r7+$14),x0
        move    x0,x:(r1)+              ; dbf L
        move    x:(r7+$1a),y1
        move    y1,x:(r1)+              ; fb
        move    x:(r7+$1b),x0
        move    x0,x:(r1)+
        move    x:(r7+$1c),x0
        move    x0,x:(r1)+
        move    x:(r7+$1d),x0
        move    x0,x:(r1)+
        move    x:(r7+$1e),x0
        move    x0,x:(r1)+              ; w2 w4 w6 w8
        move    x:(r7+$42),x0
        move    x0,x:(r1)+              ; hold
        move    x:(r7+$45),y0
        move    y0,x:(r1)+              ; mask
        move    x:(r7+$16),x0
        move    x0,x:(r1)+              ; dbm R
        move    x:(r7+$18),x0
        move    x0,x:(r1)+              ; dbf R
        move    y1,x:(r1)+              ; fb
        move    x:(r7+$1b),x0
        move    x0,x:(r1)+
        move    x:(r7+$1c),x0
        move    x0,x:(r1)+
        move    x:(r7+$1d),x0
        move    x0,x:(r1)+
        move    x:(r7+$1e),x0
        move    x0,x:(r1)+              ; w2 w4 w6 w8
        move    y0,x:(r1)+              ; mask
        bsr     mo_mset                 ; MIX's run and step
        move    #>$1,x0
        move    x0,x:(r7+$43)           ; primed
        move    x:(r7+$11),x0           ; bm L
        move    x0,x:(r7+$25)
        move    x:(r7+$13),x0           ; bf L
        move    x0,x:(r7+$26)
        move    x:(r7+$15),x0           ; bm R
        move    x0,x:(r7+$33)
        move    x:(r7+$17),x0           ; bf R
        move    x0,x:(r7+$34)
        move    x:(r7+$23),a
        move    a1,n2
        move    x:(r7+$24),a
        move    a1,n6
        move    x:(r7+$41),a
        move    a1,n1
        move    #$e,n3                  ; wet L is fourteen back from the MIX's cursor
        do      n7,>mophsz
        move    r4,r1
        lua     (r7+$25),r3
; ===== channel L =====
        move    x:(r3),a                ; the ramps
        move    x:(r1)+,x0              ; dbm
        add     x0,a        x:(r1)+,x0  ; bm, and dbf
        move    a,x:(r3)+   a,y0        ; bm (limited, both)
        move    x:(r3),a
        add     x0,a
        move    a,x:(r3)+
        move    a,x1                    ; bf (limited)
        move    n2,x0                   ; y previous (halved, as the chain runs)
        move    x:(r1)+,y1              ; fb
        mpy     x0,y1,a     x:(r0),b
        asr     #$1,b,b
        add     b,a                     ; u = x/2 + fb * yprev: the chain runs at
        move    a,x0                    ; HALF scale (an allpass cascade peaks
                                        ; above its input; the stores clamp at 1)
        move    x1,y1                   ; bf
        bsr     mo_apst                 ; the feedback stages
        bsr     mo_apst
        move    x0,n2                   ; the feedback section's output
        clr     b           y0,y1       ; bm ; the tap sum
; the eight mod stages, two per trip with the pair's tap weight after them
; (27 Sep 2026: rolled, mo_apst's body inline; the partial sums stay in b's
; 56 bits -- one weight is set, the others 0, so there is nothing to limit
; between them)
        do      #4,>mo_pml
        mpy     x0,y1,a x:(r3),x1       ; b0 x, and z
        add     x1,a                    ; y
        move    x0,x1                   ; x
        move    a,x0                    ; y (LIMITING)
        mpy     x0,y1,a                 ; b0 y
        sub     x1,a                    ; - x
        move    a,x:(r3)+               ; z' (limited), next stage
        mpy     x0,y1,a x:(r3),x1
        add     x1,a
        move    x0,x1
        move    a,x0
        mpy     x0,y1,a
        sub     x1,a
        move    a,x:(r3)+
        move    x:(r1)+,y1              ; w2 w4 w6 w8
        mac     x0,y1,b
        move    y0,y1                   ; bm
mo_pml:
        nop
        asl     #$1,b,b                 ; back to full scale
; ---- mo_lofl, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    b,y1                    ; wet L (limited)
        move    n1,a
        move    x:(r1)+,x0              ; the hold length
        add     #$1,a                    ; (6-bit immediate)
        cmp     x0,a        #$0,x0     ; the cmp reads the old x0, the move then zeroes it
        tge     x0,a
        move    a1,n1
        move    x:(r3),a
        tge     y1,a
        move    a,x:(r3)+
        move    x:(r1)+,x0              ; the mask
        and     x0,a
        move    a,x:(r3)+               ; wet L
; ===== channel R =====
        move    x:(r3),a                ; the ramps
        move    x:(r1)+,x0              ; dbm
        add     x0,a        x:(r1)+,x0  ; bm, and dbf
        move    a,x:(r3)+   a,y0        ; bm (limited, both)
        move    x:(r3),a
        add     x0,a
        move    a,x:(r3)+
        move    a,x1                    ; bf (limited)
        move    n6,x0                   ; y previous (halved, as the chain runs)
        move    x:(r1)+,y1              ; fb
        mpy     x0,y1,a     x:(r0+n0),b
        asr     #$1,b,b
        add     b,a                     ; u = x/2 + fb * yprev: the chain runs at
        move    a,x0                    ; HALF scale (an allpass cascade peaks
                                        ; above its input; the stores clamp at 1)
        move    x1,y1                   ; bf
        bsr     mo_apst                 ; the feedback stages
        bsr     mo_apst
        move    x0,n6                   ; the feedback section's output
        clr     b           y0,y1       ; bm ; the tap sum
; the eight mod stages, two per trip with the pair's tap weight after them
; (27 Sep 2026: rolled, mo_apst's body inline; the partial sums stay in b's
; 56 bits -- one weight is set, the others 0, so there is nothing to limit
; between them)
        do      #4,>mo_pmr
        mpy     x0,y1,a x:(r3),x1       ; b0 x, and z
        add     x1,a                    ; y
        move    x0,x1                   ; x
        move    a,x0                    ; y (LIMITING)
        mpy     x0,y1,a                 ; b0 y
        sub     x1,a                    ; - x
        move    a,x:(r3)+               ; z' (limited), next stage
        mpy     x0,y1,a x:(r3),x1
        add     x1,a
        move    x0,x1
        move    a,x0
        mpy     x0,y1,a
        sub     x1,a
        move    a,x:(r3)+
        move    x:(r1)+,y1              ; w2 w4 w6 w8
        mac     x0,y1,b
        move    y0,y1                   ; bm
mo_pmr:
        nop
        asl     #$1,b,b                 ; back to full scale
; ---- mo_lofr, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    b,y1                    ; wet R (limited)
        move    n1,a
        tst     a
        move    x:(r3),a
        teq     y1,a
        move    a,x:(r3)+
        move    x:(r1)+,x0
        and     x0,a
; ---- momixs, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    a,x1                    ; wet R (limited)
        move    (r3)-n3
        move    x:(r3),a                ; wet L
        move    x:(r0),b
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        move    x:(r1)+,a               ; m, the run value
        move    x:(r1)-,y1              ; its step
        add     y1,a
        move    a,x:(r1)
        move    a,y1
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+               ; L out; r0 steps to R (the frame advance, 1 of 2)
        move    x1,a
        move    x:(r0),b                ; dry R
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        mpy     x0,y1,a                 ; (y1 = m still)
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+               ; R out; r0 steps to the next frame (2 of 2)
mophsz:
        nop
        move    x:(r4+$11),x0           ; MIX's run value, for the next block
        move    x0,x:(r7+$22)
        move    x:(r7+$25),x0
        move    x0,x:(r7+$11)
        move    x:(r7+$26),x0
        move    x0,x:(r7+$13)
        move    x:(r7+$33),x0
        move    x0,x:(r7+$15)
        move    x:(r7+$34),x0
        move    x0,x:(r7+$17)
        move    n2,a
        move    a1,x:(r7+$23)
        move    n6,a
        move    a1,x:(r7+$24)
        move    n1,a
        move    a1,x:(r7+$41)
        rts

; ===========================================================================
; COMB -- Rings' string loop: the per-block tuning and decay, then the loop
; ===========================================================================
mo_bcomb:
; period from the table on DLY (page-1 slot 2; Q11.12 samples, 1,000 .. 8)
        move    x:(r6+$2),a
        and     #>$7f0000,a
        move    #$42,n5                 ; the period table
        bsr     mo_tab
        move    a,x:(r7+$1e)
; the polarity: FDBK's sign
        move    x:(r7+$04),a
        move    #>$7fffff,x0
        move    #$80,x1                  ; (short immediate: bits 23-16)
        move    x0,b                    ; +1
        tst     a
        tmi     x1,b                    ; -1 when negative
        move    b,x:(r7+$1d)
; the decay: d = |fb|, lf = d(2 - d); T(u) = 2^(-8u): rt60 = 790,272 T(1 - lf)
; samples; q = 1.25 period / rt60 = (period_q * 0.0032394) / T(1 - lf), one
; division (q < 0.41 at every knob, so no clamp); gain = T(q)
        abs     a
        move    a,x0
        move    a,y1
        mpy     x0,y1,b                 ; d^2
        asl     #$1,a,a                 ; 2d
        sub     b,a                     ; lf  (<= 1)
        move    a,x0
        move    #>$7fffff,a
        sub     x0,a                    ; 1 - lf (>= 0)
        move    #$63,n5                 ; the 2^(-8u) table
        bsr     mo_tab
        move    a,x1                    ; T(1 - lf), 1/256 .. 1
        move    x:(r7+$1e),x0
        move    #>$006a27,y1            ; 0.0032394
        mpy     x0,y1,a
        move    a,x0
        move    x0,a                    ; a clean load: a0 = 0 for the divide
        move    x1,x0
        andi    #$fe,ccr                ; carry clear
        do      #$18,>norep_md_01
        div     x0,a                    ; 24 quotient bits land in a0
norep_md_01:
        move    a0,x0
        move    x0,a
        move    #$63,n5
        bsr     mo_tab
        move    a,x:(r7+$1a)            ; the gain per pass
; the FIR: h0 = (1 + b)/2, h1 = (1 - b)/4, b = TONE/128 (parked in $46)
        move    x:(r7+$46),a
        asr     #$1,a,a
        add     #>$400000,a
        move    a,x:(r7+$1b)
        move    x:(r7+$46),a
        asr     #$2,a,a
        neg     a
        add     #>$200000,a
        move    a,x:(r7+$1c)
; ---- the loop --------------------------------------------------------------
; Pointer-addressed (22 Sep 2026). The stream at $48 (r4): period-1 polarity
; h1 h0 gain hold mask trim | h1 h0 mask trim | MIX's run and step | the
; steps of period-1, polarity, gain (run values the R string reads at r4 +
; 0/1/4), $48..$58. The walk from $23 on r3, per channel: mo_herm's
; scratch word, x1, x2, the LOFI latch, then (L only) the wet ($23..$2b).
; r2/r6 = the lines' bases, y0 = the write phase, n1 = the LOFI counter.
        move    r4,r1
; period - 1 and the gain are RUN values stepped once per sample (the loop's
; head) 1/1024 of the way to this block's (26 Sep 2026; steps after MIX's);
; the R string reads L's
        lua     (r4+$e),r3          ; the steps, the stream's last three words
        move    x:(r7+$1e),a
        sub     #>$1000,a               ; period - 1 (the FIR's own delay)
        move    a,y1
        bsr     mo_rset                 ; period - 1
        move    x:(r7+$1d),y1
        bsr     mo_rset                 ; the polarity: through 0, not a flip
        move    #>$2026f3,y0            ; 0.251, the -12 dB output trim
        move    x:(r7+$1c),x0
        move    x0,x:(r1)+
        move    x:(r7+$1b),x0
        move    x0,x:(r1)+
        move    x:(r7+$1a),y1
        bsr     mo_rset                 ; the gain
        move    x:(r7+$42),x0
        move    x0,x:(r1)+
        move    x:(r7+$45),x0
        move    x0,x:(r1)+
        move    y0,x:(r1)+
        move    x:(r7+$1c),x0
        move    x0,x:(r1)+
        move    x:(r7+$1b),x0
        move    x0,x:(r1)+
        move    x:(r7+$45),x0
        move    x0,x:(r1)+
        move    y0,x:(r1)+
        bsr     mo_mset                 ; MIX's run and step
        move    #>$1,x0
        move    x0,x:(r7+$43)           ; primed
        move    x:(r7+$0e),r2
        move    #>$ffffff,m2
        move    x:(r7+$0e),r6
        move    #>$400,n6
        move    (r6)+n6
        move    #>$ffffff,m6
        move    x:(r7+$20),y0
        move    x:(r7+$41),a
        move    a1,n1
        move    #>$3ff,m5               ; the lines as modulo-1024 rings (LINE above)
        do      n7,>mocmbz
        move    r4,r1
        lua     (r4+$e),r3              ; the steps
        move    x:(r3)+,x0
        move    x:(r1),a
        add     x0,a    x:(r3)+,x0
        move    a,x:(r1)+               ; period - 1
        move    x:(r1),a
        add     x0,a    x:(r3)+,x0
        move    a,x:(r1)+               ; the polarity
        move    (r1)+
        move    (r1)+
        move    x:(r1),a
        add     x0,a
        move    a,x:(r1)                ; the gain
        move    r4,r1
        lua     (r7+$23),r3
        move    y0,a
        add     #$1,a                    ; (6-bit immediate)
        and     #>$3ff,a
        move    a1,y0
; ===== channel L =====
        move    x:(r1)+,a               ; period - 1 (the FIR's own delay)
        move    r2,r5
        bsr     mo_herm                 ; r3 stays on its scratch word
        move    y0,n5                   ; the write address, loaded early: nothing
        move    r2,r5                   ; below reads r5 before the step
        move    (r3)+                   ; -> x1 L
        move    a,x0
        move    x:(r1)+,y1              ; the polarity
        mpy     x0,y1,a x:(r0),x0
        add     x0,a                    ; s = +-read + x
        move    a,x1                    ; (limited)
        move    x1,a
        move    (r3)+
        move    x:(r3)-,x0              ; x2
        add     x0,a
        asr     #$1,a,a
        move    a,x0
        move    x:(r1)+,y1              ; h1
        mpy     x0,y1,a x:(r3),x0       ; and x1
        asl     #$1,a,a
        move    x:(r1)+,y1              ; h0
        mac     x0,y1,a x1,x:(r3)+      ; x1 <- s
        move    x0,x:(r3)+              ; x2 <- x1
        move    a,x0                    ; the FIR's output (limited)
        move    x:(r1)+,y1              ; gain
        move    (r5)+n5                 ; line L at the write phase (in mpy's gap)
        mpy     x0,y1,a
; The ring is written clean: LOFI is on the wet in COMB, as in PHSR. A held
; stair recirculated through the Hermite read overshoots, and the loop's gain
; passed 1 (full-scale self-oscillation from LOFI 16, modulation_ref.py).
        move    a,x1                    ; the sample written (limited)
        move    x1,y:(r5)               ; write line L
; ---- mo_lofl, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    n1,a
        move    x:(r1)+,x0              ; the hold length
        add     #$1,a                    ; (6-bit immediate)
        cmp     x0,a        #$0,x0     ; the cmp reads the old x0, the move then zeroes it
        tge     x0,a
        move    a1,n1
        move    x:(r3),a
        tge     x1,a
        move    a,x:(r3)+
        move    x:(r1)+,x0              ; the mask
        and     x0,a
        move    a,x0                    ; wet L, held and masked
        move    x:(r1)+,y1              ; the -12 dB output trim: 0.251
        mpy     x0,y1,a
        move    a,x:(r3)+               ; wet L, trimmed
; ===== channel R =====
        move    x:(r4),a                ; period - 1 (L's run value)
        move    r6,r5
        bsr     mo_herm                 ; r3 stays on its scratch word
        move    y0,n5                   ; the write address, loaded early (as L)
        move    r6,r5
        move    (r3)+                   ; -> x1 R
        move    a,x0
        move    x:(r4+$1),y1            ; the polarity (L's run value)
        mpy     x0,y1,a x:(r0+n0),x0
        add     x0,a                    ; s = +-read + x
        move    a,x1                    ; (limited)
        move    x1,a
        move    (r3)+
        move    x:(r3)-,x0              ; x2
        add     x0,a
        asr     #$1,a,a
        move    a,x0
        move    x:(r1)+,y1              ; h1
        mpy     x0,y1,a x:(r3),x0       ; and x1
        asl     #$1,a,a
        move    x:(r1)+,y1              ; h0
        mac     x0,y1,a x1,x:(r3)+      ; x1 <- s
        move    x0,x:(r3)+              ; x2 <- x1
        move    a,x0                    ; the FIR's output (limited)
        move    x:(r4+$4),y1            ; gain (L's run value)
        move    (r5)+n5                 ; line R at the write phase (in mpy's gap)
        mpy     x0,y1,a
        move    a,x1                    ; the sample written (limited), clean as L's
        move    x1,y:(r5)               ; write line R
; ---- mo_lofr, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    n1,a
        tst     a
        move    x:(r3),a
        teq     x1,a
        move    a,x:(r3)+
        move    x:(r1)+,x0
        and     x0,a
        move    a,x0                    ; wet R, held and masked
        move    x:(r1)+,y1              ; the -12 dB output trim: 0.251
        mpy     x0,y1,a
        move    #$5,n3                  ; wet L is five back from the cursor
; ---- momixs, inline (23 Sep 2026; three sites each, FREE allows it) ----
        move    a,x1                    ; wet R (limited)
        move    (r3)-n3
        move    x:(r3),a                ; wet L
        move    x:(r0),b
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        move    x:(r1)+,a               ; m, the run value
        move    x:(r1)-,y1              ; its step
        add     y1,a
        move    a,x:(r1)
        move    a,y1
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+               ; L out; r0 steps to R (the frame advance, 1 of 2)
        move    x1,a
        move    x:(r0),b                ; dry R
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        mpy     x0,y1,a                 ; (y1 = m still)
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+               ; R out; r0 steps to the next frame (2 of 2)
mocmbz:
        nop
        move    #>$ffffff,m5
        move    x:(r4+$c),x0            ; MIX's run value, for the next block
        move    x0,x:(r7+$22)
        move    y0,a
        move    a1,x:(r7+$20)
        move    n1,a
        move    a1,x:(r7+$41)
        rts

; ===========================================================================
; THE DRY PATH: an FX2 slot, or MIX at zero. Frames untouched.
; ===========================================================================
mo_dry:
        rts

; ---------------------------------------------------------------------------
; mo_glide -- one knob glide, per block: the word at r5 moves 1/128 of the
; way to y1 and lands on it when the step rounds to nothing; b = 0 (the
; first block after init or a MODE change) puts it AT y1. Out: a = the
; glided word. Clobbers x0, x1.
; ---------------------------------------------------------------------------
mo_glide:
        tst     b
        move    x:(r5),a                ; the glide (moves keep the flags)
        teq     y1,a                    ; the first block: at the knob
        move    a,x0
        move    y1,a
        sub     x0,a
        asr     #$7,a,a
        move    a,x1                    ; a0 holds the shifted-out bits: a
        move    x1,a                    ; clean reload, so the compare below
        add     x0,a                    ; reads a1 alone
        cmp     x0,a                    ; no progress: at the knob
        teq     y1,a
        move    a,x:(r5)
        rts

; ---------------------------------------------------------------------------
; mo_mset -- MIX's run value ($22) into the stream at r1 and its step after
; it (mo_rset). Out: r1 two on. Clobbers a, b, x0, x1, y1, r3.
; ---------------------------------------------------------------------------
mo_mset:
        move    x:(r7+$22),x0
        move    x0,x:(r1)
        lua     (r1+$1),r3
        move    x:(r7+$00),y1           ; MIX
        bsr     mo_rset
        move    (r1)+
        rts

; ---------------------------------------------------------------------------
; mo_rset -- one ramped word, per block (26 Sep 2026). The word is a RUN
; value a loop steps once per sample, 1/1024 of the way from where the last
; block ended to this block's target (linear inside a block, a glide across
; them); a step that rounds to 0 puts the word on the target, and the first
; block after init or a MODE change ($43 = 0) starts it there.
; In: y1 = the target, r1 -> the word, r3 -> its step. Out: r1, r3 each one
; on. Clobbers a, b, x0, x1.
; ---------------------------------------------------------------------------
mo_rset:
        move    x:(r7+$43),b
        tst     b
        move    x:(r1),b                ; the run value (moves keep the flags)
        teq     y1,b                    ; the first block: at the target
        move    b,x0
        move    y1,a
        sub     x0,a
        asr     #$a,a,a                 ; the step per sample
        move    a,x1                    ; a0 holds the shifted-out bits: a
        move    x1,a                    ; clean reload, so Z reads a1 alone
        tst     a
        teq     y1,b                    ; a step of 0: at the target
        move    a,x:(r3)+
        move    b,x:(r1)+
        rts

; ---------------------------------------------------------------------------
; mo_pco -- one channel's PHSR coefficient ramps, per block: a = the LFO's
; parabola (mo_para), r3 -> the channel's bm run, dbm, bf run, dbf. v = DPTH
; * a is the LDR's input and u = (v + 1)/2 the tables'; each step (dbm, dbf)
; is a 16th of the way from the run value to the table's value at u. Out: r3
; four on. Uses x0 x1 y0 y1 a b r5 n5 and $10.
; ---------------------------------------------------------------------------
mo_pco:
        move    a,x0
        move    x:(r6+$1),y1            ; DPTH
        mpy     x0,y1,a                 ; v (|x0| <= 1, DPTH < 1: no overflow)
        asr     #$1,a,a
        add     #>$400000,a             ; u = (v + 1)/2
        move    a,x:(r7+$10)
        move    #$0,n5                  ; the mod table
        bsr     mo_tab
        move    x:(r3)+,x0              ; bm run
        sub     x0,a
        asr     #$4,a,a
        move    a,x:(r3)+               ; dbm
        move    x:(r7+$10),a
        move    #$21,n5                 ; the feedback table
        bsr     mo_tab
        move    x:(r3)+,x0              ; bf run
        sub     x0,a
        asr     #$4,a,a
        move    a,x:(r3)+               ; dbf
        rts

; ---------------------------------------------------------------------------
; mo_para -- a = a 0..1 phase -> a = the parabola 2t - t|t| of its triangle,
; -1..1 (the station's sine). Uses x0 x1 y1 b. Straight-line.
; ---------------------------------------------------------------------------
mo_para:
        move    #$40,x0
        sub     x0,a
        abs     a
        asl     #$2,a,a
        sub     #>$7fffff,a
        move    a,x1                    ; LIMITING: t
        move    x1,a
        abs     a
        move    a,y1                    ; |t|
        move    x1,x0
        mpy     x0,y1,a                 ; t|t|
        neg     a
        move    x1,b
        asl     #$1,b,b                 ; 2t
        add     b,a
        rts

; ---------------------------------------------------------------------------
; mo_dly -- a = a phase, 0 .. 1 of a cycle -> a = the swept delay at it,
; Q11.12: y0 + y1 * (4 |phase - 0.5| - 1), y0 = the centre, y1 = the depth.
; Clobbers x0. Straight-line.
; ---------------------------------------------------------------------------
mo_dly:
        move    #$40,x0                 ; 0.5 (short immediate: bits 23-16)
        sub     x0,a
        abs     a                       ; 0 .. 0.5
        asl     #$2,a,a                 ; 0 .. 2, in the guard bits
        sub     #>$7fffff,a             ; -1 .. 1
        move    a,x0
        mpy     x0,y1,a                 ; depth * lfo, Q11.12
        add     y0,a
        rts

; ---------------------------------------------------------------------------
; mo_knot -- a = a swept delay at the block's last sample, r1 -> its pair
; (slope, delay). The delay walks to a in 16 equal steps from where the last
; block left it; the first block after init or a MODE change ($43 = 0) starts
; on it. Out: r1 two on. Clobbers a, b, x0.
; ---------------------------------------------------------------------------
mo_knot:
        move    x:(r7+$43),b
        tst     b
        move    x:(r1+$1),b             ; the delay now (moves keep the flags)
        teq     a,b                     ; the first block: on the end
        sub     b,a
        add     #$8,a                    ; rounded: a floor leaves the walk 8 LSB short on average (6-bit immediate)
        asr     #$4,a,a                 ; the slope per sample
        move    a,x:(r1)+
        move    b,x:(r1)+
        rts

; ---------------------------------------------------------------------------
; mo_tap -- a = the delay in Q11.12 (8 .. 1,015) with a0 = 0 (every caller
; loads it from memory, or adds a word to one so loaded: the asl below
; would shift a0 into the fraction), y0 = the write phase, r5 = the line's
; base -> a = the tap, the fraction blended toward the OLDER neighbour: a
; delay of i + f lies between the samples at i and i + 1 (blended toward
; the newer one it reads i - f and clicks at every integer crossing). Out:
; y1 = f, n5 = delay i's offset (the fixed taps' R reuses both through
; mo_itrd). Uses x0 b; x1 is kept. Straight-line. The offset is worked out
; first, in a; the fraction, in b, fills the gaps a result needs before it is
; moved and n5 needs before the step (2 of the 6 stall cycles are left).
; ---------------------------------------------------------------------------
mo_tap:
        move    a,b                     ; the total (positive, under 1: not limited)
        asr     #$c,a,a                 ; (a0 takes the fraction's bits: a1 is what is read)
        and     #>$fff,b
        move    a1,x0                   ; i
        move    y0,a                    ; the write phase
        sub     x0,a
        and     #>$3ff,a                ; (a2 may be stale: a1 is what is read)
        asl     #$b,b,b                 ; the fraction, Q23
        move    a1,n5
        move    b1,y1                   ; f
        move    (r5)+n5                 ; -> delay i (r5 = the line, m5 = $3ff)
mo_itrd:
        move    y:(r5)-,b               ; t0; the modulo steps r5 to delay i + 1
        move    y:(r5),a                ; t1
        sub     b,a                     ; t1 - t0
        move    a,x0
        mpy     x0,y1,a                 ; f (t1 - t0)
        add     b,a
        rts

; ---------------------------------------------------------------------------
; mo_herm -- a = the delay in Q11.12 (>= 4) with a0 = 0 (both callers load
; it from memory; mo_tap's note), y0 = the write phase, r5 = the
; line's base, r3 -> one word of scratch -> a = the 4-point Hermite read
; (stmlib's ReadHermite: xm1 one sample NEWER than i, x1 and x2 older),
; from the successive differences e = x0 - xm1, g = x1 - x0, h = x2 - x1,
; each shifted down 5 so no intermediate leaves +-1 (the 1/16 scaling):
;   a = (e - 2g + h)/2 ; b = a + (e - g)/2 ; c = (e + g)/2   (each /16)
;   out = (((a f) - b) f + c) f + x0
; (the same polynomial as the form in c = (x1 - xm1)/2, v = x0 - x1, w = c + v,
; a = w + v + (x2 - x0)/2, b = w + a, which kept eight scratch words). x0 waits
; in the scratch word; r3 is where it came in. Uses x0 x1 y1 a b n3 n5.
; Straight-line. The offset first, the fraction in b in its gaps (mo_tap's note).
; ---------------------------------------------------------------------------
mo_herm:
        move    a,b                     ; the total
        asr     #$c,a,a
        and     #>$fff,b
        move    a1,x1                   ; i
        move    y0,a
        sub     x1,a
        add     #$1,a                    ; i - 1: xm1 (6-bit immediate)
        and     #>$3ff,a
        asl     #$b,b,b
        move    a1,n5
        move    b1,y1                   ; f, Q23
        move    (r5)+n5                 ; -> xm1 (r5 = the line, m5 = $3ff)
        move    y:(r5)-,x1              ; xm1; each next index is the last - 1
        move    y:(r5)-,x0              ; x0
        move    x0,x:(r3)               ; kept for the end
        move    x0,a
        sub     x1,a
        asr     #$5,a,a                 ; e
        move    a1,n3
        move    y:(r5)-,x1              ; x1
        move    x1,b
        sub     x0,b
        asr     #$5,b,b                 ; g
        move    y:(r5),x0               ; x2
        move    x0,a
        sub     x1,a
        asr     #$5,a,a                 ; h
        sub     b,a
        sub     b,a                     ; h - 2g
        move    n3,x1
        add     x1,a                    ; a/16 = e - 2g + h
        move    a,x0
        move    n3,a
        sub     b,a                     ; e - g
        add     x0,a                    ; b/16 = a/16 + (e - g)
        add     x1,b                    ; c/16 = e + g
        move    a1,n3                   ; b/16
        mpy     x0,y1,a                 ; a f /16 (x1 * y1 is a form the chip has not run)
        move    n3,x0
        sub     x0,a                    ; - b/16
        move    a,x0
        mpy     x0,y1,a                 ; (..) f
        add     b,a                     ; + c/16
        move    a,x0
        mpy     x0,y1,a                 ; (..) f
        asl     #$4,a,a                 ; x 16
        move    x:(r3),x0               ; x0
        add     x0,a                    ; + x0
        rts

; ---------------------------------------------------------------------------
; mo_apst -- one first-order allpass stage: x0 = x (limited), y1 = b0, r3
; -> its state; y = b0 x + z ; z' = b0 y - x ; returns x0 = y (limited), r3
; advanced, so a chain of stages passes x0 straight through. Uses a x1; b
; and y0 are kept. Straight-line.
; ---------------------------------------------------------------------------
mo_apst:
        mpy     x0,y1,a x:(r3),x1       ; b0 x, and z
        add     x1,a                    ; y
        move    x0,x1                   ; x
        move    a,x0                    ; y (LIMITING)
        mpy     x0,y1,a                 ; b0 y
        sub     x1,a                    ; - x
        move    a,x:(r3)+               ; z' (limited), next stage
        rts

; ---------------------------------------------------------------------------
; mo_tab -- a = u (0..1, Q23), n5 = the table's offset -> a = T(u), the
; 33-word table read at idx = u >> 18 and interpolated on the 18 bits under
; it (Spectrum's read). Per block only. Uses x0 x1 y0 y1 b r5 n5.
; ---------------------------------------------------------------------------
mo_tab:
        move    x:(r7+$0f),r5           ; the P table base
        move    a,x1
        asr     #$12,a,a                ; idx
        move    (r5)+n5                 ; + the table's offset
        move    a1,n5
        move    x1,a
        and     #>$3ffff,a
        asl     #$5,a,a                 ; frac, Q23
        move    (r5)+n5                 ; + idx
        move    a,x0
        move    p:(r5)+,y0              ; T[idx]
        move    p:(r5),b                ; T[idx + 1]
        move    y0,a
        sub     a,b                     ; the difference (either sign)
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        rts

; ---------------------------------------------------------------------------
; LOFI (mo_lofl / mo_lofr, inline at their three sites each): the value in a
; held and masked. One counter (n1) for both channels: L advances it and
; latches on the compare, R latches on the counter reading 0; each channel's
; latch is the walk word at r3 (advanced). The stream gives the hold length
; then the mask (L), the mask (R). The mask keeps bit 23, so a2 stays
; consistent through the and and the store does not saturate. Applied at the
; LINE WRITE in the line modes (the line is clocked coarse and the taps read
; through the stairs) and on the wet in PHSR, which has no line, and in COMB,
; whose ring stays clean. Uses x0 y1 (COMB's: x0 x1); x1 is kept.
;
; MIX (momixs, inline at its three sites): the wet in a (R) and n3 words
; behind the walk cursor (L) against the dry still in the frame, written
; back: out = dry + m (wet - dry). The stream gives m, the last word.
; ---------------------------------------------------------------------------
