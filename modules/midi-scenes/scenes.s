| MIDI SCENES -- scene locks for the eight MIDI tracks, phase 1.
|
| Original author of the behaviour: bkkbrls-del (midisc, MIDISC2.1). This
| file is a fresh GNU-as write-up of what his image does at the stock sites
| below, measured against it under the port (tools/verify/verify_scenes.py);
| none of his code or data is copied or linked.
|
| Stock keeps scene locks for the audio tracks only (Part +0x662: 16 scenes x
| 8 tracks x 32 B). The tests of 0x80000012 (MIDI track mode) in the scene
| hold, the encoder press and the lock-offset paths send MIDI mode away from
| them. This unit adds a second table, MSC, with the same shape:
|
|     MSC[scene << 8 | track << 5 | flat],  0xff = no lock
|
| flat = MIDI page * 6 + knob (NOTE 0, LFO 1, ARP 2, CTRL1 3, CTRL2 4;
| flats 0..29). Phase 1 keeps MSC, the scene clipboard and the mix state in
| this unit's DRAM and writes nothing to a Part, a bank file or CS1. MSC is
| one table: the Part window it belongs to is the displayed Part
| (0x100b14cf) and a Part change does not swap it (phase 2).
|
| Sites (all stock addresses; the manifest holds the bytes they replace):
|
|   B1  0x400534ce 0x40052ece  scene A / B held, encoder turned: the value
|                              goes to MSC, the mix runs at the current XF
|   B2  0x4004e348             knob readout: the held scene's lock
|   B3  0x40053a9e 0x40054392  scene held, encoder pressed: the lock cleared
|   B4  0x40034754 0x4003493e  lock LEDs scan MSC (the empty-scan branches
|       0x40034764 0x40034950  are removed, the scene-block base is MSC)
|   B5  0x40031f44             scene pad lit when MSC holds a lock for it
|   B6  0x400343bc 0x400343e8  per-track and per-page lock offsets
|       0x4003445e 0x4003448e
|   B7  0x4003f3a2 0x40061e78  XF: the locked parameters morph between the
|       0x40062c32             two scenes and go out as CCs
|   B8  0x40052a10 0x40052ae0  scene pad press / assign: mix at the XF
|   --  0x4004d93c 0x4004d91c  FUNC + SCENE A / B (mute): mix without the
|                              muted scene (not in MIDISC2.1)
|   B11 (the mix)              track t reads and writes only track t's rows
|   B29 0x40062f24 0x40062fbe  CLEAR / COPY / PASTE SCENE rows
|       0x40062e3c
|   B30 0x400434ca             encoder press, MIDI mode: overlay refresh
|       0x40055670             MIDI key with a scene held: the lock view
|                              of the new mode (not in MIDISC2.1)
|
| B9 (scene pad release) is stock's own sequence at 0x40054cb6..0x40054cd2
| and needs no site. Not here: B10, B12..B28, B31..B33.
|
| Registers at the sites follow what the stock functions leave free: the
| hold, press and pad functions save d2-d7/a2.. in their prologues, so the
| hooks may use d0-d7/a0-a1 once their own arguments are read.

        .set    PARTSZ,         0x18b2          | one Part in the bank window
        .set    BANK0,          0x400e21e0      | bank 0's RAM base
        .set    BANKSZ,         0x9b340         | one bank
        .set    SCHED,          0x800065b8      | long: 1 while the sequencer schedules
        .set    PLAY_BANK,      0x800065bd      | byte: the playing pattern's bank
        .set    PLAY_PTN,       0x800065be      | byte: the playing pattern
        .set    ENG_BANK,       0x80001828      | byte: the engine's playing bank
        .set    ENG_PART,       0x80001829      | byte: the engine's playing Part
        .set    PTN_STRIDE,     0x8ed8          | one pattern in a bank
        .set    PTN_PART,       0x8e57          | pattern: its Part byte
        .set    Q_BANK,         0x46c7a9c6      | bytes: bank of each queued pattern
        .set    Q_PART,         0x46c77c1a      | bytes: Part of each queued pattern
        .set    SCENE_ASSIGN,   0x8ed90         | bank: scene A id, scene B id (0xff = none)
        .set    PART_LIVE,      0x8f162         | bank: MIDI track params, 32 B per track
        .set    MIDI_MODE,      0x80000012      | long: nonzero in MIDI track mode
        .set    SCENE_HELD,     0x460d169c      | long: 1 scene A held, 2 scene B held
        .set    SCENE_VIEW,     0x460d1694      | long: the audio lock view, 1 scene A, 2 scene B, 0 none
        .set    PAGE_MODE,      0x460d1684      | long: 0 NOTE .. 4 CTRL2
        .set    XF_RAM,         0x460d16c8      | long: crossfader position
        .set    SCENE_A_OFF,    0x80000006      | byte: nonzero, scene A muted (FUNC + SCENE A)
        .set    SCENE_B_OFF,    0x80000007      | byte: scene B muted
        .set    PART_DISP,      0x100b14cf      | byte: displayed Part
        .set    TRACK_DISP,     0x100b14cc      | byte: displayed track
        .set    BANK_PTR,       0x46c82456      | long: current bank's RAM base
        .set    REC,            0x46c76dc0      | MIDI track records, 0x44 B each
        .set    REC_STRIDE,     0x44
        .set    LOCK_MASK,      0x8000664e      | u32 per track: bit = param locked by the playing step
        .set    LANE,           0x46c76fe0      | per track, 32 B: the values the sequencer's CC loop sends
        .set    CCSENT,         0x46c76000      | per channel, 4 longs: bit = CC number already handled this tick
        .set    CCCACHE,        0x46c76100      | per channel, 128 B: the last CC value sent
        .set    MSGBUF,         0x400d8082      | the three-byte CC message the MIDI routine builds
        .set    MIDI_TX,        0x40010bc8      | (3, buffer): queue a MIDI message
        .set    CC_TX,          0x4009eec8      | (track, flat, value, quiet): MIDI-track emitter
        .set    TX_COUNT,       0x400b967c      | long: bytes waiting in the MIDI OUT ring
        .set    TX_ROOM,        24              | the fader's sends wait while the ring holds this many (7.7 ms of DIN)
        .set    TIMER,          0x40031a0c      | (period, callback) -> slot, -1 = none free; a tick is ~8 ms
        .set    TIMER_CB,       0x460d5a30      | the timer slots' callback fields, 16 B apart (0 = free)
        .set    UI_OVERLAY,     0x4004d948      | (-1): redraws the knob overlay
        .set    PRESS_UI,       0x400418e0      | the stock encoder-press refresh
        .set    CLIPBOARD_TYPE, 0x460d0ffa      | long: 0x10 = a scene is on the clipboard
        .set    NOLOCK,         0xff
        .set    ST_VALID,       0               | scn_state long: a mix has run
        .set    ST_XF,          4               | scn_state long: the XF position it mixed
        .set    ST_DUE,         8               | scn_state long: a mix is due (the target or the tables changed)

        .text
        .globl  scn_hold_a, scn_hold_b, scn_dial, scn_enc_a, scn_enc_b
        .globl  scn_taddi, scn_paddi, scn_pad, scn_press, scn_done
        .globl  scn_morph, scn_mute_a, scn_mute_b, scn_xf1, scn_xf2, scn_clear, scn_copy, scn_paste
        .globl  scn_qrec, scn_qcommit, scn_switch, scn_step, scn_evt, scn_pwrite, scn_invalidate
        .globl  scn_snap1, scn_snap2, scn_ccnote
        .globl  scn_lib, scn_clip, scn_state
        .globl  scn_st_loadall_pre, scn_st_loadmask_pre, scn_st_newproj, scn_st_bankw_post
        .globl  scn_st_pstore_pre, scn_st_pstore_post, scn_st_preload_post, scn_st_tocs1
        .globl  scn_st_fromcs1, scn_st_partclear, scn_slot_ptr, scn_slot_changed
        .globl  scn_st_loadall_post, scn_st_loadmask_post
        .extern store_path, store_fopen, store_fread, store_fwrite, store_fclose, store_crc32, store_refuse
        .globl  scn_st_answer

| ===================================================== B1: hold + turn ====

| 0x400534ce, 0x40052ece: `tstl 0x80000012 / bne bail` in the scene-hold
| function (d3 = knob 0..5, d6 = signed delta). Audio mode continues at
| the stock instruction after the test.
scn_hold_a:
        tstl    MIDI_MODE
        beq.s   1f
        moveq   #0,%d0                  | scene A
        bsr.w   hold_store
        tstl    %d0
        beq.s   2f
        jmp     0x40053a36              | stock epilogue: redraw, return
2:      jmp     0x40053a5c              | no scene assigned: return
1:      jmp     0x400534d8

scn_hold_b:
        tstl    MIDI_MODE
        beq.s   1f
        moveq   #1,%d0                  | scene B
        bsr.w   hold_store
        tstl    %d0
        beq.s   2f
        jmp     0x40053464
2:      jmp     0x4005348c
1:      jmp     0x40052ed8

| hold_store: d0 = 0 / 1 (scene A / B), d3 = knob, d6 = delta. The held
| scene's lock for the displayed track and the knob becomes (its value, or
| the Part's unlocked value when it had none) + delta, clamped; the mix runs.
| Returns d0 = 1, or 0 when the Part has no scene assigned to that key.
| Clobbers d1-d2, d4-d5, a0-a1.
hold_store:
        bsr.w   row_offset              | d1 = MSC offset of the row, -1 = none
        tstl    %d1
        bmi.s   8f
        bsr.w   flat_of_knob            | d5 = flat; keeps d1
        addl    %d5,%d1
        bsr.w   msc_a0
        lea     %a0@(0,%d1:l),%a1       | a1 -> the lock
        mvzb    %a1@,%d1
        cmpil   #NOLOCK,%d1
        bne.s   2f
        bsr.w   part_value              | d1 = the Part's unlocked value
2:      addl    %d6,%d1
        bsr.w   clamp                   | d1 = 0..127, the ARP limits
        moveb   %d1,%a1@
        bsr.w   msc_edited
        bsr.w   mix
        moveq   #1,%d0
        rts
8:      moveq   #0,%d0
        rts

| flat_of_knob: d5 = (PAGE_MODE * 6 + d3) & 31. Clobbers d0.
flat_of_knob:
        movel   PAGE_MODE,%d0
        movel   %d0,%d5
        lsll    #3,%d5
        addl    %d0,%d0
        subl    %d0,%d5
        addl    %d3,%d5
        andil   #31,%d5
        rts

| part_window: a0 = the displayed Part's window in the current bank.
| Clobbers d0-d1.
part_window:
        mvzb    PART_DISP,%d0
        movel   #PARTSZ,%d1
        mulsl   %d1,%d0
        moveal  BANK_PTR,%a0
        addal   %d0,%a0
        rts

| row_offset: d0 = 0 / 1 (scene A / B) -> d1 = (scene << 8) + (displayed
| track << 5), the offset of that scene's row for the displayed track in
| MSC; d1 = -1 when the Part has no scene assigned to that key.
| Clobbers d0, a0.
row_offset:
        movel   %d0,%sp@-
        bsr.w   part_window             | clobbers d0-d1
        movel   %sp@+,%d1
        addal   #SCENE_ASSIGN,%a0
        mvzb    %a0@(0,%d1:l),%d0
        cmpil   #NOLOCK,%d0
        bne.s   1f
        moveq   #-1,%d1
        rts
1:      andil   #15,%d0
        lsll    #8,%d0
        mvzb    TRACK_DISP,%d1
        andil   #7,%d1
        lsll    #5,%d1
        addl    %d0,%d1
        rts

| part_value: d1 = the displayed Part's unlocked value for the displayed
| track and flat d5 (Part +0x3e2, 32 B per MIDI track). Clobbers d0, a0.
part_value:
        bsr.w   part_window
        addal   #PART_LIVE,%a0
        mvzb    TRACK_DISP,%d0
        andil   #7,%d0
        lsll    #5,%d0
        addl    %d5,%d0
        mvzb    %a0@(0,%d0:l),%d1
        rts

| clamp: d1 (signed) -> 0..127; on the ARP page (2) the knobs LEG, MODE, SPD,
| RNGE (flats 13..16) stop at 1, 6, 95, 7. d5 = flat. Clobbers d0, d2.
clamp:
        tstl    %d1
        bpl.s   1f
        moveq   #0,%d1
        rts
1:      movel   PAGE_MODE,%d0
        cmpil   #2,%d0
        bne.s   5f
        movel   %d5,%d0
        subil   #12,%d0                 | knob on the ARP page
        moveq   #1,%d2
        cmpil   #1,%d0
        beq.s   4f
        moveq   #6,%d2
        cmpil   #2,%d0
        beq.s   4f
        moveq   #95,%d2
        cmpil   #3,%d0
        beq.s   4f
        moveq   #7,%d2
        cmpil   #4,%d0
        bne.s   5f
4:      cmpl    %d2,%d1
        bls.s   9f
        movel   %d2,%d1
9:      rts
5:      cmpil   #128,%d1
        bcs.s   9b
        moveq   #127,%d1
        rts

| ======================================================= B2: the readout ====

| 0x4004e348, in the knob readout (d5 = flags, a4 = knob 0..5): with a scene
| held and a lock stored for the knob, the readout shows that lock (d5 bit 0
| set, d0 = value); otherwise stock's own value computation.
scn_dial:
        movel   SCENE_HELD,%d0
        beq.s   live
        cmpil   #2,%d0
        bhi.s   live
        movel   %d1,%sp@-
        movel   %d2,%sp@-
        movel   %d3,%sp@-
        movel   %a0,%sp@-
        movel   %a1,%sp@-
        subql   #1,%d0                  | 0 = A, 1 = B
        bsr.w   row_offset
        tstl    %d1
        bmi.s   miss
        movel   PAGE_MODE,%d2
        movel   %d2,%d0
        lsll    #3,%d0
        addl    %d2,%d2
        subl    %d2,%d0                 | page * 6
        addl    %a4,%d0                 | + knob
        addl    %d0,%d1
        bsr.w   msc_a0
        mvzb    %a0@(0,%d1:l),%d0
        cmpil   #NOLOCK,%d0
        beq.s   miss
        cmpil   #128,%d0
        bcc.s   miss
        moveq   #1,%d1
        orl     %d1,%d5
        moveal  %sp@+,%a1
        moveal  %sp@+,%a0
        movel   %sp@+,%d3
        movel   %sp@+,%d2
        movel   %sp@+,%d1
        jmp     0x4004e382
miss:   moveal  %sp@+,%a1
        moveal  %sp@+,%a0
        movel   %sp@+,%d3
        movel   %sp@+,%d2
        movel   %sp@+,%d1
live:   mvzb    TRACK_DISP,%d0          | the displaced stock sequence
        movel   PAGE_MODE,%d2
        mvzb    PART_DISP,%d1
        lsll    #5,%d0
        movel   #PARTSZ,%d3
        mulsl   %d3,%d1
        addl    %d1,%d0
        movel   %d2,%d1
        lsll    #3,%d1
        addl    %d2,%d2
        subl    %d2,%d1
        addl    %d1,%d0
        addl    BANK_PTR,%d0
        addl    %a4,%d0
        moveal  %d0,%a0
        addal   #PART_LIVE,%a0
        mvzb    %a0@,%d0
        jmp     0x4004e382

| ===================================================== B3: encoder press ====

| 0x40053a9e, 0x40054392: `tstl 0x80000012 / bne bail` in the encoder-press
| functions (d4 = event code, 56..61 = encoder 1..6). In MIDI mode they
| return to the stock bail address; with a scene held the press first
| clears that knob's lock.
scn_enc_a:
        tstl    MIDI_MODE
        beq.s   1f
        movel   SCENE_HELD,%d0
        beq.s   2f
        bsr.w   unlock
2:      jmp     0x40054350
1:      jmp     0x40053aa8

scn_enc_b:
        tstl    MIDI_MODE
        beq.s   1f
        movel   SCENE_HELD,%d0
        beq.s   2f
        bsr.w   unlock
2:      jmp     0x40054c52
1:      jmp     0x4005439c

| unlock: d4 = event code. The held scene's lock for the displayed track
| and encoder d4 - 56 becomes "none", the mix runs, the overlay redraws.
| Preserves every register.
unlock:
        lea     %sp@(-28),%sp
        movem.l %d0-%d3/%d5/%a0-%a1,%sp@
        movel   %d4,%d3
        subil   #56,%d3
        cmpil   #5,%d3
        bhi.s   9f
        bsr.w   flat_of_knob            | d5
        movel   SCENE_HELD,%d0
        subql   #1,%d0                  | 0 = A, 1 = B
        bsr.w   row_offset
        tstl    %d1
        bmi.s   9f
        addl    %d5,%d1
        bsr.w   msc_a0
        moveq   #-1,%d0                  | 0xff in the byte
        moveb   %d0,%a0@(0,%d1:l)
        bsr.w   msc_edited
        bsr.w   mix
        pea     0xffffffff
        jsr     UI_OVERLAY
        addql   #4,%sp
9:      movem.l %sp@,%d0-%d3/%d5/%a0-%a1
        lea     %sp@(28),%sp
        rts

| ============================================== B4, B6: lock LEDs, offsets ====

| 0x400343e8, 0x40034764, 0x40034950 (d0) and 0x4003448e (d1): `addil
| #0x8f3e2,Dn` turns a window-relative scene-block offset into an address.
| In MIDI mode the base becomes MSC. d0 / d1 are the address the stock
| code built from the bank, the displayed Part and the scene / track
| offset; those two terms come off and MSC goes on.
scn_taddi:
        tstl    MIDI_MODE
        beq.s   1f
        movel   %d1,%sp@-
        movel   %d2,%sp@-
        mvzb    PART_DISP,%d1
        movel   #PARTSZ,%d2
        mulsl   %d1,%d2
        subl    %d2,%d0
        movel   BANK_PTR,%d1
        subl    %d1,%d0
        movel   %a0,%sp@-
        bsr.w   msc_a0
        addl    %a0,%d0
        moveal  %sp@+,%a0
        movel   %sp@+,%d2
        movel   %sp@+,%d1
        rts
1:      addil   #0x8f3e2,%d0
        rts

scn_paddi:
        tstl    MIDI_MODE
        beq.s   1f
        movel   %d0,%sp@-
        movel   %d2,%sp@-
        mvzb    PART_DISP,%d0
        movel   #PARTSZ,%d2
        mulsl   %d0,%d2
        subl    %d2,%d1
        movel   BANK_PTR,%d0
        subl    %d0,%d1
        movel   %a0,%sp@-
        bsr.w   msc_a0
        addl    %a0,%d1
        moveal  %sp@+,%a0
        movel   %sp@+,%d2
        movel   %sp@+,%d0
        rts
1:      addil   #0x8f3e2,%d1
        rts

| ============================================================ B5: pad ====

| 0x40031f44: the pad-has-locks function's prologue (`lea sp@(-28),sp /
| moveml d2-d7/a2,sp@`), argument = scene. Any lock in MSC[scene] lights the
| pad in every mode; none continues with stock's audio check.
scn_pad:
        lea     %sp@(-28),%sp
        movem.l %d2-%d7/%a2,%sp@
        movel   %sp@(32),%d0
        andil   #15,%d0
        lsll    #8,%d0
        bsr.w   msc_a0
        addal   %d0,%a0
        movel   #256,%d1
1:      mvzb    %a0@,%d0
        cmpil   #NOLOCK,%d0
        bne.s   2f
        addql   #1,%a0
        subql   #1,%d1
        bne.s   1b
        movel   %sp@(32),%d0
        jmp     0x40031f4c
2:      moveq   #1,%d0
        movem.l %sp@,%d2-%d7/%a2
        lea     %sp@(28),%sp
        rts

| ================================================ B8, B30: scene keys ====

| 0x400434ca: `jsr 0x400418e0 / movel sp@+,d2` after a scene key sets
| SCENE_HELD. In MIDI mode the knob overlay is redrawn.
scn_press:
        jsr     PRESS_UI
        tstl    MIDI_MODE
        beq.s   1f
        pea     0xffffffff
        jsr     UI_OVERLAY
        addql   #4,%sp
1:      movel   %sp@+,%d2
        jmp     0x4007e8d8

| 0x40055670: `jmp 0x4007e998`, the MIDI key handler's tail (0x40055548:
| the mode long flipped, the page redrawn). A scene press on the audio side
| sets SCENE_VIEW to the held scene (stock 0x40054c80 / 0x40054c5c, which
| return at once in MIDI mode) and the lock cells and the XLV header read
| it; nothing else sets it, so a scene pressed on the MIDI side and held
| across MIDI drew the audio page with no locks (stock does the same). With
| a scene held the view becomes what a fresh press leaves in the new mode:
| the held scene on the audio side, 0 on the MIDI side; the overlay redraws.
scn_mkey:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0-%a1,%sp@
        movel   SCENE_HELD,%d0
        beq.s   9f
        tstl    MIDI_MODE
        beq.s   1f
        moveq   #0,%d0
1:      movel   %d0,SCENE_VIEW
        pea     0xffffffff
        jsr     UI_OVERLAY
        addql   #4,%sp
9:      movem.l %sp@,%d0-%d1/%a0-%a1
        lea     %sp@(16),%sp
        jmp     0x4007e998

| 0x40052a10, 0x40052ae0: `jmp 0x4007e8d8` at the end of the scene recall
| paths: the mix at the current XF, in any mode.
scn_done:
        bsr.w   mix
        jmp     0x4007e8d8

| ================================================================ B7: XF ====

| 0x40061e78: after the panel handler's CC 48 out (`jsr 0x40033e3c`).
scn_xf1:
        bsr.w   mix_fader
        mvs.b   0x8000004a,%d0
        jmp     0x40061e7e

| 0x40062c32: after the second XF publish.
scn_xf2:
        bsr.w   mix_fader
        mvz.b   0x80000003,%d0
        jmp     0x40062c38

| 0x4004d93c / 0x4004d91c: FUNC + SCENE A / B, the mute toggle's battery-backed
| copy (0x100b14d2 / d3). The mix leaves a muted scene out: mix now, so the
| scene's locks go (or come back) without waiting for the fader.
scn_mute_a:
        moveb   %d0,0x100b14d2
        bsr.w   mix
        jmp     0x4004d942

scn_mute_b:
        moveb   %d0,0x100b14d3
        bsr.w   mix
        jmp     0x4004d922

| 0x4003f3a2: `jmp 0x4003577c`, the tail of the audio morph. Once a mix has
| run, an XF position it has not mixed yet is mixed. d0 is live here.
scn_morph:
        movel   %d0,%sp@-
        tstl    scn_state+ST_VALID
        beq.s   1f
        movel   XF_RAM,%d0
        cmpl    scn_state+ST_XF,%d0
        beq.s   1f
        bsr.w   mix_fader
1:      movel   %sp@+,%d0
        jmp     0x4003577c

| mix: for each MIDI track t and flat f the value at the XF position x is
|
|     lock A, lock B   -> (A, B), the unlocked side (no lock) reading the
|                         Part's value
|     one lock         -> that lock on its end; the Part's value on the other
|     none             -> the Part's value (record written, nothing sent)
|
| A scene muted with FUNC + SCENE counts as no scene (stock's audio morph
| does the same); with both muted every flat takes the Part's value.
|
| v = A at weight 0, B at weight 127, A + ((B - A) * w >> 7) between, with
| w = 127 - (x & 127). Scenes A and B are the displayed Part's assignments.
| v & 127 goes to the track record REC + 0x44 t + f; when it changed, the
| stock emitter sends it (CC_TX caches per CC number). Flats 18..29 also
| lose bit f of the track's lock-mask long. Preserves every register.
|
| mix_fader is the mix for a fader move: a changed value is not sent but
| marked in scn_pend, and scn_drain sends what the MIDI OUT ring has room for.
| a5 = 1 there, 0 in mix.
mix_fader:
        lea     %sp@(-56),%sp
        movem.l %d0-%d7/%a0-%a5,%sp@
        lea     1,%a5
        bra.s   mix_go
mix:
        lea     %sp@(-56),%sp
        movem.l %d0-%d7/%a0-%a5,%sp@
        subal   %a5,%a5
mix_go:
        bsr.w   follow
        movel   scn_pbi,%d0
        cmpil   #15,%d0
        bhi.w   mix_out
        tstl    scn_state+ST_DUE
        beq.s   1f
        bsr.w   ctx_reset
1:      movel   #BANKSZ,%d1
        mulsl   %d1,%d0
        addil   #BANK0,%d0
        moveal  %d0,%a0
        movel   scn_pp,%d0
        movel   #PARTSZ,%d1
        mulsl   %d1,%d0
        addal   %d0,%a0                 | a0 = the mix Part's window
        moveal  %a0,%a4
        addal   #PART_LIVE,%a4          | a4 -> its unlocked values, 32 B per track
        addal   #SCENE_ASSIGN,%a0
        subal   %a2,%a2                 | a2 = scene A's rows, 0 = no scene
        mvzb    %a0@,%d0
        cmpil   #NOLOCK,%d0
        beq.s   1f
        andil   #15,%d0
        lsll    #8,%d0
        movel   %a0,%sp@-
        bsr.w   msc_mix
        moveal  %a0,%a2
        moveal  %sp@+,%a0
        addal   %d0,%a2
1:      subal   %a3,%a3                 | a3 = scene B's rows
        mvzb    %a0@(1),%d0
        cmpil   #NOLOCK,%d0
        beq.s   2f
        andil   #15,%d0
        lsll    #8,%d0
        movel   %a0,%sp@-
        bsr.w   msc_mix
        moveal  %a0,%a3
        moveal  %sp@+,%a0
        addal   %d0,%a3
2:      tstb    SCENE_A_OFF             | a scene muted with FUNC + SCENE is no side, as on the audio
        beq.s   3f                      | tracks; both muted leave every flat to the Part's value
        subal   %a2,%a2
3:      tstb    SCENE_B_OFF
        beq.s   4f
        subal   %a3,%a3
4:      movel   XF_RAM,%d5
        andil   #127,%d5
        moveq   #127,%d0
        subl    %d5,%d0
        movel   %d0,%d5                 | d5 = w
        lea     scn_snap:l,%a1
        movel   scn_only,%d6            | d6 = track: all of them, or only the one a trig played on
        beq.s   1f
        subql   #1,%d6
1:
mix_track:
        moveq   #0,%d7                  | d7 = flat
mix_flat:
        movel   %d6,%d0
        lsll    #5,%d0
        addl    %d7,%d0                 | d0 = t * 32 + f
        movel   #NOLOCK,%d3             | d3 = lock A
        movel   %a2,%d1
        beq.s   3f
        mvzb    %a2@(0,%d0:l),%d3
3:      movel   #NOLOCK,%d4             | d4 = lock B
        movel   %a3,%d1
        beq.s   4f
        mvzb    %a3@(0,%d0:l),%d4
4:      cmpil   #NOLOCK,%d3
        bne.s   5f
        cmpil   #NOLOCK,%d4
        beq.w   mix_free
5:      cmpil   #NOLOCK,%d3
        bne.s   6f
        mvzb    %a1@(0,%d0:l),%d3       | A unlocked: the trig snapshot, else the Part's value
        cmpil   #NOLOCK,%d3
        bne.s   6f
        mvzb    %a4@(0,%d0:l),%d3
6:      cmpil   #NOLOCK,%d4
        bne.s   7f
        mvzb    %a1@(0,%d0:l),%d4
        cmpil   #NOLOCK,%d4
        bne.s   7f
        mvzb    %a4@(0,%d0:l),%d4
7:      movel   %d3,%d2
        tstl    %d5
        beq.s   8f                      | the A end
        movel   %d4,%d2
        cmpil   #127,%d5
        beq.s   8f                      | the B end
        subl    %d3,%d2
        mulsl   %d5,%d2
        asrl    #7,%d2
        addl    %d3,%d2
        moveq   #1,%d3                  | between the ends
        bra.s   9f
8:      moveq   #0,%d3
9:      andil   #127,%d2
        movel   #REC_STRIDE,%d1
        mulsl   %d6,%d1
        addl    %d7,%d1
        lea     REC,%a0
        addal   %d1,%a0                 | a0 -> the record's byte
        mvzb    %a0@,%d1
        moveb   %d2,%a0@
        tstl    %d3
        beq.s   mix_send
        lea     scn_sdirty:l,%a0
        tstb    %a0@(0,%d6:l)
        bne.w   mix_ctl                 | between the ends, a trig playing: the CC loop sends it
mix_send:
        cmpl    %d2,%d1
        beq.w   mix_ctl
        movel   %a5,%d0
        beq.s   1f
        cmpil   #18,%d7                 | a fader move: marked, and sent by scn_drain (flats 0..17 send nothing)
        bcs.s   mix_ctl
        movel   %d6,%d0
        lsll    #5,%d0
        addl    %d7,%d0
        lea     scn_pend:l,%a0
        moveq   #1,%d1
        moveb   %d1,%a0@(0,%d0:l)
        bra.s   mix_ctl
1:      clrl    %sp@-                   | CC_TX (track, flat, value, 0)
        movel   %d2,%sp@-
        movel   %d7,%sp@-
        movel   %d6,%sp@-
        jsr     CC_TX
        lea     %sp@(16),%sp
        lea     scn_snap:l,%a1          | CC_TX saves d2-d7/a2-a5 only: a1 comes back clobbered
        bra.s   mix_ctl
mix_free:                               | no lock on either side
        tstl    scn_only
        bne.w   mix_next                | the track a trig played on: its values stay
        lea     scn_sdirty:l,%a0
        tstb    %a0@(0,%d6:l)
        beq.s   1f
        movel   %d6,%d1                 | a trig plays: a flat its step locks is left alone
        lsll    #2,%d1
        moveal  %d1,%a0
        addal   #LOCK_MASK,%a0
        movel   %a0@,%d1
        btst    %d7,%d1
        bne.w   mix_next
1:      mvzb    %a4@(0,%d0:l),%d2
        andil   #127,%d2
        movel   #REC_STRIDE,%d1
        mulsl   %d6,%d1
        addl    %d7,%d1
        lea     REC,%a0
        addal   %d1,%a0
        mvzb    %a0@,%d1                | octabam: MIDISC 2.1 sends nothing here (#1096)
        moveb   %d2,%a0@
        bra.w   mix_send                | a value a lock left behind returns to the Part's
mix_ctl:
        cmpil   #18,%d7
        bcs.s   mix_next
        movel   %d6,%d0
        lsll    #2,%d0
        moveal  %d0,%a0
        addal   #LOCK_MASK,%a0
        moveq   #1,%d0
        lsll    %d7,%d0
        notl    %d0
        andl    %d0,%a0@
mix_next:
        addql   #1,%d7
        cmpil   #30,%d7
        bcs.w   mix_flat
        tstl    scn_only
        bne.s   mix_out
        addql   #1,%d6
        cmpil   #8,%d6
        bcs.w   mix_track
        lea     scn_state:l,%a0
        moveq   #1,%d0
        movel   %d0,%a0@(ST_VALID)
        clrl    %a0@(ST_DUE)
        movel   XF_RAM,%d0
        movel   %d0,%a0@(ST_XF)
mix_out:
        movel   %a5,%d0
        beq.s   1f
        bsr.w   scn_drain
        tstl    %d0
        beq.s   1f
        bsr.w   pend_arm
1:      movem.l %sp@,%d0-%d7/%a0-%a5
        lea     %sp@(56),%sp
        rts

| =============================================== the fader's MIDI sends ====

| DIN carries one CC in 0.64 ms (running status), so eight CCs that follow the
| fader are 5 ms of wire a step, and a quick move queued every step's values in
| the MIDI OUT ring: the receiver trailed the fader, and a note waited behind
| them. scn_pend holds one byte per track and flat (t << 5 | f, f = 18..29),
| nonzero = the record's value is not sent yet. scn_drain sends them, in turn
| from where it last stopped, while the ring holds under TX_ROOM bytes; a soft
| timer (scn_tick, the task that handles the fader) goes on until none is
| left. The value sent is the record's at that moment: the newest. A slow move
| sends every value, a quick one skips some, and the last one always goes out.
| CC_TX sends nothing for a value it has already sent, so a mark whose value
| went out another way (a knob, a trig) costs nothing.

| scn_drain: d0 = 1 when marks are left, else 0. Clobbers d0-d3/a0-a2.
scn_drain:
        lea     scn_pend:l,%a2
        movel   scn_pcur,%d2
        moveq   #96,%d3                 | 8 tracks x flats 18..29
1:      tstb    %a2@(0,%d2:l)
        beq.s   2f
        movel   TX_COUNT,%d0
        cmpil   #TX_ROOM,%d0
        bcc.s   8f
        bsr.s   pend_send
2:      addql   #1,%d2
        moveq   #31,%d0
        andl    %d2,%d0
        cmpil   #30,%d0
        bne.s   3f
        moveq   #20,%d0                 | past flat 29: the next track's flat 18
        addl    %d0,%d2
        andil   #255,%d2
3:      subql   #1,%d3
        bne.s   1b
        movel   %d2,scn_pcur
        moveq   #0,%d0
        rts
8:      movel   %d2,scn_pcur
        moveq   #1,%d0
        rts

| pend_send: d2 = t << 5 | f, a2 = scn_pend. A marked value is unmarked and sent, under
| the interrupt mask the stock sender takes, so a trig (the sequencer's task) comes
| before or after it, never between. Clobbers d0-d1/a0-a1.
pend_send:
        movew   %sr,%d0
        movel   %d0,%sp@-
        movew   #0x2600,%sr
        tstb    %a2@(0,%d2:l)
        beq.s   9f
        clrb    %a2@(0,%d2:l)
        movel   %d2,%d1
        lsrl    #5,%d1                  | t
        movel   #REC_STRIDE,%d0
        mulsl   %d1,%d0
        lea     REC,%a0
        addal   %d0,%a0
        moveq   #31,%d0
        andl    %d2,%d0                 | f
        clrl    %sp@-                   | CC_TX (track, flat, value, 0)
        moveal  %d1,%a1
        mvzb    %a0@(0,%d0:l),%d1
        movel   %d1,%sp@-
        movel   %d0,%sp@-
        movel   %a1,%sp@-
        jsr     CC_TX
        lea     %sp@(16),%sp
9:      movel   %sp@+,%d0
        movew   %d0,%sr
        rts

| pend_track: d5 = track. Its marked values go out now, whatever the ring holds: a trig
| is about to play and its own values and its note come after the fader's. Clobbers
| d0-d3/a0-a2.
pend_track:
        lea     scn_pend:l,%a2
        movel   %d5,%d2
        lsll    #5,%d2
        moveq   #18,%d0
        addl    %d0,%d2
        moveq   #12,%d3
1:      tstb    %a2@(0,%d2:l)
        beq.s   2f
        bsr.s   pend_send
2:      addql   #1,%d2
        subql   #1,%d3
        bne.s   1b
        rts

| pend_arm: scn_tick runs on the next timer tick, unless it is already due. The slot is
| ours only while it holds scn_tick. With no slot free everything is sent now.
| Clobbers d0-d3/d5/a0-a2.
pend_arm:
        movel   scn_slot,%d0
        bmi.s   1f
        lsll    #4,%d0
        lea     TIMER_CB,%a0
        movel   %a0@(0,%d0:l),%d0
        cmpil   #scn_tick,%d0
        beq.s   9f
1:      pea     scn_tick
        pea     1
        jsr     TIMER
        addql   #8,%sp
        movel   %d0,scn_slot
        bpl.s   9f
        moveq   #7,%d5
2:      bsr.s   pend_track
        subql   #1,%d5
        bpl.s   2b
9:      rts

| scn_tick: the soft timer's callback, every tick while marks are left. It frees its
| slot by clearing the callback field, as its last step (TRAPS.md trap-timer-callback,
| trap-timer-slot-reuse).
scn_tick:
        lea     %sp@(-12),%sp
        movem.l %d2-%d3/%a2,%sp@
        bsr.w   scn_drain
        tstl    %d0
        bne.s   1f
        movel   scn_slot,%d0
        lsll    #4,%d0
        lea     TIMER_CB,%a0
        clrl    %a0@(0,%d0:l)
1:      movem.l %sp@,%d2-%d3/%a2
        lea     %sp@(12),%sp
        rts

| ====================================== B10, B16-B18, B28: the mix Part ====

| The mix runs on the target Part: the displayed Part while the sequencer is
| not scheduling, the Part of the pattern that plays while it is (that
| pattern's Part byte). scn_pbi (bank index, 0xff = none) and scn_pp (Part)
| hold it. A change, a pattern switch, a Part event or a table change makes a
| mix due (ST_DUE); ensure runs it.

| set_target: d0 = bank index, d1 = Part. Keeps every register.
set_target:
        cmpl    scn_pbi,%d0
        bne.s   1f
        cmpl    scn_pp,%d1
        beq.s   9f
1:      movel   %d0,scn_pbi
        movel   %d1,scn_pp
        mov3ql  #1,scn_state+ST_DUE
9:      rts

| scn_invalidate: a mix is due. Keeps every register.
scn_invalidate:
        mov3ql  #1,scn_state+ST_DUE
        rts

| pattern_part: d0 = the playing pattern's bank, d1 = its Part; d0 = -1 when
| the sequencer's bytes are out of range. Clobbers a0.
pattern_part:
        mvzb    PLAY_BANK,%d0
        cmpil   #15,%d0
        bhi.s   8f
        movel   %d0,%sp@-
        movel   #BANKSZ,%d1
        mulsl   %d1,%d0
        addil   #BANK0,%d0
        moveal  %d0,%a0
        mvzb    PLAY_PTN,%d1
        cmpil   #15,%d1
        bhi.s   7f
        movel   #PTN_STRIDE,%d0
        mulsl   %d1,%d0
        addal   %d0,%a0
        addal   #PTN_PART,%a0
        mvzb    %a0@,%d1
        cmpil   #3,%d1
        bhi.s   7f
        movel   %sp@+,%d0
        rts
7:      addql   #4,%sp
8:      moveq   #-1,%d0
        rts

| follow: not scheduling, the target is the displayed Part; scheduling, it
| stays where it is until a switch or a queued pattern's first step moves it,
| and is taken from the playing pattern when it is still none. Keeps every register.
follow:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   %a0,%sp@-
        movel   SCHED,%d0
        cmpil   #1,%d0
        beq.s   1f
        clrl    scn_pnd
        mvzb    CUR_BANK,%d0
        andil   #15,%d0
        mvzb    PART_DISP,%d1
        andil   #3,%d1
        bsr.w   set_target
        bra.s   9f
1:      movel   scn_pbi,%d0
        cmpil   #15,%d0
        bls.s   9f
        bsr.w   pattern_part
        tstl    %d0
        bmi.s   9f
        bsr.w   set_target
9:      moveal  %sp@+,%a0
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        rts

| ensure: the mix is run when one is due. Keeps every register.
ensure:
        bsr.w   follow
        tstl    scn_state+ST_DUE
        beq.s   9f
        bsr.w   mix
9:      rts

| 0x400a3c2a: move.l d0,0x46c76aae in the sequencer tick (d0 = the time of the
| queued pattern's first step, a2 = its queue index). A queued pattern whose
| Part is not the target waits as pending until that step.
scn_qrec:
        movel   %d0,0x46c76aae
        lea     %sp@(-24),%sp
        movem.l %d0-%d3/%a0-%a1,%sp@
        movel   %a2,%d3
        cmpil   #23,%d3
        bhi.s   9f
        lea     Q_BANK:l,%a0
        mvzb    %a0@(0,%d3:l),%d1
        cmpil   #15,%d1
        bhi.s   9f
        lea     Q_PART:l,%a0
        mvzb    %a0@(0,%d3:l),%d2
        cmpil   #3,%d2
        bhi.s   9f
        cmpl    scn_pbi,%d1
        bne.s   1f
        cmpl    scn_pp,%d2
        beq.s   9f
1:      tstl    scn_pnd
        beq.s   2f
        cmpl    scn_pnd_b,%d1
        bne.s   2f
        cmpl    scn_pnd_p,%d2
        bne.s   2f
        movel   %d0,%d3
        subl    scn_pnd_t,%d3
        bpl.s   9f                      | already pending for an earlier step
2:      movel   %d0,scn_pnd_t
        movel   %d1,scn_pnd_b
        movel   %d2,scn_pnd_p
        mov3ql  #1,scn_pnd
9:      movem.l %sp@,%d0-%d3/%a0-%a1
        lea     %sp@(24),%sp
        jmp     0x400a3c30

| 0x400a169a: lea 0x46c77b66,%a1 in the sequencer's step routine (sp@(140) = the
| step time). The pending Part becomes the target at its first step; the
| mix follows at once.
scn_qcommit:
        lea     0x46c77b66,%a1
        tstl    scn_pnd
        bne.s   1f
        jmp     0x400a16a0
1:      movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   scn_pnd_t,%d0
        subl    %sp@(148),%d0           | the step time: 140, two pushes
        bpl.s   9f
        clrl    scn_pnd
        movel   scn_pnd_b,%d0
        movel   scn_pnd_p,%d1
        bsr.w   set_target
        bsr.w   ensure
9:      movel   %sp@+,%d1
        movel   %sp@+,%d0
        jmp     0x400a16a0

| 0x400a44f4 (12 bytes): lea 0x80006634,%a1; move.l (a1),0x8000662c in the
| pattern switch tick. The new pattern's Part is the target at once; the mix
| follows at the next playback step.
scn_switch:
        lea     0x80006634,%a1
        movel   %a1@,0x8000662c
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   %a0,%sp@-
        bsr.w   pattern_part
        tstl    %d0
        bmi.s   9f
        bsr.w   set_target
9:      moveal  %sp@+,%a0
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        jmp     0x400a4500

| 0x400a4ba0: lea 0x800065e4,%a2 in the playback step. While the sequencer
| schedules, the target follows the engine latch, not the sequencer's bytes:
| the latch moves the moment the engine takes a switched pattern (a direct
| jump lands here, not at a commit or a queued first step), and the mix below
| runs in this same step -- engine_follow's timing, his B26..B28 while playing.
scn_step:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   SCHED,%d0
        cmpil   #1,%d0
        bne.s   1f
        moveq   #0,%d0
        mvzb    ENG_BANK,%d0
        cmpil   #15,%d0
        bhi.s   1f
        moveq   #0,%d1
        mvzb    ENG_PART,%d1
        cmpil   #3,%d1
        bhi.s   1f
        bsr.w   set_target
1:      movel   %sp@+,%d1
        movel   %sp@+,%d0
        bsr.w   ensure
        lea     0x800065e4,%a2
        jmp     0x400a4ba6

| 0x4006221c (8 bytes): clr.l -(sp); jsr 0x40078850, after the event that sets
| the current Part has written it and run `jsr 0x400326a0`.
scn_evt:
        clrl    %sp@-
        jsr     0x40078850
        bsr.w   ensure
        jmp     0x40062224

| 0x4005538a (8 bytes): move.b d2,(a5); move.l #0x18b2,d1 in the panel's MIDI
| parameter write (d4 = track, d6 = flat). The mix runs, and the value the
| rest of the routine sends is the one it left in the track record.
scn_pwrite:
        moveb   %d2,%a5@
        movel   #PARTSZ,%d1
        bsr.w   mix
        movel   #REC_STRIDE,%d0
        mulsl   %d4,%d0
        addl    %d6,%d0
        lea     REC,%a0
        addal   %d0,%a0
        mvzb    %a0@,%d2
        jmp     0x40055392

| ctx_reset: the context the mix rebuilds on when a mix is due: the trig
| snapshots are empty and no track has a trig playing. Keeps every register.
ctx_reset:
        movel   %d0,%sp@-
        movel   %a0,%sp@-
        lea     scn_snap:l,%a0
        moveq   #64,%d0
1:      movel   #-1,%a0@+
        subql   #1,%d0
        bne.s   1b
        clrl    scn_sdirty
        clrl    scn_sdirty+4
        moveal  %sp@+,%a0
        movel   %sp@+,%d0
        rts

| ============================================ B12: the trig snapshot ====

| 0x400a19da (8 bytes): moveml (a0),d1-d4/d6-d7/a4-a5; moveml ...,(a1) in the
| sequencer's step routine: a track's 32-byte lane (values with the trig's
| locks) is copied to its destination as a trig plays (d5 = track, a0 = the
| lane). The lane is kept as the track's snapshot. What the fader has not sent
| yet for the track goes out first: the trig's locks and its note come after it.
scn_snap1:
        movem.l %a0@,%d1-%d4/%d6-%d7/%a4-%a5
        movem.l %d1-%d4/%d6-%d7/%a4-%a5,%a1@
        lea     %sp@(-64),%sp
        movem.l %d0-%d7/%a0-%a6,%sp@
        cmpil   #7,%d5
        bhi.s   9f
        movel   %a0,%sp@-
        bsr.w   pend_track
        moveal  %sp@+,%a0
        bsr.w   ensure
        movel   %d5,%d0
        lsll    #5,%d0
        lea     scn_snap:l,%a1
        addal   %d0,%a1
        moveq   #8,%d0
1:      movel   %a0@+,%a1@+
        subql   #1,%d0
        bne.s   1b
        lea     scn_spend:l,%a0
        moveq   #1,%d0
        moveb   %d0,%a0@(0,%d5:l)
9:      movem.l %sp@,%d0-%d7/%a0-%a6
        lea     %sp@(64),%sp
        jmp     0x400a19e2

| 0x400a1d32: movel a2,d1; btst #0,d1, after the 30-parameter loop of track d5.
| When the track took a snapshot, it is marked as having a trig playing and
| re-mixed alone.
scn_snap2:
        lea     %sp@(-64),%sp
        movem.l %d0-%d7/%a0-%a6,%sp@
        cmpil   #7,%d5
        bhi.s   9f
        lea     scn_spend:l,%a0
        tstb    %a0@(0,%d5:l)
        beq.s   9f
        clrb    %a0@(0,%d5:l)
        tstl    scn_state+ST_VALID
        beq.s   9f
        lea     scn_sdirty:l,%a0
        moveq   #1,%d0
        moveb   %d0,%a0@(0,%d5:l)
        movel   %d5,%d0
        addql   #1,%d0
        movel   %d0,scn_only
        bsr.w   mix
        clrl    scn_only
9:      movem.l %sp@,%d0-%d7/%a0-%a6
        lea     %sp@(64),%sp
        movel   %a2,%d1
        btst    #0,%d1
        jmp     0x400a1d38

| ================================= B14: the CC loop before the note-on ====

| 0x4009faaa: move.l #0x10001,d0 in the MIDI routine 0x4009f794, after the
| track's channel and mute tests (d5 = channel, d7 = track). Stock sends the
| track's CC values after its note-on; the loop runs here instead (the stock
| loop at 0x4009fe4e is jumped over). The routine's three frame slots the loop
| uses are kept.
scn_ccnote:
        lea     %sp@(-72),%sp
        movem.l %d0-%d7/%a0-%a6,%sp@
        movel   %fp@(-64),%d0
        movel   %d0,%sp@(60)
        movel   %fp@(-54),%d0
        movel   %d0,%sp@(64)
        movel   %fp@(-50),%d0
        movel   %d0,%sp@(68)
        bsr.w   cc_loop
        movel   %sp@(60),%d0
        movel   %d0,%fp@(-64)
        movel   %sp@(64),%d0
        movel   %d0,%fp@(-54)
        movel   %sp@(68),%d0
        movel   %d0,%fp@(-50)
        movem.l %sp@,%d0-%d7/%a0-%a6
        lea     %sp@(72),%sp
        movel   #0x10001,%d0
        jmp     0x4009fab0

| cc_loop: d7 = track, d5 = channel. Sends the track's enabled CCs (flats 20..23,
| then 24..29) whose lane value differs from the last one sent on the channel,
| once per CC number per tick.
cc_loop:
        movel   %d5,%d0
        lsll    #2,%d0
        moveal  %d0,%a5                 | a5 = channel * 4
        movel   %d7,%d0
        movel   #REC_STRIDE,%d1
        mulsl   %d1,%d0
        addil   #REC+0x34,%d0
        moveal  %d0,%a2                 | the CC numbers of flats 20..23
        movel   %d7,%d0
        lsll    #5,%d0
        addil   #LANE+20,%d0
        moveal  %d0,%a3                 | their lane values
        moveal  %fp@(-28),%a4           | the enable bits (record +0x1e)
        moveq   #2,%d6
        moveq   #4,%d4
        bsr.s   cc_pass
        movel   %d7,%d0
        movel   #REC_STRIDE,%d1
        mulsl   %d1,%d0
        addil   #REC+0x38,%d0
        moveal  %d0,%a2                 | the CC numbers of flats 24..29
        movel   %d7,%d0
        lsll    #5,%d0
        addil   #LANE+24,%d0
        moveal  %d0,%a3
        moveal  %fp@(-24),%a4
        addal   #31,%a4                 | record +0x1f
        moveq   #0,%d6
        moveq   #6,%d4
cc_pass:
        mvsb    %a2@,%d2                | the CC number
        moveb   %a3@,%d3                | the lane value
        moveq   #31,%d1
        andl    %d2,%d1
        moveq   #1,%d0
        lsll    %d1,%d0
        movel   %d0,%d1                 | d1 = its bit
        movel   %d2,%d0
        asrl    #5,%d0
        addl    %a5,%d0
        lea     CCSENT:l,%a0
        movel   %a0@(0,%d0:l:4),%d0
        andl    %d1,%d0
        bne.w   cp_next                 | already handled this tick
        mvsb    %a4@,%d0
        btst    %d6,%d0
        beq.w   cp_next                 | not enabled
        moveal  %fp@(-32),%a1
        mvsb    %a1@,%d1
        mvsb    0x46c79e70,%d0
        cmpl    %d1,%d0
        bne.s   cp_mask
        movel   %d5,%d0
        lsll    #7,%d0
        addl    %d2,%d0
        lea     CCCACHE:l,%a1
        mvsb    %a1@(0,%d0:l),%d1
        mvsb    %d3,%d0
        cmpl    %d1,%d0
        beq.s   cp_mask
        moveb   %d2,MSGBUF+1
        moveb   %d3,MSGBUF+2
        pea     MSGBUF
        pea     3
        jsr     MIDI_TX
        movel   %d5,%d0
        lsll    #7,%d0
        addl    %d2,%d0
        lea     CCCACHE:l,%a1
        moveb   %d3,%a1@(0,%d0:l)
        addql   #8,%sp
cp_mask:
        moveq   #31,%d1
        andl    %d2,%d1
        moveq   #1,%d0
        lsll    %d1,%d0
        movel   %d0,%d1
        movel   %d2,%d0
        asrl    #5,%d0
        addl    %a5,%d0
        lea     CCSENT:l,%a0
        orl     %d1,%a0@(0,%d0:l:4)
cp_next:
        addql   #1,%a2
        addql   #1,%a3
        addql   #1,%d6
        subql   #1,%d4
        bne.w   cc_pass
        rts

| ====================================================== B29: scene rows ====

| The three scene rows act on the whole scene in either track mode: the MIDI
| half (MSC, scn_clip) here, the audio half by stock after. The two lock
| tables stay separate; only the rows join them (MIDISC2.1 gates each row on
| MIDI mode, so a copy from the audio tracks left scn_clip holding an older
| scene's MIDI locks; README, differences).

| 0x40062f24: CLEAR SCENE, jsr 0x40038c30(scene). MSC[scene] is wiped and
| the mix runs; stock clears the audio scene.
scn_clear:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   %a0,%sp@-
        movel   %sp@(16),%d0
        andil   #15,%d0
        lsll    #8,%d0
        bsr.w   msc_a0
        addal   %d0,%a0
        movel   #256,%d1
1:      moveb   #NOLOCK,%a0@
        addql   #1,%a0
        subql   #1,%d1
        bne.s   1b
        moveal  %sp@+,%a0
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        bsr.w   msc_edited
        bsr.w   mix
        jmp     0x40038c30

| 0x40062fbe: COPY SCENE, jsr 0x400274cc(part, scene). MSC[scene] goes to
| scn_clip; stock copies the audio scene.
scn_copy:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   %a0,%sp@-
        movel   %a1,%sp@-
        movel   %sp@(24),%d0
        andil   #15,%d0
        lsll    #8,%d0
        bsr.w   msc_a0
        addal   %d0,%a0
        lea     scn_clip:l,%a1
        movel   #256,%d1
1:      moveb   %a0@+,%d0
        moveb   %d0,%a1@+
        subql   #1,%d1
        bne.s   1b
        moveal  %sp@+,%a1
        moveal  %sp@+,%a0
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        jmp     0x400274cc

| 0x40062e3c: PASTE SCENE, jsr 0x40027578(part, scene). When a scene is on
| the clipboard scn_clip goes to MSC[scene]; stock pastes the audio scene.
scn_paste:
        movel   CLIPBOARD_TYPE,%d0
        cmpil   #0x10,%d0
        bne.s   2f
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   %a0,%sp@-
        movel   %a1,%sp@-
        movel   %sp@(24),%d0
        andil   #15,%d0
        lsll    #8,%d0
        bsr.w   msc_a0
        moveal  %a0,%a1
        addal   %d0,%a1
        lea     scn_clip:l,%a0
        movel   #256,%d1
1:      moveb   %a0@+,%d0
        moveb   %d0,%a1@+
        subql   #1,%d1
        bne.s   1b
        moveal  %sp@+,%a1
        moveal  %sp@+,%a0
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        bsr.w   msc_edited
2:      jmp     0x40027578

| ================================================================ storage ====
| One lock table per Part, 4,096 B each (scn_lib: 16 banks x 4 Parts, slot =
| bank * 4 + Part). Every table above is the displayed Part's slot in the
| current bank (msc_a0). The library is written whole to scenes.work beside
| the bank files, and the current bank's four tables are copied to CS1
| (0x100fbdf0..0x100ffe00) on every edit, as stock keeps its Part copy there:
| an unsaved edit survives a power cycle (measured on stock, MIDI_SCENES.md
| section 8). STORE (modules/store) calls the scn_st_* handlers.
|
| scenes.work: 'MSCW', version 1, payload length 262,144, CRC-32 of the
| payload; then the 64 slots in order. A file that is not that is never
| written over (scn_nowrite); the banks it would have filled stay empty.
| CS1: 'SCS1' (written last), bank, sum (the bank and every long of the four
| tables, added), reserved; then the bank's four tables.

        .set    CUR_BANK,       0x80000002      | byte: the current bank
        .set    CS1_BASE,       0x100fbdf0
        .set    CS1_DATA,       0x100fbe00
        .set    CS1_MAGIC,      0x53435331      | 'SCS1'
        .set    FMAGIC,         0x4d534357      | 'MSCW'
        .set    LIB_B,          64*4096
        .set    F_COPY,         0x40016388      | (dst path, src path, 0) -> <0 error

| msc_a0: a0 = the displayed Part's table. Keeps every other register.
msc_a0:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        bsr.w   scn_ensure
        mvzb    CUR_BANK,%d0
        andil   #15,%d0
        lsll    #2,%d0
        mvzb    PART_DISP,%d1
        andil   #3,%d1
        addl    %d1,%d0
        lsll    #7,%d0
        lsll    #5,%d0
        addil   #scn_lib,%d0
        moveal  %d0,%a0
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        rts

| msc_mix: a0 = the mix Part's table (scn_pbi, scn_pp). Keeps every other register.
msc_mix:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        bsr.w   scn_ensure
        movel   scn_pbi,%d0
        andil   #15,%d0
        lsll    #2,%d0
        movel   scn_pp,%d1
        andil   #3,%d1
        addl    %d1,%d0
        lsll    #7,%d0
        lsll    #5,%d0
        addil   #scn_lib,%d0
        moveal  %d0,%a0
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        rts

| scn_slot_ptr: d0 = bank, d1 = Part -> a0 = that slot's table (KITS carries
| it in a Kit). Clobbers d0, d1, a0.
scn_slot_ptr:
        bsr.w   scn_ensure
        andil   #15,%d0
        lsll    #2,%d0
        andil   #3,%d1
        addl    %d1,%d0
        lsll    #7,%d0
        lsll    #5,%d0
        addil   #scn_lib,%d0
        moveal  %d0,%a0
        rts

| scn_slot_changed: d0 = the bank whose slot a Kit load has rewritten: the
| file is due and, for the current bank, CS1 follows. Keeps every register.
scn_slot_changed:
        mov3ql  #1,scn_state+ST_DUE
        movel   %d1,%sp@-
        moveq   #1,%d1
        movel   %d1,scn_dirty
        mvzb    CUR_BANK,%d1
        andil   #15,%d0
        cmpl    %d0,%d1
        bne.s   1f
        bsr.w   cs1_full
1:      movel   %sp@+,%d1
        rts

| scn_ensure: the library is 0xff (no lock) before first use. Keeps every register.
scn_ensure:
        tstl    scn_ready
        bne.s   9f
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   %a0,%sp@-
        lea     scn_lib,%a0
        movel   #LIB_B/4,%d0
        bsr.w   fill_ff
        moveq   #1,%d0
        movel   %d0,scn_ready
        moveal  %sp@+,%a0
        movel   %sp@+,%d1
        movel   %sp@+,%d0
9:      rts

| fill_ff: a0 = start, d0 = longs. Clobbers d0, d1, a0.
fill_ff:
        moveq   #-1,%d1
1:      movel   %d1,%a0@+
        subql   #1,%d0
        bne.s   1b
        rts

| msc_edited: a lock changed. The file is due, CS1 follows, and the Part is
| marked changed the way stock's editors mark it (SAVE PROJECT does nothing
| for a project it thinks unchanged). Keeps every register.
msc_edited:
        lea     %sp@(-32),%sp
        movem.l %d0-%d5/%a0-%a1,%sp@
        moveq   #1,%d0
        movel   %d0,scn_dirty
        mvzb    CUR_BANK,%d0
        bsr.w   cs1_full
        mvzb    PART_DISP,%d1           | the Part is changed, as for a stock editor's store
        andil   #3,%d1
        moveq   #1,%d0
        lsll    %d1,%d0
        movel   %d0,%d1                 | d1 = its bit
        movel   BANK_PTR,%d0
        moveal  %d0,%a0
        addil   #0x95048,%d0            | the bank's changed-Part bits
        moveal  %d0,%a1
        moveq   #0,%d0
        moveb   %a1@,%d0
        orl     %d1,%d0
        moveb   %d0,%a1@
        moveq   #0,%d0
        moveb   0x100b145e,%d0          | the unsaved-Part bits
        orl     %d1,%d0
        moveb   %d0,0x100b145e
        movel   %a0,%d0
        addil   #0x9b332,%d0            | the bank's changed flag
        moveal  %d0,%a1
        moveq   #1,%d0
        movel   %d0,%a1@
        movel   %d0,0x100f8598          | the global changed flag
        jsr     0x40027e00              | the edited-state refresh
        movem.l %sp@,%d0-%d5/%a0-%a1
        lea     %sp@(32),%sp
        rts

| cs1_full: d0 = bank -> CS1 holds that bank's four tables. Keeps every register.
| Two tasks reach it (the UI task for an edit, the engine task for the
| stock bank copy), the UI task preempting the other at any instruction. The
| request is left in scn_want; a copy that finds one running sets scn_again
| and returns, and the running copy, which re-reads scn_want and starts over,
| is the one whose copy stands. The magic is set under the mask with the
| last compare, after the bank and the sum.
cs1_full:
        lea     %sp@(-40),%sp
        movem.l %d0-%d5/%a0-%a1,%sp@
        andil   #15,%d0
        move.w  %sr,%d1
        movew   %d1,%sp@(32)
        move.w  #0x2700,%sr
        movel   %d0,scn_want
        tstl    scn_busy
        bne.w   cf_later
        moveq   #1,%d1
        movel   %d1,scn_busy
        movew   %sp@(32),%d1
        move.w  %d1,%sr
cf_run: clrl    scn_again
        movel   scn_want,%d0
        lea     CS1_BASE,%a1
        clrl    %a1@                    | no magic while it is written
        movel   %d0,%a1@(4)
        movel   %d0,%d3                 | the sum starts with the bank
        lsll    #7,%d0
        lsll    #7,%d0
        lea     scn_lib,%a0
        addal   %d0,%a0
        lea     CS1_DATA,%a1
        movel   #4096,%d2
1:      movel   %a0@+,%d0
        movel   %d0,%a1@+
        addl    %d0,%d3
        subql   #1,%d2
        bne.s   1b
        lea     CS1_BASE,%a1
        movel   %d3,%a1@(8)
        move.w  #0x2700,%sr
        tstl    scn_again
        bne.s   cf_redo
        clrl    scn_busy
        movel   #CS1_MAGIC,%d0
        movel   %d0,CS1_BASE
        movew   %sp@(32),%d1
        move.w  %d1,%sr
        bra.s   cf_out
cf_redo:
        movew   %sp@(32),%d1
        move.w  %d1,%sr
        bra.s   cf_run
cf_later:
        moveq   #1,%d1
        movel   %d1,scn_again
        movew   %sp@(32),%d1
        move.w  %d1,%sr
cf_out: movem.l %sp@,%d0-%d5/%a0-%a1
        lea     %sp@(40),%sp
        rts

| cs1_restore: d0 = bank. When CS1 holds a whole copy of that bank its four
| tables replace the library's; otherwise the bank is read from scenes.work
| at the next masked load (scn_needfile). Keeps every register.
cs1_restore:
        lea     %sp@(-24),%sp
        movem.l %d0-%d3/%a0-%a1,%sp@
        bsr.w   scn_ensure
        andil   #15,%d0
        movel   %d0,%d3
        lea     CS1_BASE,%a1
        movel   %a1@,%d1
        cmpil   #CS1_MAGIC,%d1
        bne.s   cr_none
        cmpl    %a1@(4),%d3
        bne.s   cr_none
        movel   %d3,%d2
        lea     CS1_DATA,%a0
        movel   #4096,%d1
1:      addl    %a0@+,%d2
        subql   #1,%d1
        bne.s   1b
        cmpl    %a1@(8),%d2
        bne.s   cr_none
        movel   %d3,%d0
        lsll    #7,%d0
        lsll    #7,%d0
        lea     scn_lib,%a1
        addal   %d0,%a1
        lea     CS1_DATA,%a0
        movel   #4096,%d1
2:      movel   %a0@+,%a1@+
        subql   #1,%d1
        bne.s   2b
        moveq   #1,%d0
        movel   %d0,scn_dirty           | CS1 may hold edits the file lacks
        bra.s   cr_out
cr_none:
        addql   #1,%d3
        movel   %d3,scn_needfile
cr_out: movem.l %sp@,%d0-%d3/%a0-%a1
        lea     %sp@(24),%sp
        rts

| clear_banks: d1 = a bank mask -> those banks' tables empty. Clobbers d0-d3, a0.
clear_banks:
        movel   %d1,%d3
        moveq   #0,%d2
1:      btst    %d2,%d3
        beq.s   2f
        movel   %d2,%d0
        lsll    #7,%d0
        lsll    #7,%d0
        lea     scn_lib,%a0
        addal   %d0,%a0
        movel   #4096,%d0
        bsr.w   fill_ff
2:      addql   #1,%d2
        cmpil   #16,%d2
        bne.s   1b
        rts

| write_scenes -> d0 = 0 when scenes.work holds the library.
write_scenes:
        movel   %d2,%sp@-
        tstl    scn_backup
        beq.s   ws_nb
        clrl    scn_backup              | the refused file kept as scenes.bak
        lea     FMT_WORK,%a0
        lea     scn_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     FMT_BAK,%a0
        lea     scn_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clrl    %sp@-
        pea     scn_psrc
        pea     scn_path
        jsr     F_COPY
        lea     %sp@(12),%sp
ws_nb:
        lea     scn_lib,%a0
        movel   #LIB_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        movel   %d0,scn_hdr+12
        movel   #FMAGIC,%d0
        movel   %d0,scn_hdr
        moveq   #1,%d0
        movel   %d0,scn_hdr+4
        movel   #LIB_B,%d0
        movel   %d0,scn_hdr+8
        lea     FMT_WORK,%a0
        lea     scn_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     scn_path,%a0
        lea     MODE_W,%a1
        lea     scn_ctx,%a2
        jsr     store_fopen
        tstl    %d0
        bmi.s   8f
        lea     scn_hdr,%a0
        moveq   #16,%d0
        jsr     store_fwrite
        movel   %d0,%d2
        lea     scn_lib,%a0
        movel   #LIB_B,%d0
        jsr     store_fwrite
        subql   #1,%d0
        bne.s   7f
        subql   #1,%d2
        bne.s   7f
        jsr     store_fclose
        moveq   #0,%d0
        bra.s   9f
7:      jsr     store_fclose
8:      addql   #1,scn_cnt_ioerr
        moveq   #-1,%d0
9:      movel   %sp@+,%d2
        rts

write_if_dirty:
        tstl    scn_ready
        beq.s   1f
        tstl    scn_dirty
        beq.s   1f
        tstl    scn_nowrite
        bne.s   1f
        bsr.w   write_scenes
        tstl    %d0
        bne.s   1f
        clrl    scn_dirty
1:      rts

| read_scenes: d1 = a bank mask -> d0 = 0 the masked banks read, 1 no file,
| 2 a file that is not scenes.work version 1 or fails its CRC (the library is
| not touched in that case).
read_scenes:
        movel   %d2,%sp@-
        movel   %d3,%sp@-
        movel   %d1,%d3
        lea     FMT_WORK,%a0
        lea     scn_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     scn_path,%a0
        lea     MODE_R,%a1
        lea     scn_ctx,%a2
        jsr     store_fopen
        tstl    %d0
        bpl.s   1f
        moveq   #1,%d0
        bra.w   9f
1:      lea     scn_hdr,%a0
        moveq   #16,%d0
        jsr     store_fread
        subql   #1,%d0
        bne.w   7f
        lea     scn_hdr,%a0
        movel   %a0@,%d0
        cmpil   #FMAGIC,%d0
        bne.w   7f
        moveq   #1,%d0
        cmpl    %a0@(4),%d0
        bne.s   7f
        movel   %a0@(8),%d0
        cmpil   #LIB_B,%d0
        bne.s   7f
        lea     scn_stage,%a0
        movel   #LIB_B,%d0
        jsr     store_fread
        subql   #1,%d0
        bne.s   7f
        jsr     store_fclose
        lea     scn_stage,%a0
        movel   #LIB_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        cmpl    scn_hdr+12,%d0
        bne.s   6f
        moveq   #0,%d2
2:      btst    %d2,%d3
        beq.s   3f
        movel   %d2,%d0
        lsll    #7,%d0
        lsll    #7,%d0
        lea     scn_stage,%a0
        addal   %d0,%a0
        lea     scn_lib,%a1
        addal   %d0,%a1
        movel   #4096,%d1
4:      movel   %a0@+,%a1@+
        subql   #1,%d1
        bne.s   4b
3:      addql   #1,%d2
        cmpil   #16,%d2
        bne.s   2b
        moveq   #0,%d0
        bra.s   9f
7:      jsr     store_fclose
6:      addql   #1,scn_cnt_bad
        moveq   #2,%d0
9:      movel   %sp@+,%d3
        movel   %sp@+,%d2
        rts

| load_masked: d1 = a bank mask: those banks from scenes.work; empty when it
| has none, empty and never overwritten when it is refused.
load_masked:
        movel   %d1,%d4
        bsr.w   read_scenes
        tstl    %d0
        beq.s   9f
        movel   %d0,%d5
        movel   %d4,%d1
        bsr.w   clear_banks
        cmpil   #1,%d5
        bne.s   2f
        movel   scn_cvmask,%d0          | no file: a 2.x project's blobs are read once the banks are in
        orl     %d4,%d0
        movel   %d0,scn_cvmask
        rts
2:      cmpil   #2,%d5
        bne.s   9f
        moveq   #1,%d0
        movel   %d0,scn_nowrite
        moveq   #2,%d0                  | STORE's list: the prompt offers what to do with it
        moveq   #0,%d1
        jsr     store_refuse
9:      rts

| scn_st_answer: d0 = IGNORE / OVERWRITE / BACKUP for a refused scenes.work.
| OVERWRITE leaves the banks it would have filled empty and writes the file at
| the next save; BACKUP has that write copy the file to scenes.bak first (the
| answer runs in the UI task, the save in the engine task, where the card is used).
scn_st_answer:
        tstl    %d0
        beq.s   9f
        cmpil   #2,%d0
        bne.s   1f
        moveq   #1,%d0
        movel   %d0,scn_backup          | write_scenes copies the file first
1:      clrl    scn_nowrite
        moveq   #1,%d0
        movel   %d0,scn_dirty
9:      rts

| scn_convert: d1 = a bank mask. A project saved under MIDISC 2.x keeps each
| Part's locks in a sparse blob inside the Part (Part +0x17a2, the freeze twin
| at +0x1712; the working Part first, then the saved one): 'MS', a count (at
| most 46), then entries of a 16-bit index into the lock table and a value. The
| first blob of a Part that holds up (every index <= 0xfff, every value <= 127)
| fills that Part's table, and that Part copy's design area is then set to what
| stock Part Clear leaves (cv_wipe). Clobbers d0-d7, a0-a2.
scn_convert:
        movel   %d1,%d7
        moveq   #0,%d6                  | bank
cv_bank:
        btst    %d6,%d7
        beq.w   cv_next
        moveq   #0,%d5                  | Part
cv_part:
        movel   %d6,%d0
        movel   #0x9b340,%d1
        mulu.l  %d1,%d0
        addil   #0x400e21e0,%d0
        moveal  %d0,%a0
        movel   #PARTSZ,%d0
        mulu.l  %d5,%d0
        addal   %d0,%a0                 | the Part's offset in its bank
        moveal  %a0,%a1
        addal   #0x8ed80+0x17a2,%a1
        moveq   #0,%d4
        bsr.w   cv_try
        tstl    %d0
        bne.w   cv_done
        moveal  %a0,%a1
        addal   #0x8ed80+0x1712,%a1
        moveq   #1,%d4
        bsr.w   cv_try
        tstl    %d0
        bne.w   cv_done
        moveal  %a0,%a1
        addal   #0x9504a+0x17a2,%a1
        moveq   #0,%d4
        bsr.w   cv_try
        tstl    %d0
        bne.w   cv_done
        moveal  %a0,%a1
        addal   #0x9504a+0x1712,%a1
        moveq   #1,%d4
        bsr.w   cv_try
cv_done:
        addql   #1,%d5
        cmpil   #4,%d5
        bne.w   cv_part
cv_next:
        addql   #1,%d6
        cmpil   #16,%d6
        bne.w   cv_bank
        mvzb    CUR_BANK,%d0
        bra.w   cs1_full                | the current bank's copy follows

| cv_try: a1 = a blob, d4 = 0 (the blob at +0x17a2) or 1 (the freeze twin at
| +0x1712), d6 = bank, d5 = Part -> d0 = 1 when it held up and was
| applied (d0 = 0: not an 'MS' blob, or an entry out of range; nothing applied).
| Reads by byte: the entries sit at odd addresses.
cv_try:
        movel   %a1,cv_base
        mvzb    %a1@,%d0
        cmpil   #0x4d,%d0
        bne.w   cv_no
        mvzb    %a1@(1),%d0
        cmpil   #0x53,%d0
        bne.w   cv_no
        mvzb    %a1@(2),%d2             | the count
        cmpil   #46,%d2
        bhi.w   cv_no
        lea     %a1@(4),%a2
        movel   %d2,%d3
        beq.w   cv_ok
cv_chk: mvzb    %a2@,%d0
        lsll    #8,%d0
        mvzb    %a2@(1),%d1
        orl     %d1,%d0
        cmpil   #0xfff,%d0
        bhi.w   cv_no
        mvzb    %a2@(2),%d0
        cmpil   #127,%d0
        bhi.w   cv_no
        addql   #3,%a2
        subql   #1,%d3
        bne.w   cv_chk
cv_ok:  movel   %d6,%d0
        lsll    #2,%d0
        addl    %d5,%d0
        lsll    #7,%d0
        lsll    #5,%d0
        addil   #scn_lib,%d0
        moveal  %d0,%a2                 | the Part's table
        lea     %a1@(4),%a1
        tstl    %d2
        beq.w   cv_yes
cv_ap:  mvzb    %a1@,%d0
        lsll    #8,%d0
        mvzb    %a1@(1),%d1
        orl     %d1,%d0
        mvzb    %a1@(2),%d1
        moveb   %d1,%a2@(0,%d0:l)
        addql   #3,%a1
        subql   #1,%d2
        bne.w   cv_ap
cv_yes: moveq   #1,%d0
        movel   %d0,scn_dirty
        bra.w   cv_wipe
cv_no:  moveq   #0,%d0
        rts

| cv_wipe: d4 as in cv_try, cv_base = the blob's address. Both 144-byte halves
| of that Part copy's design area (+0x1712, +0x17a2) return to what stock Part
| Clear leaves, measured under the port: zeros, the last 16 bytes 0xff.
cv_wipe:
        movel   cv_base,%d0
        tstl    %d4
        bne.s   1f
        subil   #0x90,%d0               | the blob half: the twin half precedes it
1:      moveal  %d0,%a2
        moveq   #0,%d0
        movel   #0x110,%d1
        bsr.w   cv_fill
        moveq   #-1,%d0
        moveq   #16,%d1
        bsr.w   cv_fill
        moveq   #1,%d0
        rts
cv_fill:
        moveb   %d0,%a2@+
        subql   #1,%d1
        bne.s   cv_fill
        rts

| ---- STORE's handlers (modules/store/store.s) ----
scn_st_loadall_pre:
        bsr.w   scn_ensure
        clrl    scn_nowrite
        clrl    scn_dirty
        clrl    scn_needfile
        movel   #0xffff,%d1
        bra.w   load_masked

scn_st_loadmask_pre:                    | d1 = the mask
        bsr.w   scn_ensure
        movel   scn_needfile,%d0
        beq.s   1f
        clrl    scn_needfile
        subql   #1,%d0
        moveq   #1,%d2
        lsll    %d0,%d2
        orl     %d2,%d1
1:      bra.w   load_masked

scn_st_loadall_post:
scn_st_loadmask_post:
        mov3ql  #1,scn_state+ST_DUE
        movel   scn_cvmask,%d1
        beq.s   9f
        clrl    scn_cvmask
        bra.w   scn_convert
9:      rts

scn_st_newproj:
        lea     scn_lib,%a0
        movel   #LIB_B/4,%d0
        bsr.w   fill_ff
        moveq   #1,%d0
        movel   %d0,scn_ready
        movel   %d0,scn_dirty
        clrl    scn_nowrite
        clrl    scn_needfile
        rts

scn_st_bankw_post:
        bra.w   write_if_dirty

scn_st_pstore_pre:
        bra.w   write_if_dirty

scn_st_pstore_post:
        tstl    scn_ready
        beq.s   1f
        tstl    scn_nowrite
        bne.s   1f
        lea     FMT_STRD,%a0
        lea     scn_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     FMT_WORK,%a0
        lea     scn_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clrl    %sp@-
        pea     scn_path
        pea     scn_psrc
        jsr     F_COPY
        lea     %sp@(12),%sp
1:      rts

scn_st_preload_post:
        tstl    scn_ready
        beq.s   1f
        lea     FMT_WORK,%a0
        lea     scn_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     FMT_STRD,%a0
        lea     scn_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clrl    %sp@-
        pea     scn_path
        pea     scn_psrc
        jsr     F_COPY
        lea     %sp@(12),%sp
        tstl    %d0
        bmi.s   1f
        clrl    scn_nowrite
        clrl    scn_dirty
        movel   #0xffff,%d1
        bsr.w   load_masked
        mvzb    CUR_BANK,%d0
        bra.w   cs1_full
1:      rts

scn_st_tocs1:                           | d0 = the bank
        bsr.w   scn_ensure
        bra.w   cs1_full

scn_st_fromcs1:                         | d0 = the bank
        bra.w   cs1_restore

scn_st_partclear:                       | d0 = the part
        bsr.w   scn_ensure
        andil   #3,%d0
        mvzb    CUR_BANK,%d1
        andil   #15,%d1
        lsll    #2,%d1
        addl    %d1,%d0
        lsll    #7,%d0
        lsll    #5,%d0
        addil   #scn_lib,%d0
        moveal  %d0,%a0
        movel   #1024,%d0
        bsr.w   fill_ff
        moveq   #1,%d0
        movel   %d0,scn_dirty
        movel   %d0,scn_state+ST_DUE
        mvzb    CUR_BANK,%d0
        bra.w   cs1_full

| ======================================================================= data

        .section .data
        .align  4
scn_state:
        .long   0
        .long   -1
        .long   0
scn_only:       .long   0               | track + 1 while a trig's track is re-mixed alone
scn_sdirty:     .long   0, 0            | per track: a trig has played since the context was reset
scn_spend:      .long   0, 0            | per track: a snapshot is taken, its re-mix not yet run
scn_pend:       .fill   256, 1, 0       | t << 5 | f, f = 18..29: 1 while the fader's value is not sent yet
scn_pcur:       .long   18              | where scn_drain goes on
scn_slot:       .long   -1              | scn_tick's soft timer slot, -1 = none taken yet
scn_snap:       .fill   256, 1, 0xff    | per track, 32 B: the lane of the trig that played
scn_pbi:        .long   0xff            | the mix Part: its bank (0xff: none yet) and Part
scn_pp:         .long   0
scn_pnd:        .long   0               | a queued pattern's Part waits for its first step
scn_pnd_t:      .long   0
scn_pnd_b:      .long   0
scn_pnd_p:      .long   0
scn_clip:
        .fill   256, 1, 0xff            | the scene clipboard
scn_ready:      .long   0               | scn_lib is filled
scn_dirty:      .long   0               | scenes.work is due
cv_base:        .long   0
scn_cvmask:     .long   0               | banks to read 2.x blobs from once they are loaded
scn_backup:     .long   0               | the next write first copies scenes.work to scenes.bak
scn_nowrite:    .long   0               | scenes.work was refused: never overwritten
scn_needfile:   .long   0               | bank + 1: no CS1 copy, read it at the next masked load
scn_busy:       .long   0               | cs1_full is running
scn_again:      .long   0               | another cs1_full was asked for meanwhile
scn_want:       .long   0               | the bank the newest cs1_full wants
scn_cnt_bad:    .long   0               | scenes.work refused
scn_cnt_ioerr:  .long   0               | scenes.work not written
FMT_WORK:       .asciz  "%s/scenes.work"
FMT_STRD:       .asciz  "%s/scenes.strd"
FMT_BAK:        .asciz  "%s/scenes.bak"
MODE_R:         .asciz  "r"
MODE_W:         .asciz  "w"

        .section .bss
        .align  4
scn_lib:        .space  LIB_B           | 64 Parts, 4,096 B each; 0xff until scn_ensure
scn_stage:      .space  LIB_B           | scenes.work read here before it is applied
scn_ctx:        .space  4120            | STORE_CTX
scn_hdr:        .space  16
scn_path:       .space  260
scn_psrc:       .space  260
