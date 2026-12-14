| MACHINE NOTES -- a note played on an audio track whose machine is OCTA-303, WAVE or CX OSC, without MIDI.
|
| Stock plays a MIDI note on an audio track (docs/firmware/MIDI.md, Appendix B section 2) by writing the
| track's lock block and its voice command; the frame path (0x4000b540) copies the block to the voice's locks
| and starts the voice, or releases it.  These entries make the same two writes, from no MIDI message, so a
| module (CHORDS FACTORY's trig mode, the audio arpeggiator) plays a machine track as a key would.
|
| Register calls: d0-d1 / a0-a1 scratch, the rest kept.
|
|   mn_kind  d0 track 0..7                -> d0 = MN_NONE, MN_303, MN_CX or MN_WAVE: the track's machine in the
|                                            Part the audio engine plays (STORE), 0 for any other machine or
|                                            one this remix does not carry (it plays as FLEX)
|   mn_on    d0 track, d1 semitones from  -> d0 = 1, the voice started at raw 64 + d1 on the next frame; 0 and
|            the machine's raw 64 (C3)       nothing written for a track mn_kind answers 0.  d1 is clamped to
|                                            the machine's TUNE / PTCH range.  On WAVE one note: CHRD is
|                                            locked to UNI
|   mn_off   d0 track                     -> d0 = 1, the voice released on the next frame; 0 as above
|   mn_slot  d0 track, d1 slot 0..15      -> d0 = 1, a WAVE track's voices started on CHORDS FACTORY's slot
|                                            (a CHRD lock of 32 + slot; WAVE built beside CHORDS FACTORY);
|                                            0 and nothing written on any other track
|
| WAVE and CX OSC run the AMP envelope themselves and keep a note for its AMP HOLD whatever the voice command
| says, so mn_off also sets the track's bit in mn_rel (a byte, bit t = track t), which those machines, built
| beside this module (HAVE_MN), test and clear once a frame and release on.  mn_on clears the bit: a note
| started after a release request is not released by it.
|
| The same three as C routines (arguments on the stack, int each): mn_kind_c(track), mn_on_c(track, semitones),
| mn_off_c(track), mn_slot_c(track, slot).
|
| One command a track a frame: a second mn_on before the frame takes the first replaces it (its pitch too).
| The block is written before the command, so a frame between them starts nothing.

        .text
        .include "remix.inc"

        .set    VCMD,   0x46c80354      | per-track voice command, a long: 0x1d start, 0x40 release (MIDI.md B.2)
        .set    LOCKS,  0x46c7dfda      | per-track lock block, 32 bytes: byte 0 the pitch, -1 = no lock
        .set    GATE,   0x46c7fb08      | per-track gate mask, a byte: bit t set at a start, cleared at a release
        .set    CMD_ON, 0x1d
        .set    CMD_OFF, 0x40
        .set    MACH,   0x22            | Part + track: the machine byte (FLEX 1)
        .set    SIG,    0x3c            | Part + 30 * track: the signature, two capitals and a version
        .set    FLEX,   1

        .set    MN_NONE, 0
        .set    MN_303, 1
        .set    MN_CX,  2
        .set    MN_WAVE, 3

        .globl  mn_kind, mn_on, mn_off, mn_slot, mn_kind_c, mn_on_c, mn_off_c, mn_slot_c, mn_rel

| ---- mn_kind: d0 track -> d0 = the kind.  Clobbers d1, a0, a1.
mn_kind:
        lea     -16(%sp),%sp
        movem.l %d2-%d4/%a2,(%sp)
        moveq   #7,%d1
        cmp.l   %d1,%d0
        bhi.w   .Lk_no
        move.l  %d0,%d2                 | the track
        jsr     store_part_audio_context
        move.l  %d0,%d3                 | the context
        bmi.w   .Lk_no
        moveq   #MACH,%d0
        add.l   %d2,%d0
        move.l  %d3,%d1
        jsr     store_part_read
        moveq   #FLEX,%d1
        cmp.l   %d1,%d0
        bne.w   .Lk_no
        moveq   #30,%d4                 | the signature's three bytes into d4: c0 << 16 | c1 << 8 | version
        muls.l  %d2,%d4
        add.l   #SIG,%d4
        movea.l %d4,%a2                 | (the offset, kept across the reads)
        moveq   #0,%d4
        moveq   #2,%d2                  | (the track is no longer needed: a count)
1:      move.l  %a2,%d0
        move.l  %d3,%d1
        jsr     store_part_read
        tst.l   %d0
        bmi.s   .Lk_no
        lsl.l   #8,%d4
        or.l    %d0,%d4
        addq.l  #1,%a2
        subq.l  #1,%d2
        bpl.s   1b
        lea     mn_sigs,%a0
2:      move.l  (%a0)+,%d0              | signature * 256 + kind, 0 at the end
        beq.s   .Lk_no
        move.l  %d0,%d1
        lsr.l   #8,%d1
        cmp.l   %d4,%d1
        bne.s   2b
        andi.l  #0xff,%d0
        bra.s   .Lk_x
.Lk_no:
        moveq   #MN_NONE,%d0
.Lk_x:
        movem.l (%sp),%d2-%d4/%a2
        lea     16(%sp),%sp
        rts

| ---- mn_on: d0 track, d1 semitones from raw 64 -> d0 = 1 played, 0 not a machine track.  Clobbers d1, a0, a1.
mn_on:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  %d0,%d2                 | the track
        move.l  %d1,%d3                 | the semitones
        bsr.w   mn_kind
        tst.l   %d0
        beq.s   .Lon_x
        movea.l %d0,%a1                 | the kind, kept
        lea     mn_range,%a0            | the kind's raw bounds, two words a kind from MN_303
        subq.l  #1,%d0
        lea     (%a0,%d0.l*4),%a0
        moveq   #64,%d0
        add.l   %d3,%d0                 | raw
        move.w  (%a0),%d1               | the lowest
        ext.l   %d1
        cmp.l   %d1,%d0
        bge.s   1f
        move.l  %d1,%d0
1:      move.w  2(%a0),%d1              | the highest
        ext.l   %d1
        cmp.l   %d1,%d0
        ble.s   2f
        move.l  %d1,%d0
2:      moveq   #-1,%d3                 | no CHRD lock
        move.l  %a1,%d1
        subq.l  #MN_WAVE,%d1
        bne.s   4f
        moveq   #0,%d3                  | WAVE: CHRD UNI, one note (not the Part's chord shape)
4:      bsr.s   mn_go
        moveq   #1,%d0
.Lon_x:
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts

| ---- mn_go: d2 track, d0 the TUNE / PTCH lock (-1 none), d3 the CHRD lock (-1 none): the block, the gate,
| the release request cleared, the start command last.  Clobbers d0, d1, d3, a0.
mn_go:
        lea     LOCKS,%a0               | the block: byte 0 the pitch, byte 2 CHRD, every other lock none
        move.l  %d2,%d1
        lsl.l   #5,%d1
        adda.l  %d1,%a0
        move.b  %d0,(%a0)+
        moveq   #-1,%d1
        move.b  %d1,(%a0)+
        move.b  %d3,(%a0)+
        moveq   #28,%d3
3:      move.b  %d1,(%a0)+
        subq.l  #1,%d3
        bpl.s   3b
        moveq   #0,%d0                  | the gate bit
        move.b  GATE,%d0
        bset    %d2,%d0
        move.b  %d0,GATE
        lea     mn_rel,%a0              | no release pending for this note
        bclr    %d2,(%a0)
        lea     VCMD,%a0                | the command last
        moveq   #CMD_ON,%d1
        move.l  %d1,(%a0,%d2.l*4)
        rts

| ---- mn_slot: d0 track, d1 CHORDS FACTORY slot 0..15 -> d0 = 1, a WAVE track's voices started on the slot's
| chord (a CHRD lock of 32 + slot, TUNE the Part's); 0 and nothing written on any other track.
mn_slot:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  %d0,%d2
        moveq   #15,%d3
        and.l   %d1,%d3
        moveq   #32,%d0
        add.l   %d0,%d3                 | CHRD
        move.l  %d2,%d0
        bsr.w   mn_kind
        moveq   #MN_WAVE,%d1
        cmp.l   %d1,%d0
        bne.s   1f
        moveq   #-1,%d0
        bsr.s   mn_go
        moveq   #1,%d0
        bra.s   2f
1:      moveq   #0,%d0
2:      movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts

| ---- mn_off: d0 track -> d0 = 1 released, 0 not a machine track.  Clobbers d1, a0, a1.
mn_off:
        move.l  %d2,-(%sp)
        move.l  %d0,%d2
        bsr.w   mn_kind
        tst.l   %d0
        beq.s   1f
        moveq   #0,%d0
        move.b  GATE,%d0
        bclr    %d2,%d0
        move.b  %d0,GATE
        lea     mn_rel,%a0              | the release for the machines that keep their own envelope
        bset    %d2,(%a0)
        lea     VCMD,%a0
        moveq   #CMD_OFF,%d1
        move.l  %d1,(%a0,%d2.l*4)
        moveq   #1,%d0
1:      move.l  (%sp)+,%d2
        rts

| ---- the C entries
mn_kind_c:
        move.l  4(%sp),%d0
        bra.w   mn_kind
mn_on_c:
        move.l  4(%sp),%d0
        move.l  8(%sp),%d1
        bra.w   mn_on
mn_off_c:
        move.l  4(%sp),%d0
        bra.w   mn_off
mn_slot_c:
        move.l  4(%sp),%d0
        move.l  8(%sp),%d1
        bra.w   mn_slot

        .data
mn_rel:
        .byte   0
        .balign 4
| the machines this remix carries (remix.inc: MN_HAVE_303, MN_HAVE_CX, MN_HAVE_WAVE): signature * 256 + kind
mn_sigs:
        .if     MN_HAVE_303
        .long   (0x544201) * 256 + MN_303       | 'T' 'B' 1
        .endif
        .if     MN_HAVE_CX
        .long   (0x435801) * 256 + MN_CX        | 'C' 'X' 1
        .endif
        .if     MN_HAVE_WAVE
        .long   (0x575601) * 256 + MN_WAVE      | 'W' 'V' 1
        .endif
        .long   0
| raw bounds per kind: OCTA-303 and WAVE TUNE C1..C5 (40..88); CX OSC PTCH -64..+63 (0..127)
mn_range:
        .word   40, 88
        .word   0, 127
        .word   40, 88
