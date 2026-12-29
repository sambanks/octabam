| SCALES -- one catalogue of scales for every module, a scale chooser, and
| the CHROMATIC trig keys lit with the scale.
|
| The catalogue. A scale is a 12-bit mask over the semitones above its
| tonic: bit d set = d semitones above the tonic is in the scale (bit 0,
| the tonic, always). Written from the tonic up, IONIAN is 1010 1101 0101
| (C . D . E F . G . A . B), the word 0xab5. A scale's ID (1..SC_COUNT)
| names it for good: a saved ID never changes meaning, a new scale takes
| the next ID. IDs 1..127 are the catalogue's, 128..254 kept for scales a
| module declares, 0 and 255 never a scale. The chooser groups the IDs in
| families (MAJOR and its modes, MELODIC MINOR and its modes, ...) in the
| order of sc_order, not of the IDs, so a later scale joins any family.
|
| The service (README "Service"), register calls, d0-d1/a0-a1 scratch:
|   sc_count    -> d0 = SC_COUNT
|   sc_mask     d0 ID -> d0 = its mask, 0 for no such ID
|   sc_name     d0 ID -> a0 = its name (the chooser's), d0 = 0 for no such ID
|   sc_short    d0 ID -> a0 = its 4-character name (the KEY field's)
|   sc_family   d0 ID -> d0 = its family 0..SC_FAMILIES-1, -1 for no such ID
|   sc_snap     d0 note 0..127, d1 = ID << 4 | tonic -> d0 = the nearest
|               note of that scale (ties downward); every other register kept
|   sc_pick     d0 the ID shown first, a0 = a routine to call with the ID
|               chosen (d0): the chooser (C call, UI task only)
|   sc_track    d0 MIDI track 0..7 -> d0 = ID << 4 | tonic, -1 for KEY OFF
|   sc_keyboard (C call) track, first note, green mask: the sixteen trig
|               LEDs as a keyboard from that note, in the CHROMATIC keys'
|               colours for the track's scale (tonic yellow, scale red,
|               rest dark); a key whose mask bit is set green instead (the
|               caller's notes). d0 = 1, or 0 and nothing drawn on KEY OFF
|
| The chooser is a window of MAIN MENU's size, drawn as PERSONALIZE: the
| families, then the chosen family's scales; RIGHT / YES enters a family,
| LEFT goes back, YES picks a scale, NO closes it.
|
| A MIDI track's scale. Its KEY (ARP SETUP, setup record +0x11) keeps the
| tonic and, for the seven diatonic modes, the mode -- the values stock
| (1..24) and MIDI SCALES (25..84) gave it, so a project saved with either
| plays as before. A scale outside those seven keeps its ID in sc_lib (a
| byte per bank, Part and track), saved with the project in scales.work (a
| STORE client); the native setup record has no byte to spare (MIDI FOLLOW
| and radiohagen's MIDI Harmony hold its unused slots). The KEY then holds the tonic in
| Major or Minor (the scale's third), what stock plays for it, and the ID
| holds while the KEY agrees with it: OFF, or that Major / Minor on any
| tonic. A KEY changed another way (a Part reload or paste, stock) gives
| the KEY's own mode back. ID 0: the KEY's own mode.
|
| ARP SETUP's KEY (encoder F): turned, the tonic (OFF, C .. B), the scale
| kept; pressed and released without a turn, the chooser. The sequencer's
| and the arpeggiator's notes snap to the scale at stock's output
| quantization point (0x4009fb58); stock's Major / Minor stay stock's.
|
| The CHROMATIC keys. Stock's trig-LED pass (0x40043fdc), in CHROMATIC trig
| mode (0x460d16f0 = 1), draws C major whatever the track's KEY: key k,
| n = k mod 12, n 0 is C (red and green, yellow), the white keys red, the
| black keys dark. This draws the scale kl_source gives for the current
| track instead, in the same colours: the tonic yellow, the scale's other
| notes red, the notes outside it dark. No scale: stock's own loop runs.
| kl_source is the one question the display asks (README "Sources"); on a
| MIDI track sc_track answers it (key 1 = C, as stock's keyboard is), on an
| audio track SCALE QUANTIZER when the remix has it (its SCALE on its ROOT,
| key 1 = ROOT, as its keyboard plays).
|
| Detour at 0x400442e2, the CHROMATIC branch's first instructions
| (`clrl %d5; clrl %d4; clrl %d6; lea SET_LEVEL,%a3`). The pass saved
| d2-d6/a2-a5 at its entry, so the loop keeps its state there; the LED
| routines and the sources are C calls (d0-d1/a0-a1 scratch). After the
| 16th key, stock goes to 0x400444f4 with d3 = 0, which is where this one
| ends.
|
| Stock runs the pass when a key or a mode change asks the LED dispatcher
| for it, not when a KEY, a SCALE or a ROOT is turned. Detour at
| 0x40056ab8, the UI task's per-tick routine (`tstl 0x460d1e4c`): in
| CHROMATIC, kl_tick asks the source again and, when the answer differs
| from what the keyboard shows, asks the dispatcher for the trig LEDs
| (0x4007e998(0)), as stock does after a CHROMATIC key. The same tick
| watches encoder F's push switch while ARP SETUP is open.

        .include "remix.inc"            | HAVE_SCALE_QUANTIZER, SC_CLIENT (STORE's client id)

        .text
        .globl  sc_count, sc_mask, sc_name, sc_short, sc_family, sc_snap
        .globl  sc_pick, sc_track, sc_win, sc_keyboard
        .globl  sc_audio, sc_audio_mask, sc_audio_set, sc_alib
        .globl  kl_chromatic, kl_source, kl_tick
        .globl  sc_encoder, sc_output, sc_format, sc_lib
        .globl  sc_st_loadall_pre, sc_st_loadmask_pre, sc_st_newproj, sc_st_bankw_post
        .globl  sc_st_pstore_pre, sc_st_pstore_post, sc_st_preload_post, sc_st_partclear
        .globl  sc_st_answer
        .globl  sc_part, sc_part_mask, sc_follows, sc_kit_put, sc_kit_get, sc_track_ctx
        .globl  sc_key_turn, sc_scale_turn, sc_key_pick, sc_setup_put
        .globl  sc_ptonic, sc_ptonic_turn, sc_pscale_turn, sc_part_pick, sc_track_follow, sc_detents  | the kits menu, AMP SETUP
        .balign 2

        .equ    SC_COUNT,  52
        .equ    SC_FAMILIES, 9
        .equ    DIATONIC,  7            | IDs 1..7: the KEY's own modes, kept as 0
        .equ    MINOR,     5            | the KEY's mode of natural Minor (ID 6)
        .equ    STOCK_KEYS, 24          | stock's KEY values: 12 tonics x Major / Minor
        .equ    LAST_KEY,  84           | MIDI SCALES' last KEY value

        .equ    SCALE_AT,  0x400d2ca8   | SCALE QUANTIZER: d0 := the ROOT-rotated SCALE mask, 0 OFF; clobbers a0
        .equ    NV_ROOT,   0x100b14ee   | SCALE QUANTIZER: ROOT, 0..11 = C .. B
        .equ    SET_LEVEL, 0x400135b0   | (id, level): the LED's brightness nibble, sent when it changes
        .equ    LED_ON,    0x400131a0   | (id): the LED's bitmap bit set
        .equ    CUR_TRACK, 0x80000000   | byte: the UI's current track
        .equ    MIDI_MODE, 0x80000012   | long: nonzero in MIDI mode
        .equ    LIVE_SETUP, 0x46c76de0  | + 68 * t + offset: MIDI track t's live setup byte
        .equ    KEY,       0x11         | the setup record's KEY
        .equ    TRIG_MODE, 0x460d16f0   | long: the trig mode, 1 = CHROMATIC
        .equ    LED_PASS,  0x4007e998   | (slot): the LED dispatcher; slot 0 runs the trig-LED pass
        .equ    TICK_BACK, 0x40056abe   | the per-tick routine after its first instruction
        .equ    TICK_FLAG, 0x460d1e4c   | what that instruction tests
        .equ    STOCK_LOOP, 0x400442ee  | stock's loop, after the displaced span
        .equ    LOOP_DONE, 0x400444f4   | stock after the 16th key, d3 = 0
        .equ    FULL,      15

        .equ    UI_TRACK,  0x100b14cc   | byte: the setup windows' MIDI track
        .equ    UI_PART,   0x100b14cf   | byte: the current Part
        .equ    CUR_BANK,  0x80000002   | byte: the current bank
        .equ    F_COPY,    0x40016388   | (dst path, src path, 0) -> < 0 error
        .equ    FMAGIC,    0x53434c53   | 'SCLS': scales.work's header
        .equ    LIB_B,     512          | 16 banks x 4 Parts x 8 tracks, an ID each
        .equ    LIB_A,     128          | 16 banks x 4 Parts, an audio scale each: ID byte, tonic byte
        .equ    LIB_T,     640          | sc_lib then sc_alib: what scales.work version 2 holds
        .equ    LIB_O,     128          | 16 banks x 4 Parts, a word each: sc_own
        .equ    LIB_T3,    768          | sc_lib, sc_alib, sc_own: what scales.work version 3 holds
        .equ    TRACKS_SET, 15          | sc_own: the low byte says which tracks have their own scale
        .equ    PART_SET,  14           | sc_own: sc_alib holds the Part scale
        .equ    BOTH_SET,  0xc000
        .equ    NV_SCALE,  0x100b14ec   | SCALE QUANTIZER: SCALE, 0 OFF, 1..24
        .equ    FUNC_HELD, 0x46c7dd26   | long: nonzero while FUNC is held
        .equ    BANK_RAM,  0x46c82456   | long: the current bank's RAM
        .equ    PART_SETUP, 0x8f262     | + bank RAM + 0x18b2 * p + 0x24 * t: the Part's setup record
        .equ    CS1_SETUP, 0x100a53b0   | + 0x18b2 * p + 0x24 * t: its CS1 mirror
        .equ    PART_LEN,  0x18b2
        .equ    DIRTY_BANK, 0x95048     | + bank RAM: byte, 1 << p = the Part unsaved
        .equ    DIRTY,     0x100b145e   | byte, 1 << p
        .equ    CHANGED_BANK, 0x9b332   | + bank RAM: long 1 (MIDI_TRACKS.md section 3)
        .equ    CHANGED,   0x100f8598   | long 1
        .equ    EDIT_OPEN, 0x40027de4   | what stock's setup writers call first
        .equ    EDIT_DONE, 0x40027e00   | ... and after the stores
        .equ    ARP_WINDOW, 0x400cfebe  | long: ARP SETUP's window, 0 closed
        .equ    ARP_DRAW,  0x40079d48   | () ARP SETUP's draw
        .equ    NS_WINDOW, 0x400bc6c0   | long: MIDI NOTE SETUP's window, 0 closed
        .equ    NS_DRAW,   0x40036548   | () NOTE SETUP's draw
        .equ    KEY_DONE,  0x4007a3ea   | ARP SETUP's KEY store, d5 = the change
        .equ    KEY_OTHER, 0x4007a4cc   | ARP SETUP's handler for encoders past F
        .equ    UI_DELTA,  0x40032510   | (encoder, movement, 1024): stock's detent accumulator
        .equ    OUT_STOCK, 0x4009fb5e   | stock's output quantization
        .equ    OUT_DONE,  0x4009fb80   | ... and after it
        .equ    LIST_OPEN, 0x460e5e30   | long: nonzero while stock's list window is open
        .equ    WCREATE,   0x4005829c   | (w, h, x, 0, class, closed) -> the window
        .equ    WDESTROY,  0x40055db4   | (&window): destroyed, the screen dirty, the handle 0
        .equ    WTITLE,    0x40057c84   | (window, title, 0): its frame and title band
        .equ    WINSIDE,   0x400356a8   | (surface): the inside cleared
        .equ    LPUSH,     0x40031494   | (layer): its keys before the others
        .equ    LPOP,      0x4003146c   | (layer)
        .equ    FONT,      0x400ba876   | the small UI font
        .equ    TEXT,      0x40012bd8   | (font, surface, x, y, limit, string)
        .equ    TEXTW,     0x40012f30   | (font, limit, string) -> its width
        .equ    TEXTFIT,   0x40012f88   | (font, width, string) -> the characters that fit
        .equ    ICON,      0x400128a8   | (icon, surface, x, y)
        .equ    RULE,      0x40011910   | (surface, x, y, w, h)
        .equ    BOX,       0x40012254   | (surface, x1, y1, x2, y2, mode): -1 inverts
        .equ    SPRINTF,   0x40013a08   | (buffer, format, ...)
        .equ    SCRDIRTY,  0x46c7c72c   | long: the screen to send
        .equ    TITLE_FMT, 0x400b5dcf   | MAIN MENU's band: "%.10s/%.32s", the set, the project
        .equ    SET_NAME,  0x100f8481
        .equ    PROJ_NAME, 0x100f8378
        .equ    ARROW_UP,  0x400b4315   | PERSONALIZE's scroll arrows
        .equ    ARROW_DOWN, 0x400b4317
        .equ    WINW,      118          | MAIN MENU's window: 118 by 64 at x -1 (0x400cbf58)
        .equ    WINH,      64
        .equ    WINX,      -1
        .equ    WINCLASS,  5            | STEMS's class, not MAIN MENU's 1
        .equ    VISIBLE,   5            | PERSONALIZE's rows
        .equ    ROW_PITCH, 7
        .equ    ROW0_Y,    34           | the first row's bar; its text one up
        .equ    VALUE_X,   77
        .equ    BAR_X1,    3
        .equ    BAR_X2,    107
        .equ    KUP,       0x33
        .equ    DIALOG_OPEN, 0x460e5cd0 | long: nonzero while a stock dialog owns the keys
        .equ    TEXT_OPEN, 0x460e7612   | long: nonzero while a text editor is open
        .equ    PUSH_F,    0x46c7d8de+0x10+0x3d*0x18 | long: nonzero while encoder F is pushed (key 0x3d)

| ==== the catalogue ========================================================

sc_count:
        moveq   #SC_COUNT,%d0
        rts

| d0 ID -> d0 = ID - 1, Z clear and the carry clear for an ID in 1..SC_COUNT.
sc_index:
        subq.l  #1,%d0
        cmpi.l  #SC_COUNT,%d0
        rts                             | bcc: no such ID (0 wraps to 0xffffffff)

sc_mask:
        bsr.s   sc_index
        bcc.s   1f
        lea     sc_masks,%a0
        mvz.w   (%a0,%d0.l*2),%d0
        rts
1:      moveq   #0,%d0
        rts

sc_name:
        bsr.s   sc_index
        bcc.s   1f
        lea     sc_names,%a0
        move.l  (%a0,%d0.l*4),%a0
        moveq   #1,%d0
        rts
1:      moveq   #0,%d0
        rts

sc_short:
        bsr.s   sc_index
        bcc.s   1f
        lea     sc_shorts,%a0
        lsl.l   #2,%d0
        adda.l  %d0,%a0
        moveq   #1,%d0
        rts
1:      moveq   #0,%d0
        rts

sc_family:
        bsr.s   sc_index
        bcc.s   1f
        lea     sc_families,%a0
        mvz.b   (%a0,%d0.l),%d0
        rts
1:      moveq   #-1,%d0
        rts

| d0 note, d1 = ID << 4 | tonic -> d0 = the nearest note in the scale, ties
| downward (MIDI SCALES' rule); an unknown ID or a note past 127: d0 kept.
sc_snap:
        lea     -24(%sp),%sp
        movem.l %d1-%d5/%a0,(%sp)
        move.l  %d0,%d2                 | the note
        cmpi.l  #127,%d2
        bhi.s   9f
        move.l  %d1,%d3
        andi.l  #15,%d3                 | the tonic
        move.l  %d1,%d0
        lsr.l   #4,%d0
        bsr.w   sc_mask
        move.l  %d0,%d4                 | the mask
        beq.s   9f
        moveq   #0,%d5                  | the distance
1:      move.l  %d2,%d0
        sub.l   %d5,%d0
        bmi.s   2f
        bsr.s   3f
        bne.s   8f
2:      move.l  %d2,%d0
        add.l   %d5,%d0
        cmpi.l  #127,%d0
        bhi.s   4f
        bsr.s   3f
        bne.s   8f
4:      addq.l  #1,%d5
        bra.s   1b
| d0 note -> Z clear when its degree above the tonic is in the mask.
3:      move.l  %d0,%d1
        sub.l   %d3,%d1
        addi.l  #120,%d1                | >= 0 for any note and tonic
5:      cmpi.l  #12,%d1
        blt.s   6f
        subi.l  #12,%d1
        bra.s   5b
6:      btst    %d1,%d4
        rts
8:      move.l  %d0,%d2
9:      move.l  %d2,%d0
        movem.l (%sp),%d1-%d5/%a0
        lea     24(%sp),%sp
        rts

| ==== a MIDI track's scale =================================================

| d0 KEY value -> d0 = mode << 4 | tonic (mode in kl_masks' order: MAJ DOR
| PHR LYD MIX MIN LOC = ID - 1), -1 for OFF or past MIDI SCALES' values.
sc_key_decode:
        tst.l   %d0
        beq.s   9f
        cmpi.l  #LAST_KEY,%d0
        bhi.s   9f
        cmpi.l  #STOCK_KEYS,%d0
        bhi.s   2f
        subq.l  #1,%d0                  | stock: (tonic << 1) | Minor
        move.l  %d0,%d1
        lsr.l   #1,%d0                  | the tonic
        andi.l  #1,%d1
        beq.s   1f
        ori.l   #MINOR << 4,%d0
1:      rts
2:      subi.l  #STOCK_KEYS + 1,%d0     | MIDI SCALES: 5 modes a tonic, DOR PHR LYD MIX LOC
        moveq   #0,%d1
3:      cmpi.l  #5,%d0
        blt.s   4f
        subq.l  #5,%d0
        addq.l  #1,%d1
        bra.s   3b
4:      addq.l  #1,%d0                  | DOR = 1 .. MIX = 4
        cmpi.l  #5,%d0
        bne.s   5f
        moveq   #6,%d0                  | LOC
5:      lsl.l   #4,%d0
        or.l    %d1,%d0
        rts
9:      moveq   #-1,%d0
        rts

| d0 = mode << 4 | tonic -> d0 = the KEY value (the inverse of sc_key_decode).
sc_key_encode:
        move.l  %d0,%d1
        andi.l  #15,%d1                 | the tonic
        lsr.l   #4,%d0                  | the mode
        bne.s   1f
        add.l   %d1,%d1                 | Major: 2 * tonic + 1
        move.l  %d1,%d0
        addq.l  #1,%d0
        rts
1:      cmpi.l  #MINOR,%d0
        bne.s   2f
        add.l   %d1,%d1                 | Minor: 2 * tonic + 2
        move.l  %d1,%d0
        addq.l  #2,%d0
        rts
2:      cmpi.l  #6,%d0
        bne.s   3f
        moveq   #5,%d0                  | LOC is MIDI SCALES' fifth
3:      subq.l  #1,%d0
        add.l   %d1,%d0                 | 25 + 5 * tonic + (mode - 1)
        lsl.l   #2,%d1
        add.l   %d1,%d0
        addi.l  #STOCK_KEYS + 1,%d0
        rts

| d0 ID -> d0 = the KEY mode that stands for it: the ID's own for 1..7,
| else Minor when the scale has a minor third and no major one, else Major
| (no ID, 0, too).
sc_key_mode:
        tst.l   %d0
        beq.s   2f
        cmpi.l  #DIATONIC,%d0
        bhi.s   1f
        subq.l  #1,%d0
        rts
1:      bsr.w   sc_mask
        btst    #4,%d0
        bne.s   2f
        btst    #3,%d0
        beq.s   2f
        moveq   #MINOR,%d0
        rts
2:      moveq   #0,%d0
        rts

| d0 MIDI track 0..7 -> a0 = its live setup record.
sc_live:
        move.l  %d0,%d1
        lsl.l   #6,%d0
        lsl.l   #2,%d1
        add.l   %d1,%d0                 | 68 * t
        lea     LIVE_SETUP,%a0
        adda.l  %d0,%a0
        rts

| d0 MIDI track 0..7 -> d0 = ID << 4 | tonic, -1 for KEY OFF, in the Part
| the UI edits (STORE's UI context).
sc_track:
        move.l  %d0,-(%sp)
        jsr     store_part_ui_context
        move.l  %d0,%d1
        move.l  (%sp)+,%d0
                                        | on into sc_track_ctx

| d0 MIDI track 0..7, d1 a STORE context (bank * 4 + Part, -1 none) -> d0 =
| ID << 4 | tonic, -1 for OFF: the Part scale for a track that follows it;
| else that Part's KEY (the live one without a context) and the ID sc_lib
| keeps for it. Clobbers d1 and a0.
sc_track_ctx:
        move.l  %d0,-(%sp)
        bsr.w   sc_follows
        tst.l   %d0
        beq.s   1f
        addq.l  #4,%sp
        bra.w   sc_part
1:      move.l  (%sp)+,%d0
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  %d0,%d2
        move.l  %d1,%d3
        bsr.w   sc_ext                  | the ID, 0 the KEY's own
        move.l  %d2,%d1
        move.l  %d0,%d2                 | d2 the ID
        move.l  %d1,%d0                 | d0 the track
        move.l  %d3,%d1
        bsr.w   sc_key_of
        bsr.w   sc_key_decode
        tst.l   %d0
        bmi.s   9f                      | KEY OFF
        move.l  %d2,%d1
        subq.l  #1,%d1
        cmpi.l  #SC_COUNT,%d1
        bcs.s   1f                      | sc_lib names a scale
        move.l  %d0,%d1
        lsr.l   #4,%d1                  | else the KEY's mode: ID - 1
1:      addq.l  #1,%d1
        lsl.l   #4,%d1
        andi.l  #15,%d0
        or.l    %d1,%d0
9:      movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts

| d0 MIDI track 0..7, d1 a STORE context -> d0 = that Part's KEY (STORE's
| coherent read), the live KEY without a context. Clobbers a0.
sc_key_of:
        tst.l   %d1
        bmi.s   1f
        jsr     store_part_midi_key
        tst.l   %d0
        bpl.s   9f
        moveq   #0,%d0
9:      rts
1:      bsr.w   sc_live
        mvz.b   KEY(%a0),%d0
        rts

| d0 MIDI track 0..7, d1 a STORE context 0..63 -> a0 = its byte in sc_lib.
sc_slot:
        move.l  %d1,-(%sp)
        andi.l  #63,%d1
        lsl.l   #3,%d1
        andi.l  #7,%d0
        add.l   %d0,%d1
        lea     sc_lib,%a0
        adda.l  %d1,%a0
        move.l  (%sp)+,%d1
        rts

| d0 MIDI track 0..7, d1 a STORE context -> d0 = the ID sc_lib keeps for it
| (DIATONIC+1 .. SC_COUNT) while that Part's KEY agrees: OFF, or the KEY
| mode that stands for the ID (sc_key_mode); else 0, the KEY's own mode (and
| 0 without a context). Clobbers d1 and a0.
sc_ext:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        tst.l   %d1
        bmi.s   8f
        move.l  %d0,%d2
        move.l  %d1,%d4
        bsr.s   sc_slot
        mvz.b   (%a0),%d3
        cmpi.l  #DIATONIC,%d3
        bls.s   8f
        cmpi.l  #SC_COUNT,%d3
        bhi.s   8f
        move.l  %d2,%d0
        move.l  %d4,%d1
        bsr.s   sc_key_of
        tst.l   %d0
        beq.s   7f                      | OFF: the ID waits for a tonic
        bsr.w   sc_key_decode
        tst.l   %d0
        bmi.s   8f
        lsr.l   #4,%d0                  | the KEY's mode
        move.l  %d0,%d2
        move.l  %d3,%d0
        bsr.w   sc_key_mode
        cmp.l   %d0,%d2
        bne.s   8f
7:      move.l  %d3,%d0
        bra.s   9f
8:      moveq   #0,%d0
9:      movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| ==== the audio scale =======================================================
| One scale and one tonic per bank and Part, shared by its eight audio
| tracks (sc_alib, in scales.work). A context is STORE's: bank * 4 + Part,
| 0..63. Register calls, d0-d1/a0-a1 scratch.
|   sc_audio       d1 a context -> d0 = ID << 4 | tonic, -1 for OFF (or for
|                  an entry that names no scale)
|   sc_audio_mask  d1 a context -> d0 = the scale's pitch classes on its
|                  tonic (bit k = pitch class k from C: the word SCALE
|                  QUANTIZER's accessor returns), 0 for OFF
|   sc_audio_set   d0 = ID << 4 | tonic, or -1 for OFF; d1 a context -> d0 =
|                  0 and scales.work due; d0 = -1, nothing written, for a
|                  context past 63 or an ID or tonic that is none
| The UI edits a Part through store_part_ui_context; what plays reads it
| through store_part_audio_context(track).

sc_audio:
        andi.l  #63,%d1
        lea     sc_alib,%a0
        mvz.b   (%a0,%d1.l*2),%d0       | the ID
        beq.s   1f                      | 0: OFF
        cmpi.l  #SC_COUNT,%d0
        bhi.s   1f
        mvz.b   1(%a0,%d1.l*2),%d1      | the tonic
        cmpi.l  #11,%d1
        bhi.s   1f
        lsl.l   #4,%d0
        or.l    %d1,%d0
        rts
1:      moveq   #-1,%d0
        rts

sc_audio_mask:
        bsr.s   sc_audio
        tst.l   %d0
        bmi.s   2f
        move.l  %d0,%d1
        lsr.l   #4,%d0
        bsr.w   sc_mask                 | the scale on C (sc_mask keeps d1)
        andi.l  #15,%d1                 | the tonic
        lsl.l   %d1,%d0                 | on the tonic: bits 0..22 ...
        move.l  %d0,%d1
        lsr.l   #8,%d1
        lsr.l   #4,%d1
        or.l    %d1,%d0                 | ... the ones past B back at the bottom
        andi.l  #0xfff,%d0
        rts
2:      moveq   #0,%d0
        rts

sc_audio_set:
        cmpi.l  #63,%d1
        bhi.s   3f
        move.l  %d1,%a1                 | the context
        tst.l   %d0
        bpl.s   1f
        moveq   #0,%d0                  | OFF: ID 0, tonic 0
        bra.s   2f
1:      move.l  %d0,%d1
        lsr.l   #4,%d1                  | the ID
        beq.s   3f                      | 0 is not a scale
        cmpi.l  #SC_COUNT,%d1
        bhi.s   3f
        move.l  %d0,%d1
        andi.l  #15,%d1
        cmpi.l  #11,%d1
        bhi.s   3f
2:      move.l  %a1,%d1
        lea     sc_alib,%a0
        lea     (%a0,%d1.l*2),%a0
        move.l  %d0,%d1
        lsr.l   #4,%d1
        move.b  %d1,(%a0)               | the ID
        andi.l  #15,%d0
        move.b  %d0,1(%a0)              | the tonic
        moveq   #1,%d0
        move.l  %d0,sc_dirty
        moveq   #0,%d0
        rts
3:      moveq   #-1,%d0
        rts


| ==== the Part scale =========================================================
| The Part scale is a context's sc_alib entry once PART_SET is in its sc_own
| word. A context read from a scales.work older than version 3, or from
| none, has no Part scale yet: it answers SCALE QUANTIZER's project SCALE
| and ROOT (NV_SCALE, NV_ROOT), which SCALE QUANTIZER's loader sets from
| project.work after the banks are read. sc_migrate writes that answer into
| every such context before a Part scale is written (sc_part_set) and at
| SAVE PROJECT, so one context's Part scale never moves another's. A MIDI track follows the Part scale unless
| its bit in sc_own is set; a context without TRACKS_SET gives a track its
| own scale when its KEY is not OFF (what it played before version 3).

| sc_part: d1 a context -> d0 = ID << 4 | tonic, -1 for OFF. Clobbers d1, a0.
sc_part:
        cmpi.l  #63,%d1
        bhi.s   8f
        lea     sc_own,%a0
        move.w  (%a0,%d1.l*2),%d0
        btst    #PART_SET,%d0
        bne.w   sc_audio
        .if     HAVE_SCALE_QUANTIZER
        bra.s   sc_nv
        .else
        bra.w   sc_audio
        .endif
8:      moveq   #-1,%d0
        rts

| sc_nv: -> d0 = SCALE QUANTIZER's SCALE as an ID << 4 | its ROOT, -1 for
| OFF. Clobbers d1, a0.
sc_nv:
        mvz.b   NV_SCALE,%d0
        beq.s   8f
        cmpi.l  #24,%d0
        bhi.s   8f
        lea     sc_qz_ids-1,%a0
        mvz.b   (%a0,%d0.l),%d0
        mvz.b   NV_ROOT,%d1
        cmpi.l  #11,%d1
        bls.s   1f
        moveq   #0,%d1
1:      lsl.l   #4,%d0
        or.l    %d1,%d0
        rts
8:      moveq   #-1,%d0
        rts

| sc_rot: d0 = ID << 4 | tonic -> d0 = the scale's pitch classes on the
| tonic (bit k = pitch class k from C). Clobbers d1, a0.
sc_rot:
        move.l  %d0,%d1
        lsr.l   #4,%d0
        bsr.w   sc_mask                 | the scale on C (keeps d1)
        andi.l  #15,%d1
        lsl.l   %d1,%d0                 | on the tonic: bits 0..22 ...
        move.l  %d0,%d1
        lsr.l   #8,%d1
        lsr.l   #4,%d1
        or.l    %d1,%d0                 | ... the ones past B back at the bottom
        andi.l  #0xfff,%d0
        rts

| SCALE QUANTIZER's accessor (SCALE_AT jumps here when SCALES is in the
| remix): d0 := the pitch classes of the Part scale of the Part the UI
| edits, 0 OFF. Keeps every register but d0 and a0. kl_tick sets NV_SCALE
| from the same answer once a tick; until it has, a SCALE still on gets
| every pitch class rather than none.
sc_part_mask:
        lea     -8(%sp),%sp
        movem.l %d1/%a1,(%sp)
        .if     HAVE_ARP                | a key of a track that does not follow the scale (MACHINE ARP): none
        move.w  %sr,%d0
        andi.l  #0x700,%d0
        bne.s   4f                      | the frame interrupt, not a key
        tst.l   MIDI_MODE
        bne.s   4f
        jsr     ar_ui_off
        tst.l   %d0
        bne.s   1f
4:
        .endif
        jsr     store_part_ui_context
        move.l  %d0,%d1
        bmi.s   1f
        bsr.w   sc_part
        tst.l   %d0
        bmi.s   1f
        bsr.w   sc_rot
        bra.s   2f
1:      moveq   #0,%d0
2:
        .if     HAVE_SCALE_QUANTIZER
        tst.l   %d0
        bne.s   3f
        tst.b   NV_SCALE
        beq.s   3f
        move.l  #0xfff,%d0
3:
        .endif
        movem.l (%sp),%d1/%a1
        lea     8(%sp),%sp
        rts

| sc_follows: d0 MIDI track, d1 a context -> d0 = 1 when the track follows
| the Part scale, 0 when it has its own (and 0 without a context). Keeps
| d1; clobbers a0.
sc_follows:
        tst.l   %d1
        bmi.s   8f
        cmpi.l  #63,%d1
        bhi.s   8f
        move.l  %d2,-(%sp)
        move.l  %d0,%d2
        andi.l  #7,%d2
        lea     sc_own,%a0
        move.w  (%a0,%d1.l*2),%d0
        btst    #TRACKS_SET,%d0
        beq.s   3f
        btst    %d2,%d0
        bne.s   6f
5:      moveq   #1,%d0
        bra.s   7f
3:      move.l  %d2,%d0
        bsr.w   sc_key_of
        tst.l   %d0
        beq.s   5b                      | KEY OFF before version 3: the Part's
6:      moveq   #0,%d0
7:      move.l  (%sp)+,%d2
        rts
8:      moveq   #0,%d0
        rts

| sc_own_set: d0 MIDI track, d1 a context, d2 = 1 its own scale / 0 the
| Part's -> sc_own, scales.work due. A context without TRACKS_SET first
| takes every track's state from its KEY. Clobbers d0, a0.
sc_own_set:
        cmpi.l  #63,%d1
        bhi.s   9f
        lea     -12(%sp),%sp
        movem.l %d3-%d5,(%sp)
        move.l  %d0,%d4
        andi.l  #7,%d4
        lea     sc_own,%a0
        move.w  (%a0,%d1.l*2),%d3
        btst    #TRACKS_SET,%d3
        bne.s   2f
        moveq   #0,%d5
1:      move.l  %d5,%d0
        bsr.w   sc_key_of
        tst.l   %d0
        beq.s   11f
        bset    %d5,%d3
11:     addq.l  #1,%d5
        cmpi.l  #8,%d5
        bne.s   1b
        bset    #TRACKS_SET,%d3
2:      bclr    %d4,%d3
        tst.l   %d2
        beq.s   3f
        bset    %d4,%d3
3:      lea     sc_own,%a0
        move.w  %d3,(%a0,%d1.l*2)
        moveq   #1,%d0
        move.l  %d0,sc_dirty
        movem.l (%sp),%d3-%d5
        lea     12(%sp),%sp
9:      rts

| sc_part_set: d0 = ID << 4 | tonic (ID 0: OFF, the tonic kept for the
| next scale), d1 a context -> the Part scale, scales.work due. Clobbers
| d0, a0.
sc_part_set:
        cmpi.l  #63,%d1
        bhi.s   9f
        lea     -16(%sp),%sp
        movem.l %d0-%d2/%a1,(%sp)
        bsr.w   sc_migrate
        movem.l (%sp),%d0-%d2/%a1
        lea     16(%sp),%sp
sc_part_put:                            | sc_part_set without the migration
        lea     sc_alib,%a0
        move.l  %d0,-(%sp)
        andi.l  #15,%d0
        move.b  %d0,1(%a0,%d1.l*2)
        move.l  (%sp)+,%d0
        lsr.l   #4,%d0
        move.b  %d0,(%a0,%d1.l*2)
        lea     sc_own,%a0
        move.w  (%a0,%d1.l*2),%d0
        bset    #PART_SET,%d0
        move.w  %d0,(%a0,%d1.l*2)
        moveq   #1,%d0
        move.l  %d0,sc_dirty
9:      rts

| sc_migrate: every context without a Part scale takes sc_part's answer
| (SCALE QUANTIZER's project scale, or OFF). Clobbers d0-d2, a0; a1 kept.
sc_migrate:
        moveq   #0,%d2
1:      lea     sc_own,%a0
        move.w  (%a0,%d2.l*2),%d0
        btst    #PART_SET,%d0
        bne.s   3f
        move.l  %d2,%d1
        bsr.w   sc_part
        tst.l   %d0
        bpl.s   2f
        moveq   #0,%d0
2:      move.l  %d2,%d1
        bsr.w   sc_part_put
3:      addq.l  #1,%d2
        cmpi.l  #64,%d2
        bne.s   1b
        rts

| ==== a Kit's Part scale (KITS) ==============================================
| A Kit record's reserved bytes +12..+15 (modules/kits/kits.s REC1): 'S', the
| ID (0 OFF), the tonic, 0. A Kit saved without SCALES has no 'S' there and
| leaves the Part scale as it is when loaded. Both keep every register.

| sc_kit_put: a0 the record, d1 a context -> the context's Part scale in it.
sc_kit_put:
        lea     -20(%sp),%sp
        movem.l %d0-%d2/%a0-%a1,(%sp)
        andi.l  #63,%d1
        move.l  %d1,%d2                 | the context
        bsr.w   sc_ptonic
        move.l  %d0,%a1                 | the tonic
        move.l  %d2,%d1
        bsr.w   sc_part
        moveq   #0,%d1                  | OFF: ID 0
        tst.l   %d0
        bmi.s   1f
        move.l  %d0,%d1
        lsr.l   #4,%d1                  | the ID
1:      movea.l 12(%sp),%a0             | the record
        moveq   #0x53,%d0
        move.b  %d0,12(%a0)
        move.b  %d1,13(%a0)
        move.l  %a1,%d0
        move.b  %d0,14(%a0)
        clr.b   15(%a0)
        movem.l (%sp),%d0-%d2/%a0-%a1
        lea     20(%sp),%sp
        rts

| sc_kit_get: a0 the record, d1 a context -> the record's Part scale, when it
| has one, is the context's.
sc_kit_get:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %d1,%a1                 | the context
        mvz.b   12(%a0),%d0
        cmpi.l  #0x53,%d0
        bne.s   9f
        mvz.b   14(%a0),%d1
        cmpi.l  #11,%d1
        bhi.s   9f
        mvz.b   13(%a0),%d0
        cmpi.l  #SC_COUNT,%d0
        bhi.s   9f
        lsl.l   #4,%d0
        or.l    %d1,%d0
        move.l  %a1,%d1
        andi.l  #63,%d1
        bsr.w   sc_part_set
9:      movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        rts

| sc_kit_eq: a0 the record, d1 a context -> d0 = 1 when the record has no
| Part scale or has the context's. Clobbers d1, a0-a1.
        .globl  sc_kit_eq
sc_kit_eq:
        mvz.b   12(%a0),%d0
        cmpi.l  #0x53,%d0
        bne.s   8f
        move.l  %a0,%a1
        move.l  %d2,-(%sp)
        move.l  %d1,%d2
        bsr.w   sc_ptonic
        mvz.b   14(%a1),%d1
        cmp.l   %d0,%d1
        bne.s   7f
        move.l  %d2,%d1
        bsr.w   sc_part
        asr.l   #4,%d0                  | the ID, -1 OFF
        bpl.s   1f
        moveq   #0,%d0
1:      mvz.b   13(%a1),%d1
        move.l  (%sp)+,%d2
        cmp.l   %d0,%d1
        beq.s   8f
        moveq   #0,%d0
        rts
7:      move.l  (%sp)+,%d2
        moveq   #0,%d0
        rts
8:      moveq   #1,%d0
        rts

| ==== the chooser ==========================================================
| A window of MAIN MENU's size, drawn as MAIN MENU draws SYSTEM >
| PERSONALIZE (STEMS's recipe, docs/firmware/MAINMENU.md section 5): the
| band (<set>/<project>), the title at the right with the icon at the left,
| a rule, five rows and the scroll arrows. Two levels: the families, then
| one family's scales. UP / DOWN move; RIGHT or YES enters a family, LEFT
| goes back to the families on it; YES on a scale closes the window and
| gives its ID to the client; NO closes it. The scale shown first is marked:
| its short name on its family's row, a ticked box on its own row.

| sc_pick: d0 the ID shown first, a0 the routine the chosen ID goes to.
| sc_pick_mode: the same, d1 the mode: 0 the families alone; 1 the Part
| scale's window (an OFF row first, encoder F turns the tonic, the title
| PART and the tonic); 2 a MIDI track's (a FOLLOW PART row first). The extra
| row gives the client ID 0, and is marked when the ID shown is 0.
sc_pick:
        moveq   #0,%d1
sc_pick_mode:
        tst.l   sc_win
        bne.s   9f                      | open already
        move.l  %d1,sc_mode
        move.l  %a0,sc_client
        move.l  %d0,sc_shown
        bsr.w   sc_family
        tst.l   %d0
        bpl.s   2f
        moveq   #0,%d0                  | none: the first row
        bra.s   1f
2:      tst.l   sc_mode
        beq.s   1f
        addq.l  #1,%d0                  | under the extra row
1:      clr.l   sc_level
        move.l  %d0,sc_sel
        bsr.w   sc_scroll
        pea     sc_close
        pea     WINCLASS
        clr.l   -(%sp)
        pea     WINX
        pea     WINH
        pea     WINW
        jsr     WCREATE
        lea     24(%sp),%sp
        move.l  %d0,sc_win
        beq.s   9f
        pea     sc_layer
        jsr     LPUSH
        addq.l  #4,%sp
        bra.w   sc_draw
9:      rts

| The window's close (NO, a pick, or the window system's own close).
sc_close:
        tst.l   sc_win
        beq.s   9f
        pea     sc_win
        jsr     WDESTROY
        addq.l  #4,%sp
        pea     sc_layer
        jsr     LPOP
        addq.l  #4,%sp
9:      rts

| -> d0 = the rows of the level shown, d1 = the first's index in sc_order
| (scales) or 0.
sc_rows:
        moveq   #0,%d1
        moveq   #SC_FAMILIES,%d0
        tst.l   sc_level
        bne.s   1f
        tst.l   sc_mode
        beq.s   9f
        addq.l  #1,%d0                  | the extra row
        bra.s   9f
1:      move.l  sc_fam,%d0
        lea     sc_fam_first,%a0
        mvz.b   (%a0,%d0.l),%d1
        mvz.b   1(%a0,%d0.l),%d0
        sub.l   %d1,%d0
9:      rts

| sc_top from sc_sel: the cursor's row inside the five shown.
sc_scroll:
        move.l  sc_sel,%d0
        move.l  sc_top,%d1
        cmp.l   %d1,%d0
        bge.s   1f
        move.l  %d0,sc_top              | above the pane: the new top
        rts
1:      addq.l  #VISIBLE-1,%d1
        cmp.l   %d1,%d0
        ble.s   2f
        subq.l  #VISIBLE-1,%d0
        move.l  %d0,sc_top              | below it: the new bottom
2:      rts

| UP and DOWN (C calls, the key at 4(sp)): one row, stopping at either end.
sc_key_ud:
        bsr.w   sc_rows
        move.l  sc_sel,%d1
        movea.l 4(%sp),%a1              | the key
        cmpa.l  #KUP,%a1
        bne.s   1f
        subq.l  #1,%d1
        bmi.s   9f
        bra.s   2f
1:      addq.l  #1,%d1
        cmp.l   %d0,%d1
        bge.s   9f
2:      move.l  %d1,sc_sel
        bsr.w   sc_scroll
        bra.w   sc_draw
9:      rts

| RIGHT and YES on a family: its scales, on the shown one when it is there.
sc_key_right:
        tst.l   sc_level
        bne.s   9f
        tst.l   sc_mode
        beq.s   sc_enter
        tst.l   sc_sel
        beq.s   9f                      | the extra row has no scales
sc_enter:
        move.l  sc_sel,%d0
        tst.l   sc_mode
        beq.s   15f
        subq.l  #1,%d0
        bmi.w   sc_extra_pick           | YES on the extra row
15:     move.l  %d0,sc_fam
        moveq   #1,%d0
        move.l  %d0,sc_level
        bsr.w   sc_rows
        lea     sc_order,%a0
        adda.l  %d1,%a0                 | the family's IDs
        move.l  %d2,-(%sp)
        moveq   #0,%d1                  | the shown ID's row
1:      cmp.l   %d0,%d1
        bge.s   2f
        mvz.b   (%a0,%d1.l),%d2
        cmp.l   sc_shown,%d2
        beq.s   3f
        addq.l  #1,%d1
        bra.s   1b
2:      moveq   #0,%d1                  | not in this family: the first row
3:      move.l  (%sp)+,%d2
        move.l  %d1,sc_sel
        clr.l   sc_top
        bsr.w   sc_scroll
        bra.w   sc_draw
9:      rts

| LEFT on a scale: the families, on this one.
sc_key_left:
        tst.l   sc_level
        beq.s   9f
        clr.l   sc_level
        move.l  sc_fam,%d0
        tst.l   sc_mode
        beq.s   1f
        addq.l  #1,%d0                  | under the extra row
1:      move.l  %d0,sc_sel
        clr.l   sc_top
        bsr.w   sc_scroll
        bra.w   sc_draw
9:      rts

| YES: a family is entered, a scale is picked.
sc_key_yes:
        tst.l   sc_level
        beq.w   sc_enter
        lea     -24(%sp),%sp
        movem.l %d2-%d7,(%sp)
        bsr.w   sc_rows
        move.l  %d1,%d2
        add.l   sc_sel,%d2
        lea     sc_order,%a0
        mvz.b   (%a0,%d2.l),%d2         | the ID picked
sc_give:
        bsr.w   sc_close
        move.l  %d2,%d0
        move.l  sc_client,%d1
        beq.s   2f
        move.l  %d1,%a0
        jsr     (%a0)
2:      movem.l (%sp),%d2-%d7
        lea     24(%sp),%sp
        rts

| YES on the extra row: ID 0 to the client.
sc_extra_pick:
        lea     -24(%sp),%sp
        movem.l %d2-%d7,(%sp)
        moveq   #0,%d2
        bra.s   sc_give

| The Part window's encoder F (a C call: the encoder, its movement): the
| tonic, C .. B, one a detent; the scale kept.
sc_enc:
        moveq   #1,%d0
        cmp.l   sc_mode,%d0
        bne.s   9f
        moveq   #5,%d0
        cmp.l   4(%sp),%d0
        bne.s   9f
        move.l  8(%sp),-(%sp)
        pea     5
        bsr.w   sc_ptonic_turn
        addq.l  #8,%sp
        tst.l   %d0
        beq.s   9f
        bsr.w   sc_draw
9:      rts

| sc_ptonic: d1 a context -> d0 = its Part scale's tonic, kept while OFF.
| Clobbers a0.
sc_ptonic:
        lea     sc_own,%a0
        move.w  (%a0,%d1.l*2),%d0
        btst    #PART_SET,%d0
        beq.s   1f
        lea     sc_alib,%a0
        mvz.b   1(%a0,%d1.l*2),%d0
        bra.s   2f
1:      moveq   #0,%d0
        .if     HAVE_SCALE_QUANTIZER
        mvz.b   NV_ROOT,%d0
        .endif
2:      cmpi.l  #11,%d0
        bls.s   3f
        moveq   #0,%d0
3:      rts

| The Part window's client: d0 the chosen ID, 0 OFF -> the Part scale of
| the Part the UI edits, its tonic kept.
sc_part_chosen:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  %d0,%d2
        jsr     store_part_ui_context
        move.l  %d0,%d3
        bmi.s   9f
        move.l  %d3,%d1
        bsr.w   sc_ptonic
        lsl.l   #4,%d2
        or.l    %d0,%d2
        move.l  %d2,%d0
        move.l  %d3,%d1
        bsr.w   sc_part_set
        bsr.w   sc_redraw
9:      movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts

| The Part window's title: PART and the tonic, in sc_title.
sc_part_title:
        jsr     store_part_ui_context
        move.l  %d0,%d1
        moveq   #0,%d0
        tst.l   %d1
        bmi.s   1f
        bsr.w   sc_ptonic
1:      lea     sc_tonics,%a1
        lea     (%a1,%d0.l*2),%a1
        lea     sc_title,%a0
        move.l  #0x50415254,%d1         | "PART"
        move.l  %d1,(%a0)
        moveq   #0x20,%d1
        move.b  %d1,4(%a0)
        move.b  (%a1)+,5(%a0)
        move.b  (%a1),6(%a0)
        clr.b   7(%a0)
        rts

| d0 x, d1 y, a0 the string; a5 the surface.
sc_text:
        move.l  %a0,-(%sp)
        pea     -1
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %a5,-(%sp)
        pea     FONT
        jsr     TEXT
        lea     24(%sp),%sp
        rts

sc_draw:
        lea     -44(%sp),%sp
        movem.l %d2-%d7/%a2-%a5,(%sp)
        move.l  sc_win,%d0
        beq.w   8f
        movea.l %d0,%a4                 | the window
        lea     36(%a4),%a5             | its surface
| MAIN MENU's frame (0x40064d7c): the band reads <set>/<project>, cut to
| what fits, then the inside is cleared.
        pea     PROJ_NAME
        pea     SET_NAME
        pea     TITLE_FMT
        pea     sc_band
        jsr     SPRINTF
        lea     16(%sp),%sp
        pea     sc_band
        pea     WINW-6
        pea     FONT
        jsr     TEXTFIT
        lea     12(%sp),%sp
        lea     sc_band,%a0
        clr.b   (%a0,%d0.l)
        clr.l   -(%sp)
        pea     sc_band
        move.l  %a4,-(%sp)
        jsr     WTITLE
        lea     12(%sp),%sp
        move.l  %a5,-(%sp)
        jsr     WINSIDE
        addq.l  #4,%sp
| PERSONALIZE's page (0x40068e00), Elektron y 0 at the bottom: the title
| right-aligned 6 from the edge and the icon at 6, both 20 under the top;
| a rule beneath them; the scroll arrows beside the first and last row.
        move.l  (%a5),%d7               | d7: w
        move.l  4(%a5),%d6
        subi.l  #20,%d6                 | d6: h - 20
        lea     t_scales,%a2            | the title: SCALES (PART and the tonic), or the family
        tst.l   sc_level
        beq.s   13f
        move.l  sc_fam,%d0
        lea     sc_fam_labels,%a0
        move.l  (%a0,%d0.l*4),%a2
        bra.s   1f
13:     moveq   #1,%d0
        cmp.l   sc_mode,%d0
        bne.s   1f
        bsr.w   sc_part_title
        lea     sc_title,%a2
1:      move.l  %a2,-(%sp)
        pea     -1
        pea     FONT
        jsr     TEXTW
        lea     12(%sp),%sp
        move.l  %d7,%d1
        subq.l  #6,%d1
        sub.l   %d0,%d1
        move.l  %d1,%d0
        move.l  %d6,%d1
        addq.l  #2,%d1
        move.l  %a2,%a0
        bsr.w   sc_text
        move.l  %d6,-(%sp)
        pea     6
        move.l  %a5,-(%sp)
        pea     sc_icon
        jsr     ICON
        lea     16(%sp),%sp
        pea     1
        move.l  %d7,%d0
        subq.l  #6,%d0
        move.l  %d0,-(%sp)
        move.l  %d6,%d0
        subq.l  #1,%d0
        move.l  %d0,-(%sp)
        pea     4
        move.l  %a5,-(%sp)
        jsr     RULE
        lea     20(%sp),%sp
        bsr.w   sc_rows
        move.l  %d0,%d4                 | d4: the rows
        move.l  %d1,%d3                 | d3: the family's first index in sc_order
        move.l  sc_top,%d5              | d5: the first row shown
        tst.l   %d5
        ble.s   2f
        moveq   #ROW0_Y+1,%d1
        move.l  %d7,%d0
        subq.l  #8,%d0
        lea     ARROW_UP,%a0
        bsr.w   sc_text
2:      move.l  %d5,%d0
        addq.l  #VISIBLE,%d0
        cmp.l   %d4,%d0
        bge.s   3f
        moveq   #ROW0_Y+1-(VISIBLE-1)*ROW_PITCH,%d1
        move.l  %d7,%d0
        subq.l  #8,%d0
        lea     ARROW_DOWN,%a0
        bsr.w   sc_text
| Five rows from d5: the label at 4, the mark at 77, the bar from 3 to 107
| on the cursor's row.
3:      moveq   #ROW0_Y,%d6             | d6: this row's bar
        moveq   #VISIBLE,%d7            | d7: rows left to draw
4:      cmp.l   %d4,%d5
        bge.w   7f
        tst.l   sc_level
        bne.s   5f
        move.l  %d5,%d2                 | d2: the family
        tst.l   sc_mode
        beq.s   51f
        subq.l  #1,%d2
        bpl.s   51f
        lea     t_off,%a2               | the extra row: OFF or FOLLOW PART, ticked when shown
        moveq   #1,%d0
        cmp.l   sc_mode,%d0
        beq.s   52f
        lea     t_follow,%a2
52:     suba.l  %a3,%a3
        tst.l   sc_shown
        bne.s   6f
        lea     box_on,%a3
        bra.s   6f
51:     lea     sc_fam_labels,%a0       | a family: its name; the shown scale's short
        move.l  (%a0,%d2.l*4),%a2       | name on its row
        suba.l  %a3,%a3
        move.l  sc_shown,%d0
        bsr.w   sc_family
        cmp.l   %d2,%d0
        bne.s   6f
        move.l  sc_shown,%d0
        bsr.w   sc_short
        move.l  %a0,%a3
        bra.s   6f
5:      move.l  %d3,%d2                 | a scale: its name; a ticked box on the shown one
        add.l   %d5,%d2
        lea     sc_order,%a0
        mvz.b   (%a0,%d2.l),%d2         | the row's ID
        lea     sc_names-4,%a0
        move.l  (%a0,%d2.l*4),%a2
        suba.l  %a3,%a3
        cmp.l   sc_shown,%d2
        bne.s   6f
        lea     box_on,%a3
6:      moveq   #4,%d0
        move.l  %d6,%d1
        addq.l  #1,%d1
        move.l  %a2,%a0
        bsr.w   sc_text
        move.l  %a3,%d0
        beq.s   61f
        moveq   #VALUE_X,%d0
        move.l  %d6,%d1
        addq.l  #1,%d1
        move.l  %a3,%a0
        bsr.w   sc_text
61:     cmp.l   sc_sel,%d5
        bne.s   62f
        pea     -1                      | the cursor's row inverted, as PERSONALIZE's bar
        move.l  %d6,-(%sp)
        addq.l  #6,(%sp)
        pea     BAR_X2
        move.l  %d6,-(%sp)
        pea     BAR_X1
        move.l  %a5,-(%sp)
        jsr     BOX
        lea     24(%sp),%sp
62:     subq.l  #ROW_PITCH,%d6
        addq.l  #1,%d5
        subq.l  #1,%d7
        bne.w   4b
7:      moveq   #1,%d0
        move.l  %d0,SCRDIRTY
8:      movem.l (%sp),%d2-%d7/%a2-%a5
        lea     44(%sp),%sp
        rts

| ==== ARP SETUP's KEY ======================================================

| d0 setup offset, d1 value: the UI track's setup byte, stored as stock's
| ARP SETUP writer stores the KEY (0x4007a3ea..): the Part, the CS1 mirror,
| the unsaved flags, the live byte.
sc_setup_write:
        lea     -16(%sp),%sp
        movem.l %d2-%d4/%a2,(%sp)
        move.l  %d0,%d2
        move.l  %d1,%d3
        jsr     EDIT_OPEN
        mvz.b   UI_PART,%d4
        mvz.b   UI_TRACK,%d0
        move.l  %d0,%d1
        lsl.l   #5,%d0
        lsl.l   #2,%d1
        add.l   %d1,%d0                 | 36 * t
        add.l   %d2,%d0                 | + offset
        move.l  #PART_LEN,%d1
        muls.l  %d4,%d1
        add.l   %d1,%d0                 | + 0x18b2 * p
        move.l  BANK_RAM,%a2
        lea     (%a2,%d0.l),%a0
        adda.l  #PART_SETUP,%a0
        move.b  %d3,(%a0)
        lea     CS1_SETUP,%a0
        move.b  %d3,(%a0,%d0.l)
        moveq   #1,%d1
        lsl.l   %d4,%d1
        lea     (%a2),%a0
        adda.l  #DIRTY_BANK,%a0
        mvz.b   (%a0),%d0
        or.l    %d1,%d0
        move.b  %d0,(%a0)
        mvz.b   DIRTY,%d0
        or.l    %d1,%d0
        move.b  %d0,DIRTY
        moveq   #1,%d0
        lea     (%a2),%a0
        adda.l  #CHANGED_BANK,%a0
        move.l  %d0,(%a0)
        move.l  %d0,CHANGED
        jsr     EDIT_DONE
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_live
        move.b  %d3,(%a0,%d2.l)
        movem.l (%sp),%d2-%d4/%a2
        lea     16(%sp),%sp
        rts

| The chooser's client for ARP SETUP: d0 the chosen ID -> the KEY (the
| tonic kept, C when it was OFF) and sc_lib, the track's own scale from
| now; ID 0 (FOLLOW PART) -> the track follows the Part scale. scales.work
| due.
sc_key_chosen:
        tst.l   %d0
        bne.s   10f
        jsr     store_part_ui_context
        move.l  %d0,%d1
        bmi.s   12f
        move.l  %d2,-(%sp)
        moveq   #0,%d2
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_own_set
        move.l  (%sp)+,%d2
        bsr.w   sc_redraw
12:     rts
10:     lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  %d0,%d2                 | the ID
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_live
        mvz.b   KEY(%a0),%d0
        bsr.w   sc_key_decode
        moveq   #15,%d3
        and.l   %d0,%d3                 | the tonic
        tst.l   %d0
        bpl.s   1f
        moveq   #0,%d3                  | OFF: C
1:      move.l  %d2,%d0
        bsr.w   sc_key_mode
        lsl.l   #4,%d0
        or.l    %d3,%d0
        bsr.w   sc_key_encode
        move.l  %d0,%d1
        moveq   #KEY,%d0
        bsr.w   sc_setup_write
        moveq   #0,%d1                  | IDs 1..7: the KEY says it
        cmpi.l  #DIATONIC,%d2
        bls.s   2f
        move.l  %d2,%d1
2:      move.l  %d1,%d3
        jsr     store_part_ui_context
        move.l  %d0,%d1
        bmi.s   3f                      | no Part edited: nothing to keep
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_slot
        move.b  %d3,(%a0)
        mvz.b   UI_TRACK,%d0
        moveq   #1,%d2
        bsr.w   sc_own_set              | its own scale from now
        bsr.w   sc_redraw
3:      movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| sc_make_own: d1 the UI context -> the UI track's own scale, the Part
| scale's (its KEY, its sc_lib ID; KEY OFF when the Part scale is OFF).
| Clobbers d0-d1, a0-a1.
sc_make_own:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  %d1,%d4
        bsr.w   sc_part
        move.l  %d0,%d2                 | ID << 4 | tonic, -1 OFF
        moveq   #0,%d1                  | KEY OFF
        tst.l   %d0
        bmi.s   1f
        lsr.l   #4,%d0
        bsr.w   sc_key_mode
        lsl.l   #4,%d0
        move.l  %d2,%d1
        andi.l  #15,%d1
        or.l    %d1,%d0
        bsr.w   sc_key_encode
        move.l  %d0,%d1
1:      moveq   #KEY,%d0
        bsr.w   sc_setup_write
        moveq   #0,%d3                  | sc_lib: 0 the KEY's own
        tst.l   %d2
        bmi.s   2f
        move.l  %d2,%d3
        lsr.l   #4,%d3
        cmpi.l  #DIATONIC,%d3
        bhi.s   2f
        moveq   #0,%d3
2:      mvz.b   UI_TRACK,%d0
        move.l  %d4,%d1
        bsr.w   sc_slot
        move.b  %d3,(%a0)
        mvz.b   UI_TRACK,%d0
        move.l  %d4,%d1
        moveq   #1,%d2
        bsr.w   sc_own_set
        movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| Detour at 0x4007a3e2 (`moveq #5,%d1; cmpl %d0,%d1; bnew 0x4007a4cc`), in
| ARP SETUP's encoder handler: d0 the encoder, d5 its movement. Encoder F
| (5): the tonic, OFF and C .. B, one a detent; the scale kept. The change
| goes to stock's store in d5, which clamps and stores as for any KEY.
sc_encoder:
        moveq   #5,%d1
        cmp.l   %d0,%d1
        bne.w   9f
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        moveq   #1,%d0
        move.l  %d0,sc_turned           | a turn while pushed is no press
        moveq   #5,%d0
        move.l  %d5,%d1
        bsr.w   sc_key_new
        sub.l   %d1,%d0
        move.l  %d0,%d5                 | the change, for stock's store
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        jmp     KEY_DONE
9:      jmp     KEY_OTHER

| sc_key_new: d0 an encoder, d1 its movement -> d0 = the UI track's KEY
| after the turn (OFF, C .. B, one a detent, the scale kept), d1 = the KEY
| before. A track that follows the Part scale takes its own from the Part's
| first. Clobbers a0-a1.
sc_key_new:
        lea     -16(%sp),%sp
        movem.l %d2-%d5,(%sp)
        move.l  %d0,%d4                 | the encoder
        move.l  %d1,%d5                 | its movement
        jsr     store_part_ui_context
        move.l  %d0,%d1
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_follows
        tst.l   %d0
        beq.s   20f
        bsr.w   sc_make_own             | following: its own scale from the Part's, then the turn
20:     jsr     store_part_ui_context
        move.l  %d0,%d1
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_ext
        move.l  %d0,%d3                 | the scale sc_lib keeps, 0 none
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_live
        mvz.b   KEY(%a0),%d2            | the KEY before
        move.l  %d2,%d0
        bsr.w   sc_key_decode
        moveq   #0,%d1                  | OFF: ordinal 0
        tst.l   %d0
        bmi.s   1f
        move.l  %d0,%d1
        andi.l  #15,%d1
        addq.l  #1,%d1                  | C .. B: 1 .. 12
1:      move.l  %d1,-(%sp)              | the ordinal
        move.l  %d0,-(%sp)              | mode << 4 | tonic, or -1
        move.l  %d5,%d0
        bsr.w   sc_detents
        move.l  (%sp)+,%d1              | mode << 4 | tonic, or -1
        add.l   (%sp)+,%d0              | the new ordinal
        bpl.s   4f
        moveq   #0,%d0
4:      cmpi.l  #12,%d0
        ble.s   5f
        moveq   #12,%d0
5:      tst.l   %d0
        beq.s   8f                      | OFF: KEY 0
        subq.l  #1,%d0                  | the new tonic
        tst.l   %d1
        bmi.s   6f
        andi.l  #0xf0,%d1               | the mode kept
        bra.s   7f
6:      move.l  %d0,-(%sp)              | from OFF: the mode for sc_lib's scale
        move.l  %d3,%d0
        bsr.w   sc_key_mode
        move.l  %d0,%d1
        lsl.l   #4,%d1
        move.l  (%sp)+,%d0
7:      or.l    %d1,%d0
        bsr.w   sc_key_encode
8:      move.l  %d2,%d1
        movem.l (%sp),%d2-%d5
        lea     16(%sp),%sp
        rts

| sc_detents: d0 a movement, d4 its encoder -> d0 = the detents stock's
| accumulator gives (four counts a step). Clobbers d1, a0-a1.
sc_detents:
        move.l  %d0,%d1
        cmpi.l  #4,%d1                  | MIDI SCALES' accumulator: four counts a step
        ble.s   2f
        moveq   #4,%d1
2:      cmpi.l  #-4,%d1
        bge.s   3f
        moveq   #-4,%d1
3:      pea     1024
        move.l  %d1,-(%sp)
        move.l  %d4,-(%sp)
        jsr     UI_DELTA
        lea     12(%sp),%sp
        rts

| ==== the scale settings outside ARP SETUP ==================================
| C calls (d0-d1/a0-a1 scratch) for another editor of the same settings:
| CHORDS FACTORY's SCALE row in MIDI NOTE SETUP. The KEY is the same byte
| ARP SETUP's encoder F turns, and the choosers are the same, so either
| screen shows what the other set.
|   sc_key_turn(enc, movement)    the UI track's KEY, as ARP SETUP's F turns it
|   sc_scale_turn(enc, movement)  the UI track's scale: the next or previous
|                                 in the chooser's order, its own from now
|   sc_key_pick()                 the track's chooser (FOLLOW PART first)
|   sc_setup_put(offset, value)   the UI track's setup byte, stored as the KEY
| A change draws ARP SETUP or NOTE SETUP again when either is open.

sc_key_turn:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  12(%sp),%d0
        move.l  16(%sp),%d1
        bsr.w   sc_key_new
        cmp.l   %d1,%d0
        beq.s   9f
        move.l  %d0,%d1
        moveq   #KEY,%d0
        bsr.w   sc_setup_write
        bsr.w   sc_redraw
9:      movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts

| d0 an ID, 0 none -> d0 = its index in sc_order, -1 none.
sc_order_of:
        lea     sc_order,%a0
        moveq   #0,%d1
1:      cmp.b   (%a0,%d1.l),%d0
        beq.s   2f
        addq.l  #1,%d1
        cmpi.l  #SC_COUNT,%d1
        bne.s   1b
        moveq   #-1,%d1
2:      move.l  %d1,%d0
        rts

| d0 the index now (-1 before the first), d1 the detents, d2 the lowest
| index allowed -> d0 = the index moved, kept from -1 / d2 to SC_COUNT - 1.
sc_order_step:
        add.l   %d1,%d0
        cmp.l   %d2,%d0
        bge.s   1f
        move.l  %d2,%d0
1:      cmpi.l  #SC_COUNT-1,%d0
        ble.s   2f
        moveq   #SC_COUNT-1,%d0
2:      rts

sc_scale_turn:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  16(%sp),%d4
        move.l  20(%sp),%d0
        bsr.w   sc_detents
        move.l  %d0,%d3
        beq.w   9f
        jsr     store_part_ui_context
        move.l  %d0,%d1
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_follows
        tst.l   %d0
        beq.s   3f
        bsr.w   sc_make_own             | following: the Part's tonic and scale, then the turn
3:      mvz.b   UI_TRACK,%d0
        bsr.w   sc_track
        tst.l   %d0
        bmi.s   1f
        lsr.l   #4,%d0
        bsr.s   sc_order_of
        bra.s   2f
1:      moveq   #-1,%d0                 | OFF: the first scale on the first detent up
2:      move.l  %d0,%d4
        move.l  %d3,%d1
        moveq   #0,%d2
        bsr.s   sc_order_step
        cmp.l   %d4,%d0
        beq.s   9f
        lea     sc_order,%a0
        mvz.b   (%a0,%d0.l),%d0
        bsr.w   sc_key_chosen           | its own scale, the tonic kept (C from OFF)
9:      movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| sc_ptonic_turn (C call: enc, movement): the Part scale's tonic, C .. B,
| one a detent -> d0 = 1 when it changed (the Part window's encoder F).
sc_ptonic_turn:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  16(%sp),%d4
        move.l  20(%sp),%d0
        bsr.w   sc_detents
        move.l  %d0,%d2                 | the detents
        beq.s   8f
        jsr     store_part_ui_context
        move.l  %d0,%d3
        bmi.s   8f
        move.l  %d3,%d1
        bsr.w   sc_ptonic
        move.l  %d0,%d4                 | the tonic before
        add.l   %d0,%d2
        bpl.s   3f
        moveq   #0,%d2
3:      cmpi.l  #11,%d2
        ble.s   4f
        moveq   #11,%d2
4:      cmp.l   %d4,%d2
        beq.s   8f
        move.l  %d3,%d1
        bsr.w   sc_part
        moveq   #0,%d1                  | OFF: ID 0, the tonic kept
        tst.l   %d0
        bmi.s   5f
        move.l  %d0,%d1
        lsr.l   #4,%d1
5:      lsl.l   #4,%d1
        or.l    %d2,%d1
        move.l  %d1,%d0
        move.l  %d3,%d1
        bsr.w   sc_part_set
        bsr.w   sc_redraw
        moveq   #1,%d0
        bra.s   9f
8:      moveq   #0,%d0
9:      movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| sc_pscale_turn (C call: enc, movement): the Part scale, OFF and the scales in
| the chooser's order, one a detent; the tonic kept.
sc_pscale_turn:
        lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        move.l  16(%sp),%d4
        move.l  20(%sp),%d0
        bsr.w   sc_detents
        move.l  %d0,%d3
        beq.s   9f
        jsr     store_part_ui_context
        move.l  %d0,%d1
        bmi.s   9f
        bsr.w   sc_part
        tst.l   %d0
        bpl.s   1f
        moveq   #-1,%d0
        bra.s   2f
1:      lsr.l   #4,%d0
        bsr.w   sc_order_of
2:      move.l  %d0,%d4
        move.l  %d3,%d1
        moveq   #-1,%d2
        bsr.w   sc_order_step
        cmp.l   %d4,%d0
        beq.s   9f
        tst.l   %d0
        bmi.s   3f
        lea     sc_order,%a0
        mvz.b   (%a0,%d0.l),%d0
        bra.s   4f
3:      moveq   #0,%d0                  | OFF
4:      bsr.w   sc_part_chosen
9:      movem.l (%sp),%d2-%d4
        lea     12(%sp),%sp
        rts

| sc_part_pick: the Part scale's window. sc_track_follow (C call: 1 the Part
| scale, 0 OFF): the UI's MIDI track.
sc_part_pick:
        jsr     store_part_ui_context
        move.l  %d0,%d1
        bmi.s   9f
        bsr.w   sc_part
        tst.l   %d0
        bpl.s   8f
        moveq   #0,%d0                  | OFF ticked
8:      lsr.l   #4,%d0
        moveq   #1,%d1
        lea     sc_part_chosen,%a0
        bra.w   sc_pick_mode
9:      rts
sc_track_follow:
        move.l  %d2,-(%sp)
        jsr     store_part_ui_context
        move.l  %d0,%d1
        bmi.s   9f
        moveq   #0,%d2
        tst.l   8(%sp)
        bne.s   1f
        moveq   #KEY,%d0                | OFF: a KEY of its own, OFF
        move.l  %d1,-(%sp)
        moveq   #0,%d1
        bsr.w   sc_setup_write
        mvz.b   UI_TRACK,%d0
        move.l  (%sp),%d1
        bsr.w   sc_slot
        clr.b   (%a0)
        move.l  (%sp)+,%d1
        moveq   #1,%d2
1:      mvz.b   UI_TRACK,%d0
        bsr.w   sc_own_set
        bsr.w   sc_redraw
9:      move.l  (%sp)+,%d2
        rts

sc_key_pick:
        jsr     store_part_ui_context
        move.l  %d0,%d1
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_follows
        tst.l   %d0
        beq.s   1f
        moveq   #0,%d0                  | following: FOLLOW PART ticked
        bra.s   2f
1:      mvz.b   UI_TRACK,%d0
        bsr.w   sc_track
        lsr.l   #4,%d0                  | the ID shown first (OFF: none)
2:      moveq   #2,%d1
        lea     sc_key_chosen,%a0
        bra.w   sc_pick_mode

sc_setup_put:
        move.l  4(%sp),%d0
        move.l  8(%sp),%d1
        bsr.w   sc_setup_write
                                        | on into sc_redraw

| ARP SETUP or NOTE SETUP drawn again, when open. Clobbers d0-d1, a0-a1.
sc_redraw:
        tst.l   ARP_WINDOW
        beq.s   1f
        jsr     ARP_DRAW
1:      tst.l   NS_WINDOW
        beq.s   9f
        jsr     NS_DRAW
9:      rts

| Detour at 0x4009fb58 (`tstl %fp@(-64); bles 0x4009fb80`), stock's output
| quantization: d7 the MIDI track, a2 the note. A scale stock does not play
| (MIDI SCALES' modes, sc_lib's) snaps here; stock's Major / Minor and OFF
| go on as stock's. a5 = 0x46c76dc0 + 32 * track: stock sets it at 0x4009f9b8
| and steps it by 32 per track (`lea %a5@(32),%a5` at 0x4009fffe), nothing
| writes it before here; it is the record stock reads NOTE (544) and NOT2-4
| (547-549) from at 0x4009f9f2, building each voice as NOTE + NOTx - 64.
sc_output:
        lea     -12(%sp),%sp
        movem.l %d0-%d1/%a0,(%sp)
        .if     HAVE_CHORDS             | beside CHORDS FACTORY: a chord step as written
        moveq   #64,%d1
        mvz.b   547(%a5),%d0
        cmp.l   %d1,%d0
        bne.s   5f
        mvz.b   548(%a5),%d0
        cmp.l   %d1,%d0
        bne.s   5f
        mvz.b   549(%a5),%d0
        cmp.l   %d1,%d0
        beq.s   4f
5:      movem.l (%sp),%d0-%d1/%a0       | NOT2-4 not all 64: a chord, played as written
        lea     12(%sp),%sp
        jmp     OUT_DONE
4:
        .endif
        move.l  %d7,%d0
        jsr     store_part_midi_context | the Part the MIDI engine plays
        move.l  %d0,%d1
        move.l  %d7,%d0
        bsr.w   sc_follows
        tst.l   %d0
        beq.s   10f
        move.l  %d7,%d0                 | following: the Part scale, OFF as written
        .if     HAVE_ARP                | ... unless its placed notes stay (MACHINE ARP): as written too
        mulu.w  #324,%d1                | ArPart (arp.h): m[track].flags
        lea     ar_set+66,%a0
        adda.l  %d1,%a0
        move.b  (%a0,%d0.l*4),%d1
        btst    #1,%d1
        bne.s   11f
        jsr     store_part_midi_context
        move.l  %d0,%d1
        move.l  %d7,%d0
        .endif
        bsr.w   sc_track_ctx
        tst.l   %d0
        bmi.s   11f
        move.l  %d0,%d1
        moveq   #0,%d0
        move.b  (%a2),%d0
        bsr.w   sc_snap
        move.b  %d0,(%a2)
11:     movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        jmp     OUT_DONE
10:     move.l  %d1,-(%sp)
        move.l  %d7,%d0
        bsr.w   sc_ext
        move.l  %d0,-(%sp)
        move.l  %d7,%d0
        move.l  4(%sp),%d1
        bsr.w   sc_key_of
        move.l  (%sp)+,%d1              | the ID
        tst.l   %d0
        beq.s   7f                      | OFF
        subq.l  #1,%d1
        cmpi.l  #SC_COUNT,%d1
        bcs.s   1f                      | sc_lib names a scale
        cmpi.l  #STOCK_KEYS,%d0
        bls.s   7f                      | stock's own
1:      move.l  %d7,%d0
        move.l  (%sp)+,%d1
        bsr.w   sc_track_ctx
        tst.l   %d0
        bmi.s   8f
        move.l  %d0,%d1
        moveq   #0,%d0
        move.b  (%a2),%d0
        bsr.w   sc_snap
        move.b  %d0,(%a2)
        movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        jmp     OUT_DONE
7:      addq.l  #4,%sp                  | the context
8:      movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        tst.l   -64(%fp)
        ble.s   9f
        jmp     OUT_STOCK
9:      jmp     OUT_DONE

| Stock's KEY formatter (pointer at 0x400d40c6): two five-byte strings, the
| tonic and the scale's 4-character name.
sc_format:
        lea     -8(%sp),%sp
        movem.l %d2/%a2,(%sp)
        move.l  12(%sp),%a2
        clr.l   (%a2)
        clr.l   4(%a2)
        clr.w   8(%a2)
        jsr     store_part_ui_context
        move.l  %d0,%d1
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_follows
        tst.l   %d0
        beq.s   3f
        move.l  #0x50415254,(%a2)       | "PART"
        bra.s   2f
3:      mvz.b   UI_TRACK,%d0
        bsr.w   sc_track
        tst.l   %d0
        bmi.s   1f
        move.l  %d0,%d2
        andi.l  #15,%d0
        lea     sc_tonics,%a0
        move.w  (%a0,%d0.l*2),(%a2)
        move.l  %d2,%d0
        lsr.l   #4,%d0
        bsr.w   sc_short
        move.l  (%a0),5(%a2)
        bra.s   2f
1:      move.l  #0x4f464600,(%a2)       | "OFF"
2:      movem.l (%sp),%d2/%a2
        lea     8(%sp),%sp
        rts

| ==== the CHROMATIC keys ===================================================

| d2 = LED id (2 * key), d4 = the pitch class key k sounds (key 1's, then
| + 1 mod 12), d5 = the tonic, d6 = the scale's pitch classes (bit p =
| pitch class p, C = 0).
kl_chromatic:
        bsr.w   kl_current
        move.l  %d0,kl_shown
        tst.l   %d0
        bmi.w   kl_stock
        move.l  %d0,%d5
        and.l   #15,%d5
        move.l  %d0,%d4
        lsr.l   #4,%d4
        and.l   #15,%d4
        move.l  %d0,%d6
        lsr.l   #8,%d6
        moveq   #0,%d2
| one key: red and green levels, then the bits on, as stock's loop does
5:      moveq   #0,%d3                  | green
        moveq   #0,%d1                  | red
        cmp.l   %d5,%d4
        bne.s   7f
        moveq   #FULL,%d3               | the tonic: yellow
        moveq   #FULL,%d1
        bra.s   8f
7:      btst    %d4,%d6
        beq.s   8f
        moveq   #FULL,%d1               | in the scale: red
8:      move.l  %d1,-(%sp)
        move.l  %d2,-(%sp)
        jsr     SET_LEVEL
        move.l  %d2,(%sp)
        jsr     LED_ON
        addq.l  #1,%d2
        move.l  %d3,4(%sp)
        move.l  %d2,(%sp)
        jsr     SET_LEVEL
        move.l  %d2,(%sp)
        jsr     LED_ON
        addq.l  #8,%sp
        addq.l  #1,%d2
        addq.l  #1,%d4
        cmpi.l  #12,%d4
        bne.s   9f
        moveq   #0,%d4
9:      cmpi.l  #32,%d2
        bne.s   5b
        moveq   #0,%d3
        jmp     LOOP_DONE

| sc_keyboard(track, first note, green mask), a C call: the trig LEDs as a
| keyboard from `first note` (key k sounds first + k), in kl_chromatic's
| colours for the track's scale; a key whose bit is set in the green mask is
| green (a module's own notes: CHORDS FACTORY's chord while FUNC types it).
| d0 = 1 drawn, 0 (nothing drawn) on KEY OFF. d2-d6 kept.
sc_keyboard:
        lea     -20(%sp),%sp
        movem.l %d2-%d6,(%sp)
        move.l  24(%sp),%d0
        bsr.w   sc_track
        tst.l   %d0
        bmi.w   7f
        move.l  %d0,%d5
        andi.l  #15,%d5                 | the tonic
        lsr.l   #4,%d0
        bsr.w   sc_mask
        tst.l   %d0
        beq.w   7f
        move.l  %d0,%d6                 | the mask, bit 0 = the tonic
        move.l  28(%sp),%d4
        addi.l  #120,%d4
        sub.l   %d5,%d4                 | key 1's degree, from the tonic
1:      cmpi.l  #12,%d4
        bcs.s   2f
        subi.l  #12,%d4
        bra.s   1b
2:      moveq   #0,%d2                  | LED id: 2k red, 2k + 1 green
3:      move.l  %d2,%d0
        lsr.l   #1,%d0
        move.l  32(%sp),%d1
        moveq   #0,%d3                  | green
        moveq   #0,%d5                  | red
        btst    %d0,%d1
        beq.s   4f
        moveq   #FULL,%d3               | the caller's note: green
        bra.s   6f
4:      btst    %d4,%d6
        beq.s   6f
        moveq   #FULL,%d5               | in the scale: red
        tst.l   %d4
        bne.s   6f
        moveq   #FULL,%d3               | the tonic: yellow
6:      move.l  %d5,-(%sp)
        move.l  %d2,-(%sp)
        jsr     SET_LEVEL
        move.l  %d2,(%sp)
        jsr     LED_ON
        addq.l  #1,%d2
        move.l  %d3,4(%sp)
        move.l  %d2,(%sp)
        jsr     SET_LEVEL
        move.l  %d2,(%sp)
        jsr     LED_ON
        addq.l  #8,%sp
        addq.l  #1,%d2
        addq.l  #1,%d4
        cmpi.l  #12,%d4
        bne.s   5f
        moveq   #0,%d4
5:      cmpi.l  #32,%d2
        bne.w   3b
        moveq   #1,%d0
        bra.s   8f
7:      moveq   #0,%d0
8:      movem.l (%sp),%d2-%d6
        lea     20(%sp),%sp
        rts

| No scale: stock's loop, whole.
kl_stock:
        clr.l   %d5
        clr.l   %d4
        clr.l   %d6
        lea     SET_LEVEL,%a3
        jmp     STOCK_LOOP

| The per-tick routine. Encoder F pushed and released with no turn between:
| with FUNC held at the push, the Part scale's window, from any track; else,
| ARP SETUP open on a MIDI track, that track's. SCALE QUANTIZER's SCALE and
| ROOT follow the UI's Part scale. CHROMATIC: the current answer against
| the one the keyboard shows; a difference asks the dispatcher for the trig
| LEDs (the pass, then kl_chromatic, records the new one). Outside
| CHROMATIC the record is cleared, so entering it draws as stock does,
| unprompted.
kl_tick:
        tst.l   PUSH_F
        beq.s   5f
        tst.l   sc_pushed
        bne.w   6f
        moveq   #1,%d0                  | pushed now
        move.l  %d0,sc_pushed
        clr.l   sc_turned
        clr.l   sc_pfunc
        tst.l   FUNC_HELD
        beq.w   6f
        move.l  %d0,sc_pfunc
        bra.w   6f
5:      tst.l   sc_pushed
        beq.w   6f
        clr.l   sc_pushed               | released
        tst.l   sc_turned
        bne.w   6f
        tst.l   sc_win
        bne.w   6f
        tst.l   LIST_OPEN
        bne.w   6f
        tst.l   DIALOG_OPEN
        bne.w   6f
        tst.l   TEXT_OPEN
        bne.w   6f
        tst.l   sc_pfunc
        .if     HAVE_ARP                | the scale is in the kits menu (KITS, CHORDS FACTORY's ch_km_*)
        bne.w   6f
        .else
        bne.s   7f
        .endif
        tst.l   ARP_WINDOW
        beq.w   6f
        tst.l   MIDI_MODE
        beq.w   6f
        jsr     store_part_ui_context   | the track's window
        move.l  %d0,%d1
        mvz.b   UI_TRACK,%d0
        bsr.w   sc_follows
        tst.l   %d0
        beq.s   3f
        moveq   #0,%d0                  | following: FOLLOW PART ticked
        bra.s   4f
3:      mvz.b   UI_TRACK,%d0
        bsr.w   sc_track
        lsr.l   #4,%d0                  | the ID shown first (OFF: none)
4:      moveq   #2,%d1
        lea     sc_key_chosen,%a0
        bsr.w   sc_pick_mode
        bra.w   6f
        .if     1 - HAVE_ARP
7:      bsr.w   sc_part_pick
        .endif
6:
        .if     HAVE_SCALE_QUANTIZER
        jsr     store_part_ui_context   | SCALE and ROOT: the Part scale's
        move.l  %d0,%d1
        bmi.s   16f
        lea     sc_own,%a0
        move.w  (%a0,%d1.l*2),%d0
        btst    #PART_SET,%d0
        beq.s   16f                     | not yet: the project's, until the load ends
        bsr.w   sc_audio
        tst.l   %d0
        bpl.s   14f
        clr.b   NV_SCALE
        bra.s   16f
14:     move.l  %d0,%d1
        andi.l  #15,%d1
        move.b  %d1,NV_ROOT
        lsr.l   #4,%d0
        lea     sc_qz_of,%a0
        move.b  (%a0,%d0.l),%d0
        move.b  %d0,NV_SCALE
16:
        .endif
        moveq   #1,%d0
        cmp.l   TRIG_MODE,%d0
        bne.s   2f
        bsr.w   kl_current
        cmp.l   kl_shown,%d0
        beq.s   3f
        clr.l   -(%sp)
        jsr     LED_PASS
        addq.l  #4,%sp
        bra.s   3f
2:      moveq   #-2,%d0                 | no answer is -2: the next CHROMATIC pass sets it
        move.l  %d0,kl_shown
3:      tst.l   TICK_FLAG               | the displaced instruction; its flags go on
        jmp     TICK_BACK

| The current track's answer, on the side the MIDI key selects.
kl_current:
        mvz.b   CUR_TRACK,%d0
        and.l   #7,%d0
        moveq   #0,%d1                  | audio
        tst.l   MIDI_MODE
        beq.s   kl_source
        moveq   #1,%d1                  | MIDI

| kl_source: d0 = track 0..7, d1 = 0 audio / 1 MIDI -> d0 = mask << 8 |
| key1 << 4 | tonic: mask bit p = pitch class p in the scale, key1 = the
| pitch class trig key 1 sounds, tonic = the scale's (C = 0 .. B = 11); or
| -1 for stock's keyboard. Scratches d0-d1/a0-a1, as a C call.
kl_source:
        tst.l   %d1
        bne.w   kl_midi
        .if     HAVE_ARP                | a WAVE track, or one that does not follow the scale (MACHINE ARP): its answer, -2 the Part's
        move.l  %d0,-(%sp)
        jsr     ar_key_lights
        addq.l  #4,%sp
        moveq   #-2,%d1
        cmp.l   %d0,%d1
        beq.s   1f
        rts
1:
        .endif
        jsr     store_part_ui_context   | the Part the UI edits
        move.l  %d0,%d1
        bmi.w   kl_none
        bsr.w   sc_part                 | ID << 4 | tonic, -1 for OFF
        tst.l   %d0
        bmi.w   kl_none                 | OFF: stock's keyboard
        moveq   #15,%d1
        and.l   %d0,%d1                 | the tonic
        move.l  %d1,-(%sp)
        bsr.w   sc_rot
        move.l  (%sp)+,%d1
        lsl.l   #8,%d0
        or.l    %d1,%d0                 | tonic
        lsl.l   #4,%d1
        or.l    %d1,%d0                 | key 1 sounds it
        rts
kl_midi:
        bsr.w   sc_track
        tst.l   %d0
        bmi.s   kl_none                 | KEY OFF
        moveq   #15,%d1
        and.l   %d0,%d1                 | the tonic
        lsr.l   #4,%d0
        move.l  %d1,-(%sp)
        bsr.w   sc_mask                 | the scale on C
        move.l  (%sp),%d1
        lsl.l   %d1,%d0                 | on the tonic: bits 0..22 ...
        move.l  %d0,%d1
        lsr.l   #8,%d1
        lsr.l   #4,%d1
        or.l    %d1,%d0                 | ... the ones past B back at the bottom
        andi.l  #0xfff,%d0
        lsl.l   #8,%d0
        or.l    (%sp)+,%d0              | key 1 sounds C (key1 = 0)
        rts
kl_none:
        moveq   #-1,%d0
        rts

| ==== tables ===============================================================

        .balign 2
| Each ID's mask, from ID 1: bit d = d semitones above the tonic.
sc_masks:
        .word   0xab5,0x6ad,0x5ab,0xad5,0x6b5,0x5ad,0x56b       | MAJOR
        .word   0xaad,0x6ab,0xb55,0x6d5,0x5b5,0x56d,0x55b       | MELODIC MINOR
        .word   0x9ad,0x66b,0xb35,0x6cd,0x5b3,0xad9,0x35b       | HARMONIC MINOR
        .word   0x9b5,0x66d,0x59b,0xacd,0x6b3,0xb59,0x36b       | HARMONIC MAJOR
        .word   0x9b3,0xcd9,0x39b,0x9cd,0x673,0xb39,0x367       | DOUBLE HARMONIC
        .word   0x295,0x4a5,0x529,0x2a5,0x4a9                   | PENTATONIC
        .word   0x4e9,0x29d                                     | BLUES
        .word   0x18d,0x4a3,0x463,0x28d,0x18b                   | JAPANESE
        .word   0x555,0xb6d,0x6db,0x999,0xfff                   | SYMMETRIC

| The chooser's order: each family's IDs, family after family. A scale
| added later takes the next ID and its row in any family here.
sc_order:
        .byte   1,2,3,4,5,6,7                                   | MAJOR
        .byte   8,9,10,11,12,13,14                              | MELODIC MINOR
        .byte   15,16,17,18,19,20,21                            | HARMONIC MINOR
        .byte   22,23,24,25,26,27,28                            | HARMONIC MAJOR
        .byte   29,30,31,32,33,34,35                            | DOUBLE HARMONIC
        .byte   36,37,38,39,40                                  | PENTATONIC
        .byte   41,42                                           | BLUES
        .byte   43,44,45,46,47                                  | JAPANESE
        .byte   48,49,50,51,52                                  | SYMMETRIC
sc_order_end:
        .ifne   sc_order_end - sc_order - SC_COUNT
        .error  "sc_order lists every ID once"
        .endif
| Each family's first index in sc_order, and one past its last.
sc_fam_first:
        .byte   0,7,14,21,28,35,40,42,47,52
| Each ID's family.
sc_families:
        .byte   0,0,0,0,0,0,0, 1,1,1,1,1,1,1, 2,2,2,2,2,2,2, 3,3,3,3,3,3,3
        .byte   4,4,4,4,4,4,4, 5,5,5,5,5, 6,6, 7,7,7,7,7, 8,8,8,8,8

| Each ID's 4-character name, NUL-padded: the KEY field's.
sc_shorts:
        .ascii  "MAJ\0DOR\0PHR\0LYD\0MIX\0MIN\0LOC\0"
        .ascii  "MMINDOb2LYD+LYDDMXb6LC#2ALT\0"
        .ascii  "HMINLC#6IO#5DO#4PHRDLY#2ALT7"
        .ascii  "HMAJDOb5PHb4LYb3MXb2LA#2LCb7"
        .ascii  "DHARL#26UPHRHUNGORNTI#25LC37"
        .ascii  "PMAJEGYPMGNGRITUPMIN"
        .ascii  "BLUSBMAJ"
        .ascii  "HIRAINSNIWATKUMOPELG"
        .ascii  "WHOLDWH\0DHW\0AUG\0CHRM"

| SCALE QUANTIZER's SCALE 1..24 -> its ID.
sc_qz_ids:
        .byte   1,2,3,4,5,6,7,40,36,8,15,48,41,19,49,50,32,43,44,45,47,29,14,11
| An ID 0..52 -> SCALE QUANTIZER's SCALE: its own, MAJOR (1) where it has none.
sc_qz_of:
        .byte   0,1,2,3,4,5,6,7,10,1,1,24,1,1,23,11,1,1,1,14,1,1,1,1,1,1,1
        .byte   1,1,22,1,1,17,1,1,1,9,1,1,1,8,13,1,18,19,20,1,21,12,15,16,1,1
        .balign 2
sc_tonics:
        .ascii  "C\0C#D\0D#E\0F\0F#G\0G#A\0A#B\0"

        .balign 4
| The chooser's rows: each family, then each ID's name (by ID; sc_order
| gives the rows).
sc_fam_labels:
        .long   f_maj,f_mel,f_hmin,f_hmaj,f_dbl,f_pent,f_blues,f_jap,f_sym
sc_names:
        .long   n1,n2,n3,n4,n5,n6,n7,n8,n9,n10,n11,n12,n13,n14,n15,n16,n17,n18
        .long   n19,n20,n21,n22,n23,n24,n25,n26,n27,n28,n29,n30,n31,n32,n33,n34
        .long   n35,n36,n37,n38,n39,n40,n41,n42,n43,n44,n45,n46,n47,n48,n49,n50
        .long   n51,n52
| The window's keys: {0, keys, encoders, 0, 0, -1, -1}, a key record 26 B
| (code, 0, press, 0, repeat, 0, 0, repeat delay and rate), as STEMS's.
sc_layer:
        .long   0, sc_keys, sc_encs, 0, 0, -1, -1
sc_keys:
        .byte   0x33, 0                 | UP
        .long   sc_key_ud, 0, sc_key_ud, 0, 0
        .word   15, 5
        .byte   0x20, 0                 | DOWN
        .long   sc_key_ud, 0, sc_key_ud, 0, 0
        .word   15, 5
        .byte   0x34, 0                 | LEFT
        .long   sc_key_left, 0, 0, 0, 0
        .word   0, 0
        .byte   0x21, 0                 | RIGHT
        .long   sc_key_right, 0, 0, 0, 0
        .word   0, 0
        .byte   0x31, 0                 | YES
        .long   sc_key_yes, 0, 0, 0, 0
        .word   0, 0
        .byte   0x32, 0                 | NO
        .long   sc_close, 0, 0, 0, 0
        .word   0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0
sc_encs:
        .byte   5, 0                    | F: the Part window's tonic
        .long   sc_enc, 0, 0, 0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .balign 4
| The title's icon, a keyboard (a stock icon record: 19 x 9, a long a
| column, the column in its top bits; the second plane as stock's).
sc_icon:
        .long   0x13, 0x09, 0x01, sc_icon_p0, sc_icon_p1
sc_icon_p0:
        .long   0xff800000, 0x80800000, 0xfc800000, 0xff800000, 0xfc800000
        .long   0xfc800000, 0xff800000, 0xfc800000, 0x80800000, 0xff800000
        .long   0x80800000, 0xfc800000, 0xff800000, 0xfc800000, 0xfc800000
        .long   0xff800000, 0xfc800000, 0x80800000, 0xff800000
sc_icon_p1:
        .rept   19
        .long   0xff800000
        .endr
t_scales: .asciz "SCALES"
t_off:    .asciz "OFF"
t_follow: .asciz "FOLLOW PART"
box_on:   .byte  0x16, 0                | the small UI font's ticked box, as PERSONALIZE's
f_maj:  .asciz  "MAJOR"
f_mel:  .asciz  "MELODIC MINOR"
f_hmin: .asciz  "HARMONIC MINOR"
f_hmaj: .asciz  "HARMONIC MAJOR"
f_dbl:  .asciz  "DOUBLE HARMONIC"
f_pent: .asciz  "PENTATONIC"
f_blues: .asciz "BLUES"
f_jap:  .asciz  "JAPANESE"
f_sym:  .asciz  "SYMMETRIC"
n1:     .asciz  "IONIAN (MAJOR)"
n2:     .asciz  "DORIAN"
n3:     .asciz  "PHRYGIAN"
n4:     .asciz  "LYDIAN"
n5:     .asciz  "MIXOLYDIAN"
n6:     .asciz  "AEOLIAN (MINOR)"
n7:     .asciz  "LOCRIAN"
n8:     .asciz  "MELODIC MINOR"
n9:     .asciz  "DORIAN b2"
n10:    .asciz  "LYDIAN AUGMENTED"
n11:    .asciz  "LYDIAN DOMINANT"
n12:    .asciz  "MIXOLYDIAN b6"
n13:    .asciz  "LOCRIAN #2"
n14:    .asciz  "SUPERLOCRIAN"
n15:    .asciz  "HARMONIC MINOR"
n16:    .asciz  "LOCRIAN #6"
n17:    .asciz  "IONIAN #5"
n18:    .asciz  "DORIAN #4"
n19:    .asciz  "PHRYGIAN DOMINANT"
n20:    .asciz  "LYDIAN #2"
n21:    .asciz  "ALTERED bb7"
n22:    .asciz  "HARMONIC MAJOR"
n23:    .asciz  "DORIAN b5"
n24:    .asciz  "PHRYGIAN b4"
n25:    .asciz  "LYDIAN b3"
n26:    .asciz  "MIXOLYDIAN b2"
n27:    .asciz  "LYDIAN AUG #2"
n28:    .asciz  "LOCRIAN bb7"
n29:    .asciz  "DOUBLE HARMONIC"
n30:    .asciz  "LYDIAN #2 #6"
n31:    .asciz  "ULTRAPHRYGIAN"
n32:    .asciz  "HUNGARIAN MINOR"
n33:    .asciz  "ORIENTAL"
n34:    .asciz  "IONIAN #2 #5"
n35:    .asciz  "LOCRIAN bb3 bb7"
n36:    .asciz  "MAJOR PENTATONIC"
n37:    .asciz  "EGYPTIAN"
n38:    .asciz  "MAN GONG"
n39:    .asciz  "RITUSEN"
n40:    .asciz  "MINOR PENTATONIC"
n41:    .asciz  "BLUES"
n42:    .asciz  "MAJOR BLUES"
n43:    .asciz  "HIRAJOSHI"
n44:    .asciz  "IN-SEN"
n45:    .asciz  "IWATO"
n46:    .asciz  "KUMOI"
n47:    .asciz  "PELOG"
n48:    .asciz  "WHOLE TONE"
n49:    .asciz  "DIMINISHED W-H"
n50:    .asciz  "DIMINISHED H-W"
n51:    .asciz  "AUGMENTED"
n52:    .asciz  "CHROMATIC"

        .data
        .balign 4
kl_shown:                               | the answer the keyboard shows, -2 none
        .long   -2
sc_pushed:  .long 0                     | encoder F was pushed at the last tick
sc_turned:  .long 0                     | ... and turned since
sc_client:  .long 0                     | the chooser's client
sc_shown:   .long 0                     | the ID it opened on
sc_win:     .long 0                     | the chooser's window, 0 closed
sc_level:   .long 0                     | 0 the families, 1 a family's scales
sc_fam:     .long 0                     | the family shown at level 1
sc_sel:     .long 0                     | the cursor's row
sc_top:     .long 0                     | the first row shown
sc_mode:    .long 0                     | 0 the families, 1 the Part window, 2 a track's (sc_pick_mode)
sc_pfunc:   .long 0                     | FUNC was held when encoder F was pushed
sc_title:   .space 8                    | PART and the tonic
sc_band:    .space 64                   | the title band: <set>/<project>
sc_dirty:   .long 0                     | scales.work is due
sc_nowrite: .long 0                     | scales.work was refused: never overwritten
sc_backup:  .long 0                     | the next write first copies scales.work to scales.bak
FMT_WORK:   .asciz "%s/scales.work"
FMT_STRD:   .asciz "%s/scales.strd"
FMT_BAK:    .asciz "%s/scales.bak"
MODE_R:     .asciz "r"
MODE_W:     .asciz "w"

        .section .bss
        .balign 4
sc_lib:     .space LIB_B                | bank * 32 + Part * 8 + track: the ID, 0 the KEY's own
sc_alib:    .space LIB_A                | (bank * 4 + Part) * 2: the Part scale's ID (0 OFF), its tonic 0..11
sc_own:     .space LIB_O                | (bank * 4 + Part) * 2: bit t MIDI track t has its own scale; TRACKS_SET, PART_SET
sc_stage:   .space LIB_T3               | scales.work read here before it is applied
sc_hdr:     .space 16                   | 'SCLS', version 3, LIB_T3, CRC-32 of sc_lib, sc_alib and sc_own
sc_ctx:     .space 4120                 | STORE_CTX
sc_path:    .space 260
sc_psrc:    .space 260

| ==== scales.work: STORE's handlers (modules/store) ========================
| scales.work beside the bank files: the header, then sc_lib, sc_alib and
| sc_own (version 3; version 1 is sc_lib alone, version 2 sc_lib and
| sc_alib; what an older file does not hold reads 0, and the next write
| makes it version 3). Written at the
| bank writer and before the project store when an ID changed; scales.strd
| is its copy at the project store, copied back at a project reload. No
| file: no scale past the KEY's own. A file that is not version 1, 2 or 3, or
| fails its CRC, is refused (STORE's prompt) and never written over. Handlers may
| clobber every register.

        .text
        .balign 2

| sc_clear: d1 = a bank mask -> those banks' IDs 0. Clobbers d0-d2, a0.
sc_clear:
        moveq   #0,%d2
1:      btst    %d2,%d1
        beq.w   3f
        move.l  %d2,%d0
        lsl.l   #5,%d0
        lea     sc_lib,%a0
        adda.l  %d0,%a0
        moveq   #8,%d0
2:      clr.l   (%a0)+
        subq.l  #1,%d0
        bne.w   2b
        move.l  %d2,%d0
        lsl.l   #3,%d0
        lea     sc_alib,%a0
        adda.l  %d0,%a0
        clr.l   (%a0)+                  | the bank's four Part scales
        clr.l   (%a0)
        move.l  %d2,%d0
        lsl.l   #3,%d0
        lea     sc_own,%a0
        adda.l  %d0,%a0
        clr.l   (%a0)+                  | ... and their sc_own words
        clr.l   (%a0)
3:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne.w   1b
        rts

| sc_copy_file: a0 = the source format, a1 = the destination's -> d0 < 0
| when the copy failed.
sc_copy_file:
        move.l  %a1,-(%sp)
        lea     sc_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        move.l  (%sp)+,%a0
        lea     sc_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     sc_psrc
        pea     sc_path
        jsr     F_COPY
        lea     12(%sp),%sp
        rts

| sc_write -> d0 = 0 when scales.work holds sc_lib, sc_alib and sc_own.
sc_write:
        move.l  %d2,-(%sp)
        tst.l   sc_backup
        beq.w   1f
        clr.l   sc_backup               | the refused file kept as scales.bak
        lea     FMT_WORK,%a0
        lea     FMT_BAK,%a1
        bsr.w   sc_copy_file
1:      lea     sc_lib,%a0
        move.l  #LIB_T3,%d0
        moveq   #0,%d1
        jsr     store_crc32
        move.l  %d0,sc_hdr+12
        move.l  #FMAGIC,%d0
        move.l  %d0,sc_hdr
        moveq   #3,%d0
        move.l  %d0,sc_hdr+4
        move.l  #LIB_T3,%d0
        move.l  %d0,sc_hdr+8
        lea     FMT_WORK,%a0
        lea     sc_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     sc_path,%a0
        lea     MODE_W,%a1
        lea     sc_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bmi.w   8f
        lea     sc_hdr,%a0
        moveq   #16,%d0
        jsr     store_fwrite
        move.l  %d0,%d2
        lea     sc_lib,%a0
        move.l  #LIB_T3,%d0
        jsr     store_fwrite
        subq.l  #1,%d0
        bne.w   7f
        subq.l  #1,%d2
        bne.w   7f
        jsr     store_fclose
        moveq   #0,%d0
        bra.w   9f
7:      jsr     store_fclose
8:      moveq   #-1,%d0
9:      move.l  (%sp)+,%d2
        rts

sc_write_due:
        tst.l   sc_dirty
        beq.w   1f
        tst.l   sc_nowrite
        bne.w   1f
        bsr.w   sc_write
        tst.l   %d0
        bne.w   1f
        clr.l   sc_dirty
1:      rts

| sc_read: d1 = a bank mask -> d0 = 0 the masked banks read, 1 no file, 2 a
| file that is not scales.work version 1, 2 or 3 or fails its CRC (nothing
| is touched then).
sc_read:
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        move.l  %d1,%d3
        lea     FMT_WORK,%a0
        lea     sc_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     sc_path,%a0
        lea     MODE_R,%a1
        lea     sc_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bpl.w   1f
        moveq   #1,%d0
        bra.w   9f
1:      lea     sc_hdr,%a0
        moveq   #16,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        lea     sc_hdr,%a0
        move.l  (%a0),%d0
        cmpi.l  #FMAGIC,%d0
        bne.w   7f
        move.l  4(%a0),%d0              | the version
        move.l  #LIB_T3,%d2
        cmpi.l  #3,%d0
        beq.w   5f
        move.l  #LIB_T,%d2              | version 2: no sc_own
        cmpi.l  #2,%d0
        beq.w   5f
        move.l  #LIB_B,%d2              | version 1: sc_lib alone
        cmpi.l  #1,%d0
        bne.w   7f
5:      move.l  8(%a0),%d0
        cmp.l   %d2,%d0
        bne.w   7f
        lea     sc_stage+LIB_B,%a0      | what the file does not hold reads 0
        moveq   #(LIB_A+LIB_O)>>2,%d0
8:      clr.l   (%a0)+
        subq.l  #1,%d0
        bne.w   8b
        lea     sc_stage,%a0
        move.l  %d2,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        jsr     store_fclose
        lea     sc_stage,%a0
        move.l  %d2,%d0
        moveq   #0,%d1
        jsr     store_crc32
        cmp.l   sc_hdr+12,%d0
        bne.w   6f
        moveq   #0,%d2                  | the bank
2:      btst    %d2,%d3
        beq.w   4f
        move.l  %d2,%d0
        lsl.l   #5,%d0
        lea     sc_stage,%a0
        adda.l  %d0,%a0
        lea     sc_lib,%a1
        adda.l  %d0,%a1
        moveq   #8,%d1
3:      move.l  (%a0)+,(%a1)+
        subq.l  #1,%d1
        bne.w   3b
        move.l  %d2,%d0
        lsl.l   #3,%d0
        lea     sc_stage+LIB_B,%a0
        adda.l  %d0,%a0
        lea     sc_alib,%a1
        adda.l  %d0,%a1
        move.l  (%a0)+,(%a1)+
        move.l  (%a0),(%a1)
        lea     sc_stage+LIB_T,%a0
        adda.l  %d0,%a0
        lea     sc_own,%a1
        adda.l  %d0,%a1
        move.l  (%a0)+,(%a1)+
        move.l  (%a0),(%a1)
4:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne.w   2b
        moveq   #0,%d0
        bra.w   9f
7:      jsr     store_fclose
6:      moveq   #2,%d0
9:      movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts

| sc_load: d1 = a bank mask: those banks from scales.work; empty when it has
| none, empty and never overwritten when it is refused.
sc_load:
        move.l  %d1,%d4
        bsr.w   sc_read
        tst.l   %d0
        beq.w   9f
        move.l  %d0,%d5
        move.l  %d4,%d1
        bsr.w   sc_clear
        cmpi.l  #2,%d5
        bne.w   9f
        moveq   #1,%d0
        move.l  %d0,sc_nowrite
        moveq   #SC_CLIENT,%d0          | STORE's prompt offers what to do with it
        moveq   #0,%d1
        jsr     store_refuse
9:      rts

sc_st_loadall_pre:
        clr.l   sc_nowrite
        clr.l   sc_dirty
        move.l  #0xffff,%d1
        bra.w   sc_load

sc_st_loadmask_pre:                     | d1 = the mask
        bra.w   sc_load


sc_st_newproj:
        move.l  #0xffff,%d1
        bsr.w   sc_clear
        lea     sc_own,%a0              | every track following the Part scale, which is
        moveq   #64,%d0                 | SCALE QUANTIZER's SCALE / ROOT until one is set
1:      move.w  #0x8000,(%a0)+
        subq.l  #1,%d0
        bne.s   1b
        clr.l   sc_nowrite
        clr.l   sc_dirty
        rts

| SAVE PROJECT writes the contexts still on SCALE QUANTIZER's scale into
| their Part scales. The bank writer does not: stock writes the banks in the
| background after a load, before SCALE QUANTIZER reads project.work.
sc_st_pstore_pre:
        move.l  %d2,-(%sp)
        bsr.w   sc_migrate
        move.l  (%sp)+,%d2
sc_st_bankw_post:
        bra.w   sc_write_due

sc_st_pstore_post:
        tst.l   sc_nowrite
        bne.w   9f
        lea     FMT_WORK,%a0
        lea     FMT_STRD,%a1
        bra.w   sc_copy_file
9:      rts

| A project reload: scales.strd back to scales.work and read; a project
| stored without one has no scale past the KEY's own.
sc_st_preload_post:
        lea     FMT_STRD,%a0
        lea     FMT_WORK,%a1
        bsr.w   sc_copy_file
        clr.l   sc_nowrite
        clr.l   sc_dirty
        tst.l   %d0
        bmi.w   1f
        move.l  #0xffff,%d1
        bra.w   sc_load
1:      move.l  #0xffff,%d1
        bsr.w   sc_clear
        moveq   #1,%d0
        move.l  %d0,sc_dirty
        rts

sc_st_partclear:                        | d0 = the Part
        andi.l  #3,%d0
        mvz.b   CUR_BANK,%d1
        andi.l  #15,%d1
        lsl.l   #2,%d1
        add.l   %d1,%d0                 | the context: bank * 4 + Part
        move.l  %d2,-(%sp)
        move.l  %d0,-(%sp)
        bsr.w   sc_migrate              | the other contexts keep their scale
        move.l  (%sp)+,%d0
        move.l  (%sp)+,%d2
        lea     sc_alib,%a0
        clr.w   (%a0,%d0.l*2)           | the Part scale OFF
        lea     sc_own,%a0
        move.l  #BOTH_SET,%d1
        move.w  %d1,(%a0,%d0.l*2)       | every track following it
        lsl.l   #3,%d0
        lea     sc_lib,%a0
        adda.l  %d0,%a0
        clr.l   (%a0)+
        clr.l   (%a0)
        moveq   #1,%d0
        move.l  %d0,sc_dirty
        rts

| d0 = IGNORE / OVERWRITE / BACKUP for a refused scales.work. OVERWRITE
| leaves the banks it would have filled empty and writes the file at the
| next save; BACKUP has that write copy the file to scales.bak first.
sc_st_answer:
        tst.l   %d0
        beq.w   9f
        cmpi.l  #2,%d0
        bne.w   1f
        moveq   #1,%d0
        move.l  %d0,sc_backup
1:      clr.l   sc_nowrite
        moveq   #1,%d0
        move.l  %d0,sc_dirty
9:      rts
