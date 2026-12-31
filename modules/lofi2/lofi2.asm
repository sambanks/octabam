; ---------------------------------------------------------------------------
; LOFI2 -- one modulator, then sample-rate and bit reduction.
;
; Ring mod OR stereo frequency shifter, then SRR and BRR, then a high-shelf
; cut. All three are our own code, measured against stock LO-FI where it has
; the same control. The chain is
;   dry -> modulator -> MIX -> SRR -> BRR -> LPF -> out:
; the hold and the crush see the MODULATED signal, so the reduction aliases
; the ring output rather than the dry. MIX is the MODULATOR's depth and sits
; before the reduction pair, so SRR and BRR are live at MIX=0 -- see the MIX
; block below.
;
; All three MODE positions are implemented: 0 runs the ring block, 1 and 2 run
; the shifter, DOWN with the carrier running backwards. The two modulators are mutually
; exclusive and each is skipped by a forward branch.
;
; Same contract as ripple_svf.asm / warp_fold.asm / character.asm: a per-track
; INSERT reading x:(r0) / x:(r0+n0) and writing back in place, n7 frames, no
; bus, no absolute Y, all state in this instance's r7 block.
;
; ---- knobs ----------------------------------------------------------------
;   p0 FREQ   carrier frequency, EXPONENTIAL, six octaves from RANGE's base
;   p1 MIX    modulator depth only: crossfades ring/shift against dry.
;             SRR and BRR run after it and are LIVE AT MIX=0.
;   p2 FDBK   SHIFT: feedback, the f/f+d/f+2d ladder
;        GAIN   RING: makeup gain on the ring product, 2^(k/64): 0 dB at 0,
;             +6 dB at 64, +11.9 dB at 127 (the panel renames the slot per
;             MODE; one knob word, read per mode)
;   p3 SRR    sample-rate reduction, a fractional hold at stock LO-FI's
;             measured rates: 44,100 Hz at 0 down to 3,564 Hz at 127
;   p4 BRR    bit depth: our own round-to-nearest quantiser, a continuous
;             step exponent from our own table, gliding per sample
;   p5 LPF    high-shelf cut, LAST in the chain: our own first-order shelf,
;             -12 dB above a corner swept exponentially from 100 Hz (0)
;             to 16 kHz (126); 127 takes it out of circuit, bit for bit
;   p6 RANGE  MODE-DEPENDENT base: RING 2 Hz / 60 Hz (MF-102), SHIFT 2 Hz /
;             31.25 Hz (Bode 1630) -- knob field of r6+$c
;   p8 MODE   0 RING, 1 SHIFT DOWN, 2 SHIFT UP -- knob field of r6+$d
;   p10 AMPH  ring carrier L/R phase offset, BIPOLAR: -90..+88.6 deg, 0 at
;             the knob's centre (64); + puts R ahead, - puts L ahead. Knob
;             field of r6+$e
;
; The pass-by-pass engine is Jannik Assfalg's (Modwerk, repeat98/modwerk,
; LOFI2 0.1.2, MIT), on Bryan T's arithmetic: the output is the same, bit for bit.
;
; CYCLES_STAGE_LOOPS
; ---- how it runs -----------------------------------------------------------
; Each stage is its own pass over the block, in place in the track's buffer,
; with its values in registers: the MODE duck and MIX, the modulator with
; the MIX crossfade, SRR, BRR, LPF. The arithmetic of every sample is that
; of the one-loop engine it replaced, so the output is the same to the last
; bit (724 renders of both compared, README.md). Blocks hold at most 16
; samples (the OS's frame, a trig split makes two shorter ones): $00-$2f has
; room for no more.
;
; ---- r7 slots -------------------------------------------------------------
;   per block:
;     $00-$2f  16 x [cos, sin, depth]: the oscillator, once for both channels,
;              and m*(1-e), MIX times the MODE duck
;     $3f      the block's first sample (r0)   $79  the ptable's base
;     $7a-$7c  RING: phase, carrier step, GAIN/4 as the first sample wants them
;   persistent, the glides' values in use:
;     $30 MIX   $31 GAIN/4   $32 fdbk   $33 amph offset   $34 LPF c
;     $35 LPF kd   $36 carrier step   $37 SRR rate   $38 BRR E
;   persistent:
;     $39 duck depth e, 0 = none .. $7fffff = wet fully out
;     $3a running mode: the mode actually playing
;     $3b carrier phase   $3c SRR phase   $3d/$3e held L/R
;     $40-$67  the Hilbert chains, a ring of 40 words (m1 = m2 = $27)
;     $68/$69 lastwet L/R (the feedback tap)
;     $6a-$70 the chains' coefficients, A1..A3 and B0..B3 (init writes them)
;     $71-$73 the shelf's x[n-1], ap[n-1] and dropped bits, L   $74-$76 R
;     $77/$78 the ring's two pointers
;   free: $7d-$83
; The ring needs its base on a multiple of 64: every instance's r7 block
; starts on a multiple of 256 (X:$6000 + $100*k).
;   $84..$8a is host-owned: nothing there survives across calls, and
;   LOFI2 uses none of it (CHIP.md section 5).
; ---- boot garbage --------------------------------------------------------
; `init` zeroes $00..$83 from r7, as stock LO-FI's own init does
; (verify_dirty_state). Beyond that, the state tolerates garbage:
;   * carrier phase: any value is a legal phase, and A1 extraction wraps it.
;   * held pair: at worst one wrong sample before the first latch.
;   * SRR phase: init zeroes it, and it stays in 0 .. 1.0 by construction.
;
; dsp_asm encodes SIGNED only the operand orders x0,y1  y0,x0  y1,x1  x1,x0
; x1,y0  y1,y0 (every other one becomes mpysu or macsu, silently), so those
; are the only ones here. AND and ASL leave
; A2 STALE and a store would then saturate, so every value passing through one
; leaves via a1 into a clean register first.
; ---------------------------------------------------------------------------

init:
; ---- every slot to zero (verify_dirty_state; AGENTS.md "a persistent slot
; that init does not clear"). r5, never r1: the FX1 dispatcher keeps the
; effect id in r1 across this call (verify_init_regs). $00..$83 is the whole
; block, so no per-slot census can go stale. The smoothed shelf coefficient
; at $34 starts at 0 and glides to its target over the first few hundred
; samples, which on silence produces nothing.
        clr     a
        move    r7,r5
        move    #>$ffffff,m5
        do      #$84,>lfiniz
        move    a,x:(r5)+
lfiniz:
        nop
; start fully ducked: the first block takes the knob's MODE and fades the
; wet in over the duck's 5 ms instead of starting it with a step
        move    #>$7fffff,x0
        move    x0,x:(r7+$39)
; SRR's rate starts at 1.0 (a latch every sample) and glides to the knob's
        move    #$40,x0
        move    x0,x:(r7+$37)
; the ring's pointers: r1 where chain A starts, r2 on chain A's last output,
; one sample back
        move    r7,r5
        move    #$42,n5
        nop
        nop
        nop
        move    (r5)+n5
        move    r5,x:(r7+$77)
        move    #$1a,n5
        nop
        nop
        nop
        move    (r5)+n5
        move    r5,x:(r7+$78)
        move    #$e,n5
        nop
        nop
        nop
        move    (r5)+n5
; the sections' c = a^2 (A0's, 0.4794008348558, is in the loop)
        move    #>$7027ed,x0            ; A1  0.8762184935393
        move    x0,x:(r5)+
        move    #>$7d0126,x0            ; A2  0.9765975895082
        move    x0,x:(r5)+
        move    #>$7fae0e,x0            ; A3  0.9974992559355
        move    x0,x:(r5)+
        move    #>$14b481,x0            ; B0  0.1617584983677
        move    x0,x:(r5)+
        move    #>$5dd3e4,x0            ; B1  0.7330289323415
        move    x0,x:(r5)+
        move    #>$790138,x0            ; B2  0.9453497003291
        move    x0,x:(r5)+
        move    #>$7ecbf4,x0            ; B3  0.9905991566845
        move    x0,x:(r5)+
        rts

proc:
        move    #>$ffffff,x0            ; linear, whatever the effect
        move    x0,m1                   ; before us left in them
        move    x0,m3
        move    x0,m4
        move    x0,m5
        move    r0,x:(r7+$3f)

; ---- the MODE duck --------------------------------------------------------
; A MODE change swaps one modulator for an unrelated one (or reverses the
; carrier, UP <-> DOWN),
; a step in the output. So the wet is ducked to dry over 5 ms, the running
; mode switches only once it is fully out, and the wet comes back over 5 ms.
; Only the running mode ($3a) reaches the tests below, never the knob. The
; switch waits for a block boundary, so the wet may sit out for up to one
; block (16 samples) longer. MIX then runs at m*(1-e), exactly m when e = 0.
; DOWN runs the carrier backwards (see FREQ). The step in use takes the new
; mode's sign here, so a MODE change never glides the carrier through 0 Hz.
        move    x:(r6+$d),a             ; MODE, slot 8, knob field
        and     #>$7f0000,a
        move    x:(r7+$39),b            ; e
        move    a1,y0
        sub     #>$7fff00,b             ; >= 0: fully ducked
        move    x:(r7+$3a),a            ; the running mode
        bmi     lf_run
        move    y0,x:(r7+$3a)           ; take the knob's
        move    x:(r7+$36),b
        abs     b
        tfr     y0,a
        cmp     #>$10000,a              ; MODE 1 = DOWN?
        bne     lf_fwd
        neg     b
lf_fwd:
        move    b,x:(r7+$36)
lf_run:
        cmp     y0,a                    ; Z when they agree
        move    #>$949c,b               ; +1/220.5 a sample: duck
        move    #>$ff6b64,x0            ; -1/220.5 a sample: recover
        teq     x0,b

; ---- the glides ----------------------------------------------------------
; Each continuous knob but BRR's E (which keeps the per-sample one-pole, in
; its loop) glides toward its target as a one-pole at the block rate (63/64 a
; sample over 16 samples, the per-sample glide's own rate), spread over the
; block as a linear ramp: the step is worked out once per block and the loops
; only add it. Written out at each knob ("glide:"), a call would cost more
; than it saves. In: a = target, b = the value in use. Out: x1 = the
; per-sample step, (target - in use) * K with K = (1 - (63/64)^16) / 16, so a
; full block moves it as far as sixteen samples of the 1/64 one-pole would;
; b = the value in use, snapped onto the target when the step rounds to
; nothing (within about 72 LSB below it; from above the step is at least -1,
; so it walks down and snaps once it lands under), so 0, unity and the LPF
; bypass are exact. The difference reaches +-2 (c is signed), so it is halved
; and K doubled ($39052). The OR sets Z from the step's 24 bits alone, as a
; reload through a register would; it leaves y1 and x0 alone.

; ---- MIX and the duck: the depth m*(1-e) of every sample -----------------
        move    x:(r6+$1),a             ; m = MIX, value<<16
        and     #>$7fff00,a             ; the knob AND its LFO fraction (bits 15-8)
        move    b,y1                    ; the duck's step
        move    x:(r7+$30),b
        move    a,y0                    ; glide: MIX
        sub     b,a
        asr     a
        move    a,x1
        mpyi    #>$39052,x1,a
        or      #>$0,a
        teq     y0,b
        move    a1,x1
        move    x:(r7+$39),a
        lua     (r7+$2),r5
        add     y1,a
        move    #$3,n5
        bgt     lf_ducks
        clr     a                       ; no duck, and none this block: m alone
        move    a,x:(r7+$39)
        add     x1,b
        do      n7,>lf_flatz            ; CYCLES duck/still 1
        add     x1,b          b,x:(r5)+n5
lf_flatz:
        sub     x1,b
        move    b,x:(r7+$30)
        bra     lf_carr
; e moves one step a sample toward its target, floored at 0 by tmi, capped
; near 1 by the move's limiter; the depth is m - m*e, exactly m at e = 0
lf_ducks:
        move    x:(r7+$39),y0           ; e
        move    b,r3                    ; m
        move    x1,n3
        move    y1,x1                   ; e's step
        move    #$0,x0
        do      n7,>lf_duckz            ; CYCLES duck/fade 1
        tfr     y0,b          (r3)+n3
        add     x1,b          r3,y1
        tmi     x0,b
        tfr     y1,a          b,y0
        mac     -y1,y0,a
        move    a,x:(r5)+n5
lf_duckz:
        move    y0,x:(r7+$39)
        move    r3,x:(r7+$30)

; ---- FREQ -> carrier step, SIX OCTAVES, EXPONENTIAL ----------------------
; The MF-102's ranges are 2-130 Hz and 60-4000 Hz, both six octaves, so the
; taper is exponential -- constant cents per degree of rotation. Neither
; BodeShift nor Character has this; both use squared tapers, which cramp the
; bottom of a carrier knob and coarsen the top.
;
; step is WarpFold's convention: the phase spans the full 24 bits as one
; cycle, so a Q23 value of 1.0 is half a cycle and step = 2*f/fs.
;   base step, f=0:  LOW  2 Hz -> $0002f9      HIGH 60 Hz -> $00593d
;
; ⚠️ NO ZERO. FREQ=0 is the base frequency, not silence. Character's
; "skip the multiply at step 0" gate does not apply and the cycle count must
; assume the carrier always runs.
; The base depends on MODE as well as RANGE, because the two effects have
; different ancestors. RING follows the MF-102: 2-130 Hz and 60-4000 Hz.
; SHIFT follows the Bode 1630, whose exponential scale is 2 Hz to 2 kHz --
; so LOW keeps the same 2 Hz floor and HIGH starts at 31.25 Hz, six octaves
; from which is exactly 2000 Hz. The 1630's four LINEAR scales are
; deliberately not offered: MODE already picks the direction they exist for.
;
; t = 0.75 * knob, so the six octaves land in bits 22..20 (integer) and the
; rest is the fraction. The knob word IS knob/128, so t = 6*knob/128 / 8.
; The knob's LFO fraction (bits 15-8) is KEPT: one knob step is 6/128 of an
; octave, 56 cents, so an LFO on FREQ needs the bits between the steps.
lf_carr:
        move    x:(r6+$0),a
        and     #>$7fff00,a             ; the knob AND its fraction
        move    a1,x0
        mpyi    #>$600000,x0,a          ; t = 0.75 * knob
        asr     #$14,a,b
        and     #>$0fffff,a             ; f = fractional octave, back to [0,1)
        move    b1,y0                   ; n = whole octaves, 0..5
        asl     #$3,a,a
; h = 2^f / 2, quadratic: 0.5 + f*(0.328125 + f*0.171875). Halved because
; 2^f reaches 2.0, which Q23 cannot hold; the octave shift below puts it
; back. The coefficients sum to exactly 1.0 so h(1) = 1.0 exactly and the
; octave boundaries are seamless. Worst-case error is about 5 cents near
; f = 0.25 -- inaudible on a carrier, and the alternative is a cubic.
        move    a1,x0                   ; f
        mpyi    #>$160000,x0,a          ; 0.171875
        add     #>$2a0000,a             ; + 0.328125
        move    x:(r7+$3a),b            ; the running mode
        move    a,y1
        mpy     x0,y1,a
        move    #>$5ce2,x0
        add     #>$400000,a             ; + 0.5
        tst     b
        move    a,y1                    ; h, in [0.5, 1.0)
; the bases are doubled, which undoes h's halving
        move    #>$b27a,b               ; RING,  HIGH: 60 Hz
        tne     x0,b                    ; SHIFT, HIGH: 31.25 Hz -> 2 kHz at the top
        move    x:(r6+$c),a             ; RANGE, slot 6, knob field
        move    #>$5f2,x0
        and     #>$7f0000,a
        teq     x0,b                    ; LOW: 2 Hz in both
        move    b,x0
        mpy     x0,y1,a                 ; step = base * h, up n octaves
        move    x:(r7+$3a),b
        move    #$0,a0
        asl     y0,a,a
; ---- the shifter's direction -------------------------------------------
; DOWN runs the carrier backwards: sin(-t) = -sin(t) while cos is even, so
; I*cos + Q*sin(-t) is I*cos - Q*sin(t), the lower sideband, with no sign
; multiply in the loop. RING and UP run forwards.
        cmp     #>$10000,b              ; MODE 1 = DOWN?
        move    x:(r7+$36),b
        bne     lf_up
        neg     a
lf_up:
        move    a,y0                    ; glide: the carrier step
        sub     b,a
        asr     a
        move    a,x1
        mpyi    #>$39052,x1,a
        or      #>$0,a
        teq     y0,b
        move    a1,x1
        move    x:(r7+$3b),r5           ; the phase
        move    b,r4
        move    x1,n4

; ---- FDBK, GAIN, AMPH: all three glide in every mode ---------------------
; Each leaves next block's value behind (in use + n7 steps); what this
; block's modulator needs waits in r3/n3 (fdbk), r1/n1 (GAIN/4), b/x1 (AMPH).
; fdbk = FDBK * 0.40. Inactive in RING by design: ring feedback is a
; harmonic-order generator, not a ladder, and was not wanted. The cap was
; 0.45 (BodeShift's) until sambanks/octabam#825: see the loop gain below.
        move    x:(r6+$2),a
        and     #>$7fff00,a             ; the knob AND its LFO fraction
        move    x:(r7+$32),b
        move    a1,x0
        mpyi    #>$333333,x0,a          ; 0.40
        move    n7,y1
        move    a,y0                    ; glide: fdbk
        sub     b,a
        asr     a
        move    a,x1
        mpyi    #>$39052,x1,a
        or      #>$0,a
        teq     y0,b
        move    a1,x1
        move    b,r3
        move    x1,n3
        mpy     y1,x1,a                 ; + n7 steps: the next block's
        asl     #$17,a,a
        add     b,a
        move    a,x:(r7+$32)
; GAIN = 2^(k/64) on the same knob word, read only by the RING block. Stored
; as GAIN/4 (it reaches 3.96) and restored there with asl #2. k/64 = n + f:
; n is bit 23 of the doubled knob word, f the 23 bits below it, and
; 2^f = 1 + 0.66023 f + 0.33977 f^2 (exact at 0 and 1, within 0.023 dB
; between). h = 2^f / 2; GAIN/4 = h at n = 1, h/2 at n = 0. GAIN 0 is
; therefore exactly 0.25 * 4: unity, bit-exact.
        tfr     x0,a                    ; the same knob word
        asl     a                       ; k/64: bit 23 = n, bits 22-0 = f
        move    a1,x1
        and     #>$7fffff,a
        move    a1,x0                   ; f
        mpyi    #>$15becb,x0,a          ; 0.33977/2
        add     #>$2a4135,a             ; 0.66023/2
        move    a,y0
        mpy     y0,x0,a
        add     #>$400000,a             ; h = 2^f / 2
        tfr     x1,b
        move    a,x0
        asr     a                       ; h/2
        tst     b                       ; N: n = 1
        tmi     x0,a
        move    x:(r7+$31),b
        move    a,y0                    ; glide: GAIN/4
        sub     b,a
        asr     a
        move    a,x1
        mpyi    #>$39052,x1,a
        or      #>$0,a
        teq     y0,b
        move    a1,x1
        move    b,r1
        move    x1,n1
        mpy     y1,x1,a                 ; + n7 steps: the next block's
        asl     #$17,a,a
        add     b,a
        move    a,x:(r7+$31)
; ---- AMPH -> the L/R carrier phase offset --------------------------------
; BIPOLAR: the phase word spans one
; cycle over 24 bits, so the knob word less $400000 (knob 64) is exactly
; -1/4..+1/4 cycle: -90..+88.6 degrees, 1.4 a step, 0 at the centre. Every
; distinct stereo motion of a ring mod lives inside +-90 (theta and
; 180-theta give the same envelope, lead and lag swapped); the sign says
; which channel leads. Wraps in A1 exactly as the phase itself does.
        move    x:(r6+$e),a
        and     #>$7fff00,a             ; the knob AND its LFO fraction
        sub     #>$400000,a
        move    x:(r7+$33),b
        move    a,y0                    ; glide: AMPH
        sub     b,a
        asr     a
        move    a,x1
        mpyi    #>$39052,x1,a
        or      #>$0,a
        teq     y0,b
        move    a1,x1
        mpy     y1,x1,a                 ; + n7 steps: the next block's
        asl     #$17,a,a
        add     b,a
        move    a,x:(r7+$33)

; ---- the modulator, and MIX: crossfade it against the dry, HERE ----------
; MIX is the modulator's depth, NOT a global wet/dry -- it sits between the
; ring/shift stage and the reduction stage, so SRR and BRR run on the result
; UNCONDITIONALLY and stay live at MIX=0. That is how stock LO-FI works: AMD
; crossfades the ring mod while SRR and BRR are always in circuit.
;   out = dry + m*(v - dry), the difference halved and the product added twice,
;   which keeps it inside the accumulator when v and dry have opposite signs.
; ⚠️ There is therefore NO single-knob bypass. A passthrough is MIX 0 AND
; SRR 0 AND BRR 0 -- still the default state, so a freshly selected LOFI2 is
; transparent, but the null test needs all three at zero.
        move    x:(r7+$3a),a
        tst     a
        bne     lf_shift

; ==== MODULATOR: ring mod, MODE 0 only ====================================
; One channel a pass. R reads the same carrier at p + AMPH: its phase starts
; an offset further on and steps faster by AMPH's own step.
        move    #>$ffffff,x0
        move    x0,m2
        move    #$2,n0
        move    #$3,n2
        move    (r4)+n4
        move    r1,x:(r7+$7c)
        move    r5,x:(r7+$7a)
        move    r4,x:(r7+$7b)
        move    r5,x0
        add     x0,b
        move    r4,x0
        tfr     x0,a
        add     x1,a
        move    b1,r5
        move    a1,r4
        move    (r0)+
        lua     (r7+$2),r2
        bsr     lf_rchan                ; R
        move    x:(r7+$7a),r5
        move    x:(r7+$7b),r4
        move    x:(r7+$7c),r1
        move    x:(r7+$3f),r0
        lua     (r7+$2),r2
        bsr     lf_rchan                ; L
        move    r5,x:(r7+$3b)
        move    (r4)-n4
        move    r4,x:(r7+$36)
        bra     lf_hold

; ==== MODULATOR: frequency shifter, MODE 1 (DOWN) and 2 (UP) ==============
; STEREO: two independent Hilbert pairs, one shared oscillator. BodeShift
; computes its analytic pair on (L+R)/4 and gets away with it because WIDE
; derives its stereo from the two DIRECTIONS; with WIDE dropped a mono wet
; would put every shifted partial dead centre and collapse the image
; entirely at MIX=127. So each channel gets its own chain A and chain B.
; Ring mod needs none of this -- one carrier multiplies both channels and
; the image survives untouched.
;
; ---- the oscillator, ONCE for both channels ------------------------------
; sin(pi*p) and, a quarter turn on, cos(pi*p) for p in [-1,1): BodeShift's,
; from WarpFold's carrier, y = 4p(1-|p|) refined by the 0.775/0.225 correction
; 0.775 y + 0.225 y|y|. p*(1-|p|) is p + p*(-|p|), exact at p = -1 too. The
; two run interleaved, sin in a, cos in b.
lf_shift:
        move    r7,r1
        move    #$2,n1
        move    (r4)+n4
        move    r4,n5
        move    (r5)+n5
        move    r5,x0
        tfr     x0,a
        do      n7,>lf_oscz             ; CYCLES mod/shift 1
        abs     a             r5,b
        add     #>$400000,b             ; + a quarter turn
        neg     a             b1,y1     ; -|p|; the cosine's p, wrapped
        tfr     y1,b          a,x1
        tfr     x0,a
        mac     x1,x0,a                 ; p*(1-|p|)
        asl     #$2,a,a                 ; y
        abs     b             (r4)+n4   ; next sample's step
        neg     b             a,x0
        abs     a             b,y0      ; |y|, before the move limits it
        tfr     y1,b          a,x1
        mac     y1,y0,b       r4,n5
        asl     #$2,b,b
        mpy     x1,x0,a       b,y1      ; y*|y|
        abs     b             (r5)+n5   ; next sample's phase, wrapped by the 24 bits
        move    a,x1
        mpyi    #>$1ccccd,x1,a          ; 0.225
        maci    #>$633333,x0,a          ; 0.775: sin
        move    b,y0
        mpy     y1,y0,b       a,x1
        move    r5,x0
        tfr     x0,a          b,y0
        mpyi    #>$1ccccd,y0,b
        maci    #>$633333,y1,b          ; cos
        move    b,x:(r1)+
        move    x1,x:(r1)+n1
lf_oscz:
        move    (r5)-n5                 ; the loop ran one step ahead
        move    r5,x:(r7+$3b)
        move    (r4)-n4
        move    r4,x:(r7+$36)

; in = 0.5*dry + fdbk*lastwet, per channel. The x2 that forms the wet is
; INSIDE the loop, so the loop gain is 2*fdbk, not fdbk: 0.8 at the cap.
; The Hilbert pair cannot shift DC or Nyquist (every section is -1 at
; z = +-1, so I/Q collapses to 0 degrees there and DC comes back as a
; carrier-rate tone with sqrt(2) the amplitude, and back again), so the
; worst two-pass gain is (2 fdbk)^2 sqrt(2): 0.905 at 0.40. At the old 0.45
; it was 1.15, and FDBK 124-127 at FREQ about 56-72 in HIGH self-oscillated
; up to the limiter (#825).
;
; ---- the four Hilbert chains ---------------------------------------------
; Each section is H(z) = (c - z^-2)/(1 - c z^-2):
;   y[n] = c*(x[n] + y[n-2]) - x[n-2]
; Olli Niemitalo's 90-degree allpass section, so c = a^2. His published
; values are the a's (chain A 0.6923877778065, 0.9360654322959,
; 0.9882295226860, 0.9987488452737; chain B 0.4021921162426,
; 0.8561710882420, 0.9722909545651, 0.9952884791278); loading a unsquared
; bends the I/Q difference off 90 degrees and costs some 30 dB of image
; rejection at 3-5 kHz. verify_lofi2 gates the image across the band.
; Only the n-2 values are read, and a section's x is the y of the one before
; it, so a chain needs one word a node and parity: its input and four outputs.
; Two chains, two channels, two parities: 40 words, laid out as
;   [in, A0, A1, A2, A3, in, B0, B1, B2, B3] x [L, R]   20 words a parity
; and r1 walks the ring once in two samples, so the parity toggles itself and
; carries across blocks of any length (a block can be split to an odd one).
; At a section r1 stands on its y[n-2] pair and n1 = 3 brings it back to the
; x[n-2] pair, where this sample's x goes. L and R run side by side: L in a,
; R in b, the input held in y1/y0, c in x1.
; r2 (n2 = 19) reads chain A's last output one sample back, the I of the
; pair; r5 the block's [cos, sin, depth].
        move    r7,r5
        move    r7,r4
        move    #$68,n4
        move    (r3)+n3
        move    #$27,m1
        move    #$27,m2
        move    x:(r7+$77),r1
        move    x:(r7+$78),r2
        move    (r4)+n4                 ; lastwet, then the coefficients
        move    #$9,n4
        move    #$1,n0
        move    #$3,n1
        move    #$13,n2
        move    r3,y0                   ; fdbk
        move    #>$3d5d02,x1            ; c of A0, 0.4794008348558
        move    x:(r0),a                ; dry L
        do      n7,>lf_modz             ; CYCLES mod/shift 1
        asr     a             x:(r0+n0),b ; dry R
        asr     b             x:(r4)+,x0 ; lastwet L
        mac     y0,x0,a       x:(r4)+,x0 ; the chain inputs; lastwet R
        mac     y0,x0,b       x:(r1)+,x0
; ---- chain A, sections 0 to 3 ----
        mpy     x1,x0,a       x:(r1)-n1,x0   a,y1
        mpy     x1,x0,b       x:(r1),x0   b,y0
        mac     y1,x1,a       y1,x:(r1)+
        sub     x0,a          x:(r1),x0
        mac     x1,y0,b       y0,x:(r1)+n1
        move    x:(r4)+,x1
        sub     x0,b          x:(r1)+,x0
        mpy     x1,x0,a       x:(r1)-n1,x0   a,y1
        mpy     x1,x0,b       x:(r1),x0   b,y0
        mac     y1,x1,a       y1,x:(r1)+
        sub     x0,a          x:(r1),x0
        mac     x1,y0,b       y0,x:(r1)+n1
        move    x:(r4)+,x1
        sub     x0,b          x:(r1)+,x0
        mpy     x1,x0,a       x:(r1)-n1,x0   a,y1
        mpy     x1,x0,b       x:(r1),x0   b,y0
        mac     y1,x1,a       y1,x:(r1)+
        sub     x0,a          x:(r1),x0
        mac     x1,y0,b       y0,x:(r1)+n1
        move    x:(r4)+,x1
        sub     x0,b          x:(r1)+,x0
        mpy     x1,x0,a       x:(r1)-n1,x0   a,y1
        mpy     x1,x0,b       x:(r1),x0   b,y0
        mac     y1,x1,a       y1,x:(r1)+
        sub     x0,a          x:(r1),x0
        mac     x1,y0,b       y0,x:(r1)+
        sub     x0,b          a,x:(r1)+ ; A3's outputs, read by r2 next sample
        move    x:(r4)+,x1
        move    b,x:(r1)+n1
; ---- chain B, sections 0 to 3, on the same input ----
        move    x:(r1-$c),y1
        move    x:(r1-$b),y0
        move    x:(r1)+,x0
        mpy     x1,x0,a       x:(r1)-n1,x0
        mpy     x1,x0,b       x:(r1),x0
        mac     y1,x1,a       y1,x:(r1)+
        sub     x0,a          x:(r1),x0
        mac     x1,y0,b       y0,x:(r1)+n1
        move    x:(r4)+,x1
        sub     x0,b          x:(r1)+,x0
        mpy     x1,x0,a       x:(r1)-n1,x0   a,y1
        mpy     x1,x0,b       x:(r1),x0   b,y0
        mac     y1,x1,a       y1,x:(r1)+
        sub     x0,a          x:(r1),x0
        mac     x1,y0,b       y0,x:(r1)+n1
        move    x:(r4)+,x1
        sub     x0,b          x:(r1)+,x0
        mpy     x1,x0,a       x:(r1)-n1,x0   a,y1
        mpy     x1,x0,b       x:(r1),x0   b,y0
        mac     y1,x1,a       y1,x:(r1)+
        sub     x0,a          x:(r1),x0
        mac     x1,y0,b       y0,x:(r1)+n1
        move    x:(r4)+,x1
        sub     x0,b          x:(r1)+,x0
        mpy     x1,x0,a       x:(r1)-n1,x0   a,y1
        mpy     x1,x0,b       x:(r1),x0   b,y0
        mac     y1,x1,a       y1,x:(r1)+
        sub     x0,a          x:(r1),x0
        mac     x1,y0,b       y0,x:(r1)+
        sub     x0,b          a,x:(r1)+
        move    x:(r5)+,x1              ; cos
        move    b,x:(r1)+n1
; ---- wet = 2*(I*cos + Q*sin), the direction already in sin ----
        move    x:(r2)+,x0    a,y1      ; I L; Q L
        mpy     x1,x0,a       x:(r2)+n2,x0   b,y0 ; I R; Q R
        mpy     x1,x0,b       x:(r5)+,x1 ; sin
        mpy     y1,x1,a       a,x0
        add     x0,a          x:(r0)+,y1 ; dry L
        asl     a             b,x0      ; the x2 undoing the input halving
        mpy     x1,y0,b       (r4)-n4
        add     x0,b          a,x:(r4)  ; lastwet L, the feedback tap
        asl     b             x:(r4)+,a
; ---- MIX ----
        sub     y1,a                    ; (wet - dry)/2, L
        asr     a             x:(r5)+,x1 ; m*(1-e)
        tfr     y1,a          a,x0
        mac     x1,x0,a       b,x:(r4)-   b,y0 ; lastwet R
        mac     x1,x0,a       x:(r0)-,y1 ; out L; dry R
        tfr     y0,b          (r3)+n3   ; next sample's fdbk
        sub     y1,b          a,x:(r0)+
        asr     b             r3,y0
        tfr     y1,b          b,x0
        mac     x1,x0,b       x:(r0+n0),a ; the next dry L
        mac     x1,x0,b
        move    #>$3d5d02,x1            ; c of A0
        move    b,x:(r0)+               ; out R
lf_modz:
        move    r1,x:(r7+$77)
        move    r2,x:(r7+$78)

; ---- SRR -> the hold's rate, from our own table -------------------------
; A fractional sample-and-hold: a phase advances by `inc` a sample and the
; held pair is re-latched on each wrap, so the hold lasts 1/inc samples on
; average. inc comes from the module's own 129-word table (manifest.py,
; SRR_INC), indexed by the knob and interpolated by the knob word's bits
; 15-8 -- the fraction an LFO leaves there, which is what lets a modulated
; SRR sweep smoothly instead of in 128 steps.
;
; The curve is stock LO-FI's as MEASURED ON THE UNIT (10 Oct 2026, a 1 kHz
; tone over USB, the rate read from the image positions): 8,018 Hz at 64,
; 3,564 Hz at 127. As a hold length L(k) = (k+128)^2/4096 - 3.5 samples,
; floored at 1: 1 at 0, 5.50 at 64, 12.37 at 127.
;
; Phase units: 1.0 = $400000, so inc runs up to exactly 1.0 (a latch every
; sample).
; The hold keeps a POINTER to the pair it latched, not a copy: that pair is
; read before the write reaches it and never changes after (the one before the
; block waits in $3d/$3e). Branch-free: one compare drives the Tcc.
lf_hold:
        move    #>$ffffff,x0
        move    x0,m1
        move    x0,m2
        move    x:(r6+$3),a
        asr     #$10,a,b                ; k
        and     #>$00ff00,a
        asl     #$7,a,a
        move    b1,n5
        move    a1,x0                   ; the fraction, Q23
        move    #>$fab1e0,r5            ; the ptable's base, placed by the build,
        move    r5,x:(r7+$79)           ; which wants the literal exactly once
        move    (r5)+n5
        move    p:(r5)+,y0              ; t[k]
        move    p:(r5),y1               ; t[k+1]
        mpy     x0,y1,a
        mac     -y0,x0,a
        add     y0,a                    ; t[k] + frac*(t[k+1] - t[k])
        move    x:(r7+$37),b
        move    a,y0                    ; glide: the SRR rate
        sub     b,a
        asr     a
        move    a,x1
        mpyi    #>$39052,x1,a
        or      #>$0,a
        teq     y0,b
        move    a1,x1
        move    x1,y1
        tfr     b,a
        move    x:(r7+$3c),b            ; the phase, 0 .. < $400000
        move    #$40,x1
        move    x:(r7+$3f),r0
        lua     (r7+$3d),r2             ; the held pair
        move    r0,r1
        move    #$2,n1
        add     y1,a
        add     a,b                     ; phase + inc
        cmp     x1,b
        tge     r1,r2                   ; it wrapped: latch the MODULATED pair
        and     #>$3fffff,b             ; phase - 1.0
        move    (r1)+n1
        do      n7,>lf_srrz             ; CYCLES srr 1
        add     y1,a          x:(r2)+,x0
        add     a,b           x:(r2)-,y0
        cmp     x1,b          x0,x:(r0)+
        tge     r1,r2
        and     #>$3fffff,b
        move    y0,x:(r0)+
        move    (r1)+n1
lf_srrz:
        sub     a,b                     ; the loop ran one sample ahead
        move    x0,x:(r7+$3d)           ; the last pair out is the held pair
        and     #>$3fffff,b
        sub     y1,a
        move    y0,x:(r7+$3e)
        move    b1,x:(r7+$3c)
        move    a,x:(r7+$37)

; ---- BRR: our own quantiser ----------------------------------------------
; y = round(x * 2^-E) * 2^E, E the step above the LSB in bits. The target E
; comes from the module's own table (manifest.py, BRR_E, 129 words after
; SRR_INC), indexed by the knob and interpolated by the knob word's LFO
; fraction. E is held as bits * 2^17: the whole bits in 22..17, the fraction
; below. E = 0 leaves the held sample untouched, so with the knob at 0 and E
; there the pass is skipped.
        move    x:(r6+$4),a
        asr     #$10,a,b                ; k
        and     #>$00ff00,a
        add     #>$81,b
        asl     #$7,a,a
        move    b1,n5
        move    a1,x0                   ; the fraction, Q23
        move    x:(r7+$79),r5
        move    (r5)+n5
        move    p:(r5)+,y0              ; t[k]
        move    p:(r5),y1               ; t[k+1]
        mpy     x0,y1,a
        mac     -y0,x0,a
        add     y0,a                    ; t[k] + frac*(t[k+1] - t[k])
        move    x:(r7+$3f),r0
        move    x:(r7+$38),b            ; E in use
        move    a,x0
        or      #>$0,a                  ; Z from the target's 24 bits
        bne     lf_fullbr
        cmp     #>$10,b                 ; first: the dear way pays for one test
        bgt     lf_fullbr
        tst     b
        beq     lf_nobrr
; The target is 0 and E within 16 LSB of it. E falls by 1 a sample (the
; glide's step rounds down), its fraction j is 0 and so is n: each sample
; that still has E > 0 is x * M[0], rounded, * 2 M[128], and M[128] is 1/2.
        move    n7,x0
        tfr     b,a
        sub     #>$1,a                  ; the samples left before E = 0
        cmp     x0,a
        tgt     x0,a
        sub     x0,b
        move    #$0,x0
        tmi     x0,b
        tst     a
        move    b,x:(r7+$38)
        beq     lf_nobrr
        asl     a                       ; two channels
        move    #>$7fffff,y1            ; M[0]
        move    r0,r1
        move    a1,n2
        do      n2,>lf_tailz            ; CYCLES brr/tail 2
        move    x:(r0)+,x0
        mpy     x0,y1,a
        rnd     a
        move    a,x:(r1)+
lf_tailz:
        bra     lf_nobrr
; E moves 1/64 of the way to its target each sample and snaps to it when
; that step rounds to nothing (Modulation's mo_glide).
; Inline, and the one glide NOT on the per-block ramp: E is the
; exponent of a step that is mostly noise, so its trajectory is kept exactly
; as it was (verify_lofi2's BRR turn is measured against it).
; n = whole bits (a variable shift), j = the fraction to 1/128 bit; the step's
; mantissa is M[j] = 2^-(j/128), and M[128-j] = 2^(j/128)/2 brings it back:
; exactly unity gain. r5 stands on M[0], r4 on M[128].
lf_fullbr:
        move    x:(r7+$79),a
        add     #>$102,a
        move    b,r3                    ; E in use
        move    x0,r2                   ; its target
        move    a1,r5
        add     #>$80,a
        move    #>$7f,y1
        move    #>$ffffc0,y0
        move    y1,n3
        move    y0,n2
        move    a1,r4
        do      n7,>lf_crushz           ; CYCLES brr/full 1
        tfr     x0,a          r3,b
        sub     b,a           x:(r0)+,x1 ; target - E; held L
        and     y0,a                    ; the step's 24 bits, before the shift
        teq     x0,b
        asr     #$6,a,a
        add     a,b
        asr     #$a,b,a
        and     y1,a          b,r3
        asr     #$11,b,b
        move    a1,n4                   ; j
        move    a1,n5
        move    p:(r5+n5),y0            ; m
        mpy     x1,y0,a       x:(r0)-,x1 ; L * 2^-frac; held R
        mpy     x1,y0,b       b1,x0     ; n
        move    (r4)-n4
        move    p:(r4),y1               ; 1/(2m)
        asr     x0,a,a                  ; * 2^-n
        asr     x0,b,b
        rnd     a             n2,y0     ; to the nearest step
        rnd     b             (r4)+n4
        asl     x0,a,a
        asl     x0,b,b
        move    a,x1
        mpy     y1,x1,a       b,x1
        mpy     y1,x1,b       r2,x0
        asl     a                       ; back by 2^frac
        asl     b             n3,y1
        move    a,x:(r0)+
        move    b,x:(r0)+
lf_crushz:
        move    r3,x:(r7+$38)
lf_nobrr:

; ---- LPF: the shelf, LAST in the chain -----------------------------------
; A first-order high shelf of our own (the loop below): unity at DC, 1/4
; (-12.04 dB) at Nyquist, no resonance, so its gain never exceeds 1 at any
; frequency -- safe inside a feedback loop. The corner is the allpass
; coefficient c from the module's own table (manifest.py, LPF_C, 129 words
; at +387), an exponential sweep of the allpass break frequency from 100 Hz
; at 0 to 16 kHz at 126, indexed by the knob and interpolated by its LFO
; fraction. The depth kd is 3/4 at 0..126 and 0 at 127, where the shelf is
; out of circuit bit for bit. The loop glides both.
;   ap[n] = c*ap[n-1] + x[n-1] - c*x[n]      a first-order allpass
;   y     = x - kd*(x - ap)/2                 = (5/8)x + (3/8)ap at kd = 3/4
; At DC ap = x (y = x); at Nyquist ap = -x (y = x/4). kd = 0 is y = x exactly.
; The allpass keeps the bits its store drops (a0) and adds them back the
; next sample: first-order error feedback, so the rounding error is
; high-passed and cannot pile up into a dead band when c is near 1.
; One channel a pass; r2 and n2 keep c and kd for the second.
        move    x:(r6+$5),a
        asr     #$10,a,b                ; k
        and     #>$00ff00,a
        add     #>$183,b
        asl     #$7,a,a
        move    b1,n5
        move    a1,x0                   ; the fraction, Q23
        move    x:(r7+$79),r5
        move    (r5)+n5
        move    p:(r5)+,y0              ; t[k]
        move    p:(r5),y1               ; t[k+1]
        mpy     x0,y1,a
        mac     -y0,x0,a
        add     y0,a                    ; t[k] + frac*(t[k+1] - t[k])
        move    x:(r7+$34),b
        move    a,y0                    ; glide: LPF c
        sub     b,a
        asr     a
        move    a,x1
        mpyi    #>$39052,x1,a
        or      #>$0,a
        teq     y0,b
        move    a1,x1
        move    x1,n5
        add     x1,b
        move    b,r5
        move    b,r2
        move    x:(r6+$5),b
        asr     #$10,b,b
        clr     a                       ; k = 127: out
        move    #$60,x0                 ; kd = 3/4: the shelf in
        cmp     #>$7f,b
        tlt     x0,a
        move    x:(r7+$35),b
        move    a,y0                    ; glide: LPF kd
        sub     b,a
        asr     a
        move    a,x1
        mpyi    #>$39052,x1,a
        or      #>$0,a
        teq     y0,b
        move    a1,x1
        move    x1,n4
        move    b,r4
        move    b,n2
        move    r7,r3
        move    #$71,n3
        move    x:(r7+$3f),r0
        move    #$2,n0
        move    n0,n1
        move    (r3)+n3
        move    r0,r1
        move    #$2,n3
        move    x:(r3)+,x0              ; x[n-1]
        move    x:(r3)+,y0              ; ap[n-1]; r3 on the dropped bits
        move    r5,y1                   ; c
        do      n7,>lf_shel             ; CYCLES lpf 1
        tfr     x0,a          x:(r0)+n0,x0 ; x[n-1]; x0 = x[n]
        move    x:(r3),a0               ; + the last sample's dropped bits
        mac     -x0,y1,a      (r4)+n4   ; - c*x[n]
        mac     y1,y0,a       (r5)+n5   ; + c*ap[n-1]: ap[n], 48 bits
        tfr     x0,b          r4,y1     ; kd
        move    a,y0                    ; ap[n] (limited)
        sub     y0,b          a0,x:(r3) ; x - ap
        asr     b
        tfr     x0,b          b,x1
        mac     -y1,x1,b      r5,y1
        move    b,x:(r1)+n1
lf_shel:
        move    (r3)-n3
        move    x0,x:(r3)+
        move    y0,x:(r3)+
        move    (r3)+
        move    r2,r5
        move    n2,r4
        move    x:(r7+$3f),r0
        move    (r0)+
        move    r0,r1
        move    x:(r3)+,x0              ; x[n-1]
        move    x:(r3)+,y0              ; ap[n-1]; r3 on the dropped bits
        move    r5,y1                   ; c
        do      n7,>lf_sher             ; CYCLES lpf 1
        tfr     x0,a          x:(r0)+n0,x0 ; x[n-1]; x0 = x[n]
        move    x:(r3),a0               ; + the last sample's dropped bits
        mac     -x0,y1,a      (r4)+n4   ; - c*x[n]
        mac     y1,y0,a       (r5)+n5   ; + c*ap[n-1]: ap[n], 48 bits
        tfr     x0,b          r4,y1     ; kd
        move    a,y0                    ; ap[n] (limited)
        sub     y0,b          a0,x:(r3) ; x - ap
        asr     b
        tfr     x0,b          b,x1
        mac     -y1,x1,b      r5,y1
        move    b,x:(r1)+n1
lf_sher:
        move    (r3)-n3
        move    x0,x:(r3)+
        move    y0,x:(r3)+
        move    (r5)-n5
        move    r4,x:(r7+$35)
        move    r5,x:(r7+$34)
        move    (r0)-                   ; r0 past the block, n0 = 1, as we got them
        move    #$1,n0
        rts

; ---------------------------------------------------------------------------
; lf_rchan: RING on one channel. r0 its first sample, r5 the phase, r4/n4 the
; carrier step and its glide, r1/n1 GAIN/4 and its glide, r2 the depths.
; The carrier is WarpFold's parabolic sine 4*p*(1-|p|) on a phase wrapped by
; the 24 bits -- continuous at the wrap, exact +/-1 peaks.
; ---------------------------------------------------------------------------
lf_rchan:
        move    r4,n5
        do      n7,>lf_rngz             ; CYCLES mod/ring 2
        move    (r5)+n5
        move    (r4)+n4
        move    r5,x0                   ; p
        move    r4,n5
        tfr     x0,a
        abs     a
        neg     a
        move    (r1)+n1
        tfr     x0,a          a,y0
        mac     y0,x0,a       x:(r0),x1 ; p*(1-|p|); dry
        move    r1,y1                   ; GAIN/4, glided
        asl     #$2,a,a                 ; the carrier
        move    a,y0
        mpy     x1,y0,a
        move    a,x0
        mpy     x0,y1,a
        asl     #$2,a,a                 ; x GAIN; the move limits
        move    a,y0
        tfr     y0,a
        sub     x1,a          x:(r2)+n2,y1 ; (v - dry)/2; m*(1-e)
        asr     a
        tfr     x1,a          a,y0
        mac     y1,y0,a
        mac     y1,y0,a
        move    a,x:(r0)+n0
lf_rngz:
        rts
