; ---------------------------------------------------------------------------
; MODULATION -- a modulation pedal: JUNO, DIM, FLNG, COMB, PHSR, each a
; transcription of the source modules/modulation/modulation_ref.py names
; (modules/modulation/README.md "Sources"), proven against that float reference. Three sample
; loops, one chosen per block: LINE (JUNO, DIM and FLNG share the lines and
; differ in how the wet is made, one branch per sample), PHSR, COMB. Insert contract
; (frames in place, knobs from r6, state in the r7 block). FX1 only: init reads the allocator base
; (X:0x213 -> this instance's entry, valid at init and nowhere else); a base
; >= 0x4000 is an FX2 slot and proc runs the dry path, which writes nothing
; to Y. Two 1,024-word lines (L, R) out of the FX1 slot's 3,072, each a
; modulo-1024 ring in the loops (mo_ring). MIX 0 is an exact passthrough;
; a change of MODE clears the walk, $23..$3f ($20, $21, $41 and the lines
; persist).
;
; The r7 block:
;   $00..$06   per block: MIX, LFO inc, DLY centre, DPTH, FDBK, TONE c, WDTH
;   $0d        the FX2 flag (init); $0e the line base (init); $0f the P
;              table base
;   $10..$1e   PHSR per block: u, bm run/dbm/bf run/dbf L ($11..$14) and R
;              ($15..$18), fb $1a;
;              COMB per block: gain $1a, h0 $1b, h1 $1c, polarity $1d,
;              period $1e
;   $20        the line write phase (persistent)
;   $21        the LFO phase (persistent)
;   $22        MIX's run value between blocks (26 Sep 2026)
;   $23..$3f   the per-sample walk on r3, cleared on a MODE change: LINE
;              $23..$2c, PHSR $25..$3f (y previous L/R at $23/$24, the ramps'
;              block copies at $25/$26 and $33/$34), COMB $23..$28
;   $40        the last block's MODE select word (the dispatch reads it)
;   $41        the LOFI hold counter (persistent)
;   $42        the LOFI hold length; $45 its mask; $46 the TONE knob word
;   $43        1 once the run values started at their targets (0 at init and
;              on a MODE change; mo_rset)
;   $44        the stop kill's clear: the blocks left of it (0 none; 8 a start)
;   $48..$61   the block's constant stream on r4/r1: LINE 26 words, PHSR 19,
;              COMB 13 (each loop's header lists the order), MIX's step and
;              run value among them
;   free       $07..$0c, $19, $1f, $47, $62..$83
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
; displacement), m1, m3 and m4 linear.
        move    r7,r4
        move    #$48,n4
        move    (r4)+n4
        move    #>$ffffff,m4
        move    #>$ffffff,m1
        move    #>$ffffff,m3
; ---- dispatch, once per block, on the select word ($40) -------------------
        move    x:(r7+$40),a
        asr     #$10,a,a                ; the mode (the low 16 bits are 0: a0 = 0)
        cmp     #$3,a                    ; (6-bit immediate)
        beq     mo_bcomb
        cmp     #$4,a                    ; (6-bit immediate)
        beq     mo_bphsr

; ===========================================================================
; THE LINE LOOP -- JUNO, DIM, FLNG (and any stored value past 4: JUNO): two
; lines, one triangle LFO
;   wet_L = bl*fixed_L + bd*dry_L + ff*LPo(tap_L) + kc*HP(LPo(tap_R)) + kb*LPb(dry_L)
;   line_L <- LPi(dry_L) + fb*tap_L ; R mirrored.
; ===========================================================================
; Pointer-addressed: the block's constants in a stream at $48 (r1 in the loop,
; n0 its head), in the order the sample reads them:
;   0  MIX's step and run (read last: r1 goes back to the head for them)
;   2  c c' | the slopes L R | the delays L R | $3ff fb -hold mask | c c'
;   14 JUNO, FLNG: ff ; DIM: c200
;   15 the mode's flag: 0 JUNO, - DIM, + FLNG
;   16 FLNG: the centre's step, its run value + 1 sample
;      DIM: c200' ff bd kc c200 c200' kb
;   23 the run words of wid, depth and the centre ($5f..$61)
; The states walk from $23 on r3: lpi L R, latch R L, wo L R, and DIM's hp L R,
; lpb R L. r2/r6 = the lines' write cells, r5/r4 the taps', all modulo 1,024.
; r6 (the page pointer) is not read past here: the dispatcher reloads it.
; The swept taps' delays are not computed per sample: each block sets a
; straight line from where the last one ended to the delay the LFO, WDTH,
; DPTH and DLY give n7 samples on (mo_knot), and the loop adds the slope. wid
; and depth glide per block (mo_glide). The centre is a RUN value moved 1/1024
; of the way to this block's DLY per sample; only FLNG's fixed taps read it
; inside the loop, so the word itself moves on here, n7 steps at once.
        move    r4,n0
        move    r4,r1
        bsr     mo_mset                 ; MIX's step and run
; every one-pole is s' = c x + c' s with c' = 1 - c (two products, no halving;
; the pair sums to 1 - 2^-23, a bias under 1 LSB per sample)
        lua     (r4+$2),r1
        move    x:(r7+$05),y0
        move    #>$7fffff,a
        sub     y0,a
        move    a,x1                    ; c'
        move    y0,x:(r1)+              ; c (lpi)
        move    x1,x:(r1)+
        lua     (r4+$8),r1
        move    #>$3ff,x0
        move    x0,x:(r1)+              ; the ring's mask
        move    x:(r7+$04),x0
        move    x0,x:(r1)+              ; fb
        move    x:(r7+$42),a
        neg     a
        move    a,x:(r1)+               ; -hold
        move    x:(r7+$45),x0
        move    x0,x:(r1)+              ; mask
        move    y0,x:(r1)+              ; c (wo)
        move    x1,x:(r1)+
; ---- the block's knots ---------------------------------------------------
; The LFO's phase moves n7 inc (n7 is 16 on the unit, 15 in the gates), and
; the swept delays walk to what they are there, n7 samples on.
        lua     (r4+$19),r1
        lua     (r4+$10),r3
        move    x:(r7+$02),y1
        bsr     mo_rset                 ; centre: the run value, and its step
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
        move    x:(r4+$19),y0           ; the centre
        move    x:(r7+$21),a
        bsr     mo_dly                  ; L's delay n7 on
        lua     (r4+$4),r1
        bsr     mo_knot
        move    x:(r7+$21),a
        add     x1,a                    ; R's phase: WID further round
        and     #>$7fffff,a
        bsr     mo_dly
        lua     (r4+$5),r1
        bsr     mo_knot
        move    #>$1,x0
        move    x0,x:(r7+$43)           ; primed
        move    x:(r4+$10),x0            ; the centre's step
        move    n7,y1
        mpy     x0,y1,a                 ; 2 n7 step, an integer in a0
        asr     a
        move    a0,a
        add     y0,a
        move    a,x:(r4+$19)            ; the centre n7 steps on
; ---- the mode's own words ------------------------------------------------
        lua     (r4+$e),r1
        move    x:(r7+$40),a
        asr     #$10,a,a
        cmp     #$1,a                    ; (6-bit immediate)
        beq     mo_bdim
        cmp     #$2,a                    ; (6-bit immediate)
        beq     mo_bflng
; JUNO: ff 1, the rest 0
        move    #>$7fffff,x0
        move    x0,x:(r1)+
        clr     a
        move    a,x:(r1)
        move    #$6,n3                  ; r3's way back from where the mode leaves it
        bra     mo_line
mo_bdim:
; DIM: bd 1, ff 0.25, kc -1, kb 0.5 (OURS: the SDD-320's amounts are
; unpublished; the highpass and the lift's lowpass are one-poles at 200 Hz),
; all x 0.398: the -8 dB trim that levels it with JUNO at the views
        move    #>$039912,x1            ; c200 = 0.0281
        move    x1,x:(r1)+
        move    #>$ffffff,x0
        move    x0,x:(r1)+              ; the flag: -
        move    #>$7c66ed,y1            ; c200' = 1 - c200
        move    y1,x:(r1)+
        move    #>$0cbd4b,x0            ; ff: 0.0995
        move    x0,x:(r1)+
        move    #>$32f52d,x0            ; bd: 0.398
        move    x0,x:(r1)+
        move    #>$cd0ad3,x0            ; kc: -0.398
        move    x0,x:(r1)+
        move    x1,x:(r1)+
        move    y1,x:(r1)+
        move    #>$197a96,x0            ; kb: 0.199
        move    x0,x:(r1)+
        move    #$a,n3
        bra     mo_line
mo_bflng:
; FLNG: bl 0.7071, ff -0.7071 (Dattorro Table 6), both x 0.447, the -7 dB trim
; (the feedback is FDBK's, untrimmed)
        move    #>$d7923a,x0            ; ff
        move    x0,x:(r1)+
        move    #>$1,x0
        move    x0,x:(r1)+              ; the flag: +
        move    (r1)+                   ; the centre's step is there already
        move    y0,a
        add     #>$1000,a
        move    a,x:(r1)                ; the centre + 1 sample
        move    #$3,n3
mo_line:
        bsr     mo_ring
        move    n4,a
        move    x:(r7+$42),x0
        sub     x0,a
        move    a1,n4                   ; the LOFI counter, from -hold up
        lua     (r7+$23),r3
        move    n0,r1
        lua     (r1+$2),r1
        do      n7,>molinz
; the two input low-passes: lpi = c dry + c' lpi
        move    x:(r1)+,x0              ; c
        move    x:(r1)+,x1              ; c'
        move    x:(r0)+,y0              ; dry L
        mpy     y0,x0,a     x:(r3)+,y0  ; lpi L
        mac     x1,y0,a     x:(r0)-,y1  ; dry R
        mpy     x0,y1,b     x:(r3)-,y1  ; lpi R
        mac     y1,x1,b     a,x:(r3)+
        move    x:(r1)+,x0              ; L's slope
        move    b,x:(r3)-
; ---- the swept taps: the delay steps by its slope (mo_knot) and splits into
; i and f; the tap lies between the samples at i and i + 1, blended toward the
; OLDER one (toward the newer it reads i - f and clicks at every integer
; crossing)
        move    x:(r1)+,x1              ; R's slope
        move    x:(r1)+,a
        add     x0,a        x:(r1)-,b
        add     x1,b        a,x:(r1)+   ; L's delay, Q11.12
        asr     #$c,a,a                 ; i in a1, the fraction's bits in a0
        move    b,x:(r1)+               ; R's delay
        asr     #$c,b,b
        move    x:(r1)+,y0              ; $3ff: DLY moves faster than DPTH, so a knob move can
        and     y0,b                    ; carry the delay past the ring; lua wraps one turn only
        and     y0,a        b1,n6
        move    a0,x0
        move    a1,n2
        tfr     x0,a
        lsr     a           b0,b        ; f, Q23
        lua     (r2)-n2,r5              ; -> delay i, L
        lsr     b           a1,y1       ; f L
        lua     (r6)-n6,r4              ; -> delay i, R
        move    b1,x1                   ; f R
        move    y:(r5)-,x0              ; t0 L
        move    y:(r5),a                ; t1 L
        sub     x0,a        y:(r4)-,y0  ; t0 R
        move    y:(r4),b                ; t1 R
        sub     y0,b
        tfr     x0,a        a,x0        ; a = t0, x0 = t1 - t0
        tfr     y0,b        b,y0
        mac     x0,y1,a                 ; tap L
        mac     x1,y0,b     x:(r1)+,x1  ; tap R, and fb
; ---- the lines' input: lpi + fb tap, limited (the loop cannot rail)
        move    x:(r3)+,a   a,y0        ; lpi L, and tap L
        mac     x1,y0,a     x:(r3)+,b  b,y1 ; lpi R, and tap R
        mac     y1,x1,b
        move    a,x0                    ; LIMITING
        move    b,x1                    ; LIMITING
; ---- LOFI, both channels: n4 counts up from -hold; at 0 the latches take the
; new values, else they hold. Nothing but moves from the add to the last tge
        move    n4,a
        move    x:(r1)+,b               ; -hold
        add     #$1,a                   ; (6-bit immediate)
        tge     b,a
        move    x:(r3)+,b               ; latch R
        move    a1,n4
        tge     x1,b
        move    x:(r3)-,a               ; latch L
        tge     x0,a
        move    x:(r1)+,x0              ; the mask
        and     x0,b        b,x:(r3)+
        and     x0,a        a,x:(r3)+
; ---- the lines written, and the wet's low-passes: wo = c tap + c' wo
        move    x:(r1)+,x0  b,y:(r6)+   ; c, and line R
        mpy     y0,x0,a     a,y:(r2)+   ; line L
        mpy     x0,y1,b     x:(r1)+,x1  ; c'
        move    x:(r3)+,y0              ; wo L
        mac     x1,y0,a     x:(r3)-,y1  ; wo R
        mac     y1,x1,b     x:(r1)+,x1  ; ff (DIM: c200)
        move    a,x:(r3)+   a,y0        ; wo L
        move    x:(r1)+,a               ; the mode's flag
        tst     a           b,x:(r3)+  b,y1 ; wo R
; MODEFORK_BEGIN
        beq     mo_ljun
        bmi     mo_ldim
; FLNG: wet = bl fixed + ff wo. Both fixed taps are the centre's run value back,
; so i and f are worked out once; the lines have been written and stepped, so
; the word is the centre plus one sample
        move    x:(r1)+,x0              ; the centre's step
        move    x:(r1),a
        add     x0,a        (r3)-       ; r3 on wo R
        move    a,x:(r1)                ; the fixed taps' delay
        asr     #$c,a,a
        move    n0,r1                   ; -> MIX's step
        move    a1,n2
        move    a1,n6
        move    a0,a
        lsr     a
        lua     (r2)-n2,r5
        move    a1,y1                   ; f
        lua     (r6)-n6,r4
        move    y:(r5)-,x0              ; t0 L
        move    y:(r5),b                ; t1 L
        sub     x0,b        y:(r4)-,y0  ; t0 R
        move    y:(r4),a                ; t1 R
        sub     y0,a
        tfr     x0,b        b,x0
        tfr     y0,a        a,y0
        mac     x0,y1,b     x:(r3)-,x0  ; fixed L ; wo R
        mac     y1,y0,a                 ; fixed R
        move    #>$286dc6,y0            ; bl = 0.7071 x 0.447, the -7 dB trim
        mpy     x1,x0,a     a,y1        ; ff wo R ; fixed R
        mac     y1,y0,a     b,x0        ; fixed L
        mpy     y0,x0,b     x:(r3)-,x0  ; wo L
        mac     x1,x0,b     x:(r0)+,x1  ; wet L ; dry L
        bra     mo_lmix
; MODEFORK_MID
mo_ldim:
; DIM: wet = bd dry + ff wo + kc HP(the other side's wo) + kb LPb(dry); HP is
; x - s with s' = c200 x + c200' s, and LPb the same low-pass
        mpy     y1,x1,a     x:(r3)+,x0  ; L: c200 wo R ; s
        mpy     x1,y0,b     x:(r1)+,x1  ; R: c200 wo L ; c200'
        mac     x1,x0,a     x:(r3)-,x0
        mac     x1,x0,b     x:(r1)+,x1  ; ff
        neg     a           a,x:(r3)+
        neg     b           b,x:(r3)+
        add     y1,a        x:(r0)+,x0  ; hp L ; dry L
        add     y0,b                    ; hp R
        mpy     x1,y0,a     a,y0        ; ff wo L ; hp L
        mpy     y1,x1,b     x:(r1)+,x1 b,y1 ; ff wo R ; bd ; hp R
        mac     x1,x0,a     x:(r0)-,x0  ; dry R
        mac     x1,x0,b     x:(r1)+,x1  ; kc
        move    a1,a                    ; each sum is cut to 24 bits
        mac     x1,y0,a     b1,b
        mac     y1,x1,b     x:(r1)+,x1  ; c200
        mpy     x1,x0,a     a,y0        ; R: c200 dry ; L's sum, cut
        move    x:(r0),x0               ; dry L
        mpy     x1,x0,b     x:(r1)+,x1 b,y1 ; c200' ; R's sum, cut
        move    x:(r3)+,x0              ; lpb R
        mac     x1,x0,a     x:(r3)-,x0  ; lpb L
        mac     x1,x0,b     x:(r1)+,x1  ; kb
        tfr     y1,a        a,x:(r3)+  a,y1
        tfr     y0,b        b,x:(r3)+  b,y0
        move    n0,r1                   ; -> MIX's step
        mac     y1,x1,a                 ; wet R
        mac     x1,y0,b     x:(r0)+,x1  ; wet L ; dry L
        bra     mo_lmix
; MODEFORK_MID
mo_ljun:
; JUNO: wet = ff wo
        move    n0,r1                   ; -> MIX's step
        mpy     x1,y0,b                 ; wet L
        mpy     y1,x1,a     x:(r0)+,x1  ; wet R ; dry L
; MODEFORK_END
mo_lmix:
; ---- MIX, both channels: out = dry + m (wet - dry), the difference halved
        sub     x1,b        x:(r0)-,x0  ; wet - dry, halved below ; dry R
        sub     x0,a        (r3)-n3     ; r3 back at the head of the states
        asr     b           x:(r1)+,x0  ; MIX's step
        asr     a           b,y1
        move    x:(r1),b    a,y0        ; m, the run value
        add     x0,b        x:(r0)+,a   ; dry L
        move    b,x0
        mac     x0,y1,a     x0,x:(r1)+  ; r1 on the stream's first word
        mac     x0,y1,a     x:(r0)-,b   ; dry R
        mac     y0,x0,b
        mac     y0,x0,b     a,x:(r0)+   ; L out
        move    b,x:(r0)+               ; R out: the frame advance, two steps
molinz:
        nop
        move    n0,r1
        move    x:(r7+$42),x0
        move    n4,a
        add     x0,a
        move    a1,n4                   ; the LOFI counter, from 0 again
        move    x:(r1+$1),x0            ; MIX's run value, for the next block
        move    x0,x:(r7+$22)
        bra     mo_unring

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
; ---- the loop --------------------------------------------------------------
; Pointer-addressed. The stream at $48 (r4), read on r1: dbm dbf fb yprev w |
; wet L | dbm dbf fb yprev w | hold mask | MIX's step and run. The walk from
; $25, per channel: bm bf, the two feedback stages, the eight mod stages, the
; LOFI latch. The ramps' states are copied into the walk for the block and
; back after it, y previous ($23/$24) into the stream, the LOFI counter into
; n1. The taps after 2, 4, 6 and 8 mod stages land in $57..$5a (r6 up for L,
; down for R) and r2 reads the one STGS picks: the other three weigh nothing.
;
; The ten allpass stages, y = b0 x + z ; z' = b0 y - x, run three
; instructions a stage with no stall: a holds the next y, b the last z', x
; and y change places in y0 and y1, and x0 = bf, x1 = bm stay put.
        move    r4,r1
        move    x:(r7+$12),x0
        move    x0,x:(r1)+              ; dbm L
        move    x:(r7+$14),x0
        move    x0,x:(r1)+              ; dbf L
        move    x:(r7+$1a),y1
        move    y1,x:(r1)+              ; fb
        move    x:(r7+$23),x0
        move    x0,x:(r1)+              ; y previous L
        move    #>$65ac8c,y0            ; 0.794: the -2 dB trim
        move    y0,x:(r1)+              ; w
        move    (r1)+                   ; wet L
        move    x:(r7+$16),x0
        move    x0,x:(r1)+              ; dbm R
        move    x:(r7+$18),x0
        move    x0,x:(r1)+              ; dbf R
        move    y1,x:(r1)+              ; fb
        move    x:(r7+$24),x0
        move    x0,x:(r1)+              ; y previous R
        move    y0,x:(r1)+              ; w
        move    x:(r7+$42),x0
        move    x0,x:(r1)+              ; hold
        move    x:(r7+$45),x0
        move    x0,x:(r1)+              ; mask
        bsr     mo_mset                 ; MIX's step and run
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
        move    x:(r7+$41),a
        move    a1,n1
; STGS on DLY: which tap is the wet, 2 / 4 / 6 / 8 stages by quarters
        move    x:(r6+$2),a             ; DLY (page-1 slot 2)
        and     #>$7f0000,a
        asr     #$15,a,a                ; DLY >> 5: 0..3
        lua     (r4+$f),r2              ; the taps
        move    a1,n2
        move    a1,x0
        move    x0,a
        asl     a
        neg     a
        move    (r2)+n2                 ; r2 -> L's
        add     #$3,a                   ; (6-bit immediate)
        move    a1,n2                   ; R's, 3 - 2 x the pick from there
        lua     (r4+$f),r6              ; (the page is read: r6 is free)
        move    #$2,n3
        move    #$4,n5
        move    #>$ffffff,m2
        move    #>$ffffff,m6
        move    r4,r1
        do      n7,>mophsz
        lua     (r7+$25),r3             ; the states read
        lua     (r7+$27),r5             ; and written back, two stages behind
; ===== channel L =====
        move    x:(r1)+,x0              ; dbm
        move    x:(r3)+,a               ; bm
        add     x0,a        x:(r1)+,x0  ; dbf
        move    x:(r3)-,b               ; bf
        add     x0,b        a,x1        ; bm, stepped (limited)
        move    x:(r0)+,a               ; dry L
        asr     a           x1,x:(r3)+  ; x/2: the chain runs at HALF scale
        move    x:(r1)+,y1              ; fb          (an allpass cascade peaks
        move    x:(r1),y0               ; y previous  above its input; the stores
        mac     y1,y0,a     b,x0        ; u = x/2 + fb * yprev ; bf    clamp at 1)
        move    x0,x:(r3)+
        move    x:(r3)+,a   a,y0        ; z1 ; y0 = u
        mac     y0,x0,a                 ; y1
        move    x:(r3)+,a   a,y1        ; z2 ; y1
        mac     x0,y1,a                 ; y2
        mpy     x0,y1,b                 ; bf y1
        sub     y0,b        x:(r3)+,a  a,y0 ; z1' ; z3 ; y2
        mac     x1,y0,a     y0,x:(r1)+  ; y3 ; the feedback section's output
        mpy     y0,x0,b     b,x:(r5)+   ; bf y2 ; z1'
        sub     y1,b        x:(r3)+,a  a,y1 ; z2' ; z4 ; y3
        mac     y1,x1,a                 ; y4
        mpy     y1,x1,b     b,x:(r5)+   ; bm y3 ; z2'
        sub     y0,b        x:(r3)+,a  a,y0 ; z3' ; z5 ; y4
        mac     x1,y0,a     y0,x:(r6)+  ; y5 ; the tap after 2 stages
        mpy     x1,y0,b     b,x:(r5)+   ; bm y4 ; z3'
        sub     y1,b        x:(r3)+,a  a,y1 ; z4' ; z6 ; y5
        mac     y1,x1,a                 ; y6
        mpy     y1,x1,b     b,x:(r5)+   ; bm y5 ; z4'
        sub     y0,b        x:(r3)+,a  a,y0 ; z5' ; z7 ; y6
        mac     x1,y0,a     y0,x:(r6)+  ; y7 ; the tap after 4 stages
        mpy     x1,y0,b     b,x:(r5)+   ; bm y6 ; z5'
        sub     y1,b        x:(r3)+,a  a,y1 ; z6' ; z8 ; y7
        mac     y1,x1,a                 ; y8
        mpy     y1,x1,b     b,x:(r5)+   ; bm y7 ; z6'
        sub     y0,b        x:(r3)+,a  a,y0 ; z7' ; z9 ; y8
        mac     x1,y0,a     y0,x:(r6)+  ; y9 ; the tap after 6 stages
        mpy     x1,y0,b     b,x:(r5)+   ; bm y8 ; z7'
        sub     y1,b        x:(r3)+,a  a,y1 ; z8' ; z10 ; y9
        mac     y1,x1,a                 ; y10
        mpy     y1,x1,b     b,x:(r5)+   ; bm y9 ; z8'
        sub     y0,b        a,y0        ; z9' ; y10
        mpy     x1,y0,b     b,x:(r5)+   ; bm y10 ; z9' stored
        sub     y1,b        y0,x:(r6)   ; z10' ; the tap after 8
        move    x:(r1)+,x0              ; the taps' weight
        move    x:(r2),y1               ; the tap STGS picks
        mpy     x0,y1,a     b,x:(r5)+   ; z10' stored
        asl     a           (r3)+n3     ; back to full scale ; r3 -> R's ramps
        move    (r5)+n5                 ; r5 -> R's first state
        move    a,x:(r1)+               ; wet L (limited)
; ===== channel R =====
        move    x:(r1)+,x0              ; dbm
        move    x:(r3)+,a               ; bm
        add     x0,a        x:(r1)+,x0  ; dbf
        move    x:(r3)-,b               ; bf
        add     x0,b        a,x1        ; bm, stepped (limited)
        move    x:(r0)-,a               ; dry R
        asr     a           x1,x:(r3)+  ; x/2: the chain runs at HALF scale
        move    x:(r1)+,y1              ; fb          (an allpass cascade peaks
        move    x:(r1),y0               ; y previous  above its input; the stores
        mac     y1,y0,a     b,x0        ; u = x/2 + fb * yprev ; bf    clamp at 1)
        move    x0,x:(r3)+
        move    x:(r3)+,a   a,y0        ; z1 ; y0 = u
        mac     y0,x0,a                 ; y1
        move    x:(r3)+,a   a,y1        ; z2 ; y1
        mac     x0,y1,a                 ; y2
        mpy     x0,y1,b                 ; bf y1
        sub     y0,b        x:(r3)+,a  a,y0 ; z1' ; z3 ; y2
        mac     x1,y0,a     y0,x:(r1)+  ; y3 ; the feedback section's output
        mpy     y0,x0,b     b,x:(r5)+   ; bf y2 ; z1'
        sub     y1,b        x:(r3)+,a  a,y1 ; z2' ; z4 ; y3
        mac     y1,x1,a                 ; y4
        mpy     y1,x1,b     b,x:(r5)+   ; bm y3 ; z2'
        sub     y0,b        x:(r3)+,a  a,y0 ; z3' ; z5 ; y4
        mac     x1,y0,a     y0,x:(r6)-  ; y5 ; the tap after 2 stages
        mpy     x1,y0,b     b,x:(r5)+   ; bm y4 ; z3'
        sub     y1,b        x:(r3)+,a  a,y1 ; z4' ; z6 ; y5
        mac     y1,x1,a                 ; y6
        mpy     y1,x1,b     b,x:(r5)+   ; bm y5 ; z4'
        sub     y0,b        x:(r3)+,a  a,y0 ; z5' ; z7 ; y6
        mac     x1,y0,a     y0,x:(r6)-  ; y7 ; the tap after 4 stages
        mpy     x1,y0,b     b,x:(r5)+   ; bm y6 ; z5'
        sub     y1,b        x:(r3)+,a  a,y1 ; z6' ; z8 ; y7
        mac     y1,x1,a                 ; y8
        mpy     y1,x1,b     b,x:(r5)+   ; bm y7 ; z6'
        sub     y0,b        x:(r3)+,a  a,y0 ; z7' ; z9 ; y8
        mac     x1,y0,a     y0,x:(r6)-  ; y9 ; the tap after 6 stages
        mpy     x1,y0,b     b,x:(r5)+   ; bm y8 ; z7'
        sub     y1,b        x:(r3)+,a  a,y1 ; z8' ; z10 ; y9
        mac     y1,x1,a                 ; y10
        mpy     y1,x1,b     b,x:(r5)+   ; bm y9 ; z8'
        sub     y0,b        a,y0        ; z9' ; y10
        mpy     x1,y0,b     b,x:(r5)+   ; bm y10 ; z9' stored
        sub     y1,b        y0,x:(r6)   ; z10' ; the tap after 8
        move    x:(r1)+,x0              ; the taps' weight
        move    x:(r2+n2),y1            ; the tap STGS picks
        mpy     x0,y1,a     b,x:(r5)+   ; z10' stored
        asl     a           x:(r1)+,x0  ; back to full scale ; the hold length
; ---- LOFI on the wet, both channels: one counter, one compare; each latch
; takes the new value when the count wraps, else holds.
        move    n1,b
        add     #$1,b                   ; (6-bit immediate)
        cmp     x0,b        #0,x0       ; the cmp reads the old x0, the move then zeroes it
        tge     x0,b                    ; nothing but moves from the cmp to the last tge
        move    a,y0                    ; wet R (limited)
        move    b1,n1
        move    x:(r4-$17),b            ; latch L ($31)
        move    x:(r4+$5),y1            ; wet L
        tge     y1,b
        move    x:(r5),a                ; latch R ($3f)
        tge     y0,a
        move    b,x:(r4-$17)
        move    a,x:(r5)
        move    x:(r1)+,x0              ; the mask
; ---- MIX, both channels: out = dry + m (wet - dry), the difference halved
        and     x0,b        x:(r0)+,x1  ; wet L ; dry L
        and     x0,a        x:(r0)-,x0  ; wet R ; dry R
        sub     x1,b
        sub     x0,a
        asr     b           x:(r1)+,x0  ; MIX's step
        asr     a           b,y1
        move    x:(r1),b    a,y0        ; m, the run value
        add     x0,b        x:(r0)+,a   ; dry L
        move    b,x0
        mac     x0,y1,a     x0,x:(r1)
        mac     x0,y1,a     x:(r0)-,b   ; dry R
        mac     y0,x0,b
        mac     y0,x0,b     a,x:(r0)+   ; L out
        move    r4,r1
        move    b,x:(r0)+               ; R out: the frame advance, two steps
mophsz:
        nop
        move    x:(r4+$e),x0           ; MIX's run value, for the next block
        move    x0,x:(r7+$22)
        move    x:(r7+$25),x0
        move    x0,x:(r7+$11)
        move    x:(r7+$26),x0
        move    x0,x:(r7+$13)
        move    x:(r7+$33),x0
        move    x0,x:(r7+$15)
        move    x:(r7+$34),x0
        move    x0,x:(r7+$17)
        move    x:(r4+$3),x0            ; y previous, L and R
        move    x0,x:(r7+$23)
        move    x:(r4+$9),x0
        move    x0,x:(r7+$24)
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
; Pointer-addressed. The stream at $48 on r1: the steps of period, polarity
; and gain | period - 2, polarity, h0, h1, gain (n1 = 3 hops polarity to gain
; and back, so R reads them again) | hold mask trim | MIX's step and run ($48..
; $54). The states on r3 from $23: x1 x2 of L, x1 x2 of R, latch L, latch R.
; r2/r6 = the lines' write cells, each a modulo-1024 ring; r5 the read, i - 1
; back for xm1 (the FIR's own sample of delay is the other 1 of the 2). Both
; strings read at one delay, so i and f are worked out once. n4 = the LOFI
; counter.
; period - 2, the polarity and the gain are RUN values stepped once per
; sample 1/1024 of the way to this block's.
        move    r7,r3
        move    #$48,n3
        move    (r3)+n3                 ; the steps
        lua     (r3+$3),r1              ; the run values
        move    x:(r7+$1e),a
        sub     #>$2000,a               ; period - 2
        move    a,y1
        bsr     mo_rset
        move    x:(r7+$1d),y1
        bsr     mo_rset                 ; the polarity: through 0, not a flip
        move    x:(r7+$1b),x0
        move    x0,x:(r1)+              ; h0
        move    x:(r7+$1c),x0
        move    x0,x:(r1)+              ; h1
        move    x:(r7+$1a),y1
        bsr     mo_rset                 ; the gain
        move    x:(r7+$42),x0
        move    x0,x:(r1)+
        move    x:(r7+$45),x0
        move    x0,x:(r1)+
        move    #>$2026f3,x0            ; 0.251, the -12 dB output trim
        move    x0,x:(r1)+
        bsr     mo_mset                 ; MIX's step and run
        move    #>$1,x0
        move    x0,x:(r7+$43)           ; primed
        bsr     mo_ring
        move    r4,r1
        lua     (r7+$23),r3
        move    #$3,n1
        move    #$2,n3
        do      n7,>mocmbz
; period, polarity and gain, each stepped: the R string reads the same words
        move    x:(r1)+,x0              ; the period's step
        move    x:(r1)+,x1              ; the polarity's
        move    x:(r1)+,y0              ; the gain's
        move    x:(r1),a
        add     x0,a
        move    a,x:(r1)+               ; period - 2, Q11.12
        move    x:(r1),b
        add     x1,b
        asr     #$c,a,a                 ; i in a1, the fraction's bits in a0
        move    b,x:(r1)+n1             ; the polarity
        move    x:(r1),b
        add     y0,b
        move    a1,n2
        move    b,x:(r1)-n1             ; the gain
        move    a0,b
        lsr     b                       ; f, Q23
        lua     (r2)-n2,r5              ; -> xm1 L, i back from the write cell
        move    a1,n6
        move    b1,y1                   ; f, both channels
; ===== channel L: the 4-point Hermite read (stmlib's ReadHermite) =====
        move    y:(r5)-,x1              ; xm1; each next index is the last - 1
        move    y:(r5)-,a               ; x0
        sub     x1,a        a,x0       y:(r5)-,b ; x0 kept for the end ; x1
        asr     #$5,a,a                 ; e = x0 - xm1, each difference / 32
        sub     x0,b        b,y0
        move    a,x1        y:(r5),a    ; e ; x2
        asr     #$5,b,b                 ; g = x1 - x0
        sub     y0,a
        asr     #$5,a,a                 ; h = x2 - x1
        sub     b,a
        sub     b,a
        add     x1,a                    ; a/16 = e - 2g + h
        tfr     x1,a        a,y0
        sub     b,a                     ; e - g
        add     y0,a                    ; b/16 = a/16 + (e - g)
        add     x1,b                    ; c/16 = e + g
        mpy     y1,y0,a     a1,x1       ; a f /16 ; b/16
        sub     x1,a
        move    x:(r1)+,y0              ; the polarity
        move    a,x1
        mac     y1,x1,b                 ; (a f - b) f + c
        move    b,x1
        mpy     y1,x1,a     x:(r0)+,b   ; (..) f ; dry L
        asl     #$4,a,a                 ; x 16
        add     x0,a                    ; + x0: the read
; ---- the string: s = +-read + x, the FIR, the gain, the line write
        move    x:(r3)+,x1              ; x1
        move    a,x0
        mac     y0,x0,b     x:(r3),a    ; s ; x2
        move    x1,x:(r3)-              ; x2 <- x1
        move    b,x0                    ; s (limited)
        add     x0,a        x0,x:(r3)+n3 ; x1 <- s
        asr     a           x:(r1)+,y0  ; h0
        mpy     x1,y0,b     a,x0        ; (s + x2)/2
        move    x:(r1)+,y0              ; h1
        mac     y0,x0,b
        mac     y0,x0,b     x:(r1)-n1,y0 ; the FIR's output ; the gain
        lua     (r6)-n6,r5              ; -> xm1 R
        move    b,x0
        mpy     y0,x0,a                 ; the ring is written clean: LOFI is on the wet in COMB,
        move    a,y:(r2)                ; as in PHSR
; ===== channel R: the 4-point Hermite read (stmlib's ReadHermite) =====
        move    y:(r5)-,x1              ; xm1; each next index is the last - 1
        move    y:(r5)-,a               ; x0
        sub     x1,a        a,x0       y:(r5)-,b ; x0 kept for the end ; x1
        asr     #$5,a,a                 ; e = x0 - xm1, each difference / 32
        sub     x0,b        b,y0
        move    a,x1        y:(r5),a    ; e ; x2
        asr     #$5,b,b                 ; g = x1 - x0
        sub     y0,a
        asr     #$5,a,a                 ; h = x2 - x1
        sub     b,a
        sub     b,a
        add     x1,a                    ; a/16 = e - 2g + h
        tfr     x1,a        a,y0
        sub     b,a                     ; e - g
        add     y0,a                    ; b/16 = a/16 + (e - g)
        add     x1,b                    ; c/16 = e + g
        mpy     y1,y0,a     a1,x1       ; a f /16 ; b/16
        sub     x1,a
        move    x:(r1)+,y0              ; the polarity
        move    a,x1
        mac     y1,x1,b                 ; (a f - b) f + c
        move    b,x1
        mpy     y1,x1,a     x:(r0)-,b   ; (..) f ; dry R
        asl     #$4,a,a                 ; x 16
        add     x0,a                    ; + x0: the read
; ---- the string: s = +-read + x, the FIR, the gain, the line write
        move    x:(r3)+,x1              ; x1
        move    a,x0
        mac     y0,x0,b     x:(r3),a    ; s ; x2
        move    x1,x:(r3)-              ; x2 <- x1
        move    b,x0                    ; s (limited)
        add     x0,a        x0,x:(r3)+n3 ; x1 <- s
        asr     a           x:(r1)+,y0  ; h0
        mpy     x1,y0,b     a,x0        ; (s + x2)/2
        move    x:(r1)+,y0              ; h1
        mac     y0,x0,b
        mac     y0,x0,b     x:(r1)+,y0  ; the FIR's output ; the gain
        move    b,x0
        mpy     y0,x0,a     x:(r1)+,x0  ; the hold length
; ---- LOFI on the wet, both channels: one counter, one compare; each latch
; takes the new value when the count wraps, else holds. A held stair fed back
; through the Hermite read overshoots, and the loop's gain passed 1
; (full-scale self-oscillation from LOFI 16, modulation_ref.py).
        move    n4,b
        add     #$1,b                   ; (6-bit immediate)
        cmp     x0,b        #0,x0       ; the cmp reads the old x0, the move then zeroes it
        tge     x0,b                    ; nothing but moves from the cmp to the last tge
        move    a,x1        a,y:(r6)+   ; wet R ; line R
        move    y:(r2)+,y1              ; wet L, back from its line
        move    b1,n4
        move    x:(r3)+,b               ; latch L
        tge     y1,b
        move    x:(r3),a                ; latch R
        tge     x1,a
        move    x:(r1)+,x0              ; the mask
        move    a,x:(r3)-
        and     x0,b        b,x:(r3)-n3
        and     x0,a        x:(r1)+,y1  ; the -12 dB output trim: 0.251
        move    b,x0
        mpy     x0,y1,b     a,x0
        mpy     x0,y1,a     x:(r0)+,x1  ; dry L
; ---- MIX, both channels: out = dry + m (wet - dry), the difference halved
        sub     x1,b        x:(r0)-,x0  ; wet - dry, halved below ; dry R
        sub     x0,a        (r3)-n3     ; r3 back at x1 L
        asr     b           x:(r1)+,x0  ; MIX's step
        asr     a           b,y1
        move    x:(r1),b    a,y0        ; m, the run value
        add     x0,b        x:(r0)+,a   ; dry L
        move    b,x0
        mac     x0,y1,a     x0,x:(r1)
        mac     x0,y1,a     x:(r0)-,b   ; dry R
        mac     y0,x0,b
        mac     y0,x0,b     a,x:(r0)+   ; L out
        move    r4,r1
        move    b,x:(r0)+               ; R out: the frame advance, two steps
mocmbz:
        nop
        move    x:(r4+$c),x0            ; MIX's run value, for the next block
        move    x0,x:(r7+$22)
        bra     mo_unring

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
; mo_mset -- MIX's step into the stream at r1 and its run value ($22) after
; it (mo_rset). Clobbers a, b, x0, x1, y1, r1, r3.
; ---------------------------------------------------------------------------
mo_mset:
        move    x:(r7+$22),x0
        move    r1,r3
        move    (r1)+
        move    x0,x:(r1)
        move    x:(r7+$00),y1           ; MIX
        bsr     mo_rset
        rts

; ---------------------------------------------------------------------------
; mo_ring -- the two lines as rings: r2 and r6 on this block's first write
; cells (one past the last block's), m2 m4 m5 m6 = $3ff (every FX1 base is
; 1024-aligned, DSP.md's table), n4 = the LOFI counter. $20 moves on to the
; block's last write phase. Clobbers a, x0, n2, n6.
; mo_unring -- jumped to after the loop: the modulos back to linear, the
; counter saved.
; ---------------------------------------------------------------------------
mo_ring:
        move    x:(r7+$0e),r2
        move    #>$ffffff,m2
        move    x:(r7+$20),a            ; 0..1023, so phase + 1 is 1..1024: a2 = 0
        add     #$1,a                   ; (6-bit immediate)
        and     #>$3ff,a
        move    a1,n2
        move    #>$400,n6
        move    n7,x0
        add     x0,a        (r2)+n2
        sub     #$1,a                   ; (6-bit immediate)
        and     #>$3ff,a
        move    a1,x:(r7+$20)
        move    r2,r6
        move    #>$ffffff,m6
        move    x:(r7+$41),a
        move    a1,n4
        move    (r6)+n6
        move    #>$3ff,m2
        move    #>$3ff,m4
        move    #>$3ff,m5
        move    #>$3ff,m6
        rts
mo_unring:
        move    #>$ffffff,m2
        move    #>$ffffff,m4
        move    #>$ffffff,m5
        move    #>$ffffff,m6
        move    n4,a
        move    a1,x:(r7+$41)           ; the LOFI counter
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
        move    x:(r1+$2),b             ; the delay now (moves keep the flags)
        teq     a,b                     ; the first block: on the end
        sub     b,a
        add     #$8,a                    ; rounded: a floor leaves the walk 8 LSB short on average (6-bit immediate)
        asr     #$4,a,a                 ; the slope per sample
        move    #$2,n1
        move    a,x:(r1)+n1
        move    b,x:(r1)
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
; LOFI: the wet held and masked. One counter (n4, PHSR n1) and one compare for
; both channels; each latch takes the new value when the count wraps. The mask
; keeps bit 23, so a2 stays consistent through the and and the store does not
; saturate. Applied at the LINE WRITE in the line modes (the line is clocked
; coarse and the taps read through the stairs) and on the wet in PHSR, which
; has no line, and in COMB, whose ring stays clean.
;
; MIX: out = dry + m (wet - dry), with the difference halved and two macs, so
; it needs no shift after the product.
; ---------------------------------------------------------------------------
