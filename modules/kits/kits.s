| KITS -- 255 Kits per project; a Kit is a saved Part.
|
| The stock Part engine is untouched: four working Part slots per bank, the
| pattern's Part byte (+0x8e57) names one of them, the sequencer and the
| frame ISR apply it. KITS keeps a library of 255 Parts (KLIB) and, per
| pattern, the Kit it plays (ASSIGN). Before a pattern is scheduled its
| Kit is copied into one of its bank's slots that no engine track names,
| and the pattern's Part byte is pointed at that slot. RESID says which Kit
| each of the 64 slots holds.
|
| * Staging: the schedule routine 0x400a0570 (every pattern request: the
|   panel, chains' first entry, program change, the project load, the
|   arranger) and the chain append 0x4009c634 (each later chain entry; the
|   switch at 0x400a4534 queues those without the schedule routine). Task
|   context only: a request with an interrupt level set (the arranger and
|   repeat publishers run in the tick) is counted (CNT_ISR) and plays what
|   is resident.
| * A slot is free when no engine track byte (0x8000182a/0x80001832) names
|   it while the transport runs, no queued or chained pattern's Part byte
|   names it, and its working Part is the Kit RESID names for it, or, with
|   no Kit there, the stock default Part (a NEW PROJECT's slots). No free
|   slot: counted (CNT_NOSLOT), the pattern plays what is resident.
| * LOAD KIT writes the Kit into the saved Part and runs the stock Part
|   Reload 0x4004aab4 on it (working copy, CS1 copy, engine apply, machine
|   transitions). SAVE KIT runs the stock Part Save 0x4004a908; its tail
|   (0x4004a9c4) copies the saved Part into the slot's Kit, so a plain Part
|   Save and SAVE ALL update the resident Kits too. FUNC+CUE is stock Part
|   Reload and reloads the Kit.
| * Files: kits.work / kits.strd in the project directory, the .bss image
|   KIMG as it is (header, ASSIGN, VALID, RESID, KLIB). Written where stock
|   writes the banks (0x400917c8) and on SAVE PROJECT (0x4008ee74), read at
|   the project load (0x40090504) and at the power-up's bank load
|   (0x400905d4, the first after boot). No kits.work: Em's kits3a/b.work
|   are imported when present, else the stock Parts migrate (kit =
|   bank*4 + part).
| * kitsedit.work / kitsedit.strd beside them: the edit pool (write_pool),
|   written with kits.work when the pool changed and on SAVE PROJECT, read
|   after a kits.work that was accepted.
| * CS1 keeps RESID and ASSIGN over a power-off (KCS1A, KCS1B), with the
|   name of the project they belong to: another project's are not used.
| * Every image with MIDI SCENES keeps a Kit's bus settings (R_AX), with
|   AUX CONTROL or without it, so a project can move between them.
|
| No `illegal`; a refused or failed step takes the stock path and counts.

        .set    BLOB,       0x400e21e0
        .set    BSTRIDE,    0x9b340
        .set    PSTRIDE,    0x8ed8
        .set    PARTSZ,     0x18b2
        .set    WORKOFF,    0x8ed80         | bank: working Parts
        .set    SAVEDOFF,   0x9504a         | bank: saved Parts
        .set    MODBITS,    0x95048         | bank byte: bit p = Part p unsaved
        .set    SVALID,     0x9b312         | bank bytes: Part p has a saved copy
        .set    PNAMES,     0x9b316         | bank: Part names, 7 B each
        .set    BDIRTY,     0x9b332         | bank long: written by the bank writer
        .set    PBYTE,      0x8e57          | pattern: its Part
        .set    CS1_WORK,   0x100a4ece      | the current bank's copies in CS1
        .set    CS1_SAVED,  0x100ab196
        .set    CS1_MOD,    0x100b145e
        .set    CS1_SVALID, 0x100b145f
        .set    CS1_PTN,    0x1001614e
        .set    CS1_NAMES,  0x100b1463      | the Part names, 7 B each
        .set    GDIRTY,     0x100f8598
        .set    CUR_BANK,   0x80000002
        .set    CUR_PART,   0x80000003
        .set    CUR_PTN,    0x80000004
        .set    TRK_BANK,   0x8000182a
        .set    TRK_PART,   0x80001832
        .set    SCHED,      0x800065b8      | long: 1 while the sequencer queues
        .set    Q_BANK,     0x800065bf
        .set    Q_PTN,      0x800065c0
        .set    P_BANK,     0x800065bd      | the playing pattern
        .set    CHAINED,    0x80006546
        .set    CHAIN_N,    0x8000654e
        .set    CHAIN,      0x80006552      | longs, pattern in the low byte
        .set    MEMCPY,     0x40020898      | (dst, src, n)
        .set    DIRTYEV,    0x40027e00      | stock's edited-state refresh
        .set    HASCONT,    0x4009a464      | (pattern, bank) -> nonzero
        .set    P_SAVE,     0x4004a908      | (part): working -> saved
        .set    P_RELOAD,   0x4004aab4      | (part): saved -> working, applied
        .set    P_SET,      0x4004a8a4      | (part): current pattern's Part, applied
        .set    PART_INIT,  0x40005638      | (part): the default Part (Part Clear's, 0x4004a9fe)
        .set    P_VALID,    0x40002318      | (part): stock's Part validator, every page byte into its count
        .set    PUSHED,     0x4003171c      | (key) -> nonzero while held
        .set    KLVLPUSH,   0x3e            | LEVEL's push switch
        .set    KFUNC,      0x2d
        .set    NOTIFY,     0x4005a2b8      | (str, ticks)
        .set    M_OPEN,     0x4006d94c      | (count, sel, &sel, labels, callbacks)
        .set    M_OBJ,      0x460e5e30      | long: the open callback menu
        .set    M_CBS,      0x460e5e28      | long: its callbacks, stored by M_OPEN
        .set    M_STATE,    0x460e5e38      | its scroll state
        .set    M_DOWN,     0x4007eca4      | (&state): one row down
        .set    M_UP,       0x4007ec7c      | (&state): one row up
        .set    CTL_DISP,   0x40031944      | (control, delta): the encoders' dispatch
        .set    M_CLOSE,    0x4006d754
        .set    T_OPEN,     0x4007e664      | (max, title, buffer, 1, done(confirmed))
        .set    T_OBJ,      0x460e7612
        .set    T_DONE,     0x460e761a      | long: the open editor's done callback
        .set    T_CANCEL,   0x4007d950      | closes the editor, done(0)
        .set    SPRINTF,    0x40013a08
        .set    F_OPEN,     0x40016864      | (fo, path, mode, buffer, size)
        .set    F_READ,     0x40016564      | (fo, dst, n) -> 1
        .set    F_WRITE,    0x400166b8      | (fo, src, n) -> 1
        .set    F_CLOSE,    0x4001677c      | (fo)
        .set    F_COPY,     0x40016388      | (dst, src, 0)
        .set    PROJDIR,    0x40025230      | (0, 0) -> the project directory
        .set    IOB_LEN,    0x1000
        .set    NKITS,      256             | records in kits.work
        .set    NUSE,       255             | Kits 1-255: index 255 (0xff) is "no Kit" in ASSIGN and RESID
        .set    NEDIT,      64              | the edit pool: edited Parts of Kits whose slot was taken
        .include "remix.inc"            | MSCKIT, SCKIT (manifest.kits_inc)
        .set    REC1,       6338            | name 8, flags 4, reserved 4 (with SCKIT the Part scale), payload
        .set    R_MSC,      REC1            | with MIDI SCENES: the Part's lock table (4,096 B) follows
        .set    REC2,       REC1+4096
        .set    AXSZ,       416             | AUX CONTROL's Part record: 32 B of values, 384 B of scene locks
        .set    R_AX,       REC2            | the Part's bus controls and locks follow, carried without AUX CONTROL too
        .set    REC3,       REC2+AXSZ
        .set    R_NT,       REC3            | with MACHINE ARP (NTKIT): each track's chord and arp, and the Kit's sixteen
        .set    NTSZ,       324             | chords (modules/machine-arp/arp.h ArPart), after them. All zeros: none kept
        .if     MSCKIT
        .set    REC,        REC3+NTSZ*NTKIT
        .else
        .set    REC,        REC1
        .endif
        .set    R_PAY,      16
        .set    HDR_LEN,    64
        .set    O_ASSIGN,   HDR_LEN
        .set    O_VALID,    O_ASSIGN+256
        .set    O_RESID,    O_VALID+32
        .set    O_LIB,      O_RESID+64
        .set    IMG_LEN,    O_LIB+NKITS*REC
        .set    IMG1_LEN,   O_LIB+NKITS*REC1
        .set    IMG2_LEN,   O_LIB+NKITS*REC2
        .set    IMG3_LEN,   O_LIB+NKITS*REC3
        .set    MAGIC,      0x4b495453      | 'KITS'
        .set    EMAGIC,     0x4b544544      | 'KTED': kitsedit.work
        .set    EVERSION,   1
        .set    EHDR_LEN,   16
        .set    FLAGS,      KIMG+16         | header word: unused, zero in a new library
        .set    BUSMARK,    KIMG+20         | header, 64 bits: slots given a Kit by an image without AUX CONTROL
        .set    LROWS,      NUSE+1         | UNDO KIT (LOAD) or SAVE ALL KITS (SAVE), the Kits
        .set    CLIPBUF,    0x460c8122      | stock's clipboard
        .set    UNDOBUF,    0x460bf218      | stock's undo buffer
        .set    M_ROW,      0x460e5e40      | long: the open list's cursor
        .set    M_REDRAW,   0x4006d784      | the open list's draw
        .set    M_SETUP,    0x4007ec60      | (&state, visible, count)
        .set    W_NEW,      0x4005829c      | (w, h, x, y, style, close) -> window
        .set    W_TITLE,    0x400570b8      | (window, title, 0): a style-1 window's title
        .set    W_SHOW,     0x40031494      | (0x400ce0c4), as the stock list's open
        .set    TXT_W,      0x40012f30      | (font, -1, text) -> width
        .set    DRAWSTR,    0x40012bd8      | (font, surface, x, y, mode, text)
        .set    INVERT,     0x40012254      | (surface, x1, y1, x2, y2, -1)
        .set    S_CLEAR,    0x4003567c      | (surface): a titled window's body cleared
        .set    FONT,       0x400ba876
        .set    M_SCROLL,   0x460e5e38      | the open list's first row shown
        .set    M_VIS,      0x460e5e44      | its rows shown
        .set    M_COUNT,    0x460e5e48      | its rows
        .set    M_LABELS,   0x460e5e2c      | its labels
        .set    M_SELP,     0x460e5e34      | its &sel
        .set    LTITLE,     10              | the title band: rows start this far below the stock list's
        .set    LVIS,       4               | rows shown, as the stock list
        .set    M_SETSEL,   0x4007edb0      | (&state, sel): cursor and scroll window
        .set    REQUEST,    0x400a1030      | (bank, pattern): the pattern request
        .set    PTN_USED,   0x460d173e      | nonzero: PTN's release opens no SELECT PATTERN
        .set    KSTOP,      0x27
        .set    KPTN,       0x2e
        .if     MSCKIT
        .set    VERSION,    3+NTKIT         | written as version 3 while no Kit has notes, 2 while none has bus settings either (write_kits)
        .else
        .set    VERSION,    1
        .endif
        .set    KCS1A,      0x100f85a0      | CS1: magic, RESID, sum (72 B)
        .set    KCS1B,      0x100ffe00      | CS1: ASSIGN (256 B)
        .set    CS1MAGIC,   0x4b435332      | 'KCS2': the sum includes the project's name (cs1_tag)
        .set    CS1OLD,     0x4b435331      | 'KCS1': it does not
        .set    SETPATH,    0x100f8480      | the set's path and the project's name, as PROJDIR reads them
        .set    PROJNAME,   0x100f8378
        .set    V3_REC,     0x1a00          | Em's v3 record
        .set    V3_RECS,    0x600

        .text
        .globl  kits_sched, kits_chain
        .globl  kits_st_loadall_pre, kits_st_loadall_post, kits_st_loadmask_pre
        .globl  kits_st_loadmask_post, kits_st_newproj, kits_st_bankw_post
        .globl  kits_st_pstore_pre, kits_st_pstore_post, kits_st_preload_post
        .globl  kits_st_partsaved, kits_st_partclear, kits_st_answer
        .extern store_refuse
        .globl  kits_partkey, kits_savekey, kits_mkisave, kits_funcyes, kits_level
        .globl  kits_lcopy, kits_lpaste, kits_lclear, kits_pcopy, kits_psnap, kits_pstore_ptn
        .globl  kits_fright, kits_ptrig, kits_status, kits_freload
        .globl  kits_bootblank, kits_ldraw, k_draw
        .globl  KIMG, KSTATE, kits_stage, kits_load_current, kits_save_current

| ============================================================ the hooks ====

| 0x400a0570 (bank, pattern, ...): the schedule routine's entry.
kits_sched:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0-%a1,%sp@
        movel   %sp@(16+4),%d0
        movel   %sp@(16+8),%d1
        bsr.w   stage_req
        movem.l %sp@,%d0-%d1/%a0-%a1
        lea     %sp@(16),%sp
        lea     %sp@(-20),%sp           | displaced
        moveml  %d2-%d6,%sp@
        jmp     0x400a0578

| 0x4009c634 (pattern): the chain append; the chain is the queued bank's.
kits_chain:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0-%a1,%sp@
        moveb   Q_BANK,%d0
        extb.l  %d0
        bpl.s   1f
        moveb   P_BANK,%d0
        extb.l  %d0
1:      movel   %sp@(16+4),%d1
        bsr.w   stage_req
        movem.l %sp@,%d0-%d1/%a0-%a1
        lea     %sp@(16),%sp
        movel   %d2,%sp@-               | displaced
        movel   %sp@(8),%d2
        jmp     0x4009c63a

| The STORE module (modules/store) owns the stock file and Part sites and
| calls these at its events. A handler may clobber every register; d0, d1,
| d2 carry the event's arguments (modules/store/store.s).

| loadall: the project load's bank load (0x40090504). The library first;
| the migration, the import and the current pattern's Kit after every bank
| is in RAM.
kits_st_loadall_pre:
        bsr.w   kinit
        clrl    READY
        bra.w   read_project

kits_st_loadall_post:
        moveq   #0,%d0                  | no CS1 copy: a load from the menu
        bra.w   post_load

| loadmask: a masked bank load (0x400905d4; d1 = the mask, d2 = the return
| address), told apart by where it returns to (measured under the port,
| OCTABAM89_setgate):
|   0x400853de  LOAD PROJECT, every bank: the project's Kits (LM_MODE 1)
|   0x40084d66  every bank but the current one, the current from CS1: the
|               power-up's load when no project has been loaded since boot
|               (2: the Kits, RESID and ASSIGN from CS1), else the one that
|               follows a LOAD PROJECT (3)
|   any other   (3) banks reloaded from their files
| In 3 the masked banks' slots hold their files' Parts, which KITS knows
| only right after a LOAD PROJECT (JUSTLOADED); otherwise they are
| forgotten and restaged at their next schedule.
kits_st_loadmask_pre:
        movel   %d2,%d0
        movel   %d1,%d5
        moveq   #1,%d1
        cmpil   #0x400853de,%d0
        beq.s   1f
        moveq   #3,%d1
        cmpil   #0x40084d66,%d0
        bne.s   1f
        movel   KMAGIC,%d0
        cmpil   #MAGIC,%d0
        beq.s   1f
        moveq   #2,%d1
1:      movel   %d1,LM_MODE
        subql   #3,%d1
        beq.s   5f
        bsr.w   kinit
        clrl    READY
        clrl    JUSTLOADED
        bra.w   read_project
5:      tstl    JUSTLOADED
        beq.s   6f
        clrl    JUSTLOADED
        rts
6:      moveq   #0,%d3
        movew   %d5,%d3                 | the mask
        moveq   #0,%d4
3:      btst    %d4,%d3
        beq.s   4f
        movel   %d4,%d0
        bsr.w   forget_bank
4:      addql   #1,%d4
        cmpil   #16,%d4
        bne.s   3b
        bra.w   cs1_save

kits_st_loadmask_post:
        movel   LM_MODE,%d1
        subql   #3,%d1
        beq.s   1f
        addql   #3,%d1
        moveq   #0,%d0
        subql   #2,%d1
        bne.s   2f
        moveq   #1,%d0                  | the power-up: CS1's RESID and ASSIGN win
2:      bra.w   post_load
1:      rts

| newproj (0x400909d8): a new, empty project: an empty library.
kits_st_newproj:
        bsr.w   kinit
        bsr.w   lib_empty
        moveq   #1,%d0
        movel   %d0,READY
        movel   %d0,KDIRTY
        clrl    NOWRITE
        bra.w   cs1_save

| bootblank (0x4001fb80): the early boot's blank path (an invalid or wiped
| CS1, EMPTY RESET, demo mode) never runs the new-project store event, so
| the stock blank project leaves KITS uninitialised and PART falls to the
| stock Part window. The boot's blank project is a KITS project: the empty
| library, READY from the first screen.
kits_bootblank:
        jsr     0x40025848           | displaced: the stock blank-project init
        bsr.w   kits_st_newproj      | the store event this path never fires
        jmp     0x4001fb86           | the instruction after the call

| bankw_post: after the bank writer (background save, save-as, new project,
| SAVE PROJECT): kits.work when a Kit or an assignment changed.
| kitsedit.work when the pool changed.
kits_st_bankw_post:
        bsr.s   cs1_name
        bsr.w   write_if_dirty
        bra.w   pool_if_dirty

| cs1_name: a save under another name leaves CS1's copy named for the old
| project: written again.
cs1_name:
        tstl    READY
        beq.s   1f
        tstl    NOWRITE
        beq.w   cs1_save
1:      rts

| pstore_pre / pstore_post: the project store (.work -> .strd). kits.work
| and kitsedit.work first (the pool whether or not it changed, so the
| .strd copy is this save's), then their .strd copies.
kits_st_pstore_pre:
        bsr.w   write_if_dirty
        bra.w   pool_write

kits_st_pstore_post:
        tstl    READY
        beq.s   1f
        tstl    NOWRITE
        bne.s   1f
        lea     FMT_STRD,%a0
        lea     FMT_WORK,%a1
        bsr.w   copy
        lea     FMT_ESTRD,%a0
        lea     FMT_EWORK,%a1
        bra.w   copy
1:      rts

| preload_post: the project reload (.strd -> .work): kits.strd back, read;
| then kitsedit.strd back and read, the pool as it was at the save (no
| kitsedit.strd: the pool empty, written).
kits_st_preload_post:
        tstl    READY
        beq.s   1f
        lea     FMT_WORK,%a0
        lea     FMT_STRD,%a1
        bsr.w   copy
        tstl    %d0
        bmi.s   1f
        bsr.w   read_kits
        tstl    %d0
        bne.s   1f
        clrl    KDIRTY
        .if     MSCKIT
        bsr.w   bus_sync
        .endif
        bsr.w   ed_clear
        lea     FMT_EWORK,%a0
        lea     FMT_ESTRD,%a1
        bsr.w   copy
        tstl    %d0
        bmi.s   2f
        bsr.w   read_pool
        bra.w   cs1_save
2:      bsr.w   write_pool
        bra.w   cs1_save
1:      rts

| partsaved (d0 = the part, the current bank): the stock Part Save's tail.
| The saved Part goes into the slot's Kit (a Part Clear ends here too: the
| slot then holds no Kit).
kits_st_partsaved:
        movel   %d0,%d4
        tstl    READY
        beq.w   9f
        moveq   #0,%d2
        moveb   CUR_BANK,%d2
        lsll    #2,%d2
        andil   #3,%d4
        addl    %d4,%d2                 | d2 = the slot
        lea     KIMG+O_RESID,%a2
        tstl    CLEARING
        beq.s   1f
        clrl    CLEARING
        moveq   #-1,%d0
        moveb   %d0,%a2@(0,%d2:l)
        .if     MSCKIT
        .if     !AXKIT
        movel   %d2,%d0
        bsr.w   kax_at
        moveal  %a1,%a0
        bsr.w   ax_kit_blank
        .endif
        .endif
        bra.w   cs1_save
1:      moveq   #0,%d3
        moveb   %a2@(0,%d2:l),%d3       | d3 = the Kit
        cmpil   #0xff,%d3
        beq.s   9f
        movel   %d3,%d0                 | the Kit's other copies: d2 = this slot
        movel   %d2,%d1
        bsr.w   others_mark
        movel   %d3,%d0
        bsr.w   kit_at                  | a0 = the record
        moveal  %a0,%a3
        movel   %d4,%d0
        bsr.w   saved_at                | a0 = the saved Part
        pea     PARTSZ
        movel   %a0,%sp@-
        pea     %a3@(R_PAY)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        .if     SCKIT
        moveal  %a3,%a0                 | the Part scale with it
        movel   %d2,%d1
        jsr     sc_kit_put
        .endif
        .if     MSCKIT
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        movel   %d4,%d1
        bsr.w   kmsc_s2k
        .endif
        movel   %d3,%d0
        bsr.w   set_valid
        movel   %d3,%d0
        bsr.w   others_refresh
        moveq   #1,%d0
        movel   %d0,KDIRTY
        KITS_CLIENT_SAVE
9:      rts

| partclear: the stock Part Clear's entry; it ends in Part Save.
kits_st_partclear:
        moveq   #1,%d0
        movel   %d0,CLEARING
        rts

| 0x4002e7b8: the PART key (MKII; FUNC+MIDI on the MKI): LOAD KIT.
kits_partkey:
        tstl    READY
        bne.s   1f
        tstl    0x460d1060              | displaced: the stock PART window
        jmp     0x4002e7be
1:      bsr.w   paste_clone             | MKI FUNC+PASTE+MIDI
        tstl    %d0
        bne.s   2f
        bra.w   load_menu
2:      rts

| 0x4002dc9c: the Part edit menu (MKII FUNC+PART): SAVE KIT.
kits_savekey:
        tstl    READY
        bne.s   1f
        mvzb    0x100b14cf,%d0          | displaced
        jmp     0x4002dca2
1:      bsr.w   paste_clone             | MKII FUNC+PASTE+PART
        tstl    %d0
        bne.s   2f
        bra.w   save_menu
2:      rts

| 0x40058a64: the MKI FUNC+BANK dispatch. With the LOAD KIT list open:
| SAVE KIT in its place (Octakit's FUNC+MIDI, then FUNC+BANK); with the
| SAVE KIT list open: closed; with the Kit name editor open: cancelled.
| Anywhere else the stock dispatch (PATTERN SETTINGS on the main screen).
| The open list is KITS' when the callbacks M_OPEN stored are CBTAB; MOWN
| is the one opened last, so that one. The editor is KITS' when its done
| callback is save_named.
kits_mkisave:
        tstl    READY
        beq.s   9f
        tstl    T_OBJ
        beq.s   2f
        movel   T_DONE,%d0
        cmpil   #save_named,%d0
        bne.s   9f
        jmp     T_CANCEL                | done(0): nothing saved
2:      tstl    M_OBJ
        beq.s   9f
        movel   M_CBS,%d0
        cmpil   #CBTAB,%d0
        bne.s   9f
        movel   MOWN,%d0
        subql   #1,%d0
        bne.s   1f
        jsr     M_CLOSE                 | LOAD KIT: M_OBJ is clear after it
1:      bra.w   save_menu
9:      movel   %d3,%sp@-               | displaced
        movel   %d2,%sp@-
        movel   %sp@(12),%d3
        jmp     0x40058a6c

| 0x40061e00 (jsr CTL_DISP, control, delta): an encoder turn. With a KITS
| list open, LEVEL (control 6) moves its cursor a row per detent
| (Octakit's LEVEL scroll), seven with FUNC held or LEVEL pushed (stock's
| sample slot list turns 7 rows a detent with its encoder pushed,
| 0x4003ab1c); else the stock dispatch.
kits_level:
        moveq   #6,%d0
        cmpl    %sp@(4),%d0
        bne.w   9f
        tstl    READY
        beq.w   9f
        tstl    M_OBJ
        beq.w   9f
        movel   M_CBS,%d0
        cmpil   #CBTAB,%d0
        bne.w   9f
        movel   %d2,%sp@-
        movel   %sp@(12),%d2            | the delta, signed detents
        beq.s   8f
        pea     KFUNC                   | FUNC held, or LEVEL pushed (the sample
        jsr     PUSHED                  | slot list's push-and-turn): 7 rows a
        addql   #4,%sp                  | detent
        tstl    %d0
        bne.s   4f
        pea     KLVLPUSH
        jsr     PUSHED
        addql   #4,%sp
        tstl    %d0
        beq.s   5f
4:      movel   %d2,%d0
        lsll    #3,%d0
        subl    %d2,%d0
        movel   %d0,%d2
5:      tstl    %d2
        bpl.s   2f
        negl    %d2
1:      pea     M_STATE
        jsr     M_UP
        addql   #4,%sp
        subql   #1,%d2
        bne.s   1b
        bra.s   3f
2:      pea     M_STATE
        jsr     M_DOWN
        addql   #4,%sp
        subql   #1,%d2
        bne.s   2b
3:      jsr     M_REDRAW
8:      movel   %sp@+,%d2
        rts
9:      jmp     CTL_DISP

| 0x4005e3d8 (key, pressed): FUNC+YES. With the SAVE KIT list open, the
| row under the cursor is saved now under its Kit's name (Octakit's
| FUNC+PART+YES quick save). With the LOAD KIT list open it does nothing
| but say so: stock's FUNC+YES (ARM ALL) is not for an open list, and
| the two lists look alike. Either way its release is swallowed with it.
| The open list is KITS' when its callbacks are CBTAB (MOWN alone outlives
| a close by NO).
kits_funcyes:
        tstl    SWALLOW
        beq.s   1f
        tstl    %sp@(8)
        bne.s   1f
        clrl    SWALLOW
        rts
1:      tstl    READY
        beq.s   9f
        tstl    M_OBJ
        beq.s   9f
        movel   M_CBS,%d0
        cmpil   #CBTAB,%d0
        bne.s   9f
        tstl    %sp@(8)
        beq.s   9f
        moveq   #1,%d0
        movel   %d0,SWALLOW
        movel   MOWN,%d0
        subql   #2,%d0
        beq.s   3f
        lea     T_FYLOAD,%a0            | LOAD KIT: nothing armed, nothing saved
        bra.w   toast
3:      clrl    MOWN
        movel   0x460e5e40,%d0          | the list's cursor
        subql   #1,%d0                  | row 0 SAVE ALL KITS
        movel   %d0,SAVEK
        jsr     M_CLOSE
        movel   SAVEK,%d0
        bmi.w   save_all
        cmpil   #NUSE,%d0
        bcc.s   2f
        suba.l  %a0,%a0
        bsr.w   kits_save_current
        pea     0x30
        pea     T_SAVED
        jsr     NOTIFY
        addql   #8,%sp
2:      rts
9:      lea     %sp@(-12),%sp           | displaced
        moveml  %d2-%d4,%sp@
        jmp     0x4005e3e0

| ============================================================ Phase 2 ======

| list_kit -> d0: the Kit under the open KITS list's cursor; -1 no KITS
| list is open; -2 a KITS list is open on a row that is no Kit (row 0).
list_kit:
        moveq   #-1,%d0
        tstl    READY
        beq.s   9f
        tstl    M_OBJ
        beq.s   9f
        movel   MOWN,%d1
        beq.s   9f
        movel   M_ROW,%d0
        subql   #1,%d0                  | row 0: UNDO KIT or SAVE ALL KITS
        cmpil   #NUSE,%d0
        bcs.s   9f
        moveq   #-2,%d0
9:      rts

| relist: the open list's rows again, drawn.
relist:
        moveq   #0,%d0
        movel   MOWN,%d1
        subql   #1,%d1
        bne.s   1f
        moveq   #1,%d0
1:      bsr.w   labels
        jsr     M_REDRAW
        moveq   #1,%d0
        movel   %d0,0x46c7c72c
        rts

| toast: a0 = text
toast:  pea     0x30
        movel   %a0,%sp@-
        jsr     NOTIFY
        addql   #8,%sp
        rts

| 0x40060f34 / 0x40060db0 / 0x40060eb4 (key, pressed): FUNC+REC, +STOP,
| +PLAY. With a KITS list open: copy, paste, clear the Kit under the
| cursor; a paste or a clear repeated on the same Kit undoes it. Both the
| press and the release are the list's then.
kits_lcopy:
        moveq   #0,%d0
        bsr.w   inactive_op
        tstl    %d0
        beq.s   1f
        rts
1:      bsr.w   list_kit
        tstl    %d0
        bpl.s   3f
        addql   #1,%d0
        bne.s   2f
        movel   %d3,%sp@-               | displaced
        movel   %d2,%sp@-
        movel   %sp@(12),%d3
        jmp     0x40060f3c
3:      tstl    %sp@(8)
        beq.s   2f
        movel   %d0,%sp@-               | the Kit under the cursor
        bsr.w   clip_kit                | its live Part when it is the current one
        movel   %sp@+,%d1
        tstl    %d0
        beq.s   4f                      | nothing to copy: the old copy stays
        movel   %d1,KCLIP
        KITS_CLIENT_CLIP
        moveq   #1,%d0
        movel   %d0,KCLIP_SET
        clrl    KUNDO_OP                | a new copy: the next paste pastes
        lea     T_COPIED,%a0
        bra.w   toast
4:      lea     T_EMPTY,%a0
        bra.w   toast
2:      rts

kits_lpaste:
        moveq   #1,%d0
        bsr.w   inactive_op
        tstl    %d0
        beq.s   1f
        rts
1:      bsr.w   list_kit
        tstl    %d0
        bpl.s   3f
        addql   #1,%d0
        bne.s   2f
        movel   %d3,%sp@-               | displaced
        movel   %d2,%sp@-
        movel   %sp@(12),%d3
        jmp     0x40060db8
3:      tstl    %sp@(8)
        beq.s   2f
        moveq   #1,%d1
        bra.w   list_op
2:      rts

kits_lclear:
        moveq   #2,%d0
        bsr.w   inactive_op
        tstl    %d0
        beq.s   1f
        rts
1:      bsr.w   list_kit
        tstl    %d0
        bpl.s   3f
        addql   #1,%d0
        bne.s   2f
        movel   %d3,%sp@-               | displaced
        movel   %d2,%sp@-
        movel   %sp@(12),%d3
        jmp     0x40060ebc
3:      tstl    %sp@(8)
        beq.s   2f
        moveq   #2,%d1
        bra.w   list_op
2:      rts

| list_op: d0 = Kit, d1 = 1 paste, 2 clear. The same op on the same Kit
| again restores what it replaced.
list_op:
        lea     %sp@(-24),%sp
        movem.l %d2-%d5/%a2-%a3,%sp@
        movel   %d0,%d4
        movel   %d1,%d5
        cmpl    KUNDO_OP,%d5
        bne.s   1f
        cmpl    KUNDO_K,%d4
        bne.s   1f
        bsr.w   kit_undo                | the undo
        lea     T_UNDONE,%a0
        bra.w   8f
1:      cmpil   #1,%d5
        bne.s   2f
        tstl    KCLIP_SET               | paste: a snapshot, onto any Kit
        beq.w   3f
        movel   KCLIP,%d0
        bmi.w   3f
2:      movel   %d4,%d0                 | the undo copy of the target
        bsr.w   kit_at
        lea     KUNDOREC,%a1
        movel   #REC,%d0
        bsr.w   bytecopy
        movel   %d4,%d0
        bsr.w   is_valid
        movel   %d0,KUNDO_VALID
        movel   %d5,KUNDO_OP
        movel   %d4,KUNDO_K
        KITS_CLIENT_EDIT
        cmpil   #1,%d5
        bne.s   4f
        movel   %d4,%d0                 | paste: the snapshot -> the target
        moveq   #64,%d1
        bsr.w   others_mark
        movel   %d4,%d0
        bsr.w   kit_at
        moveal  %a0,%a1
        lea     KCLIPREC,%a0
        movel   #REC,%d0
        bsr.w   bytecopy
        movel   %d4,%d0
        bsr.w   set_valid
        movel   %d4,%d0
        bsr.w   others_refresh
        lea     T_PASTED,%a0
        bra.s   7f
| clear: the Kit leaves the list (VALID) and its name goes, but its Part
| (and lock table) stays in the record: a slot RESID says holds it is
| still free while it equals that Part (slot_equal), and an edited one
| goes to the pool as any Kit's does. Forgetting the slots instead left
| them unknown, which no switch may overwrite (a bank where every slot is
| unknown and named loads no Kit again). Saving a Kit into the number
| writes the record whole; reading it back for a slot needs VALID.
4:      movel   %d4,%d0
        bsr.w   clr_valid
        movel   %d4,%d0
        bsr.w   kit_at
        clrl    %a0@                    | the name
        clrl    %a0@(4)
        lea     T_CLEARED,%a0
7:      moveq   #1,%d0
        movel   %d0,KDIRTY
8:      movel   %a0,%sp@-
        bsr.w   live_kit                | the current pattern's Kit: at once
        moveal  %sp@+,%a0
        bsr.w   toast
        bsr.w   cs1_save
        bsr.w   relist
        bra.s   9f
3:      lea     T_NOCOPY,%a0
        bsr.w   toast
9:      movem.l %sp@,%d2-%d5/%a2-%a3
        lea     %sp@(24),%sp
        rts

| live_kit: d4 = a Kit the list just pasted, cleared or undid. When it is
| the current pattern's Kit the current Part follows now: a valid Kit is
| loaded, an empty one is the stock Part Clear (1.40C's own result).
live_kit:
        moveq   #0,%d1
        moveb   CUR_PTN,%d1
        bsr.w   assign_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        cmpl    %d4,%d0
        bne.s   9f
        movel   %d4,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   2f
        movel   %d4,%d0
        bra.w   kits_load_current
2:      moveq   #0,%d0
        moveb   CUR_PART,%d0
        andil   #3,%d0
        movel   %d0,%sp@-
        jsr     0x4004a9d0              | the stock Part Clear; its tail marks the slot as no Kit
        addql   #4,%sp
        clrl    CLEARING
        bra.w   redraw
9:      rts

| redraw: the screen as stock's FUNC+CUE leaves it (0x4005e0a8..0x4005e0d8).
redraw:
        moveq   #1,%d0
        movel   %d0,0x46c7c72c
        moveq   #-1,%d0
        movel   %d0,%sp@-
        jsr     0x4004d948
        addql   #4,%sp
        jsr     0x40032208
        jsr     0x4004d640
        jsr     0x400486cc
        jsr     0x4006dbe8
        jsr     0x40077b00
        jsr     0x4002f2f8
        rts

| menu_follow: d0 = bank, d1 = the pattern just requested. With a KITS list
| open, its cursor goes to that pattern's Kit, one row down for UNDO KIT
| or SAVE ALL KITS (SAVE KIT with no Kit: the first empty one). Keeps d2-d7/a2-a6.
menu_follow:
        tstl    READY
        beq.w   9f
        tstl    M_OBJ
        beq.w   9f
        movel   M_CBS,%d2
        cmpil   #CBTAB,%d2
        bne.w   9f
        movel   MOWN,%d2
        beq.w   9f
        lea     %sp@(-20),%sp
        movem.l %d2-%d4,%sp@
        movel   %d0,%d4                 | d4 = bank
        andil   #15,%d1
        lsll    #4,%d0
        addl    %d1,%d0
        lea     KIMG+O_ASSIGN,%a0
        moveq   #0,%d2
        moveb   %a0@(0,%d0:l),%d2       | d2 = the requested pattern's Kit
        movel   MOWN,%d3
        cmpil   #NUSE,%d2
        bcs.s   1f
        cmpil   #2,%d3                  | none: SAVE -> the first empty Kit, LOAD -> 0
        bne.s   4f
        moveq   #0,%d2
2:      movel   %d2,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   1f
        addql   #1,%d2
        cmpil   #NUSE,%d2
        bne.s   2b
        moveq   #0,%d2
        bra.s   1f
4:      moveq   #-1,%d2                 | LOAD KIT -> row 0, UNDO KIT
1:      addql   #1,%d2                  | row 0: UNDO KIT or SAVE ALL KITS
        movel   %d2,MSEL
        movel   %d2,%sp@-
        pea     M_STATE
        jsr     M_SETSEL
        addql   #8,%sp
        bsr.w   relist
        movem.l %sp@,%d2-%d4
        lea     %sp@(20),%sp
9:      rts

| clip_kit: d0 = Kit -> d0 = 1 when KCLIPREC holds a snapshot of it. The
| live Part when the Kit is what the current pattern plays (ASSIGN) or what
| the current slot holds (RESID): it may carry edits no record has, and a
| cleared Kit (ASSIGN survives a clear) can still be copied from it. An
| empty Kit also copies the current Part when the slot holds no Kit (the
| SAVE KIT row an unsaved Part opens on). Any other: its record, when
| valid. 0: nothing to copy.
clip_kit:
        lea     %sp@(-28),%sp
        movem.l %d2-%d5/%a2-%a3,%sp@
        movel   %d0,%d4                 | d4 = Kit
        moveq   #0,%d1
        moveb   CUR_PTN,%d1
        bsr.w   assign_at
        moveq   #0,%d5
        moveb   %a0@,%d5                | d5 = ASSIGN
        bsr.w   cur_kit
        movel   %d0,%d3                 | d3 = RESID of the current slot
        cmpl    %d4,%d5
        beq.w   1f
        cmpl    %d4,%d3
        beq.w   1f
        movel   %d4,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   5f
        movel   %d4,%d0                 | another Kit: its record
        bsr.w   kit_at
        lea     KCLIPREC,%a1
        movel   #REC,%d0
        bsr.w   bytecopy
        moveq   #1,%d0
        bra.w   9f
5:      cmpil   #0xff,%d3               | no Kit on the current slot and none
        bne.w   8f                      | assigned: the unsaved Part is copyable
        cmpil   #0xff,%d5
        bne.w   8f
1:      lea     KCLIPREC,%a2            | the live Part -> the snapshot
        moveal  %a2,%a1
        moveq   #0,%d0
        movel   #REC/2,%d1
2:      movew   %d0,%a1@+
        subql   #1,%d1
        bne.s   2b
        movel   %d4,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   3f
        movel   %d4,%d0
        bsr.w   kit_at
        tstb    %a0@
        beq.s   3f
        moveq   #7,%d1                  | the Kit's name
4:      moveb   %a0@+,%a2@+
        subql   #1,%d1
        bpl.s   4b
        bra.s   6f
3:      lea     DEFNAME,%a0
        moveal  %a2,%a1
        moveq   #7,%d1
7:      moveb   %a0@+,%a1@+
        subql   #1,%d1
        bpl.s   7b
6:      lea     KCLIPREC,%a2
        clrb    %a2@(7)
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        bsr.w   bank_at
        addal   #WORKOFF,%a0
        moveq   #0,%d1
        moveb   CUR_PART,%d1
        andil   #3,%d1
        movel   #PARTSZ,%d0
        mulu.l  %d1,%d0
        addal   %d0,%a0
        pea     PARTSZ
        movel   %a0,%sp@-
        pea     %a2@(R_PAY)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        .if     MSCKIT
        lea     KCLIPREC,%a3
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        moveq   #0,%d1
        moveb   CUR_PART,%d1
        andil   #3,%d1
        bsr.w   kmsc_s2k
        .endif
        moveq   #1,%d0
        bra.s   9f
8:      moveq   #0,%d0
9:      movem.l %sp@,%d2-%d5/%a2-%a3
        lea     %sp@(28),%sp
        rts

| kit_undo: KUNDOREC and the Kit KUNDO_K trade places.
kit_undo:
        KITS_CLIENT_UNDO
        lea     %sp@(-12),%sp
        movem.l %d2-%d3/%a2,%sp@
        movel   KUNDO_K,%d2
        movel   %d2,%d0
        moveq   #64,%d1
        bsr.w   others_mark
        movel   %d2,%d0
        bsr.w   kit_at
        moveal  %a0,%a2
        lea     KUNDOREC,%a1
        movel   #REC/2,%d0
1:      movew   %a2@,%d1
        movew   %a1@,%a2@+
        movew   %d1,%a1@+
        subql   #1,%d0
        bne.s   1b
        movel   %d2,%d0
        bsr.w   is_valid
        movel   %d0,%d3
        movel   %d2,%d0
        bsr.w   clr_valid
        tstl    KUNDO_VALID
        beq.s   2f
        movel   %d2,%d0
        bsr.w   set_valid
2:      movel   %d3,KUNDO_VALID
        movel   %d2,%d0
        bsr.w   others_refresh
        moveq   #1,%d0
        movel   %d0,KDIRTY
        clrl    KUNDO_OP
        movem.l %sp@,%d2-%d3/%a2
        lea     %sp@(12),%sp
        rts

| forget_kit: d0 = Kit: no slot is known to hold it.
forget_kit:
        movel   %d2,%sp@-
        moveq   #-1,%d2
        lea     KIMG+O_RESID,%a0
        moveq   #63,%d1
1:      cmpb    %a0@(0,%d1:l),%d0
        bne.s   2f
        moveb   %d2,%a0@(0,%d1:l)
2:      subql   #1,%d1
        bpl.s   1b
        movel   %sp@+,%d2
        rts

| bytecopy: a0 -> a1, d0 bytes (word aligned, even). Keeps d2-d7/a2-a6.
bytecopy:
        lsrl    #1,%d0
1:      movew   %a0@+,%a1@+
        subql   #1,%d0
        bne.s   1b
        rts

| next_free: d0 = a Kit -> d0 = the next empty Kit after it, wrapping;
| -1 when every Kit holds a Part.
next_free:
        movel   %d2,%sp@-
        movel   %d3,%sp@-
        movel   %d0,%d2
        movel   #NUSE,%d3
1:      addql   #1,%d2
        cmpil   #NUSE,%d2
        bcs.s   3f
        moveq   #0,%d2
3:      movel   %d2,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   2f
        subql   #1,%d3
        bne.s   1b
        moveq   #-1,%d2
2:      movel   %d2,%d0
        movel   %sp@+,%d3
        movel   %sp@+,%d2
        rts

| cpkit: d0 = from, d1 = to: the whole record (name, Part), valid.
cpkit:
        KITS_CLIENT_CLONE
        lea     %sp@(-8),%sp
        movem.l %d2/%a2,%sp@
        movel   %d1,%d2
        bsr.w   kit_at
        moveal  %a0,%a2
        movel   %d2,%d0
        bsr.w   kit_at
        moveal  %a0,%a1
        moveal  %a2,%a0
        movel   #REC,%d0
        bsr.w   bytecopy
        movel   %d2,%d0
        bsr.w   set_valid
        moveq   #1,%d0
        movel   %d0,KDIRTY
        movem.l %sp@,%d2/%a2
        lea     %sp@(8),%sp
        rts

| name_next: d0 = a Kit just copied: a name that ends in a number gets the
| next number no other Kit's name has (KICK1 -> KICK2, KICK09 -> KICK10,
| KICK9 -> KICK10). A name without one, or with no room for another digit
| (seven characters), is kept. Each pass raises the number, so at most
| NUSE of them are taken. Keeps d2-d7/a2-a6.
name_next:
        lea     %sp@(-24),%sp
        movem.l %d2-%d5/%a2-%a3,%sp@
        movel   %d0,%d2                 | d2 = the Kit
        bsr.w   kit_at
        moveal  %a0,%a2                 | a2 = its name
        lea     NEXTNAME,%a3
        moveq   #0,%d3                  | d3 = the length, trailing spaces left out
        moveq   #0,%d4
1:      moveb   %a2@(0,%d4:l),%d0
        beq.s   2f
        moveb   %d0,%a3@(0,%d4:l)
        addql   #1,%d4
        cmpib   #' ',%d0
        beq.s   3f
        movel   %d4,%d3
3:      cmpil   #7,%d4
        bcs.s   1b
2:      tstl    %d3
        beq.w   9f
        clrb    %a3@(0,%d3:l)
        moveb   %a3@(-1,%d3:l),%d0
        cmpib   #'0',%d0
        bcs.w   9f
        cmpib   #'9',%d0
        bhi.w   9f
4:      movel   %d3,%d4                 | one more: the 9s at the end turn to 0
5:      subql   #1,%d4
        bmi.s   6f
        moveb   %a3@(0,%d4:l),%d0
        cmpib   #'0',%d0
        bcs.s   6f
        cmpib   #'9',%d0
        bhi.s   6f
        bne.s   7f
        moveq   #'0',%d0
        moveb   %d0,%a3@(0,%d4:l)
        bra.s   5b
6:      cmpil   #7,%d3                  | all 9s: a digit more
        bcc.s   9f
        moveq   #'1',%d0
        moveb   %d0,%a3@(1,%d4:l)
        moveq   #'0',%d0
        moveb   %d0,%a3@(0,%d3:l)
        addql   #1,%d3
        clrb    %a3@(0,%d3:l)
        bra.s   8f
7:      addql   #1,%d0
        moveb   %d0,%a3@(0,%d4:l)
8:      moveq   #0,%d5                  | another Kit has it: the next
10:     cmpl    %d2,%d5
        beq.s   12f
        movel   %d5,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   12f
        movel   %d5,%d0
        bsr.w   kit_at
        moveal  %a3,%a1
        moveq   #7,%d1
11:     moveb   %a1@+,%d0
        cmpb    %a0@+,%d0
        bne.s   12f
        tstb    %d0
        beq.s   4b
        subql   #1,%d1
        bne.s   11b
        bra.s   4b
12:     addql   #1,%d5
        cmpil   #NUSE,%d5
        bcs.s   10b
        moveq   #7,%d1                  | free: the Kit's name
13:     moveb   %a3@+,%a2@+
        subql   #1,%d1
        bpl.s   13b
9:      movem.l %sp@,%d2-%d5/%a2-%a3
        lea     %sp@(24),%sp
        rts

| ---- the pattern clipboard carries the pattern's Kit ----------------------
| 0x40026eb0 (pattern): the pattern copy (FUNC+REC), current bank.
kits_pcopy:
        lea     %sp@(-12),%sp
        movem.l %d0-%d1/%a0,%sp@
        tstl    READY
        beq.s   1f
        movel   %sp@(12+4),%d1
        bsr.w   assign_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        movel   %d0,ACLIP
        moveq   #1,%d0
        movel   %d0,ACLIP_SET
1:      movem.l %sp@,%d0-%d1/%a0
        lea     %sp@(12),%sp
        movel   %sp@(4),%d0             | displaced
        movel   #0x8ed8,%d1
        jmp     0x40026eba

| 0x40026ef0 (?, pattern): the paste's undo snapshot of the target.
kits_psnap:
        lea     %sp@(-12),%sp
        movem.l %d0-%d1/%a0,%sp@
        tstl    READY
        beq.s   1f
        movel   %sp@(12+8),%d1
        movel   %d1,AUNDO_PTN
        bsr.w   assign_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        movel   %d0,AUNDO
        moveb   CUR_BANK,%d0
        extb.l  %d0
        movel   %d0,AUNDO_BANK
        moveq   #1,%d0
        movel   %d0,AUNDO_SET
1:      movem.l %sp@,%d0-%d1/%a0
        lea     %sp@(12),%sp
        movel   %sp@(8),%d0             | displaced
        lea     %sp@(4),%a0
        jmp     0x40026ef8

| 0x4002b9b0 (src, pattern): a pattern written from the clipboard (a
| paste: the copied pattern's Kit) or the undo buffer (an undo: the Kit
| it had), current bank.
kits_pstore_ptn:
        lea     %sp@(-16),%sp
        movem.l %d0-%d2/%a0,%sp@
        tstl    READY
        beq.s   9f
        movel   %sp@(16+8),%d1
        andil   #15,%d1
        movel   %sp@(16+4),%d2
        cmpil   #CLIPBUF,%d2
        bne.s   1f
        tstl    ACLIP_SET
        beq.s   9f
        bsr.w   assign_at
        movel   ACLIP,%d0
        moveb   %d0,%a0@
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        lsll    #4,%d0
        addl    %d1,%d0
        movel   %d0,LASTPASTE
        bra.s   8f
1:      cmpil   #UNDOBUF,%d2
        bne.s   9f
        tstl    AUNDO_SET
        beq.s   9f
        cmpl    AUNDO_PTN,%d1
        bne.s   9f
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        cmpl    AUNDO_BANK,%d0
        bne.s   9f
        bsr.w   assign_at
        movel   AUNDO,%d0
        moveb   %d0,%a0@
8:      moveq   #1,%d0
        movel   %d0,KDIRTY
        bsr.w   cs1_save
9:      movem.l %sp@,%d0-%d2/%a0
        lea     %sp@(16),%sp
        lea     %sp@(-16),%sp           | displaced
        moveml  %d2-%d4/%a2,%sp@
        jmp     0x4002b9b8

| assign_at: d1 = pattern of the current bank -> a0 = its ASSIGN byte
assign_at:
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        lsll    #4,%d0
        andil   #15,%d1
        addl    %d1,%d0
        lea     KIMG+O_ASSIGN,%a0
        addal   %d0,%a0
        rts

| paste_clone: FUNC+PASTE+PART (MKI FUNC+PASTE+MIDI): with PASTE (STOP)
| still held after a pattern paste, the pasted pattern's Kit is copied to
| the next empty Kit and the pattern plays the copy. -> d0 = 1 when it
| ran (the key does nothing else).
paste_clone:
        pea     KSTOP
        jsr     PUSHED
        addql   #4,%sp
        tstl    %d0
        beq.s   9f
        movel   LASTPASTE,%d0
        bmi.s   9f
        lea     %sp@(-8),%sp
        movem.l %d2-%d3,%sp@
        movel   %d0,%d2                 | d2 = the pasted pattern (bank*16 + n)
        moveq   #-1,%d0
        movel   %d0,LASTPASTE
        lea     KIMG+O_ASSIGN,%a0
        moveq   #0,%d3
        moveb   %a0@(0,%d2:l),%d3
        movel   %d3,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   1f
        movel   %d3,%d0
        bsr.w   next_free
        tstl    %d0
        bmi.s   2f
        movel   %d0,%sp@-
        movel   %d0,%d1
        movel   %d3,%d0
        bsr.w   cpkit
        movel   %sp@+,%d0
        lea     KIMG+O_ASSIGN,%a0
        moveb   %d0,%a0@(0,%d2:l)
        bsr.w   cs1_save
        lea     T_CLONED,%a0
        bra.s   3f
1:      lea     T_EMPTY,%a0
        bra.s   3f
2:      lea     T_NOFREE,%a0
3:      bsr.w   toast
        movem.l %sp@,%d2-%d3
        lea     %sp@(8),%sp
        moveq   #1,%d0
        rts
9:      moveq   #0,%d0
        rts

| 0x400503c4 (a, b): FUNC+RIGHT. With PTN held: save the current Kit,
| copy it to the next empty Kit, copy the current pattern to the next
| empty pattern of the bank, which plays the copy, and request it.
kits_fright:
        tstl    READY
        beq.s   8f
        pea     KPTN
        jsr     PUSHED
        addql   #4,%sp
        tstl    %d0
        beq.s   8f
        tstl    FRIGHT_BUSY             | the press runs it; the release is its
        beq.s   1f
        clrl    FRIGHT_BUSY
        rts
1:      moveq   #1,%d0
        movel   %d0,FRIGHT_BUSY
        bra.w   pattern_clone
8:      movel   %sp@(4),%d1             | displaced
        movel   %sp@(8),%d0
        jmp     0x400503cc

pattern_clone:
        lea     %sp@(-28),%sp
        movem.l %d2-%d7/%a2,%sp@
        moveq   #0,%d6
        moveb   CUR_BANK,%d6            | d6 = bank
        moveq   #0,%d7
        moveb   CUR_PTN,%d7
        andil   #15,%d7                 | d7 = pattern
        movel   %d6,%d0                 | the pattern's own Kit first
        lsll    #4,%d0
        addl    %d7,%d0
        lea     KIMG+O_ASSIGN,%a0
        moveq   #0,%d2
        moveb   %a0@(0,%d0:l),%d2
        cmpil   #NUSE,%d2
        bcs.s   1f
        bsr.w   cur_kit                 | else the slot's
        movel   %d0,%d2                 | d2 = the Kit to save into
        cmpil   #NUSE,%d2
        bcs.s   1f
        moveq   #-1,%d0
        bsr.w   next_free
        movel   %d0,%d2
        bmi.w   7f
1:      movel   %d2,%d0                 | the current Part saved into it
        suba.l  %a0,%a0
        bsr.w   kits_save_current
        movel   %d2,%d0
        bsr.w   next_free
        movel   %d0,%d3                 | d3 = the copy
        bmi.w   7f
        movel   %d7,%d4                 | d4 = the next empty pattern
2:      addql   #1,%d4
        cmpil   #16,%d4
        beq.w   6f
        movel   %d6,%sp@-
        movel   %d4,%sp@-
        jsr     HASCONT
        addql   #8,%sp
        tstl    %d0
        bne.s   2b
        movel   %d2,%d0
        movel   %d3,%d1
        bsr.w   cpkit
        movel   %d3,%d0
        bsr.w   name_next               | KICK1's copy is KICK2
        movel   %d6,%d0                 | the pattern, through the stock store
        bsr.w   bank_at
        movel   %d7,%d0
        movel   #PSTRIDE,%d1
        mulu.l  %d1,%d0
        addal   %d0,%a0
        movel   %d4,%sp@-
        movel   %a0,%sp@-
        jsr     0x4002b9b0
        addql   #8,%sp
        movel   %d6,%d0
        lsll    #4,%d0
        addl    %d4,%d0
        lea     KIMG+O_ASSIGN,%a0
        moveb   %d3,%a0@(0,%d0:l)
        bsr.w   cs1_save
        movel   %d4,%sp@-
        movel   %d6,%sp@-
        jsr     REQUEST
        addql   #8,%sp
        moveq   #-1,%d0                 | PTN is still down: its release is not a
        movel   %d0,PTN_USED            | SELECT PATTERN
        lea     T_PCOPIED,%a0
        bra.s   9f
6:      lea     T_NOPTN,%a0
        bra.s   9f
7:      lea     T_NOFREE,%a0
9:      bsr.w   toast
        movem.l %sp@,%d2-%d7/%a2
        lea     %sp@(28),%sp
        rts

| ---- PTN+FUNC+TRIG: copy, paste, clear an inactive pattern ---------------
| 0x40056b2c (pattern): a pattern trig with PTN held. With FUNC held too the
| trig names a target instead of requesting it (Octakit's PTN+FUNC+TRIG).
kits_ptrig:
        tstl    READY
        beq.s   9f
        movel   %sp@(4),%d0
        cmpil   #15,%d0
        bhi.s   9f
        pea     KFUNC
        jsr     PUSHED
        addql   #4,%sp
        tstl    %d0
        beq.s   9f
        movel   %sp@(4),%d0
        movel   %d0,PTGT
        rts
9:      movel   %a2,%sp@-               | displaced
        movel   %d2,%sp@-
        movel   %sp@(12),%d2
        jmp     0x40056b34

| inactive_op: d0 = 0 copy, 1 paste, 2 clear; the stack as the handler got
| it, 4 deeper. With PTN and the target's trig held, the op runs on that
| pattern of the current bank -> d0 = 1 (the key is taken); else 0.
inactive_op:
        movel   PTGT,%d1
        bmi.w   8f
        tstl    READY
        beq.w   8f
        lea     %sp@(-12),%sp
        movem.l %d2-%d3/%a2,%sp@
        movel   %d0,%d3                 | d3 = the op
        movel   %d1,%d2                 | d2 = the pattern
        pea     KPTN
        jsr     PUSHED
        addql   #4,%sp
        tstl    %d0
        beq.w   7f
        movel   %d2,%sp@-               | its trig: key code = pattern
        jsr     PUSHED
        addql   #4,%sp
        tstl    %d0
        beq.w   7f
        tstl    %sp@(12+4+8)            | the press acts; the release is taken
        beq.w   6f
        tstl    %d3
        bne.s   1f
        movel   %d2,%sp@-               | copy: the stock pattern copy
        jsr     0x40026eb0
        addql   #4,%sp
        lea     T_PCOPY,%a0
        bra.w   5f
| A paste or clear repeated on the same pattern does it again: no undo of its
| own (stock's undo buffer may hold another pattern's snapshot by then).
1:      cmpil   #1,%d3
        bne.s   3f
        movel   0x460d0ffa,%d0          | paste: a pattern on the clipboard
        cmpil   #14,%d0
        bne.s   4f
3:      movel   %d2,%sp@-               | the target's undo snapshot
        pea     0x11
        jsr     0x40026ef0
        addql   #8,%sp
        cmpil   #1,%d3
        bne.s   10f
        movel   %d2,%sp@-
        pea     CLIPBUF
        jsr     0x4002b9b0
        addql   #8,%sp
        lea     T_PPASTE,%a0
        bra.s   5f
10:     movel   %d4,%sp@-               | clear: every audio track's steps and locks
        moveq   #0,%d4
11:     pea     1
        movel   %d4,%sp@-
        movel   %d2,%sp@-
        jsr     0x40039df4
        lea     %sp@(12),%sp
        addql   #1,%d4
        moveq   #8,%d0
        cmpl    %d4,%d0
        bne.s   11b
        movel   %sp@+,%d4
        lea     T_PCLEAR,%a0
        bra.s   5f
4:      lea     T_NOPCOPY,%a0
5:      bsr.w   toast
6:      moveq   #1,%d0
        bra.s   9f
7:      moveq   #0,%d0
9:      movem.l %sp@,%d2-%d3/%a2
        lea     %sp@(12),%sp
        rts
8:      moveq   #0,%d0
        rts

| 0x4004c146: the status line's Part field, after stock formatted
| "Pt:%d %.6s" into d2's buffer: with a Kit assigned to the current
| pattern, "NNN name" (Octakit's form; eleven characters at most, as
| stock's). A cleared Kit keeps its number and shows "NNN ---". With none
| assigned (a new project) the Kit's number is the slot's own, bank * 4 +
| Part + 1, as "NNN ---": the status is never stock's Pt: / PartX once
| KITS is READY.
kits_status:
        tstl    READY
        beq.w   9f
        moveq   #0,%d1
        moveb   CUR_PTN,%d1
        bsr.w   assign_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        cmpil   #NUSE,%d0
        bcs.w   5f                      | the pattern has a Kit
        bsr.w   cur_kit                 | else the slot's
        cmpil   #NUSE,%d0
        bcs.w   5f
        moveq   #0,%d0                  | none: the slot's own number
        moveb   CUR_BANK,%d0
        lsll    #2,%d0
        moveq   #0,%d1
        moveb   CUR_PART,%d1
        andil   #3,%d1
        addl    %d1,%d0
        movel   %d0,%sp@-
        bra.w   1f
5:      movel   %d0,%sp@-
        bsr.w   is_valid
        tstl    %d0
        beq.w   1f
        movel   %sp@,%d0
        bsr.w   kit_at
        movel   %sp@+,%d0
        movel   %a0,%sp@-               | (buf, fmt, number, name)
        addql   #1,%d0
        movel   %d0,%sp@-
        pea     F_STATUS
        movel   %d2,%sp@-
        jsr     SPRINTF
        lea     %sp@(16),%sp
        bra.w   9f
1:      movel   %sp@+,%d0               | cleared or none: "NNN ---"
        addql   #1,%d0
        movel   %d0,%sp@-
        pea     F_EMPTY
        movel   %d2,%sp@-
        jsr     SPRINTF
        lea     %sp@(12),%sp
9:      lea     0x400a7230,%a0          | displaced
        jmp     0x4004c14c

| 0x4005e038: FUNC+CUE, stock's Part Reload of the current Part (only when
| its unsaved bit is set). With a Kit on the current pattern: that Kit from
| the library, whatever the bit says, and KIT RELOADED; else stock.
kits_freload:
        tstl    READY
        beq.s   8f
        moveq   #0,%d1
        moveb   CUR_PTN,%d1
        bsr.w   assign_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        cmpil   #NUSE,%d0
        bcc.s   8f
        movel   %d0,%sp@-               | Kit 0 is a Kit: bsr's tstl must not
        bsr.w   is_valid                | see the move that loaded d0
        tstl    %d0
        beq.s   7f
        movel   %sp@+,%d0
        bsr.w   kits_load_current
        pea     0x30
        pea     T_KRELOAD
        jsr     NOTIFY
        addql   #8,%sp
        rts
7:      addql   #4,%sp
8:      linkw   %fp,#-32                | displaced
        mvzb    0x80000003,%d1
        jmp     0x4005e042

| ============================================================ staging ======

| stage_req: d0 = bank, d1 = pattern. In task context only. Keeps d2: the
| stock callers of the scheduler and the chain append hold values there
| across the call (the PATTERN+TRIG handler its key, 0x40056ba4).
stage_req:
        movel   %d2,%sp@-
        bsr.s   1f
        movel   %sp@+,%d2
        rts
1:      cmpil   #15,%d0
        bhi.s   9f
        cmpil   #15,%d1
        bhi.s   9f
        tstl    READY
        beq.s   9f
        movel   %d0,%a0
        movew   %sr,%d0
        andil   #0x0700,%d0
        beq.s   1f
        addql   #1,CNT_ISR
        rts
1:      movel   %a0,%d0
        moveq   #0,%d2                  | no apply
        movel   %d0,%sp@-               | bank / pattern: CUR_* are not updated yet
        movel   %d1,%sp@-
        bsr.w   kits_stage
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        bra.w   menu_follow             | the list cursor -> the requested Kit
9:      rts

| kits_stage: d0 = bank, d1 = pattern, d2 = 1 to apply the pattern's Part
| to the engine afterwards when it is the current pattern (the project
| load's post step; stopped). Keeps d2-d7/a2-a6.
kits_stage:
        lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        movel   %d0,%d4                 | d4 = bank
        movel   %d1,%d5                 | d5 = pattern
        movel   %d2,%a5                 | a5 = apply
        movel   %d4,%d0
        lsll    #4,%d0
        addl    %d5,%d0
        lea     KIMG+O_ASSIGN,%a0
        moveq   #0,%d6
        moveb   %a0@(0,%d0:l),%d6       | d6 = the Kit
        cmpil   #0xff,%d6
        beq.w   st_out
        movel   %d6,%d0
        bsr.w   is_valid
        tstl    %d0
        bne.s   1f
        addql   #1,CNT_INVALID
        bra.w   st_out
1:      movel   %d4,%d0
        movel   %d5,%d1
        bsr.w   pbyte_at                | a0 = the pattern's Part byte
        moveq   #0,%d7
        moveb   %a0@,%d7                | d7 = its slot
        cmpil   #3,%d7
        bhi.w   st_out
        lea     KIMG+O_RESID,%a2
        movel   %d4,%d0
        lsll    #2,%d0
        moveal  %a2,%a3
        addal   %d0,%a3                 | a3 = RESID[bank*4]
st_try: movel   %d7,%d3                 | d3 = the slot it will play (again after st_adopt)
        moveq   #0,%d0
        moveb   %a3@(0,%d7:l),%d0
        cmpl    %d6,%d0
        beq.w   st_touch                | resident
        movel   %d7,%d1
        bsr.w   slot_ok
        tstl    %d0
        beq.s   st_other
st_own: movel   %d6,%d0                 | the pattern's own slot
        movel   %d4,%d1
        movel   %d7,%d2
        bsr.w   load_into
        movel   %d6,%d0
        movel   %d7,%d1
        bsr.w   ed_restore
        bra.w   st_touch
| another slot: one already holding the Kit (its unsaved bit is that
| Kit's own edits), else the free one used longest ago
st_other:
        moveq   #0,%d2
3:      cmpl    %d7,%d2
        beq.s   4f
        moveq   #0,%d0
        moveb   %a3@(0,%d2:l),%d0
        cmpl    %d6,%d0
        bne.s   4f
        movel   %d2,%d1
        bsr.w   slot_ok_named
        tstl    %d0
        beq.s   4f
        movel   %d2,%d3
        bra.s   st_point
4:      addql   #1,%d2
        moveq   #4,%d0
        cmpl    %d2,%d0
        bne.s   3b
        moveq   #-1,%d3                 | d3 = the choice
        moveal  %d3,%a4                 | a4 = its stamp
        moveq   #0,%d2
5:      cmpl    %d7,%d2
        beq.s   6f
        movel   %d2,%d1
        bsr.w   slot_ok
        tstl    %d0
        beq.s   6f
        movel   %d4,%d0
        lsll    #2,%d0
        addl    %d2,%d0
        lea     LRU,%a0
        movel   %a0@(0,%d0:l:4),%d0
        cmpl    %a4,%d0
        bcc.s   6f
        moveal  %d0,%a4
        movel   %d2,%d3
6:      addql   #1,%d2
        moveq   #4,%d0
        cmpl    %d2,%d0
        bne.s   5b
        tstl    %d3
        bpl.s   7f
        bsr.w   st_spill                | no free slot: one whose edits can go to the pool
        tstl    %d3
        bmi.s   71f
        cmpl    %d7,%d3
        beq.w   st_own
        bra.s   7f
71:     bsr.w   st_adopt                | an unknown slot given a Kit: look again
        tstl    %d0
        bne.w   st_try
        addql   #1,CNT_NOSLOT
        bra.w   st_out
7:      movel   %d6,%d0
        movel   %d4,%d1
        movel   %d3,%d2
        bsr.w   load_into
        movel   %d6,%d0
        movel   %d3,%d1
        bsr.w   ed_restore
st_point:
        movel   %d4,%d0
        movel   %d5,%d1
        movel   %d3,%d2
        bsr.w   set_pbyte
        addql   #1,CNT_REPOINT
st_touch:
        KITS_CLIENT_STAGE
        addql   #1,STAMP
        movel   %d4,%d0
        lsll    #2,%d0
        addl    %d3,%d0
        lea     LRU,%a0
        movel   STAMP,%d1
        movel   %d1,%a0@(0,%d0:l:4)
        cmpl    #0,%a5
        beq.s   st_out
        moveq   #0,%d0                  | the current pattern: its Part applied
        moveb   CUR_BANK,%d0
        cmpl    %d4,%d0
        bne.s   st_out
        moveb   CUR_PTN,%d0
        cmpl    %d5,%d0
        bne.s   st_out
        movel   %d3,%sp@-
        jsr     P_SET
        addql   #4,%sp
st_out: movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

| others_mark: d0 = a Kit about to be saved, d1 = the slot it is saved
| from. Every other slot RESID says holds it: refreshed after the save
| (REFRESH) when it is the Kit unedited and not playing, else unknown.
others_mark:
        lea     %sp@(-24),%sp
        movem.l %d2-%d6/%a2,%sp@
        movel   %d0,%d5
        movel   %d1,%d6
        lea     REFRESH,%a2
        moveq   #0,%d3                  | the slot, 0..63
1:      clrb    %a2@(0,%d3:l)
        cmpl    %d6,%d3
        beq.s   3f
        lea     KIMG+O_RESID,%a0
        moveq   #0,%d0
        moveb   %a0@(0,%d3:l),%d0
        cmpl    %d5,%d0
        bne.s   3f
        movel   %d3,%d4
        lsrl    #2,%d4                  | d4 = its bank
        movel   %d3,%d1
        andil   #3,%d1
        bsr.w   slot_ok
        tstl    %d0
        beq.s   2f
        moveq   #1,%d0
        moveb   %d0,%a2@(0,%d3:l)
        bra.s   3f
2:      lea     KIMG+O_RESID,%a0
        moveq   #-1,%d0
        moveb   %d0,%a0@(0,%d3:l)
3:      addql   #1,%d3
        moveq   #64,%d0
        cmpl    %d3,%d0
        bne.s   1b
        movem.l %sp@,%d2-%d6/%a2
        lea     %sp@(24),%sp
        rts

| others_refresh: d0 = the Kit just saved: into the slots others_mark kept.
others_refresh:
        lea     %sp@(-16),%sp
        movem.l %d2-%d3/%d5/%a2,%sp@
        movel   %d0,%d5
        lea     REFRESH,%a2
        moveq   #0,%d3
1:      tstb    %a2@(0,%d3:l)
        beq.s   2f
        clrb    %a2@(0,%d3:l)
        movel   %d5,%d0
        movel   %d3,%d1
        lsrl    #2,%d1
        movel   %d3,%d2
        andil   #3,%d2
        bsr.w   load_into
2:      addql   #1,%d3
        moveq   #64,%d0
        cmpl    %d3,%d0
        bne.s   1b
        movem.l %sp@,%d2-%d3/%d5/%a2
        lea     %sp@(16),%sp
        rts

| slot_ok: d4 = bank, d1 = slot -> d0 = 1 when a Kit may be copied there:
| slot_ok_named, and the slot's working Part is the Kit RESID names for
| it, byte for byte (nothing in it that no Kit holds), or, with no Kit
| in RESID, no pattern of the bank naming it or the stock default Part
| (PART_INIT) and no scene lock. Stock's
| unsaved bit is not the test: it stays set after an edit is undone and is set on
| every Part of a project saved without a Part Save (OCTABAM89_setgate:
| 0xf on bank 3, one slot equal to its saved copy). Keeps d1-d7/a1-a6.
slot_ok:
        bsr.w   slot_ok_named
        tstl    %d0
        bne.s   slot_equal
        rts
| slot_equal: d4 = bank, d1 = slot -> d0 = 1 when the slot's working Part
| is the Kit RESID names for it. Keeps d1-d7/a1-a6.
slot_equal:
        lea     %sp@(-16),%sp
        movem.l %d1-%d2/%a1-%a2,%sp@
        movel   %d4,%d2
        lsll    #2,%d2
        addl    %d1,%d2
        lea     KIMG+O_RESID,%a0
        moveq   #0,%d0
        moveb   %a0@(0,%d2:l),%d0
        cmpil   #0xff,%d0
        beq.s   3f                      | unknown content: kept
        bsr.w   kit_at
        lea     %a0@(R_PAY),%a2
        .if     MSCKIT
        lea     %a0@(R_MSC),%a1
        .endif
        movel   %d4,%d0
        bsr.w   bank_at
        addal   #WORKOFF,%a0
        movel   %sp@,%d1
        movel   #PARTSZ,%d0
        mulu.l  %d1,%d0
        addal   %d0,%a0
        bsr.w   part_eq
        .if     MSCKIT
        tstl    %d0
        beq.s   4f
        movel   %d4,%d0
        movel   %sp@,%d1
        bsr.w   kmsc_eq
        .endif
        bra.s   4f
| no Kit: free when no pattern of the bank names the slot, or when it
| holds the default Part (a NEW PROJECT's, a cleared Part's) and, with
| MSCKIT, no scene lock
3:      moveq   #0,%d2                  | d2 = pattern
31:     movel   %d4,%d0
        movel   %d2,%d1
        bsr.w   pbyte_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        cmpl    %sp@,%d0
        beq.s   32f                     | named
        addql   #1,%d2
        moveq   #16,%d0
        cmpl    %d2,%d0
        bne.s   31b
        moveq   #1,%d0
        bra.s   4f
32:     pea     DEFPART
        jsr     PART_INIT
        addql   #4,%sp
        movel   %d4,%d0
        bsr.w   bank_at
        addal   #WORKOFF,%a0
        movel   %sp@,%d1
        movel   #PARTSZ,%d0
        mulu.l  %d1,%d0
        addal   %d0,%a0
        lea     DEFPART,%a2
        bsr.w   part_eq
        .if     MSCKIT
        tstl    %d0
        beq.s   4f
        movel   %d4,%d0
        movel   %sp@,%d1
        bsr.w   kmsc_none
        .endif
4:      movem.l %sp@,%d1-%d2/%a1-%a2
        lea     %sp@(16),%sp
        rts
| part_eq: a0 = a working Part, a2 = a Kit's Part -> d0 = 1 when they are
| equal, byte for byte. Clobbers d0/d1/a0/a2.
part_eq:
        movel   %d2,%sp@-
        movel   #PARTSZ,%d2
        bsr.s   pe_run
        bne.s   8f
        moveq   #1,%d0
        bra.s   9f
8:      moveq   #0,%d0
9:      movel   %sp@+,%d2
        rts
| pe_run: d2 = an even length: a0 against a2 -> Z set when equal
pe_run: cmpil   #4,%d2
        bcs.s   2f
1:      movel   %a0@+,%d0
        cmpl    %a2@+,%d0
        bne.s   3f
        subql   #4,%d2
        cmpil   #4,%d2
        bcc.s   1b
2:      tstl    %d2
        beq.s   4f
        mvzw    %a0@+,%d0
        mvzw    %a2@+,%d1
        cmpl    %d1,%d0
3:      rts
4:      moveq   #0,%d0                  | Z set: equal
        rts

| slot_ok_named: d4 = bank, d1 = slot -> d0 = 1 when no engine track
| names it (while the transport runs) and no queued or chained pattern's
| Part byte does. Keeps d1-d7/a1-a6.
slot_ok_named:
        movel   %d2,%sp@-
        movel   %a1,%sp@-
        movel   SCHED,%d0
        subql   #1,%d0
        bne.s   2f
        lea     TRK_BANK,%a0
        moveq   #7,%d2
1:      moveq   #0,%d0
        moveb   %a0@(0,%d2:l),%d0
        cmpl    %d4,%d0
        bne.s   3f
        moveb   %a0@(8,%d2:l),%d0
        cmpl    %d1,%d0
        beq.s   ok_no
3:      subql   #1,%d2
        bpl.s   1b
2:      moveb   Q_BANK,%d0              | the queued pattern
        extb.l  %d0
        cmpl    %d4,%d0
        bne.s   ok_yes
        moveb   Q_PTN,%d0
        extb.l  %d0
        bmi.s   ok_yes
        bsr.s   qpart
        cmpl    %d1,%d0
        beq.s   ok_no
        tstl    CHAINED                 | each chain entry, in the same bank
        beq.s   ok_yes
        movel   CHAIN_N,%d2
        cmpil   #16,%d2
        bhi.s   ok_yes
        lea     CHAIN,%a1
4:      subql   #1,%d2
        bmi.s   ok_yes
        movel   %a1@(0,%d2:l:4),%d0
        andil   #15,%d0
        bsr.s   qpart
        cmpl    %d1,%d0
        bne.s   4b
ok_no:  moveq   #0,%d0
        bra.s   ok_ret
ok_yes: moveq   #1,%d0
ok_ret: movel   %sp@+,%a1
        movel   %sp@+,%d2
        rts
| qpart: d4 = bank, d0 = pattern -> d0 = its Part byte (keeps d1/d2/a1)
qpart:  movel   %d1,%sp@-
        movel   %d0,%d1
        movel   %d4,%d0
        bsr.w   pbyte_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        movel   %sp@+,%d1
        rts

| load_into: d0 = Kit, d1 = bank, d2 = slot. The Kit becomes the slot's
| saved and working Part, its name the Part's, the unsaved bit clear; in
| CS1 too for the current bank. Keeps d2-d7/a2-a6.
load_into:
        lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        movel   %d0,%d5
        movel   %d1,%d6
        movel   %d2,%d7
        bsr.w   keep_unassigned
        movel   %d5,%d0
        bsr.w   kit_at
        moveal  %a0,%a3                 | a3 = the record
        bsr.w   rec_clamp               | the Kit as a project load would leave it, in the library too
        movel   %d6,%d0
        bsr.w   bank_at
        moveal  %a0,%a2                 | a2 = the bank
        movel   #PARTSZ,%d3
        mulu.l  %d7,%d3                 | d3 = slot * PARTSZ
        lea     %a2@(0,%d3:l),%a4
        pea     PARTSZ
        pea     %a3@(R_PAY)
        movel   %a4,%d0
        addil   #SAVEDOFF,%d0
        movel   %d0,%sp@-
        jsr     MEMCPY
        lea     %sp@(12),%sp
        moveal  %a2,%a0
        addal   #SVALID,%a0
        moveq   #1,%d0
        moveb   %d0,%a0@(0,%d7:l)
        tstl    LI_SAVEDONLY
        bne.s   3f
        pea     PARTSZ
        pea     %a3@(R_PAY)
        movel   %a4,%d0
        addil   #WORKOFF,%d0
        movel   %d0,%sp@-
        jsr     MEMCPY
        lea     %sp@(12),%sp
        moveq   #1,%d0
        lsll    %d7,%d0
        notl    %d0
        moveal  %a2,%a0
        addal   #MODBITS,%a0
        moveb   %a0@,%d1
        andl    %d0,%d1
        moveb   %d1,%a0@
3:      movel   %d7,%d0                 | the name: six characters and a NUL
        mulu.w  #7,%d0
        moveal  %a2,%a0
        addal   #PNAMES,%a0
        addal   %d0,%a0
        moveal  %a3,%a1
        bsr.w   name6
        moveal  %a2,%a0
        addal   #BDIRTY,%a0
        moveq   #1,%d0
        movel   %d0,%a0@
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        cmpl    %d6,%d0
        bne.w   2f
        pea     PARTSZ
        pea     %a3@(R_PAY)
        movel   %d3,%d0
        addil   #CS1_SAVED,%d0
        movel   %d0,%sp@-
        jsr     MEMCPY
        lea     %sp@(12),%sp
        lea     CS1_SVALID,%a0
        moveq   #1,%d0
        moveb   %d0,%a0@(0,%d7:l)
        movel   %d7,%d0                 | the name's CS1 copy
        mulu.w  #7,%d0
        addil   #CS1_NAMES,%d0
        moveal  %d0,%a0
        moveal  %a3,%a1
        bsr.w   name6
        tstl    LI_SAVEDONLY
        bne.s   4f
        pea     PARTSZ
        pea     %a3@(R_PAY)
        movel   %d3,%d0
        addil   #CS1_WORK,%d0
        movel   %d0,%sp@-
        jsr     MEMCPY
        lea     %sp@(12),%sp
        moveq   #1,%d0
        lsll    %d7,%d0
        notl    %d0
        moveb   CS1_MOD,%d1
        andl    %d0,%d1
        moveb   %d1,CS1_MOD
4:      moveq   #1,%d0
        movel   %d0,GDIRTY
2:
        .if     SCKIT
        moveal  %a3,%a0                 | the Kit's Part scale, when it has one (LOAD KIT's too)
        movel   %d6,%d1
        lsll    #2,%d1
        addl    %d7,%d1
        jsr     sc_kit_get
        .endif
        .if     MSCKIT
        movel   %d6,%d0
        movel   %d7,%d1
        bsr.w   kmsc_k2s
        .endif
        movel   %d6,%d0
        lsll    #2,%d0
        addl    %d7,%d0
        lea     KIMG+O_RESID,%a0
        moveb   %d5,%a0@(0,%d0:l)
        moveq   #1,%d0
        movel   %d0,KDIRTY
        addql   #1,CNT_STAGED
        bsr.w   cs1_save
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

| keep_unassigned: d5 = the Kit about to land, d6 = bank, d7 = slot. A
| pattern with no Kit plays whatever its slot holds; each one naming this
| slot is assigned the Kit RESID says the slot holds now, so it keeps
| playing that Kit. Clobbers d0-d4/a0-a1.
keep_unassigned:
        movel   %d6,%d0
        lsll    #2,%d0
        addl    %d7,%d0
        lea     KIMG+O_RESID,%a0
        moveq   #0,%d4
        moveb   %a0@(0,%d0:l),%d4       | d4 = the slot's Kit now
        cmpil   #0xff,%d4
        beq.s   9f
        cmpl    %d5,%d4
        beq.s   9f
        movel   %d4,%d0                 | a cleared Kit's number: no assignment
        bsr.w   is_valid
        tstl    %d0
        beq.s   9f
        moveq   #0,%d2                  | d2 = pattern
1:      movel   %d6,%d3
        lsll    #4,%d3
        addl    %d2,%d3                 | d3 = bank*16 + pattern
        lea     KIMG+O_ASSIGN,%a1
        moveq   #0,%d0
        moveb   %a1@(0,%d3:l),%d0
        cmpil   #0xff,%d0
        bne.s   2f
        movel   %d6,%d0
        movel   %d2,%d1
        bsr.w   pbyte_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        cmpl    %d7,%d0
        bne.s   2f
        moveb   %d4,%a1@(0,%d3:l)
2:      addql   #1,%d2
        moveq   #16,%d0
        cmpl    %d2,%d0
        bne.s   1b
9:      rts

| ============================================================ the edit pool
| A slot whose working Part differs from its Kit holds edits no Kit has.
| When every slot of the bank is taken that way, kits_stage moves one
| slot's edits into the pool under its Kit (st_spill) and stages there;
| when that Kit is staged again its edits come back as the slot's working
| Part, unsaved (ed_restore). The library Kit changes only on SAVE KIT, as
| in Em's Octakit (runtime/manager.S, gk_reserve's spill). The pool is
| dropped for a Kit that is written, cleared or loaded with LOAD KIT, and
| kept in kitsedit.work beside kits.work: emptied at every project load,
| then read back from the file (read_pool). EDDIRTY: it changed since the
| file was written. A full pool counts CNT_NOSLOT, as before.

| st_adopt: kits_stage's d4 = bank, d7 = the pattern's slot, when no slot
| is free and none can spill -> d0 = 1 when an unknown slot (RESID 0xff)
| that nothing names now was given a Kit, so kits_stage looks again: with
| a Kit known the slot is free while it equals it, else its edits spill.
| First a Kit it holds byte for byte (with MIDI SCENES its lock table too):
| RESID had only lost track (a bank reloaded from its file). Else the
| pattern's own slot, or the one used longest ago, is saved as a new Kit
| in the first empty number, named as its Part: the saved Part when it
| has one (its unsaved edits then spill to the pool), else the working
| Part, named RESCUED. Nothing is overwritten that no Kit or pool entry
| holds.
| 0 when every slot is known, or no Kit number is free. Keeps d1-d7/a1-a6.
st_adopt:
        lea     %sp@(-32),%sp
        movem.l %d1-%d3/%d5/%a1-%a3/%a5,%sp@
        moveq   #0,%d5                  | d5 = 1 once a slot is found to hold a Kit
        moveq   #0,%d2                  | d2 = slot
1:      movel   %d2,%d1
        bsr.w   sa_cand
        tstl    %d0
        beq.s   4f
        moveq   #0,%d3                  | d3 = Kit
2:      movel   %d3,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   3f
        movel   %d3,%d0
        movel   %d2,%d1
        bsr.w   sa_holds
        tstl    %d0
        beq.s   3f
        movel   %d3,%d0                 | it holds Kit d3
        movel   %d2,%d1
        bsr.w   sa_resid
        addql   #1,CNT_ADOPT
        moveq   #1,%d5
        bra.s   4f
3:      addql   #1,%d3
        cmpil   #NUSE,%d3
        bcs.s   2b
4:      addql   #1,%d2
        moveq   #4,%d0
        cmpl    %d2,%d0
        bne.s   1b
        tstl    %d5
        beq.s   5f
        moveq   #1,%d0
        bra.w   9f
| none held a Kit: save one as a new Kit
5:      movel   %d7,%d1
        bsr.w   sa_cand
        movel   %d7,%d2
        tstl    %d0
        bne.s   7f
        moveq   #-1,%d2                 | else the unknown one used longest ago
        moveal  %d2,%a5                 | a5 = its stamp
        moveq   #0,%d3
6:      movel   %d3,%d1
        bsr.w   sa_cand
        tstl    %d0
        beq.s   61f
        movel   %d4,%d0
        lsll    #2,%d0
        addl    %d3,%d0
        lea     LRU,%a0
        movel   %a0@(0,%d0:l:4),%d0
        cmpl    %a5,%d0
        bcc.s   61f
        moveal  %d0,%a5
        movel   %d3,%d2
61:     addql   #1,%d3
        moveq   #4,%d0
        cmpl    %d3,%d0
        bne.s   6b
        tstl    %d2
        bmi.s   8f
7:      moveq   #-1,%d0
        bsr.w   next_free
        tstl    %d0
        bmi.s   8f
        movel   %d0,%d3                 | d3 = the new Kit
        movel   %d2,%d1
        bsr.w   sa_save
        movel   %d3,%d0
        movel   %d2,%d1
        bsr.w   sa_resid
        addql   #1,CNT_RESCUE
        moveq   #1,%d0
        bra.s   9f
8:      moveq   #0,%d0
9:      movem.l %sp@,%d1-%d3/%d5/%a1-%a3/%a5
        lea     %sp@(32),%sp
        rts

| sa_cand: d4 = bank, d1 = slot -> d0 = 1 when RESID knows no Kit for it
| and nothing names it now (slot_ok_named). Keeps d1-d7/a1-a6.
sa_cand:
        movel   %d4,%d0
        lsll    #2,%d0
        addl    %d1,%d0
        lea     KIMG+O_RESID,%a0
        moveb   %a0@(0,%d0:l),%d0
        andil   #0xff,%d0
        cmpil   #0xff,%d0
        bne.s   8f
        bra.w   slot_ok_named
8:      moveq   #0,%d0
        rts

| sa_holds: d4 = bank, d1 = slot, d0 = a Kit -> d0 = 1 when the slot's
| working Part (and, with MIDI SCENES, its lock table) is the Kit's.
| Keeps d1-d7/a1-a6.
sa_holds:
        lea     %sp@(-16),%sp
        movem.l %d1-%d2/%a1-%a2,%sp@
        bsr.w   kit_at
        lea     %a0@(R_PAY),%a2
        .if     MSCKIT
        lea     %a0@(R_MSC),%a1
        .endif
        movel   %d4,%d0
        bsr.w   bank_at
        addal   #WORKOFF,%a0
        movel   %sp@,%d1
        movel   #PARTSZ,%d0
        mulu.l  %d1,%d0
        addal   %d0,%a0
        bsr.w   part_eq
        .if     MSCKIT
        tstl    %d0
        beq.s   1f
        movel   %d4,%d0
        movel   %sp@,%d1
        bsr.w   kmsc_eq
        .endif
1:      movem.l %sp@,%d1-%d2/%a1-%a2
        lea     %sp@(16),%sp
        rts

| sa_resid: d4 = bank, d1 = slot, d0 = a Kit: RESID says the slot holds
| it (and CS1's copy). Keeps d1-d7/a1-a6.
sa_resid:
        movel   %d1,%sp@-
        movel   %d4,%d1
        lsll    #2,%d1
        addl    %sp@,%d1
        lea     KIMG+O_RESID,%a0
        moveb   %d0,%a0@(0,%d1:l)
        movel   %sp@+,%d1
        lea     %sp@(-8),%sp
        movem.l %d1/%a1,%sp@
        bsr.w   cs1_save
        movem.l %sp@,%d1/%a1
        lea     %sp@(8),%sp
        rts

| sa_save: d4 = bank, d1 = slot, d3 = an empty Kit: the slot's Part (the
| saved copy when it has one, else the working Part), Part scale and lock
| table into the Kit, named RESCUED, valid. Keeps d1-d7/a1-a6.
sa_save:
        lea     %sp@(-20),%sp
        movem.l %d1-%d2/%a1-%a3,%sp@
        movel   %d3,%d0
        bsr.w   kit_at
        moveal  %a0,%a3                 | a3 = the record
        movel   %d4,%d0
        bsr.w   bank_at
        moveal  %a0,%a2                 | a2 = the bank
        movel   %sp@,%d1
        movel   #PARTSZ,%d2
        mulu.l  %d1,%d2                 | d2 = slot * PARTSZ
        movel   #WORKOFF,%d0
        moveal  %a2,%a0
        addal   #SVALID,%a0
        tstb    %a0@(0,%d1:l)
        beq.s   1f
        movel   #SAVEDOFF,%d0
1:      addl    %d2,%d0
        pea     PARTSZ
        pea     %a2@(0,%d0:l)
        pea     %a3@(R_PAY)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        lea     T_RESCUED,%a0           | the name: the Part's would repeat its old Kit's
        moveal  %a3,%a1
        moveq   #7,%d1
2:      moveb   %a0@+,%a1@+
        subql   #1,%d1
        bpl.s   2b
        .if     SCKIT
        moveal  %a3,%a0
        movel   %d4,%d1
        lsll    #2,%d1
        addl    %sp@,%d1
        jsr     sc_kit_put
        .endif
        .if     MSCKIT
        movel   %d4,%d0
        movel   %sp@,%d1
        bsr.w   kmsc_s2k
        .endif
        movel   %d3,%d0
        bsr.w   set_valid
        moveq   #1,%d0
        movel   %d0,KDIRTY
        movem.l %sp@,%d1-%d2/%a1-%a3
        lea     %sp@(20),%sp
        rts

| st_spill: kits_stage's d4 = bank, d7 = the pattern's slot -> d3 = a slot
| whose edits went into the pool (the pattern's own first, else the one
| used longest ago), or -1. Clobbers d0-d2/a0/a4.
st_spill:
        movel   %d7,%d1
        bsr.s   sp_cand
        tstl    %d0
        beq.s   1f
        movel   %d7,%d3
        bra.s   8f
1:      moveq   #-1,%d3
        moveal  %d3,%a4
        moveq   #0,%d2
2:      cmpl    %d7,%d2
        beq.s   3f
        movel   %d2,%d1
        bsr.s   sp_cand
        tstl    %d0
        beq.s   3f
        movel   %d4,%d0
        lsll    #2,%d0
        addl    %d2,%d0
        lea     LRU,%a0
        movel   %a0@(0,%d0:l:4),%d0
        cmpl    %a4,%d0
        bcc.s   3f
        moveal  %d0,%a4
        movel   %d2,%d3
3:      addql   #1,%d2
        moveq   #4,%d0
        cmpl    %d2,%d0
        bne.s   2b
        tstl    %d3
        bmi.s   9f
8:      movel   %d3,%d1
        bsr.w   ed_spill
        tstl    %d0
        bne.s   9f
        moveq   #-1,%d3
9:      rts

| sp_cand: d4 = bank, d1 = slot -> d0 = 1 when nothing names the slot and
| RESID names a Kit for it. Keeps d1-d7/a1-a6.
sp_cand:
        bsr.w   slot_ok_named
        tstl    %d0
        beq.s   9f
        movel   %d4,%d0
        lsll    #2,%d0
        addl    %d1,%d0
        lea     KIMG+O_RESID,%a0
        moveb   %a0@(0,%d0:l),%d0
        andil   #0xff,%d0
        cmpil   #0xff,%d0
        beq.s   8f
        moveq   #1,%d0
        rts
8:      moveq   #0,%d0
9:      rts

| ed_clear: the pool empty, EDDIRTY clear. Clobbers d0, a0.
ed_clear:
        clrl    EDDIRTY
        lea     EDK,%a0
        moveq   #NEDIT,%d0
1:      clrb    %a0@+
        subql   #1,%d0
        bne.s   1b
        rts

| ed_find: d0 = Kit -> d0 = its entry or -1, a0 = the entry's record.
| Clobbers d1.
ed_find:
        movel   %d2,%sp@-
        addql   #1,%d0
        lea     EDK,%a0
        moveq   #0,%d1
1:      moveq   #0,%d2
        moveb   %a0@(0,%d1:l),%d2
        cmpl    %d0,%d2
        beq.s   2f
        addql   #1,%d1
        moveq   #NEDIT,%d2
        cmpl    %d1,%d2
        bne.s   1b
        moveq   #-1,%d0
        bra.s   9f
2:      movel   %d1,%d0
        movel   #REC,%d2
        mulu.l  %d1,%d2
        lea     EDREC,%a0
        addal   %d2,%a0
9:      movel   %sp@+,%d2
        rts

| ed_drop: d0 = Kit: its entry freed. Clobbers d0, d1, a0.
ed_drop:
        bsr.s   ed_find
        tstl    %d0
        bmi.s   9f
        lea     EDK,%a0
        clrb    %a0@(0,%d0:l)
        moveq   #1,%d0
        movel   %d0,EDDIRTY
9:      rts

| ed_spill: d4 = bank, d1 = slot -> d0 = 1 when the slot's working Part
| (and with MSCKIT its lock table) is in the pool under the Kit RESID
| names, 0 when the pool is full. Keeps d1-d7/a1-a6.
ed_spill:
        lea     %sp@(-16),%sp
        movem.l %d1-%d2/%a1/%a3,%sp@
        movel   %d4,%d0
        lsll    #2,%d0
        addl    %d1,%d0
        lea     KIMG+O_RESID,%a0
        moveq   #0,%d2
        moveb   %a0@(0,%d0:l),%d2       | d2 = the slot's Kit
        movel   %d2,%d0
        bsr.s   ed_find
        tstl    %d0
        bpl.s   3f                      | its entry, overwritten
        lea     EDK,%a0
        moveq   #0,%d0
1:      tstb    %a0@(0,%d0:l)
        beq.s   2f
        addql   #1,%d0
        moveq   #NEDIT,%d1
        cmpl    %d0,%d1
        bne.s   1b
        moveq   #0,%d0                  | full
        bra.s   9f
2:      movel   %d2,%d1
        addql   #1,%d1
        moveb   %d1,%a0@(0,%d0:l)
        movel   #REC,%d1
        mulu.l  %d0,%d1
        lea     EDREC,%a0
        addal   %d1,%a0
3:      moveal  %a0,%a3                 | a3 = the entry's record
        movel   %d4,%d0
        bsr.w   bank_at
        addal   #WORKOFF,%a0
        movel   %sp@,%d1
        movel   #PARTSZ,%d0
        mulu.l  %d1,%d0
        addal   %d0,%a0
        pea     PARTSZ
        movel   %a0,%sp@-
        pea     %a3@(R_PAY)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        .if     SCKIT
        moveal  %a3,%a0                 | the slot's Part scale with its edits
        movel   %d4,%d1
        lsll    #2,%d1
        addl    %sp@,%d1
        jsr     sc_kit_put
        .endif
        .if     MSCKIT
        movel   %d4,%d0
        movel   %sp@,%d1
        bsr.w   kmsc_s2k
        .endif
        moveq   #1,%d0
        movel   %d0,EDDIRTY
9:      movem.l %sp@,%d1-%d2/%a1/%a3
        lea     %sp@(16),%sp
        rts

| ed_restore: d0 = the Kit just loaded, d4 = bank, d1 = slot. With the
| Kit's edits in the pool: they become the slot's working Part, unsaved
| (with MSCKIT the lock table too), in CS1 for the current bank, and the
| entry is freed. Keeps d2-d7/a2-a6.
ed_restore:
        lea     %sp@(-20),%sp
        movem.l %d1-%d3/%a2-%a3,%sp@
        bsr.w   ed_find
        tstl    %d0
        bmi.w   9f
        lea     EDK,%a1
        clrb    %a1@(0,%d0:l)
        moveq   #1,%d0
        movel   %d0,EDDIRTY
        moveal  %a0,%a3                 | a3 = the entry's record
        bsr.w   rec_clamp
        movel   %d4,%d0
        bsr.w   bank_at
        moveal  %a0,%a2                 | a2 = the bank
        movel   %sp@,%d1
        movel   #PARTSZ,%d3
        mulu.l  %d1,%d3                 | d3 = slot * PARTSZ
        pea     PARTSZ
        pea     %a3@(R_PAY)
        movel   %a2,%d0
        addl    %d3,%d0
        addil   #WORKOFF,%d0
        movel   %d0,%sp@-
        jsr     MEMCPY
        lea     %sp@(12),%sp
        .if     SCKIT
        moveal  %a3,%a0                 | the edits' Part scale
        movel   %d4,%d1
        lsll    #2,%d1
        addl    %sp@,%d1
        jsr     sc_kit_get
        .endif
        movel   %sp@,%d1                | the unsaved bit
        moveq   #1,%d0
        lsll    %d1,%d0
        moveal  %a2,%a0
        addal   #MODBITS,%a0
        moveq   #0,%d1
        moveb   %a0@,%d1
        orl     %d0,%d1
        moveb   %d1,%a0@
        moveal  %a2,%a0
        addal   #BDIRTY,%a0
        moveq   #1,%d0
        movel   %d0,%a0@
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        cmpl    %d4,%d0
        bne.s   2f
        pea     PARTSZ
        pea     %a3@(R_PAY)
        movel   %d3,%d0
        addil   #CS1_WORK,%d0
        movel   %d0,%sp@-
        jsr     MEMCPY
        lea     %sp@(12),%sp
        movel   %sp@,%d1
        moveq   #1,%d0
        lsll    %d1,%d0
        moveq   #0,%d1
        moveb   CS1_MOD,%d1
        orl     %d0,%d1
        moveb   %d1,CS1_MOD
        moveq   #1,%d0
        movel   %d0,GDIRTY
2:
        .if     MSCKIT
        movel   %d4,%d0
        movel   %sp@,%d1
        bsr.w   kmsc_k2s
        .endif
9:      movem.l %sp@,%d1-%d3/%a2-%a3
        lea     %sp@(20),%sp
        rts

| set_pbyte: d0 = bank, d1 = pattern, d2 = slot; the bank's copy, CS1's
| for the current bank, and both marked for the bank writer. Keeps
| d2-d7/a2-a6.
set_pbyte:
        lea     %sp@(-8),%sp
        movem.l %d3-%d4,%sp@
        movel   %d0,%d3
        movel   %d1,%d4
        bsr.w   pbyte_at
        moveb   %d2,%a0@
        movel   %d3,%d0
        bsr.w   bank_at
        addal   #BDIRTY,%a0
        moveq   #1,%d0
        movel   %d0,%a0@
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        cmpl    %d3,%d0
        bne.s   1f
        movel   %d4,%d0
        movel   #PSTRIDE,%d1
        mulu.l  %d1,%d0
        addil   #CS1_PTN+PBYTE,%d0
        moveal  %d0,%a0
        moveb   %d2,%a0@
        moveq   #1,%d0
        movel   %d0,GDIRTY
1:      movem.l %sp@,%d3-%d4
        lea     %sp@(8),%sp
        rts

| ============================================================ LOAD / SAVE ==

| kits_load_current: d0 = Kit -> the current pattern plays it: the Kit in
| the current Part's saved copy, then the stock Part Reload.
kits_load_current:
        lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        movel   %d0,%d5
        bsr.w   ed_drop                 | LOAD KIT is the Kit as saved
        moveq   #0,%d6
        moveb   CUR_BANK,%d6
        moveq   #0,%d7
        moveb   CUR_PART,%d7
        andil   #3,%d7
        moveq   #0,%d4
        moveb   CUR_PTN,%d4
        andil   #15,%d4
        movel   %d6,%d0                 | UNDO KIT: what the pattern had
        lsll    #4,%d0
        addl    %d4,%d0
        lea     KIMG+O_ASSIGN,%a0
        moveq   #0,%d1
        moveb   %a0@(0,%d0:l),%d1
        cmpil   #0xff,%d1
        bne.s   1f
        movel   %d6,%d1
        lsll    #2,%d1
        addl    %d7,%d1
        lea     KIMG+O_RESID,%a1
        moveb   %a1@(0,%d1:l),%d1
1:      moveb   %d1,UNDOKIT
        moveb   %d5,%a0@(0,%d0:l)       | ASSIGN
        moveq   #1,%d0                  | the Kit as the slot's saved Part; the
        movel   %d0,LI_SAVEDONLY        | stock reload makes it the working one
        movel   %d5,%d0                 | (machine transitions from the Part
        movel   %d6,%d1                 | it replaces)
        movel   %d7,%d2
        bsr.w   load_into
        clrl    LI_SAVEDONLY
        movel   %d7,%sp@-
        jsr     P_RELOAD
        addql   #4,%sp
        moveq   #1,%d0                  | the screen as stock's FUNC+CUE leaves it
        movel   %d0,0x46c7c72c          | (0x4005e0a8..0x4005e0d8): drawn now,
        moveq   #-1,%d0                 | stopped or playing
        movel   %d0,%sp@-
        jsr     0x4004d948
        addql   #4,%sp
        jsr     0x40032208
        jsr     0x4004d640
        jsr     0x400486cc
        jsr     0x4006dbe8
        jsr     0x40077b00
        jsr     0x4002f2f8
        moveq   #1,%d0
        movel   %d0,KDIRTY
        bsr.w   cs1_save
        KITS_CLIENT_RELOAD
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

| kits_save_current: d0 = Kit, a0 = name (8 bytes) or 0 to keep the Kit's.
| The stock Part Save on the current Part; its tail fills the Kit.
kits_save_current:
        lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        movel   %d0,%d5
        moveal  %a0,%a4
        moveq   #0,%d6
        moveb   CUR_BANK,%d6
        moveq   #0,%d7
        moveb   CUR_PART,%d7
        andil   #3,%d7
        movel   %d6,%d0
        lsll    #2,%d0
        addl    %d7,%d0
        lea     KIMG+O_RESID,%a0
        moveb   %d5,%a0@(0,%d0:l)
        movel   %d7,%sp@-
        jsr     P_SAVE
        addql   #4,%sp
        movel   %d5,%d0
        bsr.w   kit_at
        moveal  %a0,%a3
        cmpl    #0,%a4
        beq.s   2f
        moveq   #7,%d1                  | the name, seven characters and a NUL
1:      moveb   %a4@+,%a3@+
        subql   #1,%d1
        bpl.s   1b
        clrb    %a3@(-1)
        movel   %d5,%d0
        bsr.w   kit_at
        moveal  %a0,%a3
2:      tstb    %a3@                    | a Kit has a name
        bne.s   3f
        lea     DEFNAME,%a1
        moveal  %a3,%a0
        moveq   #7,%d1
4:      moveb   %a1@+,%a0@+
        subql   #1,%d1
        bpl.s   4b
3:      movel   %d6,%d0                 | the stock Part's name: six characters
        bsr.w   bank_at
        movel   %d7,%d0
        mulu.w  #7,%d0
        addal   #PNAMES,%a0
        addal   %d0,%a0
        moveal  %a3,%a1
        bsr.w   name6
        movel   %d7,%d0                 | and its CS1 copy (the current bank)
        mulu.w  #7,%d0
        addil   #CS1_NAMES,%d0
        moveal  %d0,%a0
        moveal  %a3,%a1
        bsr.w   name6
        movel   %d6,%d0
        lsll    #4,%d0
        moveq   #0,%d1
        moveb   CUR_PTN,%d1
        andil   #15,%d1
        addl    %d1,%d0
        lea     KIMG+O_ASSIGN,%a0
        moveb   %d5,%a0@(0,%d0:l)
        movel   %d5,%d0
        bsr.w   set_valid
        moveq   #1,%d0
        movel   %d0,KDIRTY
        bsr.w   cs1_save
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

| ============================================================ the menus ====

| load_menu: UNDO KIT, then the 255 Kits; the cursor on the current Part's.
load_menu:
        tstl    T_OBJ
        bne.w   m_out
        tstl    M_OBJ
        beq.s   1f
        jmp     M_CLOSE                 | PART again closes it
1:      lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        moveq   #1,%d0
        bsr.w   labels                  | the rows, row 0 UNDO KIT
        lea     load_yes,%a0
        bsr.w   callbacks
        bsr.w   cur_kit
        addql   #1,%d0
        cmpil   #NUSE+1,%d0
        bcs.s   2f
        moveq   #0,%d0
2:      movel   %d0,MSEL
        pea     CBTAB
        pea     LBTAB
        pea     MSEL
        movel   %d0,%sp@-
        pea     LROWS
        lea     T_LOADKIT,%a0
        bsr.w   k_open
        lea     %sp@(20),%sp
        moveq   #1,%d0
        movel   %d0,MOWN
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
m_out:  rts

| save_menu (EDIT KIT with MACHINE ARP): SAVE ALL KITS, then the 255 Kits; the cursor on SAVE ALL KITS,
| the list's top row.
save_menu:
        tstl    T_OBJ
        bne.s   m_out
        tstl    M_OBJ
        beq.s   1f
        jmp     M_CLOSE
1:      lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        moveq   #0,%d0
        bsr.w   labels
        lea     save_yes,%a0
        bsr.w   callbacks
        moveq   #0,%d0                  | row 0, SAVE ALL KITS
        movel   %d0,MSEL
        pea     CBTAB
        pea     LBTAB
        pea     MSEL
        movel   %d0,%sp@-
        pea     LROWS
        .if     HAVE_NOTES              | the scale and saved chords beside the list
        jsr     ch_km_open
        .endif
        lea     T_SAVEKIT,%a0
        bsr.w   k_open
        lea     %sp@(20),%sp
        .if     HAVE_NOTES
        jsr     ch_km_opened
        .endif
        moveq   #2,%d0
        movel   %d0,MOWN
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

| k_open: the stock list (M_OPEN's arguments: count, sel, &sel, labels,
| callbacks) in a titled window, a0 the title. As M_OPEN 0x4006d94c, but
| the window is style 1 with the title band (the stock sample pool's, as
| ANALOG BD's engine list) and LTITLE taller; kits_ldraw draws its rows
| below the band. The stock list's keys run as for M_OPEN's.
k_open:
        lea     %sp@(-28),%sp
        movem.l %d2-%d4/%a2-%a5,%sp@
        moveal  %a0,%a5                 | the title
        movel   %sp@(32),%d3            | count
        moveal  %sp@(44),%a2            | labels
        moveq   #0,%d4                  | the widest label
        moveq   #0,%d2
        lea     TXT_W,%a4
1:      cmpl    %d3,%d2
        bge.s   2f
        movel   %a2@(0,%d2:l:4),%sp@-
        pea     -1
        pea     FONT
        jsr     %a4@
        lea     %sp@(12),%sp
        cmpl    %d4,%d0
        ble.s   3f
        movel   %d0,%d4
3:      addql   #1,%d2
        bra.s   1b
2:      movel   %d3,%sp@-
        pea     LVIS
        pea     M_SCROLL
        jsr     M_SETUP
        lea     %sp@(12),%sp
        movel   %sp@(36),%sp@-          | sel
        pea     M_SCROLL
        jsr     M_SETSEL
        addql   #8,%sp
        movel   %sp@(48),%d0
        movel   %d0,M_CBS
        movel   %a2,M_LABELS
        movel   %sp@(40),%d0
        movel   %d0,M_SELP
        pea     M_CLOSE
        pea     1                       | style 1: the title band
        clrl    %sp@-
        clrl    %sp@-
        moveq   #35+LTITLE,%d0          | the stock list's 35 (4 rows) and the band
        addil   #16,%d4
        .if     HAVE_NOTES
        tstb    ch_km                   | EDIT KIT: NOTE SETUP's size
        beq.s   5f
        moveq   #0x40,%d0
        moveq   #0x73,%d4
5:
        .endif
        movel   %d0,%sp@-
        movel   %d4,%sp@-
        jsr     W_NEW
        lea     %sp@(24),%sp
        movel   %d0,M_OBJ
        beq.s   4f
        clrl    %sp@-
        movel   %a5,%sp@-
        movel   %d0,%sp@-
        jsr     W_TITLE
        lea     %sp@(12),%sp
        pea     0x400ce0c4
        jsr     W_SHOW
        addql   #4,%sp
        jsr     M_REDRAW
4:      movem.l %sp@,%d2-%d4/%a2-%a5
        lea     %sp@(28),%sp
        rts

| 0x4006d784, the stock list's draw: KITS' lists (its callbacks open)
| are drawn below the title band, as the stock draw does them (the up
| and down marks, the labels, the cursor bar); any other list is stock's.
kits_ldraw:
        movel   M_CBS,%d0
        cmpil   #CBTAB,%d0
        beq.s   1f
        lea     %sp@(-24),%sp           | displaced
        movem.l %d2-%d3/%a2-%a5,%sp@
        jmp     0x4006d78c
1:
        .if     HAVE_NOTES
        tstb    ch_km
        beq.s   2f
        jmp     ch_km_draw              | CHORDS FACTORY's: the list, and what is beside it
2:
        .endif
        bsr.w   k_draw
        rts

| k_draw -> d0 1 when it drew KITS' list
k_draw:
        lea     %sp@(-24),%sp
        movem.l %d2-%d4/%a2-%a4,%sp@
        moveq   #0,%d0
        movel   M_OBJ,%d1
        beq.w   9f
        moveal  %d1,%a2
        movel   %a2,%d3
        addil   #36,%d3                 | the surface
        movel   %a2@(40),%d4
        subil   #LTITLE,%d4             | the stock list's height: rows hang from it
        movel   %d3,%sp@-
        jsr     S_CLEAR
        addql   #4,%sp
        lea     DRAWSTR,%a3
        tstl    M_SCROLL
        ble.s   1f
        pea     0x400b4315              | the up mark
        pea     1
        movel   %d4,%d0
        subql   #8,%d0
        subql   #1,%d0
        movel   %d0,%sp@-
        movel   %a2@(36),%d0
        subql   #8,%d0
        subql   #1,%d0
        movel   %d0,%sp@-
        movel   %d3,%sp@-
        pea     FONT
        jsr     %a3@
        lea     %sp@(24),%sp
1:      movel   M_VIS,%d0
        addl    M_SCROLL,%d0
        cmpl    M_COUNT,%d0
        bge.s   2f
        pea     0x400b4317              | the down mark
        pea     1
        movel   %d4,%d0
        subil   #30,%d0
        movel   %d0,%sp@-
        movel   %a2@(36),%d0
        subql   #8,%d0
        subql   #1,%d0
        movel   %d0,%sp@-
        movel   %d3,%sp@-
        pea     FONT
        jsr     %a3@
        lea     %sp@(24),%sp
2:      moveq   #0,%d2                  | the rows
        subal   %a4,%a4                 | -7 a row
3:      movel   M_VIS,%d0
        movel   M_COUNT,%d1
        cmpl    %d1,%d0
        ble.s   4f
        movel   %d1,%d0
4:      cmpl    %d2,%d0
        ble.s   8f
        movel   %d2,%d0
        addl    M_SCROLL,%d0
        moveal  M_LABELS,%a0
        movel   %a0@(0,%d0:l:4),%sp@-
        pea     -1
        movel   %d4,%d0
        subql   #8,%d0
        subql   #1,%d0
        addl    %a4,%d0
        movel   %d0,%sp@-
        pea     4
        movel   %d3,%sp@-
        pea     FONT
        jsr     %a3@
        lea     %sp@(24),%sp
        movel   %d2,%d0
        addl    M_SCROLL,%d0
        cmpl    M_ROW,%d0
        bne.s   5f
        movel   %d4,%d1                 | the cursor bar, as stock's
        subql   #4,%d1
        addl    %a4,%d1
        pea     -1
        movel   %d1,%d0
        subql   #6,%d0
        movel   %d0,%sp@-
        movel   %a2@(36),%d0
        subql   #5,%d0
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        pea     3
        movel   %d3,%sp@-
        jsr     INVERT
        lea     %sp@(24),%sp
5:      addql   #1,%d2
        subql   #7,%a4
        bra.w   3b
8:      moveq   #1,%d0
        movel   %d0,0x46c7c72c          | redraw
9:      movem.l %sp@,%d2-%d4/%a2-%a4
        lea     %sp@(24),%sp
        rts

| cur_kit -> d0 = the Kit in the current Part's slot (0xff none).
cur_kit:
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        lsll    #2,%d0
        moveq   #0,%d1
        moveb   CUR_PART,%d1
        andil   #3,%d1
        addl    %d1,%d0
        lea     KIMG+O_RESID,%a0
        moveq   #0,%d1
        moveb   %a0@(0,%d0:l),%d1
        movel   %d1,%d0
        rts

| the LOAD KIT row's YES: row 0 = UNDO KIT, then the Kits
load_yes:
        movel   MSEL,%d0
        tstl    %d0
        bne.s   1f
        moveq   #0,%d0
        moveb   UNDOKIT,%d0
        cmpil   #0xff,%d0
        bne.s   2f
        pea     0x30
        pea     T_NOUNDO
        jsr     NOTIFY
        addql   #8,%sp
        rts
1:      subql   #1,%d0
2:      movel   %d0,%sp@-
        bsr.w   is_valid
        tstl    %d0
        bne.s   3f
        addql   #4,%sp
        pea     0x30
        pea     T_EMPTY
        jsr     NOTIFY
        addql   #8,%sp
        rts
3:      movel   %sp@+,%d0
        bsr.w   kits_load_current
        pea     0x30
        pea     T_LOADED
        jsr     NOTIFY
        addql   #8,%sp
        rts

| the SAVE KIT row's YES: row 0 SAVE ALL KITS; on a Kit, FUNC held saves
| now under the Kit's name (quick save), else the name editor first.
save_yes:
        movel   MSEL,%d0
        beq.w   save_all
        subql   #1,%d0
        cmpil   #NUSE,%d0
        bcc.s   9f
        movel   %d0,SAVEK
        pea     KFUNC
        jsr     PUSHED
        addql   #4,%sp
        tstl    %d0
        beq.s   1f
        movel   SAVEK,%d0
        suba.l  %a0,%a0
        bsr.w   kits_save_current
        pea     0x30
        pea     T_SAVED
        jsr     NOTIFY
        addql   #8,%sp
9:      rts
1:      movel   SAVEK,%d0               | the name to edit: the Kit's, or NEW KIT
        bsr.w   kit_at
        lea     NAMEBUF,%a1
        moveq   #7,%d1
2:      moveb   %a0@+,%a1@+
        subql   #1,%d1
        bpl.s   2b
        clrb    NAMEBUF+7
        movel   SAVEK,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   3f
        tstb    NAMEBUF
        bne.s   4f
3:      lea     DEFNAME,%a0
        lea     NAMEBUF,%a1
        moveq   #7,%d1
5:      moveb   %a0@+,%a1@+
        subql   #1,%d1
        bpl.s   5b
4:      pea     save_named
        pea     1
        pea     NAMEBUF
        pea     T_KITNAME
        pea     7
        jsr     T_OPEN
        lea     %sp@(20),%sp
        rts

| save_all: SAVE ALL KITS. The stock Part Save on each of the current
| bank's four slots, as stock's SAVE ALL: the Part Save's tail
| (kits_st_partsaved) fills the Kit each slot holds; a slot with no Kit gets
| the plain Part Save. Then every edit pool entry into its Kit (beyond
| stock: nothing unsaved is left to lose at the next project load).
save_all:
        lea     %sp@(-12),%sp
        movem.l %d2-%d3/%a3,%sp@
        moveq   #0,%d2
1:      movel   %d2,%sp@-
        jsr     P_SAVE
        addql   #4,%sp
        addql   #1,%d2
        moveq   #4,%d0
        cmpl    %d2,%d0
        bne.s   1b
        moveq   #0,%d2                  | the edit pool
2:      lea     EDK,%a0
        moveq   #0,%d3
        moveb   %a0@(0,%d2:l),%d3
        tstl    %d3
        beq.s   3f
        subql   #1,%d3                  | d3 = the entry's Kit
        movel   %d3,%d0
        moveq   #-1,%d1                 | saved from no slot
        bsr.w   others_mark
        movel   #REC,%d0
        mulu.l  %d2,%d0
        lea     EDREC,%a0
        addal   %d0,%a0
        moveal  %a0,%a3
        movel   %d3,%d0
        bsr.w   kit_at                  | a0 = the Kit's record
        pea     REC-R_PAY               | the Part (and with MSCKIT its locks)
        pea     %a3@(R_PAY)
        pea     %a0@(R_PAY)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        movel   %d3,%d0
        bsr.w   set_valid               | drops the entry
        movel   %d3,%d0
        bsr.w   others_refresh
        moveq   #1,%d0
        movel   %d0,KDIRTY
3:      addql   #1,%d2
        moveq   #NEDIT,%d0
        cmpl    %d2,%d0
        bne.s   2b
        bsr.w   cs1_save
        pea     0x30
        pea     T_ALLSAVED
        jsr     NOTIFY
        addql   #8,%sp
        movem.l %sp@,%d2-%d3/%a3
        lea     %sp@(12),%sp
        rts

| the name editor's done (confirmed)
save_named:
        tstl    %sp@(4)
        beq.s   1f
        movel   SAVEK,%d0
        lea     NAMEBUF,%a0
        bsr.w   kits_save_current
        pea     0x30
        pea     T_SAVED
        jsr     NOTIFY
        addql   #8,%sp
1:      rts

| labels: d0 = 1 for the LOAD list (row 0 UNDO KIT), 0 for the SAVE list
| (row 0 SAVE ALL KITS). Then the Kits: rows "NNN name",
| "*" after a Kit no pattern plays, "NNN ---" for an empty Kit.
labels:
        lea     %sp@(-28),%sp
        movem.l %d2-%d5/%a2-%a4,%sp@
        movel   %d0,%d5
        lea     REFD,%a0                | which Kits an assignment names
        moveq   #7,%d1
1:      clrl    %a0@+
        subql   #1,%d1
        bpl.s   1b
        lea     KIMG+O_ASSIGN,%a0
        lea     REFD,%a1
        movel   #255,%d2
2:      moveq   #0,%d0
        moveb   %a0@(0,%d2:l),%d0
        cmpil   #0xff,%d0
        beq.s   3f
        movel   %d0,%d1
        lsrl    #3,%d1
        andil   #7,%d0
        bset    %d0,%a1@(0,%d1:l)
3:      subql   #1,%d2
        bpl.s   2b
        lea     LBTAB,%a3
        lea     LBUF,%a4
        lea     T_SAVEALL,%a0           | row 0: SAVE ALL KITS, or UNDO KIT
        tstl    %d5
        beq.s   4f
        lea     T_UNDO,%a0
4:      movel   %a0,%a3@+
        moveq   #0,%d2
5:      movel   %a4,%a3@+
        movel   %d2,%d0
        bsr.w   is_valid
        tstl    %d0
        bne.s   6f
        movel   %d2,%d0
        addql   #1,%d0
        movel   %d0,%sp@-
        pea     F_EMPTY
        movel   %a4,%sp@-
        jsr     SPRINTF
        lea     %sp@(12),%sp
        bra.s   8f
6:      lea     T_SPACE,%a2
        movel   %d2,%d0
        lsrl    #3,%d0
        lea     REFD,%a1
        moveb   %a1@(0,%d0:l),%d0
        movel   %d2,%d1
        andil   #7,%d1
        btst    %d1,%d0
        bne.s   7f
        lea     T_STAR,%a2
7:      movel   %d2,%d0
        bsr.w   kit_at
        movel   %a2,%sp@-
        movel   %a0,%sp@-
        movel   %d2,%d0
        addql   #1,%d0
        movel   %d0,%sp@-
        pea     F_ROW
        movel   %a4,%sp@-
        jsr     SPRINTF
        lea     %sp@(20),%sp
8:      lea     %a4@(16),%a4
        addql   #1,%d2
        cmpil   #NUSE,%d2
        bne.w   5b
        movem.l %sp@,%d2-%d5/%a2-%a4
        lea     %sp@(28),%sp
        rts

| callbacks: a0 = the YES handler for every row
callbacks:
        lea     CBTAB,%a1
        movel   #LROWS-1,%d0
1:      movel   %a0,%a1@+
        subql   #1,%d0
        bpl.s   1b
        rts

| ============================================================ the files ====

| path: a0 = format ("%s/kits.work"), a1 = 260 bytes. d0/d1/a0/a1 clobbered.
path:   movel   %a2,%sp@-
        movel   %a3,%sp@-
        moveal  %a0,%a2
        moveal  %a1,%a3
        clrl    %sp@-
        clrl    %sp@-
        jsr     PROJDIR
        addql   #8,%sp
        movel   %d0,%sp@-
        movel   %a2,%sp@-
        movel   %a3,%sp@-
        jsr     SPRINTF
        lea     %sp@(12),%sp
        movel   %sp@+,%a3
        movel   %sp@+,%a2
        rts

| fopen: a0 = path, a1 = mode -> d0 (< 0: failed)
fopen:  pea     IOB_LEN
        pea     IOB
        movel   %a1,%sp@-
        movel   %a0,%sp@-
        pea     FOBJ
        jsr     F_OPEN
        lea     %sp@(20),%sp
        rts
| fio: a0 = buffer, d0 = length, a1 = F_READ or F_WRITE -> d0 (1 = done)
fio:    movel   %d0,%sp@-
        movel   %a0,%sp@-
        pea     FOBJ
        jsr     %a1@
        lea     %sp@(12),%sp
        rts
fclose: pea     FOBJ
        jsr     F_CLOSE
        addql   #4,%sp
        rts

| write_if_dirty: kits.work when READY, KDIRTY and the file may be written.
write_if_dirty:
        tstl    READY
        beq.s   1f
        tstl    KDIRTY
        beq.s   1f
        tstl    NOWRITE
        bne.s   1f
        bsr.w   write_kits
        tstl    %d0
        bne.s   1f
        clrl    KDIRTY
1:      rts

| write_kits -> d0 = 0 when kits.work holds KIMG. Keeps d2-d7/a2-a6.
write_kits:
        movel   %d2,%sp@-
        tstl    KBACKUP
        beq.s   wk_nb
        clrl    KBACKUP                 | the refused file kept as kits.bak
        lea     FMT_WORK,%a0
        lea     PSRC,%a1
        bsr.w   path
        lea     FMT_BAK,%a0
        lea     PATH,%a1
        bsr.w   path
        clrl    %sp@-
        pea     PSRC
        pea     PATH
        jsr     F_COPY
        lea     %sp@(12),%sp
wk_nb:
        lea     KIMG,%a0
        movel   #MAGIC,%d0
        movel   %d0,%a0@
        moveq   #VERSION,%d0
        movel   %d0,%a0@(4)
        movel   #IMG_LEN,%d0
        movel   %d0,%a0@(8)
        .if     MSCKIT
        clrl    WK_REC
        .if     NTKIT
        bsr.w   lib_nonotes
        tstl    %d0
        beq.s   1f
        .endif
        bsr.w   lib_nobus
        lea     KIMG,%a0
        tstl    %d0
        beq.s   12f
        moveq   #2,%d0                  | no Kit has bus settings: a version 2 file,
        movel   %d0,%a0@(4)             | which every release with MIDI SCENES reads
        movel   #IMG2_LEN,%d0
        movel   #REC2,%d1
        bra.s   13f
12:
        .if     NTKIT
        moveq   #3,%d0                  | nor notes: version 3
        movel   %d0,%a0@(4)
        movel   #IMG3_LEN,%d0
        movel   #REC3,%d1
        .else
        bra.s   1f
        .endif
13:     movel   %d0,%a0@(8)
        movel   %d1,WK_REC
        bsr.w   short_crc
        bra.s   2f
1:
        .endif
        lea     KIMG+HDR_LEN,%a0
        movel   #IMG_LEN-HDR_LEN,%d0
        bsr.w   crc32
2:      movel   %d0,KIMG+12
        lea     FMT_WORK,%a0
        lea     PATH,%a1
        bsr.w   path
        lea     PATH,%a0
        lea     MODE_W,%a1
        bsr.w   fopen
        tstl    %d0
        bmi.s   8f
        .if     MSCKIT
        tstl    WK_REC
        beq.s   3f
        bsr.w   short_write
        bra.s   4f
3:
        .endif
        lea     KIMG,%a0
        movel   #IMG_LEN,%d0
        lea     F_WRITE,%a1
        bsr.w   fio
4:      movel   %d0,%d2
        bsr.w   fclose
        subql   #1,%d2
        bne.s   8f
        moveq   #0,%d0
        bra.s   9f
8:      addql   #1,CNT_IOERR
        moveq   #-1,%d0
9:      movel   %sp@+,%d2
        rts

        .if     MSCKIT
| lib_nobus -> d0 = 1 when every record's bus settings are the defaults.
| Keeps d2-d7/a2-a6.
lib_nobus:
        movel   %d2,%sp@-
        lea     AXBLK,%a0
        jsr     ax_kit_blank
        lea     KIMG+O_LIB+R_AX,%a0
        movel   #NKITS,%d2
1:      bsr.s   rec_nobus
        tstl    %d0
        beq.s   9f
        lea     %a0@(REC),%a0
        subql   #1,%d2
        bne.s   1b
9:      movel   %sp@+,%d2
        rts

| rec_nobus: a0 = a record's bus settings -> d0 = 1 when they are AXBLK's,
| the defaults. Keeps a0, d2-d7/a2-a6.
rec_nobus:
        movel   %a0,%sp@-
        lea     AXBLK,%a1
        moveq   #AXSZ/4,%d1
1:      movel   %a0@+,%d0
        cmpl    %a1@+,%d0
        bne.s   2f
        subql   #1,%d1
        bne.s   1b
        moveq   #1,%d0
        bra.s   3f
2:      moveq   #0,%d0
3:      moveal  %sp@+,%a0
        rts

        .if     NTKIT
| lib_nonotes -> d0 = 1 when no record keeps a chord or arp setting.
| Keeps d2-d7/a2-a6.
lib_nonotes:
        movel   %d2,%sp@-
        lea     KIMG+O_LIB+R_NT,%a0
        movel   #NKITS,%d2
1:      bsr.s   rec_nonotes
        tstl    %d0
        beq.s   9f
        lea     %a0@(REC),%a0
        subql   #1,%d2
        bne.s   1b
9:      movel   %sp@+,%d2
        rts

| rec_nonotes: a0 = a record's notes -> d0 = 1 when they are all zeros.
| Clobbers d1, a1.
rec_nonotes:
        moveal  %a0,%a1
        moveq   #NTSZ/4,%d1
1:      tstl    %a1@+
        bne.s   2f
        subql   #1,%d1
        bne.s   1b
        moveq   #1,%d0
        rts
2:      moveq   #0,%d0
        rts
        .endif

| short_crc -> d0 = the CRC-32 of KIMG as an older version's file holds it:
| the first WK_REC bytes of each record. Keeps d2-d7/a2-a6.
short_crc:
        movel   %d2,%sp@-
        movel   %a2,%sp@-
        lea     KIMG+HDR_LEN,%a0
        movel   #O_LIB-HDR_LEN,%d0
        bsr.w   crc32
        lea     KIMG+O_LIB,%a2
        movel   #NKITS,%d2
1:      moveal  %a2,%a0
        movel   WK_REC,%d0
        bsr.w   crc_more
        lea     %a2@(REC),%a2
        subql   #1,%d2
        bne.s   1b
        moveal  %sp@+,%a2
        movel   %sp@+,%d2
        rts

| short_write: KIMG into the open file, WK_REC bytes a record -> d0 (1 =
| done). Keeps d2-d7/a2-a6.
short_write:
        movel   %d2,%sp@-
        movel   %a2,%sp@-
        lea     KIMG,%a0
        movel   #O_LIB,%d0
        lea     F_WRITE,%a1
        bsr.w   fio
        lea     KIMG+O_LIB,%a2
        movel   #NKITS,%d2
1:      moveq   #1,%d1
        cmpl    %d0,%d1
        bne.s   2f
        moveal  %a2,%a0
        movel   WK_REC,%d0
        lea     F_WRITE,%a1
        bsr.w   fio
        lea     %a2@(REC),%a2
        subql   #1,%d2
        bne.s   1b
2:      moveal  %sp@+,%a2
        movel   %sp@+,%d2
        rts
        .endif

| read_kits -> d0 = 0 read and checked, 1 missing, 2 present but refused.
| A refused file leaves KIMG unknown; the caller decides.
read_kits:
        movel   %d2,%sp@-
        lea     FMT_WORK,%a0
        lea     PATH,%a1
        bsr.w   path
        lea     PATH,%a0
        lea     MODE_R,%a1
        bsr.w   fopen
        tstl    %d0
        bpl.s   1f
        moveq   #1,%d0
        bra.w   9f
1:      lea     KIMG,%a0
        moveq   #HDR_LEN,%d0
        lea     F_READ,%a1
        bsr.w   fio
        subql   #1,%d0
        bne.s   7f
        lea     KIMG,%a0
        movel   %a0@,%d0
        cmpil   #MAGIC,%d0
        bne.s   7f
        .if     MSCKIT
        moveq   #1,%d0
        cmpl    %a0@(4),%d0
        beq.w   rk_v1
        moveq   #2,%d0
        cmpl    %a0@(4),%d0
        beq.w   rk_v2
        .if     NTKIT
        moveq   #3,%d0
        cmpl    %a0@(4),%d0
        beq.w   rk_v3
        .endif
        .endif
        moveq   #VERSION,%d0
        cmpl    %a0@(4),%d0
        bne.s   7f
        movel   %a0@(8),%d0
        cmpil   #IMG_LEN,%d0
        bne.s   7f
        lea     KIMG+HDR_LEN,%a0
        movel   #IMG_LEN-HDR_LEN,%d0
        lea     F_READ,%a1
        bsr.w   fio
        subql   #1,%d0
        bne.s   7f
        bsr.w   fclose
        lea     KIMG+HDR_LEN,%a0
        movel   #IMG_LEN-HDR_LEN,%d0
        bsr.w   crc32
        cmpl    KIMG+12,%d0
        bne.s   6f
        moveq   #0,%d0
        bra.s   9f
7:      bsr.w   fclose
6:      addql   #1,CNT_BADFILE
        moveq   #2,%d0
9:      movel   %sp@+,%d2
        rts
        .if     MSCKIT
| a version 1 file: read as it is, checked as it is, then each Kit moves to
| its place in KIMG with an empty table; the file is due for rewriting.
rk_v1:  movel   %a0@(8),%d0
        cmpil   #IMG1_LEN,%d0
        bne.w   7b
        lea     KIMG+HDR_LEN,%a0
        movel   #IMG1_LEN-HDR_LEN,%d0
        lea     F_READ,%a1
        bsr.w   fio
        subql   #1,%d0
        bne.w   7b
        bsr.w   fclose
        lea     KIMG+HDR_LEN,%a0
        movel   #IMG1_LEN-HDR_LEN,%d0
        bsr.w   crc32
        cmpl    KIMG+12,%d0
        bne.w   6b
        movel   #REC1,%d0
        movel   %d0,EXPSRC
        bsr.w   kmsc_expand
        moveq   #1,%d0
        movel   %d0,KDIRTY
        moveq   #0,%d0
        bra.w   9b
| a version 2 file: its Kits keep their tables and get no bus controls. A
| version 3: they get no notes. Neither is due for rewriting.
rk_v2:  movel   #REC2,%d1
        .if     NTKIT
        bra.s   1f
rk_v3:  movel   #REC3,%d1
1:
        .endif
        movel   %d1,EXPSRC
        movel   %a0@(8),%d0
        movel   #NKITS,%d2
        mulu.l  %d2,%d1
        addil   #O_LIB-HDR_LEN,%d1
        movel   %d1,%d2                 | what follows the header
        subil   #HDR_LEN,%d0
        cmpl    %d1,%d0
        bne.w   7b
        lea     KIMG+HDR_LEN,%a0
        lea     F_READ,%a1
        bsr.w   fio
        subql   #1,%d0
        bne.w   7b
        bsr.w   fclose
        lea     KIMG+HDR_LEN,%a0
        movel   %d2,%d0
        bsr.w   crc32
        cmpl    KIMG+12,%d0
        bne.w   6b
        bsr.w   kmsc_expand
        moveq   #0,%d0
        bra.w   9b
        .endif


| ================================================= the edit pool's file ====
| kitsedit.work: a 16-byte header (EMAGIC, EVERSION, REC, the CRC-32 of
| what follows), EDK (NEDIT bytes), then the record of each entry in use,
| in EDK's order. EDLEN is a record's length in the file: with MIDI SCENES
| REC2 while no entry has bus settings, REC3 while none has notes, else REC;
| a file of any, or of REC1, is read. Any other is refused: the pool stays
| empty.

| copy: a0 = the destination's format, a1 = the source's -> d0 (< 0:
| failed). Clobbers d1, a0, a1.
copy:   movel   %a1,%sp@-
        lea     PSRC,%a1
        bsr.w   path
        moveal  %sp@+,%a0
        lea     PATH,%a1
        bsr.w   path
        clrl    %sp@-
        pea     PATH
        pea     PSRC
        jsr     F_COPY
        lea     %sp@(12),%sp
        rts

| pool_if_dirty: kitsedit.work when the pool changed. pool_write: whether
| or not it did. Both only when READY and the files may be written.
pool_if_dirty:
        tstl    EDDIRTY
        beq.s   1f
pool_write:
        tstl    READY
        beq.s   1f
        tstl    NOWRITE
        bne.s   1f
        bra.w   write_pool
1:      rts

| pool_rec: d0 = an entry -> a0 = its record. Clobbers d0, d1.
pool_rec:
        movel   #REC,%d1
        mulu.l  %d1,%d0
        lea     EDREC,%a0
        addal   %d0,%a0
        rts

| pool_crc -> d0 = the CRC-32 of EDK and, in order, each entry's record.
| Keeps d2-d7/a2-a6.
pool_crc:
        movel   %d2,%sp@-
        lea     EDK,%a0
        moveq   #NEDIT,%d0
        bsr.w   crc32
        moveq   #0,%d2
1:      lea     EDK,%a0
        tstb    %a0@(0,%d2:l)
        beq.s   2f
        movel   %d1,%sp@-
        movel   %d2,%d0
        bsr.s   pool_rec
        movel   %sp@+,%d1
        movel   EDLEN,%d0
        bsr.w   crc_more
2:      addql   #1,%d2
        moveq   #NEDIT,%d0
        cmpl    %d2,%d0
        bne.s   1b
        movel   %d1,%d0
        notl    %d0
        movel   %sp@+,%d2
        rts

| pool_io: d2 = 0, a1 = F_READ or F_WRITE: each entry's record EDK names,
| d2 counting the entries -> d0 = 1 when every one moved. Clobbers d0, d1,
| d2, a0; keeps a1.
pool_io:
1:      lea     EDK,%a0
        tstb    %a0@(0,%d2:l)
        beq.s   2f
        movel   %d2,%d0
        bsr.s   pool_rec
        movel   %a1,%sp@-
        movel   EDLEN,%d0
        bsr.w   fio
        moveal  %sp@+,%a1
        subql   #1,%d0
        bne.s   8f
2:      addql   #1,%d2
        moveq   #NEDIT,%d0
        cmpl    %d2,%d0
        bne.s   1b
        moveq   #1,%d0
        rts
8:      moveq   #0,%d0
        rts

| write_pool -> d0 = 0 when kitsedit.work holds the pool, else counted
| (CNT_IOERR). Keeps d2-d7/a2-a6.
write_pool:
        movel   %d2,%sp@-
        movel   #REC,%d0
        movel   %d0,EDLEN
        .if     MSCKIT
        lea     AXBLK,%a0
        jsr     ax_kit_blank
        .if     NTKIT
        moveq   #0,%d2
4:      lea     EDK,%a0
        tstb    %a0@(0,%d2:l)
        beq.s   5f
        movel   %d2,%d0
        bsr.w   pool_rec
        lea     %a0@(R_NT),%a0
        bsr.w   rec_nonotes
        tstl    %d0
        beq.s   3f
5:      addql   #1,%d2
        moveq   #NEDIT,%d0
        cmpl    %d2,%d0
        bne.s   4b
        movel   #REC3,%d0               | no entry has notes
        movel   %d0,EDLEN
        .endif
        moveq   #0,%d2
1:      lea     EDK,%a0
        tstb    %a0@(0,%d2:l)
        beq.s   2f
        movel   %d2,%d0
        bsr.w   pool_rec
        lea     %a0@(R_AX),%a0
        bsr.w   rec_nobus
        tstl    %d0
        beq.s   3f
2:      addql   #1,%d2
        moveq   #NEDIT,%d0
        cmpl    %d2,%d0
        bne.s   1b
        movel   #REC2,%d0               | no entry has bus settings
        movel   %d0,EDLEN
3:
        .endif
        bsr.w   pool_crc
        lea     EDHDR,%a0
        movel   %d0,%a0@(12)
        movel   #EMAGIC,%d0
        movel   %d0,%a0@
        moveq   #EVERSION,%d0
        movel   %d0,%a0@(4)
        movel   EDLEN,%d0
        movel   %d0,%a0@(8)
        lea     FMT_EWORK,%a0
        lea     PATH,%a1
        bsr.w   path
        lea     PATH,%a0
        lea     MODE_W,%a1
        bsr.w   fopen
        tstl    %d0
        bmi.s   8f
        lea     EDHDR,%a0               | the header and EDK, one block
        moveq   #EHDR_LEN+NEDIT,%d0
        lea     F_WRITE,%a1
        bsr.w   fio
        subql   #1,%d0
        bne.s   7f
        moveq   #0,%d2
        lea     F_WRITE,%a1
        bsr.w   pool_io
        subql   #1,%d0
        bne.s   7f
        bsr.w   fclose
        clrl    EDDIRTY
        moveq   #0,%d0
        bra.s   9f
7:      bsr.w   fclose
8:      addql   #1,CNT_IOERR
        moveq   #-1,%d0
9:      movel   %sp@+,%d2
        rts

| read_pool: kitsedit.work into the pool, which kinit or the caller
| emptied. No file: it stays empty. A file refused (its header or its CRC)
| leaves it empty too, counted (CNT_BADFILE). Keeps d2-d7/a2-a6.
read_pool:
        movel   %d2,%sp@-
        lea     FMT_EWORK,%a0
        lea     PATH,%a1
        bsr.w   path
        lea     PATH,%a0
        lea     MODE_R,%a1
        bsr.w   fopen
        tstl    %d0
        bmi.w   9f
        lea     EDHDR,%a0
        moveq   #EHDR_LEN+NEDIT,%d0
        lea     F_READ,%a1
        bsr.w   fio
        subql   #1,%d0
        bne.w   7f
        lea     EDHDR,%a0
        movel   %a0@,%d0
        cmpil   #EMAGIC,%d0
        bne.w   7f
        moveq   #EVERSION,%d0
        cmpl    %a0@(4),%d0
        bne.w   7f
        movel   %a0@(8),%d0
        movel   %d0,EDLEN
        cmpil   #REC,%d0
        beq.s   1f
        .if     MSCKIT
        cmpil   #REC3,%d0
        beq.s   1f
        cmpil   #REC2,%d0
        beq.s   1f
        cmpil   #REC1,%d0
        beq.s   1f
        .endif
        bra.w   7f
1:      moveq   #0,%d2
        lea     F_READ,%a1
        bsr.w   pool_io
        subql   #1,%d0
        bne.w   7f
        bsr.w   fclose
        bsr.w   pool_crc
        cmpl    EDHDR+12,%d0
        bne.s   6f
        .if     MSCKIT
        moveq   #0,%d2                  | what a shorter record lacks: no locks, the bus defaults
1:      movel   %d2,%d0
        bsr.w   pool_rec
        movel   EDLEN,%d0
        cmpil   #REC,%d0
        beq.s   8f
        cmpil   #REC2,%d0
        beq.s   2f
        .if     NTKIT
        cmpil   #REC3,%d0
        beq.s   4f
        .endif
        bsr.w   kmsc_blank
        bra.s   3f
        .if     NTKIT
4:      bsr.w   nt_blank
        bra.s   3f
        .endif
2:      bsr.w   kax_blank
3:      addql   #1,%d2
        moveq   #NEDIT,%d0
        cmpl    %d2,%d0
        bne.s   1b
        .endif
        bra.s   8f
7:      bsr.w   fclose
6:      bsr.w   ed_clear
        addql   #1,CNT_BADFILE
8:      clrl    EDDIRTY
9:      movel   %sp@+,%d2
        rts

| ====================================================== MIDI SCENES locks ====
| With MIDI SCENES in the remix a Kit record carries its Part's lock table
| (R_MSC, 4,096 B: scene<<8 | track<<5 | flat, 0xff = none): saving a Kit
| stores the slot's table in it, loading one writes it into the slot, and a
| slot is "the Kit" only when its table (and its bus settings, notes and
| scale) equals the Kit's. kits.work is
| version 2 then; a version 1 file is read and its Kits get empty tables.
        .if     MSCKIT
        .extern scn_slot_ptr, scn_slot_changed
        .if     NTKIT
        .extern nt_kit_put, nt_kit_get, nt_kit_eq, nt_kit_none
        .endif
        .if     AXKIT
        .extern ax_kit_put, ax_kit_get, ax_kit_eq, ax_kit_none, ax_kit_blank
        .else
| Without AUX CONTROL the five calls below keep each slot's bus settings as
| its Kit gave them (KAXS), for the Kit it is saved into. Each keeps
| d2-d7/a2-a6; a0 = a Kit's bus record, d0 = bank, d1 = Part.

| kax_at: d0 = a slot, 0..63 -> a1 = its bus settings. Clobbers d0, d1.
kax_at: movel   #AXSZ,%d1
        mulu.l  %d1,%d0
        lea     KAXS,%a1
        addal   %d0,%a1
        rts
kax_slot:
        lsll    #2,%d0
        addl    %d1,%d0
        bra.s   kax_at
kax_copy:                               | a0 -> a1. Clobbers d0, d1, a0, a1.
        moveq   #AXSZ/4,%d1
1:      movel   %a0@+,%d0
        movel   %d0,%a1@+
        subql   #1,%d1
        bne.s   1b
        rts
ax_kit_put:                             | the slot's into the record
        movel   %a0,%sp@-
        bsr.s   kax_slot
        moveal  %a1,%a0
        moveal  %sp@+,%a1
        bra.s   kax_copy
ax_kit_get:                             | the record's into the slot
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        bsr.s   kax_slot
        bsr.s   kax_copy
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        lsll    #2,%d0
        addl    %d1,%d0
        bra.w   bus_mark                | auxbus.work holds another Kit's for this slot now
ax_kit_eq:                              | -> d0 = 1 when they are the same
        bsr.s   kax_slot
kax_cmp:
        moveq   #AXSZ/4,%d1
1:      movel   %a0@+,%d0
        cmpl    %a1@+,%d0
        bne.s   2f
        subql   #1,%d1
        bne.s   1b
        moveq   #1,%d0
        rts
2:      moveq   #0,%d0
        rts
ax_kit_none:                            | -> d0 = 1 when the slot's are the defaults
        bsr.s   kax_slot
        lea     KAXDEF,%a0
        bra.s   kax_cmp
ax_kit_blank:                           | a0 = a record: the defaults. Keeps a1.
        movel   %a1,%sp@-
        moveal  %a0,%a1
        lea     KAXDEF,%a0
        bsr.s   kax_copy
        moveal  %sp@+,%a1
        rts
        .endif

        .if     !AXKIT
kax_clear:                              | every slot's: the defaults. Clobbers d0, d1, a0.
        movel   %d2,%sp@-
        movel   %a2,%sp@-
        lea     KAXS,%a2
        moveq   #64,%d2
1:      moveal  %a2,%a0
        bsr.s   ax_kit_blank
        lea     %a2@(AXSZ),%a2
        subql   #1,%d2
        bne.s   1b
        moveal  %sp@+,%a2
        movel   %sp@+,%d2
        rts
        .endif

| bus_mark: d0 = a slot, 0..63: its bus settings come from its Kit at the
| next load with AUX CONTROL. Clobbers d0, d1, a0.
bus_mark:
        movel   %d0,%d1
        lsrl    #3,%d1
        lea     BUSMARK,%a0
        addal   %d1,%a0
        andil   #7,%d0
        bset    %d0,%a0@
        rts

| bus_sync: after the library and RESID are read. With AUX CONTROL each
| slot marked in the file gets its Kit's bus settings, which auxbus.work
| cannot know, and the marks go. Without it, each slot's copy is its
| Kit's. Keeps d2-d7/a2-a6.
bus_sync:
        lea     %sp@(-12),%sp
        movem.l %d2-%d3/%a2,%sp@
        .if     !AXKIT
        bsr.s   kax_clear
        .endif
        moveq   #0,%d2
2:
        .if     AXKIT
        movel   %d2,%d0
        lsrl    #3,%d0
        lea     BUSMARK,%a0
        moveb   %a0@(0,%d0:l),%d1
        movel   %d2,%d0
        andil   #7,%d0
        btst    %d0,%d1
        beq.s   3f
        .endif
        lea     KIMG+O_RESID,%a0
        moveq   #0,%d3
        moveb   %a0@(0,%d2:l),%d3
        cmpil   #NUSE,%d3
        bcc.s   3f
        movel   %d3,%d0
        bsr.w   kit_at
        lea     %a0@(R_AX),%a0
        .if     AXKIT
        movel   %d2,%d0
        lsrl    #2,%d0
        movel   %d2,%d1
        andil   #3,%d1
        jsr     ax_kit_get
        moveq   #1,%d0
        movel   %d0,KDIRTY              | the file still has the marks
        .else
        moveal  %a0,%a2
        movel   %d2,%d0
        bsr.w   kax_at
        moveal  %a2,%a0
        bsr.w   kax_copy
        .endif
3:      addql   #1,%d2
        moveq   #64,%d0
        cmpl    %d2,%d0
        bne.s   2b
        .if     AXKIT
        clrl    BUSMARK
        clrl    BUSMARK+4
        .endif
        movem.l %sp@,%d2-%d3/%a2
        lea     %sp@(12),%sp
        rts

| kmsc_s2k: d0 = bank, d1 = Part, a3 = a Kit's record: the slot's table into
| the Kit. Keeps d2-d7/a2-a6.
kmsc_s2k:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        jsr     scn_slot_ptr
        pea     4096
        movel   %a0,%sp@-
        pea     %a3@(R_MSC)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        lea     %a3@(R_AX),%a0
        .if     NTKIT
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        jsr     ax_kit_put
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        lea     %a3@(R_NT),%a0
        jmp     nt_kit_put
        .else
        jsr     ax_kit_put
        rts
        .endif

| kmsc_k2s: d0 = bank, d1 = Part, a3 = a Kit's record: the Kit's table into
| the slot. Keeps d2-d7/a2-a6.
kmsc_k2s:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        lea     %a3@(R_AX),%a0
        jsr     ax_kit_get
        .if     NTKIT
        movel   %sp@,%d1
        movel   %sp@(4),%d0
        lea     %a3@(R_NT),%a0
        jsr     nt_kit_get
        .endif
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        movel   %d0,%sp@-
        jsr     scn_slot_ptr
        pea     4096
        pea     %a3@(R_MSC)
        movel   %a0,%sp@-
        jsr     MEMCPY
        lea     %sp@(12),%sp
        movel   %sp@+,%d0
        jsr     scn_slot_changed
        rts

| kmsc_eq: d0 = bank, d1 = Part, a1 = a Kit's table -> d0 = 1 when the
| slot's table equals it. Keeps d2-d7/a2-a6.
kmsc_eq:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        movel   %a1,%sp@-
        jsr     scn_slot_ptr
        moveal  %sp@+,%a1
        movel   %d2,%sp@-
        movel   #1024,%d2
1:      movel   %a0@+,%d0
        cmpl    %a1@+,%d0
        bne.s   2f
        subql   #1,%d2
        bne.s   1b
        movel   %a1,%d2                 | the table's end is the Kit's bus record
        subil   #R_AX,%d2
        movel   %sp@(4),%d1
        movel   %sp@(8),%d0
        moveal  %a1,%a0
        .if     NTKIT
        movel   %a1,%sp@-
        jsr     ax_kit_eq
        moveal  %sp@+,%a0
        tstl    %d0
        beq.s   3f
        lea     %a0@(R_NT-R_AX),%a0
        movel   %sp@(4),%d1
        movel   %sp@(8),%d0
        jsr     nt_kit_eq
        .else
        jsr     ax_kit_eq
        .endif
        .if     SCKIT
        tstl    %d0
        beq.s   3f
        moveal  %d2,%a0                 | the record
        movel   %sp@(8),%d1
        lsll    #2,%d1
        addl    %sp@(4),%d1
        jsr     sc_kit_eq
        .endif
        bra.s   3f
2:      moveq   #0,%d0
3:      movel   %sp@+,%d2
        lea     %sp@(8),%sp
        rts

| kmsc_none: d0 = bank, d1 = Part -> d0 = 1 when the slot's table holds no
| lock. Clobbers d0, d1, a0.
kmsc_none:
        movel   %d0,%sp@-
        movel   %d1,%sp@-
        jsr     scn_slot_ptr
        movel   #1024,%d1
1:      moveq   #-1,%d0
        cmpl    %a0@+,%d0
        bne.s   2f
        subql   #1,%d1
        bne.s   1b
        .if     NTKIT
        movel   %sp@,%d1
        movel   %sp@(4),%d0
        jsr     ax_kit_none
        movel   %sp@+,%d1
        movel   %sp@+,%a0
        tstl    %d0
        beq.s   3f
        movel   %a0,%d0
        jmp     nt_kit_none
3:      rts
        .else
        movel   %sp@+,%d1
        movel   %sp@+,%d0
        jmp     ax_kit_none
        .endif
2:
        lea     %sp@(8),%sp
        moveq   #0,%d0
        rts

| kmsc_blank: a0 = a Kit's record: no locks. Clobbers d0, d1, a0.
kmsc_blank:
        lea     %a0@(R_MSC),%a0
        movel   #1024,%d1
        moveq   #-1,%d0
1:      movel   %d0,%a0@+
        subql   #1,%d1
        bne.s   1b
        bra.s   1f                      | a0 is the record's bus part now
kax_blank:
        lea     %a0@(R_AX),%a0
1:
        .if     NTKIT
        movel   %a0,%sp@-
        jsr     ax_kit_blank
        moveal  %sp@+,%a0
        lea     %a0@(-R_AX),%a0
nt_blank:                               | a0 = a Kit's record: no notes. Clobbers d1, a0.
        lea     %a0@(R_NT),%a0
        moveq   #NTSZ/4,%d1
1:      clrl    %a0@+
        subql   #1,%d1
        bne.s   1b
        rts
        .else
        jmp     ax_kit_blank
        .endif

| kmsc_expand: KIMG holds the records of an older file, EXPSRC bytes each:
| each moves to its place in this version, last first, with an empty table
| and no bus controls where the older file had none. Clobbers d0-d3, a0-a1.
kmsc_expand:
        lea     %sp@(-8),%sp
        movel   %d4,%sp@
        movel   %d5,%sp@(4)
        movel   EXPSRC,%d4
        movel   #NKITS-1,%d3
1:      movel   %d3,%d0
        movel   %d4,%d1
        mulu.l  %d1,%d0
        lea     KIMG+O_LIB,%a0
        addal   %d0,%a0                 | a0 = the v1 record
        movel   %d3,%d0
        movel   #REC,%d1
        mulu.l  %d1,%d0
        lea     KIMG+O_LIB,%a1
        addal   %d0,%a1                 | a1 = its v2 place, never below a0
        addal   %d4,%a0
        addal   %d4,%a1
        movel   %d4,%d2
        lsrl    #1,%d2
2:      movew   %a0@-,%d0
        movew   %d0,%a1@-
        subql   #1,%d2
        bne.s   2b
        moveal  %a1,%a0                 | the loop left a1 at the record's start
        cmpil   #REC1,%d4
        bne.s   5f
        bsr.w   kmsc_blank
        bra.s   6f
5:
        .if     NTKIT
        cmpil   #REC3,%d4
        bne.s   7f
        bsr.w   nt_blank
        bra.s   6f
7:
        .endif
        bsr.w   kax_blank
6:      subql   #1,%d3
        bpl.s   1b
        movel   %sp@,%d4
        movel   %sp@(4),%d5
        lea     %sp@(8),%sp
        rts
        .endif

| kits_st_answer: d0 = IGNORE / OVERWRITE / BACKUP for a refused kits.work.
| OVERWRITE starts the library as a missing file does (the stock Parts become
| Kits); BACKUP has the next write copy the file to kits.bak first. No file
| is touched here: the answer runs in the UI task and the save runs in the
| engine task, where the card is used.
kits_st_answer:
        tstl    %d0
        beq.s   9f
        cmpil   #2,%d0
        bne.s   1f
        moveq   #1,%d0
        movel   %d0,KBACKUP             | write_kits copies the file first
1:      clrl    NOWRITE
        bsr.w   lib_empty
        moveq   #2,%d0
        movel   %d0,PENDING
        movel   %d0,KDEFER              | the library is written by the next save
        moveq   #0,%d0
        bra.w   post_load
9:      rts

| read_project: kits.work, else Em's v3 files (IMPORT), else the stock
| Parts (MIGRATE) after the banks are in. A kits.work that is refused is
| never overwritten (NOWRITE) and the project plays its Parts as stock.
read_project:
        clrl    PENDING
        clrl    NOWRITE
        clrl    KDIRTY
        bsr.w   read_kits
        tstl    %d0
        beq.w   read_pool               | an accepted kits.work: the pool beside it
        subql   #1,%d0
        beq.s   1f
        bsr.w   lib_empty
        moveq   #1,%d0
        movel   %d0,NOWRITE
        moveq   #1,%d0                  | STORE's list: the prompt offers what to do with it
        moveq   #0,%d1
        jsr     store_refuse
        bra.s   9f
1:      bsr.w   lib_empty
        moveq   #2,%d0                  | MIGRATE unless the import finds a file
        movel   %d0,PENDING
        bsr.w   v3_present
        tstl    %d0
        beq.s   9f
        moveq   #3,%d0                  | IMPORT
        movel   %d0,PENDING
9:      rts

| post_load: d0 = 1 when CS1's RESID and ASSIGN replace the file's (the
| power-up). Then READY, the CS1 copy, the current pattern's Kit.
post_load:
        movel   %d0,%d7
        movel   PENDING,%d0
        cmpil   #2,%d0
        bne.s   1f
        bsr.w   migrate
        bra.s   2f
1:      cmpil   #3,%d0
        bne.s   3f
        bsr.w   v3_import
2:      clrl    PENDING
        tstl    KDEFER
        beq.s   pl_w
        clrl    KDEFER
        moveq   #-1,%d0                 | the write waits for the next save
        bra.s   pl_d
pl_w:   bsr.w   write_kits
pl_d:   tstl    %d0
        sne     %d0
        extb.l  %d0
        negl    %d0
        movel   %d0,KDIRTY
        bra.s   4f
3:      tstl    %d7
        beq.s   4f
        bsr.w   cs1_load
4:
        .if     MSCKIT
        tstl    NOWRITE
        bne.s   6f
        bsr.w   bus_sync
6:
        .endif
        bsr.w   rescue_k256             | a kits.work saved into Kit 256
        tstl    %d0
        beq.s   5f
        moveq   #1,%d0
        movel   %d0,KDIRTY
5:      bsr.w   lib_clamp
        clrl    ACLIP_SET
        clrl    AUNDO_SET
        moveq   #-1,%d0
        movel   %d0,LASTPASTE
        movel   %d0,KCLIP
        clrl    KCLIP_SET
        clrl    KUNDO_OP
        movel   #MAGIC,%d0
        movel   %d0,KMAGIC
        lea     LRU,%a0
        moveq   #63,%d1
5:      clrl    %a0@+
        subql   #1,%d1
        bpl.s   5b
        tstl    NOWRITE                 | a refused kits.work: the Parts as stock
        bne.s   6f
        moveq   #1,%d0
        movel   %d0,READY
        movel   %d0,JUSTLOADED
        bsr.w   cs1_save
        moveq   #0,%d0
        moveb   CUR_BANK,%d0
        moveq   #0,%d1
        moveb   CUR_PTN,%d1
        andil   #15,%d1
        moveq   #1,%d2
        bra.w   kits_stage
6:      rts

| lib_clamp: every Kit through stock's Part validator, as the project load
| puts every bank's Parts. A Kit saved under other descriptors (an older
| image, another remix) can hold a page byte outside its count; the load
| clamps the bank's copy of it and not the library's, so the slot it is
| resident in no longer equals it (slot_equal: not free), and staging it
| at a pattern change would take the byte to the engine unclamped.
lib_clamp:
        movel   %d2,%sp@-
        moveq   #0,%d2
1:      movel   %d2,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   2f
        movel   %d2,%d0
        bsr.w   kit_at
        bsr.s   rec_clamp
2:      addql   #1,%d2
        cmpil   #NUSE,%d2
        bcs.s   1b
        movel   %sp@+,%d2
        rts

| rec_clamp: a0 = a Kit record (library or edit pool): its Part through
| stock's Part validator, in place. Keeps every register but the CCR.
rec_clamp:
        lea     %sp@(-16),%sp
        movem.l %d0-%d1/%a0-%a1,%sp@
        pea     %a0@(R_PAY)
        jsr     P_VALID
        addql   #4,%sp
        movem.l %sp@,%d0-%d1/%a0-%a1
        lea     %sp@(16),%sp
        rts

| forget_bank: d0 = bank: its slots' Kits unknown.
forget_bank:
        lsll    #2,%d0
        lea     KIMG+O_RESID,%a0
        moveq   #-1,%d1
        moveb   %d1,%a0@(0,%d0:l)
        moveb   %d1,%a0@(1,%d0:l)
        moveb   %d1,%a0@(2,%d0:l)
        moveb   %d1,%a0@(3,%d0:l)
        rts

| lib_empty: no Kit, no assignment, no slot holds one.
lib_empty:
        lea     FLAGS,%a0               | FLAGS, BUSMARK and the spare words: write_kits
        moveq   #(HDR_LEN-16)/4-1,%d1   | writes the whole header, and the RAM is not
1:      clrl    %a0@+                   | zero before this
        subql   #1,%d1
        bpl.s   1b
        lea     KIMG+O_ASSIGN,%a0
        moveq   #-1,%d0
        moveq   #63,%d1
1:      movel   %d0,%a0@+
        subql   #1,%d1
        bpl.s   1b
        lea     KIMG+O_VALID,%a0
        moveq   #7,%d1
2:      clrl    %a0@+
        subql   #1,%d1
        bpl.s   2b
        lea     KIMG+O_RESID,%a0
        moveq   #15,%d1
3:      movel   %d0,%a0@+
        subql   #1,%d1
        bpl.s   3b
        lea     KIMG+O_LIB,%a0          | names cleared: a stale name never shows
        movel   #NKITS-1,%d1
4:      clrl    %a0@
        clrl    %a0@(4)
        .if     MSCKIT
        movel   %a0,%sp@-
        movel   %d1,%sp@-
        bsr.w   kmsc_blank
        movel   %sp@+,%d1
        moveal  %sp@+,%a0
        .endif
        lea     %a0@(REC),%a0
        subql   #1,%d1
        bpl.s   4b
        rts

| migrate: Kit bank*4+part = the stock Part as it plays (the working
| copy), its name; the slot holds it; each pattern with content plays its
| Part's Kit. Stock's saved copies are left as they are.
migrate:
        lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        moveq   #0,%d4                  | bank
1:      movel   %d4,%d0
        bsr.w   bank_at
        moveal  %a0,%a2
        moveq   #0,%d5                  | part
2:      movel   %d4,%d6
        lsll    #2,%d6
        addl    %d5,%d6                 | d6 = Kit = slot
        movel   %d6,%d0
        bsr.w   kit_at
        moveal  %a0,%a3
        movel   #PARTSZ,%d0
        mulu.l  %d5,%d0
        lea     %a2@(0,%d0:l),%a4
        moveal  %a4,%a1
        addal   #WORKOFF,%a1
        pea     PARTSZ
        movel   %a1,%sp@-
        pea     %a3@(R_PAY)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        .if     MSCKIT
        movel   %d4,%d0
        movel   %d5,%d1
        bsr.w   kmsc_s2k
        .endif
        movel   %d5,%d0
        mulu.w  #7,%d0
        moveal  %a2,%a1
        addal   #PNAMES,%a1
        addal   %d0,%a1
        moveal  %a3,%a0
        bsr.w   name6
        clrb    %a3@(6)
        clrb    %a3@(7)
        clrl    %a3@(8)                 | flags and reserved: no Part scale kept, not what the memory held
        clrl    %a3@(12)
        movel   %d6,%d0
        bsr.w   set_valid
        lea     KIMG+O_RESID,%a0
        moveb   %d6,%a0@(0,%d6:l)
        addql   #1,%d5
        moveq   #4,%d0
        cmpl    %d5,%d0
        bne.w   2b
        moveq   #0,%d5                  | the patterns
5:      movel   %d4,%sp@-
        movel   %d5,%sp@-
        jsr     HASCONT
        addql   #8,%sp
        tstl    %d0
        beq.s   6f
        movel   %d4,%d0
        movel   %d5,%d1
        bsr.w   pbyte_at
        moveq   #0,%d0
        moveb   %a0@,%d0
        andil   #3,%d0
        movel   %d4,%d1
        lsll    #2,%d1
        addl    %d1,%d0
        movel   %d4,%d1
        lsll    #4,%d1
        addl    %d5,%d1
        lea     KIMG+O_ASSIGN,%a0
        moveb   %d0,%a0@(0,%d1:l)
6:      addql   #1,%d5
        moveq   #16,%d0
        cmpl    %d5,%d0
        bne.s   5b
        addql   #1,%d4
        cmpl    %d4,%d0
        bne.w   1b
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

| ---------------------------------------------------- Em's v3 files ------
| kits3a.work and kits3b.work: 0x600 bytes of superblock and manifests
| (root at 0x200, overlay at 0x400: assignments at +0x20, their valid
| bits at +0x120, the generation at +20, CRC-32 at +0x1fc), then 256
| records of 0x1a00 ('OTK3KITS', flags at +9 (bit 0 occupied), the
| generation at +20, the Kit at +24, the name at +0x20, the Part at +0x28,
| CRC-32 at +0x19fc). Per Kit the newest generation of either file;
| ASSIGN from the newest manifest. Read, never written.

v3_present:
        lea     FMT_V3A,%a0
        lea     PATH,%a1
        bsr.w   path
        lea     PATH,%a0
        lea     MODE_R,%a1
        bsr.w   fopen
        tstl    %d0
        bmi.s   1f
        bsr.w   fclose
        moveq   #1,%d0
        rts
1:      lea     FMT_V3B,%a0
        lea     PATH,%a1
        bsr.w   path
        lea     PATH,%a0
        lea     MODE_R,%a1
        bsr.w   fopen
        tstl    %d0
        bmi.s   2f
        bsr.w   fclose
        moveq   #1,%d0
        rts
2:      moveq   #0,%d0
        rts

v3_import:
        lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        lea     V3GEN,%a0               | no record yet: generation 0, none taken
        movel   #NKITS-1,%d0
1:      clrl    %a0@+
        subql   #1,%d0
        bpl.s   1b
        lea     V3HAVE,%a0
        moveq   #7,%d0
2:      clrl    %a0@+
        subql   #1,%d0
        bpl.s   2b
        clrl    V3MGEN
        clrl    V3MHAVE
        lea     V3K256,%a0
        moveq   #7,%d0
3:      clrl    %a0@+
        subql   #1,%d0
        bpl.s   3b
        lea     FMT_V3A,%a0
        bsr.w   v3_file
        lea     FMT_V3B,%a0
        bsr.w   v3_file
        bsr.w   rescue_k256
        bsr.w   infer_resid
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

| v3_file: a0 = the name's format. Keeps d2-d7/a2-a6 (v3_import saved them).
v3_file:
        lea     PATH,%a1
        bsr.w   path
        lea     PATH,%a0
        lea     MODE_R,%a1
        bsr.w   fopen
        tstl    %d0
        bmi.w   vf_out
        lea     V3BUF,%a0               | the superblock and both manifests
        movel   #V3_RECS,%d0
        lea     F_READ,%a1
        bsr.w   fio
        subql   #1,%d0
        bne.w   vf_close
        lea     V3BUF+0x200,%a2
        bsr.w   v3_manifest
        lea     V3BUF+0x400,%a2
        bsr.w   v3_manifest
        moveq   #0,%d4                  | the Kit
vf_rec: lea     V3BUF,%a0
        movel   #V3_REC,%d0
        lea     F_READ,%a1
        bsr.w   fio
        subql   #1,%d0
        bne.w   vf_close
        lea     V3BUF,%a2
        movel   %a2@,%d0                | 'OTK3KITS'
        cmpil   #0x4f544b33,%d0
        bne.w   vf_next
        movel   %a2@(4),%d0
        cmpil   #0x4b495453,%d0
        bne.w   vf_next
        moveq   #0,%d0
        movew   %a2@(24),%d0
        cmpl    %d4,%d0
        bne.w   vf_next
        moveal  %a2,%a0
        movel   #0x19fc,%d0
        bsr.w   crc32
        cmpl    %a2@(0x19fc),%d0
        bne.w   vf_next
        movel   %d4,%d0                 | newer than what is taken?
        lsrl    #3,%d0
        lea     V3HAVE,%a0
        moveb   %a0@(0,%d0:l),%d1
        movel   %d4,%d0
        andil   #7,%d0
        btst    %d0,%d1
        beq.s   1f
        lea     V3GEN,%a0
        movel   %d4,%d0
        lsll    #2,%d0
        movel   %a2@(20),%d1
        cmpl    %a0@(0,%d0:l),%d1
        bls.w   vf_next
1:      lea     V3GEN,%a0
        movel   %d4,%d0
        lsll    #2,%d0
        movel   %a2@(20),%d1
        movel   %d1,%a0@(0,%d0:l)
        movel   %d4,%d0
        lsrl    #3,%d0
        lea     V3HAVE,%a0
        movel   %d4,%d1
        andil   #7,%d1
        bset    %d1,%a0@(0,%d0:l)
        movel   %d4,%d0
        bsr.w   kit_at
        moveal  %a0,%a3
        btst    #0,%a2@(9)
        bne.s   2f
        clrl    %a3@                    | an empty Kit
        clrl    %a3@(4)
        movel   %d4,%d0
        bsr.w   clr_valid
        bra.s   vf_next
2:      movel   %a2@(0x20),%a3@
        movel   %a2@(0x24),%a3@(4)
        clrb    %a3@(7)
        pea     PARTSZ
        pea     %a2@(0x28)
        pea     %a3@(R_PAY)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        movel   %d4,%d0
        bsr.w   set_valid
vf_next:
        addql   #1,%d4
        cmpil   #NKITS,%d4
        bne.w   vf_rec
vf_close:
        bsr.w   fclose
vf_out: rts

| v3_manifest: a2 = a manifest block; the newest valid one gives ASSIGN.
v3_manifest:
        movel   %a2@,%d0                | 'OTK3ROOT' or 'OTK3LINK'
        cmpil   #0x4f544b33,%d0
        bne.w   9f
        moveal  %a2,%a0
        movel   #0x1fc,%d0
        bsr.w   crc32
        cmpl    %a2@(0x1fc),%d0
        bne.w   9f
        tstl    V3MHAVE
        beq.s   1f
        movel   %a2@(20),%d0
        cmpl    V3MGEN,%d0
        bls.w   9f
1:      movel   %a2@(20),%d0
        movel   %d0,V3MGEN
        moveq   #1,%d0
        movel   %d0,V3MHAVE
        lea     V3K256,%a3              | this manifest's patterns on her Kit 256
        moveq   #7,%d0
5:      clrl    %a3@+
        subql   #1,%d0
        bpl.s   5b
        lea     KIMG+O_ASSIGN,%a0
        moveal  %a2,%a1
        addal   #0x120,%a1              | the valid bits
        moveq   #0,%d2
2:      movel   %d2,%d0
        lsrl    #3,%d0
        moveb   %a1@(0,%d0:l),%d1
        movel   %d2,%d0
        andil   #7,%d0
        btst    %d0,%d1
        bne.s   3f
        moveq   #-1,%d1
        bra.s   4f
3:      moveq   #0,%d1
        moveb   %a2@(0x20,%d2:l),%d1
        cmpil   #0xff,%d1
        bne.s   4f
        movel   %d2,%d0                 | her Kit 256: noted, "no Kit" here
        lsrl    #3,%d0
        lea     V3K256,%a3
        addal   %d0,%a3
        movel   %d2,%d0
        andil   #7,%d0
        bset    %d0,%a3@
        moveq   #-1,%d1
4:      moveb   %d1,%a0@(0,%d2:l)
        addql   #1,%d2
        cmpil   #NKITS,%d2
        bne.s   2b
9:      rts

| infer_resid: each slot's working Part against every Kit: an equal one
| is the Kit the slot holds; a slot equal to none is saved into the next
| empty Kit (its stock name), so no Part is lost and every slot is known.
infer_resid:
        lea     %sp@(-44),%sp
        movem.l %d2-%d7/%a2-%a6,%sp@
        moveq   #0,%d6                  | the slot, 0..63
1:      movel   %d6,%d4
        lsrl    #2,%d4                  | d4 = bank
        movel   %d6,%d7
        andil   #3,%d7                  | d7 = part
        movel   %d4,%d0
        bsr.w   bank_at
        movel   #PARTSZ,%d0
        mulu.l  %d7,%d0
        addal   %d0,%a0
        moveal  %a0,%a5                 | a5 = the bank + part offset
        movel   %a0,%a2
        addal   #WORKOFF,%a2            | a2 = the working Part
        moveq   #0,%d5                  | the Kit
2:      movel   %d5,%d0
        bsr.w   is_valid
        tstl    %d0
        beq.s   4f
        movel   %d5,%d0
        bsr.w   kit_at
        lea     %a0@(R_PAY),%a3
        movel   %a2,%sp@-
        moveal  %a2,%a0
        moveal  %a3,%a2
        bsr.w   part_eq
        moveal  %sp@+,%a2
        .if     MSCKIT
        tstl    %d0
        beq.s   4f
        movel   %d5,%d0
        bsr.w   kit_at
        lea     %a0@(R_MSC),%a1
        movel   %d4,%d0
        movel   %d7,%d1
        bsr.w   kmsc_eq
        .endif
        tstl    %d0
        bne.s   6f                      | equal: d5 is the slot's Kit
4:      addql   #1,%d5
        cmpil   #NUSE,%d5
        bne.s   2b
        moveq   #-1,%d0                 | none: the next empty Kit
        bsr.w   next_free
        movel   %d0,%d5
        bmi.s   7f
        bsr.w   kit_at
        moveal  %a0,%a3
        pea     PARTSZ
        movel   %a2,%sp@-
        pea     %a3@(R_PAY)
        jsr     MEMCPY
        lea     %sp@(12),%sp
        .if     MSCKIT
        movel   %d4,%d0
        movel   %d7,%d1
        bsr.w   kmsc_s2k
        .endif
        movel   %d4,%d0
        bsr.w   bank_at
        movel   %d7,%d0
        mulu.w  #7,%d0
        addal   #PNAMES,%a0
        addal   %d0,%a0
        moveal  %a0,%a1
        moveal  %a3,%a0
        bsr.w   name6
        clrb    %a3@(6)
        clrb    %a3@(7)
        movel   %d5,%d0
        bsr.w   set_valid
6:      lea     KIMG+O_RESID,%a0
        moveb   %d5,%a0@(0,%d6:l)
7:      addql   #1,%d6
        moveq   #64,%d0
        cmpl    %d6,%d0
        bne.w   1b
        movem.l %sp@,%d2-%d7/%a2-%a6
        lea     %sp@(44),%sp
        rts

| ============================================================ CS1 ==========
| cs1_save: RESID and ASSIGN into CS1, the magic written last.
cs1_save:
        lea     %sp@(-12),%sp
        movem.l %d0-%d1/%a0,%sp@
        clrl    KCS1A
        lea     KIMG+O_RESID,%a0
        lea     KCS1A+4,%a1
        moveq   #15,%d1
1:      movel   %a0@+,%a1@+
        subql   #1,%d1
        bpl.s   1b
        lea     KIMG+O_ASSIGN,%a0
        lea     KCS1B,%a1
        moveq   #63,%d1
2:      movel   %a0@+,%a1@+
        subql   #1,%d1
        bpl.s   2b
        bsr.s   cs1_sum
        bsr.s   cs1_tag
        movel   %d0,KCS1A+68
        movel   #CS1MAGIC,%d0
        movel   %d0,KCS1A
        movem.l %sp@,%d0-%d1/%a0
        lea     %sp@(12),%sp
        rts
| cs1_sum -> d0 = the sum of CS1's RESID and ASSIGN. Clobbers d1, a0.
cs1_sum:
        moveq   #0,%d0
        lea     KCS1A+4,%a0
        moveq   #15,%d1
1:      addl    %a0@+,%d0
        subql   #1,%d1
        bpl.s   1b
        lea     KCS1B,%a0
        moveq   #63,%d1
2:      addl    %a0@+,%d0
        subql   #1,%d1
        bpl.s   2b
        rts
| cs1_tag: d0 = the sum -> d0 = it with the loaded project's set and name in
| it. Read from stock's CS1 strings: PROJDIR formats into a buffer another
| task may be using. Clobbers d1, a0.
cs1_tag:
        movel   %d2,%sp@-
        movel   %d3,%sp@-
        moveq   #0,%d2
        lea     SETPATH,%a0
        bsr.s   ct_str
        lea     PROJNAME,%a0
        bsr.s   ct_str
        addl    %d2,%d0
        movel   %sp@+,%d3
        movel   %sp@+,%d2
        rts
ct_str: movel   #260,%d3                | d2 = d2 * 33 + each byte, the NUL too
1:      moveq   #0,%d1
        moveb   %a0@+,%d1
        addl    %d2,%d1
        lsll    #5,%d2
        addl    %d1,%d2
        tstb    %a0@(-1)
        beq.s   2f
        subql   #1,%d3
        bne.s   1b
2:      rts

| cs1_load: the CS1 copy over RESID and ASSIGN when it is whole, is the
| loaded project's (one written by an earlier release does not say) and
| names a Kit this library holds. An empty copy (a blank project's, the
| boot's after an EMPTY RESET) never replaces assignments a file has.
cs1_load:
        lea     %sp@(-12),%sp
        movem.l %d2-%d4,%sp@
        bsr.s   cs1_sum
        movel   KCS1A,%d1
        cmpil   #CS1OLD,%d1
        beq.s   1f
        cmpil   #CS1MAGIC,%d1
        bne.w   9f
        bsr.s   cs1_tag
1:      cmpl    KCS1A+68,%d0
        bne.w   9f
        moveq   #0,%d4                  | d4 = 1: the file assigns a Kit
        moveq   #0,%d2
2:      moveq   #0,%d0
        lea     KCS1B,%a0
        moveb   %a0@(0,%d2:l),%d0
        bsr.w   is_valid
        tstl    %d0
        bne.s   4f
        moveq   #0,%d0
        lea     KIMG+O_ASSIGN,%a0
        moveb   %a0@(0,%d2:l),%d0
        cmpil   #0xff,%d0
        beq.s   3f
        moveq   #1,%d4
3:      addql   #1,%d2
        cmpil   #256,%d2
        bne.s   2b
        tstl    %d4
        bne.s   9f
4:      lea     KCS1A+4,%a0
        moveq   #0,%d2
5:      moveq   #0,%d3
        moveb   %a0@(0,%d2:l),%d3
        lea     KIMG+O_RESID,%a1
        moveq   #0,%d0
        moveb   %a1@(0,%d2:l),%d0
        cmpl    %d0,%d3
        beq.s   6f
        moveb   %d3,%a1@(0,%d2:l)
        .if     MSCKIT
        movel   %d2,%d0                 | staged since the file was written: so was its bus
        movel   %a0,%sp@-
        bsr.w   bus_mark
        moveal  %sp@+,%a0
        .endif
6:      addql   #1,%d2
        moveq   #64,%d0
        cmpl    %d2,%d0
        bne.s   5b
        lea     KCS1B,%a0
        lea     KIMG+O_ASSIGN,%a1
        moveq   #63,%d1
7:      movel   %a0@+,%a1@+
        subql   #1,%d1
        bpl.s   7b
        moveq   #1,%d0
        movel   %d0,KDIRTY
9:      movem.l %sp@,%d2-%d4
        lea     %sp@(12),%sp
        rts

| ============================================================ helpers ======

| name6: a1 = a name -> a0: the stock Part name field, seven bytes: at
| most six characters, the rest NUL.
name6:  moveq   #7,%d1
1:      moveb   %a1@+,%d0
        moveb   %d0,%a0@+
        beq.s   3f
        subql   #1,%d1
        cmpil   #1,%d1
        bne.s   1b
2:      clrb    %a0@+
        subql   #1,%d1
        bne.s   2b
        rts
3:      subql   #1,%d1
        bne.s   2b
        rts

| kinit: the edit pool empty, each slot's bus settings the defaults, the CRC table once.
kinit:  bsr.w   ed_clear
        .if     MSCKIT
        .if     !AXKIT
        bsr.w   kax_clear
        .endif
        .endif
        tstl    CRCREADY
        bne.s   9f
        lea     CRCTAB,%a0
        moveq   #0,%d0
1:      movel   %d0,%d1
        moveq   #7,%d2
2:      lsrl    #1,%d1
        bcc.s   3f
        eoril   #0xedb88320,%d1
3:      subql   #1,%d2
        bpl.s   2b
        movel   %d1,%a0@+
        addql   #1,%d0
        cmpil   #256,%d0
        bne.s   1b
        moveq   #1,%d0
        movel   %d0,CRCREADY
9:      rts

| crc32: a0 = data, d0 = length -> d0 = the CRC-32 (zlib's). Keeps d2-d7/a2-a6.
crc32:  moveq   #-1,%d1
| crc_more: a0, d0 as crc32, d1 = the running register (-1 at the start)
| -> d0 = the CRC-32 so far, d1 = the register to go on from.
crc_more:
        movel   %d2,%sp@-
        movel   %a2,%sp@-
        movel   %d0,%d2
        movel   %d1,%d0
        lea     CRCTAB,%a2
        tstl    %d2
        beq.s   2f
1:      moveq   #0,%d1
        moveb   %a0@+,%d1
        eorl    %d0,%d1
        andil   #0xff,%d1
        lsrl    #8,%d0
        movel   %a2@(0,%d1:l:4),%d1
        eorl    %d1,%d0
        subql   #1,%d2
        bne.s   1b
2:      movel   %d0,%d1
        notl    %d0
        movel   %sp@+,%a2
        movel   %sp@+,%d2
        rts

| bank_at: d0 = bank -> a0 = its RAM (d0, d1 clobbered)
bank_at:
        movel   #BSTRIDE,%d1
        mulu.l  %d1,%d0
        addil   #BLOB,%d0
        moveal  %d0,%a0
        rts
| saved_at: d0 = part of the current bank -> a0 = its saved Part
saved_at:
        movel   #PARTSZ,%d1
        mulu.l  %d1,%d0
        addil   #SAVEDOFF,%d0
        addl    0x46c82456,%d0
        moveal  %d0,%a0
        rts
| pbyte_at: d0 = bank, d1 = pattern -> a0 = the pattern's Part byte
pbyte_at:
        movel   %d2,%sp@-
        movel   #BSTRIDE,%d2
        mulu.l  %d2,%d0
        movel   #PSTRIDE,%d2
        mulu.l  %d1,%d2
        addl    %d2,%d0
        addil   #BLOB+PBYTE,%d0
        moveal  %d0,%a0
        movel   %sp@+,%d2
        rts
| kit_at: d0 = Kit -> a0 = its record
kit_at: movel   #REC,%d1
        mulu.l  %d1,%d0
        addil   #KIMG+O_LIB,%d0
        moveal  %d0,%a0
        rts
| rescue_k256: record 255 is no Kit (ASSIGN and RESID use 0xff for none),
| but a Part can be there: Em's Kit 256, or a save before NUSE (the SAVE
| KIT cursor opened on it for a slot with no Kit). It moves to the next
| empty Kit; the patterns V3K256 names (the import's) are assigned to it.
| -> d0 = 1 when a Part moved.
rescue_k256:
        lea     %sp@(-12),%sp
        movem.l %d2-%d3/%a2,%sp@
        moveq   #0,%d3
        lea     KIMG+O_VALID+31,%a0
        btst    #7,%a0@
        beq.s   9f
        moveq   #-1,%d0
        bsr.w   next_free
        movel   %d0,%d2
        bmi.s   9f                      | no empty Kit: it stays where it is
        bsr.w   kit_at
        moveal  %a0,%a2
        movel   #NUSE,%d0
        bsr.w   kit_at
        pea     REC
        movel   %a0,%sp@-
        movel   %a2,%sp@-
        jsr     MEMCPY
        lea     %sp@(12),%sp
        movel   %d2,%d0
        bsr.w   set_valid
        lea     KIMG+O_VALID+31,%a0
        bclr    #7,%a0@
        lea     KIMG+O_ASSIGN,%a0
        lea     V3K256,%a1
        movel   #255,%d1
1:      movel   %d1,%d0
        lsrl    #3,%d0
        moveb   %a1@(0,%d0:l),%d0
        movel   %d1,%d3
        andil   #7,%d3
        btst    %d3,%d0
        beq.s   2f
        moveb   %d2,%a0@(0,%d1:l)
2:      subql   #1,%d1
        bpl.s   1b
        moveq   #1,%d3
9:      lea     V3K256,%a0              | used once
        moveq   #7,%d0
3:      clrl    %a0@+
        subql   #1,%d0
        bpl.s   3b
        movel   %d3,%d0
        movem.l %sp@,%d2-%d3/%a2
        lea     %sp@(12),%sp
        rts
| is_valid: d0 = Kit -> d0 = 1 when it holds a Part
is_valid:
        cmpil   #NUSE,%d0
        bcc.s   1f
        movel   %d0,%d1
        lsrl    #3,%d1
        lea     KIMG+O_VALID,%a0
        moveb   %a0@(0,%d1:l),%d1
        andil   #7,%d0
        btst    %d0,%d1
        sne     %d0
        extb.l  %d0
        negl    %d0
        rts
1:      moveq   #0,%d0
        rts
set_valid:
        movel   %d0,%sp@-               | a written Kit: its pooled edits are stale
        bsr.w   ed_drop
        movel   %sp@+,%d0
        movel   %d0,%d1
        lsrl    #3,%d1
        lea     KIMG+O_VALID,%a0
        andil   #7,%d0
        bset    %d0,%a0@(0,%d1:l)
        rts
clr_valid:
        movel   %d0,%sp@-
        bsr.w   ed_drop
        movel   %sp@+,%d0
        movel   %d0,%d1
        lsrl    #3,%d1
        lea     KIMG+O_VALID,%a0
        andil   #7,%d0
        bclr    %d0,%a0@(0,%d1:l)
        rts

| ============================================================ data =========
FMT_WORK:  .asciz  "%s/kits.work"
FMT_STRD:  .asciz  "%s/kits.strd"
FMT_EWORK: .asciz  "%s/kitsedit.work"
FMT_ESTRD: .asciz  "%s/kitsedit.strd"
FMT_BAK:   .asciz  "%s/kits.bak"
FMT_V3A:   .asciz  "%s/kits3a.work"
FMT_V3B:   .asciz  "%s/kits3b.work"
MODE_R:    .asciz  "r"
MODE_W:    .asciz  "w"
F_ROW:     .asciz  "%03d %s%s"
F_EMPTY:   .asciz  "%03d ---"
F_STATUS:  .asciz  "%03d %.7s"
T_SPACE:   .asciz  ""
T_STAR:    .asciz  " *"
T_UNDO:    .asciz  "UNDO KIT"
T_LOADED:  .asciz  "KIT LOADED"
T_KRELOAD: .asciz  "KIT RELOADED"
T_SAVED:   .asciz  "KIT SAVED"
        .if     HAVE_NOTES              | the list is narrower beside the scale
T_SAVEALL: .asciz  "SAVE ALL"
        .else
T_SAVEALL: .asciz  "SAVE ALL KITS"
        .endif
T_ALLSAVED: .asciz "ALL KITS SAVED"
T_LOADKIT: .asciz  "LOAD KIT"
        .if     HAVE_NOTES
T_SAVEKIT: .asciz  "EDIT KIT"
        .else
T_SAVEKIT: .asciz  "SAVE KIT"
        .endif
T_FYLOAD:  .asciz  "LOAD KIT: NO SAVE"
T_EMPTY:   .asciz  "EMPTY KIT"
T_NOUNDO:  .asciz  "NO UNDO KIT"
T_KITNAME: .asciz  "KIT NAME"
DEFNAME:   .asciz  "NEW KIT"
T_RESCUED: .asciz  "RESCUED"
T_COPIED:  .asciz  "KIT COPIED"
T_PASTED:  .asciz  "KIT PASTED"
T_CLEARED: .asciz  "KIT CLEARED"
T_UNDONE:  .asciz  "UNDO"
T_NOCOPY:  .asciz  "COPY A KIT FIRST"
T_CLONED:  .asciz  "KIT COPIED TO NEXT"
T_NOFREE:  .asciz  "NO EMPTY KIT"
T_NOPTN:   .asciz  "NO EMPTY PATTERN"
T_PCOPIED: .asciz  "PATTERN+KIT COPIED"
T_PCOPY:   .asciz  "PATTERN COPIED"
T_PPASTE:  .asciz  "PATTERN PASTED"
T_PCLEAR:  .asciz  "PATTERN CLEARED"
T_NOPCOPY: .asciz  "COPY A PATTERN FIRST"

| State in .text: the depacked window is RAM and starts zeroed at boot.
        .align  4
KMAGIC:    .long   0               | MAGIC once a project's Kits are known
KSTATE:                            | the counters, read by the gate in this order
READY:     .long   0               | Kits known for the loaded project
KDIRTY:    .long   0               | kits.work behind KIMG
NOWRITE:   .long   0               | kits.work refused: never overwritten
PENDING:   .long   0               | 2 migrate, 3 import, at the post step
CNT_ISR:   .long   0               | requests in interrupt context
CNT_NOSLOT: .long  0               | requests with no free slot
CNT_INVALID: .long 0               | assignments naming an empty Kit
CNT_IOERR: .long   0               | kits.work writes that failed
CNT_BADFILE: .long 0               | kits.work files refused
CNT_STAGED: .long  0               | Kits copied into a slot
CNT_REPOINT: .long 0               | Part bytes repointed
STAMP:     .long   0
CNT_ADOPT: .long   0               | unknown slots found to hold a Kit (st_adopt)
CNT_RESCUE: .long  0               | unknown slots saved as a new Kit (st_adopt)
CLEARING:  .long   0
CRCREADY:  .long   0
KBACKUP:   .long   0               | the next write first copies kits.work to kits.bak
KDEFER:    .long   0               | post_load does not write: the next save does
LM_MODE:   .long   0
JUSTLOADED: .long  0               | a LOAD PROJECT's banks are what RESID says
LI_SAVEDONLY: .long 0
EXPSRC: .long   0
WK_REC:    .long   0               | write_kits: the bytes of a record an older version's file holds, 0 this one's
EDLEN:     .long   REC             | a record's length in kitsedit.work
        .if     MSCKIT
        .if     !AXKIT
KAXDEF: KITS_BUS_DEFAULTS               | a Part's bus settings as AUX CONTROL starts them
        .fill   AXSZ-32,1,0xff
        .endif
        .endif
MSEL:      .long   0
MOWN:      .long   0               | 1 LOAD KIT, 2 SAVE KIT list opened last
SWALLOW:   .long   0
KCLIP:     .long   -1              | the Kit FUNC+REC copied in a list (its index)
KCLIP_SET: .long   0               | 1: KCLIPREC holds a snapshot
KUNDO_OP:  .long   0               | 1 paste, 2 clear: what KUNDOREC undoes
KUNDO_K:   .long   0
KUNDO_VALID: .long 0
ACLIP:     .long   0               | the copied pattern's Kit
ACLIP_SET: .long   0
AUNDO:     .long   0               | the paste target's Kit before the paste
AUNDO_SET: .long   0
AUNDO_PTN: .long   0
AUNDO_BANK: .long  0
LASTPASTE: .long   -1              | bank*16 + pattern of the last pattern paste
FRIGHT_BUSY: .long 0
PTGT:      .long   -1              | PTN+FUNC+TRIG's target pattern
SAVEK:     .long   0
V3MGEN:    .long   0
V3MHAVE:   .long   0
EDDIRTY:   .long   0               | the edit pool changed since kitsedit.work
UNDOKIT:   .byte   0xff
NAMEBUF:   .space  9
NEXTNAME:  .space  8               | name_next: the name it tries
        .align  4

        .section .bss
        .align  4
KIMG:   .space  IMG_LEN
        .align  4
LRU:    .space  64*4
DEFPART: .space PARTSZ                  | the default Part, slot_equal's reference
        .align  4
CRCTAB: .space  256*4
LBTAB:  .space  LROWS*4
CBTAB:  .space  LROWS*4
KUNDOREC: .space REC
KCLIPREC: .space REC
        .align  4
EDHDR:  .space  EHDR_LEN                | kitsedit.work's header, EDK follows it
EDK:    .space  NEDIT                   | the edit pool: Kit + 1 per entry, 0 free
        .align  4
EDREC:  .space  NEDIT*REC               | its records: the Part at R_PAY (+ locks at R_MSC)
        .if     MSCKIT
AXBLK:  .space  AXSZ                    | the default bus settings, compared with
        .if     !AXKIT
KAXS:   .space  64*AXSZ                 | each slot's bus settings
        .endif
        .endif
LBUF:   .space  NKITS*16
REFD:   .space  32
REFRESH: .space 64
V3GEN:  .space  NKITS*4
V3HAVE: .space  32
V3K256: .space  32                      | patterns her manifest gives Kit 256
FOBJ:   .space  24
PATH:   .space  260
PSRC:   .space  260
        .align  4
IOB:    .space  IOB_LEN
V3BUF:  .space  V3_REC

        KITS_CLIENT_LOOKUP
