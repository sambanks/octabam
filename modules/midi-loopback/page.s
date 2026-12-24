/* CHAN press retains the native staged channel commit, then opens routing.
 * A edits DEST. Transport/chromatic input passes through the native modal.
 * Other encoders/pushes cannot accidentally edit staged NOTE SETUP fields.
 */
    .text
    .global lb_channel_press,lb_channel_format,lb_page_open,lb_page_close
    .global lb_page_noop,lb_page_encoder,lb_page_draw,lb_page_win,lb_page_track
    .global lb_dest_format,lb_note_confirm,lb_stage_open,lb_slot_commit
    .global lb_ctrl_at,lb_ctrl_cc1,lb_ctrl_cc2,lb_ctrl_cc3,lb_ctrl_cc4,lb_ctrl_cc5
    .global lb_ctrl_cc6,lb_ctrl_cc7,lb_ctrl_cc8,lb_ctrl_cc9,lb_ctrl_cc10,lb_setup_format
.set CHAN_STAGE, 0x460d5cb4
/* CHAN 17..24 (T1..T8) is stored as CHAN OFF plus the target in the flags
 * byte: commit the stage as OFF, then show the target again. */
lb_channel_press:
    move.l 8(%sp),-(%sp)
    move.l 8(%sp),-(%sp)
    bsr.s lb_slot_commit
    addq.l #8,%sp
    jsr lb_part_sync
    jsr lb_sync
    bra.w lb_page_open
/* Stock's per-slot commit (slot, phase), at the CHAN press and its release:
 * a committing CHAN (slot 0x38, phase 0, not suppressed) goes through
 * lb_note_confirm. */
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
.slot_done:
    jsr lb_part_sync
    tst.l lb_page_win          /* the release commits after ROUTING opened */
    beq.s .slot_drawn
    bsr.w lb_page_draw
.slot_drawn:
    rts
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
lb_page_open:
    tst.l lb_page_win
    bne.w lb_page_close
    moveq #0,%d0
    move.b 0x100b14cc,%d0
    cmpi.l #7,%d0
    bhi.s lb_page_noop
    move.l %d0,lb_page_track
    pea lb_page_close
    pea 5 /* stock modal class, shared with TEMPO/Tuner */
    clr.l -(%sp)
    clr.l -(%sp)
    pea 60
    pea 120
    jsr 0x4005829c
    lea 24(%sp),%sp
    move.l %d0,lb_page_win
    beq.s lb_page_noop
    move.l %d0,-(%sp)
    jsr 0x40056f4c
    addq.l #4,%sp
    pea lb_page_layer
    jsr 0x40031494
    addq.l #4,%sp
    bra.w lb_page_draw
lb_page_noop:
    rts
lb_page_close:
    tst.l lb_page_win
    beq.s lb_page_noop
    pea lb_page_win
    jsr 0x40055db4
    addq.l #4,%sp
    pea lb_page_layer
    jsr 0x4003146c
    addq.l #4,%sp
    jmp 0x40036548 /* redraw NOTE SETUP from current module values */

lb_page_encoder:
    tst.l 4(%sp)
    bne.s lb_page_noop
    move.l %d2,-(%sp)
    move.l 12(%sp),%d1
    cmpi.l #4,%d1
    ble.s .delta_low
    moveq #4,%d1
.delta_low:
    cmpi.l #-4,%d1
    bge.s .delta_apply
    moveq #-4,%d1
.delta_apply:
    pea 1024
    move.l %d1,-(%sp)
    clr.l -(%sp)
    jsr 0x40032510
    lea 12(%sp),%sp
    move.l %d0,%d2
    move.l lb_page_track,%d0
    jsr lb_target_get
    tst.l %d0
    bne.s .delta_target        /* a target track has no DEST to edit */
    move.l lb_page_track,%d0
    jsr lb_dest_get
    add.l %d2,%d0
    bpl.s .delta_max
    moveq #0,%d0
.delta_max:
    cmpi.l #2,%d0
    ble.s .delta_store
    moveq #2,%d0
.delta_store:
    move.l %d0,%d1
    move.l lb_page_track,%d0
    jsr lb_dest_set
.delta_target:
    move.l (%sp)+,%d2
    bra.w lb_page_draw
lb_page_draw:
    lea -44(%sp),%sp
    movem.l %d2-%d3/%a2/%a5,(%sp)
    lea 16(%sp),%a2 /* 28-byte text scratch */
    move.l lb_page_win,%d0
    beq.w .page_draw_done
    move.l %d0,%a5
    lea 36(%a5),%a5
    move.l %a5,-(%sp)
    jsr 0x40035624
    addq.l #4,%sp
    /* Native PLAYBACK selectors: exact count, with our value formatters.
     * ABI: widget(x,y,slot,value,flags,formatter,surface).
     * Full layout, no lock highlight; the modal owns its own surface.
     */
    move.l lb_page_track,%d0
    jsr lb_target_get
    tst.l %d0
    beq.s .page_dest
    move.l %d0,-(%sp)
    pea .page_target
    move.l %a2,-(%sp)
    jsr 0x40013a08
    lea 12(%sp),%sp
    moveq #18,%d0
    moveq #38,%d1
    move.l %a2,%a0
    bsr.w .page_text
    bra.s .page_dest_done
.page_dest:
    move.l lb_page_track,%d0
    jsr lb_dest_get
    move.l %d0,%d1
    moveq #10,%d0
    lea lb_dest_format,%a0
    lea 0x40046d9c,%a1
    bsr.w .page_selector
.page_dest_done:
    bsr.w .page_grid
    move.l lb_page_track,%d0
    addq.l #1,%d0
    move.l %d0,-(%sp)
    pea .page_title
    move.l %a2,-(%sp)
    jsr 0x40013a08
    lea 12(%sp),%sp
    moveq #4,%d0
    moveq #4,%d1
    move.l %a2,%a0
    bsr.w .page_text
    moveq #12,%d0
    moveq #52,%d1
    lea .page_dest_label,%a0
    bsr.w .page_text
    moveq #85,%d0
    moveq #4,%d1
    lea .page_back,%a0
    bsr.w .page_text
    moveq #1,%d0
    move.l %d0,0x46c7c72c
.page_draw_done:
    movem.l (%sp),%d2-%d3/%a2/%a5
    lea 44(%sp),%sp
    rts
.page_grid: /* Stock line/box primitive; six cells above a shared footer. */
    lea -8(%sp),%sp
    movem.l %d2/%a2,(%sp)
    moveq #4,%d2
    lea .page_grid_lines,%a2
.page_grid_line:
    pea 1
    move.l 12(%a2),-(%sp)
    move.l 8(%a2),-(%sp)
    move.l 4(%a2),-(%sp)
    move.l (%a2),-(%sp)
    move.l %a5,-(%sp)
    jsr 0x40012254
    lea 24(%sp),%sp
    lea 16(%a2),%a2
    subq.l #1,%d2
    bne.s .page_grid_line
    movem.l (%sp),%d2/%a2
    lea 8(%sp),%sp
    rts
.page_selector_bottom:
    moveq #13,%d2
    bra.s .page_selector_y
.page_selector: /* d0=x,d1=value,a0=formatter,a1=stock widget,a5=surface */
    moveq #36,%d2
.page_selector_y:
    move.l %a5,-(%sp)
    move.l %a0,-(%sp)
    clr.l -(%sp) /* flags: full widget, no highlight */
    move.l %d1,-(%sp)
    clr.l -(%sp) /* slot is unused by these stock widgets */
    move.l %d2,-(%sp)
    move.l %d0,-(%sp)
    jsr (%a1)
    lea 28(%sp),%sp
    rts
.page_text: /* d0=x,d1=y,a0=string,a5=surface; native C ABI */
    move.l %a0,-(%sp)
    pea -1
    move.l %d1,-(%sp)
    move.l %d0,-(%sp)
    move.l %a5,-(%sp)
    pea 0x400ba876
    jsr 0x40012bd8
    lea 24(%sp),%sp
    rts
lb_dest_format:
    move.l 4(%sp),%a0
    move.l 8(%sp),%d0
    lea .ext,%a1
    cmpi.l #1,%d0
    bne.s .format_both
    lea .int,%a1
    bra.s .format_copy
.format_both:
    cmpi.l #2,%d0
    bne.s .format_copy
    lea .both,%a1
.format_copy:
    move.b (%a1)+,(%a0)+
    bne.s .format_copy
    rts
/* Same CHAN formatter ABI. Stock formats OFF/1..16; append I or B only.
 * Five characters maximum (OFF plus marker), within the native value cell. */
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
    moveq #0,%d0
    move.b 0x100b14cc,%d0
    jsr lb_dest_get
    tst.l %d0
    beq.s .channel_done
.channel_end:
    tst.b (%a2)+
    bne.s .channel_end
    moveq #73,%d1
    cmpi.l #1,%d0
    beq.s .channel_marker
    moveq #66,%d1
.channel_marker:
    move.b %d1,-1(%a2)
    clr.b (%a2)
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
.page_dest_label: .asciz "DEST"
.page_target: .asciz "T%d"
.page_title: .asciz "ROUTING M%d"
.page_back: .asciz "NO:BACK"
.ext: .asciz "EXT"
.int: .asciz "INT"
.both: .asciz "BOTH"
    .balign 4
.page_grid_lines:
    .long 38,12,38,58
    .long 77,12,77,58
    .long 1,35,117,35
    .long 1,12,117,12
lb_page_layer:
    .long 0,lb_page_keys,lb_page_encs,0,0,-1,-1
lb_page_keys:
    /* Track keys inherit stock dispatch: close the modal and select in one press. */
    /* The opening A key's release is consumed; only a new press closes. */
    .irp key,0x31,0x32,0x38,0x22,0x23,0x24,0x25,0x26,0x35
    .byte \key,0
    .long lb_page_close,lb_slot_commit,0,0,0
    .word 0,0
    .endr
    /* Held knob pushes must not commit stock NOTE SETUP values. */
    .irp key,0x39,0x3a,0x3b,0x3c,0x3d
    .byte \key,0
    .long 0,0,0,0,0
    .word 0,0
    .endr
    .byte 0xff,0
    .long 0,0,0,0,0
    .word 0,0
lb_page_encs:
    .irp knob,0,1,2,3,4,5,6
    .byte \knob,0
    .long lb_page_encoder,0,0,0,0
    .endr
    .byte 0xff,0
    .long 0,0,0,0,0
    .balign 4
lb_page_win: .long 0
lb_page_track: .long 0
