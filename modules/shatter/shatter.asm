; CYCLES_SEQUENTIAL_LOOPS
; CYCLES_FORWARD_BRANCHES
; ---------------------------------------------------------------------------
; SHATTER -- fold, clip, crush, chaotic feedback, brickwall after MIX.
;
; Insert: frames in place at x:(r0)/x:(r0+n0), knobs from r6, state in r7.
; No bus, no buffers, no shared window.
;
;   fb  = FDBK * tone_lp * polarity      (NOT driven — drive×fb self-oscillates)
;   d   = dry * (1 + 8*DRV) + fb         DRV 0 = unity; compensated after fold
;   f   = fold(d*(1+8*FOLD))*sqrt(1/(2+FOLD/8)) FOLD 0 = unity skip
;   c   = hard/soft clip(f)              MODE HARD / SOFT / CHAOS
;   w   = srr then brr(c)                CRSH (LOFI2-style $400000 phase)
;   fb  = tone_lp(w)                     TONE in the loop
;   m   = dry + MIX * (w - dry)
;   out = lim(m)                         LIM brickwall after MIX; 0 = skip
;
; CHAOS: a block-rate phase advances by RATE; each wrap flips polarity (+/-1).
;
; LIM: shared current-block stereo peak limiter, one div outside sample DO.
; Ceiling = 0.75 - LIM*0.5/128 (LIM 0 bypass), near -2.5..-12 dBFS.
; Unity below ceiling, no makeup gain; approximately 63 ms block release.
; The second pass controls the first transient without nested DO/div.
;
; r7: $02 hold L  $03 hold R  $04 srr phase
;     $05 tone L  $06 tone R  $07 polarity (+1/-1)  $08 chaos phase
;     $0a brr n (0..12)  $0b srr inc
;     $0c clip thresh  $0d lim level_s  $19 lim thresh (0 = LIM off)
;     $1a lim gain  $1d block peak  $1e block start  $20..$2b the sample loop's table
;     $1f DRV/FOLD gain compensation (computed once per block)
;     $10..$18 per-block: drv, fold, clip, crsh, fdbk, mix, mode, tone, rate
; Multipliers use audited signed/nonnegative operand pairs. No rep. init preserves r1.
; SRR phase is stored from a1 (never move a,x: -- that saturates and sticks).
; ---------------------------------------------------------------------------

init:
        clr     a
        move    a,x:(r7+$02)
        move    a,x:(r7+$03)
        move    a,x:(r7+$04)
        move    a,x:(r7+$05)
        move    a,x:(r7+$06)
        move    a,x:(r7+$08)
        move    a,x:(r7+$0a)
        move    a,x:(r7+$0b)            ; srr inc (set each block)
        move    a,x:(r7+$0c)            ; clip thresh
        move    a,x:(r7+$0d)            ; lim level_s
        move    a,x:(r7+$19)            ; lim thresh (0 = off)
        move    a,x:(r7+$1a)            ; lim gain
        move    a,x:(r7+$1f)            ; DRV/FOLD gain compensation
        move    #>$7fffff,x0            ; polarity +1
        move    x0,x:(r7+$07)
        rts

proc:
; ---- knobs (mask LFO dirt) ------------------------------------------------
        move    x:(r6+$0),a             ; DRV (×8 applied in sample loop)
        and     #>$7f0000,a             ; LFO low byte must not leak
        move    a,x:(r7+$10)
        move    x:(r6+$1),a             ; FOLD
        and     #>$7f0000,a             ; LFO low byte must not arm the stage
        move    a,x:(r7+$11)
        tst     a
        beq     shfoldunity
; Partial compensation from the 128-entry table. sqrt(reciprocal small-signal
; gain) leaves more level in the folded signal than full inverse compensation.
        asr     #$10,a,a
        move    a1,n1
        move    #>$fab1e0,r1
        move    (r1)+n1
        move    p:(r1),a
        move    a,x:(r7+$1f)
        bra     shfoldgainready
shfoldunity:
        move    #>$7fffff,a
        move    a,x:(r7+$1f)
shfoldgainready:
; DRV multiplies the dry path by 1 + 8*DRV. Its reciprocal is
; (1/16) / (1/16 + DRV/2); combine with FOLD compensation.
        move    x:(r7+$10),a
        tst     a
        beq     shdrvunity
        asr     #$1,a,a
        move    #>$080000,b
        add     b,a
        move    a,x0
        move    #>$080000,a
        andi    #$fe,ccr
        do      #$18,>shdrvquot
        div     x0,a
shdrvquot:
        move    a0,y1
        bra     shdrvcombine
shdrvunity:
        move    #>$7fffff,y1
shdrvcombine:
        move    x:(r7+$1f),x0
        mpy     x0,y1,a
        move    a,x:(r7+$1f)
        move    x:(r6+$2),a             ; CLIP -> thresh = 1 - CLIP*0.875/128
        and     #>$7f0000,a
        move    a,x:(r7+$12)            ; raw CLIP (0 = skip stage)
        move    a,x0
        move    #$70,y1                  ; 0.875 (short immediate: bits 23-16)
        mpy     x0,y1,a
        move    #>$7fffff,b
        sub     a,b
        move    #$10,x0                  ; floor ~0.125 so it never gates to 0 (short immediate: bits 23-16)
        cmp     x0,b
        tlt     x0,b
        move    b,x:(r7+$0c)            ; thresh
        move    x:(r6+$3),a             ; CRSH
        and     #>$7f0000,a
        move    a,x:(r7+$13)
; BRR depth n = 1 + kn/8 (1..16), clamp 12 -- asr n / asl n keeps level
        asr     #$13,a,a                ; kn>>3 → 0..15
        add     #$1,a                   ; (6-bit immediate)
        move    #>$c,x0
        cmp     x0,a
        tgt     x0,a
        move    a,x:(r7+$0a)
; SRR inc: $400000 = 1.0. CRSH>0 starts at $200000 (hold ~2), then
; asr by kn/16 more. Floor $008000 (~128-sample hold).
        move    x:(r7+$13),a
        and     #>$7f0000,a
        asr     #$14,a,a                ; kn>>4 → 0..7
        move    #$20,b                   ; at least 2-sample hold (short immediate: bits 23-16)
        tst     a
        beq     shc0
        asr     #$1,b,b
        move    #>$1,x0
        cmp     x0,a
        ble     shc0
        asr     #$1,b,b
        move    #>$2,x0
        cmp     x0,a
        ble     shc0
        asr     #$1,b,b
        move    #>$3,x0
        cmp     x0,a
        ble     shc0
        asr     #$1,b,b
        move    #>$4,x0
        cmp     x0,a
        ble     shc0
        asr     #$1,b,b
        move    #>$5,x0
        cmp     x0,a
        ble     shc0
        asr     #$1,b,b
        move    #>$6,x0
        cmp     x0,a
        ble     shc0
        asr     #$1,b,b
shc0:
        move    #>$008000,x0
        cmp     x0,b
        tlt     x0,b
        move    b,x:(r7+$0b)
        move    x:(r6+$4),a             ; FDBK / 4 (loop gain capped at 0.25)
        and     #>$7f0000,a
        asr     #$2,a,a
        move    a,x:(r7+$14)
        move    x:(r6+$5),a             ; MIX; 127 -> full scale
        and     #>$7f0000,a
        move    #$7f,x0                  ; (short immediate: bits 23-16)
        cmp     x0,a
        move    #>$7fffff,x0
        teq     x0,a
        move    a,x:(r7+$15)
; Page 2: PARAM_PAGES §6 — slot 6/7 share $c (knob / companion), slot 8 is $d.
; Reading $6/$7/$8 left MODE/TONE/RATE dead on the unit and in dsp_host.
        move    x:(r6+$c),a             ; MODE slot 6 = $c bits 16-23
        and     #>$7f0000,a
        asr     #$10,a,a
        move    a,x:(r7+$16)
        move    x:(r6+$c),a             ; TONE slot 7 = $c bits 8-15
        and     #>$7f00,a
        asl     #$8,a,a                 ; -> TONE<<16 like page-1 knobs
        asr     #$1,a,a                 ; /2 for lp coeff
        move    #$04,x0                  ; floor so dark still moves (short immediate: bits 23-16)
        add     x0,a
        move    a,x:(r7+$17)
        move    x:(r6+$d),a             ; RATE slot 8 = $d bits 16-23
        and     #>$7f0000,a
        asr     #$4,a,a                 ; /16 so wraps are audible
        move    #>$001000,x0
        add     x0,a
        move    a,x:(r7+$18)
; LIMIT_THRESHOLD
; ---- CHAOS polarity (block rate) ------------------------------------------
        move    x:(r7+$16),a
        move    #>$2,x0
        cmp     x0,a
        bne     sh00
        move    x:(r7+$08),a
        move    x:(r7+$18),x0
        add     x0,a
        move    a,x:(r7+$08)
        move    a1,b                    ; wrap when high bits flip through 0
        tst     b
        bpl     sh00
        move    x:(r7+$07),a
        neg     a
        move    a,x:(r7+$07)
        clr     a
        move    a,x:(r7+$08)
sh00:
; ---- block setup: what the sample loop holds in registers (none of them addresses memory)
; n1 FOLD, n2 the clip threshold, n6 its negative, n3 CLIP, n4 MODE - 1, r5 CRSH, n5 the bits
; to drop, r1 the block's peak, r2 the hold's wrap flag; and the table r3 walks, one half a channel.
        clr     a
        move    x:(r7+$0c),x0
        sub     x0,a
        move    x0,n2
        move    a,n6
        move    x:(r7+$11),n1
        move    x:(r7+$12),n3
        move    x:(r7+$0a),n5
        move    x:(r7+$16),a
        sub     #$1,a
        move    a1,n4
        move    x:(r7+$13),r5
        move    x:(r7+$10),x0
        move    x0,x:(r7+$20)
        move    x0,x:(r7+$26)
        move    x:(r7+$14),x0
        move    x0,x:(r7+$21)
        move    x0,x:(r7+$27)
        move    x:(r7+$07),x0
        move    x0,x:(r7+$22)
        move    x0,x:(r7+$28)
        move    x:(r7+$17),x0
        move    x0,x:(r7+$23)
        move    x0,x:(r7+$29)
        move    x:(r7+$1f),x0
        move    x0,x:(r7+$24)
        move    x0,x:(r7+$2a)
        move    x:(r7+$15),x0
        move    x0,x:(r7+$25)
        move    x0,x:(r7+$2b)
        lua     (r7+$20),r3
        clr     a
        move    a,r1
        move    a,r2
; LIMIT_PREPARE
        do      n7,>sh16
        lua     (r7+$05),r4
; ---- CRSH's phase ($400000 = 1.0): one for both channels ------------------
        move    r5,b
        tst     b
        beq     sh05
        move    x:(r7+$04),b
        move    x:(r7+$0b),x0
        add     x0,b
        move    #$40,x1                 ; (short immediate: bits 23-16)
        move    b,a
        sub     x1,a
        move    a,y1
        tge     y1,b
        move    #$00,a                  ; move #imm keeps the sub's CC (clr would not) (short immediate: bits 23-16)
        move    #>$1,x0
        tge     x0,a
        move    b1,x:(r7+$04)
        move    a,r2
sh05:
; ============================= L channel ===================================
        move    x:(r0),x0               ; dry
        move    x:(r3)+,y0              ; DRV
        mpy     y0,x0,a      x:(r4),y1  ; DRV * dry; the feedback tone
        asl     #$3,a,a
        add     x0,a         x:(r3)+,x0 ; dry * (1 + 8*DRV); FDBK
        mpy     x0,y1,b
        move    a,x1                    ; the driven dry, limited
        move    x:(r3)+,y1              ; polarity (+/-1)
        tfr     x1,a         b,x0
        mac     x0,y1,a                 ; + undriven fb
; FOLD: 0 is unity, skipped
        move    n1,b
        tst     b            a,y0
        beq     sh1l
        move    n1,y1
        mpy     y1,y0,a      y0,b       ; FOLD*v; v
        asl     #$3,a,a
        add     b,a          #$40,b     ; v*(1+8*FOLD); 0.5
        add     b,a                     ; +0.5 into the triangle fold
        move    a1,x1
        move    x1,a
        abs     a
        sub     b,a
        asl     a
        move    a,y0                    ; folded, in [-1,1)
sh1l:
; CLIP: 0 skips it
        move    n3,b
        tst     b            y0,a
        beq     sh3l
        move    n2,x0                   ; the threshold
        cmp     x0,a         n6,y1      ; and its negative
        tgt     x0,a
        cmp     y1,a
        tlt     y1,a
        move    n4,b                    ; MODE - 1
        tst     b
        bne     sh2l                    ; HARD, CHAOS
; SOFT: cubic on the hard-limited value
        move    a,x0
        mpy     x0,x0,b
        move    b,y1
        mpy     x0,y1,b
        asr     #$2,b,b
        sub     b,a
sh2l:
        move    a,y0
sh3l:
; CRSH: hold a sample until the phase wraps, then drop bits (asr/asl); 0 skips it
        move    r5,b
        tst     b
        beq     sh4l
        move    r2,b                    ; 1 on a wrap
        move    x:(r7+$02),a
        move    y0,x0
        tst     b
        tne     x0,a
        tst     a
        teq     x0,a                    ; first samples: hold still 0
        move    n5,y1
        move    a,x:(r7+$02)
        asr     y1,a,a
        asl     y1,a,a
        move    a,y0
sh4l:
; the feedback tone, then the gain compensation and MIX. The feedback state is before the
; compensation, so DRV still drives CLIP and FOLD.
        move    x:(r4),b
        move    y0,a
        sub     b,a          x:(r3)+,y1 ; in - lp; TONE
        move    a,x0
        mac     x0,y1,b      x:(r3)+,y1 ; the compensation
        mpy     y1,y0,a      x:(r0),x0  ; dry
        move    b,x:(r4)+
        move    a,y0
        tfr     y0,a         x0,b
        sub     b,a          x:(r3)+,y1 ; wet - dry; MIX
        move    a,x0
        mac     x0,y1,b
        move    r1,a                    ; the block's peak, for LIM
        move    b,x:(r0)+    b,y0
        move    y0,b
        abs     b
        cmp     a,b
        tlt     a,b
        move    b,r1
; ============================= R channel ===================================
        move    x:(r0),x0               ; dry
        move    x:(r3)+,y0              ; DRV
        mpy     y0,x0,a      x:(r4),y1  ; DRV * dry; the feedback tone
        asl     #$3,a,a
        add     x0,a         x:(r3)+,x0 ; dry * (1 + 8*DRV); FDBK
        mpy     x0,y1,b
        move    a,x1                    ; the driven dry, limited
        move    x:(r3)+,y1              ; polarity (+/-1)
        tfr     x1,a         b,x0
        mac     x0,y1,a                 ; + undriven fb
; FOLD: 0 is unity, skipped
        move    n1,b
        tst     b            a,y0
        beq     sh1r
        move    n1,y1
        mpy     y1,y0,a      y0,b       ; FOLD*v; v
        asl     #$3,a,a
        add     b,a          #$40,b     ; v*(1+8*FOLD); 0.5
        add     b,a                     ; +0.5 into the triangle fold
        move    a1,x1
        move    x1,a
        abs     a
        sub     b,a
        asl     a
        move    a,y0                    ; folded, in [-1,1)
sh1r:
; CLIP: 0 skips it
        move    n3,b
        tst     b            y0,a
        beq     sh3r
        move    n2,x0                   ; the threshold
        cmp     x0,a         n6,y1      ; and its negative
        tgt     x0,a
        cmp     y1,a
        tlt     y1,a
        move    n4,b                    ; MODE - 1
        tst     b
        bne     sh2r                    ; HARD, CHAOS
; SOFT: cubic on the hard-limited value
        move    a,x0
        mpy     x0,x0,b
        move    b,y1
        mpy     x0,y1,b
        asr     #$2,b,b
        sub     b,a
sh2r:
        move    a,y0
sh3r:
; CRSH: hold a sample until the phase wraps, then drop bits (asr/asl); 0 skips it
        move    r5,b
        tst     b
        beq     sh4r
        move    r2,b                    ; 1 on a wrap
        move    x:(r7+$03),a
        move    y0,x0
        tst     b
        tne     x0,a
        tst     a
        teq     x0,a                    ; first samples: hold still 0
        move    n5,y1
        move    a,x:(r7+$03)
        asr     y1,a,a
        asl     y1,a,a
        move    a,y0
sh4r:
; the feedback tone, then the gain compensation and MIX. The feedback state is before the
; compensation, so DRV still drives CLIP and FOLD.
        move    x:(r4),b
        move    y0,a
        sub     b,a          x:(r3)+,y1 ; in - lp; TONE
        move    a,x0
        mac     x0,y1,b      x:(r3)+,y1 ; the compensation
        mpy     y1,y0,a      x:(r0),x0  ; dry
        move    b,x:(r4)+
        move    a,y0
        tfr     y0,a         x0,b
        sub     b,a          x:(r3)+,y1 ; wet - dry; MIX
        move    a,x0
        mac     x0,y1,b
        move    r1,a                    ; the block's peak, for LIM
        move    b,x:(r0)+    b,y0
        move    y0,b
        abs     b
        cmp     a,b
        tlt     a,b
        move    b,r1
        lua     (r7+$20),r3
sh16:
        nop
        move    r1,x:(r7+$1d)
; LIMIT_FINISH
        rts
