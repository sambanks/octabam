; ---------------------------------------------------------------------------
; CHARACTER -- fold, texture, saturate, tilt, compress, width.
;
; Insert contract: frames in place at
; x:(r0)/x:(r0+n0), knobs from r6, state in this instance's r7 block. The
; station writes nothing to the bus; with KEY on T1 it reads two words of
; its scratch (y:$990/$991, BusDelay host's level and counter).
;
; ---- the chain, fixed order ----------------------------------------------
;   f     = fold(x * gain) / gain                       FOLD (held level)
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
; dip around Lv = 1 whose depth is a = 0.75 - 0.675*COMP/128 -- and a
; makeup 1/(1 - 0.3375*COMP/128). GLUE: 0.5 / 500 ms, K = 3. COMP: 0.5 /
; 63 ms, K = 4 (release coefficient $bd0 = 3024/2^23 per sample, tau = 62.9
; ms). COMP 0 skips the stage, bit-exact. The key is the mono input, read
; from the frame (untouched until the write-back), or with KEY = T1 (page-2
; slot 7; never on the master) T1's peak |mono in| x KLVL/64, per block.
;
; ---- r7 slots -------------------------------------------------------------
; per block, read into the rings before the loop:
;   $18 fold trim/2 (1/128)/gq   $20 m (MIX)   $21 fold gain/64 (gq)
;   $22 K/4   $24 tilt t/2   $26 COMP amount   $27 makeup/4   $28 the dip's a
;   $29 sat mode (0 TAPE = TapeHead, 1 TUBE = DaTube, 2 INFL = OInflator)
;   $2a TAPE trim (1/11)/d8 + 0.023   $2b width side gain/2
;   $2d attack coeff   $2e release coeff
;   $30 k2   $31 k3mag   $3e d/8 (TAPE)
;   $32 G/8   $33 the output scale after the curve (1, (1+d)/G, 1/G by mode)
;   $37 d/2   $38 -d   $39 comp/2   $3f (0.5+d)/2 (TUBE)   $3a e/2   $3b 1-e (INFL)
;   $4d DRV == 0: skip the saturator
;   $25 master flag (1 = position 3 on A: GLUE), $23 FX2-slot flag (set at
;     init: 1 = this instance is on FX2, dry)
; persistent, zeroed at init, walked by r3 in the loop:
;   $42/$43 L x1/y1, $44/$45 R x1/y1: TUBE's DC blockers
;   $46 tilt lp L, $47 tilt lp R, $48 level_s (r3 rests here)
;   $49/$4a L y1/y2, $4b/$4c R y1/y2: TapeHead's SVF states (/4)
; per sample:
;   $19 wet L, $1a wet R (r4 -> $1a at the loop's head)
;   $60..$6f the main ring (r5, m5 = 15), in the order the sample reads
;     them: the head flag (< 0 a ramp is moving, > 0 folds, 0 no fold), gq,
;     trim/2, the SAT word (1 TUBE, 0 TAPE, -1 = DRV 0 skips, -2 INFL, -3 = TXTR first, then $12's), k
;     (the tilt's 0.157), t/2, $26, the KEY word $17, $2d $2e $22 $28 $27,
;     a spare, $2b $20. COMP off steps over its six words and the spare
;     (n5 = 7, else 1)
;   $70..$7f the SAT ring (r6, m6 = 15 in every mode -- the chip has only
;     ever run power-of-two modulos), both channels, each between G/8 and
;     the output scale: TAPE k2 k1 k3mag d8 g3 0.7 trim (R without g3 and
;     0.7), TUBE (0.5+d)/2 -d d/2 comp/2 k R, INFL e/2 1-e. TAPE and TUBE
;     fill all sixteen; INFL's remainder is stepped once per sample by
;     (r6)+n6 (n6 = 8)
; n3 is r3's step from level_s to the SAT stage's states or the tilt's (6
; TUBE, 7 TAPE from its own end, 2 INFL and the skip).
; knob glides and ramps (26 Sep 2026):
;   $4e..$53 page-1 slots 0..5 glided; $54 1 once they started at the
;   knobs, $55 1 once the ring's run values started at their targets (both
;   zeroed at init); $56..$5b (r4 + $3c) the per-sample steps of gq trim t,
;   a makeup m (per block), whose run values are their main-ring words
;   $15 T1's counter last seen, $16 blocks since it moved (both zeroed at
;     init), $17 the KEY word (per block: -1 SELF, else T1's level)
;   TXTR (Pockey2): $03 the knob (0 = skip), $04 the hold countdown (both
;     channels, zeroed at init), $05 the hold length, $06..$0f in the order the
;     loop reads them: RS mask DEC's offset inv 0.618 hL lastL 0.618 hR lastR
;     (h and last zeroed at init), $12 the SAT word proper, $13 the knob the
;     words were made for, $14 the P table's address
; free: $1b..$1f, $2c, $2f, $34..$36, $3c/$3d, $40/$41, $5c..$5f
;
; ---- the master, by position ---------------------------------------------
; On the master (dispatch position 3 on payload A, track 8) COMP runs the
; GLUE law; everywhere else the channel law. SAT is TAPE / TUBE / INFL on
; every track; no knob changes meaning by mode.
;
; CYCLES_FORWARD_BRANCHES -- the branches in the sample loop are forward and
; skip work, so the word span is the worst-case cycle count
; (tools/build/cycle_count.py). The saturation character and the
; compressor mode are per-block coefficients for that reason: a dispatch
; inside the loop cannot be priced.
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
        move    a,x:(r7+$04)            ; TXTR's countdown, its held samples
        move    a,x:(r7+$0b)            ; and previous dries, and the knob its
        move    a,x:(r7+$0c)            ; words were made for
        move    a,x:(r7+$0e)
        move    a,x:(r7+$0f)
        move    a,x:(r7+$13)
        rts

proc:
        move    x:(r7+$23),a            ; an FX2 slot: dry, nothing written
        tst     a
        bne     ch_end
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
; MIX: page-1 slot 5 since 16 Sep 2026; TONE page-1 slot 4 since 20 Sep
        move    x:(r7+$53),a             ; a knob word: bit 23 clear, a2 = 0
        move    a1,x:(r7+$20)           ; m (a1 straight to memory)
        move    x:(r7+$4f),x0            ; the knob word IS FOLD/128 in Q23
        move    #$5e,y1                 ; 47/64 (short immediate: bits 23-16)
        mpy     x0,y1,a                 ; (47/64)*(FOLD/128)
        add     #>$020000,a             ; + 1/64 -> gain/64, 0.016 .. 0.75
        move    a,x:(r7+$21)            ; gq
        move    a,x0                    ; gq = the denominator, >= 1/64
        move    #$01,a                   ; 1/128 (a clean load: a0 = 0) (short immediate: bits 23-16)
        andi    #$fe,ccr
        do      #$18,>norep_ch_01
        div     x0,a
norep_ch_01:
        move    a0,x0
        move    x0,x:(r7+$18)           ; fold trim/2
; DRV 0 skips the saturation stage (a per-block flag, $4d; a forward skip
; per sample), so DRV 0 is bit-exact in every mode. The saturators' states
; are not cleared while skipped: a later DRV resumes from them.
        move    x:(r7+$4e),a             ; DRV
        clr     b                       ; b = 0 BEFORE the tst (the flag trap)
        move    #>$1,x0
        tst     a
        teq     x0,b                    ; DRV == 0 -> skip flag 1
        move    b,x:(r7+$4d)
        move    x:(r7+$52),a             ; TONE, page-1 slot 4
        and     #>$7f0000,a             ; a knob word, TONE << 16
        sub     #>$400000,a
        move    a,x:(r7+$24)            ; t/2, -0.5 .. +0.49
; COMP amount, straight from the knob
        move    x:(r7+$51),x0
        move    x0,x:(r7+$26)
        move    x:(r7+$25),a
        tst     a
        bne     ch_cglue
        move    #>$7fffff,x0            ; COMP: K/4 = 1.0 (4x), release 63 ms
        move    x0,x:(r7+$22)
        move    #>$000bd0,x0
        move    x0,x:(r7+$2e)
        bra     ch_cset
ch_cglue:
        move    #$60,x0                 ; GLUE: K/4 = 0.75 (3x), release 500 ms
        move    x0,x:(r7+$22)
        move    #>$00017c,x0
        move    x0,x:(r7+$2e)
ch_cset:
        move    #>$05ce1b,x0            ; attack 0.5 ms: 1/(fs*t), both
        move    x0,x:(r7+$2d)
        move    x:(r7+$26),x0           ; COMP/128
        move    #>$566666,y1            ; 0.675
        mpy     x0,y1,a
        neg     a
        add     #>$600000,a             ; a = 0.75 - 0.675*COMP/128
        move    a,x:(r7+$28)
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
        move    x0,x:(r7+$27)           ; m/4 = 0.25/den: makeup/4
; SAT (slot 6, r6+$c's knob field) -> the mode flag $29 and per-mode words,
; so the sample loop's SAT stage is a MODEFORK: TAPE (0) = TapeHead, TUBE (1)
; = DaTube, INFL (2) = OInflator (JClones, MIT). A stored 3 lands on TAPE.
; Per-mode words, all from DRV = d (0..0.992):
;   TUBE  $37 = d/2 (the positive half's scale)  $38 = d (the negative half's)
;         ($4c = (0.5 + d)/2 input gain and $39 = comp/2)
;   INFL  $3a = e/2 with e = d            $3b = 1 - e
        clr     a
        move    a,x:(r7+$29)            ; sat mode: 0 = TAPE
        move    x:(r6+$c),a             ; SAT, slot 6 = $c's knob field
        and     #>$ff0000,a
        cmp     #>$10000,a
        beq     ch_stube
        cmp     #>$20000,a
        beq     ch_sinfd
        bra     ch_sdone                ; TAPE (a stored 3 too)
ch_stube:
        move    #>$1,x0
        move    x0,x:(r7+$29)           ; sat mode 1: TUBE
        move    x:(r7+$4e),a             ; d = DRV/128
        move    a,x0
        asr     #$1,a,a
        move    a,x:(r7+$37)            ; the positive half: d/2
        clr     a
        sub     x0,a
        move    a,x:(r7+$38)            ; the negative half: -d
                                        ; (TUBE's asymmetry leaves DC; the DC
                                        ; blocker in TUBE, R = 0.999 ~7 Hz,
                                        ; removes it)
        bra     ch_sdone
ch_sinfd:
        move    #>$2,x0
        move    x0,x:(r7+$29)           ; sat mode 2: INFL
        move    x:(r7+$4e),a             ; e = DRV/128
        move    a,x0
        asr     #$1,a,a
        move    a,x:(r7+$3a)            ; e/2
        move    #>$7fffff,a
        sub     x0,a
        move    a,x:(r7+$3b)            ; 1 - e (DRV 0 never gets here: the skip)
ch_sdone:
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
; anything else, and the master always, keys on its own input. $17 is the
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
        move    x1,x:(r7+$17)
        move    x:(r7+$4e),a             ; d = DRV/128
        move    a,x1                    ; shared by the selected saturator decode
        move    #>$fab1e0,r1            ; TUBE -- also the base of TAPE_D8
        move    #>$ffffff,m1
        move    r1,x:(r7+$14)           ; for the loop, after TXTR has used r1
        move    x:(r7+$29),b            ; mode: calculate only the active curve's words
        cmp     #>$1,b
        beq     onlysat_tube_decode_block
        tst     b
        beq     onlysat_tape_decode_block
        bra     onlysat_decode_finish   ; INFL's coefficients were set at ch_sinfd
onlysat_tube_decode_block:
        move    r1,r2
        move    #$11,n2
        move    (r2)+n2                 ; r2 = TUBE's slopes
        move    a,x0
        move    #>$37445f,y1            ; 0.43175 = 1.727/4
        mpy     x0,y1,a
        add     #>$200000,a             ; (1 + 1.727 d)/4
        move    a,x0
        move    x1,a
        asr     #$1,a,a
        add     #>$200000,a             ; (0.5 + d)/2
        move    a,x:(r7+$3f)            ; TUBE's input gain, halved
        move    a,y1
        mpy     x0,y1,a                 ; D8
        move    a,x0                    ; den
        move    #$08,y1                 ; 1/16
        move    y1,a                    ; a clean load: a0 = 0 for the divide
        andi    #$fe,ccr                ; carry clear
        do      #$18,>norep_ch_03
        div     x0,a                    ; 24 quotient bits land in a0
norep_ch_03:
        move    a0,x0
        move    x0,x:(r7+$39)           ; comp/2
        bra     onlysat_decode_finish
onlysat_tape_decode_block:
; the P table: TUBE (DaTube's curve: 17 values, then their 17 slopes)
; then TAPE_D8 (17 words).
; ---- TapeHead's per-block words (used only by TAPE) ----------------------
; d8 = d/8 from TAPE_D8 (the 17 words after TUBE's 34), interpolated over
; DRV/128 (idx = DRV >> 19, frac = the 19 bits under it); k2 linear in
; TONE/128 (2.1 -> 5 kHz);
; k3mag = 1.4*k2 = (0.7*k2)*2. The table sits in the manifest after DaTube's
; curve, so the one P-table literal above still finds everything.
        move    r1,r3
        move    #$22,n3                 ; 34 (short immediate: an integer)
        move    #>$ffffff,m3
        move    x1,a                    ; DRV/128
        asr     #$13,a,a
        move    (r3)+n3                 ; r3 = TAPE_D8
        move    a1,n3
        move    x1,a
        and     #>$7ffff,a
        asl     #$4,a,a
        move    a,x0                    ; frac
        move    (r3)+n3
        move    p:(r3)+,y0              ; D8[idx]
        move    p:(r3),b                ; D8[idx+1]
        move    y0,a
        sub     a,b                     ; diff (> 0: the table rises)
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        move    a,x:(r7+$3e)            ; d8 = d/8, 0.1 .. 0.98
        move    a,x0                    ; d8 = the denominator
        move    #>$0ba2e9,a             ; 1/11 (a clean load: a0 = 0)
        andi    #$fe,ccr                ; carry clear
        do      #$18,>norep_ch_04
        div     x0,a                    ; 24 quotient bits land in a0
norep_ch_04:
        move    a0,x0                   ; (1/11)/d8, flat unity
        move    x0,a
        add     #>$02fb7f,a             ; 0.0233
        move    a,x:(r7+$2a)            ; TAPE trim
        move    #>$3fb89c,a             ; k2 = 0.4978: the split at its middle
        move    a,x:(r7+$30)            ; (3.7 kHz; TONE is the tilt since 14 Sep 2026)
        move    a,x0
        move    #>$59999a,y1            ; 0.7: k3mag = 1.4 * k2, halved
        mpy     x0,y1,a
        asl     #$1,a,a
        move    a,x:(r7+$31)            ; k3mag (< 0.98)
onlysat_decode_finish:
; ---- TXTR: page-2 slot 9 (r6+$d bits 8-15). One knob k drives both of
; Pockey2's sliders: the hold is floor((k/128)^3 * 32) samples and the
; resolution R = floor(2^(16 - 12k/128)) steps over the mu-law domain. R is
; kept as RS = R << s, s = 21 - floor(the exponent), so RS sits in [2^21,
; 2^22): T[j] = floor(2^(21 + j/32)), j = -3k mod 32, with the low s bits
; cleared. The loop floors y RS to the 2^s grid and multiplies by inv = 2^44/RS
; (computed as (2^21 - 1)/2^23 over RS/2^23: below 1 even at RS = 2^21).
; The words are remade only when the knob moves.
        move    x:(r6+$d),a             ; TXTR, the companion byte
        and     #>$007f00,a
        move    a1,x:(r7+$03)           ; 0 = skip
        tst     a
        beq     ch_txoff
        move    x:(r7+$13),x0           ; the knob the words were made for
        cmp     x0,a
        move    a1,x:(r7+$13)
        beq     ch_txoff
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
        and     #$1f,a                   ; j = -3k mod 32 (6-bit immediate)
        add     #>$235,a                ; T follows ENC and DEC: 51 + 514
        move    a1,n1
        move    y0,a
        add     #$1f,a                   ; (6-bit immediate)
        asr     #$5,a,a                 ; ceil(3k/32) = 16 - floor(rez)
        add     #$5,a                    ; s = 21 - floor(rez), 5..17 (6-bit immediate)
        move    a1,n2
        move    p:(r1+n1),x1            ; T[j]
        move    #>$ffffff,a             ; a2 = $ff: the mask shifts in zeros
        do      n2,>ch_txm
        asl     a
ch_txm:
        move    a1,x0                   ; mask = -(2^s)
        move    x0,x:(r7+$07)
        move    x1,a
        and     x0,a
        move    a1,x0                   ; RS
        move    x0,x:(r7+$06)
        move    #>$1fffff,a             ; (2^21 - 1)/2^23: a clean load, a0 = 0
        andi    #$fe,ccr
        do      #$18,>norep_ch_06
        div     x0,a
norep_ch_06:
        move    a0,x0                   ; inv = 2^44 / RS, under 2^23
        move    x0,x:(r7+$09)
        move    #>$202000,x0            ; DEC's offset, 257 << 13
        move    x0,x:(r7+$08)
        move    #>$4f1bbd,x0            ; the blur's 0.618034, a ring word
        move    x0,x:(r7+$0a)
        move    x0,x:(r7+$0d)
ch_txoff:
; WDTH -> mid and side gains. 64 = (1, 1); 0 = (1, 0) mono; 127 = (1, ~2).
; side gain = WDTH/64, mid stays 1 -- widening only touches the difference,
; so a mono source is untouched at every setting.
        move    x:(r7+$50),a             ; WDTH, page-1 slot 2 -> WDTH << 16
; ⚠️ STORED HALVED. A y1 operand is a FRACTION, and a side gain of WDTH/64
; tops out near 2.0, which would wrap the word. The knob's own value IS
; WDTH/128, so it is stored as-is and the product is doubled back in the
; accumulator's guard bits. 64 -> 0.5 -> x2 = exactly 1.0, i.e. untouched.
        move    a1,x:(r7+$2b)           ; side gain / 2 (a1 straight to memory)
; ---- BYPASS: the defaults are a bit-exact passthrough ---------------------
; DRV 0, FOLD 0, TONE 64, COMP 0, MIX 127, WDTH 64. Every part that
; ever chose LO-FI runs this after the flash, so the neutral block does
; nothing at all.
        move    x:(r7+$4e),a             ; DRV
        tst     a
        bne     ch_live
        move    x:(r7+$4f),a             ; FOLD
        tst     a
        bne     ch_live
        move    x:(r7+$24),a            ; the tilt's t/2 (TONE 64 = 0)
        tst     a
        bne     ch_live
        move    x:(r7+$51),a             ; COMP
        tst     a
        bne     ch_live
        move    x:(r7+$03),a            ; TXTR
        tst     a
        bne     ch_live
        move    x:(r7+$2b),a            ; side gain/2: 64 -> exactly 0.5
        move    #$40,x0
        cmp     x0,a
        beq     ch_bypass
ch_live:

; ===========================================================================
; THE SAMPLE LOOP
; ===========================================================================
        move    #$1,n0                  ; (short immediate, stock's own form)
        move    #>$ffffff,m3            ; the SAT callees own r3
; ---- the rings (22 Sep 2026): the block's coefficients, in the order the
; sample reads them, walked by post-increment; modulo brings each pointer
; back to its base every sample (one turn per sample), so nothing is reset
; inside the loop. r4 -> the per-sample scratch, wet R at the loop's head
; (wet L is the word below); n4 = 1 reaches wet R from wet L.
        move    r7,r4
        move    #$1a,n4
        move    (r4)+n4
        move    #>$ffffff,m4
        move    #$1,n4
        move    r7,r5
        move    #$60,n5
        move    (r5)+n5
        move    #>$ffffff,m5
; ---- THE RAMPS (26 Sep 2026): gq trim t a makeup m are RUN values in the
; ring, stepped once per sample by the loop's head while any of them moves,
; steps at $56..$5b
        move    r5,r3
        move    (r3)+                   ; past the head flag, set last
        move    r7,r6                   ; (the page is read: r6 is free)
        move    #$56,n6
        move    (r6)+n6
        move    x:(r7+$21),y1           ; gq
        bsr     ch_rset
        move    x:(r7+$18),y1           ; trim/2
        bsr     ch_rset
        move    x:(r7+$29),b            ; the SAT word: 1 TUBE, 0 TAPE, -2 INFL,
        move    #>$fffffe,x0            ; -1 when DRV 0 skips the saturator
        cmp     #>$2,b
        teq     x0,b
        move    x:(r7+$4d),a
        move    #>$ffffff,x0
        tst     a
        tne     x0,b
        move    b,x:(r7+$12)            ; the SAT word proper; TXTR on: the loop reads -3
        move    x:(r7+$03),a
        move    #>$fffffd,x0
        tst     a
        tne     x0,b
        move    b,x:(r3)+
        move    #>$141893,x0            ; the tilt's k = 0.157: one pole at 1.2 kHz
        move    x0,x:(r3)+
        move    x:(r7+$24),y1           ; t/2
        bsr     ch_rset
        move    #$0f,m5                 ; sixteen words, one turn per sample
        move    x:(r7+$26),a            ; COMP; off: the sample steps over its
        move    a,x:(r3)+               ; six words and the spare (n5 = 7,
        move    #>$1,b                  ; else 1: the spare)
        move    #>$7,x0
        tst     a
        teq     x0,b
        move    b1,n5
        move    x:(r7+$17),x0           ; KEY: -1 = SELF, else T1's level
        move    x0,x:(r3)+
        move    x:(r7+$2d),x0           ; attack
        move    x0,x:(r3)+
        move    x:(r7+$2e),x0           ; release
        move    x0,x:(r3)+
        move    x:(r7+$22),x0           ; K/4
        move    x0,x:(r3)+
        move    x:(r7+$28),y1           ; the dip's a
        bsr     ch_rset
        move    x:(r7+$27),y1           ; makeup/4
        bsr     ch_rset
        move    (r3)+                   ; the spare
        move    x:(r7+$2b),x0           ; side gain / 2
        move    x0,x:(r3)+
        move    x:(r7+$20),y1           ; m
        bsr     ch_rset
        move    #>$1,x0
        move    x0,x:(r7+$55)
; DRV's drive into the curve: the saturator's input is x*G with G = 1 + 3d
; (DRV 127 = +12 dB) and its output is scaled back per mode -- INFL by 1/G
; (unity small signal), TUBE by (1+d)/G, TAPE by 1 (TapeHead's own trim
; holds its small signal at unity and its smoothstep compresses the rest;
; with 1/G on top a loop sat 18 dB under dry at DRV 127). G/8 at $32, the
; output scale at $33 (the ring words around each callee).
        move    x:(r7+$4e),a             ; d = DRV/128
        move    a,x0
        move    #$30,y1                  ; 0.375 (short immediate: bits 23-16)
        mpy     x0,y1,a
        add     #>$100000,a             ; G/8 = 0.125 + 0.375 d
        move    a,x:(r7+$32)
        move    x:(r7+$29),b            ; TAPE's output scale is unity; skip the unused reciprocal
        tst     b
        beq     ch_gtape
        move    a,x0
        move    #$08,y1                 ; 1/16
        move    y1,a                    ; a clean load: a0 = 0 for the divide
        andi    #$fe,ccr
        do      #$18,>norep_ch_05
        div     x0,a                    ; (1/16)/(G/8) = 1/(2G) in a0
norep_ch_05:
        move    a0,x0
        move    x0,a
        asl     #$1,a,a                 ; 1/G, 1.0 at DRV 0 (the store limits)
        cmp     #>$1,b
        bne     ch_gdone                ; INFL: 1/G
        move    a,x0                    ; TUBE: (1/G)(1+d)
        move    x:(r7+$4e),a
        asr     #$1,a,a
        add     #>$400000,a             ; (1 + d)/2
        move    a,y1
        mpy     x0,y1,a
        asl     #$1,a,a
        bra     ch_gdone
ch_gtape:
        move    #>$7fffff,a             ; TAPE: 1
ch_gdone:
        move    a,x:(r7+$33)
; the SAT ring: the active mode's words in the order the sample reads them,
; sixteen words in every mode: the chip has only ever run power-of-two
; modulos (stock m = $3ff, $7f, $1f); INFL's remainder is stepped by n6.
        move    r7,r6
        move    #$70,n6
        move    (r6)+n6
        move    #$0f,m6
        move    r6,r3
        move    x:(r7+$29),a
        tst     a
        bne     ch_r12
        move    x:(r7+$32),x0           ; TAPE: G/8 k2 k1 k3mag d8 g3 0.7 trim
        move    x0,x:(r3)+
        move    x:(r7+$30),x0           ; scale, then R without g3 and the 0.7
        move    x0,x:(r3)+
        move    #>$5b6db7,x0            ; k1 = 5/7
        move    x0,x:(r3)+
        move    x:(r7+$31),x0
        move    x0,x:(r3)+
        move    x:(r7+$3e),x0
        move    x0,x:(r3)+
        move    #>$983444,x0            ; g3*trim = -0.81
        move    x0,x:(r3)+
        move    #>$59999a,x0            ; the smoothstep's 0.7
        move    x0,x:(r3)+
        move    x:(r7+$2a),x0
        move    x0,x:(r3)+
        move    x:(r7+$33),x0
        move    x0,x:(r3)+
        move    x:(r7+$32),x0
        move    x0,x:(r3)+
        move    x:(r7+$30),x0
        move    x0,x:(r3)+
        move    #>$5b6db7,x0
        move    x0,x:(r3)+
        move    x:(r7+$31),x0
        move    x0,x:(r3)+
        move    x:(r7+$3e),x0
        move    x0,x:(r3)+
        move    x:(r7+$2a),x0
        move    x0,x:(r3)+
        move    x:(r7+$33),x0
        move    x0,x:(r3)+
        bra     ch_rdone                ; sixteen words: n6 unused
ch_r12:
        cmp     #$1,a                   ; (6-bit immediate)
        bne     ch_rinfl
        move    x:(r7+$32),x0           ; TUBE: G/8 (0.5+d)/2 -d d/2 comp/2 k R scale
        move    x0,x:(r3)+
        move    x:(r7+$3f),x0
        move    x0,x:(r3)+
        move    x:(r7+$38),x0
        move    x0,x:(r3)+
        move    x:(r7+$37),x0
        move    x0,x:(r3)+
        move    x:(r7+$39),x0
        move    x0,x:(r3)+
        move    #>$7fffff,x0            ; the DC blocker's k = 1.0
        move    x0,x:(r3)+
        move    #>$7fdf3b,x0            ; the DC blocker's R = 0.999
        move    x0,x:(r3)+
        move    x:(r7+$33),x0
        move    x0,x:(r3)+
        move    x:(r7+$32),x0
        move    x0,x:(r3)+
        move    x:(r7+$3f),x0
        move    x0,x:(r3)+
        move    x:(r7+$38),x0
        move    x0,x:(r3)+
        move    x:(r7+$37),x0
        move    x0,x:(r3)+
        move    x:(r7+$39),x0
        move    x0,x:(r3)+
        move    #>$7fffff,x0
        move    x0,x:(r3)+
        move    #>$7fdf3b,x0
        move    x0,x:(r3)+
        move    x:(r7+$33),x0
        move    x0,x:(r3)+
        bra     ch_rdone                ; sixteen words: n6 unused
ch_rinfl:
        move    x:(r7+$32),x0           ; INFL: G/8 e/2 1-e scale
        move    x0,x:(r3)+
        move    x:(r7+$3a),x0
        move    x0,x:(r3)+
        move    x:(r7+$3b),x0
        move    x0,x:(r3)+
        move    x:(r7+$33),x0
        move    x0,x:(r3)+
        move    x:(r7+$32),x0
        move    x0,x:(r3)+
        move    x:(r7+$3a),x0
        move    x0,x:(r3)+
        move    x:(r7+$3b),x0
        move    x0,x:(r3)+
        move    x:(r7+$33),x0
        move    x0,x:(r3)+
        move    #$8,n6                  ; 16 - 8
ch_rdone:
; ---- the head flag, per block: -1 while a ramp moves (a step is not 0),
; else FOLD's own word (> 0 folds, 0 skips the fold)
        clr     a
        move    r7,r3
        move    #$56,n3
        move    (r3)+n3
        do      #6,>ch_hfz
        move    x:(r3)+,x0
        or      x0,a
ch_hfz:
        move    x:(r7+$4f),b            ; FOLD, glided
        move    #>$ffffff,x0
        move    a1,x1
        move    x1,a                    ; a clean re-load for the tst
        tst     a                       ; nothing but moves before the Tcc
        tne     x0,b
        move    b,x:(r7+$60)
; r3's step from level_s to where the SAT stage wants it, by the SAT word
        move    x:(r7+$12),a
        move    #>$2,x1                 ; INFL, the skip: to the tilt's states
        tst     a
        blt     ch_n3
        move    #>$7,x1                 ; TAPE: from its own end to the tilt's
        beq     ch_n3
        move    #>$6,x1                 ; TUBE: to the DC blockers
ch_n3:
        move    x1,n3
        lua     (r4+$2e),r3             ; level_s
; r3 rests on level_s ($48) at the head of every sample: (r3)-n3 steps it to
; the SAT callee's state (TUBE) or to the tilt's (TAPE after its own, INFL
; and the skip), and the tilt walks it back. r4 -> wet R at the head.
        move    x:(r5)+,a               ; the head flag, read a sample ahead
        do      n7,>ch_end
; ---- THE HEAD: three ways in. Flag > 0: every ramp is at its target and
; the fold is on. 0: at the targets and FOLD 0. < 0: a ramp is moving.
        tst     a           x:(r0)+,x0  ; L in
        bgt     ch_fold
        beq     ch_fzero
; ---- the ramps' step: r5 walks the ring, r3 the steps ($56..$5b)
        lua     (r4+$3c),r3
        move    x:(r5)+,a
        move    x:(r5)-,b
        move    x:(r3)+,x0
        add     x0,a    x:(r3)+,x0
        add     x0,b    x:(r3)+,x0
        move    a,x:(r5)+               ; gq
        move    b,x:(r5)+               ; trim/2
        move    (r5)+                   ; past the SAT word and k
        move    (r5)+
        move    x:(r5),a
        add     x0,a    x:(r3)+,x0
        move    a,x:(r5)+               ; t/2
        lua     (r5+$5),r5              ; past COMP, KEY, attack, release, K
        move    x:(r5)+,a
        move    x:(r5)-,b
        add     x0,a    x:(r3)+,x0
        add     x0,b    x:(r3)+,x0
        move    a,x:(r5)+               ; the dip's a
        move    b,x:(r5)+               ; makeup/4
        move    (r5)+                   ; past the spare and the side gain
        move    (r5)+
        move    x:(r5),a
        add     x0,a    (r0)-
        lua     (r4+$2e),r3             ; level_s again
        move    a,x:(r5)+               ; m, the ring's last word
        move    (r5)+                   ; past the head flag
        move    x:(r0)+,x0              ; L in, for the fold
; ---- FOLD: WarpFold's wrap-and-reflect, L in a and R in b. y1 = gq and
; y0 = trim/2 serve both; x1 = 0.5, the wrap's offset and the reflect's.
ch_fold:
        move    x:(r5)+,y1              ; gq = gain/64
        mpy     x0,y1,a     x:(r0)-,x0  ; v/64 ; R in
        mpy     x0,y1,b     #$40,x1     ; 0.5 (short immediate: bits 23-16)
        asl     #$5,a,a                 ; v/2
        add     x1,a                    ; (v+1)/2
        asl     #$5,b,b
        add     x1,b        a1,a        ; s = wrap(...): raw A1, a clean re-load
        abs     a
        sub     x1,a        b1,b        ; |s| - 0.5 ; R's wrap
        abs     b
        asl     a                       ; fold in [-1,1)
        sub     x1,b        x:(r5)+,y0  ; trim/2
        asl     b           a,x0
        mpy     y0,x0,a     b,x0
        mpy     y0,x0,b
        asl     a                       ; the fold at a held level
        asl     b           a,x0        ; wet L
        move    x:(r5)+,b   b,y0        ; the SAT word ; wet R
        tst     b           y0,x:(r4)-
        bgt     ch_tube                 ; (ch_fzero's dispatch, repeated: a
        beq     ch_tape                 ; branch less a sample)
        bra     ch_sneg
; ---- FOLD 0 at rest (gq = 1/64, trim/2 = 0.5): the fold's arithmetic comes
; out as the sample with its last bit clear, so that is all this does.
ch_fzero:
        move    #>$fffffe,y1
        tfr     x0,a        (r5)+       ; past gq
        and     y1,a        x:(r0)-,b   ; R in
        and     y1,b        (r5)+       ; past trim/2
        move    a,x0                    ; wet L
; ---- SATURATE: the character. TAPE is TapeHead, TUBE is DaTube, INFL is
; OInflator, each written out once per channel (x0 = wet L in; wet R in its
; slot and in y0). Skipped whole when DRV is 0. The SAT word: 1 TUBE, 0 TAPE,
; -1 the skip, -2 INFL. The three alternatives are a MODEFORK so the pricer
; charges the worst, not all. Each ends with the tilt's k in y0, r3 on the
; tilt's states and r4 on wet L.
        move    x:(r5)+,b   b,y0        ; the SAT word ; wet R
        tst     b           y0,x:(r4)-
; MODEFORK_BEGIN -- cycle_count.py: the dispatch, the tst above's flags
        bgt     ch_tube
        beq     ch_tape
ch_sneg:
        add     #1,b                    ; (6-bit immediate)
        beq     ch_sskip
        add     #1,b
        beq     ch_infl
; ---- TEXTURE: Airwindows Pockey2 (Chris Johnson, MIT, 2022), L and R side
; by side, on the SAT word -3: mu-law encode (ENC, 257 points), floor to R
; steps, decode (DEC), a hold on one countdown for both channels, and the blur
; out = hp + blur (coded - hp), blur = 0.618 - |coded - the previous dry|
; floored at 0. While a sample is held the blur's two ends are equal, so the
; output is the held sample and only the previous dry is kept up to date.
; r3 walks the words at $06, r1 and r2 the tables; all three are put back.
ch_pockey:
        move    x:(r7+$04),a            ; the countdown
        tst     a
        bgt     ch_txheld
        move    x:(r7+$05),a            ; the hold length
        sub     #1,a
        lua     (r7+$06),r3
        lua     (r1+$33),r1             ; ENC
        move    a,x:(r7+$04)
        move    r1,r2
        tfr     x0,a        x0,x:(r4)   ; L's dry (R's is in its slot)
        tfr     y0,b
        abs     a
        abs     b
        asr     #$f,a,a                 ; |x| >> 15: the segment in a1, the fraction in a0
        asr     #$f,b,b
        move    a1,n1
        move    b1,n2
        move    a0,a
        move    b0,b
; the mu-law encode
        lsr     a           (r1)+n1     ; r1, r2 -> the segment
        lsr     b           (r2)+n2
        move    a1,x0                   ; L's fraction
        move    b1,x1                   ; R's
        move    p:(r1)+,y0              ; ENC[i], L
        move    p:(r1)-,a               ; ENC[i + 1]
        sub     y0,a        (r1)-n1
        tfr     y0,b
        move    p:(r2)+,y0              ; ENC[i], R
        move    a,y1
        mac     x0,y1,b                 ; y, L
        move    p:(r2)-,a
        sub     y0,a        (r2)-n2
        move    b,x0
        move    a,y1
        tfr     y0,b
        mac     y1,x1,b     x:(r3)+,y1  ; y, R ; RS
; floor(y R) / R, and DEC's index
        mpy     x0,y1,a
        move    b,x0
        mpy     x0,y1,b     x:(r3)+,y0  ; the mask
        and     y0,a
        and     y0,b        x:(r3)+,y0  ; DEC's offset
        move    a1,x0
        move    b1,x1
        tfr     y0,a        x:(r3)+,y1  ; inv
        tfr     y0,b
        mac     x0,y1,a
        mac     y1,x1,b
        asr     #$d,a,a
        asr     #$d,b,b
        move    a1,n1
        move    b1,n2
        move    a0,a
        move    b0,b
; the mu-law decode
        lsr     a           (r1)+n1     ; r1, r2 -> the segment
        lsr     b           (r2)+n2
        move    a1,x0                   ; L's fraction
        move    b1,x1                   ; R's
        move    p:(r1)+,y0              ; DEC[i], L
        move    p:(r1)-,a               ; DEC[i + 1]
        sub     y0,a        (r1)-n1
        tfr     y0,b
        move    p:(r2)+,y0              ; DEC[i], R
        move    a,y1
        mac     x0,y1,b                 ; |coded|, L
        move    p:(r2)-,a
        sub     y0,a        (r2)-n2
        move    b,x0
        move    a,y1
        tfr     y0,b
        mac     y1,x1,b
        move    b,n2                    ; |coded|, R, while L is blurred
; L: x0 = |coded|
        tfr     x0,b        x:(r4),a    ; the dry
        neg     b           x:(r3)+,x1  ; 0.618034
        tst     a           x:(r3)+,y1  ; hp, the held sample
        tpl     x0,b                    ; coded, with the dry's sign
        move    x:(r3)-,x0              ; the previous dry
        sub     x0,b        b,y0        ; coded
        abs     b           y0,x:(r3)+  ; the new held sample
        tfr     x1,a        a,x:(r3)+   ; the new previous dry
        sub     b,a         #0,x0       ; blur = 0.618 - |coded - last dry| (moves keep the flags)
        tmi     x0,a                    ; floored at 0
        tfr     y0,b
        sub     y1,b        a,x0        ; coded - hp, halved below: it can reach 2
        asr     b
        tfr     y1,a
        move    b,x1
        mac     x1,x0,a                 ; hp + blur (coded - hp), the half added twice
        mac     x1,x0,a
        move    n2,x0                   ; R, |coded|
        move    a,x:(r4)+               ; wet L
; R: x0 = |coded|
        tfr     x0,b        x:(r4),a    ; the dry
        neg     b           x:(r3)+,x1  ; 0.618034
        tst     a           x:(r3)+,y1  ; hp, the held sample
        tpl     x0,b                    ; coded, with the dry's sign
        move    x:(r3)-,x0              ; the previous dry
        sub     x0,b        b,y0        ; coded
        abs     b           y0,x:(r3)+  ; the new held sample
        tfr     x1,a        a,x:(r3)+   ; the new previous dry
        sub     b,a         #0,x0       ; blur = 0.618 - |coded - last dry| (moves keep the flags)
        tmi     x0,a                    ; floored at 0
        tfr     y0,b
        sub     y1,b        a,x0        ; coded - hp, halved below: it can reach 2
        asr     b
        tfr     y1,a
        move    b,x1
        mac     x1,x0,a                 ; hp + blur (coded - hp), the half added twice
        mac     x1,x0,a
        lua     (r4+$2e),r3             ; level_s again
        move    a,x:(r4)-               ; wet R
        move    x:(r7+$14),r1           ; TUBE again
        move    x:(r7+$12),b
        tst     b           x:(r4)+,x0
        lua     (r1+$11),r2
        move    x:(r4)-,y0
        bra     ch_txgo
ch_txheld:
        sub     #1,a
        move    x0,x:(r7+$0c)           ; last dry
        move    x:(r7+$0b),x0           ; held
        move    a,x:(r7+$04)
        move    y0,x:(r7+$0f)
        move    x:(r7+$0e),y0
        move    x:(r7+$12),b
        tst     b           y0,x:(r4+n4)
ch_txgo:
        bgt     ch_tube
        beq     ch_tape
        add     #1,b
        bne     ch_infl
ch_sskip:
        move    x0,x:(r4)               ; DRV 0: skip the saturator
        move    x:(r5)+,y0  
        move    (r3)-n3
        bra     ch_tilt
; MODEFORK_MID -- alternative 1: INFL
; ---- OInflator (JClones_OInflator.jsfx, MIT), single band, Curve 0
; (c = 0.25), Clip on: x2 = x/2; g = 0.75 + 0.5|x2|; gx = g x2;
; y = 2e gx (1 - |gx|) + (1 - e) x2; out = 2y. e = DRV/128; g and t = 1 - |gx|
; live halved. Stateless; the ring holds e/2, 1 - e. y0 holds R meanwhile.
ch_infl:
        move    x:(r6)+,y1              ; G/8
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
        mpy     x0,y1,b     (r3)-n3     ; r3 -> the tilt's states
        move    x:(r6)+,y1              ; G/8
        move    b,x:(r4)+               ; wet L
        mpy     y1,y0,a     #$30,b      ; R
        asl     #$2,a,a
        move    #$20,y1
        abs     a           a,x1
        move    a,x0
        mac     x0,y1,b     x1,x0
        move    b,y1
        mpy     x0,y1,a     #$40,b
        asl     a
        abs     a           a,x0
        asr     a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a     x:(r6)+,y1
        move    a,x0
        mpy     x0,y1,a     x1,x0
        asl     #$3,a,a
        move    x:(r6)+,y1
        mac     x0,y1,a
        asl     a           x:(r6)+,y1
        move    x:(r5)+,y0              ; the tilt's k
        move    a,x0
        mpy     x0,y1,b     (r6)+n6     ; the ring's remainder: one turn
        move    b,x:(r4)-               ; wet R
        bra     ch_tilt
; MODEFORK_MID -- alternative 2: TAPE
; ---- TapeHead (JClones_TapeHead.jsfx, MIT). Xs = x*G/4; the states y1, y2
; are kept at /4 (the port's headroom: |y1| <= 1.46, |y2| <= 1.95 true), L's
; pair at $49, R's at $4b. out = (g3*clip(y3) + ss(d*y1) + ss(d*y2)) * trim,
; up to 2.2, CLIPPED (the JSFX's own output clip) and then scaled by the
; block's output scale. Every clip is a LIMITING move into x0. g3*trim is
; one coefficient: the product is exact.
;   y1 += k2*y2 ; y3 = k1*y1 + y2 - x ; y2 -= k3mag*y3      (k3 = -1.4 k2)
;   ss(v) = 1.5v - 0.5v^3 on v = clip(d*y1), clip(d*y2)      (v = 32*(y1/4*d/8))
; y0 = the smoothstep's 0.7, both channels.
ch_tape:
        move    x:(r6)+,y1              ; G/8
        mpy     x0,y1,a     (r3)+       ; r3 -> y1
        asl     a           x:(r6)+,y1  ; Xs ; k2
        move    x:(r3)+,b               ; y1
        move    x:(r3)-,x0              ; y2
        mac     x0,y1,b     a,x1        ; y1n = y1 + k2*y2 ; Xs
        tfr     x0,a        x:(r6)+,y1  ; k1 = 5/7
        sub     x1,a        b,x0        ; y1n
        mac     x0,y1,a     x0,x:(r3)+  ; y3 = k1*y1n + y2 - Xs
        move    x:(r6)+,y1              ; k3mag
        move    a,x0                    ; y3
        move    x:(r3),b
        mac     -x0,y1,b    x:(r6)+,y1  ; y2n = y2 - k3mag*y3 ; d/8
        tfr     x0,a        x:(r6)+,x1  ; g3*trim = -0.81
        asl     #$2,a,a                 ; 4*y3
        move    b,x:(r3)-
        move    a,x0                    ; clip(y3)
        mpy     x1,x0,b     x:(r3)+,x0  ; b = g3*trim*clip(y3) ; y1n/4
        mpy     x0,y1,a     x:(r6)+,y0  ; 0.7
        asl     #$5,a,a                 ; v = d*y1n
        move    a,x0                    ; clip(v)
        mpy     x0,x0,a                 ; v^2
        tfr     x0,a        a,x1
        mac     -x1,x0,a                ; v - v^3
        asr     a
        add     x0,a                    ; ss(v) = 1.5v - 0.5v^3
        move    a,x0
        mac     y0,x0,b     x:(r3)+,x0  ; + 0.7 ss ; y2n/4
        mpy     x0,y1,a
        asl     #$5,a,a
        move    a,x0
        mpy     x0,x0,a
        tfr     x0,a        a,x1
        mac     -x1,x0,a
        asr     a
        add     x0,a        x:(r6)+,y1  ; the trim (1/11)/d8 + 0.023
        move    a,x0
        mac     y0,x0,b                 ; + 0.7 ss
        move    b,x0                    ; the JSFX's output clip
        mpy     x0,y1,b     x:(r6)+,y1  ; * the trim ; the output scale
        move    b,x0                    ; the hard clip
        mpy     x0,y1,b     x:(r4+n4),x0        ; R in
        move    x:(r6)+,y1              ; G/8
        move    b,x:(r4)+               ; wet L
        mpy     x0,y1,a
        asl     a           x:(r6)+,y1  ; Xs ; k2
        move    x:(r3)+,b
        move    x:(r3)-,x0
        mac     x0,y1,b     a,x1
        tfr     x0,a        x:(r6)+,y1
        sub     x1,a        b,x0
        mac     x0,y1,a     x0,x:(r3)+
        move    x:(r6)+,y1
        move    a,x0
        move    x:(r3),b
        mac     -x0,y1,b    x:(r6)+,y1
        tfr     x0,a
        asl     #$2,a,a
        move    #>$983444,x1            ; g3*trim (the ring is full)
        move    a,x0
        move    b,x:(r3)-
        mpy     x1,x0,b     x:(r3)+,x0
        mpy     x0,y1,a
        asl     #$5,a,a
        move    a,x0
        mpy     x0,x0,a
        tfr     x0,a        a,x1
        mac     -x1,x0,a
        asr     a
        add     x0,a
        move    a,x0
        mac     y0,x0,b     x:(r3)+,x0
        mpy     x0,y1,a
        asl     #$5,a,a
        move    a,x0
        mpy     x0,x0,a
        tfr     x0,a        a,x1
        mac     -x1,x0,a
        asr     a
        add     x0,a        x:(r6)+,y1
        move    a,x0
        mac     y0,x0,b
        move    x:(r5)+,y0              ; the tilt's k
        move    b,x0
        mpy     x0,y1,b     x:(r6)+,y1
        move    b,x0
        mpy     x0,y1,b     (r3)-n3     ; r3 -> the tilt's states
        move    b,x:(r4)-               ; wet R
        bra     ch_tilt
; MODEFORK_MID -- alternative 3: TUBE
; ---- DaTube (JClones_DaTube.jsfx, MIT). The DC blocker's pair (x1, y1) is
; at $42 for L, $44 for R.
;   xin = x*(0.5 + d)                           ((0.5+d)/2, halved)
;   u   = 1 - |xin|      (may go negative: the JSFX's linear extension past
;                         +-1 is exactly the curve with u^P dropped, so the
;                         table lookup clamps u to 0 and the rest is linear)
;   T   = u - u^P, P = ln(10) + 1 = 3.3026     (TUBE_NUP: -u^P/2 at 17 points)
;   y   = xin + (d/2)*T for xin > 0, xin - d*T for xin < 0   (asymmetric: the
;                         negative half is driven twice as hard -- the tube)
;   out = 2 * y * comp(d), then the DC blocker (k = 1.0, R = 0.999, both
;                         from the ring).
; Everything runs HALVED (xin/2 <= 0.75, u/2, T/2, y/2) and the post gain is
; comp/4 doubled back twice. Each Tcc reads the N of the last arithmetic
; above it: moves and tfr leave it alone.
ch_tube:
        move    x:(r6)+,y1              ; G/8
        mpy     x0,y1,a     x:(r6)+,y1  ; (0.5 + d)/2
        asl     #$3,a,a                 ; x*G, up to 4 in the accumulator
        move    (r3)-n3                 ; r3 -> L's blocker pair
        move    x:(r6)+,x1  a,y0        ; -d ; LIMITING: the input clip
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
        move    b1,n2
        move    b0,b
        lsr     b                       ; frac, Q23
        move    p:(r2+n2),y1            ; the slope, UP[idx+1] - UP[idx]  (>= 0)
        move    b1,x0
        move    p:(r1+n1),b             ; -UP[idx] = -u^P / 2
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
        mpy     x0,y1,b     a,x:(r3)+   ; the blocker's y1
        move    x:(r6)+,y1              ; G/8
        move    b,x:(r4)+               ; wet L
        move    x:(r4),x0               ; R in
        mpy     x0,y1,a     x:(r6)+,y1
        asl     #$3,a,a
        move    x:(r6)+,x1  a,y0
        mpy     y1,y0,a     x:(r6)+,b
        tmi     x1,b
        abs     a           a,x1
        move    b,y0
        move    #$40,b
        sub     a,b
        move    b,a
        tfr     a,b         #0,x0
        tmi     x0,b
        asr     #$12,b,b
        move    b1,n1
        move    b1,n2
        move    b0,b
        lsr     b
        move    p:(r2+n2),y1
        move    b1,x0
        move    p:(r1+n1),b
        mac     -x0,y1,b    x:(r6)+,y1
        add     a,b         x1,a
        move    b,x0
        mac     y0,x0,a
        move    a,x0
        mpy     x0,y1,a     x:(r3),y0
        asl     #$2,a,a
        move    x:(r6)+,y1
        move    a,x0
        tfr     x0,a        x0,x:(r3)+
        mac     -y1,y0,a    x:(r6)+,y1
        move    x:(r3),y0
        mac     y1,y0,a     x:(r6)+,y1
        move    x:(r5)+,y0              ; the tilt's k
        move    a,x0
        mpy     x0,y1,b     a,x:(r3)+   ; (r3 -> the tilt's states)
        move    b,x:(r4)-               ; wet R (sixteen ring words, one turn)
; MODEFORK_END
; ---- TONE: a tilt after the saturator, every mode ----------
; One-pole low-pass at 1.2 kHz per channel (k = 0.157), y = x + (t/2)(x - 2lp):
; TONE 127 = +3.5 dB above / -6 dB below, 0 the mirror, 64 bit-exact.
; r3 -> lp L, lp R, level_s. y0 = k, y1 = t/2; L runs in a, R in b.
ch_tilt:
        move    x:(r3)+,x0              ; lp L
        move    x:(r4)+,a               ; L
        sub     x0,a        x:(r3)-,x1  ; x - lp ; lp R
        tfr     x0,a        a,x0
        mac     y0,x0,a     x:(r4)-,b   ; lp' = lp + k (x - lp) ; R
        sub     x1,b        x:(r5)+,y1  ; t/2
        tfr     x1,b        b,x0
        mac     y0,x0,b     a,x1        ; lp' L
        move    x:(r4)+,a
        sub     x1,a        b,x0        ; lp' R
        sub     x1,a        x1,x:(r3)+  ; x - 2 lp'
        move    x:(r4)-,b
        sub     x0,b        x0,x:(r3)+
        sub     x0,b        a,x0
        move    x:(r4)+,a
        mac     x0,y1,a     b,x0        ; L tilted
        move    x:(r4),b                ; (r4 stays on wet R for the next head)
        mac     x0,y1,b     a,x1        ; R tilted ; wet L
; ---- COMPRESS: COMP 0 skips the stage
; (bit-exact); else |key| smoothed by the flavour's attack / release, Lv =
; K * level_s, gr = (Lv^2/2 - 1)^2 + a*Lv, <= 1 by the limiting move --
; a dip around Lv = 1 -- then x *= gr * makeup on both channels. Lv is
; carried halved (Lv/2, so Lv up to 2 fits a word; the dip is over by 1.5).
; The key is the mono input, still untouched in the frame (the write-back is
; the last stage), or with KEY on T1 the ring's KEY word, held for the block.
; x1 = wet L and y0 = wet R through the stage and into WIDTH.
        move    x:(r5)+,b   b,y0        ; COMP ; wet R
        tst     b
        beq     ch_width                ; COMP 0: the stage is skipped
        move    x:(r0)+,a               ; dry L
        move    x:(r0)-,x0              ; dry R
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
        move    a,x0                    ; Lv/2 (the limiting move: Lv <= 2)
        mac     x0,x0,b     x:(r5)+,y1  ; (Lv/2)^2 - 0.5 ; the dip's a
        asl     b                       ; t = Lv^2/2 - 1  (-1 .. 1)
        mpy     x0,y1,a     b,x0        ; a*Lv/2 ; t
        asl     a           x:(r5)+,y1  ; a*Lv ; makeup/4
        mac     x0,x0,a                 ; gr = t^2 + a*Lv
        move    a,x0                    ; gr (the limiting move: <= 1)
        mpy     x0,y1,a
        move    a,y1                    ; gr*makeup/4
        mpy     y1,x1,a
        mpy     y1,y0,b
        asl     #$2,a,a
        asl     #$2,b,b
        move    a,x1
        move    b,y0
; ---- WIDTH: mid stays, side scales ---------------------------------------
ch_width:
        tfr     x1,a        (r5)+n5     ; COMP off: past its ring words
        tfr     x1,b        x:(r5)+,y1  ; side gain / 2
        sub     y0,b
        asr     b                       ; side
        add     y0,a
        asr     a           b,x0        ; mid
        mpy     x0,y1,b     x:(r5)+,y1  ; m (the ring's last word)
        asl     b           a,x1        ; the halving undone in the guard bits
        tfr     x1,a
        tfr     x1,b        b,y0        ; scaled side
        add     y0,a        x:(r0)+,x0  ; mid + side ; dry L
        sub     y0,b                    ; mid - side = wet R
; ---- MIX and write back --------------------------------------------------
        move    a,x1                    ; wet L, limited as a store would
        tfr     x1,a        b,y0        ; wet R, limited
        sub     x0,a        x:(r0)-,x0  ; dry R
        tfr     y0,b
        asr     a
        sub     x0,b
        asr     b           a,x0        ; (wet L - dry L)/2
        move    x:(r0)+,a               ; dry L
        mac     x0,y1,a     b,y0        ; (wet R - dry R)/2
        mac     x0,y1,a     x:(r0)-,b   ; out = dry + 2 m (wet - dry)/2 ; dry R
        mac     y1,y0,b
        mac     y1,y0,b     a,x:(r0)+
        move    x:(r5)+,a               ; the next sample's head flag
        move    b,x:(r0)+               ; the frame advance: n0 = 1, two steps
ch_end:
        move    #>$ffffff,m5            ; the rings' modulo, back to linear
        move    #>$ffffff,m6
        rts

; ===========================================================================
; BYPASS: frames untouched -- nothing to do at all (Spectrum's shape)
; ===========================================================================
ch_bypass:
        rts

; ---------------------------------------------------------------------------
; ch_rset -- one ramped ring word, per block (26 Sep 2026). The word is a
; RUN value the loop's head steps once per sample, 1/16 of the way from
; where the last block ended to this block's target (Spectrum's cutoff
; ramp form); a step that rounds to 0 puts it on the target, and the first
; block after init ($55 = 0) starts it there.
; In: y1 = the target, r3 -> the word, r6 -> its step. Out: b = the run
; value, r3 and r6 each one on. Clobbers a, x0, y0.
; ---------------------------------------------------------------------------
ch_rset:
        move    x:(r7+$55),b
        tst     b
        move    x:(r3),b                ; the run value (moves keep the flags)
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
        move    b,x:(r3)+
        rts
