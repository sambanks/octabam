/* Native MIDI SETUP flags (offset 12): Follow bits 0..1, DEST bits 2..3,
 * audio-track target bits 4..7 (1..8 = T1..T8, valid only with CHAN OFF).
 * A target track keeps CHAN 0 in the Part, so stock firmware loads it as OFF.
 * UI addresses the selected Part; sequenced routing follows the native MIDI playback Part.
 * Runtime route bytes are only the applied cache. Invalid DEST falls back EXT.
 */
    .text
    .global lb_dest_get,lb_dest_at,lb_dest_set,lb_part_sync,lb_dest_write
    .global lb_target_at,lb_target_get,lb_target_set,lb_targets
lb_dest_get:
    move.l %d1,-(%sp)
    move.l %d0,-(%sp)
    jsr store_part_ui_context
    move.l %d0,%d1
    move.l (%sp)+,%d0
    bsr.w lb_dest_at
    move.l (%sp)+,%d1
    rts
lb_dest_at:
    move.l %d2,-(%sp)
    moveq #12,%d2
    jsr store_part_midi_read
    tst.l %d0
    bmi.s .dest_default
    andi.l #12,%d0
    cmpi.l #11,%d0
    bhi.s .dest_default
    lsr.l #2,%d0
    bra.s .dest_read_done
.dest_default:
    moveq #0,%d0
.dest_read_done:
    move.l (%sp)+,%d2
    rts
/* d0 track,d1 DEST -> accepted. Preserve all other registers. */
lb_dest_set:
    lea -24(%sp),%sp
    movem.l %d1-%d5/%a0,(%sp)
    move.l %d0,%d4
    move.l %d1,%d5
    cmpi.l #7,%d4
    bhi.s .dest_bad
    cmpi.l #2,%d5
    bhi.s .dest_bad
    jsr store_part_ui_context
    move.l %d0,%d1
    move.l %d4,%d0
    moveq #12,%d2
    jsr store_part_midi_read
    tst.l %d0
    bmi.s .dest_bad
    andi.l #0xf3,%d0
    lsl.l #2,%d5
    or.l %d5,%d0
    move.l %d0,%d3
    move.l %d4,%d0
    jsr store_part_midi_write
    tst.l %d0
    beq.s .dest_done
    bsr.w lb_part_sync
    moveq #1,%d0
    bra.s .dest_done
.dest_bad:
    moveq #0,%d0
.dest_done:
    movem.l (%sp),%d1-%d5/%a0
    lea 24(%sp),%sp
    rts
/* d0 track,d1 context -> d0 audio-track target 1..8, or 0. Preserve all
 * other registers. Bits 4..7 name a target only while the Part's CHAN is OFF. */
lb_target_at:
    lea -12(%sp),%sp
    movem.l %d1-%d2/%d4,(%sp)
    move.l %d0,%d4
    moveq #0,%d2
    jsr store_part_midi_read
    tst.l %d0
    bne.s .target_none
    move.l %d4,%d0
    moveq #12,%d2
    jsr store_part_midi_read
    tst.l %d0
    bmi.s .target_none
    lsr.l #4,%d0
    cmpi.l #8,%d0
    bls.s .target_done
.target_none:
    moveq #0,%d0
.target_done:
    movem.l (%sp),%d1-%d2/%d4
    lea 12(%sp),%sp
    rts
/* d0 track -> d0 target in the UI Part. */
lb_target_get:
    move.l %d1,-(%sp)
    move.l %d0,-(%sp)
    jsr store_part_ui_context
    move.l %d0,%d1
    move.l (%sp)+,%d0
    bsr.w lb_target_at
    move.l (%sp)+,%d1
    rts
/* d0 track,d1 target 0..8 in the UI Part -> accepted. Preserve all other registers. */
lb_target_set:
    lea -24(%sp),%sp
    movem.l %d1-%d5/%a0,(%sp)
    move.l %d0,%d4
    move.l %d1,%d5
    cmpi.l #7,%d4
    bhi.s .tset_bad
    cmpi.l #8,%d5
    bhi.s .tset_bad
    jsr store_part_ui_context
    move.l %d0,%d1
    move.l %d4,%d0
    moveq #12,%d2
    jsr store_part_midi_read
    tst.l %d0
    bmi.s .tset_bad
    andi.l #15,%d0
    lsl.l #4,%d5
    or.l %d5,%d0
    move.l %d0,%d3
    move.l %d4,%d0
    jsr store_part_midi_write
    tst.l %d0
    beq.s .tset_done
    moveq #1,%d0
    bra.s .tset_done
.tset_bad:
    moveq #0,%d0
.tset_done:
    movem.l (%sp),%d1-%d5/%a0
    lea 24(%sp),%sp
    rts
/* C ABI for port/debug tooling; same persistent path as the panel. */
lb_dest_write:
    move.l 4(%sp),%d0
    move.l 8(%sp),%d1
    bra.w lb_dest_set
/* Preserve caller registers. A context replacement releases the old identity
 * even when its destination happens to be unchanged. store_part_midi_read observes the
 * shared coherent Part snapshot while native copy/clear is in progress.
 */
lb_part_sync:
    lea -44(%sp),%sp
    movem.l %d0-%d7/%a0-%a2,(%sp)
    moveq #0,%d4
.part_track:
    move.l %d4,%d0
    bsr.w lb_play_context
    move.l %d0,%d5
    jsr store_part_epoch
    move.l %d0,%d6
    lea lb_contexts,%a1
    cmp.l (%a1,%d4.l*4),%d5
    bne.s .part_replaced
    lea lb_epochs,%a1
    cmp.l (%a1,%d4.l*4),%d6
    beq.s .part_route
.part_replaced:
    move.l %d4,-(%sp)
    jsr lb_flush
    addq.l #4,%sp
    lea lb_contexts,%a1
    move.l %d5,(%a1,%d4.l*4)
    lea lb_epochs,%a1
    move.l %d6,(%a1,%d4.l*4)
.part_route:
    /* A target change releases the old target's notes before it moves. */
    move.l %d4,%d0
    move.l %d5,%d1
    bsr.w lb_target_at
    move.l %d0,%d7
    lea lb_targets,%a1
    moveq #0,%d0
    move.b (%a1,%d4.l),%d0
    cmp.l %d0,%d7
    beq.s .part_live
    move.l %d4,-(%sp)
    jsr lb_flush
    addq.l #4,%sp
    lea lb_targets,%a1
    moveq #0,%d0
    move.b (%a1,%d4.l),%d0
    jsr lb_bend_clear          /* the old target's bend goes with it */
    move.b %d7,(%a1,%d4.l)
    tst.l %d7
    bne.s .part_live
    /* Target gone with CHAN still OFF: take the stand-in channel away. */
    move.l %d4,%d0
    move.l %d5,%d1
    moveq #0,%d2
    jsr store_part_midi_read
    tst.l %d0
    bne.s .part_dest
    bsr.w .part_live_cell
    clr.b (%a0)
    bra.s .part_dest
.part_live:
    tst.l %d7
    beq.s .part_dest
    /* Stock produces a track's notes only on a live channel: give a target
     * track its own number as a stand-in. MIDI ROUTING keeps it inside. */
    bsr.w .part_live_cell
    move.l %d4,%d0
    addq.l #1,%d0
    move.b %d0,(%a0)
    moveq #1,%d0
    bra.s .part_set
.part_dest:
    move.l %d4,%d0
    move.l %d5,%d1
    bsr.w lb_dest_at
.part_set:
    move.l %d0,-(%sp)
    move.l %d4,-(%sp)
    jsr lb_set_route
    addq.l #8,%sp
    addq.l #1,%d4
    cmpi.l #8,%d4
    bne.w .part_track
    movem.l (%sp),%d0-%d7/%a0-%a2
    lea 44(%sp),%sp
    rts
.part_live_cell: /* d4 track -> a0 its live channel byte */
    move.l %d4,%d0
    moveq #68,%d1
    mulu.l %d1,%d0
    lea 0x46c76de0,%a0
    adda.l %d0,%a0
    move.l %d5,%d1
    rts
/* d0 MIDI track -> native applied MIDI bank/Part, or -1.
 * Stock's MIDI step routine publishes these at 0x400a1ace/0x400a1ad4
 * when it applies the track's setup. Audio voice latches are independent;
 * the global setup-message Part can lag the first notes after STOP/PLAY.
 * Unlatched MIDI tracks use the same applied engine context that stock's
 * MIDI step routine reads at 0x400a1778. Preserve d1/a0; no new state.
 */
    .global lb_play_context
lb_play_context:
    jmp store_part_midi_context
    .balign 4
lb_contexts: .fill 8,4,-1
lb_targets: .space 8,0
lb_epochs: .fill 8,4,-1
