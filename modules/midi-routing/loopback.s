/* Per-track routing of complete MIDI channel messages.
 * lb_routes[8]: 0 EXT (default), 1 INT, 2 BOTH. Applied cache of native Part DEST settings.
 * Route before midi_send so INT reaches neither DIN nor USB's entry mirror.
 */
    .text
    .global lb_send, lb_receive, lb_capture, lb_next, lb_tick, lb_sync
    .global lb_routes, lb_set_route, lb_flush, lb_channels, lb_applied
    .global lb_head, lb_tail, lb_accepted, lb_delivered, lb_dropped, lb_highwater
    .global lb_owned, lb_internal_held, lb_ring, lb_current
    .global lb_owned_counts
    .global lb_wake, lb_wake_pending, lb_external_turn, lb_rx_internal, lb_rx_target
    .global lb_bend_st, lb_bend_w, lb_bend_any, lb_bend_frame, lb_bend_clear, lb_target_ccs
    .weak po_is_keyed
    .weak wc_routed
.set MIDI_Q, 0x46c7e974
.set POST, 0x40000c3c
.set RECEIVE, 0x40000d00
.set SEND, 0x40010bc8

/* A normal C-ABI sender reached only through selected stock call operands.
 * Preserve the producer's registers and original return PC. */
lb_send:
    lea %sp@(-40),%sp
    moveml %d0-%d6/%a0-%a2,%sp@
    movel %sp@(40),%d0
    movel %d7,%d1
    movel %sp@(44),%d2
    moveal %sp@(48),%a0
    bsr lb_capture
    tstl %d0
    beq.s .send_internal
    moveml %sp@,%d0-%d6/%a0-%a2
    lea %sp@(40),%sp
    jmp SEND
.send_internal:
    moveml %sp@,%d0-%d6/%a0-%a2
    lea %sp@(40),%sp
    rts

/* d0=source PC, d1=track, d2=len, a0=message. Returns d0 != 0 for external.
 * A track with an audio-track target (lb_targets, CHAN T1..T8) sends its
 * notes inside only, marked in ring byte 3 (0x80 | audio track); its other
 * messages and unowned releases go nowhere: its channel is only a stand-in.
 * Ownership byte: high nibble track+1, bit0 internal, bit1 external.
 * A nonzero high nibble with no destination is a cleanup/drop tombstone:
 * swallow the stock pool's eventual old release, without releasing twice.
 * At most 128 internal held pitches across all channels reserve 128 releases.
 */
lb_capture:
    lea %sp@(-12),%sp
    moveml %d7/%a3-%a4,%sp@
    moveq #2,%d4
    cmpil #3,%d2
    bne.w .capture_done
    mvzb %a0@,%d2
    movel %d2,%d3
    andil #0xf0,%d3
    cmpil #lb_routed,%d0
    beq.w .routed_source
    cmpil #0x80,%d3
    beq.w .release_source
    cmpil #0x90,%d3
    beq.s .note_source
    cmpil #0xb0,%d3
    bne.w .capture_done
    cmpil #0x4009fef2,%d0
    beq.s .new_event
    cmpil #0x4009ffbe,%d0
    bne.w .capture_done
    bra.s .new_event
.note_source:
    tstb %a0@(2)
    beq.w .release_source
    cmpil #0x4009fbb2,%d0
    beq.s .new_event
    cmpil #0x4009fcfa,%d0
    bne.w .capture_done
.routed_source:
    cmpil #0x80,%d3
    beq.w .routed_release
    cmpil #0x90,%d3
    bne.s .routed_control
    tstb %a0@(2)
    beq.w .routed_release
    bra.s .new_event
.routed_control:
    cmpil #0xa0,%d3
    bcs.w .capture_done
    cmpil #0xe0,%d3
    bhi.w .capture_done
.new_event:
    cmpil #7,%d1
    bhi.w .capture_done
    lea lb_targets,%a1
    tstb %a1@(0,%d1:l)
    beq.s .new_routed
    movel %d1,%d7
    addql #1,%d7
    lsll #4,%d7
    movel %d2,%d3
    andil #0xf0,%d3
    moveq #0,%d4
    cmpil #0x90,%d3
    beq.s .target_inside
    cmpil #0xe0,%d3
    beq.w .target_bend
    cmpil #0xb0,%d3
    bne.w .capture_done
    /* A CC reaches the target only when stock reads it per track. */
    mvzb %a0@(1),%d3
    cmpil #127,%d3
    bhi.w .capture_done
    movel %d3,%d0
    lsrl #3,%d0
    lea lb_target_ccs,%a1
    mvzb %a1@(0,%d0:l),%d0
    andil #7,%d3
    btst %d3,%d0
    beq.w .capture_done
.target_inside:
    moveq #1,%d4
    bra.w .admit
.new_routed:
    movel %d1,%d7
    addql #1,%d7
    lsll #4,%d7
    cmpil #lb_routed,%d0
    bne.s .cached_route
    cmpil #2,%d5
    bhi.s .cached_route
    movel %d5,%d0
    bra.s .route_selected
.cached_route:
    lea lb_routes,%a1
    mvzb %a1@(0,%d1:l),%d0
.route_selected:
    cmpil #1,%d0
    bne.s .not_int
    moveq #1,%d4
    bra.s .admit
.not_int:
    cmpil #2,%d0
    bne.s .admit
    moveq #3,%d4
    bra.s .admit
.routed_release:
    /* An unowned release from an INT track must not escape externally.
     * Owned releases below still use their original destination bits. */
    movel %d5,%d0
    cmpil #2,%d0
    bls.s .release_route
    cmpil #7,%d1
    bhi.w .capture_done
    lea lb_routes,%a1
    mvzb %a1@(0,%d1:l),%d0
.release_route:
    cmpil #1,%d0
    bne.s .release
    moveq #0,%d4
    bra.s .release
.release_source:
    cmpil #0x4009f370,%d0
    beq.s .release
    cmpil #0x4009f8c2,%d0
    beq.s .release
    cmpil #0x4009fc54,%d0
    beq.s .release
    cmpil #0x4009fcd8,%d0
    beq.s .release
    cmpil #0x400a0074,%d0
    beq.s .release
    cmpil #0x400a00e6,%d0
    bne.w .capture_done
.release:
    moveq #-1,%d7
    cmpil #7,%d1
    bhi.s .admit
    lea lb_targets,%a1
    tstb %a1@(0,%d1:l)
    beq.s .admit
    moveq #0,%d4               /* a target track's unowned release stays inside */
.admit:
    subal %a3,%a3              /* ring byte 3: no target */
    mvzb %a0@(1),%d3
    cmpil #127,%d3
    bhi.w .capture_done
    mvzb %a0@(2),%d1
    cmpil #127,%d1
    bhi.w .capture_done
    movel %d2,%d0
    andil #15,%d0
    lsll #7,%d0
    addl %d0,%d3
    lea lb_owned,%a1
    adda.l %d3,%a1
    movew %sr,%d6
    movew #0x2700,%sr
    tstl %d7
    bmi.w .owned_release
    movel %d2,%d0
    andil #0xf0,%d0
    cmpil #0x90,%d0
    bne.s .cc
    mvzb %a1@,%d0
    andil #3,%d0
    bne.w .duplicate
    btst #0,%d4
    beq.s .save_note
    movel lb_internal_held,%d0
    cmpil #128,%d0
    bcc.s .drop_note
    movel lb_head,%d5
    subl lb_tail,%d5
    andil #255,%d5
    cmpil #127,%d5
    bcc.s .drop_note
    addql #1,lb_internal_held
.save_note:
    /* Count live destinations, including EXT, never drop tombstones.
     * d7 is (track+1)<<4; divide by eight for a word-table offset. */
    tstl %d4
    beq.s .save_owner
    movel %d7,%d0
    lsrl #3,%d0
    lea lb_owned_counts-2,%a4
    addal %d0,%a4
    mvzw %a4@,%d0
    addql #1,%d0
    movew %d0,%a4@
.save_owner:
    movel %d7,%d0
    orl %d4,%d0
    moveb %d0,%a1@
    bsr.w .target_mark
    btst #0,%d4
    bne.w .append
    bra.w .unlock
.drop_note:
    bclr #0,%d4                 /* BOTH still sends externally */
    addql #1,lb_dropped
    bra.s .save_note
.cc:
    btst #0,%d4
    beq.w .unlock
    bsr.w .target_mark
    movel lb_head,%d5
    subl lb_tail,%d5
    andil #255,%d5
    cmpil #127,%d5
    bcs.s .append
    addql #1,lb_dropped
    bra.w .unlock
.duplicate:
    /* Stock coalesces same-channel/pitch sources before this point. Avoid
     * a second receiver held-count if a duplicate nevertheless reaches us. */
    andil #2,%d4
    bra.w .unlock
.owned_release:
    mvzb %a1@,%d0
    beq.w .unlock              /* unowned release keeps stock external path */
    movel %d0,%d4
    andil #3,%d4
    clrb %a1@
    movel %d0,%d7
    andil #0xf0,%d7
    bsr.w .target_mark         /* the owner's target, before any change flushes */
    movel %d7,%d0
    tstl %d4
    beq.w .unlock              /* late/drop tombstone has no live count */
    lsrl #3,%d0               /* original owner, not the releasing track */
    lea lb_owned_counts-2,%a4
    addal %d0,%a4
    mvzw %a4@,%d0
    subql #1,%d0
    movew %d0,%a4@
    btst #0,%d4
    beq.w .unlock
    subql #1,lb_internal_held
    movel lb_head,%d5
    subl lb_tail,%d5
    andil #255,%d5
.append:
    movel lb_head,%d0
    lea lb_ring,%a2
    lea %a2@(0,%d0:l:4),%a2
    moveb %d2,%a2@
    mvzb %a0@(1),%d3
    movel %d0,%sp@-
    movel %a3,%d0
    beq.s .append_note
    movel %d2,%d0
    andil #0xe0,%d0
    cmpil #0x80,%d0            /* notes and releases only */
    bne.s .append_note
    bsr.w .target_fold
.append_note:
    movel %a3,%d0
    moveb %d0,%a2@(3)
    movel %sp@+,%d0
    moveb %d3,%a2@(1)
    moveb %d1,%a2@(2)
    addql #1,%d0
    andil #255,%d0
    movel %d0,lb_head
    addql #1,lb_accepted
    addql #1,%d5
    cmpl lb_highwater,%d5
    bls.s .notify
    movel %d5,lb_highwater
.notify:
    tstb lb_wake_pending
    bne.s .unlock
    movel MIDI_Q+4,%d0
    cmpl MIDI_Q+16,%d0
    bhi.s .unlock
    moveq #1,%d0
    moveb %d0,lb_wake_pending
    pea lb_wake
    pea MIDI_Q
    jsr POST
    addql #8,%sp
.unlock:
    movew %d6,%sr
.capture_done:
    movel %d4,%d0
    andil #2,%d0
    moveml %sp@,%d7/%a3-%a4
    lea %sp@(12),%sp
    rts

/* A target track's pitch bend never enters the ring: stock's PB handler
 * serves MIDI tracks only. It becomes the target's bend (lb_bend_in), and
 * the frame adds it to the track's pitch (lb_bend_frame). d4 = 0. */
.target_bend:
    bsr.w lb_bend_in
    bra.w .capture_done

/* a0 = a PB message, d1 = its MIDI track (a target track) -> the target's
 * bend, +-2 semitones: lb_bend_st in Q8 semitones (-512..511) and lb_bend_w
 * in the PTCH word's units, 5 a semitone on a sample track and 1 on a
 * machine whose PTCH is semitones (po_is_keyed: CX OSC, WAVE, OCTA-303).
 * Clobbers d0, d2, d3, a1. */
lb_bend_in:
    lea lb_targets,%a1
    mvzb %a1@(0,%d1:l),%d2
    subql #1,%d2
    cmpil #7,%d2
    bhi.s .bend_x
    mvzb %a0@(2),%d0
    cmpil #127,%d0
    bhi.s .bend_x
    lsll #7,%d0
    mvzb %a0@(1),%d3
    cmpil #127,%d3
    bhi.s .bend_x
    addl %d3,%d0
    subil #8192,%d0
    asrl #4,%d0
    lea lb_bend_st,%a1
    movew %d0,%a1@(0,%d2:l:2)
    movel %d0,%d3
    beq.s .bend_word
    movel #po_is_keyed,%d0
    beq.s .bend_sample
    jsr po_is_keyed
    tstl %d0
    bne.s .bend_word
.bend_sample:
    movel %d3,%d0
    lsll #2,%d0
    addl %d0,%d3
.bend_word:
    lea lb_bend_w,%a1
    movew %d3,%a1@(0,%d2:l:2)
    bsr.s .bend_any
.bend_x:
    rts

/* lb_bend_any := nonzero while any track has a bend. Clobbers d0, a1. */
.bend_any:
    lea lb_bend_w,%a1
    movel %a1@+,%d0
    orl %a1@+,%d0
    orl %a1@+,%d0
    orl %a1@+,%d0
    sne %d0
    moveb %d0,lb_bend_any
    rts

/* lb_bend_clear(d0 = audio target 1..8, or 0): that track's bend goes, as
 * its MIDI track stops targeting it. Keeps every register. */
lb_bend_clear:
    lea %sp@(-8),%sp
    moveml %d0/%a1,%sp@
    subql #1,%d0
    cmpil #7,%d0
    bhi.s 1f
    lea lb_bend_st,%a1
    clrw %a1@(0,%d0:l:2)
    lea lb_bend_w,%a1
    clrw %a1@(0,%d0:l:2)
    bsr.s .bend_any
1:  moveml %sp@,%d0/%a1
    lea %sp@(8),%sp
    rts

/* Detour 0x4000d0a0 (`lea 8(sp),sp; movel 132(sp),d0`), the frame builder
 * right after its LFO loop: every track's page record is final (scene
 * crossfade and LFOs applied) and a2 + 48 is track 1's. A bent track's PTCH
 * word (record +0) gets lb_bend_w, held to 0..0x7fff; the voice builders
 * read it after this. With no bend anywhere only the test runs. */
lb_bend_frame:
    lea %sp@(8),%sp
    tstb lb_bend_any
    bne.s 1f
    movel %sp@(132),%d0
    jmp 0x4000d0a8
1:  lea %sp@(-16),%sp
    moveml %d1-%d2/%a0-%a1,%sp@
    lea %a2@(48),%a0
    lea lb_bend_w,%a1
    moveq #8,%d2
2:  mvsw %a1@+,%d0
    beq.s 4f
    mvzw %a0@,%d1
    addl %d0,%d1
    bpl.s 3f
    moveq #0,%d1
3:  cmpil #0x7fff,%d1
    bls.s 5f
    movel #0x7fff,%d1
5:  movew %d1,%a0@
4:  lea %a0@(48),%a0
    subql #1,%d2
    bne.s 2b
    moveml %sp@,%d1-%d2/%a0-%a1
    lea %sp@(16),%sp
    movel %sp@(132),%d0
    jmp 0x4000d0a8

/* d7 = (owner track+1)<<4 -> a3 = 0x80 | the owner's audio target, or 0. */
.target_mark:
    movel %d7,%d0
    lsrl #4,%d0
    subql #1,%d0
    cmpil #7,%d0
    bhi.s .mark_none
    lea lb_targets,%a3
    mvzb %a3@(0,%d0:l),%d0
    beq.s .mark_none
    subql #1,%d0
    oril #0x80,%d0
    moveal %d0,%a3
    rts
.mark_none:
    subal %a3,%a3
    rts
/* d3 note, a3 marker -> d3 the note the target plays. A track that is not a
 * keyboard for MIDI notes (po_is_keyed: CX OSC, WAVE, OCTA-303) gets the note
 * folded by octaves into the chromatic keys 72..96, so no note reaches the
 * stock map's sample trigs and mutes. Preserves all but d0. */
.target_fold:
    movel #po_is_keyed,%d0
    beq.s .fold
    movel %d2,%sp@-
    movel %a3,%d2
    andil #7,%d2
    jsr po_is_keyed
    movel %sp@+,%d2
    tstl %d0
    bne.s .fold_done
.fold:
    cmpil #72,%d3
    bcc.s .fold_high
    addil #12,%d3
    bra.s .fold
.fold_high:
    cmpil #96,%d3
    bls.s .fold_done
    subil #12,%d3
    bra.s .fold_high
.fold_done:
    rts

/* C ABI lb_flush(track): release only that producer's owned destinations.
 * MIDI has no source identity on the receiver side; dedicate channels/pitches
 * to this module, as with a physical loopback. Leave tombstones until stock
 * retires its voice slots. Queued note-ons precede these releases. */
lb_flush:
    lea %sp@(-44),%sp
    moveml %d2-%d7/%a2-%a4,%sp@
    movel %sp@(48),%d7
    cmpil #7,%d7
    bhi.w .flush_done
    movew %sr,%d2
    movew %d2,%sp@(40)
    movew #0x2700,%sr
    lea lb_owned_counts,%a3
    tstw %a3@(0,%d7:l:2)
    beq.w .flush_unlock
    addql #1,%d7
    lsll #4,%d7
    lea lb_owned,%a3
    subal %a4,%a4
.flush_loop:
    mvzb %a3@,%d0
    andil #0xf0,%d0
    cmpl %d7,%d0
    bne.s .flush_next
    movel %a4,%d0
    lsrl #7,%d0
    oril #0x80,%d0
    moveb %d0,%sp@(36)
    movel %a4,%d0
    andil #127,%d0
    moveb %d0,%sp@(37)
    clrb %sp@(38)
    lea %sp@(36),%a0
    movel #0x4009f370,%d0
    moveq #3,%d2
    bsr lb_capture
    tstl %d0
    beq.s .flush_mark
    pea %sp@(36)
    pea 3
    jsr SEND
    addql #8,%sp
.flush_mark:
    moveb %d7,%a3@
.flush_next:
    addql #1,%a3
    addql #1,%a4
    cmpal #2048,%a4
    bne.s .flush_loop
.flush_unlock:
    movew %sp@(40),%d2
    movew %d2,%sr
.flush_done:
    moveml %sp@,%d2-%d7/%a2-%a4
    lea %sp@(44),%sp
    rts

/* C ABI lb_set_route(track, route). Invalid input has no effect. */
lb_set_route:
    lea %sp@(-16),%sp
    moveml %d2-%d4/%a2,%sp@
    movel %sp@(20),%d2
    movel %sp@(24),%d3
    cmpil #7,%d2
    bhi.s .route_done
    cmpil #2,%d3
    bhi.s .route_done
    movew %sr,%d4
    movew #0x2700,%sr
    lea lb_routes,%a2
    mvzb %a2@(0,%d2:l),%d0
    cmpl %d3,%d0
    beq.s .route_unlock
    movel %d2,%sp@-
    bsr lb_flush
    addql #4,%sp
    moveb %d3,%a2@(0,%d2:l)
    lea lb_applied,%a2
    moveb %d3,%a2@(0,%d2:l)
.route_unlock:
    movew %d4,%sr
.route_done:
    moveml %sp@,%d2-%d4/%a2
    lea %sp@(16),%sp
    rts

/* Sequencer boundary checks applied route edits and CHAN OFF.
 * Use the same effective channel bytes as the sequencer. */
lb_tick:
    jsr lb_part_sync
    lea %sp@(-40),%sp
    moveml %d0-%d6/%a0-%a2,%sp@
    bsr lb_sync
    moveml %sp@,%d0-%d6/%a0-%a2
    lea %sp@(40),%sp
    linkw %fp,#-104
    moveml %d2-%d7/%a2-%a5,%sp@
    jmp 0x4009f79c
lb_sync:
    lea %sp@(-24),%sp
    moveml %d2-%d4/%a2-%a4,%sp@
    movew %sr,%d4
    movew #0x2700,%sr
    moveq #0,%d2
    lea 0x46c76de0,%a4
.sync_loop:
    lea lb_routes,%a2
    mvzb %a2@(0,%d2:l),%d3
    lea lb_applied,%a3
    mvzb %a3@(0,%d2:l),%d0
    cmpl %d3,%d0
    bne.s .sync_flush
    lea lb_channels,%a2
    mvzb %a2@(0,%d2:l),%d0
    mvzb %a4@,%d1
    cmpl %d1,%d0
    beq.s .sync_next
.sync_flush:
    movel %d2,%sp@-
    bsr lb_flush
    addql #4,%sp
    moveb %d3,%a3@(0,%d2:l)
    lea lb_channels,%a2
    moveb %a4@,%d0
    moveb %d0,%a2@(0,%d2:l)
.sync_next:
    lea %a4@(68),%a4
    addql #1,%d2
    cmpil #8,%d2
    bne.s .sync_loop
    movew %d4,%sr
    moveml %sp@,%d2-%d4/%a2-%a4
    lea %sp@(24),%sp
    rts

/* Replace pea MIDI_Q / jsr a3, preserving the argument the stock task
 * removes after dispatch. lb_next runs only in the MIDI task. */
lb_receive:
    pea MIDI_Q
    bsr lb_next
    jmp 0x40005560

/* Return a complete message pointer in d0. Alternate native/internal
 * work when both queues are busy. Copy into a stable consumer slot before
 * releasing ring capacity; handlers finish before the next receive call.
 */
lb_next:
    lea %sp@(-16),%sp
    moveml %d2-%d3/%a2-%a3,%sp@
    /* The last target CC's handler has finished: AUDIO CC IN back as it was. */
    tstb lb_ccin_held
    beq.s .next_again
    moveb lb_ccin_saved,%d0
    moveb %d0,0x80000049
    clrb lb_ccin_held
.next_again:
    movew %sr,%d3
    movew #0x2700,%sr
    movel lb_tail,%d0
    cmpl lb_head,%d0
    beq.w .native
    tstb lb_external_turn
    beq.s .internal
    tstl MIDI_Q+4
    bne.w .native
.internal:
    lea lb_ring,%a0
    movel %a0@(0,%d0:l:4),%d1
    movel %d1,lb_current
    addql #1,%d0
    andil #255,%d0
    movel %d0,lb_tail
    addql #1,lb_delivered
    moveq #1,%d0
    moveb %d0,lb_external_turn
    moveb %d0,lb_rx_internal
    moveb %d1,lb_rx_target
    /* WAVE keeps a target's held notes, to play a chord's notes together and
     * as sent (wc_routed, when the remix has WAVE). Keeps every register. */
    movel #wc_routed,%d0
    beq.s 1f
    jsr wc_routed
1:
    /* A target's CC applies with AUDIO CC IN off: switch it on for this
     * message's handler only (stock reads 0x80000049 in each CC branch). */
    tstb %d1
    beq.s .next_unlock
    movel %d1,%d0
    moveq #24,%d2
    lsrl %d2,%d0
    andil #0xf0,%d0
    cmpil #0xb0,%d0
    bne.s .next_unlock
    moveb 0x80000049,%d0
    moveb %d0,lb_ccin_saved
    moveq #1,%d0
    moveb %d0,0x80000049
    moveb %d0,lb_ccin_held
.next_unlock:
    movew %d3,%sr
    movel #lb_current,%d0
    bra.s .next_done
.native:
    movew %d3,%sr
    pea MIDI_Q
    jsr RECEIVE
    addql #4,%sp
    cmpil #lb_wake,%d0
    bne.s .native_done
    /* Wake token never reaches the MIDI parser/handler table. */
    clrb lb_wake_pending
    clrb lb_external_turn
    bra.w .next_again
.native_done:
    clrb lb_rx_internal
    clrb lb_rx_target
    clrb lb_external_turn
.next_done:
    moveml %sp@,%d2-%d3/%a2-%a3
    lea %sp@(16),%sp
    rts

    .balign 4
lb_routes: .space 8,0
lb_applied: .space 8,0
lb_channels: .space 8,0xff
lb_wake_pending: .byte 0
lb_external_turn: .byte 0
lb_rx_internal: .byte 0
lb_rx_target: .byte 0
lb_ccin_held: .byte 0
lb_ccin_saved: .byte 0
    .balign 4
lb_head: .long 0
lb_tail: .long 0
lb_accepted: .long 0
lb_delivered: .long 0
lb_dropped: .long 0
lb_highwater: .long 0
lb_internal_held: .long 0
lb_current: .long 0
lb_wake: .long 0
lb_owned: .space 2048,0
/* Per audio track, the bend of the MIDI track targeting it (lb_bend_in). */
lb_bend_st: .space 16,0
lb_bend_w: .space 16,0
lb_bend_any: .byte 0
    .balign 4
/* CCs a target track sends: those stock's audio CC handler (0x4000e79c)
 * applies through the channel's track mask, so they reach the target only.
 * 7 and 46 level, 8 balance, 16-45 track parameters, 47 cue level, 49-53
 * track functions, 57-58, 59-60 note via CC. Global ones stay out:
 * 0 bank, 48 crossfader, 54-56 scenes, 61, 112-127 track-numbered. */
lb_target_ccs:
    .byte 0x80,0x01,0xff,0xff,0xff,0xff,0x3e,0x1e,0,0,0,0,0,0,0,0
lb_ring: .space 1024,0
/* 0..2048 live channel/pitch owners per track; zero skips cleanup.
 * Updated with lb_owned under the same interrupt mask. Not persisted. */
lb_owned_counts: .space 16,0
