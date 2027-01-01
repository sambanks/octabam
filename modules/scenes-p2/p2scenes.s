| SCENES P2 -- scene locks and the crossfader for FX1/FX2 page 2.
|
| Stock's scene block is 32 bytes a track a scene and the frame builder
| morphs bytes 0..29 (page 1 of the five pages) into the DSP frame every
| frame; page 2 has no byte and the loop stops at halfword 17
| (docs/firmware/MIDI.md Appendix C). This unit adds page 2:
|
| * the CELLS: bytes 30 and 31 of each track's 32-byte block in the stock
|   scene block (Part +0x8f3e2 + scene*0x100 + track*0x20), which the frame
|   builder skips (0x4000cef6) and stock fills with 0xff. A scene's eight
|   cells hold up to eight page-2 locks of any of its tracks:
|       byte 30 = track<<4 | fx1<<3 | slot2 (0..5), bit 7 set = empty
|       byte 31 = value
|   Stock moves the whole block: Part Save / Reload / paste, Project Save,
|   the CS1 copy, KITS's Kits, and scene copy, paste, undo and clear
|   (docs/firmware/PARTS.md section 9 says why not the Part's tail).
| * the FRAME PASS (frame_hook, detour at 0x4000cf40, after the stock morph,
|   before the transfer): per track, the current (bank, part, scene A,
|   scene B) key is compared with a cache; on a change the track's locks are
|   unpacked from the A and B scenes' cells into P2W (A and B values per slot, 0xff = none).
|   Then every locked slot is lerped with the stock weight table
|   (0x80003c60: hi word = -xf*258, Q15) into the voice record's page-2
|   bytes (FX2 halfwords 24..26 = bytes 48..53, FX1 18..20 = 36..41), an
|   unlocked side taking the knob byte already in the record. A select
|   (descriptor count < 128) snaps: the A side from the fader's midpoint up.
| * the EDITOR HOOKS (the FX2 page-2 editor 0x4003a9dc and FX1's 0x4003abe4,
|   detoured at entry): with a scene held (0x460d169c: 1 = A, else B) a
|   page-2 knob turn edits the held scene's lock instead of the Part --
|   the slot's own encoder hook and clamp (descriptor +0x12a, +0x6a, +0x9a),
|   the cell in the working window and its SRAM twin (0x100a4ece + part*
|   0x18b2), the stock scene editor's dirty flags, the slot's redraw flag.
|
| Registers at the frame site: d0-d7, a0-a5 are dead until the replayed
| `moveal %sp@(128),%a2` (a3/a4/a5 are reloaded at 0x4000cf4a..0x4000cf5a);
| sp@(136) is the frame's voice-record base (this ping).

        .set    SCENE_HELD, 0x460d169c
        .set    TRK_BANK,   0x8000182a      | per-track bank byte (0xff = none)
        .set    TRK_PART,   0x80001832      | per-track part byte
        .set    BLOB,       0x400e21e0      | the bank blob the frame ISR addresses
        .set    BANK_STRIDE, 0x9b340
        .set    PART_STRIDE, 0x18b2
        .set    SEL_OFF,    0x8ed90         | part: scene A byte, B at +1
        .set    ID1_OFF,    0x8ed80         | part: FX1 id per track
        .set    ID2_OFF,    0x8ed88         | part: FX2 id per track
        .set    P1P2_OFF,   0x8f07e         | part: FX1 page 2, +track*30+slot2
        .set    P2P2_OFF,   0x8f084         | part: FX2 page 2
        .set    CELL0,      0x8f400         | part: scene 0's cell 0 (0x8f3e2 + 30)
        .set    NCELL,      8               | cells a scene, 0x20 apart
        .set    NOTIFY,     0x4005a2b8      | NOTIFY(text, duration): the stock toast
        .set    WEIGHTS,    0x80003c60      | long per track: hi = -xf*258
        .set    SCENE_A_OFF, 0x80000006     | nonzero: scene A disabled
        .set    SCENE_B_OFF, 0x80000007
        .set    DESC1,      0x400d5f58      | FX1 descriptor pointers by id
        | DESC2 (FX2 descriptor pointers by id) comes from remix.inc
        .set    DBPTR,      0x46c82456      | long: the Part DB base (UI code)
        .set    PART_DISP,  0x100b14cf      | the part the panel edits
        .set    TRACK_CUR,  0x80000000
        .set    SRAM_PART,  0x100a4ece      | + part*0x18b2: the copy that survives a power cycle
        .set    ENC_DEFAULT, 0x4003240c     | the default encoder hook
        .set    DIRTY,      0x40027e00
        .set    REDRAW,     0x46c7d244
        .set    EDIT_A,     0x460d1694
        .set    EDIT_B,     0x460d1698
        .set    KROWS,      0x46100b18      | bytes: the panel's held keys, code = row*8 + bit
        .set    KFUNC,      0x2d            | FUNCTION: row 5, bit 5

        .text
        .globl  frame_hook, fx2_edit_hook, fx1_edit_hook, fx2_stock, fx1_stock

| ---------------------------------------------------------------- frame ----
frame_hook:
        moveal  %sp@(136),%a5          | a5 = voice records, 64 B a track
        lea     P2W,%a4                | a4 = this track's cache row
        moveq   #0,%d7                 | d7 = track
| Row: bank/Part, selectors A/B, 24 lock bytes, selector address,
| and the locked slots. The address depends only on bank and Part.
tloop:  lea     TRK_BANK,%a0
        mvzb    %a0@(0,%d7:l),%d0
        cmpil   #0xff,%d0
        beq     tnext
        mvzb    %a0@(8,%d7:l),%d1
        lsll    #8,%d0
        orl     %d1,%d0
        cmpw    %a4@,%d0
        bne.s   newpart
        moveal  %a4@(28),%a0
        swap    %d0
        movew   %a0@,%d0               | reread both selectors every frame
        cmpl    %a4@,%d0
        bne.s   newscene
        movel   %a4@(32),%d3
        beq     tnext
        bra.s   locked
newpart:
        movel   %d0,%d2
        lsrl    #8,%d2
        movel   #BANK_STRIDE,%d3
        mulu.l  %d3,%d2
        movel   #PART_STRIDE,%d3
        mulu.l  %d1,%d3
        addl    %d3,%d2
        addil   #BLOB+SEL_OFF,%d2
        moveal  %d2,%a0
        movel   %d2,%a4@(28)
        swap    %d0
        movew   %a0@,%d0
newscene:
        moveal  %a0,%a3
        subal   #SEL_OFF,%a3
        bsr.w   unpack
        movel   %a4@(32),%d3
        beq     tnext
locked: moveal  %a4@(28),%a3           | a3 = the selectors, d3 = the locked slots
        moveq   #0,%d4
        tstb    SCENE_A_OFF
        sne     %d4                    | d4, d5 = 0xff where a side is disabled
        moveq   #0,%d5
        tstb    SCENE_B_OFF
        sne     %d5
        movel   %d4,%d0
        andl    %d5,%d0
        bne     tnext                  | both off: stock skips the morph too
        lea     WEIGHTS,%a0
        movel   %d7,%d0
        movel   %a0@(0,%d7:l:4),%d6
        lsll    #6,%d0
        swap    %d6
        extl    %d6
        negl    %d6                    | d6 = wA = xf*258 (0..0x8000)
        lea     %a5@(0,%d0:l),%a1      | a1 = this track's voice record
        | One locked slot a pass. d0 = its place in the row: 4..9 FX2, 16..21 FX1.
mloop:  movel   %d3,%d1
        ff1     %d1
        moveq   #31,%d0
        subl    %d1,%d0
        bclr    %d0,%d3
        cmpil   #16,%d0
        bcs.s   mfx2
        mvzb    %a3@(ID1_OFF-SEL_OFF,%d7:l),%d1
        lea     DESC1,%a2
        lea     %a1@(20,%d0:l),%a0     | a0 = the slot's byte in the record, 36..41
        moveal  %a2@(0,%d1:l:4),%a2    | a2 = the descriptor (0 = none)
        bra.s   mcount
mfx2:   mvzb    %a3@(ID2_OFF-SEL_OFF,%d7:l),%d1
        lea     DESC2,%a2
        lea     %a1@(44,%d0:l),%a0     | 48..53
        moveal  %a2@(0,%d1:l:4),%a2
        movel   %a2,%d1
        beq.s   mlerp
        lea     %a2@(48),%a2           | its slots start 12 places earlier in the row
mcount: movel   %a2,%d1
        beq.s   mlerp                  | no descriptor: a plain lerp
        movel   %a2@(0x9a+24-64,%d0:l:4),%d1    | the slot's value count
        cmpil   #128,%d1
        bge.s   mlerp
        subal   %a2,%a2                | a select snaps at the midpoint: all B,
        cmpil   #0x4000,%d6
        blt.s   mvals
        moveal  #0x8000,%a2            | or all A
        bra.s   mvals
mlerp:  moveal  %d6,%a2
mvals:  mvzb    %a4@(0,%d0:l),%d1      | A
        orl     %d4,%d1
        mvzb    %a4@(6,%d0:l),%d2      | B
        orl     %d5,%d2
        cmpil   #0xff,%d1
        bne.s   mA
        mvzb    %a0@,%d1               | no lock: the knob, as the copier left it
mA:     cmpil   #0xff,%d2
        bne.s   mB
        mvzb    %a0@,%d2
mB:     movel   %a2,%d0                | B + ((A - B)*wA + 0.5) >> 15
        subl    %d2,%d1
        mulsl   %d0,%d1
        addil   #0x4000,%d1
        asrl    #8,%d1
        asrl    #7,%d1
        addl    %d2,%d1
        moveb   %d1,%a0@
        tstl    %d3
        bne     mloop
tnext:  lea     %a4@(36),%a4
        addql   #1,%d7
        cmpil   #8,%d7
        bne     tloop
        moveal  %sp@(128),%a2          | the displaced pair, then on
        addal   #0x80000660,%a2
        jmp     0x4000cf4a

| unpack: a3 = part window, a4 = cache row, d0 = key, d7 = track. Fills the
| row's 24 lock bytes from scene A's and scene B's cells, and its locked
| slots: bit n for a lock in row byte n (A) or n + 6 (B). Clobbers d0-d6, a0, a1.
unpack: movel   %d0,%a4@
        moveq   #-1,%d1
        movel   %d1,%a4@(4)
        movel   %d1,%a4@(8)
        movel   %d1,%a4@(12)
        movel   %d1,%a4@(16)
        movel   %d1,%a4@(20)
        movel   %d1,%a4@(24)
        movel   %d0,%d5
        lsrl    #8,%d5
        andil   #0xff,%d5              | d5 = scene A
        movel   %d0,%d6
        andil   #0xff,%d6              | d6 = scene B
        moveal  %a4,%a1                | the A sides
        movel   %d5,%d1
        moveq   #0,%d0                 | the locked slots
        bsr.s   ucells
        lea     %a4@(6),%a1            | the B sides
        movel   %d6,%d1
        bsr.s   ucells
        movel   %d0,%a4@(32)
        rts
| ucells: d1 = scene, a1 = the row's side base, a3, d7 as above. A lock of
| FX2 slot k goes to a1@(4 + k), FX1's to a1@(16 + k), and sets d0's bit
| 4 + k or 16 + k. Clobbers d1-d4, a0.
ucells: cmpil   #15,%d1
        bhi.s   ucdone
        lsll    #8,%d1
        addl    %a3,%d1
        addil   #CELL0,%d1
        moveal  %d1,%a0                | a0 = the scene's cell 0
        moveq   #NCELL,%d3
ucloop: mvzb    %a0@,%d1               | track<<4 | fx1<<3 | slot2
        btst    #7,%d1
        bne.s   ucnext                 | empty
        movel   %d1,%d2
        lsrl    #4,%d2
        cmpl    %d7,%d2
        bne.s   ucnext
        movel   %d1,%d4
        andil   #7,%d4
        cmpil   #6,%d4
        bge.s   ucnext
        addql   #4,%d4                 | row offset of slot2 on the FX2 side
        btst    #3,%d1
        beq.s   ucfx
        addil   #12,%d4                | FX1
ucfx:   bset    %d4,%d0
        moveb   %a0@(1),%d2            | the value
        moveb   %d2,%a1@(0,%d4:l)
ucnext: lea     %a0@(32),%a0
        subql   #1,%d3
        bne.s   ucloop
ucdone: rts

| --------------------------------------------------------------- editors ----
| Entry state of the stock editors: sp@ = return, sp@(4) = slot2, sp@(8) = ticks.
| No scene held: on to P2_NEXT2 / P2_NEXT1 with the entry state untouched;
| `remix.inc` sets them to fx2_stock / fx1_stock (the displaced prologue,
| then the stock body). The detours displace EIGHT bytes (lea + movem):
| fx2_stock / fx1_stock continue at entry+8, where the stock
| `moveal %sp@(32),%a2` must still be (padded to twelve until 28 Sep 2026,
| that instruction was a nop, and under Octakit's trampoline the body
| read a garbage slot: every page-2 turn halted, rig-kits, bottleservice).
        .include "remix.inc"
fx2_edit_hook:
        tstl    SCENE_HELD
        beq.s   fx2_next
        movel   %sp@(4),%d1
        cmpil   #5,%d1
        bhi.s   fx2_next
        moveq   #1,%d0
        bra.s   edit
fx2_next:
        jmp     P2_NEXT2
fx2_stock:
        lea     %sp@(-28),%sp          | the displaced prologue, then on
        movem.l %d2-%d5/%a2-%a4,%sp@
        jmp     0x4003a9e4
fx1_edit_hook:
        tstl    SCENE_HELD
        beq.s   fx1_next
        movel   %sp@(4),%d1
        cmpil   #5,%d1
        bhi.s   fx1_next
        moveq   #0,%d0
        bra.s   edit
fx1_next:
        jmp     P2_NEXT1
fx1_stock:
        lea     %sp@(-28),%sp
        movem.l %d2-%d5/%a2-%a4,%sp@
        jmp     0x4003abec

| edit: d0 = kind (1 FX2, 0 FX1). d2 slot2, d3 ticks, d4 track, d5 part,
| d6 kind, d7 held scene; a2 descriptor, a3 part window, a4 the scene's cell 0,
| a5 the cell, a6 its key byte.
| With FUNC held the turn removes the lock instead of moving it. PUSHOP set:
| a knob's press or release instead of a turn (epush).
edit:   lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        movel   %d0,%d6
        movel   %sp@(48),%d2
        movel   %sp@(52),%d3
        moveq   #0,%d4
        moveb   TRACK_CUR,%d4
        moveq   #0,%d5
        moveb   PART_DISP,%d5
        movel   DBPTR,%d0
        movel   #PART_STRIDE,%d1
        mulu.l  %d5,%d1
        addl    %d1,%d0
        moveal  %d0,%a3                | a3 = the edited part's window
        addil   #SEL_OFF,%d0
        moveal  %d0,%a0
        movel   SCENE_HELD,%d1
        cmpil   #1,%d1
        beq.s   eselA
        addql   #1,%a0
eselA:  moveq   #0,%d7
        moveb   %a0@,%d7               | d7 = the held scene
        movel   %d7,%d0
        lsll    #8,%d0
        addl    %a3,%d0
        addil   #CELL0,%d0
        moveal  %d0,%a4                | a4 = the held scene's cell 0
        movel   %d4,%d0
        lsll    #4,%d0
        orl     %d2,%d0
        tstl    %d6
        bne.s   eb1
        addql   #8,%d0                 | d0 = track<<4 | fx1<<3 | slot2
eb1:    moveal  %d0,%a6
        bsr.w   cfind                  | -> a5 = the cell or 0
        movel   PUSHOP,%d0
        bne.s   epush
        moveq   #0,%d0
        moveb   KROWS+(KFUNC>>3),%d0
        btst    #(KFUNC&7),%d0
        beq.s   eturn
eremove:
        movel   %a5,%d0                | FUNC held: remove the lock
        beq.w   edone
        moveq   #-1,%d0
        moveb   %d0,%a5@
        bra.w   ecommit
| A knob push, as stock's page-1 push (0x4005435c, 0x40053a68): the press
| locks an unlocked slot to the Part's value; the release takes off a lock
| the press found there, unless the knob was turned in between (EDIT_B).
epush:  subql   #1,%d0
        bne.s   erel
        movel   %a5,%d0
        bne.s   ehad
        moveq   #1,%d0                 | the release keeps the new lock
        movel   %d0,EDIT_B
        bra.s   eknob
ehad:   clrl    EDIT_B
        movel   SCENE_HELD,%d0         | the lock view, as stock's press turns it on
        movel   %d0,EDIT_A
        bsr.w   setup_refresh
        bra.w   edone
erel:   tstl    EDIT_B
        beq.s   eremove
        bra.w   edone
eturn:  movel   %a5,%d0
        beq.s   eknob
        moveq   #0,%d0
        moveb   %a5@(1),%d0            | the lock's value
        bra.s   ecur
eknob:  movel   %d4,%d0                | the Part's page-2 byte
        moveq   #30,%d1
        mulu.l  %d1,%d0
        addl    %d2,%d0
        addl    %a3,%d0
        tstl    %d6
        beq.s   ek1
        addil   #P2P2_OFF,%d0
        bra.s   ek2
ek1:    addil   #P1P2_OFF,%d0
ek2:    moveal  %d0,%a0
        moveq   #0,%d0
        moveb   %a0@,%d0
ecur:   movel   %a3,%d1                | d0 = current; descriptor from the id
        addl    %d4,%d1
        tstl    %d6
        beq.s   ei1
        addil   #ID2_OFF,%d1
        moveal  %d1,%a0
        moveq   #0,%d1
        moveb   %a0@,%d1
        lea     DESC2,%a0
        bra.s   ei2
ei1:    addil   #ID1_OFF,%d1
        moveal  %d1,%a0
        moveq   #0,%d1
        moveb   %a0@,%d1
        lea     DESC1,%a0
ei2:    moveal  %a0@(0,%d1:l:4),%a2    | a2 = descriptor
        movel   %d2,%d1
        addql   #6,%d1
        lsll    #2,%d1
        moveal  %a2,%a0
        addal   %d1,%a0
        tstl    PUSHOP
        beq.s   eticks
        movel   %a2,%d1                | a press locks the value as it is;
        beq.w   edone                  | a slot with no values takes no lock
        tstl    %a0@(0x9a)
        beq.w   edone
        bra.s   eclamp
eticks: moveal  %a0@(0x12a),%a1        | the slot's encoder hook
        movel   %a1,%d1
        bne.s   ehook
        lea     ENC_DEFAULT,%a1
ehook:  movel   %d0,%sp@-              | hook(slot2, ticks, current) -> d0
        movel   %d3,%sp@-
        movel   %d2,%sp@-
        jsr     %a1@
        lea     %sp@(12),%sp
        mvs.w   %d0,%d0
        movel   %d2,%d1
        addql   #6,%d1
        lsll    #2,%d1
        moveal  %a2,%a0
        addal   %d1,%a0
eclamp: movel   %a0@(0x6a),%d1         | clamp to min .. min + count - 1
        cmpl    %d1,%d0
        bge.s   ec1
        movel   %d1,%d0
ec1:    addl    %a0@(0x9a),%d1
        subql   #1,%d1
        cmpl    %d1,%d0
        ble.s   ec2
        movel   %d1,%d0
ec2:    movel   %a5,%d1
        bne.s   estore
        bsr.w   cempty                 | -> a5 = a free cell or 0
        movel   %a5,%d1
        beq.w   efull                  | eight locks in the scene: the turn is dropped
        moveb   %d0,%a5@(1)            | the value, then the cell's key: the
        movel   %a6,%d1                | frame ISR reads the key first
        moveb   %d1,%a5@
        bra.s   ecommit
estore: moveb   %d0,%a5@(1)
ecommit:
        bsr.w   ccommit                | a3 = window, a5 = cell, d5 = part
        movel   %d2,%d1                | the slot's redraw flag, as the editor sets it
        movel   %d1,%d0
        lsll    #2,%d0
        addl    %d0,%d1
        addql   #1,%d1
        lsll    #2,%d1
        lea     REDRAW,%a0
        moveq   #20,%d0
        movel   %d0,%a0@(0,%d1:l)
        movel   SCENE_HELD,%d0         | the lock view: 1 A, 2 B (stock's own stores)
        movel   %d0,EDIT_A
        moveq   #1,%d0
        movel   %d0,EDIT_B
        bsr.w   setup_refresh          | the SETUP window draws only on its own
        bra.s   edone
efull:  bsr.w   p2s_full               | eight locks: say so (stock's toast, as a machine's
                                       | limit does), then the turn is dropped as before
edone:  moveq   #0,%d0
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts
p2s_full:
        pea     0x30
        pea     p2s_fullmsg
        jsr     NOTIFY
        addql   #8,%sp
        rts
p2s_fullmsg:
        .asciz  "8 PAGE-2 LOCKS"
        .even

| scene_knob_hook: 0x40053498(encoder, ticks), stock's scene-lock knob
| handler. A scene key's press installs it as every encoder's handler
| (0x46c7dede + 20 * encoder, written by 0x40031406), over the SETUP
| window's page-2 editor, so with a scene held a SETUP turn never reaches
| fx2_edit_hook / fx1_edit_hook (measured under the port, 5 Nov 2026: zero
| calls of 0x4003a9dc with SCENE A held, three without). With the FX1 or
| FX2 SETUP window open (0x460d175c, 0x460d1684 = 3 / 4), audio mode and a
| knob 0..5, the turn goes to the matching edit hook; the entry state is
| the editors' own (sp@(4) = slot, sp@(8) = ticks). Anything else replays
| the displaced prologue and continues in stock.
        .set    WINDOW,     0x460d175c
        .set    PAGEKIND,   0x460d1684
        .set    MIDIMODE,   0x80000012
        .globl  scene_knob_hook, scene_knob_hook_b
scene_knob_hook:
        bsr.w   sk_mine
        bne.s   sk_take
        lea     %sp@(-36),%sp          | the displaced prologue, then on
        movem.l %d2-%d7/%a2-%a4,%sp@
        jmp     0x400534a0
| scene_knob_hook_b: 0x40052e98, SCENE B's twin of 0x40053498 (the scene
| layer 0x400bb2b6 installs it; a 32-byte frame). Without it a page-2 turn
| with SCENE B held reached stock's B handler, which locks page 1 only:
| no cell was written.
scene_knob_hook_b:
        bsr.w   sk_mine
        bne.s   sk_take
        lea     %sp@(-32),%sp          | the displaced prologue, then on
        movem.l %d2-%d7/%a2-%a3,%sp@
        jmp     0x40052ea0
| sk_take: the entry state as the editors see it (sp@(4) = slot, sp@(8) = ticks)
sk_take:
        movel   PAGEKIND,%d0
        cmpil   #4,%d0
        beq.w   fx2_edit_hook
        bra.w   fx1_edit_hook
| scene_push_hook, scene_push_hook_b: 0x4005435c(code, pressed) and its
| scene B twin 0x40053a68, stock's knob pushes with a scene held (codes
| 0x38..0x3d, knobs A..F). They toggle the page-1 lock behind an open SETUP
| window; a page-2 knob's push toggles its own lock instead. PUSHK is the
| push taken here: its release is taken too, even after the window closed.
        .globl  scene_push_hook, scene_push_hook_b
scene_push_hook:
        bsr.s   sk_push
        bne.s   sk_ptake
        lea     %sp@(-40),%sp          | the displaced prologue, then on
        movem.l %d2-%d7/%a2-%a5,%sp@
        jmp     0x40054364
scene_push_hook_b:
        bsr.s   sk_push
        bne.s   sk_ptake
        lea     %sp@(-44),%sp          | the displaced prologue, then on
        movem.l %d2-%d7/%a2-%a6,%sp@
        jmp     0x40053a70
| sk_ptake: edit(slot2, 0 ticks) with PUSHOP 1 (the press) or 2 (the release)
sk_ptake:
        movel   %sp@(4),%d1
        subil   #0x38,%d1
        bsr.s   sk_open
        beq.s   2f                     | the window closed under the push
        moveq   #2,%d0
        tstl    %sp@(8)
        beq.s   1f
        moveq   #1,%d0
1:      movel   %d0,PUSHOP
        clrl    %sp@-
        movel   %d1,%sp@-
        movel   PAGEKIND,%d0
        subql   #3,%d0                 | 0 FX1, 1 FX2
        bsr.w   edit
        addql   #8,%sp
        clrl    PUSHOP
2:      rts
| sk_push: Z clear when the push is ours (sp@(8) = code, sp@(12) = pressed).
| Clobbers d0, d1.
sk_push:
        movel   %sp@(8),%d1
        tstl    %sp@(12)
        bne.s   1f
        movel   PUSHK,%d0              | the release: ours when its press was
        clrl    PUSHK
        cmpl    %d0,%d1
        seq     %d0
        tstb    %d0
        rts
1:      clrl    PUSHK
        subil   #0x38,%d1
        bsr.s   sk_open
        beq.s   2f
        movel   %sp@(8),%d1
        movel   %d1,PUSHK              | nonzero: Z clear
2:      rts

| sk_mine: Z clear when the turn is a page-2 editor's (sp@(8) = the knob:
| the hook's sp@(4), under this call's return). Clobbers d0, d1.
| sk_open: the same for the knob in d1, which it keeps: an FX1 or FX2 SETUP
| window open, a scene held, audio mode, a knob 0..5. Clobbers d0.
sk_mine:
        movel   %sp@(8),%d1
sk_open:
        moveq   #0,%d0
        tstl    WINDOW
        beq.s   1f
        tstl    SCENE_HELD
        beq.s   1f
        tstl    MIDIMODE
        bne.s   1f
        cmpil   #5,%d1
        bhi.s   1f
        movel   PAGEKIND,%d0
        subql   #3,%d0                 | 3 FX1, 4 FX2
        cmpil   #1,%d0
        bls.s   2f
        moveq   #0,%d0
        bra.s   1f
2:      moveq   #1,%d0
1:      tstl    %d0
        rts

| ----------------------------------------------------------- the cells ----
| cfind: a4 = a scene's cell 0, d0 = the key byte -> a5 = its cell, or 0.
| Clobbers d1, a0.
cfind:  moveal  %a4,%a0
        moveq   #NCELL,%d1
        suba.l  %a5,%a5
cfloop: cmpb    %a0@,%d0
        beq.s   cfhit
        lea     %a0@(32),%a0
        subql   #1,%d1
        bne.s   cfloop
        rts
cfhit:  moveal  %a0,%a5
        rts

| cempty: a4 = a scene's cell 0 -> a5 = its first empty cell, or 0.
| Clobbers d1, a0.
cempty: moveal  %a4,%a0
        moveq   #NCELL,%d1
        suba.l  %a5,%a5
celoop: tstb    %a0@
        bmi.s   cehit
        lea     %a0@(32),%a0
        subql   #1,%d1
        bne.s   celoop
        rts
cehit:  moveal  %a0,%a5
        rts

| p2s_op: the held scene's FX2 page-2 lock of one track, for TEMPO BUS's
| page-2 rows (tempobus helpers.s, a weak reference: the TEMPO window edits
| the bus hosts' knobs, which the host pages do not draw).
| In: d1 = op (0 read, 1 set, 2 clear), d0 = the value (set), d2 = slot2
| (0..5), d4 = track, d5 = part; the held scene from SCENE_HELD.
| Out: d0 = the lock's value or -1 (read); 0, or -1 when the scene's eight
| cells are full (set: shows 8 PAGE-2 LOCKS); 0 (clear). Every other
| register is kept.
        .globl  p2s_op
p2s_op: lea     %sp@(-56),%sp
        movem.l %d1-%d7/%a0-%a6,%sp@
        movel   %d0,%d3                | d3 = the value
        movel   %d1,%d6                | d6 = op
        movel   DBPTR,%d0
        movel   #PART_STRIDE,%d1
        mulu.l  %d5,%d1
        addl    %d1,%d0
        moveal  %d0,%a3                | a3 = the part's window
        addil   #SEL_OFF,%d0
        moveal  %d0,%a0
        movel   SCENE_HELD,%d1
        cmpil   #1,%d1
        beq.s   1f
        addql   #1,%a0
1:      moveq   #0,%d7
        moveb   %a0@,%d7               | d7 = the held scene
        movel   %d7,%d0
        lsll    #8,%d0
        addl    %a3,%d0
        addil   #CELL0,%d0
        moveal  %d0,%a4                | a4 = its cell 0
        movel   %d4,%d0
        lsll    #4,%d0
        orl     %d2,%d0                | d0 = track<<4 | slot2 (FX2)
        moveal  %d0,%a6
        bsr.w   cfind                  | -> a5 = the cell or 0
        moveq   #-1,%d0
        tstl    %d6
        bne.s   2f
        movel   %a5,%d1                | read
        beq.s   pdone
        moveq   #0,%d0
        moveb   %a5@(1),%d0
        bra.s   pdone
2:      moveq   #1,%d1
        cmpl    %d1,%d6
        bne.s   4f
        movel   %a5,%d1                | set
        bne.s   3f
        bsr.w   cempty                 | -> a5 = a free cell or 0
        movel   %a5,%d1
        beq.s   pfull                  | eight locks: say so and refuse
        moveb   %d3,%a5@(1)            | the value, then the key (the frame
        movel   %a6,%d1                | ISR reads the key first)
        moveb   %d1,%a5@
        bra.s   5f
3:      moveb   %d3,%a5@(1)
5:      bsr.w   ccommit
        moveq   #0,%d0
        bra.s   pdone
pfull:  bsr.w   p2s_full
        moveq   #-1,%d0
        bra.s   pdone
4:      moveq   #0,%d0                 | clear
        movel   %a5,%d1
        beq.s   pdone
        moveq   #-1,%d1
        moveb   %d1,%a5@
        bsr.w   ccommit
        moveq   #0,%d0
pdone:  movem.l %sp@,%d1-%d7/%a0-%a6
        lea     %sp@(56),%sp
        rts

| ccommit: a3 = the part's working window, a5 = the cell, d5 = part.
| Mirrors the cell into the part's SRAM twin, sets the stock scene editor's
| dirty marks and drops the frame cache. Clobbers d0, d1, a0, a1.
ccommit:
        movel   #PART_STRIDE,%d1
        mulu.l  %d5,%d1
        addil   #SRAM_PART-0x8ed80,%d1
        addl    %a5,%d1
        subl    %a3,%d1
        moveal  %d1,%a0
        moveb   %a5@(1),%a0@(1)
        moveb   %a5@,%a0@
        movel   DBPTR,%d1
        moveal  %d1,%a0
        moveq   #1,%d1
        lsll    %d5,%d1
        movel   %a0,%d0
        addil   #0x95048,%d0
        moveal  %d0,%a1
        moveq   #0,%d0                 | ColdFire has no byte OR to memory
        moveb   %a1@,%d0
        orl     %d1,%d0
        moveb   %d0,%a1@
        moveq   #0,%d0
        moveb   0x100b145e,%d0
        orl     %d1,%d0
        moveb   %d0,0x100b145e
        movel   %a0,%d0
        addil   #0x9b332,%d0
        moveal  %d0,%a1
        moveq   #1,%d0
        movel   %d0,%a1@
        movel   %d0,0x100f8598
        jsr     DIRTY
| pinval: the next frame re-reads every track's cells. Clobbers d0, d1, a0.
| p2s_changed: the same for another unit that wrote cells (APPLY SCENE).
        .globl  p2s_changed
p2s_changed:
pinval: lea     P2W,%a0
        moveq   #-1,%d0
        moveq   #8,%d1
pcinv:  movel   %d0,%a0@
        lea     %a0@(36),%a0
        subql   #1,%d1
        bne.s   pcinv
        rts

| ----------------------------------------------------- scene paste / clear ----
| Stock's scene copy, paste, undo and clear move all 32 bytes of each
| track's block (0x400274cc, 0x40025b40, 0x400275a0, 0x40038c30), so the
| cells follow without help. The writers change a scene under the frame
| cache's key: the scene write (0x40025b40(src, part, scene): paste, undo)
| and the CLEAR row's writer (0x40038c30(scene)) run as calls, and the cache
| is dropped after they return.
        .globl  scene_write_hook, scene_clear_hook
scene_write_hook:
        movel   %sp@(12),%sp@-         | the three arguments again
        movel   %sp@(12),%sp@-
        movel   %sp@(12),%sp@-
        jsr     write_stock
        lea     %sp@(12),%sp
        movel   %d0,%sp@-
        bsr.w   pinval
        movel   %sp@+,%d0
        rts
write_stock:
        lea     %sp@(-48),%sp          | the displaced prologue, then on
        movem.l %d2-%d7/%a2-%fp,%sp@
        moveal  %sp@(52),%a5
        jmp     0x40025b4c

scene_clear_hook:
        movel   %sp@(4),%sp@-
        jsr     clear_stock
        addql   #4,%sp
        movel   %d0,%sp@-
        bsr.w   pinval
        movel   %sp@+,%d0
        rts
clear_stock:
        lea     %sp@(-40),%sp          | the displaced prologue, then on
        movem.l %d2-%d7/%a2-%a5,%sp@
        movel   %sp@(44),%d4
        jmp     0x40038c3c

| ------------------------------------------------------------- the dial ----
| The page-2 knob draw reads the Part byte at 0x40037840 (FX2) and
| 0x40037bdc (FX1): a0 = DB + track*30 + part*0x18b2 + slot2, then
| `moveb %a0@,%d6`. With a scene held the dial shows that scene's lock
| instead, as the page-1 dials do. fp = track*30 + part*0x18b2, d4 = slot2.
        .globl  dial2_hook, dial1_hook
dial2_hook:
        addal   #P2P2_OFF,%a0
        moveq   #1,%d6
        bsr.w   dial
        jmp     0x40037848
dial1_hook:
        addal   #P1P2_OFF,%a0
        moveq   #0,%d6
        bsr.w   dial
        jmp     0x40037be4

| dial: a0 = the Part byte, d6 = kind, fp / d4 as above -> d6 = the value
| to draw: a held scene's lock, else (with PLOCKS P2 in the remix) a held
| step's page-2 lock, else the Part byte. A held scene's lock also sets bit
| 0 of a1, the flags stock passes to the dial renderer (0x400479b4): the
| value area inverted and the number kept, as a page-1 scene lock draws.
| a1 is set before both sites and read only by that call (0x4003787c,
| 0x40037c18). Keeps everything but d6, a0 and a1 bit 0.
dial:   moveq   #0,%d0
        moveb   %a0@,%d0
        tstl    SCENE_HELD
        beq.w   dnoscene
        lea     %sp@(-32),%sp
        movem.l %d1-%d5/%a1/%a4/%a5,%sp@
        movel   %d0,%d3                | the knob, the fallback
        movel   %a6,%d0
        movel   #PART_STRIDE,%d1
        divu.l  %d1,%d0                | d0 = part
        movel   %d0,%d5
        mulu.l  %d1,%d0
        movel   %a6,%d1
        subl    %d0,%d1
        moveq   #30,%d0
        divu.l  %d0,%d1                | d1 = track
        movel   DBPTR,%d0
        movel   #PART_STRIDE,%d2
        mulu.l  %d5,%d2
        addl    %d2,%d0
        moveal  %d0,%a4                | a4 = the part's window
        addil   #SEL_OFF,%d0
        moveal  %d0,%a1
        movel   SCENE_HELD,%d0
        cmpil   #1,%d0
        beq.s   dselA
        addql   #1,%a1
dselA:  moveq   #0,%d0
        moveb   %a1@,%d0               | the held scene
        cmpil   #15,%d0
        bhi.s   dnone
        lsll    #8,%d0
        addl    %a4,%d0
        addil   #CELL0,%d0
        moveal  %d0,%a4                | a4 = its cell 0
        movel   %d1,%d0
        lsll    #4,%d0
        orl     %d4,%d0
        tstl    %d6
        bne.s   db1
        addql   #8,%d0                 | d0 = track<<4 | fx1<<3 | slot2
db1:    bsr.w   cfind
        movel   %a5,%d0
        beq.s   dnone
        moveq   #0,%d3
        moveb   %a5@(1),%d3
        moveq   #1,%d0
        orl     %d0,%sp@(20)           | the saved a1: highlighted
dnone:  movel   %d3,%d0
        movem.l %sp@,%d1-%d5/%a1/%a4/%a5
        lea     %sp@(32),%sp
dnoscene:
        .if     PLOCKS
        jsr     plk_dial               | PLOCKS P2: a held step's page-2 lock
        .endif
dknob:  movel   %d0,%d6
        rts

| --------------------------------------------------------- SETUP redraw ----
| The FX1 / FX2 SETUP window is a popup that stock's page redraw
| (0x4004d948) and the slots' redraw flags do not reach: with a scene held
| its dials kept the Part's look until the window next drew itself (on the
| key's release). The window is drawn again where stock redraws the page:
| a lock turned or removed (the editor's tail), a SCENE key's hold event
| (0x40054c80 A, 0x40054c5c B: the lock view on) and its release
| (0x40054ca4: off). PLOCKS P2 refreshes the same window for held trigs
| (plk_refresh_setup); the checks are the same.
        .set    MIDITRK,    0x80000012      | long: nonzero on a MIDI track
        .globl  scene_draw, scene_release_draw

| scene_draw: the SCENE hold's `jsr 0x4004d948(-1); addql #4,%sp`, then the
| window. sp@(4) = stock's -1.
scene_draw:
        movel   %sp@(4),%sp@-
        jsr     0x4004d948
        addql   #4,%sp
        bsr.w   setup_refresh
        movel   %sp@,%sp@(4)           | the displaced addql #4,%sp
        addql   #4,%sp
        rts

| scene_release_draw: the release's `jsr 0x4004d948(-1); jsr 0x400418e0`
| (both with the -1 at sp@(4); stock pops it after), then the window.
scene_release_draw:
        movel   %sp@(4),%sp@-
        jsr     0x4004d948
        addql   #4,%sp
        movel   %sp@(4),%sp@-
        jsr     0x400418e0
        addql   #4,%sp
        bra.w   setup_refresh

| setup_refresh: the open FX1 or FX2 SETUP window's own draw (the
| descriptor's callback at +44), on an audio track, only when the shared
| popup object is that window (open flag, SETUP geometry). Keeps d0, d1,
| a0, a1; the callback keeps the rest (C ABI).
setup_refresh:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0-%a1,%sp@
        tstl    MIDITRK
        bne.s   srdone
        movel   PAGEKIND,%d0
        subql   #3,%d0
        cmpil   #1,%d0
        bhi.s   srdone
        lea     0x400bc25a,%a1        | FX1 SETUP descriptor
        tstl    %d0
        beq.s   srwin
        lea     0x400bc484,%a1        | FX2 SETUP descriptor
srwin:  movel   %a1@(8),%d0           | its window object
        beq.s   srdone
        cmpl    WINDOW,%d0
        bne.s   srdone
        moveal  %d0,%a0
        movel   %a0@(32),%d0
        btst    #5,%d0
        beq.s   srdone                | closed
        movel   %a0@(8),%d0
        cmpil   #7,%d0
        bne.s   srdone
        tstl    %a0@(12)
        bne.s   srdone
        movel   %a0@(24),%d0
        cmpil   #0xf4,%d0
        bne.s   srdone
        movel   %a0@(40),%d0
        cmpil   #0x40,%d0
        bne.s   srdone                | the shared object is another popup's
        moveal  %a1@(44),%a0          | the window's draw
        movel   %a0,%d0
        beq.s   srdone
        jsr     %a0@
srdone: movem.l %sp@,%d0-%d1/%a0-%a1
        lea     %sp@(16),%sp
        rts

| The cache: 8 rows of 36 -- key (bank, part, scene A, scene B), then the
| FX2 A locks (6), FX2 B (6), FX1 A (6), FX1 B (6), selector address (4), locked slots (4).
| A key of -1 never matches. A bank of 0xff is skipped before the compare.
| The row lives in .text because the
| depacked window is RAM, and a .data section would cost an 8 KB boundary.
        .align  4
PUSHOP: .long   0                      | edit's caller: 0 a turn, 1 a knob's press, 2 its release
PUSHK:  .long   0                      | the code of the knob push taken here, 0 none
P2W:    .fill   8*36,1,0xff
