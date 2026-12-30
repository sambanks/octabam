| amo.s -- AUDIOMIDIOUT: an audio track's START becomes a MIDI note on the DIN
| MIDI OUT and, with USB in the remix, on USB MIDI, on a channel and an output
| chosen per pattern and per track in PATTERN SETTINGS.
|
| One DRAM unit, four parts.
|
| THE RENDERER. A detour at the stock sample renderer's entry 0x40004008
| (`lea -48(%sp),%sp ; movem.l %d2-%d7/%a2-%a6,(%sp)`, replayed below before
| the jump to 0x40004010). The kind table's FLEX entry 0x400d6438 stays the
| head of HOOKS's machine chain (CX OSC, OCTA303, WAVE CF): every chain ends
| in this routine for a track no machine claims, so a FLEX or STATIC track
| reaches it and a track a machine renders itself does not. The packer calls
| a track's renderer twice a frame and runs the start handler between the two
| calls; the second call (end = 16) comes every frame, and on a START frame
| bit 4 of the nibble byte 0x46104d0c[t] is set (modules/usb-midi-tracks).
| On that second call, for track t (0..7):
|     b  = amo_tab[(PLAY_BANK * 16 + PLAY_PTN) * 8 + t]
|     ch = b & 0x3f (0 = OFF, 1..16; more is OFF), dest = b >> 6 (MIDI DEST)
|     9(ch-1)  note  VEL        note = NOTE_BASE + the semitones PTCH shows
| and GATE_FRAMES second calls later 8(ch-1) note 0, on the channel and to
| the output the note-on used. PTCH is the high byte of the frame's parameter record's first
| halfword (pointer 0x800062a8): 64 = unpitched, 5 = a semitone. The note is
| the semitones stock's PTCH formatter shows (amo_note), so PTCH -0.8..+0.8 is note
| 60 (C4), -12.0 is 48 and +12.0 is 72. The
| playing pattern is 0x800065bd / 0x800065be (KITS and MIDI SCENES read the
| same bytes): with TRACK PATTERNS a track on its own pattern follows the
| global pattern's setting.
|
| RETRIGS. The stock renderer restarts a voice for each repeat with
| jsr 0x4000f450 at 0x4000421c; its operand (0x4000421e) points at
| amo_retrig, which closes the note if its gate has not run out and sends the
| note again. On a START frame the first call also restarts the OLD voice
| there; that hit is skipped (the START's own note follows in the second
| call).
|
| CLOSING NOTES. A new START closes the track's note first. A track no longer
| rendered (a machine, part or project change) is swept: amo_seen holds a bit
| per track rendered in the current frame, and a second call that finds its
| own bit set opens a new frame and closes the note of every track not seen
| in the frame before. A change of the playing pattern closes every note.
|
| THE WIRE. Nothing here sends from the frame interrupt. amo_put writes a
| message into amo_ring (single producer: the frame interrupt; single
| consumer: the sys task) and amo_post posts amo_kick through stock's
| deferred-call queue (0x40000c3c, record type 21: the engine queue forwards it
| to the sys task, the task that handles the panel's keys), at most
| one post outstanding. Each ring slot carries its message's output (MIDI
| DEST), and amo_send sends it there: BOTH through stock's MIDI OUT entry
| 0x40010bc8(3, buf), which writes UART0's ring under the interrupt mask and,
| with USB in the remix, whose detour mirrors the message to USB MIDI; DIN
| through the same entry past that detour (amo_din_tx; without USB, the
| entry itself); USB into USB MIDI's queue only (usbmidi_tx_append, as the
| detour queues it; without USB, nowhere). TRAPS
| trap-late-frame: the USB encoder runs unmasked, so it must not run in the
| frame interrupt.
|
| THE ROWS. PATTERN SETTINGS' audio tabs T1..T8 share one row table, stock
| 0x400d12b8 (the AUDIO TRACK header and five rows of 24 bytes: name, 0,
| edit, display, 0, 0). amo_rows is that table with a seventh row, MIDI OUT,
| and an eighth, MIDI DEST; the manifest points the eight tabs' row pointers
| here and raises their counts from 6 to 8 (the list shows six rows and
| scrolls). A display routine returns the value's text; an edit(delta) is
| called with the encoder's delta, or 0 for a key press (the next value,
| wrapping), as stock's TRIG QUANT row 0x40081fe8 is. MIDI OUT is the byte's
| channel (amo_edit, amo_disp: OFF, 1..16), MIDI DEST its top two bits
| (amo_dedit, amo_ddisp: BOTH, DIN, USB); each edit keeps the other's bits.
| The value is the shown pattern's (bank 0x100b14ce, pattern 0x100b14d0, the
| tab's track from 0x40081ef8), as stock's rows.
|
| THE FILE. amo_tab, 16 banks x 16 patterns x 8 tracks, is a STORE client
| (id 12): audiomidi.work beside the bank files, written at the bank write and
| the project store when an edit is due, copied to .strd at a store and back
| at a reload. An edit sets stock's own "bank edited" flags, as stock's rows
| do, so SAVE PROJECT runs the bank writer. There is no CS1 copy: an edit not
| saved is lost at power-off.
| audiomidi.work: 'AMOW', version 1, payload length 2048, CRC-32 of the
| payload; then amo_tab. A file that is not that is listed by STORE and never
| written over (amo_nowrite); the banks it would have filled read OFF.
| A byte is dest << 6 | channel: 0 = BOTH, 1 = DIN, 2 = USB (3 reads BOTH).
| A file written before MIDI DEST holds channels only, so every track in it
| reads BOTH, the notes' output before the row: no new version, no migration.

        .include "remix.inc"            | AMO_STOCK_ROWS: stock's six AUDIO TRACK rows

        .text
        .global amo_render, amo_retrig, amo_kick, amo_rows, amo_disp, amo_edit, amo_note
        .global amo_dedit, amo_ddisp, amo_send, amo_din_tx
        .global amo_tab, amo_state, amo_dbg, amo_head, amo_tail, amo_dirty, amo_nowrite
        .global amo_st_loadall_pre, amo_st_loadmask_pre, amo_st_newproj, amo_st_bankw_post
        .global amo_st_pstore_pre, amo_st_pstore_post, amo_st_preload_post, amo_st_answer
        .global amo_st_fromcs1, amo_close, amo_edited, amo_needfile
        .extern store_path, store_fopen, store_fread, store_fwrite, store_fclose, store_crc32, store_refuse

        .set    VEL,         100
        .set    GATE_FRAMES, 160            | ~58 ms at 16 samples/frame, 44.1 kHz
        .set    NOTE_BASE,   60             | PTCH 0 (raw 64) -> C4
        .set    FP_PTR,      0x800062a8     | the packer's per-track parameter record
        .set    BANK_PTR,    0x46c82456     | the bank blob pointer (wavecf.s)
        .set    PART_IDX,    0x100b14cf     | the current Part
        .set    PART_OFF,    0x8ed80        | Part' = bank + PART_OFF + Part * PART_SIZE
        .set    PART_SIZE,   6322
        .set    SIG_OFF,     0x3c           | Part' + 0x3c + 30 * track: a machine's signature
        .set    NIBBLE,      0x46104d0c     | [t] bit 4: a voice starts this frame
        .set    MUTE_WORD,   0x80000008     | long: bits 0-7 solo, 8-15 mute, 16-23 cue (track t = bit t)
        .set    PLAY_BANK,   0x800065bd     | byte: the playing pattern's bank
        .set    PLAY_PTN,    0x800065be     | byte: the playing pattern
        .set    RENDER_BODY, 0x40004010     | the stock renderer past its displaced prologue
        .set    START_HANDLER, 0x4000f450
        .set    DEFER,       0x40000c3c     | (queue, record {byte 21, 0, long fn}): fn runs in the task
        .set    ENGQ,        0x460d17ce     | the engine queue (job 21 runs on the sys task, TRAPS trap-job21)
        .set    MIDI_TX,     0x40010bc8     | (len, buf): the MIDI OUT entry
        .set    MIDI_TX_BODY, 0x40010bd0    | the entry past `lea -20(%sp),%sp ; movem.l %d2-%d5/%a2,(%sp)`
        .set    UI_TRACK,    0x40081ef8     | () -> the PATTERN SETTINGS tab's track (PAT: -1)
        .set    UI_BANK,     0x100b14ce     | byte: the shown bank
        .set    UI_PTN,      0x100b14d0     | byte: the shown pattern
        .set    UI_DONE,     0x40027e00     | where stock's rows end an edit
        .set    PSET_WIN,    0x460fab34     | PATTERN SETTINGS' window (nonzero: open)
        .set    CLOSE_GO,    0x40082efe     | the close past its displaced `tst.l PSET_WIN`
        .set    BANKPTR,     0x46c82456     | the current bank's RAM blob
        .set    EDIT_LONG,   0x9b332        | bank + this: "written by the next bank write"
        .set    EDIT_FLAG,   0x100f8598
        .set    F_COPY,      0x40016388     | (dst path, src path, 0) -> <0 error
        .set    FMAGIC,      0x414d4f57     | 'AMOW'
        .set    TAB_B,       2048           | 16 banks x 16 patterns x 8 tracks
        .set    BANK_B,      128
        .set    CLIENT_ID,   12             | STORE's refusal registry (store/manifest.py CLIENT_IDS)
        .set    RING_N,      256            | messages; a power of two
        .set    CH_MASK,     0x3f           | a table byte's channel: 0 = OFF, 1..16 (more is OFF)
        .set    DEST_SHIFT,  6              | a table byte's top two bits: MIDI DEST
        .set    DEST_DIN,    1              | 0 = BOTH (the default), 1 = DIN only, 2 = USB only
        .set    DEST_USB,    2

| ============================================================ renderer ====
| amo_render(track, ping, start, end): the stock renderer's arguments, at
| 4(%sp).. on entry. Registers kept; the stock routine is entered with the
| stack as it came.
|
| Two exits come before any register is saved (d0, d1, a0 and a1 are the
| renderer's scratch: stock's own body changes them, its prologue saves only
| d2 and up). The frame's first call, and a track past T8, go straight to
| stock's prologue. A second call of an audio track goes there too when
| nothing can happen in it: no note pending, nothing queued, and the playing
| pattern's eight MIDI OUT channels all OFF (its two longwords, MIDI DEST's
| bits masked off: a track on OFF exits whatever its output). That skips the
| pattern check, the sweep, the state walk and the register save; amo_seen
| and amo_lastpat are left as they were, which is harmless with no note
| pending (the first slow call after it closes nothing that is not there).
| amo_dbg + 0 counts the second calls that did not take it.
amo_render:
        moveq   #16,%d0
        cmp.l   16(%sp),%d0             | end: the frame's first call
        bne     amo_pro
        moveq   #8,%d0
        cmp.l   4(%sp),%d0              | track: an audio track only (8 <= track: out)
        bls     amo_pro
        move.l  amo_state,%d0
        or.l    amo_state+4,%d0
        or.l    amo_state+8,%d0
        or.l    amo_state+12,%d0
        or.l    amo_state+16,%d0
        or.l    amo_state+20,%d0
        or.l    amo_state+24,%d0
        or.l    amo_state+28,%d0
        andi.l  #0xff000000,%d0         | a note pending (note + 1 in each state's first byte)
        bne.s   amo_slow
        move.l  amo_head,%d0
        cmp.l   amo_tail,%d0
        bne.s   amo_slow                | messages queued
        mvz.b   PLAY_BANK,%d0
        andi.l  #15,%d0
        lsl.l   #4,%d0
        mvz.b   PLAY_PTN,%d1
        andi.l  #15,%d1
        add.l   %d1,%d0
        lsl.l   #3,%d0
        lea     amo_tab,%a0
        adda.l  %d0,%a0                 | the playing pattern's eight bytes
        move.l  (%a0),%d0
        or.l    4(%a0),%d0
        andi.l  #0x3f3f3f3f,%d0         | the channels (CH_MASK), not MIDI DEST's bits
        beq     amo_pro                 | every track OFF: nothing to do
amo_slow:
        lea     -48(%sp),%sp
        movem.l %d0-%d7/%a0-%a3,(%sp)   | args now at 52 track, 56 ping, 60 start, 64 end
        move.l  52(%sp),%d4             | d4 = track
        addq.l  #1,amo_dbg              | second calls of an audio track past the fast exit
        bsr     amo_patchk              | the playing pattern changed: close every note
        bsr     amo_sweep               | a new frame: close the notes of tracks not rendered
        bsr     amo_state_of            | a3 = this track's state
        tst.b   (%a3)
        beq.s   1f                      | nothing pending
        mvz.w   2(%a3),%d3
        subq.l  #1,%d3
        move.w  %d3,2(%a3)
        tst.l   %d3
        bne.s   1f
        bsr     amo_off                 | the gate ran out
1:      lea     NIBBLE,%a2
        adda.l  %d4,%a2
        btst    #4,(%a2)                | a voice starts this frame
        beq.s   2f
        addq.l  #1,amo_dbg+4            | STARTs seen
        tst.b   (%a3)
        beq.s   3f
        bsr     amo_off                 | a new START closes the note still sounding
3:      bsr     amo_on
2:      bsr     amo_post
        movem.l (%sp),%d0-%d7/%a0-%a3
        lea     48(%sp),%sp
amo_pro:
        lea     -48(%sp),%sp            | the stock renderer's displaced prologue
        movem.l %d2-%d7/%a2-%a6,(%sp)
        jmp     RENDER_BODY

| amo_retrig(track, a, b): the renderer's call of the start handler for one
| repeat. Everything is kept: the caller holds its registers live across it.
amo_retrig:
        lea     -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)   | return address at 60, track at 64
        move.l  64(%sp),%d4
        cmpi.l  #8,%d4
        bcc.s   9f
        lea     NIBBLE,%a2
        adda.l  %d4,%a2
        btst    #4,(%a2)                | a START frame: the old voice, replaced in
        bne.s   9f                      | this frame's second call; nothing for it
        addq.l  #1,amo_dbg+20           | repeats seen
        bsr     amo_state_of
        tst.b   (%a3)
        beq.s   1f                      | the gate already ran out
        bsr     amo_off
1:      bsr     amo_on
        bsr     amo_post
9:      movem.l (%sp),%d0-%d7/%a0-%a6
        lea     60(%sp),%sp
        .ifdef  AMO_UTM
        jmp     utm_retrig                | USB MIDI TRACKS in the remix: its retrig next, then stock's handler
        .else
        jmp     START_HANDLER
        .endif

| amo_state_of: d4 = track -> a3 = its state: +0 note + 1 (0 = none),
| +1 dest << 6 | channel 0..15 (the note-on's, so its note-off follows it),
| +2 frames left (word). Clobbers d0.
amo_state_of:
        move.l  %d4,%d0
        lsl.l   #2,%d0
        lea     amo_state,%a3
        adda.l  %d0,%a3
        rts

| amo_patchk: the playing pattern (bank, pattern) differs from the one last
| seen: close every pending note. Clobbers d0-d3, d5, d6, a0, a3.
amo_patchk:
        mvz.b   PLAY_BANK,%d5
        lsl.l   #8,%d5
        mvz.b   PLAY_PTN,%d6
        or.l    %d6,%d5
        cmp.l   amo_lastpat,%d5
        beq.s   9f
        move.l  %d5,amo_lastpat
        lea     amo_state,%a3
        moveq   #8,%d6
1:      tst.b   (%a3)
        beq.s   2f
        addq.l  #1,amo_dbg+16           | notes closed by a pattern change
        bsr     amo_off
2:      addq.l  #4,%a3
        subq.l  #1,%d6
        bne.s   1b
9:      rts

| amo_sweep: on the first second call of a new frame (this track's bit already
| set in amo_seen), close the pending note of every track not rendered in the
| frame before, then start the new frame's set with this track.
| In: d4 = track. Clobbers d0-d3, d5, d6, a0, a3.
amo_sweep:
        mvz.b   amo_seen,%d5
        btst    %d4,%d5
        beq.s   2f                      | first time this frame for this track
        moveq   #0,%d6                  | d6 = track u
        lea     amo_state,%a3
1:      tst.b   (%a3)
        beq.s   3f                      | u has nothing pending
        btst    %d6,%d5
        bne.s   3f                      | u was rendered: its own gate counts
        addq.l  #1,amo_dbg+12           | notes closed for a track no longer rendered
        bsr     amo_off
3:      addq.l  #4,%a3
        addq.l  #1,%d6
        cmpi.l  #8,%d6
        bne.s   1b
        moveq   #0,%d5                  | a new frame
2:      bset    %d4,%d5
        move.b  %d5,amo_seen
        rts

| amo_on: queue the note-on of track d4 on its channel in the playing
| pattern and arm the gate; nothing when that channel is OFF, or when the
| track is silenced: muted (bit 8 + t of MUTE_WORD, which PATTERN MUTE
| republishes as GLOBAL or PATTERN) or soloed out (some solo bit set and not
| this track's). MUTE MODES changes what a silenced track sounds like, not
| this word. Only the note-on is withheld: the note still pending closes at
| its gate, a new START or a pattern change as before (amo_off, amo_sweep).
| The note goes to the track's MIDI DEST, and the state keeps it for the
| note-off, so a MIDI DEST edit while the note sounds closes it where it opened.
| In: a3 = state, d4 = track. Clobbers d0-d3, a0, a2.
amo_on:
        bsr     amo_chan                | d0 = dest << 8 | channel (0 OFF, 1..16)
        tst.b   %d0
        beq.s   9f                      | OFF, whatever the output
        .if     AMO_NSIGS
        move.l  %d0,%d2
        bsr     amo_machine             | a machine that renders its own audio?
        bne.s   8f
        move.l  %d2,%d0
        .endif
        move.l  MUTE_WORD,%d1
        move.l  %d4,%d2
        addq.l  #8,%d2
        btst    %d2,%d1                 | muted
        bne.s   9f
        move.l  %d1,%d3
        andi.l  #0xff,%d3
        beq.s   1f                      | nothing soloed
        btst    %d4,%d1
        beq.s   9f                      | soloed out
1:
        subq.l  #1,%d0                  | dest << 8 | channel 0..15
        move.l  %d0,%d3
        lsr.l   #2,%d3
        andi.l  #0xc0,%d3               | dest << 6
        or.l    %d0,%d3
        move.b  %d3,1(%a3)              | the note-off goes out on this channel, to this output
        movea.l FP_PTR,%a2
        mvz.b   (%a2),%d1               | PTCH, raw
        bsr     amo_note                | d1 = the note
        move.l  %d1,%d2
        addq.l  #1,%d2
        move.b  %d2,(%a3)               | pending: note + 1
        move.w  #GATE_FRAMES,2(%a3)
        ori.l   #0x90,%d0               | dest << 8 | 9(ch-1)
        moveq   #VEL,%d2
        bsr     amo_put
        addq.l  #1,amo_dbg+8            | note-ons queued
9:      rts
8:      addq.l  #1,amo_dbg+48           | a machine's track: no note
        rts

| amo_machine: d4 = track -> d0 = 1 (flags set) when, in the current Part, the
| track is FLEX and signed by one of the remix's machines that render their
| own audio (amo_sigs: HOOKS' machines, remix.inc), else 0. The Part and the
| signature are read as the machines read them (wavecf.s wc_curpart, wc_sig):
| WAVE and SAWWW call the stock renderer on a START frame, so this detour sees
| their tracks' STARTs. Clobbers d0, d1, a0.
        .if     AMO_NSIGS
amo_machine:
        move.l  BANK_PTR,%d1
        cmpi.l  #0x40000000,%d1
        bcs.s   8f                      | no bank loaded
        movea.l %d1,%a0
        adda.l  #PART_OFF,%a0
        mvz.b   PART_IDX,%d1
        andi.l  #3,%d1
        move.l  #PART_SIZE,%d0
        muls.l  %d0,%d1
        adda.l  %d1,%a0                 | the current Part'
        moveq   #0,%d1
        move.b  0x22(%a0,%d4.l),%d1
        subq.l  #1,%d1
        bne.s   8f                      | not FLEX
        moveq   #30,%d1
        muls.l  %d4,%d1
        adda.l  %d1,%a0
        mvz.b   SIG_OFF(%a0),%d0
        lsl.l   #8,%d0
        mvz.b   SIG_OFF+1(%a0),%d1
        or.l    %d1,%d0
        lsl.l   #8,%d0
        mvz.b   SIG_OFF+2(%a0),%d1
        or.l    %d1,%d0
        lsl.l   #8,%d0                  | the three bytes, then 0: amo_sigs' form
        lea     amo_sigs,%a0
1:      move.l  (%a0)+,%d1
        beq.s   8f                      | the table's end: no machine of ours
        cmp.l   %d1,%d0
        bne.s   1b
        moveq   #1,%d0
        rts
8:      moveq   #0,%d0
        rts
        .endif

| amo_note: d1 = PTCH raw (64 = unpitched, 5 = a semitone) -> d1 = the note:
| NOTE_BASE plus the whole semitones stock's PTCH formatter 0x4003b4b0 prints.
| It prints "%c%d.%d": '-' for raw <= 63, '+' above, |raw - 64| / 5 (as
| |raw - 64| * 13108 >> 16) and the tenths (|raw - 64| mod 5) * 2. So the
| semitones are (raw - 64) / 5 truncated toward zero: -11.6 plays -11, as
| shown. Raw 0..255 gives notes 48..98. Clobbers d3.
amo_note:
        moveq   #5,%d3
        subi.l  #64,%d1
        bmi.s   1f
        divu.l  %d3,%d1                 | raw >= 64: + (raw - 64) / 5
        bra.s   2f
1:      neg.l   %d1
        divu.l  %d3,%d1                 | raw < 64: - (64 - raw) / 5
        neg.l   %d1
2:      addi.l  #NOTE_BASE,%d1
        rts

| amo_chan: d4 = track -> d0 = its MIDI DEST << 8 | its channel in the playing
| pattern (0 = OFF, 1..16). A channel past 16 is OFF and the reserved
| output 3 is BOTH. Clobbers d1, a0.
amo_chan:
        mvz.b   PLAY_BANK,%d0
        andi.l  #15,%d0
        lsl.l   #4,%d0
        mvz.b   PLAY_PTN,%d1
        andi.l  #15,%d1
        add.l   %d1,%d0
        lsl.l   #3,%d0
        add.l   %d4,%d0
        lea     amo_tab,%a0
        mvz.b   (%a0,%d0.l),%d0
        move.l  %d0,%d1
        andi.l  #CH_MASK,%d0
        cmpi.l  #16,%d0
        bls.s   1f
        moveq   #0,%d0                  | past 16: OFF
1:      lsr.l   #DEST_SHIFT,%d1
        cmpi.l  #DEST_USB,%d1
        bls.s   2f
        moveq   #0,%d1                  | the reserved 3: BOTH
2:      lsl.l   #8,%d1
        or.l    %d1,%d0
        rts

| amo_off: queue the note-off for the pending note at a3, on the channel and
| to the output its note-on used, velocity 0, and clear it. Clobbers d0-d3, a0.
amo_off:
        mvz.b   (%a3),%d1
        subq.l  #1,%d1                  | the note
        mvz.b   1(%a3),%d0              | dest << 6 | channel
        move.l  %d0,%d2
        lsl.l   #2,%d2
        andi.l  #0x300,%d2              | dest << 8
        andi.l  #15,%d0
        or.l    %d2,%d0
        ori.l   #0x80,%d0               | dest << 8 | 8(ch-1)
        moveq   #0,%d2
        clr.b   (%a3)
        bra     amo_put

| amo_put: d0 = dest << 8 | status, d1 = data 1, d2 = data 2: one message
| into the ring, its output (MIDI DEST) in the slot's fourth byte. A full
| ring drops the message and counts it. Clobbers d0, d3, a0.
amo_put:
        move.l  amo_head,%d3
        lsl.l   #2,%d3
        lea     amo_ring,%a0
        adda.l  %d3,%a0
        lsr.l   #2,%d3
        addq.l  #1,%d3
        andi.l  #RING_N-1,%d3
        cmp.l   amo_tail,%d3
        beq.s   9f                      | full
        move.b  %d0,(%a0)+
        move.b  %d1,(%a0)+
        move.b  %d2,(%a0)+
        lsr.l   #8,%d0
        move.b  %d0,(%a0)               | the output: 0 BOTH, 1 DIN, 2 USB
        move.l  %d3,amo_head            | published after the bytes
        rts
9:      addq.l  #1,amo_dbg+24           | messages dropped
        rts

| amo_post: something is queued and no kick is posted: post amo_kick to the
| sys task. Clobbers d0, d1, a0, a1 (DEFER's).
amo_post:
        move.l  amo_head,%d0
        cmp.l   amo_tail,%d0
        beq.s   9f                      | nothing queued
        tst.b   amo_kick_pending
        bne.s   9f                      | a kick is already posted
        moveq   #1,%d0
        move.b  %d0,amo_kick_pending
        pea     amo_kick_rec
        pea     ENGQ
        jsr     DEFER
        addq.l  #8,%sp
        addq.l  #1,amo_dbg+28           | kicks posted
9:      rts

| amo_kick: on the sys task, which also handles the panel's keys: it only moves
| three-byte messages, never a file or a wait. The flag is cleared first, so a message queued
| after the last check below posts again; then every queued message goes to
| its output (amo_send). A C routine: keeps d2-d7/a2-a6.
amo_kick:
        clr.b   amo_kick_pending
        lea     -8(%sp),%sp
        movem.l %d2/%a2,(%sp)
1:      move.l  amo_tail,%d2
        cmp.l   amo_head,%d2
        beq.s   9f
        move.l  %d2,%d0
        lsl.l   #2,%d0
        lea     amo_ring,%a2
        adda.l  %d0,%a2
        lea     amo_txbuf,%a0
        move.b  (%a2)+,(%a0)+
        move.b  (%a2)+,(%a0)+
        move.b  (%a2)+,(%a0)
        mvz.b   (%a2),%d0               | the output
        addq.l  #1,%d2
        andi.l  #RING_N-1,%d2
        move.l  %d2,amo_tail            | the slot is free once copied
        bsr     amo_send
        addq.l  #1,amo_dbg+32           | messages sent
        bra.s   1b
9:      movem.l (%sp),%d2/%a2
        lea     8(%sp),%sp
        rts

| amo_send: d0 = the output (MIDI DEST): amo_txbuf's three bytes go out there.
|   BOTH (0, and the reserved 3): stock's MIDI OUT entry. With USB in the
|        remix, USB's detour there queues the message for USB MIDI while a
|        host has the interface up, then lets it on to DIN.
|   DIN  (1): with USB in the remix, the same entry past USB's detour
|        (amo_din_tx), so DIN only; without it, the entry itself, which is
|        DIN's alone.
|   USB  (2): USB MIDI's queue only (usbmidi_tx_append, as USB's detour
|        queues it), while a host has the interface up; in a remix without
|        USB there is no USB MIDI, and the message goes nowhere.
| On the sys task (amo_kick). Trashes d0, d1, a0, a1.
amo_send:
        cmpi.l  #DEST_DIN,%d0
        beq.s   2f
        cmpi.l  #DEST_USB,%d0
        beq.s   3f
        pea     amo_txbuf               | BOTH
        moveq   #3,%d0
        move.l  %d0,-(%sp)
        jsr     MIDI_TX
        addq.l  #8,%sp
        rts
2:      addq.l  #1,amo_dbg+36           | messages sent to DIN only
        pea     amo_txbuf
        moveq   #3,%d0
        move.l  %d0,-(%sp)
        .ifdef  AMO_USB
        jsr     amo_din_tx              | past USB's detour of the entry
        .else
        jsr     MIDI_TX                 | no USB: nothing mirrors at the entry
        .endif
        addq.l  #8,%sp
        rts
3:
        .ifdef  AMO_USB
        tst.b   usbmidi_up
        beq.s   8f                      | no host has USB MIDI up
        addq.l  #1,amo_dbg+40           | messages queued for USB MIDI only
        lea     -8(%sp),%sp
        movem.l %d2-%d3,(%sp)
        moveq   #3,%d0
        lea     amo_txbuf,%a0
        jsr     usbmidi_tx_append       | queue, then kick; trashes d0-d3, a0, a1
        movem.l (%sp),%d2-%d3
        lea     8(%sp),%sp
        rts
        .endif
8:      addq.l  #1,amo_dbg+44           | USB only with no USB MIDI up: not sent
        rts

| amo_din_tx(len, buf): stock's MIDI OUT entry for DIN alone. Its first two
| instructions (USB's detour displaces exactly these, usb/manifest.py) are
| replayed here, then the body runs from 0x40010bd0 and returns to the
| caller: the bytes reach UART0's ring as from the entry, and USB's mirror
| at 0x40010bc8 is not run.
amo_din_tx:
        lea     -20(%sp),%sp            | the entry's displaced prologue
        movem.l %d2-%d5/%a2,(%sp)
        jmp     MIDI_TX_BODY

| ================================================================= row ====
| amo_slot_ui -> a0 = the shown pattern's byte for the tab's track, or 0 on
| the PAT tab. Clobbers d0, d1, a1 (and UI_TRACK's d0-d1/a0-a1).
amo_slot_ui:
        jsr     UI_TRACK
        cmpi.l  #8,%d0
        bcc.s   8f                      | PAT (-1) or past T8
        movea.l %d0,%a1                 | the track
        mvz.b   UI_BANK,%d0
        andi.l  #15,%d0
        lsl.l   #4,%d0
        mvz.b   UI_PTN,%d1
        andi.l  #15,%d1
        add.l   %d1,%d0
        lsl.l   #3,%d0
        add.l   %a1,%d0
        lea     amo_tab,%a0
        adda.l  %d0,%a0
        rts
8:      suba.l  %a0,%a0
        rts

| amo_disp() -> d0 = the text of MIDI OUT: OFF, 1..16. A C routine.
amo_disp:
        bsr     amo_slot_ui
        moveq   #0,%d0
        move.l  %a0,%d1
        beq.s   1f
        mvz.b   (%a0),%d0
        andi.l  #CH_MASK,%d0
        cmpi.l  #16,%d0
        bls.s   1f
        moveq   #0,%d0
1:      lsl.l   #2,%d0
        lea     amo_strtab,%a0
        move.l  (%a0,%d0.l),%d0
        rts

| amo_ddisp() -> d0 = the text of MIDI DEST: BOTH, DIN, USB. A C routine.
amo_ddisp:
        bsr     amo_slot_ui
        moveq   #0,%d0
        move.l  %a0,%d1
        beq.s   1f
        mvz.b   (%a0),%d0
        lsr.l   #DEST_SHIFT,%d0
        cmpi.l  #DEST_USB,%d0
        bls.s   1f
        moveq   #0,%d0                  | the reserved 3: BOTH
1:      lsl.l   #2,%d0
        lea     amo_dstrtab,%a0
        move.l  (%a0,%d0.l),%d0
        rts

| amo_edit(delta): MIDI OUT. Delta 0 (a key) steps to the next value, 16
| wrapping to OFF; a turn adds delta, held to OFF..16 (a channel past 16
| counts as OFF). MIDI DEST's bits are kept. Then the file is due and the
| bank marked edited, as stock's rows mark it, and the edit ends where
| theirs do (amo_mark).
amo_edit:
        lea     -8(%sp),%sp
        movem.l %d2/%a2,(%sp)
        bsr     amo_slot_ui
        move.l  %a0,%d0
        beq.s   9f
        movea.l %a0,%a2
        move.l  12(%sp),%d2             | delta (4 + 8 saved)
        mvz.b   (%a2),%d0
        andi.l  #CH_MASK,%d0
        cmpi.l  #16,%d0
        bls.s   0f
        moveq   #0,%d0                  | past 16: OFF, as shown
0:      tst.l   %d2
        bne.s   1f
        addq.l  #1,%d0                  | a press: the next value
        cmpi.l  #16,%d0
        bls.s   3f
        moveq   #0,%d0
        bra.s   3f
1:      add.l   %d2,%d0                 | a turn
        bpl.s   2f
        moveq   #0,%d0
2:      moveq   #16,%d1
        cmp.l   %d1,%d0
        ble.s   3f
        moveq   #16,%d0
3:      mvz.b   (%a2),%d1
        andi.l  #0xc0,%d1               | MIDI DEST, kept
        or.l    %d1,%d0
        move.b  %d0,(%a2)
amo_mark:                               | an edit made: d2/a2 saved at (%sp)
        moveq   #1,%d0
        move.l  %d0,amo_dirty
        move.l  %d0,amo_edited          | written at the window's close (amo_close)
        movea.l BANKPTR,%a0
        move.l  #EDIT_LONG,%d1
        move.l  %d0,(%a0,%d1.l)
        move.l  %d0,EDIT_FLAG
        movem.l (%sp),%d2/%a2
        lea     8(%sp),%sp
        jmp     UI_DONE
9:      movem.l (%sp),%d2/%a2
        lea     8(%sp),%sp
        rts

| amo_dedit(delta): MIDI DEST. Delta 0 (a key) steps BOTH -> DIN -> USB ->
| BOTH; a turn adds delta, held to BOTH..USB (the reserved 3 counts as BOTH).
| The channel's bits are kept. Then as amo_edit (amo_mark).
amo_dedit:
        lea     -8(%sp),%sp
        movem.l %d2/%a2,(%sp)
        bsr     amo_slot_ui
        move.l  %a0,%d0
        beq.s   9f
        movea.l %a0,%a2
        move.l  12(%sp),%d2             | delta (4 + 8 saved)
        mvz.b   (%a2),%d0
        lsr.l   #DEST_SHIFT,%d0
        cmpi.l  #DEST_USB,%d0
        bls.s   0f
        moveq   #0,%d0                  | the reserved 3: BOTH, as shown
0:      tst.l   %d2
        bne.s   1f
        addq.l  #1,%d0                  | a press: the next value
        cmpi.l  #DEST_USB,%d0
        bls.s   3f
        moveq   #0,%d0
        bra.s   3f
1:      add.l   %d2,%d0                 | a turn
        bpl.s   2f
        moveq   #0,%d0
2:      moveq   #DEST_USB,%d1
        cmp.l   %d1,%d0
        ble.s   3f
        moveq   #DEST_USB,%d0
3:      lsl.l   #DEST_SHIFT,%d0
        mvz.b   (%a2),%d1
        andi.l  #CH_MASK,%d1            | the channel, kept
        or.l    %d1,%d0
        move.b  %d0,(%a2)
        bra     amo_mark
9:      movem.l (%sp),%d2/%a2
        lea     8(%sp),%sp
        rts

| ======================================================== audiomidi.work ====
| amo_clear: d1 = a bank mask -> those banks' 128 bytes OFF. Clobbers d0, d2, a0.
amo_clear:
        moveq   #0,%d2
1:      btst    %d2,%d1
        beq.s   3f
        move.l  %d2,%d0
        lsl.l   #7,%d0
        lea     amo_tab,%a0
        adda.l  %d0,%a0
        moveq   #BANK_B/4,%d0
2:      clr.l   (%a0)+
        subq.l  #1,%d0
        bne.s   2b
3:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne.s   1b
        rts

| amo_write -> d0 = 0 when audiomidi.work holds amo_tab.
amo_write:
        move.l  %d2,-(%sp)
        tst.l   amo_backup
        beq.s   1f
        clr.l   amo_backup              | the refused file kept as audiomidi.bak
        lea     FMT_WORK,%a0
        lea     amo_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     FMT_BAK,%a0
        lea     amo_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     amo_psrc
        pea     amo_path
        jsr     F_COPY
        lea     12(%sp),%sp
1:      lea     amo_tab,%a0
        move.l  #TAB_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        move.l  %d0,amo_hdr+12
        move.l  #FMAGIC,%d0
        move.l  %d0,amo_hdr
        moveq   #1,%d0
        move.l  %d0,amo_hdr+4
        move.l  #TAB_B,%d0
        move.l  %d0,amo_hdr+8
        lea     FMT_WORK,%a0
        lea     amo_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     amo_path,%a0
        lea     MODE_W,%a1
        lea     amo_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bmi.s   8f
        lea     amo_hdr,%a0
        moveq   #16,%d0
        jsr     store_fwrite
        move.l  %d0,%d2
        lea     amo_tab,%a0
        move.l  #TAB_B,%d0
        jsr     store_fwrite
        subq.l  #1,%d0
        bne.s   7f
        subq.l  #1,%d2
        bne.s   7f
        jsr     store_fclose
        moveq   #0,%d0
        bra.s   9f
7:      jsr     store_fclose
8:      addq.l  #1,amo_cnt_ioerr
        moveq   #-1,%d0
9:      move.l  (%sp)+,%d2
        rts

amo_write_if_dirty:
        tst.l   amo_dirty
        beq.s   1f
        tst.l   amo_nowrite
        bne.s   1f
        bsr     amo_write
        tst.l   %d0
        bne.s   1f
        clr.l   amo_dirty
1:      rts

| amo_read: d1 = a bank mask -> d0 = 0 those banks read, 1 no file, 2 a file
| that is not audiomidi.work version 1 or fails its CRC (amo_tab untouched then).
amo_read:
        lea     -12(%sp),%sp
        movem.l %d2-%d3/%a2,(%sp)
        move.l  %d1,%d3
        lea     FMT_WORK,%a0
        lea     amo_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     amo_path,%a0
        lea     MODE_R,%a1
        lea     amo_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bpl.s   1f
        moveq   #1,%d0
        bra.w   9f
1:      lea     amo_hdr,%a0
        moveq   #16,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        lea     amo_hdr,%a0
        move.l  (%a0),%d0
        cmp.l   #FMAGIC,%d0
        bne.w   7f
        moveq   #1,%d0
        cmp.l   4(%a0),%d0
        bne.w   7f
        move.l  8(%a0),%d0
        cmp.l   #TAB_B,%d0
        bne.w   7f
        lea     amo_stage,%a0
        move.l  #TAB_B,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        jsr     store_fclose
        lea     amo_stage,%a0
        move.l  #TAB_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        cmp.l   amo_hdr+12,%d0
        bne.w   6f
        moveq   #0,%d2
2:      btst    %d2,%d3
        beq.s   4f
        move.l  %d2,%d0
        lsl.l   #7,%d0
        lea     amo_stage,%a0
        adda.l  %d0,%a0
        lea     amo_tab,%a1
        adda.l  %d0,%a1
        moveq   #BANK_B/4,%d1
3:      move.l  (%a0)+,(%a1)+
        subq.l  #1,%d1
        bne.s   3b
4:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne.s   2b
        moveq   #0,%d0
        bra.s   9f
7:      jsr     store_fclose
6:      addq.l  #1,amo_cnt_bad
        moveq   #2,%d0
9:      movem.l (%sp),%d2-%d3/%a2
        lea     12(%sp),%sp
        rts

| amo_load: d1 = a bank mask: those banks from audiomidi.work; OFF when it has
| none (a new project, or one saved before the file existed); OFF and never
| overwritten when it is refused.
amo_load:
        move.l  %d1,amo_mask
        bsr     amo_read
        tst.l   %d0
        beq.s   9f
        move.l  %d0,-(%sp)
        move.l  amo_mask,%d1
        bsr     amo_clear
        move.l  (%sp)+,%d0
        cmpi.l  #2,%d0
        bne.s   9f
        moveq   #1,%d0
        move.l  %d0,amo_nowrite
        moveq   #CLIENT_ID,%d0          | STORE's list: the prompt offers what to do with it
        moveq   #0,%d1
        jsr     store_refuse
9:      rts

| amo_copy: a0 = the source format, a1 = the destination format: one of the
| project's audiomidi files copied over the other -> d0 < 0 on an error.
amo_copy:
        move.l  %a1,-(%sp)
        lea     amo_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        move.l  (%sp)+,%a0
        lea     amo_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     amo_psrc
        pea     amo_path
        jsr     F_COPY
        lea     12(%sp),%sp
        rts

| ---- STORE's handlers (modules/store/store.s); each may clobber every register
amo_st_loadall_pre:
        clr.l   amo_nowrite
        clr.l   amo_dirty
        clr.l   amo_edited
        clr.l   amo_needfile
        move.l  #0xffff,%d1
        bra     amo_load

| The power-up: stock restores the current bank from CS1 (fromcs1) and reads
| the others from their files (a masked load without it). amo_tab has no CS1
| copy, so the current bank is added to that masked load's mask: every bank
| comes from audiomidi.work.
amo_st_loadmask_pre:                    | d1 = the mask
        clr.l   amo_edited
        move.l  amo_needfile,%d0
        beq.s   1f
        clr.l   amo_needfile
        subq.l  #1,%d0
        moveq   #1,%d2
        lsl.l   %d0,%d2
        or.l    %d2,%d1
1:      bra     amo_load

amo_st_fromcs1:                         | d0 = the bank stock restored from CS1
        and.l   #15,%d0
        addq.l  #1,%d0
        move.l  %d0,amo_needfile
        rts

amo_st_newproj:
        move.l  #0xffff,%d1
        bsr     amo_clear
        clr.l   amo_nowrite
        clr.l   amo_edited
        clr.l   amo_needfile
        moveq   #1,%d0
        move.l  %d0,amo_dirty
        rts

amo_st_bankw_post:
amo_st_pstore_pre:
        bra     amo_write_if_dirty

amo_st_pstore_post:                     | the project store: audiomidi.work -> audiomidi.strd
        tst.l   amo_nowrite
        bne.s   1f
        lea     FMT_WORK,%a0
        lea     FMT_STRD,%a1
        bra     amo_copy
1:      rts

amo_st_preload_post:                    | the project reload: audiomidi.strd -> audiomidi.work
        lea     FMT_STRD,%a0
        lea     FMT_WORK,%a1
        bsr     amo_copy
        tst.l   %d0
        bmi.s   1f
        clr.l   amo_nowrite
        clr.l   amo_dirty
        clr.l   amo_edited
        move.l  #0xffff,%d1
        bra     amo_load
1:      rts

| amo_close: a detour at PATTERN SETTINGS' close 0x40082ef8 (every way out of
| the window runs it: NO, FUNC + BANK, a screen change), in place of its
| `tst.l 0x460fab34` (the window), resumed at 0x40082efe. When the window is
| open and MIDI OUT or MIDI DEST was edited in it, audiomidi.work is written now: amo_tab
| has no room in CS1 (stock's whole free range is claimed), so the file is
| what a power-up reads back, for the current bank as for the others.
amo_close:
        tst.l   PSET_WIN
        beq.s   9f
        tst.l   amo_edited
        beq.s   9f
        lea     -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        clr.l   amo_edited
        bsr     amo_write_if_dirty
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea     60(%sp),%sp
9:      tst.l   PSET_WIN
        jmp     CLOSE_GO

| amo_st_answer: d0 = IGNORE / OVERWRITE / BACKUP for a refused audiomidi.work.
| OVERWRITE leaves the banks it would have filled OFF and writes the file at
| the next save; BACKUP has that write copy the file to audiomidi.bak first.
amo_st_answer:
        tst.l   %d0
        beq.s   9f
        cmpi.l  #2,%d0
        bne.s   1f
        moveq   #1,%d0
        move.l  %d0,amo_backup
1:      clr.l   amo_nowrite
        moveq   #1,%d0
        move.l  %d0,amo_dirty
9:      rts

        .data
        .balign 4
| PATTERN SETTINGS' AUDIO TRACK rows, the stock six, MIDI OUT and MIDI DEST.
amo_rows:
        AMO_STOCK_ROWS
        .long   amo_name, 0, amo_edit, amo_disp, 0, 0
        .long   amo_dname, 0, amo_dedit, amo_ddisp, 0, 0
amo_strtab:
        .long   amo_s0, amo_s1, amo_s2, amo_s3, amo_s4, amo_s5, amo_s6, amo_s7, amo_s8
        .long   amo_s9, amo_s10, amo_s11, amo_s12, amo_s13, amo_s14, amo_s15, amo_s16
amo_dstrtab:
        .long   amo_d0, amo_d1, amo_d2
amo_kick_rec:                           | DEFER's record
        .byte   21, 0
        .long   amo_kick
amo_kick_pending:
        .byte   0
amo_seen:                               | bit t: track t rendered in the current frame
        .byte   0
        .balign 4
amo_head:       .long   0               | the next slot the frame interrupt writes
amo_tail:       .long   0               | the next slot the sys task sends
amo_lastpat:    .long   0               | the playing (bank << 8 | pattern) last seen
amo_dbg:                                | second calls past the fast exit, STARTs, note-ons, notes swept, closed by a
        .fill   13, 4, 0                | pattern change, repeats, dropped, kicks, sent; sent DIN only, queued
                                        | USB only, USB only with no USB MIDI up; a machine's START, no note
        .if     AMO_NSIGS
        .balign 4
amo_sigs:                               | the remix's machines' signatures (three bytes, then 0), a 0 ends it
        AMO_SIGS
        .long   0
        .endif
amo_state:
        .fill   8, 4, 0                 | 8 tracks * 4: note+1, dest << 6 | channel, frames-left word
amo_dirty:      .long   0               | audiomidi.work is due
amo_edited:     .long   0               | MIDI OUT or MIDI DEST edited in the open window: written at its close
amo_needfile:   .long   0               | bank + 1: the power-up's CS1 bank, read from the file at the masked load
amo_nowrite:    .long   0               | audiomidi.work was refused: never overwritten
amo_backup:     .long   0               | the next write first copies it to audiomidi.bak
amo_mask:       .long   0
amo_cnt_bad:    .long   0               | audiomidi.work refused
amo_cnt_ioerr:  .long   0               | audiomidi.work not written
amo_tab:        .fill   TAB_B, 1, 0     | (bank * 16 + pattern) * 8 + track: dest << 6 | channel (0 OFF, 1..16)
amo_name:       .asciz  "MIDI OUT"
amo_dname:      .asciz  "MIDI DEST"
amo_d0:         .asciz  "BOTH"
amo_d1:         .asciz  "DIN"
amo_d2:         .asciz  "USB"
amo_s0:         .asciz  "OFF"
amo_s1:         .asciz  "1"
amo_s2:         .asciz  "2"
amo_s3:         .asciz  "3"
amo_s4:         .asciz  "4"
amo_s5:         .asciz  "5"
amo_s6:         .asciz  "6"
amo_s7:         .asciz  "7"
amo_s8:         .asciz  "8"
amo_s9:         .asciz  "9"
amo_s10:        .asciz  "10"
amo_s11:        .asciz  "11"
amo_s12:        .asciz  "12"
amo_s13:        .asciz  "13"
amo_s14:        .asciz  "14"
amo_s15:        .asciz  "15"
amo_s16:        .asciz  "16"
FMT_WORK:       .asciz  "%s/audiomidi.work"
FMT_STRD:       .asciz  "%s/audiomidi.strd"
FMT_BAK:        .asciz  "%s/audiomidi.bak"
MODE_R:         .asciz  "r"
MODE_W:         .asciz  "w"

        .section .bss
        .balign 4
amo_ring:       .space  RING_N * 4      | status, data 1, data 2, output; written before read
amo_txbuf:      .space  4
amo_stage:      .space  TAB_B           | audiomidi.work read here before it is applied
amo_ctx:        .space  4120            | STORE_CTX
amo_hdr:        .space  16
amo_path:       .space  260
amo_psrc:       .space  260
