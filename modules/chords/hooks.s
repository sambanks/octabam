| CHORDS FACTORY -- the hand-written part of the unit: SCALES' scale and
| STORE's channel lookups, STORE's file calls, the atelier's input layer and
| the file buffers. generate.py appends this to the compiled chords.c +
| adapter.c. The page itself is opened, closed and ticked by PAGES
| (ch_page_shown / _open / _close / _tick, adapter.c).
        .text
        .include "remix.inc"            | HAVE_SCALES, HAVE_HARM, HAVE_ARP, CH_CLIENT (STORE's client id)
        .globl  ch_scale, ch_channel, ch_layer, ch_keyboard
        .globl  ch_file_path, ch_file_open, ch_file_read, ch_file_write, ch_file_close
        .globl  ch_file_crc, ch_file_refuse, ch_st_answer, ch_path, ch_path2, ch_fbuf, ch_fsaved

| int32_t ch_scale(unsigned t): SCALES' scale of MIDI track t as
| mask << 4 | tonic, or -1 (KEY OFF, or no SCALES in the remix). TURING's tm_scale.
ch_scale:
        .if     HAVE_SCALES
        move.l  4(%sp),%d0
        jsr     sc_track                | d0 = ID << 4 | tonic, -1 for KEY OFF
        tst.l   %d0
        bmi.s   9f
        move.l  %d0,-(%sp)
        lsr.l   #4,%d0
        jsr     sc_mask                 | d0 = the ID's mask, 0 for no such ID
        move.l  (%sp)+,%d1
        tst.l   %d0
        beq.s   8f
        lsl.l   #4,%d0
        andi.l  #15,%d1
        or.l    %d1,%d0
9:      rts
8:      moveq   #-1,%d0
        rts
        .else
        moveq   #-1,%d0
        rts
        .endif

| int ch_harm_key(unsigned t, int pitch): the key that plays pitch on MIDI
| track t (SCALES' hm_key: itself unless the track has HARM ON).
| int ch_harm_sound(unsigned t, int key): the pitch that key plays there.
        .globl  ch_harm_key, ch_harm_sound
ch_harm_key:
        .if     HAVE_HARM
        jmp     hm_key
        .else
        move.l  8(%sp),%d0
        rts
        .endif
ch_harm_sound:
        .if     HAVE_HARM
        jmp     hm_sound
        .else
        move.l  8(%sp),%d0
        rts
        .endif

| int32_t ch_ascale(void): SCALES' Part scale (the audio tracks', FUNC + push
| encoder F) of the Part the pages edit, as mask << 4 | tonic, or -1 (OFF, no
| context, or no SCALES in the remix).
        .globl  ch_ascale
ch_ascale:
        .if     HAVE_SCALES
        jsr     store_part_ui_context   | d0 = bank * 4 + Part, or -1 (keeps the rest)
        tst.l   %d0
        bmi.s   8f
        move.l  %d0,%d1
        jsr     sc_part                 | d0 = ID << 4 | tonic, -1 for OFF
        tst.l   %d0
        bmi.s   8f
        move.l  %d0,-(%sp)
        lsr.l   #4,%d0
        jsr     sc_mask
        move.l  (%sp)+,%d1
        tst.l   %d0
        beq.s   8f
        lsl.l   #4,%d0
        andi.l  #15,%d1
        or.l    %d1,%d0
        rts
8:      moveq   #-1,%d0
        rts
        .else
        moveq   #-1,%d0
        rts
        .endif

| MACHINE ARP's half of the tracks' chords and the Kit's saved ones (its arp.c,
| file.c, page.c; C calls), nothing without it.
        .macro  AR_CALL fn
        .if     HAVE_ARP
        jmp     \fn
        .else
        moveq   #0,%d0
        suba.l  %a0,%a0                 | a pointer's 0 too
        rts
        .endif
        .endm
        .globl  ch_aud, ch_track, ch_track_done, ch_follow_put, ch_src_chord, ch_src_track
        .globl  ch_machine, ch_slots_ui, ch_slots_edit, ch_slots_play, ch_track_iv, ch_ar_key
ch_aud:         AR_CALL ar_audition
ch_track:       AR_CALL ar_ch_track
ch_track_done:  AR_CALL ar_set_done
ch_follow_put:  AR_CALL ar_follow_put
ch_src_chord:   AR_CALL ar_src_chord
ch_src_track:   AR_CALL ar_src_track
ch_machine:     AR_CALL ar_machine
ch_slots_ui:    AR_CALL ar_slots_ui
ch_slots_edit:  AR_CALL ar_slots_edit
ch_slots_play:  AR_CALL ar_slots_play
ch_track_iv:    AR_CALL ar_wave_chord
ch_ar_key:      AR_CALL ar_chord_key

| int32_t ch_keyboard(unsigned t, unsigned first, unsigned green): SCALES'
| sc_keyboard, the trig keys as a keyboard in the scale's colours with the
| green-masked keys green; 0 when nothing was drawn (KEY OFF, or no SCALES
| in the remix: adapter.c draws its own).
ch_keyboard:
        .if     HAVE_SCALES
        jmp     sc_keyboard
        .else
        moveq   #0,%d0
        rts
        .endif

| The scale's rows: SCALES' settings (C calls). ch_sc_have: 1 with SCALES in
| the remix (the rows are there), else 0 and every other call a stub.
| ch_sc_track(t): ID << 4 | tonic of the scale MIDI track t plays, -1 OFF;
| ch_sc_follows(t): 1 while it follows the Part scale; ch_sc_part(): the Part
| scale, -1 OFF; ch_sc_ptonic(): its tonic, kept while OFF; ch_sc_short(id,
| out): the scale's 4-character name; ch_sc_detents(enc, movement): stock's
| detents; the rest SCALES' own (scales.s "the scale settings outside ARP
| SETUP"): the Part scale's tonic, scale and chooser, and whether the UI's MIDI
| track follows it.
        .globl  ch_sc_have, ch_sc_track, ch_sc_follows, ch_sc_part, ch_sc_short, ch_sc_ptonic, ch_sc_detents
        .globl  ch_sc_key_turn, ch_sc_scale_turn, ch_sc_pick, ch_sc_follow, ch_sc_setup_put, ch_sc_setup_byte
ch_sc_have:
        moveq   #HAVE_SCALES,%d0
        rts
ch_sc_detents:
        move.l  8(%sp),%d0              | four counts a detent, at most one a call
        cmpi.l  #4,%d0
        ble.s   1f
        moveq   #4,%d0
1:      cmpi.l  #-4,%d0
        bge.s   2f
        moveq   #-4,%d0
2:      move.l  4(%sp),%d1
        pea     1024
        move.l  %d0,-(%sp)
        move.l  %d1,-(%sp)
        jsr     0x40032510
        lea     12(%sp),%sp
        rts
        .if     HAVE_SCALES
ch_sc_track:
        move.l  4(%sp),%d0
        jmp     sc_track
ch_sc_follows:
        jsr     store_part_ui_context
        move.l  %d0,%d1
        move.l  4(%sp),%d0
        jmp     sc_follows
ch_sc_part:
        jsr     store_part_ui_context
        move.l  %d0,%d1
        bmi.s   1f
        jmp     sc_part
1:      moveq   #-1,%d0
        rts
ch_sc_ptonic:
        jsr     store_part_ui_context
        move.l  %d0,%d1
        bmi.s   1f
        jmp     sc_ptonic
1:      moveq   #0,%d0
        rts
ch_sc_short:
        move.l  4(%sp),%d0
        jsr     sc_short
        movea.l 8(%sp),%a1
        move.b  (%a0)+,(%a1)+
        move.b  (%a0)+,(%a1)+
        move.b  (%a0)+,(%a1)+
        move.b  (%a0)+,(%a1)+
        clr.b   (%a1)
        rts
ch_sc_key_turn:     jmp     sc_ptonic_turn
ch_sc_scale_turn:   jmp     sc_pscale_turn
ch_sc_pick:         jmp     sc_part_pick
ch_sc_follow:       jmp     sc_track_follow
ch_sc_setup_put:    jmp     sc_setup_put
        .else
ch_sc_track:
ch_sc_part:
        moveq   #-1,%d0
        rts
ch_sc_follows:
ch_sc_ptonic:
ch_sc_short:
ch_sc_key_turn:
ch_sc_scale_turn:
ch_sc_pick:
ch_sc_follow:
ch_sc_setup_put:
        moveq   #0,%d0
        rts
        .endif

| int32_t ch_sc_setup_byte(unsigned t, unsigned offset): that byte of MIDI
| track t's SETUP in the Part the pages edit (as ch_channel), -1 none.
ch_sc_setup_byte:
        move.l  %d2,-(%sp)
        jsr     store_part_ui_context
        tst.l   %d0
        bmi.s   1f
        move.l  %d0,%d1
        move.l  8(%sp),%d0
        move.l  12(%sp),%d2
        jsr     store_part_midi_read
1:      move.l  (%sp)+,%d2
        rts

| int32_t ch_channel(unsigned t): byte 0 of MIDI track t's SETUP (CHAN: 0
| off, else channel + 1) in the Part the pages edit, through STORE's Part
| service (it preserves every register but d0); -1 when STORE has none.
ch_channel:
        move.l  %d2,-(%sp)
        jsr     store_part_ui_context   | d0 = bank * 4 + Part, or -1
        tst.l   %d0
        bmi.s   1f
        move.l  %d0,%d1
        move.l  8(%sp),%d0              | the track
        moveq   #0,%d2                  | SETUP byte 0, CHAN
        jsr     store_part_midi_read
1:      move.l  (%sp)+,%d2
        rts

| ---- STORE's file calls in the C convention (modules/store/store.s: a0, a1,
| d0 in, d0 out, a2 = the context; each clobbers d0, d1, a0, a1), as TURING's.
ch_file_path:                           | (format, out)
        movea.l 4(%sp),%a0
        movea.l 8(%sp),%a1
        moveq   #0,%d0
        jmp     store_path
ch_file_open:                           | (path, mode) -> d0 < 0 failed
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        movea.l 12(%sp),%a1
        lea     ch_ctx,%a2
        jsr     store_fopen
        movea.l (%sp)+,%a2
        rts
ch_file_read:                           | (buffer, length) -> 1 done
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        move.l  12(%sp),%d0
        lea     ch_ctx,%a2
        jsr     store_fread
        movea.l (%sp)+,%a2
        rts
ch_file_write:
        move.l  %a2,-(%sp)
        movea.l 8(%sp),%a0
        move.l  12(%sp),%d0
        lea     ch_ctx,%a2
        jsr     store_fwrite
        movea.l (%sp)+,%a2
        rts
ch_file_close:
        move.l  %a2,-(%sp)
        lea     ch_ctx,%a2
        jsr     store_fclose
        movea.l (%sp)+,%a2
        rts
ch_file_crc:                            | (data, length) -> the CRC-32
        movea.l 4(%sp),%a0
        move.l  8(%sp),%d0
        moveq   #0,%d1
        jmp     store_crc32
ch_file_refuse:
        moveq   #CH_CLIENT,%d0
        moveq   #0,%d1
        jmp     store_refuse
ch_st_answer:                           | d0 = IGNORE / OVERWRITE / BACKUP
        move.l  %d0,-(%sp)
        jsr     ch_answer
        addq.l  #4,%sp
        rts

| ---- CHORDS, a trig mode of the MIDI tracks (FUNC + DOWN's list) ----------
|
| The MIDI list is TRACKS, CHROMATIC, CHORDS, QUICK MUTE: modes 0, 1, 2, 4
| (stock's is 0, 1, 4; mode 2 is SLOTS, which MIDI never had). Stock places
| the list's cursor at min(mode, rows - 1) (0x4007edb0), so CHORDS goes in
| row 2 and QUICK MUTE stays the last. In MIDI mode, mode 2's keys and LEDs
| are CHORDS'; in audio mode they stay SLOTS'.
| CH_HERE: Z clear where CHORDS answers mode 2 (MIDI mode, or a WAVE track in
| audio mode: adapter.c ch_here); every register kept (movem and lea leave
| the flags).
        .macro  CH_HERE
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        jsr     ch_here
        tst.l   %d0
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        .endm

        .globl  ch_midimodes, ch_labels, ch_lbl_list, ch_lbl_bar, ch_mode_key, ch_mode_led
        .balign 4
ch_midimodes:
        .long   0, 1, 2, 4
| Stock's names (0x400beb72) with mode 2 CHORDS, read in MIDI mode only.
ch_labels:
        .long   0x400b5f4b, 0x400b5366, ch_chords_name, 0x400b6cb9, 0x400b5376, 0x400b5381
ch_chords_name:
        .asciz  "CHORDS"
        .balign 2

| 0x400359fa, the list's drawer: `move.l #0x400beb72,%d6`, the names.
ch_lbl_list:
        move.l  #0x400beb72,%d6
        CH_HERE                         | MIDI mode, or a WAVE track
        beq.s   1f
        move.l  #ch_labels,%d6
1:      jmp     0x40035a00

| 0x40036046, the mode's name drawn on the screen: `lea 0x400beb72,%a0`.
ch_lbl_bar:
        lea     0x400beb72,%a0
        CH_HERE
        beq.s   1f
        lea     ch_labels,%a0
1:      jmp     0x4003604c

| 0x40050294, the trig key handler's mode 2 (its jump table at 0x4005020a;
| a0 = the key, d2 = 1 pressed, 0 let go): in MIDI mode the key's chord, then stock's tail (the LEDs
| asked again); in audio mode SLOTS, as displaced.
ch_mode_key:
        CH_HERE
        beq.s   1f
        move.l  %d2,-(%sp)
        move.l  %a0,-(%sp)
        jsr     ch_chord_key
        addq.l  #8,%sp
        jmp     0x400502d4
1:      move.l  %d2,-(%sp)
        move.l  0x460d16f8,%d0
        jmp     0x4005029c

| 0x400441f6, the trig LED pass's mode 2: in MIDI mode the slots' LEDs, then
| where stock's SLOTS branch goes when it is done (0x400444f8).
ch_mode_led:
        CH_HERE
        beq.s   1f
        jsr     ch_leds
        jmp     0x400444f8
1:      mvz.b   0x100b14cc,%d0
        jmp     0x400441fc

| 0x40035f92, the trig mode box's header for mode 2 (SLOTS' page, 1-16): in
| MIDI mode CHORDS' count, n/16, then stock's end of the header.
        .globl  ch_box_head, ch_box_pic, ch_box_bar, ch_kbd_pass

| 0x40044006, the trig LED pass's trig mode test: with CHORDS' page open and
| FUNC held (the trig keys type notes), its keyboard (ch_kbd_leds), then the
| pass's common end, as the mode 2 branch (ch_mode_led); else stock's test.
ch_kbd_pass:
        tst.l   ch_ns_on                | the saved chords' editor
        beq.s   1f
        tst.l   0x46c7dd26
        beq.s   1f
        jsr     ch_kbd_leds
        jmp     0x400444f8
1:      move.l  0x460d16f0,%d0
        jmp     0x4004400c
ch_box_head:
        CH_HERE
        beq.s   1f
        jsr     ch_box_header
        jmp     0x4003601a
1:      move.l  0x460d16f8,%d0
        jmp     0x40035f98

| 0x40043664, stock's MIDI CHROMATIC note (track, note, 1 pressed / 0 let go;
| its callers 0x4004fddc and 0x4005024a): with a chord on the track, or a scale
| to play the key on, ours (ch_midi_key); else stock's, as displaced.
        .globl  ch_midi_key_hook
ch_midi_key_hook:
        .if     HAVE_ARP
        move.l  12(%sp),-(%sp)
        move.l  12(%sp),-(%sp)
        move.l  12(%sp),-(%sp)
        jsr     ch_midi_key
        lea     12(%sp),%sp
        tst.l   %d0
        bne.s   1f
        .endif
        lea     -20(%sp),%sp
        movem.l %d2-%d5/%a2,(%sp)
        jmp     0x4004366c
1:      rts

| 0x40044b74, the box's picture for mode 2 (SLOTS' cells): in MIDI mode
| CHORDS' (ch_box_picture), then the picture's common end.
ch_box_pic:
        CH_HERE
        beq.s   1f
        jsr     ch_box_picture
        jmp     0x400453e2
1:      pea     0xa
        pea     0x3d
        jmp     0x40044b7c

| 0x40045502, the box's sample bar for modes 2 / 3 (SLOTS, SLICES: the play
| position of the audio track's sample, x 61..117, y 8..9): in MIDI mode
| CHORDS has no sample, so none (on to the refresh's common end).
ch_box_bar:
        CH_HERE
        beq.s   1f
        jmp     0x400455f2
1:      pea     0x1
        pea     0x9
        jmp     0x4004550a

| 0x400458b0 / 0x400458e4, FUNC + LEFT / RIGHT's trig mode test in 0x400458a0
| (key, pressed), the CHROMATIC octave: in CHORDS (trig mode 2, ch_here: a
| MIDI track or a WAVE track) the same as CHROMATIC, so the octave steps there
| too (MIDI's 0..10; audio stock's word, or SCALE QUANTIZER's qz_oct on a track
| it takes for a synth). d1 = pressed.
        .globl  ch_oct_l, ch_oct_r, ch_qz_oct
ch_oct_l:
        moveq   #1,%d0
        cmp.l   0x460d16f0,%d0
        beq.s   1f
        bsr.s   .Lch_oct2
        tst.l   %d0
        beq.s   9f
        moveq   #1,%d0
1:      jmp     0x400458bc
9:      jmp     0x4004593c
ch_oct_r:
        moveq   #1,%d0
        cmp.l   0x460d16f0,%d0
        beq.s   1f
        bsr.s   .Lch_oct2
        tst.l   %d0
        beq.s   9f
        moveq   #1,%d0
1:      jmp     0x400458ee
9:      jmp     0x4004593c
.Lch_oct2:                              | d0 = 1: trig mode 2 where CHORDS answers; d1, a0, a1 kept
        moveq   #2,%d0
        cmp.l   0x460d16f0,%d0
        bne.s   8f
        lea     -12(%sp),%sp
        movem.l %d1/%a0-%a1,(%sp)
        jsr     ch_here
        movem.l (%sp),%d1/%a0-%a1
        lea     12(%sp),%sp
        tst.l   %d0                     | MIDI mode, or a WAVE track
        bne.s   7f
8:      moveq   #0,%d0
        rts
7:      moveq   #1,%d0
        rts

| int32_t ch_wave_ok(void): nonzero when a WAVE CF in the image plays
| CHORDS' chords (it defines wcf_chords_api and asks ch_wave_chord for a chord
| key's notes at its START); 0 otherwise, and CHORDS leaves the audio tracks
| to stock.
        .globl  ch_wave_ok
        .weak   wcf_chords_api
ch_wave_ok:
        move.l  #wcf_chords_api,%d0
        rts

| int32_t ch_qz_oct(void): SCALE QUANTIZER's qz_oct (its keys.s, pinned at
| 0x400d2cb0 + 44), -4..+4; 0 without it in the remix.
ch_qz_oct:
        .if     HAVE_SCALE_QUANTIZER
        mvs.b   0x400d2cdc,%d0
        .else
        moveq   #0,%d0
        .endif
        rts

| TRIG + UP (adapter.c, ch_trig_up): ch_up_layer, pushed while trig keys are
| held on a MIDI track, takes UP's press; the chooser's window then pushes
| ch_pk_layer: UP / DOWN (with stock's repeat, as SCALES'), YES, NO. Key
| records as SCALES' (code, 0, press, 0, repeat, 0, 0, delay, rate).
        .globl  ch_up_layer, ch_pk_layer, ch_pk_icon
        .balign 4
ch_up_layer:
        .long   0, ch_up_keys, ch_no_encs, 0, 0, -1, -1
ch_up_keys:
        .byte   0x33, 0
        .long   ch_trig_up, 0, 0, 0, 0
        .word   0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0
ch_pk_layer:
        .long   0, ch_pk_keys, ch_no_encs, 0, 0, -1, -1
ch_pk_keys:
        .byte   0x33, 0                 | UP
        .long   ch_pk_ud, 0, ch_pk_ud, 0, 0
        .word   15, 5
        .byte   0x20, 0                 | DOWN
        .long   ch_pk_ud, 0, ch_pk_ud, 0, 0
        .word   15, 5
        .byte   0x31, 0                 | YES
        .long   ch_pk_yes, 0, 0, 0, 0
        .word   0, 0
        .byte   0x32, 0                 | NO
        .long   ch_pk_close, 0, 0, 0, 0
        .word   0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0
ch_no_encs:
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .balign 4
| The title's icon: SCALES' keyboard (a stock icon record: 19 x 9, a long a
| column, the column in its top bits; the second plane all set, as stock's)
| with three of its white keys marked, a chord.
ch_pk_icon:
        .long   0x13, 0x09, 0x01, ch_pk_icon_p0, ch_pk_icon_p1
ch_pk_icon_p0:
        .long   0xff800000, 0x86800000, 0xfc800000, 0xff800000, 0xfc800000
        .long   0xfc800000, 0xff800000, 0xfc800000, 0x80800000, 0xff800000
        .long   0x86800000, 0xfc800000, 0xff800000, 0xfc800000, 0xfc800000
        .long   0xff800000, 0xfc800000, 0x86800000, 0xff800000
ch_pk_icon_p1:
        .rept   19
        .long   0xff800000
        .endr

| The trig keys: one stub per key for its press and its release, each passing
| its own code, so nothing hangs on the arguments stock's dispatcher passes.
        .irp    k, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
ch_kd_\k:
        pea     \k
        jsr     ch_key_down
        addq.l  #4,%sp
        rts
ch_ku_\k:
        pea     \k
        jsr     ch_key_up
        addq.l  #4,%sp
        rts
        .endr

| The atelier's input layer, as the stock ones: {0, keys, encoders, 0, 0, -1,
| -1}. Key records, 26 B: {code, 0, press, release, repeat, aux, 0, delay,
| rate}; encoder records, 22 B: {index, 0, handler, 16 B}. The sixteen trig
| keys choose a slot (FUNC: the keyboard), so the sequencer's trigs are not
| edited under the page; the six pushes are swallowed; LEVEL passes.
        .balign 4
ch_layer:
        .long   0, CH_KEYS, CH_ENCS, 0, 0, -1, -1
CH_KEYS:
        .irp    k, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
        .byte   \k, 0
        .long   ch_kd_\k, ch_ku_\k, 0, 0, 0
        .word   0, 0
        .endr
        .irp    k, 0x38, 0x39, 0x3a, 0x3b, 0x3c, 0x3d
        .byte   \k, 0
        .long   ch_page_push, 0, 0, 0, 0
        .word   0, 0
        .endr
        .byte   0x31, 0                 | YES
        .long   ch_key_yes, 0, 0, 0, 0
        .word   0, 0
        .byte   0x2d, 0                 | FUNC held: YES keeps the chord last played (a sub-map, TRAPS trap-func-layer)
        .long   -1, -1, -1, CH_FLAYER, 0
        .word   0, 0
        .byte   0xff, 0
        .space  24
        .balign 4
CH_FLAYER:
        .long   0, CH_FKEYS, 0, 0, 0, -1, -1
CH_FKEYS:
        .byte   0x31, 0
        .long   ch_key_keep, 0, 0, 0, 0
        .word   0, 0
        .byte   0xff, 0
        .space  24
CH_ENCS:
        .irp    k, 0, 1, 2, 3, 4, 5
        .byte   \k, 0
        .long   ch_page_enc, 0, 0, 0, 0
        .endr
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0

| The SCALE row's layer: the knobs and their presses (ch_page_enc /
| ch_page_push); the trig keys stay stock's.
        .balign 4
        .globl  ch_sc_layer
ch_sc_layer:
        .long   0, CH_SC_KEYS, CH_ENCS, 0, 0, -1, -1
CH_SC_KEYS:
        .irp    k, 0x38, 0x39, 0x3a, 0x3b, 0x3c, 0x3d
        .byte   \k, 0
        .long   ch_page_push, 0, 0, 0, 0
        .word   0, 0
        .endr
        .byte   0xff, 0
        .space  24

| ---- the editor in MIDI NOTE SETUP (adapter.c ch_ns_*) ----------------------
|
| 0x40059948, NOTE SETUP's open, its layer pushed, before its draw: `movea.l
| 0x400bc6e4,%a0` (the draw's pointer). Ours goes on top: UP / DOWN choose
| the row (stock's NOTE SETUP layer swallows them), and on a chord row
| ch_layer takes the knobs, their presses and the trig keys.
        .globl  ch_ns_open_hook, ch_ns_close_hook, ch_ns_draw_hook, ch_ns_layer
ch_ns_open_hook:
        jsr     ch_ns_opened
        movea.l 0x400bc6e4,%a0
        jmp     0x4005994e
| 0x40056808, NOTE SETUP's close (its window record's, and every other setup
| opener's): `tst.l 0x400bc6c0`, the window. Our layers go first.
ch_ns_close_hook:
        jsr     ch_ns_closed
        tst.l   0x400bc6c0
        jmp     0x4005680e
| 0x40036548, NOTE SETUP's draw: stock's whole draw, then ours over it (the
| left panel; a chord row's cells). Displaced: its frame, 52 bytes, and the
| save of d2-d7/a2-a6.
ch_ns_draw_hook:
        bsr.s   .Lns_stock
        jmp     ch_ns_draw
.Lns_stock:
        lea     -52(%sp),%sp
        movem.l %d2-%d7/%a2-%a6,(%sp)
        jmp     0x40036550
| UP / DOWN with stock's repeat (NOTE SETUP's own records: delay 15, rate 4).
        .balign 4
ch_ns_layer:
        .long   0, ch_ns_keys, 0, 0, 0, -1, -1
ch_ns_keys:
        .byte   0x33, 0                 | UP
        .long   ch_ns_ud, 0, ch_ns_ud, 0, 0
        .word   15, 4
        .byte   0x20, 0                 | DOWN
        .long   ch_ns_ud, 0, ch_ns_ud, 0, 0
        .word   15, 4
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0

| ---- the kits menu (adapter.c ch_km_*), over the stock list's layer: RIGHT and
| LEFT; in CHORD FACTORY, UP and DOWN too.
        .globl  ch_km_layer, ch_km2_layer
        .balign 4
ch_km_layer:
        .long   0, CH_KM_KEYS, 0, 0, 0, -1, -1
CH_KM_KEYS:
        .byte   0x21, 0                 | RIGHT
        .long   ch_km_right, 0, 0, 0, 0
        .word   0, 0
        .byte   0x34, 0                 | LEFT
        .long   ch_km_left, 0, 0, 0, 0
        .word   0, 0
        .byte   0xff, 0
        .space  24
        .balign 4
ch_km2_layer:
        .long   0, CH_KM2_KEYS, 0, 0, 0, -1, -1
CH_KM2_KEYS:
        .byte   0x33, 0
        .long   ch_km_ud, 0, ch_km_ud, 0, 0
        .word   15, 5
        .byte   0x20, 0
        .long   ch_km_ud, 0, ch_km_ud, 0, 0
        .word   15, 5
        .byte   0xff, 0
        .space  24

| The file's buffers, in the image (zero at boot, unlike .bss: TRAPS
| trap-dram-bss). STORE_CTX: the stock file object and its 4 KB buffer.
        .balign 4
ch_ctx:         .space  4120
ch_path:        .space  260
ch_path2:       .space  260
ch_fbuf:        .space  3584            | CH_FILE_B (chords.h's ch_pack)
ch_fsaved:      .space  3584
