| MIDI FOLLOW's pitch-response calls, answered by octabam's MIDI HARMONY.
|
| radiohagen's FOLLOW asks one optional pitch provider six questions
| (upstream/integration/pitch_response.py has the contract). The wrapper
| (manifest.py) binds its pitch_* macros to these entries when octabam's
| MIDI HARMONY is in the remix. Every entry keeps every register but its
| documented result.
|
| A track is the provider's while its HARM is ON (the live setup record's
| byte +5): HARM generates that track's notes, so FOLLOW takes only its root
| (prepared here) and leaves a HARM track's own notes alone.

        .text
        .globl  hmf_capture, hmf_prepare, hmf_owned, hmf_quant, hmf_target, hmf_shift

        .equ    LIVE_HARM, 0x46c76de0 + 5   | + 68 * t: MIDI track t's live HARM

| d0 track -> d0 = 0: an arp-only tick never keeps a published root.
hmf_capture:
        moveq   #0,%d0
        rts

| d0 track -> d0 = 1 while its HARM is ON, else 0.
hmf_owned:
        move.l  %a0,-(%sp)
        cmpi.l  #7,%d0
        bhi.s   8f
        bsr.w   hmf_live
        move.b  (%a0),%d0
        cmpi.b  #1,%d0
        bne.s   8f
        moveq   #1,%d0
        bra.s   9f
8:      moveq   #0,%d0
9:      move.l  (%sp)+,%a0
        rts

| d0 track 0..7 -> a0 = its live HARM byte. Keeps d0.
hmf_live:
        move.l  %d1,-(%sp)
        move.l  %d0,%d1
        lsl.l   #6,%d1
        lea     LIVE_HARM,%a0
        adda.l  %d1,%a0
        move.l  %d0,%d1
        lsl.l   #2,%d1
        adda.l  %d1,%a0                 | + 68 * t
        move.l  (%sp)+,%d1
        rts

| d0 a source's raw NOTE, d1 stock's scale rotation, d7 the source ->
| d0 the pitch the NOTE plays under HARM (256: none) and d1 = 0, stock's
| rotation spent; both kept under HARM OFF.
hmf_prepare:
        move.l  %d0,-(%sp)
        move.l  %d7,%d0
        bsr.w   hmf_owned
        tst.l   %d0
        bne.s   1f
        move.l  (%sp)+,%d0
        rts
1:      move.l  (%sp)+,%d0
        lea     -12(%sp),%sp
        movem.l %d2/%a0-%a1,(%sp)
        move.l  %d0,%d2                 | the NOTE
        move.l  %d7,-(%sp)
        jsr     hm_scale_play           | d0 = mask << 4 | tonic, -1 KEY OFF
        addq.l  #4,%sp
        move.l  %d0,-(%sp)
        move.l  %d2,-(%sp)
        jsr     hm_play                 | d0 = the pitch, -1 none
        addq.l  #8,%sp
        tst.l   %d0
        bpl.s   2f
        move.l  #256,%d0
2:      moveq   #0,%d1
        movem.l (%sp),%d2/%a0-%a1
        lea     12(%sp),%sp
        rts

| d0 pitch, d1 track -> d0 the nearest note of the track's scale under
| HARM (the scale stock and SCALES play); the pitch itself under HARM OFF,
| KEY OFF, or past 127.
hmf_quant:
        cmpi.l  #127,%d0
        bhi.s   9f
        move.l  %d0,-(%sp)
        move.l  %d1,%d0
        bsr.w   hmf_owned
        tst.l   %d0
        bne.s   1f
        move.l  (%sp)+,%d0
9:      rts
1:      lea     -12(%sp),%sp            | d1 d2 a0, then the pitch
        movem.l %d1-%d2/%a0,(%sp)
        move.l  %d1,%d2                 | the track
        move.l  %d2,%d0
        jsr     store_part_midi_context | d0 = bank * 4 + Part
        move.l  %d0,%d1
        move.l  %d2,%d0
        jsr     sc_track_ctx            | d0 = ID << 4 | tonic, -1 OFF
        move.l  %d0,%d1
        move.l  12(%sp),%d0             | the pitch
        tst.l   %d1
        bmi.s   2f
        jsr     sc_snap                 | keeps every register but d0
2:      movem.l (%sp),%d1-%d2/%a0
        lea     16(%sp),%sp
        rts

| d0 the followed root after TRAN, d1 the receiver -> d0 kept.
hmf_target:
        rts

| d0 voice, d1 old root, d2 new root, d7 receiver -> d0 = 256: FOLLOW's own
| response; HARM moves no held voice.
hmf_shift:
        move.l  #256,%d0
        rts
