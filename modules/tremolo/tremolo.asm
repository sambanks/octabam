; ---------------------------------------------------------------------------
; TREMOLO -- an amplitude tremolo that becomes an auto-pan as WID goes to 127.
; Proven against modules/tremolo/tremolo_ref.py (verify_tremolo.py), which
; mirrors this file's integers block by block.
;
; Insert contract (frames in place at x:(r0) / x:(r0+n0), knobs from r6,
; state in the r7 block). No buffer: FX1 or FX2, beside the bus servers too.
; The slot is read from r7, never X:0x213 (TRAPS, "an FX2 id is also an FX1
; id"): r7 = 0x6100 + 0x300 pos + 0x100 (fx - 1), so (r7 >> 8) - 0x61 mod 3
; is 0 on FX1 and 1 on FX2. The slot decides where the tempo word sits: the
; record's word 31, r6+$19 from FX1's r6, r6+$13 from FX2's.
;
; The record words read (knob words are k << 16 | LFO fraction << 8):
;   r6+$0 SPD  r6+$1 DEP  r6+$2 SLEW  r6+$3 WID  r6+$4 SKEW  r6+$5 SPH
;   r6+$c SHP (bits 22-16)   r6+$d SYNC (bits 22-16): FREE TRIG CLK CTRG
;   bits 14-8 of r6+$c, $d, $e (page-2 slots 7, 9, 11): the CLOCK position's
;         bits 22-16, 15-9 and 8-2 (the ColdFire unit; bits 1-0 are 0)
;   r6+$18 (FX1) / r6+$12 (FX2): the record's word 30, the voice word the
;         stock record pass (0x40004bd4) builds; its bit 15 (halfword bit 7)
;         is set on the frame the track's trig starts its sample
; With no ColdFire publisher the position reads 0: CLK then free-runs at the
; tempo. TRIG needs no publisher.
;
; Per block: the phase (FREE/TRIG: the SPD table; CLK/CTRG: tempo x the
; division; TRIG/CTRG reset on the trig bit, CLK follows the position),
; the shape at the block's end phase plus SPH per channel, SLEW, the depth u = d(1-c),
; the 2 ms edge on u, the gain law -h = cos(pi/2 u) - 1 (a table), and a walk
; a 16th of the way to it a sample. The sample loop is straight-line: out =
; x + x(-h), so DEP 0 is the dry, bit for bit.
;
; The r7 block ($00..$2f, all zeroed at init):
;   $00 phase, Q23 cycles (persistent)    $01 last CLOCK position  $02 free
;   $03/$04 slewed c L/R (persistent)     $05/$06 u after the edge L/R
;   $07/$08 -h L/R, running (persistent)  $09/$0a its slope L/R (per block)
;   $0b LFSR state (seeded at init)       $0c/$0d RND levels L/R (persistent)
;   $0e the tempo word's offset from r6 (init)    $0f primed: 1 after a block
;   $10 SKEW word the reciprocals were made from  $11 r1 = (1/256)/s
;   $12 r2 = (1/256)/(1 - s)                       $13 s
;   $14 P table base   $15 dphi   $16 lead   $17 SLEW coefficient
;   $18 the phase at block start   $19 d   $1a/$1b c L/R   $1c/$1d target L/R
;   $1e the edge   $1f shape   $20 sync   $21 SPD word   $22 the division
;   $23 CLOCK position   $24 the trig bit   $25 last block's shape
;   $26 the voice word's offset from r6 (init)
;   $27/$28 the block's end/start phase plus SPH (what the shapes see)
;   $29..$2f free
;
; Every mpy is `mpy x0,y1` and every mac `mac x0,y1`, the orders dsp_asm
; encodes signed (TRAPS). AND and ASL leave A2 stale: a value passing through
; one leaves via a1. No backward branch or bsr (dsp_asm cannot assemble
; one: every callee sits below its callers), no rep.
; ---------------------------------------------------------------------------

init:
; ---- every slot to zero (verify_dirty_state). r5, never r1: the FX1
; dispatcher keeps the effect id in r1 across this call (verify_init_regs).
        clr     a
        move    r7,r5
        move    #>$ffffff,m5
        do      #$30,>tminz
        move    a,x:(r5)+
tminz:
        nop
; ---- the slot: (r7 >> 8) - $61 mod 3; 1 is FX2 -----------------------------
        move    r7,x0
        move    x0,a                    ; a clean load: r7 is positive
        asr     #$8,a,a
        move    a1,x0
        move    x0,a                    ; clean
        move    #>$61,x0
        sub     x0,a                    ; the block index, 0..11
        move    #>$3,x0
        do      #$4,>tmmodz
        move    a,b
        sub     x0,b                    ; a - 3
        tge     b,a                     ; while it stays >= 0
tmmodz:
        nop
        move    #>$19,b                 ; FX1: word 31 is r6+$19
        move    #>$13,x1                ; FX2: r6+$13
        move    #>$1,y0
        cmp     y0,a                    ; (never cmp between accumulators: TRAPS)
        teq     x1,b
        move    b1,x:(r7+$0e)
        move    #>$18,b                 ; FX1: word 30 (the voice word) is r6+$18
        move    #>$12,x1                ; FX2: r6+$12
        cmp     y0,a                    ; (the same compare: moves keep the flags,
        teq     x1,b                    ; and nothing between was arithmetic)
        move    b1,x:(r7+$26)
; ---- the LFSR's seed: the payload's own odd word, eor this instance's r7 <<
; 8 (low byte 0, so the seed stays odd and never zero): no two RND instances
; step in lockstep, on either core.
        move    r7,x0
        move    x0,a
        asl     #$8,a,a
        move    a1,x0
        move    #>@SEED@,a
        eor     x0,a
        move    a1,x:(r7+$0b)
        rts

; ===========================================================================
proc:
; ===========================================================================
        move    #>$ffffff,m5
        move    #>$ffffff,m4
        move    #>$ffffff,m1
        move    #>$ffffff,m3
        move    #>$fab1e0,r5            ; the ptable's base, placed by the build
        move    r5,x:(r7+$14)           ; (the build wants the literal once)
; ---- the knobs read as selects -------------------------------------------
        move    x:(r6+$0),a
        and     #>$7fff00,a
        move    a1,x:(r7+$21)           ; SPD, with its LFO fraction
        move    x:(r6+$c),a             ; SHP: page 2 slot 6
        and     #>$7f0000,a
        move    a1,x0
        move    x0,a                    ; clean
        asr     #$10,a,a
        move    #>$3,x0
        cmp     x0,a
        tgt     x0,a                    ; at most RND
        move    a1,x:(r7+$1f)
        move    x:(r6+$d),a             ; SYNC: page 2 slot 8
        and     #>$7f0000,a
        move    a1,x0
        move    x0,a
        asr     #$10,a,a
        move    #>$3,x0
        cmp     x0,a
        tgt     x0,a                    ; at most CTRG
        move    a1,x:(r7+$20)
; ---- the CLOCK position and the TRIG counter -------------------------------
        move    x:(r6+$c),a
        and     #>$007f00,a
        move    a1,x0
        move    x0,a                    ; clean
        asl     #$8,a,a                 ; bits 22-16
        move    a1,x1
        move    x:(r6+$d),a
        and     #>$007f00,a
        move    a1,x0
        move    x0,a
        asl     #$1,a,a                 ; bits 15-9
        add     x1,a
        move    a1,x1
        move    x:(r6+$e),a
        and     #>$007f00,a
        move    a1,x0
        move    x0,a
        asr     #$6,a,a                 ; bits 8-2
        add     x1,a
        move    a1,x:(r7+$23)           ; the position, 23 bits
        move    x:(r7+$26),n6           ; the voice word's offset
        nop
        nop
        move    x:(r6+n6),a
        and     #>$008000,a             ; bit 7 of halfword 30: the track trigged
        move    a1,x:(r7+$24)           ; (this frame only: the record pass sets it)
        move    x:(r7+$0f),a
        tst     a
        bne     tm_primed
        move    x:(r7+$23),x0           ; unprimed: nothing has moved yet
        move    x0,x:(r7+$01)
tm_primed:
; ---- the division (CLK) ------------------------------------------------------
        move    x:(r7+$21),a
        and     #>$7f0000,a
        move    a1,x0
        move    #>$0e0000,y1            ; 14/128
        mpy     x0,y1,a
        asr     #$10,a,a
        move    a1,x:(r7+$22)           ; 0..13
; ---- the increment ---------------------------------------------------------
        move    x:(r7+$20),b
        cmp     #>$2,b
        bge     tm_clkinc               ; CLK and CTRG: the tempo's divisions
        move    x:(r7+$14),r5           ; INC at +0
        move    x:(r7+$21),a
        bsr     tm_tab
        move    a1,x0                   ; inc, floored
        bra     tm_incd
tm_clkinc:
        move    x:(r7+$0e),n6           ; the tempo word's offset
        move    x:(r7+$14),a
        add     #>$71,a                 ; DIVK16 at +113
        move    a1,r5
        move    x:(r7+$22),n5
        move    x:(r6+n6),x0            ; tempo24 << 8
        nop
        move    (r5)+n5
        move    p:(r5),y1
        mpy     x0,y1,a
        asr     #$4,a,a                 ; (w DIVK16) >> 27
        move    a1,x0
tm_incd:
        move    x0,a
        asl     #$8,a,a
        move    a1,x0                   ; inc << 8
        move    n7,a
        asl     #$f,a,a
        move    a1,y1                   ; n7 << 15
        mpy     x0,y1,a                 ; inc n7, an integer in a1
        move    a1,x:(r7+$15)           ; dphi
; ---- the phase -----------------------------------------------------------------
        move    x:(r7+$00),a
        move    a1,x:(r7+$18)           ; phi0
        move    x:(r7+$20),b
        cmp     #>$2,b
        beq     tm_clkpos               ; CLK: the published position
        and     #>$1,b                  ; TRIG (1) and CTRG (3): the trig bit
        beq     tm_phd
        move    x:(r7+$24),a
        tst     a
        beq     tm_phd
        clr     a
        move    a,x:(r7+$18)            ; a trig: the peak
        bra     tm_phd
tm_clkpos:
        move    x:(r7+$23),a
        move    x:(r7+$01),x0
        sub     x0,a
        beq     tm_phd
        move    x:(r7+$14),a            ; a new position: phi0 = (pos M) mod 1
        add     #>$63,a                 ; M at +99
        move    a1,r5
        move    x:(r7+$22),n5
        move    x:(r7+$23),x0
        nop
        move    (r5)+n5
        move    p:(r5),y1
        mpy     x0,y1,a                 ; 2 pos M in a1:a0 (TRAPS, "reading a0")
        move    a0,b
        lsr     #$1,b                   ; pos M mod 2^23
        move    b1,x:(r7+$18)
tm_phd:
        move    x:(r7+$23),x0
        move    x0,x:(r7+$01)
        move    x:(r7+$18),a
        move    x:(r7+$15),x0
        add     x0,a
        and     #>$7fffff,a
        move    a1,x:(r7+$00)           ; phi1, the block's end
; ---- SPH: the start phase, an offset the shapes see ------------------------
        move    x:(r6+$5),a
        and     #>$7fff00,a
        move    a1,x1                   ; SPH, k/128 of a cycle
        move    x:(r7+$00),a
        add     x1,a
        and     #>$7fffff,a
        move    a1,x:(r7+$27)           ; phi1 + SPH
        move    x:(r7+$18),a
        add     x1,a
        and     #>$7fffff,a
        move    a1,x:(r7+$28)           ; phi0 + SPH
; ---- SKEW's reciprocals, when its word moves -------------------------------
        move    x:(r6+$4),a
        and     #>$7fff00,a
        move    a1,x1                   ; the word
        move    x:(r7+$0f),a
        tst     a
        beq     tm_skcalc                 ; unprimed: always
        move    x:(r7+$10),a
        sub     x1,a
        beq     tm_skdone
tm_skcalc:
        move    x1,x:(r7+$10)
        move    x1,a
        move    #>$008000,x0
        cmp     x0,a
        tlt     x0,a                    ; at least 1/256
        move    #>$7f8000,x0
        cmp     x0,a
        tgt     x0,a                    ; at most 255/256
        move    a1,x:(r7+$13)           ; s
        move    a1,x0
        move    #>$007fff,a             ; (1/256)/s
        andi    #$fe,ccr
        do      #$18,>tmdv1z            ; do, not rep
        div     x0,a
tmdv1z:
        move    a0,x:(r7+$11)
        move    #>$7fffff,a
        move    x:(r7+$13),x0
        sub     x0,a
        add     #>$1,a                  ; 1 - s
        move    a1,x0
        move    #>$007fff,a             ; (1/256)/(1 - s)
        andi    #$fe,ccr
        do      #$18,>tmdv2z
        div     x0,a
tmdv2z:
        move    a0,x:(r7+$12)
tm_skdone:
; ---- WID: R's lead, and RND's width (2 lead) ---------------------------------
        move    x:(r6+$3),a
        and     #>$7fff00,a
        move    a1,x0
        move    #>$408103,y1
        mpy     x0,y1,a
        move    a1,x:(r7+$16)
; ---- the shape at phi1 ---------------------------------------------------------
        move    x:(r7+$1f),b
        cmp     #>$3,b
        beq     tm_rnd
        move    x:(r7+$27),a            ; L
        bsr     tm_shape
        move    a1,x:(r7+$1a)
        move    x:(r7+$27),a            ; R: phi1 + SPH + lead
        move    x:(r7+$16),x0
        add     x0,a
        and     #>$7fffff,a
        move    a1,x0
        move    x0,a                    ; clean
        bsr     tm_shape
        move    a1,x:(r7+$1b)
        bra     tm_slew
tm_rnd:
        move    x:(r7+$0f),a
        tst     a
        beq     tm_draw                 ; unprimed: draw the first levels
        move    x:(r7+$25),a
        cmp     #>$3,a
        bne     tm_draw                 ; RND just selected: fresh levels
        move    x:(r7+$28),a
        move    x:(r7+$27),x0
        eor     x0,a
        and     #>$400000,a             ; a half-cycle boundary in this block?
        beq     tm_nodraw
tm_draw:
        bsr     tm_lfsr                 ; x0 = n
        move    x0,a
        asr     #$1,a,a
        add     #>$400000,a             ; cl = (n + 1)/2, in 0 .. 1
        move    a1,x:(r7+$0c)
        move    x:(r7+$16),y1           ; lead
        mpy     x0,y1,a                 ; n lead
        asl     #$1,a,a                 ; w n, w = 2 lead
        move    a1,x1
        move    x:(r7+$0c),a
        sub     x1,a                    ; cr = cl - w n
        move    #>$7fffff,x0
        cmp     x0,a
        tgt     x0,a
        clr     b
        tst     a
        tlt     b,a
        move    a1,x:(r7+$0d)
tm_nodraw:
        move    x:(r7+$0c),x0
        move    x0,x:(r7+$1a)
        move    x:(r7+$0d),x0
        move    x0,x:(r7+$1b)
tm_slew:
        move    x:(r7+$1f),x0
        move    x0,x:(r7+$25)           ; the shape this block ran
; ---- SLEW: k = min(1, dphi / q), q = (k/128)/4 --------------------------------
        move    x:(r6+$2),a
        and     #>$7fff00,a
        asr     #$2,a,a
        move    a1,x0                   ; q
        move    x:(r7+$15),a            ; dphi (a clean load: a0 = 0)
        cmp     x0,a                    ; dphi - q
        bge     tm_k1
        andi    #$fe,ccr
        do      #$18,>tmdv3z
        div     x0,a
tmdv3z:
        move    a0,x:(r7+$17)
        bra     tm_kd
tm_k1:
        move    #>$7fffff,x0
        move    x0,x:(r7+$17)           ; SLEW 0 always lands here
tm_kd:
; ---- the depth d = DEP/127, saturating ------------------------------------------
        move    x:(r6+$1),a
        and     #>$7fff00,a
        move    a1,x0
        move    #>$408103,y1
        mpy     x0,y1,a
        asl     #$1,a,a
        move    a,x:(r7+$19)            ; (limited: 127 is 0x7fffff)
; ---- the edge: a full swing in 2 ms, n7 / 88.2 a block --------------------------
        move    #>$2e70a0,x0            ; EDGE_PER_SAMPLE (95,109) << 5
        move    n7,a
        asl     #$12,a,a
        move    a1,y1                   ; n7 << 18
        mpy     x0,y1,a                 ; EDGE n7, an integer in a1
        move    a1,x:(r7+$1e)
; ---- per channel: SLEW, u, the edge, the target -----------------------------
        lua     (r7+$03),r1             ; cs L, cs R
        lua     (r7+$1a),r3             ; c L, c R
        lua     (r7+$05),r4             ; u L, u R
        nop
        bsr     tm_chan                 ; L
        bsr     tm_chan                 ; R
; ---- the walk: a 16th of the way a sample, snapped within 16 LSBs ------------
        lua     (r7+$07),r1             ; -h L, -h R
        lua     (r7+$1c),r3             ; target L, target R
        nop
        nop
        bsr     tm_walk                 ; L
        bsr     tm_walk                 ; R
        move    #>$1,x0
        move    x0,x:(r7+$0f)           ; primed
; ---- the sample loop -------------------------------------------------------
        move    x:(r7+$09),x1           ; slope L
        move    x:(r7+$0a),y0           ; slope R
        lua     (r7+$07),r4             ; -h L, then -h R
        nop
        nop
        do      n7,>tmloopz
        move    x:(r4),a                ; -h L
        add     x1,a        x:(r0),x0   ; ... stepped; x0 = L
        move    a,x:(r4)+
        move    a,y1
        move    x0,a                    ; clean
        mac     x0,y1,a                 ; x + x(-h)
        move    a,x:(r0)+               ; r0 steps to R
        move    x:(r4),a                ; -h R
        add     y0,a        x:(r0),x0   ; x0 = R
        move    a,x:(r4)-
        move    a,y1
        move    x0,a
        mac     x0,y1,a
        move    a,x:(r0)+               ; r0 steps to the next frame
tmloopz:
        nop
        rts

; ---------------------------------------------------------------------------
; tm_shape -- a = a phase (Q23 cycles, clean) -> a1 = the running periodic
; shape's level c, 0 .. 1. SKEW s splits the cycle: v = 1 - phi/s on [0, s),
; (phi - s)/(1 - s) after; TRI c = v, SINE c = sin^2(pi/2 v) (the table),
; SQR c = 1 on [0, s). Uses a b x0 x1 y0 y1 n5 r5.
; ---------------------------------------------------------------------------
tm_shape:
        move    a1,x1                   ; phi
        move    x:(r7+$13),x0           ; s
        sub     x0,a                    ; phi - s
        move    x:(r7+$1f),b
        cmp     #>$2,b
        bne     tms_ramp
; SQR: 1 on [0, s)
        move    #>$7fffff,x0
        clr     b
        tst     a
        tlt     x0,b                    ; phi < s: full
        move    b,a
        rts
tms_ramp:
        tst     a
        bge     tms_rise
        move    x1,x0                   ; v = 1 - (phi r1) << 8
        move    x:(r7+$11),y1
        mpy     x0,y1,a
        asl     #$8,a,a
        move    a1,x0
        move    #>$7fffff,a
        sub     x0,a
        bra     tms_v
tms_rise:
        move    a1,x0                   ; v = ((phi - s) r2) << 8
        move    x:(r7+$12),y1
        mpy     x0,y1,a
        asl     #$8,a,a
        move    a1,x0
        move    x0,a                    ; clean
tms_v:
        move    #>$7fffff,x0
        cmp     x0,a
        tgt     x0,a
        clr     b
        tst     a
        tlt     b,a                     ; v in 0 .. 1
        move    x:(r7+$1f),b
        tst     b
        bne     tms_done                ; TRI: c = v
        move    a1,x0                   ; SINE: the table
        move    x:(r7+$14),a
        add     #>$21,a                 ; SIN2 at +33
        move    a1,r5
        move    x0,a
        bsr     tm_tab
        move    #>$7fffff,x0
        cmp     x0,a
        tgt     x0,a
        clr     b
        tst     a
        tlt     b,a
tms_done:
        rts

; ---------------------------------------------------------------------------
; tm_chan -- one channel: r1 -> its slewed c, r3 -> its raw c, r4 -> its u
; (the target at r4 + $17). cs += k (c - cs) (the first block: cs = c);
; u = d (1 - cs); the edge: u moves at most the block's edge (the first
; block: on it); target = -h(u), the table. r1 r3 r4 step one.
; ---------------------------------------------------------------------------
tm_chan:
        move    x:(r7+$17),y1           ; k
        move    x:(r3),a                ; c
        move    x:(r1),b                ; cs
        sub     b,a                     ; c - cs
        move    a,x0
        mpy     x0,y1,a
        add     b,a                     ; cs + k (c - cs)
        move    x:(r7+$0f),b
        tst     b
        move    x:(r3)+,b               ; (moves keep the flags)
        teq     b,a                     ; the first block: cs = c
        move    a,x:(r1)+
        move    a,x0
        move    #>$7fffff,a
        sub     x0,a                    ; 1 - cs
        move    a,x0
        move    x:(r7+$19),y1           ; d
        mpy     x0,y1,a
        move    a1,x1                   ; u = d (1 - cs)
        move    x:(r4),y0               ; u after the edge
        move    x1,a
        sub     y0,a                    ; u - ulim
        move    x:(r7+$1e),x0           ; the edge
        cmp     x0,a
        tgt     x0,a
        move    x0,b
        neg     b
        move    b,x0                    ; -edge
        cmp     x0,a
        tlt     x0,a
        add     y0,a                    ; ulim + du
        move    x:(r7+$0f),b
        tst     b
        teq     x1,a                    ; the first block: on u
        move    a,x:(r4)
        move    x:(r7+$14),b
        add     #>$42,b                 ; NEGH at +66
        move    b1,r5
        bsr     tm_tab                  ; a = ulim, positive
        move    a,x:(r4+$17)            ; the target
        move    (r4)+
        rts

; ---------------------------------------------------------------------------
; tm_walk -- one channel: r1 -> its running -h, r3 -> its target. The first
; block: on the target. |target - g| under 16: snapped (slope 0); else slope
; = (target - g + 8) >> 4 (a floor). The slope goes to r1 + 2. r1 r3 step one.
; ---------------------------------------------------------------------------
tm_walk:
        move    x:(r3)+,x1              ; target
        move    x:(r7+$0f),b
        tst     b
        move    x:(r1),a                ; g
        teq     x1,a                    ; the first block: on the target
        move    a,y0
        move    x1,a
        sub     y0,a                    ; target - g
        move    a,b
        abs     b
        cmp     #>$10,b
        blt     tmw_snap
        add     #>$8,a
        asr     #$4,a,a
        move    a1,x:(r1+$2)            ; the slope
        move    y0,x:(r1)+
        rts
tmw_snap:
        clr     a
        move    a,x:(r1+$2)
        move    x1,x:(r1)+              ; on the target
        rts

; ---------------------------------------------------------------------------
; tm_lfsr -- one draw: the 24-bit Galois LFSR (mask $e10000, maximal) stepped
; 16 times -> x0 = the state as a signed Q23, n in [-1, 1). VIBRATO's vb_lfsr.
; Uses a b x0 y0.
; ---------------------------------------------------------------------------
tm_lfsr:
        move    x:(r7+$0b),a
        move    #$e1,y0                  ; (short immediate: bits 23-16)
        do      #$10,>tmlfz
        move    a1,b                    ; a1, not a: A2 is stale after lsr
        and     #>$1,b                  ; Z: bit 0 clear
        move    #$0,b                   ; (a plain immediate move keeps the flags)
        tne     y0,b                    ; bit 0 set: the mask
        lsr     #$1,a
        move    b1,x0
        eor     x0,a
tmlfz:
        nop
        move    a1,x:(r7+$0b)
        move    a1,x0
        rts

; ---------------------------------------------------------------------------
; tm_tab -- a = a knob word or a Q23 value, r5 -> a 33-word P table -> a =
; T[i] + f (T[i+1] - T[i]), i = bits 22-18, f = bits 17-8 (Q23); a1 is the
; floor. Uses x0 x1 y0 y1 b n5; r5 moves. (VIBRATO's vb_tab.)
; ---------------------------------------------------------------------------
tm_tab:
        and     #>$7fff00,a
        move    a1,x1                   ; u
        move    x1,a
        asr     #$12,a,a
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
