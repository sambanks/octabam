| ROLLOFF -- FUNC + turn walks per-knob stops.
|
| LOFI2's func_stops.s (#1271) by way of TREMOLO's (#1506), with LOOP
| FILTER's tables: P+0x12a knob handlers (docs/firmware/PARAM_PAGES.md
| section 2), called by the stock knob path 0x40055008 as f(slot, detents,
| value) -> d0, which it clamps. LP has two tables: with LINK on (the current
| track's live lane, page-2 slot 6 of the FX page that is open) it is WDTH
| and walks whole octaves.
|
|   FUNC held (and PERSONALIZE's FUNCTION + ENCODER not disabled): each
|   detent moves to the next stop strictly above / below the current value;
|   past the last stop the value stays.
|   Otherwise: one unit a detent, x7 with the knob pushed (po_knob's form).
|
| Clobbers d0/d1/a0/a1 (C scratch); d2-d4 saved.

        .set    FUNC_HELD, 0x46c7dd26           | nonzero while [FUNCTION] is down
        .set    FUNC_ENC_OFF, 0x800000a0        | PERSONALIZE: DISABLE FUNCTION + ENCODER
        .set    KEY_HELD, 0x46c7d8de+0x10       | + code * 0x18: nonzero while held (PANEL.md)
        .set    PUSH_CODE, 0x38                 | encoder pushes: key codes 0x38..0x3d = A..F
        .set    CUR_TRACK, 0x80000000           | byte: the current track (MIDI.md)
        .set    CUR_PAGE, 0x460d1684            | long: the page, 3 FX1, 4 FX2 (STEP_LOCKS.md)
        .set    LIVE_LANE, 0x80000810           | + 72 * track (PARAM_PAGES.md 5a', 5c)
        .set    LANE_FX1P2, 0x32                | FX1 page 2's six bytes in the lane
        .set    LANE_FX2P2, 0x38                | FX2 page 2's

        .text
        .globl  ro_knob_hp, ro_knob_lp, ro_knob_hdep, ro_knob_ldep

| ---- entries: a0 = the stop table, d1 = the encoder (0..5 = A..F) ----------
ro_knob_lp:                                     | slot 0, A: octaves of width with LINK
        mvz.b   CUR_TRACK,%d0                   | the track, 0..7
        move.l  %d0,%d1
        lsl.l   #3,%d0
        add.l   %d1,%d0                         | * 9 ...
        lsl.l   #3,%d0                          | * 8 = t * 72
        lea     LIVE_LANE,%a1
        adda.l  %d0,%a1                         | the track's live lane
        lea     LANE_FX2P2(%a1),%a1             | FX2 page 2 ...
        moveq   #3,%d1
        cmp.l   CUR_PAGE,%d1
        bne.s   1f
        lea     LANE_FX1P2-LANE_FX2P2(%a1),%a1  | ... or FX1's
1:      lea     ro_st_lp(%pc),%a0
        tst.b   (%a1)                           | LINK (slot 6)
        beq.s   2f
        lea     ro_st_wid(%pc),%a0
2:      moveq   #0,%d1
        bra.s   ro_kn_common
ro_knob_hp:                                     | slot 3, D
        lea     ro_st_hp(%pc),%a0
        moveq   #3,%d1
        bra.s   ro_kn_common
ro_knob_hdep:                                   | slot 4, E
        lea     ro_st_dep(%pc),%a0
        moveq   #4,%d1
        bra.s   ro_kn_common
ro_knob_ldep:                                   | slot 1, B
        lea     ro_st_dep(%pc),%a0
        moveq   #1,%d1
|       fall through

| ---- ro_kn_common(a0 table, d1 encoder; args slot, detents, value) -> d0 ---
ro_kn_common:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  24(%sp),%d0                     | the raw value turned from
        move.l  20(%sp),%d2                     | detents, signed
        tst.l   FUNC_HELD
        beq.s   ro_kn_plain
        tst.l   FUNC_ENC_OFF
        bne.s   ro_kn_plain
        tst.l   %d2
        beq.s   ro_kn_out
        bmi.s   ro_kn_down
| up: the first stop above the value, once a detent
ro_kn_up:
        mvz.b   (%a0),%d3                       | the stop count
        lea     1(%a0),%a1                      | the stops, ascending
ro_kn_u1:
        mvz.b   (%a1)+,%d4
        cmp.l   %d0,%d4
        bgt.s   ro_kn_utake                     | stop > value
        subq.l  #1,%d3
        bne.s   ro_kn_u1
        bra.s   ro_kn_out                       | none above: stay
ro_kn_utake:
        move.l  %d4,%d0
        subq.l  #1,%d2
        bne.s   ro_kn_up
        bra.s   ro_kn_out
| down: the last stop below the value, once a detent
ro_kn_down:
        neg.l   %d2
ro_kn_dn:
        mvz.b   (%a0),%d3
        lea     1(%a0,%d3.l),%a1                | one past the last stop
ro_kn_d1:
        mvz.b   -(%a1),%d4
        cmp.l   %d0,%d4
        blt.s   ro_kn_dtake                     | stop < value
        subq.l  #1,%d3
        bne.s   ro_kn_d1
        bra.s   ro_kn_out                       | none below: stay
ro_kn_dtake:
        move.l  %d4,%d0
        subq.l  #1,%d2
        bne.s   ro_kn_dn
        bra.s   ro_kn_out
| plain: one unit a detent, x7 pushed
ro_kn_plain:
        move.l  %d1,%d3
        addi.l  #PUSH_CODE,%d3                  | the push switch's key code ...
        move.l  %d3,%a1
        add.l   %d3,%d3
        add.l   %a1,%d3                         | * 3 ...
        lsl.l   #3,%d3                          | * 8 = code * 0x18: its key record
        lea     KEY_HELD,%a1
        tst.l   (%a1,%d3.l)
        beq.s   ro_kn_one
        move.l  %d2,%d3                         | pushed: x7
        lsl.l   #3,%d2
        sub.l   %d3,%d2
ro_kn_one:
        add.l   %d2,%d0
ro_kn_out:
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| ---- stop tables: count, then the stops ascending -------------------------
ro_st_hp:                                       | HP: OFF, octaves 19.5 Hz .. 10 kHz, 20 kHz
        .byte   12, 0, 7, 19, 31, 43, 55, 67, 79, 91, 103, 115, 127
ro_st_lp:                                       | LP: the same octaves, OFF
        .byte   11, 7, 19, 31, 43, 55, 67, 79, 91, 103, 115, 127
ro_st_wid:                                      | WDTH: whole octaves, open
        .byte   12, 0, 12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 127
ro_st_dep:                                      | HDEP, LDEP: 0 0.1 0.25 0.5 1 2 3 6 12 24 dB, FULL
        .byte   11, 0, 8, 13, 18, 26, 36, 45, 63, 89, 126, 127
        .align  2
