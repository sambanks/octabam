| HOOKS -- the bridged stock sites (modules/hooks/manifest.py says why each).
| remix.inc sets hk_<bridge> to 1 for each bridge this remix needs and fills
| its macro; a bridge that is off emits nothing.
        .text
        .include "remix.inc"

| every machine signature in the remix (Part' + 0x3c + 30 * track: two capital letters, version 1), one
| long each: the three bytes, then 0. HOOKS' machines, then MACHINES' clients. VARISPEED reads them
| (weak symbols) so VARI engages on a track signed by a machine the remix lacks, which plays as FLEX.
        .balign 4
        .global mc_all_count, mc_all_sigs
mc_all_count:
        .long   HK_ALL_N
mc_all_sigs:
        hk_all_sigs
        .long   0

        .if     hk_scope_tuner
| SCOPE and TUNER keep separate state and implementation. This bridge is
| selected only when both are present. SCOPE owns these sites by itself.
        .set    KROWS, 0x46100b18
        .set    KDOWN, 0x20
        .global hk_scope_tuner_tempo
hk_scope_tuner_tempo:
.if     hk_tuner_scope
        moveq   #0,%d0
        move.b  KROWS+(KDOWN>>3),%d0
        btst    #(KDOWN&7),%d0
        beq.s   1f
        jmp     sc_tempo_down
1:      jmp     tu_tempo
.else
        jmp     sc_tempo
.endif

        .global hk_scope_tuner_frame
hk_scope_tuner_frame:
.if     hk_tuner_scope
        lea     -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        jsr     sc_frame_body
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea     60(%sp),%sp
        jmp     tu_frame
.else
        jmp     sc_frame
.endif

        .global hk_scope_tuner_tick
hk_scope_tuner_tick:
.if     hk_tuner_scope
        lea     -60(%sp),%sp
        movem.l %d0-%d7/%a0-%a6,(%sp)
        jsr     sc_tick_body
        movem.l (%sp),%d0-%d7/%a0-%a6
        lea     60(%sp),%sp
        jmp     tu_tick
.else
        jmp     sc_tick
.endif
        .endif

        .if     hk_status_icon
| renderer 0x4004bee2: `jsr hk_status_icon` replaces `lea 0x400c0cb8,%a0`.
| Each participant is called as its own detour would be: d3 the track, a4
| the state; each may rewrite a4 and ends with the lea redone, so a0 is the
| cache on return. d0, d1 and a1 are reloaded by the renderer before use.
        .global hk_status_icon
hk_status_icon:
        hk_status_icon_chain
        rts
        .endif

        .if     hk_track_key
| the [TRACK]-held layer's records: code, 0, press, release, 16 zero bytes
| (stock's layout, 0x1a bytes; repeat 0), then stock's 0xff terminator.
        .macro  HKREC code, press, release
        .byte   \code, 0
        .long   \press, \release
        .space  16
        .endm
        .balign 2
        .global hk_track_keys
hk_track_keys:
        hk_track_key_records
        .byte   0xff, 0
        .space  24
        .endif

        .if     hk_frame_tail
| frame interrupt epilogue 0x4000d9a6, jmp'd to on every exit path: each
| participant (built with HK_FRAME_TAIL: it returns), then the epilogue.
| d0-a6 are saved at (sp) by the prologue, so every register is free.
        .global hk_frame_tail
hk_frame_tail:
        hk_frame_tail_chain
        movem.l (%sp),%d0-%d7/%a0-%a6   | the stock epilogue, once
        lea     252(%sp),%sp
        .global hk_frame_tail_rte       | (a label only: verify_hooks stops here)
hk_frame_tail_rte:
        rte
        .endif

        .if     hk_frame_entry
| frame interrupt entry 0x4000aad0: the stock prologue once, then each
| participant (built with HK_FRAME_ENTRY: entered after its replay, it
| returns), then the interrupt's body.
        .global hk_frame_entry
hk_frame_entry:
        lea     -252(%sp),%sp           | the stock prologue, once
        movem.l %d0-%d7/%a0-%a6,(%sp)
        hk_frame_entry_chain
        jmp     (0x4000aad8).l
        .endif

        .if     hk_boot
| 0x40000512: `jsr hk_boot` replaces `jsr 0x4000f938`. Each participant but
| the last is called (built with HK_BOOT: it returns); the last tail-jumps
| to 0x4000f938, which returns to the boot.
        .global hk_boot
hk_boot:
        hk_boot_chain
        .endif

        .if     hk_chromatic
| CHROMATIC, BLACKPYRAMIDS_303 beside SCALE QUANTIZER. Each stub is entered
| as the participants' own detours were: same registers, same stack (the
| octave keys' handler reads the key at 8(%sp)).
| .hk_is_bp: Z clear when the UI track (0x100b14cc) is a BLACKPYRAMIDS track
| (its ot_track_is, C ABI). Keeps every register; movem, lea and rts keep CCR.
.hk_is_bp:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        moveq   #0,%d0
        move.b  0x100b14cc,%d0
        move.l  %d0,-(%sp)
        jsr     ot_track_is
        addq.l  #4,%sp
        tst.l   %d0
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        rts
| .hk_sanitize: ot_chrom_sanitize (an octave above 1 on another track -> 0;
| nothing on a BLACKPYRAMIDS track). Keeps every register.
.hk_sanitize:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        jsr     ot_chrom_sanitize
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        rts

        .global hk_octkey, hk_keyidx, hk_octdraw
| 0x40045918, FUNC + LEFT/RIGHT: both handlers go on at 0x40045920.
hk_octkey:
        bsr.w   .hk_is_bp
        beq.s   1f
        jmp     ot_oct_hook
1:      bsr.w   .hk_sanitize
        jmp     qz_octkey
| 0x40050254, the key's index: both go on at 0x4005025c (8 bytes replayed).
hk_keyidx:
        bsr.w   .hk_sanitize
        jmp     qz_keyidx
| 0x40044968, the keyboard picture: a BLACKPYRAMIDS track the full image
| (its own branch, d1 = 1); another track SCALE QUANTIZER's, which goes on
| at stock's bne 0x40044970.
hk_octdraw:
        bsr.w   .hk_is_bp
        beq.s   1f
        moveq   #1,%d1
        jmp     (0x40044988).l
1:      jmp     qz_octdraw
        .endif

        .if     hk_machine_rows
| the track's machine list, 5 + N rows (each machine module's, 5 .. 4 + N,
| machine_rows) in six on screen. The list at 0x460e7386: +0 the top row, +8 the cursor, +16 the
| count. The drawer's loop (0x4007864c..0x400787b2) keeps d2 the screen row,
| a2 its y, d3 the name formatter, d4 the surface, d7 the text drawer; stock
| draws and boxes row d2, which is right only while the list never scrolls.
| Its cursor bar already draws at cursor - top. d0, d1, a0, a1 are scratch
| at both sites (reloaded by the code each returns to).
        .set    MC_LIST, 0x460e7386
        .global hk_mc_name, hk_mc_box
| 0x40078678, the loop's head (`moveq #4,%d0 ; cmp.l %d2,%d0 ; blt.s`):
| row top + d2's name, as stock's call does, then on at 0x400786a2.
hk_mc_name:
        move.l  (MC_LIST).l,%d0
        add.l   %d2,%d0
        cmp.l   (MC_LIST+16).l,%d0
        bge.s   1f
        move.l  %d0,-(%sp)
        movea.l %d3,%a0
        jsr     (%a0)
        move.l  %d0,-(%sp)
        moveq   #-1,%d1
        move.l  %d1,-(%sp)
        pea     1(%a2)
        pea     0x5.w
        move.l  %d4,-(%sp)
        pea     (0x400ba876).l
        movea.l %d7,%a1
        jsr     (%a1)
        lea     28(%sp),%sp
1:      jmp     (0x400786a2).l
| 0x400786c8, a0 the UI track's machine byte: the box on screen row d2 when
| that track's row (the head machine's type routine, which asks the others
| down the chain: 5 .. 4 + N for a signed track) is top + d2.
hk_mc_box:
        mvs.b   (%a0),%d0
        hk_mc_type
        move.l  (MC_LIST).l,%d1
        add.l   %d2,%d1
        cmp.l   %d1,%d0
        bne.s   1f
        cmp.l   (MC_LIST+16).l,%d1
        bge.s   1f
        jmp     (0x400786d4).l
1:      jmp     (0x400786fc).l
        .endif

        .if     hk_admit_part
| the machines' admit check (modules/hooks admit_part): on whenever a machine
| with an admit routine is present (OCTA303, WAVE CF, SAWWW, CX OSC), alone
| too. paste_guard asks it at each store; mc_admit_part (a0 = a whole Part')
| and mc_admit_track (a0 = a Part', d0 = a track, a1 = its signature's place)
| let a module ask it of a Part it has built, such as CLYPS's scratch copy of
| a Part with its loads applied: mc_admit_track for each track a load writes.
        .set    PG_MACH, 0x22            | Part' + track: the machine byte (FLEX 1)
        .set    PG_SIG, 0x3c             | Part' + 30 * track: the signature's place
        .set    PG_FLEX, 1
        .global mc_admit_part, mc_admit_track

| .hk_pg_admit: a0 = Part', d0 = a track, a1 = a signature's place -> d0 = 0
| when every machine admits it, else the first refusal's message; tst.l done.
| Keeps every other register. Exported as mc_admit_track: the question a
| machine list or a track paste asks, the track beside the other seven.
mc_admit_track:
.hk_pg_admit:
        lea     -12(%sp),%sp
        movem.l %d2/%a2-%a3,(%sp)
        move.l  %d0,%d2
        lea     .hk_pg_tab(%pc),%a2
1:      move.l  (%a2)+,%d0
        beq.s   2f                       | every machine asked: admitted
        movea.l %d0,%a3
        move.l  %d2,%d0
        jsr     (%a3)
        beq.s   1b
2:      movem.l (%sp),%d2/%a2-%a3
        lea     12(%sp),%sp
        tst.l   %d0
        rts
| .hk_pg_part: a0 = a whole Part (Part') -> d0 = 0 when every machine admits
| each of its signed FLEX tracks beside the other seven, else the message.
| Keeps every other register. Exported as mc_admit_part.
mc_admit_part:
.hk_pg_part:
        lea     -12(%sp),%sp
        movem.l %d1-%d2/%a1,(%sp)
        moveq   #0,%d2
3:      moveq   #0,%d0
        move.b  PG_MACH(%a0,%d2.l),%d0
        moveq   #PG_FLEX,%d1
        cmp.l   %d1,%d0
        bne.s   4f                       | another machine: no signature
        moveq   #30,%d1
        muls.l  %d2,%d1
        lea     PG_SIG(%a0,%d1.l),%a1
        move.l  %d2,%d0
        bsr.w   .hk_pg_admit
        bne.s   5f
4:      addq.l  #1,%d2
        moveq   #8,%d0
        cmp.l   %d0,%d2
        bne.s   3b
        moveq   #0,%d0
5:      movem.l (%sp),%d1-%d2/%a1
        lea     12(%sp),%sp
        tst.l   %d0
        rts
        .endif

        .if     hk_paste_guard
| copy / paste and undo (modules/hooks paste_guard). Each guard is entered at
| its store's start as CX OSC's own guards were (modules/cxosc machine.s) and
| replays the displaced code. A store that would put a signed FLEX track into
| a Part past a machine's limit (its admit routine says so: a0 = Part', d0 =
| the track, a1 = the signature's place -> d0 = 0 or the message) is refused:
| nothing stored, the message shown, stock's own "nothing stored" exit.
        .set    PG_BANK, 0x46c82456      | the bank blob's pointer
        .set    PG_PART_OFF, 0x8ed80     | a Part' in the blob: + part * 6322
        .set    PG_PART_SIZE, 6322
        .set    PG_CLIP, 0x460c8122      | stock's clipboard: what COPY took
        .set    PG_UNDO, 0x460bf218      | stock's undo buffer: what a paste replaced
        .set    PG_TS_MACH, 2334         | a whole track's clip: the machine byte ...
        .set    PG_TS_SIG, 2353          | ... and the signature's place
        .set    PG_PATTERN, 36568        | a pattern in the blob ...
        .set    PG_PAT_PART, 36439       | ... and its Part (a signed byte)
        .set    PG_NOTIFY, 0x4005a2b8    | the popup (message, time)
        .set    PG_SRAM, 0x100a4ece      | the battery copy of Part 0's Part' (+ part * 6322)
        .set    PG_FLEX_DEFS, 0x400d320c | stock FLEX's twelve knob defaults: PLAYBACK, then SETUP
        .set    PG_SETUP_GAP, 0x1b0      | a PLAYBACK column's SETUP bytes this far on
        .global hk_pg_page, hk_pg_track_paste, hk_pg_track_undo, hk_pg_part_paste, hk_pg_part_undo

| .hk_pg_toast: d0 = a message -> shown (d0, d1, a0, a1 changed, as by any stock call)
.hk_pg_toast:
        pea     (48).w
        move.l  %d0,-(%sp)
        jsr     (PG_NOTIFY).l
        addq.l  #8,%sp
        rts

| 0x400263cc: the SRC page's copy into the clipboard, or into the undo buffer before a paste (a2; d4 =
| the Part * 6322, d3 = the track; d0, d1, a0 and a1 free), after its twelve values, its machine (19)
| and its slot (18): displaced `move.l #36568,%d0; moveq #26,%d1` (the buffer's kind: an SRC page). A
| FLEX track's three signature bytes go to bytes 12..14, which the page's store does not read (zeros
| for another machine), so the page carries its machine as a stock machine's page does.
        .global hk_pg_copy
hk_pg_copy:
        moveq   #0,%d0
        move.b  19(%a2),%d0
        moveq   #PG_FLEX,%d1
        cmp.l   %d1,%d0
        bne.s   1f                       | another machine: no signature
        movea.l (PG_BANK).l,%a0
        adda.l  %d4,%a0
        moveq   #30,%d1
        muls.l  %d3,%d1
        adda.l  %d1,%a0
        adda.l  #PG_PART_OFF+PG_SIG,%a0  | the track's signature's place
        move.b  (%a0)+,12(%a2)
        move.b  (%a0)+,13(%a2)
        move.b  (%a0),14(%a2)
        bra.s   2f
1:      clr.b   12(%a2)
        clr.b   13(%a2)
        clr.b   14(%a2)
2:      move.l  #36568,%d0               | displaced
        moveq   #26,%d1                  | displaced
        jmp     (0x400263d4).l

| 0x40027e98: the SRC page's store (d4 = the Part, d5 = the track, a2 = the clipboard, or the undo
| buffer for an undo): displaced `move.b 19(%a2),%d3; mvs.b %d3,%d6; move.b 18(%a2),%d7` (the machine
| and its slot). A page that would change the track to or from a machine of .hk_pg_sw (the FLEX page
| of one, by the signature hk_pg_copy kept, onto another machine's track; another page onto one's
| track) makes that change as the machine list does, before the store writes the page's values over
| it: every machine's admit routine is asked first for the machine the page brings, and a refusal
| stores nothing, shows the message and takes the store's "nothing stored" exit (an undo's refusal
| also marks hk_pg_refused for the key's own guard, hk_pg_undo_key). The change is MACHINES'
| (mc_page_change: the knobs each machine keeps, a change hook's switch) beside it, else the signature
| alone (.hk_pg_sign). Neither gives the track the new-track AMP and LFO: stock's page paste leaves
| them alone, so the undo, which restores only the page, restores the track. A FLEX page that changes
| no such machine asks the admit routines for the track's own signature's place, as before (CX OSC,
| whose paste is no machine change). Keeps every register when it stores.
hk_pg_page:
        move.b  19(%a2),%d3              | displaced: the machine pasted
        mvs.b   %d3,%d6                  | displaced
        move.b  18(%a2),%d7              | displaced: its slot
        lea     -24(%sp),%sp
        movem.l %d0-%d2/%a0-%a1/%a3,(%sp)
        move.l  %d4,%d0
        move.l  #PG_PART_SIZE,%d1
        muls.l  %d1,%d0
        movea.l (PG_BANK).l,%a0
        adda.l  %d0,%a0
        adda.l  #PG_PART_OFF,%a0         | the Part' pasted into
        moveq   #0,%d2                   | d2: the machine the page brings (its .hk_pg_sw entry), 0 none
        moveq   #PG_FLEX,%d1
        cmp.l   %d1,%d6
        bne.s   1f
        lea     12(%a2),%a1              | the signature its copy kept
        bsr.w   .hk_pg_sw_of
        move.l  %d0,%d2
1:      moveq   #0,%d0
        move.b  PG_MACH(%a0,%d5.l),%d0
        moveq   #PG_FLEX,%d1
        cmp.l   %d1,%d0
        bne.s   2f                       | the track is another machine's: none (d0 = 0)
        moveq   #30,%d1
        muls.l  %d5,%d1
        lea     PG_SIG(%a0,%d1.l),%a1
        bsr.w   .hk_pg_sw_of
        bra.s   3f
2:      moveq   #0,%d0
3:      movea.l %d0,%a3                  | a3: the track's own machine's entry, 0 none
        cmp.l   %d2,%d0
        beq.s   6f                       | no such machine changes
        tst.l   %d2
        beq.s   4f                       | the page brings none: leaving is never refused
        lea     12(%a2),%a1
        move.l  %d5,%d0
        bsr.w   .hk_pg_admit
        bne.s   8f
4:
        .if     hk_pg_mc
        pea     12(%a2)                  | mc_page_change(Part', track, machine, signature)
        move.l  %d6,-(%sp)
        move.l  %d5,-(%sp)
        move.l  %a0,-(%sp)
        jsr     mc_page_change
        lea     16(%sp),%sp
        .else
        moveq   #30,%d1                  | HOOKS' machines: the signature alone, in the Part and its copy
        muls.l  %d5,%d1
        lea     PG_SIG(%a0,%d1.l),%a1
        bsr.w   .hk_pg_sign
        move.l  %a1,%d0
        sub.l   (PG_BANK).l,%d0
        sub.l   #PG_PART_OFF,%d0
        add.l   #PG_SRAM,%d0
        movea.l %d0,%a1
        bsr.w   .hk_pg_sign
        .endif
        bra.s   7f
6:      moveq   #PG_FLEX,%d1             | no change: a FLEX page asks for the track's own signature
        cmp.l   %d1,%d6
        bne.s   7f
        moveq   #30,%d1
        muls.l  %d5,%d1
        lea     PG_SIG(%a0,%d1.l),%a1
        move.l  %d5,%d0
        bsr.w   .hk_pg_admit
        bne.s   8f
7:      movem.l (%sp),%d0-%d2/%a0-%a1/%a3
        lea     24(%sp),%sp
        jmp     (0x40027ea2).l           | on after the three loads
8:      movea.l 20(%sp),%a3              | refused: the message in d0
        lea     24(%sp),%sp
        cmpa.l  #PG_UNDO,%a2
        bne.s   9f
        lea     hk_pg_refused,%a0        | an undo: the key's guard keeps it from pasting instead
        move.b  #1,(%a0)
9:      bsr.w   .hk_pg_toast
        jmp     (0x40028f2e).l           | the store's "nothing stored" exit (d0 := 0)

| .hk_pg_sign: HOOKS' machines' change at an SRC page paste, in one copy of the Part (a1 = the track's
| signature's place there; a2 = the page, d2 = its machine's entry, d6 = the machine pasted): the
| page's signature, or none; a track left for another stock machine's page gets FLEX's defaults, as
| the machine list gives it, so FLEX never plays the machine's numbers (a FLEX page's values are the
| store's). Changes d0 and d1.
.hk_pg_sign:
        tst.l   %d2
        beq.s   1f
        move.b  12(%a2),%d0
        move.b  %d0,(%a1)
        move.b  13(%a2),%d0
        move.b  %d0,1(%a1)
        move.b  14(%a2),%d0
        move.b  %d0,2(%a1)
        rts
1:      clr.b   (%a1)
        clr.b   1(%a1)
        clr.b   2(%a1)
        moveq   #PG_FLEX,%d0
        cmp.l   %d0,%d6
        beq.s   3f
        lea     -8(%sp),%sp
        movem.l %a0/%a3,(%sp)
        lea     (PG_FLEX_DEFS).l,%a0
        lea     -12(%a1),%a3             | FLEX's PLAYBACK bytes (the signature's place is NEIGHBOR's, 12 on)
        moveq   #6,%d0
2:      move.b  6(%a0),%d1
        move.b  %d1,PG_SETUP_GAP(%a3)
        move.b  (%a0)+,%d1
        move.b  %d1,(%a3)+
        subq.l  #1,%d0
        bne.s   2b
        movem.l (%sp),%a0/%a3
        lea     8(%sp),%sp
3:      rts

| 0x4005cc08 / 0x4005df68: CLEAR PAGE's and PASTE PAGE's key, after the page undo (0x40028f40) they
| try first: displaced `lea 20(%sp),%sp; tst.l %d0` (d0 = 1 undone, 0 no undo, when the key goes on to
| clear or paste instead). An undo the store refused (hk_pg_refused, its message shown) is neither:
| the key ends there, as after its own toast, and the undo stays for later. d0, d1, a0, a1 are free.
        .global hk_pg_undo_clear, hk_pg_undo_paste
hk_pg_undo_clear:
        lea     20(%sp),%sp              | displaced
        lea     hk_pg_refused,%a0
        tst.b   (%a0)
        bne.s   1f
        tst.l   %d0                      | displaced
        jmp     (0x4005cc0e).l
1:      clr.b   (%a0)
        subq.l  #8,%sp                   | the two words its toast's call leaves
        jmp     (0x4005df2a).l           | after the toast: the key's end
hk_pg_undo_paste:
        lea     20(%sp),%sp              | displaced
        lea     hk_pg_refused,%a0
        tst.b   (%a0)
        bne.s   1f
        tst.l   %d0                      | displaced
        jmp     (0x4005df6e).l
1:      clr.b   (%a0)
        jmp     (0x4005dfe8).l           | the key's end, after its toast
        .data
hk_pg_refused:
        .byte   0                        | an undo the store just refused (the key's guard clears it)
        .text

| .hk_pg_sw_of: a1 = three signature bytes -> d0 = their .hk_pg_sw entry, 0 when no machine there
| signs with them. Changes d0 and d1.
.hk_pg_sw_of:
        move.l  %a2,-(%sp)
        moveq   #0,%d0
        move.b  (%a1),%d0
        lsl.l   #8,%d0
        move.b  1(%a1),%d0
        lsl.l   #8,%d0
        move.b  2(%a1),%d0
        lsl.l   #8,%d0                   | the three bytes, then 0
        lea     .hk_pg_sw(%pc),%a2
1:      move.l  (%a2),%d1
        beq.s   2f                       | the table's end: none
        cmp.l   %d1,%d0
        beq.s   3f
        addq.l  #8,%a2
        bra.s   1b
2:      moveq   #0,%d0
        bra.s   4f
3:      move.l  %a2,%d0
4:      movea.l (%sp)+,%a2
        rts

| The machines whose SRC page carries them (.long the signature's three bytes then 0, and a spare
| long). CX OSC is not one: its paste is no machine change (modules/cxosc machine.s).
        .balign 4
.hk_pg_sw:
        hk_pg_switch
        .long   0

| 0x4002b99e / 0x4002b962: the whole track's paste and its undo call the
| store: displaced `pea CLIP / UNDO; jsr %pc@(0x4002b654)`; its other two
| arguments are on the stack (0(sp) the pattern, 4(sp) the track). d0, d1,
| a0 and a1 are free (the store is a call).
hk_pg_track_paste:
        lea     (PG_CLIP).l,%a1
        bsr.w   .hk_pg_track
        bne.s   1f
        pea     (PG_CLIP).l              | displaced
        jsr     (0x4002b654).l           | displaced
        jmp     (0x4002b9a8).l
1:      bsr.w   .hk_pg_toast
        addq.l  #8,%sp                   | the store's two arguments
        moveq   #0,%d0                   | nothing pasted (the paste's own answer)
        rts
hk_pg_track_undo:
        lea     (PG_UNDO).l,%a1
        bsr.w   .hk_pg_track
        bne.s   1f
        pea     (PG_UNDO).l              | displaced
        jsr     (0x4002b654).l           | displaced
        jmp     (0x4002b96c).l
1:      bsr.w   .hk_pg_toast
        addq.l  #8,%sp                   | the store's two arguments
        jmp     (0x4002b980).l           | the undo's "nothing restored" exit (d0 := 0)
| .hk_pg_track: a1 = a whole track's clip, 4(sp) the pattern, 8(sp) the track
| (the caller's store arguments) -> d0 = 0 or the message; tst.l done.
| Changes d0, d1, a0, a1.
.hk_pg_track:
        moveq   #0,%d0
        move.b  PG_TS_MACH(%a1),%d0
        moveq   #PG_FLEX,%d1
        cmp.l   %d1,%d0
        bne.s   1f                       | another machine: no signature
        move.l  4(%sp),%d0               | the pattern
        move.l  #PG_PATTERN,%d1
        muls.l  %d1,%d0
        movea.l (PG_BANK).l,%a0
        adda.l  %d0,%a0
        adda.l  #PG_PAT_PART,%a0
        move.b  (%a0),%d0
        extb.l  %d0                      | its Part: the one the store writes
        move.l  #PG_PART_SIZE,%d1
        muls.l  %d1,%d0
        movea.l (PG_BANK).l,%a0
        adda.l  %d0,%a0
        adda.l  #PG_PART_OFF,%a0         | its Part'
        lea     PG_TS_SIG(%a1),%a1       | the signature pasted
        move.l  8(%sp),%d0               | the track
        bra.w   .hk_pg_admit
1:      moveq   #0,%d0
        rts

| 0x40029b8a / 0x40029b54: the Part's paste and its undo call the store:
| displaced `pea CLIP / UNDO; jsr %pc@(0x40029a4c)`; the Part's index is on
| the stack. The buffer holds a whole Part from its Part'.
hk_pg_part_paste:
        lea     (PG_CLIP).l,%a0
        bsr.w   .hk_pg_part
        bne.s   1f
        pea     (PG_CLIP).l              | displaced
        jsr     (0x40029a4c).l           | displaced
        jmp     (0x40029b94).l
1:      bsr.w   .hk_pg_toast
        addq.l  #4,%sp                   | the store's other argument
        moveq   #0,%d0                   | nothing pasted (the paste's own answer)
        rts
hk_pg_part_undo:
        lea     (PG_UNDO).l,%a0
        bsr.w   .hk_pg_part
        bne.s   1f
        pea     (PG_UNDO).l              | displaced
        jsr     (0x40029a4c).l           | displaced
        jmp     (0x40029b5e).l
1:      bsr.w   .hk_pg_toast
        addq.l  #4,%sp                   | the store's other argument
        jmp     (0x40029b70).l           | the undo's "nothing restored" exit (d0 := 0)

        .endif

        .if     hk_admit_part
        .balign 4
.hk_pg_tab:                              | every present machine's admit routine
        hk_admit_table
        .long   0
        .endif

        .if     hk_setup_edit
| 0x4003a52e, SRC SETUP's editor, d2 the row, d4 the track, d5 the Part
| (modules/hooks setup_edit). An added machine's row edits FLEX's bytes, and
| the editor writes the track's live lane whatever the row: a row of another
| machine than the track's edits nothing when either is an added machine, so
| browsing the list keeps the sound. Any other edit is the head machine's
| routine's, entered as at the site. d0, d1 and a0 are free here.
        .set    SE_BANK, 0x46c82456      | the bank blob's pointer
        .set    SE_MACH, 0x8ed80+0x22    | Part 0's machine bytes in the blob: + part * 6322 + track
        .global hk_setup_edit6
hk_setup_edit6:
        move.l  %d5,%d0
        move.l  #6322,%d1
        muls.l  %d1,%d0
        add.l   %d4,%d0
        movea.l (SE_BANK).l,%a0
        adda.l  %d0,%a0
        adda.l  #SE_MACH,%a0
        mvs.b   (%a0),%d0
        hk_mc_type                       | d0 = the track's row
        cmp.l   %d0,%d2
        beq.s   1f                       | the track's own row
        cmpi.l  #5,%d0
        bcc.s   2f                       | an added machine's track, another row
        cmpi.l  #5,%d2
        bcc.s   2f                       | an added machine's row, another machine's track
1:      jmp     hk_se_head
2:      jmp     (0x4003a624).l           | the editor's way out: nothing written
        .endif

        .if     hk_machine_ui
| the machine tracks' own screens (modules/hooks machine_ui). A machine track
| is stored as FLEX, so stock drew its tab letter F and a [TRACK] double-tap
| opened the FLEX slot list. d0, d1, a0, a1 are scratch at both sites.
        .set    MU_BANK, 0x46c82456      | the bank blob's pointer
        .set    MU_PART, 0x80000003      | the playing Part (a byte)
        .set    MU_PART_OFF, 0x8ed80     | a Part' in the blob: + part * 6322
        .set    MU_SIG, 0x3c             | Part' + 30 * track: the signature's place
        .set    MU_F_MASK, 0x400c51ae    | stock F's mask: three columns, every row
        .global hk_mu_glyph, hk_mu_glyph_own, hk_mu_level

| 0x4004012c, the side column's letter for track d4, a4 its stored type:
| displaced `pea 1(a2); move.l d3,-(sp); pea 0x400bf10a; move.l
| -24(fp,a4*4),-(sp)`; a FLEX track signed by a machine pushes its glyph.
hk_mu_glyph:
        pea     1(%a2)                   | displaced
        move.l  %d3,-(%sp)               | displaced
        pea     (0x400bf10a).l           | displaced
        moveq   #1,%d0
        cmp.l   %a4,%d0
        bne.s   2f                       | not FLEX: stock's letter
        movea.l (MU_BANK).l,%a0
        mvz.b   (MU_PART).l,%d0
        muls.w  #6322,%d0
        adda.l  %d0,%a0
        adda.l  #MU_PART_OFF+MU_SIG,%a0
        move.l  %d4,%d0
        muls.w  #30,%d0
        adda.l  %d0,%a0                  | the track's signature
        moveq   #0,%d1
        move.b  (%a0)+,%d1
        lsl.l   #8,%d1
        move.b  (%a0)+,%d1
        lsl.l   #8,%d1
        move.b  (%a0),%d1
        lsl.l   #8,%d1                   | the signature's three bytes, then 0
        lea     .hk_mu_tab(%pc),%a0
1:      move.l  (%a0)+,%d0
        beq.s   2f                       | no machine's: stock's letter
        cmp.l   %d1,%d0
        beq.s   3f
        lea     36(%a0),%a0              | the next entry
        bra.s   1b
2:      move.l  (-24,%fp,%a4.l*4),-(%sp) | displaced: stock's glyph
        jmp     (0x4004013c).l
3:
hk_mu_glyph_own:                         | (a label for the gates: a machine's own letter drawn)
        move.l  %a0,-(%sp)               | the machine's glyph
        jmp     (0x4004013c).l

| 0x400788c4, the machine window's focus, a0 the UI track's type byte:
| displaced `mvs.b (a0),d0; moveq #1,d2; cmp.l d0,d2`, with d0 the track's
| row (5+) when a machine signed it, so its double-tap opens the machine list.
hk_mu_level:
        mvs.b   (%a0),%d0
        hk_mc_type
        moveq   #1,%d2
        cmp.l   %d0,%d2
        jmp     (0x400788ca).l

| An entry: the signature (three bytes, then 0), then a stock glyph record
| {3 columns, 4 rows, 1, the ink, stock F's mask, 3} and its three ink columns.
        .macro  HKGLYPH sig, c0, c1, c2
        .long   \sig
        .long   3, 4, 1, .Lmu_ink\@, MU_F_MASK, 3
.Lmu_ink\@:
        .long   \c0, \c1, \c2
        .endm
        .balign 4
.hk_mu_tab:
        hk_mu_glyphs
        .long   0
        .endif
