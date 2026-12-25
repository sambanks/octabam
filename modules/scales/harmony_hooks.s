| SCALES' HARM -- the hand-written part of the unit: the trig's detour and
| SCALES' and STORE's register calls. generate.py appends this to the
| compiled harmony.c.
        .text
        .globl  hm_seq, hm_scale_ui, hm_scale_play

| Stock's MIDI trig at 0x4009fa2a: d7 the track, a5 its step lane less 544,
| fp-24 its live record, fp-4 .. fp-1 the four notes stock built from NOTE
| and NOT2-4, about to go to the arpeggiator. HARM rewrites the four; then
| the displaced `move.l %fp,%d2; subq.l #4,%d2; move.l %d2,-(%sp)`.
hm_seq:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        pea     -4(%fp)
        move.l  -24(%fp),-(%sp)
        pea     544(%a5)
        move.l  %d7,-(%sp)
        jsr     hm_fill
        lea     16(%sp),%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        move.l  %fp,%d2
        subq.l  #4,%d2
        move.l  %d2,-(%sp)
        jmp     0x4009fa30

| int32_t hm_scale_ui(unsigned t): track t's scale in the Part the pages
| edit, mask << 4 | tonic; -1 for KEY OFF.
hm_scale_ui:
        move.l  4(%sp),%d0
        jsr     sc_track                | d0 = ID << 4 | tonic, -1 for OFF
        bra.s   1f

| int32_t hm_scale_play(unsigned t): the same in the Part the MIDI engine plays.
hm_scale_play:
        move.l  4(%sp),%d0
        jsr     store_part_midi_context | d0 = bank * 4 + Part
        move.l  %d0,%d1
        move.l  4(%sp),%d0
        jsr     sc_track_ctx
1:      tst.l   %d0
        bmi.s   9f
        move.l  %d0,-(%sp)
        lsr.l   #4,%d0
        jsr     sc_mask                 | d0 = the ID's mask, 0 for no such ID
        move.l  (%sp)+,%d1
        tst.l   %d0
        beq.s   8f
        lsl.l   #4,%d0
        andi.l  #15,%d1
        or.l    %d1,%d0
9:      rts
8:      moveq   #-1,%d0
        rts
