; ---------------------------------------------------------------------------
; BusVerb: an eight-line FDN reverb. Four series input allpasses into eight
; 4096-word lines (spacing 0x1000, modulo 0xFFF) with an 8x8 fast
; Walsh-Hadamard, one-pole damping and a low cut inside the feedback path,
; an interpolated LFO on every line, a shimmer pitch shifter, a gate and
; mid/side width. The tank tap loop runs over a per-line state table in
; absolute Y; lines 0 and 1 carry an in-loop allpass, lines 2-7 do not.
;
; The buffer base is the literal Y:0x4000, every instance: the bank's whole
; FX2 allocation (0x4000..0xBFFF) is the eight lines. Every other buffer is
; in this core's half of the shared window (build_bus.py rewrites the base
; literal per payload):
;   lines      base+0x0000 .. base+0x7fff   4096 words each, spacing 0x1000
;              taps to ~3914 (89 ms) at SIZE max
;   pre-delay  shared+0x1000 .. 0x1fff      4096 words: mapped and cleared
;                                           by the warm-up, never read or
;                                           written otherwise
;   input APs  shared+0x2000 .. 0x3fff      2048 words each, taps
;                                           641/1051/1511/1949
;   shimmer    shared+0x0800 ..             2048 words (NOSHIM=1 excises it)
;   in-loop AP shared+0x4000/0x4200         512 words each, taps 298 446
;   tank state shared+0x4500 .. 0x4547      the per-call tables: read
;                                           pointers, line state, gains
;                                           (laid out where they are built,
;                                           "the per-call tables")
;   bloom APs  shared+0x4800/0x5000         2048 words each, taps 1801/1291
;
; Tap constants are fractions of the line length ($3DD800 = 1979/2048), so a
; re-layout moves only the modulo, the spacing and the shift counts.
;
; Only the damping and LO states in there persist, with no save/restore (one
; REVERB SERVER per bank; the warm-up zeroes the whole allocation, these
; tables included).
;
; State in the per-instance r7 block ($00..$83; $84+ hangs the DSP). Per
; block unless it says otherwise; "persistent" survives between blocks.
;   $00..$03      this MODE's line fractions
;   $04           per-mode wet high-cut coefficient
;   $05..$07/$3e  the diffuser taps, 2048 - tap
;   $08           line 4's (4096 - tap); then the bloom output, per sample
;   $09/$7c       WET ramped per sample / its step; $70 WET, glided
;   $0a/$0f       shimmer: the one-pole / the write phase (persistent)
;   $0b/$0d       the per-call tables / the line gains in them
;   $0c           REV bus auto-gain 1/sqrt(N)
;   $0e           SHMR, glided
;   $11/$13       wet limiter: gain (persistent) / |yR| for the next sample
;   $14           the dispatcher's call flag
;   $15           parks; the tank input, per sample
;   $16..$1d      the tank's outputs l0..l7, per sample, walked by pointer
;   $1e           the TIME law: k_mode, then line gain at a full line
;   $1f/$36       DAMP / LO coefficients, glided
;   $20           wet gain (wgain/2)
;   $21/$22 $23/$24 $56/$57 $58/$59 $74/$75 $76/$77 $7a/$7e $7f/$80
;                 LFO int/frac, lines 1, 0, 2 .. 7
;   $25           DIFF's g, glided; $3f its mode offset
;   $27/$29/$30   the gate: GLVL, GHOLD, GCNT (GLVL and GCNT persistent)
;   $28/$63       this call's chain / REV ACC read address; $6a the REV ACC
;                 write address (walked per sample; none under AUX FRAME)
;   $2a/$2b       wet high-cut states M / S (persistent)
;   $2c           SHFT's read-phase step
;   $2f           LFO base increment; $64 the tank modulation depth
;   $31/$33 $34/$35  in-loop AP LFO int/frac, A / B
;   $3a..$3d      the shimmer's ring and this block's wobble
;   $45 $78 $79 $46 $08 $71 $4e $4b  (4096 - tap), lines 0..7
;   $81 $4f $50 $51 $47 $48 $49 $4a  LFO phase, lines 0..7 (persistent)
;   $52           the private line base
;   $5a/$5b       LFO triangle stash, lines 0/1
;   $5c           TIME's t, glided
;   $5d           this call's frame offset; $6b last-seen rotation
;   $65           the chain gain, 1/8 while the delay is live, else 0
;   $6c/$6f       lines 4-7 tap scale / SIZE's mode scale
;   $72/$73       damping / modulation scale per mode
;   $7b           bloom g
;   $82           warm-up counter, $2c0000 | blocks, capped at 0x100
;   $83           write phase (persistent, masked on load as well as save)
;   $37..$40      the shimmer's lag search: the candidate, the best so far,
;                 its correlation (two words); $43 the lag found, $41/$42
;                 the heads' distance now and its negative (all persistent)
;   free: $10 $12 $26 $2d $2e $32 $44 $4c $4d $53..$55
;         $5e..$62 $66..$69 $6d $6e $7d
;
; Parameters (page 1 slots 0-5, page 2 slots 6-11):
;   p0 DEL  -> this host's own dry send into the delay (the AUX
;              accumulator, counted as an AUX client while nonzero; ramp
;              and pointer in core-private y:$09f4..$09f6)
;   p1 REV  -> this host's own dry send into the reverb (written to the
;              REV accumulator, flagged at y:$981); slot 0 until 26 Sep 2026
;   p2 SIZE, p3 SHMR (linked), p4 SHFT (6 intervals, -12..+24)
;   p5 WET  -> the reverb's level: the host prints wet*WET under its dry
;   page 2: MODE (slot 6, $c's KNOB field), TONE (slot 7, $c's companion:
;   LP and HP on one knob, the HI/LO blocks), DIFF (slot 8, $d's KNOB
;   field), GATE (slot 9, $d's companion), DLY (slot 10, $e's KNOB
;   field), TIME (slot 11, $e's companion: the decay law, README.md; page-1
;   slot 1 until 26 Sep 2026)
;   core-private y:$09f1 delay-liveness grace; $09f0 the REV level for
;   the loop; $09f3 SIZE's glide state; $09f4/$09f5 DEL's ramp and step;
;   $09f6 DEL's AUX write pointer; $0905/$0906 the shimmer's read
;   phase and HP state
;
; Every proc() call runs the position-0 rotation-flip-and-clear housekeeping
; modules/send/send_client.asm describes, sums the shared REVERB accumulator
; into its input (one block of latency) and prints its wet under the host's
; dry (20 Sep 2026: the wet leaves through the host and nowhere else; the
; published stage output and the T8 return went). The body runs on
; BOTH dispatcher calls: the a=0 call is the first sub-block, frames
; [0,split) at r0=0 with n7=split; only the LFO advance gates on the a flag.
; The warm-up (a tagged block counter in r7+$82) zeroes the allocation 128
; words a block over 256 blocks and outputs dry until warm.
; ---------------------------------------------------------------------------

; LINES = 8, the tank loop bound, is hardcoded: dsp_asm has no equ.

init:
; the glided coefficients (20 Sep 2026) start from 0: a short fade-in on
; select instead of a block of whatever the slot held
        clr     a
        move    a,x:(r7+$0e)            ; SHMR
        move    a,x:(r7+$1f)            ; TONE's c
        move    a,x:(r7+$36)            ; TONE's LO
        move    a,x:(r7+$25)            ; DIFF's g
        move    a,x:(r7+$70)            ; WET
        move    a,x:(r7+$5c)            ; TIME's t (the glide state)
        move    a,x:(r7+$37)            ; the shimmer's lag search, from its
        move    a,x:(r7+$38)            ; first candidate
        move    a,x:(r7+$40)
        move    #>$800000,a
        move    a,x:(r7+$39)
        move    #>$400,a                ; its heads start half a ring apart
        move    a,x:(r7+$43)
        move    a,x:(r7+$41)
        neg     a
        move    a,x:(r7+$42)
        clr     a
        move    a,y:>$09f3              ; SIZE's f (the glide state)
        move    #>$ffffff,a
        move    a,y:>$09f4              ; DEL's ramp (the per-sample level): -1,
        rts                             ; so it starts AT the knob (SEND's seed)

proc:
; ---- HOSTGUARD: a remix that hides or locks this engine has the build put
; its host-slot test here (r7 == 0x6200, this core's position 0: T1 on
; core 1, T5 on core 0); elsewhere the call returns before touching any
; state, an exact dry pass. A comment in every other remix.
; HOSTGUARD
; ---- BOTH calls are audio; the A accumulator says which sub-block --------
        move    a,x:(r7+$14)            ; the dispatcher's call flag, stashed
                                        ; (0 = the a=0 sub-block, $010000 = a=1)
; ---- this call's frame offset, from r0 (21 Sep 2026) --------------------
; The dispatcher passes r0 = 0 on a block's first call and r0 = 2 x split on
; the a=1 call of a split block (measured under the port: r0 = $e for a trig
; at frame 7). Until 21 Sep 2026 the offset was reconstructed from a flag
; and a split the a=0 call stashed in $65/$66 for the matching a=1 call; on
; the unit a host with a trig on every step (T2 THRU, T3 STATIC) washed with
; white noise while the port stayed clean, the shape of a stash that does
; not survive between the two calls: a second call taken for a first one
; advances position 0's rotation tracker twice in a frame, and the tracker
; keeps a lead of one for ever (a metallic wash on every power cycle). r0
; needs no state.
        move    r0,a
        asr     #$1,a,a                 ; words -> frames
        and     #>$f,a                  ; 0..15 by construction; garbage masked
        move    a1,x0
        move    x0,a                    ; A2-clean
        move    a,x:(r7+$5d)            ; this call's frame offset
bus_off_done:

; ---- position-0 housekeeping: flip the shared bus rotation, clear the new
; write-target ACC buffers. Gated on r7==0x6200 AND offset==0 -- copied from
; modules/send/send_client.asm, must stay identical (BUS.md Known limitations).
; Housekeeping is normally done by position 0 (r7 == 0x6200, the bank's first
; FX2 call). That alone breaks the moment the first track's FX2 is NONE: our
; code never runs there, so nobody flips the rotation or clears the
; accumulators, and the bus saturates. NONE became selectable with the task-11
; menu, so this is reachable in ordinary use.
;
; Self-healing election instead. Position 0 still housekeeps whenever it runs.
; Any other instance takes over if it sees that the rotation has NOT changed
; since the last time it ran -- which can only mean nobody housekept in
; between. Costs one r7 word (the rotation this instance last saw) and no new
; global signal, so it needs nothing the bus does not already have.
;
; Gated on the split offset FIRST: only a block's first call may housekeep, so
; a split block's second call can never flip a second time -- the same trap
; the original position-0 code was written around.
; XBUS_GATE -- build_bus.py substitutes a payload gate here when XBUS=1.
; A shared-memory bus is housekept by ONE core only: both cores number their
; own instances from zero, so each core's position 0 believes it is the
; housekeeper and they would flip the shared rotation TWICE a block, cancelling
; out and silently desyncing the bus -- the same trap the split-call gate
; below was written around, one level up. Payload B is sent straight to
; bus_notfirst, so it still finds this block's write targets but never elects.
; Inert in a normal build: it is a comment.
        move    x:(r7+$5d),a
        tst     a
        bne     bus_notfirst                ; not this block's first call
        move    r7,a
        move    #>$6200,x0
        cmp     x0,a
        beq     bus_dohk                ; position 0: always the housekeeper
        move    y:>$900,a
        and     #>$70,a
        move    a1,x0
        move    x0,a                    ; offset now, A2-clean
        move    x:(r7+$6b),x0
        cmp     x0,a
        bne     bus_seen                ; it moved: someone else housekept
bus_dohk:                               ; nobody did -- take over this block

; y:>$900 holds the WRITE OFFSET (0/16/32/48), not the bare buffer index --
; see the layout comment in modules/send/send_client.asm. FOUR buffers, so the rotation
; is +16 mod 4 and the mask that does the modulo sanitises boot garbage too.
; No `asl #$4` follows: the value is already scaled.
        move    y:>$900,a
        add     #>$10,a
        and     #>$70,a
        move    a1,x0                   ; A2-clean: a boot word with bit 23 set
        move    x0,a                    ; would saturate the store
        move    a,y:>$900               ; the new CURRENT rotation
; ⚠️ CLEAR THE BUFFER WRITTEN **NEXT** BLOCK, NOT THIS ONE.
; Clearing the buffer we are about to write races the OTHER core's writers:
; core 0 clears at the start of its block and everyone fills it during that
; block, so a core-1 writer that gets there BEFORE core 0's housekeeper has
; its contribution written and then wiped. Straddle that boundary and the
; sender drops out on some blocks and not others -- intermittent dropout,
; which is broadband hash exactly like the two defects before it.
; The four-buffer rotation fixed clear-vs-READ and the per-core tracking fixed
; which-buffer; NEITHER touches clear-vs-WRITE. This does, and it is free:
; with four buffers there is an idle slot. The buffer written next block was
; last READ a full block ago and will not be WRITTEN for another full block,
; so clearing it now has a block of margin on both sides.
        add     #>$20,a                 ; two on: written two blocks from now,
        and     #>$70,a                 ; last read three blocks ago
        move    a,x0                    ; bases for the clear AND the count

        move    #>$901,b                ; ONE BUS (6 Sep 2026): the AUX
        add     x0,b                    ; accumulator, the only one left
        move    b,r2                    ; r2 = AUX ACC[new] base
        move    #>$ffffff,m2
        clr     a
        do      #16,>bus_zclr
        move    a,y:(r2)+
bus_zclr:
        move    #>$9d8,b                ; the REV accumulator: the chain's
        add     #>$80,b                 ; base plus its length
        add     x0,b
        move    b,r2                    ; r2 = REV ACC[new] base
        do      #16,>bus_racclr
        move    a,y:(r2)+
bus_racclr:
        nop
; ---- release both server-role locks for this block (BUS.md hardware test 3)
; a is still 0 from the clear loop above. Whichever of the three effects is
; position 0 does this, so the locks are freed exactly once per block and
; re-claimed below in dispatch order.
        move    a,y:>$9c1               ; DELAY SERVER role owner
        move    a,y:>$9c2               ; REVERB SERVER role owner
; ---- reset the new write buffer's SEND COUNT, alongside its accumulators ---
; The housekeeping is duplicated between this file and modules/send/send_client.asm and
; must stay in step (BUS.md). x1 holds the NEW OFFSET from the rotation above.
; Without this the count grows without bound and the auto-gain above divides by
; garbage.
; The counts are one word per buffer, not sixteen, so this is one of the three
; places the offset is scaled back down to a bare index.
        move    x0,a                    ; the SAME buffer the clear loop just
        asr     #$4,a,a                 ; zeroed: count and accumulator move
        move    #>$9c7,x0               ; together (0..3); the AUX count
        add     x0,a
        move    a,r1
        clr     a
        move    a,y:(r1)                ; AUX count = 0
        move    r1,b                    ; the REV count, same index: 0x983
        move    #>$44,x0                ; sits 0x44 below the AUX count
        sub     x0,b                    ; 0x9c7 (both relocate together)
        move    b,r1
        nop
        move    a,y:(r1)                ; REV count = 0
bus_seen:
        move    y:>$900,a               ; remember this block's offset so next
        and     #>$70,a                 ; block we can tell whether anybody
                                        ; else housekept in between
        move    a1,x0
        move    x0,a
        move    a,x:(r7+$6b)
bus_notfirst:

; ---- server-role lock: only ONE REVERB SERVER may run per bank -----------------
; Both servers use a FIXED, hardcoded Y base identical for every instance, so
; two of the same role would share one set of buffers and drive each other's
; feedback path -- measured on hardware as a solid, unchanging tone (BUS.md's
; hardware test 3). The lock is released once per block by whichever effect is
; position 0 (above) and claimed here in dispatch order: the first instance to
; arrive owns the role for that block, any duplicate rts's without touching
; the audio buffer at all, which is an exact dry passthrough.
;
; Keyed on r7 (this instance's own state block), so a split block's two calls
; both match the same owner and the second is not mistaken for a duplicate.
        move    y:>$9c2,a
        move    a1,x0
        move    x0,a                    ; A2-clean before the compare
        tst     a
        beq     bus_claim               ; free: take it
        move    r7,x0
        cmp     x0,a
        beq     bus_mine                ; already ours (split block's 2nd call)
        rts                             ; a duplicate: pass audio through
bus_claim:
        move    r7,a
        move    a,y:>$9c2
bus_mine:
; MARKER_LOCK

; ---- this call's REVERB ACC read address and WET write address ----------
; READ is the OTHER buffer from the current write rotation -- the one every
; SEND client (and our own dry sum, below) finished filling last block
; (one-block latency, BUS.md's Mechanism section). WRITE uses the SAME
; rotation clients currently write into, so it is complete and ready by the
; time next block flips -- for a future cross-bus reader (task 10), not
; consumed by anything yet.
; y:>$900 holds the WRITE OFFSET already scaled by the 16-word buffer stride,
; so the write addresses need no shift at all. THE READ TARGET IS TWO BUFFERS
; BACK, `write + 32 & $30` -- with four buffers that leaves an idle block on
; each side of the reader, which is the cross-core race fix (see the layout
; note in modules/send/send_client.asm).
; ---- chain_live: is the delay (chain stage 1) running? -------------------
; The delay stamps y:$9c3 nonzero every block it processes (after its
; warm-up); this reads it, clears it (clear-on-read, single writer, single
; reader -- the station has its own word, $9c5) and keeps 3 blocks of grace
; in CORE-PRIVATE y:$09f1 (r7 is full). The tank hears the REV accumulator
; (every REV send and this host's own SEND) plus, while the delay is live,
; the chain buffer (the repeats x DLY); a chain gain of 0 keeps a stale
; chain out when it is not (25 Sep 2026: the sends split into DEL and REV;
; the aux was the reverb's input until then).
; FRAME_CHAIN_BEGIN
        move    y:>$09f1,b              ; blocks of grace left
        move    #>$9c3,r5               ; the delay's stamp word
        bsr     stampgr                 ; b = grace after this block's stamp
        move    b,y:>$09f1
        clr     a                       ; (BEFORE the tst: clr sets the CCR)
        move    #$10,x0                 ; 1/8: the loop's asl #3 lands the
        tst     b                       ; chain word untouched (mpy by
        tne     x0,a                    ; $100000 then <<3 is the identity)
; FRAME_CHAIN_END
        move    a,x:(r7+$65)            ; this block's chain gain, else 0

        move    y:>$900,a
        move    a,x1                    ; x1 = write offset (0..112)
        add     #>$50,a                    ; five buffers on == three buffers back
        and     #>$70,a                    ; mod 8
        move    a,x0                    ; x0 = the read offset
        move    x:(r7+$5d),b            ; this call's split-aware frame offset
        move    #>$9d8,a                ; the CHAIN buffer
        add     x0,a
        add     b,a
        move    a,x:(r7+$28)            ; this call's chain read address
        add     #>$80,a                 ; the REV accumulator sits $80 above
        move    a,x:(r7+$63)            ; this call's REV read address
; ---- HOSTED: the frame engine (AUX FRAME) has no host. Its input is silence
; and its DEL and REV stay 0, so the build drops what sits between
; HOSTED_BEGIN and HOSTED_END there (tools/remix/geom.py): it adds 0.
; HOSTED_BEGIN
; ---- this call's REV ACC write address: the host's own SEND ---------------
; SEND's recipe: the REV base + write offset (x1, 0/16/../112) + the
; split-aware frame offset (b). The loop walks it in n2; the level is the
; knob's copy at y:$09f0.
        move    #>$9d8,a                ; the REV accumulator: the chain's
        add     #>$80,a                 ; base plus its length
        add     x1,a
        add     b,a
        move    a,x:(r7+$6a)            ; this call's REV ACC write address
; HOSTED_END

; ---- bus auto-gain: resolve 1/sqrt(N) for this block's READ buffer ------
; ---- the module's P table: n4 holds its base for the block --
        move    #>$fab1e0,n4            ; the table -- rewritten by build_bus.py
        move    #>$ffffff,m5            ; r5 linear: for the read below and the
                                        ; warm-up's clear ("whatever m5 the
                                        ; previous block left", 9 Aug)

        move    x1,a
        add     #>$50,a                    ; read offset = write + 5 buffers = 3 back
        and     #>$70,a                    ; mod 8
        asr     #$4,a,a                 ; -> bare index (0..7)
        add     #>$983,a                ; the REV count
        move    a,r5
        move    #>$1,x0                 ; the "one more client" increment
        clr     b                       ; b = 0 -- BEFORE the tst below
        move    y:>$981,a               ; our own SEND flag (last block's: the
                                        ; write below runs after this) -- the
                                        ; host's dry is in the REV accumulator,
                                        ; as a REV send's is, so it counts the
                                        ; same way
        tst     a
        tne     x0,b                    ; sending -> b = 1
        move    y:(r5),a                ; clients that wrote the buffer we read
        add     b,a                     ; ... plus ourselves, if sending
        and     #>$7,a                  ; masked: boot garbage cannot index wild
        move    a1,x0
        move    x0,a                    ; A2-clean before it becomes an offset
        move    a,n5                    ; the count, 0..7
        move    n4,r5                   ; the table (m5 linear, set above)
        move    p:(r5+n5),a             ; 1/sqrt(N): the reciprocals lead the table
        move    a,x:(r7+$0c)            ; this block's REV bus gain, used per sample.
                                        ; $0c, NOT $6d: $6d is the DIFFUSION
                                        ; allpass coefficient g. And $0c is
                                        ; the bus gain's ALONE: the md_* tap
                                        ; scale parked here for a day and every
                                        ; sample multiplied the bus by ~0.75
                                        ; instead of 1/N. It lives in $6c now.

; ---- the SEND knob is the host's client flag ------------------------------
; The knob field goes to y:$981 every block (one writer, one word, idempotent
; across a split block); the REV auto-gain above counts it as one client
; while it is nonzero, so an idle host takes no share (the phantom-client
; rule). Sticky
; rather than clear-on-read: a stamp lost to the other core's timing would
; step the delay's gain for a block. Not $9d3..$9d7: per-block state there
; was dead on hardware, mechanism unknown. What would falsify this: a delay
; whose level drops by 1/sqrt(N) when the reverb host's SEND comes up with
; nothing playing on it.
        move    x:(r6+$1),a             ; REV (slot 1 since 26 Sep 2026, slot 0
        and     #>$7f0000,a             ; until then), the knob field: the
                                        ; host's own dry into the REV bus
        move    a1,y:>$981              ; the REV client flag (shared window)
; The sample loop's copy of the level. r6 walks the state table in the loop,
; so the knob is copied to core-private Y at $09f0: a zero-padded `$09xx`
; literal is the one form the XBUS pass leaves alone (build_bus.py).
; Core-private rather than the shared window because per-block
; shared-window state was dead on hardware for in-loop reads (mechanism
; unknown); the flag above is only ever read per block. Outside the delay's
; own core-private words ($0901-$0904, $0907-$090d).
        move    a1,y:>$09f0             ; REV level, for the loop

; HOSTED_BEGIN
; ---- DEL: this host's own send into the delay's aux (26 Sep 2026) --------
; SEND's DEL recipe (modules/send/send_client.asm): the level ramped per
; sample from where the last block's ramp ended (core-private y:$09f4, zeroed
; at init; its step at $09f5), written with 3 bits of headroom into the AUX
; accumulator at this block's write offset (x1) plus this call's frame
; offset (the pointer at $09f6, walked per sample), and counted as an AUX
; client, on a block's first call, only while nonzero (an idle client that
; registers dilutes the real ones). Tapped from the dry at the loop's top,
; before the tank: T5's own wet never reaches the delay.
        move    x:(r6),a                ; DEL (slot 0), the knob field
        and     #>$7f0000,a
        move    a,y1
        move    y:>$09f4,b              ; the ramp's running value: -1 on the
        tst     b                       ; first block, so it starts AT the knob
        tmi     y1,b
        move    b,x0
        sub     x0,a                    ; 1/64 of the gap per sample (SEND's
        asr     #$6,a,a                 ; law since 26 Sep 2026)
        move    a,y0                    ; a0 holds the shifted-out bits: a
        move    y0,a                    ; clean reload, so Z reads a1 alone
        tst     a
        move    x0,b
        teq     y1,b                    ; a step of 0: on the knob
        move    b,y:>$09f4
        move    a,y:>$09f5              ; ... its per-sample step
        move    #>$901,a                ; the AUX accumulator
        add     x1,a                    ; + this block's write offset
        move    x:(r7+$5d),x0           ; + this call's frame offset
        add     x0,a
        move    a,y:>$09f6              ; the AUX write pointer, for the loop
        move    x:(r7+$5d),a
        tst     a
        bne     rvdelcnt                ; not this block's first call
        move    x1,a                    ; the WRITE buffer's count, as a bare
        asr     #$4,a,a                 ; index
        move    a1,x0
        move    x0,a
        move    #>$9c7,x0               ; the AUX count region
        add     x0,a
        move    a,r5                    ; (m5 linear: set above)
        move    #>$1,x0
        clr     b                       ; b = 0 -- BEFORE the tst below
        move    x:(r6),a                ; DEL
        and     #>$7f0000,a
        tst     a
        tne     x0,b                    ; sending -> b = 1
        move    y:(r5),a
        add     b,a
        move    a,y:(r5)                ; AUX count += 1 ONLY if sending
rvdelcnt:
; HOSTED_END

; ---- DLY: how much of the delay's repeats the chain carries ---------------
; Page-2 slot 10, $e's KNOB field, published to y:$982 every block (one
; writer, one word, like $981); the delay reads it per block and scales the
; wet it writes into the chain buffer. 0 = the tank hears the send alone.
        move    x:(r6+$e),a             ; DLY: page-2 slot 10
        and     #>$7f0000,a             ; knob field only
        move    a1,y:>$982              ; A1: the A2 an AND leaves is stale

        move    #>$ffffff,m0            ; audio is read and written via r0
        move    #>$4000,x0
        move    x0,x:(r7+$52)

; ---- warm-up: stock DARK's shape, adapted --------------------------------
        move    x:(r7+$82),a
        and     #>$fffe00,a                  ; tag field -- AND cleans A1 only
        move    a1,x0
        move    x0,a                    ; A2-clean before the compare
        move    #$2c,x0
        cmp     x0,a
        beq     warmtag
        clr     a                       ; garbage tag: warm-up starts at 0
        bra     warmrun
warmtag:
        move    x:(r7+$82),a
        and     #>$1ff,a                
        move    a1,x0
        move    x0,a                    ; the count, A2-clean
        move    #>$100,x0
        cmp     x0,a
        bge     warmdone                ; warmed: run the reverb
warmrun:
        move    a,x:(r7+$15)            ; count, for the save below
        asl     #$7,a,a                 ; count*128 -- clears the FULL private
                                        ; 0x8000 words: 256 blocks x 128 =
                                        ; 32,768. That allocation is now tank
                                        ; lines and nothing else.
        move    x:(r7+$52),x0
        add     x0,a
        move    a,r5                    ; base + count*128, count < 0x100 so
                                        ; the last word is base+0x7fff
        clr     b                       ; the zero source ...
        move    x:(r7+$52),x0           ; ... and both fill the AGU slot
        do      #128,>warmz
        move    b,y:(r5)+
warmz:
        move    #>$ffffff,m5            ; ISOLATION 9 Aug: the clear below wrote
                                        ; y:(r5)+ under whatever m5 the previous
                                        ; block left. Forced linear.
        move    x:(r7+$15),a            ; the count again, still A2-clean
        asl     #$4,a,a                 ; count*16 ...
        move    a,b
        move    x:(r7+$15),a
        asl     #$6,a,a                 ; ... + count*64 = count*80
        add     b,a
        move    #>$30000,x0             ; -> $38000 on payload B
        add     x0,a
        add     #>$800,a                
        move    a,r5
        move    #$7f,a                  ; wet limiter gain = 0.992 (climbs to
        move    a,x:(r7+$11)            ; 1.0 within its release; $13 is
                                        ; rewritten every sample)
        clr     b                       ; TWO instructions between the r5 write
        move    x:(r7+$15),x0           ; and the AGU read in the loop -- the
                                        ; same spacing the private clear above
                                        ; uses ("two data moves before the loop,
                                        ; to clear the AGU write"). With only
                                        ; ONE, r5 is read before the write has
                                        ; landed, the loop walks from a garbage
                                        ; base and dsp_host SIGSEGVs. x0 is dead
                                        ; here; the value loaded is irrelevant.
        do      #80,>wshclr
        move    b,y:(r5)+
wshclr:
        move    b,x:(r7+$81)
        move    b,x:(r7+$2a)            ; wet high-cut states (Round 11): boot
        move    b,x:(r7+$2b)            ; garbage here would click at warm-end
        move    b,x:(r7+$4f)
        move    b,x:(r7+$50)
        move    b,x:(r7+$51)
        move    b,x:(r7+$47)            ; LFO phase line 4 (8-line)
        move    b,x:(r7+$48)            ; LFO phase line 5
        move    b,x:(r7+$49)            ; LFO phase line 6
        move    b,x:(r7+$4a)            ; LFO phase line 7
        move    x:(r7+$15),a            ; reload count
        add     #>$1,a                
        move    #$2c,x0
        add     x0,a                    ; tag | count+1
        move    a,x:(r7+$82)
        bra     dry                     ; output stays dry until warm
warmdone:
; MARKER_WARM
        move    x:(r7+$52),x0           ; the base again: everything below
                                        ; derives buffers from x0

; ---- every buffer base, derived once per block --------------------------
;
; TWO REGIONS SINCE THE SHARED-WINDOW RE-LAYOUT (9 Aug 2026).
;
; The private allocation Y:0x4000-0xBFFF now carries THE EIGHT TANK LINES AND
; NOTHING ELSE, so they are free to grow into all 32,768 words of it. Every
; other buffer moved to this core's own half of the 64K shared window.
;
; Why the lines get the private half and not the shared one: the lines are the
; only thing needing a single UNBROKEN, self-aligned 32K block, and the private
; allocation is the only unbroken 32K there is. The shared half is fragmented
; by two things we do not own -- stock's per-frame parameter staging at
; 0x30000-0x30047, rewritten EVERY FRAME, and the bus scratch at
; 0x36000-0x37FFF -- so it suits the small buffers, which fit around them.
;
; ✅ The shared half really is ours: stock's own FX2 allocator table at X:0x255
; hands payload A 0x30000/0x34000 and payload B 0x38000/0x3C000, measured from
; the raw image (XBUS.md). The cores' shared-window slots do not overlap.
;
; ⚠️ THE `$30000` BELOW IS REWRITTEN TO `$38000` ON PAYLOAD B by build_bus.py's
; blanket per-payload substitution, and that is CORRECT here -- a reverb on
; core 1 must use core 1's half or it would collide with core 0's reverb in the
; same physical memory. It also means this literal must not be spelled any
; other way, and that no unrelated `$30000` may appear in this file.
;
; Everything below still derives from x0, so the only change to the shape of
; this block is which base x0 holds.
; ($10..$13, lines 0-3's bare bases, were still stored here until 14 Sep
; 2026 -- 20 words with no reader in this file, the roll source or the
; build's LFO slot tables.)
; ---- everything that is NOT a tank line: the shared window --------------
; x0 is reloaded with the shared base and every derivation below keeps the
; same `add x0,a` shape it had against the private base.
        move    #>$30000,x0             ; -> $38000 on payload B (see above)
        move    #>$4500,a
        add     x0,a
        move    a,x:(r7+$0b)            ; the tank's per-line state table A
        move    #>$4530,a
        add     x0,a
        move    a,x:(r7+$0d)            ; the line gains (their order is below)

; ---- state lives in r7, which is already per-instance and persistent ----
; ---- rebuild the four delay pointers from the saved phase ----------------
        move    x:(r7+$83),a
        and     #>$fff,a                  ; mask on LOAD: the phase may be garbage
        move    a1,x0                   ; -- but AND cleans A1 ONLY. Garbage with
        move    x0,a                    ; bit 23 set sign-extends A2 = $ff, and
                                        ; every move a,rN then SATURATES to
                                        ; $800000: the first line access goes to
                                        ; Y:0x800000, off-chip, and the bus waits
                                        ; forever. THIS WAS THE TWO-TRACK FREEZE:
                                        ; track 2's page held bit-23-set garbage,
                                        ; track 1's did not. Reproduced in the
                                        ; emulator by poisoning X:(r7+$83).
        move    x:(r7+$52),x0
        add     x0,a                    ; base + LINE_OFF(0x0)
        move    a,r1                    ; line 0
        move    #>$fff,m1               ; MODULO 4096: r1 is line 0's write
        move    #>$fff,m2               ; pointer, r2 walks the lines' read
                                        ; pointers. The base is the literal
                                        ; 0x4000 and the lines are 0x1000
                                        ; apart, so each is 4096-aligned as
                                        ; modulo requires.

; ---- MODE: character select, page-2 slot 6 ($c bits 16-23) ----------------
        move    x:(r6+$c),a
        and     #>$ff0000,a             ; slot 6's KNOB field, not SHMR's
                                        ; companion byte below it
        move    a1,x0                   ; AND cleans A1 only
        move    x0,a                    ; -> 0..2, MSB-ALIGNED ($010000 per
                                        ; step) as the short immediates the
                                        ; dispatch below compares against
; MODE_OVERRIDE
; ---- MODE: one table copy ----------------------------------
        move    #$2,x0                  ; BIG, MSB-aligned like the index
        cmp     x0,a
        tgt     x0,a                    ; index > 2 -> 2
        asr     #$a,a,a                 ; $010000 per step -> 64 per step,
                                        ; the row stride
        move    a,n5
        move    n4,r5                   ; the table (n4 since the bus gain)
        move    (r5)+n5                 ; + 64 * MODE
        move    #8,n5                   ; + the eight reciprocals that lead
        move    (r5)+n5                 ; the table (short: zero-extended)
        move    n7,y1                   ; park the sample count
        do      #17,>mdcpy
        move    p:(r5)+,n7              ; the r7 slot
        move    p:(r5)+,a               ; this MODE's value for it
        move    a,x:(r7+n7)
mdcpy:
        move    y1,n7                   ; the sample count back

    ; ---- SIZE: scale all eight tap lengths ----------------------------------
            move    x:(r6+$2),x0            ; SIZE: page-1 slot 2 (16 Sep 2026,
                                            ; linked to TIME on its left)
            move    #$4c,y1                 ; SIZE span
            mpy     x0,y1,a
            add     #>$333000,a                  ; 0.125 .. 0.993 ; f = 0.400 .. 0.989, was
; SIZE GLIDES (20 Sep 2026): f moves 1/64 of the way to the knob per block,
; so the eight taps step by a sample now and then instead of all jumping
; on a detent. The state (y:$09f3, zeroed at init) starts AT the target
; and is clamped to f's own range, so a garbage word cannot fold a tap.
            move    a,x0                    ; target f
            move    y:>$09f3,b
            tst     b
            teq     x0,b                    ; first block: at the target
            sub     b,a                     ; target - state (a: the target)
            asr     #$6,a,a
            add     b,a
            move    #>$333000,y0
            cmp     y0,a
            tlt     y0,a                    ; floor
            move    #>$7f0000,y0
            cmp     y0,a
            tgt     y0,a                    ; ceiling
            move    a,y:>$09f3
            move    a,x0                    ; then scaled by MODE's tap scale,
            move    x:(r7+$6f),y1           ; so SIZE moves within a character
            mpy     x0,y1,a                 ; rather than replacing it
            move    a,x1
; At the old floor the whole tank was 566 samples -- a mode spacing of 78 Hz,
; which is a metallic comb by construction and no amount of diffusion fixes
; it. Confirmed by ear ("smallest size sounds worst") and by measurement
; (at SIZE=16 nearly half the spectrum's energy sits in 1% of the bins).
; Raising the floor costs the smallest spaces, which were the bad ones.
            move    #>$1,y1                 ; the odd-forcing mask, hoisted for
                                            ; all eight lines (see below)
            move    #>$1000,n0              ; likewise: 4096, used 8 times below.
                                            ; An address register is free during
                                            ; setup and move n0,b is 1 word where
                                            ; move #>$1000,b is 2.
            move    x:(r7+$00),x0           ; this MODE's line 0 fraction
            mpy     x1,x0,a
            asr     #$a,a,a                 ; back to an integer tap (4096-word lines)
            or      y1,a                    ; force the tap ODD. y1 = 1, hoisted
                                            ; above: SIZE scales and truncates the
                                            ; prime nominals and the results share
                                            ; factors -- gcd hit 204 at SIZE=104,
                                            ; two lines locked at 216 Hz. x0 cannot
                                            ; hold it (each line loads its fraction
                                            ; there), y1 is free across this block.
            move    n0,b
            sub     a,b                     ; 4096 - tap, for the modulated read
            move    b,x:(r7+$45)            ; line 0 (all four lines read
                                            ; through the interpolated path)
            move    x:(r7+$01),x0           ; this MODE's line 1 fraction
            mpy     x1,x0,a
            asr     #$a,a,a                 ; back to an integer tap (4096-word lines)
            or      y1,a                    ; force the tap ODD (as line 0)
            move    n0,b
            sub     a,b                     ; 4096 - tap, for the modulated read
            move    b,x:(r7+$78)
            move    x:(r7+$02),x0           ; this MODE's line 2 fraction
            mpy     x1,x0,a
            asr     #$a,a,a                 ; back to an integer tap (4096-word lines)
            or      y1,a                    ; force the tap ODD (as line 0)
            move    n0,b
            sub     a,b                     ; 4096 - tap, for the modulated read
            move    b,x:(r7+$79)
            move    x:(r7+$03),x0           ; this MODE's line 3 fraction
            mpy     x1,x0,a
            asr     #$a,a,a                 ; back to an integer tap (4096-word lines)
            move    n0,b
            sub     a,b                     ; 4096 - tap
            move    b,x:(r7+$46)            ; line 3                    ; -tap, line 3 reads y:(r4+n4)
            ; ---- lines 4-7: the SAME four MODE fractions, RESCALED --------
            move    x:(r7+$6c),y0           ; this MODE's lines 4-7 tap scale
            mpy     x1,y0,a                 ; x1 is dead after this block (the
            move    a,x1                    ; decay block reloads it at ~1300)
            move    x:(r7+$00),x0           ; this MODE's line 0 fraction, rescaled
            mpy     x1,x0,a
            asr     #$a,a,a                 ; back to an integer tap (4096-word lines)
            or      y1,a                    ; force the tap ODD (y1=1)
            move    n0,b
            sub     a,b                     ; 4096 - tap
            move    b,x:(r7+$08)            ; line 4
            move    x:(r7+$01),x0           ; this MODE's line 1 fraction, rescaled
            mpy     x1,x0,a
            asr     #$a,a,a
            or      y1,a                    ; force the tap ODD (y1=1)
            move    n0,b
            sub     a,b
            move    b,x:(r7+$71)            ; line 5
            move    x:(r7+$02),x0           ; this MODE's line 2 fraction, rescaled
            mpy     x1,x0,a
            asr     #$a,a,a
            or      y1,a                    ; force the tap ODD (y1=1)
            move    n0,b
            sub     a,b
            move    b,x:(r7+$4e)            ; line 6
            move    x:(r7+$03),x0           ; this MODE's line 3 fraction, rescaled
            mpy     x1,x0,a
            asr     #$a,a,a
            move    n0,b
            sub     a,b                     ; 4096 - tap
            move    b,x:(r7+$4b)            ; line 7
            move    #>$fff,m6           ; r6 walks the state tables (the
                                        ; priming, the tank loop, the collect)
                                        ; inside one 4096-aligned block; set
                                        ; per block so whatever the previous
                                        ; effect left in m6 cannot wrap them.
                                        ; Left at $fff on rts (unchanged since
                                        ; the reverb first shipped)
            move    #>$fff,m5           ; LINE modulo, 4096 (increment 2): what
                                        ; runs under m5 between here and the
                                        ; sample loop is the lines 4-7 priming,
                                        ; whose y:(r5+n5) reads must wrap
                                        ; inside a 4096-word LINE. The gain-
                                        ; table writes in between never cross a
                                        ; 4096 boundary (16 words inside
                                        ; shared+0x4530), so the modulo is
                                        ; transparent to them. The in-loop AP
                                        ; priming below switches m5 to $1ff
                                        ; itself and leaves it at $7ff, which
                                        ; is what the sample loop's DIFFUSERS
                                        ; need. Set here, AFTER the warm-up's
                                        ; linear r5 walk (which m5 is forced
                                        ; linear for at entry); the state save
                                        ; at the end forces it linear again.

; ---- feedback gain from TIME --------------------------------------------
        move    x:(r6+$e),a             ; TIME: page-2 slot 11, $e's companion
        and     #>$7f00,a               ; field (page-1 slot 1 until 26 Sep
        asl     #$8,a,a                 ; 2026) -> value<<16, t
; t GLIDES (26 Sep 2026): 1/32 of the way to the knob per block in $10,
; snapping to it when the step rounds to nothing; 0 (init) starts at the
; knob. The line gains below are per block, and a TIME jump stepped them.
        move    a1,y1                   ; t, the knob
        move    x:(r7+$5c),b
        tst     b
        teq     y1,b                    ; the first block: at the knob
        move    y1,a
        move    b,x0
        sub     x0,a
        asr     #$5,a,a
        move    a,x1                    ; a0 holds the shifted-out bits: a
        move    x1,a                    ; clean reload, so Z reads a1 alone
        add     x0,a
        cmp     x0,a                    ; no progress: at the knob
        teq     y1,a
        move    a,x:(r7+$5c)
        move    a,x0
        move    #>$3bbbbb,y1            ; the bloom's g: 0.40 + 0.467 t
        mpy     x0,y1,a
        add     #>$333333,a
        move    a,x:(r7+$7b)
        move    #>$7fffff,a
        sub     x0,a                    ; 1 - t
        move    a,x0
        move    x0,y1
        mpy     x0,y1,a                 ; (1 - t)^2  (signed order; both >= 0)
        move    a,x0
        move    #>$2e978d,y1            ; d_span 0.364
        mpy     x0,y1,a
        add     #>$072b02,a             ; + d_min 0.056
        move    a,x0
        move    x:(r7+$1e),y1           ; k_mode, parked by the md_ block
        mpy     x0,y1,a                 ; d = k * (...)
        neg     a
        add     #>$2d413c,a             ; $1e = a - d
        move    a,x:(r7+$1e)

        move    x:(r7+$0d),r5           ; -> line 0's gain. The feedback stage
                                        ; reads them in the order its
                                        ; butterflies come out: 0 4 1 5 2 6 3 7
        move    #2,n5                   ; stride 2 (short immediate: address
                                        ; register, zero-extended -- safe)
        move    #>$2d413c,x1            ; anchor a = 1/sqrt(8), held for sub/add
        move    x:(r7+$1e),a
        sub     x1,a
        move    a,y1                    ; ($1e - a), group A's multiplier
        move    x:(r7+$00),x0           ; line 0 fraction (half-scale)
        mpy     x0,y1,a                 ; frac*($1e-a) -- plain product
        asl     a                       ; r_0*($1e-a), r_0 = 2*frac_0 = 0.966
        add     x1,a                    ; + a
        move    a,y:(r5)+n5             ; line 0 gain
        move    x:(r7+$01),x0
        mpy     x0,y1,a
        asl     a
        add     x1,a
        move    a,y:(r5)+n5             ; line 1 gain
        move    x:(r7+$02),x0
        mpy     x0,y1,a
        asl     a
        add     x1,a
        move    a,y:(r5)+n5             ; line 2 gain
        move    x:(r7+$03),x0
        mpy     x0,y1,a
        asl     a
        add     x1,a
        move    a,y:(r5)+n5             ; line 3 gain
        move    x:(r7+$0d),r5           ; lines 4-7 take the odd words
; Lines 4-7 share the fractions, scaled by $6c: r_i = 2*frac_i*scale. The
; scale folds into y1 once (plain product again -- no asr compensation, the
; first build's asr was undoing a doubling that never happens).
        move    x:(r7+$6c),x0           ; lines 4-7 tap scale (positive)
        mpy     x0,y1,a                 ; scale*($1e-a)
        move    a,y1                    ; group B's multiplier
        move    (r5)+
        move    x:(r7+$00),x0
        mpy     x0,y1,a
        asl     a
        add     x1,a
        move    a,y:(r5)+n5             ; line 4 gain
        move    x:(r7+$01),x0
        mpy     x0,y1,a
        asl     a
        add     x1,a
        move    a,y:(r5)+n5             ; line 5 gain
        move    x:(r7+$02),x0
        mpy     x0,y1,a
        asl     a
        add     x1,a
        move    a,y:(r5)+n5             ; line 6 gain
        move    x:(r7+$03),x0
        mpy     x0,y1,a
        asl     a
        add     x1,a
        move    a,y:(r5)                ; line 7 gain

; ---- TONE, upper half = HI: the high cut inside the feedback path ---------
; The one-pole is s += c*(d-s), so a LARGE c tracks the input and keeps
; highs: LP 0 gives c = 0.125 (dark), LP 127 gives c ~ 0.99 (bright).
; ONE TONE KNOB (page-2 slot 7, $c's companion) DRIVES BOTH CUTS. TONE 0..64
; is LP 0..127 with HP at 0 (dark to flat); 64..127 is HP 0..126 with LP
; wide open (flat to thin). Both halves come from ONE sub: b = (TONE-64)<<16
; sets N while TONE < 64, and the tmi floors it to a clean 0 for the LO
; block below (HP-equivalent = 2*(TONE-64), so 0 up to 64: bypassed exactly).
; The LP-equivalent is min(2*TONE, 127), the clamp a second Tcc off the same
; sub (moves between, so the CCR survives): TONE >= 64 loads 63.5<<16 before
; the doubling, which is 127<<16 after it -- the old default EXACTLY.
; ⚠️ Letting the store limiter clamp instead (drop the tpl: 2*TONE<<16 is
; >= 1.0 from TONE 64 up and `move a,x0` saturates it to $7fffff) was tried
; to save 3 words and rendered -1.7 dB different from the old default: LP
; 127.99 is c = 1.0, a one-pole with NO high loss per pass, where 127 is
; 0.993 and its -0.12 dB per pass compounds over the tail. TONE 63 vs old
; LP 126 (no limiter involved) rendered bit-identical, which is what pins
; the arithmetic; TONE 64 vs old HP 0 / LP 127 is the default's own gate.
        move    x:(r6+$c),a             ; TONE: page-2 slot 7, $c's companion
        and     #>$7f00,a               ; field (bits 8-15) since 16 Sep 2026
        asl     #$8,a,a                 ; TONE<<16
        move    a,x1                    ; parked: the two loads below are MOVES
        move    x1,b                    ; TONE<<16
        move    #$40,x0                 ; 64<<16
        sub     x0,b                    ; (TONE-64)<<16, N while TONE < 64
        move    x1,a                    ; TONE<<16 (moves leave the CCR alone)
        move    #>$3f8000,x0            ; 63.5<<16
        tpl     x0,a                    ; TONE >= 64 -> a = 63.5<<16
        move    #0,x0
        tmi     x0,b                    ; b = max(0, TONE-64)<<16, for LO
        asl     #$1,a,a                 ; a = min(2*TONE, 127)<<16, exact
        move    a,x0                    ; x0 = LP-equivalent knob field
        move    #$10,a                  ; c = 0.125 + 0.875*LP: the constant
        move    #$70,y1                 ; first, then mac -- one word fewer
        mac     x0,y1,a                 ; than mpy + add, and the same 56 bits
        move    a,x1                    ; scale by MODE's damping constant
        move    x:(r7+$72),y1           ; before it lands. The scale is <= 1.0,
        mpy     y1,x1,a                 ; so c stays inside its safe range and
        move    x:(r7+$1f),x0           ; the knob still spans within a mode;
        sub     x0,a                    ; glided: an eighth of the way per
        asr     #$3,a,a                 ; block (20 Sep 2026)
        add     x0,a
        move    a,x:(r7+$1f)

; ---- TONE, lower half = LO: the low cut inside the feedback path ----------
        move    b,x0                    ; x0 = (TONE-64)<<16, floored
        move    #$08,y1
        mpy     x0,y1,a
        move    x:(r7+$36),x0           ; LO coefficient, glided
        sub     x0,a
        asr     #$3,a,a
        add     x0,a
        move    a,x:(r7+$36)

; ---- WET: the reverb's level on top of the chain input -------------------
        move    x:(r6+$5),a             ; WET target
        move    x:(r7+$70),x0           ; last block's glided WET: where this
        move    x0,x:(r7+$09)           ; block's per-sample ramp starts
        sub     x0,a
        asr     #$3,a,a
        add     x0,a
        move    a,x:(r7+$70)            ; WET, glided (y:$09f3 is SIZE's
                                        ; glide state since 20 Sep 2026)
        sub     x0,a                    ; this block's change, spread over its
        asr     #$4,a,a                 ; 16 frames: the gain on the tail moved
        move    a,x:(r7+$7c)            ; in one step per block until 23 Sep
                                        ; 2026, a click per block while the
                                        ; knob turned (images 58-66)

; ---- the tank modulation depth, scales the LFO triangle -------------------
        move    #$1e,x0                 ; the tank modulation depth, PINNED at
                                        ; what the MOD knob's default (30) gave:
                                        ; the knob went 15 Sep 2026 (Sam: the
                                        ; modulation is the LFOs' and the
                                        ; station's; the tank must not go
                                        ; static), SHMR took its slot
        move    x:(r7+$73),y1           ; scaled per MODE, only ever down
        mpy     x0,y1,a                 ; (BIG sits at unity), so the knob keeps
        asl     #$1,a,a
        move    a,x:(r7+$64)            ; its full range inside each character

; ---- SHFT: shimmer interval select, page-1 slot 4 ------------------------
; The width is pinned at 0.75 at the output stage. SHFT selects the shimmer
; READ-PHASE STEP, in 11.12 fixed-point words per sample (the write is
; decimated 2:1, so step/0.5 is the pitch ratio), low to high:
;   0 -> $0400  ratio 0.5    -12  (sub-octave)
;   1 -> $0aab  ratio 4/3    +5   (fourth)
;   2 -> $0c00  ratio 3/2    +7   (fifth)
;   3 -> $1000  ratio 2      +12  (the default)
;   4 -> $1800  ratio 3      +19  (octave + fifth)
;   5 -> $2000  ratio 4      +24  (two octaves)
; An index past the table falls to -12. The step lands in $2c and the
; shimmer block integrates it into the read phase at y:$0905 (core-private,
; outside the delay's words, so a DEV build with both effects on one core
; cannot collide). Every `move #imm,b` below leaves the flags alone, so each
; beq tests the sub before it.
        move    x:(r6+$4),a             ; SHFT: page-1 slot 4
        and     #>$7f0000,a
        asr     #$10,a,a
        move    a1,x0
        move    x0,a                    ; SHFT index, A2-clean
        move    #>$400,b                ; -12
        tst     a
        beq     shfst
        move    #>1,x0
        sub     x0,a
        move    #>$aab,b                ; +5
        beq     shfst
        sub     x0,a
        move    #>$c00,b                ; +7
        beq     shfst
        sub     x0,a
        move    #>$1000,b               ; +12
        beq     shfst
        sub     x0,a
        move    #>$1800,b               ; +19
        beq     shfst
        sub     x0,a
        move    #>$2000,b               ; +24
        beq     shfst
        move    #>$400,b                ; past the table: -12
shfst:
        move    b,x:(r7+$2c)            ; read-phase step (WIDTH's old slot)

; ---- DIFFUSION: allpass coefficient -- slot 8, $d's KNOB field -----
        move    x:(r6+$d),a
        and     #>$7f0000,a             ; knob field only
        move    a1,x0
        move    x0,a
        move    a,x0
        move    #$2a,y1                 ; span sized so that base + full DIFF +
        mpy     x0,y1,a                 ; the LARGEST mode offset still lands
        move    #$2d,x0                 ; under ~0.80. At the old $380000 span
        add     x0,a                    ; PLATE overflowed $7fffff at DIFF=127
        move    x:(r7+$3f),x0           ; and g read NEGATIVE; the others sat at
        add     x0,a                    ; 0.88-0.97, where an allpass is a
        move    x:(r7+$25),x0           ; g, for every allpass -- glided, 1/64
        sub     x0,a                    ; per block (1/8 until 26 Sep 2026:
        asr     #$6,a,a                 ; a jump stepped the allpasses,
        add     x0,a                    ; tools/verify/verify_knob_clicks.py)
        move    a,x:(r7+$25)

; ---- SHMR: page-1 slot 3 ------------------------------------------------
        move    x:(r6+$3),a
        and     #>$7f0000,a             ; knob field, value<<16
        move    a1,x0                   ; SCALED TO A QUARTER. The raw knob is a
        move    #$60,y1                 ; loop gain on TOP of the tank's own
        mpy     x0,y1,a                 ; feedback, and by ear 25/127 raw (0.20)
        move    x:(r7+$0e),x0           ; is the sweet spot while 45 at TIME=90
        sub     x0,a                    ; (glided per block, 20 Sep 2026)
        asr     #$3,a,a
        add     x0,a
        move    a,x:(r7+$0e)
                                        ; already runs away. A quarter puts that
                                        ; sweet spot near the top of the travel
                                        ; instead of a fifth of the way up.
; ---- the LFO increment: pinned at what RATE 40 gave (the knob went 15 Sep
; 2026); 8x what it would be per sample, because the LFO is stepped once per
; block.
        move    #$28,a                  ; 40 << 16
        move    a1,x0
        move    x0,a
        move    a,x0
        move    #$50,y1
        mpy     x0,y1,a
        asr     #$8,a,a                 ; Round 13: BASE RATE x8, ~2.2 Hz at a
                                        ; mode scale of 1.0. The pinned ~0.4 Hz
                                        ; rate could not spread a mode across
                                        ; FFT bins, and the surviving modes
                                        ; towered 50-65 dB over the diffuse
                                        ; tail -- THE metallic end-ring,
                                        ; measured (latetail probe). An earlier
                                        ; seasick 2.84 Hz was fast-DEEP; this
                                        ; is fast-SHALLOW: every mode's depth
                                        ; scale is set so vibrato stays under
                                        ; ~12 cents.
        add     #>$180,a                
        move    a,x1                    ; fold in MODE's LFO rate scale, which the
        move    x:(r7+$2f),y1           ; md_ block parked here. SPEED still spans
        mpy     y1,x1,a                 ; its full range inside each character, the
        move    a,x:(r7+$2f)            ; same shape as MOD depth and damping.

; (the RATE speed select on slot 11 went with the MOD knob, 15 Sep 2026:
; the LFO runs at 1x, the default it always had)

        move    x:(r6+$d),a             ; GATE: page-2 slot 9, $d's companion
        and     #>$7f00,a               ; field = val*256 samples as it stands
        tst     a
        beq     g_off                   ; GATE=0 -> ungated
        move    #>2048,x0
        add     x0,a                    ; 2048 + val*256
        bra     g_st
g_off:
        move    #>$7fffff,a
        move    a,x:(r7+$27)            ; GLVL: open now, not after an attack
        move    #$40,a                  ; ~4.19M samples ~= 95 s: never closes
        move    a,x:(r7+$30)            ; GCNT: never runs out at GATE=0
g_st:                                   ; (g_off falls through with a still
                                        ; $400000, so one load serves GCNT and
                                        ; GHOLD)
        move    a,x:(r7+$29)            ; GHOLD

; ---- EIGHT INDEPENDENT LFOs, one per tank line --------------------------

        move    x:(r7+$81),a            ; line 0  (1.000x) phase
        move    x:(r7+$2f),x0           ; base increment, from RATE
        move    #$7f,y1                    ; rate x0.992
        mpy     x0,y1,b                 ; this line's own rate
        move    b1,x0
        add     x0,a
        and     #>$7fffff,a                  ; wrap
        move    a1,x0                   ; extract without saturating on A2
        move    x:(r7+$14),b            ; call flag: advance once per block,
        tst     b                       ; but USE the advanced value on both
        beq     lf3e
        move    x0,x:(r7+$81)
lf3e:
        move    x0,a
        sub     #>$400000,a                
        abs     a                       ; triangle, 0 .. $400000
        move    a,x:(r7+$5a)            ; stash: the AP modulator below clobbers it
        move    a,x0
; ---- in-loop allpass modulation (Dattorro): FIXED depth, never zero ------
; A moving allpass in the feedback path smears the modes on every
; circulation (REVERB.md). Depth is fixed at $200000 so it can never reach
; zero: a completely static tank rings.
        move    #$20,y1
        mpy     x0,y1,a
        move    a1,x1
        asl     #$8,a,a
        move    a2,x0
        move    x0,x:(r7+$31)            ; AP integer offset, 0..~31 samples
        move    x1,a
        and     #>$00ffff,a                
        asl     #$7,a,a                 ; shift by n-1, never n (REVERB.md's
        move    a,x0                    ; interpolation fraction rule)
        move    x0,x:(r7+$33)            ; AP fraction
        move    x:(r7+$5a),a            ; triangle back for the tank's own use
        move    a,x0
        move    x:(r7+$64),y1           ; MOD depth
        mpy     x0,y1,a
        move    a1,x1
        asl     #$8,a,a
        move    a2,x0
        move    x0,x:(r7+$21)           ; integer offset, 0..126 samples
        move    x1,a
        and     #>$00ffff,a                
        asl     #$7,a,a                 ; n-1: n=8 for the integer part above and
        move    a,x0                    ; the mask is 2^(24-8)-1, so the fraction
        move    x0,x:(r7+$22)           ; interpolation fraction

        move    x:(r7+$4f),a            ; line 1  (1.168x) phase
        move    x:(r7+$2f),x0           ; base increment, from RATE
        move    #>$6cc000,y1               ; rate x0.850
        mpy     x0,y1,b                 ; this line's own rate
        move    b1,x0
        add     x0,a
        and     #>$7fffff,a                  ; wrap
        move    a1,x0                   ; extract without saturating on A2
        move    x:(r7+$14),b            ; call flag: advance once per block,
        tst     b                       ; but USE the advanced value on both
        beq     lf4f
        move    x0,x:(r7+$4f)
lf4f:
        move    x0,a
        sub     #>$400000,a                
        abs     a                       ; triangle, 0 .. $400000
        move    a,x:(r7+$5b)            ; stash: the AP modulator below clobbers it
        move    a,x0
; ---- in-loop allpass B modulation, as A above -----------------------------
        move    #$20,y1
        mpy     x0,y1,a
        move    a1,x1
        asl     #$8,a,a
        move    a2,x0
        move    x0,x:(r7+$34)            ; AP integer offset, 0..~31 samples
        move    x1,a
        and     #>$00ffff,a                
        asl     #$7,a,a                 ; shift by n-1, never n (REVERB.md's
        move    a,x0                    ; interpolation fraction rule)
        move    x0,x:(r7+$35)            ; AP fraction
        move    x:(r7+$5b),a            ; triangle back for the tank's own use
        move    a,x0
        move    x:(r7+$64),y1           ; MOD depth
        mpy     x0,y1,a
        move    a1,x1
        asl     #$8,a,a
        move    a2,x0
        move    x0,x:(r7+$23)           ; integer offset, 0..126 samples
        move    x1,a
        and     #>$00ffff,a                
        asl     #$7,a,a                 ; n-1: n=8 for the integer part above and
        move    a,x0                    ; the mask is 2^(24-8)-1, so the fraction
        move    x0,x:(r7+$24)           ; interpolation fraction

; ---- LFO lines 2-7: ROLLED --------------------------------
        move    n7,a
        move    a,x:(r7+$15)            ; stash the sample count
        move    #>$facade,r5            ; LFOTAB -- rewritten by build_bus.py
        move    #>$ffffff,m5            ; r5 walks the table linearly
        do      #6,>lfrol
        move    p:(r5)+,y1              ; this line's rate constant
        move    x:(r7+$2f),x0           ; base increment, from RATE
        move    p:(r5)+,n7              ; phase slot -- hoisted 2 above its use
        mpy     x0,y1,b                 ; this line's own rate
        move    b1,x0
        move    x:(r7+n7),a             ; phase
        add     x0,a
        and     #>$7fffff,a                  ; wrap
        move    a1,x0                   ; extract without saturating on A2
        move    x:(r7+$14),b            ; call flag: advance once per block,
        tst     b                       ; but USE the advanced value on both
        beq     lfrsk
        move    x0,x:(r7+n7)
lfrsk:
        move    x0,a
        sub     #>$400000,a                
        abs     a                       ; triangle, 0 .. $400000
        move    a,x0
        move    x:(r7+$64),y1           ; MOD depth
        mpy     x0,y1,a
        move    p:(r5)+,n7              ; integer slot -- hoisted 3 above use
        move    a1,x1
        asl     #$8,a,a
        move    a2,x0
        move    x0,x:(r7+n7)
        move    p:(r5)+,n7              ; fraction slot -- hoisted 5 above use
        move    x1,a
        and     #>$00ffff,a                
        asl     #$7,a,a                 ; n-1, never n (REVERB.md's rule)
        move    a,x0
        move    x0,x:(r7+n7)
lfrol:
        move    x:(r7+$15),a            ; restore the sample count
        move    a,n7
; RESTORE m5 = $fff. This block sits between the line-modulo set (the
; "LINE modulo, 4096" store above the TIME section) and the lines 4-7
; priming, whose y:(r5+n5) seed reads MUST wrap inside a 4096-word line --
; that section's own comment says so. Leaving m5 linear here sent the
; priming's seed reads past Y:0xC000 on any block whose phase+offset
; crossed a line end: the seeds read zeros, every line's tail detuned by a
; hair, and the render was off by LSBs that grew with recirculation. Found
; by instruction-level trace against the unrolled engine after
; THREE state-comparison passes (X, Y, registers) all came back identical
; at block boundaries -- the divergence lived entirely inside the block.
        move    #>$fff,m5               ; the priming's wrap, put back

; ---- the per-call tables, y:TB = shared+0x4500 (x:$0b) -------------------
; Everything the sample loop walks, rebuilt here from this block's taps and
; LFO offsets. The loop keeps ABSOLUTE read pointers: a read is `y:(rN)+`
; under the buffer's modulo, and the pointer goes back in the table advanced,
; so no line and no allpass works out an address per sample.
;   TB+$00  8 x (last sample's tap, fraction, damping state, LO state)
;   TB+$20  the diffusers' write pointer, their 4 read pointers, the 2 blooms'
;   TB+$27  the 8 lines' read pointers, and one spare (a valid address: the
;           tank loop fetches one line ahead of itself)
;   TB+$30  the 8 line gains, 0 4 1 5 2 6 3 7
;   TB+$38  the in-loop allpasses' write pointer, then 2 x (read pointer,
;           fraction, last sample's tap)
;   TB+$40  the 8 Hadamard outputs, 0 4 1 5 2 6 3 7
; "Last sample's tap" is each interpolator's other neighbour: the pointer
; moves one word a sample, so this sample's older word is the last one's
; newer word. It is seeded here one word further back, because the offsets
; step with their LFO between blocks.
        move    x:(r7+$0b),r6           ; TB
        move    r1,a                    ; line 0's base + the phase
        and     #>$fff,a
        sub     #$1,a
        move    a,x1                    ; the phase, one word back
        move    x:(r7+$52),b            ; line 0's base
        lua     (r6+$27),r3
        move    #>$1000,y1              ; to the next line
        move    #3,n6                   ; fraction -> the next line's tap
        move    x:(r7+$45),a            ; line 0: 4096 - tap
        move    x:(r7+$23),x0           ; its LFO's whole samples
        sub     x0,a
        add     x1,a
        and     #>$fff,a                ; (never negative: the tap leaves 55 words)
        add     b,a
        move    a,r5
        add     y1,b
        move    x:(r7+$24),y0           ; the fraction
        move    y:(r5)+,x0              ; seeds the interpolator; r5 on the tap
        move    x0,y:(r6)+
        move    y0,y:(r6)+n6
        move    r5,y:(r3)+
        move    x:(r7+$78),a            ; line 1: 4096 - tap
        move    x:(r7+$21),x0
        sub     x0,a
        add     x1,a
        and     #>$fff,a
        add     b,a
        move    a,r5
        add     y1,b
        move    x:(r7+$22),y0
        move    y:(r5)+,x0
        move    x0,y:(r6)+
        move    y0,y:(r6)+n6
        move    r5,y:(r3)+
        move    x:(r7+$79),a            ; line 2: 4096 - tap
        move    x:(r7+$56),x0
        sub     x0,a
        add     x1,a
        and     #>$fff,a
        add     b,a
        move    a,r5
        add     y1,b
        move    x:(r7+$57),y0
        move    y:(r5)+,x0
        move    x0,y:(r6)+
        move    y0,y:(r6)+n6
        move    r5,y:(r3)+
        move    x:(r7+$46),a            ; line 3: 4096 - tap
        move    x:(r7+$58),x0
        sub     x0,a
        add     x1,a
        and     #>$fff,a
        add     b,a
        move    a,r5
        add     y1,b
        move    x:(r7+$59),y0
        move    y:(r5)+,x0
        move    x0,y:(r6)+
        move    y0,y:(r6)+n6
        move    r5,y:(r3)+
        move    x:(r7+$08),a            ; line 4: 4096 - tap
        move    x:(r7+$74),x0
        sub     x0,a
        add     x1,a
        and     #>$fff,a
        add     b,a
        move    a,r5
        add     y1,b
        move    x:(r7+$75),y0
        move    y:(r5)+,x0
        move    x0,y:(r6)+
        move    y0,y:(r6)+n6
        move    r5,y:(r3)+
        move    x:(r7+$71),a            ; line 5: 4096 - tap
        move    x:(r7+$76),x0
        sub     x0,a
        add     x1,a
        and     #>$fff,a
        add     b,a
        move    a,r5
        add     y1,b
        move    x:(r7+$77),y0
        move    y:(r5)+,x0
        move    x0,y:(r6)+
        move    y0,y:(r6)+n6
        move    r5,y:(r3)+
        move    x:(r7+$4e),a            ; line 6: 4096 - tap
        move    x:(r7+$7a),x0
        sub     x0,a
        add     x1,a
        and     #>$fff,a
        add     b,a
        move    a,r5
        add     y1,b
        move    x:(r7+$7e),y0
        move    y:(r5)+,x0
        move    x0,y:(r6)+
        move    y0,y:(r6)+n6
        move    r5,y:(r3)+
        move    x:(r7+$4b),a            ; line 7: 4096 - tap
        move    x:(r7+$7f),x0
        sub     x0,a
        add     x1,a
        and     #>$fff,a
        add     b,a
        move    a,r5
        add     y1,b
        move    x:(r7+$80),y0
        move    y:(r5)+,x0
        move    x0,y:(r6)+
        move    y0,y:(r6)+n6
        move    r5,y:(r3)+
        move    r1,y:(r3)               ; the spare: any line address
; r6 is on TB+$20 now: the diffusers and the blooms, 2048 words each
        move    #>$7ff,m5
        move    #>$30000,x0             ; -> $38000 on payload B
        move    r1,a
        and     #>$7ff,a                ; the phase in a 2048-word buffer: the
        move    a,x1                    ; line base is aligned, so r1 masked
        move    #>$2000,b
        add     x0,b                    ; diffuser 0's buffer
        move    #>$800,y1
        move    b,a
        add     x1,a
        move    a,y:(r6)+               ; the write pointer
        move    x:(r7+$05),a            ; diffuser 0: 2048 - this MODE's tap
        add     x1,a
        and     #>$7ff,a
        add     b,a
        add     y1,b
        move    a,y:(r6)+
        move    x:(r7+$06),a            ; diffuser 1: 2048 - this MODE's tap
        add     x1,a
        and     #>$7ff,a
        add     b,a
        add     y1,b
        move    a,y:(r6)+
        move    x:(r7+$07),a            ; diffuser 2: 2048 - this MODE's tap
        add     x1,a
        and     #>$7ff,a
        add     b,a
        add     y1,b
        move    a,y:(r6)+
        move    x:(r7+$3e),a            ; diffuser 3: 2048 - this MODE's tap
        add     x1,a
        and     #>$7ff,a
        add     b,a
        add     y1,b
        move    a,y:(r6)+
        move    b,y0                    ; shared+0x4000, the in-loop APs
        add     y1,b                    ; shared+0x4800, bloom AP a
        move    #>247,a            ; 2048 - 1801 (41 ms)
        add     x1,a
        and     #>$7ff,a
        add     b,a
        add     y1,b
        move    a,y:(r6)+
        move    #>757,a            ; 2048 - 1291 (29 ms)
        add     x1,a
        and     #>$7ff,a
        add     b,a
        move    a,y:(r6)+
; ---- the in-loop allpasses, 512 words each, on lines 0 and 1 -------------
; Dattorro puts a MODULATED allpass inside each tank half, before the long
; delay: an allpass in the feedback path multiplies echo density on every
; circulation, which is how a smooth tail comes out of finite memory.
        lua     (r6+$11),r4             ; TB+$38
        move    #>$1ff,m5
        move    r1,a
        and     #>$1ff,a
        move    a,x1
        add     y0,a
        move    a,y:(r4)+               ; the write pointer
        move    #>213,a                 ; 512 - 298, one word back
        move    x:(r7+$31),x0           ; its LFO's whole samples
        sub     x0,a
        add     x1,a
        and     #>$1ff,a
        add     y0,a
        move    a,r5
        move    x:(r7+$33),y1           ; the fraction
        nop
        move    y:(r5)+,b
        move    r5,y:(r4)+
        move    y1,y:(r4)+
        move    b,y:(r4)+
        move    #>65,a                  ; 512 - 446, one word back
        move    x:(r7+$34),x0           ; its LFO's whole samples
        sub     x0,a
        add     x1,a
        and     #>$1ff,a
        add     y0,a
        add     #>$200,a                ; allpass B's buffer
        move    a,r5
        move    x:(r7+$35),y1           ; the fraction
        nop
        move    y:(r5)+,b
        move    r5,y:(r4)+
        move    y1,y:(r4)+
        move    b,y:(r4)+
; ---- the shimmer's block constants ---------------------------------------
        move    y0,a
        sub     #>$3800,a
        move    a,x:(r7+$3a)            ; its buffer, shared+0x0800
        move    x:(r7+$21),a            ; line 0's LFO offset wobbles the read
        and     #>$3,a                  ; too, at a quarter: 11.12 words
        asl     #$15,a,a
        move    a,x:(r7+$3c)            ; the offset's quarter-words, in Q23
        move    x:(r7+$22),b
        asr     #$2,b,b
        add     b,a
        move    a,x:(r7+$3b)            ; ... plus the fraction's share (< 1)
        move    x:(r7+$21),a
        asr     #$2,a,a
        move    a,x:(r7+$3d)            ; the offset's whole words, 0..31

; ---- the loop's registers ------------------------------------------------
;   r0  the host's audio (none under AUX FRAME)
;   r1  line 0's write pointer, modulo 4096
;   r2  the lines' read pointers, modulo 4096
;   r3  the table walker; the in-loop allpasses' pointer, modulo 512
;   r4  linear    r5  modulo 2048    r6  linear
;   n0  the wet return's write pointer (AUX RETURNS)
;   n1  TB+$20    n2  the chain read pointer    n3  the REV read pointer
;   n4  $1000     n6  $800
        move    #>$7ff,m5
; ---- the shimmer's lag search --------------------------------------------
; Where one read head hands over to the other they must play the same part of
; the wave: out of step they cancel, and a held note dips and splits around
; its pitch. So their distance is the lag, 960..1087 words, at which the ring
; matches itself best: 32 products, 7 words apart, back from the write index.
; One lag a call, the best of each 128 taken; used from the next handover.
        move    x:(r7+$0e),a            ; SHMR: at 0 nothing reads the ring
        tst     a
        beq     szend
        move    x:(r7+$37),a            ; the candidate, 0..127
        and     #>$7f,a
        move    #>$7ff,m6
        move    a1,x1
        move    x:(r7+$0f),a            ; the write phase, two to a word
        and     #>$fff,a
        move    x:(r7+$3a),y0           ; the ring
        move    a1,x0
        tfr     x0,a
        asr     a
        move    #>$fffff9,n5
        move    a1,x0                   ; the write index
        tfr     x0,a
        add     y0,a
        tfr     x0,b
        move    a,r5
        sub     #>$3c0,b
        sub     x1,b
        and     #>$7ff,b                ; the write index - the lag
        move    #>$fffff9,n6
        move    b1,x0
        tfr     x0,b
        add     y0,b
        clr     a
        move    b,r6
        move    y:(r5)+n5,x0
        nop
        move    y:(r6)+n6,y1
        do      #32,>szmac
        mac     x0,y1,a         y:(r5)+n5,x0
        move    y:(r6)+n6,y1
szmac:
        asr     #$6,a,a                 ; 32 products < 1: no overflow in a1
        move    x:(r7+$39),b            ; the best so far, 48 bits
        move    x:(r7+$40),b0
        sub     a,b
        bge     sznot
        move    a1,x:(r7+$39)
        move    a0,x:(r7+$40)
        move    x1,x:(r7+$38)
sznot:
        tfr     x1,a
        add     #$1,a
        move    a1,x:(r7+$37)
        cmp     #>$80,a
        blt     szuse
        clr     a                       ; all 128 done: the best is the lag to
        move    a,x:(r7+$37)            ; use, and the search starts again
        move    a,x:(r7+$40)
        move    #>$800000,a
        move    a,x:(r7+$39)
        move    x:(r7+$38),a
        and     #>$7f,a
        add     #>$3c0,a
        nop
        move    a1,x:(r7+$43)
szuse:
; taken while the younger head plays alone (its age, less the wobble, well
; inside 256..960): the distance is free there
        move    y:>$0905,b              ; read phase, 11.12
        asr     #$c,b,b
        move    x:(r7+$0f),a
        and     #>$fff,a
        move    a1,x0
        tfr     x0,a
        asr     a
        sub     b,a
        and     #>$7ff,a
        move    a1,x0
        tfr     x0,a
        cmp     #>$160,a
        blt     szend
        cmp     #>$360,a
        bge     szend
        move    x:(r7+$43),a
        nop
        move    a,x:(r7+$41)
        neg     a
        nop
        move    a,x:(r7+$42)
szend:
        move    #>$1ff,m3
        move    #>$ffffff,m4
        move    #>$ffffff,m6
        move    #>$1000,n4
        move    #>$800,n6
        move    x:(r7+$0b),a
        add     #$20,a
        move    a,n1
        move    x:(r7+$28),n2
        move    x:(r7+$63),n3
; AUX_BEGIN
; AUX         move    y:>$36000,a
; AUX         and     #>$70,a
; AUX         asl     a
; AUX         add     #>$36300,a
; AUX         move    x:(r7+$5d),x0
; AUX         add     x0,a
; AUX         add     x0,a
; AUX         move    a,n0
; AUX_END
        do      n7,>rvend

; ---- input: mono sum, plus the shared REVERB bus accumulator (BUS.md) ----
; HOSTED_BEGIN
        move    x:(r0)+,a               ; L
        move    x:(r0)-,x0              ; R, and r0 back on L (m0 linear)
        add     x0,a
        asr     #$1,a,a
; The host's own sends: dry mono x DEL into the delay's AUX accumulator, and
; dry mono x REV (the knob's copy at y:$09f0) into this call's REV ACC slot,
; each with the writers' 3-bit headroom; the REV bus is read back three
; blocks on through the auto-gain, so the host is one client among N. The
; pointers advance through r5's post-increment under m5 = $7ff: the
; accumulators sit inside one 2048-aligned block, so the modulo never wraps.
        move    a,x1
; DEL: the dry x the ramped DEL level into the delay's aux
        move    y:>$09f4,a              ; DEL, ramped per sample
        move    y:>$09f5,y1             ; + this block's step
        add     y1,a
        move    a,y:>$09f4
        move    a,y1
        move    x1,x0
        mpy     x0,y1,a                 ; dry x DEL
        asr     #$3,a,a                 ; 3 bits of bus headroom
        move    y:>$09f6,b              ; the AUX write pointer
        move    b1,r5
        move    y:>$09f0,y1             ; REV level (spaces the r5 use)
        move    y:(r5),b
        add     b,a
        move    a,y:(r5)+               ; AUX ACC[write][i] += contribution
        move    r5,b
        move    b,y:>$09f6
        mpy     y1,x1,a
        asr     #$3,a,a                 ; 3 bits of bus headroom
        move    x:(r7+$6a),r5           ; this call's REV write address
        move    y:(r5),b
        add     b,a
        move    a,y:(r5)+               ; REV ACC[write][i] += contribution
        move    r5,x:(r7+$6a)           ; advanced one sample
; HOSTED_END
        move    n3,r5                   ; this sample's REV read address
        move    n2,r2                   ; ... and the chain's
        move    x:(r7+$0c),y1           ; auto-gain 1/sqrt(N)
        move    n1,r3                   ; TB+$20
        move    y:(r5)+,x1              ; the fully-summed REV sends three
                                        ; blocks back (the accumulators and the
                                        ; chain sit inside one 2048-aligned
                                        ; block: no wrap)
        mpy     y1,x1,a         y:(r2)+,x1      ; the repeats x DLY
        move    r2,n2
        move    r5,n3
        move    y:(r3),r5               ; the diffusers' write pointer
        move    x:(r7+$65),y0           ; 1/8 while the delay is live, else 0
        mac     x1,y0,a
        move    r5,r6                   ; held for this sample's writes ...
        asl     #$3,a,a                 ; undo the writers' 3-bit headroom
        move    (r5)+                   ; ... and on, for the next
        move    a,y1                    ; the tank's input, held in y1 through
                                        ; the gate and the first diffuser
        move    r5,y:(r3)+

; ---- the gate's envelope -------------------------------------------------
        move    x:(r7+$30),a            ; GCNT
        move    y:(r3),r5               ; diffuser 0's read pointer
        sub     #$1,a                   ; GCNT - 1  (sets N)
        move    #0,x0
        tmi     x0,a                    ; floored at 0
        tfr     y1,b
        abs     b               a,x1    ; |input| ; counted-down candidate
; B. retrigger: if |input| >= threshold, GCNT := GHOLD (else the countdown).
;    A `move` does not touch the condition codes.
        move    x:(r7+$29),a            ; GHOLD
        cmp     #>$008000,b             ; threshold ~0.004 (-48 dBFS)
        tmi     x1,a                    ; NOT triggered -> counted-down
; C. target = FULL if GCNT > 0 else 0:
        move    x:(r7+$27),b            ; GLVL
        move    a,x:(r7+$30)            ; GCNT
        tst     a                       ; Z = (GCNT == 0)
        move    #>$7fffff,a             ; FULL
        teq     x0,a                    ; GCNT == 0 -> target 0
; D. one-pole smooth toward target -- the slam ramp:
        sub     b,a                     ; delta = target - GLVL  (N=1 if closing)
        move    #>$002500,x1            ; RELEASE coeff ~20 ms
        move    a,x0                    ; delta
        move    #$02,a                  ; ATTACK coeff ~1.4 ms -- fast, keeps the
        tmi     x1,a                    ; bloom's punch; delta<0 (closing) ->
                                        ; ease with release
        nop
        move    a,y0
        mac     y0,x0,b                 ; GLVL += coeff*(target - GLVL)

; ---- four input diffusers, then two bloom allpasses ----------------------
; Each is v = in + g*d, out = d - g*v, v written at the shared phase. A
; value crossing a register limits exactly as a store does. x0 is the next
; delayed word, y0 = g; r3 walks the read pointers, r6 the writes, one
; buffer (n6 = $800) apart.
        tfr     y1,a            y:(r5)+,x0
        move    b,x:(r7+$27)            ; GLVL
        move    x:(r7+$25),y0           ; g, from DIFFUSION
        mac     y0,x0,a         r5,y:(r3)+      ; diffuser 0
        tfr     x0,b            y:(r3),r5
        move    a,x1
        mac     -x1,y0,b        x1,y:(r6)+n6
        nop
        move    y:(r5)+,x0
        move    b,a
        mac     y0,x0,a         r5,y:(r3)+      ; diffuser 1
        tfr     x0,b            y:(r3),r5
        move    a,x1
        mac     -x1,y0,b        x1,y:(r6)+n6
        nop
        move    y:(r5)+,x0
        move    b,a
        mac     y0,x0,a         r5,y:(r3)+      ; diffuser 2
        tfr     x0,b            y:(r3),r5
        move    a,x1
        mac     -x1,y0,b        x1,y:(r6)+n6
        nop
        move    y:(r5)+,x0
        move    b,a
        mac     y0,x0,a         r5,y:(r3)+      ; diffuser 3
        tfr     x0,b            y:(r3),r5
        move    a,x1
        mac     -x1,y0,b        x1,y:(r6)+n6
        move    (r6)+n6                 ; past the in-loop APs' 2048 words
        move    y:(r5)+,x0
        move    b,y1                    ; the diffused chain
        move    x:(r7+$7b),y0           ; the blooms' g: 0.40 .. 0.86 with TIME
        tfr     y1,a
        mac     y0,x0,a         r5,y:(r3)+      ; bloom AP a
        tfr     x0,b            y:(r3),r5
        move    a,x1
        mac     -x1,y0,b        x1,y:(r6)+n6
        nop
        move    y:(r5)+,x0
        move    b,a
        mac     y0,x0,a         r5,y:(r3)+      ; bloom AP b
        tfr     x0,b
        move    a,x1
        mac     -x1,y0,b        x1,y:(r6)
; ---- TANK INPUT ATTENUATION: -12 dB of headroom -------------------------
        tfr     y1,a
        asr     #$2,a,a                 ; -12 dB
        move    b,y1                    ; the bloom component
        move    y1,x:(r7+$08)           ; -> the wet sums
        move    a,x:(r7+$15)            ; diffused input -> tank

; SHIMMER_BEGIN
; ---- SHIMMER: the bloom, pitch-shifted, back into the tank's input --------
; A 2048-word ring at shared+0x0800, written once per TWO samples (the write
; index is phase >> 1) and read by two heads, both stepped by SHFT's $2c in
; 11.12 words per sample: step/0.5 is the pitch ratio. The read phase is the
; YOUNGER head's, and the other is $41 words older (about half a ring; the
; lag search above sets it). The younger head's AGE, its distance behind the
; write index, drives the window: under 256 it fades in on a smoothstep as
; the older one fades out, past that it plays alone. When its age leaves
; 0..$41 the heads swap: the read phase moves by $41 and the sound does not.
; STATE: $0f phase mod 4096, $0a the one-pole, y:$0905 read phase, y:$0906
; HP state. $3a the ring, $3b/$3c/$3d this block's wobble (set above).
        move    x:(r7+$0f),a            ; phase, mod 4096. May be GARBAGE on
        add     #$1,a                   ; the first call: the mask cleans it
        and     #>$fff,a                ; (A1 only, hence the reload below)
        move    x:(r7+$3a),x0           ; the ring
        move    a1,x1
        tfr     x1,a
        asr     a                       ; the write index, 0..2047
        move    x1,x:(r7+$0f)
        move    a1,y0
        tfr     y0,a
        add     x0,a
        move    y:>$0906,b              ; HP state s
        move    a,r5                    ; the write address
; the input: a one-pole high-pass at ~280 Hz, then a one-pole low-pass at
; ~4.2 kHz: the anti-alias filter for the decimated write and the shimmer's
; own HF rolloff in one.
        tfr     y1,a                    ; the bloom component
        asr     #$2,a,a                 ; -12 dB: 4x hotter than the tank input
        sub     b,a                     ; x - s
        move    #$05,y1                 ; c ~0.039
        move    a,x0
        mac     x0,y1,b                 ; s' = s + c*(x - s)
        tfr     x0,a                    ; the HP output feeds the LP
        move    #>$399999,y1            ; c = 0.45
        move    b,y:>$0906
        move    x:(r7+$0a),b
        sub     b,a
        nop
        move    a,x0
        mac     x0,y1,b
        move    y:>$0905,a              ; read phase, 11.12
        move    b,y1
        move    y1,x:(r7+$0a)
        move    y1,y:(r5)

; ---- READ PHASE: the heads' own fractional phase, stepped by SHFT ---------
        move    x:(r7+$2c),x0           ; STEP
        add     x0,a
        and     #>$7fffff,a             ; wrap (2048 words)
        move    x:(r7+$0e),b            ; SHMR, glided
        move    a1,x1
        move    x1,y:>$0905
        tst     b                       ; at 0 the heads add nothing: the ring,
        beq     shidle                  ; its filters and phases still run
; position = read phase + the wobble (line 0's LFO offset, a quarter of it):
        tfr     x1,a
        and     #>$fff,a                ; the fraction field
        asl     #$b,a,a                 ; -> Q23
        move    x:(r7+$3b),x0
        add     x0,a                    ; the fraction sum, < 2
        move    x:(r7+$3c),b
        move    a1,x0                   ; raw: bit 23 is the carry
        and     #>$7fffff,a
        sub     x0,b
        asr     #$17,b,b                ; its whole words
        move    a1,y1                   ; frac, for both heads' lerped reads
        move    b1,x0
        tfr     x1,b
        asr     #$c,b,b                 ; the read phase's whole words
        add     x0,b
        move    x:(r7+$3d),x0
        add     x0,b
        and     #>$7ff,b
        tfr     y0,a                    ; the write index
        move    b1,x1                   ; pos0
        sub     x1,a
        and     #>$7ff,a                ; its age (the AND of the two's
        move    a1,x0                   ; complement low bits is the value mod
        tfr     x0,a                    ; 2048; A2-CLEAN for the compare)
        move    x:(r7+$41),x0           ; the heads' distance
        cmp     x0,a
        blt     shyng
; the swap. The age ran past the distance (SHFT -12: on to the head that much
; younger) or below 0, 2047 here (the others: back to the older one)
        tfr     x0,b
        cmp     #>$600,a
        blt     shswp
        neg     b
shswp:
        nop
        move    b,x0
        sub     x0,a
        and     #>$7ff,a
        move    a1,y0                   ; the new age
        tfr     x1,b
        add     x0,b
        and     #>$7ff,b
        move    b1,x1                   ; the new position
        tfr     x0,b
        asl     #$c,b,b
        move    y:>$0905,x0
        add     x0,b
        and     #>$7fffff,b
        move    b1,x0
        move    x0,y:>$0905
        tfr     y0,a
; the younger head's interpolated tap; a = its age
shyng:
        move    x:(r7+$3a),y0
        tfr     x1,b
        add     y0,b
        move    x:(r7+$42),n5           ; back to the older head
        move    b,r5
        nop
        nop
        move    y:(r5)+,x1              ; t0
        move    y:(r5)-,b               ; t1
        sub     x1,b
        move    (r5)+n5                 ; the older head
        move    b1,x0
        tfr     x1,b
        mac     x0,y1,b                 ; t0 + frac*(t1 - t0)
        cmp     #>$100,a
        bge     shsum                   ; it plays alone
; the crossfade: g = age/256, s = g^2 + 2*g^2*(1-g), out = s*young + (1-s)*old
        move    y:(r5)+,x1
        move    b1,y0                   ; the younger tap
        move    y:(r5),b
        sub     x1,b
        asl     #$f,a,a                 ; g
        move    b1,x0
        tfr     x1,b
        mac     x0,y1,b
        move    a,y1
        move    a,x0
        move    b1,x1                   ; the older tap
        mpy     x0,y1,a                 ; g^2
        move    #>$7fffff,b
        sub     y1,b                    ; 1 - g
        move    a,x0
        move    b,y1
        mpy     x0,y1,a
        asl     a                       ; 2*g^2*(1-g)
        add     x0,a                    ; s
        move    #>$7fffff,b
        move    a1,x0
        sub     x0,b                    ; 1 - s
        nop
        move    b,y1
        mpy     y0,x0,b
        mac     y1,x1,b
shsum:
; ---- back into the tank input -------------------------------------------
        move    x:(r7+$0e),x0           ; SHMR
        move    b1,x1
        mpy     x1,x0,a
        move    x:(r7+$15),x0
        add     x0,a
        nop
        move    a,x:(r7+$15)            ; tank input, with the octave folded in
shidle:
; SHIMMER_END
; ---- the tank's eight taps, damped and low-cut inside the feedback path --
; Per line: tap = d0 + f*(d1 - d0); damp += DAMP*(tap - damp);
; lo += LO*(damp - lo); out = damp - lo. y0 = DAMP and x1 = LO throughout.
; The write head stays >= 55 samples away even at the longest tap and the
; deepest modulation, so d1 is never overwritten.
        move    y:(r3),r2               ; line 0's read pointer
        lua     (r3-$27),r6             ; TB
        move    x:(r7+$1f),y0           ; DAMP
        move    x:(r7+$36),x1           ; LO
        lua     (r7+$16),r4             ; the line outputs l0..l7
        lua     (r7+$16),r5             ; ... for the wet sums
        move    y:(r2)+,b               ; line 0's d0
        do      #8,>tankend
        move    y:(r6),a                ; d1 = last sample's d0
        sub     b,a             b,y:(r6)+
        move    y:(r6)+,y1              ; the fraction
        move    a,x0
        mac     x0,y1,b         y:(r6)+,a       ; the tap ; damping state
        sub     a,b             r2,y:(r3)+
        move    y:(r3),r2               ; the next line's pointer
        move    b,x0
        mac     y0,x0,a         y:(r6)-,b       ; damped ; LO state
        nop
        sub     b,a             a,y1            ; y - lo ; y
        move    y1,y:(r6)+              ; damping state back
        move    a,x0
        mac     x1,x0,b         y1,a    ; lo += cl*(y - lo) ; y
        nop
        move    b,x0
        sub     x0,a            x0,y:(r6)+      ; the low cut ; LO state back
        move    y:(r2)+,b               ; the next line's d0
        move    a,x:(r4)+               ; this line's output
tankend:

; ---- wet output: eight lines summed per channel -------------------------
; L = l0 - l1 + l2 + l3/2 + l4 - l5 + l6 + bloom/8; R = l0 + l1 - l2 + l4 +
; l5 - l6 + l7/2 + bloom/8 (l3/l7, the driven lines, split L/R keep the
; image wide; the bloom at 0.5x). With c = l0 + l4 + bloom/8 and
; d = l1 - l2 + l5 - l6 that is c - d + l3/2 and c + d + l7/2: 56-bit sums,
; so the order is free.
        move    (r3)+                   ; past the spare: the line gains
        move    x:(r7+$08),b            ; the bloom, pre-filter
        asr     #$3,b,b
        move    x:(r5)+,x0              ; l0
        add     x0,b            x:(r5)+,a       ; l1
        move    x:(r5)+,x0              ; l2
        sub     x0,a            x:(r5)+,y1      ; l3 (driven)
        move    x:(r5)+,x0              ; l4
        add     x0,b            x:(r5)+,x0      ; l5
        add     x0,a            x:(r5)+,x0      ; l6
        sub     x0,a            x:(r5)+,x0      ; l7 (driven)
        add     b,a             #$40,y0         ; c + d
        asl     b
        sub     a,b                     ; c - d
        mac     y0,x0,a                 ; wet R
        mac     y1,y0,b                 ; wet L

; ---- WIDTH: mid/side, then the wet high-cut, WET, then onto the dry ------
; M = (L+R)/2, S = (L-R)/2, out = M +/- w*S. The width w is pinned at 0.75
; (the knob is SHFT; $2c carries its step). A value crossing a register
; limits exactly as a parked store would.
        move    a,x0                    ; R
        move    b,x1                    ; L
        tfr     x1,a
        add     x0,a            a,b
        sub     x0,b            #$60,y0         ; w = 0.75
        asr     a
        asr     b
        move    a,y1                    ; M
        move    b,x0
        mpy     y0,x0,a
        move    x:(r7+$2b),b            ; high-cut state, S channel
        move    a,x0                    ; w*S
        tfr     x0,a
        sub     b,a
        move    x:(r7+$04),y0           ; per-mode wet high-cut coefficient
        move    a,x0
        mac     y0,x0,b                 ; y += c*(x - y)
        tfr     y1,a
        move    b,x1                    ; w*S, high-cut
        move    x:(r7+$2a),b            ; state, M channel
        sub     b,a
        move    x1,x:(r7+$2b)
        move    a,x0
        mac     y0,x0,b
        move    x:(r7+$20),y0           ; wet gain (wgain/2)
        move    b,y1                    ; M, high-cut
        move    y1,x:(r7+$2a)

; ---- L = M + w*S, R = M - w*S, each * wgain * GLVL * WET * 2, + dry -----
; x0 carries L and x1 R through the gains, y0 the gain.
        tfr     y1,a
        add     x1,a
        tfr     y1,b
        sub     x1,b
        move    a,x0
        move    b,x1
        mpy     y0,x0,a                 ; * (wgain/2)
        mpy     x1,y0,b
        asl     a                       ; wet makeup: doubled in full precision
        asl     b
        move    x:(r7+$27),y0           ; GLVL (0..1), the gate
        move    a,x0
        move    b,x1
        move    x:(r7+$09),a            ; WET, ramped per sample: + this
        move    x:(r7+$7c),y1           ; block's step
        add     y1,a
        mpy     x1,y0,b                 ; R * gate
        move    a,y1
        mpy     y0,x0,a                 ; L * gate
        move    y1,x:(r7+$09)
        move    a,x0
        move    b,x1
        mpy     x0,y1,a                 ; wet * WET
        mpy     y1,x1,b
; ---- WET LIMITER: a feedback peak limiter on the wet at half scale
; (before the x2 makeup), stereo-linked. y = wet * g; while max(|yL|,
; |yR| of the previous sample) is over the ceiling (0.398 here = 0.797 =
; -2 dBFS after the x2) g steps down x0.9 per sample; while it is under
; the lower threshold (0.31 = -4 dBFS after the x2) g climbs
; back linearly, 2^-16 per sample (0.9 -> 1.0 in ~150 ms; the store's own
; limiter clamps it at 1.0); between the two g holds, so a signal sitting
; at the ceiling is not modulated sample by sample (the first cut, with
; no hold, chattered: -54 dBFS of it on a steady 0.3 FS tone, the
; knob-click gate's floor is -70). Three candidates are computed first, the
; compares last, and two tmi pick (no div/rep: neither has a stock site).
; Slots: $11 g (persistent, warm-up sets it), $13 |yR| for the next
; sample's detector.
        move    x:(r7+$11),y0           ; g, the hold candidate
        move    a,x0                    ; wet L, half scale
        move    b,x1                    ; wet R
        mpy     y0,x0,a                 ; yL = wet * g
        lua     (r7+$16),r4             ; the Hadamard's inputs, below
        move    a,y1                    ; yL
        tfr     y1,a
        asl     a                       ; x2: WET 127 = +6 dB (the stores
                                        ; below limit)
; AUX_BEGIN
        move    x:(r0),x0               ; dry L, still in place
        add     x0,a                    ; + dry at unity
        move    #$73,x0                 ; 0.9, the limiter's attack
        move    a,x:(r0)+               ; L in place -- dry + wet; r0 on to R
; AUX         move    n0,r2
; AUX         move    #$73,x0
; AUX         nop
; AUX         nop
; AUX         move    a,y:(r2)+
; AUX ; HOSTED_BEGIN
; AUX         move    (r0)+
; AUX ; HOSTED_END
; AUX_END
        mpy     y0,x0,b                 ; g * 0.9 (a gentler 0.953 flagged
                                        ; SHMR on the knob-click gate as well)
        tfr     y0,a
        add     #>$000080,a             ; g + 2^-16, the release
        nop
        move    a,x0
        tfr     y1,a
        abs     a                       ; |yL|
        move    x:(r7+$13),y1           ; |yR|, the previous sample's
        cmp     y1,a                    ; N: |yL| < |yR|
        tmi     y1,a                    ; a = max(|yL|, |yR|)
        cmp     #>$330000,a             ; - the ceiling
        tmi     y0,b                    ; under it -> hold (over: attack)
        cmp     #>$280000,a             ; - the lower threshold
        tmi     x0,b                    ; under it -> release
        lua     (r3+$10),r5             ; TB+$40, for the Hadamard
        move    b,y0                    ; g' (limited to 1.0 by the move)
        move    y0,x:(r7+$11)
; ---- WET LIMITER, R: the same g; |yR| feeds the next sample's detector
        mpy     x1,y0,a                 ; yR
        nop
        move    a,x0
        asl     a                       ; x2, as on L
        tfr     x0,b
        abs     b
; AUX_BEGIN
        move    x:(r0),x0               ; dry R, still in place
        add     x0,a                    ; + dry at unity
        nop
        move    a,x:(r0)+               ; R in place -- dry + wet; r0 on to
                                        ; the next frame
; AUX         move    a,y:(r2)+
; AUX         move    r2,n0
; AUX ; HOSTED_BEGIN
; AUX         move    (r0)+
; AUX ; HOSTED_END
; AUX_END
        move    b,x:(r7+$13)            ; |yR|

; ---- 8x8 Fast Walsh-Hadamard Transform -----------------------------------
; Four lines at a time: stages 1 and 2 in registers (a value crossing a
; register limits, stage by stage), the results into TB+$40 on every other
; word, so stage 3's pairs (k, k+4) come out side by side.
        move    #2,n5
        move    x:(r4)+,a               ; l0
        move    x:(r4)+,x0              ; l1
        add     x0,a            a,b     ; u0
        sub     x0,b            x:(r4)+,y0      ; u1 ; l2
        move    a,x1
        tfr     y0,a            b,y1
        move    x:(r4)+,x0              ; l3
        add     x0,a            a,b     ; u2
        sub     x0,b                    ; u3
        move    a,x0
        tfr     x1,a            b,y0
        add     x0,a                    ; v0 = u0 + u2
        tfr     y1,b
        add     y0,b            a,y:(r5)+n5     ; v1 = u1 + u3
        tfr     x1,a
        sub     x0,a            b,y:(r5)+n5     ; v2 = u0 - u2
        tfr     y1,b
        sub     y0,b            a,y:(r5)+n5     ; v3 = u1 - u3
        nop
        move    b,y:(r5)+n5
        lua     (r3+$11),r5             ; the odd words
        move    x:(r4)+,a               ; l4
        move    x:(r4)+,x0              ; l5
        add     x0,a            a,b     ; u4
        sub     x0,b            x:(r4)+,y0      ; u5 ; l6
        move    a,x1
        tfr     y0,a            b,y1
        move    x:(r4)+,x0              ; l7
        add     x0,a            a,b     ; u6
        sub     x0,b                    ; u7
        move    a,x0
        tfr     x1,a            b,y0
        add     x0,a                    ; v4 = u4 + u6
        tfr     y1,b
        add     y0,b            a,y:(r5)+n5     ; v5 = u5 + u7
        tfr     x1,a
        sub     x0,a            b,y:(r5)+n5     ; v6 = u4 - u6
        tfr     y1,b
        sub     y0,b            a,y:(r5)+n5     ; v7 = u5 - u7
        nop
        move    b,y:(r5)+n5

; ---- stage 3, feedback and write-back ------------------------------------
; w[k] = v[k] + v[k+4], w[k+4] = v[k] - v[k+4], each times its line's gain
; into the line at its write pointer. The tank input goes into lines 3 and 7
; only, the shortest, with opposite signs. Lines 0 and 1 are written raw
; here: their in-loop allpasses below take them from there.
        lua     (r3+$10),r5
        move    r1,a
        add     #>$4000,a
        move    r1,r6                   ; line 0's write pointer
        move    n4,n6                   ; $1000, line to line
        move    a,r4                    ; line 4's
        move    y:(r5)+,a
        move    y:(r5)+,x0
        add     x0,a            a,b
        sub     x0,b            y:(r3)+,y0      ; line 0
        move    a,x0
        mpy     y0,x0,a         y:(r3)+,y1
        move    b,x1
        mpy     y1,x1,b         a,y:(r6)+n6     ; line 4
        move    y:(r5)+,a
        move    r6,r2                   ; line 1's pointer, for its allpass
        move    b,y:(r4)+n4
        move    y:(r5)+,x0
        add     x0,a            a,b
        sub     x0,b            y:(r3)+,y0      ; line 1
        move    a,x0
        mpy     y0,x0,a         y:(r3)+,y1
        move    b,x1
        mpy     y1,x1,b         a,y:(r6)+n6     ; line 5
        move    y:(r5)+,a
        nop
        move    b,y:(r4)+n4
        move    y:(r5)+,x0
        add     x0,a            a,b
        sub     x0,b            y:(r3)+,y0      ; line 2
        move    a,x0
        mpy     y0,x0,a         y:(r3)+,y1
        move    b,x1
        mpy     y1,x1,b         a,y:(r6)+n6     ; line 6
        move    y:(r5)+,a
        nop
        move    b,y:(r4)+n4
        move    y:(r5)+,x0
        add     x0,a            a,b
        sub     x0,b            y:(r3)+,y0      ; line 3
        move    a,x0
        mpy     y0,x0,a         y:(r3)+,y1
        move    b,x1
        mpy     y1,x1,b                 ; line 7
        move    x:(r7+$15),x0           ; the tank input
        move    #$7f,y0
        mac     y0,x0,a
        mac     -y0,x0,b
        move    r3,r5                   ; TB+$38, the allpasses' words
        move    a,y:(r6)
        move    b,y:(r4)

; ---- the in-loop allpasses, lines 0 and 1 --------------------------------
; They diffuse the feedback before storage: d = the interpolated tap,
; v = x + g*d, out = d - g*v; the line word is x, then out.
        move    y:(r5),r3               ; their write pointer, modulo 512
        move    r5,r4
        move    x:(r7+$25),y0           ; g, held across both
        move    r3,r5
        move    (r3)+
        move    y:(r1),x1               ; x, line 0
        move    r3,y:(r4)+
        move    y:(r4),r3               ; A's read pointer
        move    #>$200,n5               ; B's buffer
        move    #>$800,n6               ; the diffusers' step, put back
        move    y:(r3)+,b               ; d0
        move    r3,y:(r4)+
        move    y:(r4)+,y1              ; the fraction
        move    y:(r4),a                ; d1 = last sample's d0
        sub     b,a             b,y:(r4)+
        move    y:(r4),r3               ; B's read pointer
        move    a,x0
        mac     x0,y1,b                 ; the interpolated tap
        tfr     x1,a
        move    b,x0
        mac     y0,x0,a         y:(r2),x1       ; x, line 1
        tfr     x0,b
        move    a,y1                    ; v
        mac     -y1,y0,b        y1,y:(r5)+n5
        nop
        move    b,y:(r1)+               ; line 0, and on to the next sample
        move    y:(r3)+,b
        move    r3,y:(r4)+
        move    y:(r4)+,y1
        move    y:(r4),a
        sub     b,a             b,y:(r4)+
        nop
        move    a,x0
        mac     x0,y1,b
        tfr     x1,a
        move    b,x0
        mac     y0,x0,a
        tfr     x0,b
        move    a,y1
        mac     -y1,y0,b        y1,y:(r5)
        nop
        move    b,y:(r2)                ; line 1
rvend:

noloop:

; ---- save the phase, restore the M registers ---------------------------
        move    r1,a
        and     #>$fff,a                ; 4096-word lines (increment 2), so
                                        ; the phase is 0..4095 -- which is what
                                        ; m1 = $fff wraps it to anyway
        move    a,x:(r7+$83)
dry:
        move    #>$ffffff,m0
        move    #>$ffffff,m1
        move    #>$ffffff,m2
        move    #>$ffffff,m3
        move    #>$ffffff,m4
        move    #>$ffffff,m5
        rts

; ---- stampgr: a clear-on-read liveness stamp with 3 blocks of grace -------
; In: b = the grace counter as stored (masked here: core-private and r7
; words start as boot garbage), r5 -> the stamp word (m5 is irrelevant for a
; plain access). Out: b = the new counter -- 3 if the stamp was set this
; block, else the old one minus 1 floored at 0; the stamp is cleared. Used
; for the delay's chain-liveness stamp (and for RETV, the T8 return's,
; until 20 Sep 2026). Clobbers a and x0. Every select is a
; Tcc off the ONE flag-setting op above it, moves between.
stampgr:
        and     #>$3,b                  ; boot garbage masked ...
        move    b1,x0
        move    x0,b                    ; ... and B2 clean again (a logical op
                                        ; leaves it stale; AGENTS.md)
        move    #>$1,x0
        sub     x0,b
        move    #0,x0
        tmi     x0,b                    ; floored at 0
        move    y:(r5),a                ; the stamp
        move    x0,y:(r5)               ; clear-on-read (x0 is still 0)
        move    #>$3,x0
        tst     a
        tne     x0,b                    ; stamped this block: 3 blocks of grace
        rts
