| filler.s -- FILLER: choose, per pattern, which tracks play FILL.
|
| One DRAM unit, four parts.
|
| THE CONDITION. Stock's trig condition test 0x400a5164(track, step,
| condition, first) answers 1 = skip the trig. Its FILL case (condition 1,
| 0x400a5224) and NOT FILL case (condition 2, 0x400a523e) both read the
| global FILL byte 0x46107958 first (UP + PAGE, a latched FILL, ONEHANDFILL:
| FILL on every track) and, when it is clear, the track's own byte
| 0x46107959[t] (DOWN + PAGE: FILL from the next cycle of that track). Both
| cases start with the six-byte `tst.b 0x46107958`, replaced by a jmp here:
|     on   = track not left out by the playing pattern's mask
|            and (global or the track's own byte)
|     FILL      skip = !on
|     NOT FILL  skip = on
| then on to stock's tail 0x400a5354, which stores the answer as the track's
| PRE result and returns it. With a mask of 0 (every pattern never touched)
| this is stock's answer, bit for bit. A track left out plays as with FILL
| off: its NOT FILL trigs play, its FILL trigs do not, whatever FILL mode.
| d2 = the track (0..7 audio, 8..15 MIDI); d0, d1, a0 are free here (stock's
| case overwrites them, d3 is saved by the routine).
|
| THE MASK. flr_tab, 16 banks x 16 patterns x 2 bytes: the audio tracks'
| byte, then the MIDI tracks'; bit t set = track t is LEFT OUT of FILL. Read
| as a word, audio track t is bit t + 8 and MIDI track 8 + t is bit t: bit
| (track xor 8). The condition reads the playing pattern (0x800065bd bank,
| 0x800065be pattern, as KITS and AUDIOMIDIOUT do): with TRACK PATTERNS a
| track on its own pattern follows the global pattern's mask.
|
| THE LONG PRESS. In GRID RECORDING stock's PAGE handler 0x4004ffc4 pushes
| its PAGE-held key layer 0x400beef0 at the press (0x4004ffe2: PAGE + trig,
| PAGE + REC / PLAY / STOP) and pops it at the release (0x4004fff4); the
| page changes at the release (0x40048890) unless 0x460d1754 (NO_FLIP) was
| set while PAGE was held. Both `pea 0x400beef0` are detoured here: the
| press starts a soft timer (flr_tick, every TICK ticks) when no track key,
| FUNC or CUE is down; a release before the time is up stops it. The timer
| gives up when GRID RECORDING ends, NO_FLIP is set (PAGE was used with
| another key), PAGE is let go or any key that was not down at the press
| goes down. After LONG ticks (~1 s) it opens the window and sets NO_FLIP
| (the release keeps the page). UP or DOWN held at the press is stock's FILL:
| no timer. Stock's short press is untouched: the page
| still changes at the release.
|
| THE WINDOW. A TEMPO-class window (as MORPH's and SEQ's) with an input
| layer pushed over the others. It shows the shown pattern's mask (UI bank
| 0x100b14ce, pattern 0x100b14d0), the audio tracks, or the MIDI tracks in
| MIDI mode (0x80000012): a filled box = the track plays FILL, an empty box
| = left out. TRACK 1..8 toggles that track; YES or NO closes the window.
| An edit marks the bank edited (as stock's rows do) and the file due; the
| close writes filler.work. The long-press timer keeps running while the
| window is open and repaints it when the shown pattern or its mask change;
| a window gone without our close (another of its class took over) stops it.
| TRAPS trap-timer-callback: inside the timer's own callback the timer is
| stopped by clearing its slot's callback field, never with UNTIMER.
|
| THE FILE. flr_tab is a STORE client (id 13): filler.work beside the bank
| files, written at the window's close after an edit, at the bank write and
| at the project store when due; copied to filler.strd at a store and back
| at a reload. There is no CS1 copy (stock's free CS1 range is all claimed):
| at power-up the current bank is read from the file with the others, as
| AUDIOMIDIOUT does (fromcs1 + the masked load). filler.work: 'FILW',
| version 1, payload length 512, CRC-32 of the payload; then flr_tab. A file
| that is not that is listed by STORE and never written over (flr_nowrite);
| the banks it would have filled read 0 (every track plays FILL).

        .text
        .global flr_fill, flr_nfill, flr_press, flr_release, flr_tick
        .global flr_tab, flr_state, flr_timer, flr_count, flw_win, flr_dirty, flr_nowrite, flr_edited
        .global flr_st_loadall_pre, flr_st_loadmask_pre, flr_st_newproj, flr_st_bankw_post
        .global flr_st_pstore_pre, flr_st_pstore_post, flr_st_preload_post, flr_st_answer
        .global flr_st_fromcs1, flr_open, flw_draw, flr_err, flr_backup, flr_later, flr_job, flr_cnt_bakerr, flr_cnt_ioerr
        .extern store_path, store_fopen, store_fread, store_fwrite, store_fclose, store_crc32, store_refuse

| ---- stock
        .set    GLOBAL,     0x46107958      | byte: FILL on every track
        .set    ACTIVE,     0x46107959      | 16 bytes: FILL on track t
        .set    COND_TAIL,  0x400a5354      | stores d0 as track d2's PRE result, returns it
        .set    PLAY_BANK,  0x800065bd      | byte: the playing pattern's bank
        .set    PLAY_PTN,   0x800065be      | byte: the playing pattern
        .set    UI_BANK,    0x100b14ce      | byte: the shown bank
        .set    UI_PTN,     0x100b14d0      | byte: the shown pattern
        .set    MIDIMODE,   0x80000012      | long, nonzero: MIDI tracks shown (its first byte is 0 either way)
        .set    GRID,       0x460d1736      | long, nonzero: GRID RECORDING
        .set    NO_FLIP,    0x460d1754      | long, set: PAGE's release keeps the page
        .set    PAGE_LAYER, 0x400beef0      | stock's PAGE-held key layer
        .set    PRESS_GO,   0x4004ffe8      | jsr LPUSH (the pea displaced)
        .set    REL_GO,     0x4004fffa      | jsr LPOP (the pea displaced)
        .set    UP_HELD,    0x46c7ddb6      | long, nonzero: UP held (ONEHANDFILL's)
        .set    DOWN_HELD,  0x46c7dbee      | long, nonzero: DOWN held
        .set    ROWS,       0x46100b18      | held keys: code = row * 8 + bit
        .set    PAGE_BIT,   3               | PAGE, key 0x1b: row 3, bit 3 of ROWS' first long
        .set    TRK_BITS,   0x0000ff00      | track keys 0x10..0x17: row 2
        .set    T_MASKS,    0x00240000      | FUNC 0x2d, CUE 0x2a in ROWS' second long
        .set    TIMER,      0x40031a0c      | (period, callback) -> slot
        .set    UNTIMER,    0x40031abc      | (slot): never from inside a callback
        .set    TIMER_SLOTS,0x460d5a28      | 32 slots of 16 bytes, callback at +8
        .set    WCREATE,    0x4005829c      | (w, h, 0, 0, class, closed) -> window
        .set    WFRAME,     0x40056f4c      | (window)
        .set    WDESTROY,   0x40055db4      | (&window)
        .set    CLEAR,      0x40035624      | (surface)
        .set    FONT,       0x400ba876      | the small UI font, 6 px
        .set    TEXT,       0x40012bd8      | (font, surface, x, y, limit, str)
        .set    INVERT,     0x40012254      | (surface, x1, y1, x2, y2, mode): 1 set, 0 clear
        .set    SPRINTF,    0x40013a08
        .set    LPUSH,      0x40031494      | (layer)
        .set    LPOP,       0x4003146c      | (layer)
        .set    SCRDIRTY,   0x46c7c72c
        .set    BANKPTR,    0x46c82456      | the current bank's RAM blob
        .set    EDIT_LONG,  0x9b332         | bank + this: "written by the next bank write"
        .set    EDIT_FLAG,  0x100f8598
        .set    F_COPY,     0x40016388      | (dst path, src path, 0) -> <0 error
        .set    TOAST,      0x4005a2b8      | the firmware's message popup: (text, duration)
        .set    TOAST_TIME, 120             | 1/60 s ticks: 2 s
        .set    DEFER,      0x40000c3c      | (queue, record {byte 21, 0, long fn}): fn runs in the task
        .set    ENGQ,       0x460d17ce      | the engine queue: job 21 runs fn on the sys task
| ---- ours
        .set    TICK,       2               | the soft timer's period, ~17 ms
        .set    LONG,       58              | ~1 s of ticks (MORPH's long press)
        .set    S_IDLE,     0
        .set    S_WAIT,     1               | PAGE held, counting
        .set    S_WIN,      2               | the window is open
        .set    WINW,       116
        .set    WINH,       64
        .set    Y_TITLE,    52
        .set    Y_NUM,      40
        .set    Y_BOX,      28              | boxes y 28..36
        .set    Y_HELP1,    14
        .set    Y_HELP2,    4
        .set    X_COL,      6               | box k: x 6 + 13k .. 14 + 13k
        .set    COL_W,      13
        .set    FMAGIC,     0x46494c57      | 'FILW'
        .set    TAB_B,      512             | 16 banks x 16 patterns x 2 bytes
        .set    BANK_B,     32
        .set    CLIENT_ID,  13              | STORE's refusal registry (store/manifest.py CLIENT_IDS)

| ========================================================== the condition ====
| flr_fill: the FILL case (0x400a5224), in place of `tst.b 0x46107958`.
flr_fill:
        bsr.s   flr_on
        moveq   #1,%d1
        eor.l   %d1,%d0                 | skip = !on
        jmp     COND_TAIL

| flr_nfill: the NOT FILL case (0x400a523e), in place of `tst.b 0x46107958`.
flr_nfill:
        bsr.s   flr_on                   | skip = on
        jmp     COND_TAIL

| flr_on: d2 = the track -> d0 = 1 when FILL applies to it. Clobbers d1, a0.
flr_on:
        mvz.b   PLAY_BANK,%d0
        andi.l  #15,%d0
        lsl.l   #4,%d0
        mvz.b   PLAY_PTN,%d1
        andi.l  #15,%d1
        add.l   %d1,%d0
        add.l   %d0,%d0
        lea     flr_tab,%a0
        mvz.w   (%a0,%d0.l),%d0         | audio << 8 | MIDI, bit set = left out
        move.l  %d2,%d1
        eori.l  #8,%d1                  | audio t -> bit t + 8, MIDI 8 + t -> bit t
        btst    %d1,%d0
        bne.s   8f
        tst.b   GLOBAL
        bne.s   7f
        lea     ACTIVE,%a0
        mvz.b   (%a0,%d2.l),%d0         | the track's own FILL (0 / 1), as stock reads it
        rts
7:      moveq   #1,%d0
        rts
8:      moveq   #0,%d0
        rts

| ========================================================= the long press ====
| flr_press: 0x4004ffe2, GRID RECORDING, PAGE pressed, in place of
| `pea 0x400beef0` (then stock's jsr LPUSH at 0x4004ffe8). d3 = 1, a2 the
| handler's; d0, d1, a0, a1 free (LPUSH is a C call).
flr_press:
        tst.l   flr_state
        bne.s   9f                      | counting, or the window is open
        tst.l   UP_HELD
        bne.s   9f                      | UP + PAGE: stock's FILL
        tst.l   DOWN_HELD
        bne.s   9f                      | DOWN + PAGE: stock's FILL
        move.l  ROWS,%d1
        andi.l  #TRK_BITS,%d1
        bne.s   9f                      | TRACK + PAGE: not ours
        move.l  ROWS+4,%d1
        andi.l  #T_MASKS,%d1
        bne.s   9f                      | FUNC or CUE down
        move.l  ROWS,%d1
        moveq   #PAGE_BIT,%d0
        bclr    %d0,%d1
        move.l  %d1,flr_snap0
        move.l  ROWS+4,%d1
        move.l  %d1,flr_snap1
        clr.l   flr_count
        tst.l   flr_timer
        bpl.s   9f                      | (a timer still ours: never two)
        pea     flr_tick
        pea     TICK
        jsr     TIMER
        addq.l  #8,%sp
        move.l  %d0,flr_timer
        bmi.s   9f                      | no slot: no long press
        moveq   #S_WAIT,%d0
        move.l  %d0,flr_state
9:      pea     PAGE_LAYER
        jmp     PRESS_GO

| flr_release: 0x4004fff4, GRID RECORDING, PAGE released, in place of
| `pea 0x400beef0` (then stock's jsr LPOP at 0x4004fffa). A key handler, not
| a timer callback: UNTIMER is safe here.
flr_release:
        moveq   #S_WAIT,%d0
        cmp.l   flr_state,%d0
        bne.s   9f                      | idle, or the window stays open
        clr.l   flr_state
        move.l  flr_timer,%d0
        bmi.s   9f
        move.l  %d0,-(%sp)
        jsr     UNTIMER
        addq.l  #4,%sp
        moveq   #-1,%d0
        move.l  %d0,flr_timer
9:      pea     PAGE_LAYER
        jmp     REL_GO

| flr_tick: the soft timer's callback. A C routine: d2-d7/a2-a6 kept.
flr_tick:
        moveq   #S_WIN,%d0
        cmp.l   flr_state,%d0
        beq.w   flw_tick
        moveq   #S_WAIT,%d0
        cmp.l   flr_state,%d0
        bne.s   flr_stop                 | (idle: a stale timer)
        tst.l   GRID
        beq.s   flr_stop                 | GRID RECORDING ended
        tst.l   NO_FLIP
        bne.s   flr_stop                 | PAGE + trig, REC, PLAY or STOP
        move.l  ROWS,%d1
        btst    #PAGE_BIT,%d1
        beq.s   flr_stop                 | PAGE let go
        move.l  flr_snap0,%d0
        bset    #PAGE_BIT,%d0
        not.l   %d0
        and.l   %d0,%d1
        bne.s   flr_stop                 | a key that was not down at the press
        move.l  flr_snap1,%d0
        not.l   %d0
        and.l   ROWS+4,%d0
        bne.s   flr_stop
        addq.l  #1,flr_count
        moveq   #LONG,%d0
        cmp.l   flr_count,%d0
        bgt.s   9f
flr_long:                                | the time is up (a label for the port's --watch-pc)
        bra.w   flr_open
9:      rts

| flr_stop: the timer stopped from inside its own callback (trap-timer-callback):
| the slot's callback field cleared, the dispatcher unlinks it. Clobbers d0, a0.
flr_stop:
        clr.l   flr_state
        move.l  flr_timer,%d0
        bmi.s   9f
        lsl.l   #4,%d0
        lea     TIMER_SLOTS,%a0
        clr.l   8(%a0,%d0.l)
        moveq   #-1,%d0
        move.l  %d0,flr_timer
9:      rts

| ============================================================ the window ====
| flr_open: from flr_tick. The window, its layer, the first paint; the timer
| goes on as the window's repaint tick.
flr_open:
        moveq   #-1,%d0
        move.l  %d0,flw_last
        pea     flw_closed
        pea     5                       | TEMPO class (MORPH, SEQ): they evict each other
        clr.l   -(%sp)
        clr.l   -(%sp)
        pea     WINH
        pea     WINW
        jsr     WCREATE
        lea     24(%sp),%sp
        move.l  %d0,flw_win
        beq.w   flr_stop                 | no window: nothing
        moveq   #1,%d1
        move.l  %d1,NO_FLIP             | the release keeps the page
        move.l  %d0,-(%sp)
        jsr     WFRAME
        addq.l  #4,%sp
        pea     FLW_LAYER
        jsr     LPUSH
        addq.l  #4,%sp
        moveq   #1,%d0
        move.l  %d0,flw_pushed
        moveq   #S_WIN,%d0
        move.l  %d0,flr_state
        bra.w   flw_draw

| flw_tick: the window's repaint (from flr_tick, S_WIN).
flw_tick:
        tst.l   flw_win
        bne.s   1f
        bsr.s   flw_unlayer              | gone without our close: the layer
        bsr.w   flr_post                 | the edits written on the sys task (flr_job)
        bra.w   flr_stop                 | and the timer go too
1:      bsr.w   flw_sig
        cmp.l   flw_last,%d0
        bne.w   flw_draw
        rts

| flw_closed: WCREATE's callback, the window destroyed (by us or by another
| window of its class). d0, d1, a0, a1 only.
flw_closed:
        clr.l   flw_win
        rts

| flw_unlayer: our layer popped once. Clobbers d0, d1, a0, a1.
flw_unlayer:
        tst.l   flw_pushed
        beq.s   9f
        clr.l   flw_pushed
        pea     FLW_LAYER
        jsr     LPOP
        addq.l  #4,%sp
9:      rts

| flw_close: from a key handler (YES, NO). The window, the layer and the
| timer gone; filler.work written when the window changed a mask.
flw_close:
        tst.l   flw_win
        beq.s   1f
        pea     flw_win
        jsr     WDESTROY
        addq.l  #4,%sp
        clr.l   flw_win
1:      bsr.s   flw_unlayer
        clr.l   flr_state
        move.l  flr_timer,%d0
        bmi.s   2f
        move.l  %d0,-(%sp)
        jsr     UNTIMER                 | a key handler: safe
        addq.l  #4,%sp
        moveq   #-1,%d0
        move.l  %d0,flr_timer
2:      tst.l   flr_edited
        beq.s   9f
        clr.l   flr_edited
        lea     -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        bsr.w   flr_save
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea     60(%sp),%sp
9:      rts

| flr_post: from the timer's callback, the window gone without our close (another
| window of its class took its place). An edit made in it is written by
| flr_job, posted to the sys task (DEFER, job 21: TRAPS trap-job21), the task
| YES and NO run on: the same context as flw_close's write, outside the timer
| dispatch and the window code. Clobbers d0, d1, a0, a1.
flr_post:
        tst.l   flr_edited
        beq.s   9f
        tst.l   flr_later
        bne.s   9f                      | already posted
        moveq   #1,%d0
        move.l  %d0,flr_later
        pea     flr_job_rec
        pea     ENGQ
        jsr     DEFER
        addq.l  #8,%sp
9:      rts

| flr_job: on the sys task. A C routine: d2-d7/a2-a6 kept.
flr_job:
        clr.l   flr_later
        tst.l   flr_edited
        beq.s   9f
        clr.l   flr_edited
        lea     -44(%sp),%sp
        movem.l %d2-%d7/%a2-%a6,(%sp)
        bsr.s   flr_save
        movem.l (%sp),%d2-%d7/%a2-%a6
        lea     44(%sp),%sp
9:      rts

| flr_save: filler.work written when due; a failure shown in a message. The
| masks stay due and flr_edited is set again: the next close of the window, a
| bank write or a project store tries again.
| From the sys task only. Clobbers every register but a6/a7.
flr_save:
        bsr.w   flr_write_if_dirty
        tst.l   %d0
        bpl.s   9f
        lea     T_ESAVE,%a0
        cmpi.l  #-2,%d0
        bne.s   1f
        lea     T_EBAK,%a0
1:      moveq   #1,%d0
        move.l  %d0,flr_edited           | the next close tries again
        pea     TOAST_TIME
        move.l  %a0,-(%sp)
        jsr     TOAST
        addq.l  #8,%sp
9:      rts

| ---- the window's keys: handler(keycode @4, event @8), event 1 = press
flw_yes:
        moveq   #1,%d0
        cmp.l   8(%sp),%d0
        beq.w   flw_close
        rts

| flw_trk: TRACK 1..8 toggles that track of the shown pattern (MIDI 1..8 in
| MIDI mode). d0, d1, a0, a1 only.
flw_trk:
        moveq   #1,%d0
        cmp.l   8(%sp),%d0
        bne.s   9f
        move.l  4(%sp),%d1
        subi.l  #0x10,%d1
        moveq   #7,%d0
        cmp.l   %d0,%d1
        bhi.s   9f                      | (not a track key)
        bsr.s   flw_slot                 | a0 = the shown pattern's audio byte
        tst.l   MIDIMODE
        beq.s   1f
        addq.l  #1,%a0                  | the MIDI byte
1:      mvz.b   (%a0),%d0
        bchg    %d1,%d0
        move.b  %d0,(%a0)
        moveq   #1,%d0
        move.l  %d0,flr_dirty
        move.l  %d0,flr_edited           | written at the window's close
        move.l  BANKPTR,%d1
        beq.s   2f
        movea.l %d1,%a0
        move.l  #EDIT_LONG,%d1
        move.l  %d0,(%a0,%d1.l)         | the bank edited, as stock's rows mark it
2:      move.l  %d0,EDIT_FLAG
        bra.w   flw_draw
9:      rts

| flw_slot -> a0 = the shown pattern's two bytes in flr_tab. Clobbers d0.
flw_slot:
        mvz.b   UI_BANK,%d0
        andi.l  #15,%d0
        lsl.l   #4,%d0
        move.l  %d0,-(%sp)
        mvz.b   UI_PTN,%d0
        andi.l  #15,%d0
        add.l   (%sp)+,%d0
        add.l   %d0,%d0
        lea     flr_tab,%a0
        adda.l  %d0,%a0
        rts

| flw_sig -> d0 = what a paint shows: MIDI mode << 31 | slot << 16 | mask word.
| Clobbers d1, a0, a1.
flw_sig:
        bsr.s   flw_slot
        move.l  %a0,%d1
        lea     flr_tab,%a0
        sub.l   %a0,%d1                 | slot * 2
        movea.l %d1,%a0
        lea     flr_tab,%a1
        mvz.w   (%a1,%a0.l),%d0
        swap    %d1
        clr.w   %d1
        or.l    %d1,%d0
        tst.l   MIDIMODE
        beq.s   1f
        bset    #31,%d0
1:      tst.l   flr_err
        beq.s   2f
        bset    #30,%d0
2:      rts

| ---- the paint
| FILL  A01            AUDIO       (the shown pattern; AUDIO or MIDI)
|   1   2   3   4   5   6   7   8
|  [#] [ ] [ ] [ ] [#] [ ] [ ] [ ]  (filled: plays FILL; empty: left out)
| TRACK: IN / OUT
| YES / NO: CLOSE
flw_draw:
        tst.l   flw_win
        beq.w   flw_d99
        lea     -44(%sp),%sp
        movem.l %d2-%d7/%a2-%a6,(%sp)
        bsr.w   flw_sig
        move.l  %d0,flw_last
        move.l  flw_win,%a2
        lea     36(%a2),%a5             | the window's surface
        move.l  %a5,-(%sp)
        jsr     CLEAR
        addq.l  #4,%sp
        moveq   #4,%d0
        moveq   #Y_TITLE,%d1
        lea     T_TITLE,%a0
        bsr.w   flw_text
        mvz.b   UI_PTN,%d0              | "A01": the shown bank and pattern
        andi.l  #15,%d0
        addq.l  #1,%d0
        move.l  %d0,-(%sp)
        mvz.b   UI_BANK,%d0
        andi.l  #15,%d0
        addi.l  #0x41,%d0
        move.l  %d0,-(%sp)
        pea     F_PTN
        pea     flw_buf
        jsr     SPRINTF
        lea     16(%sp),%sp
        moveq   #34,%d0
        moveq   #Y_TITLE,%d1
        lea     flw_buf,%a0
        bsr.w   flw_text
        lea     T_AUDIO,%a0
        tst.l   MIDIMODE
        beq.s   1f
        lea     T_MIDI,%a0
1:      tst.l   flr_err
        beq.s   5f
        lea     T_NSAVED,%a0            | the last write of filler.work failed
5:      moveq   #66,%d0
        moveq   #Y_TITLE,%d1
        bsr.w   flw_text
        bsr.w   flw_slot
        mvz.b   (%a0),%d6               | d6 = the shown byte (bit k = track k left out)
        tst.l   MIDIMODE
        beq.s   2f
        mvz.b   1(%a0),%d6
2:      moveq   #0,%d7                  | k
3:      move.l  %d7,%d2                 | d2 = x of column k
        mulu.w  #COL_W,%d2
        addq.l  #X_COL,%d2
        move.l  %d2,%d0                 | the number, over the box
        addq.l  #3,%d0
        moveq   #Y_NUM,%d1
        lea     T_NUMS,%a0
        adda.l  %d7,%a0
        adda.l  %d7,%a0
        bsr.w   flw_text
        move.l  %d2,%d0                 | the box, set
        moveq   #Y_BOX,%d1
        move.l  %d2,%d3
        addq.l  #8,%d3
        moveq   #Y_BOX+8,%d4
        moveq   #1,%d5
        bsr.w   flw_box
        btst    %d7,%d6
        beq.s   4f                      | plays FILL: filled
        move.l  %d2,%d0                 | left out: its inside cleared
        addq.l  #1,%d0
        moveq   #Y_BOX+1,%d1
        move.l  %d2,%d3
        addq.l  #7,%d3
        moveq   #Y_BOX+7,%d4
        moveq   #0,%d5
        bsr.w   flw_box
4:      addq.l  #1,%d7
        moveq   #8,%d0
        cmp.l   %d0,%d7
        bne.s   3b
        moveq   #4,%d0
        moveq   #Y_HELP1,%d1
        lea     T_HELP1,%a0
        bsr.s   flw_text
        moveq   #4,%d0
        moveq   #Y_HELP2,%d1
        lea     T_HELP2,%a0
        bsr.s   flw_text
        moveq   #1,%d0
        move.l  %d0,SCRDIRTY
        movem.l (%sp),%d2-%d7/%a2-%a6
        lea     44(%sp),%sp
flw_d99: rts

| flw_text -- d0 = x, d1 = y, a0 = str; a5 = surface. Clobbers d0, d1, a0, a1.
flw_text:
        move.l  %a0,-(%sp)
        pea     -1
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %a5,-(%sp)
        pea     FONT
        jsr     TEXT
        lea     24(%sp),%sp
        rts

| flw_box -- INVERT(a5, d0, d1, d3, d4, d5): 1 set, 0 clear. Clobbers d0, d1, a0, a1.
flw_box:
        move.l  %d5,-(%sp)
        move.l  %d4,-(%sp)
        move.l  %d3,-(%sp)
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %a5,-(%sp)
        jsr     INVERT
        lea     24(%sp),%sp
        rts

| ============================================================ filler.work ====
| flr_clear: d1 = a bank mask -> those banks' 32 bytes 0. Clobbers d0, d2, a0.
flr_clear:
        moveq   #0,%d2
1:      btst    %d2,%d1
        beq.s   3f
        move.l  %d2,%d0
        lsl.l   #5,%d0
        lea     flr_tab,%a0
        adda.l  %d0,%a0
        moveq   #BANK_B/4,%d0
2:      clr.l   (%a0)+
        subq.l  #1,%d0
        bne.s   2b
3:      addq.l  #1,%d2
        cmpi.l  #16,%d2
        bne.s   1b
        rts

| flr_write -> d0 = 0 when filler.work holds flr_tab.
flr_write:
        move.l  %d2,-(%sp)
        tst.l   flr_backup
        beq.s   1f
        lea     FMT_WORK,%a0
        lea     flr_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     FMT_BAK,%a0
        lea     flr_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     flr_psrc
        pea     flr_path
        jsr     F_COPY
        lea     12(%sp),%sp
        tst.l   %d0
        bmi.w   6f                      | no filler.bak: filler.work is not written over
        clr.l   flr_backup              | the refused file is kept as filler.bak
1:      lea     flr_tab,%a0
        move.l  #TAB_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        move.l  %d0,flr_hdr+12
        move.l  #FMAGIC,%d0
        move.l  %d0,flr_hdr
        moveq   #1,%d0
        move.l  %d0,flr_hdr+4
        move.l  #TAB_B,%d0
        move.l  %d0,flr_hdr+8
        lea     FMT_WORK,%a0
        lea     flr_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     flr_path,%a0
        lea     MODE_W,%a1
        lea     flr_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bmi.s   8f
        lea     flr_hdr,%a0
        moveq   #16,%d0
        jsr     store_fwrite
        move.l  %d0,%d2
        lea     flr_tab,%a0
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
8:      addq.l  #1,flr_cnt_ioerr
        moveq   #-1,%d0
        bra.s   5f
6:      addq.l  #1,flr_cnt_bakerr       | the backup request stays pending: the next write tries it again
        moveq   #-2,%d0
5:      move.l  %d0,flr_err             | the window's title and the next close's message report it
        move.l  (%sp)+,%d2
        rts
9:      clr.l   flr_err
        move.l  (%sp)+,%d2
        rts

| flr_write_if_dirty -> d0 = 0 when nothing is due or filler.work now holds
| flr_tab, < 0 when the write (or the backup before it) failed: flr_dirty stays.
| A refused file (flr_nowrite) is never written: d0 = 0, flr_dirty stays.
flr_write_if_dirty:
        tst.l   flr_dirty
        beq.s   1f
        tst.l   flr_nowrite
        bne.s   1f
        bsr     flr_write
        tst.l   %d0
        bne.s   9f
        clr.l   flr_dirty
1:      moveq   #0,%d0
9:      rts

| flr_read: d1 = a bank mask -> d0 = 0 those banks read, 1 no file, 2 a file
| that is not filler.work version 1 or fails its CRC (flr_tab untouched then).
flr_read:
        lea     -12(%sp),%sp
        movem.l %d2-%d3/%a2,(%sp)
        move.l  %d1,%d3
        lea     FMT_WORK,%a0
        lea     flr_path,%a1
        moveq   #0,%d0
        jsr     store_path
        lea     flr_path,%a0
        lea     MODE_R,%a1
        lea     flr_ctx,%a2
        jsr     store_fopen
        tst.l   %d0
        bpl.s   1f
        moveq   #1,%d0
        bra.w   9f
1:      lea     flr_hdr,%a0
        moveq   #16,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        lea     flr_hdr,%a0
        move.l  (%a0),%d0
        cmp.l   #FMAGIC,%d0
        bne.w   7f
        moveq   #1,%d0
        cmp.l   4(%a0),%d0
        bne.w   7f
        move.l  8(%a0),%d0
        cmp.l   #TAB_B,%d0
        bne.w   7f
        lea     flr_stage,%a0
        move.l  #TAB_B,%d0
        jsr     store_fread
        subq.l  #1,%d0
        bne.w   7f
        jsr     store_fclose
        lea     flr_stage,%a0
        move.l  #TAB_B,%d0
        moveq   #0,%d1
        jsr     store_crc32
        cmp.l   flr_hdr+12,%d0
        bne.w   6f
        moveq   #0,%d2
2:      btst    %d2,%d3
        beq.s   4f
        move.l  %d2,%d0
        lsl.l   #5,%d0
        lea     flr_stage,%a0
        adda.l  %d0,%a0
        lea     flr_tab,%a1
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
6:      addq.l  #1,flr_cnt_bad
        moveq   #2,%d0
9:      movem.l (%sp),%d2-%d3/%a2
        lea     12(%sp),%sp
        rts

| flr_load: d1 = a bank mask: those banks from filler.work; 0 (every track
| plays FILL) when it has none; 0 and never overwritten when it is refused.
flr_load:
        move.l  %d1,flr_mask
        bsr     flr_read
        tst.l   %d0
        beq.s   9f
        move.l  %d0,-(%sp)
        move.l  flr_mask,%d1
        bsr     flr_clear
        move.l  (%sp)+,%d0
        cmpi.l  #2,%d0
        bne.s   9f
        moveq   #1,%d0
        move.l  %d0,flr_nowrite
        moveq   #CLIENT_ID,%d0          | STORE's list: the prompt offers what to do with it
        moveq   #0,%d1
        jsr     store_refuse
9:      rts

| flr_copy: a0 = the source format, a1 = the destination format -> d0 < 0 on an error.
flr_copy:
        move.l  %a1,-(%sp)
        lea     flr_psrc,%a1
        moveq   #0,%d0
        jsr     store_path
        move.l  (%sp)+,%a0
        lea     flr_path,%a1
        moveq   #0,%d0
        jsr     store_path
        clr.l   -(%sp)
        pea     flr_psrc
        pea     flr_path
        jsr     F_COPY
        lea     12(%sp),%sp
        rts

| ---- STORE's handlers (modules/store/store.s); each may clobber every register
flr_st_loadall_pre:
        clr.l   flr_nowrite
        clr.l   flr_backup
        clr.l   flr_err
        clr.l   flr_dirty
        clr.l   flr_edited
        clr.l   flr_needfile
        move.l  #0xffff,%d1
        bra     flr_load

| The power-up: stock restores the current bank from CS1 (fromcs1) and reads
| the others from their files (a masked load without it). flr_tab has no CS1
| copy, so the current bank is added to that load's mask (as AUDIOMIDIOUT).
flr_st_loadmask_pre:                     | d1 = the mask
        clr.l   flr_edited
        move.l  flr_needfile,%d0
        beq.s   1f
        clr.l   flr_needfile
        subq.l  #1,%d0
        moveq   #1,%d2
        lsl.l   %d0,%d2
        or.l    %d2,%d1
1:      bra     flr_load

flr_st_fromcs1:                          | d0 = the bank stock restored from CS1
        and.l   #15,%d0
        addq.l  #1,%d0
        move.l  %d0,flr_needfile
        rts

flr_st_newproj:
        move.l  #0xffff,%d1
        bsr     flr_clear
        clr.l   flr_nowrite
        clr.l   flr_backup
        clr.l   flr_err
        clr.l   flr_edited
        clr.l   flr_needfile
        moveq   #1,%d0
        move.l  %d0,flr_dirty
        rts

flr_st_bankw_post:
        bra     flr_write_if_dirty

flr_st_pstore_pre:
        bsr     flr_write_if_dirty
        move.l  %d0,flr_pfail            | <0: this store's write failed
        rts

flr_st_pstore_post:                      | the project store: filler.work -> filler.strd
        tst.l   flr_nowrite
        bne.s   1f
        tst.l   flr_pfail
        bmi.s   1f                      | pstore_pre's write failed: filler.work is stale, filler.strd kept
        lea     FMT_WORK,%a0
        lea     FMT_STRD,%a1
        bra     flr_copy
1:      rts

flr_st_preload_post:                     | the project reload: filler.strd -> filler.work
        lea     FMT_STRD,%a0
        lea     FMT_WORK,%a1
        bsr     flr_copy
        tst.l   %d0
        bmi.s   1f
        clr.l   flr_nowrite
        clr.l   flr_backup
        clr.l   flr_err
        clr.l   flr_dirty
        clr.l   flr_edited
        move.l  #0xffff,%d1
        bra     flr_load
1:      rts

| flr_st_answer: d0 = IGNORE / OVERWRITE / BACKUP for a refused filler.work.
flr_st_answer:
        tst.l   %d0
        beq.s   9f
        cmpi.l  #2,%d0
        bne.s   1f
        moveq   #1,%d0
        move.l  %d0,flr_backup
1:      clr.l   flr_nowrite
        moveq   #1,%d0
        move.l  %d0,flr_dirty
9:      rts

        .data
        .balign 4
flr_job_rec:                            | DEFER's record
        .byte   21, 0
        .long   flr_job
        .balign 4
| ---- the window's layer (pushed while it is open): {next, keys, encoders, +12, +16, -1, -1}
FLW_LAYER:
        .long   0, FLW_KEYS, FLW_ENCS, 0, 0, -1, -1
        .macro  KEYREC code, press, release
        .byte   \code, 0
        .long   \press, \release
        .space  16
        .endm
FLW_KEYS:
        KEYREC  0x31, flw_yes, 0         | YES: close
        KEYREC  0x32, flw_yes, 0         | NO:  close
        KEYREC  0x10, flw_trk, 0         | TRACK 1..8: in / out
        KEYREC  0x11, flw_trk, 0
        KEYREC  0x12, flw_trk, 0
        KEYREC  0x13, flw_trk, 0
        KEYREC  0x14, flw_trk, 0
        KEYREC  0x15, flw_trk, 0
        KEYREC  0x16, flw_trk, 0
        KEYREC  0x17, flw_trk, 0
        .byte   0xff, 0
        .space  24
FLW_ENCS:
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .balign 4
flr_state:       .long   0               | S_IDLE, S_WAIT, S_WIN
flr_timer:       .long   -1              | our soft timer's slot, or -1
flr_count:       .long   0
flr_snap0:       .long   0               | ROWS at the press, PAGE cleared
flr_snap1:       .long   0
flw_win:         .long   0
flw_pushed:      .long   0
flw_last:        .long   -1              | flw_sig of the last paint
flr_dirty:       .long   0               | filler.work is due
flr_edited:      .long   0               | a mask changed in the open window: written at its close
flr_needfile:    .long   0               | bank + 1: the power-up's CS1 bank, read from the file
flr_nowrite:     .long   0               | filler.work was refused: never overwritten
flr_backup:      .long   0               | the next write first copies it to filler.bak
flr_pfail:       .long   0               | the project store's write: <0 failed
flr_err:         .long   0               | the last write: 0 written, -1 not written, -2 no filler.bak
flr_later:       .long   0               | flr_job posted, not yet run
flr_cnt_bakerr:  .long   0               | filler.bak not made: filler.work left alone
flr_mask:        .long   0
flr_cnt_bad:     .long   0               | filler.work refused
flr_cnt_ioerr:   .long   0               | filler.work not written
flr_tab:         .fill   TAB_B, 1, 0     | (bank * 16 + pattern) * 2: audio, MIDI; bit t = left out
T_TITLE:        .asciz  "FILL"
T_AUDIO:        .asciz  "AUDIO"
T_MIDI:         .asciz  "MIDI"
T_NSAVED:       .asciz  "NOT SAVED"
T_ESAVE:        .asciz  "FILLER NOT SAVED"
T_EBAK:         .asciz  "FILLER: NO BACKUP"
T_HELP1:        .asciz  "TRACK: IN / OUT"
T_HELP2:        .asciz  "YES / NO: CLOSE"
T_NUMS:         .asciz  "1"
                .asciz  "2"
                .asciz  "3"
                .asciz  "4"
                .asciz  "5"
                .asciz  "6"
                .asciz  "7"
                .asciz  "8"
F_PTN:          .asciz  "%c%02d"
FMT_WORK:       .asciz  "%s/filler.work"
FMT_STRD:       .asciz  "%s/filler.strd"
FMT_BAK:        .asciz  "%s/filler.bak"
MODE_R:         .asciz  "r"
MODE_W:         .asciz  "w"

        .section .bss
        .balign 4
flw_buf:         .space  16
flr_stage:       .space  TAB_B           | filler.work read here before it is applied
flr_ctx:         .space  4120            | STORE_CTX
flr_hdr:         .space  16
flr_path:        .space  260
flr_psrc:        .space  260
