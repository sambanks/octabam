        .include "remix.inc"
        .text
        .global aux_publish, ax_tab, ax_locks, ax_dirty, ax_mode
        .global ax_st_loadall_pre, ax_st_loadmask_pre, ax_st_newproj, ax_st_bankw_post
        .global ax_st_pstore_pre, ax_st_pstore_post, ax_st_preload_post, ax_st_answer
        .global ax_st_fromcs1, ax_st_partclear, ax_st_partsaved
        .global ax_send_get, ax_send_set
        .global ax_kit_put, ax_kit_get, ax_kit_eq, ax_kit_none, ax_kit_blank
        .set F_COPY, 0x40016388
        .set FMAGIC, 0x41555842
        .set TAB_B, 2048               | 64 Parts x 32 bytes of values
        .set BANK_B, 128
        .set LOCK_PART, 384            | 16 scenes x 2 boxes x 12 slots, 0xff = no lock
        .set LOCK_BANK, 4*LOCK_PART
        .set LOCK_B, 16*LOCK_BANK
        .set SAVED, TAB_B+LOCK_B       | the same again, as of each Part's last Part Save
        .set FLAGS, 2*SAVED            | a byte per Part: 1 = it has a saved copy
        .set CHANNEL, FLAGS+64
        .set FILE_B, CHANNEL+4
        .set BLOB, 0x400e21e0          | the bank data the frame interrupt addresses
        .set BANK_STRIDE, 0x9b340
        .set PART_STRIDE, 0x18b2
        .set SEL_OFF, 0x8ed90          | Part: scene A's number, B's at +1
        .set WEIGHT, 0x80003c60        | hi word = -xf*258, Q15; xf 127 = scene A
        .set SCENE_A_OFF, 0x80000006   | nonzero: scene A muted
        .set SCENE_B_OFF, 0x80000007
        .set CLIENT_ID, 15
        .set DBPTR, 0x46c82456         | long: Part DB base
        .set IDOFF, 0x8ed88            | Part: FX2 id per track
        .set FX2P1, 0x8ee9a+18         | Part: FX2 page-1 values, 24 a track
        .set P1WRITE, 0x40054cd8       | stock (track, flat, value): page-1 writer

| ---- a track's DEL or REV send, the one value the mixer and the CCs edit ----
| With SEND on the track's FX2 it is SEND's own knob, so the mixer and the
| effect's page show the same number and its locks and LFOs work from it. On
| any other effect, and on T8 where SEND does not run, it is the pair stored
| with the Part. A pair left beside a SEND (an older Part) adds to the knob, as
| it sounds, and the next edit moves the sum into the knob.
| ax_sendp: d2 = track 0-7, d3 = side -> a1 = the pair's byte (inverted),
| a0 = SEND's knob in the Part, or 0. Clobbers d0, d1.
ax_sendp:
        mvzb 0x100b14ce,%d0
        mvzb 0x100b14cf,%d1
        bsr.w ax_slot
        moveq #24,%d1
        mulu.l %d2,%d1
        add.l %d3,%d1
        adda.l %d1,%a1
        cmpi.l #7,%d2
        beq.s 1f
        mvzb 0x100b14cf,%d0
        andi.l #3,%d0
        mulu.w #PART_STRIDE,%d0
        add.l DBPTR,%d0
        movea.l %d0,%a0
        adda.l #IDOFF,%a0
        mvzb 0(%a0,%d2.l),%d0
        cmpi.l #AX_SEND,%d0
        bne.s 1f
        adda.l #FX2P1-IDOFF,%a0
        adda.l %d1,%a0
        rts
1:      suba.l %a0,%a0
        rts

| d0 = track 0-7, d1 = side -> d0 = the send, 0..127. Keeps the rest.
ax_send_get:
        lea -20(%sp),%sp
        movem.l %d1-%d3/%a0-%a1,(%sp)
        move.l %d0,%d2
        move.l %d1,%d3
        bsr.w ax_sendp
        mvzb (%a1),%d0
        not.l %d0
        andi.l #127,%d0
        cmpa.l #0,%a0
        beq.s 1f
        mvzb (%a0),%d1
        add.l %d1,%d0
        cmpi.l #127,%d0
        ble.s 1f
        moveq #127,%d0
1:      movem.l (%sp),%d1-%d3/%a0-%a1
        lea 20(%sp),%sp
        rts

| d0 = track 0-7, d1 = side, d2 = the send. Clobbers d0, d1, a0, a1.
ax_send_set:
        lea -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l %d2,%d4
        move.l %d0,%d2
        move.l %d1,%d3
        bsr.w ax_sendp
        cmpa.l #0,%a0
        beq.s 1f
        moveq #-1,%d0
        move.b %d0,(%a1)
        move.l %d4,-(%sp)
        addi.l #24,%d3
        move.l %d3,-(%sp)
        move.l %d2,-(%sp)
        jsr P1WRITE
        lea 12(%sp),%sp
        bra.s 2f
1:      not.l %d4
        move.b %d4,(%a1)
2:      movem.l (%sp),%d2-%d4
        lea 12(%sp),%sp
        rts

| CHANNELS keeps its stock eight track cells. The last cursor position
| selects the bus field beside AUTO CH. Both arrows and LEVEL use this table.
        .global ax_setters, ax_grid, ax_draw, ax_channel
ax_setters:
        .long 0x40067964,0x400679a4,0x400679e4,0x40067a24,0x40067a64
        .long 0x40067aa4,0x40067ae4,0x40067b24,0x40067b64,ax_set_channel
ax_set_channel:
        move.l ax_channel,%d0
        add.l 4(%sp),%d0
        bpl.s 1f
        moveq #0,%d0
1:      cmpi.l #17,%d0
        ble.s 2f
        moveq #17,%d0
2:      move.l %d0,ax_channel
        moveq #1,%d0
        move.l %d0,ax_dirty
        move.l %d0,0x100f8598
        rts
ax_grid:
        moveq #9,%d0
        jmp 0x40067dce
ax_draw:
        move.l ax_channel,%d0
        lsl.l #3,%d0
        lea ax_labels,%a0
        adda.l %d0,%a0
        move.l %a0,-(%sp)
        pea -1
        pea 34
        pea 60
        move.l %a5,-(%sp)
        pea 0x400ba876
        jsr 0x40012bd8
        lea 24(%sp),%sp
        moveq #9,%d0
        cmp.l 0x460e4648,%d0
        bne.s 1f
        pea -1
        pea 39
        pea 103
        pea 33
        pea 59
        move.l %a5,-(%sp)
        jsr 0x40012254
        lea 24(%sp),%sp
1:      jmp 0x40067ce2
ax_labels:
        .ascii "BUS:OFF\0"
        .irp n,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
        .asciz "BUS:\n"
        .balign 2
        .if \n < 10
        .word 0
        .endif
        .endr
        .asciz "BUS:AUTO"
        .even

        .ifdef AX_COUNT
| CC MAP forwards unclaimed messages here with the original message on the
| stack. Leave other channels and controls to the stock handler.
        .global CC_NEXT
CC_NEXT:
        movea.l 4(%sp),%a0
        mvzb 1(%a0),%d0
        lea ax_index,%a1
        mvzb 0(%a1,%d0.l),%d0
        cmpi.l #AX_COUNT-1,%d0
        bhi.w ax_stock_cc
        tst.b 0x80000049
        beq.w ax_stock_cc
        mvzb (%a0),%d0
        andi.l #15,%d0
        move.l ax_channel,%d1
        cmpi.l #17,%d1
        beq.s ax_auto
        addq.l #1,%d0
        cmp.l %d1,%d0
        bne.w ax_stock_cc
        bra.s ax_mapped
ax_auto:
        | PROG CH RECEIVE AUTO (0x4000da7c) admits TRIG and AUTO,
        | skipping AUTO in MIDI mode even when a track shares it.
        cmp.b 0x80000047,%d0
        bne.s 1f
        jsr 0x40033970
        tst.l %d0
        bne.w ax_stock_cc
        bra.s ax_mapped
1:      lea 0x8000003f,%a1
        moveq #8,%d1
2:      cmp.b (%a1)+,%d0
        beq.s ax_mapped
        subq.l #1,%d1
        bne.s 2b
        bra.w ax_stock_cc
ax_mapped:
        movea.l 4(%sp),%a0
        mvzb 1(%a0),%d0
        lea ax_index,%a1
        mvzb 0(%a1,%d0.l),%d0
        lea -32(%sp),%sp
        movem.l %d2-%d6/%a2-%a4,(%sp)
        mvzb 2(%a0),%d2
        cmpi.l #20,%d0
        bhs.s ax_mixer_cc
        lea ax_maxima,%a1
        mvzb 0(%a1,%d0.l),%d1
        cmp.l %d1,%d2
        bls.s 1f
        move.l %d1,%d2
1:      move.l %d0,%d6
        moveq #0,%d0
        cmpi.l #10,%d6
        blo.s 2f
        moveq #1,%d0
        subi.l #10,%d6
2:      addq.l #2,%d6
        jsr engine
        jsr setval
ax_cc_end:
        movem.l (%sp),%d2-%d6/%a2-%a4
        lea 32(%sp),%sp
        rts
ax_mixer_cc:
        lea ax_offsets,%a1
        mvzb 0(%a1,%d0.l),%d6
        moveq #0,%d0
        jsr engine
        cmpi.l #24,%d6
        bne.s 1f
        moveq #3,%d0
        cmp.l %d0,%d2
        bls.s 2f
        move.l %d0,%d2
2:      lea 24(%a4),%a0
        cmp.b (%a0),%d2
        beq.s ax_cc_end
        move.b %d2,(%a0)
        bra.s 3f
1:      move.l %d6,%d1                 | 32 + 24 x track + side
        bsr.s ax_which
        move.l %d0,%d3
        move.l %d1,%d4
        bsr.w ax_send_get
        cmp.l %d0,%d2
        beq.s ax_cc_end
        move.l %d3,%d0
        move.l %d4,%d1
        bsr.w ax_send_set
3:      moveq #1,%d0
        move.b %d0,25(%a4)
        move.l %d0,ax_dirty
        jsr mark
        bra.w ax_cc_end
ax_stock_cc:
        jmp 0x4000e79c
| d1 = 32 + 24 x track + side -> d0 = track, d1 = side
ax_which:
        moveq #-1,%d0
        subi.l #32-24,%d1
1:      addq.l #1,%d0
        subi.l #24,%d1
        cmpi.l #24,%d1
        bge.s 1b
        rts
ax_maxima:
        AX_MAXIMA
        AX_MAP
        .even
| CC FEEDBACK calls with d2-d7/a2-a6 saved, EXT on and engine idle.
| Alternate ticks with the track sweep. Return 1 only when we queued a CC.
        .global ax_feedback
ax_feedback:
        move.l ax_channel,%d2
        subq.l #1,%d2
        cmpi.l #16,%d2
        bhi.w ax_fb_off
        mvzb ax_phase,%d0
        eori.l #1,%d0
        move.b %d0,ax_phase
        beq.w ax_fb_skip
        | As for stock EMIT(track=8), AUTO uses the first audio channel
        | that is enabled and not in use by a MIDI track.
        lea 0x8000003f,%a2
        cmpi.l #16,%d2
        beq.s ax_fb_auto
        suba.l %a2,%a2
        bra.s ax_fb_guard
ax_fb_auto:
        cmpa.l #0x80000047,%a2
        beq.w ax_fb_off
        mvzb (%a2)+,%d2
        cmpi.l #15,%d2
        bhi.s ax_fb_auto
ax_fb_guard:
        lea 0x46c76de0,%a0
1:      mvzb (%a0),%d0
        subq.l #1,%d0
        cmp.l %d2,%d0
        bne.s 2f
        cmpa.l #0,%a2
        bne.s ax_fb_auto
        bra.w ax_fb_off
2:      lea 68(%a0),%a0
        cmpa.l #0x46c77000,%a0
        bne.s 1b
        cmp.b ax_last_ch,%d2
        beq.s 3f
        move.b %d2,ax_last_ch
        moveq #AX_COUNT,%d0
        move.b %d0,ax_force
3:      mvzb 0x100b14ce,%d0
        mvzb 0x100b14cf,%d1
        bsr.w ax_slot
        movea.l %a0,%a3
        movea.l %a1,%a4
        move.l %d2,%d0
        lsl.l #7,%d0
        lea 0x46c7bf2c,%a5
        adda.l %d0,%a5
        moveq #AX_COUNT,%d7
ax_fb_loop:
        mvzb ax_cursor,%d6
        lea ax_numbers,%a0
        mvzb 0(%a0,%d6.l),%d3
        lea ax_offsets,%a0
        mvzb 0(%a0,%d6.l),%d1
        addq.l #1,%d6
        cmpi.l #AX_COUNT,%d6
        blo.s 1f
        moveq #0,%d6
1:      move.b %d6,ax_cursor
        cmpi.l #32,%d1
        bhs.s 2f
        mvzb 0(%a3,%d1.l),%d4
        bra.s 3f
2:      bsr.w ax_which
        bsr.w ax_send_get
        move.l %d0,%d4
3:      andi.l #127,%d4
        mvzb ax_force,%d0
        beq.s 4f
        subq.l #1,%d0
        move.b %d0,ax_force
        bra.s ax_fb_emit
4:      cmp.b 0(%a5,%d3.l),%d4
        bne.s ax_fb_emit
        subq.l #1,%d7
        bne.s ax_fb_loop
        bra.s ax_fb_skip
ax_fb_emit:
        move.l %d4,-(%sp)
        move.l %d3,-(%sp)
        move.l %d2,-(%sp)
        bsr.s ax_emit_channel
        lea 12(%sp),%sp
        moveq #1,%d0
        rts
ax_fb_off:
        moveq #-1,%d0
        move.b %d0,ax_last_ch
ax_fb_skip:
        moveq #0,%d0
        rts

| Enter the stock emitter after its track-to-channel lookup, with the
| original 12-byte register frame and three stack arguments. d2 = channel,
| d3 = CC. The stock MIDI-track guard and queue remain in the path.
ax_emit_channel:
        lea -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        jmp 0x40033eb0
ax_phase: .byte 0
ax_cursor: .byte 0
ax_last_ch: .byte -1
ax_force: .byte 0
        .endif

| Applied engine context, independent of the track latches. The level
| page rotates every frame: delay, reverb, T1-4 sends, T5-8 sends.
| The first two delay lock bytes of scenes 1..8 have no engine controls.
| Each holds one track's inverted DEL/REV pair (ff = off in older Parts).
| Value byte 24 selects PRE per bus, byte 25 enables the mixer tap.
aux_publish:
        movea.l 0x80003c10,%a0
        lea -12(%sp),%sp
        movem.l %d0-%d1/%a1,(%sp)
        mvzb 0x80001828,%d0
        mvzb 0x80001829,%d1
        cmpi.l #15,%d0
        bhi.w ax_invalid
        cmpi.l #3,%d1
        bhi.w ax_invalid
        lsl.l #2,%d0
        add.l %d1,%d0
        lsl.l #5,%d0
        lea ax_tab,%a1
        adda.l %d0,%a1
        move.l 0x80004800,%d1
        andi.l #3,%d1
        cmpi.l #2,%d1
        bhs.s ax_sends
        tst.l %d1
        beq.s 1f
        lea 12(%a1),%a1
1:      bsr ax_morph
        addi.l #0x5a00,%d1
        move.w %d1,116(%a0)
        move.w 2(%a1),118(%a0)
        move.l 4(%a1),120(%a0)
        move.l 8(%a1),124(%a0)
        bra.w 2f
ax_sends:
        addi.l #0x5a00,%d1
        move.w %d1,116(%a0)
        move.l %d1,-(%sp)
        mvzb 24(%a1),%d1
        eori.l #3,%d1
        tst.b 25(%a1)
        beq.s 3f
        ori.l #4,%d1
3:      move.w %d1,126(%a0)
        moveq #12,%d1
        mulu.l %d1,%d0
        lea ax_locks,%a1
        adda.l %d0,%a1
        move.l (%sp)+,%d1
        btst #0,%d1
        beq.s 1f
        lea 96(%a1),%a1
1:
        .irp n,0,1,2,3
        move.w 24*\n(%a1),%d0
        not.l %d0
        move.w %d0,118+2*\n(%a0)
        .endr
        bra.s 2f
ax_invalid:
        clr.w 116(%a0)
2:      movem.l (%sp),%d0-%d1/%a1
        lea 12(%sp),%sp
        rts

| a1 = the box's 12 stored values, d1 = box -> a1 = the values to send: the
| stored ones, or ax_mix with scenes A and B applied at the crossfader, as the
| stock morph does for page 1 (docs/firmware/MIDI.md Appendix C). A select
| snaps at the midpoint. Keeps every other register.
ax_morph:
        lea -44(%sp),%sp
        movem.l %d0-%d7/%a0/%a2-%a3,(%sp)
        mvzb 0x80001828,%d4
        mvzb 0x80001829,%d5
        move.l %d4,%d0
        lsl.l #2,%d0
        add.l %d5,%d0
        move.l #LOCK_PART,%d2
        mulu.l %d2,%d0
        moveq #12,%d2
        mulu.l %d1,%d2
        add.l %d2,%d0
        lea ax_locks,%a2
        adda.l %d0,%a2                 | scene 0's locks for this Part and box
        move.l #BANK_STRIDE,%d0
        mulu.l %d4,%d0
        move.l #PART_STRIDE,%d2
        mulu.l %d5,%d2
        add.l %d2,%d0
        add.l #BLOB+SEL_OFF,%d0
        movea.l %d0,%a3
        lea ax_none,%a0
        tst.b SCENE_A_OFF
        bne.s 1f
        mvzb (%a3),%d0
        andi.l #15,%d0
        moveq #24,%d2
        mulu.l %d2,%d0
        lea 0(%a2,%d0.l),%a0
1:      tst.b SCENE_B_OFF
        bne.s 2f
        mvzb 1(%a3),%d0
        andi.l #15,%d0
        moveq #24,%d2
        mulu.l %d2,%d0
        adda.l %d0,%a2
        bra.s 3f
2:      lea ax_none,%a2
3:      move.l (%a0),%d0
        and.l (%a2),%d0
        ori.l #0xffff0000,%d0          | skip slots 0 and 1
        and.l 4(%a0),%d0
        and.l 8(%a0),%d0
        and.l 4(%a2),%d0
        and.l 8(%a2),%d0
        addq.l #1,%d0
        beq ax_mdone                   | no lock on either side
        lea ax_mix,%a3
        move.l (%a1),(%a3)
        move.l 4(%a1),4(%a3)
        move.l 8(%a1),8(%a3)
        move.l WEIGHT,%d6
        swap %d6
        ext.l %d6
        neg.l %d6                      | d6 = scene A's weight, 0..0x8000
        lea ax_selects,%a3
        mvz.w 0(%a3,%d1.l*2),%d7       | d7 = the box's selects
        lea ax_mix,%a3
        moveq #2,%d3
4:      mvzb 0(%a0,%d3.l),%d0
        mvzb 0(%a2,%d3.l),%d4
        mvzb 0(%a1,%d3.l),%d2
        cmpi.l #0xff,%d0
        bne.s 5f
        move.l %d2,%d0
5:      cmpi.l #0xff,%d4
        bne.s 6f
        move.l %d2,%d4
6:      btst %d3,%d7
        beq.s 7f
        cmpi.l #0x4000,%d6
        bge.s 9f
        move.l %d4,%d0
        bra.s 9f
7:      mulu.l %d6,%d0
        move.l #0x8000,%d2
        sub.l %d6,%d2
        mulu.l %d2,%d4
        add.l %d4,%d0
        addi.l #0x4000,%d0
        lsr.l #8,%d0
        lsr.l #7,%d0
9:      move.b %d0,0(%a3,%d3.l)
        addq.l #1,%d3
        cmpi.l #12,%d3
        bne.s 4b
        movea.l %a3,%a1
ax_mdone:
        movem.l (%sp),%d0-%d7/%a0/%a2-%a3
        lea 44(%sp),%sp
        rts

| ---- stock's scene copy, paste, clear and undo, on the bus locks ----
| d0 = Part, d1 = scene -> a0 = that scene's 24 lock bytes. Clobbers d0, d1.
ax_scene:
        andi.l #3,%d0
        andi.l #15,%d1
        move.l %d2,-(%sp)
        mvzb 0x100b14ce,%d2
        andi.l #15,%d2
        lsl.l #2,%d2
        add.l %d2,%d0
        lsl.l #4,%d0
        add.l %d1,%d0
        moveq #24,%d2
        mulu.l %d2,%d0
        lea ax_locks,%a0
        adda.l %d0,%a0
        move.l (%sp)+,%d2
        rts

| Copy scene locks only. The leading word belongs to the track mixer.
ax_move:
        addq.l #2,%a0
        addq.l #2,%a1
        move.w (%a0)+,(%a1)+
        moveq #5,%d0
1:      move.l (%a0)+,(%a1)+
        subq.l #1,%d0
        bne.s 1b
        rts

| 0x400274cc(part, scene)
ax_scene_copy:
        lea -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l 20(%sp),%d0
        move.l 24(%sp),%d1
        bsr ax_scene
        lea ax_clip,%a1
        bsr ax_move
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea 16(%sp),%sp
        lea -24(%sp),%sp               | displaced
        movem.l %d2-%d7,(%sp)
        jmp 0x400274d4

| 0x40027578(part, scene)
ax_scene_paste:
        moveq #16,%d0
        cmp.l 0x460d0ffa,%d0           | a scene is on the clipboard
        bne.s 2f
        lea -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l 20(%sp),%d0
        move.l 24(%sp),%d1
        bsr ax_scene
        movea.l %a0,%a1
        lea ax_clip,%a0
        bsr ax_move
        moveq #1,%d0
        move.l %d0,ax_dirty
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea 16(%sp),%sp
2:      moveq #16,%d0                  | displaced, and its flags
        cmp.l 0x460d0ffa,%d0
        jmp 0x40027580

| 0x400275a0(code, part, scene): code 0x21 before a paste, 0x22 before a clear
ax_scene_snap:
        lea -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l 20(%sp),%d0
        cmpi.l #0x21,%d0
        beq.s 1f
        cmpi.l #0x22,%d0
        bne.s 3f
1:      move.l 24(%sp),%d0
        move.l 28(%sp),%d1
        bsr ax_scene
        lea ax_undo,%a1
        bsr ax_move
        move.l 20(%sp),%d0
        cmpi.l #0x22,%d0
        bne.s 3f
        moveq #-1,%d0
        lea -22(%a0),%a0
        move.w %d0,(%a0)+
        move.l %d0,(%a0)+
        move.l %d0,(%a0)+
        move.l %d0,(%a0)+
        move.l %d0,(%a0)+
        move.l %d0,(%a0)+
        moveq #1,%d0
        move.l %d0,ax_dirty
3:      movem.l (%sp),%d0-%d1/%a0-%a1
        lea 16(%sp),%sp
        lea -24(%sp),%sp               | displaced
        movem.l %d2-%d7,(%sp)
        jmp 0x400275a8

| 0x400276ec: d3 = part, d2 = scene
ax_scene_undo:
        lea -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l %d3,%d0
        move.l %d2,%d1
        bsr ax_scene
        movea.l %a0,%a1
        lea ax_undo,%a0
        bsr ax_move
        moveq #1,%d0
        move.l %d0,ax_dirty
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea 16(%sp),%sp
        clr.l 0x460c80f4               | displaced
        jmp 0x400276f2

| ---- KITS: a Kit record's 416 bytes, the Part's 32 of values then 384 of locks ----
| d0 = bank, d1 = Part -> a0 = its values, a1 = its locks. Clobbers d0, d1.
ax_slot:
        andi.l #15,%d0
        andi.l #3,%d1
        lsl.l #2,%d0
        add.l %d1,%d0
        move.l %d0,%d1
        lsl.l #5,%d1
        lea ax_tab,%a0
        adda.l %d1,%a0
        move.l #LOCK_PART,%d1
        mulu.l %d1,%d0
        lea ax_locks,%a1
        adda.l %d0,%a1
        rts

| d0 = longs, a0 -> a1; both advance.
ax_kit_words:
1:      move.l (%a0)+,(%a1)+
        subq.l #1,%d0
        bne.s 1b
        rts

| a0 = the Kit's record, d0 = bank, d1 = Part: the slot's bus controls into it.
| These five keep d2-d7, a2-a6.
ax_kit_put:
        lea -16(%sp),%sp
        movem.l %d2/%a2-%a4,(%sp)
        movea.l %a0,%a3
        bsr ax_slot
        movea.l %a1,%a4
        movea.l %a3,%a1
        moveq #8,%d0
        bsr ax_kit_words
        movea.l %a4,%a0
        move.l #LOCK_PART/4,%d0
        bsr ax_kit_words
        bra.s ax_kit_out

| a0 = the Kit's record, d0 = bank, d1 = Part: the Kit's into the slot, working and saved.
ax_kit_get:
        lea -16(%sp),%sp
        movem.l %d2/%a2-%a4,(%sp)
        movea.l %a0,%a3
        bsr ax_slot
        | ax_slot leaves the lock byte offset in d0. Use the values
        | pointer to recover the Part index without a division.
        move.l %a0,%d0
        sub.l #ax_tab,%d0
        lsr.l #5,%d0
        lea ax_tab+FLAGS,%a2
        moveq #1,%d2
        move.b %d2,0(%a2,%d0.l)
        movea.l %a1,%a4
        move.l %a0,%d2
        movea.l %a3,%a0
        movea.l %d2,%a1
        moveq #8,%d0
        bsr ax_kit_words
        movea.l %a3,%a0
        movea.l %d2,%a1
        adda.l #SAVED,%a1
        moveq #8,%d0
        bsr ax_kit_words
        lea 32(%a3),%a0
        movea.l %a4,%a1
        move.l #LOCK_PART/4,%d0
        bsr ax_kit_words
        lea 32(%a3),%a0
        movea.l %a4,%a1
        adda.l #SAVED,%a1
        move.l #LOCK_PART/4,%d0
        bsr ax_kit_words
        moveq #1,%d0
        move.l %d0,ax_dirty
ax_kit_out:
        movem.l (%sp),%d2/%a2-%a4
        lea 16(%sp),%sp
        rts

| a0 = the Kit's record, d0 = bank, d1 = Part -> d0 = 1 when the slot holds the same.
ax_kit_eq:
        lea -16(%sp),%sp
        movem.l %d2/%a2-%a4,(%sp)
        movea.l %a0,%a2
        bsr ax_slot
        moveq #8,%d2
1:      move.l (%a0)+,%d0
        cmp.l (%a2)+,%d0
        bne.s 9f
        subq.l #1,%d2
        bne.s 1b
        move.l #LOCK_PART/4,%d2
2:      move.l (%a1)+,%d0
        cmp.l (%a2)+,%d0
        bne.s 9f
        subq.l #1,%d2
        bne.s 2b
        moveq #1,%d0
        bra.s 8f
9:      moveq #0,%d0
8:      movem.l (%sp),%d2/%a2-%a4
        lea 16(%sp),%sp
        rts

| d0 = bank, d1 = Part -> d0 = 1 when the slot holds the defaults and no lock.
ax_kit_none:
        lea -16(%sp),%sp
        movem.l %d2/%a2-%a4,(%sp)
        bsr ax_slot
        lea ax_default,%a2
        moveq #8,%d2
1:      move.l (%a0)+,%d0
        cmp.l (%a2)+,%d0
        bne.s 9f
        subq.l #1,%d2
        bne.s 1b
        moveq #-1,%d0
        move.l #LOCK_PART/4,%d2
2:      cmp.l (%a1)+,%d0
        bne.s 9f
        subq.l #1,%d2
        bne.s 2b
        moveq #1,%d0
        bra.s 8f
9:      moveq #0,%d0
8:      movem.l (%sp),%d2/%a2-%a4
        lea 16(%sp),%sp
        rts

| a0 = a Kit's bus record: the defaults, no locks. Clobbers d0, d1, a0.
ax_kit_blank:
        move.l %a1,-(%sp)
        lea ax_default,%a1
        moveq #8,%d0
1:      move.l (%a1)+,(%a0)+
        subq.l #1,%d0
        bne.s 1b
        moveq #-1,%d1
        move.l #LOCK_PART/4,%d0
2:      move.l %d1,(%a0)+
        subq.l #1,%d0
        bne.s 2b
        movea.l (%sp)+,%a1
        rts

| d0 = Part -> a0 = its values, a1 = its locks, a2 = its saved flag.
ax_part:
        andi.l #3,%d0
        move.l %d1,-(%sp)
        mvzb 0x80000002,%d1
        andi.l #15,%d1
        lsl.l #2,%d1
        add.l %d1,%d0
        lea ax_tab+FLAGS,%a2
        adda.l %d0,%a2
        move.l %d0,%d1
        lsl.l #5,%d1
        lea ax_tab,%a0
        adda.l %d1,%a0
        move.l #LOCK_PART,%d1
        mulu.l %d1,%d0
        lea ax_locks,%a1
        adda.l %d0,%a1
        move.l (%sp)+,%d1
        rts

| d0 = longs, from a0 to a1. Clobbers d0, d1.
ax_longs:
1:      move.l (%a0)+,%d1
        move.l %d1,(%a1)+
        subq.l #1,%d0
        bne.s 1b
        rts

ax_st_partsaved:                       | d0 = the Part
        bsr ax_part
        move.l %a1,%d2
        lea SAVED(%a0),%a1
        moveq #8,%d0
        bsr ax_longs
        movea.l %d2,%a0
        movea.l %a0,%a1
        adda.l #SAVED,%a1
        move.l #LOCK_PART/4,%d0
        bsr ax_longs
        moveq #1,%d0
        move.b %d0,(%a2)
        move.l %d0,ax_dirty
        rts

| 0x4004aada: d4 = the Part
ax_part_reload:
        lea -24(%sp),%sp
        movem.l %d0-%d2/%a0-%a2,(%sp)
        move.l %d4,%d0
        bsr ax_part
        tst.b (%a2)
        beq.s 1f
        move.l %a1,%d2
        movea.l %a0,%a1
        adda.l #SAVED,%a0
        moveq #8,%d0
        bsr ax_longs
        movea.l %d2,%a1
        movea.l %d2,%a0
        adda.l #SAVED,%a0
        move.l #LOCK_PART/4,%d0
        bsr ax_longs
        moveq #1,%d0
        move.l %d0,ax_dirty
1:      movem.l (%sp),%d0-%d2/%a0-%a2
        lea 24(%sp),%sp
        pea 8                          | displaced
        mvzb 0x100b14cf,%d0
        jmp 0x4004aae4

| Delay mode changes apply the same sparse defaults as the host editor.
ax_mode:
        AX_DELAY_DEFAULTS
        rts

ax_st_partclear:
        and.l #3,%d0
        mvzb 0x100b14ce,%d1
        and.l #15,%d1
        lsl.l #2,%d1
        add.l %d1,%d0
        move.l %d0,%d1
        move.l %d2,-(%sp)
        move.l #LOCK_PART,%d2
        mulu.l %d2,%d1
        lea ax_locks,%a0
        adda.l %d1,%a0
        moveq #-1,%d1
        moveq #LOCK_PART/4,%d2
2:      move.l %d1,(%a0)+
        subq.l #1,%d2
        bne.s 2b
        move.l (%sp)+,%d2
        lsl.l #5,%d0
        lea ax_tab,%a0
        adda.l %d0,%a0
        lea ax_default,%a1
        moveq #8,%d0
1:      move.l (%a1)+,(%a0)+
        subq.l #1,%d0
        bne.s 1b
        moveq #1,%d0
        move.l %d0,ax_dirty
        rts

| File handling follows the AUDIOMIDIOUT STORE client. One bank contains
| four 32-byte records instead of sixteen pattern rows.
ax_clear:
        lea     -12(%sp),%sp
        movem.l %d3/%a1-%a2,(%sp)
        moveq   #0,%d2
1:      btst    %d2,%d1
        beq.s   3f
        move.l  %d2,%d0
        lsl.l   #2,%d0
        lea     ax_tab+FLAGS,%a0
        clr.l   0(%a0,%d0.l)
        move.l  %d2,%d0
        lsl.l   #7,%d0
        lea     ax_tab,%a0
        adda.l  %d0,%a0
        lea     ax_default,%a1
        moveq   #BANK_B/4,%d0
2:      move.l  (%a1)+,%d3
        move.l  %d3,SAVED(%a0)
        move.l  %d3,(%a0)+
        subq.l  #1,%d0
        bne.s   2b
        move.l  %d2,%d0
        bsr     ax_lockbank
        movea.l %a0,%a2
        adda.l  #SAVED,%a2
        moveq   #-1,%d3
        move.l  #LOCK_BANK/4,%d0
5:      move.l  %d3,(%a0)+
        move.l  %d3,(%a2)+
        subq.l  #1,%d0
        bne.s   5b
3:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne.s   1b
        movem.l (%sp),%d3/%a1-%a2
        lea     12(%sp),%sp
        rts

| d0 = bank -> a0 = its locks in ax_tab's image. Clobbers d0.
ax_lockbank:
        move.l  %d1,-(%sp)
        move.l  #LOCK_BANK,%d1
        mulu.l  %d1,%d0
        lea     ax_locks,%a0
        adda.l  %d0,%a0
        move.l  (%sp)+,%d1
        rts

| ax_write -> d0 = 0 when auxbus.work holds ax_tab.
ax_write:
        move.l  %d2,-(%sp)
        tst.l   ax_backup
        beq.s   1f
        lea     FMT_WORK,%a0
        lea     ax_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     FMT_BAK,%a0
        lea     ax_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     ax_psrc
        pea     ax_path
        jsr     F_COPY
        lea     12(%sp),%sp
        tst.l   %d0
        bmi.w   8f
        clr.l   ax_backup
1:      | STORE owns the staging buffer. Freeze the bytes covered by the CRC.
        lea     ax_tab,%a0
        lea     ax_stage,%a1
        move.l  #FILE_B/4,%d0
        bsr     ax_longs
        lea     ax_stage,%a0
        move.l  #FILE_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        move.l  %d0,ax_hdr+12
        move.l  #FMAGIC,%d0
        move.l  %d0,ax_hdr
        moveq   #3,%d0
        move.l  %d0,ax_hdr+4
        move.l  #FILE_B,%d0
        move.l  %d0,ax_hdr+8
        lea     FMT_WORK,%a0
        lea     ax_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     ax_path,%a0
        lea     MODE_W,%a1
        lea     ax_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bmi.s   8f
        lea     ax_hdr,%a0             | one write: the header sits right before ax_stage
        move.l  #16+FILE_B,%d0
        jsr     store_fwrite
        subq.l  #1,%d0
        bne.s   7f
        jsr     store_fclose           | the final buffered sectors are written here
        tst.l   %d0
        bmi.s   8f
        moveq   #0,%d0
        bra.s   9f
7:      jsr     store_fclose
8:      addq.l  #1,ax_cnt_ioerr
        moveq   #-1,%d0
9:      move.l  (%sp)+,%d2
        rts

ax_write_if_dirty:
        tst.l   ax_dirty
        beq.s   1f
        tst.l   ax_nowrite
        bne.s   1f
        | An edit during the write must schedule another save.
        clr.l   ax_dirty
        bsr     ax_write
        tst.l   %d0
        beq.s   1f
        moveq   #1,%d0
        move.l  %d0,ax_dirty
1:      rts

| ax_read: d1 = a bank mask -> d0 = 0 those banks read, 1 no file, 2 a file
| with an invalid header, CRC or channel. Version 1 holds values. Version 2
| adds locks and saved Parts. Version 3 adds the project receive channel.
ax_read:
        lea     -12(%sp),%sp
        movem.l %d2-%d3/%a2,(%sp)
        move.l  %d1,%d3
        lea     FMT_WORK,%a0
        lea     ax_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     ax_path,%a0
        lea     MODE_R,%a1
        lea     ax_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bpl.s   1f
        moveq   #1,%d0
        bra.w   9f
1:      lea     ax_hdr,%a0
        moveq   #16,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        lea     ax_hdr,%a0
        move.l  (%a0),%d0
        cmp.l   #FMAGIC,%d0
        bne.w   7f
        move.l  #TAB_B,%d2
        moveq   #1,%d0
        cmp.l   4(%a0),%d0
        beq.s   11f
        move.l  #CHANNEL,%d2
        moveq   #2,%d0
        cmp.l   4(%a0),%d0
        beq.s   11f
        move.l  #FILE_B,%d2
        moveq   #3,%d0
        cmp.l   4(%a0),%d0
        bne.w   7f
11:     cmp.l   8(%a0),%d2
        bne.w   7f
        lea     ax_stage+TAB_B,%a0     | a version 1 file has no locks and no saved Parts
        moveq   #-1,%d0
        move.l  %d2,-(%sp)
        move.l  #(FLAGS-TAB_B)/4,%d2
12:     move.l  %d0,(%a0)+
        subq.l  #1,%d2
        bne.s   12b
        moveq   #16,%d2
13:     clr.l   (%a0)+
        subq.l  #1,%d2
        bne.s   13b
        moveq   #16,%d0
        move.l  %d0,ax_stage+CHANNEL
        move.l  (%sp)+,%d2
        lea     ax_stage,%a0
        move.l  %d2,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        jsr     store_fclose
        lea     ax_stage,%a0
        move.l  %d2,%d0
        moveq   #0,%d1
        jsr     store_crc32
        cmp.l   ax_hdr+12,%d0
        bne.w   6f
        move.l  ax_stage+CHANNEL,%d0
        cmpi.l  #17,%d0
        bhi.w   6f
        moveq   #-1,%d1
        cmp.w   %d1,%d3
        bne.s   14f
        move.l  %d0,ax_channel
14:     moveq   #0,%d2
2:      btst    %d2,%d3
        beq.s   4f
        move.l  %d2,%d0
        lsl.l   #2,%d0
        lea     ax_stage+FLAGS,%a0
        lea     ax_tab+FLAGS,%a1
        move.l  0(%a0,%d0.l),%d1
        move.l  %d1,0(%a1,%d0.l)
        move.l  %d2,%d0
        lsl.l   #7,%d0
        lea     ax_stage,%a0
        adda.l  %d0,%a0
        lea     ax_tab,%a1
        adda.l  %d0,%a1
        moveq   #BANK_B/4,%d1
3:      move.l  SAVED(%a0),%d0
        move.l  %d0,SAVED(%a1)
        move.l  (%a0)+,(%a1)+
        subq.l  #1,%d1
        bne.s   3b
        move.l  %d2,%d0
        bsr     ax_lockbank
        movea.l %a0,%a1
        move.l  %a0,%d0
        sub.l   #ax_tab,%d0
        lea     ax_stage,%a0
        adda.l  %d0,%a0
        move.l  #LOCK_BANK/4,%d1
10:     move.l  SAVED(%a0),%d0
        move.l  %d0,SAVED(%a1)
        move.l  (%a0)+,(%a1)+
        subq.l  #1,%d1
        bne.s   10b
4:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne     2b
        moveq   #0,%d0
        bra.s   9f
7:      jsr     store_fclose
6:      addq.l  #1,ax_cnt_bad
        moveq   #2,%d0
9:      movem.l (%sp),%d2-%d3/%a2
        lea     12(%sp),%sp
        rts

| ax_load: d1 = a bank mask: those banks from auxbus.work; at defaults when it has
| none (a new project, or one saved before the file existed); at defaults and never
| overwritten when it is refused.
ax_load:
        moveq #-1,%d0
        cmp.w %d0,%d1
        bne.s 1f
        moveq #16,%d0
        move.l %d0,ax_channel
1:
        move.l  %d1,ax_mask
        bsr     ax_read
        tst.l   %d0
        beq.s   9f
        move.l  %d0,-(%sp)
        move.l  ax_mask,%d1
        bsr     ax_clear
        move.l  (%sp)+,%d0
        cmpi.l  #2,%d0
        bne.s   9f
        moveq   #1,%d0
        move.l  %d0,ax_nowrite
        moveq   #CLIENT_ID,%d0          | STORE's list: the prompt offers what to do with it
        moveq   #0,%d1
        jsr     store_refuse
9:      rts

| ax_copy: a0 = the source format, a1 = the destination format: one of the
| project's auxbus files copied over the other -> d0 < 0 on an error.
ax_copy:
        move.l  %a1,-(%sp)
        lea     ax_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        move.l  (%sp)+,%a0
        lea     ax_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     ax_psrc
        pea     ax_path
        jsr     F_COPY
        lea     12(%sp),%sp
        rts

| ---- STORE's handlers (modules/store/store.s); each may clobber every register
ax_st_loadall_pre:
        clr.l   ax_backup
        clr.l   ax_nowrite
        clr.l   ax_dirty
        clr.l   ax_needfile
        move.l  #0xffff,%d1
        bra     ax_load

| The power-up: stock restores the current bank from CS1 (fromcs1) and reads
| the others from their files (a masked load without it). ax_tab has no CS1
| copy, so the current bank is added to that masked load's mask: every bank
| comes from auxbus.work.
ax_st_loadmask_pre:                    | d1 = the mask
        move.l  ax_needfile,%d0
        beq.s   1f
        clr.l   ax_needfile
        subq.l  #1,%d0
        moveq   #1,%d2
        lsl.l   %d0,%d2
        or.l    %d2,%d1
1:      bra     ax_load

ax_st_fromcs1:                         | d0 = the bank stock restored from CS1
        and.l   #15,%d0
        addq.l  #1,%d0
        move.l  %d0,ax_needfile
        rts

ax_st_newproj:
        moveq #16,%d0
        move.l %d0,ax_channel
        clr.l   ax_backup
        move.l  #0xffff,%d1
        bsr     ax_clear
        clr.l   ax_nowrite
        clr.l   ax_needfile
        moveq   #1,%d0
        move.l  %d0,ax_dirty
        rts

ax_st_bankw_post:
ax_st_pstore_pre:
        bra     ax_write_if_dirty

ax_st_pstore_post:                     | the project store: auxbus.work -> auxbus.strd
        tst.l   ax_nowrite
        bne.s   1f
        tst.l   ax_dirty
        bne.s   1f
        lea     FMT_WORK,%a0
        lea     FMT_STRD,%a1
        bra     ax_copy
1:      rts

ax_st_preload_post:                    | the project reload: auxbus.strd -> auxbus.work
        lea     FMT_STRD,%a0
        lea     FMT_WORK,%a1
        bsr     ax_copy
        tst.l   %d0
        bmi.s   1f
        clr.l   ax_nowrite
        clr.l   ax_dirty
        move.l  #0xffff,%d1
        bra     ax_load
1:      rts

ax_st_answer:
        tst.l   %d0
        beq.s   9f
        cmpi.l  #2,%d0
        bne.s   1f
        moveq   #1,%d0
        move.l  %d0,ax_backup
1:      clr.l   ax_nowrite
        moveq   #1,%d0
        move.l  %d0,ax_dirty
9:      rts


        .data
        .balign 4
ax_dirty: .long 0
ax_needfile: .long 0
ax_nowrite: .long 0
ax_backup: .long 0
ax_mask: .long 0
ax_cnt_bad: .long 0
ax_cnt_ioerr: .long 0
ax_selects:
        AX_SELECTS
ax_none:
        .fill 12,1,0xff
ax_mix:
        .space 12
ax_clip:
        .fill 24,1,0xff
ax_undo:
        .fill 24,1,0xff
ax_default:
        .rept 4
        AUX_PART
        .endr
ax_tab:
        .rept 64
        AUX_PART
        .endr
ax_locks:
        .fill LOCK_B,1,0xff
        .rept 64                       | SAVED: the values
        AUX_PART
        .endr
        .fill LOCK_B,1,0xff            | SAVED: the locks
        .fill 64,1,0                   | FLAGS
ax_channel: .long 16                  | OFF, 1..16, AUTO
FMT_WORK: .asciz "%s/auxbus.work"
FMT_STRD: .asciz "%s/auxbus.strd"
FMT_BAK: .asciz "%s/auxbus.bak"
MODE_R: .asciz "r"
MODE_W: .asciz "w"
        .section .bss
        .balign 4
ax_hdr: .space 16
ax_stage: .space FILE_B
ax_ctx: .space 4120
ax_path: .space 260
ax_psrc: .space 260
