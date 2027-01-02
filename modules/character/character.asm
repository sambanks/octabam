; CYCLES_STAGE_LOOPS
; ---------------------------------------------------------------------------
; CHARACTER -- fold, texture, saturate, tilt, compress, width.
;
; Insert contract: frames in place at
; x:(r0)/x:(r0+n0), knobs from r6, state in this instance's r7 block. The
; station writes nothing to the bus; with KEY on T1 it reads two words of
; its scratch (y:$990/$991, BusDelay host's level and counter).
;
; ---- the chain, fixed order ----------------------------------------------
;   f     = fold(x * drive / peak) * peak               FOLD (held level)
;   p     = pockey2(f; TXTR)                             TXTR (0 = skip)
;   s     = TAPE: TapeHead(p; DRV) | TUBE | INFL          DRV, SAT (held level)
;   t     = tilt(s; TONE)                                TONE (64 = flat)
;   c     = t * gain(env)                                COMP (GLUE on the master)
;   w     = width(c)                                     WDTH
;   out   = x + MIX*(w - x)                              MIX
; Distortion before dynamics.
;
; ---- the compressor (JClones AC1, MIT) -------------------------------------
; AC1's console channel law for both flavours: |key| smoothed by attack /
; release, Lv = K * level_s, gr = (Lv^2/2 - 1)^2 + a*Lv clamped at 1 -- a
; dip whose depth is a = 0.75 - 0.675*COMP/128, held at its floor (Lv near
; 1.42 - 0.34a) for any louder key, where AC1 returns to unity -- and a
; makeup 1/(1 - 0.3375*COMP/128). GLUE: 0.5 / 500 ms, K = 3. COMP: 0.5 /
; 63 ms, K = 4 (release coefficient $bd0 = 3024/2^23 per sample, tau = 62.9
; ms). COMP 0 skips the stage, bit-exact. The key is the mono input, read
; from the frame (untouched until the write-back), or with KEY = T1 (page-2
; slot 7; never on the master) T1's peak |mono in| x KLVL/64, per block.
;
; ---- r7 slots -------------------------------------------------------------
;   $03 TXTR's knob (0 = skip), $04 its hold countdown (both channels), $05 the
;     hold length, $06..$0f its words in the order the loop reads them: c3 c2
;     c1 off GS mask K1 0.618 -K K; $13 the knob they were made for
;   $14 the P table's address
;   $15 T1's counter last seen, $16 blocks since it moved
;   $17 1 = the words stand (every ramp at its target, no knob moved)
;   $19 a scratch word of TAPE's
;   $1b..$1e TXTR's previous dry and held sample, L then R
;   $20 m, $24 t/2, $34 the dip's a, $35 makeup/4: the RUN values of the
;     ramps; $56..$5b their steps (0, 0, t a makeup m)
;   $40 FOLD's gain/8192, $41 its level/2 (0 = FOLD was at rest): RUN values
;     FOLD steps itself
;   $1a FOLD's held input peak
;   $18 1/(2 drive), $26 drive/32, $27 t/2, $38 a, $39 makeup/4: this block's targets
;   $21 side gain/2   $22 SAT (0 TAPE, $10000 TUBE, $20000 INFL)
;   $23 FX2-slot flag (set at init: 1 = this instance is on FX2, dry)
;   $25 master flag (1 = position 3 on A: GLUE)
;   $28..$2f the saturator's ring (m6 = 7; INFL four words, m6 = 3): TAPE G/8
;     k2 k1 k3mag d8 0.7 g3 trim, TUBE G/8 (0.5+d)/2 -d d/2 comp/2 k R scale,
;     INFL G/8 e/2 1-e scale
;   $30..$37 the compressor's ring (m5 = 7): KEY (-1 SELF, else T1's level)
;     attack release K/4 a makeup/4, two spare
;   $42/$43 L x1/y1, $44/$45 R x1/y1: TUBE's DC blockers
;   $46 tilt lp L, $47 tilt lp R, $48 level_s
;   $49/$4a L y1/y2, $4b/$4c R y1/y2: TapeHead's SVF states (/4)
;   $4e..$53 page-1 slots 0..5 glided; $54 1 once they started at the knobs,
;     $55 1 once the run values started at their targets
;   $60..$7f the wet block, L and R interleaved: a call is 16 frames at most
; init zeroes the states and the flags ($04 $13 $15..$17 $1a..$1e $25 $41..$4c
; $54 $55). Free: $00..$02, $10..$12, $1f, $3a..$3f, $4d,
; $5c..$5f.
;
; ---- the loops ------------------------------------------------------------
; One loop per stage over the block, so a mode or a skip is decided once a
; block and no sample branches (but TXTR's hold); a stage keeps its words in
; registers or walks them as a ring. r0 = the frame, r2 = the wet block, r7 =
; this instance's page.
;
; ---- the master, by position ---------------------------------------------
; On the master (dispatch position 3 on payload A, track 8) COMP runs the
; GLUE law; everywhere else the channel law. SAT is TAPE / TUBE / INFL on
; every track; no knob changes meaning by mode.
;
; Every mpy and mac uses one of the eight signed register pairs (x0,x0 y0,y0
; x1,x0 y1,y0 x0,y1 y0,x0 x1,y0 y1,x1; the assembler encodes any other order
; as mpysu). Every Tcc reads the one compare above it with
; nothing but moves between (the flag-clobber trap).
; ---------------------------------------------------------------------------

init:
; ROTINIT
; ---- FX1 ONLY: the allocator base decides, at init --------
; Modulation's idiom (modules/modulation/modulation.asm): X:0x213 points at
; this instance's entry in the base table, valid HERE and nowhere else. FX1
; slots are below 0x4000, FX2 slots at or above it. An FX2 instance runs as
; a dry pass -- proc returns before it touches a frame or the bus -- so a
; part that names this id on FX2 (the stock id both menus share) costs its
; core nothing: the rig's cycle envelope is priced with the stations on FX1
; only (tools/harness/pressure.py), and the FX2 chooser hides them.
; sub/tst rather than cmp: the cmp-encodes-as-max family (AGENTS.md).
        move    x:>$213,r4
        move    #>$ffffff,m4
        move    x:(r4),x0
        move    x0,a
        move    #>$4000,x0
        sub     x0,a                    ; base - 0x4000
        clr     b                       ; b = 0 BEFORE the tst (the flag trap)
        move    #>$1,x0
        tst     a
        tpl     x0,b                    ; base >= 0x4000: an FX2 slot
        move    b,x:(r7+$23)            ; 1 = dry pass
        clr     a
        move    a,x:(r7+$49)            ; TapeHead's SVF states, L then R
        move    a,x:(r7+$4a)
        move    a,x:(r7+$4b)
        move    a,x:(r7+$4c)
        move    a,x:(r7+$42)            ; the DC blocker's states, L then R
        move    a,x:(r7+$43)
        move    a,x:(r7+$44)
        move    a,x:(r7+$45)
        move    a,x:(r7+$46)            ; the tilt's two low-pass states, the
        move    a,x:(r7+$47)            ; compressor's level_s, the master flag:
        move    a,x:(r7+$48)            ; every slot read before written
        move    a,x:(r7+$25)            ; (verify_dirty_state)
        move    a,x:(r7+$54)            ; the glides start at the knobs,
        move    a,x:(r7+$55)            ; the ramps at their targets
        move    a,x:(r7+$15)            ; KEY's counter last seen and the
        move    a,x:(r7+$16)            ; blocks since it moved
        move    a,x:(r7+$04)            ; TXTR's countdown, its previous dries
        move    a,x:(r7+$1a)            ; FOLD's held peak
        move    a,x:(r7+$41)
        move    a,x:(r7+$1b)            ; and held samples, and the knob its
        move    a,x:(r7+$1c)            ; words were made for
        move    a,x:(r7+$1d)
        move    a,x:(r7+$1e)
        move    a,x:(r7+$13)
        move    a,x:(r7+$17)            ; the block's words not made yet
        rts

proc:
        move    x:(r7+$23),a            ; an FX2 slot: dry, nothing written
        tst     a
        bne     ch_end
; ---- THE WORDS STAND: the last block left every ramp at its target ($17) and
; no knob they are made from has moved, so the glides, the decode and the
; saturator's words are skipped (KEY and KLVL are read every block).
        move    r6,r4
        lua     (r7+$38),r5
        move    #>$ffffff,m4
        move    #>$ffffff,m5
        move    #$16,n5
        move    x:(r6+$c),a             ; SAT against the mode in use
        and     #>$ff0000,a
        move    (r5)+n5                 ; r5 -> $4e, the glides
        move    x:(r7+$22),x0
        sub     x0,a
        move    a1,y0
        move    x:(r6+$d),a             ; TXTR against the knob in use
        and     #>$007f00,a
        move    x:(r7+$03),x0
        sub     x0,a
        move    y0,b
        move    a1,x0
        or      x0,b        x:(r4)+,a
        do      #6,>ch_qck
        move    x:(r5)+,x0
        sub     x0,a
        move    x:(r4)+,a   a,y0
        or      y0,b
ch_qck:
        move    b1,x0
        move    x0,b
        tst     b
        move    x:(r7+$17),a            ; (moves keep the flags)
        bne     ch_full
        tst     a
        bne     ch_worded
ch_full:
        clr     a
        move    a,x:(r7+$17)
; ---- KNOB GLIDES (26 Sep 2026): page-1 slots 0..5 (DRV FOLD WDTH COMP
; TONE MIX) move 1/128 of the way to the knob per block into $4e..$53 and
; snap to it when the step rounds to nothing; the decode reads those. The
; first block after init ($54 = 0) starts them AT the knobs, so a knob at
; rest renders as before (tools/verify/verify_knob_clicks.py).
        move    r6,r4
        move    #>$ffffff,m4
        move    r7,r5
        move    #$4e,n5
        move    (r5)+n5
        move    #>$ffffff,m5
        move    x:(r7+$54),b
        do      #6,>ch_glz
        move    x:(r4)+,y1              ; the knob
        tst     b
        move    x:(r5),a                ; the glide (moves keep the flags)
        teq     y1,a                    ; the first block: at the knob
        move    a,x0
        move    y1,a
        sub     x0,a
        asr     #$7,a,a
        move    a,x1                    ; a0 holds the shifted-out bits: a
        move    x1,a                    ; clean reload, so Z reads a1 alone
        add     x0,a
        cmp     x0,a                    ; no progress: at the knob
        teq     y1,a
        move    a,x:(r5)+
ch_glz:
        nop
        move    #>$1,x0
        move    x0,x:(r7+$54)
; ===========================================================================
; PER-BLOCK KNOB DECODE
; ===========================================================================
        move    x:(r7+$4f),x0            ; the knob word IS FOLD/128 in Q23
        move    #$4c,y1                 ; 19/32 (short immediate: bits 23-16)
        mpy     x0,y1,a                 ; (19/32)*(FOLD/128)
        add     #>$040000,a             ; + 1/32 -> drive/32, 1x .. 19.9x
        move    a,x:(r7+$26)
        move    a,x0                    ; the denominator, >= 1/32
        move    #$02,a                   ; 1/64 (a clean load: a0 = 0) (short immediate: bits 23-16)
        andi    #$fe,ccr
        do      #$18,>norep_ch_01
        div     x0,a
norep_ch_01:
        move    a0,x0
        move    x0,x:(r7+$18)           ; 1/(2 drive)
        move    x:(r7+$52),a             ; TONE, page-1 slot 4
        and     #>$7f0000,a             ; a knob word, TONE << 16
        sub     #>$400000,a
        move    a,x:(r7+$27)            ; t/2, -0.5 .. +0.49
; COMP: the flavour's words, straight into the stage's ring ($30)
        move    x:(r7+$25),a
        tst     a
        bne     ch_cglue
        move    #>$7fffff,x0            ; COMP: K/4 = 1.0 (4x), release 63 ms
        move    x0,x:(r7+$33)
        move    #>$000bd0,x0
        move    x0,x:(r7+$32)
        bra     ch_cset
ch_cglue:
        move    #$60,x0                 ; GLUE: K/4 = 0.75 (3x), release 500 ms
        move    x0,x:(r7+$33)
        move    #>$00017c,x0
        move    x0,x:(r7+$32)
ch_cset:
        move    #>$05ce1b,x0            ; attack 0.5 ms: 1/(fs*t), both
        move    x0,x:(r7+$31)
        move    x:(r7+$51),x0           ; COMP/128
        move    #>$566666,y1            ; 0.675
        mpy     x0,y1,a
        neg     a
        add     #>$600000,a             ; a = 0.75 - 0.675*COMP/128
        move    a,x:(r7+$38)
        move    #>$2b3333,y1            ; 0.3375
        mpy     x0,y1,a
        neg     a
        add     #>$7fffff,a             ; den = 1 - 0.3375*COMP/128 (0.66..1)
        move    a,x0
        move    #$20,a                  ; num = 0.25 (a1), a2 = a0 = 0 (short: bits 23-16)
        andi    #$fe,ccr
        do      #$18,>norep_ch_02
        div     x0,a
norep_ch_02:
        move    a0,x0
        move    x0,x:(r7+$39)           ; m/4 = 0.25/den: makeup/4
; SAT (slot 6, r6+$c's knob field): the stage reads it once a block. A stored 3
; lands on TAPE.
        move    x:(r6+$c),a
        and     #>$ff0000,a
        move    a1,x:(r7+$22)           ; 0 TAPE, $10000 TUBE, $20000 INFL
ch_worded:
; ---- the master flag, BY POSITION ($45: GLUE) ---------------------------
; Track 8 is dispatch position 3 on PAYLOAD A; the mirror position on core 1
; is track 4. An insert carries no per-payload literal (an FX1 module may own
; no buffers, so the build refuses it a base), so the core is read off the
; DISPATCH TABLE: in the specialized image BusVerb (id 0x07) is real on
; payload A and ALIASED TO SEND (id 0x09) on payload B -- X:$215+7 ==
; X:$215+9 there. Under the DEV hatch everything is payload A and the test
; allows. A remix WITHOUT BusVerb has no master anywhere (its id aliases on
; both cores).
        move    x:>$21c,a               ; INIT_TABLE[REVERB SERVER]
        move    x:>$21e,x0              ; INIT_TABLE[SEND]
        cmp     x0,a
        beq     ch_nopos                ; the alias: payload B
        move    x:>$420,a               ; the track, 0..7: with the servers off
        cmp     #$4,a                   ; the tracks (AUX FRAME) core B shows
        blt     ch_nopos                ; no alias, and T4 is at $6a00 too
        move    r7,a
        and     #>$ff00,a
        move    #>$6a00,x0
        cmp     x0,a
        beq     ch_master
ch_nopos:
        clr     a
        move    a,x:(r7+$25)            ; not track 8: the channel law
        bra     ch_pos3
ch_master:
        move    #>$1,x0
        move    x0,x:(r7+$25)           ; the master: GLUE
ch_pos3:
; ---- KEY (29 Sep 2026): page-2 slot 7 (r6+$c bits 8-15) 1 = T1, the
; BusDelay host's level at y:$990, x KLVL/64 (slot 8, r6+$d's knob field);
; anything else, and the master always, keys on its own input. $30 is the
; ring's KEY word: -1 = SELF, else the level the loop holds for the block.
; A T1 counter (y:$991) that has not moved for 4 blocks reads as silence:
; no host, or boot garbage. $15 the counter last seen, $16 blocks since it
; moved (held at 8).
        move    x:(r7+$16),b
        add     #$1,b                   ; (6-bit immediate)
        move    #>$8,x1
        cmp     x1,b
        tgt     x1,b
        move    y:>$991,a
        move    x:(r7+$15),x0
        move    a,x:(r7+$15)
        cmp     x0,a                    ; nothing but moves before the Tcc
        move    #0,x1
        tne     x1,b                    ; moved: 0
        move    b,x:(r7+$16)
        move    x:(r6+$c),a             ; KEY, the companion byte
        and     #>$00ff00,a
; KEYTAP_PRE
        cmp     #>$000100,a
        bne     ch_kself
; KEYTAP_BEGIN
; Track 1..8 from KEYBUS (modules/keybus): every track's key level, the peak
; of |(L + R) / 2| over its 16-frame block, one word at X:$37F60 + track in
; the shared window, rewritten each block by the dispatcher's per-track hook
; on its own core. The same read on either core, so one copy serves both.
; a = the KEY byte << 8 on entry; the master and SELF were sent to ch_kself
; before this. The level goes through KLVL as T1's host level does.
ch_kbus:
        cmp     #>$000800,a
        bgt     ch_kself                ; a KEY byte above 8 reads as SELF
        sub     #>$000100,a
        asr     #$8,a,a                 ; the key track, 0..7, in a1
        move    a1,r1
        move    x:(r1+$37f60),x0        ; its key word
        bra     ch_klvl
; KEYTAP_END
; NOBUS_KEY
        move    x:(r7+$25),a
        tst     a
        bne     ch_kself                ; the master keys on its own input
        move    x:(r7+$16),a
        cmp     #$4,a                   ; (6-bit immediate)
        bge     ch_kzero                ; stale: silence
        move    y:>$990,x0              ; T1's peak |mono in|
ch_klvl:
        move    x:(r6+$d),a             ; KLVL, the knob field
        and     #>$7f0000,a
        move    a,y1                    ; KLVL/128
        mpy     x0,y1,a
        asl     a                       ; x KLVL/64: 64 = unity
        move    #0,x1
        tst     a                       ; nothing but moves before the Tcc
        tmi     x1,a                    ; a garbage level floors at 0
        move    a,x1                    ; the limiting move
        bra     ch_kset
ch_kzero:
        move    #0,x1
        bra     ch_kset
ch_kself:
        move    #>$ffffff,x1
ch_kset:
        move    x1,x:(r7+$30)
        move    x:(r6+$d),a             ; TXTR, page-2 slot 9, the companion byte
        and     #>$007f00,a
        move    a1,x:(r7+$03)           ; 0 = skip
        move    x:(r7+$17),a
        tst     a
        bne     ch_live                 ; the words stand
; WDTH -> the side gain. 64 = 1 (untouched), 0 = 0 (mono), 127 = ~2; mid stays
; 1, so a mono source is untouched at every setting. STORED HALVED (the knob's
; own value, WDTH/128): a gain near 2 would wrap the word, so the product is
; doubled back in the accumulator's guard bits.
        move    x:(r7+$50),a            ; WDTH, page-1 slot 2
        move    a1,x:(r7+$21)           ; side gain / 2
; ---- BYPASS: the defaults are a bit-exact passthrough ---------------------
; DRV 0, FOLD 0, TONE 64, COMP 0, MIX 127, WDTH 64, TXTR 0. Every part that
; ever chose LO-FI runs this after the flash, so the neutral block does
; nothing at all.
        move    x:(r7+$4e),a            ; DRV
        tst     a
        bne     ch_live
        move    x:(r7+$4f),a            ; FOLD
        tst     a
        bne     ch_live
        move    a,x:(r7+$41)            ; at rest: ch_stages says why
        move    a,x:(r7+$1a)
        move    x:(r7+$27),a            ; the tilt's t/2 (TONE 64 = 0)
        tst     a
        bne     ch_live
        move    x:(r7+$51),a            ; COMP
        tst     a
        bne     ch_live
        move    x:(r7+$03),a            ; TXTR
        tst     a
        bne     ch_live
        move    x:(r7+$21),a            ; side gain/2: 64 -> exactly 0.5
        move    #$40,x0
        cmp     x0,a
        beq     ch_end
ch_live:
        move    #>$ffffff,x0
        move    x0,m1                   ; every pointer linear; a stage that
        move    x0,m2                   ; walks a ring puts its m back
        move    x0,m3
        move    x0,m4
        move    x0,m5
        move    x0,m6
        move    r7,r2
        move    #$60,n2
        move    #$2,n4
        move    (r2)+n2                 ; r2 -> the wet block, from here on
        move    x:(r7+$17),a
        tst     a
        bne     ch_stages               ; the words stand
        move    #>$fab1e0,x0            ; the P table: TUBE, TAPE_D8, T
        move    x0,x:(r7+$14)
; ---- the saturator's ring at $28, the mode's words in the order its loop
; reads them, eight (INFL four): the chip has only ever run power-of-two
; modulos (stock m = $3ff, $7f, $1f).
; DRV's drive into the curve: the saturator's input is x*G with G = 1 + 3d
; (DRV 127 = +12 dB) and its output is scaled back per mode -- INFL by 1/G
; (unity small signal), TUBE by (1+d)/G, TAPE not at all (TapeHead's own trim
; holds its small signal at unity and its smoothstep compresses the rest;
; with 1/G on top a loop sat 18 dB under dry at DRV 127).
        move    x:(r7+$4e),a            ; d = DRV/128, glided
        tst     a           a,x1
        beq     ch_wsat                 ; DRV 0: the stage is skipped
        lua     (r7+$28),r3
        move    #$30,y1                 ; 0.375 (short immediate: bits 23-16)
        mpy     y1,x1,a
        add     #>$100000,a             ; G/8 = 0.125 + 0.375 d
        move    x:(r7+$14),r5           ; the P table: TUBE first
        move    a,x0
        move    x0,x:(r3)+              ; the ring's first word in every mode
        move    x:(r7+$22),b
        tst     b
        bne     ch_wscaled
; TAPE: d8 = d/8 from TAPE_D8 (the 17 words after TUBE's 34), interpolated over
; DRV/128 (idx = DRV >> 19, frac = the 19 bits under it).
        move    #$22,n5                 ; 34 (short immediate: an integer)
        move    x1,a
        asr     #$13,a,a
        move    (r5)+n5                 ; r5 = TAPE_D8
        move    a1,n5
        move    x1,a
        and     #>$7ffff,a
        asl     #$4,a,a
        move    a,x0                    ; frac
        move    (r5)+n5
        move    #>$3fb89c,x1            ; k2 = 0.4978: the split at its middle (3.7 kHz)
        move    x1,x:(r3)+
        move    #>$5b6db7,x1            ; k1 = 5/7
        move    x1,x:(r3)+
        move    #>$5935a7,x1            ; k3mag = 1.4 k2
        move    x1,x:(r3)+
        move    p:(r5)+,y0              ; D8[idx]
        move    p:(r5),b                ; D8[idx+1]
        move    y0,a
        sub     a,b                     ; diff (> 0: the table rises)
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        move    a,x0                    ; d8 = d/8, 0.1 .. 0.98
        move    x0,x:(r3)+
        move    #>$59999a,x1            ; the smoothstep's 0.7
        move    x1,x:(r3)+
        move    #>$983444,x1            ; g3*trim = -0.81
        move    x1,x:(r3)+
        move    #>$0ba2e9,a             ; 1/11 (a clean load: a0 = 0)
        andi    #$fe,ccr                ; carry clear
        do      #$18,>norep_ch_04
        div     x0,a                    ; 24 quotient bits land in a0
norep_ch_04:
        move    a0,x0                   ; (1/11)/d8, flat unity
        move    x0,a
        add     #>$02fb7f,a             ; 0.0233
        move    a,x:(r3)+               ; the trim
        bra     ch_wsat
; the other two scale their output: 1/G
ch_wscaled:
        move    #$08,y1                 ; 1/16
        move    y1,a                    ; a clean load: a0 = 0 for the divide
        andi    #$fe,ccr
        do      #$18,>norep_ch_05
        div     x0,a                    ; (1/16)/(G/8) = 1/(2G) in a0
norep_ch_05:
        move    a0,x0
        move    x0,a
        asl     #$1,a,a                 ; 1/G, 1.0 at DRV 0 (the store limits)
        move    a,x0
        cmp     #>$10000,b
        beq     ch_wtube
; INFL
        move    x1,a
        asr     #$1,a,a
        move    a,x:(r3)+               ; e/2
        move    #>$7fffff,a
        sub     x1,a
        move    a,x:(r3)+               ; 1 - e
        move    x0,x:(r3)+              ; the output scale
        bra     ch_wsat
; TUBE
ch_wtube:
        move    x0,y0                   ; 1/G
        move    x1,a
        move    #>$37445f,y1            ; 0.43175 = 1.727/4
        mpy     y1,x1,b
        add     #>$200000,b             ; (1 + 1.727 d)/4
        asr     #$1,a,a
        move    a,n1                    ; d/2
        add     #>$200000,a             ; (0.5 + d)/2
        move    b,x0
        move    a,x:(r3)+               ; the input gain, halved
        move    a,y1
        mpy     x0,y1,b                 ; D8
        clr     a
        sub     x1,a
        move    a,x:(r3)+               ; the negative half's scale: -d
        move    n1,x:(r3)+              ; the positive half's: d/2
        move    b,x0                    ; den
        move    #$08,y1                 ; 1/16
        move    y1,a                    ; a clean load: a0 = 0 for the divide
        andi    #$fe,ccr                ; carry clear
        do      #$18,>norep_ch_03
        div     x0,a                    ; 24 quotient bits land in a0
norep_ch_03:
        move    a0,x0
        move    x0,x:(r3)+              ; comp/2
        move    #>$7fffff,x0            ; the DC blocker's k = 1.0
        move    x0,x:(r3)+
        move    #>$7fdf3b,x0            ; the DC blocker's R = 0.999
        move    x0,x:(r3)+
        move    n1,a
        add     #>$400000,a             ; (1 + d)/2
        move    a,y1
        mpy     y1,y0,a
        asl     #$1,a,a
        move    a,x:(r3)+               ; the output scale: (1 + d)/G
ch_wsat:
; ---- THE RAMPS (26 Sep 2026): t a makeup m are RUN values, stepped once a
; sample while any of them moves; steps at $58..$5b. $56 and $57 stay 0: FOLD
; steps its own two.
        clr     a
        move    a,x:(r7+$56)
        move    a,x:(r7+$57)
        lua     (r2-$8),r6              ; $58, the steps
        lua     (r7+$24),r5
        move    x:(r7+$27),y1           ; t/2
        bsr     ch_rset
        lua     (r7+$34),r5
        move    x:(r7+$38),y1           ; the dip's a
        bsr     ch_rset
        move    x:(r7+$39),y1           ; makeup/4
        bsr     ch_rset
        lua     (r7+$20),r5
        move    x:(r7+$53),y1           ; m = MIX/128
        bsr     ch_rset
; Every ramp at its target (and this not the first block): the words made
; here stand until a knob moves ($17).
        clr     b           (r6)-
        do      #6,>ch_hfz
        move    x:(r6)-,x0
        or      x0,b
ch_hfz:
        move    b1,x0
        move    x0,b
        clr     a
        move    x:(r7+$55),x0
        tst     b
        teq     x0,a
        move    a,x:(r7+$17)
        move    #>$1,x0
        move    x0,x:(r7+$55)
ch_stages:
; The stages with ramped words (fold, tilt, compress, mix) are each an outer
; loop that steps the words and an inner one that runs samples: at rest one
; pass of n7 samples (the steps are 0), n7 passes of one sample while the
; stage's own words move. n3 = the passes, n0 = the samples a pass.
; ===========================================================================
; THE STAGES, each over the block: the frame at r0 stays the dry input until
; MIX writes it back; the wet block is at $60..$7f, L and R interleaved.
; ===========================================================================
        move    r0,r1
        move    r2,r4
; ---- FOLD 0 at rest: the sample with its last bit clear. $41 = 0 tells FOLD
; to start at its targets when the knob leaves 0, from that block's own peak.
        move    x:(r7+$4f),a            ; FOLD, glided
        tst     a           #>$fffffe,y1
        bne     ch_fold
        clr     a
        move    a,x:(r7+$41)
        move    a,x:(r7+$1a)
        do      n7,>ch_xfzer            ; CYCLES fold/rest 1
        move    x:(r1)+,a
        and     y1,a        x:(r1)+,b
        and     y1,b
        move    a,x:(r4)+
        move    b,x:(r4)+
ch_xfzer:
        bra     ch_xfdone
; ---- FOLD: WarpFold's wrap-and-reflect, L in a and R in b. The drive is
; relative to the input: gain = drive/peak, so the knob folds a quiet track as
; much as a loud one, and the folded sample ([-1, 1)) comes out at the peak.
; peak = the input's, L and R together, falling over 80 ms. Under 1/256 (-48
; dBFS) the gain stops rising and the level stops at 1/gain, so silence and
; hiss come out at unity or folded at their own level. y1 = gain/8192, y0 =
; level/2, x1 = 0.5, the wrap's offset and the reflect's. Gain and level run in
; $40 and $41, 1/16 of the way to this block's targets a sample (r3 and r6, one
; cycle each); on an attack, where the gain is over 1.25x its target, both start
; at their targets, so gain x level never overshoots.
ch_fold:
        clr     b
        do      n7,>ch_xfpk             ; CYCLES foldpk 1
        move    x:(r1)+,a
        abs     a
        max     a,b
        move    x:(r1)+,a
        abs     a
        max     a,b                     ; b = the block's peak
ch_xfpk:
        move    r0,r1
        move    x:(r7+$1a),x0           ; the peak held
        move    #>$7f6bbb,y1            ; exp(-16/(44100 * 0.08))
        mpy     x0,y1,a
        max     a,b
        move    b,x:(r7+$1a)
        move    b,x0                    ; the peak
        move    #>$8010,a
        max     a,b
        move    b,x1                    ; the denominator, just over 1/256
        move    x0,b
        asr     b
        move    x:(r7+$18),x0           ; 1/(2 drive)
        move    #>$8000,y1              ; 1/256
        mpy     x0,y1,a
        max     a,b                     ; the level's target/2
        move    #>$8000,a               ; (a clean load: a0 = 0)
        andi    #$fe,ccr
        do      #$18,>norep_ch_07
        div     x1,a
norep_ch_07:
        move    a0,x0                   ; (1/256)/peak
        move    x:(r7+$26),y1           ; drive/32
        mpy     x0,y1,a
        move    a,y0                    ; the gain's target/8192
        move    x:(r7+$40),x1
        move    x:(r7+$41),x0
        move    x0,a
        tst     a
        beq     ch_fdset                ; from rest: at the targets
        move    y0,a
        asr     #$2,a,a
        add     y0,a
        cmp     x1,a
        bge     ch_fdrun
ch_fdset:
        move    b,x0
        move    y0,x1
ch_fdrun:
        move    x0,r6
        sub     x0,b
        asr     #$4,b,b
        move    b,n6
        move    x1,r3
        move    y0,a
        sub     x1,a
        asr     #$4,a,a
        move    a,n3
        move    #$40,x1                 ; 0.5 (short immediate: bits 23-16)
        do      n7,>ch_xfin             ; CYCLES fold/on 1
        move    (r3)+n3
        move    (r6)+n6
        move    x:(r1)+,x0              ; L in
        move    r3,y1                   ; gq
        move    r6,y0                   ; level/2
        mpy     x0,y1,a     x:(r1)+,x0  ; v/8192 ; R in
        mpy     x0,y1,b
        asl     #$c,a,a                 ; v/2
        add     x1,a                    ; (v+1)/2
        asl     #$c,b,b
        add     x1,b        a1,a        ; s = wrap(...): raw A1, a clean re-load
        abs     a
        sub     x1,a        b1,b        ; |s| - 0.5 ; R's wrap
        abs     b
        asl     a                       ; fold in [-1,1)
        sub     x1,b
        asl     b           a,x0
        mpy     y0,x0,a     b,x0
        mpy     y0,x0,b
        asl     a                       ; the fold at the input's level
        asl     b           a,x:(r4)+   ; wet L
        move    b,x:(r4)+               ; wet R
ch_xfin:
        move    r3,x:(r7+$40)
        move    r6,x:(r7+$41)
ch_xfdone:
; ---- TEXTURE: Airwindows Pockey2 (Chris Johnson, MIT, 2022). One knob k
; drives both of Pockey2's sliders: a hold of H = floor((k/128)^3 * 32)
; samples and a resolution of R = floor(2^(16 - 12k/128)) steps over the
; mu-law domain y = ln(1 + 255|x|)/ln 255. coded = the sample at y rounded
; down to a step; out = hp + blur (coded - hp), hp = the sample coded before,
; blur = 0.618 - |coded - the previous dry| floored at 0. While a sample is
; held the blur's two ends are equal, so the output is the held sample.
        move    x:(r7+$03),a
        tst     a
        beq     ch_xtexdone
        move    x:(r7+$13),x0           ; the knob the words were made for
        cmp     x0,a
        beq     ch_txgo
; The words, remade when the knob moves: c3 c2 c1 off GS mask K1 0.618 -K K
; at $06, in the order the loop reads them. R is kept as RS = R 2^s, s = 21 -
; floor(log2 R), in [2^21, 2^22): T[j] = floor(2^(21 + j/32)), j = -3k mod 32,
; with the low s bits cleared.
        move    a1,x:(r7+$13)
        asr     #$8,a,a
        move    a1,x0                   ; k
        mpy     x0,x0,a                 ; 2 k^2, an integer in a0
        asr     a
        move    a0,x1                   ; k^2
        mpy     x1,x0,a                 ; 2 k^3 in a0 (< 2^23)
        asr     #$11,a,a                ; k^3 / 2^16
        move    a0,x1
        move    x1,x:(r7+$05)           ; the hold length
        move    x0,a
        asl     a
        add     x0,a                    ; 3k
        move    a1,y0
        neg     a
        and     #$1f,a                  ; j = -3k mod 32 (6-bit immediate)
        add     #$33,a                  ; T follows TUBE and TAPE_D8, 51 words
        move    a1,n5
        move    x:(r7+$14),r5           ; the P table
        move    y0,a
        add     #$1f,a                  ; (6-bit immediate)
        asr     #$5,a,a                 ; ceil(3k/32) = 16 - floor(log2 R)
        add     #$5,a                   ; s, 5..17 (6-bit immediate)
        move    a1,n6
        move    (r5)+n5
        lua     (r7+$06),r3
        move    p:(r5)+,x1              ; T[j]
        move    #>$1,a
        do      n6,>ch_txm              ; CYCLES none made when TXTR moves
        asl     a
ch_txm:
        sub     #$1,a
        move    a1,y0                   ; the mask of a step's fraction, 2^s - 1
        move    x1,a
        and     y0,a
        move    a1,x0
        move    x1,a
        sub     x0,a
        move    a1,x0                   ; RS
        move    #>$0a20bf,x1            ; log2(m)/16 = c0 + c1 m + c2 m^2 + c3 m^3
        move    x1,x:(r3)+              ; on [0.5, 1), within 0.0007 octaves and
        move    #>$de570a,x1            ; continuous from one octave to the next
        move    x1,x:(r3)+
        move    #>$30c422,x1
        move    x1,x:(r3)+
        move    #>$400b92,y1            ; 4 ln 2 / ln 255
        mpy     x0,y1,a
        asl     #$2,a,a
        move    a,x1                    ; GS = 16 (ln 2 / ln 255) RS
        move    #>$d94756,y1            ; the loop's log2 of silence (|x| = 0), /16
        mpy     y1,x1,a
        move    a1,y1
        clr     a
        sub     y1,a                    ; off: silence codes to exactly 0
        move    a,x:(r3)+
        move    x1,x:(r3)+
        move    y0,x:(r3)+              ; the mask
        move    #>$162a41,a             ; ln 255 / 32: a clean load, a0 = 0
        andi    #$fe,ccr
        do      #$18,>norep_ch_06
        div     x0,a
norep_ch_06:
        move    a0,x0                   ; K1 = (ln 255 / 32) / RS, under 0.7
        move    x0,x:(r3)+
        move    #>$4f1bbd,x0            ; the blur's 0.618034
        move    x0,x:(r3)+
        move    #>$ff7f7f,x0            ; -1/255
        move    x0,x:(r3)+
        move    #>$8081,x0              ; 1/255
        move    x0,x:(r3)+
ch_txgo:
        lua     (r7+$0e),r6             ; the words, at -K
        lua     (r7+$1b),r3             ; L: the previous dry, hp
        move    #$a,n6
        move    r2,r4
        move    x:(r7+$05),a            ; H
        cmp     #$1,a                   ; (6-bit immediate)
        bgt     ch_txhold
        move    n7,n5
        sub     #$1,a                   ; H 0 or 1: every sample is coded, a
        move    a,x:(r7+$04)            ; channel at a time
        bsr     ch_txc
        lua     (r2+$1),r4
        lua     (r7+$1d),r3             ; R
        bsr     ch_txc
        bra     ch_xtexdone
; H > 1: one countdown for both channels
ch_txhold:
        move    #$1,n5
        move    #$1,n4
        do      n7,>ch_thz              ; CYCLES none TXTR over 50, cheaper than below
        move    x:(r7+$04),a            ; the countdown
        tst     a
        bgt     ch_txheld
        bsr     ch_txc                  ; L, one sample
        move    (r3)+
        move    (r3)+
        bsr     ch_txc                  ; R
        move    (r3)-
        move    (r3)-
        move    x:(r7+$05),a
        bra     ch_txnext
ch_txheld:
        move    x:(r4),x0
        move    x0,x:(r3)+              ; the previous dry
        move    x:(r3)+,x0              ; hp
        move    x0,x:(r4)+
        move    x:(r4),x0
        move    x0,x:(r3)+
        move    x:(r3),x0
        move    x0,x:(r4)+
        move    (r3)-
        move    (r3)-
        move    (r3)-
ch_txnext:
        sub     #$1,a
        move    a,x:(r7+$04)
        nop
ch_thz:
        move    #$2,n4
ch_xtexdone:
; ---- SATURATE: TAPE is TapeHead, TUBE is DaTube, INFL is OInflator, a loop
; each, one channel after the other, its words the ring at $28. DRV 0 skips the
; stage, bit-exact in every mode; the saturators' states are not cleared while
; skipped: a later DRV resumes from them.
        move    x:(r7+$4e),a            ; DRV, glided
        tst     a
        beq     ch_xsatdone
        lua     (r7+$28),r6
        move    r2,r4
        move    x:(r7+$22),b
        tst     b
        beq     ch_tape
        cmp     #>$10000,b
        beq     ch_tube
        bra     ch_infl
; ---- TapeHead (JClones_TapeHead.jsfx, MIT). Xs = x*G/4; the states y1, y2
; are kept at /4 (the port's headroom: |y1| <= 1.46, |y2| <= 1.95 true), L's
; pair at $49, R's at $4b. out = (g3*clip(y3) + ss(d*y1) + ss(d*y2)) * trim,
; up to 2.2, CLIPPED (the JSFX's own output clip) before the trim. Every clip
; is a LIMITING move. g3*trim is one coefficient: the product is exact.
;   y1 += k2*y2 ; y3 = k1*y1 + y2 - x ; y2 -= k3mag*y3      (k3 = -1.4 k2)
;   ss(v) = 1.5v - 0.5v^3 on v = clip(d*y1), clip(d*y2)      (v = 32*(y1/4*d/8))
ch_tape:
        move    #$7,m6
        lua     (r2-$17),r3             ; $49
        lua     (r7+$19),r5             ; a scratch word
        move    #$2,n1
        do      #2,>ch_xapout
        move    x:(r6)+,y1              ; G/8
        move    r4,r1                   ; reads a sample ahead of r4's stores
        nop
        nop
        nop
        move    x:(r1)+n1,x0
        do      n7,>ch_xapin            ; CYCLES sat/tape 2
        mpy     x0,y1,a     x:(r3)+,b   ; y1
        asl     a           x:(r6)+,y1  ; Xs ; k2
        move    x:(r3)-,x0              ; y2
        mac     x0,y1,b     a,x1        ; y1n = y1 + k2*y2 ; Xs
        tfr     x0,a        x:(r6)+,y1  ; k1
        sub     x1,a        b,x1        ; y1n
        mac     y1,x1,a     x1,x:(r3)+  ; y3 = k1*y1n + y2 - Xs
        tfr     x0,b        x:(r6)+,y1  ; y2 ; k3mag
        move    a,x0                    ; y3
        mac     -x0,y1,b    x:(r6)+,y1  ; y2n = y2 - k3mag*y3 ; d/8
        tfr     x0,a
        asl     #$2,a,a                 ; 4*y3
        move    b,x0                    ; y2n
        mpy     x0,y1,b     x0,x:(r3)-
        mpy     y1,x1,a     a,x:(r5)    ; clip(4*y3), kept
        asl     #$5,b,b                 ; v2 = d*y2n
        asl     #$5,a,a                 ; v1 = d*y1n
        move    b,y0                    ; clip(v2)
        mpy     y0,y0,b     a,x0        ; v2^2 ; clip(v1)
        mpy     x0,x0,a                 ; v1^2
        tfr     y0,b        b,y1
        tfr     x0,a        a,x1
        mac     -y1,y0,b                ; v - v^3
        mac     -x1,x0,a
        asr     b
        asr     a
        add     y0,b        x:(r6)+,y1  ; ss(v) = 1.5v - 0.5v^3 ; 0.7
        add     x0,a        x:(r5),x1   ; clip(4*y3)
        move    b,y0
        mpy     y1,y0,b     a,x0
        mac     x0,y1,b     x:(r6)+,y1  ; 0.7 (ss1 + ss2) ; g3*trim
        mac     y1,x1,b     x:(r6)+,y1  ; + g3*trim*clip(y3) ; the trim
        move    b,x0                    ; the JSFX's output clip
        mpy     x0,y1,b     x:(r6)+,y1  ; * the trim ; G/8 again
        move    x:(r1)+n1,x0            ; the next sample
        move    b,x:(r4)+n4             ; wet
ch_xapin:
        move    (r6)-                   ; back to G/8
        lua     (r2+$1),r4
        lua     (r2-$15),r3             ; $4b
ch_xapout:
        move    #>$ffffff,m6
        bra     ch_xsatdone
; ---- OInflator (JClones_OInflator.jsfx, MIT), single band, Curve 0
; (c = 0.25), Clip on: x2 = x/2; g = 0.75 + 0.5|x2|; gx = g x2;
; y = 2e gx (1 - |gx|) + (1 - e) x2; out = 2y. e = DRV/128; g and t = 1 - |gx|
; live halved. Stateless, so both channels are one loop.
ch_infl:
        move    #$3,m6
        move    n7,a
        asl     a           x:(r6)+,y1  ; G/8
        move    a1,n5
        do      n5,>ch_xflin            ; CYCLES sat/infl 2
        move    x:(r4),x0
        mpy     x0,y1,a     #$30,b      ; 0.375 (short immediate)
        asl     #$2,a,a                 ; x2 = x*G/2
        move    #$20,y1                 ; 0.25
        abs     a           a,x1
        move    a,x0                    ; |x2|
        mac     x0,y1,b     x1,x0       ; g/2 = 0.375 + 0.25*|x2| ; x2
        move    b,y1
        mpy     x0,y1,a     #$40,b
        asl     a                       ; gx = g*x2
        abs     a           a,x0        ; gx
        asr     a
        sub     a,b                     ; t/2 = 0.5 - |gx|/2, in [0.25, 0.5]
        move    b,y1
        mpy     x0,y1,a     x:(r6)+,y1  ; gx * t/2 ; e/2
        move    a,x0
        mpy     x0,y1,a     x1,x0       ; gx * t/2 * e/2 ; x2
        asl     #$3,a,a                 ; 2e * gx * t
        move    x:(r6)+,y1              ; 1 - e
        mac     x0,y1,a                 ; + (1 - e)*x2 = y
        asl     a           x:(r6)+,y1  ; out = 2y ; the output scale
        move    a,x0                    ; LIMITING: the hard clip
        mpy     x0,y1,b     x:(r6)+,y1  ; G/8 again
        move    b,x:(r4)+               ; wet
ch_xflin:
        move    #>$ffffff,m6
        bra     ch_xsatdone
; ---- DaTube (JClones_DaTube.jsfx, MIT). The DC blocker's pair (x1, y1) is
; at $42 for L, $44 for R.
;   xin = x*(0.5 + d)                           ((0.5+d)/2, halved)
;   u   = 1 - |xin|      (may go negative: the JSFX's linear extension past
;                         +-1 is exactly the curve with u^P dropped, so the
;                         table lookup clamps u to 0 and the rest is linear)
;   T   = u - u^P, P = ln(10) + 1 = 3.3026     (TUBE_NUP: -u^P/2 at 17 points)
;   y   = xin + (d/2)*T for xin > 0, xin - d*T for xin < 0   (asymmetric: the
;                         negative half is driven twice as hard -- the tube)
;   out = 2 * y * comp(d), then the DC blocker (k = 1.0, R = 0.999 ~7 Hz: the
;                         asymmetry leaves DC).
; Everything runs HALVED (xin/2 <= 0.75, u/2, T/2, y/2) and the post gain is
; comp/4 doubled back twice. Each Tcc reads the N of the last arithmetic
; above it: moves and tfr leave it alone.
ch_tube:
        move    x:(r7+$14),r5           ; TUBE
        nop
        nop
        nop
        lua     (r5+$11),r1             ; the slopes
        lua     (r2-$1e),r3             ; $42
        move    #$7,m6
        do      #2,>ch_xubout
        move    x:(r6)+,y1              ; G/8
        do      n7,>ch_xubin            ; CYCLES sat/tube 2
        move    x:(r4),x0
        mpy     x0,y1,a     x:(r6)+,y1  ; (0.5 + d)/2
        asl     #$3,a,a                 ; x*G, up to 4 in the accumulator
        move    x:(r6)+,x1              ; -d
        move    a,y0                    ; LIMITING: the input clip
        mpy     y1,y0,a     x:(r6)+,b   ; xin/2  (|.| <= 0.75) ; d/2
        tmi     x1,b                    ; the half's own scale
        abs     a           a,x1        ; xin/2
        move    b,y0
        move    #$40,b
        sub     a,b                     ; u/2 = 0.5 - |xin/2|, in [-0.25, 0.5]
        move    b,a                     ; a = u/2, 24 bits
        tfr     a,b         #0,x0
        tmi     x0,b                    ; the lookup's max(u, 0)/2
        asr     #$12,b,b                ; >> 18 = idx (1/32 steps), 18 bits in b0
        move    b1,n1
        move    b1,n5
        move    b0,b
        lsr     b                       ; frac, Q23
        move    p:(r1+n1),y1            ; the slope, UP[idx+1] - UP[idx]  (>= 0)
        move    b1,x0
        move    p:(r5+n5),b             ; -UP[idx] = -u^P / 2
        mac     -x0,y1,b    x:(r6)+,y1  ; - frac * slope ; comp/2
        add     a,b         x1,a        ; T/2 = (u - u^P)/2 ; xin/2
        move    b,x0
        mac     y0,x0,a                 ; y/2 = xin/2 + the half's term
        move    a,x0
        mpy     x0,y1,a     x:(r3),y0   ; y*comp/4 ; the blocker's x1
        asl     #$2,a,a                 ; *4 -> y*comp: the JSFX's -6 dB default
        move    x:(r6)+,y1              ; k = 1.0
        move    a,x0                    ; x, the blocker's input (LIMITING)
        tfr     x0,a        x0,x:(r3)+  ; x1 <- x
        mac     -y1,y0,a    x:(r6)+,y1  ; x - k*x1 ; R = 0.999
        move    x:(r3),y0               ; the blocker's y1
        mac     y1,y0,a     x:(r6)+,y1  ; + R*y1 ; the output scale
        move    a,x0                    ; LIMITING: the hard clip
        mpy     x0,y1,b     a,x:(r3)-   ; the blocker's y1
        move    x:(r6)+,y1              ; G/8 again
        move    b,x:(r4)+n4             ; wet
ch_xubin:
        move    (r6)-                   ; back to G/8
        lua     (r2+$1),r4
        move    (r3)+                   ; R's pair, $44
        move    (r3)+
ch_xubout:
        move    #>$ffffff,m6
ch_xsatdone:
; ---- TONE: a tilt after the saturator, every mode ----------
; One-pole low-pass at 1.2 kHz per channel (k = 0.157), y = x + (t/2)(x - 2lp):
; TONE 127 = +3.5 dB above / -6 dB below, 0 the mirror, 64 bit-exact.
; r3 -> lp L, lp R. y0 = k, y1 = t/2; L runs in a, R in b.
        move    x:(r7+$58),a
        move    #$1,n3
        move    n7,n0
        tst     a
        beq     ch_ptilt
        move    n7,n3
        move    #$1,n0
ch_ptilt:
        lua     (r2-$1a),r3             ; $46
        lua     (r2-$8),r6              ; t/2's step, $58
        lua     (r7+$24),r5             ; t/2
        move    r2,r4
        move    #>$141893,y0            ; k
        do      n3,>ch_xtout            ; CYCLES tone 1
        move    x:(r5),a
        move    x:(r6),x0
        add     x0,a
        nop
        move    a,y1
        move    a,x:(r5)
        do      n0,>ch_xtin             ; CYCLES tone 1
        move    x:(r3)+,x0              ; lp L
        move    x:(r4)+,a               ; L
        sub     x0,a        x:(r3)-,x1  ; x - lp ; lp R
        move    x:(r4)-,b               ; R
        tfr     x0,a        a,x0
        mac     y0,x0,a                 ; lp' = lp + k (x - lp)
        sub     x1,b
        move    a,n1                    ; lp' L
        tfr     x1,b        b,x0
        mac     y0,x0,b     x:(r4)+,a
        move    n1,x1
        sub     x1,a        b,x0        ; lp' R
        sub     x1,a        x1,x:(r3)+  ; x - 2 lp'
        move    x:(r4)-,b
        sub     x0,b        x0,x:(r3)-
        sub     x0,b        a,x0
        move    x:(r4)+,a
        mac     x0,y1,a     b,x0        ; L tilted
        move    x:(r4)-,b
        mac     x0,y1,b     a,x:(r4)+   ; R tilted
        move    b,x:(r4)+
ch_xtin:
        nop
ch_xtout:
; ---- COMPRESS: COMP 0 skips the stage
; (bit-exact); else |key| smoothed by the flavour's attack / release, Lv =
; K * level_s, gr = (Lv^2/2 - 1)^2 + a*Lv, <= 1 by the limiting move --
; a dip whose floor is at Lv = 1.42 - 0.34 a -- then x *= gr * makeup on
; both channels. Lv is held at the floor, so a louder key keeps the full
; reduction where AC1's law returns to unity. Lv is carried halved.
; The key is the mono input, still untouched in the frame, or with KEY on T1
; the ring's KEY word, held for the block. The ring, eight words at $30: KEY
; attack release K/4 a makeup/4 and two spare.
        lua     (r7+$34),r5             ; a, makeup/4
        lua     (r2-$7),r6              ; their steps, $59
        move    x:(r7+$51),a            ; COMP, glided
        tst     a
        beq     ch_nocomp
        move    x:(r7+$59),a
        move    x:(r7+$5a),x0
        or      x0,a
        move    a1,x0
        move    x0,a
        move    #$1,n3
        move    n7,n0
        tst     a
        beq     ch_pkomp
        move    n7,n3
        move    #$1,n0
ch_pkomp:
        move    r0,r1
        move    r2,r4
        move    x:(r5),x0               ; the dip's a
        move    #>$15ed29,y1            ; 0.1713
        mpy     x0,y1,a
        neg     a
        add     #>$5af838,a             ; Lv/2 at the dip's floor: the limit
        move    a,x1
        lua     (r2-$18),r3             ; level_s, $48
        move    #$3,n5
        move    #$7,m5
        do      n3,>ch_xcout            ; CYCLES comp/on 1
        move    x:(r5)+,a
        move    x:(r5)-,b
        move    x:(r6)+,x0
        add     x0,a        x:(r6)-,x0
        add     x0,b
        move    a,x:(r5)+
        move    b,x:(r5)+n5             ; r5 -> KEY
        do      n0,>ch_xcin             ; CYCLES comp/on 1
        move    x:(r1)+,a               ; dry L
        move    x:(r1)+,x0              ; dry R
        add     x0,a        x:(r5)+,b   ; L + R ; the KEY word
        asr     a                       ; mono in
        abs     a           b,x0        ; |mono| ; the KEY word
        tst     b           x:(r3),b    ; nothing but moves before the Tcc; level_s
        tpl     x0,a                    ; T1: its level
        move    a,x0                    ; level
        tfr     x0,a        x:(r5)+,y1  ; attack
        sub     b,a         x:(r5)+,b   ; d = level - level_s ; release
        tpl     y1,b                    ; rising: attack
        move    x:(r3),a    a,y1        ; level_s ; d
        move    b,x0
        mac     x0,y1,a     x:(r5)+,x0  ; level_s + k*d ; K/4
        move    a,y1
        mpy     x0,y1,a     a,x:(r3)
        asl     a           #$c0,b      ; -0.5 (short immediate)
        cmp     x1,a                    ; past the dip's floor the law would
        tgt     x1,a                    ; let go: Lv stops there instead
        move    a,x0                    ; Lv/2
        mac     x0,x0,b     x:(r5)+,y1  ; (Lv/2)^2 - 0.5 ; the dip's a
        asl     b                       ; t = Lv^2/2 - 1  (-1 .. 1)
        mpy     x0,y1,a     b,x0        ; a*Lv/2 ; t
        asl     a           x:(r5)+n5,y1        ; a*Lv ; makeup/4
        mac     x0,x0,a                 ; gr = t^2 + a*Lv
        move    a,x0                    ; gr (the limiting move: <= 1)
        mpy     x0,y1,a     x:(r4)+,x0
        move    a,y1                    ; gr*makeup/4
        mpy     x0,y1,a     x:(r4)-,x0
        mpy     x0,y1,b
        asl     #$2,a,a
        asl     #$2,b,b
        move    a,x:(r4)+
        move    b,x:(r4)+
ch_xcin:
        lua     (r7+$34),r5
ch_xcout:
        move    #>$ffffff,m5
        bra     ch_xcdone
ch_nocomp:
        move    x:(r5)+,a               ; the ramps run on
        move    x:(r5)-,b
        move    x:(r6)+,x0
        move    x:(r6),x1
        do      n7,>ch_xcoff            ; CYCLES comp/off 1
        add     x0,a
        add     x1,b
ch_xcoff:
        move    a,x:(r5)+
        move    b,x:(r5)
ch_xcdone:
; ---- WIDTH: mid stays, side scales; then MIX, and the write back ---------
        move    x:(r7+$5b),a
        move    #$1,n3
        move    n7,n0
        tst     a
        beq     ch_pmix
        move    n7,n3
        move    #$1,n0
ch_pmix:
        lua     (r2-$5),r6              ; m's step, $5b
        lua     (r7+$20),r5             ; m
        move    r2,r4
        move    x:(r7+$21),x1           ; side gain / 2
        do      n3,>ch_xmout            ; CYCLES mix 1
        move    x:(r5),a
        move    x:(r6),x0
        add     x0,a
        nop
        move    a,y1                    ; m
        move    a,x:(r5)
        do      n0,>ch_xmin             ; CYCLES mix 1
        move    x:(r4)+,a               ; wet L
        move    x:(r4)+,x0              ; wet R
        add     x0,a        a,b
        sub     x0,b
        asr     a
        asr     b
        move    a,y0                    ; mid
        move    b,x0                    ; side
        mpy     x1,x0,b
        asl     b                       ; the halving undone in the guard bits
        tfr     y0,a
        move    b,x0                    ; scaled side
        add     x0,a                    ; mid + side
        tfr     y0,b        x:(r0)+,y0  ; dry L
        sub     x0,b        a,x0        ; mid - side = wet R ; wet L, limited as a store would
        tfr     x0,a
        sub     y0,a        b,x0        ; wet R, limited
        tfr     x0,b        x:(r0)-,x0  ; dry R
        sub     x0,b
        asr     a
        asr     b
        move    x:(r0),a    a,y0        ; dry L ; (wet L - dry L)/2
        mac     y1,y0,a
        mac     y1,y0,a     b,y0        ; out = dry + 2 m (wet - dry)/2 ; (wet R - dry R)/2
        tfr     x0,b
        mac     y1,y0,b     a,x:(r0)+
        mac     y1,y0,b
        move    b,x:(r0)+
ch_xmin:
        nop
ch_xmout:
        move    #$1,n0
ch_end:
        rts

; ---------------------------------------------------------------------------
; ch_txc -- Pockey2 on n5 samples of one channel (TEXTURE above). r4 -> the
; samples (n4 their step), r3 -> the previous dry and hp, r6 -> the words, at
; -K (n6 = 10); all but r4 come back as they were.
; X = |x| + 1/255 carries the dry's sign in x1. y's log2 comes from the
; exponent (clb, normf) and a cubic in the mantissa; S = off + GS log2(X) has
; its steps at multiples of 2^s, so the mask leaves the fraction of a step,
; u = that x ln 255 / R, and rounding y down to its step is
;   |coded| = X e^-u - 1/255 = |x| - X (u - u^2/2), run on t = u/2.
; ---------------------------------------------------------------------------
ch_txc:
        move    x:(r6)+,x1              ; -K
        do      n5,>ch_txe              ; CYCLES txtr 2
        move    x:(r4),a                ; the dry
        tst     a           x:(r6)+,b   ; K
        tmi     x1,b
        add     b,a         (r6)-n6     ; X, signed
        move    x:(r6)+,y0              ; c3
        abs     a           a,x1
        clb     a,b                     ; b1 = the exponent
        normf   b1,a                    ; m in [0.5, 1)
        asl     #$13,b,b                ; the exponent / 16
        move    x:(r6)+,a   a,y1        ; c2 ; m
        mac     y1,y0,a
        move    x:(r6)+,a   a,y0        ; c1
        mac     y1,y0,a
        move    x:(r6)+,a   a,y0        ; off
        mac     y1,y0,b     x:(r6)+,y1  ; log2(X)/16 ; GS
        move    b,x0
        mac     x0,y1,a     x:(r6)+,y0  ; S ; the mask
        and     y0,a        x:(r6)+,y1  ; K1
        move    a1,x0                   ; the fraction of a step
        mpy     x0,y1,a     x:(r3),y1   ; the previous dry
        asl     #$4,a,a
        move    a,x0                    ; t = u/2
        mac     -x0,x0,a    x:(r4),b    ; t - t^2 ; the dry again
        move    a,y0
        mac     -x1,y0,b    b,x:(r3)+   ; coded ; the new previous dry
        mac     -x1,y0,b    x:(r6)+,a   ; 0.618
        move    b,y0
        sub     y1,b        x:(r3),x1   ; coded - the previous dry ; hp
        abs     b           #0,x0
        sub     b,a         y0,x:(r3)-  ; blur ; the new hp
        tmi     x0,a                    ; floored at 0
        move    a,x0
        tfr     x1,a
        mac     -x1,x0,a
        mac     y0,x0,a     x:(r6)+,x1  ; hp + blur (coded - hp) ; -K
        move    a,x:(r4)+n4
ch_txe:
        move    (r6)-
        rts

; ---------------------------------------------------------------------------
; ch_rset -- one ramped word, per block (26 Sep 2026). The word is a RUN value
; its stage steps once per sample, 1/16 of the way from where the last block
; ended to this block's target (Spectrum's cutoff ramp form); a step that
; rounds to 0 puts it on the target, and the first block after init ($55 = 0)
; starts it there.
; In: y1 = the target, r5 -> the word, r6 -> its step. Out: r5 and r6 each one
; on. Clobbers a, b, x0, y0.
; ---------------------------------------------------------------------------
ch_rset:
        move    x:(r7+$55),b
        tst     b
        move    x:(r5),b                ; the run value (moves keep the flags)
        teq     y1,b                    ; the first block: at the target
        move    b,x0
        move    y1,a
        sub     x0,a
        asr     #$4,a,a                 ; the step per sample
        move    a,y0                    ; a0 holds the shifted-out bits: a
        move    y0,a                    ; clean reload, so Z reads a1 alone
        tst     a
        teq     y1,b                    ; a step of 0: at the target
        move    a,x:(r6)+
        move    b,x:(r5)+
        rts
