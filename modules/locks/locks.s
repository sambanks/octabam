
 .macro LK_TRACK reg
 move.l lk_target_override,\reg
 cmpi.l #8,\reg
 bcs .Ltarget\@
 mvzb (CUR_TRACK).l,\reg
.Ltarget\@:
 .endm
.weak hold_locks_record_slide
| LOCKS -- FUNC+UP/DOWN mode id 6. Audio. OKMS40PS YES-edit on core.
| Private lk_bank; locked.work/strd via KITS weaks. Per-track SNAP_VALID.
| Pads audition only. YES held edits LAST_PAD; grey while held. DOWN stock.

        .global lbl_locked
        .global ico_locked
        .global audio_ids_locked
        .global lk_keys
        .global lk_leds
        .global lk_enc
        .global lk_dial_overlay
        .global lk_yes
        .global lk_locked_keys
        .global lk_bank
        .global lk_wipe_bank
        .global OWNED_MASK
        .global READY
        .global SNAP_VALID
        .global PAD_HELD
        .global EDIT_HELD
        .global LAST_PLAYED
        .global LAST_PAD
        .global PREVIEW_ACTIVE
        .global CLIP_VALID
        .extern LKBOOTED
        .extern lk_mark_dirty
        .extern lk_adopt_cur

        .set    MODE,           0x460d16f0
        .set    MIDI_FLAG,      0x80000012
        .set    CUR_TRACK,      0x100b14cc
        .set    VOICE_ON,       0x40005030
        .set    VOICE_MAIL,     0x46c80354
        .set    HELD_MASK,      0x460d1ae4
        .set    PLAYHEAD,       0x460d1794
        .set    LOCK_MAIL,      0x46c7dfda
        .set    PLSTAGE,        0x80001558
        .set    PAGE,           0x460d1684
        .set    LOCKBITS,       0x80001538
        .set    LED_ON,         0x400131a0
        .set    LED_OFF,        0x400131c8
        .set    LED_LEVEL,      0x400135b0
        .set    LED_DIM,        0x40013784
        .set    PAD_IDS,        0x400a76ae
        .set    KEYS_STOCK,     0x400501f4
        .set    KEYS_DONE,      0x400502e6
        .set    LED_TRACKS,     0x4004400e
        .set    LED_OTHER,      0x40044084
        .set    LED_TAIL,       0x400444f2
        .set    ENC_STOCK,      0x40055010
| Audio dial pre-render seam (MIDI uses 0x4004e382; audio bypasses it).
        .set    DIAL_AUD,       0x4004e778
        .set    DIAL_AUD_RESUME,0x4004e780
        .set    MAGIC,          0x4C4B3135
        .set    REC_ON,         0x460d172a
        .set    GRID_REC,       0x460d1736
        .set    ARRANGER,       0x460d1aec
        .set    LIVE_TRIG,      0x40042d1c
        .set    PLOCK_STEP,     0x40042158
        .set    REC_CTX,        0x46c7e956
        .set    LIVE_BASE,      0x80000810
        .set    DSP_BASE,       0x80000a50
        .set    PARAM_PUBLISH,  0x4009da20
        .set    KNOB_HL,        0x46c7d248
        .set    DRAW_KNOBS,     0x4004d948
        .set    YES_STOCK,      0x4005e4d0
        .set    KEYS_COMMON_RESUME, 0x4003173c
        .set    POPUP,          0x4005a2b8
        .set    CLIP_MAGIC,     0x4C4B4342
        .set    HDR_REDRAW,     0x400418e0
        .set    NPADS,          16
        .set    MAXFLAT,        29
        .set    BANK_BYTES,     4096

| Private pad bank (not MSC). pad<<8 | track<<5 | flat. 0xFF = unassigned.
        .balign 16
lk_bank:
        .fill   4096,1,0xff

        .align  2
lbl_locked:
        .asciz  "LOCKS"
        .align  2

ico_locked:
        .long   12, 5, 1, ico_locked_fg, ico_locked_bg
ico_locked_fg:
        .long   0xf8000000,0x88000000,0,0x70000000,0x88000000,0x88000000
        .long   0x70000000,0,0x88000000,0xf8000000,0,0
ico_locked_bg:
        .long 0xf8000000,0xf8000000,0xf8000000,0xf8000000,0xf8000000,0xf8000000
        .long 0xf8000000,0xf8000000,0xf8000000,0xf8000000,0xf8000000,0xf8000000

        .align  2
audio_ids_locked:
        .long   0, 1, 2, 3, 6, 4, 5

lk_ensure:
        movel   (READY).l,%d0
        cmpl    #MAGIC,%d0
        beq     8f
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0,%sp@
        clrl    SNAP_VALID
        lea     OWNED_MASK,%a0
        moveq   #0,%d0
        moveq   #8,%d1
13:     move.l  %d0,(%a0)+
        subq.l  #1,%d1
        bne     13b
        tstl    (LKBOOTED).l
        bne     1f
        bsr     lk_wipe_bank
        bsr     lk_snap
1:      movel   #MAGIC,%d0
        movel   %d0,(READY).l
        lea VOICE_PAD,%a0
        moveq #-1,%d0
        moveq #8,%d1
12:     move.l %d0,(%a0)+
        subq.l #1,%d1
        bne 12b
        clrl    (PAD_HELD).l
        clrl    (EDIT_HELD).l
        clrl    (PREVIEW_ACTIVE).l
        clrl    (CLIP_VALID).l
        lea     LAST_PAD,%a0
        moveq   #-1,%d0
        moveq   #8,%d1
0:      movel   %d0,%a0@+
        subql   #1,%d1
        bne     0b
        lea     LAST_PLAYED,%a0
        moveq   #8,%d1
14:     movel   %d0,(%a0)+
        subq.l  #1,%d1
        bne     14b
        movem.l %sp@,%d0-%d1/%a0
        lea     %sp@(16),%sp
8:      bra     lk_adopt_cur

| Fill lk_bank with 0xFF (empty). Never copy from MSC.
lk_wipe_bank:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0,%sp@
        lea     lk_bank,%a0
        movel   #BANK_BYTES,%d0
        moveq   #-1,%d1
1:      moveb   %d1,%a0@+
        subql   #1,%d0
        bne     1b
        movem.l %sp@,%d0-%d1/%a0
        lea     %sp@(16),%sp
        rts

| [TRIG] @ 0x400501ea: a0 = pad 0..15, d2 = press. Audio only.
lk_keys:
        lea -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        movel %d2,-(%sp)
        movel %a0,-(%sp)
        jsr bl_pad
        addql #8,%sp
        tst.l %d0
        beq 75f
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea 60(%sp),%sp
        jmp KEYS_DONE
75:     moveal #bf_key_try,%a1
        tstl %a1
        beq 70f
        movel %d2,-(%sp)
        movel %a0,-(%sp)
        jsr (%a1)
        addql #8,%sp
        tstl %d0
        beq 70f
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea 60(%sp),%sp
        jmp KEYS_DONE
70:     movem.l (%sp),%d0-%d7/%a0-%a6
        lea 60(%sp),%sp
        bsr     lk_ensure
        tstl    (MIDI_FLAG).l
        bne     lk_keys_stock
        movel   (MODE).l,%d0
        moveq #6,%d1
        cmpl %d0,%d1
        beq lk_fire
lk_keys_stock:
        moveq   #5,%d0
        cmpl    (MODE).l,%d0
        jmp     KEYS_STOCK

lk_fire:
        lea -8(%sp),%sp
        movem.l %d0/%a0,(%sp)
        LK_TRACK %d0
        move.l %d0,-(%sp)
        jsr lk_record_begin
        addq.l #4,%sp
        movem.l (%sp),%d0/%a0
        lea 8(%sp),%sp
        bsr lk_pad_event
        jsr lk_record_end
        jmp KEYS_DONE
lk_pad_event:
        movel   %a0,%d4
        andil   #15,%d4
        tstl    %d2
        beq     lk_audio_off
        LK_TRACK %d3
| An unassigned pad selects an edit target but never steals a playing voice.
| YES audition remains available so the first lock can be created.
        bsr lk_pad_has_lock
        tstl %d1
        bne lk_pad_assigned
        tstl (EDIT_HELD).l
        bne lk_pad_assigned
        bsr lk_remember_pad
        moveq #1,%d0
        lsll %d4,%d0
        orl %d0,(PAD_HELD).l
        orl %d0,lk_silent_held
        rts
lk_pad_assigned:
| Overlapping physical keys still select one monophonic snapshot. Cancel
| the owned audition/retriggers before restoring or applying new values.
        lea VOICE_PAD,%a1
        move.l (%a1,%d3.l*4),%d0
        cmpi.l #-1,%d0
        beq 18f
        move.l %d3,-(%sp)
        jsr 0x40006820
        addq.l #4,%sp
        moveq #1,%d0
        lsl.l %d3,%d0
        not.l %d0
        and.l %d0,HELD_MASK
18:     lea LAST_PLAYED,%a1
        move.l %d4,(%a1,%d3.l*4)
        lea VOICE_PAD,%a1
        move.l %d4,(%a1,%d3.l*4)
        movel lk_silent_held,%d0
        bclr %d4,%d0
        movel %d0,lk_silent_held
        lea (VOICE_MAIL).l,%a1
        moveq #64,%d0
        move.l %d0,(%a1,%d3.l*4)
        bsr lk_clear_stage
        movel %d3,%sp@-
        jsr lk_restore_live_base
        addql #4,%sp
        movel (PREVIEW_ACTIVE).l,%d0
        bclr %d3,%d0
        movel %d0,(PREVIEW_ACTIVE).l
        bsr lk_snap
        bsr     lk_remember_pad
        bsr     lk_hold_on
        bsr     lk_pad_has_lock
        tstl    %d1
        beq     1f
| Locked pad: snap live once; later pads restore baseline first.
        LK_TRACK %d3
        movel   (PREVIEW_ACTIVE).l,%d0
        btst    %d3,%d0
        bne     2f
        bsr     lk_snap
        bra     3f
2:      bsr     lk_restore_snap
        bra     3f
| Empty pad: restore live baseline (locks stick until this).
1:      bsr     lk_to_live
| Record BEFORE apply_row so LIVE_TRIG is not fed staged locks.
3:      LK_TRACK %d3
        bsr     lk_live_trig
        bsr     lk_pad_has_lock
        tstl    %d1
        beq     5f
        bsr     lk_apply_row
5:      pea     -1
        pea     1
        pea     0x1d
        movel   %d3,%sp@-
        jsr     VOICE_ON
        .global lk_voice_ret1
lk_voice_ret1:
        lea     %sp@(16),%sp
        tstl    %d0
        beq     lk_keys_done
        moveq   #1,%d0
        lsll    %d3,%d0
        orl     %d0,(HELD_MASK).l
        tst.l lk_background
        bne lk_keys_done
        movew   (PLAYHEAD).l,%d1
        moveq   #1,%d0
        lsll    %d4,%d0
        orl     %d1,%d0
        movew   %d0,(PLAYHEAD).l
        bra     lk_keys_done

lk_audio_off:
| The group shares a held-pad bitmap, but voice ownership is per track.
| An empty or older pad release must not cut another track/pad's voice.
        movel   (PAD_HELD).l,%d0
        btst    %d4,%d0
        beq     lk_keys_done
        LK_TRACK %d3
        lea     VOICE_PAD,%a0
        cmp.l   (%a0,%d3.l*4),%d4
        beq     16f
        bclr    %d4,%d0
        move.l  %d0,PAD_HELD
        move.l  lk_silent_held,%d0
        bclr    %d4,%d0
        move.l  %d0,lk_silent_held
        rts
16:     moveq #-1,%d0
        move.l %d0,(%a0,%d3.l*4)
        lea     (VOICE_MAIL).l,%a0
        moveq   #0x40,%d0
        movel   %d0,%a0@(0,%d3:l:4)
        moveq   #1,%d0
        lsll    %d3,%d0
        notl    %d0
        andl    %d0,(HELD_MASK).l
        bsr     lk_hold_off
lk_keys_done:
        rts

| d4=pad -> a0 = &lk_bank[pad][track][0]; d3=track
lk_row_base:
lk_row_stock:
        LK_TRACK %d3
        andil   #7,%d3
        movel   %d4,%d0
        andil   #15,%d0
        lsll    #8,%d0
        movel   %d3,%d1
        lsll    #5,%d1
        addl    %d1,%d0
        lea     lk_bank,%a0
        addal   %d0,%a0
        rts

| Stage assigned locks into LOCK_MAIL so VOICE_ON takes them.
| d0-d7/a0-a2 = 44 B frame.
lk_apply_row:
        lea     %sp@(-44),%sp
        movem.l %d0-%d7/%a0-%a2,%sp@
        bsr     lk_row_base
        moveal  %a0,%a1
        bsr     lk_clear_stage
        moveq   #1,%d0
        lsll    %d3,%d0
        orl     %d0,(PREVIEW_ACTIVE).l
        moveq   #0,%d5
1:      cmpil   #MAXFLAT,%d5
        bhi     8f
        mvzb    %a1@(0,%d5:l),%d1
        cmpil   #0xff,%d1
        beq     7f
        cmpil   #0x80,%d1
        bcc     7f
        movel   %d3,%d0
        lsll    #5,%d0
        addl    %d5,%d0
        lea     (LOCK_MAIL).l,%a2
        moveb   %d1,%a2@(0,%d0:l)
        lea     (PLSTAGE).l,%a2
        moveb   %d1,%a2@(0,%d0:l)
        bsr     lk_poke_live
        lea     (LOCKBITS).l,%a2
        moveq   #1,%d6
        lsll    %d5,%d6
        orl     %d6,%a2@(0,%d3:l:4)
        lea     OWNED_MASK,%a2
        orl     %d6,%a2@(0,%d3:l:4)
7:      addql   #1,%d5
        bra     1b
8:      movel   %d3,%sp@-
        jsr     PARAM_PUBLISH
        addql   #4,%sp
        movem.l %sp@,%d0-%d7/%a0-%a2
        lea     %sp@(44),%sp
        rts

| d3=track: LOCK_MAIL + PLSTAGE rows = 0xff, LOCKBITS = 0.
lk_clear_stage:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0,%sp@
        movel   %d3,%d0
        andil   #7,%d0
        lsll    #5,%d0
        lea     (LOCK_MAIL).l,%a0
        addal   %d0,%a0
        moveq   #32,%d0
        moveq   #-1,%d1
0:      moveb   %d1,%a0@+
        subql   #1,%d0
        bne     0b
        movel   %d3,%d0
        andil   #7,%d0
        lsll    #5,%d0
        lea     (PLSTAGE).l,%a0
        addal   %d0,%a0
        moveq   #32,%d0
1:      moveb   %d1,%a0@+
        subql   #1,%d0
        bne     1b
        lea     (LOCKBITS).l,%a0
        movel   %d3,%d0
        andil   #7,%d0
        clrl    %a0@(0,%d0:l:4)
        lea     OWNED_MASK,%a0
        clrl    %a0@(0,%d0:l:4)
        movem.l %sp@,%d0-%d1/%a0
        lea     %sp@(16),%sp
        rts

| SLICES: REC_ON==1 + ctx; freeze row+timestamp; LIVE_TRIG; PLOCK assigned.
| 76 B frame: regs + 32 B immutable row copy (P contract).
lk_live_trig:
        movel   (REC_ON).l,%d0
        moveq   #1,%d1
        cmpl    %d0,%d1
        bne     9f
        tstl    (REC_CTX).l
        beq     9f
        lea     %sp@(-76),%sp
        movem.l %d0-%d7/%a0-%a2,%sp@
        LK_TRACK %d3
        andil   #7,%d3
        movel   (REC_CTX).l,%d7
        tst.l lk_record_active
        beq 15f
        move.l lk_record_stamp,%d7
15:     movel   %sp@(16),%d4
        andil   #15,%d4
        bsr     lk_row_base
        lea     %sp@(44),%a1
        moveq   #7,%d0
0:      movel   %a0@+,%d1
        movel   %d1,%a1@+
        subql   #1,%d0
        bpl     0b
        bsr     lk_clear_stage
        tst.l lk_record_active
        beq 16f
        move.l lk_record_step,%d0
        tst.l %d0
        bpl 17f
        cmp.l lk_record_owner,%d3
        bne 8f
16:     movel   %d7,%sp@-
        movel   %d3,%sp@-
        jsr     LIVE_TRIG
        addql   #8,%sp
        tstl    %d0
        blt     8f
        tst.l lk_record_active
        beq 17f
        move.l %d0,lk_record_step
17:     movel   %d0,%d6
        moveal  #hold_locks_record_slide,%a0
        tstl    %a0
        beq     6f
        movel   %d6,%sp@-
        movel   %d3,%sp@-
        jsr     %a0@
        addql   #8,%sp
6:      lea     %sp@(44),%a2
        moveq   #0,%d5
3:      cmpil   #MAXFLAT,%d5
        bhi     7f
        moveq   #0,%d1
        mvzb    %a2@(0,%d5:l),%d1
        movel   %d7,%sp@-
        movel   %d6,%sp@-
        movel   %d1,%sp@-
        movel   %d5,%sp@-
        movel   %d3,%sp@-
        jsr     PLOCK_STEP
        lea     %sp@(20),%sp
4:      addql   #1,%d5
        bra     3b
7:      jsr HDR_REDRAW
8:      movem.l %sp@,%d0-%d7/%a0-%a2
        lea     %sp@(76),%sp
9:      rts

| Audio dial @ 0x4004e778. a6@(8)=page 0..4 (O fix: not a setup flag).
| Knob = a6@(-104). Grey assigned locks only while YES is held (OKMS40PS).
lk_dial_overlay:
        tstl    (MIDI_FLAG).l
        bne     lk_dial_native
        tstl    (EDIT_HELD).l
        beq     lk_dial_native
        lea     %sp@(-32),%sp
        movem.l %d0-%d4/%d7/%a0-%a1,%sp@
        tstl    (MIDI_FLAG).l
        bne     9f
        movel   (MODE).l,%d1
        moveq   #6,%d0
        cmpl    %d0,%d1
        bne     9f
        tstl    (EDIT_HELD).l
        beq     9f
| Native scene highlighting takes precedence over the private pad overlay.
        tstl    (0x460d1694).l
        bne     9f
lk_overlay_pad:
        bsr     lk_edit_pad
        tstl    %d4
        bmi     9f
        movel   %a6@(8),%d2
        cmpil   #4,%d2
        bhi     9f
        muluw   #6,%d2
        movel   %a6@(-104),%d0
        cmpil   #5,%d0
        bhi     9f
        addl    %d0,%d2
        bsr     lk_row_base
        moveq   #0,%d0
        mvzb    %a0@(0,%d2:l),%d0
        cmpil   #128,%d0
        bcc     1f
        oril    #1,%d5
        movel   %d0,%sp@
        bra     9f
1:      andil   #0xfffffffe,%d5
9:      movem.l %sp@,%d0-%d4/%d7/%a0-%a1
        lea     %sp@(32),%sp
lk_dial_native:
        moveal  %a6@(-32),%a1
        moveal  %a1@(48),%a0
        jmp     DIAL_AUD_RESUME

| YES @ 0x4005e4c8: press/hold edits LAST_PAD; release leaves edit (OKMS40PS).
lk_yes:
        movel   %sp@(4),%d1
        movel   %sp@(8),%d0
        tstl    (MIDI_FLAG).l
        bne     9f
        movel   (MODE).l,%d1
        cmpil   #6,%d1
        bne     8f
lk_yes_allowed:
        tstl    (GRID_REC).l
        bne     8f
        tstl    (ARRANGER).l
        bne     8f
lk_edit_apply:
        lea     %sp@(-60),%sp
        movem.l %d0-%d7/%a0-%a6,%sp@
        tstl    %d0
        beq     1f
        tstl    (EDIT_HELD).l
        bne     2f
        moveq   #1,%d0
        movel   %d0,(EDIT_HELD).l
        LK_TRACK %d3
        bsr lk_to_live
        bsr lk_snap_base
        LK_TRACK %d3
3:      bsr     lk_edit_pad
        tstl    %d4
        bmi     2f
        bsr     lk_pad_has_lock
        tstl    %d1
        beq     2f
        movel (PAD_HELD).l,%d0
        btst %d4,%d0
        beq 2f
        bsr     lk_apply_row
        bra     2f
1:      clrl    (EDIT_HELD).l
        movel PAD_HELD,%d6
        bsr     lk_to_live
        tst.l %d6
        beq 6f
        LK_TRACK %d3
        move.l %d3,-(%sp)
        jsr bl_edit_release
        addq.l #4,%sp
        clr.l PAD_HELD
        clr.l lk_silent_held
6:
2:      bsr     lk_redraw
        movem.l %sp@,%d0-%d7/%a0-%a6
        lea     %sp@(60),%sp
        rts
8:      movel   %sp@(4),%d1
9:      jmp     YES_STOCK

| Do NOT poke SCENE_HELD / scene ASSIGN: midisc dial runs on that for
| audio too and VEC04'd at 0x46c7c758 on pad press (LOCKED1A).
lk_hold_on:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1,%sp@
        moveq   #1,%d0
        lsll    %d4,%d0
        movel   %d0,(PAD_HELD).l
        bsr     lk_redraw
        movem.l %sp@,%d0-%d1
        lea     %sp@(16),%sp
        rts

| Release: keep MSC live values sticky. Live returns only on empty trig.
lk_hold_off:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1,%sp@
        moveq   #1,%d0
        lsll    %d4,%d0
        notl    %d0
        andl    %d0,(PAD_HELD).l
        tstl (EDIT_HELD).l
        beq 7f
| Cancel this audition/retrigger before publishing the restored live baseline.
| Ownership was checked by lk_audio_off; no other pad/track is stopped.
        LK_TRACK %d0
        move.l %d0,-(%sp)
        jsr 0x40006820
        addq.l #4,%sp
        bsr lk_to_live
7:      bsr     lk_redraw
        movem.l %sp@,%d0-%d1
        lea     %sp@(16),%sp
        rts

| Stock encoder path: DRAW_KNOBS(-1) after highlight counter write.
lk_redraw:
        tst.l lk_background
        bne lk_redraw_skip
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0-%a1,%sp@
        pea     -1
        jsr     DRAW_KNOBS
        addql   #4,%sp
        movem.l %sp@,%d0-%d1/%a0-%a1
        lea     %sp@(16),%sp
        rts

| Empty pad: restore snapped live + clear lock staging.
lk_to_live:
        lea     %sp@(-20),%sp
        movem.l %d0-%d3/%a0,%sp@
        LK_TRACK %d3
        movel   (PREVIEW_ACTIVE).l,%d0
        btst    %d3,%d0
        beq     1f
        bsr     lk_restore_snap
        bra     2f
1:      bsr     lk_snap
2:      movel   (PREVIEW_ACTIVE).l,%d0
        bclr    %d3,%d0
        movel   %d0,(PREVIEW_ACTIVE).l
        LK_TRACK %d3
        andil   #7,%d3
        bsr     lk_clear_stage
        movem.l %sp@,%d0-%d3/%a0
        lea     %sp@(20),%sp
        rts

lk_snap_base:
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 LK_TRACK %d2
 move.l %d2,%d0
 lsl.l #5,%d0
 lea SNAP,%a0
 adda.l %d0,%a0
 move.l %a0,-(%sp)
 move.l %d2,-(%sp)
 jsr lk_read_live_base
 addq.l #8,%sp
 moveq #1,%d0
 lsl.l %d2,%d0
 or.l %d0,SNAP_VALID
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 rts

lk_snap:
        lea     %sp@(-20),%sp
        movem.l %d0-%d2/%a0-%a1,%sp@
        LK_TRACK %d2
        movel   #72,%d0
        mulsl   %d2,%d0
        addil   #LIVE_BASE,%d0
        moveal  %d0,%a0
        lea     SNAP,%a1
        movel   %d2,%d0
        lsll    #5,%d0
        addal   %d0,%a1
        moveq   #1,%d0
        lsll    %d2,%d0
        orl     %d0,(SNAP_VALID).l
        moveq   #30,%d0
1:      moveb   %a0@+,%a1@+
        subql   #1,%d0
        bne     1b
        movem.l %sp@,%d0-%d2/%a0-%a1
        lea     %sp@(20),%sp
        rts

lk_restore_snap:
        lea     %sp@(-24),%sp
        movem.l %d0-%d3/%d5/%a0,%sp@
        LK_TRACK %d3
        movel   (SNAP_VALID).l,%d0
        btst    %d3,%d0
        beq     2f
        moveq   #0,%d5
1:      cmpil   #30,%d5
        bcc     2f
        lea     OWNED_MASK,%a0
        movel   %a0@(0,%d3:l:4),%d0
        btst    %d5,%d0
        beq     3f
        lea     SNAP,%a0
        movel   %d3,%d0
        lsll    #5,%d0
        addal   %d0,%a0
        mvzb    %a0@(0,%d5:l),%d1
        bsr     lk_poke_live
3:      addql   #1,%d5
        bra     1b
2:      lea     OWNED_MASK,%a0
        movel   %a0@(0,%d3:l:4),%d0
        notl    %d0
        lea     (LOCKBITS).l,%a0
        andl    %d0,%a0@(0,%d3:l:4)
        movel   %d3,%sp@-
        jsr     PARAM_PUBLISH
        addql   #4,%sp
        movem.l %sp@,%d0-%d3/%d5/%a0
        lea     %sp@(24),%sp
        rts

lk_poke_live:
        lea     %sp@(-16),%sp
        movem.l %d0/%d2/%a0,%sp@
        movel   #72,%d0
        mulsl   %d3,%d0
        addil   #LIVE_BASE,%d0
        addl    %d5,%d0
        moveal  %d0,%a0
        moveb   %d1,%a0@
        movel   %d3,%d0
        lsll    #6,%d0
        movel   %d5,%d2
        lsll    #1,%d2
        addl    %d2,%d0
        addil   #DSP_BASE,%d0
        moveal  %d0,%a0
        movel   %d1,%d0
        andil   #0xff,%d0
        lsll    #8,%d0
        movew   %d0,%a0@
        movem.l %sp@,%d0/%d2/%a0
        lea     %sp@(16),%sp
        rts

lk_flat_from_enc:
        movel   %d5,%d0
        andil   #7,%d0
        cmpil   #5,%d0
        bls     1f
        moveq   #-1,%d0
        rts
1:      movel   (PAGE).l,%d1
        tstl    %d1
        beq     9f
        movel   %d1,%d2
        movel   #6,%d1
        mulsl   %d2,%d1
        addl    %d1,%d0
9:      cmpil   #MAXFLAT,%d0
        bls     8f
        moveq   #-1,%d0
8:      rts

lk_held_pad:
        moveq   #0,%d4
1:      movel   (PAD_HELD).l,%d0
        btst    %d4,%d0
        bne     9f
        addql   #1,%d4
        moveq   #NPADS,%d0
        cmpl    %d4,%d0
        bne     1b
        moveq   #-1,%d4
9:      rts

lk_enc:
        tstl    (MIDI_FLAG).l
        bne     lk_enc_stock
        movel   (MODE).l,%d0
        moveq   #6,%d1
        cmpl    %d0,%d1
        bne lk_enc_stock
        bsr     lk_ensure
        tstl    (EDIT_HELD).l
        bne     lk_enc_lock
        lea     %sp@(-20),%sp
        movem.l %d0-%d3/%a0,%sp@
        bsr     lk_end_preview
        movem.l %sp@,%d0-%d3/%a0
        lea     %sp@(20),%sp
lk_enc_stock:
        lea     %sp@(-48),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        jmp     ENC_STOCK

| YES held: knobs write LAST_PAD for the current track (OKMS40PS).
| No SCENE_HELD (midisc dial unsafe on audio). No MSC pack/dirty.
lk_enc_lock:
        lea     %sp@(-32),%sp
        movem.l %d2-%d7/%a2,%sp@
        movel   %sp@(36),%d5
        movel   %sp@(40),%d6
        movel   %d6,%d0
        bpl     0f
        negl    %d0
0:      cmpil   #127,%d0
        bls     10f
        moveq   #127,%d0
        tstl    %d6
        bpl     11f
        negl    %d0
11:     movel   %d0,%d6
10:     bsr     lk_edit_pad
        tstl    %d4
        bmi     9f
        bsr     lk_flat_from_enc
        tstl    %d0
        bmi     9f
        movel   %d0,%d5
        bsr     lk_row_base
        mvzb    %a0@(0,%d5:l),%d1
        cmpil   #0xff,%d1
        bne     5f
        movel   %d3,%d0
        lsll    #5,%d0
        addl    %d5,%d0
        lea     SNAP,%a2
        mvzb    %a2@(0,%d0:l),%d1
5:      addl    %d6,%d1
        tstl    %d1
        bpl     6f
        moveq   #0,%d1
6:      cmpil   #127,%d1
        bls     7f
        moveq   #127,%d1
7:      moveb   %d1,%a0@(0,%d5:l)
        movel (PAD_HELD).l,%d0
        btst %d4,%d0
        bne 8f
        bsr lk_knob_dirty
        bsr lk_mark_dirty
        bra 9f
8:      movel   %d3,%d0
        lsll    #5,%d0
        addl    %d5,%d0
        lea     (LOCK_MAIL).l,%a2
        moveb   %d1,%a2@(0,%d0:l)
        lea     (PLSTAGE).l,%a2
        moveb   %d1,%a2@(0,%d0:l)
        moveq   #1,%d0
        lsll    %d3,%d0
        orl     %d0,(PREVIEW_ACTIVE).l
        bsr     lk_poke_live
        lea     (LOCKBITS).l,%a2
        moveq   #1,%d0
        lsll    %d5,%d0
        orl     %d0,%a2@(0,%d3:l:4)
        lea     OWNED_MASK,%a2
        orl     %d0,%a2@(0,%d3:l:4)
        movel   %d3,%sp@-
        jsr     PARAM_PUBLISH
        addql   #4,%sp
        bsr     lk_knob_dirty
        bsr     lk_mark_dirty
9:      movem.l %sp@,%d2-%d7/%a2
        lea     %sp@(32),%sp
        rts

| Full 32-bit highlight counter + immediate page redraw (stock path).
lk_knob_dirty:
        lea     %sp@(-16),%sp
        movem.l %d0-%d2/%a0,%sp@
        movel   %d5,%d0
        cmpil   #MAXFLAT,%d0
        bhi     9f
1:      cmpil   #6,%d0
        bcs     2f
        subil   #6,%d0
        bra     1b
2:      muluw   #20,%d0
        lea     (KNOB_HL).l,%a0
        moveq   #0,%d1
        movel   %d1,%a0@(0,%d0:l)
        bsr     lk_redraw
9:      movem.l %sp@,%d0-%d2/%a0
        lea     %sp@(16),%sp
        rts

lk_retrigger:
        lea     %sp@(-28),%sp
        movem.l %d2-%d5/%a0/%a2,%sp@
        bsr     lk_held_pad
        tstl    %d4
        bmi     9f
        bsr     lk_apply_row
        LK_TRACK %d3
        lea     (VOICE_MAIL).l,%a0
        moveq   #0x40,%d0
        movel   %d0,%a0@(0,%d3:l:4)
        pea     -1
        pea     1
        pea     0x1d
        movel   %d3,%sp@-
        jsr     VOICE_ON
        .global lk_voice_ret2
lk_voice_ret2:
        lea     %sp@(16),%sp
9:      movem.l %sp@,%d2-%d5/%a0/%a2
        lea     %sp@(28),%sp
        rts

| d4=pad -> d1=1 if lk_bank has any lock on current track.
| Preserve D3 (LED id); lk_row_base overwrites it with track.
lk_pad_has_lock:
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 LK_TRACK %d0
 move.l %d4,-(%sp)
 move.l %d0,-(%sp)
 jsr bl_has
 addq.l #8,%sp
 move.l %d0,4(%sp)
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 rts

lk_leds:
        lea -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        moveal #bf_led_try,%a1
        tstl %a1
        beq 70f
        jsr (%a1)
        tstl %d0
        beq 70f
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea 60(%sp),%sp
        jmp LED_TAIL
70:     movem.l (%sp),%d0-%d7/%a0-%a6
        lea 60(%sp),%sp
        movel   (MODE).l,%d0
        tstl    (MIDI_FLAG).l
        bne     lk_led_stock_mode
        moveq   #6,%d1
        cmpl    %d0,%d1
        bne     lk_led_stock_mode
        bsr     lk_ensure
        bra     lk_paint
lk_led_stock_mode:
        tstl    %d0
        bne     1f
        jmp     LED_TRACKS
1:      jmp     LED_OTHER

lk_paint:
        lea     (PAD_IDS).l,%a2
        lea     (LED_ON).l,%a4
        lea     (LED_LEVEL).l,%a3
        lea     (LED_DIM).l,%a5
        moveq   #0,%d4
1:      movel   %a2@,%d3
        movel   %d3,%d2
        addql   #1,%d2
        moveq   #NPADS,%d0
        cmpl    %d4,%d0
        bls     5f
        movel   %d3,%sp@-
        jsr     %a4@
        pea     0xf
        movel   %d3,%sp@-
        jsr     %a3@
        movel   %d2,%sp@-
        jsr     %a4@
        pea     0xf
        movel   %d2,%sp@-
        jsr     %a3@
        lea     %sp@(24),%sp
        LK_TRACK %d0
        lea LAST_PLAYED,%a0
        cmp.l (%a0,%d0.l*4),%d4
        beq 3f
        bsr     lk_pad_has_lock
        tstl    %d1
        beq     2f
11:     movel   %d2,%sp@-
        jsr     LED_OFF
        addql   #4,%sp
        bra     3f
2:      movel   %d3,%sp@-
        jsr     LED_OFF
        addql   #4,%sp
        bra     3f
5:      pea     0
        movel   %d3,%sp@-
        jsr     %a3@
        pea     0
        movel   %d2,%sp@-
        jsr     %a3@
        lea     %sp@(16),%sp
        movel   %d3,%sp@-
        jsr     LED_OFF
        addql   #4,%sp
        movel   %d2,%sp@-
        jsr     LED_OFF
        addql   #4,%sp
3:      movew   (PLAYHEAD).l,%d0
        btst    %d4,%d0
        beq     4f
        moveq   #NPADS,%d0
        cmpl    %d4,%d0
        bls     4f
        pea     0xa
        movel   %d3,%sp@-
        jsr     %a5@
        movew   (PLAYHEAD).l,%d1
        moveq   #1,%d0
        lsll    %d4,%d0
        notl    %d0
        andl    %d1,%d0
        movew   %d0,(PLAYHEAD).l
        addql   #8,%sp
4:      addql   #1,%d4
        addql   #4,%a2
        moveq   #16,%d1
        cmpl    %d4,%d1
        bne     1b
        jmp     LED_TAIL

| Common key dispatcher @ 0x40031734: hold+REC/PLAY/STOP copy/clear/paste.
| Press event 1 only. Else stock prologue resume.
lk_locked_keys_base:
        lea     %sp@(-32),%sp
        movem.l %d0-%d4/%a0-%a2,%sp@
        movel   %sp@(36),%d2
| Encoder pushes must be caught before stock scene/CUE routing.
        move.l %d2,%d4
        tst.l 40(%sp)
        bne 92f
        tst.l EDIT_HELD
        beq 93f
        tst.l MIDI_FLAG
        bne 93f
        move.l MODE,%d0
        cmpi.l #6,%d0
        bne 93f
        cmpi.l #56,%d2
        bcs 93f
        cmpi.l #61,%d2
        bls 7f
        bra 93f
92:     bsr lk_push_clear
        tst.l %d0
        bne 7f
93:
        cmpi.l #0x10,%d2
        bcs 91f
        cmpi.l #0x17,%d2
        bhi 91f
        tst.l MIDI_FLAG
        bne 91f
        move.l MODE,%d0
        cmpi.l #6,%d0
        bne 91f
        tst.l EDIT_HELD
        beq 91f
        tst.l 40(%sp)
        beq 7f
        move.l %d2,%d0
        subi.l #0x10,%d0
        move.l %d0,-(%sp)
        jsr 0x40083bf8
        addq.l #4,%sp
        bra 7f
91:
        cmpi.l #0x27,%d2
        bne 76f
        tst.l 40(%sp)
        beq 76f
        tst.l EDIT_HELD
        bne 76f
        tst.l 0x46c7dd26
        bne 76f
        nop
76:     moveal #bf_octave_try,%a1
        tstl %a1
        beq 70f
        movel %sp@(40),%d0
        movel %d0,-(%sp)
        movel %d2,-(%sp)
        jsr (%a1)
        addql #8,%sp
        tstl %d0
        bne 7f
70:     bra lk_clipboard_key
lk_clipboard_key:
        cmpil   #0x27,%d2
        bcs     8f
        cmpil   #0x29,%d2
        bhi     8f
        tstl    (MIDI_FLAG).l
        bne     8f
        movel   (MODE).l,%d0
        cmpil   #6,%d0
        bne     8f
        tstl    (GRID_REC).l
        bne     8f
        tstl    (ARRANGER).l
        bne     8f
        tstl    (PAD_HELD).l
        beq     8f
        movel   %sp@(40),%d0
        cmpil   #1,%d0
        bne     7f
        bsr     lk_held_pad
        tstl    %d4
        bmi     7f
        LK_TRACK %d3
        movel %d3,-(%sp)
        movel %d4,-(%sp)
        movel %d2,-(%sp)
        jsr bl_clip
        lea 12(%sp),%sp
        bsr     lk_row_base
        cmpil   #0x29,%d2
        beq     1f
        cmpil   #0x28,%d2
        beq     2f
        movel   (CLIP_VALID).l,%d0
        cmpil   #CLIP_MAGIC,%d0
        bne     7f
        lea     (CLIPBOARD).l,%a1
        moveq   #7,%d1
3:      movel   %a1@+,%d0
        movel   %d0,%a0@+
        subql   #1,%d1
        bpl     3b
        bra     4f
1:      lea     (CLIPBOARD).l,%a1
        moveq   #7,%d1
5:      movel   %a0@+,%d0
        movel   %d0,%a1@+
        subql   #1,%d1
        bpl     5b
        movel   #CLIP_MAGIC,%d0
        movel   %d0,(CLIP_VALID).l
        lea     msg_copied,%a0
        bra     6f
2:      moveq   #-1,%d0
        moveq   #7,%d1
0:      movel   %d0,%a0@+
        subql   #1,%d1
        bpl     0b
4:      bsr     lk_redraw
        bsr     lk_mark_dirty
        lea     msg_cleared,%a0
        cmpil   #0x28,%d2
        beq     6f
        lea     msg_pasted,%a0
6:      pea     48
        movel   %a0,%sp@-
        jsr     POPUP
        addql   #8,%sp
7:      movem.l %sp@,%d0-%d4/%a0-%a2
        lea     %sp@(32),%sp
        rts
8:      movem.l %sp@,%d0-%d4/%a0-%a2
        lea     %sp@(32),%sp
        lea     %sp@(-16),%sp
        movem.l %d2-%d4/%a2,%sp@
        jmp     KEYS_COMMON_RESUME

msg_copied:
        .asciz  "LOCKS COPIED"
msg_cleared:
        .asciz  "LOCKS CLEARED"
msg_pasted:
        .asciz  "LOCKS PASTED"
        .balign 2


| Pad audition updates the per-track edit target without arming editing.
lk_remember_pad:
        lea     %sp@(-8),%sp
        movem.l %d0/%a0,%sp@
        LK_TRACK %d0
        andil   #7,%d0
        lea     LAST_PAD,%a0
        movel   %d4,%a0@(0,%d0:l:4)
        movem.l %sp@,%d0/%a0
        lea     %sp@(8),%sp
        rts

lk_edit_pad:
        moveq   #-1,%d4
        tstl    (EDIT_HELD).l
        beq     9f
        lea     %sp@(-8),%sp
        movem.l %d0/%a0,%sp@
        LK_TRACK %d0
        andil   #7,%d0
        lea     LAST_PAD,%a0
        movel   %a0@(0,%d0:l:4),%d4
        movem.l %sp@,%d0/%a0
        lea     %sp@(8),%sp
9:      rts

| Drop an owned pad preview without wiping unrelated live edits (OKMS40PT).
lk_end_preview:
        lea     %sp@(-32),%sp
        movem.l %d0-%d3/%d5-%d6/%a0-%a1,%sp@
        LK_TRACK %d3
        andil   #7,%d3
        movel   (PREVIEW_ACTIVE).l,%d0
        btst    %d3,%d0
        beq     9f
        bsr     lk_restore_snap
        lea     OWNED_MASK,%a0
        movel   %a0@(0,%d3:l:4),%d6
        moveq   #0,%d5
1:      btst    %d5,%d6
        beq     2f
        movel   %d3,%d0
        lsll    #5,%d0
        addl    %d5,%d0
        lea     (LOCK_MAIL).l,%a0
        moveq   #-1,%d1
        moveb   %d1,%a0@(0,%d0:l)
        lea     (PLSTAGE).l,%a0
        moveb   %d1,%a0@(0,%d0:l)
2:      addql   #1,%d5
        cmpil   #30,%d5
        bcs     1b
        lea     OWNED_MASK,%a0
        clrl    %a0@(0,%d3:l:4)
        movel   (PREVIEW_ACTIVE).l,%d0
        bclr    %d3,%d0
        movel   %d0,(PREVIEW_ACTIVE).l
9:      movem.l %sp@,%d0-%d3/%d5-%d6/%a0-%a1
        lea     %sp@(32),%sp
        rts

        .section .bss
        .align  4
PAD_HELD:       .space  4
EDIT_HELD:      .space  4
PREVIEW_ACTIVE: .space  4
LAST_PAD:       .space  32
LAST_PLAYED:    .space  32
OWNED_MASK:     .space  32
READY:          .space  4
CLIP_VALID:     .space  4
CLIPBOARD:      .space  32
SNAP_VALID:     .space  4
SNAP:           .space  256

        .text
        .global lk_midi_pad
lk_midi_pad:
        lea -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        bsr lk_ensure
        move.l 64(%sp),%a0
        move.l 68(%sp),%d2
        bsr lk_pad_event
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea 60(%sp),%sp
        rts

 .data
 .balign 4
 .global lk_map_names,lk_map_icons
lk_map_names:
 .long 0x400b6207,0x400b5366,0x400b5370,0x400b6cb9,lbl_locked,0x400b5376,0x400b5381
lk_map_icons:
 .long 0x400d021c,0x400beae6,0x400bea82,0x400bea96,ico_locked,0x400beabe,0x400bead2

 .text
lk_redraw_skip: rts
 .data
 .balign 4
 .global lk_target_override,lk_background
lk_target_override: .long 255
lk_background: .long 0

 .text
 .global lk_record_event
lk_record_event:
 clrl 0x460d1a50
 move.l %d0,-(%sp)
 move.l 0x460d16f0,%d0
 cmpi.l #6,%d0
 bne 1f
2: tst.l 0x80000012
 bne 1f
 move.l (%sp)+,%d0
 jmp 0x40062d1c
1: move.l (%sp)+,%d0
 jmp 0x400625be

.global lk_locked_keys
.set lk_locked_keys,lk_locked_keys_base

.data
.balign 4
lk_silent_held: .long 0

.text
.globl lbl_fold,ico_fold
lbl_fold: .asciz "FOLD"
.balign 2
ico_fold:
 .incbin "out/raw/section_3_MAIN_OS.bin",0xbe6e6,20

.weak bf_key_try,bf_led_try,bf_octave_try

.text
.globl lk_cue_on,lk_cue_off
lk_cue_on:
 tst.l MIDI_FLAG
 bne lk_cue_stock_on
 move.l MODE,%d0
 cmpi.l #6,%d0
 bne lk_cue_stock_on
 tst.l GRID_REC
 bne lk_cue_stock_on
 tst.l ARRANGER
 bne lk_cue_stock_on
 tst.l 0x460d1742
 bne lk_cue_stock_on
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 bsr lk_ensure
 moveq #1,%d0
 bsr lk_edit_apply
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 rts
lk_cue_stock_on:
 moveq #1,%d0
 move.l %d0,0x460d168c
 jmp 0x4004e980
lk_cue_off:
 tst.l EDIT_HELD
 beq lk_cue_stock_off
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 moveq #0,%d0
 bsr lk_edit_apply
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 rts
lk_cue_stock_off:
 clr.l 0x460d168c
 jmp 0x4004e96e

.text
.globl lk_release_one
lk_release_one:
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 move.l lk_target_override,%d7
 move.l 64(%sp),%d3
 move.l %d3,lk_target_override
 bsr lk_to_live
 moveq #1,%d0
 lsl.l %d3,%d0
 not.l %d0
 and.l %d0,HELD_MASK
 lea VOICE_MAIL,%a0
 moveq #0x40,%d0
 move.l %d0,(%a0,%d3.l*4)
 move.l %d3,-(%sp)
 jsr 0x40006820
 addq.l #4,%sp
 move.l %d7,lk_target_override
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 rts

.text
.globl lk_edit_track
lk_edit_track:
 tst.l EDIT_HELD
 beq 9f
 tst.l MIDI_FLAG
 bne 9f
 move.l MODE,%d0
 cmpi.l #6,%d0
 bne 9f
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 LK_TRACK %d3
 move.l %d3,-(%sp)
 jsr bl_owner
 addq.l #4,%sp
 lea LAST_PAD,%a0
 move.l (%a0,%d3.l*4),%d4
 cmpi.l #15,%d4
 bls 1f
 move.l (%a0,%d0.l*4),%d4
 cmpi.l #15,%d4
 bhi 2f
 move.l %d4,(%a0,%d3.l*4)
1: move.l SNAP_VALID,%d0
 btst %d3,%d0
 bne 2f
 bsr lk_snap
2: bsr lk_redraw
 moveq #1,%d0
 move.l %d0,0x46c7c72c
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
9: rts

.data
.balign 4
.globl VOICE_PAD
VOICE_PAD: .long -1,-1,-1,-1,-1,-1,-1,-1

.text
.balign 2
| CUE + encoder push removes just the edited physical track/pad parameter.
.global lk_push_a,lk_push_b,lk_push_clear
lk_push_a:
 move.l %d0,%sp@-
 bsr lk_push_clear
 tst.l %d0
 bne 1f
 move.l %sp@+,%d0
 move.l %d4,%d3
 subi.l #56,%d3
 jmp 0x40053ab0
1: move.l %sp@+,%d0
 jmp 0x40054350
lk_push_b:
 move.l %d0,%sp@-
 bsr lk_push_clear
 tst.l %d0
 bne 1f
 move.l %sp@+,%d0
 move.l %d4,%d3
 subi.l #56,%d3
 jmp 0x400543a4
1: move.l %sp@+,%d0
 jmp 0x40054c52
lk_push_clear:
 lea %sp@(-60),%sp
 movem.l %d0-%d7/%a0-%a6,%sp@
 moveq #0,%d7
 tst.l (MIDI_FLAG).l
 bne 9f
 move.l (MODE).l,%d0
 cmpi.l #6,%d0
 bne 9f
 tst.l EDIT_HELD
 beq 9f
 move.l %d4,%d5
 subi.l #56,%d5
 cmpi.l #5,%d5
 bhi 9f
 bsr lk_ensure
 bsr lk_edit_pad
 tst.l %d4
 bmi 9f
 cmpi.l #15,%d4
 bhi 9f
 bsr lk_flat_from_enc
 tst.l %d0
 bmi 9f
 move.l %d0,%d5
 bsr lk_row_base
 moveq #1,%d7
 mvzb %a0@(0,%d5:l),%d0
 cmpi.l #0xff,%d0
 beq 8f
 moveq #-1,%d0
 move.b %d0,%a0@(0,%d5:l)
 move.l PAD_HELD,%d0
 btst %d4,%d0
 beq 7f
 move.l %d3,%d6
 lsl.l #5,%d6
 add.l %d5,%d6
 lea LOCK_MAIL,%a2
 moveq #-1,%d0
 move.b %d0,%a2@(0,%d6:l)
 lea PLSTAGE,%a2
 moveq #-1,%d0
 move.b %d0,%a2@(0,%d6:l)
 moveq #1,%d0
 lsl.l %d5,%d0
 not.l %d0
 lea LOCKBITS,%a2
 and.l %d0,%a2@(0,%d3:l:4)
 lea OWNED_MASK,%a2
 and.l %d0,%a2@(0,%d3:l:4)
 lea SNAP,%a2
 mvzb %a2@(0,%d6:l),%d1
 bsr lk_poke_live
 move.l %d3,%sp@-
 jsr PARAM_PUBLISH
 addq.l #4,%sp
7:
 bsr lk_mark_dirty
8:
 bsr lk_knob_dirty
9:
 move.l %d7,%sp@
 movem.l %sp@,%d0-%d7/%a0-%a6
 lea %sp@(60),%sp
 rts

| Read stock pointer rows at build time; no Elektron bytes in this source.
.data
.balign 4
.global lks_mode_names
lks_mode_names:
.incbin "out/raw/section_3_MAIN_OS.bin",0xbeb72-0x400,24
.long lbl_locked


.text
.global lk_record_begin,lk_record_end,lk_record_step
lk_record_begin:
 move.l %d0,-(%sp)
 clr.l lk_record_active
 moveq #-1,%d0
 move.l %d0,lk_record_step
 move.l 8(%sp),%d0
 move.l %d0,lk_record_owner
 move.l REC_ON,%d0
 cmpi.l #1,%d0
 bne 1f
 move.l REC_CTX,%d0
 beq 1f
 move.l %d0,lk_record_stamp
 moveq #1,%d0
 move.l %d0,lk_record_active
1: move.l (%sp)+,%d0
 rts
lk_record_end:
 clr.l lk_record_active
 rts
.data
.balign 4
lk_record_active: .long 0
lk_record_stamp: .long 0
lk_record_owner: .long 0
lk_record_step: .long -1
