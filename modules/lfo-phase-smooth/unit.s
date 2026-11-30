| LFO PHASE SMOOTH -- a phase offset and a smoothing for each LFO of the
| audio and the MIDI tracks: the engines' side.
|
| Two hooks in each LFO engine, each reading one byte per LFO from a table
| of this unit. A byte of 0 runs stock's displaced instructions. The
| engine's LFO number, 3 x track + LFO, indexes the tables.
|
| PHS, at the waveform handler's call: the handler is shown the LFO's phase
| moved on by PHS / 128 of a cycle, and the engine's own phase is put back
| after the call, so the LFO's rate and its TRIG mode run as stock. A trig
| sets the engine's phase to 0, which makes PHS the phase an LFO starts
| from; two LFOs at one rate stay PHS apart.
|
| SMT, where the engine reads the LFO's value to scale it by DEP: the value
| read is a held one that moves towards the LFO's by 2^-(n / 8) of what is
| left each pass, so the time it takes doubles every 8 steps of n. The audio
| engine passes 2,756 times a second and n is SMT: about a pass at 1, 21 s
| at 127. The MIDI engine passes 96 times a quarter note; page.c gives it an
| n that takes the same time at the tempo played (lp_msmooth).

        .text
        .global lp_call, lp_value, lp_phase, lp_smooth, lp_held
        .global lp_mcall, lp_mvalue, lp_mphase, lp_msmooth, lp_mheld

        .equ    CYCLE, 0x800000         | the phase's cycle

| \v, the LFO's value, becomes the held value at (\held) moved towards it by
| 2^-(\n / 8) of what is left, and is stored there. \n (1..127) and \t are
| spent.
        .macro  SMOOTH v, n, t, held
        sub.l   (\held),\v
        asr.l   #1,\v                   | half of what is left: 25 bits to 24
        move.l  \n,\t
        lsr.l   #3,\t
        addq.l  #6,\t                   | the shift: 6 + whole doublings
        andi.l  #7,\n
        lsl.l   #3,\n
        neg.l   \n
        addi.l  #128,\n                 | 128 down to 72 across a doubling
        muls.l  \n,\v
        ble.s   9f
        moveq   #1,\n                   | a rise rounds up, as a fall rounds
        lsl.l   \t,\n                   | down: both arrive, to a unit
        subq.l  #1,\n
        add.l   \n,\v
9:      asr.l   \t,\v                   | what is left x 2^-(n / 8)
        add.l   (\held),\v
        move.l  \v,(\held)
        .endm

| ---- the audio engine, inline in the frame builder ----

| The handler's call (0x4000d01e), displaced: `moveal %a3,%a0`, `andl
| %d3,%d0` (d0 becomes the restart flag), `jsr (a1)`. a3 = the LFO's state
| record with the phase first, fp = the TRIG mode's control record, (sp) =
| the step the phase took this pass, 4(sp) = the LFO. d4 and d6 are free
| here and a handler keeps d4.
lp_call:
        move.l  4(%sp),%d6
        lea     (lp_phase).l,%a0
        mvz.b   (%a0,%d6.l),%d6         | this LFO's PHS
        movea.l %a3,%a0
        bne.s   1f
        and.l   %d3,%d0                 | PHS 0: stock
        jsr     (%a1)
        jmp     (0x4000d024).l
1:      move.l  (%a3),%d4               | the engine's phase, put back below
        lsl.l   #8,%d6
        lsl.l   #8,%d6                  | PHS in phase units, 128 to the cycle
        add.l   %d4,%d6
        andi.l  #CYCLE-1,%d6
        move.l  %d6,(%a3)               | what the handler sees
        | The restart flag, as stock makes it but for the moved phase: set
        | on the pass it comes round (it is below the step it just took) or
        | a trig restarts the LFO (the record's byte 14), and masked by byte
        | 15, which is 0 in the modes that stop.
        cmp.l   (%sp),%d6
        scs     %d0
        extb.l  %d0
        mvz.b   14(%fp),%d6
        or.l    %d6,%d0
        mvz.b   15(%fp),%d6
        and.l   %d6,%d0
        jsr     (%a1)
        move.l  %d4,(%a3)
        jmp     (0x4000d024).l

| The engine's read of the LFO's value (0x4000d054), displaced: `movel
| %a3@(8),%d1` and `addl %d4,%d0` (d0 = DEP, kept for stock). d1 leaves as
| the value stock multiplies by DEP. d3, d6 and a0 are free here. With SMT
| 0 the held value is page.c's to keep at the LFO's.
lp_value:
        move.l  8(%a3),%d1
        add.l   %d4,%d0
        move.l  4(%sp),%d3
        lea     (lp_smooth).l,%a0
        mvz.b   (%a0,%d3.l),%d6         | this LFO's SMT
        beq.s   2f                      | SMT 0: stock
        lea     (lp_held).l,%a0
        lea     (%a0,%d3.l*4),%a0       | this LFO's held value
        SMOOTH  %d1, %d6, %d3, %a0
2:      jmp     (0x4000d05a).l

| ---- the MIDI engine, 0x40003df8 ----

| The handler's call (0x40003f5a), displaced: `moveal %sp@(68),%a0` (the
| LFO's state record, a2 as well) and `jsr (a1)`. d0 = the restart flag: 1
| when the phase came round this pass, the Part's trig bits when a trig
| restarted the LFO. (sp) = the step, 4(sp) = the LFO, d4 = the TRIG mode.
| d1 and d2 are free here, and a handler keeps d2.
lp_mcall:
        move.l  4(%sp),%d1
        lea     (lp_mphase).l,%a0
        mvz.b   (%a0,%d1.l),%d1         | this LFO's PHS
        movea.l 68(%sp),%a0
        tst.l   %d1
        bne.s   1f
        jsr     (%a1)                   | PHS 0: stock
        jmp     (0x40003f60).l
1:      move.l  (%a0),%d2               | the engine's phase, put back below
        lsl.l   #8,%d1
        lsl.l   #8,%d1
        add.l   %d2,%d1
        andi.l  #CYCLE-1,%d1
        move.l  %d1,(%a0)               | what the handler sees
        | The restart flag for the moved phase: a trig's bits stay; bit 0 is
        | set on the pass the moved phase comes round, in the modes whose
        | phase comes round (FREE, TRIG, HOLD and SYNC TRIG: 0, 1, 2, 5).
        andi.l  #-2,%d0
        cmp.l   (%sp),%d1
        bcc.s   2f
        moveq   #0x27,%d1
        btst    %d4,%d1
        beq.s   2f
        addq.l  #1,%d0
2:      jsr     (%a1)
        move.l  %d2,(%a2)
        jmp     (0x40003f60).l

| Where the engine's two reads of the LFO's value meet (0x40003fa6),
| displaced: `asrl #8,%d0` and `mulsl %d0,%d1` (d1 = DEP). d0 = the value;
| d5 + d7 = the LFO. d3 and a1 are free here; d2 is stock's and kept. With
| n at 0 the held value follows the LFO's, where a smoothing then starts.
lp_mvalue:
        move.l  %d2,-(%sp)
        move.l  %d5,%d3
        add.l   %d7,%d3
        lea     (lp_msmooth).l,%a1
        mvz.b   (%a1,%d3.l),%d2         | this LFO's n
        lea     (lp_mheld).l,%a1
        lea     (%a1,%d3.l*4),%a1       | this LFO's held value
        tst.l   %d2
        beq.s   1f
        SMOOTH  %d0, %d2, %d3, %a1
        bra.s   2f
1:      move.l  %d0,(%a1)
2:      move.l  (%sp)+,%d2
        asr.l   #8,%d0
        muls.l  %d0,%d1
        jmp     (0x40003fac).l

| One byte per LFO of PHS and of SMT, and the held values, for each engine.
| In .data: a DRAM unit's .bss is not cleared.
        .data
lp_phase:
        .fill   24, 1, 0
lp_smooth:
        .fill   24, 1, 0
lp_mphase:
        .fill   24, 1, 0
lp_msmooth:
        .fill   24, 1, 0
        .balign 4
lp_held:
        .fill   24, 4, 0
lp_mheld:
        .fill   24, 4, 0
