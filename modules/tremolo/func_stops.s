| TREMOLO -- FUNC + turn walks per-knob stops (20 Dec 2026).
|
| VIBRATO's and LOFI2's func_stops.s, with TREMOLO's tables: the P+0x12a
| knob handlers (docs/firmware/PARAM_PAGES.md section 2), called by the stock
| knob path 0x40055008 as f(slot, detents, value) -> d0, which it clamps.
| One entry per knob, each naming its stop table and its encoder.
|
| SPD picks its table on each turn, as LOFI2's FREQ does: SYNC (page 2 slot
| 8, byte +2 of the open page's page-2 block in the current track's live
| lane) at 2 or 3 (CLK, CTRG) walks the 14 division boundaries; FREE and
| TRIG walk octaves in Hz.
|
|   FUNC held (and PERSONALIZE's FUNCTION + ENCODER not disabled): each
|   detent moves to the next stop strictly above / below the current
|   value; past the last stop the value stays.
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
        .globl  tm_knob_spd, tm_knob_dep, tm_knob_slew, tm_knob_wid, tm_knob_skew, tm_knob_sph

| ---- entries: a0 = the stop table, d1 = the encoder (0..5 = A..F) ----------
tm_knob_spd:                                    | slot 0, A: divisions in CLK/CTRG, else octaves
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
1:      lea     tm_st_hz(%pc),%a0
        mvz.b   2(%a1),%d1                      | SYNC (slot 8): 2 CLK, 3 CTRG
        subq.l  #2,%d1
        bmi.s   2f
        lea     tm_st_div(%pc),%a0
2:      moveq   #0,%d1
        bra.s   tm_kn_common
tm_knob_dep:                                    | slot 1, B
        lea     tm_st_dep(%pc),%a0
        moveq   #1,%d1
        bra.s   tm_kn_common
tm_knob_slew:                                   | slot 2, C
        lea     tm_st_q5(%pc),%a0
        moveq   #2,%d1
        bra.s   tm_kn_common
tm_knob_wid:                                    | slot 3, D
        lea     tm_st_q5(%pc),%a0
        moveq   #3,%d1
        bra.s   tm_kn_common
tm_knob_sph:                                    | slot 5, F: eighths of a cycle, as SKEW's
        lea     tm_st_skew(%pc),%a0
        moveq   #5,%d1
        bra.s   tm_kn_common
tm_knob_skew:                                   | slot 4, E
        lea     tm_st_skew(%pc),%a0
        moveq   #4,%d1
|       fall through

| ---- tm_kn_common(a0 table, d1 encoder; args slot, detents, value) -> d0 ---
tm_kn_common:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  24(%sp),%d0                     | the raw value turned from
        move.l  20(%sp),%d2                     | detents, signed
        tst.l   FUNC_HELD
        beq.s   tm_kn_plain
        tst.l   FUNC_ENC_OFF
        bne.s   tm_kn_plain
        tst.l   %d2
        beq.s   tm_kn_out
        bmi.s   tm_kn_down
| up: the first stop above the value, once a detent
tm_kn_up:
        mvz.b   (%a0),%d3                       | the stop count
        lea     1(%a0),%a1                      | the stops, ascending
tm_kn_u1:
        mvz.b   (%a1)+,%d4
        cmp.l   %d0,%d4
        bgt.s   tm_kn_utake                     | stop > value
        subq.l  #1,%d3
        bne.s   tm_kn_u1
        bra.s   tm_kn_out                       | none above: stay
tm_kn_utake:
        move.l  %d4,%d0
        subq.l  #1,%d2
        bne.s   tm_kn_up
        bra.s   tm_kn_out
| down: the last stop below the value, once a detent
tm_kn_down:
        neg.l   %d2
tm_kn_dn:
        mvz.b   (%a0),%d3
        lea     1(%a0,%d3.l),%a1                | one past the last stop
tm_kn_d1:
        mvz.b   -(%a1),%d4
        cmp.l   %d0,%d4
        blt.s   tm_kn_dtake                     | stop < value
        subq.l  #1,%d3
        bne.s   tm_kn_d1
        bra.s   tm_kn_out                       | none below: stay
tm_kn_dtake:
        move.l  %d4,%d0
        subq.l  #1,%d2
        bne.s   tm_kn_dn
        bra.s   tm_kn_out
| plain: one unit a detent, x7 pushed
tm_kn_plain:
        move.l  %d1,%d3
        addi.l  #PUSH_CODE,%d3                  | the push switch's key code ...
        move.l  %d3,%a1
        add.l   %d3,%d3
        add.l   %a1,%d3                         | * 3 ...
        lsl.l   #3,%d3                          | * 8 = code * 0x18: its key record
        lea     KEY_HELD,%a1
        tst.l   (%a1,%d3.l)
        beq.s   tm_kn_one
        move.l  %d2,%d3                         | pushed: x7
        lsl.l   #3,%d2
        sub.l   %d3,%d2
tm_kn_one:
        add.l   %d2,%d0
tm_kn_out:
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| ---- stop tables: count, then the stops ascending -------------------------
tm_st_hz:                                       | SPD octaves: 0.125 0.25 0.5 1 2 4 8 16 Hz
        .byte   8, 0, 18, 36, 54, 73, 91, 109, 127
tm_st_div:                                      | SPD in CLK: each division's first value
        .byte   14, 0, 10, 19, 28, 37, 46, 55, 64, 74, 83, 92, 101, 110, 119
tm_st_dep:                                      | DEP: dips of 0 1 3 6 12 24 dB, silence
        .byte   7, 0, 38, 63, 85, 106, 122, 127
tm_st_q5:                                       | SLEW: quarters; WID: 0 45 90 135 180 deg
        .byte   5, 0, 32, 64, 96, 127
tm_st_skew:                                     | SKEW: eighths, 64 even; SPH: 45 deg steps
        .byte   9, 0, 16, 32, 48, 64, 80, 96, 112, 127
        .align  2
