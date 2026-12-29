/* NOTE SETUP's CHAN runs OFF, 1..16, then T1..T8. Pressing A on CHAN, its
 * release and YES apply the staged channel as on stock; a T1..T8 value is
 * stored as CHAN OFF plus the target.
 */
    .text
    .global lb_channel_format,lb_note_confirm,lb_stage_open,lb_slot_commit
    .global lb_yes_redraw,lb_yes_compare,lb_hl_applied
    .global lb_ctrl_at,lb_ctrl_cc1,lb_ctrl_cc2,lb_ctrl_cc3,lb_ctrl_cc4,lb_ctrl_cc5
    .global lb_ctrl_cc6,lb_ctrl_cc7,lb_ctrl_cc8,lb_ctrl_cc9,lb_ctrl_cc10,lb_setup_format
.set CHAN_STAGE, 0x460d5cb4
/* Stock's per-slot commit (slot, phase), at the CHAN press and its release:
 * a committing CHAN (slot 0x38, phase 0, not suppressed) goes through
 * lb_note_confirm, which stores 17..24 (T1..T8) as CHAN OFF plus the target
 * in the flags byte; the stage then shows the target again. */
lb_slot_commit:
    move.l 4(%sp),%d0
    cmpi.l #0x38,%d0
    bne.s .slot_stock
    tst.l 8(%sp)
    bne.s .slot_stock
    tst.l 0x46c7d324
    bne.s .slot_stock
    bsr.s lb_note_confirm
    move.l %d0,-(%sp)
    move.l 12(%sp),-(%sp)
    move.l 12(%sp),-(%sp)
    jsr 0x4004ae08
    addq.l #8,%sp
    move.l (%sp)+,%d0
    beq.s .slot_done
    move.l %d0,CHAN_STAGE
    jsr lb_part_sync
    jsr lb_sync
    jmp 0x40036548             /* stock drew the committed OFF: redraw T1..T8 */
.slot_done:
    jsr lb_part_sync
    jmp lb_sync
.slot_stock:
    jmp 0x4004ae08
/* Before a NOTE SETUP commit: write the UI track's target from the CHAN
 * stage and stage CHAN OFF in its place. d0 = the staged T value (17..24)
 * to show again, or 0. Preserves all other registers. */
lb_note_confirm:
    lea -8(%sp),%sp
    movem.l %d1-%d2,(%sp)
    moveq #0,%d1
    move.l CHAN_STAGE,%d2
    cmpi.l #17,%d2
    bcs.s .confirm_set
    cmpi.l #24,%d2
    bhi.s .confirm_keep
    move.l %d2,%d1
    subi.l #16,%d1
    clr.l CHAN_STAGE
.confirm_set:
    moveq #0,%d0
    move.b 0x100b14cc,%d0
    jsr lb_target_set
    move.l %d2,%d0
    tst.l %d1
    bne.s .confirm_done
.confirm_keep:
    moveq #0,%d0
.confirm_done:
    movem.l (%sp),%d1-%d2
    lea 8(%sp),%sp
    rts
/* NOTE SETUP's YES commits every staged value (0x4004af20; STORE's
 * note_confirm runs lb_note_confirm first, which stages CHAN OFF for a
 * target), then redraws (jsr 0x40036548 at 0x4004b008): show the target
 * again first. */
lb_yes_redraw:
    move.l %d0,-(%sp)
    moveq #0,%d0
    move.b 0x100b14cc,%d0
    cmpi.l #7,%d0
    bhi.s .yes_draw
    jsr lb_target_get
    tst.l %d0
    beq.s .yes_draw
    addi.l #16,%d0
    move.l %d0,CHAN_STAGE
.yes_draw:
    move.l (%sp)+,%d0
    jmp 0x40036548
/* 0x4004b00e: stock then compares the old CHAN (d4) with the stage to tell
 * whether CHAN changed. A shown T1..T8 was committed as OFF: compare that. */
lb_yes_compare:
    moveq #0,%d0
    move.b %d4,%d0
    move.l CHAN_STAGE,%d1
    cmpi.l #17,%d1
    bcs.s .yes_same
    cmpi.l #24,%d1
    bhi.s .yes_same
    moveq #0,%d1
.yes_same:
    cmp.l %d1,%d0
    beq.s .yes_kept
    jmp 0x4004b018
.yes_kept:
    jmp 0x4004b01e
/* 0x4003666e, NOTE SETUP redraw: stock reads each field's Part value, and
 * highlights the field (box and inverted label) while the stage differs. A
 * T1..T8 is stored as CHAN OFF plus the target, so CHAN's Part value reads
 * as the T value when the UI track has a target. Replays the displaced
 * read and store; d0 is free after them. */
lb_hl_applied:
    mvz.b (%a0),%d0
    tst.l %d4
    bne.s .hl_store
    tst.l %d0
    bne.s .hl_store
    move.b 0x100b14cc,%d0
    cmpi.l #7,%d0
    bhi.s .hl_off
    jsr lb_target_get
    tst.l %d0
    beq.s .hl_store
    addi.l #16,%d0
    bra.s .hl_store
.hl_off:
    moveq #0,%d0
.hl_store:
    move.l %d0,48(%sp)
    jmp 0x40036674
/* 0x4005991c, NOTE SETUP open after the stage is built: a target shows as
 * CHAN T1..T8. Replays the displaced pea. */
lb_stage_open:
    move.l %d0,-(%sp)
    moveq #0,%d0
    move.b 0x100b14cc,%d0
    cmpi.l #7,%d0
    bhi.s .stage_done
    jsr lb_target_get
    tst.l %d0
    beq.s .stage_done
    addi.l #16,%d0
    move.l %d0,CHAN_STAGE
.stage_done:
    move.l (%sp)+,%d0
    pea 0x400bc60a
    jmp 0x40059922
/* Same CHAN formatter ABI. Stock formats OFF/1..16; 17..24 are T1..T8. */
lb_channel_format:
    move.l %a2,-(%sp)
    move.l 8(%sp),%a2
    move.l 12(%sp),%d0
    subi.l #17,%d0
    cmpi.l #7,%d0
    bhi.s .channel_stock
    addq.l #1,%d0
    move.l %d0,-(%sp)
    pea .page_target
    move.l %a2,-(%sp)
    jsr 0x40013a08
    lea 12(%sp),%sp
    bra.s .channel_done
.channel_stock:
    move.l 12(%sp),-(%sp)
    move.l %a2,-(%sp)
    jsr 0x4003c770
    addq.l #8,%sp
.channel_done:
    move.l (%sp)+,%a2
    rts
/* The CTRL pages' value formatters, fmt(buf, value), on a T1..T8 track:
 * AT, and a CC that stock applies to every audio track or CC MAP takes
 * (not in lb_target_ccs), show "--": nothing of theirs reaches the target.
 * PB and the per-track CCs show as stock. d1 = the control (1 AT, 2..11
 * CC1..CC10), a1 = stock's formatter for the slot. */
lb_ctrl_at:
    moveq #1,%d1
    move.l #0x4003c62c,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc1:
    moveq #2,%d1
    move.l #0x4003c5b8,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc2:
    moveq #3,%d1
    move.l #0x4003c544,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc3:
    moveq #4,%d1
    move.l #0x4003c4d0,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc4:
    moveq #5,%d1
    move.l #0x4003c45c,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc5:
    moveq #6,%d1
    move.l #0x4003c3e4,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc6:
    moveq #7,%d1
    move.l #0x4003c36c,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc7:
    moveq #8,%d1
    move.l #0x4003c2f8,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc8:
    moveq #9,%d1
    move.l #0x4003c284,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc9:
    moveq #10,%d1
    move.l #0x4003c20c,%a1
    bra.w .ctrl_fmt
lb_ctrl_cc10:
    moveq #11,%d1
    move.l #0x4003c194,%a1
    bra.w .ctrl_fmt
.ctrl_fmt:
    lea -12(%sp),%sp
    movem.l %d2-%d3/%a2,(%sp)
    move.l %a1,%a2
    move.l %d1,%d3
    moveq #0,%d0
    move.b 0x100b14cc,%d0
    jsr lb_target_get
    tst.l %d0
    beq.s .ctrl_stock
    cmpi.l #1,%d3
    beq.s .ctrl_dash
    jsr store_part_ui_context
    move.l %d0,%d1
    moveq #0,%d0
    move.b 0x100b14cc,%d0
    moveq #18,%d2              /* CC1..CC10's numbers: MIDI SETUP fields 20..29 */
    add.l %d3,%d2
    jsr store_part_midi_read
    tst.l %d0
    bmi.s .ctrl_stock
    cmpi.l #127,%d0
    bhi.s .ctrl_dash
    move.l %d0,%d1
    lsr.l #3,%d1
    lea lb_target_ccs,%a0
    move.b (%a0,%d1.l),%d1
    andi.l #7,%d0
    btst %d0,%d1
    bne.s .ctrl_stock
.ctrl_dash:
    pea .ctrl_none
    move.l 20(%sp),-(%sp)
    jsr 0x40013a08
    addq.l #8,%sp
    movem.l (%sp),%d2-%d3/%a2
    lea 12(%sp),%sp
    rts
.ctrl_stock:
    move.l %a2,%a1
    movem.l (%sp),%d2-%d3/%a2
    lea 12(%sp),%sp
    jmp (%a1)

/* NOTE SETUP's BANK, SBNK and PROG formatter (stock 0x4003b928): "--" on a
 * T1..T8 track, whose bank and program changes reach no one. */
lb_setup_format:
    moveq #0,%d0
    move.b 0x100b14cc,%d0
    jsr lb_target_get
    tst.l %d0
    beq.s 1f
    pea .ctrl_none
    move.l 8(%sp),-(%sp)
    jsr 0x40013a08
    addq.l #8,%sp
    rts
1:  jmp 0x4003b928
.ctrl_none: .asciz "--"
.page_target: .asciz "T%d"
